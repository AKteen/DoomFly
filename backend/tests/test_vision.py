import json

import groq
import httpx
import pytest

from app import vision
from tests.fakes import FakeGroq, completion


def test_bike_rider_counts_as_bike():
    raw = json.dumps({
        "description": "A person rides a red bike towards the gate.",
        "objects": [
            {"type": "person", "color": "blue", "action": "riding a bike", "direction": "towards"},
            {"type": "bicycle", "color": "Red", "action": "moving", "direction": "unclear"},
        ],
    })
    result = vision.parse_analysis(raw)
    assert [o.type for o in result.objects] == ["bike"]
    assert result.objects[0].color == "red"
    assert result.objects[0].direction == "towards"


def test_pedestrian_next_to_bike_is_kept():
    result = vision.parse_analysis({
        "description": "A person walks past a parked bike.",
        "objects": [{"type": "person", "action": "walking"}, {"type": "bike", "action": "parked"}],
    })
    assert [o.type for o in result.objects] == ["person", "bike"]


def test_empty_frame_json():
    assert vision.parse_analysis('{"description": "An empty gate.", "objects": []}').objects == []


@pytest.mark.parametrize("raw", ["not json", "[]", '{"objects": []}', '{"description": "x", "objects": "car"}'])
def test_bad_json_raises(raw):
    with pytest.raises(vision.VisionError):
        vision.parse_analysis(raw)


def test_analyse_frame_retries_bad_json_then_fails():
    client = FakeGroq([completion("nope"), completion("still nope")])
    with pytest.raises(vision.VisionError):
        vision.analyse_frame(b"jpeg", "main_gate", client=client)
    assert len(client.calls) == 2


def test_analyse_frame_disables_reasoning():
    client = FakeGroq([completion('{"description": "Empty.", "objects": []}')])
    vision.analyse_frame(b"jpeg", "main_gate", client=client)
    call = client.calls[0]
    assert call["reasoning_effort"] == "none"
    assert "main_gate" in call["messages"][0]["content"][0]["text"]


def test_rate_limit_is_retried(monkeypatch):
    waits = []
    monkeypatch.setattr(vision.time, "sleep", waits.append)
    response = httpx.Response(429, headers={"retry-after": "3"}, request=httpx.Request("POST", "https://x"))
    client = FakeGroq([groq.RateLimitError("slow down", response=response, body=None), completion("ok")])
    assert vision.complete(client, model="m", messages=[]).choices[0].message.content == "ok"
    assert waits == [3.5]
