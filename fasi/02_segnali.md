# Fase 02 – Modulo Segnali (il cancello)

## Obiettivo
Per ogni account, un esito `verde / giallo / rosso` con l'elenco dei controlli. Se è rosso, la prima attività è sempre il ticket e restano ammesse solo le azioni che non cambiano cosa impara l'algoritmo (pause, negative, nuove creatività); obiettivo, strategia, target, budget e struttura sono bloccati e ogni riattivazione passa al senior (`regole.yaml → guardrail.segnali_rossi`).

## Controlli
| Gruppo | Controllo | Rosso se | Giallo se |
|---|---|---|---|
| Tracking | Enhanced Conversions / CAPI attivi, copertura CAPI | conversione principale assente da 24h | copertura CAPI < soglia |
| Tracking | Deduplica Pixel/CAPI (event_id) | piattaforma > backend oltre 2x | scarto > soglia |
| Tracking | Riconciliazione piattaforma vs backend (sulla conversione della linea; su Meta per dominio del pixel) | scarto > 30% | scarto > 10% |
| Tracking | Evento lead per dominio | l'evento usato per ottimizzare conta più siti o paesi | – |
| Tracking | Tracciabilità verso il CRM (utm coerenti, utm_content, quota spesa abbinata) | – | spesa abbinata sotto soglia, utm incoerenti, nessun utm_content |
| Tracking | Consent Mode v2 | assente | tasso di consenso in calo oltre soglia |
| Obiettivo | Conversione usata per ottimizzare | lead gen ottimizzata su invio modulo senza qualità dal CRM | conteggio senza valore in e-commerce |
| Valore | Fatturato o margine | – | e-commerce con margini molto diversi tra categorie e valore = fatturato |
| Valore | Obiettivo nuovi clienti | – | non attivo e quota clienti esistenti alta |
| First-party | Liste Customer Match / pubblici clienti (solo metadati: dimensione, data di aggiornamento, match rate, stato) | – | più vecchia della soglia, sotto la dimensione minima o match rate basso |
| First-party | Uso delle liste nelle campagne | – | clienti non esclusi dal prospecting, usati solo come suggerimento, esclusioni con liste scadute |
| First-party | Conversioni offline (import CRM Google, CAPI con stato del lead Meta) | presenti ma ferme da oltre la soglia mentre gli obiettivi le usano | assenti in lead gen; caricamenti con pochi eventi o match rate basso; presenti ma non usate negli obiettivi |
| Volume | Conversioni per campagna | – | campagne sotto la soglia mensile |

Le soglie vengono da `config/soglie.yaml`.

Il Copilota **legge e analizza** liste Customer Match e conversioni offline (stato, date, volumi, match rate, uso nelle campagne), ma non ne vede il contenuto (nessun dato personale) e non le carica né le modifica: la scrittura resta nelle pipeline del team analytics (`regole.yaml → conversioni_capi_offline_customer_match`). Quando qualcosa non va, l'azione è il ticket con le evidenze.

## Output
- Tabella `signals_daily` (account, controllo, esito, dettaglio in italiano).
- Funzione `gate(account) -> verde|giallo|rosso` usata da tutti i moduli e, più avanti, dal motore delle regole.
- Testo del ticket precompilato per il team analytics quando è rosso (con le prove numeriche).

## Fatto quando
Sui clienti pilota l'esito coincide con il giudizio di un analista senior su almeno 2 settimane di dati.
