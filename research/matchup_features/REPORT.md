# NBA matchup features, phase 1 (Matchup Engineer), written Tue Dec 8 2026 2:56 PM PT

Nothing promoted. Paper research only. Live DBs were read only (mode=ro); the test input is the NBA Dabble slice of
/tmp/calib_df.pkl written by research/calibration/calib_2026-12-08.py (pick_log, first pregame forecast per contract, settled).

## Setup
- Rows: NBA Dabble player props with a live `model_prob`, game dates Nov 15 to Dec 7 2026 PT, n=14,870 (14,816 with features; 54 filled with neutral values).
- Box scores: 2026-27 regular season ESPN cache (data/raw/nba_v2/box, data/raw/nba_box, data/raw/nba_v2/summary), 340 games / 7,493 player-games Oct 20 to Dec 7. Every game in the cached scoreboards has a box score. Dec 1-7 shows only 37 games in both the scoreboards and pick_log, so some December scoreboard days may be thin.
- Features (as-of: only games dated before the target date; schedule facts known in advance):
  - **DvP**: the opponent's allowed per-minute stat to the player's position group (G/F/C), shrunk to the league rate with 400 pseudo-minutes, divided by the league rate. Combo markets are weighted by league rates. log ratio x10.
  - **Pace**: the mean of both teams' as-of possessions/48 (shrunk with 10 pseudo-games) vs league. log ratio x100.
  - **Rest/fatigue**: team B2B, opponent B2B, 3-in-4, rest advantage (clipped ±2), travel miles/1000 from the previous venue, absolute time-zone shift, visitor at altitude (DEN/UTAH/Mexico City). Geography comes from models/nba_situ/geo.py.
  - Each feature is signed by side (over +1, under -1) and added to logit(model_prob) in an L2 logistic fit on training rows only.
- Baselines: **B0** is the raw model_prob. **B1** is the logistic recalibration of logit(model_prob) fit on the same training rows. This is the fair comparator, because any fitted feature model also gets the recalibration for free.
- Splits: (1) fixed: train Nov 15-30 (n=10,779), test Dec 1-7 (n=4,091, 37 games). (2) Expanding walk-forward: each day is fit on all earlier days, test days Nov 20 to Dec 7 (n=12,249, 114 games).
- Delta CIs: game-clustered bootstrap, 1,000 draws, 95%. Negative means better than B1.

## Results: fixed split (test Dec 1-7, n=4,091)
| model | Brier | LL | dBrier vs B1 [CI] | dLL vs B1 [CI] | raw 60-75% rows (n=1,010, hit 59.70%): mean pred / gap |
|---|---|---|---|---|---|
| B0 raw | 0.24450 | 0.68189 | +0.00173 [-0.00060, +0.00395] | +0.00358 [-0.00162, +0.00893] | 65.03% / -5.33 pts |
| B1 recal | 0.24277 | 0.67830 | — | — | 59.88% / -0.17 |
| F_dvp | 0.24310 | 0.67896 | +0.00033 [-0.00017, +0.00079] | +0.00066 [-0.00036, +0.00160] | 59.93% / -0.23 |
| F_pace_only | 0.24315 | 0.67907 | +0.00038 [-0.00030, +0.00110] | +0.00076 [-0.00063, +0.00225] | 59.73% / -0.03 |
| F_rest_only | 0.24234 | 0.67740 | -0.00043 [-0.00121, +0.00022] | -0.00090 [-0.00251, +0.00043] | 59.88% / -0.17 |
| F_pace_rest | 0.24272 | 0.67817 | -0.00005 [-0.00102, +0.00085] | -0.00014 [-0.00213, +0.00171] | 59.74% / -0.03 |
| F_all | 0.24298 | 0.67868 | +0.00021 [-0.00086, +0.00121] | +0.00038 [-0.00182, +0.00242] | 59.81% / -0.11 |

Training coefficients (per unit above): B1 logit slope 0.434. DvP +0.076 per 10% softer defense, which points the expected way but is tiny (about 1.9 pts at p=0.6). Pace +0.051 per 1%. Own B2B +0.149 toward the over (sign is opposite to intuition; the model probably already over-penalizes B2B, since projection_v4 has back_to_back). Opponent B2B -0.115, travel -0.035/1000 mi, tz -0.049.

