# Round 559 report — full-season multi-season walk-forward test of NBA opponent defensive-matchup context on closing no-vig main-line prop probabilities

**Date:** 2026-12-27 PT (work ~10:35–10:55 PT)
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) / Dec 16 standing order primary — full-season multi-season walk-forward factor test. CURRENT 9 remains OPEN / WAITING (no unioned historical-tier ledger exists in `data/` or `scripts/`). CURRENT 10 remains OPEN / WAITING (no eligible live-clock capture; the Nov 29 holdout check stays WAITING with 0 held-out OOS). P1 is locked BLOCKED and not picked; P2 DONE/BLOCKED; P3–P5 BLOCKED. No fresh never-scored settled real-Kalshi slice exists this round: round-559 outcome-free inventory at ~10:35 PT (549 quote-time-log snapshots, 17,776 valid YES ticker-sides >= 2026-12-18) found **0 unscored YES candidates on every settled PT date 2026-12-18..2026-12-26**; 2026-12-27 has 1,189 unscored YES candidates / 28 games (NBA 638, NFL 413, NHL 138) and 2026-12-28 has 21, all unplayed at 10:35 PT; `research/forward_tracker/results.jsonl` still ends `26DEC25`. All remaining OPEN Scout leads are not scoreable yet (#225 lacks an authenticated prequote main-spread source; #354/#355 and #233/#235/#236 need a prospectively frozen cohort; the copula-vs-joint-quote leads need a real joint/SGP quote panel not on disk; the round 540 `alt_dist-v1` NFL lead waits for a settled Dec 27+ slice). Off-box scoring per CoS-108 on Agent37 (1 shard, batch `bc47e9dce22b4ade9a1b5de221d45999`, cost $0.00042374).
**Pre-registration:** [PREREG.md](PREREG.md). **Status:** PARTIAL — all 3 looks null (CI crosses 0); **0 promotions, 0 production changes**.

## Strongest counterargument to this result (lead)

The comparator is the **closing no-vig bookmaker consensus**, not a Kalshi ask or any executable price. The baseline closing probability is already sharp; this test asks only whether a strictly-prior opponent defensive-matchup ratio corrects a residual calibration error in that closing probability. It does not measure any edge over a price you can actually take, and any positive result would still need a frozen test against real Kalshi asks on a fresh cohort. The panel is reused from rounds 533/536/541–548/552/556/557, and the two factors are heavily shrunk team-level EWMAs (halflife 15 games, 5 pseudo-games) that move only ±8–9% around 1.0. So even the small negative ΔBrier here is at best a weak calibration hint, not a tradable edge.

## What I tried

Genuinely new factors (Blaine focus list: player matchups) from `data/nba_factors/player_features.pkl` (built by `models/nba_situ/features.py`, strictly prior via `shift(1)` EWMA):
- `dvp_posg_match`: opponent's as-of allowed stat-per-minute to the player's **position group** divided by the league-average rate, matched to the target market (`player_points→pts`, `player_rebounds→reb`, `player_assists→ast`, `player_threes→tpm`).
- `dvp_arch_match`: same ratio for the player's **archetype** (`big`/`creator`/`shooter`/`slasher`/`unknown`), matched to the target market.

Data: all main-line half-integer rows of `fs_nba_base.parquet` (73,943 rows / 1,297 games; seasons 2023-24 24,712/423, 2024-25 25,256/439, 2025-26 23,975/435) left-joined on `(gid, pid)` to `player_features.pkl` (100% coverage, 0 NaNs for both factors). Baseline logistic `y ~ 1 + logit(nv_over) + line`; challenger adds training-standardized factor(s); MLE per fold on training seasons only:
- Fold 1: train 2023-24 → test 2024-25 (25,256 rows / 439 games).
- Fold 2: train 2023-24 + 2024-25 → test 2025-26 (23,975 rows / 435 games).
- Pooled test: **49,231 rows / 874 games**. Baseline Brier **0.244839**, log-loss **0.682634**, hit 0.477240 vs mean p 0.474199.

3 pre-registered looks (`nba_defense_matchup_fs_wf_2023_2026`, 0 prior looks; capacity check 0 existing / 3 planned / 3 remaining):

- **Look 1 `look1_dvp_posg`** — ΔBrier **−0.00004231** [−0.00008952, +0.00000645], raw p 0.0900, Holm p 0.2699; Brier chal 0.244797 vs base 0.244839; ΔLL −0.0000880 [−0.000185, +0.000012]; folds −0.0000352 / −0.0000498; training slopes +0.0225 / +0.0237. CI crosses 0 → null.
- **Look 2 `look2_dvp_arch`** — ΔBrier **−0.00003927** [−0.00012238, +0.00004514], raw p 0.3838, Holm p 0.7416; Brier chal 0.244800; ΔLL −0.000081 [−0.000256, +0.000090]; folds −0.0000493 / −0.0000287; training slopes +0.0505 / +0.0425. CI crosses 0 → null.
- **Look 3 `look3_both`** — ΔBrier **−0.00003877** [−0.00012450, +0.00004478], raw p 0.3708, Holm p 0.7416; Brier chal 0.244800; ΔLL −0.000080 [−0.000245, +0.000086]; folds −0.0000472 / −0.0000299; training slopes z_posg −0.0032 / +0.0009, z_arch +0.0521 / +0.0420. CI crosses 0 → null.

No look meets the pre-registered shape criterion (CI excludes 0, Holm p < 0.05, same fold sign, negative ΔBrier). All 6 fits converged (0 clipped fits; max |grad| 2.79e-12).

Descriptive (not registered looks): `dvp_posg_match` terciles low/mid/high hit over **0.470692 / 0.476449 / 0.484581** vs mean raw 0.492877 / 0.494159 / 0.491832 (mean base 0.474593 / 0.474641 / 0.473363); `dvp_arch_match` terciles low/mid/high hit **0.470936 / 0.473947 / 0.486837** vs mean raw 0.491566 / 0.495014 / 0.492288 (mean base 0.473221 / 0.475560 / 0.473817). Both show a mild upward realized-over gradient with softer matchup, but the raw closing probability sits above realized in every tercile, so the signal is mostly already in the closing line.

## Counts and verification

- **49,231 exposed bookmaker-close-proxy test rows / 874 games** across 2 chronological folds.
- 72/72 verification checks PASS (`verify_round559.py`, `verification.json`): panel/test counts, fold sizes, factor medians, Brier/log-loss arithmetic from saved predictions, Holm recomputation, fold-sign flags, leakage/NaN guards, recorded training coefficients.
- 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions.
- Nothing promoted; production left unchanged.

## What to do next

1. Wait for the first settled Dec 27+ PT real-Kalshi slice and score the frozen `alt_dist-v1` NFL serve prospectively; do not rescore this sample.
2. Any future defensive-matchup test should use real Kalshi asks on a prospectively frozen cohort, or a less-shrunk player-level matchup measure (e.g. opponent defender tracking / matchup assignments) rather than team-level position/archetype EWMAs.
3. CURRENT 9 / CURRENT 10 remain OPEN / WAITING.

## Confidence

- **High** in counts, fold definitions, factor definitions/ranges, fitting convergence, Brier/log-loss arithmetic and verification (72/72 pass).
- **Moderate** in the slice-specific null claim that position-group and archetype opponent defensive-matchup ratios do not improve closing no-vig NBA prop calibration (49,231 test rows / 874 games across 2 chronological folds; 3 looks null, all slightly negative but CIs cross 0).
- **Low** in any general or tradable-edge claim — bookmaker-close proxy, reused exposed panel, team-level shrunk factors, 0 real-Kalshi asks, 0 held-out OOS, 0 promotions.

Files: [PREREG.md](PREREG.md), [extract_559.py](extract_559.py), [extract_meta.json](extract_meta.json), [nba_defense_matchup_panel.csv](nba_defense_matchup_panel.csv), [score_round559_worker.py](score_round559_worker.py), [agent37_plan.log](agent37_plan.log), [agent37_submit.log](agent37_submit.log), [agent37_run/000/output/result.json](agent37_run/000/output/result.json), [merge_round559.py](merge_round559.py), [result.json](result.json), [verify_round559.py](verify_round559.py), [verification.json](verification.json), [inventory.py](inventory.py), [inventory.log](inventory.log), [inventory.json](inventory.json).

VERDICT_SUMMARY: PARTIAL with 3 pre-registered full-season multi-season walk-forward looks of NBA opponent defensive-matchup context (`dvp_posg_match`, `dvp_arch_match`) added to a closing no-vig main-line logit baseline on 49,231 exposed bookmaker-close-proxy test rows / 874 games (panel 73,943 rows / 1,297 games; folds 2023-24→2024-25 and 2023-24..24-25→2025-26; baseline Brier 0.244839, LL 0.682634, hit 0.477240 vs mean p 0.474199) — all null, 0 promotions — look 1 `dvp_posg_match` ΔBrier −0.00004231 [−0.00008952, +0.00000645] (raw p 0.0900, Holm p 0.2699; folds −0.0000352/−0.0000498; training slopes +0.0225/+0.0237), look 2 `dvp_arch_match` ΔBrier −0.00003927 [−0.00012238, +0.00004514] (raw p 0.3838, Holm p 0.7416; folds −0.0000493/−0.0000287; slopes +0.0505/+0.0425), look 3 both ΔBrier −0.00003877 [−0.00012450, +0.00004478] (raw p 0.3708, Holm p 0.7416; folds −0.0000472/−0.0000299), no look meets the pre-registered shape criterion, 0 clipped fits and max |grad| 2.79e-12, descriptive dvp_posg terciles mild upward hit gradient (0.470692/0.476449/0.484581 vs mean raw ~0.4918–0.4942) and dvp_arch terciles (0.470936/0.473947/0.486837 vs raw ~0.4916–0.4950) with raw above realized in every tercile, 72/72 verification checks PASS, 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price, the panel is reused, and the factors are heavily shrunk team-level EWMAs — a null calibration fact, not an edge); confidence: high in counts, fit arithmetic and verification, moderate in the slice-specific null claim, low in any general or tradable-edge claim.
