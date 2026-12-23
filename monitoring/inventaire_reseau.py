#!/usr/bin/env python3
# ============================================================
#  Inventaire reseau automatique -> GLPI
#  Scan du reseau local (INVENTORY_NETWORK) - Ajoute les appareils dans GLPI
# ============================================================
import os, subprocess, requests, urllib3, socket, re
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ── Configuration ──────────────────────────────────────
GLPI_URL   = os.environ.get("GLPI_URL", "https://glpi")
APP_TOKEN  = os.environ.get("APP_TOKEN", "")
GLPI_USER  = os.environ.get("GLPI_USER", "glpi")
GLPI_PASS  = os.environ.get("GLPI_PASS", "glpi")
RESEAU     = os.environ.get("INVENTORY_NETWORK", "192.168.1")
PLAGE      = range(1, 255)
MAX_WORKERS = 50

GREEN  = '\033[0;32m'; RED    = '\033[0;31m'
YELLOW = '\033[1;33m'; BLUE   = '\033[0;34m'; NC = '\033[0m'

def ok(m):   print(f"{GREEN}[OK]{NC} {m}")
def err(m):  print(f"{RED}[KO]{NC} {m}")
def warn(m): print(f"{YELLOW}[!!]{NC} {m}")
def info(m): print(f"{BLUE}[--]{NC} {m}")

def glpi_login():
    try:
        r = requests.get(f"{GLPI_URL}/apirest.php/initSession",
            headers={"App-Token": APP_TOKEN},
            auth=(GLPI_USER, GLPI_PASS),
            timeout=10, verify=False)
        data = r.json()
        return data.get("session_token") if isinstance(data, dict) else None
    except Exception as e:
        err(f"Connexion GLPI : {e}")
        return None

def glpi_logout(session):
    try:
        requests.get(f"{GLPI_URL}/apirest.php/killSession",
            headers={"Session-Token": session, "App-Token": APP_TOKEN},
            timeout=5, verify=False)
    except: pass

def glpi_ajouter(session, appareil):
    nom = appareil.get('hostname') or f"Appareil-{appareil['ip'].replace('.', '-')}"
    payload = {"input": {
        "name": nom,
        "ip": appareil['ip'],
        "mac": appareil.get('mac', ''),
        "comment": f"Decouvert le {datetime.now().strftime('%d/%m/%Y %H:%M')}\nIP: {appareil['ip']}\nType: {appareil.get('type', 'Inconnu')}",
        "is_dynamic": 1,
    }}
    try:
        r = requests.post(f"{GLPI_URL}/apirest.php/Computer",
            headers={"Session-Token": session, "App-Token": APP_TOKEN, "Content-Type": "application/json"},
            json=payload, timeout=10, verify=False)
        result = r.json()
        return result.get('id') if isinstance(result, dict) else None
    except Exception as e:
        err(f"Ajout GLPI {appareil['ip']} : {e}")
        return None

def ping(ip):
    try:
        result = subprocess.run(['ping', '-c', '1', '-W', '1', ip], capture_output=True, timeout=3)
        return result.returncode == 0
    except: return False

def get_hostname(ip):
    try: return socket.gethostbyaddr(ip)[0]
    except: return None

def get_mac(ip):
    try:
        result = subprocess.run(['arp', '-n', ip], capture_output=True, text=True, timeout=3)
        match = re.search(r'([0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}', result.stdout)
        return match.group(0) if match else None
    except: return None

def detecter_type(ip, hostname):
    h = (hostname or '').lower()
    if any(x in h for x in ['router', 'gateway', 'gw', 'box']): return 'Routeur/Gateway'
    elif any(x in h for x in ['switch', 'sw']): return 'Switch'
    elif any(x in h for x in ['printer', 'print', 'hp', 'canon']): return 'Imprimante'
    elif any(x in h for x in ['server', 'srv', 'debian', 'ubuntu']): return 'Serveur'
    elif ip.endswith('.1') or ip.endswith('.254'): return 'Routeur/Gateway'
    else: return 'Equipement reseau'

def scanner_ip(ip):
    if ping(ip):
        hostname = get_hostname(ip)
        return {'ip': ip, 'hostname': hostname, 'mac': get_mac(ip), 'type': detecter_type(ip, hostname)}
    return None

if __name__ == '__main__':
    print(f"\n{'='*55}")
    print(f"  Inventaire reseau - {datetime.now().strftime('%d/%m/%Y %H:%M')}")
    print(f"  Reseau : {RESEAU}.0/24")
    print(f"{'='*55}\n")

    info(f"Scan de {len(list(PLAGE))} adresses en cours...")
    appareils = []
    ips = [f"{RESEAU}.{i}" for i in PLAGE]

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {executor.submit(scanner_ip, ip): ip for ip in ips}
        count = 0
        for future in as_completed(futures):
            count += 1
            result = future.result()
            if result:
                appareils.append(result)
                ok(f"{result['ip']:<18} | {result['type']:<25} | {result.get('hostname') or 'inconnu'}")
            if count % 50 == 0:
                info(f"Progression : {count}/{len(ips)} IPs...")

    print(f"\n{'='*55}")
    print(f"  Scan termine : {len(appareils)} appareil(s) detecte(s)")
    print(f"{'='*55}\n")

    if not appareils:
        warn("Aucun appareil detecte.")
        exit(0)

    print(f"  {'IP':<18} {'Type':<25} {'Hostname':<30} {'MAC'}")
    print("  " + "-"*90)
    for a in sorted(appareils, key=lambda x: [int(p) for p in x['ip'].split('.')]):
        print(f"  {a['ip']:<18} {a['type']:<25} {(a.get('hostname') or 'N/A'):<30} {a.get('mac') or 'N/A'}")

    info("\nConnexion a GLPI...")
    session = glpi_login()
    if not session:
        err("Impossible de se connecter a GLPI")
        exit(1)
    ok("Connecte a GLPI !")

    ajoutes = 0
    for appareil in appareils:
        glpi_id = glpi_ajouter(session, appareil)
        if glpi_id:
            ok(f"Ajoute GLPI #{glpi_id} : {appareil['ip']}")
            ajoutes += 1
        else:
            warn(f"Deja existant : {appareil['ip']}")

    glpi_logout(session)

    print(f"\n{'='*55}")
    print(f"  Termine ! Ajoutes dans GLPI : {ajoutes}/{len(appareils)}")
    print(f"  Verifier : GLPI > Parc > Ordinateurs")
    print(f"{'='*55}\n")
