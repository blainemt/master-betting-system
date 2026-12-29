# Data Guardian freshness pass: Sat Dec 26 2026 ~9:05–9:10 PM PT (Dec 26 wrap-up / Dec 27 pre-slate)

Generated: **Sat Dec 26 2026 ~9:10 PM PT**. Previous FRESHNESS.md: Dec 26 ~6:40 AM PT (commit d5c69c451). This file went about 14.5 h without an update, so the 3 h cadence was missed.

## Executive summary

- **:8787 is DOWN.** At 9:05 and 9:09 PM PT the port returned **HTTP 426**, not 200. No `app.py` process is running. Port 8787 is held by `/home/box/.ade/bin/ade serve` (pid 1748985, started 8:26 PM PT), and repeated `app.py` launches failed with `Address already in use`. Since Issues' 6:42 AM PT NI=0 fix there were **13 HTTP-check SIGTERMs**, and OOM kills are still occurring (latest observed 9:07 PM PT).
- **App scheduling has stalled.** The last completed bulk tick was **7:13 AM PT**; the last completed pregame tick was **8:34 PM PT**. The ops watchdog alert is active.
- **Dec 26 finals:** 17 of 21 games are final in master.db: NBA 7/8, NFL 2/2, NHL 8/11. All 17 scores match game_lines.db and ESPN. The other four (MEM@LAC, VAN@CGY, UTA@LA, VGK@SJ) are still in progress. Live capture covers all 21 games and is current; master.db's live scores for those four stopped updating around 8:18 PM PT.
- **NHL goalie pre-tip logger passed its first real slate:** 11/11 Dec 26 games, **22/22 goalies Confirmed** before puck drop. 1,669 Dec 26 rows, 0 errors today.
- **Dec 27 events are loaded**, matching ESPN: NFL 9/9 (first kickoff 10:00 AM PT), NBA 12/12 (12:30 PM PT), NHL 7/7 (12:00 PM PT). CBB has 4/4 scheduled games (first 11:00 AM PT) but no CBB lines. NFL forecasts for Dec 27 and Dec 28 exist after the morning NFL inputs gate was restored. **NBA and NHL Dec 27 forecast files do not exist yet.**
- **Dec 28:** master.db has only NFL NYG@DET, with game lines but no prop quotes. ESPN's 4 NBA and 7 NHL games are absent from master.db. Unlinked Kalshi ladder snapshots do contain 5,134 NYG@DET prop rows from 4:54 PM PT.
- **pick_log grading improved but is incomplete.** Dec 25: **5,784/6,109 graded** (morning: 0). Dec 24 HOU@PHI: **441/592** (morning: 429). Dec 26: 4,397/12,390 graded. `meta.last_iteration` still reads 2026-12-25.

## Method

- Timestamps are internal DB/JSON/log timestamps converted to Pacific (PST = UTC-8). File mtimes are supporting evidence only.
- Live DBs, including `master.db`, `snapshots.db`, `nhl_goalie_pretip.sqlite3`, `game_lines.db` and `lineups.db`, were opened with `mode=ro` so WAL writes are visible. On `snapshots.db` only bounded queries were used (id windows and indexed per-event lookups). No `count(*)` on `line_snapshot`, and no copy, repair, vacuum or integrity check. Nothing was written to any shared DB or parquet. No process was started, stopped or restarted. No recursive scan of `data/` or `*.db`.
- Plain-fetch probes (no Firecrawl): ESPN public scoreboards for Dec 26–28.

## Source table

