# CoS-058: NHL shock and lag lock specs (goalie, PP1, scratch shocks; Kalshi lag)

NHL Specialist, Wed Dec 23 2026, written about 9:05 AM PT. Working files are in `research/nhl/cos058_2026-12-23/`.
No live DB, :8787 or tracked file outside `research/nhl/` was touched. Kalshi and NHL calls were public GETs only.

**Bottom line.** No pregame NHL shock we can measure turns a 0.35–0.70 line into an 85–95% lock.
- Backup and cold-goalie starts move team goals and win rate by about 0.1 goals and 2–3 win-rate points.
- A scratched player's prop does **not** settle NO. It settles at the **last fair price** (Kalshi contract terms, confirmed by scalar settlements).
- The Kalshi 1-minute candlestick lag measurement was **not completed** in this pass (see Part 2 §2). Nothing below claims a measured reprice lag.

---

## Part 1: Spec for Matchup Engineer

### 1.1 Goalie shock (backup, AHL call-up, late flip)

| Item | Verified fact |
|---|---|
| `research/nhl/goalie_features_cache/team_goalie_flags.pkl` | 6,348 team-games (3,174 games), 2024-10-04 to **2026-12-16**. Columns: `gameId, date, team, opp, starter, starter_name, g_sv_reg, g_q, g_shots_prior, g_gsaa_prior, backup, start_share, g_rest, g_b2b, team_b2b, opp_starter, opp_g_q, opp_g_sv_reg, opp_backup, opp_start_share, opp_g_rest, opp_g_b2b, opp_team_b2b`. |
| Column names | There is **no** `is_backup`, `opp_is_backup` or `opp_goalie_sv_l5`. Use `backup` / `opp_backup`, and `opp_g_sv_reg` (shrunk prior save %) or `opp_g_q` (= `opp_g_sv_reg` − league prior sv%). |
| `backup` definition (`research/nhl/goalie_flags.py`) | 1 if the starter is not the modal starter of the team's previous 10 starts. Every "prior" field uses games on **strictly earlier dates**. Starter identity is `gamesStarted==1`, which is **retrospective**. `backup` mean is about 0.41, so it marks "not the usual starter", not "weak goalie". |
| `goalie_games_20262027.json` | List of goalie-game rows: `gameId, gameDate, playerId, goalieFullName, teamAbbrev, opponentTeamAbbrev, homeRoad, gamesStarted, shotsAgainst, saves, goalsAgainst, timeOnIce, ...`. Rows from Dec 9 on carry `source='boxscore'`. |
| Join key | `(gameId, team)`; player props join on `(gameId, team)` for own goalie and `(gameId, opp)` for opposing goalie. For a **pregame** decision, replace retrospective starter identity with the confirmed goalie (below) and compute `backup` from prior starts only. |

**Near-tip sidecar** `research/nhl/near_tip/nhl_near_tip_<YYYY-MM-DD>.json` (schema `nhl_near_tip_sidecar/1`; files exist for Dec 16, 17, 18, 21, 22):
- `games[<nhl game id>].away_goalie` / `.home_goalie`: `{name, status: CONFIRMED\|LIKELY\|UNCONFIRMED\|UNKNOWN, dfo_strength, dfo_goalie_id, status_updated_utc, note, source_name, flip_from_previous}`.
- `games[id].goalie_flips`: `[{team, side, from, to, from_status, to_status, detected_pt, minutes_to_puck_drop, late}]`. A flip means the named goalie changed versus the previous snapshot.
- `games[id].goalie_status_changes`: `[{team, side, goalie, from, to, detected_pt}]`. Status-only changes such as UNCONFIRMED to CONFIRMED.
- `games[id].late_goalie_flip`: any flip detected at ≤120 min to puck drop.
- `games[id].snapshot_pt`, `start_time_utc`, `start_time_pt`, `minutes_to_puck_drop`, `pregame_locked`, `windows_refreshed`.
- `detected_pt` is **our observation time**, bounded by the run cadence. On Dec 17 the first daytime run was 11:57 AM PT, so changes from the morning were all stamped 11:57.

