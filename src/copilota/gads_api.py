"""Lettura di Google Ads con le API ufficiali (decisione 2026-11-30: niente connettore MCP).

Produce le stesse tabelle che oggi arrivano dagli export (`data.SCHEMAS`), così il resto del
Copilota non cambia. Solo lettura: le credenziali sono quelle di LETTURA (GOOGLE_ADS_*), separate
da quelle di scrittura dell'esecutore (GOOGLE_ADS_WRITE_*).

Fonte dei dati: prima Ads Guardian. La fotografia (`campaign_snapshot`) letta qui porta
`target_source = "API Google"`: quando Ads Guardian è acceso, `ads_guardian.LayeredSource`
mette davanti i suoi valori.

Versione delle API: v26 (la più recente al 2026-12-09, sunset novembre 2027), libreria
`google-ads` >= 34. Fonte: https://developers.google.com/google-ads/api/docs/sunset-dates
I campi segnati «da verificare» vanno controllati al primo giro su un account vero.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Protocol

import yaml

from copilota.config import CONFIG_DIR

API_VERSION = "v26"
SOURCE_LABEL = "API Google"


class Reader(Protocol):
    def rows(self, customer_id: str, gaql: str) -> list[dict]:
        """Righe come dizionari con le chiavi del SELECT ("campaign.id": 123, ...)."""


@dataclass
class Window:
    """Periodi delle query. `settled_*`: finestra assestata, senza gli ultimi giorni."""
    start: date
    end: date
    settled_start: date
    settled_end: date
    changes_start: date

    @classmethod
    def build(cls, today: date, days: int | None = None) -> "Window":
        cfg = yaml.safe_load((CONFIG_DIR / "ads_guardian.yaml").read_text(encoding="utf-8"))
        bq = cfg.get("bigquery") or {}
        settle, span = bq.get("giorni_assestamento", 7), bq.get("giorni_finestra", 30)
        end = today - timedelta(days=1)
        settled_end = today - timedelta(days=settle)
        return cls(start=end - timedelta(days=(days or 56) - 1), end=end,
                   settled_start=settled_end - timedelta(days=span - 1),
                   settled_end=settled_end,
                   # change_event: Google tiene solo gli ultimi 30 giorni
                   changes_start=today - timedelta(days=29))


def _micros(v) -> float:
    return round((v or 0) / 1e6, 2)


def _id(resource_name: str) -> str:
    """customers/1/campaigns/23 -> 23"""
    return (resource_name or "").rsplit("/", 1)[-1]


# ---------- query e conversione nelle tabelle del Copilota ----------

def _campaign_daily(rows: list[dict], acc: str) -> list[dict]:
    return [{
        "date": r["segments.date"], "account_id": acc,
        "campaign_id": str(r["campaign.id"]), "campaign_name": r["campaign.name"],
        "campaign_type": r["campaign.advertising_channel_type"],
        "status": r["campaign.status"], "bidding_strategy": r["campaign.bidding_strategy_type"],
        "budget": _micros(r.get("campaign_budget.amount_micros")),
        "cost": _micros(r["metrics.cost_micros"]),
        "impressions": r["metrics.impressions"], "clicks": r["metrics.clicks"],
        "conversions": round(r["metrics.conversions"], 2),
        "conversions_value": round(r["metrics.conversions_value"], 2),
    } for r in rows]


def _conversion_actions(rows: list[dict], acc: str) -> list[dict]:
    return [{
        "account_id": acc, "conversion_action": r["segments.conversion_action_name"],
        "category": r["segments.conversion_action_category"],
        "conversions": round(r["metrics.conversions"], 2),
    } for r in rows]


# Categorie che valgono come lead qualificato / contratto nelle conversioni offline
OFFLINE_STAGE = {"QUALIFIED_LEAD": "qualified", "CONVERTED_LEAD": "converted",
                 "IMPORTED_LEAD": "qualified"}


def _offline(rows: list[dict], acc: str) -> list[dict]:
    out: dict[tuple, float] = {}
    for r in rows:
        stage = OFFLINE_STAGE.get(r["segments.conversion_action_category"])
        if stage:
            key = (r["segments.date"], stage)
            out[key] = out.get(key, 0) + r["metrics.all_conversions_by_conversion_date"]
    return [{"date": d, "account_id": acc, "stage": s, "conversions": round(v, 2)}
            for (d, s), v in sorted(out.items())]


def _snapshot(rows: list[dict], acc: str, w: Window) -> list[dict]:
    """Totali della finestra assestata; target, budget e stato dell'offerta di oggi."""
    by: dict[str, dict] = {}
    for r in rows:
        cid = str(r["campaign.id"])
        s = by.setdefault(cid, {
            "account_id": acc, "platform": "google", "campaign_id": cid,
            "campaign_name": r["campaign.name"],
            "campaign_type": r["campaign.advertising_channel_type"],
            "bidding": r["campaign.bidding_strategy_type"],
            "bid_status": r.get("campaign.bidding_strategy_system_status", ""),
            "date_from": w.settled_start.isoformat(), "date_to": w.settled_end.isoformat(),
            "spend": 0.0, "conversions": 0.0, "conversions_value": 0.0,
            "target_cpa": (_micros(r.get("campaign.target_cpa.target_cpa_micros"))
                           or _micros(r.get("campaign.maximize_conversions.target_cpa_micros"))
                           or None),
            "target_roas": (r.get("campaign.target_roas.target_roas")
                            or r.get("campaign.maximize_conversion_value.target_roas") or None),
            "target_source": SOURCE_LABEL,
            "budget_daily": _micros(r.get("campaign_budget.amount_micros")) or None,
            "budget_planned_month": None, "pacing_pct": None, "frequency": None,
            "lost_is_budget_pct": None, "lost_is_rank_pct": None, "value_basis": "",
            "_imp": 0.0, "_lb": 0.0, "_lr": 0.0})
        s["spend"] += _micros(r["metrics.cost_micros"])
        s["conversions"] += r["metrics.conversions"]
        s["conversions_value"] += r["metrics.conversions_value"]
        # quote perse pesate sulle impression del giorno (Search; altrove arrivano vuote)
        imp = r.get("metrics.impressions") or 0
        lb, lr = (r.get("metrics.search_budget_lost_impression_share"),
                  r.get("metrics.search_rank_lost_impression_share"))
        if imp and lb is not None and lr is not None:
            s["_imp"] += imp
            s["_lb"] += lb * imp
            s["_lr"] += lr * imp
    out = []
    for s in by.values():
        imp = s.pop("_imp")
        lb, lr = s.pop("_lb"), s.pop("_lr")
        if imp:
            s["lost_is_budget_pct"] = round(lb / imp * 100, 1)
            s["lost_is_rank_pct"] = round(lr / imp * 100, 1)
        for k in ("spend", "conversions", "conversions_value"):
            s[k] = round(s[k], 2)
        out.append(s)
    return out


