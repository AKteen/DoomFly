# Doomfly: Drone Security Analyst Agent

> Draft. Fill in the bracketed sections and export to PDF before uploading to Drive.

- Live app: [Vercel URL]
- API: [Render URL]/docs
- Repository: https://github.com/AKteen/doomsfly

## 1. Problem

A property owner with a security camera or drone at the gate rarely has time to watch footage. Doomfly reads a short clip with its telemetry, records what happened, warns about anything unusual, and answers questions in plain language.

## 2. What it does

1. **Searchable events.** One frame every 2 seconds is matched to the drone's position, assigned a zone, and described by a vision model. Each frame is stored with a timestamp, zone, image and detected objects.
2. **Alerts.** Five rules raise alerts with a severity and a recommended action.
3. **Questions.** A chat agent looks up the stored events and alerts and answers with references to specific frames.

## 3. Architecture

```
React (Vercel) -> FastAPI (Render) -> BackgroundTask
  video -> OpenCV -> telemetry lookup -> zone -> Qwen vision -> Cloudinary + Supabase Postgres -> rules -> alerts -> summary
Chat -> gpt-oss-120b tool calls -> query functions -> Postgres
```

| Part | Choice |
| --- | --- |
| Frontend | React, Vite, TypeScript, Tailwind CSS on Vercel |
| Backend | FastAPI on Render |
| Frame extraction | opencv-python-headless |
| Vision | Groq `qwen/qwen3.8-27b`, reasoning disabled |
| Text parsing, summary, chat | Groq `openai/gpt-oss-120b` |
| Database | Supabase Postgres |
| Images | Cloudinary |

## 4. Design decisions

- **Structured vision output.** The model returns JSON that is validated before storage. Invalid output is retried once; a frame that still fails is marked unreadable and ignored by the rules.
- **Zones by distance.** Each zone is a circle on the map. The haversine distance from the drone's position decides the zone, and anything outside every zone is `unknown`.
- **Pure rule engine.** `rules.py` has no database or network access, so every rule is unit tested directly.
- **Visits.** A new visit starts only after two consecutive sampled frames without that object, so one missed detection does not create a false visit.
- **Alert cooldown.** The same rule in the same zone is saved at most once per 60 seconds.
- **Grounded chat.** The chat model must call a query tool before answering. It cannot write SQL itself, and every query is scoped to the selected video.
- **Simulation.** `POST /simulate` accepts text descriptions in place of images and runs them through the same storage and rules.
- **Rate limits.** Groq 429 responses are retried using the `retry-after` header.

## 5. Rules

| Rule | Condition | Severity |
| --- | --- | --- |
| Night person | Person between 22:00 and 06:00 | High |
| Loitering | Person in the same zone for 20 s or more | Medium |
| Repeat passing | Three or more person visits in one clip | High |
| Repeat vehicle | Same vehicle type and colour returns | Low |
| Unknown area | Person outside known zones | Medium |

## 6. Testing

The pytest suite covers the rules, telemetry, frame extraction, vision validation, retries, the API and chat, with external services mocked.

[Add results from the real demo clips: expected versus observed alerts, processing time per clip.]

## 7. Limitations

- Uploads are limited to 60 seconds and 50 MB, and one video is processed at a time.
- Jobs run in FastAPI background tasks and are lost if the server restarts. A production version would use Celery and Redis.
- There is no face or identity recognition. Repeated visits mean "a person", not necessarily the same person.
- Zones use the drone's position and assume the camera looks down at that spot.
- Direction is relative to the camera and assumes a fixed view from inside the gate.
- Telemetry is simulated, and processing is near real time rather than live streaming.
- Frames are sent to Groq and Cloudinary, so only people who consent should be filmed.
- Free tiers: Render sleeps when idle, Supabase can pause, and Groq rate limits requests.
- The API has no user accounts, so anyone with the link can see and add analyses.

## 8. Build process

[Summarise DEVLOG.md: what you asked the coding agent, what it got wrong, and what you changed.]

## 9. Next steps

- A durable job queue and parallel frame analysis.
- User accounts and per-property zones.
- Live streaming input and real drone telemetry.
- Notifications by SMS or email for high-severity alerts.
