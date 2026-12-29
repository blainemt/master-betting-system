# FBQ-752 - NHL fatigue, linemate and empty-net dependence

Run: 2026-12-26T15:04:54.514740 | elapsed 415.5s | B=1000 | MC_R=100 | seed=7522026

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## Guardrails and data

- Historical panel: real-vig `book_contract` YES legs only (`translated_main_fair` used=0; available rows=0); spread proxy `|ask-fair| <= 0.05`; Nov 28-29 excluded; exact ceil taker fee `ceil(7*p*(1-p))/100`; DNP/scalar excluded.
- F1/F2 panel: 10,031 YES legs, 290 games, 288 dates; outcomes match dataset SOG=1.000, points=1.000.
- F3 Dec-2026 KXNHLPTS: 2,102 settled YES legs / 14 ET dates raw; feature-matched 1,640 legs / 10 dates; coverage gate (>=15 dates & >=23k legs) = **False**. F3 is a secondary execution check only; no F3 ROI/EDGE claim.
- No maker-ROI claim and no combo RFQ ROI claim: archived combo RFQ prices are absent; no independent-product or nth-root smearing used. PBP/odds candidate features end before Dec-2026, so their F3 evaluation is unavailable.
- Reads only derived files plus read-only SQLite `data/odds_hist.db?mode=ro`; no live endpoints, orders, daemons or secrets touched.

## Fixed chronological walk-forward folds

| Fold | Train | Test | n train | n test | test games | test dates |
|---|---|---|---:|---:|---:|---:|
| F1 | 2023-24 | 2024-25 | 3965 | 3005 | 95 | 95 |
| F2 | 2023-24+2024-25 | 2025-26 | 6970 | 3061 | 91 | 91 |
| F3 | 2023-24+2024-25+2025-26 (frozen) | Dec-2026 KXNHLPTS | 10031 | 1640 | 78 | 10 |

## Model comparison (anchored logistic on parent features; probability metrics)

| Fold | Variant | n | Brier | LogLoss | Brier mkt | LL mkt | dBrier vs parent | dLL vs parent | ROI selected (n) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| F1 | parent | 3005 | 0.2529 | 0.7007 | 0.2444 | 0.6817 | 0.0000 | 0.0000 | -0.1571 (362) |
| F1 | H1_leg | 3005 | 0.2531 | 0.7011 | 0.2444 | 0.6817 | -0.0001 | -0.0003 | -0.1555 (383) |
| F1 | H2_leg | 3005 | 0.2549 | 0.7055 | 0.2444 | 0.6817 | -0.0020 | -0.0048 | -0.1418 (330) |
| F1 | H3_leg | 3005 | 0.2529 | 0.7006 | 0.2444 | 0.6817 | 0.0000 | 0.0001 | -0.1562 (379) |
| F2 | parent | 3061 | 0.2444 | 0.6820 | 0.2411 | 0.6751 | 0.0000 | 0.0000 | -0.0387 (135) |
| F2 | H1_leg | 3061 | 0.2450 | 0.6833 | 0.2411 | 0.6751 | -0.0005 | -0.0012 | -0.0961 (183) |
| F2 | H2_leg | 3061 | 0.2447 | 0.6826 | 0.2411 | 0.6751 | -0.0003 | -0.0006 | -0.1784 (169) |
| F2 | H3_leg | 3061 | 0.2444 | 0.6820 | 0.2411 | 0.6751 | 0.0000 | 0.0001 | 0.0040 (145) |
| F3 | parent | 1640 | 0.1413 | 0.4512 | 0.1403 | 0.4476 | 0.0000 | 0.0000 | -0.1491 (94) |
| F3 | H1_leg | 1640 | 0.1414 | 0.4512 | 0.1403 | 0.4476 | -0.0001 | -0.0000 | -0.0889 (110) |
| F3 | H2_leg | 1640 | 0.1409 | 0.4499 | 0.1403 | 0.4476 | 0.0004 | 0.0013 | -0.2072 (100) |
| F3 | H3_leg | 1640 | 0.1416 | 0.4523 | 0.1403 | 0.4476 | -0.0003 | -0.0011 | -0.1189 (76) |

## H1 - B2B x backup-goalie linemate SOG dependence

- Linemate definition: prior shared TOI >= 180.0 sec per team game (PBP shifts/partners). Prior shared TOI is strictly before the target game; pairs with no prior co-appearance are non-linemates.

| Fold | Pair copula | n test | rho const | rho groups | dLL cond vs const | dLL cond vs indep |
|---|---|---:|---:|---|---:|---:|
| F1 | H1 SOG linemate highrisk | 4937 | 0.0357 | {"('0_0',)": 0.07492812377104448, "('0_1',)": 0.05458562357419208, "('1_0',)": -0.014036586843435945, "('1_1',)": 0.11823420133676293} | -0.0007 | 0.0003 |
| F1 | H1 primary cell (linemate, b2b+opp backup) | 164 | -0.0023 | highrisk rho=0.0693 | 0.0001 | - |
| F2 | H1 SOG linemate highrisk | 5319 | 0.0601 | {"('0_0',)": 0.07080302754317815, "('0_1',)": 0.10204702831205928, "('1_0',)": 0.03972543088835137, "('1_1',)": 0.08683630590380412} | -0.0004 | -0.0014 |
| F2 | H1 primary cell (linemate, b2b+opp backup) | 145 | 0.0439 | highrisk rho=0.0693 | -0.0004 | - |

