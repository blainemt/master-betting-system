# Round 560 report — full-season multi-season walk-forward test of NBA coaching-rest / rotation-tendency context on closing no-vig main-line prop probabilities

**Date:** 2026-12-27 PT (work ~11:28–12:00 PT)
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) / Dec 16 standing order primary — full-season multi-season walk-forward factor test. CURRENT 9 remains OPEN / WAITING (no unioned historical-tier ledger exists in `data/` or `scripts/`). CURRENT 10 remains OPEN / WAITING (no eligible live-clock capture; the Nov 29 holdout check stays WAITING with 0 held-out OOS). P1 is locked BLOCKED and not picked; P2 DONE/BLOCKED; P3–P5 BLOCKED. No fresh never-scored settled real-Kalshi slice exists this round: round-560 outcome-free inventory at 11:28 PT (551 quote-time-log snapshots, 35,715 valid YES ticker-sides >= 2026-12-18) found **0 unscored YES candidates on every settled PT date 2026-12-18..2026-12-26**; 2026-12-27 has 2,651 valid YES, 1,413 already scored, 1,238 unscored / 28 games (NBA 670, NFL 413, NHL 155), all unplayed at 11:28 PT; 2026-12-28 has 21 unscored / 1 game; `research/forward_tracker/results.jsonl` still ends `26DEC25` and chalk settlements end `26DEC26`. All remaining OPEN Scout leads are not scoreable yet (#225 lacks an authenticated prequote main-spread source; #354/#355 and #233/#235/#236 need a prospectively frozen cohort; the copula-vs-joint-quote leads need a real joint/SGP quote panel not on disk; the round 540 `alt_dist-v1` NFL lead waits for a settled Dec 27+ slice). Off-box scoring per CoS-108 on Agent37 (1 shard, batch `308cebb682404f0780793dab438a3130`, cost $0.00042374).
**Pre-registration:** [PREREG.md](PREREG.md). **Status:** PARTIAL — all 3 looks null (CI crosses 0); **0 promotions, 0 production changes**.

## Strongest counterargument to this result (lead)

The comparator is the **closing no-vig bookmaker consensus**, not a Kalshi ask or any executable price. The baseline closing probability is already sharp; this test asks only whether a strictly-prior team coaching-rest / rotation-depth tendency corrects a residual calibration error in that closing probability. It does not measure any edge over a price you can actually take, and any positive result would still need a frozen test against real Kalshi asks on a fresh cohort. The panel is reused from rounds 533/536/541–548/552/556–559, and both factors are heavily shrunk team-level EWMAs (conditional pseudo-count 8; halflife 15) that barely vary game to game within a season. The same two columns were also part of the research/nba_factors NS1 combined-model screen (Dec 15 2026, 0 survivors out of 38 tests), so the negative prior was visible in advance. A null here does **not** mean coach rest behavior is irrelevant; it means these two team-level prior summaries do not correct the residual calibration of the closing main-line prop probability on these seasons. Still a null calibration fact, not an edge.

## What I tried

Genuinely new test factors (Blaine focus list: coaching tendencies — pace, blowout rest, late-game fouling; queue lead from round 556 to reopen the blowout-rest hypothesis with actual coach rest decisions) from `data/nba_factors/player_features.pkl` (built by `models/nba_situ/features.py`, strictly prior via `shift(1)` EWMA and prior-date cumulative means):
- `t_pull_when_leading`: team's prior conditional-trait difference `t_q4_close_starter_min − t_q4_lead_starter_min` — starting-five combined minutes in games entering Q4 within ±6 points minus the same in games entering Q4 up ≥ 12, shrunk to league mean with pseudo-count 8. High = coach sits starters early in big leads.
- `t_bench_share`: team's prior EWMA (halflife 15 games, shrink k = 5) of bench minutes / team minutes — rotation depth.

Data: all main-line half-integer rows of `fs_nba_base.parquet` (73,943 rows / 1,297 games; seasons 2023-24 24,712/423, 2024-25 25,256/439, 2025-26 23,975/435) left-joined on `(gid, pid)` to `player_features.pkl` (100% coverage, 0 NaNs for both factors). Baseline logistic `y ~ 1 + logit(nv_over) + line`; challenger adds training-standardized factor(s); MLE per fold on training seasons only:
- Fold 1: train 2023-24 → test 2024-25 (25,256 rows / 439 games).
- Fold 2: train 2023-24 + 2024-25 → test 2025-26 (23,975 rows / 435 games).
- Pooled test: **49,231 rows / 874 games**. Baseline Brier **0.244839**, log-loss **0.682634**, hit 0.477240 vs mean p 0.474199.

3 pre-registered looks (`nba_coach_rest_rotation_fs_wf_2023_2026`, 0 prior looks; capacity check 0 existing / 3 planned / 3 remaining):

- **Look 1 `look1_pull_lead`** — ΔBrier **+0.00000920** [−0.00003444, +0.00005421], raw p 0.6907, Holm p 1.000; Brier chal 0.244848 vs base 0.244839; ΔLL +0.0000191 [−0.0000718, +0.0001099]; folds +0.00001692 / +0.00000106; training slopes +0.0202 / +0.0128. CI crosses 0 → null.
- **Look 2 `look2_bench_share`** — ΔBrier **+0.00000631** [−0.00000627, +0.00001923], raw p 0.3178, Holm p 0.9535; Brier chal 0.244845; ΔLL +0.0000125 [−0.0000120, +0.0000404]; folds +0.00001336 / −0.00000111 (opposite signs); training slopes −0.00637 / +0.00343. CI crosses 0 → null.
- **Look 3 `look3_both`** — ΔBrier **+0.00000341** [−0.00004533, +0.00005200], raw p 0.8826, Holm p 1.000; Brier chal 0.244843; ΔLL +0.0000078 [−0.0000903, +0.0001073]; folds +0.00000800 / −0.00000142 (opposite signs); training slopes z_pull +0.0236 / +0.0193, z_bench +0.00631 / +0.01313. CI crosses 0 → null.

No look meets the pre-registered shape criterion (CI excludes 0, Holm p < 0.05, same fold sign, negative ΔBrier). All 6 challenger fits (and 2 baseline fits) converged (0 clipped fits; max |grad| 8.77e-13; 5 iterations each).

Descriptive (not registered looks): `t_pull_when_leading` terciles low/mid/high hit over **0.473930 / 0.480556 / 0.477267** vs mean raw 0.493273 / 0.492097 / 0.493492 (mean base 0.474798 / 0.473344 / 0.474449); `t_bench_share` terciles low/mid/high hit **0.473447 / 0.482536 / 0.475741** vs mean raw 0.492665 / 0.493184 / 0.493020 (mean base 0.473383 / 0.474371 / 0.474844). Neither shows a monotone realized-over gradient, and the raw closing probability sits above realized in every tercile.

## Counts and verification

- **49,231 exposed bookmaker-close-proxy test rows / 874 games** across 2 chronological folds.
- 84/84 verification checks PASS (`verify_round560.py`, `verification.json`): panel/test counts, fold sizes, factor medians, Brier/log-loss arithmetic from saved predictions, Holm recomputation, fold-sign flags, leakage/NaN guards, recorded training coefficients, 3 ledger rows registered.
- 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions.
- Nothing promoted; production left unchanged.

## What to do next

1. Wait for the first settled Dec 27+ PT real-Kalshi slice and score the frozen `alt_dist-v1` NFL serve prospectively; do not rescore this sample.
2. Any future coach-rest / rotation test should use a real pregame injury/rotation report or a less-shrunk team-quarter rotation measure (per-quarter starter minutes) instead of a heavily shrunk season-long EWMA, and score against real Kalshi asks on a prospectively frozen cohort.
3. CURRENT 9 / CURRENT 10 remain OPEN / WAITING.

## Confidence

- **High** in counts, fold definitions, factor definitions/ranges, fitting convergence, Brier/log-loss arithmetic and verification (84/84 pass).
- **Moderate** in the slice-specific null claim that team-level pull-when-leading tendency and bench minute share do not improve closing no-vig NBA prop calibration (49,231 test rows / 874 games across 2 chronological folds; 3 looks null, all tiny positive ΔBrier with CIs crossing 0).
- **Low** in any general or tradable-edge claim — bookmaker-close proxy, reused exposed panel, heavily shrunk team-level factors, 0 real-Kalshi asks, 0 held-out OOS, 0 promotions.

Files: [PREREG.md](PREREG.md), [extract_560.py](extract_560.py), [extract_meta.json](extract_meta.json), [nba_coach_rest_panel.csv](nba_coach_rest_panel.csv), [score_round560_worker.py](score_round560_worker.py), [agent37_plan.log](agent37_plan.log), [agent37_submit.log](agent37_submit.log), [agent37_run/000/output/result.json](agent37_run/000/output/result.json), [merge_round560.py](merge_round560.py), [result.json](result.json), [verify_round560.py](verify_round560.py), [verification.json](verification.json), [inventory.py](inventory.py), [inventory.log](inventory.log), [inventory.json](inventory.json).

VERDICT_SUMMARY: PARTIAL with 3 pre-registered full-season multi-season walk-forward looks of NBA coaching-rest / rotation-tendency context (`t_pull_when_leading`, `t_bench_share`) added to a closing no-vig main-line logit baseline on 49,231 exposed bookmaker-close-proxy test rows / 874 games (folds 2023-24→2024-25 and 2023-24..24-25→2025-26; baseline Brier 0.244839, LL 0.682634, hit 0.477240 vs mean p 0.474199) — all null, 0 promotions — look 1 `t_pull_when_leading` ΔBrier +0.00000920 [−0.00003444, +0.00005421] (raw p 0.6907, Holm p 1.000; folds +0.00001692/+0.00000106; training slopes +0.0202/+0.0128), look 2 `t_bench_share` ΔBrier +0.00000631 [−0.00000627, +0.00001923] (raw p 0.3178, Holm p 0.9535; folds +0.00001336/−0.00000111; slopes −0.00637/+0.00343), look 3 both ΔBrier +0.00000341 [−0.00004533, +0.00005200] (raw p 0.8826, Holm p 1.000; folds opposite signs), no look meets the pre-registered shape criterion, 0 clipped fits and max |grad| 8.77e-13, descriptive terciles show no monotone hit gradient (t_pull_when_leading low/mid/high 0.473930/0.480556/0.477267; t_bench_share 0.473447/0.482536/0.475741) with raw closing probability above realized in every tercile, 84/84 verification checks PASS, 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price, the panel is reused, the factors are heavily shrunk team-level EWMAs, and the prior NS1 screen was negative — a null calibration fact, not an edge); confidence: high in counts, fit arithmetic and verification, moderate in the slice-specific null claim, low in any general or tradable-edge claim.
