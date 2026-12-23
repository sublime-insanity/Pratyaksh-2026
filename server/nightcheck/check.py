"""Runs the questions in order and gives one answer. Any doubt ends in "unknown", never in a pass."""

from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np

from .decide import Outcome, Plan, Reason, Result, decide
from .frames import Unreadable, Video, read_video
from .pattern import SECONDS, Pattern, is_valid, match_pattern, slot_of
from .reflectors import Found, find_reflectors
from .steady import find_movement

NIGHT_GREY = 90  # 0-255; brighter than this without the torch is not night
MOST_MOVEMENT = 0.12  # of the picture width, from one side to the other


def _unknown(reason: Reason, message: str, **measured: float) -> Result:
    return Result(Outcome.UNKNOWN, reason, message, measured=measured)


def check_video(path: Path | str, pattern: Pattern, plan: Plan, picture: Path | str | None = None) -> Result:
    try:
        video = read_video(Path(path))
    except Unreadable:
        return _unknown(Reason.UNREADABLE, "This video couldn’t be opened. Record it again.")
    return check_frames(video, pattern, plan, picture)


def check_frames(video: Video, pattern: Pattern, plan: Plan, picture: Path | str | None = None) -> Result:
    if not is_valid(pattern):
        raise ValueError("not a torch pattern")
    if video.times[-1] < SECONDS or len(video.times) / video.times[-1] < 12:
        return _unknown(Reason.TOO_SHORT, "This video is too short or skips too much. Record it again.")

    # The darkest moments show the scene without the torch.
    brightness = np.median(video.grey[:, :, ::4], axis=(1, 2))
    darkest = float(np.percentile(brightness, 20))
    if darkest > NIGHT_GREY:
        return _unknown(Reason.TOO_BRIGHT, "It’s too bright to check reflectors. Record after dark.", brightness=darkest)

    match = match_pattern(video.grey, video.times, pattern)
    if not match.follows:
        if match.blinks:
            return _unknown(
                Reason.WRONG_PATTERN,
                "The light in this video doesn’t follow tonight’s torch pattern. Make a new recording.",
                brightness=darkest,
            )
        return _unknown(Reason.NO_TORCH, "The torch can’t be seen in this video. Check it’s on and not covered.", brightness=darkest)

    slots = slot_of(video.times, match.start)
    torch_on = np.array([s >= 0 and pattern[s] == 1 for s in slots])
    shifts = find_movement(video.grey, video.times, torch_on)
    used = slots >= 0
    movement = float(np.ptp(shifts[used], axis=0).max() / video.grey.shape[2])
    measured = {"brightness": darkest, "agreement": match.agreement, "movement": movement, "torch_delay": match.start}
    if movement > MOST_MOVEMENT:
        return _unknown(Reason.TOO_SHAKY, "The phone moved too much. Hold it still and record again.", **measured)

    found = find_reflectors(video.grey, shifts, slots, pattern)
    result = replace(decide(found.sure, found.maybe, plan, found.dull), measured=measured)
    if picture is not None:
        save_picture(Path(picture), found, result, plan)
    return result


def save_picture(path: Path, found: Found, result: Result, plan: Plan) -> None:
    """Torch off, torch on, and what shone back, so an engineer can see why."""
    height, width = found.torch_off.shape
    panels = [cv2.cvtColor((np.clip(p, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR) for p in (found.torch_off, found.torch_on, found.shone_back)]
    last = panels[2]
    spot = lambda x, y: (int(x * width), int(y * height))  # noqa: E731
    cv2.rectangle(last, spot(plan.left, plan.top), spot(plan.right, plan.bottom), (140, 140, 140), 1)
    for r in result.reflectors:
        cv2.rectangle(last, spot(r.left, r.top), spot(r.right, r.bottom), (120, 220, 90), 2)
    if result.gap and result.outcome is not Outcome.PASS:
        red = last.copy()
        cv2.rectangle(red, spot(result.gap.left, plan.top), spot(result.gap.right, plan.bottom), (28, 52, 217), -1)
        cv2.addWeighted(red, 0.55, last, 0.45, 0, last)
    line = np.full((height, 4, 3), 255, np.uint8)
    cv2.imwrite(str(path), np.hstack([panels[0], line, panels[1], line, panels[2]]))
