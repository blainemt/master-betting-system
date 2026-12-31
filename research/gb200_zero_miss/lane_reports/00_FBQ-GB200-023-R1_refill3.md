# 00_FBQ-GB200-023-R1_refill3 — G_minutes_rest (NCAAB) refill pass 3

**Lane:** GB200-023 / 00_FBQ-GB200-023-R1 (refill pass 3; new slices + red-team of prior refill2 candidates)
**Sport:** NCAAB only (`cbb` in `real_distinct_legs.parquet`, `NCAAB` in `kalshi_legs_85_95.csv.gz` / `fs_parlay_legs.parquet`). No pooling.
**Date:** 2026-12-30 (America/Los_Angeles)
**Method:** Research-only. New rule grid of 81 rules, collision-checked by name against the 244 unique rule names in all prior GB200-023 ledgers (original grid + refill1 + refill2); no collisions. Discovery universes: real (491 legs, is_holdout==0), kalshi (15,393), fs supporting (2,806) in the 80-95% ask/price band. Holdout: 813 legs over 2 ET dates (2026-12-28, 2026-12-29) and 79 games; scored once after freezing 13 candidates. No bets/orders; no DB opened; holdout untouched for selection.

## Inputs read (read-only)

- `research/gb200_zero_miss/inputs/` derived extracts: `real_distinct_legs.parquet`, `fs_parlay_legs.parquet`, `kalshi_legs_85_95.csv.gz` (no `.db` opened).
- Prior GB200-023 reports and ledgers in `research/gb200_zero_miss/lane_reports/` and prior refill work dirs (read for red-team context; no test repeated).
- Feature caches in `research/freebuff_runs/gb200_023_ncaab_minutes_rest_work/` (`cache_real_cbb`, `cache_kalshi_cbb`, `cache_fs_cbb`, `cache_games`, `cache_team_games`; read-only reuse, no feature rebuild).
- NCAAB holdout extract: `research/gb200_zero_miss/ncaab/holdout_priced_legs.parquet` (real Kalshi asks; ET `gd` slate dates). This pass also enriches holdout with subject-team features from `cache_team_games` (297 of 813 rows matched, SPREAD/GAME legs only) and derives `spread_line`/`total_line` from the ticker `line` field, so holdout can now score subject and line rules that prior passes could not.

## Summary (measured)

- New variants tested: **81** distinct rules; **243** variant-universe evaluations (81 x 3 discovery universes). Prior unique rule names checked: 244; collisions: none.
- BH q=0.10 within universe: real 0/81, kalshi 19/81, fs 0/81. Bonferroni (p*m<=0.05): real 0/81, kalshi 3/81, fs 0/81. Fold-stable: real 19/81, kalshi 34/81, fs 26/81.
- Discovery baselines (hit vs mean price): real n=491 hit=0.8635 price=0.8903 edge=-2.67pp; kalshi n=15393 hit=0.8806 price=0.8992 edge=-1.86pp; fs n=2806 hit=0.8610 price=0.8767 edge=-1.57pp.
- Holdout: n=813 (79 games, 2 ET dates) hit=0.8733 price=0.8799 edge=-0.66pp; subject-feature coverage 297 rows.
- Frozen candidates: **13** (all kalshi universe), verdicts: **6 CONFIRMED / 7 NOT CONFIRMED / 0 INCONCLUSIVE**. Positive-edge candidates: **0**. Every frozen candidate has negative discovery edge (hit below ask) — they are overpricing (avoid/fade) signals, not buy rules.
- **CoS-064 guardrails:** (1) fs rows are real-vig (`fair<ask` fraction = 1.000); fs is supporting only and no ROI/EDGE claim uses it; no synthetic zero-vig (`fair==ask`) claim made. (2) All joins use ET `slate_date`/`gd` already derived in the extracts; no raw UTC `[:10]` slicing. (3) No maker-priced ROI/EDGE claim was made, so the maker adverse-selection simulator was not required.

## Candidate filters (frozen on discovery, scored once on holdout)

