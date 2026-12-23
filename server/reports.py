"""Hazard reports from anyone: a photo, what it shows, and where it is."""

import uuid
from enum import StrEnum
from typing import Annotated

import cv2
import numpy as np
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from .store import Store

router = APIRouter(prefix="/api/reports")

LONGEST_SIDE = 1600


class Kind(StrEnum):
    POTHOLE = "pothole"
    OPEN_MANHOLE = "open_manhole"
    UNSAFE_ROAD_WORK = "unsafe_road_work"
    NOT_SURE = "not_sure"


def clean_photo(data: bytes) -> bytes:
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
    return cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes()


@router.post("", status_code=201)
def add_report(
    request: Request,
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
    picture = clean_photo(photo.file.read())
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
    )
    return {"id": report_id, "status": "reported"}
