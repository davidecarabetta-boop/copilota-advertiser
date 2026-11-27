"""Attività del Copilota scartate: non si ripropongono ogni giorno.

Le attività che nascono dalle regole (accorpa campagne, campagna fuori KPI…) si ricalcolano
a ogni apertura. Se chi decide le scarta, il Copilota le tiene da parte fino a
`registro.riproponi_scartate_dopo_giorni` (soglie.yaml): dopo, se sono ancora vere, tornano.
Una proposta che cambia (es. un accorpamento con campagne diverse) è un'altra proposta.
"""

import re
from datetime import date, timedelta
from pathlib import Path

from copilota.data import CsvSource, Row, write_table

TABLE = "task_dismissals"


def key(rule: str | None, title: str) -> str:
    """Identità di una proposta: la regola più gli oggetti tra «», in ordine.

    I numeri nel titolo cambiano ogni giorno, gli oggetti no.
    """
    names = sorted(re.findall(r"«([^»]+)»", title))
    return f"{rule or '-'}|" + ("|".join(names) if names else title)


def read(folder: Path) -> list[Row]:
    try:
        return CsvSource(folder).read(TABLE)
    except FileNotFoundError:
        return []


def active(rows: list[Row], account_id: str, today: date) -> dict[str, Row]:
    """Scarti ancora validi per l'account, per chiave."""
    return {r["key"]: r for r in rows if r["account_id"] == account_id
            and (r["until"] is None or r["until"] >= today)}


def add(folder: Path, account_id: str, rule: str, title: str, today: date, days: int,
        who: str = "", note: str = "") -> Row:
    rows = [r for r in read(folder)
            if not (r["account_id"] == account_id and r["key"] == key(rule, title))]
    row = {"account_id": account_id, "key": key(rule, title), "rule": rule or "",
           "title": title, "decided": today, "until": today + timedelta(days=days),
           "who": who, "note": note}
    write_table(folder, TABLE, rows + [row])
    return row
