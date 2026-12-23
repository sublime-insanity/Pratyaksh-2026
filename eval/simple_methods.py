"""Two simpler ways to look for reflectors, to show what the torch pattern adds."""

import numpy as np

from server.nightcheck.decide import Plan, widest_gap
from server.nightcheck.frames import Video, to_light
from server.nightcheck.reflectors import SMALLEST, STRICT, Box

import cv2


def _passes(bright: np.ndarray, plan: Plan) -> bool:
    height, width = bright.shape
    mask = (cv2.GaussianBlur(bright, (3, 3), 0) >= STRICT.least_rise).astype(np.uint8)
    # The same allowance for road brightness as the real checker.
    road = max(0.0, float(np.median(bright[int(height * 0.88) :])))
    mask &= (bright >= STRICT.times_road * road).astype(np.uint8)
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    patches = [
        Box(x / width, y / height, (x + w) / width, (y + h) / height)
        for x, y, w, h, area in (stats[i] for i in range(1, count))
        if area >= SMALLEST
    ]
    return bool(widest_gap(patches, plan).metres <= plan.max_gap_m)


def one_photo(video: Video, plan: Plan) -> bool:
    """A single photo with the torch on: anything bright counts."""
    level = video.grey.mean(axis=(1, 2))
    return _passes(to_light(video.grey[np.argmax(level)]), plan)


def two_photos(video: Video, plan: Plan) -> bool:
    """The brightest photo minus the darkest one, with no pattern to match."""
    level = video.grey.mean(axis=(1, 2))
    brightest, darkest = to_light(video.grey[np.argmax(level)]), to_light(video.grey[np.argmin(level)])
    return _passes(np.clip(brightest - darkest, 0, 1), plan)
