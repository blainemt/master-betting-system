# 00_FBQ-GB200-023-R2 — G_minutes_rest (NCAAB) refill report

**Lane:** GB200-023 / 00_FBQ-GB200-023-R2 (refill pass; new 93-rule grid + red-team crosstabs)
**Sport:** NCAAB only (`cbb` in `real_distinct_legs.parquet`, `NCAAB` in `kalshi_legs_85_95.csv.gz` / `fs_parlay_legs.parquet`). No pooling.
**Date:** 2026-12-30 (America/Los_Angeles)
**Method:** Research-only. New rule grid (93 rules) disjoint from the 325 unique rule names in all prior 023 ledgers (original 126 + refill1 59 + refill2 59 + refill3 81). Discovery: real (491 legs), kalshi (15,393), fs (2,806) in the 80-95% band; holdout: 813 legs over 2 ET dates (2026-12-28, 2026-12-29; 79 games, 297 subject-feature legs). BH q=0.10 within universe; Bonferroni (p*m<=0.05) recorded. No bets/orders; no DB opened; holdout untouched for selection.

## Inputs read (read-only)

- `research/gb200_zero_miss/inputs/` derived extracts: `real_distinct_legs.parquet`, `fs_parlay_legs.parquet`, `kalshi_legs_85_95.csv.gz`, `live_states_preholdout.jsonl` (no `.db` opened).
- Prior GB200 lane reports and sweep ledgers in `research/gb200_zero_miss/lane_reports/` and `research/gb200_zero_miss/outputs/` (red-team context; no test repeated).
- Feature caches and prior 023 work files in `research/freebuff_runs/gb200_023_ncaab_minutes_rest_work/` (read-only reuse; no feature rebuild; new atoms derived from existing cached columns + `cache_team_games.parquet` games_last_4/games_last_6/prior_margin_avg).
- NCAAB holdout extract: `research/gb200_zero_miss/ncaab/holdout_priced_legs.parquet` (real Kalshi asks; ET game dates).

## Summary (measured)

- New variants tested: **93** distinct rules (0 duplicates of the prior 325); **279** variant-universe evaluations (93 x 3 discovery universes).
- BH q=0.10 within universe: real 0/93, kalshi 43/93, fs 0/93. Bonferroni: real 0, kalshi 5, fs 0. Fold-stable: real 27/93, kalshi 37/93, fs 36/93.
- Discovery baselines (hit vs mean price): real n=491 hit=0.8635 price=0.8903 edge=-2.67pp; kalshi n=15393 hit=0.8806 price=0.8992 edge=-1.86pp; fs n=2806 hit=0.8610 price=0.8767 edge=-1.57pp.
- Frozen candidate pool: **29** (all from kalshi; criteria n>=100, dates>=5, games>=30, BH q<=0.10, fold-stable, |edge|>=1pp). **0/29 had positive discovery edge** — every frozen candidate is a negative-edge (overpriced YES) signal, not a buy rule.
- Holdout baseline: n=813 hit=0.8733 price=0.8799 edge=-0.66pp. Candidate verdicts: 14 CONFIRMED (negative-edge replication), 11 NOT CONFIRMED (sign flip or |edge|<0.5pp), 4 INCONCLUSIVE (holdout n<30 or no rows).
- **No positive-edge NCAAB 80-95% rule was found or confirmed in this pass.** The lane's replicated signals remain avoid/fade subsets (role instability, concentrated minutes, continuity break, line-vs-model gaps, no-b2b total legs).
- **CoS-064 guardrails:** no synthetic zero-vig (`fair==ask`) rows used for any ROI/EDGE claim (fs rows are real-vig, `fair<ask` fraction=1.000; fs is supporting only); all ET slate-date joins used pre-joined ET `slate_date`/`gd` values (no raw UTC `[:10]` slicing); no maker-priced ROI/EDGE claim was made, so the maker adverse-selection sim was not required.

## Candidate filters (sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict)

