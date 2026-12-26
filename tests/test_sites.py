"""A road work from the day it opens to the day it closes, with the clock moved by hand."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta

import accounts
import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from eval.demo import PASSWORD, SITES, SetClock, fill
from eval.simulate import Scene, full_row, render, save
from server.app import create_app
from server.clock import INDIA

NEW = {
    "name": "Pipe trench", "contractor": "Test Works", "latitude": 20.3, "longitude": 85.8, "width_m": 8,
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
    return accounts.engineer(app)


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


def test_a_practice_video_never_counts_for_a_site(app, engineer, public, clock, tmp_path):
    engineer.post("/api/sites", json=NEW)
    at(clock, 19)
    check = accounts.contractor(app, engineer).post("/api/night-checks/practice", json={"width_m": 8, "max_gap_m": 1.5}).json()
    save(render(Scene(ROW), tuple(check["pattern"]))[0], 30, tmp_path / "v.mp4")
    assert public.post(f"/api/night-checks/{check['id']}/video", files={"video": (tmp_path / "v.mp4").read_bytes()}).json()["outcome"] == "pass"
    assert only(engineer)["status"] == "waiting"


def test_an_excuse_keeps_the_officers_name_and_the_public_warning(engineer, public, clock):
    site = engineer.post("/api/sites", json=NEW).json()
    at(clock, 21)
    assert engineer.post(f"/api/sites/{site['id']}/excuse", json={"reason": ""}).status_code == 422
    seen = engineer.post(f"/api/sites/{site['id']}/excuse", json={"reason": "Flooded"}).json()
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
    assert engineer.post(close).status_code == 422
    assert engineer.post(close, files={"photo": b"not a photo"}).status_code == 422
    assert only(public, "/api/map")
    assert engineer.post(close, files={"photo": PHOTO}).status_code == 200
    assert public.get("/api/map").json() == [] == engineer.get("/api/sites").json()
    assert public.post(f"/api/night-checks/for/{site['record_key']}").status_code == 410


def test_a_confirmed_hazard_stays_on_the_map_until_the_fix_is_proven(engineer, public):
    where = {"latitude": 20.3, "longitude": 85.8}
    report = public.post("/api/reports", data={"kind": "open_manhole", "note": "private words", **where}, files={"photo": PHOTO}).json()["id"]
    pin = only(public, "/api/map")
    assert pin == {"what": "Open manhole", "kind": "open_manhole", "state": "reported", "example": False, **where}  # nothing the reporter wrote
    assert engineer.post(f"/api/reports/{report}/fixed", files={"photo": PHOTO}).status_code == 409
    assert engineer.post(f"/api/reports/{report}/confirm").json() == {"status": "confirmed"}
    assert engineer.post(f"/api/reports/{report}/dismiss", json={"reason": "made a mistake"}).status_code == 409
    assert engineer.post(f"/api/reports/{report}/fixed").status_code == 422
    assert only(public, "/api/map")["state"] == "confirmed"
    assert engineer.post(f"/api/reports/{report}/fixed", files={"photo": PHOTO}).status_code == 200
    assert public.get("/api/map").json() == []


UNPLACED = {k: v for k, v in NEW.items() if k not in ("latitude", "longitude")}
SPOT = {"latitude": 20.2965, "longitude": 85.8246, "accuracy_m": 9}


def test_the_crews_phone_gives_the_place_and_the_engineer_confirms_the_pin(engineer, public, clock, tmp_path):
    site = engineer.post("/api/sites", json=UNPLACED).json()
    crew = f"/api/night-checks/for/{site['record_key']}"
    assert (site["place"], site["latitude"]) == ("missing", None)
    assert [20, "No location, so riders aren’t warned"] in site["points"]
    assert public.get("/api/map").json() == []
    assert public.post(crew).status_code == 409  # no proof for a place nobody knows

    rough = public.post(f"{crew}/place", json={**SPOT, "accuracy_m": 800})
    assert rough.status_code == 422 and "800 m" in rough.json()["detail"]
    assert public.post(f"{crew}/place", json=SPOT).json()["place"] == "sent"
    pin = only(public, "/api/map")
    assert (pin["latitude"], pin["longitude"], pin["state"]) == (20.2965, 85.8246, "not_proven")
    at(clock, 19, 30)
    assert send_video(public, site, tmp_path)["outcome"] == "pass"
    assert only(engineer)["status"] == "proven"
    assert only(public, "/api/map")["state"] == "not_proven"  # nobody has checked the pin

    # The crew moves it while the engineer is looking: the engineer's pin is the one that counts.
    assert public.post(f"{crew}/place", json={**SPOT, "latitude": 20.4}).status_code == 200
    checked = {"latitude": 20.2965, "longitude": 85.8246}
    assert engineer.post(f"/api/sites/{site['id']}/place", json=checked).json()["place"] == "confirmed"
    pin = only(public, "/api/map")
    assert (pin["latitude"], pin["state"]) == (20.2965, "proven")
    assert public.post(f"{crew}/place", json=SPOT).status_code == 409
    log = [(a["what"], a["officer"]) for a in only(engineer)["log"]]
    assert log == [("placed", "A. Das"), ("located", "the crew"), ("located", "the crew"), ("added", "A. Das")]


def test_an_engineer_can_place_a_site_without_the_crew_but_nobody_else_can(engineer, public):
    site = engineer.post("/api/sites", json=UNPLACED).json()
    spot = {"latitude": 20.3, "longitude": 85.8}
    assert public.post(f"/api/sites/{site['id']}/place", json=spot).status_code == 401
    assert engineer.post(f"/api/sites/{site['id']}/place", json={**spot, "latitude": 95}).status_code == 422
    assert public.get("/api/map").json() == []
    assert engineer.post(f"/api/sites/{site['id']}/place", json=spot).json()["place"] == "confirmed"
    assert only(public, "/api/map")["latitude"] == 20.3


def test_a_closed_site_takes_no_place(engineer, public):
    site = engineer.post("/api/sites", json=UNPLACED).json()
    engineer.post(f"/api/sites/{site['id']}/close", files={"photo": PHOTO})
    assert public.post(f"/api/night-checks/for/{site['record_key']}/place", json=SPOT).status_code == 410
    assert engineer.post(f"/api/sites/{site['id']}/place", json={"latitude": 20.3, "longitude": 85.8}).status_code == 404


def test_older_databases_keep_every_site_and_then_accept_one_without_a_place(tmp_path, clock):
    folder = tmp_path / "data"
    folder.mkdir()
    with closing(sqlite3.connect(folder / "pratyaksh.db")) as db, db:
        db.execute(
            "CREATE TABLE sites (id TEXT PRIMARY KEY, record_key TEXT NOT NULL UNIQUE, name TEXT NOT NULL, contractor TEXT NOT NULL,"
            " latitude REAL NOT NULL, longitude REAL NOT NULL, width_m REAL NOT NULL, max_gap_m REAL NOT NULL, deadline TEXT NOT NULL,"
            " depth_m REAL NOT NULL, in_lane INTEGER NOT NULL, lit INTEGER NOT NULL, example INTEGER NOT NULL, first_night TEXT NOT NULL,"
            " closed INTEGER NOT NULL DEFAULT 0)"
        )
        db.execute("INSERT INTO sites VALUES ('a', 'key', 'Old trench', 'Works', 20.3, 85.8, 8, 1.5, '20:00', 1, 1, 0, 0, '2026-12-25', 0)")
    for opened in range(2):  # opening it again changes nothing
        app = create_app(tmp_path / "dist", folder, clock)
        engineer = accounts.engineer(app, username=f"engineer{opened}")
        old = only(engineer)
        assert (old["name"], old["latitude"], old["record_key"], old["place"]) == ("Old trench", 20.3, "key", "confirmed")
    assert engineer.post("/api/sites", json=UNPLACED).status_code == 201


def test_only_engineers_can_see_or_change_records(engineer, public):
    site = engineer.post("/api/sites", json=NEW).json()
    report = public.post("/api/reports", data={"kind": "pothole", "place": "Gate 2"}, files={"photo": PHOTO}).json()["id"]
    who = {"reason": "because"}
    for address in ("/api/sites", "/api/reports"):
        assert public.get(address).status_code == 401
    assert public.post("/api/sites", json=NEW).status_code == 401
    for address in (f"/api/sites/{site['id']}/excuse", f"/api/sites/{site['id']}/handling", f"/api/reports/{report}/confirm", f"/api/reports/{report}/dismiss"):
        assert public.post(address, json=who).status_code == 401
    for address in (f"/api/sites/{site['id']}/close", f"/api/reports/{report}/fixed"):
        assert public.post(address, files={"photo": PHOTO}).status_code == 401
    crew = public.get(f"/api/night-checks/for/{site['record_key']}").json()
    assert set(crew) == {"name", "width_m", "max_gap_m", "due", "status", "says", "example", "place"}
    assert public.get("/api/night-checks/for/guess").status_code == 404


@pytest.mark.parametrize("wrong", [{"deadline": "07:00"}, {"deadline": "24:00"}, {"max_gap_m": 9}, {"contractor": " "}, {"latitude": 91}, {"latitude": None}, {"name": ""}])
def test_a_site_with_wrong_details_is_refused(engineer, wrong):
    assert engineer.post("/api/sites", json={**NEW, **wrong}).status_code == 422


def test_the_demo_shows_every_status_and_labels_everything_as_an_example(tmp_path):
    now = datetime(2026, 12, 25, 21, 30, tzinfo=INDIA)
    fill(tmp_path / "data", now)
    app = create_app(tmp_path / "dist", tmp_path / "data", lambda: now + timedelta(minutes=1))
    client = TestClient(app)
    assert client.post("/api/session", json={"role": "engineer", "username": "engineer", "password": PASSWORD}).status_code == 200
    sites = client.get("/api/sites").json()
    assert len(sites) == len(SITES)
    assert sorted(s["status"] for s in sites) == ["excused", "failed", "proven", "silent", "waiting"]
    assert sites[0]["status"] == "silent"
    assert all(x["example"] for x in sites + client.get("/api/reports").json() + client.get("/api/map").json())


def test_the_first_engineer_to_take_a_site_keeps_it_and_the_next_is_told_who_has_it(app, engineer, clock):
    second = accounts.engineer(app, "B. Rao", "second")
    site = engineer.post("/api/sites", json=NEW).json()
    at(clock, 20, 1)
    assert engineer.post(f"/api/sites/{site['id']}/handling").status_code == 200
    refused = second.post(f"/api/sites/{site['id']}/handling")
    assert (refused.status_code, refused.json()["detail"]) == (409, "A. Das is already handling this site.")
    assert engineer.post(f"/api/sites/{site['id']}/handling").status_code == 200  # pressing twice is harmless
    seen = only(second)
    assert seen["handled_by"] == "A. Das"
    assert [entry["officer"] for entry in seen["log"] if entry["what"] == "handling"] == ["A. Das"]
    at(clock, 20, 1, day=26)  # a new night needs someone again
    assert only(second)["handled_by"] is None
    assert second.post(f"/api/sites/{site['id']}/handling").status_code == 200


def test_when_many_engineers_press_at_once_only_one_gets_the_site(app, engineer, clock):
    site = engineer.post("/api/sites", json=NEW).json()
    at(clock, 20, 1)
    store = app.state.store
    names = [f"Engineer {n}" for n in range(16)]
    with ThreadPoolExecutor(len(names)) as pool:
        answers = set(pool.map(lambda name: store.take_on(site["id"], name, clock().date()), names))
    assert answers == {only(engineer)["handled_by"]}
    assert sum(a["what"] == "handling" for a in store.actions_on(site["id"])) == 1