## Results: walk-forward (test Nov 20 to Dec 7, n=12,249)
| model | Brier | LL | dBrier vs B1 [CI] | dLL vs B1 [CI] | raw 60-75% rows (n=3,208, hit 60.35%): mean pred / gap |
|---|---|---|---|---|---|
| B0 raw | 0.24609 | 0.68561 | +0.00289 [+0.00155, +0.00428] | +0.00661 [+0.00342, +0.01006] | 65.20% / -4.85 |
| B1 recal | 0.24320 | 0.67900 | — | — | 60.24% / +0.11 |
| F_dvp | 0.24322 | 0.67904 | +0.00002 [-0.00024, +0.00028] | +0.00005 [-0.00051, +0.00059] | 60.24% / +0.11 |
| F_pace_only | 0.24339 | 0.67938 | +0.00019 [-0.00015, +0.00058] | +0.00038 [-0.00032, +0.00119] | 60.22% / +0.13 |
| F_rest_only | 0.24319 | 0.67900 | -0.00001 [-0.00067, +0.00061] | -0.00000 [-0.00133, +0.00127] | 60.25% / +0.10 |
| F_pace_rest | 0.24341 | 0.67943 | +0.00021 [-0.00055, +0.00095] | +0.00044 [-0.00112, +0.00197] | 60.23% / +0.12 |
| F_all | 0.24342 | 0.67946 | +0.00022 [-0.00055, +0.00100] | +0.00046 [-0.00113, +0.00206] | 60.24% / +0.11 |

Calibration by band for each model's own prediction (n, mean p, hit) is in results.json. Walk-forward B0 raw: 60-65 n=1,751 62.3/58.8; 65-70 n=1,028 67.2/61.8; 70-75 n=429 72.2/63.2; 75-80 n=155 77.4/63.2; 80+ n=257 89.7/79.8. B1 recal: 60-65 n=1,437 61.8/62.4; 65-70 n=249 66.9/64.3; 70-75 n=79 72.5/67.1. F_all: 60-65 n=1,634 61.9/62.2; 65-70 n=375 66.9/62.4; 70-75 n=117 72.2/66.7.

## Verdict
- **No feature passes.** None of DvP, pace, rest/fatigue or the combination beats the recalibrated baseline on Brier and LL with a CI excluding zero, in either split. F_rest_only is the best point estimate on the fixed split (-0.00043 Brier, -0.00090 LL) but is flat in walk-forward (-0.00001 / -0.00000).
- **The 60-75% overconfidence (about -5 pts) is removed by the recalibration alone** (slope ~0.43; gap -5.33 to -0.17 fixed, -4.85 to +0.11 walk-forward). The matchup features do not shrink it further. They are not the cause of the bias.
- This matches the Oct 21 NS1 study (research/nba_factors/RESULTS.md: 0/38 situational factors survive vs closing lines, 2023-26).
- Caveat: 3 weeks of 2026-27 data, 37-114 test games. A DvP effect of about 1-2 pts per 10% matchup swing cannot be ruled out, and the sample cannot detect it. Re-run weekly; `python3 build_logs.py && python3 features.py && python3 evaluate.py`.

---
# Phase 2, item 1: role-change features (written Tue Dec 8 2026 3:17 PM PT)
Same evaluation as phase 1 (p2_core.py): B1 = logit recalibration fit on training rows only. Fixed split: train Nov 15-30, test Dec 1-7. Expanding daily walk-forward. Game-clustered bootstrap with 1,000 draws; negative means better. Features use only earlier games.

## NBA (p2_role_nba.py -> phase2_role_nba.json), live Dabble props n=14,870, role coverage 99.1%
Features: last-5 minutes vs season z, last-game minutes jump z, and starter promotion (started last game minus season start rate). Reference term: projection_v4-style role_change = EWM(hl3) - EWM(hl10) of prior minutes, computed on played games only.
| model | fixed Brier / LL (n=4,091, 37 g) | dBrier vs B1 [CI] | dLL vs B1 [CI] | walk-fwd Brier / LL (n=12,249, 114 g) | dBrier vs B1 [CI] | dLL vs B1 [CI] |
|---|---|---|---|---|---|---|
| B1 recal | 0.24277 / 0.67830 | — | — | 0.24320 / 0.67900 | — | — |
| v4-style role term | 0.24241 / 0.67756 | -0.00037 [-0.00088,+0.00015] | -0.00075 [-0.00180,+0.00032] | 0.24318 / 0.67896 | -0.00002 [-0.00029,+0.00026] | -0.00004 [-0.00061,+0.00053] |
| role z only | 0.24258 / 0.67791 | -0.00019 [-0.00092,+0.00058] | -0.00039 [-0.00187,+0.00118] | 0.24315 / 0.67889 | -0.00005 [-0.00043,+0.00032] | -0.00011 [-0.00090,+0.00066] |
| mine (z + jump + start) | 0.24379 / 0.68033 | +0.00102 [-0.00050,+0.00247] | +0.00202 [-0.00103,+0.00498] | 0.24357 / 0.67960 | +0.00037 [-0.00057,+0.00142] | +0.00060 [-0.00133,+0.00277] |
| mine + v4 term | 0.24364 / 0.68003 | +0.00087 | +0.00172 | 0.24361 / 0.67969 | +0.00041 [-0.00055,+0.00146] | +0.00070 [-0.00131,+0.00285] |
Mine on top of the v4 term, walk-forward: dBrier +0.00043 [-0.00057,+0.00150]. **No pass, and nothing beyond v4.** Slices, walk-forward under B1: minutes-up (z>1) n=197 hit 61.4% vs 56.2% predicted; minutes-down (z<-1) n=54 hit 40.7% vs 56.5%; starter promotion n=1,180 hit 57.8% vs 55.9%. The features don't fix any of these out of sample.

