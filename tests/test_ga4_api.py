"""Lettura di GA4 con la Data API: report giusti e righe nelle tabelle del Copilota."""

from datetime import date

from copilota import ga4_api
from copilota.data import SCHEMAS

TODAY = date(2026, 12, 9)
ACC = [{"account_id": "9426910070", "platform": "google", "client": "AGRIEURO"},
       {"account_id": "act_1", "platform": "meta", "client": "AGRIEURO"}]


class FakeReader:
    def __init__(self):
        self.bodies = []

    def run(self, property_id, body):
        self.bodies.append((property_id, body))
        dims = [d["name"] for d in body["dimensions"]]
        if dims == ["date"]:
            return [{"date": "20261120", "sessions": "100", "transactions": "3",
                     "purchaseRevenue": "250.456"}]
        return [{"sessionCampaignId": "176", "sessionCampaignName": "PMax olive",
                 "sessions": "50", "transactions": "2", "purchaseRevenue": "120"},
                {"sessionCampaignId": "(not set)", "sessionCampaignName": "(not set)",
                 "sessions": "5", "transactions": "0", "purchaseRevenue": "0"}]


def test_extract_daily_and_campaign_sales():
    reader = FakeReader()
    out = ga4_api.extract(reader, {"ga4_property_id": "257691543"}, ACC, TODAY)
    day = out["ga4_daily"][0]
    assert day == {"date": "2026-11-20", "client": "AGRIEURO", "source": "google",
                   "sessions": 100, "transactions": 3, "revenue": 250.46}
    sales = out["ga4_campaign_sales"]
    assert len(sales) == 1 and sales[0]["account_id"] == "9426910070"
    assert (sales[0]["date_from"], sales[0]["date_to"]) == ("2026-11-03", "2026-12-02")
    for table, rows in out.items():
        for r in rows:
            assert set(r) == set(SCHEMAS[table]), table
    # sempre filtrato sulle sorgenti a pagamento
    for _, body in reader.bodies:
        assert body["dimensionFilter"]["filter"]["inListFilter"]["values"] == ["google / cpc"]


def test_no_property_no_reads():
    reader = FakeReader()
    assert ga4_api.extract(reader, {"ga4_property_id": ""}, ACC, TODAY) == {}
    assert reader.bodies == []


def test_meta_source_when_configured():
    reader = FakeReader()
    profile = {"ga4_property_id": "1", "ga4_sorgenti": {"meta": ["facebook / paid"]}}
    out = ga4_api.extract(reader, profile, ACC, TODAY)
    assert [r["source"] for r in out["ga4_daily"]] == ["meta"]
    assert "ga4_campaign_sales" not in out  # le campagne GA4 per id valgono solo per Google


def test_assign_accounts_with_more_google_accounts():
    rows = [{"campaign_id": "1", "account_id": "a"}, {"campaign_id": "9", "account_id": "a"}]
    camps = [{"campaign_id": "1", "account_id": "b"}]
    assert ga4_api.assign_accounts(rows, camps) == [{"campaign_id": "1", "account_id": "b"}]
