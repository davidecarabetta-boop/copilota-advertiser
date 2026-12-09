import shutil
from datetime import date, timedelta

from fastapi.testclient import TestClient

from copilota import learning
from copilota.config import load_thresholds
from copilota.data import SAMPLE_DIR, write_table
from copilota.web.app import app

TH = load_thresholds()
D = date(2026, 11, 27)


def status(**kw):
    s = {"account_id": "1", "object_type": "adset", "object_id": "a1", "object_name": "BROAD",
         "campaign_id": "c1", "learning": True, "in_test": False, "until": None, "note": "",
         "learning_since": None, "learning_status": ""}
    return {**s, **kw}


def test_stuck_rules():
    assert not learning.is_stuck(status(learning_since=D - timedelta(days=10)), "meta", TH, D)
    assert learning.is_stuck(status(learning_since=D - timedelta(days=120)), "meta", TH, D)
    assert learning.is_stuck(status(learning_status="limitato"), "meta", TH, D)
    assert learning.is_stuck(status(learning_since=D - timedelta(days=8)), "google", TH, D)
    assert not learning.is_stuck(status(learning_since=D - timedelta(days=5)), "google", TH, D)
    assert not learning.is_stuck(status(), "meta", TH, D)  # senza data né stato: si protegge
    assert not learning.is_stuck(status(learning=False, learning_status="limitato"), "meta", TH, D)


def test_stuck_object_becomes_a_task_not_a_hold(tmp_path):
    folder = tmp_path / "demo"
    shutil.copytree(SAMPLE_DIR, folder)
    today = date.today()
    write_table(folder, "object_status", [
        status(account_id="1000000001", object_type="campaign", object_id="g2",
               object_name="PMax ferma", campaign_id="g2",
               learning_since=today - timedelta(days=120)),
        status(account_id="1000000001", object_type="campaign", object_id="g1",
               object_name="Search nuova", campaign_id="g1",
               learning_since=today - timedelta(days=2)),
    ])
    app.state.data_root = tmp_path
    try:
        page = TestClient(app).get("/c/demo").text
        assert "«PMax ferma» risulta in apprendimento" in page and "fai verificare il dato" in page
        assert "Oggetto: [Copilota] Stato di apprendimento da verificare" in page
        assert "Search nuova" in page  # appena entrata: resta tra i «Non toccare»
    finally:
        del app.state.data_root
