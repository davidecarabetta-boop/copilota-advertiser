"""Copilota Advertiser in locale.

Per ogni account la pagina principale è "Cosa fare oggi": attività pronte nel formato
cosa succede / perché / come fare / non fare. I controlli tecnici stanno nelle schede
Segnali e Creatività. I dati che le piattaforme non danno (export CRM, concept creativi,
stato del tracciamento) si inseriscono a mano.

Sola lettura verso le piattaforme: scrive solo i CSV in data/<cliente>/.
Avvio: .venv/Scripts/python -m uvicorn copilota.web.app:app --host 127.0.0.1 --port 8000
"""

import re
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote

import yaml
from fastapi import FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from copilota import (
    apply,
    brief,
    chat_findings,
    creative_review,
    dismissed,
    editor_csv,
    executor,
    learning,
    outcome,
    postclick,
    profile,
    register,
    roles,
    value,
)
from copilota.campaigns import campaign_quality, judge, read_kpis, volume_check
from copilota.classify import by_funnel
from copilota.config import CONFIG_DIR, load_thresholds
from copilota.creative import analyze_account
from copilota.data import CsvSource, parse_rows, write_table
from copilota.diagnosis import checklists, diagnose
from copilota.rules import proposals, waiting_rules
from copilota.selection import select
from copilota.signals import META_CONV_OBJECTIVES, check_account, lead_quality, quality_measured
from copilota.tasks import build_plan, cap

DATA_ROOT = Path(__file__).parent.parent.parent.parent / "data"
HERE = Path(__file__).parent

app = FastAPI(title="Copilota Advertiser (locale)")
templates = Jinja2Templates(directory=HERE / "templates")

TRACKING_BOOL = ["enhanced_conversions", "capi_active", "consent_mode_v2", "crm_quality_feedback"]
TRACKING_NUM = ["capi_coverage_pct", "consent_rate_pct", "consent_rate_prev_pct"]
TRACKING_DATE = ["crm_last_upload", "customer_match_updated", "verified_on"]
SEMAFORO_CLASS = {"in ritardo": "bad", "prepara il cambio": "warn", "ok": "ok"}


def data_root() -> Path:
    return app.state.data_root if hasattr(app.state, "data_root") else DATA_ROOT


def clients() -> list[str]:
    return sorted(p.name for p in data_root().iterdir() if (p / "accounts.csv").exists())


def client_dir(slug: str) -> Path:
    if slug not in clients():  # anche protezione da percorsi arbitrari
        raise HTTPException(404, "Cliente non trovato")
    return data_root() / slug


def client_label(slug: str) -> str:
    return "Dati di prova" if slug == "sample" else slug.upper()


