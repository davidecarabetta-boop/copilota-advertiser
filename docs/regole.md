# Le regole del Copilota

*Generato da `scripts/regole_doc.py` il 06/12/2026 da `config/regole.yaml`, `config/soglie.yaml` e `config/diagnosi.yaml`. Non modificarlo a mano: si cambiano quei file e si rigenera.*

I numeri sono valori di partenza da calibrare sui clienti pilota, salvo i vincoli ufficiali delle piattaforme (sezione 6). Le soglie si possono cambiare per cliente in `config/clienti/<cliente>.yaml`.

**Come si legge:** il Copilota prima controlla i **segnali** (sezione 2). Se sono rotti, l'unica cosa da fare è il ticket. Poi applica le **regole di proposta** (sezione 4): propone un'attività solo se tutte le condizioni sono vere e nessuna esclusione vale. Ogni attività ha un **livello** (sezione 3): chi può farla o chi decide. I **guardrail** (sezione 1) valgono sempre.

## 1. Guardrail: valgono sempre

| Nome | Come funziona |
|---|---|
| `blocco_se_segnali_rossi` | Con i dati rotti (segnale rosso bloccante) l'unica azione ammessa è aprire un ticket al team analytics. |
| `segnali_rossi` | Con un rosso si apre sempre il ticket. Bloccate: `strategia_obiettivo_valore`, `target_offerta`, `budget_giornaliero`, `struttura_campagne`, `esclusioni_pubblico_posizionamenti`, `esperimenti_test`, `brand_exclusion`, `cambio_url_finale`. Ammesse: `pausa_riattivazione`, `negative_keyword`, `aggiunta_creativita_asset`, `nuovo_rsa`, `miglioramenti_advantage_creative`. Riattivare un oggetto spento: `serve_senior`. *Scritta, non ancora letta dal codice.* |
| `senza_qualita_crm` | Senza dati CRM collegati: riattivare un oggetto è `serve_senior` e ogni attività avvisa che la qualità dei lead non è verificata. |
| `blocco_se_in_apprendimento` | Nessuna modifica a campagne o ad set in apprendimento. Eccezione: pausa d'emergenza approvata dal senior. |
| `blocco_se_in_test` | Nessuna modifica agli oggetti coinvolti in un test in corso. |
| `blocco_chiusura_anticipata_test` | Un test non si chiude prima della fine prevista. |
| `valori_liberi_specialist` | Lo specialist conferma o scarta le proposte: non digita valori suoi. |
| `anteprima_obbligatoria` | Prima di ogni modifica si vede il confronto prima / dopo. |
| `conferma_doppia_reset_apprendimento_meta` | Su Meta, se la modifica può far ripartire l'apprendimento, serve una seconda conferma. |
| `annulla_entro_giorni` | Ogni modifica si può annullare entro 7 giorni. |
| `max_modifiche_per_account_al_giorno` | Al massimo 10 modifiche per account al giorno. |
| `linee_guida_brand_vincolanti` | Le linee guida del brand del cliente sono vincoli, non suggerimenti. |

## 2. Segnali (il cancello)

Controlli su ogni account. **Rosso bloccante** = l'unica attività è il ticket; gli altri rossi e i gialli diventano attività o avvisi.

| Nome | Piattaforma | Come funziona |
|---|---|---|
| Dati presenti | Entrambe | Senza dati dell'account non si giudica niente. |
| Stato del tracciamento | Entrambe | Lo stato inserito a mano (pagina Tracciamento). Se manca, i controlli che ne dipendono restano «da verificare». |
| Enhanced Conversions | Google Ads | Attive = verde. Non attive = giallo: Google vede meno conversioni di quelle reali. |
| CAPI | Meta | Attiva e con copertura almeno 80% = verde, altrimenti giallo o rosso. |
| Consent Mode v2 | Google Ads | Assente = rosso bloccante. Consenso sceso di oltre 10 punti = giallo. |
| Conversione principale / di ottimizzazione | Entrambe | Si deve ottimizzare su lead buoni, non su conversioni qualsiasi. Nella lead gen, senza qualità dal CRM = rosso. Caricamento della qualità fermo da più di 7 giorni = rosso. |
| Conversioni non-lead | Entrambe | Quota di conversioni contate che non sono lead: oltre 5% giallo, oltre 30% rosso. |
| Campagne a conversione | Entrambe | Quali campagne ottimizzano sulle conversioni: le altre (traffico, copertura) non si giudicano sulle conversioni. |
| Andamento conversioni | Entrambe | Ultimi 7 giorni contro prima: calo oltre 70% = rosso. Zero conversioni ieri con spesa di almeno 2 CPA = rosso. Se un oggetto messo in pausa portava almeno il 50% delle conversioni, la causa è quella e non il tracciamento. |
| Riconciliazione con CRM | Entrambe | Conversioni della piattaforma contro il CRM negli ultimi 30 giorni: scarto oltre 10% giallo, oltre 30% rosso, piattaforma almeno 2 volte il CRM = rosso (doppio conteggio). |
| Qualità dei lead | Entrambe | Contratti (o qualificati) sui lead, solo su lead maturi da 30 giorni: ultimi 30 giorni contro i 90 prima, con almeno 50 lead. Calo oltre 30% = rosso. |
| Caricamento offline vs CRM | Entrambe | Qualificati nel CRM non caricati sulla piattaforma: oltre 20% = giallo. |
| Customer Match / pubblico clienti | Entrambe | Aggiornato da più di 30 giorni = giallo. |
| Conversioni per campagna (volume) | Entrambe | Conversioni negli ultimi 30 giorni contro la soglia della strategia — Google: MAXIMIZE_CONVERSIONS 15, TARGET_CPA 30, MAXIMIZE_CONVERSION_VALUE 15, TARGET_ROAS 30; Meta: 30; altrimenti 30. Si giudica dopo almeno 7 giorni. Max conversioni/valore con un target vale come CPA/ROAS target. Le campagne Brand non contano. «Si possono accorpare» compare solo se c'è un gruppo davvero accorpabile. |

