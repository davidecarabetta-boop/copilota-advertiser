"""Esecutore su Google Ads: ogni regola di sicurezza ha il suo test, e niente arriva a Google
senza una persona."""

import copy
import importlib.util
import json
import shutil
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from copilota import executor, register
from copilota.data import SAMPLE_DIR
from copilota.roles import User

NOW = datetime(2026, 11, 29, 10, 0)
CTX = executor.Context(today=NOW.date())
SPEC = User("Sara", "specialist")
SEN = User("Marco", "senior")


class FakeGateway:
    def __init__(self, value=150.0, shared=False):
        self.value, self.shared, self.calls = value, shared, []

    def current(self, customer_id, change):
        return {"value": self.value, "shared": self.shared}

    def mutate(self, customer_id, change, validate_only):
        self.calls.append(validate_only)
        return "prova a vuoto ok" if validate_only else "customers/1/campaignBudgets/9"

    @property
    def real_writes(self):
        return [c for c in self.calls if c is False]


def entry(eid="X-1", to=180, frm=150, typ="budget_daily", status="approvata",
          decided_by="Sara", decides="Specialist", applied=None, n=1):
    ch = [{"type": typ, "campaign_id": "g2", "campaign": "PMax", "from": frm, "to": to}] * n
    return {"id": eid, "created": date(2026, 11, 20), "account_id": "1000000001",
            "platform": "google", "campaign_id": "g2", "campaign_name": "PMax",
            "kind": "modifica", "title": "Budget PMax", "why": "perde quota per budget",
            "expected": "", "decides": decides, "status": status, "decided": date(2026, 11, 28),
            "applied": applied, "check_after_days": 7, "until": None, "baseline": "",
            "result": "", "note": "", "pipeline": "", "step": None, "depends": "",
            "executor": "Specialist", "start": None, "change": json.dumps(ch),
            "decided_by": decided_by}


@pytest.fixture
def folder(tmp_path):
    shutil.copytree(SAMPLE_DIR, tmp_path / "demo")
    f = tmp_path / "demo"
    (f / "change_log.csv").unlink(missing_ok=True)
    return f


@pytest.fixture
def writing_on(monkeypatch):
    """Interruttore acceso, come dopo l'avvio della fase 08."""
    regole = copy.deepcopy(executor._regole())
    regole["esecuzione"]["scrittura_attiva"] = True
    monkeypatch.setattr(executor, "_regole", lambda: regole)


def prepared(folder, gw, **kw):
    register.add(folder, entry(**kw))
    return executor.prepare(folder, kw.get("eid", "X-1"), gw, "Claude", NOW, CTX)


# ---------- configurazione: la persona non si toglie ----------

@pytest.mark.parametrize("key,value", [("conferma_umana", "mai"), ("conferma_da", "mcp"),
                                       ("conferma_richiede_riautenticazione", False),
                                       ("solo_voci_approvate", False),
                                       ("una_modifica_per_conferma", False)])
def test_config_cannot_remove_the_human(key, value):
    regole = copy.deepcopy(executor._regole())
    regole["esecuzione"][key] = value
    with pytest.raises(executor.Refused, match="Configurazione non valida"):
        executor.rules(regole)


def test_shipped_config_keeps_writing_off():
    assert executor.rules()["scrittura_attiva"] is False


# ---------- prepara: solo prova a vuoto ----------

def test_prepare_only_validates(folder):
    gw = FakeGateway()
    p = prepared(folder, gw)
    assert p["status"] == "anteprima" and p["before"] == "150" and p["after"] == "180"
    assert gw.calls == [True] and gw.real_writes == []
    assert p["expires_at"] == NOW + timedelta(minutes=15)


@pytest.mark.parametrize("kw,why", [
    ({"status": "proposta"}, "solo modifiche approvate"),
    ({"decided_by": ""}, "manca chi ha approvato"),
    ({"to": 200}, "oltre il limite del 20%"),
    ({"n": 2}, "una sola modifica"),
    ({"typ": "negative_keyword"}, "non sa applicare"),
    ({"typ": "status", "frm": "Enabled", "to": "Removed"}, "mai eliminare"),
])
def test_prepare_refuses(folder, kw, why):
    with pytest.raises(executor.Refused, match=why):
        prepared(folder, FakeGateway(value=kw.get("frm", 150)), **kw)


def test_prepare_refuses_when_google_value_changed(folder):
    with pytest.raises(executor.Refused, match="qualcosa è cambiato"):
        prepared(folder, FakeGateway(value=160))


def test_prepare_refuses_shared_budget(folder):
    with pytest.raises(executor.Refused, match="condiviso"):
        prepared(folder, FakeGateway(shared=True))


def test_prepare_refuses_learning_signals_and_cooldown(folder):
    register.add(folder, entry())
    gw = FakeGateway()
    with pytest.raises(executor.Refused, match="apprendimento"):
        executor.prepare(folder, "X-1", gw, "Claude", NOW,
                         executor.Context(NOW.date(), learning_or_test={"g2"}))
    with pytest.raises(executor.Refused, match="Segnali"):
        executor.prepare(folder, "X-1", gw, "Claude", NOW,
                         executor.Context(NOW.date(), signals_blocking=True))
    register.add(folder, entry("X-0", status="applicata", applied=date(2026, 11, 26)))
    with pytest.raises(executor.Refused, match="aspettare 7 giorni"):
        executor.prepare(folder, "X-1", gw, "Claude", NOW, CTX)


# ---------- conferma: solo una persona, dall'app ----------

