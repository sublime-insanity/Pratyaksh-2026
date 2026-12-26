"""Signed-in clients for the tests. The passwords exist only here."""

from fastapi.testclient import TestClient

PASSWORD = "only-for-tests"


def rider(app, name="R. Sahu", username="rider"):
    client = TestClient(app)
    assert client.post("/api/riders", json={"name": name, "username": username, "password": PASSWORD}).status_code == 201
    return client


def engineer(app, name="A. Das", username="engineer"):
    client = TestClient(app)
    details = {"name": name, "username": username, "password": PASSWORD, "code": app.state.code}
    assert client.post("/api/engineers", json=details).status_code == 201
    return client


def contractor(app, by, name="Test Works", username="contractor"):
    """`by` is a signed-in engineer, who has to invite the contractor first."""
    by.post("/api/contractors", json={"name": name})
    key = next(c["join_key"] for c in by.get("/api/contractors").json() if c["name"] == name)
    client = TestClient(app)
    assert client.post(f"/api/join/{key}", json={"username": username, "password": PASSWORD}).status_code == 201
    return client
