# MR-79 PREREGISTRATION — B-MKT-04: Early-Listing vs Near-Tip Kalshi Execution & CLV

Preregistered: Friday Dec 25, 2026 ~1:15 AM PT (before inspecting any outcomes, ROI, Brier, or CLV).
Backlog ID: **B-MKT-04** (`BLAINE_IDEA_BACKLOG.md`: *"Bet early when markets list (night-before NBA props, morning NHL, days-early NFL/CFB); track entry vs close (CLV) and execution economics"*).
Paper/research only. Zero live wiring, zero bets, zero mutation of live DBs or committed logs.

## 1. Panel & Strict Causality Rules

- **Source:** All 492 pregame snapshots in `research/model_continuous/quote_time_log/log/snap_*.parquet` (Dec 3 – Dec 24, 2026 PT) joined to settled Kalshi outcomes (`outcome_state == 'graded'`, excluding unsettled and void/scalar legs).
- **Paired observation unit:** Unique `(sport, ticker, side)` that has BOTH:
  - **Early quote (`E`):** Earliest valid pregame snapshot with `minutes_to_tip in [180, 1440]` (3–24 hours pre-tip), `pregame == True`, `ask_valid == True`. Sensitivity sub-panel `E360`: `minutes_to_tip in [360, 1440]` (6–24 hours pre-tip).
  - **Close / Near-Tip quote (`C`):** Valid pregame snapshot with `minutes_to_tip in [5, 60]` closest to `target = 30 min` (ties -> later snapshot), `pregame == True`, `ask_valid == True`.
- **Exact Kalshi taker fee:** `fee(a) = ceil(round(0.07 * a * (1 - a) * 100, 6)) / 100` per $1-payout contract.
- **Model-selected arms (strictly causal):** Require `model_p` non-null at Early snapshot `E`, `saturated != True`, and `model_age_min >= 0` (model generated strictly BEFORE quote `E` was observed). Never use close-time model predictions to filter early entries.
- **Chronological walk-forward split (same boundary as MR-78):**
  - **Early half:** `game_date_pt <= '2026-12-13'`
  - **Late holdout:** `game_date_pt >= '2026-12-16'`
  - (Dates Dec 14–15 included in pooled `all`, excluded from Early/Late split boundary to match MR-78.)

## 2. Two-Sided Hypotheses

- **H1 (Unconditional paired early vs close execution):** Does entering early (`E`) vs near tip (`C`) on the exact same `(sport, ticker, side)` change:
  1. Taker ROI after exact fee: `dROI = ROI(E) - ROI(C)`
  2. EV per contract: `dEV = mean(y - ask_E - fee_E) - mean(y - ask_C - fee_C)`
  3. Ask price / raw CLV: `mean(ask_C - ask_E)` (positive = early got a cheaper ask than close)
  4. Bid-ask spread: `mean(spread_E - spread_C)` where `spread = ask - bid` (valid bids only)
  5. Ask Brier score: `dBrier_ask = Brier(ask_E, y) - Brier(ask_C, y)`
- **H2 (Strictly causal model-selected early execution):** On modeled legs with `edge_E = model_p_E - ask_E >= 0.03` and `>= 0.05` (plus high-ask alt band `ask_E >= 0.80`):
  1. Does early entry achieve positive after-fee taker ROI (`ROI(E) > 0`)?
  2. Does early entry beat waiting until near tip on the SAME selected legs (`ROI(E) - ROI(C) > 0`)?
  3. Does positive `edge_E` predict positive CLV (`ask_C - ask_E > 0`), i.e., does the Kalshi ask move toward our pregame model before tip?
- **H3 (Stratification by sport, market family, and ask band):**
  - Sports: `NBA` (props vs game lines), `NCAAB`, `NHL`, `NFL`.
  - Ask bands (by `ask_E`): `[0.05, 0.35)`, `[0.35, 0.65)`, `[0.65, 0.80)`, `[0.80, 0.99)`.
  - Horizon sub-check: `E360` (`>= 360 min`) vs `C`.

## 3. Inference & Promotion Gates

- **Uncertainty:** Paired game-clustered (`game_key`) and date-clustered (`game_date_pt`) percentile bootstrap, `B = 2000`, `seed = 20261225`, two-sided p-values, with Benjamini-Hochberg FDR (`q_BH`) and Holm-Bonferroni (`q_Holm`) across primary hypothesis cells.
- **Promotion gate (strictly out-of-sample):**
  - **PROMOTE (early-entry betting edge):** Requires a preregistered arm with `ROI(E) > 0` AND BOTH game-clustered and date-clustered 95% CIs strictly `> 0` on the chronological **late holdout** (`>= 2026-12-16`) AND full panel, with `q_BH <= 0.05`.
  - **ACTIONABLE TIMING DIAGNOSTIC (no betting edge):** If early entry is systematically worse than near-tip close (`ROI(E) - ROI(C) < 0`, CIs strictly `< 0` in both halves), or vice versa, document the exact timing/spread tax without claiming positive betting EV.
  - Otherwise: **KILL / TESTED NULL**.
