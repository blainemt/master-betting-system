# FBQ-FS-20261229-0502-0056: NCAAF blowout garbage-time usage shifts for backups vs alt lines

**Verdict: INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Research only; no bets/orders/APIs/secrets; no SQLite opened; no live model code edited; no git commit/push.

## 0. Strongest counterargument first
- Local NCAAF data cover the 2026 season only (`data/raw/cfb/games.jsonl` 336 games, 316 completed; `data/raw/cfb/players.jsonl` panel ET 2026-10-27..2026-12-26), so fixed multi-season F1/F2 walk-forward folds cannot be run and official F3 `research/model_continuous/quote_time_log` / `research/forward_tracker/results.jsonl` has 0 NCAAF rows. Player props are main lines only (25 bowl events, 9 ET dates, 0 alternate player ladders). Any within-2026 diagnostic is single-season, bowl-heavy and non-promotable.
- Garbage-time participation is ex post: closing spreads already price blowout probability and teams pull starters differently; backup usage in blowouts is largely mechanical from the score state, not a pregame signal. No maker ROI claim is possible (shadow_sim has 0 NCAAF rows).

## 1. Data audit & guardrails
- `data/raw/cfb/games.jsonl`: rows=336, completed=316, seasons=[2026]; max fit/score date=2026-12-26; Nov 28-29 excluded.
- `data/raw/cfb/players.jsonl` panel rows=17504, events=261, ET dates=35; backup flags: pass=17152, rush=16611, rec=16213.
- PBP summary drives/plays: games=261, scrimmage plays=33483; GT primary = Q4+ with pre-play margin >= 21.
- quote_time_log: {'rows': 3432646, 'ncaaf_rows': 0}; results.jsonl: {'rows': 34399, 'ncaaf_rows': 0}.
- shadow_sim: {'NBA': 5536, 'NCAAB': 3889, 'NHL': 564} -> no NCAAF rows, no maker-ROI claim (guardrail 3).
- fs_parlay_legs: ncaaf_rows=n/a; translated_main_fair rows used=0 (zero-vig synthetic banned).
- event_odds close: 25 NCAAF bowl events (2026-12-15..2026-12-26, 9 ET dates); alternate_spreads/alternate_totals + main-line player props only.
- Kalshi ladder_log: raw rows=269871, valid pregame tight tickers=1862, events=26, ET dates=10, markets={'spread': 764, 'teamtotal': 604, 'total': 494}. This is a bowl-only supplementary real-ask diagnostic, not official F3.

## 2. Mechanism: backup usage shifts in blowouts and garbage time
Ex-post diagnostic (game/ET-date clustered bootstrap, B=1000). Blowout = final abs margin >= 21; backup flag from strictly prior ET-date usage share (pass <0.30, rush <0.15, rec <0.10, or no prior games).

| test | n | blowout | non-blowout | delta | 95% CI | p |
|---|---:|---:|---:|---:|---|---:|
| backup_usage_share_rush | 522 | 0.5757 | 0.5211 | +0.0546 | [-0.0242, +0.1389] | 0.2038 |
| backup_usage_share_pass | 522 | 0.4664 | 0.4032 | +0.0632 | [-0.0367, +0.1669] | 0.2178 |
| backup_usage_share_rec | 520 | 0.5777 | 0.5676 | +0.0101 | [-0.0581, +0.0889] | 0.8432 |
| backup_carries_rush | 1602 | 4.1102 | 4.4145 | -0.3043 | [-0.8217, +0.2466] | 0.2637 |
| backup_attempts_pass | 469 | 11.5753 | 14.8233 | -3.2481 | [-5.9590, -0.8826] | 0.0100 |
| backup_receptions_rec | 1653 | 2.1486 | 2.2960 | -0.1474 | [-0.3180, +0.0457] | 0.1439 |
| team_gt_share_gt21q4 | 522 | 0.1917 | 0.0102 | +0.1815 | [+0.1638, +0.1976] | 0.0020 |
| team_gt_share_gt17q4 | 522 | 0.2075 | 0.0348 | +0.1727 | [+0.1541, +0.1893] | 0.0020 |
| team_gt_share_gt24q4 | 522 | 0.1423 | 0.0026 | +0.1397 | [+0.1189, +0.1605] | 0.0020 |
| team_gt_share_gt28q4 | 522 | 0.1131 | 0.0000 | +0.1131 | [+0.0926, +0.1343] | 0.0020 |
| team_gt_share_gt21q3 | 522 | 0.3025 | 0.0155 | +0.2871 | [+0.2510, +0.3225] | 0.0020 |
- GT-vs-full backup usage share: GT=0.7288 vs full=0.5659, delta=+0.1629 CI [+0.1109, +0.2108], p=0.0020, n=192.
- OOS logistic usage model (train ET<2026-12-01 -> test ET>=2026-12-01): n_test=749, Brier=0.0027 vs prior base 0.0027, logloss=0.0183 vs 0.0194.

