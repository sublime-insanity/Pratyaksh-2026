"""Turns road photos and hazard boxes into what the network sees."""

import cv2
import numpy as np

from .photos import Box, Photo

SIDE = 512  # photos are resized to this square
CELL = 16  # pixels of that square behind each answer
GRID = SIDE // CELL
FULL = (0.0, 0.0, 1.0, 1.0)


def crop(image: np.ndarray, view: Box) -> np.ndarray:
    height, width = image.shape[:2]
    left, top, right, bottom = view
    part = image[int(top * height) : max(int(bottom * height), 1), int(left * width) : max(int(right * width), 1)]
    shrinking = part.shape[0] > SIDE
    return cv2.resize(part, (SIDE, SIDE), interpolation=cv2.INTER_AREA if shrinking else cv2.INTER_LINEAR)


def boxes_in_view(boxes: tuple[Box, ...], view: Box) -> list[tuple[Box, float]]:
    """Each box as seen in the view, with how much of it is still visible."""
    left, top, right, bottom = view
    wide, high = right - left, bottom - top
    seen = []
    for l, t, r, b in boxes:
        x0, y0, x1, y1 = max(l, left), max(t, top), min(r, right), min(b, bottom)
        if x1 > x0 and y1 > y0:
            shown = (x1 - x0) * (y1 - y0) / max((r - l) * (b - t), 1e-9)
            seen.append((((x0 - left) / wide, (y0 - top) / high, (x1 - left) / wide, (y1 - top) / high), shown))
    return seen


def answer_grid(boxes: tuple[Box, ...], view: Box) -> tuple[np.ndarray, np.ndarray]:
    """What each cell should say, and which cells count. Edges of a hazard don't count either way."""
    answer = np.zeros((GRID, GRID), np.float32)
    counts = np.ones((GRID, GRID), np.float32)
    centres = (np.arange(GRID) + 0.5) / GRID
    for (l, t, r, b), shown in boxes_in_view(boxes, view):
        touched = np.ix_((centres > t - 0.5 / GRID) & (centres < b + 0.5 / GRID), (centres > l - 0.5 / GRID) & (centres < r + 0.5 / GRID))
        counts[touched] = np.maximum(answer[touched], 0)
        if shown < 0.4:
            continue
        inside = np.ix_((centres > t) & (centres < b), (centres > l) & (centres < r))
        answer[inside] = counts[inside] = 1
        middle = min(int((t + b) / 2 * GRID), GRID - 1), min(int((l + r) / 2 * GRID), GRID - 1)
        answer[middle] = counts[middle] = 1
    return answer, counts


def _around(box: Box, zoom: float, shift: float, random: np.random.Generator) -> Box:
    """A square crop with the box somewhere near its middle."""
    l, t, r, b = box
    side = min(1.0, max(0.12, max(r - l, b - t) * zoom))
    x = (l + r) / 2 + random.uniform(-shift, shift) * side
    y = (t + b) / 2 + random.uniform(-shift, shift) * side
    left, top = np.clip(x - side / 2, 0, 1 - side), np.clip(y - side / 2, 0, 1 - side)
    return (float(left), float(top), float(left + side), float(top + side))


def random_view(photo: Photo, random: np.random.Generator) -> Box:
    """The whole photo, or a closer look, since people reporting a hazard stand near it."""
    if random.random() < 0.35:
        return FULL
    boxes = [box for kind in photo.boxes for box in kind]
    if boxes and random.random() < 0.8:
        return _around(boxes[random.integers(len(boxes))], random.uniform(1.3, 6), 0.35, random)
    side = random.uniform(0.15, 1.0)
    left, top = random.uniform(0, 1 - side), random.uniform(min(0.35, 1 - side), 1 - side)  # mostly road
    return (left, top, left + side, top + side)


def close_up(photo: Photo, random: np.random.Generator, with_potholes: list[Photo]) -> Box:
    """SIMULATED close-up, for testing: a crop around a pothole.

    A photo without potholes borrows its crop from one that has them. Otherwise the zoom alone would give the answer away.
    """
    source = photo if photo.shows(0) else with_potholes[random.integers(len(with_potholes))]
    biggest = max(source.boxes[0], key=lambda p: (p[2] - p[0]) * (p[3] - p[1]))
    return _around(biggest, random.uniform(1.6, 3.5), 0.2, random)


def change_light(image: np.ndarray, random: np.random.Generator) -> np.ndarray:
    light = (image / 255.0).astype(np.float32) ** random.uniform(0.6, 1.8)
    light = (light - 0.5) * random.uniform(0.7, 1.3) + 0.5 + random.uniform(-0.1, 0.1)
    light *= random.uniform(0.9, 1.1, 3).astype(np.float32)
    if random.random() < 0.3:
        light = cv2.GaussianBlur(light, (0, 0), random.uniform(0.4, 1.6))
    if random.random() < 0.3:
        light += random.standard_normal(light.shape, dtype=np.float32) * random.uniform(0.01, 0.05)
    out = (np.clip(light, 0, 1) * 255).astype(np.uint8)
    if random.random() < 0.3:
        out = cv2.imdecode(cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, int(random.integers(35, 85))])[1], cv2.IMREAD_COLOR)
    return out
