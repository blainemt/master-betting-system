# FBQ-FS-20261229-1846-0142 — microstructure_rfq_timing walk-forward (ALL)

**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed). EDGE=False.**
**Generated:** 2026-12-29  |  **Cutoff:** all data ET slate_date <= 2026-12-26  |  **Bootstrap B:** 400 (date + game cluster)  |  **New variants:** H1–H6 (6 variants; prior fbq886 tested A–E, FBQ-FS-20261228-1733-0022 tested F1–F6, FBQ-FS-20261229-1534-0094 tested G1–G7)

Scope: hypothesis family `microstructure_rfq_timing` (ALL sports; family marked RETIRED_DEAD_END in the dreamer family ledger; 77 untested audit rows at intake). Six new variants H1–H6 were predeclared and tested walk-forward on real Kalshi bid/ask quotes, with a full multiple-testing ledger. Near-miss lines and their exact inverse side are tested in H6. Research only: no bets/orders/trading APIs, no live model edits (`game_model.py`, `picks.py` untouched), no SQLite opened, no credential reads, no git commit/push. All new files are under `research/freebuff_runs/`.

## 1. Bottom line

- **Zero certified edges.** 148 ledger rows (116 formal cells) across H1–H6 + calibration; **0 formal cells pass BH q <= 0.05** and **0 pass Holm p <= 0.05**.
- **Mid-limit maker fills also show negative or noise-level adverse selection (H4, CoS-064).** Reusable `maker_fill_simulator.py` on `shadow_sim.parquet` and the full multi-date `quote_time_log` panel at the passive mid limit (strict min ask <= L_mid, exact maker ceil fee 0.0175): full-panel 19-date diagnostic ALL sports ROI −2.23% (n_fill=5,875, date CI [−3.9%,−0.5%], adverse −4.0pp); pooled OOS h90 ALL mid fills ROI −2.45% (n=4,256); OOS NBA −2.55%, NCAAB −2.14%; shadow ALL −2.11% (NBA) / +0.61% (NCAAB). Largest nominal-positive OOS cell: NHL h90 80–95c **+5.68%** (n_fill=97, p=0.022, q_BH=0.52, Holm=1.0). Shadow NCAAB 65–80c +8.14% (n_fill=109, p=0.077) and shadow NHL 80–95c +10.75% (n_fill=35, CI spans zero, p=0.067) are small-sample noise. No maker-priced claim is certified.
- **Quote-staleness, pre-entry ask-path and flow features add nothing (H1–H3).** Every pooled OOS real-ask taker cell at h90 is negative (flat-$1 ROI −6% to −14%); high/low splits never produce a positive calibrated cell (all formal p ~ 1.0 for the ROI<=0 test).
- **Maker horizon timing (H5) is negative at h60/h180 in adequately powered cells.** Pooled OOS ALL bid ALL35–95: h60 −1.35% (n_fill=1,377), h180 −1.89% (n_fill=3,676); bid1c h60 −1.66% (n_fill=2,609), h180 −1.77% (n_fill=6,060). Adverse selection E[y|fill]−E[y] is −3.4pp to −10.5pp. Only tiny NHL h60 bid1c cell is +5.93% (n_fill=109, p=0.09, q=1.0).
- **Near-miss lines and inverse side show no pricing edge at h60/h180 (H6).** Paired near−main hit diff +7.85pp YES / −7.90pp NO at h60 (p=0.005, q=0.145) is fully a price-composition artifact: main ask 0.327 vs near ask 0.406 (YES). On the economically relevant hit−ask gap, paired diffs are ~0 (h60 YES −0.08pp p=0.77, NO +0.14pp p=0.77; h180 YES +0.09pp p=0.85, NO −0.24pp p=0.60). Exact same-ticker inverse (19.8–20.0k paired tickers): hit_yes+hit_no=1 identically, both asks negative ROI (−6.2%/−3.2% at h60, −6.8%/−3.0% at h180).
- **OOS real-ask calibration is tight and slightly negative (13 dates).** Pooled h60/h90/h180: mean ask 0.5063/0.5077/0.5082 vs realized hit 0.4977/0.4989/0.4991 (gap −0.86pp/−0.88pp/−0.91pp); flat-$1 post-fee ROI −9.49%/−9.56%/−9.81%. Realized hit tracks price within ±1.7pp in every ±15c band; fees consume any residual.

