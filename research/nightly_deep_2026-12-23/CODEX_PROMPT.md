You are running the Step 3 overnight deep model experiment in /workspace/master-betting.

### Strict Guardrails
- Read-only on ALL existing repo data/DBs (`?mode=ro` for SQLite, never modify `data/`, `engine/`, or other `research/` folders).
- Write ONLY inside `research/nightly_deep_2026-12-23/`.
- Do NOT run `git commit`, `git push`, or touch any live daemons/loggers.
- Do NOT use Firecrawl, network calls, or spend money.
- Verify every number; never fabricate data; include automated leakage assertions.

### Task
Implement and execute the preregistered experiment in `research/nightly_deep_2026-12-23/PREREG.md`:
**P6 (B-FORM-01 / B-FORM-02 / X-15): NBA Recent Form Decomposition — Confirmed Role/Minutes Expansion Slope vs Same-Role Efficiency Hot-Streak Slope.**

1. **Primary Multi-Season Walk-Forward OOS (`research/freebuff_runs/fs_nba_base.parquet`):**
   - Inspect `fs_nba_base.parquet` columns first (note: multiple markets per `(pid, gid)`, so deduplicate to ONE player-game row per `(pid, gid, date_et)` sorted strictly by `date_et` before computing strictly lagged `shift(1)` EWMAs!).
   - Build strictly prior-game features (require `prior_games >= 5`):
     - `min_slope_3_15 = EWM(min, halflife=3) - EWM(min, halflife=15)` (lagged >= 1 game)
     - `min_slope_2_8 = EWM(min, halflife=2) - EWM(min, halflife=8)` (sensitivity)
     - `eff_slope_3_15 = EWM(stat_per_min, halflife=3) - EWM(stat_per_min, halflife=15)` for the target market's stat (`pts/min`, `reb/min`, `ast/min`, `tpm/min` — check exact column name for threes in `fs_nba_base.parquet`, e.g., `actual` when `market=='player_threes'` or `fg3m`/`tpm`), lagged >= 1 game, winsorized/clipped cleanly on training fold stats.
     - `role_x_eff = min_slope_3_15 * eff_slope_3_15`
   - Add an explicit automated leakage test asserting that perturbing current-game `min` and `actual` does NOT change any feature for that game.
   - Strict chronological season walk-forward:
     - **Fold 1:** Train `2023-24` -> Test `2024-25`
     - **Fold 2:** Train `2023-24 + 2024-25` -> Test `2025-26`
   - Baseline: Market-calibrated logistic regression on `logit(nv_over)` + market dummies (fit ONLY on training fold).
   - Challenger: Baseline + standardized `min_slope_3_15`, `eff_slope_3_15`, `role_x_eff` (L2-regularized logistic regression fit ONLY on training fold; also report raw-form baseline `stat_slope_3_15` for comparison and pure-box-score predictive signal without `nv_over` to separate real basketball signal from market-residual edge!).
   - Score OOS on:
     - Pooled + per-market (`pts, reb, ast, threes`) ΔLog-Loss and ΔBrier vs calibrated market baseline AND vs raw `nv_over`.
     - Simulated executable ROI using `best_po` / `best_pu` (and consensus `po`/`pu`) with Kalshi-style ceil fee `ceil(0.07*p*(1-p)*100)/100` on model-favored side and on >2pp / >5pp edge buckets.
     - 2,000-draw **game-clustered** AND **date-clustered** bootstrap 95% CIs + two-sided bootstrap/permutation p-values + Holm-Bonferroni & BH adjusted p-values across all primary tests.

2. **Zero-Refit Dec 2026 Real-Kalshi-Ask Evaluation (`research/forward_tracker/log.jsonl` + `results.jsonl`):**
   - Check locally on disk for 2026-27 NBA player box scores (e.g. `data/_guardian_backfill/*/nba_box/`, `data/master.db`, `data/nba_factors/`, `data/raw/`, etc. — strictly read-only, no network).
   - Parse `research/forward_tracker/log.jsonl` + `results.jsonl` safely (skipping corrupt JSON lines), deduped to last pre-tip snapshot per `(ticker, side)`, Dec 3–22, 2026 NBA props.
   - If local 2026-27 NBA box scores with minutes exist and match a meaningful share of Dec 3–22 NBA legs, join strictly prior games (`box_date < leg_date`), apply the **frozen Fold 2 challenger** (ZERO refit on Dec 2026!) to `cal_p` / `ask` / `mid`, and score OOS ΔLL, ΔBrier vs ask & mid, and exact Kalshi ceil-fee ROI with 2,000-draw game- & date-clustered 95% CIs.
   - If local 2026-27 NBA player minutes box scores are incomplete/absent for Dec 2026, document exact coverage honestly (do NOT fabricate or proxy).

3. **Outputs (in `research/nightly_deep_2026-12-23/`):**
   - `exp_p6_form_decomp.py` (clean, reproducible script)
   - `p6_results.json` (full structured metrics, coefficients, CIs, p-values, Holm/BH q-values, leakage check result, Dec 2026 coverage & metrics, verdict)
   - `p6_report.md` (concise, blunt, exact-numbers report following the repo's scientific standard)

Run `python3 research/nightly_deep_2026-12-23/exp_p6_form_decomp.py` and verify it exits 0 and writes both `p6_results.json` and `p6_report.md`.
