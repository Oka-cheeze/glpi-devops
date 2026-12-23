#!/usr/bin/env python3
# ============================================================
#  Rapport PDF hebdomadaire GLPI - Version finale
#  Envoi automatique par email chaque lundi a 8h00
# ============================================================
import requests, urllib3, smtplib, json, os
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.enums import TA_CENTER

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ── Configuration ──────────────────────────────────────
# Tout vient des variables d'environnement (fichier .env) : aucun secret dans le code.
GLPI_URL   = os.environ.get("GLPI_URL", "https://glpi")
APP_TOKEN  = os.environ.get("APP_TOKEN", "")
GLPI_USER  = os.environ.get("GLPI_USER", "glpi")
GLPI_PASS  = os.environ.get("GLPI_PASS", "glpi")
GMAIL_FROM = os.environ.get("GMAIL_FROM", "")
GMAIL_TO   = os.environ.get("GMAIL_TO", "")
GMAIL_PASS = os.environ.get("GMAIL_PASS", "")
OUTPUT_PDF = f"/tmp/rapport_glpi_{datetime.now().strftime('%Y%m%d')}.pdf"

BLEU       = colors.HexColor('#1F4E79')
BLEU_CLAIR = colors.HexColor('#2E75B6')
VERT_CLAIR = colors.HexColor('#D4EDDA')
GRIS_CLAIR = colors.HexColor('#F2F2F2')
GRIS       = colors.HexColor('#718096')
BLANC      = colors.white

def glpi_login():
    try:
        r = requests.get(f"{GLPI_URL}/apirest.php/initSession",
            headers={"App-Token": APP_TOKEN},
            auth=(GLPI_USER, GLPI_PASS),
            timeout=10, verify=False)
        data = r.json()
        return data.get("session_token") if isinstance(data, dict) else None
    except Exception as e:
        print(f"[ERREUR] Connexion GLPI : {e}")
        return None

def glpi_logout(session):
    try:
        requests.get(f"{GLPI_URL}/apirest.php/killSession",
            headers={"Session-Token": session, "App-Token": APP_TOKEN},
            timeout=5, verify=False)
    except: pass

def glpi_get(session, endpoint):
    try:
        r = requests.get(f"{GLPI_URL}/apirest.php/{endpoint}",
            headers={"Session-Token": session, "App-Token": APP_TOKEN},
            timeout=10, verify=False)
        return r.json(), r.headers
    except:
        return [], {}

def get_stats(session):
    stats = {}
    _, h = glpi_get(session, "Ticket?range=0-0")
    stats['total']    = int((h.get('Content-Range','0-0/0')).split('/')[-1])
    _, h = glpi_get(session, "Ticket?range=0-0&searchText[12]=1")
    stats['ouverts']  = int((h.get('Content-Range','0-0/0')).split('/')[-1])
    _, h = glpi_get(session, "Ticket?range=0-0&searchText[12]=6")
    stats['fermes']   = int((h.get('Content-Range','0-0/0')).split('/')[-1])
    _, h = glpi_get(session, "Ticket?range=0-0&searchText[12]=2")
    stats['en_cours'] = int((h.get('Content-Range','0-0/0')).split('/')[-1])
    _, h = glpi_get(session, "Ticket?range=0-0&searchText[14]=1")
    stats['incidents']= int((h.get('Content-Range','0-0/0')).split('/')[-1])
    _, h = glpi_get(session, "Ticket?range=0-0&searchText[14]=2")
    stats['demandes'] = int((h.get('Content-Range','0-0/0')).split('/')[-1])
    return stats

def get_tickets(session):
    tickets, _ = glpi_get(session, "Ticket?range=0-9&sort=15&order=DESC")
    return tickets if isinstance(tickets, list) else []

