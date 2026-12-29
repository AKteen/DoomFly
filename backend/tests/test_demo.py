import json

from app.config import BACKEND_DIR
from app.main import SimulateRequest
from app.rules import Observation, evaluate
from app.telemetry import Telemetry, timestamp_at, zone_at

ROOT = BACKEND_DIR.parent
DEMO = ROOT / "demo"


def _objects(text: str) -> list[dict]:
    if "bicycle" in text:
        return [{"type": "bike", "color": "red"}]
    if text.startswith("A person"):
        return [{"type": "person", "color": "blue"}]
    return []


def test_demo_presets_produce_expected_alerts():
    expected = {
        "walk_past": set(),
        "walk_past_night": {"night_person"},
        "loiter_repeat": {"loitering", "repeat_passing"},
        "bike_twice": {"repeat_vehicle"},
    }
    presets = {p["id"]: p for p in json.loads((ROOT / "frontend/src/data/presets.json").read_text())}
    for s in json.loads((DEMO / "scenarios.json").read_text()):
        telemetry = Telemetry.model_validate_json((DEMO / s["telemetry"]).read_bytes())
        raw = json.loads((DEMO / s["simulate"]).read_text())
        sim = SimulateRequest.model_validate(raw)
        assert sim.telemetry == telemetry
        assert {k: presets[s["id"]][k] for k in raw} == raw
        observations = [
            Observation(i, f.sec, timestamp_at(telemetry, f.sec), zone_at(telemetry, f.sec), _objects(f.text))
            for i, f in enumerate(sim.frames)
        ]
        assert all(o.zone == "main_gate" for o in observations)
        assert {a.rule for a in evaluate(observations)} == expected[s["id"]]
