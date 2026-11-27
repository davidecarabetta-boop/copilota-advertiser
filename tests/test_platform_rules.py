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
