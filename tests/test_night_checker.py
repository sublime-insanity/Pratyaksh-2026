"""Tests for the night checker. All videos here are simulated."""

import random
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from eval.simulate import Barrier, Scene, full_row, render, save
from server.nightcheck import Outcome, Plan, Reason, check_video, new_pattern
from server.nightcheck.check import check_frames
from server.nightcheck.decide import decide, widest_gap
from server.nightcheck.frames import Video
from server.nightcheck.pattern import FOLLOWS, SECONDS, SLOT_SECONDS, SLOTS, all_patterns, is_valid, match_pattern
from server.nightcheck.reflectors import Box

PLAN = Plan(width_m=8, max_gap_m=1.5)
TONIGHT, OLD = new_pattern(random.Random(1)), new_pattern(random.Random(2))
ROW = full_row()
GAP = ROW[:2] + ROW[3:]
PASS, FAIL, UNKNOWN = Outcome.PASS, Outcome.FAIL, Outcome.UNKNOWN

# scene, pattern the torch really used, expected outcome, expected reason
SCENES = {
    "full row": (Scene(ROW), TONIGHT, PASS, Reason.COVERED),
    "full row with lamps": (Scene(ROW, lamps=((0.3, 0.5), (0.8, 0.2))), TONIGHT, PASS, Reason.COVERED),
    "barrier missing": (Scene(GAP), TONIGHT, FAIL, Reason.GAP),
    "no barriers": (Scene(()), TONIGHT, FAIL, Reason.NO_REFLECTORS),
    "plain paint": (Scene(full_row(reflective=0)), TONIGHT, FAIL, Reason.NOT_REFLECTIVE),
    "plain paint, close up": (Scene(full_row(reflective=0), metres_away=5), TONIGHT, FAIL, Reason.NOT_REFLECTIVE),
    "one barrier without tape": (Scene((*ROW[:2], Barrier(ROW[2].left, ROW[2].right, 0), *ROW[3:])), TONIGHT, FAIL, Reason.NOT_REFLECTIVE),
    "worn-out reflectors": (Scene(full_row(reflective=12)), TONIGHT, UNKNOWN, Reason.UNCLEAR),
    "steady lamp in the gap": (Scene(GAP, lamps=((0.5, 0.55),)), TONIGHT, FAIL, Reason.GAP),
    "old video": (Scene(ROW), OLD, UNKNOWN, Reason.WRONG_PATTERN),
    "torch off": (Scene(ROW), None, UNKNOWN, Reason.NO_TORCH),
    "daylight": (Scene(ROW, ambient=2.0), TONIGHT, UNKNOWN, Reason.TOO_BRIGHT),
    "lens covered": (Scene(ROW, covered=True), TONIGHT, UNKNOWN, Reason.NO_TORCH),
}


def _check(name: str):
    cv2.setNumThreads(1)
    scene, torch, *_ = SCENES[name]
    return check_frames(Video(*render(scene, torch)), TONIGHT, PLAN)


@pytest.fixture(scope="module")
def results():
    with ProcessPoolExecutor(3) as pool:
        return dict(zip(SCENES, pool.map(_check, SCENES)))


@pytest.mark.parametrize("name", SCENES)
def test_scene_gets_the_right_answer(results, name):
    *_, outcome, reason = SCENES[name]
    assert (results[name].outcome, results[name].reason) == (outcome, reason), results[name].message


@pytest.mark.parametrize("seed", range(4))
def test_a_blinking_lamp_never_fills_a_gap(seed):
    """It may look like a faint reflector for a moment, so "unknown" is fine too."""
    scene = Scene(GAP, blinking_lamps=((0.5, 0.55),), seed=seed)
    assert check_frames(Video(*render(scene, TONIGHT)), TONIGHT, PLAN).outcome is not PASS


def test_the_gap_is_found_in_the_right_place(results):
    gap = results["barrier missing"].gap
    assert gap.left == pytest.approx(ROW[1].right, abs=0.03)
    assert gap.right == pytest.approx(ROW[3].left, abs=0.03)
    assert gap.metres == pytest.approx((ROW[3].left - ROW[1].right) / 0.9 * 8, abs=0.25)


@pytest.mark.xfail(strict=True, reason="Known weakness: any reflector in the gap counts, even a number plate")
def test_a_number_plate_does_not_hide_a_gap():
    video = Video(*render(Scene(GAP, plates=((0.47, 0.53),)), TONIGHT))
    assert check_frames(video, TONIGHT, PLAN).outcome is not PASS


# --- Files ---


