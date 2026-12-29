from datetime import datetime

import cv2
import numpy as np
import pytest

from app import telemetry, video


def make_clip(path, seconds=6, fps=10):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (160, 120))
    for i in range(seconds * fps):
        writer.write(np.full((120, 160, 3), i % 255, dtype=np.uint8))
    writer.release()
    return str(path)


def test_gate_point_is_main_gate():
    assert telemetry.zone_for(18.5204, 73.8567) == "main_gate"


def test_far_point_is_unknown():
    assert telemetry.zone_for(18.60, 73.90) == "unknown"


def test_haversine():
    assert telemetry.haversine_m(0, 0, 0, 1) == pytest.approx(111_195, rel=0.01)


def test_lookup_and_timestamp():
    t = telemetry.Telemetry.model_validate({
        "start_time": "2026-12-28T14:00:00",
        "points": [
            {"sec": 10, "lat": 18.5208, "lon": 73.8567, "alt": 20},
            {"sec": 0, "lat": 18.5204, "lon": 73.8567, "alt": 20},
        ],
    })
    assert telemetry.zone_at(t, 2) == "main_gate"
    assert telemetry.zone_at(t, 8) == "driveway"
    assert telemetry.timestamp_at(t, 4) == datetime(2026, 12, 28, 14, 0, 4)


def test_extract_frames(tmp_path):
    path = make_clip(tmp_path / "clip.mp4")
    assert video.get_duration(path) == pytest.approx(6, abs=0.2)
    frames = list(video.extract_frames(path, 2))
    assert [f.sec for f in frames] == [0, 2, 4]
    assert frames[0].jpeg[:2] == b"\xff\xd8"


def test_bad_video(tmp_path):
    path = tmp_path / "bad.mp4"
    path.write_bytes(b"not a video")
    with pytest.raises(video.VideoError):
        video.get_duration(str(path))