# campi seguiti nella cronologia: dove leggere prima e dopo, e come mostrarli
TRACKED = {"amount_micros": ("campaign_budget", "budget", _micros),
           "status": ("campaign", "status", str),
           "target_cpa_micros": ("campaign", "target_cpa", _micros),
           "target_roas": ("campaign", "target_roas", str)}


def _changes(rows: list[dict], acc: str) -> list[dict]:
    out = []
    for r in rows:
        fields = r.get("change_event.changed_fields") or []
        kind = str(r["change_event.change_resource_type"]).lower()
        change, old, new = ", ".join(fields)[:200], "", ""
        for f in fields:
            leaf = f.rsplit(".", 1)[-1]
            if leaf in TRACKED:
                obj, change, fmt = TRACKED[leaf]
                old = fmt(r.get(f"change_event.old_resource.{obj}.{f}") or "")
                new = fmt(r.get(f"change_event.new_resource.{obj}.{f}") or "")
                break
        if r["change_event.resource_change_operation"] in ("CREATE", "REMOVE"):
            change = r["change_event.resource_change_operation"].lower()
        out.append({
            "date": str(r["change_event.change_date_time"])[:10], "account_id": acc,
            "object_type": kind, "object_id": _id(r.get("change_event.campaign", "")),
            "object_name": r.get("campaign.name", ""), "change": change,
            "old_value": str(old), "new_value": str(new),
            "app": r.get("change_event.client_type", "")})
    return out


