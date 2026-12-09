"""Esecutore stretto su Google Ads via API, con la persona sempre nel mezzo.

Perché esiste: il connettore ufficiale Google Ads (v0.0.6) non cambia budget, target né stato
delle campagne. Le voci approvate del registro si applicano allora con le API di Google, ma
con un solo ingresso e due passi separati:

1. **prepara** (`prepare`): controlla la voce contro `regole.yaml`, rilegge il valore attuale
   su Google, fa la prova a vuoto (`validate_only`) e salva un'anteprima che scade. Non
   cambia niente sull'account. Lo può chiedere anche Claude.
2. **conferma** (`confirm`): solo una persona, dal pulsante dell'app, con il ruolo giusto,
   diversa da chi ha approvato per le modifiche grosse (quattro occhi), riscrivendo il valore
   nuovo. Ricontrolla tutto, rilegge il valore e solo allora applica. Claude, MCP e script
   non possono confermare: `confirm` rifiuta qualsiasi chiamata che non venga dall'app.

Niente valori liberi: si applica solo la modifica scritta nella voce approvata (colonna
`change`). Una conferma = una modifica di una campagna. Oltre i limiti di `regole.yaml`
l'esecutore rifiuta e la modifica la fa a mano il senior. Finché
`esecuzione.scrittura_attiva` è false (fase 08 non partita) la conferma si ferma prima di
scrivere: si vede tutto il percorso, ma niente arriva a Google.
"""

import json
import secrets
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol

import yaml

from copilota import apply, register
from copilota.config import CONFIG_DIR
from copilota.data import CsvSource, Row, write_table

TABLE = "executions"
VIA_APP = "app"  # l'unico canale da cui si conferma


class Refused(Exception):
    """L'esecutore non procede: il messaggio, in italiano, va mostrato così com'è."""


class Gateway(Protocol):
    """Accesso a Google Ads. `current` legge, `mutate` scrive (o prova a vuoto)."""

    def current(self, customer_id: str, change: dict) -> dict: ...

    def mutate(self, customer_id: str, change: dict, validate_only: bool) -> str: ...


@lru_cache(maxsize=1)
def _regole() -> dict:
    return yaml.safe_load((CONFIG_DIR / "regole.yaml").read_text(encoding="utf-8"))


def rules(regole: dict | None = None) -> dict:
    """La sezione `esecuzione`, controllata: se qualcuno prova a togliere la persona dal
    giro, l'esecutore si rifiuta di funzionare (non si «allenta» con la configurazione)."""
    r = (regole or _regole()).get("esecuzione") or {}
    if r.get("conferma_umana") != "sempre" or r.get("conferma_da") != VIA_APP:
        raise Refused("Configurazione non valida: la conferma umana dall'app è obbligatoria "
                      "(regole.yaml → esecuzione). L'esecutore è fermo.")
    if r.get("conferma_richiede_riautenticazione") is not True:
        raise Refused("Configurazione non valida: per scrivere serve la riautenticazione di "
                      "chi conferma. L'esecutore è fermo.")
    if r.get("solo_voci_approvate") is not True or r.get("una_modifica_per_conferma") is not True:
        raise Refused("Configurazione non valida: si applicano solo voci approvate, una "
                      "modifica alla volta. L'esecutore è fermo.")
    return r


@dataclass
class Context:
    """Quello che serve per i controlli, letto dal Copilota (non dalla voce)."""

    today: date
    signals_blocking: bool = False  # Segnali con rosso bloccante sull'account
    learning_or_test: set[str] | None = None  # campagne in apprendimento o in test


def _num(v: Any) -> float | None:
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _read(folder: Path) -> list[Row]:
    try:
        return CsvSource(folder).read(TABLE)
    except FileNotFoundError:
        return []


def _save(folder: Path, rows: list[Row]) -> None:
    write_table(folder, TABLE, rows)


