import logging
from collections.abc import Sequence
from typing import Annotated

from ctf_common.auth import Admin, Player
from ctf_common.db import SessionDep, ping_database
from ctf_common.health import add_health_routes, configure_logging
from ctf_common.metrics import add_metrics
from fastapi import FastAPI, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import Challenge
from app.schemas import Category, ChallengeCreate, ChallengeRead, ChallengeUpdate, Difficulty

configure_logging()
logger = logging.getLogger("challenges")

app = FastAPI(title="Challenges Service")
add_health_routes(app, ping_database)
add_metrics(app)

ChallengeId = Annotated[int, Path(ge=1, le=2**31 - 1)]


@app.get("/challenges", response_model=list[ChallengeRead])
def list_challenges(
    _: Player,
    session: SessionDep,
    category: Category | None = None,
    difficulty: Difficulty | None = None,
) -> Sequence[Challenge]:
    query = select(Challenge).where(Challenge.active).order_by(Challenge.id)
    if category:
        query = query.where(Challenge.category == category.value)
    if difficulty:
        query = query.where(Challenge.difficulty == difficulty.value)
    return session.scalars(query).all()


@app.get("/challenges/{challenge_id}", response_model=ChallengeRead)
def get_challenge(challenge_id: ChallengeId, _: Player, session: SessionDep) -> Challenge:
    challenge = session.get(Challenge, challenge_id)
    # Same answer for inactive and missing, so hidden challenges stay hidden.
    if challenge is None or not challenge.active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Challenge not found")
    return challenge


@app.post("/challenges", response_model=ChallengeRead, status_code=status.HTTP_201_CREATED)
def create_challenge(payload: ChallengeCreate, admin: Admin, session: SessionDep) -> Challenge:
    challenge = Challenge(**payload.model_dump(mode="json"))
    session.add(challenge)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Title or slug already exists") from exc
    logger.info("challenge created id=%s by=%s", challenge.id, admin.id)
    return challenge


@app.patch("/challenges/{challenge_id}", response_model=ChallengeRead)
def update_challenge(
    challenge_id: ChallengeId, payload: ChallengeUpdate, admin: Admin, session: SessionDep
) -> Challenge:
    challenge = session.get(Challenge, challenge_id)
    if challenge is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Challenge not found")
    challenge.active = payload.active
    session.commit()
    logger.info("challenge id=%s active=%s by=%s", challenge.id, challenge.active, admin.id)
    return challenge
