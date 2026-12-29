from collections.abc import Iterator
from dataclasses import dataclass

import cv2

MAX_FRAME_SIDE = 1024
JPEG_QUALITY = 80


class VideoError(ValueError):
    pass


@dataclass
class Frame:
    sec: float
    jpeg: bytes


def _open(path: str) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        cap.release()
        raise VideoError("Could not read this video file.")
    return cap


def get_duration(path: str) -> float:
    cap = _open(path)
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        if fps <= 0 or count <= 0:
            raise VideoError("Could not determine the video length.")
        return count / fps
    finally:
        cap.release()


def sample_times(duration: float, interval: float) -> list[float]:
    times = []
    i = 0
    while i * interval < duration:
        times.append(round(i * interval, 3))
        i += 1
    return times or [0.0]


def encode_frame(image) -> bytes:
    h, w = image.shape[:2]
    scale = MAX_FRAME_SIDE / max(h, w)
    if scale < 1:
        image = cv2.resize(image, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
    if not ok:
        raise VideoError("Could not encode a video frame.")
    return buf.tobytes()


def extract_frames(path: str, interval: float = 2.0) -> Iterator[Frame]:
    """Yield one JPEG frame every `interval` seconds, reading the video sequentially."""
    cap = _open(path)
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        if fps <= 0:
            raise VideoError("Could not determine the video frame rate.")
        index = 0
        sample = 0
        while cap.grab():
            target = sample * interval
            if index >= round(target * fps):
                ok, image = cap.retrieve()
                if ok:
                    yield Frame(sec=round(target, 3), jpeg=encode_frame(image))
                sample += 1
            index += 1
    finally:
        cap.release()
