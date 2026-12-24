"""Validation of the access tokens issued by Keycloak."""

import logging
from collections.abc import Callable
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)
bearer = HTTPBearer(auto_error=False)


class AuthSettings(BaseSettings):
    # Public URL, as written in the "iss" claim.
    oidc_issuer: str
    # Internal URL where services download Keycloak's public keys.
    oidc_jwks_url: str
    oidc_audience: str = "ctf-api"


class User(BaseModel):
    id: str
    username: str
    roles: frozenset[str]
    # Kept to call other services on behalf of this user; never logged.
    token: str = Field(repr=False)


@lru_cache
def get_auth_settings() -> AuthSettings:
    return AuthSettings()


@lru_cache
def get_jwks_client() -> jwt.PyJWKClient:
    return jwt.PyJWKClient(get_auth_settings().oidc_jwks_url, timeout=5)


def decode_token(token: str) -> User:
    settings = get_auth_settings()
    try:
        key = get_jwks_client().get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],  # fixed list: the token cannot choose its algorithm
            audience=settings.oidc_audience,
            issuer=settings.oidc_issuer,
            options={"require": ["exp", "iss", "aud", "sub"]},
        )
    except jwt.PyJWKClientConnectionError as exc:
        logger.error("cannot reach Keycloak to fetch signing keys")
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Authentication unavailable"
        ) from exc
    except jwt.PyJWTError as exc:
        logger.info("token rejected: %s", type(exc).__name__)
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Invalid token", {"WWW-Authenticate": "Bearer"}
        ) from exc
    return User(
        id=claims["sub"],
        username=claims.get("preferred_username", claims["sub"]),
        roles=claims.get("realm_access", {}).get("roles", []),
        token=token,
    )


def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    if credentials is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Missing token", {"WWW-Authenticate": "Bearer"}
        )
    return decode_token(credentials.credentials)


def require_role(role: str) -> Callable[[User], User]:
    def check(user: Annotated[User, Depends(current_user)]) -> User:
        if role not in user.roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Role '{role}' required")
        return user

    return check


Player = Annotated[User, Depends(require_role("player"))]
Admin = Annotated[User, Depends(require_role("admin"))]
