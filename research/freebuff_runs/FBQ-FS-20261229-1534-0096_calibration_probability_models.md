# FBQ-FS-20261229-1534-0096 — calibration probability models (ALL)

- **Study ID:** FBQ-FS-20261229-1534-0096
- **Family:** calibration_probability_models
- **Sport scope:** ALL (NBA, NFL, NHL, NCAAB)
- **Data cutoff:** 2026-12-26 (fitting only; F3 forward window ends 2026-12-26)
- **Verdict:** NO EDGE — EDGE=False; DEPLOYABLE FIX=False

## Headline

Seven new walk-forward calibration variants were tested across ALL sports on **201,480 historical real-vig OOS rows** (walk-forward H1 2023-24 -> 2024-25 and H2 2023-24+2024-25 -> 2025-26; synthetic zero-vig `translated_main_fair` excluded), **48,088 F3 December-2026 real-Kalshi-ask OOS rows** (Design-B rolling-origin folds F3A/F3B/F3C, 17 ET slate dates, 719 games), and **60,191 F3 zero-refit prior-fit rows** (calibration maps fit on all historical real-vig seasons <= 2026-04-16, applied zero-refit to all F3 Dec-2026 real-ask rows — the FBQ-188 prior-fit protocol). **No variant produced a positive fee-adjusted taker ROI or a robust F3 OOS calibration improvement versus raw fair.** 0/50 take-rule ROI tests survived BH/Holm; the single positive ROI point estimate (+0.181, TIME_TO_TIP_BAND_PLATT f3_oos all, n=248) has a date-clustered CI of [-0.331, 0.647] (p=0.377) and is noise. Best significant-free take-rule cell is TIME_TO_TIP_BAND_PLATT f3_oos main_no at -0.0129 (CI [-0.0463, 0.0094]); all other cells are more negative. All-bet F3 OOS ROI post-fee is -0.0912 in every cell (raw vig plus exact Kalshi taker fee).

Historical calibration improvements exist but are microscopic: the largest beneficial survivor is -0.000473 log-loss (NEARMISS_SPLIT_PLATT hist_oos main, raw-vig proxy, 390 dates) — about 0.05% skill — and it does not transfer to the F3 real-ask holdout, where every variant is at or below raw fair on Brier (best: PRIORFIT_LINEAR_OFFSET 0.128588 vs RAW_FAIR 0.128568; worst PRIORFIT_HISTGBM_BAND80 0.129943, i.e. harmful).

## Strongest counterargument

Counterargument: historical OOS shows small but statistically significant calibration gains (up to -0.00047 log-loss, BH/Holm significant on 390 dates), so some variants do improve probability estimates on historical real-vig proxies. Why the verdict remains NO EDGE: (1) the magnitude is ~0.0005 log-loss (0.05% skill), two orders of magnitude below any tradeable edge after fees; (2) the gains are confined to historical OOS and vanish in the F3 real-ask holdout — every variant's F3 OOS Brier is >= raw fair, most worse; (3) the harmful survivor is large (+0.0443 log-loss, PRIORFIT_HISTGBM_BAND80 f3_priorfit near_miss_no — tail-band overfit), so the family is not robustly beneficial; (4) every fee-adjusted ask-side ROI is deeply negative (best take cell -0.0129; all-bet -0.0912); and (5) the near-miss/inverse-side check shows no exploitable bias (F3 OOS near_miss_yes hit-fair -0.0009, near_miss_no +0.0010; ROI post-fee -0.1198 / -0.0558).

## Hard rules and guardrails

