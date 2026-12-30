# FBQ-FS-20261228-1733-0024 — calibration probability models (ALL)

- **Study ID:** FBQ-FS-20261228-1733-0024
- **Family:** calibration_probability_models
- **Sport scope:** ALL (NBA, NFL, NHL, NCAAB)
- **Data cutoff:** 2026-12-26
- **Verdict:** NO EDGE — EDGE=False; DEPLOYABLE FIX=False

## Headline

Five pre-registered calibration variants (plus RAW_FAIR, RAW_ASK and GLOBAL_PLATT references) were tested walk-forward across ALL sports on **201,480 historical real-vig OOS rows** (2024-25 and 2025-26; 2023-24-only training for H1; NBA/NFL/NHL, plus NCAAB in H2), **48,088 F3 December-2026 real-Kalshi-ask OOS rows** (17 ET slate dates, 719 games; Design-B rolling-origin folds), and **60,191 F3 zero-refit prior-fit rows** (21 ET dates). **No variant produced a positive fee-adjusted taker ROI or a statistically robust calibration edge in the F3 OOS real-ask window.** 0/26 take-rule ROI tests survived BH/Holm (and none had a positive date-cluster CI); the best F3 OOS take-rule cell was PLAYER_REL_EB/near_miss_yes at -0.0047 ROI (date CI [-0.1726, 0.1973], n=544), and the best F3 prior-fit take cell was GLOBAL_PLATT/near_miss_yes at -0.0056 (date CI [-0.0321, 0.0218]). All-bet F3 OOS ROI post-fee was -0.0912 (raw ask vig plus fees).

Historical calibration improvements exist but are tiny: NEARMISS_INVERSE_EB improved Brier vs raw fair on hist_oos/all by -0.0002 (log-loss -0.0005; BH q=0.0000), and LADDER_ISO_COHERENCE by -0.0000 Brier. Neither survived as a meaningful F3 OOS gain (F3 OOS beneficial survivor rows: 0; F3 prior-fit LADDER Brier delta -0.000001). PLAYER_REL_EB was materially harmful on historical near-miss rungs, and NCAAB_EARLY_GP_EB was worse than its NCAAB global Platt baseline.

## Strongest counterargument

Counterargument: NEARMISS_INVERSE_EB's Brier/log-loss gain on 201,480 historical OOS rows is statistically significant under both game-cluster and date-cluster bootstraps and after BH/Holm, and LADDER_ISO_COHERENCE also has a tiny significant historical Brier gain; this suggests side/role-aware calibration is a real (if microscopic) probability improvement. Why the verdict remains NO EDGE: (1) the magnitude is about 0.00017 Brier (0.07% skill), an order of magnitude below any tradeable edge; (2) in the F3 OOS real-ask holdout no new variant shows a robust positive calibration delta versus raw fair (all F3 OOS candidate Brier deltas are within ±0.00005 and do not survive paired testing except near-miss LADDER cells of ±0.000001 in opposite directions); (3) every fee-adjusted ask-side ROI is deeply negative (F3 OOS best take cell -0.0047; F3 prior-fit best -0.0056); and (4) the historical gains concentrate in role/side subsets (notably main yes/no) while F3 OOS near-miss_yes and near_miss_no hit-minus-fair residuals are only -0.0009 / 0.0010.

## Hard rules and guardrails

- Research only; no bets, orders or trading APIs; no git commit/push; no edits to `game_model.py`, `picks.py`, recorders, loops or running processes.
- SQLite databases were not opened (read-only derived parquet inputs only); credential files were not read or printed.
- All new files are inside `research/freebuff_runs/`; the target report paths were checked with `git ls-files --error-unmatch` and did not exist.
- **CoS-064(1) synthetic-ask ban:** `translated_main_fair` (fair == ask) rows were excluded at input build; 0 synthetic rows used. Historical rows are real-vig (`consensus_main`, `book_contract`, `book_game_contract`) and F3 rows are real Kalshi asks, reported separately. Historical ask ROI is labelled a real-vig proxy, not an executable Kalshi edge claim.
- **CoS-064(2) ET joins + F3 gate:** F3 uses `slate_date` (America/New_York), verified 1.0 match against `game_start_utc` converted to ET; 21 ET dates and 60,191 legs pass the 15+ dates / 23k+ legs gate; no raw UTC `[:10]` slicing.
- **CoS-064(3) maker adverse selection:** no maker-priced ROI/EDGE claim is made; all ROI is taker at ask plus exact one-contract fee. `maker_fill_simulator.py` is therefore not applicable.
- **Compute offload (CoS-108):** heavy walk-forward fits, bootstrap loops and evaluation ran on Agent37 (Tier 2) via `agent37_runner.py`; local Python only built compact inputs, ran frozen_evaluator/blind checks on already-computed predictions, and formatted this report.
- **Cutoff/leakage:** all fitting used data dated <= 2026-12-26; historical max 2026-04-16, F3 max 2026-12-26; all train periods precede test periods; game-ID overlap 0; player prior uses strictly earlier dates; ladder isotonic uses pregame mid only, no outcomes.

## Data provenance and coverage

| Item | Value |
|---|---|
| Historical real-vig panel | 318,550 rows; 590 dates; max date 2026-04-16 |
| Historical sports | NBA 147,886, NFL 82,076, NCAAB 68,286, NHL 20,302 |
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

