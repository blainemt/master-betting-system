# FBQ-611: CoS-085C #2 Same-Game Simultaneous Co-Bust Tail Audit & Joint-Sim Correlation-Adjusted Ticket Risk Filter

Generated: 2026-12-25T23:07:59Z (UTC). Research only. Read-only derived inputs + read-only SQLite (`?mode=ro`). Zero live wiring, zero bets/API calls, zero secrets, zero git push.

## Bottom line
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
- Joint-sim ticket assembly C vs naive independent A / max-1-per-game B on F1/F2/F3 OOS joint calibration: joint Brier improved vs indep model F1/F2/F3={'F1': False, 'F2': False, 'F3': False}; vs B1 market={'F1': False, 'F2': False, 'F3': False}.
- Co-bust Brier improved on C-accepted tickets vs indep model={'F1': False, 'F2': False, 'F3': False}; vs B1 market={'F1': False, 'F2': False, 'F3': False} (BH q<=0.05, clustered 95% CI).
- Slate wipeout frequency reduced C vs A={'F1': False, 'F2': False, 'F3': False}; C vs B={'F1': False, 'F2': False, 'F3': False}; F3 real-ask H29-RFQ ROI pass all=False, edge-selected=False.
- Formal tests=76; BH q<=0.05=0; Holm q<=0.05=0; B=200 ET-date clustered bootstrap; S=2000 draws/ticket game.

## 1. Data, fixed split, and guardrails
- Historical alt-line panel from `fs_nba_base.parquet`: 184,732 YES alt legs, 1284 games, 472 ET dates (2023-10-24..2026-04-12); by season={'2023-24': 57940, '2024-25': 64552, '2025-26': 62240}; by band={'35_70': 74822, '75_85': 62984, '85_94': 46926}. Excluded Nov 28-29 rows=797.
- Historical real-vig consensus_main NBA main lines: 146,292 rows; by band={'35_70': 144257, 'none': 1642, '75_85': 378, '85_94': 15}. Main lines cluster near 50c; historical alt-line bands have no real alt asks, so historical results are probability-only and never used for ROI/EDGE.
- F3 Dec-2026 real Kalshi: quote snapshots=506, leg-sides valid (spread<=0.05, bid>0, DNP/out excluded)=25,575 over 17 ET dates and 105 games (unique tickers=12,898); YES rows=12,809; YES bands={'none': 8621, '85_94': 1719, '75_85': 1567, '35_70': 902}; coverage gate (>=15 ET dates, >=23k leg-sides)=True.
- UTC->America/New_York ET slate_date joins; box DNP dropped=0, injury_out dropped=0; box Dec history rows=3,237 across 22 ET dates; real pregame spread/total from `data/game_lines.db?mode=ro` cover 105/105 F3 games.
- CoS-064 guardrails: translated_main_fair rows used for ROI/EDGE = 0; historical alt probabilities are probability-only; F3 uses real Kalshi asks/mids, exact ceil taker fee 0.07, spread<=0.05, DNP excluded. H29 RFQ cut=1.0854 (CI95 [1.0276, 1.1788]). Read-only `data/odds_hist.db?mode=ro` audit: NBA rows=480392, main-line American odds only, no alt 75-94c asks. `fbq404_work/shadow_sim.parquet` rows=9989 (NBA 5536); shadow_quotes.db present=False; no maker-ROI claim made.

## 2. Empirical same-game co-bust multipliers
Multiplier = P_empirical(both miss) / ((1-p1)*(1-p2)); p is market fair (`p_implied_yes_k` historical, Kalshi mid F3); stratified by ask/probability band, pregame |spread| bucket (<5, 5-10, 10+), and pace/total bucket (terciles; historical pace_game proxy, F3 real total).
- Pair counts: historical alt=2,186,101 pairs over 472 dates; F3 real Kalshi=30,120 pairs over 17 dates; real-vig main 35-70=8,198,631 pairs.