def target_cpa(client: str) -> float | None:
    f = CONFIG_DIR / "clienti" / f"{client.lower()}.yaml"
    if not f.exists():
        return None
    return ((yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("target") or {}).get("cpa")


def _safe(source, table: str) -> list:
    try:
        return source.read(table)
    except FileNotFoundError:
        return []


def last_date(source) -> date | None:
    dates = [r["date"] for t in ("ga_campaign_daily", "meta_ad_daily") for r in _safe(source, t)]
    return max(dates, default=None)


class AsOfSource:
    """Vista dei dati come se oggi fosse `as_of`: scarta le righe giornaliere successive."""

    def __init__(self, source: CsvSource, as_of: date):
        self.source, self.as_of = source, as_of

    def read(self, table: str) -> list:
        return [r for r in self.source.read(table) if r.get("date", self.as_of) <= self.as_of]


def kpis(source, account: dict, today: date | None) -> dict:
    """Spesa, lead e costo per lead degli ultimi 30 giorni, più la qualità se misurata."""
    google = account["platform"] == "google"
    table, cost, conv = (("ga_campaign_daily", "cost", "conversions") if google
                         else ("meta_ad_daily", "spend", "leads"))
    rows = [r for r in _safe(source, table) if r["account_id"] == account["account_id"]]
    if not rows:
        return {}
    today = today or max(r["date"] for r in rows)
    rows = [r for r in rows if today - timedelta(days=29) <= r["date"] <= today]
    spend, leads = sum(r[cost] for r in rows), sum(r[conv] for r in rows)
    if account["objective"] == "vendita_con_valore":
        value = sum(r.get("conversions_value", 0) for r in rows)
        start = today - timedelta(days=29)
        ga4 = [g for g in _safe(source, "ga4_daily") if g["client"] == account["client"]
               and g["source"] == account["platform"] and start <= g["date"] <= today]
        revenue = sum(g["revenue"] for g in ga4)
        return {"spend": spend, "leads": leads, "cpl": spend / leads if leads else None,
                "ecommerce": True, "value": value, "roas": value / spend if spend else None,
                "ga4_orders": sum(g["transactions"] for g in ga4), "ga4_revenue": revenue,
                "ga4_roas": revenue / spend if ga4 and spend else None}
    lq = lead_quality(source, account, today, load_thresholds(account["client"]))
    return {"spend": spend, "leads": leads, "cpl": spend / leads if leads else None,
            "quality": lq["recent"] if lq else None}


def evaluate(source, account: dict, as_of: date | None) -> dict:
    th = load_thresholds(account["client"])
    checks = check_account(source, account, th)
    findings = (analyze_account(source, account, th, as_of, target_cpa(account["client"]))
                if account["platform"] == "meta" else [])
    cq = campaign_quality(source, account)
    cv = value.campaign_value(source, account, th)  # e-commerce: margine contro la spesa
    kpis = read_kpis(source)
    today = as_of or date.today()
    status = [s for s in _safe(source, "object_status")
              if s["account_id"] == account["account_id"]]
    # apprendimento bloccato: non si protegge più, diventa un'attività (copilota.learning)
    stuck = [s for s in status if learning.is_stuck(s, account["platform"], th, today)]
    status = [s for s in status if s not in stuck]
    blocked_ids = {s["campaign_id"] or s["object_id"] for s in status
                   if s["learning"] or s["in_test"]}
    camp = {"blocked_ids": blocked_ids} if status else None
    if cq:
        camp = {**judge(cq, th, kpis, account["platform"], blocked_ids),
                "from": cq["from"], "to": cq["to"], "status_known": bool(status),
                "blocked_ids": blocked_ids if status else None,
                "volume": volume_check(source, account, th, kpis)}
    plan = build_plan(account, checks, findings, camp)
    if not plan.blocked:
        plan.tasks += learning.tasks(account, stuck, th, today, plan.waiting)
        plan.tasks += postclick.tasks(source, account, th, as_of, plan.waiting, blocked_ids)
        plan.tasks += value.tasks(account, cv, th, plan.waiting,
                                  blocked_ids if status else None)
    # attività scartate da chi decide: fuori da «Da fare» finché lo scarto vale (i ticket no)
    gone = dismissed.active(_safe(source, "task_dismissals"), account["account_id"], today)
    hidden = [(t, gone[dismissed.key(t.rule, t.title)]) for t in plan.tasks
              if not t.ticket and dismissed.key(t.rule, t.title) in gone]
    plan.tasks = [t for t in plan.tasks if t not in [h[0] for h in hidden]]
    cap(plan, th)  # massimo 6 attività al giorno per account, le altre in attesa
    all_log = _safe(source, "change_log")
    log = [e for e in all_log if e["account_id"] == account["account_id"]]
    sel = select(source, account, th, kpis)
    if sel.get("available"):
        for group in ("below", "scale", "no_target"):
            for c in sel[group]:
                c["diagnosis"] = diagnose(source, c, th, cq, findings)
    return {"checks": checks, "findings": findings, "campaigns": cq, "camp": camp,
            "plan": plan, "quality": quality_measured(source, account), "selection": sel,
            "value": cv,
            "todo": _todo(plan, status, log, today, all_log, hidden)}


WHO = {"decide_specialist": "Specialist", "serve_senior": "Senior"}


def _entry(e: dict, log: list, today: date) -> dict:
    """Voce del registro pronta per la pagina: numeri di partenza, data di verifica, azioni."""
    import json

    try:
        base = json.loads(e["baseline"]) if e["baseline"] else []
    except ValueError:
        base = []
    kind = e["kind"]
    actions = [a for a, (src, _) in register.AZIONI.items() if e["status"] in src]
    if kind == "decisione":
        actions = [a for a in actions if a in ("approva", "scarta")]
    elif kind == "verifica":
        actions = [a for a in actions if a in ("verificata", "scarta")]
    elif kind == "preparazione":
        actions = []  # la prepara Claude
    elif not roles.needs_approval(e["decides"]):  # «puoi farlo»: niente "approva"
        actions = [a for a in actions if a not in ("approva",)
                   and not (a == "verificata" and e["status"] == "proposta")]
    else:
        actions = [a for a in actions if a != "fatta"
                   and not (a == "verificata" and e["status"] == "proposta")]
    return {**e, "baseline_rows": base if isinstance(base, list) else [base],
            "check": register.check_date(e), "is_due": e in register.due(log, today),
            "label": register.STATO_LABEL.get(e["status"], e["status"]), "actions": actions,
            "done": register.is_done(e)}


def _todo(plan, status: list, log: list, today: date, all_log: list | None = None,
          hidden: list | None = None) -> dict:
    """Tutto quello che c'è da fare sull'account, diviso per chi deve agire.

    - mine: tocca all'advertiser (attività "puoi farlo", passi da eseguire, risultati da
      verificare)
    - decide: aspetta la decisione dello specialist o del senior
    - later: passi che aspettano un altro passo, una data o la fine di un blocco
    - hold: in corso, da non toccare (apprendimento, test, blocchi, modifiche appena fatte)
    - closed: chiusi (verificati, scartati, decisioni prese, materiali preparati)
    """
    all_log = all_log if all_log is not None else log
    entries = [_entry(e, log, today) for e in log]
    # per decidere da quando si può eseguire contano anche i blocchi già decisi che partono
    # più avanti (es. "niente modifiche durante la promo")
    blocks = [b for b in all_log if b["kind"] == "da_non_toccare"
              and b["status"] not in ("scartata", "verificata")
              and (b["until"] is None or b["until"] >= today)]

    def blocked_until(e: dict) -> tuple[date, dict] | None:
        """Fine del blocco di un'altra voce sulle stesse campagne (non della stessa pipeline),
        con la voce che blocca: serve a dire perché si aspetta (es. «dopo Black Friday»)."""
        ids = set(e["campaign_id"].split("|")) - {""}
        found = [b for b in blocks if b["id"] != e["id"] and b["until"]
                 and (not e["pipeline"] or b["pipeline"] != e["pipeline"])
                 and ids & set(b["campaign_id"].split("|"))]
        if not found:
            return None
        b = max(found, key=lambda x: x["until"])
        return b["until"] + timedelta(days=1), b  # "fino al" è compreso

    def who_acts(e: dict) -> str:
        if e["status"] == "approvata" or e["is_due"]:
            return "Tu"
        if e["executor"] == "Claude":
            return "Claude"
        if not roles.needs_approval(e["decides"]):
            return "Tu"
        return e["decides"]

    # un'attività del Copilota sullo stesso oggetto di un passo aperto del registro sparisce:
    # il passo del registro (deciso con più dati, es. da un brief) la sostituisce
    open_titles = " ".join(e["title"] for e in entries
                           if e["status"] in ("proposta", "approvata"))
    tasks = [t for t in plan.tasks if not (
        t.rule == "riattiva_oggetto"
        and any(f"«{n}»" in open_titles for n in re.findall(r"«([^»]+)»", t.title)))]
    mine: list[dict] = [{"task": t} for t in tasks if t.level == "puoi_farlo"]
    decide: dict[str, list] = {"Specialist": [], "Senior": []}
    for t in tasks:
        if t.level in WHO:
            decide[WHO[t.level]].append({"task": t})
    later = []
    for e in entries:
        if e["kind"] == "da_non_toccare" or e["done"] and not e["is_due"]:
            continue
        if not (e["is_due"] or e["status"] in ("proposta", "approvata")):
            continue
        who = who_acts(e)
        e["who"] = who
        e["waits"] = register.blockers(e, all_log)
        # una decisione si può prendere subito; è l'esecuzione che aspetta la fine del blocco
        block = blocked_until(e) if e["kind"] == "modifica" and who == "Tu" else None
        dates = [d for d in (e["start"] if e["start"] and e["start"] > today else None,
                             block[0] if block else None) if d]
        e["after"] = max(dates) if dates else None
        # chi fa aspettare: la pipeline del blocco, se la data viene da lì
        e["after_pipeline"] = (block[1]["pipeline"] if block and e["after"] == block[0]
                               else "")
        if e["waits"] or e["after"] or who == "Claude":
            later.append(e)
        elif who == "Tu":
            mine.append({"entry": e})
        else:
            decide.setdefault(who, []).append({"entry": e})
    hold = [{"what": d, "why": "", "until": None} for d in plan.dont_touch]
    for s in status:
        if s["learning"] or s["in_test"]:
            hold.append({"what": s["object_name"],
                         "why": "È in un test." if s["in_test"] else "È in apprendimento: "
                         "ogni modifica lo fa ripartire.", "until": s["until"]})
    for e in register.dont_touch(log, today):
        hold.append({"what": e["campaign_name"], "why": e["why"], "until": e["until"],
                     "pipeline": e["pipeline"]})
    for t, d in hidden or []:
        who = f" da {d['who']}" if d["who"] else ""
        note = f": {d['note']}" if d["note"] else ""
        back = d["until"] + timedelta(days=1) if d["until"] else None
        hold.append({"what": t.title,
                     "why": f"Proposta scartata il {d['decided']:%d/%m}{who}{note}. "
                            + (f"Se è ancora vera, il Copilota la ripropone dal {back:%d/%m}."
                               if back else ""),
                     "until": d["until"]})
    for e in entries:
        if e["status"] == "applicata" and e["kind"] == "modifica" and not e["is_due"]:
            hold.append({"what": e["campaign_name"],
                         "why": f"Modifica appena fatta: «{e['title']}». Si guarda il risultato "
                                "prima di cambiare altro.", "until": e["check"]})
    closed = [e for e in entries if e["status"] in ("verificata", "scartata")
              or (e["done"] and e["kind"] in ("decisione", "preparazione"))]
    n_decide = sum(len(v) for v in decide.values())
    return {"mine": mine, "decide": {k: v for k, v in decide.items() if v}, "hold": hold,
            "later": later, "closed": closed, "count": len(mine) + n_decide,
            "n_mine": len(mine),
            "n_decide": n_decide}


SEV_OF_PRIORITY = {1: "critico", 2: "attenzione", 3: "info"}
# etichetta delle attività che il Copilota propone da solo, dalle regole (non da un brief)
COPILOTA = {"id": "copilota", "text": "Copilota", "kind": "copilota", "until": None}
PLATFORM_LABEL = {"google": "Google Ads", "meta": "Meta Ads"}
WHO_LABEL = {"Tu": "Tocca a te", "Specialist": "Specialist", "Senior": "Senior",
             "Regola": "Regola"}


def _uid(*parts: str) -> str:
    return re.sub(r"[^A-Za-z0-9-]", "-", "-".join(parts))


def client_board(slug: str, as_of: date | None = None) -> dict:
    """Tutto il lavoro di un cliente, account per account, come elenco unico.

    Ogni voce ha: gruppo (mine | decide | hold | later), chi agisce, gravità e il contenuto
    per la scheda di dettaglio (attività del Copilota, proposta del registro o blocco).
    """
    source = CsvSource(client_dir(slug))
    view = AsOfSource(source, as_of) if as_of else source
    today = as_of or date.today()
    log_all = _safe(view, "change_log")
    labels = {b["id"]: brief.label(b) for b in brief.load(client_dir(slug))}

    def label_of(pipeline: str | None) -> dict:
        """Da dove nasce la voce: il brief della pipeline, oppure il Copilota dalle regole."""
        if pipeline:
            return labels.get(pipeline) or {"id": pipeline, "text": pipeline, "kind": "promo",
                                            "until": None}
        return COPILOTA

    accounts, items, blocked = [], [], []
    for a in source.read("accounts"):
        th = load_thresholds(a["client"])
        ev = evaluate(view, a, as_of)
        plan, todo = ev["plan"], ev["todo"]
        acc = a["account_id"]
        accounts.append({"a": a, "plan": plan, "todo": todo})
        if plan.blocked:
            blocked.append({"a": a, "headline": plan.headline})

        def add(group: str, who: str, kind: str, obj, sev: str, uid: str, sub: str,
                right: str, a=a, label: dict | None = None) -> None:
            items.append({"uid": uid, "group": group, "who": who, "kind": kind, "obj": obj,
                          "sev": sev, "a": a, "sub": sub, "right": right, "slug": slug,
                          "client": client_label(slug), "label": label})

        def add_x(x: dict, group: str, who: str, n: int, acc=acc, a=a, th=th) -> None:
            if "task" in x:
                t = x["task"]
                add(group, who, "task", t, SEV_OF_PRIORITY.get(t.priority, "info"),
                    _uid("t", acc, group, str(n)), f"{PLATFORM_LABEL[a['platform']]} · "
                    f"{a['name']} · {t.module}", WHO_LABEL.get(who, who), label=COPILOTA)
            else:
                e = x["entry"]
                sev = ("critico" if e["is_due"] else "info" if group == "later"
                       else "attenzione")
                days = (today - e["created"]).days
                waits = e.get("waits") or []
                right = (f"dopo il passo {waits[0]['step']}" if waits and waits[0]["step"]
                         else "dopo un altro passo" if waits else
                         f"dal {e['after']:%d/%m}" if e.get("after") else
                         "lo prepara Claude" if e.get("who") == "Claude" else
                         "da verificare" if e["is_due"] else
                         "oggi" if days == 0 else
                         f"{days} {'giorno' if days == 1 else 'giorni'}")
                sub = f"{PLATFORM_LABEL[a['platform']]} · {e['campaign_name']}"
                e["apply"] = apply.build(e, client_label(slug), a["name"])
                if e["apply"] and e["apply"].get("ready"):
                    e["apply"]["api"] = _api_state(folder_of(slug), e)
                    if editor_csv.supports(e):
                        e["apply"]["editor_steps"] = editor_csv.STEPS
                if e["is_due"]:  # esito calcolato, da confermare chiudendo la verifica
                    e["outcome"] = outcome.evaluate(view, e, th, log_all)
                if e["pipeline"]:
                    sub = f"passo {e['step']} · " + sub
                if e.get("after_pipeline"):
                    e["after_label"] = label_of(e["after_pipeline"])["text"]
                    right = f"dopo {e['after_label']}"
                add(group, who, "entry", e, sev, _uid("r", e["id"]), sub, right,
                    label=label_of(e["pipeline"]))

        if plan.blocked:
            for n, t in enumerate(plan.tasks):
                add_x({"task": t}, "mine", "Tu", n)
        else:
            for n, x in enumerate(todo["mine"]):
                add_x(x, "mine", "Tu", n)
            for who, xs in todo["decide"].items():
                for n, x in enumerate(xs):
                    add_x(x, "decide", who, n)
            for n, e in enumerate(todo["later"]):
                add_x({"entry": e}, "later", e.get("who") or "Tu", n)
        # esiti delle modifiche già verificate: cosa è successo dopo
        for e in todo["closed"]:
            if e["kind"] == "modifica" and e["status"] == "verificata":
                e["outcome"] = outcome.evaluate(view, e, th, log_all)
                verdict = e["outcome"]["label"] if e["outcome"] else "Verificata"
                add("esito", "", "entry", e,
                    "critico" if e["outcome"] and e["outcome"]["verdict"] == "bad" else "info",
                    _uid("r", e["id"]), f"{PLATFORM_LABEL[a['platform']]} · "
                    f"{e['campaign_name']}", verdict, label=label_of(e["pipeline"]))
        for n, h in enumerate(todo["hold"]):
            add("hold", "", "hold", h, "info", _uid("h", acc, str(n)),
                f"{PLATFORM_LABEL[a['platform']]} · {a['name']}",
                f"fino al {h['until']:%d/%m}" if h["until"] else "in corso",
                label=label_of(h["pipeline"]) if h.get("pipeline") else None)
    sev_rank = {"critico": 0, "attenzione": 1, "info": 2}
    used = {i["label"]["id"] for i in items if i["label"]}
    briefs_used = [lab for lid, lab in labels.items() if lid in used]
    group_rank = {"mine": 0, "decide": 1, "later": 2, "hold": 3, "esito": 4}
    order = {a["a"]["account_id"]: i for i, a in enumerate(accounts)}
    items.sort(key=lambda i: (order[i["a"]["account_id"]], group_rank[i["group"]],
                              sev_rank[i["sev"]]))
    open_items = [i for i in items if i["group"] in ("mine", "decide")]
    busy = {i["a"]["account_id"] for i in open_items}
    return {"source": source, "accounts": accounts, "items": items, "blocked": blocked,
            "briefs": briefs_used,
            "stats": {"open": len(open_items),
                      "mine": sum(i["group"] == "mine" for i in items),
                      "decide": sum(i["group"] == "decide" for i in items),
                      "hold": sum(i["group"] in ("hold", "later") for i in items),
                      "esito": sum(i["group"] == "esito" for i in items),
                      "quiet": len(accounts) - len(busy), "accounts": len(accounts)}}


def _data_dates(source) -> str:
    """Riga di stato: fino a quando arrivano i dati di ogni fonte."""
    parts = []
    for table, label in (("ga_campaign_daily", "Google"), ("meta_ad_daily", "Meta"),
                         ("backend_daily", "CRM")):
        rows = _safe(source, table)
        if rows:
            parts.append(f"{label} al {max(r['date'] for r in rows):%d/%m}")
    return " · ".join(parts)


def nav_context(slug: str | None, board: dict | None = None) -> dict:
    found = clients()  # i dati di prova restano fuori se ci sono clienti veri
    ctx: dict = {"nav_clients": [(s, client_label(s))
                                 for s in ([x for x in found if x != "sample"] or found)]}
    if not slug:
        return ctx
    board = board or client_board(slug)
    ctx.update(nav_count=board["stats"]["open"],
               nav_missing=sum(len(a["plan"].missing) > 0 for a in board["accounts"]) or None,
               nav_has_meta=any(a["a"]["platform"] == "meta" for a in board["accounts"]))
    return ctx


def current_user(request: Request) -> roles.User | None:
    return roles.decode(request.cookies.get(roles.COOKIE), data_root())


def page(request: Request, template: str, ctx: dict, nav: str | None = None,
         board: dict | None = None):
    slug = ctx.get("slug")
    return templates.TemplateResponse(request, template, {
        **nav_context(slug, board), **ctx, "nav": nav, "user": current_user(request),
    })


# ---------- Accesso e ruoli ----------

@app.get("/entra", response_class=HTMLResponse)
def login_form(request: Request, back: str = "/oggi", msg: str | None = None):
    return page(request, "login.html", {"users": roles.users(data_root()),
                                        "roles": roles.roles(), "back": _local(back),
                                        "msg": msg})


@app.post("/entra")
def login(name: str = Form(""), role: str = Form(""), back: str = Form("/oggi")):
    user = roles.decode(roles.encode(roles.User(name.strip(), role)), data_root())
    if user is None:
        msg = quote("Nome o ruolo non ammessi")
        return RedirectResponse(f"/entra?back={quote(back)}&msg={msg}", status_code=303)
    r = RedirectResponse(_local(back), status_code=303)
    r.set_cookie(roles.COOKIE, roles.encode(user), httponly=True, samesite="lax")
    return r


@app.get("/esci")
def logout():
    r = RedirectResponse("/entra", status_code=303)
    r.delete_cookie(roles.COOKIE)
    return r


def _local(path: str) -> str:
    """Solo indirizzi interni all'app (niente redirect verso altri siti)."""
    return path if path.startswith("/") and not path.startswith("//") else "/oggi"


def _need_login(back: str) -> RedirectResponse:
    return RedirectResponse(f"/entra?back={quote(_local(back or '/oggi'))}&msg="
                            + quote("Prima di decidere dì chi sei"), status_code=303)


@app.get("/")
def home():
    if not clients():
        return HTMLResponse("<p>Nessun cliente in data/.</p>")
    return RedirectResponse("/oggi", status_code=303)


def all_boards(as_of: date | None = None) -> dict:
    """Il lavoro di tutti i clienti in un elenco unico: l'advertiser parte da qui.

    I dati di prova (sample) restano fuori se ci sono clienti veri.
    """
    found = clients()
    slugs = [s for s in found if s != "sample"] or found
    boards = [(s, client_board(s, as_of)) for s in slugs]

    def urgency(b: dict) -> tuple:  # prima i clienti bloccati, poi chi ha più cose urgenti
        mine = [i for i in b["items"] if i["group"] == "mine"]
        return (-len(b["blocked"]), -sum(i["sev"] == "critico" for i in mine), -len(mine),
                -b["stats"]["open"])

    boards.sort(key=lambda sb: urgency(sb[1]))
    items = []
    for s, b in boards:
        for i in b["items"]:
            items.append({**i, "uid": f"{s}-{i['uid']}"})
    keys = ("open", "mine", "decide", "hold", "esito")
    stats = {k: sum(b["stats"][k] for _, b in boards) for k in keys}
    stats["quiet"] = sum(b["stats"]["open"] == 0 for _, b in boards)
    stats["clients"] = len(boards)
    return {"clients": [{"slug": s, "label": client_label(s), "board": b} for s, b in boards],
            "briefs": [{**lab, "client": client_label(s)} for s, b in boards
                       for lab in b["briefs"]],
            "items": items, "stats": stats,
            "blocked": [{**x, "client": client_label(s)} for s, b in boards for x in b["blocked"]]}


@app.get("/oggi", response_class=HTMLResponse)
def today_page(request: Request, cliente: str = "", account: str = "", item: str = "",
               msg: str | None = None):
    board = all_boards()  # il filtro dell'elenco scrive "account" nell'indirizzo
    counts = {c["slug"]: c["board"]["stats"]["open"] for c in board["clients"]}
    return page(request, "today.html", {"board": board, "cliente": cliente or account, "item": item,
                                        "msg": msg, "back": "/oggi",
                                        "nav_client_counts": counts}, nav="oggi")


@app.get("/c/{slug}", response_class=HTMLResponse)
def todo_page(request: Request, slug: str, account: str = "", item: str = "",
              al: str | None = None, msg: str | None = None):
    as_of = date.fromisoformat(al) if al else None
    board = client_board(slug, as_of)
    return page(request, "todo.html", {
        "slug": slug, "client": client_label(slug), "board": board, "account": account,
        "item": item, "al": al, "msg": msg, "dates": _data_dates(board["source"]),
        "nav_account": account,
    }, nav="dafare", board=board)


def creative_assets(source, account_id: str, as_of: date | None, days: int = 30) -> list[dict]:
    """Annunci Meta dell'account con la loro creatività vera e i numeri degli ultimi `days`
    giorni, ordinati per spesa. Vuoto se le creatività non sono state importate."""
    creatives = {c["ad_id"]: c for c in _safe(source, "meta_ad_creatives")
                 if c["account_id"] == account_id}
    if not creatives:
        return []
    rows = [r for r in _safe(source, "meta_ad_daily") if r["account_id"] == account_id
            and (as_of is None or r["date"] <= as_of)]
    if not rows:
        return []
    end = max(r["date"] for r in rows)
    start = end - timedelta(days=days - 1)
    camps = {c["campaign_id"]: c["campaign_name"] for c in _safe(source, "meta_campaigns")}
    ads: dict[str, dict] = {}
    for r in rows:
        if r["date"] < start or r["ad_id"] not in creatives:
            continue
        a = ads.setdefault(r["ad_id"], {**creatives[r["ad_id"]], "ad_name": r["ad_name"],
                                        "campaign": camps.get(r["campaign_id"], ""),
                                        "spend": 0.0, "leads": 0.0, "last": r["date"]})
        a["spend"] += r["spend"]
        a["leads"] += r["leads"]
        a["last"] = max(a["last"], r["date"])
    for a in ads.values():
        a["cpl"] = a["spend"] / a["leads"] if a["leads"] else None
        a["active"] = a["last"] >= end - timedelta(days=2)
    return sorted(ads.values(), key=lambda a: -a["spend"])


@app.get("/c/{slug}/creativita/img/{name}")
def creative_image(slug: str, name: str):
    from fastapi.responses import FileResponse

    if not re.fullmatch(r"[0-9a-f]{32}\.jpg", name):  # solo i file scritti dall'importatore
        raise HTTPException(404, "Immagine non trovata")
    path = client_dir(slug) / "creativita" / name
    if not path.exists():
        raise HTTPException(404, "Immagine non trovata")
    return FileResponse(path, media_type="image/jpeg")


def _account_view(request: Request, slug: str, account: str, view: str,
                  al: str | None, msg: str | None):
    source = CsvSource(client_dir(slug))
    accs = source.read("accounts")
    if view == "creativita":
        accs = [a for a in accs if a["platform"] == "meta"] or accs
    acc = next((a for a in accs if a["account_id"] == account), accs[0])
    as_of = date.fromisoformat(al) if al else None
    view_source = AsOfSource(source, as_of) if as_of else source
    ev = evaluate(view_source, acc, as_of)
    return page(request, "account.html", {
        "slug": slug, "client": client_label(slug), "account": acc, "accounts": accs,
        "tab": view, "al": al, "msg": msg, "updated": as_of or last_date(source),
        "dates": _data_dates(source), "kpi": kpis(view_source, acc, as_of), **ev,
        "maps": [f for f in ev["findings"] if f.issue_code == "diversity_map"],
        "reviews": (creative_review.build(view_source, client_dir(slug), acc["account_id"])
                    if view == "creativita" and acc["platform"] == "meta" else None),
        "assets": creative_assets(view_source, acc["account_id"], as_of)
        if view == "creativita" else [],
        "semaforo_class": SEMAFORO_CLASS, "nav_account": account,
        "waiting_rules": waiting_rules(acc["platform"]) if view == "dati" else {},
        "funnel": by_funnel(view_source, acc, load_thresholds(acc["client"]))
        if view == "campagne" else None,
        "checks_sorted": sorted(ev["checks"], key=lambda c: -c.status.rank),
    }, nav=view)


@app.get("/c/{slug}/campagne", response_class=HTMLResponse)
def campaigns_page(request: Request, slug: str, account: str = "", al: str | None = None,
                   msg: str | None = None):
    return _account_view(request, slug, account, "campagne", al, msg)


@app.get("/c/{slug}/business", response_class=HTMLResponse)
def business_page(request: Request, slug: str, account: str = "", al: str | None = None,
                  msg: str | None = None):
    """Livello business: le campagne giudicate sul CRM contro i KPI dello specialist."""
    return _account_view(request, slug, account, "business", al, msg)


@app.get("/c/{slug}/creativita", response_class=HTMLResponse)
def creative_page(request: Request, slug: str, account: str = "", al: str | None = None,
                  msg: str | None = None):
    return _account_view(request, slug, account, "creativita", al, msg)


@app.get("/c/{slug}/schede/{name}")
def review_image(slug: str, name: str):
    """Immagine di una scheda creativa (data/<cliente>/schede_creative/img/<name>)."""
    folder = (client_dir(slug) / creative_review.FOLDER / "img").resolve()
    f = (folder / name).resolve()
    if f.parent != folder or not f.is_file():
        raise HTTPException(404, "Immagine non trovata")
    return FileResponse(f)


@app.get("/c/{slug}/dati", response_class=HTMLResponse)
def data_page(request: Request, slug: str, account: str = "", al: str | None = None,
              msg: str | None = None):
    return _account_view(request, slug, account, "dati", al, msg)


@app.get("/c/{slug}/scheda", response_class=HTMLResponse)
def profile_page(request: Request, slug: str):
    folder = client_dir(slug)
    source = CsvSource(folder)
    return page(request, "profile.html", {
        "slug": slug, "client": client_label(slug), "p": profile.build(source, folder),
        "dates": _data_dates(source),
    }, nav="scheda")


@app.get("/c/{slug}/brief", response_class=HTMLResponse)
def brief_page(request: Request, slug: str, id: str = "", msg: str | None = None):
    folder = client_dir(slug)
    source = CsvSource(folder)
    briefs = brief.load(folder)
    b = next((x for x in briefs if x["id"] == id), briefs[0] if briefs else None)
    ctx: dict = {"slug": slug, "client": client_label(slug), "briefs": briefs, "b": b,
                 "msg": msg}
    if b:
        today = date.today()
        res = brief.check(source, b, today)
        log = _safe(source, "change_log")
        created = {e["id"]: e for e in log if e["pipeline"] == b["id"]}
        steps = [{**s, **(created.get(s["id"]) or {})} for s in res["steps"]]
        by_id = {s["id"]: s for s in steps}
        for s in steps:
            s["done"] = register.is_done(s)
            s["label"] = register.STATO_LABEL.get(s["status"], s["status"])
            s["deps"] = [by_id[d] for d in (s["depends"] or "").split("|") if d in by_id]
        ctx.update(res=res, steps=steps, created=bool(created), today=today)
    return page(request, "brief.html", ctx, nav="brief")


@app.post("/c/{slug}/brief/{brief_id}/pipeline")
def brief_pipeline(slug: str, brief_id: str):
    """Scrive nel registro i passi proposti per il brief: da qui entrano in «Da fare»."""
    folder = client_dir(slug)
    b = next((x for x in brief.load(folder) if x["id"] == brief_id), None)
    if b is None:
        raise HTTPException(404, "Brief non trovato")
    res = brief.check(CsvSource(folder), b, date.today())
    n = brief.create_pipeline(folder, res["steps"])
    msg = (f"Pipeline creata: {n} passi nel registro e in «Da fare»" if n
           else "La pipeline c'era già")
    return RedirectResponse(f"/c/{slug}/brief?id={quote(brief_id)}&msg={quote(msg)}",
                            status_code=303)


@app.get("/a/{slug}/{account_id}")
def account_redirect(slug: str, account_id: str, tab: str = "oggi", al: str | None = None):
    """Vecchi indirizzi per account: portano alle pagine del cliente filtrate."""
    if account_id not in {a["account_id"] for a in CsvSource(client_dir(slug)).read("accounts")}:
        raise HTTPException(404, "Account non trovato")
    path = {"oggi": "", "registro": "", "campagne": "/campagne", "guardare": "/campagne",
            "creativita": "/creativita", "dati": "/dati", "segnali": "/dati"}.get(tab, "")
    q = f"?account={quote(account_id)}" + (f"&al={al}" if al else "")
    return RedirectResponse(f"/c/{slug}{path}{q}", status_code=303)


@app.post("/a/{slug}/{account_id}/registro/{entry_id}")
def register_action(request: Request, slug: str, account_id: str, entry_id: str,
                    action: str = Form(...), note: str = Form(""), result: str = Form(""),
                    back: str = Form("")):
    """Decisione o avanzamento di una voce del registro. Non scrive sulle piattaforme.

    Approvare, scartare o fare da sé una proposta richiede il ruolo di chi decide
    (regole.yaml → ruoli); il nome di chi agisce resta nel registro."""
    folder = client_dir(slug)
    if action not in register.AZIONI:
        raise HTTPException(400, "Azione non valida")
    user = current_user(request)
    if user is None:
        return _need_login(back or f"/c/{slug}")
    entry = next((e for e in register.read(folder) if e["id"] == entry_id), None)
    if entry is None or entry["account_id"] != account_id:
        raise HTTPException(404, "Voce non trovata")
    if action == "verificata" and not result.strip():
        msg = "Per chiudere la verifica scrivi il risultato"
    elif action in ("approva", "scarta", "fatta") and not user.can_decide(entry["decides"]):
        msg = (f"«{entry['title']}» la decide {entry['decides'] or 'chi decide'}: tu sei "
               f"{user.role_label.lower()}. Mostrala a chi decide.")
    else:
        try:
            e = register.apply_action(folder, entry_id, action, date.today(), note.strip(),
                                      result.strip(), by=user.name)
            msg = f"«{e['title']}»: {register.STATO_LABEL[e['status']].lower()}"
        except ValueError as err:
            msg = str(err)
    if back == "/oggi":  # torna all'elenco di tutti i clienti
        return RedirectResponse(f"/oggi?item={slug}-{_uid('r', entry_id)}&msg={quote(msg)}",
                                status_code=303)
    return RedirectResponse(f"/c/{slug}?item={_uid('r', entry_id)}&msg={quote(msg)}",
                            status_code=303)


@app.post("/a/{slug}/{account_id}/scarta")
def dismiss_task(request: Request, slug: str, account_id: str, rule: str = Form(""),
                 title: str = Form(...), note: str = Form(""), back: str = Form("")):
    """Scarta un'attività del Copilota: non torna fino ai giorni di soglie.yaml. Non scrive
    sulle piattaforme. Scarta chi è entrato con un ruolo che arriva al livello della proposta."""
    user = current_user(request)
    if user is None:
        return _need_login(back or f"/c/{slug}")
    level = (proposals().get(rule) or {}).get("livello") or "puoi_farlo"
    if not user.can_decide(level):
        msg = f"«{title}» la può scartare solo chi la decide: tu sei {user.role_label.lower()}."
        return RedirectResponse((("/oggi" if back == "/oggi" else f"/c/{slug}")
                                 + f"?msg={quote(msg)}"), status_code=303)
    folder = client_dir(slug)
    acc = next((a for a in CsvSource(folder).read("accounts")
                if a["account_id"] == account_id), None)
    if acc is None:
        raise HTTPException(404, "Account non trovato")
    days = (load_thresholds(acc["client"]).get("registro") or {}).get(
        "riproponi_scartate_dopo_giorni", 60)
    dismissed.add(folder, account_id, rule, title, date.today(), days, user.name,
                  note.strip())
    msg = f"«{title}»: scartata. Torna fra {days} giorni se è ancora vera."
    return RedirectResponse((("/oggi" if back == "/oggi" else f"/c/{slug}")
                             + f"?msg={quote(msg)}"), status_code=303)


# ---------- Esecuzione su Google Ads via API (persona sempre nel mezzo) ----------

def folder_of(slug: str) -> Path:
    return client_dir(slug)


def _gateway():
    """Accesso in scrittura a Google Ads: solo dal server dell'app, mai dal PC con Claude."""
    gw = getattr(app.state, "google_gateway", None)
    return gw if gw is not None else executor.gateway_from_env()


def _exec_context(source, account: dict) -> executor.Context:
    th = load_thresholds(account["client"])
    checks = check_account(source, account, th)
    status = [s for s in _safe(source, "object_status")
              if s["account_id"] == account["account_id"]]
    return executor.Context(
        today=date.today(),
        signals_blocking=any(c.status.name == "RED" and c.blocking for c in checks),
        learning_or_test={s["campaign_id"] or s["object_id"] for s in status
                          if s["learning"] or s["in_test"]})


def _api_state(folder: Path, e: dict) -> dict | None:
    """Cosa mostrare nella scheda: si può preparare l'anteprima? ce n'è una aperta?"""
    if e["platform"] != "google" or e["status"] != "approvata":
        return None
    try:
        r = executor.rules()
    except executor.Refused as why:
        return {"error": str(why)}
    rows = [x for x in executor._read(folder) if x["entry_id"] == e["id"]]
    open_ = next((x for x in sorted(rows, key=lambda x: x["created_at"], reverse=True)
                  if x["status"] == "anteprima"), None)
    return {"open": open_, "active": r.get("scrittura_attiva") is True,
            "last": max(rows, key=lambda x: x["created_at"], default=None)}


@app.post("/a/{slug}/{account_id}/registro/{entry_id}/anteprima")
def execution_prepare(request: Request, slug: str, account_id: str, entry_id: str,
                      back: str = Form("")):
    """Anteprima con prova a vuoto su Google (validate_only). Non cambia niente."""
    user = current_user(request)
    if user is None:
        return _need_login(back or f"/c/{slug}")
    folder = client_dir(slug)
    source = CsvSource(folder)
    acc = next((a for a in source.read("accounts") if a["account_id"] == account_id), None)
    if acc is None:
        raise HTTPException(404, "Account non trovato")
    gw = _gateway()
    if gw is None:
        msg = ("Accesso in scrittura a Google non configurato su questo server: l'anteprima "
               "con Google non si può fare. Usa il testo per Editor.")
    else:
        try:
            from datetime import datetime

            p = executor.prepare(folder, entry_id, gw, user.name, datetime.now(),
                                 _exec_context(source, acc))
            return RedirectResponse(f"/esegui/{slug}/{p['id']}", status_code=303)
        except executor.Refused as why:
            msg = f"Anteprima non fatta. {why}"
    return RedirectResponse(f"/c/{slug}?item={_uid('r', entry_id)}&msg={quote(msg)}",
                            status_code=303)


@app.get("/a/{slug}/{account_id}/editor.csv")
def editor_file(request: Request, slug: str, account_id: str, voce: str = ""):
    """File da importare in Google Ads Editor: una voce (`voce`) o tutte quelle pronte
    dell'account. Non scrive su Google: importa e pubblica una persona, da Editor."""
    back = f"/c/{slug}?item={_uid('r', voce)}" if voce else f"/c/{slug}?account={account_id}"
    if current_user(request) is None:
        return _need_login(back)
    folder = client_dir(slug)
    source = CsvSource(folder)
    acc = next((a for a in source.read("accounts") if a["account_id"] == account_id), None)
    if acc is None:
        raise HTTPException(404, "Account non trovato")
    log = register.read(folder)
    entries = [e for e in log if e["account_id"] == account_id and (not voce or e["id"] == voce)]
    try:
        r = editor_csv.rules()
        f = editor_csv.build(entries, log, executor._read(folder), _exec_context(source, acc))
    except executor.Refused as why:
        f, r = None, {}
        msg = str(why)
    if f is not None and f.rows:
        name = editor_csv.filename(account_id, date.today(), voce)
        return Response(f.content(r), media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})
    if f is not None:
        msg = ("Nessuna voce pronta per Editor. " + " ".join(
            f"«{t}»: {why}" for _, t, why in f.refused[:3])).strip()
    sep = "&" if "?" in back else "?"
    return RedirectResponse(f"{back}{sep}msg={quote(msg)}", status_code=303)


