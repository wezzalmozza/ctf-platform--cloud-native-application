#!/usr/bin/env python3
"""End-to-end test of the running platform, through Traefik like a real user.

Uses the test accounts and a temporary challenge, deactivated at the end. The
points it earns stay on the test teams' score.
"""

import base64
import hashlib
import hmac
import http.client
import os
import sys
import time
import urllib.parse

from ctf_dev import ENV, URL, login, request

failures = 0


def check(label: str, got, expected) -> None:
    global failures
    if got == expected:
        print(f"  PASS  {label}")
    else:
        failures += 1
        print(f"  FAIL  {label}: expected {expected!r}, got {got!r}")


def status(*args, **kwargs) -> int:
    return request(*args, **kwargs)[0]


def flag_for(team_id: int, challenge_id: int) -> str:
    message = f"{team_id}:{challenge_id}".encode()
    digest = hmac.new(ENV["FLAG_SECRET"].encode(), message, hashlib.sha256).hexdigest()
    return f"CTF{{{digest[:32]}}}"


def team_id(token: str, name: str) -> int:
    code, body, _ = request("GET", "/api/teams/me", token)
    if code == 404:
        code, body, _ = request("POST", "/api/teams", token, {"name": name})
    if code not in (200, 201):
        raise SystemExit(f"Cannot get a team for {name}: {code} {body}")
    return body["id"]


def score(team: int) -> int:
    ranking = request("GET", "/api/scoreboard")[1]
    return next((row["points"] for row in ranking if row["team_id"] == team), 0)


print("== Access control ==")
check("frontend is served", status("GET", "/"), 200)
check("API refuses anonymous users", status("GET", "/api/challenges"), 401)
check("API refuses an invalid token", status("GET", "/api/challenges", "abc.def.ghi"), 401)
player1, player2, admin = login("player1"), login("player2"), login("ctfadmin")
check("player can list challenges", status("GET", "/api/challenges", player1), 200)
new = {
    "title": f"Smoke test {time.time_ns()}",
    "category": "misc",
    "difficulty": "easy",
    "description": "Temporary",
    "points": 10,
}
check("player cannot create a challenge", status("POST", "/api/challenges", player1, new), 403)
code, challenge, _ = request("POST", "/api/challenges", admin, new)
check("admin can create a challenge", code, 201)
if code != 201:
    raise SystemExit(1)

print("== Flags ==")
team1, team2 = team_id(player1, "Smoke One"), team_id(player2, "Smoke Two")
before = score(team1)


def submit(flag: str):
    body = {"challenge_id": challenge["id"], "flag": flag}
    return request("POST", "/api/submissions", player1, body)


code, body, headers = submit("CTF{wrong}")
if code == 429:  # left over from a previous run
    wait = int(headers["Retry-After"]) + 1
    print(f"  ...   rate limited by a previous run, waiting {wait}s")
    time.sleep(wait)
    code, body, _ = submit("CTF{wrong}")
check("wrong flag refused", (code, body), (200, {"correct": False, "points": 0}))
check("another team's flag refused", submit(flag_for(team2, challenge["id"]))[1]["correct"], False)
right = flag_for(team1, challenge["id"])
check("correct flag accepted", submit(right)[1], {"correct": True, "points": 10})
check("second time refused", submit(right)[0], 409)
submit("CTF{wrong}")
check("sixth attempt in a minute refused", submit("CTF{wrong}")[0], 429)

print("== Scoreboard ==")
deadline = time.time() + 15
while score(team1) == before and time.time() < deadline:
    time.sleep(0.5)
check("points arrive through RabbitMQ", score(team1), before + 10)
address = urllib.parse.urlsplit(URL)
socket = http.client.HTTPConnection(address.hostname, address.port or 80, timeout=5)
upgrade = {
    "Connection": "Upgrade",
    "Upgrade": "websocket",
    "Sec-WebSocket-Version": "13",
    "Sec-WebSocket-Key": base64.b64encode(os.urandom(16)).decode(),
}
socket.request("GET", "/api/ws/scoreboard", headers=upgrade)
check("WebSocket opens", socket.getresponse().status, 101)
socket.close()

path = f"/api/challenges/{challenge['id']}"
check("admin can hide a challenge", status("PATCH", path, admin, {"active": False}), 200)
check("hidden challenge is invisible", status("GET", path, player1), 404)

print(f"\n{failures} check(s) failed." if failures else "\nPlatform verified.")
sys.exit(1 if failures else 0)
