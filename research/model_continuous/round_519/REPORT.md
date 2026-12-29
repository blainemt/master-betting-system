# Round 519 report — NHL own-team empty-net goal rate (`en_gf`) full-season walk-forward test

**Date:** 2026-12-23 PT
**Work item:** Priority queue (a) top item — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed alternative "fresh full-season walk-forward or genuinely new factor").
**Status:** PARTIAL — 3 new full-season walk-forward contrasts registered, **0 promotions**.

## Strongest counterargument to this result (lead)

The only statistically clear signal is a **box-score SOG** association (own-team prior empty-net goal rate predicts skater SOG). That is a statement about **hockey outcomes holding the player's own prior rate and TOI fixed**, not about a market edge. On the panel where money is actually at risk — 10,275 bookmaker-close prop-contract test rows — adding `en_gf` made pooled Brier slightly **worse**: **+0.00005877** [95% CI **+0.00000432, +0.00011464**] (raw p 0.0379, Holm p 0.0758; the CI sits entirely above 0), and the residual coefficient was **negative in all three folds** (−0.1933, −0.1027, −0.0405 per +1.0 EN goal/game), **opposite the pre-registered positive sign**. The box-points direction was also negative in all three folds (−0.0193, −0.0431, −0.0549), opposite the pre-registered positive sign, with a pooled CI that touches 0. A zero or slightly wrong-signed market residual is fully consistent with these data, and the history is vig-free **bookmaker closing consensus**, **not** Kalshi asks. Nothing here is promotable, and 0 real-Kalshi OOS comparisons were scored.

## What was tested

- Factor: **own-team empty-net goals scored per game**, `en_gf` — the target team's EWMA (half-life 20 games) of empty-net goals it has scored per game, strictly **PRIOR** clock (team games strictly before the target game; built into `fs_nhl_*` by `research/freebuff_runs/fs_nhl_build.py` from `research/nhl_factors/games_analysis.pkl`). Model variable `en1 = en_gf − 0.20`, i.e. per **+1.0 empty-net goal scored per game** above the ~0.20 panel mean (contracts mean 0.2059, SD 0.1437, range 0–2.0; box mean 0.2035, SD 0.1481). Pre-registered direction: **positive** (more prior empty-net goals → higher skater over-probability / expectations; stronger on points than SOG).
- Novelty: absent from `engine/*.py`, absent from `fs_nhl_eval.py` FEATURES and `fs_gbdt_nhl.py` FEATS; not in the Oct 21 `models/nhl_situ` player-prop tests P01–P15 (only the game-market team-total test G14 used a combined `en_gf + en_ga` construct); not tested in rounds 511–518 (`pdo10`, `pull_secs`, `pens_drawn`, `fo_pct`, `close_tot`, `ppg_for`, `shot_minus_goal`, `opp_ppg_against`); 0 rows in `LOOK_LEDGER.jsonl` before this round. New sample id `nhl_en_gf_skater_fs_wf_2023_2026`.
- Panels (read-only parquet): `research/freebuff_runs/fs_nhl_contracts_features.parquet` and `research/freebuff_runs/fs_nhl_dataset.parquet`.
- Folds (strictly chronological): train 2023-24 → test 2024-25; train 2023-24..2024-25 → test 2025-26; train 2023-24..2025-26 → test 2026-27.
- Models: contracts logistic `y ~ 1 + logit(market_p) + is_sog` (+ `en1`); box Poisson GLM with prior-rate × TOI offset (+ `en1`).

## Results (all verified by `verify_round519.py`, 51/51 checks PASS)

### 1. Contract panel vs bookmaker closing consensus (primary; NOT real Kalshi)

Pooled test **10,275 rows / 284 games** (2024-25 3,035/96; 2025-26 3,093/92; 2026-27 4,147/96, 14 dates). 2,000-draw game-cluster CI:

- Raw bookmaker `market_p` Brier **0.238629**; calibrated market-only baseline **0.238413**; challenger + `en1` **0.238472**.
- **ΔBrier (challenger − baseline) = +0.00005877**, 95% CI **[+0.00000432, +0.00011464]**, bootstrap SE 0.00002831, normal p **0.03789**, **Holm p 0.07578**. Positive = challenger worse; Δlogloss = **+0.00011801** (also worse).
- Per-fold ΔBrier: 2024-25 **+0.00014362** [−0.00002420, +0.00030992]; 2025-26 **+0.00006374** [−0.00000791, +0.00013586]; 2026-27 **−0.00000702** [−0.00002894, +0.00001684]. Each fold CI crosses 0; only the pooled test is positive at raw p 0.038 (Holm 0.076).
- Residual β(`en1`) per +1.0 EN goal scored per game, log-odds on over: **−0.19334** (2024-25), **−0.10271** (2025-26), **−0.04046** (2026-27). Negative in all 3 folds, **opposite the pre-registered positive sign**; magnitude shrinks each fold.
- Descriptive by stat: points ΔBrier **+0.00005050** [−0.00003442, +0.00013733], n=5,317; SOG ΔBrier **+0.00006765** [+0.00000365, +0.00013302], n=4,958. Both point estimates positive (worse); the SOG CI sits above 0.
- Verdict: **no market edge** vs the closing bookmaker market; the challenger is slightly worse than the calibrated baseline (pooled CI above 0, Holm p 0.076).

### 2. Box-score panel (secondary; outcomes, no price)

Player points (`y_points`, n=**99,766** test rows / 2,772 games):

