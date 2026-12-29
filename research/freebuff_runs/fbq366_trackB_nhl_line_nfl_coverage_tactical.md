# FBQ-366: NHL Line/Pair Matching & NFL Coverage/Pressure Tactical Matchup Models

Generated: 2026-12-23T12:56:45.284408. Study: FBQ-366 (Track B #2, CoS-061). Verdict: **NO EDGE**

## 1. Hypothesis, mechanism, and pre-registered design
**NHL:** home-ice last change lets the home coach pick line pairings; top offensive lines/P-K units face shutdown D-pairs and penalty-kill units asymmetrically home vs away. A hierarchical empirical-Bayes player offensive latent `u` (blended train-season outcome rate + prior usage/60 composite) interacts bilinearly with an opponent defensive latent `v` (train-season shots/points allowed EB factor blended with test-available prior opponent shot-suppression/block composite), separately home and away. V2 adds power-play unit role x opponent PK-vulnerability, split home/away. V3 adds main role/defense/PK home differentials.
**NFL:** defensive pressure and coverage profiles interact with offensive target depth and position (WR/TE/RB). Strictly-prior team-defense hierarchical EWMA/EB proxies built from local box/PBP/snap tables: pressure latent `P` = mean z(sacks+qb_hits per dropback, sack rate, -pass EPA allowed/dropback); coverage latent `C` = mean z(pass defends+INTs per dropback, INT rate, DB snap share, -DL snap share). Player target-depth latent `d` is a hierarchical EB blend of prior aDOT and air-yards share toward position-group means. V1 interacts d x P, d x C, TE x P, RB x P, WR x C; V2 adds opponent prior positional target-share redistribution (TE/WR/RB); V3 adds depth and extra position-coverage terms.
**Baselines and fees:** `B1` = closing consensus no-vig market probability `market_p` of the over contract (rows with `y = actual >= k`). All models are offset logistic anchored on `logit(market_p)` with L2 ridge selected by train-only chronological inner holdout. Historical ROI uses vig-inclusive sportsbook reciprocal proxy asks as secondary diagnostics. Real Dec-2026 Kalshi ROI uses exact `ceil(0.07*p*(1-p)*100)/100` taker fee, stored bid/ask spread<=0.05, non-live, DNP/missing-box exclusion.
**Folds:** NHL F1 2023-24 -> 2024-25, F2 2023-24..2024-25 -> 2025-26, F3 2023-24..2025-26 -> 2026-27 YTD; NFL receiving F1 2023 -> 2024, F2 2023..2024 -> 2025 (F3 unavailable: no 2026 NFL contract outcomes/prices). Zero gid overlap asserted; Nov 28-29 excluded.

## 2. Verifiable local field audit (coverage and missing granular fields)
- **NHL local fields used:** contracts/dataset strictly-prior usage (`toi_prior`, `pp_share_prior`, `pp_unit_share_prior`, `point_rate60_prior`, `sog_rate60_prior`), pregame opponent defense rolling (`opp_team_sog_a10`, `opp_block_rate`, `opp_ppg_against`), home/away, player/team box outcomes for EB latent factors (train seasons only). 2026-27 box files: 482 games (2026-10-16..2026-12-22).
- **NHL missing locally:** true shift charts, 5v5 on-ice line/pair identities, player-level on-ice xG/CF outcomes per matchup, exact D-pair deployment, and 2026-27 `ppg_against` coverage (0% after early season; forward PK term filled from box/game-level PPGA or shrunk to train mean). Line matching is therefore modeled via player role latent x opponent defensive latent x home/away, not literal shift-chart pair tracking.
- **NFL local fields used:** `nfl_week_*.csv` 2020-2026 (122863 REG player-week rows) defensive box stats (`def_sacks`, `def_qb_hits`, `def_pass_defended`, `def_interceptions`), offensive targets/air yards by WR/TE/RB; `pbp_teams` 2020-2026 opponent pass EPA/dropbacks; `snap_counts_*.csv` defensive DB/LB/DL snap shares; `fs_nfl_contracts_features` prior target depth/usage.
- **NFL missing locally:** charted blitz rate, charted pressure/hurry rate, man-vs-zone coverage rate, time-to-throw, route-level slot rate, CB-level coverage, and routes run. These exact charting fields do not exist in the allowed local files; box/PBP/snap proxies are documented verifiable substitutes, not charted blitz/coverage labels.

## 3. Data, folds, and model fits
| Sport | Fold | Train seasons | Test season | n test | test games | test dates | train max | test range | gid overlap |
|---|---|---|---|---:|---:|---:|---|---|---:|
| NHL | F1 | 2023-24 | 2024-25 | 3035 | 96 | 96 | 2024-04-18 | 2024-10-04..2025-04-17 | 0 |
| NHL | F2 | 2023-24, 2024-25 | 2025-26 | 3093 | 92 | 92 | 2025-04-17 | 2025-10-07..2026-04-16 | 0 |
| NHL | F3 | 2023-24, 2024-25, 2025-26 | 2026-27 | 4147 | 96 | 14 | 2026-04-16 | 2026-10-07..2026-10-20 | 0 |
| NFL | F1 | 2023 | 2024 | 10505 | 193 | 51 | 2024-01-07 | 2024-09-05..2025-01-05 | 0 |
| NFL | F2 | 2023, 2024 | 2025 | 10800 | 195 | 48 | 2025-01-05 | 2025-09-04..2026-01-04 | 0 |

### 3.1 OOS Brier / log-loss vs closing market B1 (negative delta = improvement)
| Sport | Fold | Variant | n | Brier model | Brier B1 | dBrier [game CI; date CI] | dLogLoss [game CI; date CI] |
|---|---|---|---:|---:|---:|---|---|
| NHL | F1 | nhl_line_home | 3035 | 0.24413 | 0.24420 | -0.00007 ([-0.0016, 0.0015]; [-0.0016, 0.0015]) | -0.00012 ([-0.0035, 0.0030]; [-0.0031, 0.0028]) |
| NHL | F1 | nhl_line_pp | 3035 | 0.24414 | 0.24420 | -0.00005 ([-0.0016, 0.0015]; [-0.0016, 0.0015]) | -0.00008 ([-0.0034, 0.0030]; [-0.0031, 0.0029]) |
| NHL | F1 | nhl_full | 3035 | 0.24562 | 0.24420 | 0.00142 ([-0.0003, 0.0033]; [-0.0004, 0.0032]) | 0.00300 ([-0.0006, 0.0066]; [-0.0006, 0.0066]) |
| NHL | F2 | nhl_line_home | 3093 | 0.24037 | 0.24093 | -0.00057 ([-0.0017, 0.0005]; [-0.0017, 0.0005]) | -0.00122 ([-0.0033, 0.0011]; [-0.0034, 0.0009]) |
| NHL | F2 | nhl_line_pp | 3093 | 0.24018 | 0.24093 | -0.00075 ([-0.0018, 0.0003]; [-0.0018, 0.0003]) | -0.00160 ([-0.0036, 0.0005]; [-0.0037, 0.0004]) |
| NHL | F2 | nhl_full | 3093 | 0.24034 | 0.24093 | -0.00059 ([-0.0017, 0.0005]; [-0.0017, 0.0005]) | -0.00128 ([-0.0034, 0.0010]; [-0.0035, 0.0009]) |
| NHL | F3 | nhl_line_home | 4147 | 0.23292 | 0.23284 | 0.00009 ([-0.0008, 0.0010]; [-0.0006, 0.0008]) | 0.00004 ([-0.0020, 0.0022]; [-0.0014, 0.0015]) |
| NHL | F3 | nhl_line_pp | 4147 | 0.23298 | 0.23284 | 0.00015 ([-0.0008, 0.0011]; [-0.0006, 0.0009]) | 0.00013 ([-0.0020, 0.0024]; [-0.0015, 0.0018]) |
| NHL | F3 | nhl_full | 4147 | 0.23329 | 0.23284 | 0.00045 ([-0.0006, 0.0015]; [-0.0004, 0.0013]) | 0.00084 ([-0.0013, 0.0032]; [-0.0008, 0.0025]) |
| NFL_receiving | F1 | nfl_pressure_depth | 10505 | 0.24150 | 0.24105 | 0.00046 ([-0.0002, 0.0012]; [-0.0005, 0.0014]) | 0.00093 ([-0.0005, 0.0024]; [-0.0011, 0.0030]) |
| NFL_receiving | F1 | nfl_matchup | 10505 | 0.24220 | 0.24105 | 0.00115 ([0.0002, 0.0021]; [0.0001, 0.0022]) | 0.00234 ([0.0003, 0.0043]; [0.0000, 0.0049]) |
| NFL_receiving | F1 | nfl_full | 10505 | 0.24223 | 0.24105 | 0.00119 ([0.0002, 0.0022]; [0.0001, 0.0022]) | 0.00241 ([0.0003, 0.0044]; [0.0001, 0.0048]) |
| NFL_receiving | F2 | nfl_pressure_depth | 10800 | 0.24729 | 0.24702 | 0.00027 ([-0.0003, 0.0008]; [-0.0003, 0.0008]) | 0.00055 ([-0.0005, 0.0016]; [-0.0007, 0.0016]) |
| NFL_receiving | F2 | nfl_matchup | 10800 | 0.24746 | 0.24702 | 0.00044 ([-0.0001, 0.0010]; [-0.0002, 0.0010]) | 0.00088 ([-0.0003, 0.0020]; [-0.0003, 0.0020]) |
| NFL_receiving | F2 | nfl_full | 10800 | 0.24763 | 0.24702 | 0.00062 ([-0.0000, 0.0012]; [-0.0001, 0.0012]) | 0.00124 ([-0.0000, 0.0023]; [-0.0000, 0.0025]) |

### 3.2 Secondary rush-market NFL tactical diagnostic
| Sport | Fold | Variant | n | dBrier [game; date] | dLogLoss [game; date] |
|---|---|---|---:|---|---|
| NFL_rush | F1 | nfl_rush_tactical | 3320 | 0.00075 ([-0.0016, 0.0032]; [-0.0017, 0.0033]) | 0.00148 ([-0.0031, 0.0062]; [-0.0037, 0.0065]) |
| NFL_rush | F2 | nfl_rush_tactical | 3784 | 0.00023 ([-0.0017, 0.0019]; [-0.0019, 0.0025]) | 0.00044 ([-0.0032, 0.0041]; [-0.0039, 0.0044]) |

### 3.3 Historical sportsbook-reciprocal proxy ROI (threshold 0.02, exact taker ceil fee)
| Sport | Fold | Variant | n sel | ROI | game CI | date CI |
|---|---|---|---:|---:|---|---|
| NHL | F1 | nhl_line_home | 2707 | -7.09% | [-11.41%, -2.47%] | [-11.76%, -2.54%] |
| NHL | F1 | nhl_line_pp | 2693 | -6.88% | [-11.28%, -2.20%] | [-11.51%, -2.29%] |
| NHL | F1 | nhl_full | 2278 | -9.44% | [-13.94%, -4.87%] | [-14.21%, -5.08%] |
| NHL | F2 | nhl_line_home | 1821 | -4.43% | [-9.23%, 0.31%] | [-8.97%, 0.18%] |
| NHL | F2 | nhl_line_pp | 1754 | -5.09% | [-9.94%, -0.25%] | [-9.57%, -0.75%] |
| NHL | F2 | nhl_full | 1957 | -2.80% | [-7.31%, 1.58%] | [-6.94%, 1.44%] |
| NHL | F3 | nhl_line_home | 3258 | -7.02% | [-10.25%, -3.41%] | [-9.30%, -4.94%] |
| NHL | F3 | nhl_line_pp | 3166 | -7.92% | [-11.36%, -4.09%] | [-10.45%, -5.83%] |
| NHL | F3 | nhl_full | 2417 | -7.50% | [-11.55%, -3.34%] | [-10.32%, -4.81%] |
| NFL_receiving | F1 | nfl_pressure_depth | 3419 | -10.70% | [-15.91%, -5.55%] | [-17.55%, -3.48%] |
| NFL_receiving | F1 | nfl_matchup | 5055 | -12.06% | [-17.17%, -6.87%] | [-17.57%, -6.95%] |
| NFL_receiving | F1 | nfl_full | 5010 | -12.85% | [-17.86%, -7.80%] | [-18.38%, -8.06%] |
| NFL_rush | F1 | nfl_rush_tactical | 2479 | -6.31% | [-12.15%, 0.25%] | [-12.36%, -0.46%] |
| NFL_receiving | F2 | nfl_pressure_depth | 1653 | -4.32% | [-11.78%, 3.39%] | [-11.96%, 3.87%] |
| NFL_receiving | F2 | nfl_matchup | 2064 | -7.59% | [-14.59%, -1.23%] | [-14.45%, 0.26%] |
| NFL_receiving | F2 | nfl_full | 2232 | -12.27% | [-18.28%, -5.78%] | [-19.20%, -5.00%] |
| NFL_rush | F2 | nfl_rush_tactical | 2655 | -8.05% | [-14.18%, -2.13%] | [-15.66%, -0.60%] |

## 4. Dec-2026 real Kalshi zero-refit check
- NHL strict panel: raw dec NHL points legs=108, after spread<=0.05/non-live/DNP/match/dedup n=58 dates=['2026-12-17', '2026-12-21']; settled from `data/raw/nhl_box`; DNP/missing box excluded.
- strict real Kalshi: n_legs=58 dates=['2026-12-17', '2026-12-21']. Zero-refit points model trained on 2023-24..2025-26 only.
  - `nhl_line_home`: scoring n=58 Brier 0.10714 vs mid 0.10699; edge>0 n=23 ROI=-0.79% dateCI=[-11.63%, 21.58%]; net-fee>0 n=3 ROI=-21.26%; all-legs ROI=-2.99%.
  - `nhl_line_pp`: scoring n=58 Brier 0.10684 vs mid 0.10699; edge>0 n=27 ROI=0.46% dateCI=[-7.57%, 21.58%]; net-fee>0 n=8 ROI=0.43%; all-legs ROI=-2.99%.
  - `nhl_full`: scoring n=58 Brier 0.10625 vs mid 0.10699; edge>0 n=27 ROI=4.73% dateCI=[-2.08%, 19.52%]; net-fee>0 n=19 ROI=1.61%; all-legs ROI=-2.99%.
- supplemental forward kalshi_ask: n_legs=275 dates=['2026-12-01', '2026-12-02', '2026-12-03', '2026-12-04', '2026-12-08']. Zero-refit points model trained on 2023-24..2025-26 only.
  - `nhl_line_home`: scoring n=275 Brier 0.15086 vs mid 0.14961; edge>0 n=249 ROI=-2.20% dateCI=[-7.87%, 2.23%]; net-fee>0 n=161 ROI=-0.09%; all-legs ROI=-1.72%.
  - `nhl_line_pp`: scoring n=275 Brier 0.15129 vs mid 0.14961; edge>0 n=243 ROI=-1.31% dateCI=[-8.54%, 4.34%]; net-fee>0 n=159 ROI=-3.30%; all-legs ROI=-1.72%.
  - `nhl_full`: scoring n=275 Brier 0.15198 vs mid 0.14961; edge>0 n=203 ROI=-1.38% dateCI=[-9.94%, 5.96%]; net-fee>0 n=159 ROI=-0.95%; all-legs ROI=-1.72%.
- NFL Dec-2026 real Kalshi: raw legs=264, spread<=0.05=221, settleable=0; evaluable=False. Reason: Dec-2026 real_kalshi_combos NFL slates are 2026-12-17..23 (NFL week 16); local data/raw/nfl_box is archived/empty, nfl_week_2026 ends week 15 (2026-12-14), fs_nfl_dataset 2026 ends 2026-12-14, and fs_parlay_forward_legs has zero NFL rows. No local box outcome exists for those slates.

## 5. Multiplicity, canonical evaluation, and blind recomputation
- Primary scoring family (NHL+NFL F1/F2, 3 variants, Brier+logloss): m=24, BH q<=0.05=0, Holm q<=0.05=0, min BH q=0.667333, min Holm p=1.000000.
- Full registered family (all scoring F1/F2/F3, proxy ROI, secondary rush): m=48, BH q<=0.05=0, Holm q<=0.05=0, min BH q=1.000000, min Holm p=1.000000.
- Frozen evaluator: 2 variants, all exit zero=True. Headline: {'variant_id': 'nhl_full_oos_over', 'status': 'discard', 'exit_code': 0, 'eval_json': 'fbq366_work/eval/nhl_full_oos_over.json', 'n': 6128, 'brier': 0.24295570152576787, 'brier_model': 0.24295570152576787, 'brier_market': 0.24254918745455437, 'brier_skill_vs_market': -0.0016760067328185357, 'log_loss': 0.6788228966726282, 'log_loss_market': 0.6779800735596729, 'ece_10bin': 0.01115838641001186, 'roi_pre_fee': -0.05028780962136476, 'roi_post_fee': -0.08747956921548057, 'hit_rate': 0.46475195822454307}.
- Blind recompute headline exit=0; result=PROMOTE_OK.

## 6. Verdict: **NO EDGE**
- EDGE gate met: False; requirements: {'beats_B1_Brier_and_logloss_both_F1_F2_clustered_CI_lt0_BH_q_le_0.05': False, 'positive_real_Dec2026_Kalshi_ceil_fee_ask_ROI': True, 'strict_real_kalshi_panel_evaluable': True}.
- DEPLOYABLE FIX gate met: False; requirements: {'beats_B1_Brier_and_logloss_both_F1_F2_both_CI_upper_lt0_BH_q_le_0.05': False, 'folds_required': ['F1', 'F2']}.
- Candidate variants: deployable=[], edge=[].

## 7. Why it missed / limits and next hypothesis
- The structural tactical blocks did not beat the closing market B1 on both OOS Brier and log-loss across both F1 and F2 with both game- and date-clustered CIs below zero and BH q<=0.05. Local fields are box/PBP/snap proxies: NHL line matching lacks shift charts/pair identities and NFL lacks charted blitz/pressure/man-zone/time-to-throw; offset logistic anchors close to the consensus market, so residual tactical signal is small relative to vig and exact Kalshi fees. NFL Dec-2026 real Kalshi legs cannot be settled locally because week-16 box outcomes are absent.
- Next hypothesis: prospectively capture true NHL shift-chart on-ice line/pair matchups and NFL NextGen/PFF blitz/pressure/man-zone/time-to-throw charting into a forward pregame feature store, then test the same hierarchical bilinear interaction on executable Kalshi order-book asks with maker-only fee stress; do not recycle box/PBP proxy composites.

## 8. Five-line verified summary
1. **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); hierarchical EB bilinear NHL line/PK matching (home/away) and NFL pressure/coverage x target-depth/position models, F1/F2 strict walk-forward, Nov 28-29 excluded, zero gid overlap, B=1000 game+date cluster bootstrap.
2. **Primary scoring family:** m=24 tests, BH q<=0.05=0, Holm p<=0.05=0, min BH q=0.667333, min Holm p=1.000000; best primary cells by delta: NHL:F2:nhl_line_pp:logloss n=3093 d=-0.00160 q=0.6673; NHL:F2:nhl_full:logloss n=3093 d=-0.00128 q=0.6673; NHL:F2:nhl_line_home:logloss n=3093 d=-0.00122 q=0.6673; NHL:F2:nhl_line_pp:brier n=3093 d=-0.00075 q=0.6673.
3. **Dec-2026 real Kalshi:** strict NHL points panel n=58 (spread<=0.05, non-live, DNP excluded, box-settled); model-selected-edge>0 ROI nhl_line_home=-0.79%(n=23); nhl_line_pp=0.46%(n=27); nhl_full=4.73%(n=27); NFL Dec-2026 settleable=0 (week-16 box absent).
4. **F3 2026-27 YTD NHL:** F3:nhl_full n=4147 dBrier=0.00045 dLL=0.00084.
5. **Artifacts:** `fbq366_trackB_nhl_line_nfl_coverage_tactical.py/.json/.md` + compact `fbq366_work/eval/*.json` and blind recompute; read-only inputs only (no SQLite opened), no bets/APIs/secrets/live processes, no raw prediction dumps retained, no git push.