| Sport | Rule | Disc n | Disc hit | Disc price | Fold stability | Hold n | Hold hit | Hold price | Verdict |
|---|---|---:|---:|---:|---|---:|---:|---:|---|
| NCAAB | dog prior margin l10 <= -8 | 3015 | 0.8700 | 0.8998 | 3/3 folds same sign | 305 | 0.8787 | 0.8781 | NOT CONFIRMED |
| NCAAB | min team prior margin l10 <= -8 | 3015 | 0.8700 | 0.8998 | 3/3 folds same sign | 305 | 0.8787 | 0.8781 | NOT CONFIRMED |
| NCAAB | away opponent rested more by >= 2 days | 2367 | 0.8728 | 0.9004 | 3/3 folds same sign | 158 | 0.8987 | 0.8828 | NOT CONFIRMED |
| NCAAB | subject rotation depth l5 >= 11 | 2133 | 0.8701 | 0.8976 | 3/3 folds same sign | 123 | 0.8130 | 0.8809 | CONFIRMED |
| NCAAB | home rotation depth l5 <= 9 | 1627 | 0.8629 | 0.8973 | 3/3 folds same sign | 45 | 0.9556 | 0.8798 | NOT CONFIRMED |
| NCAAB | away top1 minutes share l5 <= 0.15 | 1972 | 0.8747 | 0.8995 | 3/3 folds same sign | 80 | 0.8500 | 0.8764 | CONFIRMED |
| NCAAB | home top3 minutes share l5 >= 0.50 | 2688 | 0.8720 | 0.8986 | 3/3 folds same sign | 97 | 0.9175 | 0.8830 | NOT CONFIRMED |
| NCAAB | away top3 minutes share l5 <= 0.44 | 4427 | 0.8846 | 0.8994 | 3/3 folds same sign | 235 | 0.8851 | 0.8786 | NOT CONFIRMED |
| NCAAB | fav games_last_7 <= 1 | 1973 | 0.8606 | 0.8990 | 3/3 folds same sign | 668 | 0.8757 | 0.8804 | NOT CONFIRMED |
| NCAAB | either team >=2 games in last 7d | 14106 | 0.8837 | 0.8993 | 3/3 folds same sign | 167 | 0.8623 | 0.8786 | CONFIRMED |
| NCAAB | both teams >=4 games in last 14d | 7545 | 0.8832 | 0.8990 | 3/3 folds same sign | 48 | 0.7708 | 0.8792 | CONFIRMED |
| NCAAB | expected margin fav <= 3 | 3345 | 0.8777 | 0.8988 | 3/3 folds same sign | 94 | 0.7979 | 0.8807 | CONFIRMED |
| NCAAB | spread line exceeds expected blowout by >= 5 | 2847 | 0.8830 | 0.8987 | 3/3 folds same sign | 125 | 0.8560 | 0.8814 | CONFIRMED |

Verdict semantics: CONFIRMED = discovery direction replicated on holdout (|holdout edge| >= 0.5pp and same sign); NOT CONFIRMED = sign flip or |holdout edge| < 0.5pp; INCONCLUSIVE = holdout n < 30 or n_dates < 2. All 13 candidates are negative-edge in discovery, so CONFIRMED here means replicated overpricing (avoid / fade the YES side), not a buy edge.

## Multiple-testing ledger

- Local full ledger: `research/freebuff_runs/00_FBQ-GB200-023-R1_refill3_work/refill3_ledger.csv` and `refill3_ledger.jsonl` (243 rows: variant, universe, n, games, dates, hit, price, edge, fold edges, cluster p-values, BH q, Bonferroni flag).
- Per-universe BH q=0.10 pass counts: real 0/81, kalshi 19/81, fs 0/81. Bonferroni: real 0/81, kalshi 3/81, fs 0/81.
- Overall distinct new rules: 81; total variant-universe evaluations: 243; freeze-qualified candidates: 13.
- No positive-edge discovery rule passed BH q=0.10 in any universe.

## Red-team signals and cross-tabs

Earlier `with three-in-four` signal (prior refill: kalshi n=347, hit 90.78%, price 89.81%, edge +0.97pp) was sliced two new ways:
- `side == yes & any team three-in-four`: kalshi n=131, hit 94.66%, price 89.85%, edge +4.80pp, folds +5.13 / +4.59 / +9.50 (3/3 fold-stable), BH q=0.27 (fails), holdout n=0 (no Dec 28-29 holdout game had a three-in-four team). Verdict: INCONCLUSIVE (discovery-only, not confirmed).
- `total leg & any team three-in-four`: kalshi n=212, hit 92.92%, price 89.98%, edge +2.95pp, fold-stable, BH q=0.45 (fails), holdout n=0. Verdict: INCONCLUSIVE.
Because the holdout slate has zero three-in-four legs, no three-in-four claim can be confirmed on this holdout.

