"""Aggancio ad Ads Guardian: lettura dal suo warehouse BigQuery (disegnato, non attivo).

Regola fissa: ogni dato che Ads Guardian ha si prende sempre da lì; il Copilota calcola solo
quello che manca. Il resto del Copilota legge solo da un `DataSource`, quindi l'aggancio è un
`DataSource` in più, messo davanti a quello di oggi (`LayeredSource`): nessun altro modulo cambia.

Stato (2026-11-29): accesso al BigQuery sì, al codice di Ads Guardian no. Non sappiamo con
quali regole calcola alert, pacing e proposte di budget, né i nomi di tabelle e campi. Per
questo `config/ads_guardian.yaml` ha `attivo: false` e i campi «da_confermare»: finché è così
`AdsGuardianSource` non fa nessuna query e il Copilota lavora come prima.

Cosa resta da fare per accenderlo: docs/ads_guardian.md.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache
from typing import Any

import yaml

from copilota.config import CONFIG_DIR
from copilota.data import SCHEMAS, DataSource, Row

PLACEHOLDER = "da_confermare"
OWN_TABLES = {  # tabelle che esistono solo in Ads Guardian (non le calcola il Copilota)
    "ag_alerts": {"date": date.fromisoformat, "account_id": str, "campaign_id": str,
                  "kind": str, "severity": str, "message": str},
    "ag_budget_proposals": {"date": date.fromisoformat, "account_id": str, "campaign_id": str,
                            "budget_current": float, "budget_proposed": float, "reason": str},
}
SOURCE_LABEL = "Ads Guardian"


class NotConfigured(RuntimeError):
    """L'aggancio è spento o mancano nomi di tabelle e campi: si usa la fonte di oggi."""


@lru_cache(maxsize=1)
def load_config() -> dict:
    f = CONFIG_DIR / "ads_guardian.yaml"
    return yaml.safe_load(f.read_text(encoding="utf-8")) if f.exists() else {"attivo": False}


def missing_fields(cfg: dict, table: str) -> list[str]:
    """Cosa manca in config per leggere `table` (vuoto = pronta)."""
    bq, t = cfg.get("bigquery") or {}, (cfg.get("tabelle") or {}).get(table)
    if t is None:
        return [f"tabelle.{table}"]
    out = [f"bigquery.{k}" for k in ("progetto", "dataset") if bq.get(k) in (None, PLACEHOLDER)]
    out += [f"tabelle.{table}.{k}" for k in ("tabella", "data") if t.get(k) == PLACEHOLDER]
    out += [f"tabelle.{table}.campi.{k}" for k, v in (t.get("campi") or {}).items()
            if v == PLACEHOLDER]
    return out


def build_query(cfg: dict, table: str, accounts: list[str], today: date) -> tuple[str, dict]:
    """SQL parametrico per una tabella. La fotografia è aggregata sulla finestra assestata."""
    bq, t = cfg["bigquery"], cfg["tabelle"][table]
    src = f"`{bq['progetto']}.{bq['dataset']}.{t['tabella']}`"
    fields = t["campi"]
    params: dict[str, Any] = {"accounts": accounts}
    if table == "campaign_snapshot":
        end = today - timedelta(days=bq.get("giorni_assestamento", 7))
        start = end - timedelta(days=bq.get("giorni_finestra", 30) - 1)
        params.update(start=start, end=end)
        keys = ["account_id", "platform", "campaign_id", "campaign_name"]
        sums = ["spend", "conversions", "conversions_value"]
        lasts = [k for k in fields if k not in keys + sums]
        sel = [f"{fields[k]} AS {k}" for k in keys]
        sel += [f"SUM({fields[k]}) AS {k}" for k in sums if k in fields]
        # target, budget pianificato e pacing: il valore dell'ultimo giorno della finestra
        sel += [f"ARRAY_AGG({fields[k]} IGNORE NULLS ORDER BY {t['data']} DESC LIMIT 1)"
                f"[SAFE_OFFSET(0)] AS {k}" for k in lasts]
        sql = (f"SELECT {', '.join(sel)}, @start AS date_from, @end AS date_to FROM {src} "
               f"WHERE {fields['account_id']} IN UNNEST(@accounts) "
               f"AND {t['data']} BETWEEN @start AND @end "
               f"GROUP BY {', '.join(fields[k] for k in keys)}")
        return sql, params
    sel = ", ".join(f"{v} AS {k}" for k, v in fields.items())
    return f"SELECT {sel} FROM {src} WHERE {fields['account_id']} IN UNNEST(@accounts)", params


