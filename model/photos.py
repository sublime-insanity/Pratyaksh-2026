"""Reads the photo sets and splits them without near-copies on both sides.

india  Indian roads from a car (RDD2022)
rome   Italian roads from a car, with many closed manholes (Road Damage Dataset)
phone  the Italian photos taken standing still with a phone. Never trained on, only tested on.
"""

import json
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "local"
INDIA = DATA / "rdd2022-india" / "photos" / "India" / "train"
ROME = DATA / "rome" / "photos" / "data"
SPLIT = ROOT / "model" / "split.json"
KINDS = ("pothole",)  # what the model may say, in the order of its outputs

Box = tuple[float, float, float, float]  # left, top, right, bottom as fractions of the photo


@dataclass(frozen=True)
class Photo:
    source: str
    name: str
    group: str  # what the set calls this photo, used to keep every part varied
    boxes: tuple[tuple[Box, ...], ...]  # for each kind

    @property
    def path(self) -> Path:
        return (INDIA if self.source == "india" else ROME) / "images" / f"{self.name}.jpg"

    def shows(self, kind: int) -> bool:
        return bool(self.boxes[kind])


def _india(label: Path) -> Photo:
    root = ET.parse(label).getroot()
    width, height = (float(root.findtext(f"size/{side}")) for side in ("width", "height"))
    potholes = []
    for thing in root.iter("object"):
        if thing.findtext("name") == "D40":
            left, top, right, bottom = (float(thing.findtext(f"bndbox/{e}")) for e in ("xmin", "ymin", "xmax", "ymax"))
            potholes.append((left / width, top / height, right / width, bottom / height))
    return Photo("india", label.stem, "pothole" if potholes else "none", (tuple(potholes),))


def _italy(source: str, label: Path) -> Photo:
    potholes = []
    for line in label.read_text().splitlines():
        if line.strip():
            number, x, y, wide, high = (float(v) for v in line.split())
            if int(number) == 0:  # 1 is a crack and 2 a covered manhole, both useful as "not a pothole"
                potholes.append((x - wide / 2, y - high / 2, x + wide / 2, y + high / 2))
    return Photo(source, label.stem, "pothole" if potholes else "none", (tuple(potholes),))


def all_photos(source: str) -> list[Photo]:
    if source == "india":
        return [_india(p) for p in sorted((INDIA / "annotations" / "xmls").glob("*.xml"))]
    labels = sorted((ROME / "labels-YOLO").glob("*.txt"))
    return [_italy(source, p) for p in labels if bool(re.fullmatch(r"\d+_\d+", p.stem)) == (source == "phone")]


def _look(photo: Photo) -> np.ndarray:
    """A tiny normalised picture. Two frames of the same place give nearly the same one."""
    small = cv2.resize(cv2.imread(str(photo.path), cv2.IMREAD_REDUCED_GRAYSCALE_4), (24, 24), interpolation=cv2.INTER_AREA).astype(np.float32)
    small -= cv2.GaussianBlur(small, (0, 0), 6)  # ignore overall light
    return (small / (np.linalg.norm(small) + 1e-6)).ravel()


def looks_of(photos: list[Photo]) -> np.ndarray:
    with ThreadPoolExecutor(4) as pool:
        return np.stack(list(pool.map(_look, photos)))


def group_lookalikes(photos: list[Photo], alike: float) -> list[int]:
    """Gives photos that look alike, directly or through others, the same group number."""
    looks = looks_of(photos)
    parent = list(range(len(photos)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for start in range(0, len(photos), 512):
        rows, others = np.nonzero(looks[start : start + 512] @ looks.T > alike)
        for i, j in zip(rows + start, others):
            if i < j:
                parent[find(i)] = find(j)
    return [find(i) for i in range(len(photos))]


def make_split(source: str, share: dict[str, float], alike: float = 0.85, seed: int = 0) -> dict[str, list[str]]:
    """Lookalikes always stay together, and each part gets its share of every kind of photo."""
    photos = all_photos(source)
    groups = defaultdict(list)
    for photo, group in zip(photos, group_lookalikes(photos, alike)):
        groups[group].append(photo)
    order = sorted(groups.values(), key=lambda g: g[0].name)
    np.random.default_rng(seed).shuffle(order)
    order.sort(key=len, reverse=True)  # big groups fill "train" first, so tuning and testing stay varied
    names = sorted({p.group for p in photos})[1:]  # the first group is whatever remains
    count = lambda some: np.array([len(some), *(sum(p.group == n for p in some) for n in names)], float)  # noqa: E731
    whole = count(photos)
    parts, filled = {part: [] for part in share}, {part: np.zeros(len(names) + 1) for part in share}
    for group in order:
        size = count(group)
        need = lambda part: float(((share[part] - filled[part] / whole) * (size > 0)).sum()) / share[part]  # noqa: E731
        part = "train" if len(group) > 20 else max(share, key=need)
        parts[part] += [f"{p.group}/{p.name}" for p in group]
        filled[part] += size
    return {part: sorted(some) for part, some in parts.items()}


def load_split(source: str) -> dict[str, list[Photo]]:
    by_name = {f"{p.group}/{p.name}": p for p in all_photos(source)}
    return {part: [by_name[n] for n in names] for part, names in json.loads(SPLIT.read_text())[source].items()}


if __name__ == "__main__":
    share = {"train": 0.70, "tune": 0.15, "test": 0.15}
    split = {source: make_split(source, share) for source in ("india", "rome")}
    phone = all_photos("phone")
    split["phone"] = {"test": [f"{p.group}/{p.name}" for p in phone]}
    SPLIT.write_text(json.dumps(split) + "\n")
    learned = np.concatenate([looks_of(load_split(source)["train"]) for source in ("india", "rome")])
    for source in split:
        for part, photos in load_split(source).items():
            nearest = f", closest match in any training photo {(looks_of(photos) @ learned.T).max():.2f}" if part != "train" else ""
            print(f"{source:6}{part:6}{len(photos):5} photos, {sum(p.shows(0) for p in photos):4} with potholes{nearest}")