- Research only; no bets, orders or trading APIs; no git commit/push; no edits to `game_model.py`, `picks.py`, recorders, loops or running processes; no Freebuff tmux sessions touched.
- SQLite databases were not opened (read-only derived parquet inputs only; `data/odds_hist.db` not queried); credential files were not read or printed.
- All new files are inside `research/freebuff_runs/`; target report paths were checked with `git ls-files --error-unmatch` and are not git-tracked, so nothing was overwritten.
- **CoS-064(1) synthetic-ask ban:** `translated_main_fair` (fair == ask, zero-vig) rows excluded at input build; 0 synthetic rows used. Historical rows are real-vig (`consensus_main`, `book_contract`, `book_game_contract`) and reported as a real-vig proxy, not an executable Kalshi edge claim; F3 rows are real Kalshi asks, reported separately.
- **CoS-064(2) ET joins + F3 gate:** F3 uses `slate_date` (America/New_York), verified 1.0 match against `game_start_utc` converted to ET; 21 ET dates and 60,191 legs pass the 15+ dates / 23k+ legs gate; no raw UTC `[:10]` slicing on box JSONs.
- **CoS-064(3) maker adverse selection:** no maker-priced ROI/EDGE claim is made; all ROI is taker at ask plus exact one-contract Kalshi fee (`ceil(0.07*p*(1-p))`). `maker_fill_simulator.py` is therefore not applicable (no maker claim).
- **Compute offload (CoS-108):** heavy walk-forward fits, HGBM training and bootstrap loops ran on Agent37 Tier 2 via `agent37_runner.py` (8 GB, 1 shard, ~155 s job); local Python only built compact inputs, ran frozen_evaluator/blind checks on already-computed predictions, and formatted this report.
- **Cutoff/leakage:** all fitting used data dated <= 2026-12-26; historical max 2026-04-16, F3 max 2026-12-26; all train periods precede test periods; game-ID overlap 0; player/game priors use strictly earlier dates within each fold; ladder isotonic not used in this variant set (pregame mid/ask only, no outcomes).

## Data provenance and coverage

| Item | Value |
|---|---|
| Historical real-vig panel | 318,550 rows; 590 dates; max date 2026-04-16 |
| Historical sports | NBA 147,886; NFL 82,076; NCAAB 68,286; NHL 20,302 |
| Historical price sources | consensus_main 147,886; book_contract 102,378; book_game_contract 68,286; synthetic translated_main_fair 0 used |
| Historical walk-forward H1 | train 2023-24 (82,728 rows) -> test 2024-25 (84,232 rows; NCAAB excluded, no train season); 2023-09-07..2024-04-18 < 2024-09-05..2025-04-17 |
| Historical walk-forward H2 | train 2023-24+2024-25 (201,302 rows) -> test 2025-26 (117,248 rows incl. NCAAB 33,944); 2023-09-07..2025-04-17 < 2025-09-04..2026-04-16 |
| F3 December-2026 panel | 60,191 rows; 30,183 tickers; 21 ET dates (2026-12-03..2026-12-26); sports NBA 29,252, NCAAB 26,144, NHL 4,795 |
| F3 filters | pregame, ask_valid, bid>0, ask in (0,1), spread<=0.05, minutes_to_tip>0, hit in (0,1); sides no 30,155 / yes 30,036; mid missing 0; ET match from game_start_utc 1.0 |
| F3 full-coverage gate | dates>=15: True (21 dates); legs>=23k: True (60,191 legs) |
| F3 Design-B folds | F3A train 12-03..12-06 -> test 12-07..12-13 (20,451 rows, 7 dates); F3B train 12-03..12-13 -> test 12-14..12-19 (11,864 rows, 5 dates); F3C train 12-03..12-19 -> test 12-21..12-26 (15,773 rows, 5 dates) |
| F3 OOS total | 48,088 rows; 17 ET dates; 719 games; gid overlap 0 across folds; all train_after_test false |
| F3 prior-fit protocol | train all hist real-vig (318,550 rows, max 2026-04-16) -> all F3 rows (60,191 rows, 2026-12-03..2026-12-26); zero refit; gid overlap 0 |
| Pregame-only framing | Ladder roles and mid/ask/fair are pregame snapshots; hit is the resolved binary outcome. |

## Variants and definitions

