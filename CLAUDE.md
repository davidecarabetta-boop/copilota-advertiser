# Copilota Advertiser

Tool interno SearchOn che dice agli advertiser **cosa fare, account per account**, su Google Ads e Meta Ads. Il target è un advertiser poco esperto: il tool non chiede analisi, dà istruzioni pronte e blocca le azioni pericolose.

Interfaccia: l'app locale in `src/copilota/web/` (avvio da `.claude/launch.json`). `docs/mockup.html` è la prima idea, superata dall'app: non va più seguito.

## Principio
Le piattaforme oggi fanno da sole targeting, offerte e posizionamenti (PMax, AI Max, Demand Gen, Advantage+). Il lavoro dell'advertiser è dare all'algoritmo:
1. **Segnali**: tracking corretto, obiettivo giusto (vendita con valore, lead qualificato), valore (margine), dati first-party, volume minimo.
2. **Creatività**: diversità reale di concept, formati e angoli. La creatività è il targeting.
3. **Vincoli**: target di offerta, esclusioni, brand, consolidamento.
4. **Misurazione**: quanto è incrementale ciò che la piattaforma si attribuisce.

Non si costruiscono funzioni da "vecchio advertising" (micro-gestione di keyword, bid manuali, frazionamento di ad set) se non come guardrail.

## Moduli
| Modulo | Cosa fa |
|---|---|
| Segnali (cancello) | Controlli su tracking, obiettivo, valore, first-party (liste Customer Match e conversioni offline: stato, aggiornamento, match rate, uso), volume, tracciabilità verso il CRM. Se è rosso: ticket, e bloccati obiettivo, strategia, target, budget e struttura; restano pause, negative e nuove creatività |
| Google Ads | Consolidamento, diagnosi target, reti e canali (PMax, partner di ricerca, posizionamenti), copertura asset, esclusioni |
| Meta Ads | Struttura, semaforo affaticamento, posizionamenti (Facebook, Instagram, posizioni, dispositivi), pubblici e liste clienti, miglioramenti Advantage+ creative, esclusioni |
| Creatività | Mappa della diversità, brief per i buchi, invio al tool creativo, risultati per concept |
| Post-click | Diagnosi a quadranti CTR × conversione, pertinenza annuncio ↔ landing page, problemi del sito e CRO dal funnel GA4. Se il problema è il sito, l'advertiser non tocca le campagne e apre un ticket |
| Misurazione | Brand in PMax, clienti esistenti su Meta, attribuzione |
| Test | A/B, esperimenti Google, conversion lift, geo-test: quando, come impostarli, cosa non toccare durante, come leggerli, registro |
| Briefing | La to-do dell'advertiser: cosa succede, perché, come fare, cosa non fare |

Fuori perimetro (esistono già altri tool o non servono ora): alert, guardiano del budget, gestione lead.

## Qualità dei lead
Il KPI dell'advertiser è il **costo per lead avanzato dal CRM**, non il CPL della piattaforma (prova Rattix: senza CRM il tool proponeva di riattivare una creatività con lead economici ma finti). Senza CRM collegato il briefing lo dice e le riattivazioni passano al senior.

## Due viste
- **Vista ADV** (advertiser, operativa, al massimo 8 settimane): si parte sempre dal macro e si scende, **tipo campagna e funnel → campagna → gruppo → inserzione**, ognuno con le sue metriche e analisi, così l'advertiser interviene su ogni cosa in ordine e al livello giusto.
- **Vista business** (senior e cliente): KPI di business, margine e pareggio, incrementalità, test, trend di mesi. Fissa i vincoli che la vista ADV applica.

## Fonte unica delle regole
- `config/regole.yaml`: azioni ammesse, livello (`puoi_farlo`, `serve_senior`, `vietato`), limiti.
- `config/soglie.yaml`: soglie di analisi (semaforo, volumi minimi, scarti).
Interfaccia, hook e skill leggono **questi file**. Nessuna regola duplicata nel codice. La skill guida, gli hook proteggono.

