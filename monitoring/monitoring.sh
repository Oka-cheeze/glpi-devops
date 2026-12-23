#!/bin/bash
# ============================================================
#  Monitoring GLPI - Version finale Docker
#  Surveillance : CPU, RAM, Disque, GLPI, MariaDB, Reseau
#  Alertes : Tickets GLPI automatiques via API REST
# ============================================================
GLPI_URL="${GLPI_URL:-https://glpi}"
GLPI_USER="${GLPI_USER:-glpi}"
GLPI_PASS="${GLPI_PASS:-glpi}"
APP_TOKEN="${APP_TOKEN:-}"
SEUIL_CPU="${SEUIL_CPU:-80}"
SEUIL_RAM="${SEUIL_RAM:-85}"
SEUIL_DISQUE="${SEUIL_DISQUE:-90}"
LOCK_DIR="/var/run/monitoring_glpi"
LOG_FILE="/var/log/monitoring/monitoring.log"

mkdir -p "$LOCK_DIR" "$(dirname $LOG_FILE)"
DATE=$(date '+%Y-%m-%d %H:%M:%S')
GREEN='\033[0;32m'; RED='\033[0;31m'; YELLOW='\033[1;33m'; BLUE='\033[0;34m'; NC='\033[0m'

log_msg() { echo "[$DATE] $1" | tee -a "$LOG_FILE"; }
ok()   { echo -e "${GREEN}[OK]${NC} $1";  log_msg "[OK] $1"; }
warn() { echo -e "${YELLOW}[!!]${NC} $1"; log_msg "[ALERTE] $1"; }
err()  { echo -e "${RED}[KO]${NC} $1";    log_msg "[ERREUR] $1"; }
info() { echo -e "${BLUE}[--]${NC} $1";   log_msg "[INFO] $1"; }

echo ""
echo "=================================================="
echo "  Monitoring GLPI Docker - $(date '+%d/%m/%Y %H:%M:%S')"
echo "=================================================="

creer_ticket() {
    local TITRE="$1"
    local DESC="$2"
    local URGENCE="$3"
    local LOCK_KEY="$4"

    LOCK_FILE="${LOCK_DIR}/${LOCK_KEY}.lock"
    if [ -f "$LOCK_FILE" ]; then
        DIFF=$(( $(date +%s) - $(cat "$LOCK_FILE") ))
        [ "$DIFF" -lt 1800 ] && { info "Ticket deja cree il y a $((DIFF/60))min : $TITRE"; return; }
    fi

    [ -z "$APP_TOKEN" ] && { err "APP_TOKEN non configure"; return; }

    SESSION=$(curl -sk "${GLPI_URL}/apirest.php/initSession" \
        -H "App-Token: ${APP_TOKEN}" \
        -u "${GLPI_USER}:${GLPI_PASS}" \
        | grep -o '"session_token":"[^"]*"' | sed 's/"session_token":"//;s/"//')

    [ -z "$SESSION" ] && { err "Connexion API GLPI impossible"; return; }

    RESULT=$(curl -sk -X POST "${GLPI_URL}/apirest.php/Ticket" \
        -H "Content-Type: application/json" \
        -H "Session-Token: ${SESSION}" \
        -H "App-Token: ${APP_TOKEN}" \
        -d "{\"input\":{\"name\":\"[MONITORING] ${TITRE}\",\"content\":\"${DESC}\",\"urgency\":${URGENCE},\"impact\":${URGENCE},\"priority\":${URGENCE},\"type\":1,\"status\":1}}")

    TICKET_ID=$(echo "$RESULT" | grep -o '"id":[0-9]*' | head -1 | sed 's/"id"://')
    if [ -n "$TICKET_ID" ] && [ "$TICKET_ID" != "null" ]; then
        warn "TICKET #${TICKET_ID} cree : $TITRE"
        date +%s > "$LOCK_FILE"
    else
        err "Echec ticket : $TITRE | $RESULT"
    fi

    curl -sk "${GLPI_URL}/apirest.php/killSession" \
        -H "Session-Token: ${SESSION}" \
        -H "App-Token: ${APP_TOKEN}" > /dev/null 2>&1
}

