from datetime import date

from fastapi.testclient import TestClient

from copilota.rules import evaluate, platform_rule, platform_rules
from copilota.web.app import app


def test_every_platform_rule_has_official_source_and_date():
    rules = platform_rules(date(2026, 11, 27))
    assert {r["platform"] for r in rules} == {"google", "meta"}
    for r in rules:
        assert r["fonte"].startswith(("https://support.google.com/",
                                      "https://www.facebook.com/business/help/"))
        assert isinstance(r["verificata"], date) and r["regola"] and r["copilota"]
    assert platform_rule("meta.modifiche_significative")["bloccante"] is True


def test_rules_need_a_check_every_three_months():
    checked = platform_rules(date(2026, 11, 27))[0]["verificata"]
    assert not any(r["stale"] for r in platform_rules(checked))
    assert all(r["stale"] for r in platform_rules(date(2027, 3, 1)))


def test_learning_exclusion_cites_meta():
    _, conds = evaluate("rinnova_creativita", {"in_apprendimento": True})
    learning = next(c for c in conds if c.exclusion)
    assert learning.source and learning.source["platform_label"] == "Meta"


def test_rules_page_lists_platform_rules():
    page = TestClient(app).get("/regole").text
    assert "Vincoli tecnici delle piattaforme" in page and "Fonte ufficiale" in page
    assert "https://www.facebook.com/business/help/316478108955072" in page


def test_waiting_rules_cover_the_orphan_actions():
    """Ogni azione di regole.yaml ha almeno una proposta che la propone (anche se aspetta i
    dati); quelle in attesa dicono cosa manca e come fare il controllo in chat."""
    from copilota.rules import _rules, proposals, waiting_rules

    r = _rules()
    used = {p.get("azione") for p in proposals().values()}
    no_rule = {"conversioni_capi_offline_customer_match", "fatturazione_accessi_impostazioni_account",
               "eliminazione"}  # vietate o fuori dal Copilota
    assert set(r["azioni"]) - used - no_rule == set()
    w = waiting_rules()
    assert len(w) == 7 and all(p["dati_necessari"] and p["chiedi_in_chat"] for p in w.values())
    assert "clienti_esistenti_prospecting" in waiting_rules("meta")
    assert "clienti_esistenti_prospecting" not in waiting_rules("google")
