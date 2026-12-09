# Aggancio ad Ads Guardian · disegno

*29/11/2026. Stato: **disegnato, non attivo**. Codice in `src/copilota/ads_guardian.py`, config in `config/ads_guardian.yaml` (`attivo: false`).*

## Perché
La regola fissa del progetto, decisa il 26/11, è questa: **ogni dato che Ads Guardian ha si prende da lì**, e il Copilota calcola solo quello che manca. Oggi il Copilota costruisce da solo la fotografia delle campagne (`campaign_snapshot`), partendo dagli export degli MCP. Così ci sono due conti diversi degli stessi numeri, e mancano tre cose che Ads Guardian già fa: gli alert, il pacing e le proposte di budget.

## Cosa abbiamo e cosa no
| | Stato |
|---|---|
| Accesso al BigQuery da cui legge Ads Guardian | **Sì** |
| Nomi di tabelle e campi | No: vanno letti dal warehouse e confermati |
| Codice e regole di Ads Guardian (come calcola alert, pacing, proposte di budget) | **No** |
| Segnali di pubblico che Ads Guardian invia | Fuori per ora (decisione 29/11) |

Senza le regole possiamo leggere i **risultati** di Ads Guardian, ma non sappiamo **come li ottiene**. Per questo il Copilota li mostra come contesto, con la fonte scritta accanto, e non li tratta come regole sue.

## Come è fatto
```
            ┌───────────────────────────┐
            │ LayeredSource             │  il resto del Copilota legge solo da qui
            └──────┬─────────────┬──────┘
   1° Ads Guardian │             │ 2° fonte di oggi (CSV da MCP, poi BigQuery fase 01)
┌──────────────────▼──┐     ┌────▼───────────────┐
│ AdsGuardianSource   │     │ CsvSource          │
│ BigQuery del        │     │ data/<cliente>/    │
│ warehouse AG        │     └────────────────────┘
│ dry run → query     │
└─────────────────────┘
```
- **`AdsGuardianSource`** è un `DataSource` come gli altri. Per ogni tabella costruisce la query dai nomi in `config/ads_guardian.yaml`. Prima di ogni query fa un dry run con la stima dei byte, come chiede la regola del progetto: oltre `max_byte_query` la query non parte.
- **`LayeredSource`** mette Ads Guardian davanti e la fonte di oggi dietro. Se Ads Guardian è spento, incompleto o non ha una tabella, si legge come prima: il Copilota non si ferma. In `notes` resta scritto perché una tabella non è arrivata da Ads Guardian.
- **`merge_snapshot`** unisce la fotografia campagna per campagna. Quando Ads Guardian ha un valore, vince il suo; il Copilota riempie solo i campi vuoti. Se il target viene da Ads Guardian, `target_source` diventa «Ads Guardian».
- **Tabelle solo di Ads Guardian**: `ag_alerts` e `ag_budget_proposals`. Da spento restano vuote, senza errori.

Nessun altro modulo cambia: selezione, diagnosi, registro e interfaccia leggono già tutto da un `DataSource`.

## Cosa prende, tabella per tabella
| Tabella del Copilota | Da Ads Guardian | Uso |
|---|---|---|
| `campaign_snapshot` | spesa, conversioni, valore, **target**, budget pianificato, **pacing** | Fotografia (passo 1 della pipeline). Finestra assestata di 30 giorni, senza gli ultimi 7 |
| `ag_alerts` | data, account, campagna, tipo, gravità, messaggio | Contesto in «Da fare» e nella diagnosi: «Ads Guardian segnala…» |
| `ag_budget_proposals` | budget attuale, budget proposto, motivo | Il budget segue le proposte di Ads Guardian (pipeline, passo 4): diventa una voce da far decidere allo specialist |

## Cosa serve per accenderlo
1. **Leggere lo schema del warehouse**: elenco delle tabelle e dei campi (`INFORMATION_SCHEMA`, solo metadati, nessun dato) e compilare `config/ads_guardian.yaml`.
2. **Chiedere a chi ha fatto Ads Guardian**:
   - Che finestra usa per CPA e ROAS: con o senza gli ultimi 7 giorni?
   - Da dove arriva il target: dallo specialist, dal cliente o è calcolato?
   - Come calcola il pacing: sul mese di calendario o sul budget pianificato?
   - Con che regole nascono alert e proposte di budget (soglie, frequenza, chi le vede)?
3. **Confrontare** su Rattix e AgriEuro la fotografia di Ads Guardian con quella del Copilota, campagna per campagna. Gli scarti si spiegano prima di accendere.
4. **Accendere**: `attivo: true`. In `web/app.py` la fonte diventa `LayeredSource(CsvSource(...), AdsGuardianSource(...))`: è l'unico punto da cambiare.
5. **Mostrare gli alert e le proposte di budget** nell'interfaccia (oggi le tabelle ci sono, le pagine no).

## Cosa non fare
- Non ricostruire le regole di Ads Guardian nel Copilota indovinandole: si leggono i suoi risultati, con la fonte accanto.
- Non scrivere niente nel warehouse di Ads Guardian: il Copilota lo legge e basta.
- Non portare dati personali nelle tabelle di analisi (regola del progetto).
