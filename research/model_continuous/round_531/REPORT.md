# Round 531 report — Non-linear LightGBM residual challenger on NFL player props (bookmaker-close proxy): the apparent receptions win is a target-game snap-share leak

**Date:** 2026-12-26 PT / 00:55–09:15 UTC
**Work item:** Priority queue (a) — full-season multi-season walk-forward test, pivoted per the 2026-12-26 PT coaching audit ("STOP narrow NHL skater linear-logit-residual rounds; pivot to non-linear GBDT/CatBoost, copula/count decompositions, or cross-sport hidden-lock shocks"): a fixed-hyperparameter **LightGBM residual challenger** against a calibrated closing-market logit baseline on the NFL player-props contracts panel (bookmaker-close proxy).
**Status:** PARTIAL — 3 pre-registered walk-forward contrasts registered (the pre-registered challenger included one target-game leaking feature) plus 3 leak-corrected contrasts registered, **0 promotions**.

## Strongest counterargument to this result (lead)

**The pre-registered as-run race reported one significant "win" — receptions, ΔBrier −0.005035, Holm p 0.0029 — and that win is not real. It is an artifact of a target-game leak in one challenger feature, `route_proxy_prior`.**

In `research/freebuff_runs/fs_nfl_build.py`:

```
base['route_proxy_prior'] = base['snap_pct'] * base['team_pass_rate_ewm5']
```

`snap_pct` on that row is the **target game's** snap share (post-game information from the same game whose prop outcome is predicted). `route_proxy_prior` equals `snap_pct * team_pass_rate_ewm5` in **100%** (41,038/41,038) of contract rows and differs from `route_proxy_last` on 99.995% of rows. It correlates with the outcome `y` at **r = 0.1114**, while the strictly-prior `route_proxy_last` correlates at **r = 0.0083**. The original PREREG stated every challenger feature was strictly prior-timed; that statement was wrong for this one column, which I put in the feature list.

When I removed only that column and re-ran the identical fixed-hyperparameter challenger on the same folds, **the challenger became significantly WORSE than the baseline in all three markets** (receptions ΔBrier **+0.004400** [+0.002083, +0.006671], Holm p **0.000336**; receiving yards **+0.003897** [+0.001412, +0.006468], Holm p **0.002025**; rushing yards **+0.010634** [+0.005450, +0.015529], Holm p **9.60e-5**). Every fold in every market is worse. So the leak was the entire apparent edge; the leak-free GBDT is a clear negative.

**The strongest counterargument to the corrected negative itself:** the baseline (a recalibrated market logit) is *itself* slightly worse than raw `market_p` in all three markets (e.g., receptions raw Brier 0.236151 vs baseline 0.237390), because a slope fitted on one prior season over-shrinks the closing probability. And the GBDT hyperparameters were fixed untuned at 300 trees with only one training season in fold 1 (2023). So this round does **not** prove that a non-linear model cannot add value on NFL props. It proves only that (a) the pre-registered challenger's receptions win was a leak, and (b) this fixed pre-registered GBDT spec loses to the calibrated market baseline (and to raw market) on every market. Any future GBDT attempt needs an inner-time-series tuning/early-stopping split inside the training seasons, a raw-market comparator, and real Kalshi asks.

Second counterargument: this panel is vig-free **bookmaker closing consensus**, not Kalshi asks. Even a genuine improvement here would not be a real-Kalshi edge and could not be promoted.

## What was tried

Queue assignment in [PREREG.md](PREREG.md): no OPEN `## CURRENT` item is scoreable with new data (CURRENT 9 waits on the unioned ledger; CURRENT 10 waits on a live-clock capture; CURRENT 4/5/6/8/13/14/15/19 and P1–P6 are DONE, BLOCKED or time-gated; P1 is locked BLOCKED and was not picked; round 450 CBB capture stays sealed). Prospective post-Dec-18 real-ask shadow validation is still **not scoreable**: `research/forward_tracker/results.jsonl` (mtime 2026-12-25 10:12:54 PT) is unchanged since round 525; its last settled ticker date after Dec 23 is **3 Dec 25 PT ticker-sides from one SAS@NYK game** (2 `KXNBAAST-26DEC25` + 1 `KXNBAREB-26DEC25`). Dec 24 PT had no slate and round 521 already scored Dec 23; rescoring Dec 19–23 would violate the 2026-12-22 HARD RULE. November 29 holdout adds 0 qualifying held-out OOS.