| Source | Newest timestamp (PT) | Status | Notes |
|---|---|---|---|
| :8787 app | **HTTP 426** at 9:09 PM; no `app.py` process | **DOWN** | `ade serve` pid 1748985 owns :8787 since 8:26 PM; 8 `Address already in use` errors in app.log; ensure-running loop still logs rc=0 |
| :8787 restarts since 6:42 AM | latest **8:31 PM** | **UNSTABLE** | 13 SIGTERMs after failed HTTP checks: 9:06, 9:50, 10:18 AM, 1:30, 2:55, 7:15, 7:27, 7:33, 7:48, 7:55, 8:07, 8:13, 8:31 PM |
| OOM | latest **9:07 PM** (python3) | **RECURRING** | python3 killed at 8:58, 8:59, 9:05 and 9:07 PM; CoS ledger also recorded 10:19–10:20 AM OOM kills. dmesg retains only recent entries |
| Disk / RAM | **9:09 PM** | **RAM unstable; disk below 30 GB** | / 25% used (97 GB free); /workspace 86% used (18 GB free). RAM 4.5 GiB available at 9:09 PM, 2.7 GiB at 9:05 PM, 857 MiB at 8:49 PM; no swap. Active snapshot: `data/master.db.box-store-snap-f999ccf69417d26d` (19G); earlier also `data/snapshots.db.box-store-snap-9b8d38f946b00f65` (6.8G), no longer listed at 9:09 PM |
| App scheduler: bulk tick | last completed **7:13 AM** | **STALLED** | tick error `database is locked` at 1:34 PM; latest bulk heartbeat started 8:14 PM and never completed |
| App scheduler: pregame loop | last completed **8:34 PM** | **STALLED** | watchdog active: no completed scheduler tick for 2,050 s at 9:08 PM |
| Recorder / ops watchdog | recorder **9:05 PM**; watchdog **9:08 PM** | **OK, news stale** | recorder pid 1586669 started 7:14 PM; recorder-news heartbeat has been in "news detector" since 7:31 PM with 0 completed ticks |
| NBA injury scheduler | heartbeat **9:06 PM**; **7/7** Dec 26 runs done | **UP** | pid 411785; runs started on time from 8:45 AM to 6:15 PM and wrote 7 prediction outputs; 6 Dec 27 runs queued, 11:15 AM–4:45 PM; 7 transient schedule-fetch errors since 6:40 AM, last 7:21 PM |
| Live-game capture | **9:05 PM** | **OK** | supervisor 901955 and capture_ingame.py 901957 running; 21/21 games (NBA 8, NFL 2, NHL 11), 3,591 rows, 17 finals, 4 live; 0 bad JSON, 0 duplicate ids, 4 summary failures; longest gap within a game 301 s |
| NBA events (master.db) | Dec 26 **7/8 final**; Dec 27 **12/12** | **live scores stale** | updated 8:17 PM; Dec 28 (4 on ESPN) not loaded |
| NFL events (master.db) | Dec 26 **2/2 final**; Dec 27 **9/9**; Dec 28 **1/1** | **OK** | updated 8:14 PM; CIN 41–23 IND; WSH 17–10 MIN |
| NHL events (master.db) | Dec 26 **8/11 final**; Dec 27 **7/7** | **live scores stale** | updated 8:18 PM; Dec 28 (7 on ESPN) not loaded |
| master.db quotes: NFL Dec 27 | Kalshi/DK **8:15 PM**; direct books **7:43 PM** | **mostly ready, aging** | Kalshi, DK, Bovada, Dabble, Underdog 9/9; Pinnacle 8/9 (missing JAX@DAL); FanDuel 2/9 |
| master.db quotes: NBA Dec 27 | Kalshi/DK **8:17 PM**; direct books **7:19 PM** | **partial** | Kalshi and DK 12/12; Underdog 5/12, Dabble 4/12, FanDuel 2/12; Bovada and Pinnacle 0/12 |
| master.db quotes: NHL Dec 27 | Kalshi/DK **8:18 PM**; FanDuel **6:43 PM**; Bovada **6:39 PM** | **partial** | Kalshi, DK, Bovada, FanDuel 7/7; Dabble, Underdog and Pinnacle 0/7 |
| master.db quotes: Dec 28 | NFL Kalshi/DK **8:15 PM** | **missing props and events** | NYG@DET has only ML, spread and total quotes from DK and Kalshi; no NBA or NHL events |
| direct_feed_state | DK/FD/Pinnacle/Dabble **7:43 PM**; Bovada 7:35 PM; Underdog 7:19 PM | **stale** | all enabled, 0 failures, no last_error, but no successful update for over 80 min |
| snapshots.db kalshi_ladder_snapshot | NBA **7:29 PM**; NHL **6:56 PM**; NFL **4:54 PM** | **covered by ticker; mapping gap** | including rows with blank event_id, Dec 27 covers NBA 12/12, NFL 9/9, NHL 7/7. Newest rows are stored with blank event_id and start_utc; linked-only lookups show NBA 0/12, NFL 9/9 (3:39 PM), NHL 7/7 (1:29 PM) |
| snapshots.db kalshi_offer_capture | NHL **9:05 PM**; NBA 7:29 PM; NFL 4:54 PM | **partial** | NHL still capturing; NBA and NFL last offers are earlier |
| snapshots.db line_snapshot | ESPN odds **9:06 PM**; Kalshi Dec 27 **4:57 PM** | **partial** | ESPN odds and Kalshi linked lines cover all 28 Dec 27 games; no linked sportsbook line snapshots yet for Dec 27. Dec 26: all 21 games had all 7 sources |
| snapshots.db injury_snapshot | NBA official PDF **7:30 PM**; NHL ESPN **6:59 PM**; NFL official and ESPN **4:58 PM** | **OK for tonight** | refresh tomorrow before tips; NFL inactives still ahead |
| snapshots.db lineup_snapshot | NBA RotoWire **7:30 PM**; NHL RotoWire **6:46 PM** | **partial** | Dec 26 NBA 5/8; POR@WSH, IND@UTAH and NO@BKN never got RotoWire lineups. NHL RotoWire 11/11. No Dec 27 lineups yet |
| snapshots.db snapshot_run | latest runs **9:07 PM** | **minor errors** | today 3,796 ok, 94 errors; **1 Kalshi HTTP 429** at 6:19 PM (NHL), followed by 2 Kalshi ladder backoff errors at 6:23 PM; backoff expired 6:25 PM and later Kalshi runs succeeded. DraftKings recorder source still `blocked source` (64 errors) |
| Pregame freezes (master.db) | Dec 26 T-6h, T-2h, T-60m | **OK** | all 21 Dec 26 games have all three slots; no Dec 27 freezes yet |
| Forecasts | `nfl_2026-12-27.json` **10:35 AM**; `nfl_2026-12-28.json` **10:37 AM** (file times) | **NBA/NHL Dec 27 missing** | NFL gate aborted at 10:24 AM and passed at 10:33/10:35 AM. Yesterday's NBA and NHL next-day forecasts were written at 7:33 PM; `meta.last_data_update` is still Dec 25 7:33 PM |
| pick_log grading | newest graded_at **6:20 PM**; Dec 25 **5,784/6,109**; HOU@PHI **441/592** | **partial** | Dec 25 remaining 325: 321 Dabble, 2 Kalshi, 2 Underdog. HOU@PHI remaining 151 all Dabble. Dec 26: NBA 3,602/7,329, NFL 468/1,138, NHL 327/3,923 |
| NHL goalie pre-tip logger | tick **9:05 PM**, errors 0; Dec 26 **1,669 rows, 11/11 games** | **OK** | pid 412053; 22/22 final pre-tip goalies Confirmed, last capture under 1 min before each start; 143 ticks today, all errors 0; 0 duplicates, 0 post-start rows. Dec 27: 1,043 rows, 7/7 games, goalies listed but unconfirmed. Dec 28: 7 rows, 7/7 |
| NHL dfo_lines (data/lineups.db) | snapshot_day **Dec 26**, captured **6:18–6:20 PM** | **LATE** | 1,318 rows, 32 teams; previous two days captured around 2:20 PM. Today's capture was after 8 of 11 NHL games had started. rw_proj_minutes Dec 26 6:20 PM (130 rows) |
| Results: data/game_lines.db | lines fetched **9:05 PM** | **Dec 18 hole persists** | Dec 26 results: NBA 7/8, NFL 2/2, NHL 8/11, all matching master.db. Dec 18: NBA 0/12, NHL 1/8, CBB 8/41. Dec 27 lines: NFL 9/9, NBA 12/12, NHL 7/7 |
| NCAAB results (data/cbb/games.parquet) | written **5:57 PM** | **OK** | Dec 18 41/41, Dec 21 64/65, Dec 22 87/87, Dec 23 10/10; no duplicates Dec 17–28; Dec 27 has 4 scheduled games, Dec 28 has 36 |
| CBB game-line capture | log **9:04 PM** | **running; no Dec 27 lines** | pid 414184; 7 of last 20 cycles had ESPN errors, mainly timeouts. Neither CBB DB nor game_lines.db has lines for the 4 Dec 27 games, all of which involve a non-major opponent. General capture_game_lines pid 414185 running, log 9:05 PM, 6 of last 20 cycles with errors |
| CBB daily collect loop | log **5:57 PM** (file time); 0 errors | **OK** | pid 2533437; CFB daily collect loop pid 3112788 also running |
| Dabble 1Q capture | last success **8:54 PM** | **UP** | pid 444192, started 11:02 AM; 8,888 pregame rows, 0 bad; Dec 26 NBA 7/8, no POR@WSH; already has 5 Dec 27 NBA games |
| grader_scheduler | started Dec 25 | **UP** | pid 1283607; research grader queue only, not pick_log |
| kalshi_refresh_loop | log **9:08 PM** | **UP, 0 quotes recently** | pid 1257212; last refresh with quotes 6:17 PM (320 quotes); recent refreshes report 0 quotes and 0 errors |
| chalk_capture | `snap_2026-12-26.jsonl.gz` last fetch **8:18 PM** (20,616 rows, 0 bad); settled.jsonl 57,502 rows, 0 bad, last settle **6:20 AM** | **OK** | NBA 7,892, NHL 12,403, NFL 321; covers all 21 Dec 26 games |
| leg-selection period ingest | written **5:49 AM**; latest game Dec 25 7:30 PM | **OK, daily** | 81,598 snapshots; 0 unmatched events; Dec 26 games not yet ingested |
| freshness_local.jsonl (opencode_cron) | last entry **5:30 PM** (`ok: true`, stale []) | **OK, scheduled** | pid 263371; 11:00 AM, 2:30 PM and 5:30 PM ok; 8:00 AM flagged live_game_capture before the first game. Next run Dec 27 8:00 AM |
| Paid matchup feeds (5) | **9:25 AM** | **OK** | 25 CSVs, 9,484 rows; normalized output verified. See below |
| Odds API | oa_log **11:42 AM** | **active** | 2 NBA line calls today; 4,943,821 credits remaining at that call |
| pm.db / odds_hist.db | Oct 21 (previous report) | historical archives | file times unchanged since Dec 15 |