## 3. Azioni e chi decide

Ogni modifica possibile, con il livello: l'**advertiser** esegue, lo **specialist** decide KPI, budget e target, il **senior** approva le modifiche delicate.

| Nome | Livello | Piattaforme | Limiti |
|---|---|---|---|
| `pausa_riattivazione` | Puoi farlo (advertiser) | Google Ads, Meta | solo se proposta dal tool; la riattivazione passa al senior con Segnali rossi o senza qualità CRM (vedi guardrail) |
| `negative_keyword` | Puoi farlo (advertiser) | Google Ads | solo termini proposti; controllo contro keyword attive |
| `brand_exclusion` | Serve il senior | Google Ads | — |
| `aggiunta_creativita_asset` | Puoi farlo (advertiser) | Google Ads, Meta | si aggiunge, non si sostituisce dentro un annuncio esistente |
| `cambio_url_finale` | Serve il senior | Google Ads, Meta | solo verso pagine verificate dal modulo post-click (coerenti, funzionanti, tracciate) |
| `nuovo_rsa` | Puoi farlo (advertiser) | Google Ads | gli RSA esistenti non si modificano: se ne crea uno nuovo |
| `miglioramenti_advantage_creative` | Puoi farlo (advertiser) | Meta | solo nella direzione delle linee guida del brand |
| `budget_giornaliero` | Decide lo specialist | Google Ads, Meta | ±20% per volta; poi 7 giorni di attesa; oltre: Serve il senior |
| `target_offerta` | Decide lo specialist | Google Ads, Meta | ±15% per volta; poi 14 giorni di attesa |
| `strategia_obiettivo_valore` | Serve il senior | Google Ads, Meta | richiede segnali verdi |
| `struttura_campagne` | Serve il senior | Google Ads, Meta | il tool crea la bozza in pausa, il senior la attiva |
| `esclusioni_pubblico_posizionamenti` | Serve il senior | Google Ads, Meta | — |
| `esperimenti_test` | Serve il senior | Google Ads, Meta | — |
| `conversioni_capi_offline_customer_match` | Vietato | — | scrittura solo dalle pipeline del team analytics; il Copilota le legge e le analizza (stato, date, volumi, match rate, uso) e apre il ticket |
| `fatturazione_accessi_impostazioni_account` | Vietato | — | non esposte né in interfaccia né in MCP |
| `eliminazione` | Vietato | — | si mette in pausa, non si elimina |

## 4. Regole di proposta

Le attività che il Copilota propone da solo. Si propone solo se **tutte** le condizioni sono vere e **nessuna** esclusione vale; nella scheda, «Perché te lo propongo» le mostra.

### `accorpa_campagne` — Accorpare campagne con pochi dati

**Livello:** Serve il senior · **Stato:** confermata 2026-11-22

Sotto le soglie di volume lo Smart Bidding ha pochi esempi e le offerte oscillano. Si accorpano solo campagne che fanno la stessa cosa: stesso prodotto, stesso tipo, stessa zona, stessa conversione. Altrimenti si mischiano budget e pubblici diversi.

**Si propone solo se:**
- Ogni campagna del gruppo fa meno delle conversioni minime al mese (soglie.yaml)
- Stessa linea di business (es. AUTO_B2C con AUTO_B2C)
- Stesso tipo di campagna (Search con Search, PMax con PMax)
- Stessa strategia di offerta
- Stessa zona geografica (es. Lombardia con Lombardia)
- Almeno due campagne nel gruppo: una sola non si accorpa

**Non si propone se:**
- È una campagna Brand: resta separata
- Una campagna è in un test o in apprendimento
- Il budget è deciso per zona o punto vendita dal cliente (config del cliente)

**Come si fa:**
1. Tieni la campagna con più conversioni: è quella che resta
2. Search: sposta gruppi di annunci e keyword dell'altra nella campagna che resta; PMax: sposta gli asset group
3. Budget della campagna che resta = somma dei due budget
4. Non cambiare strategia né target nella stessa settimana
5. Metti in pausa l'altra campagna (non eliminarla)

**Verifica:** dopo 14 giorni — Conversioni a settimana almeno pari alla somma di prima e costo per conversione entro +20%

### `campagna_fuori_kpi` — Segnalare allo specialist una campagna fuori KPI

**Livello:** Decide lo specialist · **Stato:** confermata 2026-11-22

I KPI li decide lo specialist per piattaforma e linea. Se una campagna costa più del KPI per lead, per lead qualificato o per contratto, lo specialist deve saperlo con i numeri: decide lui se cambiare budget, target o campagna. Il Copilota non sposta budget da solo.

**Si propone solo se:**
- Lo specialist ha inserito i KPI per questa piattaforma e linea
- Per i KPI di qualità: dati CRM su lead di almeno 30 giorni, nello stesso periodo della spesa
- La campagna supera almeno un KPI di costo (oltre la tolleranza in soglie.yaml)
- La campagna ha abbastanza lead per giudicarla (soglie.yaml)
- La campagna pesa almeno il 10% della spesa della piattaforma

