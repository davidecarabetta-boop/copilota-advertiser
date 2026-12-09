"""Lettura di Google Ads con le API: query giuste e righe nelle tabelle del Copilota."""

from datetime import date

from copilota import gads_api
from copilota.data import SCHEMAS

TODAY = date(2026, 12, 9)


class FakeReader:
    """Risponde per risorsa del FROM, come farebbe search_stream; tiene le query ricevute."""

    def __init__(self, by_resource: dict[str, list[dict]]):
        self.by, self.queries = by_resource, []

    def rows(self, customer_id, gaql):
        self.queries.append((customer_id, gaql))
        resource = gaql.split(" FROM ", 1)[1].split()[0]
        return self.by.get(resource, [])


DAY = {"segments.date": "2026-11-20", "campaign.id": 23, "campaign.name": "Search Saldi",
       "campaign.advertising_channel_type": "SEARCH", "campaign.status": "ENABLED",
       "campaign.bidding_strategy_type": "TARGET_CPA",
       "campaign.bidding_strategy_system_status": "LIMITED_BY_BUDGET",
       "campaign.target_cpa.target_cpa_micros": 18_000_000,
       "campaign_budget.amount_micros": 150_000_000, "metrics.cost_micros": 120_500_000,
       "metrics.impressions": 1000, "metrics.clicks": 80, "metrics.conversions": 6.0,
       "metrics.conversions_value": 0.0,
       "metrics.search_budget_lost_impression_share": 0.40,
       "metrics.search_rank_lost_impression_share": 0.10}


def test_window_is_settled_and_changes_last_30_days():
    w = gads_api.Window.build(TODAY, 56)
    assert w.end == date(2026, 12, 8) and w.start == date(2026, 10, 14)
    assert w.settled_end == date(2026, 12, 2)  # senza gli ultimi 7 giorni
    assert (w.settled_end - w.settled_start).days == 29
    assert (TODAY - w.changes_start).days == 29


def test_every_query_fills_a_known_table():
    assert {q.table for q in gads_api.QUERIES} <= set(SCHEMAS)
    w = gads_api.Window.build(TODAY)
    for q in gads_api.QUERIES:
        gaql = q.gaql(w)
        assert gaql.startswith("SELECT ") and " FROM " in gaql
        assert "metrics." not in gaql or "segments.date" in gaql  # metriche sempre con periodo


def test_extract_maps_rows_to_copilota_tables():
    reader = FakeReader({
        "campaign": [DAY, {**DAY, "segments.date": "2026-11-21", "metrics.impressions": 0,
                           "metrics.search_budget_lost_impression_share": None}],
        "customer": [{"segments.conversion_action_name": "Lead form",
                      "segments.conversion_action_category": "SUBMIT_LEAD_FORM",
                      "metrics.conversions": 12.0, "segments.date": "2026-11-20",
                      "metrics.all_conversions_by_conversion_date": 0}],
        "search_term_view": [
            {"campaign.id": 23, "campaign.name": "Search Saldi",
             "search_term_view.search_term": "abiti usati", "search_term_view.status": "NONE",
             "metrics.impressions": 50, "metrics.clicks": 4, "metrics.cost_micros": 9_000_000,
             "metrics.conversions": 0.0}] * 2,
    })
    out = gads_api.extract(reader, "123-456-7890", TODAY)
    assert all(cid == "1234567890" for cid, _ in reader.queries)
    daily = out["ga_campaign_daily"][0]
    assert daily["cost"] == 120.5 and daily["budget"] == 150.0 and daily["campaign_id"] == "23"
    snap = out["campaign_snapshot"][0]
    assert snap["target_cpa"] == 18.0 and snap["target_source"] == "API Google"
    assert snap["bid_status"] == "LIMITED_BY_BUDGET" and snap["spend"] == 241.0
    assert snap["lost_is_budget_pct"] == 40.0  # pesata solo sui giorni con impression
    terms = out["ga_search_terms"]
    assert len(terms) == 1 and terms[0]["cost"] == 18.0 and terms[0]["clicks"] == 8
    assert out["ga_conversion_actions"][0]["conversions"] == 12.0
    assert out["offline_conversions_daily"] == []  # categoria non offline
    for table, rows in out.items():  # solo colonne dello schema
        for r in rows:
            assert set(r) == set(SCHEMAS[table]), table


def test_learning_and_experiments_become_do_not_touch():
    reader = FakeReader({
        "campaign": [
            {"campaign.id": 1, "campaign.name": "Nuova",
             "campaign.bidding_strategy_system_status": "LEARNING_NEW",
             "campaign.experiment_type": "BASE"},
            {"campaign.id": 2, "campaign.name": "Base in test",
             "campaign.bidding_strategy_system_status": "ENABLED",
             "campaign.experiment_type": "BASE"},
            {"campaign.id": 3, "campaign.name": "Tranquilla",
             "campaign.bidding_strategy_system_status": "ENABLED",
             "campaign.experiment_type": "BASE"}],
        "experiment_arm": [{"experiment_arm.campaigns": ["customers/9/campaigns/2"],
                            "experiment.status": "ENABLED"}],
    })
    rows = gads_api.extract(reader, "9", TODAY, tables=["object_status"])["object_status"]
    by = {r["campaign_id"]: r for r in rows}
    assert set(by) == {"1", "2"}
    assert by["1"]["learning"] and not by["1"]["in_test"]
    assert by["2"]["in_test"] and not by["2"]["learning"]


def test_change_history_reads_budget_before_and_after():
    reader = FakeReader({"change_event": [{
        "change_event.change_date_time": "2026-11-09 10:12:00",
        "change_event.change_resource_type": "CAMPAIGN_BUDGET",
        "change_event.resource_change_operation": "UPDATE",
        "change_event.changed_fields": ["amount_micros"],
        "change_event.old_resource.campaign_budget.amount_micros": 150_000_000,
        "change_event.new_resource.campaign_budget.amount_micros": 100_000_000,
        "change_event.client_type": "GOOGLE_ADS_WEB_CLIENT",
        "change_event.campaign": "customers/9/campaigns/23", "campaign.name": "Search Saldi"}]})
    row = gads_api.extract(reader, "9", TODAY, tables=["change_events"])["change_events"][0]
    assert row["date"] == "2026-11-09" and row["object_id"] == "23"
    assert (row["change"], row["old_value"], row["new_value"]) == ("budget", "150.0", "100.0")


def test_merge_replaces_only_that_account():
    old = [{"account_id": "111", "x": 1}, {"account_id": "act_9", "x": 2}]
    new = [{"account_id": "111", "x": 3}]
    assert gads_api.merge(old, new, "111") == [{"account_id": "act_9", "x": 2},
                                               {"account_id": "111", "x": 3}]