def check(entry: Row, log: list[Row], executions: list[Row], ctx: Context,
          regole: dict | None = None) -> tuple[dict, str]:
    """Controlli comuni a prepara e conferma. Restituisce (modifica, azione) o solleva
    Refused con il primo motivo."""
    regole = regole or _regole()
    r = rules(regole)
    if entry["platform"] not in (r.get("piattaforme") or []):
        raise Refused("Questa piattaforma non si applica da qui: per Meta si usa l'MCP "
                      "ufficiale con gli hook.")
    if entry["kind"] != "modifica" or entry["status"] != "approvata":
        raise Refused("Si applicano solo modifiche approvate nel registro. Questa è "
                      f"«{register.STATO_LABEL.get(entry['status'], entry['status'])}».")
    if not entry.get("decided_by"):
        raise Refused("Nel registro manca chi ha approvato la voce: va riapprovata entrando "
                      "con il proprio nome.")
    changes = apply.changes(entry)
    if len(changes) != 1:
        raise Refused("Una conferma applica una sola modifica: questa voce ne ha "
                      f"{len(changes)}. Va divisa in voci separate.")
    ch = changes[0]
    action = (r.get("tipi") or {}).get(ch.get("type"))
    if not action:
        raise Refused(f"L'esecutore non sa applicare «{ch.get('type')}»: si fa a mano "
                      "(Editor o piattaforma).")
    rule = (regole.get("azioni") or {}).get(action) or {}
    if rule.get("livello") == "vietato":
        raise Refused("Azione vietata da regole.yaml.")
    if ch["type"] in CREATES:
        if not ch.get("campaign_id"):
            raise Refused("La modifica nel registro è incompleta: manca la campagna.")
        _validate_create(ch, regole)
    elif not ch.get("campaign_id") or ch.get("from") is None or ch.get("to") is None:
        raise Refused("La modifica nel registro è incompleta (campagna, da, a).")
    if ch["type"] in ("budget_daily", "target_cpa"):
        before, after = _num(ch["from"]), _num(ch["to"])
        if not before or after is None or after <= 0:
            raise Refused("Valori della modifica non validi.")
        pct = abs(after / before - 1) * 100
        limit = rule.get("variazione_max_pct")
        if limit is not None and pct > limit + 1e-9:
            raise Refused(f"Variazione del {pct:.0f}%, oltre il limite del {limit}%: "
                          "l'esecutore non la applica, la fa a mano il senior.")
    elif ch["type"] == "status" and ch["to"] not in ("Enabled", "Paused"):
        raise Refused("Lo stato può diventare solo «Enabled» o «Paused» (mai eliminare).")
    cool = rule.get("raffreddamento_giorni")
    if cool:
        since = ctx.today - timedelta(days=cool)
        for e in log:
            if e["id"] == entry["id"] or e["status"] not in ("applicata", "verificata"):
                continue
            if e["applied"] and e["applied"] > since and any(
                    c.get("type") == ch["type"] and c.get("campaign_id") == ch["campaign_id"]
                    for c in apply.changes(e)):
                raise Refused(f"La stessa modifica su questa campagna è stata applicata il "
                              f"{e['applied']:%d/%m}: bisogna aspettare {cool} giorni.")
    max_day = (regole.get("guardrail") or {}).get("max_modifiche_per_account_al_giorno")
    done_today = [x for x in executions if x["account_id"] == entry["account_id"]
                  and x["status"] == "applicata" and x["confirmed_at"]
                  and x["confirmed_at"].date() == ctx.today]
    if max_day and len(done_today) >= max_day:
        raise Refused(f"Oggi su questo account sono già state applicate {len(done_today)} "
                      "modifiche: è il massimo.")
    allowed_red = ((regole.get("guardrail") or {}).get("segnali_rossi") or {}).get("ammesse") or []
    if ctx.signals_blocking and action not in allowed_red:
        raise Refused("I Segnali dell'account sono rossi: prima si risolve il ticket.")
    if ctx.learning_or_test and ch["campaign_id"] in ctx.learning_or_test:
        raise Refused("La campagna è in apprendimento o in un test: non si tocca.")
    return ch, action


