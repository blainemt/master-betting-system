# Data audit (written before any new 2026-27 outcome scoring)

Paper inventory only. This file records sample existence, dates, and factor-store coverage. It does not report hit rates, coefficients, or model scores for the 2026-27 holdout.

## Overlap (do not redo)

- `research/nba_factors/RESULTS.md` (NS1, 2026-10-21): 0/38 situational tests vs book closes on **player props**, 2023-24 to 2025-26. S15/S16 (3P luck) failed. Features included rest, B2B, travel, altitude, rotation, garbage, blowout-rest proxies. Those were prop-vs-close tests, not Kalshi alt game lines. This stream does not re-slice those prop tests.
- `research/overnight_nov3/queue/blowout_alt_oos_20261105_2125/REPORT.md`: tiny ticket-selected NBA **props** (9–17 legs, two games). Not promoted. Not an alt-line denominator.
- `research/grok_work/alt_ladder_2026-11-23/`: Kalshi alt-ladder finder, TRAIN Oct 21–Nov 8 / TEST Nov 9–23. Nothing promoted. Benter blend put essentially all weight on the ask for game lines. Used as the unverified-then-recomputed 75%+ baseline only, not as a factor-family test.
- `research/gameline_backfill_2026-11-28/REPORT.md`: walk-forward game-line calibrator vs Kalshi spread/total asks; no promotion. Found no `KX*TEAMTOTAL` or `KX*GAME` rows. Validation included Nov 13–28 (already seen). This stream does not refit that calibrator or rewrite that PREREG.
- `research/mass_search/`: broad rest/home/injury slices on mixed legs. Do not re-slice basic home/away or raw rest as a “new” family.
- Strategy Lab `research/strategy_lab/exp43_cache` and `exp43_idea59_results.json`: graded **0.90–0.99 props**, `date_min=2026-11-06`, `date_max=2026-11-30` (includes Nov 28–30). Out of scope (props, not alt game lines). Not used for fitting or rule choice. Nov 28–29 rows would have been excluded anyway.
- Another executor owns `research/cbb_track_2026-11-30/`; this stream does not touch it.

## Real Kalshi alt-line prices

Source A — `data/snapshots.db` table `kalshi_ladder_snapshot` (4,763,236 rows). Seventeen series exist. Game-line series only:

| Series | Market | Snapshots | Tickers | Events | fetched_at | start_utc | n yes_ask in (0,1) |
|---|---|---:|---:|---:|---|---|---:|
| KXNBASPREAD | SPREAD | 322,565 | 9,127 | 260 | 2026-10-21 .. 2026-12-01 | 2026-10-21 .. 2026-12-02 | 322,148 |
| KXNBATOTAL | TOTAL | 283,403 | 8,116 | 260 | 2026-10-21 .. 2026-12-01 | 2026-10-21 .. 2026-12-02 | 280,986 |
| KXNFLSPREAD | SPREAD | 113,938 | 2,250 | 73 | 2026-10-28 .. 2026-12-01 | 2026-10-30 .. 2026-12-01 | 113,715 |
| KXNFLTOTAL | TOTAL | 83,923 | 1,662 | 73 | 2026-10-28 .. 2026-12-01 | 2026-10-30 .. 2026-12-01 | 83,735 |
| KXNHLSPREAD | SPREAD | 81,150 | 1,622 | 249 | 2026-10-21 .. 2026-12-01 | 2026-10-21 .. 2026-12-02 | 81,145 |
| KXNHLTOTAL | TOTAL | 176,799 | 2,624 | 249 | 2026-10-21 .. 2026-12-01 | 2026-10-21 .. 2026-12-02 | 173,986 |

No `KXNBATEAMTOTAL`, `KXNFLTEAMTOTAL`, `KXNHLTEAMTOTAL`, `KXNBAGAME`, `KXNFLGAME`, or `KXNHLGAME` series in this table. **Team totals: blocked-no-data.** Moneylines are not the target of this stream.

There are **no pre-2026-27 Kalshi alt asks** in this database. All real-priced alt-line history on disk starts 2026-10-21 (NBA/NHL) or 2026-10-28 (NFL).

Source B — `data/master.db` `pick_log`, venue=Kalshi, last snapshot with `shown_at` at least 15 minutes before `start_utc` (or events.start_utc), ask `venue_implied` in (0.03, 0.97), one row per `leg_key`. Counts below are rung counts only (no outcomes were computed). Pacific game date = start_utc minus 8 hours.