**DailyFaceoff timestamp (verified in `__NEXT_DATA__` → `props.pageProps.data[]`, Dec 9 and Dec 17 pulls):**
- The only timestamp is **`{away,home}NewsCreatedAt`** (UTC, ms), stored by the sidecar as `status_updated_utc`. Status is `{away,home}NewsStrengthName` (`Confirmed` id 2, `Likely` id 3, null = Unconfirmed). Puck drop is `dateGmt`.
- There is **no** `updatedAt` or `confirmedAt` field.
- `NewsCreatedAt` is the time the news item was posted. It can be from the previous day (DET Postava, Dec 17 game: `2026-12-16T16:57Z`), and it changes when the status changes (NJD Hellebuyck Dec 9: Likely 15:51Z, Confirmed 23:30Z).
- Rule: `t_confirm_utc` = `NewsCreatedAt` only when strength = Confirmed **and** `NewsCreatedAt` ≤ our fetch time. Otherwise use the first sidecar snapshot showing CONFIRMED as an upper bound.
- Observed confirmation times were mostly morning: T−400 to T−500 min. Two late flips were detected near T−57: DET Tarasov→Gibson on Dec 18 (`NewsCreatedAt` 22:49Z = 2:49 PM PT, T−71) and BOS DiPietro→Swayman on Dec 22 (`NewsCreatedAt` 22:49Z, T−70).

**Empirical shock size** (`cos058_2026-12-23/goalie_shock_study.py` → `goalie_shock_study.json`; 6,348 team-games, 2024-25 to 2026-12-16; team GA = sum of goalie goals against, which excludes empty-net goals):

| Starter class (prior-only) | Team-games | Team GA | Team win rate* |
|---|---|---|---|
| Primary starter | 3,638 | 2.818 | 0.508 |
| Regular backup | 2,073 | 2.935 | 0.491 |
| Third-string backup (start share <15%) | 311 | 2.939 | 0.476 |
| Cold (≤2 prior NHL starts in the 3-season cache) | 255 | 2.906 | 0.489 |

\*Win by goalie-GA; ties dropped. This is approximate.

Opponent goals scored minus the opponent's prior-season average:
- Facing a regular backup: **+0.071** [+0.002, +0.144].
- Facing a third-string backup: +0.122 [−0.082, +0.324].
- Facing a cold starter: −0.035 [−0.273, +0.210].

Skater production when facing each class, 2026-27, Oct 16 to Dec 16, versus facing a primary starter (game-clustered 95% CI):

| Opposing goalie | Points per skater-game | P(points ≥ 1) |
|---|---|---|
| Regular backup | +0.003 [−0.035, +0.042] | −0.004 [−0.027, +0.019] |
| Third-string backup | +0.023 [−0.038, +0.088] | +0.024 [−0.016, +0.065] |
| Cold starter (14 games) | −0.028 [−0.177, +0.100] | −0.028 [−0.124, +0.052] |

Earlier OOS results:
- `b2b_goalie_test_2026-12-08.json`: no goalie term beat baseline. own-backup by side: Brier −0.00031 [−0.00071, +0.00008]. All goalie terms: −0.00002.
- B2B overs fell short by −8.3 pts [−15.6, −1.1].
- `oos_goalie_ptsno_2026-12-17/results.json`: opposing backup gave "NO EDGE" on points-NO.

**Conclusion:** a backup or cold goalie is worth roughly **+0.1 goals and 2–3 win-rate points**, and about 0 to +2 points on opponent skater props. Cold or AHL starters did **not** show a larger effect in this sample. Treat any goalie shock as a small adjustment, not a lock.

### 1.2 PP1 promotion and TOI / line-slot shock

