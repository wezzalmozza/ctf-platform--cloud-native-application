#!/usr/bin/env bash
# Installs k3s and Helm on this machine. Asks for sudo. Safe to run again.
# Uninstall: sudo /usr/local/bin/k3s-uninstall.sh
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
K3S_VERSION=v1.37.4+k3s1
HELM_VERSION=v3.19.0
HELM_SHA256=a7f81ce08007091b86d8bd696eb4d86b8d0f2e1b9f6c714be62f82f96a594496
export KUBECONFIG=$HOME/.kube/ctf-k3s.yaml
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

echo "== k3s $K3S_VERSION =="
curl -fsSL https://get.k3s.io -o "$tmp/k3s.sh"
# servicelb would publish Traefik on every network interface: disabled.
# nodeport-addresses keeps NodePorts on loopback.
sudo env INSTALL_K3S_VERSION="$K3S_VERSION" sh "$tmp/k3s.sh" server \
  --disable=servicelb \
  --secrets-encryption \
  --write-kubeconfig-mode=600 \
  --kube-proxy-arg=proxy-mode=iptables \
  --kube-proxy-arg=nodeport-addresses=127.0.0.0/8

echo "== kubeconfig: $KUBECONFIG =="
mkdir -p "$HOME/.kube"
(umask 077; sudo cat /etc/rancher/k3s/k3s.yaml >"$KUBECONFIG")

echo "== Helm $HELM_VERSION =="
if [ "$(helm version --template '{{.Version}}' 2>/dev/null)" != "$HELM_VERSION" ]; then
  curl -fsSL "https://get.helm.sh/helm-$HELM_VERSION-linux-amd64.tar.gz" -o "$tmp/helm.tgz"
  echo "$HELM_SHA256  $tmp/helm.tgz" | sha256sum -c -
  tar -xzf "$tmp/helm.tgz" -C "$tmp"
  sudo install -m 0755 "$tmp/linux-amd64/helm" /usr/local/bin/helm
fi

echo "== Waiting for the cluster =="
wait_for() { # wait_for command... : retries for 3 minutes
  for _ in $(seq 90); do "$@" >/dev/null 2>&1 && return; sleep 2; done
  echo "Timed out: $*" >&2; exit 1
}
wait_for kubectl wait --for=condition=Ready node --all --timeout=1s
wait_for kubectl get crd ingressroutes.traefik.io
wait_for kubectl -n kube-system rollout status deployment/traefik --timeout=2s
kubectl apply -f deploy/k3s/traefik-nodeport.yaml
kubectl get nodes

echo
echo "Done. To use kubectl in your terminal:"
echo "  echo 'export KUBECONFIG=$KUBECONFIG' >> ~/.zshrc && source ~/.zshrc"