| Panel | Band | Taxonomy | n pairs | Co-bust multiplier | CI95 (ET-date boot) | Co-hit lift |
|---|---|---|---:|---:|---|---:|
| hist_alt_yes | 85_94 | same_player|PTS+3PM | 1,002 | 6.413 | [5.297, 7.919] | 1.025 |
| hist_alt_yes | 75_85 | same_player|PTS+3PM | 5,565 | 3.071 | [2.884, 3.288] | 1.084 |
| hist_alt_yes | 85_94 | same_player|PTS+AST | 3,053 | 2.082 | [1.640, 2.567] | 0.988 |
| hist_alt_yes | 35_70 | same_player|PTS+3PM | 2,182 | 2.021 | [1.873, 2.174] | 1.226 |
| hist_alt_yes | 85_94 | same_player|PTS+REB | 6,622 | 2.016 | [1.727, 2.325] | 1.020 |
| hist_alt_yes | 85_94 | same_team|3PM+3PM | 3,637 | 1.540 | [1.088, 1.992] | 0.957 |
| hist_alt_yes | 75_85 | same_player|PTS+REB | 13,845 | 1.495 | [1.379, 1.602] | 1.054 |
| hist_alt_yes | 75_85 | same_team|3PM+3PM | 6,378 | 1.424 | [1.257, 1.608] | 0.927 |
| hist_alt_yes | 75_85 | same_player|REB+3PM | 4,634 | 1.412 | [1.256, 1.582] | 0.994 |
| hist_alt_yes | 75_85 | same_player|AST+3PM | 3,647 | 1.400 | [1.228, 1.592] | 0.991 |
| hist_alt_yes | 85_94 | opposing|3PM+3PM | 4,346 | 1.395 | [1.020, 1.807] | 0.945 |
| hist_alt_yes | 85_94 | opposing|PTS+3PM | 14,649 | 1.388 | [1.158, 1.631] | 0.964 |
| F3_real_kalshi_yes | 85_94 | same_player|PTS+3PM | 173 | 3.793 | [2.071, 5.322] | 1.089 |
| F3_real_kalshi_yes | 85_94 | same_player|PTS+REB | 217 | 2.969 | [1.240, 5.096] | 1.025 |
| F3_real_kalshi_yes | 75_85 | same_player|PTS+3PM | 181 | 2.940 | [2.235, 3.502] | 1.122 |
| F3_real_kalshi_yes | 85_94 | same_player|REB+AST | 184 | 2.094 | [0.499, 4.121] | 1.046 |
| F3_real_kalshi_yes | 85_94 | same_player|PTS+AST | 173 | 1.746 | [0.000, 4.912] | 1.035 |
| F3_real_kalshi_yes | 85_94 | same_player|REB+3PM | 179 | 1.715 | [0.428, 3.009] | 1.089 |
| F3_real_kalshi_yes | 85_94 | same_team|PTS+AST | 472 | 1.679 | [0.956, 2.578] | 1.011 |
| F3_real_kalshi_yes | 85_94 | opposing|PTS+AST | 618 | 1.614 | [1.024, 2.300] | 1.031 |
| F3_real_kalshi_yes | 75_85 | opposing|REB+REB | 424 | 1.606 | [1.119, 2.022] | 0.982 |
| F3_real_kalshi_yes | 85_94 | same_team|3PM+3PM | 229 | 1.563 | [0.000, 2.998] | 1.102 |

- Full main + stratified cells (taxonomy x band x spread/pace buckets) are in the JSON (`empirical_co_bust`).

## 3. Ticket assembly controls: F1/F2/F3 OOS
Controls: (A) naive independent prod(p_i); (B) hard max-1-leg-per-game cap; (C) Joint-Sim Correlation-Adjusted Assembly (50k-draw game-script sim, reject P_joint/prod(p_mkt) < 0.95 or slate correlated wipeout tail > 0.3). Joint-sim is anchored to market marginals (Sklar) to isolate game-script correlation; standalone/raw and model-anchored are also reported.

### F1 (hist)
- Candidate legs selected=144; tickets=252; accepted A/B/C=252/24/163.
  - all: A n=252 dates=3; B n=24; C n=163. Joint Brier A[b1=0.216, indep_model=0.226, joint=0.216] C[joint=0.238]; co-bust Brier A[b1=0.116, joint=0.116] C[joint=0.072]; Brier A/B/C joint=0.216/0.248/0.238.
  - high: A n=168 dates=3; B n=16; C n=141. Joint Brier A[b1=0.236, indep_model=0.252, joint=0.236] C[joint=0.238]; co-bust Brier A[b1=0.069, joint=0.070] C[joint=0.057]; Brier A/B/C joint=0.236/0.249/0.238.
  - 75_85: A n=84 dates=3; B n=8; C n=61. Joint Brier A[b1=0.240, indep_model=0.273, joint=0.241] C[joint=0.244]; co-bust Brier A[b1=0.102, joint=0.103] C[joint=0.081]; Brier A/B/C joint=0.241/0.279/0.244.
  - 85_94: A n=84 dates=3; B n=8; C n=80. Joint Brier A[b1=0.231, indep_model=0.230, joint=0.231] C[joint=0.233]; co-bust Brier A[b1=0.037, joint=0.038] C[joint=0.039]; Brier A/B/C joint=0.231/0.219/0.233.
  - 35_70: A n=84 dates=3; B n=8; C n=22. Joint Brier A[b1=0.176, indep_model=0.173, joint=0.176] C[joint=0.240]; co-bust Brier A[b1=0.209, joint=0.209] C[joint=0.165]; Brier A/B/C joint=0.176/0.246/0.240.
  - Slate A: dates=3, actual wipeout freq=0.667, mean bust frac=0.473 (worst 0.667), pred wipe mean indep/b1/joint=0.981/0.871/0.686, wipe Brier indep/b1/joint=0.297/0.188/0.192.
  - Slate B: dates=2, actual wipeout freq=0.500, mean bust frac=0.458 (worst 0.583), pred wipe mean indep/b1/joint=0.869/0.637/0.625, wipe Brier indep/b1/joint=0.382/0.184/0.188.
  - Slate C: dates=3, actual wipeout freq=0.333, mean bust frac=0.395 (worst 0.540), pred wipe mean indep/b1/joint=0.516/0.135/0.294, wipe Brier indep/b1/joint=0.366/0.284/0.225.

