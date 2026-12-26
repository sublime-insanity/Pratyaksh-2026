"""Night checks from a phone: ask for a pattern, send the video, get the answer."""

import sqlite3
from datetime import datetime, timedelta
from threading import BoundedSemaphore
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, model_validator

from .clock import night_of
from .nightcheck import Outcome, Plan, check_video, new_pattern
from .nightcheck.pattern import SLOT_SECONDS
from .people import Contractor
from .places import Latitude, Longitude
from .sites import describe
from .store import Store

router = APIRouter(prefix="/api/night-checks")

PATTERN_LASTS = timedelta(minutes=3)  # long enough to record and send, too short to stage a scene
ROUGHEST_M = 50  # a phone that knows its place less well than this would warn riders in the wrong spot
AT_ONCE = BoundedSemaphore(2)  # reading a video takes a lot of memory


class PracticePlan(BaseModel):
    """For real sites an engineer sets these two numbers. Here the person trying it does."""

    width_m: Annotated[float, Field(gt=0.2, le=60)]
    max_gap_m: Annotated[float, Field(gt=0.05, le=30)]

    @model_validator(mode="after")
    def gap_is_smaller(self) -> "PracticePlan":
        if self.max_gap_m >= self.width_m:
            raise ValueError("the widest allowed gap must be less than the site width")
        return self


@router.get("/guide")
def guide_box() -> dict[str, float]:
    """Where the site must sit in the picture. The phone draws this over the camera."""
    return {side: Plan.__dataclass_fields__[side].default for side in ("left", "right", "top", "bottom")}


@router.post("/practice", status_code=201)
def ask_for_practice_check(plan: PracticePlan, contractor: Contractor, request: Request) -> dict:
    pattern = new_pattern()
    return _asked(_store(request).ask_for_check(pattern, plan.width_m, plan.max_gap_m), pattern)


@router.get("/for/{record_key}")
def site_for_crew(record_key: str, request: Request) -> dict:
    """What the crew sees when they open their site's link."""
    store = _store(request)
    site = _open_site(store, record_key)
    tonight = describe(store, site)
    return {key: tonight[key] for key in ("name", "width_m", "max_gap_m", "due", "status", "says", "example", "place")}


class CrewSpot(BaseModel):
    latitude: Latitude
    longitude: Longitude
    accuracy_m: Annotated[float, Field(ge=0, allow_inf_nan=False)]


@router.post("/for/{record_key}/place")
def send_place(record_key: str, spot: CrewSpot, request: Request) -> dict:
    """Riders are warned there at once. An engineer still has to confirm the pin."""
    store = _store(request)
    site = _open_site(store, record_key)
    if spot.accuracy_m > ROUGHEST_M:
        raise HTTPException(422, f"Your phone only knows this place to within about {spot.accuracy_m:.0f} m. Stand in the open beside the road work and try again.")
    if not store.place_site(site["id"], spot.latitude, spot.longitude, spot.accuracy_m, None, night_of(store.clock())):
        raise HTTPException(409, "The engineer has already confirmed where this road work is.")
    return site_for_crew(record_key, request)


@router.post("/for/{record_key}", status_code=201)
def ask_for_site_check(record_key: str, request: Request) -> dict:
    """The width and gap come from the engineer's record, never from the phone."""
    store = _store(request)
    site = _open_site(store, record_key)
    if site["place"] == "missing":
        raise HTTPException(409, "Send this road work’s location first, so riders can be warned.")
    pattern = new_pattern()
    return _asked(store.ask_for_check(pattern, site["width_m"], site["max_gap_m"], site["id"]), pattern)


def _asked(check_id: str, pattern: tuple[int, ...]) -> dict:
    return {"id": check_id, "pattern": pattern, "slot_ms": round(SLOT_SECONDS * 1000)}


def _open_site(store: Store, record_key: str) -> sqlite3.Row:
    site = store.site_for_crew(record_key)
    if site is None:
        raise HTTPException(404, "This link doesn’t match any road work. Ask the engineer for a new one.")
    if site["closed"]:
        raise HTTPException(410, "This road work is closed, so it needs no more night checks.")
    return site


@router.post("/{check_id}/video")
def send_video(check_id: str, video: Annotated[UploadFile, File()], request: Request) -> dict:
    store = _store(request)
    check = store.find_check(check_id)
    if check is None:
        raise HTTPException(404, "This check doesn’t exist. Start again.")
    if store.clock() - datetime.fromisoformat(check["asked_at"]) > PATTERN_LASTS:
        raise HTTPException(410, "This torch pattern has run out. Start again.")
    if not store.claim_check(check_id):
        raise HTTPException(409, "A video was already sent for this check. Start again.")

    folder = store.folder / "night-checks"
    # The database made this id, so it is safe in a file name.
    path, picture = folder / f"{check['id']}.video", folder / f"{check['id']}.png"
    with path.open("wb") as out:
        while piece := video.file.read(1 << 20):
            out.write(piece)
    pattern = tuple(int(c) for c in check["pattern"])
    plan = Plan(check["width_m"], check["max_gap_m"])
    with AT_ONCE:
        result = check_video(path, pattern, plan, picture)
    store.finish_check(check_id, result.outcome, result.reason)
    return {
        "outcome": result.outcome,
        "reason": result.reason,
        "message": result.message,
        "practice": bool(check["practice"]),
        "gap_m": round(result.gap.metres, 1) if result.gap and result.outcome is not Outcome.PASS else None,
        "picture": f"/api/night-checks/{check_id}/picture" if picture.is_file() else None,
    }


@router.get("/{check_id}/picture")
def picture(check_id: str, request: Request) -> FileResponse:
    store = _store(request)
    check = store.find_check(check_id)
    path = store.folder / "night-checks" / f"{check['id']}.png" if check else None
    if path is None or not path.is_file():
        raise HTTPException(404, "No picture for this check")
    return FileResponse(path)


def _store(request: Request) -> Store:
    return request.app.state.store
