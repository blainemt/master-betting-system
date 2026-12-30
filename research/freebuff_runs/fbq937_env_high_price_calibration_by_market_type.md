# FBQ-937 — realized-minus-ask at 85-97¢ by market type and sport

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) · confidence: medium · frozen train type: **player_prop**

## 0. Strongest counterargument first

All market types at 85-97¢ are near fair once the 1¢ exact taker fee and the bid-ask spread are charged: hit-minus-ask gaps are within roughly ±2pp, smaller than fee+spread drag, so no type earns a fee-adjusted ROI. Moneyline YES in this band is also structurally rare in NBA/NHL/NFL (only a handful of legs), so the moneyline comparison is mostly NCAAB plus pooled legs. The hypothesis (props underpriced vs ML/totals by more than fee) fails on the frozen test cell unless the gate table below says otherwise.

## 1. Data, split, guardrails

- Latest-pregame panel from quote_time_log: 143,324 ticker-side rows, 25 ET dates 2026-12-03..2026-12-27, CUT<= 2026-12-27; results.jsonl joined sides=67,455 (F3 15d/23k gate=True).
- Outcomes: results>box/games; agreement res-vs-box {'n': 35161, 'agree': 0.9996587127783624}, res-vs-gamesML {'n': 0, 'agree': None}, res-vs-gamesTot {'n': 0, 'agree': None}. Coverage by sport×type in JSON.
- Primary YES band universe: train n=1873 (8 ET dates), test n=3923 (16 ET dates), game overlap=0, Nov28-29 rows=0. Spread<=0.05, DNP excluded (box minutes>0 / results-settled only). translated_main_fair ROI rows used=0; no maker claim, no SQLite, no bets/APIs.
- Train pooled-type freeze (fee ROI): player_prop n=664 ROI=-0.00019863603257631388 hit-ask=0.9819277108433734pp; moneyline n=47 ROI=-0.06998372471518254 hit-ask=-5.404255319148935pp; total n=1162 ROI=-0.03736624899628392 hit-ask=-2.444061962134252pp → frozen **player_prop**.

## 2. Test cells, hit-minus-ask and fee ROI (real asks, YES 85-97¢)

