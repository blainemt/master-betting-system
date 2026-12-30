# FBQ-965: Independent frozen replication of FBQ-921 BH-only beneficial cells with historical priors transferred to Design B

Research run: 2026-12-29. Research only. Read-only derived inputs; no SQLite opened or changed; no bets/RFQs/trading APIs; no live process/model touched; no git commit/push. All new files are inside `research/freebuff_runs/`.

## 1. Verdict and strongest counterargument

- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: high against EDGE on the frozen Design B replication (both frozen priors produce negative cell ROI; no cell passes the gate); moderate for the exact historical-prior transfer because same-sport multi-season Kalshi/NBA real-vig moneyline quotes are unavailable and the P2 high-band prior is extrapolated.
- **Strongest counterargument first:** The parent BH-only signal is a short-window calibration artifact and a placebo-baseline gap: the market is well calibrated at the prior slopes (~1.03-1.09), and exact taker fees plus spread erase any residual. On Design B the 2-parameter FBQ-910 fold fit (slope 0.15-0.20; fold 2 diverged) reproduces +21-23% ROI by selecting low-ask underdog sides that overperformed in Dec-2026, while a historical prior slope (1.094) flips those same 4 cells to -27% to -28% ROI. The 17 FBQ-904 cells have negative cell ROI even in-sample (-2.9% to -91.9%); their BH benefit is only vs an all-band placebo that is far worse.
- Gate: EDGE cells passing all gates = **0** ([]). P1 gate pass 0/4; P2 gate pass 0/18.
- Multiplicity: FBQ-965 ledger=76 tests (BH<=0.05: 18, beneficial 18; Holm<=0.05: 0, beneficial 0); cumulative with FBQ-921 =562 tests (BH<=0.05: 44, beneficial 44; Holm<=0.05: 0, beneficial 0). Original 23 BH cells remaining cumulative BH: 23, cumulative Holm: 0. Cumulative BH=44 decomposes into 26 parent FBQ-921 tests (the original 23 plus 3 parent FBQ-910 p_bucket ROI tests whose BH q falls <=0.05 once 18 new small-p tests enter the ranking) and 18 FBQ-965 vs-placebo diff tests (17 P2 + 1 P1 tail_fade); none of the corresponding own-ROI cells is positive, so EDGE=False.

## 2. Frozen 23 BH-beneficial cells (documented before fitting)

Source: frozen FBQ-921 JSON `ledger_tests` where `beneficial_bh=True` (23 of 486 tests; FBQ-910=6, FBQ-904=17); BH q<=0.05 in FBQ-921, Holm q<=0.05 = 0. No test-date fitting and no Nov 28-29 fitting.

