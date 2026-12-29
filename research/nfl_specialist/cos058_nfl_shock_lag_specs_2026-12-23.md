# CoS-058: NFL shock and lag lock specs (Dec 23, 2026)

Author: NFL Specialist. Written Wed Dec 23, 2026, about 9:00 AM PT. Every number below comes from files and read-only DB queries run this morning. All DB access used `file:...?mode=ro`. Nothing live was changed.
Working scripts and outputs: `/workspace/nfl_cos058/` (`rb_wr_shock.py`, `lag_rb.py`, `rb_events_all.csv`, `wr_events_all.csv`, `rb2_kalshi_matches.csv`). `injuries_2023.csv` and `injuries_2024.csv` there were downloaded from the nflverse GitHub releases.

**Bottom line:** The shocks are real, but they are not 85–95% locks on 0.35–0.70 asks.
- When RB1 sits, RB2's usage roughly doubles. Even so, RB2 clears 10+ rushing yards only 87.5% of the time (n=56), and the one clean Kalshi case we have repriced from the 0.60s to 0.91–0.98 within about 20–60 minutes of the news. By kickoff those asks were far above 0.70.
- A WR/TE1 absence barely moves the #2 receiver.
- Wind of 15–19 mph lowers passing yards, but totals in those games still went under only 55% of the time.
- Our stored Kalshi history can measure lag only at about 15–20 minute resolution, and only for two RB1-absence cases.

---

## Section 1: Matchup Engineer specs (shock features)

### 1.0 Sources, timestamps, and live availability (checked 8:55 AM PT today)
| Need | Path / endpoint | Timestamp field | Notes |
|---|---|---|---|
| ESPN injuries (live) | `https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries` | per item `injuries[].injuries[].date` (e.g. `2026-12-22T23:24Z`); top-level `timestamp` | HTTP 200, 0.50 s, 8.8 MB. Local copies: `data/raw/nfl_v4/injuries_current_<UTC>.json` plus a `.receipt.json` holding `url` and `fetched_at`. The newest is `injuries_current_20261223T1442Z.json`. |
| ESPN status history | `master.db` table `news_log` (league, source, team, player, status, detail, first_seen) | `first_seen` (our capture time, UTC ISO) | NFL: 6,968 rows, 499 distinct fetch times, Oct 20 to Dec 23. Median gap between fetches is 49 min (p90 360 min, max 142 h). That is too coarse to time a shock to the minute. |
| ESPN injury snapshots | `snapshots.db` table `injury_snapshot` (source, league, team, player, status, detail, report_time, fetched_at, slot) | `report_time` = ESPN `date`; `fetched_at` | NFL rows only from today: 2 fetches, 04:21Z and 16:00Z (8:21 PM PT Dec 22 and 8:00 AM PT Dec 23). Sources are 'ESPN injuries' and 'NFL official injuries'. The official rows have `report_time` = NULL. |
| Status-change events | `snapshots.db` table `news_event` (sport, team, player, kind, old_status, new_status, first_seen_at, prev_seen_at) | `first_seen_at` | 9 NFL rows, all from today. `news_lag` is **empty (0 rows)**, so no lag has been measured yet. |
| Kickoff time | ESPN scoreboard `.../nfl/scoreboard?dates=YYYYMMDD`, field `events[].date` (UTC, e.g. `2026-12-25T01:15Z`); `master.db events.start_utc`; `data/raw/nfl_games.csv` `gameday`+`gametime` (**gametime is ET**) | | Scoreboard HTTP 200, 0.18 s. |
| nflverse injuries (weekly) | `/workspace/nfl_cos050_051/raw/injuries_2025.csv`, `injuries_2026.csv`; 2023/2024 in `/workspace/nfl_cos058/` | **none**. Columns are season, week, team, gsis_id, position, report_status, practice_status | `report_status` ∈ {Out, Doubtful, Questionable, null}. This is the final weekly report, with no release time, so it cannot separate Friday news from later news. |
| Game-day inactive | `roster_weekly_{2024,2025,2026}.csv` (`/workspace/nfl_cos050_051/raw/`; 2026 also in `data/raw/nfl_v4/`), column `status` | none (weekly) | `status='INA'` means inactive for that game: about 160–217 players per week, and **0 of them recorded stats that week**. 2026 week 16 has 0 INA because the games haven't been played. **There is no `roster_weekly_2023.csv`** (nflverse returns 404), so 2023 relies on `report_status='Out'`. |
| Depth charts | `/workspace/nfl_cos050_051/raw/depth_charts_2025.csv`, `depth_charts_2026.csv` | `dt` (UTC, e.g. `2026-12-22T17:01:11Z`) | Columns: dt, team, player_name, espn_id, gsis_id, pos_grp, pos_abb, pos_slot, pos_rank. 2026 has 360 snapshots from Mar 22 to Dec 22, usually about every 12–24 h (around 07:01Z and 17:01Z). 2025 is about daily. |
| Weekly stats | `data/raw/nfl_week_{2023..2026}.csv` | none (post-game) | `player_id` = gsis_id. 2026 goes through week 15. |
| Snap counts | `data/raw/nfl_v2/snap_counts_{2020..2026}.csv` | none (post-game) | Keyed by `pfr_player_id`; map to gsis_id through `players.csv`. |
| Inactives feed | ESPN `summary?event=<id>` (HTTP 200) | | **Not usable for inactives.** Neither the scheduled HOU@PHI summary (401873140) nor a finished game (401872965) contains the word "inactive" or a roster/active flag. The official inactive list has to come from team/NFL announcements (X team accounts, NFL.com). **We have no stored, timestamped inactive-list history.** |

