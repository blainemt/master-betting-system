# FBQ-FS-20261229-1534-0096 (refill v2) — calibration probability models (ALL)

- **Study ID:** FBQ-FS-20261229-1534-0096 (fleet backlog refill, v2; new versioned files, prior v1 report untouched)
- **Family:** calibration_probability_models
- **Sport scope:** ALL (NBA, NFL, NHL, NCAAB)
- **Data cutoff:** 2026-12-26 (fitting only; F3 forward window ends 2026-12-26)
- **Verdict:** NO EDGE — EDGE=False; DEPLOYABLE FIX=False

## Headline

Six new walk-forward calibration variants were tested across ALL sports on **201,480 historical real-vig OOS rows** (walk-forward H1 2023-24 -> 2024-25 and H2 2023-24+2024-25 -> 2025-26; synthetic zero-vig `translated_main_fair` excluded), **48,088 F3 December-2026 real-Kalshi-ask OOS rows** (Design-B rolling-origin folds F3A/F3B/F3C, 17 ET slate dates, 719 games), and **60,191 F3 zero-refit prior-fit rows** (calibration maps fit on all historical real-vig seasons <= 2026-04-16 and applied zero-refit to all F3 Dec-2026 real-ask rows, the FBQ-188 prior-fit protocol). **No variant produced a positive fee-adjusted taker ROI or a robust F3 OOS calibration improvement versus raw fair.**

Calibration gains are microscopic and do not transfer: best F3 OOS all-row Brier is 0.128555 (LADDER_MONOTONE_CALIBRATED) vs RAW_FAIR 0.128568 — skill vs fair +0.000096, date-clustered paired CI spans 0 (p=0.53, q=0.83). On F3 zero-refit prior-fit every new variant is **worse** than raw fair (best 0.128067 LADDER_MONOTONE_CALIBRATED vs 0.127993, skill -0.000582); SPORT_MARKET_EB_PLATT is significantly harmful (+0.004342 log-loss, CI [0.002575, 0.006198], q=0.000). All-bet F3 OOS ROI post-fee is -0.0912 (raw vig plus exact Kalshi taker fee); F3 prior-fit all-bet ROI post-fee is -0.0921. 0/43 take-rule ROI tests survived BH/Holm; best positive cell is BIN20_EB_RATE_SHRINK f3_oos near_miss_yes at +0.0615 (n=614, date CI [-0.098, 0.213], p=0.250, q=0.567) — noise.

Historical OOS calibration improvements exist but are smaller than v1's already-tiny gains: the largest beneficial survivor is -0.000100 log-loss (LADDER_MONOTONE_CALIBRATED hist_oos all vs raw fair; 390 dates). On the F3 real-ask holdout that variant's skill is only +0.000096 (not significant).

## Strongest counterargument

Counterargument: several new variants (recency-weighted Platt, inverse-side pair averaging, ladder-monotone projection, quadratic logit) slightly reduce historical OOS Brier/log-loss and nominally improve F3 OOS Brier by ~1e-5 relative to raw fair, with LADDER_MONOTONE_CALIBRATED and SIDE_PAIR_SYMMETRIC_PLATT showing tiny BH/Holm-surviving improvements vs GLOBAL_PLATT (deltas ~1e-9 to 1e-6). Why the verdict stays NO EDGE: (1) the historical survivor magnitude is -0.000100 log-loss (0.01% skill), far below any tradeable edge after fees; (2) the F3 OOS improvement is +0.000096 Brier skill vs fair with a paired CI spanning zero (p=0.53, q=0.83), and the "significant" micro-deltas are near-zero numerical differences where the variant nearly equals GLOBAL_PLATT (F3 has only 141/20,155 = 0.70% ladder monotonicity violations); (3) on the zero-refit F3 prior-fit holdout all six variants are worse than raw fair, and two are significantly harmful; (4) every fee-adjusted ask-side ROI is deeply negative (best take cell +0.0615 with CI spanning 0; all-bet -0.0912 / -0.0921); and (5) near-miss/inverse-side diagnostics show no exploitable bias (F3 OOS near_miss_yes hit-fair -0.0009, near_miss_no +0.0010; ROI post-fee -0.1198 / -0.0558).

## Hard rules and guardrails

