"""Open road works, for engineers: add a site, see tonight's proof, excuse a night, close a finished site."""

import sqlite3
from datetime import date, datetime, timedelta
from itertools import takewhile
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field, StringConstraints, model_validator

from .clock import INDIA, deadline_of, night_of
from .danger import level, site_points
from .nights import NEEDS_SOMEONE, Proof, Status, judge_night
from .people import Company, Contractor, Engineer, engineers_only
from .places import Latitude, Longitude
from .reports import clean_photo
from .store import Store

router = APIRouter(prefix="/api/sites", dependencies=[Depends(engineers_only)])
for_contractors = APIRouter(prefix="/api/my-sites")

NIGHTS_SHOWN = 7


class NewSite(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
    contractor: Company
    latitude: Latitude | None = None  # without a place, the crew's phone sends it
    longitude: Longitude | None = None
    width_m: Annotated[float, Field(gt=0.2, le=60, allow_inf_nan=False)]
    max_gap_m: Annotated[float, Field(gt=0.05, le=30, allow_inf_nan=False)]
    deadline: Annotated[str, StringConstraints(pattern=r"^(1[89]|2[0-3]):[0-5]\d$")] = "20:00"
    depth_m: Annotated[float, Field(ge=0, le=50, allow_inf_nan=False)]
    in_lane: bool
    lit: bool

    @model_validator(mode="after")
    def gap_is_smaller(self) -> "NewSite":
        if self.max_gap_m >= self.width_m:
            raise ValueError("the widest allowed gap must be less than the site width")
        return self

    @model_validator(mode="after")
    def place_is_whole(self) -> "NewSite":
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("a place needs both a latitude and a longitude")
        return self


class Excuse(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]


class Placing(BaseModel):
    latitude: Latitude
    longitude: Longitude


def describe(store: Store, site: sqlite3.Row) -> dict:
    """Everything about one site, judged at this moment."""
    now, checks, actions = store.clock(), store.checks_of(site["id"]), store.actions_on(site["id"])
    first = date.fromisoformat(site["first_night"])
    tonight = max(night_of(now), first)
    excused = {a["night"]: a for a in actions if a["what"] == "excused"}
    by_night: dict[date, list[sqlite3.Row]] = {}
    for check in checks:
        by_night.setdefault(night_of(datetime.fromisoformat(check["received_at"])), []).append(check)

    def judge(night: date) -> Status:
        proofs = [Proof(datetime.fromisoformat(c["received_at"]), c["outcome"]) for c in by_night.get(night, [])]
        return judge_night(proofs, deadline_of(night, site["deadline"]), now, night.isoformat() in excused)

    age = (tonight - first).days
    nights = [(night, judge(night)) for night in (tonight - timedelta(days=d) for d in range(min(age, NIGHTS_SHOWN - 1), -1, -1))]
    status = nights[-1][1]
    missed_before = len(list(takewhile(lambda n: n[1] is not Status.PROVEN, reversed(nights[:-1]))))
    points = site_points(status, depth_m=site["depth_m"], in_lane=bool(site["in_lane"]), lit=bool(site["lit"]), missed_before=missed_before, on_map=site["place"] != "missing")
    last = by_night.get(tonight, [None])[-1]
    handling = next((a for a in actions if a["what"] == "handling" and a["night"] == tonight.isoformat()), None)
    due = deadline_of(tonight, site["deadline"])
    return {
        **{key: site[key] for key in ("id", "record_key", "name", "contractor", "latitude", "longitude", "place", "accuracy_m", "width_m", "max_gap_m", "depth_m")},
        "in_lane": bool(site["in_lane"]),
        "lit": bool(site["lit"]),
        "example": bool(site["example"]),
        "contractor_joined": store.has_joined(site["contractor"]),
        "due": due.isoformat(),
        "status": status,
        "says": _says(status, due, now, last, excused.get(tonight.isoformat())),
        "needs_someone": status in NEEDS_SOMEONE,
        "handled_by": handling["officer"] if handling else None,
        "nights": [{"night": night.isoformat(), "status": s} for night, s in nights],
        "level": level(points),
        "points": points,
        "picture": f"/api/night-checks/{last['id']}/picture" if last and (store.folder / "night-checks" / f"{last['id']}.png").is_file() else None,
        "log": [{key: a[key] for key in ("what", "officer", "note", "at")} for a in reversed(actions)],
    }


def _clock_time(moment: datetime) -> str:
    return moment.astimezone(INDIA).strftime("%I:%M %p").lstrip("0").lower()


def _says(status: Status, due: datetime, now: datetime, last: sqlite3.Row | None, excuse: sqlite3.Row | None) -> str:
    """One plain sentence about tonight."""
    came = _clock_time(datetime.fromisoformat(last["received_at"])) if last else ""
    match status:
        case Status.PROVEN:
            return "Reflectors shone back across the site tonight."
        case Status.FAILED:
            return f"The {came} video shows a stretch riders can’t see."
        case Status.LATE:
            return f"Proof was due by {_clock_time(due)} and came late."
        case Status.EXCUSED:
            return f"Excused by {excuse['officer']}: {excuse['note']}"
        case Status.SILENT:
            tried = f" The {came} video wasn’t clear." if last else ""
            return f"No proof arrived by {_clock_time(due)}.{tried}"
    day = "tonight" if night_of(now) == night_of(due) else f"on {due:%d %b}"
    return f"Proof is due by {_clock_time(due)} {day}."


@router.get("")
def list_sites(request: Request) -> list[dict]:
    store = _store(request)
    return sorted((describe(store, s) for s in store.open_sites()), key=lambda s: (-sum(p for p, _ in s["points"]), s["name"]))


@router.post("", status_code=201)
def add_site(new: NewSite, engineer: Engineer, request: Request) -> dict:
    store = _store(request)
    now = store.clock()
    tonight = night_of(now)
    # A site added after tonight's deadline owes its first proof tomorrow. Until then it shows as not proven yet.
    first = tonight if now < deadline_of(tonight, new.deadline) else tonight + timedelta(days=1)
    site = {**new.model_dump(), "example": False, "first_night": first.isoformat(), "place": "missing" if new.latitude is None else "confirmed"}
    return describe(store, store.find_site(store.add_site(site, engineer.name, tonight)))


@router.post("/{site_id}/excuse")
def excuse_tonight(site_id: str, excuse: Excuse, engineer: Engineer, request: Request) -> dict:
    """The night still counts as not proven. This only records who let it go, and why."""
    store = _store(request)
    site = _open_site(store, site_id)
    store.add_action(site_id, "excused", engineer.name, _tonight(store, site), excuse.reason)
    return describe(store, site)


@router.post("/{site_id}/handling")
def handling(site_id: str, engineer: Engineer, request: Request) -> dict:
    store = _store(request)
    site = _open_site(store, site_id)
    first = store.take_on(site_id, engineer.name, _tonight(store, site))
    if first != engineer.name:
        raise HTTPException(409, f"{first} is already handling this site.")
    return describe(store, site)


@router.post("/{site_id}/place")
def confirm_place(site_id: str, placing: Placing, engineer: Engineer, request: Request) -> dict:
    """The engineer sends back the pin they checked, so a place the crew changed meanwhile is never confirmed by accident."""
    store = _store(request)
    site = _open_site(store, site_id)
    store.place_site(site_id, placing.latitude, placing.longitude, None, engineer.name, _tonight(store, site))
    return describe(store, _open_site(store, site_id))


@router.post("/{site_id}/close")
def close_site(site_id: str, engineer: Engineer, photo: Annotated[UploadFile, File()], request: Request) -> dict:
    """A site closes only with a photo of the finished road and an engineer's name."""
    store = _store(request)
    _open_site(store, site_id)
    picture, _ = clean_photo(photo.file.read())
    (store.folder / "fixes" / f"{site_id}.jpg").write_bytes(picture)
    if not store.close_site(site_id, engineer.name, night_of(store.clock())):
        raise HTTPException(409, "This site is already closed.")
    return {"status": "closed"}


@for_contractors.get("")
def list_my_sites(contractor: Contractor, request: Request) -> list[dict]:
    """A contractor sees only their own sites, and not the engineers' notes or how sites are ranked."""
    store = _store(request)
    found = sorted((describe(store, s) for s in store.open_sites_of(contractor.name)), key=lambda s: (not s["needs_someone"], s["due"], s["name"]))
    shown = ("id", "record_key", "name", "width_m", "max_gap_m", "due", "status", "says", "needs_someone", "nights", "picture", "place", "example")
    return [{key: s[key] for key in shown} for s in found]


def _tonight(store: Store, site: sqlite3.Row) -> date:
    return max(night_of(store.clock()), date.fromisoformat(site["first_night"]))


def _open_site(store: Store, site_id: str) -> sqlite3.Row:
    site = store.find_site(site_id)
    if site is None or site["closed"]:
        raise HTTPException(404, "This site isn’t open any more.")
    return site


def _store(request: Request) -> Store:
    return request.app.state.store
