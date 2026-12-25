"""Small client for the local platform, used by the other scripts (standard library only)."""

import json
import os
import socket
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env() -> dict[str, str]:
    lines = (ROOT / ".env").read_text().splitlines()
    return dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))


ENV = load_env()
# CTF_URL selects another deployment, such as k3s.
URL = os.environ.get("CTF_URL", ENV["PUBLIC_URL"])


# Browsers send *.localhost to this machine by themselves; Python does not.
_getaddrinfo = socket.getaddrinfo


def _resolve(host, *args, **kwargs):
    if isinstance(host, str) and host.endswith(".localhost"):
        host = "127.0.0.1"
    return _getaddrinfo(host, *args, **kwargs)


socket.getaddrinfo = _resolve


def request(method: str, path: str, token: str | None = None, body: dict | None = None):
    """Returns (status, decoded body, headers), without raising on HTTP errors."""
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    call = urllib.request.Request(URL + path, data, headers, method=method)
    try:
        response = urllib.request.urlopen(call, timeout=15)
    except urllib.error.HTTPError as error:
        response = error
    content = response.read()
    try:
        return response.status, json.loads(content or b"null"), response.headers
    except ValueError:
        return response.status, None, response.headers


def login(username: str) -> str:
    form = {
        "grant_type": "password",
        "client_id": "ctf-dev-cli",
        "username": username,
        "password": ENV["DEV_USER_PASSWORD"],
    }
    url = f"{URL}/auth/realms/ctf/protocol/openid-connect/token"
    try:
        with urllib.request.urlopen(url, urllib.parse.urlencode(form).encode(), timeout=15) as r:
            return json.load(r)["access_token"]
    except urllib.error.HTTPError as error:
        raise SystemExit(f"Login failed for {username}: {error.read().decode()}") from error
