# FBQ-FS-20261229-1856-0147: NCAAB large spread favorite alt-spread cushions (85-95c) — multi-entry-time replication and calibration audit

**Verdict: FAIL (no certified deployable edge).** The headline rule is unchanged from FBQ-FS-20261229-1735-0123 and remains NO EDGE. With fuller CBB grading (31,029/31,030 rows) the T-60 primary cell has n=302, hit 92.38%, mean ask 90.37c, post-fee ROI **+1.14%**, date-cluster t=0.56, 95% CI [-2.51%, +5.38%], global BH q=0.647. The new entry-time ladder (T-105, T-75, T-60, T-18) gives the same flat result on the main cell: ROI +1.42% to +1.70%, all t<=0.91, all q>0.47. Kalshi asks stay in line with closing fair on the main cell (ask - p_close = +0.05c at T-60), while the closing normal/Student-t model under-predicts realized cover rate by +2.8c to +3.9c across entry times.**

**One fragile numerical-bar candidate appears and is NOT certified: V11 (T-75 entry, favorite cushion, main_line>=21, real YES ask 85-95).** It gives n=175, hit 96.57%, mean ask 90.82c, post-fee ROI +5.35%, date CI [+2.05%, +8.88%], t_date=3.24, global BH q=0.026 over 166 formal tests (frozen-evaluator study-scope BH q=0.042; not Bonferroni significant). It fails certification on stability: the early window (<=12-13) is a degenerate 90/90 all-hit run (ROI +8.91%, near-zero variance), and all 6 misses fall in the late window (>=12-16; 5 dates, n=85, hit 92.94%, ROI +1.59%, t=0.52). The same main>=21 rule at adjacent entry times is ROI +3.32% (T-60, t=1.29), +4.82% (T-105, t=2.55), +3.25% (T-18, t=1.20). One rung per game gives +4.45% (t=1.99, p=0.065). Treat V11 as a lead for prospective shadow tracking, not a deployable edge.

Artifacts (all new versioned files; no git-tracked study report overwritten):
- `FBQ-FS-20261229-1856-0147_large_spread_favorite_alt_spread_cushions.md` (this report)
- `FBQ-FS-20261229-1856-0147_results.json` (compact metrics, coverage, leakage, fragility, gate, blind summary)
- `FBQ-FS-20261229-1856-0147_multiple_testing_ledger.csv` (183 rows: 166 formal p-tests + 17 descriptive rows)
- `FBQ-FS-20261229-1856-0147_variant_summary.csv` (39 formal variants, wide view)
- `FBQ-FS-20261229-1856-0147_eval_primary.json` (frozen_evaluator primary output; logged to `experiment_log.jsonl`)
- `FBQ-FS-20261229-1856-0147_blind_recompute.json` (XRES-005 blind recompute on primary)
- `fbq_fs_20261229_1856_0147_build_panel.py`, `fbq_fs_20261229_1856_0147_analyze.py`, `fbq_fs_20261229_1856_0147_log_eval.py`
- Work dir `fbq_fs_20261229_1856_0147_work/`: `panel_meta.json`, `evals/eval_V01..V39.json`, `frozen_eval_summary.csv`, `multiplicity_frozen.json`, `blind_claims_primary.json` (intermediate panels, prediction CSVs and title CSV deleted after evaluation)

## Data, cutoff, leakage, method

- **New vs 0123:** same NCAAB favorite-cushion question, but a multi-entry-time panel: exact T-60 selection from the read-only `fbq_fs_20261228_1733_0019_work/entry_panel.parquet`, plus new T-75 (60-90 min), T-105 (90-120 min) and T-18 (10-30 min) game-level snapshots extracted read-only from `research/model_continuous/quote_time_log` (real width<=5c asks; one fullest-ticker snapshot per game/band, closest to band target). One T-75 width<=10c snapshot is used for V31 only.
- **Cutoff:** only data dated <= **2026-12-26** ET; max slate date used is **2026-12-23**. No holdout breach.
- **Coverage (17 ET dates, 31,030 width<=5c NCAAB spread rows, 672 games):**

| Entry band | Rows | Games | Dates | Graded rows | Closing-covered rows | Median min-to-tip | Range min-to-tip |
|---|---:|---:|---:|---:|---:|---:|---|
| T105 | 7484 | 624 | 17 | 7484 | 7464 | 111.7 | 91.0-116.8 |
| T75 | 7552 | 628 | 17 | 7552 | 7533 | 81.0 | 61.3-86.9 |
| T60 | 8097 | 671 | 17 | 8096 | 8030 | 50.0 | 15.0-116.8 |
| T18 | 7897 | 658 | 17 | 7896 | 7841 | 21.0 | 14.1-26.9 |

