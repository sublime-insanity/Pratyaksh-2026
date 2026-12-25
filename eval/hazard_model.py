"""Measures the hazard model on photos it never saw: python -m eval.hazard_model [--compare FOLDER]

Uses the same code as the server. Needs the photo sets in data/local.
"""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from model.photos import KINDS, ROOT, Photo, load_split
from model.views import FULL, boxes_in_view, close_up, crop
from server.hazards.look import HazardModel, judge

SAVED = Path(__file__).parent / "results" / "hazard_model.json"
SERVER = ROOT / "server" / "hazards"
VIEWS = {
    "Indian roads from a car": ("india", False),
    "Indian roads, simulated close-ups": ("india", True),
    "Italian roads from a car": ("rome", False),
    "Italian roads, real phone photos": ("phone", False),
}


def average_precision(scores: np.ndarray, truth: np.ndarray) -> float:
    order = np.argsort(-scores, kind="stable")
    right = np.cumsum(truth[order])
    return float((right / np.arange(1, len(order) + 1))[truth[order]].mean())


def look_at(models: list[HazardModel], photo: Photo, number: int, close: bool, with_potholes: list[Photo]) -> list[tuple]:
    """For each model: its strongest score for each hazard, what it named, and whether it pointed at a labelled one."""
    view = close_up(photo, np.random.default_rng(number), with_potholes) if close else FULL
    image = crop(cv2.imread(str(photo.path)), view)
    answers = []
    for model in models:
        cells = model.cells(image)
        sight = judge(cells, model.limits)
        touches = False
        if sight.hazard:
            l, t, r, b = sight.area
            boxes = boxes_in_view(photo.boxes[KINDS.index(sight.hazard)], view)
            touches = any(min(r, x1) > max(l, x0) and min(b, y1) > max(t, y0) for (x0, y0, x1, y1), _ in boxes)
        answers.append(([float(grid.max()) for grid in cells], sight.hazard, touches))
    return answers


def measure(folders: list[Path], part: str) -> list[dict]:
    results = [{} for _ in folders]
    lanes = [[HazardModel(f) for f in folders] for _ in range(4)]
    with ThreadPoolExecutor(4) as pool:
        for name, (source, close) in VIEWS.items():
            photos = load_split(source).get(part)
            if not photos:  # the phone photos are for testing only
                continue
            with_potholes = [p for p in photos if p.shows(0)]
            answers = [None] * len(photos)
            work = lambda k: [look_at(lanes[k], photos[i], i, close, with_potholes) for i in range(k, len(photos), 4)]  # noqa: B023, E731
            for k, done in enumerate(pool.map(work, range(4))):
                answers[k::4] = done
            for m, result in enumerate(results):
                peaks, named, touched = zip(*(a[m] for a in answers))
                result[name] = {"photos": len(photos)}
                for k, kind in enumerate(KINDS):
                    truth, said = np.array([p.shows(k) for p in photos]), np.array([n == kind for n in named])
                    result[name][kind] = {
                        "really_there": int(truth.sum()),
                        "named": int(said.sum()),
                        "named_and_right": int((said & truth).sum()),
                        "right_and_pointed_at_it": int((said & truth & np.array(touched)).sum()),
                        "average_precision": round(average_precision(np.array(peaks)[:, k], truth), 3) if truth.any() else None,
                    }
    return results


def show(title: str, result: dict) -> None:
    print(title)
    for view, r in result.items():
        for kind in KINDS:
            k = r[kind]
            if k["really_there"] or k["named"]:
                print(f"  {view:34}{kind:13} named {k['named']:4}, right {k['named_and_right']:4}; found {k['named_and_right']}/{k['really_there']}; average precision {k['average_precision']}")


if __name__ == "__main__":
    options = argparse.ArgumentParser()
    options.add_argument("--compare", type=Path, help="folder of another exported model")
    options.add_argument("--part", default="test", choices=["tune", "test"])
    o = options.parse_args()
    results = measure([SERVER, *([o.compare] if o.compare else [])], o.part)
    show("TEST PHOTOS, never used for training or tuning" if o.part == "test" else "TUNING PHOTOS", results[0])
    if o.compare:
        show("FIRST VERSION, trained only on Indian roads from a car", results[1])
    if o.part == "test":
        SAVED.write_text(json.dumps({"model": results[0], **({"first_version": results[1]} if o.compare else {})}, indent=2) + "\n")
        print(f"\nSaved {SAVED}")
