# PREREG — CoS-085C Downside-Tail Calibration & Empirical OOS 85%+/90%+ Gate

**Date:** 2026-12-25 (America/Los_Angeles)
**Owner:** Model Researcher
**Status:** LOCKED BEFORE OOS EVALUATION (paper-only, 0 live wiring)
**CoS-064 Guardrails:**
- ZERO rows from `fs_parlay_legs.parquet` `translated_main_fair` (`fair == ask`).
- All timestamps converted to `America/New_York` ET `slate_date_et`.
- Real Kalshi quotes + real Kalshi settled outcomes only.
- Report BOTH Kalshi taker ceil fee `ceil(7 * ask * (1 - ask)) / 100` and continuous fee `0.07 * ask * (1 - ask)`.
- Clustered bootstrap `B = 2000` by `slate_date_et` (fixed seed `42`).

---

## 1. Datasets (Real Settled Kalshi Only)

1. **Dataset A — Real Live Settled Combo Legs (`data/real_kalshi_combos.jsonl`):**
   - Latest `row_type == "leg_grades"` record per ticket ticker (509 tickets).
   - Filter to decided legs (`outcome in {"hit", "miss"}`).
   - `slate_date_et` extracted from Kalshi market ticker date token (`YYMONDD`, Eastern event date).
   - Deduplicated contract key: `(market_ticker, side)`. When a contract appears on multiple tickets, both instance-level count (`n_instances`) and contract-level deduplicated metrics (`n_unique_contracts`, using median `side_ask` and median `p_cal` across tickets for that contract) are computed. Gate decisions use **deduplicated unique contracts** so repeated legs (like Giannis on 10 tickets) cannot inflate sample size.
   - Covers NBA, NFL, NHL, NCAAB, NCAAF, including `*PROT` series and `floor_tier`.

2. **Dataset B — Prospective Forward-Tracker Panel (`research/forward_tracker/log.jsonl` + `results.jsonl`):**
   - Join on `ticker` where `results.jsonl` has `result in {"yes", "no"}`.
   - Outcome `y = 1` if `result == side` else `0`.
   - Strictly pre-tip deduplication: for each unique `(ticker, side)`, keep the latest snapshot with `computed_at <= tip` (or latest snapshot if `computed_at` missing), with valid `0 < bid <= ask < 1`, `mid = (bid + ask) / 2`, and valid `cal_p`, `model_p`.
   - `slate_date_et` = `tip` converted to `America/New_York` date (fallback: ticker date token).
   - Covers NBA props (`KXNBAPTS`, `KXNBAREB`, `KXNBAAST`, `KXNBA3PT`), NHL props (`KXNHLPTS`), and NCAAB (`KXNCAAMBTOTAL`, `KXNCAAMBSPREAD`, `KXNCAAMBGAME`).

---

## 2. Deliverable 2: Empirical OOS 85%+ / 90%+ Gate Specification

### Stratification Axes
- `sport`: `nba`, `nfl`, `nhl`, `ncaab`, `ncaaf`
- `market_family`: Kalshi series prefix (e.g. `KXNBAPTS`, `KXNBAPTSPROT`, `KXNBAREB`, `KXNBAREBPROT`, `KXNBAAST`, `KXNBAASTPROT`, `KXNBA3PT`, `KXNBA3PTPROT`, `KXNBAPRA`, `KXNBAPRAPROT`, `KXNFLRECYDS`, `KXNFLTD`, `KXNHLPTS`, `KXNHLGOAL`, `KXNCAAMBTOTAL`, `KXNCAAMBSPREAD`, etc.) plus rolled-up `(sport, prop_vs_game, is_prot, side)`.
- `side`: `yes` vs `no` (NEVER pooled).
- `ask_band`: `[0.70, 0.75)`, `[0.75, 0.80)`, `[0.80, 0.85)`, `[0.85, 0.90)`, `[0.90, 0.95)`, `[0.95, 0.99]`.
- `p_cal_band`: same 6 bands.

### Per-Cell Metrics
`n_instances`, `n_unique_contracts`, `n_dates`, `n_games`, `mean_ask`, `mean_p_cal`, `empirical_hit_rate`, `cal_error_vs_pcal` (`hit - mean_p_cal`), `cal_error_vs_ask` (`hit - mean_ask`), `wilson_95_lo`, `cluster_boot_95_lo` (`B=2000`, clustered by `slate_date_et`), `net_taker_roi_ceil`, `net_taker_roi_cont`, `gate_85_pass`, `gate_90_pass`.

