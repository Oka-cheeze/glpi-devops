#!/bin/sh
# Genere config.js a partir des variables d'environnement du conteneur.
# On retire guillemets et antislash pour eviter toute injection dans le JavaScript.
clean() { printf '%s' "$1" | tr -d "\"'\\\\"; }
cat > /usr/share/nginx/html/config.js <<JS
window.GLPI_CONFIG = {
  url:   "$(clean "${GLPI_PUBLIC_URL:-https://localhost:8443}")",
  token: "$(clean "${APP_TOKEN:-}")",
  user:  "$(clean "${GLPI_USER:-glpi}")",
  pass:  "$(clean "${GLPI_PASS:-glpi}")"
};
JS
echo "[DASHBOARD] config.js genere"