LEARNING_PREFIX = "LEARNING_"   # BiddingStrategySystemStatus: LEARNING_NEW, ... (v26)


def _status(rows: list[dict], acc: str, in_test: set[str]) -> list[dict]:
    """Campagne in apprendimento dello Smart Bidding o in un esperimento: «non toccare»."""
    out = []
    for r in rows:
        cid = str(r["campaign.id"])
        status = r.get("campaign.bidding_strategy_system_status", "") or ""
        learning = status.startswith(LEARNING_PREFIX) or status == "MULTIPLE_LEARNING"
        test = cid in in_test or r.get("campaign.experiment_type") == "EXPERIMENT"
        if learning or test:
            out.append({
                "account_id": acc, "object_type": "campaign", "object_id": cid,
                "object_name": r["campaign.name"], "campaign_id": cid, "learning": learning,
                "in_test": test, "until": None,
                "note": status.lower() if learning else "esperimento in corso",
                "learning_since": None, "learning_status": "apprendimento" if learning else ""})
    return out


def _search_terms(rows: list[dict], acc: str, w: Window) -> list[dict]:
    by: dict[tuple, dict] = {}
    for r in rows:
        key = (str(r["campaign.id"]), r["search_term_view.search_term"])
        s = by.setdefault(key, {
            "account_id": acc, "campaign_id": key[0], "campaign_name": r["campaign.name"],
            "search_term": key[1], "status": r.get("search_term_view.status", ""),
            "date_from": w.start.isoformat(), "date_to": w.end.isoformat(),
            "impressions": 0, "clicks": 0, "cost": 0.0, "conversions": 0.0})
        s["impressions"] += r["metrics.impressions"]
        s["clicks"] += r["metrics.clicks"]
        s["cost"] = round(s["cost"] + _micros(r["metrics.cost_micros"]), 2)
        s["conversions"] = round(s["conversions"] + r["metrics.conversions"], 2)
    return list(by.values())


@dataclass
class Query:
    table: str
    gaql: Callable[[Window], str]
    to_rows: Callable[..., list[dict]]
    note: str = ""