| parent | cell | metric | n | dates | estimate | q_bh | q_holm |
|---|---|---|---|---|---|---|---|
| FBQ-910 | tail_fade|late|T=0.20|favorite_yes | roi_diff | 99 | 12 | 0.2421 | 0.03516 | 1.000 |
| FBQ-910 | model_edge|mid|p_global | roi | 952 | 16 | 0.2118 | 0.03516 | 1.000 |
| FBQ-910 | model_edge|late|p_global | roi | 965 | 16 | 0.2269 | 0.03516 | 1.000 |
| FBQ-910 | model_edge|late|p_global | roi_diff | 276 | 16 | 0.2141 | 0.03516 | 1.000 |
| FBQ-910 | model_edge|final30|p_bucket | roi | 983 | 15 | 0.2229 | 0.03516 | 1.000 |
| FBQ-910 | model_edge|final30|p_global | roi | 960 | 15 | 0.2240 | 0.03516 | 1.000 |
| FBQ-904 | M10_mix0.00_C1 | roi_diff | 18 | 18 | 0.8378 | 0.03516 | 1.000 |
| FBQ-904 | M10_mix0.00_C5 | roi_diff | 18 | 18 | 0.8617 | 0.03516 | 1.000 |
| FBQ-904 | M10_mix0.00_C10 | roi_diff | 18 | 18 | 0.8670 | 0.03516 | 1.000 |
| FBQ-904 | M10_mix0.00_C25 | roi_diff | 18 | 18 | 0.8702 | 0.03516 | 1.000 |
| FBQ-904 | M10_mix0.00_C100 | roi_diff | 18 | 18 | 0.8677 | 0.03516 | 1.000 |
| FBQ-904 | M10_mix0.00_C500 | roi_diff | 18 | 18 | 0.8470 | 0.03516 | 1.000 |
| FBQ-904 | M100_mix0.00_C1 | roi_diff | 18 | 18 | 0.4069 | 0.03516 | 1.000 |
| FBQ-904 | M100_mix0.00_C5 | roi_diff | 18 | 18 | 0.7784 | 0.03516 | 1.000 |
| FBQ-904 | M100_mix0.00_C10 | roi_diff | 18 | 18 | 0.8549 | 0.03516 | 1.000 |
| FBQ-904 | M100_mix0.00_C25 | roi_diff | 18 | 18 | 0.8725 | 0.03516 | 1.000 |
| FBQ-904 | M100_mix0.00_C100 | roi_diff | 18 | 18 | 0.8826 | 0.03516 | 1.000 |
| FBQ-904 | M100_mix0.00_C500 | roi_diff | 18 | 18 | 0.8864 | 0.03516 | 1.000 |
| FBQ-904 | M1000_mix0.00_C5 | roi_diff | 18 | 18 | 0.3081 | 0.03516 | 1.000 |
| FBQ-904 | M1000_mix0.00_C10 | roi_diff | 18 | 18 | 0.4745 | 0.03516 | 1.000 |
| FBQ-904 | M1000_mix0.00_C25 | roi_diff | 18 | 18 | 0.7049 | 0.03516 | 1.000 |
| FBQ-904 | M1000_mix0.00_C100 | roi_diff | 18 | 18 | 0.9367 | 0.03516 | 1.000 |
| FBQ-904 | M1000_mix0.00_C500 | roi_diff | 18 | 18 | 0.9706 | 0.03516 | 1.000 |

Definitions:
- FBQ-910 model_edge cells: select side rows in window W where `p_model - ask - exact taker fee > 0`; p_global = 2-parameter logistic calibration of ask->hit fit on Design B fold-train dates pooled; p_bucket = per-window fit (final30 uses late bucket); fee-adjusted real-ask ROI.
- FBQ-910 tail_fade|late|T=0.20|favorite_yes: in the late (<60m) window, among games with a yes side ask<=0.20 pick the lowest-ask yes favorite (one per game); compare to price-matched placebo.
- FBQ-904 cells: analytic mix=0.00 high-band (ask 0.85..0.95) k-leg product; k from fold-train band mean ask to target multiplier M=10/100/1000; C contracts/order exact fee `ceil(7*C*A*(1-A)-1e-12)/100`; date-level game-weighted band mean ask/hit; the BH metric is `roi_diff` vs a price-matched all-band placebo.

## 3. Data audits and fixed split

- F3 coverage (full multi-date quote_time_log + results.jsonl, ET slate dates): joined ET dates=23, joined legs/sides=69,639, joined tickers=34,828; 15+ date/23k+ leg gate=**True**. Design B: 3 expanding rolling-origin folds (train 12-03..06/13/19 -> test 12-07..13/14..19/21..27), each ET date OOS once.
- P1 historical prior: fs_parlay_legs.parquet: NCAAB moneyline price_source=book_game_contract (only multi-season game-moneyline price history local); rows=22,010, seasons=['2024-25', '2025-26'], ask range=[0.028, 0.989], fair==ask rate=0.000000; prior logistic `a=-0.1696, b=1.0931` (per-season: {'2024-25': {'a': -0.17358137001572305, 'b': 1.1168761871686506, 'n': 11110}, '2025-26': {'a': -0.16544137212375234, 'b': 1.0700651643314956, 'n': 10900}}). Limitation: No multi-season NBA/NHL/NFL consensus_main or Kalshi game-moneyline quotes local; quote_time_log/kalshi_pregame are Dec-2026 only; sharp_event_odds h2h/moneyline close rows=0; moneyline rows by sport/price_source=[{'sport': 'NCAAB', 'season': '2024-25', 'price_source': 'book_game_contract', 'n': 11294}, {'sport': 'NCAAB', 'season': '2025-26', 'price_source': 'book_game_contract', 'n': 11048}].
- P2 historical prior: batch16 fs_nba_base.parquet consensus_main main-line NBA props (po>0.05 & po<=0.99); translated_main_fair=0; rows=73,943, seasons=['2023-24', '2024-25', '2025-26'], po max=0.789, fair==ask rate=0.000000, high-band po>=0.85 rows=0; prior `a=-0.2112, b=1.0321`. historical real-vig consensus_main NBA props are main-line (~0.36-0.71 fair; max po 0.789) so the high-band 0.85-0.95 prediction is a logistic extrapolation from the prior slope/intercept. feature_mart NBA audit: rows=480,392, fair max=0.719, fair>=0.85 rows=0.
- Guardrails: translated_main_fair used=0; real Kalshi asks (F3) / real-vig consensus_main (historical NBA props); exact ceil taker fee; spread<=0.05; DNP excluded; ET slate dates from UTC game_start_utc; no maker-ROI claim.

