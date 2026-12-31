# 00_FBQ-GB200-023-R3_ncaab_G_minu — G_minutes_rest (NCAAB) refill pass 3 report

**Lane:** GB200-023 / 00_FBQ-GB200-023-R3_ncaab_G_minu (refill pass 3; new 115-rule grid + red-team crosstabs)
**Sport:** NCAAB only (`cbb` in `real_distinct_legs.parquet`, `NCAAB` in `kalshi_legs_85_95.csv.gz` / `fs_parlay_legs.parquet`). No pooling.
**Date:** 2026-12-30 (America/Los_Angeles)
**Method:** Research-only. New rule grid (115 rules) disjoint from the 418 unique rule names in all prior 023 ledgers (original 126 + refill1 59 + refill2 59 + refill3 81 + refill4 93). Discovery: real (491 legs), kalshi (15,393), fs (2,806) in the 80-95% band; holdout: 813 legs over 2 ET dates (2026-12-28, 2026-12-29; 79 games, 297 subject-feature legs). BH q=0.10 within universe; Bonferroni (p*m<=0.05) recorded. Clustered by game and date. No bets/orders; no DB opened; holdout untouched for selection.

## Inputs read (read-only)

- `research/gb200_zero_miss/inputs/` derived extracts: `real_distinct_legs.parquet`, `fs_parlay_legs.parquet`, `kalshi_legs_85_95.csv.gz`, `live_states_preholdout.jsonl` (no `.db` opened).
- Prior GB200 lane reports and sweep ledgers in `research/gb200_zero_miss/lane_reports/` and `research/gb200_zero_miss/outputs/` (red-team context; no test repeated).
- Feature caches and prior 023 work files in `research/freebuff_runs/gb200_023_ncaab_minutes_rest_work/` (read-only reuse; no feature rebuild; new atoms derived from existing cached columns + `cache_team_games.parquet` games_last_4/games_last_6/prior_margin_avg).
- NCAAB holdout extract: `research/gb200_zero_miss/ncaab/holdout_priced_legs.parquet` (real Kalshi asks; ET game dates).

## Summary (measured)

- New variants tested: **115** distinct rules (0 collisions with prior 418); **345** variant-universe evaluations (115 x 3 discovery universes).
- BH q=0.10 within universe: real 0/115, kalshi 50/115, fs 0/115. Bonferroni: real 0, kalshi 11, fs 0. Fold-stable: real 26/115, kalshi 59/115, fs 60/115.
- Discovery baselines (hit vs mean price): real n=491 hit=0.8635 price=0.8903 edge=-2.67pp; kalshi n=15393 hit=0.8806 price=0.8992 edge=-1.86pp; fs n=2806 hit=0.8610 price=0.8767 edge=-1.57pp.
- Frozen candidate pool: **42** (all from kalshi; criteria n>=100, dates>=5, games>=30, BH q<=0.10, fold-stable, |edge|>=1pp). **0/42 had positive discovery edge** — every frozen candidate is a negative-edge (overpriced YES) signal, not a buy rule.
- Holdout baseline: n=813 hit=0.8733 price=0.8799 edge=-0.66pp. Candidate verdicts: 19 CONFIRMED (negative-edge replication), 15 NOT CONFIRMED (sign flip or |edge|<0.5pp), 8 INCONCLUSIVE (holdout n<30 or no rows).
- **No positive-edge NCAAB 80-95% rule was found or confirmed in this pass.** The lane's replicated signals remain avoid/fade subsets (schedule congestion, role concentration/gaps, volatility, line-vs-model gaps, no-b2b subsets).
- **CoS-064 guardrails:** no synthetic zero-vig (`fair==ask`) rows used for any ROI/EDGE claim (fs rows are real-vig, `fair<ask` fraction=1.000; fs is supporting only); all ET slate-date joins used pre-joined ET `slate_date`/`gd` values (no raw UTC `[:10]` slicing); no maker-priced ROI/EDGE claim was made, so the maker adverse-selection sim was not required.

## Candidate filters (sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict)

