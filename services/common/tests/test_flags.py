import secrets

import pytest
from pydantic import ValidationError

from ctf_common import flags


@pytest.fixture(autouse=True)
def secret(monkeypatch):
    monkeypatch.setenv("FLAG_SECRET", secrets.token_hex(32))
    flags.get_flag_settings.cache_clear()
    yield
    flags.get_flag_settings.cache_clear()


def test_flag_depends_on_team_and_challenge():
    assert len({flags.derive_flag(1, 1), flags.derive_flag(1, 2), flags.derive_flag(2, 1)}) == 3
    assert flags.derive_flag(1, 11) != flags.derive_flag(11, 1)


def test_check_flag():
    flag = flags.derive_flag(1, 2)
    assert flags.check_flag(flag, 1, 2)
    assert not flags.check_flag(flag, 2, 2)
    assert not flags.check_flag("CTF{é}", 1, 2)


def test_placeholder_secret_is_rejected(monkeypatch):
    monkeypatch.setenv("FLAG_SECRET", "change-me")
    with pytest.raises(ValidationError):
        flags.FlagSettings()
