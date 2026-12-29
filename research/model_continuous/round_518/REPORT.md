# Round 518 report — NHL opponent penalty-kill weakness (`opp_ppg_against`) full-season walk-forward test

**Date:** 2026-12-23 PT
**Work item:** Priority queue (a) top item — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed alternative "fresh full-season walk-forward or genuinely new factor").
**Status:** PARTIAL — 3 new full-season walk-forward contrasts registered, **0 promotions**.

## Strongest counterargument to this result (lead)

The only statistically clear signal is a **box-score** association (opponent prior PP goals allowed per game predicts skater SOG and, weakly, points). That is a statement about **hockey outcomes holding the player's own prior rate fixed**, not about a market edge. On the panel where money is actually at risk — 10,275 bookmaker-close prop-contract test rows — adding `opp_ppg_against` changed pooled Brier by **+0.00001099** [95% CI −0.00000802, +0.00003066], Holm p 0.254; the coefficient was **positive in two folds and negative in the third** (+0.02089, +0.00327, −0.03178). A zero or already-priced market coefficient is fully consistent with these data, and the history is vig-free **bookmaker closing consensus**, **not** Kalshi asks. Nothing here is promotable, and 0 real-Kalshi OOS comparisons were scored.

## What was tested

- Factor: **opponent penalty-kill weakness**, `opp_ppg_against` — the target opponent's EWMA (half-life 20 games) of power-play goals conceded per game, strictly **PRIOR** clock (team games strictly before the target game; built into `fs_nhl_*` by `research/freebuff_runs/fs_nhl_build.py` from `research/nhl_factors/games_analysis.pkl`). Model variable `pk = opp_ppg_against − 0.70`, i.e. per **+1.0 PP goal allowed per game** above the ~0.70 panel mean (panel mean 0.6925, SD 0.2534 in contracts; 0.6977, SD 0.2982 in box). Pre-registered direction: **positive** (more opponent PP goals allowed → higher skater over-probability / expectations).
- Novelty: absent from `engine/`, absent from `fs_nhl_eval.py` FEATURES and `fs_gbdt_nhl.py` FEATS, not in the Oct 21 `models/nhl_situ` prop tests P01–P15, not in rounds 511–517 (`pdo10`, `pull_secs`, `pens_drawn`, `fo_pct`, `close_tot`, `ppg_for`, `shot_minus_goal`), 0 rows in `LOOK_LEDGER.jsonl` before this round. New sample id `nhl_opp_pk_weakness_skater_fs_wf_2023_2026`.
- Panels (read-only parquet): `research/freebuff_runs/fs_nhl_contracts_features.parquet` and `research/freebuff_runs/fs_nhl_dataset.parquet`.
- Folds (strictly chronological): train 2023-24 → test 2024-25; train 2023-24..2024-25 → test 2025-26; train 2023-24..2025-26 → test 2026-27.
- Models: contracts logistic `y ~ 1 + logit(market_p) + is_sog` (+ `pk`); box Poisson GLM with prior-rate × TOI offset (+ `pk`).

## Results (all verified by `verify_round518.py`, 51/51 checks PASS)

### 1. Contract panel vs bookmaker closing consensus (primary; NOT real Kalshi)

Pooled test **10,275 rows / 284 games** (2024-25 3,035/96; 2025-26 3,093/92; 2026-27 4,147/96, 14 dates). 2,000-draw game-cluster CI:

- Raw bookmaker `market_p` Brier **0.238629**; calibrated market-only baseline **0.238413**; challenger + `pk` **0.238424**.
- **ΔBrier (challenger − baseline) = +0.00001099**, 95% CI **[−0.00000802, +0.00003066]**, bootstrap SE 0.00000964, normal p **0.2545**, **Holm p 0.2545**. Δlogloss = **+0.00002239** (also slightly worse).
- Per-fold ΔBrier: 2024-25 **+0.00001828** [−0.00002636, +0.00006073]; 2025-26 **+0.00000324** [−0.00000143, +0.00000747]; 2026-27 **+0.00001143** [−0.00002138, +0.00004659]. All point estimates tiny and positive (slightly worse); all CIs cross 0.
- Residual β(`pk`) per +1.0 PP goal allowed per game, log-odds on over: **+0.02089** (2024-25), **+0.00327** (2025-26), **−0.03178** (2026-27). Sign flips; not consistent.
- Descriptive by stat: points ΔBrier **+0.00000794** [−0.00001769, +0.00003368], n=5,317; SOG ΔBrier **+0.00001426** [−0.00000632, +0.00003586], n=4,958. Both CIs cross 0.
- Verdict: **no market edge** vs the closing bookmaker market; challenger is not distinguishable from the calibrated baseline.

### 2. Box-score panel (secondary; outcomes, no price)

Player points (`y_points`, n=**99,766** test rows / 2,772 games):

