# Fase 08 – Scrittura: Google con le API e l'esecutore, Meta con l'MCP ufficiale e gli hook

## Obiettivo
Permettere di applicare le modifiche approvate nel registro, sempre con una persona che conferma: **su Google Ads con le API** e l'esecutore stretto (sezione qui sotto), **su Meta con l'MCP ufficiale** e le regole di `config/regole.yaml` applicate da **hook `PreToolUse` di Claude Code** che l'utente non può togliere. Il connettore MCP ufficiale di Google non si usa.

## Prerequisiti
- Fasi 05 e 07 stabili da almeno 1 mese.
- In `regole.yaml → strumenti_mcp` ogni strumento dell'MCP di Meta (e, finché è collegato nel prototipo, di quello di Google) è classificato: `lettura`, oppure `scrittura` con l'azione a cui corrisponde.
- Possibilità di distribuire **impostazioni gestite** (managed settings) di Claude Code ai PC degli advertiser.

## Google Ads: solo API, con un esecutore stretto (decisioni 2026-11-29 e 2026-11-30)
Il connettore ufficiale Google Ads v0.0.6 scrive solo asset in libreria, video ed etichette: non cambia budget, target né stato delle campagne. Il 30/11 si è deciso di non usarlo affatto: **per Google si usano solo le API**, per leggere e per modificare, così c'è un solo collegamento da controllare. Le voci approvate si applicano con `src/copilota/executor.py`. Si parte da budget, CPA target e stato; negative, nuovi RSA, esclusioni e asset si aggiungono all'esecutore una alla volta, ciascuna dopo un mese di prove a vuoto senza errori. Nel frattempo il tool prepara il testo per Google Ads Editor. Su Meta resta l'MCP ufficiale con gli hook qui sotto.

