#!/usr/bin/env bash
# Etape 0 - Preparation de la plateforme CTF cloud native
#
# Depot : ctf-platform--cloud-native-application (contient deja README.md et steps.md)
#
# Usage :
#   git clone https://github.com/wezzalmozza/ctf-platform--cloud-native-application.git
#   cd ctf-platform--cloud-native-application
#   bash /chemin/vers/step0-setup.sh
#
# Les fichiers existants (README.md, steps.md...) ne sont JAMAIS modifies.
set -u

echo "== 0. Verification du depot =="
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "  ERREUR : lance le script depuis le dossier du depot clone."
  exit 1
fi
cd "$(git rev-parse --show-toplevel)" || exit 1
echo "  depot : $(basename "$PWD")"

echo "== 1. Verification des outils =="
missing=0
check() {
  if command -v "$1" >/dev/null 2>&1; then
    printf "  OK       %-10s %s\n" "$1" "$($1 $2 2>&1 | head -n1)"
  else
    printf "  MANQUANT %-10s\n" "$1"; missing=1
  fi
}
check git --version
check docker --version
check python3 --version
check node --version
check npm --version
check gitleaks version
if docker compose version >/dev/null 2>&1; then
  echo "  OK       compose    $(docker compose version | head -n1)"
else
  echo "  MANQUANT compose    (plugin docker compose)"; missing=1
fi

echo "== 2. Structure des dossiers =="
for s in teams challenges submissions scoreboard instances; do
  mkdir -p "services/$s"
done
mkdir -p frontend \
         challenges/web-sqli challenges/web-xss challenges/crypto-basic \
         deploy/helm deploy/network-policies deploy/rbac \
         .github/workflows docs
echo "  dossiers crees"

echo "== 3. Fichiers de base (les fichiers existants sont conserves) =="
put() {   # ecrit le fichier seulement s'il n'existe pas deja
  if [ -e "$1" ]; then echo "  conserve  $1"; cat >/dev/null
  else cat > "$1"; echo "  cree      $1"; fi
}

put .gitignore <<'EOF'
.env
.env.*
!.env.example
*.pem
*.key
__pycache__/
*.pyc
.venv/
node_modules/
dist/
.idea/
.vscode/
EOF

put .env.example <<'EOF'
# Copier vers .env (jamais commite)
POSTGRES_USER=ctf
POSTGRES_PASSWORD=change-me
POSTGRES_DB=ctf
RABBITMQ_DEFAULT_USER=ctf
RABBITMQ_DEFAULT_PASS=change-me
# Sert au HMAC des flags. Generer avec : openssl rand -hex 32
FLAG_SECRET=change-me-long-random
EOF

put .gitleaks.toml <<'EOF'
title = "ctf-platform gitleaks"
[extend]
useDefault = true
[allowlist]
description = "Valeurs d'exemple"
regexes = ['''^change-me''']
EOF

# garder les dossiers vides dans git
find . -type d -empty -not -path './.git/*' -exec touch {}/.gitkeep \;

echo "== 4. Hook anti-secrets (Gitleaks) =="
if [ -f .githooks/pre-commit ]; then
  chmod +x .githooks/pre-commit
  git config core.hooksPath .githooks
  echo "  hook active (.githooks/pre-commit)"
else
  echo "  ERREUR : .githooks/pre-commit introuvable"; missing=1
fi

echo "== 5. Etat du depot =="
# Pas de commit automatique : verifier les changements avant de les ajouter.
git status --short

echo
if [ "$missing" -eq 1 ]; then
  echo "Etape 0 incomplete : corrige les points ci-dessus puis relance le script."
  exit 1
fi
echo "Installation terminee. Verifie avec : ./scripts/verify-phase0.sh"
