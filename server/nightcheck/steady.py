"""How did the phone move? Frames are lined up so each reflector stays on the same pixels."""

import cv2
import numpy as np

FARTHEST = 0.10  # of the picture width; the search goes no further than this
WORTH_IT = 0.01  # a move must improve the match by this much, or the grain is choosing it
ALIKE = 0.5  # below this the two pictures differ too much, for example when headlights pass


def find_movement(grey: np.ndarray, times: np.ndarray, torch_on: np.ndarray) -> np.ndarray:
    """Shift of every frame, in pixels.

    Torch-on frames are lined up first, because reflectors give them plenty to hold on to.
    Dark frames are then lined up by the steady lights alone, close to where the frames
    around them say they should be.
    """
    small = np.stack([_shrink(frame) for frame in grey])
    far = round(FARTHEST * small.shape[2])
    lit = np.flatnonzero(torch_on)
    reference = small[lit[len(lit) // 2]]
    found = np.array([_best_shift(reference, small[i], far) or (np.nan, np.nan) for i in lit])
    known = ~np.isnan(found[:, 0])  # the reference frame always matches itself
    lit, found = lit[known], found[known]
    # One bad reading, such as a passing headlight, must not move the picture.
    padded = np.pad(found, ((2, 2), (0, 0)), mode="edge")
    found = np.median(np.stack([padded[i : len(found) + i] for i in range(5)]), axis=0)
    shifts = np.stack([np.interp(times, times[lit], found[:, axis]) for axis in (0, 1)], axis=1)

    dark = np.flatnonzero(~torch_on)
    on_view = np.mean([move(small[i], shifts[i]) for i in lit], axis=0)
    off_view = np.mean([move(small[i], shifts[i]) for i in dark], axis=0)
    near = far // 2
    # Reflectors vanish when the torch goes off, so leave them out of the picture to match.
    steady_lights = np.minimum(on_view, cv2.dilate(off_view, np.ones((near, near), np.uint8)))
    for i in dark:
        shifts[i] += _best_shift(steady_lights, move(small[i], shifts[i]), near) or (0.0, 0.0)
    return shifts * (grey.shape[2] / small.shape[2])


def _shrink(frame: np.ndarray) -> np.ndarray:
    half = cv2.resize(frame, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    return cv2.GaussianBlur(half, (0, 0), 1.5).astype(np.float32)


def _best_shift(reference: np.ndarray, frame: np.ndarray, far: int) -> tuple[float, float] | None:
    match = cv2.matchTemplate(frame, reference[far:-far, far:-far], cv2.TM_CCOEFF_NORMED)
    _, best, _, (x, y) = cv2.minMaxLoc(match)
    if not np.isfinite(best) or best < ALIKE:
        return None
    if best - match[far, far] < WORTH_IT:
        return 0.0, 0.0
    return x - far + _peak(match[y], x), y - far + _peak(match[:, x], y)


def _peak(line: np.ndarray, i: int) -> float:
    """Where the top really lies between pixels."""
    if not 0 < i < len(line) - 1:
        return 0.0
    before, here, after = (float(v) for v in line[i - 1 : i + 2])
    bend = before - 2 * here + after
    return 0.0 if bend >= 0 else (before - after) / (2 * bend)


def move(frame: np.ndarray, shift: np.ndarray) -> np.ndarray:
    height, width = frame.shape
    matrix = np.array([[1, 0, -shift[0]], [0, 1, -shift[1]]], np.float32)
    return cv2.warpAffine(frame, matrix, (width, height), borderMode=cv2.BORDER_REPLICATE)
