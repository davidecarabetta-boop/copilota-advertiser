# ruff: noqa: E501  (righe di testo del documento: più leggibili intere)
"""Genera docs/regole.md: tutte le regole del Copilota, con il loro nome e come funzionano.

Le regole stanno in config/regole.yaml, config/soglie.yaml e config/diagnosi.yaml: questo
script le legge e le scrive in un documento leggibile, senza copiarne i valori a mano.
Quando una regola o una soglia cambia, si rilancia:

    .venv/Scripts/python.exe scripts/regole_doc.py
"""

import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config"
OUT = ROOT / "docs" / "regole.md"

LIVELLO = {"puoi_farlo": "Puoi farlo (advertiser)", "decide_specialist": "Decide lo specialist",
           "serve_senior": "Serve il senior", "vietato": "Vietato"}
PIATTAFORMA = {"google": "Google Ads", "meta": "Meta"}


def load(name: str) -> dict:
    return yaml.safe_load((CONFIG / name).read_text(encoding="utf-8"))


def cell(v) -> str:
    return str(v).replace("|", "/").replace("\n", " ").strip() if v is not None else "—"


def main() -> None:
    r, s, d = load("regole.yaml"), load("soglie.yaml"), load("diagnosi.yaml")
    seg, vol, cs, cd = s["segnali"], s["volume"], s["creativita_semaforo"], s["creativita_diversita"]
    out: list[str] = []
    w = out.append

    w("# Le regole del Copilota")
    w("")
    w(f"*Generato da `scripts/regole_doc.py` il {date.today():%d/%m/%Y} da `config/regole.yaml`, "
      "`config/soglie.yaml` e `config/diagnosi.yaml`. Non modificarlo a mano: si cambiano quei "
      "file e si rigenera.*")
    w("")
    w("I numeri sono valori di partenza da calibrare sui clienti pilota, salvo i vincoli "
      "ufficiali delle piattaforme (sezione 6). Le soglie si possono cambiare per cliente in "
      "`config/clienti/<cliente>.yaml`.")
    w("")
    w("**Come si legge:** il Copilota prima controlla i **segnali** (sezione 2). Se sono rotti, "
      "l'unica cosa da fare è il ticket. Poi applica le **regole di proposta** (sezione 4): "
      "propone un'attività solo se tutte le condizioni sono vere e nessuna esclusione vale. "
      "Ogni attività ha un **livello** (sezione 3): chi può farla o chi decide. I **guardrail** "
      "(sezione 1) valgono sempre.")
    w("")

    # 1. guardrail
    w("## 1. Guardrail: valgono sempre")
    w("")
    g = r["guardrail"]
    testi = {
        "blocco_se_segnali_rossi": "Con i dati rotti (segnale rosso bloccante) l'unica azione ammessa è aprire un ticket al team analytics.",
        "blocco_se_in_apprendimento": "Nessuna modifica a campagne o ad set in apprendimento. Eccezione: pausa d'emergenza approvata dal senior.",
        "blocco_se_in_test": "Nessuna modifica agli oggetti coinvolti in un test in corso.",
        "blocco_chiusura_anticipata_test": "Un test non si chiude prima della fine prevista.",
        "valori_liberi_specialist": "Lo specialist conferma o scarta le proposte: non digita valori suoi.",
        "anteprima_obbligatoria": "Prima di ogni modifica si vede il confronto prima / dopo.",
        "conferma_doppia_reset_apprendimento_meta": "Su Meta, se la modifica può far ripartire l'apprendimento, serve una seconda conferma.",
        "annulla_entro_giorni": "Ogni modifica si può annullare entro {v} giorni.",
        "max_modifiche_per_account_al_giorno": "Al massimo {v} modifiche per account al giorno.",
        "linee_guida_brand_vincolanti": "Le linee guida del brand del cliente sono vincoli, non suggerimenti.",
    }
    if isinstance(g.get("segnali_rossi"), dict):
        sr = g["segnali_rossi"]
        testi["segnali_rossi"] = (
            "Con un rosso si apre sempre il ticket. Bloccate: " + ", ".join(f"`{a}`" for a in sr.get("bloccate", []))
            + ". Ammesse: " + ", ".join(f"`{a}`" for a in sr.get("ammesse", []))
            + f". Riattivare un oggetto spento: `{sr.get('riattivazione')}`. *Scritta, non ancora letta dal codice.*")
    if isinstance(g.get("senza_qualita_crm"), dict):
        testi["senza_qualita_crm"] = (
            f"Senza dati CRM collegati: riattivare un oggetto è `{g['senza_qualita_crm'].get('riattivazione')}`"
            " e ogni attività avvisa che la qualità dei lead non è verificata.")
    w("| Nome | Come funziona |")
    w("|---|---|")
    for k, v in g.items():
        if v is False and k != "valori_liberi_specialist":
            continue
        w(f"| `{k}` | {testi[k].format(v=v) if k in testi and '{v}' in testi[k] else testi.get(k, str(v))} |")
    w("")

    # 2. segnali
    w("## 2. Segnali (il cancello)")
    w("")
    w("Controlli su ogni account. **Rosso bloccante** = l'unica attività è il ticket; gli altri "
      "rossi e i gialli diventano attività o avvisi.")
    w("")
    w("| Nome | Piattaforma | Come funziona |")
    w("|---|---|---|")
    rows = [
        ("Dati presenti", "Entrambe", "Senza dati dell'account non si giudica niente."),
        ("Stato del tracciamento", "Entrambe", "Lo stato inserito a mano (pagina Tracciamento). Se manca, i controlli che ne dipendono restano «da verificare»."),
        ("Enhanced Conversions", "Google Ads", "Attive = verde. Non attive = giallo: Google vede meno conversioni di quelle reali."),
        ("CAPI", "Meta", f"Attiva e con copertura almeno {seg['copertura_capi_min_pct']}% = verde, altrimenti giallo o rosso."),
        ("Consent Mode v2", "Google Ads", f"Assente = rosso bloccante. Consenso sceso di oltre {seg['calo_consenso_alert_punti']} punti = giallo."),
        ("Conversione principale / di ottimizzazione", "Entrambe", f"Si deve ottimizzare su lead buoni, non su conversioni qualsiasi. Nella lead gen, senza qualità dal CRM = rosso. Caricamento della qualità fermo da più di {seg['crm_max_giorni_senza_caricamento']} giorni = rosso."),
        ("Conversioni non-lead", "Entrambe", f"Quota di conversioni contate che non sono lead: oltre {seg['quota_conversioni_non_lead_giallo_pct']}% giallo, oltre {seg['quota_conversioni_non_lead_rosso_pct']}% rosso."),
        ("Campagne a conversione", "Entrambe", "Quali campagne ottimizzano sulle conversioni: le altre (traffico, copertura) non si giudicano sulle conversioni."),
        ("Andamento conversioni", "Entrambe", f"Ultimi {seg['giorni_recenti']} giorni contro prima: calo oltre {seg['calo_conversioni_rosso_pct']}% = rosso. Zero conversioni ieri con spesa di almeno {seg['zero_conversioni_se_spesa_oltre_cpa_x']} CPA = rosso. Se un oggetto messo in pausa portava almeno il {seg['causa_quota_conversioni_min_pct']}% delle conversioni, la causa è quella e non il tracciamento."),
        ("Riconciliazione con CRM", "Entrambe", f"Conversioni della piattaforma contro il CRM negli ultimi {seg['finestra_riconciliazione_giorni']} giorni: scarto oltre {seg['scarto_max_piattaforma_vs_backend_pct']}% giallo, oltre {seg['scarto_rosso_piattaforma_vs_backend_pct']}% rosso, piattaforma almeno {seg['rapporto_rosso_piattaforma_su_backend']} volte il CRM = rosso (doppio conteggio)."),
        ("Qualità dei lead", "Entrambe", f"Contratti (o qualificati) sui lead, solo su lead maturi da {seg['qualita_giorni_maturazione']} giorni: ultimi {seg['qualita_finestra_giorni']} giorni contro i {seg['qualita_confronto_giorni']} prima, con almeno {seg['qualita_min_lead']} lead. Calo oltre {seg['calo_tasso_qualificati_rosso_pct']}% = rosso."),
        ("Caricamento offline vs CRM", "Entrambe", f"Qualificati nel CRM non caricati sulla piattaforma: oltre {seg['scarto_offline_vs_crm_giallo_pct']}% = giallo."),
        ("Customer Match / pubblico clienti", "Entrambe", f"Aggiornato da più di {seg['customer_match_max_giorni']} giorni = giallo."),
    ]
    g_cfg = vol.get("conversioni_min_mese", {})
    gmin = ", ".join(f"{k} {v}" for k, v in (g_cfg.get("google") or {}).items())
    rows.append(("Conversioni per campagna (volume)", "Entrambe",
                 f"Conversioni negli ultimi 30 giorni contro la soglia della strategia — Google: {gmin}; "
                 f"Meta: {g_cfg.get('meta', vol['conversioni_min_mese_per_campagna'])}; altrimenti "
                 f"{vol['conversioni_min_mese_per_campagna']}. Si giudica dopo almeno "
                 f"{vol['giorni_min_prima_di_giudicare']} giorni. Max conversioni/valore con un target vale come CPA/ROAS target. "
                 "Le campagne Brand non contano. «Si possono accorpare» compare solo se c'è un gruppo davvero accorpabile."))
    for n, p, t in rows:
        w(f"| {n} | {p} | {cell(t)} |")
    w("")

    # 3. azioni e livelli
    w("## 3. Azioni e chi decide")
    w("")
    w("Ogni modifica possibile, con il livello: l'**advertiser** esegue, lo **specialist** decide "
      "KPI, budget e target, il **senior** approva le modifiche delicate.")
    w("")
    w("| Nome | Livello | Piattaforme | Limiti |")
    w("|---|---|---|---|")
    for k, a in r["azioni"].items():
        lim = []
        if a.get("variazione_max_pct"):
            lim.append(f"±{a['variazione_max_pct']}% per volta")
        if a.get("raffreddamento_giorni"):
            lim.append(f"poi {a['raffreddamento_giorni']} giorni di attesa")
        if a.get("oltre_limite"):
            lim.append(f"oltre: {LIVELLO.get(a['oltre_limite'], a['oltre_limite'])}")
        if a.get("richiede"):
            lim.append(f"richiede {a['richiede'].replace('_', ' ')}")
        for x in ("limiti", "note"):
            if a.get(x):
                lim.append(a[x])
        plat = ", ".join(PIATTAFORMA.get(p, p) for p in a.get("piattaforme") or []) or "—"
        w(f"| `{k}` | {LIVELLO.get(a['livello'], a['livello'])} | {plat} | {cell('; '.join(lim)) if lim else '—'} |")
    w("")

    # 4. proposte
    w("## 4. Regole di proposta")
    w("")
    w("Le attività che il Copilota propone da solo. Si propone solo se **tutte** le condizioni "
      "sono vere e **nessuna** esclusione vale; nella scheda, «Perché te lo propongo» le mostra.")
    w("")
    for k, p in r["proposte"].items():
        a = r["azioni"].get(p.get("azione")) if p.get("azione") else None
        livello = p.get("livello") or (a["livello"] if a else "puoi_farlo")  # la proposta può alzarlo
        liv = LIVELLO.get(livello, livello)
        w(f"### `{k}` — {p['titolo']}")
        w("")
        w(f"**Livello:** {liv} · **Stato:** {p.get('stato', '—')}")
        w("")
        w(cell(p["perche"]))
        w("")
        if p.get("dati_necessari"):
            w("**Non scatta ancora. Serve:** " + "; ".join(p["dati_necessari"]) + ".")
            w("")
            w(f"**Intanto, in chat:** {cell(p['chiedi_in_chat'])}")
            w("")
        if p.get("proponi_se"):
            w("**Si propone solo se:**")
            for c in p["proponi_se"]:
                w(f"- {c['testo']}")
            w("")
        if p.get("non_proporre_se"):
            w("**Non si propone se:**")
            for c in p["non_proporre_se"]:
                src = f" *(indicazione {c['piattaforma'].split('.')[0].replace('meta', 'Meta').replace('google', 'Google Ads')})*" if c.get("piattaforma") else ""
                w(f"- {c['testo']}{src}")
            w("")
        if p.get("procedura"):
            w("**Come si fa:**")
            for i, x in enumerate(p["procedura"], 1):
                w(f"{i}. {x}")
            w("")
        if p.get("verifica"):
            v = p["verifica"]
            w(f"**Verifica:** dopo {v.get('dopo_giorni')} giorni — {v.get('cosa')}")
            w("")

    # 5. creatività
    w("## 5. Creatività (Meta)")
    w("")
    w("Ogni concept è confrontato con i suoi primi 7 giorni, non con una soglia fissa.")
    w("")
    w("| Nome | Come funziona |")
    w("|---|---|")
    w(f"| Troppo presto | Attivo da meno di {cs['troppo_presto']['giorni_attivo_max']} giorni o ad set in apprendimento: non si giudica. |")
    w(f"| Prepara il cambio | CTR giù del {cs['prepara_cambio']['ctr_calo_dal_picco_pct']}% dal picco, frequenza a 7 giorni in salita (o oltre {cs['frequenza_max_7g']}), copertura nuova in calo. |")
    w(f"| In ritardo | CTR giù del {cs['in_ritardo']['ctr_calo_dal_picco_pct']}% o più, CPM in salita, CPA oltre il target del {cs['in_ritardo']['cpa_oltre_target_pct']}% per {cs['in_ritardo']['giorni_consecutivi']} giorni di fila. |")
    w(f"| Dati insufficienti | Meno di {cs['impressioni_min_finestra']} impressioni nella finestra: il CTR è troppo rumoroso. |")
    w(f"| «In salita» | Ultimi 7 giorni oltre il {cs['salita_pct']}% sopra il periodo di confronto. |")
    w(f"| Nota | {cs['nota']} |")
    w(f"| Diversità | Per campagna almeno {cd['concept_min_per_campagna']} concept, {cd['angoli_min_per_campagna']} angoli e {cd['formati_min_per_campagna']} formati; nessun concept sopra il {cd['quota_spesa_max_singolo_concept_pct']}% della spesa. |")
    w("")

    # 6. piattaforme
    pf = r.get("piattaforme") or {}
    w("## 6. Vincoli tecnici ufficiali delle piattaforme")
    w("")
    w(f"Dalla documentazione ufficiale, con link e data di verifica; si ricontrollano ogni "
      f"{pf.get('verifica_ogni_mesi', 3)} mesi. **Bloccante** = i controlli automatici fermano la "
      "modifica (dalla fase 08; oggi l'oggetto va tra i «Non toccare» e non viene proposto).")
    w("")
    for plat in ("google", "meta"):
        w(f"### {PIATTAFORMA[plat]}")
        w("")
        for k, x in (pf.get(plat) or {}).items():
            w(f"**`{plat}.{k}` — {x['titolo']}**{' · bloccante' if x.get('bloccante') else ''}")
            w("")
            w(f"- **Regola:** {cell(x['regola'])}")
            w(f"- **Nel Copilota:** {cell(x['copilota'])}")
            w(f"- **Fonte:** {x['fonte']} · verificata il {x['verificata']:%d/%m/%Y}")
            w("")

    # 7. campagne, selezione, esito, registro
    sel, cam, es, rg = s["selezione"], s["campagne"], s["esito"], s["registro"]
    w("## 7. Campagne, esito e registro")
    w("")
    w("| Nome | Come funziona |")
    w("|---|---|")
    w(f"| Campagna fuori KPI | Supera un KPI di costo dello specialist di oltre il {cam['tolleranza_kpi_pct']}%, con almeno {cam['lead_min']} lead e almeno il {cam['quota_spesa_min_pct']}% della spesa della piattaforma. |")
    w(f"| Volume sotto KPI | Lead del mese sotto il volume richiesto di oltre il {cam['tolleranza_volume_pct']}%. |")
    w(f"| Campagne da guardare | Sotto target se il CPA supera il target di oltre il {sel['tolleranza_target_pct']}%; opportunità di scala se è in target e perde almeno il {sel['quota_persa_budget_min_pct']}% per budget; sotto {sel['spesa_min']} € di spesa non si guarda. |")
    w(f"| Esito di una modifica | Alla data di verifica: stessi giorni prima e dopo, campagna contro resto dell'account. Ha funzionato / peggiorato se la differenza supera il {es['variazione_min_pct']}%; nessun effetto sotto. Non giudicabile con meno di {es['conversioni_min_per_giudicare']} conversioni, meno del {es['giorni_dati_min_pct']}% dei giorni di dati o un'altra modifica sulla stessa campagna. |")
    w(f"| Attività scartata | Scartata da chi decide: esce da «Da fare» e torna dopo {rg['riproponi_scartate_dopo_giorni']} giorni, solo se è ancora vera. I ticket non si scartano. |")
    w("| Brief | Promo: blocco durante il periodo, budget a passi, ritorno al budget di partenza, risultato dal CRM a fine promo. Generale: niente blocco, risultato dopo il primo mese. Etichetta e tipo nel file del brief. |")
    w("")

    # 8. diagnosi
    w("## 8. Diagnosi per tipo di campagna")
    w("")
    w("Cosa si controlla quando una campagna è da guardare (`config/diagnosi.yaml`).")
    w("")
    w("- **Per tutte:** " + "; ".join(x["testo"] for x in d["comuni"]) + ".")
    for t, v in d["tipi"].items():
        w(f"- **{v.get('nome', t)}:** " + "; ".join(x["testo"] for x in v["verifiche"]) + ".")
    w("")

    # 8b. brief
    br = r.get("brief") or {}
    if br:
        w("## 8b. Come si giudicano le richieste dei brief")
        w("")
        w(f"Da `regole.yaml → brief` ({br.get('stato', '')}). Una campagna nuova impara per circa "
          f"{br['apprendimento_campagna_nuova_giorni']} giorni; una promo di "
          f"{br['promo_breve_giorni']} giorni o meno ne perderebbe metà. Un brief generale si "
          f"giudica dopo {br['risultato_brief_generale_dopo_giorni']} giorni più la maturazione "
          "del CRM.")
        w("")
        w("| Richiesta | Perché | Esito | Soluzione e chi decide |")
        w("|---|---|---|---|")
        for k, q in br["richieste"].items():
            esito = q.get("esito") or " / ".join(str(q[x]) for x in (
                "se_esiste_simile", "oltre_il_passo") if q.get(x))
            sol = q.get("soluzione") or ""
            who = q.get("decide") or q.get("budget_decide") or ""
            w(f"| `{k}` | {cell(q['perche'])} | {esito} | {sol}{' · ' if sol and who else ''}"
              f"{('decide: ' + who) if who else ''} |")
        u = br["sconosciuta"]
        w(f"| qualsiasi altro tipo | {u['testo']} | {u['esito']} | decide: {u['decide']} |")
        w("")

    # 9. non ancora attive
    w("## 9. Soglie previste, non ancora usate dal tool")
    w("")
    w("Sono già in `soglie.yaml` per le fasi successive, ma oggi nessun controllo le applica.")
    w("")
    used_pc = {"clic_min_per_giudicare", "campagne_min_per_mediana", "giorni_recenti",
               "giorni_confronto", "ctr_stabile_max_variazione_pct", "giorni_ritardo_conversioni",
               "conversioni_min_confronto", "campagne_max_nel_ticket", "ctr_alto_vs_mediana_pct",
               "conv_rate_basso_vs_mediana_pct", "calo_conv_rate_improvviso_pct"}
    s = {**s, "post_click": {k: v for k, v in s["post_click"].items() if k not in used_pc}}
    for grp, label in (("post_click", "Post-click (servono visite alla landing, velocità e device)"), ("test", "Test A/B e lift"),
                       ("misurazione", "Misurazione"), ("awareness", "Scala awareness"),
                       ("google", "Google (quote perse, target)")):
        vals = {k: v for k, v in (s.get(grp) or {}).items() if k != "nota"}
        w(f"- **{label}:** " + ", ".join(f"{k} = {v}" for k, v in vals.items()))
    w("")

    OUT.write_text("\n".join(out), encoding="utf-8", newline="\n")
    print(f"scritto {OUT.relative_to(ROOT)}", file=sys.stderr)


if __name__ == "__main__":
    main()