Chosen work: full-season walk-forward test on `research/freebuff_runs/fs_nfl_contracts_features.parquet` — **41,038 contract rows, 561 games**, seasons 2023 (12,629), 2024 (13,825), 2025 (14,584); markets `player_reception_yds` 21,145, `player_rush_yds` 10,105, `player_receptions` 9,788. `y=1` iff over hit; `market_p` = bookmaker closing over probability.

- **Folds (strictly chronological):** train 2023 → test 2024; train 2023–24 → test 2025.
- **Baseline:** logistic regression `y ~ 1 + logit(market_p) + line + is_wr + is_te + is_rb` (the round 525 baseline).
- **Challenger:** LightGBM binary classifier with fixed pre-registered hyperparameters (`num_leaves=15`, `learning_rate=0.02`, `n_estimators=300`, `min_child_samples=100`, `subsample=0.8`, `subsample_freq=1`, `colsample_bytree=0.7`, `reg_lambda=10.0`, `seed=20261235`, `n_jobs=1`, `deterministic=True`) on `logit(market_p)`, `line`, `modal`, `alt_low`, `alt_high`, 49 prior-form features (44 shifted/EWM rolling player-form columns + 4 prior `route_proxy_*` + `route_proxy_prior`) and 28 prior/context columns (rest, weather, spread, total, implied total, position, team pass rate). No tuning on test outcomes.
- **Endpoints (Holm family of 3):** pooled test ΔBrier (challenger − baseline) for receptions, receiving yards, rushing yards; 2,000-draw game-cluster bootstrap (seed 20261235), normal p from bootstrap SE.
- **Leak correction:** after the original score, code and provenance audit found `route_proxy_prior` uses the target game's `snap_pct`. [PREREG_CORRECTION.md](PREREG_CORRECTION.md) froze the corrected spec (same challenger with that single column removed; new sample id `..._leakfix`) before re-scoring. Both sets of 3 looks are registered in `LOOK_LEDGER.jsonl` (6 rows total; both samples now closed at 3 looks).

## Results (verified by `verify_round531.py`, 85/85 checks PASS)

### 1. Pre-registered as-run spec (INVALID — contains `route_proxy_prior`)

- **Receptions:** 6,634 test rows / 388 games. Raw market Brier **0.236151**, baseline **0.237390**, challenger **0.232355**; ΔBrier **−0.005035** [−0.007867, −0.002032], raw p **0.000977**, **Holm p 0.002931**. Folds: 2024 −0.001175 [−0.005112, +0.002722] (n=3,658/193); 2025 −0.009781 [−0.013829, −0.005379] (n=2,976/195). Main-line descriptive slice (4,519 rows): ΔBrier −0.005319 [−0.008867, −0.001882].
- **Receiving yards:** 14,671 rows / 388 games. Raw 0.247654, baseline 0.248304, challenger 0.246676; ΔBrier **−0.001628** [−0.004830, +0.001581], raw p 0.3230, Holm p 0.6460. Folds: +0.002908 (2024) / −0.005599 (2025).
- **Rushing yards:** 7,104 rows / 386 games. Raw 0.246135, baseline 0.247723, challenger 0.246524; ΔBrier **−0.001199** [−0.006889, +0.004948], raw p 0.6908, Holm p 0.6908. Folds: +0.000038 (2024) / −0.002285 (2025).

This apparent receptions win is discarded: it is produced by a current-game snap-share leak.

### 2. Leak-corrected spec (VALID read; `route_proxy_prior` removed)

- **Receptions:** 6,634 test rows / 388 games. Raw market Brier **0.236151**, baseline **0.237390**, challenger **0.241790**; ΔBrier **+0.004400** [+0.002083, +0.006671], raw p **0.000168**, **Holm p 0.000336** (challenger worse). Folds: 2024 +0.005621 (n=3,658/193); 2025 +0.002900 (n=2,976/195). Main-line 4,519 rows: +0.005147 [+0.002461, +0.007820], p 0.000175. By position: WR +0.003107 [+0.000303, +0.005979] (n=3,586), TE +0.007266 [+0.002168, +0.012483] (n=1,519), RB +0.006241 [+0.000756, +0.011539] (n=1,521).
- **Receiving yards:** 14,671 rows / 388 games. Raw **0.247654**, baseline **0.248304**, challenger **0.252201**; ΔBrier **+0.003897** [+0.001412, +0.006468], raw p **0.002025**, **Holm p 0.002025** (worse). Folds: +0.006821 (2024) / +0.001338 (2025). Main-line 4,755 rows: +0.003460 [+0.001079, +0.005885], p 0.004394. By position: WR +0.005971 [+0.002465, +0.009587] (n=8,226), TE +0.004998 [−0.000367, +0.010298] (n=3,284), RB −0.001611 [−0.005542, +0.002527] (n=3,131).
- **Rushing yards:** 7,104 rows / 386 games. Raw **0.246135**, baseline **0.247723**, challenger **0.258357**; ΔBrier **+0.010634** [+0.005450, +0.015529], raw p **3.20e-5**, **Holm p 9.60e-5** (worse). Folds: +0.011395 (2024) / +0.009966 (2025). Main-line 2,296 rows: +0.011927 [+0.006959, +0.017008], p 1.36e-6. By position: RB +0.010676 [+0.004235, +0.017003] (n=4,778), other +0.011095 [+0.002595, +0.019835] (n=2,073), WR +0.008350 [−0.008656, +0.026140] (n=204).

