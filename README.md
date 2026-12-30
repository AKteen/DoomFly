# Doomfly: Drone Security Analyst Agent
<img width="1774" height="887" alt="Futuristic White Winged D Emblem" src="https://github.com/user-attachments/assets/b1b23514-87b8-4d86-9fe0-760dc93ac00e" />

Doomfly turns a short drone or gate clip, plus its telemetry, into a searchable event log. It raises alerts with a severity and a recommended action, and BUZZ answers questions about what was seen.

## Architecture and flow

![From clip to BUZZ alert](docs/architecture.jpg)

The dashboard sends a clip and telemetry to the API. The backend samples one frame every 2 seconds, matches each frame to a GPS point, and asks a vision model what is in view. Events, alerts, and frame images are stored, then the dashboard shows the summary, alert list, and event log. BUZZ answers from those saved records.

## Tech stack

| Part | Choice |
| --- | --- |
| Frontend | React, Vite, TypeScript, Tailwind CSS, deployed on Vercel |
| Backend | FastAPI, deployed on Render |
| Frame extraction | opencv-python-headless |
| Vision | Groq `qwen/qwen3.8-27b` |
| Summary and chat | Groq `openai/gpt-oss-120b` |
| Database | Supabase Postgres, pooler connection string |
| Frame images | Cloudinary |
| Tests | pytest |

## What you get

- **Event log.** Each sampled frame has a timestamp, offset, zone, detected objects, and a short description. Newest events are at the top.
- **Alerts.** Rules raise night person, loitering, repeat passing, repeat vehicle, and unknown-area alerts. Each alert has a severity and a recommended action.
- **BUZZ.** A question-and-answer drawer for the selected clip. Ask what happened, when, where, and what to do about an alert. Answers cite the frames they use.
- **Simulate.** Run a text scenario when you do not have a video.

Zones come from the drone position: `main_gate`, `driveway`, `parking`, `garden`, `back_gate`, or `unknown` if the point is outside every zone. Night is 22:00 to 06:00, taken from the telemetry start time.

## How to use

Open the dashboard and wait until the header says **Connected**. On the free Render host the first request can take up to a minute while the server wakes.

### Upload a clip

1. Stay on the **Upload** tab.
2. Add the video. Clips can be up to 60 seconds and 50 MB. Supported types: `.mp4`, `.mov`, `.m4v`, `.avi`, `.mkv`, `.webm`.
3. Add telemetry.
   - If you have a telemetry file for that clip, upload the JSON.
   - If you do not, open **Or use sample telemetry** and pick a sample. The samples are GPS tracks over the main gate. They are enough to place the clip on the property when you only want to try the app.
4. Click **Analyse clip**.
5. Wait for the progress bar. One analysis runs at a time.
6. Read the summary, then the alerts, then the event log. Filter the log by object, time, or empty frames. Click a timestamp or description to open that frame.

Telemetry JSON looks like this:

```json
{
  "start_time": "2026-12-28T14:00:00",
  "points": [
    { "sec": 0, "lat": 18.5204, "lon": 73.8567, "alt": 20 }
  ]
}
```

`start_time` is the local time of the first frame. Each point is seconds from the start, plus latitude and longitude. Altitude is optional.

### Sample telemetry

| Sample | Start time | What it is for |
| --- | --- | --- |
| Walk past once | 14:00 | Daytime pass. Useful with a quiet or single-pass clip. |
| Walk past at midnight | 00:00 | Same kind of track at night, so a person in view can raise a night alert. |
| Loitering and repeat passing | 15:00 | Longer track for a person who stays or comes back. |
| Bike in and out twice | 16:00 | Track for a vehicle that returns. |

Sample files also live in `demo/telemetry/`.

### Sample video clips

Download the sample clips from this Drive folder, then upload one on the Upload tab:

