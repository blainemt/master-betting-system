# Exp 325 Spec: NFL Key-Number Dead-Zone & Alt-Spread Ladder Discontinuity (`KXNFLSPREAD`)

- **Claimed Exp:** 325 (`owner: routine-2026-12-24-0017`)
- **Mode:** Paper-only, offline, read-only on all data sources (`data/raw/nfl_games.csv`, `data/snapshots.db`, `research/strategy_lab/chalk_capture/data/`). Zero live orders, zero RFQs, zero live daemon/DB edits.
- **YES/NO Pooling Rule:** NEVER pool `YES` and `NO` legs of the same rung; all cells are strictly side-specific.

## 1. First-Principles Hypothesis
NFL scoring occurs in discrete increments (TD+XP=7, FG=3, TD+2pt=8, safety=2), concentrating final margin mass at key numbers `K = {3, 7, 10, 14}` and creating probability troughs ('dead zones') at `D = {2, 4, 5, 8, 9, 11, 12, 13}`.
1. Any smooth Gaussian alt-spread ladder `N(mu = spread_line, sigma)` systematically underprices **key-number cushion** rungs (`NO` at `+3.5, +7.5, +10.5, +14.5`; `YES` at `-2.5, -6.5, -9.5, -13.5`) and overprices **short-of-key** rungs (`NO` at `+2.5, +6.5, +9.5, +13.5`; `YES` at `-3.5, -7.5, -10.5, -14.5`).
2. An expanding-window walk-forward empirical discrete-margin PMF (`M_emp`, kernel-smoothed over closing `spread_line` on prior seasons `1999..t-1` with fixed bandwidth `h = 2.5` pts) should strictly dominate `M_gauss` in OOS log-loss on 2016-2025 NFL alt-spread ladders.
3. **Critical live-market test:** Do real Kalshi `KXNFLSPREAD` market makers already price the full discrete key-number mass, or do real settled `KXNFLSPREAD` asks (`chalk_capture`, Dec 2026) leave a residual mispricing on key-cushion vs short-of-key vs dead-zone rungs after exact Kalshi taker fees?

## 2. Strongest Counterargument (Pre-Registered)
1. NFL key numbers (`3, 7, 10, 14`) are universally known; professional Kalshi market makers almost certainly price discrete push-chart / empirical margin distributions rather than a smooth Gaussian. Thus, a huge OOS discrepancy vs `M_gauss` may translate to **zero** edge against real Kalshi `KXNFLSPREAD` asks.
2. Even against a naive Gaussian book, Kalshi's bid-ask half-spread plus quadratic taker fee `ceil(0.07 * p * (1 - p) * 10000) / 10000` (and maker fee `ceil(0.0175 * p * (1 - p) * 10000) / 10000` plus adverse selection) may consume the entire 1-3pp key-number discontinuity.
3. Real settled `KXNFLSPREAD` coverage on disk is 30 games (Dec 2026), limiting statistical power for small (<3pp) residual edges.

## 3. Exact Rung Definitions (Unpooled)
For Kalshi ticker `KXNFLSPREAD-...-<TEAM><N>` with `floor_strike = k.5` (`k >= 1`), `YES` wins iff `margin_TEAM > k.5` and `NO` wins iff `margin_TEAM < k.5` (opponent covers `+k.5`):
- `KEY_CUSHION_NO`: `side == 'no'` and `k in {3, 7, 10, 14}` (`+3.5, +7.5, +10.5, +14.5`).
- `SHORT_KEY_NO`: `side == 'no'` and `k in {2, 6, 9, 13}` (`+2.5, +6.5, +9.5, +13.5`).
- `DEAD_ZONE_NO`: `side == 'no'` and `k in {4, 5, 8, 11, 12}` (`+4.5, +5.5, +8.5, +11.5, +12.5`).
- `KEY_HOOK_YES`: `side == 'yes'` and `k in {2, 6, 9, 13}` (`-2.5, -6.5, -9.5, -13.5`).
- `PAST_KEY_YES`: `side == 'yes'` and `k in {3, 7, 10, 14}` (`-3.5, -7.5, -10.5, -14.5`).
- `DEAD_ZONE_YES`: `side == 'yes'` and `k in {4, 5, 8, 11, 12}` (`-4.5, -5.5, -8.5, -11.5, -12.5`).

## 4. Pre-Registered Formal Cells (`N_cells = 16`)
All 16 cells use two-sided cluster bootstrap (`B = 4,000`, `seed = 325`) for 95% CIs and p-values, adjusted jointly via **Benjamini-Hochberg (BH) FDR `q`** and **Holm-Bonferroni FWER `p`**.