**Non si propone se:**
- La campagna è in un test o in apprendimento

**Come si fa:**
1. Mostra la scheda allo specialist: ha già i numeri e il confronto con i KPI
2. Lo specialist decide: budget, target, pubblico o creatività
3. Se cambia il budget: al massimo il 20% alla volta, poi 7 giorni di attesa
4. Se la campagna è prospecting, il budget non va spostato sul retargeting: vive del traffico che il prospecting porta

**Verifica:** dopo 14 giorni — La campagna rientra nei KPI dello specialist

### `campagna_sotto_pareggio` — Segnalare allo specialist una campagna e-commerce sotto il pareggio

**Livello:** Decide lo specialist · **Stato:** bozza 2026-11-29

Per un e-commerce il business è il margine, non il ROAS della piattaforma. Se il fatturato che GA4 dà alla campagna, moltiplicato per il margine di contribuzione, non copre la spesa, ogni euro speso costa più di quanto rende. GA4 conta l'ultimo clic ed è prudente: lo specialist decide guardando anche quanto si attribuisce la piattaforma.

**Si propone solo se:**
- Il file cliente ha il margine (blocco economia)
- La campagna ha abbastanza ordini GA4 nel periodo (soglie.yaml → valore.ordini_min)
- Il ROAS sul fatturato GA4 è sotto il ROAS di pareggio
- La campagna pesa almeno il 10% della spesa dell'account

**Non si propone se:**
- La campagna è in un test o in apprendimento

**Come si fa:**
1. Mostra la scheda allo specialist: spesa, fatturato GA4, margine stimato e quanto si attribuisce la piattaforma
2. Lo specialist decide: target ROAS, budget, prodotti nel feed o niente (se la campagna porta clienti nuovi che valgono nel tempo)
3. Se cambia il target: al massimo il 15% alla volta, poi 14 giorni di attesa
4. Se il margine nel file cliente non è confermato, prima si conferma quello

**Verifica:** dopo 14 giorni — La campagna torna sopra il pareggio o lo specialist ha scritto perché la tiene

### `volume_sotto_kpi` — Segnalare allo specialist che i lead sono sotto il volume richiesto

**Livello:** Decide lo specialist · **Stato:** confermata 2026-11-22

Lo specialist fissa quanti lead servono al cliente ogni mese. Se una piattaforma e linea ne porta meno, va deciso se aumentare budget, allargare il pubblico o cambiare campagne.

**Si propone solo se:**
- Lo specialist ha inserito il volume di lead al mese per questa piattaforma e linea
- Negli ultimi 30 giorni i lead sono sotto il volume richiesto (oltre la tolleranza)

**Come si fa:**
1. Mostra la scheda allo specialist
2. Prima di aumentare il budget controlla che le campagne siano dentro i KPI di costo

**Verifica:** dopo 30 giorni — Lead del mese vicini al volume richiesto

### `riattiva_oggetto` — Riattivare un ad set o una campagna in pausa da cui dipendevano i lead

**Livello:** Serve il senior · **Stato:** confermata 2026-11-22

Se un oggetto che portava la maggior parte dei lead viene messo in pausa e non c'è un sostituto che consegna, la campagna si ferma.

**Si propone solo se:**
- Portava almeno metà delle conversioni nei 14 giorni prima della pausa
- È ancora in pausa
- Dopo la pausa le conversioni sono crollate (soglie.yaml)
- Secondo il CRM la sua campagna rispetta il KPI dello specialist di costo per lead qualificato (se manca il CRM o il KPI, decide il senior)

**Non si propone se:**
- La pausa è di più di 30 giorni fa: la situazione è cambiata

**Come si fa:**
1. Riattivalo così com'era: stesso budget, pubblico e annunci
2. Chiedi a chi l'ha messo in pausa se era una scelta (test, stagionalità)

**Verifica:** dopo 3 giorni — Le conversioni tornano vicino al livello di prima della pausa

### `conversioni_secondarie` — Rendere secondarie le conversioni che non sono lead

**Livello:** Serve il senior · **Stato:** confermata 2026-11-22

La piattaforma cerca persone simili a quelle che convertono: se conta iscrizioni a YouTube o visite come conversioni, porta iscritti e visitatori, non clienti.

**Si propone solo se:**
- Almeno il 5% delle conversioni contate non sono lead o vendite (soglie.yaml)
- Nessun problema aperto su tracciamento e qualità dal CRM (regola strategia_obiettivo_valore)

**Non si propone se:**
- L'account ha un test in corso sulle conversioni

**Come si fa:**
1. Google Ads › Obiettivi › Conversioni: imposta come secondarie le azioni indicate
2. Non eliminarle: restano visibili nei report
3. Nella stessa settimana non cambiare target o budget: il calo di 'conversioni' è voluto

**Verifica:** dopo 14 giorni — Costo per lead del CRM stabile o in calo

### `nuove_creativita` — Aggiungere creatività con messaggi e formati diversi

**Livello:** Puoi farlo (advertiser) · **Stato:** confermata 2026-11-22

Meta trova persone diverse solo con creatività davvero diverse: stesso messaggio e stesso formato con un prodotto diverso raggiungono lo stesso tipo di persone.

**Si propone solo se:**
- Concept, messaggi o formati attivi sotto i minimi (soglie.yaml)
- La campagna ottimizza per lead o vendite

