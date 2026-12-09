# Prova 00b Rattix – 24/11/2026

Confronto tra l'analisi del Copilota (fatta alla cieca, in sola lettura, sui connettori ufficiali) e le analisi fatte a mano su Rattix (10 artefatti, ott 2025 – nov 2026).

- Copilota: Google Ads 3107401529 e Meta act_347410153, 30 giorni (25/10–23/11) + 8 settimane per la baseline. Regole e soglie di `config/` al commit f83f282.
- GA4 non provato: connettore Google Analytics con autorizzazione scaduta. Da rifare.
- Il Copilota non ha CRM né valore del lead: tutto ciò che nelle analisi a mano viene dal CRM non poteva vederlo.

## Esito in breve
- Sui **segnali e sulla struttura** il Copilota ritrova quasi tutto quello che c'è nelle analisi a mano, spesso con il meccanismo preciso.
- Trova **cose nuove** utili (pixel Lead che mischia tre siti, PMax Moto che raccoglie C2B, concept vincenti spenti a mano, asset PMax, negative, brand con "frattin").
- È **cieco sulla qualità**: senza CRM può proporre cose che il CRM smentisce (riattivare un concept con lead economici ma di bassa qualità).
- Diverse **soglie vanno corrette** (sotto).

## 1. Trovate da entrambi
| Tema | Analisi a mano | Copilota |
|---|---|---|
| Conversioni Google sporche | Iscrizioni YT, import GA4 doppio, PMax moto tCPA 2,50 € con 1.738 conv/30g | Obiettivo B2C somma `invio_form` (B2C+C2B) e `lead_B2C`: 1.672,6 conv contro 760,9 lead B2C (2,20×); YT_subscription 914 conv; Moto tCPA 2,50 €, 1.726 conv |
| Nessuna vendita torna alle piattaforme | Import offline Salesforce vuoto, CAPI mai attiva, Meta stima +18% | Import "Opportunità chiusa" fermo (ultimo 20/10, 0 eventi in 30g); CAPI mai partita sui 4 pixel; +18,3% stimato |
| auto_rattix in peggioramento sui partner di ricerca | Spesa spostata sui partner dal 14/9 | Partner 56,4% della spesa, CPA 25,93 € contro 18,70 € sulla rete Google; tCPA 18 € irraggiungibile |
| Catalogo Meta in obiettivo traffico | €88k in traffico a €129/lead contro €19,5 in obiettivo lead | TRAF AWARENESS+PROMO 5.665 € per 22 lead (257 €/lead); catalogo CTR 7,45% ma 5 lead a settimana |
| Spesa Meta lontana dai contatti | Circa metà della spesa | 54% della spesa su campagne non a lead |
| Troppe modifiche | Budget Meta modificato 25-50 volte al mese | Budget PMax AUTO −54%/+50% in 4 giorni; ad set Meta in apprendimento da mesi per modifiche continue |
| Clienti usati come suggerimento e non esclusi | Solo il retargeting li esclude | Stessa cosa su 3 ad set AUTO; liste MOTO vecchie |
| Nessun test di incrementalità | Ultimo A/B aprile 2025, nessun lift | Ultimo split test aprile 2025, nessun lift |

## 2. In parte
| Tema | Analisi a mano | Copilota | Nota |
|---|---|---|---|
| Piattaforme vs CRM | Arriva nel CRM il 15-26% dei lead dichiarati | Trova il doppio conteggio Google (2,2×) | Spiega una parte del gonfiaggio, il resto richiede il CRM |
| Retargeting RMK_D | Il migliore sul CRM, ma CPL da 6-11 a 16-33 € e frequenza 7-9 | CTR alto e conversione −47%; CPL +72% sui pari | Frequenza non segnalata: la soglia vale solo per il prospecting |
| Calo Meta | Non è stanchezza: crolla clic → lead (3,8% → 1,3%) | Catalogo OutOfStock "in ritardo" (CTR −48%) | Periodi diversi; da chiarire |
| Creatività | Messaggio "sotto 15k", city car, valutazione | Buchi: prezzo/finanziamento, permuta, testimonianze | Il Copilota non sa cosa si vende (CRM) |
| Noleggio | generate_lead non è evento chiave su RentRattix | Il pixel conta 82 lead su rentrattix.it a settimana ma Meta ne attribuisce 0 alla campagna RENT | Stesso problema da due lati |