def _preview(slug: str, preview_id: str) -> tuple[Path, dict, dict]:
    folder = client_dir(slug)
    p = next((x for x in executor._read(folder) if x["id"] == preview_id), None)
    if p is None:
        raise HTTPException(404, "Anteprima non trovata")
    entry = next((e for e in register.read(folder) if e["id"] == p["entry_id"]), None)
    if entry is None:
        raise HTTPException(404, "Voce non trovata")
    return folder, p, entry


@app.get("/esegui/{slug}/{preview_id}", response_class=HTMLResponse)
def execution_page(request: Request, slug: str, preview_id: str, msg: str | None = None):
    folder, p, entry = _preview(slug, preview_id)
    r = executor.rules()
    return page(request, "execute.html", {
        "slug": slug, "client": client_label(slug), "p": p, "e": entry, "msg": msg,
        "what": executor.describe(p), "active": r.get("scrittura_attiva") is True,
        "typed": p["action"] in (r.get("conferma_scritta") or []),
        "four_eyes": p["action"] in (r.get("quattro_occhi") or []),
        "ch": next(iter(apply.changes(entry)), {}) if entry else {},
    }, nav="dafare")


@app.post("/esegui/{slug}/{preview_id}")
def execution_confirm(request: Request, slug: str, preview_id: str, typed: str = Form("")):
    """Conferma di una persona. Unico punto da cui una modifica può arrivare a Google."""
    from datetime import datetime

    user = current_user(request)
    if user is None:
        return _need_login(f"/esegui/{slug}/{preview_id}")
    folder, p, entry = _preview(slug, preview_id)
    source = CsvSource(folder)
    acc = next(a for a in source.read("accounts") if a["account_id"] == p["account_id"])
    gw = _gateway()
    if gw is None:
        msg = "Accesso in scrittura a Google non configurato su questo server."
    else:
        try:
            done = executor.confirm(folder, preview_id, user, typed, gw, datetime.now(),
                                    _exec_context(source, acc), via=executor.VIA_APP,
                                    reauthenticated=False)  # SSO non ancora presente
            msg = f"Applicata su Google: {executor.describe(done)}"
            return RedirectResponse(f"/c/{slug}?item={_uid('r', entry['id'])}&msg={quote(msg)}",
                                    status_code=303)
        except executor.Refused as why:
            msg = str(why)
    return RedirectResponse(f"/esegui/{slug}/{preview_id}?msg={quote(msg)}", status_code=303)


