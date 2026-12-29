# Preregistration H31 / Sweep 23: Does Kalshi CLV Predict Realized Hit Rate & Net-After-Fee ROI?

- **Preregistered:** Thursday, Dec 24, 2026 ~9:55 AM PT (America/Los_Angeles) — **BEFORE** inspecting any outcome joins, hit rates by CLV bucket, or ROI in `clv_ledger.csv`.
- **Agenda pillar:** (4) Time-to-tip, closing-line drift, steam, opening/closing prices and the CLV ledger.
- **Data source (strictly read-only):** `research/line_movement/clv/clv_ledger.csv` (regenerated Dec 24 2026 01:46 AM PT by `research/line_movement/clv/clv_ledger.py` after commit `96e0d2c8b`).

## 1. Sample & Deduplication Rules
- Filter to `platform == "kalshi"`, `status == "closed"` (closing snapshot within 60 min of tip), non-empty `pick_ask` in `(0, 1)`, and graded `result` (win/loss only; exclude voids/pushes/ungraded).
- **Deduplication:** One row per unique leg key `(sport, event_key, market_type, stat, line, side, leg_desc)`, keeping the earliest `pick_ts` (matching `CLV_SUMMARY.md` convention).
- **Split:** Because `clv_ledger.csv` spans `2026-10-28 .. 2026-12-23`, report:
  1. **Full graded sample** (all closed graded unique legs), and
  2. **Post-Dec-8 OOS slice** (`slate_date >= "2026-12-09"`, matching our standing post-Dec-8 OOS window) separately so there is no ambiguity between historical and recent regimes.

## 2. Exact Fee & Metric Definitions
- **Kalshi single-leg taker fee:** `fee(p) = 0.07 * p * (1 - p)` per $1 payout contract (all-in cost `c = p + fee(p)`, where `p = pick_ask`).
- **Single-leg net-after-fee ROI (per dollar risked):**
  - On a win (`hit = 1`): `(1 - c) / c`; on a loss (`hit = 0`): `-1.0`.
  - Equal-dollar-risked portfolio ROI: `sum(hit_i / c_i - 1) / n`.
  - Also report equal-contract (1-contract) EV per contract: `mean(hit_i - c_i)`, and raw calibration gap `mean(hit_i - pick_ask_i)`.
- **CLV metrics:**
  - `clv_pts = close_prob - pick_ask` (paid CLV: positive means closing mid exceeded the ask we paid).
  - `clv_mid_pts = close_prob - pick_mid` (spread-neutral CLV, where `pick_bid` is populated).
- **Uncertainty:** 10,000-iteration **event-clustered bootstrap** (clustered by `event_key`, falling back to `slate_date` if blank) for 95% CIs and two-sided p-values.

## 3. Hypotheses & Pass/Fail Gates
- **H31a (Paid CLV > 0):**
  - *Test:* Compare `clv_pts > 0` vs `clv_pts <= 0` on `hit - pick_ask` and equal-dollar net-after-fee taker ROI.
  - *Pass gate (actionable edge):* `clv_pts > 0` achieves net-after-fee ROI > 0 with event-clustered 95% CI lower bound > 0 AND `n >= 50`.
  - *Secondary (predictive signal only):* Difference in `hit - pick_ask` (`clv_pts > 0` minus `clv_pts <= 0`) > 0 with clustered 95% CI lower bound > 0.
- **H31b (Spread-neutral CLV buckets & slope):**
  - *Buckets:* `clv_mid_pts <= -0.02`, `(-0.02, 0)`, `[0, +0.02)`, `>= +0.02`.
  - *Test:* Difference in `hit - pick_ask` between `>= +0.02` and `<= -0.02`, plus OLS slope of `(hit - pick_ask)` on `clv_mid_pts`.
  - *Pass gate (actionable edge):* `clv_mid_pts >= +0.02` achieves net-after-fee ROI > 0 with clustered 95% CI lower bound > 0 AND `n >= 50`.
- **H31c (Sport & market-type breakdown):**
  - Evaluate `clv_pts > 0` and `clv_mid_pts >= +0.02` separately for `nba`, `nhl`, `ncaab` and for `player_prop` vs `game_line` (`spread` + `total` + `moneyline`).
  - *Pass gate:* Clustered 95% CI lower bound of net-after-fee ROI > 0 with `n >= 50` (note Bonferroni/multiplicity across 5 subgroups -> require `p < 0.01` for HIGH confidence).
- **H31d (Adverse-move veto signal):**
  - Test whether `clv_mid_pts <= -0.02` (or `clv_pts <= -0.03`) underperforms `pick_ask` by `>= 2.0 pp` with clustered 95% CI upper bound < 0 (`n >= 50`).

## 4. Confidence Rubric
- **HIGH:** `n >= 150` unique legs across `>= 30` events, clustered 95% CI excludes 0, consistent in post-Dec-8 slice.
- **MEDIUM:** `50 <= n < 150` or clustered CI excludes 0 in full sample only.
- **LOW:** `n < 50` or clustered CI includes 0.
