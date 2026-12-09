"""Post-click: il problema è dopo il clic?

Due controlli, con i dati che le piattaforme già danno (clic, impressioni, conversioni):

1. Quadranti CTR × tasso di conversione, contro la mediana delle campagne dello stesso tipo
   nello stesso account. CTR alto e conversione bassa = le persone cliccano ma non convertono:
   il problema è la pagina o il modulo, non l'annuncio.
2. Calo improvviso del tasso di conversione negli ultimi giorni con CTR stabile: l'annuncio
   funziona come prima, qualcosa si è rotto dopo il clic.

In entrambi i casi l'advertiser non tocca le campagne e apre un ticket al team sito/CRO
(regola problema_post_click). Soglie in soglie.yaml → post_click.
"""

from collections import defaultdict
from datetime import date, timedelta
from statistics import median

from copilota.data import Row
from copilota.rules import is_brand, proposals
from copilota.signals import GOOGLE_CONV_BIDDING, META_CONV_OBJECTIVES
from copilota.tasks import Task, Waiting, _rule


def _safe(source, table: str) -> list:
    try:
        return source.read(table)
    except FileNotFoundError:
        return []


def _rows(source, account: Row) -> list[dict]:
    """(data, campagna, nome, tipo, impressioni, clic, conversioni) delle campagne a conversione."""
    acc = account["account_id"]
    if account["platform"] == "google":
        return [{"date": r["date"], "id": r["campaign_id"], "name": r["campaign_name"],
                 "type": r["campaign_type"], "imp": r["impressions"], "clk": r["clicks"],
                 "conv": r["conversions"]}
                for r in _safe(source, "ga_campaign_daily") if r["account_id"] == acc
                and r["bidding_strategy"] in GOOGLE_CONV_BIDDING]
    camps = {c["campaign_id"]: c for c in _safe(source, "meta_campaigns")}
    out = []
    for r in _safe(source, "meta_ad_daily"):
        c = camps.get(r["campaign_id"])
        if r["account_id"] != acc or (c and c["objective"] not in META_CONV_OBJECTIVES):
            continue
        out.append({"date": r["date"], "id": r["campaign_id"],
                    "name": c["campaign_name"] if c else r["campaign_id"],
                    "type": c["objective"] if c else "?", "imp": r["impressions"],
                    "clk": r["clicks"], "conv": r["leads"]})
    return out


def _sum(rows: list[dict]) -> dict:
    imp, clk, conv = (sum(r[k] for r in rows) for k in ("imp", "clk", "conv"))
    return {"imp": imp, "clk": clk, "conv": conv, "ctr": clk / imp * 100 if imp else None,
            "cr": conv / clk * 100 if clk else None}


def analyze(source, account: Row, th: dict, today: date | None = None,
            blocked_ids: set | None = None) -> dict:
    """Quadranti e cali improvvisi per campagna. Le campagne Brand, in test o in apprendimento
    restano fuori."""
    cfg = th.get("post_click") or {}
    rows = [r for r in _rows(source, account) if not is_brand(r["name"])
            and r["id"] not in (blocked_ids or set())]
    if not rows:
        return {"quadrants": [], "drops": []}
    today = today or max(r["date"] for r in rows)
    month = today - timedelta(days=29)
    clk_min = cfg.get("clic_min_per_giudicare", 100)
    by: dict[str, list] = defaultdict(list)
    for r in rows:
        by[r["id"]].append(r)

    # 1. quadranti, per tipo di campagna (il CTR di una Search non si confronta con una PMax)
    camps = []
    for cid, rs in by.items():
        m = _sum([r for r in rs if month <= r["date"] <= today])
        if m["clk"] >= clk_min and m["imp"]:
            camps.append({"id": cid, "name": rs[-1]["name"], "type": rs[-1]["type"], **m})
    quads = []
    for t in {c["type"] for c in camps}:
        same = [c for c in camps if c["type"] == t]
        if len(same) < cfg.get("campagne_min_per_mediana", 3):
            continue
        med_ctr = median(c["ctr"] for c in same)
        med_cr = median(c["cr"] for c in same)
        for c in same:
            d_ctr = (c["ctr"] - med_ctr) / med_ctr * 100 if med_ctr else 0
            d_cr = (c["cr"] - med_cr) / med_cr * 100 if med_cr else 0
            high_ctr = d_ctr >= cfg.get("ctr_alto_vs_mediana_pct", 20)
            low_cr = d_cr <= -cfg.get("conv_rate_basso_vs_mediana_pct", 30)
            quads.append({**c, "d_ctr": d_ctr, "d_cr": d_cr, "med_ctr": med_ctr,
                          "med_cr": med_cr, "post": high_ctr and low_cr,
                          "quadrant": ("dopo il clic" if high_ctr and low_cr else
                                       "annuncio poco attraente" if d_ctr <= -20 and d_cr >= 0
                                       else "funziona" if d_ctr >= 0 and d_cr >= 0
                                       else "nella media")})

    # 2. calo improvviso del tasso di conversione con CTR stabile. Gli ultimi giorni si
    # saltano: le conversioni arrivano in ritardo e farebbero sembrare un calo che non c'è.
    recent = cfg.get("giorni_recenti", 7)
    compare = cfg.get("giorni_confronto", 21)
    r_to = today - timedelta(days=cfg.get("giorni_ritardo_conversioni", 3))
    r_from = r_to - timedelta(days=recent - 1)
    c_from = r_from - timedelta(days=compare)
    conv_min = cfg.get("conversioni_min_confronto", 15)
    drops = []
    for cid, rs in by.items():
        new = _sum([r for r in rs if r_from <= r["date"] <= r_to])
        old = _sum([r for r in rs if c_from <= r["date"] < r_from])
        if (new["clk"] < clk_min * recent / 30 or old["clk"] < clk_min * compare / 30
                or old["conv"] < conv_min or not old["cr"] or not old["ctr"]
                or new["ctr"] is None):
            continue
        d_cr = ((new["cr"] or 0) - old["cr"]) / old["cr"] * 100
        d_ctr = (new["ctr"] - old["ctr"]) / old["ctr"] * 100
        if (d_cr <= -cfg.get("calo_conv_rate_improvviso_pct", 30)
                and abs(d_ctr) <= cfg.get("ctr_stabile_max_variazione_pct", 15)):
            drops.append({"id": cid, "name": rs[-1]["name"], "new": new, "old": old,
                          "d_cr": d_cr, "d_ctr": d_ctr, "from": r_from, "to": r_to})
    return {"quadrants": quads, "drops": drops}


