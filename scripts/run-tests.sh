#!/usr/bin/env bash
# Runs every service's unit tests, in parallel. No container needed.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
[ -d .venv ] || python3 -m venv .venv
python=$PWD/.venv/bin/python
services=(common teams challenges submissions scoreboard instances)

for s in "${services[@]}"; do
  (cd "services/$s" && "$python" -m pip install -q --disable-pip-version-check -r requirements-dev.txt)
done

logs=$(mktemp -d)
trap 'rm -rf "$logs"' EXIT
declare -A pids
for s in "${services[@]}"; do
  (cd "services/$s" && "$python" -m pytest -q) >"$logs/$s" 2>&1 &
  pids[$s]=$!
done
status=0
for s in "${services[@]}"; do
  if wait "${pids[$s]}"; then echo "PASS  $s: $(tail -n 1 "$logs/$s")"
  else echo "FAIL  $s"; cat "$logs/$s"; status=1; fi
done
exit $status
