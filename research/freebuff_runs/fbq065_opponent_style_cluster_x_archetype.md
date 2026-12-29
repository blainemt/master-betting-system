# FBQ-065 — Opponent defensive-style clusters x player archetype (NBA, NHL)

Generated: 2026-12-17. Runtime: 92.8s. Study ID: FBQ-065.

## 1. Hypothesis
FBQ-052 found specific player-vs-opponent effects are noise (NBA tau ~0, 1-4 meetings per pair-season). Pooling opponents into train-only defensive-style clusters and players into train-only archetypes gives hundreds of observations per cell. Hypothesis: EB-shrunk cluster x archetype residuals have tau > 0 and next-season persistence beyond position-level DvP.

## 2. Data and leakage controls
- NBA main-line props (`fs_nba_base.parquet`): 73,943 rows loaded, seasons {"2023-24": 24712, "2024-25": 25256, "2025-26": 23975}; date range 2023-10-24..2026-04-12; excluded 2026-11-28/29 rows: 0; rows used 73,943. Stats: pts 19,347 / reb 19,146 / ast 18,195 / tpm 17,255.
- NHL main-line contracts (`fs_nhl_contracts_features.parquet`): 14,298 rows loaded, seasons {"2023-24": 4023, "2024-25": 3035, "2025-26": 3093, "2026-27": 4147}; date range 2023-10-10..2026-10-20; excluded 2026-11-28/29 rows: 0; rows used 14,298. Stats: points 7,572 / sog 6,726. Team/opp names merged from `fs_nhl_dataset.parquet` on (gid, pid), coverage 1.0000.
- Forward panel (`fs_parlay_forward_legs.parquet`, price_source `kalshi_ask`): NBA 7,280 rows (7,160 prop-market rows, dates 2026-12-01..2026-12-16); NHL 779 points rows (dates 2026-10-22..2026-12-15). Zero-refit secondary sanity check only.
- Features use only pregame inputs. Same-game outcomes (`over`, `y`, `actual`, `hit`, `cur_toi`, etc.) are targets/settlement only and never model features. `f_p_model`/`f_p_market` were not used. NBA covariate `dvp_stat` and NHL covariates `opp_team_ga10`, `opp_team_sog_a10` are pregame.
- Cluster/archetype fitting: NBA opponent-style KMeans (k=4) on opponent profiles of ot_pace, ot_net_rtg, dvp_posg_pts/reb/ast/tpm; NBA archetype KMeans (k=4) on prior mean_stat/line ratio, min_mean, cv, p_pf36, starter_pf, position one-hot. NHL opponent-style KMeans (k=3) on opp profiles of opp_team_ga10, opp_team_sog_a10, close_tot; NHL archetype KMeans (k=3) on pos_D, toi_prior, pp_toi_prior, pp_share_prior, point_rate60_prior, sog_rate60_prior. All scalers/KMeans fit on train seasons only; test rows mapped by train-fit centroids.
- Proxy prices: NBA historical `best_po`/`best_pu` (best book implied) and NHL historical `1/over_decimal`, `1/under_decimal` (book implied). Only Dec 1-16 2026 forward rows use real `kalshi_ask`.
- Fee: exact Kalshi taker fee `ceil(7*a*(1-a))/100` per $1-face contract, ROI = sum(y - a - fee)/sum(a + fee).

## 3. Folds (strict walk-forward, zero gid overlap)
- NBA F1: train 2023-24 (24,712) -> test 2024-25 (25,256), train max 2024-04-14 < test min 2024-10-22, gid overlap 0.
- NBA F2: train 2023-24..2024-25 (49,968) -> test 2025-26 (23,975), train max 2025-04-13 < test min 2025-10-21, gid overlap 0.
- NHL F1: train 2023-24 (4,023) -> test 2024-25 (3,035), train max 2024-04-18 < test min 2024-10-04, gid overlap 0.
- NHL F2: train 2023-24..2024-25 (7,058) -> test 2025-26 (3,093), train max 2025-04-17 < test min 2025-10-07, gid overlap 0.
- NHL F3: train 2023-24..2025-26 (10,151) -> test 2026-27 (4,147, contract rows 2026-10-07..2026-10-20), train max 2026-04-16 < test min 2026-10-07, gid overlap 0.
- NBA has no 2026-27 main-line rows in the verified inputs, so NBA has F1/F2 only.

