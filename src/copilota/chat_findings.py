"""Diagnosi fatte in chat con Claude e gli MCP, salvate nel Copilota.

Prima la richiesta si copiava in Claude e la risposta restava in chat: non tornava nel tool,
non aveva soglie e non si poteva ripetere né verificare. Ora:

1. la richiesta chiede una risposta in un formato fisso (`prompt`);
2. la risposta si incolla nell'app; `parse` la controlla: verifica nota, campagna
   dell'account, periodo, una misura numerica e **ogni numero della sintesi tra i numeri
   dichiarati** (niente numeri inventati, regola della fase 05);
3. l'esito viene dalle soglie di config/diagnosi.yaml → esiti_chat, non da Claude;
4. la diagnosi vale `soglie.yaml → diagnosi_chat.valida_giorni`, poi torna da fare.
"""

import json
import re
from datetime import date, timedelta

import yaml

from copilota.data import Row

TABLE = "chat_findings"
FORMAT = """Rispondi con la tua analisi e chiudi con questo blocco compilato, \
usando solo numeri presi dai dati:
```yaml
diagnosi:
  verifica: {check}
  campagna_id: "{campaign_id}"
  periodo: {{dal: AAAA-MM-GG, al: AAAA-MM-GG}}
  misura: <un numero: {measure}>
  numeri: {{<nome>: <numero>, ...}}   # tutti i numeri che citi nella sintesi
  sintesi: "<2-3 frasi per l'advertiser: cosa hai trovato e cosa proponi>"
  fonte: "<strumento MCP e risorsa usati>"
```"""
NUM = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)*(?![\w])")


def _cfg(checklists: dict, check: str) -> dict | None:
    return (checklists.get("esiti_chat") or {}).get(check)


def prompt(ask: str, check: str, campaign_id: str, checklists: dict) -> str:
    """La richiesta per Claude con il formato della risposta da incollare poi nell'app."""
    cfg = _cfg(checklists, check)
    if not cfg:
        return ask
    return f"{ask}.\n\n" + FORMAT.format(check=check, campaign_id=campaign_id,
                                          measure=cfg["misura"])


def _number(token: str) -> float:
    """«1.234,5», «1,234.5», «12,5», «12.5», «1.234» (migliaia) → float."""
    t = token
    if "," in t and "." in t:
        t = (t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".")
             else t.replace(",", ""))
    elif "," in t:
        t = t.replace(",", "") if len(t.split(",")[-1]) == 3 else t.replace(",", ".")
    elif t.count(".") > 1 or (t.count(".") == 1 and len(t.split(".")[-1]) == 3):
        t = t.replace(".", "")
    return float(t)


def _decimals(token: str) -> int:
    m = re.search(r"[.,](\d{1,2})$", token)
    return len(m[1]) if m else 0


def invented_numbers(text: str, declared: list[float]) -> list[str]:
    """Numeri del testo che non stanno tra quelli dichiarati (arrotondati come sono scritti)."""
    out = []
    for tok in NUM.findall(text):
        v, dec = _number(tok), _decimals(tok)
        if not any(abs(round(d, dec) - v) < 1e-9 for d in declared):
            out.append(tok)
    return out


def parse(text: str, account_id: str, campaign_ids: set[str], checklists: dict
          ) -> tuple[Row | None, list[str]]:
    """Riga pronta per la tabella `chat_findings`, oppure gli errori da mostrare."""
    m = (re.search(r"```(?:yaml)?\s*(diagnosi:.*?)```", text, re.S)
         or re.search(r"^(diagnosi:.*)", text, re.S | re.M))
    if not m:
        return None, ["Non trovo il blocco «diagnosi:» nella risposta di Claude."]
    try:
        d = (yaml.safe_load(m[1]) or {}).get("diagnosi") or {}
    except yaml.YAMLError as err:
        return None, [f"Il blocco non è YAML valido: {err}"]
    errors = []
    check = str(d.get("verifica") or "")
    if not _cfg(checklists, check):
        errors.append(f"Verifica «{check}» sconosciuta: deve essere una di "
                      + ", ".join(sorted(checklists.get("esiti_chat") or {})) + ".")
    cid = str(d.get("campagna_id") or "")
    if cid not in campaign_ids:
        errors.append(f"La campagna {cid or '(vuota)'} non è di questo account.")
    per = d.get("periodo") or {}
    dal = al = None
    try:
        dal, al = date.fromisoformat(str(per.get("dal"))), date.fromisoformat(str(per.get("al")))
        if dal > al:
            errors.append("Periodo: «dal» viene dopo «al».")
    except ValueError:
        errors.append("Periodo mancante o non nel formato AAAA-MM-GG.")
    try:
        measure = float(d.get("misura"))
    except (TypeError, ValueError):
        measure = None
        errors.append("La misura deve essere un numero.")
    numbers = d.get("numeri") or {}
    if not isinstance(numbers, dict) or not all(
            isinstance(v, (int, float)) and not isinstance(v, bool) for v in numbers.values()):
        errors.append("«numeri» deve elencare nome: numero.")
        numbers = {}
    summary = str(d.get("sintesi") or "").strip()
    if not summary:
        errors.append("Manca la sintesi per l'advertiser.")
    declared = [float(v) for v in numbers.values()] + ([measure] if measure is not None else [])
    if dal and al:  # le date del periodo e la sua durata si possono citare
        declared += [dal.day, dal.month, dal.year, al.day, al.month, al.year, (al - dal).days + 1]
    bad = invented_numbers(summary, declared)
    if bad:
        errors.append("Nella sintesi ci sono numeri che non stanno tra i numeri dichiarati: "
                      + ", ".join(bad) + ". Chiedi a Claude da dove vengono.")
    if errors:
        return None, errors
    return {"account_id": account_id, "campaign_id": cid, "check_id": check, "date_from": dal,
            "date_to": al, "measure": measure,
            "numbers": json.dumps(numbers, ensure_ascii=False), "summary": summary,
            "source": str(d.get("fonte") or ""), "saved": None, "saved_by": ""}, []


def state(checklists: dict, check: str, measure: float) -> str:
    """Esito dalle soglie del file: ok, attenzione, problema."""
    cfg = _cfg(checklists, check) or {}
    if measure >= cfg.get("problema_da", float("inf")):
        return "problema"
    if measure >= cfg.get("attenzione_da", float("inf")):
        return "attenzione"
    return "ok"


def latest(rows: list[Row], campaign_id: str, check: str, today: date, valid_days: int
           ) -> Row | None:
    """L'ultima diagnosi ancora valida per quella campagna e verifica."""
    ok = [r for r in rows if r["campaign_id"] == campaign_id and r["check_id"] == check
          and r["saved"] and timedelta(0) <= today - r["saved"] <= timedelta(days=valid_days)]
    return max(ok, key=lambda r: r["saved"], default=None)