| Sport | Rule | Disc n | Disc hit | Disc price | Fold stability | Hold n | Hold hit | Hold price | Verdict |
|---|---:|---:|---:|---:|---|---|---|---|---|
| NCAAB | home rest advantage >= 3 days | 1263 | 0.8749 | 0.9001 | 3/3 same sign | 29 | 0.8621 | 0.8810 | INCONCLUSIVE |
| NCAAB | either team >=2 games in last 4d | 9254 | 0.8806 | 0.8995 | 3/3 same sign | 21 | 0.9048 | 0.8852 | INCONCLUSIVE |
| NCAAB | both teams >=2 games in last 6d | 10718 | 0.8843 | 0.8992 | 3/3 same sign | 0 | NA | NA | INCONCLUSIVE |
| NCAAB | dog prior margin_avg <= -6 | 1765 | 0.8771 | 0.9004 | 3/3 same sign | 232 | 0.8966 | 0.8775 | NOT CONFIRMED |
| NCAAB | fav opponent prior win pct >= 0.65 | 1856 | 0.8734 | 0.8985 | 3/3 same sign | 36 | 0.8889 | 0.8836 | INCONCLUSIVE |
| NCAAB | dog opponent prior win pct <= 0.35 | 595 | 0.8403 | 0.8984 | 3/3 same sign | 18 | 0.8333 | 0.8744 | INCONCLUSIVE |
| NCAAB | fav starter share l5 >= 0.70 | 4095 | 0.8796 | 0.8988 | 3/3 same sign | 163 | 0.8712 | 0.8785 | CONFIRMED |
| NCAAB | fav starter share l5 - dog starter share l5 >= 0.05 | 4141 | 0.8793 | 0.9001 | 3/3 same sign | 240 | 0.8792 | 0.8797 | NOT CONFIRMED |
| NCAAB | dog starter share l5 - fav starter share l5 >= 0.05 | 4499 | 0.8773 | 0.8988 | 3/3 same sign | 249 | 0.9076 | 0.8824 | NOT CONFIRMED |
| NCAAB | fav top3 share l5 - dog top3 share l5 >= 0.05 | 1876 | 0.8747 | 0.8996 | 3/3 same sign | 127 | 0.8425 | 0.8780 | CONFIRMED |
| NCAAB | fav top1 share l5 <= 0.15 | 1991 | 0.8774 | 0.8993 | 3/3 same sign | 75 | 0.8533 | 0.8843 | CONFIRMED |
| NCAAB | dog top1 share l5 <= 0.15 | 1592 | 0.8756 | 0.8999 | 3/3 same sign | 55 | 0.7818 | 0.8704 | CONFIRMED |
| NCAAB | dog top1 share l5 >= 0.18 | 3166 | 0.8692 | 0.8986 | 3/3 same sign | 126 | 0.9127 | 0.8827 | NOT CONFIRMED |
| NCAAB | fav HHI l5 in [0.115,0.13) | 7197 | 0.8819 | 0.8994 | 3/3 same sign | 486 | 0.8848 | 0.8791 | NOT CONFIRMED |
| NCAAB | dog HHI l5 in [0.115,0.13) | 7079 | 0.8871 | 0.8997 | 3/3 same sign | 319 | 0.8119 | 0.8813 | CONFIRMED |
| NCAAB | avg starter-share volatility l5 >= 0.06 | 12071 | 0.8835 | 0.8993 | 3/3 same sign | 647 | 0.8686 | 0.8811 | CONFIRMED |
| NCAAB | avg top3-share volatility l5 >= 0.05 | 6986 | 0.8825 | 0.8994 | 3/3 same sign | 310 | 0.8613 | 0.8807 | CONFIRMED |
| NCAAB | dog rotation continuity < 0.85 | 4951 | 0.8812 | 0.9000 | 3/3 same sign | 128 | 0.8672 | 0.8773 | CONFIRMED |
| NCAAB | min team rotation continuity < 0.90 | 8223 | 0.8833 | 0.8995 | 3/3 same sign | 392 | 0.8495 | 0.8818 | CONFIRMED |
| NCAAB | fav top3-share volatility l5 >= 0.06 | 5524 | 0.8872 | 0.8992 | 3/3 same sign | 269 | 0.8773 | 0.8783 | NOT CONFIRMED |
| NCAAB | dog starter-share volatility l5 >= 0.06 | 10364 | 0.8835 | 0.8996 | 3/3 same sign | 530 | 0.8566 | 0.8815 | CONFIRMED |
| NCAAB | expected margin fav in [8,15) | 4141 | 0.8851 | 0.8989 | 3/3 same sign | 195 | 0.8513 | 0.8815 | CONFIRMED |
| NCAAB | |expected blowout - spread line| <= 1 | 254 | 0.8228 | 0.8952 | 3/3 same sign | 15 | 0.6667 | 0.8680 | INCONCLUSIVE |
| NCAAB | total line exceeds expected total by >= 5 | 4418 | 0.8839 | 0.9001 | 3/3 same sign | 246 | 0.8740 | 0.8804 | CONFIRMED |
| NCAAB | expected total exceeds total line by >= 5 | 4133 | 0.8795 | 0.9020 | 3/3 same sign | 244 | 0.8811 | 0.8842 | NOT CONFIRMED |
| NCAAB | subject prior margin_avg >= 6 | 2080 | 0.8817 | 0.8981 | 3/3 same sign | 116 | 0.8793 | 0.8800 | NOT CONFIRMED |
| NCAAB | price 0.85-0.90 & no team three-in-four | 6515 | 0.8496 | 0.8707 | 3/3 same sign | 250 | 0.8720 | 0.8702 | NOT CONFIRMED |
| NCAAB | total leg & no team b2b | 8193 | 0.8809 | 0.9006 | 3/3 same sign | 503 | 0.8728 | 0.8798 | CONFIRMED |
| NCAAB | spread leg & expected blowout >= 12 | 1250 | 0.8688 | 0.9000 | 3/3 same sign | 138 | 0.8768 | 0.8759 | NOT CONFIRMED |

