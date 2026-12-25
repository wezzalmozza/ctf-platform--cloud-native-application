#!/usr/bin/env bash
# Installs pinned CI tools after checking their SHA-256.
# Usage: ci-tools.sh DIRECTORY gitleaks|kubeconform|trivy|helm...
# To update one: change its version and copy the checksum from its release page.
set -euo pipefail
github=https://github.com
bin=$(mkdir -p "$1" && cd "$1" && pwd); shift

install_tool() { # install_tool NAME URL SHA256 [PATH IN ARCHIVE]
  local tmp; tmp=$(mktemp -d)
  curl -fsSL --retry 3 "$2" -o "$tmp/archive"
  echo "$3  $tmp/archive" | sha256sum -c --quiet -
  tar -xzf "$tmp/archive" -C "$tmp"
  install -m 0755 "$tmp/${4:-$1}" "$bin/$1"
  rm -rf "$tmp"
  echo "$1 installed"
}

for tool in "$@"; do
  case $tool in
    gitleaks) install_tool gitleaks \
      $github/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz \
      551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb ;;
    kubeconform) install_tool kubeconform \
      $github/yannh/kubeconform/releases/download/v0.8.0/kubeconform-linux-amd64.tar.gz \
      9bc2bffbf71f261128533edaf912153948b7ff238f9a531ae6d34466ec287883 ;;
    trivy) install_tool trivy \
      $github/aquasecurity/trivy/releases/download/v0.77.0/trivy_0.77.0_Linux-64bit.tar.gz \
      c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6 ;;
    helm) install_tool helm \
      https://get.helm.sh/helm-v3.19.0-linux-amd64.tar.gz \
      a7f81ce08007091b86d8bd696eb4d86b8d0f2e1b9f6c714be62f82f96a594496 linux-amd64/helm ;;
    *) echo "Unknown tool: $tool" >&2; exit 1 ;;
  esac
done