- Research only; no bets, orders or trading APIs; no git commit/push; no edits to `game_model.py`, `picks.py`, recorders, loops or running processes.
- SQLite databases were not opened (read-only derived parquet inputs only); credential files were not read or printed.
- All new files are inside `research/freebuff_runs/fbq_fs_20261229_1534_0096_work_v2/`; target report paths are new versioned filenames checked with `git ls-files --error-unmatch` (not tracked, so nothing was overwritten; prior v1 report left untouched).
- **CoS-064(1) synthetic-ask ban:** `translated_main_fair` (fair == ask, zero-vig) rows excluded at input build; 0 synthetic rows used. Historical rows are real-vig (`consensus_main`, `book_contract`, `book_game_contract`) and reported as a real-vig proxy, not an executable Kalshi edge claim; F3 rows are real Kalshi asks, reported separately.
- **CoS-064(2) ET joins + F3 gate:** F3 uses `slate_date` (America/New_York), verified 1.0 match against `game_start_utc` converted to ET (see reused input summary); 21 ET dates and 60,191 legs pass the 15+ dates / 23k+ legs gate; no raw UTC `[:10]` slicing.
- **CoS-064(3) maker adverse selection:** no maker-priced ROI or EDGE claim is made; all ROI uses taker ask + exact one-contract fee ceil(0.07*p*(1-p)); `maker_roi_claims=0`.
- **CoS-108 compute offload:** all heavy walk-forward fitting/evaluation ran on Agent37 Tier 2 (`bench_agent37_v2.py`, 249.7s runtime, 8 GB); local Python only built/validated compact summaries.
- **Disk hygiene:** temporary prediction parquets (`preds_hist_oos.parquet`, `preds_f3_oos.parquet`, `preds_f3_priorfit.parquet`) and all `_tmp_*` eval/blind files were deleted after frozen_eval/blind_recompute; shared inputs under `fbq_fs_20261229_1534_0096_work/agent37_in` were reused read-only and not modified.

## Data provenance and coverage

| Item | Value |
|---|---|
| Historical real-vig panel (input) | 318,550 rows; sources {'consensus_main': 147886, 'book_contract': 102378, 'book_game_contract': 68286}; max date 2026-04-16 |
| Historical sport counts | {'NBA|2023-24': 49424, 'NBA|2024-25': 50512, 'NBA|2025-26': 47950, 'NCAAB|2024-25': 34342, 'NCAAB|2025-26': 33944, 'NFL|2023-24': 25258, 'NFL|2024-25': 27650, 'NFL|2025-26': 29168, 'NHL|2023-24': 8046, 'NHL|2024-25': 6070, 'NHL|2025-26': 6186} |
| F3 real-ask panel (input) | 60,191 rows, 30,183 tickers, 21 ET dates (2026-12-03..2026-12-26); sports {'NBA': 29252, 'NCAAB': 26144, 'NHL': 4795} |
| F3 filters | pregame, ask_valid, bid>0, ask in (0,1), spread<=0.05, minutes_to_tip>0, hit in (0,1); sides no 30,155 / yes 30,036; ET match 1.0 |
| F3 full-coverage gate | dates>=15: True (21 dates); legs>=23k: True (60,191 legs) |
| Excluded dates | 2026-11-28, 2026-11-29 |
| Historical OOS rows (walk-forward) | 201,480 rows; 390 dates; 7,198 games; H1 train 82,728 -> test 84,232; H2 train 201,302 -> test 117,248 |
| F3 Design-B folds | F3A train 12-03..12-06 -> test 12-07..12-13 (20,451 rows, 7 dates); F3B train 12-03..12-13 -> test 12-14..12-19 (11,864 rows, 5 dates); F3C train 12-03..12-19 -> test 12-21..12-26 (15,773 rows, 5 dates) |
| F3 OOS total | 48,088 rows; 17 ET dates; 719 games; gid overlap 0 across folds; all train_after_test false |
| F3 prior-fit protocol | train all hist real-vig (318,550 rows, max 2026-04-16) -> all F3 rows (60,191 rows, 2026-12-03..2026-12-26); zero refit; gid overlap 0 |
| Pregame-only framing | Ladder roles and mid/ask/fair are pregame snapshots; hit is the resolved binary outcome. |

## Variants and definitions