## 4. Primary spec P1 — FBQ-910 prior-transfer Design B replication

- Frozen prior slope b=1.0931; per-fold 1-parameter intercept offsets: fold 1 (train_end 2026-12-06, n=2690): a_g=-0.0288; fold 2 (train_end 2026-12-13, n=6296): a_g=-0.0293; fold 3 (train_end 2026-12-19, n=7420): a_g=-0.0296.
- Reference check: re-running the original 2-parameter fold fit reproduces FBQ-921 ROI cells (abs diff vs FBQ-921 JSON): model_edge|mid|p_global: n=952 roi=21.18% (fbq921 21.18%, |diff|=0.000000); model_edge|late|p_global: n=965 roi=22.69% (fbq921 22.69%, |diff|=0.000000); model_edge|final30|p_bucket: n=983 roi=22.29% (fbq921 22.29%, |diff|=0.000000); model_edge|final30|p_global: n=960 roi=22.40% (fbq921 22.40%, |diff|=0.000000).

| cell | n | dates | hit | ask | ROI | date CI | game CI | placebo ROI | diff | p | q_bh_cum | q_holm_cum |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| model_edge|mid|p_global | 146 | 12 | 0.6507 | 0.8851 | -27.31% | [-0.3672, -0.1542] | [-0.3369, -0.2159] | -24.55% | -0.0120 | 1.0000 | 1.000 | 1.000 |
| model_edge|late|p_global | 145 | 12 | 0.6414 | 0.8857 | -28.40% | [-0.3703, -0.1749] | [-0.3400, -0.2272] | -21.38% | -0.0542 | 1.0000 | 1.000 | 0.702 |
| model_edge|final30|p_bucket | 145 | 12 | 0.6414 | 0.8857 | -28.40% | [-0.3728, -0.1606] | [-0.3389, -0.2220] | -16.23% | -0.1057 | 1.0000 | 1.000 | 0.702 |
| model_edge|final30|p_global | 145 | 12 | 0.6414 | 0.8857 | -28.40% | [-0.3644, -0.1675] | [-0.3424, -0.2187] | -20.09% | -0.0670 | 1.0000 | 1.000 | 1.000 |
| tail_fade|late|T=0.20|favorite_yes | 99 | 12 | 0.9192 | 0.9068 | 0.13% | [-0.0440, 0.0444] | [-0.0584, 0.0501] | -29.58% | 0.2971 | 0.0012 | 0.020 | 1.000 |

Score deltas vs Kalshi mid / B1_market_close (frozen p_model; negative = model better):

- model_edge|mid|p_global vs_mid: brier 0.0030 [date 0.0018, 0.0040], logloss 0.0232 [date 0.0121, 0.0317].
- model_edge|mid|p_global vs_b1: brier 0.0017 [date -0.0007, 0.0038], logloss 0.0036 [date -0.0024, 0.0087].
- model_edge|late|p_global vs_mid: brier 0.0031 [date 0.0017, 0.0040], logloss 0.0246 [date 0.0136, 0.0328].
- model_edge|late|p_global vs_b1: brier 0.0019 [date -0.0005, 0.0049], logloss 0.0044 [date -0.0019, 0.0125].
- model_edge|final30|p_bucket vs_mid: brier 0.0030 [date 0.0016, 0.0040], logloss 0.0241 [date 0.0127, 0.0321].
- model_edge|final30|p_bucket vs_b1: brier 0.0016 [date -0.0010, 0.0041], logloss 0.0036 [date -0.0036, 0.0107].
- model_edge|final30|p_global vs_mid: brier 0.0030 [date 0.0017, 0.0040], logloss 0.0241 [date 0.0123, 0.0333].
- model_edge|final30|p_global vs_b1: brier 0.0016 [date -0.0011, 0.0042], logloss 0.0036 [date -0.0034, 0.0107].