## Paid matchup feeds (CoS-100)

Raw append-only snapshots: `data/_guardian_paid_feeds/<source>/2026-12-26/`. All 25 files match `manifest_2026-12-26.json` on row count, byte count and SHA-256.

| Feed | Captured (PT) | CSV files | Rows | Status |
|---|---|---:|---:|---|
| Cleaning the Glass | Dec 26 9:25 AM | 8 | 964 | **OK** |
| Basketball Index | Dec 26 9:25 AM | 3 | 1,515 | **OK** |
| KenPom | Dec 26 9:25 AM | 6 | 2,190 | **OK** |
| Evolving-Hockey | Dec 26 9:25 AM | 3 | 1,591 | **OK** |
| PFF | Dec 26 9:25 AM | 5 | 3,224 | **OK** |
| **Total** | | **25** | **9,484** | **OK** |

Matchup Engineer's normalized output in `research/matchup_features/cos100_paid_feeds/normalized/2026-12-26/` has 25 parquets and 9,484 rows, all with `as_of_date` 2026-12-26, plus player (3,634 rows) and team (519 rows) crosswalks. Its run report completed at 9:31 AM PT with no validation errors. Offline research only.

## Open issues

1. **:8787 is down and its port is occupied by `ade serve`.** Escalate to Issues and Grok Bot before Sunday's 10:00 AM PT NFL kickoff. OOM kills and HTTP-timeout restarts continued after the 6:42 AM NI=0 fix; heavy local compute should move to cloud compute.
2. **App bulk ticks have not completed since 7:13 AM PT**, and pregame ticks stopped at 8:34 PM PT. Direct feeds last succeeded at 7:43 PM PT.
3. **Dec 27 NBA and NHL forecast files are missing.** NBA injury refreshes are queued starting 11:15 AM PT, but the usual previous-evening forecasts have not been generated. Owner: Issues or the sport specialists.
4. **Dec 27 quote coverage is incomplete** for NBA and NHL sportsbooks, and Pinnacle has no Dec 27 NBA or NHL quotes in master.db.
5. **Dec 28:** master.db lacks NBA and NHL events and all Dec 28 prop quotes. Kalshi prop ladders for NYG@DET exist only as unlinked snapshot rows.
6. **Kalshi ladder snapshots are storing newer rows with blank event_id and start_utc**, affecting all Dec 27 and Dec 28 games in the recent window.
7. **pick_log grading is mostly caught up for Dec 25 but not fully cleared:** 325 Dec 25 rows and 151 HOU@PHI rows remain, almost all Dabble.
8. **dfo_lines was captured at 6:18 PM PT**, after most of today's NHL games started. The independent goalie logger covered pre-tip goalies.
9. **RotoWire lineups never arrived for Dec 26 POR@WSH, IND@UTAH and NO@BKN.** Dabble 1Q also missed POR@WSH.
10. **game_lines.db Dec 18 finals hole** is still there (NBA 0/12, NHL 1/8, CBB 8/41). data/cbb/games.parquet has all 41 CBB finals for Dec 18.
11. Minor: the recorder's DraftKings snapshot source is still `blocked source`; the app logged `sasser_nfl` ValueError again at 6:18 PM PT.

No shared file was modified. No backfill or ingest was run this pass.