**Human in the loop sempre, non configurabile** (`regole.yaml → esecuzione`; se qualcuno prova ad allentarlo, l'esecutore si ferma):
1. **Due passi separati.** *Prepara*: controlli, rilettura del valore su Google, prova a vuoto con `validate_only`, anteprima che scade dopo 15 minuti. Non cambia niente; lo può chiedere anche Claude. *Conferma*: solo una persona, dal pulsante dell'app, in una pagina a parte.
2. **Solo voci approvate, una modifica per conferma**, niente valori liberi: si applica il valore scritto nella voce.
3. **Ruolo e quattro occhi.** Conferma chi arriva al livello di chi decide; per budget, target, struttura e strategia chi conferma non può essere chi ha approvato.
4. **Conferma scritta.** Per budget, target e stato si riscrive il valore nuovo.
5. **Limiti di `regole.yaml`.** Oltre la variazione massima l'esecutore rifiuta e la modifica la fa a mano il senior. Vale anche il raffreddamento, il massimo di modifiche al giorno, il blocco con Segnali rossi, apprendimento e test. Budget condivisi e strategie di portafoglio: rifiuta.
6. **Rilettura alla conferma.** Se su Google il valore è cambiato dopo l'anteprima, non applica niente.
7. **Riautenticazione.** La scrittura vera parte solo se chi conferma ha appena rifatto l'accesso Google (password e 2FA). In locale non c'è, quindi in locale non si scrive mai.
8. **Claude non conferma.** `hooks/blocca_conferme.py` gli blocca pagine di conferma, codice di conferma e credenziali di scrittura, da shell, web e browser.
9. **Credenziali separate.** Quelle di scrittura (`GOOGLE_ADS_WRITE_*`) stanno solo nel server dell'app, in Secret Manager, con un utente Google Ads diverso da quello di lettura. Mai sul PC dell'advertiser.
10. **Interruttore generale** `esecuzione.scrittura_attiva: false` fino all'avvio della fase 08: la conferma fa tutti i controlli e si ferma prima di scrivere.
11. **Registro.** Ogni anteprima e conferma resta in `executions` (chi ha preparato, chi ha confermato, prima e dopo, esito); la voce passa ad «applicata» con il nome di chi ha confermato.

Per accenderlo servono: developer token con accesso Basic, utente di scrittura nell'MCC, hosting con Google Workspace SSO e riautenticazione, un mese di prove a vuoto su Rattix senza errori. Si parte con budget e pausa/riattivazione su un solo account.

## Due modalità separate: lettura e applicazione
Lettura e scrittura **non stanno mai nella stessa sessione** (`regole.yaml → modalita`).

| | Modalità lettura | Modalità applicazione |
|---|---|---|
| A cosa serve | Fotografia, selezione, diagnosi, proposte, chat dell'advertiser, MCP del Copilota | Applicare una voce del registro già approvata |
| Come si entra | Sempre, è la modalità normale | Solo con `/applica <entry_id>`, impostazioni proprie |
| Strumenti MCP | Solo quelli in `strumenti_mcp.<piattaforma>.lettura` | Solo le scritture mappate all'azione della voce, più le letture per il valore attuale |
| Hook | `hooks/blocca_scritture.py`, **sempre attivo** anche dopo questa fase | `hooks/guardrail.py` + `hooks/log.py` |
| Cosa produce | Voci del registro "da decidere" | Voce "applicata", con valore prima e dopo |
| Accesso alla piattaforma | Utente con ruolo **sola lettura** (Google Ads) / analista (Meta) | Utente diverso, con permesso di modifica, usato solo qui |

Tre difese, una sopra l'altra:
1. **Accessi**: chi legge non ha il permesso di modificare sulla piattaforma, quindi anche un hook rotto non può scrivere. Da verificare se il connettore accetta due collegamenti con account diversi; se no, restano le difese 2 e 3.
2. **Ingresso unico**: alla scrittura si arriva solo da `/applica`, che accetta l'id di una voce approvata e nient'altro (niente valori liberi). Dalla chat di analisi non si scrive mai.
3. **Hook**: in lettura blocca tutto ciò che non è classificato come lettura (fail closed, anche se `regole.yaml` non si legge); in applicazione controlla che la chiamata coincida con la voce (account, oggetto, azione, valore) e applica le regole qui sotto.

## Perimetro di sicurezza
- Gli hook funzionano **solo in Claude Code**. Per gli advertiser il connettore Meta Ads in scrittura (e quello Google, che non si usa) non vanno abilitati su claude.ai web o desktop chat, dove gli hook non esistono.
- Le impostazioni gestite contengono: gli hook, le regole `deny` sugli strumenti vietati e il divieto di disattivare gli hook.
- Ogni strumento **non classificato** in `strumenti_mcp` è bloccato in entrambe le modalità (nuovi strumenti aggiunti dalle piattaforme compresi).
- Gli hook leggono `regole.yaml`: il Python che li esegue deve avere PyYAML.

## Hook `PreToolUse` della modalità applicazione (`hooks/guardrail.py`)
Riceve nome e argomenti dello strumento MCP e risponde consenti / blocca con un motivo in italiano che Claude mostra all'advertiser. Controlli, leggendo `regole.yaml` e `soglie.yaml`:
0. esiste una voce **approvata** del registro (`change_log`) e la chiamata coincide con la voce: account, oggetto, azione, valore;
1. strumento mappato a un'azione e azione non `vietato`;
2. ruolo dell'utente (advertiser / senior) rispetto al livello dell'azione;
3. Segnali dell'account non rossi (letti dal Copilota);
4. oggetto non in apprendimento (lettura con l'MCP o dal Copilota);
5. raffreddamento rispettato (dal log);
6. variazione entro il limite percentuale: l'hook legge il valore attuale prima di consentire;
7. limite giornaliero di modifiche per account;
8. valore uguale alla proposta del Copilota per quell'oggetto (niente valori liberi);
9. linee guida del brand del cliente.

Azioni `serve_senior` chieste da un advertiser: blocco + creazione della richiesta nella coda di approvazione. Il senior la esegue dalla sua sessione, e l'hook ricontrolla tutto.

Avviso Meta: se la modifica può far ripartire l'apprendimento, l'hook risponde con una richiesta di conferma esplicita.

## Hook `PostToolUse` (`hooks/log.py`)
Scrive in `change_log`: utente, account, strumento, argomenti, valore prima (letto dal PreToolUse), valore dopo, finding di origine, `task_id`, esito. Se c'è il `task_id`, segna l'attività come fatta e fa partire il controllo dell'esito (fase 05). Da qui:
- **Annulla** entro 7 giorni: il Copilota propone la modifica inversa, che ripassa dagli hook.
- Report settimanale per il senior delle modifiche fatte.

## Test
Un test automatico per ogni regola di `regole.yaml` che dimostra il blocco, più un test per uno strumento non mappato.

## Rilascio graduale
1. Google con l'esecutore: budget e pausa su un solo account pilota. Poi Meta con l'MCP, solo livello `puoi_farlo`, sullo stesso account.
2. Coda di approvazione per il senior.
3. Estensione a tutti gli account.

## Fatto quando
Un mese di uso senza modifiche annullate per errore e tutti i test di blocco verdi.