[Doomfly sample clips](https://drive.google.com/drive/folders/1OIvdZoO_64jTpMc6vROR1yITGeNCrkVq?usp=sharing)

| Clip | What it shows |
| --- | --- |
| `1_no_casualties.mp4` | A quiet clip with no incident. |
| `2_man_standing_at_main_gate.mp4` | A man standing at the main gate. |
| `3_man_passed_several_times_alerting.mp4` | A man passing several times, the case meant to raise an alert. |

Pair any of these with sample telemetry if you do not have a GPS file. Use **Walk past at midnight** when you want the night rule to apply. Use **Loitering and repeat passing** with the standing or repeat-pass clips.

### Simulate

Use **Simulate** when you have no video. Pick a scenario, check the expected result, edit the JSON if you want, and click **Run simulation**. Simulations use the same rules as a real clip, without calling the vision model.

### BUZZ

After an analysis finishes, open **BUZZ** from the tab on the right. The first time, the tab shows **Ask BUZZ** so the drawer is easy to find. While the drawer is open, close it with the X in its header.

BUZZ answers questions about the selected clip only. It can say what was seen, when it happened, which zone it was in, whether any alerts were raised, and what action was recommended. It does not watch a new video. Answers come from the saved events and include frame references you can open.

Useful questions:

- What happened at the gate?
- Were there any alerts?
- Did any vehicles pass by?

BUZZ is available once the analysis status is done. The **i** button in the drawer explains the same thing.

### Other dashboard controls

- The analyses list on the left switches the selected clip. Newest analyses are at the top.
- The sun or moon button in the header switches light and dark theme. The choice is remembered.
- If alerts are empty, the alerts section shows that no alerts were raised for the clip.

## Environment files

Commit only the `.env.example` files. Copy each example to `.env` for local work. `.env` and `.env.production` stay off git.

| File | Purpose | Committed |
| --- | --- | --- |
| `.env` | Local development | No |
| `.env.example` | Placeholder template | Yes |
| `.env.production` | Values for the deployed app | No |

Fill in `backend/.env` before running locally.

- `GROQ_API_KEY`: from the Groq console.
- `DATABASE_URL`: the Supabase pooler connection string. URL-encode special characters in the password.
- `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`: from the Cloudinary dashboard.
- `CORS_ORIGINS`: comma-separated frontend URLs.
- `VITE_API_URL`: the backend base URL, with no trailing slash.

Tables are created automatically when the backend starts.

## Run locally

Backend, Python 3.12:

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

API docs are at http://localhost:8000/docs. Health is at http://localhost:8000/health.

Frontend, Node 20+:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

## Tests

```bash
cd backend
pytest
```

## Demo data

See [demo/README.md](demo/README.md). To load the text simulations into the database:

```bash
cd backend
python -m scripts.preload_demo
```

To try frame extraction and vision on one clip:

```bash
cd backend
python -m scripts.try_vision path/to/clip.mp4
```

## Deploy

### Backend on Render

1. Push this repository to GitHub.
2. In Render, create a Blueprint from the repository. `render.yaml` configures the service.
3. Enter the production values for Groq, the database, Cloudinary, and CORS. Do not commit those files.
4. After the frontend is deployed, set `CORS_ORIGINS` to the Vercel URL.

For a manual web service, set the root directory to `backend`, the build command to `pip install -r requirements.txt`, and the start command to `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.

### Frontend on Vercel

1. Import the repository and set the root directory to `frontend`.
2. Add `VITE_API_URL` with the Render URL, without a trailing slash.
3. Deploy. Redeploy after any change to `VITE_API_URL`, because Vite inlines it at build time.

## Branding

The Doomfly emblem is in `frontend/src/assets/doomfly-mark.png`. The wordmark uses Eurostile Extended Bold, a commercial font that is not bundled. Visitors without it installed see Michroma instead. To serve the exact font to everyone, add a licensed webfont file and reference it in the `@font-face` rule in `frontend/src/index.css`.

## Project layout

```
backend/    FastAPI app, tests and scripts
frontend/   React dashboard
demo/       Sample telemetry, simulation presets, and clip notes
docs/       Report draft, video script, and architecture diagram
```
