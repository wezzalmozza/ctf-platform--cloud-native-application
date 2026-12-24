from datetime import UTC, datetime

from ctf_common.db import Base
from sqlalchemy import DateTime, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column


def now() -> datetime:
    return datetime.now(UTC)


class Attempt(Base):
    """Every attempt, right or wrong. The submitted text is not kept."""

    __tablename__ = "attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    team_id: Mapped[int] = mapped_column(index=True)
    user_id: Mapped[str] = mapped_column(String(64))
    challenge_id: Mapped[int]
    correct: Mapped[bool]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Solve(Base):
    """One per team and challenge. Also the outbox: rows wait here until RabbitMQ has them."""

    __tablename__ = "solves"
    __table_args__ = (UniqueConstraint("team_id", "challenge_id", name="uq_solves_team_challenge"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    team_id: Mapped[int]
    team_name: Mapped[str] = mapped_column(String(40))
    challenge_id: Mapped[int]
    points: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    published: Mapped[bool] = mapped_column(default=False, index=True)
