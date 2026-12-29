# FBQ-620: Live Halftime/Intermission Process-vs-Scoreboard Divergence -> Live Kalshi Game-ML & Total

- Study: `FBQ620` | generated: 2026-12-26T00:29:55Z | seed: 6202026 | B=2000 gid+ET-date clustered bootstrap
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- Formal tests: 396 | BH q<=0.05: 140 | Holm q<=0.05: 0 | live-mid score cells BH<=0.05: 0 | coverage gate=True

## Strongest Counterargument

Live Kalshi mid at halftime already embeds the scoreboard, remaining time and in-game market flow. A pregame-anchored process model can beat the stale pregame close but still lose to live mid if the process divergence signal is either small, already priced, or noisy in a one-half sample; transaction costs and the 14-date ML live-quote gap further block certification.

## Data, Structural Gaps & Guardrails

- **Live halftime quote panel:** raw halftime rows=21,013, pred rows=20,678, headline non-degenerate rows=17,237 (ML=920, TOTAL=16,317); games=124, ET slate dates pooled=20 (ML=14, TOTAL=20).
- **ML live-date gap:** ML live halftime quote dates=14 (<15); missing vs TOTAL dates=['2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-15']. Per rules, ML-only certification is blocked; pooled/TOTAL has >=15 dates.
- **quote_time_log audit:** rows=2992698.0, tickers=65591.0, ticker-date tokens=24.0, pregame=false rows=0.0 (the snapshotter is 100% pregame; live rows come from derived Kalshi candle / recorder ladder row files).
- **results.jsonl audit:** rows=30802, finalized=30425, binary=30437, date tokens=22 (2026-12-02..2026-12-25); has KXNBAGAME=False, KXNBATOTAL=False, KXNCAAMBGAME=True. Outcomes for live-game rows use row-file y, verified against ESPN finals.
- **Pregame anchor sources:** {"quote_time_log_pregame": 17250, "candle_prestart": 2802, "v1_pre_tip": 655, "NaN": 306}; fallback candle-prestart anchors use real Kalshi bid/ask spread<=0.05 before tip.
- **Settlement audit:** row y vs ESPN final score agreement=1.0000 on n=20678 rows.
- **ET slate_date joins:** ticker-date vs ESPN ET game-date mismatches=0 of 20052; no raw UTC timestamp slicing on box/PBP JSON.
- **Chronological split:** train dates 2026-10-20..2026-11-30 (Nov 28-29 excluded; training games=287); test dates 2026-12-01..2026-12-25 (test games=124); train/test gid overlap=0.
- **Guardrail 1 (banned synthetic fair):** translated_main_fair rows used=0; banned rows available=631421; all prices are real Kalshi live/pregame quotes (spread<=0.05, exact ceil taker fee).
- **Guardrail 3 (maker):** shadow_sim rows=9989, ET dates=10, NBA game/total rows present=False; maker-priced claim made=False (diagnostic only).

## Variables & Creative Regime Features (t2735u)

- Primary: 1H process-vs-scoreboard divergence = -(3P shooting-luck points diff + FT shooting-luck points diff), plus 3P%/FT% luck relative to strictly-prior team rates, FT-rate shock, TOV-rate shock, OREB-share shock, eFG shock.
- Pregame anchor: logit(p_pregame_close) from real Kalshi pregame mid (quote_time_log last pregame spread<=0.05; candle-prestart fallback where the snapshot log had gaps; v1 pre-tip mid for Dec 1-8).
- Creative variables invented & WF-tested: (1) 1H pace shock vs prior team scoring expectation; (2) 1H possession-pace shock; (3) 1H 3PA-volume shock; (4) team-foul rate shock; (5) player foul-trouble proxy (max 1H player fouls / players with 3+ fouls from ESPN participants); (6) total FT-luck + FTA-shock combo and rebound-dominance shock.
- Market-anchored residual variants (`*_MKT`) apply only the fitted non-scoreboard process coefficients to logit(live_mid).

## Training & Model Spec

- Training games=287 (Oct-Nov 2026, Nov 28-29 excluded), ML rows=574, TOTAL rows=6314 on a prior-expected line grid (sigma=19.97).
- Offset logistic regression (FBQ-550 OffsetLogit, L2 C=10) with offset=logit(prior anchor) in training and offset=logit(pregame close) at test; scoreboard-only M_BASE is the pregame-anchored baseline; M_DIV/M_PROC/M_CREATIVE/M_FULL add process/creative features.
- Evaluation compares each variant to live Kalshi mid, pregame Kalshi close, frozen clock_emp_v1 row model, and M_BASE; deltas are model-baseline (negative is better), gid+ET-date clustered bootstrap 95% CIs, BH and Holm multiplicity.

