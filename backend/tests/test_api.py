import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app import agent, db, main, pipeline, vision
from tests.fakes import FakeDB, FakeGroq, completion, tool_call
from tests.test_telemetry_video import make_clip

GATE = {"start_time": "2026-12-28T14:00:00", "points": [{"sec": 0, "lat": 18.5204, "lon": 73.8567, "alt": 20}]}


def fake_llm(kwargs):
    if kwargs["model"] == vision.settings.vision_model:
        return completion(json.dumps({
            "description": "A red bike approaches the gate.",
            "objects": [{"type": "bike", "color": "red", "action": "riding", "direction": "towards"}],
        }))
    if kwargs.get("response_format"):
        frames = []
        for line in kwargs["messages"][1]["content"].splitlines():
            idx, text = line.split(": ", 1)
            objects = [{"type": "person", "color": "black", "action": "walking", "direction": "towards"}] if "person" in text else []
            frames.append({"index": int(idx), "description": text, "objects": objects})
        return completion(json.dumps({"frames": frames}))
    return completion("A short summary.")


@pytest.fixture
def store(monkeypatch):
    fake = FakeDB()
    fake.install(monkeypatch, db)
    monkeypatch.setattr(main, "settings", replace(main.settings, groq_api_key="test"))
    monkeypatch.setattr(vision, "get_client", lambda: FakeGroq(handler=fake_llm))
    monkeypatch.setattr(pipeline, "upload_image", lambda *a: "https://img.example/frame.jpg")
    return fake


@pytest.fixture
def client(store):
    with TestClient(main.app) as c:
        yield c


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_bike_logged_from_video(client, store, tmp_path):
    clip = make_clip(tmp_path / "clip.mp4")
    with open(clip, "rb") as fh:
        res = client.post("/videos", files={
            "video": ("clip.mp4", fh, "video/mp4"),
            "telemetry": ("t.json", json.dumps(GATE), "application/json"),
        })
    assert res.status_code == 202, res.text
    vid = res.json()["video_id"]
    video = client.get(f"/videos/{vid}").json()
    assert video["status"] == "done"
    assert video["done"] == video["total"] == 3
    assert video["summary"] == "A short summary."
    frames = client.get("/frames", params={"video_id": vid, "object": "bike"}).json()
    assert len(frames) == 3
    assert frames[0]["zone"] == "main_gate"
    assert frames[0]["image_url"] == "https://img.example/frame.jpg"
    assert client.get("/frames", params={"video_id": vid, "object": "car"}).json() == []
    assert client.get("/alerts", params={"video_id": vid}).json() == []


def test_simulate_uses_same_rules(client):
    night = {**GATE, "start_time": "2026-12-29T00:01:00"}
    res = client.post("/simulate", json={
        "name": "night",
        "telemetry": night,
        "frames": [{"sec": 0, "text": "A person walks by."}, {"sec": 2, "text": "Empty gate."}],
    })
    assert res.status_code == 202
    vid = res.json()["video_id"]
    alerts = client.get("/alerts", params={"video_id": vid}).json()
    assert [a["rule"] for a in alerts] == ["night_person"]
    ranged = client.get("/frames", params={"video_id": vid, "from": "2026-12-29T00:01:01", "to": "2026-12-29T00:02:00"})
    assert len(ranged.json()) == 1


def test_rejects_second_job(client):
    main._job_lock.acquire()
    try:
        res = client.post("/simulate", json={"telemetry": GATE, "frames": [{"sec": 0, "text": "Empty."}]})
        assert res.status_code == 409
    finally:
        main._job_lock.release()


def test_rejects_bad_uploads(client, tmp_path):
    res = client.post("/videos", files={
        "video": ("clip.mp4", b"x", "video/mp4"),
        "telemetry": ("t.json", b"{}", "application/json"),
    })
    assert res.status_code == 422
    res = client.post("/videos", files={
        "video": ("notes.txt", b"x", "text/plain"),
        "telemetry": ("t.json", json.dumps(GATE), "application/json"),
    })
    assert res.status_code == 415
    assert not main._job_lock.locked()


def test_rejects_long_video(client, tmp_path, monkeypatch):
    monkeypatch.setattr(main, "settings", replace(main.settings, max_video_seconds=3))
    clip = make_clip(tmp_path / "clip.mp4")
    with open(clip, "rb") as fh:
        res = client.post("/videos", files={
            "video": ("clip.mp4", fh, "video/mp4"),
            "telemetry": ("t.json", json.dumps(GATE), "application/json"),
        })
    assert res.status_code == 413


def test_chat_tool_schema_allows_null_filters():
    alerts = next(t for t in agent.TOOLS if t["function"]["name"] == "get_alerts")
    severity = alerts["function"]["parameters"]["properties"]["severity"]
    assert "null" in severity["type"]
    assert None in severity["enum"]


def test_chat_recovers_from_null_tool_argument(client, monkeypatch):
    import httpx

    vid = client.post("/simulate", json={"telemetry": GATE, "frames": [{"sec": 0, "text": "A person walks by."}]}).json()["video_id"]
    request = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    response = httpx.Response(400, request=request)
    rejected = vision.groq.BadRequestError(
        "tool call validation failed",
        response=response,
        body={
            "error": {
                "code": "tool_use_failed",
                "failed_generation": json.dumps({"name": "get_alerts", "arguments": {"severity": None}}),
            }
        },
    )
    llm = FakeGroq([
        rejected,
        completion("No alerts were raised for this clip."),
    ])
    monkeypatch.setattr(vision, "get_client", lambda: llm)
    res = client.post("/chat", json={"video_id": vid, "question": "Were there any alerts?"})
    assert res.status_code == 200
    assert res.json()["answer"] == "No alerts were raised for this clip."
    tool_result = json.loads(llm.calls[1]["messages"][-1]["content"])
    assert tool_result["count"] == 0


def test_chat_uses_tools_and_cites(client, monkeypatch):
    vid = client.post("/simulate", json={"telemetry": GATE, "frames": [{"sec": 0, "text": "A person walks by."}]}).json()["video_id"]
    llm = FakeGroq([
        completion(tool_calls=[tool_call("search_frames", {"object_type": "person"})]),
        completion("A person was at the main gate [frame 1 at 14:00:00]."),
    ])
    monkeypatch.setattr(vision, "get_client", lambda: llm)
    res = client.post("/chat", json={"video_id": vid, "question": "Was anyone at the gate?"})
    assert res.status_code == 200
    body = res.json()
    assert body["citations"][0]["frame_id"] == 1
    tool_result = json.loads(llm.calls[1]["messages"][-1]["content"])
    assert tool_result["count"] == 1


def test_missing_video(client):
    assert client.get("/videos/00000000-0000-0000-0000-000000000000").status_code == 404


def test_summary_falls_back(store):
    llm = FakeGroq([RuntimeError("down")])
    from datetime import datetime
    frame = {"id": 1, "ts": datetime(2026, 1, 1), "zone": "main_gate", "description": "x", "objects": [{"type": "car"}]}
    assert "car in 1 frame" in agent.summarise([frame], [], client=llm)