| Sport | Rule | Disc n | Disc hit | Disc price | Fold stability | Hold n | Hold hit | Hold price | Verdict |
|---|---:|---:|---:|---:|---|---|---|---|---|
| NCAAB | sum games_last_7 >= 5 | 5235 | 0.8791 | 0.8992 | 3/3 same sign, fold-stable | 0 | NA | NA | INCONCLUSIVE |
| NCAAB | sum games_last_4 >= 3 | 9254 | 0.8806 | 0.8995 | 3/3 same sign, fold-stable | 21 | 0.9048 | 0.8852 | INCONCLUSIVE |
| NCAAB | min team games_last_14 >= 4 | 7545 | 0.8832 | 0.8990 | 3/3 same sign, fold-stable | 48 | 0.7708 | 0.8792 | CONFIRMED |
| NCAAB | home games_last_4 >= 2 | 6478 | 0.8867 | 0.8996 | 3/3 same sign, fold-stable | 0 | NA | NA | INCONCLUSIVE |
| NCAAB | rest_diff_abs == 0 | 5382 | 0.8828 | 0.8987 | 3/3 same sign, fold-stable | 215 | 0.8419 | 0.8815 | CONFIRMED |
| NCAAB | rest_diff_abs == 1 | 4387 | 0.8860 | 0.8993 | 3/3 same sign, fold-stable | 199 | 0.8744 | 0.8812 | CONFIRMED |
| NCAAB | min team rest_days >= 3 | 10947 | 0.8823 | 0.8991 | 3/3 same sign, fold-stable | 792 | 0.8725 | 0.8797 | CONFIRMED |
| NCAAB | max team rest_days <= 5 | 10824 | 0.8843 | 0.8993 | 3/3 same sign, fold-stable | 0 | NA | NA | INCONCLUSIVE |
| NCAAB | subject games_last_4 <= 1 | 3747 | 0.8775 | 0.8971 | 3/3 same sign, fold-stable | 298 | 0.8691 | 0.8796 | CONFIRMED |
| NCAAB | subject games_last_6 == 2 | 4758 | 0.8829 | 0.8974 | 3/3 same sign, fold-stable | 0 | NA | NA | INCONCLUSIVE |
| NCAAB | sum starter shares l5 >= 1.35 | 5693 | 0.8820 | 0.8985 | 3/3 same sign, fold-stable | 280 | 0.9143 | 0.8807 | NOT CONFIRMED |
| NCAAB | sum starter shares l5 <= 1.20 | 1889 | 0.8761 | 0.8993 | 3/3 same sign, fold-stable | 72 | 0.8056 | 0.8746 | CONFIRMED |
| NCAAB | sum top3 shares l5 <= 1.00 | 13680 | 0.8819 | 0.8994 | 3/3 same sign, fold-stable | 755 | 0.8755 | 0.8810 | CONFIRMED |
| NCAAB | fav top1 share l5 in [0.15,0.18) | 11262 | 0.8823 | 0.8994 | 3/3 same sign, fold-stable | 637 | 0.8823 | 0.8794 | NOT CONFIRMED |
| NCAAB | dog top1 share l5 in [0.15,0.18) | 10602 | 0.8860 | 0.8993 | 3/3 same sign, fold-stable | 609 | 0.8752 | 0.8811 | CONFIRMED |
| NCAAB | fav/dog HHI gap >= 0.02 | 3026 | 0.8721 | 0.8988 | 3/3 same sign, fold-stable | 186 | 0.8602 | 0.8789 | CONFIRMED |
| NCAAB | HHI sum l5 <= 0.22 | 1156 | 0.8694 | 0.8996 | 3/3 same sign, fold-stable | 26 | 0.7308 | 0.8735 | INCONCLUSIVE |
| NCAAB | avg HHI l5 in [0.115,0.13) | 8722 | 0.8826 | 0.8995 | 3/3 same sign, fold-stable | 515 | 0.8796 | 0.8822 | NOT CONFIRMED |
| NCAAB | max team starter-share volatility l5 >= 0.08 | 10724 | 0.8845 | 0.8994 | 3/3 same sign, fold-stable | 590 | 0.8729 | 0.8809 | CONFIRMED |
| NCAAB | min team starter-share volatility l5 <= 0.03 | 1330 | 0.8647 | 0.8988 | 3/3 same sign, fold-stable | 53 | 0.9434 | 0.8811 | NOT CONFIRMED |
| NCAAB | avg continuity >= 0.90 | 9247 | 0.8813 | 0.8990 | 3/3 same sign, fold-stable | 572 | 0.8829 | 0.8810 | NOT CONFIRMED |
| NCAAB | avg continuity <= 0.80 | 3742 | 0.8773 | 0.8999 | 3/3 same sign, fold-stable | 23 | 0.8261 | 0.8678 | INCONCLUSIVE |
| NCAAB | continuity gap fav-dog >= 0.05 | 4516 | 0.8815 | 0.8997 | 3/3 same sign, fold-stable | 295 | 0.8610 | 0.8794 | CONFIRMED |
| NCAAB | continuity gap dog-fav >= 0.05 | 3842 | 0.8769 | 0.8993 | 3/3 same sign, fold-stable | 202 | 0.8812 | 0.8802 | NOT CONFIRMED |
| NCAAB | dog depth l5 in [9,11) | 8396 | 0.8811 | 0.8990 | 3/3 same sign, fold-stable | 459 | 0.8606 | 0.8818 | CONFIRMED |
| NCAAB | avg depth l5 in [10,12) | 10340 | 0.8833 | 0.8995 | 3/3 same sign, fold-stable | 627 | 0.8820 | 0.8812 | NOT CONFIRMED |
| NCAAB | fav top3 share l5 in [0.45,0.55) | 9093 | 0.8781 | 0.8992 | 3/3 same sign, fold-stable | 475 | 0.8695 | 0.8788 | CONFIRMED |
| NCAAB | dog top3 share l5 in [0.45,0.55) | 9925 | 0.8819 | 0.8991 | 3/3 same sign, fold-stable | 525 | 0.8914 | 0.8821 | NOT CONFIRMED |
| NCAAB | fav prior win pct + dog prior win pct <= 0.80 | 1794 | 0.8645 | 0.8994 | 3/3 same sign, fold-stable | 152 | 0.8750 | 0.8751 | NOT CONFIRMED |
| NCAAB | fav prior total l10 + dog prior total l10 >= 300 | 7133 | 0.8835 | 0.8989 | 3/3 same sign, fold-stable | 353 | 0.8442 | 0.8792 | CONFIRMED |
| NCAAB | fav prior win pct in [0.40,0.60) | 7499 | 0.8828 | 0.8991 | 3/3 same sign, fold-stable | 425 | 0.8871 | 0.8800 | NOT CONFIRMED |
| NCAAB | fav prior margin l10 in [-4,4) | 4182 | 0.8723 | 0.8984 | 3/3 same sign, fold-stable | 115 | 0.8870 | 0.8770 | NOT CONFIRMED |
| NCAAB | dog prior margin l10 in [-4,4) | 6099 | 0.8831 | 0.8990 | 3/3 same sign, fold-stable | 293 | 0.9078 | 0.8833 | NOT CONFIRMED |
| NCAAB | subject prior total l10 >= 150 | 3236 | 0.8761 | 0.8976 | 3/3 same sign, fold-stable | 132 | 0.8561 | 0.8786 | CONFIRMED |
| NCAAB | expected_total in [140,150) | 6663 | 0.8814 | 0.8997 | 3/3 same sign, fold-stable | 330 | 0.8909 | 0.8812 | NOT CONFIRMED |
| NCAAB | expected_margin_fav <= 5 & rest_diff_abs >= 2 | 1425 | 0.8758 | 0.8992 | 3/3 same sign, fold-stable | 80 | 0.8375 | 0.8822 | INCONCLUSIVE |
| NCAAB | expected_margin_fav <= 5 & avg depth l5 <= 10 | 1736 | 0.8618 | 0.8988 | 3/3 same sign, fold-stable | 49 | 0.8980 | 0.8794 | NOT CONFIRMED |
| NCAAB | price 0.82-0.88 & no team b2b | 3654 | 0.8352 | 0.8602 | 3/3 same sign, fold-stable | 260 | 0.8346 | 0.8467 | CONFIRMED |
| NCAAB | total leg & expected_margin_fav <= 3 | 2011 | 0.8702 | 0.9003 | 3/3 same sign, fold-stable | 65 | 0.7538 | 0.8782 | CONFIRMED |
| NCAAB | total leg & sum games_last_14 >= 8 | 4683 | 0.8849 | 0.9003 | 3/3 same sign, fold-stable | 34 | 0.7353 | 0.8794 | CONFIRMED |
| NCAAB | side == no & no team b2b | 8604 | 0.8808 | 0.8985 | 3/3 same sign, fold-stable | 414 | 0.8599 | 0.8783 | CONFIRMED |
| NCAAB | side == yes & no team three-in-four | 5982 | 0.8801 | 0.9003 | 3/3 same sign, fold-stable | 389 | 0.8895 | 0.8812 | NOT CONFIRMED |

