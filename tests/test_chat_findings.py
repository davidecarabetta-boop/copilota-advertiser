"""Diagnosi fatte in chat: formato fisso, numeri controllati, esito dalle soglie del file."""

from datetime import date

from copilota import chat_findings as cf
from copilota.config import load_thresholds
from copilota.diagnosis import CHAT, checklists, diagnose

CFG = checklists()

REPLY = """Ho guardato i termini di ricerca.

```yaml
diagnosi:
  verifica: termini_ricerca
  campagna_id: "3"
  periodo: {dal: 2026-10-23, al: 2026-11-21}
  misura: 23.5
  numeri: {spesa_totale: 1250, spesa_senza_conversioni: 293.75, termini: 14}
  sintesi: "Su 1.250 € di spesa, 293,75 € (23,5%) vanno su 14 termini senza conversioni
    in 30 giorni. Proponi le negative."
  fonte: "MCP Google Ads, search_term_view"
```"""


def test_prompt_asks_for_the_fixed_format():
    p = cf.prompt("Scarica i termini", "termini_ricerca", "3", CFG)
    assert "diagnosi:" in p and 'campagna_id: "3"' in p and "termini senza conversioni" in p


def test_good_reply_is_parsed():
    row, errors = cf.parse(REPLY, "g", {"3"}, CFG)
    assert errors == []
    assert row["check_id"] == "termini_ricerca" and row["measure"] == 23.5
    assert cf.state(CFG, "termini_ricerca", row["measure"]) == "problema"  # soglia 20
    assert cf.state(CFG, "termini_ricerca", 12) == "attenzione"
    assert cf.state(CFG, "termini_ricerca", 5) == "ok"


def test_invented_numbers_are_refused():
    bad = REPLY.replace("14 termini", "27 termini")
    row, errors = cf.parse(bad, "g", {"3"}, CFG)
    assert row is None and any("27" in e for e in errors)


def test_wrong_campaign_and_unknown_check_are_refused():
    _, errors = cf.parse(REPLY, "g", {"99"}, CFG)
    assert any("non è di questo account" in e for e in errors)
    _, errors = cf.parse(REPLY.replace("termini_ricerca", "boh"), "g", {"3"}, CFG)
    assert any("sconosciuta" in e for e in errors)
    _, errors = cf.parse("niente blocco", "g", {"3"}, CFG)
    assert errors


class Src:
    def __init__(self, **t):
        self.t = t

    def read(self, table):
        if table not in self.t:
            raise FileNotFoundError(table)
        return self.t[table]


def test_saved_finding_replaces_the_chat_step_until_it_expires():
    row, _ = cf.parse(REPLY, "g", {"3"}, CFG)
    row.update(saved=date(2026, 11, 22), saved_by="Sara")
    c = {"campaign_id": "3", "campaign_type": "SEARCH", "account_id": "g", "platform": "google",
         "metric": "cpa", "target": None, "cpa": None, "bid_status": "ENABLED",
         "bidding": "MAXIMIZE_CONVERSIONS", "lost_is_budget_pct": None,
         "lost_is_rank_pct": None, "date_to": date(2026, 11, 15), "frequency": None}
    th = load_thresholds()
    src = Src(chat_findings=[row])
    f = next(x for x in diagnose(src, c, th, None, [], today=date(2026, 11, 29))
             if x.check == "termini_ricerca")
    assert f.state == "problema" and "Sara" in f.detail and f.saved
    late = next(x for x in diagnose(src, c, th, None, [], today=date(2027, 1, 30))
                if x.check == "termini_ricerca")
    assert late.state == CHAT  # oltre i giorni di validità torna da fare
