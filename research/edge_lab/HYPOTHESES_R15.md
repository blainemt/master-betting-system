# Edge R15 preregistration — Kalshi price dynamics (2026-11-14 ~2:40 PM PT, Grok Bot, no Codex)

Committed BEFORE any R15 feature construction, fit or outcome comparison. Zero network, zero Odds API.
Paper only: no frozen lists, bet files, placement code or live outputs touched.

## Why this is new
Reviewed NEGATIVE_RESULTS (through R14), edge_lab R2–R14 + survivors (all NOT_GO), edge_hunts_2026-11-14
(A: news latency; B: static category scan of the LAST quote — price bucket, rung, role, fav/dog, quote age,
width), H_SPREAD / H_role / B1–B4 / Hunt A forward preregs (not retested), grok_work ledger (CLV-from-model,
over-shift, stale-quote, blends), gap_scan (sportsbook-vs-Kalshi). None used Kalshi's OWN price path or
cross-rung (ladder) coherence as a predictor. Order-book size imbalance was considered and dropped before
testing: no_ask_size is NULL on almost all rows.

## Universe
`kalshi_ladder_snapshot` (data/snapshots.db, read-only), non-COMBO tickers with a pregame quote
(fetched_at < start), settled through the cached public-API results in
grok_work/edge_hunts_2026-11-14/hunt_b_settlements.json (no new fetches). Last pregame quote = executable price.
Games Oct 21–Nov 13 PT. Sports NBA and NHL (NFL has too few games for the 100-game gate; not tested).
yes/no settlements used for fitting; scalar (DNP) settlements enter ROI at their settlement value, not fits.

## Features (fixed a priori, no tuning)
* **MOM3H**: YES mid(last) − YES mid(ref), ref = snapshot with fetched_at in [start−6h, start−2h] closest to
  start−3h, requiring last − ref ≥ 1h. NA otherwise.
* **MOMOPEN**: YES mid(last) − YES mid(first pregame snapshot), requiring last − first ≥ 2h.
* **LADRES**: interior rung residual: YES mid(last) − linear interpolation in line of the two adjacent rungs'
  last YES mids within the same ladder (event, market, player/team). End rungs NA.

## Models (walk-forward, chronological)
Test dates d = Oct 28 … Nov 13 PT. For each d, fit on all settled tickers with PT date < d only (same sport).
* Baseline B (market recalibration): logit P(YES) = a + b·logit(mid_last). mid clipped [.01,.99].
* Candidate C_f: B + c·z(f), z standardized with training mean/sd. Same population (rows with f non-NA).
* Incumbent note: for Kalshi legs the live incumbent is the market price (cal_blend not live; model weight≈0
  in LOGO blends). Incremental LL/Brier reported vs B (primary) and vs raw mid.

## Bets (at real executable prices)
Per ticker: buy YES if p_C − yes_ask − fee(yes_ask) > 0.02, else buy NO if (1−p_C) − no_ask − fee(no_ask) > 0.02.
Eligible only if ask in [.05,.95] and ask−bid ≤ .06 (existing width rule). fee = ceil(7·p·(1−p))/100.
ROI = Σ(payoff − ask − fee)/Σ(ask + fee). Control: same rule using p_B (reported, not tested).

## Hypotheses / endpoints (ONE BH family, q = .10, 12 endpoints)
R15-01 NBA MOM3H, R15-02 NHL MOM3H, R15-03 NBA MOMOPEN, R15-04 NHL MOMOPEN, R15-05 NBA LADRES, R15-06 NHL LADRES.
Each: (a) incremental OOS log loss C vs B (one-sided, C better), (b) bet ROI > 0 (one-sided).
Game-clustered bootstrap, 4,000 reps, numpy seed 15; p = share of reps ≤ 0.

## GO rule
GO iff (a) and (b) both q ≤ .10, both 95% CIs exclude 0 in the favorable direction, ≥200 bets and ≥100 games,
and C's incremental Brier vs B also favorable. GO → promote as a pricing input for next slate per protocol;
otherwise NOT_GO and logged. Momentum sign is not pre-specified (two directions possible); c is fit OOS, so
(a)/(b) capture either sign.
