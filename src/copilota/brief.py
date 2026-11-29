"""Brief dell'advertiser → controllo → pipeline.

L'advertiser scrive cosa vorrebbe fare (data/<cliente>/briefs/<id>.yaml). Il Copilota lo
confronta con la scheda cliente, le regole di lavoro e lo stato degli account, e per ogni
richiesta dice: si fa così / si fa ma diversamente / non ora / sconsigliata, con il perché.
Poi propone la pipeline: passi in ordine, ognuno con chi lo esegue (Claude, Advertiser,
Specialist, Senior), chi decide, da cosa dipende, da quando si può fare e quando si verifica.
La pipeline si scrive nel registro solo quando qualcuno la conferma.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import yaml

from copilota import register
from copilota.campaigns import campaign_quality, read_kpis
from copilota.config import load_thresholds
from copilota.data import DataSource, Row
from copilota.rules import action, brief_rules, is_brand, line_of, proposals
from copilota.signals import Status, check_account

ESITO = {  # esito -> (etichetta, gravità per la grafica)
    "ok": ("Si fa così", "ok"),
    "modificata": ("Si fa, ma diversamente", "attenzione"),
    "non_ora": ("Non ora", "critico"),
    "sconsigliata": ("Sconsigliata", "critico"),
    "attenzione": ("Da sapere prima di partire", "attenzione"),
    "non_so": ("Il Copilota non sa giudicarla", "attenzione"),
}


@dataclass
class Outcome:
    esito: str
    titolo: str
    motivi: list[str]
    proposta: str = ""
    req: dict = field(default_factory=dict)

    @property
    def label(self) -> str:
        return ESITO[self.esito][0]

    @property
    def sev(self) -> str:
        return ESITO[self.esito][1]


def _safe(source: DataSource, table: str) -> list[Row]:
    try:
        return source.read(table)
    except FileNotFoundError:
        return []


def _eur(v: float | None) -> str:
    return "—" if v is None else f"{v:,.0f} €".replace(",", ".")


def label(b: dict) -> dict:
    """Etichetta del brief per «Da fare»: nome corto, tipo e, per le promo, la data di fine.

    tipo: promo (ha un periodo con una fine) | generale (strategia, nuovo obiettivo: nessuna
    fine). Se il brief non lo dice, è promo quando il periodo ha una fine.
    etichetta: nome corto; se manca, il titolo fino ai due punti.
    """
    per = b.get("periodo") or {}
    kind = b.get("tipo") or ("promo" if per.get("al") else "generale")
    text = (b.get("etichetta") or str(b.get("titolo") or "").split(":")[0].strip()
            or b["id"])
    until = (date.fromisoformat(str(per["al"])) if kind == "promo" and per.get("al")
             else None)
    return {"id": b["id"], "text": text, "kind": kind, "until": until}


def load(folder: Path) -> list[dict]:
    d = Path(folder) / "briefs"
    if not d.exists():
        return []
    return [yaml.safe_load(f.read_text(encoding="utf-8")) for f in sorted(d.glob("*.yaml"))]


class _Ctx:
    """Lo stato del cliente che serve per controllare un brief."""

    def __init__(self, source: DataSource, today: date):
        self.today = today
        self.accounts = source.read("accounts")
        self.by_platform = {a["platform"]: a for a in self.accounts}
        self.th = load_thresholds(self.accounts[0]["client"])
        self.snap = _safe(source, "campaign_snapshot")
        self.kpis = read_kpis(source)
        self.log = _safe(source, "change_log")
        self.blocks = register.dont_touch(self.log, today)
        self.learning = [s for s in _safe(source, "object_status") if s["learning"]]
        self.checks = {a["account_id"]: check_account(source, a, self.th) for a in self.accounts}
        self.quality: dict[str, Row] = {}
        for a in self.accounts:
            q = campaign_quality(source, a)
            for r in (q or {}).get("rows", []):
                self.quality[r["campaign_id"]] = {**r, "platform": a["platform"]}

    def block_of(self, campaign_id: str, pipeline: str = "") -> Row | None:
        return next((b for b in self.blocks if campaign_id in b["campaign_id"].split("|")
                     and b.get("pipeline") != pipeline), None)

    def same_kind(self, platform: str, line: str, ctype: str) -> list[Row]:
        """Campagne attive della stessa piattaforma, linea e tipo (niente brand)."""
        return [s for s in self.snap if s["platform"] == platform and s["campaign_type"] == ctype
                and line_of(s["campaign_name"]) == line and not is_brand(s["campaign_name"])
                and s["spend"] > 0]

    def snap_by_name(self, name: str) -> Row | None:
        return next((s for s in self.snap if s["campaign_name"].strip() == name.strip()), None)

    def q(self, campaign_id: str) -> Row | None:
        r = self.quality.get(campaign_id)
        return r if r and r["leads"] >= self.th["campagne"]["lead_min"] else None


class _Steps:
    """Costruisce i passi della pipeline come voci del registro."""

    def __init__(self, brief: dict, ctx: _Ctx):
        self.brief, self.ctx, self.items = brief, ctx, []

    def add(self, key: str, *, title: str, why: str, executor: str, decides: str,
            kind: str = "modifica", platform: str = "", campaigns: list[Row] | None = None,
            expected: str = "", depends: list[str] | None = None, start: date | None = None,
            check_after_days: int | None = None, until: date | None = None,
            prepared: bool = False) -> str:
        campaigns = campaigns or []
        acc = self.ctx.by_platform.get(platform, self.ctx.accounts[0])
        n = len(self.items) + 1
        sid = f"{self.brief['id']}-{n:02d}"
        self.items.append({
            "key": key, "id": sid, "created": self.ctx.today, "account_id": acc["account_id"],
            "platform": platform or acc["platform"],
            "campaign_id": "|".join(c["campaign_id"] for c in campaigns),
            "campaign_name": " + ".join(c["campaign_name"].split("|")[-1].strip()
                                        for c in campaigns) or "Tutta la promo",
            "kind": kind, "title": title, "why": why, "expected": expected,
            "decides": decides, "status": "applicata" if prepared else "proposta",
            "decided": self.ctx.today if prepared else None,
            "applied": self.ctx.today if prepared else None,
            "check_after_days": check_after_days, "until": until,
            "baseline": ("[" + ",".join(register.baseline_from_snapshot(c) for c in campaigns
                                        if "date_from" in c) + "]") if campaigns else "",
            "result": "", "note": "Preparato da Claude: vedi i materiali nel brief." if prepared
            else "", "pipeline": self.brief["id"], "step": n,
            "depends": "|".join(self.id_of(d) for d in depends or [] if self.id_of(d)),
            "executor": executor, "start": start,
        })
        return key

    def id_of(self, key: str) -> str:
        return next((s["id"] for s in self.items if s["key"] == key), "")


def check(source: DataSource, brief: dict, today: date) -> dict:
    ctx = _Ctx(source, today)
    steps = _Steps(brief, ctx)
    R = brief_rules()  # regole.yaml → brief: esiti, campagne ospiti, passi, giorni
    RQ = R["richieste"]
    learn = R["apprendimento_campagna_nuova_giorni"]
    line = brief["linea"]
    lab = label(brief)
    promo = lab["kind"] == "promo"
    name = lab["text"]  # es. "Black Friday": entra nei titoli dei passi
    per = brief.get("periodo") or {}
    # un brief generale non ha una fine; se non dice da quando, si parte da oggi
    start = date.fromisoformat(str(per["dal"])) if per.get("dal") else today
    end = lab["until"] if promo else None
    if promo and end is None:
        raise ValueError("Un brief promo ha bisogno di periodo.al")
    platforms = sorted({r["piattaforma"] for r in brief.get("richieste", [])})
    prereq: list[Outcome] = []
    mat = brief.get("materiali_claude") or {}

    # ---------- Prima di partire ----------
    missing = [p for p in platforms if (p, line) not in ctx.kpis]
    if missing:
        prereq.append(Outcome("attenzione", f"Mancano i KPI {line} dello specialist",
                              [("Senza KPI a fine promo non si può dire se è andata bene: "
                                if promo else "Senza KPI non si può dire se il lavoro funziona: ")
                               + "si vedrebbero solo i lead, non quanto costano quelli buoni."],
                              "Primo passo: lo specialist fissa costo per lead in trattativa e "
                              "per contratto."))
        steps.add("kpi", title=f"Fissa i KPI {line} per "
                  f"{' e '.join({'google': 'Google', 'meta': 'Meta'}[m] for m in missing)}",
                  why=("Servono per giudicare la promo e le campagne a fine periodo." if promo
                       else "Servono per giudicare le campagne e il risultato del brief."),
                  executor="Specialist", decides="Specialist", kind="decisione",
                  platform=missing[0])
    for a in ctx.accounts:
        if a["platform"] not in platforms:
            continue
        for c in ctx.checks[a["account_id"]]:
            if c.status is Status.RED and c.blocking:
                prereq.append(Outcome("non_ora", f"{a['name']} è bloccato", [c.detail],
                                      "Finché il ticket non è chiuso, niente "
                                      + ("promo" if promo else "modifiche") + " qui."))
            elif c.status is Status.RED and c.name == "Conversione di ottimizzazione":
                prereq.append(Outcome(
                    "attenzione", f"{a['name']}: la piattaforma non sa quali lead sono buoni",
                    [c.detail, ("Durante la promo il volume sale: senza questo segnale "
                                "l'algoritmo cerca più lead qualsiasi, non più clienti."
                                if promo else "Senza questo segnale ogni modifica alle "
                                "campagne ottimizza verso lead qualsiasi, non verso clienti.")],
                    "Il ticket è già in «Da fare»: "
                    + ("va mandato oggi, la promo non lo aspetta." if promo
                       else "va mandato prima di tutto il resto.")))
    if promo:
        days = (start - today).days
        length = (end - start).days + 1
        prereq.append(Outcome(
            "attenzione", (f"Mancano {days} giorni all'inizio" if days > 0
                           else "La promo parte oggi" if days == 0
                           else f"La promo è iniziata il {start:%d/%m}"),
            [f"La promo va dal {start:%d/%m} al {end:%d/%m} ({length} giorni). "
             f"Una campagna nuova impara in circa {learn} giorni"
             + (": metà promo passerebbe a imparare." if length <= R["promo_breve_giorni"]
                else "."),
             "I testi si preparano prima dei materiali del cliente, con i segnaposto."],
            "Si lavora sulle campagne che hanno già i dati."))

    prep_google = steps.add(
        "prep_google", title=(mat.get("google") or {}).get("titolo", f"Testi {name} per "
                                                                    "Google"),
        why="Testi pronti prima dell'offerta, con i segnaposto da completare.",
        executor="Claude", decides="Advertiser", kind="preparazione", platform="google",
        prepared=bool(mat.get("google"))) if "google" in platforms else None
    prep_meta = steps.add(
        "prep_meta", title=(mat.get("meta") or {}).get("titolo", "Brief creativo per Meta"),
        why="Tre messaggi e due formati, da passare a chi fa le creatività.",
        executor="Claude", decides="Advertiser", kind="preparazione", platform="meta",
        prepared=bool(mat.get("meta"))) if "meta" in platforms else None

    # ---------- Le richieste ----------
    results: list[Outcome] = []
    step_pct = action("budget_giornaliero")["variazione_max_pct"]
    lost_min = ctx.th["selezione"]["quota_persa_budget_min_pct"]
    promo_campaigns: list[Row] = []
    budget_mod = None
    for r in brief.get("richieste", []):
        p = r["piattaforma"]
        kind = f"{r['tipo']}_{p}" if r["tipo"] == "nuova_campagna" else r["tipo"]
        rq = RQ.get(kind)
        if rq is None:  # tipo senza regola: lo si dice, non si ignora
            u = R["sconosciuta"]
            what = r.get("cosa") or r["tipo"]
            results.append(Outcome(u["esito"], what,
                                   [u["testo"], f"Tipo di richiesta: «{r['tipo']}» su {p}."],
                                   f"Decide: {u['decide']}.", r))
            steps.add(f"unknown_{len(results)}", title=f"Valuta la richiesta del brief: «{what}»",
                      why=u["testo"], executor=u["decide"], decides=u["decide"],
                      kind="decisione", platform=p)
            continue
        if kind == "nuova_campagna_google":
            same = sorted(ctx.same_kind("google", line, r["campagna_tipo"]),
                          key=lambda s: -s["spend"])
            if not same:
                results.append(Outcome(rq["se_non_esiste"], r["cosa"],
                                       ["Non c'è una campagna simile."], req=r))
                continue
            word = rq["campagna_ospite"]["nome_contiene"]
            host = next((s for s in same if word in s["campaign_name"].lower()), same[0])
            block = ctx.block_of(host["campaign_id"], brief["id"])
            why = [f"Ci sono già {len(same)} PMax {line} attive: "
                   + ", ".join(f"«{s['campaign_name'].split('|')[-1]}»" for s in same)
                   + ". Un'altra si dividerebbe gli stessi dati e le stesse ricerche "
                   "(regola: consolidare, non frazionare).",
                   f"Una PMax nuova impara per circa {learn} giorni"
                   + (f": con {(end - start).days + 1} giorni di promo, buona parte se ne va "
                      "così." if promo else ", ripartendo da zero.")]
            hname = host["campaign_name"].split("|")[-1]
            proposta = f"Un asset group «{name}» dentro «{hname}», che ha già i dati."
            if block:
                why.append(f"Ma «{host['campaign_name'].split('|')[-1]}» è da non toccare fino "
                           f"al {block['until']:%d/%m}: {block['why']}")
                proposta += " Durante il blocco serve l'ok del senior" + (
                    "; se dice no, su Google la promo passa dalla Search." if promo else ".")
                d = steps.add("pmax_ok", title=f"Eccezione al blocco: asset group {name} "
                              f"in «{host['campaign_name'].split('|')[-1]}»?",
                              why=why[-1] + " Un asset group nuovo è una modifica.",
                              expected="Sì: l'offerta entra nella PMax che ha già i dati. No: "
                              "si resta sulla Search.",
                              executor=rq["se_ospite_bloccata"]["decide"],
                              decides=rq["se_ospite_bloccata"]["decide"],
                              kind=rq["se_ospite_bloccata"]["kind"],
                              platform="google", campaigns=[host])
                deps = [d, prep_google]
            else:
                deps = [prep_google]
            steps.add("pmax_ag", title=f"Aggiungi l'asset group {name} in "
                      f"«{host['campaign_name'].split('|')[-1]}»",
                      why="Testi e immagini dal passo di Claude, offerta dal cliente.",
                      expected="Più impressioni sulle ricerche di offerta, nella campagna che "
                      "ha già i dati.", executor="Advertiser", decides="Advertiser",
                      platform="google", campaigns=[host], depends=deps, start=start,
                      check_after_days=rq["verifica_dopo_giorni"])
            promo_campaigns.append(host)
            results.append(Outcome(rq["se_esiste_simile"], r["cosa"], why, proposta, r))

        elif kind == "budget_su":
            s = ctx.snap_by_name(r["campagna"])
            if s is None:
                results.append(Outcome("non_ora", r["cosa"], ["Campagna non trovata nella "
                                       "fotografia."], req=r))
                continue
            cname = s["campaign_name"].split("|")[-1]
            cur, asked = s["budget_daily"] or 0, r["euro_al_giorno"]
            step_eur = round(cur * step_pct / 100)
            q = ctx.q(s["campaign_id"])
            why = [f"Oggi {_eur(cur)} al giorno; perde il {s['lost_is_budget_pct']:.0f}% delle "
                   "impressioni per budget" + (" (sopra la soglia: c'è spazio)."
                                               if (s["lost_is_budget_pct"] or 0) >= lost_min
                                               else ".")]
            if q:
                why.append(f"Dal CRM costa {_eur(q['cost_per_qualified'])} per lead in "
                           f"trattativa: tra le migliori dell'account.")
            if asked > step_eur:
                why.append(f"+{_eur(asked)} al giorno è +{asked / cur * 100:.0f}%: la regola "
                           f"è al massimo +{step_pct}% per volta, poi si guarda il risultato.")
            why.append(f"Il budget lo decide: {rq['decide']}.")
            dec = steps.add(
                "budget", title=f"Budget {name}: «{cname}» da {_eur(cur)} a "
                f"{_eur(cur + step_eur)} al giorno (+{step_pct}%)",
                why=" ".join(why), expected=f"Circa +{step_pct}% di conversioni se il costo "
                "resta uguale. Il resto del budget extra si decide dopo i primi giorni.",
                executor=rq["decide"], decides=rq["decide"], kind="decisione",
                platform=p, campaigns=[s])
            budget_mod = steps.add(
                "budget_set", title=f"Porta «{cname}» a {_eur(cur + step_eur)} al giorno",
                why="Decisione dello specialist.", executor="Advertiser",
                decides="Advertiser", platform=p, campaigns=[s], depends=[dec], start=start,
                check_after_days=rq["verifica_dopo_giorni"])
            if prep_google and promo:
                steps.add("promo_ext", title=f"Aggiungi l'estensione promozione {name} a "
                          f"«{cname}»", why="Testo dal passo di Claude; date "
                          f"{start:%d/%m}–{end:%d/%m}.",
                          executor="Advertiser", decides="Advertiser", platform=p,
                          campaigns=[s], depends=[prep_google], start=start)
            steps.add("budget_check", title=f"Primi giorni di «{cname}»: secondo passo di "
                      f"budget?", why=f"Se il costo per conversione regge, altro "
                      f"+{step_pct}% ({_eur(cur + 2 * step_eur)} al giorno); se sale, si resta.",
                      executor=rq["decide"], decides=rq["decide"], kind="verifica",
                      platform=p, campaigns=[s], depends=[budget_mod],
                      start=start + timedelta(days=rq["secondo_passo_dopo_giorni"]))
            promo_campaigns.append(s)
            results.append(Outcome(
                rq["oltre_il_passo"] if asked > step_eur else rq["entro_il_passo"], r["cosa"],
                why,
                f"+{step_pct}% dal {start:%d/%m} ({_eur(cur)} → {_eur(cur + step_eur)}), "
                "poi si decide sul risultato.", r))

        elif kind == "nuova_campagna_meta":
            leads = [s for s in ctx.snap if s["platform"] == "meta"
                     and s["campaign_type"] == r["campagna_tipo"]
                     and line_of(s["campaign_name"]) == line and s["spend"] > 0]
            judged = sorted((s for s in leads if ctx.q(s["campaign_id"])),
                            key=lambda s: ctx.q(s["campaign_id"])["cost_per_qualified"])
            best = judged[0] if judged else (leads[0] if leads else None)
            if best is None:
                results.append(Outcome(rq["se_non_esiste"], r["cosa"],
                                       ["Non c'è una campagna lead simile."], req=r))
                continue
            why = [f"Ci sono già {len(leads)} campagne lead {line}: una nuova parte da zero e "
                   f"impara per circa {learn} giorni" + (", metà promo." if promo else ".")]
            for s in judged:
                qq = ctx.q(s["campaign_id"])
                why.append(f"«{s['campaign_name'].split('|')[-1].strip()}»: "
                           f"{_eur(qq['cost_per_qualified'])} per lead in trattativa.")
            learning = [x for x in ctx.learning if any(
                x["campaign_id"] == s["campaign_id"] for s in leads)]
            if learning:
                why.append("Ad set in apprendimento, da non toccare: "
                           + ", ".join(f"«{x['object_name']}»" for x in learning) + ".")
            why.append(f"Dove mettere il budget extra lo decide: {rq['budget_decide']}.")
            bname = best["campaign_name"].split("|")[-1].strip()
            steps.add("meta_ads", title=f"Carica le creatività {name} in «{bname}»",
                      why="Nella campagna lead che rende di più, senza aprirne una nuova.",
                      expected=("Lead dalla promo da subito" if promo else "Lead dalle "
                                "creatività nuove") + ", senza ripartire da zero.",
                      executor="Advertiser", decides="Advertiser", platform="meta",
                      campaigns=[best], depends=[prep_meta] if prep_meta else [],
                      start=start, check_after_days=rq["verifica_dopo_giorni"])
            extra = (brief.get("budget_extra") or {}).get("meta")
            what = "della promo" if promo else f"di «{name}»"
            steps.add("meta_budget", title=f"Budget Meta {what}"
                      + (f" ({_eur(extra)})" if extra else "") + ": quanto e su quale campagna",
                      why=" ".join(why[1:]), executor=rq["budget_decide"],
                      decides=rq["budget_decide"],
                      kind="decisione", platform="meta", campaigns=judged or [best])
            promo_campaigns.append(best)
            results.append(Outcome(rq["se_esiste_simile"], r["cosa"], why,
                                   f"Niente campagna nuova: creatività {name} in «{bname}»"
                                   ", con tre messaggi e due formati.", r))

        elif kind == "riattiva":
            rule = proposals()[rq["regola"]]
            lead = next((s for s in ctx.snap if s["platform"] == p
                         and s["campaign_name"].strip().endswith("| LEAD")), None)
            qq = ctx.q(lead["campaign_id"]) if lead else None
            why = [f"Riattivare lo decide il senior ({rule['perche'].rstrip('.')})."]
            if qq:
                why.append(f"Portava volume, ma la sua campagna «LEAD» costa "
                           f"{_eur(qq['cost_per_qualified'])} per lead in trattativa: "
                           f"{rule['se_qualita_bassa'].rstrip('.')}.")
            why.append(("Per la promo il" if promo else "Il") + " volume arriva meglio dalle "
                       "creatività nuove nella campagna che rende di più.")
            steps.add("reactivate", title=f"Riattivare «{r['oggetto']}»? Il Copilota consiglia "
                      "di no", why=" ".join(why), executor=rq["decide"], decides=rq["decide"],
                      kind="decisione", platform=p, campaigns=[lead] if lead else [])
            results.append(Outcome(rq["esito"], r["cosa"], why,
                                   "Decide il senior. Consiglio: lasciarlo spento.", r))

    # ---------- Durante e dopo ----------
    # Il blocco, il ritorno al budget di partenza e il risultato a fine periodo esistono solo
    # per le promo: un brief generale non finisce, si guarda il risultato dopo un mese.
    if promo and promo_campaigns:
        steps.add("freeze", title="Durante la promo: niente cambi di struttura, target o "
                  "offerte", why="Ogni modifica a metà promo rende illeggibile il risultato.",
                  executor="", decides="Regola", kind="da_non_toccare",
                  campaigns=promo_campaigns, start=start, until=end)
    if promo and budget_mod:
        steps.add("budget_back", title="Fine promo: budget di partenza e via l'estensione "
                  "promozione", why="La promo finisce il " + f"{end:%d/%m}.",
                  executor="Advertiser", decides="Advertiser", platform="google",
                  campaigns=[ctx.snap_by_name(r["campagna"]) for r in brief["richieste"]
                             if r["tipo"] == "budget_su"],
                  depends=[budget_mod], start=end + timedelta(days=1))
    ripe = ctx.th["segnali"]["qualita_giorni_maturazione"]
    if promo:
        mature = end + timedelta(days=ripe)
        title = "Risultato della promo dal CRM: lead in trattativa e contratti"
        why = (f"I lead dal {start:%d/%m} al {end:%d/%m} hanno bisogno di {ripe} giorni per "
               "essere lavorati.")
    else:
        mature = start + timedelta(days=R["risultato_brief_generale_dopo_giorni"] + ripe)
        title = f"Risultato di «{name}» dal CRM: lead in trattativa e contratti"
        why = (f"Il primo mese di lavoro, dal {start:%d/%m}, più {ripe} giorni perché i lead "
               "vengano lavorati.")
    steps.add("result", title=title, why=why,
              expected="Costo per lead in trattativa e per contratto contro i KPI.",
              executor="Specialist", decides="Specialist", kind="verifica",
              depends=[k for k in ("kpi",) if steps.id_of(k)], start=mature)

    counts = {k: sum(o.esito == k for o in results) for k in ESITO}
    parts = [(counts["ok"], "si fa così", "si fanno così"),
             (counts["modificata"], "si fa diversamente", "si fanno diversamente"),
             (counts["non_ora"], "non ora", "non ora"),
             (counts["sconsigliata"], "è sconsigliata", "sono sconsigliate"),
             (counts["non_so"], "da far valutare allo specialist",
              "da far valutare allo specialist")]
    summary = (f"{len(results)} richieste: "
               + ", ".join(f"{n} {one if n == 1 else many}" for n, one, many in parts if n)
               + ".")
    for s in steps.items:
        s.pop("key")
    return {"prereq": prereq, "results": results, "steps": steps.items, "summary": summary,
            "start": start, "end": end, "kind": lab["kind"]}


def create_pipeline(folder: Path, steps: list[Row]) -> int:
    """Scrive i passi nel registro. Se la pipeline c'è già, non fa niente."""
    log = register.read(folder)
    ids = {e["id"] for e in log}
    new = [s for s in steps if s["id"] not in ids]
    if new:
        from copilota.data import write_table
        write_table(folder, "change_log", log + new)
    return len(new)