**Zero-leakage rule for every feature:** a shock counts only if its *knowledge time* is before the decision time.
- Knowledge time is `news_log.first_seen`, `injury_snapshot.fetched_at`, the ESPN item `date`, or the depth-chart `dt`. It is never the game week alone.
- Require `knowledge_ts < decision_ts`, and `decision_ts <= kickoff_utc − 5 min`.
- Weekly nflverse `injuries_*` and `roster_weekly` `INA` are fine for *outcome studies*. They are **not** valid as pregame features at a specific decision time, because they carry no timestamp.

### 1.1 Late inactive shock: RB1 out, RB2 volume spike (empirical)
**Definitions**
- RB1 = the team's RB/FB with the most carries in its previous game. RB2 = the second most.
- Baseline = RB2's mean over the team's previous 3 games. A missing stat row counts as 0.
- "RB1 absent" = roster `INA` for 2024–26, or `report_status='Out'` for any season.
- RB2-available filter: RB2 is not itself INA or Out.
- Seasons 2023–2026 REG. 2026 goes through week 15.

| Group | n | RB2 carries base → game (median) | Median carry jump | Rush yds base → game (median) | Median yds jump | Receptions base → game (median) | Carry share median base → game |
|---|---|---|---|---|---|---|---|
| RB1 roster-INA (2024–26) | 45 | 5.00 → 11.00 | **+6.33** | 17.33 → 38.00 | **+19.33** | 1.00 → 2.00 | 0.20 → 0.49 |
| RB1 listed Out (Friday report) | 34 | 4.67 → 10.00 | +6.17 | 18.83 → 35.50 | +17.33 | 0.67 → 2.00 | 0.19 → 0.42 |
| RB1 INA but **not** listed Out (late scratch) | 22 | 4.83 → 11.00 | +5.83 | 16.83 → 42.50 | +19.67 | 1.00 → 2.00 | 0.19 → 0.46 |
| RB1 absent, any RB2 | 59 | 5.00 → 11.00 | +5.67 | 17.67 → 36.00 | +15.33 | 1.00 → 2.00 | 0.20 → 0.41 |
| **Control: RB1 played** | 1,523 | 4.67 → 4.00 | −0.33 | 18.33 → 15.00 | −2.67 | 1.00 → 1.00 | 0.17 → 0.17 |

Share of cases where RB2 beat its own prior-3-game average:

| Group | Carries +30% / +50% | Rush yds +30% / +50% | Receptions +30% / +50% |
|---|---|---|---|
| RB1 roster-INA | 75.6% / 73.3% | 82.2% / 71.1% | 64.1% / 61.5% |
| RB1 listed Out | 73.5% / 70.6% | 73.5% / 70.6% | 67.9% / 64.3% |
| Late scratch | 72.7% / 68.2% | 81.8% / 63.6% | 55.0% / 55.0% |
| Control | 32.2% / 28.9% | 33.0% / 29.6% | 32.1% / 31.7% |

RB2 hit rates on fixed thresholds (these are what alt-line rungs settle on):

