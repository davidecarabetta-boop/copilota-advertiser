"""Lettura di Meta Ads con la Marketing API: letture giuste e righe nelle tabelle del Copilota."""

import inspect
from datetime import date

from copilota import meta_api
from copilota.data import SCHEMAS

TODAY = date(2026, 12, 9)


class FakeReader:
    def __init__(self, by_edge: dict[str, list[dict]]):
        self.by, self.calls = by_edge, []

    def get(self, path, params):
        self.calls.append((path, params))
        return self.by.get(path.split("/", 1)[1], [])


def test_extract_maps_rows_to_copilota_tables():
    reader = FakeReader({
        "insights": [
            {"date_start": "2026-11-20", "campaign_id": "1", "adset_id": "2", "ad_id": "3",
             "ad_name": "Panda blu", "spend": "22.47", "impressions": "9510", "reach": "8992",
             "frequency": "1.0576", "inline_link_clicks": "443",
             "actions": [{"action_type": "lead", "value": "3"},
                         {"action_type": "link_click", "value": "500"}]},
            {"date_start": "2026-11-21", "ad_id": "4", "spend": "0", "impressions": "0"}],
        "campaigns": [{"id": "1", "name": "LEAD auto", "objective": "OUTCOME_LEADS",
                       "effective_status": "ACTIVE"}],
        "activities": [
            {"event_time": "2026-11-28T09:15:00+0000",
             "translated_event_type": "Ad set budget updated", "object_id": "2",
             "object_name": "Auto", "application_name": "Ads Manager",
             "extra_data": '{"old_value": {"type": "payment_amount", "old_value": 5000},'
                           ' "new_value": {"type": "payment_amount", "new_value": 7000}}'},
            {"event_time": "2026-10-01T09:15:00+0000",  # fuori dai 30 giorni
             "translated_event_type": "Campaign status updated", "object_id": "1"}],
        "adsets": [
            {"id": "2", "name": "Auto", "campaign_id": "1",
             "learning_stage_info": {"status": "FAIL", "last_sig_edit_ts": 1763000000}},
            {"id": "5", "name": "Stabile", "campaign_id": "1",
             "learning_stage_info": {"status": "SUCCESS"}}],
    })
    out = meta_api.extract(reader, "347410153", TODAY,
                           tables=["meta_ad_daily", "meta_campaigns", "change_events",
                                   "object_status"])
    ad = out["meta_ad_daily"]
    assert len(ad) == 1 and ad[0]["account_id"] == "act_347410153"
    assert ad[0]["leads"] == 3 and ad[0]["clicks"] == 443 and ad[0]["spend"] == 22.47
    assert out["meta_campaigns"][0]["objective"] == "OUTCOME_LEADS"
    ch = out["change_events"]
    assert len(ch) == 1
    assert (ch[0]["object_type"], ch[0]["change"], ch[0]["old_value"], ch[0]["new_value"]) == \
        ("adset", "budget", "50", "70")
    st = out["object_status"]
    assert len(st) == 1 and st[0]["learning_status"] == "limitato" and st[0]["learning_since"]
    for table, rows in out.items():
        for r in rows:
            assert set(r) == set(SCHEMAS[table]), table


def test_creatives_export_feeds_the_existing_import():
    reader = FakeReader({
        "ads": [{"id": "3", "creative": {"id": "c1", "image_hash": "abc", "title": "Panda"}},
                {"id": "4"}],
        "adimages": [{"hash": "abc", "url": "https://scontent.fbcdn.net/abc.jpg"}],
    })
    export = meta_api.extract(reader, "act_9", TODAY,
                              tables=["meta_ad_creatives"])["meta_ad_creatives_export"][0]
    assert export["ads"] == [{"id": "3", "creative_id": "c1"}]
    assert export["images"][0]["hash"] == "abc"
    assert ("act_9/adimages", {"hashes": '["abc"]', "fields": "hash,url,width,height"}) \
        in reader.calls


def test_reader_only_reads():
    """Nessuna scrittura: il lettore vero fa solo GET e il token non va nell'indirizzo."""
    src = inspect.getsource(meta_api)
    assert "method=\"POST\"" not in src and "method='POST'" not in src
    assert "data=" not in inspect.getsource(meta_api.GraphReader)
    assert "Authorization" in inspect.getsource(meta_api.GraphReader._call)
