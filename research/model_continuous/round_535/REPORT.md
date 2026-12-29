# Round 535 report — full-season multi-season walk-forward NHL non-linear LightGBM residual challenger vs calibrated closing-market logit baseline

**Date:** 2026-12-26 PT
**Work item:** Priority queue (a) / queue-top HARD RULE 2026-12-26 PT option (1) — non-linear GBDT residual test on the multi-season **NHL player-props contract panel** (`research/freebuff_runs/fs_nhl_contracts_features.parquet`; bookmaker-close proxy), both markets (`player_points`, `player_shots_on_goal`), walk-forward train 2023-24 → test 2024-25, +2024-25 → test 2025-26, +2025-26 → test 2026-27.
**Status:** PARTIAL — **10,275 bookmaker-close test rows / 284 games** scored; **0 real-Kalshi comparisons, 0 promotions**.

## Strongest counterargument to this result (lead)

This does **not** test Kalshi. The comparator is the vig-free **bookmaker closing consensus** (`market_p`), not a Kalshi ask, so it says nothing directly about the bet-against-Kalshi goal. The panel is also already-exposed historical data: rounds 511–530 ran 19 single-factor tests on the same `fs_nhl_contracts_features` rows and 284-game test folds, all null. The test is **one** fixed LightGBM specification on 105 features: being worse by +0.00417 Brier says this specification overfits/noise-fits beyond a 2-feature market logit, not that no non-linear NHL model can beat a closing line. The 2026-27 test fold is only the first **14 dates / 96 games** (2026-10-07..2026-10-20) because the contracts cache ends there, so one of three folds is early-season only and the early stopping chose very few trees (13–78 across the 6 market×fold fits); the challenger could be both underfit and overfit in the wrong places. Finally, a closing consensus line is the hardest benchmark in the repo, and the linear single-factor tests already pointed to a null. The honest takeaway is narrow: **for these 105 strictly-prior/pregame features on this NHL panel, the non-linear GBDT adds no information beyond the closing market line; it is significantly worse than a simple calibrated 2-feature market logit in both markets and all three folds.**

## Queue assignment check

- CURRENT 9 stays **OPEN / WAITING** (no unioned historical-tier ledger exists in `data/` or `scripts/`).
- CURRENT 10 stays **OPEN / WAITING** (no newly established eligible live-clock capture; the daily reliability refresh already exists and no new timed ask source was found).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- **Prospective post-Dec-23 real-ask shadow validation is NOT newly scoreable this round.** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT, size 5,267,947 bytes) ends at settled tickers for 2026-12-25 PT; round 532 already scored that single Dec 25 PT slice. No Dec 26 PT game has settled yet, and rescoring Dec 19–25 is forbidden by the 2026-12-22 HARD RULE.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- `research/model_continuous/round_535/` had no earlier PREREG / REPORT / script work (only the prompt/log metadata files); nothing was left to finish.

## What was tried

Per [PREREG.md](PREREG.md) (written before any outcome metric; no PREREG_CORRECTION was needed because the leakage audit was clean):

- **Panel:** `fs_nhl_contracts_features.parquet` — **14,298 rows**, 389 games, 4 seasons: 2023-24 (4,023 rows / 103 dates), 2024-25 (3,035 / 96), 2025-26 (3,093 / 92), 2026-27 (4,147 / 14 dates, 2026-10-07..2026-10-20); markets `player_points` 7,572 and `player_shots_on_goal` 6,726; one row per `(gid, pid, market, line)`, 0 duplicate keys. **Outcome** `y = over = 1(actual > line)` (0 missing, matches `actual > line` on 14,298/14,298 rows). **Market comparator** `market_p` = bookmaker closing over probability (0 missing). `line` complete; `modal` true on 12,866 rows / false on 1,432 alt lines.
- **Folds (strictly chronological):** train 2023-24 → test 2024-25; train 2023-24..2024-25 → test 2025-26; train 2023-24..2025-26 → test 2026-27. Game (`gid`) sets are disjoint across train/test and between test folds (asserted in code). Test rows = 3,035 + 3,093 + 4,147 = **10,275 rows / 284 games** (points 5,317, SOG 4,958).
- **Baseline (calibrated market logit):** unpenalized logistic regression `y ~ 1 + logit(market_p) + line`, fitted per market on all training-season rows of each fold (IRLS).
- **Challenger:** LightGBM binary classifier on **105 fixed features** — 4 market (`logit(market_p)`, `line`, `modal`, `books`), 33 own-team pregame context, 31 opponent pregame context, 37 strictly-prior team/player form/rate features; fixed hyperparameters (`num_leaves=15`, lr 0.03, 2000 max trees, `min_child_samples=100`, `subsample=0.8`, `feature_fraction=0.7`, `reg_lambda=10.0`, seed 20261237); inner time-based early stopping (last 20% distinct dates of the most recent training season, 50-round patience) then refit on all training seasons at the chosen iteration. Current-game/outcome columns (`actual`, `y`, `actual_book`, `actual_over_decimal`, `actual_under_decimal`, `over_decimal`, `under_decimal`, `outcome_match`, box `cur_toi`/`y_sog` etc.) were excluded.
- **Leakage audit (mechanical, pre-fit):** flags empty; max |r| with current-game `actual` = **0.5481**, with `y` = **0.2296**; 105/105 features audited; box current-game checks: `toi_prior` vs `cur_toi` r 0.77443, exact-match 0.00028 (n=7,217 player-games); `sog_rate60_prior` vs `y_sog` r 0.23964, exact-match 0.00000. No feature was exactly reproducing the current game.

