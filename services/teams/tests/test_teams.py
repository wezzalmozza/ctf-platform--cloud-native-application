import pytest
from app.main import MAX_MEMBERS, app
from ctf_common.testing import database_client, login_as


@pytest.fixture
def client(monkeypatch):
    yield from database_client(app, monkeypatch)


@pytest.fixture
def login(client):
    login = login_as(app)
    login("alice")
    return login


def create(client, name="Red Team"):
    return client.post("/teams", json={"name": name})


def join(client, code):
    return client.post("/teams/join", json={"invite_code": code})


def test_login_required(client):
    assert client.get("/teams/me").status_code == 401


def test_create_team(client, login):
    assert client.get("/teams/me").status_code == 404
    team = create(client)
    assert team.status_code == 201
    assert team.json()["members"] == [{"user_id": "id-alice", "username": "alice"}]
    assert client.get("/teams/me").json() == team.json()


def test_one_team_per_user(client, login):
    code = create(client).json()["invite_code"]
    assert create(client, "Second").status_code == 409
    assert join(client, code).status_code == 409


def test_team_name_is_unique(client, login):
    create(client)
    login("bob")
    assert create(client).status_code == 409


def test_join_and_size_limit(client, login):
    code = create(client).json()["invite_code"]
    for n in range(1, MAX_MEMBERS):
        login(f"user{n}")
        assert join(client, code).status_code == 200
    login("late")
    assert join(client, code).status_code == 409
    assert join(client, "wrong").status_code == 404


def test_invite_code_is_private(client, login):
    team = create(client).json()
    login("bob")
    public = client.get(f"/teams/{team['id']}").json()
    assert "invite_code" not in public


def test_remove_member(client, login):
    code = create(client).json()["invite_code"]
    for name in ("bob", "carol"):
        login(name)
        join(client, code)

    assert client.delete("/teams/me/members/id-bob").status_code == 403  # carol is not owner
    assert client.delete("/teams/me/members/id-alice").status_code == 409
    assert client.delete("/teams/me/members/id-carol").status_code == 204  # leaves
    assert join(client, code).status_code == 404  # the code has changed

    login("alice")
    assert client.delete("/teams/me/members/id-bob").status_code == 204
    assert client.delete("/teams/me/members/id-alice").status_code == 409
    assert len(client.get("/teams/me").json()["members"]) == 1


def test_cannot_remove_from_another_team(client, login):
    create(client)
    login("bob")
    create(client, "Blue Team")
    assert client.delete("/teams/me/members/id-alice").status_code in (403, 404)
    login("alice")
    assert client.get("/teams/me").status_code == 200
