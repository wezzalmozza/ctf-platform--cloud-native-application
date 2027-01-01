#!/usr/bin/env python3
"""Adds the challenges of catalog.py to the catalog. Safe to run again."""

from catalog import CHALLENGES
from ctf_dev import login, request

token = login("ctfadmin")
for challenge in CHALLENGES:
    status, body, _ = request("POST", "/api/challenges", token, challenge)
    result = {201: "created", 409: "already there"}.get(status, f"ERROR {status}: {body}")
    print(f"{challenge['slug']}: {result}")
    if status not in (201, 409):
        raise SystemExit(1)
