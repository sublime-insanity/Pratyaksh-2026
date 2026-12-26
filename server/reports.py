"""Hazard reports from anyone: a photo, what it shows, and where it is."""

import logging
import uuid
from enum import StrEnum
from typing import Annotated

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, StringConstraints

from .clock import night_of
from .danger import level, report_points
from .hazards import look_for_hazard
from .people import Anyone, Engineer, engineers_only
from .store import Store

router = APIRouter(prefix="/api/reports")

LONGEST_SIDE = 1600


class Kind(StrEnum):
    POTHOLE = "pothole"
    OPEN_MANHOLE = "open_manhole"
    UNSAFE_ROAD_WORK = "unsafe_road_work"
    NOT_SURE = "not_sure"


def clean_photo(data: bytes) -> tuple[bytes, np.ndarray]:
    """Saves the picture afresh. That proves it is a photo and drops hidden details such as the phone's owner."""
    try:
        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None
    except cv2.error:
        image = None
    if image is None:
        raise HTTPException(422, "This photo couldn’t be opened. Take it again.")
    scale = LONGEST_SIDE / max(image.shape[:2])
    if scale < 1:
        image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes(), image


@router.post("", status_code=201)
def add_report(
    request: Request,
    person: Anyone,
    photo: Annotated[UploadFile, File()],
    kind: Annotated[Kind, Form()],
    latitude: Annotated[float | None, Form(ge=-90, le=90, allow_inf_nan=False)] = None,
    longitude: Annotated[float | None, Form(ge=-180, le=180, allow_inf_nan=False)] = None,
    accuracy_m: Annotated[float | None, Form(ge=0, allow_inf_nan=False)] = None,
    place: Annotated[str, Form(max_length=200)] = "",
    note: Annotated[str, Form(max_length=500)] = "",
) -> dict:
    located = latitude is not None and longitude is not None
    if not located and not place.strip():
        raise HTTPException(422, "Say where the hazard is, so someone can find it.")
    store: Store = request.app.state.store
    picture, image = clean_photo(photo.file.read())
    report_id = uuid.uuid4().hex
    (store.folder / "reports" / f"{report_id}.jpg").write_bytes(picture)
    store.add_report(
        report_id,
        kind,
        latitude if located else None,
        longitude if located else None,
        accuracy_m if located else None,
        place.strip(),
        note.strip(),
        person_id=person.id if person else None,
    )
    return {"id": report_id, "status": "reported", "seen": check_photo(store, report_id, image)}


def check_photo(store: Store, report_id: str, image: np.ndarray) -> str:
    """Runs after the report is saved, so a problem here can never lose a report."""
    try:
        sight = look_for_hazard(image)
        seen = sight.hazard or "not_sure"
        store.add_sight(report_id, seen, sight.score, sight.area)
        return seen
    except Exception:
        logging.getLogger(__name__).exception("the photo check failed for report %s", report_id)
        return "not_sure"


@router.get("/mine")
def my_reports(person: Anyone, request: Request) -> list[dict]:
    """What became of the reports someone sent while signed in."""
    if person is None:
        raise HTTPException(401, "Sign in to see your reports.")
    return [{key: r[key] for key in ("id", "kind", "place", "status", "received_at")} for r in request.app.state.store.reports_by(person.id)]


# --- For engineers ---


class Dismissal(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]


@router.get("", dependencies=[Depends(engineers_only)])
def list_reports(request: Request) -> list[dict]:
    store: Store = request.app.state.store
    found = []
    for r in store.open_reports():
        points = report_points(r["kind"], r["status"] == "confirmed")
        found.append({
            **{key: r[key] for key in ("id", "kind", "latitude", "longitude", "accuracy_m", "place", "note", "status", "received_at", "seen")},
            "example": bool(r["example"]),
            "photo": f"/api/reports/{r['id']}/photo",
            "level": level(points),
            "points": points,
        })
    return sorted(found, key=lambda r: -sum(p for p, _ in r["points"]))


@router.get("/{report_id}/photo")
def report_photo(report_id: str, request: Request) -> FileResponse:
    """The long random id is only given to engineers, so it also protects the photo."""
    path = request.app.state.store.folder / "reports" / f"{report_id}.jpg"
    if not report_id.isalnum() or not path.is_file():
        raise HTTPException(404, "No photo for this report")
    return FileResponse(path)


@router.post("/{report_id}/confirm")
def confirm(report_id: str, engineer: Engineer, request: Request) -> dict:
    return _move(request, report_id, ["reported"], "confirmed", engineer.name)


@router.post("/{report_id}/dismiss")
def dismiss(report_id: str, dismissal: Dismissal, engineer: Engineer, request: Request) -> dict:
    """Only for reports nobody confirmed. A confirmed hazard ends with proof of the fix."""
    return _move(request, report_id, ["reported"], "dismissed", engineer.name, dismissal.reason)


@router.post("/{report_id}/fixed")
def fixed(report_id: str, engineer: Engineer, photo: Annotated[UploadFile, File()], request: Request) -> dict:
    picture, _ = clean_photo(photo.file.read())
    answer = _move(request, report_id, ["confirmed"], "fixed", engineer.name)
    (request.app.state.store.folder / "fixes" / f"{report_id}.jpg").write_bytes(picture)
    return answer


def _move(request: Request, report_id: str, before: list[str], after: str, officer: str, note: str = "") -> dict:
    store: Store = request.app.state.store
    if not store.move_report(report_id, before, after, officer, night_of(store.clock()), note):
        raise HTTPException(409, "This report has already changed. Load the page again.")
    return {"status": after}
