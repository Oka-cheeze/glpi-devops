# GLPI DevOps — ITSM automatisé (BTS SIO)

Stack complète et reproductible : **GLPI + MariaDB + monitoring à tickets automatiques + Netdata + dashboard**, avec CI/CD GitHub Actions.
Projet réalisé avec l'aide de l'IA (Claude) dans un but pédagogique.

## Architecture

```
                    ┌──────────────┐  alarmes   ┌──────────────────┐
  Navigateur ─────► │   Netdata    │ ◄───────── │   monitoring     │
   :19999           │ (métriques)  │   API      │ bash + python    │
                    └──────────────┘            │ - CPU/RAM/disque │
                                                │ - ping/services  │
  Navigateur ─────► ┌──────────────┐  API REST  │ - alarmes Netdata│ ── tickets ──┐
   :8443 / :8080    │     GLPI     │ ◄───────── │ - PDF hebdo mail │              │
                    │ Apache+PHP8.2│            └──────────────────┘              │
                    └──────┬───────┘ ◄─────────────────────────────────────────────┘
                           │
                    ┌──────▼───────┐        ┌──────────────┐
                    │  MariaDB 11  │        │  Dashboard   │ :3000 (nginx)
                    └──────────────┘        └──────────────┘
```

| Service | Rôle | Port |
|---|---|---|
| `glpi` | GLPI 10.0.17, HTTPS auto-signé, HTTP → HTTPS | 8443 / 8080 |
| `mariadb` | Base de données (volume persistant) | interne |
| `monitoring` | Contrôles + création auto de tickets + rapport PDF | interne |
| `netdata` | Supervision visuelle temps réel | 19999 |
| `dashboard` | Page web de synthèse (tickets, jauges) | 3000 |

## Démarrage rapide

Prérequis : Docker Desktop (ou Docker + Compose), et `openssl` (inclus avec Git for Windows).

```bash
cp .env.example .env          # puis éditer les mots de passe
bash scripts/generate_ssl.sh  # certificat auto-signé (ajouter l'IP du serveur en argument si besoin)
docker compose up -d --build
```

Windows : double-clic sur `scripts/deploy.bat`. Linux/macOS/Git Bash : `bash scripts/deploy.sh`.

1. Ouvrir <https://localhost:8443> (accepter l'avertissement du certificat) et terminer l'assistant GLPI.
   BDD : serveur `mariadb`, base/utilisateur/mot de passe = ceux de votre `.env`.
2. Identifiants GLPI par défaut : `glpi` / `glpi` (**à changer immédiatement**).
3. **Activer l'API** : *Configuration > Générale > API* → activer l'API REST et « connexion avec identifiants ».
4. Créer un client API « Monitoring » (plages IP vides) et copier son **App-Token** dans `.env` (`APP_TOKEN=`).
5. Appliquer : `docker compose up -d` (recrée uniquement les conteneurs concernés).

> ⚠️ Ne jamais lancer `docker compose down -v` : l'option `-v` supprime les volumes (GLPI revient à l'installeur et l'App-Token est perdu). Utiliser `docker compose down` ou `stop`.

## Tester les fonctionnalités

```bash
# Logs du monitoring
docker compose logs -f monitoring

# Forcer un ticket automatique : abaisser le seuil CPU puis recréer
#   SEUIL_CPU=1 dans .env, puis :
docker compose up -d monitoring        # un ticket "[MONITORING] CPU critique" apparaît dans GLPI

# Rapport PDF + email immédiat (nécessite GMAIL_* dans .env)
docker compose exec monitoring python3 /usr/local/bin/rapport_glpi.py

# Inventaire réseau → ajoute les machines trouvées dans GLPI (Parc > Ordinateurs)
docker compose exec monitoring python3 /usr/local/bin/inventaire_reseau.py
```

Depuis Docker, l'inventaire ne voit que le réseau du conteneur. Pour scanner le LAN complet, lancer le script depuis l'hôte : `INVENTORY_NETWORK=192.168.1 GLPI_URL=https://localhost:8443 APP_TOKEN=... python3 monitoring/inventaire_reseau.py`.

### Netdata → tickets GLPI