**Non si propone se:**
- La campagna non spende
- La campagna ha ad set in apprendimento o in test: aggiungere annunci li fa ripartire *(indicazione Meta)*

**Come si fa:**
1. Prepara i concept che mancano nella mappa della diversità
2. Caricali nella stessa campagna, senza creare nuovi ad set

**Verifica:** dopo 14 giorni — Copertura e costo per lead del CRM

### `rinnova_creativita` — Rinnovare una creatività che si sta stancando

**Livello:** Puoi farlo (advertiser) · **Stato:** confermata 2026-11-22

Quando le stesse persone vedono troppe volte lo stesso annuncio, il tasso di clic scende e i costi salgono: Meta restringe il pubblico. Va preparata una nuova versione prima che i risultati crollino.

**Si propone solo se:**
- Segnali di stanchezza (soglie.yaml): CTR sceso di almeno il 20% dal suo picco con frequenza o copertura nuova in peggioramento, oppure frequenza a 7 giorni oltre 3
- Il concept è attivo da più di 7 giorni

**Non si propone se:**
- La campagna ha ad set in apprendimento o in test *(indicazione Meta)*

**Come si fa:**
1. Prepara una nuova versione dello stesso concept: stesso messaggio, immagine e frase d'attacco nuove
2. Caricala nello stesso ad set, accanto alla vecchia
3. Quando la nuova ha almeno 7 giorni di spesa, metti in pausa la vecchia

**Verifica:** dopo 14 giorni — CTR della nuova versione vicino al picco della vecchia e frequenza sotto 3

### `apprendimento_bloccato` — Sbloccare un ad set fermo in apprendimento

**Livello:** Decide lo specialist · **Stato:** proposta 2026-11-27

Un ad set in apprendimento si protegge per i primi giorni. Se non arriva a circa 50 risultati nella settimana dopo l'ultima modifica significativa, Meta lo mette in «Apprendimento limitato» e da lì non esce da solo: proteggerlo lo lascia fermo. Su Google lo stato «Apprendimento» dura al massimo 7 giorni: se il dato dice di più, il dato non torna.

**Si propone solo se:**
- L'oggetto è in apprendimento
- È in «Apprendimento limitato», o in apprendimento da più dei giorni in soglie.yaml (Meta 14, Google 7)

**Non si propone se:**
- L'oggetto è in un test in corso

**Come si fa:**
1. Guarda quanti risultati fa a settimana contro i circa 50 che servono
2. Scegli una leva, una sola: più budget (a passi del 20%), pubblico più ampio, unire ad set simili, un evento di ottimizzazione più frequente
3. Dopo la modifica aspetta una settimana prima di cambiare altro

**Verifica:** dopo 7 giorni — L'ad set esce dall'apprendimento o i risultati a settimana salgono verso 50

### `problema_post_click` — Problema dopo il clic, ticket al team sito

**Livello:** Puoi farlo (advertiser) · **Stato:** proposta 2026-11-27

Se le persone cliccano ma non convertono, l'annuncio funziona: il problema è la pagina, il modulo, la velocità o il tracciamento della conversione. Cambiare budget, target o annunci non lo risolve e fa perdere i dati che l'algoritmo ha già. Lo sistema il team sito/CRO.

**Si propone solo se:**
- La campagna ha abbastanza clic per giudicarla (soglie.yaml)
- CTR sopra la mediana delle campagne dello stesso tipo di almeno il 20% con conversione sotto di almeno il 30%, oppure conversione giù di almeno il 30% negli ultimi 7 giorni con CTR stabile (±15%)

**Non si propone se:**
- È una campagna Brand: CTR e conversione non si confrontano con le altre
- La campagna è in un test o in apprendimento

**Come si fa:**
1. Copia il testo del ticket e mandalo al team sito/CRO: numeri e campagna sono già dentro
2. Apri la pagina di destinazione da mobile e prova a compilare il modulo
3. Sulle campagne non cambiare niente finché il team sito non risponde

**Verifica:** dopo 14 giorni — Il tasso di conversione torna vicino alla mediana o al livello di prima

### `negative_dai_termini` — Aggiungere negative dai termini di ricerca che spendono senza convertire

**Livello:** Puoi farlo (advertiser) · **Stato:** in attesa dei dati

Le ricerche che non c'entrano con quello che si vende consumano budget e insegnano all'algoritmo il cliente sbagliato. Su Rattix le PMax auto prendevano ricerche di vendita auto e di noleggio, che sono altre linee.

**Non scatta ancora. Serve:** Termini di ricerca degli ultimi 30 giorni per campagna (Search) e categorie di ricerca delle PMax.

**Intanto, in chat:** Con l'MCP di Google Ads leggi i termini di ricerca degli ultimi 30 giorni di questa campagna. Elenca quelli con spesa almeno 2 volte il CPA target e zero conversioni, e quelli di un'altra linea del cliente. Escludi il brand e le keyword attive. Dammi la lista pronta da incollare come negative.

**Si propone solo se:**
- Il termine ha speso almeno 2 volte il CPA target della campagna senza conversioni
- Oppure il termine cerca un'altra linea del cliente (perimetro.linee) o un'intenzione che non si vende (lavoro, usato gratis, recensioni)

**Non si propone se:**
- Il termine contiene il brand del cliente
- Il termine è anche una keyword attiva in un'altra campagna

**Come si fa:**
1. Lista pronta da incollare: termine, corrispondenza (a frase o esatta), livello (campagna o account)
2. Sulle PMax le negative vanno a livello di account o nella lista condivisa
3. Controlla che la negativa non blocchi una keyword attiva

