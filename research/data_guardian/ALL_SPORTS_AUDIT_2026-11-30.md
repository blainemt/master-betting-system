# All-sports freshness audit (every sport except a redo of NCAAB)

Generated: **2026-11-30 10:42 PM Pacific (America/Los_Angeles)**. Read-only inspection of shared parquet/SQLite (connections opened `mode=ro`, `query_only=ON`). No writes to `data/master.db`, `data/snapshots.db`, `data/odds_hist.db`, `data/pm.db`, `data/game_lines.db`, `data/cbb`, the recorder, stall_watchdog, the :8787 app, or any Codex loop. NCAAB was just rebuilt by Codex Manager and was not redone here; running CBB jobs are noted only.

Safe live-tree writes this pass (copy-only, no overwrites of existing files): one missing NBA box and one new-asof CFB scoreboard. Details and hashes: `COPY_LOG.md`. Public fetches and refreshed nflverse files are under `data/_guardian_backfill/2026-11-30_allsports/` (not installed over live CSVs).

All times below are Pacific.

## Short status table

| Sport | Overall | Newest result | Boxes / week stats | Odds / closes | Kalshi / quotes | Next-7-day schedule in `master.db` | Injuries / lineups |
|---|---|---|---|---|---|---|---|
| NBA | **Fresh**, with one schedule caveat | Finals through tonight (NO 113 @ SAC 105). Lag on results: minutes. | Boxes now complete through tonight after SAC–NOP copy. | Live books + Kalshi seconds-to-minutes. | Kalshi ladders 10:33 PM (seconds). | **Only Tue Dec 1 (8 games).** ESPN has 29 more games Dec 2–7. | Dec 1 availability file 9:57 PM; lineups.db 7:23 PM; official NBA IR PDF used by Injury Watcher. |
| NFL | **Results fresh; player-week stats and `nfl_games.csv` stale; master schedule short** | MNF CAR 38 @ TB 20 Final (start 5:15 PM). | Week-stats CSV and `nfl_games.csv` last written Sun Nov 29 6:10 PM: missing SNF LV@CLE scores/stats and MNF TB–CAR. Fresh nflverse copies in the backfill folder have both. | Kalshi last 7:44 PM; books last ~5:08–5:09 PM (post-MNF idle, expected). | Same. Snapshot runs still writing 10:33 PM. | **Zero upcoming events in `master.db`.** ESPN / `nfl_games.csv` already list all 14 Week 13 games (Thu Dec 3 through Mon Dec 7). | Injury Watcher: official NFL.com report still Week 12 only (as of 9:57 PM). `nfl_v4` current injury dump Nov 29 6:13 PM. |
| NHL | **Fresh**, with the same schedule caveat | Finals through tonight (last start MTL 0 @ UTA 1 OT, 6:30 PM). All 6 Nov 30 boxes present. | All 105 finals since Nov 16 have NHL-API-id boxes (abbr map needed: LA→LAK, SJ→SJS, NJ→NJD, TB→TBL). | Live books + Kalshi seconds-to-minutes. | Kalshi ladders 10:33 PM (seconds). | **Only Tue Dec 1 (9 games).** ESPN has 41 more games Dec 2–7. | snapshots injury/lineup last 6:28 PM; availability file 9:57 PM covers Tue goalies (unconfirmed). |
| NCAAF / CFB | **Stale / gap** | Local `games.jsonl` frozen mid-slate Sat Nov 28 1:31 PM: only 13 of 53 Nov 28 games Final. ESPN now has 53/53 Final. No Nov 29–30 CFB games (confirmed empty). | No separate player-box tree in live use. Scoreboards in `data/raw/cfb/scoreboard` were mid-slate until a new-asof Final board was added tonight. | Closes in `games.jsonl` are the Nov 28 1:31 PM snapshot. No CFB in the live game-line loop. | No CFB league in `master.db` or `snapshots.db`. | Local file lists Dec 4–5 championships (10 games) and Dec 12 Army–Navy, but several opponents were still TBD at collect time. ESPN now names those fields. No CFB collect job is running. | No CFB injury/lineup file found. |
| NCAAB | **Rebuilt earlier tonight; not re-audited** | See Codex Manager commit `0e0f4245f` and `FRESHNESS.md`. Daily collect loop and CBB line-capture are running (heartbeats 10:11 PM / 10:37 PM). | — | — | CBB lines going to `data/raw/gap_capture/cbb_game_lines.sqlite3` (live, 10:37 PM). | Not rechecked. | See `research/availability/2026-12-01.md`. |
| MLB | **Off-season; expected stale** | 2 events in `master.db`, last World Series game Brewers 4 @ Rays 1, start Oct 28 5:00 PM, updated Oct 28 11:24 PM (lag 33d). | No current box path in use. | Quotes last Oct 28 8:03 PM (Kalshi) / 3:14 PM (DK). | Same. | None (season over). ESPN boards Nov 30–Dec 1: 0 events. | None current. |
| WNBA | **Not captured** | No WNBA tables, raw tree, or quotes found. ESPN boards Nov 30–Dec 1: 0 events (off-season). | Missing (not in pipeline). | Missing. | Missing. | Missing. | Missing. |
| Soccer | **Not captured** | No soccer tree or `master.db` league. ESPN MLS (`usa.1`) Nov 30: 0 events. Other competitions not checked. | Missing. | Missing. | Missing. | Missing. | Missing. |
| Tennis | **Not captured** | No tennis tree or `master.db` league. ESPN ATP board returned one future event (Next Gen ATP Finals, date 2026-12-08); status fields empty. | Missing. | Missing. | Missing. | Missing. | Missing. |