- **Quote-time-log pregame NCAAB spread titles:** 10,370 tickers / 773 games / 19 ET dates (Dec-14 and Dec-19 exist only at stale 619-1,878 min-to-tip captures, with zero rows in the 10-120 min window; excluded from all entry bands). The multi-date quote_time_log + results.jsonl Dec-2026 F3 gate (15+ dates, 23k+ legs) passes on the pooled multi-entry panel (17 dates, 31,030 rows).
- **Outcomes / grading:** Kalshi team codes mapped to canonical CBB `game_id` on the ET slate date (America/New_York from `game_start_utc`, never raw UTC slicing; Nov 28-29 excluded). **31,025 / 31,030 rows graded (99.98%), 671 / 672 games matched**; one unmatched game `NCAAB|26DEC10UHHHAW` (5 rows). `y` vs canonical CBB final margin agrees **1.000000** (31,025 rows); `y` vs `results.jsonl` agrees **1.000000** (21,381 rows); T-60 y vs entry_panel y agrees **1.000000** (7,872 rows). Fuller grading lifts T-60 primary n from 285 (0123) to 302 by filling rows that results.jsonl-only settlement left ungraded.
- **Closing benchmark:** `data/cbb/closing_lines.parquet` (DraftKings explicit_close) attached by `game_id`; 99.48% of graded rows covered. Retrospective ESPN capture (median lag 254 min after start); used only as a pregame closing benchmark, not as a live signal. Favorite agreement with closing favorite is 97.4-97.8% across entry bands; disagreements are `main_line=1.5` pick'em line-crossings.
- **Closing-line model (fit strictly before 2026-12-01):** closing_lines x games final scores, n=18,213, max fit date 2026-11-30. Normal sigma=11.2542, bias=-0.0444; Student-t df=27.56, loc=-0.0565, scale=10.8384. `p_close = P(team margin > line)`; Student-t sensitivity reported for V01-V04.
- **ROI / fees:** flat-$1 taker stake, exact Kalshi fee `ceil(0.07*(1/p)*p*(1-p)*100)/100` per $1; `roi_post_fee = sum((y-p)/p - fee) / sum(1+fee)` matching `frozen_evaluator.py`. For NO side p=no_ask, y=1-y_yes. Real Kalshi yes/no asks only; no synthetic asks (`translated_main_fair` absent).
- **Inference / multiplicity:** date-cluster robust t (df=ET dates-1), game-cluster t, 2,000x cluster bootstrap percentile CIs. Promotion bar: ROI>0 AND t_date>=3.0 AND global BH q<0.05 AND n>=30 AND dates>=6 AND not retrospective lookahead. BH/Holm applied globally over all 166 formal p-values; per-metric-family BH reported too. Certification additionally requires temporal stability and multi-entry-time consistency (V11 fails both).
- **Leakage checks:** max slate date 2026-12-23 <= cutoff; closing fit max date 2026-11-30; entry snapshots are strictly pregame; selection uses no outcome; T-60 entry matches 0123; no outcome-based selection; no live model edits, no DB writes, no bets, no commits.

## Primary result (V01): T-60 favorite cushion, main_line>=10, real YES ask 85-95

Favorite cushion = favorite team (`is_main` rank-1 rung, fallback for missing) with alternate line below the main line (`cushion>0`), `main_line>=10`; all CBB-graded rows.

| Metric | Value |
|---|---:|
| Rows / games / dates | 302 / 217 / 17 |
| Hit rate (Wilson 95%) | 0.9238 (0.8883..0.9487) |
| Mean YES ask | 0.9037 |
| Mean fee per $1 | 0.01106 |
| Hit - ask | +0.0201 (p=0.318, CALIBRATED_VS_PRICE) |
| ROI pre-fee | +0.0226 |
| ROI post-fee | **+0.0114** |
| ROI 95% CI date / game | [-0.0251, +0.0538] / [-0.0340, +0.0507] |
| ROI t_date / p_date / global BH q | 0.56 / 0.585 / 0.647 |
| Hit - p_close (normal) | +0.0367 (CI +0.0099..+0.0601, p=0.0098, GAP_VS_CLOSING_POS, global q=0.036) |
| Ask - p_close (normal) | +0.0005 (CI -0.0016..+0.0030, p=0.686, ASK_IN_LINE_WITH_CLOSING) |
| Brier ask vs p_close / skill | 0.05680 vs 0.05612 (p_close Brier skill +1.18%, difference p=0.29, not significant) |
| Verdict | **NO_EDGE** |

Reconciliation with 0123: same T-60 selection and rule, n=285 -> 302 from fuller CBB grading; hit 92.28% -> 92.38%, ask 90.42c -> 90.37c, ROI +0.97% -> +1.14%. Same conclusion. Closing-covered subset (n=286) is only marginally different; the missing-closing rows are not driving the result.

## Entry-time ladder (group A)