**Verifica:** dopo 14 giorni — La spesa sui termini esclusi è a zero e il CPA della campagna non è salito

### `brand_in_pmax` — Misurare quanto brand prende la PMax, e se escluderlo

**Livello:** Serve il senior · **Stato:** in attesa dei dati

Chi cerca il nome del cliente lo trova comunque. Se la PMax si prende quelle conversioni, il suo ROAS sembra migliore di quello che porta davvero. Escludere il brand cambia cosa impara l'algoritmo: si decide con il senior, meglio con un esperimento.

**Non scatta ancora. Serve:** Categorie di ricerca delle PMax con conversioni; Termini del brand nel file cliente (brand.termini).

**Intanto, in chat:** Con l'MCP di Google Ads leggi le categorie di ricerca delle PMax degli ultimi 30 giorni. Dimmi che quota di conversioni e di valore viene da ricerche con il brand del cliente (con il confine di parola del file cliente) e se esiste una Search brand attiva.

**Si propone solo se:**
- Il file cliente ha i termini del brand
- Le ricerche brand portano più della quota in soglie.yaml (misurazione.quota_brand_in_pmax_alert_pct) delle conversioni della PMax
- C'è una campagna Search sul brand che può prendere quelle ricerche

**Non si propone se:**
- La PMax è in un test o in apprendimento

**Come si fa:**
1. Mostra al senior quota brand, conversioni e ROAS della PMax con e senza brand
2. Se il senior è d'accordo: esclusione del brand con un esperimento Google (metà traffico), non direttamente
3. Durante l'esperimento non toccare budget e target della PMax

**Verifica:** dopo 28 giorni — Conversioni totali dell'account (PMax + Search brand) uguali o più alte

### `clienti_esistenti_prospecting` — Limitare i clienti esistenti nelle campagne di prospecting

**Livello:** Serve il senior · **Stato:** in attesa dei dati

Le campagne per trovare clienti nuovi spesso spendono su chi è già cliente: costa poco e converte, ma non porta niente in più. Advantage+ permette di fissare un tetto alla spesa sui clienti esistenti.

**Non scatta ancora. Serve:** Spesa e risultati per segmento di pubblico (nuovi, coinvolti, clienti esistenti) delle campagne Advantage+; Elenco clienti caricato su Meta (stato e dimensione, mai il contenuto).

**Intanto, in chat:** Con l'MCP di Meta leggi la spesa delle campagne di prospecting degli ultimi 30 giorni per segmento di pubblico (nuovi, coinvolti, clienti esistenti). Dimmi che quota di spesa e di risultati va ai clienti esistenti e se c'è un tetto impostato.

**Si propone solo se:**
- Su Meta c'è una lista clienti aggiornata usata come definizione di cliente esistente
- In una campagna di prospecting i clienti esistenti prendono più del 20% della spesa

**Non si propone se:**
- La campagna è retargeting o fidelizzazione: lì i clienti esistenti sono il pubblico
- La campagna è in un test o in apprendimento

**Come si fa:**
1. Mostra al senior la quota di spesa sui clienti esistenti e il loro costo per risultato
2. Se il senior è d'accordo: tetto alla spesa sui clienti esistenti nelle impostazioni Advantage+ (non un'esclusione secca)
3. La lista clienti la carica il team analytics, il Copilota non la tocca

**Verifica:** dopo 14 giorni — Più risultati da nuovi clienti allo stesso costo

### `advantage_creative_e_brand` — Allineare i miglioramenti Advantage+ creative alle linee guida del brand

**Livello:** Puoi farlo (advertiser) · **Stato:** in attesa dei dati

Meta può cambiare da sola le creatività (sfondi generati, testo riscritto, musica, ritaglio). Alcuni clienti non li accettano: se le linee guida li vietano, vanno spenti; se sono permessi e spenti, si perde una leva gratuita.

**Non scatta ancora. Serve:** Impostazioni dei miglioramenti Advantage+ per ogni annuncio attivo; Linee guida del brand nel file cliente (brand.linee_guida).

**Intanto, in chat:** Con l'MCP di Meta leggi, per ogni annuncio attivo, quali miglioramenti Advantage+ creative sono accesi. Confrontali con le linee guida del brand nel file cliente e dimmi cosa va spento o acceso.

**Si propone solo se:**
- Il file cliente dice quali miglioramenti sono ammessi
- Un annuncio attivo ha un miglioramento acceso che le linee guida vietano, o spento uno che permettono

**Non si propone se:**
- L'annuncio è in un test

**Come si fa:**
1. Elenco degli annunci con il miglioramento da cambiare, uno per riga
2. Si cambia solo nella direzione delle linee guida
3. Se le linee guida mancano, si chiedono al cliente prima di tutto

**Verifica:** dopo 14 giorni — Gli annunci rispettano le linee guida e il costo per risultato non è peggiorato

### `rsa_debole` — Aggiungere un annuncio adattabile dove manca o è debole

**Livello:** Puoi farlo (advertiser) · **Stato:** in attesa dei dati

Un gruppo di annunci Search con un solo annuncio, o con efficacia «Scarsa», dà all'algoritmo pochi testi da combinare. Gli annunci esistenti non si toccano: se ne aggiunge uno nuovo, con titoli diversi davvero (angoli, non sinonimi).

**Non scatta ancora. Serve:** Annunci adattabili attivi per gruppo, con l'efficacia dell'annuncio.

