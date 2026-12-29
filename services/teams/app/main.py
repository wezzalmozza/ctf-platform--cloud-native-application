import logging
import secrets
from typing import Annotated

from ctf_common.auth import Player
from ctf_common.db import SessionDep, ping_database
from ctf_common.health import add_health_routes, configure_logging
from ctf_common.metrics import add_metrics
from fastapi import FastAPI, HTTPException, Path, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Member, Team
from app.schemas import TeamCreate, TeamJoin, TeamPrivate, TeamPublic

MAX_MEMBERS = 5

configure_logging()
logger = logging.getLogger("teams")

app = FastAPI(title="Teams Service")
add_health_routes(app, ping_database)
add_metrics(app)


def new_invite_code() -> str:
    return secrets.token_urlsafe(16)


def team_of(session: Session, user_id: str) -> Team:
    team = session.scalar(select(Team).join(Member).where(Member.user_id == user_id))
    if team is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "You are not in a team")
    return team


@app.post("/teams", response_model=TeamPrivate, status_code=status.HTTP_201_CREATED)
def create_team(payload: TeamCreate, user: Player, session: SessionDep) -> Team:
    if session.get(Member, user.id):
        raise HTTPException(status.HTTP_409_CONFLICT, "You are already in a team")
    team = Team(
        name=payload.name,
        owner_id=user.id,
        invite_code=new_invite_code(),
        members=[Member(user_id=user.id, username=user.username)],
    )
    session.add(team)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Team name already taken") from exc
    logger.info("team created id=%s owner=%s", team.id, user.id)
    return team


@app.post("/teams/join", response_model=TeamPrivate)
def join_team(payload: TeamJoin, user: Player, session: SessionDep) -> Team:
    # The row lock stops two simultaneous joins from exceeding the size limit.
    team = session.scalar(
        select(Team).where(Team.invite_code == payload.invite_code).with_for_update()
    )
    if team is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Invalid invite code")
    size = session.scalar(select(func.count()).where(Member.team_id == team.id))
    if size >= MAX_MEMBERS:
        raise HTTPException(status.HTTP_409_CONFLICT, "Team is full")
    session.add(Member(user_id=user.id, username=user.username, team_id=team.id))
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "You are already in a team") from exc
    logger.info("user %s joined team %s", user.id, team.id)
    return team


@app.get("/teams/me", response_model=TeamPrivate)
def my_team(user: Player, session: SessionDep) -> Team:
    return team_of(session, user.id)


@app.get("/teams/{team_id}", response_model=TeamPublic)
def get_team(
    team_id: Annotated[int, Path(ge=1, le=2**31 - 1)], _: Player, session: SessionDep
) -> Team:
    team = session.get(Team, team_id)
    if team is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Team not found")
    return team


@app.delete("/teams/me/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(user_id: str, user: Player, session: SessionDep) -> None:
    """Members can leave; the owner can remove anyone but themselves."""
    team = team_of(session, user.id)
    if user_id == team.owner_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "The owner cannot leave the team")
    if user.id not in (user_id, team.owner_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the owner can remove members")
    member = session.get(Member, user_id)
    if member is None or member.team_id != team.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Member not found")
    session.delete(member)
    # A former member must not be able to come back with the old code.
    team.invite_code = new_invite_code()
    session.commit()
    logger.info("user %s removed from team %s by %s", user_id, team.id, user.id)