Empirical SOG / residual dependence by cell (H1):

| b2b & opp_backup | linemate | n | Pearson SOG | resid hit corr | game-demeaned SOG corr | both hit | product |
|---|---|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 9160 | 0.0765 | 0.0342 | 0.0141 | 0.2505 | 0.2547 |
| 0 | 1 | 6164 | 0.0275 | 0.0340 | -0.0581 | 0.2343 | 0.2521 |
| 1 | 0 | 805 | 0.0786 | 0.0391 | -0.0310 | 0.1913 | 0.2571 |
| 1 | 1 | 583 | -0.0465 | 0.0372 | -0.1875 | 0.1904 | 0.2537 |

- Counterargument tested: shared game pace explains positive teammate correlation; game-demeaned correlations and the non-linemate comparison do not support stronger H1 dependence in the b2b x backup-goalie cell.

## H2 - trailing-team empty-net and score-state copula

PBP 2026 empty-net mechanism (state indicates a goalie pulled; no team/score fields in clean PBP):

| State | events | SOG | goals | on-net attempts | goal rate |
|---|---:|---:|---:|---:|---:|
| regular | 117716 | 18153 | 2180 | 20333 | 0.1072 |
| empty_net | 4183 | 579 | 287 | 866 | 0.3314 |

R2 team-game empty-net summary (prior-only features used in models):

| Season | team-games | mean empty player-sec | mean empty SOG | mean empty ICF | share games with empty net |
|---|---:|---:|---:|---:|---:|
| 2023 | 2624 | 304.04 | 0.861 | 1.880 | 0.738 |
| 2024 | 2624 | 336.01 | 0.899 | 2.098 | 0.744 |
| 2025 | 2624 | 327.65 | 0.843 | 2.016 | 0.752 |
| 2026 | 296 | 267.46 | 0.841 | 1.986 | 0.662 |

- Prior `pull_secs` vs actual empty-net activity: corr(empty SOG)=0.0343, corr(empty secs)=0.0250; mean empty SOG high/low pull=0.8866/0.8466 (n=8168).

| Fold | Pair copula | n test | rho const | rho groups | dLL cond vs const | dLL cond vs indep |
|---|---|---:|---:|---|---:|---:|
| F1 | H2 close-game (all game pairs) | 22732 | 0.1461 | {'(0,)': 0.14119789162830262, '(1,)': 0.1506149388564177} | -0.0001 | 0.0009 |
| F1 | H2 close-game (same-team pairs) | 10803 | 0.2149 | {'(0,)': 0.18643344924931599, '(1,)': 0.23907638843858367} | -0.0005 | 0.0065 |
| F2 | H2 close-game (all game pairs) | 24708 | 0.1230 | {'(0,)': 0.13026910070591782, '(1,)': 0.11784906124996145} | 0.0001 | 0.0004 |
| F2 | H2 close-game (same-team pairs) | 11853 | 0.2063 | {'(0,)': 0.20369278675998015, '(1,)': 0.2081128317619861} | -0.0000 | 0.0032 |

- Counterargument tested: the empty-net mechanism is descriptively real (higher on-net goal rate with goalie pulled; positive prior pull/empty association), but a pregame score-state copula must improve OOS joint predictions; the OOS copula deltas above are the decision test.

## H3 - shared power-play exposure and cross-slip losses

- PP1 proxy: top-5 prior pp_unit_prior skaters per game/team.

| Fold | n pairs | PP1-shared pairs | both miss PP1 | both miss other | miss excess PP1 | miss excess other | diff (CI gid, p) |
|---|---:|---:|---:|---:|---:|---:|---|
| F1 | 10803 | 760 | 0.3132 | 0.3006 | 0.0720 | 0.0375 | 0.0345 (gid [0.0008, 0.0700]; date [-0.0013, 0.0700]; p=0.0539) |
| F2 | 11853 | 730 | 0.3082 | 0.3154 | 0.0735 | 0.0507 | 0.0228 (gid [-0.0200, 0.0647]; date [-0.0208, 0.0670]; p=0.2957) |

Portfolio MC simulation (4 slips/day; policy A generic caps, policy B generic + shared-PP cap):

