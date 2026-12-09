"""Estrae da Google Ads, Meta Ads e GA4, con le API ufficiali, le tabelle del Copilota.

Solo lettura. Ponte finché non c'è l'estrazione notturna in BigQuery (fase 01): scrive i CSV
in data/<cliente>/, sostituendo le righe dell'account estratto e lasciando le altre (l'altra
piattaforma, CRM, input a mano). Prima di sovrascrivere un file ne tiene una copia .bak del
giorno. Le creatività Meta passano da import_meta_creatives (scarica le immagini).

Uso:
  python scripts/estrai.py <cliente> [--piattaforma google|meta|ga4] [--giorni 56]
                           [--tabelle t1,t2] [--prova]

--prova stampa le letture senza chiamare le piattaforme (non servono credenziali).
Credenziali di lettura nel .env (vedi .env.example): GOOGLE_ADS_* e META_ACCESS_TOKEN; per GA4
l'account di servizio di GOOGLE_APPLICATION_CREDENTIALS (o gcloud), proprietà e sorgenti in
config/clienti/<cliente>.yaml (ga4_property_id, ga4_sorgenti).
"""

import argparse
import shutil
import sys
from datetime import date
from pathlib import Path

import import_meta_creatives

from copilota import ga4_api, gads_api, meta_api
from copilota.config import load_client
from copilota.data import CsvSource, write_table

ROOT = Path(__file__).resolve().parents[1] / "data"
PLATFORMS = {"google": gads_api, "meta": meta_api}
CHOICES = [*PLATFORMS, "ga4"]


class _Printer:
    """Lettore finto per --prova: stampa cosa leggerebbe."""

    def rows(self, customer_id, gaql):
        print(f"-- google {customer_id}\n{gaql}\n")
        return []

    def run(self, property_id, body):
        print(f"-- ga4 runReport properties/{property_id}\n   {body}\n")
        return []

    def get(self, path, params):
        print(f"-- meta GET {path}\n   {params}\n")
        return []


def _norm(v) -> str:
    return str(v or "").replace("-", "").lower()


def _save(folder: Path, table: str, rows: list[dict], account_id: str, today: date,
          key: str = "account_id") -> None:
    """Sostituisce le righe con lo stesso `key` (account, o cliente per ga4_daily)."""
    path = folder / f"{table}.csv"
    old = CsvSource(folder).read(table) if path.exists() else []
    if path.exists():
        backup = path.with_name(f"{path.name}.bak-{today:%Y%m%d}")
        if not backup.exists():
            shutil.copy2(path, backup)
    kept = [r for r in old if _norm(r.get(key)) != _norm(account_id)]
    write_table(folder, table, kept + rows)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("cliente")
    p.add_argument("--piattaforma", choices=CHOICES)
    p.add_argument("--giorni", type=int, default=56)
    p.add_argument("--tabelle", default="")
    p.add_argument("--prova", action="store_true")
    args = p.parse_args()
    folder = ROOT / args.cliente
    tables = [t for t in args.tabelle.split(",") if t] or None
    today = date.today()

    all_accounts = CsvSource(folder).read("accounts")
    accounts = [a for a in all_accounts if a["platform"] in PLATFORMS
                and (not args.piattaforma or a["platform"] == args.piattaforma)]
    profile = load_client(args.cliente)
    if not accounts and not profile.get("ga4_property_id"):
        print(f"Nessun account Google o Meta in {folder / 'accounts.csv'} e nessuna proprietà "
              "GA4 nella configurazione del cliente", file=sys.stderr)
        return 1
    ok = True
    for a in accounts:
        module = PLATFORMS[a["platform"]]
        reader = _Printer() if args.prova else module.reader_from_env()
        if reader is None:
            print(f"[{a['account_id']}] mancano le credenziali di lettura {a['platform']} "
                  "nel .env (vedi .env.example)", file=sys.stderr)
            ok = False
            continue
        new = module.extract(reader, a["account_id"], today, args.giorni, tables)
        if args.prova:
            continue
        for table, rows in new.items():
            if table == "meta_ad_creatives_export":
                rows = import_meta_creatives.convert(rows[0], a["account_id"], folder)
                import_meta_creatives.write(rows, folder, a["account_id"])
                print(f"[{a['account_id']}] meta_ad_creatives: {len(rows)} annunci")
                continue
            _save(folder, table, rows, a["account_id"], today)
            print(f"[{a['account_id']}] {table}: {len(rows)} righe")
    if args.piattaforma in (None, "ga4") and (not tables or set(tables) & set(GA4_TABLES)):
        ok = _ga4(folder, profile, all_accounts, today, args) and ok
    return 0 if ok else 1


GA4_TABLES = ("ga4_daily", "ga4_campaign_sales")


def _ga4(folder: Path, profile: dict, accounts: list[dict], today: date, args) -> bool:
    if not profile.get("ga4_property_id"):
        print("[ga4] nessuna ga4_property_id nella configurazione del cliente: salto",
              file=sys.stderr)
        return True
    reader = _Printer() if args.prova else ga4_api.reader_from_env()
    if reader is None:
        print("[ga4] mancano le credenziali Google (GOOGLE_APPLICATION_CREDENTIALS o gcloud)",
              file=sys.stderr)
        return False
    new = ga4_api.extract(reader, profile, accounts, today, args.giorni)
    if args.prova:
        return True
    google = [a for a in accounts if a["platform"] == "google"]
    if len(google) > 1 and "ga4_campaign_sales" in new:
        campaigns = CsvSource(folder).read("ga_campaign_daily")
        new["ga4_campaign_sales"] = ga4_api.assign_accounts(new["ga4_campaign_sales"], campaigns)
    client = accounts[0]["client"] if accounts else profile.get("cliente", "")
    _save(folder, "ga4_daily", new.get("ga4_daily", []), client, today, key="client")
    print(f"[ga4] ga4_daily: {len(new.get('ga4_daily', []))} righe")
    if "ga4_campaign_sales" in new:
        for g in google:
            rows = [r for r in new["ga4_campaign_sales"] if r["account_id"] == g["account_id"]]
            _save(folder, "ga4_campaign_sales", rows, g["account_id"], today)
        print(f"[ga4] ga4_campaign_sales: {len(new['ga4_campaign_sales'])} campagne")
    return True


if __name__ == "__main__":
    sys.exit(main())
