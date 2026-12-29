# NFL situational factor features (`nfl_factors/`)

Built 2026-10-21 (PT) for the NFL factor round (`PREREG.md`). Free data only: nflverse play-by-play 2006–2026,
schedules/closing lines (`data/raw/nfl_games.csv`), weekly player stats 2020–2026, PFR snap counts 2020–2026,
weekly rosters (height/weight) 2016–2026, injury reports 2016–2026, NGS/FTN participation 2016–2024, FTN free charting
2022–2026. Downloads: `python3 -m nfl_factors.fetch` (GitHub release assets nflreadr itself uses; manifest with sha256
in `data/raw/nfl_factors/manifest.json`). No Odds API credits, no paid data, no scraping.

## Availability labels (every feature carries one)

| Label | Meaning |
|---|---|
| `SCHED` | Known when the schedule is published (rest, travel, time zones, venue, surface, roof, division, kickoff time) |
| `LAG` | Computed only from completed games on UTC dates strictly before the game (EWMA states, injuries-free) |
| `FRI` | Friday final injury report (`report_status` Out/Doubtful). Published before kickoff; exact revision time not archived by nflverse |
| `PRIOR` | Prior-season aggregate only (participation/man-zone/routes: released after the season, so never used within season) |
| `PROXY` | Realized game-day value used as a stand-in for a pregame forecast (wind, temp, precipitation text, referee crew). Positive findings with this label are hypotheses for forward forecast capture, never deployable as-is |
| `FTNLAG` | FTN free charting from earlier weeks; vendor says charted within 48h, but nflverse `date_pulled` is a single bulk timestamp, so in-season release timing is unverified |

## Team state (per team-game, from PBP; all `LAG`)

EWMA over the team's prior regular-season games, half-life 4 games. Seed at week 1 = previous season's final value
shrunk 50% toward league mean, carrying weight of 4 games. Plays = `play_type in {pass, run}` with non-missing `epa`, no
kneels/spikes unless noted.

| Feature | Definition |
|---|---|
| `off_epa`, `def_epa` | EPA/play on offense; EPA/play allowed on defense |
| `off_sr`, `def_sr` | Success rate (nflfastR `success`) |
| `net_epa` | `off_epa - def_epa` |
| `proe` | Mean `pass_oe` (pct points) in neutral state: `wp` in [0.2, 0.8], quarters 1–3 |
| `pace` | Neutral-state seconds between consecutive offensive snaps within a drive (`game_seconds_remaining` diffs, clipped 0–60) |
| `nohuddle` | Share of offensive snaps with `no_huddle==1` |
| `expl_off`, `expl_def` | Share of plays gaining 20+ (pass) / 10+ (run) yards |
| `rz_td` | Offensive drives reaching opponent 20 that end in TD / such drives |
| `trail7_epa`, `trail14_epa` | Offensive EPA/play when `score_differential <= -7` / `<= -14` (comeback capacity) |
| `trail_proe` | `pass_oe` when trailing by 7+ (how hard they lean on passing when behind) |
| `lead7_def_epa` | Defensive EPA/play allowed when leading by 7+ (closing ability) |
| `go4` | Go rate on 4th down & `ydstogo <= 3`, `yardline_100` 30–65, `wp` 0.1–0.9 (coach aggressiveness) |
| `sack_allowed`, `sack_forced` | (sacks + QB hits)/dropbacks on offense / defense — pass-protection and pass-rush proxies |
| `pen_rate` | Accepted penalties against the team per play (both sides of ball) |
| `to_margin` | Takeaways − giveaways per game |
| `fum_luck` | Share of all fumbles in the team's games recovered by the team (pure-luck component) |
| `onescore_luck` | Season-to-date wins in games decided by ≤8 minus 0.5 × such games, per game played (`LAG`) |
| `pyth_resid` | Season-to-date win% minus Pythagorean (exponent 2.37) expectation |
| `stuff_def` | Share of opponent runs gaining ≤0 yards (run defense) |
| `adot_allowed`, `deep_expl_def` | Air yards/attempt allowed; share of 20+ air-yard completions allowed |
| `funnel` | `def_pass_epa - def_rush_epa` allowed (positive = pass funnel) |
| `blitz_def` | FTN share of opponent dropbacks with `n_blitzers > 0` (`FTNLAG`, 2022+) |
| `kick40` | Kicker FG% from 40+ yards over prior two seasons + to date, shrunk with 20 league-average attempts |
| `qb_starts` | Career regular-season starts of today's starting QB before this game (log1p) (`SCHED`-ish: starter from nflverse schedule; final starter confirmation is close-time knowledge) |
| `qb_change` | Today's starting QB ≠ team's previous-game starter (same season, week ≥2) |
| `hfa_resid` | Team's home ATS residual (result − spread_line) averaged over its home games in the 3 prior seasons, shrunk with 16 pseudo-games |
| `new_coach_early` | Head coach in first season with team and week ≤ 6 |
| `tank` | Week ≥ 13 and season-to-date win% ≤ 0.30 |

## Schedule / physiology (per team-game, `SCHED`)

