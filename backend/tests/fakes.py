import json
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace


class FakeDB:
    """In-memory stand-in for app.db."""

    def __init__(self):
        self.videos: dict = {}
        self.frames: list[dict] = []
        self.alerts: list[dict] = []

    def install(self, monkeypatch, db):
        for name in (
            "init_db", "close_db", "fail_stale_videos", "create_video", "update_video",
            "list_videos", "get_video", "insert_frame", "query_frames", "insert_alert", "query_alerts",
        ):
            monkeypatch.setattr(db, name, getattr(self, name))

    def init_db(self):
        pass

    def close_db(self):
        pass

    def fail_stale_videos(self):
        pass

    def create_video(self, name, total, status="queued"):
        vid = uuid.uuid4()
        row = {"id": vid, "name": name, "status": status, "done": 0, "total": total,
               "summary": None, "created_at": datetime.now(timezone.utc)}
        self.videos[vid] = row
        return dict(row)

    def update_video(self, video_id, **fields):
        self.videos[video_id].update(fields)

    def list_videos(self, limit=50):
        return [dict(v) for v in reversed(list(self.videos.values()))][:limit]

    def get_video(self, video_id):
        row = self.videos.get(video_id)
        return dict(row) if row else None

    def insert_frame(self, video_id, sec, ts, zone, image_url, description, objects):
        row = {"id": len(self.frames) + 1, "video_id": video_id, "sec": sec, "ts": ts, "zone": zone,
               "image_url": image_url, "description": description, "objects": objects}
        self.frames.append(row)
        return dict(row)

    def query_frames(self, video_id=None, object_type=None, start=None, end=None, zone=None,
                     color=None, direction=None, limit=500):
        match = {k: v for k, v in (("type", object_type), ("color", color), ("direction", direction)) if v}
        out = []
        for f in self.frames:
            if video_id is not None and f["video_id"] != video_id:
                continue
            if match and not any(all(o.get(k) == v for k, v in match.items()) for o in f["objects"]):
                continue
            if start and f["ts"] < start.replace(tzinfo=None):
                continue
            if end and f["ts"] > end.replace(tzinfo=None):
                continue
            if zone and f["zone"] != zone:
                continue
            out.append(dict(f))
        return sorted(out, key=lambda f: (f["ts"], f["sec"]))[:limit]

    def insert_alert(self, video_id, frame_id, rule, severity, message, action):
        row = {"id": len(self.alerts) + 1, "video_id": video_id, "frame_id": frame_id, "rule": rule,
               "severity": severity, "message": message, "action": action}
        self.alerts.append(row)
        return dict(row)

    def query_alerts(self, video_id=None, severity=None, limit=200):
        frames = {f["id"]: f for f in self.frames}
        out = []
        for a in self.alerts:
            if video_id is not None and a["video_id"] != video_id:
                continue
            if severity and a["severity"] != severity:
                continue
            f = frames[a["frame_id"]]
            out.append({**a, "ts": f["ts"], "sec": f["sec"], "zone": f["zone"], "image_url": f["image_url"]})
        return out[:limit]


def completion(content=None, tool_calls=None):
    message = SimpleNamespace(content=content, tool_calls=tool_calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def tool_call(name, args, call_id="call_1"):
    return SimpleNamespace(id=call_id, function=SimpleNamespace(name=name, arguments=json.dumps(args)))


class FakeGroq:
    """Returns queued responses, or computes them with a handler."""

    def __init__(self, responses=None, handler=None):
        self.responses = list(responses or [])
        self.handler = handler
        self.calls: list[dict] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        result = self.handler(kwargs) if self.handler else self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result
