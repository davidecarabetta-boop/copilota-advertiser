# E-commerce Google Ads + GA4: export per `scripts/import_agrieuro.py`

Per un cliente che vende online (obiettivo `vendita_con_valore`) il riscontro esterno non è il
CRM ma GA4. Ogni export si salva come JSON nella stessa cartella, con il nome indicato.
Date di esempio: dati fino a ieri (22/11), finestra assestata = 30 giorni che finiscono 7 giorni
prima (17/10–15/11).

## Google Ads (MCP `search_search`, customer id senza trattini)

| File | resource | fields | conditions |
|---|---|---|---|
| `daily.json` | `campaign` | `segments.date`, `campaign.id`, `campaign.name`, `campaign.advertising_channel_type`, `campaign.status`, `campaign.bidding_strategy_type`, `campaign_budget.amount_micros`, `metrics.cost_micros`, `metrics.impressions`, `metrics.clicks`, `metrics.conversions`, `metrics.conversions_value` | 60 giorni, `metrics.cost_micros > 0` |
| `snapshot.json` | `campaign` | `campaign.id`, `campaign.name`, `campaign.advertising_channel_type`, `campaign.bidding_strategy_type`, `campaign.bidding_strategy_system_status`, `campaign.maximize_conversion_value.target_roas`, `campaign.target_roas.target_roas`, `campaign.maximize_conversions.target_cpa_micros`, `campaign_budget.amount_micros`, `metrics.cost_micros`, `metrics.conversions`, `metrics.conversions_value`, `metrics.search_budget_lost_impression_share`, `metrics.search_rank_lost_impression_share` | finestra assestata, `metrics.cost_micros > 0` |
| `conv_actions.json` | `customer` | `segments.conversion_action_name`, `segments.conversion_action_category`, `metrics.conversions`, `metrics.conversions_value` | 30 giorni |
| `conv_by_action.json` | `campaign` | `campaign.id`, `campaign.name`, `segments.conversion_action_name`, `metrics.conversions`, `metrics.conversions_value`, `metrics.all_conversions`, `metrics.all_conversions_value` | finestra assestata, azioni con valore (es. `IN ('SITO','Profit')`) |

`conv_by_action.json` dice su quale azione ottimizza ogni campagna: quelle in
`PROFIT_ACTIONS` (valore = margine) danno `value_basis = profitto`, le altre `fatturato`.

Per la diagnosi (non serve all'import): `change_event` con `change_resource_type IN
('CAMPAIGN','CAMPAIGN_BUDGET')`, al massimo 30 giorni indietro, mostra cambi di target ROAS
(`maximizeConversionValue.targetRoas`) e di budget (`amountMicros`).

## GA4 (MCP `run_report`, filtro `sessionSourceMedium = google / cpc`)

| File | dimensions | metrics | date |
|---|---|---|---|
| `ga4_campaign.json` | `sessionCampaignId`, `sessionCampaignName` | `sessions`, `transactions`, `purchaseRevenue` | finestra assestata |
| `ga4_daily.json` | `date` | `sessions`, `transactions`, `purchaseRevenue` | 60 giorni |

GA4 attribuisce all'ultimo clic non diretto, Google Ads con il suo modello (anche
visualizzazioni e altri dispositivi): uno scarto del 20-50% è normale (`config/soglie.yaml`).

## Import

```
PYTHONPATH=src python scripts/import_agrieuro.py <cartella_export> data/<cliente> <customer_id> <CLIENTE> <dal> <al>
```