# ---------- Diagnosi fatte in chat ----------

@app.post("/c/{slug}/diagnosi")
def chat_finding_save(request: Request, slug: str, account: str = Form(...),
                      text: str = Form(...), back: str = Form("")):
    """Salva la risposta di Claude a una diagnosi «in chat», se supera i controlli."""
    user = current_user(request)
    if user is None:
        return _need_login(back or f"/c/{slug}/campagne")
    folder = client_dir(slug)
    source = CsvSource(folder)
    if account not in {a["account_id"] for a in source.read("accounts")}:
        raise HTTPException(404, "Account non trovato")
    ids = {r["campaign_id"] for t in ("campaign_snapshot", "ga_campaign_daily", "meta_ad_daily")
           for r in _safe(source, t) if r["account_id"] == account}
    row, errors = chat_findings.parse(text, account, ids, checklists())
    if errors:
        msg = "Diagnosi non salvata. " + " ".join(errors)
    else:
        row.update(saved=date.today(), saved_by=user.name)
        write_table(folder, chat_findings.TABLE, _safe(source, chat_findings.TABLE) + [row])
        msg = "Diagnosi salvata: l'esito è nella checklist della campagna"
    back = _local(back or f"/c/{slug}/campagne?account={account}")
    sep = "&" if "?" in back else "?"
    return RedirectResponse(f"{back}{sep}msg={quote(msg)}", status_code=303)