## NHL (p2_role_nhl.py -> phase2_role_nhl.json), live Dabble props n=6,673 (5,373 SOG, 1,300 points), coverage 97.7%
Data: per-game EV/PP/SH TOI for all 485 regular-season games (17,459 rows) from the public NHL stats API (fetch_nhl_toi.py; 1.5 s pacing; git-ignored scratch_nhl_toi.csv.gz, 373 KB). Points/SOG come from cached box scores (75% of rows). PP TOI was **not** on disk beyond 39 games.
Features: TOI last-5 vs season z. PP: share of team-max PP TOI, last 3 minus season (pp_promo), and PP minutes last-5 vs season z (pp_z). Line promotion: EV-TOI rank within team F/D, season mean rank minus last-3 rank. First game back after >= 3 missed team games.
| model | fixed Brier / LL (n=2,133, 50 g) | dBrier vs B1 [CI] | dLL vs B1 [CI] | walk-fwd Brier / LL (n=5,405, 127 g) | dBrier vs B1 [CI] | dLL vs B1 [CI] |
|---|---|---|---|---|---|---|
| B0 raw | 0.24114 / 0.67520 | +0.00091 [+0.00003,+0.00169] | +0.00195 [-0.00010,+0.00375] | 0.24016 / 0.67309 | +0.00048 [-0.00015,+0.00112] | +0.00100 [-0.00039,+0.00241] |
| B1 recal | 0.24023 / 0.67326 | — | — | 0.23967 / 0.67209 | — | — |
| TOI z | 0.24006 / 0.67291 | -0.00017 [-0.00098,+0.00056] | -0.00034 [-0.00203,+0.00116] | 0.23948 / 0.67169 | -0.00020 [-0.00067,+0.00029] | -0.00040 [-0.00137,+0.00061] |
| **PP (promo + z)** | 0.24002 / 0.67296 | -0.00021 [-0.00201,+0.00148] | -0.00030 [-0.00402,+0.00318] | 0.23873 / 0.67026 | **-0.00094 [-0.00212,+0.00016]** | **-0.00183 [-0.00428,+0.00044]** |
| line promotion | 0.24022 / 0.67323 | -0.00001 | -0.00002 | 0.23975 / 0.67225 | +0.00007 [-0.00001,+0.00017] | +0.00015 [-0.00003,+0.00035] |
| all role | 0.24003 / 0.67298 | -0.00020 [-0.00198,+0.00146] | -0.00028 [-0.00407,+0.00318] | 0.23895 / 0.67070 | -0.00072 [-0.00189,+0.00049] | -0.00139 [-0.00381,+0.00116] |
| all + first-back | 0.24003 / 0.67298 | -0.00020 | -0.00028 | 0.23900 / 0.67080 | -0.00067 | -0.00130 |
Fixed-split coefficients: PP z +0.222 and PP promo +0.135 toward the over (more PP time, more output), TOI z +0.139 when used alone. **No pass**: every CI crosses zero. PP is the closest (walk-forward). It is worth re-running as more days settle; it does not need a new build.
Slice: points-under rows are overconfident even after B1. Fixed split n=161: hit 48.5% vs 58.4% predicted. Walk-forward n=347: 54.5% vs 58.6%.

## Kalshi NHL points legs we logged (p2_kalshi_nhl_pts.py -> phase2_kalshi_nhl_points.json)
215 unique tickers with a model_p and a box score. NO side: n=191, hit 83.8% vs model 86.3% vs ask 82.5%. When PP time was rising (pp_z>0): n=88, hit 80.7% vs model 86.7% (ask 83.0%). Otherwise (pp_z<=0): n=103, hit 86.4% vs model 86.0%. This points the same way as the Dabble PP coefficient but is descriptive only, at small n.

