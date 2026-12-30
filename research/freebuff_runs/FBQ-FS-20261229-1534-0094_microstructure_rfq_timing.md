# FBQ-FS-20261229-1534-0094 — microstructure_rfq_timing walk-forward (ALL)

**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed). EDGE=False.**
**Generated:** 2026-12-29  |  **Cutoff:** all data ET slate_date <= 2026-12-26  |  **Bootstrap B:** 400 (date + game cluster)  |  **New variants:** G1–G7 (7 variants; prior fbq886 tested A–E, FBQ-FS-20261228-1733-0022 tested F1–F6)

Scope: hypothesis family `microstructure_rfq_timing` (ALL sports; 77 untested high-leverage audit rows at intake; family already marked RETIRED_DEAD_END by the family ledger). Seven new variants G1–G7 were predeclared and tested on real Kalshi bid/ask quotes, walk-forward, with a full multi-testing ledger. Near-miss lines and their exact inverse side are tested in G7. Research only: no bets/orders/trading APIs, no live model edits (`game_model.py`, `picks.py` untouched), no SQLite opened, no credential reads, no git commit/push. All new files are under `research/freebuff_runs/`.

## 1. Bottom line

- **Zero certified edges.** 139 ledger rows (112 formal cells) across G1–G7; **0 formal cells pass BH q <= 0.05** and **0 pass Holm p <= 0.05**. Two family-dead-end patterns still explain every nominal signal.
- **Maker fill-conditional adverse selection is negative or noise (G1/G2, CoS-064).** Reusable `maker_fill_simulator.py` on `shadow_sim.parquet` (strict min ask <= L at bid and bid+1c, exact maker ceil fee 0.0175) shows negative fill-conditional ROI in adequately powered cells except two nominal-positive cells: NCAAB bid 65–80c **+12.17%** (n_fill=65, date CI [6.7%, 18.7%], game CI [−1.8%, 25.0%], conservative p=0.055, q=1.0) and shadow NHL bid 80–95c **+13.35%** (n_fill=9, all 9 fills win → degenerate CI; fails n_fill>=30 power gate). On the full 19-date quote_time_log panel (G2, OOS 13 dates) the same pattern appears only in NHL 80–95c bid1c **+5.53%** (n_fill=96, date CI [1.03%, 10.71%], game CI [−1.1%, 11.0%], p=0.045, q=1.0); all pooled cells are negative or span zero. No maker-priced claim is certified.
- **No quote-feature, timing, spread-compression or liquidity-tier edge (G3–G6).** OOS flat-$1 taker ROI is negative in every formal cell. Horizon 60/90/180 min ALL OOS ROI = **−9.49% / −9.56% / −9.81%** (one-contract ROI −4.39% / −4.43% / −4.48%); wider spreads are worse (1c **−7.05%**, 2c **−12.39%**, 3–5c **−11.65%**). Quote-feature high/low splits (depth imbalance, ask change, prior-snapshot count, spread compression) never turn positive; best cell is still negative.
- **OOS real-ask calibration is tight and slightly negative (13 dates, 41,290 legs).** Pooled h90 OOS: mean ask 0.5077, realized hit 0.4989 (gap −0.88pp), Brier 0.1328, flat-$1 post-fee ROI **−9.56%** (one-contract −4.43%). Realized hit tracks price within ±1.0pp in every ±15c band; fees consume any residual.
- **Near-miss lines and inverse side show no pricing edge (G7).** OOS h90 main vs adjacent near-miss rung: YES gap (hit − ask) −1.36pp vs −1.35pp (diff +0.00pp, p=0.98); NO gap −0.21pp vs −0.31pp (diff −0.10pp, p=0.85). Raw hit difference (near − main +8.32pp YES / −8.37pp NO, p=0.005, q=0.19) is a price-level composition effect: main rungs have lower ask than near-miss rungs (YES mean ask 0.325 vs 0.408). Exact same-ticker inverse: 20,356 paired tickers, hit_yes + hit_no = 1 identically, both asks negative ROI (−6.14% YES, −3.33% NO). No cell certifies.

## 2. Hypothesis, audit rows and new predeclared variants

Prior work: fbq886 variants A–E; FBQ-FS-20261228-1733-0022 variants F1–F6. The master-audit seed has 77 `UNTESTED_HIGH_LEVERAGE` rows in this family. Variants testable on the frozen quote panel were selected and mapped to those untested rows:

