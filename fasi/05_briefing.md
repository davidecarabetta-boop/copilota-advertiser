# Fase 05 – Briefing per l'advertiser

## Obiettivo
Trasformare `findings_daily` nella to-do dell'advertiser: poche attività, ordinate, scritte in modo che non serva capire l'analisi per eseguirle.

## Regole di composizione
- Ogni attività ha sempre: **titolo, leva, piattaforma, livello (puoi farlo / serve il senior), priorità, impatto stimato, cosa succede, perché, come fare (passi numerati), non fare**.
- Massimo 6 attività per account al giorno, ordinate per priorità e impatto.
- Se `gate = rosso`, una sola attività: aprire il ticket.
- Sezione fissa **"Da non toccare"**: campagne in apprendimento, oggetti in raffreddamento (da `regole.yaml`), decisioni prese con il cliente.
- Un'attività già proposta e non eseguita non si duplica: si aggiorna.
- Un'attività del Copilota scartata da chi decide (pulsante "Non serve? Scartala", con chi e perché) esce da "Da fare" e resta tra i "Non toccare" con il motivo. Torna dopo `registro.riproponi_scartate_dopo_giorni` (soglie.yaml, 60), solo se è ancora vera. Una proposta diversa (es. un accorpamento con altre campagne) è nuova. I ticket non si scartano. Tabella `task_dismissals`, modulo `copilota.dismissed`.
- **Ordine dal macro all'inserzione**: a parità di priorità, prima le attività sul tipo di campagna e funnel, poi campagna, gruppo, inserzione. Ogni attività riporta il percorso (es. `Prospecting › AUTO LEAD › BROAD_OUT_STOCK_G › OutOfStock`), così l'advertiser sa dove intervenire e non interviene sotto un livello che ha già un problema aperto sopra.
- Il briefing è la **vista ADV**: 8 settimane di storico al massimo, solo azioni operative. KPI di business, margine, incrementalità e trend di mesi vanno nella vista business (fase 06), non qui.

## Testi
- Generati con Claude a partire dal finding strutturato e da un prompt con esempi (i testi del mockup sono il riferimento di tono).
- Il modello **non inventa numeri**: usa solo quelli in `evidence`. Validazione automatica: ogni numero nel testo deve comparire nel finding.
- Italiano semplice, frasi brevi, termini tecnici spiegati la prima volta.

## Esito delle attività fatte
Ogni attività fatta torna all'advertiser con il suo risultato. Così il briefing smette di essere una lista di ordini e l'advertiser impara cosa funziona.

- **Quando si controlla**: dopo i giorni di verifica della voce del registro (`check_after_days`), contati dalla data in cui la modifica è stata applicata. Fino ad allora la campagna è tra le cose da non toccare ("Modifica appena fatta").
- **Come si confronta** (`copilota.outcome`): gli stessi giorni prima e dopo la data di applicazione, sulla campagna modificata e, accanto, sul resto dell'account. Si guardano conversioni e costo per conversione. Se è cambiato tutto l'account allo stesso modo, il merito non è della modifica: conta la differenza con il resto dell'account. Soglie in `soglie.yaml → esito`.
- **Esiti possibili**:
  - *ha funzionato*: rispetto al resto dell'account, più conversioni senza costo per conversione peggiore, o costo per conversione più basso senza perdere conversioni (oltre il 10%);
  - *nessun effetto*: variazione sotto soglia;
  - *peggiorato*: il contrario, oltre la stessa soglia. Il testo chiede di valutare con chi ha deciso se tornare indietro;
  - *non giudicabile*: meno di 30 conversioni prima o dopo, meno di metà dei giorni di dati dopo la modifica, un'altra modifica sulla stessa campagna nel periodo. Si dice perché.
- **Testo per l'advertiser**: cosa hai fatto, cosa è cambiato (con i numeri del finding), cosa vuol dire, prossimo passo. Esempio: "Il 3 novembre hai abbassato il target CPA di Moto B2C da 45 a 40 €. Nei 14 giorni dopo la spesa è salita del 18% e il CPA è rimasto stabile. Ha funzionato: il target era troppo alto. Prossimo passo: niente, lascia lavorare la campagna."
- **Onestà**: prima/dopo non è una prova di incrementalità. Il testo dice "dopo la modifica", mai "grazie alla modifica". Per una prova vera serve un test (fase 04b).
- **Per il senior** (non ancora fatto): quota di esiti *peggiorato* e *nessun effetto* per tipo di azione. Un'azione che non funziona quasi mai va rivista in `regole.yaml` o nelle soglie.

## Output
Tabella `tasks` (stato: aperta, fatta, scartata, in attesa del senior) con lo storico. Le azioni dell'advertiser vengono registrate. L'esito vive nel registro (`change_log`): alla data di verifica la voce mostra l'esito calcolato e precompila il risultato, che l'advertiser conferma chiudendo la verifica. Le voci verificate restano visibili in "Esiti delle modifiche".

## Fatto quando
- Per 2 settimane gli advertiser dei clienti pilota lavorano dal briefing e il senior non trova istruzioni sbagliate.
- Ogni attività fatta sui pilota riceve il suo esito, e il senior concorda con l'esito in almeno 9 casi su 10.
