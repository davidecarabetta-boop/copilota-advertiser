from datetime import date

import pytest

from copilota import value
from copilota.config import load_thresholds

TH = load_thresholds()
ACC = {"account_id": "g", "platform": "google", "name": "Shop", "client": "SHOP",
       "objective": "vendita_con_valore"}
D0, D1 = date(2026, 10, 17), date(2026, 11, 15)


class Src:
    def __init__(self, sales, snap):
        self.t = {"ga4_campaign_sales": sales, "campaign_snapshot": snap}

    def read(self, table):
        if table in self.t:
            return self.t[table]
        raise FileNotFoundError(table)


def sale(cid, orders, revenue):
    return {"account_id": "g", "campaign_id": cid, "campaign_name": f"camp_{cid}",
            "date_from": D0, "date_to": D1, "sessions": 1000, "transactions": orders,
            "revenue": revenue}


def snap(cid, spend, value_=0.0, basis="fatturato"):
    return {"account_id": "g", "platform": "google", "campaign_id": cid,
            "campaign_name": f"camp_{cid}", "campaign_type": "PERFORMANCE_MAX", "spend": spend,
            "conversions_value": value_, "value_basis": basis}


@pytest.fixture
def economia(monkeypatch):
    def set_(**eco):
        monkeypatch.setattr(value, "load_client", lambda c: {"economia": eco})
    return set_


def test_breakeven_from_contribution_margin(economia):
    economia(margine_lordo_pct=40, costo_spedizione_medio_pct=10, fee_pagamento_pct=2,
             resi_pct=3)
    eco = value.economics("SHOP")
    assert eco["contribution_pct"] == 25 and eco["breakeven_roas"] == 4
    assert eco["missing"] == [] and eco["confirmed"] is False
    economia(margine_lordo_pct=None)
    assert value.economics("SHOP") is None


def test_campaigns_against_breakeven(economia):
    economia(margine_lordo_pct=25, confermato=True)  # pareggio: ROAS 4 sul fatturato
    src = Src([sale("a", 100, 3000), sale("b", 100, 4400), sale("c", 100, 9000),
               sale("d", 5, 100)],
              [snap("a", 1000), snap("b", 1000), snap("c", 1000, 5000, "profitto"),
               snap("d", 1000)])
    cv = value.campaign_value(src, ACC, TH)
    state = {r["campaign_id"]: r["state"] for r in cv["rows"]}
    assert state == {"a": "sotto", "b": "vicino", "c": "sopra", "d": "pochi_ordini"}
    a = next(r for r in cv["rows"] if r["campaign_id"] == "a")
    assert a["contribution"] == 3000 * 0.25 - 1000
    c = next(r for r in cv["rows"] if r["campaign_id"] == "c")
    # offerta sul margine: 5.000 di margine = 20.000 di fatturato, contro 9.000 di GA4
    assert round(c["platform_vs_ga4"], 2) == 2.22
    tasks = value.tasks(ACC, cv, TH, [], set())
    assert [t.title for t in tasks] == ["«camp_a» è sotto il pareggio: segnalalo allo specialist"]
    assert tasks[0].level == "decide_specialist" and "ROAS sul fatturato 3.00" in tasks[0].cosa
    assert "stima da confermare" not in tasks[0].cosa  # margine confermato
    waiting = []
    assert value.tasks(ACC, cv, TH, waiting, {"a"}) == [] and waiting  # in test: in attesa


def test_lead_gen_and_missing_margin(economia):
    economia()
    src = Src([sale("a", 100, 3000)], [snap("a", 1000)])
    assert value.campaign_value(src, {**ACC, "objective": "lead_qualificato"}, TH) is None
    cv = value.campaign_value(src, ACC, TH)
    assert cv["economics"] is None and cv["rows"][0]["state"] == "na"
    assert value.tasks(ACC, cv, TH, []) == []
