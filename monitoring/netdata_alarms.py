#!/usr/bin/env python3
"""
Pont Netdata -> GLPI
Interroge l'API Netdata (/api/v1/alarms), et cree un ticket GLPI pour chaque
alarme WARNING ou CRITICAL. Un verrou anti-doublon evite de recreer le meme
ticket pendant LOCK_SECONDS (30 min par defaut), comme monitoring.sh.

Complexite : O(n) sur le nombre d'alarmes retournees par Netdata.
"""
import hashlib
import os
import sys
import time

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

NETDATA_URL = os.environ.get("NETDATA_URL", "http://netdata:19999")
GLPI_URL = os.environ.get("GLPI_URL", "https://glpi")
GLPI_USER = os.environ.get("GLPI_USER", "glpi")
GLPI_PASS = os.environ.get("GLPI_PASS", "glpi")
APP_TOKEN = os.environ.get("APP_TOKEN", "")
LOCK_DIR = os.environ.get("LOCK_DIR", "/var/run/monitoring_glpi")
LOCK_SECONDS = int(os.environ.get("LOCK_SECONDS", "1800"))
TIMEOUT = 10

# Statut Netdata -> urgence GLPI (1 tres basse ... 5 tres haute)
URGENCE_PAR_STATUT = {"WARNING": 3, "CRITICAL": 5}


def alarmes_actives(payload):
    """Extrait les alarmes WARNING/CRITICAL d'une reponse /api/v1/alarms.

    Fonction pure (sans reseau) : c'est elle qui est testee unitairement.
    Retourne une liste de dicts {nom, chart, statut, info, valeur, urgence}.
    """
    if not isinstance(payload, dict):
        return []
    resultat = []
    for nom, alarme in (payload.get("alarms") or {}).items():
        if not isinstance(alarme, dict):
            continue
        statut = str(alarme.get("status", "")).upper()
        if statut not in URGENCE_PAR_STATUT:
            continue
        resultat.append({
            "nom": str(alarme.get("name") or nom),
            "chart": str(alarme.get("chart", "")),
            "statut": statut,
            "info": str(alarme.get("info", "")),
            "valeur": alarme.get("value_string") or alarme.get("value", ""),
            "urgence": URGENCE_PAR_STATUT[statut],
        })
    return resultat


def cle_verrou(alarme):
    """Nom de fichier stable et sur pour une alarme (pas de caracteres speciaux)."""
    brut = f"{alarme['chart']}|{alarme['nom']}|{alarme['statut']}"
    return "netdata_" + hashlib.sha1(brut.encode()).hexdigest()[:16]


def verrou_actif(cle, maintenant=None, lock_dir=None):
    """True si un ticket a deja ete cree pour cette cle il y a moins de LOCK_SECONDS."""
    chemin = os.path.join(lock_dir or LOCK_DIR, cle + ".lock")
    maintenant = time.time() if maintenant is None else maintenant
    try:
        with open(chemin) as f:
            return maintenant - float(f.read().strip()) < LOCK_SECONDS
    except (OSError, ValueError):
        return False


def poser_verrou(cle, lock_dir=None):
    dossier = lock_dir or LOCK_DIR
    os.makedirs(dossier, exist_ok=True)
    with open(os.path.join(dossier, cle + ".lock"), "w") as f:
        f.write(str(time.time()))


def glpi_session():
    r = requests.get(
        f"{GLPI_URL}/apirest.php/initSession",
        headers={"App-Token": APP_TOKEN},
        auth=(GLPI_USER, GLPI_PASS),
        verify=False, timeout=TIMEOUT,
    )
    data = r.json()
    return data.get("session_token") if isinstance(data, dict) else None


def creer_ticket(session, alarme):
    contenu = (
        f"Alarme Netdata : {alarme['nom']}\n"
        f"Statut : {alarme['statut']}\n"
        f"Graphique : {alarme['chart']}\n"
        f"Valeur : {alarme['valeur']}\n"
        f"Detail : {alarme['info']}"
    )
    r = requests.post(
        f"{GLPI_URL}/apirest.php/Ticket",
        headers={"Session-Token": session, "App-Token": APP_TOKEN,
                 "Content-Type": "application/json"},
        json={"input": {
            "name": f"[NETDATA] {alarme['statut']} - {alarme['nom']}",
            "content": contenu,
            "urgency": alarme["urgence"], "impact": alarme["urgence"],
            "priority": alarme["urgence"], "type": 1, "status": 1,
        }},
        verify=False, timeout=TIMEOUT,
    )
    data = r.json()
    return data.get("id") if isinstance(data, dict) else None


def main():
    if not APP_TOKEN:
        print("[KO] APP_TOKEN non configure : pont Netdata -> GLPI inactif")
        return 0
    try:
        payload = requests.get(f"{NETDATA_URL}/api/v1/alarms", timeout=TIMEOUT).json()
    except (requests.RequestException, ValueError) as e:
        print(f"[!!] Netdata injoignable : {e}")
        return 0  # ne bloque pas la boucle de monitoring

    actives = alarmes_actives(payload)
    if not actives:
        print("[OK] Netdata : aucune alarme active")
        return 0

    a_creer = [a for a in actives if not verrou_actif(cle_verrou(a))]
    for a in actives:
        if a not in a_creer:
            print(f"[--] Ticket deja cree recemment : {a['nom']}")
    if not a_creer:
        return 0

    try:
        session = glpi_session()
    except (requests.RequestException, ValueError) as e:
        print(f"[KO] Connexion API GLPI impossible : {e}")
        return 1
    if not session:
        print("[KO] Connexion API GLPI impossible (token / identifiants)")
        return 1

    code = 0
    for a in a_creer:
        try:
            ticket_id = creer_ticket(session, a)
        except (requests.RequestException, ValueError) as e:
            print(f"[KO] Echec ticket {a['nom']} : {e}")
            code = 1
            continue
        if ticket_id:
            poser_verrou(cle_verrou(a))
            print(f"[!!] TICKET #{ticket_id} cree : {a['statut']} {a['nom']}")
        else:
            print(f"[KO] Echec ticket : {a['nom']}")
            code = 1
    return code


if __name__ == "__main__":
    sys.exit(main())
