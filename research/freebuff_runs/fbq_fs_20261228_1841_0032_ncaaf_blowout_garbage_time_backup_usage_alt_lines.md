# FBQ-FS-20261228-1841-0032: NCAAF blowout garbage-time usage shifts for backups vs alt lines

**Verdict: INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Research only; no bets/orders/APIs/secrets; no SQLite opened; no live model code edited; no git commit/push.

## 0. Strongest counterargument first
- Local NCAAF data cover the 2026 season only (`data/raw/cfb/games.jsonl` 336 games, 316 completed; `data/raw/cfb/players.jsonl` 2026-10-27..2026-12-26), so fixed multi-season F1/F2 walk-forward folds cannot be run and official F3 `research/model_continuous/quote_time_log` / `research/forward_tracker/results.jsonl` has 0 NCAAF rows. Player props are main lines only (25 bowl events, 9 ET dates, 0 alternate player ladders). Any within-2026 diagnostic is single-season, bowl-heavy and non-promotable.
- Garbage-time participation is ex post: closing spreads already price blowout probability and teams pull starters differently; backup usage in blowouts is largely mechanical from the score state, not a pregame signal. No maker ROI claim is possible (shadow_sim has 0 NCAAF rows).

## 1. Data audit & guardrails
- `data/raw/cfb/games.jsonl`: rows=336, completed=316, seasons=[2026]; max fit/score date=2026-12-26; Nov 28-29 excluded.
- `data/raw/cfb/players.jsonl` panel rows=17504, events=261, ET dates=35; backup flags: pass=17152, rush=16611, rec=16213.
- PBP summary drives/plays: games=261, scrimmage plays=33483; GT primary = Q4+ with pre-play margin >= 21.
- quote_time_log: {'rows': 3432646, 'ncaaf_rows': 0}; results.jsonl: {'rows': 34399, 'ncaaf_rows': 0}.
- shadow_sim: {'NBA': 5536, 'NCAAB': 3889, 'NHL': 564} -> no NCAAF rows, no maker-ROI claim (guardrail 3).
- fs_parlay_legs: ncaaf_rows=n/a; translated_main_fair rows used=0 (zero-vig synthetic banned).
- event_odds close: 25 NCAAF bowl events (Dec 15-26, 9 ET dates); alternate_spreads/alternate_totals + main-line player props only.
- Kalshi ladder_log: raw rows=227025, valid pregame tight tickers=1258, events=26, ET dates=10, markets={'spread': 764, 'total': 494}. This is a bowl-only supplementary real-ask diagnostic, not official F3.

## 2. Mechanism: backup usage shifts in blowouts and garbage time
Ex-post diagnostic (game/ET-date clustered bootstrap, B=1000). Blowout = final abs margin >= 21; backup flag from strictly prior ET-date usage share (pass <0.30, rush <0.15, rec <0.10, or no prior games).

| test | n | blowout | non-blowout | delta | 95% CI | p |
|---|---:|---:|---:|---:|---|---:|
| backup_usage_share_rush | 522 | 0.5757 | 0.5211 | +0.0546 | [-0.0226, +0.1363] | 0.1918 |
| backup_usage_share_pass | 522 | 0.4664 | 0.4032 | +0.0632 | [-0.0349, +0.1573] | 0.2338 |
| backup_usage_share_rec | 520 | 0.5777 | 0.5676 | +0.0101 | [-0.0566, +0.0871] | 0.7872 |
| backup_carries_rush | 1602 | 4.1102 | 4.4145 | -0.3043 | [-0.8289, +0.1946] | 0.2737 |
| backup_attempts_pass | 469 | 11.5753 | 14.8233 | -3.2481 | [-5.5990, -0.8276] | 0.0060 |
| backup_receptions_rec | 1653 | 2.1486 | 2.2960 | -0.1474 | [-0.3382, +0.0427] | 0.1199 |
| team_gt_share_gt21q4 | 522 | 0.1917 | 0.0102 | +0.1815 | [+0.1632, +0.1973] | 0.0020 |
| team_gt_share_gt17q4 | 522 | 0.2075 | 0.0348 | +0.1727 | [+0.1549, +0.1899] | 0.0020 |
| team_gt_share_gt24q4 | 522 | 0.1423 | 0.0026 | +0.1397 | [+0.1189, +0.1595] | 0.0020 |
| team_gt_share_gt28q4 | 522 | 0.1131 | 0.0000 | +0.1131 | [+0.0907, +0.1336] | 0.0020 |
| team_gt_share_gt21q3 | 522 | 0.3025 | 0.0155 | +0.2871 | [+0.2530, +0.3231] | 0.0020 |
- GT-vs-full backup usage share: GT=0.7288 vs full=0.5659, delta=+0.1629 CI [+0.1141, +0.2086], p=0.0020, n=192.
- OOS logistic usage model (train ET<2026-12-01 -> test ET>=2026-12-01): n_test=749, Brier=0.0027 vs prior base 0.0027, logloss=0.0183 vs 0.0194.