QUERIES: list[Query] = [
    Query("ga_campaign_daily", lambda w: (
        "SELECT segments.date, campaign.id, campaign.name, campaign.advertising_channel_type, "
        "campaign.status, campaign.bidding_strategy_type, campaign_budget.amount_micros, "
        "metrics.cost_micros, metrics.impressions, metrics.clicks, metrics.conversions, "
        "metrics.conversions_value FROM campaign "
        f"WHERE segments.date BETWEEN '{w.start}' AND '{w.end}' AND metrics.impressions > 0"),
        _campaign_daily),
    Query("ga_conversion_actions", lambda w: (
        "SELECT segments.conversion_action_name, segments.conversion_action_category, "
        "metrics.conversions FROM customer "
        f"WHERE segments.date BETWEEN '{w.settled_start}' AND '{w.settled_end}'"),
        _conversion_actions),
    Query("offline_conversions_daily", lambda w: (
        "SELECT segments.date, segments.conversion_action_category, "
        "metrics.all_conversions_by_conversion_date FROM customer "
        f"WHERE segments.date BETWEEN '{w.start}' AND '{w.end}' "
        "AND segments.conversion_action_category IN "
        "('QUALIFIED_LEAD', 'CONVERTED_LEAD', 'IMPORTED_LEAD')"),
        _offline),
    Query("campaign_snapshot", lambda w: (
        "SELECT segments.date, campaign.id, campaign.name, campaign.advertising_channel_type, "
        "campaign.bidding_strategy_type, campaign.bidding_strategy_system_status, "
        "campaign.target_cpa.target_cpa_micros, campaign.maximize_conversions.target_cpa_micros, "
        "campaign.target_roas.target_roas, campaign.maximize_conversion_value.target_roas, "
        "campaign_budget.amount_micros, metrics.cost_micros, metrics.conversions, "
        "metrics.conversions_value, metrics.impressions, "
        "metrics.search_budget_lost_impression_share, metrics.search_rank_lost_impression_share "
        f"FROM campaign WHERE segments.date BETWEEN '{w.settled_start}' AND '{w.settled_end}' "
        "AND metrics.impressions > 0"),
        _snapshot, note="Dato di Ads Guardian: qui finché Ads Guardian non è acceso"),
    Query("change_events", lambda w: (
        "SELECT change_event.change_date_time, change_event.change_resource_type, "
        "change_event.resource_change_operation, change_event.changed_fields, "
        "change_event.old_resource, change_event.new_resource, change_event.client_type, "
        "change_event.campaign, campaign.name FROM change_event "
        f"WHERE change_event.change_date_time >= '{w.changes_start}' "
        f"AND change_event.change_date_time <= '{w.end + timedelta(days=1)}' "
        "AND change_event.change_resource_type IN "
        "('CAMPAIGN', 'CAMPAIGN_BUDGET', 'AD_GROUP', 'AD_GROUP_AD', 'CAMPAIGN_CRITERION') "
        "ORDER BY change_event.change_date_time DESC LIMIT 10000"),
        _changes, note="Google tiene 30 giorni di cronologia"),
    Query("object_status", lambda w: (
        "SELECT campaign.id, campaign.name, campaign.bidding_strategy_system_status, "
        "campaign.experiment_type FROM campaign WHERE campaign.status = 'ENABLED'"),
        _status,
        note="campaign.experiment_type e la campagna base dell'esperimento: da verificare"),
    Query("ga_search_terms", lambda w: (
        "SELECT campaign.id, campaign.name, search_term_view.search_term, "
        "search_term_view.status, metrics.impressions, metrics.clicks, metrics.cost_micros, "
        "metrics.conversions FROM search_term_view "
        f"WHERE segments.date BETWEEN '{w.start}' AND '{w.end}' AND metrics.cost_micros > 0"),
        _search_terms, note="Solo Search: le PMax hanno campaign_search_term_insight"),
]

# Campagne coinvolte in un esperimento attivo (anche la campagna base): da verificare
EXPERIMENT_GAQL = ("SELECT experiment_arm.campaigns, experiment.status FROM experiment_arm "
                   "WHERE experiment.status = 'ENABLED'")


def extract(reader: Reader, customer_id: str, today: date, days: int | None = None,
            tables: list[str] | None = None) -> dict[str, list[dict]]:
    """Le tabelle del Copilota per un account Google, lette con le API."""
    w = Window.build(today, days)
    acc = customer_id.replace("-", "")
    out: dict[str, list[dict]] = {}
    for q in QUERIES:
        if tables and q.table not in tables:
            continue
        rows = reader.rows(acc, q.gaql(w))
        if q.table == "campaign_snapshot" or q.table == "ga_search_terms":
            out[q.table] = q.to_rows(rows, acc, w)
        elif q.table == "object_status":
            arms = reader.rows(acc, EXPERIMENT_GAQL)
            in_test = {_id(c) for a in arms for c in a.get("experiment_arm.campaigns") or []}
            out[q.table] = q.to_rows(rows, acc, in_test)
        else:
            out[q.table] = q.to_rows(rows, acc)
    return out


