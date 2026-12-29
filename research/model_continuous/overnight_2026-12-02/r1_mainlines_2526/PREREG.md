# R1 PREREG — NBA/NHL Kalshi main lines, 2025-26 season (paper only)

Model Researcher overnight round R1, written Dec 2 2026 ~10:40 PM PT, committed BEFORE any ask/outcome scoring.
Candle fetch was in progress at commit time; no hit-vs-ask, Brier or log-loss had been computed.

## Sample (fresh; never in the look ledger)
- Kalshi public historical markets KXNBAGAME/SPREAD/TOTAL, KXNHLGAME/SPREAD/TOTAL, 2025-26 regular season
  (NBA 2025-10-21..2026-04-12, NHL 2025-10-07..2026-04-16), joined to the frozen walk-forward model
  `gamelines-rebuild-v2` (research/gamelines_rebuild_2026_11_04, season 2025, eligible_oos; price-free; built Nov 4 2026).
- Sample ids: `r1_kx_mainlines_2526_nba`, `r1_kx_mainlines_2526_nhl`.
- Model p per Kalshi strike from the saved Gaussian (home/away means, covariance); ML p from the saved ML row.
  Rungs with model p outside [0.05, 0.95] were not fetched (except ML).
- Quote: last hourly candle with end_ts <= ESPN scheduled start (window start-3h..start). YES side at yes_ask; NO side at 1 - yes_bid.
  Require 0 < bid <= ask < 1 and side ask in [0.02, 0.98]. Unique (ticker, side). Settled yes/no only.
- Caveat fixed in advance: the model file was built in Nov 2026, after these games; it is walk-forward (only earlier games
  used per date) but its design was chosen with this history available. Model-vs-ask results are labelled "walk-forward, not virgin".

## Frozen split (by Pacific/ET game date)
- TRAIN: dates < 2026-01-15. TEST: dates >= 2026-01-15. No refit on test.

## Cells
league (NBA, NHL) x family (ML, SPREAD, TOTAL) x side (YES, NO) = 12 cells, plus pooled per league.
Ask buckets (descriptive): [.02,.10),[.10,.20),...,[.90,.98].

## Pre-declared metrics on TEST (game-clustered bootstrap, seed 20261203, 2000 draws)
Per cell:
1. hit - ask (pts) and fee-adjusted r = y - a - 0.07a(1-a) (c per $1 contract).
2. C_off: ask + c, c = train mean(hit - ask) for the cell. dBrier and dLogloss vs raw ask.
3. C_lin: logistic y ~ a + b*logit(ask), fit on train cell. dBrier and dLogloss vs raw ask.
4. M: model p alone vs raw ask: dBrier, dLogloss.
5. Blend: y ~ a + b1*logit(ask) + b2*logit(model_p), fit on train. Report b2 with game-bootstrap CI on train,
   and test dBrier/dLogloss vs C_lin (does the model add information beyond the ask?).
6. Edge rule fixed on train: take side when Blend p - ask - fee > 0; report test n and mean r with CI.
Formal Holm family = all 12 cells x 8 statistics (hit-ask, C_off dB, C_off dLL, C_lin dB, C_lin dLL, M dB, Blend-vs-C_lin dB, edge r) = 96, plus 3 statistics x 2 leagues pooled = 102. Missing = p 1.
Descriptive (not in Holm): ask-bucket reliability tables; 80%-floor slice (side ask >= 0.75 and model >= 0.80): hit vs ask vs model.

## Decision rule
Nothing is promoted from a historical season. A calibrator "beats the ask" only if both its test dBrier and dLogloss
Holm-adjusted CIs are below 0. Any such result becomes a forward-test candidate only (existing promotion rule).

## Amendment A1 (Dec 2 ~11:10 PM PT, before any R1 scoring; candles ~55% fetched, nothing scored)
Web Research Scout #161 gate: TEST sides with min(model p, ask) >= 0.80, per league pooled over families/sides:
hit - ask (pts) and hit - min(model, ask) (pts). 4 statistics, added to the R1 Holm family (102 -> 106).
Fee-free hit/ask ratio reported descriptively next to hit - ask (IDEA-187; combos pay one fee on the product).
NCAAB 2025-26 favourites part of #161: CBB 2025-26 Kalshi winners overlap CLOSED samples (cbb_restform_kalshi_pretip_winner_dec2025_nov2026, cbb_track replay) -> queued, not run.