Confidence on the measured file/DB timestamps and ESPN counts: **high**. Confidence that the one-day `master.db` schedule horizon is intentional rather than a pull failure: **moderate** (see open items).

## Capture processes (read-only)

Checked at 10:41:50 PM PT. Nothing was restarted.

| Job | PID | State | Heartbeat (Pacific) | Notes |
|---|---|---|---|---|
| `python3 -m recorder.run --loop` | 526584 | Up ~32h | `data/logs/recorder.log` 10:41:34 PM (16s) | Do not touch. Kalshi + line snapshots staying fresh. |
| `scripts/kalshi_refresh_loop.sh` | 161940 | Up ~12d | `data/kalshi_refresh_loop.log` 10:40:16 PM | OK. |
| `scripts/capture_game_lines.py` → `gap_capture/game_lines.sqlite3` | 2353396 | Up ~9d, interval 300s | file mtime 10:40:34 PM | NBA/NFL/NHL only. |
| `research/ops/watchdog.py --loop` | 2353389 | Up ~9d | `ops_watchdog.log` 10:41:25 PM | OK. |
| `scripts/dabble_1q_capture.py --loop` | 2353394 | Up ~9d | log 7:09:38 PM (3h 32m) | Idle after the 1Q window; expected. |
| `research/stall_watchdog.sh` | 2353398 | Process up | log last Nov 9 12:31 PM | Left alone (standing rule). |
| CBB `research/cbb/daily_collect_loop.sh` | 2974746 | Up 31m | `cbb_daily_collect.log` 10:11:22 PM | Started after the NCAAB rebuild; not investigated further. |
| CBB `capture_game_lines.py --sports CBB` | 2974765 | Up 31m | `cbb_game_lines.sqlite3` 10:37:15 PM | Writing a separate DB. |
| `research/codex_buckwild_2026-11-17/forever2.sh` + watchdog | 1126770 / 1630040 | Up several days | left alone | |

No user crontab is installed. Freshness for NBA/NFL/NHL comes from the long-lived processes above.

Scheduler (`sched_log`, latest per job around this window): `pregame-tick` 10:38 PM; `tick` 10:32 PM; `oddsapi` 7:44 PM; `v2-predict` 7:25 PM; `data` 7:16 PM; `outside-models` 7:15 PM; `grade` 1:03 PM. Recurring errors left untouched: `early-spread-freeze-error` (ReadTimeout, last 8:20 PM; observations table itself last wrote 10:31 PM), `outside-models-error` (`sasser_nfl: ValueError`), `tick-error` (`'sqlite3.Row' object has no attribute 'get'`, many times tonight). The 7:16 PM `data` job recorded `'nfl': 'err HTTP Error 618: jwt:expired'` while nhl=5, nba=7 — possibly related to the NFL schedule not rolling into Week 13 in `master.db`. Not confirmed.

## NBA