def generer_pdf(stats, tickets):
    doc = SimpleDocTemplate(OUTPUT_PDF, pagesize=A4,
        rightMargin=2*cm, leftMargin=2*cm, topMargin=2*cm, bottomMargin=2*cm)
    styles = getSampleStyleSheet()
    elements = []

    style_titre = ParagraphStyle('titre', parent=styles['Normal'],
        fontSize=24, fontName='Helvetica-Bold', textColor=BLEU, alignment=TA_CENTER, spaceAfter=6)
    style_sous = ParagraphStyle('sous', parent=styles['Normal'],
        fontSize=13, fontName='Helvetica', textColor=GRIS, alignment=TA_CENTER, spaceAfter=4)
    style_date = ParagraphStyle('date', parent=styles['Normal'],
        fontSize=10, fontName='Helvetica', textColor=GRIS, alignment=TA_CENTER, spaceAfter=20)
    style_section = ParagraphStyle('section', parent=styles['Normal'],
        fontSize=14, fontName='Helvetica-Bold', textColor=BLEU_CLAIR, spaceBefore=16, spaceAfter=8)
    style_normal = ParagraphStyle('normal', parent=styles['Normal'],
        fontSize=10, fontName='Helvetica', spaceAfter=6)
    style_footer = ParagraphStyle('footer', parent=styles['Normal'],
        fontSize=8, textColor=GRIS, alignment=TA_CENTER)

    now = datetime.now()
    debut = (now - timedelta(days=7)).strftime('%d/%m/%Y')
    fin   = now.strftime('%d/%m/%Y')

    elements.append(Spacer(1, 0.5*cm))
    elements.append(Paragraph("RAPPORT HEBDOMADAIRE", style_titre))
    elements.append(Paragraph("Supervision GLPI - Infrastructure IT", style_sous))
    elements.append(Paragraph(f"Semaine du {debut} au {fin}", style_date))
    elements.append(HRFlowable(width="100%", thickness=2, color=BLEU_CLAIR))
    elements.append(Spacer(1, 0.5*cm))

    # Stats tickets
    elements.append(Paragraph("1. Statistiques des tickets", style_section))
    data = [
        ['Categorie', 'Nombre'],
        ['Total tickets', str(stats.get('total', 0))],
        ['Tickets ouverts', str(stats.get('ouverts', 0))],
        ['Tickets en cours', str(stats.get('en_cours', 0))],
        ['Tickets fermes', str(stats.get('fermes', 0))],
        ['Incidents', str(stats.get('incidents', 0))],
        ['Demandes', str(stats.get('demandes', 0))],
    ]
    t = Table(data, colWidths=[9*cm, 7*cm])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), BLEU_CLAIR),
        ('TEXTCOLOR', (0,0), (-1,0), BLANC),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTNAME', (0,1), (-1,-1), 'Helvetica'),
        ('FONTSIZE', (0,0), (-1,-1), 10),
        ('ALIGN', (1,0), (1,-1), 'CENTER'),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [BLANC, GRIS_CLAIR]),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CCCCCC')),
        ('ROWHEIGHT', (0,0), (-1,-1), 20),
    ]))
    elements.append(t)
    elements.append(Spacer(1, 0.5*cm))

    # Derniers tickets
    elements.append(Paragraph("2. Derniers tickets", style_section))
    URGENCY = {1:'Tres basse', 2:'Basse', 3:'Moyenne', 4:'Haute', 5:'Tres haute'}
    STATUS  = {1:'Nouveau', 2:'En cours', 3:'En attente', 4:'Resolu', 5:'Cloture', 6:'Ferme'}

    if tickets and isinstance(tickets, list):
        td = [['#', 'Titre', 'Urgence', 'Statut', 'Date']]
        for tick in tickets[:10]:
            if not isinstance(tick, dict): continue
            td.append([
                str(tick.get('id','')),
                str(tick.get('name',''))[:40],
                URGENCY.get(tick.get('urgency',3), 'Moyenne'),
                STATUS.get(tick.get('status',1), 'Nouveau'),
                str(tick.get('date_creation',''))[:10]
            ])
        t2 = Table(td, colWidths=[1*cm, 7.5*cm, 2.5*cm, 2.5*cm, 2.5*cm])
        t2.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), BLEU),
            ('TEXTCOLOR', (0,0), (-1,0), BLANC),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTNAME', (0,1), (-1,-1), 'Helvetica'),
            ('FONTSIZE', (0,0), (-1,-1), 8),
            ('ALIGN', (0,0), (0,-1), 'CENTER'),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [BLANC, GRIS_CLAIR]),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CCCCCC')),
            ('ROWHEIGHT', (0,0), (-1,-1), 18),
        ]))
        elements.append(t2)
    else:
        elements.append(Paragraph("Aucun ticket trouve.", style_normal))

    elements.append(Spacer(1, 0.5*cm))
    elements.append(HRFlowable(width="100%", thickness=1, color=GRIS))
    elements.append(Spacer(1, 0.3*cm))
    elements.append(Paragraph(
        f"Rapport genere le {now.strftime('%d/%m/%Y a %H:%M')} - GLPI Monitoring - BTS SIO",
        style_footer))

    doc.build(elements)
    print(f"[OK] PDF genere : {OUTPUT_PDF}")
    return OUTPUT_PDF

def envoyer_email(pdf_path, stats):
    if not (GMAIL_FROM and GMAIL_TO and GMAIL_PASS):
        print("[!!] GMAIL_FROM / GMAIL_TO / GMAIL_PASS non configures : PDF genere mais email non envoye")
        return
    now = datetime.now()
    semaine = (now - timedelta(days=7)).strftime('%d/%m/%Y')
    msg = MIMEMultipart()
    msg['From']    = GMAIL_FROM
    msg['To']      = GMAIL_TO
    msg['Subject'] = f"Rapport GLPI - Semaine du {semaine}"
    body = f"""Bonjour,

Rapport hebdomadaire GLPI :
- Total tickets  : {stats.get('total', 0)}
- Ouverts        : {stats.get('ouverts', 0)}
- Fermes         : {stats.get('fermes', 0)}
- Incidents      : {stats.get('incidents', 0)}
- Demandes       : {stats.get('demandes', 0)}

Rapport complet en piece jointe.

Cordialement,
GLPI Monitoring - BTS SIO
"""
    msg.attach(MIMEText(body, 'plain', 'utf-8'))
    with open(pdf_path, 'rb') as f:
        part = MIMEBase('application', 'octet-stream')
        part.set_payload(f.read())
    encoders.encode_base64(part)
    part.add_header('Content-Disposition', f'attachment; filename="rapport_glpi_{now.strftime("%Y%m%d")}.pdf"')
    msg.attach(part)
    try:
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(GMAIL_FROM, GMAIL_PASS.replace(' ', ''))
            server.send_message(msg)
        print(f"[OK] Email envoye a {GMAIL_TO}")
    except Exception as e:
        print(f"[ERREUR] Envoi email : {e}")

if __name__ == '__main__':
    print(f"[--] Generation rapport GLPI - {datetime.now().strftime('%d/%m/%Y %H:%M')}")
    session = glpi_login()
    if not session:
        print("[ERREUR] Impossible de se connecter a GLPI")
        exit(1)
    print("[OK] Connecte a GLPI")
    stats   = get_stats(session)
    tickets = get_tickets(session)
    glpi_logout(session)
    print(f"[OK] Donnees recuperees : {stats}")
    pdf = generer_pdf(stats, tickets)
    envoyer_email(pdf, stats)
    print("[OK] Rapport hebdomadaire termine !")