| RB2 outcome | RB1 absent, RB2 available (n=56) | Control (n=1,523) |
|---|---|---|
| Rush yds > 9.5 | **87.5%** | 59.4% |
| Rush yds > 19.5 | 76.8% | 42.3% |
| Rush yds > 24.5 | 64.3% | 35.9% |
| Rush yds > 39.5 | 42.9% | 21.6% |
| Carries > 9.5 | 58.9% | 19.2% |
| Receptions > 0.5 | 73.2% | 58.4% |
| Receptions > 1.5 | 58.9% | 31.6% |
| Receptions > 2.5 | 39.3% | 17.1% |

**Reading:**
- The RB1-out shock is large and consistent: RB2 roughly doubles carries and yards.
- Only the lowest rung (RB2 10+ rushing yards, 87.5%) reaches the 85% band. Rungs at 20+ yards and up sit at 77% or lower.
- Low rungs are exactly where Kalshi usually already prices high. In the KC case below, RB2 10+ rushing yards was 0.70–0.76 *before* the news.

**Counterexample (beneficiary risk):** HOU week 11, Thu Nov 19. Woody Marks led HOU in carries in week 10 (12) and was ruled Out. The prior-week "RB2", Emari Demercado, got 5 carries for 33 yards. **David Montgomery**, returning, got 26 carries for 107 yards. So the feature must identify the actual next man up: the depth-chart RB with `pos_rank` = next active, plus anyone returning from injury. Prior-week carry rank alone is not enough.

### 1.2 WR1/TE1 out, #2 target spike (empirical)
#1 and #2 are the top two WR/TE by targets in the team's previous game. Same absence definition and filters as above.

| Group | n | Targets base → game (median) | Median target jump | Receptions base → game (median) | Rec yds base → game (median) | Targets +30% / +50% | Receptions +30% / +50% |
|---|---|---|---|---|---|---|---|
| WR/TE1 roster-INA | 30 | 5.67 → 7.00 | +1.33 | 3.67 → 3.50 | 41.83 → 36.50 | 40.0% / 30.0% | 43.3% / 36.7% |
| WR/TE1 listed Out | 30 | 5.33 → 5.00 | +0.50 | 3.33 → 4.00 | 35.83 → 36.50 | 36.7% / 23.3% | 33.3% / 26.7% |
| INA but not listed Out | 11 | 5.67 → 7.00 | +1.67 | 4.00 → 5.00 | 45.00 → 42.00 | 45.5% / 36.4% | 63.6% / 54.5% |
| Control: #1 played | 1,550 | 5.33 → 5.00 | −0.33 | 3.67 → 3.00 | 41.33 → 37.00 | 27.7% / 22.3% | 29.6% / 25.9% |

Fixed thresholds, #2 when #1 is absent (n=41) vs control:
- Receptions > 3.5: 58.5% vs 47.6%.
- Receiving yards > 39.5: 48.8% vs 47.4%.
- Receiving yards > 49.5: 31.7% vs 37.2%.

**Reading:** Target share moves only from about 0.18 to 0.23 (median). A vacated WR1/TE1 target load spreads across several players, so **the #2 receiver is not a shock-lock candidate.**

### 1.3 OL/CB injury shocks: join spec (no outcome study run)
1. Starter at decision time: take the latest `depth_charts_2026` snapshot with `dt < decision_ts` (and `dt < kickoff_utc`). Keep rows with `pos_rank = 1` and `pos_abb` in {LT, RT, C} for the OL, or {LCB, RCB, NB} for CBs.
2. Status: join ESPN status on (`team`, player). Map ESPN athlete id to `gsis_id` through `players.csv.espn_id` or `roster_weekly.espn_id`. Use the latest status whose knowledge time (`news_log.first_seen` or `injury_snapshot.fetched_at`) is `< decision_ts`.
3. Shock = starter's status becomes Out/Doubtful, or the starter is on the inactive list, **and** the previous snapshot did not already show it.
4. Outcomes to test later: team sack rate and pressure allowed, opponent WR/TE receiving, team rush yards, game total. Depth-chart snapshots are about 12–24 h apart, so a starter change inside game day may not show up. Confirm with the inactive list.
5. Caveat: the depth chart can disagree with who actually starts. For example, the Dec 22 17:01Z PHI snapshot lists QB1 = Joe Milton III, with Tanner McKee as QB2. Treat it as a prior, not as truth.

