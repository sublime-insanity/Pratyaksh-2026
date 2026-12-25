"""A road work from the day it opens to the day it closes, with the clock moved by hand."""

from datetime import datetime, timedelta

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from eval.demo import SITES, SetClock, fill
from eval.simulate import Scene, full_row, render, save
from server.app import create_app
from server.clock import INDIA

NEW = {
    "officer": "A. Das", "name": "Pipe trench", "contractor": "Test Works", "latitude": 20.3, "longitude": 85.8, "width_m": 8,
    "max_gap_m": 1.5, "deadline": "20:00", "depth_m": 1.2, "in_lane": True, "lit": False,
}
ROW = full_row()
PHOTO = cv2.imencode(".jpg", np.full((60, 80, 3), 120, np.uint8))[1].tobytes()


@pytest.fixture
def clock():
    return SetClock(datetime(2026, 12, 25, 17, 0, tzinfo=INDIA))


@pytest.fixture
def app(tmp_path, clock):
    return create_app(tmp_path / "dist", tmp_path / "data", clock)


@pytest.fixture
def public(app):
    return TestClient(app)


@pytest.fixture
def engineer(app):
    return TestClient(app, headers={"X-Engineer-Code": app.state.code})


def at(clock, hour, minute=0, day=25):
    clock.moment = datetime(2026, 12, day, hour, minute, tzinfo=INDIA)


def send_video(public, site, tmp_path, barriers=ROW):
    check = public.post(f"/api/night-checks/for/{site['record_key']}").json()
    save(render(Scene(barriers), tuple(check["pattern"]))[0], 30, tmp_path / "v.mp4")
    return public.post(f"/api/night-checks/{check['id']}/video", files={"video": (tmp_path / "v.mp4").read_bytes()}).json()


def only(client, path="/api/sites"):
    found = client.get(path).json()
    assert len(found) == 1
    return found[0]


def test_silence_raises_an_alert_and_a_public_warning_without_anyone_doing_anything(engineer, public, clock):
    assert engineer.post("/api/sites", json=NEW).json()["status"] == "waiting"
    assert only(public, "/api/map")["state"] == "not_proven"
    at(clock, 20, 1)
    site = only(engineer)
    assert (site["status"], site["needs_someone"], site["level"]) == ("silent", True, "critical")
    assert site["says"] == "No proof arrived by 8:00 pm."
    assert only(public, "/api/map")["state"] == "not_proven"


def test_a_good_video_in_time_proves_tonight_but_not_tomorrow(engineer, public, clock, tmp_path):
    site = engineer.post("/api/sites", json=NEW).json()
    at(clock, 19, 30)
    answer = send_video(public, site, tmp_path)
    assert (answer["outcome"], answer["practice"]) == ("pass", False)
    at(clock, 23)
    assert only(engineer)["status"] == "proven"
    assert only(public, "/api/map")["state"] == "proven"
    at(clock, 12, 0, day=26)
    assert only(engineer)["status"] == "waiting"
    assert only(public, "/api/map")["state"] == "not_proven"
    at(clock, 20, 1, day=26)
    assert [n["status"] for n in only(engineer)["nights"]] == ["proven", "silent"]


def test_a_failed_video_shows_why_and_a_late_fix_stays_late(engineer, public, clock, tmp_path):
    site = engineer.post("/api/sites", json=NEW).json()
    at(clock, 19, 30)
    assert send_video(public, site, tmp_path, ROW[:2] + ROW[3:])["outcome"] == "fail"
    seen = only(engineer)
    assert seen["status"] == "failed" and public.get(seen["picture"]).status_code == 200
    at(clock, 20, 45)
    assert send_video(public, site, tmp_path)["outcome"] == "pass"
    assert only(engineer)["status"] == "late"
    assert only(public, "/api/map")["state"] == "not_proven"


def test_a_practice_video_never_counts_for_a_site(engineer, public, clock, tmp_path):
    engineer.post("/api/sites", json=NEW)
    at(clock, 19)
    check = public.post("/api/night-checks/practice", json={"width_m": 8, "max_gap_m": 1.5}).json()
    save(render(Scene(ROW), tuple(check["pattern"]))[0], 30, tmp_path / "v.mp4")
    assert public.post(f"/api/night-checks/{check['id']}/video", files={"video": (tmp_path / "v.mp4").read_bytes()}).json()["outcome"] == "pass"
    assert only(engineer)["status"] == "waiting"


def test_an_excuse_keeps_the_officers_name_and_the_public_warning(engineer, public, clock):
    site = engineer.post("/api/sites", json=NEW).json()
    at(clock, 21)
    assert engineer.post(f"/api/sites/{site['id']}/excuse", json={"officer": "A. Das", "reason": ""}).status_code == 422
    seen = engineer.post(f"/api/sites/{site['id']}/excuse", json={"officer": "A. Das", "reason": "Flooded"}).json()
    assert (seen["status"], seen["says"]) == ("excused", "Excused by A. Das: Flooded")
    assert only(public, "/api/map")["state"] == "not_proven"
    at(clock, 20, 1, day=26)
    assert only(engineer)["status"] == "silent"  # an excuse lasts one night