### F2 (hist)
- Candidate legs selected=144; tickets=252; accepted A/B/C=252/24/150.
  - all: A n=252 dates=6; B n=24; C n=150. Joint Brier A[b1=0.199, indep_model=0.186, joint=0.198] C[joint=0.244]; co-bust Brier A[b1=0.126, joint=0.126] C[joint=0.083]; Brier A/B/C joint=0.198/0.184/0.244.
  - high: A n=168 dates=6; B n=16; C n=127. Joint Brier A[b1=0.249, indep_model=0.223, joint=0.248] C[joint=0.251]; co-bust Brier A[b1=0.090, joint=0.090] C[joint=0.067]; Brier A/B/C joint=0.248/0.180/0.251.
  - 75_85: A n=84 dates=6; B n=8; C n=55. Joint Brier A[b1=0.224, indep_model=0.214, joint=0.223] C[joint=0.223]; co-bust Brier A[b1=0.106, joint=0.107] C[joint=0.075]; Brier A/B/C joint=0.223/0.248/0.223.
  - 85_94: A n=84 dates=6; B n=8; C n=72. Joint Brier A[b1=0.273, indep_model=0.232, joint=0.274] C[joint=0.272]; co-bust Brier A[b1=0.073, joint=0.073] C[joint=0.061]; Brier A/B/C joint=0.274/0.112/0.272.
  - 35_70: A n=84 dates=6; B n=8; C n=23. Joint Brier A[b1=0.099, indep_model=0.111, joint=0.098] C[joint=0.210]; co-bust Brier A[b1=0.199, joint=0.199] C[joint=0.174]; Brier A/B/C joint=0.098/0.192/0.210.
  - Slate A: dates=6, actual wipeout freq=0.667, mean bust frac=0.602 (worst 0.815), pred wipe mean indep/b1/joint=0.838/0.760/0.627, wipe Brier indep/b1/joint=0.266/0.251/0.242.
  - Slate B: dates=2, actual wipeout freq=0.000, mean bust frac=0.417 (worst 0.417), pred wipe mean indep/b1/joint=0.450/0.331/0.355, wipe Brier indep/b1/joint=0.221/0.109/0.126.
  - Slate C: dates=6, actual wipeout freq=0.500, mean bust frac=0.431 (worst 0.769), pred wipe mean indep/b1/joint=0.307/0.152/0.280, wipe Brier indep/b1/joint=0.299/0.376/0.300.

### F3 (f3)
- Candidate legs selected=143; tickets=268; accepted A/B/C=268/36/156.
  - all: A n=268 dates=4; B n=36; C n=156. Joint Brier A[b1=0.170, indep_model=0.184, joint=0.171] C[joint=0.202]; co-bust Brier A[b1=0.108, joint=0.109] C[joint=0.036]; Brier A/B/C joint=0.171/0.213/0.202.
  - high: A n=180 dates=4; B n=24; C n=146. Joint Brier A[b1=0.206, indep_model=0.228, joint=0.205] C[joint=0.203]; co-bust Brier A[b1=0.064, joint=0.064] C[joint=0.035]; Brier A/B/C joint=0.205/0.199/0.203.
  - 75_85: A n=90 dates=4; B n=12; C n=62. Joint Brier A[b1=0.231, indep_model=0.250, joint=0.234] C[joint=0.241]; co-bust Brier A[b1=0.089, joint=0.089] C[joint=0.037]; Brier A/B/C joint=0.234/0.223/0.241.
  - 85_94: A n=90 dates=4; B n=12; C n=84. Joint Brier A[b1=0.180, indep_model=0.206, joint=0.177] C[joint=0.175]; co-bust Brier A[b1=0.039, joint=0.040] C[joint=0.033]; Brier A/B/C joint=0.177/0.175/0.175.
  - 35_70: A n=88 dates=4; B n=12; C n=10. Joint Brier A[b1=0.099, indep_model=0.093, joint=0.100] C[joint=0.193]; co-bust Brier A[b1=0.198, joint=0.199] C[joint=0.053]; Brier A/B/C joint=0.100/0.240/0.193.
  - Slate A: dates=4, actual wipeout freq=0.750, mean bust frac=0.511 (worst 0.571), pred wipe mean indep/b1/joint=0.996/0.961/0.762, wipe Brier indep/b1/joint=0.248/0.231/0.176.
  - Slate B: dates=3, actual wipeout freq=0.333, mean bust frac=0.417 (worst 0.500), pred wipe mean indep/b1/joint=0.634/0.537/0.526, wipe Brier indep/b1/joint=0.277/0.208/0.219.
  - Slate C: dates=4, actual wipeout freq=0.000, mean bust frac=0.291 (worst 0.410), pred wipe mean indep/b1/joint=0.333/0.130/0.286, wipe Brier indep/b1/joint=0.114/0.018/0.082.
  - F3 ROI C|all: all-accepted n=156 ROI=2.15% CI95=[-10.69%, 23.26%] p=0.786; edge-selected n=0 ROI=- CI95=- p=-.
  - F3 ROI C|high: all-accepted n=146 ROI=2.36% CI95=[-12.31%, 26.28%] p=0.786; edge-selected n=0 ROI=- CI95=- p=-.

