# Stato del progetto

| Fase | Stato | Note |
|---|---|---|
| 00 Setup e accessi | In corso | Fatto: classificazione strumenti MCP, `deny` scritture Meta, scheletro repo, `scripts/smoke_test.py`, config pilota Rattix. Manca: developer token Standard, OAuth Google, utente di sistema Meta, progetto GCP, `.env`, smoke test verde |
| 00b Prototipo in chat con MCP ufficiali | In corso | 24/11: prima prova alla cieca su Rattix (Google + Meta) confrontata con le analisi a mano, esito e correzioni in `docs/prova_00b_rattix_2026-11-24.md`. GA4 da rifare (connettore scaduto). Manca il CRM |
| 01 Dati in BigQuery | – | |
| 02 Segnali | – | |
| 03 Analisi Google, Meta, Creatività | – | |
| 03b Post-click: pertinenza LP e CRO | – | Richiede export GA4 in BigQuery del cliente |
| 04 Misurazione | – | |
| 04b Test A/B, lift, esperimenti | – | |
| 05 Briefing | – | |
| 06 Interfaccia (sola lettura) | – | |
| 07 Skill su BigQuery e MCP del Copilota | – | |
| 08 Scrittura via MCP ufficiali + hook di guardrail | – | |
| 09 Tool creativo | – | In parallelo alla 06, dipende dal formato di input del tool creativo |

## Decisioni prese
- 2026-11-22: perimetro = Segnali, Google, Meta, Creatività, Misurazione, Briefing. Esclusi alert, guardiano del budget e lead (coperti da altri tool o non necessari).
- 2026-11-22: le regole vivono in `config/regole.yaml`; la skill guida, gli hook proteggono.
- 2026-11-22: le scritture sulle piattaforme passano dagli MCP ufficiali Google Ads e Meta Ads, protetti da hook `PreToolUse` in impostazioni gestite di Claude Code. Niente motore di scrittura proprio, niente App Review Meta per `ads_management`.
- 2026-11-22: BigQuery resta necessario per storico, semaforo, interfaccia.
- 2026-11-22: tutto in sola lettura fino alla fase 08 (scritture negate con `deny`).
- 2026-11-22: aggiunti i moduli Post-click (pertinenza LP, CRO) e Test (A/B, lift, esperimenti). Gli oggetti in test sono intoccabili fino alla fine del test.

- 2026-11-22: il connettore Google Ads ufficiale è **solo lettura** (3 strumenti: `customers_list_accessible_customers`, `metadata_get_resource_metadata`, `search_search`). In fase 08 le scritture Google non possono passare da lì: va rivista la strategia di scrittura Google.
- 2026-11-22: il connettore Meta espone ~48 strumenti di scrittura (create/update/delete/activate/duplicate su campagne, creatività, cataloghi, pubblico, pixel, esperimenti): tutti in `deny` in `.claude/settings.json`. Alcuni account Meta (es. Loca Top) hanno l'MCP non ancora abilitato (rollout Meta).
- 2026-11-22: confermati Python 3.12 e BigQuery. Interfaccia e hosting si decidono dopo (probabile Render).
- 2026-11-22: BigQuery su un nuovo progetto GCP dedicato.
- 2026-11-22: accesso all'interfaccia con Google Workspace SSO.
- 2026-11-22: cliente pilota = Rattix (Ratti Auto).
- 2026-11-24: da un confronto con framework open source di monitoraggio, aggiunti a `soglie.yaml` i blocchi `baseline` (scarto dalla media mobile di 4 settimane, z-score), `valore` (fasce rispetto al pareggio), `spesa_senza_conversioni` (voce di briefing, non alert) e `meta.frequenza_7g`; aggiunto il blocco `economia` al template cliente per calcolare il pareggio. Scartati: agenti autopilot, pacing del budget, alert (fuori perimetro).
- 2026-11-24: Microsoft Clarity entra nel modulo Post-click (fase 03b, sezione 4) come fonte opzionale: quick back, rage/dead click, scroll, errori JS per landing a pagamento. Estrazione notturna in fase 01 (`clarity_page_daily`), soglie in `soglie.yaml → post_click.clarity`, `clarity_project_id` nel file cliente.
- 2026-11-24: applicate le correzioni delle due prove 00b Rattix. `regole.yaml`: Segnali rossi non bloccano più tutto (bloccati obiettivo, strategia, target, budget, struttura; ammesse pause, negative, creatività; riattivazioni al senior, anche senza CRM). `soglie.yaml`: blocco `qualita_crm` (KPI costo per lead avanzato, finestra matura, minimi di volume), baseline con direzione e deviazione minima, spesa senza conversioni solo su campagne a conversione, frequenza retargeting, mediane post-click per gruppo, PMax sovrapposte, campagne limitate dal budget, storico modifiche. `rattix.yaml`: naming, CRM, rinomine utm, brand con confine di parola, RENT_NMT.
- 2026-11-24: due viste, ADV (operativa, max 8 settimane) e business (KPI, margine, incrementalità, trend di mesi). La vista ADV parte sempre dal macro: tipo campagna/funnel → campagna → gruppo → inserzione, con metriche e analisi a ogni livello (fasi 03, 05, 06; `findings_daily` con livello e percorso, tabella `tree_daily`).
- 2026-11-24: il Copilota analizza posizionamenti e reti (Facebook vs Instagram, posizioni, partner di ricerca, canali PMax) e first-party (liste Customer Match e conversioni offline: metadati, stato, uso). Scrittura di liste e conversioni sempre alle pipeline analytics. Soglie in `soglie.yaml → posizionamenti` e `segnali`.
- 2026-11-24: regola di consolidamento Google precisata (fase 03, `soglie.yaml → google.consolidamento`): gruppi solo tra campagne simili (tipo, conversione, paese/lingua, linea, CPA entro ±30%), esclusi brand/test/apprendimento/budget concordati, gruppo proposto solo se supera la soglia, alternativa strategia di portafoglio.

## Decisioni aperte
- Scrittura Google Ads in fase 08: connettore ufficiale solo lettura → API diretta con hook propri, o aspettare un MCP che scriva?
- Blocco scritture portabile: fatto `hooks/blocca_scritture.py` (PreToolUse su `mcp__.*`, in `.claude/settings.json`). Su Meta passa solo una lista di strumenti di lettura (fail closed); su altri MCP blocca i verbi di scrittura. Resta da distribuirlo come impostazione gestita ai PC degli advertiser (con percorso assoluto e Python installato).
- Rattix pilota: Google Ads 3107401529 (Rattix, Italia), Meta act_347410153 (Ratti Auto), obiettivo lead. Perimetro pilota: tutta l'Italia (auto, moto, noleggio). Spagna esclusa: Google 6467759995 e i due account Meta Rattix Motors (solo campagne ES_spa).
- Tool creativo: API o input strutturato? Formato del brief.
- Advertiser e senior che approvano: chi sono.
- Validazione di `config/regole.yaml` e `config/soglie.yaml`.
- Fase 00b: provare `ads_insights_anomaly_signal` e `ads_insights_performance_trend` del connettore Meta prima di scrivere una rilevazione di anomalie nostra.
- Rattix: chiedere valore del lead qualificato e quota di lead qualificati (blocco `economia`).
