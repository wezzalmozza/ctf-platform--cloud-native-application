#!/usr/bin/env bash
# Creates .env from .env.example, replacing each change-me with a random secret.
# If .env exists, only adds the variables it lacks; existing values are kept.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
umask 077   # .env readable by its owner only
python3 - <<'PY'
import os, secrets

def variables(path):
    with open(path) as f:
        lines = [line.strip() for line in f]
    return dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))

existing = variables(".env") if os.path.exists(".env") else {}
missing = {k: v for k, v in variables(".env.example").items() if k not in existing}
with open(".env", "a") as f:
    for name, value in missing.items():
        f.write(f"{name}={secrets.token_hex(32) if value == 'change-me' else value}\n")
print(f".env: {len(missing)} variable(s) added, {len(existing)} kept")
PY
