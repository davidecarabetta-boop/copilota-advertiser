import shutil
from datetime import date, timedelta

import pytest
import yaml
from fastapi.testclient import TestClient

from copilota import brief, register
from copilota.data import SAMPLE_DIR, CsvSource, write_table
from copilota.web.app import app

TODAY = date(2026, 11, 23)


def snap(cid, name, ctype, platform="google", budget=100.0, lost_b=30.0, spend=3000.0):
    acc = "1000000001" if platform == "google" else "act_1000000002"
    return {"account_id": acc, "platform": platform, "campaign_id": cid, "campaign_name": name,
            "campaign_type": ctype, "bidding": "MAXIMIZE_CONVERSIONS", "bid_status": "ENABLED",
            "date_from": date(2026, 10, 16), "date_to": date(2026, 11, 15), "spend": spend,
            "conversions": 100.0, "conversions_value": 0.0, "target_cpa": 20.0,
            "target_roas": None, "target_source": "piattaforma", "budget_daily": budget,
            "budget_planned_month": None, "pacing_pct": None, "lost_is_budget_pct": lost_b,
            "lost_is_rank_pct": 50.0, "frequency": None}


BRIEF = {
    "id": "T-BF", "titolo": "Promo", "scritto_da": "Advertiser", "data": TODAY,
    "periodo": {"dal": "2026-11-26", "al": "2026-12-07"}, "linea": "AUTO_B2C",
    "obiettivo": "Più contratti", "budget_extra": {"google": 1000, "meta": 500},
    "materiali": "", "testo": "",
    "richieste": [
        {"id": "R1", "tipo": "nuova_campagna", "piattaforma": "google",
         "campagna_tipo": "PERFORMANCE_MAX", "cosa": "PMax nuova"},
        {"id": "R2", "tipo": "budget_su", "piattaforma": "google",
         "campagna": "IT|LF|AUTO_B2C|GOO|SEA|pronta", "euro_al_giorno": 100,
         "cosa": "+100 €/giorno"},
        {"id": "R3", "tipo": "riattiva", "piattaforma": "meta", "oggetto": "BROAD",
         "cosa": "Riattiva BROAD"},
    ],
    "materiali_claude": {"google": {"titolo": "Testi"}},
}


@pytest.fixture
def folder(tmp_path):
    f = tmp_path / "demo"
    shutil.copytree(SAMPLE_DIR, f)
    write_table(f, "campaign_snapshot", [
        snap("p1", "IT|LF|AUTO_B2C|GOO|PMAX|promo", "PERFORMANCE_MAX"),
        snap("p2", "IT|LF|AUTO_B2C|GOO|PMAX|altra", "PERFORMANCE_MAX"),
        snap("s1", "IT|LF|AUTO_B2C|GOO|SEA|pronta", "SEARCH", budget=150.0, lost_b=39.0),
    ])
    register.add(f, {
        "id": "B-1", "created": TODAY, "account_id": "1000000001", "platform": "google",
        "campaign_id": "p1|p2", "campaign_name": "promo + altra", "kind": "da_non_toccare",
        "title": "Blocco PMax", "why": "budget dimezzati", "expected": "", "decides": "Regola",
        "status": "proposta", "decided": None, "applied": None, "check_after_days": None,
        "until": date(2026, 12, 3), "baseline": "", "result": "", "note": ""})
    (f / "briefs").mkdir()
    (f / "briefs" / "T-BF.yaml").write_text(yaml.safe_dump(BRIEF, allow_unicode=True),
                                           encoding="utf-8")
    return f


def test_brief_check_applies_the_rules(folder):
    r = brief.check(CsvSource(folder), brief.load(folder)[0], TODAY)
    out = {o.req["id"]: o for o in r["results"]}
    assert out["R1"].esito == "modificata" and "asset group" in out["R1"].proposta
    assert "senior" in out["R1"].proposta  # la PMax è bloccata: serve un'eccezione
    assert out["R2"].esito == "modificata" and "150 € → 180 €" in out["R2"].proposta
    assert out["R3"].esito == "sconsigliata"
    assert any("KPI" in o.titolo for o in r["prereq"])  # i dati di prova non hanno KPI
    steps = {s["title"]: s for s in r["steps"]}
    decision = next(s for t, s in steps.items() if t.startswith("Budget"))
    set_budget = next(s for t, s in steps.items() if t.startswith("Porta"))
    assert decision["kind"] == "decisione" and decision["decides"] == "Specialist"
    assert set_budget["depends"] == decision["id"] and set_budget["executor"] == "Specialist"
    prep = next(s for s in r["steps"] if s["kind"] == "preparazione")
    assert prep["status"] == "applicata"  # Claude l'ha già preparato
    ag = next(s for t, s in steps.items() if t.startswith("Aggiungi l'asset group"))
    assert prep["id"] in ag["depends"].split("|")


