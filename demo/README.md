# Demo data

## Sample clips

Download these from the [Doomfly sample clips](https://drive.google.com/drive/folders/1OIvdZoO_64jTpMc6vROR1yITGeNCrkVq?usp=sharing) folder and upload them from the dashboard. Pair each clip with its own telemetry if you have it. Otherwise choose a sample telemetry track in the Upload tab.

| File | What it shows |
| --- | --- |
| `1_no_casualties.mp4` | A quiet clip with no incident. |
| `2_man_standing_at_main_gate.mp4` | A man standing at the main gate. |
| `3_man_passed_several_times_alerting.mp4` | A man passing several times, the case meant to raise an alert. |

Only use footage of people who agree to appear. Frames are sent to Groq and Cloudinary.

## Recorded scenario names

The older scenario list expected these local filenames in `clips/`. Those recordings are optional now that the Drive clips are available.

| File | Length | What to film | Expected result |
| --- | --- | --- | --- |
| `clip1_walk_past.mp4` | 15 s | One person walks past once | No alert. With `telemetry/walk_past_night.json`, a night person alert |
| `clip2_loiter_repeat.mp4` | 60 s | A person passes three times and stands still for about 25 s once | Loitering and repeat passing alerts |
| `clip3_bike_twice.mp4` | about 30 s | The same bike rides in and out twice | Direction is logged and a repeat vehicle alert is raised |

Leave at least 5 seconds with nobody in view between passes, because a new visit starts after two empty sampled frames.

- `telemetry/` holds simulated GPS tracks hovering over `main_gate`.
- `simulate/` holds text versions of each scenario for `POST /simulate`.
- `scenarios.json` links each recorded scenario to its telemetry and preset.

Load the text simulations with `python -m scripts.preload_demo` from `backend/`.
