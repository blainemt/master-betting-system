# NFL pregame checklist: run it for every NFL leg the model rates highly
Owner: NFL Specialist. v1, Tue Dec 8 2026 4:08 PM PST. Applies to props, alt lines, spreads, totals, ML and team totals; Kalshi and Dabble.
Output per slate: a KEEP / SWAP / DROP list with one reason per leg, written to `research/nfl_specialist/<date>_legs.md` and sent to Grok Bot (and Chief of Staff) before Bet Placer builds tickets. Any check that can't run is marked **UNVERIFIED**, never PASS.

## 0. Timeline (PT)
| when | what |
|---|---|
| Wed ~1-2 PM | First practice report (often an estimate on short weeks). Pull it, flag DNP for starters. |
| Thu ~1-2 PM | Second report. A DNP->LP->FP trend is good; FP->LP or LP->DNP is a red flag (setback). |
| Fri ~1-2 PM | **Final report with game designations** (Out / Doubtful / Questionable). Main KEEP/DROP pass. For Saturday games, the Thursday report carries designations. |
| Sat | Moves to IR or elevations from the practice squad, and late downgrades. Recheck. |
| Sun 8:30 AM / 11:35 AM / 3:50 PM (1:00, 4:05/4:25, 8:20 PM ET kickoffs) | **Inactives post 90 min before kickoff.** Last recheck of every leg in that game; drop anything that changed. Mon/Thu games: 90 min before kickoff (about 3:45 PM PT for 5:15 PM PT). |
| T-2h to kickoff | Weather recheck for outdoor games (wind forecast at kickoff hour). |

## 1. Injury designations and practice (how they map to play probability)
- Practice codes: **DNP** = did not participate; **LP** = limited (under 100% of normal reps); **FP** = full. Game status: **Out** (will not play), **Doubtful** (unlikely), **Questionable** (uncertain), no status (expected to play).
- 2026 measured rates (nflverse injuries x snap counts, weeks 1-13; `audit_out/designation_play_rates_2026.csv`; "played" = took a snap, and name-match gaps bias these slightly low):
  - Out: 0% played (n=867). Doubtful: 1.5% (n=67; QB/RB/WR/TE 0 of 25). **Doubtful = Out for our purposes.**
  - Questionable: 65.5% played (n=916); QB/RB/WR/TE 65.2% (n=270), median offensive snap share 47% when they played.
  - Questionable by last practice (skill positions): FP 77.2% (n=79), LP 64.1% (n=145), DNP 46.7% (n=45).
  - No game status: 92.8% played (n=2,332).
- Rules:
  - Drop every leg on a player who is Out or Doubtful, and on any Questionable player whose last practice was DNP (under 50% to play).
  - Questionable + LP/FP: no YES/over legs that need volume (receptions, yards, anytime TD). Even when they play, the median snap share is about half. Low-floor overs (e.g. 1+ catch) are the most fragile.
  - Teammate side (opportunity): when a starter WR/TE/RB is Out, check who absorbs targets or carries (snap/route trend below) before you trust the model's UNDER on that teammate. The model doesn't track role changes (audit §3).
  - Under legs on a Questionable player: what happens if he sits depends on the venue (void vs settled). Read the market's rules before counting it as safe.
- Sources (all free, checked from the box Dec 8 with HTTP 200): ESPN `https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries` (all teams) and `https://sports.core.api.espn.com/v2/sports/football/leagues/nfl/teams/<id>/injuries`; nflverse `injuries_2026.csv` (report + practice status by week, posts after the week); the Injury & Lineup Watcher feed (research/availability/<date>.md). Official team reports at nfl.com/injuries if ESPN lags.

## 2. Inactives (Sunday, T-90 min)
- Pull ESPN scoreboard/summary (`site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard`, then `.../summary?event=<id>`) or the team accounts on X for the inactive list.
- Any skill player inactive: drop his legs; re-rate teammates (target or carry redistribution) and the team total.
- Surprise healthy scratch or a practice-squad elevation at the same position means a role change. Drop the model's high-confidence unders on teammates at that position until re-rated.