## 2. Hypothesis and new variants

Prior work: fbq886 (A–E), FBQ-FS-20261228-1733-0022 (F1–F6), FBQ-FS-20261229-1534-0094 (G1–G7). H1–H6 use features and limit policies not previously tested in this family (quote staleness/age snapshots, pre-entry ask drift/range, volume/OI flow, passive mid limit, maker horizon frontier, near-miss/inverse at h60/h180):

| Variant | Definition | Data |
|---|---|---|
| **H1** quote_staleness_timing | minutes_since_ask_change, quote_age_min, n_future_snaps high/low per train-fold median; OOS real-ask taker ROI at h90 | full F3 panel (19 ET dates, 61,394 legs) |
| **H2** preentry_ask_path_timing | ask_drift (ask − first ask), ask_range_pre (running max−min ask) high/low; OOS real-ask taker ROI h90 | full F3 panel |
| **H3** volume_oi_flow_timing | vol_chg, oi_chg, oi_vol_ratio high/low; OOS real-ask taker ROI h90 | full F3 panel |
| **H4** mid_limit_maker_adverse_selection | Reusable maker_fill_simulator at passive mid limit L_mid (floor-mid capped ask−1c), strict min ask <= L, exact maker ceil fee 0.0175; shadow + full F3 OOS h90, sport × ask band | shadow_sim.parquet + full F3 panel |
| **H5** maker_horizon_timing | Maker fill-conditional adverse selection at h60 and h180 OOS (bid, bid1c), sport × limit | full F3 panel |
| **H6** near_miss_inverse_timing | Near-miss (adjacent ladder rung to max-volume main rung) and exact inverse side YES/NO at h60 and h180 OOS; paired hit/gap contrasts, exact same-ticker inverse | full F3 panel |

Every tested cell is counted in the multiple-testing ledger: 148 rows (116 formal; 32 diagnostic).

## 3. Data provenance, coverage, guardrails and leakage checks

- **Full F3 panel** built read-only from `research/model_continuous/quote_time_log/log/*.parquet` (624 snapshot files) joined to `research/forward_tracker/results.jsonl` (35,017 settled tickers). Real Kalshi bid/ask and sizes only; `translated_main_fair`/zero-vig synthetic fair not loaded; no SQLite.
- **Coverage:** 21 ET dates (2026-12-03..2026-12-26), 61,394 unique legs, 994,533 quote rows, 168,656 horizon entries (60/90/180 = 56,243/56,940/54,801 on 19 dates; 30 = 672 on 3 dates diagnostic only); sports NBA 86,102 / NCAAB 68,579 / NHL 13,975 entries.
- **Cutoff:** all fitting and evaluation use ET slate_date <= 2026-12-26; no Dec 27+ data touched. ET slate_date is computed natively via `America/New_York` from `game_start_utc`; no raw UTC `[:10]` slicing on box-score JSON (none used).
- **Walk-forward folds (chronological, expanding):** F1 train <= 12-08 / test 12-09..12-13; F2 train <= 12-13 / test 12-14..12-18; F3 train <= 12-18 / test 12-19..12-26. OOS union = 13 test dates; all feature thresholds are train-only fold medians and there is zero game-id overlap between train and test in every fold.
- **Leakage checks:** max slate date 2026-12-26; all dates <= cutoff; minutes_to_tip > 0 all; ask in (0,1), bid <= ask; spread 0–5c all; sides yes/no only; snapshot_ts < game_start_utc all; all folds chronological with gid_overlap 0; synthetic_fair_used=false; ET dates native. New H1–H3 features are causal (LAG / running windows ending at the entry snapshot, strictly prior to tip); `future_min_ask` is used only for maker fill simulation, never as a feature.
- **Maker sim (CoS-064):** reusable `maker_fill_simulator.py` run against `fbq404_work/shadow_sim.parquet` for H4 shadow cells (strict rule fill = future min ask <= L; shadow crossing events = 1260) and with the same strict rule on the full F3 panel.
- **No synthetic-ask ROI claims:** no `translated_main_fair` rows; taker cells use real Kalshi asks with exact taker fee; maker cells use real bid/ask-derived passive limits and exact maker ceil fee, gated on fill-conditional adverse selection.

## 4. Out-of-sample results

### 4a. H4 — mid-limit maker adverse selection (exact maker fee 0.0175)

