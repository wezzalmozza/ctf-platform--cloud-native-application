#!/usr/bin/env bash
# Creates the namespace and the Secret ctf-secrets from .env. Never stored in Git.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
export KUBECONFIG=$HOME/.kube/ctf-k3s.yaml

kubectl create namespace ctf --dry-run=client -o yaml | kubectl apply -f -
kubectl label namespace ctf --overwrite pod-security.kubernetes.io/enforce=restricted
# PUBLIC_URL is Compose's address; the chart has its own.
kubectl -n ctf create secret generic ctf-secrets --dry-run=client -o yaml \
  --from-env-file=<(grep -vE '^(#|PUBLIC_URL=|$)' .env) |
  kubectl apply --server-side -f -