## Cagnoni (Kalshi KXNHLPTS 1+ NO legs, from data/real_kalshi_combos.jsonl; not in pick_log)
| date | model_p | NO ask | B1 recal | +TOI z | +PP | all role | features | actual points |
|---|---|---|---|---|---|---|---|---|
| Dec 3 | 0.8218 | 0.63 | 0.7764 | 0.7890 | 0.8184 | 0.8186 | toi_z -0.51, pp_z -0.62, line +1.42 | 0 (NO won) |
| Dec 4 | 0.8219 | 0.62 | 0.7663 | 0.7714 | 0.8040 | 0.8053 | toi_z -0.09, pp_z -0.57 | 1 (NO lost) |
| Dec 8 | 0.7548 | 0.57 | 0.7104 | 0.7043 | 0.7295 | 0.7279 | toi_z +0.33, pp_z -0.60, line +0.60 | pending |
**Verdict on Cagnoni:** recalibration alone moves Dec 8 from 75.5% to 71.0%. The TOI-role term moves it only slightly further toward Kalshi (70.4%). The PP terms move it *away* (72.9%), because his PP minutes have been falling. The role features do not explain the 75.5% vs 57% gap. Two leads that fit better:
- He missed Oct 27 to Nov 27 (no games in that span), so his season sample is only 15 games.
- The general points-under overconfidence above, which is 4-10 points even after recalibration.
A points-under-specific shrink is the next candidate.

---
# Phase 2, item 2: game script (written Tue Dec 8 2026 3:19 PM PT) — p2_game_script.py -> phase2_game_script.json
Lines come from the latest DraftKings pregame capture in data/game_lines.db (read-only; pull_game_lines.py), taken only if it was fetched **before** the first prop forecast for that game, so there is no look-ahead. I tried the Kalshi SPREAD/TOTAL ladders in pick_log first and dropped them: many first snapshots are degenerate (~0/1 prices at every line).
- **Coverage:** NBA 51.5% of rows (72 games had a capture fetched before the forecast); missing values are neutral (0). NHL 100% (157 games).
- **NBA features:** blowout risk (|team expected margin|/10) split into starters and bench, team expected margin, and total vs the as-of league mean.
- **NHL features:** total only. Team margin from the ±1.5 puck line is not informative.

| model | fixed Brier / LL | dBrier vs B1 [CI] | dLL vs B1 [CI] | walk-fwd Brier / LL | dBrier vs B1 [CI] | dLL vs B1 [CI] |
|---|---|---|---|---|---|---|
| NBA B1 (fixed n=4,091; wf n=12,249) | 0.24277 / 0.67830 | — | — | 0.24320 / 0.67900 | — | — |
| NBA blowout (starter/bench) | 0.24257 / 0.67794 | -0.00020 [-0.00123,+0.00083] | -0.00036 [-0.00249,+0.00178] | 0.24312 / 0.67886 | -0.00008 [-0.00062,+0.00043] | -0.00014 [-0.00122,+0.00092] |
| NBA total | 0.24282 / 0.67841 | +0.00005 [-0.00017,+0.00025] | +0.00011 | 0.24338 / 0.67939 | +0.00018 [-0.00011,+0.00048] | +0.00039 [-0.00021,+0.00098] |
| NBA team margin | 0.24282 / 0.67841 | +0.00005 | +0.00010 | 0.24329 / 0.67918 | +0.00009 | +0.00018 |
| NBA all script | 0.24272 / 0.67826 | -0.00005 [-0.00116,+0.00103] | -0.00005 [-0.00233,+0.00223] | 0.24337 / 0.67940 | +0.00017 [-0.00040,+0.00073] | +0.00040 [-0.00079,+0.00158] |
| NHL B1 (fixed n=2,133; wf n=5,405) | 0.24023 / 0.67326 | — | — | 0.23967 / 0.67209 | — | — |
| NHL total | 0.24014 / 0.67307 | -0.00009 [-0.00015,-0.00002] | -0.00019 [-0.00031,-0.00005] | 0.23971 / 0.67215 | +0.00003 [-0.00014,+0.00022] | +0.00006 [-0.00031,+0.00044] |

- **Verdict: no pass.** The NHL total's fixed-split gain is significant but tiny, and it does not hold in the walk-forward.
- The NBA blowout coefficients point the expected way for bench players (-0.18 per 10 points of spread toward the over). For starters they point the unexpected way (+0.09). Neither CI excludes zero.
- **Slice, walk-forward:** starters in games with a spread of 10 or more, n=570: hit 55.6% vs 55.0% predicted under B1. The model already handles blowout risk about right.