# Modifiche che aggiungono qualcosa senza cambiare un valore: niente «da → a», l'anteprima
# fissa lo stato attuale (prima) e l'impronta di quello che si aggiunge (dopo).
CREATES = ("negative_keyword", "new_rsa")
MAX_RSA_PER_GROUP = 3   # limite di Google: annunci adattabili attivi o in pausa per gruppo


def _validate_create(ch: dict, regole: dict) -> None:
    """Gli stessi controlli del file per Editor (limiti in regole.yaml → editor)."""
    from copilota import editor_csv

    r = regole.get("editor") or {}
    row = {**ch, "campaign": ch.get("campaign") or ch["campaign_id"]}
    if ch["type"] == "new_rsa":
        editor_csv._rsa_rows(row, r)
    else:
        editor_csv._negative_rows(row, r)


def fingerprint(ch: dict) -> str:
    """Impronta della modifica: se la voce cambia dopo l'anteprima, cambia anche questa."""
    import hashlib

    body = {k: v for k, v in ch.items() if k not in ("from", "to")}
    digest = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode())
    return f"{_summary(ch)} #{digest.hexdigest()[:10]}"


def _summary(ch: dict) -> str:
    if ch["type"] == "negative_keyword":
        return f"{len(ch.get('keywords') or [])} negative"
    if ch["type"] == "new_rsa":
        return (f"nuovo annuncio in pausa: {len(ch.get('headlines') or [])} titoli, "
                f"{len(ch.get('descriptions') or [])} descrizioni")
    return str(ch.get("to"))


def _check_create_state(ch: dict, cur: dict) -> None:
    """Controlli sullo stato letto da Google prima di aggiungere."""
    if ch["type"] == "negative_keyword":
        new = {k["text"].strip().lower() for k in ch["keywords"]}
        blocked = sorted(new & {k.lower() for k in cur.get("active_keywords") or []})
        if blocked:
            raise Refused("Queste negative bloccherebbero keyword attive della campagna: "
                          + ", ".join(blocked[:5]) + ". Si decide col senior.")
        if new <= {k.lower() for k in cur.get("negatives") or []}:
            raise Refused("Queste negative ci sono già tutte nella campagna.")
    else:
        if not cur.get("ad_group_found"):
            raise Refused("Il gruppo di annunci non c'è in questa campagna, o è rimosso.")
        if (cur.get("rsa_count") or 0) >= MAX_RSA_PER_GROUP:
            raise Refused(f"Il gruppo ha già {cur['rsa_count']} annunci adattabili, il massimo "
                          "di Google: prima se ne mette in pausa o si toglie uno, a mano.")


def _same(a: Any, b: Any) -> bool:
    na, nb = _num(a), _num(b)
    if na is not None and nb is not None:
        return abs(na - nb) < 0.005
    return str(a).strip().lower() == str(b).strip().lower()


def _read_current(gateway: Gateway, entry: Row, ch: dict) -> Any:
    cur = gateway.current(entry["account_id"], ch)
    if ch["type"] in CREATES:
        _check_create_state(ch, cur)
    if cur.get("shared"):
        raise Refused("Il budget è condiviso con altre campagne: cambiarlo le tocca tutte. "
                      "Si fa a mano col senior.")
    if cur.get("portfolio"):
        raise Refused("La campagna usa una strategia di portafoglio: il target si cambia lì, "
                      "a mano.")
    return cur.get("value")


