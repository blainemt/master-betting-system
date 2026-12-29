# NCAAB Kalshi leg calibration v1: RESULTS (CoS-037)

Written 2026-12-16 17:20 PST. Paper only. Prereg: research/ncaab/calibration/PREREG.md, committed ac8eabbf0 at 17:09 PST before any fit.
Run: `python3 research/ncaab/calibration/calibrate_ncaab.py` (run finished 2026-12-16 ~17:20 PST), then `make_tables.py` and `apply_calibrator.py --date 2026-12-16`.
Full numbers: results.json, tables.md. Walk-forward OOS predictions: oos_legs.parquet. Artifact: ncaab_calibrator_v1.json.

## Bottom line (blunt)
**No NCAAB leg family is certified. All 6 modelled groups FAIL the preregistered gate; 8 more (1H, 1H spread, 1H total, team total, YES and NO) are NOT_AVAILABLE because no model prices them.**
CoS-037 stays: every NCAAB leg remains UNCALIBRATED and must stay out of the calibrated pool. Today's Dec 16 slate has **0** legs at >= 0.90 (or >= 0.80) from a certified family.
This is not a sample-size problem: every group passed the sample gate (G0). It fails because (1) the Platt map does not beat the raw model consistently (project gate G1), and
(2) in every group and band the Kalshi ask is the better probability than the model, calibrated or not (Brier(cal) - Brier(ask) > 0 everywhere, see tables).
Confidence: high that nothing is certifiable on this window; moderate on the per-band details (game-clustered CIs are wide in GAME).

## What the gate currently requires (verified in code, Dec 16)
- scripts/slate_planner.py builds NCAAB legs from the latest research/model_continuous/quote_time_log snapshot, model = `cbb_track_travel_v1_2026-11-30` shadow (`model_p_raw`), serve_p keeps only 0.05 < p < 0.95, drops ask >= 0.95, sets `cal_status='UNCALIBRATED_paper_model'`, `model_p_cal=''`. The CoS-037 patch (lines ~1355-1378) routes those rows to `*_uncalibrated.csv`, not the pool.
- scripts/leg_provenance_check.py: a p_cal counts only if `cal_source` is present and not "raw" (or `cal_applied` true), or `cal_status` is in PLANNER_CALIBRATED_STATUSES = {'family_table_shrink'}; any cal_status containing UNCALIBRATED -> excluded (NO_CAL_USE / RAW_P_CAL_NOT_CALIBRATED). It also has an NCAAB-specific exclusion NCAAB_GAME_OVER_HIGH_PRICE.
- engine/cal_source.calibrator_live() is True only if data/iteration/cal_blend_v1.json live=true or a matchup term is live (cal_blend_v1 is live=false, and it covers nba/nfl/nhl only).
- Project calibrator standard (scripts/fit_cal_blend.py GATE_RULE): live only if every forward holdout night with >= MIN_NIGHT_N rows beats raw on Brier AND log loss. Adopted here as G1.

## Data (verified counts)
- FWD (primary): shadow quotes.jsonl, 267,871 quote rows with model p, 18,098 tickers with a pre-tip quote; 1,561 with no settled outcome dropped (unplayed/unsettled); **16,537 settled contracts, 550 games, tip dates Dec 1-16**. game_id mismatch vs settle.py: 0. Median |shadow yes ask - capture yes ask| on the same ticker: 0.00.
- NOV: frozen-model replay, 35,262 contracts, 1,157 games, Nov 1-27 (last pre-start candle). BARRED Nov 28-29: 0 rows in the source (nothing to exclude).
- DEV (training only, partly in-sample): 11,062 contracts, 4,852 games, 2025-11-03..2026-04-04.
- Legs = contract x side with model side p >= 0.50. Walk-forward: 43 test dates, refit daily on everything strictly earlier; 0 group-dates skipped for thin training.

