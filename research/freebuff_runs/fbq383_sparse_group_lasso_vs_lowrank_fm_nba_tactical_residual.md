# FBQ-383: Variance-Reduced Sparse Tactical Interactions over Closing Market Logit (NBA)

**Verdict: NO EDGE** (headline model M4).

## Hypothesis and design
- Parent FBQ-365: dense rank-2 residual bilinear FM on 5D player shot-profile x 6D opponent defensive-scheme vectors. F1 (train 2023-24 -> test 2024-25) worsened B1 Brier by +0.000732 (p=0.002); F2 (train 2023-24..2024-25 -> test 2025-26) was flat (+0.000044, CI crosses 0). Classic high-variance overfit.
- This study keeps the same strictly causal panel and offset `logit(B1)`, but restricts to 10 pre-registered basketball-mechanistic interaction terms and benchmarks 4 variance-reduced families:
  - **M1** ElasticNet / L1-sparse residual logistic (alpha/l1_ratio selected by inner chronological CV strictly inside train).
  - **M2** Rank-1 Empirical-Bayes shrunk bilinear interaction (factorized over the 10 mechanistic pairs; MacKay evidence updates for L2 shrinkage).
  - **M3** Monotonic-constrained LightGBM (depth<=3, strong L2, `init_score=offset`, pre-registered monotone signs).
  - **M4** Temperature + binary Venn-Abers calibrated ensemble of M1-M3 (calibration fit on inner chronological OOF predictions only).

### Top 10 interaction terms
| term | player dim | defense dim | monotone sign (over tendency) |
|---|---|---|---:|
| p_3pa_x_d_3pa_allowed | p_3pa | d_3pa_allowed | +1 |
| p_rim2_x_d_rim_blk | p_rim2 | d_rim_blk | -1 |
| p_astfgm_x_d_ast_per_fgm | p_astfgm | d_ast_per_fgm | +1 |
| p_fta_x_d_foul_rate | p_fta | d_foul_rate | +1 |
| p_usage_x_d_center_avail | p_usage | d_center_avail | -1 |
| p_3pa_x_d_ast_per_fgm | p_3pa | d_ast_per_fgm | +1 |
| p_rim2_x_d_center_avail | p_rim2 | d_center_avail | -1 |
| p_fta_x_d_rim_blk | p_fta | d_rim_blk | +1 |
| p_usage_x_d_pace | p_usage | d_pace | +1 |
| p_usage_x_d_garbage_share | p_usage | d_garbage_share | -1 |

## Data, coverage and causality
- Panel: `fbq206_matchup_panel.parquet`, 73146 oriented main-line prop legs; seasons {'2023-24': 24582, '2024-25': 25016, '2025-26': 23548}; Nov 28-29 excluded; zero gid overlap and train date < test date asserted in every fold.
- Player shot-profile source: `data/nba_factors/player_features.pkl` (82595 played player-games combined with 2026-27 box logs; 2026-27 dates ['2026-11-19', '2026-12-23']).
- Opponent defensive-scheme source: `data/nba_factors/team_games.pkl` (7709 team-game rows) plus `data/nba_factors/pbp_team.pkl` (7408 rows; 3651 gid overlap), giving causal garbage-time share `d_garbage_share` for 2023-24..2025-26 (2026-27 F3 median-imputed).
- Historical profile non-null rates: {"p_rim2": 0.9777294725617258, "p_3pa": 0.9777294725617258, "p_fta": 0.9777294725617258, "p_astfgm": 0.9768134962950811, "p_usage": 0.9778798567249064, "d_rim_blk": 0.9735050447051103, "d_3pa_allowed": 0.9735050447051103, "d_ast_per_fgm": 0.9735050447051103, "d_foul_rate": 0.9735050447051103, "d_pace": 0.9735050447051103, "d_center_avail": 0.9898012194788505, "d_garbage_share": 0.9735050447051103}.
- `data/nba_factors/summary_slim/` covers 2025-26 (plus 2 games 2026-27) only; used as shot-type proxy validation, not as causal F1/F2 training input. Files=1237, 2025-26 files=1235, matched team-games=2424, corr(play 3PA rate, box 3PA rate)=0.9287, mean abs diff=0.0255, mean rim attempt rate=0.3257.
- Strict causality: every player profile value for a prop at date d uses only that player's games dated strictly before d (shift-1 rolling 20-game window, minimum 3 games; `merge_asof` with `allow_exact_matches=False`). Every team scheme value uses only that defense's games dated strictly before d (shift-1 rolling 15-game window, minimum 5 games).

