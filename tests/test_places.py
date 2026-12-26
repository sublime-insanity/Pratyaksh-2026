"""Pasted locations: an exact spot, or a reason why not."""

import time

import httpx
import pytest
from fastapi.testclient import TestClient
from hypothesis import given
from hypothesis import strategies as st

from server import places
from server.app import create_app
from server.places import EAST, GRID, NORTH, SOUTH, WEST, Unclear, open_short_link, read_place

HERE = (20.2965, 85.8246)


def digipin(latitude, longitude):
    """The encoder India Post publishes, to check our decoder against."""
    south, west, side, code = SOUTH, WEST, NORTH - SOUTH, ""
    for _ in range(10):
        side /= 4
        up, along = (min(3, max(0, int((v - edge) / side))) for v, edge in ((latitude, south), (longitude, west)))
        code += GRID[3 - up][along]
        south, west = south + side * up, west + side * along
    return code


@pytest.mark.parametrize("text", [
    "20.2965, 85.8246",
    "20.2965 85.8246",
    "(20.2965, 85.8246)",
    "20.2965° N, 85.8246° E",
    "20°17'47.4\"N 85°49'28.56\"E",
    "https://maps.google.com/?q=20.2965,85.8246",
    "https://maps.google.com/maps?q=20.2965%2C85.8246&z=17&hl=en",
    "Location: https://maps.google.com/?q=20.2965,85.8246 sent by the guard",
    "https://www.google.com/maps/search/?api=1&query=20.2965%2C85.8246",
    "https://www.google.com/maps/search/20.2965,+85.8246?entry=tts",
    "https://www.google.co.in/maps/place/20%C2%B017'47.4%22N+85%C2%B049'28.6%22E/@20.1,85.1,17z",
    "https://www.google.com/maps/place/Some+Shop/@20.1111,85.1111,17z/data=!3m1!4b1!4m6!3m5!1s0x0:0x0!8m2!3d20.2965!4d85.8246!16s",
])
def test_every_usual_way_to_share_a_spot_is_read(text):
    spot = read_place(text)
    assert (spot.latitude, spot.longitude) == pytest.approx(HERE, abs=2e-5)  # Google rounds to about a metre
    assert spot.exact


def test_digipin_matches_the_example_india_post_publishes():
    for text in ("4T396F42L7", "4t3-96f-42l7", "DIGIPIN: 4T3 96F 42L7"):
        spot = read_place(text)
        assert (spot.latitude, spot.longitude) == pytest.approx((13.11179621, 80.20264269), abs=3e-5)


@given(st.floats(SOUTH, NORTH), st.floats(WEST, EAST))
def test_a_digipin_always_leads_back_to_within_a_few_metres(latitude, longitude):
    spot = read_place(digipin(latitude, longitude))
    assert abs(spot.latitude - latitude) < 2e-5 and abs(spot.longitude - longitude) < 2e-5


def test_a_link_that_only_shows_an_area_is_not_exact():
    assert not read_place("https://www.google.com/maps/@20.2965,85.8246,17z").exact


@pytest.mark.parametrize(("text", "reason"), [
    ("near the bus stop, Bhubaneswar", "isn’t a location"),
    ("751001", "isn’t a location"),
    ("20.3, 85.8", "too rough"),
    ("85.8246, 20.2965", "swapped"),
    ("51.5007, -0.1246", "outside India"),
    ("https://example.com/?q=20.2965,85.8246", "only read links from Google"),
    ("https://google.com.example.com/maps?q=20.2965,85.8246", "only read links from Google"),
    ("https://www.google.com/maps/place/Some+Shop/data=!4m2!3m1!1s0x0:0x0", "press and hold"),
    ("https://www.google.com/maps/dir/A/B/data=!3d20.2965!4d85.8246!3d20.3965!4d85.9246", "more than one"),
    ("https://[bad", "isn’t a location"),
])
def test_anything_unclear_is_refused_with_a_reason(text, reason):
    with pytest.raises(Unclear, match=reason):
        read_place(text)


@given(st.text(max_size=200) | st.text("0123456789.,-°'\" NE@!3d4/:?=&%httpsgoogle", max_size=80).map("https://maps.google.com/".__add__))
def test_strange_text_never_crashes_or_leaves_india(text):
    try:
        spot = read_place(text)
    except Unclear:
        return
    assert SOUTH <= spot.latitude <= NORTH and WEST <= spot.longitude <= EAST


def test_long_runs_of_spaces_are_quick():
    started = time.perf_counter()
    for text in ("20.2965" + " " * 1900 + "x", "https://maps.google.com/?q=20.2965" + "+" * 1900 + "x"):
        with pytest.raises(Unclear):
            read_place(text)
    assert time.perf_counter() - started < 1


def short_links(leads_to, opened):
    def answer(request):
        opened.append(str(request.url))
        return httpx.Response(302, headers={"location": leads_to[str(request.url)]}) if str(request.url) in leads_to else httpx.Response(404)
    return httpx.Client(transport=httpx.MockTransport(answer))


def test_a_short_link_is_followed_but_google_pages_are_never_opened():
    opened = []
    web = short_links({
        "https://goo.gl/maps/abc": "https://maps.app.goo.gl/abc",
        "https://maps.app.goo.gl/abc": "https://www.google.com/maps/search/20.2965,+85.8246",
    }, opened)
    spot = read_place(open_short_link("See http://goo.gl/maps/abc", web))
    assert (spot.latitude, spot.longitude) == HERE
    assert opened == ["https://goo.gl/maps/abc", "https://maps.app.goo.gl/abc"]


@pytest.mark.parametrize("target", ["http://127.0.0.1:8000/api/sites", "http://169.254.169.254/", "file:///etc/passwd", "https://example.com/"])
def test_a_link_can_never_make_the_server_open_anything_else(target):
    opened = []
    web = short_links({"https://maps.app.goo.gl/bad": target}, opened)
    assert open_short_link(target, web) == target
    assert opened == []
    with pytest.raises(Unclear):
        read_place(open_short_link("https://maps.app.goo.gl/bad", web))
    assert opened == ["https://maps.app.goo.gl/bad"]


def test_a_dead_or_endless_short_link_is_refused():
    with pytest.raises(Unclear, match="doesn’t know this link"):
        open_short_link("https://maps.app.goo.gl/gone", short_links({}, []))
    loop = "https://maps.app.goo.gl/loop"
    with pytest.raises(Unclear):
        open_short_link(loop, short_links({loop: loop}, []))


def test_only_engineers_can_look_up_places(tmp_path, monkeypatch):
    app = create_app(tmp_path / "dist", tmp_path / "data")
    engineer = TestClient(app, headers={"X-Engineer-Code": app.state.code})
    assert TestClient(app).post("/api/places/find", json={"text": "20.2965, 85.8246"}).status_code == 401
    assert engineer.post("/api/places/find", json={"text": "20.2965, 85.8246"}).json() == {"latitude": 20.2965, "longitude": 85.8246, "exact": True}
    refused = engineer.post("/api/places/find", json={"text": "by the temple"})
    assert refused.status_code == 422 and "DIGIPIN" in refused.json()["detail"]

    def no_internet(text, web):
        raise httpx.ConnectError("offline")
    monkeypatch.setattr(places, "open_short_link", no_internet)
    assert engineer.post("/api/places/find", json={"text": "https://maps.app.goo.gl/abc"}).status_code == 502
