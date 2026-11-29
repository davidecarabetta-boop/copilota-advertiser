# AgriEuro: sintesi dell'analisi e direzione della consulenza

Documento interno SearchOn, 24/11/2026. Non è un materiale per il cliente: contiene giudizi di lavoro e punti da confermare.

Perimetro: account Google Ads Italia 942-691-0070, proprietà GA4 "Agrieuro IT - GA4" (257691543). Meta, gli altri paesi e il gestionale ordini sono fuori dai dati letti. Tutte le letture sono state fatte in sola lettura.

## 0. Fonti

| Lavoro | Dove | Stato |
|---|---|---|
| Stato dell'account Google Ads | worktree `agrieuro-google-ads-ga4-144e91`, `docs/agrieuro-stato-account.md` | Bozza del 23/11, non committata |
| Mappa dell'account (treemap, migliori e peggiori, funnel × anzianità) | worktree `agrieuro-account-dashboard-map-0779a9`, `docs/dashboard_agrieuro_italia.html` | Non committata |
| Brand proprietari e piano ads | worktree `agrieuro-brand-strategy-dfebdb`, `docs/agrieuro_brand_ads_note.md` | 24/11, non committata |
| Dati esportati e scheda cliente | worktree `google-ads-ga4-analysis-5da51d`, `data/agrieuro/` (ignorata da git) | Export del 23/11 |
| Il Copilota gestisce l'e-commerce (ROAS, valore su margine, GA4 come riscontro) | branch `claude/google-ads-ga4-analysis-5da51d`, commit 572c6d9 | Committato |

Finestre dei dati: Google Ads 17/10-15/11, GA4 24/09-22/11 (andamento) e 17/10-15/11 (brand).

## 1. Il quadro in cinque righe

1. **Il calo grosso è nel sito, non nelle campagne.** Le visite da Google sono stabili (circa 44k al giorno), gli acquisti GA4 passano da 341 a 144 al giorno, il tasso di conversione da 0,79% a 0,33%. Il calo parte prima del cambio dei target del 9/11.
2. **L'account vive sulle PMax a margine.** 9 PMax "PROFIT" fanno il 77% della spesa e offrono sull'azione «Profit» (valore = margine). Il valore è coerente con il margine (circa 22% del fatturato), ma Google Ads si attribuisce circa 2 volte gli ordini che GA4 dà a quelle campagne (contro 1,3-1,4 sulla Search). Per GA4 ogni euro sulle PMax rende 1,44 € di margine, per Google Ads 3,23 €; Olive per GA4 è quasi in pareggio. Non è un doppio conteggio, è attribuzione: resta la domanda su quanto sia incrementale.
3. **La governance dei target è fragile.** Target alzati dell'11-16% il 9/11 quando le campagne erano già sotto target. Dopo: spesa −41%, margine meno spesa −35% (in parte stagionale). Su 15 campagne il target è stato cambiato due volte in 10 giorni. C'è un refuso evidente (12,88 → 162,29).
4. **Nessuno sa cosa è incrementale.** Brand con ROAS 194 e budget saturo (perde il 78% delle impression), PMax che probabilmente si prende il brand, Spot video da circa 59k € senza vendite attribuite e senza KPI propri.
5. **I brand proprietari non generano ancora domanda.** Pesano il 34% dei ricavi GA4 (il cliente dice 45%), ma le ricerche con il loro nome sono circa 5.460 impression al mese, contro 57k per "agrieuro".

## 2. Account Google Ads

17/10-15/11: 145 campagne, 348.745 € di spesa.

| Tipo | Campagne | Spesa | Quota | Offre su |
|---|---|---|---|---|
| PMax | 19 | 279.449 € | 80% | 9 «Profit» (margine), 10 «SITO» (fatturato) |
| Video | 1 | 30.817 € | 9% | nessun valore |
| Search | 120 | 30.421 € | 9% | «SITO» |
| Demand Gen | 5 | 8.059 € | 2% | «SITO» |

- **Le 9 PMax dei marchi di terzi** (Stihl, Pramac, Intex...) hanno «PMaxPROFIT» nel nome ma offrono sul fatturato. Il nome inganna chi legge l'account.
- **Search frammentata:** 108 campagne su 120 spendono meno di 500 € e 108 perdono più del 50% delle impression per ranking. Il volume per campagna non basta all'algoritmo.
- **Cosa regge:** il bidding sul margine come scelta di fondo, il Brand, la Search come valore per visita (2,68 € contro 1,47 € delle PMax a profitto, in GA4).
- **Limite della mappa dell'account:** il ROAS medio (6,7x) mette insieme ROAS sul margine e ROAS sul fatturato. I colori della treemap vanno letti solo dentro lo stesso gruppo di valore.

