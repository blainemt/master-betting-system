# R4 PREREG — Kalshi NBA/NHL player props, 2025-26 season, hit vs ask by family x side x ask band (paper only)

Written Dec 2 2026 ~11:00 PM PT, committed BEFORE candles are fetched or anything is scored.
Purpose: extend the "least wrong / avoid" ranking (Exp 136, 9df27f079, MR-19, R2) to a FRESH, much larger sample with a frozen chronological split.
All Nov 6-27 2026 prop samples are CLOSED; this 2025-26 history is not in the ledger. Sample id `r4_kx_props_2526`.

## Rows
- Kalshi public historical markets KXNBAPTS, KXNBA3PT, KXNBAREB, KXNBAAST (NBA, Nov 2025 - Jun 2026) and KXNHLPTS (NHL). PRA had no historical markets.
- Candle fetch order is a seeded random shuffle (seed 20261203) of all tickers, so if the fetch is cut short by the 8:30 AM deadline the
  fetched set is a random subsample; the scorer uses whatever was fetched by the cut-off and reports the fraction.
- Quote: last hourly candle with end_ts <= ESPN scheduled start (window start-3h..start). YES at yes_ask, NO at 1 - yes_bid;
  0 < bid <= ask < 1; side ask in [0.02, 0.98]; result yes/no only (scalar/DNP counted, excluded). Cluster = game (event date+teams).
- No model p exists for these legs (n_model = 0); market calibration only.
## Frozen split
TRAIN: event dates < 2026-03-01. TEST: >= 2026-03-01 (includes playoffs; also reported regular-season-only as descriptive).
## Formal statistics on TEST (game-clustered bootstrap, seed 20261203, 2000 draws); Holm across all
1. Grid: family (5) x side (2) x ask band {[.50,.70),[.70,.825),[.825,.90),[.90,.98]} = 40 cells: hit - ask (pts); fee-adjusted r reported alongside.
2. Calibrator per family x side (10): C_lin y ~ a + b*logit(ask) fit on TRAIN; TEST dBrier and dLogloss vs raw ask (20 stats).
3. Pooled all families, side ask >= 0.825 (MR-19 floor): hit - ask (1 stat).
4. Persistence: across the 40 grid cells, slope of TEST hit-ask on TRAIN hit-ask (cells weighted by test n), CI by game bootstrap (1 stat).
Total 62. Descriptive: calibrated p from C_lin at ask .80/.825/.85/.90/.95 per family x side; train-period grid.
## Decision
Ranking advice for Dec 3 uses cells whose TEST sign agrees with TRAIN and with the Dec 1-2 forward cohort (R2). Nothing is promoted.

## Amendment A1 (Dec 2 ~11:10 PM PT, before any R4 candle was fetched or scored)
(a) IDEA-187: every grid cell also reports fee-free hit/ask ratio with game-clustered CI (same cells; descriptive, no new Holm entries — hit - ask is already the fee-free primary).
(b) Same-player pairs (compare Strategy Lab Exp 132: NBA NN 1.060, YY 1.053, YN 0.887): NBA only; same player code and game, two different families among pts/3pm/reb/ast;
    per (player, game, family, side) keep the single rung with side ask in [.70, .98] closest to .85; pair types NN, YY, YN (mixed sides).
    Statistic: TEST joint hit / product of asks, ratio-of-means with game-clustered CI. 3 statistics added to Holm. Train shown descriptively.
(c) Scout #162/#163 starter floors, ask-conditional only: NBA points YES at the 10+ rung (strike 9.5), TEST, side ask >= .90 and ask >= .95: hit - ask. 2 statistics added to Holm.
    No ppg/minutes data is joined (proxy: the market's own 10+ ask); stated as a limitation.
Holm family 62 -> 67.