- Reserve untouched date 2026-12-28 (P1): settled joined game-winner tickers=7 / sides=14; games tables end 2026-12-26 and kalshi_pregame snapshots end 2026-12-26; reserve P1 evaluation not powered/unavailable.

## 5. Primary spec P2 — FBQ-904 mix=0.00 prior-calibrated Design B replication

- Frozen prior slope b=1.0321; per-fold intercept offsets: fold 1 (train_end 2026-12-06, n=11709): a=-0.0774; fold 2 (train_end 2026-12-13, n=31274): a=-0.0727; fold 3 (train_end 2026-12-19, n=42689): a=-0.0755.
- Reference check: re-running the in-sample FBQ-921 band-mean cells for the 18 mix=0.00 cells matches FBQ-921 JSON (max |diff ROI|=0.00000000, max |diff placebo delta|=0.00000000).
| cell | dates | OOS pred ROI | ROI date CI | ROI game CI | vs-placebo diff | diff date CI | q_bh_cum (ROI) | q_holm_cum (ROI) | q_bh_cum (diff) | q_holm_cum (diff) | FBQ-921 ROI | FBQ-921 diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M10_mix0.00_C1 | 18 | -0.1099 | [-0.1159, -0.1051] | [-0.1094, -0.1043] | 0.8900 | [0.8838, 0.8948] | 1.000 | 1.000 | 0.020 | 1.000 | -0.1621 | 0.8378 |
| M10_mix0.00_C5 | 18 | -0.0855 | [-0.0887, -0.0825] | [-0.0803, -0.0780] | 0.9143 | [0.9112, 0.9172] | 1.000 | 1.000 | 0.020 | 1.000 | -0.1380 | 0.8617 |
| M10_mix0.00_C10 | 18 | -0.0789 | [-0.0810, -0.0769] | [-0.0760, -0.0741] | 0.9205 | [0.9182, 0.9227] | 1.000 | 1.000 | 0.020 | 1.000 | -0.1324 | 0.8670 |
| M10_mix0.00_C25 | 18 | -0.0746 | [-0.0766, -0.0726] | [-0.0733, -0.0716] | 0.9240 | [0.9219, 0.9260] | 1.000 | 1.000 | 0.020 | 1.000 | -0.1284 | 0.8702 |
| M10_mix0.00_C100 | 18 | -0.0729 | [-0.0751, -0.0708] | [-0.0718, -0.0702] | 0.9216 | [0.9187, 0.9241] | 1.000 | 1.000 | 0.020 | 1.000 | -0.1268 | 0.8677 |
| M10_mix0.00_C500 | 18 | -0.0725 | [-0.0744, -0.0705] | [-0.0715, -0.0697] | 0.9014 | [0.8934, 0.9085] | 1.000 | 1.000 | 0.020 | 1.000 | -0.1263 | 0.8470 |
| M100_mix0.00_C1 | 18 | -0.5240 | [-0.5494, -0.5028] | [-0.5070, -0.4868] | 0.4308 | [0.3529, 0.4859] | 1.000 | 0.702 | 0.020 | 1.000 | -0.5442 | 0.4069 |
| M100_mix0.00_C5 | 18 | -0.1968 | [-0.2158, -0.1814] | [-0.1971, -0.1835] | 0.8032 | [0.7830, 0.8177] | 1.000 | 1.000 | 0.020 | 1.000 | -0.2216 | 0.7784 |
| M100_mix0.00_C10 | 18 | -0.1201 | [-0.1324, -0.1106] | [-0.1321, -0.1226] | 0.8799 | [0.8674, 0.8896] | 1.000 | 1.000 | 0.020 | 1.000 | -0.1451 | 0.8549 |
| M100_mix0.00_C25 | 18 | -0.1024 | [-0.1078, -0.0964] | [-0.1089, -0.1030] | 0.8976 | [0.8920, 0.9036] | 1.000 | 1.000 | 0.020 | 1.000 | -0.1275 | 0.8725 |
| M100_mix0.00_C100 | 18 | -0.0938 | [-0.0978, -0.0898] | [-0.0930, -0.0896] | 0.9062 | [0.9023, 0.9101] | 1.000 | 1.000 | 0.020 | 1.000 | -0.1174 | 0.8826 |
| M100_mix0.00_C500 | 18 | -0.0901 | [-0.0937, -0.0861] | [-0.0890, -0.0860] | 0.9099 | [0.9063, 0.9138] | 1.000 | 1.000 | 0.020 | 1.000 | -0.1136 | 0.8864 |
| M1000_mix0.00_C1 | 18 | -0.9193 | [-0.9273, -0.9118] | [-0.8974, -0.8830] | 0.0355 | [-0.0329, 0.0839] | 1.000 | 1.000 | 0.998 | 1.000 | -0.9187 | 0.0323 |
| M1000_mix0.00_C5 | 18 | -0.7010 | [-0.7279, -0.6769] | [-0.6665, -0.6418] | 0.2990 | [0.2722, 0.3219] | 1.000 | 1.000 | 0.020 | 1.000 | -0.6919 | 0.3081 |
| M1000_mix0.00_C10 | 18 | -0.5469 | [-0.5813, -0.5163] | [-0.5203, -0.4942] | 0.4531 | [0.4149, 0.4801] | 1.000 | 1.000 | 0.020 | 1.000 | -0.5255 | 0.4745 |
| M1000_mix0.00_C25 | 18 | -0.3409 | [-0.3785, -0.3120] | [-0.3336, -0.3093] | 0.6591 | [0.6211, 0.6861] | 1.000 | 1.000 | 0.020 | 1.000 | -0.2951 | 0.7049 |
| M1000_mix0.00_C100 | 18 | -0.1404 | [-0.1636, -0.1244] | [-0.1600, -0.1453] | 0.8596 | [0.8396, 0.8763] | 1.000 | 1.000 | 0.020 | 1.000 | -0.0633 | 0.9367 |
| M1000_mix0.00_C500 | 18 | -0.1140 | [-0.1217, -0.1062] | [-0.1145, -0.1069] | 0.8860 | [0.8780, 0.8935] | 1.000 | 1.000 | 0.020 | 1.000 | -0.0294 | 0.9706 |