| Variant | Rule | Side | n | Games | Dates | Hit | Ask | ROI post-fee | Date CI | t_date | p_date | BH q (global) | Verdict | Hit-p_close | Ask-p_close | Ask-vs-close |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---|
| V01 | fav cushion main>=10 ask 85-95 T-60 entry (PRIMARY, replication of 0123) | YES | 302 | 217 | 17 | 0.9238 | 0.9037 | +0.0114 | [-0.0251,0.0538] | 0.56 | 0.5847 | 0.647 | NO_EDGE | +0.0367 | +0.0005 | ASK_IN_LINE_WITH_CLOSING |
| V02 | fav cushion main>=10 ask 85-95 T-75 entry | YES | 266 | 201 | 17 | 0.9286 | 0.9039 | +0.0161 | [-0.0202,0.0509] | 0.91 | 0.3783 | 0.472 | NO_EDGE | +0.0306 | +0.0032 | ASK_IN_LINE_WITH_CLOSING |
| V03 | fav cushion main>=10 ask 85-95 T-105 entry | YES | 265 | 199 | 17 | 0.9283 | 0.9031 | +0.0170 | [-0.0273,0.0550] | 0.81 | 0.4276 | 0.500 | NO_EDGE | +0.0278 | +0.0032 | ASK_IN_LINE_WITH_CLOSING |
| V04 | fav cushion main>=10 ask 85-95 T-18 entry | YES | 301 | 211 | 17 | 0.9269 | 0.9041 | +0.0142 | [-0.0239,0.0569] | 0.66 | 0.5197 | 0.595 | NO_EDGE | +0.0394 | -0.0001 | ASK_IN_LINE_WITH_CLOSING |

- The main 85-95c favorite-cushion cell is flat across T-105, T-75, T-60 and T-18: ROI +1.4% to +1.7%, all t<=0.91, all global q>=0.47. No entry-time edge.
- Paired same-ticker price drift is tiny and near zero: mean ask moves by -0.10c (T-75->T-60), +0.01c (T-105->T-75), -0.07c (T-75->T-18); share of distinct-snapshot pairs where the later ask is cheaper is 21-25% vs 13-17% richer (ties dominate). Entry timing does not systematically buy a better ask.
- Kalshi ask is at or slightly above closing fair at T-60/T-75/T-105 (+0.05c to +0.32c), and at closing fair at T-18 (-0.01c); the realized cover rate exceeds the closing model by +2.8c to +3.9c at every time (global q=0.037-0.040 for V01/V04; V02/V03 q=0.14-0.23). This is the same closing-model tail-calibration gap seen in 0123, not a Kalshi mispricing.

## Fragile candidate V11 (T-75, main_line>=21) and stability checks

| Variant | Rule | Side | n | Games | Dates | Hit | Ask | ROI post-fee | Date CI | t_date | p_date | BH q (global) | Verdict | Hit-p_close | Ask-p_close | Ask-vs-close |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---|
| V11 | T-75 fav cushion main>=21 ask 85-95 | YES | 175 | 122 | 16 | 0.9657 | 0.9082 | +0.0535 | [0.0205,0.0888] | 3.24 | 0.0055 | 0.026 | CANDIDATE (meets ROI>0, t_date>=3, q<0.05) | +0.0567 | -0.0057 | KALSHI_ASK_BELOW_CLOSING_FAIR |
| V34 | T-75 main>=21 ask 85-95 early slate <=12-13 | YES | 90 | 61 | 11 | 1.0000 | 0.9098 | +0.0891 | [0.0844,0.0951] | 33.84 | 0.0000 | 0.000 | CANDIDATE (meets ROI>0, t_date>=3, q<0.05) | +0.0852 | -0.0050 | ASK_IN_LINE_WITH_CLOSING |
| V35 | T-75 main>=21 ask 85-95 late slate >=12-16 | YES | 85 | 61 | 5 | 0.9294 | 0.9065 | +0.0159 | [-0.0582,0.0625] | 0.52 | 0.6317 | 0.678 | INSUFFICIENT SAMPLE | +0.0253 | -0.0064 | INSUFFICIENT SAMPLE |
| V36 | T-75 main>=21 ask 85-95 one rung per game (closest to 90c) | YES | 122 | 122 | 16 | 0.9590 | 0.9102 | +0.0445 | [0.0014,0.0929] | 1.99 | 0.0650 | 0.138 | NO_EDGE | +0.0517 | -0.0045 | KALSHI_ASK_BELOW_CLOSING_FAIR |
| V37 | T-105 main>=21 ask 85-95 | YES | 172 | 119 | 16 | 0.9593 | 0.9066 | +0.0482 | [0.0039,0.0796] | 2.55 | 0.0224 | 0.063 | NO_EDGE | +0.0464 | -0.0057 | KALSHI_ASK_BELOW_CLOSING_FAIR |
| V38 | T-60 main>=21 ask 85-95 | YES | 208 | 134 | 16 | 0.9471 | 0.9079 | +0.0332 | [-0.0129,0.0833] | 1.29 | 0.2173 | 0.319 | NO_EDGE | +0.0565 | -0.0083 | KALSHI_ASK_BELOW_CLOSING_FAIR |
| V39 | T-18 main>=21 ask 85-95 | YES | 208 | 132 | 16 | 0.9471 | 0.9082 | +0.0325 | [-0.0150,0.0878] | 1.20 | 0.2470 | 0.350 | NO_EDGE | +0.0564 | -0.0086 | KALSHI_ASK_BELOW_CLOSING_FAIR |

