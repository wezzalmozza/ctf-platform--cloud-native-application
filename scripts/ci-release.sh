#!/usr/bin/env bash
# Publishes the current commit to the branch "deploy", which Argo CD follows.
# The branch holds only the chart and the image tag; its history is the list of
# deployments. Run by CI once the images are published.
# Usage: ci-release.sh IMAGE_REGISTRY
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
registry=$1
chart=deploy/helm/ctf-platform
sha=$(git rev-parse HEAD)

parent=()
if [ -n "$(git ls-remote --heads origin refs/heads/deploy)" ]; then
  git fetch -q origin refs/heads/deploy
  previous=$(git rev-parse FETCH_HEAD)
  parent=(-p "$previous")
  released=$(git show "$previous:chart/release.yaml" | sed -n 's/^ *tag: "\(.*\)"$/\1/p')
  if git cat-file -e "$released^{commit}" 2>/dev/null; then
    # An old run started again must not replace a newer version.
    if git merge-base --is-ancestor "$sha" "$released"; then
      echo "Already deployed: $released"; exit 0
    fi
    # Documentation or CI changes do not restart the platform.
    if git diff --quiet "$released" "$sha" -- services frontend challenges "$chart"; then
      echo "Nothing to deploy since $released"; exit 0
    fi
  fi
fi

# The commit is built in a temporary index: the working directory is not touched.
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export GIT_INDEX_FILE=$tmp/index
git read-tree --prefix=chart/ "HEAD:$chart"
values=$(printf 'image:\n  registry: %s\n  tag: "%s"\n' "$registry" "$sha" | git hash-object -w --stdin)
git update-index --add --cacheinfo "100644,$values,chart/release.yaml"
commit=$(git commit-tree "$(git write-tree)" "${parent[@]}" -m "deploy: $sha")
# Not forced: refused if someone else moved the branch meanwhile.
git push origin "$commit:refs/heads/deploy"