def _pct(v: float) -> str:
    return f"{v:+.0f}%".replace("-", "−")


def tasks(source, account: Row, th: dict, today: date | None, waiting: list[Waiting],
          blocked_ids: set | None = None) -> list[Task]:
    """Un'attività per account e per tipo di segnale, con l'elenco delle campagne: un ticket
    solo al team sito, non uno per campagna."""
    res = analyze(source, account, th, today, blocked_ids)
    rule = proposals()["problema_post_click"]
    plat = "Google Ads" if account["platform"] == "google" else "Meta"
    show = (th.get("post_click") or {}).get("campagne_max_nel_ticket", 8)
    out: list[Task] = []

    def make(kind: str, items: list[dict], lines: list[str], title: str, intro: str,
             priority: int) -> None:
        if not items:
            return
        more = f"\n…e altre {len(items) - show}." if len(items) > show else ""
        body = "\n".join(f"- {x}" for x in lines[:show]) + more
        ticket = (f"Oggetto: [Copilota] Possibile problema sul sito - {plat} · "
                  f"{account['name']}\n\nCiao, {intro}\n\n{body}\n\nGli annunci portano clic come "
                  "prima: il problema sembra dopo il clic (pagina, modulo, velocità, "
                  "tracciamento della conversione). Potete controllare? Se riguarda solo prodotti "
                  "fuori stagione ditecelo: può essere stagionalità. Sulle campagne intanto "
                  "non tocchiamo niente. Grazie!")
        task = Task(
            title=title, module="Post-click", level="puoi_farlo", priority=priority,
            cosa=intro[0].upper() + intro[1:] + " " + "; ".join(lines[:3])
            + (f"; e altre {len(items) - 3}." if len(items) > 3 else "."),
            perche=rule["perche"], come=rule["procedura"],
            non_fare="Non abbassare budget o target e non cambiare gli annunci per compensare: "
                     "gli annunci funzionano, il problema è dopo il clic.",
            button="Copia il ticket", ticket=ticket)
        out.extend(_rule("problema_post_click", {"clic_sufficienti": True, "segnale": True,
                                                 "brand": False, "in_test": False},
                         task, waiting))

    post = sorted((q for q in res["quadrants"] if q["post"]), key=lambda q: -q["clk"])
    make("quadranti", post,
         [f"«{q['name']}»: CTR {q['ctr']:.1f}% ({_pct(q['d_ctr'])} sulle campagne simili), "
          f"conversione {q['cr']:.1f}% ({_pct(q['d_cr'])})" for q in post],
         f"{len(post)} {'campagna' if len(post) == 1 else 'campagne'}: le persone cliccano ma "
         "non convertono",
         "negli ultimi 30 giorni queste campagne hanno un CTR sopra le campagne simili ma "
         "convertono molto meno:", 2)
    drops = sorted(res["drops"], key=lambda d: d["d_cr"])
    make("cali", drops,
         [f"«{d['name']}»: conversione {d['old']['cr']:.1f}% → {d['new']['cr'] or 0:.1f}% "
          f"({_pct(d['d_cr'])}), CTR {_pct(d['d_ctr'])}" for d in drops],
         f"{len(drops)} {'campagna' if len(drops) == 1 else 'campagne'}: la conversione è "
         "crollata ma i clic no",
         (f"dal {drops[0]['from']:%d/%m} al {drops[0]['to']:%d/%m}, contro le 3 settimane prima, "
          "queste campagne convertono molto meno con lo stesso CTR:") if drops else "", 1)
    return out