### 1.4 Weather / wind shocks
- **Roof/surface/wind history:** `data/raw/nfl_games.csv` has `roof` (outdoors/open/dome/closed), `surface`, `temp`, `wind`, `stadium`, `total_line`, `total`. `wind` is the **game-time observed** value, so it is valid for outcome studies only. A pregame feature must use a forecast captured before kickoff.
- **Coverage gap:** for 2026 outdoor/open games, `wind` is missing in 144 of 188 rows. Only 44 of the played 2026 outdoor games have wind. Treat 2026 as incomplete.
- **Week 16 roof gaps:** `roof` is NaN for CIN@IND (Lucas Oil), TB@ATL (Mercedes-Benz) and JAX@DAL (AT&T). All three are retractable-roof stadiums. Since 2023 they were "closed" in 26, 26 and 31 games, so treat them as indoor unless reported open.
- **Live forecasts (free):**
  - Open-Meteo: `https://api.open-meteo.com/v1/forecast?latitude=..&longitude=..&hourly=temperature_2m,precipitation,wind_speed_10m,wind_gusts_10m&wind_speed_unit=mph&timezone=UTC`. HTTP 200, 0.21 s.
  - NWS: `https://api.weather.gov/points/<lat>,<lon>` → hourly forecast URL. HTTP 200, 0.14 s.
  - Local Open-Meteo captures: `data/raw/nfl_v4/weather_<espn_event_id>_<UTC>.json`. They hold `hourly.wind_speed_10m`, `precipitation` and `temperature_2m`, **but no gusts**. Add `wind_gusts_10m` to future captures.
  - Stadium coordinates: `data/raw/nfl_v4/geocode_<venue_id>.json`.

**Empirical, 2023–2026 REG outdoor/open games** (team stats from weekly files, summed per game):

| Wind (mph, observed) | n | Pass yds/game | Pass att/game | Receptions/game | Rush yds/game | Points | Closing total | Points − close | Under rate |
|---|---|---|---|---|---|---|---|---|---|
| < 10 | 375 | 458.2 | 64.7 | 42.0 | 234.4 | 45.5 | 44.0 | +1.46 | 45% |
| 10–14 | 122 | 448.3 | 65.3 | 41.8 | 228.6 | 42.5 | 42.8 | −0.23 | 55% |
| **15–19** | 39 | **412.6** | 63.6 | 40.1 | 232.4 | **39.5** | 42.2 | **−2.69** | **55%** |
| ≥ 20 | 7 | 371.7 | 53.3 | 33.1 | 247.9 | 47.4 | 41.6 | +5.86 | 43% |
| missing | 163 | 463.3 | 65.7 | 41.8 | 226.7 | 44.9 | 43.8 | +1.11 | 49% |
| indoor (dome/closed) | 334 | 485.7 | | | | 47.2 | 45.5 | | |

**Reading:**
- At 15–19 mph, passing yards drop by about 45 per game compared with < 10 mph, and scoring runs about 2.7 points under the close.
- The under still hit only 55%. At ≥ 20 mph there are only 7 games, which is noise.
- One of those 7, SF@PHI in 2023 week 13, is listed at 44 mph wind and finished 61 points with 628 passing yards. Treat that row as suspect data.
- **Wind is a real lean, not an 85% lock.**

---

## Section 2: Strategy Lab specs (stale Kalshi asks and repricing lag)

### 2.1 Where timestamped Kalshi NFL quotes live
| Store | Table | NFL content | Cadence / timestamps |
|---|---|---|---|
| `master.db` | `quotes` (book='Kalshi', league='nfl') | **2,183,333 rows**, Oct 21 to Dec 23, 134 events. Markets: reception_yds 643k, SPREAD 423k, receptions 414k, TOTAL 314k, rush_yds 275k, pass_yds 96k, ML 18k | `fetched_at` UTC ISO with microseconds. Pregame rows fetched before start: 2,171,644. **This is the only multi-week intraday Kalshi NFL history.** |
| `snapshots.db` | `kalshi_ladder_snapshot` (yes_bid/yes_ask/no_bid/no_ask plus sizes, slot, fetched_at) | NFL: 5,212 rows, **only HOU@PHI (Dec 24)**, today 08:01Z–16:10Z (12:01 AM–8:10 AM PT), 25 slots. Series: KXNFLPASSYDS, KXNFLREC, KXNFLRECYDS, KXNFLRSHYDS, KXNFLSPREAD, KXNFLTOTAL | About every 16–20 min. `kalshi_offer_capture`/`kalshi_offer_page` also hold KXNFLCOMBO raw pages. |
| `snapshots.db` | `line_snapshot` | NFL Kalshi 2,256 rows, today only | |
| `pm.db` | `pm_prices` | Kalshi NFL price history covers **only KXNFLGAME (moneyline, 125 markets) and one celebrity market**. **No NFL props, spreads or totals.** | 1-min and 60-min candles |
| `pm.db` | `pm_alt_markets`, `pm_alt_prices` | **empty (0 rows)** | |
| `odds_hist.db` | `prop_lines` | Sportsbook props only (no Kalshi): reception_yds, receptions, rush_yds, 2023-09 to 2026-01-04. Median 1.4 snapshots per event, mostly about 0.2 h before kickoff | Not usable for lag |

