# Drone Security Analyst Agent: Build Plan

Deadline: about 29 Dec 2026 (check the exact time in the email).

## 1. Feature spec

Value: a property owner learns what happened at the gate, and gets warned, without watching footage.

Key requirements

1. Turn video + telemetry into searchable, timestamped events.
2. Raise alerts with a severity and a recommended action.
3. Answer questions about what was seen.

## 2. Stack

| Part | Choice |
| --- | --- |
| Frontend | React (Vite), Vercel |
| Backend | FastAPI, Render |
| Video | opencv-python-headless |
| Vision | Groq qwen/qwen3.8-27b |
| Text parsing, summary, chat | Groq openai/gpt-oss-120b |
| Database | Supabase Postgres (pooler connection string) |
| Images | Cloudinary |
| Tests | pytest |

## 3. Architecture

```
React -> FastAPI -> BackgroundTask:
  video -> OpenCV (1 frame / 2 s) -> telemetry lookup -> zone
        -> VLM (image + zone) -> Cloudinary + Postgres -> rules -> alerts
Chat -> gpt-oss tool calls -> query functions -> Postgres
```

## 4. Folder structure

```
backend/
  app/
    main.py        # routes
    config.py      # env variables
    db.py          # tables and queries
    video.py       # frame extraction
    telemetry.py   # lookup by second, zones (haversine)
    vision.py      # VLM call, retries, JSON validation
    rules.py       # pure functions, no DB or API calls
    pipeline.py    # joins the steps
    agent.py       # chat tools and summary
  tests/
frontend/src/
demo/              # clips + telemetry JSON
```

## 5. Data

```sql
create table videos (
  id uuid primary key default gen_random_uuid(),
  name text, status text, done int default 0, total int default 0,
  summary text, created_at timestamptz default now()
);
create table frames (
  id bigserial primary key,
  video_id uuid references videos(id) on delete cascade,
  sec real, ts timestamp, zone text, image_url text,
  description text, objects jsonb default '[]'
);
create table alerts (
  id bigserial primary key,
  video_id uuid references videos(id) on delete cascade,
  frame_id bigint references frames(id) on delete cascade,
  rule text, severity text, message text, action text
);
create index on frames (video_id, ts);
create index on frames using gin (objects);
alter table videos enable row level security;
alter table frames enable row level security;
alter table alerts enable row level security;
```

Telemetry file (simulated):

```json
{"start_time": "2026-12-28T14:00:00",
 "points": [{"sec": 0, "lat": 18.5204, "lon": 73.8567, "alt": 20}]}
```

VLM output:

```json
{"description": "one sentence",
 "objects": [{"type": "person|car|bike|truck|other", "color": "string",
              "action": "string", "direction": "towards|away|unclear"}]}
```

Prompt rule: a person riding a bike counts as bike only.

## 6. Rules

| Rule | Condition | Severity |
| --- | --- | --- |
| Night person | person, 22:00 to 06:00 | High |
| Loitering | person in same zone 20 s or more | Medium |
| Repeat passing | 3+ person visits in one clip | High |
| Repeat vehicle | same type and colour returns | Low |
| Unknown area | person in unknown zone | Medium |

A new visit starts after 2+ sampled frames without that object. Save the same rule + zone at most once per 60 s.

## 7. API

- POST /videos (video + telemetry) returns video_id
- GET /videos, GET /videos/{id} (status, progress, summary)
- GET /frames?video_id=&object=&from=&to=
- GET /alerts?video_id=
- POST /chat (video_id, question)
- POST /simulate (text frames + telemetry, same rules)

## 8. Limits and limitations

- Uploads: 60 s and a size cap. Process one video at a time.
- Free tiers: Render sleeps, Supabase can pause, Groq rate limits. Retry on 429.
- Turn VLM reasoning down if the Groq docs allow it, to save tokens.
- BackgroundTasks lose running jobs on restart. Production: Celery + Redis.
- No face or identity recognition: visits mean "a person", not "the same person".
- Zones use drone position and assume the camera looks down at that spot.
- Entry/exit direction assumes a fixed camera inside the gate.
- Telemetry is simulated. Near real time, not live streaming.
- Frames go to Groq and Cloudinary, so film only people who agree.

## 9. Cursor phases

Start each with: "Read PLAN.md. Build only phase N. Explain your choices, then stop."

| Phase | Build | Done when | Hours |
| --- | --- | --- | --- |
| 1 | video.py, vision.py script | a clip prints valid JSON | 1.5 |
| 2 | telemetry.py, zones | gate point returns main_gate | 1 |
| 3 | schema, Cloudinary, pipeline.py | rows and images saved | 2 |
| 4 | rules.py + tests | all tests pass | 2 |
| 5 | API, /simulate | works from /docs | 2 |
| 6 | dashboard: upload, alerts, frames, filters | usable end to end | 3 |
| 7 | summary and chat | answers match the DB | 2 |
| 8 | deploy, preload demo clips | works in a private window | 1.5 |
| 9 | report and video | 3 links open for anyone | 4 |

If short on time, simplify phases 6 and 7. Do not cut phase 9.

Tests: bike logged; night alert at 00:01; none at 14:00; loitering at 20 s; 3 visits alert; unknown zone; empty frame; bad VLM JSON.

## 10. Demo clips

1. Walks past once, 15 s: log only. Re-run with a midnight start for the night alert.
2. Passes 3 times, stands 25 s once, 60 s: loitering and repeat passing.
3. Bike in and out twice: direction and repeat vehicle.

## 11. Submission

- Deployed link, report (Drive), video (5 to 8 min, your voice), all viewable by anyone.
- Video: about 80% demo, 20% process.
- From the first prompt, keep a log: what you asked, what Cursor got wrong, what you changed.