- **Full sample:** n=175 rows, 122 games, 16 dates; hit 96.57%, ask 90.82c; hit - ask +5.75c (p=0.001), hit - p_close +5.67c, ask - p_close -0.57c (Kalshi ask below closing fair, global q=0.008). ROI +5.35%, date CI [+2.05%, +8.88%], t_date=3.24, p=0.0055, global ledger BH q=0.026 (166 tests); frozen-evaluator study-scope BH across 39 variants q=0.042; Bonferroni p=0.213 (not significant). Game-cluster t=3.04 (p=0.0029).
- **Temporal instability:** all 6 misses are in the late window (>=12-16: 2 on Dec-16, 2 on Dec-17, 2 on Dec-22). Early <=12-13 is 90/90 hits (ROI +8.91%, q~0) — a degenerate all-hit run that dominates the date-cluster t; late >=12-16 is n=85, hit 92.94%, ROI +1.59%, CI [-5.82%, +5.75%], t_date=0.52.
- **Entry-time inconsistency:** the same main>=21 85-95c rule at T-60 is ROI +3.32% (t=1.29), at T-105 +4.82% (t=2.55), at T-18 +3.25% (t=1.20); only T-75 crosses t=3. Ask price and hit rate differ by only ~0.1-0.5c / 0.7-1.9pp across times, so the crossing is not a robust time-of-entry effect.
- **One rung per game (closest to 90c):** n=122, hit 95.90%, ROI +4.45%, CI [+0.10%, +8.89%], t=1.99 (p=0.057). Multi-rung within-game weighting increases precision but does not remove the fragility; the edge sits in a handful of misses among large-spread games.
- **Frozen evaluator for V11:** n=175, hit 0.9657, ROI +0.05355, bootstrap p(ROI<=0)=0.0045, label OK, status=discard (not certified).

By-date breakdown of V11 (T-75 main>=21 85-95c):

| Date | n | Games | Hit | Ask | ROI post-fee |
|---|---:|---:|---:|---:|---:|
| 2026-12-03 | 3 | 2 | 1.0000 | 0.9133 | +0.0849 |
| 2026-12-04 | 3 | 2 | 1.0000 | 0.9200 | +0.0770 |
| 2026-12-05 | 10 | 8 | 1.0000 | 0.9200 | +0.0770 |
| 2026-12-06 | 5 | 5 | 1.0000 | 0.9180 | +0.0788 |
| 2026-12-07 | 6 | 5 | 1.0000 | 0.8917 | +0.1115 |
| 2026-12-08 | 21 | 14 | 1.0000 | 0.9095 | +0.0896 |
| 2026-12-09 | 10 | 6 | 1.0000 | 0.9120 | +0.0865 |
| 2026-12-10 | 2 | 1 | 1.0000 | 0.8900 | +0.1137 |
| 2026-12-11 | 2 | 1 | 1.0000 | 0.8900 | +0.1137 |
| 2026-12-12 | 16 | 11 | 1.0000 | 0.9125 | +0.0857 |
| 2026-12-13 | 12 | 6 | 1.0000 | 0.9050 | +0.0939 |
| 2026-12-16 | 20 | 14 | 0.9000 | 0.9080 | -0.0200 |
| 2026-12-17 | 9 | 6 | 0.7778 | 0.9011 | -0.1385 |
| 2026-12-18 | 2 | 2 | 1.0000 | 0.8900 | +0.1130 |
| 2026-12-21 | 14 | 11 | 1.0000 | 0.9079 | +0.0909 |
| 2026-12-22 | 40 | 28 | 0.9500 | 0.9073 | +0.0376 |

## Calibration vs closing lines across entry times and ask bands

| Entry | n closing | Hit | Ask | p_close | Hit-p_close | Ask-p_close | Brier skill (p_close vs ask) |
|---|---:|---:|---:|---:|---:|---:|---:|
| T-60 primary (V01) | 286 | 0.9238 | 0.9037 | 0.9038 | +0.0367 | +0.0005 | +0.0118 |
| T-75 primary (V02) | 263 | 0.9286 | 0.9039 | 0.9010 | +0.0306 | +0.0032 | +0.0004 |
| T-105 primary (V03) | 264 | 0.9283 | 0.9031 | 0.9002 | +0.0278 | +0.0032 | +0.0062 |
| T-18 primary (V04) | 285 | 0.9269 | 0.9041 | 0.9044 | +0.0394 | -0.0001 | -0.0010 |

- Full CBB diagnostic at T-75 (all 7,533 graded spread rows with closing line, all lines/prices): hit 31.51%, ask 31.56%, p_close 30.25%; hit-ask -0.04c, hit-p_close +1.26c, ask-p_close +1.30c; Brier ask 0.13622 vs p_close 0.13651; log-loss 0.42187 vs 0.42200. The closing model under-predicts realized hits overall; Kalshi asks are in line overall and only slightly below closing fair at the largest spreads.
- T-75 ask bands for favorite cushion main>=10 (hit vs ask vs closing fair):