def test_confirm_refuses_anything_but_the_app(folder, writing_on):
    gw = FakeGateway()
    p = prepared(folder, gw)
    for via in ("mcp", "claude", "script", ""):
        with pytest.raises(executor.Refused, match="solo dal pulsante dell'app"):
            executor.confirm(folder, p["id"], SEN, "180", gw, NOW, CTX, via=via,
                             reauthenticated=True)
    with pytest.raises(executor.Refused, match="entrare con il proprio nome"):
        executor.confirm(folder, p["id"], None, "180", gw, NOW, CTX, via="app",
                         reauthenticated=True)
    assert gw.real_writes == []


def test_four_eyes_typed_value_and_role(folder, writing_on):
    gw = FakeGateway()
    p = prepared(folder, gw)
    with pytest.raises(executor.Refused, match="Quattro occhi"):  # Sara ha approvato
        executor.confirm(folder, p["id"], SPEC, "180", gw, NOW, CTX, "app", True)
    with pytest.raises(executor.Refused, match="riscrivi il valore nuovo"):
        executor.confirm(folder, p["id"], SEN, "18", gw, NOW, CTX, "app", True)
    assert gw.real_writes == []


def test_confirm_rereads_google_and_expires(folder, writing_on):
    gw = FakeGateway()
    p = prepared(folder, gw)
    gw.value = 170  # qualcuno l'ha cambiato a mano dopo l'anteprima
    with pytest.raises(executor.Refused, match="Non applico niente"):
        executor.confirm(folder, p["id"], SEN, "180", gw, NOW, CTX, "app", True)
    gw.value = 150
    p2 = executor.prepare(folder, "X-1", gw, "Claude", NOW, CTX)
    with pytest.raises(executor.Refused, match="scaduta"):
        executor.confirm(folder, p2["id"], SEN, "180", gw, NOW + timedelta(minutes=16), CTX,
                         "app", True)
    assert gw.real_writes == []


def test_writing_off_stops_before_google(folder):
    gw = FakeGateway()
    p = prepared(folder, gw)
    with pytest.raises(executor.Refused, match="scrittura è spenta"):
        executor.confirm(folder, p["id"], SEN, "180", gw, NOW, CTX, "app", True)
    assert gw.real_writes == []
    assert executor._read(folder)[0]["status"] == "bloccata"


def test_no_reauthentication_no_write(folder, writing_on):
    gw = FakeGateway()
    p = prepared(folder, gw)
    with pytest.raises(executor.Refused, match="rifare l'accesso Google"):
        executor.confirm(folder, p["id"], SEN, "180", gw, NOW, CTX, "app", False)
    assert gw.real_writes == []


def test_full_path_applies_once_and_logs(folder, writing_on):
    gw = FakeGateway()
    p = prepared(folder, gw)
    done = executor.confirm(folder, p["id"], SEN, "180", gw, NOW, CTX, "app", True)
    assert gw.real_writes == [False] and done["confirmed_by"] == "Marco"
    e = register.read(folder)[0]
    assert e["status"] == "applicata" and e["decided_by"] == "Sara"  # chi ha approvato resta
    assert "150 → 180" in e["note"] and "(Marco)" in e["note"]
    with pytest.raises(executor.Refused, match="già usata"):  # una conferma, una modifica
        executor.confirm(folder, p["id"], SEN, "180", gw, NOW, CTX, "app", True)


# ---------- nell'app: anteprima, pagina di conferma, nessuna scrittura ----------

def test_app_path_prepares_and_stops_before_google(folder):
    from fastapi.testclient import TestClient

    from copilota.web.app import app

    register.add(folder, entry())
    gw = FakeGateway()
    app.state.data_root, app.state.google_gateway = folder.parent, gw
    try:
        c = TestClient(app)
        url = "/a/demo/1000000001/registro/X-1/anteprima"
        assert c.post(url, follow_redirects=False).headers["location"].startswith("/entra")
        c.post("/entra", data={"name": "Marco", "role": "senior"})
        r = c.post(url, follow_redirects=False)
        page_url = r.headers["location"]
        assert page_url.startswith("/esegui/demo/")
        page = c.get(page_url).text
        assert "Adesso su Google" in page and "150" in page and "180" in page
        assert "riscrivi il valore nuovo" in page and "la scrittura è spenta" in page
        r = c.post(page_url, data={"typed": "180"})
        assert "scrittura è spenta" in r.text
        assert gw.real_writes == [] and register.read(folder)[0]["status"] == "approvata"
    finally:
        del app.state.data_root, app.state.google_gateway


# ---------- hook: Claude non arriva alla conferma ----------

def _hook():
    path = Path(__file__).parent.parent / "hooks" / "blocca_conferme.py"
    spec = importlib.util.spec_from_file_location("blocca_conferme", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_hook_blocks_claude_from_confirming():
    h = _hook()
    assert h.blocked("Bash", {"command": "curl -X POST http://127.0.0.1:8010/esegui/x/abc"})
    assert h.blocked("PowerShell", {"command": "python -c 'executor.confirm(...)'"})
    assert h.blocked("mcp__Claude_Browser__navigate", {"url": "http://localhost:8010/esegui/x/1"})
    assert h.blocked("Bash", {"command": "echo $GOOGLE_ADS_WRITE_REFRESH_TOKEN"})
    assert not h.blocked("Bash", {"command": "python -m pytest -q"})
    assert not h.blocked("Edit", {"file_path": "C:/repo/src/copilota/executor.py",
                                  "old_string": "executor.confirm", "new_string": "x"})


def test_only_specialist_and_senior_roles():
    from copilota import roles

    assert set(roles.roles()) == {"specialist", "senior"}
    # voci scritte prima del 30/11 con «Advertiser»: valgono come «puoi farlo»
    assert not roles.needs_approval("Advertiser") and not roles.needs_approval("")
    assert roles.needs_approval("Specialist") and roles.needs_approval("Senior")
    assert roles.decode(roles.encode(User("Anna", "advertiser")), Path("/non/esiste")) is None