### Settled legs by family/side and RAW model-p band (eligible legs, side p >= 0.50)
| split | group | 0.50-0.80 | 0.80-0.85 | 0.85-0.90 | 0.90-0.95 | 0.95+ | FWD games | FWD dates |
|---|---|---|---|---|---|---|---|---|
| FWD | GAME_YES | 287 | 54 | 47 | 44 | 116 | 543 | 16 |
| FWD | GAME_NO | 278 | 56 | 46 | 44 | 107 | 531 | 16 |
| FWD | SPREAD_YES | 1141 | 131 | 97 | 117 | 181 | 464 | 15 |
| FWD | SPREAD_NO | 1819 | 428 | 563 | 814 | 1601 | 513 | 15 |
| FWD | TOTAL_YES (Over) | 2518 | 449 | 545 | 765 | 345 | 515 | 15 |
| FWD | TOTAL_NO (Under) | 2348 | 427 | 556 | 480 | 133 | 514 | 15 |
| NOV | GAME_YES | 711 | 113 | 90 | 66 | 39 | | |
| NOV | GAME_NO | 699 | 111 | 86 | 62 | 39 | | |
| NOV | SPREAD_YES | 2529 | 205 | 156 | 107 | 75 | | |
| NOV | SPREAD_NO | 5192 | 1203 | 1422 | 1651 | 1698 | | |
| NOV | TOTAL_YES | 5610 | 996 | 1204 | 1127 | 217 | | |
| NOV | TOTAL_NO | 5895 | 1070 | 1210 | 1269 | 410 | | |
Note: raw 0.95+ legs are never served by Slate Planner (serve_p cut).
Unmodelled series, settled contracts in own capture (no model p, so uncalibratable): 1H 777 (259 games), 1H SPREAD 1,638 (126), 1H TOTAL 1,638 (126), TEAM TOTAL 2,400 (80 games, obs through Dec 12).

## Step-by-step reasoning
1. Calibrate the exact number Slate Planner serves: quote-log `model_p_raw` = shadow `model_p` (same model id, same record as the ask). Done; FWD uses that record.
2. Fit Platt per group on all data before each test date, score Dec 1-16 OOS. Platt barely moves p: final fits have slope b = 0.80-0.96 and small intercepts (table below), i.e. mild shrinkage.
3. G1 (project gate, beat raw every night on Brier and log loss): fails in all 6 groups (3-9 failed nights each); aggregate FWD Brier gain is tiny and its 95% CI includes 0 in 5 of 6 groups (only TOTAL_YES excludes 0: -0.0006 [-0.0011, -0.0001]).
4. Tail reliability: the >= 0.90 cal band is NOT significantly overconfident in GAME_NO, SPREAD_NO, TOTAL_NO (G5 pass), but is in TOTAL_YES (Overs: claims 0.937, hits 0.903 [0.873, 0.932]) and fails G5 in GAME_YES and SPREAD_YES. The Over leak persists and calibration on Nov data pushed the wrong way (in Nov the Over band was under-confident: 0.929 claimed vs 0.935 hit).
5. vs ask: every group, every band, Brier(cal) > Brier(ask). Fee-adjusted return in the >= 0.90 cal band is negative in all 6 groups on FWD (point estimates -0.35 to -2.90 c/$), never with a CI fully above 0.
6. Status per prereg: G1 fail -> FAIL for all. No second look or retune on this window.

## OOS results, Platt (primary), FWD Dec 1-16 walk-forward
| group | status | legs / games / dates | Brier raw -> cal [dCI] | logloss raw -> cal | Brier ask (ask subset) | cal>=0.90: legs / games / dates | mean cal p | hit [95% game-clustered CI] | mean ask | Brier(cal)-Brier(ask) | fee-adj r c/$ [CI] |
|---|---|---|---|---|---|---|---|---|---|---|---|
| GAME_YES | FAIL (G1,G2,G5) | 548/543/16 | 0.1683 -> 0.1674 [-0.0026,+0.0008] | 0.5058 -> 0.5005 | 0.1686 (cal 0.1883, n 487) | 144/141/16 | 0.964 | 0.944 [0.905, 0.979] | 0.907 | +0.0404 | -0.71 [-6.00, +3.56] |
| GAME_NO | FAIL (G1) | 531/531/16 | 0.1651 -> 0.1644 [-0.0026,+0.0012] | 0.4913 -> 0.4880 | 0.1718 (cal 0.1837, n 475) | 135/135/16 | 0.963 | 0.956 [0.919, 0.985] | 0.939 | +0.0098 | -1.81 [-7.80, +2.98] |
| SPREAD_YES | FAIL (G1,G2,G3,G5) | 1667/464/15 | 0.1940 -> 0.1942 [-0.0006,+0.0010] | 0.5701 -> 0.5709 | 0.1756 | 304/121/15 | 0.961 | 0.924 [0.874, 0.966] | 0.921 | +0.0208 | -2.50 [-8.98, +2.49] |
| SPREAD_NO | FAIL (G1) | 5225/513/15 | 0.1268 -> 0.1266 [-0.0009,+0.0005] | 0.4035 -> 0.4010 | 0.1301 | 1965/493/14 | 0.951 | 0.950 [0.936, 0.963] | 0.950 | +0.0035 | -1.37 [-3.02, +0.14] |
| TOTAL_YES (Over) | FAIL (G1,G2,G4,G5) | 4622/515/15 | 0.1841 -> 0.1835 [-0.0011,-0.0001] | 0.5481 -> 0.5463 | 0.1747 | 1065/447/15 | 0.937 | 0.903 [0.873, 0.932] | 0.926 | +0.0041 | -2.90 [-6.00, 0.00] |
| TOTAL_NO (Under) | FAIL (G1) | 3944/514/15 | 0.1524 -> 0.1524 [-0.0005,+0.0006] | 0.4706 -> 0.4721 | 0.1480 | 443/226/14 | 0.928 | 0.953 [0.922, 0.980] | 0.951 | +0.0017 | -0.35 [-3.92, +2.61] |
(Ask-subset Brier for SPREAD/TOTAL is on ~all legs; GAME has ~10% legs without a valid ask. "dCI" = 95% game-clustered CI of Brier(cal) - Brier(raw).)

