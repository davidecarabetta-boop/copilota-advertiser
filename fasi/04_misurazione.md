# Fase 04 – Misurazione incrementale (leggera)

## Obiettivo
Avvisare quando il risultato dichiarato dalla piattaforma è probabilmente gonfiato, e proporre quando fare un test.

## Controlli
- **Brand in PMax**: quota di conversioni da ricerche brand (search term insights). Sopra soglia → proposta brand exclusion + confronto per 2 settimane.
- **Clienti esistenti su Meta**: quota vendite da clienti già acquisiti in prospecting. Sopra soglia → esclusione del pubblico clienti (richiede lista aggiornata dal team analytics).
- **Attribuzione**: finestra usata su Meta, confronto con la vista incrementale dove disponibile.
- **Test**: se l'account ha budget e volumi sufficienti e non ha mai fatto un test di incrementalità, proposta di conversion lift (Meta) o esperimento/geo-test (Google).
- **Scala awareness**: per gli account con campagne di notorietà (video brand YouTube, ThruPlay su Meta), vedi sotto.

## Scala awareness
Le campagne di notorietà non si giudicano sulle conversioni. Si leggono su una scala di livelli, dall'alto in basso: ogni livello deve spingere quello sotto.

| Livello | Indicatore | Fonte |
|---|---|---|
| Attenzione | CPM dei video brand YouTube | Google Ads |
| Attenzione | ThruPlay per € nei video Meta | Meta Ads |
| Visita | Costo per visualizzazione della pagina di destinazione, Meta | Meta Ads |
| Ricordo | Ricordo dell'annuncio (Brand Lift) | Meta, Google (fase 04b) |
| Ricerca | Clic sulle ricerche del nome del brand (`brand.termini`) | Google Ads |

- **Valori**: ogni mese, per account. Per ogni indicatore: valore attuale, valore di riferimento (anno precedente o miglior periodo) e obiettivo.
- **Obiettivi**: per cliente in `config/clienti/<cliente>.yaml` (`awareness.obiettivi`), mai generici. Un CPM o un volume di ricerche brand vale solo per quell'account.
- **Regola di lettura** (soglie in `config/soglie.yaml`, `awareness`): se l'attenzione migliora ma le ricerche del brand restano ferme per almeno due mesi, l'awareness non sta lavorando. Finding rosso: rivedere creatività e pubblico prima di aumentare il budget.
- **Ricordo**: se l'account non ha mai misurato il Brand Lift, il livello resta "da misurare" e parte la proposta di test (fase 04b). Il primo test fissa il punto di partenza.
- **Guardrail**: CPM più basso e più ThruPlay per € non vogliono dire "meglio". Si ottengono facilmente spostando spesa su posizionamenti di bassa qualità (es. Audience Network) o video brevissimi. L'attenzione si legge sempre insieme ai livelli sotto, mai da sola, e non è mai un obiettivo da passare all'advertiser senza la ricerca brand accanto.

Testo per l'advertiser (struttura cosa / perché / come / non fare):
- *Cosa*: le persone vedono i video, ma non cercano di più il nome del brand.
- *Perché*: la piattaforma compra attenzione a basso costo, ma il messaggio non resta.
- *Come*: chiedi nuovi concept video con il nome del brand nei primi secondi; controlla i posizionamenti.
- *Non fare*: non aumentare il budget delle campagne di notorietà finché la ricerca brand non si muove.

## Output
Righe in `findings_daily` con `module = misurazione`.

## Fatto quando
I controlli girano sui clienti pilota e le proposte di test sono validate da un senior. La scala awareness è compilata ogni mese per Rattix con valori, riferimenti e obiettivi.
