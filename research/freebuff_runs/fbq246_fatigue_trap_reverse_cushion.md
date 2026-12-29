# FBQ-246: Schedule-Fatigue Trap Reverse Cushions

**Verdict: NO EDGE.** Underdog positive alt-spread cushions in acute favorite-fatigue spots do not pass the EDGE or DEPLOYABLE FIX gates on the required walk-forward folds. Historical F1/F2 alt-spread asks do not exist locally, so F1/F2 use vig-free closing-market fair-price proxies; real Kalshi asks exist only for NHL dog +1.5 in F3 (Oct 23 - Dec 22 2026).

Artifacts: `fbq246_fatigue_trap_reverse_cushion.py`, `fbq246_fatigue_trap_reverse_cushion.json`, this report, and a 5-line summary in `MASTER_FINDINGS.md`.

## 1. Data and premise check

- `data/odds_hist.db` (URI `mode=ro` schema check only) has player-prop tables only (`events`, `prop_lines`, `ledger`, `runs`); it has no game spreads or alt-spread quotes. This script opens no SQLite file.
- No historical alt-spread asks exist in the permitted sources. This confirms the FBQ-242 finding. The four fixed sources are player-prop tables (`fs_nba_base.parquet`, `fs_nhl_dataset.parquet`, `fs_nfl_dataset.parquet`), so game-level results and schedule flags were taken from on-disk derived game tables (`games_analysis.pkl`, `fbq189_games_clean.csv`, `data/raw/nfl_games.csv`, `fs_nhl_dataset.parquet` team-game flags).
- Real ask source: `kalshi_nhl_spread_2026_study.csv`, 435 NHL games Oct 23 - Dec 22 2026, with real Kalshi asks for dog +1.5 and fav +1.5 (no +2.5 rung).
- The NBA target cushions (+8.5/+12.5) have no 2026-27 results in local sources, so NBA F3 is empty.

### Coverage (usable games after Nov 28-29 exclusion and known schedule flags)

| Sport | Usable games | 2023-24 | 2024-25 | 2025-26 | 2026-27 | Trap share 2024-25 / 2025-26 / 2026-27 |
|---|---|---|---|---|---|---|
| NHL | 4376 | 1280 | 1297 | 1286 | 513 | 0.303 / 0.307 / 0.24561403508771928 |
| NBA | 3633 | 1201 | 1220 | 1212 | 0 | 0.187 / 0.175 / n/a |
| NFL | 1048 | 285 | 281 | 284 | 198 | 0.146 / 0.099 / 0.1111111111111111 |

Trap = favorite has acute fatigue (rest disadvantage >=2 days, B2B, 3-in-4, prior-night OT, or confirmed backup goalie for NHL; B2B, 3-in-4, or rest disadvantage >=2 for NBA; short-week road favorite or rest disadvantage >=2 for NFL) AND the underdog is not on B2B / 3-in-4 / short rest. Zero gid overlap was asserted for every sport and fold.

## 2. Method

- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train 2023-24..2025-26 -> test 2026-27 YTD. Nov 28-29 excluded.
- Cushions: NHL dog +2.5 (target) and +1.5 (real-ask rung); NBA dog +8.5 / +12.5; NFL dog +6.5 / +9.5. Dog +k covers when favorite margin < k. Fav +k cushion covers when favorite margin > -k.
- Vig-free fair-price proxy fitted on TRAIN seasons only: for NHL, a per-game normal implied by closing vig-free ML and closing vig-free puck-line (fav -1.5) where both exist (so +1.5 equals the actual vig-free puck-line probability), else a train-only linear margin model; NBA/NFL from closing main spread plus train residual mean/sd. This is a closing-market fair price, not an executable ask.
- Statistics: game-clustered and date-clustered 95% bootstrap CIs (B=1000, seed 246); exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100` and maker stress fee `ceil(0.0175*p*(1-p)*100)/100`; BH and Holm correction over every cell/delta/real-ask test.

## 3. Walk-forward trap vs non-trap results (vig-free ask proxy)

| Sport | Cushion | Fold | Trap n | Trap hit | Trap ask | Trap hit-ask [date 95% CI] | Trap ROI taker [date 95% CI] | Nontrap n | Nontrap hit-ask | Delta trap-nontrap [date CI] |
|---|---|---|---|---|---|---|---|---|---|---|
| NHL | +2.5 | F1 | 393 | 0.751 | 0.743 | +0.007 [-0.036, +0.051] | -0.017 [-0.074, +0.041] | 904 | -0.014 | +0.021 [-0.029, +0.070] |
| NHL | +2.5 | F2 | 395 | 0.765 | 0.761 | +0.003 [-0.033, +0.039] | -0.021 [-0.067, +0.025] | 891 | +0.013 | -0.010 [-0.057, +0.033] |
| NHL | +2.5 | F3 | 126 | 0.770 | 0.777 | -0.007 [-0.079, +0.057] | -0.033 [-0.123, +0.049] | 387 | -0.049 | +0.042 [-0.033, +0.120] |
| NHL | +1.5 | F1 | 393 | 0.631 | 0.616 | +0.015 [-0.034, +0.061] | -0.007 [-0.084, +0.064] | 904 | -0.024 | +0.039 [-0.016, +0.097] |
| NHL | +1.5 | F2 | 395 | 0.651 | 0.637 | +0.013 [-0.034, +0.060] | -0.010 [-0.082, +0.060] | 891 | +0.045 | -0.032 [-0.090, +0.022] |
| NHL | +1.5 | F3 | 126 | 0.619 | 0.648 | -0.029 [-0.108, +0.039] | -0.073 [-0.190, +0.029] | 387 | -0.042 | +0.013 [-0.091, +0.103] |
| NBA | +8.5 | F1 | 228 | 0.592 | 0.554 | +0.038 [-0.029, +0.107] | +0.031 [-0.087, +0.150] | 992 | -0.004 | +0.041 [-0.029, +0.109] |
| NBA | +8.5 | F2 | 212 | 0.575 | 0.545 | +0.030 [-0.034, +0.084] | +0.018 [-0.094, +0.113] | 1000 | -0.010 | +0.040 [-0.029, +0.111] |
| NBA | +12.5 | F1 | 228 | 0.689 | 0.661 | +0.027 [-0.039, +0.091] | +0.011 [-0.087, +0.103] | 992 | +0.008 | +0.020 [-0.050, +0.091] |
| NBA | +12.5 | F2 | 212 | 0.656 | 0.653 | +0.003 [-0.058, +0.056] | -0.026 [-0.116, +0.055] | 1000 | -0.001 | +0.004 [-0.060, +0.075] |
| NFL | +6.5 | F1 | 41 | 0.634 | 0.536 | +0.098 [-0.052, +0.231] | +0.140 [-0.132, +0.375] | 240 | +0.031 | +0.067 [-0.121, +0.237] |
| NFL | +6.5 | F2 | 28 | 0.679 | 0.530 | +0.149 [-0.027, +0.325] | +0.234 [-0.083, +0.553] | 256 | +0.030 | +0.119 [-0.052, +0.304] |
| NFL | +6.5 | F3 | 22 | 0.636 | 0.543 | +0.093 [-0.108, +0.271] | +0.129 [-0.239, +0.427] | 176 | +0.021 | +0.072 [-0.153, +0.279] |
| NFL | +9.5 | F1 | 41 | 0.756 | 0.623 | +0.133 [-0.018, +0.267] | +0.175 [-0.061, +0.378] | 240 | +0.040 | +0.093 [-0.076, +0.255] |
| NFL | +9.5 | F2 | 28 | 0.786 | 0.618 | +0.167 [-0.011, +0.317] | +0.231 [-0.049, +0.466] | 256 | +0.027 | +0.140 [-0.013, +0.290] |
| NFL | +9.5 | F3 | 22 | 0.682 | 0.634 | +0.048 [-0.166, +0.246] | +0.043 [-0.300, +0.333] | 176 | +0.039 | +0.009 [-0.224, +0.223] |

Real-ask secondary panel (F3, NHL dog +1.5, `dog_plus15_via_no_fav_m15_ask`):

- Date range 2026-10-23 to 2026-12-15; n with schedule flags 380; outcome mapping check 1.0.

| Cell | n | Hit | Mean ask | Hit-ask [date CI] | ROI taker [date CI] | ROI maker stress |
|---|---|---|---|---|---|---|
| all | 380 | 0.613 | 0.633 | -0.020 [-0.065, +0.025] | -0.061 [-0.130, +0.007] | -0.046 |
| trap | 103 | 0.641 | 0.637 | +0.004 [-0.085, +0.086] | -0.024 [-0.162, +0.101] | -0.009 |
| nontrap | 277 | 0.603 | 0.631 | -0.029 [-0.088, +0.022] | -0.074 [-0.166, +0.003] | -0.060 |
| trap Dec1-22 zero-refit | 31 | 0.645 | 0.640 | +0.005 [-0.118, +0.106] | -0.023 [-0.210, +0.128] | -0.008 |
| all Dec1-22 zero-refit | 110 | 0.536 | 0.622 | -0.086 [-0.178, +0.013] | -0.164 [-0.311, -0.011] | -0.151 |

## 4. Gate evaluation

- **NBA +8.5**: EDGE pass = False; DEPLOYABLE FIX pass = False.
  - F1: trap n=228, ROI taker +0.031, date CI [-0.08675650111551998, 0.1501981128446368], BH q=0.7116445198636979; delta vs nontrap +0.041 (date CI [-0.02891481365605165, 0.10863516988670906]), delta BH q=0.70764529588059.
  - F2: trap n=212, ROI taker +0.018, date CI [-0.09424141600947808, 0.11269445202586227], BH q=0.7937776509205081; delta vs nontrap +0.040 (date CI [-0.028664126618224917, 0.1106754975767642]), delta BH q=0.70764529588059.
- **NBA +12.5**: EDGE pass = False; DEPLOYABLE FIX pass = False.
  - F1: trap n=228, ROI taker +0.011, date CI [-0.08701357163548602, 0.10295740032312971], BH q=0.7937776509205081; delta vs nontrap +0.020 (date CI [-0.050150419715359884, 0.09149831777575264]), delta BH q=0.7116445198636979.
  - F2: trap n=212, ROI taker -0.026, date CI [-0.1162493102466059, 0.05463595647893387], BH q=1.0; delta vs nontrap +0.004 (date CI [-0.059772489465328635, 0.07463594481118745]), delta BH q=0.8183861592952503.
- **NFL +6.5**: EDGE pass = False; DEPLOYABLE FIX pass = False.
  - F1: trap n=41, ROI taker +0.140, date CI [-0.1317323453785164, 0.3753003462825254], BH q=0.70764529588059; delta vs nontrap +0.067 (date CI [-0.1207973856208812, 0.2374521511781397]), delta BH q=0.70764529588059.
  - F2: trap n=28, ROI taker +0.234, date CI [-0.08318579148688225, 0.5529840150831636], BH q=0.70764529588059; delta vs nontrap +0.119 (date CI [-0.052392687357472593, 0.304376148262843]), delta BH q=0.70764529588059.
- **NFL +9.5**: EDGE pass = False; DEPLOYABLE FIX pass = False.
  - F1: trap n=41, ROI taker +0.175, date CI [-0.060921906154148865, 0.3781331090414773], BH q=0.70764529588059; delta vs nontrap +0.093 (date CI [-0.07603509331237385, 0.2548225513827694]), delta BH q=0.70764529588059.
  - F2: trap n=28, ROI taker +0.231, date CI [-0.04854834330469646, 0.46641119294817585], BH q=0.70764529588059; delta vs nontrap +0.140 (date CI [-0.012882271462889927, 0.29049519875137203]), delta BH q=0.70764529588059.
- **NHL +2.5**: EDGE pass = False; DEPLOYABLE FIX pass = False.
  - F1: trap n=393, ROI taker -0.017, date CI [-0.0740299907499565, 0.04096213694900272], BH q=1.0; delta vs nontrap +0.021 (date CI [-0.029093563829119155, 0.07043412993577618]), delta BH q=0.70764529588059.
  - F2: trap n=395, ROI taker -0.021, date CI [-0.06734419418243458, 0.024930094008491485], BH q=1.0; delta vs nontrap -0.010 (date CI [-0.05703648695427612, 0.03322279843042302]), delta BH q=0.9918155239256157.

- **Verdict: NO EDGE.** No target sport/cushion passes the EDGE gate (positive post-fee proxy ROI with date- and game-clustered 95% CIs > 0 in both F1 and F2 plus BH q<=0.05) or the DEPLOYABLE FIX gate (trap dog cushion beats non-trap on hit - ask with clustered CIs > 0 in both F1 and F2).
- Multiplicity: 162 tests, min BH q=0.70764529588059, min Holm p=1.0; 0 BH q<=0.05.

## 5. Limitations

- No historical alt-spread asks exist; F1/F2 use vig-free closing fair-price proxies, not executable asks.
- NBA 2026-27 results absent, so NBA F3 is empty.
- NHL prior-night OT only available for games present in games_analysis; F3 Kalshi-only games have prior_ot=0.
- NFL trap sample is small (short-week road fav / rest disadvantage); wide CIs expected.
- Git commit was not made because the HARD RULES say no git commit or push.
