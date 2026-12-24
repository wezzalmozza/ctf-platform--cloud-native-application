from ctf_common.db import Base
from sqlalchemy import CheckConstraint, String, Text
from sqlalchemy.orm import Mapped, mapped_column


class Challenge(Base):
    """Catalog entry. Flags are never stored: they are derived per team."""

    __tablename__ = "challenges"
    __table_args__ = (CheckConstraint("points > 0", name="ck_challenges_points_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(100), unique=True)
    # Names the image Instances launches; null if there is nothing to launch.
    slug: Mapped[str | None] = mapped_column(String(50), unique=True)
    category: Mapped[str] = mapped_column(String(20), index=True)
    difficulty: Mapped[str] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(Text)
    points: Mapped[int]
    active: Mapped[bool]