### Target ROAS contro ROAS reale (PMax a profitto)

| Campagna | ROAS | Target | Scarto |
|---|---|---|---|
| Olive | 2,38 | 4,30 | −45% |
| Trattorini | 2,99 | 5,10 | −41% |
| Motocarriole | 3,12 | 4,40 | −29% |
| Biotrituratori | 4,07 | 5,56 | −27% |
| Forbici | 3,69 | 4,50 | −18% |
| Piscine | 3,85 | 4,64 | −17% |
| Tagliasiepi | 4,08 | 4,91 | −17% |
| Motozappe | 4,75 | 5,72 | −17% |
| Cucina | 3,48 | 3,94 | −12% |

Il ROAS è la media del 30 giorni, in gran parte prima dell'aumento del 9/11: lo scarto è sovrastimato.

## 3. Sito e GA4

| Periodo | Visite/giorno | Acquisti/giorno | Conversione | Fatturato/giorno |
|---|---|---|---|---|
| 24/09-10/10 | 43.400 | 341 | 0,79% | 108.300 € |
| 11/10-25/10 | 52.100 | 296 | 0,57% | 90.500 € |
| 26/10-08/11 | 47.300 | 249 | 0,53% | 79.600 € |
| 09/11-22/11 | 44.200 | 144 | 0,33% | 57.800 € |

- Lo scontrino medio sale da 317 € a 402 €: si vendono meno ordini ma più cari.
- Cause possibili, nessuna verificata: fine stagione olive (picco 6-7/10), prezzi o disponibilità, checkout, banner di consenso, tracciamento, qualità del traffico.
- GA4 è l'unico riscontro delle vendite: ultimo clic non diretto, Unassigned 5-6%. Nei dati mancano conversioni avanzate, stato del consenso e gestionale.

## 4. Misurazione e segnali

- Due azioni di acquisto attive insieme: «Profit» (8.130 conversioni) e «SITO» (2.083).
- Sulle PMax a profitto Google Ads conta circa 10.300 conversioni contro 5.104 transazioni GA4. Vedi sotto la verifica del 24/11: non è un doppio conteggio.
- Il valore «Profit» è circa il 22% del valore «SITO» sugli stessi ordini: è un margine plausibile. Non sappiamo ancora se è margine lordo, se toglie spedizione e resi.
- `enhanced_conversions` e `consent_mode_v2` sono vuoti nei file: non verificati, non assenti.
- Nessun test di incrementalità, su nessun canale.
- **Verifica del doppio conteggio (24/11, 17/10-15/11): esclusa.**
  - Le 9 PMax a profitto offrono sull'obiettivo personalizzato «Profitto», che contiene solo l'azione «Profit». «SITO» su quelle campagne è registrata ma non usata per le offerte.
  - «Profit» e «SITO» scattano sugli stessi ordini: in tutto l'account 13.317 conversioni «Profit» e 13.499 «SITO» (tutte le conversioni). Non si sommano tra loro, perché ogni campagna ne usa una sola.
  - «Profit» vale 1,10 M€ contro 4,87 M€ di «SITO»: il 22,6%. In GA4 il profitto è il 23% del fatturato nello stesso periodo. Il valore è coerente con un margine.
  - Google Ads si attribuisce 13.500 ordini su 18.893 di tutto il sito (71%) e 4,87 M€ su 6,44 M€ di fatturato (76%). GA4 con ultimo clic non diretto dà ai canali Google a pagamento 7.825 ordini (41%). Il divario (circa 1,7 volte, 1,8 sulle PMax) viene dal modello di attribuzione di Google Ads (data-driven, clic fino a 30 giorni, più dispositivi, conversioni stimate per il consenso), non da un tag che scatta due volte. Le conversioni post-visualizzazione sono poche (114).
  - **Cosa cambia:** il ROAS sul margine delle PMax non è gonfiato da un errore, ma è il ROAS che Google si attribuisce. Quanto di quei 13.500 ordini sarebbe arrivato comunque (organico, diretto, email, brand) è la domanda di incrementalità, che diventa la prima.
  - **Da pulire:** due azioni di acquisto, «Acquisto (1)» e «Acquisto (2)», sono attive, primarie, incluse nelle conversioni e con valore fisso di 1 €. Oggi non registrano niente, ma se tornassero a scattare sporcherebbero le conversioni di tutte le campagne che usano gli obiettivi dell'account. Vanno tolte da primarie o rimosse (decide lo specialist).
  - **Confronto per campagna.** In GA4 i nomi delle campagne PMax ci sono. Su ognuna delle 9 PMax a profitto Google Ads conta tra 1,8 e 2,2 volte gli ordini GA4 (in totale 10.297 contro 5.136). Sulle Search, che usano lo stesso tag «SITO», il rapporto è circa 1,3-1,4 (Brand 827 contro 663, Abbacchiatori 189 contro 135). Se il tag contasse due volte, anche la Search sarebbe intorno a 2: il divario in più è quello che PMax si attribuisce (YouTube, Display, Gmail, più dispositivi).

