import re
import shutil

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from copilota.data import SAMPLE_DIR, CsvSource
from copilota.web.app import app, client_dir


@pytest.fixture
def client(tmp_path):
    shutil.copytree(SAMPLE_DIR, tmp_path / "demo")
    app.state.data_root = tmp_path
    yield TestClient(app), tmp_path / "demo"
    del app.state.data_root


def test_pages_render(client):
    c, _ = client
    home = c.get("/")  # porta al primo account
    assert "Da fare" in home.text and "DEMO Auto (test)" in home.text
    google = c.get("/a/demo/1000000001").text
    assert "Tocca a te" in google and "Cosa succede" in google and "Non fare" in google
    meta = c.get("/a/demo/act_1000000002").text
    assert "è bloccato" in meta and "Copia il testo" in meta and "Oggetto: [Copilota]" in meta
    assert "Sostituisci la creatività" not in meta  # bloccato: solo il ticket
    for tab in ("dati", "segnali", "creativita"):
        assert c.get(f"/a/demo/act_1000000002?tab={tab}").status_code == 200
    for path in ("/c/demo/crm", "/c/demo/concetti", "/c/demo/tracciamento"):
        assert c.get(path).status_code == 200
    # due viste separate: adv (piattaforma contro il target) e business (CRM contro i KPI)
    adv = c.get("/c/demo/campagne?account=1000000001").text
    business = c.get("/c/demo/business?account=1000000001").text
    assert "Campagne · Adv" in adv and "Qualità dei lead, dal CRM" not in adv
    assert "Campagne · Business" in business and "Rispetto al target" not in business
    for page_ in (adv, business):  # interruttore tra i due livelli, stesso account
        assert 'class="switch"' in page_
        assert "/c/demo/business?account=1000000001" in page_
        assert "/c/demo/campagne?account=1000000001" in page_
    past = c.get("/a/demo/1000000001?tab=segnali&al=2026-11-10").text
    assert "stai guardando il 2026-11-10" in past and "Il 10/11" in past and "Il 21/11" not in past
    assert c.get("/a/demo/nessuno").status_code == 404


def test_all_clients_page(client, tmp_path):
    c, _ = client
    shutil.copytree(SAMPLE_DIR, tmp_path / "altro")
    r = c.get("/", follow_redirects=False)
    assert r.headers["location"] == "/oggi"
    page_ = c.get("/oggi").text
    assert "Da fare oggi" in page_ and "su 2 clienti" in page_
    assert 'data-group-account="demo"' in page_ and 'data-group-account="altro"' in page_
    assert 'data-uid="demo-' in page_ and 'data-uid="altro-' in page_  # uid unici tra clienti
    assert "Esiti delle modifiche" in page_
    # i clienti si aprono in un clic: barra del cliente e elenco nella barra laterale
    assert 'href="/c/altro">Apri il cliente' in page_.replace('class="primary" ', '')
    assert "I tuoi clienti" in page_ and '<a href="/c/demo">' in page_


def test_unknown_client_404(client):
    c, _ = client
    assert c.get("/c/nessuno").status_code == 404
    for bad in ("..", "../demo", "demo/../..", ""):
        with pytest.raises(HTTPException):
            client_dir(bad)


def test_crm_upload_and_validation(client):
    c, folder = client
    good = "date,client,source,leads,qualified_leads,contracts\n2026-11-21,DEMO,google,10,4,1\n"
    r = c.post("/c/demo/crm", data={"text": good}, follow_redirects=False)
    assert r.status_code == 303 and "/c/demo?msg=" in r.headers["location"]
    assert len(CsvSource(folder).read("backend_daily")) == 1
    bad = "date,client,source,leads,qualified_leads,contracts\n2026-11-21,ALTRO,google,1,1,1\n"
    r = c.post("/c/demo/crm", data={"text": bad}, follow_redirects=False)
    assert "err=" in r.headers["location"]
    assert len(CsvSource(folder).read("backend_daily")) == 1  # non sovrascritto


def test_concepts_save(client):
    c, folder = client
    data = {"ad_id": ["m1", "m2"], "concept": ["garanzia", ""], "angle": ["servizio", ""],
            "format": ["video", ""], "confirmed": ["m1"]}
    c.post("/c/demo/concetti", data=data)
    rows = CsvSource(folder).read("creative_concepts")
    assert rows == [{"ad_id": "m1", "concept": "garanzia", "angle": "servizio",
                     "format": "video", "confirmed": True}]