| Source | Sport | Band | n | n_fill | n_dates | ROI_fill | date CI | p (max date/gid) | q_BH |
|---|---|---|---:|---:|---:|---:|---|---:|---:|
| OOS h90 | NBA | 35-65 | 991 | 285 | 12 | -16.07% | [-27.6%, -7.0%] | 1.000 | 1.00 |
| OOS h90 | NBA | 65-80 | 3954 | 869 | 12 | -1.48% | [-6.4%, 3.0%] | 0.763 | 1.00 |
| OOS h90 | NBA | 80-95 | 6693 | 1231 | 12 | -0.83% | [-3.0%, 1.5%] | 0.753 | 1.00 |
| OOS h90 | NBA | ALL35-95 | 11736 | 2415 | 12 | -2.55% | [-4.7%, -0.9%] | 1.000 | 1.00 |
| OOS h90 | NCAAB | 35-65 | 1636 | 487 | 11 | -1.95% | [-16.3%, 7.8%] | 0.651 | 1.00 |
| OOS h90 | NCAAB | 65-80 | 1411 | 408 | 11 | 1.48% | [-4.0%, 7.8%] | 0.327 | 1.00 |
| OOS h90 | NCAAB | 80-95 | 3445 | 722 | 11 | -3.96% | [-8.5%, -0.9%] | 0.998 | 1.00 |
| OOS h90 | NCAAB | ALL35-95 | 6551 | 1640 | 11 | -2.14% | [-8.3%, 2.3%] | 0.838 | 1.00 |
| OOS h90 | NHL | 35-65 | 146 | 27 | 9 | -10.11% | [-38.8%, 17.6%] | 0.761 | 1.00 |
| OOS h90 | NHL | 65-80 | 445 | 71 | 9 | 3.63% | [-12.2%, 12.6%] | 0.344 | 1.00 |
| OOS h90 | NHL | 80-95 | 829 | 97 | 9 | 5.68% | [0.5%, 9.7%] | 0.022 | 0.52 |
| OOS h90 | NHL | ALL35-95 | 1440 | 201 | 9 | 3.46% | [-1.7%, 6.6%] | 0.172 | 1.00 |
| full19 h90 | ALL | ALL35-95 | 27078 | 5875 | 19 | -2.23% | [-3.9%, -0.5%] | 0.998 | 0.00 |
| shadow | NBA | 35-65 | 392 | 128 | 8 | -3.96% | [-18.7%, 17.5%] | 0.706 | 1.00 |
| shadow | NBA | 65-80 | 894 | 297 | 9 | -0.86% | [-7.1%, 5.4%] | 0.606 | 1.00 |
| shadow | NBA | 80-95 | 1612 | 464 | 9 | -2.41% | [-5.0%, -0.4%] | 0.993 | 1.00 |
| shadow | NBA | ALL35-95 | 2925 | 896 | 9 | -2.11% | [-5.2%, 0.6%] | 0.923 | 1.00 |
| shadow | NCAAB | 35-65 | 1291 | 378 | 10 | -1.51% | [-13.1%, 10.1%] | 0.618 | 1.00 |
| shadow | NCAAB | 65-80 | 488 | 109 | 10 | 8.14% | [3.5%, 18.0%] | 0.077 | 1.00 |
| shadow | NCAAB | 80-95 | 605 | 124 | 10 | 0.58% | [-8.9%, 5.2%] | 0.439 | 1.00 |
| shadow | NCAAB | ALL35-95 | 2420 | 622 | 10 | 0.61% | [-7.3%, 7.1%] | 0.461 | 1.00 |
| shadow | NHL | 35-65 | 52 | 16 | 5 | -60.78% | [-100.0%, -9.3%] | 1.000 | 1.00 |
| shadow | NHL | 65-80 | 100 | 35 | 5 | -1.85% | [-25.2%, 27.5%] | 0.554 | 1.00 |
| shadow | NHL | 80-95 | 154 | 35 | 5 | 10.75% | [-9.3%, 15.2%] | 0.067 | 1.00 |
| shadow | NHL | ALL35-95 | 313 | 87 | 6 | -1.81% | [-21.7%, 9.7%] | 0.618 | 1.00 |