| Cell | n | dates | hit | mean ask | hit-ask pp [date CI] | ROI fee | ROI date CI | ROI game CI | placebo ROI | diff [date CI] |
|---|---:|---:|---:|---:|---|---:|---|---|---:|---|
| type=player_prop|band85-97 | 2045 | 13 | +0.897 | +0.903 | -0.56pp [-1.84,+0.81] | -1.71% | [-3.16,-0.15] | [-3.39,-0.28] | -1.45% | -0.10% [-2.50,+2.88] |
| type=moneyline|band85-97 | 78 | 10 | +0.936 | +0.917 | +1.92pp [-3.02,+6.00] | +1.00% | [-4.81,+5.51] | [-5.10,+6.57] | -1.77% | +2.77% [-4.25,+8.90] |
| type=total|band85-97 | 1800 | 15 | +0.907 | +0.913 | -0.59pp [-3.61,+2.72] | -1.73% | [-4.68,+2.11] | [-4.56,+0.72] | -1.69% | -0.12% [-3.76,+4.06] |
| all_types|band85-97 | 3923 | 16 | +0.902 | +0.908 | -0.53pp [-2.19,+1.18] | -1.66% | [-3.34,+0.19] | [-3.21,-0.24] | n/a | n/a n/a |
| type=player_prop|sport=NBA|band85-97 | 2045 | 13 | +0.897 | +0.903 | -0.56pp [-1.84,+0.81] | -1.71% | [-3.16,-0.15] | [-3.39,-0.28] | -2.13% | -0.75% [-3.81,+1.94] |
| type=moneyline|sport=NBA|band85-97 | 2 | 1 | +1.000 | +0.880 | +12.00pp [+12.00,+12.00] | +12.36% | [+12.36,+12.36] | [+11.11,+13.64] | n/a | n/a n/a |
| type=moneyline|sport=NFL|band85-97 | 2 | 2 | +1.000 | +0.890 | +11.00pp [+7.00,+15.00] | +11.11% | [+6.38,+16.28] | [+6.38,+16.28] | n/a | n/a n/a |
| type=moneyline|sport=NCAAB|band85-97 | 74 | 10 | +0.932 | +0.918 | +1.41pp [-4.07,+5.86] | +0.44% | [-6.27,+5.34] | [-5.91,+5.89] | +1.89% | -1.46% [-10.69,+4.71] |
| type=total|sport=NBA|band85-97 | 576 | 13 | +0.905 | +0.915 | -1.02pp [-7.85,+4.35] | -2.18% | [-9.47,+4.04] | [-8.66,+3.69] | -2.56% | +0.37% [-7.31,+6.82] |
| type=total|sport=NHL|band85-97 | 115 | 12 | +0.887 | +0.898 | -1.06pp [-6.53,+5.79] | -2.27% | [-8.86,+4.71] | [-10.82,+4.53] | n/a | n/a n/a |
| type=total|sport=NFL|band85-97 | 78 | 8 | +0.974 | +0.920 | +5.44pp [+1.57,+8.20] | +4.77% | [+0.28,+7.68] | [+0.52,+7.74] | +11.11% | -54.29% [-106.38,+0.00] |
| type=total|sport=NCAAB|band85-97 | 1031 | 11 | +0.905 | +0.913 | -0.76pp [-2.97,+3.49] | -1.91% | [-4.56,+3.14] | [-5.12,+1.10] | +0.44% | -0.24% [-6.95,+9.38] |
| type=player_prop|band85-90 | 850 | 13 | +0.864 | +0.870 | -0.66pp [-2.64,+1.09] | -1.89% | [-3.98,-0.03] | [-4.81,+0.73] | -1.44% | -1.27% [-4.37,+1.14] |
| type=player_prop|band90-95 | 931 | 13 | +0.915 | +0.918 | -0.24pp [-2.20,+1.98] | -1.33% | [-3.42,+1.12] | [-3.66,+0.91] | -1.20% | -0.25% [-3.30,+2.69] |
| type=player_prop|band95-97 | 264 | 13 | +0.943 | +0.957 | -1.40pp [-4.54,+1.87] | -2.48% | [-5.54,+1.00] | [-5.22,+0.07] | -2.52% | +0.04% [-3.24,+4.44] |
| type=moneyline|band85-90 | 25 | 8 | +0.960 | +0.871 | +8.88pp [-4.53,+13.03] | +8.94% | [-6.29,+13.64] | [-0.23,+13.90] | -4.68% | +13.62% [+4.03,+22.75] |
| type=moneyline|band90-95 | 33 | 9 | +0.879 | +0.922 | -4.36pp [-12.49,+4.14] | -5.75% | [-13.89,+3.09] | [-18.86,+4.30] | +4.00% | -9.75% [-19.89,+0.00] |
| type=moneyline|band95-97 | 20 | 7 | +1.000 | +0.964 | +3.60pp [+3.27,+3.86] | +2.67% | [+2.34,+2.96] | [+2.35,+3.04] | +2.67% | +0.00% [+0.00,+0.00] |
| type=total|band85-90 | 595 | 15 | +0.864 | +0.870 | -0.65pp [-4.92,+4.21] | -1.87% | [-6.68,+3.65] | [-5.59,+1.78] | +0.14% | -2.01% [-7.72,+4.79] |
| type=total|band90-95 | 819 | 14 | +0.922 | +0.921 | +0.05pp [-2.55,+2.76] | -1.02% | [-3.92,+2.28] | [-3.93,+1.87] | -1.09% | +0.08% [-1.85,+2.38] |
| type=total|band95-97 | 386 | 13 | +0.940 | +0.959 | -1.87pp [-4.53,+0.50] | -2.96% | [-5.80,-0.50] | [-6.16,-0.08] | -2.11% | -1.58% [-5.18,+2.61] |

- Player-prop vs (moneyline+total) test hit-minus-ask contrast: -0.08pp, date CI [-2.67,+2.78]pp (positive = props relatively underpriced).

## 3. Calibration model (train Platt on logit(mid) → test)

| Type | n | Brier cal/ask/mid | Logloss cal/ask/mid | ΔBrier vs mid [CI] | ΔLL vs mid [CI] | model-sel ROI (n) |
|---|---:|---|---|---|---|---|
| player_prop | 2045 | 0.0912/0.0909/0.0908 | 0.3257/0.3243/0.3240 | +0.0004 [-0.0002,+0.0010] | +0.0017 [-0.0013,+0.0045] | -0.014734711945867321 (n=896) |
| moneyline | 78 | 0.0693/0.0612/0.0614 | 0.2685/0.2420/0.2433 | +0.0079 [-0.0008,+0.0151] | +0.0253 [-0.0043,+0.0508] | None (n=0) |
| total | 1800 | 0.0839/0.0835/0.0837 | 0.3059/0.3042/0.3045 | +0.0003 [-0.0005,+0.0011] | +0.0014 [-0.0029,+0.0060] | None (n=0) |
| ALL | 3923 | 0.0870/0.0869/0.0870 | 0.3138/0.3135/0.3135 | +0.0001 [-0.0001,+0.0002] | +0.0004 [-0.0006,+0.0013] | None (n=0) |
- B1_market_close (moneyline NBA/NHL/NFL subset): {'note': 'NBA/NHL/NFL moneyline only; NCAAB B1 unavailable in this builder', 'n_test_ml': 78, 'b1_covered': 4}

## 4. Feature discovery (WF train→test, offset logit(mid))