| Variant | Definition |
|---|---|
| RECENCY_WEIGHTED_PLATT | New. 2-param Platt on logit(p_mkt) weighted by exponential date recency (half-life 90 days, age from train max date), EB-shrunk toward unweighted global Platt with K=100. |
| BIN20_EB_RATE_SHRINK | New. 20 equal-width p_mkt bins; per-bin empirical hit rate shrunk toward global Platt prediction with Beta pseudo-count K=200; PAVA non-decreasing projection across bins. |
| SPORT_MARKET_EB_PLATT | New. Platt fit per (sport x market) segment, EB-shrunk toward global Platt with K=250. |
| SIDE_PAIR_SYMMETRIC_PLATT | New. Global Platt, then YES/NO calibrated estimates averaged on the same (date, ladder, line) snapshot (inverse-side symmetrization); no outcome use. |
| LADDER_MONOTONE_CALIBRATED | New. Global Platt, then per-ladder PAVA non-increasing projection across sorted unique lines on YES-equivalent probabilities (fixes the 141 F3 adjacent monotonicity violations); no outcome use. |
| QUADRATIC_LOGIT_CALIBRATION | New. L2 logistic regression on standardized logit(p_mkt) and its squared term (curvature/asymmetry beyond Platt). |
| GLOBAL_PLATT | Reference only (paired baseline in ledger). Global 2-param logistic Platt on logit(mid/fair), fit per fold / all hist for prior-fit. |
| RAW_FAIR | Reference. Raw real-vig fair (hist) / mid (F3). |
| RAW_ASK | Reference. Raw real-vig consensus ask (historical proxy) / real Kalshi ask (F3). |

All six new variants use only features present in both historical and F3 panels, so all six run on hist_oos, f3_oos and f3_priorfit. Every tested variant and reference is counted in the multiple-testing ledger.

## Near-miss lines and inverse-side diagnostics (OOS)

| Protocol | Subset | n | Dates | Games | Hit | Mean fair | Mean ask | Hit-fair | Brier raw fair | ECE raw fair | ROI post-fee all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| hist_oos | all | 201,480 | 390 | 7,198 | 0.5000 | 0.5000 | 0.5324 | 0.000000 | 0.241684 | 0.004336 | -0.099623 |
| hist_oos | main_yes | 83,587 | 390 | 7,198 | 0.4945 | 0.5082 | 0.5399 | -0.013628 | 0.241551 | 0.014577 | -0.120226 |
| hist_oos | main_no | 83,587 | 390 | 7,198 | 0.5055 | 0.4918 | 0.5243 | 0.013628 | 0.241551 | 0.014577 | -0.079321 |
| hist_oos | near_miss_yes | 10,794 | 215 | 533 | 0.4805 | 0.4903 | 0.5234 | -0.009842 | 0.240840 | 0.014128 | -0.118227 |
| hist_oos | near_miss_no | 10,794 | 215 | 533 | 0.5195 | 0.5097 | 0.5443 | 0.009842 | 0.240840 | 0.014128 | -0.081674 |
| f3_oos | all | 48,088 | 17 | 719 | 0.5013 | 0.5013 | 0.5112 | 0.000029 | 0.128568 | 0.006193 | -0.091196 |
| f3_oos | main_yes | 8,057 | 17 | 719 | 0.3907 | 0.3950 | 0.4042 | -0.004296 | 0.170397 | 0.012981 | -0.114933 |
| f3_oos | main_no | 8,052 | 17 | 718 | 0.6102 | 0.6058 | 0.6150 | 0.004346 | 0.170500 | 0.013449 | -0.059244 |
| f3_oos | near_miss_yes | 8,751 | 17 | 697 | 0.3963 | 0.3972 | 0.4071 | -0.000923 | 0.125395 | 0.005765 | -0.119806 |
| f3_oos | near_miss_no | 8,757 | 17 | 694 | 0.6044 | 0.6035 | 0.6133 | 0.000960 | 0.125309 | 0.007979 | -0.055811 |
| f3_priorfit | all | 60,191 | 21 | 953 | 0.5014 | 0.5014 | 0.5113 | 0.000027 | 0.127993 | 0.004254 | -0.092051 |
| f3_priorfit | main_yes | 10,021 | 21 | 953 | 0.3840 | 0.3877 | 0.3967 | -0.003703 | 0.170689 | 0.011755 | -0.108184 |
| f3_priorfit | main_no | 10,018 | 21 | 952 | 0.6169 | 0.6131 | 0.6222 | 0.003751 | 0.170738 | 0.011722 | -0.056555 |
| f3_priorfit | near_miss_yes | 10,567 | 21 | 929 | 0.3925 | 0.3923 | 0.4020 | 0.000251 | 0.126101 | 0.004055 | -0.109139 |
| f3_priorfit | near_miss_no | 10,578 | 21 | 926 | 0.6082 | 0.6085 | 0.6182 | -0.000207 | 0.125970 | 0.006396 | -0.064930 |