- Pooled full-panel (19-date) mid-limit diagnostic ALL sports: −2.23% (n_fill=5,875, date CI [−3.9%, −0.5%], adverse −4.0pp). Pooled OOS h90 ALL mid-limit fills (frozen-evaluator row, n=4,256): ROI −2.45%.
- The largest nominal-positive OOS cell (NHL 80–95c, +5.68%, n_fill=97) fails multiplicity (q_BH=0.52); the other OOS positive point estimates are small and insignificant (NCAAB 65–80c +1.48%, p=0.33; NHL ALL35–95 +3.46%, p=0.17; NHL 65–80 +3.63%, p=0.34), while NHL 35–65c is −10.11%. Not an edge.

### 4b. H5 — maker horizon timing at h60 / h180 OOS (ALL35–95, bid and bid1c)

| Horizon | Limit | Sport | n | n_fill | adverse vs all (pp) | ROI_fill | date CI | p | q_BH |
|---|---|---|---:|---:|---:|---:|---|---:|---:|
| h60 | bid | ALL | 19529 | 1377 | -8.88 | -1.35% | [-4.6%, 3.0%] | 0.763 | 1.00 |
| h60 | bid | NBA | 11295 | 798 | -8.64 | -3.16% | [-6.2%, 0.1%] | 0.973 | 1.00 |
| h60 | bid | NCAAB | 6819 | 545 | -8.60 | 1.45% | [-7.3%, 9.3%] | 0.379 | 1.00 |
| h60 | bid | NHL | 1415 | 34 | -9.69 | 0.67% | [-12.9%, 21.7%] | 0.481 | 1.00 |
| h60 | bid1c | ALL | 19529 | 2609 | -5.11 | -1.66% | [-3.8%, 0.8%] | 0.923 | 1.00 |
| h60 | bid1c | NBA | 11295 | 1409 | -5.21 | -2.95% | [-5.5%, -0.6%] | 0.993 | 1.00 |
| h60 | bid1c | NCAAB | 6819 | 1091 | -4.72 | -0.68% | [-6.0%, 2.9%] | 0.613 | 1.00 |
| h60 | bid1c | NHL | 1415 | 109 | -0.47 | 5.93% | [0.7%, 13.4%] | 0.090 | 1.00 |
| h180 | bid | ALL | 19157 | 3676 | -6.69 | -1.89% | [-3.3%, -0.3%] | 0.995 | 1.00 |
| h180 | bid | NBA | 11476 | 2414 | -5.32 | -1.76% | [-5.6%, 0.7%] | 0.923 | 1.00 |
| h180 | bid | NCAAB | 6280 | 1116 | -10.52 | -3.18% | [-7.6%, 0.6%] | 0.948 | 1.00 |
| h180 | bid | NHL | 1401 | 146 | -2.57 | 4.73% | [-5.1%, 14.3%] | 0.200 | 1.00 |
| h180 | bid1c | ALL | 19157 | 6060 | -3.42 | -1.77% | [-3.0%, -0.5%] | 0.998 | 1.00 |
| h180 | bid1c | NBA | 11476 | 3727 | -3.14 | -2.07% | [-4.9%, 0.1%] | 0.985 | 1.00 |
| h180 | bid1c | NCAAB | 6280 | 1988 | -4.72 | -2.22% | [-6.3%, 0.9%] | 0.920 | 1.00 |
| h180 | bid1c | NHL | 1401 | 345 | 1.37 | 3.83% | [-0.0%, 9.0%] | 0.157 | 1.00 |

- Pooled OOS ALL bid: h60 −1.35% (n_fill=1,377), h180 −1.89% (n_fill=3,676); bid1c: h60 −1.66% (n_fill=2,609), h180 −1.77% (n_fill=6,060). Every powered cell is negative or spans zero; NHL cells are small (34–345 fills). No horizon timing edge.

### 4c. H1–H3 — staleness / ask-path / flow features (OOS h90 real-ask taker)

| Variant | Tested | Formal | Formal ROI range | Best formal cell | best ROI | p | q_BH |
|---|---:|---:|---|---|---:|---:|---:|
| H1_quote_staleness_timing | 22 | 20 | [-14.5%, -7.2%] | NHL minutes_since_ask_change high | -13.64% | 0.995 | 1.00 |
| H2_preentry_ask_path_timing | 16 | 16 | [-18.8%, -3.7%] | NCAAB ask_drift high | -3.68% | 0.888 | 1.00 |
| H3_volume_oi_flow_timing | 24 | 24 | [-15.9%, -6.6%] | ALL vol_chg low | -9.76% | 1.000 | 1.00 |

