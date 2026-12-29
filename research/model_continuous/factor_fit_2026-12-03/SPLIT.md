# Frozen chronological split — factor_fit_2026-12-03 (NHL opp starter SV% × team B2B)

Written and committed BEFORE any scoring (no outcomes or ask-vs-hit statistics were computed for this sample).

## Sample id
`ff03_nhl_opp_svz_b2b_r5` (new; not a variant of a closed LOOK_LEDGER sample).

## Rule (frozen now)
- TRAIN: market date `< 2026-03-06`
- TEST: market date `>= 2026-03-06`

This is the already-frozen R5 NHL_GOALAST median event date (R5 PREREG A1, commit `1dfb44276`), computed from market lists, not from outcomes. It is reused so the cut is not chosen after seeing the joined goalie panel.

## Universe
R5 take of `KXNHLGOAL` and `KXNHLAST` in `research/model_continuous/overnight_2026-12-02/r5_ext_props_hist/cache/` (existing candles and universe; do not regenerate). YES sides only, last hourly quote at or before start, `0.02 <= ask <= 0.98`, unique `(ticker, side)`. A market is kept only if the opposing starter can be joined on (game date, opponent team) to `research/analysis/nhl_goalies.pkl`. Games after the goalie file's 2025-26 regular-season end (~2026-04-16), including most playoffs, are dropped and counted.

Primary statistics are on TEST. TRAIN is used only to fit coefficients and is shown for sign-replication, not promotion.