### Block 1: Walk-Forward OOS (2016-2025, `nfl_games.csv`, expanding train `1999..t-1`, `(season, week)`-clustered, `p_gauss in [0.75, 0.92]`)
- `C01`: `KEY_CUSHION_NO` `hit - p_gauss` (pp).
- `C02`: `SHORT_KEY_NO` `hit - p_gauss` (pp).
- `C03`: `KEY_CUSHION_NO minus SHORT_KEY_NO` `hit - p_gauss` difference (pp).
- `C04`: `DEAD_ZONE_NO` `hit - p_gauss` (pp).
- `C05`: `KEY_HOOK_YES` `hit - p_gauss` (pp).
- `C06`: `PAST_KEY_YES` `hit - p_gauss` (pp).
- `C07`: `M_emp` vs `M_gauss` OOS log-loss gain (`LL_gauss - LL_emp`, positive = discrete model better) on all `NO` rungs `p_gauss in [0.75, 0.92]`.
- `C08`: `M_emp` vs `M_gauss` OOS log-loss gain (`LL_gauss - LL_emp`) on all `YES` rungs `p_gauss in [0.75, 0.92]`.

### Block 2: Simulated Kalshi Execution vs Smooth Gaussian Benchmark (2016-2025, real Kalshi `KXNFLSPREAD` half-spread from `snapshots.db` + exact Kalshi fees, `(season, week)`-clustered)
- `C09`: `KEY_CUSHION_NO` Kalshi Taker ROI (`cost = min(0.99, p_gauss + hs_real) + fee_taker(ask)`).
- `C10`: `KEY_CUSHION_NO` Kalshi Maker ROI (`cost = p_gauss + fee_maker(p_gauss)`, zero adverse-selection upper bound).

### Block 3: Real Settled Kalshi `KXNFLSPREAD` Audit (Dec 2026 `chalk_capture`, latest pre-game snapshot `hours_to_occ > 0` per ticker, `ask in [0.70, 0.95]`, game-clustered)
- `C11`: Real Kalshi `KEY_CUSHION_NO` Taker ROI at real `ask` + exact Kalshi taker fee.
- `C12`: Real Kalshi `SHORT_KEY_NO` Taker ROI at real `ask` + exact Kalshi taker fee.
- `C13`: Real Kalshi `DEAD_ZONE_NO` Taker ROI at real `ask` + exact Kalshi taker fee.
- `C14`: Real Kalshi `KEY_CUSHION_NO minus SHORT_KEY_NO` `hit - ask` difference (pp).
- `C15`: Real Kalshi `YES` rungs (`ask in [0.70, 0.95]`) Taker ROI at real `ask` + exact Kalshi taker fee.
- `C16`: Real Kalshi `NO` rungs (`ask in [0.70, 0.95]`): `KEY_CUSHION_NO` minus `SHORT_KEY_NO` `(p_emp_oos - mid_kalshi)` (pp) — direct test of whether Kalshi market makers under- or over-price key-number mass relative to the historical empirical PMF.

## 5. Descriptive Audits (0 extra cells in `m`)
- Full 27-rung live ladder audit on `KXNFLSPREAD-26DEC24HOUPHI` (`data/snapshots.db`): rung-by-rung Kalshi mid vs `M_gauss` vs `M_emp` and step-size comparison across key numbers (`3, 7, 10, 14`) vs dead zones.
- Season-by-season stability of `C01`, `C03`, `C07` across 2016-2025.
- Pre-2016 (2006-2015) historical stability check for `KEY_CUSHION_NO` vs `SHORT_KEY_NO`.

## 6. Pass / Kill Criteria
- **PASS (Live Taker Edge):** At least one real-Kalshi taker cell (`C11`-`C15`) with positive ROI, 95% CI > 0, BH `q < 0.05`, and Holm `p < 0.05`, plus concordant OOS direction.
- **PRICING-MODEL FINDING ONLY (NO TAKER EDGE; 0 LIVE WIRING):** `M_emp` beats `M_gauss` OOS (`C07`/`C08` pass BH/Holm) and/or `KEY_CUSHION_NO` beats `M_gauss` (`C01`/`C03` pass BH/Holm), while real Kalshi asks (`C11`-`C15`) show no surviving positive taker edge -> do NOT promote as a bet; enforce discrete key-number PMF in all NFL alt-spread pricing models.
- **KILL:** Neither OOS discontinuity nor real Kalshi mispricing clears BH/Holm.
