"""File da importare in Google Ads Editor con le voci pronte del registro.

Il Copilota non scrive su Google: prepara il file, una persona lo importa in Editor
(Account › Importa › Da file), controlla le modifiche proposte e pubblica. Regole e formato in
`config/regole.yaml → editor` (fonte unica).

Tipi di modifica (colonna `change` del registro, JSON):
- budget_daily, target_cpa, status: come per l'esecutore, con «from» e «to»;
- negative_keyword: {"campaign_id", "campaign", "keywords": [{"text", "match"}]},
  match = broad | phrase | exact;
- new_rsa: {"campaign_id", "campaign", "ad_group", "headlines": [...],
  "descriptions": [...], "final_url", "path1", "path2"}: entra sempre in pausa.
"""

import json
from dataclasses import dataclass, field
from datetime import date

from copilota import apply, executor, register
from copilota.data import Row

# Intestazioni della guida di Editor (answer/57747), nell'ordine del file
COLUMNS = (["Campaign", "Campaign daily budget", "Target CPA", "Campaign status",
            "Ad group", "Keyword", "Type"]
           + [f"Headline {i}" for i in range(1, 16)]
           + [f"Description {i}" for i in range(1, 5)]
           + ["Path 1", "Path 2", "Final URL", "Status"])
EXECUTOR_TYPES = {"budget_daily": "Campaign daily budget", "target_cpa": "Target CPA",
                  "status": "Campaign status"}
MATCH = {"broad": "{}", "phrase": '"{}"', "exact": "[{}]"}


@dataclass
class EditorFile:
    rows: list[dict] = field(default_factory=list)
    included: list[tuple[str, str, int]] = field(default_factory=list)  # id, titolo, righe
    refused: list[tuple[str, str, str]] = field(default_factory=list)   # id, titolo, motivo

    def content(self, rules: dict) -> bytes:
        """Il file: UTF-16 con BOM, tabulazioni, solo le colonne usate."""
        used = [c for c in COLUMNS if any(r.get(c) not in (None, "") for r in self.rows)]
        sep = "\t" if rules.get("separatore", "tab") == "tab" else ","
        lines = [sep.join(used)] + [sep.join(str(r.get(c, "")) for c in used)
                                    for r in self.rows]
        return ("\r\n".join(lines) + "\r\n").encode(rules.get("codifica", "utf-16"))


def rules(regole: dict | None = None) -> dict:
    regole = regole or executor._regole()
    r = regole.get("editor") or {}
    if r.get("nuovi_in_pausa") is not True or r.get("solo_voci_pronte") is not True:
        raise executor.Refused("regole.yaml → editor: nuovi_in_pausa e solo_voci_pronte "
                               "possono essere solo true.")
    return r


def _clean(value, what: str) -> str:
    text = str(value or "").strip()
    if any(ch in text for ch in "\t\r\n"):
        raise executor.Refused(f"{what} contiene tabulazioni o a capo: Editor lo leggerebbe male.")
    return text


def _rsa_rows(ch: dict, r: dict) -> list[dict]:
    lim = r.get("rsa") or {}
    heads = [_clean(h, "Un titolo") for h in ch.get("headlines") or [] if str(h).strip()]
    descs = [_clean(d, "Una descrizione") for d in ch.get("descriptions") or [] if str(d).strip()]
    if not lim.get("titoli_min", 3) <= len(heads) <= lim.get("titoli_max", 15):
        raise executor.Refused(f"L'annuncio ha {len(heads)} titoli: ne servono da "
                               f"{lim.get('titoli_min', 3)} a {lim.get('titoli_max', 15)}.")
    if not lim.get("descrizioni_min", 2) <= len(descs) <= lim.get("descrizioni_max", 4):
        raise executor.Refused(f"L'annuncio ha {len(descs)} descrizioni: ne servono da "
                               f"{lim.get('descrizioni_min', 2)} a "
                               f"{lim.get('descrizioni_max', 4)}.")
    too_long = ([f"«{h}» ({len(h)})" for h in heads
                 if len(h) > lim.get("titolo_max_caratteri", 30)]
                + [f"«{d[:30]}…» ({len(d)})" for d in descs
                   if len(d) > lim.get("descrizione_max_caratteri", 90)])
    paths = [_clean(ch.get(k), "Il percorso") for k in ("path1", "path2")]
    too_long += [f"percorso «{p}» ({len(p)})" for p in paths
                 if len(p) > lim.get("percorso_max_caratteri", 15)]
    if too_long:
        raise executor.Refused("Testi oltre il limite di caratteri: " + ", ".join(too_long) + ".")
    url = _clean(ch.get("final_url"), "L'URL")
    if not url.startswith("https://"):
        raise executor.Refused("L'annuncio ha bisogno di un URL finale che inizi con https://.")
    if not _clean(ch.get("ad_group"), "Il gruppo"):
        raise executor.Refused("Manca il gruppo di annunci dove creare l'annuncio.")
    row = {"Campaign": _clean(ch["campaign"], "La campagna"), "Ad group": ch["ad_group"],
           "Path 1": paths[0], "Path 2": paths[1], "Final URL": url, "Status": "Paused"}
    row.update({f"Headline {i}": h for i, h in enumerate(heads, 1)})
    row.update({f"Description {i}": d for i, d in enumerate(descs, 1)})
    return [row]


