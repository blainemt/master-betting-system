# FBQ-364: Foul-Trouble Cascade & Referee-Crew Interaction Simulator (NBA & NCAAB)

Generated: 2026-12-23T12:55:05-0800 | seed=3642026 | B=1000

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 1. Data audit

- NBA base rows=73146 gids=1284 seasons={'2024-25': 25016, '2023-24': 24582, '2025-26': 23548}; Nov 28-29 excluded.
- player_features rows=78215 gids=3651; team_games rows=7302.
- officials map gids=4043 (+339 2026-27 from nba_v2 summary).
- PBP audit (data/nba_factors/summary_slim/*.json (2025-26 PBP + 2 games 2026-10)): games=1224, foul events=42526.
| foul state | events | pulled within 120s | rate | regularized prior |
|---|---:|---:|---:|---:|
| f2_q1 | 1270 | 826 | 0.650 | 0.648 |
| f2_q2 | 3771 | 1593 | 0.422 | 0.423 |
| f3_h1 | 1074 | 866 | 0.806 | 0.801 |
| f4_q3 | 844 | 580 | 0.687 | 0.683 |
| f4_q4 | 1752 | 611 | 0.349 | 0.350 |
| f5_any | 764 | 415 | 0.543 | 0.542 |

- NCAAB team-game rows=42262; closing games=19162 by season={'2024-25': 5762, '2025-26': 5734, '2023-24': 5441, '2026-27': 2225}.

## 2. Structural Markov foul cascade

- **F1** train=['2023-24']: league PF/min=0.0775, OT rate=0.0485, minutes calibration c=1.037, crew foul refs=80 std=0.009709635854033926; pull matrix={'p2_q1': 0.648, 'p2_q2': 0.423, 'p3_h1': 0.801, 'p4_h1': 0.95, 'p4_q3': 0.683, 'p4_q4': 0.35, 'p5': 0.542}.
  - dispersion: pts:r=6.0,pi=0.078, reb:r=30.0,pi=0.009, ast:r=16.0,pi=0.046, tpm:r=20.0,pi=0.070.
- **F2** train=['2023-24', '2024-25']: league PF/min=0.0773, OT rate=0.0488, minutes calibration c=1.035, crew foul refs=82 std=0.009776321338964484; pull matrix={'p2_q1': 0.648, 'p2_q2': 0.423, 'p3_h1': 0.801, 'p4_h1': 0.95, 'p4_q3': 0.683, 'p4_q4': 0.35, 'p5': 0.542}.
  - dispersion: pts:r=6.0,pi=0.076, reb:r=30.0,pi=0.006, ast:r=20.0,pi=0.035, tpm:r=20.0,pi=0.051.

## 3. OOS vs closing market B1 (NBA player props, all main+alt rungs)

| fold | n | games | dates | Brier model | Brier market | dBrier | dBrier gid CI95 | dBrier date CI95 | dLogLoss | dLogLoss gid CI95 | dLogLoss date CI95 |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|---|
| F1 | 333151 | 435 | 161 | 0.142750 | 0.129566 | +0.013184 | [0.011813643608206288, 0.01465898084425771] | [0.011851393731767405, 0.01479778588271452] | +0.034214 | [0.03046008248977813, 0.03807155886543309] | [0.02960179583731568, 0.03914614053532903] |
| F2 | 315344 | 428 | 159 | 0.148059 | 0.130678 | +0.017381 | [0.015831508279075937, 0.019040206794258142] | [0.015871707870998484, 0.01890978738134681] | +0.047676 | [0.04262316289126297, 0.052410648040733886] | [0.04285741812600696, 0.05199435568826433] |

| fold | tail n (80-99%) | tail ECE model | tail ECE market | main n | main dBrier | alt n | alt dBrier | RA dBrier | RA dLogLoss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | 110660 | 0.04971114765334826 | 0.009502420259999714 | 50032 | +0.02089 | 283119 | +0.01182 | +0.010306 | +0.026011 |
| F2 | 105112 | 0.05719896564283504 | 0.008369290997304484 | 47096 | +0.02852 | 268248 | +0.01543 | +0.014349 | +0.038470 |

### Foul-trouble diagnostics (OOS test seasons)

| fold | mean P(foul-trouble min lost) | mean P(f>=4) | mean P(f=6) | mean pred min | mean actual min | corr(pred loss, bench min resid) | corr(pred loss, FTA resid) |
|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | 0.2870 | 0.2078 | 0.0072 | 24.67 | 27.16 | 0.0006731142742116031 | 0.06563930754863453 |
| F2 | 0.3096 | 0.2310 | 0.0086 | 24.16 | 26.76 | 0.0536684942321117 | 0.06153456337149656 |

## 4. NCAAB structural team-foul cascade totals (devigged closing B1)

| test season | n games | dates | Brier model | Brier market | dBrier | dBrier gid CI95 | dBrier date CI95 | dLogLoss | dLogLoss gid CI95 | dLogLoss date CI95 | mean pred bonus FTA |
|---|---:|---:|---:|---:|---:|---|---|---:|---|---|---:|
| 2024-25 | 5686 | 149 | 0.274131 | 0.249865 | 0.024266 | [0.020261931180541856, 0.028173947792047214] | [0.02040885891319319, 0.027914252489356594] | 0.055970 | [0.04783142943348459, 0.06497983372365787] | [0.048162198993951626, 0.06500397406901043] | 2.181 |
| 2025-26 | 5642 | 145 | 0.277791 | 0.250030 | 0.027761 | [0.023137357790189328, 0.03250661058552039] | [0.022535831708325658, 0.03258392352957648] | 0.069392 | [0.05863982306906095, 0.07950884108810075] | [0.05802773804553631, 0.08139130610465935] | 2.261 |

## 5. Zero-refit Dec-2026 real Kalshi ceil-fee ask check

- NBA strict panel: liquid legs=202, model-selected=62, dates=['2026-12-21']; selected ROI=-0.12152269399707173 (n_traded=62, date CI=[-0.12152269399707177, -0.12152269399707177], gid CI=[-0.16984518734574816, 0.09389121536896389]); all-liquid ROI=0.00724998616414853 (n=202).
- NBA selected Brier model/market=0.11737668588573626/0.08832475247524753, log-loss model/market=0.4068402631298255/0.31905470697330174.
- NCAAB F3 panel: liquid legs=8314, model-selected=2722, ROI=-0.024823627130405555 (date CI=[-0.060691599823333775, 0.03250254870615585], gid CI=[-0.07627192715877534, 0.024870062806421265]); note=ncaab_legs FWD ask=a; no bid column (ask==anchor), so spread<=0.05 filter unavailable for NCAAB panel.

## 6. Multiplicity family (BH / Holm)

- Tests: 20, BH q<=0.05: 0, Holm q<=0.05: 0, min BH q=1.0.
| test | estimate | p | q_BH | p_Holm |
|---|---:|---:|---:|---:|
| F1|market|dBrier_gid | 0.013184269801612693 | 1.0 | 1.0 | 1.0 |
| F1|market|dBrier_date | 0.013184269801612693 | 1.0 | 1.0 | 1.0 |
| F1|market|dLogLoss_gid | 0.03421426060024226 | 1.0 | 1.0 | 1.0 |
| F1|market|dLogLoss_date | 0.03421426060024226 | 1.0 | 1.0 | 1.0 |
| F2|market|dBrier_gid | 0.01738111958081631 | 1.0 | 1.0 | 1.0 |
| F2|market|dBrier_date | 0.01738111958081631 | 1.0 | 1.0 | 1.0 |
| F2|market|dLogLoss_gid | 0.047676164315697635 | 1.0 | 1.0 | 1.0 |
| F2|market|dLogLoss_date | 0.047676164315697635 | 1.0 | 1.0 | 1.0 |
| F3_NBA|ask|roi_date | None | 1.0 | 1.0 | 1.0 |
| F3_NBA|ask|roi_gid | None | 0.7242757242757243 | 1.0 | 1.0 |
| NCAAB|2024-25|market|dBrier_gid | 0.024265884682554483 | 1.0 | 1.0 | 1.0 |
| NCAAB|2024-25|market|dBrier_date | 0.024265884682554483 | 1.0 | 1.0 | 1.0 |
| NCAAB|2024-25|market|dLogLoss_gid | 0.05597018524297103 | 1.0 | 1.0 | 1.0 |
| NCAAB|2024-25|market|dLogLoss_date | 0.05597018524297103 | 1.0 | 1.0 | 1.0 |
| NCAAB|2025-26|market|dBrier_gid | 0.027761117448452992 | 1.0 | 1.0 | 1.0 |
| NCAAB|2025-26|market|dBrier_date | 0.027761117448452992 | 1.0 | 1.0 | 1.0 |
| NCAAB|2025-26|market|dLogLoss_gid | 0.06939241848493789 | 1.0 | 1.0 | 1.0 |
| NCAAB|2025-26|market|dLogLoss_date | 0.06939241848493789 | 1.0 | 1.0 | 1.0 |
| F3_NCAAB|ask|roi_date | None | 0.8771228771228772 | 1.0 | 1.0 |
| F3_NCAAB|ask|roi_gid | None | 0.8251748251748252 | 1.0 | 1.0 |

## 7. Pass/fail gate

- F1 beats market Brier & log-loss (both cluster CIs <0, BH q<=0.05): False
- F2 beats market Brier & log-loss (both cluster CIs <0, BH q<=0.05): False
- Dec-2026 real Kalshi NBA ROI >0 with CI>0: False
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## 8. Frozen evaluator / blind recompute

- F1: frozen_eval_rc=0, blind_rc=0, blind_result=PROMOTE_OK, blocks=[]; artifacts `fbq364_work/fbq364_trackA_foul_trouble_ref_cascade_F1_frozen_eval.json`, `fbq364_work/fbq364_trackA_foul_trouble_ref_cascade_F1_blind.json`.
- F2: frozen_eval_rc=0, blind_rc=0, blind_result=PROMOTE_OK, blocks=[]; artifacts `fbq364_work/fbq364_trackA_foul_trouble_ref_cascade_F2_frozen_eval.json`, `fbq364_work/fbq364_trackA_foul_trouble_ref_cascade_F2_blind.json`.

## 9. Limitations

- No player-level quarter-by-quarter foul timing exists for 2023-24/2024-25 locally; the 4-quarter cascade is parameterized from training-season box player per-minute foul rates and a regularized coach bench-pull transition matrix estimated from 2025-26 PBP foul-state->substitution events (used as a fixed structural prior across folds, audited, not tuned to prop outcomes; see pbp_audit).
- Referee-crew whistle multipliers are additive EB referee effects fit on training-season team PF/poss and FTA/poss; 2026-27 crews come from data/raw/nba_v2/summary gameInfo.officials; unknown crews fall back to multiplier 1.0. Opponent foul-drawing falls back to causal prior opponent FTA/min.
- Historical market B1 is the consensus no-vig implied probability in fs_nba_base (not executable Kalshi order-book ask); historical ROI is not part of the gate.
- F3 NBA strict panel uses Dec-2026 real_kalshi_combos single-stat legs settled by nba_box scores, spread<=0.05, non-live, DNP excluded; zero refit (params fit on 2023-24..2025-26).
- NCAAB has no local player-prop market; the NCAAB extension models game totals from a team-level NCAA bonus/team-foul accumulation cascade (7th/10th team foul bonus), scored vs devigged closing totals. NCAAB F3 asks come from ncaab_legs FWD (a=ask, no bid stored), so spread<=0.05 cannot be enforced there.
- No coach identity column exists locally; the bench-pull matrix is league-level with starter/bench prior roles, not team-specific coach parameters.