| Variant | Origin / audit tie | Definition |
|---|---|---|
| WING_SPECTRUM_PLATT | New; FBQ-362 wing-spectrum analogue | Logistic Platt on logit(mid) with 5 probability bands (<0.15, 0.15-0.35, 0.35-0.65 reference, 0.65-0.85, >=0.85), separate intercept/slope shifts per wing; fit on training rows. |
| NEARMISS_INVERSE_EB | New; FBQ-174 rung role x inverse side | Logistic Platt by line_role (main vs near_miss) x side (yes/no), shrunk toward global Platt with K_SEG=200; applies to both sides of near-miss rungs. |
| LADDER_ISO_COHERENCE | New; FBQ-483/605 coherence | Pool-adjacent-violators non-increasing projection of yes probability within each ladder across sorted unique lines using pregame mid only; no outcomes used. |
| PLAYER_REL_EB | New; FBQ-59 player reliability | Beta-binomial EB residual g = sum_prior(y_yes - mid_yes)/(cum_n + 100) per sport|market|player_key from strictly earlier slate dates; +g on YES, -g on NO; clip [0.005, 0.995]. |
| NCAAB_EARLY_GP_EB | New; FBQ-154 early-season games played | NCAAB only (2025-26 test, 2024-25 train): Platt within f_min_games buckets (<5, 5-9, 10-19, >=20), EB-shrunk toward NCAAB global with K_GP=100. |
| GLOBAL_PLATT | Reference | Global 2-parameter logistic Platt on logit(mid), fit walk-forward. |
| RAW_FAIR | Reference | Raw real-vig fair/mid probability (F3 mid). |
| RAW_ASK | Reference | Raw real-vig consensus ask (historical proxy) or real Kalshi ask (F3). |

Near-miss definition: main line is the line whose side-YES mid/fair is closest to 0.5 in each ladder; near-miss rungs are the adjacent line(s) in sorted unique line order; the inverse side is the same ticker/line with side `no`. F3 ladders are keyed by player_n for props, spread team parsed from `yes_sub_title` before " wins" for spreads, and game for totals/moneyline; historical ladders by player_key or game/market.

## Ladder role counts (pregame panel)

| Panel | Sport | Rows | Main | Near-miss | Far alt |
|---|---|---|---|---|---|
| hist_oos_source | NBA | 147,886 | 147,886 | 0 | 0 |
| hist_oos_source | NCAAB | 68,286 | 68,286 | 0 | 0 |
| hist_oos_source | NFL | 82,076 | 32,792 | 31,002 | 18,282 |
| hist_oos_source | NHL | 20,302 | 18,040 | 2,256 | 6 |
| f3 | NBA | 29,252 | 11,194 | 14,815 | 3,243 |
| f3 | NCAAB | 26,144 | 4,771 | 5,613 | 15,760 |
| f3 | NHL | 4,795 | 4,074 | 717 | 4 |

Ladder monotonicity diagnostics (pre-fix): historical 5,249/25,773 adjacent pairs violated (20.3663%); F3 141/20,155 (0.6996%). LADDER_ISO_COHERENCE changed 77,600 historical rows and 54,442 F3 rows. Note historical NBA/NCAAB panels contain only main rungs (no alternate lines), so historical near-miss cells come from NFL/NHL; F3 has rich multi-rung NBA/NCAAB ladders.

## Near-miss lines and inverse-side diagnostics (OOS)

| Protocol | Subset | n | Dates | Games | Hit | Mean fair | Mean ask | Hit-fair | Brier raw fair | ECE raw fair | ROI post-fee all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| hist_oos | all | 201,480 | 390 | 7,198 | 0.5000 | 0.5000 | 0.5324 | 0.00000 | 0.24168 | 0.00434 | -0.0996 |
| hist_oos | main_yes | 83,587 | 390 | 7,198 | 0.4945 | 0.5082 | 0.5399 | -0.01363 | 0.24155 | 0.01458 | -0.1202 |
| hist_oos | main_no | 83,587 | 390 | 7,198 | 0.5055 | 0.4918 | 0.5243 | 0.01363 | 0.24155 | 0.01458 | -0.0793 |
| hist_oos | near_miss_yes | 10,794 | 215 | 533 | 0.4805 | 0.4903 | 0.5234 | -0.00984 | 0.24084 | 0.01413 | -0.1182 |
| hist_oos | near_miss_no | 10,794 | 215 | 533 | 0.5195 | 0.5097 | 0.5443 | 0.00984 | 0.24084 | 0.01413 | -0.0817 |
| f3_oos | all | 48,088 | 17 | 719 | 0.5013 | 0.5013 | 0.5112 | 0.00003 | 0.12857 | 0.00619 | -0.0912 |
| f3_oos | main_yes | 8,057 | 17 | 719 | 0.3907 | 0.3950 | 0.4042 | -0.00430 | 0.17040 | 0.01298 | -0.1149 |
| f3_oos | main_no | 8,052 | 17 | 718 | 0.6102 | 0.6058 | 0.6150 | 0.00435 | 0.17050 | 0.01345 | -0.0592 |
| f3_oos | near_miss_yes | 8,751 | 17 | 697 | 0.3963 | 0.3972 | 0.4071 | -0.00092 | 0.12540 | 0.00577 | -0.1198 |
| f3_oos | near_miss_no | 8,757 | 17 | 694 | 0.6044 | 0.6035 | 0.6133 | 0.00096 | 0.12531 | 0.00798 | -0.0558 |
| f3_priorfit | all | 60,191 | 21 | 953 | 0.5014 | 0.5014 | 0.5113 | 0.00003 | 0.12799 | 0.00425 | -0.0921 |
| f3_priorfit | main_yes | 10,021 | 21 | 953 | 0.3840 | 0.3877 | 0.3967 | -0.00370 | 0.17069 | 0.01176 | -0.1082 |
| f3_priorfit | main_no | 10,018 | 21 | 952 | 0.6169 | 0.6131 | 0.6222 | 0.00375 | 0.17074 | 0.01172 | -0.0566 |
| f3_priorfit | near_miss_yes | 10,567 | 21 | 929 | 0.3925 | 0.3923 | 0.4020 | 0.00025 | 0.12610 | 0.00406 | -0.1091 |
| f3_priorfit | near_miss_no | 10,578 | 21 | 926 | 0.6082 | 0.6085 | 0.6182 | -0.00021 | 0.12597 | 0.00640 | -0.0649 |