- All 60 formal H1–H3 taker cells are negative after exact taker fees; no high/low split turns a cell positive with significance, and realized hit tracks ask within ~1pp. n_future_snaps high-level cells are underpowered (38 rows, 1 date; diagnostic) and are not interpreted.

### 4d. H6 — near-miss lines and inverse side at h60 / h180 OOS (ALL sports)

| Horizon | Cell | n | mean ask | hit | hit − ask pp | flat-$1 ROI | date CI |
|---|---|---:|---:|---:|---:|---:|---|
| h60 | main YES | 6399 | 0.3266 | 0.3143 | -1.24 | -13.15% | [-17.4%, -7.8%] |
| h60 | near-miss YES | 6846 | 0.4060 | 0.3928 | -1.32 | -12.30% | [-16.4%, -7.3%] |
| h60 | main NO (inverse) | 6385 | 0.6864 | 0.6822 | -0.42 | -4.32% | [-7.3%, -2.0%] |
| h60 | near-miss NO (inverse) | 6820 | 0.6060 | 0.6032 | -0.28 | -5.07% | [-7.8%, -1.7%] |
| h180 | main YES | 6241 | 0.3314 | 0.3153 | -1.60 | -14.64% | [-17.9%, -11.1%] |
| h180 | near-miss YES | 6795 | 0.4076 | 0.3925 | -1.51 | -14.10% | [-18.8%, -7.6%] |
| h180 | main NO (inverse) | 6243 | 0.6843 | 0.6846 | 0.03 | -4.38% | [-6.9%, -2.5%] |
| h180 | near-miss NO (inverse) | 6790 | 0.6083 | 0.6062 | -0.21 | -4.60% | [-7.6%, -0.6%] |

| Horizon | Contrast | diff (pp) | CI (pp) | p | q_BH |
|---|---|---:|---|---:|---:|
| h60 | hit diff near−main YES | 7.85 | [5.95, 9.52] | 0.005 | 0.14 |
| h60 | gap diff near−main YES | -0.08 | [-0.92, 0.73] | 0.768 | 1.00 |
| h60 | hit diff near−main NO | -7.90 | [-9.52, -5.28] | 0.005 | 0.14 |
| h60 | gap diff near−main NO | 0.14 | [-0.79, 1.04] | 0.768 | 1.00 |
| h180 | hit diff near−main YES | 7.72 | [5.86, 9.29] | 0.005 | 0.14 |
| h180 | gap diff near−main YES | 0.09 | [-0.92, 0.98] | 0.848 | 1.00 |
| h180 | hit diff near−main NO | -7.84 | [-9.55, -5.90] | 0.005 | 0.14 |
| h180 | gap diff near−main NO | -0.24 | [-1.05, 0.72] | 0.599 | 1.00 |

- Exact same-ticker inverse (h60_exact_inverse_pair): 20047 paired tickers, hit_yes+hit_no=1 identically; mean ask YES 0.3947 vs NO 0.6223; paired ROI -6.18% YES vs -3.18% NO.
- Exact same-ticker inverse (h180_exact_inverse_pair): 19757 paired tickers, hit_yes+hit_no=1 identically; mean ask YES 0.3947 vs NO 0.6234; paired ROI -6.75% YES vs -3.01% NO.
- The raw hit-rate contrast (near-miss higher YES, lower NO) is fully explained by price-level composition (main rungs cheaper YES, dearer NO). On hit−ask gap the difference is ≈0 in all cells; the inverse side does not rescue the family.

### 4e. OOS real-ask calibration by ask band and side (h60 / h90 / h180)

