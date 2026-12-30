# FBQ-934: NBA second meeting within 10 days (repeat matchup) -> player prop residuals vs market

**Verdict: NO EDGE** | DEPLOYABLE FIX: False | Confidence: moderate that no executable OOS edge exists; hypothesis subgroup is small and F3 repeat test window has <15 ET dates, so a <1pp effect could be missed; EDGE gate not met

## Strongest counterargument first
- The market already anchors on the first meeting: game-1 box score and lines are public before game 2, so coach adjustments (doubling stars, switching coverages) are likely priced. Our own data show repeat game-2 rows behave like non-repeat rows, and F3 offers 885 repeat-prop rung rows (508 with a game-1 line) over only 4 quote ET dates, so clustered CIs are wide and a small residual regression could be missed; Dec 3-10 train has 0 repeat-with-g1 rows because game-1 quotes start Dec 3.

## What was tested
- Repeat matchup = a game whose immediately previous meeting between the same two teams is <= 10 days earlier (ET slate_date from `nba_games.parquet`; UTC timestamps converted to America/New_York; verified 0 mismatches on 256 Dec-2026 rows with start_utc). `rep10_second` = exactly one prior meeting in the trailing 10-day window.
- Hypothesis: in the second meeting within 10 days, players who over-performed in game 1 (actual minus real-vig close line) regress more than the market prices (coach adjustment).
- Historical: `fs_nba_base.parquet` 2023-24..2025-26 (real-vig consensus `nv_over`, `line`, `over`, DNP excluded min>=1), strict expanding season walk-forward (F1 train 2023-24 -> test 2024-25; F2 train 2023-24+24-25 -> test 2025-26), Nov 28-29 excluded.
- Game-1 residual for game-2 rows is matched on (prev_gid, pid, stat) inside the same real-vig panel; rows without a game-1 panel line are kept for repeat-intercept models and flagged (`has_g1`).
- Dec-2026 F3: `quote_time_log` snapshots (5-240 min pre-tip, closest to 30 min, both sides, real Kalshi asks, `ask_valid`, spread<=0.05, all settled prop rungs (per-ticker; same as parent FBQ-897 builder), game-1 line = game-1 main rung closest to 50% mid, DNP excluded, box scores through Dec 26), joined to `results.jsonl`. Train Dec 3-10, test Dec 11-26, zero game overlap.
- Fee: taker `ceil(7*p*(1-p)*100)/100`; ROI in dollars on real asks only (no synthetic translated_main_fair asks); DNP excluded.
- F3 model note: Dec-2026 train Dec 3-10 has 0 repeat-with-g1 rows (game-1 quotes start Dec 3), so the Dec-3-10 repeat model uses `rep10` only; the game-1 residual model is trained on historical 2023-26 seasons and transferred to the Dec-2026 test (`hist_g1_resid_transfer`). Model-rule ROI cells (p-ask>=0.02) produced 0 qualifying bets because fitted repeat coefficients are near zero.
- F3 coverage audit (full quote_time_log + results, all sports): 20 settled ET dates, 32246 settled tickers / 64492 ticker-side legs; 15+ dates & 23k+ legs gate = True.
- F3 study window has only 4 repeat-matchup quote ET dates (Dec 14/15/19/20 quote_time_log gaps; test window Dec 11-26; quote/result coverage runs to 2026-12-27).
- Small F3 ROI cells skipped (n_bets<10): 3: F3 repeat: g1_high_bet_NO band (0.35, 0.65) n=5 roi=-61.5%; F3 repeat: g1_low_bet_YES band (0.35, 0.65) n=6 roi=13.7%; F3 repeat_with_g1: hist_g1_resid_transfer rule (p-ask>=0.02) NO n=2 roi=-38.3%

## Data census
- Historical prop rows: 73146 across 1284 games / 472 ET dates; by season: {'2023-24': 24582, '2024-25': 25016, '2025-26': 23548}
- Repeat-within-10d rows: 8615 (153 games); second-meeting-only rows: 8501; with matched game-1 real-vig line: 3588 (76 games)
- F3 NBA prop rung rows: train Dec 3-10 n=4426 (7 dates, repeat=276, repeat-with-g1=0); test Dec 11-26 n=10004 (11 dates, repeat=885, repeat-with-g1=508)