# ---------- Export CRM ----------

@app.get("/c/{slug}/crm", response_class=HTMLResponse)
def crm_form(request: Request, slug: str, err: str | None = None):
    source = CsvSource(client_dir(slug))
    rows = _safe(source, "backend_daily")
    summary = defaultdict(lambda: {"giorni": 0, "leads": 0, "qualified": 0, "contracts": 0})
    for r in rows:
        s = summary[r["source"]]
        s["giorni"] += 1
        s["leads"] += r["leads"]
        s["qualified"] += r["qualified_leads"] or 0
        s["contracts"] += r["contracts"] or 0
    period = (min(r["date"] for r in rows), max(r["date"] for r in rows)) if rows else None
    return page(request, "crm.html", {
        "slug": slug, "client": client_label(slug), "summary": dict(summary),
        "period": period, "err": err,
    })


@app.post("/c/{slug}/crm")
async def crm_upload(slug: str, file: UploadFile | None = None, text: str = Form("")):
    folder = client_dir(slug)
    content = text
    if file is not None and file.filename:
        content = (await file.read()).decode("utf-8-sig")
    client = CsvSource(folder).read("accounts")[0]["client"]
    try:
        rows = parse_rows("backend_daily", content)
        if not rows:
            raise ValueError("Il file non contiene righe")
        wrong = {r["client"] for r in rows} - {client}
        if wrong:
            raise ValueError(f"Righe di un altro cliente: {', '.join(sorted(wrong))}")
    except ValueError as e:
        return RedirectResponse(f"/c/{slug}/crm?err={e}", status_code=303)
    write_table(folder, "backend_daily", rows)
    return RedirectResponse(f"/c/{slug}?msg=Export CRM caricato: {len(rows)} righe",
                            status_code=303)