Near-miss/inverse-side readout: F3 OOS near-miss YES hit-minus-fair is -0.0009 and near-miss NO is 0.0010; near-miss YES all-bet ROI post-fee is -0.1198 vs near-miss NO -0.0558. Both sides lose after fees, so there is no exploitable inverse-side bias in the F3 real-ask holdout.

## Calibration results — all subsets (OOS / walk-forward)

### Historical walk-forward OOS (real-vig; ask is proxy)

| Variant | n | Dates | Hit | Mean p | Mean fair | Mean ask | Brier | Log loss | ECE | Cal slope | Skill vs fair | Skill vs ask | ROI post-fee all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RAW_FAIR | 201,480 | 390 | 0.5000 | 0.5000 | 0.5000 | 0.5324 | 0.24168 | 0.67514 | 0.00434 | 1.0762 | - | - | -0.0996 |
| RAW_ASK | 201,480 | 390 | 0.5000 | 0.5324 | 0.5000 | 0.5324 | 0.24274 | 0.67738 | 0.03237 | 1.0097 | - | - | -0.0996 |
| GLOBAL_PLATT | 201,480 | 390 | 0.5000 | 0.5000 | 0.5000 | 0.5324 | 0.24166 | 0.67507 | 0.00229 | 1.0170 | 0.00009 | 0.00442 | -0.0996 |
| WING_SPECTRUM_PLATT | 201,480 | 390 | 0.5000 | 0.5000 | 0.5000 | 0.5324 | 0.24166 | 0.67505 | 0.00206 | 0.9916 | 0.00008 | 0.00442 | -0.0996 |
| NEARMISS_INVERSE_EB | 201,480 | 390 | 0.5000 | 0.5000 | 0.5000 | 0.5324 | 0.24151 | 0.67474 | 0.00125 | 0.9720 | 0.00072 | 0.00505 | -0.0996 |
| LADDER_ISO_COHERENCE | 201,480 | 390 | 0.5000 | 0.5000 | 0.5000 | 0.5324 | 0.24167 | 0.67512 | 0.00492 | 1.0775 | 0.00005 | 0.00439 | -0.0996 |
| PLAYER_REL_EB | 201,480 | 390 | 0.5000 | 0.5000 | 0.5000 | 0.5324 | 0.24249 | 0.67678 | 0.00996 | 0.9690 | -0.00334 | 0.00102 | -0.0996 |
| NCAAB_EARLY_GP_EB | 33,944 | 147 | 0.5000 | 0.5000 | 0.5000 | 0.5254 | 0.22685 | 0.63959 | 0.00796 | 0.9473 | -0.00048 | 0.00246 | -0.1029 |

### F3 Design-B OOS (real Kalshi asks)

| Variant | n | Dates | Hit | Mean p | Mean fair | Mean ask | Brier | Log loss | ECE | Cal slope | Skill vs fair | Skill vs ask | ROI post-fee all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RAW_FAIR | 48,088 | 17 | 0.5013 | 0.5013 | 0.5013 | 0.5112 | 0.12857 | 0.41289 | 0.00619 | 1.0150 | - | - | -0.0912 |
| RAW_ASK | 48,088 | 17 | 0.5013 | 0.5112 | 0.5013 | 0.5112 | 0.12869 | 0.41369 | 0.01162 | 1.0096 | - | - | -0.0912 |
| GLOBAL_PLATT | 48,088 | 17 | 0.5013 | 0.5013 | 0.5013 | 0.5112 | 0.12856 | 0.41287 | 0.00629 | 0.9974 | 0.00009 | 0.00107 | -0.0912 |
| WING_SPECTRUM_PLATT | 48,088 | 17 | 0.5013 | 0.5013 | 0.5013 | 0.5112 | 0.12858 | 0.41294 | 0.00657 | 0.9971 | -0.00013 | 0.00085 | -0.0912 |
| NEARMISS_INVERSE_EB | 48,088 | 17 | 0.5013 | 0.5013 | 0.5013 | 0.5112 | 0.12856 | 0.41295 | 0.00444 | 0.9944 | 0.00003 | 0.00101 | -0.0912 |
| LADDER_ISO_COHERENCE | 48,088 | 17 | 0.5013 | 0.5013 | 0.5013 | 0.5112 | 0.12857 | 0.41287 | 0.00600 | 1.0151 | 0.00001 | 0.00099 | -0.0912 |
| PLAYER_REL_EB | 48,088 | 17 | 0.5013 | 0.5013 | 0.5013 | 0.5112 | 0.12862 | 0.41329 | 0.00533 | 1.0127 | -0.00040 | 0.00058 | -0.0912 |

