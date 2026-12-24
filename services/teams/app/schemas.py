from pydantic import BaseModel, ConfigDict, Field


class TeamCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=40)


class TeamJoin(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    invite_code: str = Field(min_length=1, max_length=32)


class MemberRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: str
    username: str


class TeamPublic(BaseModel):
    """What any player can see: no invite code."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    members: list[MemberRead]


class TeamPrivate(TeamPublic):
    """What the team's own members see."""

    owner_id: str
    invite_code: str