## 4. Tau by REML (residual = over - nv_over NBA; y - market_p NHL)
| Sport | Fold | Stat | tau REML | 95% profile-LL CI | p(LRT) | cells | sigma2 train | n train |
|---|---|---|---|---|---|---|---|---|
| NBA | F1 | pts | 0.0240 | [0.0080, 0.0444] | 0.0084 | 16 | 0.2488 | 6,390 |
| NBA | F1 | reb | 0.0000 | [0.0000, 0.0170] | 1.0000 | 16 | 0.2464 | 6,427 |
| NBA | F1 | ast | 0.0103 | [0.0000, 0.0332] | 0.3296 | 16 | 0.2439 | 6,147 |
| NBA | F1 | tpm | 0.0039 | [0.0000, 0.0302] | 0.4737 | 16 | 0.2383 | 5,748 |
| NBA | F2 | pts | 0.0031 | [0.0000, 0.0204] | 0.4638 | 16 | 0.2488 | 12,449 |
| NBA | F2 | reb | 0.0000 | [0.0000, 0.0143] | 1.0000 | 16 | 0.2464 | 12,466 |
| NBA | F2 | ast | 0.0215 | [0.0088, 0.0395] | 0.0030 | 16 | 0.2443 | 12,449 |
| NBA | F2 | tpm | 0.0084 | [0.0000, 0.0232] | 0.2551 | 16 | 0.2380 | 11,657 |
| NHL | F1 | points | 0.0112 | [0.0000, 0.0470] | 0.3776 | 9 | 0.2082 | 2,255 |
| NHL | F1 | sog | 0.0237 | [0.0000, 0.0653] | 0.1759 | 9 | 0.2430 | 1,768 |
| NHL | F2 | points | 0.0053 | [0.0000, 0.0380] | 0.4625 | 9 | 0.2220 | 3,765 |
| NHL | F2 | sog | 0.0291 | [0.0021, 0.0650] | 0.0239 | 9 | 0.2441 | 3,293 |
| NHL | F3 | points | 0.0032 | [0.0000, 0.0288] | 0.4765 | 9 | 0.2266 | 5,631 |
| NHL | F3 | sog | 0.0168 | [0.0000, 0.0426] | 0.1064 | 9 | 0.2436 | 4,520 |

Tau summary: 14 cells; CI lower > 0: 3 (NBA F1 pts, NBA F2 ast, NHL F2 sog); median tau 0.0099; max 0.0291. The estimated random-effect SD is tiny relative to residual SD (~0.45-0.50), and the test-season EB feature SD is 0.0000-0.0186.

## 5. Results — Brier/log-loss deltas vs market and vs DvP-only, proxy ROI
Deltas are model minus baseline (negative = better). CIs are 95% game-clustered and date-clustered bootstraps (1,000 draws).