### F3 zero-refit prior-fit (real Kalshi asks)

| Variant | n | Dates | Hit | Mean p | Mean fair | Mean ask | Brier | Log loss | ECE | Cal slope | Skill vs fair | Skill vs ask | ROI post-fee all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RAW_FAIR | 60,191 | 21 | 0.5014 | 0.5014 | 0.5014 | 0.5113 | 0.12799 | 0.41154 | 0.00425 | 1.0169 | - | - | -0.0921 |
| RAW_ASK | 60,191 | 21 | 0.5014 | 0.5113 | 0.5014 | 0.5113 | 0.12812 | 0.41234 | 0.01094 | 1.0113 | - | - | -0.0921 |
| GLOBAL_PLATT | 60,191 | 21 | 0.5014 | 0.5014 | 0.5014 | 0.5113 | 0.12807 | 0.41209 | 0.00975 | 0.9414 | -0.00059 | 0.00041 | -0.0921 |
| WING_SPECTRUM_PLATT | 60,191 | 21 | 0.5014 | 0.5015 | 0.5014 | 0.5113 | 0.12824 | 0.41373 | 0.01506 | 0.9022 | -0.00196 | -0.00096 | -0.0921 |
| NEARMISS_INVERSE_EB | 60,191 | 21 | 0.5014 | 0.5014 | 0.5014 | 0.5113 | 0.12811 | 0.41222 | 0.01037 | 0.9419 | -0.00095 | 0.00005 | -0.0921 |
| LADDER_ISO_COHERENCE | 60,191 | 21 | 0.5014 | 0.5014 | 0.5014 | 0.5113 | 0.12799 | 0.41153 | 0.00423 | 1.0169 | 0.00001 | 0.00100 | -0.0921 |

### Near-miss subsets calibration (all protocols)

| Protocol | Subset | Variant | n | Hit | Mean p | Brier | Log loss | ECE | Skill vs fair | ROI post-fee all |
|---|---|---|---|---|---|---|---|---|---|---|
| f3_oos | near_miss_yes | GLOBAL_PLATT | 8,751 | 0.3963 | 0.3964 | 0.12540 | 0.40855 | 0.00809 | -0.00007 | -0.1198 |
| f3_oos | near_miss_no | GLOBAL_PLATT | 8,757 | 0.6044 | 0.6043 | 0.12532 | 0.40828 | 0.00812 | -0.00007 | -0.0558 |
| f3_oos | near_miss_yes | WING_SPECTRUM_PLATT | 8,751 | 0.3963 | 0.3965 | 0.12544 | 0.40866 | 0.00901 | -0.00034 | -0.1198 |
| f3_oos | near_miss_no | WING_SPECTRUM_PLATT | 8,757 | 0.6044 | 0.6043 | 0.12536 | 0.40840 | 0.00929 | -0.00038 | -0.0558 |
| f3_oos | near_miss_yes | NEARMISS_INVERSE_EB | 8,751 | 0.3963 | 0.4019 | 0.12543 | 0.40873 | 0.00713 | -0.00025 | -0.1198 |
| f3_oos | near_miss_no | NEARMISS_INVERSE_EB | 8,757 | 0.6044 | 0.5988 | 0.12534 | 0.40846 | 0.00719 | -0.00025 | -0.0558 |
| f3_oos | near_miss_yes | LADDER_ISO_COHERENCE | 8,751 | 0.3963 | 0.3972 | 0.12540 | 0.40852 | 0.00576 | -0.00001 | -0.1198 |
| f3_oos | near_miss_no | LADDER_ISO_COHERENCE | 8,757 | 0.6044 | 0.6035 | 0.12531 | 0.40825 | 0.00830 | -0.00000 | -0.0558 |
| f3_oos | near_miss_yes | PLAYER_REL_EB | 8,751 | 0.3963 | 0.3983 | 0.12553 | 0.40911 | 0.00500 | -0.00108 | -0.1198 |
| f3_oos | near_miss_no | PLAYER_REL_EB | 8,757 | 0.6044 | 0.6024 | 0.12545 | 0.40883 | 0.00544 | -0.00108 | -0.0558 |
| f3_priorfit | near_miss_yes | GLOBAL_PLATT | 10,567 | 0.3925 | 0.3886 | 0.12625 | 0.41131 | 0.01399 | -0.00122 | -0.1091 |
| f3_priorfit | near_miss_no | GLOBAL_PLATT | 10,578 | 0.6082 | 0.6122 | 0.12612 | 0.41089 | 0.01396 | -0.00122 | -0.0649 |
| f3_priorfit | near_miss_yes | WING_SPECTRUM_PLATT | 10,567 | 0.3925 | 0.3866 | 0.12640 | 0.41266 | 0.01764 | -0.00234 | -0.1091 |
| f3_priorfit | near_miss_no | WING_SPECTRUM_PLATT | 10,578 | 0.6082 | 0.6145 | 0.12628 | 0.41232 | 0.01770 | -0.00248 | -0.0649 |
| f3_priorfit | near_miss_yes | NEARMISS_INVERSE_EB | 10,567 | 0.3925 | 0.3871 | 0.12614 | 0.41076 | 0.00738 | -0.00030 | -0.1091 |
| f3_priorfit | near_miss_no | NEARMISS_INVERSE_EB | 10,578 | 0.6082 | 0.6136 | 0.12601 | 0.41035 | 0.00736 | -0.00030 | -0.0649 |
| f3_priorfit | near_miss_yes | LADDER_ISO_COHERENCE | 10,567 | 0.3925 | 0.3923 | 0.12610 | 0.41063 | 0.00405 | -0.00001 | -0.1091 |
| f3_priorfit | near_miss_no | LADDER_ISO_COHERENCE | 10,578 | 0.6082 | 0.6084 | 0.12597 | 0.41022 | 0.00651 | -0.00000 | -0.0649 |
| hist_oos | near_miss_yes | GLOBAL_PLATT | 10,794 | 0.4805 | 0.4899 | 0.24080 | 0.67423 | 0.01339 | 0.00015 | -0.1182 |
| hist_oos | near_miss_no | GLOBAL_PLATT | 10,794 | 0.5195 | 0.5101 | 0.24080 | 0.67423 | 0.01339 | 0.00015 | -0.0817 |
| hist_oos | near_miss_yes | WING_SPECTRUM_PLATT | 10,794 | 0.4805 | 0.4902 | 0.24075 | 0.67409 | 0.01114 | 0.00038 | -0.1182 |
| hist_oos | near_miss_no | WING_SPECTRUM_PLATT | 10,794 | 0.5195 | 0.5098 | 0.24075 | 0.67409 | 0.01107 | 0.00038 | -0.0817 |
| hist_oos | near_miss_yes | NEARMISS_INVERSE_EB | 10,794 | 0.4805 | 0.4883 | 0.24079 | 0.67421 | 0.01377 | 0.00020 | -0.1182 |
| hist_oos | near_miss_no | NEARMISS_INVERSE_EB | 10,794 | 0.5195 | 0.5117 | 0.24079 | 0.67421 | 0.01377 | 0.00020 | -0.0817 |
| hist_oos | near_miss_yes | LADDER_ISO_COHERENCE | 10,794 | 0.4805 | 0.4900 | 0.24089 | 0.67439 | 0.01379 | -0.00019 | -0.1182 |
| hist_oos | near_miss_no | LADDER_ISO_COHERENCE | 10,794 | 0.5195 | 0.5100 | 0.24089 | 0.67439 | 0.01476 | -0.00019 | -0.0817 |
| hist_oos | near_miss_yes | PLAYER_REL_EB | 10,794 | 0.4805 | 0.4946 | 0.24304 | 0.67875 | 0.02627 | -0.00912 | -0.1182 |
| hist_oos | near_miss_no | PLAYER_REL_EB | 10,794 | 0.5195 | 0.5054 | 0.24304 | 0.67875 | 0.02600 | -0.00912 | -0.0817 |

