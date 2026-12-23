"""Tests unitaires du pont Netdata -> GLPI (sans reseau)."""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import netdata_alarms as nd  # noqa: E402


def payload(*alarmes):
    return {"alarms": {a["name"]: a for a in alarmes}}


def test_ignore_les_alarmes_non_actives():
    p = payload(
        {"name": "ram", "chart": "system.ram", "status": "CLEAR"},
        {"name": "x", "chart": "c", "status": "UNINITIALIZED"},
    )
    assert nd.alarmes_actives(p) == []


def test_warning_et_critical_sont_retenues_avec_urgence():
    p = payload(
        {"name": "cpu", "chart": "system.cpu", "status": "WARNING", "info": "i", "value_string": "85%"},
        {"name": "disk", "chart": "disk.space", "status": "critical", "value": 97},
    )
    res = {a["nom"]: a for a in nd.alarmes_actives(p)}
    assert res["cpu"]["urgence"] == 3
    assert res["cpu"]["valeur"] == "85%"
    assert res["disk"]["urgence"] == 5  # insensible a la casse


def test_entrees_invalides_ne_plantent_pas():
    assert nd.alarmes_actives(None) == []
    assert nd.alarmes_actives([]) == []
    assert nd.alarmes_actives({}) == []
    assert nd.alarmes_actives({"alarms": None}) == []
    assert nd.alarmes_actives({"alarms": {"a": "pas-un-dict"}}) == []


def test_cle_verrou_stable_et_sure():
    a = {"chart": "../../etc/passwd", "nom": "x y", "statut": "WARNING"}
    k = nd.cle_verrou(a)
    assert k == nd.cle_verrou(dict(a))
    assert "/" not in k and " " not in k and k.startswith("netdata_")
    assert k != nd.cle_verrou({**a, "statut": "CRITICAL"})


def test_verrou_anti_doublon(tmp_path):
    d = str(tmp_path)
    assert not nd.verrou_actif("k", lock_dir=d)
    nd.poser_verrou("k", lock_dir=d)
    assert nd.verrou_actif("k", lock_dir=d)
    # apres expiration, un nouveau ticket est autorise
    assert not nd.verrou_actif("k", maintenant=time.time() + nd.LOCK_SECONDS + 1, lock_dir=d)


def test_verrou_corrompu_est_ignore(tmp_path):
    (tmp_path / "bad.lock").write_text("pas-un-nombre")
    assert not nd.verrou_actif("bad", lock_dir=str(tmp_path))
