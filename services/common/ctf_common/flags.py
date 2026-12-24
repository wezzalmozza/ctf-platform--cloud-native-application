"""Per-team flags, derived on demand and never stored.

Instances injects the flag, Submissions checks it: both must use this code.
"""

import hashlib
import hmac
from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings


class FlagSettings(BaseSettings):
    # The minimum length also rejects the "change-me" placeholder.
    flag_secret: SecretStr = Field(min_length=32)


@lru_cache
def get_flag_settings() -> FlagSettings:
    return FlagSettings()


def derive_flag(team_id: int, challenge_id: int) -> str:
    secret = get_flag_settings().flag_secret.get_secret_value().encode()
    digest = hmac.new(secret, f"{team_id}:{challenge_id}".encode(), hashlib.sha256)
    return f"CTF{{{digest.hexdigest()[:32]}}}"


def check_flag(submitted: str, team_id: int, challenge_id: int) -> bool:
    # Constant time, so response times reveal nothing about the flag.
    return hmac.compare_digest(submitted.encode(), derive_flag(team_id, challenge_id).encode())
