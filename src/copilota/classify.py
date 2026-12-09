"""Classificazione delle campagne su più livelli: nome, obiettivo, tipo e strategia.

Il nome (`<paese>|<funnel>|<LINEA>|...`) dice cosa voleva chi ha creato la campagna; l'obiettivo
della piattaforma e la strategia dicono cosa cerca davvero l'algoritmo. La fase del funnel si
decide guardando tutti e due (regole in `soglie.yaml → funnel`):

- nome leggibile e coerente con l'obiettivo → vale il nome;
- nome assente o non leggibile → vale l'obiettivo (fonte «obiettivo»);
- nome e obiettivo in contrasto → vale l'obiettivo, e la campagna va segnalata: il nome
  sbagliato porta a giudizi sbagliati (es. una campagna di notorietà giudicata sul costo
  per lead).

Serve anche a raggruppare le campagne per fase, così chi decide confronta campagne che fanno
lo stesso lavoro e giudica ognuna sulla metrica giusta.
"""

from dataclasses import dataclass, field

from copilota.config import load_client
from copilota.data import DataSource, Row
from copilota.rules import line_of, name_parts

ORDER = ["UF", "MF", "LF"]


@dataclass
class Classified:
    campaign_id: str
    name: str
    platform: str
    objective: str  # tipo di campagna (Google) o obiettivo (Meta)
    bidding: str
    funnel: str  # UF | MF | LF | ?
    source: str  # nome | obiettivo | nessuna
    name_funnel: str  # fase scritta nel nome, o ?
    objective_funnel: str  # fase che viene da obiettivo e strategia, o ?
    line: str
    problems: list[str] = field(default_factory=list)


def objective_funnel(platform: str, objective: str, bidding: str, th: dict) -> str:
    cfg = th.get("funnel") or {}
    if bidding in (cfg.get("strategie_notorieta") or []):
        return "UF"
    return (cfg.get("da_obiettivo") or {}).get(platform, {}).get(objective, "?")


def _uses_convention(client: str | None) -> bool:
    """Il cliente usa il naming <paese>|<funnel>|<LINEA>? (config/clienti/<cliente>.yaml)"""
    return bool((load_client(client).get("naming") or {}).get("funnel"))


def classify(platform: str, campaign_id: str, name: str, objective: str, bidding: str,
             th: dict, client: str | None = None) -> Classified:
    cfg = th.get("funnel") or {}
    phases = cfg.get("fasi") or {}
    convention = _uses_convention(client)
    parts = name_parts(name)
    named = parts[1].upper() if convention and len(parts) > 1 else "?"
    named = named if named in phases else "?"
    by_obj = objective_funnel(platform, objective, bidding, th)
    problems: list[str] = []
    if convention:
        if len(parts) < 3:
            problems.append("il nome non segue la convenzione <paese>|<funnel>|<LINEA>")
        elif named == "?":
            problems.append(f"nel nome la fase «{parts[1]}» non è tra {', '.join(phases)}")
        lines = (load_client(client).get("perimetro") or {}).get("linee") or []
        line = line_of(name)
        if len(parts) >= 3 and lines and line.replace(" ", "_") not in lines:
            problems.append(f"la linea «{parts[2]}» non è tra le linee del cliente")
    funnel, source = named, "nome"
    if named != "?" and by_obj != "?":
        gap = abs(ORDER.index(named) - ORDER.index(by_obj))
        lf_wrong = (cfg.get("contrasto_lf_senza_obiettivo_conversione")
                    and named == "LF" and by_obj != "LF")
        if gap >= cfg.get("contrasto_se_distanza_fasi", 2) or lf_wrong:
            problems.append(f"il nome dice {phases[named]['nome'].lower()} ({named}) ma "
                            f"l'obiettivo «{objective}» cerca {phases[by_obj]['nome'].lower()}"
                            f" ({by_obj})")
            funnel, source = by_obj, "obiettivo"
    elif named == "?":
        funnel, source = (by_obj, "obiettivo") if by_obj != "?" else ("?", "nessuna")
    return Classified(campaign_id, name, platform, objective, bidding, funnel, source, named,
                      by_obj, line_of(name), problems)


def account_campaigns(source: DataSource, account: Row, th: dict) -> list[Classified]:
    """Tutte le campagne dell'account classificate, dalla fotografia (o dai dati giornalieri)."""
    acc, platform = account["account_id"], account["platform"]
    seen: dict[str, tuple[str, str, str]] = {}
    for table, cols in (("campaign_snapshot", ("campaign_name", "campaign_type", "bidding")),
                        ("ga_campaign_daily", ("campaign_name", "campaign_type",
                                               "bidding_strategy")),
                        ("meta_campaigns", ("campaign_name", "objective", None))):
        try:
            rows = source.read(table)
        except (FileNotFoundError, KeyError):
            continue
        for r in rows:
            cid = r.get("campaign_id")
            if r.get("account_id") != acc or not cid or cid in seen or not r.get(cols[0]):
                continue
            seen[cid] = (r[cols[0]], r.get(cols[1]) or "", r.get(cols[2]) or "" if cols[2]
                         else "")
    return [classify(platform, cid, n, o, b, th, account.get("client"))
            for cid, (n, o, b) in seen.items()]


def by_funnel(source: DataSource, account: Row, th: dict) -> dict:
    """Campagne della fotografia raggruppate per fase, con la metrica giusta per ognuna."""
    phases = (th.get("funnel") or {}).get("fasi") or {}
    cls = {c.campaign_id: c for c in account_campaigns(source, account, th)}
    try:
        snap = [s for s in source.read("campaign_snapshot")
                if s["account_id"] == account["account_id"]]
    except FileNotFoundError:
        snap = []
    total = sum(s["spend"] for s in snap) or 0
    groups = []
    for key in ORDER + ["?"]:
        rows = [s for s in snap if cls.get(s["campaign_id"]) and
                cls[s["campaign_id"]].funnel == key]
        if not rows:
            continue
        spend = sum(s["spend"] for s in rows)
        conv = sum(s["conversions"] for s in rows)
        ph = phases.get(key) or {"nome": "Fase non riconosciuta",
                                 "giudica_su": "va prima sistemato nome o obiettivo",
                                 "costo_per_conversione": False}
        groups.append({
            "key": key, "name": ph["nome"], "judge_on": ph["giudica_su"],
            "campaigns": sorted(({**s, "cls": cls[s["campaign_id"]]} for s in rows),
                                key=lambda s: -s["spend"]),
            "spend": spend, "share_pct": round(spend / total * 100) if total else 0,
            "conversions": conv,
            "cpa": spend / conv if conv and ph.get("costo_per_conversione") else None,
            "show_cpa": bool(ph.get("costo_per_conversione")),
        })
    return {"groups": groups, "period": (snap[0]["date_from"], snap[0]["date_to"])
            if snap else None,
            "problems": [c for c in cls.values() if c.problems]}
