from datetime import date, timedelta

from copilota.config import load_thresholds
from copilota.outcome import evaluate

APPLIED = date(2026, 11, 1)


class Src:
    def __init__(self, rows):
        self.rows = rows

    def read(self, table):
        if table == "ga_campaign_daily":
            return self.rows
        raise FileNotFoundError(table)


def daily(campaign, conv_before, conv_after, cost=100.0, days=14):
    """Una riga al giorno per 14 giorni prima e 14 dopo l'applicazione."""
    rows = []
    for d in range(-days, days):
        conv = conv_before if d < 0 else conv_after
        rows.append({"date": APPLIED + timedelta(days=d), "account_id": "1",
                     "campaign_id": campaign, "cost": cost, "conversions": conv})
    return rows


def entry(**kw):
    e = {"id": "R-1", "kind": "modifica", "status": "applicata", "applied": APPLIED,
         "campaign_id": "c1", "platform": "google", "account_id": "1",
         "check_after_days": 14, "title": "Target CPA da 45 a 40"}
    return {**e, **kw}


TH = load_thresholds()


def test_better_than_rest_of_account():
    src = Src(daily("c1", 3, 4) + daily("c2", 3, 3))  # +33% conversioni, resto fermo
    o = evaluate(src, entry(), TH, [])
    assert o["verdict"] == "ok" and o["label"] == "Ha funzionato"
    assert o["obj"]["before"]["conv"] == 42 and o["obj"]["after"]["conv"] == 56
    assert "Resto dell'account" in o["result"]


def test_whole_account_moved_is_no_effect():
    src = Src(daily("c1", 3, 4) + daily("c2", 3, 4))  # tutto l'account +33%: non è merito suo
    assert evaluate(src, entry(), TH, [])["verdict"] == "none"


def test_worse():
    src = Src(daily("c1", 4, 3) + daily("c2", 3, 3))  # meno conversioni, stessa spesa
    assert evaluate(src, entry(), TH, [])["verdict"] == "bad"


def test_not_judgeable():
    few = Src(daily("c1", 1, 1) + daily("c2", 3, 3))
    o = evaluate(few, entry(), TH, [])
    assert o["verdict"] == "na" and "troppo poche conversioni" in o["meaning"]
    src = Src(daily("c1", 3, 4) + daily("c2", 3, 3))
    other = entry(id="R-2", applied=APPLIED + timedelta(days=3), title="Budget +20%")
    assert "Budget +20%" in evaluate(src, entry(), TH, [other])["meaning"]
    short = Src([r for r in daily("c1", 3, 4) + daily("c2", 3, 3)
                 if r["date"] < APPLIED + timedelta(days=4)])
    assert "solo 4 giorni" in evaluate(short, entry(), TH, [])["meaning"]


def test_only_applied_changes():
    src = Src(daily("c1", 3, 4))
    assert evaluate(src, entry(status="proposta"), TH, []) is None
    assert evaluate(src, entry(kind="decisione"), TH, []) is None
