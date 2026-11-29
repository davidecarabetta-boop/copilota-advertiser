# Diagnosi da fare con Claude

Sette verifiche della checklist delle campagne (`config/diagnosi.yaml`, `fonte: chat`) non si possono calcolare con i dati del Copilota. Si fanno in chat con gli MCP ufficiali, e la risposta torna nell'app.

| Verifica | Misura (una sola) | Dati da leggere |
|---|---|---|
| `termini_ricerca` | % della spesa su termini senza conversioni o fuori tema | Google: `search_term_view`, 30 giorni |
| `annunci` | % degli annunci RSA con efficacia scarsa o media | Google: `ad_group_ad` con `ad_strength` |
| `canali` | % della spesa fuori da Search e Shopping | Google: spaccato per canale della PMax |
| `brand` | % delle conversioni da ricerche del brand | Google: search term insights della PMax |
| `asset` | numero di asset group senza video verticale o con asset mancanti | Google: `asset_group`, `asset_group_asset` |
| `creativita` | % della spesa su annunci stanchi | Google: annunci Demand Gen con spesa, CTR, conversioni |
| `pubblico` | % della spesa su clienti esistenti o pubblici sovrapposti | Meta: ad set, pubblico, Advantage+ audience |

## Regole
- Solo dati letti dagli MCP nel periodo dichiarato. Se un dato non c'è, dirlo e non stimarlo.
- **Ogni numero della sintesi va in `numeri`.** L'app rifiuta la diagnosi se nella sintesi c'è un numero che non è tra quelli dichiarati (o tra le date del periodo).
- La sintesi è per l'advertiser: 2-3 frasi, cosa hai trovato e cosa proponi, niente gergo.
- Le proposte (negative, esclusioni, nuovi annunci) restano proposte: il livello di chi decide è in `config/regole.yaml`.

## Il blocco finale
```yaml
diagnosi:
  verifica: termini_ricerca
  campagna_id: "123456"
  periodo: {dal: 2026-10-23, al: 2026-11-21}
  misura: 23.5
  numeri: {spesa_totale: 1250, spesa_senza_conversioni: 293.75, termini: 14}
  sintesi: "Su 1.250 € di spesa, 293,75 € (23,5%) vanno su 14 termini senza conversioni. Proponi le negative."
  fonte: "MCP Google Ads, search_term_view"
```
Si incolla nella checklist della campagna, alla voce «Fai la diagnosi con Claude». La diagnosi vale 30 giorni (`soglie.yaml → diagnosi_chat`).
