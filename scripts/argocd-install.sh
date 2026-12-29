#!/usr/bin/env bash
# Installs Argo CD, then gives it the platform to manage. Safe to run again.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
export KUBECONFIG=$HOME/.kube/ctf-k3s.yaml
CHART_VERSION=10.20.14 # Argo CD v3.6.7
CHART_SHA256=7968492da54e6185dfcdb87d51b15cea29b8a07025e263111d20bc77a2e5fb43
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

if [ -z "$(git ls-remote --heads origin refs/heads/deploy)" ]; then
  echo "The branch 'deploy' does not exist yet: push to main and wait for CI." >&2; exit 1
fi

echo "== Secrets =="
./scripts/k8s-secrets.sh

echo "== Argo CD (a few minutes the first time) =="
curl -fsSL --retry 3 -o "$tmp/argo-cd.tgz" \
  "https://github.com/argoproj/argo-helm/releases/download/argo-cd-$CHART_VERSION/argo-cd-$CHART_VERSION.tgz"
echo "$CHART_SHA256  $tmp/argo-cd.tgz" | sha256sum -c --quiet -
helm upgrade --install argocd "$tmp/argo-cd.tgz" --namespace argocd --create-namespace \
  --values deploy/argocd/values.yaml --wait --timeout 10m

echo "== Application =="
kubectl apply -f deploy/argocd/application.yaml
kubectl -n argocd wait application/ctf --for=jsonpath='{.status.sync.status}'=Synced --timeout=5m
kubectl -n argocd wait application/ctf --for=jsonpath='{.status.health.status}'=Healthy --timeout=10m

echo
echo "Platform ready: http://ctf.localhost:30080"
echo "Argo CD: kubectl -n argocd port-forward svc/argocd-server 8443:443"
echo "  then https://localhost:8443, user admin, password:"
echo "  kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d"