| Desc | Rule | n | Hit | Ask | p_close | Hit-Ask | Hit-p_close | Ask-p_close |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| D01 | T-75 fav cushion main>=10 ask [0.50,0.60) | 90 | 0.5667 | 0.5758 | 0.5709 | -0.0091 | -0.0042 | 0.0049 |
| D02 | T-75 fav cushion main>=10 ask [0.60,0.70) | 218 | 0.6789 | 0.6406 | 0.6405 | +0.0383 | 0.0384 | 0.0000 |
| D03 | T-75 fav cushion main>=10 ask [0.70,0.80) | 222 | 0.7883 | 0.7428 | 0.7447 | +0.0455 | 0.0417 | -0.0018 |
| D04 | T-75 fav cushion main>=10 ask [0.80,0.85) | 116 | 0.8707 | 0.8227 | 0.8301 | +0.0480 | 0.0384 | -0.0075 |
| D05 | T-75 fav cushion main>=10 ask [0.85,0.90) | 107 | 0.8972 | 0.8698 | 0.8654 | +0.0274 | 0.0384 | 0.0040 |
| D06 | T-75 fav cushion main>=10 ask [0.90,0.95] | 159 | 0.9497 | 0.9269 | 0.9242 | +0.0228 | 0.0255 | 0.0027 |
| D07 | T-75 fav cushion main>=10 ask [0.95,1.00] | 232 | 0.9914 | 0.9750 | 0.9710 | +0.0164 | 0.0203 | 0.0039 |
| D08 | T-75 fav cushion main>=10 all asks | 1125 | 0.8293 | 0.8003 | 0.7993 | +0.0290 | 0.0297 | 0.0007 |

- The closing-model gap is positive in every ask band above 60c (+1.6c to +4.5c) and slightly negative (-0.4c) in the 50-60c band; hit-ask calibration is near zero across bands except a modest +2.3c to +4.0c tilt in 85-95c. For main>=18/21 at T-75, Kalshi ask is -0.37c/-0.57c below closing fair (q=0.000) and ROI point estimates rise to +4.2%/+5.4%, but only V11 crosses the numerical bar and it fails stability (above).

## Near-miss lines and inverse side (groups E, F)

| Variant | Rule | Side | n | Games | Dates | Hit | Ask | ROI post-fee | Date CI | t_date | p_date | BH q (global) | Verdict | Hit-p_close | Ask-p_close | Ask-vs-close |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---|
| V15 | T-75 near bucket (rank 2-5) all YES | YES | 2479 | 624 | 17 | 0.4433 | 0.4398 | -0.0544 | [-0.1071,0.0124] | -1.78 | 0.0947 | 0.179 | NO_EDGE | +0.0136 | +0.0104 | KALSHI_ASK_ABOVE_CLOSING_FAIR |
| V16 | T-75 near bucket all inverse NO | NO | 2479 | 624 | 17 | 0.5567 | 0.5740 | -0.0812 | [-0.1390,-0.0353] | -3.13 | 0.0065 | 0.028 | SIGNIFICANT_NEGATIVE_ROI | -0.0136 | +0.0034 | KALSHI_ASK_ABOVE_CLOSING_FAIR |
| V17 | T-75 near bucket & main>=10 YES | YES | 1035 | 263 | 17 | 0.5072 | 0.5003 | -0.0466 | [-0.1366,0.0609] | -0.91 | 0.3779 | 0.472 | NO_EDGE | +0.0153 | +0.0091 | KALSHI_ASK_ABOVE_CLOSING_FAIR |
| V18 | T-75 near bucket & main>=10 inverse NO | NO | 1035 | 263 | 17 | 0.4928 | 0.5138 | -0.1096 | [-0.2125,-0.0144] | -2.14 | 0.0483 | 0.111 | NO_EDGE | -0.0153 | +0.0048 | KALSHI_ASK_ABOVE_CLOSING_FAIR |
| V19 | T-75 near bucket ask 75-95 YES | YES | 113 | 113 | 16 | 0.8053 | 0.7701 | +0.0260 | [-0.0818,0.1299] | 0.48 | 0.6358 | 0.678 | NO_EDGE | +0.0370 | +0.0060 | ASK_IN_LINE_WITH_CLOSING |
| V20 | T-75 near bucket ask 75-95 inverse NO | NO | 113 | 113 | 16 | 0.1947 | 0.2465 | -0.2473 | [-0.5824,0.0631] | -1.54 | 0.1451 | 0.238 | NO_EDGE | -0.0370 | +0.0098 | KALSHI_ASK_ABOVE_CLOSING_FAIR |
| V21 | T-75 near-main |line-main|<=1.5 YES | YES | 1037 | 628 | 17 | 0.4359 | 0.4302 | -0.0430 | [-0.0841,0.0143] | -1.74 | 0.1014 | 0.185 | NO_EDGE | +0.0170 | +0.0127 | KALSHI_ASK_ABOVE_CLOSING_FAIR |
| V22 | T-75 near-main |line-main|<=1.5 inverse NO | NO | 1037 | 628 | 17 | 0.5641 | 0.5828 | -0.0675 | [-0.1147,-0.0296] | -2.98 | 0.0088 | 0.034 | SIGNIFICANT_NEGATIVE_ROI | -0.0170 | +0.0000 | ASK_IN_LINE_WITH_CLOSING |
| V23 | T-60 near bucket all YES (replication) | YES | 2620 | 666 | 17 | 0.4416 | 0.4416 | -0.0590 | [-0.1075,0.0054] | -2.02 | 0.0603 | 0.132 | NO_EDGE | +0.0100 | +0.0101 | KALSHI_ASK_ABOVE_CLOSING_FAIR |
| V24 | T-60 near bucket all inverse NO (replication) | NO | 2620 | 666 | 17 | 0.5584 | 0.5710 | -0.0675 | [-0.1188,-0.0256] | -2.81 | 0.0126 | 0.042 | SIGNIFICANT_NEGATIVE_ROI | -0.0100 | +0.0023 | KALSHI_ASK_ABOVE_CLOSING_FAIR |
| V25 | T-60 inverse of V01 primary NO | NO | 302 | 217 | 17 | 0.0762 | 0.1147 | -0.4007 | [-0.7227,-0.0950] | -2.50 | 0.0237 | 0.064 | NO_EDGE | -0.0367 | +0.0171 | KALSHI_ASK_ABOVE_CLOSING_FAIR |
| V26 | T-75 inverse of V02 primary NO | NO | 266 | 201 | 17 | 0.0714 | 0.1166 | -0.4478 | [-0.7237,-0.1886] | -3.25 | 0.0050 | 0.025 | SIGNIFICANT_NEGATIVE_ROI | -0.0306 | +0.0173 | KALSHI_ASK_ABOVE_CLOSING_FAIR |
| V27 | T-75 inverse ask 85-90 NO | NO | 107 | 106 | 17 | 0.1028 | 0.1493 | -0.3803 | [-0.6496,-0.0773] | -2.59 | 0.0198 | 0.057 | NO_EDGE | -0.0384 | +0.0149 | KALSHI_ASK_ABOVE_CLOSING_FAIR |
| V28 | T-75 inverse ask 95-98 NO | NO | 95 | 79 | 15 | 0.0105 | 0.0576 | -0.8032 | [-1.0000,-0.3401] | -3.97 | 0.0014 | 0.009 | SIGNIFICANT_NEGATIVE_ROI | -0.0295 | +0.0175 | KALSHI_ASK_ABOVE_CLOSING_FAIR |
| V29 | T-105 inverse of V03 primary NO | NO | 265 | 199 | 17 | 0.0717 | 0.1171 | -0.4468 | [-0.7145,-0.1775] | -3.25 | 0.0050 | 0.025 | SIGNIFICANT_NEGATIVE_ROI | -0.0278 | +0.0170 | KALSHI_ASK_ABOVE_CLOSING_FAIR |
| V30 | T-18 inverse of V04 primary NO | NO | 301 | 211 | 17 | 0.0731 | 0.1132 | -0.4260 | [-0.7634,-0.1021] | -2.47 | 0.0251 | 0.065 | NO_EDGE | -0.0394 | +0.0165 | KALSHI_ASK_ABOVE_CLOSING_FAIR |