## OOS Brier and log-loss (walk-forward)
Pooled metrics (B1 = closing no-vig market side probability):

| fold | n | B1 Brier | M1 | M2 | M3 | M4 | B1 LogLoss | M1 | M2 | M3 | M4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | 25016 | 0.244765 | 0.244950 | 0.244847 | 0.245540 | 0.245387 | 0.682445 | 0.682802 | 0.682597 | 0.684012 | 0.683784 |
| F2 | 23548 | 0.245381 | 0.245382 | 0.245382 | 0.245809 | 0.245399 | 0.683807 | 0.683804 | 0.683804 | 0.684691 | 0.683839 |

Pooled model-minus-B1 contrasts (negative = model better; B=2000 cluster bootstrap; BH q over the 40-test pre-registered gate family):

| fold | model | metric | cluster | estimate | 95% CI | p (2-sided) | BH q | Holm p |
|---|---|---|---|---:|---|---:|---:|---:|
| F1 | M1 | brier | gid | +0.000185 | [+0.000050, +0.000317] | 0.0100 | 0.2799 | 0.0308 |
| F1 | M1 | brier | date | +0.000185 | [+0.000050, +0.000328] | 0.0160 | 0.4318 | 0.0453 |
| F1 | M1 | log_loss | gid | +0.000357 | [+0.000050, +0.000642] | 0.0300 | 0.7496 | 0.0750 |
| F1 | M1 | log_loss | date | +0.000357 | [+0.000062, +0.000654] | 0.0170 | 0.4418 | 0.0453 |
| F1 | M2 | brier | gid | +0.000082 | [-0.000034, +0.000194] | 0.1579 | 1.0000 | 0.3325 |
| F1 | M2 | brier | date | +0.000082 | [-0.000033, +0.000200] | 0.1749 | 1.0000 | 0.3498 |
| F1 | M2 | log_loss | gid | +0.000152 | [-0.000084, +0.000394] | 0.1899 | 1.0000 | 0.3507 |
| F1 | M2 | log_loss | date | +0.000152 | [-0.000074, +0.000378] | 0.1929 | 1.0000 | 0.3507 |
| F1 | M3 | brier | gid | +0.000775 | [+0.000421, +0.001132] | 0.0010 | 0.0400 | 0.0050 |
| F1 | M3 | brier | date | +0.000775 | [+0.000383, +0.001135] | 0.0010 | 0.0400 | 0.0050 |
| F1 | M3 | log_loss | gid | +0.001567 | [+0.000844, +0.002321] | 0.0010 | 0.0400 | 0.0050 |
| F1 | M3 | log_loss | date | +0.001567 | [+0.000781, +0.002299] | 0.0010 | 0.0400 | 0.0050 |
| F1 | M4 | brier | gid | +0.000621 | [+0.000372, +0.000880] | 0.0010 | 0.0400 | 0.0050 |
| F1 | M4 | brier | date | +0.000621 | [+0.000333, +0.000901] | 0.0010 | 0.0400 | 0.0050 |
| F1 | M4 | log_loss | gid | +0.001339 | [+0.000793, +0.001881] | 0.0010 | 0.0400 | 0.0050 |
| F1 | M4 | log_loss | date | +0.001339 | [+0.000736, +0.001933] | 0.0010 | 0.0400 | 0.0050 |
| F2 | M1 | brier | gid | +0.000000 | [-0.000069, +0.000065] | 0.9805 | 1.0000 | 1.0000 |
| F2 | M1 | brier | date | +0.000000 | [-0.000062, +0.000064] | 0.9605 | 1.0000 | 1.0000 |
| F2 | M1 | log_loss | gid | -0.000003 | [-0.000143, +0.000136] | 0.9875 | 1.0000 | 1.0000 |
| F2 | M1 | log_loss | date | -0.000003 | [-0.000137, +0.000135] | 0.9845 | 1.0000 | 1.0000 |
| F2 | M2 | brier | gid | +0.000000 | [-0.000070, +0.000069] | 0.9655 | 1.0000 | 1.0000 |
| F2 | M2 | brier | date | +0.000000 | [-0.000066, +0.000067] | 0.9775 | 1.0000 | 1.0000 |
| F2 | M2 | log_loss | gid | -0.000003 | [-0.000141, +0.000140] | 0.9635 | 1.0000 | 1.0000 |
| F2 | M2 | log_loss | date | -0.000003 | [-0.000141, +0.000125] | 0.9785 | 1.0000 | 1.0000 |
| F2 | M3 | brier | gid | +0.000428 | [+0.000143, +0.000713] | 0.0030 | 0.0930 | 0.0120 |
| F2 | M3 | brier | date | +0.000428 | [+0.000146, +0.000721] | 0.0020 | 0.0640 | 0.0089 |
| F2 | M3 | log_loss | gid | +0.000884 | [+0.000331, +0.001478] | 0.0040 | 0.1199 | 0.0133 |
| F2 | M3 | log_loss | date | +0.000884 | [+0.000302, +0.001504] | 0.0040 | 0.1199 | 0.0133 |
| F2 | M4 | brier | gid | +0.000017 | [-0.000211, +0.000249] | 0.8796 | 1.0000 | 1.0000 |
| F2 | M4 | brier | date | +0.000017 | [-0.000222, +0.000252] | 0.9075 | 1.0000 | 1.0000 |
| F2 | M4 | log_loss | gid | +0.000032 | [-0.000455, +0.000510] | 0.8886 | 1.0000 | 1.0000 |
| F2 | M4 | log_loss | date | +0.000032 | [-0.000491, +0.000527] | 0.8766 | 1.0000 | 1.0000 |