Near-miss/inverse-side readout: F3 OOS near-miss YES hit-minus-fair is -0.000923 and near-miss NO is +0.000960; near-miss YES all-bet ROI post-fee is -0.119806 vs near-miss NO -0.055811. Both sides lose after fees, so there is no exploitable inverse-side bias in the F3 real-ask holdout. The inverse-side / ladder variants do not improve near-miss calibration (all near-miss skill vs fair <= 0, differences <0.001 Brier) and do not flip ROI.

## Calibration results — all subsets (OOS / walk-forward)

### Historical walk-forward OOS (real-vig; ask is proxy)

| Variant | n | Dates | Hit | Mean p | Mean fair | Mean ask | Brier | Log loss | ECE | Cal slope | Skill vs fair | Skill vs ask | ROI post-fee all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RECENCY_WEIGHTED_PLATT | 201,480 | 390 | 0.5000 | 0.500000 | 0.500000 | 0.532369 | 0.241667 | 0.675066 | 0.001870 | 0.9805 | 0.000071 | 0.004410 | -0.099623 |
| BIN20_EB_RATE_SHRINK | 201,480 | 390 | 0.5000 | 0.499607 | 0.500000 | 0.532369 | 0.241736 | 0.675222 | 0.002287 | 0.9963 | -0.000212 | 0.004127 | -0.099623 |
| SPORT_MARKET_EB_PLATT | 201,480 | 390 | 0.5000 | 0.500000 | 0.500000 | 0.532369 | 0.241686 | 0.675092 | 0.001573 | 0.9773 | -0.000007 | 0.004332 | -0.099623 |
| SIDE_PAIR_SYMMETRIC_PLATT | 201,480 | 390 | 0.5000 | 0.500000 | 0.500000 | 0.532369 | 0.241664 | 0.675065 | 0.002286 | 1.0170 | 0.000086 | 0.004425 | -0.099623 |
| LADDER_MONOTONE_CALIBRATED | 201,480 | 390 | 0.5000 | 0.500000 | 0.500000 | 0.532369 | 0.241651 | 0.675039 | 0.002874 | 1.0183 | 0.000140 | 0.004478 | -0.099623 |
| QUADRATIC_LOGIT_CALIBRATION | 201,480 | 390 | 0.5000 | 0.500000 | 0.500000 | 0.532369 | 0.241664 | 0.675065 | 0.002272 | 1.0166 | 0.000086 | 0.004425 | -0.099623 |
| RAW_FAIR | 201,480 | 390 | 0.5000 | 0.500000 | 0.500000 | 0.532369 | 0.241684 | 0.675139 | 0.004336 | 1.0762 | n/a | n/a | -0.099623 |
| RAW_ASK | 201,480 | 390 | 0.5000 | 0.532369 | 0.500000 | 0.532369 | 0.242738 | 0.677376 | 0.032369 | 1.0097 | n/a | n/a | -0.099623 |

### F3 Design-B OOS (real Kalshi asks)

| Variant | n | Dates | Hit | Mean p | Mean fair | Mean ask | Brier | Log loss | ECE | Cal slope | Skill vs fair | Skill vs ask | ROI post-fee all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RECENCY_WEIGHTED_PLATT | 48,088 | 17 | 0.5013 | 0.501303 | 0.501281 | 0.511159 | 0.128556 | 0.412873 | 0.006286 | 0.9976 | 0.000088 | 0.001070 | -0.091196 |
| BIN20_EB_RATE_SHRINK | 48,088 | 17 | 0.5013 | 0.501521 | 0.501281 | 0.511159 | 0.128568 | 0.413015 | 0.006142 | 0.9975 | 0.000001 | 0.000983 | -0.091196 |
| SPORT_MARKET_EB_PLATT | 48,088 | 17 | 0.5013 | 0.501300 | 0.501281 | 0.511159 | 0.128670 | 0.413466 | 0.005557 | 0.9947 | -0.000794 | 0.000189 | -0.091196 |
| SIDE_PAIR_SYMMETRIC_PLATT | 48,088 | 17 | 0.5013 | 0.501286 | 0.501281 | 0.511159 | 0.128556 | 0.412872 | 0.006293 | 0.9974 | 0.000089 | 0.001071 | -0.091196 |
| LADDER_MONOTONE_CALIBRATED | 48,088 | 17 | 0.5013 | 0.501289 | 0.501281 | 0.511159 | 0.128555 | 0.412861 | 0.006292 | 0.9975 | 0.000096 | 0.001078 | -0.091196 |
| QUADRATIC_LOGIT_CALIBRATION | 48,088 | 17 | 0.5013 | 0.501365 | 0.501281 | 0.511159 | 0.128556 | 0.412870 | 0.006298 | 0.9980 | 0.000091 | 0.001073 | -0.091196 |
| RAW_FAIR | 48,088 | 17 | 0.5013 | 0.501281 | 0.501281 | 0.511159 | 0.128568 | 0.412886 | 0.006193 | 1.0150 | n/a | n/a | -0.091196 |
| RAW_ASK | 48,088 | 17 | 0.5013 | 0.511159 | 0.501281 | 0.511159 | 0.128694 | 0.413693 | 0.011615 | 1.0096 | n/a | n/a | -0.091196 |