| PMax a profitto | Spesa | Ordini Google Ads | Ordini GA4 | Rapporto | Margine/spesa Google Ads | Margine/spesa GA4 |
|---|---|---|---|---|---|---|
| Olive | 76.694 € | 2.768 | 1.361 | 2,0 | 2,38 | 1,07 |
| Motocarriole | 56.960 € | 1.656 | 886 | 1,9 | 3,12 | 1,38 |
| Trattorini | 42.713 € | 1.322 | 592 | 2,2 | 2,99 | 1,38 |
| Piscine | 30.163 € | 1.270 | 695 | 1,8 | 3,85 | 1,72 |
| Biotrituratori | 25.711 € | 1.197 | 563 | 2,1 | 4,07 | 1,77 |
| Cucina | 14.686 € | 589 | 316 | 1,9 | 3,48 | 1,74 |
| Tagliasiepi | 8.083 € | 536 | 250 | 2,1 | 4,08 | 1,86 |
| Potatura | 7.611 € | 649 | 321 | 2,0 | 3,69 | 1,97 |
| Motozappe | 6.605 € | 308 | 152 | 2,0 | 4,75 | 2,21 |
| **Totale** | **269.225 €** | **10.297** | **5.136** | **2,0** | **3,23** | **1,44** |

  - **Come leggerlo.** Per Google Ads ogni euro speso sulle PMax a profitto porta 3,23 € di margine; per GA4 (ultimo clic non diretto) 1,44 €. La verità sta in mezzo e solo un test di incrementalità la dice. Su Olive, la campagna che spende di più, GA4 vede 1,07 € di margine per euro speso: quasi in pareggio prima degli altri costi. I target attuali (4,3-5,7 sul conteggio di Google) corrispondono a circa 2-2,5 sul conteggio di GA4.
  - Spesa e ROAS di Google Ads vengono dall'export del 23/11; ordini e profitto GA4 dalla lettura del 24/11, stesse date.
- **Buchi nel dato GA4 trovati il 24/11:**
  - `item_category` è vuoto negli acquisti: l'86,9 M€ dei ricavi su 12 mesi è "_nocategory". Non si può segmentare per categoria da GA4 finché non si corregge il data layer.
  - La metrica `margine` è sempre a zero; quella che funziona è `profit`. Una delle due va tolta.
  - Nessun evento `refund`: i resi non arrivano a GA4.
  - Il 6% degli ordini (952 su 16.367 negli ultimi 30 giorni) ha profitto zero: prodotti senza costo caricato o margine davvero nullo, da capire.

## 4b. Segmenti di prima parte (letto il 24/11 dall'account, sola lettura)

**Cosa c'è**
- **Una sola lista clienti Customer Match: «Clienti - Tutti».** 83.000 utenti su Search e 79.000 su Display, caricata da contatti di prima parte, durata 540 giorni. Almeno 11 caricamenti riusciti, con match rate tra 61% e 80%; l'ultimo visibile è tra 91% e 100%. L'API non dà le date dei caricamenti: non sappiamo ogni quanto si aggiorna né se è automatica.
- Una seconda lista, «Clienti - Non iscritti alla newsletter», è vuota (0 utenti). Una terza lista caricata in passato non c'è più.
- **Remarketing da GA4** (tutti gli utenti 120k, 3+ sessioni 54k, abbandono carrello 7,5k) e liste per categoria e recency (3-10 e 11-30 giorni) nelle due campagne Search di remarketing.
- **Liste simili (lookalike)** da 3,2 milioni nelle Demand Gen.
- Liste vecchie a 0 utenti («Tutti gli utenti», «Abbandono carrello», «3 o più sessioni» senza GA4) ancora agganciate ai gruppi di alcune DSA (Motopompe, Impastatrici, Pompe travaso): sono vuote e non fanno niente.

