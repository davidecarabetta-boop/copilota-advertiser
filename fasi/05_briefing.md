# Fase 05 – Briefing per l'advertiser

## Obiettivo
Trasformare `findings_daily` nella to-do dell'advertiser: poche attività, ordinate, scritte in modo che non serva capire l'analisi per eseguirle.

## Regole di composizione
- Ogni attività ha sempre: **titolo, leva, piattaforma, livello (puoi farlo / serve il senior), priorità, impatto stimato, cosa succede, perché, come fare (passi numerati), non fare**.
- Massimo 6 attività per account al giorno, ordinate per priorità e impatto.
- Se `gate = rosso`, una sola attività: aprire il ticket.
- Sezione fissa **"Da non toccare"**: campagne in apprendimento, oggetti in raffreddamento (da `regole.yaml`), decisioni prese con il cliente.
- Un'attività già proposta e non eseguita non si duplica: si aggiorna.

## Testi
- Generati con Claude a partire dal finding strutturato e da un prompt con esempi (i testi del mockup sono il riferimento di tono).
- Il modello **non inventa numeri**: usa solo quelli in `evidence`. Validazione automatica: ogni numero nel testo deve comparire nel finding.
- Italiano semplice, frasi brevi, termini tecnici spiegati la prima volta.

## Esito delle attività fatte
Ogni attività fatta torna all'advertiser con il suo risultato. Così il briefing smette di essere una lista di ordini e l'advertiser impara cosa funziona.

- **Cosa ci si aspetta**: ogni finding dichiara la `metrica_attesa` (es. spesa, CPA, CTR, tasso di conversione, ricerche brand) e la direzione attesa (su / giù / stabile). Senza metrica attesa l'attività non entra nel briefing.
- **Quando si controlla**: dopo i giorni di `soglie.yaml → esito.giorni_controllo` per leva, mai prima della fine del raffreddamento e dell'apprendimento. Fino ad allora l'attività è "in osservazione" e compare in "Da non toccare".
- **Come si confronta**: stessi giorni prima e dopo la modifica, sull'oggetto modificato e, accanto, sul resto dell'account. Se è cambiato tutto l'account allo stesso modo, il merito non è della modifica.
- **Esiti possibili**:
  - *ha funzionato*: la metrica attesa è andata nella direzione giusta oltre la soglia, e più del resto dell'account;
  - *nessun effetto*: variazione sotto soglia;
  - *peggiorato*: direzione opposta oltre la soglia. Nasce un'attività nuova: valutare con il senior se annullare;
  - *non giudicabile*: volumi sotto il minimo, altre modifiche sullo stesso oggetto nel periodo, test in corso, stagionalità forte. Si dice perché.
- **Testo per l'advertiser**: cosa hai fatto, cosa è cambiato (con i numeri del finding), cosa vuol dire, prossimo passo. Esempio: "Il 3 novembre hai abbassato il target CPA di Moto B2C da 45 a 40 €. Nei 14 giorni dopo la spesa è salita del 18% e il CPA è rimasto stabile. Ha funzionato: il target era troppo alto. Prossimo passo: niente, lascia lavorare la campagna."
- **Onestà**: prima/dopo non è una prova di incrementalità. Il testo dice "dopo la modifica", mai "grazie alla modifica". Per una prova vera serve un test (fase 04b).
- **Per il senior**: quota di esiti *peggiorato* e *nessun effetto* per tipo di azione. Un'azione che non funziona quasi mai va rivista in `regole.yaml` o nelle soglie.

## Output
Tabella `tasks` (stato: aperta, fatta, scartata, in attesa del senior, in osservazione) con lo storico. Le azioni dell'advertiser vengono registrate. Tabella `task_outcomes`: attività, metrica attesa, valori prima/dopo sull'oggetto e sul resto dell'account, esito, motivo se non giudicabile.

## Fatto quando
- Per 2 settimane gli advertiser dei clienti pilota lavorano dal briefing e il senior non trova istruzioni sbagliate.
- Ogni attività fatta sui pilota riceve il suo esito, e il senior concorda con l'esito in almeno 9 casi su 10.