def test_pipeline_goes_to_register_and_waits_for_decisions(folder, tmp_path):
    app.state.data_root = tmp_path
    try:
        c = TestClient(app)
        page = c.get("/c/demo/brief").text
        assert "Crea la pipeline nel registro" in page and "Si fa, ma diversamente" in page
        assert c.get("/c/demo/scheda").status_code == 200
        c.post("/c/demo/brief/T-BF/pipeline")
        log = register.read(folder)
        steps = [e for e in log if e["pipeline"] == "T-BF"]
        assert steps and "Vai a Da fare" in c.get("/c/demo/brief").text
        assert brief.create_pipeline(folder, steps) == 0  # non duplica
        decision = next(e for e in steps if e["title"].startswith("Budget"))
        set_budget = next(e for e in steps if e["title"].startswith("Porta"))
        assert [b["id"] for b in register.blockers(set_budget, log)] == [decision["id"]]
        register.apply_action(folder, decision["id"], "approva", TODAY)
        assert register.blockers(set_budget, register.read(folder)) == []
        todo = c.get("/c/demo").text
        assert "passo" in todo and "Decide: Specialist" in todo
    finally:
        del app.state.data_root


def test_brief_label():
    promo = brief.label(BRIEF)
    assert promo == {"id": "T-BF", "text": "Promo", "kind": "promo", "until": date(2026, 12, 7)}
    bf = brief.label({**BRIEF, "titolo": "Black Friday: auto in pronta consegna"})
    assert bf["text"] == "Black Friday"  # il titolo fino ai due punti
    assert brief.label({**BRIEF, "etichetta": "BF"})["text"] == "BF"
    general = brief.label({"id": "G-1", "titolo": "Strategia Q1", "periodo": {"dal": "2027-01-01"}})
    assert general["kind"] == "generale" and general["until"] is None
    assert brief.label({**BRIEF, "tipo": "generale"})["until"] is None


def test_labels_and_brief_filter_in_todo(folder, tmp_path):
    """Ogni riga dice da dove nasce: il brief (con la fine della promo) o il Copilota."""
    app.state.data_root = tmp_path
    try:
        c = TestClient(app)
        c.post("/c/demo/brief/T-BF/pipeline")
        page = c.get("/c/demo").text
        assert 'data-brief="T-BF"' in page and 'data-brief="copilota"' in page
        assert '<span class="lbl promo">Promo · fino al 07/12</span>' in page
        assert '<span class="lbl copilota">Copilota</span>' in page
        assert "data-f-brief" in page and "Lavoro ordinario (Copilota)" in page
        oggi = c.get("/oggi").text
        assert 'data-brief="DEMO:T-BF"' in oggi
    finally:
        del app.state.data_root


def test_general_brief_has_no_end(folder, tmp_path):
    """Un brief generale (senza fine) si controlla: niente blocco né ritorno al budget di
    partenza, il risultato si guarda dopo il primo mese."""
    general = {**BRIEF, "id": "T-GEN", "titolo": "Strategia lead qualificati", "tipo": "generale",
               "periodo": {"dal": "2026-12-01"}}
    general.pop("budget_extra")
    r = brief.check(CsvSource(folder), general, TODAY)
    assert r["kind"] == "generale" and r["end"] is None
    kinds = [s["kind"] for s in r["steps"]]
    titles = " ".join(s["title"] for s in r["steps"])
    assert "da_non_toccare" not in kinds and "Fine promo" not in titles
    assert "estensione promozione" not in titles and "promo" not in r["summary"]
    result = next(s for s in r["steps"] if s["title"].startswith("Risultato"))
    assert result["start"] == date(2026, 12, 1) + timedelta(days=60)  # 30 + maturazione
    assert not any("all'inizio" in o.titolo or "La promo" in o.titolo for o in r["prereq"])
    # anche la pagina
    (folder / "briefs" / "T-GEN.yaml").write_text(yaml.safe_dump(general, allow_unicode=True),
                                                    encoding="utf-8")
    app.state.data_root = tmp_path
    try:
        page = TestClient(app).get("/c/demo/brief?id=T-GEN").text
        assert "brief generale, dal 01/12" in page
    finally:
        del app.state.data_root


def test_unknown_request_is_not_ignored(folder):
    """Un tipo di richiesta senza regola in regole.yaml → brief diventa «non so» e un passo."""
    b = {**BRIEF, "richieste": BRIEF["richieste"] + [
        {"id": "R9", "tipo": "nuovo_pubblico", "piattaforma": "meta", "cosa": "Lookalike 1%"}]}
    r = brief.check(CsvSource(folder), b, TODAY)
    unknown = [o for o in r["results"] if o.esito == "non_so"]
    assert [o.titolo for o in unknown] == ["Lookalike 1%"]
    assert unknown[0].label == "Il Copilota non sa giudicarla"
    assert "1 da far valutare allo specialist" in r["summary"]
    step = next(s for s in r["steps"] if "Lookalike 1%" in s["title"])
    assert step["decides"] == "Specialist" and step["kind"] == "decisione"


def test_brief_rules_come_from_regole_yaml():
    from copilota.rules import action, brief_rules
    R = brief_rules()
    assert set(R["richieste"]) == {"nuova_campagna_google", "nuova_campagna_meta",
                                   "budget_su", "riattiva"}
    assert R["richieste"]["budget_su"]["passo"] == "azioni.budget_giornaliero.variazione_max_pct"
    assert action("budget_giornaliero")["variazione_max_pct"] == 20
