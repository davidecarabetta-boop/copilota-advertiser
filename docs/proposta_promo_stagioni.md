# Proposta: modulo «Promo e stagioni»

Stato: proposta del 06/12/2026, da valutare. Nessun codice scritto.

## Perché

Su 28 task vere di una settimana di uno specialist, 10 sono promo e stagioni: setup dei saldi, switch, seconda fase (MD2), refresh creatività, copy saldi, brief di stagione. Oggi il Copilota non le copre quasi per niente.

Sono lavori che tornano uguali ogni anno e su ogni cliente: Black Friday, saldi invernali ed estivi, Natale, 5x1000, campagne di stagione. Sbagliarli costa caro, perché in pochi giorni passa molto budget.

Il pezzo da cui partire c'è già: il **brief promo** (`src/copilota/brief.py`, `regole.yaml → brief`). Oggi fa queste cose:
- legge una richiesta con un periodo;
- dice se si fa e come;
- mette i passi nel registro, con chi li fa e da quando;
- blocca le modifiche durante la promo;
- riporta il budget a quello di partenza a fine promo.

Manca tutto quello che sta prima e dopo: il calendario, la preparazione, il via, il ritorno alla normalità e il confronto con l'anno prima.

## Cosa fa

Il Copilota tiene il **piano della promo** di ogni cliente e lo trasforma in attività di «Da fare» alla data giusta. Lo specialist non deve ricordarsi niente: il giorno prima dello switch trova «Domani switch saldi FW26 su SPX IT: controlla questi 5 punti».

Cosa non fa: non crea campagne da solo, non programma lo switch da solo, non decide il budget della promo. Restano allo specialist e al senior, come oggi.

## Come funziona

### 1. Calendario del cliente

Un file per cliente, `data/<cliente>/calendario.yaml`, scritto dallo specialist. Il Copilota lo propone partendo dall'anno prima. Esempio SPX:

```yaml
- id: SALDI-FW26
  nome: Saldi FW26
  paesi: [IT, EU]
  fasi:
    - {id: MD1, dal: 2026-12-18, al: 2026-12-25}
    - {id: MD2, dal: 2026-12-26, al: 2027-02-28}
  piattaforme: [google]
  materiali_attesi: {copy: 2026-12-04, creativita: 2026-12-09, url_saldi: 2026-12-15}
  budget: {google: "da media plan"}
  stessa_promo_anno_prima: SALDI-FW25
```

### 2. Passi standard, con le date calcolate dal calendario

| Quando | Passo | Chi |
|---|---|---|
| Inizio − 14 gg | Materiali: copy, creatività, URL dei saldi. Se mancano, il promemoria al cliente è già scritto | Specialist |
| Inizio − 10 gg | Brief della promo: il controllo che c'è già (campagna nuova o asset group in una esistente, budget a passi) | Specialist, senior se serve |
| Inizio − 7 gg | Setup in bozza o in pausa. Claude prepara copy e asset nei limiti di caratteri | Claude prepara, specialist carica |
| Inizio − 2 gg | **Controllo prima del via**, vedi sotto | Copilota, specialist |
| Inizio | Switch. La persona conferma; il Copilota mette le campagne coinvolte in «Non toccare» | Specialist |
| Inizio + 2 gg | Primo controllo: spesa, impression perse per budget, URL che rispondono | Copilota |
| Cambio fase (MD1 → MD2) | Stessa sequenza, più corta | Specialist |
| Fine | **Ritorno alla normalità**, vedi sotto | Specialist |
| Fine + 14 gg | Esito contro la stessa promo dell'anno prima | Copilota, senior |

### 3. Controllo prima del via

Usa i moduli che ci sono già:
- **Segnali**: tracciamento verde, conversioni giuste come primarie. Una promo con il tracciamento rotto si ferma qui.
- **Post-click**: gli URL dei saldi rispondono, sono tracciati e coerenti con gli annunci.
- **Apprendimento e test**: niente test in corso sulle campagne della promo, niente cambi strutturali in apprendimento a ridosso del via.
- **Registro**: nessuna modifica di budget o target negli ultimi 7 giorni sulle stesse campagne.
- **Creatività**: abbastanza concept e formati per la promo (mappa della diversità).

Ogni punto ha un esito verde, giallo o rosso, con il testo pronto per il ticket.

### 4. Ritorno alla normalità

È la parte che oggi si dimentica più spesso:
- le campagne o gli asset group della promo vanno in pausa, non eliminati;
- tornano i budget di partenza (la regola `fine_promo: torna_al_budget_di_partenza` c'è già);
- si tolgono sitelink, estensioni promozione e testi con date scadute;
- si annotano le correzioni di stagionalità usate, se sono state usate.

Nell'esempio delle task: nei gruppi in pausa di FR, ES e PL c'erano ancora i domini come nome attività. Un controllo di fine promo lo avrebbe segnalato.

### 5. Esito contro l'anno prima

A fine promo il tool confronta spesa, conversioni e valore con la stessa promo dell'anno prima. Usa il costo per lead del CRM o il margine, quando ci sono. Serve lo storico di un anno: va preso da Ads Guardian o dall'estrazione notturna in BigQuery, perché oggi il Copilota vede al massimo 8 settimane.

## Regole nuove in `regole.yaml`

Le regole entrano come sezione `promo:`, con lo stesso formato delle proposte (`proponi_se`, `non_proporre_se`, `procedura`, `verifica`):

1. **Promo dentro le campagne che ci sono.** Asset group, annunci o creatività della promo nelle campagne con i dati, non campagne nuove. Il brief fa già così; la regola vale per ogni fase.
2. **Budget pianificato.** Il +20% ogni 7 giorni ferma un boost di Natale fissato con il cliente, come il boost US del 16–31 dicembre. Proposta: il senior approva **una volta il piano** (importi e date). Ogni passo del piano diventa una voce del registro già approvata, e il giorno giusto la persona la conferma comunque nell'app. Human in the loop invariato, quattro occhi compresi.
3. **Correzioni di stagionalità di Google** solo per eventi brevi, con un salto del tasso di conversione atteso. Da verificare nella documentazione ufficiale prima di scriverla, come le altre regole delle piattaforme.
4. **Durante la promo non si tocca** niente sulle campagne coinvolte, tranne la pausa d'emergenza. Esiste già per il brief; si estende a ogni fase.

## Cosa serve

| Pezzo | Stato oggi | Nota |
|---|---|---|
| Brief promo, blocchi, ritorno del budget | C'è | Si riusa |
| Calendario per cliente | Da fare | File yaml, poi una pagina nell'app |
| Storico di un anno | Manca | Ads Guardian o BigQuery (fase 01) |
| Budget pianificato nell'esecutore | Da fare | Tocca `esecuzione` in `regole.yaml`: da decidere con cura |
| Bing | Fuori perimetro | Le task SPX lo usano: da decidere se entra |
| Feed Merchant (prezzi saldi) | Fuori perimetro | Al massimo un controllo in sola lettura |

## Decisioni da prendere

1. Il modulo entra come fase nuova (per esempio `05b_promo.md`, dopo il briefing) o come estensione della fase 05?
2. Budget pianificato: va bene «il senior approva il piano una volta, la persona conferma ogni passo»?
3. Bing entra nel perimetro, almeno in lettura per i promemoria?
4. Su quale cliente si prova? SPX ha i saldi FW26 adesso, con le date nelle task (setup Search 04/12, PMax 09/12, switch 18/12, MD2 26/12). Però non è tra i clienti del prototipo.
