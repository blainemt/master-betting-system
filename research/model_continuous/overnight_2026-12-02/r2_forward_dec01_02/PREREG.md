# R2 PREREG — forward cohort Dec 1-2 2026, public Kalshi NBA/NHL props + main lines, hit vs ask (paper only)

Written Dec 2 2026 ~10:50 PM PT, committed BEFORE scoring. Candles and settlements were fetched (`fetch.py`, `fetch_candles.py`); no hit-vs-ask was computed.

## Why this sample
Every Nov 6-27 prop sample (k_legs, exp43 public universe) is CLOSED (>=3 looks). The only fresh prop data is the forward cohort.
- PRIMARY (fresh, sample id `r2_fwd_public_dec01_02`): games on Pacific dates 2026-12-01 and 2026-12-02.
- Nov 30 shown separately, labelled EXPOSED (Strategy Lab Exp 118/136 already showed Nov 30 once each). Not in Holm.
- CBB excluded entirely (sealed NCAAB look; no peeking). NFL: no games in window.
- No model p exists for these legs (prediction files overwritten; quote-time log starts Dec 3). This is an ask-only, market-calibration test: n_model=0.

## Rows
Series: KXNBAPTS/REB/AST/3PT/PRA/STL/BLK, KXNHLPTS/AST/GOAL/SAVE, KXNBAGAME/SPREAD/TOTAL/TEAMTOTAL, KXNHLGAME/SPREAD/TOTAL.
Quote = last hourly candle with end_ts <= ESPN scheduled start (window start-3h..start). YES at yes_ask, NO at 1 - yes_bid; 0 < bid <= ask < 1; side ask in [0.02, 0.98].
Outcome: result yes/no only; scalar (DNP) settlements counted and reported separately, excluded from hit rates. Unique (ticker, side). Cluster = event (game).
Fee-adjusted r = y - a - 0.07a(1-a), cents per $1 contract.

## Pre-declared tests on PRIMARY (game-clustered bootstrap, seed 20261203, 2000 draws); predictions come from closed-sample findings
- H1 pooled props+main lines, side ask >= 0.825 (MR-19 floor): hit - ask. Prediction in [-3, +1] pts.
- H2 NBA PRA YES+NO, ask .70-.98: hit - ask < 0.
- H3 NBA 3PM NO, ask .80-.98: hit - ask < 0.
- H4 NBA NO pts/3pm/reb/ast, ask .85-.98: hit - ask < 0 (Exp 136).
- H5 NHL props NO, ask .85-.98: hit - ask < 0.
- H6 "least wrong" set (NBA points YES, 3PM YES, rebounds NO, NHL points NO), ask >= .80: hit - ask >= -1.
- H7 NBA+NHL main lines (GAME/SPREAD/TOTAL/TEAMTOTAL), ask >= .80: hit - ask.
- H8 MR-19 ask-only calibrated p (p = ask - 0.011) vs raw ask, sides with ask >= .75: dBrier, dLogloss.
- Ranking grid (all in Holm): league x family x side x ask band {[.50,.70),[.70,.825),[.825,.90),[.90,.98]}, hit - ask and r; cells with n_games < 10 reported but flagged THIN.
Holm across H1-H8 (9 statistics) + every ranking cell's hit-ask (r is a monotone transform within a cell, not counted twice).
Two dates: IDEA-56 TOO SHORT. Nothing can be promoted from this; it is a direction check of tonight's avoid/least-wrong lists.