@dataclass
class AdsGuardianSource:
    """`DataSource` sul warehouse di Ads Guardian. `client` è un google.cloud.bigquery.Client
    (o un finto nei test). Solleva NotConfigured se l'aggancio è spento o incompleto."""

    accounts: list[str]
    today: date
    client: Any = None
    cfg: dict | None = None

    def tables(self) -> set[str]:
        cfg = self.cfg or load_config()
        return set(cfg.get("tabelle") or {})

    def read(self, table: str) -> list[Row]:
        cfg = self.cfg or load_config()
        if not cfg.get("attivo"):
            raise NotConfigured("Aggancio ad Ads Guardian spento (config/ads_guardian.yaml)")
        missing = missing_fields(cfg, table)
        if missing:
            raise NotConfigured("Mancano in config/ads_guardian.yaml: " + ", ".join(missing))
        sql, params = build_query(cfg, table, self.accounts, self.today)
        client = self.client or _bigquery_client(cfg)
        _dry_run(client, sql, params, cfg["bigquery"].get("max_byte_query"))
        rows = [dict(r) for r in client.query(sql, job_config=_job_config(params)).result()]
        schema = SCHEMAS.get(table) or OWN_TABLES[table]
        return [{k: r.get(k) for k in schema} for r in rows]  # campi mancanti: vuoti


def merge_snapshot(ag: list[Row], own: list[Row]) -> list[Row]:
    """Fotografia unita: per ogni campagna vince il valore di Ads Guardian, quando c'è; il
    Copilota riempie solo i campi vuoti. `target_source` dice da dove viene il target."""
    by_key = {(r["account_id"], r["campaign_id"]): dict(r) for r in own}
    for r in ag:
        key = (r["account_id"], r["campaign_id"])
        base = by_key.get(key, {k: None for k in SCHEMAS["campaign_snapshot"]})
        merged = {**base, **{k: v for k, v in r.items() if v not in (None, "")}}
        if r.get("target_cpa") is not None or r.get("target_roas") is not None:
            merged["target_source"] = SOURCE_LABEL
        by_key[key] = merged
    return list(by_key.values())


class LayeredSource:
    """Ads Guardian davanti, la fonte di oggi dietro. Se Ads Guardian non è configurato, o una
    tabella non ce l'ha, si legge come prima: il Copilota non si ferma."""

    def __init__(self, fallback: DataSource, ag: AdsGuardianSource):
        self.fallback, self.ag = fallback, ag
        self.notes: dict[str, str] = {}  # perché una tabella non è venuta da Ads Guardian

    def _ag(self, table: str) -> list[Row] | None:
        try:
            return self.ag.read(table)
        except NotConfigured as why:
            self.notes[table] = str(why)
            return None

    def read(self, table: str) -> list[Row]:
        if table in OWN_TABLES:
            return self._ag(table) or []
        if table not in self.ag.tables():
            return self.fallback.read(table)
        ag = self._ag(table)
        if ag is None:
            return self.fallback.read(table)
        try:
            own = self.fallback.read(table)
        except FileNotFoundError:
            own = []
        return merge_snapshot(ag, own) if table == "campaign_snapshot" else ag


def _bigquery_client(cfg: dict):  # pragma: no cover - richiede credenziali GCP
    from google.cloud import bigquery

    return bigquery.Client(project=cfg["bigquery"]["progetto"])


def _job_config(params: dict, dry_run: bool = False):  # pragma: no cover - libreria GCP
    from google.cloud import bigquery

    qp = []
    for k, v in params.items():
        if isinstance(v, list):
            qp.append(bigquery.ArrayQueryParameter(k, "STRING", v))
        elif isinstance(v, date):
            qp.append(bigquery.ScalarQueryParameter(k, "DATE", v))
        else:
            qp.append(bigquery.ScalarQueryParameter(k, "STRING", str(v)))
    return bigquery.QueryJobConfig(query_parameters=qp, dry_run=dry_run, use_query_cache=False)


def _dry_run(client, sql: str, params: dict, max_bytes: int | None) -> int:
    """Regola del progetto: dry run prima di ogni query, con la stima dei byte."""
    job = client.query(sql, job_config=_job_config(params, dry_run=True))
    n = job.total_bytes_processed or 0
    if max_bytes and n > max_bytes:
        raise RuntimeError(f"Query Ads Guardian troppo pesante: {n / 1e9:.1f} GB stimati")
    return n
