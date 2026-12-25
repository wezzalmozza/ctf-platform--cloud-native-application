#!/usr/bin/env bash
# Builds the images, loads them into k3s and deploys the Helm chart.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
export KUBECONFIG=$HOME/.kube/ctf-k3s.yaml
registry=ctf-platform
# A new tag each time, otherwise Kubernetes would keep the old pods.
tag=dev-$(date +%Y%m%d%H%M%S)

echo "== Build ($tag) =="
./scripts/build-images.sh "$registry" "$tag"
images=()
for i in teams challenges submissions scoreboard instances frontend \
         challenge-web-sqli challenge-web-xss challenge-crypto-basic; do
  images+=("$registry/$i:$tag")
done

echo "== Load into k3s (sudo) =="
sudo -v
docker save "${images[@]}" | sudo "$(command -v k3s)" ctr images import -

echo "== Namespace and secrets =="
kubectl create namespace ctf --dry-run=client -o yaml | kubectl apply -f -
kubectl label namespace ctf --overwrite pod-security.kubernetes.io/enforce=restricted
# PUBLIC_URL is Compose's address; the chart has its own.
kubectl -n ctf create secret generic ctf-secrets --dry-run=client -o yaml \
  --from-env-file=<(grep -vE '^(#|PUBLIC_URL=|$)' .env) |
  kubectl apply --server-side -f -

echo "== Helm (a few minutes the first time) =="
helm upgrade --install ctf deploy/helm/ctf-platform --namespace ctf \
  --set image.registry="$registry" --set image.tag="$tag" --wait --timeout 10m
kubectl -n ctf get pods

echo
echo "Platform ready: http://ctf.localhost:30080"
