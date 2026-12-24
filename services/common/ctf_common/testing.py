"""Pytest fixtures shared by the services. Not used at runtime."""

from collections.abc import Callable, Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from ctf_common.auth import User, current_user
from ctf_common.db import Base, get_session

Login = Callable[..., None]


def make_user(name: str, *roles: str) -> User:
    return User(id=f"id-{name}", username=name, roles=roles or ("player",), token=f"token-{name}")


def sqlite_engine() -> Engine:
    # In-memory SQLite keeps unit tests fast; smoke-test.py covers PostgreSQL.
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    return engine


def override_session(app: FastAPI, engine: Engine) -> None:
    def session() -> Iterator[Session]:
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_session] = session


def login_as(app: FastAPI) -> Login:
    """Returns login(name, *roles), which replaces the Keycloak check."""

    def login(name: str, *roles: str) -> None:
        app.dependency_overrides[current_user] = lambda: make_user(name, *roles)

    return login


def database_client(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    engine = sqlite_engine()
    override_session(app, engine)
    monkeypatch.setattr("ctf_common.db.get_engine", lambda: engine)
    yield TestClient(app)
    app.dependency_overrides.clear()
    engine.dispose()
