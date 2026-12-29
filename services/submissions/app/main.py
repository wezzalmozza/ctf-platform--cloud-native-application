import asyncio
import logging
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from datetime import datetime

from ctf_common.auth import Player
from ctf_common.clients import fetch_challenge, fetch_team
from ctf_common.db import SessionDep, ping_database
from ctf_common.flags import check_flag, get_flag_settings
from ctf_common.health import add_health_routes, configure_logging
from ctf_common.metrics import add_metrics
from fastapi import FastAPI, HTTPException, status
from prometheus_client import Counter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import outbox, ratelimit
from app.models import Attempt, Solve

configure_logging()
logger = logging.getLogger("submissions")
flag_attempts = Counter("ctf_flag_attempts_total", "Flags checked, by result", ["result"])
for result in ("correct", "wrong"):
    flag_attempts.labels(result)  # shown as 0 before the first attempt


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    get_flag_settings()  # fail at startup if the secret is missing
    task = asyncio.create_task(outbox.run())
    yield
    task.cancel()


app = FastAPI(title="Submissions Service", lifespan=lifespan)
add_health_routes(app, ping_database, ratelimit.ping_redis)
add_metrics(app)


class SubmissionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    challenge_id: int = Field(ge=1, le=2**31 - 1)
    flag: str = Field(min_length=1, max_length=200)


class SubmissionResult(BaseModel):
    correct: bool
    points: int


class AttemptRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    challenge_id: int
    correct: bool
    created_at: datetime


@app.post("/submissions", response_model=SubmissionResult)
def submit_flag(payload: SubmissionCreate, user: Player, session: SessionDep) -> SubmissionResult:
    team = fetch_team(user)
    ratelimit.enforce(team.id)
    challenge = fetch_challenge(user, payload.challenge_id)

    already_solved = HTTPException(status.HTTP_409_CONFLICT, "Your team already solved this")
    if session.scalar(select(Solve).filter_by(team_id=team.id, challenge_id=challenge.id)):
        raise already_solved

    correct = check_flag(payload.flag, team.id, challenge.id)
    session.add(
        Attempt(team_id=team.id, user_id=user.id, challenge_id=challenge.id, correct=correct)
    )
    if correct:
        session.add(
            Solve(
                team_id=team.id,
                team_name=team.name,
                challenge_id=challenge.id,
                points=challenge.points,
            )
        )
    try:
        session.commit()
    except IntegrityError as exc:
        # Two teammates at the same instant: the unique constraint keeps one solve.
        session.rollback()
        raise already_solved from exc
    flag_attempts.labels("correct" if correct else "wrong").inc()
    logger.info(
        "attempt team=%s user=%s challenge=%s correct=%s", team.id, user.id, challenge.id, correct
    )
    return SubmissionResult(correct=correct, points=challenge.points if correct else 0)


@app.get("/submissions", response_model=list[AttemptRead])
def my_team_history(user: Player, session: SessionDep) -> Sequence[Attempt]:
    team = fetch_team(user)
    return session.scalars(
        select(Attempt).filter_by(team_id=team.id).order_by(Attempt.id.desc()).limit(200)
    ).all()


@app.get("/submissions/solved", response_model=list[int])
def solved_challenges(user: Player, session: SessionDep) -> Sequence[int]:
    team = fetch_team(user)
    return session.scalars(select(Solve.challenge_id).filter_by(team_id=team.id)).all()
