"""File per Google Ads Editor: solo voci pronte, stessi limiti dell'esecutore, annunci in pausa."""

import json
import shutil
from datetime import date

import pytest
from fastapi.testclient import TestClient

from copilota import editor_csv, executor, register
from copilota.data import SAMPLE_DIR

CTX = executor.Context(today=date(2026, 12, 6))
RULES = editor_csv.rules()


def entry(changes, eid="E-1", status="approvata", decides="Specialist", platform="google"):
    return {"id": eid, "created": date(2026, 12, 1), "account_id": "1000000001",
            "platform": platform, "campaign_id": "g2", "campaign_name": "Search Saldi",
            "kind": "modifica", "title": "Saldi FW26", "why": "saldi", "expected": "",
            "decides": decides, "status": status, "decided": date(2026, 12, 5),
            "applied": None, "check_after_days": 7, "until": None, "baseline": "",
            "result": "", "note": "", "pipeline": "", "step": None, "depends": "",
            "executor": "Specialist", "start": None, "change": json.dumps(changes),
            "decided_by": "Sara"}


RSA = {"type": "new_rsa", "campaign_id": "g2", "campaign": "Search Saldi",
       "ad_group": "Abiti",
       "headlines": ["Saldi Sportmax", "Abiti fino al -30%", "Spedizione gratuita"],
       "descriptions": ["Scopri i saldi sugli abiti della collezione FW26.",
                        "Reso facile entro 30 giorni."],
       "final_url": "https://www.example.com/saldi", "path1": "saldi", "path2": "abiti"}
NEG = {"type": "negative_keyword", "campaign_id": "g2", "campaign": "Search Saldi",
       "keywords": [{"text": "usato", "match": "phrase"}, {"text": "lavoro", "match": "exact"},
                    {"text": "gratis", "match": "broad"}]}


def build(*entries):
    return editor_csv.build(list(entries), list(entries), [], CTX)


def text(f):
    raw = f.content(RULES)
    assert raw[:2] in (b"\xff\xfe", b"\xfe\xff")  # UTF-16 con BOM, come «Testo Unicode»
    return raw.decode("utf-16").splitlines()


def test_rsa_enters_paused_with_only_used_columns():
    f = build(entry([RSA], decides=""))
    lines = text(f)
    head = lines[0].split("\t")
    assert head[:2] == ["Campaign", "Ad group"] and "Headline 3" in head
    assert "Headline 4" not in head and "Campaign daily budget" not in head
    row = dict(zip(head, lines[1].split("\t"), strict=True))
    assert row["Status"] == "Paused" and row["Final URL"] == "https://www.example.com/saldi"


def test_campaign_negatives_with_match_type():
    lines = text(build(entry([NEG], decides="")))
    assert lines[0] == "Campaign\tKeyword\tType"
    assert lines[1:] == ['Search Saldi\t"usato"\tCampaign negative',
                         "Search Saldi\t[lavoro]\tCampaign negative",
                         "Search Saldi\tgratis\tCampaign negative"]


@pytest.mark.parametrize("change,why", [
    ({**RSA, "headlines": ["Uno", "Due"]}, "2 titoli"),
    ({**RSA, "headlines": RSA["headlines"] + ["Un titolo decisamente troppo lungo"]},
     "oltre il limite"),
    ({**RSA, "path1": "percorso-troppo-lungo"}, "percorso"),
    ({**RSA, "final_url": "http://example.com"}, "https://"),
    ({**RSA, "headlines": RSA["headlines"] + ["a\tcapo"]}, "tabulazioni"),
    ({**NEG, "keywords": [{"text": "x", "match": "fuzzy"}]}, "non valida"),
    ({"type": "brand_exclusion", "campaign": "PMax"}, "non si prepara"),
])
def test_bad_changes_are_refused_with_the_reason(change, why):
    f = build(entry([change], decides=""))
    assert f.rows == [] and why in f.refused[0][2]


def test_budget_follows_the_executor_limits():
    ok = {"type": "budget_daily", "campaign_id": "g2", "campaign": "Search Saldi",
          "from": 150, "to": 180}
    lines = text(build(entry([ok])))
    assert lines == ["Campaign\tCampaign daily budget", "Search Saldi\t180"]
    too_much = {**ok, "to": 250}
    assert "oltre il limite" in build(entry([too_much])).refused[0][2]


def test_only_ready_entries_and_only_google():
    budget = {"type": "budget_daily", "campaign_id": "g2", "campaign": "Search Saldi",
              "from": 150, "to": 180}
    waiting = entry([budget], eid="E-2", status="proposta")  # serve l'ok dello specialist
    meta = entry([NEG], eid="E-3", decides="", platform="meta")
    f = build(waiting, meta)
    assert f.rows == [] and [r[0] for r in f.refused] == ["E-2"]
    assert "ok di Specialist" in f.refused[0][2]


def test_supports_only_known_changes():
    assert editor_csv.supports(entry([NEG]))
    assert not editor_csv.supports(entry([{"type": "altro", "text": "a mano"}]))
    assert not editor_csv.supports(entry([NEG], platform="meta"))


def test_learning_or_test_campaign_is_untouched():
    ctx = executor.Context(today=CTX.today, learning_or_test={"g2"})
    f = editor_csv.build([entry([NEG], decides="")], [], [], ctx)
    assert f.rows == [] and "apprendimento" in f.refused[0][2]


def test_rules_cannot_drop_paused_or_ready_only():
    regole = {"editor": {**RULES, "nuovi_in_pausa": False}}
    with pytest.raises(executor.Refused):
        editor_csv.rules(regole)


def test_download_from_the_app(tmp_path):
    from copilota.web.app import app

    shutil.copytree(SAMPLE_DIR, tmp_path / "demo")
    folder = tmp_path / "demo"
    (folder / "change_log.csv").unlink(missing_ok=True)
    register.add(folder, entry([NEG], decides=""))
    app.state.data_root = tmp_path
    try:
        c = TestClient(app)
        r = c.get("/a/demo/1000000001/editor.csv?voce=E-1", follow_redirects=False)
        assert r.status_code == 303 and "/entra" in r.headers["location"]
        c.post("/entra", data={"name": "Sara", "role": "specialist"})
        r = c.get("/a/demo/1000000001/editor.csv?voce=E-1")
        assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
        assert "Campaign negative" in r.content.decode("utf-16")
        r = c.get("/a/demo/1000000001/editor.csv?voce=NON-C-E", follow_redirects=False)
        assert r.status_code == 303 and "Nessuna" in r.headers["location"]
    finally:
        del app.state.data_root