### F3 zero-refit prior-fit (real Kalshi asks)

| Variant | n | Dates | Hit | Mean p | Mean fair | Mean ask | Brier | Log loss | ECE | Cal slope | Skill vs fair | Skill vs ask | ROI post-fee all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RECENCY_WEIGHTED_PLATT | 60,191 | 21 | 0.5014 | 0.501397 | 0.501376 | 0.511300 | 0.128096 | 0.412249 | 0.010983 | 0.9345 | -0.000804 | 0.000193 | -0.092051 |
| BIN20_EB_RATE_SHRINK | 60,191 | 21 | 0.5014 | 0.503144 | 0.501376 | 0.511300 | 0.128274 | 0.414789 | 0.015597 | 0.9083 | -0.002198 | -0.001198 | -0.092051 |
| SPORT_MARKET_EB_PLATT | 60,191 | 21 | 0.5014 | 0.501267 | 0.501376 | 0.511300 | 0.128869 | 0.415878 | 0.008465 | 1.0312 | -0.006843 | -0.005840 | -0.092051 |
| SIDE_PAIR_SYMMETRIC_PLATT | 60,191 | 21 | 0.5014 | 0.501395 | 0.501376 | 0.511300 | 0.128068 | 0.412092 | 0.009746 | 0.9414 | -0.000588 | 0.000410 | -0.092051 |
| LADDER_MONOTONE_CALIBRATED | 60,191 | 21 | 0.5014 | 0.501396 | 0.501376 | 0.511300 | 0.128067 | 0.412081 | 0.009745 | 0.9415 | -0.000582 | 0.000415 | -0.092051 |
| QUADRATIC_LOGIT_CALIBRATION | 60,191 | 21 | 0.5014 | 0.501405 | 0.501376 | 0.511300 | 0.128071 | 0.412112 | 0.009862 | 0.9405 | -0.000615 | 0.000383 | -0.092051 |
| RAW_FAIR | 60,191 | 21 | 0.5014 | 0.501376 | 0.501376 | 0.511300 | 0.127993 | 0.411536 | 0.004254 | 1.0169 | n/a | n/a | -0.092051 |
| RAW_ASK | 60,191 | 21 | 0.5014 | 0.511300 | 0.501376 | 0.511300 | 0.128120 | 0.412343 | 0.010942 | 1.0113 | n/a | n/a | -0.092051 |

### Near-miss subsets calibration (F3 OOS, all variants)

