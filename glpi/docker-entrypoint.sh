#!/bin/bash
set -e
echo "[GLPI] Démarrage du conteneur GLPI..."
echo "[GLPI] Attente de MariaDB..."
MAX=30
COUNT=0
until php8.2 -r "\$conn = @mysqli_connect('${GLPI_DB_HOST}','${GLPI_DB_USER}','${GLPI_DB_PASS}','${GLPI_DB_NAME}'); exit(\$conn ? 0 : 1);" 2>/dev/null; do
    COUNT=$((COUNT + 1))
    [ "$COUNT" -ge "$MAX" ] && { echo "[GLPI] Timeout MariaDB"; exit 1; }
    echo "[GLPI] MariaDB pas encore pret... ($COUNT/$MAX)"
    sleep 2
done
echo "[GLPI] MariaDB pret !"
chown -R www-data:www-data /var/www/html/glpi /var/lib/glpi /var/log/glpi /etc/glpi 2>/dev/null || true
if [ -f "/var/www/html/glpi/install/install.php" ]; then
    echo "[GLPI] Fichier install.php present - installation via navigateur requise"
fi
echo "[GLPI] Démarrage Apache..."
exec apache2ctl -D FOREGROUND
