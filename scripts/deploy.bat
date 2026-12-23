@echo off
REM Deploiement Windows : double-clic. Necessite Docker Desktop et Git for Windows (openssl).
cd /d "%~dp0\.."
docker --version >nul 2>&1 || (echo [ERREUR] Docker n'est pas demarre & pause & exit /b 1)
if not exist .env (
    copy .env.example .env >nul
    echo [!!] .env cree : editez les mots de passe puis relancez.
    notepad .env
    pause & exit /b 1
)
if not exist ssl\glpi.crt (
    echo Generation du certificat SSL avec Git Bash...
    "C:\Program Files\Git\bin\bash.exe" scripts/generate_ssl.sh
)
docker compose up -d --build
docker compose ps
echo.
echo  GLPI HTTPS : https://localhost:8443
echo  Dashboard  : http://localhost:3000
echo  Netdata    : http://localhost:19999
pause
