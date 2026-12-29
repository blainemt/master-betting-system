# MR-78 PREREG — NCAAB alt-spread YES at ask 0.75–0.90 when the served model is far below the ask

Written Dec 24 2026 ~1:35 AM PT, before any date-split, clustered-CI, or replication scoring of this hypothesis.

## Disclosure of prior looks (selection bias)
- Before writing this, the overnight calibration sweep printed pooled quote-time-log tables of hit vs ask by sport/market/side/ask band (Dec 3–23, 2026). NCAAB spread YES, ask [0.75,0.90): n=391, hit 0.8440 vs ask 0.8165 (+2.75 pp), taker ROI +1.46%.
- A follow-up split by model_p showed model_p <= 0.60: n=71, hit 0.9014 vs ask 0.7986. That split is therefore NOT blind. The date-split and the independent replication below are the honest tests.
- The forward tracker (legs kept only when max(model_p, cal_p) >= 0.70) showed NCAAB spread YES [0.75,0.90) at hit 0.8131 vs ask 0.8239 (-1.08 pp), i.e. the opposite sign on the model-covered subset.

## Hypothesis (two-sided)
H: On real Kalshi NCAAB full-game spread YES contracts ("team wins by over X.5") with side ask in [0.75, 0.90), the realized hit rate differs from the ask after the exact Kalshi taker fee. Direction is not assumed.
Secondary H2: the difference is larger when the served NCAAB model (`cbb_track_travel_v1` in the quote log) puts model_p at least 15 pp below the ask (ask - model_p >= 0.15), i.e. the market is right and the model's disagreement is noise (consistent with the Dec 23 ask-gap diagnosis: disagreement slope ~0).

## Data
- Primary: `research/model_continuous/quote_time_log/log/snap_*.parquet`, one quote per (ticker, side): pregame snapshot with minutes_to_tip in [5, 240] closest to 30 (later snapshot on ties), identical to `score_quote_log.py`. Outcomes from public Kalshi market results (scratch cache). Exclude voids/scalar and invalid asks.
- Replication: `research/ncaab/ask_gap_diagnosis/contracts.parquet` (last pre-tip capture quote, official frozen forecast p_model), restricted to KXNCAAMBSPREAD.

## Splits
- Early (exploratory, already partly seen pooled): PT game dates <= 2026-12-13.
- Late (holdout): PT game dates >= 2026-12-16. Nov 28–29 not present.

## Metrics
- hit - ask (pp) and taker ROI after fee = ceil(0.07*ask*(1-ask)*100)/100 per contract, ROI = sum(pnl)/sum(ask+fee).
- 95% CIs: game-clustered and date-clustered bootstrap, B=2000, seed 20261224.
- Two-sided bootstrap p-values; Holm across the primary + secondary tests.

## Decision rule
- PROMOTE (shadow only) only if late-holdout taker ROI > 0 with BOTH game- and date-clustered 95% CI lower bounds > 0, holdout spans >= 3 slates, Holm q <= 0.05, and the replication panel agrees in sign with CI lower > 0.
- Otherwise record as tested null / kill.