| Variant | Subset | n | Hit | Mean p | Brier | Log loss | ECE | Skill vs fair | ROI post-fee all |
|---|---|---|---|---|---|---|---|---|---|
| RECENCY_WEIGHTED_PLATT | near_miss_no | 8,757 | 0.6044 | 0.604284 | 0.125318 | 0.408278 | 0.008119 | -0.000066 | -0.055811 |
| BIN20_EB_RATE_SHRINK | near_miss_no | 8,757 | 0.6044 | 0.604185 | 0.125619 | 0.409416 | 0.010057 | -0.002472 | -0.055811 |
| SPORT_MARKET_EB_PLATT | near_miss_no | 8,757 | 0.6044 | 0.604325 | 0.125439 | 0.408679 | 0.007770 | -0.001034 | -0.055811 |
| SIDE_PAIR_SYMMETRIC_PLATT | near_miss_no | 8,757 | 0.6044 | 0.604274 | 0.125318 | 0.408278 | 0.008124 | -0.000066 | -0.055811 |
| LADDER_MONOTONE_CALIBRATED | near_miss_no | 8,757 | 0.6044 | 0.604272 | 0.125318 | 0.408281 | 0.008126 | -0.000068 | -0.055811 |
| QUADRATIC_LOGIT_CALIBRATION | near_miss_no | 8,757 | 0.6044 | 0.604328 | 0.125317 | 0.408273 | 0.008324 | -0.000059 | -0.055811 |
| RAW_FAIR | near_miss_no | 8,757 | 0.6044 | 0.603470 | 0.125309 | 0.408243 | 0.007979 | n/a | -0.055811 |
| RAW_ASK | near_miss_no | 8,757 | 0.6044 | 0.613307 | 0.125349 | 0.408265 | 0.010580 | n/a | -0.055811 |
| RECENCY_WEIGHTED_PLATT | near_miss_yes | 8,751 | 0.3963 | 0.396441 | 0.125404 | 0.408551 | 0.008090 | -0.000066 | -0.119806 |
| BIN20_EB_RATE_SHRINK | near_miss_yes | 8,751 | 0.3963 | 0.396735 | 0.125492 | 0.408937 | 0.008529 | -0.000772 | -0.119806 |
| SPORT_MARKET_EB_PLATT | near_miss_yes | 8,751 | 0.3963 | 0.396398 | 0.125525 | 0.408951 | 0.007739 | -0.001034 | -0.119806 |
| SIDE_PAIR_SYMMETRIC_PLATT | near_miss_yes | 8,751 | 0.3963 | 0.396419 | 0.125404 | 0.408550 | 0.008094 | -0.000066 | -0.119806 |
| LADDER_MONOTONE_CALIBRATED | near_miss_yes | 8,751 | 0.3963 | 0.396413 | 0.125405 | 0.408560 | 0.008088 | -0.000074 | -0.119806 |
| QUADRATIC_LOGIT_CALIBRATION | near_miss_yes | 8,751 | 0.3963 | 0.396526 | 0.125402 | 0.408545 | 0.008541 | -0.000055 | -0.119806 |
| RAW_FAIR | near_miss_yes | 8,751 | 0.3963 | 0.397221 | 0.125395 | 0.408514 | 0.005765 | n/a | -0.119806 |
| RAW_ASK | near_miss_yes | 8,751 | 0.3963 | 0.407061 | 0.125609 | 0.409739 | 0.012667 | n/a | -0.119806 |

## Paired deltas and multiple-testing ledger

Ledger rows: **403** (360 calibration tests, 43 take-rule ROI tests); variants covered: 6 new plus GLOBAL_PLATT / RAW_FAIR / RAW_ASK. BH q<=0.05 rows: 61; Holm p<=0.05 rows: 47; minimum p: 0.000000; minimum BH q: 0.000000. Paired deltas use game-cluster and date-cluster bootstrap (B=300, seed 20261229); ROI uses one-sided p(ROI<=0); BH/Holm cover all ledger rows including references.

Beneficial calibration survivor rows (negative delta, both game/date 95% CIs below 0, BH q<=0.05, Holm p<=0.05): **13** — 8 are hist_oos (including the largest -0.000100 log-loss and -0.000034 Brier, LADDER_MONOTONE_CALIBRATED vs raw fair), while 3 are f3_priorfit and 2 are f3_oos but all 5 are near-zero deltas vs GLOBAL_PLATT (|delta|<=6.6e-7). None is a meaningful F3 real-ask gain. Harmful survivor rows: **34** — largest +0.004342 log-loss (SPORT_MARKET_EB_PLATT f3_priorfit all vs raw fair, date CI [0.002575, 0.006198], q=0.000), i.e. prior-fit segment/tail overfit. Take-rule ROI survivors (positive, date CI>0, p<=0.05, q<=0.05): **0**.

Top harmful calibration survivors:

| Protocol | Variant | Subset | Metric | Baseline | Delta | CI date lo | CI date hi | q BH |
|---|---|---|---|---|---|---|---|---|
| f3_priorfit | SPORT_MARKET_EB_PLATT | all | logloss_delta | raw_fair | 0.004342 | 0.002575 | 0.006198 | 0.0000 |
| f3_priorfit | SPORT_MARKET_EB_PLATT | all | logloss_delta | global_platt | 0.003787 | 0.002067 | 0.005697 | 0.0000 |
| f3_priorfit | BIN20_EB_RATE_SHRINK | all | logloss_delta | raw_fair | 0.003253 | 0.002083 | 0.004485 | 0.0000 |
| f3_priorfit | SPORT_MARKET_EB_PLATT | near_miss_no | logloss_delta | raw_fair | 0.003170 | 0.001511 | 0.005486 | 0.0000 |
| f3_priorfit | SPORT_MARKET_EB_PLATT | near_miss_yes | logloss_delta | raw_fair | 0.003162 | 0.001549 | 0.005293 | 0.0000 |
| f3_priorfit | BIN20_EB_RATE_SHRINK | all | logloss_delta | global_platt | 0.002698 | 0.001736 | 0.003690 | 0.0000 |