- **Results:** `master.db` events: 275 finals, 8 scheduled (all Tue Dec 1). All 7 Nov 30 PT games are Final. Newest start: NO @ SAC, Nov 30 7:00 PM, 113–105, event `401910067`. Earlier FRESHNESS pass saw this game flip Final at 9:49:51 PM; `updated_at` is polled continuously (10:32 PM on this pass) so it is not a completion time.
- **Boxes:** `data/raw/nba_box` had 148 files; every completed game in the last 14 days was present except SAC–NOP. That box is now in the live tree (copied 10:41:29 PM). `data/raw/nba_v2/box` and `nba_v2/summary` last updated Nov 23 — older cache; live player boxes are `data/raw/nba_box`. `nba_v2/scoreboard/2026-11-30.json` is still a pregame snapshot (all 7 listed as Scheduled, 0–0); do not use it as results.
- **Odds / Kalshi:** `master.db` quotes max: Kalshi 10:32:15 PM (26s at query time), DraftKings 10:32:13 PM. Underdog / Dabble / FanDuel ~9:38 PM. Bovada 6:38 PM, Pinnacle 6:09 PM. Odds-API books (BetMGM, Caesars, etc.) last Nov 24 2:58 PM (6d). `snapshots.db` `line_snapshot` and `kalshi_ladder_snapshot` NBA max 10:33 PM (seconds). Direct-feed `last_success` for DK/FD/Pinnacle/Dabble/Underdog ~9:38 PM, 0 failures.
- **Schedule next 7 days:** `master.db` horizon is Dec 1 8:00 PM (MIN @ POR). ESPN scoreboards fetched tonight: Dec 1 **8**, Dec 2 **11**, Dec 3 **3**, Dec 4 **2**, Dec 5 **2**, Dec 6 **7**, Dec 7 **4** (37 games). 29 of those are not in `master.db`.
- **Injuries / lineups:** `research/availability/2026-12-01.md` written 9:57 PM (official NBA IR PDF stamped 12:00 AM ET Dec 1 / 9:00 PM PT Nov 30; Houston not yet submitted). `data/lineups.db` RotoWire NBA `rw_proj_minutes` and DFO lines last captured 7:23:36 PM (lag 3h 18m at 10:41). `snapshots.db` lineup_snapshot NBA last 5:05 PM; injury_snapshot / news_event last 6:28 PM. `master.db` `news_log` NBA injury last 10:32:03 PM. `data/raw/nba_v2/injuries/2026-12-01.json` mtime 7:25 PM.

## NFL

- **Results:** `master.db` has 73 events, all completed, through MNF. Newest: CAR 38 @ TB 20, start Nov 30 5:15 PM, event `401873094`. Also confirmed: SNF LV 16 @ CLE 13, start Nov 29 5:20 PM, event `401873086`, Final.
- **Player week stats:** live `data/raw/nfl_week_2026.csv` mtime **Nov 29 6:10:15 PM**, 12,102 rows, weeks 1–12. Week 12 has 763 rows and **11 of 16 games**. Missing game_ids: `2026_12_LV_CLE` and `2026_12_CAR_TB` (no TB/CAR/LV/CLE teams in that week). Older `data/raw/nfl_v4/stats_player_week_2026.csv` is still Oct 30 and should not be used.
- **`nfl_games.csv`:** same mtime Nov 29 6:10:16 PM. Week 13–18 schedule **is** present (14 Week 13 games starting Dec 3). But Week 12 scores for LV@CLE and CAR@TB are still blank in the live file.
- **Fresh public copies (backfill only, not installed):** `data/_guardian_backfill/2026-11-30_allsports/nfl/stats_player_week_2026.csv` (5,539,986 bytes, 12,445 rows, week 12 now 1,106 rows / **16 of 16 games** including `2026_12_CAR_TB` and `2026_12_LV_CLE`) and `.../nfl/games.csv` (LV 16 @ CLE 13, CAR 38 @ TB 20 filled). Live CSVs were not overwritten.
- **Odds / Kalshi:** Kalshi quotes last 7:44:31 PM (2h 48m at 10:32 query). DK/FD/Pinnacle/Dabble/Underdog/Bovada last ~5:08–5:09 PM. `snapshots.db` ladders / line_snapshot NFL last 5:12–5:13 PM. This matches a finished MNF slate, not a dead recorder (`snapshot_run` and `raw_blob` for NFL were still writing at 10:33 PM).
- **Schedule next 7 days:** `master.db` upcoming = **0**. ESPN Week 13 (fetched tonight): 14 scheduled games — KC @ LA Thu Dec 3 5:15 PM; 12 Sunday Dec 6 games (including HOU @ PIT 5:20 PM PT / Dec 7 1:20Z); DAL @ SEA Mon Dec 7 5:15 PM PT. Same 14 already listed in live `nfl_games.csv`. They have not been pulled into `events`.
- **Injuries:** Injury Watcher 9:57 PM: official NFL.com report still Week 12 only; Week 13 official reports not posted. `data/raw/nfl_v4/injuries_current_20261130T0213Z.json` mtime Nov 29 6:13 PM (before SNF/MNF finished). `news_log` NFL injury last 8:46 PM. `nfl_v4` weekly injuries/rosters/snaps last Oct 30.

