# Leg filters for the Dec 30 2026 ladders (GB-200)

Written Dec 29 2026, ~9:15 PM PT. Paper research. The gate reads the JSON block below.

## Active filters (machine-readable)

No extra blocking filters. Blaine decided at 8:57 PM PT that both daily ladders use a hard 85%+ per-leg floor on both model_p and the side ask, and that every leg still has to pass the model. He declined the stricter proposal (93%+ legs, max 2 legs per game, college limits), so none of those are added here. No sport, series, team or player is excluded.

The floor itself is set by the caller: pass `--model-gate-floor 0.85` (and `--prob-floor 0.85`) to the placer. The gate accepts any floor the caller passes. As of 9:12 PM PT the placer default for `--model-gate-floor` is still 0.90, so a ladder run without the flag uses 90%.

```json
{
  "exclude_series": [],
  "exclude_tickers": [],
  "exclude_players": [],
  "exclude_sports": [],
  "exclude_teams": [],
  "allowed_sports": []
}
```

## Evidence behind "no extra blocks"

Distinct real Kalshi ticket legs priced 80%+, from research/gb200_zero_miss. Discovery means placed on or before Dec 27. Holdout means placed Dec 28-29 and was scored once.

| Sport | Candidate avoid rule | Discovery flagged | Discovery rest | Holdout flagged | Holdout rest | Verdict |
|---|---|---|---|---|---|---|
| CBB | price 80-85% | n=67, hit 73.1% vs price 82.0% | hit 89.0% | n=20, hit 75.0% vs price 82.1% | hit 92.1% | Confirmed, but already removed by the 85% ask floor, so no extra rule is needed |
| CBB | college totals | n=253, hit 84.2% vs 89.4% | hit 89.6% | n=99, hit 93.9% vs 91.5% | hit 88.2% | Reversed on holdout, not a block |
| NBA | protected (PROT) legs | n=956, hit 87.3% vs 90.2% | hit 89.6% | n=171, hit 93.0% vs 91.8% | hit 91.2% | Reversed, not a block |
| NBA | started 1-50% of last 10 | n=582, hit 85.9% vs 89.7% | hit 89.6% | n=22, hit 95.5% | hit 92.0% | Reversed, not a block |
| NBA | placed 8-24h before start | n=198, hit 81.8% vs 85.6% | hit 89.5% | n=194, hit 94.9% | hit 86.8% | Reversed, not a block |
| NBA | live leg | n=438, hit 86.8% vs 90.0% | hit 89.4% | n=17, hit 88.2% vs 90.6% | hit 92.5% | Same direction, small n. Watch only |
| NBA | recorded model below 80% | n=382, hit 86.4% vs 89.0% | hit 89.4% | n=8, hit 87.5% | hit 92.4% | Small n. The gate's model_p >= ask rule already covers this |
| NHL | spread | n=52, hit 80.8% vs 86.7% | hit 89.7% | n=18, hit 88.9% vs 90.3% | hit 94.4% | Same direction, small n. Watch only |
| NFL | protected (PROT) legs | n=133, hit 75.9% vs 88.8% | hit 86.6% | n=20, hit 90.0% | n=10, hit 90.0% | Not confirmed |

## NCAAB game-line model (new coverage)

research/live_snipe/game_line_model.py now prices KXNCAAMB spread, total and moneyline legs from the frozen NCAAB capture forecasts (research/ncaab/capture/forecasts, refreshed about every 2h). Calibration was fit on games through Dec 27. Holdout is Dec 28-29, using real Kalshi pregame quotes from the C1 shadow log, settled from final scores.

Gate pass means model_p >= 0.85, ask >= 0.85 and model_p >= ask.

| Set | Spread passes | Spread hit | ML passes | ML hit | Total passes | Total hit |
|---|---|---|---|---|---|---|
| Discovery Dec 1-16 (oos legs) | 681 | 92.4% | 85 | 89.4% | 887 | 90.0% |
| Holdout Dec 28-29 | 127 | 92.9% | 7 | 100% | 174 | 83.3% |

Holdout NCAAB totals ran about 4.3 points above the forecast on average. Total legs where the model was more confident than the ask hit only 83.3% on holdout. This is a watch item, not a block, because college limits were declined. Spreads and moneylines held up.

On the Dec 30 NCAAB board (shadow quotes, latest run), 106 side-legs across 35 games pass the 0.85 gate: 39 spreads, 6 moneylines, 61 totals. 62 pass at 0.90.
