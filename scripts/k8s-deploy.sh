#!/usr/bin/env bash
# Builds the images, loads them into k3s and deploys the Helm chart.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
export KUBECONFIG=$HOME/.kube/ctf-k3s.yaml
if kubectl -n argocd get application ctf >/dev/null 2>&1; then
  echo "Argo CD manages the platform and would undo this deployment: push to main instead." >&2
  echo "To deploy by hand again: kubectl -n argocd delete application ctf" >&2
  exit 1
fi
registry=ctf-platform
# A new tag each time, otherwise Kubernetes would keep the old pods.
tag=dev-$(date +%Y%m%d%H%M%S)

echo "== Build ($tag) =="
./scripts/build-images.sh "$registry" "$tag"
images=()
for i in teams challenges submissions scoreboard instances frontend \
         challenge-web-sqli challenge-web-xss challenge-crypto-basic challenge-kit; do
  images+=("$registry/$i:$tag")
done

echo "== Load into k3s (sudo) =="
sudo -v
docker save "${images[@]}" | sudo "$(command -v k3s)" ctr images import -

echo "== Namespace and secrets =="
./scripts/k8s-secrets.sh

echo "== Helm (a few minutes the first time) =="
helm upgrade --install ctf deploy/helm/ctf-platform --namespace ctf \
  --set image.registry="$registry" --set image.tag="$tag" --wait --timeout 10m
kubectl -n ctf get pods

echo
echo "Platform ready: http://ctf.localhost:30080"
