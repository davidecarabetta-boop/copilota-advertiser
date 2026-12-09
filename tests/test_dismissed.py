import html
import re
import shutil
from datetime import date

from fastapi.testclient import TestClient

from copilota import dismissed
from copilota.data import SAMPLE_DIR, CsvSource, write_table
from copilota.web.app import app

D = date(2026, 11, 27)


def test_key_ignores_numbers_and_order():
    a = dismissed.key("accorpa_campagne", "Accorpa 2 campagne: «B» + «A»")
    b = dismissed.key("accorpa_campagne", "Accorpa 3 campagne: «A» + «B»")
    assert a == b == "accorpa_campagne|A|B"
    assert dismissed.key("x", "Senza oggetti") == "x|Senza oggetti"


def test_active_until_expiry(tmp_path):
    row = dismissed.add(tmp_path, "1", "r", "Fai «X»", D, 60, "Senior", "no")
    rows = dismissed.read(tmp_path)
    assert dismissed.active(rows, "1", D)[row["key"]]["note"] == "no"
    assert not dismissed.active(rows, "1", date(2027, 1, 27))  # scaduto: torna
    assert not dismissed.active(rows, "2", D)  # altro account


def test_dismissed_task_leaves_todo_and_waits(tmp_path):
    folder = tmp_path / "demo"
    shutil.copytree(SAMPLE_DIR, folder)
    # due Search piccole e simili: il Copilota propone di accorparle
    rows = CsvSource(folder).read("ga_campaign_daily")
    days = sorted({r["date"] for r in rows})[-30:]
    base = next(r for r in rows if r["account_id"] == "1000000001")
    extra = [{**base, "date": d, "campaign_id": cid, "campaign_type": "SEARCH",
              "campaign_name": f"IT|LF|AUTO_B2C|GOO|SEA|{cid}",
              "bidding_strategy": "MAXIMIZE_CONVERSIONS", "conversions": 0.3}
             for d in days for cid in ("piccola_a", "piccola_b")]
    write_table(folder, "ga_campaign_daily", rows + extra)
    app.state.data_root = tmp_path
    try:
        c = TestClient(app)
        c.post("/entra", data={"name": "Sara", "role": "senior"})
        page = c.get("/c/demo").text
        form = re.search(r'action="/a/demo/(\w+)/scarta".*?name="rule" value="([^"]*)">'
                         r'<input type="hidden" name="title" value="([^"]*)">', page, re.S)
        assert form, "nessuna attività scartabile nei dati di prova"
        acc, rule, title = form[1], form[2], html.unescape(form[3])
        r = c.post(f"/a/demo/{acc}/scarta", data={"rule": rule, "title": title,
                                                    "note": "deciso col cliente"},
                   follow_redirects=False)
        assert r.status_code == 303 and "scartata" in r.headers["location"]
        page = c.get("/c/demo").text
        row = re.search(r'data-group="(\w+)"[^>]*>\s*<span class="sev \w+"></span>\s*'
                        r'<span class="t">' + re.escape(html.escape(title, quote=False)), page)
        assert row and row[1] == "hold"  # non è più tra le cose da fare
        assert "Proposta scartata il" in page and "deciso col cliente" in page
        assert c.post("/a/demo/nessuno/scarta", data={"title": "x"}).status_code == 404
    finally:
        del app.state.data_root