## OOS Score Summary (headline non-degenerate panel)

| slice | variant | baseline | n | dBrier | CI gid B | qB | dLogLoss | CI gid LL | qLL |
|---|---|---|---|---|---|---|---|---|---|
| POOLED | CREATIVE | live_mid | 17237 | 0.0133 | [0.0046, 0.0220] | 1.0000 | 0.0391 | [0.0162, 0.0614] | 1.0000 |
| POOLED | CREATIVE | pregame_mid | 17237 | -0.0490 | [-0.0712, -0.0289] | 0.0028 | -0.1271 | [-0.1842, -0.0762] | 0.0028 |
| POOLED | CREATIVE | base_model | 17237 | -0.0426 | [-0.0654, -0.0219] | 0.0028 | -0.1120 | [-0.1690, -0.0597] | 0.0028 |
| POOLED | CREATIVE_MKT | live_mid | 17237 | 0.0174 | [0.0024, 0.0325] | 1.0000 | 0.0504 | [0.0064, 0.0983] | 1.0000 |
| POOLED | CREATIVE_MKT | pregame_mid | 17237 | -0.0448 | [-0.0760, -0.0147] | 0.0112 | -0.1158 | [-0.2009, -0.0346] | 0.0129 |
| POOLED | CREATIVE_MKT | base_model | 17237 | -0.0384 | [-0.0712, -0.0091] | 0.0180 | -0.1007 | [-0.1880, -0.0192] | 0.0302 |
| POOLED | DIV | live_mid | 920 | 0.0278 | [-0.0024, 0.0588] | 1.0000 | 0.0682 | [0.0001, 0.1418] | 1.0000 |
| POOLED | DIV | pregame_mid | 920 | -0.1123 | [-0.1432, -0.0794] | 0.0028 | -0.2616 | [-0.3410, -0.1739] | 0.0028 |
| POOLED | DIV | base_model | 920 | 0.0029 | [-0.0015, 0.0078] | 1.0000 | 0.0075 | [-0.0042, 0.0195] | 1.0000 |
| POOLED | DIV_MKT | live_mid | 920 | -0.0034 | [-0.0088, 0.0021] | 0.2798 | -0.0086 | [-0.0211, 0.0041] | 0.2488 |
| POOLED | DIV_MKT | pregame_mid | 920 | -0.1435 | [-0.1809, -0.0983] | 0.0028 | -0.3383 | [-0.4293, -0.2290] | 0.0028 |
| POOLED | DIV_MKT | base_model | 920 | -0.0282 | [-0.0545, -0.0016] | 0.1253 | -0.0693 | [-0.1317, -0.0057] | 0.0949 |
| POOLED | FULL | live_mid | 17237 | 0.0189 | [0.0086, 0.0295] | 1.0000 | 0.0526 | [0.0268, 0.0793] | 1.0000 |
| POOLED | FULL | pregame_mid | 17237 | -0.0433 | [-0.0682, -0.0215] | 0.0028 | -0.1136 | [-0.1761, -0.0593] | 0.0028 |
| POOLED | FULL | base_model | 17237 | -0.0369 | [-0.0600, -0.0155] | 0.0028 | -0.0985 | [-0.1561, -0.0454] | 0.0028 |
| POOLED | FULL_MKT | live_mid | 17237 | 0.0192 | [0.0035, 0.0354] | 1.0000 | 0.0579 | [0.0110, 0.1068] | 1.0000 |
| POOLED | FULL_MKT | pregame_mid | 17237 | -0.0430 | [-0.0744, -0.0132] | 0.0129 | -0.1084 | [-0.1959, -0.0244] | 0.0194 |
| POOLED | FULL_MKT | base_model | 17237 | -0.0366 | [-0.0681, -0.0070] | 0.0302 | -0.0933 | [-0.1820, -0.0064] | 0.0451 |
| POOLED | PROC | live_mid | 17237 | 0.0249 | [0.0156, 0.0350] | 1.0000 | 0.0698 | [0.0467, 0.0956] | 1.0000 |
| POOLED | PROC | pregame_mid | 17237 | -0.0374 | [-0.0568, -0.0184] | 0.0028 | -0.0964 | [-0.1447, -0.0478] | 0.0028 |
| POOLED | PROC | base_model | 17237 | -0.0310 | [-0.0510, -0.0126] | 0.0049 | -0.0813 | [-0.1322, -0.0340] | 0.0028 |
| POOLED | PROC_MKT | live_mid | 17237 | 0.0115 | [-0.0011, 0.0240] | 1.0000 | 0.0374 | [-0.0019, 0.0774] | 1.0000 |
| POOLED | PROC_MKT | pregame_mid | 17237 | -0.0507 | [-0.0774, -0.0226] | 0.0028 | -0.1288 | [-0.2048, -0.0491] | 0.0094 |
| POOLED | PROC_MKT | base_model | 17237 | -0.0443 | [-0.0733, -0.0157] | 0.0072 | -0.1137 | [-0.1935, -0.0329] | 0.0165 |
| ML | CREATIVE | live_mid | 920 | 0.0275 | [-0.0015, 0.0587] | 1.0000 | 0.0727 | [0.0022, 0.1490] | 1.0000 |
| ML | CREATIVE | pregame_mid | 920 | -0.1126 | [-0.1447, -0.0775] | 0.0028 | -0.2570 | [-0.3386, -0.1672] | 0.0028 |
| ML | CREATIVE | base_model | 920 | 0.0027 | [-0.0098, 0.0154] | 0.9953 | 0.0120 | [-0.0196, 0.0442] | 1.0000 |
| ML | CREATIVE_MKT | live_mid | 920 | 0.0077 | [-0.0058, 0.0221] | 1.0000 | 0.0157 | [-0.0168, 0.0498] | 1.0000 |
| ML | CREATIVE_MKT | pregame_mid | 920 | -0.1324 | [-0.1723, -0.0889] | 0.0028 | -0.3140 | [-0.4093, -0.2108] | 0.0028 |
| ML | CREATIVE_MKT | base_model | 920 | -0.0171 | [-0.0479, 0.0144] | 0.2798 | -0.0449 | [-0.1191, 0.0273] | 0.2566 |
| ML | DIV | live_mid | 920 | 0.0278 | [-0.0013, 0.0562] | 1.0000 | 0.0682 | [-0.0004, 0.1347] | 1.0000 |
| ML | DIV | pregame_mid | 920 | -0.1123 | [-0.1445, -0.0780] | 0.0028 | -0.2616 | [-0.3415, -0.1756] | 0.0028 |
| ML | DIV | base_model | 920 | 0.0029 | [-0.0018, 0.0079] | 1.0000 | 0.0075 | [-0.0044, 0.0200] | 1.0000 |
| ML | DIV_MKT | live_mid | 920 | -0.0034 | [-0.0086, 0.0019] | 0.2989 | -0.0086 | [-0.0206, 0.0039] | 0.2574 |
| ML | DIV_MKT | pregame_mid | 920 | -0.1435 | [-0.1821, -0.1006] | 0.0028 | -0.3383 | [-0.4326, -0.2341] | 0.0028 |
| ML | DIV_MKT | base_model | 920 | -0.0282 | [-0.0543, -0.0007] | 0.1302 | -0.0693 | [-0.1315, -0.0045] | 0.1036 |
| ML | FULL | live_mid | 920 | 0.0325 | [0.0009, 0.0655] | 1.0000 | 0.0828 | [0.0051, 0.1630] | 1.0000 |
| ML | FULL | pregame_mid | 920 | -0.1076 | [-0.1412, -0.0733] | 0.0028 | -0.2469 | [-0.3330, -0.1596] | 0.0028 |
| ML | FULL | base_model | 920 | 0.0077 | [-0.0069, 0.0209] | 1.0000 | 0.0221 | [-0.0141, 0.0561] | 1.0000 |
| ML | FULL_MKT | live_mid | 920 | 0.0090 | [-0.0062, 0.0251] | 1.0000 | 0.0200 | [-0.0180, 0.0583] | 1.0000 |
| ML | FULL_MKT | pregame_mid | 920 | -0.1311 | [-0.1719, -0.0899] | 0.0028 | -0.3098 | [-0.4082, -0.2077] | 0.0028 |
| ML | FULL_MKT | base_model | 920 | -0.0159 | [-0.0473, 0.0185] | 0.3348 | -0.0407 | [-0.1179, 0.0393] | 0.3150 |
| ML | PROC | live_mid | 920 | 0.0298 | [-0.0000, 0.0601] | 1.0000 | 0.0734 | [0.0037, 0.1448] | 1.0000 |
| ML | PROC | pregame_mid | 920 | -0.1103 | [-0.1417, -0.0737] | 0.0028 | -0.2563 | [-0.3366, -0.1657] | 0.0028 |
| ML | PROC | base_model | 920 | 0.0050 | [-0.0016, 0.0118] | 1.0000 | 0.0127 | [-0.0041, 0.0293] | 1.0000 |
| ML | PROC_MKT | live_mid | 920 | -0.0054 | [-0.0130, 0.0018] | 0.2424 | -0.0117 | [-0.0291, 0.0061] | 0.2722 |
| ML | PROC_MKT | pregame_mid | 920 | -0.1455 | [-0.1857, -0.1036] | 0.0028 | -0.3414 | [-0.4408, -0.2372] | 0.0028 |
| ML | PROC_MKT | base_model | 920 | -0.0302 | [-0.0565, -0.0039] | 0.1302 | -0.0724 | [-0.1367, -0.0102] | 0.0949 |
| TOTAL | CREATIVE | live_mid | 16317 | 0.0125 | [0.0032, 0.0216] | 1.0000 | 0.0372 | [0.0135, 0.0611] | 1.0000 |
| TOTAL | CREATIVE | pregame_mid | 16317 | -0.0454 | [-0.0684, -0.0237] | 0.0028 | -0.1198 | [-0.1786, -0.0649] | 0.0028 |
| TOTAL | CREATIVE | base_model | 16317 | -0.0451 | [-0.0683, -0.0242] | 0.0028 | -0.1190 | [-0.1779, -0.0652] | 0.0028 |
| TOTAL | CREATIVE_MKT | live_mid | 16317 | 0.0180 | [0.0025, 0.0346] | 1.0000 | 0.0524 | [0.0058, 0.1034] | 1.0000 |
| TOTAL | CREATIVE_MKT | pregame_mid | 16317 | -0.0399 | [-0.0721, -0.0072] | 0.0290 | -0.1047 | [-0.1927, -0.0134] | 0.0371 |
| TOTAL | CREATIVE_MKT | base_model | 16317 | -0.0396 | [-0.0723, -0.0081] | 0.0290 | -0.1039 | [-0.1921, -0.0145] | 0.0411 |
| TOTAL | FULL | live_mid | 16317 | 0.0181 | [0.0073, 0.0284] | 1.0000 | 0.0509 | [0.0230, 0.0766] | 1.0000 |
| TOTAL | FULL | pregame_mid | 16317 | -0.0397 | [-0.0634, -0.0180] | 0.0049 | -0.1061 | [-0.1661, -0.0511] | 0.0028 |
| TOTAL | FULL | base_model | 16317 | -0.0395 | [-0.0639, -0.0169] | 0.0028 | -0.1053 | [-0.1663, -0.0491] | 0.0028 |
| TOTAL | FULL_MKT | live_mid | 16317 | 0.0198 | [0.0029, 0.0358] | 1.0000 | 0.0600 | [0.0096, 0.1109] | 1.0000 |
| TOTAL | FULL_MKT | pregame_mid | 16317 | -0.0380 | [-0.0710, -0.0062] | 0.0420 | -0.0970 | [-0.1884, -0.0032] | 0.0655 |
| TOTAL | FULL_MKT | base_model | 16317 | -0.0378 | [-0.0709, -0.0048] | 0.0371 | -0.0962 | [-0.1884, -0.0016] | 0.0678 |
| TOTAL | PROC | live_mid | 16317 | 0.0246 | [0.0149, 0.0356] | 1.0000 | 0.0696 | [0.0455, 0.0976] | 1.0000 |
| TOTAL | PROC | pregame_mid | 16317 | -0.0333 | [-0.0547, -0.0134] | 0.0049 | -0.0874 | [-0.1423, -0.0373] | 0.0049 |
| TOTAL | PROC | base_model | 16317 | -0.0330 | [-0.0533, -0.0135] | 0.0028 | -0.0866 | [-0.1375, -0.0371] | 0.0028 |
| TOTAL | PROC_MKT | live_mid | 16317 | 0.0125 | [-0.0003, 0.0263] | 1.0000 | 0.0402 | [-0.0001, 0.0836] | 1.0000 |
| TOTAL | PROC_MKT | pregame_mid | 16317 | -0.0454 | [-0.0721, -0.0149] | 0.0049 | -0.1168 | [-0.1930, -0.0257] | 0.0222 |
| TOTAL | PROC_MKT | base_model | 16317 | -0.0451 | [-0.0754, -0.0159] | 0.0112 | -0.1160 | [-0.2002, -0.0332] | 0.0180 |

