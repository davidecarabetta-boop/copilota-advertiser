"""Lettura di GA4 con la Data API ufficiale (solo lettura, scope analytics.readonly).

È il riscontro esterno delle conversioni delle piattaforme per gli e-commerce (come il CRM per i
lead): ordini e fatturato per giorno e per campagna Google, ultimo clic non diretto. Produce le
stesse tabelle che oggi arrivano dagli export dell'MCP GA4 (`ga4_daily`, `ga4_campaign_sales`),
con le stesse query di skill/riferimenti/ecommerce.md. Solo conteggi e fatturato, nessun dato
personale.

La proprietà sta in config/clienti/<cliente>.yaml (`ga4_property_id`); le sorgenti che valgono
come traffico a pagamento di ogni piattaforma in `ga4_sorgenti` (di base solo google / cpc).
Credenziali: account di servizio con accesso «Visualizzatore» alla proprietà
(GOOGLE_APPLICATION_CREDENTIALS) o le credenziali predefinite di gcloud.
API: https://analyticsdata.googleapis.com/v1beta (runReport).
"""

from datetime import date
from typing import Protocol

from copilota.gads_api import Window

ENDPOINT = "https://analyticsdata.googleapis.com/v1beta/properties/{}:runReport"
SCOPE = "https://www.googleapis.com/auth/analytics.readonly"
METRICS = ["sessions", "transactions", "purchaseRevenue"]
DEFAULT_SOURCES = {"google": ["google / cpc"]}


class Reader(Protocol):
    def run(self, property_id: str, body: dict) -> list[dict]:
        """Righe del report come dizionari {nome dimensione o metrica: valore (testo)}."""


def _body(dims: list[str], start: date, end: date, source_mediums: list[str]) -> dict:
    return {"dateRanges": [{"startDate": str(start), "endDate": str(end)}],
            "dimensions": [{"name": d} for d in dims],
            "metrics": [{"name": m} for m in METRICS],
            "dimensionFilter": {"filter": {"fieldName": "sessionSourceMedium",
                                           "inListFilter": {"values": source_mediums}}},
            "limit": 100000}


def _metrics(r: dict) -> dict:
    return {"sessions": int(float(r.get("sessions") or 0)),
            "transactions": int(float(r.get("transactions") or 0)),
            "revenue": round(float(r.get("purchaseRevenue") or 0), 2)}


def extract(reader: Reader, profile: dict, accounts: list[dict], today: date,
            days: int | None = None) -> dict[str, list[dict]]:
    """`profile`: config/clienti/<cliente>.yaml. `accounts`: righe di accounts.csv del cliente."""
    prop = str(profile.get("ga4_property_id") or "").strip()
    if not prop:
        return {}
    client = accounts[0]["client"] if accounts else profile.get("cliente", "")
    sources = profile.get("ga4_sorgenti") or DEFAULT_SOURCES
    w = Window.build(today, days)
    daily: list[dict] = []
    for platform, mediums in sources.items():
        for r in reader.run(prop, _body(["date"], w.start, w.end, mediums)):
            d = r["date"]
            daily.append({"date": date(int(d[:4]), int(d[4:6]), int(d[6:])).isoformat(),
                          "client": client, "source": platform, **_metrics(r)})
    out = {"ga4_daily": sorted(daily, key=lambda x: (x["date"], x["source"]))}
    google = [a for a in accounts if a["platform"] == "google"]
    if google and "google" in sources:
        # GA4 non sa a quale account Google appartiene la campagna: con un solo account è
        # quello; con più account le righe vanno abbinate per campaign_id (sotto).
        rows = reader.run(prop, _body(["sessionCampaignId", "sessionCampaignName"],
                                      w.settled_start, w.settled_end, sources["google"]))
        out["ga4_campaign_sales"] = [{
            "account_id": google[0]["account_id"], "campaign_id": r["sessionCampaignId"],
            "campaign_name": r["sessionCampaignName"], "date_from": str(w.settled_start),
            "date_to": str(w.settled_end), **_metrics(r),
        } for r in rows if r["sessionCampaignId"] not in ("(not set)", "")]
    return out


def assign_accounts(rows: list[dict], campaigns: list[dict]) -> list[dict]:
    """Con più account Google: ogni campagna va all'account che la possiede
    (da ga_campaign_daily o campaign_snapshot); le campagne sconosciute restano fuori."""
    owner = {str(c["campaign_id"]): c["account_id"] for c in campaigns}
    return [{**r, "account_id": owner[r["campaign_id"]]} for r in rows
            if r["campaign_id"] in owner]


# ---------- client vero ----------

class DataApiReader:  # pragma: no cover - richiede credenziali e rete
    """runReport con le credenziali predefinite di Google, solo lettura, con paginazione."""

    def __init__(self):
        import google.auth
        from google.auth.transport.requests import AuthorizedSession

        creds, _ = google.auth.default(scopes=[SCOPE])
        self.session = AuthorizedSession(creds)

    def run(self, property_id: str, body: dict) -> list[dict]:
        out, offset = [], 0
        while True:
            res = self.session.post(ENDPOINT.format(property_id),
                                    json={**body, "offset": offset}, timeout=120)
            if res.status_code != 200:
                err = (res.json().get("error") or {}) if res.content else {}
                raise RuntimeError(f"GA4 {res.status_code}: {err.get('message', '')}")
            data = res.json()
            dims = [h["name"] for h in data.get("dimensionHeaders") or []]
            mets = [h["name"] for h in data.get("metricHeaders") or []]
            rows = data.get("rows") or []
            for r in rows:
                pairs = [*zip(dims, r["dimensionValues"], strict=True),
                         *zip(mets, r["metricValues"], strict=True)]
                out.append({n: v["value"] for n, v in pairs})
            offset += len(rows)
            if not rows or offset >= int(data.get("rowCount") or 0):
                return out


def reader_from_env() -> DataApiReader | None:  # pragma: no cover - richiede credenziali
    try:
        return DataApiReader()
    except Exception:  # noqa: BLE001 - credenziali assenti: lo dice lo script
        return None
