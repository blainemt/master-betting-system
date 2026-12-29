# CoS-061 — NHL domain spec & data audit: Track A (shift/deployment & score-effects scripts) and Track B (line/pair & goalie/shot-quality matchups)

NHL Specialist, Wed Dec 23 2026, ~11:55 AM PT. For Matchup Engineer and Model Researcher; cc Chief of Staff.

**Live DBs untouched:** NHL Specialist did not open, query, or touch `master.db`, `snapshots.db`, `odds_hist.db` or `pm.db`, per standing profile rules. No protected processes or :8787 were touched. The audit used only explicit non-recursive `ls` on named folders, explicit file paths, and small public HTTP checks (`nice -n 15`). No bulk downloads. Writes: this file only (plus scratch in `/workspace/nhl_cos061_tmp`, outside the repo).

---

## Section 1: Data audit

### 1a. On disk (non-DB files)

| Dataset | Exact path | Size / rows | Date range / coverage | Columns relevant here |
|---|---|---|---|---|
| **PBP (full 2026-27 to date)** | `research/nhl/cos050_cos051_2026-12-22/phys/pbp/<gameId>.json` (+ `phys/box/` 600 boxscores, `phys/roster/` 32 rosters) | 600 files, 77 MB | 2026020001 (2026-09-29) → 2026020600 (2026-12-22); 598 OFF + 2 FINAL | api-web `plays[]` with `situationCode`, `homeTeamDefendingSide`, coordinates, `zoneCode`, player ids; `rosterSpots` (playerId, sweaterNumber, positionCode, teamId) |
| PBP samples (CoS-058) | `research/nhl/cos058_2026-12-23/raw/pbp_2026020200.json`, `.../pbp_2026020591.json` | 2 games | Oct 28, Dec 22 | same |
| **HTML TOI shift reports** | `research/nhl/cos058_2026-12-23/raw/html/TV0<nnnn>.HTM` (away), `TH0<nnnn>.HTM` (home) | 1,100 files (550 × 2), ~210 KB each | games 2026020001–2026020550 (Sep 29–Dec 16). **Dec 17–22 not cached**, but public and live (checked: `TV020595.HTM`/`TH020595.HTM` for Dec 22 TOR@DET → HTTP 200) | **Shift-by-shift rows per player** (see 1b) + per-player `TOT` row (SHF, AVG, TOI, EV, PP, SH) |
| Parsed HTML TOI (totals only) | `research/nhl/cos058_2026-12-23/html_toi_2026.pkl` | 20,731 player-games, 550 games | Sep 29–Dec 16 | team_name, sweater, name_uc, shifts, toi_h, ev_h, pp_h, sh_h, gameId, side. **Shift timestamps were not parsed yet**; the raw HTM has them |
| HTML coverage | `research/nhl/cos058_2026-12-23/htmlreports_toi_coverage.json` | 550 games | TV+TH present 550/550 | CoS-058: derived PP TOI matches pre-Dec 9 PP TOI within 0.05 min on 99.86% of rows |
| shiftcharts coverage | `research/nhl/cos058_2026-12-23/shiftcharts_coverage.json` | 550 games | 278 with data, **272 empty** | empty stretches Oct 22–28, Nov 12–19, Nov 24–Dec 15 (incl. Dec 9–15) |
| Team game factors | `research/nhl_factors/games_analysis.pkl` | 4,084 games, 133 cols | 2023-10-10 → 2026-10-20 | `pull_secs_{h,a}` (EWMA hl=20 goalie-pull seconds, trailing P3, delayed-penalty pulls excluded), `en_gf_*`, `en_ga_*`, `fav_en_combo`, `b2b_*`, `three_in_four_*`, `hits_*`, `block_rate_*`, `pens_drawn_*`, `ppg_for/against_*`, `fo_pct_*`, `ot_*`, `so_*`, rest/travel |
| Goalie flags | `research/nhl/goalie_features_cache/team_goalie_flags.pkl` (git-ignored) | 6,348 team-games, 23 cols | 2024-10-04 → 2026-12-16 | starter, backup flag, start_share, g_sv_reg, g_q, g_gsaa_prior, g_rest, g_b2b, team_b2b, opp_* mirrors |
| Player games | `research/nhl/goalie_features_cache/nhl_games.pkl` (git-ignored) | 19,799 player-games, 17 cols | 2026-09-29 → 2026-12-16 | toi, ev, pp, pp_share, ev_rank, pts, g, a, sog, ppg |
| Goalie shock | `research/nhl/cos058_2026-12-23/goalie_shock_teamgames.pkl` | 6,348 × 34 | 2024-10-04 → 2026-12-16 | goalie flags + ga_goalie, gf_goalie, prior starts, team_gf_prior, opp_ga_prior |
| Physicality (CoS-050) | `research/nhl/cos050_cos051_2026-12-22/phys_skater_game_2026.pkl`, `phys_team_size_2026.pkl`, `phys_team_game_features_2026.pkl` | 21,600 skater-games; 1,200 team-games | 2026-09-29 → 2026-12-22 | ht, wt, hits, sog, pts, pos/grp; D_wt, D_ht, nD, F_wt |
| ENG / +1.5 study (CoS-051) | `research/nhl/cos050_cos051_2026-12-22/eng_study_2026.json` | — | 2026-27 to Dec 22 | fav +1.5 losses 84; **19 (22.6%) killed only by an ENG**; fav +1.5 hit 80.7% actual vs 85.1% if no ENG; 33.3% of games have ≥1 ENG |
| Matchup games copy | `research/matchup_features/scratch_nhl_games.pkl` | 19,799 × 17 | 2026-09-29 → 2026-12-16 | same as nhl_games.pkl |
| Line-combo fixture | `tests/fixtures/nhl_lines/rotowire_2026-10-28.html/.json` | 1 day | Oct 28 | historical projected lines sample |
| `data/cache/` | — | — | **does not exist** | — |