# ---------- Concept creativi ----------

def _concept_rows(source: CsvSource) -> list[dict]:
    """Annunci con spesa delle campagne Meta a conversione, con il concept attuale o proposto."""
    campaigns = {c["campaign_id"]: c for c in _safe(source, "meta_campaigns")}
    current = {c["ad_id"]: c for c in _safe(source, "creative_concepts")}
    ads: dict[str, dict] = {}
    for r in _safe(source, "meta_ad_daily"):
        c = campaigns.get(r["campaign_id"])
        if c is not None and c["objective"] not in META_CONV_OBJECTIVES:
            continue
        ad = ads.setdefault(r["ad_id"], {"ad_id": r["ad_id"], "ad_name": r["ad_name"],
                                         "campaign": c["campaign_name"] if c else r["campaign_id"],
                                         "spend": 0.0, "last": r["date"]})
        ad["spend"] += r["spend"]
        ad["last"] = max(ad["last"], r["date"])
    for ad in ads.values():
        cur = current.get(ad["ad_id"])
        guess = ad["ad_name"].split(" - ")[0].strip()
        ad.update(concept=cur["concept"] if cur else guess,
                  angle=cur["angle"] if cur else "",
                  format=cur["format"] if cur else "",
                  confirmed=bool(cur and cur["confirmed"]), proposed=cur is None)
    return sorted(ads.values(), key=lambda a: (a["campaign"], a["concept"], a["ad_name"]))