def _negative_rows(ch: dict, r: dict) -> list[dict]:
    kws = ch.get("keywords") or []
    if not kws:
        raise executor.Refused("La voce non ha negative da aggiungere.")
    if len(kws) > r.get("negative_max_per_voce", 200):
        raise executor.Refused(f"{len(kws)} negative in una voce: oltre il massimo di "
                               f"{r.get('negative_max_per_voce', 200)}, va divisa.")
    rows = []
    for k in kws:
        text, match = _clean(k.get("text"), "Una negativa"), k.get("match", "phrase")
        if not text or match not in MATCH or any(c in text for c in '"[]'):
            raise executor.Refused(f"Negativa non valida: «{text}» ({match}).")
        rows.append({"Campaign": _clean(ch["campaign"], "La campagna"),
                     "Keyword": MATCH[match].format(text), "Type": "Campaign negative"})
    return rows


def supports(entry: Row) -> bool:
    """La voce ha almeno una modifica che il file per Editor sa preparare?"""
    try:
        kinds = rules().get("tipi") or {}
    except executor.Refused:
        return False
    return entry["platform"] == "google" and any(
        ch.get("type") in kinds for ch in apply.changes(entry))


def rows_for(entry: Row, log: list[Row], executions: list[Row], ctx: executor.Context,
             regole: dict | None = None) -> list[dict]:
    """Le righe del file per una voce, o Refused con il motivo."""
    regole = regole or executor._regole()
    r = rules(regole)
    if entry["platform"] not in (r.get("piattaforme") or []):
        raise executor.Refused("Google Ads Editor vale solo per Google Ads.")
    waits = register.blockers(entry, log)
    if waits:
        raise executor.Refused(f"Aspetta il passo «{waits[0]['title']}», che non è chiuso.")
    ready, why_not = apply.is_ready(entry)
    if not ready:
        raise executor.Refused(why_not or "Non è una modifica aperta del registro.")
    changes = apply.changes(entry)
    if not changes:
        raise executor.Refused("La voce non ha una modifica strutturata: si fa a mano.")
    rows: list[dict] = []
    for ch in changes:
        kind = ch.get("type")
        action = (r.get("tipi") or {}).get(kind)
        if not action:
            raise executor.Refused(f"«{kind}» non si prepara per Editor: si fa a mano.")
        if ((regole.get("azioni") or {}).get(action) or {}).get("livello") == "vietato":
            raise executor.Refused("Azione vietata da regole.yaml.")
        if not ch.get("campaign"):
            raise executor.Refused("Nella modifica manca il nome della campagna.")
        if kind in EXECUTOR_TYPES:
            # stessi controlli dell'esecutore: limiti, raffreddamento, Segnali, apprendimento
            # La voce è già pronta (approvata, o «puoi farlo» dopo la decisione da cui
            # dipende): l'esecutore vuole lo stato «approvata», qui basta che sia pronta.
            ready_entry = {**entry, "change": json.dumps([ch]), "status": "approvata",
                           "decided_by": entry.get("decided_by") or "voce pronta"}
            executor.check(ready_entry, log, executions, ctx, regole)
            rows.append({"Campaign": _clean(ch["campaign"], "La campagna"),
                         EXECUTOR_TYPES[kind]: apply._fmt(ch["to"])})
            continue
        if ch.get("campaign_id") in (ctx.learning_or_test or set()):
            raise executor.Refused("La campagna è in apprendimento o in un test: non si tocca.")
        rows += _rsa_rows(ch, r) if kind == "new_rsa" else _negative_rows(ch, r)
    return rows


def build(entries: list[Row], log: list[Row], executions: list[Row], ctx: executor.Context,
          regole: dict | None = None) -> EditorFile:
    """Il file di un account con tutte le voci che passano i controlli; le altre con il motivo."""
    out = EditorFile()
    for e in entries:
        if e["platform"] != "google" or e["kind"] != "modifica":
            continue
        if e["status"] not in apply.READY_STATUSES:
            continue
        try:
            rows = rows_for(e, log, executions, ctx, regole)
        except executor.Refused as why:
            out.refused.append((e["id"], e["title"], str(why)))
            continue
        out.rows += rows
        out.included.append((e["id"], e["title"], len(rows)))
    return out


def filename(account_id: str, today: date, entry_id: str = "") -> str:
    tail = f"_{entry_id}" if entry_id else ""
    return f"copilota_editor_{account_id}{tail}_{today:%Y%m%d}.csv"


STEPS = [
    "Apri l'account in Google Ads Editor e scarica le modifiche recenti.",
    "Account › Importa › Da file e scegli questo file. Controlla che le intestazioni siano "
    "riconosciute (se no, scegli quella giusta dal menu).",
    "Importa, poi «Rivedi modifiche importate»: tieni solo quelle che corrispondono alla voce "
    "del registro, scarta le altre.",
    "Pubblica. Gli annunci nuovi entrano in pausa: si attivano dopo aver controllato "
    "l'anteprima in Editor.",
    "Nel Copilota segna la voce come applicata.",
]