| Cell | n rungs | n games | n PT dates | PT date min–max | median / p10 / p90 minutes before start | n with ask ≥ 0.75 | n rungs / games on Nov 28–29 PT |
|---|---:|---:|---:|---|---|---:|---|
| nba\|SPREAD | 9,288 | 193 | 30 | 2026-10-21 .. 2026-11-30 | 58.8 / 29.3 / 349.6 | 1,929 | 693 / 15 |
| nba\|TOTAL | 8,938 | 186 | 30 | 2026-10-21 .. 2026-11-30 | 57.4 / 29.3 / 349.6 | 2,377 | 695 / 15 |
| nfl\|SPREAD | 2,675 | 57 | 15 | 2026-10-22 .. 2026-11-30 | 77.5 / 55.3 / 340.0 | 719 | 487 / 10 |
| nfl\|TOTAL | 1,997 | 57 | 15 | 2026-10-22 .. 2026-11-30 | 82.1 / 55.3 / 348.1 | 448 | 354 / 10 |
| nhl\|SPREAD | 1,105 | 144 | 27 | 2026-10-21 .. 2026-11-30 | 104.7 / 41.3 / 353.5 | 350 | 56 / 7 |
| nhl\|TOTAL | 1,920 | 167 | 30 | 2026-10-21 .. 2026-11-30 | 104.7 / 41.3 / 353.5 | 646 | 104 / 11 |

No team-total market in `pick_log` (a `%TT%` scan was a false positive on `PROP:player_pass_attempts`).

`data/game_lines.db` has book moneyline/spread/total only (no team totals). NBA/NHL book rows are 2026-season snapshots with few closes. NFL has nflverse closes 1999–2026. These are not Kalshi alt asks.

## Factor stores

- `data/nba_factors/team_games.pkl`: 7,390 team-game rows, 133 columns, dates **2023-10-24 through 2026-10-20** (seasons 2023–2026). Includes pregame-style schedule fields (rest_days, b2b, travel_miles, tz_shift, altitude_*, early_tip, rest_adv) and trailing team rates prefixed `t_` (t_pace, t_rot10, t_top8share, t_bench_share, t_pull_when_leading, t_q4_lead_starter_min, t_garbage_game, t_blowout_game, t_fta_drawn). Same-game outcome fields (pace, garbage_secs, margin, pts) are **not** usable as pregame features for that game.
- `player_features.pkl` and `pbp_team.pkl` cover the same date span. `pbp_team.pkl` is aggregated (garbage_secs, margin_q3), not event-level PBP.
- Timeout event history: **absent**. `data/raw/matchup_O2/pbp` is empty; `data/raw/nhl_pbp` is archived; no NBA play-by-play event store with timeout flags was found.
- Clock-specific late-game fouling events: **absent** (no event-level PBP archive on disk).
- 2026-27 box scores: `data/raw/nba_box` has 147 games dated 2026-11-11 through 2026-12-01 (gap Oct 21–Nov 10 relative to the Kalshi window). `game_lines.db` `game_results` has NBA finals 2026-10-21 through 2026-11-29 (284 games) for scores, not rotation/PBP detail. Rolling 2026-27 coach/rotation/garbage features are therefore contingent on whether leak-free prior-game boxes can be built; if they cannot, those families are blocked for 2026-27 scoring.

## Frozen production baseline

`data/engine/alt_ladder_v1.json` `leg_prob`: for `nba|game`, `nfl|game`, and `nhl|game`, `w=0.0` and `model_cap=0.95`, so **R_prod = ask**. This file is not modified.

## Nov 23 baseline (recomputed; already-published TEST file only)

From `research/grok_work/alt_ladder_2026-11-23/rungs_scored.parquet`, TEST split, family=game, ask ≥ 0.75, mins_before ≥ 15, placeholders already absent in the file:

- nba|game: n=559 rungs, 27 games, PT dates 2026-11-09..2026-11-22, hit=0.806798, mean ask=0.868912.
- This matches the published “hit 80.7% vs 86.9% ask” (559 rungs, 27 games).
- Market split of that same cell: SPREAD 261 rungs / 22 games, hit 0.808429 vs ask 0.870999; TOTAL 289 / 18, hit 0.809689 vs ask 0.868467; ML 9 / 9, hit 0.666667 vs ask 0.822700 (ML is not an alt-line target here).

Confidence in this recompute: **high**.
