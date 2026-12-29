# Round 511 — full-season multi-season walk-forward test of NHL team prior-10-game PDO mean reversion on skater points/SOG props

**Strongest counterargument (lead):** the apparent box-score signal is not an edge against real Kalshi prices. Historical contract prices here are vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks, and the box-score improvement is measured against a deliberately simple baseline (prior player rate × prior TOI with one global intercept), so the negative PDO coefficient can reflect ordinary regression of team scoring and prior player rates to the mean that the closing market already prices. The contract check confirms this: adding PDO to a calibrated market-logit model **worsens** pooled Brier by +0.0000665 (95% CI crosses 0, Holm p 0.682) and the fitted residual PDO coefficient is positive in all three folds (opposite the mean-reversion direction). PDO is also not a brand-new variable: it was one covariate among dozens in a few exposed Dec-2026 research GBDT feature lists (`fbq178`, `fbq205`, `fbq207`, `fbq149`, `fbq021`, `ppa004`) and in the team game-line study (`research/nhl_factors` G17/G18/G19/G26; `models/nhl_situ`), though it is absent from `engine/` production code and from the full-season prop study feature lists. The 2026-27 folds are early-season only (contracts through Oct 7-20; box rows through Oct 20) because the packaged `pdo10` is missing on box-only 2026-27 rows. Confidence is **moderate**: high in the arithmetic/counts, lower in any general claim because prices are bookmaker proxies and the factor family has prior research exposure.

## What was tried