Best take-rule ROI cells (none significant):

| Protocol | Variant | Subset | n take | Take share | ROI post-fee | CI date lo | CI date hi | p(<=0) | q BH |
|---|---|---|---|---|---|---|---|---|---|
| f3_oos | BIN20_EB_RATE_SHRINK | near_miss_yes | 614 | 0.0702 | 0.06153 | -0.09778 | 0.21282 | 0.2500 | 0.5672 |
| hist_oos | SPORT_MARKET_EB_PLATT | all | 325 | 0.0016 | 0.06134 | -0.13617 | 0.23982 | 0.2900 | 0.6024 |
| f3_priorfit | BIN20_EB_RATE_SHRINK | near_miss_yes | 1,351 | 0.1279 | 0.00424 | -0.03898 | 0.04517 | 0.4433 | 0.7595 |
| f3_oos | BIN20_EB_RATE_SHRINK | main_no | 700 | 0.0869 | 0.00407 | -0.04405 | 0.05586 | 0.4433 | 0.7595 |
| f3_oos | SPORT_MARKET_EB_PLATT | near_miss_yes | 77 | 0.0088 | 0.00386 | -0.05816 | 0.05321 | 0.4633 | 0.7748 |
| f3_priorfit | SIDE_PAIR_SYMMETRIC_PLATT | near_miss_yes | 676 | 0.0640 | -0.00562 | -0.03101 | 0.02220 | 0.6433 | 0.8909 |
| f3_priorfit | QUADRATIC_LOGIT_CALIBRATION | near_miss_yes | 676 | 0.0640 | -0.00562 | -0.03101 | 0.02220 | 0.6433 | 0.8909 |
| f3_priorfit | LADDER_MONOTONE_CALIBRATED | near_miss_yes | 675 | 0.0639 | -0.00586 | -0.03182 | 0.02220 | 0.6767 | 0.9307 |

F3 OOS take-rule ROI is negative in every cell except two insignificant noise cells (BIN20 near_miss_yes +0.0615, SPORT_MARKET near_miss_yes +0.0039); F3 prior-fit take-rule ROI is negative in every cell; historical real-vig proxy take cells are mostly negative. No take cell becomes a significant positive after exact fee.

## Frozen evaluator logging

`frozen_evaluator.py` evaluated every new candidate variant x protocol x subset with n>=50: **90 calls**, 90 ok, 0 crashes; all logged to `experiment_log.jsonl` as `discard` (study_id FBQ-FS-20261229-1534-0096, family calibration_probability_models). Brier/ROI were recomputed from the raw OOS prediction rows; the evaluator's market baseline is the ask price (including vig), so its `brier_skill_vs_market` (+0.001078 on the primary F3 OOS cell) is not a fair-price skill score: versus raw fair the same cell has skill +0.000096.

| F3 OOS all — variant | n | Brier | Log loss | ECE | ROI pre-fee | ROI post-fee | p(ROI<=0) | Brier skill vs ask | Label sanity | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| RECENCY_WEIGHTED_PLATT | 48,088 | 0.128556 | 0.412873 | 0.006286 | -0.05542 | -0.091196 | 1.0000 | 0.001070 | OK | discard |
| BIN20_EB_RATE_SHRINK | 48,088 | 0.128568 | 0.413015 | 0.006142 | -0.05542 | -0.091196 | 1.0000 | 0.000983 | OK | discard |
| SPORT_MARKET_EB_PLATT | 48,088 | 0.128670 | 0.413466 | 0.005557 | -0.05542 | -0.091196 | 1.0000 | 0.000189 | OK | discard |
| SIDE_PAIR_SYMMETRIC_PLATT | 48,088 | 0.128556 | 0.412872 | 0.006293 | -0.05542 | -0.091196 | 1.0000 | 0.001071 | OK | discard |
| LADDER_MONOTONE_CALIBRATED | 48,088 | 0.128555 | 0.412861 | 0.006292 | -0.05542 | -0.091196 | 1.0000 | 0.001078 | OK | discard |
| QUADRATIC_LOGIT_CALIBRATION | 48,088 | 0.128556 | 0.412870 | 0.006298 | -0.05542 | -0.091196 | 1.0000 | 0.001073 | OK | discard |

