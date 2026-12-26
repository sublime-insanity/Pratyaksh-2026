"""Makes night road videos with known answers. SIMULATED: these are not recordings of real sites.

Light is added up in real proportions (paint spreads it, reflectors return it, distance weakens
it) and only then turned into what a phone camera would save, with noise, shake and compression.
"""

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from server.nightcheck.pattern import SECONDS, SLOT_SECONDS, SLOTS, Pattern

WIDTH, HEIGHT = 640, 360


@dataclass(frozen=True)
class Barrier:
    left: float
    right: float
    reflective: float = 120.0  # times brighter than white paint in torchlight; 0 means plain paint
    stripes: bool = True


@dataclass(frozen=True)
class Scene:
    barriers: tuple[Barrier, ...]
    metres_away: float = 12.0
    torch: float = 4.0
    ambient: float = 0.004  # street light falling on the scene
    camera_gain: float = 1.0
    dims_with_torch: float = 0.8  # phones turn the picture down when the torch comes on
    noise: float = 1.0
    shake: float = 0.006  # of the picture width
    delay: float = 0.15
    after: float = 1.1  # seconds the recording goes on after the pattern should have ended
    fps: float = 30.0
    lamps: tuple[tuple[float, float], ...] = ()  # steady lamps at (x, y)
    blinking_lamps: tuple[tuple[float, float], ...] = ()
    headlight: bool = False
    high_sign: tuple[float, float] | None = None  # a road sign above the site, from x to x
    plates: tuple[tuple[float, float], ...] = ()  # number plates of parked vehicles
    covered: bool = False
    seed: int = 0


def _spot(x: float, y: float, size: float) -> np.ndarray:
    ys, xs = np.mgrid[0:HEIGHT, 0:WIDTH]
    away = np.hypot(xs - x * WIDTH, ys - y * HEIGHT) / size
    return np.exp(-(away**2)).astype(np.float32)


def render(scene: Scene, torch_pattern: Pattern | None) -> tuple[np.ndarray, np.ndarray]:
    """Frames (0-255) and their times. No pattern means the torch stays off."""
    random = np.random.default_rng(scene.seed)
    rows = np.linspace(0, 1, HEIGHT, dtype=np.float32)[:, None]
    ground = rows > 0.45

    paint = np.where(ground, 0.12, 0.02).astype(np.float32) * np.ones((1, WIDTH), np.float32)
    paint *= 1 + 0.25 * cv2.GaussianBlur(random.standard_normal((HEIGHT, WIDTH)).astype(np.float32), (0, 0), 2)
    distance = np.where(ground, 2.2 / np.clip((rows - 0.45) / 0.55, 0.03, 1), 200).astype(np.float32)
    slant = np.where(ground, np.clip(1.5 / distance, 0, 1), 1)
    returned = paint * slant / distance**2

    def board(left: float, right: float, top: float, bottom: float, away: float, strength: float, stripes: bool) -> None:
        x0, x1, y0, y1 = int(left * WIDTH), int(right * WIDTH), int(top * HEIGHT), int(bottom * HEIGHT)
        xs, ys = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
        white = ((xs + ys) // max(4, int(60 / away)) % 2 == 0) if stripes else np.ones(xs.shape, bool)
        shade = np.where(white, 0.8, 0.25).astype(np.float32)
        paint[y0:y1, x0:x1] = shade
        returned[y0:y1, x0:x1] = shade * max(1.0, strength) / away**2

    tall = np.clip(0.9 / scene.metres_away, 0.03, 0.2)
    for b in scene.barriers:
        board(b.left, b.right, 0.56 - tall / 2, 0.56 - tall * 0.1, scene.metres_away, b.reflective, b.stripes)
        board(b.left, b.right, 0.56 + tall * 0.1, 0.56 + tall / 2, scene.metres_away, b.reflective, b.stripes)
    for left, right in scene.plates:
        board(left, right, 0.60, 0.63, scene.metres_away + 1, 80, False)
    if scene.high_sign:
        board(*scene.high_sign, 0.10, 0.20, scene.metres_away + 15, 300, False)

    steady = paint * scene.ambient + 0.002
    for x in random.uniform(0, 1, 5):
        steady += 0.15 * _spot(x, random.uniform(0.12, 0.35), 5)
    for x, y in scene.lamps:
        steady += 1.5 * _spot(x, y, 6) + 0.05 * _spot(x, y, 45)
    blinking = sum((1.5 * _spot(x, y, 6) for x, y in scene.blinking_lamps), np.zeros((HEIGHT, WIDTH), np.float32))

    times = np.arange(0, SECONDS + scene.after, 1 / scene.fps)
    smooth = np.exp(-0.5 * (np.arange(-24, 25) / 8) ** 2)
    drift = np.stack([np.convolve(random.standard_normal(len(times)), smooth, "same") for _ in range(2)], axis=1)
    drift *= scene.shake * WIDTH / drift.std()
    blink_rate, blink_phase, exposure = random.uniform(0.7, 1.6), random.uniform(0, 1), 1.0
    crossing = random.uniform(0.5, 2.5)
    frames = np.empty((len(times), HEIGHT, WIDTH), np.uint8)
    grains = random.standard_normal((HEIGHT * 3, WIDTH * 2), dtype=np.float32)  # a new corner of this for each frame
    for i, t in enumerate(times):
        slot = int((t - scene.delay) // SLOT_SECONDS)
        on = torch_pattern is not None and 0 <= slot < SLOTS and torch_pattern[slot] == 1
        light = steady.copy()
        if on:
            light += returned * scene.torch
        if (t * blink_rate + blink_phase) % 1 < 0.5:
            light += blinking
        if scene.headlight:
            x = (t - crossing) / 2.0
            light += 1.5 * _spot(x, 0.5, 14) + 0.10 * _spot(x, 0.55, 120) * paint / 0.12
        exposure += ((scene.dims_with_torch if on else 1.0) - exposure) * 0.35
        move = np.float32([[1, 0, drift[i, 0]], [0, 1, drift[i, 1]]])
        light = cv2.warpAffine(light, move, (WIDTH, HEIGHT), borderMode=cv2.BORDER_REPLICATE)
        light = light * scene.camera_gain * exposure * (0.0 if scene.covered else 1.0)
        down, across = random.integers(0, HEIGHT * 2), random.integers(0, WIDTH)
        grain = grains[down : down + HEIGHT, across : across + WIDTH]
        light += grain * np.sqrt(light * 0.0006 + 0.000004) * scene.noise
        frames[i] = np.clip(np.clip(light, 0, 1) ** (1 / 2.2) * 255, 0, 255)
    return frames, times


def save(frames: np.ndarray, fps: float, path: Path) -> None:
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (WIDTH, HEIGHT))
    if not out.isOpened():
        raise RuntimeError("could not write the video")
    for frame in frames:
        out.write(cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR))
    out.release()


def full_row(count: int = 5, reflective: float = 120.0, left: float = 0.06, right: float = 0.94, space: float = 0.02) -> tuple[Barrier, ...]:
    """Barriers side by side across the whole site."""
    each = (right - left - space * (count - 1)) / count
    return tuple(Barrier(left + i * (each + space), left + i * (each + space) + each, reflective) for i in range(count))