Verdict semantics: CONFIRMED = discovery direction replicated on holdout (|holdout edge| >= 0.5pp and same sign); NOT CONFIRMED = sign flip or |holdout edge| < 0.5pp; INCONCLUSIVE = holdout n < 30 or n_dates < 2.

## Red-team notes

- New confirmed negative-edge (avoid/fade) subsets on holdout: `sum starter shares l5 <= 1.20` (-2.31pp disc -> -6.90pp hold, n=72), `total leg & expected_margin_fav <= 3` (-3.01pp -> -12.43pp, n=65), `total leg & sum games_last_14 >= 8` (-1.54pp -> -14.41pp, n=34), `min team games_last_14 >= 4` (-1.57pp -> -10.83pp, n=48), `fav/dog HHI gap >= 0.02` (-2.67pp -> -1.87pp, n=186), `fav prior total l10 + dog prior total l10 >= 300` (-1.54pp -> -3.50pp, n=353), `continuity gap fav-dog >= 0.05` (-1.81pp -> -1.84pp, n=295), `subject prior total l10 >= 150` (-2.16pp -> -2.25pp, n=132), `dog depth l5 in [9,11)` (-1.79pp -> -2.12pp, n=459), `side == no & no team b2b` (-1.78pp -> -1.84pp, n=414), `price 0.82-0.88 & no team b2b` (-2.50pp -> -1.21pp, n=260), `rest_diff_abs == 0` (-1.59pp -> -3.96pp, n=215).
- Holdout sign flips (NOT CONFIRMED, thin slices): `sum starter shares l5 >= 1.35` (-1.66pp -> +3.36pp, n=280), `min team starter-share volatility l5 <= 0.03` (-3.41pp -> +6.23pp, n=53), `dog prior margin l10 in [-4,4)` (-1.59pp -> +2.45pp, n=293), `expected_margin_fav <= 5 & avg depth l5 <= 10` (-3.71pp -> +1.86pp, n=49), `side == yes & no team three-in-four` (-2.02pp -> +0.82pp, n=389).
- Positive-edge discovery leads (n>=100, kalshi) were few and failed BH/clustering: `price 0.88-0.92 & any team three-in-four` n=133 hit=0.9098 price=0.8944 edge=+1.53pp p_cons=0.682 BH=False fold-stable=True (not frozen; holdout not scored as candidate); `fav prior total l10 + dog prior total l10 <= 270` n=353 edge=+1.03pp p_cons=0.653 BH=False fold-stable=False. Only 2 of 115 kalshi rules with n>=100 had positive discovery edge.
- Red-team crosstab of aggregate schedule/role atoms: kalshi `sum games_last_14 >= 9` is -1.34pp (n=3954) and holdout n=11 (+12.4pp, too thin); `HHI sum >= 0.27` is -3.32pp on kalshi (n=1811) and +1.82pp on holdout (n=38); `expected_margin >= 15` is -1.39pp on kalshi and +1.54pp on holdout (n=329); `expected_margin <= 5` is -2.69pp on kalshi and -3.44pp on holdout (n=178) — consistent fade direction for close games.
- Holdout is thin (2 ET dates, 79 games, 297 subject-matched legs; post-Christmas break: all 79 games have max team rest >=6 days, so rest-difference rules have limited discriminating power — rest_diff_abs==0 has 215 rows but is not a special break pattern). All holdout verdicts are direction-only and single-slate noise can flip small slices.

