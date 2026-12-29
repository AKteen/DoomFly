import threading
from contextlib import contextmanager
from datetime import datetime
from uuid import UUID

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from .config import settings

SCHEMA = """
create table if not exists videos (
  id uuid primary key default gen_random_uuid(),
  name text, status text, done int default 0, total int default 0,
  summary text, created_at timestamptz default now()
);
create table if not exists frames (
  id bigserial primary key,
  video_id uuid references videos(id) on delete cascade,
  sec real, ts timestamp, zone text, image_url text,
  description text, objects jsonb default '[]'
);
create table if not exists alerts (
  id bigserial primary key,
  video_id uuid references videos(id) on delete cascade,
  frame_id bigint references frames(id) on delete cascade,
  rule text, severity text, message text, action text
);
create index if not exists frames_video_ts_idx on frames (video_id, ts);
create index if not exists frames_objects_idx on frames using gin (objects);
alter table videos enable row level security;
alter table frames enable row level security;
alter table alerts enable row level security;
"""


class DatabaseUnavailable(RuntimeError):
    pass


_pool: ConnectionPool | None = None
_lock = threading.Lock()


def init_db() -> None:
    global _pool
    with _lock:
        if _pool is not None:
            return
        if not settings.database_url:
            raise DatabaseUnavailable("DATABASE_URL is not set.")
        pool = ConnectionPool(
            settings.database_url,
            min_size=1,
            max_size=5,
            timeout=15,
            open=False,
            check=ConnectionPool.check_connection,
            # The Supabase transaction pooler does not support prepared statements.
            kwargs={"row_factory": dict_row, "prepare_threshold": None, "connect_timeout": 10},
        )
        try:
            pool.open(wait=True, timeout=15)
            with pool.connection() as conn:
                conn.execute(SCHEMA)
        except Exception as exc:
            pool.close()
            raise DatabaseUnavailable(f"Could not connect to the database: {exc}") from exc
        _pool = pool


def close_db() -> None:
    global _pool
    with _lock:
        if _pool is not None:
            _pool.close()
            _pool = None


@contextmanager
def _conn():
    if _pool is None:
        init_db()
    with _pool.connection() as conn:
        yield conn


def create_video(name: str, total: int, status: str = "queued") -> dict:
    with _conn() as conn:
        return conn.execute(
            "insert into videos (name, status, total) values (%s, %s, %s) returning *",
            (name, status, total),
        ).fetchone()


def update_video(video_id: UUID, **fields) -> None:
    allowed = {"status", "done", "total", "summary"}
    if not fields or not set(fields) <= allowed:
        raise ValueError("Invalid video fields")
    assignments = ", ".join(f"{k} = %s" for k in fields)
    with _conn() as conn:
        conn.execute(f"update videos set {assignments} where id = %s", (*fields.values(), video_id))


def list_videos(limit: int = 50) -> list[dict]:
    with _conn() as conn:
        return conn.execute(
            "select * from videos order by created_at desc limit %s", (limit,)
        ).fetchall()


def get_video(video_id: UUID) -> dict | None:
    with _conn() as conn:
        return conn.execute("select * from videos where id = %s", (video_id,)).fetchone()


def fail_stale_videos() -> None:
    """Jobs run in-process, so anything still running at startup was lost."""
    with _conn() as conn:
        conn.execute(
            "update videos set status = 'failed', summary = 'Processing was interrupted by a server restart.' "
            "where status in ('queued', 'processing')"
        )


def insert_frame(
    video_id: UUID,
    sec: float,
    ts: datetime,
    zone: str,
    image_url: str | None,
    description: str,
    objects: list[dict],
) -> dict:
    with _conn() as conn:
        return conn.execute(
            "insert into frames (video_id, sec, ts, zone, image_url, description, objects) "
            "values (%s, %s, %s, %s, %s, %s, %s) returning *",
            (video_id, sec, ts, zone, image_url, description, Jsonb(objects)),
        ).fetchone()


def query_frames(
    video_id: UUID | None = None,
    object_type: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    zone: str | None = None,
    color: str | None = None,
    direction: str | None = None,
    limit: int = 500,
) -> list[dict]:
    clauses, params = [], []
    if video_id is not None:
        clauses.append("video_id = %s")
        params.append(video_id)
    match = {
        k: v.strip().lower()
        for k, v in (("type", object_type), ("color", color), ("direction", direction))
        if v and v.strip()
    }
    if match:
        clauses.append("objects @> %s")
        params.append(Jsonb([match]))
    if start is not None:
        clauses.append("ts >= %s")
        params.append(start.replace(tzinfo=None))
    if end is not None:
        clauses.append("ts <= %s")
        params.append(end.replace(tzinfo=None))
    if zone:
        clauses.append("zone = %s")
        params.append(zone.strip().lower())
    where = f"where {' and '.join(clauses)}" if clauses else ""
    with _conn() as conn:
        return conn.execute(
            f"select * from frames {where} order by ts, sec, id limit %s", (*params, limit)
        ).fetchall()


def insert_alert(video_id: UUID, frame_id: int, rule: str, severity: str, message: str, action: str) -> dict:
    with _conn() as conn:
        return conn.execute(
            "insert into alerts (video_id, frame_id, rule, severity, message, action) "
            "values (%s, %s, %s, %s, %s, %s) returning *",
            (video_id, frame_id, rule, severity, message, action),
        ).fetchone()


def query_alerts(video_id: UUID | None = None, severity: str | None = None, limit: int = 200) -> list[dict]:
    clauses, params = [], []
    if video_id is not None:
        clauses.append("a.video_id = %s")
        params.append(video_id)
    if severity:
        clauses.append("a.severity = %s")
        params.append(severity.strip().lower())
    where = f"where {' and '.join(clauses)}" if clauses else ""
    with _conn() as conn:
        return conn.execute(
            "select a.*, f.ts, f.sec, f.zone, f.image_url from alerts a "
            f"left join frames f on f.id = a.frame_id {where} order by f.ts, a.id limit %s",
            (*params, limit),
        ).fetchall()
