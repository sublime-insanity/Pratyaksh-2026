from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from server.app import create_app


@pytest.fixture
def client(tmp_path):
    build = tmp_path / "dist"
    (build / "assets").mkdir(parents=True)
    (build / "index.html").write_text("<title>Pratyaksh</title>")
    (build / "assets" / "app.js").write_text("app code")
    (tmp_path / "secret.txt").write_text("private")
    return TestClient(create_app(build, tmp_path / "data"))


def test_health_reports_ok_with_a_timezone(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert datetime.fromisoformat(body["time"]).tzinfo is not None


@pytest.mark.parametrize("page", ["/", "/record", "/control", "/map", "/control/12"])
def test_page_addresses_open_the_web_app(client, page):
    response = client.get(page)
    assert response.status_code == 200
    assert "Pratyaksh" in response.text


def test_built_files_are_served(client):
    assert client.get("/assets/app.js").text == "app code"


@pytest.mark.parametrize("address", ["/api/nothing", "/api/", "/assets/missing.js"])
def test_missing_addresses_are_errors_not_the_home_page(client, address):
    assert client.get(address).status_code == 404


@pytest.mark.parametrize("address", ["/%2e%2e/secret.txt", "/..%2fsecret.txt", "/assets/%2e%2e/%2e%2e/secret.txt"])
def test_files_outside_the_build_are_never_served(client, address):
    assert "private" not in client.get(address).text


def test_missing_build_says_what_to_do(tmp_path):
    response = TestClient(create_app(tmp_path / "none", tmp_path / "data")).get("/")
    assert response.status_code == 503
    assert "run.sh" in response.text