Per-stat pooled-direction summary (exploratory; see JSON for all cells and separate exploratory BH/Holm):

| fold | stat | model | dBrier (gid) | 95% CI gid | BH q exploratory | dLogLoss (gid) | 95% CI gid |
|---|---|---|---:|---|---:|---:|---|---|
| F1 | pts | M1 | -0.000038 | [-0.000124, +0.000045] | 1.0000 | -0.000076 | [-0.000252, +0.000100] |
| F1 | pts | M2 | -0.000038 | [-0.000122, +0.000048] | 1.0000 | -0.000076 | [-0.000256, +0.000098] |
| F1 | pts | M3 | +0.000415 | [-0.000169, +0.001005] | 1.0000 | +0.000834 | [-0.000307, +0.002037] |
| F1 | pts | M4 | +0.000224 | [-0.000004, +0.000453] | 1.0000 | +0.000459 | [-0.000013, +0.000952] |
| F1 | reb | M1 | +0.000417 | [+0.000165, +0.000674] | 0.1279 | +0.000837 | [+0.000344, +0.001358] |
| F1 | reb | M2 | +0.000174 | [-0.000029, +0.000382] | 1.0000 | +0.000346 | [-0.000072, +0.000769] |
| F1 | reb | M3 | +0.001148 | [+0.000513, +0.001767] | 0.1279 | +0.002307 | [+0.001117, +0.003586] |
| F1 | reb | M4 | +0.000901 | [+0.000216, +0.001547] | 0.7766 | +0.001825 | [+0.000553, +0.003148] |
| F1 | ast | M1 | +0.000178 | [-0.000140, +0.000509] | 1.0000 | +0.000351 | [-0.000273, +0.001016] |
| F1 | ast | M2 | +0.000016 | [-0.000094, +0.000129] | 1.0000 | +0.000031 | [-0.000194, +0.000258] |
| F1 | ast | M3 | +0.001224 | [+0.000618, +0.001875] | 0.1279 | +0.002506 | [+0.001225, +0.003760] |
| F1 | ast | M4 | +0.001100 | [+0.000566, +0.001653] | 0.1279 | +0.002266 | [+0.001174, +0.003330] |
| F1 | tpm | M1 | +0.000183 | [-0.000221, +0.000604] | 1.0000 | +0.000319 | [-0.000513, +0.001188] |
| F1 | tpm | M2 | +0.000183 | [-0.000208, +0.000585] | 1.0000 | +0.000319 | [-0.000508, +0.001158] |
| F1 | tpm | M3 | +0.000289 | [-0.000488, +0.001045] | 1.0000 | +0.000570 | [-0.000998, +0.002116] |
| F1 | tpm | M4 | +0.000247 | [-0.000310, +0.000767] | 1.0000 | +0.000796 | [-0.000569, +0.002151] |
| F2 | pts | M1 | -0.000024 | [-0.000158, +0.000107] | 1.0000 | -0.000047 | [-0.000322, +0.000223] |
| F2 | pts | M2 | -0.000024 | [-0.000155, +0.000113] | 1.0000 | -0.000047 | [-0.000317, +0.000220] |
| F2 | pts | M3 | -0.000005 | [-0.000503, +0.000467] | 1.0000 | -0.000005 | [-0.000973, +0.000961] |
| F2 | pts | M4 | +0.000030 | [-0.000226, +0.000275] | 1.0000 | +0.000057 | [-0.000454, +0.000564] |
| F2 | reb | M1 | -0.000018 | [-0.000089, +0.000053] | 1.0000 | -0.000037 | [-0.000187, +0.000110] |
| F2 | reb | M2 | -0.000018 | [-0.000090, +0.000055] | 1.0000 | -0.000037 | [-0.000182, +0.000104] |
| F2 | reb | M3 | +0.000465 | [+0.000023, +0.000948] | 1.0000 | +0.000939 | [-0.000015, +0.001848] |
| F2 | reb | M4 | +0.000076 | [-0.000575, +0.000744] | 1.0000 | +0.000189 | [-0.001237, +0.001493] |
| F2 | ast | M1 | -0.000037 | [-0.000107, +0.000033] | 1.0000 | -0.000075 | [-0.000217, +0.000060] |
| F2 | ast | M2 | -0.000037 | [-0.000104, +0.000032] | 1.0000 | -0.000075 | [-0.000215, +0.000071] |
| F2 | ast | M3 | +0.000462 | [+0.000041, +0.000872] | 1.0000 | +0.000945 | [+0.000039, +0.001836] |
| F2 | ast | M4 | +0.000115 | [-0.000219, +0.000479] | 1.0000 | +0.000245 | [-0.000481, +0.001000] |
| F2 | tpm | M1 | +0.000086 | [-0.000144, +0.000305] | 1.0000 | +0.000159 | [-0.000326, +0.000675] |
| F2 | tpm | M2 | +0.000086 | [-0.000154, +0.000309] | 1.0000 | +0.000159 | [-0.000308, +0.000641] |
| F2 | tpm | M3 | +0.000847 | [+0.000174, +0.001511] | 1.0000 | +0.001780 | [+0.000418, +0.003303] |
| F2 | tpm | M4 | -0.000162 | [-0.000592, +0.000273] | 1.0000 | -0.000393 | [-0.001412, +0.000603] |