## 3. Role: snap share, target share, route share
- **The audit's top cause of 80%+ misses is the model under-projecting volume** (80%+ receptions legs projected at a median 0.55x the player's own season average). Before keeping any 75%+ prop:
  1. Compare the model projection to the player's season and last-3 averages (nflverse weekly stats). **If the projection is below 0.75x the season average with no injury or role reason, mark it SUSPECT.**
  2. **Last-3 vs line rule (shadow, testing):** for an 80%+ leg, if the last-3 average already sits on the leg's side of the line (e.g. last-3 below the line for an under), the book is likely pricing news the model lacks. In OOS testing those legs hit 54.8% vs 75.0% for the opposite case (audit §4, weak evidence). Downgrade to SWAP.
  3. Snap% trend: last game vs season (nflverse `snap_counts_2026.csv`, `offense_pct`). A 10+ pt jump means a growing role (avoid unders); a 10+ pt drop means a shrinking role (avoid overs).
  4. Target share and air-yards share (`stats_player_week_2026.csv`: `target_share`, `air_yards_share`, `wopr`). Route participation comes from FTN charting (`ftn_charting_2026.csv`, free on nflverse) or team snap% as a proxy (nflverse has no 2026 participation file: HTTP 404).
  5. Low alt overs on WR3, TE2 or backup RB (Kalshi 0/9.5/14.5-yard rungs) die on zero-target games (Tre Tucker 0, Chris Godwin 0, Keon Coleman 4 on Nov 1). Starting heuristic (untested, set Dec 8): require a 60%+ snap share and 12%+ target share over the last 3 for these, or drop them. Preregister and grade it.
- Sources: nflverse releases `https://github.com/nflverse/nflverse-data/releases/download/{stats_player/stats_player_week_2026.csv, snap_counts/snap_counts_2026.csv, depth_charts/depth_charts_2026.csv, ftn_charting/ftn_charting_2026.csv, injuries/injuries_2026.csv}` (all HTTP 200 on Dec 8; updated after each week). The repo's `nfl_factors/fetch.py` already downloads the older nflverse files. Sleeper `https://api.sleeper.app/v1/players/nfl/trending/add` is a cheap news-spike signal.

## 4. Backup-QB situations
- QB Out or Questionable: re-rate every pass-catcher on that team, the team total, the spread and the game total. Drop all model-rated legs on that team until the pool is re-run with the backup QB.
- The model doesn't know the starter changed. A QB change is the clearest case of the market knowing more than the model (see §6).
- Watch for in-game risk: a QB on a short week or with a Questionable tag who could get pulled. Avoid stacking his passing overs with his receivers' overs on one ticket (correlated failure).
- Backup QB starting: expect fewer pass attempts and yards. Unders on his WRs become reasonable only if the line hasn't already moved. Compare to the market before trusting the model.

## 5. Weather (outdoor and open-roof games only; skip domes and closed retractable roofs)
- Pull kickoff-hour forecasts: NWS `https://api.weather.gov/points/<lat>,<lon>` then the hourly forecast URL, or Open-Meteo `https://api.open-meteo.com/v1/forecast?latitude=..&longitude=..&hourly=wind_speed_10m,wind_gusts_10m,precipitation,temperature_2m`. Both free, HTTP 200 on Dec 8. The repo has `research/offfeed_edges/` W1 wind capture and `scripts/matchup_q_weather_fetch.py`.
- Thresholds: 15/20 mph are common betting heuristics backed by the repo's in-sample wind results. The gust, precip and temperature cutoffs are untested starting heuristics. All are risk flags, not edges:
  - **Wind >= 15 mph sustained (or gusts >= 25):** flag passing yards, receiving yards, long FG and game-total OVER legs. Repo history: realized wind is the largest in-sample totals factor (about -4.4 pts at ~20 mph, `research/nfl_factors/RESULTS.md`) and cuts receiving yards (P-WIND yds -3.47 in-sample). The OOS wind-under bet was underpowered (+4.9% on 242 bets, p 0.22). Paper test W1 runs at a 10 mph threshold.
  - **Wind >= 20 mph:** no passing or receiving overs or game-total overs in big parlays. Rushing attempts and rushing overs gain.
  - **Heavy rain or snow (>= 0.1 in/hr at kickoff):** fumbles and drops rise. Flag receptions overs and kicker legs.
  - **Temp <= 20°F:** minor effect on totals. Flag kicker legs; don't drop on cold alone.
