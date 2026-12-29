import base64
import json
import logging
import re
import time
from functools import lru_cache
from typing import Any, Literal

import groq
from pydantic import BaseModel, Field, ValidationError, field_validator

from .config import settings

log = logging.getLogger(__name__)

UNREADABLE = "Frame could not be analysed."

ObjectType = Literal["person", "car", "bike", "truck", "other"]
Direction = Literal["towards", "away", "unclear"]

TYPE_ALIASES = {
    "people": "person",
    "man": "person",
    "woman": "person",
    "pedestrian": "person",
    "human": "person",
    "vehicle": "car",
    "suv": "car",
    "sedan": "car",
    "bicycle": "bike",
    "motorcycle": "bike",
    "motorbike": "bike",
    "scooter": "bike",
    "cycle": "bike",
    "lorry": "truck",
    "pickup": "truck",
}
DIRECTION_ALIASES = {
    "toward": "towards",
    "approaching": "towards",
    "in": "towards",
    "entering": "towards",
    "out": "away",
    "leaving": "away",
}

RIDER_PATTERN = re.compile(r"\b(rid(e|es|ing|er)|cycl(ing|ist)|biking|on (a |the )?(bike|bicycle|motorcycle|motorbike|scooter))\b", re.I)


class VisionError(RuntimeError):
    pass


class DetectedObject(BaseModel):
    type: ObjectType
    color: str = "unknown"
    action: str = "unknown"
    direction: Direction = "unclear"

    @field_validator("type", mode="before")
    @classmethod
    def normalise_type(cls, value: Any) -> str:
        if not isinstance(value, str):
            raise ValueError("type must be a string")
        v = value.strip().lower()
        v = TYPE_ALIASES.get(v, v)
        return v if v in ("person", "car", "bike", "truck", "other") else "other"

    @field_validator("color", "action", mode="before")
    @classmethod
    def normalise_text(cls, value: Any) -> str:
        if value is None:
            return "unknown"
        text = " ".join(str(value).strip().lower().split())
        return text[:80] or "unknown"

    @field_validator("direction", mode="before")
    @classmethod
    def normalise_direction(cls, value: Any) -> str:
        v = str(value or "").strip().lower()
        v = DIRECTION_ALIASES.get(v, v)
        return v if v in ("towards", "away", "unclear") else "unclear"


class FrameAnalysis(BaseModel):
    description: str = Field(min_length=1)
    objects: list[DetectedObject] = Field(default_factory=list)

    @field_validator("description", mode="before")
    @classmethod
    def clean_description(cls, value: Any) -> Any:
        return value.strip()[:500] if isinstance(value, str) else value


OUTPUT_INSTRUCTIONS = """Return only a JSON object in this shape:
{"description": "one sentence", "objects": [{"type": "person|car|bike|truck|other", "color": "string", "action": "string", "direction": "towards|away|unclear"}]}

Rules:
- List each visible person or vehicle once. Use an empty objects list when none are present.
- A person riding a bike, bicycle, motorcycle or scooter counts as a single bike object. Do not also list the rider as a person.
- color is the main colour of the clothing or vehicle, as a simple word such as "red".
- action is a short verb phrase such as "walking" or "standing".
- direction is "towards" if moving towards the camera, "away" if moving away from it, otherwise "unclear".
- Do not identify or name anyone."""


def drop_riders(analysis: FrameAnalysis) -> FrameAnalysis:
    """Fold a rider that was listed separately back into the bike."""
    bikes = [o for o in analysis.objects if o.type == "bike"]
    if not bikes:
        return analysis
    kept: list[DetectedObject] = []
    available = list(bikes)
    for obj in analysis.objects:
        if obj.type == "person" and available and RIDER_PATTERN.search(obj.action):
            bike = available.pop(0)
            if bike.direction == "unclear":
                bike.direction = obj.direction
            continue
        kept.append(obj)
    return FrameAnalysis(description=analysis.description, objects=kept)


def parse_analysis(raw: str | dict) -> FrameAnalysis:
    try:
        if isinstance(raw, str):
            text = raw.strip()
            fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
            if fenced:
                text = fenced.group(1)
            data = json.loads(text)
        else:
            data = raw
        if not isinstance(data, dict):
            raise ValueError("expected a JSON object")
        return drop_riders(FrameAnalysis.model_validate(data))
    except (ValueError, ValidationError) as exc:
        raise VisionError(f"Invalid analysis JSON: {exc}") from exc


@lru_cache(maxsize=1)
def get_client() -> groq.Groq:
    if not settings.groq_api_key:
        raise RuntimeError("GROQ_API_KEY is not set.")
    # Retries are handled here so rate-limit waits are explicit.
    return groq.Groq(api_key=settings.groq_api_key, max_retries=0, timeout=60)


def _retry_delay(exc: groq.APIStatusError, attempt: int) -> float:
    header = exc.response.headers.get("retry-after") if exc.response is not None else None
    try:
        if header:
            return min(float(header) + 0.5, 60)
    except ValueError:
        pass
    return min(2 ** (attempt + 1), 30)


def complete(client: groq.Groq | None = None, attempts: int = 6, **kwargs) -> Any:
    """Call Groq chat completions, retrying rate limits and transient failures."""
    client = client or get_client()
    for attempt in range(attempts):
        last = attempt == attempts - 1
        try:
            return client.chat.completions.create(**kwargs)
        except groq.RateLimitError as exc:
            if last:
                raise
            delay = _retry_delay(exc, attempt)
            log.warning("Groq rate limit, retrying in %.1fs", delay)
            time.sleep(delay)
        except groq.InternalServerError:
            if last:
                raise
            time.sleep(2 ** attempt)
        except groq.APIConnectionError:
            if last:
                raise
            time.sleep(2 ** attempt)


def analyse_frame(jpeg: bytes, zone: str, client: groq.Groq | None = None, tries: int = 2) -> FrameAnalysis:
    image = base64.b64encode(jpeg).decode()
    prompt = (
        f"You are reviewing a frame from a property security drone camera. "
        f"The camera is over the zone: {zone}.\n\n{OUTPUT_INSTRUCTIONS}"
    )
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image}"}},
            ],
        }
    ]
    error: Exception | None = None
    for _ in range(tries):
        try:
            response = complete(
                client,
                model=settings.vision_model,
                messages=messages,
                temperature=0.2,
                max_completion_tokens=600,
                response_format={"type": "json_object"},
                reasoning_effort="none",
            )
            return parse_analysis(response.choices[0].message.content or "")
        except VisionError as exc:
            error = exc
        except groq.BadRequestError as exc:
            # Groq reports failed JSON generation as a 400.
            if "json" not in str(exc).lower():
                raise
            error = exc
    raise VisionError(f"Vision model returned invalid output: {error}")