## Paired deltas and multiple-testing ledger

Ledger rows: **318** (292 calibration tests, 26 take-rule ROI tests); variants covered: GLOBAL_PLATT (reference) plus 5 new variants. BH q<=0.05 rows: 56; Holm p<=0.05 rows: 50; minimum p: 0.000000; minimum BH q: 0.000000. Paired deltas use game-cluster and date-cluster bootstrap (B=300, seed 20261228); ROI uses one-sided p(ROI<=0); BH/Holm cover all ledger rows including references.

Beneficial calibration survivor rows (negative delta, both game/date 95% CIs below 0, BH q<=0.05, Holm p<=0.05): **16**; harmful survivor rows (positive delta, BH q<=0.05, Holm p<=0.05): **34**; take-rule ROI survivors (positive, date CI>0, p<=0.05, q<=0.05): **0**.

All beneficial calibration survivor rows (all are economically negligible):

| Protocol | Variant | Subset | Metric | Baseline | Estimate | CI game hi | CI date hi | BH q | Dates |
|---|---|---|---|---|---|---|---|---|---|
| f3_priorfit | LADDER_ISO_COHERENCE | all | brier_delta | raw_fair | -0.000001 | -0.000000 | -0.000000 | 0.0000 | 21 |
| f3_priorfit | LADDER_ISO_COHERENCE | main_no | brier_delta | raw_fair | -0.000000 | -0.000000 | -0.000000 | 0.0000 | 21 |
| hist_oos | LADDER_ISO_COHERENCE | all | brier_delta | raw_fair | -0.000012 | -0.000009 | -0.000009 | 0.0000 | 390 |
| hist_oos | LADDER_ISO_COHERENCE | all | logloss_delta | raw_fair | -0.000024 | -0.000019 | -0.000018 | 0.0000 | 390 |
| hist_oos | NEARMISS_INVERSE_EB | all | brier_delta | global_platt | -0.000153 | -0.000069 | -0.000072 | 0.0000 | 390 |
| hist_oos | NEARMISS_INVERSE_EB | all | brier_delta | raw_fair | -0.000173 | -0.000082 | -0.000080 | 0.0000 | 390 |
| hist_oos | NEARMISS_INVERSE_EB | all | logloss_delta | global_platt | -0.000325 | -0.000150 | -0.000160 | 0.0000 | 390 |
| hist_oos | NEARMISS_INVERSE_EB | all | logloss_delta | raw_fair | -0.000399 | -0.000203 | -0.000201 | 0.0000 | 390 |
| hist_oos | NEARMISS_INVERSE_EB | main_no | brier_delta | global_platt | -0.000182 | -0.000084 | -0.000087 | 0.0000 | 390 |
| hist_oos | NEARMISS_INVERSE_EB | main_no | brier_delta | raw_fair | -0.000204 | -0.000096 | -0.000097 | 0.0000 | 390 |
| hist_oos | NEARMISS_INVERSE_EB | main_no | logloss_delta | global_platt | -0.000390 | -0.000182 | -0.000188 | 0.0000 | 390 |
| hist_oos | NEARMISS_INVERSE_EB | main_no | logloss_delta | raw_fair | -0.000473 | -0.000239 | -0.000247 | 0.0000 | 390 |
| hist_oos | NEARMISS_INVERSE_EB | main_yes | brier_delta | global_platt | -0.000182 | -0.000084 | -0.000087 | 0.0000 | 390 |
| hist_oos | NEARMISS_INVERSE_EB | main_yes | brier_delta | raw_fair | -0.000204 | -0.000096 | -0.000097 | 0.0000 | 390 |
| hist_oos | NEARMISS_INVERSE_EB | main_yes | logloss_delta | global_platt | -0.000390 | -0.000182 | -0.000188 | 0.0000 | 390 |
| hist_oos | NEARMISS_INVERSE_EB | main_yes | logloss_delta | raw_fair | -0.000473 | -0.000239 | -0.000247 | 0.0000 | 390 |