| Horizon | Side | Band | n | n_dates | mean ask | realized hit | hit − ask pp | flat-$1 ROI | Brier |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 60 | both | ALL35-95 | 40898 | 13 | 0.5063 | 0.4977 | -0.86 | -9.49% | 0.1277 |
| 60 | yes | 35-65 | 1420 | 13 | 0.4891 | 0.4859 | -0.32 | -5.07% | 0.2378 |
| 60 | yes | 65-80 | 2383 | 13 | 0.7424 | 0.7507 | 0.84 | -1.02% | 0.1866 |
| 60 | yes | 80-95 | 3744 | 13 | 0.8828 | 0.8707 | -1.21 | -2.66% | 0.1108 |
| 60 | no | 35-65 | 1410 | 13 | 0.5169 | 0.5050 | -1.19 | -6.58% | 0.2377 |
| 60 | no | 65-80 | 3281 | 13 | 0.7425 | 0.7540 | 1.15 | -0.65% | 0.1846 |
| 60 | no | 80-95 | 7123 | 13 | 0.8871 | 0.8809 | -0.61 | -1.94% | 0.1031 |
| 90 | both | ALL35-95 | 41290 | 13 | 0.5077 | 0.4989 | -0.88 | -9.56% | 0.1282 |
| 90 | yes | 35-65 | 1388 | 13 | 0.4883 | 0.4805 | -0.78 | -6.01% | 0.2377 |
| 90 | yes | 65-80 | 2460 | 13 | 0.7423 | 0.7512 | 0.90 | -0.96% | 0.1862 |
| 90 | yes | 80-95 | 3750 | 13 | 0.8822 | 0.8725 | -0.96 | -2.38% | 0.1093 |
| 90 | no | 35-65 | 1385 | 13 | 0.5171 | 0.5090 | -0.81 | -5.88% | 0.2374 |
| 90 | no | 65-80 | 3350 | 13 | 0.7426 | 0.7519 | 0.94 | -0.92% | 0.1858 |
| 90 | no | 80-95 | 7217 | 13 | 0.8864 | 0.8801 | -0.63 | -1.95% | 0.1038 |
| 180 | both | ALL35-95 | 40048 | 13 | 0.5082 | 0.4991 | -0.91 | -9.81% | 0.1285 |
| 180 | yes | 35-65 | 1330 | 13 | 0.4869 | 0.4699 | -1.70 | -8.09% | 0.2365 |
| 180 | yes | 65-80 | 2416 | 13 | 0.7421 | 0.7463 | 0.42 | -1.55% | 0.1890 |
| 180 | yes | 80-95 | 3615 | 13 | 0.8818 | 0.8703 | -1.15 | -2.58% | 0.1113 |
| 180 | no | 35-65 | 1323 | 13 | 0.5180 | 0.5208 | 0.28 | -4.00% | 0.2360 |
| 180 | no | 65-80 | 3326 | 13 | 0.7429 | 0.7559 | 1.30 | -0.44% | 0.1838 |
| 180 | no | 80-95 | 6972 | 13 | 0.8864 | 0.8808 | -0.56 | -1.88% | 0.1033 |

- Realized hit tracks the ask within ±1.7pp in every horizon/band; all post-fee ROIs are negative. Price is well calibrated; fees + spread remove any no-selection edge.

## 5. Multiple-testing ledger and gates

- **Ledger rows:** 148 total (116 formal; 32 diagnostic). By variant (tested / formal): H1 22/20; H2 16/16; H3 24/24; H4 25/24; H5 22/16; H6 18/16; OOS calibration 21/0. BH and Holm adjustment applied across all 116 formal cells.
- **Formal cells with BH q <= 0.05:** 0. **Holm p <= 0.05:** 0. **Certified edges:** 0.
- **Nominal smallest p-values (all fail after multiplicity and/or power):** H6 paired hit diffs p=0.005, q=0.145 (price-composition artifact; gap diff p=0.60–0.85); H4 OOS NHL mid 80–95c p=0.022, q=0.52 (n_fill=97, single-sport small cell contradicted by adjacent bands); H4 shadow NCAAB mid 65–80c p=0.077, q=1.0; H4 shadow NHL mid 80–95c p=0.067, q=1.0 (n_fill=35, CI spans 0); H5 OOS h60 NHL bid1c p=0.09, q=1.0.
- **Certification gate used (fail-closed):** positive OOS flat-$1 ROI/maker fill ROI, both date- and game-cluster 95% CI lower bounds > 0, BH q <= 0.05, Holm p <= 0.05, adequate power (n >= 20, dates >= 3; maker n_fill >= 30), and no contradiction from adjacent cells.
- **Frozen evaluator:** 7 variant-level rows appended to `experiment_log.jsonl` (H1/H2/H3 pooled OOS h90 taker; H4 shadow mid fills; H4 full-F3 mid fills; H5 h180 bid fills; H6 pooled OOS h180 taker), all status=discard, none promoted.
- **Blind recompute:** REPRO_OK_NO_EDGE (reproduction_ok=True, n=41290) — deterministic point statistics reproduced exactly in a second independent pass; promotion_edge FAIL (no model beats the market on Brier).
- **Verdict: EDGE=False, DEPLOYABLE_FIX=False.** No live model change, no bet.