## 3. Player props (main lines only): OOS, calibration, near-miss
- Panel rows=369; skipped={'player_unmatched': 25, 'dnp_or_missing_stat': 14, 'no_two_sided': 15}; split date=2026-12-22, n_train=176, n_test=193, test dates=5/4.

| variant | n | brier | logloss | ECE | reliability slope | hit |
|---|---:|---:|---:|---:|---:|---:|
| B1_MARKET | 193 | 0.2497 | 0.6926 | 0.0275 | 18.909378273993504 | 0.4819 |
| M_PRIOR | 193 | 0.3303 | 1.3447 | 0.2498 | 0.0007708293729900752 | 0.4819 |
| M_MARKET_BACKUP_BLOW | 193 | 0.2671 | 0.7284 | 0.1389 | 1.8342204873164167 | 0.4819 |
| M_MARKET_CAUSAL | 193 | 0.2760 | 0.7480 | 0.1612 | 0.40032761886330276 | 0.4819 |
- Real-ask edge>=0.03 ROI (M_PRIOR): n=170, ROI post-fee=-0.0978, CI [-0.2380, +0.0376], p=0.9321.
- Real-ask edge>=0.03 ROI (M_MARKET_BACKUP_BLOW): n=193, ROI post-fee=-0.1313, CI [-0.2689, -0.0012], p=0.9780.
- Real-ask edge>=0.03 ROI (M_MARKET_CAUSAL): n=193, ROI post-fee=-0.1313, CI [-0.2649, -0.0135], p=0.9860.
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
- ex-post alt mechanism alternate_totals_blowout: delta hit-minus-market=-0.0776, CI [-0.2711, +0.1171], p=0.4276, n=2792 (not tradable).
- ex-post alt mechanism alternate_totals_exp_blowout: delta hit-minus-market=+0.1949, CI [+0.0422, +0.3601], p=0.0120, n=2792 (not tradable).
- ex-post alt mechanism alternate_spreads_blowout: delta hit-minus-market=+0.0633, CI [-0.2518, +0.3297], p=0.6474, n=2535 (not tradable).
- ex-post alt mechanism alternate_spreads_exp_blowout: delta hit-minus-market=+0.1929, CI [-0.0965, +0.5032], p=0.2258, n=2535 (not tradable).
- alt near-miss inverse mechanical: n=125, hit=0.8000, post-fee ROI=0.2879 (ex-post selected).

| alt variant | n | brier | logloss | ECE | hit |
|---|---:|---:|---:|---:|---:|
| B1_MARKET | 2969 | 0.1596 | 0.4819 | 0.0474 | 0.5173 |
| V_CAUSAL | 2969 | 0.2069 | 0.6371 | 0.1594 | 0.5173 |
- Alt real-ask edge>=0.03 ROI (V_CAUSAL): n=2510, ROI post-fee=-0.1627, CI [-0.2611, -0.0445], p=0.9920.
- Kalshi real ladder legs=1862, markets={'spread': 764, 'teamtotal': 604, 'total': 494}, coverage=10 ET dates / 26 games; split={'split_date': '2026-12-18', 'n_train': 505, 'n_test': 1357, 'train_dates': 4, 'test_dates': 6}.