- Stadium wind attenuation (e.g. the new Buffalo stadium): see `research/offfeed_edges/OFFFEED_CATALOG.md` #2.

## 6. Game script and spread implications for props
- Large favorite (spread <= -7): RB carries and rush yards up, QB pass attempts down late. Trailing team: pass volume up, rush volume down. Check that each prop's direction agrees with the expected script.
- Blowout risk (spread >= 10): starters sit late. Volume overs on the favorite's starters and alt overs at high rungs become fragile.
- Correlation: don't pair one game's spread with opposing-direction props (e.g. team covers big + its QB passing UNDER is fine; team covers + opposing WR OVER conflicts unless garbage time is the thesis). Keep legs from one game consistent with one script.
- **Spreads and totals: there is no graded NFL model probability for game lines** (pick_log `blended_prob` is a 0.5 placeholder on 3,579 of 3,661 spreads). Until the NFL pool p is logged and graded, rate alt spreads and totals by market price plus these checks only. Never treat them as model-confirmed 80% legs.
- Key numbers for alt spreads (general NFL knowledge, not re-measured here; nflverse schedules can verify): 3 and 7 are the most common final margins, then 6, 10 and 14. Alt lines that cross 3 or 7 change price the most; buying from -3.5 to -2.5 is worth more than other half-points.

## 7. Model vs market: the >10-point rule (mandatory)
- For every NFL leg, compute **gap = raw model p - market p** (Kalshi: side ask; Dabble: no-vig `market_nv`; book: no-vig consensus).
- **If |gap| > 10 pts, flag the leg and write one line on why**, choosing from: injury/inactive news the model lacks; role change (snap or target trend, §3); QB change (§4); weather (§5); stale line (check for a line move in the last 2 h); model projection suspect (projection below 0.75x the season average); thin market (wide bid/ask, under $50 depth); or no explanation found.
- Evidence (audit Dec 8): at model 80%+ on Dabble, 175 of 176 legs had gap > 10. They hit 56.6% vs the market's 56.0%; the model said 86.7%. Gap > 30 pts hit 51.1% (n=92). **Default action:** no explanation, or "model projection suspect", means DROP from 80%-floor tickets. A gap explained by a model-only edge (verified news the market hasn't priced, e.g. inactive posted minutes ago) can stay, labeled.
- Calibrated p for floors: until something is promoted, use p_cal = market + 0.23 x (model - market) for NFL props (OOS best in audit §4, moderate evidence). **NFL main-line props top out around 60-65% calibrated. Don't count them toward an 80% floor.** For 80%-floor tickets, use alt rungs whose market price is already about 80%+ and that pass §1-§6.

## 8. Per-leg KEEP checklist (copy for each leg)
```
[ ] Game not started (real kickoff time)            [ ] Player not Out/Doubtful; if Q, last practice FP/LP and leg is not a volume over
[ ] Not on inactives (T-90)                          [ ] Team's QB status unchanged since model run
[ ] Projection >= 0.75x season avg (else SUSPECT)    [ ] Last-3 vs line rule (shadow): note SUPPORTS / AGAINST
[ ] Snap% / target share stable or supportive        [ ] Low alt over on a depth player: snap >= 60%, target share >= 12%
[ ] Weather: outdoor wind/precip flags (§5)          [ ] Script consistent with spread and other legs from this game
[ ] |model - market| <= 10, or flagged with reason   [ ] Calibrated p (not raw) meets the ticket floor
```
Log every DROP or SWAP and the check that caused it, so Results & Grading can score "dropped then hit" vs "kept then missed" (team charter pre-flight rule).
