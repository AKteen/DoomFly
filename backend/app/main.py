import logging
import os
import tempfile
import threading
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from uuid import UUID

import groq
from fastapi import BackgroundTasks, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError

from . import agent, db, pipeline, video
from .config import settings
from .telemetry import Telemetry

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)

VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm"}
MAX_TELEMETRY_BYTES = 1_000_000
MAX_SIM_FRAMES = 60

# Only one job runs at a time.
_job_lock = threading.Lock()


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        db.init_db()
        db.fail_stale_videos()
    except db.DatabaseUnavailable as exc:
        log.error("%s", exc)
    yield
    db.close_db()


app = FastAPI(title="Doomfly API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.exception_handler(db.DatabaseUnavailable)
async def database_unavailable(_, exc: db.DatabaseUnavailable):
    log.error("%s", exc)
    return JSONResponse(status_code=503, content={"detail": "The database is unavailable. Check DATABASE_URL."})


def _require_groq() -> None:
    if not settings.groq_api_key:
        raise HTTPException(503, "GROQ_API_KEY is not configured on the server.")


def _acquire_job() -> None:
    if not _job_lock.acquire(blocking=False):
        raise HTTPException(409, "Another video is being processed. Try again when it finishes.")


def _run_job(fn, *args) -> None:
    try:
        fn(*args)
    finally:
        _job_lock.release()


def _get_video_or_404(video_id: UUID) -> dict:
    found = db.get_video(video_id)
    if not found:
        raise HTTPException(404, "Video not found.")
    return found


@app.get("/health")
def health():
    return {
        "status": "ok",
        "busy": _job_lock.locked(),
        "configured": {
            "database": bool(settings.database_url),
            "groq": bool(settings.groq_api_key),
            "cloudinary": settings.cloudinary_enabled,
        },
    }


def _save_upload(upload: UploadFile) -> str:
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in VIDEO_EXTENSIONS:
        raise HTTPException(415, f"Unsupported video type. Use one of: {', '.join(sorted(VIDEO_EXTENSIONS))}.")
    limit = settings.max_upload_mb * 1024 * 1024
    fd, path = tempfile.mkstemp(suffix=suffix)
    size = 0
    try:
        with os.fdopen(fd, "wb") as out:
            while chunk := upload.file.read(1024 * 1024):
                size += len(chunk)
                if size > limit:
                    raise HTTPException(413, f"Video is larger than {settings.max_upload_mb} MB.")
                out.write(chunk)
        if size == 0:
            raise HTTPException(400, "The video file is empty.")
    except BaseException:
        os.remove(path)
        raise
    return path


def _read_telemetry(upload: UploadFile) -> Telemetry:
    raw = upload.file.read(MAX_TELEMETRY_BYTES + 1)
    if len(raw) > MAX_TELEMETRY_BYTES:
        raise HTTPException(413, "Telemetry file is too large.")
    try:
        return Telemetry.model_validate_json(raw)
    except ValidationError as exc:
        first = exc.errors()[0]
        loc = ".".join(str(p) for p in first["loc"])
        raise HTTPException(422, f"Invalid telemetry JSON at {loc or 'root'}: {first['msg']}")


@app.post("/videos", status_code=202)
def upload_video(
    background: BackgroundTasks,
    video_file: UploadFile = File(..., alias="video"),
    telemetry_file: UploadFile = File(..., alias="telemetry"),
):
    _require_groq()
    telemetry = _read_telemetry(telemetry_file)
    _acquire_job()
    path = None
    try:
        path = _save_upload(video_file)
        try:
            duration = video.get_duration(path)
        except video.VideoError as exc:
            raise HTTPException(400, str(exc))
        # Allow a little slack for container rounding.
        if duration > settings.max_video_seconds + 0.5:
            raise HTTPException(413, f"Video is {duration:.0f}s long. The limit is {settings.max_video_seconds:.0f}s.")
        total = len(video.sample_times(duration, settings.frame_interval_sec))
        created = db.create_video(Path(video_file.filename or "video").name[:200], total)
        background.add_task(_run_job, pipeline.process_video, created["id"], path, telemetry)
    except BaseException:
        if path and os.path.exists(path):
            os.remove(path)
        _job_lock.release()
        raise
    return {"video_id": created["id"], "status": created["status"], "total": total}


@app.get("/videos")
def list_videos():
    return db.list_videos()


@app.get("/videos/{video_id}")
def get_video(video_id: UUID):
    return _get_video_or_404(video_id)


@app.get("/frames")
def get_frames(
    video_id: UUID | None = None,
    object: str | None = Query(None, description="person, car, bike, truck or other"),
    from_: datetime | None = Query(None, alias="from"),
    to: datetime | None = None,
):
    return db.query_frames(video_id, object_type=object, start=from_, end=to)


@app.get("/alerts")
def get_alerts(video_id: UUID | None = None):
    return db.query_alerts(video_id)


class ChatRequest(BaseModel):
    video_id: UUID
    question: str = Field(min_length=1, max_length=1000)


@app.post("/chat")
def chat(req: ChatRequest):
    _require_groq()
    _get_video_or_404(req.video_id)
    try:
        return agent.chat(req.video_id, req.question.strip())
    except groq.RateLimitError:
        raise HTTPException(429, "The AI service is rate limited. Try again in a moment.")
    except groq.APIError:
        log.exception("Chat failed")
        raise HTTPException(502, "The AI service could not answer right now.")


class SimFrame(BaseModel):
    sec: float = Field(ge=0)
    text: str = Field(min_length=1, max_length=500)


class SimulateRequest(BaseModel):
    name: str = Field("Simulation", min_length=1, max_length=200)
    telemetry: Telemetry
    frames: list[SimFrame] = Field(min_length=1, max_length=MAX_SIM_FRAMES)


@app.post("/simulate", status_code=202)
def simulate(req: SimulateRequest, background: BackgroundTasks):
    _require_groq()
    if max(f.sec for f in req.frames) > settings.max_video_seconds:
        raise HTTPException(422, f"Simulated frames must be within {settings.max_video_seconds:.0f}s.")
    _acquire_job()
    try:
        created = db.create_video(req.name, len(req.frames))
        items = [(f.sec, f.text) for f in req.frames]
        background.add_task(_run_job, pipeline.process_simulation, created["id"], items, req.telemetry)
    except BaseException:
        _job_lock.release()
        raise
    return {"video_id": created["id"], "status": created["status"], "total": len(req.frames)}
