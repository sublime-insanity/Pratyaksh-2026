"""Three kinds of account, and nobody reaches what belongs to another."""

import sqlite3
from contextlib import closing
from datetime import datetime, timedelta

import cv2
import numpy as np
import pytest
from accounts import PASSWORD, contractor, engineer, rider
from fastapi.testclient import TestClient

from eval.demo import SetClock
from server.app import create_app
from server.clock import INDIA
from server.people import hash_password, password_is_right

SITE = {
    "name": "Pipe trench", "contractor": "Test Works", "latitude": 20.3, "longitude": 85.8, "width_m": 8, "max_gap_m": 1.5,
    "deadline": "20:00", "depth_m": 1.2, "in_lane": True, "lit": False,
}
PHOTO = cv2.imencode(".jpg", np.full((60, 80, 3), 120, np.uint8))[1].tobytes()


@pytest.fixture
def clock():
    return SetClock(datetime(2026, 12, 25, 17, 0, tzinfo=INDIA))


@pytest.fixture
def app(tmp_path, clock):
    return create_app(tmp_path / "dist", tmp_path / "data", clock)


def sign_in(app, role, username, password=PASSWORD):
    client = TestClient(app)
    return client, client.post("/api/session", json={"role": role, "username": username, "password": password})


def test_each_account_signs_in_only_as_what_it_is(app):
    boss = engineer(app)
    rider(app)
    contractor(app, boss)
    for role, name in {"rider": "R. Sahu", "contractor": "Test Works", "engineer": "A. Das"}.items():
        client, answer = sign_in(app, role, role.upper() + " ")  # capitals and spaces don't matter
        assert answer.json() == {"role": role, "name": name} == client.get("/api/session").json()
        for other in {"rider", "contractor", "engineer"} - {role}:
            client, answer = sign_in(app, other, role)
            assert answer.status_code == 403 and role in answer.json()["detail"]
            assert client.get("/api/session").json() is None


def test_every_private_address_is_closed_to_everyone_else(app):
    """Goes through all addresses the server has, so a new one can't be left open by accident."""
    boss = engineer(app)
    site = boss.post("/api/sites", json=SITE).json()
    people = {"nobody": TestClient(app), "rider": rider(app), "contractor": contractor(app, boss), "engineer": boss}
    anyone = {
        ("GET", "/api/health"), ("GET", "/api/map"), ("GET", "/api/session"), ("POST", "/api/session"), ("POST", "/api/session/end"),
        ("POST", "/api/riders"), ("POST", "/api/engineers"), ("GET", "/api/join/{key}"), ("POST", "/api/join/{key}"),
        ("POST", "/api/reports"), ("GET", "/api/reports/{report_id}/photo"), ("GET", "/api/night-checks/guide"),
        ("GET", "/api/night-checks/for/{record_key}"), ("POST", "/api/night-checks/for/{record_key}"),
        ("POST", "/api/night-checks/for/{record_key}/place"), ("POST", "/api/night-checks/{check_id}/video"),
        ("GET", "/api/night-checks/{check_id}/picture"),
    }
    only = {("GET", "/api/my-sites"): {"contractor"}, ("POST", "/api/night-checks/practice"): {"contractor"}, ("GET", "/api/reports/mine"): {"rider", "contractor", "engineer"}}
    checked = 0
    for path, ways in app.openapi()["paths"].items():
        for way in ways:
            address = (way.upper(), path)
            if not path.startswith("/api") or address in anyone:
                continue
            allowed = only.get(address, {"engineer"})
            for who, client in people.items():
                status = client.request(way.upper(), path.replace("{site_id}", site["id"]).replace("{", "").replace("}", "")).status_code
                refused = status == (401 if who == "nobody" else 403)
                assert refused == (who not in allowed), (address, who, status)
                checked += 1
    assert checked >= 50


def test_a_contractor_sees_only_their_own_sites_and_no_engineer_notes(app):
    boss = engineer(app)
    boss.post("/api/sites", json=SITE)
    boss.post("/api/sites", json={**SITE, "name": "Other trench", "contractor": "Other Works"})
    boss.post("/api/sites", json={**SITE, "name": "Second trench", "contractor": "  test   WORKS "})
    mine = contractor(app, boss).get("/api/my-sites").json()
    assert sorted(s["name"] for s in mine) == ["Pipe trench", "Second trench"]
    assert not {"log", "points", "level", "contractor", "depth_m"} & set(mine[0])
    assert [s["name"] for s in contractor(app, boss, "Other Works", "other").get("/api/my-sites").json()] == ["Other trench"]
    assert [(c["name"], c["open_sites"]) for c in boss.get("/api/contractors").json()] == [("Other Works", 1), ("Test Works", 2)]