## Results (bookmaker-close proxy; 10,275 test rows / 284 games)

All numbers are round-535 metrics verified by `verify_round535.py` (**76/76 checks PASS**, `verification.json`). Positive ΔBrier = challenger worse than baseline. CIs are 2,000-draw **game-cluster** bootstrap 95% intervals (seed 20261237). Holm across the 3 pre-registered looks.

| Look | n rows | games | raw market Brier | baseline Brier | challenger Brier | ΔBrier vs baseline [95% CI] | raw p | Holm p |
|---|---:|---:|---:|---:|---:|---|---:|---:|
| `player_points_dBrier_vs_cal_market` | 5,317 | 284 | 0.233062 | 0.233380 | 0.238726 | **+0.005346 [+0.003601, +0.007071]** | 1.82e-09 | **3.64e-09** |
| `player_sog_dBrier_vs_cal_market` | 4,958 | 284 | 0.244599 | 0.244267 | 0.247180 | **+0.002913 [+0.001493, +0.004214]** | 2.43e-05 | **2.43e-05** |
| `pooled_dBrier_vs_cal_market` | 10,275 | 284 | 0.238629 | 0.238634 | 0.242806 | **+0.004172 [+0.003067, +0.005287]** | 5.80e-14 | **1.74e-13** |

- **Challenger is significantly worse in every pre-registered look.** All 3 Holm p-values are far below 0.05 (largest 2.43e-05). No look shows a challenger advantage.
- **Every market×fold fit is worse** (6/6): points 2024-25 **+0.002900**, 2025-26 **+0.001794**, 2026-27 **+0.009476** (best_iteration 78 / 64 / 21); SOG 2024-25 **+0.001384**, 2025-26 **+0.005596**, 2026-27 **+0.001988** (best_iteration 24 / 13 / 22).
- **Raw closing market vs calibrated baseline is a near-tie:** pooled raw Brier 0.238629 vs baseline 0.238634; points raw 0.233062 (slightly better than baseline 0.233380); SOG raw 0.244599 (slightly worse than baseline 0.244267). So the baseline is a fair market comparator, and the GBDT's loss comes from added noise, not from a bad baseline fit.
- **Δ log loss** (challenger − baseline): descriptive in `result.json`; not a registered look.
- **Descriptive slices only (not registered):** modal-only rows points ΔBrier +0.004801 [+0.003012, +0.006487] (n=5,213), SOG +0.001768 [+0.000347, +0.003097] (n=4,447); defence (`pos_D`) points +0.009042 [+0.005547, +0.012357] (n=1,299), SOG +0.004038 [+0.001389, +0.006597] (n=1,019). Every slice is worse for the challenger.

## Counts and verification