Verdict semantics: CONFIRMED = discovery direction replicated on holdout (|holdout edge| >= 0.5pp and same sign); NOT CONFIRMED = sign flip or |holdout edge| < 0.5pp; INCONCLUSIVE = holdout n < 30 or n_dates < 2.

## Red-team notes

- New confirmed negative-edge (avoid/fade) subsets on holdout: `dog top1 share l5 <= 0.15` (-2.43pp disc -> -8.86pp hold, n=55), `dog HHI l5 in [0.115,0.13)` (-1.26pp -> -6.94pp, n=319), `fav top3 share gap >= 0.05` (-2.49pp -> -3.54pp, n=127), `min team continuity < 0.90` (-1.63pp -> -3.23pp, n=392), `dog starter-share volatility >= 0.06` (-1.60pp -> -2.49pp, n=530), `expected margin fav in [8,15)` (-1.39pp -> -3.03pp, n=195).
- Holdout sign flips (NOT CONFIRMED, thin slices): `dog prior margin_avg <= -6` (-2.34pp -> +1.91pp, n=232), `dog starter share > fav by >= 0.05` (-2.15pp -> +2.53pp, n=249), `dog top1 >= 0.18` (-2.93pp -> +3.00pp, n=126), `spread leg & expected blowout >= 12` (-3.13pp -> +0.09pp, n=138), `expected total exceeds total line by >= 5` (-2.25pp -> -0.30pp, n=244), `price 0.85-0.90 & no team three-in-four` (-2.11pp -> +0.18pp, n=250).
- Red-team crosstab of `any_three_in_four`: kalshi discovery slice is +0.97pp (n=347, 0.9078 vs 0.8981) but holdout has 0 three-in-four legs, so the positive slice remains discovery-only and unconfirmed. `fav rest advantage >= 3` is -2.13pp in kalshi discovery (n=1210) but +5.09pp in holdout (n=32) — thin, not confirmed. `any_b2b` flips from -0.91pp (n=857) to +1.95pp (n=21). `close_spread <=3` stays negative in both (-2.11pp -> -8.29pp, n=94). `high_blowout >=15` flips (-1.39pp -> +1.54pp, n=329).
- Holdout is thin (2 ET dates, 79 games, 297 subject-matched legs; zero three-in-four legs), so all holdout verdicts are direction-only and single-slate noise can flip small slices.

## Artifacts

- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R2_work/refill4_variants.py`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R2_work/refill4_ledger.csv`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R2_work/refill4_ledger.jsonl`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R2_work/frozen_candidates.json`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R2_work/refill4_candidates.csv`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R2_work/refill4_holdout.csv`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R2_work/refill4_redteam_crosstabs.csv`
- `/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R2_work/refill4_summary.json`

## Bottom line

93 new NCAAB minutes/role/rest/blowout rules were tested (variant count: 93 rules; 279 rule-universe evaluations) with zero collisions against prior 023 ledgers. Discovery overpricing persists (real -2.67pp, kalshi -1.86pp, fs -1.57pp) and holdout baseline is -0.66pp; all 29 frozen candidates are negative-edge. No positive-edge buy rule was confirmed. The confirmed signals are fade/skip subsets (concentrated top-1 minutes, HHI mid band, role volatility, continuity breaks, mid-size expected margin, line-vs-model gap, no-b2b total legs). The holdout is thin (2 dates, 79 games), so every holdout verdict is direction-only.