## Historical descriptive cells (price-matched placebo = non-repeat rows matched on stat x nv_over 0.05 bin; high-vs-low rows are repeat-only and price-matched by subtracting own nv_over)
| Cell | n | target n | placebo n | Target - price-matched placebo | 95% CI game | 95% CI date | p_used | q_BH |
|---|---:|---:|---:|---:|---|---|---:|---:|
| Hist: repeat game-2 residual (actual-line) vs price-matched non-repeat | 73146 | 8615 | 64531 | 0.0076 | [-0.0817, 0.0925] | [-0.0853, 0.0935] | 0.8970 | 0.9914 |
| Hist: repeat game-2 over-rate minus real-vig nv_over vs price-matched non-repeat | 73146 | 8615 | 64531 | 0.0023 | [-0.0107, 0.0152] | [-0.0111, 0.0161] | 0.7600 | 0.9480 |
| Hist: second-meeting-only residual vs price-matched non-repeat | 73032 | 8501 | 64531 | 0.0005 | [-0.0848, 0.0905] | [-0.0878, 0.0856] | 0.9730 | 0.9917 |
| Hist: second-meeting-only over-rate minus nv_over vs price-matched non-repeat | 73032 | 8501 | 64531 | 0.0006 | [-0.0126, 0.0134] | [-0.0134, 0.0139] | 0.9480 | 0.9914 |
| Hist: repeat game-2 residual, high g1 over-performers vs price-matched non-repeat | 66230 | 1699 | 64531 | -0.1253 | [-0.3223, 0.0636] | [-0.3221, 0.0595] | 0.1920 | 0.5986 |
| Hist: repeat game-2 over-rate minus nv_over, high g1 over-performers vs price-matched non-repeat | 66230 | 1699 | 64531 | -0.0054 | [-0.0359, 0.0251] | [-0.0383, 0.0266] | 0.7450 | 0.9480 |
| Hist: high vs low g1 over-performance (repeat rows), game-2 over-minus-nv | 3588 | 1699 | 1889 | 0.0043 | [-0.0361, 0.0482] | [-0.0393, 0.0457] | 0.8510 | 0.9914 |
| Hist: high vs low g1 over-performance (repeat rows), game-2 residual (actual-line) | 3588 | 1699 | 1889 | -0.0554 | [-0.3486, 0.2334] | [-0.3299, 0.2415] | 0.7440 | 0.9480 |

