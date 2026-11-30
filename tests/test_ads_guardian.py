"""Aggancio ad Ads Guardian: spento finché la config non è completa, e senza effetti a valle."""

from datetime import date

from copilota import ads_guardian as ag

TODAY = date(2026, 11, 29)


class Csv:
    def __init__(self, **t):
        self.t = t

    def read(self, table):
        if table not in self.t:
            raise FileNotFoundError(table)
        return self.t[table]


def snap(cid, spend, target=None, source="piattaforma"):
    return {"account_id": "g", "platform": "google", "campaign_id": cid, "campaign_name": cid,
            "campaign_type": "SEARCH", "bidding": "", "bid_status": "ENABLED",
            "date_from": date(2026, 10, 23), "date_to": date(2026, 11, 21), "spend": spend,
            "conversions": 10.0, "conversions_value": 0.0, "target_cpa": target,
            "target_roas": None, "target_source": source, "budget_daily": 50.0,
            "budget_planned_month": None, "pacing_pct": None, "lost_is_budget_pct": None,
            "lost_is_rank_pct": None, "frequency": None, "value_basis": ""}


def test_shipped_config_is_off_and_lists_what_is_missing():
    cfg = ag.load_config()
    assert cfg["attivo"] is False
    missing = ag.missing_fields(cfg, "campaign_snapshot")
    assert "bigquery.progetto" in missing and "tabelle.campaign_snapshot.campi.spend" in missing


def test_layered_source_falls_back_when_off():
    own = Csv(campaign_snapshot=[snap("1", 100.0)], accounts=[{"account_id": "g"}])
    src = ag.LayeredSource(own, ag.AdsGuardianSource(["g"], TODAY))
    assert src.read("campaign_snapshot") == own.t["campaign_snapshot"]
    assert src.read("accounts") == own.t["accounts"]
    assert src.read("ag_alerts") == []  # tabelle solo di Ads Guardian: vuote, non un errore
    assert "spento" in src.notes["campaign_snapshot"]


def test_ads_guardian_values_win_and_copilota_fills_the_rest():
    own = [snap("1", 100.0, target=20.0), snap("2", 50.0)]
    from_ag = [{"account_id": "g", "campaign_id": "1", "spend": 120.0, "target_cpa": 18.0,
                "pacing_pct": None}]
    merged = {r["campaign_id"]: r for r in ag.merge_snapshot(from_ag, own)}
    assert merged["1"]["spend"] == 120.0 and merged["1"]["target_cpa"] == 18.0
    assert merged["1"]["target_source"] == "Ads Guardian"
    assert merged["1"]["budget_daily"] == 50.0  # Ads Guardian non ce l'ha: resta il nostro
    assert merged["2"]["spend"] == 50.0  # campagna che Ads Guardian non ha


def test_snapshot_query_uses_the_settled_window():
    cfg = {"bigquery": {"progetto": "p", "dataset": "d", "giorni_assestamento": 7,
                        "giorni_finestra": 30},
           "tabelle": {"campaign_snapshot": {"tabella": "t", "data": "day", "campi": {
               "account_id": "acc", "platform": "plat", "campaign_id": "cid",
               "campaign_name": "cname", "spend": "cost", "conversions": "conv",
               "target_cpa": "tcpa"}}}}
    assert ag.missing_fields(cfg, "campaign_snapshot") == []
    sql, params = ag.build_query(cfg, "campaign_snapshot", ["g"], TODAY)
    assert "`p.d.t`" in sql and "SUM(cost) AS spend" in sql and "AS target_cpa" in sql
    assert params["end"] == date(2026, 11, 22) and params["start"] == date(2026, 10, 24)
