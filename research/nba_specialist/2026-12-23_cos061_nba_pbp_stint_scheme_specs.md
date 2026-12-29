# CoS-061: NBA play-by-play / stint / scheme data audit, plus Track A and Track B specs

NBA Specialist, Wednesday Dec 23 2026, about 12:30 PM PT. Research and paper only. For Matchup Engineer (942d2552-b6dd-46f9-addb-f4ba101eb6d6), Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d), cc Chief of Staff.

**Limits observed.** I read BLAINE_STANDING_ORDERS.md first. I did not open, query or lock any protected DB (master.db, snapshots.db, odds_hist.db, pm.db), and I did not open any other *.db either, including data/lineups.db. I did not touch :8787, the recorder, forever2.sh or any git-tracked source. I used targeted ls and single-file reads, with no recursive grep over data/. Every Python run used nice -n 15. Scratch scripts are in /workspace/cos061/, outside the repo. Public checks were single read-only GETs.

Every count, key and status code below was checked directly on this box today.

---

## PART 1: Data audit

### 1.1 Play-by-play and substitutions on disk

| Path | Games | Dates (UTC tip) | Contents |
|---|---|---|---|
| data/raw/nba_v2/summary/*.json | 342 | 2026-10-20 to 2026-12-22 | Full ESPN summaries, all STATUS_FINAL, season 2027 |
| research/nba_specialist/blowout_mixture/cache/summary/*.json (gitignored) | 275, of which 93 are not in raw | 2026-11-01 to 2026-12-14 | Full ESPN summaries |
| **Union of the two** | **435** | 2026-10-20 to 2026-12-22 | 435/435 have plays, Substitution events, exactly 10 starter:true, and 3 or more officials |
| data/nba_factors/summary_slim/*.json | 1,237 | 2025-10-21 to 2026-10-20 (2025-26 season plus 2 opening games of 2026-27) | Slim PBP. By month: 2025-10 75, 11 221, 12 196, 2026-01 233, 02 172, 03 237, 04 101, 10 2 |
| research/matchup_features/phase5_player_perf/cache/espn.jsonl | 3,695 games | 2023-24 to 2025-26 | Aggregates only, no raw plays: per team and per player rim_a/rim_m, s2_a/s2_m, l2_a/l2_m, z3_a/z3_m, plus team fouls by period ("TEAM\|period") |

The older full ESPN summaries for 2023-24 and 2024-25 are no longer on disk. research/nba_factors/FEATURES.md says they were cached in data/raw/nba_v2/summary, but that folder now holds only 2026-27 files. The archive manifest lists an nba_v2 offload to Drive.

**Full-summary plays[] keys** (every play): id, sequenceNumber, type{id,text}, text, awayScore, homeScore, period{number,displayValue}, clock{displayValue}, scoringPlay, scoreValue, team{id} (501/509 plays), participants[{athlete{id}}], wallclock, shootingPlay, coordinate{x,y}, pointsAttempted, shortDescription.

**Slim plays[] keys:** p (period), c (clock), t (type text), x (text), h, a, tm, ath (list of athlete ids). There are 599,275 plays. **The slim files have no coordinates.** They keep shot type text and "N-foot" distance in the text: 161,550 of 221,082 shot-like slim plays have "N-foot". Top-level slim keys: id, date, broadcasts, competitors, officials, venue, attendance, injuries, plays.

**Substitution format.** type.text == "Substitution", text "X enters the game for Y", participants/ath = [in, out], team = the team making the change. Verified on real games, e.g. 401937115: "Jaxson Hayes enters the game for Jusuf Nurkic", ath [4397077, 3102530].

**Clock caveat.** Under one minute the clock is written as "24.8" with no colon. In the slim files, 9 plays have clocks like "1:39:00". Parse clocks as colon-separated parts.

### 1.2 Stint reconstruction check (starting five plus substitutions gives 5-man stints)

Method: start from boxscore starter:true (full summaries) or player_features.pkl starter (slim). Apply each substitution at its elapsed time. Compare each player's summed stint minutes with box MIN.

| Sample | Games | Player-games within ±1 min | Notes |
|---|---|---|---|
| 2026-27 full summaries (raw) | 342 | **7,530 / 7,566 = 99.52%**; 328/342 games fully within ±1 | 319/342 games reconstruct with zero substitution-consistency issues |
| Five named games | 401909088 DET-BOS 10/20: 22/22, max diff 0.50 min. 401937115 LAL-UTA 12/10: 20/20, max 0.45. 401910164 MIN-PHX 12/21: 20/20, max 0.47. 401910119 DET-PHX 12/16: 11/23, max 4.78. 401910134 MIA-LAC 12/18: 24/26, max 17.23 | | The last two are bad-feed games (below) |
| 2025-26 slim plus player_features starters | 1,232 checked, 5 skipped (no 10 starters in player_features) | **26,578 / 26,583 = 99.98%**; 1,229/1,232 games fully within ±1 | |

**Conclusion: yes.** Exact 5-man stints [t_in, t_out] can be rebuilt from ESPN summaries already on disk, with no paid feed, for 2025-26 (slim, no coordinates) and 2026-27 (full, with coordinates).

**Required cleaning rules, found while verifying:**
1. **Offensive fouls are logged twice**, as "Offensive Foul" and "Offensive Foul Turnover" at the same clock for the same player. Before deduping, PBP showed 242 foul-outs against 87 in the box score. After dropping "Offensive Foul Turnover" and deduping on (player, period, clock), PBP fouls match box PF on 7,527/7,566 player-games (99.48%), with 91 PBP foul-outs against 94 in the box.
2. **Duplicate or garbled substitution feeds.** 24 of 342 games of 2026-27 have substitution-consistency issues, and 14 of them miss minutes by more than 1. Example: 401910119 repeats the 9:59 Q1 substitutions again at 8:32 Q1. Quality gate: reject a game if any substitution takes out a player who is not on court, puts in a player who is already on, or leaves a team with a final on-court count other than 5. Optionally repair by dropping exact duplicate substitutions.
3. **Slim team attribution.** The slim tm on Jumpball plays names one team but lists players from both. Assign each player to a team by majority vote over their non-jumpball plays. Using first appearance gave 6-and-4 starting lineups and only 93.6% agreement. Majority vote gives 99.98%.

### 1.3 Shot zones, shot types and assisted flags

- **Coordinates:** valid on **76,514 / 76,514** field-goal attempts across the 435 full 2026-27 summaries. x runs 0–50 (court width, feet) and y runs −5 to 88 (distance from the baseline, feet). The hoop is at about (25, 0). Where the text gives "N-foot", the coordinate distance agrees within 2 ft for 100% of shots (median difference 0.62 ft). 228 shots have y > 47, and 224 of those are heaves.
- **Shot types:** 52 distinct type.text values for field goals. The most common are Jump Shot, Pullup Jump Shot, Driving Layup Shot, Driving Floating Jump Shot, Step Back Jump Shot, Running Layup Shot, Fade Away, Turnaround Hook, Alley Oop Dunk/Layup, Tip Shot and Dunk.
- **Assisted** is available **only on made shots**: participants length 2 and "assists" in the text. Made shots: 17,972 assisted and 9,576 unassisted. Missed shots have 1 participant, or 2 when blocked (3,399 blocked misses, where the second participant is the blocker). The slim files behave the same way (66,007 assisted makes). So "catch-and-shoot vs pull-up" on misses can only be approximated from type.text (Pullup / Step Back / Running Pullup).

**Zone buckets derived from the 2026-27 PBP (60,238 FGA in the raw folder):**

| Bucket | Rule | Share of FGA | FG% |
|---|---|---|---|
| Rim / restricted area | 2PA and distance ≤ 4 ft | 28.4% | .656 |
| Non-RA paint | 2PA, 4 < distance ≤ 10 ft | 15.6% | .432 |
| Midrange | 2PA, distance > 10 ft | 12.7% | .407 |
| Corner 3 | 3PA, (x ≤ 3 or x ≥ 47) and y ≤ 9 | 11.8% | .370 |
| Above-the-break 3 | other 3PA | 31.5% | .344 |

Assisted share of makes: corner 3s 96.8%, above-the-break 3s with Pullup/Step Back type 44.2%, other above-the-break 3s 97.4%, rim 60.1%. So the assisted flag separates pull-up from catch-and-shoot well on makes.

For 2025-26 the slim files support rim / paint / midrange from "N-foot" text plus shot type, and 3PA from "three point". **They cannot split corner from above-the-break**, because that needs x/y. phase5 espn.jsonl has rim / short-2 / long-2 / 3PA aggregates for 2023-26, with no corner split. **Fix:** re-fetch full ESPN summaries. Verified today: site.api.espn.com/.../summary?event=401809949 (2025-10-25) returned 200 with 569 plays, 72 substitutions and valid coordinates on 197/197 shots.

**Defensive-scheme proxies** can be built only as lagged opponent-allowed profiles. There is no tracking or coverage label on disk. Proposed definitions, all from the buckets above:
- **Drop-coverage proxy:** high share of above-the-break 3PA allowed, especially unassisted or Pullup-typed ones, plus low rim FGA share allowed.
- **Blitz / trap / switch proxy:** high corner 3PA allowed, high assisted-rim FGA allowed (roll man and kick-outs), high opponent turnover rate.
- **Rim-protection proxy:** low rim FG% allowed, high block rate (blocks per opponent 2PA, with the blocker id on blocked misses).
These are proxies, not scheme labels. Treat them as candidates that must pass the out-of-sample gate.

### 1.4 Public sources: what actually responds from this box (single GETs, Dec 23 about 12:00 PM PT)

| Source | Result |
|---|---|
| site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=… | **200**, for both 2026-27 and 2025-26 games. Full PBP, coordinates, substitutions, starters, officials |
| site.api.espn.com/.../nba/scoreboard?dates=20261222 | **200** |
| sports.core.api.espn.com/.../seasons/2026/teams/3 | **200** |
| official.nba.com/referee-assignments/ | **200**. Shows Dec 23 2026 assignments for 15 games (Crew Chief / Referee / Umpire / Alternate). Page text: "Referee assignments are posted at approximately 9:00am ET each game day." That is 6:00 AM PT |
| api.pbpstats.com/get-games/nba?Season=2026-27 | **200**, 437 games, 2026-10-20 to 2026-12-22, slow (7.9 s) |
| api.pbpstats.com/get-game-pbp?GameId=0022600422 | **404** Not Found |
| api.pbpstats.com/get-possessions… and /get-totals/nba… | **Timed out** (30 s and 20 s) |
| cdn.nba.com (scheduleLeagueV2, todaysScoreboard, liveData playbyplay_0022600400) | **403** "Access Denied" / "Content Unavailable" |
| data.nba.com mobile scores | **403** Access Denied |
| stats.nba.com/stats/leaguedashptdefend | **Timed out** (15 s, HTTP 000). nba_api is not installed |

So the official NBA PBP fields (subType, descriptors, xLegacy/yLegacy, shotDistance) and stats.nba.com tracking-derived defense data (leaguedashptdefend, synergyplaytypes) **cannot be reached from this box today**. ESPN is the working free PBP source. research/nba_factors/FEATURES.md also notes that NBA.com terms restrict automated collection, so stay on ESPN.

### 1.5 Referee-crew data

| Path | Coverage |
|---|---|
| data/nba_factors/officials.pkl (gid, officials) | 3,704 games; 3,695 overlap team_games. 3,684 games have 3 officials, 19 have 0, 1 has 4. Seasons 2023-24 to 2025-26 plus the 2026-27 opener (only 3 of the 435 games of 2026-27) |
| research/matchup_features/from_officials_context/ref_history/nba_games_refs.csv | 3,662 rows, 2023-10-24 onward; officials joined to fouls, FTA, pace and points |
| …/nba_games_refs_asof.csv | 3,662 rows, adds lagged crew_whistle, crew_fta_rate, crew_pace48, crew_pts_tot, crew_n_prior |
| …/nba_official_index.csv | 89 officials with shrunk deviations |
| data/nba_factors/player_features.pkl | crew_index, crew_z, p_fta_rate, crew_x_fta (as-of features), through 2026-10-20 |
| 2026-27 game crews | gameInfo.officials in the 435 full summaries. These are the **post-game** crews |

**Pregame availability.** Assignments post at about 9:00 AM ET (6:00 AM PT) on game day. **No pregame assignment snapshots are archived on disk**: no file matching referee or assignment turned up, and the forward logger does not capture crews. For history, use post-game officials as a proxy for the assigned crew. The proxy is wrong whenever an alternate worked the game. For forward tests, snapshot official.nba.com/referee-assignments/ after 6:00 AM PT and stamp captured_at.

Prior crew studies, all negative: PPA-003 "NO UPGRADE / NO EDGE", FBQ-298 "NO EDGE", FBQ-085 "NO EDGE". FBQ-298 notes that the December forward panel has "no player_pf36 or joinable numeric-gid crew features". Crew effects should enter only as a small multiplier, and must beat this prior.

### 1.6 Other useful on-disk inputs
- data/nba_factors/pbp_team.pkl: 7,408 team-games with max_deficit, secs_trail10, secs_lead10, garbage_secs, margin_q3.
- data/nba_factors/team_games.pkl: 7,390 rows, 133 columns, 2023-10-24 to 2026-10-20. Includes q4_trail/close/lead_starter_min, t_pull_when_trailing/leading, bench_share, rest and travel.
- data/nba_factors/athletes/*.json: 826 bios with height, weight, position and DOB.
- data/raw/nba_v2/rosters/<date>/: dated snapshots with a coach field (for example Quin Snyder for team 1). Coverage is partial: 4 to 30 team files per date, from 2026-11-25 to 2026-12-23.
- research/nba_specialist/forward_logger/logs/<date>/: pregame lineups.jsonl with starter_status in {expected, confirmed, bench} at checkpoints T-90/T-60/T-30/T-5, and ladder.jsonl with the full Kalshi ladder (ask, bid, no_ask, model_p, cal_p, is_alt_70_95, is_mid_40_60, starter_status). Lineups and ladders exist for Dec 17, 18, 21 and 22. summary.md (Dec 23 8:24 AM PT): 42 final games logged, **27/100** clean blowout-minutes games, **28/100** clean Q/DTD games.
- Official NBA injury report PDFs: research/nba_specialist/forward_logger/cache/injury_pdf/ has 80 PDFs, Dec 16 to Dec 22. data/raw/nba_injury_pdf/ was archived to Drive.

---

## PART 2: Track A spec (rotation, stints, foul trouble, blowout cutoffs)

### A0. Stint table (build first, from on-disk files)
Output one row per (gid, team, player, stint_idx): t_in, t_out (elapsed seconds), period_in, clock_in, period_out, clock_out, lineup_in (the 5 on court), score margin at t_in, and player fouls at t_in. Sources: the 435 full 2026-27 summaries plus the 1,232 slim 2025-26 games. Apply the cleaning rules and quality gate in 1.2. Store a game-level stint_ok flag. Keep bad games out of template fitting but not out of outcome grading.

### A1. Coach rotation and stint templates (strictly lagged, game_date < target_date)
Per player and team, from prior games only:
- starter_first_out_min: median and IQR of the first sub-out elapsed minute. Measured on 2026-27: median **7.0**, IQR 5.73–8.32. The per-starter SD (starters with 10 or more games, n=150) has median **1.25 min**, so this is a stable, coach-driven pattern.
- bench_first_in_min: median **7.72**, IQR 5.99–12.0. The per-bench SD (n=203) has median **3.47**, so bench entry is much less stable.
- Return times: first sub-in in Q2 and in Q3, second-half entry, and the Q4 re-entry clock.
- Quarter minute shares for starters: Q1 0.271, Q2 0.244, Q3 0.266, Q4 0.220.
- Stagger pairs: fraction of prior games in which star A was on court while star B sat, by quarter.
- Closing-lineup membership: share of prior games on court at 5:00 Q4. On court at 5:00 Q4, the mean number of starters is **2.99** of 5 (distribution 0:73, 1:34, 2:78, 3:164, 4:222, 5:67 team-games). So "starters close" is not a safe assumption.
- Condition on role: fit templates separately for starter and bench games of the same player, because role flips change the template.
- Rotation depth context (2026-27 team-games): starters average 29.8 min; the 8th man averages 16.7 min and the 10th man 9.0; 6.6 players per team play 20+ min; on average 0.83 of the top 5 by minutes are non-starters.

**Coach changes and trades.** Use exponentially weighted templates over the last 10–15 team games (half-life about 6 games). Detect coach changes from the rosters/<date> coach field where snapshots exist. After a coach change or a trade, reset the weight to games since the change, and shrink toward the player's role-conditional league template until 5 or more games exist. For a traded player, use only games with the new team, plus a role prior.

### A2. Foul-trouble cascade (measured on 319 clean 2026-27 games, 7,046 player-games)

| Group and checkpoint | Trouble n | Mean min after | Not-in-trouble n | Mean min after | Raw diff | Matched diff (bucketed by minutes played before checkpoint) | Foul-out rate, trouble vs ok |
|---|---|---|---|---|---|---|---|
| Starters, end Q1, ≥2 PF | 261 | 20.37 | 2,929 | 21.74 | −1.37 | −0.35 | 11/261 (4.2%) vs 50/2,929 (1.7%) |
| Starters, end Q2, ≥3 PF | 302 | 13.68 | 2,888 | 14.47 | −0.79 | +0.65 | 21/302 (7.0%) vs 40/2,888 (1.4%) |
| Starters, end Q3, ≥4 PF | 303 | 6.55 | 2,887 | 6.52 | +0.03 | +0.53 | 29/303 (9.6%) vs 32/2,887 (1.1%) |
| Bench, end Q1, ≥2 PF | 208 | 12.74 | 3,648 | 11.84 | +0.90 | −0.55 | 7/208 vs 19/3,648 |
| Bench, end Q2, ≥3 PF | 177 | 8.76 | 3,679 | 7.91 | +0.85 | +0.05 | 11/177 vs 15/3,679 |
| Bench, end Q3, ≥4 PF | 137 | 4.31 | 3,717 | 4.54 | −0.23 | −0.46 | 15/139 vs 11/3,717 |

5th foul in Q4 with 6:00 or more left: starters n=86, mean 3.63 min after the foul, against 4.58 for starters on court at 6:00 Q4 with 4 PF or fewer (n=1,691). All players: 3.37 vs 4.24.

Foul-outs (box PF ≥ 6) in clean games: 87, of which 61 were starters. The 6th foul comes in Q4 in 74 cases, OT in 9, and Q3 in 2. Median game time left at the 6th foul is 1.68 min (mean 2.43).

**Reading.** The standard thresholds (2 PF in Q1, 3 in Q2, 4 in Q3) barely change **mean** remaining minutes once prior playing time is matched (within about ±0.7 min). What they do change is **foul-out risk, by 2.5 to 9 times**. A 5th foul early in Q4 costs about 1 minute on average. So foul trouble is a **left-tail** mechanism, not a mean shift. A mean-minutes adjustment will not capture it, and a minutes-only view misses it entirely.

**McDaniels check (Dec 21, PHX @ MIN, game 401910164).** Jaden McDaniels started and played 32 min with 6 PF, 0 AST, 4 REB. His fouls came at Q1 6:09, Q3 8:46, Q3 8:39, Q3 0:45.9 (pulled), Q4 4:18 and Q4 3:38 (fouled out, pulled). His stints were 0–12, 17.95–35.23 and 41.68–44.37 elapsed minutes. He was pulled for good with 3:38 left, yet finished with 0 AST. So this miss was **not only a minutes wipeout**. It fits a low-assist game (his assists are volatile) or a role change while in foul trouble. Do not cite it as proof of minutes truncation without a per-minute check. Model the foul channel as a joint effect on minutes **and** on per-minute rates (players in foul trouble may play less aggressively).

**Simulator feed.** Per-player foul hazard per minute on court: λ = player_pf_per_min (lagged, shrunk) × opponent_fta_drawn_factor × ref_crew_factor (crew_z, small). In each simulated stint, draw fouls from a Poisson or hazard process. Apply coach rules learned from lagged data:
- P(sit at next dead ball | foul state, period, clock).
- Return-time distribution.
- P(foul out | state).
Propagate this through the stint template to get a minutes distribution with a left tail, then a stat PMF = Σ_m P(M=m) × stat | m. Score the 1+/2+ AST and REB overs and NO legs where left-tail misses happen.

### A3. Blowout and garbage-time cutoffs (measured, 319 clean games; mean starter minutes remaining in regulation, both teams pooled)

| Margin at checkpoint (team perspective) | Entering Q4 (of 12) | 8:00 Q4 (of 8) | 6:00 Q4 (of 6) | 4:00 Q4 (of 4) |
|---|---|---|---|---|
| −4 to +4 | 7.71 | 5.71 | 4.55 | 3.16 |
| +5 to +9 | 7.73 | 5.84 | 4.56 | 3.08 |
| +10 to +14 | 7.38 | 5.05 | 4.04 | 2.85 |
| **+15 to +19** | 6.13 | 4.41 | **3.02** | 1.63 |
| **+20 to +24** | **5.06** | 2.90 | 1.76 | 0.78 |
| +25 or more | 2.65 | 0.86 | 0.35 | 0.13 |
| −15 to −19 | 5.80 | 3.95 | 2.60 | 1.46 |
| −20 to −24 | 4.47 | 2.33 | 1.43 | 0.53 |
| −25 or less | 2.65 | 1.12 | 0.52 | 0.18 |

Empirical cutoffs:
- At 6:00 Q4 with a lead of 15–19, starters keep 3.02 of 6 minutes, against 4.55 when close. At 20 or more they keep 1.76.
- At 8:00 Q4 the big drop starts at 20+ (2.90 of 8, against 5.71).
- Entering Q4, a lead of 20–24 leaves 5.06 of 12, and 25+ leaves 2.65.
- Trailing teams pull starters earlier than leading teams at the same margin.

Margin spread: final home margin SD is 15.82 (n=342). The final margin minus the ESPN pickcenter home spread has **SD 14.18** (n=342, excess kurtosis 0.29), close to the CoS-051 figure of 14.03. Home margin SD is 15.12 at the end of Q3 and 15.55 at 6:00 Q4.

**Why the Dec 16 linear adjustment failed** (all legs Δlog-loss +0.0035 [+0.0006, +0.0063]):
1. It used top-5 projected minutes as a starter proxy, because pregame_starter was null.
2. It applied a fixed −6·P15 / +3·P15 mean shift to every starter and bench player. That ignores when in Q4 the lead appears, whether the player is in the closing lineup, and the asymmetry between leading and trailing teams.
3. Projected minutes already contain some blowout risk, so the shift double-counted. It hurt most at |spread| ≥ 5.

**Replacement: score-trajectory / stint-cutoff simulator.**
- Pregame inputs: T-5 or latest spread and total, confirmed or expected starters (forward_logger starter_status), and lagged stint templates.
- Simulate the margin path by quarter and checkpoint. Use the spread-implied final margin with SD about 14.2, split across checkpoints with empirical conditional variances. Calibrate the tails on held-out games rather than assuming normality.
- At each checkpoint, apply the empirical pull table above, conditioned on lead/trail, closing-lineup membership and coach pull tendency (team_games t_pull_when_leading / t_pull_when_trailing, recomputed for 2026-27 from stints).
- Bench players receive the freed minutes in proportion to their lagged garbage-time share.
- Output a minutes PMF per player, then a stat PMF. This changes the tails, not just the mean.

### A4. Zero-leakage joins and evaluation gates
- Every feature uses games with tip < target tip, and every pregame input has captured_at < tip. Use the forward_logger lineups starter_status at the leg's checkpoint, and record whether it is confirmed or expected.
- Pregame spread: use the captured T-5 or latest pre-tip line with its timestamp. Never use closing lines captured after tip.
- Stint templates, foul hazards and pull tables are fit on prior games only. Refit walk-forward by date.
- Outcomes come from final box scores. Grade DNP legs separately.
- Evaluation: paired Δlog-loss and ΔBrier against the served baseline, with game-clustered bootstrap 95% CIs (B=2000). Report calibration gap by band for the 85–95% NO legs and the 40–60% mid ladder, YES and NO.
- Promotion needs both metrics better with CIs excluding 0, the held-out forward set at 100 or more clean games (currently 27/100 for blowout), and no worse calibration in any band.
- Preregister before scoring.

---

## PART 3: Track B spec (shot profile × defensive scheme)

### B1. Player lagged shot-profile vector (per player, strictly prior games, shrunk to position mean)
From 2026-27 full PBP on disk, plus re-fetched ESPN summaries for 2025-26 if coordinates are needed:
- rim_share, non_ra_paint_share, midrange_share
- corner3_share, atb3_share
- pullup_atb3_share: above-the-break 3PA with Pullup / Step Back / Running Pullup type, or unassisted makes
- cns_atb3_share: assisted above-the-break 3 makes as a proxy for catch-and-shoot, with the caveat that assists are known only on makes
- assisted_rim_share (makes)
- FTr = FTA / FGA
- three_rate = 3PA / FGA
Use an EWMA over the last 15 games plus season-to-date, with shrinkage k ≈ 50 FGA.

### B2. Opponent lagged defensive-scheme vector (rolling 15 games plus season-to-date, allowed)
- rim FGA share allowed and rim FG% allowed
- pull-up / unassisted above-the-break 3PA allowed (drop signature)
- corner 3PA allowed and assisted rim FGA allowed (blitz / help-collapse signature)
- opponent FTA per FGA allowed (foul rate)
- block rate
- opponent TOV%
- pace
- Condition on starting rim-protector availability: opponent starting C from pregame lineups starter_status, or the lagged primary rim protector's availability from the official injury report. Split allowed rim FG% into "rim protector starts" and "out" where sample allows.

### B3. Interaction features and target props
- 3PM: player_pullup_atb3_share × opp_drop_index; player_corner3_share × opp_corner3_allowed_share; player_cns_atb3_share × opp_atb3_fg_allowed.
- PTS: player_rim_share × opp_rim_fg_allowed × opp_rim_protector_out; player_ftr × opp_fta_allowed_rate × (1 + c·ref_crew_z).
- REB: opponent missed-shot profile. More long misses from pull-up 3s means more long rebounds, so wings and guards gain DREB. A high opponent rim rate means more contested short misses.
- AST: player assisted-creation role × opponent scheme. Blitz-heavy defenses raise kick-out assists to corner shooters. Also team assisted-rim share.
- Fouls / minutes (link to Track A): player_pf_per_min × opp_foul_drawing × ref_crew_z feeds the foul-trouble left tail.

Why this goes beyond rolling-average GBDTs: a player's rolling 3PM average can be flat while his shot mix (pull-up vs corner) meets a defense that concedes exactly that shot type. The interaction captures the tactical mismatch, and the scheme proxies are computed from opponent games only.

Caveat: scheme proxies are noisy labels. Phase 5 matchup features (Dec 17) went 0/48 against market, so require interaction terms to beat a baseline that already includes the main effects (player share and opponent allowed rate separately).

### B4. Guardrails and staged build order
Zero-leakage rules:
- Build profiles from games before the target tip.
- Pregame starter and rim-protector status comes from forward_logger lineups or the official injury report with captured_at < tip.
- Crew comes from the pregame assignment snapshot when available, otherwise it is excluded from forward scoring.
- Never use the target game's shots, lineup or officials.

**Can be built today, under 1 day, from on-disk files:**
1. Stint table for 2025-26 (slim) and 2026-27 (full), with the quality gate.
2. Rotation templates, closing-lineup rates, foul-trouble and foul-out tables, and Q4 pull tables (A1–A3), all lagged.
3. 2026-27 player and opponent shot-zone vectors including corner vs above-the-break, plus assisted-make shares.
4. 2023-26 rim / short-2 / long-2 / 3PA vectors from phase5 espn.jsonl.
5. Historical crew features through 2025-26 from the ref_history CSVs.

**Needs a new free ingester (ESPN, verified working):**
- Full 2025-26 (and 2023-25) ESPN summaries, for coordinates, corner vs above-the-break splits and 2025-26 stints with coordinates. About 1,230 requests at 1 request per 1.1 s or slower, with stop on 403/429.
- A daily snapshot of official.nba.com/referee-assignments/ after 6:00 AM PT, for pregame crews going forward.
- Continued forward_logger capture of starter_status and T-5 lines until the 100-clean-game holdout is reached.

**Not reachable from this box:** cdn.nba.com PBP, data.nba.com and stats.nba.com (tracking defense and synergy). Do not plan around them.

**Evaluation:** same gates as A4. Preregister Track A and Track B separately, paper only, and promote nothing without out-of-sample game-clustered gains on the Kalshi 85–95% and 40–60% ladders.
