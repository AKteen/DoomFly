"""Print the vision model's JSON for frames of a clip.

Usage: python -m scripts.try_vision path/to/clip.mp4 [--limit 3] [--zone main_gate]
"""

import argparse

from app import video, vision
from app.config import settings


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("clip")
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--zone", default="main_gate")
    args = parser.parse_args()

    for i, frame in enumerate(video.extract_frames(args.clip, settings.frame_interval_sec)):
        if i >= args.limit:
            break
        result = vision.analyse_frame(frame.jpeg, args.zone)
        print(f"[{frame.sec}s] {result.model_dump_json(indent=2)}")


if __name__ == "__main__":
    main()
