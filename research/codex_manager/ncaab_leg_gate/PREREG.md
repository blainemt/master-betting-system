# PREREG — NCAAB leg gate: model vs market-normal calibration (scout-2026-12-02-161)

- **Registered:** 2026-12-23 PT (before computing Dec 2–22 2026-27 features or reading any post-Dec-2 2026-27 outcomes)
- **Executor:** Codex Manager (Grok paper-only run; Codex usage unavailable)
- **Queue item:** `CODEX_WORK_QUEUE.md` — `2026-12-02 11:45 PM PT — Web Research Scout — NCAAB leg gate: model vs market-normal calibration (scout-2026-12-02-161)`
- **Source note:** `research/scout/FINDINGS.md` entry #161; exploratory diagnostic `research/web_scout/cbb_close_vs_model_diag_2026-12-02.py`
- **Paper-only constraints:** Read-only on `data/cbb/` and `research/cbb/`. Zero edits to live model/config/gates/placers. Zero live DB access. Zero Kalshi calls. No push. Commit only `research/codex_manager/ncaab_leg_gate/` and `CODEX_LOG.md`.
- **Seal check:** `ncaab|game_winner|elo_margin_rest` (`2026-12-04_ncaab_wf` / `2026-12-08_ncaab_forward`) is a different model and its `forecasts_frozen.jsonl` / `daily_forward_forecasts.jsonl` are **NOT** read. `quant_eq_r2_team_total_ncaab_fwd_20261212` covers team totals only, not game margin/winner.

## 1. Data and Leakage Controls

- **Repro set:** `data/cbb/oos_predictions.parquet` (frozen 2025 and 2026 folds; regular games `min_games >= 5`, `final`, non-null `margin` and `home_spread`).
- **Training set (2024–2026 only):** `data/cbb/features.parquet` (`season in {2024, 2025, 2026}`, `final`, `min_games >= 5`) merged 1:1 with `data/cbb/closing_lines.parquet` (`phase == 'explicit_close'`, non-null `home_spread`). Model calibrator is `data/cbb/production_calibration.json` (already trained on 2024–2026 only, `n=18,835`).
- **2026-27 feature extension (read-only):** `data/cbb/features.parquet` ends at `2026-12-02 03:00Z` (Dec 1 PT). To include Dec 2–22 PT games without modifying `data/cbb/`, run a read-only copy of `research/cbb/model.py`'s `RatingEngine` sequentially over seasons 2023–2027 using `data/cbb/games.parquet` and `data/cbb/participation.parquet` through `game_day <= '2026-12-22'`. Strictly enforce `sg.game_day < day` and `sg.final` for every daily fit. Verify exact agreement (`max |diff| < 1e-4`) against `data/cbb/features.parquet` for season 2027 games through `2026-12-01`.
- **Holdout cohorts (reported separately; never tuned on):**
  1. **Primary (per #161):** All 2026-27 regular games (`season == 2027`, `final`, `min_games >= 5`, non-null `margin` and `home_spread`, `game_day <= '2026-12-22'`).
  2. **Clean unseen post-Dec-2 slice:** Same filter with `game_day >= '2026-12-03'` (never seen by Scout's Dec 2 exploratory diagnostic).
  3. **Repro early slice:** `game_day <= '2026-12-01'` (matches Scout's N=455 check).
- **Earliest-line check & limitation:** `data/cbb/closing_all_books.parquet` has `phase == 'explicit_close'` for all 71,877 rows (no separate opening-line phase exists); for 2027 it contains only `DraftKings` and `DraftKings - Live Odds`. We explicitly exclude `DraftKings - Live Odds` and note that retrospective provider closes are NOT true early-entry prices.

## 2. Parameters Fit on 2024–2026 Only (Zero Tuning)

- `close_margin = -home_spread`
- `mean_margin = cal.intercept + cal.slope * raw_margin` (from `production_calibration.json`)
- `sd_model = cal.residual_groups.regular.sd` (regular games `min_games >= 5`)
- `sd_close`: sample SD of `(margin - close_margin)` on 2024–2026 regular games (1 parameter, held flat across `|close_margin|`).
- `w = 0.15` (fixed in advance per #161; not tuned)
- `blend_margin = 0.15 * mean_margin + 0.85 * close_margin`
- `sd_blend`: sample SD of `(margin - blend_margin)` on 2024–2026 regular games (1 parameter).
- Probabilities:
  - `p_model = Phi(mean_margin / sd_model)` (also note `gt_probability(..., 0, no_ties=True)` sensitivity)
  - `p_close = Phi(close_margin / sd_close)`
  - `p_blend = Phi(blend_margin / sd_blend)`

## 3. Fixed Leg-Gate Rules (4 definitions tried; 0 tuned)

Evaluate favorite side (`y_home = 1{margin > 0}`, exclude ties if any):
- **A (Model >= 0.80):** eligible if `max(p_model, 1 - p_model) >= 0.80`; bet model's favorite.
- **B (Market-normal >= 0.80):** eligible if `max(p_close, 1 - p_close) >= 0.80`; bet market's favorite.
- **C (Both >= 0.80, same side):** eligible if `(p_model >= 0.80 and p_close >= 0.80)` or `(p_model <= 0.20 and p_close <= 0.20)`; bet agreed favorite.
- **D (Fixed 0.15 blend >= 0.80):** eligible if `max(p_blend, 1 - p_blend) >= 0.80`; bet blend's favorite.

## 4. Metrics and Kill Rule

Per rule (on full 2026-27 and post-Dec-2 clean slice):
- `n_eligible`, `n_days`, `eligible_per_day`, `eligible_pct_of_A`
- `hit_rate` with Wilson 95% CI
- `mean_pred`, calibration gap `hit_rate - mean_pred`
- expected misses per 20 legs (`20 * (1 - mean_pred)`) vs observed misses per 20 legs (`20 * (1 - hit_rate)`)
- bin reliability: `[0.80, 0.85)`, `[0.85, 0.90)`, `[0.90, 0.95)`, `[0.95, 1.00]`
- paired `hit_rate(C) - hit_rate(A)` (game-date-cluster bootstrap, B=4000, seed 20261223)
- Overall log-loss, Brier, and OLS `margin ~ 1 + mean_margin + close_margin` across all regular games in each cohort.

**Exact kill rule (from FINDINGS.md #161):**
- **KILL** the gate idea if `hit_rate(C) - hit_rate(A) < +0.02` (+2.0 pp) on 2026-27 **OR** if `n_eligible(C) < 0.20 * n_eligible(A)`.
- Also explicitly report whether the verdict holds on the clean unseen post-Dec-2 slice (`game_day >= '2026-12-03'`).

## 5. NBA/NHL Repeat Availability

`research/gamelines_rebuild_2026_11_04/` contains only a `finals/` directory (no walk-forward contracts file with spread/line columns), so the NBA/NHL repeat is marked `NOT_AVAILABLE` in this prereg.
