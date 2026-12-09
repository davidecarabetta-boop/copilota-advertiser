"""Estrae da Google Ads, con le API ufficiali, le tabelle del Copilota per un cliente.

Solo lettura. Ponte finché non c'è l'estrazione notturna in BigQuery (fase 01): scrive i CSV
in data/<cliente>/, sostituendo le righe degli account Google del cliente e lasciando le altre
(Meta, CRM, input a mano). Prima di sovrascrivere un file ne tiene una copia .bak del giorno.

Uso:
  python scripts/estrai_google.py <cliente> [--giorni 56] [--tabelle t1,t2] [--prova]

--prova stampa le query GAQL senza chiamare Google (non servono credenziali).
Credenziali di lettura nel .env: GOOGLE_ADS_CLIENT_ID, GOOGLE_ADS_CLIENT_SECRET,
GOOGLE_ADS_REFRESH_TOKEN, GOOGLE_ADS_LOGIN_CUSTOMER_ID (MCC).
"""

import argparse
import shutil
import sys
from datetime import date
from pathlib import Path

from copilota import gads_api
from copilota.data import CsvSource, write_table

ROOT = Path(__file__).resolve().parents[1] / "data"


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("cliente")
    p.add_argument("--giorni", type=int, default=56)
    p.add_argument("--tabelle", default="")
    p.add_argument("--prova", action="store_true")
    args = p.parse_args()
    folder = ROOT / args.cliente
    tables = [t for t in args.tabelle.split(",") if t] or None
    today = date.today()

    if args.prova:
        w = gads_api.Window.build(today, args.giorni)
        for q in gads_api.QUERIES:
            if not tables or q.table in tables:
                print(f"-- {q.table}{'  (' + q.note + ')' if q.note else ''}\n{q.gaql(w)}\n")
        return 0

    accounts = [a for a in CsvSource(folder).read("accounts") if a["platform"] == "google"]
    if not accounts:
        print(f"Nessun account Google in {folder / 'accounts.csv'}", file=sys.stderr)
        return 1
    reader = gads_api.reader_from_env()
    if reader is None:
        print("Mancano le credenziali di lettura Google Ads nel .env (vedi .env.example).",
              file=sys.stderr)
        return 1

    source = CsvSource(folder)
    for a in accounts:
        new = gads_api.extract(reader, a["account_id"], today, args.giorni, tables)
        for table, rows in new.items():
            path = folder / f"{table}.csv"
            try:
                old = source.read(table)
            except FileNotFoundError:
                old = []
            if path.exists():
                backup = path.with_name(f"{path.name}.bak-{today:%Y%m%d}")
                if not backup.exists():
                    shutil.copy2(path, backup)
            merged = gads_api.merge(old, rows, a["account_id"])
            write_table(folder, table, merged)
            source = CsvSource(folder)  # rilegge i file appena scritti
            print(f"[{a['account_id']}] {table}: {len(rows)} righe")
    return 0


if __name__ == "__main__":
    sys.exit(main())