| Variant | Definition |
|---|---|
| PRIORFIT_LINEAR_OFFSET | New. L2-penalized logistic on logit(fair) + side/line_role one-hots, fit walk-forward (hist H1/H2 and F3 folds) and zero-refit (all hist -> F3). |
| PRIORFIT_HISTGBM | New. HistGradientBoostingClassifier prior-fit on hist/f3-shared features (logit fair, line, alt_dist, sport/market/side/role one-hots), zero-refit. |
| PRIORFIT_HISTGBM_BAND80 | New. Same HGBM prior-fit but predictions replaced by raw fair outside the 0.80-0.99 band (tail-focus, FBQ-188's edge band). |
| PRICE_BAND_SEGMENT_PLATT | New. Platt fit per (price band x side x line_role), bands [0.50,0.65)/[0.65,0.85)/[0.85,0.95)/[0.95,1.00], EB-shrunk K=200 toward global Platt. |
| NEARMISS_SPLIT_PLATT | New. Platt fit per (line_role x side), light EB shrink K=50 toward global Platt; direct near-miss + inverse-side test. |
| TIME_TO_TIP_BAND_PLATT | New, F3 only. Platt per minutes_to_tip band (180/90/60/30/15 min) fit on F3 train dates, EB-shrunk K=100 (DISC-001 time-to-tip analogue, now testable on F3). |
| VOLUME_WEIGHTED_PLATT | New, F3 only. Platt fit weighted by volume+1, EB-shrunk K=100 toward unweighted global Platt (DISC-007 volume-vs-count analogue). |
| GLOBAL_PLATT | Reference. Global 2-param logistic Platt on logit(mid), fit per fold / all hist for prior-fit. |
| RAW_FAIR | Reference. Raw real-vig fair/mid probability (F3 mid). |
| RAW_ASK | Reference. Raw real-vig consensus ask (historical proxy) or real Kalshi ask (F3). |

F3-only variants (TIME_TO_TIP_BAND_PLATT, VOLUME_WEIGHTED_PLATT) require F3-native columns (minutes_to_tip, volume) absent from the historical panel, so they are evaluated on f3_oos Design-B only and are not applicable to f3_priorfit.

## Near-miss lines and inverse-side diagnostics (OOS)

| Protocol | Subset | n | Dates | Games | Hit | Mean fair | Mean ask | Hit-fair | Brier raw fair | ECE raw fair | ROI post-fee all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| hist_oos | all | 201,480 | 390 | 7,198 | 0.5000 | 0.5000 | 0.5324 | 0.00000 | 0.24168 | 0.00434 | -0.0996 |
| hist_oos | main_yes | 83,587 | 390 | 7,198 | 0.4945 | 0.5082 | 0.5399 | -0.01363 | 0.24155 | 0.01458 | -0.1202 |
| hist_oos | main_no | 83,587 | 390 | 7,198 | 0.5055 | 0.4918 | 0.5243 | 0.01363 | 0.24155 | 0.01458 | -0.0793 |
| hist_oos | near_miss_yes | 10,794 | 215 | 533 | 0.4805 | 0.4903 | 0.5234 | -0.00984 | 0.24084 | 0.01413 | -0.1182 |
| hist_oos | near_miss_no | 10,794 | 215 | 533 | 0.5195 | 0.5097 | 0.5443 | 0.00984 | 0.24084 | 0.01413 | -0.0817 |
| f3_oos | all | 48,088 | 17 | 719 | 0.5013 | 0.5013 | 0.5112 | 0.00003 | 0.12857 | 0.00619 | -0.0912 |
| f3_oos | main_yes | 8,057 | 17 | 719 | 0.4042 | 0.3950 | 0.4042 | -0.00430 | 0.17040 | 0.01298 | -0.1149 |
| f3_oos | main_no | 8,052 | 17 | 718 | 0.6150 | 0.6058 | 0.6150 | 0.00435 | 0.17050 | 0.01345 | -0.0592 |
| f3_oos | near_miss_yes | 8,751 | 17 | 697 | 0.3963 | 0.3972 | 0.4071 | -0.00092 | 0.12540 | 0.00577 | -0.1198 |
| f3_oos | near_miss_no | 8,757 | 17 | 694 | 0.6133 | 0.6035 | 0.6133 | 0.00096 | 0.12531 | 0.00798 | -0.0558 |
| f3_priorfit | all | 60,191 | 21 | 953 | 0.5014 | 0.5014 | 0.5113 | 0.00003 | 0.12799 | 0.00425 | -0.0921 |
| f3_priorfit | main_yes | 10,021 | 21 | 953 | 0.3967 | 0.3877 | 0.3967 | -0.00370 | 0.17069 | 0.01176 | -0.1082 |
| f3_priorfit | main_no | 10,018 | 21 | 952 | 0.6222 | 0.6131 | 0.6222 | 0.00375 | 0.17074 | 0.01172 | -0.0566 |
| f3_priorfit | near_miss_yes | 10,567 | 21 | 929 | 0.4020 | 0.3923 | 0.4020 | 0.00025 | 0.12610 | 0.00406 | -0.1091 |
| f3_priorfit | near_miss_no | 10,578 | 21 | 926 | 0.6182 | 0.6085 | 0.6182 | -0.00021 | 0.12597 | 0.00640 | -0.0649 |

Near-miss/inverse-side readout: F3 OOS near-miss YES hit-minus-fair is -0.0009 and near-miss NO is 0.0010; near-miss YES all-bet ROI post-fee is -0.1198 vs near-miss NO -0.0558. Both sides lose after fees, so there is no exploitable inverse-side bias in the F3 real-ask holdout.

## Calibration results — all subsets (OOS / walk-forward)

### Historical walk-forward OOS (real-vig; ask is proxy)

| Variant | n | Dates | Hit | Mean p | Mean fair | Mean ask | Brier | Log loss | ECE | Cal slope | Skill vs fair | Skill vs ask | ROI post-fee all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RAW_FAIR | 201,480 | 390 | 0.5000 | 0.5000 | 0.5000 | 0.5324 | 0.24168 | 0.67514 | 0.00434 | 1.0762 | - | - | -0.0996 |
| RAW_ASK | 201,480 | 390 | 0.5000 | 0.5324 | 0.5000 | 0.5324 | 0.24274 | 0.67738 | 0.03237 | 1.0097 | - | - | -0.0996 |
| GLOBAL_PLATT | 201,480 | 390 | 0.5000 | 0.5000 | 0.5000 | 0.5324 | 0.24166 | 0.67507 | 0.00229 | 1.0170 | 0.00009 | 0.00442 | -0.0996 |
| PRIORFIT_LINEAR_OFFSET | 201,480 | 390 | 0.5000 | 0.5000 | 0.5000 | 0.5324 | 0.24149 | 0.67473 | 0.00214 | 0.9708 | 0.00079 | 0.00507 | -0.0996 |
| PRIORFIT_HISTGBM | 201,480 | 390 | 0.5000 | 0.5000 | 0.5000 | 0.5324 | 0.24194 | 0.67569 | 0.00610 | 0.9690 | -0.00106 | 0.00125 | -0.0996 |
| PRIORFIT_HISTGBM_BAND80 | 201,480 | 390 | 0.5000 | 0.5000 | 0.5000 | 0.5324 | 0.24177 | 0.67548 | 0.00447 | 0.9708 | -0.00036 | 0.00378 | -0.0996 |
| PRICE_BAND_SEGMENT_PLATT | 201,480 | 390 | 0.5000 | 0.5000 | 0.5000 | 0.5324 | 0.24151 | 0.67474 | 0.00157 | 1.0168 | 0.00073 | 0.00501 | -0.0996 |
| NEARMISS_SPLIT_PLATT | 201,480 | 390 | 0.5000 | 0.5000 | 0.5000 | 0.5324 | 0.24150 | 0.67472 | 0.00111 | 1.0173 | 0.00075 | 0.00502 | -0.0996 |

### F3 Design-B OOS (real Kalshi asks)

| Variant | n | Dates | Hit | Mean p | Mean fair | Mean ask | Brier | Log loss | ECE | Cal slope | Skill vs fair | Skill vs ask | ROI post-fee all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RAW_FAIR | 48,088 | 17 | 0.5013 | 0.5013 | 0.5013 | 0.5112 | 0.12857 | 0.41289 | 0.00619 | 1.0150 | - | - | -0.0912 |
| RAW_ASK | 48,088 | 17 | 0.5013 | 0.5112 | 0.5013 | 0.5112 | 0.12869 | 0.41369 | 0.01162 | 1.0096 | - | - | -0.0912 |
| GLOBAL_PLATT | 48,088 | 17 | 0.5013 | 0.5013 | 0.5013 | 0.5112 | 0.12856 | 0.41287 | 0.00629 | 0.9974 | 0.00009 | 0.00107 | -0.0912 |
| PRIORFIT_LINEAR_OFFSET | 48,088 | 17 | 0.5013 | 0.5013 | 0.5013 | 0.5112 | 0.12859 | 0.41298 | 0.00601 | 0.9938 | -0.00016 | 0.00082 | -0.0912 |
| PRIORFIT_HISTGBM | 48,088 | 17 | 0.5009 | 0.5009 | 0.5013 | 0.5112 | 0.12981 | 0.41704 | 0.00898 | 0.9921 | -0.00964 | -0.00334 | -0.0912 |
| PRIORFIT_HISTGBM_BAND80 | 48,088 | 17 | 0.5024 | 0.5024 | 0.5013 | 0.5112 | 0.12994 | 0.42092 | 0.01486 | 0.9888 | -0.01070 | -0.00466 | -0.0912 |
| PRICE_BAND_SEGMENT_PLATT | 48,088 | 17 | 0.5014 | 0.5014 | 0.5013 | 0.5112 | 0.12885 | 0.41415 | 0.00546 | 0.9961 | -0.00220 | -0.00013 | -0.0912 |
| NEARMISS_SPLIT_PLATT | 48,088 | 17 | 0.5013 | 0.5013 | 0.5013 | 0.5112 | 0.12865 | 0.41337 | 0.00495 | 0.9950 | -0.00064 | 0.00076 | -0.0912 |
| TIME_TO_TIP_BAND_PLATT | 48,088 | 17 | 0.5024 | 0.5024 | 0.5013 | 0.5112 | 0.12891 | 0.41609 | 0.00720 | 0.9939 | -0.00268 | -0.00047 | -0.0912 |
| VOLUME_WEIGHTED_PLATT | 48,088 | 17 | 0.5013 | 0.5013 | 0.5013 | 0.5112 | 0.12860 | 0.41304 | 0.00659 | 0.9945 | -0.00028 | 0.00060 | -0.0912 |

### F3 zero-refit prior-fit (real Kalshi asks)

| Variant | n | Dates | Hit | Mean p | Mean fair | Mean ask | Brier | Log loss | ECE | Cal slope | Skill vs fair | Skill vs ask | ROI post-fee all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RAW_FAIR | 60,191 | 21 | 0.5014 | 0.5014 | 0.5014 | 0.5113 | 0.12799 | 0.41154 | 0.00425 | 1.0169 | - | - | -0.0921 |
| RAW_ASK | 60,191 | 21 | 0.5014 | 0.5113 | 0.5014 | 0.5113 | 0.12812 | 0.41234 | 0.01094 | 1.0113 | - | - | -0.0921 |
| GLOBAL_PLATT | 60,191 | 21 | 0.5014 | 0.5014 | 0.5014 | 0.5113 | 0.12807 | 0.41209 | 0.00975 | 0.9414 | -0.00059 | 0.00041 | -0.0921 |
| PRIORFIT_LINEAR_OFFSET | 60,191 | 21 | 0.5014 | 0.5014 | 0.5014 | 0.5113 | 0.12814 | 0.41241 | 0.01141 | 0.9395 | -0.00114 | -0.00049 | -0.0921 |
| PRIORFIT_HISTGBM | 60,191 | 21 | 0.5049 | 0.5049 | 0.5014 | 0.5113 | 0.12875 | 0.41750 | 0.01693 | 0.9395 | -0.00595 | -0.00378 | -0.0921 |
| PRIORFIT_HISTGBM_BAND80 | 60,191 | 21 | 0.5206 | 0.5206 | 0.5014 | 0.5113 | 0.13030 | 0.43441 | 0.02654 | 0.9379 | -0.01801 | -0.01037 | -0.0921 |
| PRICE_BAND_SEGMENT_PLATT | 60,191 | 21 | 0.5059 | 0.5059 | 0.5014 | 0.5113 | 0.12821 | 0.41278 | 0.00759 | 0.9389 | -0.00172 | -0.00059 | -0.0921 |
| NEARMISS_SPLIT_PLATT | 60,191 | 21 | 0.5013 | 0.5013 | 0.5014 | 0.5113 | 0.12843 | 0.41364 | 0.00456 | 0.9395 | -0.00338 | -0.00097 | -0.0921 |

### Near-miss subsets calibration (F3 OOS, all variants)

| Variant | Subset | n | Hit | Mean p | Brier | Log loss | ECE | Skill vs fair | ROI post-fee all |
|---|---|---|---|---|---|---|---|---|---|
| RAW_FAIR | near_miss_yes | 8,751 | 0.3963 | 0.3972 | 0.12540 | 0.40851 | 0.00577 | - | -0.1198 |
| RAW_FAIR | near_miss_no | 8,757 | 0.6133 | 0.6035 | 0.12531 | 0.40824 | 0.00798 | - | -0.0558 |
| PRIORFIT_LINEAR_OFFSET | near_miss_yes | 8,751 | 0.3963 | 0.3957 | 0.12542 | 0.40864 | 0.00825 | -0.00023 | -0.1198 |
| PRIORFIT_LINEAR_OFFSET | near_miss_no | 8,757 | 0.6133 | 0.6050 | 0.12534 | 0.40847 | 0.00827 | -0.00023 | -0.0558 |
| NEARMISS_SPLIT_PLATT | near_miss_yes | 8,751 | 0.3963 | 0.4022 | 0.12543 | 0.40874 | 0.00723 | -0.00027 | -0.1198 |
| NEARMISS_SPLIT_PLATT | near_miss_no | 8,757 | 0.6133 | 0.5986 | 0.12534 | 0.40847 | 0.00729 | -0.00027 | -0.0558 |

Ladder monotonicity diagnostics (pre-fix): historical 0/25,773 adjacent pairs violated (0.00%); F3 141/20,155 (0.6996%). Historical NBA/NCAAB panels contain only main rungs (no alternate lines), so historical near-miss cells come from NFL/NHL; F3 has rich multi-rung NBA/NCAAB ladders.

## Paired deltas and multiple-testing ledger

Ledger rows: **390** (340 calibration tests, 50 take-rule ROI tests); variants covered: 7 new plus GLOBAL_PLATT reference. BH q<=0.05 rows: 145; Holm p<=0.05 rows: 132; minimum p: 0.000000; minimum BH q: 0.000000. Paired deltas use game-cluster and date-cluster bootstrap (B=300, seed 20261229); ROI uses one-sided p(ROI<=0); BH/Holm cover all ledger rows including references.

Beneficial calibration survivor rows (negative delta, both game/date 95% CIs below 0, BH q<=0.05, Holm p<=0.05): **36** — all historically negligible (largest -0.000473 log-loss, NEARMISS_SPLIT_PLATT/PRICE_BAND_SEGMENT_PLATT/PRIORFIT_LINEAR_OFFSET hist_oos main; none appear on F3 OOS). Harmful survivor rows: **96** — largest +0.044323 log-loss (PRIORFIT_HISTGBM_BAND80 f3_priorfit near_miss_no vs raw_fair; CI date [0.0360, 0.0527]), i.e. tail-band HGBM overfit. Take-rule ROI survivors (positive, date CI>0, p<=0.05, q<=0.05): **0**.

Best take-rule ROI cells (none significant):

| Protocol | Variant | Subset | n take | Take share | ROI post-fee | CI date lo | CI date hi | p(<=0) |
|---|---|---|---|---|---|---|---|---|
| f3_oos | TIME_TO_TIP_BAND_PLATT | all | 248 | 0.0052 | +0.18137 | -0.33128 | 0.64684 | 0.3767 |
| f3_priorfit | PRICE_BAND_SEGMENT_PLATT | near_miss_yes | 756 | 0.0715 | -0.00346 | -0.03128 | 0.02449 | 0.5867 |
| f3_priorfit | PRIORFIT_LINEAR_OFFSET | main_no | 1,280 | 0.1278 | -0.00733 | -0.03036 | 0.01411 | 0.7267 |
| f3_oos | PRIORFIT_HISTGBM_BAND80 | main_no | 824 | 0.1023 | -0.01288 | -0.04627 | 0.00944 | 0.8333 |
| f3_oos | PRICE_BAND_SEGMENT_PLATT | near_miss_yes | 908 | 0.1038 | -0.01382 | -0.03580 | 0.00668 | 0.8933 |

F3 OOS take-rule ROI is negative in every cell except one insignificant noise cell; F3 prior-fit take-rule ROI is negative in every cell; historical real-vig proxy take cells are negative. No take cell becomes positive after exact fee.

## Frozen evaluator logging

`frozen_evaluator.py eval` was called for 7 new variants x all eligible protocol/subsets (n>=50): **85 calls**, **0 crashes**, all 85 logged with status `discard` into `research/freebuff_runs/experiment_log.jsonl` (study_id FBQ-FS-20261229-1534-0096, family calibration_probability_models). Brier/ROI were recomputed from the raw OOS prediction rows; the evaluator's market baseline is the ask price (including vig), so its `brier_skill_vs_market` (+0.000824 on the primary F3 OOS cell) is not a fair-price skill score: versus raw fair the same cell has skill -0.000159.

| F3 OOS all — variant | Subset | n | Brier | ROI pre-fee | ROI post-fee | p(ROI<=0) | Brier skill vs ask | Label sanity | Status |
|---|---|---|---|---|---|---|---|---|---|
| PRIORFIT_LINEAR_OFFSET | all | 48,088 | 0.128588 | -0.05542 | -0.091196 | 1.0000 | 0.000824 | OK | discard |
| PRIORFIT_HISTGBM | all | 48,088 | 0.129807 | -0.05542 | -0.091196 | 1.0000 | -0.00334 | OK | discard |
| PRIORFIT_HISTGBM_BAND80 | all | 48,088 | 0.129943 | -0.05542 | -0.091196 | 1.0000 | -0.00466 | OK | discard |
| PRICE_BAND_SEGMENT_PLATT | all | 48,088 | 0.128851 | -0.05542 | -0.091196 | 1.0000 | -0.00013 | OK | discard |
| NEARMISS_SPLIT_PLATT | all | 48,088 | 0.128650 | -0.05542 | -0.091196 | 1.0000 | 0.00076 | OK | discard |
| TIME_TO_TIP_BAND_PLATT | all | 48,088 | 0.128912 | -0.05542 | -0.091196 | 1.0000 | -0.00047 | OK | discard |
| VOLUME_WEIGHTED_PLATT | all | 48,088 | 0.128604 | -0.05542 | -0.091196 | 1.0000 | 0.00060 | OK | discard |

## Blind recomputation check

Primary canonical cell: **PRIORFIT_LINEAR_OFFSET / f3_oos / all** (temporary prediction CSV deleted after the check). Summary of frozen claims: n=48,088, Brier=0.128588, log_loss=0.412977, ROI post-fee=-0.091196, ECE=0.006007. `blind_recompute.py` result: **PROMOTE_OK** (reproduction_ok=True; label_sanity=OK; split=CLEAN; promotion_edge=PASS vs ask baseline; brier_skill_vs_market=0.000824; claim matched within tolerance). The PROMOTE_OK label is a reproduction-gate result, not an economic-edge verdict: versus raw fair the cell does not beat the market (skill vs fair -0.000159) and post-fee ROI is deeply negative. Study verdict stays NO EDGE.

## Leakage and guardrail checks

| Check | Result |
|---|---|
| Cutoff 2026-12-26 | hist_max_date=2026-04-16; f3_max_date=2026-12-26 |
| Chronological splits | hist_train_after_test=False; f3_train_after_test=False; priorfit_train_after_test=False |
| ID separation | zero_gid_overlap_hist=True; zero_gid_overlap_f3=True |
| Causal variants | priors use strictly earlier dates within folds; no outcome use in calibration fits |
| Synthetic ask ban | synthetic_translated_main_fair_rows_used=0 |
| Real asks F3 / maker | real_kalshi_asks_f3=True; maker_roi_claims=0 |
| SQLite / live changes | sqlite_opened=False; no live model edits; no bets/orders; no git commit/push |
| F3 ET date verification | slate_date matches America/New_York date from game_start_utc: 1.0 |
| F3 coverage gate | dates>=15 True (21); legs>=23k True (60,191) |

## Artifacts and disk hygiene

Compact artifacts kept in `research/freebuff_runs/fbq_fs_20261229_1534_0096_work/`:

| Artifact | Purpose |
|---|---|
| build_inputs.py | Input build script (DuckDB read-only, compact real-vig and F3 inputs) |
| build_inputs_summary.json | Input coverage, source counts, ET audit |
| bench_agent37.py | Agent37 bench script (7 new variants, roles, folds, ledger) |
| a37_out7/000/output/ | Agent37 outputs: bench_results.json, calibration_summary.csv, multiple_testing_ledger.csv, near_miss_diagnostics.csv, prediction parquets |
| finalize_eval.py | Frozen evaluator + blind recompute driver |
| frozen_eval_summary.json | 85 frozen_evaluator eval rows (status discard, label OK) |
| blind_recompute_summary.json | Blind recomputation result (PROMOTE_OK) |

Report files: `research/freebuff_runs/FBQ-FS-20261229-1534-0096_calibration_probability_models.md` and `.json`. Shared inputs referenced: `research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_legs.parquet` and `research/freebuff_runs/fbq880_work/f3_panel.parquet`. Log: `research/freebuff_runs/experiment_log.jsonl` (append-only; 85 discard rows added). Intermediate raw prediction CSVs were deleted after frozen_evaluator and blind_recompute finished; shared input parquets and other studies' files were not touched.

## Six-line summary

1. Verdict: NO EDGE (EDGE=False, DEPLOYABLE FIX=False) for calibration_probability_models across ALL sports; no fee-adjusted taker ROI edge and no robust F3 OOS calibration improvement versus raw fair.
2. Tested 7 new walk-forward variants (PRIORFIT_LINEAR_OFFSET, PRIORFIT_HISTGBM, PRIORFIT_HISTGBM_BAND80, PRICE_BAND_SEGMENT_PLATT, NEARMISS_SPLIT_PLATT, TIME_TO_TIP_BAND_PLATT, VOLUME_WEIGHTED_PLATT) plus RAW_FAIR, RAW_ASK, GLOBAL_PLATT references; 390 ledger rows (340 calibration, 50 take-rule ROI) with BH/Holm; every tested variant counted.
3. OOS evidence: 201,480 historical real-vig OOS rows (2024-25/2025-26) + 48,088 F3 Dec-2026 real-ask OOS rows (17 ET dates, 719 games) + 60,191 F3 zero-refit prior-fit rows (21 dates).
4. Calibration: largest beneficial delta -0.00047 log-loss on historical proxy only (0.05% skill, non-transferable); largest harmful +0.044 log-loss (tail-band HGBM overfit); F3 OOS every variant at or below raw fair on Brier.
5. Near-miss/inverse side: F3 OOS near_miss_yes hit-fair -0.0009 vs near_miss_no +0.0010; all-bet ROI post-fee -0.1198 / -0.0558; 0/50 ROI survivors.
6. Guardrails: cutoff <=2026-12-26, ET slate_date joins with 21-date / 60,191-leg F3 gate, synthetic translated_main_fair 0 used, real Kalshi asks for F3, taker-only exact fee (no maker claim), no SQLite/live edits/bets, temp prediction files deleted; report paths not git-tracked.
