#!/usr/bin/env bash
# Checks that the cluster really follows Git. Stops the website for a few seconds.
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 1
export KUBECONFIG=$HOME/.kube/ctf-k3s.yaml
failures=0
pass() { printf '  PASS  %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1"; failures=$((failures + 1)); }
same() { if [ "$2" = "$3" ]; then pass "$1"; else fail "$1: expected '$3', got '$2'"; fi; }
app() { kubectl -n argocd get application ctf -o jsonpath="{$1}"; }

echo "== Git and cluster =="
git fetch -q origin refs/heads/deploy || exit 1
tag=$(git show FETCH_HEAD:chart/release.yaml | sed -n 's/^ *tag: "\(.*\)"$/\1/p')
same "synchronized" "$(app .status.sync.status)" Synced
same "healthy" "$(app .status.health.status)" Healthy
same "at the last commit of 'deploy'" "$(app .status.sync.revision)" "$(git rev-parse FETCH_HEAD)"
for service in teams challenges submissions scoreboard instances frontend; do
  image=$(kubectl -n ctf get deployment "$service" -o jsonpath='{.spec.template.spec.containers[0].image}')
  same "$service runs the image built by CI" "${image##*/}" "$service:$tag"
done

echo "== A manual change is undone =="
before=$(kubectl -n ctf get deployment frontend -o jsonpath='{.metadata.generation}')
kubectl -n ctf scale deployment frontend --replicas=0 >/dev/null
for _ in $(seq 30); do
  sleep 2
  read -r generation replicas < <(kubectl -n ctf get deployment frontend \
    -o jsonpath='{.metadata.generation} {.spec.replicas}')
  [ "$replicas" = 1 ] && break
done
if [ "$replicas" = 1 ] && [ "$generation" -ge $((before + 2)) ]; then
  pass "Argo CD restarted the website"
else
  fail "the website is still stopped; restarting it"
  kubectl -n ctf scale deployment frontend --replicas=1 >/dev/null
fi
kubectl -n ctf rollout status deployment frontend --timeout=60s >/dev/null || fail "website not ready"

echo "== Limits =="
managed=$(app '.status.resources[*].kind')
if [[ " $managed " != *" Secret "* ]]; then pass "no Secret comes from Git"
else fail "Argo CD manages a Secret"; fi

echo
if [ "$failures" -eq 0 ]; then echo "GitOps verified."
else echo "GitOps NOT verified, see the FAIL lines above."; exit 1; fi