### NBA main-line OOS (seasons 2024-25, 2025-26; pooled n=49,231)
| Window | Variant | n | Brier model | Brier market | dBrier vs mkt (game CI) | dBrier vs DvP (game CI / date CI) | dLogLoss vs DvP (game CI) | Proxy ROI post fee [game CI] |
|---|---|---|---|---|---|---|---|---|
| F1 | dvp_only | 25256 | 0.24459 | 0.24475 | -0.00016 [-0.00033, 0.00000] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | -0.0428 [-0.0550, -0.0316] |
| F1 | cluster_arch_shrunk | 25256 | 0.24461 | 0.24475 | -0.00015 [-0.00032, 0.00001] | 0.00001 [-0.00003, 0.00005] / [-0.00003, 0.00005] | 0.00003 [-0.00001, 0.00006] | -0.0428 [-0.0537, -0.0314] |
| F1 | cluster_arch_raw | 25256 | 0.24463 | 0.24475 | -0.00012 [-0.00031, 0.00005] | 0.00004 [-0.00004, 0.00011] / [-0.00004, 0.00011] | 0.00008 [-0.00007, 0.00024] | -0.0411 [-0.0531, -0.0292] |
| F1 | cluster_arch_placebo | 25256 | 0.24459 | 0.24475 | -0.00016 [-0.00032, 0.00000] | -0.00000 [-0.00001, 0.00001] / [-0.00001, 0.00001] | 0.00000 [-0.00000, 0.00001] | -0.0428 [-0.0548, -0.0319] |
| F2 | dvp_only | 23975 | 0.24507 | 0.24537 | -0.00030 [-0.00048, -0.00012] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | -0.0421 [-0.0541, -0.0299] |
| F2 | cluster_arch_shrunk | 23975 | 0.24506 | 0.24537 | -0.00031 [-0.00049, -0.00013] | -0.00001 [-0.00004, 0.00002] / [-0.00004, 0.00002] | -0.00002 [-0.00008, 0.00004] | -0.0434 [-0.0562, -0.0310] |
| F2 | cluster_arch_raw | 23975 | 0.24507 | 0.24537 | -0.00031 [-0.00049, -0.00011] | -0.00001 [-0.00006, 0.00004] / [-0.00006, 0.00004] | -0.00003 [-0.00017, 0.00011] | -0.0425 [-0.0544, -0.0293] |
| F2 | cluster_arch_placebo | 23975 | 0.24507 | 0.24537 | -0.00030 [-0.00047, -0.00012] | 0.00000 [-0.00002, 0.00001] / [-0.00002, 0.00001] | 0.00000 [-0.00003, 0.00002] | -0.0424 [-0.0551, -0.0308] |
| pooled | dvp_only | 49231 | 0.24483 | 0.24505 | -0.00023 [-0.00037, -0.00009] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | -0.0424 [-0.0500, -0.0345] |
| pooled | cluster_arch_shrunk | 49231 | 0.24483 | 0.24505 | -0.00023 [-0.00036, -0.00009] | 0.00000 [-0.00002, 0.00003] / [-0.00002, 0.00003] | 0.00000 [-0.00002, 0.00003] | -0.0431 [-0.0516, -0.0349] |
| pooled | cluster_arch_raw | 49231 | 0.24484 | 0.24505 | -0.00021 [-0.00035, -0.00007] | 0.00002 [-0.00003, 0.00007] / [-0.00003, 0.00006] | 0.00003 [-0.00009, 0.00015] | -0.0418 [-0.0509, -0.0338] |
| pooled | cluster_arch_placebo | 49231 | 0.24483 | 0.24505 | -0.00023 [-0.00036, -0.00009] | -0.00000 [-0.00001, 0.00001] / [-0.00001, 0.00001] | -0.00000 [-0.00002, 0.00001] | -0.0426 [-0.0508, -0.0337] |

