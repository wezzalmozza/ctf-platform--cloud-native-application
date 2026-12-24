"""Calls to the other services, made with the user's own token."""

from functools import lru_cache

import httpx
from fastapi import HTTPException, status
from pydantic import BaseModel
from pydantic_settings import BaseSettings

from ctf_common.auth import User


class ClientSettings(BaseSettings):
    teams_url: str = "http://teams:8000"
    challenges_url: str = "http://challenges:8000"


class Team(BaseModel):
    id: int
    name: str


class Challenge(BaseModel):
    id: int
    slug: str | None
    points: int


@lru_cache
def get_http() -> httpx.Client:
    return httpx.Client(timeout=5)


def _get(url: str, user: User) -> httpx.Response:
    try:
        response = get_http().get(url, headers={"Authorization": f"Bearer {user.token}"})
    except httpx.HTTPError as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "A required service is unavailable"
        ) from exc
    if response.status_code not in (200, 404):
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Unexpected answer from a service")
    return response


def fetch_team(user: User) -> Team:
    response = _get(f"{ClientSettings().teams_url}/teams/me", user)
    if response.status_code == 404:
        raise HTTPException(status.HTTP_409_CONFLICT, "Join a team first")
    return Team.model_validate(response.json())


def fetch_challenge(user: User, challenge_id: int) -> Challenge:
    response = _get(f"{ClientSettings().challenges_url}/challenges/{challenge_id}", user)
    if response.status_code == 404:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Challenge not found")
    return Challenge.model_validate(response.json())