**Price semantics in `master.db quotes` (Kalshi NFL):**
- **Props:** `price` is the ask for that `selection` (over/under), on a 0–1 scale. The `ask` column is NULL for all props. Over ask + under ask has median 1.02 (p5 1.01, p95 1.06), which fits two asks.
- **Spreads/totals:** `price` holds American odds and `ask` holds the 0–1 ask (populated on 66% of those rows).

**Intraday coverage in `master.db`:**
- 74 events have Kalshi quotes in the last 6 h before kickoff.
- In that window the median event has 13 distinct capture minutes, and the median gap between captures is **16.5 min** (p75 23.5, p90 56.7).
- 47 events have a capture between T-100 and T-80 min, i.e. around the inactive release.
- The median event's last capture is 23 min before kickoff.
- Coverage is uneven by day. There are gaps, for example Dec 11–15.

**Ladder mid-range supply, HOU@PHI today:** rows with yes_ask in 0.35–0.70 number 1,514 across 73 tickers; no_ask in that range, 1,551 rows across 75 tickers. By series (tickers with a yes_ask in range / total tickers): PASSYDS 6/18, REC 14/62, RECYDS 33/95, RSHYDS 8/29, SPREAD 7/27, TOTAL 5/19. 187 of 250 tickers changed bid or ask at least once across the 25 slots.

### 2.2 Repricing windows: what we can and cannot measure
| Window | Event | Measurable now? |
|---|---|---|
| A | Friday final designations (about 1:00–1:30 PM PT) | Partly. `news_log` gives status changes, but its median fetch gap is 49 min, and Kalshi captures are about 16 min apart. Resolution is roughly ±1 h. |
| B | Overnight beat-reporter news before T-90 | No. We store no reporter/X timestamps. |
| C | T-90 inactives | Partly for quotes: 47 events have a capture near T-90. **Not for the shock time:** no inactive list is stored with timestamps, and ESPN summary has no inactives. |
| D | T-180 to T-30 weather shift | Not historically. Local weather captures are sparse (a few per event in `data/raw/nfl_v4/weather_*`). |

**Observed cases: RB1 absent, with Kalshi RB2 rushing quotes in `master.db`.** Only 2 of the 2026 RB1-absence events have such quotes.

1. **KC, week 10, Sun Nov 15, 10:00 AM PT kickoff.** RB1 was Kenneth Walker III; RB2 by prior-week carries was Emmett Johnson.
   - `news_log` shows Walker Questionable on Fri Nov 13 at 12:06 PM PT, then **Out on Sat Nov 14 at 8:53 AM PT**. That Out time is an upper bound, because of the fetch cadence.
   - Johnson rush-yards over asks, Sat Nov 14 PT:

     | Time (PT) | 9.5 | 19.5 | 29.5 | 39.5 |
     |---|---|---|---|---|
     | 7:15 AM | 0.76 | 0.66 | 0.66 | 0.61 |
     | 8:12 AM | 0.85 | 0.66 | 0.66 | 0.61 |
     | 8:32 AM | 0.98 | 0.93 | 0.78 | 0.82 |
     | 9:10 AM | 0.99 | 0.97 | 0.93 | 0.84 |

   - Johnson 2+ receptions went from 0.47 to 0.63 over the same span.
   - So the repricing took **about 20–60 minutes**, and the 0.35–0.70 asks were gone by about 8:30 AM PT Saturday, more than 25 hours before kickoff.
   - Outcome: Johnson had 22 carries for 101 yards and 6 receptions.
