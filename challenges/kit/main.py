"""Starts one challenge of the kit, named by the CHALLENGE variable: <category>-<name>."""

import importlib
import os

from ctfweb import serve

CATEGORIES = {"web", "crypto", "osint", "forensics", "pwn", "reverse"}

category, _, name = os.environ["CHALLENGE"].partition("-")
if category not in CATEGORIES:
    raise SystemExit(f"Unknown category: {category}")
serve(importlib.import_module(category).CHALLENGES[name]())