- Reserve untouched date 2026-12-28 (P2 diagnostic, rows=1985 over 1 ET date(s), games=33; not powered, excluded from ledger): M10_mix0.00_C1: roi=-11.31%, diff=0.8869; M10_mix0.00_C5: roi=-7.61%, diff=0.9237; M10_mix0.00_C10: roi=-7.61%, diff=0.9235; M10_mix0.00_C25: roi=-7.61%, diff=0.9229; M10_mix0.00_C100: roi=-7.42%, diff=0.9220; M10_mix0.00_C500: roi=-7.36%, diff=0.9075; M100_mix0.00_C1: roi=-54.05%, diff=0.4595; M100_mix0.00_C5: roi=-20.53%, diff=0.7947; M100_mix0.00_C10: roi=-12.55%, diff=0.8745; M100_mix0.00_C25: roi=-10.76%, diff=0.8924; M100_mix0.00_C100: roi=-9.84%, diff=0.9016; M100_mix0.00_C500: roi=-9.27%, diff=0.9073; M1000_mix0.00_C1: roi=-92.86%, diff=0.0714; M1000_mix0.00_C5: roi=-72.49%, diff=0.2751; M1000_mix0.00_C10: roi=-57.26%, diff=0.4274; M1000_mix0.00_C25: roi=-35.98%, diff=0.6402; M1000_mix0.00_C100: roi=-14.77%, diff=0.8523; M1000_mix0.00_C500: roi=-10.84%, diff=0.8916.

## 6. Feature discovery (2 NEW candidates; strict WF OOS; in BH/Holm)