## 6. Why the family missed / next hypothesis

- Microstructure RFQ timing in this quote panel again shows no exploitable pattern: passive mid-limit fills suffer the same adverse selection as bid/bid1c fills (−2% to −9pp), maker horizon timing at h60/h180 is negative in powered cells, quote staleness/ask-path/flow features never turn real-ask taker ROI positive, and near-miss/inverse gap contrasts are zero while raw hit differences are pure price composition.
- fbq886 (A–E), study 0022 (F1–F6), study 0094 (G1–G7) and this study (H1–H6) cover 24 tested variants with 0 certified edges; the family remains RETIRED_DEAD_END and its best forward t-stat remains None.
- **Next:** do not spend more compute on this family with this panel. Revisit only with a richer dataset (public trade tape for maker-vs-taker realized returns, orderbook depth/refresh history, sub-snapshot crossing observations, or multi-season quote history). Reallocate to families with live OOS candidates.

## 7. Files and disk hygiene

All artifacts under `research/freebuff_runs/`; report, metrics JSON, ledger CSV and variant summary CSV were verified untracked (`git ls-files --error-unmatch`) and non-existent before writing (no-overwrite guard); no commit/push. Temporary raw prediction CSVs were deleted after frozen-evaluator logging/blind recompute; the intermediate 14 MB panel parquet and duckdb temp dir were deleted after evaluation (the builder script regenerates it). No shared input parquet was modified or deleted.

| Artifact | Purpose |
|---|---|
| `FBQ-FS-20261229-1846-0142_microstructure_rfq_timing.md` | This report |
| `FBQ-FS-20261229-1846-0142_microstructure_rfq_timing.json` | Compact final metrics JSON |
| `FBQ-FS-20261229-1846-0142_multiple_testing_ledger.csv` | All 148 tested cells, BH/Holm adjusted |
| `FBQ-FS-20261229-1846-0142_variant_summary.csv` | Per-variant summary (6 variants + calibration) |
| `fbq_fs_20261229_1846_0142_work/build_full_f3_panel.py` | Read-only full F3 panel builder + H-feature derivation |
| `fbq_fs_20261229_1846_0142_work/test_variants.py` | Variants H1–H6 + calibration + leakage checks + ledger |
| `fbq_fs_20261229_1846_0142_work/finalize.py` | Variant summary, frozen-evaluator logging, blind recompute, metrics JSON, report |
| `fbq_fs_20261229_1846_0142_work/variant_results.json` | Compact per-cell results |
| `fbq_fs_20261229_1846_0142_work/full_f3_panel_summary.json` | Panel coverage summary |
| `fbq_fs_20261229_1846_0142_work/full_f3_coverage_by_date_sport.csv` | Date/sport coverage table |
| `fbq_fs_20261229_1846_0142_work/final/blind_recompute.json` | Blind recompute record |
| `fbq_fs_20261229_1846_0142_work/final/claimed_metrics.json` | Numeric claims used for blind recompute |

## 8. Six-line summary

1. Verdict: NO EDGE; EDGE=False; no live model change and no bet; family stays RETIRED_DEAD_END.
2. Six new walk-forward variants H1–H6 tested for microstructure_rfq_timing (ALL) on real Kalshi quotes; 148 ledger rows, 116 formal cells, 0 BH/Holm significant.
3. CoS-064 maker simulator on shadow_sim.parquet + full 19-date quote_time_log panel: mid-limit and h60/h180 fills show adverse selection −2pp to −10pp in powered cells; nominal positives are small/degenerate or fail multiplicity.
4. OOS real-ask calibration tight (hit tracks ask within ±1.7pp; pooled gap −0.86pp to −0.91pp) and all taker feature cells lose after fees (−6% to −14%).
5. Near-miss + inverse side: raw hit diff is price-composition only; hit−ask gap diff ≈0 (p=0.60–0.85); exact same-ticker inverse negative on both sides.
6. Hygiene: frozen-evaluator 7 rows logged to canonical experiment_log.jsonl, blind recompute REPRO_OK_NO_EDGE, ET dates only, full 19-date/61k-leg entry coverage (21 coverage dates), all data <= 2026-12-26, temp prediction dumps and panel parquet deleted, no SQLite/live/credential/git-mutation actions.