## NHL

- **Results:** `master.db` 264 finals, 9 scheduled (all Tue Dec 1). All 6 Nov 30 games Final. Last start: MTL @ UTA, Nov 30 6:30 PM, 0–1 OT. Other Nov 30 finals: OTT 3 @ NSH 2, CAR 5 @ NYR 0, CBJ 5 @ PIT 3, PHI 2 @ TOR 3, CHI 3 @ WPG 2.
- **Boxes:** stored under NHL API ids (`2026020xxx.json`), not ESPN event ids, so a naive id join looks empty. After mapping LA/SJ/NJ/TB to LAK/SJS/NJD/TBL, **0 missing boxes for 105 finals since Nov 16**. Nov 29–30: eight boxes on disk (mtime 6:09 PM Nov 29 or 7:15 PM Nov 30, plus MTL@UTA copied 9:55 PM). Some files say `gameState=OFF` rather than `FINAL` but still have 40 player rows.
- **Odds / Kalshi:** Kalshi quotes 10:32:19 PM, DraftKings 10:32:17 PM, Bovada 9:05 PM. Dabble/Pinnacle/FanDuel ~6:06 PM, Underdog 5:38 PM. Odds-API books last Nov 3 (27d). `snapshots.db` NHL line_snapshot / kalshi ladders 10:33 PM (seconds).
- **Schedule next 7 days:** `master.db` horizon Dec 1 7:00 PM (9 games). ESPN: Dec 1 **9**, Dec 2 **3**, Dec 3 **12**, Dec 4 **4**, Dec 5 **12**, Dec 6 **6**, Dec 7 **4** (50 games). 41 of those are not in `master.db`.
- **Injuries / lineups:** `snapshots.db` injury_snapshot / lineup_snapshot / goalie_snapshot last 6:28 PM. `news_log` NHL injury last 6:32 PM. Availability file 9:57 PM covers Tuesday; Daily Faceoff confirmation fields were empty.

## NCAAF / CFB

- **Local tree:** `data/raw/cfb/games.jsonl` mtime **Nov 28 1:31:42 PM** (lag ~2d 9h). 3,802 games, 903 in season 2026, dates through Dec 12. No CFB collect process is running (unlike the new CBB loop).
- **Nov 28 slate (the gap):** 53 games in the local file, frozen mid-afternoon: 13 `post`/`completed`, 26 `in`, 14 `pre`. ESPN FBS scoreboard fetched tonight: **53/53 Final**. A new-asof copy of that Final board is in `data/raw/cfb/scoreboard/20261128_asof_20261201T064208990396Z.json` (the 1:26–1:28 PM mid-slate boards were not touched). `games.jsonl` itself was **not** merged or overwritten.
- **Nov 29–30:** 0 CFB games on ESPN and in the local file. Confirmed empty, not a hole. (Injury Watcher also reported no Monday NCAAF games.)
- **Upcoming:** local file already has Dec 4 (5), Dec 5 (5), Dec 12 (Army–Navy + a TBD). At collect time several Dec 4–5 opponents were TBD and some had no odds. ESPN tonight names the fields, including Texas @ Georgia, Indiana @ UCLA, Texas Tech @ Utah, Miami vs Wake Forest, and others listed in the backfill summaries. No daily job will refresh these before championship weekend.
- **Kalshi / master / snapshots:** no `cfb`/`ncaaf` league. `dabble_board.db` has 365 historic CFB rows but the whole DB is frozen Nov 14 11:07 AM (live Dabble quotes for other sports now live in `master.db`).
- **Injuries:** none found for CFB.

## NCAAB (pointer only)

Not redone. Codex Manager reported a verified rebuild earlier tonight (commit `0e0f4245f`): shared `data/cbb` now 1,645 finals through Dec 1 02:00Z, collect defaults rolled forward, daily collect + CBB line capture started. Both of those processes were still up at 10:41 PM. Earlier paper result (model worse than the ask) was re-scored on the clean data and still lost; that claim is Codex Manager's, not recomputed here.

## MLB, WNBA, soccer, tennis

- Searched `data/`, `data/raw/`, `master.db` leagues, and `snapshots.db` leagues. Live captured/modeled leagues in the DBs are **mlb, nba, nfl, nhl** only (plus the new CBB line-capture DB).
- MLB: two World Series events, last Oct 28. Off-season. ESPN 0 events Nov 30–Dec 1.
- WNBA: no pipeline. ESPN 0 events Nov 30–Dec 1 (off-season).
- Soccer: no pipeline. ESPN MLS (`usa.1`) Nov 30: 0 events. Other leagues (EPL, etc.) were not fetched; status of those competitions is **unknown**.
- Tennis: no pipeline. ESPN ATP board: one future listing (Next Gen ATP Finals, 2026-12-08), no usable status. Not modeled.