**Come è usata la lista clienti**
| Dove | Come | Effetto |
|---|---|---|
| PMax a profitto (quasi tutti i gruppi di asset) e PMax dei marchi | Segnale di pubblico, insieme a interessi e pubblici personalizzati | Dice a PMax "cerca persone come i miei clienti". Non esclude i clienti e non li tratta diversamente |
| Search (almeno 17 campagne, compresa Brand) | In osservazione | Solo per vedere i dati, nessun effetto sulle offerte salvo aggiustamenti, che non ci sono |
| Demand Gen (Intex, Outlet, Black Friday) | Pubblico che restringe il targeting, insieme ai lookalike | Una parte della spesa va a chi è già cliente |
| Spot video «AgriEuro Spot - ottobre 2026» | Pubblico che restringe il targeting | Una parte dello Spot va a chi è già cliente. Gli altri pubblici del gruppo non li ho letti |
| Demand Gen Pramac | Esclusa | L'unico caso in cui i clienti sono esclusi |

**Nuovi clienti contro clienti esistenti (PMax a profitto, 17/10-15/11)**
- Su 8 delle 9 PMax a profitto quasi tutte le conversioni sono «sconosciute»: Google non sa se chi compra è un cliente nuovo o già acquisito.
- Fa eccezione **Cucina**, dove tutte le conversioni sono classificate: 469 nuovi clienti e 120 esistenti (80% nuovi). Probabilmente solo lì è attivo l'obiettivo di acquisizione di nuovi clienti. Il campo non è leggibile dall'API: va verificato nell'interfaccia.

**Cosa significa**
- La lista clienti c'è e funziona (match rate buono), ma è usata solo come "trova persone simili". Non c'è nessuna differenza tra un cliente nuovo e uno che avrebbe comprato comunque, salvo forse su Cucina.
- Non ci sono segmenti per valore (clienti ad alto margine, clienti che restituiscono, clienti da riattivare). Con una sola lista indistinta non si possono costruire.
- Lo Spot e le Demand Gen spendono anche su clienti esistenti: va saputo prima di leggerne i risultati.

**Domande per il cliente**
- Chi carica la lista clienti e ogni quanto? Da quale sistema?
- La lista contiene solo clienti con consenso al marketing? È il prerequisito legale per usarla.
- Un cliente nuovo vale più di uno esistente per AgriEuro? Se sì, quanto: è il dato che serve per l'obiettivo di acquisizione nuovi clienti con valore aggiuntivo.

## 5. Brand proprietari

Ricavi GA4 per `item_brand`, 17/10-15/11 (totale proprietà 5,31 M€):

| Brand | Ricavi | Quota | € per articolo | Paid | Organico + diretto |
|---|---|---|---|---|---|
| GeoTech | 662 k€ | 12,5% | 85 | 42% | 42% |
| GeoTech Pro | 571 k€ | 10,8% | 566 | 39% | 41% |
| BlackStone | 336 k€ | 6,3% | 328 | 37% | 47% |
| BullMach | 225 k€ | 4,2% | 306 | 43% | 39% |

Domanda di marchio sulle nostre inserzioni Search: GeoTech 3.197 impression, BlackStone 1.029, BullMach 753, GeoTech Pro 479. Quando sono cercati convertono bene (ROAS sopra 16), ma con volumi minimi. PMax non è coperta da questo dato.

Giudizio sul piano brand del cliente (Architettura di marca e Action Plan, consulente esterno):
- Regge per GeoTech Pro, unico brand con un segmento reale (i professionisti).
- Per gli altri la differenziazione non si basa su dati sui clienti. La ricerca sui clienti è messa dopo il brand book: andrebbe prima.
- Mancano Google Ads, feed, `item_brand`, incrementalità. I KPI di awareness (reach, follower) non dicono se il brand crea domanda.
- Gli esempi di contenuti citano assistenza e ricambi AgriEuro, in contraddizione con l'indipendenza dei brand dal 2027.

## 6. Materiali del cliente e interni già valutati

- **Deck "Google Ads 2026 v2 GA4"** (25/3/2026): non è una base affidabile. Geografia con ricavi a zero, demografia su campioni minimi, ROAS Search gonfiato dal brand. Da tenere solo il tema della cannibalizzazione del brand in PMax.
- **Funnel SearchOn "Spending 25-450K":** reggono la separazione brand/non brand, Customer Match e PMax a segmenti. Discutibili il remarketing diviso per recency, una campagna per livello di funnel, le DSA.
- **Mappa servizi AgriEuro:** è un catalogo, non una sequenza. Mancano feed e Merchant Center, incrementalità, cannibalizzazione del brand, Meta, architettura di marca. La legenda dei colori è ipotizzata.

