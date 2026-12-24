#!/usr/bin/env bash
# Checks that Phase 0 really works. Never modifies this repository:
# the hook is tested in a temporary repository that is deleted on exit.
# Exit code: 0 if everything passes, 1 otherwise.
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 1
root=$PWD
failures=0
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

pass() { printf '  PASS  %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1"; failures=$((failures + 1)); }
run()  { # run "label" command...
  local label=$1; shift
  if "$@" >"$tmp/out" 2>&1; then pass "$label"
  else fail "$label"; tail -n 3 "$tmp/out" | sed 's/^/          /'; fi
}

echo "== Tools =="
for tool in git docker python3 node npm gitleaks; do
  if command -v "$tool" >/dev/null 2>&1; then pass "$tool: $(command -v "$tool")"
  else fail "$tool is missing"; fi
done
run "python >= 3.12" python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))'
run "python venv module" python3 -c 'import venv, ensurepip'
run "node >= 20" node -e 'process.exit(+process.versions.node.split(".")[0] >= 20 ? 0 : 1)'

echo "== Docker =="
run "daemon reachable without sudo" docker info
run "compose v2 plugin" docker compose version
run "container runs (hello-world)" docker run --rm hello-world

echo "== Repository =="
run ".env is ignored" git check-ignore -q --no-index .env
run ".env.local is ignored" git check-ignore -q --no-index .env.local
if git check-ignore -q --no-index .env.example; then fail ".env.example must not be ignored"
else pass ".env.example can be committed"; fi
if [ "$(git config core.hooksPath)" = ".githooks" ]; then pass "core.hooksPath = .githooks"
else fail "hook not enabled: git config core.hooksPath .githooks"; fi
if [ -x .githooks/pre-commit ]; then pass "hook is executable"
else fail "hook is not executable: chmod +x .githooks/pre-commit"; fi

echo "== Secret detection =="
if command -v gitleaks >/dev/null 2>&1; then
  if gitleaks git --help >/dev/null 2>&1; then
    run "full git history is clean" gitleaks git --config .gitleaks.toml --redact --no-banner .
  else
    run "full git history is clean" gitleaks detect --config .gitleaks.toml --redact --no-banner
  fi

  sandbox=$tmp/repo
  git init -q "$sandbox"
  mkdir "$sandbox/.githooks"
  cp "$root/.githooks/pre-commit" "$sandbox/.githooks/"
  cp "$root/.gitleaks.toml" "$root/.env.example" "$sandbox/"
  cd "$sandbox" || exit 1
  git config core.hooksPath .githooks
  git config user.name test
  git config user.email test@example.invalid
  git config commit.gpgsign false

  git add -A
  run "hook accepts a clean commit" git commit -m clean

  # Random fake token, built at runtime so no token is stored in this file.
  token="ghp_$(python3 -c 'import secrets; print(secrets.token_hex(18))')"
  for file in config.txt .env.example; do
    printf 'token=%s\n' "$token" >>"$file"
    git add "$file"
    if git commit -m leak >"$tmp/out" 2>&1; then
      fail "hook let a fake token through in $file"
    elif grep -q 'leaks found' "$tmp/out"; then
      pass "hook blocks a fake token in $file"
    else
      fail "hook refused $file, but not because of a detected leak"
      tail -n 3 "$tmp/out" | sed 's/^/          /'
    fi
    git reset -q --hard
  done
else
  fail "gitleaks is missing, detection not tested"
fi

echo
if [ "$failures" -eq 0 ]; then echo "Phase 0 verified."
else echo "$failures check(s) failed."; exit 1; fi
