"""Estrae da Google Ads e Meta Ads, con le API ufficiali, le tabelle del Copilota per un cliente.

Solo lettura. Ponte finché non c'è l'estrazione notturna in BigQuery (fase 01): scrive i CSV
in data/<cliente>/, sostituendo le righe dell'account estratto e lasciando le altre (l'altra
piattaforma, CRM, input a mano). Prima di sovrascrivere un file ne tiene una copia .bak del
giorno. Le creatività Meta passano da import_meta_creatives (scarica le immagini).

Uso:
  python scripts/estrai.py <cliente> [--piattaforma google|meta] [--giorni 56]
                           [--tabelle t1,t2] [--prova]

--prova stampa le letture senza chiamare le piattaforme (non servono credenziali).
Credenziali di lettura nel .env (vedi .env.example): GOOGLE_ADS_* e META_ACCESS_TOKEN.
"""

import argparse
import shutil
import sys
from datetime import date
from pathlib import Path

import import_meta_creatives

from copilota import gads_api, meta_api
from copilota.data import CsvSource, write_table

ROOT = Path(__file__).resolve().parents[1] / "data"
PLATFORMS = {"google": gads_api, "meta": meta_api}


class _Printer:
    """Lettore finto per --prova: stampa cosa leggerebbe."""

    def rows(self, customer_id, gaql):
        print(f"-- google {customer_id}\n{gaql}\n")
        return []

    def get(self, path, params):
        print(f"-- meta GET {path}\n   {params}\n")
        return []


def _save(folder: Path, table: str, rows: list[dict], account_id: str, today: date) -> None:
    path = folder / f"{table}.csv"
    old = CsvSource(folder).read(table) if path.exists() else []
    if path.exists():
        backup = path.with_name(f"{path.name}.bak-{today:%Y%m%d}")
        if not backup.exists():
            shutil.copy2(path, backup)
    write_table(folder, table, gads_api.merge(old, rows, account_id))


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("cliente")
    p.add_argument("--piattaforma", choices=list(PLATFORMS))
    p.add_argument("--giorni", type=int, default=56)
    p.add_argument("--tabelle", default="")
    p.add_argument("--prova", action="store_true")
    args = p.parse_args()
    folder = ROOT / args.cliente
    tables = [t for t in args.tabelle.split(",") if t] or None
    today = date.today()

    accounts = [a for a in CsvSource(folder).read("accounts")
                if a["platform"] in PLATFORMS
                and (not args.piattaforma or a["platform"] == args.piattaforma)]
    if not accounts:
        print(f"Nessun account Google o Meta in {folder / 'accounts.csv'}", file=sys.stderr)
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
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