## Live Taker ROI (real ask + exact ceil fee, p_model >= ask+fee)

| slice | variant | n_sel | dates | hit | ROI | CI gid | CI date | q_BH |
|---|---|---|---|---|---|---|---|---|
| POOLED | CREATIVE | 7495 | 20 | 0.258 | -8.93% | [-21.50%, 3.04%] | [-20.95%, 3.60%] | 1.0000 |
| POOLED | CREATIVE_MKT | 7012 | 20 | 0.587 | 1.90% | [-6.51%, 9.87%] | [-4.64%, 7.77%] | 0.5267 |
| POOLED | DIV | 400 | 14 | 0.613 | 13.06% | [3.22%, 22.17%] | [2.64%, 21.12%] | 0.0252 |
| POOLED | DIV_MKT | 226 | 13 | 0.650 | 0.92% | [-19.19%, 19.29%] | [-23.58%, 20.50%] | 0.7170 |
| POOLED | FULL | 7450 | 20 | 0.289 | -6.11% | [-17.21%, 6.05%] | [-17.95%, 7.59%] | 1.0000 |
| POOLED | FULL_MKT | 6960 | 20 | 0.591 | 2.27% | [-5.73%, 10.75%] | [-3.72%, 8.59%] | 0.4805 |
| POOLED | PROC | 7713 | 20 | 0.251 | -10.31% | [-20.75%, 0.53%] | [-24.47%, 3.13%] | 1.0000 |
| POOLED | PROC_MKT | 6625 | 20 | 0.564 | -1.57% | [-10.01%, 6.72%] | [-9.54%, 4.75%] | 0.9837 |
| ML | CREATIVE | 392 | 14 | 0.543 | 6.88% | [-5.88%, 19.93%] | [-6.03%, 21.54%] | 0.3150 |
| ML | CREATIVE_MKT | 334 | 13 | 0.488 | -4.86% | [-25.79%, 16.16%] | [-23.73%, 15.48%] | 1.0000 |
| ML | DIV | 400 | 14 | 0.613 | 13.06% | [3.31%, 22.49%] | [2.52%, 21.10%] | 0.0280 |
| ML | DIV_MKT | 226 | 13 | 0.650 | 0.92% | [-20.18%, 19.70%] | [-21.36%, 20.81%] | 0.7204 |
| ML | FULL | 401 | 13 | 0.539 | 5.85% | [-6.64%, 18.93%] | [-6.40%, 18.58%] | 0.3686 |
| ML | FULL_MKT | 324 | 14 | 0.512 | -1.58% | [-23.30%, 19.80%] | [-17.33%, 19.11%] | 0.8951 |
| ML | PROC | 386 | 14 | 0.588 | 11.72% | [1.52%, 21.20%] | [1.26%, 19.64%] | 0.0432 |
| ML | PROC_MKT | 300 | 13 | 0.637 | 4.67% | [-13.92%, 23.89%] | [-8.96%, 20.30%] | 0.4805 |
| TOTAL | CREATIVE | 7103 | 20 | 0.242 | -10.57% | [-23.55%, 2.65%] | [-22.67%, 4.04%] | 1.0000 |
| TOTAL | CREATIVE_MKT | 6678 | 20 | 0.592 | 2.19% | [-5.92%, 10.58%] | [-4.16%, 7.68%] | 0.4805 |
| TOTAL | FULL | 7049 | 20 | 0.275 | -7.27% | [-20.04%, 5.49%] | [-19.42%, 7.17%] | 1.0000 |
| TOTAL | FULL_MKT | 6636 | 19 | 0.594 | 2.44% | [-6.01%, 10.47%] | [-3.66%, 9.45%] | 0.4805 |
| TOTAL | PROC | 7327 | 20 | 0.233 | -12.60% | [-24.01%, -1.23%] | [-27.72%, 1.65%] | 1.0000 |
| TOTAL | PROC_MKT | 6325 | 20 | 0.560 | -1.89% | [-10.67%, 6.23%] | [-9.66%, 4.55%] | 1.0000 |
| POOLED_35_70 | CREATIVE | 1721 | 20 | 0.491 | -6.57% | [-21.34%, 9.03%] | [-19.42%, 5.88%] | 1.0000 |
| POOLED_35_70 | CREATIVE_MKT | 1913 | 20 | 0.566 | 3.22% | [-12.80%, 18.23%] | [-8.47%, 12.44%] | 0.5527 |
| POOLED_35_70 | DIV | 146 | 11 | 0.753 | 36.49% | [14.62%, 56.23%] | [9.28%, 52.21%] | 0.0327 |
| POOLED_35_70 | DIV_MKT | 114 | 10 | 0.632 | 5.26% | [-31.36%, 39.75%] | [-48.89%, 43.15%] | 0.6438 |
| POOLED_35_70 | FULL | 1819 | 20 | 0.523 | -1.76% | [-16.83%, 13.31%] | [-14.68%, 12.65%] | 0.9235 |
| POOLED_35_70 | FULL_MKT | 1932 | 19 | 0.573 | 4.38% | [-10.45%, 18.51%] | [-8.09%, 16.75%] | 0.4755 |
| POOLED_35_70 | PROC | 1694 | 20 | 0.491 | -6.90% | [-22.29%, 7.58%] | [-19.93%, 5.35%] | 1.0000 |
| POOLED_35_70 | PROC_MKT | 1925 | 20 | 0.543 | -0.81% | [-16.24%, 14.13%] | [-14.24%, 10.24%] | 0.8545 |
| ML_35_70 | CREATIVE | 157 | 11 | 0.656 | 20.06% | [-6.02%, 46.34%] | [-9.97%, 40.98%] | 0.2082 |
| ML_35_70 | CREATIVE_MKT | 150 | 11 | 0.500 | -7.62% | [-43.32%, 30.00%] | [-42.17%, 21.89%] | 0.9837 |
| ML_35_70 | DIV | 146 | 11 | 0.753 | 36.49% | [13.86%, 56.53%] | [7.82%, 52.48%] | 0.0327 |
| ML_35_70 | DIV_MKT | 114 | 10 | 0.632 | 5.26% | [-31.65%, 40.76%] | [-45.12%, 43.45%] | 0.6438 |
| ML_35_70 | FULL | 162 | 11 | 0.660 | 19.71% | [-6.13%, 44.61%] | [-10.64%, 38.82%] | 0.2072 |
| ML_35_70 | FULL_MKT | 143 | 11 | 0.566 | 0.48% | [-35.50%, 34.57%] | [-30.54%, 25.02%] | 0.7745 |
| ML_35_70 | PROC | 145 | 11 | 0.738 | 34.90% | [11.80%, 54.63%] | [7.72%, 51.19%] | 0.0361 |
| ML_35_70 | PROC_MKT | 145 | 10 | 0.655 | 21.69% | [-14.12%, 56.94%] | [-21.86%, 53.08%] | 0.2938 |
| TOTAL_35_70 | CREATIVE | 1564 | 20 | 0.474 | -9.36% | [-25.32%, 7.60%] | [-21.49%, 2.49%] | 1.0000 |
| TOTAL_35_70 | CREATIVE_MKT | 1763 | 20 | 0.571 | 4.13% | [-10.66%, 19.17%] | [-7.61%, 13.92%] | 0.4805 |
| TOTAL_35_70 | FULL | 1657 | 20 | 0.509 | -3.95% | [-19.83%, 12.22%] | [-16.62%, 10.04%] | 1.0000 |
| TOTAL_35_70 | FULL_MKT | 1789 | 19 | 0.574 | 4.70% | [-11.20%, 20.70%] | [-6.40%, 16.57%] | 0.4805 |
| TOTAL_35_70 | PROC | 1549 | 20 | 0.468 | -10.98% | [-26.91%, 4.03%] | [-24.55%, 1.18%] | 1.0000 |
| TOTAL_35_70 | PROC_MKT | 1780 | 20 | 0.534 | -2.61% | [-16.74%, 12.68%] | [-16.04%, 9.06%] | 0.9821 |