---
# Phase 2, item 3: back-to-back retest (written Tue Dec 8 2026 3:20 PM PT) — p2_b2b.py -> phase2_b2b.json
Framed as a **candidate base-model correction, not a promotion**. Bias = hit minus predicted, with game-clustered bootstrap CIs. The "raw" column covers all days; the "B1 wf" column uses walk-forward recalibrated predictions.

## NBA (n=14,870; team B2B rows 2,126, opponent B2B rows 2,124)
| slice | raw: n, hit vs p, bias [CI] | B1 walk-fwd: n, hit vs p, bias [CI] |
|---|---|---|
| team B2B, overs | 738 (33 g): 53.7% vs 48.5%, **+5.2 [+0.6,+9.8]** | 574: 55.6% vs 52.0%, +3.6 [-1.6,+9.5] |
| team B2B, unders | 1,388: 54.1% vs 60.6%, **-6.5 [-11.1,-1.9]** | 1,093: 53.8% vs 58.3%, -4.5 [-9.4,+0.6] |
| opp B2B, overs | 798: 49.9% vs 49.6%, +0.3 [-3.6,+4.2] | 641: 49.5% vs 52.5%, -3.0 [-7.8,+1.5] |
| opp B2B, unders | 1,326: 59.4% vs 60.0%, -0.7 [-4.9,+3.6] | 1,021: 59.5% vs 58.2%, +1.3 [-3.3,+6.0] |
| neither, all | 11,375: 56.5% vs 55.6%, +0.9 [-0.1,+1.8] | 9,396: 56.7% vs 55.5%, +1.2 [+0.2,+2.2] |

**Yes: the base model over-penalizes the player's own team being on a back-to-back.** Overs on B2B hit about 5 points more than the model says, and unders about 6.5 points less. This confirms the phase-1 sign.

Correction terms on top of B1 (each signed by side):
| model | fixed (n=4,091) dBrier [CI] | dLL [CI] | walk-fwd (n=12,249) dBrier [CI] | dLL [CI] |
|---|---|---|---|---|
| team B2B only (coef +0.086) | -0.00032 [-0.00070,+0.00001] | -0.00068 [-0.00145,-0.00001] | -0.00013 [-0.00038,+0.00012] | -0.00029 [-0.00080,+0.00022] |
| **team + opp B2B** (coef +0.117 / -0.097) | **-0.00061 [-0.00112,-0.00021]** | **-0.00127 [-0.00231,-0.00045]** | -0.00026 [-0.00056,+0.00004] | -0.00054 [-0.00116,+0.00008] |
- The team + opponent version beats B1 on both metrics with CIs excluding zero on the fixed split. In the walk-forward it improves both, but the CIs just touch zero.
- **Status: candidate base-model correction**, the strongest result in phase 2 so far. Recommended next step: fix the B2B penalty inside the NBA projection itself (projection_v4 back_to_back), then re-check with Dec 8-14 data. Not promoted.

## NHL (n=6,675 after the team join; 2 duplicate rows from a same-name/date join; team B2B rows 1,156)
| slice | raw | B1 walk-fwd |
|---|---|---|
| team B2B, overs | 530 (36 g): 49.6% vs 54.2%, -4.6 [-9.9,+1.3] | 421: 47.3% vs 55.6%, **-8.3 [-15.3,-1.9]** |
| team B2B, unders | 626: 58.6% vs 61.2%, -2.6 [-5.6,+0.1] | 506: 60.3% vs 60.4%, -0.1 [-3.0,+3.1] |
| team B2B, all | 1,156: 54.5% vs 58.0%, **-3.5 [-6.0,-1.0]** | 927: 54.4% vs 58.2%, **-3.8 [-6.9,-0.6]** |
| not B2B, all | 5,519: 58.9% vs 58.2%, +0.7 [-0.7,+1.9] | 4,478: 59.0% vs 58.1%, +1.0 [-0.6,+2.4] |
- NHL goes the **opposite** way from NBA. The model is *too optimistic* on B2B overs (about 8 points after B1). A signed B2B term does not fix it: fixed split +0.00000; walk-forward **+0.00063 [+0.00004,+0.00131]**, i.e. worse, because NHL unders on B2B are priced fine.
- An over-only NHL B2B term would be a new, post-hoc hypothesis. I logged it as a candidate for the NHL Specialist and did not test it here, to avoid fitting to noise.

