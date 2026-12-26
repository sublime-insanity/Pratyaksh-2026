"""What does each part of the night checker add? Switches off one part at a time, on the same videos.

    python -m eval.ablation

SIMULATED VIDEOS ONLY, the same ones as `python -m eval.night_checker final`. Nothing is tuned here.
Also measures how long one check takes, and works out the limits on what these counts can show.
"""

import json
import tempfile
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
from dataclasses import replace
from itertools import combinations
from math import comb
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

from server.nightcheck import Plan, check, check_video, reflectors
from server.nightcheck.frames import read_video
from server.nightcheck.pattern import FOLLOWS, SLOTS, all_patterns

from .night_checker import BAD, GOOD, RESULTS, UNUSABLE, WORKERS, make
from .simulate import Scene, full_row, render, save

FIRST, EACH = 2_000_000, 20  # the published videos
PARTS = {
    "nothing removed": (),
    "a new pattern each time": (),  # handled in measure(): the old video then follows the right pattern
    "lining up shaky frames": (patch.object(check, "find_movement", lambda grey, *_: np.zeros((len(grey), 2))),),
    "guard against steady lamps": (patch.object(reflectors, "LAMP_REACH", 0),),
    "comparison with the road": (
        patch.object(reflectors, "STRICT", replace(reflectors.STRICT, times_road=0)),
        patch.object(reflectors, "LENIENT", replace(reflectors.LENIENT, times_road=0)),
    ),
    "the answer unknown for faint reflections": (patch.object(reflectors, "LENIENT", reflectors.STRICT),),
}


def measure(job: tuple[str, int]) -> list[tuple[str, str, str]]:
    kind, seed = job
    cv2.setNumThreads(1)
    scene, pattern, torch, plan = make(kind, seed)
    frames, _ = render(scene, torch)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "video.mp4"
        save(frames, scene.fps, path)
        video = read_video(path)
    rows = []
    for part, changes in PARTS.items():
        asked = torch if part == "a new pattern each time" and torch else pattern
        with ExitStack() as stack:
            for change in changes:
                stack.enter_context(change)
            rows.append((part, kind, check.check_frames(video, asked, plan).outcome.value))
    return rows


def exact_range(hits: int, tries: int, miss: float = 0.05) -> list[float]:
    """Clopper-Pearson 95% range for a rate."""
    at_most = lambda k, p: sum(comb(tries, i) * p**i * (1 - p) ** (tries - i) for i in range(k + 1))  # noqa: E731

    def solve(too_low) -> float:
        low, high = 0.0, 1.0
        for _ in range(60):
            middle = (low + high) / 2
            low, high = (middle, high) if too_low(middle) else (low, middle)
        return round(low, 4)

    return [
        0.0 if hits == 0 else solve(lambda p: 1 - at_most(hits - 1, p) < miss / 2),
        1.0 if hits == tries else solve(lambda p: at_most(hits, p) > miss / 2),
    ]


def seconds_per_check() -> dict:
    """One 1280 x 720 video, read from disk and checked on one core, as the server does it."""
    cv2.setNumThreads(1)
    pattern = all_patterns()[0]
    frames, _ = render(Scene(full_row(), after=2.0), pattern)  # as long as the phone records
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "video.mp4"
        out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30, (1280, 720))
        for frame in frames:
            out.write(cv2.cvtColor(cv2.resize(frame, (1280, 720)), cv2.COLOR_GRAY2BGR))
        out.release()
        times = []
        for _ in range(9):
            started = time.perf_counter()
            assert check_video(path, pattern, Plan(8, 1.5)).outcome == "pass"
            times.append(time.perf_counter() - started)
    return {"median": round(float(np.median(times)), 2), "slowest": round(max(times), 2), "tries": len(times)}


def main() -> None:
    speed = seconds_per_check()  # before the computer gets busy
    kinds = GOOD + BAD + UNUSABLE
    with ProcessPoolExecutor(WORKERS) as pool:
        jobs = [(k, FIRST + i) for k in kinds for i in range(EACH)]
        rows = [row for found in pool.map(measure, jobs, chunksize=4) for row in found]
    count = Counter((part, kind, outcome) for part, kind, outcome in rows)
    total = lambda part, group, outcome: sum(count[part, k, outcome] for k in group)  # noqa: E731

    patterns = np.array(all_patterns(), float)
    alike = np.corrcoef(patterns)
    np.fill_diagonal(alike, -1)
    published = json.loads((RESULTS / "night_checker.json").read_text())
    hazard = json.loads((RESULTS / "hazard_model.json").read_text())["model"]["Indian roads from a car"]["pothole"]
    summary = {
        "simulated": True,
        "good_videos": len(GOOD) * EACH,
        "bad_or_unusable_videos": len(BAD + UNUSABLE) * EACH,
        "without": {
            part: {
                "good_passed": total(part, GOOD, "pass"),
                "good_wrongly_failed": total(part, GOOD, "fail"),
                "bad_wrongly_passed": total(part, BAD + UNUSABLE, "pass"),
                "wrongly_passed_kinds": {k: count[part, k, "pass"] for k in BAD + UNUSABLE if count[part, k, "pass"]},
            }
            for part in PARTS
        },
        "patterns": {
            "possible": len(patterns),
            "balanced_without_run_limit": sum(1 for on in combinations(range(SLOTS), SLOTS // 2) if on[0] == 0 and on[-1] == SLOTS - 1),
            "closest_two_correlate": round(float(alike.max()), 3),
            "needed_to_match": FOLLOWS,
        },
        "exact_95_percent_ranges": {
            "bad videos that passed": exact_range(published["must_not_pass"]["pass"], published["must_not_pass"]["videos"]),
            "good videos that passed": exact_range(published["should_pass"]["pass"], published["should_pass"]["videos"]),
            "right when it says pothole, India": exact_range(hazard["named_and_right"], hazard["named"]),
            "potholes found, India": exact_range(hazard["named_and_right"], hazard["really_there"]),
        },
        "seconds_per_check_720p_one_core": speed,
    }
    (RESULTS / "ablation.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