`monitoring/netdata_alarms.py` interroge `http://netdata:19999/api/v1/alarms` à chaque cycle (120 s). Chaque alarme `WARNING` (urgence 3) ou `CRITICAL` (urgence 5) crée un ticket `[NETDATA] …`. Un verrou de 30 min évite les doublons.
Tests : `pip install -r monitoring/requirements-dev.txt && python -m pytest monitoring/tests`.

Le rapport PDF hebdomadaire part automatiquement le jour/heure `REPORT_DAY` / `REPORT_HOUR` si `GMAIL_*` est renseigné.
Mot de passe d'application Gmail : <https://myaccount.google.com/apppasswords> (validation en 2 étapes requise).

## DevOps : GitHub + CI/CD

### Pousser le projet (dépôt privé)

```bash
git init -b main
git add .
git status                      # vérifier que .env et ssl/ n'apparaissent PAS
git commit -m "feat: stack GLPI DevOps"
git remote add origin https://github.com/<votre-user>/glpi-devops.git
git push -u origin main
```

### Pipelines (`.github/workflows/`)

| Workflow | Déclencheur | Contenu |
|---|---|---|
| `ci.yml` | push / pull request | ShellCheck, syntaxe Python, Hadolint, **tests pytest**, `docker compose config`, détection de secrets (Gitleaks), build des images |
| `cd.yml` | tag `vX.Y.Z` | Publie les images sur `ghcr.io` |

Publier une version : `git tag v1.0.0 && git push --tags`.
`dependabot.yml` propose chaque semaine les mises à jour (Actions, Docker, pip).

## Sécurité

- **Aucun secret dans le dépôt** : tout passe par `.env` (ignoré par git). Si un secret a déjà été partagé (mot de passe Gmail, App-Token, authtoken ngrok…), **révoquez-le et recréez-le**.
- Le dashboard reçoit l'App-Token dans `config.js` côté navigateur : à garder en local (port 3000 non exposé sur Internet).
- Le certificat auto-signé et sa clé (`ssl/`) sont générés localement, jamais commités.
- Le socket Docker n'est pas monté dans Netdata par défaut (il équivaut à un accès root à l'hôte) ; une ligne commentée dans `docker-compose.yml` permet de l'activer.
- Pour un usage réel : changer les mots de passe GLPI par défaut, créer un utilisateur API dédié à droits limités, restreindre les IP du client API.

## Dépannage

| Symptôme | Cause / solution |
|---|---|
| `[KO] APP_TOKEN non configure` | Renseigner `APP_TOKEN` dans `.env` puis `docker compose up -d` |
| `ERROR_NOT_ALLOWED_IP` / 403 | Client API : plages IP vides, API activée |
| Token invalide après réinstallation | L'App-Token change si GLPI est réinstallé : le recopier dans `.env` |
| Dashboard vide | Ouvrir une fois <https://localhost:8443> pour accepter le certificat |
| `variable is not set` au démarrage | `.env` manquant : `cp .env.example .env` |
| Scripts `.sh` qui plantent sous Windows | Fins de ligne CRLF : `.gitattributes` force LF, re-cloner si besoin |

## Structure

```
glpi-devops/
├── docker-compose.yml        # 5 services
├── .env.example              # modèle de configuration (copier en .env)
├── glpi/                     # image GLPI (Apache + PHP 8.2 + SSL)
├── monitoring/               # monitoring.sh, netdata_alarms.py, rapport_glpi.py, inventaire_reseau.py, tests/
├── dashboard/                # index.html + gen-config.sh
├── scripts/                  # generate_ssl, deploy (.sh/.bat), install_glpi_vm.sh (install sans Docker, Debian)
├── docs/                     # procédure Word, récap, couverture BTS SIO (22/22 activités)
└── .github/                  # workflows CI/CD + dependabot
```

## Pistes d'amélioration

- Reverse proxy (Traefik/Caddy) avec vrai certificat Let's Encrypt.
- Sauvegarde automatique de MariaDB (`mariadb-dump` + rétention) dans un conteneur dédié.
- Déploiement automatique (self-hosted runner) à chaque tag.
- Alertes Netdata personnalisées (`/etc/netdata/health.d`) et notification en webhook direct vers GLPI.