def test_a_joining_link_works_once_and_a_new_one_ends_the_old_sign_in(app):
    boss = engineer(app)
    boss.post("/api/contractors", json={"name": "Test Works"})
    listed = boss.get("/api/contractors").json()[0]
    link, login = f"/api/join/{listed['join_key']}", {"username": "works", "password": PASSWORD}
    assert TestClient(app).get(link).json() == {"name": "Test Works"}
    rider(app, username="taken")
    assert TestClient(app).post(link, json={**login, "username": "Taken"}).status_code == 409
    client = TestClient(app)
    assert client.post(link, json=login).json() == {"role": "contractor", "name": "Test Works"}
    assert client.get("/api/my-sites").status_code == 200
    assert TestClient(app).post(link, json={**login, "username": "thief"}).status_code == 404
    assert boss.get("/api/contractors").json()[0]["join_key"] is None

    boss.post(f"/api/contractors/{listed['id']}/new-link")
    assert client.get("/api/my-sites").status_code == 401
    assert sign_in(app, "contractor", "works")[1].status_code == 401
    assert boss.get("/api/contractors").json()[0]["join_key"] not in (None, listed["join_key"])


def test_engineers_need_the_code(app):
    details = {"name": "Pretender", "username": "pretender", "password": PASSWORD, "code": "guess"}
    assert TestClient(app).post("/api/engineers", json=details).status_code == 403
    assert sign_in(app, "engineer", "pretender")[1].status_code == 401


def test_guessing_passwords_or_the_code_is_stopped(app, clock):
    rider(app)
    for _ in range(8):
        assert sign_in(app, "rider", "rider", "wrong")[1].status_code == 401
    assert sign_in(app, "rider", "rider")[1].status_code == 429  # even the right one now has to wait
    rider(app, username="someone-else")
    assert sign_in(app, "rider", "someone-else")[1].status_code == 200
    details = {"name": "Pretender", "username": "pretender", "password": PASSWORD, "code": "guess"}
    codes = [TestClient(app).post("/api/engineers", json=details).status_code for _ in range(9)]
    assert codes == [403] * 8 + [429]
    clock.moment += timedelta(minutes=16)
    assert sign_in(app, "rider", "rider")[1].status_code == 200


def test_signing_out_and_waiting_a_week_both_end_the_session(app, clock):
    client = rider(app)
    kept = client.cookies.get("pratyaksh_session")
    client.post("/api/session/end")
    thief = TestClient(app, cookies={"pratyaksh_session": kept})
    assert thief.get("/api/session").json() is None
    client, _ = sign_in(app, "rider", "rider")
    clock.moment += timedelta(days=6)
    assert client.get("/api/session").json()
    kept = client.cookies.get("pratyaksh_session")
    clock.moment += timedelta(days=2)
    assert TestClient(app, cookies={"pratyaksh_session": kept}).get("/api/session").json() is None


def test_the_cookie_is_out_of_reach_of_scripts_and_other_sites(app):
    details = {"name": "R. Sahu", "username": "rider", "password": PASSWORD}
    plain = TestClient(app).post("/api/riders", json=details).headers["set-cookie"].lower()
    assert "httponly" in plain and "samesite=lax" in plain and "secure" not in plain
    safe = TestClient(app, base_url="https://testserver").post("/api/riders", json={**details, "username": "rider2"}).headers["set-cookie"]
    assert "secure" in safe.lower()


def test_neither_passwords_nor_session_tokens_are_kept_readable(app, tmp_path):
    client = rider(app)
    token = client.cookies.get("pratyaksh_session")
    with closing(sqlite3.connect(tmp_path / "data" / "pratyaksh.db")) as db:
        everything = "\n".join(db.iterdump())
    assert PASSWORD not in everything and token not in everything
    assert hash_password("same") != hash_password("same")
    assert password_is_right("same", hash_password("same")) and not password_is_right("other", hash_password("same"))
    assert not password_is_right("", None)


@pytest.mark.parametrize("wrong", [{"name": " "}, {"username": "a b"}, {"username": "ab"}, {"password": "short"}, {"username": "x" * 61}])
def test_an_account_with_wrong_details_is_refused(app, wrong):
    details = {"name": "R. Sahu", "username": "rider", "password": PASSWORD}
    assert TestClient(app).post("/api/riders", json={**details, **wrong}).status_code == 422


def test_people_can_follow_only_their_own_reports(app):
    boss, one, two = engineer(app), rider(app), rider(app, "S. Rao", "second")
    report = one.post("/api/reports", data={"kind": "pothole", "place": "Gate 2"}, files={"photo": PHOTO}).json()["id"]
    TestClient(app).post("/api/reports", data={"kind": "pothole", "place": "Gate 3"}, files={"photo": PHOTO})
    assert [(r["place"], r["status"]) for r in one.get("/api/reports/mine").json()] == [("Gate 2", "reported")]
    assert two.get("/api/reports/mine").json() == []
    boss.post(f"/api/reports/{report}/confirm")
    assert one.get("/api/reports/mine").json()[0]["status"] == "confirmed"
    assert len(boss.get("/api/reports").json()) == 2
