"""Does the light follow the torch pattern we asked for tonight?

The torch is on or off for 14 slots of 0.4 seconds. The server picks a new pattern for
every recording, so light in an old video follows the wrong one.

Nobody knows exactly when a phone's torch reacts, so several start times are tried. Every
pattern starts and ends with the torch on, which means a copy that starts a slot early or
late can never fit.
"""

from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations
from random import Random, SystemRandom

import cv2
import numpy as np

from .frames import to_light

SLOTS = 14
SLOT_SECONDS = 0.4
LONGEST_RUN = 3
SECONDS = SLOTS * SLOT_SECONDS

LATEST_START = 1.6  # seconds; in the first real-phone clip the torch came on 1.1 s in
BLOCKS = (32, 18)  # across, down
MIN_FRAMES_PER_SLOT = 3
FOLLOWS = 0.85  # 1.0 is a perfect match
APART = 0.5  # the dimmest "on" slot must stand this far above the brightest "off" slot
CLEAR = 8.0  # times stronger than the flicker within a slot

Pattern = tuple[int, ...]


@lru_cache(maxsize=1)
def all_patterns() -> tuple[Pattern, ...]:
    """Half on, half off, and never the same for long, so every pattern is equally readable."""
    found = []
    for on in combinations(range(SLOTS), SLOTS // 2):
        pattern = tuple(int(i in on) for i in range(SLOTS))
        runs = max(len(r) for r in "".join(map(str, pattern)).replace("01", "0 1").replace("10", "1 0").split())
        if pattern[0] == pattern[-1] == 1 and runs <= LONGEST_RUN:
            found.append(pattern)
    return tuple(found)


def new_pattern(random: Random | None = None) -> Pattern:
    return (random or SystemRandom()).choice(all_patterns())


def is_valid(pattern: Pattern) -> bool:
    return tuple(pattern) in all_patterns()


def slot_of(times: np.ndarray, start: float) -> np.ndarray:
    """Which slot each frame belongs to, or -1 near a switch, when the torch may be half on."""
    since = (times - start) / SLOT_SECONDS
    slot = np.floor(since).astype(int)
    part = since - slot
    clear = (since >= 0) & (slot < SLOTS) & (part >= 0.3) & (part <= 0.9)
    return np.where(clear, slot, -1)


@dataclass(frozen=True)
class Match:
    follows: bool  # some of the light follows tonight's pattern
    blinks: bool  # some light changes a lot, whether or not it follows the pattern
    start: float  # seconds into the video when the pattern began
    agreement: float  # 1.0 is a perfect match


def slot_stats(values: np.ndarray, slots: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Mean of each slot, the flicker inside slots, and frames per slot."""
    counts = np.array([(slots == s).sum() for s in range(SLOTS)])
    if counts.min() < MIN_FRAMES_PER_SLOT:
        raise ValueError("a slot has too few frames")
    means = np.stack([values[slots == s].mean(axis=0) for s in range(SLOTS)])
    inside = sum(((values[slots == s] - means[s]) ** 2).sum(axis=0) for s in range(SLOTS))
    return means, np.sqrt(inside / (counts.sum() - SLOTS)), counts


def score(means: np.ndarray, noise: np.ndarray, counts: np.ndarray, pattern: Pattern):
    """For each place: how much brighter with the torch on, how clear that is, how well it follows."""
    on = np.asarray(pattern, dtype=bool)
    rise = means[on].mean(axis=0) - means[~on].mean(axis=0)
    clear = rise / (noise * np.sqrt(1 / counts[on].sum() + 1 / counts[~on].sum()) + 1e-7)
    centred = means - means.mean(axis=0)
    wave = on - on.mean()
    shape = (len(on),) + (1,) * (means.ndim - 1)
    follows = (centred * wave.reshape(shape)).sum(axis=0) / (
        np.sqrt((centred**2).sum(axis=0) * (wave**2).sum()) + 1e-9
    )
    return rise, clear, follows


def _blinks(means: np.ndarray) -> bool:
    """Does any place switch between two clear levels? A shaking hand gives a spread, not two levels."""
    ordered = np.sort(means.reshape(len(means), -1), axis=0)
    jumps = np.diff(ordered, axis=0)[2:-2]  # at least three slots on each side
    step = jumps.max(axis=0)
    rest = ordered[-1] - ordered[0] - step
    return bool(np.any((step > 0.003) & (step > 3 * rest)))


def match_pattern(grey: np.ndarray, times: np.ndarray, pattern: Pattern) -> Match:
    """Works on coarse blocks, so a shaking hand doesn't matter yet."""
    blocks = np.stack([cv2.resize(to_light(frame), BLOCKS, interpolation=cv2.INTER_AREA) for frame in grey])

    tries, blinks = [], False
    for start in np.arange(-0.1, LATEST_START + 0.001, 0.05):
        try:
            means, noise, counts = slot_stats(blocks, slot_of(times, start))
        except ValueError:
            continue
        rise, clear, follows = score(means, noise, counts, pattern)
        blinks = blinks or _blinks(means)
        # Every slot must read clearly as on or off. An average alone lets near-copies through.
        on = np.asarray(pattern, dtype=bool)
        apart = means[on].min(axis=0) - means[~on].max(axis=0)
        good = (clear > CLEAR) & (follows > FOLLOWS) & (rise > 0.0005) & (apart > APART * rise)
        if good.any():
            tries.append((float((rise * follows**4)[good].sum()), float(start), float(follows[good].max())))
    if not tries:
        return Match(False, blinks, 0.0, 0.0)
    best = max(total for total, _, _ in tries)
    # Several start times can fit equally well. The middle one is the safest.
    level = [t for t in tries if t[0] > 0.97 * best]
    _, start, agreement = level[len(level) // 2]
    return Match(True, True, start, agreement)