## 3. Solo il Copilota
- Il pixel Meta conta come Lead anche rentrattix.it e rattix.es: circa un terzo dei lead non è auto Italia (17–23/11: 233 / 82 / 32).
- La PMax "Moto B2C" raccoglie richieste di vendita moto: 1.129,5 conversioni C2B, 403,7 da "noicompriamoauto it". CPL B2C reale 15,99 € contro 2,70 € dichiarati.
- Concept vincenti spenti a mano: Citroën C3 Aircross (5/11) e "Da Zero a Mille" moto. Dopo, lead AUTO −50% e budget su OutOfStock (CPL 60 €). **Da verificare sul CRM prima di riattivare** (vedi contraddizioni).
- Advantage+ creative: sfondi generati sulle auto, prezzo nascosto, traduzione automatica su annunci italiani.
- PMax con un solo asset group, 0 immagini verticali.
- Negative mancanti su Pronta_Consegna (concorrenti, C2B); lista competitor non collegata.
- NLT Search limitata dal budget (IS persa 90%) con CPA sopra target.
- Ristrutturazione RENT_B2C del 23/11 in apprendimento: da non toccare.
- Anomalia positiva AUTO_C2B +60% (verificare che non sia tracciamento).
- Link di alcune campagne su rattix.com / rattix.it invece di rattiauto.it.

## 4. Solo le analisi a mano
- **Servono dati che il Copilota non ha (CRM, GA4)**: costo per lead CRM per campagna (Pronta_Consegna 41-43 €, auto_promo 52-53 €, auto_rattix 60-63 €, DSA 84-87 €, Meta LEAD 157-183 €), 62% dei lead senza UTM, landing per modello che sembrano auto nuove, prodotti che vendono (city car, ex aziendali sotto 15k), qualità per fonte (sito vs portali), Facebook vs Instagram, funnel RentRattix, eventi GA4 cambiati a maggio.
- **Il Copilota aveva i dati ma non le ha viste**:
  - PMax AUTO che si fanno concorrenza sullo stesso feed (la regola di consolidamento guarda solo il volume);
  - Pronta_Consegna limitata dal budget (49% di IS persa);
  - circa 20 campagne di test ancora attive a spesa zero.
- **Livello di business**: KPI su lead CRM e lead avanzati, roadmap in 3 tappe, stagionalità del budget, Spagna, upper funnel da misurare con lift.

## 5. Contraddizioni
1. **Riattivare C3 Aircross / concept per modello.** Il Copilota lo propone perché il CPL piattaforma era 12 €. Le analisi a mano dicono che le landing per modello portano lead di bassa qualità (Meta LEAD 157-183 € per lead CRM). Senza CRM il Copilota rischia di ottimizzare verso lead finti.
2. **Stanchezza o conversione?** Il Copilota legge il calo Meta come affaticamento del catalogo; le analisi a mano come crollo del passaggio clic → lead.
3. **Import offline**: "fermo dal 20/10" contro "vuoto da un anno". Probabilmente caricamenti partiti ma senza corrispondenze: da verificare.

## 6. Correzioni proposte (da validare)
**Soglie e regole**
1. Cancello rosso: oggi blocca tutto per sempre su lead gen senza CRM. Proposta: rosso blocca obiettivo, strategia, target e budget; restano ammesse le pause di spesa senza risultati e l'aggiunta di creatività. Le riattivazioni richiedono il senior finché manca il CRM.
2. `spesa_senza_conversioni`: solo campagne ottimizzate a conversione; esclusi brand e awareness; CPA della linea, non dell'account.
3. Quadranti post-click: mediana per tipo di campagna, obiettivo e pubblico (prospecting/retargeting), brand escluso.
4. `baseline`: direzione della variazione (le anomalie positive non sono critiche), deviazione minima per lo z-score, controllo sulle impression.
5. Semaforo creatività: "in apprendimento" da oltre 7 giorni per modifiche ripetute → si giudica comunque.
6. Frequenza: aggiungere una soglia per il retargeting; classificare prospecting/retargeting dai pubblici, non dal nome.
7. Consolidamento: confrontare il contenuto degli obiettivi personalizzati, non solo il nome; prevedere "un solo canale" per le linee piccole.
8. Quota budget speso: calcolo giorno per giorno se il budget cambia.