## 7. Domande aperte per il cliente

1. Come si calcola il valore «Profit»: margine lordo, al netto di spedizione e resi?
2. Il valore inviato a «Profit» come si calcola (prezzo meno costo d'acquisto? con spedizione, commissioni, resi?). Servono ancora «Acquisto (1)» e «Acquisto (2)»?
3. Dal 11/10 è cambiato qualcosa sul sito: prezzi, disponibilità, spedizioni, checkout, banner di consenso?
4. Il venduto reale nel gestionale va come GA4 nello stesso periodo?
5. Lo Spot video è voluto? Fino a quando, con che budget, con che obiettivo?
6. Il 45% dei brand proprietari su che periodo e con che definizione è calcolato?
7. Nel Black Friday l'obiettivo è il margine o il volume?
8. Chi decide i target ROAS e con che regola?

## 8. Limiti

- Dati esportati il 23/11 e non collegati in modo continuo. Nessun dato dal gestionale.
- Le finestre di confronto hanno durate diverse (14-17 giorni): i valori sono medie giornaliere.
- La stagionalità non è separata dall'effetto dei target e del sito.
- ROAS sul margine e ROAS sul fatturato non si confrontano tra loro.
- La scheda cliente `profilo.yaml` è una bozza ricavata dai nomi delle campagne, non confermata.

## 9. Direzione della consulenza: proposta T-shape

Bozza in discussione. Decisioni prese il 24/11:
- **La gestione delle campagne resta allo specialist del cliente.** Noi proponiamo, lui decide e applica.
- **Il lavoro sui brand proprietari per ora resta fuori.** Oggi non sposta i numeri: lo si riprende quando c'è una misura.
- **Il gestionale è un lavoro che vogliamo fare.** Cosa si può estrarre e in che tempi è da capire con il cliente.

### La lettura
Il cliente ci chiede **awareness per i brand proprietari**. I dati dicono che il problema che vale più soldi oggi è un altro: **non sappiamo quanto vale davvero una conversione né quanto ne porta in più l'advertising**. Il 77% della spesa offre su un margine di cui non conosciamo la formula, contato forse due volte, con target che cambiano a blocchi. Finché questo non è solido, anche un piano brand non si può misurare.

### Gamba verticale (dove andiamo a fondo): valore reale e incrementalità
È il cuore del metodo SearchOn applicato ad AgriEuro. In ordine:
1. **Riconciliazione (L1).** Export ordini dal gestionale, confronto con GA4 e con Google Ads (quanti ordini si attribuisce Google rispetto a quelli reali), formula di «Profit». Output: margine come indicatore guida, baseline.
2. **Valore atteso (L3).** Una sola azione di acquisto con il margine netto per prodotto o categoria, resi compresi (vedi sotto). Le PMax dei marchi di terzi passano al margine, oppure si scrive perché no.
3. **Resi verso le piattaforme (L3-L4).** Vedi il paragrafo "Resi".
4. **Segmenti di prima parte dal gestionale (L4).** Dalla lista unica di oggi a segmenti costruiti sul valore: clienti esistenti (esclusi o con valore diverso nelle PMax, con l'obiettivo nuovi clienti esteso oltre Cucina), clienti ad alto margine come seme per i simili, clienti da riattivare. Prima la verifica del consenso al marketing, poi un segmento alla volta, ognuno con la sua baseline.
5. **Governance dei target (L4).** Una regola scritta su chi cambia i target, di quanto e ogni quanto, letta sul margine meno spesa. La applica lo specialist del cliente: noi la proponiamo e controlliamo che sia rispettata.
6. **Incrementalità (L5).** Due domande con soldi veri dietro: quanto brand si prende PMax e cosa fa lo Spot video. Esperimento Google o geo-test.

### Resi verso le piattaforme
Ha senso, con tre condizioni e in due tempi.

**Perché sì.** Oggi la piattaforma vede ogni ordine allo stesso valore, anche quelli che poi tornano indietro. Se i resi pesano in modo diverso tra categorie o prodotti (tosaerba e piscine non sono abbacchiatori), PMax spinge proprio dove si restituisce di più. Togliere i resi dal valore sposta la spesa verso ciò che resta al cliente.

**Condizioni, in quest'ordine:**
1. **Azioni di acquisto pulite.** Il doppio conteggio è escluso (verifica del 24/11), ma «Acquisto (1)» e «Acquisto (2)» vanno tolte da primarie prima di toccare i valori.
2. **Sapere se «Profit» toglie già i resi.** Se è margine al netto dei resi attesi, il lavoro è in parte fatto e si rischia di toglierli due volte.
3. **Una chiave in comune.** Il `transaction_id` di GA4 e Google Ads deve essere lo stesso numero d'ordine del gestionale. Senza chiave, i resi si danno solo come media.

**Due tempi:**
- **Subito: resi attesi nel valore.** Il valore inviato al momento dell'acquisto è già al netto del tasso di reso medio della categoria, calcolato dallo storico del gestionale. Funziona anche su Meta, che non ha un modo standard per correggere una conversione dopo.
- **Dopo: resi effettivi come rettifiche.** Su Google Ads si caricano le rettifiche delle conversioni per numero d'ordine: ritiro per reso totale, nuovo valore per reso parziale. Le rettifiche vanno caricate entro una finestra limitata dopo la conversione (da verificare nella documentazione di Google) e alimentano anche il bidding. La cadenza è settimanale, con un controllo che le rettifiche siano tutte arrivate.

**Cosa serve dal gestionale:** numero d'ordine, data, righe con prodotto e valore, data e importo del reso. Niente dati personali: la rettifica viaggia sul numero d'ordine.

**Come si misura:** baseline del margine meno spesa per categoria prima del cambio, una sola modifica alla volta, prima su 1-2 PMax a profitto con resi alti.

### Gamba orizzontale (dove copriamo senza andare a fondo)
- **Qualità del dato (L0):** export GA4 e costi Google Ads in BigQuery, controlli giornalieri su acquisti, duplicati, consenso. È quello che avrebbe segnalato il calo di conversione in giornata.
- **Sito e post-click:** diagnosi del calo di conversione dal funnel GA4. Se è il sito, ticket e campagne ferme.
- **Struttura Google Ads, come proposte allo specialist:** consolidamento della Search, esclusione del brand dalle PMax, alto funnel con KPI propri. Le proposte passano dal Copilota, l'applicazione resta allo specialist.
- **Feed e Merchant Center:** disponibilità e `item_brand` corretti.
- **Meta:** fuori dai dati oggi. Da capire chi lo gestisce prima di includerlo.
- **Brand proprietari:** fuori per ora. Si riprendono quando la misura c'è (ricavi per `item_brand` e domanda di marchio).

### Perché questa e non un'altra
- **Verticale sui brand proprietari:** è quello che chiede il cliente, ma oggi pesa 194 € al mese di spesa di marchio. Si costruisce su una misura che non c'è ancora.
- **Verticale sulla gestione delle campagne:** ci metterebbe a fare l'agenzia che sposta target, senza risolvere il fatto che il segnale è dubbio.
- **Verticale su valore e incrementalità:** tocca il 77% della spesa, è dove SearchOn si distingue, e rende misurabile tutto il resto. Con la gestione delle campagne al cliente è anche la parte dove il nostro contributo si vede di più.

### Ancora aperto
- Cosa si estrae dal gestionale (ordini, righe, resi, costi) e con che frequenza. Senza export la gamba verticale si ferma al confronto sui totali e i resi restano solo come media.
- Se AgriEuro ha un tracciamento server-side (Stape o altro): decide se Sentinella si può usare subito (sezione 10).

## 10. Controlli continui: Ads Guardian e Sentinella

Due tool interni coprono il livello 0 (qualità del dato) dai due lati: Ads Guardian dalle piattaforme, Sentinella dal tracciamento. Il Copilota legge i risultati e li trasforma in cose da fare per lo specialist.

### Ads Guardian (lato piattaforme)
Quello che sappiamo dalla pipeline del Copilota (`docs/pipeline.md`): Ads Guardian fornisce la fotografia per campagna da warehouse (spesa, conversioni, valore, target, budget pianificato, pacing) e le proposte di budget. Non è ancora agganciato. Cosa controlla oltre questo è da verificare con chi lo gestisce.

| Controllo | Cosa intercetta su AgriEuro |
|---|---|
| ROAS contro target su finestra assestata (senza gli ultimi 7 giorni) | Le 9 PMax a profitto sotto target del 12-45% |
| Target anomali rispetto allo storico della campagna | Il refuso 12,88 → 162,29 su `BIDONI_ASPIRATUTTO_DSA_NEW` |
| Pacing e quota persa per budget | Brand che perde il 78% delle impression; campagne che smettono di spendere dopo un cambio target |
| Spesa senza valore | Lo Spot video, da leggere con i suoi KPI e non sul ROAS |
| Calo improvviso di spesa o conversioni | Il −41% di spesa dopo il 9/11 |
| Campagne che offrono su un valore diverso da quello atteso | Le PMax dei marchi di terzi chiamate «PROFIT» ma che offrono su «SITO» |

Da chiarire: se Ads Guardian separa il ROAS sul margine dal ROAS sul fatturato. Se li somma, cade nello stesso errore della mappa dell'account. E se registra la cronologia dei cambi di target, che serve alla regola dei 14 giorni.

### Sentinella (lato tracciamento server-side)
Sentinella legge i log di Stape (sGTM) e l'export GA4 in BigQuery, trova le anomalie, ne cerca la causa nei container GTM e propone correzioni in un workspace, senza mai pubblicare. Oggi ha solo il pilota su un altro cliente: per AgriEuro servono il contratto cliente (dal Measurement Plan) e l'accesso ai log. **Prerequisito:** che AgriEuro abbia un sGTM. Se non c'è, Sentinella entra quando si apre il livello 2, e fino ad allora si usano i controlli sull'export GA4.

| Controllo Sentinella | Domanda aperta su AgriEuro a cui risponde |
|---|---|
| C2 Duplicati dei key event | Conferma a livello di tag che ogni ordine parte una volta sola verso Google Ads (dall'account il doppio conteggio risulta escluso) |
| C3 Campi bloccanti e coerenza tra destinazioni | Se `value` e `transaction_id` sono uguali verso GA4, Google Ads e Meta. Se «Profit» e «SITO» partono dallo stesso ordine con valori diversi |
| C10 Riconciliazione log ↔ export GA4 | Ordini che escono dal server e non arrivano in GA4, o il contrario |
| C6 Consenso | Se il calo di conversione dall'11/10 viene da un cambio del banner o di Consent Mode |
| C1 Consegna alle destinazioni | Invii falliti verso Google Ads o Meta (risposte ≥ 400) |
| C5 Dati utente verso le piattaforme | Lo stato delle conversioni avanzate, oggi vuoto nei dati |
| C9 Copertura del piano | Eventi del piano assenti, per esempio `item_brand` sugli articoli |
| C4 Traffico bot | Bot che arrivano alle destinazioni di conversione |

Quando partono le rettifiche per i resi, ai controlli si aggiunge la verifica che ogni reso del gestionale abbia la sua rettifica caricata. Questo non lo fa nessuno dei due tool oggi: va nel Copilota o in Sentinella.

### Ordine di attivazione dei controlli
1. Export GA4 e costi Google Ads in BigQuery: servono a entrambi i tool.
2. Ads Guardian su AgriEuro, appena agganciato: copre i target e il budget, cioè la governance che lo specialist applica.
3. Verifica se c'è un sGTM. Se sì, contratto cliente e Sentinella. Il primo giro conferma dai log che ogni ordine arriva una volta sola a GA4 e Google Ads, con lo stesso valore.

## 11. Segmentazione dei clienti: proposta

Bozza di lavoro del 24/11. I numeri sono di GA4 (12 mesi 23/11/2025-22/11/2026 e ultimi 30 giorni), quindi orientativi: i segmenti veri si costruiscono sul gestionale.

### Cosa dicono i dati
- **Il profitto è concentrato.** Negli ultimi 30 giorni l'11% degli ordini porta metà del profitto. Gli ordini sopra 700 € sono il 14% del totale e fanno il 54% del profitto.
- **Il margine cambia molto da ordine a ordine.** Un ordine su dieci ha meno dell'8% di margine, uno su dieci più del 36%. Gli ordini sotto il 10% di margine sono il 18% del totale, il 9% dei ricavi e appena il 3% del profitto. Due ordini con lo stesso fatturato valgono cose molto diverse: è il caso del manifesto.

| Valore ordine | Ordini | Ricavi | Profitto | Margine medio |
|---|---|---|---|---|
| Sotto 100 € | 27% | 4% | 4% | 21% |
| 100-300 € | 38% | 19% | 18% | 23% |
| 300-700 € | 21% | 25% | 24% | 23% |
| 700-1.500 € | 10% | 27% | 28% | 24% |
| Oltre 1.500 € | 4% | 24% | 26% | 25% |

- **I clienti ricomprano poco, almeno secondo GA4.** In 12 mesi 236 mila acquirenti, di cui il 74% al primo acquisto, con 1,18 ordini a testa. GA4 riconosce le persone dal browser e quindi sottostima i riacquisti: il dato vero è nel gestionale.
- **Gli utenti che tornano spendono di più.** 401 € a ordine contro 344 € per i nuovi visitatori, con margine simile (21% contro 20,5%). Sono il 63% dei ricavi.
- **Stagionalità forte.** Picco da marzo a giugno (circa 32 mila ordini al mese), secondo picco a ottobre, minimi a novembre-gennaio e ad agosto. I segmenti per categoria e stagione hanno senso, ma oggi `item_category` è vuoto.

### I segmenti
Si costruiscono nel progetto BigQuery del cliente, dal gestionale (ordini, righe, margine, resi, data) unito al consenso al marketing. Alle piattaforme arrivano solo le liste con email e telefono cifrati, mai il margine.

| # | Segmento | Definizione (da validare sul gestionale) | Uso su Google Ads | Uso su Meta | Si misura con |
|---|---|---|---|---|---|
| 1 | **Clienti esistenti** | Almeno un ordine negli ultimi 540 giorni | Obiettivo nuovi clienti nelle PMax a profitto (oggi forse solo su Cucina), con un valore aggiuntivo per il cliente nuovo deciso con il cliente. Esclusi dallo Spot e dalle Demand Gen di awareness | Esclusi dalle campagne di acquisizione, tetto di spesa sui clienti esistenti in Advantage+ | Quota di nuovi clienti e profitto per nuovo cliente |
| 2 | **Alto valore** | Primo 10-20% per profitto cumulato, o ordini sopra 700 € | Seme per i simili e segnale principale nelle PMax al posto della lista "tutti" | Seme per lookalike | Profitto medio dei nuovi clienti acquisiti dai simili |
| 3 | **Basso margine** | Clienti che comprano soprattutto in offerta/outlet o sotto il 10% di margine | Valore ridotto con regole di valore per pubblico, oppure fuori dai semi | Fuori dai semi | Margine medio per ordine |
| 4 | **Chi restituisce** | Tasso di reso alto sul gestionale | Fuori dai semi; valore ridotto se il reso è ricorrente | Fuori dai semi | Tasso di reso dei nuovi clienti |
| 5 | **Da riattivare per stagione** | Ha comprato in una categoria stagionale (olive, sfalcio, legna, piscine) l'anno prima | Lista caricata 4-6 settimane prima della stagione, nelle Demand Gen o come segnale | Campagna di riattivazione stagionale | Riacquisto contro gruppo di controllo |
| 6 | **Accessori e ricambi** | Ha comprato una macchina; non ha comprato i consumabili collegati (reti, lame, olio, teli) | Demand Gen o Shopping sui consumabili | Catalogo con set di prodotti per i consumabili | Ricavi da accessori per cliente |
| 7 | **Professionisti** | Più ordini all'anno, valore alto, categorie da lavoro (edilizia, campo, trattore) | Seme dedicato e messaggi diversi | Pubblico dedicato | Profitto per cliente nel tempo |
| 8 | **Carrelli abbandonati di alto valore** | Remarketing GA4 su carrelli sopra una soglia | Remarketing solo sopra soglia, invece delle liste per recency di oggi | Idem | Recupero contro controllo |

### Ordine di lavoro
1. **Prerequisiti:** export ordini dal gestionale con margine e resi, chiave d'ordine uguale a GA4, verifica del consenso al marketing della lista clienti. Intanto si corregge `item_category` nel data layer.
2. **Prima i segmenti 1 e 2.** Sono quelli che spostano più soldi: smettere di pagare per chi compra comunque, e cercare clienti come i migliori invece che come tutti. Il segmento 1 si può provare subito con la lista che c'è già, estendendo l'obiettivo nuovi clienti a 1-2 PMax a profitto.
3. **Poi il 5**, prima della stagione primaverile (lista pronta a febbraio). Ha un gruppo di controllo naturale: chi è in lista e non riceve l'annuncio.
4. **Poi 3, 4, 6, 7, 8**, uno alla volta, ciascuno con la sua baseline.

### Cosa non fare
- Non mettere il margine o altri dati economici nelle liste inviate alle piattaforme.
- Non caricare liste senza consenso al marketing verificato.
- Non frazionare le campagne per segmento: i segmenti entrano come segnali, esclusioni e valori, non come nuove campagne.
- Non attivare più segmenti insieme: non si capirebbe quale ha funzionato.

### Domande in più per il cliente
- Il gestionale ha il margine per riga d'ordine e i resi con data e importo?
- Esiste un identificativo cliente stabile (email o codice) che lega ordini diversi della stessa persona?
- I clienti professionali sono marcati (partita IVA, fattura)?
