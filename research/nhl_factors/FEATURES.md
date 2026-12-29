# NHL situational & matchup factors — feature dictionary (round `nhl_situ`, 2026-10-21)

Guideline: Blaine's `NHL_Research_Model_Design.docx` (Oct 15; copied read-only from the Mac Desktop to
`/workspace/uploads/`). Rules taken from it and applied here: participation → time/role → opportunities → outcomes;
three clocks (source published / observed / available-for-model); every feature built only from games that
**started strictly before** the target game; projected ≠ confirmed; regulation vs OT-inclusive kept separate;
historical association ≠ incremental prediction ≠ dependence; rink recording effects are a measurement issue to be
re-checked in the current era, not imported correction factors.

Scope split (no duplication): the NHL R2 worker owns the shot-rate model (iCF/iFF/60, conversion, PP share,
linemates, opponent attempts allowed) in `models/nhl_r2`; R3 owns "skater points vs opposing starter/backups" and
"score effects on SOG". This round reuses R2's cached PBP/shift/ESPN files (`data/raw/nhl_pbp`, `nhl_shifts`,
`nhl_espn`) and adds one new free source: NHL gamecenter **right-rail** (`api-web.nhle.com/v1/gamecenter/{id}/right-rail`,
robots allows `/`, ≥1.2 s spacing, honest UA) for referees, linesmen, head coaches and scratches →
`data/raw/nhl_rightrail/`. Code: `models/nhl_situ/`.

## Clock labels
- **PRIOR** — computed only from games that started before the target game. Safe.
- **CTK (close-time-known)** — target-game value that is public before puck drop but is read from the postgame box/right-rail
  (starting goalie, dressed lineup, referee assignment). Real-time availability: starters usually confirmed ~T-60–90m,
  lineups at warmups, NHL referee assignments are published day-of. Historical tests using CTK fields measure
  "if we had it at close"; a historical prop snapshot may predate the news. Flagged in every result row.
- **MKT** — ESPN cached open/close odds (provider list; ESPN BET is the only near-complete provider after 2023-24).

## Team schedule / fatigue / travel (game markets; also props via combined model)
| id | feature | definition | clock |
|---|---|---|---|
| rest | rest days | days since team's previous game (cap 4) | PRIOR |
| b2b | back-to-back | rest == 1 | PRIOR |
| three_in_four | 3 games in 4 nights | target is the 3rd game in a 4-day window | PRIOR |
| tz_shift | time-zone change | |tz(venue now) − tz(venue of previous game)| in hours (ET/CT/MT/PT, Arizona = MT) | PRIOR |
| east_shift | eastward hours | max(0, tz now − tz prev) | PRIOR |
| travel_km | travel distance | great-circle km previous venue → current venue (home-arena coordinates; neutral sites excluded) | PRIOR |
| trip_idx | road-trip depth | consecutive road games including this one (0 at home) | PRIOR |
| homecoming | first home game after ≥4-game road trip | flag | PRIOR |
| goalie_b2b | starter played yesterday | target starter also started team's previous game and rest == 1 | CTK |
| backup | backup starting | target starter has <40% of team's starts this season (team ≥5 GP) | CTK |
| g_workload | goalie workload | shots faced by target starter in the 7 days before the game | CTK (identity) + PRIOR (count) |

## Team strength regression & game script
| id | feature | definition | clock |
|---|---|---|---|
| pdo10 | luck | team sh% + sv% over last 10 games (all situations, box SOG/goals) minus 1.000 | PRIOR |
| sh10 | finishing luck | team sh% last 10 minus season-to-date-prior league sh% | PRIOR |
| shot_minus_goal | process vs results | season-to-date shot share − goal share (shrunk, k=10 games) | PRIOR |
| comeback | comeback ability | share of games trailing after 2 periods in which the team earned ≥1 point (EWMA, shrunk k=20 to league) | PRIOR |
| pull_secs | goalie-pull aggressiveness | seconds per game with own net empty while trailing in regulation P3, excluding delayed-penalty pulls (<20 s spells not followed by trailing-goalie-out), EWMA hl=20 (tracks coach changes) | PRIOR |
| en_gf / en_ga | empty-net goals | EN goals scored / conceded per game, EWMA hl=20 | PRIOR |
| fav_en_combo | puck-line EN driver | favourite's en_gf + underdog's pull_secs/60 (z-scored, summed) | PRIOR + MKT (who is favourite) |

## Special teams & officiating
| id | feature | definition | clock |
|---|---|---|---|
| ref_rate | crew penalty rate | mean over the 2 referees of minor+major penalties per game in their prior games, shrunk (k=20) to league | CTK (assignment) + PRIOR |
| st_sum | special-teams scoring | both teams' prior PP goals for + PP goals against per game (EWMA) | PRIOR |
| pen_drawn | penalty drawing | opponent penalties taken per game vs this team (EWMA) | PRIOR |

## Depth, lineup, deployment
| id | feature | definition | clock |
|---|---|---|---|
| miss_toi_F / miss_toi_D | missing regulars | Σ avg TOI (last 10 team games) of regulars (≥7 of last 10 GP) absent from target lineup, by position group | CTK (lineup) + PRIOR |
| bottom_share | 4th-line usage | share of forward TOI to the team's 10th–12th forwards by TOI, last 5 games | PRIOR |
| oz_share | offensive-zone start share | player shifts beginning exactly at an O-zone faceoff / (O+D-zone starts), last 15 GP shrunk (k=20 starts) | PRIOR |
| pp_promo | recent PP promotion | player's PP-unit share last game − prior-5 average (R2 definition of PP unit time) | PRIOR |

## Physicality / blocking / faceoffs / rink
| id | feature | definition | clock |
|---|---|---|---|
| opp_block_rate | shot-blocking | opponent blocked attempts / attempts against (all situations), EWMA hl=10 | PRIOR |
| hits_pg | physicality | team hits per game EWMA | PRIOR |
| fo_pct | faceoffs | team faceoff win % EWMA | PRIOR |
| rink_sog | rink SOG recording factor | SOG recorded at this arena (both teams) / same teams' SOG elsewhere, prior games, shrunk (600 shots pseudo-count) — reimplemented from the R2 idea for a single-factor test only | PRIOR |
| divisional | same division | 2023-24 → 2026-27 alignment (ARI→UTA in Central) | PRIOR |

## Market-derived (props)
| id | feature | definition | clock |
|---|---|---|---|
| team_impl_vs_form | team implied goals − form | team implied goals from ESPN close (Poisson split of total by no-vig ML) − team prior goals/game (EWMA) | MKT (close; may post-date prop snapshot) + PRIOR |

## Not testable historically (documented, forward only)
- Faceoff-won props, hits/blocks props, goalie-saves alt ladders: no historical prices in `odds_hist.db` (only NHL SOG and points).
- Alt totals / alt puck lines / team totals / period lines: **no historical prices anywhere free** (ESPN gives main ML/PL/total only).
  Our distributions are calibration-tested against outcomes at alt thresholds; pricing is forward via Kalshi alt-ladder capture (`paper:kalshi_alt`).
- Matchup vs top defensive pair / line matching with last change: needs same-game shift overlap at target time (not pregame-knowable
  beyond "home has last change"); home/away already rejected as a SOG residual (NEGATIVE_RESULTS 2026-10-21).
- Same-day PP1/line promotions: DailyFaceoff capture began 2026-10-21 (R2 worker); no history.
- Arena altitude: n/a in NHL beyond Denver/Salt Lake; folded into tz/travel.