- Pooled mean per-row Poisson log-likelihood gain = **+0.00001720**, 95% CI **[−0.00000083, +0.00003555]**, bootstrap SE 0.00000927, normal p **0.06341**, **Holm p 0.07578** (does not clear 0.05 after Holm; CI touches 0).
- Coefficients β(`en1`), IRR: 2024-25 **−0.01931** (0.9809); 2025-26 **−0.04313** (0.9578); 2026-27 **−0.05488** (0.9466) — **negative in all 3 folds, opposite the pre-registered positive sign**. Fold ΔLL/row: 2024-25 **+0.00001349** [−0.00000528, +0.00003392]; 2025-26 **+0.00001779** [−0.00001340, +0.00004817]; 2026-27 **+0.00004491** [−0.00006695, +0.00016478]. Each fold CI crosses 0. (The slight positive ΔLL with negative β reflects the added parameter absorbing a small residual mean shift, not the hypothesised positive effect.)

SOG (`y_sog`, same rows/games):

- Pooled mean per-row log-likelihood gain = **+0.00002830**, 95% CI **[+0.00000978, +0.00004749]**, bootstrap SE 0.00000974, normal p **0.003661**, **Holm p 0.010984** (positive and significant).
- Coefficients β(`en1`), IRR: **+0.02402** (1.0243); **+0.02810** (1.0285); **+0.03729** (1.0380) — **positive in all 3 folds**. Fold ΔLL/row: 2024-25 **+0.00001782** [−0.00001091, +0.00004493]; 2025-26 **+0.00003735** [+0.00001103, +0.00006438]; 2026-27 **+0.00004091** [−0.00005493, +0.00013803] (2024-25 and 2026-27 fold CIs cross 0; 5,328 rows / 148 games in 2026-27).

## What this means

- Teams that have scored more empty-net goals per game are associated with modestly **more skater SOG** (IRR 1.024–1.038 per +1.0 EN goal scored/game, i.e. about +2.4–3.8% expected SOG; +1.0 EN goal/game is ≈ 7 SD of the contracts panel and ≈ 6.8 SD of the box panel, so this is a small per-SD effect of roughly +0.3–0.5% SOG per SD), positive in all three folds, pooled Holm p 0.011.
- It is **not a market edge** on this full-season multi-season panel: pooled contract ΔBrier vs calibrated bookmaker close is +0.00005877 (CI above 0, challenger worse; Holm p 0.076), the residual contract coefficient is negative in all three folds (opposite pre-registered), and box points has β negative in all three folds with Holm p 0.076. Closing player-prop prices already absorb empty-net scoring rate (and the player's prior scoring rate already contains past EN points) to within the noise of a 284-game test.
- **No production, policy, blend, or model was changed; 0 promotions.** This sample closes at 3 of 3 registered looks (`nhl_en_gf_skater_fs_wf_2023_2026`); do not rescore it.
- Counts for this round: **0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots in 0 games; 0 timed live-ask comparisons; 0 unpriced prospective clock scores.** Historical full-season walk-forward rows scored: 10,275 contract-proxy rows (284 games) and 99,766 box skater-game rows (2,772 games) across 3 chronological folds. No overlap with the Dec 2–17 chalk_capture or Dec 19–22 forward-tracker real-Kalshi cohorts.

## What to do next

1. Do **not** rerun `en_gf` on this bookmaker-consensus `fs_nhl_*` panel; this test closes that lead. Do not rescore the Dec 19–22 real-Kalshi slice (same legs, no new settled prop cohort; the only post-Dec-22 settled ticker is one Dec-23 NCAAB game-line contract).
2. Any further NHL skater-prop factor should be tested on fresh **real-Kalshi ask** data with a prospectively frozen rule and a new post-Dec-22 settled cohort of real prop legs, not on bookmaker-close proxies.
3. Re-run the round 510 frozen zero-refit `engine/shadow_fixes.py` scoring only once a full post-Dec-22 week (5–7+ PT dates, more NBA/NHL prop games) settles; a single Dec-23 NCAAB game-line ticker is not scoreable for that increment.

Files: [PREREG.md](PREREG.md), [score_round519.py](score_round519.py), [result.json](result.json), [verify_round519.py](verify_round519.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nhl_en_gf_skater_fs_wf_2023_2026` (3 looks, round 519).

VERDICT_SUMMARY: PARTIAL with 3 new full-season walk-forward NHL own-team empty-net goal rate (`en_gf`) contrasts registered and 0 promotions; on 10,275 bookmaker-close prop-contract test rows (284 games) adding `en_gf` to a calibrated market-logit baseline changed pooled Brier by +0.00005877 [95% CI +0.00000432, +0.00011464], Holm p 0.076 (raw bookmaker Brier 0.238629, baseline 0.238413, challenger 0.238472; residual β per +1.0 EN goal scored/game negative in all 3 folds −0.19334/−0.10271/−0.04046, opposite the pre-registered positive sign), while on 99,766 box skater-game test rows (2,772 games) it was null for points (mean log-likelihood gain +0.00001720 [−0.00000083, +0.00003555], Holm p 0.0758; β −0.01931/−0.04313/−0.05488, opposite the pre-registered sign) and positive and significant for SOG (+0.00002830 [+0.00000978, +0.00004749], Holm p 0.01098; β +0.02402/+0.02810/+0.03729, IRR 1.0243/1.0285/1.0380); 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
