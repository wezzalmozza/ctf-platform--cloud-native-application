"""Scores stored in Redis."""

from functools import lru_cache

import redis.asyncio as redis
from pydantic import BaseModel, Field, SecretStr
from pydantic_settings import BaseSettings

CHANNEL = "scoreboard:updates"
KEYS = ["scoreboard:events", "scoreboard:points", "scoreboard:names", "scoreboard:last_solve"]

# One atomic script: an event is either fully counted or not at all, and only once.
APPLY = """
if redis.call('SADD', KEYS[1], ARGV[1]) == 0 then return 0 end
redis.call('ZINCRBY', KEYS[2], ARGV[4], ARGV[2])
redis.call('HSET', KEYS[3], ARGV[2], ARGV[3])
redis.call('HSET', KEYS[4], ARGV[2], ARGV[5])
return 1
"""


class ScoreboardSettings(BaseSettings):
    redis_url: SecretStr
    rabbitmq_url: SecretStr


class SolvedEvent(BaseModel):
    event_id: int
    team_id: int
    team_name: str
    challenge_id: int
    points: int = Field(gt=0)
    timestamp: float


class Rank(BaseModel):
    rank: int
    team_id: int
    team: str
    points: int


@lru_cache
def get_settings() -> ScoreboardSettings:
    return ScoreboardSettings()


@lru_cache
def get_redis() -> redis.Redis:
    return redis.Redis.from_url(
        get_settings().redis_url.get_secret_value(), decode_responses=True
    )


async def apply_event(event: SolvedEvent) -> bool:
    """Adds the points. Returns False if this event was already counted."""
    args = [event.event_id, event.team_id, event.team_name, event.points, event.timestamp]
    counted = await get_redis().eval(APPLY, len(KEYS), *KEYS, *args)
    # Tells every replica to refresh its WebSocket clients.
    await get_redis().publish(CHANNEL, "updated")
    return bool(counted)


async def get_ranking() -> list[Rank]:
    async with get_redis().pipeline() as pipe:
        pipe.zrange(KEYS[1], 0, -1, withscores=True)
        pipe.hgetall(KEYS[2])
        pipe.hgetall(KEYS[3])
        scores, names, last_solve = await pipe.execute()
    # On equal points, the team that got there first is ahead.
    ordered = sorted(scores, key=lambda s: (-s[1], float(last_solve[s[0]])))
    return [
        Rank(rank=i, team_id=int(team), team=names[team], points=int(points))
        for i, (team, points) in enumerate(ordered, start=1)
    ]