- **Near-miss lines (rank 2-5 rungs):** at T-75 all near YES ROI -5.44% (q=0.18), NO -8.12% (q=0.028, significant negative); near & main>=10 YES -4.66% (q=0.48), NO -10.96% (q=0.12); near-main |line-main|<=1.5 YES -4.30% (q=0.185), NO -6.75% (q=0.034); near ask 75-95 YES +2.60% (n=113, t=0.48), NO -24.7% (n=113, t=-1.54). There are **0** near-bucket rows in the 85-95c band at T-75 (4 rows on 1 date in 0123), so that cell is empty here. Near lines are calibrated vs price (hit-ask ~0); Kalshi asks sit ~0.9-1.3c above closing fair on near YES lines (q<0.01), which is consistent with the negative post-fee ROI.
- **Inverse side of favorite cushions (NO):** fading the main 85-95c cell loses heavily at every entry time: T-60 NO ROI -40.1% (q=0.064), T-75 NO -44.8% (q=0.025), T-105 NO -44.7% (q=0.025), T-18 NO -42.6% (q=0.065). T-75 85-90 NO ROI -38.0% (q=0.057) and 95-98 NO -80.3% (q=0.009, significant negative). No inverse edge.

## All other variants (groups B, C, D, G)

| Variant | Rule | Side | n | Games | Dates | Hit | Ask | ROI post-fee | Date CI | t_date | p_date | BH q (global) | Verdict | Hit-p_close | Ask-p_close | Ask-vs-close |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---|
| V05 | T-75 fav cushion main>=10 ask 80-85 | YES | 116 | 116 | 16 | 0.8707 | 0.8227 | +0.0380 | [-0.0550,0.1080] | 0.93 | 0.3647 | 0.469 | NO_EDGE | +0.0384 | -0.0075 | ASK_IN_LINE_WITH_CLOSING |
| V06 | T-75 fav cushion main>=10 ask 85-90 | YES | 107 | 106 | 17 | 0.8972 | 0.8698 | +0.0187 | [-0.0396,0.0731] | 0.65 | 0.5233 | 0.595 | NO_EDGE | +0.0384 | +0.0040 | ASK_IN_LINE_WITH_CLOSING |
| V07 | T-75 fav cushion main>=10 ask 90-95 | YES | 159 | 151 | 17 | 0.9497 | 0.9269 | +0.0145 | [-0.0256,0.0520] | 0.74 | 0.4722 | 0.544 | NO_EDGE | +0.0255 | +0.0027 | ASK_IN_LINE_WITH_CLOSING |
| V08 | T-75 fav cushion main>=10 ask 95-98 | YES | 95 | 79 | 15 | 0.9895 | 0.9624 | +0.0180 | [-0.0075,0.0303] | 1.63 | 0.1261 | 0.223 | NO_EDGE | +0.0295 | +0.0025 | ASK_IN_LINE_WITH_CLOSING |
| V09 | T-75 fav cushion main>=15 ask 85-95 | YES | 242 | 177 | 17 | 0.9380 | 0.9068 | +0.0238 | [-0.0133,0.0586] | 1.29 | 0.2145 | 0.318 | NO_EDGE | +0.0349 | +0.0006 | ASK_IN_LINE_WITH_CLOSING |
| V10 | T-75 fav cushion main>=18 ask 85-95 | YES | 201 | 143 | 17 | 0.9552 | 0.9082 | +0.0417 | [0.0112,0.0740] | 2.61 | 0.0188 | 0.057 | NO_EDGE | +0.0474 | -0.0037 | ASK_IN_LINE_WITH_CLOSING |
| V12 | T-75 fav cushion main>=25 ask 85-95 | YES | 126 | 85 | 15 | 0.9603 | 0.9069 | +0.0488 | [0.0022,0.0891] | 2.26 | 0.0400 | 0.095 | NO_EDGE | +0.0496 | -0.0104 | KALSHI_ASK_BELOW_CLOSING_FAIR |
| V13 | T-60 primary early slate <=12-12 | YES | 141 | 103 | 10 | 0.9574 | 0.9030 | +0.0483 | [0.0030,0.0796] | 2.49 | 0.0343 | 0.085 | NO_EDGE | +0.0542 | +0.0005 | ASK_IN_LINE_WITH_CLOSING |
| V14 | T-60 primary late slate >=12-16 | YES | 146 | 104 | 6 | 0.8836 | 0.9047 | -0.0333 | [-0.0652,0.0187] | -1.51 | 0.1926 | 0.288 | NO_EDGE | +0.0114 | +0.0010 | ASK_IN_LINE_WITH_CLOSING |
| V31 | T-75 width<=10c fav cushion main>=10 ask 85-95 | YES | 275 | 205 | 17 | 0.9200 | 0.9038 | +0.0068 | [-0.0286,0.0490] | 0.34 | 0.7347 | 0.762 | NO_EDGE | +0.0307 | +0.0031 | ASK_IN_LINE_WITH_CLOSING |
| V32 | T-75 primary & matched distinct T-60 pair & ask fell (ask_T75 < ask_T60) | YES | 19 | 18 | 11 | 0.9474 | 0.9047 | +0.0364 | [-0.0340,0.1023] | 0.89 | 0.3932 | 0.480 | INSUFFICIENT SAMPLE | +0.0786 | -0.0158 | INSUFFICIENT SAMPLE |
| V33 | T-75 primary & matched distinct T-60 pair & ask rose (ask_T75 > ask_T60) | YES | 70 | 60 | 13 | 0.9286 | 0.9027 | +0.0163 | [-0.0499,0.0759] | 0.51 | 0.6197 | 0.677 | NO_EDGE | +0.0354 | +0.0096 | KALSHI_ASK_ABOVE_CLOSING_FAIR |

