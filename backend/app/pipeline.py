import io
import logging
import os
from collections.abc import Iterable
from uuid import UUID

import cloudinary
import cloudinary.uploader

from . import agent, db, rules, video, vision
from .config import settings
from .telemetry import Telemetry, timestamp_at, zone_at

log = logging.getLogger(__name__)


def upload_image(jpeg: bytes, video_id: UUID, sec: float) -> str | None:
    if not settings.cloudinary_enabled:
        return None
    cloudinary.config(
        cloud_name=settings.cloudinary_cloud_name,
        api_key=settings.cloudinary_api_key,
        api_secret=settings.cloudinary_api_secret,
        secure=True,
    )
    try:
        result = cloudinary.uploader.upload(
            io.BytesIO(jpeg),
            folder=f"doomfly/{video_id}",
            public_id=f"frame_{int(sec * 1000):06d}",
            resource_type="image",
            overwrite=True,
        )
        return result.get("secure_url")
    except Exception:
        log.exception("Cloudinary upload failed for %s at %ss", video_id, sec)
        return None


def _store_frame(
    video_id: UUID,
    telemetry: Telemetry,
    sec: float,
    analysis: vision.FrameAnalysis | None,
    image_url: str | None,
) -> dict:
    description = analysis.description if analysis else vision.UNREADABLE
    objects = [o.model_dump() for o in analysis.objects] if analysis else []
    return db.insert_frame(
        video_id, sec, timestamp_at(telemetry, sec), zone_at(telemetry, sec), image_url, description, objects
    )


def _to_observation(frame: dict) -> rules.Observation:
    return rules.Observation(
        frame_id=frame["id"],
        sec=frame["sec"],
        ts=frame["ts"],
        zone=frame["zone"],
        objects=frame["objects"] or [],
        readable=frame["description"] != vision.UNREADABLE,
    )


class _AlertWriter:
    """Re-evaluates rules as frames arrive and saves only new alerts."""

    def __init__(self, video_id: UUID):
        self.video_id = video_id
        self.saved: set[tuple[int, str]] = set()

    def update(self, frames: list[dict]) -> None:
        for alert in rules.evaluate([_to_observation(f) for f in frames]):
            key = (alert.frame_id, alert.rule)
            if key in self.saved:
                continue
            db.insert_alert(self.video_id, alert.frame_id, alert.rule, alert.severity, alert.message, alert.action)
            self.saved.add(key)


def _finish(video_id: UUID, frames: list[dict]) -> None:
    if not frames:
        raise RuntimeError("No frames were processed.")
    if all(f["description"] == vision.UNREADABLE for f in frames):
        raise RuntimeError("None of the frames could be analysed.")
    summary = agent.summarise(frames, db.query_alerts(video_id))
    db.update_video(video_id, status="done", done=len(frames), total=len(frames), summary=summary)


def _fail(video_id: UUID, exc: Exception) -> None:
    log.exception("Processing failed for %s", video_id)
    try:
        db.update_video(video_id, status="failed", summary=f"Processing failed: {exc}"[:500])
    except Exception:
        log.exception("Could not mark %s as failed", video_id)


def process_video(video_id: UUID, path: str, telemetry: Telemetry) -> None:
    try:
        db.update_video(video_id, status="processing")
        frames: list[dict] = []
        writer = _AlertWriter(video_id)
        for frame in video.extract_frames(path, settings.frame_interval_sec):
            zone = zone_at(telemetry, frame.sec)
            try:
                analysis = vision.analyse_frame(frame.jpeg, zone)
            except vision.VisionError as exc:
                log.warning("Skipping analysis at %ss: %s", frame.sec, exc)
                analysis = None
            image_url = upload_image(frame.jpeg, video_id, frame.sec)
            frames.append(_store_frame(video_id, telemetry, frame.sec, analysis, image_url))
            writer.update(frames)
            db.update_video(video_id, done=len(frames))
        _finish(video_id, frames)
    except Exception as exc:
        _fail(video_id, exc)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def process_simulation(video_id: UUID, text_frames: Iterable[tuple[float, str]], telemetry: Telemetry) -> None:
    try:
        db.update_video(video_id, status="processing")
        items = sorted(text_frames, key=lambda item: item[0])
        frames: list[dict] = []
        writer = _AlertWriter(video_id)
        for i in range(0, len(items), agent.PARSE_BATCH):
            batch = items[i : i + agent.PARSE_BATCH]
            analyses = agent.parse_text_frames([text for _, text in batch])
            for (sec, _), analysis in zip(batch, analyses):
                frames.append(_store_frame(video_id, telemetry, sec, analysis, None))
            writer.update(frames)
            db.update_video(video_id, done=len(frames))
        _finish(video_id, frames)
    except Exception as exc:
        _fail(video_id, exc)