---
# Phase 2, item 4: recent form vs the model's own projection (written Tue Dec 8 2026 3:21 PM PT) — p2_form.py -> phase2_form.json
- **Feature:** log((form + 0.5) / (projected_stat + 0.5)), signed by side. Form is an EWM with half-life 3 games (the pre-chosen primary, roughly a 5-10 game weighting) of the market's stat over earlier games only. Variants: last-5 mean, last-10 mean, and EWM + "hot" (last-5 minus own season).
- **Data:** projected_stat is the live pick_log value, pulled read-only by rowid. Rows without a projection are dropped: NBA n=14,236 (99.2% have form), NHL n=6,060 (97.5%).

| model | fixed Brier / LL | dBrier vs B1 [CI] | dLL vs B1 [CI] | walk-fwd Brier / LL | dBrier vs B1 [CI] | dLL vs B1 [CI] |
|---|---|---|---|---|---|---|
| NBA B1 (fixed n=3,898, 37 g; wf n=11,710, 114 g) | 0.24245 / 0.67764 | — | — | 0.24295 / 0.67846 | — | — |
| **NBA form EWM (primary)** | 0.24116 / 0.67489 | **-0.00129 [-0.00239,-0.00021]** | **-0.00275 [-0.00501,-0.00051]** | 0.24166 / 0.67564 | **-0.00129 [-0.00200,-0.00057]** | **-0.00282 [-0.00427,-0.00127]** |
| NBA form last-5 | 0.24179 / 0.67626 | -0.00066 [-0.00149,+0.00020] | -0.00137 [-0.00310,+0.00040] | 0.24248 / 0.67743 | -0.00048 [-0.00100,+0.00006] | -0.00103 [-0.00211,+0.00007] |
| NBA form last-10 | 0.24138 / 0.67534 | -0.00107 [-0.00236,+0.00022] | -0.00230 [-0.00497,+0.00039] | 0.24169 / 0.67573 | -0.00127 [-0.00201,-0.00050] | -0.00274 [-0.00427,-0.00120] |
| NBA form EWM + hot | 0.24078 / 0.67406 | -0.00167 [-0.00285,-0.00051] | -0.00357 [-0.00598,-0.00120] | 0.24129 / 0.67486 | -0.00166 [-0.00251,-0.00085] | -0.00361 [-0.00535,-0.00192] |
| NHL B1 (fixed n=1,920; wf n=4,889) | 0.24024 / 0.67328 | — | — | 0.23965 / 0.67202 | — | — |
| NHL form EWM | 0.24003 / 0.67280 | -0.00021 [-0.00076,+0.00030] | -0.00048 [-0.00161,+0.00057] | 0.23974 / 0.67219 | +0.00009 [-0.00036,+0.00048] | +0.00016 [-0.00078,+0.00099] |
| NHL form last-10 | 0.24018 / 0.67312 | -0.00006 | -0.00015 | 0.23949 / 0.67169 | -0.00016 [-0.00055,+0.00019] | -0.00033 [-0.00113,+0.00039] |

**NBA: PASSES out of sample, on both splits and both metrics, with CIs excluding zero.** This is the first matchup-lane feature to do so.
- **Coefficient:** +0.81 per unit of log gap (fixed). When a player's recent production runs above the live projection, overs hit more than the model says, so the projection under-weights recent form.
- **"Hot" term:** -0.38. Given the EWM, a very short last-5 spike partly mean-reverts.
- **Calibration by band, walk-forward:**

| band | B1 | form EWM |
|---|---|---|
| 60-65 | n=1,336: 61.9 / 62.5 | n=1,498: 62.0 / 63.7 |
| 65-70 | n=240: 66.9 / 64.6 | n=426: 67.1 / 67.6 |
| 70-75 | n=77: 72.6 / 67.5 | n=119: 72.2 / 74.8 |
| 80+ | n=92: 85.6 / 93.5 | n=110: 85.6 / 94.6 |

  Values are predicted / hit. The form term spreads probabilities out (more rows above 60%) and stays calibrated through 75%. The 60-75% band overconfidence remains fixed: raw-model 60-75% rows hit 60.7% vs 59.9% predicted.
- **Slice, walk-forward:** form >= 25% below projection, n=882: hit 64.4% vs B1 56.8% and form model 60.2%.
- **Caveat:** 4 variants were tried. The primary (EWM) was chosen before seeing results, and it passes on its own. Data covers 3 weeks.
- **Status:** strong candidate for the NBA base model (a recent-form residual on top of the projection). Recommended next step: re-check on Dec 8-14, then route it through the normal promotion gate. Not promoted here.

