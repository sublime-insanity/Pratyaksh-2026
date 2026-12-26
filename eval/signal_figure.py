"""Draws what the checker sees at three spots of one simulated video: docs/torch-signal.svg

    python -m eval.signal_figure
"""

import tempfile
from pathlib import Path
from random import Random

import cv2
import numpy as np

from server.nightcheck import new_pattern
from server.nightcheck.frames import read_video, to_light
from server.nightcheck.pattern import SLOT_SECONDS, SLOTS, match_pattern, slot_of, slot_stats, score
from server.nightcheck.steady import find_movement, move

from .simulate import Barrier, Scene, full_row, render, save

OUT = Path(__file__).parent.parent / "docs" / "torch-signal.svg"
INK, RED, GREY = "#1b1a1d", "#c92f18", "#8b888e"
LEFT, WIDE, HIGH, STEP = 250, 640, 92, 128


def main() -> None:
    row = full_row()
    middle = lambda b: (b.left + b.right) / 2  # noqa: E731
    paint = Barrier(row[1].left, row[1].right, 0, stripes=False)
    scene = Scene((row[0], paint, row[2], row[4]), lamps=((middle(row[3]), 0.55),), seed=4)
    pattern = new_pattern(Random(12))
    frames, _ = render(scene, pattern)
    with tempfile.TemporaryDirectory() as folder:
        save(frames, scene.fps, Path(folder) / "v.mp4")
        video = read_video(Path(folder) / "v.mp4")
    match = match_pattern(video.grey, video.times, pattern)
    slots = slot_of(video.times, match.start)
    shifts = find_movement(video.grey, video.times, np.array([s >= 0 and pattern[s] == 1 for s in slots]))
    light = np.stack([cv2.GaussianBlur(move(to_light(f), s), (3, 3), 0) for f, s in zip(video.grey, shifts)])
    rise, _, follows = score(*slot_stats(light, slots), pattern)
    height, width = light.shape[1:]
    road = float(np.median(rise[int(height * 0.88) :]))

    def brightest(b: Barrier) -> tuple[int, int]:
        part = rise[int(0.5 * height) : int(0.62 * height), int(b.left * width) : int(b.right * width)]
        y, x = np.unravel_index(part.argmax(), part.shape)
        return y + int(0.5 * height), x + int(b.left * width)

    spots = [
        ("Reflective barricade", brightest(row[0]), RED),
        ("White paint, no reflector", brightest(paint), INK),
        ("Warning lamp in the gap", (int(0.55 * height), int(middle(row[3]) * width)), INK),
    ]
    end = SLOTS * SLOT_SECONDS
    x_at = lambda t: LEFT + (t - match.start) / end * WIDE  # noqa: E731
    parts = [f'<text x="{LEFT}" y="26" font-size="15" fill="{GREY}">Torch pattern sent by the server (on = filled)</text>']
    for i, on in enumerate(pattern):
        parts.append(f'<rect x="{LEFT + i * WIDE / SLOTS + 1:.1f}" y="38" width="{WIDE / SLOTS - 2:.1f}" height="18" fill="{INK if on else "#fff"}" stroke="{INK}"/>')
    for n, (name, (y, x), colour) in enumerate(spots):
        top = 84 + n * STEP
        base = top + HIGH
        for i, on in enumerate(pattern):
            if on:
                parts.append(f'<rect x="{LEFT + i * WIDE / SLOTS:.1f}" y="{top}" width="{WIDE / SLOTS:.1f}" height="{HIGH}" fill="#f1efec"/>')
        keep = (video.times >= match.start) & (video.times <= match.start + end)
        line = " ".join(f"{x_at(t):.1f},{base - v * HIGH:.1f}" for t, v in zip(video.times[keep], light[keep, y, x]))
        parts.append(f'<path d="M{LEFT} {top}V{base}H{LEFT + WIDE}" fill="none" stroke="{GREY}"/><polyline points="{line}" fill="none" stroke="{colour}" stroke-width="2.6" stroke-linejoin="round"/>')
        parts.append(f'<text x="{LEFT - 10}" y="{top + 12}" font-size="14" text-anchor="end" fill="{GREY}">1</text><text x="{LEFT - 10}" y="{base}" font-size="14" text-anchor="end" fill="{GREY}">0</text>')
        parts.append(f'<text x="0" y="{top + 42}" font-size="17" font-weight="700" fill="{colour}">{name}</text>')
        times_road = rise[y, x] / road
        verdict = "accepted" if follows[y, x] >= 0.9 and times_road >= 10 and rise[y, x] >= 0.06 else "rejected"
        against = f"{times_road:.{0 if times_road >= 10 else 1}f} × road" if times_road > 0 else "no brighter"
        for k, words in enumerate((f"r = {follows[y, x]:.2f}".replace("-", "−"), against, verdict)):
            parts.append(f'<text x="{LEFT + WIDE + 18}" y="{top + 26 + k * 24}" font-size="17" fill="{colour}" font-weight="{700 if k == 2 else 400}">{words}</text>')
        print(name, "r", round(float(follows[y, x]), 3), "rise", round(float(rise[y, x]), 3), "times road", round(times_road, 1), verdict)
    bottom = 84 + 2 * STEP + HIGH
    parts += [f'<text x="{LEFT + s * WIDE / end:.1f}" y="{bottom + 22}" font-size="14" text-anchor="middle" fill="{GREY}">{s} s</text>' for s in range(6)]
    OUT.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-20 0 1060 {bottom + 36}" font-family="Helvetica, Arial, sans-serif">'
        f'<title>Light measured at three spots of a simulated video while the torch blinks</title><rect x="-20" width="1060" height="{bottom + 36}" fill="#fff"/>{"".join(parts)}</svg>\n'
    )


if __name__ == "__main__":
    main()
