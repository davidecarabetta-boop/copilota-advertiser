# Fase 08 – Scrittura tramite MCP ufficiali, con guardrail negli hook

## Obiettivo
Permettere agli advertiser di eseguire dalla chat le modifiche consentite usando gli MCP ufficiali Google Ads e Meta Ads, con le regole di `config/regole.yaml` applicate da **hook `PreToolUse` di Claude Code** che l'utente non può togliere.

## Prerequisiti
- Fasi 05 e 07 stabili da almeno 1 mese.
- In `regole.yaml → strumenti_mcp` ogni strumento dei due MCP è classificato: `lettura`, oppure `scrittura` con l'azione a cui corrisponde.
- Possibilità di distribuire **impostazioni gestite** (managed settings) di Claude Code ai PC degli advertiser.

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
- Gli hook funzionano **solo in Claude Code**. Per gli advertiser i connettori Google Ads e Meta Ads in scrittura non vanno abilitati su claude.ai web o desktop chat, dove gli hook non esistono.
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
1. Solo livello `puoi_farlo`, solo account pilota, solo Meta o solo Google (quello con l'MCP più completo).
2. Coda di approvazione per il senior.
3. Estensione a tutti gli account.

## Fatto quando
Un mese di uso senza modifiche annullate per errore e tutti i test di blocco verdi.