| Feature | Definition |
|---|---|
| `rest` | nflverse `home_rest`/`away_rest` days, clipped 3–14 |
| `short` | rest ≤ 5 (Thursday after Sunday) |
| `bye` | rest ≥ 13 |
| `mini_bye` | previous game on Thursday and rest 9–11 |
| `prev_ot` | previous game went to overtime |
| `prev_margin` | previous game's final margin from the team's side, clipped ±28 |
| `travel` | log1p great-circle miles from the team's home stadium to the venue (hand-coded stadium coordinates, `nfl_factors/venues.py`) |
| `tz_shift` | venue UTC offset − team home UTC offset (positive = traveled east) |
| `clock_early` | away team's body-clock kickoff hour ≤ 10.5 (west-coast team in a 1 p.m. ET game) |
| `clock_late` | away team's body-clock kickoff hour ≥ 21 in a game kicking off ≥ 8 p.m. local (east team in west night game) |
| `altitude` | venue is Denver |
| `surf_mismatch` | away team's home surface class (grass vs artificial) differs from venue's |
| `turf` | venue surface artificial (fieldturf/astroturf/sportturf/matrixturf/a_turf) |
| `dome` | `roof in {dome, closed}` |
| `intl` | `location == Neutral` |
| `div`, `div_dog` | divisional game; `div × (+1 if home is the underdog else −1)` |
| `revenge` | team lost the previous meeting with this opponent within 400 days |
| `prime` | kickoff ≥ 19:00 ET |
| `thursday` | weekday Thursday (excludes Thanksgiving-week day games? no — all Thursdays) |
| `wind`, `cold`, `precip` | `PROXY`: outdoor-only wind mph (cap 30), temp ≤ 32°F, PBP `weather` text contains rain/snow/shower/sleet |
| `ref_pts`, `ref_pen` | `PROXY` (crew from nflverse postgame): referee's mean (total points − closing total) and penalties/game over prior 2 seasons, shrunk with 16 pseudo-games |

## Roster / injuries (2020+, needs snap counts; `FRI` + `LAG`)

Starter = player with ≥ 60% of team offensive (defensive) snaps averaged over the team's previous 3 games.

| Feature | Definition |
|---|---|
| `inj_ol`, `inj_skill`, `inj_db`, `inj_front` | Count of starters at OL (T/G/C), WR/TE/RB, CB/S, DL/LB with Friday status Out or Doubtful |
| `ol_weight_edge` | Snap-weighted OL weight (prior 3 games) minus opponent snap-weighted DL weight (lbs) |
| `wr_height_edge` | Snap-weighted WR height minus opponent snap-weighted CB height (inches) |

## Player features (props; R2 panel rows `edge_lab.r2.panel`, read from its cache, all `LAG` unless noted)

| Feature | Markets | Definition |
|---|---|---|
| `p_short` | all | own team rest ≤ 5 (idea 14) |
| `p_wind` | all | `PROXY` realized outdoor wind (idea 11) |
| `p_domecold` | rec, rec yds | own home roof dome/closed and game outdoor temp ≤ 40°F `PROXY` (idea 15) |
| `p_tz`, `p_clock` | all | abs(tz_shift) of player's team; early body-clock indicator if player's team is away |
| `p_vacate` | rec, rec yds, rush | Sum of prior-3-game target share (carry share for rush) of same-team players with Friday Out/Doubtful, × player's share of the remaining (non-out) prior share |
| `p_cb1out` | rec, rec yds (WR) | Opponent's top-snap CB (prior 3 games) Out/Doubtful |
| `p_olout` | rush, rec yds | own `inj_ol` |
| `p_height` | rec, rec yds | WR: player height − opponent snap-weighted CB height; TE: player height − opponent snap-weighted LB height |
| `p_pace` | all | own + opponent `pace` |
| `p_proe` | all | own `proe` + opponent's `proe` allowed (opponents' PROE vs this defense) |
| `p_funnel` | all | opponent `funnel` |
| `p_press_adot` | rec yds | opponent `sack_forced` × player EWMA aDOT |
| `p_deep` | rec yds | player EWMA aDOT × opponent `deep_expl_def` |
| `p_stuff` | rush | opponent `stuff_def` |
| `p_trailproe` | rec, rec yds, rush | own team `trail_proe` |
| `p_go4` | all | own `go4` |
| `p_blitz` | rec, rec yds (RB/TE) | opponent `blitz_def` (`FTNLAG`) |
| `p_manzone` | rec yds (WR/TE) | `PRIOR`: opponent prior-season man rate × (player prior-season yards/route vs man − vs zone) from participation `route`/`defense_man_zone_type` |
| `p_div`, `p_alt`, `p_turf` | all | divisional; Denver venue; artificial surface |
| `p_qbstarts` | rec, rec yds | own starting QB career starts (log1p) — level, not the change event (R3 A5 owns QB change) |

Every feature also feeds pick reasons (for/against) via `nfl_factors.reasons` once versioned; reasons are descriptive and
never imply an edge unless the factor survived.