## 3. Player props (main lines only): OOS, calibration, near-miss
- Panel rows=369; skipped={'player_unmatched': 25, 'dnp_or_missing_stat': 14, 'no_two_sided': 15}; split date=2026-12-22, n_train=176, n_test=193, test dates=5/4.

| variant | n | brier | logloss | ECE | reliability slope | hit |
|---|---:|---:|---:|---:|---:|---:|
| B1_MARKET | 193 | 0.2497 | 0.6926 | 0.0275 | 18.90937827399407 | 0.4819 |
| M_PRIOR | 193 | 0.3303 | 1.3447 | 0.2498 | 0.0007708293729900183 | 0.4819 |
| M_MARKET_BACKUP_BLOW | 193 | 0.2671 | 0.7284 | 0.1389 | 1.8342204873164103 | 0.4819 |
| M_MARKET_CAUSAL | 193 | 0.2760 | 0.7480 | 0.1612 | 0.4003276188632999 | 0.4819 |
- Real-ask edge>=0.03 ROI (M_PRIOR): n=170, ROI post-fee=-0.0978, CI [-0.2315, +0.0362], p=0.9001.
- Real-ask edge>=0.03 ROI (M_MARKET_BACKUP_BLOW): n=193, ROI post-fee=-0.1313, CI [-0.2673, -0.0009], p=0.9770.
- Real-ask edge>=0.03 ROI (M_MARKET_CAUSAL): n=193, ROI post-fee=-0.1313, CI [-0.2697, -0.0055], p=0.9780.
- Near-miss (exactly 0.5 from line) rate overall=0.0298; blowout=0.015748031496062992, non-blowout=0.0371900826446281; backup=0.018691588785046728, non-backup=0.03435114503816794.
- Mechanical inverse of near-miss over losses: n=4, hit=1.0000, post-fee ROI=0.8384 (ex-post selected, not tradable).

| p bin | n | mean pred | hit |
|---|---:|---:|---:|
| [0.5, 0.6) | 18 | 0.5785 | 0.3333 |
| [0.6, 0.7) | 175 | 0.6251 | 0.4971 |

## 4. Alt game lines (event_odds multi-book consensus & real Kalshi ladder)
- event_odds alt consensus rows=5327, split={'split_date': '2026-12-21', 'n_train': 2358, 'n_test': 2969}.
- alternate_totals: n=2792, hit=0.5383, mean market=0.4840; blowout hit=0.49015748031496065, market=0.485149139795989 (n_blowout=1016).
- alternate_spreads: n=2535, hit=0.5128, mean market=0.4963; blowout hit=0.5608695652173913, market=0.5039855151255451 (n_blowout=920).
- ex-post alt mechanism alternate_totals_blowout: delta hit-minus-market=-0.0776, CI [-0.2728, +0.1322], p=0.4396, n=2792 (not tradable).
- ex-post alt mechanism alternate_totals_exp_blowout: delta hit-minus-market=+0.1949, CI [+0.0380, +0.3604], p=0.0180, n=2792 (not tradable).
- ex-post alt mechanism alternate_spreads_blowout: delta hit-minus-market=+0.0633, CI [-0.2450, +0.3327], p=0.6673, n=2535 (not tradable).
- ex-post alt mechanism alternate_spreads_exp_blowout: delta hit-minus-market=+0.1929, CI [-0.0962, +0.5174], p=0.2018, n=2535 (not tradable).
- alt near-miss inverse mechanical: n=125, hit=0.8000, post-fee ROI=0.2879 (ex-post selected).

