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
FLAG_SECRET=change-me-long-random   # sert au HMAC des flags
EOF

put .gitleaks.toml <<'EOF'
title = "ctf-platform gitleaks"
[extend]
useDefault = true
[allowlist]
description = "Fichiers d'exemple"
paths = ['''\.env\.example$''']
EOF

# garder les dossiers vides dans git
find . -type d -empty -not -path './.git/*' -exec touch {}/.gitkeep \;

echo "== 4. Hook anti-secrets (Gitleaks) =="
HOOKS="$(git rev-parse --git-path hooks)"
mkdir -p "$HOOKS"
if [ -e "$HOOKS/pre-commit" ]; then
  echo "  hook pre-commit deja present : conserve"
else
  cat > "$HOOKS/pre-commit" <<'EOF'
#!/usr/bin/env bash
if command -v gitleaks >/dev/null 2>&1; then
  gitleaks protect --staged --config .gitleaks.toml --redact || {
    echo "Commit bloque : secret detecte"; exit 1; }
else
  echo "gitleaks absent : verification des secrets ignoree"
fi
EOF
  chmod +x "$HOOKS/pre-commit"
  echo "  hook installe"
fi

echo "== 5. Commit local =="
git add -A
if git diff --cached --quiet; then
  echo "  rien a commiter"
else
  git commit -q -m "chore: structure initiale (etape 0)" && echo "  commit cree (a pousser avec : git push)"
fi

echo
if [ "$missing" -eq 1 ]; then
  echo "Des outils manquent : installe-les puis relance le script (il est relancable sans risque)."
else
  echo "Etape 0 terminee. Fais : git push"
fi
