# PREREG: CoS-093B Optimal Live Cash-Out Trigger (Paper-Only OOS Backtest)

- **Date:** 2026-12-25 (PT)
- **Author:** Model Researcher
- **Directive:** P0 `CoS-093B` (Blaine standing directive `t2947u`, commit `564116669`)
- **Scope:** Paper-only design, OOS backtest, and parameter-frozen Python/JSON decision module for Live Tracker (`CoS-093C`) & Bet Placer (`CoS-093A`). Zero live wiring, zero orders, read-only data inputs.

## 1. Counterargument & Economic Baseline (Lead)
- Under **linear expected value (EV)**, cashing out a Kalshi parlay at net proceeds `C_net < p_rem * P` ALWAYS destroys expected dollars (`Delta_EV = C_net - p_rem * P < 0`). Earlier audit `FBQ-508` confirmed this on single-game halftime totals where `P / W` is small: paying a second Kalshi taker fee + bid-ask spread strictly loses both linear EV and log-wealth vs `HOLD`.
- Under **Kelly / CRRA log-wealth utility** (`U(W) = log(W)` for `gamma = 1`, or `(W^(1-gamma)-1)/(1-gamma)` for `gamma != 1`), when potential payout `P` is large relative to liquid bankroll `W` (multi-leg parlays with `P / W >> 1`), the certainty equivalent of holding:
  - `CE_HOLD(W, P, p_rem, gamma=1) = (W + P)^p_rem * W^(1 - p_rem) - W`
  - `CE_HOLD(W, P, p_rem, gamma!=1) = [p_rem * (W + P)^(1-gamma) + (1 - p_rem) * W^(1-gamma)]^(1/(1-gamma)) - W`
  falls far below linear EV `p_rem * P`. Cashing out strictly increases expected log-wealth (`Delta E[log W] > 0`) iff `C_net > CE_HOLD(W, P, p_rem, gamma)`.

## 2. Exact Kalshi Combo Exit Fee Model (Verified on 14/14 Real Sells)
- Verified empirically across all 14 real `result == "sold"` fills in `data/real_kalshi_combos.jsonl` (including Dec 25 fills `MZNGRATHN`, `PSPHSHSCH`, `E2I2NMAUR`):
  - Gross bid proceeds: `G = contracts * bid_price` (where `contracts == max_payout_usd`).
  - Conservative cent-ceiled Kalshi combo taker exit fee: `fee = ceil(0.07 * contracts * bid_price * (1 - bid_price) * 100 - 1e-12) / 100` (matches all 14 real fills within `<$0.01`).
  - Net cash-out proceeds: `C_net = max(0.0, G - fee)`.
  - Stress check: also evaluate per-contract ceil fee `contracts * ceil(7 * bid_price * (1 - bid_price) - 1e-12) / 100`.

## 3. Frozen Candidate Rules
All thresholds are frozen prior to scoring:
1. **`R0_HOLD`**: Never cash out (linear-EV optimal baseline).
2. **`R1_EXACT_KELLY_LOG`**: `gamma = 1.0`, `p_rem_eff = p_rem_raw`, `margin_nats = 0.010`, `min_bankroll_frac = 0.05`, `min_stake_multiple = 1.0`, anti-lowball guard `C_net / (p_rem_raw * P) >= 0.70` unless `delta_log_w >= 0.15`.
3. **`R2_FRAC_KELLY_GAMMA05`**: Same guards as `R1`, but CRRA `gamma = 0.5` (milder risk aversion; evaluates certainty equivalent under `gamma = 0.5` while still scoring realized log-wealth).
4. **`R3_CONSERVATIVE_KELLY_VOL_PENALTY`**: `gamma = 1.0`, `margin_nats = 0.015`, `min_bankroll_frac = 0.05`, `min_stake_multiple = 1.0`, anti-lowball guard `C_net / (p_rem_raw * P) >= 0.70` unless `delta_log_w >= 0.15`, plus downside uncertainty haircut on `p_rem_raw`:
   - Volatile low-count open leg penalty: `0.97^(n_volatile_open)` floored at `0.88` (volatile = steals, blocks, TDs, 3PM, HR).
   - Same-game open leg correlation penalty: `0.985^(sum_g max(0, n_open_g - 1))` floored at `0.90`.
   - When leg-level metadata is unavailable in historical snapshots, apply a conservative generic multi-open-leg correlation factor `0.985^(min(open_legs - 1, 6))` floored at `0.92`.
   - `p_rem_eff = clamp(p_rem_raw * vol_factor * corr_factor, 1e-6, 0.9999)`.
5. **`R4_STATIC_MULTIPLE_LOCK`**: Naive static benchmark: cash out iff `C_net >= 10.0 * stake_usd` (ignores `W`, `P`, `p_rem`).

## 4. Datasets, CoS-064 Guardrails, & Evaluation Protocol
- **Inputs (strictly read-only):**
  - `research/live_tracker/history/*.json` (2,125 minute-by-minute live snapshots across 16 dates, 2026-12-08 to 2026-12-25).
  - `data/real_kalshi_combos.jsonl` (deduplicated by Kalshi market ticker; ET `slate_date`; zero `translated_main_fair` rows).
- **Bankroll regimes:** `W in {$15, $50, $250, $558, $1000}`.
- **Bid haircut stress grid (pre-fee, on top of exact Kalshi exit fee):** `haircut in {0%, 5%, 10%, 15%, 20%}` where `bid_price = p_live * (1 - haircut)`.
- **Track A — Real Historical Replay:** Exact replay across all deduplicated live-tracked Kalshi parlays with known `stake`, `max_payout`, and hold outcome (excluding 3 Dec 15 cashouts whose post-sale hold outcome is unrecorded from Track A hold comparison, reported separately). Reports realized `Delta E[log W]`, `B=2000` date-clustered bootstrap 95% CI, linear `Delta EV`, trigger rate, and exact replay of Dec 25 tickets `D25W4_45_PROT`, `D25W4_45`, `D25W5_90PLUS`.
- **Track B — Unbiased Calibrated Counterfactual (`M=2000` paired date-clustered Monte Carlo worlds):** Eliminates small-sample hindsight bias on Track A (where only 1/248 pure holds won) by simulating fair ticket outcomes `y ~ Bernoulli(p_true)` from the exact empirical trajectory panel under:
  - **B1 (Zero miscalibration, worst case for cash-out):** `p_true = p_live`
  - **B2 (Empirical upper-tail overconfidence):** `p_true = p_live * 0.92`
  Reports `Delta E[log W]` with `B=2000` date-clustered bootstrap 95% CI, median & geometric-mean terminal bankroll, max drawdown, `P(bankroll bust < 10% of W0)`, and linear `Delta EV` ($ and %).

## 5. Promotion / Freeze Acceptance Criteria
A rule is selected as the frozen `cashout_trigger_rule.py` default iff:
1. On **Track B1** (zero miscalibration), `Delta E[log W] > 0` with `B=2000` date-clustered 95% CI lower bound `> 0` at `W <= $250` and `haircut <= 10%`.
2. Strictly outperforms `R4_STATIC_MULTIPLE_LOCK` on `Delta E[log W]` across the bankroll grid (`$15..$1000`).
3. Triggers cleanly on all 3 Dec 25 cash-outs (`D25W4_45_PROT`, `D25W4_45`, `D25W5_90PLUS`) at Dec 25 pre-cashout bankroll (`<redacted>` / `$15`) and passes anti-lowball / hysteresis unit tests.
