from functools import lru_cache

import redis
from fastapi import HTTPException, status
from pydantic import SecretStr
from pydantic_settings import BaseSettings


class RateLimitSettings(BaseSettings):
    redis_url: SecretStr
    attempts_per_minute: int = 5


@lru_cache
def get_settings() -> RateLimitSettings:
    return RateLimitSettings()


@lru_cache
def get_redis() -> redis.Redis:
    return redis.Redis.from_url(
        get_settings().redis_url.get_secret_value(),
        socket_timeout=2,
        socket_connect_timeout=2,
    )


def ping_redis() -> None:
    get_redis().ping()


def enforce(team_id: int) -> None:
    """Counts attempts in Redis, so the limit holds across all replicas."""
    key = f"attempts:{team_id}"
    try:
        with get_redis().pipeline() as pipe:
            pipe.set(key, 0, ex=60, nx=True)
            pipe.incr(key)
            pipe.ttl(key)
            _, count, ttl = pipe.execute()
    except redis.RedisError as exc:
        # Fail closed: without a counter, flags could be brute-forced.
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Submissions unavailable"
        ) from exc
    if count > get_settings().attempts_per_minute:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many attempts, slow down",
            {"Retry-After": str(max(ttl, 1))},
        )
