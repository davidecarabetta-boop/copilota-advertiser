import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "blocca", Path(__file__).parent.parent / "hooks" / "blocca_scritture.py"
)
blocca = importlib.util.module_from_spec(spec)
spec.loader.exec_module(blocca)

META = "mcp__abc-123__"

BLOCKED = [
    "ads_create_campaign", "ads_update_entity", "ads_activate_entity", "ads_duplicate_entity",
    "ads_creative_delete", "ads_creative_upload_media", "ads_create_upload_url",
    "ads_finalize_upload", "ads_catalog_product_feed_delete", "ads_catalog_event_source_connect",
    "ads_pixel_event_create", "ads_experiment_lift_create_test", "ads_boost_ig_post",
    "ads_permission_preview_set_asset_permissions", "ads_dataset_update_automatic_matching",
    "ads_some_future_tool",
]
ALLOWED = [
    "ads_get_ad_entities", "ads_get_ad_accounts", "ads_insights_performance_trend",
    "ads_catalog_list_products", "ads_catalog_get_product_feed_upload_sessions",
    "ads_catalog_event_source_get_health", "ads_pixel_event_read", "ads_experiment_list_tests",
    "ads_experiment_abtest_get_test", "ads_library_search", "offer_report",
]


def test_meta_write_blocked():
    for t in BLOCKED:
        assert blocca.is_blocked(META + t), t


def test_meta_read_allowed():
    for t in ALLOWED:
        assert not blocca.is_blocked(META + t), t


def test_google():
    assert not blocca.is_blocked("mcp__gads__search_search")
    assert blocca.is_blocked("mcp__8471875c-2b1b__campaigns_mutate")
    assert blocca.is_blocked("mcp__8471875c-2b1b__update_campaign_budget")


def test_app_tools_untouched():
    assert not blocca.is_blocked("mcp__ccd_sidebar__create_group")


def test_non_mcp_untouched():
    assert not blocca.is_blocked("Bash")
    assert not blocca.is_blocked("Read")


def test_every_mapped_write_tool_blocked_in_read_mode():
    """Ogni strumento di scrittura mappato in regole.yaml è bloccato in modalità lettura."""
    import yaml

    cfg = yaml.safe_load(blocca.REGOLE.read_text(encoding="utf-8"))["strumenti_mcp"]
    tools = [t for t in cfg["meta"]["scrittura"] if "*" not in t]
    assert tools
    for t in tools:
        assert blocca.is_blocked(META + t), t


def _run_main(monkeypatch, capsys, tool, regole):
    import io
    import json

    monkeypatch.setattr(blocca, "REGOLE", regole)
    monkeypatch.setattr(blocca.load, "__defaults__", (regole,))
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"tool_name": tool})))
    return blocca.main(), capsys.readouterr().err


def test_main_blocks_write_with_reason(monkeypatch, capsys):
    code, err = _run_main(monkeypatch, capsys, META + "ads_update_entity", blocca.REGOLE)
    assert code == 2 and "modalità lettura" in err
    code, _ = _run_main(monkeypatch, capsys, META + "ads_get_ad_entities", blocca.REGOLE)
    assert code == 0


def test_main_fails_closed_without_rules(monkeypatch, capsys, tmp_path):
    missing = tmp_path / "regole.yaml"
    code, err = _run_main(monkeypatch, capsys, META + "ads_get_ad_entities", missing)
    assert code == 2 and "regole.yaml" in err
    code, _ = _run_main(monkeypatch, capsys, "mcp__ccd_sidebar__list_groups", missing)
    assert code == 0
    code, _ = _run_main(monkeypatch, capsys, "Bash", missing)
    assert code == 0


def test_google_write_tools_of_v006_blocked():
    """Server ufficiale v0.0.6: asset, video ed etichette scrivono, anche con i nomi senza prefisso."""
    for t in ("assets_create_asset", "assets_upload_video_asset", "labels_manage_labels",
              "labels_manage_label_associations", "manage_labels", "manage_label_associations"):
        assert blocca.is_blocked(f"mcp__abc123__{t}"), t
    assert not blocca.is_blocked("mcp__abc123__search_search")