## Historical walk-forward calibration vs real-vig close (`B1_market_close` = `nv_over`)
| Cell | n | Brier model | Brier market | ΔBrier | ΔLogLoss | 95% CI ΔBrier game | 95% CI ΔBrier date | p_used | q_BH |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|
| Hist WF base_rep10 (all test rows, F1) | 25016 | 0.24455 | 0.24477 | -0.00021 | -0.00044 | [-0.00046, 0.00004] | [-0.00044, 0.00002] | 0.1030 | 0.4959 |
| Hist WF base_rep10 (repeat-with-g1 test rows, F1) | 1357 | 0.24564 | 0.24594 | -0.00030 | -0.00056 | [-0.00163, 0.00110] | [-0.00166, 0.00107] | 0.6340 | 0.9480 |
| Hist WF base_rep10 (all test rows, F2) | 23548 | 0.24511 | 0.24538 | -0.00027 | -0.00055 | [-0.00051, -0.00003] | [-0.00051, -0.00003] | 0.0290 | 0.2297 |
| Hist WF base_rep10 (repeat-with-g1 test rows, F2) | 1157 | 0.24415 | 0.24448 | -0.00033 | -0.00069 | [-0.00146, 0.00085] | [-0.00150, 0.00092] | 0.5840 | 0.9480 |
| Hist WF hyp_g1_resid (all test rows, F1) | 25016 | 0.24457 | 0.24477 | -0.00019 | -0.00040 | [-0.00043, 0.00005] | [-0.00043, 0.00004] | 0.1310 | 0.4959 |
| Hist WF hyp_g1_resid (repeat-with-g1 test rows, F1) | 1357 | 0.24595 | 0.24594 | 0.00001 | 0.00007 | [-0.00152, 0.00148] | [-0.00149, 0.00144] | 0.9990 | 0.9990 |
| Hist WF hyp_g1_resid (all test rows, F2) | 23548 | 0.24511 | 0.24538 | -0.00027 | -0.00055 | [-0.00051, -0.00003] | [-0.00051, -0.00002] | 0.0340 | 0.2297 |
| Hist WF hyp_g1_resid (repeat-with-g1 test rows, F2) | 1157 | 0.24412 | 0.24448 | -0.00036 | -0.00075 | [-0.00152, 0.00077] | [-0.00150, 0.00081] | 0.5370 | 0.9480 |
| Hist WF hyp_g1_z (all test rows, F1) | 25016 | 0.24456 | 0.24477 | -0.00021 | -0.00043 | [-0.00045, 0.00005] | [-0.00045, 0.00003] | 0.1170 | 0.4959 |
| Hist WF hyp_g1_z (repeat-with-g1 test rows, F1) | 1357 | 0.24572 | 0.24594 | -0.00022 | -0.00040 | [-0.00159, 0.00116] | [-0.00146, 0.00113] | 0.7840 | 0.9480 |
| Hist WF hyp_g1_z (all test rows, F2) | 23548 | 0.24511 | 0.24538 | -0.00027 | -0.00055 | [-0.00052, -0.00003] | [-0.00051, -0.00002] | 0.0310 | 0.2297 |
| Hist WF hyp_g1_z (repeat-with-g1 test rows, F2) | 1157 | 0.24415 | 0.24448 | -0.00033 | -0.00068 | [-0.00139, 0.00078] | [-0.00146, 0.00080] | 0.5900 | 0.9480 |
| Hist WF hyp_g1_over (all test rows, F1) | 25016 | 0.24458 | 0.24477 | -0.00018 | -0.00037 | [-0.00044, 0.00007] | [-0.00044, 0.00008] | 0.1900 | 0.5986 |
| Hist WF hyp_g1_over (repeat-with-g1 test rows, F1) | 1357 | 0.24621 | 0.24594 | 0.00027 | 0.00061 | [-0.00135, 0.00190] | [-0.00140, 0.00199] | 0.7670 | 0.9480 |
| Hist WF hyp_g1_over (all test rows, F2) | 23548 | 0.24511 | 0.24538 | -0.00027 | -0.00055 | [-0.00051, -0.00003] | [-0.00049, -0.00002] | 0.0300 | 0.2297 |
| Hist WF hyp_g1_over (repeat-with-g1 test rows, F2) | 1157 | 0.24418 | 0.24448 | -0.00030 | -0.00062 | [-0.00142, 0.00077] | [-0.00143, 0.00092] | 0.5950 | 0.9480 |
| Hist WF cand_venue_switch (all test rows, F1) | 25016 | 0.24460 | 0.24477 | -0.00017 | -0.00034 | [-0.00044, 0.00009] | [-0.00040, 0.00008] | 0.2080 | 0.5989 |
| Hist WF cand_venue_switch (repeat-with-g1 test rows, F1) | 1357 | 0.24614 | 0.24594 | 0.00020 | 0.00051 | [-0.00188, 0.00252] | [-0.00150, 0.00212] | 0.8920 | 0.9914 |
| Hist WF cand_venue_switch (all test rows, F2) | 23548 | 0.24512 | 0.24538 | -0.00026 | -0.00054 | [-0.00051, -0.00001] | [-0.00050, -0.00001] | 0.0460 | 0.2438 |
| Hist WF cand_venue_switch (repeat-with-g1 test rows, F2) | 1157 | 0.24422 | 0.24448 | -0.00026 | -0.00055 | [-0.00134, 0.00082] | [-0.00136, 0.00086] | 0.6530 | 0.9480 |
| Hist WF cand_g1_blowout (all test rows, F1) | 25016 | 0.24463 | 0.24477 | -0.00013 | -0.00028 | [-0.00039, 0.00014] | [-0.00040, 0.00013] | 0.3250 | 0.7489 |
| Hist WF cand_g1_blowout (repeat-with-g1 test rows, F1) | 1357 | 0.24624 | 0.24594 | 0.00030 | 0.00070 | [-0.00063, 0.00128] | [-0.00058, 0.00131] | 0.5720 | 0.9480 |
| Hist WF cand_g1_blowout (all test rows, F2) | 23548 | 0.24509 | 0.24538 | -0.00029 | -0.00060 | [-0.00055, -0.00003] | [-0.00053, -0.00005] | 0.0340 | 0.2297 |
| Hist WF cand_g1_blowout (repeat-with-g1 test rows, F2) | 1157 | 0.24364 | 0.24448 | -0.00083 | -0.00171 | [-0.00252, 0.00051] | [-0.00256, 0.00056] | 0.2730 | 0.6577 |
| Hist WF cand_short_gap (all test rows, F1) | 25016 | 0.24460 | 0.24477 | -0.00016 | -0.00034 | [-0.00041, 0.00010] | [-0.00041, 0.00009] | 0.2260 | 0.5989 |
| Hist WF cand_short_gap (repeat-with-g1 test rows, F1) | 1357 | 0.24529 | 0.24594 | -0.00065 | -0.00122 | [-0.00290, 0.00138] | [-0.00310, 0.00162] | 0.6080 | 0.9480 |
| Hist WF cand_short_gap (all test rows, F2) | 23548 | 0.24510 | 0.24538 | -0.00028 | -0.00057 | [-0.00053, -0.00003] | [-0.00051, -0.00002] | 0.0350 | 0.2297 |
| Hist WF cand_short_gap (repeat-with-g1 test rows, F2) | 1157 | 0.24370 | 0.24448 | -0.00077 | -0.00158 | [-0.00223, 0.00033] | [-0.00219, 0.00038] | 0.2160 | 0.5989 |
| Hist WF cand_starter (all test rows, F1) | 25016 | 0.24459 | 0.24477 | -0.00017 | -0.00036 | [-0.00041, 0.00008] | [-0.00043, 0.00008] | 0.1670 | 0.5901 |
| Hist WF cand_starter (repeat-with-g1 test rows, F1) | 1357 | 0.24592 | 0.24594 | -0.00002 | -0.00002 | [-0.00153, 0.00150] | [-0.00143, 0.00143] | 0.9530 | 0.9914 |
| Hist WF cand_starter (all test rows, F2) | 23548 | 0.24510 | 0.24538 | -0.00028 | -0.00057 | [-0.00053, -0.00004] | [-0.00052, -0.00004] | 0.0240 | 0.2297 |
| Hist WF cand_starter (repeat-with-g1 test rows, F2) | 1157 | 0.24409 | 0.24448 | -0.00039 | -0.00082 | [-0.00142, 0.00064] | [-0.00145, 0.00076] | 0.5000 | 0.9480 |
| Hist WF cand_g1_mindev (all test rows, F1) | 25016 | 0.24461 | 0.24477 | -0.00016 | -0.00032 | [-0.00042, 0.00011] | [-0.00040, 0.00010] | 0.2600 | 0.6562 |
| Hist WF cand_g1_mindev (repeat-with-g1 test rows, F1) | 1357 | 0.24667 | 0.24594 | 0.00073 | 0.00160 | [-0.00116, 0.00281] | [-0.00116, 0.00272] | 0.5010 | 0.9480 |
| Hist WF cand_g1_mindev (all test rows, F2) | 23548 | 0.24511 | 0.24538 | -0.00027 | -0.00055 | [-0.00051, -0.00002] | [-0.00051, -0.00002] | 0.0390 | 0.2297 |
| Hist WF cand_g1_mindev (repeat-with-g1 test rows, F2) | 1157 | 0.24418 | 0.24448 | -0.00030 | -0.00063 | [-0.00161, 0.00097] | [-0.00147, 0.00099] | 0.6230 | 0.9480 |
| Hist WF cand_g1_resid_x_starter (all test rows, F1) | 25016 | 0.24457 | 0.24477 | -0.00019 | -0.00040 | [-0.00044, 0.00007] | [-0.00044, 0.00006] | 0.1290 | 0.4959 |
| Hist WF cand_g1_resid_x_starter (repeat-with-g1 test rows, F1) | 1357 | 0.24598 | 0.24594 | 0.00004 | 0.00013 | [-0.00146, 0.00154] | [-0.00162, 0.00162] | 0.9540 | 0.9914 |
| Hist WF cand_g1_resid_x_starter (all test rows, F2) | 23548 | 0.24512 | 0.24538 | -0.00026 | -0.00054 | [-0.00050, -0.00002] | [-0.00050, -0.00003] | 0.0290 | 0.2297 |
| Hist WF cand_g1_resid_x_starter (repeat-with-g1 test rows, F2) | 1157 | 0.24430 | 0.24448 | -0.00018 | -0.00039 | [-0.00134, 0.00090] | [-0.00128, 0.00098] | 0.7550 | 0.9480 |

