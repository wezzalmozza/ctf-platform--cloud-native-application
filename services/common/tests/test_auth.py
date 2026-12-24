import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException

from ctf_common import auth

ISSUER = "http://localhost/auth/realms/ctf"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(autouse=True)
def keycloak(monkeypatch):
    settings = auth.AuthSettings(oidc_issuer=ISSUER, oidc_jwks_url="http://unused")
    jwks = SimpleNamespace(
        get_signing_key_from_jwt=lambda _: SimpleNamespace(key=KEY.public_key())
    )
    monkeypatch.setattr(auth, "get_auth_settings", lambda: settings)
    monkeypatch.setattr(auth, "get_jwks_client", lambda: jwks)


def make_token(key=KEY, algorithm="RS256", **changes) -> str:
    claims = {
        "sub": "abc",
        "preferred_username": "alice",
        "iss": ISSUER,
        "aud": ["ctf-api"],
        "exp": time.time() + 60,
        "realm_access": {"roles": ["player"]},
    }
    return jwt.encode(claims | changes, key, algorithm=algorithm)


def test_valid_token():
    user = auth.decode_token(make_token())
    assert (user.id, user.username, user.roles) == ("abc", "alice", {"player"})
    assert user.token not in repr(user)


@pytest.mark.parametrize(
    "token",
    [
        "garbage",
        make_token(exp=time.time() - 60),
        make_token(aud="ctf-frontend"),
        make_token(iss="http://evil/realms/ctf"),
        make_token(key=OTHER_KEY),
        make_token(key=None, algorithm="none"),
        make_token(key="x" * 64, algorithm="HS256"),
    ],
    ids=["garbage", "expired", "audience", "issuer", "wrong-key", "alg-none", "alg-hs256"],
)
def test_invalid_token(token):
    with pytest.raises(HTTPException) as error:
        auth.decode_token(token)
    assert error.value.status_code == 401


def test_require_role():
    player = auth.decode_token(make_token())
    assert auth.require_role("player")(player) is player
    with pytest.raises(HTTPException) as error:
        auth.require_role("admin")(player)
    assert error.value.status_code == 403