Leak diagnostic (from `result_leakfix.json`): `route_proxy_prior` == current `snap_pct * team_pass_rate_ewm5` on 41,038/41,038 rows; equals `route_proxy_last` on 0.0049% of rows; corr with `y` 0.111418 vs 0.008330 for `route_proxy_last`.

## What was promoted

**Nothing.** No model, blend, calibrator, feature, policy or production code was promoted or changed. The leak-corrected challenger is worse than baseline in every market and fold. The original receptions "win" is a leak and cannot be used.

## Real-Kalshi / holdout counts

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS comparisons; 0 new clock snapshots in 0 games; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.

## What to do next

1. **Do not use `route_proxy_prior` from `fs_nfl_build.py` in any model.** It is a target-game snap-share leak. Any earlier or future consumer of `fs_nfl_contracts_features.parquet` / `fs_nfl_dataset.parquet` (including the benchmark `fs_gbdt_nfl.py`) should treat that column as contaminated and re-check its use. A follow-up should rename it (e.g., `route_proxy_current_leak`) or rebuild it from prior-game `snap_pct_last * team_pass_rate_ewm5` in the builder, then re-run any affected result.
2. If the non-linear GBDT pivot is retried on NFL props, use (a) inner chronological validation inside the training seasons for early stopping and light tuning, (b) raw `market_p` as a comparator as well as the calibrated logit baseline, and (c) **real Kalshi asks**, not closing-consensus proxies. With fixed untuned hyperparameters on one training season, the GBDT overfits and loses calibration.
3. Real-Kalshi shadow validation remains blocked on data: wait for full post-Dec-23 PT dates to settle in `research/forward_tracker/results.jsonl` (still mtime 2026-12-25 10:12 PT, only 3 Dec 25 PT sides from one game), then run the round 510 frozen zero-refit increment on the new slice; do not rescore Dec 19–23.

Files: [PREREG.md](PREREG.md), [PREREG_CORRECTION.md](PREREG_CORRECTION.md), [score_round531.py](score_round531.py), [result.json](result.json), [score.out](score.out), [score_round531_leakfix.py](score_round531_leakfix.py), [result_leakfix.json](result_leakfix.json), [score_leakfix.out](score_leakfix.out), [verify_round531.py](verify_round531.py), [verification.json](verification.json), [verify.out](verify.out). Look-ledger rows: `nfl_gbdt_nonlinear_residual_fs_wf_2023_2025` (3 looks, round 531, leak-contaminated) and `nfl_gbdt_nonlinear_residual_fs_wf_2023_2025_leakfix` (3 looks, round 531; sample closed).

VERDICT_SUMMARY: PARTIAL with 3 pre-registered NFL player-props walk-forward LightGBM residual contrasts registered and then invalidated by a target-game `route_proxy_prior` snap-share leak (receptions as-run ΔBrier −0.005035 [−0.007867, −0.002032], Holm p 0.00293; rec_yds −0.001628 [−0.004830, +0.001581], Holm p 0.646; rush_yds −0.001199 [−0.006889, +0.004948], Holm p 0.691), plus 3 leak-corrected contrasts (feature removed) in which the challenger is significantly WORSE than the calibrated market-logit baseline in all 3 markets on 28,409 bookmaker-close test rows / 388 games (rushing 386) (receptions 6,634 rows ΔBrier +0.004400 [+0.002083, +0.006671], Holm p 0.000336, raw 0.236151 / baseline 0.237390 / challenger 0.241790; rec_yds 14,671 rows +0.003897 [+0.001412, +0.006468], Holm p 0.002025; rush_yds 7,104 rows +0.010634 [+0.005450, +0.015529], Holm p 9.60e-5), with `route_proxy_prior` confirmed 41,038/41,038 equal to current-game `snap_pct * team_pass_rate_ewm5` and corr 0.1114 with y vs 0.0083 for prior `route_proxy_last`, 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
