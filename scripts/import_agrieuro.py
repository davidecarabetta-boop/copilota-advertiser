"""Costruisce data/<cliente>/ per un e-commerce Google Ads + GA4 dagli export JSON degli MCP.

Ponte finché non c'è l'estrazione notturna (fase 01). Gli export si producono con le query di
skill/riferimenti/ecommerce.md e si salvano in una cartella:
  daily.json            campaign per giorno (60 giorni)
  snapshot.json         campaign sulla finestra assestata, con target e quote perse
  conv_actions.json     customer per conversion_action (30 giorni)
  conv_by_action.json   campaign per conversion_action sulla finestra assestata
  ga4_campaign.json     GA4 google / cpc per sessionCampaignId (finestra assestata)
  ga4_daily.json        GA4 google / cpc per giorno (60 giorni)

Uso:
  python scripts/import_agrieuro.py <cartella_export> <cartella_out> <account_id> <cliente>
         <date_from> <date_to>
"""

import csv
import json
import sys
from datetime import date
from pathlib import Path

from copilota.data import SCHEMAS

PROFIT_ACTIONS = {"Profit"}  # azioni il cui valore è il margine, non il fatturato


def load(p: Path):
    d = json.loads(p.read_text(encoding="utf-8"))
    return d.get("result", d) if isinstance(d, dict) and "result" in d else d


def write(out: Path, table: str, rows: list[dict]) -> None:
    cols = list(SCHEMAS[table])
    out.mkdir(parents=True, exist_ok=True)
    with open(out / f"{table}.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: "" if r.get(c) is None else r.get(c) for c in cols})
    print(f"{table}.csv: {len(rows)} righe")


def ga4_rows(p: Path) -> list[list[str]]:
    d = json.loads(p.read_text(encoding="utf-8"))
    return [[v["value"] for v in r["dimension_values"]] + [v["value"] for v in r["metric_values"]]
            for r in d.get("rows", [])]


def main() -> None:
    src, out, acc, client, d_from, d_to = sys.argv[1:7]
    src, out = Path(src), Path(out)

    write(out, "accounts", [{"account_id": acc, "platform": "google", "client": client,
                             "name": f"{client.title()} (Italia)",
                             "objective": "vendita_con_valore", "currency": "EUR",
                             "timezone": "Europe/Rome"}])

    daily = [{
        "date": r["segments.date"], "account_id": acc, "campaign_id": str(r["campaign.id"]),
        "campaign_name": r["campaign.name"],
        "campaign_type": r["campaign.advertising_channel_type"],
        "status": r["campaign.status"], "bidding_strategy": r["campaign.bidding_strategy_type"],
        "budget": r.get("campaign_budget.amount_micros", 0) / 1e6,
        "cost": round(r["metrics.cost_micros"] / 1e6, 2), "impressions": r["metrics.impressions"],
        "clicks": r["metrics.clicks"], "conversions": round(r["metrics.conversions"], 2),
        "conversions_value": round(r["metrics.conversions_value"], 2),
    } for r in load(src / "daily.json")]
    write(out, "ga_campaign_daily", daily)

    write(out, "ga_conversion_actions", [{
        "account_id": acc, "conversion_action": r["segments.conversion_action_name"],
        "category": r["segments.conversion_action_category"],
        "conversions": round(r["metrics.conversions"], 2),
    } for r in load(src / "conv_actions.json")])

    def pct(v):
        return None if v is None else round(float(v) * 100, 1)

    # su quale azione ottimizza ogni campagna: Profit (margine) o SITO (fatturato)
    basis = {}
    for r in load(src / "conv_by_action.json"):
        if r["metrics.conversions"] > 0:
            basis[str(r["campaign.id"])] = ("profitto" if r["segments.conversion_action_name"]
                                            in PROFIT_ACTIONS else "fatturato")
    snap = []
    for r in load(src / "snapshot.json"):
        troas = (r.get("campaign.maximize_conversion_value.target_roas")
                 or r.get("campaign.target_roas.target_roas"))
        tcpa = r.get("campaign.maximize_conversions.target_cpa_micros")
        snap.append({
            "account_id": acc, "platform": "google", "campaign_id": str(r["campaign.id"]),
            "campaign_name": r["campaign.name"],
            "campaign_type": r["campaign.advertising_channel_type"],
            "bidding": r["campaign.bidding_strategy_type"],
            "bid_status": r.get("campaign.bidding_strategy_system_status", ""),
            "date_from": d_from, "date_to": d_to,
            "spend": round(r["metrics.cost_micros"] / 1e6, 2),
            "conversions": round(r["metrics.conversions"], 2),
            "conversions_value": round(r["metrics.conversions_value"], 2),
            "target_cpa": round(tcpa / 1e6, 2) if tcpa else None,
            "target_roas": troas or None,
            "target_source": "piattaforma" if (troas or tcpa) else "",
            "budget_daily": r.get("campaign_budget.amount_micros", 0) / 1e6 or None,
            "lost_is_budget_pct": pct(r.get("metrics.search_budget_lost_impression_share")),
            "lost_is_rank_pct": pct(r.get("metrics.search_rank_lost_impression_share")),
            "value_basis": basis.get(str(r["campaign.id"]), ""),
        })
    write(out, "campaign_snapshot", snap)

    write(out, "ga4_campaign_sales", [{
        "account_id": acc, "campaign_id": cid, "campaign_name": name, "date_from": d_from,
        "date_to": d_to, "sessions": int(s), "transactions": int(t), "revenue": round(float(v), 2),
    } for cid, name, s, t, v in ga4_rows(src / "ga4_campaign.json") if cid != "(not set)"])

    write(out, "ga4_daily", [{
        "date": date(int(d[:4]), int(d[4:6]), int(d[6:])).isoformat(), "client": client,
        "source": "google", "sessions": int(s), "transactions": int(t),
        "revenue": round(float(v), 2),
    } for d, s, t, v in ga4_rows(src / "ga4_daily.json")])

    # Tabelle che per un e-commerce solo Google restano vuote: servono le intestazioni
    for table in ("meta_ad_daily", "meta_campaigns", "backend_daily", "offline_conversions_daily",
                  "creative_concepts", "change_events"):
        if not (out / f"{table}.csv").exists():
            write(out, table, [])
    if not (out / "tracking_status.csv").exists():
        write(out, "tracking_status", [{"account_id": acc, "optimization_event":
                                        "Profit (PMax) e SITO (le altre)"}])


if __name__ == "__main__":
    main()