**Intanto, in chat:** Con l'MCP di Google Ads elenca i gruppi di annunci Search attivi con meno di 2 annunci adattabili attivi o con efficacia «Scarsa», con la spesa degli ultimi 30 giorni.

**Si propone solo se:**
- Il gruppo ha meno di 2 annunci adattabili attivi, o uno con efficacia «Scarsa»
- Il gruppo ha speso negli ultimi 30 giorni

**Non si propone se:**
- La campagna è in un test o in apprendimento

**Come si fa:**
1. Claude prepara titoli e descrizioni con i limiti di caratteri e i segnaposto per i dati del cliente
2. Almeno 3 angoli diversi (prezzo, servizio, garanzia...) tra i titoli
3. L'advertiser lo crea in Google Ads; quelli vecchi restano

**Verifica:** dopo 14 giorni — Efficacia dell'annuncio almeno «Buona» e CTR del gruppo non sceso

### `landing_non_pertinente` — Cambiare la pagina di destinazione quando non è quella giusta

**Livello:** Serve il senior · **Stato:** in attesa dei dati

Un annuncio su un prodotto che porta alla home o a una categoria generica fa cercare di nuovo chi ha cliccato. Il post-click lo vede come clic senza conversioni. Cambiare l'URL fa ripartire la valutazione dell'annuncio: decide il senior.

**Non scatta ancora. Serve:** URL finali degli annunci attivi; Conversioni per pagina di destinazione da GA4.

**Intanto, in chat:** Per le campagne segnalate dal post-click leggi gli URL finali degli annunci attivi e, con GA4, le conversioni per pagina di destinazione. Dimmi quali annunci portano a una pagina generica e se c'è una pagina più pertinente.

**Si propone solo se:**
- La campagna è tra quelle segnalate dal post-click (clic ok, conversione bassa)
- L'annuncio parla di un prodotto o di un'offerta e porta a una pagina generica
- Esiste una pagina più pertinente, funzionante e tracciata

**Non si propone se:**
- Il ticket post-click dice che il problema è il sito (modulo, velocità): prima si sistema quello

**Come si fa:**
1. Mostra al senior annuncio, pagina di oggi e pagina proposta
2. Prima di cambiare: la pagina proposta si apre da mobile, ha il modulo o il carrello, è tracciata
3. Si cambia l'URL di un annuncio alla volta

**Verifica:** dopo 14 giorni — Il tasso di conversione dell'annuncio sale verso la mediana della campagna

### `proponi_esperimento` — Fare una decisione grossa come esperimento, non come modifica diretta

**Livello:** Serve il senior · **Stato:** in attesa dei dati

Alcune decisioni cambiano molto e non si leggono con un prima e dopo: escludere il brand dalle PMax, spegnere i partner di ricerca, accorpare campagne. Con un esperimento metà traffico resta com'è e il confronto è vero. Serve abbastanza volume.

