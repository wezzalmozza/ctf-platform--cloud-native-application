import asyncio

import fakeredis
import pytest
from app import consumer, live, main, ranking
from app.ranking import SolvedEvent, apply_event, get_ranking
from fastapi.testclient import TestClient


@pytest.fixture
def server(monkeypatch):
    server = fakeredis.FakeServer()

    def connect():
        # A new client each time, because each test uses several event loops.
        return fakeredis.FakeAsyncRedis(server=server, decode_responses=True)

    for module in (ranking, live, main):
        monkeypatch.setattr(module, "get_redis", connect)
    return server


def event(event_id, team_id, points, timestamp=0.0):
    return SolvedEvent(
        event_id=event_id,
        team_id=team_id,
        team_name=f"team{team_id}",
        challenge_id=1,
        points=points,
        timestamp=timestamp,
    )


def ranks(*events):
    async def play():
        for item in events:
            await apply_event(item)
        return [(r.rank, r.team, r.points) for r in await get_ranking()]

    return asyncio.run(play())


def test_ranking_adds_points(server):
    assert ranks(event(1, 1, 100), event(2, 2, 300), event(3, 1, 50)) == [
        (1, "team2", 300),
        (2, "team1", 150),
    ]


def test_same_event_counts_once(server):
    assert ranks(event(1, 1, 100), event(1, 1, 100)) == [(1, "team1", 100)]


def test_tie_goes_to_the_first_team(server):
    result = ranks(event(1, 1, 100, timestamp=20), event(2, 2, 100, timestamp=10))
    assert [team for _, team, _ in result] == ["team2", "team1"]


class FakeMessage:
    def __init__(self, body):
        self.body, self.outcome = body, None

    async def ack(self):
        self.outcome = "ack"

    async def reject(self, requeue):
        self.outcome = ("reject", requeue)


def test_consumer(server):
    good = FakeMessage(event(1, 1, 100).model_dump_json().encode())
    bad = FakeMessage(b'{"points": -5}')
    asyncio.run(consumer.handle(good))
    asyncio.run(consumer.handle(bad))
    assert good.outcome == "ack"
    assert bad.outcome == ("reject", False)
    assert ranks() == [(1, "team1", 100)]


def test_message_not_acknowledged_when_redis_is_down(server):
    server.connected = False
    message = FakeMessage(event(1, 1, 100).model_dump_json().encode())
    with pytest.raises(ConnectionError):
        try:
            asyncio.run(consumer.handle(message))
        except main.RedisError as exc:
            raise ConnectionError from exc
    assert message.outcome is None


def test_http_and_websocket(server):
    ranks(event(1, 1, 100))
    client = TestClient(main.app)
    expected = [{"rank": 1, "team_id": 1, "team": "team1", "points": 100}]
    assert client.get("/scoreboard").json() == expected
    with client.websocket_connect("/ws/scoreboard") as websocket:
        assert websocket.receive_json() == expected