| Variant | Untested audit link | Definition | Data |
|---|---|---|---|
| **G1** shadow_maker_adverse_selection | FBQ-757 / FBQ-843 | Reusable `maker_fill_simulator.py` on `shadow_sim.parquet`: strict fill = future min ask <= L at bid and bid+1c (passive cap ask−1c), exact maker ceil fee 0.0175; E[y\|fill] vs E[y], adverse selection, ROI; sport × limit × ask band (24 cells), date+game cluster boot. | shadow_sim.parquet (10 ET dates) |
| **G2** full_f3_maker_adverse_selection | FBQ-757 / FBQ-843 / CoS-064 | Same strict simulator on the full multi-date Dec-2026 `quote_time_log` panel at horizon 90, OOS test dates >= 2026-12-09; sport × limit × ask band (24 cells) + full-panel diag. | full F3 panel (19 ET dates, 61,394 legs) |
| **G3** quote_refresh_depth_imbalance | FBQ-562 | Features from prior/current quote only: side-book depth imbalance, prior-snapshot ask change, prior snapshot count. High/low per train-fold median (train dates only), OOS real-ask taker ROI; feature × level × sport (24 cells). | full F3 panel, h90 |
| **G4** taker_entry_timing_frontier | FBQ-443 | Entry horizon 60 / 90 / 180 min (30 min diag) × sport, OOS real-ask calibration/ROI (12 formal cells). | full F3 panel, OOS 13 dates |
| **G5** spread_compression_timing | FBQ-536 / FBQ-428 | First-to-entry spread compression high/low per train-fold median, OOS real-ask taker ROI; level × sport (8 cells). | full F3 panel, h90 |
| **G6** liquidity_tier_maker_taker | FBQ-473 | Pre-tip spread tier 1c / 2c / 3–5c × sport (12 formal cells); volume tier diag (zero vs positive volume). | full F3 panel, h90 OOS |
| **G7** near_miss_inverse_full_F3 | near-miss + inverse requirement | Main rung = highest-volume rung per (date, ladder, side); near-miss = adjacent line rung. YES/NO (inverse) ROI, paired hit and hit−ask gap contrasts, exact same-ticker inverse check. | full F3 panel, h90 OOS (roles assigned on full panel) |

Out-of-scope untested rows (need trade tape, orderbook depth history, live capture or missing series): ESS-1, EXT-3, FBQ-295, FBQ-535, XRES-34 etc. Not tested here. Every tested cell is counted in the multiple-testing ledger (139 rows; 112 formal; 27 diagnostic).

## 3. Data provenance, coverage, guardrails and leakage checks

- **Full F3 panel** built read-only from `research/model_continuous/quote_time_log/log/*.parquet` (617 snapshot files) joined to `research/forward_tracker/results.jsonl` (35,017 settled tickers). Real Kalshi bid/ask and sizes only; `translated_main_fair`/zero-vig synthetic fair not used; no SQLite.
- **Coverage:** 994,533 kept pregame quote rows at spread <= 5c, **21 ET coverage dates** (2026-12-03..2026-12-26), **19 entry dates**, **61,394 unique legs** summed across dates (NBA 30,173 / NCAAB 26,393 / NHL 4,828), **168,656 horizon entries**: h180 54,801 / h90 56,940 / h60 56,243 / h30 672 / h15 0. h30 entries exist only on 3 early dates (final snapshot has no future snapshot); h15 has no future-snapshot entries (quote stream ends before tip). This meets the guardrail (15+ dates, 23k+ legs) and is not a single-date `real_kalshi_combos.jsonl` slice.
- **Cutoff:** all fitting/evaluation rows have ET slate_date <= 2026-12-26; max date 2026-12-26. ET slate_date was computed in SQL as `timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ))::DATE`; no raw UTC `[:10]` slicing on box scores or quotes.
- **Walk-forward folds (ET dates):** F1 train <= 2026-12-08 / test 12-09..12-13 (train 15,650 rows, 6 dates; test 15,297 rows, 5 dates); F2 train <= 12-13 / test 12-16..12-18 (train 30,947 / 11 dates; test 10,702 / 3 dates); F3 train <= 12-18 / test 12-21..12-26 (train 41,649 / 14 dates; test 15,291 / 5 dates). Every fold is chronological (train max date < test min date) and **gid overlap = 0**. Formal OOS window = union of test windows: **2026-12-09..2026-12-26, 13 ET dates**.
- **Leakage checks (all pass):** minutes_to_tip > 0 for 100%; snapshot_ts_utc < game_start_utc for 100%; 0 < bid <= ask < 1 for 100%; spread in [0, 5c] for 100%; sides only yes/no; no synthetic fair; features in G3 use only prior/current snapshots (quote_seq_pos = prior snapshot count, not total snapshots); G3/G5 thresholds fitted on train dates only per fold; G7 rung role uses only pre-tip volume/line, not outcomes.
- **Fees:** exact Kalshi ceil fee. Taker (flat-$1 stake, contracts = 1/ask): `ceil(0.07 * C * p * (1-p) * 100)/100`; maker cells use `maker_fill_simulator` rate 0.0175 (maker_fee series) per contract. Taker ledger ROI is flat-$1 stake (matches `frozen_evaluator`); one-contract ROI is also recorded in cell notes.
- **CoS-064 maker guardrail:** `maker_fill_simulator.py` was run on `fbq404_work/shadow_sim.parquet` (raw shadow_quotes.db not needed/offloaded); strict crossing events = 1,260 (12.6% fill at bid), same as the shadow fill labels by construction.