2. **HOU, week 11, Thu Nov 19.** Marks was Out, but the beneficiary was the returning Montgomery (see §1.1).
   - Demercado rush asks stayed flat at about 0.73 (9.5) and 0.53 (19.5) from Wed through Thu.
   - Montgomery's 49.5-yard over ask sat at 0.54–0.61 throughout.
   - The market had already priced Montgomery as the lead back. There was no stale ask, and the naive RB2 pick was wrong.

**Conclusion:** In the only clean historical case, Kalshi absorbed a confirmed RB1 absence within about an hour, a day before kickoff. Nothing in our data shows 0.35–0.70 asks staying stale after a confirmed shock. With n=2, this is suggestive, not proof.

### 2.3 Shadow logger needed for the Week 16 Christmas slate (Dec 24–28)
Slate, from `nfl_games.csv` and the ESPN scoreboard. Times PT; ESPN event ids in brackets.
- **Thu 12/24:** HOU@PHI 5:15 PM [401873140], outdoors.
- **Fri 12/25:** GB@CHI 10:00 AM [401873141]; BUF@DEN 1:30 PM [401873142]; LAR@SEA 5:15 PM [401873143]. All outdoors.
- **Sat 12/26:** CIN@IND 1:30 PM; WAS@MIN 5:00 PM (dome).
- **Sun 12/27:** 10:00 AM PT games TB@ATL (indoor), LAC@MIA, ARI@NO (dome), NE@NYJ, CAR@PIT, CLE@BAL; TEN@LV 1:05 PM (dome); SF@KC 1:25 PM; JAX@DAL 5:20 PM.
- **Mon 12/28:** NYG@DET 5:15 PM (dome).

The existing recorder already writes `snapshots.db kalshi_ladder_snapshot` about every 16–20 min. **Do not modify it.** Add a separate, append-only shadow logger that writes new files under `research/nfl_specialist/cos058_shadow/`:
1. **Kalshi ladders every 2 min** from T-24 h to kickoff for every Week 16 game. Pull all six NFL series plus KXNFLCOMBO from the public Kalshi markets endpoint. Save ticker, yes_bid, yes_ask, no_bid, no_ask, ask sizes, and fetch time in UTC and PT.
2. **ESPN injuries every 2 min.** Save each item's `date` and status, and record `first_seen` when a status changes.
3. **Inactives at T-90:** a manual or X-sourced snapshot with the exact post time, since ESPN summary doesn't carry them. Also save the depth-chart `dt` snapshot.
4. **Weather every 15 min** for the outdoor games: Open-Meteo including `wind_gusts_10m`, plus NWS hourly.
5. **Output per shock:** shock knowledge time, the first capture where the affected ask moved by 5¢ or more, the minutes of lag, and whether any ask stayed in 0.35–0.70 after confirmation. Grade outcomes after the games.

Holiday timing differs from a normal Sunday. Friday's GB@CHI inactives post at about 8:30 AM PT. Thursday and Monday inactives post 90 min before the 5:15 PM PT kickoffs, about 3:45 PM PT. Final designations come the day before each game.

### 2.4 Where an 85–95% hit rate on 0.35–0.70 asks is plausible (ranked)
1. **Confirmed RB1 inactive/Out → the true next RB's low rushing-yards alt (10+).** Outcome rate is 87.5% (n=56). It only pays if that ask is still 0.35–0.70 after confirmation. In the KC case it was 0.70–0.76 before the news and 0.98 within the hour. **Plausible only for a late scratch (T-90 or later) where the ask is verified unchanged after the inactive list posts.** Late scratches did produce a similar RB2 jump (median +19.7 rush yards, n=22).
2. **Confirmed RB1 out → next RB receptions over 0.5.** Only 73.2% (vs 58.4% control). Not a lock.
3. **QB1 surprise inactive → team total / passing unders.** Not studied here because of time. Treat as unquantified.
4. **Sudden heavy wind.** 15–19 mph games went under 55% of the time. Not a lock.

**Warnings:**
- WR/TE1 absence does not create a #2 spike worth trading (receptions > 3.5 hits 58.5%).
- Prior-week RB2 is sometimes the wrong beneficiary (HOU week 11).
- Any 85–95% claim needs **both** a confirmed shock with a timestamp **and** a verified stale ask captured after that timestamp. Model probability alone is not enough: the Dec 8 audit found NFL props the model rated 80%+ hit 56.8%.
- Without the shadow logger, lag cannot be measured below about 15–20 minutes, and inactive times cannot be measured at all.