| alt variant | n | brier | logloss | ECE | hit |
|---|---:|---:|---:|---:|---:|
| B1_MARKET | 2969 | 0.1596 | 0.4819 | 0.0474 | 0.5173 |
| V_CAUSAL | 2969 | 0.2069 | 0.6371 | 0.1594 | 0.5173 |
- Alt real-ask edge>=0.03 ROI (V_CAUSAL): n=2510, ROI post-fee=-0.1627, CI [-0.2633, -0.0520], p=0.9980.
- Kalshi real ladder legs=1258, coverage=10 ET dates / 26 games; split={'split_date': '2026-12-18', 'n_train': 336, 'n_test': 922, 'train_dates': 4, 'test_dates': 6}.

| Kalshi variant | n | brier | logloss | ECE | reliability slope | hit |
|---|---:|---:|---:|---:|---:|---:|
| B1_MID | 922 | 0.1935 | 0.5662 | 0.0904 | 1.0779189740043074 | 0.4599 |
| V_CAUSAL | 922 | 0.2120 | 0.6280 | 0.1208 | 0.8724389235083778 | 0.4599 |
- Kalshi real-ask roi_edge03 ROI (V_CAUSAL): n=712, ROI post-fee=0.0127, CI [-0.1377, +0.1754], p=0.4346.
- Kalshi real-ask roi_edge05 ROI (V_CAUSAL): n=583, ROI post-fee=0.0161, CI [-0.1468, +0.2043], p=0.4206.
- Kalshi near-miss inverse rule (all): n=49, hit=0.5306, ROI post-fee=-0.0701, CI [-0.2021, +0.0399], p=0.8881.
- Kalshi near-miss inverse rule (spread): n=36, hit=0.5000, ROI post-fee=-0.1227, CI [-0.2434, -0.0420], p=0.9990.
- ex-post Kalshi mechanism spread_blowout: delta hit-minus-mid=+0.2594, CI [+0.1802, +0.3374], p=0.0020, n=764 (not tradable).
- ex-post Kalshi mechanism spread_exp_blowout: delta hit-minus-mid=+0.0853, CI [-0.1574, +0.2613], p=0.5115, n=764 (not tradable).
- ex-post Kalshi mechanism total_blowout: delta hit-minus-mid=-0.1322, CI [-0.3894, +0.1443], p=0.3536, n=494 (not tradable).
- ex-post Kalshi mechanism total_exp_blowout: delta hit-minus-mid=+0.2761, CI [+0.1012, +0.4558], p=0.0020, n=494 (not tradable).

| p bin | n | mean pred | hit |
|---|---:|---:|---:|
| [0.0, 0.1) | 200 | 0.0576 | 0.1600 |
| [0.1, 0.2) | 169 | 0.1468 | 0.2959 |
| [0.2, 0.3) | 120 | 0.2478 | 0.3917 |
| [0.3, 0.4) | 106 | 0.3454 | 0.5849 |
| [0.4, 0.5) | 86 | 0.4489 | 0.5930 |
| [0.5, 0.6) | 67 | 0.5485 | 0.6418 |
| [0.6, 0.7) | 59 | 0.6450 | 0.6780 |
| [0.7, 0.8) | 43 | 0.7497 | 0.7674 |
| [0.8, 0.9) | 39 | 0.8572 | 0.8974 |
| [0.9, 1.0) | 33 | 0.9428 | 0.9394 |