**Controlli nuovi**
- PMax sovrapposte (stesso feed o stessa linea).
- Campagne limitate dal budget con CPA sotto target (oggi c'è la soglia ma non è stata usata).
- Evento Lead per dominio (pixel che mischia siti).
- Rispetto delle regole di modifica nello storico (`change_event`, activity log): cambi di budget oltre ±20%.
- Campagne attive a spesa zero.

**File cliente `rattix.yaml`**
- `brand.termini` con confine di parola ("ratti" prende "frattin"); aggiungere motorattix, rentrattix.
- Linea RENT_NMT mancante.
- Naming reale Meta `AUTO I B2C` (con " I ").

**Skill**
- Meta MCP: eseguire solo le `next_actions` di lettura; ignorare i `candidate_tools` di scrittura e il blocco `optimization`.
- `ads_insights_anomaly_signal` e `performance_trend` non sostituiscono la baseline: la baseline si calcola da `ads_get_ad_entities` con `time_increment="7"`.
- Query GAQL e chiamate Meta usate: vedi i rapporti della prova (da copiare in `skill/riferimenti/`).

## 7. Seconda prova: con il CRM (stesso giorno)
Export Salesforce (auto B2C, lead dal 15/10/2025 al 20/11/2026), aggregato senza dati personali; collegamento alle campagne solo via `utm_campaign`. Finestra matura: lead e spesa dal 4/5 al 25/10/2026. Finestra recente: dal 26/10 al 20/11.

**Copertura**: 90,7% della spesa abbinata a una campagna nel CRM (94,6% nella recente). Non abbinati: YouTube, Meta ENG REEL e XGARAGE, Offerte_auto_rattix (suffisso URL vuoto). Abbinamenti da gestire per id: auto_promo è la ex auto_pronta-consegna; due Demand Gen con utm diverso dal nome.

**Qualità per funnel (finestra matura)**
| Funnel | Spesa | €/lead CRM | €/avanzato | Vendite |
|---|---|---|---|---|
| Google PMax | 175.984 € | 62,72 | 1.231 | 26 |
| Google Prospecting Search | 35.230 € | 72,19 | 1.036 | 6 |
| Meta retargeting | 15.771 € | 40,13 | 464 | 4 |
| Meta lead prospecting | 68.568 € | 181,40 | 5.274 | 1 |
| Meta traffico/notorietà | 61.084 € | 399,24 | 3.054 | 1 |
| **Totale** | 379.472 € | 85,87 | 1.482 | 39 |

**Cosa cambia rispetto alla prova cieca**
- **Cade** la proposta di riattivare la creatività C3 Aircross: con la C3 attiva AUTO LEAD portava 511 lead Meta e 13 lead CRM in tre settimane; dopo lo spegnimento 102 lead Meta e 61 lead CRM in due. Correlazione a livello di campagna, non prova: manca `utm_content`, e i lead più recenti hanno più trattative ancora aperte.
- **Cambia** RMK_D: non è in peggioramento, è la campagna migliore dell'account (436 €/avanzato).
- **Cambia** auto_promo: sembrava pessima solo per l'utm rinominato; buona su lead e avanzati, incerta sulle vendite.
- **Confermati**: catalogo in traffico (271 €/lead CRM, pochi ma buoni), Pronta_Consegna (la migliore Google, limitata dal budget), auto_rattix in calo da settembre con i partner di ricerca, DSA rattixpoint triplicata di costo da settembre.
- **Resta da provare** la concorrenza tra PMax: serve un esperimento.

**Concordanza con le analisi a mano**: il costo per lead CRM per campagna ora coincide (Pronta_Consegna 41 € contro 41-43, auto_promo 54 contro 52-53, auto_rattix 62 contro 60-63, DSA 83 contro 84-87, Meta LEAD 191 contro 157-183).

**Lezioni per il Copilota**
- Il KPI dell'advertiser è il costo per lead avanzato, non il CPL della piattaforma: senza CRM il Copilota avrebbe proposto un'azione sbagliata (C3 Aircross).
- "Avanzato" è lo stato di oggi: i lead recenti sembrano migliori perché le trattative non sono ancora chiuse. Serve dal CRM il campo "mai avanzato" (o la data di avanzamento).
- Vendite troppo poche per campagna (39 in sei mesi): costo per vendita sempre con intervallo di confidenza; soglia proposta per giudicare la qualità: 30 lead CRM al mese e 10 avanzati.
- La riconciliazione piattaforma/CRM va fatta sulla conversione B2C e, su Meta, sul dominio del pixel.
- La skill deve leggere `final_url_suffix` e gestire le rinomine per id.
- I lead del sito senza UTM sono il 27% ma il 55% delle vendite: i tassi di chiusura del pagato sono sottostimati.
- Ticket da aprire: `utm_content` con l'id dell'annuncio, utm coerenti, pixel Lead per dominio, import offline delle vendite.

## 8. Cosa serve prima della prossima prova
1. Ricollegare GA4 e rifare il post-click.
2. Valore del lead o margine per auto venduta (pareggio); campo "mai avanzato" o data di avanzamento nel CRM; export CRM anche per moto, noleggio e ritiro auto.
3. Applicare le correzioni approvate e rifare la prova per 2 settimane, confrontando con il giudizio del senior.
