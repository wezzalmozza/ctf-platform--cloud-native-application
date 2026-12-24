import pytest
from app.main import app
from ctf_common.testing import database_client, login_as

VALID = {
    "title": "SQL Injection 101",
    "category": "web",
    "difficulty": "easy",
    "description": "Bypass the login form.",
    "points": 100,
}


@pytest.fixture
def client(monkeypatch):
    yield from database_client(app, monkeypatch)


@pytest.fixture
def login(client):
    login = login_as(app)
    login("admin", "admin", "player")
    return login


def test_health(client):
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 200


def test_create_then_read(client, login):
    created = client.post("/challenges", json=VALID)
    assert created.status_code == 201
    body = created.json()
    assert body == VALID | {"id": body["id"], "slug": None, "active": True}
    assert client.get(f"/challenges/{body['id']}").json() == body
    assert client.get("/challenges").json() == [body]


def test_admin_routes_refuse_players(client, login):
    login("alice")
    assert client.post("/challenges", json=VALID).status_code == 403
    assert client.patch("/challenges/1", json={"active": True}).status_code == 403
    assert client.get("/challenges").json() == []


def test_login_required(client):
    assert client.get("/challenges").status_code == 401
    assert client.post("/challenges", json=VALID).status_code == 401


@pytest.mark.parametrize(
    "change",
    [{"points": 0}, {"points": 1001}, {"category": "nope"}, {"title": "  "}, {"flag": "CTF{x}"}, {"slug": "../x"}],
)
def test_invalid_payload_is_rejected(client, login, change):
    response = client.post("/challenges", json=VALID | change)
    assert response.status_code == 422


def test_duplicate_title(client, login):
    client.post("/challenges", json=VALID)
    assert client.post("/challenges", json=VALID).status_code == 409


def test_inactive_challenge_is_hidden(client, login):
    created = client.post("/challenges", json=VALID | {"active": False})
    assert client.get("/challenges").json() == []
    assert client.get(f"/challenges/{created.json()['id']}").status_code == 404


def test_filters(client, login):
    client.post("/challenges", json=VALID)
    crypto = VALID | {"title": "XOR", "category": "crypto", "difficulty": "hard"}
    client.post("/challenges", json=crypto)
    titles = lambda query: [c["title"] for c in client.get(f"/challenges?{query}").json()]
    assert titles("category=crypto") == ["XOR"]
    assert titles("difficulty=easy") == [VALID["title"]]


def test_deactivate(client, login):
    path = f"/challenges/{client.post('/challenges', json=VALID).json()['id']}"
    assert client.patch(path, json={"active": False}).status_code == 200
    assert client.get(path).status_code == 404


def test_unknown_challenge(client, login):
    assert client.get("/challenges/999").status_code == 404