| Feature | train n | test n/dates | beta_std | ΔBrier vs mid [CI] | ΔLL vs mid [CI] | selected ROI (n) |
|---|---:|---:|---:|---|---|---|
| cushion5_z | 645 | 2026/13 | 0.13548361167193498 | 2.1388715540234495e-05 [-0.0003668966717597277, 0.00045386512564242444] | 9.039776142010108e-05 [-0.001706370483709719, 0.002078222855655374] | 0.028481012658227844 (n=84) |
| minutes20_share5 | 645 | 2026/13 | -0.006442318876621078 | -9.92564566121276e-06 [-2.5049310727418222e-05, 8.434900628618256e-06] | -2.897923525751313e-05 [-0.00011206209249964714, 5.295901992536761e-05] | None (n=0) |
| rest_diff | 317 | 773/15 | 0.16047790028435296 | 0.0002081881783582762 [-0.0005009249439671372, 0.0009014950364853243] | 0.0009651788356331349 [-0.0022329636036593583, 0.0044603239176650945] | 0.010435646844459164 (n=67) |

## 5. Historical seasons audit (no synthetic ROI)

- translated_main_fair is zero-vig synthetic (see mean_abs_ask_fair): hit-rate diagnostic only, 0 rows used for ROI/EDGE. consensus_main band counts shown; multi-season real-vig Kalshi alt-line panel at 85-97c is unavailable locally (parents FBQ-910/AC1228-6 verified).
- translated_main_fair 85-97 YES diagnostic by season/sport (hit-rate only): [{'season': '2023-24', 'sport': 'NBA', 'n': 20069, 'hit_rate': 0.9052269669639743, 'mean_ask': 0.9083883885435831, 'hit_minus_ask': -0.00316142157960873}, {'season': '2024-25', 'sport': 'NBA', 'n': 21218, 'hit_rate': 0.9140352530870016, 'mean_ask': 0.9072017447782603, 'hit_minus_ask': 0.006833508308741271}, {'season': '2025-26', 'sport': 'NBA', 'n': 20502, 'hit_rate': 0.9184957565115599, 'mean_ask': 0.9077929992168058, 'hit_minus_ask': 0.010702757294754112}]
- by price_source×sport counts (band YES n, mean|ask-fair|): [('book_contract', 'NFL', 42290, 31, 0.033077832540952166), ('book_contract', 'NFL', 20210, 15, 0.03313751920047578), ('book_contract', 'NFL', 19576, 75, 0.034034481587997496), ('book_contract', 'NHL', 10662, 3, 0.03285517131473329), ('book_contract', 'NHL', 9640, 0, 0.03378676931794996), ('book_game_contract', 'NCAAB', 22992, 0, 0.02370912999837616), ('book_game_contract', 'NCAAB', 22952, 0, 0.02356083849662478), ('book_game_contract', 'NCAAB', 22342, 2316, 0.029736204581304673), ('consensus_main', 'NBA', 38694, 0, 0.033827391943371116), ('consensus_main', 'NBA', 38292, 0, 0.03406979565141991), ('consensus_main', 'NBA', 36390, 0, 0.03482321169340994), ('consensus_main', 'NBA', 34510, 0, 0.034384603811343215)]

## 6. Multiplicity and gates

- Ledger tests=62 (finite 62); BH q<=0.05: 0; Holm<=0.05: 0. Full ledger in JSON.
- Gates: {'f3_gate': True, 'frozen_type': 'player_prop', 'roi_pos': False, 'ci_date_lb_gt0': False, 'ci_game_lb_gt0': False, 'n_ge50': True, 'dates_ge15': False, 'bh_ok': False, 'holm_ok': False, 'placebo_diff_pos': False, 'placebo_ci_lb_gt0': False, 'beats_mid_brier_ll': False, 'beats_b1_brier_ll': False, 'calib_win_ci': False, 'feat_win_ci': False, 'frozen_roi_ci_ub_neg': True}
- **Why it missed:** (1) hit-minus-ask ≈0 or negative in the frozen test cell, so the 1¢ fee alone makes ROI negative; (2) type contrasts are smaller than fee+spread and their date-cluster CIs span 0 after BH/Holm; (3) train Platt does not beat both ask/mid (and B1 where applicable); (4) moneyline YES 85-97¢ is rare outside NCAAB, capping ML precision. Small cells with positive point ROI (e.g. NFL total, ML 95-97¢ subband) have <15 ET dates or n<50 and sparse placebo pools and do not survive BH/Holm — they are not deployable evidence.
- **Next branches:** (A) forward-log a dedicated 85-97¢ panel across types with fixed near-tip cadence and PROT/team-total series, then re-freeze on ≥15 new ET dates; (B) test NO-side/fade-YES mirror at real asks (AC1228-6 found NBA YES props negative vs ask) and maker entry only via FBQ-400 fill-conditional sim on fbq404_work/shadow_sim.parquet.

## 7. Artifacts
- Script: `research/freebuff_runs/fbq937_env_high_price_calibration_by_market_type.py`
- Metrics: `research/freebuff_runs/fbq937_env_high_price_calibration_by_market_type.json`
- Report: `research/freebuff_runs/fbq937_env_high_price_calibration_by_market_type.md`
- Preds CSV: not kept (verdict not EDGE/DEPLOYABLE FIX)
- No tracked report overwritten; no git commit/push; no SQLite; intermediate work files under fbq937_work/ removed after write if present.