| Fold | N | dates | ROI A | ROI B | dd A | dd B | dd improve (CI, p) | cov A | cov B | all-loss A | all-loss B | PP-dup A/B |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| F1 | 5 | 95 | -0.1210 | -0.1179 | 118.97 | 116.16 | 2.82 ([-5.5948, 10.6772], p=0.2647) | 0.5353 | 0.5348 | 0.252 | 0.258 | 0.323/0.274 |
| F1 | 7 | 89 | -0.1358 | -0.1318 | 174.91 | 168.27 | 6.64 ([-3.8415, 13.9120], p=0.1289) | 0.5366 | 0.5320 | 0.357 | 0.354 | 0.530/0.502 |
| F2 | 5 | 91 | -0.1641 | -0.1650 | 162.82 | 162.67 | 0.16 ([-6.4581, 5.4691], p=0.5594) | 0.5273 | 0.5274 | 0.295 | 0.297 | 0.299/0.247 |
| F2 | 7 | 84 | -0.1585 | -0.1549 | 201.87 | 197.71 | 4.16 ([-4.2100, 13.7391], p=0.1728) | 0.5320 | 0.5244 | 0.391 | 0.384 | 0.486/0.460 |

- Counterargument tested: generic game/player caps already capture shared-team exposure; the incremental PP cap is evaluated on top of the generic cap.

## Feature discovery - new candidate variables (strict WF OOS, BH/Holm)

At least 3 new candidates from local PBP and DuckDB tables span coach/rotation, shot-diet geometry, hidden box-score luck, and market microstructure. PBP (`nhl_r2` players/partners) and odds history end before Dec-2026, so F3 candidate coverage is unavailable; candidates are tested on F1/F2.

| Candidate | Feature source | F1 dBrier vs parent (q) | F1 dLL vs parent (q) | F2 dBrier vs parent (q) | F2 dLL vs parent (q) |
|---|---|---:|---:|---:|---:|---|
| cand_pbp_empty_secs_prior | PBP r2 player empty-net seconds prior 10g | -0.0001 (0.8515) | -0.0002 (0.8437) | -0.0004 (0.3391) | -0.0007 (0.3209) |
| cand_pbp_iff_rate_prior | PBP r2 player IFF prior 10g | -0.0002 (0.2008) | -0.0004 (0.2273) | -0.0000 (0.9978) | 0.0000 (0.9752) |
| cand_pbp_top_partner_share_prior | PBP r2 shift partners top-partner share prior 10g | -0.0002 (0.3797) | -0.0005 (0.3209) | -0.0002 (0.1526) | -0.0005 (0.1779) |
| cand_pbp_finish_luck_prior | PBP r2 goals - conv*IFF prior 10g | -0.0000 (0.9752) | -0.0000 (0.9714) | -0.0000 (0.2858) | -0.0001 (0.2590) |
| cand_pbp_en_shot_share_prior | PBP r2 team empty-net SOG share prior 10g | 0.0007 (0.1261) | 0.0015 (0.1261) | -0.0005 (0.5745) | -0.0010 (0.5730) |
| cand_odds_over_move | odds_hist.db open->close over implied move | 0.0000 (1.0000) | 0.0000 (1.0000) | -0.0001 (0.6082) | -0.0001 (0.5730) |
| cand_odds_close_vig | odds_hist.db closing vig | -0.0002 (0.2624) | -0.0004 (0.2478) | 0.0001 (0.2858) | 0.0001 (0.2999) |

- Multiplicity ledger: 118 tests; CI>0=5; BH q<=0.05=23; Holm p<=0.05=0; global pass=0.

## Frozen F3 evaluation (secondary execution check)

- frozen_evaluator ran=True n=1640 brier=0.1413 log_loss=0.4512 roi_post_fee=-0.0768 blind=REPRO_OK_NO_EDGE
- F3 coverage gate = False for NHL-only; no F3 ROI/EDGE claim.

## Verdict and why

- **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
- Strict EDGE gate: OOS Brier/log-loss must beat both parent and market in F1 and F2, fee-adjusted ROI >0 with both game- and date-cluster CI lower bounds >0, >=50 bets, and BH/Holm q<=0.05. No hypothesis or candidate clears this gate.
- Strongest counterarguments were tested head-on: H1 shared game pace (game-demeaned correlations and non-linemate comparison), H2 mechanical late-game empty-net behavior vs pregame predictability (PBP/r2 mechanism vs OOS copula), and H3 generic caps vs incremental PP exposure (portfolio simulation on top of generic caps).
- Limitations: no archived NHL same-player RFQ combo prices (no combo ROI claim); maker adverse selection not claimed; F3 NHL coverage <15 ET dates; PBP/odds candidate features stop before Dec-2026.

## Artifacts

- `fbq752_corr_nhl_fatigue_linemate_empty_net.py`
- `fbq752_corr_nhl_fatigue_linemate_empty_net.json`
- `fbq752_corr_nhl_fatigue_linemate_empty_net_preds.csv`
- `fbq752_corr_nhl_fatigue_linemate_empty_net.md`
- Temporary work files and frozen_evaluator temporary prediction dumps were deleted; only compact eval JSON, markdown, script and compact OOS predictions CSV remain.