@pytest.fixture(scope="module")
def good_file(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("video") / "good.mp4"
    save(render(Scene(ROW), TONIGHT)[0], 30, path)
    return path


def test_a_saved_video_passes_and_comes_with_a_picture(good_file, tmp_path):
    picture = tmp_path / "why.png"
    assert check_video(good_file, TONIGHT, PLAN, picture).outcome is PASS
    assert cv2.imread(str(picture)).shape == (360, 640 * 3 + 8, 3)


@pytest.mark.parametrize("part", [0, 100, 0.5])
def test_broken_files_are_unknown(good_file, tmp_path, part):
    data = good_file.read_bytes()
    path = tmp_path / "broken.mp4"
    path.write_bytes(data[: int(len(data) * part) if isinstance(part, float) else part])
    assert check_video(path, TONIGHT, PLAN).reason is Reason.UNREADABLE


def test_a_missing_file_and_a_text_file_are_unknown(tmp_path):
    (tmp_path / "note.mp4").write_text("not a video")
    for name in ("note.mp4", "missing.mp4"):
        assert check_video(tmp_path / name, TONIGHT, PLAN).reason is Reason.UNREADABLE


def test_a_video_cut_short_is_unknown():
    frames, times = render(Scene(ROW), TONIGHT)
    assert check_frames(Video(frames[:90], times[:90]), TONIGHT, PLAN).reason is Reason.TOO_SHORT


# --- The torch pattern ---


def _one_light(pattern, delay: float = 0.15) -> Video:
    """The simplest video that shows a pattern: the whole picture blinks."""
    times = np.arange(0, SECONDS + 2.0, 1 / 30)
    slot = np.floor((times - delay) / SLOT_SECONDS).astype(int)
    on = np.array([0 <= s < SLOTS and pattern[s] == 1 for s in slot])
    grain = np.random.default_rng(0).integers(0, 3, (len(times), 18, 32))
    return Video((np.where(on, 160, 20)[:, None, None] + grain).astype(np.uint8), times)


def test_patterns_are_balanced_and_there_are_plenty():
    assert len(all_patterns()) == len(set(all_patterns())) > 400
    assert all(sum(p) == SLOTS // 2 for p in all_patterns())
    assert is_valid(new_pattern())
    assert not is_valid((1,) * SLOTS)


@pytest.mark.parametrize("delay", [0.0, 0.45, 0.8, 1.15, 1.6])
def test_no_other_pattern_can_be_mistaken_for_tonights(delay):
    """Tries every other pattern there is."""
    others = [p for p in all_patterns() if p != TONIGHT]
    assert not [p for p in others if _follows(_one_light(p, delay), TONIGHT)]


def _follows(video: Video, pattern) -> bool:
    return match_pattern(video.grey, video.times, pattern).follows


@pytest.mark.parametrize("delay", [0, 0.2, 0.4, 0.6, 0.8, 1.1, 1.3, 1.55])
def test_a_slow_torch_is_still_recognised(delay):
    video = _one_light(TONIGHT, delay)
    match = match_pattern(video.grey, video.times, TONIGHT)
    assert match.follows and match.start == pytest.approx(delay, abs=0.08)


def test_a_torch_as_slow_as_a_real_phones_passes_a_good_site_and_fails_a_gap():
    """The first real phone lit its torch 1.1 s into the video. The checker used to stop looking at 0.9 s."""
    for barriers, answer in ((ROW, PASS), ((*ROW[:2], *ROW[3:]), Outcome.FAIL)):
        frames, times = render(Scene(barriers, delay=1.1, after=2.0), TONIGHT)
        assert check_frames(Video(frames, times), TONIGHT, PLAN).outcome is answer


def test_an_invalid_pattern_is_refused():
    with pytest.raises(ValueError):
        check_frames(_one_light(TONIGHT), (1,) * SLOTS, PLAN)


@settings(max_examples=25, deadline=None)
@given(seed=st.integers(0, 2**32 - 1), level=st.integers(0, 80), grain=st.integers(1, 60), flicker=st.integers(0, 60))
def test_light_that_ignores_the_pattern_never_passes(seed, level, grain, flicker):
    r = np.random.default_rng(seed)
    times = np.arange(0, SECONDS + 1, 1 / 20)
    wobble = r.integers(0, flicker + 1, (len(times), 1, 1))
    frames = np.clip(level + wobble + r.integers(0, grain, (len(times), 72, 128)), 0, 255).astype(np.uint8)
    assert check_frames(Video(frames, times), TONIGHT, PLAN).outcome is not PASS


# --- The decision ---

fraction = st.floats(0, 1, allow_nan=False)
box = st.tuples(fraction, fraction, fraction, fraction).map(
    lambda v: Box(min(v[0], v[1]), min(v[2], v[3]), max(v[0], v[1]), max(v[2], v[3]))
)
boxes = st.lists(box, max_size=8)


@given(sure=boxes, maybe=boxes)
def test_a_pass_always_means_no_gap_is_too_wide(sure, maybe):
    result = decide(sure, maybe, PLAN)
    assert (result.outcome is PASS) == (widest_gap(sure, PLAN).metres <= PLAN.max_gap_m)


@given(sure=st.lists(box, min_size=1, max_size=8), maybe=boxes, data=st.data())
def test_taking_a_reflector_away_never_turns_a_problem_into_a_pass(sure, maybe, data):
    gone = data.draw(st.integers(0, len(sure) - 1))
    if decide(sure, maybe, PLAN).outcome is not PASS:
        assert decide(sure[:gone] + sure[gone + 1 :], maybe, PLAN).outcome is not PASS


@given(maybe=boxes)
def test_faint_reflectors_alone_never_pass(maybe):
    assert decide([], maybe, PLAN).outcome is not PASS


@given(sure=boxes, maybe=boxes, dull=boxes)
def test_dull_objects_never_change_the_answer(sure, maybe, dull):
    assert decide(sure, maybe, PLAN, dull).outcome is decide(sure, maybe, PLAN).outcome


@given(x=fraction, width=fraction)
def test_a_sign_above_the_site_never_counts(x, width):
    sign = Box(x, 0.05, min(1, x + width), 0.2)
    assert widest_gap([sign], PLAN).metres == pytest.approx(PLAN.width_m)


@pytest.mark.parametrize("width, gap", [(8, 8), (8, 0), (8, -1), (0, 1), (float("nan"), 1)])
def test_a_plan_that_could_never_fail_is_refused(width, gap):
    with pytest.raises(ValueError):
        Plan(width, gap)


def test_even_the_two_most_alike_patterns_are_below_the_match_limit():
    alike = np.corrcoef(np.array(all_patterns(), float))
    np.fill_diagonal(alike, -1)
    assert alike.max() == pytest.approx(1 - 2 / 7)
    assert alike.max() < FOLLOWS
