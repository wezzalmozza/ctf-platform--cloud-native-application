#!/usr/bin/env bash
# Installs Prometheus, Grafana, Loki and Alloy in the namespace "monitoring".
# Safe to run again. To remove everything:
#   kubectl -n monitoring delete prometheus --all   # first: its operator must still run
#   helm -n monitoring uninstall alloy loki prometheus
#   kubectl delete namespace monitoring
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
export KUBECONFIG=${CTF_KUBECONFIG:-$HOME/.kube/ctf-k3s.yaml}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

chart() { # chart NAME URL SHA256
  curl -fsSL --retry 3 -o "$tmp/$1.tgz" "$2"
  echo "$3  $tmp/$1.tgz" | sha256sum -c --quiet -
}
install() { # install NAME [OPTIONS]: chart $tmp/NAME.tgz with deploy/monitoring/NAME-values.yaml
  helm upgrade --install "$1" "$tmp/$1.tgz" --namespace monitoring \
    --values "deploy/monitoring/$1-values.yaml" --wait --timeout 10m "${@:2}" >/dev/null
  echo "$1 ready"
}

echo "== Charts =="
chart prometheus \
  https://github.com/prometheus-community/helm-charts/releases/download/kube-prometheus-stack-96.11.2/kube-prometheus-stack-96.11.2.tgz \
  2637c17f2d4e827d9e8db23377caf38f11139421d29a59ece571fd0bcab11354
chart loki \
  https://github.com/grafana-community/helm-charts/releases/download/loki-22.8.1/loki-22.8.1.tgz \
  ec84f5213fafc61103061a5c214e8b25d04faae8a3efae826234fd80088da26f
chart alloy \
  https://github.com/grafana/helm-charts/releases/download/alloy-1.17.0/alloy-1.17.0.tgz \
  e2af4b49a3daac2ef6710c3ee77ea05bee785aa994964b808648a16a90c0147b

echo "== Namespace and Grafana password =="
kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -
kubectl label namespace monitoring --overwrite pod-security.kubernetes.io/enforce=restricted
if ! kubectl -n monitoring get secret grafana-admin >/dev/null 2>&1; then
  kubectl -n monitoring create secret generic grafana-admin \
    --from-literal=admin-user=admin --from-file=admin-password=<(openssl rand -hex 16 | tr -d '\n')
fi
kubectl -n monitoring create configmap ctf-dashboard --dry-run=client -o yaml \
  --from-file=ctf-platform.json=deploy/monitoring/dashboard.json \
  --from-file=ctf-pods.json=deploy/monitoring/pods-dashboard.json | kubectl apply -f -
kubectl -n monitoring label configmap ctf-dashboard --overwrite grafana_dashboard=1

echo "== Installation (several minutes the first time) =="
# The checksum restarts Grafana when a dashboard has changed.
install prometheus --set-string \
  "grafana.podAnnotations.dashboard=$(cat deploy/monitoring/{dashboard,pods-dashboard}.json | sha256sum | cut -c1-16)"
kubectl apply -f deploy/monitoring/resources.yaml
install loki
install alloy

echo
echo "Monitoring ready. To open Grafana:"
echo "  kubectl -n monitoring port-forward svc/prometheus-grafana 3000:80"
echo "  then http://localhost:3000/d/ctf-platform or http://localhost:3000/d/ctf-pods, user admin, password:"
echo "  kubectl -n monitoring get secret grafana-admin -o jsonpath='{.data.admin-password}' | base64 -d; echo"
