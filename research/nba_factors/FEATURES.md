# NBA situational feature set (`models/nba_situ/features.py`)

Built 2026-10-21 (PT) for Blaine's "rest, travel, matchup, comeback, bench depth, height, and finer" request.
Output: `data/nba_factors/player_features.pkl` (one row per player-game that the player actually played, 2023-24 → 2025-26 plus the 2026-27 opener) and `data/nba_factors/team_games.pkl`.

**As-of rule.** Every learned or historical quantity uses only games strictly earlier than the target game (pandas `shift(1)` before every EWMA/cumsum). Facts about the target game that are on the public schedule (venue, opponent, tip time, national TV, rest, trip position) are allowed. Features labelled **CLOSE_KNOWN** use the target game's actual participation (who played/started) as a stand-in for inactive and starter news that is public by the closing quote (about 30 min before tip; our closes are at least 5 min before tip). These are reported separately and never used for an open-time claim.

**Sources (all free, no Odds API credits).**
- ESPN scoreboard cache `data/raw/nba_v2/scoreboard/*.json`: schedule, venue city, neutral site, national-TV broadcasts, linescores (overtime), tip time.
- ESPN box scores `data/raw/nba_v2/box` (2023-24, 2024-25) and `data/raw/nba_box` (2025-26): minutes, shooting splits, OREB/DREB, AST, TOV, STL, BLK, PF, +/-, starter flag, listed position.
- ESPN play-by-play: `data/raw/nba_v2/summary` (2023-24, 2024-25, cached earlier) plus `data/nba_factors/summary_slim` (2025-26, fetched now by `models/nba_situ/fetch.py`: one worker, at least 1.1 s between requests, stop on 403 or 429, and robots.txt returns 4xx, which project policy treats as allowed). The slim copy keeps only plays, officials, broadcasts and injuries.
- ESPN athlete bios `sports.core.api.espn.com/.../athletes/{id}` → `data/nba_factors/athletes`: height (in), weight, DOB. Height and DOB are static, so using them is not look-ahead.
- Static venue table `models/nba_situ/geo.py`: city-level lat/lon, standard UTC offset and elevation (public knowledge).
- Not used: stats.nba.com / nba_api (the NBA.com terms restrict automated collection; everything below is derivable from ESPN). Basketball-Reference (its terms bar scraping, and nothing here needs it). Firecrawl (not needed; 0 credits).

## Schedule, rest and travel (team-level; all are known in advance)
| Feature | Definition |
|---|---|
| `rest_days` | Full days off since the team's previous game in the same season (0 = back-to-back). |
| `b2b`, `three_in_four`, `four_in_six`, `five_in_eight` | Calendar density: ≥ n team games, including this one, within the last d days. |
| `games_last7` | Team games in the previous 7 days. |
| `travel_miles` | Great-circle miles from the previous game's venue city to this one. |
| `tz_shift`, `tz_abs` | Change in standard UTC offset since the previous venue (+ = moved east). |
| `altitude_game`, `altitude_visitor` | Game in Denver, Salt Lake City or Mexico City; the visitor version is for the away team. |
| `altitude_second_night` | Back-to-back where the previous game was in DEN/SLC and this game is elsewhere. |
| `day_after_ot`, `prev_ot` | Previous game went to overtime (from linescores); the day-after version also requires a back-to-back. |
| `trip_game_no` | Position on the current road trip (1..k; 0 at home; neutral sites count as away). |
| `home_after_trip_len` | Length of the road trip just completed, set only on the first home game after it. |
| `tip_et_hour`, `early_tip`, `tip_body_hour` | Tip hour in ET; early tip = before 4 pm ET; body-clock hour = tip hour in the previous venue's zone. |
| `national` | National broadcast (ESPN/TNT/ABC/NBA TV/Prime/NBC/Peacock) per the scoreboard. |
| `opp_*`, `rest_adv` | The same facts for the opponent, plus the rest differential (each side capped at 3). |

## Opponent defense, pace and matchup (as-of EWMA in games, shrunk to league)
| Feature | Definition |
|---|---|
| `ot_pace` | Opponent possessions per 48 (poss = FGA + .44 FTA − OREB + TOV, averaged over both teams). Half-life 15 games, pseudo-count 5. |
| `ot_def_rtg`, `ot_net_rtg` | Opponent points allowed per 100 possessions; opponent net rating (half-life 20). |
| `ot_opp3pa_rate` | Three-point attempts the opponent allows per 100 possessions. |
| `ot_blk_rate` | Opponent blocks per FGA it faces (rim-protection proxy). |
| `ot_dreb_pct`, `ot_oreb_pct` | Opponent defensive and offensive rebound percentages. |
| `ot_opp_ast_per_fgm` | Share of made field goals the opponent allows that are assisted. |
| `ot_tov_forced`, `ot_fta_allowed`, `ot_fta_drawn` | Per 100 possessions. |
| `dvp_posg_{pts,reb,ast,tpm}` | Opponent's allowed per-minute stat to the player's position group (G/F/C), as-of (half-life 15, pseudo-count 5), divided by the league group mean. |
| `dvp_arch_{...}` | Same, but grouped by the player's **archetype** rather than listed position. Archetype comes from expanding prior per-36 data (≥ 200 prior minutes): big (C, or ≥ 10 REB/36 with 3PA share < .2), creator (≥ 6.5 AST/36), shooter (3PA/FGA ≥ .45), otherwise slasher. |