# ── CPU ────────────────────────────────────────────────
info "Verification CPU..."
CPU_IDLE=$(vmstat 1 1 | tail -1 | awk '{print $15}' | tr -d ' ')
CPU_IDLE=${CPU_IDLE:-0}
CPU_USE=$((100 - CPU_IDLE))
if [ "$CPU_USE" -ge "$SEUIL_CPU" ]; then
    err "CPU eleve : ${CPU_USE}%"
    creer_ticket "CPU critique : ${CPU_USE}%" "CPU a ${CPU_USE}% (seuil: ${SEUIL_CPU}%)" "4" "cpu_high"
else
    ok "CPU : ${CPU_USE}%"
fi

# ── RAM ────────────────────────────────────────────────
info "Verification RAM..."
RAM_TOTAL=$(free -m | awk '/^Mem:/{print $2}')
RAM_USED=$(free -m  | awk '/^Mem:/{print $3}')
RAM_PCT=$(( (RAM_USED * 100) / RAM_TOTAL ))
if [ "$RAM_PCT" -ge "$SEUIL_RAM" ]; then
    err "RAM elevee : ${RAM_PCT}%"
    creer_ticket "RAM critique : ${RAM_PCT}%" "RAM: ${RAM_USED}MB / ${RAM_TOTAL}MB (${RAM_PCT}%)" "4" "ram_high"
else
    ok "RAM : ${RAM_PCT}% (${RAM_USED}MB / ${RAM_TOTAL}MB)"
fi

# ── DISQUE ─────────────────────────────────────────────
info "Verification disque..."
while IFS= read -r line; do
    PCT=$(echo "$line"   | awk '{print $5}' | tr -d '%')
    MOUNT=$(echo "$line" | awk '{print $6}')
    USED=$(echo "$line"  | awk '{print $3}')
    TOTAL=$(echo "$line" | awk '{print $2}')
    if [ "$PCT" -ge "$SEUIL_DISQUE" ]; then
        err "Disque $MOUNT : ${PCT}%"
        creer_ticket "Disque $MOUNT critique : ${PCT}%" "Disque: ${USED} / ${TOTAL} (${PCT}%)" "5" "disk_${MOUNT//\//_}"
    else
        ok "Disque $MOUNT : ${PCT}% (${USED} / ${TOTAL})"
    fi
done < <(df -h | grep -E '^(/dev/|overlay)' | awk '{print $1,$2,$3,$4,$5,$6}')

# ── GLPI ───────────────────────────────────────────────
info "Verification disponibilite GLPI..."
HTTP_CODE=$(curl -sk -o /dev/null -w "%{http_code}" -L --connect-timeout 5 "${GLPI_URL}/" 2>/dev/null)
if [ "$HTTP_CODE" = "200" ] || [ "$HTTP_CODE" = "302" ]; then
    ok "GLPI accessible (HTTP $HTTP_CODE)"
else
    err "GLPI inaccessible (HTTP $HTTP_CODE)"
    creer_ticket "GLPI inaccessible" "GLPI ne repond pas (HTTP: $HTTP_CODE)" "5" "glpi_down"
fi

# ── MARIADB ────────────────────────────────────────────
info "Verification MariaDB..."
if (echo > /dev/tcp/mariadb/3306) 2>/dev/null; then
    ok "MariaDB accessible"
else
    err "MariaDB inaccessible !"
    creer_ticket "MariaDB inaccessible" "MariaDB ne repond pas sur le port 3306" "5" "mariadb_down"
fi

# ── RESEAU ─────────────────────────────────────────────
info "Verification reseau..."
for HOST in "8.8.8.8" "1.1.1.1"; do
    if ping -c 2 -W 3 "$HOST" > /dev/null 2>&1; then
        LATENCE=$(ping -c 2 "$HOST" 2>/dev/null | tail -1 | awk -F'/' '{print $5}' | cut -d'.' -f1)
        ok "Ping $HOST : ${LATENCE}ms"
    else
        err "Ping $HOST : INJOIGNABLE"
        creer_ticket "Reseau - Hote injoignable : $HOST" "L'hote $HOST ne repond pas au ping." "4" "ping_${HOST//./_}"
    fi
done

echo ""
echo "=================================================="
echo "  Termine : $(date '+%H:%M:%S') | Log : $LOG_FILE"
echo "=================================================="
echo ""