Kalshi discovery vs holdout cross-tabs (selected atoms; baseline kalshi edge -1.86pp, holdout -0.66pp):

| Universe | Group | n | Hit | Price | Edge |
|---|---|---:|---:|---:|---:|
| kalshi | any_three_in_four | 347 | 0.9078 | 0.8981 | +0.96pp |
| kalshi | any_b2b | 857 | 0.8903 | 0.8994 | -0.91pp |
| kalshi | home_opp_rest_more_2 | 2058 | 0.8946 | 0.8995 | -0.49pp |
| kalshi | close_spread_le3 | 3345 | 0.8777 | 0.8988 | -2.11pp |
| kalshi | high_blowout_ge15 | 3002 | 0.8867 | 0.9006 | -1.39pp |
| kalshi | fav_prior_total_ge158 | 2795 | 0.8787 | 0.8991 | -2.04pp |
| kalshi | baseline | 15393 | 0.8806 | 0.8992 | -1.86pp |
| holdout | any_three_in_four | 0 | NA | NA | NA |
| holdout | any_b2b | 21 | 0.9048 | 0.8852 | +1.95pp |
| holdout | home_opp_rest_more_2 | 112 | 0.9018 | 0.8832 | +1.86pp |
| holdout | close_spread_le3 | 94 | 0.7979 | 0.8807 | -8.29pp |
| holdout | high_blowout_ge15 | 329 | 0.8936 | 0.8782 | +1.54pp |
| holdout | fav_prior_total_ge158 | 126 | 0.8571 | 0.8840 | -2.68pp |
| holdout | baseline | 813 | 0.8733 | 0.8799 | -0.66pp |

Notable sign flips (discovery negative, holdout positive; NOT CONFIRMED): `high blowout >=15` flipped (-1.39pp n=3002 up to +1.54pp n=329); `total leg & expected total <140` flipped (-5.14pp n=851 BH-pass but not fold-stable up to +8.45pp n=65); `dog starter-share volatility <=0.035` flipped (-2.20pp n=1111 up to +8.97pp n=69); `home rotation depth <=9` flipped (-3.44pp n=1627 up to +7.58pp n=45); `away opponent rested more by >= 2 days` flipped (-2.75pp n=2367 up to +1.59pp n=158). `expected margin fav <= 3` stayed negative in both (kalshi -2.11pp n=3345, holdout -8.29pp n=94). These small holdout slices are thin (4-33 games per group) and must not be treated as confirmed edges.

New confirmed (negative-edge) holdout replications: `subject rotation depth l5 >= 11` (-2.75pp -> -6.79pp, n=123), `away top1 minutes share l5 <= 0.15` (-2.48pp -> -2.64pp, n=80), `either team >=2 games in last 7d` (-1.56pp -> -1.64pp, n=167), `both teams >=4 games in last 14d` (-1.57pp -> -10.83pp, n=48), `expected margin fav <= 3` (-2.11pp -> -8.29pp, n=94), `spread line exceeds expected blowout by >= 5` (-1.57pp -> -2.54pp, n=125).

## Artifacts

- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R1_refill3_work/refill3_variants.py`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R1_refill3_work/refill3_ledger.csv`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R1_refill3_work/refill3_ledger.jsonl`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R1_refill3_work/frozen_candidates.json`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R1_refill3_work/refill3_candidates.csv`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R1_refill3_work/refill3_holdout.csv`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R1_refill3_work/refill3_summary.json`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R1_refill3_work/refill3_redteam_crosstabs.csv`

## Bottom line

No pregame-knowable NCAAB 80-95% rule in this new 81-rule grid produced a confirmed positive edge. Discovery overpricing persists (real -2.67pp, kalshi -1.86pp, fs -1.57pp), and the holdout baseline is -0.66pp; every frozen candidate is negative-edge. The confirmed signals are avoid/fade subsets (rotation depth, top1 share, congested schedule, close expected margin, market line above expected blowout) that help pick the right side by skipping or opposing overpriced YES legs, not by buying. The holdout is thin (2 dates, 79 games), so all holdout verdicts are direction-only; the three-in-four positive slice remains discovery-only and unconfirmed because the holdout has zero three-in-four legs.
