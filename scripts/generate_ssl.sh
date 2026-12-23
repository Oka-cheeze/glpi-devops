#!/bin/bash
# ============================================================
#  Generation d'un certificat SSL auto-signe pour GLPI
#  Usage : bash scripts/generate_ssl.sh [IP_SERVEUR]
#  Le dossier ssl/ est ignore par git (cle privee !)
# ============================================================
set -euo pipefail
cd "$(dirname "$0")/.."

IP="${1:-127.0.0.1}"
# Validation basique de l'entree (evite l'injection dans -addext)
[[ "$IP" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] || { echo "[KO] IP invalide : $IP"; exit 1; }

mkdir -p ssl
openssl req -x509 -nodes -days 3650 -newkey rsa:2048 \
    -keyout ssl/glpi.key -out ssl/glpi.crt \
    -subj "/C=FR/O=BTS-SIO/CN=glpi.local" \
    -addext "subjectAltName=IP:127.0.0.1,IP:${IP},DNS:glpi.local,DNS:localhost" 2>/dev/null
chmod 600 ssl/glpi.key
echo "[OK] Certificat genere : ssl/glpi.crt + ssl/glpi.key (valable 10 ans)"
