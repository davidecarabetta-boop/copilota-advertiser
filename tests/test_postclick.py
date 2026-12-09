from datetime import date, timedelta

from copilota import postclick
from copilota.config import load_thresholds

TH = load_thresholds()
END = date(2026, 11, 21)
ACC = {"account_id": "g", "platform": "google", "name": "Demo"}


class Src:
    def __init__(self, rows):
        self.rows = rows

    def read(self, table):
        if table == "ga_campaign_daily":
            return self.rows
        raise FileNotFoundError(table)


def camp(name, clicks, conv, imp=1000, ctype="SEARCH", days=30, conv_recent=None):
    """Una campagna con `clicks` e `conv` al giorno; `conv_recent` negli ultimi 10 giorni."""
    rows = []
    for i in range(days):
        d = END - timedelta(days=days - 1 - i)
        c = conv_recent if conv_recent is not None and (END - d).days < 10 else conv
        rows.append({"date": d, "account_id": "g", "campaign_id": name,
                     "campaign_name": f"IT|LF|AUTO|GOO|SEA|{name}", "campaign_type": ctype,
                     "bidding_strategy": "MAXIMIZE_CONVERSIONS", "impressions": imp,
                     "clicks": clicks, "conversions": c})
    return rows


def test_high_ctr_low_conversion_is_after_the_click():
    rows = camp("a", 50, 2) + camp("b", 50, 2) + camp("c", 50, 2) + camp("x", 80, 1)
    res = postclick.analyze(Src(rows), ACC, TH)
    post = [q for q in res["quadrants"] if q["post"]]
    assert [q["id"] for q in post] == ["x"]
    tasks = postclick.tasks(Src(rows), ACC, TH, None, [])
    assert len(tasks) == 1 and tasks[0].ticket and "team sito" in " ".join(tasks[0].come)
    assert "«IT|LF|AUTO|GOO|SEA|x»" in tasks[0].ticket


def test_sudden_drop_with_stable_ctr():
    rows = camp("a", 50, 2, conv_recent=0.5)
    res = postclick.analyze(Src(rows), ACC, TH)
    assert [d["id"] for d in res["drops"]] == ["a"] and res["drops"][0]["d_cr"] <= -30


def test_no_signal_with_few_conversions_or_brand():
    few = camp("a", 50, 0.2, conv_recent=0)  # 0,2 conversioni al giorno: troppo rumoroso
    assert not postclick.analyze(Src(few), ACC, TH)["drops"]
    brand = [{**r, "campaign_name": "IT|LF|AUTO|GOO|SEA|Brand"}
             for r in camp("b", 50, 2, conv_recent=0)]
    assert not postclick.analyze(Src(brand), ACC, TH)["drops"]


def test_one_ticket_per_account_not_per_campaign():
    rows = []
    for n in "abcdef":
        rows += camp(n, 50, 2, conv_recent=0.5)
    tasks = postclick.tasks(Src(rows), ACC, TH, None, [])
    assert len(tasks) == 1 and tasks[0].title.startswith("6 campagne")