def prepare(folder: Path, entry_id: str, gateway: Gateway, prepared_by: str, now: datetime,
            ctx: Context) -> Row:
    """Anteprima con prova a vuoto su Google. Non cambia niente sull'account."""
    r = rules()
    entry = next((e for e in register.read(folder) if e["id"] == entry_id), None)
    if entry is None:
        raise Refused("Voce non trovata nel registro.")
    executions = _read(folder)
    ch, action = check(entry, register.read(folder), executions, ctx)
    current = _read_current(gateway, entry, ch)
    if ch["type"] not in CREATES and not _same(current, ch["from"]):
        raise Refused(f"Su Google il valore attuale è {current}, non {ch['from']} come nella "
                      "voce: qualcosa è cambiato. Va rifatta la proposta.")
    before, after = ((str(current), fingerprint(ch)) if ch["type"] in CREATES
                     else (str(ch["from"]), str(ch["to"])))
    gateway.mutate(entry["account_id"], ch, validate_only=True)  # Google la valida e basta
    row = {"id": secrets.token_urlsafe(12), "entry_id": entry_id,
           "account_id": entry["account_id"], "campaign_id": ch["campaign_id"],
           "change_type": ch["type"], "action": action, "before": before,
           "after": after, "prepared_by": prepared_by, "created_at": now,
           "expires_at": now + timedelta(minutes=r.get("anteprima_valida_minuti", 15)),
           "confirmed_by": "", "confirmed_at": None, "status": "anteprima", "message": ""}
    # una sola anteprima aperta per voce: le vecchie scadono
    for x in executions:
        if x["entry_id"] == entry_id and x["status"] == "anteprima":
            x["status"], x["message"] = "sostituita", "nuova anteprima"
    _save(folder, executions + [row])
    return row


def confirm(folder: Path, preview_id: str, user, typed: str, gateway: Gateway, now: datetime,
            ctx: Context, via: str, reauthenticated: bool = False) -> Row:
    """Conferma di una persona dall'app. Ricontrolla tutto e solo allora applica.

    `reauthenticated`: la persona ha appena rifatto l'accesso Google (SSO). Senza, la scrittura
    vera non parte mai, anche con `scrittura_attiva: true`."""
    r = rules()
    if via != VIA_APP:
        raise Refused("La conferma si dà solo dal pulsante dell'app, da una persona.")
    if user is None:
        raise Refused("Per confermare bisogna entrare con il proprio nome.")
    executions = _read(folder)
    p = next((x for x in executions if x["id"] == preview_id), None)
    if p is None or p["status"] != "anteprima":
        raise Refused("Anteprima non trovata o già usata: rifalla.")

    def close(status: str, message: str) -> None:
        p["status"], p["message"] = status, message
        _save(folder, executions)

    if now > p["expires_at"]:
        close("scaduta", "anteprima scaduta")
        raise Refused("L'anteprima è scaduta: rifalla, così si rilegge il valore attuale.")
    log = register.read(folder)
    entry = next((e for e in log if e["id"] == p["entry_id"]), None)
    if entry is None:
        raise Refused("Voce non trovata nel registro.")
    if not user.can_decide(entry["decides"]):
        raise Refused(f"Questa modifica la conferma chi arriva al livello di "
                      f"{entry['decides']}: tu sei {user.role_label.lower()}.")
    try:
        ch, action = check(entry, log, executions, ctx)
    except Refused as why:
        close("rifiutata", str(why))
        raise
    if action in (r.get("quattro_occhi") or []) and user.name == entry["decided_by"]:
        raise Refused("Quattro occhi: chi ha approvato la voce non può anche confermarla. "
                      "Deve confermare un'altra persona.")
    if action in (r.get("conferma_scritta") or []) and not _same(typed, p["after"]):
        raise Refused(f"Per confermare riscrivi il valore nuovo ({p['after']}).")
    changed = (fingerprint(ch) != p["after"] if ch["type"] in CREATES
               else not _same(ch["from"], p["before"]) or not _same(ch["to"], p["after"]))
    if changed:
        close("rifiutata", "la voce è cambiata dopo l'anteprima")
        raise Refused("La voce è cambiata dopo l'anteprima: rifalla.")
    current = _read_current(gateway, entry, ch)
    if str(current) != p["before"] if ch["type"] in CREATES else not _same(current, p["before"]):
        close("rifiutata", f"valore cambiato su Google: {current}")
        raise Refused(f"Su Google il valore ora è {current}: qualcuno l'ha cambiato dopo "
                      "l'anteprima. Non applico niente.")
    if r.get("scrittura_attiva") is not True:
        close("bloccata", "scrittura spenta (fase 08 non attiva)")
        raise Refused("Controlli tutti superati, ma la scrittura è spenta finché non parte la "
                      "fase 08: niente è stato cambiato su Google. Per ora applica da Editor.")
    if not reauthenticated:
        close("bloccata", "manca la riautenticazione")
        raise Refused("Per applicare davvero devi rifare l'accesso Google in questo momento. "
                      "In locale non c'è: niente è stato cambiato su Google.")
    result = gateway.mutate(entry["account_id"], ch, validate_only=False)
    p.update(status="applicata", confirmed_by=user.name, confirmed_at=now,
             message=str(result)[:300])
    _save(folder, executions)
    register.apply_action(folder, entry["id"], "applicata", now.date(),
                          f"applicata via API: {p['before']} → {p['after']} (anteprima "
                          f"{p['id']}, preparata da {p['prepared_by']})", by=user.name)
    return p


