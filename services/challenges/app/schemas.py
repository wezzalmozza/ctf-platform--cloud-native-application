from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class Category(StrEnum):
    WEB = "web"
    CRYPTO = "crypto"
    OSINT = "osint"
    FORENSICS = "forensics"
    REVERSE = "reverse"
    PWN = "pwn"
    MISC = "misc"


class Difficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class ChallengeCreate(BaseModel):
    # Unknown fields are rejected, so a "flag" sent by mistake gives a clear error.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=100)
    slug: str | None = Field(default=None, max_length=50, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    category: Category
    difficulty: Difficulty
    description: str = Field(min_length=1, max_length=5000)
    points: int = Field(gt=0, le=1000)
    active: bool = True


class ChallengeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    active: bool


class ChallengeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    slug: str | None
    category: Category
    difficulty: Difficulty
    description: str
    points: int
    active: bool