## Feature discovery (>=2 new candidate variables from box/schedule tables, WF-tested)
- Candidates: `rep10_x_venue` (venue switch), `rep10_x_g1_blowout` (game-1 |margin|>=15 from nba_games scores), `rep10_x_shortgap` (game-2 gap<=3d), `rep10_x_starter` (starter flag from player box), `rep10_x_g1_mindev` (game-1 minutes minus player trailing mean minutes), `rep10_x_g1_resid_starter` (coach adjustment concentrated in starters).
| Candidate | Fold | Eval | n | ΔBrier | ΔLogLoss | p_used | q_BH |
|---|---|---|---:|---:|---:|---:|---:|
| cand_venue_switch | F1 | all-test | 25016 | -0.00017 | -0.00034 | 0.2080 | 0.5989 |
| cand_venue_switch | F1 | repeat-with-g1 | 1357 | 0.00020 | 0.00051 | 0.8920 | 0.9914 |
| cand_venue_switch | F2 | all-test | 23548 | -0.00026 | -0.00054 | 0.0460 | 0.2438 |
| cand_venue_switch | F2 | repeat-with-g1 | 1157 | -0.00026 | -0.00055 | 0.6530 | 0.9480 |
| cand_g1_blowout | F1 | all-test | 25016 | -0.00013 | -0.00028 | 0.3250 | 0.7489 |
| cand_g1_blowout | F1 | repeat-with-g1 | 1357 | 0.00030 | 0.00070 | 0.5720 | 0.9480 |
| cand_g1_blowout | F2 | all-test | 23548 | -0.00029 | -0.00060 | 0.0340 | 0.2297 |
| cand_g1_blowout | F2 | repeat-with-g1 | 1157 | -0.00083 | -0.00171 | 0.2730 | 0.6577 |
| cand_short_gap | F1 | all-test | 25016 | -0.00016 | -0.00034 | 0.2260 | 0.5989 |
| cand_short_gap | F1 | repeat-with-g1 | 1357 | -0.00065 | -0.00122 | 0.6080 | 0.9480 |
| cand_short_gap | F2 | all-test | 23548 | -0.00028 | -0.00057 | 0.0350 | 0.2297 |
| cand_short_gap | F2 | repeat-with-g1 | 1157 | -0.00077 | -0.00158 | 0.2160 | 0.5989 |
| cand_starter | F1 | all-test | 25016 | -0.00017 | -0.00036 | 0.1670 | 0.5901 |
| cand_starter | F1 | repeat-with-g1 | 1357 | -0.00002 | -0.00002 | 0.9530 | 0.9914 |
| cand_starter | F2 | all-test | 23548 | -0.00028 | -0.00057 | 0.0240 | 0.2297 |
| cand_starter | F2 | repeat-with-g1 | 1157 | -0.00039 | -0.00082 | 0.5000 | 0.9480 |
| cand_g1_mindev | F1 | all-test | 25016 | -0.00016 | -0.00032 | 0.2600 | 0.6562 |
| cand_g1_mindev | F1 | repeat-with-g1 | 1357 | 0.00073 | 0.00160 | 0.5010 | 0.9480 |
| cand_g1_mindev | F2 | all-test | 23548 | -0.00027 | -0.00055 | 0.0390 | 0.2297 |
| cand_g1_mindev | F2 | repeat-with-g1 | 1157 | -0.00030 | -0.00063 | 0.6230 | 0.9480 |
| cand_g1_resid_x_starter | F1 | all-test | 25016 | -0.00019 | -0.00040 | 0.1290 | 0.4959 |
| cand_g1_resid_x_starter | F1 | repeat-with-g1 | 1357 | 0.00004 | 0.00013 | 0.9540 | 0.9914 |
| cand_g1_resid_x_starter | F2 | all-test | 23548 | -0.00026 | -0.00054 | 0.0290 | 0.2297 |
| cand_g1_resid_x_starter | F2 | repeat-with-g1 | 1157 | -0.00018 | -0.00039 | 0.7550 | 0.9480 |

