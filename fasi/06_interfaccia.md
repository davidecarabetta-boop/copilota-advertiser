# Fase 06 – Interfaccia (sola lettura)

## Obiettivo
Portare in produzione il mockup (`docs/mockup.html`) con i dati veri, **senza scrittura sulle piattaforme**.

## Attività
- App FastAPI con login Google Workspace; ogni advertiser vede solo gli account assegnati, il senior vede tutto.
- Pagina di partenza **"Da fare oggi · tutti i clienti"** (`/oggi`, `today.html`): le attività di tutti i clienti dell'advertiser in un elenco solo, con la stessa scheda di dettaglio della pagina "Da fare" del cliente. Prima i clienti bloccati e quelli con più cose urgenti che toccano all'advertiser; filtro per cliente; riquadri Aperte, Tocca a te, Da far decidere, In corso, Esiti delle modifiche. Con il login conterrà solo i clienti assegnati.
- Ogni voce di "Da fare" ha un'etichetta che dice da dove nasce: il brief (per le promo con la data di fine, es. "Black Friday · fino al 07/12"), oppure "Copilota" per le attività proposte dalle regole. Filtro "Brief" accanto a quello per account o cliente. Quando una voce aspetta il blocco di un brief, la scheda lo dice ("dopo «Black Friday»"). Nel brief: `tipo` (promo | generale; se manca, promo quando il periodo ha una fine) ed `etichetta` (nome corto; se manca, il titolo fino ai due punti).
- Schede come nel mockup: Cosa fare oggi, Segnali, Google Ads, Meta Ads, Creatività, Misurazione, Regole di modifica.
- Grafica: quella di Ads Guardian (palette, font, componenti); demo nell'artefatto "Copilota Rattix".
- **Due viste, stessi dati e stesse regole:**
  - **Vista ADV** (advertiser, ogni giorno, al massimo 8 settimane): Cosa fare oggi, Da non toccare, Andamento, Segnali come cancello, e l'**albero dell'account**: tipo campagna e funnel → campagna → gruppo (ad group, asset group, ad set) → inserzione. Ogni riga ha le sue metriche, lo stato (apprendimento, test, raffreddamento) e i finding agganciati; si apre un livello alla volta. Posizionamenti, dispositivi e post-click si leggono dentro il nodo aperto. Le schede Creatività, Post-click e Test restano come viste trasversali.
  - **Vista business** (senior e cliente, settimana o mese): KPI di business, pareggio e margine per linea, incrementalità (lift, fattori), misurazione, test da proporre e registro, trend di mesi. Le decisioni prese qui diventano vincoli e attività nella vista ADV.
- Azioni disponibili in questa fase:
  - segna come fatta / scartata (con motivo);
  - "Chiedi l'ok al senior" → coda di approvazione (solo registrazione, nessuna scrittura sulle piattaforme);
  - "Apri ticket" → crea il ticket per il team analytics (canale da decidere);
  - "Invia al tool creativo" → solo se l'integrazione è pronta (fase 09), altrimenti copia del brief;
  - copia delle negative keyword pronte da incollare.
- Link diretto all'oggetto nella piattaforma (campagna, ad set, annuncio) per ogni attività.

## Ponte verso la chat: "Fallo in chat"
L'advertiser legge nell'interfaccia e, dalla fase 08, scrive in Claude Code. Non deve ricostruire il contesto a mano.

- Ogni attività ha un pulsante **"Fallo in chat"** che copia negli appunti una richiesta pronta, con l'identificativo dell'attività:
  `Esegui l'attività T-2026-1127-0042 (Rattix, Google Ads): abbassa il target CPA di Moto B2C.`
  Se Claude Code offre un link per aprire una sessione con un messaggio già scritto, il pulsante usa quello (da verificare); altrimenti copia e mostra "Incolla in Claude Code".
- In chat la skill legge l'attività con `get_task(task_id)` dall'MCP del Copilota (fase 07): finding, numeri, valore proposto, livello, passi, "non fare". La chat non chiede niente che l'interfaccia sa già.
- Prima della fase 08 il pulsante esiste lo stesso: la chat spiega i passi e risponde ai dubbi, ma la modifica la fa l'advertiser in piattaforma.
- Dopo la modifica (fase 08) l'hook `PostToolUse` scrive il `task_id` nel `change_log` e segna l'attività come fatta. L'advertiser non la segna due volte e l'esito (fase 05) parte da solo.
- Attività `serve_senior`: il pulsante diventa "Chiedi l'ok al senior". La richiesta in coda porta lo stesso `task_id`, e il senior la esegue dalla sua chat con la stessa richiesta pronta.

## Fatto quando
Gli advertiser pilota usano l'interfaccia ogni giorno al posto dei loro fogli o note.