## Blind recomputation check

Primary canonical cell: **LADDER_MONOTONE_CALIBRATED / f3_oos / all** (temporary prediction CSV deleted after the check). Summary of frozen claims: n=48,088, Brier=0.128555, log_loss=0.412861, ROI post-fee=-0.091196, ECE=0.006292. `blind_recompute.py` result: **PROMOTE_OK** (reproduction_ok=True; label_sanity=OK; split=CLEAN; claim comparisons all MATCH). The PROMOTE_OK label is a reproduction-gate result, not an economic-edge verdict: versus raw fair the cell improves Brier by only 0.000013 (skill +0.000096, paired CI spans 0) and post-fee ROI is deeply negative. Study verdict stays NO EDGE.

## Leakage and guardrail checks

| Check | Result |
|---|---|
| Cutoff 2026-12-26 | hist_max_date=2026-04-16; f3_max_date=2026-12-26 |
| Chronological splits | hist_train_after_test=False; f3_train_after_test=False; priorfit_train_after_test=False |
| ID separation | zero_gid_overlap_hist=True; zero_gid_overlap_f3=True |
| Causal variants | Recency weights/bins/segments fit on strictly earlier dates within folds; side-pair and ladder projections use only same-snapshot market probabilities, no outcomes |
| Synthetic ask ban | synthetic_translated_main_fair_rows_used=0 |
| Real asks F3 / maker | real_kalshi_asks_f3=True; maker_roi_claims=0 |
| SQLite / live changes | sqlite_opened=False; no live model edits; no bets/orders; no git commit/push |
| F3 ET date verification | slate_date matches America/New_York date from game_start_utc: 1.0 |
| F3 coverage gate | dates>=15 True (21); legs>=23k True (60,191) |
| Report overwrite guard | v2 report paths were new/untracked; prior v1 report not modified |

## Artifacts and disk hygiene

Compact artifacts kept in `research/freebuff_runs/fbq_fs_20261229_1534_0096_work_v2/`:

| Artifact | Purpose |
|---|---|
| bench_agent37_v2.py | Agent37 bench script (6 new variants, roles, folds, ledger) |
| build_inputs.py / build_inputs_summary.json | Reused input-build script and coverage/ET audit summary (inputs reused read-only from v1 agent37_in) |
| a37_out_v2/000/output/bench_results.json | Compact bench summary (coverage, split audits, leakage, survivor counts) |
| a37_out_v2/000/output/calibration_summary.csv | Calibration metrics for all variants/protocols/subsets |
| a37_out_v2/000/output/multiple_testing_ledger.csv | Full multiple-testing ledger (403 rows) |
| a37_out_v2/000/output/near_miss_diagnostics.csv | Near-miss/inverse-side diagnostics |
| bench_summary_v2.json | Compact extracted results summary |
| finalize_eval_v2.py | Frozen evaluator + blind recompute runner |
| frozen_eval_summary_v2.json | 90 frozen evaluator calls/rows |
| blind_recompute_summary_v2.json | Blind recompute result (PROMOTE_OK, reproduction only) |

Temporary prediction parquets (`preds_hist_oos.parquet`, `preds_f3_oos.parquet`, `preds_f3_priorfit.parquet`) and `_tmp_*` directories were deleted after evaluation; shared input parquets and other studies' files were not touched.

## Six-line summary

1. Tested 6 new calibration variants walk-forward across ALL sports on 201,480 hist real-vig OOS, 48,088 F3 Dec-2026 real-ask OOS, and 60,191 F3 prior-fit zero-refit rows.
2. Best F3 OOS Brier is 0.128555 (LADDER_MONOTONE_CALIBRATED) vs raw fair 0.128568 (skill +0.000096, p=0.53, q=0.83, not significant).
3. On F3 prior-fit, all 6 variants are worse than raw fair (best skill -0.000582); SPORT_MARKET_EB_PLATT is significantly harmful (+0.004342 log-loss).
4. 0/43 take-rule ROI tests survived BH/Holm; all-bet F3 OOS ROI post-fee is -0.0912 (-0.0921 prior-fit).
5. Near-miss/inverse-side: F3 OOS hit-fair -0.0009 YES / +0.0010 NO; ROI post-fee -0.1198 / -0.0558 — no exploitable bias.
6. Verdict: NO EDGE, EDGE=False, DEPLOYABLE FIX=False; frozen evaluator 90/90 logged discard, blind recompute PROMOTE_OK (reproduction only).