## Shared odds / archive files (not sport-specific gaps)

| Source | Newest (Pacific) | Status | Notes |
|---|---|---|---|
| Live game-line loop `data/raw/gap_capture/game_lines.sqlite3` | Fetches 10:40:34 PM; events through Dec 1 (NBA/NHL) / Nov 30 (NFL) | **OK** | The live path. |
| `data/game_lines.db` | Last fetch 3:48:41 PM | Archive, ~6.9h behind gap_capture | Known; not treated as an issue. Left untouched. |
| `data/early_season_spreads.sqlite` | Refresh 10:31:57 PM | **OK** | `early-spread-freeze-error` still logs ReadTimeouts; table contents are current. |
| `data/dabble_board.db` | Nov 14 11:07 AM | Frozen historical | Live Dabble quotes are in `master.db` (NBA 9:38 PM). |
| `odds_hist.db` | Ledger last Oct 21 | Frozen historical | File mtime Oct 28. Live history is `snapshots.db` / `master.db`. |
| `pm.db` (Polymarket) | Requests last Oct 21 | Frozen historical | Left untouched. |

## Fixes made this pass

1. **SAC–NOP NBA box** `401910067` fetched from ESPN summary, reduced to the live `{id, date, players}` shape, schema-checked against `401910066.json`, copied with `cp -n` into `data/raw/nba_box/401910067.json` at 10:41:29 PM. Final, NO 113 at SAC 105. Hash in `COPY_LOG.md`. Last 14-day NBA box gap is now closed.
2. **CFB Nov 28 Final scoreboard** fetched from ESPN (53/53 Final) into the backfill folder and copied as a **new** `asof` file under `data/raw/cfb/scoreboard/`. Mid-slate Nov 28 boards and `games.jsonl` were not overwritten. Compact game list: `data/_guardian_backfill/2026-11-30_allsports/cfb/nov28_finals.json`.
3. **Public backfill only (not installed over live files):** ESPN scoreboards for NBA/NHL/NFL/CFB Nov 28–Dec 7, NFL Week 13 board, nflverse `stats_player_week_2026.csv` (now includes LV–CLE and TB–CAR), nfldata `games.csv` (those two scores filled), plus spot-check WNBA/MLB/MLS/ATP boards. Receipts: `data/_guardian_backfill/2026-11-30_allsports/FETCH_RECEIPTS.json`.

## What remains, with a suggested owner

1. **Refresh live `data/raw/nfl_week_2026.csv` and `data/raw/nfl_games.csv` from the backfill copies** so SNF LV–CLE and MNF TB–CAR stats/scores are in the files the model actually reads. I did not overwrite the live CSVs. Suggested owner: **Data Guardian** (copy/replace with a verified hash check) or **Codex Manager** if a fetch script should be scheduled after MNF/SNF going forward.
2. **`master.db` schedule horizon is only the next day** for NBA and NHL, and has no Week 13 NFL events, even though ESPN and `nfl_games.csv` already list them. Investigate whether the recorder/`data` job is supposed to load only the next slate (possible design) or failed to roll forward — the 7:16 PM `data` job logged an NFL `jwt:expired` error. Do **not** restart the recorder to test this. Suggested owner: **Codex Manager** (read-only diagnosis) with **Data Guardian** to re-check events after the next successful `data`/`tick` cycle.
3. **Rebuild or merge CFB `games.jsonl` with the Final Nov 28 board**, roll any collect `--through` default forward, and add a daily CFB collect job (same class of fix as NCAAB). Also refresh Dec 4–5 championship opponents/odds before Friday. Suggested owner: **Codex Manager**. I will not rewrite `games.jsonl`.
4. **Week 13 official NFL injury reports** are not out yet. Injury & Lineup Watcher should pick them up when NFL.com posts them (usually later in the week). No action tonight.
5. **Optional / not blocking:** Odds-API books stale in `quotes` (NBA Nov 24, NHL Nov 3) — live path is the direct feeds. Recurring `tick-error` / `outside-models-error` / `early-spread-freeze-error` in `sched_log`. `dabble_1q` idle until the next 1Q window. WNBA/soccer/tennis have no capture pipeline; only add one if Blaine wants those markets.

No bets, no money movement, no external messages, no push. No live databases were written.
