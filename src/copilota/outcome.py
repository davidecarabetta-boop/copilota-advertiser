"""Esito di una modifica applicata: prima e dopo sulla campagna, accanto al resto dell'account.

Stessa durata prima e dopo la data di applicazione (i giorni di verifica della voce del
registro). Se tutto l'account si è mosso allo stesso modo, il merito non è della modifica:
per questo il giudizio guarda la differenza tra la campagna e il resto dell'account.
Dice cosa è successo dopo la modifica, non prova che sia merito suo (per quello serve un test).
"""

from datetime import date, timedelta

from copilota.data import Row

ESITI = {
    "ok": ("Ha funzionato", "ok"),
    "bad": ("Peggiorato", "critico"),
    "none": ("Nessun effetto", ""),
    "na": ("Non giudicabile", ""),
}


def _safe(source, table: str) -> list:
    try:
        return source.read(table)
    except FileNotFoundError:
        return []


def _daily(source, platform: str, account_id: str) -> list[tuple[date, str, float, float]]:
    """(data, campagna, spesa, conversioni) giorno per giorno."""
    if platform == "google":
        return [(r["date"], r["campaign_id"], r["cost"], r["conversions"])
                for r in _safe(source, "ga_campaign_daily") if r["account_id"] == account_id]
    return [(r["date"], r["campaign_id"], r["spend"], r["leads"])
            for r in _safe(source, "meta_ad_daily") if r["account_id"] == account_id]


def _sum(rows, start: date, end: date, keep) -> dict:
    sel = [r for r in rows if start <= r[0] <= end and keep(r[1])]
    spend, conv = sum(r[2] for r in sel), sum(r[3] for r in sel)
    return {"spend": spend, "conv": conv, "cpa": spend / conv if conv else None}


def _pct(a: float | None, b: float | None) -> float | None:
    return (b - a) / a * 100 if a and b is not None else None


def _fmt_pct(v: float | None) -> str:
    return "—" if v is None else f"{v:+.0f}%".replace("-", "−")


def _eur(v: float | None) -> str:
    return "—" if v is None else f"{v:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")


def evaluate(source, e: Row, th: dict, log: list[Row]) -> dict | None:
    """Esito calcolato di una modifica applicata. None se non c'è niente da confrontare."""
    if e["kind"] != "modifica" or not e["applied"] or e["status"] not in ("applicata",
                                                                           "verificata"):
        return None
    ids = set(e["campaign_id"].split("|")) - {""}
    if not ids:
        return None
    cfg = th.get("esito") or {}
    days = e["check_after_days"] or 14
    rows = _daily(source, e["platform"], e["account_id"])
    if not rows:
        return None
    last = max(r[0] for r in rows)
    applied = e["applied"]
    before_from, before_to = applied - timedelta(days=days), applied - timedelta(days=1)
    after_from, after_to = applied, min(applied + timedelta(days=days - 1), last)
    n_after = (after_to - after_from).days + 1
    obj = {"before": _sum(rows, before_from, before_to, lambda c: c in ids),
           "after": _sum(rows, after_from, after_to, lambda c: c in ids)}
    rest = {"before": _sum(rows, before_from, before_to, lambda c: c not in ids),
            "after": _sum(rows, after_from, after_to, lambda c: c not in ids)}
    for x in (obj, rest):
        x["d_conv"] = _pct(x["before"]["conv"], x["after"]["conv"])
        x["d_cpa"] = _pct(x["before"]["cpa"], x["after"]["cpa"])
    res = {"days": days, "n_after": n_after, "obj": obj, "rest": rest,
           "before": (before_from, before_to), "after": (after_from, after_to)}

    # quando non si può giudicare
    why_not = None
    min_days = days * (cfg.get("giorni_dati_min_pct", 50)) / 100
    conv_min = cfg.get("conversioni_min_per_giudicare", 30)
    others = [x for x in log if x["id"] != e["id"] and x["kind"] == "modifica"
              and x["applied"] and x["status"] in ("applicata", "verificata")
              and ids & set(x["campaign_id"].split("|"))
              and abs((x["applied"] - applied).days) < days]
    if n_after < min_days:
        why_not = f"dopo la modifica ci sono solo {max(n_after, 0)} giorni di dati su {days}"
    elif min(obj["before"]["conv"], obj["after"]["conv"]) < conv_min:
        why_not = (f"troppo poche conversioni per giudicare (servono almeno {conv_min} "
                   "prima e dopo)")
    elif others:
        why_not = f"nello stesso periodo c'è stata un'altra modifica: «{others[0]['title']}»"

    v = cfg.get("variazione_min_pct", 10)
    if why_not:
        verdict = "na"
    else:
        rel_conv = (obj["d_conv"] or 0) - (rest["d_conv"] or 0)
        rel_cpa = (obj["d_cpa"] or 0) - (rest["d_cpa"] or 0)
        res.update(rel_conv=rel_conv, rel_cpa=rel_cpa)
        if (rel_cpa >= v and rel_conv < v) or (rel_conv <= -v and rel_cpa > -v):
            verdict = "bad"
        elif (rel_conv >= v and rel_cpa < v) or (rel_cpa <= -v and rel_conv > -v):
            verdict = "ok"
        else:
            verdict = "none"
    label, sev = ESITI[verdict]
    numbers = (f"Conversioni {obj['before']['conv']:.0f} → {obj['after']['conv']:.0f} "
               f"({_fmt_pct(obj['d_conv'])}), costo per conversione "
               f"{_eur(obj['before']['cpa'])} → {_eur(obj['after']['cpa'])} "
               f"({_fmt_pct(obj['d_cpa'])}). Resto dell'account: conversioni "
               f"{_fmt_pct(rest['d_conv'])}, costo per conversione {_fmt_pct(rest['d_cpa'])}.")
    meaning = {
        "ok": "Dopo la modifica la campagna è andata meglio del resto dell'account.",
        "bad": "Dopo la modifica la campagna è andata peggio del resto dell'account: valuta "
               "con chi ha deciso se tornare indietro.",
        "none": f"La differenza con il resto dell'account è sotto il {v}%: nessun effetto "
                "visibile.",
        "na": f"Non si può dire: {why_not}.",
    }[verdict]
    res.update(verdict=verdict, label=label, sev=sev, why_not=why_not, meaning=meaning,
               result=f"{label}. {numbers}")
    return res
