#!/usr/bin/env bash
# Checks the running Compose stack: isolation, hardening, then the end-to-end test.
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 1
failures=0
pass() { printf '  PASS  %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1"; failures=$((failures + 1)); }

echo "== Database isolation =="
connect() { # connect SERVICE DATABASE: log in with that service's password
  docker compose exec -T postgres sh -c \
    "PGPASSWORD=\$${1^^}_DB_PASSWORD psql -h postgres -U $1_user -d $2_db -tAc 'SELECT 1'" 2>&1
}
databases=(teams challenges submissions keycloak)
for user in "${databases[@]}"; do
  for db in "${databases[@]}"; do
    out=$(connect "$user" "$db")
    if [ "$user" = "$db" ]; then
      if [ "$out" = 1 ]; then pass "${user}_user connects to ${db}_db"
      else fail "${user}_user cannot connect to ${db}_db: $out"; fi
    elif [[ $out == *"permission denied for database"* ]]; then
      pass "${user}_user is refused by ${db}_db"
    else
      fail "${user}_user on ${db}_db, expected a refusal, got: $out"
    fi
  done
done

echo "== Containers =="
for service in teams challenges submissions scoreboard frontend; do
  uid=$(docker compose exec -T "$service" id -u)
  if [ -n "$uid" ] && [ "$uid" != 0 ]; then pass "$service runs as uid $uid"
  else fail "$service runs as root or is not running"; fi
  # Captured, not piped to grep: touch must fail, and pipefail would report that failure.
  out=$(docker compose exec -T "$service" touch /x 2>&1)
  if [[ $out == *"Read-only file system"* ]]; then pass "$service has a read-only filesystem"
  else fail "$service filesystem, expected a read-only error, got: $out"; fi
done
# "80/tcp" alone is only declared by the image; "address:port->" is really published.
published=$(docker compose ps --format '{{.Ports}}' | grep -oE '[^ ,]+->[^ ,]+')
if [ "$published" = "127.0.0.1:8000->8000/tcp" ]; then
  pass "only Traefik is published, on 127.0.0.1"
else fail "unexpected published ports: $published"; fi

python3 -B scripts/smoke-test.py || failures=$((failures + 1))

echo
if [ "$failures" -eq 0 ]; then echo "Stack verified."
else echo "Stack NOT verified, see the FAIL lines above."; exit 1; fi