## Dec-2026 F3 real-ask results (test Dec 11-26, Kalshi mid baseline, taker fee)
| Cell | n | Brier model | Brier market | ΔBrier | ΔLogLoss | 95% CI ΔBrier date | p_used | q_BH |
|---|---:|---:|---:|---:|---:|---|---:|---:|
| F3 NBA repeat-matchup prop rungs: repeat model (Dec 3-10 train) vs Kalshi mid | 885 | 0.12287 | 0.12286 | 0.00000 | -0.00000 | [NA, NA] | 0.7870 | 0.9480 |
| F3 NBA repeat-with-g1 prop rungs: historical g1_resid model vs Kalshi mid | 508 | 0.11540 | 0.11559 | -0.00019 | -0.00098 | [NA, NA] | 0.5750 | 0.9480 |
| F3 NBA repeat-with-g1 prop rungs: historical g1_z model vs Kalshi mid | 508 | 0.11558 | 0.11559 | -0.00001 | -0.00041 | [NA, NA] | 0.9010 | 0.9914 |

| ROI cell | n bets | n dates | ROI | 95% CI game | 95% CI date | hit | avg ask | placebo ROI | p_placebo | p_used | q_BH |
|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|
| F3 repeat: g1_high_bet_NO | 110 | 4 | -0.0636 | [-0.2725, 0.1605] | [NA, NA] | 0.5182 | 0.5296 | -0.0368 | 0.5914 | 0.7096 | 0.9480 |
| F3 repeat: g1_low_bet_YES | 79 | 4 | -0.1184 | [-0.3926, 0.1383] | [NA, NA] | 0.4430 | 0.4690 | -0.1159 | 0.4865 | 0.7826 | 0.9480 |

