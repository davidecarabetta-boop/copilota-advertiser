"""E-commerce (vendita con valore): target ROAS, linea dal nome prodotto, riscontro con GA4."""

from datetime import date, timedelta

from copilota.config import load_thresholds
from copilota.diagnosis import BAD, INFO, OK, diagnose
from copilota.rules import line_of
from copilota.selection import select
from copilota.signals import Status, check_account
from copilota.tasks import MAX_MERGE_TASKS, build_plan

TH = load_thresholds()
ACC = {"account_id": "g", "platform": "google", "client": "SHOP", "name": "Shop",
       "objective": "vendita_con_valore"}
END = date(2026, 11, 22)


class FakeSource:
    def __init__(self, **t):
        self.t = t

    def read(self, table):
        if table not in self.t:
            raise FileNotFoundError(table)
        return self.t[table]


def snap(cid, name, spend, value, troas, basis="profitto", lost_b=0.0):
    return {"account_id": "g", "platform": "google", "campaign_id": cid, "campaign_name": name,
            "campaign_type": "PERFORMANCE_MAX", "bidding": "MAXIMIZE_CONVERSION_VALUE",
            "bid_status": "ENABLED", "date_from": date(2026, 10, 17),
            "date_to": date(2026, 11, 15), "spend": spend, "conversions": 100.0,
            "conversions_value": value, "target_cpa": None, "target_roas": troas,
            "target_source": "piattaforma", "budget_daily": 100.0, "budget_planned_month": None,
            "pacing_pct": None, "lost_is_budget_pct": lost_b, "lost_is_rank_pct": 40.0,
            "frequency": None, "value_basis": basis}


def test_line_of_groups_search_and_dsa_of_the_same_product():
    assert line_of("Motoseghe_NEW") == line_of("Motoseghe_NEW_DSA") == "MOTOSEGHE"
    assert line_of("POTATORI_DSA_NEW") == line_of("POTATORI_NEW")
    assert line_of("IT_ita|LF|AUTO_B2C|GOO|PMAX|x") == "AUTO_B2C"  # naming Rattix invariato


def test_roas_below_target_is_selected_with_impact():
    src = FakeSource(campaign_snapshot=[
        snap("1", "PMax olive", 10000, 25000, 4.0),     # ROAS 2.5: -38%, sotto target
        snap("2", "PMax giardino", 10000, 38000, 4.0),  # ROAS 3.8: -5%, dentro tolleranza
        snap("3", "PMax cucina", 5000, 25000, 4.0, lost_b=40),  # in target, frenata dal budget
    ])
    r = select(src, ACC, TH, {})
    assert [c["campaign_id"] for c in r["below"]] == ["1"]
    assert round(r["below"][0]["impact"]) == 10000 - 25000 / 4.0
    assert [c["campaign_id"] for c in r["scale"]] == ["3"]
    assert r["scale"][0]["extra_value"] == 25000 * 0.2
    assert [c["campaign_id"] for c in r["ok"]] == ["2"]


def test_roas_diagnosis_uses_roas_and_ga4():
    src = FakeSource(campaign_snapshot=[snap("1", "PMax olive", 10000, 25000, 4.0)],
                     ga4_campaign_sales=[{"campaign_id": "1", "transactions": 60,
                                          "revenue": 48000.0}])
    c = select(src, ACC, TH, {})["below"][0]
    found = {f.text: f for f in diagnose(src, c, TH, None, [])}
    target = next(f for t, f in found.items() if t.startswith("Rendimento"))
    assert target.state == BAD and "ROAS sul margine 2.50" in target.detail
    ga4 = found["Vendite della campagna in GA4 (riscontro fuori da Google)"]
    assert ga4.state == INFO and "60 ordini" in ga4.detail


def _daily(conv_per_day: float, days: int = 30):
    return [{"date": END - timedelta(days=i), "account_id": "g", "campaign_id": "1",
             "campaign_name": "PMax olive", "campaign_type": "PERFORMANCE_MAX",
             "status": "ENABLED", "bidding_strategy": "MAXIMIZE_CONVERSION_VALUE",
             "budget": 100.0, "cost": 100.0, "impressions": 1000, "clicks": 50,
             "conversions": conv_per_day, "conversions_value": 400.0} for i in range(days)]


def _source(platform_conv: float, ga4_orders: int):
    return FakeSource(
        ga_campaign_daily=_daily(platform_conv), meta_ad_daily=[], meta_campaigns=[],
        offline_conversions_daily=[], backend_daily=[], ga_conversion_actions=[],
        tracking_status=[{"account_id": "g", "enhanced_conversions": True,
                          "capi_active": None, "capi_coverage_pct": None,
                          "consent_mode_v2": True, "consent_rate_pct": None,
                          "consent_rate_prev_pct": None, "optimization_event": "Profit",
                          "crm_quality_feedback": None, "crm_last_upload": None,
                          "customer_match_updated": None,
                          "verified_on": END - timedelta(days=10), "verified_by": ""}],
        campaign_snapshot=[snap("1", "PMax olive", 3000, 9000, 4.0)],
        ga4_daily=[{"date": END - timedelta(days=i), "client": "SHOP", "source": "google",
                    "sessions": 1000, "transactions": ga4_orders, "revenue": 1000.0}
                   for i in range(30)])


def test_ga4_reconciliation_replaces_crm_for_ecommerce():
    checks = {c.name: c for c in check_account(_source(13, 10), ACC, TH)}
    assert "Riconciliazione con CRM" not in checks
    assert checks["Riconciliazione con GA4"].status == Status.GREEN  # +30%: attribuzione
    assert checks["Conversione di ottimizzazione"].status == Status.GREEN  # tutto sul margine
    checks = {c.name: c for c in check_account(_source(17, 10), ACC, TH)}
    assert checks["Riconciliazione con GA4"].status == Status.YELLOW  # +70%: da controllare
    checks = {c.name: c for c in check_account(_source(25, 10), ACC, TH)}
    red = checks["Riconciliazione con GA4"]
    assert red.status == Status.RED and red.blocking


def test_many_merge_groups_become_one_task():
    pairs = [(f"PROD{i}_NEW", f"PROD{i}_NEW_DSA") for i in range(MAX_MERGE_TASKS + 2)]
    camps = [{"name": n, "conversions": 5, "type": "SEARCH",
              "bidding": "MAXIMIZE_CONVERSION_VALUE"} for p in pairs for n in p]
    from copilota.signals import Check
    check = Check("g", "Volume", "Conversioni per campagna", Status.YELLOW, "",
                  False, {"campaigns": camps, "min_conv": 30})
    plan = build_plan({**ACC, "objective": "vendita_con_valore"}, [check], [])
    merges = [t for t in plan.tasks if t.title.startswith("Accorpa")]
    assert len(merges) == 1 and f"{len(pairs)} gruppi" in merges[0].title
    assert OK  # import usato