@app.get("/c/{slug}/concetti", response_class=HTMLResponse)
def concepts_form(request: Request, slug: str):
    source = CsvSource(client_dir(slug))
    return page(request, "concepts.html", {
        "slug": slug, "client": client_label(slug), "ads": _concept_rows(source),
        "formats": ["statico", "video", "carosello", "catalogo"],
    })


@app.post("/c/{slug}/concetti")
async def concepts_save(request: Request, slug: str):
    folder = client_dir(slug)
    form = await request.form()
    confirmed = set(form.getlist("confirmed"))
    rows = []
    for ad_id, concept, angle, fmt in zip(form.getlist("ad_id"), form.getlist("concept"),
                                          form.getlist("angle"), form.getlist("format"),
                                          strict=True):
        if concept.strip():
            rows.append({"ad_id": ad_id, "concept": concept.strip(), "angle": angle.strip(),
                         "format": fmt.strip(), "confirmed": ad_id in confirmed})
    write_table(folder, "creative_concepts", rows)
    return RedirectResponse(f"/c/{slug}?msg=Concept salvati: {len(rows)} annunci",
                            status_code=303)


# ---------- Stato del tracciamento ----------

@app.get("/c/{slug}/tracciamento", response_class=HTMLResponse)
def tracking_form(request: Request, slug: str):
    source = CsvSource(client_dir(slug))
    current = {t["account_id"]: t for t in _safe(source, "tracking_status")}
    items = [{"a": a, "t": current.get(a["account_id"], {})} for a in source.read("accounts")]
    return page(request, "tracking.html", {
        "slug": slug, "client": client_label(slug), "items": items, "today": date.today(),
        "max_days": load_thresholds(slug)["segnali"].get("tracciamento_verifica_max_giorni"),
    })