### NHL main-line OOS (seasons 2024-25, 2025-26, 2026-27 YTD; pooled n=10,275)
| Window | Variant | n | Brier model | Brier market | dBrier vs mkt (game CI) | dBrier vs DvP (game CI / date CI) | dLogLoss vs DvP (game CI) | Proxy ROI post fee [game CI] |
|---|---|---|---|---|---|---|---|---|
| F1 | dvp_only | 3035 | 0.24476 | 0.24419 | 0.00057 [0.00011, 0.00103] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | -0.0737 [-0.1136, -0.0312] |
| F1 | cluster_arch_shrunk | 3035 | 0.24476 | 0.24419 | 0.00056 [0.00010, 0.00102] | -0.00000 [-0.00003, 0.00002] / [-0.00003, 0.00002] | -0.00001 [-0.00005, 0.00003] | -0.0749 [-0.1151, -0.0342] |
| F1 | cluster_arch_raw | 3035 | 0.24474 | 0.24419 | 0.00054 [0.00007, 0.00101] | -0.00002 [-0.00020, 0.00016] / [-0.00019, 0.00016] | -0.00005 [-0.00042, 0.00032] | -0.0761 [-0.1140, -0.0347] |
| F1 | cluster_arch_placebo | 3035 | 0.24473 | 0.24419 | 0.00054 [0.00008, 0.00100] | -0.00003 [-0.00005, -0.00001] / [-0.00005, -0.00001] | -0.00006 [-0.00009, -0.00002] | -0.0737 [-0.1157, -0.0334] |
| F2 | dvp_only | 3093 | 0.24013 | 0.24093 | -0.00081 [-0.00126, -0.00036] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | -0.0342 [-0.0710, 0.0013] |
| F2 | cluster_arch_shrunk | 3093 | 0.24011 | 0.24093 | -0.00082 [-0.00128, -0.00036] | -0.00002 [-0.00006, 0.00003] / [-0.00006, 0.00003] | -0.00004 [-0.00012, 0.00005] | -0.0332 [-0.0732, 0.0068] |
| F2 | cluster_arch_raw | 3093 | 0.24009 | 0.24093 | -0.00085 [-0.00131, -0.00038] | -0.00004 [-0.00015, 0.00007] / [-0.00014, 0.00006] | -0.00009 [-0.00033, 0.00015] | -0.0332 [-0.0688, 0.0041] |
| F2 | cluster_arch_placebo | 3093 | 0.24013 | 0.24093 | -0.00081 [-0.00126, -0.00036] | 0.00000 [-0.00001, 0.00001] / [-0.00001, 0.00001] | 0.00000 [-0.00002, 0.00003] | -0.0343 [-0.0705, -0.0005] |
| F3 | dvp_only | 4147 | 0.23291 | 0.23283 | 0.00007 [-0.00017, 0.00032] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | -0.0712 [-0.1000, -0.0441] |
| F3 | cluster_arch_shrunk | 4147 | 0.23291 | 0.23283 | 0.00007 [-0.00017, 0.00032] | 0.00000 [-0.00000, 0.00000] / [-0.00000, 0.00000] | 0.00000 [-0.00000, 0.00000] | -0.0712 [-0.0989, -0.0431] |
| F3 | cluster_arch_raw | 4147 | 0.23294 | 0.23283 | 0.00011 [-0.00014, 0.00036] | 0.00003 [-0.00003, 0.00009] / [-0.00003, 0.00009] | 0.00006 [-0.00006, 0.00019] | -0.0712 [-0.0994, -0.0422] |
| F3 | cluster_arch_placebo | 4147 | 0.23291 | 0.23283 | 0.00007 [-0.00017, 0.00032] | 0.00000 [-0.00000, 0.00000] / [-0.00000, 0.00000] | 0.00000 [-0.00000, 0.00000] | -0.0712 [-0.0998, -0.0419] |
| pooled | dvp_only | 10275 | 0.23858 | 0.23863 | -0.00005 [-0.00019, 0.00011] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | -0.0611 [-0.0832, -0.0400] |
| pooled | cluster_arch_shrunk | 10275 | 0.23858 | 0.23863 | -0.00005 [-0.00019, 0.00009] | -0.00001 [-0.00002, 0.00001] / [-0.00002, 0.00001] | -0.00001 [-0.00004, 0.00002] | -0.0611 [-0.0811, -0.0411] |
| pooled | cluster_arch_raw | 10275 | 0.23858 | 0.23863 | -0.00005 [-0.00020, 0.00010] | -0.00001 [-0.00008, 0.00005] / [-0.00007, 0.00005] | -0.00001 [-0.00015, 0.00012] | -0.0614 [-0.0835, -0.0407] |
| pooled | cluster_arch_placebo | 10275 | 0.23858 | 0.23863 | -0.00005 [-0.00019, 0.00010] | -0.00001 [-0.00001, 0.00000] / [-0.00001, 0.00000] | -0.00002 [-0.00003, 0.00000] | -0.0611 [-0.0792, -0.0400] |