## Artifacts

- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R3_ncaab_G_minu_work/refill5_variants.py`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R3_ncaab_G_minu_work/refill5_ledger.csv`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R3_ncaab_G_minu_work/refill5_ledger.jsonl`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R3_ncaab_G_minu_work/frozen_candidates.json`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R3_ncaab_G_minu_work/refill5_candidates.csv`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R3_ncaab_G_minu_work/refill5_holdout.csv`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R3_ncaab_G_minu_work/refill5_redteam_crosstabs.csv`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R3_ncaab_G_minu_work/refill5_summary.json`

## Variant count

- New distinct rules tested: **115**.
- Total variant-universe evaluations: **345** (115 rules x real/kalshi/fs discovery universes).
- Cumulative GB200-023 unique rule names after this pass: **533** (418 prior + 115 new; 0 collisions).

## Bottom line

115 new NCAAB minutes/role/rest/blowout rules were tested (variant count: 115 rules; 345 rule-universe evaluations) with zero collisions against prior 023 ledgers. Discovery overpricing persists (real -2.67pp, kalshi -1.86pp, fs -1.57pp) and holdout baseline is -0.66pp; all 42 frozen candidates are negative-edge. No positive-edge buy rule was confirmed. The confirmed signals are fade/skip subsets (congested schedule, low starter-share sum, HHI/model gaps, mid-size expected margin, line-vs-model gaps, close-game total legs, no-b2b subsets). The holdout is thin (2 dates, 79 games), so every holdout verdict is direction-only.