Largest harmful calibration survivors:

| Protocol | Variant | Subset | Metric | Baseline | Estimate | BH q | Dates |
|---|---|---|---|---|---|---|---|
| hist_oos | PLAYER_REL_EB | near_miss_no | logloss_delta | global_platt | 0.004523 | 0.0000 | 215 |
| hist_oos | PLAYER_REL_EB | near_miss_yes | logloss_delta | global_platt | 0.004523 | 0.0000 | 215 |
| hist_oos | PLAYER_REL_EB | near_miss_yes | logloss_delta | raw_fair | 0.004448 | 0.0000 | 215 |
| hist_oos | PLAYER_REL_EB | near_miss_no | logloss_delta | raw_fair | 0.004448 | 0.0000 | 215 |
| hist_oos | PLAYER_REL_EB | near_miss_no | brier_delta | global_platt | 0.002232 | 0.0000 | 215 |
| hist_oos | PLAYER_REL_EB | near_miss_yes | brier_delta | global_platt | 0.002232 | 0.0000 | 215 |
| hist_oos | PLAYER_REL_EB | near_miss_yes | brier_delta | raw_fair | 0.002196 | 0.0000 | 215 |
| hist_oos | PLAYER_REL_EB | near_miss_no | brier_delta | raw_fair | 0.002196 | 0.0000 | 215 |
| f3_priorfit | WING_SPECTRUM_PLATT | all | logloss_delta | raw_fair | 0.002195 | 0.0000 | 21 |
| hist_oos | PLAYER_REL_EB | all | logloss_delta | global_platt | 0.001713 | 0.0000 | 390 |
| f3_priorfit | WING_SPECTRUM_PLATT | all | logloss_delta | global_platt | 0.001640 | 0.0000 | 21 |
| hist_oos | PLAYER_REL_EB | all | logloss_delta | raw_fair | 0.001638 | 0.0000 | 390 |

### Take-rule ROI at ask (p > ask + exact fee)

