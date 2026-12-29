import json
import logging
import re
from collections import Counter
from datetime import datetime, time, timedelta
from uuid import UUID

import groq

from . import db
from .config import settings
from .vision import OUTPUT_INSTRUCTIONS, UNREADABLE, FrameAnalysis, VisionError, complete, parse_analysis

log = logging.getLogger(__name__)

PARSE_BATCH = 10
MAX_TOOL_ROUNDS = 5


def _text_completion(messages: list[dict], client: groq.Groq | None = None, **kwargs):
    return complete(
        client,
        model=settings.text_model,
        messages=messages,
        temperature=0.2,
        reasoning_effort="low",
        include_reasoning=False,
        **kwargs,
    )


# ---------------------------------------------------------------- simulation


def parse_text_frames(texts: list[str], client: groq.Groq | None = None) -> list[FrameAnalysis | None]:
    """Turn free-text frame descriptions into the same structure the vision model returns."""
    results: list[FrameAnalysis | None] = []
    for i in range(0, len(texts), PARSE_BATCH):
        results.extend(_parse_batch(texts[i : i + PARSE_BATCH], client))
    return results


def _parse_batch(texts: list[str], client: groq.Groq | None) -> list[FrameAnalysis | None]:
    numbered = "\n".join(f"{n}: {t}" for n, t in enumerate(texts))
    system = (
        "Convert each numbered security-camera description into structured data.\n"
        f"{OUTPUT_INSTRUCTIONS}\n\n"
        'Wrap the results as {"frames": [{"index": 0, "description": "...", "objects": [...]}]}, '
        "one entry for every numbered input."
    )
    parsed: dict[int, FrameAnalysis] = {}
    for _ in range(2):
        try:
            response = _text_completion(
                [{"role": "system", "content": system}, {"role": "user", "content": numbered}],
                client,
                max_completion_tokens=4000,
                response_format={"type": "json_object"},
            )
            data = json.loads(response.choices[0].message.content or "{}")
        except (json.JSONDecodeError, groq.BadRequestError) as exc:
            log.warning("Text frame parsing failed: %s", exc)
            continue
        for item in data.get("frames", []) if isinstance(data, dict) else []:
            if not isinstance(item, dict):
                continue
            idx = item.get("index")
            if isinstance(idx, int) and 0 <= idx < len(texts):
                try:
                    parsed[idx] = parse_analysis(item)
                except VisionError:
                    pass
        if len(parsed) == len(texts):
            break
    return [parsed.get(n) for n in range(len(texts))]


# ------------------------------------------------------------------- summary


def _frame_line(frame: dict) -> str:
    objs = ", ".join(
        f"{o.get('color', 'unknown')} {o.get('type')} ({o.get('action', 'unknown')}, {o.get('direction', 'unclear')})"
        for o in frame.get("objects") or []
    )
    ts = frame["ts"].strftime("%H:%M:%S") if frame.get("ts") else "?"
    return f"[{frame['id']}] {ts} {frame.get('zone')}: {frame.get('description')}" + (f" | {objs}" if objs else "")


def fallback_summary(frames: list[dict], alerts: list[dict]) -> str:
    counts = Counter(o.get("type") for f in frames for o in (f.get("objects") or []))
    seen = ", ".join(f"{kind} in {n} frame(s)" for kind, n in counts.most_common()) or "no people or vehicles"
    zones = ", ".join(sorted({f["zone"].replace("_", " ") for f in frames if f.get("zone")})) or "no zones"
    alert_text = f"{len(alerts)} alert(s) raised." if alerts else "No alerts were raised."
    return f"Observed {seen} across {zones}. {alert_text}"


def summarise(frames: list[dict], alerts: list[dict], client: groq.Groq | None = None) -> str:
    readable = [f for f in frames if f.get("description") != UNREADABLE]
    if not readable:
        return "No frames could be analysed."
    events = "\n".join(_frame_line(f) for f in readable)
    alert_lines = "\n".join(f"- {a['severity'].upper()} {a['rule']}: {a['message']}" for a in alerts) or "None"
    prompt = (
        "Write a security summary for a property owner in exactly two short sentences, about 40 words total. "
        "The first sentence says what was seen, where, and when. "
        "The second sentence names the alert that was raised, or says that no alert was raised. "
        "Use only the facts below. Do not claim that separate sightings are the same person. Plain text only.\n\n"
        f"Frames:\n{events}\n\nAlerts:\n{alert_lines}"
    )
    try:
        response = _text_completion([{"role": "user", "content": prompt}], client, max_completion_tokens=600)
        text = (response.choices[0].message.content or "").strip()
        return text or fallback_summary(frames, alerts)
    except Exception:
        log.exception("Summary generation failed")
        return fallback_summary(frames, alerts)


