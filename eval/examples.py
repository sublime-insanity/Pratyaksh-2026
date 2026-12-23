"""Makes a few simulated night videos, checks them, and saves a picture explaining each answer.

    python -m eval.examples
"""

import random
from pathlib import Path

import cv2
import numpy as np

from server.nightcheck import Plan, check_video, new_pattern

from .simulate import Scene, full_row, render, save

FOLDER = Path(__file__).resolve().parent.parent / "data" / "local" / "examples"
ROW = full_row()
GAP = ROW[:2] + ROW[3:]


def main() -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    plan = Plan(width_m=8, max_gap_m=1.5)
    tonight, last_week = new_pattern(random.Random(1)), new_pattern(random.Random(2))
    examples = {
        "full-row": ("Reflectors all the way across", Scene(ROW), tonight),
        "lamp-in-gap": ("A lamp stands where a barrier is missing", Scene(GAP, lamps=((0.5, 0.55),)), tonight),
        "plain-paint": ("Painted barriers with no reflectors", Scene(full_row(reflective=0)), tonight),
        "old-video": ("Last week's video sent again", Scene(ROW), last_week),
    }
    pictures = []
    for name, (what, scene, torch) in examples.items():
        frames, _ = render(scene, torch)
        save(frames, scene.fps, FOLDER / f"{name}.mp4")
        picture = FOLDER / f"{name}.png"
        result = check_video(FOLDER / f"{name}.mp4", tonight, plan, picture)
        print(f"{what}\n  {result.outcome.upper()}: {result.message}")
        if picture.exists():
            pictures.append(cv2.imread(str(picture)))
    line = np.full((6, pictures[0].shape[1], 3), 255, np.uint8)
    rows = [part for picture in pictures for part in (picture, line)][:-1]
    cv2.imwrite(str(FOLDER / "all.png"), np.vstack(rows))
    print(f"\nSimulated videos and pictures are in {FOLDER}")


if __name__ == "__main__":
    main()