## Gates & Verification

- Pass vs live_mid cells: []
- Pass vs pregame_mid cells: [['CREATIVE', 'ML'], ['CREATIVE', 'POOLED'], ['CREATIVE', 'POOLED_35_70'], ['CREATIVE', 'TOTAL'], ['CREATIVE', 'TOTAL_35_70'], ['CREATIVE_MKT', 'ML'], ['CREATIVE_MKT', 'POOLED'], ['CREATIVE_MKT', 'TOTAL'], ['DIV', 'ML'], ['DIV', 'POOLED'], ['DIV_MKT', 'ML'], ['DIV_MKT', 'POOLED'], ['FULL', 'ML'], ['FULL', 'POOLED'], ['FULL', 'TOTAL'], ['FULL_MKT', 'ML'], ['FULL_MKT', 'POOLED'], ['PROC', 'ML'], ['PROC', 'POOLED'], ['PROC', 'POOLED_35_70'], ['PROC', 'TOTAL'], ['PROC', 'TOTAL_35_70'], ['PROC_MKT', 'ML'], ['PROC_MKT', 'POOLED'], ['PROC_MKT', 'TOTAL']]
- Pass vs base_model cells: [['CREATIVE', 'POOLED'], ['CREATIVE', 'POOLED_35_70'], ['CREATIVE', 'TOTAL'], ['CREATIVE', 'TOTAL_35_70'], ['CREATIVE_MKT', 'POOLED'], ['CREATIVE_MKT', 'TOTAL'], ['FULL', 'POOLED'], ['FULL', 'TOTAL'], ['FULL_MKT', 'POOLED'], ['PROC', 'POOLED'], ['PROC', 'POOLED_35_70'], ['PROC', 'TOTAL'], ['PROC', 'TOTAL_35_70'], ['PROC_MKT', 'POOLED'], ['PROC_MKT', 'TOTAL']]
- Dual live+pregame pass cells: []
- ROI pass cells (>=15 dates, both CIs>0, BH<=0.05): []
- frozen_evaluator n=17237 metrics={"n": 17237, "brier": 0.14891920449112675, "brier_model": 0.14891920449112675, "brier_market": 0.13001697801241513, "brier_skill_vs_market": -0.14538275514222976, "log_loss": 0.456230059348068, "ece_10bin": 0.02018644872224312, "roi_pre_fee": -0.10817039496344866, "roi_post_fee": -0.14344770759896633, "hit_rate": 0.4802459824795498, "p_value_roi_post_fee_le0": 0.9995002498750625}
- blind_recompute result=PROMOTE_OK

