from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from pydantic import SecretStr
from pydantic_settings import BaseSettings
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session


class DatabaseSettings(BaseSettings):
    database_url: SecretStr


class Base(DeclarativeBase):
    pass


@lru_cache
def get_engine() -> Engine:
    # pool_pre_ping replaces connections that died, e.g. after a database restart.
    return create_engine(DatabaseSettings().database_url.get_secret_value(), pool_pre_ping=True)


def get_session() -> Iterator[Session]:
    with Session(get_engine()) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


def ping_database() -> None:
    with get_engine().connect() as connection:
        connection.execute(text("SELECT 1"))