**NHL: no pass.**

---
# Phase 2, item 5: size / defender height (written Tue Dec 8 2026 3:23 PM PT) — p2_size.py -> phase2_size.json
- **Data:** heights come from data/nba_factors/athletes (826 ESPN bios; static). 88.4% of current-season players have a height, and 92.9% of rows have the feature. **Wingspan is not on disk.**
- **Feature:** player height minus the "likely defender" height. The proxy is the minutes-weighted height of the opponent's same-position (G/F/C) players over the opponent's earlier games. Scaled per 2 inches and signed by side.
- **Tests:** rebounds/blocks-type markets (n=3,003 rows), points, all markets, and rebounds + points split.

| model | fixed dBrier vs B1 [CI] | dLL [CI] | walk-fwd dBrier vs B1 [CI] | dLL [CI] |
|---|---|---|---|---|
| size, reb/blk markets | +0.00016 [-0.00017,+0.00047] | +0.00032 [-0.00035,+0.00096] | +0.00008 [-0.00012,+0.00027] | +0.00015 [-0.00023,+0.00054] |
| size, points | +0.00005 [-0.00002,+0.00012] | +0.00009 | +0.00009 [-0.00002,+0.00021] | +0.00017 |
| size, all markets | -0.00009 [-0.00034,+0.00013] | -0.00019 [-0.00070,+0.00026] | +0.00009 [-0.00009,+0.00028] | +0.00018 |
| size split | +0.00021 [-0.00011,+0.00050] | +0.00041 | +0.00016 [-0.00007,+0.00039] | +0.00033 |

B1 is the same as item 1: fixed n=4,091, Brier 0.24277; walk-forward n=12,249, Brier 0.24320.
- **No signal: no pass.** Per the brief, **IDEA-277 (wingspan) is skipped** because defender height shows nothing.
- The proxy is coarse (a position-group average, not tracked assignments). Player-vs-elite-defender assignments remain blocked on data (see BACKLOG item 7).

---
# Edge Scout IDEA-2026-12-08-273, NHL part: first game back from injury (written Tue Dec 8 2026 3:24 PM PT) — p2_idea273.py -> phase2_idea273_nhl_return.json
**Definition:** G1 back = missed 3 or more straight team games (same team), then played. G2 = the next game. The projection is an EWM (half-life 5) of prior TOI, standing in for the model's decayed-history TOI; the model's own TOI projection is not logged. Requires 5 or more prior games.

| | n (games) | actual TOI | projected | residual, min [CI] |
|---|---|---|---|---|
| G1 back | 203 (155) | 14.13 | 14.25 | -0.12 [-0.49,+0.28] (-0.8%) |
| G2 back | 175 (136) | 14.94 | 14.53 | +0.41 [-0.00,+0.84] (+2.8%) |
| regular | 13,226 (410) | 16.85 | 16.75 | +0.10 [+0.05,+0.14] |

Live Dabble rows, G1 back:
- overs: n=45, hit 60.0% vs raw 55.9%; B1 walk-forward n=38, bias -0.7 [-14.8,+15.3].
- unders: n=51, hit 64.7% vs 62.3%; B1 walk-forward bias +3.3 [-10.7,+17.4].

G2 is similar and flat.

