# Prereg — Market Scout Sweep 2: leg-level grading of real combo tickets (Job C, done in-house)

**Frozen:** Tuesday, December 1, 2026, ~4:05 AM PT, BEFORE pulling any leg settlement.
**Author:** Kalshi Market Scout. Continues sweep 1 (`prereg_2026-12-01_sweep1.md`, H3c-3/H3c-4 untestable there).

## Data (read-only, public Kalshi API, no auth, no orders)
- Universe: every distinct combo ticker (KXMVE*) with a taker BUY fill in `research/risk/raw/fills.json` and a finalized combo market.
- Legs: `GET /markets/{combo}` -> `mve_selected_legs` (market_ticker, side).
- Leg outcome: `GET /markets/{leg}` -> `result`, `settlement_value_dollars`. Leg "hit" = settles in favor of our side. Scalar/DNP legs reported separately, excluded from hit-rate denominators.
- Leg entry price: `GET /series/{series}/markets/{leg}/candlesticks`, period 1 min, window [first fill ts − 30 min, first fill ts]; take the LAST candle with a valid yes_ask (side yes) or derive no ask = 1 − yes_bid (side no). Legs with no candle in window: no price, excluded from price tests (counted).

## Leg types (by series prefix, fixed now)
player-prop (PTS/REB/AST/3PT/YDS/receptions/etc. series and ATD), ML (*GAME), spread (*SPREAD), total (*TOTAL), team total, other. Sport from series prefix (NBA, NFL, NCAAF, NCAAB, NHL, soccer, other).

## Hypotheses and tests
- **L1 (per-leg calibration vs ask):** for each leg type × price bucket (<0.70, 0.70–0.85, 0.85–0.93, 0.93–0.97, ≥0.97), hit rate vs mean ask. Report hit − mean ask with 95% bootstrap CI clustered by game (event_ticker), seed 20261201. "Legs are overpriced (bad for us)" claim requires CI upper < 0 with n ≥ 50 legs in the cell. "Underpriced" requires CI lower > 0 and n ≥ 50.
  This is a *single-leg* fee-free calibration (legs are not bought singly); fee-adjusted single-leg ROI is also reported using the verified 1-contract fee table (sweep 1 Finding 2).
- **L2 (which legs kill tickets):** for the 33 forty-plus tickets: number of missed legs per ticket, missed-leg type mix, and share of misses by leg type vs that type's share of legs.
- **L3 (same-game miss clustering):** for tickets with ≥2 legs in a game, compare observed count of games with ≥2 misses to expectation under independence using each leg's own ask-implied miss probability (Poisson-binomial per game), summed over games. Claim "misses cluster" if observed/expected ≥ 1.5 with permutation/bootstrap p < 0.05; otherwise not confirmed.
- **L4 (joint vs product):** for each ticket, product of leg entry asks vs fill price vs outcome, already in sweep 1; here only re-check that the ticket's leg product computed from candles agrees with sweep 1 `prod_ask` (median ratio within 0.9–1.1) as a data sanity gate. If it fails, L1–L3 are reported as low confidence.

## Confidence rules
high: n ≥ 200 legs in cell and CI excludes 0 in both chronological halves. medium: n ≥ 50 and full-sample CI excludes 0. low: anything else. Negative/null results are reported.

## No outcome data had been viewed for legs before this file was written.
