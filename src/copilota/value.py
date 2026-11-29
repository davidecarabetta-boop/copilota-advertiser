"""E-commerce, livello business: le campagne contro il pareggio, sulle vendite viste da GA4.

È il corrispettivo di `campaigns.py` per chi vende online. Per la lead gen il business è il
CRM contro i KPI dello specialist; per l'e-commerce è il margine contro la spesa:
- margine di contribuzione = margine lordo - spedizioni - fee di pagamento - resi, tutto in
  percentuale del fatturato (blocco `economia` del file cliente);
- ROAS di pareggio sul fatturato = 100 / margine di contribuzione: sotto, ogni euro speso
  rende meno di quanto costa.

Il fatturato è quello di GA4 (ultimo clic non diretto) per campagna, nello stesso periodo della
fotografia: è prudente, perché GA4 dà alle campagne meno ordini di quanti se ne attribuisce la
piattaforma. Accanto si mostra quanto si attribuisce Google, per vedere lo scarto.
"""

from copilota.config import load_client
from copilota.data import DataSource, Row

PARTS = ("margine_lordo_pct", "costo_spedizione_medio_pct", "fee_pagamento_pct", "resi_pct")


def economics(client: str) -> dict | None:
    """Margine di contribuzione e pareggio dal file cliente; None se manca il margine lordo."""
    eco = load_client(client).get("economia") or {}
    gross = eco.get("margine_lordo_pct")
    if not gross:
        return None
    costs = {k: eco.get(k) for k in PARTS[1:]}
    contribution = gross - sum(v or 0 for v in costs.values())
    if contribution <= 0:
        return None
    return {"gross_pct": gross, "contribution_pct": round(contribution, 1),
            "breakeven_roas": round(100 / contribution, 2),
            "missing": [k for k, v in costs.items() if v is None],
            "confirmed": bool(eco.get("confermato"))}


def _safe(source: DataSource, table: str) -> list[Row]:
    try:
        return source.read(table)
    except FileNotFoundError:
        return []


def campaign_value(source: DataSource, account: Row, th: dict) -> dict | None:
    """Campagne dell'account con fatturato GA4, margine stimato e stato rispetto al pareggio."""
    if account["objective"] != "vendita_con_valore":
        return None
    sales = [r for r in _safe(source, "ga4_campaign_sales")
             if r["account_id"] == account["account_id"]]
    snap = {s["campaign_id"]: s for s in _safe(source, "campaign_snapshot")
            if s["account_id"] == account["account_id"]}
    if not sales:
        return None
    eco = economics(account["client"])
    v = th["valore"]
    band = 1 + v["giallo_entro_pareggio_piu_pct"] / 100
    rows = []
    for r in sales:
        s = snap.get(r["campaign_id"])
        spend = s["spend"] if s else 0
        if not spend:
            continue
        roas = r["revenue"] / spend
        row = {"campaign_id": r["campaign_id"], "name": r["campaign_name"], "spend": spend,
               "orders": r["transactions"], "revenue": r["revenue"], "roas": roas,
               "basis": (s.get("value_basis") or "") if s else "",
               "platform_value": s["conversions_value"] if s else None,
               "campaign_type": s["campaign_type"] if s else "", "state": "na"}
        # quanto fatturato si attribuisce la piattaforma rispetto a GA4: con l'offerta sul
        # margine il valore è margine, si riporta a fatturato con il margine lordo
        if s and eco and r["revenue"]:
            pv = s["conversions_value"]
            if row["basis"] == "profitto":
                pv = pv * 100 / eco["gross_pct"]
            row["platform_vs_ga4"] = pv / r["revenue"]
        if eco:
            row["margin"] = r["revenue"] * eco["contribution_pct"] / 100
            row["contribution"] = row["margin"] - spend
            if r["transactions"] < v["ordini_min"]:
                row["state"] = "pochi_ordini"
            elif roas < eco["breakeven_roas"]:
                row["state"] = "sotto"
            elif roas < eco["breakeven_roas"] * band:
                row["state"] = "vicino"
            else:
                row["state"] = "sopra"
        rows.append(row)
    rows.sort(key=lambda x: -x["spend"])
    total = sum(r["spend"] for r in rows)
    for r in rows:
        r["share_pct"] = round(r["spend"] / total * 100) if total else 0
    first = sales[0]
    return {"rows": rows, "economics": eco, "from": first["date_from"], "to": first["date_to"],
            "spend": total, "revenue": sum(r["revenue"] for r in rows),
            "contribution": (sum(r["contribution"] for r in rows) if eco else None)}


def below_breakeven(cv: dict | None, th: dict, blocked_ids: set[str] = frozenset()) -> list[dict]:
    """Campagne sotto pareggio che pesano abbastanza da segnalarle allo specialist."""
    if not cv or not cv["economics"]:
        return []
    share_min = th["campagne"]["quota_spesa_min_pct"]
    return [{**r, "in_test": r["campaign_id"] in blocked_ids} for r in cv["rows"]
            if r["state"] == "sotto" and r["share_pct"] >= share_min]


def _eur(v: float | None) -> str:
    return "—" if v is None else f"{v:,.0f} €".replace(",", ".")


def tasks(account: Row, cv: dict | None, th: dict, waiting: list,
          blocked_ids: set[str] | None = None) -> list:
    """Attività «campagna_sotto_pareggio» (regole.yaml), una per campagna."""
    from copilota.rules import proposals
    from copilota.tasks import Task, _level, _rule

    if not cv or not cv["economics"]:
        return []
    rule = proposals()["campagna_sotto_pareggio"]
    eco = cv["economics"]
    note = ("" if eco["confirmed"] else " Il margine nel file cliente è una stima da "
            "confermare.")
    out = []
    for r in below_breakeven(cv, th, blocked_ids or set()):
        attrib = (f" Google Ads se ne attribuisce circa {r['platform_vs_ga4']:.1f} volte tanto."
                  if r.get("platform_vs_ga4") else "")
        task = Task(
            title=f"«{r['name']}» è sotto il pareggio: segnalalo allo specialist",
            module="Valore", level=_level(rule["azione"]), priority=2,
            cosa=(f"Dal {cv['from']:%d/%m} al {cv['to']:%d/%m} ha speso {_eur(r['spend'])} "
                  f"({r['share_pct']}% dell'account). GA4 le dà {r['orders']:.0f} ordini per "
                  f"{_eur(r['revenue'])}: ROAS sul fatturato {r['roas']:.2f} contro un pareggio "
                  f"di {eco['breakeven_roas']:.2f} (margine di contribuzione "
                  f"{eco['contribution_pct']:.1f}%). Il margine stimato è {_eur(r['margin'])}, "
                  f"{_eur(-r['contribution'])} meno della spesa.{attrib}{note}"),
            perche=rule["perche"], come=rule["procedura"],
            non_fare="Non abbassare budget o target da solo: decide lo specialist.",
            button="Segnala allo specialist")
        out += _rule("campagna_sotto_pareggio", {
            "margine_presente": True, "abbastanza_ordini": True, "sotto_pareggio": True,
            "pesa": True, "in_test": r["in_test"] if blocked_ids is not None else None},
            task, waiting)
    return out