cal >= 0.80 band, FWD: GAME_YES 225 legs, p 0.920 vs hit 0.898 [0.857, 0.937]; GAME_NO 215, 0.918 vs 0.907 [0.865, 0.944]; SPREAD_YES 527, 0.913 vs 0.873 [0.824, 0.915] (overconfident);
SPREAD_NO 3153, 0.914 vs 0.917 [0.902, 0.932], r -1.92 [-3.63, -0.23]; TOTAL_YES 2070, 0.896 vs 0.862 [0.835, 0.889] (overconfident), r -2.95 [-5.67, -0.33]; TOTAL_NO 1512, 0.874 vs 0.918 [0.894, 0.941] (under-confident), r -0.45 [-3.11, +1.77].
FRESH (lag <= 60 min) and NOV tell the same story; all in tables.md.

Exploratory methods (not certifiable in v1): Beta and isotonic FAIL in all 6 groups. The market-anchor blend (uses the ask) would pass all gates for GAME_YES only; it is a single hit out of 18 exploratory tries and is mostly the ask, so it is noise-level evidence, not a certification.

## Final-fit Platt parameters (in ncaab_calibrator_v1.json, all certified=false)
GAME_YES a=-0.0305 b=0.8818 (n 6,150); GAME_NO a=-0.0433 b=0.8857 (6,115); SPREAD_YES a=-0.0233 b=0.9460 (4,962); SPREAD_NO a=+0.1038 b=0.8036 (17,104);
TOTAL_YES a=-0.0592 b=0.9632 (14,181); TOTAL_NO a=+0.1479 b=0.8907 (14,349). Train window 2025-11-03..2026-12-16 (DEV+NOV+FWD, barred excluded).

## Dec 16 shadow preview (read-only; calibrated_slate_preview_2026-12-16.csv/.json)
Latest quote-time-log snapshot snap_20261217T0110Z (5:10 PM PST): 471 unplayed, priced, modelled NCAAB legs across 7 games. Certified rows: 0. Legs >= 0.90 from certified families: **0** (>= 0.80: 0).
For reference only: raw p >= 0.80 that Slate Planner would serve: 65; raw >= 0.90 served: 26; uncertified shadow-Platt >= 0.90: 69. None may be used as calibrated.

## What it would take to certify
- Not more data on this model: G0 already passes everywhere (>= 14 dates, hundreds of games). Another 14 dates of the same model would most likely fail the same way, because the ask beats it.
- A v2 prereg on a NEW window (earliest look after 14 more clean dates, ~Dec 31) with either (a) a model that beats the ask (none of the factors tested so far does), or (b) a decision to use market-anchored probabilities, which would be honest legs but carry no edge by construction and would fail the beat-ask+fee rule.
- SPREAD_NO and TOTAL_NO are the nearest: their >= 0.90 bands are honestly calibrated (0.950 vs 0.950; 0.928 vs 0.953), but they lose to the ask after fees (SPREAD_NO >= 0.80 r -1.92 c/$, CI below 0). Calibrated-but-no-edge legs do not meet standing order "calibrated p must beat ask + fee".
- 1H / 1H SPREAD / 1H TOTAL / TEAM TOTAL: need a served model first (none exists); then 14 dates of custody p.

## Integration notes (nothing wired; Slate Planner, Leg Provenance and Bet Placer untouched)
- Interface: `research/ncaab/calibration/apply_calibrator.py` -> `calibrate(p_raw_side, family, side)` returns (p_cal, cal_source, certified, status). For a non-certified group it returns p_cal=None, cal_source='raw', so CoS-037 behaviour (blank model_p_cal, row in *_uncalibrated.csv) is preserved automatically.
- If a future version certifies a group: slate_planner game-line block would set model_p_cal=p_cal and cal_source='ncaab_calibrator_v1' (a column the provenance checker already honours; no change to PLANNER_CALIBRATED_STATUSES needed), keep cal_status out of 'UNCALIBRATED*', and cap at max_certified_p. Bet Placer should still apply beat-ask+fee and the 8+-point flag.
- Today: Bet Placer must place nothing from NCAAB rows as "calibrated" legs.