## Gate status
- EDGE pass: False | DEPLOYABLE FIX pass: False
- Min 50 bets by any F3 ROI cell: True | Min 15 ET dates by any F3 ROI cell: False
- Multiplicity: 53 cells; BH q<=0.05: 0; Holm<=0.05: 0.
- EDGE needs real-ask ROI>0 with game & date CI lo>0, BH q<=0.05 & Holm, n>=50 bets over >=15 ET dates, model beats B1_market_close and Kalshi mid on Brier/logloss. Repeat-matchup F3 test window has only 4 quote ET dates (Dec 14/15/19/20 quote_time_log gaps) -> date gate cannot pass.

## Why NO EDGE
- The repeat-matchup regression hypothesis does not beat the real-vig close: historical WF `hyp_g1_resid` / `hyp_g1_z` / `hyp_g1_over` cells show no significant Brier/log-loss improvement on all OOS rows or on the repeat-with-g1 subgroup, and no candidate feature passes BH/Holm.
- Descriptive cells: game-2 residual and over-minus-implied differences for repeat rows vs price-matched non-repeat controls are small and CIs span 0; high vs low game-1 over-performers show no meaningful game-2 regression beyond market.
- F3 real-ask ROI: only 2 non-skipped repeat-matchup cells survive (g1_high bet NO n=110, g1_low bet YES n=79; 4 quote ET dates, Dec 14/15/19/20 quote gaps; model-rule cells produced 0 bets), no cell reaches n>=50 over >=15 ET dates, no ROI CI lower bound > 0, and no BH/Holm pass; placebo not beaten.
- Preds csv not written (only written if EDGE or DEPLOYABLE FIX).

## Next branches
1. Add closing player-prop lines for the Dec 14/15/19/20 quote_time_log gaps (or a second real-ask source) so the F3 repeat-matchup test window reaches >=15 ET dates and can be judged on the EDGE gate.
2. Test the coach-adjustment mechanism directly on team-level game-2 usage/rotation (starter minutes/usage deltas vs game 1 from box scores) instead of player prop residuals, where coach responses should appear before prop lines move.

## Guardrails / method
- No synthetic-ask ROI claims: F3 ROI uses real Kalshi asks with spread<=0.05 and taker fee; `translated_main_fair` used=0. Historical uses real-vig consensus `nv_over` (`fs_nba_base.parquet`, batch14/batch16 copy) for calibration only, no ROI claim.
- ET slate dates: all UTC timestamps converted to America/New_York before joining (`nba_games` start_utc verified vs date; quote_time_log `game_start_utc` converted).
- Multiplicity: BH and Holm across every cell (historical descriptive/calibration + F3 calibration/ROI); cluster bootstraps (B=2000) by game and ET date; `p_used = max(p_game, p_date)`. F3 repeat cells have only 4 ET-date clusters (<5), so date-cluster CI/p are NA and inference uses the game cluster; the EDGE date-CI/date-count gate therefore cannot pass.
- Every cell has a price-matched comparator: historical calibration vs real-vig `nv_over` and descriptive vs non-repeat controls matched on stat x nv_over bin; F3 calibration vs Kalshi mid and ROI vs non-repeat rows matched on side x ask bin (0.02-wide).
- No maker-ROI claim made (no maker fill sim needed); no bets/APIs/secrets; read-only derived files; no SQLite opened.

