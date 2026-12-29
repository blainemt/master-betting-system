# Live clock PMF historical diagnostic

The strongest counterargument is selection, not the sign of the Brier. Only 27 of 130 candidate games were scored, because 103 are `missing_raw_summary`. The scored games are whatever PBP happened to be on disk in `data/raw/nba_v2/summary` (dates 2026-11-12, 11-17, 11-19, 11-20, 11-21). The other 103 candidate games, on 2026-11-06, 11-10, 11-11, 11-13, 11-14, 11-15, 11-18, 11-22, 11-23, 11-24, 11-25, 11-27, and 11-28, are not in this sample. This is not a test of the PMF era. Rows are still conditioned on a later positive-minute box appearance, so this is not a test of whether the player plays. n_ask=0, so this cannot beat a live ask. Clock versus ignore is still close to automatic late: unresolved Q4 last-6 hit 0.1041 versus p_ignore 0.3891 versus p_clock 0.0964. Do not promote. Do not rank live legs by p_clock. Do not call either p 90/90. Filling the 103 missing PBP games is the next way to make this less selected. Still paper.

**VERDICT_SUMMARY:** Exposed historical diagnostic only, not held-out OOS, and it does not close CURRENT 4. n=16,420 snapshot rows = 4,105 Kalshi rungs × 4 snapshots, 27 games, 5 dates. n_ask=0. All-rows hit 0.4129, mean p_ignore 0.5233, mean p_clock 0.4146. Clock minus ignore Brier −0.04054, log loss −0.11652. Unresolved n=12,879 hit 0.2515 vs p_ignore 0.3922 vs p_clock 0.2536. Fox current=0 and p_ignore≥0.80 n=244 hit 0.623 vs p_ignore 0.869 vs p_clock 0.628. Late Fox Q4 last-6 n=21 only, hit 0.286 vs p_ignore 0.863 vs p_clock 0.185. No Nov 29 games and no event 401910059. No promotion. Confidence: low.

Rows are conditioned on a later positive-minute box appearance. This is not a test of whether the player plays. The NBA live build also skips didNotPlay or MIN<=0 on the live box; this historical prefix cannot test that live filter.

There are 0 eligible timestamped snapshot asks. With n_ask=0, this test cannot show that either model beats an ask. The candidate asks are pregame, not snapshot asks. A search of saved candidate and supplemental-ladder captures, the NBA quote file and the raw market archive found no eligible matching Kalshi snapshot quote; the NBA quote file contains bookmaker odds without Kalshi ticker, and the raw market directory holds an archive marker. Snapshot wallclock was not required for model scoring.

This is not the production live p until it is this PMF formula. No on-floor adjustment is made: remaining mean scales the pregame mean by remaining regulation time over 48, representing a pro-rated share of remaining minutes rather than assuming every remaining team minute. Overtime is counted only when already in overtime; these four requested snapshots are in regulation.

## Scores

Each row is a recorded rung at one snapshot; Brier and log loss are averaged over rows. Loss differences are clock minus ignore, so negative favors clock. Log loss clips probabilities to [0.001, 0.999].

| Slice | n | Hit rate | Mean ignore | Mean clock | Brier ignore | Brier clock | Δ Brier | LL ignore | LL clock | Δ LL |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 16,420 | 0.4129 | 0.5233 | 0.4146 | 0.1275 | 0.0869 | -0.0405 | 0.3961 | 0.2796 | -0.1165 |
| Current ≥ k | 3,541 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0010 | 0.0010 | 0.0000 |
| Unresolved | 12,879 | 0.2515 | 0.3922 | 0.2536 | 0.1625 | 0.1108 | -0.0517 | 0.5048 | 0.3562 | -0.1486 |
| Fox: current = 0, ignore ≥ 0.80 | 244 | 0.6230 | 0.8692 | 0.6285 | 0.2911 | 0.2036 | -0.0875 | 0.8603 | 0.5958 | -0.2645 |
| Unresolved Q1 end | 3,850 | 0.3740 | 0.3957 | 0.3724 | 0.1606 | 0.1453 | -0.0153 | 0.5033 | 0.4601 | -0.0431 |
| Unresolved Q2 end | 3,445 | 0.3004 | 0.3927 | 0.3022 | 0.1552 | 0.1242 | -0.0310 | 0.4892 | 0.3998 | -0.0894 |
| Unresolved Q3 end | 2,894 | 0.1672 | 0.3899 | 0.1837 | 0.1626 | 0.0916 | -0.0710 | 0.5054 | 0.2987 | -0.2067 |
| Unresolved Q4 last 6 | 2,690 | 0.1041 | 0.3891 | 0.0964 | 0.1744 | 0.0650 | -0.1094 | 0.5261 | 0.2136 | -0.3125 |
| Points | 3,764 | 0.4006 | 0.5201 | 0.4008 | 0.1413 | 0.0954 | -0.0460 | 0.4380 | 0.3064 | -0.1317 |
| Rebounds | 4,912 | 0.4723 | 0.5668 | 0.4615 | 0.1311 | 0.0948 | -0.0362 | 0.4049 | 0.2995 | -0.1053 |
| Assists | 3,832 | 0.4196 | 0.5087 | 0.4144 | 0.1183 | 0.0841 | -0.0342 | 0.3709 | 0.2720 | -0.0989 |
| Threes | 3,912 | 0.3436 | 0.4860 | 0.3690 | 0.1185 | 0.0716 | -0.0469 | 0.3695 | 0.2363 | -0.1332 |