- **Bookmaker-close test rows scored: 10,275 rows / 284 games** (points 5,317, SOG 4,958) across 3 chronological folds.
- **Newly scored real-Kalshi comparisons: 0. Exposed real-Kalshi legs: 0. Qualifying November 29 held-out OOS: 0. New clock snapshots in 0 games: 0. Timed live-ask comparisons: 0. Unpriced prospective clock scores: 0. Promotions: 0.**
- `verify_round535.py`: **76/76 checks PASS** — panel integrity (14,298 rows / 389 games / season and market counts / `y == 1(actual > line)` / key uniqueness), leakage audit (flags empty, max |r_actual| 0.5481 ≤ 0.95, max |r_y| 0.2296 ≤ 0.95, 105 unique features, no excluded current-game column, box prior features not current-game exact), 6 fold-line parse, per-market and pooled weighted-fold arithmetic (raw/base/chal Brier and ΔBrier exact to <1e-6), CI contains estimate, p from bootstrap SE, Holm recomputation, ledger rows/effects/CIs/n/round, and counts.
- 3 looks registered in `research/model_continuous/LOOK_LEDGER.jsonl` under new sample id `nhl_gbdt_nonlinear_residual_fs_wf_2023_2027` (3 looks; family now closed). Do not re-run this specification on these outcomes.
- **Nothing was promoted; production, `engine/shadow_fixes.py`, `engine/alt_ladder.py`, `scripts/`, blends, floors and models are unchanged.**

## What to do next

1. **Do not rerun this NHL GBDT residual specification on this panel/feature set.** The negative result is clean (3/3 looks worse, 6/6 folds worse) and matches the NBA (round 533, 8/8 market×fold worse) and leak-corrected NFL (round 531, 3/3 markets worse) GBDT residuals. The GBDT-on-closing-market residual family is now closed as null across NBA/NFL/NHL props.
2. **If full-season multi-season work continues, it needs genuinely new inputs or a new pre-registered model class**, not another GBDT on the same strictly-prior feature family: e.g., confirmed starting goalie/injury/lineup state, own/opponent confirmed lines, or real Kalshi ask paths on independently captured seasons; or a pre-registered discrete count/copula decomposition with a fresh sample id. Expect a closing-market baseline to remain hard to beat.
3. **NHL 2026-27 contracts panel is stale early-season only:** `fs_nhl_contracts_features.parquet` has 2026-27 rows only through 2026-10-20 (14 dates / 96 games), while `fs_nhl_dataset.parquet` box data runs through 2026-12-15. Do not treat the 14-date fold as a full-season test; if later 2026-27 contracts are needed, they must be captured into the projection cache by the owning script (not touched here).
4. **Prospective post-Dec-23 real-ask shadow validation remains blocked** until `results.jsonl` has newly settled Dec 26+ dates; round 532 already scored Dec 25 PT. Check again next round for a multi-date post-Dec-25 settled increment.
5. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED and was not picked.

Files: [PREREG.md](PREREG.md), [score_round535.py](score_round535.py), [result.json](result.json), [leakage_audit.json](leakage_audit.json), [leakage_audit_pre.json](leakage_audit_pre.json), [folds_parsed.json](folds_parsed.json), [verify_round535.py](verify_round535.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nhl_gbdt_nonlinear_residual_fs_wf_2023_2027` (3 looks, round 535).

VERDICT_SUMMARY: PARTIAL with 3 pre-registered full-season walk-forward NHL player-props LightGBM residual looks scored on 10,275 bookmaker-close test rows / 284 games (3 chronological folds 2023-24→2024-25, 2023-24..24-25→2025-26, 2023-24..25-26→2026-27; bookmaker-close proxy, not Kalshi asks) and 0 promotions; the challenger is significantly WORSE than the calibrated market-logit baseline in all 3 looks — player_points (5,317 rows, 284 games) ΔBrier +0.005346 [+0.003601, +0.007071], Holm p 3.64e-09 (raw 0.233062 / baseline 0.233380 / challenger 0.238726); player_sog (4,958 rows, 284 games) ΔBrier +0.002913 [+0.001493, +0.004214], Holm p 2.43e-05 (raw 0.244599 / baseline 0.244267 / challenger 0.247180); pooled (10,275 rows, 284 games) ΔBrier +0.004172 [+0.003067, +0.005287], Holm p 1.74e-13 (raw 0.238629 / baseline 0.238634 / challenger 0.242806); all 6 market×fold fits worse, leakage audit flags 0 (max |r| with actual 0.5481, with y 0.2296; box prior-vs-current exact-match ~0), 76/76 verification checks PASS, 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high (in the counts, arithmetic and negative panel result for this fixed specification; low in any general claim beyond the bookmaker-close proxy panel)