## Limitations

- results.jsonl structurally lacks finalized KXNBAGAME/KXNBATOTAL/KXNHLGAME/KXNHLTOTAL tickers; outcomes use derived live row y files verified 100% against ESPN final scores.
- quote_time_log is 100% pregame snapshots with no Dec 15 / Dec 20 snapshot files; live in-game quotes use derived Kalshi candle/recorder row files (Dec 1-8 v1 forward, Dec 10 ladder, Dec 11-15 candle grid, Dec 16-25 ML/TOTAL rows).
- Live game-ML rows exist on only 14 ET dates (<15 gate); pooled/TOTAL have 20 ET dates.
- Historical real-vig game-ML/TOTAL closing lines were not found in local derived panels/odds_hist (player-prop only); pregame real Kalshi closing mid and frozen clock_emp_v1/base_model serve as pregame-anchored baselines.
- No true half-time NHL/NCAAB live quote panel was built in this run; scope is NBA game-ML/TOTAL at halftime (period==2, sec_rem==1440).
- shadows_sim.parquet has 0 KXNBAGAME/KXNBATOTAL rows and 9-10 ET dates; maker fills are diagnostic-only and no maker ROI/EDGE claim is made.
- Feature definitions use ESPN summary/PBP play-by-play; player foul-trouble is summary-only and missing for PBP-only early training games.

## Artifacts

- Script: `fbq620_live_intermission_process_divergence.py`
- Metrics JSON: `fbq620_live_intermission_process_divergence.json`
- Report MD: `fbq620_live_intermission_process_divergence.md`
- Per-row OOS preds parquet was written for frozen_evaluator/blind_recompute and deleted after verification per disk hygiene (NOT EDGE).
- Appended 5-line summary to `MASTER_FINDINGS.md`.
