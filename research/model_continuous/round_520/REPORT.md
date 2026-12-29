# Round 520 report — NHL own-team comeback ability (`comeback`) full-season walk-forward test

**Date:** 2026-12-23 PT
**Work item:** Priority queue (a) top item — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed alternative "fresh full-season walk-forward or genuinely new factor").
**Status:** PARTIAL — 3 new full-season walk-forward contrasts registered, **0 promotions**.

## Strongest counterargument to this result (lead)

This is a clean **null** on every pre-registered endpoint. All three pooled tests have **Holm p = 1.00** (raw p 0.524 contracts, 0.641 box points, 0.706 box SOG), every 95% CI crosses zero by a wide margin, and no fold reaches nominal significance in the pre-registered direction. The box-points coefficient is **negative in all three folds** (−0.0154, −0.0159, −0.0061 per +0.10 comeback share, IRR 0.994–0.984), **opposite the pre-registered positive sign**, and box SOG is positive (+0.0204, +0.0187, +0.0151, IRR 1.021–1.015) but with every fold CI crossing 0. On the only panel with prices (10,275 bookmaker-close prop-contract test rows), adding `comeback` made pooled Brier slightly **worse**: **+0.00012050** [95% CI **−0.00025119, +0.00050906**] (raw p 0.524, Holm p 1.000); the positive residual coefficient in all three folds (+0.1880, +0.1462, +0.1039 per +0.10) is a small unvalidated tilt that the Brier test does not support. A null is expected here: comeback rate is a rare-event, 20-game shrunk EWMA (SD 0.042) built mostly from games where the team trailed after two periods, and the closing market already prices team quality and the player's own scoring rate and TOI. Nothing here is promotable, and 0 real-Kalshi OOS comparisons were scored. This is the ninth consecutive full-season factor (rounds 511–520) with no market edge on this bookmaker-close panel; further factors on the same panel have low expected yield.

## What was tested

- Factor: **own-team comeback ability**, `comeback` — the target team's shrunk EWMA share of games in which it trailed after two periods and still earned at least one point (`(e + 20 * lrate) / (n + 20)` in `models/nhl_situ/features.py`), strictly **PRIOR** clock (team games strictly before the target game; built into `fs_nhl_*` by `research/freebuff_runs/fs_nhl_build.py` from `research/nhl_factors/games_analysis.pkl`). Model variable `cb1 = (comeback − 0.24) / 0.10`, i.e. per **+0.10 (10 pp)** comeback share above the ~0.24 panel mean (contracts mean 0.2386, SD 0.0422, range 0.1373–0.3698; box mean 0.2351, SD 0.0436). Pre-registered direction: **positive** (more prior comeback ability → higher skater over-probability / expectations; at least as strong on points as SOG).
- Novelty: absent from `engine/*.py`, absent from `fs_nhl_eval.py` FEATURES and `fs_gbdt_nhl.py` FEATS; not in the Oct 21 `models/nhl_situ` player-prop tests P01–P15 (only the game-market moneyline differential test G16 used comeback); not tested in rounds 511–519 (`pdo10`, `pull_secs`, `pens_drawn`, `fo_pct`, `close_tot`, `ppg_for`, `shot_minus_goal`, `opp_ppg_against`, `en_gf`); 0 rows in `LOOK_LEDGER.jsonl` before this round. New sample id `nhl_comeback_skater_fs_wf_2023_2026`.
- Panels (read-only parquet): `research/freebuff_runs/fs_nhl_contracts_features.parquet` and `research/freebuff_runs/fs_nhl_dataset.parquet`.
- Folds (strictly chronological): train 2023-24 → test 2024-25; train 2023-24..2024-25 → test 2025-26; train 2023-24..2025-26 → test 2026-27.
- Models: contracts logistic `y ~ 1 + logit(market_p) + is_sog` (+ `cb1`); box Poisson GLM with prior-rate × TOI offset (+ `cb1`).

## Results (all verified by `verify_round520.py`, 52/52 checks PASS)

### 1. Contract panel vs bookmaker closing consensus (primary; NOT real Kalshi)

Pooled test **10,275 rows / 284 games** (2024-25 3,035/96; 2025-26 3,093/92; 2026-27 4,147/96, 14 dates). 2,000-draw game-cluster CI:

- Raw bookmaker `market_p` Brier **0.238629**; calibrated market-only baseline **0.238398**; challenger + `cb1` **0.238519**.
- **ΔBrier (challenger − baseline) = +0.00012050**, 95% CI **[−0.00025119, +0.00050906]**, bootstrap SE 0.00018919, normal p **0.52416**, **Holm p 1.000** (CI crosses 0; Delta logloss **+0.00031303**, also worse).
- Per-fold ΔBrier: 2024-25 **+0.00005417** [−0.00080714, +0.00086443]; 2025-26 **+0.00012989** [−0.00058768, +0.00089882]; 2026-27 **+0.00016205** [−0.00021446, +0.00051860]. Every fold CI crosses 0 widely.
- Residual β(`cb1`) per +0.10 comeback share, log-odds on over: **+0.1880** (2024-25), **+0.1462** (2025-26), **+0.1039** (2026-27) — positive in all 3 folds (pre-registered sign), but small and not supported by the proper score (ΔBrier point estimate positive/worse).
- Descriptive by stat: points ΔBrier **+0.00031004** [−0.00023889, +0.00086874], n=5,317, p=0.260; SOG ΔBrier **−0.00008276** [−0.00051135, +0.00034306], n=4,958, p=0.710. Both CIs cross 0.
- Verdict: **no market edge** vs the closing bookmaker market; challenger slightly worse than the calibrated baseline, not distinguishable from noise.

