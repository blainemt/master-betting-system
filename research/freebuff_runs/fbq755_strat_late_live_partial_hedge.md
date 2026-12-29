# FBQ-755: Late-game partial hedges for surviving big-upside tickets

**Verdict: INCONCLUSIVE**

## Result

The requested late-game partial-hedge test cannot be estimated from the allowed derived inputs. The quote-time-log directory contains **531 parquet files** and passes the multi-date quote/results coverage audit, but every quote row is pregame (`3,079,660` of `3,079,660`). There are therefore no synchronized in-game opposing prices for the hedge decision. No ROI, EDGE, or maker-priced claim is made.

The script nevertheless ran a strict F1/F2 mechanism diagnostic using two newly constructed, lagged variables: `prior_foul_pressure` and `prior_shot_geometry`. These are predictive covariates only, not a hedge simulation. Detailed metrics are in `fbq755_strat_late_live_partial_hedge.json`; predictions are in `fbq755_strat_late_live_partial_hedge_preds.csv`.

## Walk-forward diagnostic

| Fold | Test rows | Test dates | Model Brier | Market Brier | Clustered 95% CI for model-market Brier difference |
|---|---:|---:|---:|---:|---|
| F1 | 25,256 | 162 | 0.244639 | 0.244754 | [-0.000437, 0.000207] |
| F2 | 23,975 | 161 | 0.245148 | 0.245371 | [-0.000534, 0.000054] |

## Guardrails and strongest counterargument

- `translated_main_fair` rows were not used for any ROI or EDGE claim; no real-vig or Kalshi hedge execution claim is asserted.
- No SQLite database was opened. No recorder, daemon, live model, trading API, or bet was touched.
- ET dates are taken from the existing `date_et` field and the lagged box-score features use only prior games.
- The strongest counterargument is decisive here: a static pregame leg outcome cannot identify a late-game hedge fill, adverse selection, stake recovery, or log-wealth effect. A favorable static Brier result would not establish the proposed policy.

## Required follow-up data

An estimable rerun needs archived live opposing asks/bids synchronized to surviving-ticket state for F1/F2, plus the full multi-date F3 quote-time-log/results join. Until then the correct disposition is **INCONCLUSIVE**, not NO EDGE or EDGE.
