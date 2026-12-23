#!/bin/bash
# ============================================================
#  Script d'installation automatique GLPI sur Debian 12
#  Usage : sudo bash install_glpi_vm.sh   (GLPI_PASS=... pour imposer un mot de passe)
# ============================================================
set -e
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BLUE='\033[0;34m'; NC='\033[0m'
log()  { echo -e "${GREEN}[OK] $1${NC}"; }
info() { echo -e "${BLUE}[->] $1${NC}"; }
err()  { echo -e "${RED}[KO] $1${NC}"; exit 1; }

echo -e "${BLUE}"
echo "╔══════════════════════════════════════════════════════╗"
echo "║       Installation automatique GLPI - Debian 12      ║"
echo "╚══════════════════════════════════════════════════════╝"
echo -e "${NC}"

GLPI_VERSION="10.0.17"
GLPI_DB="glpidb"
GLPI_USER="glpiuser"
# Mot de passe de la base : genere aleatoirement si GLPI_PASS n'est pas fourni
GLPI_PASS="${GLPI_PASS:-$(tr -dc 'A-Za-z0-9' </dev/urandom | head -c 24)}"

info "Mise a jour du systeme..."
apt update -qq && apt upgrade -y -qq
apt install -y wget curl unzip
log "Systeme mis a jour"

info "Installation Apache..."
apt install -y apache2
a2enmod rewrite
systemctl enable apache2 && systemctl start apache2
log "Apache OK"

info "Installation MariaDB..."
apt install -y mariadb-server mariadb-client
systemctl enable mariadb && systemctl start mariadb
mysql -e "CREATE DATABASE IF NOT EXISTS ${GLPI_DB} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
mysql -e "CREATE USER IF NOT EXISTS '${GLPI_USER}'@'localhost' IDENTIFIED BY '${GLPI_PASS}';"
mysql -e "GRANT ALL PRIVILEGES ON ${GLPI_DB}.* TO '${GLPI_USER}'@'localhost';"
mysql -e "FLUSH PRIVILEGES;"
log "MariaDB et base GLPI OK"

info "Installation PHP 8.2 via depot Sury..."
curl -sSL https://packages.sury.org/php/README.txt | bash -s --
apt install -y php8.2 php8.2-mysql php8.2-ldap php8.2-curl php8.2-gd \
    php8.2-mbstring php8.2-xml php8.2-intl php8.2-zip php8.2-bz2 \
    php8.2-apcu php8.2-bcmath libapache2-mod-php8.2
a2dismod php8.4 2>/dev/null; a2enmod php8.2
sed -i 's/^memory_limit.*/memory_limit = 256M/'                      /etc/php/8.2/apache2/php.ini
sed -i 's/^upload_max_filesize.*/upload_max_filesize = 20M/'          /etc/php/8.2/apache2/php.ini
sed -i 's/^post_max_size.*/post_max_size = 20M/'                      /etc/php/8.2/apache2/php.ini
sed -i 's/^max_execution_time.*/max_execution_time = 300/'            /etc/php/8.2/apache2/php.ini
sed -i 's|^;date.timezone.*|date.timezone = Europe/Paris|'            /etc/php/8.2/apache2/php.ini
sed -i 's/^;session.cookie_httponly.*/session.cookie_httponly = On/'  /etc/php/8.2/apache2/php.ini
systemctl restart apache2
log "PHP 8.2 OK"

info "Telechargement GLPI ${GLPI_VERSION}..."
cd /tmp
wget -q "https://github.com/glpi-project/glpi/releases/download/${GLPI_VERSION}/glpi-${GLPI_VERSION}.tgz" -O glpi.tgz
tar -xzf glpi.tgz -C /var/www/html/
chown -R www-data:www-data /var/www/html/glpi && chmod -R 755 /var/www/html/glpi
log "GLPI installe"

info "Configuration VirtualHost Apache..."
cat > /etc/apache2/sites-available/glpi.conf << 'VHOST'
<VirtualHost *:80>
    ServerName glpi.local
    DocumentRoot /var/www/html/glpi/public
    <Directory /var/www/html/glpi/public>
        Options -Indexes
        AllowOverride All
        Require all granted
        RewriteEngine On
        RewriteCond %{REQUEST_FILENAME} !-f
        RewriteRule ^(.*)$ index.php [QSA,L]
    </Directory>
</VirtualHost>
VHOST
a2ensite glpi.conf -q && a2dissite 000-default.conf -q 2>/dev/null || true
systemctl restart apache2
log "VirtualHost configure"

info "Configuration cron GLPI..."
echo "*/2 * * * * www-data /usr/bin/php /var/www/html/glpi/front/cron.php --force > /dev/null 2>&1" > /etc/cron.d/glpi
log "Cron configure"

IP=$(hostname -I | awk '{print $1}')
echo ""
echo -e "${GREEN}╔══════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║           Installation terminee !                    ║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "  URL    : ${YELLOW}http://${IP}${NC}"
echo -e "  BDD    : ${YELLOW}${GLPI_DB} / ${GLPI_USER} / ${GLPI_PASS}${NC}"
echo ""
