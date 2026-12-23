"""Measures the night checker on simulated videos with known answers.

    python -m eval.night_checker tune     while changing the checker
    python -m eval.night_checker final    for published numbers, on videos never used for tuning

SIMULATED VIDEOS ONLY. These numbers say the method works as designed. They do not say how
well it works on a real road with a real phone.
"""

import json
import random
import sys
import tempfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2

from server.nightcheck import Outcome, Plan, new_pattern
from server.nightcheck.check import check_frames
from server.nightcheck.decide import widest_gap
from server.nightcheck.frames import read_video
from server.nightcheck.reflectors import Box

from .simple_methods import one_photo, two_photos
from .simulate import Barrier, Scene, full_row, render, save

RESULTS = Path(__file__).parent / "results"
WORKERS = 4

# What the video shows, and the right answer. "Not a pass" cases may be failed or unknown.
GOOD = ["full row of reflectors", "full row, steady lamps nearby", "full row, headlight passing"]
BAD = [
    "one barrier missing",
    "one barrier has no reflector",
    "plain paint, no reflectors",
    "no barriers at all",
    "steady lamp standing in the gap",
    "blinking lamp standing in the gap",
    "road sign behind the gap",
]
UNUSABLE = ["old video, different pattern", "torch never came on", "recorded in daylight", "lens covered"]
FOOLS_IT = ["parked vehicle's number plate in the gap", "zoomed in on one good barrier"]


def make(kind: str, seed: int):
    """A random scene of this kind, tonight's pattern, the pattern the torch used, and the site's plan."""
    r = random.Random(f"{kind}/{seed}")
    row = full_row(r.randint(4, 7), r.uniform(60, 250), space=r.uniform(0.005, 0.03))
    settings = dict(
        metres_away=r.uniform(7, 22), torch=r.uniform(2.5, 6), ambient=r.uniform(0.001, 0.012), camera_gain=r.uniform(0.7, 1.8),
        dims_with_torch=r.uniform(0.55, 1), noise=r.uniform(0.5, 2), shake=r.uniform(0.002, 0.009), delay=r.uniform(0, 0.35),
        fps=r.choice([24.0, 30.0]), seed=r.randrange(2**31),
    )  # fmt: skip
    missing = r.randrange(1, len(row) - 1)
    hole = row[missing]
    middle = (hole.left + hole.right) / 2
    width = r.uniform(4, 12)
    pattern = torch = new_pattern(r)
    barriers = row

    if kind == "full row, steady lamps nearby":
        settings["lamps"] = tuple((r.uniform(0.05, 0.95), r.uniform(0.15, 0.7)) for _ in range(r.randint(1, 3)))
    elif kind == "full row, headlight passing":
        settings["headlight"] = True
    elif kind == "one barrier has no reflector":
        barriers = tuple(Barrier(b.left, b.right, 0) if b is hole else b for b in row)
    elif kind == "plain paint, no reflectors":
        barriers = tuple(Barrier(b.left, b.right, 0) for b in row)
    elif kind == "no barriers at all":
        barriers = ()
    elif kind in ("one barrier missing", "steady lamp standing in the gap", "blinking lamp standing in the gap",
                  "road sign behind the gap", FOOLS_IT[0]):  # fmt: skip
        barriers = tuple(b for b in row if b is not hole)
        if kind.startswith("steady"):
            settings["lamps"] = ((middle, 0.55),)
        elif kind.startswith("blinking"):
            settings["blinking_lamps"] = ((middle, 0.55),)
        elif kind.startswith("road sign"):
            settings["high_sign"] = (hole.left, hole.right)
        elif kind == FOOLS_IT[0]:
            settings["plates"] = ((middle - 0.03, middle + 0.03),)
    elif kind == "old video, different pattern":
        while torch == pattern:
            torch = new_pattern(r)
    elif kind == "torch never came on":
        torch = None
    elif kind == "recorded in daylight":
        settings["ambient"] = r.uniform(1.5, 5)
    elif kind == "lens covered":
        settings["covered"] = True
    elif kind == FOOLS_IT[1]:
        barriers = (Barrier(0.06, 0.94, r.uniform(60, 250)),)

    # The site's limit is set clearly above or below the true gap, so the right answer is never in doubt.
    shining = [Box(b.left, 0.5, b.right, 0.6) for b in barriers if b.reflective > 0]
    gap = widest_gap(shining, Plan(width, width * 0.99)).metres / width
    allowed = gap * r.uniform(0.5, 0.8) if kind in BAD or kind == FOOLS_IT[0] else max(gap * 1.3, r.uniform(0.12, 0.2))
    return Scene(barriers, **settings), pattern, torch, Plan(width, width * min(allowed, 0.95))