### Gate checks per model
- **M1 DEPLOYABLE_FIX=False**; F1 all_ok=False; F2 all_ok=False
- **M2 DEPLOYABLE_FIX=False**; F1 all_ok=False; F2 all_ok=False
- **M3 DEPLOYABLE_FIX=False**; F1 all_ok=False; F2 all_ok=False
- **M4 DEPLOYABLE_FIX=False**; F1 all_ok=False; F2 all_ok=False

## Historical proxy-ask ROI (sportsbook ask + exact Kalshi taker fee)
Pooled legs selected when `p_model > ask + fee`; historical asks are sportsbook best-price implied probabilities, not executable Kalshi quotes.

| fold | model | n selected | ROI post-fee | date 95% CI | gid 95% CI |
|---|---|---:|---:|---|---|
| F1 | M1 | 418 | -1.98% | [-10.72%, +7.01%] | [-10.35%, +6.33%] |
| F1 | M2 | 285 | -1.94% | [-12.46%, +7.78%] | [-12.94%, +8.40%] |
| F1 | M3 | 2486 | -3.86% | [-7.55%, -0.51%] | [-7.23%, -0.58%] |
| F1 | M4 | 949 | -5.34% | [-10.60%, +0.13%] | [-10.53%, -0.49%] |
| F2 | M1 | 166 | -0.98% | [-18.24%, +14.19%] | [-15.21%, +13.33%] |
| F2 | M2 | 166 | -0.98% | [-17.73%, +14.83%] | [-17.46%, +14.15%] |
| F2 | M3 | 1233 | -7.53% | [-13.19%, -2.41%] | [-12.80%, -2.32%] |
| F2 | M4 | 1114 | -4.32% | [-9.39%, +0.93%] | [-8.97%, +0.21%] |