## 5. Frozen evaluator & blind recompute (Kalshi real-ask diagnostic)
- frozen_evaluator rows=922, variant=DIAG_KALSHI_CAUSAL, metrics={"n": 922, "brier": 0.2119612257196931, "brier_model": 0.2119612257196931, "brier_market": 0.1934872017353579, "brier_skill_vs_market": -0.09547930725466292, "log_loss": 0.6280373747414155, "ece_10bin": 0.12079345999099256, "roi_pre_fee": 0.25932542153106003, "roi_post_fee": 0.20029983113655728, "hit_rate": 0.4598698481561822, "p_value_roi_post_fee_le0": 0.0864567716141929}.
- Note: frozen_evaluator canonical ROI uses the market baseline price, not the real Kalshi ask; the real-ask edge ROI with exact ceil fee is reported in Section 4 and in the metrics JSON (CI crosses 0; no EDGE claim).
- blind_recompute={"result": "REPRO_OK_NO_EDGE", "label_sanity": "OK", "label_sanity_code": null, "label_check": {"label_sanity": "OK", "label_sanity_code": null, "promotion": null, "n": 922, "checked": true, "corr": 0.505225522166348, "brier": 0.1934872017353579, "brier_inverse": 0.44971279826464206, "std_p_mkt": 0.23359623751758626, "diagnostic": "label sanity OK: n=922, corr(p_mkt, y)=0.505226, brier(p_mkt, y)=0.193487, brier(1 - p_mkt, y)=0.449713", "groups": [{"scope": "market=spread", "label_sanity": "OK", "n": 561, "corr": 0.49059934075646766, "brier": 0.18778190730837788, "brier_inverse": 0.463503832442 (reproduction only; no promotion claimed).

## 6. Multiplicity, leakage checks & verdict
- Global formal tests=48 (including failures/diagnostics counted in ledger), BH<=0.05=18, Holm<=0.05=0; positive-ROI BH-significant cells=0.
- Leakage checks: all kickoff UTC converted to America/New_York ET slate_date; prior features use strictly earlier ET dates; Nov 28-29 excluded; no ex-post blowout/GT feature enters pregame models; translated_main_fair used=0; no train/test game overlap in chronological walk-forward.
- Verdict: **INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Fail-closed gates: F1/F2 multi-season NCAAF games/players/odds (2023-24..2025-26) absent locally; only 2026 season (data/raw/cfb/games.jsonl 336, data/raw/cfb/players.jsonl 2026-10-27..2026-12-26); official F3 research/model_continuous/quote_time_log and research/forward_tracker/results.jsonl NCAAF rows=0 (<15 ET dates, <23k legs); no NCAAF alternate player ladders (only main-line player props, 25 bowl events / 9 ET dates); Kalshi ladder diagnostic is bowl-only (9-10 ET dates, real KXNCAAFSPREAD/KXNCAAFTOTAL) and not the official research/model_continuous/quote_time_log and research/forward_tracker/results.jsonl F3 source; no maker-ROI claim: shadow_sim has 0 NCAAF rows; no translated_main_fair rows used.
- Strongest counterargument: blowout score state mechanically drives backup usage, closing spreads already price blowout risk, and local data cannot support multi-season OOS or official F3 coverage; no diagnostic cell clears BH/Holm with positive clustered-CI ROI after exact taker fees.

## 7. Artifacts
- Script: `research/freebuff_runs/fbq_fs_20261228_1841_0032_ncaaf_blowout_garbage_time_backup_usage_alt_lines.py`
- Metrics JSON: `research/freebuff_runs/fbq_fs_20261228_1841_0032_ncaaf_blowout_garbage_time_backup_usage_alt_lines.json`
- Report: `research/freebuff_runs/fbq_fs_20261228_1841_0032_ncaaf_blowout_garbage_time_backup_usage_alt_lines.md`
- Variant ledger CSV: `research/freebuff_runs/fbq_fs_20261228_1841_0032_ncaaf_blowout_garbage_time_backup_usage_alt_lines_variant_ledger.csv`
- Raw OOS prediction panel deleted after non-EDGE/INCONCLUSIVE verdict per disk hygiene; only compact JSON, MD, ledger CSV and script remain.
