"""Fase del funnel su più livelli (nome, obiettivo, tipo, strategia) e menu per ruolo."""

import shutil

from fastapi.testclient import TestClient

from copilota import classify
from copilota.config import load_thresholds
from copilota.data import SAMPLE_DIR

TH = load_thresholds()


def c(platform, name, objective, bidding="", client="RATTIX"):
    return classify.classify(platform, "1", name, objective, bidding, TH, client)


def test_name_wins_when_coherent():
    x = c("google", "IT_ita|MF|AUTO_B2C|GOO|SEA|x", "SEARCH", "MAXIMIZE_CONVERSIONS")
    assert (x.funnel, x.source, x.problems) == ("MF", "nome", [])  # MF su Search: normale


def test_objective_wins_on_conflict_and_is_flagged():
    x = c("meta", "IT_ita | LF | AUTO I B2C | META | SOC | TRAF I RMK", "OUTCOME_TRAFFIC")
    assert x.funnel == "MF" and x.source == "obiettivo"
    assert "OUTCOME_TRAFFIC" in x.problems[0]
    y = c("google", "IT_ita|LF|AUTO_B2C|GOO|YT|x", "VIDEO", "TARGET_CPV")  # notorietà
    assert y.funnel == "UF" and y.problems


def test_bad_names_are_flagged():
    assert c("google", "Campagna nuova", "SEARCH").problems  # niente convenzione
    assert "fase" in c("google", "IT_ita|XX|AUTO_B2C|GOO", "SEARCH").problems[0]
    assert "linea" in c("google", "IT_ita|LF|BICI|GOO", "SEARCH").problems[0]


def test_free_naming_client_uses_objective_only():
    x = c("google", "Motoseghe_NEW", "VIDEO", "TARGET_CPV", client="AGRIEURO")
    assert (x.funnel, x.source, x.problems) == ("UF", "obiettivo", [])


def test_menu_is_short_for_specialist_and_full_for_senior(tmp_path):
    from copilota.web.app import app

    shutil.copytree(SAMPLE_DIR, tmp_path / "demo")
    app.state.data_root = tmp_path
    try:
        cl = TestClient(app)
        cl.post("/entra", data={"name": "Anna", "role": "specialist"})
        page = cl.get("/c/demo").text
        assert "Campagne · Adv" in page and "Da fare" in page
        assert "Scheda cliente" not in page and 'aria-label="Configurazione"' not in page
        assert "Dati e controlli" not in page and "Campagne · Business" not in page
        cl.post("/entra", data={"name": "Marco", "role": "senior"})
        page = cl.get("/c/demo").text
        assert "Scheda cliente" in page and 'aria-label="Configurazione"' in page
        assert "Campagne · Business" in page
    finally:
        del app.state.data_root