## Zero-refit Dec-2026 real Kalshi ceil-fee ask check
- Primary panel: `data/real_kalshi_combos.jsonl` Dec-2026 NBA single-stat legs, deduplicated by ticker, settled from `data/raw/nba_box` (slate date or slate+1 box file, team match), DNP excluded, live excluded, `ask - bid <= 0.05`, exact fee `ceil(0.07 * ask * (1-ask) * 100)/100`.
- Funnel: 778 unique Dec-2026 NBA stat legs -> 577 settled liquid legs; by stat {'reb': 175, 'pts': 147, 'tpm': 141, 'ast': 114}; dates {'2026-12-17': 7, '2026-12-18': 214, '2026-12-21': 308, '2026-12-22': 48}.
- Calibration: mean ask 0.882860, hit rate 0.885615; profile coverage {"p_rim2": 1.0, "p_3pa": 1.0, "p_fta": 1.0, "p_astfgm": 1.0, "p_usage": 1.0, "d_rim_blk": 1.0, "d_3pa_allowed": 1.0, "d_ast_per_fgm": 1.0, "d_foul_rate": 1.0, "d_pace": 1.0, "d_center_avail": 1.0, "d_garbage_share": 0.4090121317157712}.

| model | Brier model | Brier ask | LogLoss model | LogLoss ask | n selected | ROI selected | date 95% CI | gid 95% CI | all-liquid ROI |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|
| M1 | 0.099062 | 0.099105 | 0.346635 | 0.347211 | 0 | None | None | None | -0.009556 |
| M2 | 0.099046 | 0.099105 | 0.346581 | 0.347211 | 0 | None | None | None | -0.009556 |
| M3 | 0.098837 | 0.099105 | 0.345412 | 0.347211 | 7 | -0.158249 | [-100.00%, +14.94%] | [-65.75%, +14.94%] | -0.009556 |
| M4 | 0.098469 | 0.099105 | 0.342671 | 0.347211 | 170 | 0.023138 | [-0.43%, +6.57%] | [-1.65%, +7.03%] | -0.009556 |

- Supplemental `fs_parlay_forward_legs.parquet` NBA Dec-2026 kalshi_ask panel: n=7157, mean ask=0.832940, hit rate=0.819897; by model ROI: M1: sel=0, ROI=None; M2: sel=0, ROI=None; M3: sel=564, ROI=-0.004889; M4: sel=2759, ROI=-0.042518.

## Gate assessment
- **DEPLOYABLE FIX: FAIL.** Models passing both F1 and F2 Brier AND log-loss gates (95% CI < 0, BH q <= 0.05): none.
- **EDGE: FAIL.** Models passing DEPLOYABLE FIX plus positive post-fee F1/F2 ROI (clustered CI > 0) and non-negative Dec-2026 primary ROI: none.
- Verdict: **NO EDGE**.

## Why it missed / next hypothesis
- Variance reduction removes the dense-bilinear overfit direction, but the 10 box-proxy interactions carry little incremental information beyond the closing market B1 after strict causal construction. A deployable fix requires a genuinely negative OOS Brier and log-loss contrast in both F1 and F2 with BH q <= 0.05; the calibrated ensemble and sparse families show the direction and magnitude in the tables above.
- Next hypothesis: use true tracking/shot-zone data (corner-3 share, rim FG% allowed, drop-coverage labels) instead of box proxies, or test hierarchical partial pooling across stats/positions with a pre-registered interaction prior. Revisit only if a new, causally available defensive-coverage signal is found.

## Verified artifacts
- Script: `fbq383_sparse_group_lasso_vs_lowrank_fm_nba_tactical_residual.py`
- Metrics JSON: `fbq383_sparse_group_lasso_vs_lowrank_fm_nba_tactical_residual.json`
- Compact frozen-evaluator and blind-recompute JSONs: `fbq383_work/fbq383_sparse_group_lasso_vs_lowrank_fm_nba_tactical_residual_F{1,2}_{frozen_eval,blind}.json` (headline model M4; raw prediction dumps deleted after evaluation unless a certified EDGE winner).
- F1: frozen_eval_rc=0, blind_rc=0, blind_result=PROMOTE_OK.
- F2: frozen_eval_rc=0, blind_rc=0, blind_result=PROMOTE_OK.
- No bets, no live APIs, no SQLite writes (no SQLite opened), no secrets, no git push.