| Item | Verified fact |
|---|---|
| `research/nhl/goalie_features_cache/nhl_games.pkl` | 19,799 skater-games, **2026-09-29 to 2026-12-16** only. Columns: `gameId, date, playerId, name, team, positionCode, fwd, toi, ev, pp, pp_share, ev_rank, pts, g, a, sog, ppg`. |
| Dec 9+ gap | `ev`, `pp`, `pp_share` and `ev_rank` are **NaN on 100% of rows for Dec 9–16** (1,980 rows). `toi`, `pts`, `sog` are complete. Cause: the stats REST fallback uses the api-web boxscore. |
| Boxscore | `api-web.nhle.com/v1/gamecenter/<id>/boxscore` skaters have `toi`, `powerPlayGoals`, `sog`, `shifts`, but **no EV/PP TOI split**. |
| Stats REST | `skater/timeonice` with a game or season filter returns HTTP 400 "Unsupported request". |
| shiftcharts | `https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId=...` returns 200 but is **empty for many dates**: Oct 22–28, Nov 12–19, and Nov 24 to Dec 15, including Dec 9–15. Dec 16 has data. It is not a reliable fix (`shiftcharts_coverage.json`). |
| **Working source** | NHL htmlreports TOI shift reports: `https://www.nhl.com/scores/htmlreports/20262027/TV0<game>.HTM` (away) and `TH0<game>.HTM` (home). Each player block ends with a `TOT` row giving SHF, AVG, TOI, **EV TOT, PP TOT, SH TOT**. Coverage is **550/550 games**, 2026-09-29 to Dec 16. |
| Validation | Parsed with `cos058_2026-12-23/parse_html_toi.py` → `html_toi_2026.pkl`. Joined to `nhl_games.pkl` on `(gameId, team, normalized name)`: 98.5% matched. On pre-Dec 9 rows, PP matches stats REST within 0.05 min on 99.86% (MAE 0.0048 min); EV matches on 99.87%. Post-hoc only: use it for games strictly before the target date. |
| Matchup files (read-only) | `research/matchup_features/scratch_nhl_games.pkl`: same 17 columns, 19,799 rows, 2026-09-29 to 2026-12-16. `research/matchup_features/p2_role_nhl.py` builds as-of features from games with `date < target`: `pp_promo` = PP share (player PP / team-max PP) last 3 minus season; `pp_z` = (PP last 5 − season mean) / sd; `line_promo` = season mean EV rank − last-3 mean EV rank; `toi_z`; `missed`; `first_back`. Join on player **name** + `pt_date`. |
| Existing OOS | `pp_trend_test_2026-12-08.json`: PP-minutes change + opponent goalie quality gave Brier **−0.00093** [−0.00191, +0.00008], 11/16 nights. The static PP1 flag **hurt**: +0.00041 [+0.00004, +0.00078]. |

**Zero-leakage PP1 promotion join:**
1. Shock time: a regular PP1 player (season PP share rank 1–5 on the team, prior games only) is listed OUT/IR/LTIR in ESPN injuries. Use the ESPN item `date` (sidecar `injuries_slate[].updated_utc`) or the first sidecar snapshot listing them, as `t_shock_known_utc`.
2. Next man up: the teammate with the highest prior PP TOI among the remaining players.
3. Label from prior absences only: that teammate's PP TOI in earlier games where the PP1 player was absent, versus his own season PP TOI. The htmlreports PP TOT fills Dec 9–16.
4. Features use only games with `date < target date`. The target game's PP TOI is a label, never a feature.

### 1.3 Top-line scratch / injury redistribution