- Candidates: `F_PTS_STD10` = player prior-10 played-game points standard deviation (in-game scoring volatility; strictly prior games, min_periods=3); `F_OREB_PCT10` = team prior-10 offensive-rebound share OREB/(OREB+opponent DREB) from box/PBP team-game totals (min_periods=3). Coverage={'F_PTS_STD10': 0.9713903445200134, 'F_OREB_PCT10': 0.9889954286988516}; source=research/freebuff_runs/fbq793_work/inputs/box_all.parquet (2023-24..2025-26) + raw 2026-27 box (M550.parse_raw_boxes); strictly prior played games.
| fold | candidate | n_test | dBrier | dLogLoss | date CI dLL | p_cons_ll |
|---|---|---|---|---|---|---|
| F1 | F_PTS_STD10 | 6492 | 0.00003 | 0.00005 | [-0.00015, 0.00025] | 0.703 |
| F1 | F_OREB_PCT10 | 6492 | -0.00002 | -0.00004 | [-0.00009, 0.00001] | 0.120 |
| F2 | F_PTS_STD10 | 6274 | 0.00002 | 0.00003 | [-0.00008, 0.00013] | 0.733 |
| F2 | F_OREB_PCT10 | 6274 | -0.00002 | -0.00004 | [-0.00020, 0.00011] | 0.301 |
| F3 Design B | F_PTS_STD10 | 1487 | 0.00093 | 0.00249 | [-0.00066, 0.00679] | 0.960 |
| F3 Design B | F_OREB_PCT10 | 1487 | 0.00005 | 0.00019 | [-0.00021, 0.00078] | 0.780 |

## 7. Multiplicity, gate components and next branches

- Cumulative ledger: 562 tests (486 FBQ-921 + 76 FBQ-965); BH<=0.05=44 (beneficial 44); Holm<=0.05=0 (beneficial 0); min q BH=0.02005, Holm=0.702. FBQ-965-only min q BH=0.00527, Holm=0.095.
- EDGE gate (ROI>0 + both CI low>0 + cumulative BH/Holm<=0.05 + n>=50 + >=15 dates + beats B1 and mid on Brier/logloss): passed by 0 cells. None of the 23 replicated cells passes; P1 frozen cells have negative ROI (high-ask favorites averaged -27% to -28%) and only 12-16 ET dates, and every P2 mix=0.00 cell has negative ROI (-91.93% worst, -7.25% best).
- **Why no edge:** the FBQ-921 BH-only cells were BH because (a) FBQ-910's 2-parameter calibration fit on 4-11 train dates produced an unstable near-flat slope (0.15-0.20; fold 2 diverged) that selected low-ask underdogs which overperformed in the Dec-2026 sample, and (b) FBQ-904's 17 cells only beat an all-band placebo while their own cell ROI was negative. A sensible historical prior (slopes 1.03-1.09) removes the artifact; the frozen P1 cells flip to large negative ROI with CIs below zero, and the frozen P2 cells stay negative. Historical prior transfer therefore does not make the BH cells stable or profitable, and features do not beat BASE after all-candidate BH/Holm.
- **Next branches:** (1) source multi-season 2023-24..2025-26 real-vig consensus/Kalshi NBA/NHL/NFL game-moneyline quotes and rerun the frozen P1 prior-transfer specification (current P1 prior is a cross-sport NCAAB book_game_contract proxy); (2) pre-register a single executable single-leg high-ask favorite moneyline / strong-calibration cell on >=15 new untouched settled ET dates, with a real fill-conditional maker simulation only if live shadow quotes exist.

## 8. Guardrails and artifacts

- No SQLite database opened or changed; no bets/RFQs/trading APIs/secrets; no live process/model touched; no git commit/push. translated_main_fair used=0; ET slate_date joins; exact ceil taker fee; spread<=0.05; DNP excluded; no maker-ROI claim; no Nov 28-29 fitting; no tracked report overwritten; no intermediate prediction dumps created (no `_preds.csv` kept).
- Artifacts: script `research/freebuff_runs/fbq965_ml_design_b_bh_survivors_independent_refit.py`; metrics `research/freebuff_runs/fbq965_ml_design_b_bh_survivors_independent_refit.json`; report `research/freebuff_runs/fbq965_ml_design_b_bh_survivors_independent_refit.md`; OOS predictions CSV not kept (verdict NO EDGE, not EDGE/DEPLOYABLE FIX).