### Fail-Closed Eligibility Rules (Locked)
A cell passes **`gate_85_pass`** iff ALL hold on deduplicated unique contracts:
1. `n_unique_contracts >= 30` AND `n_dates >= 7`
2. `empirical_hit_rate >= 0.85`
3. `cluster_boot_95_lo >= 0.80` AND `wilson_95_lo >= 0.80`
4. `mean_ask >= 0.80` (blocks `floor=0.70/0.75` low-ask leakage)
5. If `mean_p_cal` is present: `cal_error_vs_pcal >= -0.025`

A cell passes **`gate_90_pass`** iff ALL hold on deduplicated unique contracts:
1. `n_unique_contracts >= 30` AND `n_dates >= 7`
2. `empirical_hit_rate >= 0.90`
3. `cluster_boot_95_lo >= 0.85` AND `wilson_95_lo >= 0.85`
4. `mean_ask >= 0.85`
5. If `mean_p_cal` is present: `cal_error_vs_pcal >= -0.025`

**Fail-closed default:** Any cell absent from the table, below `n_unique_contracts < 30`, below `n_dates < 7`, or failing any check above returns `DENY (False)`.

---

## 3. Deliverable 3: Downside-Tail / Fat-Tail Calibration Candidates (Walk-Forward OOS)

All candidates are fit **strictly out-of-sample** using an expanding window by `slate_date_et`: predictions for date `d` use ONLY settled rows from dates `d' < d` (minimum 5 prior dates and >= 100 prior contracts per `(sport, side)` stratum; otherwise fallback to unadjusted `mid` or `p_cal`).

### Baselines
- **`B0_current_pcal`**: Current served `cal_p` / `p_cal`.
- **`B1_kalshi_mid`**: Kalshi `mid = (bid + ask) / 2` (Dataset B).
- **`B2_kalshi_ask`**: Kalshi `ask` (Dataset A & B).

### Candidates
1. **`C1_downside_mix` (Downside truncation mixture):**
   - For each `(sport, side)`, fit a single parameter `pi_down in [0.0, 0.25]` on prior dates `d' < d` minimizing log-loss of `p_adj = (1 - pi_down) * p_base` where `p_base = B0_current_pcal` (and separately `C1m_downside_mix_mid` with `p_base = B1_kalshi_mid`) applied to upper-tail legs (`p_base >= 0.70`). Represents explicit probability mass on blowout pull / cold shooting / zero-actual downside truncation.
2. **`C2_mid_anchor_cap` (Market-anchored logit blend + YES upper-tail cap):**
   - For each `(sport, side)`, fit L2-regularized logistic regression (`C=1.0`) on `d' < d`: `p_blend = sigmoid(a + b * logit(model_p) + c * logit(mid))`. On `side == "yes"`, cap at `min(p_blend, mid)` whenever `model_p > ask` (eliminating winner's-curse overconfidence when model exceeds a wide-spread ask).
3. **`C3_oos_platt_side` (Side-stratified expanding Platt recalibration):**
   - For each `(sport, side)`, fit L2-regularized Platt scaling (`C=1.0`) on `d' < d`: `sigmoid(a + b * logit(p_cal))`.
4. **`C4_oos_isotonic_side` (Side-stratified expanding Isotonic recalibration):**
   - For each `(sport, side)`, fit PAVA isotonic regression on `d' < d` mapping `p_cal -> p_iso` clipped to `[0.01, 0.99]`.

### Evaluation & Promotion Gates
- Metrics: Brier score, Log-loss, upper-tail ECE across `[0.80, 0.85)`, `[0.85, 0.90)`, `[0.90, 0.95)`, `[0.95, 0.99]`, signed calibration error per band, and post-fee taker ROI (both `ceil` and `continuous` Kalshi taker fee) for legs where `p_cand > ask + fee_ceil(ask) + 0.01`.
- Uncertainty: `B = 2000` bootstrap resamples clustered by `slate_date_et` (seed `42`).
- **Calibration-Only Win:** 95% CI of `(LogLoss_cand - LogLoss_B0) < 0` AND `(Brier_cand - Brier_B0) < 0` AND reduced `|cal_error|` in `[0.85, 0.95)`.
- **Taker-Edge Win:** Calibration-Only Win PLUS 95% CI of `(LogLoss_cand - LogLoss_B1_mid) < 0` AND post-ceil-fee taker ROI 95% CI lower bound `> 0`.