Queue assignment in [PREREG.md](PREREG.md): no OPEN `## CURRENT` item was scoreable with new data (CURRENT 9 waits on the unioned ledger; CURRENT 10 waits on a live-clock capture; CURRENT 13 is under CURRENT 16's no-new-final gate; the rest of CURRENT/P1-P6 are DONE or BLOCKED; P1 is locked BLOCKED and was not picked). The Nov 29 holdout adds **0 qualifying held-out OOS comparisons**. Round 450 CBB capture was not reopened.

The 2026-12-22 PT HARD RULE forbids re-scoring already-exposed Dec 2-17 slices with >20% leg overlap or zero newly settled dates. There are **no new settled real-Kalshi tickers** since round 510: `research/forward_tracker/results.jsonl` still has **28,182 unique settled tickers** and the post-Dec-18 dedup pre-tip slice is still **5,239 legs** (Dec 19/21/22), identical to round 510's scored cohort. Rescoring it would have 0 newly settled dates and 100% leg overlap with round 510. I therefore took the queue's explicitly allowed alternative and top priority (a): a fresh full-season multi-season walk-forward test, on data not scored on this factor.

**Factor:** own-team prior-10-game PDO (`pdo10`: team shooting% + save% over the prior up-to-10 games, minimum 5 prior games, minus 1.000; 1 unit = 1 percentage point PDO in the model). Hypothesis: high prior team PDO mean-reverts, so next-game skater points (and possibly SOG) fall below what the closing market implies; low PDO rises. `research/library/FACTORS_NHL_EFFECTS.md` lists PDO regression as "Unknown; no isolated price test verified"; `fs_nhl_eval.py`/`fs_gbdt_nhl.py` full-season prop models did not include pdo10.

Data (read-only parquet): `research/freebuff_runs/fs_nhl_contracts_features.parquet` and `research/freebuff_runs/fs_nhl_dataset.parquet`. `pdo10` is defined PRIOR in `research/nhl_factors/FEATURES.md`; independent reconstruction from team box totals over prior team games matched the packaged column on **8,003 team-games** (corr **0.99535**, mean abs diff 0.001992, max 0.01476). No leakage is introduced by the reconstruction check.

**Fixed folds (strictly chronological):** train 2023-24 → test 2024-25; train 2023-24..2024-25 → test 2025-26; train 2023-24..2025-26 → test 2026-27 rows with the prior feature available. No test-season outcome entered any fit, sign, or threshold.

- Contract panel: **14,043 usable contract rows / 381 games**; test rows **10,275 rows / 284 games** (2024-25: 3,035/96; 2025-26: 3,093/92; 2026-27: 4,147/96, dates 2026-10-07..2026-10-20). Markets: player_points 5,317 test rows; player_shots_on_goal 4,958 test rows.
- Box-score panel: **143,770 usable skater-games**; test rows **99,604 skater-games / 2,767 games** (2024-25: 47,045/1,307; 2025-26: 47,231/1,312; 2026-27: 5,328/148, through 2026-10-20). The remaining 14,292 box-only 2026-27 rows lack `pdo10` and were excluded.

Models were pre-registered: contracts — baseline logistic `y ~ 1 + logit(market_p) + is_sog`, challenger adds `100*pdo10`; box — Poisson GLM with offset `log(rate60_prior * toi_prior / 60)`, baseline intercept, challenger adds `100*pdo10`. Three looks were pre-registered under sample `nhl_pdo10_skater_fs_wf_2023_2026` (contracts ΔBrier, box points Δloglik/row, box SOG Δloglik/row); capacity was checked before scoring (`existing 0, planned 3`), and all three were registered in `LOOK_LEDGER.jsonl` under round 511. Multiplicity: Holm across 3; 2,000-draw game-cluster bootstrap (seed 20261222).

## Results (all numbers from `result.json`; independently recomputed in `verify_round511.py`)

### 1. Contract panel vs bookmaker closing consensus (primary; NOT real Kalshi)

Pooled test rows **10,275 / 284 games** (2,000-draw game-cluster CI):

- Raw bookmaker `market_p` Brier **0.238629**; calibrated market-only baseline Brier **0.238391**; challenger + PDO Brier **0.238458**.
- **ΔBrier (challenger − baseline) = +0.0000665**, 95% CI **[−0.0000638, +0.0002118]**, bootstrap SE 0.0000699, normal p **0.341**, Holm p **0.682** (positive = challenger worse). Δlogloss also worse: **+0.0001393**.
- Per-fold ΔBrier: 2024-25 **−0.0000833** [−0.0002616, +0.0001088]; 2025-26 **+0.0003080** [−0.0001276, +0.0007117]; 2026-27 **−0.0000039** [−0.0000263, +0.0000191]. Mixed, all CIs cross 0.
- Fitted β(pdo_pp) per +1 pp PDO (log-odds on over): **+0.00488** (2024-25), **+0.01021** (2025-26), **+0.00078** (2026-27). All positive (momentum-like residual, opposite the pre-registered mean-reversion sign) and the overall challenger is not better than baseline. Note the small positive residual is not evidence of an effect; its pooled ΔBrier CI includes 0.
- Descriptive by stat: points ΔBrier **+0.0000930** [−0.0000767, +0.0002898], n=5,317, p 0.314; SOG **+0.0000382** [−0.0001162, +0.0001938], n=4,958, p 0.632.
- Verdict: **no market edge and no mean-reversion edge vs the closing bookmaker market**; the calibrated market baseline is better than adding PDO.

### 2. Box-score panel (secondary; outcomes, no price)

Player points (`y_points`, n=**99,604** test rows / 2,767 games):

- Pooled mean per-row Poisson log-likelihood gain (challenger − baseline) = **+0.001132**, 95% CI **[+0.000700, +0.001555]**, bootstrap SE 0.000217, normal p **1.85e-7**, **Holm p 5.56e-7**.
- Coefficients β(pdo_pp) per +1 pp PDO, IRR: 2024-25 **−0.01921**, IRR **0.98097**; 2025-26 **−0.02023**, IRR **0.97998**; 2026-27 **−0.02147**, IRR **0.97876**. All three folds have the mean-reversion sign and similar magnitude (~−2% expected points per +1 pp prior team PDO; ~−6% per 1 SD PDO). Fold ΔLL/row: +0.000964 [0.000325, 0.001567], +0.001329 [0.000632, 0.001940], +0.000868 [−0.001269, +0.003042].

Player shots on goal (`y_sog`, n=**99,604** / 2,767 games):

- Pooled mean per-row log-likelihood gain = **−0.0000156**, 95% CI **[−0.0001094, +0.0000763]**, normal p **0.748**, Holm p **0.748**.
- Fold ΔLL/row: 2024-25 **−0.0000115**; 2025-26 **+0.0000085**; 2026-27 **−0.0002659** [−0.0005574, +0.0000267]; coefficients +0.00378/+0.00274/+0.00232 (IRR 1.002–1.004). No SOG effect.

## What this means

- Team prior-10-game PDO mean reversion is **real in box-score skater points** in this full-season multi-season walk-forward: negative coefficients in all three folds, pooled Holm p 5.56e-7, effect ~−2% expected points per +1 pp PDO. It is **not present in SOG** (null).
- That box-score signal **does not beat the closing bookmaker prop market** on this panel: pooled contract ΔBrier vs calibrated market is **+0.0000665** (CI [−0.0000638, +0.0002118], Holm p **0.682**), and the residual PDO coefficient has the wrong (positive) sign in all folds. Either the closing market already incorporates team finishing/save luck, or the simple box baseline overstates the actionable signal.
- **No production, policy, blend, or model was changed; 0 promotions.**
- Counts for this round: **0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores.** Historical full-season walk-forward rows scored: 10,275 contract-proxy rows (284 games) and 99,604 box skater-game rows (2,767 games) distributed across 3 chronological folds. No overlap with the Dec 2-17 chalk_capture or Dec 19-22 forward-tracker real-Kalshi cohorts.

## What to do next

1. Do **not** rerun PDO mean reversion on the bookmaker-consensus `fs_nhl_contracts_features` panel; this test closes that lead. Do not rescore the Dec 19-22 real-Kalshi slice (same 5,239 legs, 0 new settled dates).
2. If the box-score PDO signal is pursued, the only useful next step is a fresh **real-Kalshi ask** forward test on post-Dec-22, 2026 legs (new PT dates, zero overlap with rounds 494-510), with prior PDO recomputed for 2026-27 box rows (the packaged `pdo10` is missing on 14,292 box-only 2026-27 rows), and against a richer player-prop baseline than prior-rate×TOI (add team offense/pace/TOI trends). Until then, the market's closing bookmaker prices already absorb the effect and there is no promotional case.
3. Continue the round 510 next step: rerun the frozen zero-refit `engine/shadow_fixes.py` scoring once 5-7+ new PT dates settle after Dec 22; no shadow fix is promoted on current evidence.

Files: [PREREG.md](PREREG.md), [score_round511.py](score_round511.py), [result.json](result.json), [verify_round511.py](verify_round511.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nhl_pdo10_skater_fs_wf_2023_2026` (3 looks, round 511).

VERDICT_SUMMARY: PARTIAL with 3 new full-season walk-forward NHL prior-10-game PDO contrasts registered and 0 promotions; on 10,275 bookmaker-close prop-contract test rows (284 games) adding PDO to a calibrated market-logit baseline worsened pooled Brier by +0.0000665 [95% CI −0.0000638, +0.0002118], Holm p 0.682 (raw bookmaker Brier 0.238629, baseline 0.238391, challenger 0.238458; residual β positive in all 3 folds), while on 99,604 box skater-game test rows (2,767 games) PDO predicted next-game points (mean log-likelihood gain +0.001132 [+0.000700, +0.001555], Holm p 5.56e-7; β −0.0192/−0.0202/−0.0215 per +1 pp, IRR 0.979-0.981) and was null for SOG (−0.0000156 [−0.0001094, +0.0000763], Holm p 0.748); 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: moderate