| Kalshi variant | n | brier | logloss | ECE | reliability slope | hit |
|---|---:|---:|---:|---:|---:|---:|
| B1_MID | 1357 | 0.1849 | 0.5481 | 0.0805 | 1.0095721737829069 | 0.4989 |
| V_CAUSAL | 1357 | 0.2099 | 0.6370 | 0.1230 | 0.7985589816198847 | 0.4989 |
- Kalshi real-ask roi_edge03 ROI (V_CAUSAL): n=1121, ROI post-fee=-0.0195, CI [-0.2049, +0.1570], p=0.5804.
- Kalshi real-ask roi_edge05 ROI (V_CAUSAL): n=960, ROI post-fee=0.0031, CI [-0.1757, +0.2062], p=0.4745.
- Kalshi near-miss inverse rule (all): n=92, hit=0.5000, ROI post-fee=-0.0988, CI [-0.1861, -0.0166], p=0.9940.
- Kalshi near-miss inverse rule (spread): n=36, hit=0.5000, ROI post-fee=-0.1227, CI [-0.2368, -0.0382], p=0.9980.
- Kalshi near-miss inverse rule (teamtotal): n=43, hit=0.4651, ROI post-fee=-0.1336, CI [-0.2668, +0.0052], p=0.9710.
- ex-post Kalshi mechanism spread_blowout: delta hit-minus-mid=+0.2594, CI [+0.1790, +0.3326], p=0.0020, n=764 (not tradable).
- ex-post Kalshi mechanism spread_exp_blowout: delta hit-minus-mid=+0.0853, CI [-0.1316, +0.2686], p=0.4595, n=764 (not tradable).
- ex-post Kalshi mechanism total_blowout: delta hit-minus-mid=-0.1322, CI [-0.3817, +0.1259], p=0.3217, n=494 (not tradable).
- ex-post Kalshi mechanism total_exp_blowout: delta hit-minus-mid=+0.2761, CI [+0.0926, +0.4486], p=0.0020, n=494 (not tradable).
- ex-post Kalshi mechanism teamtotal_blowout: delta hit-minus-mid=-0.0823, CI [-0.2146, +0.0523], p=0.2378, n=604 (not tradable).
- ex-post Kalshi mechanism teamtotal_exp_blowout: delta hit-minus-mid=+0.0929, CI [-0.0018, +0.1905], p=0.0539, n=604 (not tradable).

| p bin | n | mean pred | hit |
|---|---:|---:|---:|
| [0.0, 0.1) | 304 | 0.0505 | 0.1908 |
| [0.1, 0.2) | 206 | 0.1481 | 0.3155 |
| [0.2, 0.3) | 162 | 0.2496 | 0.4259 |
| [0.3, 0.4) | 120 | 0.3473 | 0.5833 |
| [0.4, 0.5) | 109 | 0.4502 | 0.5596 |
| [0.5, 0.6) | 95 | 0.5523 | 0.6632 |
| [0.6, 0.7) | 88 | 0.6474 | 0.6932 |
| [0.7, 0.8) | 82 | 0.7473 | 0.7195 |
| [0.8, 0.9) | 90 | 0.8516 | 0.8667 |
| [0.9, 1.0) | 101 | 0.9484 | 0.9208 |

