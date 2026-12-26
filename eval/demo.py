"""Fills an empty data folder with EXAMPLE sites and reports, for demos: started by ./run.sh demo

Tonight's videos are simulated, but they go through the real night checker. Earlier nights are made up.
"""

import os
import tempfile
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

import cv2
import numpy as np

from server.app import DATA
from server.clock import clock_from_settings, deadline_of, night_of
from server.nightcheck import Plan, check_video, new_pattern
from server.people import Role, hash_password
from server.store import Store

from .simulate import Scene, full_row, render, save

ROW = full_row()
GAP = ROW[:2] + ROW[3:]
ENGINEER, CONTRACTOR, RIDER = "Example engineer", "Example contractor", "Example rider"
PASSWORD = "pratyaksh"  # for the three example accounts; the sign-in page offers them in demos only
PLAN = Plan(width_m=8, max_gap_m=1.5)

# Around Bhubaneswar. The sites, contractors and results are invented.
SITES = [
    # name, latitude, longitude, deadline, depth, in lane, lit, earlier nights, tonight
    ("Water pipe trench by the bus stop", 20.2965, 85.8246, "20:00", 1.4, True, False, "pass pass none none", None),
    ("Drain repair at the market crossing", 20.2712, 85.8430, "20:30", 0.8, True, True, "pass pass pass pass", GAP),
    ("Cable work outside the school", 20.3120, 85.8190, "20:00", 0.5, False, True, "pass late pass pass", ROW),
    ("Culvert widening on the village road", 20.2480, 85.7790, "20:00", 1.8, True, False, "pass none excused", "excused"),
    ("Footpath digging near the hospital", 20.2855, 85.7980, "23:00", 0.3, False, True, "pass pass", None),
]
REPORTS = [("open_manhole", 20.3015, 85.8372, "Beside the vegetable market gate", True), ("pothole", 20.2790, 85.8120, "Left lane, just after the flyover", False)]


class SetClock:
    def __init__(self, moment: datetime) -> None:
        self.moment = moment

    def __call__(self) -> datetime:
        return self.moment


def fill(folder: Path, now: datetime) -> None:
    clock = SetClock(now)
    store, tonight = Store(folder, clock), night_of(now)
    for name, latitude, longitude, deadline, depth, in_lane, lit, earlier, today in SITES:
        past = earlier.split()
        first = tonight - timedelta(days=len(past))
        clock.moment = deadline_of(first, "15:00")
        site_id = store.add_site(
            {
                "name": name, "contractor": CONTRACTOR, "latitude": latitude, "longitude": longitude,
                "width_m": PLAN.width_m, "max_gap_m": PLAN.max_gap_m, "deadline": deadline, "depth_m": depth,
                "in_lane": in_lane, "lit": lit, "example": True, "first_night": first.isoformat(),
            },
            ENGINEER, first,
        )
        for night, what in ((first + timedelta(days=i), w) for i, w in enumerate(past)):
            _earlier_night(store, clock, site_id, night, deadline, what)
        clock.moment = deadline_of(tonight, deadline) - timedelta(minutes=25)
        if today == "excused":
            store.add_action(site_id, "excused", ENGINEER, tonight, "Road flooded, crew can’t reach the site")
        elif today:
            _tonights_video(store, site_id, today)
    password = hash_password(PASSWORD)
    store.add_person(Role.ENGINEER, ENGINEER, "engineer", password)
    store.add_person(Role.RIDER, RIDER, "rider", password)
    store.accept_invitation(store.contractors()[0]["join_key"], "contractor", password)
    clock.moment = now - timedelta(hours=3)
    for kind, latitude, longitude, place, confirmed in REPORTS:
        report_id = uuid.uuid4().hex
        store.add_report(report_id, kind, latitude, longitude, 8, place, "", example=True)
        (folder / "reports" / f"{report_id}.jpg").write_bytes(_placeholder())
        if confirmed:
            store.move_report(report_id, ["reported"], "confirmed", ENGINEER, tonight)


def _earlier_night(store: Store, clock: SetClock, site_id: str, night: date, deadline: str, what: str) -> None:
    clock.moment = deadline_of(night, deadline) + timedelta(minutes=40 if what == "late" else -20)
    if what == "excused":
        store.add_action(site_id, "excused", ENGINEER, night, "Heavy rain")
    elif what != "none":
        check_id = store.ask_for_check(new_pattern(), PLAN.width_m, PLAN.max_gap_m, site_id)
        store.claim_check(check_id)
        store.finish_check(check_id, "pass", "covered")


def _tonights_video(store: Store, site_id: str, barriers: tuple) -> None:
    pattern = new_pattern()
    check_id = store.ask_for_check(pattern, PLAN.width_m, PLAN.max_gap_m, site_id)
    store.claim_check(check_id)
    with tempfile.TemporaryDirectory() as folder:
        scene, video = Scene(barriers), Path(folder) / "simulated.mp4"
        save(render(scene, pattern)[0], scene.fps, video)
        result = check_video(video, pattern, PLAN, store.folder / "night-checks" / f"{check_id}.png")
    store.finish_check(check_id, result.outcome, result.reason)


def _placeholder() -> bytes:
    image = np.full((600, 800, 3), (70, 66, 64), np.uint8)
    cv2.putText(image, "Example, not a real photo", (90, 310), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (255, 255, 255), 3, cv2.LINE_AA)
    return cv2.imencode(".jpg", image)[1].tobytes()


if __name__ == "__main__":
    if "PRATYAKSH_DEMO_CLOCK" not in os.environ or Store(DATA).open_sites():
        raise SystemExit("Example sites never go into real records. Use ./run.sh demo")
    print("Making example sites…")
    fill(DATA, clock_from_settings()())