### 2. Box-score panel (secondary; outcomes, no price)

Player points (`y_points`, n=**99,784** test rows / 2,772 games; 2024-25 47,225/1,312; 2025-26 47,231/1,312; 2026-27 5,328/148):

- Pooled mean per-row Poisson log-likelihood gain = **−0.00001083**, 95% CI **[−0.00005699, +0.00003581]**, bootstrap SE 0.00002324, normal p **0.64114**, **Holm p 1.000**.
- Coefficients β(`cb1`), IRR: 2024-25 **−0.01536** (0.9848); 2025-26 **−0.01594** (0.9842); 2026-27 **−0.00615** (0.9939) — **negative in all 3 folds, opposite the pre-registered positive sign**. Fold ΔLL/row: 2024-25 **+0.00000700** [−0.00004710, +0.00006574]; 2025-26 **−0.00002883** [−0.00010560, +0.00004619]; 2026-27 **−0.00000938** [−0.00009701, +0.00007977].

SOG (`y_sog`, same rows/games):

- Pooled mean per-row log-likelihood gain = **+0.00001415**, 95% CI **[−0.00005920, +0.00008599]**, bootstrap SE 0.00003749, normal p **0.70580**, **Holm p 1.000**.
- Coefficients β(`cb1`), IRR: **+0.02042** (1.0206); **+0.01870** (1.0189); **+0.01513** (1.0152) — positive in all 3 folds but tiny at 1 SD (~0.42 pp ≈ +0.08% SOG). Fold ΔLL/row: 2024-25 **+0.00003691** [−0.00005834, +0.00013537]; 2025-26 **−0.00001976** [−0.00013078, +0.00009769]; 2026-27 **+0.00011312** [−0.00011243, +0.00035113]. Every fold CI crosses 0.

## What this means

- Team comeback rate has **no detectable incremental value** for skater points or SOG holding the player's prior rate and TOI fixed, and **no market edge** versus the calibrated bookmaker close. All three pre-registered looks are null at Holm p = 1.00; the point estimate for box points has the wrong sign.
- **No production, policy, blend, or model was changed; 0 promotions.** This sample closes at 3 of 3 registered looks (`nhl_comeback_skater_fs_wf_2023_2026`); do not rescore it.
- Counts for this round: **0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots in 0 games; 0 timed live-ask comparisons; 0 unpriced prospective clock scores.** Historical full-season walk-forward rows scored: 10,275 contract-proxy rows (284 games) and 99,784 box skater-game rows (2,772 games) across 3 chronological folds. No overlap with the Dec 2–17 chalk_capture or Dec 19–22 forward-tracker real-Kalshi cohorts. Post-Dec-22 settled forward-tracker tickers = 1 (Dec-23 NCAAB game-line ticker); no new scoreable prop cohort.

## What to do next

1. Do **not** rerun `comeback` on this bookmaker-consensus `fs_nhl_*` panel; this test closes that lead. Do not rescore the Dec 19–22 real-Kalshi slice (same legs, no new settled prop cohort; the only post-Dec-22 settled ticker is one Dec-23 NCAAB game-line contract).
2. With nine consecutive full-season factors (rounds 511–520) producing no market edge on the bookmaker-close proxy, stop spending rounds on marginal team-context columns and wait for a fresh **real-Kalshi ask** settled cohort (post-Dec-22 week with NBA/NHL prop games) before the next prospective test. If a team-context factor is retried later, use `opp_pull_secs` or `opp_pdo10`, which are untested in this series, and only on real Kalshi asks.
3. Re-run the round 510 frozen zero-refit `engine/shadow_fixes.py` scoring only once a full post-Dec-22 week (5–7+ PT dates, more NBA/NHL prop games) settles; a single Dec-23 NCAAB game-line ticker is not scoreable for that increment.

Files: [PREREG.md](PREREG.md), [score_round520.py](score_round520.py), [result.json](result.json), [verify_round520.py](verify_round520.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nhl_comeback_skater_fs_wf_2023_2026` (3 looks, round 520).

VERDICT_SUMMARY: PARTIAL with 3 new full-season walk-forward NHL own-team comeback ability (`comeback`) contrasts registered and 0 promotions; on 10,275 bookmaker-close prop-contract test rows (284 games) adding `comeback` to a calibrated market-logit baseline changed pooled Brier by +0.00012050 [95% CI −0.00025119, +0.00050906], Holm p 1.000 (raw bookmaker Brier 0.238629, baseline 0.238398, challenger 0.238519; residual β per +0.10 comeback share positive in all 3 folds +0.1880/+0.1462/+0.1039 but all CIs cross 0), while on 99,784 box skater-game test rows (2,772 games) it was null for points (mean log-likelihood gain −0.00001083 [−0.00005699, +0.00003581], Holm p 1.000; β −0.01536/−0.01594/−0.00615, IRR 0.9848/0.9842/0.9939, opposite the pre-registered positive sign) and null for SOG (+0.00001415 [−0.00005920, +0.00008599], Holm p 1.000; β +0.02042/+0.01870/+0.01513, IRR 1.0206/1.0189/1.0152); 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
