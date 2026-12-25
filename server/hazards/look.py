"""Runs the small hazard model on one photo.

It names a hazard it is sure about, or says "not sure". It never says a road is fine, and it never
changes what the person reported. How dangerous a hazard is gets decided elsewhere, by written rules.
"""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from threading import Lock

import cv2
import numpy as np

Area = tuple[float, float, float, float]  # as fractions of the photo: left, top, right, bottom


@dataclass(frozen=True)
class Sight:
    hazard: str | None  # None means "not sure", never "no hazard"
    score: float  # 0 to 1; not a probability
    area: Area | None = None


class HazardModel:
    def __init__(self, folder: Path) -> None:
        facts = json.loads((folder / "hazards.json").read_text())
        self.side, self.limits = facts["side"], facts["kinds"]
        self._net = cv2.dnn.readNetFromONNX(str(folder / "hazards.onnx"))
        self._lock = Lock()  # the network can't be shared between requests

    def cells(self, image: np.ndarray) -> np.ndarray:
        """For each hazard: how much each cell of the photo looks like it, from 0 to 1."""
        way = cv2.INTER_AREA if image.shape[0] > self.side else cv2.INTER_LINEAR
        small = cv2.resize(image, (self.side, self.side), interpolation=way)
        with self._lock:
            self._net.setInput(cv2.dnn.blobFromImage(small, 1 / 255, swapRB=True))
            raw = self._net.forward()
        return 1 / (1 + np.exp(-raw[0]))

    def look(self, image: np.ndarray) -> Sight:
        return judge(self.cells(image), self.limits)


def judge(cells: np.ndarray, limits: dict[str, float]) -> Sight:
    if not np.isfinite(cells).all():
        return Sight(None, 0.0)
    peaks = [float(grid.max()) for grid in cells]
    sure = [k for k, limit in enumerate(limits.values()) if peaks[k] >= limit]
    if not sure:
        return Sight(None, max(peaks))
    best = max(sure, key=lambda k: peaks[k])
    return Sight(list(limits)[best], peaks[best], _area(cells[best]))


def _area(grid: np.ndarray) -> Area:
    """The patch of cells around the strongest one."""
    _, labels = cv2.connectedComponents((grid >= grid.max() / 2).astype(np.uint8), connectivity=8)
    rows, columns = np.nonzero(labels == labels[np.unravel_index(grid.argmax(), grid.shape)])
    high, wide = grid.shape
    area = (columns.min() / wide, rows.min() / high, (columns.max() + 1) / wide, (rows.max() + 1) / high)
    return tuple(float(edge) for edge in area)


@lru_cache(maxsize=1)
def _model() -> HazardModel:
    return HazardModel(Path(__file__).resolve().parent)


def look_for_hazard(image: np.ndarray) -> Sight:
    return _model().look(image)
