# Proposte per il Copilota dal caso AgriEuro

Scritte il 24/11/2026 dopo l'analisi di AgriEuro (Google Ads Italia e GA4, e-commerce con offerte sul margine). I dettagli e i numeri sono in [`agrieuro_analisi_completa.md`](agrieuro_analisi_completa.md).

Sono **proposte**: nessuna è ancora in `config/` o nel codice. Ogni voce dice dove andrebbe. `config/diagnosi.yaml` e il campo `value_basis` sono sulla branch `claude/google-ads-ga4-analysis-5da51d` (commit 572c6d9), non ancora su `main`.

## 1. Segnali (cancello): nuovi controlli
Dove: `config/soglie.yaml`, sezione `segnali`.

| Controllo | Regola proposta | Colore | Caso AgriEuro |
|---|---|---|---|
| Azioni di acquisto primarie | Più di un'azione `PURCHASE` primaria e inclusa nelle conversioni sullo stesso obiettivo, o un'azione di acquisto con valore fisso (`always_use_default_value`) | Arancione, rosso se registra conversioni | «Acquisto (1)» e «Acquisto (2)»: primarie, valore fisso 1 €, oggi senza conversioni |
| Nome contro obiettivo | Il nome della campagna dichiara una base di valore (es. «PROFIT») diversa dall'obiettivo su cui offre | Arancione | 9 PMax dei marchi di terzi chiamate «PMaxPROFIT» che offrono sul fatturato |
| Coerenza del valore | Rapporto valore margine / valore fatturato sugli stessi ordini, confrontato con profitto / fatturato in GA4. Scarto oltre una soglia da fissare | Rosso | 22,6% in Google Ads contro 23% in GA4: coerente |
| Qualità GA4 e-commerce | `item_category` vuoto negli acquisti; metriche personalizzate sempre a zero; nessun evento `refund`; quota di ordini con profitto zero oltre soglia | Arancione | `item_category` vuoto sul 100% dei ricavi, `margine` sempre 0, nessun `refund`, 6% di ordini con profitto zero |
| Nuovi contro esistenti | Quota di conversioni «UNKNOWN» in `segments.new_versus_returning_customers` oltre soglia | Info: obiettivo nuovi clienti non attivo | 8 PMax su 9 quasi tutte «UNKNOWN»; solo Cucina classificata |

## 2. Diagnosi: aggiunte per tipo di campagna
Dove: `config/diagnosi.yaml`.

- **PERFORMANCE_MAX**
  - `nuovi_vs_esistenti` (auto): quota di conversioni sconosciute, nuove, esistenti.
  - `segnali_pubblico` (chat): se la lista clienti è usata come segnale, come esclusione o per niente. Richiesta: «Per gli asset group di questa PMax, quali pubblici sono usati come segnale e contengono liste Customer Match?»
  - `margine_ga4` (auto): margine GA4 / spesa accanto al ROAS della piattaforma (vedi punto 3).
  - Il controllo `brand` c'è già: su AgriEuro era la domanda più importante e non è stata fatta.
- **VIDEO e DEMAND_GEN**
  - `pubblico_clienti` (chat): se il targeting comprende i clienti esistenti. Su AgriEuro lo Spot da circa 59k € e tre Demand Gen hanno la lista clienti nel targeting.
- **SEARCH**
  - `liste_vuote` (auto): liste di pubblico a 0 utenti ancora agganciate ai gruppi di annunci (residui di Universal Analytics).

## 3. Selezione e lettura dei numeri
Dove: `src/copilota/selection.py`, `diagnosis.py`, interfaccia.