- **T-75 price bands:** 80-85 +3.80% (t=0.93), 85-90 +1.87% (t=0.65), 90-95 +1.45% (t=0.74), 95-98 +1.80% (t=1.63); all NO_EDGE.
- **T-75 main thresholds:** >=15 +2.38% (t=1.29), >=18 +4.17% (t=2.61, q=0.057), >=21 +5.35% (V11, fragile), >=25 +4.88% (t=2.26, q=0.095). Monotone point estimate with spread size but only the >=21 T-75 cell crosses the bar, and it fails stability.
- **Slate split (T-60 primary):** early <=12-12 ROI +4.83% (n=141, t=2.49, q=0.085), late >=12-16 ROI -3.33% (n=146, t=-1.51, q=0.288) — same early/late instability as 0123; not deployable.
- **Timing sensitivity:** T-75 width<=10c primary n=275, ROI +0.68% (t=0.34) — wider rungs add no edge. T-75 primary & T-60 ask fell n=19 (insufficient); ask rose n=70, ROI +1.63% (t=0.51).

## Paired entry-time price drift (descriptive)

| Pair | All pairs | Same snapshot | Distinct-snapshot pairs | Early ask | Late ask | Mean delta (late-early) | Share late cheaper | Fav-cushion main>=10 distinct n | Fav-cushion mean delta |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| T105->T75 | 7433 | 0 | 7433 | 0.3176 | 0.3177 | +0.00010 | 0.104 | 1105 | +0.00046 |
| T105->T60 | 7467 | 150 | 7317 | 0.3168 | 0.3159 | -0.00082 | 0.225 | 1077 | -0.00106 |
| T75->T60 | 7538 | 745 | 6793 | 0.3150 | 0.3140 | -0.00101 | 0.208 | 989 | -0.00159 |
| T60->T18 | 7887 | 1794 | 6093 | 0.3205 | 0.3206 | +0.00018 | 0.158 | 959 | -0.00068 |
| T75->T18 | 7366 | 0 | 7366 | 0.3184 | 0.3177 | -0.00074 | 0.253 | 1104 | -0.00185 |