### 1b. Public sources — verified today (Dec 23, ~11:45 AM PT)

| Source | URL | Result |
|---|---|---|
| **HTML shift report** | `https://www.nhl.com/scores/htmlreports/20262027/{TV,TH}0<nnnn>.HTM` | HTTP 200. **Yes, shift-by-shift.** Each player block (sweater + `LAST, FIRST`) has header `Shift # | Per | Start of Shift (Elapsed / Game) | End of Shift (Elapsed / Game) | Duration | Event` with `G=Goal`, `P=Penalty`. Dec 16 SJ@VGK (0550, cached) and Dec 22 TOR@DET (0595, fetched): TH 18 players / 360 shifts, TV 19 players / 349 shifts. Times are **elapsed in period**; convert to game seconds `(per−1)*1200 + elapsed` (OT = period 4, elapsed from 0). |
| Shift-overlap proof | parsed above | Dec 22 TOR@DET: overlapping TOR forwards vs DET D from the two reports gives per-forward opponent-D shares, e.g. Matthews: Edvinsson 0.34, Faulk 0.31, A. Johansson 0.24; Cowan: A. Johansson 0.39. 42 of 49 faceoffs had a shift start within 0–2 s, so shift starts can be tied to faceoff zone. |
| **api-web PBP** | `https://api-web.nhle.com/v1/gamecenter/<gameId>/play-by-play` | HTTP 200 with a browser User-Agent (plain urllib got **403**; always send `User-Agent: Mozilla/5.0`). Sampled Dec 22 BOS@NYI (0591), Oct 28 CGY@EDM (0200), and 22 games Dec 17–22. |
| shiftcharts (stats REST) | `https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId=...` | HTTP 200, but **`{"data":[],"total":0}` for 2026020154, 2026020200, 2026020350** today; has data for 0100, 0550, 0553, 0595. Fields when present: playerId, period, startTime, endTime, duration, shiftNumber, teamId, typeCode 517. Still unreliable → use HTML. |
| stats REST TOI | `skater/timeonice` | HTTP 400 "Unsupported request" (CoS-058). |
| **MoneyPuck** | `.../seasonSummary/2026/regular/{skaters,lines,goalies}.csv`, `.../shots/shots_2026.zip` | HEAD **HTTP 200** for all four (csv / zip). Goalies header has `xGoals, goals, highDangerShots/highDangerxGoals, ...` → **GSAx = xGoals − goals**. Lines header has `lineId, iceTimeRank, xGoalsPercentage, corsiPercentage, xGoalsFor, shotsOnGoalFor, ...`. Season summaries are season-to-date snapshots, so they are **not** safe for historical backtests unless snapshotted daily; use shot-level `shots_2026.zip` or our own PBP xG for lagged features. |
| **DailyFaceoff lines** | `https://www.dailyfaceoff.com/teams/<slug>/line-combinations` | HTTP 200; `__NEXT_DATA__` → `props.pageProps.combinations` with `players` (41 for VGK) and `lines` (13). Groups: ev f1–f4 (3 each), d1–d3 (2 each), g, pp1/pp2 (5 each), pk1/pk2 (4 each), `oi/ir` (injured). `sourceName: "Last Game (2026-12-22)"`, `updatedAt: 2026-12-23T18:52:58Z` (10:52 AM PT). Player ids are **DailyFaceoff ids**, not NHL ids → join by name/slug to `rosterSpots`. Must be snapshotted with its fetch time before puck drop to be pregame-safe. |