## 4. Out-of-sample results (real asks, exact fees, OOS 13 ET dates)

### 4a. G3–G6 real-ask taker cells (flat-$1 post-fee ROI; all negative)

| Variant / cell | n | n_dates | mean ask | hit | gap pp | flat-$1 ROI | one-contract ROI | p (max date/gid) | q_BH |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| G4 ALL h60 | 40,898 | 13 | 0.507 | 0.499 | −0.9 | −9.49% | −4.39% | 1.0 | 1.0 |
| G4 ALL h90 | 41,290 | 13 | 0.508 | 0.499 | −0.9 | −9.56% | −4.43% | 1.0 | 1.0 |
| G4 ALL h180 | 40,048 | 13 | 0.507 | 0.498 | −0.9 | −9.81% | −4.48% | 1.0 | 1.0 |
| G6 ALL spread 1c | 20,687 | 13 | — | — | — | −7.05% | — | 1.0 | 1.0 |
| G6 ALL spread 2c | 12,236 | 13 | — | — | — | −12.39% | — | 1.0 | 1.0 |
| G6 ALL spread 3–5c | 8,367 | 13 | — | — | — | −11.65% | — | 1.0 | 1.0 |
| G3 ask_chg high ALL | 5,867 | 13 | — | — | — | −5.77% | — | >0.4 | 1.0 |
| G3 ask_chg low ALL | 34,876 | 13 | — | — | — | −10.08% | — | >0.4 | 1.0 |
| G3 depth_imb high / low ALL | 18,527 / 22,763 | 13 | — | — | — | −9.24% / −9.82% | — | >0.4 | 1.0 |
| G3 quote_seq_pos high / low ALL | 19,351 / 21,939 | 13 | — | — | — | −9.01% / −10.05% | — | >0.4 | 1.0 |
| G5 spread_comp high / low ALL | 15,327 / 25,963 | 13 | — | — | — | −7.71% / −10.66% | — | >0.4 | 1.0 |

All 24 G3 cells, 12 G4 cells, 8 G5 cells and 12 G6 cells are negative; no cell has q_BH <= 0.05. Per-sport cells (NBA/NCAAB/NHL) are also negative; volume-tier diagnostics (zero vs positive volume) are negative. Full 19-date panel robustness cells (G2/G4/G6/G7 diagnostics) are likewise negative.

### 4b. G1/G2 maker fill-conditional adverse selection (exact maker fee 0.0175)

G1 shadow_sim.parquet (strict min ask <= L; 10 ET dates; 24 cells):

| Sport | Limit | Band | n | n_fill | fill rate | E[y\|fill] | E[y] | adverse | ROI_fill (flat per contract) | date CI | p (max date/gid) | q_BH |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| NBA | bid | ALL35–95 | 2,925 | 437 | 14.9% | 72.1% | 78.3% | −6.24pp | −3.04% | [−9.8%, +1.7%] | 0.91 | 1.0 |
| NCAAB | bid | ALL35–95 | 2,420 | 386 | 16.0% | 60.6% | 63.4% | −2.77pp | +4.16% | [−4.8%, +15.3%] | 0.23 | 1.0 |
| NHL | bid | ALL35–95 | 313 | 42 | 13.4% | 66.7% | 75.7% | −9.05pp | −6.57% | [−24.5%, +10.4%] | 0.71 | 1.0 |
| NCAAB | bid | 65–80 | 488 | 65 | 13.3% | 80.0% | 73.6% | +6.43pp | +12.17% | [6.7%, 18.7%] (game CI [−1.8%, 25.0%]) | 0.055 | 1.0 |
| NHL | bid | 80–95 | 154 | 9 | 5.8% | 100% | 89.6% | +10.39pp | +13.35% | degenerate all-win CI; n_fill=9 | 0.0025 | 0.19 |
| NCAAB | bid1c | 65–80 | 488 | 109 | 22.3% | 78.0% | 73.6% | +4.42pp | +8.17% | [3.7%, 17.0%] (game CI [−3.4%, 18.1%]) | 0.092 | 1.0 |

