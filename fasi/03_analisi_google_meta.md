# Fase 03 – Analisi Google Ads, Meta Ads e Creatività

## Obiettivo
Produrre **diagnosi strutturate** (non ancora testi per l'advertiser): ogni analizzatore restituisce righe con account, oggetto, problema, evidenze numeriche, proposta, livello dell'azione (da `regole.yaml`).

## Struttura di lettura: dal macro all'inserzione
Ogni analisi si appoggia sempre sulla stessa gerarchia, così l'advertiser la percorre in ordine e interviene al livello giusto:

| Livello | Google Ads | Meta Ads |
|---|---|---|
| 1. Tipo campagna e funnel | Search brand, Search generica, PMax, Demand Gen, YouTube, Display; funnel prospecting / retargeting / brand | Obiettivo (lead, vendite, traffico, notorietà, interazione); Advantage+ o manuale; funnel prospecting / retargeting |
| 2. Campagna | campagna | campagna |
| 3. Gruppo | gruppo di annunci, asset group | ad set |
| 4. Inserzione | annuncio (RSA), asset, keyword e search term | annuncio, creatività, concept |

- A ogni livello: **metriche** (spesa, quota spesa, risultati, CPL o ROAS, CTR, tasso di conversione, CPM, frequenza su Meta, quota impression persa su Google) confrontate con la media del livello sopra e con la baseline di 4 settimane, più lo **stato** (apprendimento, test, raffreddamento, limitata dal budget).
- Il **funnel** si ricava da tipo e obiettivo della campagna e dal pubblico (esclusioni, liste clienti), con il naming del cliente come conferma, non come unica fonte.
- Ogni finding è **agganciato al livello più alto a cui ha senso intervenire**: un problema comune a tutti gli annunci di un ad set è un finding dell'ad set, non di ogni annuncio.
- Le dimensioni trasversali (posizionamenti e reti, dispositivi, segnali, post-click) si leggono **dentro** la gerarchia: per esempio i posizionamenti di una campagna, non dell'account intero.

## Google Ads
- **Consolidamento** (soglie in `soglie.yaml → google.consolidamento`):
  1. *Candidate*: campagne sotto `conversioni_min_mese_per_campagna`. Mai: Search Brand, campagne in test, in apprendimento o con budget separato concordato con il cliente.
  2. *Gruppi*: si raggruppano solo campagne con stesso tipo, stessa conversione di ottimizzazione, stesso paese e lingua, stessa linea, e con CPA (o ROAS) entro ±30% della media del gruppo. Una campagna fuori scarto resta fuori dal gruppo.
  3. *Volume*: il gruppo si propone solo se insieme supera la soglia. Se resta sotto, la diagnosi è "volume insufficiente per la linea" (decisione di business), non un accorpamento.
  4. *Proposta*, in quest'ordine:
     - **Accorpa**: Search in una sola campagna con AI Max attivo, gruppi di annunci per tema/modello; PMax in una PMax con asset group separati.
     - **Strategia di portafoglio** (dati in comune, campagne separate) quando vanno tenute divise per budget o report concordati.
  5. *Evidenze nella diagnosi*: conversioni di ogni campagna e del gruppo, CPA di ognuna, quali condizioni sono state verificate. Livello `struttura_campagne` (serve il senior): il tool prepara la bozza in pausa.
- **Target di offerta**: confronto target vs effettivo 30g e quota di budget spesa. Target troppo alto se spende sotto soglia; troppo basso se sempre limitato dal budget con CPA ben sotto target.
- **Reti e posizionamenti** (soglie in `soglie.yaml → posizionamenti`):
  - PMax per canale (Search, Shopping, YouTube, Display, Discover/Gmail, Maps): quota spesa vs quota conversioni o valore;
  - Search: rete di ricerca Google vs partner di ricerca;
  - Demand Gen, YouTube, Display: posizionamenti con spesa e senza conversioni (app, canali, siti);
  - per dispositivo.
  Proposta: esclusione solo come guardrail (`esclusioni_pubblico_posizionamenti`, serve il senior) quando un canale o posizionamento spende molto oltre la sua quota di risultati; se il canale rende poco per mancanza di asset (es. YouTube senza video), la proposta è l'asset, non l'esclusione.
- **Copertura asset**: asset group senza video verticali, con pochi titoli/immagini, asset con resa bassa.
- **Esclusioni**: nuovi termini negativi dai search terms (come guardrail, non come attività principale).

## Meta Ads
- **Struttura**: numero di campagne, ad set con budget troppo basso, quota spesa su Advantage+.
- **Semaforo affaticamento** per concept (soglie in `soglie.yaml`):
  - confronto con i primi 7 giorni dello stesso concept, non frequenza assoluta;
  - CPM in salita con CTR stabile = non affaticamento;
  - durata media dei concept calcolata sullo storico dell'account e usata per calibrare.
- **Miglioramenti Advantage+ creative**: stato di ciascuno vs linee guida del brand in `config/clienti/`.
- **Posizionamenti** (soglie in `soglie.yaml → posizionamenti`): per campagna e ad set, piattaforma (Facebook, Instagram, Audience Network, Messenger, Threads) × posizione (feed, stories, reels, marketplace, ricerca…) × dispositivo: quota spesa vs quota risultati, CPL, CTR, tasso di conversione.
  - Prima lettura: **mancano i formati giusti?** (reels e stories che rendono poco senza video 9:16 → brief creativo, non esclusione).
  - Poi: posizionamenti che spendono molto oltre la loro quota di risultati → proposta di esclusione come guardrail (serve il senior), mai frazionando gli ad set per posizionamento.
  - Confronto Facebook vs Instagram anche lato sito (GA4) quando disponibile.
- **Pubblici e first-party**: per ogni ad set, quali pubblici personalizzati e liste clienti sono usati, come (esclusione, suggerimento ad Advantage+, base per lookalike), con età e dimensione della lista. Errori tipici: clienti usati come suggerimento nel prospecting e non esclusi, esclusioni con liste vecchie, retargeting senza esclusione dei convertiti.

## Creatività
- **Mappa della diversità**: matrice angolo × formato con conteggio di creatività attive; buchi evidenziati.
- **Risultati per concept**: quota spesa, ROAS/CPA, stato del semaforo.
- **Brief**: per ogni buco o concept in "prepara il cambio"/"in ritardo", un brief (cosa mantenere dai vincitori, cosa evitare dai perdenti, formato, durata). Generazione del testo con Claude a partire dai dati.

## Output
Tabella `findings_daily` con schema unico per tutti gli analizzatori:
`date, account_id, module, level (funnel | campaign | group | ad), funnel, campaign_id, group_id, ad_id, object_type, object_id, issue_code, evidence (JSON), proposal (JSON), action_key (da regole.yaml), priority`.

Accanto ai finding, una tabella `tree_daily` con le metriche di ogni nodo della gerarchia (funnel, campagna, gruppo, inserzione) per data: è quella che l'interfaccia ADV mostra quando si scende di livello.

## Fatto quando
Su 2 settimane dei clienti pilota un senior valuta le diagnosi: almeno l'80% giudicate corrette e utili, nessuna pericolosa.
