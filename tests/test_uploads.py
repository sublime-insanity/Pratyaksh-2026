"""Tests for sending torch videos and hazard photos."""

import sqlite3

import accounts
import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from eval.simulate import Scene, full_row, render, save
from server import checks
from server.app import MOST_BYTES, create_app
from server.nightcheck import Plan

PLAN = {"width_m": 8, "max_gap_m": 1.5}


@pytest.fixture
def app(tmp_path):
    return create_app(tmp_path / "dist", tmp_path / "data")


@pytest.fixture
def client(app):
    return accounts.contractor(app, accounts.engineer(app))  # practice checks are for contractors


def _rows(tmp_path, table):
    with sqlite3.connect(tmp_path / "data" / "pratyaksh.db") as db:
        db.row_factory = sqlite3.Row
        return [dict(r) for r in db.execute(f"SELECT * FROM {table}")]


def _photo(size=(60, 80), extension=".jpg") -> bytes:
    return cv2.imencode(extension, np.full((*size, 3), 120, np.uint8))[1].tobytes()


# --- Night checks ---


def test_a_recorded_pattern_gets_an_answer_and_a_picture(client, tmp_path):
    check = client.post("/api/night-checks/practice", json=PLAN).json()
    save(render(Scene(full_row()), tuple(check["pattern"]))[0], 30, tmp_path / "v.mp4")
    video = (tmp_path / "v.mp4").read_bytes()
    answer = client.post(f"/api/night-checks/{check['id']}/video", files={"video": video}).json()
    assert (answer["outcome"], answer["practice"]) == ("pass", True)
    assert client.get(answer["picture"]).headers["content-type"] == "image/png"
    assert _rows(tmp_path, "night_checks")[0]["outcome"] == "pass"

    # The same video can't be used for the next check, which has a new pattern.
    again = client.post("/api/night-checks/practice", json=PLAN).json()
    assert again["pattern"] != check["pattern"]
    answer = client.post(f"/api/night-checks/{again['id']}/video", files={"video": video}).json()
    assert answer["reason"] == "wrong_pattern"


def test_the_phone_draws_the_same_guides_the_checker_uses(client):
    plan = Plan(8, 1.5)
    assert client.get("/api/night-checks/guide").json() == {
        "left": plan.left, "right": plan.right, "top": plan.top, "bottom": plan.bottom
    }


def test_each_check_takes_only_one_video(client):
    check = client.post("/api/night-checks/practice", json=PLAN).json()
    address = f"/api/night-checks/{check['id']}/video"
    assert client.post(address, files={"video": b"junk"}).json()["reason"] == "unreadable"
    assert client.post(address, files={"video": b"junk"}).status_code == 409


def test_a_pattern_runs_out(client, monkeypatch):
    check = client.post("/api/night-checks/practice", json=PLAN).json()
    monkeypatch.setattr(checks, "PATTERN_LASTS", -checks.PATTERN_LASTS)
    assert client.post(f"/api/night-checks/{check['id']}/video", files={"video": b"x"}).status_code == 410


@pytest.mark.parametrize("plan", [{}, {"width_m": 2, "max_gap_m": 2}, {"width_m": -1, "max_gap_m": -2}, {"width_m": 1e9, "max_gap_m": 1}])
def test_plans_that_make_no_sense_are_refused(client, plan):
    assert client.post("/api/night-checks/practice", json=plan).status_code == 422


@pytest.mark.parametrize("check_id", ["nothing", "..%2f..%2fpratyaksh", "%2e%2e"])
def test_unknown_checks_are_errors(client, check_id):
    assert client.post(f"/api/night-checks/{check_id}/video", files={"video": b"x"}).status_code == 404
    assert client.get(f"/api/night-checks/{check_id}/picture").status_code == 404


# --- Hazard reports ---


def test_a_report_is_saved_as_reported_not_confirmed(client, tmp_path):
    form = {"kind": "pothole", "latitude": 20.2961, "longitude": 85.8245, "accuracy_m": 12, "note": " near the bus stop "}
    response = client.post("/api/reports", data=form, files={"photo": _photo()})
    assert response.status_code == 201
    (row,) = _rows(tmp_path, "reports")
    assert row["status"] == response.json()["status"] == "reported"
    assert (row["latitude"], row["longitude"], row["note"]) == (20.2961, 85.8245, "near the bus stop")
    assert (tmp_path / "data" / "reports" / f"{row['id']}.jpg").is_file()


def test_a_place_in_words_is_enough_without_a_location(client):
    form = {"kind": "open_manhole", "place": "Outside Gate 2"}
    assert client.post("/api/reports", data=form, files={"photo": _photo()}).status_code == 201


@pytest.mark.parametrize(
    "form",
    [
        {"kind": "pothole"},  # no place at all
        {"kind": "pothole", "place": "   "},
        {"kind": "pothole", "latitude": 20},  # half a location
        {"kind": "alien", "place": "x"},
        {"kind": "pothole", "latitude": 95, "longitude": 0},
        {"kind": "pothole", "latitude": "nan", "longitude": 0},
        {"kind": "pothole", "place": "x" * 201},
    ],
)
def test_incomplete_or_wrong_reports_are_refused_and_not_saved(client, tmp_path, form):
    assert client.post("/api/reports", data=form, files={"photo": _photo()}).status_code == 422
    assert _rows(tmp_path, "reports") == []


@pytest.mark.parametrize("data", [b"", b"not a photo", b"<svg onload=alert(1)>"])
def test_files_that_are_not_photos_are_refused(client, tmp_path, data):
    assert client.post("/api/reports", data={"kind": "pothole", "place": "x"}, files={"photo": data}).status_code == 422
    assert list((tmp_path / "data" / "reports").iterdir()) == []


def test_photos_are_saved_afresh_without_hidden_details(client, tmp_path):
    photo = _photo((2000, 3000))
    hidden = b"\xff\xe1" + (2 + len(b"Exif\0\0SECRET-OWNER")).to_bytes(2, "big") + b"Exif\0\0SECRET-OWNER"
    client.post("/api/reports", data={"kind": "pothole", "place": "x"}, files={"photo": photo[:2] + hidden + photo[2:]})
    (saved,) = (tmp_path / "data" / "reports").iterdir()
    assert b"SECRET-OWNER" not in saved.read_bytes()
    assert max(cv2.imread(str(saved)).shape) == 1600


def test_huge_uploads_are_refused_before_they_are_read(client):
    response = client.post("/api/reports", content=b"x", headers={"content-length": str(MOST_BYTES + 1)})
    assert response.status_code == 413