All other G1 cells are negative or span zero (NHL 35–65c bid −100% on 8 fills; NBA all negative). The NHL 80–95c row is the same n_fill=9 cell flagged as small-sample noise in study 0022; its bootstrap CI is degenerate because all 9 fills won. **No adequately powered maker cell survives multiplicity or game clustering.**

G2 full F3 panel OOS h90 (13 ET dates, real quotes, same strict rule):

| Sport | Limit | Band | n | n_fill | fill rate | E[y\|fill] | E[y] | adverse | ROI_fill | date CI | game CI | p | q_BH |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| NBA | bid | ALL35–95 | 11,736 | 1,443 | 12.3% | 72.3% | 79.7% | −7.41pp | −3.70% | [−7.7%, −1.1%] | [−6.8%, −0.4%] | 0.98 | 1.0 |
| NCAAB | bid | ALL35–95 | 6,551 | 807 | 12.3% | 65.8% | 74.9% | −9.07pp | −0.65% | [−8.4%, +4.6%] | [−6.7%, +6.2%] | 0.56 | 1.0 |
| NHL | bid | ALL35–95 | 1,440 | 70 | 4.9% | 72.9% | 80.4% | −7.49pp | +2.86% | [−10.4%, +13.6%] | [−14.8%, +15.9%] | 0.39 | 1.0 |
| NHL | bid1c | ALL35–95 | 1,440 | 199 | 13.8% | 78.4% | 80.4% | −1.96pp | +3.22% | [−2.7%, +6.6%] | [−4.7%, +9.2%] | 0.20 | 1.0 |
| NHL | bid1c | 80–95 | 829 | 96 | 11.6% | 92.7% | 90.8% | +1.88pp | +5.53% | [+1.0%, +10.7%] | [−1.1%, +11.0%] | 0.045 | 1.0 |
| NHL | bid | 80–95 | 829 | 26 | 3.1% | 96.2% | 90.8% | +5.32pp | +10.77% | [−6.1%, +17.6%] | [−0.05%, +17.2%] | 0.075 | 1.0 |

Full-panel (19-date) robustness diagnostic ALL sports bid ALL35–95: **−2.37%** (n_fill=3,174, date CI [−4.2%, −0.2%], adverse −7.58pp); h60 −1.35%, h180 −1.89%. The NHL 80–95c positive cells are small (26–96 fills), have game-cluster CIs at or below zero, and fail q_BH=1.0. **No certified maker edge.**

### 4c. OOS calibration by ask band and side (h90 OOS, 13 dates, exact real asks)

| Side | Ask band | n | n_dates | mean ask | realized hit | hit − ask pp | flat-$1 post-fee ROI | Brier |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| YES | 35–65c | 1,388 | 13 | 0.4883 | 0.4805 | −0.78 | −6.01% | 0.2377 |
| YES | 65–80c | 2,460 | 13 | 0.7423 | 0.7512 | +0.90 | −0.96% | 0.1862 |
| YES | 80–95c | 3,750 | 13 | 0.8822 | 0.8725 | −0.96 | −2.38% | 0.1093 |
| NO | 35–65c | 1,385 | 13 | 0.5171 | 0.5090 | −0.81 | −5.88% | 0.2374 |
| NO | 65–80c | 3,350 | 13 | 0.7426 | 0.7519 | +0.94 | −0.92% | 0.1858 |
| NO | 80–95c | 7,217 | 13 | 0.8864 | 0.8801 | −0.63 | −1.95% | 0.1038 |

