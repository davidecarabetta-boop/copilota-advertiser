# Fase 06 – Interfaccia (sola lettura)

## Obiettivo
Portare in produzione il mockup (`docs/mockup.html`) con i dati veri, **senza scrittura sulle piattaforme**.

## Attività
- App FastAPI con login Google Workspace; ogni advertiser vede solo gli account assegnati, il senior vede tutto.
- Grafica: quella di Ads Guardian (palette, font, componenti); demo nell'artefatto "Copilota Rattix".
- **Due viste, stessi dati e stesse regole:**
  - **Vista ADV** (advertiser, ogni giorno, al massimo 8 settimane): Cosa fare oggi, Da non toccare, Andamento, Segnali come cancello, e l'**albero dell'account**: tipo campagna e funnel → campagna → gruppo (ad group, asset group, ad set) → inserzione. Ogni riga ha le sue metriche, lo stato (apprendimento, test, raffreddamento) e i finding agganciati; si apre un livello alla volta. Posizionamenti, dispositivi e post-click si leggono dentro il nodo aperto. Le schede Creatività, Post-click e Test restano come viste trasversali.
  - **Vista business** (senior e cliente, settimana o mese): KPI di business, pareggio e margine per linea, incrementalità (lift, fattori), misurazione, test da proporre e registro, trend di mesi. Le decisioni prese qui diventano vincoli e attività nella vista ADV.
- Azioni disponibili in questa fase:
  - segna come fatta / scartata (con motivo);
  - "Chiedi l'ok al senior" → coda di approvazione (solo registrazione, nessuna scrittura sulle piattaforme);
  - "Apri ticket" → crea il ticket per il team analytics (canale da decidere);
  - "Invia al tool creativo" → solo se l'integrazione è pronta (fase 09), altrimenti copia del brief;
  - copia delle negative keyword pronte da incollare.
- Link diretto all'oggetto nella piattaforma (campagna, ad set, annuncio) per ogni attività.

## Fatto quando
Gli advertiser pilota usano l'interfaccia ogni giorno al posto dei loro fogli o note.
