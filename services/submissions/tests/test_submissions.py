import asyncio
import json
import secrets

import fakeredis
import pytest
import redis
from app import main, outbox, ratelimit
from app.main import app
from ctf_common import flags
from ctf_common.clients import Challenge, Team
from ctf_common.testing import database_client, login_as
from prometheus_client import REGISTRY

TEAMS = {"alice": Team(id=1, name="Red"), "bob": Team(id=2, name="Blue")}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("FLAG_SECRET", secrets.token_hex(32))
    monkeypatch.setenv("REDIS_URL", "redis://unused")
    flags.get_flag_settings.cache_clear()
    ratelimit.get_settings.cache_clear()
    fake = fakeredis.FakeRedis()
    monkeypatch.setattr(ratelimit, "get_redis", lambda: fake)
    monkeypatch.setattr(main, "fetch_team", lambda user: TEAMS[user.username])
    monkeypatch.setattr(
        main, "fetch_challenge", lambda user, id: Challenge(id=id, slug=None, points=100)
    )
    login_as(app)("alice")
    yield from database_client(app, monkeypatch)


def submit(client, flag, challenge_id=1):
    return client.post("/submissions", json={"challenge_id": challenge_id, "flag": flag})


def test_correct_flag_counts_once(client):
    flag = flags.derive_flag(1, 1)
    assert submit(client, flag).json() == {"correct": True, "points": 100}
    assert submit(client, flag).status_code == 409
    assert client.get("/submissions/solved").json() == [1]


def test_wrong_flag_is_logged(client):
    assert submit(client, "CTF{nope}").json() == {"correct": False, "points": 0}
    history = client.get("/submissions").json()
    assert [(a["challenge_id"], a["correct"]) for a in history] == [(1, False)]


def test_another_teams_flag_is_refused(client):
    assert submit(client, flags.derive_flag(2, 1)).json()["correct"] is False


def test_rate_limit_is_per_team(client):
    codes = [submit(client, "x").status_code for _ in range(6)]
    assert codes == [200] * 5 + [429]
    assert submit(client, flags.derive_flag(1, 1)).status_code == 429
    login_as(app)("bob")
    assert submit(client, "x").status_code == 200


def test_refuses_when_redis_is_down(client, monkeypatch):
    server = fakeredis.FakeServer()
    server.connected = False
    broken = fakeredis.FakeRedis(server=server)
    monkeypatch.setattr(ratelimit, "get_redis", lambda: broken)
    with pytest.raises(redis.ConnectionError):
        ratelimit.ping_redis()
    assert submit(client, flags.derive_flag(1, 1)).status_code == 503


class FakeExchange:
    def __init__(self, fail=False):
        self.fail, self.events = fail, []

    async def publish(self, message, routing_key, **_):
        if self.fail:
            raise ConnectionError
        assert routing_key == "flag.solved"
        self.events.append(json.loads(message.body))


def test_outbox_publishes_each_solve_and_survives_failure(client):
    submit(client, flags.derive_flag(1, 1))
    with pytest.raises(ConnectionError):
        asyncio.run(outbox.publish_pending(FakeExchange(fail=True)))
    exchange = FakeExchange()
    asyncio.run(outbox.publish_pending(exchange))
    asyncio.run(outbox.publish_pending(exchange))
    assert len(exchange.events) == 1
    assert exchange.events[0]["team_name"] == "Red"
    assert exchange.events[0]["points"] == 100


def test_attempts_are_counted(client):
    def count(result):
        return REGISTRY.get_sample_value("ctf_flag_attempts_total", {"result": result})

    correct, wrong = count("correct"), count("wrong")
    submit(client, "CTF{nope}")
    submit(client, flags.derive_flag(1, 1))
    submit(client, flags.derive_flag(1, 1))  # refused: already solved
    assert (count("correct"), count("wrong")) == (correct + 1, wrong + 1)