- Pooled mean per-row Poisson log-likelihood gain = **+0.00004547**, 95% CI **[+0.00000300, +0.00008650]**, bootstrap SE 0.00002137, normal p **0.03331**, **Holm p 0.06662** (does not clear 0.05 after Holm).
- Coefficients β(`pk`), IRR: 2024-25 **+0.03781** (1.0385); 2025-26 **+0.04702** (1.0481); 2026-27 **+0.05093** (1.0522) — positive in all 3 folds. Fold ΔLL/row: 2024-25 **+0.00005456** [−0.00001438, +0.00011881]; 2025-26 **+0.00003038** [−0.00002485, +0.00009072]; 2026-27 **+0.00009875** [−0.00006540, +0.00025452]. Each fold CI crosses 0; only the pooled test is positive at Holm p 0.067.

SOG (`y_sog`, same rows/games):

- Pooled mean per-row log-likelihood gain = **+0.00006988**, 95% CI **[+0.00004633, +0.00009238]**, bootstrap SE 0.00001201, normal p **5.86e-9**, **Holm p 1.76e-8** (positive and significant).
- Coefficients β(`pk`), IRR: **+0.01151** (1.0116); **+0.02477** (1.0251); **+0.02772** (1.0281) — positive in all 3 folds. Fold ΔLL/row: 2024-25 **+0.00008831** [+0.00006173, +0.00011603]; 2025-26 **+0.00004955** [+0.00000919, +0.00009093]; 2026-27 **+0.00008690** [−0.00003247, +0.00020710] (2026-27 fold CI crosses 0; 5,328 rows / 148 games).

## What this means

- Facing an opponent whose penalty kill has conceded more power-play goals per game is associated with modestly **more skater SOG** (IRR 1.012–1.028 per +1.0 PP goal allowed/game, i.e. about +1.2–2.8% expected SOG; +1.0 PP goal/game ≈ 3.4 SD of the contracts panel and ≈ 3.9 SD of the box panel) and **weakly more points** (Holm p 0.067). Both coefficients are positive in all three folds.
- It is **not a market edge** on this full-season multi-season panel: pooled contract ΔBrier vs calibrated bookmaker close is +0.00001099 (CI crosses 0, Holm p 0.254), and the residual contract coefficient flips sign across folds. Closing player-prop prices already absorb opponent penalty-kill strength to within the noise of a 284-game test.
- **No production, policy, blend, or model was changed; 0 promotions.** This sample closes at 3 of 3 registered looks (`nhl_opp_pk_weakness_skater_fs_wf_2023_2026`); do not rescore it.
- Counts for this round: **0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots in 0 games; 0 timed live-ask comparisons; 0 unpriced prospective clock scores.** Historical full-season walk-forward rows scored: 10,275 contract-proxy rows (284 games) and 99,766 box skater-game rows (2,772 games) across 3 chronological folds. No overlap with the Dec 2–17 chalk_capture or Dec 19–22 forward-tracker real-Kalshi cohorts.

## What to do next

1. Do **not** rerun `opp_ppg_against` on this bookmaker-consensus `fs_nhl_*` panel; this test closes that lead. Do not rescore the Dec 19–22 real-Kalshi slice (same legs, no new settled prop cohort).
2. Any further NHL skater-prop factor should be tested on fresh **real-Kalshi ask** data with a prospectively frozen rule and a new post-Dec-22 settled cohort of real prop legs, not on bookmaker-close proxies.
3. Re-run the round 510 frozen zero-refit `engine/shadow_fixes.py` scoring only once a full post-Dec-22 week (5–7+ PT dates, more NBA/NHL prop games) settles; a single Dec-23 NCAAB game-line ticker is not scoreable for that increment.

Files: [PREREG.md](PREREG.md), [score_round518.py](score_round518.py), [result.json](result.json), [verify_round518.py](verify_round518.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nhl_opp_pk_weakness_skater_fs_wf_2023_2026` (3 looks, round 518).

VERDICT_SUMMARY: PARTIAL with 3 new full-season walk-forward NHL opponent penalty-kill weakness (`opp_ppg_against`) contrasts registered and 0 promotions; on 10,275 bookmaker-close prop-contract test rows (284 games) adding `opp_ppg_against` to a calibrated market-logit baseline changed pooled Brier by +0.00001099 [95% CI −0.00000802, +0.00003066], Holm p 0.254 (raw bookmaker Brier 0.238629, baseline 0.238413, challenger 0.238424; residual β per +1.0 PP goal allowed/game +0.02089/+0.00327/−0.03178, sign flip), while on 99,766 box skater-game test rows (2,772 games) it was borderline for points (mean log-likelihood gain +0.00004547 [+0.00000300, +0.00008650], Holm p 0.0666; β +0.03781/+0.04702/+0.05093, IRR 1.0385/1.0481/1.0522) and positive and significant for SOG (+0.00006988 [+0.00004633, +0.00009238], Holm p 1.76e-8; β +0.01151/+0.02477/+0.02772, IRR 1.0116/1.0251/1.0281); 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