| Protocol | Variant | Subset | n take | Take share | ROI post-fee | CI date lo | CI date hi | ROI pre-fee | p(<=0) | BH q |
|---|---|---|---|---|---|---|---|---|---|---|
| f3_oos | PLAYER_REL_EB | near_miss_yes | 544 | 0.0622 | -0.00474 | -0.17257 | 0.19726 | 0.03790 | 0.5433 | 0.9054 |
| f3_oos | PLAYER_REL_EB | near_miss_no | 272 | 0.0311 | -0.03954 | -0.20387 | 0.12594 | -0.00681 | 0.7133 | 1.0000 |
| f3_oos | NEARMISS_INVERSE_EB | main_yes | 56 | 0.0070 | -0.04371 | -0.15365 | 0.09179 | -0.02595 | 0.7500 | 1.0000 |
| f3_oos | PLAYER_REL_EB | all | 1,319 | 0.0274 | -0.04968 | -0.16900 | 0.09382 | -0.01062 | 0.8200 | 1.0000 |
| f3_oos | NEARMISS_INVERSE_EB | all | 115 | 0.0024 | -0.05489 | -0.13127 | 0.00738 | -0.03664 | 0.9500 | 1.0000 |
| f3_oos | NEARMISS_INVERSE_EB | near_miss_yes | 59 | 0.0067 | -0.06548 | -0.20456 | -0.01118 | -0.04679 | 0.9933 | 1.0000 |
| f3_oos | PLAYER_REL_EB | main_yes | 196 | 0.0243 | -0.08157 | -0.24980 | 0.17167 | -0.04211 | 0.8000 | 1.0000 |
| f3_oos | PLAYER_REL_EB | main_no | 77 | 0.0096 | -0.12263 | -0.31348 | -0.01316 | -0.09505 | 0.9833 | 1.0000 |
| f3_priorfit | GLOBAL_PLATT | near_miss_yes | 676 | 0.0640 | -0.00562 | -0.03205 | 0.02177 | 0.00769 | 0.6900 | 0.9929 |
| f3_priorfit | WING_SPECTRUM_PLATT | near_miss_yes | 1,487 | 0.1407 | -0.00891 | -0.02369 | 0.00652 | 0.00100 | 0.8633 | 1.0000 |
| f3_priorfit | WING_SPECTRUM_PLATT | main_no | 1,358 | 0.1356 | -0.01495 | -0.03755 | 0.00716 | -0.00510 | 0.9267 | 1.0000 |
| f3_priorfit | NEARMISS_INVERSE_EB | main_no | 5,068 | 0.5059 | -0.01606 | -0.03345 | -0.00359 | 0.00334 | 0.9933 | 1.0000 |
| f3_priorfit | NEARMISS_INVERSE_EB | all | 5,998 | 0.0996 | -0.01690 | -0.02974 | -0.00523 | 0.00149 | 0.9967 | 1.0000 |
| f3_priorfit | WING_SPECTRUM_PLATT | all | 10,369 | 0.1723 | -0.01911 | -0.02612 | -0.01355 | -0.00930 | 1.0000 | 1.0000 |
| f3_priorfit | WING_SPECTRUM_PLATT | near_miss_no | 3,031 | 0.2865 | -0.02070 | -0.03460 | -0.00789 | -0.01091 | 1.0000 | 1.0000 |
| f3_priorfit | WING_SPECTRUM_PLATT | main_yes | 128 | 0.0128 | -0.02380 | -0.07528 | 0.02000 | -0.01404 | 0.8567 | 1.0000 |
| f3_priorfit | GLOBAL_PLATT | all | 3,445 | 0.0572 | -0.02453 | -0.03495 | -0.01291 | -0.01128 | 1.0000 | 1.0000 |
| f3_priorfit | GLOBAL_PLATT | main_no | 684 | 0.0683 | -0.02651 | -0.05627 | -0.00058 | -0.01255 | 0.9767 | 1.0000 |
| f3_priorfit | GLOBAL_PLATT | main_yes | 151 | 0.0151 | -0.03574 | -0.08497 | 0.02078 | -0.01939 | 0.8933 | 1.0000 |
| f3_priorfit | GLOBAL_PLATT | near_miss_no | 1,189 | 0.1124 | -0.03740 | -0.05453 | -0.02282 | -0.02444 | 1.0000 | 1.0000 |
| f3_priorfit | NEARMISS_INVERSE_EB | main_yes | 185 | 0.0185 | -0.03940 | -0.08373 | 0.00836 | -0.02434 | 0.9433 | 1.0000 |
| hist_oos | PLAYER_REL_EB | near_miss_no | 464 | 0.0430 | -0.11834 | -0.21816 | -0.00528 | -0.08295 | 0.9833 | 1.0000 |
| hist_oos | PLAYER_REL_EB | main_no | 629 | 0.0075 | -0.11899 | -0.19603 | -0.03563 | -0.08394 | 1.0000 | 1.0000 |
| hist_oos | PLAYER_REL_EB | all | 3,810 | 0.0189 | -0.14299 | -0.19742 | -0.09061 | -0.10838 | 1.0000 | 1.0000 |
| hist_oos | PLAYER_REL_EB | main_yes | 927 | 0.0111 | -0.18326 | -0.24745 | -0.11305 | -0.15078 | 1.0000 | 1.0000 |
| hist_oos | PLAYER_REL_EB | near_miss_yes | 748 | 0.0693 | -0.18825 | -0.27967 | -0.09580 | -0.15516 | 1.0000 | 1.0000 |

F3 OOS take-rule ROI is negative in every cell (max -0.0047); F3 prior-fit take-rule ROI is negative in every cell (max -0.0056); historical real-vig proxy take cells are negative (max -0.1183). No take cell becomes positive after exact fee.

## Frozen evaluator logging

`frozen_evaluator.py eval` was called for 5 new variants x all eligible protocol/subsets (n>=50): **58 calls**, **0 crashes**, all 58 logged with status `discard` and label_sanity `OK` into `experiment_log.jsonl` (study_id FBQ-FS-20261228-1733-0024, family calibration_probability_models). Brier/ROI were recomputed from the raw OOS prediction rows; the evaluator's market baseline is the ask price (including vig), so its `brier_skill_vs_market` is not a fair-price skill score.

| F3 OOS all — variant | Subset | n | Brier | ROI pre-fee | ROI post-fee | p(ROI<=0) | Brier skill vs ask | Label sanity | Status |
|---|---|---|---|---|---|---|---|---|---|
| WING_SPECTRUM_PLATT | all | 48,088 | 0.12858 | -0.05542 | -0.09120 | 1.0000 | 0.000851 | OK | discard |
| NEARMISS_INVERSE_EB | all | 48,088 | 0.12856 | -0.05542 | -0.09120 | 1.0000 | 0.001009 | OK | discard |
| LADDER_ISO_COHERENCE | all | 48,088 | 0.12857 | -0.05542 | -0.09120 | 1.0000 | 0.000990 | OK | discard |
| PLAYER_REL_EB | all | 48,088 | 0.12862 | -0.05542 | -0.09120 | 1.0000 | 0.000584 | OK | discard |

