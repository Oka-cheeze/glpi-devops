FROM debian:12-slim
LABEL maintainer="BTS SIO - Projet GLPI"
ENV DEBIAN_FRONTEND=noninteractive
ENV GLPI_VERSION=10.0.17

RUN apt-get update && apt-get install -y \
    curl wget ca-certificates gnupg unzip openssl apache2 \
    --no-install-recommends && rm -rf /var/lib/apt/lists/*

RUN curl -sSL https://packages.sury.org/php/README.txt | bash -s -- && \
    apt-get update && apt-get install -y \
    php8.2 php8.2-mysql php8.2-ldap php8.2-curl php8.2-gd \
    php8.2-mbstring php8.2-xml php8.2-intl php8.2-zip php8.2-bz2 \
    php8.2-apcu php8.2-bcmath php8.2-opcache libapache2-mod-php8.2 \
    --no-install-recommends && rm -rf /var/lib/apt/lists/*

RUN sed -i 's/^memory_limit.*/memory_limit = 256M/'                      /etc/php/8.2/apache2/php.ini && \
    sed -i 's/^upload_max_filesize.*/upload_max_filesize = 20M/'          /etc/php/8.2/apache2/php.ini && \
    sed -i 's/^post_max_size.*/post_max_size = 20M/'                      /etc/php/8.2/apache2/php.ini && \
    sed -i 's/^max_execution_time.*/max_execution_time = 300/'            /etc/php/8.2/apache2/php.ini && \
    sed -i 's|^;date.timezone.*|date.timezone = Europe/Paris|'            /etc/php/8.2/apache2/php.ini && \
    sed -i 's/^;session.cookie_httponly.*/session.cookie_httponly = On/'  /etc/php/8.2/apache2/php.ini

RUN a2enmod rewrite php8.2 ssl headers && a2dismod php8.4 2>/dev/null || true

RUN cd /tmp && \
    wget -q "https://github.com/glpi-project/glpi/releases/download/${GLPI_VERSION}/glpi-${GLPI_VERSION}.tgz" -O glpi.tgz && \
    tar -xzf glpi.tgz -C /var/www/html/ && rm glpi.tgz

RUN mkdir -p /var/lib/glpi /var/log/glpi /etc/glpi /etc/ssl/glpi && \
    chown -R www-data:www-data /var/www/html/glpi /var/lib/glpi /var/log/glpi /etc/glpi && \
    chmod -R 755 /var/www/html/glpi

COPY glpi-ssl.conf /etc/apache2/sites-available/glpi.conf
RUN a2ensite glpi.conf && a2dissite 000-default.conf 2>/dev/null || true

COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh

EXPOSE 80 443
ENTRYPOINT ["/docker-entrypoint.sh"]