def merge(old: list[dict], new: list[dict], account_id: str) -> list[dict]:
    """Le righe nuove dell'account prendono il posto delle sue vecchie; le altre restano."""
    acc = account_id.replace("-", "")
    return [r for r in old if str(r.get("account_id", "")).replace("-", "") != acc] + new


# ---------- client vero ----------

def _value(obj: Any) -> Any:
    """Valore leggibile da un campo proto-plus: enum per nome, liste e messaggi annidati."""
    if hasattr(obj, "name") and hasattr(obj, "value") and isinstance(obj.value, int):
        return obj.name
    if isinstance(obj, (str, int, float, bool)) or obj is None:
        return obj
    if hasattr(obj, "paths"):  # FieldMask
        return list(obj.paths)
    try:
        return [_value(x) for x in obj]
    except TypeError:
        return obj


def _fields(gaql: str) -> list[str]:
    head = gaql.split(" FROM ", 1)[0].replace("SELECT", "", 1)
    return [f.strip() for f in head.split(",")]


def _get(row: Any, path: str) -> Any:
    obj = row
    for part in path.split("."):
        obj = getattr(obj, part, None)
        if obj is None:
            return None
    return _value(obj)


def _flatten_resource(prefix: str, obj: Any, out: dict) -> None:
    """old_resource / new_resource di change_event: solo i campi seguiti in TRACKED."""
    for leaf, (res, _, _) in TRACKED.items():
        sub = getattr(obj, res, None)
        for path in (leaf, f"target_cpa.{leaf}", f"target_roas.{leaf}"):
            val = _get(sub, path) if sub is not None else None
            if val not in (None, "", 0):
                out[f"{prefix}.{res}.{path}"] = val


class GoogleAdsReader:  # pragma: no cover - richiede credenziali e rete
    """Lettore vero: GoogleAdsService.search_stream, una connessione per query."""

    def __init__(self, config: dict):
        from google.ads.googleads.client import GoogleAdsClient

        self.client = GoogleAdsClient.load_from_dict(config, version=API_VERSION)
        self.service = self.client.get_service("GoogleAdsService")

    def rows(self, customer_id: str, gaql: str) -> list[dict]:
        fields = _fields(gaql)
        out = []
        for batch in self.service.search_stream(customer_id=customer_id, query=gaql):
            for row in batch.results:
                r = {}
                for f in fields:
                    if f in ("change_event.old_resource", "change_event.new_resource"):
                        _flatten_resource(f, _get_raw(row, f), r)
                    else:
                        r[f] = _get(row, f)
                out.append(r)
        return out


def _get_raw(row: Any, path: str) -> Any:  # pragma: no cover
    obj = row
    for part in path.split("."):
        obj = getattr(obj, part)
    return obj


def reader_from_env() -> GoogleAdsReader | None:  # pragma: no cover - richiede credenziali
    """Lettore con le credenziali di lettura (.env tramite copilota.settings), o None se mancano.

    Dal 9/9/2026 il developer token non serve più: l'accesso alle API dipende dal livello del
    progetto Google Cloud del client OAuth (Explorer: fino a 2.880 operazioni al giorno su
    account veri). Se GOOGLE_ADS_DEVELOPER_TOKEN c'è, lo passiamo comunque.
    Fonte: https://developers.google.com/google-ads/api/docs/api-policy/developer-token
    """
    from copilota.settings import get_settings

    s = get_settings()
    if not (s.google_ads_client_id and s.google_ads_client_secret
            and s.google_ads_refresh_token and s.google_ads_login_customer_id):
        return None
    cfg = {"client_id": s.google_ads_client_id,
           "client_secret": s.google_ads_client_secret.get_secret_value(),
           "refresh_token": s.google_ads_refresh_token.get_secret_value(),
           "login_customer_id": s.google_ads_login_customer_id.replace("-", ""),
           "use_proto_plus": True}
    if s.google_ads_developer_token:
        cfg["developer_token"] = s.google_ads_developer_token.get_secret_value()
    return GoogleAdsReader(cfg)
