"""Turns a pasted location into an exact spot: a map link, a DIGIPIN or coordinates.

A wrong spot means riders are warned in the wrong place, so anything unclear is refused with a reason.
"""

import re
from dataclasses import dataclass
from typing import Annotated
from urllib.parse import parse_qs, unquote_plus, urljoin, urlsplit

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StringConstraints

from .access import engineers_only

router = APIRouter(prefix="/api/places", dependencies=[Depends(engineers_only)])

# DIGIPIN is India Post's location code: ten characters, each picking one of 16 squares inside the last.
# The grid and edges are from github.com/INDIAPOST-gov/digipin
GRID = ("FC98", "J327", "K456", "LMPT")
SOUTH, NORTH, WEST, EAST = 2.5, 38.5, 63.5, 99.5  # the same edges decide what counts as India here
FEWEST_DECIMALS = 4  # about 11 metres

NUMBER = r"(-?\d{1,3}(?:\.\d{1,20})?)"
DECIMAL = re.compile(rf"\(?\s*{NUMBER}\s*°?\s*N?\s*[,\s]\s*{NUMBER}\s*°?\s*E?\s*\)?", re.IGNORECASE)
PART = r"(\d{1,3})°\s*(\d{1,2})['′’]\s*(\d{1,2}(?:\.\d{1,20})?)(?:\"|″|”|'')\s*"
DEGREES = re.compile(rf"{PART}N[,\s]*{PART}E", re.IGNORECASE)
PINNED = re.compile(rf"!3d{NUMBER}!4d{NUMBER}")
VIEW = re.compile(rf"@{NUMBER},{NUMBER}")

SHORT_LINKS = {"maps.app.goo.gl", "goo.gl"}  # the only addresses this server will ever open
GOOGLE = re.compile(r"(?:www\.|maps\.)?google\.(?:com|co\.in)")

NOT_UNDERSTOOD = "That isn’t a location Pratyaksh can read. Paste a WhatsApp location, a Google Maps link, a DIGIPIN or coordinates."
NO_SPOT = "This link names a place but doesn’t give its exact spot. In Google Maps, press and hold on the spot to drop a pin, then share that."


Latitude = Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
Longitude = Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]


class Unclear(ValueError):
    """The message is written for the person who pasted the text."""


@dataclass(frozen=True)
class Spot:
    latitude: float
    longitude: float
    exact: bool = True  # False when a link only shows which part of the map was open


def read_place(text: str) -> Spot:
    link = re.search(r"https?://\S+", text)
    if link:
        return read_link(link[0])
    text = text.strip()
    if spot := _coordinates(text):
        return spot
    if spot := _digipin(text):
        return spot
    raise Unclear(NOT_UNDERSTOOD)


def read_link(link: str) -> Spot:
    try:
        parts = urlsplit(link)
        host = parts.hostname or ""
    except ValueError:
        raise Unclear(NOT_UNDERSTOOD) from None
    if not GOOGLE.fullmatch(host):
        raise Unclear("Pratyaksh can only read links from Google Maps or WhatsApp. You can also paste a DIGIPIN or coordinates.")
    path = unquote_plus(parts.path)
    pins = set(PINNED.findall(path))
    if len(pins) > 1:
        raise Unclear("This link has more than one place in it. Share a link to just the road work.")
    if pins:
        return _checked(*pins.pop())
    asked = parse_qs(parts.query)
    for words in [*asked.get("q", []), *asked.get("query", []), *path.split("/")]:
        if spot := _coordinates(words.removeprefix("loc:").strip()):
            return spot
    if view := VIEW.search(path):
        spot = _checked(*view.groups())
        return Spot(spot.latitude, spot.longitude, exact=False)
    raise Unclear(NO_SPOT)


def open_short_link(text: str, web: httpx.Client) -> str:
    """Asks Google where a short link leads. Only Google's own short addresses are opened, never the page behind them."""
    found = re.search(r"https?://\S+", text)
    link = found[0] if found else ""
    for _ in range(4):
        try:
            address = httpx.URL(link)
        except httpx.InvalidURL:
            return text
        if address.host not in SHORT_LINKS:
            return link or text
        answer = web.get(address.copy_with(scheme="https", port=None, userinfo=b""), follow_redirects=False)
        if not answer.is_redirect:
            raise Unclear("Google doesn’t know this link. Copy it again, or paste coordinates instead.")
        link = urljoin(str(address), answer.headers["location"])
    raise Unclear(NO_SPOT)


def _coordinates(text: str) -> Spot | None:
    text = " ".join(text.split())  # long runs of spaces would make the patterns below very slow
    if found := DEGREES.fullmatch(text):
        d = [float(part) for part in found.groups()]
        return _inside(d[0] + d[1] / 60 + d[2] / 3600, d[3] + d[4] / 60 + d[5] / 3600)
    if found := DECIMAL.fullmatch(text):
        return _checked(*found.groups())
    return None


def _checked(latitude: str, longitude: str) -> Spot:
    # A map link may drop zeros from the end of one number, but hardly ever from both.
    if max(len(n.partition(".")[2]) for n in (latitude, longitude)) < FEWEST_DECIMALS:
        raise Unclear("These coordinates are too rough. Use at least 4 digits after the point, such as 20.2965, 85.8246.")
    return _inside(float(latitude), float(longitude))


def _inside(latitude: float, longitude: float) -> Spot:
    if SOUTH <= latitude <= NORTH and WEST <= longitude <= EAST:
        return Spot(latitude, longitude)
    if SOUTH <= longitude <= NORTH and WEST <= latitude <= EAST:
        raise Unclear("These numbers look swapped. Put the latitude first, such as 20.2965, 85.8246.")
    raise Unclear("This place is outside India. Check the location and paste it again.")


def _digipin(text: str) -> Spot | None:
    code = re.sub(r"^DIGIPIN\s*:?|[\s-]", "", text.upper())
    if not re.fullmatch("[2-9CFJKLMPT]{10}", code):
        return None
    south, west, side = SOUTH, WEST, NORTH - SOUTH
    for letter in code:
        side /= 4
        row = next(r for r, letters in enumerate(GRID) if letter in letters)
        south += side * (3 - row)  # the first row is the northern one
        west += side * GRID[row].index(letter)
    return Spot(south + side / 2, west + side / 2)


class Pasted(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


@router.post("/find")
def find_place(pasted: Pasted) -> Spot:
    try:
        with httpx.Client(timeout=6) as web:
            return read_place(open_short_link(pasted.text, web))
    except Unclear as problem:
        raise HTTPException(422, str(problem)) from None
    except httpx.HTTPError:
        raise HTTPException(502, "Google didn’t answer, so this short link can’t be opened. Paste coordinates or a DIGIPIN instead.") from None