### Frozen evaluator headline pooled numbers (canonical `frozen_evaluator.py eval`)
- NBA pooled cluster_arch_shrunk: n=49,231, Brier 0.244828 vs market 0.245054, Brier skill vs market +0.000923, log-loss 0.682616 vs 0.683086, ROI post fee -0.069623 (pre-fee -0.031881), cluster bootstrap 95% CI [-0.078555, -0.061129].
- NBA pooled dvp_only: n=49,231, Brier skill +0.000927, ROI post fee -0.069623.
- NHL pooled cluster_arch_shrunk: n=10,275, Brier 0.238576 vs market 0.238629, Brier skill vs market +0.000219, log-loss 0.669513 vs 0.669663, ROI post fee -0.081644 (pre-fee -0.043131), cluster bootstrap 95% CI [-0.106839, -0.055801].
- NHL pooled dvp_only: n=10,275, Brier skill +0.000192, ROI post fee -0.081644.

## 6. Dec 2026 forward sanity check (zero-refit, real Kalshi asks)
### NBA
- Mapping: 7,280 rows loaded, 7,160 prop-market rows; mapped 5,242 (coverage 0.732) by player last-team history and gid-inferred opponent (2026-27 NBA opponent style inferred from last available 2025-26 team profile; forward rows lack opponent DvP so dvp_stat set neutral 1.0). Dates 2026-12-01..2026-12-16.
| Slice | n | Brier model | Brier market | dBrier vs mkt (game / date CI) | Real-ask ROI post fee [game / date CI] |
|---|---|---|---|---|---|
| cluster_arch_shrunk (one-sided model edge, bets n=3,343) | 5,242 | 0.139201 | 0.139021 | +0.000180 [-0.000120, 0.000472] / [-0.000050, 0.000415] | -3.26% [-5.15%, -1.27%] / [-4.67%, -1.15%] |

### NHL points
- Mapping: 779 points rows loaded, mapped 682 (coverage 0.950) by date + name match to 2026-27 `fs_nhl_dataset.parquet`. Dates 2026-10-28..2026-12-08.
| Slice | n | Brier model | Brier market | dBrier vs mkt (game / date CI) | Real-ask ROI post fee [game / date CI] |
|---|---|---|---|---|---|
| cluster_arch_shrunk (one-sided model edge, bets n=636) | 682 | 0.123398 | 0.123549 | -0.000151 [-0.001383, 0.001012] / [-0.001265, 0.001304] | +0.19% [-3.82%, +4.18%] / [-4.06%, +2.98%] |

Frozen evaluator on forward headline slices: NBA n=5,242 Brier skill -0.001298 (worse than market), ROI post fee -0.015397 cluster CI [-0.049969, +0.019051]; NHL n=682 Brier skill +0.001222, ROI post fee -0.125707 cluster CI [-0.294026, +0.052494]. Forward real-ask ROI does not meet the EDGE gate in either sport.

## 7. Multiplicity
- Total hypothesis tests in study table: 158 (all tau LRT, calibration deltas, proxy ROI, forward checks; includes baselines and discarded variants). BH significant <=0.05: 29; Holm significant <=0.05: 22. The BH/Holm survivors are almost entirely negative proxy ROI tests (expected sign), the negative NBA forward ROI, and small tau/placebo calibration cells; none is a positive cluster-x-archetype OOS gain.
- Frozen evaluator variants tried: 30 (NBA F1/F2/pooled + NHL F1/F2/F3/pooled x 4 variants + 2 forward headline variants), all logged in `experiment_log.jsonl`.
- Blind recompute on headline NBA pooled slice: PROMOTE_OK (rc=0); NHL pooled slice: PROMOTE_OK (rc=0). Claims JSON `fbq065_opponent_style_cluster_x_archetype_headline_claims.json`.