## Blind recomputation check

Primary canonical cell: **WING_SPECTRUM_PLATT / f3_oos / all** (temporary prediction CSV deleted after the check). Summary of frozen claims: n=48,088, Brier=0.128585, log_loss=0.412943, ROI post-fee=-0.091196, ECE=0.006575. `blind_recompute.py` result: **PROMOTE_OK** (reproduction_ok=True; label_sanity=OK; split=CLEAN; promotion_edge=PASS, brier_skill_vs_market=0.000851; all 5 numeric claims matched within tolerance). The PROMOTE_OK label is a reproduction-gate result, not an economic-edge verdict: promotion_edge compares against the ask price baseline that contains vig (raw ask Brier 0.128694 vs model 0.128585), while versus raw fair the same predictions do not beat the market (F3 OOS all skill vs fair is negative) and post-fee ROI is deeply negative. Study verdict stays NO EDGE.

## Leakage and guardrail checks

| Check | Result |
|---|---|
| Cutoff 2026-12-26 | hist_max_date=2026-04-16; f3_max_date=2026-12-26 |
| Chronological splits | hist_train_after_test=False; f3_train_after_test=False; priorfit_train_after_test=False |
| ID separation | zero_gid_overlap_hist=True; zero_gid_overlap_f3=True |
| Causal variants | player_prior_strictly_earlier_dates=True; ladder_iso_uses_outcome=False |
| Synthetic ask ban | synthetic_translated_main_fair_rows_used=0 |
| Real asks F3 / maker | real_kalshi_asks_f3=True; maker_roi_claims=0 |
| SQLite / live changes | sqlite_opened=False; no live model edits; no bets/orders; no git commit/push |
| F3 ET date verification | slate_date matches America/New_York date from game_start_utc: 1.0 |

## Artifacts and disk hygiene

Compact artifacts kept in `research/freebuff_runs/fbq_fs_20261228_1733_0024_work/`:

| Artifact | Purpose |
|---|---|
| build_inputs.py | Input build script (DuckDB read-only, compact real-vig and F3 inputs) |
| build_inputs_summary.json | Input coverage, source counts, ET audit |
| bench_agent37.py | Agent37 bench script (5 new variants, roles, folds, ledger) |
| bench_results.json | Coverage, split audits, leakage checks, ledger counts and survivors |
| calibration_summary.csv | All calibration metrics by protocol/variant/subset |
| multiple_testing_ledger.csv | All 318 paired calibration/ROI tests with BH/Holm |
| near_miss_diagnostics.csv | Near-miss/inverse-side raw hit, fair/ask, Brier, ECE, ROI |
| finalize_eval.py | Frozen evaluator + blind recompute driver |
| frozen_eval_summary.json | 58 frozen_evaluator eval rows (status discard, label OK) |
| blind_recompute_summary.json | Blind recomputation result and claim comparisons |
| make_report.py | Report/JSON generation script |

Report files: `research/freebuff_runs/FBQ-FS-20261228-1733-0024_calibration_probability_models.md` and `research/freebuff_runs/FBQ-FS-20261228-1733-0024_calibration_probability_models.json`. Shared inputs referenced: `research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_legs.parquet` and `research/freebuff_runs/fbq880_work/f3_panel.parquet`. Log: `research/freebuff_runs/experiment_log.jsonl`. Intermediate raw prediction parquet/CSV dumps (hist_oos, f3_oos, f3_priorfit, temporary frozen/blind prediction CSVs) were deleted after frozen_evaluator and blind_recompute finished; shared input parquets and other studies' files were not touched.

## Six-line summary

1. Verdict: NO EDGE (EDGE=False, DEPLOYABLE FIX=False) for calibration_probability_models across ALL sports; no fee-adjusted taker ROI edge and no robust F3 OOS calibration improvement.
2. Tested 5 new walk-forward variants (WING_SPECTRUM_PLATT, NEARMISS_INVERSE_EB, LADDER_ISO_COHERENCE, PLAYER_REL_EB, NCAAB_EARLY_GP_EB) plus RAW_FAIR, RAW_ASK and GLOBAL_PLATT references; 318 ledger rows (292 calibration, 26 take-rule ROI) with BH/Holm.
3. OOS evidence: 201,480 historical real-vig OOS rows (2024-25/2025-26) + 48,088 F3 Dec-2026 real-ask OOS rows (17 ET dates, 719 games) + 60,191 F3 zero-refit rows (21 dates).
4. Calibration: NEARMISS_INVERSE_EB has a tiny significant historical Brier gain (-0.0002 vs fair) and LADDER_ISO a smaller one (-0.0000), but F3 OOS gains are within ±0.00005 and PLAYER_REL_EB is harmful on near-miss rungs (+0.0022 Brier).
5. Near-miss/inverse side: F3 OOS near_miss_yes hit-fair -0.0009 vs near_miss_no 0.0010; all-bet ROI post-fee -0.1198 / -0.0558; 0/26 take-rule ROI survivors.
6. Guardrails: cutoff <=2026-12-26, ET slate_date joins with 21-date / 60,191-leg F3 gate, synthetic translated_main_fair 0 used, real Kalshi asks for F3, taker-only exact fee (no maker claim), no SQLite/live edits/bets, raw prediction dumps deleted; report paths not git-tracked.
