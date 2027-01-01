#!/usr/bin/env bash
# Builds every image. Usage: build-images.sh [registry] [tag]
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
registry=${1:-ctf-platform}
tag=${2:-dev}

for s in teams challenges submissions scoreboard instances; do
  docker build -q -t "$registry/$s:$tag" -f "services/$s/Dockerfile" services
done
docker build -q -t "$registry/frontend:$tag" frontend
for c in web-sqli web-xss crypto-basic kit; do
  docker build -q -t "$registry/challenge-$c:$tag" "challenges/$c"
done