### 1c. PBP schema — verified fields

- **Faceoff:** `typeDescKey="faceoff"`, `details.zoneCode` ∈ {O, D, N} (shooter's-team perspective of `eventOwnerTeamId`, the winner), `xCoord`, `yCoord`, `winningPlayerId`, `losingPlayerId`, `situationCode`, `timeInPeriod`, `periodDescriptor.number/periodType`. Dec 22 TOR@DET: 49 faceoffs, O 20 / N 18 / D 11.
- **Shots:** `shot-on-goal`, `missed-shot` (`reason`), `blocked-shot` (`blockingPlayerId`, no `goalieInNetId`), `goal` (`scoringPlayerId`, `assist1/2PlayerId`, `goalieInNetId`, `awayScore`, `homeScore`): `xCoord`, `yCoord`, `zoneCode`, `shotType`, `shootingPlayerId`, `goalieInNetId`, `eventOwnerTeamId`. `homeTeamDefendingSide` ∈ {left, right} flips by period (P1 left, P2 right, P3 left in samples) → normalize so distance/angle are to the attacked net at x=±89.
- **Empty net:** a goal with **`goalieInNetId` missing** = ENG. 2026-27 to Dec 22: **215 ENGs in 600 games**, by situation 0651: 102, 1560: 101, 0641: 4, 1450: 3, 1460: 2, 0551: 2, 0541: 1.
- **Scores are only on `goal` events.** `homeScore`/`awayScore` are the score **after** that goal. Other events have no score, so carry the running score forward from goals.
- **`situationCode` = 4 chars: away goalie in net (1/0) | away skaters | home skaters | home goalie in net (1/0).** Verified on 2026-27 games:
  - `1551` 5v5 both goalies in (156,327 events)
  - `1541` away PP 5v4; `1451` home PP 5v4; `1541`/`1451` also cover delayed-penalty extra attackers
  - `1441` 4v4; `1331` 3v3 (OT)
  - `0651` **away goalie pulled**, away 6 vs home 5 (e.g. Dec 17 TOR@NJD 0553, TOR trailing 0–2 at P3 18:23; TOR shots list NJD goalie 8476945 in net)
  - `1560` **home goalie pulled**, home 6 vs away 5 (e.g. Dec 19 SJS@VAN 0575, VAN trailing 1–2 from P3 17:49)
  - `0641` away goalie pulled on a PP, 6v4; `1560` can also be a delayed penalty (0553 P3 00:48, delayed-penalty event)
  - ENG examples: Dec 21 STL@FLA 0586 `1560` P3 17:56 scored by away; Dec 22 TOR@DET 0595 `0651` P3 19:08 and 19:48 scored by home; Dec 22 SJS@SEA 0599 `1560` P3 19:30 scored by away.
  - Rule: "pulled" ≠ delayed penalty. Treat a goalie-out spell < 20 s that ends at a whistle/penalty as a delayed penalty (same rule as `games_analysis.pull_secs`).

---

## Section 2: Track A spec — shift/deployment, special-teams stint cascades, score-effects / empty-net scripts

**Target:** for each player-game (and team-game), the expected minutes by state: 5v5, PP, PK, EN-for, EN-against, and score state, plus deployment quality (zone starts, matchup). Output is a stint table that Track B multiplies by per-minute rates.

**Leakage guard (all features):** use only games with `gameDate < target gameDate` (strictly prior dates; same-day earlier games excluded too, because their reports may post after our snapshot). Rolling windows computed per player/team with `shift(1)` over date-sorted games. Pregame inputs allowed: DailyFaceoff snapshot with `fetched_at` < puck drop, confirmed starters from the near-tip sidecar, ESPN injuries as of snapshot time.

### A1. Deployment & zone-start splits
- Build per game: shifts from `TV/TH0<nnnn>.HTM` (player by sweater → `rosterSpots.sweaterNumber` + teamId → `playerId`); faceoffs from PBP.
- **On-ice zone start:** for each faceoff, the players whose shift interval covers the faceoff time (shift started ≤ faceoff ≤ shift ended). Zone is from each team's perspective: home O = away D.
- Features (lagged, per player, split **home vs road**): `oz_start_share = OZ/(OZ+DZ)`, `dz_start_share`, `nz_share`, faceoffs-on-ice per 60; line-level version using the line cluster (A2). Also `shift_start_after_FO_share` (shift begins within 0–2 s of a faceoff → deliberate matchup/zone deployment).
- Expected effect: high DZ-start share lowers SOG/points rates at 5v5; road teams lose last change, so road top lines see more DZ starts.

### A2. Home-ice last-change line/pair matching
- **Shift-overlap matrix** per game: for every second (or event interval) at 5v5 (join PBP `situationCode=="1551"` intervals by period+time), record the set of home skaters and away skaters on ice. Aggregate to player×opponent-player seconds, then to forward-line × opponent D-pair seconds using line clusters.
- **Line clusters:** per team, cluster forwards by shared 5v5 seconds (agglomerative on co-occurrence share) over the prior 10 games → EV1–EV4; D pairs likewise → D1–D3. Cross-check with the DailyFaceoff pregame groups.
- Features: for team T vs opponent O, `match_share(line_i, opp_pair_j)` = seconds together / line_i 5v5 seconds; **home-coach matching index** = share of opponent EV1 seconds faced by the home shutdown pair minus that pair's overall 5v5 share; road version for when T is away. Lagged over prior home games (resp. road games) of the coach/team.
- Output to Track B: expected share of each projected line's 5v5 minutes vs each opponent pair.

### A3. PP1 / special-teams stint cascades
- **Stints from `situationCode`:** collapse consecutive events with the same PP code (`1541`/`1451`, `0641`/`1460`, 5v3 `1531`/`1351`) into stints with start/end seconds; PP duration = stint length (cap at penalty remaining).
- Player PP share: PP seconds on ice / team PP seconds, from shift intervals ∩ PP stints (HTML shifts; validated in CoS-058). PP1 = top-5 PP share cluster.
- Features: rolling PP-minute share (last 5 / last 10), **PP1 promotion delta** = today's projected PP1 membership (DailyFaceoff pp1) minus lagged PP1 membership → promoted player's PP share uplift; team PP opportunities per game and **penalty-differential** (pens drawn − taken, lagged, plus `ref_rate` from `games_analysis`); opponent PK strength (PK shots against/60).
- Avoid static PP1 flags (NS-2: +0.00041 Brier, hurt). Use continuous share and deltas.

### A4. Score-effects & trailing-team empty-net scripts
- Label every second by score state from the running score (goals only carry scores) and by `situationCode`.
- Team-level lagged features: `pull_secs` and `en_gf/en_ga` (already in `games_analysis.pkl` through Oct 20; recompute from 2026-27 PBP for later dates using the ENG rule above), pull timing distribution (seconds remaining at first trailing pull, by deficit 1 vs 2), P(trail by 1 or 2 entering last 5 min).
- Player-level: share of EN-for / EN-against seconds (who is on for the 6v5), and SOG/points rate in those states; trailing-state shot-rate multiplier (lagged team shots/60 when trailing by 1–2 in P3 vs tied).
- Link to CoS-051: 22.6% of favorite +1.5 losses were ENG-only; the ENG tail must be a separate component of spread PMFs (Section 3, B3).

### Join keys
- Game: `gameId` (10-digit, e.g. 2026020595). HTML file number = last 6 digits of gameId (`020595`).
- Player: `rosterSpots[].playerId` ↔ (`teamId`, `sweaterNumber`) ↔ HTML sweater; HTML name as fallback. Team: `teamId` ↔ `abbrev` (normalize NJD/NJ, SJS/SJ, LAK/LA as seen in earlier fwpool bug).
- Time: PBP `periodDescriptor.number` + `timeInPeriod` (MM:SS elapsed) ↔ HTML `Per` + start/end elapsed.

### Memory-lean batching
- `nice -n 15 python3`; stream one game at a time: parse PBP JSON + 2 HTM files → compact rows → append. Never hold all raw HTML in memory.
- Output: `research/nhl/cos061_cache/shifts.parquet` (gameId, teamId, playerId, period, start_s, end_s), `events.parquet` (gameId, period, t_s, type, situationCode, score_home, score_away, x, y, shotType, shooter, goalie, flags), `stints.parquet` (gameId, start_s, end_s, situationCode, score_state, on-ice ids as lists). If parquet engine is missing, use pickle with gzip.
- ~600 games × ~700 shifts ≈ 420k shift rows; small. Backfill Dec 17–22 HTML (≤ ~50 games × 2 files) politely (1 req/s).

---

## Section 3: Track B spec — line/pair & goalie/shot-quality matchup modeling

### B1. 5v5 line-vs-pair matchup matrix
- For projected line L (DailyFaceoff f1/f2 or lagged cluster) vs opponent D-pair P: lagged 5v5 rates **on ice together**: `xGF/60`, `SOG_for/60`, `HD_shots/60` (high-danger = within ~20 ft of net and inside faceoff-dot lanes, from normalized coordinates), `GF/60`. Shrink sparse pairs toward line × pair additive baselines (empirical Bayes, prior weight ~ 20 min).
- Physicality (CoS-050): opponent D-corps `D_wt`, `D_ht`, hits/60, and line size; interaction = line weight − opp D-pair weight.
- Weight by Track A expected match share (A2) → matchup-adjusted line rate = Σ_P share(L,P) × rate(L,P).

### B2. Shot quality / xG and true goalie GSAx
- Shot table from PBP: unblocked attempts (SOG + missed + goals), normalized distance = sqrt((89−|x|)² + y²), angle, `shotType`, rebound flag (attempt within 3 s of a prior shot by same team), rush flag (zone entry / shot within 4 s after a neutral/defensive-zone event), `situationCode`, score state, seconds since last faceoff.
- Fit a simple logistic xG (or gradient boosting) on prior seasons/dates only; walk-forward refit weekly. Alternative: MoneyPuck `shots_2026.zip` xG (check license/terms before relying on it).
- **Goalie GSAx** = Σ xG of shots faced − goals allowed, lagged (season-to-date with regression to league mean by shots faced; last-10 starts). Replaces raw save % / `opp_g_q`, which did not clear zero in NS-2. Adjust for backup starts (goalie flags cache).

### B3. Stint-level simulator / target hook
- For each target game, simulate stints: draw state sequence (5v5 / PP / PK / EN) from Track A team PP/PK opportunity rates and pull-timing distributions, and score-state transitions from team goal rates.
- Per stint: player SOG ~ rate_SOG(player | line, opp pair, state) × minutes; team goals ~ rate from line xGF × (1 − goalie GSAx adjustment) × state multiplier; assists/points from on-ice goals × player share of points on goals.
- Aggregate to PMFs: player SOG, points, goals, assists (incl. alt lines 1+/2+/3+); team goals and totals; margin PMF with an explicit **ENG component** (P(trailing team pulled) × P(ENG | pulled)) for +1.5/+2.5 spreads.
- Evaluation: walk-forward by date, game-clustered bootstrap, Brier/log-loss vs served `models/v2/nhl` v3_glm; promote only if the preregistered forward gate is met.

### Candidate feature list (all lagged)
`oz_start_share_home/road`, `dz_start_share`, `home_match_index`, `match_share_vs_shutdown_pair`, `pp_share_r5/r10`, `pp1_promotion_delta`, `team_pp_opp_rate`, `penalty_diff`, `pull_secs`, `en_gf`, `en_ga`, `trail_p3_shot_mult`, `line_xgf60_vs_pair`, `line_sog60_vs_pair`, `hd_shots60_vs_pair`, `d_pair_weight_diff`, `opp_goalie_gsax_lag`, `opp_goalie_backup`.

### Known caveats
- HTML shift reports are post-game; they are fine for lagged features, never for the target game.
- DailyFaceoff ids ≠ NHL ids; join on name.
- MoneyPuck season summaries are cumulative snapshots; not point-in-time.
- `situationCode` goalie-out includes delayed penalties; filter short spells.