- Realized hit tracks the ask within ±1.0pp in every band; the two small positive gaps (65–80c, +0.9pp) are not significant (p_gap >= 0.20) and post-fee ROI is still negative. Price is well calibrated; fees + spread remove any no-selection edge. Pooled h90 ALL OOS: n=41,290, mean ask 0.5077, hit 0.4989, Brier 0.1328.

### 4d. Near-miss lines and inverse side (G7, OOS h90, ALL sports)

| Cell | n | mean ask | hit | hit − ask pp | flat-$1 ROI | date CI |
|---|---:|---:|---:|---:|---:|---|
| main YES | 6,414 | 0.3248 | 0.3112 | −1.36 | −13.55% | [−17.4%, −9.2%] |
| near-miss YES | 7,041 | 0.4080 | 0.3944 | −1.35 | −12.66% | [−16.2%, −8.7%] |
| main NO (inverse) | 6,408 | 0.6901 | 0.6880 | −0.21 | −3.94% | [−6.5%, −1.9%] |
| near-miss NO (inverse) | 7,036 | 0.6074 | 0.6043 | −0.31 | −5.47% | [−8.0%, −2.6%] |
| paired hit diff near−main YES | 13,455 | — | — | +8.32pp | — | [+6.2, +9.9]pp (p=0.005, q=0.19) |
| paired hit diff near−main NO | 13,444 | — | — | −8.37pp | — | [−9.9, −6.0]pp (p=0.005, q=0.19) |
| paired **gap** diff near−main YES | 13,455 | — | — | **+0.00pp** | — | [−0.8, +0.9]pp (p=0.98) |
| paired **gap** diff near−main NO | 13,444 | — | — | **−0.10pp** | — | [−1.1, +0.9]pp (p=0.85) |

- The raw hit-rate contrast is fully explained by price-level composition: main rungs are lower-priced (mean ask 0.325 YES vs 0.408 near-miss). On the economically relevant hit−ask gap the difference is 0.00pp (YES) and −0.10pp (NO), both insignificant. Full 19-date robustness gap diff: YES −0.17pp (p=0.72), NO +0.04pp (p=0.91).
- Exact same-ticker inverse check (20,356 paired YES/NO tickers at h90): hit_yes + hit_no = 1 identically; mean ask 0.394 YES vs 0.623 NO; paired ROI −6.14% YES vs −3.33% NO. The inverse side pays the spread plus a second taker fee and does not rescue the family.

## 5. Multiple-testing ledger and gates

- **Ledger rows:** 139 total (112 formal; 27 diagnostic). By variant (tested / formal): G1 24/24; G2 28/24; G3 24/24; G4 15/12; G5 8/8; G6 23/12; G7 11/8; OOS ask-band calibration 6/0. BH and Holm adjustment was applied across all 112 formal cells.
- **Formal cells with BH q <= 0.05:** 0. **Holm p <= 0.05:** 0. **Certified edges:** 0.
- **Nominal smallest p-values (all fail after multiplicity and/or power):** G1 shadow NHL bid 80–95c p=0.0025, q=0.19 (n_fill=9 < 30, degenerate CI); G7 paired hit diff p=0.005, q=0.19 (price-composition artifact; gap diff p=0.98/0.85); G2 OOS NHL bid1c 80–95c p=0.045, q=1.0 (n_fill=96, game CI spans zero); G1 NCAAB bid 65–80c conservative p=0.055, q=1.0 (game CI spans zero).
- **Certification gate used (fail-closed):** positive OOS flat-$1 ROI/maker fill ROI, both date- and game-cluster 95% CI lower bounds > 0, BH q <= 0.05, Holm p <= 0.05, adequate power (maker n_fill >= 30; taker n >= 20 and >= 3 dates) and no contradiction from adjacent cells/robustness panels. No cell passes.
- **Frozen evaluator:** 7 variant-level rows appended to the canonical `experiment_log.jsonl` (G1 shadow maker fills at bid n=865; G2 full-F3 OOS maker fills at bid n=2,320; G3–G7 pooled OOS h90 taker n=41,290), all status=discard.
- **Blind recompute:** `REPRO_OK_NO_EDGE` on the headline OOS h90 ALL taker cell (n=41,290): n, hit_rate 0.49886, Brier 0.13277 and flat-$1 post-fee ROI −0.09562 all reproduced exactly (max abs diff 0.0; split status CLEAN, dates 2026-12-09..2026-12-26); `brier_skill_vs_market` = −0.0358 (model does not beat market price; promotion_edge FAIL). No edge.
- **Verdict:** EDGE=False, DEPLOYABLE_FIX=False. No live model change, no bet.