def test_tracking_save(client):
    c, folder = client
    data = {"1000000001__enhanced_conversions": "no", "1000000001__consent_rate_pct": "71,5",
            "1000000001__crm_last_upload": "2026-11-01",
            "act_1000000002__capi_active": "si"}
    c.post("/c/demo/tracciamento", data=data)
    t = {r["account_id"]: r for r in CsvSource(folder).read("tracking_status")}
    assert t["1000000001"]["enhanced_conversions"] is False
    assert t["1000000001"]["consent_rate_pct"] == 71.5
    assert t["act_1000000002"]["capi_active"] is True
    assert t["act_1000000002"]["consent_mode_v2"] is None


def test_register_actions(client):
    from datetime import date

    from copilota import register

    c, folder = client
    def e(iid, kind, decides, title, cid="1"):
        return {"id": iid, "created": date(2026, 11, 23), "account_id": "1000000001",
                "platform": "google", "campaign_id": cid, "campaign_name": f"pmax_{cid}",
                "kind": kind, "title": title, "why": "budget cambiato", "expected": "",
                "decides": decides, "status": "proposta", "decided": None, "applied": None,
                "check_after_days": 14, "until": date(2099, 1, 1), "baseline": "",
                "result": "", "note": ""}

    register.add(folder, e("T-0", "da_non_toccare", "Regola", "Blocco PMax"))
    register.add(folder, e("T-1", "modifica", "Specialist", "Rivedi il target"))
    register.add(folder, e("T-2", "modifica", "Advertiser", "Aggiungi asset", "2"))
    register.add(folder, e("T-3", "modifica", "Advertiser", "Negative", "1"))  # campagna bloccata
    def group_of(page, title):
        """Gruppo della riga dell'elenco con quel titolo (mine, decide, hold, later)."""
        m = re.search(r'data-group="(\w+)"[^>]*>\s*<span class="sev \w+"></span>\s*'
                      r'<span class="t">' + re.escape(title), page)
        return m and m[1]

    page = c.get("/a/demo/1000000001").text  # porta a /c/demo?account=...
    assert group_of(page, "pmax_1") == "hold"  # il blocco
    assert group_of(page, "Rivedi il target") == "decide" and "Decide: Specialist" in page
    assert group_of(page, "Aggiungi asset") == "mine"
    assert group_of(page, "Negative") == "later"  # campagna bloccata: non è tra le cose di oggi
    url = "/a/demo/1000000001/registro/T-1"
    r = c.post(url, data={"action": "approva"}, follow_redirects=False)  # senza nome: si entra
    assert r.headers["location"].startswith("/entra")
    c.post("/entra", data={"name": "Anna", "role": "advertiser", "back": "/oggi"})
    r = c.post(url, data={"action": "applicata"})  # non ancora approvata
    assert "non si pu" in r.text and register.read(folder)[1]["status"] == "proposta"
    r = c.post(url, data={"action": "approva"})  # la decide lo specialist
    assert "la decide Specialist" in r.text and register.read(folder)[1]["status"] == "proposta"
    c.post("/entra", data={"name": "Sara", "role": "specialist", "back": "/oggi"})
    c.post(url, data={"action": "approva", "note": "ok specialist"})
    e1 = register.read(folder)[1]
    assert e1["status"] == "approvata" and e1["decided_by"] == "Sara" and "(Sara)" in e1["note"]
    c.post("/a/demo/1000000001/registro/T-2", data={"action": "fatta"})
    assert register.read(folder)[2]["status"] == "applicata"
    page = c.get("/c/demo").text  # applicata: ora è tra le cose da non toccare
    assert "Modifica appena fatta" in page
    assert c.post("/a/demo/act_1000000002/registro/T-1",
                  data={"action": "approva"}).status_code == 404  # altro account