@app.post("/c/{slug}/tracciamento")
async def tracking_save(request: Request, slug: str):
    folder = client_dir(slug)
    form = await request.form()
    rows = []
    for a in CsvSource(folder).read("accounts"):
        acc = a["account_id"]

        def val(name: str, acc: str = acc) -> str:
            return str(form.get(f"{acc}__{name}", "")).strip()

        row: dict = {"account_id": acc, "optimization_event": val("optimization_event"),
                     "verified_by": val("verified_by")}
        for k in TRACKING_BOOL:
            row[k] = {"si": True, "no": False}.get(val(k))
        for k in TRACKING_NUM:
            row[k] = float(val(k).replace(",", ".")) if val(k) else None
        for k in TRACKING_DATE:
            row[k] = date.fromisoformat(val(k)) if val(k) else None
        rows.append(row)
    write_table(folder, "tracking_status", rows)
    return RedirectResponse(f"/c/{slug}?msg=Stato del tracciamento salvato", status_code=303)


# ---------- Regole di lavoro ----------

@app.get("/regole", response_class=HTMLResponse)
def rules_page(request: Request):
    from copilota.rules import platform_rules

    regole = yaml.safe_load((CONFIG_DIR / "regole.yaml").read_text(encoding="utf-8"))
    return page(request, "rules.html", {"proposte": regole["proposte"],
                                        "azioni": regole["azioni"],
                                        "piattaforme": platform_rules(),
                                        "verifica_mesi": (regole.get("piattaforme") or {}).get(
                                            "verifica_ogni_mesi", 3)}, nav="regole")


# ---------- KPI dello specialist ----------

KPI_FIELDS = ["target_cpa", "cost_per_lead", "cost_per_qualified", "cost_per_contract",
              "leads_per_month", "monthly_budget"]


def _lines_in_data(source) -> list[tuple[str, str]]:
    """Coppie (piattaforma, linea) presenti nelle campagne del cliente."""
    from copilota.rules import line_of

    found = set()
    for r in _safe(source, "ga_campaign_daily"):
        found.add(("google", line_of(r["campaign_name"])))
    for c in _safe(source, "meta_campaigns"):
        found.add(("meta", line_of(c["campaign_name"])))
    return sorted(x for x in found if x[1] != "?")


@app.get("/c/{slug}/kpi", response_class=HTMLResponse)
def kpi_form(request: Request, slug: str):
    source = CsvSource(client_dir(slug))
    current = read_kpis(source)
    pairs = sorted(set(_lines_in_data(source)) | set(current))
    rows = [{"platform": p, "line": line, **(current.get((p, line)) or {})} for p, line in pairs]
    return page(request, "kpi.html", {"slug": slug, "client": client_label(slug), "rows": rows},
                nav="kpi")


@app.post("/c/{slug}/kpi")
async def kpi_save(request: Request, slug: str):
    folder = client_dir(slug)
    form = await request.form()
    rows = []
    for key in form.getlist("key"):
        platform, line = key.split("|", 1)

        def num(field: str, key: str = key) -> float | None:
            v = str(form.get(f"{key}__{field}", "")).strip().replace(",", ".")
            return float(v) if v else None

        values = {f: num(f) for f in KPI_FIELDS}
        if any(v is not None for v in values.values()):
            rows.append({"platform": platform, "line": line, **values})
    write_table(folder, "kpi", rows)
    return RedirectResponse(f"/c/{slug}?msg=KPI salvati: {len(rows)} linee", status_code=303)