- **ESPN injuries:** `https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries`. Top-level `timestamp`. Each item has `status`, `date` (minute precision, Z), `shortComment`, `longComment`, and `athlete.displayName`. The ESPN athlete id is **not** the NHL playerId, so join by normalized name + team.
- **Sidecar:** `injuries_slate[]` = `{player, team, status, espn_status, injury_type, note, updated_utc, return_date}`. `player_flags[<normalized name>]` = `{player, team, opponent, game_id, verdict, reasons, injury_status, ...}`. `DROP` = ESPN OUT/IR/LTIR/SCRATCHED. On Dec 22, `player_flags` was empty (0 keys) because no predictions list was loaded, so fall back to `injuries_slate`.
- **Vacated usage gap:** `models/lab/vacated.py` looks for `models/lab/artifacts/vacated_<lg>_<market>.json`. `models/lab/artifacts/` contains only `vacated_nba_player_points_rebounds_assists.json` and `vacated_runtime_policy.json`. **No NHL vacated artifact exists.** On Dec 16, 368 of 368 NHL rows had `vacated_adj` = 0.0 with the flag "vacated: snapshots missing/stale (>12h)" (`research/nhl/near_tip_refresh_check_2026-12-16.md`).
- **Zero-leakage shock join:** key `(date, team, scratched_player_id)`. Teammates are the same-team players in prior games. Features come from strictly prior-date logs: TOI, SOG, points, PP TOI (htmlreports for Dec 9+), and the teammate's stats in prior games the scratched player missed. Flag the case where a top-6 forward (prior TOI ≥ 20 min or EV rank ≤ 6) or the #1 PP defenseman is first reported OUT **after** the morning predictions run (about 7:36 AM PT) and before `start_time_utc`. Use the ESPN `date` as the report time and the sidecar `snapshot_pt` as our observation time. This redistribution effect has **not** been measured yet.

---

## Part 2: Spec for Strategy Lab

### 2.1 Which NHL Kalshi series exist (public API, Dec 23)

| Series | Status | Notes |
|---|---|---|
| `KXNHLPTS` (Pro Hockey Points) | Exists | Strikes 0.5, 1.5, 2.5 (1+/2+/3+). 2026-27 markets in the historical endpoint run Sep 29 to Nov 3. Later dates come from `/markets`. |
| `KXNHLAST` (Assists) | Exists | Strikes 0.5, 1.5, 2.5. |
| `KXNHLGOAL` (Goalscorer) | Exists, but only in `/historical/markets` | 52,529 markets, latest occurrence 2026-11-04. `/markets` returns 0 for it now. `KXNHLANYGOAL` returned 0 markets. **Current goal-prop availability unverified.** |
| `KXNHLSOG` | **Does not exist** | `/series/KXNHLSOG`, `KXNHLSHOTS` and `KXNHLPLAYERSOG` return 404, and no NHL shots series is in the sports series list. |
| `KXNHLSAVE` (goalie saves) | Exists | Backup-goalie saves props settle scalar when the goalie does not play. |
| `KXNHLGAME`, `KXNHLSPREAD` (strikes 1.5–7.5), `KXNHLTOTAL` | Exist | See `research/nhl/cos050_cos051_nhl_inputs_2026-12-22.md` for spread structure, OT/SO settlement and fee table. |

No NHL markets were open on Dec 23–25 (holiday break). `KXNHLGAME` for Dec 26–29 is open.

Liquidity from the historical `KXNHLPTS` 2026-27 markets (Sep 29 to Nov 3): median volume 357 contracts, and 9.0% had zero volume. Median listing lead time was 14.9 h before start (p10 7.6 h).

Bid-ask width and quote staleness from 1-minute candles on props and alt lines were **not measured** in this pass. The only measured width is from Dec 22: favorite +1.5 spread width was 1¢ in 404 of 435 games.

### 2.2 DNP / scratch settlement (verified from the rules text and from settlements)

Contract terms `https://assets.kalshi.com/contract_terms/NHLPLAYERSTAT.pdf` (saved at `cos058_2026-12-23/kalshi/NHLPLAYERSTAT.txt`), which govern `KXNHLPTS`, `KXNHLGOAL`, `KXNHLAST` and `KXNHLSAVE`:

> "If <player> does not enter <NHL game> <time period>, including where <player> is withdrawn before the game or dresses but never takes the ice, the Contract will resolve to the **last fair price**, as determined by the Exchange in its sole discretion."

The market `rules_secondary` says the same: "If a player is active but never enters the game, the market resolves to a fair price before game start."

**So buying NO on a scratched player is NOT a lock and not a refund at cost. It settles at the pregame fair price.**

