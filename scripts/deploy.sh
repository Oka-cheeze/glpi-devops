#!/bin/bash
# ============================================================
#  Deploiement complet (Linux / macOS / Git Bash)
#  Usage : bash scripts/deploy.sh
#  Ne supprime JAMAIS les volumes (donnees GLPI preservees).
# ============================================================
set -euo pipefail
cd "$(dirname "$0")/.."

[ -f .env ] || { cp .env.example .env; echo "[!!] .env cree depuis .env.example : editez les mots de passe puis relancez."; exit 1; }
[ -f ssl/glpi.crt ] || bash scripts/generate_ssl.sh

docker compose config -q
docker compose up -d --build
docker compose ps

cat <<MSG

  GLPI HTTPS : https://localhost:8443   (HTTP : http://localhost:8080)
  Dashboard  : http://localhost:3000
  Netdata    : http://localhost:19999
  BDD (assistant GLPI) : serveur "mariadb" - identifiants du fichier .env
MSG