# ---------------------------------------------------------------------- chat

def _optional(schema: dict) -> dict:
    """Groq rejects a tool call when the model sends null for an optional filter."""
    out = dict(schema)
    kind = out.get("type", "string")
    out["type"] = [kind, "null"] if isinstance(kind, str) else kind
    if "enum" in out and None not in out["enum"]:
        out["enum"] = [*out["enum"], None]
    return out


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_frames",
            "description": "Find observed frames for this video. All filters are optional. Omit a filter, or set it to null, to ignore it.",
            "parameters": {
                "type": "object",
                "properties": {
                    "object_type": _optional({"type": "string", "enum": ["person", "car", "bike", "truck", "other"]}),
                    "zone": _optional({"type": "string", "description": "Zone name such as main_gate or unknown"}),
                    "color": _optional({"type": "string", "description": "Exact colour word, e.g. red"}),
                    "direction": _optional({"type": "string", "enum": ["towards", "away", "unclear"]}),
                    "from_time": _optional({"type": "string", "description": "Start time as HH:MM or HH:MM:SS"}),
                    "to_time": _optional({"type": "string", "description": "End time as HH:MM or HH:MM:SS"}),
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_alerts",
            "description": "List alerts raised for this video. Omit severity, or set it to null, to list every alert.",
            "parameters": {
                "type": "object",
                "properties": {"severity": _optional({"type": "string", "enum": ["high", "medium", "low"]})},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_overview",
            "description": "Get the video summary, time range, zones and object counts.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


def _resolve_time(value: str | None, base: datetime | None) -> datetime | None:
    if not value or base is None:
        return None
    value = value.strip()
    try:
        if "-" in value:
            return datetime.fromisoformat(value).replace(tzinfo=None)
        resolved = datetime.combine(base.date(), time.fromisoformat(value))
    except ValueError:
        return None
    # A clip that runs past midnight.
    if (base - resolved).total_seconds() > 12 * 3600:
        resolved += timedelta(days=1)
    return resolved


def _frame_payload(f: dict) -> dict:
    return {
        "frame_id": f["id"],
        "time": f["ts"].strftime("%H:%M:%S") if f.get("ts") else None,
        "sec": f.get("sec"),
        "zone": f.get("zone"),
        "description": f.get("description"),
        "objects": f.get("objects") or [],
    }


class ChatTools:
    def __init__(self, video_id: UUID):
        self.video_id = video_id
        self.seen: dict[int, dict] = {}

    def _remember(self, frames: list[dict]) -> None:
        for f in frames:
            self.seen[f["id"]] = f

    def search_frames(self, object_type=None, zone=None, color=None, direction=None, from_time=None, to_time=None):
        base = None
        if from_time or to_time:
            first = db.query_frames(self.video_id, limit=1)
            base = first[0]["ts"] if first else None
        frames = db.query_frames(
            self.video_id,
            object_type=object_type,
            start=_resolve_time(from_time, base),
            end=_resolve_time(to_time, base),
            zone=zone,
            color=color,
            direction=direction,
        )
        self._remember(frames)
        return {"count": len(frames), "frames": [_frame_payload(f) for f in frames[:40]]}

    def get_alerts(self, severity=None):
        alerts = db.query_alerts(self.video_id, severity=severity)
        ids = {a["frame_id"] for a in alerts}
        if ids:
            self._remember([f for f in db.query_frames(self.video_id) if f["id"] in ids])
        return {
            "count": len(alerts),
            "alerts": [
                {
                    "rule": a["rule"],
                    "severity": a["severity"],
                    "message": a["message"],
                    "action": a["action"],
                    "frame_id": a["frame_id"],
                    "time": a["ts"].strftime("%H:%M:%S") if a.get("ts") else None,
                    "zone": a.get("zone"),
                }
                for a in alerts
            ],
        }

    def get_overview(self):
        video = db.get_video(self.video_id) or {}
        frames = db.query_frames(self.video_id)
        alerts = db.query_alerts(self.video_id)
        counts = Counter(o.get("type") for f in frames for o in (f.get("objects") or []))
        return {
            "name": video.get("name"),
            "status": video.get("status"),
            "summary": video.get("summary"),
            "frame_count": len(frames),
            "start": frames[0]["ts"].isoformat() if frames else None,
            "end": frames[-1]["ts"].isoformat() if frames else None,
            "zones": sorted({f["zone"] for f in frames if f.get("zone")}),
            "frames_with_object": dict(counts),
            "alert_count": len(alerts),
        }

    def call(self, name: str, raw_args: str | None) -> dict:
        fn = {"search_frames": self.search_frames, "get_alerts": self.get_alerts, "get_overview": self.get_overview}.get(name)
        if fn is None:
            return {"error": f"Unknown tool {name}"}
        try:
            args = json.loads(raw_args or "{}") or {}
            return fn(**{k: v for k, v in args.items() if v not in (None, "")})
        except (json.JSONDecodeError, TypeError, AttributeError) as exc:
            return {"error": f"Invalid arguments: {exc}"}


CHAT_SYSTEM = """You are the Doomfly security analyst assistant answering a property owner's questions about one drone video.
Always use the tools to look up facts before answering. Answer only from tool results.
Omit an optional tool argument, or pass null, when you are not filtering by it.
If nothing matches, say so plainly. If a colour filter finds nothing, retry without the colour filter and check the results.
Cite evidence inline as [frame <id> at <HH:MM:SS>].
The system does not recognise identities, so never claim two sightings are the same person.
Direction "towards" means moving towards the camera and "away" means moving away from it.
When recommending an action, use the action stored with the alert.
Keep answers concise and in plain text, without Markdown."""


def _failed_tool(exc: groq.BadRequestError) -> tuple[str, str] | None:
    body = exc.body if isinstance(exc.body, dict) else {}
    error = body.get("error", body) if isinstance(body, dict) else {}
    if not isinstance(error, dict):
        return None
    raw = error.get("failed_generation")
    if error.get("code") != "tool_use_failed" or not isinstance(raw, str):
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    name = data.get("name") if isinstance(data, dict) else None
    if not isinstance(name, str) or not name:
        return None
    args = data.get("arguments", {})
    return name, args if isinstance(args, str) else json.dumps(args or {})


def chat(video_id: UUID, question: str, client: groq.Groq | None = None) -> dict:
    tools = ChatTools(video_id)
    messages: list[dict] = [
        {"role": "system", "content": CHAT_SYSTEM},
        {"role": "user", "content": question},
    ]
    answer = ""
    for round_no in range(MAX_TOOL_ROUNDS + 1):
        final_round = round_no == MAX_TOOL_ROUNDS
        try:
            response = _text_completion(
                messages,
                client,
                tools=TOOLS,
                tool_choice="none" if final_round else ("required" if round_no == 0 else "auto"),
                max_completion_tokens=1500,
            )
        except groq.BadRequestError as exc:
            failed = _failed_tool(exc)
            if failed is None or final_round:
                raise
            name, raw_args = failed
            call_id = f"recovered_{round_no}"
            messages.append(
                {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [{"id": call_id, "type": "function", "function": {"name": name, "arguments": raw_args}}],
                }
            )
            result = tools.call(name, raw_args)
            messages.append({"role": "tool", "tool_call_id": call_id, "content": json.dumps(result, default=str)})
            continue
        msg = response.choices[0].message
        calls = msg.tool_calls or []
        if not calls or final_round:
            answer = (msg.content or "").strip()
            break
        messages.append(
            {
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {"id": c.id, "type": "function", "function": {"name": c.function.name, "arguments": c.function.arguments}}
                    for c in calls
                ],
            }
        )
        for c in calls:
            result = tools.call(c.function.name, c.function.arguments)
            messages.append({"role": "tool", "tool_call_id": c.id, "content": json.dumps(result, default=str)})

    answer = answer.replace("**", "").replace("【", "[").replace("】", "]").replace("\u202f", " ").strip()
    if not answer:
        answer = "I couldn't find an answer in the recorded events."

    cited_ids = []
    for match in re.findall(r"frame\s*#?\s*(\d+)", answer, re.I):
        fid = int(match)
        if fid in tools.seen and fid not in cited_ids:
            cited_ids.append(fid)
    citations = [
        {
            "frame_id": fid,
            "ts": tools.seen[fid]["ts"],
            "sec": tools.seen[fid]["sec"],
            "zone": tools.seen[fid]["zone"],
            "image_url": tools.seen[fid].get("image_url"),
        }
        for fid in cited_ids[:12]
    ]
    return {"answer": answer, "citations": citations}