**Non scatta ancora. Serve:** Volume di conversioni per campagna (c'è); Soglie dei test in soglie.yaml → test (ancora spente).

**Intanto, in chat:** Per questa proposta del senior dimmi se la campagna ha abbastanza conversioni per un esperimento Google (o un test A/B Meta) di 4 settimane con metà traffico, e come impostarlo.

**Si propone solo se:**
- C'è una proposta del senior su brand, reti o struttura
- La campagna ha abbastanza conversioni per un esperimento nei tempi delle soglie dei test

**Non si propone se:**
- Sulla stessa campagna c'è già un test
- Durante una promo: il risultato non sarebbe leggibile

**Come si fa:**
1. Proponi al senior l'esperimento al posto della modifica: metà traffico, durata dalle soglie
2. Durante l'esperimento non si tocca niente sulla campagna (guardrail blocco_se_in_test)
3. A fine esperimento il senior decide se applicarlo a tutto

**Verifica:** dopo 28 giorni — L'esperimento ha un risultato leggibile e il senior ha deciso

### `ticket_analytics` — Aprire un ticket al team analytics

**Livello:** Puoi farlo (advertiser) · **Stato:** confermata 2026-11-22

Problemi di dati (tracciamento, caricamento dal CRM) che l'advertiser non deve risolvere da solo.

**Si propone solo se:**
- Un controllo sui dati è rosso o giallo con una causa chiara

**Come si fa:**
1. Copia il testo pronto e mandalo al team analytics

**Verifica:** dopo 7 giorni — Il controllo torna verde

## 5. Creatività (Meta)

Ogni concept è confrontato con i suoi primi 7 giorni, non con una soglia fissa.

| Nome | Come funziona |
|---|---|
| Troppo presto | Attivo da meno di 7 giorni o ad set in apprendimento: non si giudica. |
| Prepara il cambio | CTR giù del 20% dal picco, frequenza a 7 giorni in salita (o oltre 3), copertura nuova in calo. |
| In ritardo | CTR giù del 30% o più, CPM in salita, CPA oltre il target del 20% per 3 giorni di fila. |
| Dati insufficienti | Meno di 1000 impressioni nella finestra: il CTR è troppo rumoroso. |
| «In salita» | Ultimi 7 giorni oltre il 10% sopra il periodo di confronto. |
| Nota | CPM in salita con CTR stabile = asta/stagionalità, non affaticamento |
| Diversità | Per campagna almeno 6 concept, 3 angoli e 2 formati; nessun concept sopra il 50% della spesa. |

## 6. Vincoli tecnici ufficiali delle piattaforme

Dalla documentazione ufficiale, con link e data di verifica; si ricontrollano ogni 3 mesi. **Bloccante** = i controlli automatici fermano la modifica (dalla fase 08; oggi l'oggetto va tra i «Non toccare» e non viene proposto).

### Google Ads

**`google.apprendimento_smart_bidding` — Cosa fa partire l'apprendimento dello Smart Bidding** · bloccante

- **Regola:** Lo stato «Apprendimento» parte solo con cambi strutturali: strategia di offerta nuova o riattivata, campagne, gruppi di annunci o keyword aggiunti o tolti dalla strategia, obiettivi di conversione cambiati in modo significativo. Dura al massimo 7 giorni. Budget, target, creatività e targeting non lo fanno partire.
- **Nel Copilota:** Nessun altro cambio strutturale su una campagna in «Apprendimento». I limiti su budget (±20% ogni 7 giorni) e target (±15% ogni 14) restano: per Google sono una regola SearchOn per tenere leggibile il risultato, non un vincolo dell'apprendimento.
- **Fonte:** https://support.google.com/google-ads/answer/13020501 · verificata il 27/11/2026

**`google.tempi_smart_bidding` — Quanto aspettare prima di giudicare e di cambiare di nuovo**

- **Regola:** Il rendimento si assesta in 1-2 cicli di conversione. Si giudica su 2 cicli di conversione o 2 settimane (il più lungo dei due), tenendo conto del ritardo delle conversioni. Evitare più cambi di target nello stesso ciclo di conversione.
- **Nel Copilota:** Le verifiche delle modifiche non partono prima di 14 giorni; il raffreddamento del target (14 giorni) va in questa direzione.
- **Fonte:** https://support.google.com/google-ads/answer/13020501 · verificata il 27/11/2026

**`google.volumi_smart_bidding` — Volumi minimi per CPA e ROAS target**

- **Regola:** La guida ufficiale attuale non indica un numero minimo di conversioni: consiglia di tenere conto del ritardo delle conversioni e, senza dati storici, di partire da «Massimizza i clic» o CPC manuale per creare i dati.
- **Nel Copilota:** Le soglie di volume in soglie.yaml (15 senza target, 30 con target) sono regole SearchOn da calibrare, non ufficiali.
- **Fonte:** https://support.google.com/google-ads/answer/6268633 · verificata il 27/11/2026

**`google.asset_group_pmax` — Requisiti degli asset group Performance Max**

- **Regola:** Titoli: minimo 3, consigliati 11, massimo 15. Titoli lunghi: minimo 1, consigliati 2, massimo 5. Descrizioni: minimo 2, consigliate 4, massimo 5. Immagini: almeno 4 orizzontali 1,91:1 e 4 quadrate 1:1, consigliate 2 verticali 4:5, fino a 20. Logo quadrato: 1. Video: consigliato almeno 1 (Google ne genera uno se manca). Dopo una modifica agli asset aspettare 2-3 settimane prima di sostituire quelli che rendono poco.
- **Nel Copilota:** Copertura asset nella diagnosi PMax; nessuna sostituzione di asset prima di 2-3 settimane dall'ultima modifica.
- **Fonte:** https://support.google.com/google-ads/answer/14528220 · verificata il 27/11/2026

### Meta

**`meta.fase_apprendimento` — Quando un ad set esce dalla fase di apprendimento** · bloccante

- **Regola:** Di solito dopo circa 50 risultati nella settimana successiva all'ultima modifica significativa. Durante l'apprendimento il rendimento è meno stabile e il CPA più alto: aspettare che finisca prima di modificare l'ad set. Budget realistici, niente cambi di budget frequenti. Se non arriva a 50, lo stato diventa «Apprendimento limitato».
- **Nel Copilota:** Gli ad set in apprendimento sono tra i «Non toccare». Il volume minimo per campagna (30 al mese in soglie.yaml) è più basso: è un segnale SearchOn, non il criterio di uscita dall'apprendimento.
- **Fonte:** https://www.facebook.com/business/help/112167992830700 · verificata il 27/11/2026

**`meta.modifiche_significative` — Cosa fa ripartire l'apprendimento di un ad set** · bloccante

- **Regola:** Sempre: qualsiasi modifica a targetizzazione, creatività o evento di ottimizzazione, una nuova inserzione nell'ad set, una pausa di almeno 7 giorni, un cambio di strategia di offerta. Dipende dall'entità: budget, limite di spesa, offerta massima, costo per risultato o ROAS da raggiungere. Con il budget della campagna Advantage+, cambiare budget o strategia della campagna può far ripartire più ad set.
- **Nel Copilota:** Su un ad set in apprendimento si blocca ogni modifica significativa. Aggiungere creatività è una modifica significativa: le proposte di creatività nuove non partono su ad set in apprendimento. Budget a passi del 20%.
- **Fonte:** https://www.facebook.com/business/help/316478108955072 · verificata il 27/11/2026

## 7. Campagne, esito e registro

| Nome | Come funziona |
|---|---|
| Campagna fuori KPI | Supera un KPI di costo dello specialist di oltre il 10%, con almeno 30 lead e almeno il 10% della spesa della piattaforma. |
| Volume sotto KPI | Lead del mese sotto il volume richiesto di oltre il 10%. |
| Campagne da guardare | Sotto target se il CPA supera il target di oltre il 10%; opportunità di scala se è in target e perde almeno il 20% per budget; sotto 300 € di spesa non si guarda. |
| Esito di una modifica | Alla data di verifica: stessi giorni prima e dopo, campagna contro resto dell'account. Ha funzionato / peggiorato se la differenza supera il 10%; nessun effetto sotto. Non giudicabile con meno di 30 conversioni, meno del 50% dei giorni di dati o un'altra modifica sulla stessa campagna. |
| Attività scartata | Scartata da chi decide: esce da «Da fare» e torna dopo 60 giorni, solo se è ancora vera. I ticket non si scartano. |
| Brief | Promo: blocco durante il periodo, budget a passi, ritorno al budget di partenza, risultato dal CRM a fine promo. Generale: niente blocco, risultato dopo il primo mese. Etichetta e tipo nel file del brief. |

## 8. Diagnosi per tipo di campagna

Cosa si controlla quando una campagna è da guardare (`config/diagnosi.yaml`).

- **Per tutte:** Rendimento della finestra assestata contro il target (CPA o ROAS); Stato della strategia di offerta (apprendimento, limitata dal budget…); Modifiche nelle ultime 2 settimane che spiegano l'andamento; Qualità dei lead dal CRM: costo per lead qualificato e per contratto.
- **Search:** Quota di impressioni persa per budget; Quota di impressioni persa per ranking (offerta o qualità degli annunci); Termini di ricerca con spesa e senza conversioni, o fuori tema; Annunci RSA: efficacia e asset con resa bassa.
- **Performance Max:** Quota di impressioni persa per budget (parte Search); Quota di impressioni persa per ranking (parte Search); Dove va la spesa: Search, Shopping, YouTube, Display, Discover; Quanto delle conversioni viene da ricerche del brand; Copertura degli asset group (video verticali, titoli, immagini).
- **Demand Gen:** Creatività: varietà e stanchezza.
- **Meta lead:** Frequenza nella finestra (oltre 3 le stesse persone vedono troppo gli annunci); Ad set in apprendimento o in test; Creatività stanche (semaforo); Pubblico e Advantage+: sovrapposizioni, esclusioni dei clienti.

## 8b. Come si giudicano le richieste dei brief

Da `regole.yaml → brief` (bozza 2026-11-29). Una campagna nuova impara per circa 7 giorni; una promo di 21 giorni o meno ne perderebbe metà. Un brief generale si giudica dopo 30 giorni più la maturazione del CRM.

| Richiesta | Perché | Esito | Soluzione e chi decide |
|---|---|---|---|
| `nuova_campagna_google` | Consolidare, non frazionare: una campagna nuova si divide dati e ricerche con quelle che ci sono e riparte da zero. | modificata | Un asset group del brief dentro la campagna simile, che ha già i dati |
| `nuova_campagna_meta` | Una campagna nuova parte da zero e impara per circa 7 giorni: le creatività vanno nella campagna lead che rende di più. | modificata | Creatività del brief nella campagna lead con il costo per lead qualificato più basso · decide: Specialist |
| `budget_su` | Il budget sale a passi (regola budget_giornaliero), poi si guarda il risultato. | modificata | decide: Specialist |
| `riattiva` | Riattivare un oggetto spento segue la proposta riattiva_oggetto. | sconsigliata | decide: Senior |
| qualsiasi altro tipo | Il Copilota non ha una regola per questo tipo di richiesta: la valuta lo specialist. | non_so | decide: Specialist |

## 9. Soglie previste, non ancora usate dal tool

Sono già in `soglie.yaml` per le fasi successive, ma oggi nessun controllo le applica.

- **Post-click (servono visite alla landing, velocità e device):** mediana_per = ['tipo_campagna', 'obiettivo', 'tipo_pubblico'], rapporto_lp_view_su_clic_min_pct = 70, rapporto_lp_view_solo_con_capi = True, lcp_mobile_max_s = 2.5, inp_mobile_max_ms = 200, conv_mobile_vs_desktop_min_pct = 50, clarity = {'quick_back_alto_vs_mediana_pct': 30, 'rage_click_alto_vs_mediana_pct': 50, 'dead_click_alto_vs_mediana_pct': 50, 'scroll_medio_basso_vs_mediana_pct': 30, 'errori_js_sessioni_max_pct': 5, 'sessioni_min_per_landing': 200}
- **Test A/B e lift:** confidenza_min_pct = 90, durata_min_giorni = 14, durata_max_giorni = 42, conversioni_min_per_variante = 100, differenza_minima_rilevabile_max_pct = 15
- **Misurazione:** quota_brand_in_pmax_alert_pct = 15, quota_clienti_esistenti_meta_alert_pct = 25
- **Scala awareness:** attenzione_migliorata_pct = 10, ricerca_brand_ferma_sotto_pct = 5, mesi_min_prima_di_giudicare = 2
- **Google (quote perse, target):** consolidamento = {'sotto_volume': 'volume.conversioni_min_mese_per_campagna', 'gruppo_deve_superare_volume': True, 'stessi': ['tipo_campagna', 'conversione_ottimizzazione', 'paese_lingua', 'linea'], 'scarto_cpa_max_pct': 30, 'mai': ['brand', 'in_test', 'in_apprendimento', 'budget_separato_concordato'], 'linea_piccola': 'un_solo_canale'}, impression_share_persa_budget_alert_pct = 20, limitata_budget_cpa_sotto_media_funnel_pct = 20, target_troppo_alto_se_budget_speso_sotto_pct = 70, budget_speso_calcolo = giornaliero, pmax_sovrapposte = segnala, campagne_attive_spesa_zero_giorni = 30
