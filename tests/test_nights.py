"""The promises the whole idea rests on: a silent site is never shown as proven, whatever else happens."""

from datetime import datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from server.clock import INDIA, deadline_of, night_of
from server.danger import level, site_points
from server.nights import Proof, Status, judge_night

DEADLINE = datetime(2026, 12, 25, 20, 0, tzinfo=INDIA)
moments = st.integers(-480, 900).map(lambda m: DEADLINE + timedelta(minutes=m))
proofs = st.lists(st.builds(Proof, moments, st.sampled_from(["pass", "fail", "unknown", None])), max_size=6)


@given(proofs=proofs, now=moments, excused=st.booleans())
def test_proven_needs_a_clear_pass_in_time_with_no_later_fail(proofs, now, excused):
    status = judge_night(proofs, DEADLINE, now, excused)
    in_time = [p.received_at for p in proofs if p.outcome == "pass" and p.received_at <= DEADLINE]
    fails = [p.received_at for p in proofs if p.outcome == "fail"]
    if status is Status.PROVEN:
        assert not excused and in_time and all(f <= max(in_time) for f in fails)


@given(proofs=proofs.map(lambda ps: [p for p in ps if p.outcome not in ("pass", "fail")]), now=moments)
def test_silence_and_unclear_videos_are_never_proof(proofs, now):
    assert judge_night(proofs, DEADLINE, now) is (Status.SILENT if now > DEADLINE else Status.WAITING)


@given(proofs=proofs, now=moments)
def test_an_excuse_never_makes_a_night_proven_or_hides_a_failed_video(proofs, now):
    before, after = judge_night(proofs, DEADLINE, now), judge_night(proofs, DEADLINE, now, excused=True)
    assert after is (Status.FAILED if before is Status.FAILED else Status.EXCUSED)


@given(proofs=proofs, now=moments, order=st.randoms())
def test_the_order_videos_are_read_in_changes_nothing(proofs, now, order):
    unique = list({p.received_at: p for p in proofs}.values())
    mixed = unique.copy()
    order.shuffle(mixed)
    assert judge_night(mixed, DEADLINE, now) is judge_night(unique, DEADLINE, now)


@pytest.mark.parametrize("hour, night", [("2026-12-25T12:00", "2026-12-25"), ("2026-12-26T02:00", "2026-12-25"), ("2026-12-26T11:59", "2026-12-25"), ("2026-12-26T12:00", "2026-12-26")])
def test_after_midnight_it_is_still_the_same_night(hour, night):
    moment = datetime.fromisoformat(hour).replace(tzinfo=INDIA)
    assert night_of(moment).isoformat() == night
    assert deadline_of(night_of(moment), "20:00").date().isoformat() == night


facts = {"depth_m": st.floats(0, 50), "in_lane": st.booleans(), "lit": st.booleans(), "missed_before": st.integers(0, 6)}


@given(**facts)
def test_a_site_without_proof_always_ranks_above_the_same_site_with_proof(**site):
    total = lambda status: sum(p for p, _ in site_points(status, **site))  # noqa: E731
    assert all(total(status) > total(Status.PROVEN) for status in Status if status is not Status.PROVEN)
    assert min(total(Status.SILENT), total(Status.FAILED)) > total(Status.WAITING)
    assert level(site_points(Status.SILENT, **site)) in ("high", "critical")
