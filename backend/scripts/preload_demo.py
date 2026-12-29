"""Load the demo scenarios into the database.

Usage (from backend/): python -m scripts.preload_demo [--simulate] [--only walk_past]

Each scenario uses its recorded clip from demo/clips when present, otherwise its simulation preset.
Scenarios that are already loaded are skipped.
"""

import argparse
import json
import shutil
import tempfile
from pathlib import Path

from app import db, pipeline, video
from app.config import BACKEND_DIR, settings
from app.telemetry import Telemetry

DEMO_DIR = BACKEND_DIR.parent / "demo"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--simulate", action="store_true", help="Always use the simulation presets")
    parser.add_argument("--only", help="Load a single scenario id")
    args = parser.parse_args()

    scenarios = json.loads((DEMO_DIR / "scenarios.json").read_text(encoding="utf-8"))
    db.init_db()
    try:
        existing = {v["name"] for v in db.list_videos(limit=500) if v["status"] == "done"}
        for s in scenarios:
            if args.only and s["id"] != args.only:
                continue
            name = f"Demo: {s['name']}"
            if name in existing:
                print(f"Skipping {name}: already loaded")
                continue

            clip = DEMO_DIR / s["clip"]
            if clip.exists() and not args.simulate:
                telemetry = Telemetry.model_validate_json((DEMO_DIR / s["telemetry"]).read_bytes())
                duration = video.get_duration(str(clip))
                if duration > settings.max_video_seconds + 0.5:
                    print(f"Skipping {name}: clip is {duration:.0f}s, over the limit")
                    continue
                # The pipeline deletes its input, so work on a copy.
                tmp = Path(tempfile.mkdtemp()) / clip.name
                shutil.copy(clip, tmp)
                total = len(video.sample_times(duration, settings.frame_interval_sec))
                row = db.create_video(name, total)
                print(f"Processing {name} from {clip.name} ({total} frames)")
                pipeline.process_video(row["id"], str(tmp), telemetry)
                shutil.rmtree(tmp.parent, ignore_errors=True)
            else:
                sim = json.loads((DEMO_DIR / s["simulate"]).read_text(encoding="utf-8"))
                telemetry = Telemetry.model_validate(sim["telemetry"])
                items = [(f["sec"], f["text"]) for f in sim["frames"]]
                row = db.create_video(name, len(items))
                print(f"Simulating {name} ({len(items)} frames)")
                pipeline.process_simulation(row["id"], items, telemetry)

            result = db.get_video(row["id"])
            alerts = [a["rule"] for a in db.query_alerts(row["id"])]
            print(f"  {result['status']}: alerts={alerts or 'none'} (expected: {s['expect']})")
            if result["status"] == "failed":
                print(f"  {result['summary']}")
    finally:
        db.close_db()


if __name__ == "__main__":
    main()