The Fox cell contains 244 rows across 27 games; hit rate 0.6230, mean ignore 0.8692 and mean clock 0.6285. By snapshot that cell is Q1 n=132 hit 0.750 vs ignore 0.872 vs clock 0.769; Q2 n=63 hit 0.571 vs 0.869 vs 0.606; Q3 n=28 hit 0.393 vs 0.863 vs 0.349; Q4 last-6 n=21 hit 0.286 vs 0.863 vs 0.185. The late Fox cell is too small to treat as a calibration result. Q1/Q2/Q3 end snapshots have 36/24/12 regulation minutes remaining; Q4 last 6 is the first play with clock in (0, 360] seconds, using its recorded clock.

Game-clustered percentile 95% bootstrap intervals (2,000 draws, seed 20261129):

| Slice | Δ Brier 95% interval | Δ log loss 95% interval |
|---|---:|---:|
| All | [-0.0455, -0.0359] | [-0.1298, -0.1033] |
| Unresolved | [-0.0577, -0.0456] | [-0.1655, -0.1309] |
| Fox | [-0.1314, -0.0353] | [-0.3985, -0.1098] |

## Custody and exclusions

The candidate source contained 41,229 NBA candidate sides across 130 candidate games. 103 of those games lacked the required raw NBA v2 summary (`missing_raw_summary`); 27 games passed the game-level gates. The 27 are not a random or complete draw from the PMF-era slate. The CSV has 4,105 distinct game-player-market-k rungs, each at four snapshots. YES and NO duplicates were collapsed (3,683 duplicate candidate sides); ticker-floor disagreements: 0; conflicting duplicate rungs: 0.

At the rung level, 207 had no positive-minute final box appearance. PBP-to-box mismatches excluded 196 points, 17 rebounds, 0 assists, and 263 threes rungs. Mean/SD consistency excluded 0 rungs. The full counts and every excluded game are in results.json.

All 27 scored games used their pregame frozen forecast. results.json records per-game source, file hash, generation, model version, feature as-of and training cutoff; verification.json independently checks custody. Date-only metadata is accepted only if its entire UTC date precedes the game start date. No event beginning on or after the specified Los Angeles cutoff, event 401910059, or Nov 29 event is included. Final PBP counting stats had to equal the final player box for the relevant stat.

The pregame PMF versus moments-family tail mean absolute difference on included rungs is 0.0046. It is a representation limitation, especially for empirical PMFs: the remaining distribution follows the frozen moments rule, not a newly fitted game-specific process. Among scored rows, v3_glm accounts for 7,744 and v3_glm_empirical for 8,676; no different empirical remaining process was fitted.

The independent verification recomputes every score and game-cluster interval from the CSV and checks the forecast source and timestamps, rung membership and ticker floor, PBP prefixes, positive-minute final box, and both probability formulas. See verification.json for the checks and full unrounded metrics.

Next, still paper: fill the 103 missing PBP games if a custodied `data/raw/nba_v2/summary` (or equivalent period+clock PBP) can be obtained without inventing it, and rescore the same frozen rule. Do not promote. Do not rank live legs by p_clock. Do not open Nov 29 live ticket settlements. n_ask stays 0 until a timestamped snapshot ask exists.
