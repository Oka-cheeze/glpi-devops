#!/bin/bash
# Boucle principale du conteneur monitoring :
#   1. controles systeme (monitoring.sh)
#   2. alarmes Netdata -> tickets GLPI (netdata_alarms.py)
#   3. rapport PDF hebdomadaire par email (rapport_glpi.py)
INTERVAL="${CHECK_INTERVAL:-120}"
REPORT_DAY="${REPORT_DAY:-1}"
REPORT_HOUR="${REPORT_HOUR:-8}"
REPORT_MARK="/var/run/monitoring_glpi/last_report"

echo "[MONITORING] Demarrage - GLPI : ${GLPI_URL} - intervalle : ${INTERVAL}s"
mkdir -p /var/run/monitoring_glpi

echo "[MONITORING] Attente de GLPI..."
MAX=30; COUNT=0
until curl -sk -o /dev/null --connect-timeout 3 "${GLPI_URL}/"; do
    COUNT=$((COUNT + 1))
    if [ "$COUNT" -ge "$MAX" ]; then echo "[MONITORING] Timeout - demarrage quand meme"; break; fi
    echo "[MONITORING] GLPI pas encore pret... ($COUNT/$MAX)"
    sleep 5
done

rapport_hebdo() {
    # Envoi une seule fois par jour, au jour et a l'heure configures
    [ -n "${GMAIL_PASS:-}" ] || return 0
    local today now_day now_hour
    today=$(date +%F); now_day=$(date +%u); now_hour=$(date +%-H)
    [ "$now_day" = "$REPORT_DAY" ] && [ "$now_hour" = "$REPORT_HOUR" ] || return 0
    [ "$(cat "$REPORT_MARK" 2>/dev/null)" = "$today" ] && return 0
    echo "[MONITORING] Envoi du rapport hebdomadaire..."
    python3 /usr/local/bin/rapport_glpi.py && echo "$today" > "$REPORT_MARK"
}

while true; do
    bash /usr/local/bin/monitoring.sh
    python3 /usr/local/bin/netdata_alarms.py
    rapport_hebdo
    echo "[MONITORING] Prochain check dans ${INTERVAL} secondes..."
    sleep "$INTERVAL"
done