## 5. Frozen evaluator & blind recompute (Kalshi real-ask diagnostic)
- frozen_evaluator rows=1357, variant=DIAG_KALSHI_CAUSAL, metrics={"n": 1357, "brier": 0.2099193396812944, "brier_model": 0.2099193396812944, "brier_market": 0.18490681650700072, "brier_skill_vs_market": -0.13527096321701415, "log_loss": 0.6370461607368788, "ece_10bin": 0.12301178516976809, "roi_pre_fee": 0.2426333753982953, "roi_post_fee": 0.18828907193176236, "hit_rate": 0.498894620486367, "p_value_roi_post_fee_le0": 0.09345327336331834}.
- Note: frozen_evaluator canonical ROI uses the market baseline price, not the real Kalshi ask; the real-ask edge ROI with exact ceil fee is reported in Section 4 and in the metrics JSON (CI crosses 0; no EDGE claim).
- blind_recompute={"result": "REPRO_OK_NO_EDGE", "label_sanity": "OK", "label_sanity_code": null, "label_check": {"label_sanity": "OK", "label_sanity_code": null, "promotion": null, "n": 1357, "checked": true, "corr": 0.5348953247493897, "brier": 0.18490681650700072, "brier_inverse": 0.468665106853353, "std_p_mkt": 0.2649112324505641, "diagnostic": "label sanity OK: n=1357, corr(p_mkt, y)=0.534895, brier(p_mkt, y)=0.184907, brier(1 - p_mkt, y)=0.468665", "groups": [{"scope": "market=spread", "label_sanity": "OK", "n": 561, "corr": 0.49059934075646766, "brier": 0.18778190730837788, "brier_inverse": 0.46350383244 (reproduction only; no promotion claimed).

## 6. Multiplicity, leakage checks & verdict
- Global formal tests=52 (including failures/diagnostics counted in ledger), BH<=0.05=16, Holm<=0.05=0; positive-ROI BH-significant cells=0.
- Leakage checks: all kickoff UTC converted to America/New_York ET slate_date; prior features use strictly earlier ET dates; Nov 28-29 excluded; no ex-post blowout/GT feature enters pregame models; translated_main_fair used=0; no train/test game overlap in chronological walk-forward.
- Verdict: **INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Fail-closed gates: F1/F2 multi-season NCAAF games/players/odds (2023-24..2025-26) absent locally; only 2026 season (data/raw/cfb/games.jsonl 336, data/raw/cfb/players.jsonl 2026-10-27..2026-12-26); official F3 research/model_continuous/quote_time_log and research/forward_tracker/results.jsonl NCAAF rows=0 (<15 ET dates, <23k legs); no NCAAF alternate player ladders (only main-line player props, 25 bowl events / 9 ET dates); Kalshi ladder diagnostic is bowl-only (9-10 ET dates, real KXNCAAFSPREAD/KXNCAAFTOTAL/KXNCAAFTEAMTOTAL) and not the official research/model_continuous/quote_time_log and research/forward_tracker/results.jsonl F3 source; no maker-ROI claim: shadow_sim has 0 NCAAF rows; no translated_main_fair rows used.
- Strongest counterargument: blowout score state mechanically drives backup usage, closing spreads already price blowout risk, and local data cannot support multi-season OOS or official F3 coverage; no diagnostic cell clears BH/Holm with positive clustered-CI ROI after exact taker fees.

## 7. Artifacts
- Script: `research/freebuff_runs/fbq_fs_20261229_0502_0056_ncaaf_blowout_garbage_time_usage.py`
- Metrics JSON: `research/freebuff_runs/fbq_fs_20261229_0502_0056_ncaaf_blowout_garbage_time_usage.json`
- Report: `research/freebuff_runs/fbq_fs_20261229_0502_0056_ncaaf_blowout_garbage_time_usage.md`
- Variant ledger CSV: `research/freebuff_runs/fbq_fs_20261229_0502_0056_ncaaf_blowout_garbage_time_usage_variant_ledger.csv`
- Raw OOS prediction panel deleted after non-EDGE/INCONCLUSIVE verdict per disk hygiene; only compact JSON, MD, ledger CSV and script remain.