Ask changes between entry times are economically negligible (all mean deltas within +/-0.11c on all rungs; fav-cushion main>=10 within +/-0.18c). Entry timing is not a source of edge.

## Descriptive dilation diagnostics (T-75)

- Primary T-75 cell (D09): mean excess margin +15.80; bare-cover 0..1.5 = 3.8%; bare-miss -1.5..0 = 2.3%.
- All T-75 fav cushion main>=10 (D10): mean excess +12.58; bare-cover 5.2%; bare-miss 4.5%.
- T-75 near bucket (D11): mean excess -1.47; bare-cover 6.9%; bare-miss 6.1%.

## Multiple-testing ledger and out-of-sample reporting

- **Ledger:** 39 formal variants, 166 formal p-tests across 8 metric families, plus 17 descriptive rows = **183 rows** in `FBQ-FS-20261229-1856-0147_multiple_testing_ledger.csv`. Global BH significant: 53; global Holm significant: 21.
- **Frozen evaluator multiplicity (study scope, 39 variants):** 39 tried, 0 keep, 39 discard, 0 crash; Bonferroni threshold 0.00128. V11 study-scope BH q=0.042 (Bonferroni p=0.213, not significant); V34 q=4.7e-10 (degenerate all-hit subsample); V16/V28/V29 are significant negative ROI; no shallow/positive variant besides V11/V34 has q<0.05 in frozen scope.
- **Out-of-sample split:** all data <=2026-12-26 (max slate 2026-12-23) is used as the evaluation window; the closing residual fit is strictly pre-2026-12-01. The only temporal out-of-sample check is the early/late slate split: primary V01 is +4.83% early vs -3.33% late, and V11 is all-hit early vs +1.59% late (non-significant). No F2 historical alt-ladder replication exists in local data (as in 0027/0051/0075/0123), so no certified deployment is possible from this study alone.
- **No maker-priced claim:** no maker fill simulation run, no maker ROI/EDGE claim. Real taker asks only.

## Frozen evaluator and blind recompute

- **frozen_evaluator.py:** all 39 variants evaluated and logged (status=discard); primary V01 eval: n=302, hit 0.92384, ROI post-fee +0.011382, bootstrap p(ROI<=0)=0.2989, Brier skill vs market +0.0091, label sanity OK.
- **blind_recompute.py on primary V01:** claims file `blind_claims_primary.json` uses scalar top-level metrics only (nested `calibration_bins` excluded, as in 0123; including them causes false MISMATCH reads). Result **PROMOTE_OK**, `reproduction_ok=true`, label sanity OK, split CLEAN, blocks empty. **Harness promotion_edge PASS only reflects `brier_skill_vs_market > 0` (+0.0091, not significant, p=0.299)**; it does not overturn the study verdict. Primary ROI +1.14% with t_date=0.56 and global q=0.65 fails the study promotion bar; V11 is flagged fragile and not certified. All logged variants are status=discard.

## Gate evaluation and caveats

- **EDGE: FAIL (not certified).** No deployable candidate. V11 meets the full-sample numerical ROI bar but fails temporal stability (all misses late; early 90/90 degenerate) and multi-entry-time consistency (adjacent entry times t=1.2-2.6), and is not Bonferroni significant. Do not deploy.
- **Caveats:** (1) closing explicit_close is a retrospective ESPN capture fetched median 254 min after start; used only as a pregame benchmark, never as a live signal. (2) 17 ET dates / 16 for V11; small samples give wide date-cluster CIs, and the date bootstrap CI for V11 is dominated by the zero-miss early run. (3) Dec-14/19 exist in quote_time_log only at stale 619-1,878 min-to-tip; excluded, not hidden. (4) One game (5 rows) unmatched to CBB; 1 T-18 row ungraded by results fallback. (5) main>=21 cells have multiple correlated alt rungs per game; game-cluster inference is reported alongside date-cluster inference. (6) Research only: no bets/orders, no DB writes, no live model edits, no git commit/push.

## Disk hygiene / cleanup

Deleted intermediate/non-winner dumps after analysis: `panel.parquet`, `panel_wide_T75.parquet`, stale `panel_wide_T30.parquet` from a draft build, `kalshi_team_titles.csv`, and all `tmp_preds_*.csv`. Kept compact artifacts: report, results JSON, ledger CSV, variant summary CSV, primary eval JSON, blind recompute JSON, blind claims JSON, scripts, work-dir `panel_meta.json`, 39 compact `evals/eval_V*.json`, `frozen_eval_summary.csv`, `multiplicity_frozen.json`, `blind_stdout.json`/`blind_stderr.txt`. No shared input parquets or other studies' files were modified or deleted.
