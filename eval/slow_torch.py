"""Does the night checker still work when the phone's torch reacts slowly?

    python -m eval.slow_torch

SIMULATED VIDEOS ONLY: the published scenes, but the torch starts 0.35 to 1.6 seconds late. On the first real
phone it was about 1.1 seconds. Each video is checked with the old limit on the start (0.9 s) and with today's.
"""

import json
import random
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import cv2

from server.nightcheck import pattern as torch_pattern
from server.nightcheck.check import check_frames
from server.nightcheck.frames import read_video

from .night_checker import BAD, GOOD, RESULTS, UNUSABLE, WORKERS, make
from .simulate import render, save

FIRST, EACH = 2_000_000, 20
LIMITS = {"old limit, 0.9 s": 0.9, "limit now": torch_pattern.LATEST_START}


def measure(job: tuple[str, int]) -> list[tuple[str, str, str]]:
    kind, seed = job
    cv2.setNumThreads(1)
    scene, pattern, torch, plan = make(kind, seed)
    scene = replace(scene, delay=random.Random(f"slow/{kind}/{seed}").uniform(0.35, 1.6), after=2.0)
    frames, _ = render(scene, torch)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "video.mp4"
        save(frames, scene.fps, path)
        video = read_video(path)
    rows = []
    for name, limit in LIMITS.items():
        with patch.object(torch_pattern, "LATEST_START", limit):
            rows.append((name, kind, check_frames(video, pattern, plan).outcome.value))
    return rows


def main() -> None:
    kinds = GOOD + BAD + UNUSABLE
    with ProcessPoolExecutor(WORKERS) as pool:
        rows = [row for found in pool.map(measure, [(k, FIRST + i) for k in kinds for i in range(EACH)], chunksize=4) for row in found]
    count = Counter(rows)
    total = lambda name, group, outcome: sum(count[name, k, outcome] for k in group)  # noqa: E731
    summary = {
        "simulated": True,
        "torch_starts_seconds": [0.35, 1.6],
        "good_videos": len(GOOD) * EACH,
        "bad_or_unusable_videos": len(BAD + UNUSABLE) * EACH,
        "results": {
            name: {
                "good_passed": total(name, GOOD, "pass"),
                "good_wrongly_failed": total(name, GOOD, "fail"),
                "bad_wrongly_passed": total(name, BAD + UNUSABLE, "pass"),
                "bad_failed": total(name, BAD, "fail"),
            }
            for name in LIMITS
        },
    }
    (RESULTS / "slow_torch.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
