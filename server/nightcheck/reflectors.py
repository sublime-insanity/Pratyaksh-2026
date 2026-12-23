"""Where does torchlight shine back strongly, as only a reflector does?

White paint also gets brighter in torchlight. A reflector sends the light straight back to
the phone, so it is many times brighter than the road near the phone. Lamps, headlights and
lit windows don't follow the torch pattern at all.
"""

from dataclasses import dataclass

import cv2
import numpy as np

from .frames import to_light
from .pattern import SLOTS, Pattern, score
from .steady import move

ROAD_STARTS = 0.88  # the bottom of the picture is road close to the phone


@dataclass(frozen=True)
class Demand:
    follows: float
    clear: float
    times_road: float
    least_rise: float


# A site passes only on the strict test and fails only on the lenient one.
# Anything in between is "can't tell".
STRICT = Demand(follows=0.90, clear=8.0, times_road=10.0, least_rise=0.06)
LENIENT = Demand(follows=0.75, clear=5.0, times_road=5.0, least_rise=0.03)
SMALLEST = 6  # pixels
LAMP_REACH = 0.015  # of the picture width
TALLEST = 0.2  # of the picture height; no barrier looks taller than this
STANDS_OUT = 0.5  # a dull object must be this much brighter than the road just above and below it


@dataclass(frozen=True)
class Box:
    """A lit patch, as fractions of the picture from the top left."""

    left: float
    top: float
    right: float
    bottom: float


@dataclass(frozen=True)
class Found:
    sure: list[Box]  # these reflect
    maybe: list[Box]  # these might
    dull: list[Box]  # something stands here, but it doesn't reflect
    torch_off: np.ndarray  # pictures for the engineer, as light from 0 to 1
    torch_on: np.ndarray
    shone_back: np.ndarray


def slot_pictures(grey: np.ndarray, shifts: np.ndarray, slots: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Average picture of each slot, the flicker inside slots, and frames per slot. One frame at a time, to save memory."""
    totals = np.zeros((SLOTS, *grey.shape[1:]))
    squares = np.zeros(grey.shape[1:])
    counts = np.zeros(SLOTS, int)
    for frame, shift, slot in zip(grey, shifts, slots):
        if slot >= 0:
            light = cv2.GaussianBlur(move(to_light(frame), shift), (3, 3), 0)
            totals[slot] += light
            squares += np.square(light, dtype=np.float64)
            counts[slot] += 1
    means = totals / counts[:, None, None]
    inside = squares - (means**2 * counts[:, None, None]).sum(axis=0)
    noise = np.sqrt(np.maximum(inside, 0) / (counts.sum() - SLOTS))
    return means.astype(np.float32), noise.astype(np.float32), counts


def find_reflectors(grey: np.ndarray, shifts: np.ndarray, slots: np.ndarray, pattern: Pattern) -> Found:
    height, width = grey.shape[1:]
    means, noise, counts = slot_pictures(grey, shifts, slots)
    rise, clear, follows = score(means, noise, counts, pattern)
    road = max(0.0, float(np.median(rise[int(height * ROAD_STARTS) :])))

    # If frames are lined up badly, a steady lamp can seem to brighten. So for the strict test,
    # a spot must also beat any light close to it that stays on while the torch is off.
    on = np.asarray(pattern, dtype=bool)
    torch_off, torch_on = means[~on].mean(axis=0), means[on].mean(axis=0)
    reach = 2 * round(LAMP_REACH * max(height, width)) + 1
    dark_nearby = cv2.dilate(np.median(means[~on], axis=0), np.ones((reach, reach), np.uint8))
    guarded = torch_on - dark_nearby

    def patches(demand: Demand, rise: np.ndarray) -> list[Box]:
        needed = max(demand.least_rise, demand.times_road * road)
        return boxes((rise >= needed) & (clear >= demand.clear) & (follows >= demand.follows), SMALLEST)

    def boxes(mask: np.ndarray, smallest: int) -> list[Box]:
        joined = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        count, _, stats, _ = cv2.connectedComponentsWithStats(joined, connectivity=8)
        return [
            Box(x / width, y / height, (x + w) / width, (y + h) / height)
            for x, y, w, h, area in (stats[i] for i in range(1, count))
            if area >= smallest
        ]

    # The road fades smoothly with distance. An object standing on it breaks that.
    column = np.ones((round(TALLEST * height), 1), np.uint8)
    behind = np.maximum(cv2.morphologyEx(rise, cv2.MORPH_OPEN, column), 0)
    dull = (rise - behind > np.maximum(STANDS_OUT * behind, 0.002)) & (clear >= STRICT.clear) & (follows >= LENIENT.follows)

    return Found(
        patches(STRICT, np.minimum(rise, guarded)),
        patches(LENIENT, rise),
        boxes(dull, SMALLEST * 5),
        torch_off,
        torch_on,
        np.clip(rise, 0, 1),
    )