def test_outcome_shown_when_check_is_due(client):
    """Modifica applicata da più dei giorni di verifica: esito calcolato, risultato precompilato."""
    from datetime import date

    from copilota import register

    c, folder = client
    register.add(folder, {
        "id": "E-1", "created": date(2026, 11, 1), "account_id": "1000000001",
        "platform": "google", "campaign_id": "g2", "campaign_name": "PMax", "kind": "modifica",
        "title": "Budget PMax +20%", "why": "perde quota per budget", "expected": "",
        "decides": "Advertiser", "status": "applicata", "decided": date(2026, 11, 7),
        "applied": date(2026, 11, 7), "check_after_days": 7, "until": None, "baseline": "",
        "result": "", "note": ""})
    page_ = c.get("/c/demo").text
    assert "Esito calcolato" in page_ and "Resto dell&#39;account" in page_
    assert re.search(r'name="result"[^>]*value="(Ha funzionato|Peggiorato|Nessun effetto|'
                     r'Non giudicabile)\. Conversioni', page_)
    # chiusa la verifica, l'esito resta tra gli "Esiti delle modifiche"
    c.post("/entra", data={"name": "Anna", "role": "advertiser"})
    c.post("/a/demo/1000000001/registro/E-1", data={"action": "verificata", "result": "ok"})
    page_ = c.get("/c/demo").text
    assert 'data-group="esito"' in page_ and "Esito calcolato" in page_


def test_creative_assets_table(tmp_path):
    """Le creatività importate compaiono nella pagina Creatività con l'immagine."""
    import shutil

    from fastapi.testclient import TestClient

    from copilota.data import SAMPLE_DIR, write_table
    from copilota.web import app as webapp

    folder = tmp_path / "demo"
    shutil.copytree(SAMPLE_DIR, folder)
    acc = next(r for r in webapp.CsvSource(folder).read("accounts") if r["platform"] == "meta")
    ad = next(r for r in webapp.CsvSource(folder).read("meta_ad_daily")
              if r["account_id"] == acc["account_id"])
    name = "a" * 32 + ".jpg"
    (folder / "creativita").mkdir()
    (folder / "creativita" / name).write_bytes(b"\xff\xd8\xff")
    write_table(folder, "meta_ad_creatives", [{
        "account_id": acc["account_id"], "ad_id": ad["ad_id"], "creative_id": "c1",
        "format": "statico", "title": "Titolo vero", "body": "", "link_url": "", "cta": "",
        "n_images": 3, "image_file": name}])
    webapp.app.state.data_root = tmp_path
    try:
        client = TestClient(webapp.app)
        page = client.get(f"/c/demo/creativita?account={acc['account_id']}").text
        assert "Annunci e creatività" in page and "Titolo vero" in page and name in page
        assert client.get(f"/c/demo/creativita/img/{name}").status_code == 200
        assert client.get("/c/demo/creativita/img/..%2Faccounts.csv").status_code == 404
    finally:
        del webapp.app.state.data_root


def test_users_file_limits_login(client, tmp_path):
    """Con data/utenti.yaml entra solo chi è nel file, con il suo ruolo."""
    c, folder = client
    users = folder.parent / "utenti.yaml"
    users.write_text("- {nome: Sara, ruolo: senior}" + chr(10), encoding="utf-8")
    r = c.post("/entra", data={"name": "Intruso", "role": "senior"}, follow_redirects=False)
    assert "msg=" in r.headers["location"]
    c.post("/entra", data={"name": "Sara", "role": "senior"})
    assert "Sara" in c.get("/oggi").text


def test_chat_finding_is_saved_only_if_numbers_check_out(client):
    from copilota.data import CsvSource

    c, folder = client
    c.post("/entra", data={"name": "Sara", "role": "specialist"})
    reply = ("diagnosi:\n  verifica: termini_ricerca\n  campagna_id: \"g2\"\n"
             "  periodo: {dal: 2026-10-23, al: 2026-11-21}\n  misura: 12\n"
             "  numeri: {spesa: 400}\n  sintesi: \"Il 12% di 400 € va su termini inutili.\"\n")
    url = "/c/demo/diagnosi"
    data = {"account": "1000000001", "back": "/c/demo/campagne?account=1000000001"}
    r = c.post(url, data={**data, "text": reply.replace("400 €", "500 €")})
    assert "Diagnosi non salvata" in r.text and "500" in r.text
    r = c.post(url, data={**data, "text": reply})
    assert "Diagnosi salvata" in r.text
    rows = CsvSource(folder).read("chat_findings")
    assert rows[0]["saved_by"] == "Sara" and rows[0]["measure"] == 12.0