## Architettura
- **Lettura e scrittura sulle piattaforme**: **Google Ads solo con le API di Google Ads**, per leggere (estrazione) e per modificare (esecutore stretto `src/copilota/executor.py`, con una persona che conferma dall'app). **Meta Ads con l'MCP ufficiale di Meta**, usato da Claude Code. Il connettore MCP ufficiale di Google non si usa (decisione 2026-11-30): resta solo come lettura temporanea nel prototipo, finché non c'è il developer token.
- **Guardrail**: hook `PreToolUse` / `PostToolUse` di Claude Code, distribuiti come impostazioni gestite, che applicano `regole.yaml` a ogni strumento di scrittura dell'MCP di Meta e registrano ogni modifica. Su Google gli stessi controlli stanno nell'esecutore (`regole.yaml → esecuzione`). Valgono solo in Claude Code: i connettori in scrittura non vanno abilitati agli advertiser altrove.
- **Fonte dei dati: prima Ads Guardian.** Se un dato c'è in Ads Guardian (costi, conversioni e valore di piattaforma, CPA/ROAS, target, budget, pacing, quote perse…) si prende **sempre** da lì, anche se il Copilota potrebbe leggerlo dalle piattaforme. Il Copilota estrae o calcola solo ciò che Ads Guardian non ha (qualità dal CRM, cronologia delle modifiche, creatività, apprendimento e test). Quando Ads Guardian aggiunge un dato, il Copilota smette di calcolarlo. Le letture dirette (API di Google, MCP di Meta) servono alla diagnosi sulle campagne selezionate, non a rifare la fotografia.
- **Storico e calcoli**: estrazione notturna via API in BigQuery (fase 01), solo per i dati che Ads Guardian non ha, su cui girano segnali, analisi, semaforo e briefing.
- **Interfaccia web** in sola lettura e **MCP del Copilota** (piccolo, sola lettura) per portare briefing e diagnosi in chat.

## Fasi
Si lavora una fase alla volta, nell'ordine dei file in `fasi/`. Ogni fase ha obiettivo, attività, output e criteri di completamento. Non iniziare una fase finché i criteri della precedente non sono soddisfatti. Aggiornare lo stato in `fasi/STATO.md` a fine lavoro.

## Stack (proposta, da confermare in fase 00)
- Python 3.12, `google-ads`, `facebook-business`, `google-cloud-bigquery`, `pydantic`, `pyyaml`.
- Dati su BigQuery (un dataset per l'intero tool, tabelle partizionate per data e con `account_id`).
- Interfaccia: FastAPI + Jinja, stesso linguaggio grafico di Ads Guardian.
- MCP del Copilota (sola lettura): SDK Python ufficiale `mcp`. Per scrivere: API di Google Ads con l'esecutore, MCP ufficiale per Meta.
- Hook di guardrail: script Python in `hooks/`.
- Hosting: Cloud Run + Cloud Scheduler (da confermare).

## Regole di lavoro
- Mai scrivere sulle piattaforme prima della fase 08. Fino ad allora gli strumenti di scrittura degli MCP restano negati nelle impostazioni (`deny`) e l'esecutore Google ha `esecuzione.scrittura_attiva: false`.
- Segreti (developer token, token Meta, credenziali GCP) solo in Secret Manager o `.env` locale ignorato da git. Mai nel codice, mai nei log.
- Query BigQuery pesanti: dry run prima, con stima dei byte.
- Nessun dato personale (email, telefoni) nelle tabelle di analisi. Liste Customer Match e conversioni offline: il tool ne legge e analizza i metadati (dimensione, date, match rate, stato, uso nelle campagne), mai il contenuto; caricarle o modificarle resta alle pipeline del team analytics.
- Nomi di tabelle, campi e codice in inglese; testi per l'advertiser in italiano.
- Testi per l'advertiser: frasi brevi, niente gergo non spiegato, sempre la struttura cosa / perché / come / non fare.