**Not supported for NHL:** decayed TOI history does not overstate first-game-back ice time. **The NFL part was not done** (I didn't get to the snap-count data this round). It stays queued, along with IDEA-274 (NFL wk 17-18).

---
# Edge Scout IDEA-2026-12-08-276: does the shipped teammate-out feature earn its keep? (written Tue Dec 8 2026 3:24 PM PT) — p2_idea276.py -> phase2_idea276_teammate_out.json
**Label: TOO SHORT.** ESPN injury snapshots (data/raw/nba_v2/injuries) begin Nov 25, so there are only 12 days of rows (Nov 25 to Dec 7).
- **Flag:** a rotation teammate (as-of 20+ mpg over 3+ games) listed Out in the latest snapshot stamped before the row's forecast.
- **Sample:** 8,560 rows; 5,214 (61%) have a teammate out.

| slice | raw: n, hit vs p, bias [CI] | B1 walk-fwd: n, bias [CI] |
|---|---|---|
| teammate out, overs | 2,044 (66 g): 51.0% vs 50.2%, +0.8 [-2.1,+3.7] | 1,183: -3.6 [-7.3,+0.2] |
| teammate out, unders | 3,170: 59.2% vs 58.8%, +0.4 [-2.2,+2.8] | 1,778: +1.5 [-1.9,+5.0] |
| none out, overs | 1,264: 52.7% vs 52.4%, +0.3 [-3.6,+3.7] | 722: -2.4 [-7.3,+2.8] |
| none out, unders | 2,082: 60.1% vs 58.2%, +2.0 [-1.2,+5.1] | 1,143: +3.1 [-0.7,+6.5] |

Walk-forward (test Nov 30 to Dec 7, n=4,826, 44 games), against B1 (Brier 0.24342):
- teammate-out flag: dBrier -0.00014 [-0.00093,+0.00073].
- minutes lost: dBrier +0.00015 [-0.00054,+0.00099].

**Reading:** the raw model is calibrated about equally with and without a missing rotation teammate (biases within ±2 points, all CIs include 0), and an extra out-term adds nothing. There is no sign the shipped feature over- or under-reacts, but the sample is too short to certify it. Re-run once 14+ days of snapshots exist (from about Dec 9).

# Scout hypotheses
- **2026-11-30-107 (defender-pair coefficients):** blocked on data. Pair matchup minutes are not on disk (data/raw/nba_tracking is archived to Drive); this needs a matchup-data source. Not built.
- **2026-11-30-108 (per-player INGARCH streak):** partly covered by item 4. The "hot" term (last-5 minus season, given the EWM) fits **negative** (-0.38): short streaks partly mean-revert beyond what the EWM captures. A full INGARCH model is not built; it stays queued.
- **IDEA-274 (NFL weeks 17-18 motivation):** skipped per the brief and queued.

---
# Phase 3 (written Tue Dec 8 2026 3:33 PM PT): gate, packaging, forward scorer
- **Preregistration:** the rule and frozen coefficients for 4 terms (PREREG_PHASE3.md, phase3_frozen_terms.json) were committed in **a7f990528 at 3:29 PM PT Dec 8**, before Dec 8 tips.
- **Gate:** run per the documented rules (PROMOTION_PACKAGE.md; output phase3_gate.json). **0 of 4 pass.** NBA form fails only the every-night rule (15/17 nights) and passes pooled + Holm (p 0.0016). All four are PENDING on the prospective rule.
- **Promotion:** nothing promoted. No config or queue path exists without editing engine source. The ready-to-apply promotion_patch.diff passes `git apply --check` and ships every term live:false.
- **Forward scorer:** p3_forward.py, run by hand, read-only, no cron. It was smoke-tested on Dec 5-7 (in-sample) data, and the smoke output was discarded. As of this commit it reports no settled Dec 8+ rows.

## Item 2: back-to-back terms (fit on train only)
| | fixed n | dBrier [CI] | dLL [CI] | WF n | dBrier [CI] | dLL [CI] |
|---|---|---|---|---|---|---|
| NBA team+opp B2B | 4,091 | -0.00061 [-0.00112,-0.00021] | -0.00127 [-0.00231,-0.00045] | 12,249 | -0.00026 [-0.00056,+0.00004] | -0.00054 [-0.00116,+0.00008] |
| NHL B2B per side | 2,133 | -0.00047 [-0.00090,-0.00005] | -0.00094 [-0.00181,-0.00009] | 5,405 | +0.00041 [-0.00024,+0.00108] | +0.00086 [-0.00046,+0.00223] |

NBA walk-forward team-B2B slice: n=1,667, hit 54.4%, B1 56.2% → term 55.6%. Gate: FAIL for both. The NHL handoff is in HANDOFF_NHL_B2B.md.

## Item 3: NHL points-under calibration (own intercept + slope for NHL player_points unders)
- **Fixed** (n=2,133): dBrier -0.00021 [-0.00039,-0.00002], dLL -0.00049 [-0.00090,-0.00005]. Points-under slice n=161: hit 48.5%, B1 58.4% → term 57.1%.
- **Walk-forward** (n=5,405): dBrier +0.00003 [-0.00034,+0.00035].
  - Points-under slice n=347: hit 54.5%, B1 58.6% → term **54.6%**, so calibration-in-the-large is fixed.
  - The slice's Brier got slightly worse (0.24659 → 0.24727), meaning resolution was lost.
- **Gate scope** (NHL points rows, n=1,014): 6/12 nights, Holm p 0.757 → FAIL.
- **Kalshi KXNHLPTS NO legs** (n=191, walk-forward-fit per leg date): term 79.2% vs hit 83.8%. Brier 0.1323 vs B1 0.1309 vs ask 0.1286. Term vs B1 +0.00149 [-0.00282,+0.00537].
- **Cagnoni Dec 8:** 75.5% raw → 71.0% B1 → **64.9%** with the term (Kalshi NO ask 57%).