## 6. Why the family missed / next action

- The family remains a dead end on available data: real Kalshi asks are calibrated within ~1pp, taker fees+spread make all price-only/feature-conditioned rules negative, maker fills are adversely selected at bid/1+1c (E[y|fill] below E[y] by up to −9pp in powered cells), wider spreads are worse, horizon timing is flat-to-negative, and near-miss/inverse rungs have identical hit-minus-ask gaps.
- The family ledger already flags RETIRED_DEAD_END (previous 910 versions, dead-end rate 0.86, best forward t=null). G1–G7 add 7 more variants with no certified edge; consistent with retirement.
- **Next:** do not allocate more compute to microstructure RFQ timing on this quote panel. Revisit only if a richer dataset becomes available (public trade tape for maker-vs-taker realized returns, orderbook depth/refresh history, sub-snapshot crossing observations, or multi-season quote history). Until then, reallocate to live OOS candidates outside this family.

## 7. Files and disk hygiene

All artifacts under `research/freebuff_runs/`; report, metrics JSON, ledger CSV and variant summary CSV were verified untracked (`git ls-files --error-unmatch`) before writing; no commit/push. Temporary raw prediction CSVs were deleted after logging/blind recompute; the 11 MB intermediate panel parquet and duckdb temp dir were deleted after evaluation (the builder script regenerates it). No shared input parquet was modified or deleted.

| Artifact | Purpose |
|---|---|
| `FBQ-FS-20261229-1534-0094_microstructure_rfq_timing.md` | This report |
| `FBQ-FS-20261229-1534-0094_microstructure_rfq_timing.json` | Compact final metrics JSON |
| `FBQ-FS-20261229-1534-0094_multiple_testing_ledger.csv` | All 139 tested cells, BH/Holm adjusted |
| `FBQ-FS-20261229-1534-0094_variant_summary.csv` | Per-variant summary (7 variants + calibration) |
| `fbq_fs_20261229_1534_0094_work/build_full_f3_panel.py` | Read-only full F3 panel builder |
| `fbq_fs_20261229_1534_0094_work/test_variants.py` | Variants G1–G7 + calibration + leakage checks + ledger |
| `fbq_fs_20261229_1534_0094_work/finalize.py` | Variant summary, frozen-evaluator logging, blind recompute, metrics JSON |
| `fbq_fs_20261229_1534_0094_work/variant_results.json` | Compact per-cell results |
| `fbq_fs_20261229_1534_0094_work/full_f3_panel_summary.json` | Panel coverage summary |
| `fbq_fs_20261229_1534_0094_work/full_f3_coverage_by_date_sport.csv` | Date/sport coverage table |
| `fbq_fs_20261229_1534_0094_work/final/blind_recompute.json` | Blind recompute record |
| `fbq_fs_20261229_1534_0094_work/final/claimed_metrics.json` | Numeric claims used for blind recompute |

## 8. Six-line summary

1. Verdict: NO EDGE; EDGE=False; no live model change and no bet; family stays RETIRED_DEAD_END.
2. Seven new walk-forward variants G1–G7 tested for microstructure_rfq_timing (ALL) on real Kalshi quotes; 139 ledger rows, 112 formal cells, 0 BH/Holm significant.
3. CoS-064 maker simulator on shadow_sim.parquet + full 19-date quote_time_log panel: adverse selection −2pp to −9pp in powered cells; nominal positives only tiny/degenerate (NHL bid 80–95c n_fill=9) or fail game clustering/BH (NCAAB 65–80c +12.17%, q=1.0; NHL bid1c 80–95c +5.53%, q=1.0).
4. OOS real-ask calibration tight (hit tracks ask within ±1pp; pooled gap −0.88pp, Brier 0.1328) and all taker rules lose after fees (flat-$1 ROI −7% to −12% across horizons/spreads; one-contract −4.3% to −4.5%).
5. Near-miss + inverse side: raw hit diff is price-composition only; hit−ask gap diff +0.00pp YES / −0.10pp NO (p=0.98/0.85); exact same-ticker inverse negative on both sides.
6. Hygiene: frozen-evaluator 7 rows logged to canonical experiment_log.jsonl, blind recompute REPRO_OK_NO_EDGE, ET dates only, full 21-date/61k-leg coverage, all data <= 2026-12-26, temp prediction dumps deleted, no SQLite/live/credential/git-mutation actions.