def describe(p: Row) -> str:
    labels = {"budget_daily": "Budget giornaliero", "target_cpa": "CPA target",
              "status": "Stato", "negative_keyword": "Negative di campagna",
              "new_rsa": "Annuncio adattabile"}
    return f"{labels.get(p['change_type'], p['change_type'])}: {p['before']} → {p['after']}"


class GoogleAdsApiGateway:  # pragma: no cover - richiede credenziali e rete
    """Gateway vero sulle API di Google Ads. Usa credenziali di SCRITTURA separate da quelle di
    lettura (variabili GOOGLE_ADS_WRITE_* dal .env o da Secret Manager), con login-customer-id
    dell'MCC. Importi in micros. Ogni scrittura passa prima da `validate_only`."""

    def __init__(self, config: dict):
        from google.ads.googleads.client import GoogleAdsClient

        from copilota.gads_api import API_VERSION

        self.client = GoogleAdsClient.load_from_dict(config, version=API_VERSION)

    def _query(self, customer_id: str, gaql: str) -> list:
        svc = self.client.get_service("GoogleAdsService")
        return list(svc.search(customer_id=customer_id, query=gaql))

    def _ad_group(self, customer_id: str, change: dict) -> list:
        cid = int(change["campaign_id"])
        if change.get("ad_group_id"):
            where = f"ad_group.id = {int(change['ad_group_id'])}"
        else:
            name = str(change.get("ad_group", "")).replace("\\", "\\\\").replace("'", "\\'")
            where = f"ad_group.name = '{name}'"
        return self._query(customer_id, (
            "SELECT ad_group.resource_name, ad_group.status FROM ad_group "
            f"WHERE campaign.id = {cid} AND {where} AND ad_group.status != 'REMOVED'"))

    def _current_create(self, customer_id: str, change: dict) -> dict:
        cid = int(change["campaign_id"])
        if change["type"] == "negative_keyword":
            neg = self._query(customer_id, (
                "SELECT campaign_criterion.keyword.text FROM campaign_criterion "
                f"WHERE campaign.id = {cid} AND campaign_criterion.negative = TRUE "
                "AND campaign_criterion.type = 'KEYWORD'"))
            kws = self._query(customer_id, (
                "SELECT ad_group_criterion.keyword.text FROM keyword_view "
                f"WHERE campaign.id = {cid} AND ad_group_criterion.status = 'ENABLED' "
                "AND ad_group_criterion.negative = FALSE"))
            negatives = [r.campaign_criterion.keyword.text for r in neg]
            return {"value": f"{len(negatives)} negative già nella campagna",
                    "negatives": negatives,
                    "active_keywords": [r.ad_group_criterion.keyword.text for r in kws]}
        groups = self._ad_group(customer_id, change)
        if len(groups) != 1:
            return {"value": "gruppo non trovato", "ad_group_found": False}
        ads = self._query(customer_id, (
            "SELECT ad_group_ad.ad.id FROM ad_group_ad "
            f"WHERE ad_group.resource_name = '{groups[0].ad_group.resource_name}' "
            "AND ad_group_ad.ad.type = 'RESPONSIVE_SEARCH_AD' "
            "AND ad_group_ad.status != 'REMOVED'"))
        return {"value": f"{len(ads)} annunci adattabili nel gruppo", "ad_group_found": True,
                "rsa_count": len(ads)}

    def _mutate_create(self, customer_id: str, change: dict, validate_only: bool) -> str:
        cid = int(change["campaign_id"])
        if change["type"] == "negative_keyword":
            match = self.client.enums.KeywordMatchTypeEnum
            ops = []
            for k in change["keywords"]:
                op = self.client.get_type("CampaignCriterionOperation")
                op.create.campaign = self.client.get_service(
                    "CampaignService").campaign_path(customer_id, cid)
                op.create.negative = True
                op.create.keyword.text = k["text"]
                op.create.keyword.match_type = getattr(match, k.get("match", "phrase").upper())
                ops.append(op)
            req = self.client.get_type("MutateCampaignCriteriaRequest")
            req.customer_id, req.validate_only = customer_id, validate_only
            req.operations.extend(ops)
            res = self.client.get_service("CampaignCriterionService").mutate_campaign_criteria(
                request=req)
            return "prova a vuoto ok" if validate_only else f"{len(res.results)} negative"
        groups = self._ad_group(customer_id, change)
        if len(groups) != 1:
            raise Refused("Il gruppo di annunci non c'è in questa campagna.")
        op = self.client.get_type("AdGroupAdOperation")
        ad = op.create
        ad.ad_group = groups[0].ad_group.resource_name
        ad.status = self.client.enums.AdGroupAdStatusEnum.PAUSED  # sempre in pausa
        for h in change["headlines"]:
            asset = self.client.get_type("AdTextAsset")
            asset.text = h
            ad.ad.responsive_search_ad.headlines.append(asset)
        for d in change["descriptions"]:
            asset = self.client.get_type("AdTextAsset")
            asset.text = d
            ad.ad.responsive_search_ad.descriptions.append(asset)
        ad.ad.responsive_search_ad.path1 = change.get("path1") or ""
        ad.ad.responsive_search_ad.path2 = change.get("path2") or ""
        ad.ad.final_urls.append(change["final_url"])
        req = self.client.get_type("MutateAdGroupAdsRequest")
        req.customer_id, req.validate_only = customer_id, validate_only
        req.operations.append(op)
        res = self.client.get_service("AdGroupAdService").mutate_ad_group_ads(request=req)
        return "prova a vuoto ok" if validate_only else res.results[0].resource_name

    def current(self, customer_id: str, change: dict) -> dict:
        if change["type"] in CREATES:
            return self._current_create(customer_id, change)
        cid = int(change["campaign_id"])
        row = self._query(customer_id, (
            "SELECT campaign.status, campaign.bidding_strategy_type, campaign.bidding_strategy, "
            "campaign.target_cpa.target_cpa_micros, "
            "campaign.maximize_conversions.target_cpa_micros, campaign_budget.amount_micros, "
            "campaign_budget.explicitly_shared, campaign_budget.resource_name "
            f"FROM campaign WHERE campaign.id = {cid}"))[0]
        c, b = row.campaign, row.campaign_budget
        if change["type"] == "budget_daily":
            return {"value": b.amount_micros / 1e6, "shared": b.explicitly_shared}
        if change["type"] == "target_cpa":
            micros = c.target_cpa.target_cpa_micros or c.maximize_conversions.target_cpa_micros
            return {"value": micros / 1e6, "portfolio": bool(c.bidding_strategy)}
        return {"value": c.status.name.capitalize()}

    def mutate(self, customer_id: str, change: dict, validate_only: bool) -> str:
        from google.api_core import protobuf_helpers

        if change["type"] in CREATES:
            return self._mutate_create(customer_id, change, validate_only)
        cid = int(change["campaign_id"])
        if change["type"] == "budget_daily":
            budget = self._query(customer_id, "SELECT campaign_budget.resource_name FROM "
                                 f"campaign WHERE campaign.id = {cid}")[0].campaign_budget
            op = self.client.get_type("CampaignBudgetOperation")
            op.update.resource_name = budget.resource_name
            op.update.amount_micros = int(round(float(change["to"]) * 1e6))
            op.update_mask.CopyFrom(protobuf_helpers.field_mask(None, op.update._pb))
            req = self.client.get_type("MutateCampaignBudgetsRequest")
            req.customer_id, req.validate_only = customer_id, validate_only
            req.operations.append(op)
            res = self.client.get_service("CampaignBudgetService").mutate_campaign_budgets(
                request=req)
            return "prova a vuoto ok" if validate_only else res.results[0].resource_name
        svc = self.client.get_service("CampaignService")
        op = self.client.get_type("CampaignOperation")
        op.update.resource_name = svc.campaign_path(customer_id, cid)
        if change["type"] == "target_cpa":
            micros = int(round(float(change["to"]) * 1e6))
            strategy = self._query(customer_id, "SELECT campaign.bidding_strategy_type FROM "
                                   f"campaign WHERE campaign.id = {cid}")[0]
            if strategy.campaign.bidding_strategy_type.name == "TARGET_CPA":
                op.update.target_cpa.target_cpa_micros = micros
            else:
                op.update.maximize_conversions.target_cpa_micros = micros
        else:
            status = self.client.enums.CampaignStatusEnum
            op.update.status = status.ENABLED if change["to"] == "Enabled" else status.PAUSED
        op.update_mask.CopyFrom(protobuf_helpers.field_mask(None, op.update._pb))
        req = self.client.get_type("MutateCampaignsRequest")
        req.customer_id, req.validate_only = customer_id, validate_only
        req.operations.append(op)
        res = svc.mutate_campaigns(request=req)
        return "prova a vuoto ok" if validate_only else res.results[0].resource_name


def gateway_from_env() -> Gateway | None:  # pragma: no cover - richiede credenziali
    """Gateway di scrittura dalle variabili d'ambiente, o None se non configurato."""
    import os

    # dal 9/9/2026 il developer token non serve più (vedi gads_api.reader_from_env)
    keys = {"client_id": "GOOGLE_ADS_WRITE_CLIENT_ID",
            "client_secret": "GOOGLE_ADS_WRITE_CLIENT_SECRET",
            "refresh_token": "GOOGLE_ADS_WRITE_REFRESH_TOKEN",
            "login_customer_id": "GOOGLE_ADS_WRITE_LOGIN_CUSTOMER_ID"}
    cfg = {k: os.environ.get(v) for k, v in keys.items()}
    if not all(cfg.values()):
        return None
    token = os.environ.get("GOOGLE_ADS_WRITE_DEVELOPER_TOKEN")
    if token:
        cfg["developer_token"] = token
    return GoogleAdsApiGateway({**cfg, "use_proto_plus": True})


def as_json(p: Row) -> str:
    return json.dumps({k: (v.isoformat() if isinstance(v, (date, datetime)) else v)
                       for k, v in p.items()}, ensure_ascii=False)
