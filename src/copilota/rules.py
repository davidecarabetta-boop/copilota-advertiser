"""Le proposte di config/regole.yaml: quando il Copilota può suggerire un'azione.

Ogni proposta ha condizioni `proponi_se` (devono essere tutte vere) e `non_proporre_se`
(nessuna deve essere vera). Il codice valuta le condizioni per id; quelle che non si possono
controllare con i dati disponibili restano "da verificare" e si mostrano come tali.
"""

import re
from dataclasses import dataclass
from datetime import date
from functools import lru_cache

import yaml

from copilota.config import CONFIG_DIR

REGIONS = ["lombardia", "veneto", "piemonte", "emilia", "toscana", "lazio", "campania",
           "puglia", "sicilia", "sardegna", "liguria", "friuli", "trentino", "marche",
           "umbria", "abruzzo", "calabria", "basilicata", "molise", "valle"]


@lru_cache(maxsize=1)
def _rules() -> dict:
    return yaml.safe_load((CONFIG_DIR / "regole.yaml").read_text(encoding="utf-8"))


def proposals() -> dict:
    return _rules()["proposte"]


PLATFORM_LABEL = {"google": "Google Ads", "meta": "Meta"}


def waiting_rules(platform: str | None = None) -> dict:
    """Proposte scritte che non scattano ancora: aspettano un dato che l'estrazione non porta.

    Si riconoscono da `stato: in attesa dei dati` e hanno `dati_necessari` e `chiedi_in_chat`.
    Con `platform` restano solo quelle di quella piattaforma.
    """
    out = {}
    for k, p in proposals().items():
        if not str(p.get("stato", "")).startswith("in attesa dei dati"):
            continue
        plats = p.get("piattaforma") or ["google", "meta"]
        plats = [plats] if isinstance(plats, str) else plats
        if platform is None or platform in plats:
            out[k] = p
    return out


def brief_rules() -> dict:
    """Come si giudicano le richieste dei brief (regole.yaml → brief)."""
    return _rules()["brief"]


def action(key: str) -> dict:
    """Un'azione di regole.yaml → azioni (livello, limiti)."""
    return _rules()["azioni"][key]


def platform_rules(today: date | None = None) -> list[dict]:
    """Vincoli tecnici ufficiali delle piattaforme (regole.yaml → piattaforme), con lo stato
    della verifica: «da ricontrollare» se l'ultima è più vecchia di `verifica_ogni_mesi`."""
    cfg = _rules().get("piattaforme") or {}
    months = cfg.get("verifica_ogni_mesi", 3)
    today = today or date.today()
    out = []
    for platform in ("google", "meta"):
        for key, r in (cfg.get(platform) or {}).items():
            checked = r.get("verificata")
            age = ((today.year - checked.year) * 12 + today.month - checked.month
                   - (today.day < checked.day)) if checked else None
            out.append({**r, "key": f"{platform}.{key}", "platform": platform,
                        "platform_label": PLATFORM_LABEL[platform],
                        "stale": age is None or age >= months})
    return out


def platform_rule(ref: str | None) -> dict | None:
    """La regola della piattaforma citata da una condizione (es. meta.modifiche_significative)."""
    if not ref:
        return None
    return next((r for r in platform_rules() if r["key"] == ref), None)


@dataclass
class Condition:
    text: str
    state: bool | None  # True soddisfatta, False no, None non verificabile coi dati
    exclusion: bool = False  # True se viene da non_proporre_se
    source: dict | None = None  # regola ufficiale della piattaforma da cui viene, se c'è


def evaluate(key: str, values: dict[str, bool | None]) -> tuple[bool, list[Condition]]:
    """Valuta la proposta `key` con i valori calcolati dal codice.

    Si propone se tutte le `proponi_se` sono True e nessuna `non_proporre_se` è True.
    Un'esclusione non verificabile (None) non blocca ma resta in vista come "da verificare".
    """
    p = proposals()[key]
    conds = [Condition(c["testo"], values.get(c["id"]), False,
                       platform_rule(c.get("piattaforma"))) for c in p["proponi_se"]]
    conds += [Condition(c["testo"], values.get(c["id"]), True,
                        platform_rule(c.get("piattaforma"))) for c in p["non_proporre_se"]]
    ok = (all(c.state is True for c in conds if not c.exclusion)
          and not any(c.state is True for c in conds if c.exclusion))
    return ok, conds


def name_parts(name: str) -> list[str]:
    return [p.strip() for p in name.split("|")]


# Parti del nome che non dicono cosa si vende: versione, tipo (DSA), lingua
_NOISE = {"NEW", "DSA", "IT", "ITA", "NUOVA", "NUOVO"}


def line_of(name: str) -> str:
    """Linea di business dal naming <paese>|<funnel>|<LINEA>|...: AUTO_B2C, RENT_NLT…

    Senza quel naming (es. e-commerce con una campagna per categoria) la linea è il prodotto:
    «Motoseghe_NEW» e «Motoseghe_NEW_DSA» → MOTOSEGHE, così Search e DSA dello stesso
    prodotto risultano della stessa linea.
    """
    parts = name_parts(name)
    if len(parts) > 2:
        return parts[2].replace(" I ", "_").upper()
    words = [w for w in re.split(r"[\s_\-]+", name.upper()) if w and w not in _NOISE]
    return "_".join(words) or "?"


def funnel_of(name: str) -> str:
    """Fase del funnel dal naming: UF (awareness), MF (considerazione), LF (retargeting)."""
    parts = name_parts(name)
    return parts[1].upper() if len(parts) > 1 else "?"


def zone_of(name: str) -> str:
    found = [r for r in REGIONS if re.search(rf"\b{r}", name.lower())]
    return "+".join(found) if found else "tutte"


def is_brand(name: str) -> bool:
    return "brand" in name.lower()


def merge_groups(camps: list[dict]) -> list[list[dict]]:
    """Gruppi di campagne davvero accorpabili: stessa linea, tipo, strategia e zona.

    Le campagne Brand restano fuori: si tengono separate per scelta. Se dal nome non si
    riconosce la linea (naming diverso da <paese>|<funnel>|<LINEA>|...), non si sa se fanno lo
    stesso prodotto: la campagna resta da sola invece di finire in un gruppo con tutte le altre.
    """
    groups: dict[tuple, list[dict]] = {}
    for n, x in enumerate(camps):
        if is_brand(x["name"]):
            continue
        line = line_of(x["name"])
        if line == "?":
            groups[("?", n)] = [x]
            continue
        key = (line, x.get("type"), x.get("bidding"), zone_of(x["name"]))
        groups.setdefault(key, []).append(x)
    return list(groups.values())
