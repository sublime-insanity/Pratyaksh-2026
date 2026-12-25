"""Tests for the hazard model's place in the app: what it may say, and what it may never do."""

import json
import sqlite3
from contextlib import closing

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from hypothesis import given
from hypothesis import strategies as st
from hypothesis.extra.numpy import arrays

from server import reports
from server.app import create_app
from server.hazards import Sight, look_for_hazard
from server.hazards.look import judge
from server.store import Store

grids = arrays(np.float32, (2, 32, 32), elements=st.floats(0, 1, width=32))
limit = st.floats(0.05, 1)


def _rows(folder):
    with closing(sqlite3.connect(folder / "pratyaksh.db")) as db:
        db.row_factory = sqlite3.Row
        return [dict(r) for r in db.execute("SELECT * FROM reports")]


def _send(app, kind="pothole"):
    photo = cv2.imencode(".jpg", np.full((90, 120, 3), 120, np.uint8))[1].tobytes()
    return TestClient(app).post("/api/reports", data={"kind": kind, "place": "Gate 2"}, files={"photo": photo})


@given(cells=grids, pothole=limit, manhole=limit)
def test_it_names_only_what_is_above_its_own_limit_and_always_shows_where(cells, pothole, manhole):
    sight = judge(cells, {"pothole": pothole, "open_manhole": manhole})
    peaks = {"pothole": float(cells[0].max()), "open_manhole": float(cells[1].max())}
    allowed = {k for k, least in (("pothole", pothole), ("open_manhole", manhole)) if peaks[k] >= least}
    if not allowed:
        assert sight.hazard is None and sight.area is None
        return
    assert sight.hazard in allowed and sight.score == peaks[sight.hazard]
    left, top, right, bottom = sight.area
    assert 0 <= left < right <= 1 and 0 <= top < bottom <= 1
    grid = cells[["pothole", "open_manhole"].index(sight.hazard)]
    row, column = np.unravel_index(grid.argmax(), grid.shape)
    assert left <= (column + 0.5) / 32 <= right and top <= (row + 0.5) / 32 <= bottom


@pytest.mark.parametrize("broken", [np.nan, np.inf])
def test_a_broken_answer_means_not_sure(broken):
    cells = np.full((2, 32, 32), 0.99, np.float32)
    cells[1, 3, 3] = broken
    assert judge(cells, {"pothole": 0.5, "open_manhole": 0.5}) == Sight(None, 0.0)


@pytest.mark.parametrize("shape", [(40, 40), (1600, 90), (90, 1600), (1, 1)])
@pytest.mark.parametrize("shade", [0, 120, 255])
def test_plain_pictures_of_any_shape_are_not_sure(shape, shade):
    assert look_for_hazard(np.full((*shape, 3), shade, np.uint8)).hazard is None


def test_what_the_person_said_is_never_replaced(tmp_path, monkeypatch):
    monkeypatch.setattr(reports, "look_for_hazard", lambda image: Sight("pothole", 0.9, (0.1, 0.2, 0.3, 0.4)))
    assert _send(create_app(tmp_path / "dist", tmp_path), kind="open_manhole").json()["seen"] == "pothole"
    (row,) = _rows(tmp_path)
    assert (row["kind"], row["seen"], row["status"]) == ("open_manhole", "pothole", "reported")
    assert json.loads(row["seen_area"]) == [0.1, 0.2, 0.3, 0.4]


def test_a_report_survives_when_the_photo_check_breaks(tmp_path, monkeypatch):
    def broken(image):
        raise RuntimeError("no model")

    monkeypatch.setattr(reports, "look_for_hazard", broken)
    response = _send(create_app(tmp_path / "dist", tmp_path))
    assert (response.status_code, response.json()["seen"]) == (201, "not_sure")
    assert len(_rows(tmp_path)) == 1


def test_a_database_from_before_the_photo_check_still_works(tmp_path):
    with closing(sqlite3.connect(tmp_path / "pratyaksh.db")) as db, db:
        db.execute(
            "CREATE TABLE reports (id TEXT PRIMARY KEY, kind TEXT NOT NULL, latitude REAL, longitude REAL, accuracy_m REAL,"
            " place TEXT NOT NULL, note TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'reported', received_at TEXT NOT NULL)"
        )
        db.execute("INSERT INTO reports VALUES ('old', 'pothole', 1, 2, 3, '', '', 'reported', 'then')")
    Store(tmp_path)
    Store(tmp_path)  # starting twice must be harmless
    (row,) = _rows(tmp_path)
    assert (row["id"], row["seen"]) == ("old", None)