## 4. Formal tests, multiplicity, and gates
- Formal tests=76; families={'pricing': 48, 'slate': 24, 'F3_ROI': 4}; BH q<=0.05=0; Holm q<=0.05=0.
- Gate booleans: co_bust Brier improved vs indep={'F1': False, 'F2': False, 'F3': False}; vs B1={'F1': False, 'F2': False, 'F3': False}; joint Brier vs indep={'F1': False, 'F2': False, 'F3': False}; vs B1={'F1': False, 'F2': False, 'F3': False}; slate wipeout freq reduced vs A={'F1': False, 'F2': False, 'F3': False}; vs B={'F1': False, 'F2': False, 'F3': False}; F3 ROI pass all=False, edge=False.
- Gate definitions: EDGE requires joint-sim assembly beats naive independent AND B1_market_close/Kalshi-mid on F1/F2 OOS joint calibration AND positive F3 net-of-fee/H29-RFQ ROI (cluster CI>0, BH q<=0.05). DEPLOYABLE FIX requires strictly lower joint co-bust calibration error and catastrophic slate wipeout frequency OOS across F1, F2, AND F3 vs independent and B1/Kalshi mid (BH q<=0.05).

## 5. MIA@BOS Dec-25 incident replay (post-mortem diagnostic)
- 12 automated tickets replayed read-only: 11 busted by MIA@BOS legs (autopsy match); 27 unique MIA@BOS legs; max MIA@BOS legs on one ticket=15; tickets with >=2 MIA@BOS legs=12.
- Missed-leg pair empirical co-bust multiplier (all 5 missed observed 1.0; market mids [0.9, 0.85, 0.88, 0.95, 0.94]): indep co-miss mean=0.0089, empirical multiplier=112.74.
- Replay filter: tickets rejected by max-1-leg-per-game cap=12/12; rejected by joint-sim ratio <0.95 on their MIA@BOS subset=0/12. This replay is a diagnostic, not part of the OOS gates (Dec 25 not settled in results.jsonl and no full multi-game simulator rerun for all 12 tickets).

## 6. Why it missed / next hypothesis
- Empirical co-bust multipliers and OOS gate outcomes are reported above. If the verdict is NO EDGE, the joint game-script filter does not clear both the independent and B1 market/Kalshi-mid baselines across all folds with BH q<=0.05 and/or F3 real-ask H29-RFQ ROI. Historical alt-line bands are probability-only (no real alt asks), and F3 F3 panel has only 16-17 ET dates so date-clustered CIs are wide.
- Next hypothesis: collect real alt-line asks for 2025-26/2026-27 historical season (or shadow maker quotes) and re-test the slate-level correlation cap with more ET dates; keep zero live wiring until OOS verified.

## Guardrails & artifacts
- Artifacts: `fbq611_co_bust_tail_filter.py`, `fbq611_cos085c_co_bust_tail_audit_parlay_correlation_filter.json`, `fbq611_cos085c_co_bust_tail_audit_parlay_correlation_filter.md`; no raw prediction dumps written; all new files under `research/freebuff_runs/`.
- Read-only: derived parquet/json + `research/model_continuous/quote_time_log/` + `research/forward_tracker/results.jsonl` + read-only SQLite (`data/odds_hist.db?mode=ro`, `data/game_lines.db?mode=ro`); no writes to any DB; no live processes/recorders/models touched; no bets/APIs/secrets/git commit/push.
- ET slate_date UTC->America/New_York joins; Nov 28-29 excluded; translated_main_fair rows used=0; spread<=0.05; exact ceil fees; DNP/injury-out excluded.