## 8. Verdict
**NO EDGE** — cluster x archetype EB residuals have near-zero tau and add no OOS calibration or ROI gain over DvP-only/market; historical proxy ROI is negative; forward real-ask ROI is negative for NBA and CI-crosses-zero for NHL.

- Why it missed: tau estimates per cell are tiny (median 0.0099, max 0.0291) relative to residual SD ~0.45-0.50, so EB shrinkage collapses cluster x archetype effects to near zero and the market-offset logistic gains ~0.00000-0.00002 Brier on pooled OOS. Team-style clustering and player-archetype pooling increased cell n but the cell-level residual variance is still not distinguishable from noise; proxy prices plus Kalshi fees move all historical ROI negative, and the real-ask forward check gives no positive executable edge.
- Next hypothesis: instead of preseason opponent-style clusters, test within-season rolling opponent scheme features (last-10-game opponent DvP/pace/shot-suppression shifts) interacted with player archetype, evaluated on the same real-ask forward panel; or shift to player-level line-movement / market-disagreement signals rather than team-style grouping.

## 9. Limitations
- NBA 2026-27 main-line history is absent from the verified inputs, so primary NBA folds are F1/F2 only; the NBA forward check maps opponent clusters from 2025-26 team profiles and sets unknown opponent DvP neutral, which adds mapping noise.
- NHL contract panel covers main lines points/sog only; 2026-27 contract rows end 2026-10-20, and the forward panel has only points (no shots market).
- Cluster labels are refit per train fold and mapped via train-fit centroids; roster turnover and mid-season style changes are not modeled inside a season.
- Historical NBA/NHL prices are book-implied proxies, not executable asks; only Dec 2026 forward uses real kalshi_ask. Adjusted 95% CIs use 1,000 game- and date-clustered bootstrap draws.
- Same-game outcomes are never features; prior-season/prior-game features only.

## 10. Five-line summary
1. OOS metric: NBA main-line pooled cluster_arch_shrunk vs DvP-only dBrier 0.00000 (game CI [-0.00002, 0.00003]) and vs market -0.00023; NHL pooled cluster_arch_shrunk vs DvP-only dBrier -0.00001 (game CI [-0.00002, 0.00001]) and vs market -0.00005; n_NBA=49,231, n_NHL=10,275.
2. 95% CI: NBA pooled Brier skill vs market +0.000923 (frozen evaluator), NHL +0.000219; proxy ROI post fee NBA -4.31% (game CI [-5.16%, -3.49%]), NHL -6.11% (game CI [-8.11%, -4.11%]); forward real-ask NBA -3.26% (game CI [-5.15%, -1.27%]), NHL +0.19% (game CI [-3.82%, +4.18%]).
3. Mechanism: REML tau per cluster x archetype cell is tiny (median 0.0099, max 0.0291) relative to residual SD ~0.45-0.50, so EB shrinks cell effects to ~0 and OOS calibration does not beat DvP-only or market; 158 tests, BH 29 / Holm 22 with none a positive cluster-x-archetype OOS gain.
4. Verdict: NO EDGE — forward real-ask ROI gate not met, historical proxy ROI cannot earn EDGE, blind_recompute PROMOTE_OK on both headline slices; Why it missed: cell residual heterogeneity is noise, not persistent matchup signal. Next hypothesis: within-season rolling opponent scheme x archetype on real asks.
5. Artifacts: `fbq065_opponent_style_cluster_x_archetype.md`, `.json`, `.py`, `fbq065_opponent_style_cluster_x_archetype_preds.csv`, `fbq065_opponent_style_cluster_x_archetype_headline_claims.json`, `fbq065_work/variants/nba_pooled_cluster_arch_shrunk_eval.json`, `fbq065_work/variants/nhl_pooled_cluster_arch_shrunk_eval.json`.