- **Due rendimenti affiancati, sempre.** Quello della piattaforma e quello calcolato da GA4 (margine o fatturato GA4 della campagna / spesa). Su AgriEuro: 3,23 contro 1,44 sulle PMax a profitto; Olive 2,38 contro 1,07.
- **Rapporto piattaforma / GA4 come baseline per tipo di campagna.** Su AgriEuro: Search circa 1,3-1,4, PMax circa 2. Si salva per account e si segnala quando cambia di molto. Non è un errore da correggere.
- **Mai sommare valori con basi diverse.** Ogni somma o media di ROAS controlla `value_basis`; se le basi sono miste, il totale non si mostra. La mappa dell'account di AgriEuro ha dato un ROAS medio di 6,7x mescolando margine e fatturato.
- **"Margine meno spesa" come metrica principale** per gli account con obiettivo sul margine, accanto al ROAS.

## 4. Regole sui target
Dove: `config/regole.yaml`, azione `target_offerta`.

- **Refuso probabile:** un nuovo target oltre 3 volte (o sotto un terzo) del precedente si blocca e chiede conferma. Caso AgriEuro: 12,88 → 162,29.
- **Cronologia dei cambi di target** per campagna, letta da `change_event`, per far rispettare i 14 giorni anche quando i cambi arrivano a blocchi su decine di campagne.
- **Traduzione del target tra attribuzioni:** nella proposta si mostra anche il target equivalente sul conteggio GA4 (target piattaforma / rapporto del punto 3), così chi decide vede entrambi.

## 5. Post-click
Dove: `config/soglie.yaml`, sezione `post_click`.

- Quando le visite sono stabili e gli acquisti calano, il confronto con lo stesso periodo dell'anno prima è automatico, prima di proporre qualsiasi azione sulle campagne. Su AgriEuro non è stato fatto e resta il dubbio tra stagione e sito.

## 6. Segmenti di prima parte
Dove: `CLAUDE.md` (regole di lavoro) e modulo Misurazione.

- Oggi `CLAUDE.md` dice: «Le liste Customer Match restano fuori dal tool». Proposta di precisazione: **il tool non costruisce né carica liste, ma ne legge i metadati**: dimensione, match rate, data dell'ultimo caricamento, uso (segnale, esclusione, targeting, osservazione). Nessun dato personale passa dal tool.
- La costruzione dei segmenti (clienti esistenti, alto valore, basso margine, chi restituisce, da riattivare per stagione) avviene nel progetto BigQuery del cliente. Il Copilota propone quale segmento attivare e con quale baseline, uno alla volta.

## 7. Scheda cliente
Dove: `config/clienti/<cliente>.yaml` e `profilo.yaml`.

Campi nuovi:
- `gestione_campagne`: `searchon` o `specialist_cliente`. Nel secondo caso il briefing diventa un documento di proposte da condividere, non una lista di cose da fare.
- `export_gestionale`: disponibile o no, con cosa contiene (margine per riga, resi, identificativo cliente).
- `server_side`: presenza di sGTM e fornitore.
- `consenso_customer_match`: verificato o no.
- `ads_guardian`: collegato o no.

## 8. Con gli altri tool
- **Ads Guardian:** fornisce fotografia per campagna, target e budget (`docs/pipeline.md`). Da chiarire con chi lo gestisce se tiene separati ROAS sul margine e sul fatturato e se registra la cronologia dei target.
- **Sentinella:** le sue anomalie bloccanti (duplicati dei key event, campi bloccanti, consenso) diventano un input del cancello Segnali e lo fanno diventare rosso.
- Il Copilota non rifà alert né controlli di tracciamento: legge i risultati degli altri due.

## 9. Metodo per la skill
Dove: istruzioni della skill del Copilota.

- **Prima di dire che un dato manca, si rifà la query in un altro modo.** Su AgriEuro un filtro sul nome esatto ha fatto concludere che GA4 non avesse i nomi delle PMax: c'erano.
- **Ogni confronto dichiara la sua base.** Confrontare il valore «Profit» di Google con il fatturato di GA4 ha fatto ipotizzare un doppio conteggio che non c'era.
- **Un rapporto da solo non prova un errore.** Serve un caso di controllo: la Search con lo stesso tag ha mostrato che il divario delle PMax era attribuzione.
- **I numeri della piattaforma non sono il valore reale.** Finché non c'è il gestionale, ogni numero si presenta come "dato della piattaforma" o "dato GA4".