def test_a_site_added_after_the_deadline_owes_proof_tomorrow_and_is_not_proven_until_then(engineer, public, clock):
    at(clock, 22)
    site = engineer.post("/api/sites", json=NEW).json()
    assert (site["status"], site["says"]) == ("waiting", "Proof is due by 8:00 pm on 26 Dec.")
    assert only(public, "/api/map")["state"] == "not_proven"
    at(clock, 20, 1, day=26)
    assert only(engineer)["status"] == "silent"


def test_closing_needs_a_photo_and_a_name_and_ends_the_crews_link(engineer, public, clock):
    site = engineer.post("/api/sites", json=NEW).json()
    close = f"/api/sites/{site['id']}/close"
    assert engineer.post(close, data={"officer": "A. Das"}).status_code == 422
    assert engineer.post(close, data={"officer": "A. Das"}, files={"photo": b"not a photo"}).status_code == 422
    assert only(public, "/api/map")
    assert engineer.post(close, data={"officer": "A. Das"}, files={"photo": PHOTO}).status_code == 200
    assert public.get("/api/map").json() == [] == engineer.get("/api/sites").json()
    assert public.post(f"/api/night-checks/for/{site['record_key']}").status_code == 410


def test_a_confirmed_hazard_stays_on_the_map_until_the_fix_is_proven(engineer, public):
    where = {"latitude": 20.3, "longitude": 85.8}
    report = public.post("/api/reports", data={"kind": "open_manhole", "note": "private words", **where}, files={"photo": PHOTO}).json()["id"]
    pin = only(public, "/api/map")
    assert pin == {"what": "Open manhole", "state": "reported", "example": False, **where}  # nothing the reporter wrote
    who = {"officer": "A. Das"}
    assert engineer.post(f"/api/reports/{report}/fixed", data=who, files={"photo": PHOTO}).status_code == 409
    assert engineer.post(f"/api/reports/{report}/confirm", json=who).json() == {"status": "confirmed"}
    assert engineer.post(f"/api/reports/{report}/dismiss", json={**who, "reason": "made a mistake"}).status_code == 409
    assert engineer.post(f"/api/reports/{report}/fixed", data=who).status_code == 422
    assert only(public, "/api/map")["state"] == "confirmed"
    assert engineer.post(f"/api/reports/{report}/fixed", data=who, files={"photo": PHOTO}).status_code == 200
    assert public.get("/api/map").json() == []


def test_only_engineers_can_see_or_change_records(engineer, public):
    site = engineer.post("/api/sites", json=NEW).json()
    report = public.post("/api/reports", data={"kind": "pothole", "place": "Gate 2"}, files={"photo": PHOTO}).json()["id"]
    who = {"officer": "A. Das", "reason": "because"}
    for address in ("/api/sites", "/api/reports"):
        assert public.get(address).status_code == 401
        assert public.get(address, headers={"X-Engineer-Code": "wrong"}).status_code == 401
    assert public.post("/api/sites", json=NEW).status_code == 401
    for address in (f"/api/sites/{site['id']}/excuse", f"/api/sites/{site['id']}/handling", f"/api/reports/{report}/confirm", f"/api/reports/{report}/dismiss"):
        assert public.post(address, json=who).status_code == 401
    for address in (f"/api/sites/{site['id']}/close", f"/api/reports/{report}/fixed"):
        assert public.post(address, data=who, files={"photo": PHOTO}).status_code == 401
    crew = public.get(f"/api/night-checks/for/{site['record_key']}").json()
    assert set(crew) == {"name", "width_m", "max_gap_m", "due", "status", "says", "example"}
    assert public.get("/api/night-checks/for/guess").status_code == 404


@pytest.mark.parametrize("wrong", [{"deadline": "07:00"}, {"deadline": "24:00"}, {"max_gap_m": 9}, {"officer": " "}, {"latitude": 91}, {"name": ""}])
def test_a_site_with_wrong_details_is_refused(engineer, wrong):
    assert engineer.post("/api/sites", json={**NEW, **wrong}).status_code == 422


def test_the_demo_shows_every_status_and_labels_everything_as_an_example(tmp_path):
    now = datetime(2026, 12, 25, 21, 30, tzinfo=INDIA)
    fill(tmp_path / "data", now)
    app = create_app(tmp_path / "dist", tmp_path / "data", lambda: now + timedelta(minutes=1))
    client = TestClient(app, headers={"X-Engineer-Code": app.state.code})
    sites = client.get("/api/sites").json()
    assert len(sites) == len(SITES)
    assert sorted(s["status"] for s in sites) == ["excused", "failed", "proven", "silent", "waiting"]
    assert sites[0]["status"] == "silent"
    assert all(x["example"] for x in sites + client.get("/api/reports").json() + client.get("/api/map").json())
