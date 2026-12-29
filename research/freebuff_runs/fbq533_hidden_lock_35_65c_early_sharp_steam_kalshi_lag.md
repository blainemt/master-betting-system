# FBQ-533 — Hidden Locks (35-65c): Early Opening-to-Midday Sharp-Book Steam Trajectory Where Kalshi Orderbooks Lag by >=3c..>=5c

- Study: **FBQ-533**; generated: 2026-12-25T04:52:06; seed: 533; bootstrap B: 2000.
- Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## 1. Data & coverage

- F3 global audit: **50,257** unique real-Kalshi tickers over **20** ET dates (2026-12-03..2026-12-25); settled legs **28,903** over **19** ET dates; 15+ date / 23k+ leg gate=**True**.
- F3 early-window entry panel (T-12h..T-1h, nearest T-5h; side ask 35-65c, spread<=0.05): rows=78,440, tickers=39,220, dates=19, settled=48,766, valid opening lag pairs=59,488, DNP excluded rows=444.
- Historical F1/F2 early-steam panel from read-only `data/odds_hist.db` prop_lines: matched contract rows=NBA=1,197, NFL=1,539, NHL=755; 35-65c side band rows=6,918. Matched early-snapshot contracts by season: {"NBA_contracts": 73943, "NBA_matched": 1197, "NBA_matched_by_season": {"2025-26": 750, "2024-25": 447}, "NFL_contracts": 16396, "NFL_matched": 1539, "NFL_matched_by_season": {"2025-26": 1513, "2024-25": 26}, "NHL_contracts": 9020, "NHL_matched": 755, "NHL_matched_by_season": {"2025-26": 485, "2024-25": 270}}.
- CoS-064 guardrails: (1) zero `translated_main_fair` rows used (file has 631421 banned rows); real-vig consensus and real Kalshi asks only; (2) ET `slate_date` from UTC->America/New_York everywhere; Nov 28-29 excluded; full 15+ ET-date / 23k+ leg F3 gate; (3) maker claims use `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (raw shadow_quotes.db not touched).

## 2. Features & models

- Early sharp-book steam trajectory (strictly pre-tip causal): opening consensus de-vig probability (>T-12h), midday/early-afternoon entry consensus (T-12h..T-1h, target T-5h), latest pre-tip close; steam = midday - opening, steam velocity per hour, late confirmation move, cross-book agreement, book count, dispersion, ET morning/early-afternoon flag.
- `M_CLOSE`: logistic recalibration of B1_market_close; `M_STEAM`: adds signed steam, velocity and late move; `M_T2735U`: creative interaction features (steam x morning, steam x late, steam x log books, steam x agreement, dispersion, line).
- B1_market_close: F1/F2 = real-vig consensus closing probability; F3 = latest pre-tip real Kalshi mid; taker ROI on real Kalshi asks with exact ceil fee; F3 arms EDGE/LAG/MORNING_LAG/KSTEAM at >=3c, >=4c, >=5c.

## 3. F1/F2 OOS walk-forward results vs B1_market_close

dBrier/dLogLoss > 0 means model beats B1_market_close. Full formal cells are in the metrics JSON.

| fold | group | model | arm | n | dBrier | dBrier CI(gid) | dLogLoss | q_gid |
|---|---|---|---|---|---|---|---|---|
| F2 | ALL | M_CLOSE | BAND_ALL | 5446 | -0.0001 | [-0.0006, 0.0005] | -0.0001 | 0.9091 |
| F2 | ALL | M_CLOSE | STEAM_GE3 | 352 | -0.0002 | [-0.0021, 0.0018] | -0.0003 | 0.9091 |
| F2 | ALL | M_CLOSE | STEAM_GE4 | 196 | 0.0003 | [-0.0026, 0.0030] | 0.0009 | 0.9041 |
| F2 | ALL | M_CLOSE | STEAM_GE5 | 120 | 0.0024 | [-0.0015, 0.0061] | 0.0054 | 0.4089 |
| F2 | ALL | M_CLOSE | MORNING_STEAM_GE3 | 346 | -0.0004 | [-0.0024, 0.0015] | -0.0008 | 0.8369 |
| F2 | ALL | M_STEAM | BAND_ALL | 5446 | -0.0016 | [-0.0028, -0.0005] | -0.0034 | 0.0116 |
| F2 | ALL | M_STEAM | STEAM_GE3 | 352 | -0.0082 | [-0.0161, -0.0008] | -0.0170 | 0.0888 |
| F2 | ALL | M_STEAM | STEAM_GE4 | 196 | -0.0090 | [-0.0194, 0.0014] | -0.0190 | 0.2053 |
| F2 | ALL | M_STEAM | STEAM_GE5 | 120 | -0.0098 | [-0.0227, 0.0030] | -0.0201 | 0.3146 |
| F2 | ALL | M_STEAM | MORNING_STEAM_GE3 | 346 | -0.0080 | [-0.0158, -0.0005] | -0.0166 | 0.1103 |
| F2 | ALL | M_T2735U | BAND_ALL | 5446 | -0.0030 | [-0.0048, -0.0014] | -0.0068 | 0.0087 |
| F2 | ALL | M_T2735U | STEAM_GE3 | 352 | -0.0290 | [-0.0483, -0.0112] | -0.0683 | 0.0046 |
| F2 | ALL | M_T2735U | STEAM_GE4 | 196 | -0.0367 | [-0.0659, -0.0089] | -0.0904 | 0.0274 |
| F2 | ALL | M_T2735U | STEAM_GE5 | 120 | -0.0484 | [-0.0931, -0.0044] | -0.1224 | 0.0832 |
| F2 | ALL | M_T2735U | MORNING_STEAM_GE3 | 346 | -0.0276 | [-0.0477, -0.0098] | -0.0654 | 0.0150 |
| F2 | NBA | M_CLOSE | BAND_ALL | 1470 | -0.0006 | [-0.0026, 0.0014] | -0.0012 | 0.7706 |
| F2 | NBA | M_CLOSE | STEAM_GE3 | 168 | -0.0022 | [-0.0077, 0.0038] | -0.0044 | 0.7276 |
| F2 | NBA | M_CLOSE | STEAM_GE4 | 86 | -0.0033 | [-0.0137, 0.0060] | -0.0065 | 0.7449 |
| F2 | NBA | M_CLOSE | STEAM_GE5 | 40 | 0.0097 | [-0.0044, 0.0237] | 0.0210 | 0.3402 |
| F2 | NBA | M_CLOSE | MORNING_STEAM_GE3 | 166 | -0.0026 | [-0.0084, 0.0035] | -0.0055 | 0.6394 |
| F2 | NBA | M_STEAM | BAND_ALL | 1470 | -0.0039 | [-0.0074, -0.0006] | -0.0078 | 0.0813 |
| F2 | NBA | M_STEAM | STEAM_GE3 | 168 | -0.0113 | [-0.0206, -0.0025] | -0.0233 | 0.0380 |
| F2 | NBA | M_STEAM | STEAM_GE4 | 86 | -0.0134 | [-0.0288, 0.0003] | -0.0282 | 0.1358 |
| F2 | NBA | M_STEAM | STEAM_GE5 | 40 | -0.0135 | [-0.0318, 0.0054] | -0.0266 | 0.3533 |
| F2 | NBA | M_STEAM | MORNING_STEAM_GE3 | 166 | -0.0112 | [-0.0210, -0.0024] | -0.0231 | 0.0380 |
| F2 | NBA | M_T2735U | BAND_ALL | 1470 | -0.0064 | [-0.0110, -0.0021] | -0.0172 | 0.0116 |
| F2 | NBA | M_T2735U | STEAM_GE3 | 168 | -0.0326 | [-0.0641, -0.0045] | -0.1031 | 0.0671 |
| F2 | NBA | M_T2735U | STEAM_GE4 | 86 | -0.0471 | [-0.1056, 0.0024] | -0.1647 | 0.1476 |
| F2 | NBA | M_T2735U | STEAM_GE5 | 40 | -0.1015 | [-0.2209, -0.0088] | -0.3561 | 0.0832 |
| F2 | NBA | M_T2735U | MORNING_STEAM_GE3 | 166 | -0.0292 | [-0.0625, -0.0018] | -0.0966 | 0.1088 |
| F2 | NFL | M_CLOSE | BAND_ALL | 3006 | -0.0009 | [-0.0018, 0.0000] | -0.0018 | 0.1467 |
| F2 | NFL | M_CLOSE | STEAM_GE3 | 160 | -0.0022 | [-0.0060, 0.0020] | -0.0045 | 0.5175 |
| F2 | NFL | M_CLOSE | STEAM_GE4 | 96 | -0.0023 | [-0.0079, 0.0032] | -0.0048 | 0.6859 |
| F2 | NFL | M_CLOSE | STEAM_GE5 | 70 | -0.0021 | [-0.0099, 0.0059] | -0.0045 | 0.8040 |
| F2 | NFL | M_CLOSE | MORNING_STEAM_GE3 | 156 | -0.0018 | [-0.0054, 0.0021] | -0.0037 | 0.6387 |
| F2 | NFL | M_STEAM | BAND_ALL | 3006 | -0.0050 | [-0.0087, -0.0012] | -0.0117 | 0.0380 |
| F2 | NFL | M_STEAM | STEAM_GE3 | 160 | -0.0100 | [-0.0336, 0.0137] | -0.0214 | 0.6859 |
| F2 | NFL | M_STEAM | STEAM_GE4 | 96 | -0.0142 | [-0.0471, 0.0183] | -0.0307 | 0.6651 |
| F2 | NFL | M_STEAM | STEAM_GE5 | 70 | -0.0129 | [-0.0552, 0.0292] | -0.0286 | 0.7655 |
| F2 | NFL | M_STEAM | MORNING_STEAM_GE3 | 156 | -0.0090 | [-0.0330, 0.0156] | -0.0193 | 0.6983 |
| F2 | NFL | M_T2735U | BAND_ALL | 3006 | -0.0047 | [-0.0086, -0.0006] | -0.0114 | 0.0880 |
| F2 | NFL | M_T2735U | STEAM_GE3 | 160 | -0.0109 | [-0.0375, 0.0150] | -0.0247 | 0.6952 |
| F2 | NFL | M_T2735U | STEAM_GE4 | 96 | -0.0165 | [-0.0564, 0.0223] | -0.0378 | 0.6859 |
| F2 | NFL | M_T2735U | STEAM_GE5 | 70 | -0.0071 | [-0.0595, 0.0397] | -0.0198 | 0.8935 |
| F2 | NFL | M_T2735U | MORNING_STEAM_GE3 | 156 | -0.0104 | [-0.0374, 0.0171] | -0.0238 | 0.6863 |
| F2 | NHL | M_CLOSE | BAND_ALL | 970 | -0.0000 | [-0.0000, 0.0000] | -0.0000 | 0.6601 |
| F2 | NHL | M_CLOSE | STEAM_GE3 | 24 | -0.0000 | [-0.0000, 0.0000] | -0.0000 | 0.6952 |
| F2 | NHL | M_CLOSE | MORNING_STEAM_GE3 | 24 | -0.0000 | [-0.0000, 0.0000] | -0.0000 | 0.6952 |
| F2 | NHL | M_STEAM | BAND_ALL | 970 | -0.0017 | [-0.0041, 0.0008] | -0.0034 | 0.3575 |
| F2 | NHL | M_STEAM | STEAM_GE3 | 24 | -0.0072 | [-0.0454, 0.0246] | -0.0152 | 0.8549 |
| F2 | NHL | M_STEAM | MORNING_STEAM_GE3 | 24 | -0.0072 | [-0.0454, 0.0246] | -0.0152 | 0.8549 |
| F2 | NHL | M_T2735U | BAND_ALL | 970 | -0.0017 | [-0.0042, 0.0007] | -0.0035 | 0.3533 |
| F2 | NHL | M_T2735U | STEAM_GE3 | 24 | -0.0069 | [-0.0460, 0.0256] | -0.0147 | 0.8562 |
| F2 | NHL | M_T2735U | MORNING_STEAM_GE3 | 24 | -0.0069 | [-0.0460, 0.0256] | -0.0147 | 0.8562 |

Passing F1/F2 cells (both Brier and log-loss, clustered 95% CI>0, BH q<=0.05): **0**.

## 4. F3 Dec-2026 real Kalshi asks: taker and fill-conditional maker

| group | arm | n | dates | hit | mean ask | taker ROI ceil | ROI CI(gid) | dBrier |
|---|---|---|---|---|---|---|---|---|
| ALL | BAND_ALL | 3300 | 18 | 0.4782 | 0.4921 | -0.0663 | [-0.0759, -0.0572] | -0.0341 |
| ALL | EDGE_3 | 1447 | 18 | 0.5722 | 0.5688 | -0.0282 | [-0.0852, 0.0280] | -0.0390 |
| ALL | EDGE_4 | 1426 | 18 | 0.5743 | 0.5694 | -0.0256 | [-0.0814, 0.0344] | -0.0395 |
| ALL | EDGE_5 | 1406 | 18 | 0.5718 | 0.5699 | -0.0305 | [-0.0901, 0.0281] | -0.0402 |
| ALL | LAG_3 | 730 | 17 | 0.4849 | 0.5185 | -0.0996 | [-0.1909, -0.0115] | -0.0539 |
| ALL | LAG_4 | 531 | 17 | 0.4746 | 0.5185 | -0.1187 | [-0.2251, -0.0154] | -0.0718 |
| ALL | LAG_5 | 413 | 17 | 0.4843 | 0.5205 | -0.1040 | [-0.2207, 0.0171] | -0.0786 |
| ALL | MORNING_LAG_3 | 487 | 16 | 0.4949 | 0.5144 | -0.0740 | [-0.1855, 0.0342] | -0.0581 |
| ALL | MORNING_LAG_4 | 359 | 16 | 0.4735 | 0.5130 | -0.1116 | [-0.2426, 0.0195] | -0.0799 |
| ALL | MORNING_LAG_5 | 276 | 16 | 0.5000 | 0.5158 | -0.0669 | [-0.2294, 0.0951] | -0.0856 |
| ALL | KSTEAM_3 | 431 | 17 | 0.4687 | 0.4787 | -0.0602 | [-0.1853, 0.0605] | -0.0623 |
| ALL | KSTEAM_4 | 280 | 17 | 0.4714 | 0.4792 | -0.0557 | [-0.2053, 0.0946] | -0.0728 |
| ALL | KSTEAM_5 | 207 | 16 | 0.4589 | 0.4753 | -0.0734 | [-0.2578, 0.1059] | -0.0729 |

F3 taker ROI pass cells (n_dates>=15, CI>0, BH q<=0.05): **0**; F3 calibration pass cells vs B1_market_close: **0**.
- Guardrail-3 maker fill-conditional simulation via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: available=True, band_rows=1263, dates=10 (<15 diagnostic=True), cells=86; maker pass cells=0.

| group | arm | posting | n | n_fill | y_all | y_fill | adverse_vs_all | ROI fill ceil |
|---|---|---|---|---|---|---|---|---|
| ALL | BAND_ALL | bid | 1263 | 254 | 0.4877 | 0.5079 | 0.0201 | 0.0266 |
| ALL | BAND_ALL | bid1c | 1263 | 370 | 0.4877 | 0.4919 | 0.0042 | -0.0028 |
| ALL | EDGE_3 | bid | 572 | 120 | 0.5192 | 0.5583 | 0.0391 | 0.0346 |
| ALL | EDGE_3 | bid1c | 572 | 168 | 0.5192 | 0.5298 | 0.0105 | -0.0361 |
| ALL | EDGE_4 | bid | 564 | 120 | 0.5213 | 0.5583 | 0.0371 | 0.0346 |
| ALL | EDGE_4 | bid1c | 564 | 167 | 0.5213 | 0.5329 | 0.0117 | -0.0303 |
| ALL | EDGE_5 | bid | 555 | 120 | 0.5189 | 0.5583 | 0.0394 | 0.0346 |
| ALL | EDGE_5 | bid1c | 555 | 165 | 0.5189 | 0.5333 | 0.0144 | -0.0322 |
| ALL | LAG_3 | bid | 357 | 85 | 0.4566 | 0.5294 | 0.0728 | 0.0763 |
| ALL | LAG_3 | bid1c | 357 | 115 | 0.4566 | 0.5391 | 0.0825 | 0.0755 |
| ALL | LAG_4 | bid | 273 | 73 | 0.4505 | 0.5342 | 0.0837 | 0.0915 |
| ALL | LAG_4 | bid1c | 273 | 96 | 0.4505 | 0.5521 | 0.1015 | 0.1016 |
| ALL | LAG_5 | bid | 224 | 61 | 0.4688 | 0.5738 | 0.1050 | 0.1741 |
| ALL | LAG_5 | bid1c | 224 | 77 | 0.4688 | 0.5974 | 0.1287 | 0.1865 |
| ALL | MORNING_LAG_3 | bid | 228 | 61 | 0.4605 | 0.5902 | 0.1296 | 0.1944 |
| ALL | MORNING_LAG_3 | bid1c | 228 | 74 | 0.4605 | 0.5811 | 0.1206 | 0.1682 |
| ALL | MORNING_LAG_4 | bid | 177 | 52 | 0.4520 | 0.5962 | 0.1442 | 0.2100 |
| ALL | MORNING_LAG_4 | bid1c | 177 | 61 | 0.4520 | 0.6066 | 0.1546 | 0.2195 |
| ALL | MORNING_LAG_5 | bid | 141 | 42 | 0.4894 | 0.6667 | 0.1773 | 0.3612 |
| ALL | MORNING_LAG_5 | bid1c | 141 | 47 | 0.4894 | 0.6809 | 0.1915 | 0.3716 |
| ALL | KSTEAM_3 | bid | 192 | 29 | 0.5052 | 0.5172 | 0.0120 | 0.0345 |
| ALL | KSTEAM_3 | bid1c | 192 | 44 | 0.5052 | 0.5227 | 0.0175 | 0.0328 |
| ALL | KSTEAM_4 | bid | 115 | 25 | 0.5304 | 0.6000 | 0.0696 | 0.2010 |
| ALL | KSTEAM_4 | bid1c | 115 | 33 | 0.5304 | 0.5758 | 0.0453 | 0.1494 |
| ALL | KSTEAM_5 | bid | 85 | 19 | 0.5059 | 0.5263 | 0.0204 | 0.0277 |
| ALL | KSTEAM_5 | bid1c | 85 | 23 | 0.5059 | 0.4783 | -0.0276 | -0.0460 |

## 5. Multiplicity & gates

- Formal tests=247 (hist + F3 ROI/calibration + maker), B=2000 game- and ET-date-clustered bootstrap; BH<=0.05 gid=79, BH<=0.05 date=83, Holm<=0.05 gid=0.
- **EDGE gate -> FAIL**; **DEPLOYABLE FIX gate -> FAIL**.

## 6. Frozen evaluator + blind recompute

- Primary F3 variant `FBQ533_PRIMARY_EARLY_STEAM` rows=3300 dates=18; metrics={"n": 3300.0, "n_priced": 3300.0, "hit_rate": 0.478182, "roi_pre_fee": -0.034458, "roi_post_fee": -0.072105, "p_value_roi_post_fee_le0": 1.0, "brier_model": 0.269607, "brier_market": 0.237025, "brier_skill_vs_market": -0.137465, "log_loss": 0.756992}; error=None.
- blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 3300, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 3300.0, "claimed": 3300.0, "units": "count", "recomputed": 3300, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.478182, "claimed": 0.478182, "units": "fraction", "recomputed": 0.47818182, "diff": -1.8e-07, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.072105, "claimed": -0.072105, "units": "fraction", "recomputed": -0.07210495, "diff": 5e-08, "status": "MATCH"}, {"claim_path": "brier_model", "metric": "brier_model", "claimed_raw": 0.269607, "claimed": 0.269607, "units": "fraction", "recomputed": 0.2696072, "diff": 2e-07, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3_oos)"]}. Temporary prediction dumps were deleted after the run.

## 7. Limitations & disclosures

- Historical early snapshots (>T-1h) in read-only data/odds_hist.db are sparse: most prop_lines rows are ~9 minutes pre-tip; matched early-trajectory contracts exist only in 2024-25 and 2025-26 (zero matched rows in 2023-24), so the fixed F1 fold (train 2023-24) is not estimable and is reported as skipped; F2 uses the available 2024-25 training rows. Disclosed per-sport counts in data_coverage.
- F3 sharp-book consensus is absent from odds_hist.db after the recorded seasons; the F3 steam proxy uses the causal pre-tip quote_time_log model_p trajectory alongside real Kalshi ask/mid movement (disclosed proxy, not a sportsbook quote).
- Maker fill-conditional simulation uses fbq404_work/shadow_sim.parquet covering fewer than 15 ET dates, so maker ROI/AS cells are diagnostic only and cannot satisfy the 15+ ET-date gate.
- F3 DNP exclusion depends on box-score player-name matching; unmapped names are retained (NCAAB totals/spreads/games have no DNP filter).
- DuckDB/NumPy/SciPy local compute only; zero translated_main_fair rows; zero live wiring or trading API calls.
- Read-only SQLite only on `data/odds_hist.db` (URI mode=ro); no master.db/pm.db/snapshots.db; no live wiring/APIs/secrets/bets; no git commit or push.

## 8. Artifacts

- Script: `research/freebuff_runs/fbq533_hidden_lock_35_65c_early_sharp_steam_kalshi_lag.py`
- Report: `research/freebuff_runs/fbq533_hidden_lock_35_65c_early_sharp_steam_kalshi_lag.md`
- Metrics: `research/freebuff_runs/fbq533_hidden_lock_35_65c_early_sharp_steam_kalshi_lag.json`
- Findings append: `research/freebuff_runs/MASTER_FINDINGS.md`
- Shared read-only inputs: `research/freebuff_runs/maker_fill_simulator.py`, `research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `research/freebuff_runs/fs_nba_base.parquet`, `research/freebuff_runs/fs_nfl_contracts_features.parquet`, `research/freebuff_runs/fs_nhl_contracts_features.parquet`, `research/forward_tracker/results.jsonl`, `data/odds_hist.db`.
- Why it missed / Next hypothesis: see metrics JSON limitations; next test should extend early-window sharp snapshots where historical early quote coverage is thin.