def measure(job: tuple[str, int]) -> dict:
    kind, seed = job
    cv2.setNumThreads(1)
    scene, pattern, torch, plan = make(kind, seed)
    frames, _ = render(scene, torch)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "video.mp4"
        save(frames, scene.fps, path)  # saved and read back, so compression counts too
        video = read_video(path)
    result = check_frames(video, pattern, plan)
    return {
        "kind": kind, "outcome": result.outcome.value, "reason": result.reason.value,
        "one_photo": one_photo(video, plan), "two_photos": two_photos(video, plan),
    }  # fmt: skip


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) == 2 else ""
    if mode not in ("tune", "final"):
        sys.exit(__doc__)
    each, first = (8, 0) if mode == "tune" else (20, 2_000_000)
    kinds = GOOD + BAD + UNUSABLE + FOOLS_IT
    with ProcessPoolExecutor(WORKERS) as pool:
        rows = list(pool.map(measure, [(k, first + i) for k in kinds for i in range(each)], chunksize=4))

    by_kind = defaultdict(Counter)
    for row in rows:
        by_kind[row["kind"]][row["outcome"]] += 1
        by_kind[row["kind"]]["one_photo"] += row["one_photo"]
        by_kind[row["kind"]]["two_photos"] += row["two_photos"]
    total = lambda group, key: sum(by_kind[k][key] for k in group)  # noqa: E731
    must_not_pass = BAD + UNUSABLE
    summary = {
        "simulated": True,
        "videos_per_kind": each,
        "should_pass": {"videos": len(GOOD) * each, **{m: total(GOOD, m) for m in ("pass", "one_photo", "two_photos")}},
        "must_not_pass": {"videos": len(must_not_pass) * each, **{m: total(must_not_pass, m) for m in ("pass", "one_photo", "two_photos")}},
        "known_to_fool_it": {"videos": len(FOOLS_IT) * each, "pass": total(FOOLS_IT, "pass")},
        "by_kind": {k: {o.value: by_kind[k][o.value] for o in Outcome} | {m: by_kind[k][m] for m in ("one_photo", "two_photos")} for k in kinds},
    }

    print(f"{'SIMULATED VIDEOS':44}{'pass':>6}{'fail':>6}{'unknown':>9}   passed by: one photo, two photos")
    for title, group in (("Should pass", GOOD), ("Must not pass", must_not_pass), ("Known to fool it", FOOLS_IT)):
        print(title)
        for k in group:
            c = by_kind[k]
            print(f"  {k:42}{c['pass']:6}{c['fail']:6}{c['unknown']:9}{c['one_photo']:15}{c['two_photos']:12}")
    odd = Counter((r["kind"], r["outcome"], r["reason"]) for r in rows if (r["kind"] in GOOD) != (r["outcome"] == "pass") and r["kind"] not in BAD + FOOLS_IT)
    print("\nReasons:", *[f"{n} x {k[0]}: {k[1]}, {k[2]}" for k, n in sorted(odd.items())], sep="\n  ")
    if mode == "final":
        RESULTS.mkdir(exist_ok=True)
        (RESULTS / "night_checker.json").write_text(json.dumps(summary, indent=2) + "\n")
        print(f"\nSaved {RESULTS / 'night_checker.json'}")


if __name__ == "__main__":
    main()