## Comeback, resilience and blowouts (from play-by-play; team traits)
| Feature | Definition |
|---|---|
| per game | `max_deficit`; `secs_trail10` / `secs_lead10` (seconds trailing or leading by ≥ 10); `garbage_secs` (Q4/OT seconds with \|margin\| ≥ 20); `margin_q3` (margin entering Q4). |
| `t_comeback` | P(win \| trailed by ≥ 10 at some point); expanding, pseudo-count 15 toward league (~.24). |
| `t_blown_lead` | P(lose \| led by ≥ 10 at some point). |
| `t_trailed10`, `t_garbage_game`, `t_blowout_game` | EWMA rates (half-life 30): trailed by 10+; ≥ 240 garbage seconds; final \|margin\| ≥ 20. |
| `t_pull_when_trailing` | Coach tendency: starters' combined minutes in games entering Q4 within ±6, minus in games entering Q4 down ≥ 12 (expanding, pseudo-count 8). High means starters get pulled when the game strays. |
| `t_pull_when_leading` | The same when entering Q4 up ≥ 12. |
| `blowout_sens` (player) | Player's mean minutes in prior games with final \|margin\| ≥ 20 minus in games with \|margin\| ≤ 8, shrunk with 5 pseudo-games toward a fixed tier prior (−6 for ≥ 28 mpg, −1.5 for 18–28, +2 below 18). |

## Bench depth and rotation
`t_bench_share` (bench minutes share), `t_bench_pm48` (bench +/- per 48 bench minutes), `t_rot10` (players with ≥ 10 min), `t_top8share` (top-8 minutes share = rotation tightness). All are EWMA with half-life 10–20.
**CLOSE_KNOWN** `vacated_min` / `opp_vacated_min`: summed prior EWMA minutes (half-life 5) of the team's rotation players (EWMA ≥ 18 min, played ≥ 3 of the previous 5 team games) who did not play this game.

## Size
`height`, `weight`, `age` come from athlete bios. `opp_pos_height` is the opponent's minutes-weighted height in the player's position group over its recent games (EWMA, half-life 5). `height_delta_pos` = player height − `opp_pos_height`. `team_height_delta` = own minus opponent minutes-weighted team height.

## Player load, availability and finer factors
| Feature | Definition |
|---|---|
| `min_last7`, `prev_min`, `min_ewm10`, `player_days_since` | Player minutes load (last 7 days, last game, EWMA half-life 5) and days since his last game. |
| `missed_before`, `first_back` | Team games missed immediately before this one. First game back = missed ≥ 3, with ≥ 3 prior games for the team this season. |
| `revenge` | Player has ≥ 20 prior games for tonight's opponent. |
| `three_luck`, `three_vol_ratio` | Shot-luck regression: last-10 3P% (needs ≥ 20 3PA) minus long-run 3P% padded with 242 league-average attempts (Medvedovsky padding, S01), plus last-10 3PA/game over last-30 3PA/game (whether volume is stable). |
| `p_ft_long` | Padded FT%. |
| `p_pf36` | Foul propensity: PF/36 padded with 50 games at 3.0. |
| `split_home_{stat}`, `split_b2b_{stat}` | Player-specific splits with shrinkage: mean of (per-minute stat − player's running per-minute mean) in home (or B2B) games, divided by (count + k) with k = 25 (15 for B2B), relative to the player's mean. |

## Candidates not built, and why
- **Officiating crew:** R3 owns it (crew foul/FTA → points). Not duplicated.
- **Scorekeeper assists, OREB/DREB channel, bench overs in blowouts:** R3 owns them.
- **Opponent switching or drop scheme, transition frequency:** needs Synergy-style tags. The free endpoint is on stats.nba.com (terms) and ESPN play text has no possession type. Not built.
- **Contract year:** ESPN bios give only the current contract, so there is no as-of history. Not built (untestable historically without look-ahead).
- **Minutes restrictions:** not in the free history. `first_back` is the proxy.
- **Lineup continuity / exact on-court stints:** ESPN substitution text exists, but reliable stint reconstruction is out of scope this round. The rotation-tightness and absence features are the proxies.
- **Games before or after marquee matchups (look-ahead/letdown):** national TV is the marquee proxy. A standings-based "next opponent is elite" flag is cheap, but no direction prior was strong enough to pre-register a test. It enters the combined model only via `ot_net_rtg`.