Empirical check: markets settled `result="scalar"` with a fractional `settlement_value_dollars`.
- `KXNHLPTS`: 19 of the 1,000 most recent settled markets (Dec 20–22).
- `KXNHLAST`: 17 of 1,000.
- Example scalar values: Malkin 1+ points 0.58, Michkov 1+ points 0.59, Stenberg 1+ points 0.61, Fiala 1+ points 0.45, Andersson 1+ points 0.34.
- All 10 checked players (Andersson, Stenberg, Fiala, Fantilli, Malkin, Michkov, Horvat, Zucker, Tippett, Gourde) are **absent from the NHL boxscore** for that game.

### 2.3 Goalie confirmation and scratch lag: not measured

The 1-minute candlestick lag study (confirmation time vs quote moves on `KXNHLGAME`, `KXNHLTOTAL`, `KXNHLSPREAD`, `KXNHLPTS`) was **not run** before this handoff. No lag number is claimed.

Inputs ready for it:
- Goalie event times: sidecar `goalie_status_changes[].detected_pt`, `goalie_flips[].detected_pt`, and DFO `NewsCreatedAt`.
- Existing candles: `research/nhl/cos050_cos051_2026-12-22/candles/` has 870 `KXNHLGAME` and 870 `KXNHLSPREAD` 1-minute files.
- Endpoint: `GET /trade-api/v2/series/<S>/markets/<ticker>/candlesticks?period_interval=1`.
- Caution: `/markets` returned HTTP 429 during this pass, while `/historical/markets` returned 200.

Candidate events with usable timestamps:
- Dec 17: four goalie flips detected at 11:57 AM PT (TBL Vasilevskiy→Hildeby, PIT Silovs→Murashov, CBJ Greaves→Talbot, DAL Oettinger→DeSmith).
- Dec 18: DET Tarasov→Gibson, late.
- Dec 22: BOS DiPietro→Swayman, late.

### 2.4 Reality check on 85–95% locks on 0.35–0.70 lines

- **Pregame goalie shock:** worth about 2–3 win-rate points and about 0 to +2 points on opponent skater props (§1.1). It cannot move a 0.50 line to 0.85.
- **Scratched player's own prop NO:** settles at fair price, so there is no lock (§2.2).
- **PP1 promotion or top-line scratch redistribution:** existing OOS effects are small (PP terms Brier −0.00093, CI crosses 0). Redistribution is unmeasured. Nothing supports a jump of more than a few points.
- Where a genuine 85–95% mispricing could exist, in principle only: a stale quote **after puck drop or after a result is known** (in-game), or cross-market inconsistency between `KXNHLGAME`, `KXNHLSPREAD` and `KXNHLTOTAL` when one updates and another lags. Neither was measured here. Both need live order-book timestamps, and the in-game case is not a pregame edge.

### 2.5 Zero-leakage evaluation protocol

- Require `t_shock_known_utc` < `t_quote_utc` < `t_puck_drop_utc`, with `t_quote_utc` = `t_shock_known_utc` + Δ for Δ ∈ {1, 5, 15, 30} min.
- `t_shock_known_utc` is the DFO `NewsCreatedAt` (Confirmed only), the ESPN injury `date`, or the sidecar `snapshot_pt` of the first snapshot showing the shock. Use the later of the source time and our observation time when they differ.
- `t_quote_utc` is the 1-minute candle `end_period_ts`. Use the **ask on the side bought**: YES ask = `yes_ask.close_dollars`; NO ask = 1 − `yes_bid.close_dollars`.
- Exclude scalar-settled markets from hit-rate scoring, or score them at their settlement value.
- Taker fee = ceil(0.07·p·(1−p)) per contract. At p = 0.50 that is $0.02, which is 4% of stake. At p = 0.35 or 0.65 it is $0.02. At p = 0.70 it is $0.02. Break-even = ask + fee.

## Files in `research/nhl/cos058_2026-12-23/`
`goalie_shock_study.{py,json}`, `goalie_shock_teamgames.pkl`, `parse_html_toi.py`, `html_toi_2026.pkl`, `htmlreports_toi_coverage.json`, `shiftcharts_coverage.json`, `derive_pp_toi.py`, `sidecar_timeline.{py,txt}`, `sched_dec17_22.json`, `raw/`, `kalshi/` (series list, market lists, contract-terms PDFs and text).
