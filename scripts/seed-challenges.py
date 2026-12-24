#!/usr/bin/env python3
"""Adds the three initial challenges to the catalog. Safe to run again."""

from ctf_dev import login, request

CHALLENGES = [
    {
        "title": "Login Bypass",
        "slug": "web-sqli",
        "category": "web",
        "difficulty": "easy",
        "points": 100,
        "description": "This login form trusts its visitors a little too much. Log in as admin.",
    },
    {
        "title": "Reflections",
        "slug": "web-xss",
        "category": "web",
        "difficulty": "medium",
        "points": 200,
        "description": "The admin opens every link you send. Steal the admin's cookie.",
    },
    {
        "title": "Weak Cipher",
        "slug": "crypto-basic",
        "category": "crypto",
        "difficulty": "easy",
        "points": 100,
        "description": "A short repeating key protects this message. Recover the flag.",
    },
]

token = login("ctfadmin")
for challenge in CHALLENGES:
    status, body, _ = request("POST", "/api/challenges", token, challenge)
    result = {201: "created", 409: "already there"}.get(status, f"ERROR {status}: {body}")
    print(f"{challenge['slug']}: {result}")
    if status not in (201, 409):
        raise SystemExit(1)
