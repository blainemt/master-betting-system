# CoS-058 — NBA Shock & Lag Lock Specs (paper research, verified Dec 23 2026)

Author: NBA Specialist. Written Dec 23 2026, morning PT. Paper only: no bets, no DB access, no edits to git-tracked source, nothing pushed.
Every path, field, timestamp and count below was read from files on disk or from public read-only Kalshi GETs on Dec 23 2026.
Analysis scripts and cached Kalshi candlesticks are in `/workspace/cos058_analysis/` (outside the repo, not committed).
All times are PT unless marked ET. Kalshi API timestamps end in Z (UTC); they are converted to PT here.

## 0. Bottom line
- **Shocks are captured pre-tip, but late.** On Dec 17, 18, 21 and 22 the logger saw **21 same-day official-report flips from Q/D/P to OUT**, all before tip, at 35.4 to 97.8 minutes to tip. It saw them a median **7.0 min after the PDF's own ET stamp** (range 2.5 to 9.6). It also saw **22 bench-to-starter changes** (19 of those players actually started).
- **No stale 0.35–0.70 lock showed up.** On star scratches, Kalshi teammate asks in the 0.35–0.70 band repriced within **about 1–3 minutes of the official PDF stamp**. Our logger first recorded the OUT **2.5–5 min after that stamp**, so the market had already moved by the time we saw the news. Examples: Sarr 10+ PTS went from 0.53 to 0.61–0.62 within 4 min of the AD OUT stamp; Rollins 15+ PTS went from 0.54 to 0.58–0.64 within 5 min of the Herro/LeVert OUT stamp.
- **Post-shock prices never reached 85–95%.** After a shock, teammate asks that started in the band topped out around **0.63–0.65** (Sarr 10+ PTS 0.63, George 15+ PTS 0.64) or 0.78 (Coulibaly 5+ PTS, Rollins 4+ AST). The largest upward repricing of an in-band teammate leg was **+10c to +11c** (AD OUT) and **+6c to +8c** (Herro/LeVert OUT). So even with zero lag, these shocks moved 0.35–0.70 lines into the 60s–70s, not into 85%+.
- **Role-player scratches barely moved teammate ladders.** Holiday, Castro, Larrea, Lawal, J. Walker, Battle, Carter, Scheierman, Essengue, Adams, Post, Kennard, Watson, Gillespie, McConnell, Poeltl and Melton: the median change in teammate in-band asks was 0 to +1c.
- **Season box scores show real role bumps, but they rarely reach 85%.** A bench player promoted to starter when a regular starter is absent plays about +8.8 minutes. Backup-guard promotions hit **2+ AST 82.3%** (n=141). Backup-center promotions hit **4+ REB 82.1%** (n=28), or 91.3% when the backup averaged 12+ minutes before (n=23). Other starters gain only about +1 minute.

## 1. Deliverable 1 — Matchup Engineer: late scratch / lineup / minutes-redistribution shock pockets

### 1.1 Verified data paths and timestamp fields
Root: `/workspace/master-betting/research/nba_specialist/forward_logger/`. Logs exist for **2026-12-17, 12-18, 12-21 and 12-22**. Dec 16 has only graded files; Dec 19 and Dec 20 have only `graded_games.jsonl` (no pregame capture). `logs/` is gitignored.

| Source | Path | Timestamp fields (verified) | Notes |
|---|---|---|---|
| Official NBA injury report PDF | rows in `logs/<date>/injuries.jsonl` with `source="nba_official_pdf"`; cached PDFs in `forward_logger/cache/injury_pdf/Injury-Report_YYYY-MM-DD_HH_MMAM/PM.pdf` (80 files, Dec 16–22) | `source_stamp` = PDF release time **with ET offset** (e.g. `2026-12-22T17:30:00-05:00`); `captured_at_pt` = logger time; `minutes_to_tip`; `checkpoint` | URL pattern `https://ak-static.cms.nba.com/referee/injury/Injury-Report_<date>_<hh>_<mm><AM/PM>.pdf`. Observed same-day stamps run about every 15 min (e.g. Dec 22: 17:30, 17:45, 18:00, 18:15, 18:30, 18:45 ET …) with some 30-min gaps. Statuses seen: OUT, DOUBTFUL, QUESTIONABLE, PROBABLE, AVAILABLE |
| NBA.com inactive list / daily lineups | `injuries.jsonl` `source="nba_com_inactive"`; `lineups.jsonl` `nba_*` fields | `source_stamp` (inactive list, e.g. `2026-12-18T18:03:00`, naive ET); `nba_source_ts` (naive ET) | The inactive list shows up early. AD was listed inactive at 15:05 PT Dec 18 (stamp 18:03 ET), the same capture as the official OUT |
| ESPN injuries | `injuries.jsonl` `source="espn"`; snapshots `data/raw/nba_v2/injuries/<date>[_THHMM].json` (keys `timestamp` (Z), `injuries[].injuries[].{status,date,athlete}`) | `source_stamp` is the ESPN item `date` in **UTC Z** | **Trap:** ESPN lagged the official report. AD stayed "DTD" on ESPN (stamp 22:55Z = 14:55 PT) at the 15:05 and 15:15 captures, and only showed OUT at 15:32. The model's `nba_2026-12-18_1515.json` (generated 15:15 PT) still had AD as "Day-To-Day"; only `_1545` had "Out" |
| RotoWire | `injuries.jsonl` `source="rotowire"`; `lineups.jsonl` `rw_is_starter`, `rw_lineup_status` | `source_stamp` is null | Expected lineups. RotoWire moved AD to OUT at 15:15, 10 min after the official report |
| Lineups log | `logs/<date>/lineups.jsonl` | `captured_at_pt`, `minutes_to_tip`, `checkpoint`, `starter_status` (confirmed/expected/bench), `starter_source`, `is_starter`, `nba_lineup_status`, `nba_roster_status` (Active/Inactive), `nba_source_ts` | **Trap:** when `starter_source="rotowire"`, `nba_is_starter` can be false for actual starters: Maxey Dec 17 15:15, `is_starter=true` but `nba_is_starter=false`. Use `is_starter` + `starter_status`. Confirmed lineups first appeared 5.5 to 88.3 min before tip (e.g. Dec 18: 8.0–27.5) |
| Graded | `graded_injuries.jsonl` (`played`, `box_min`, `is_latest_pretip`), `graded_lineups.jsonl` (`actual_starter`), `graded_ladder.jsonl` (`result`, `actual`, `kalshi_result`, last pre-tip snapshot), `graded_games.jsonl` | post-game only | Labels only; never features |
| Box archive | `forward_logger/data/hist_box.jsonl` (438 games, 2026-10-20..12-22); `floor_screen/box_attempts.jsonl` (437 games, same span, adds `FGA,FGM,FTA,FTM,TPA,TPM,PF,TO`); `forward_logger/data/box/<eid>.json` (55 files) | game `date`, `tip` | Positions: ESPN rosters `data/raw/nba_v2/rosters/<date>/<teamid>.json` (`position.abbreviation` G/F/C) |
| Model forecasts | `data/predictions/nba_<date>[_HHMM].json` (timestamped copies exist for Dec 18, 21, 22) | `generated`, `injuries_asof` (Z); per player `injury_status`, `injury_source_file`, `forecast_built_at` | `nba_<date>.json` is **overwritten** during the day. Use the `_HHMM` copies or `pred_file`/`pred_generated` on ladder rows |

### 1.2 Zero-leakage join keys and rules
- Keys: `date` + `event_id` (ESPN) / `game` (e.g. `NY@WSH`) + `team` + `player_norm` (injuries/lineups) or `player` + `athlete_id` (ladder/graded). Kalshi `ticker` = `<series>-<event>-<TEAMPLAYER>-<thr>`.
- Shock time: `t_shock` = official `source_stamp` converted to PT (PDF), or `nba_source_ts` treated as ET (lineups). `captured_at_pt` is only when **we** saw it.
- Order rule: `t_shock <= market_quote_time < tip_pt`. Keep only rows with `post_tip_capture=false`.
- Features must come from captures or source stamps **at or before** the decision time. Box outcomes and `actual_starter` are labels only.
- Leakage traps:
  1. `opp_vacated_min` / `vacated_min` in `data/nba_factors/player_features.pkl` are **CLOSE_KNOWN** (verified in `research/nba_specialist/2026-12-22_cos050_cos051_nba_inputs.md`). Do not use them for open-time claims.
  2. ESPN status flips late (AD example above). ESPN "DTD" after an official OUT is not evidence the player will play.
  3. Stale predictions: `pred_generated` on ladder rows can be hours old. Dec 17 12:47 rows used a forecast generated Dec 16 07:36 PT.
  4. `data/predictions/nba_<date>.json` holds the **last** build of the day. On Dec 18 that is the 15:45 PT build, which already knew AD was Out. Joining it to earlier quotes leaks.
  5. Bench/expected flips in `lineups.jsonl` can be source artifacts. IND Oubre and B. Smith flipped at 15:15 on Dec 17 and flipped back at 15:48. ORL A. Black flipped to starter (expected) at 15:15 on Dec 18 and back to bench at 16:20. Require `starter_status="confirmed"` or `nba_roster_status="Inactive"` on the displaced starter.
  6. Prior-evening rows: Dec 17 logs include Dec 16 20:44/20:50 captures (minutes_to_tip about 1150–1275). Filter to same-day captures when counting same-day shocks.

### 1.3 Shocks actually captured pre-tip, Dec 17–22 (same-day captures)
**Official PDF Q/D/P → OUT: 21** (Dec 17: 5, Dec 18: 10, Dec 21: 3, Dec 22: 3). Minutes to tip at our capture: 35.4 to 97.8.

| Date | Team | Player (pos) | From | PDF stamp (PT) | Our capture (PT) | Min to tip |
|---|---|---|---|---|---|---|
| 12-17 | PHI | Jabari Walker (F) | Q | 14:15 | 14:22:09 | 97.8 |
| 12-17 | POR | Jrue Holiday (G) | D | 14:30 | 14:38:54 | 81.1 |
| 12-17 | DAL | Sergio Larrea / Tobi Lawal (F) | D / Q | 14:45 | 14:53:38 | 66.4 |
| 12-17 | ATL | Rafael Castro (F) | D | 16:15 | 16:22:16 | 97.7 |
| 12-18 | TOR | Jamison Battle (F) | Q | 14:30 | 14:34:29 | 85.5 |
| 12-18 | WSH | **Anthony Davis (F)** | Q | 15:00 | 15:05:08 | 54.9 |
| 12-18 | ORL | Wendell Carter Jr. (C) | Q | 15:30 | 15:32:30 | 57.5 |
| 12-18 | BOS | Baylor Scheierman (G) | Q | 15:30 | 15:32:30 | 57.5 |
| 12-18 | CHI / HOU / PHX | Noa Essengue (F) / Steven Adams (C) / Luke Kennard (G) | Q | 15:45 | 15:52:00 | 68.0 |
| 12-18 | MIL | **Tyler Herro (G)**, Caris LeVert (G) | Q | 16:00 | 16:05:15 | 54.7 |
| 12-18 | MEM | Quinten Post (C) | D | 16:15 | 16:20:04 | 39.9 |
| 12-21 | CLE | Peyton Watson (G) | Q | 15:15 | 15:24:33 | 35.4 |
| 12-21 | PHX | Collin Gillespie (G) | D | 15:45 | 15:54:32 | 65.5 |
| 12-21 | IND | T.J. McConnell (G) | Q | 18:15 | 18:20:24 | 39.6 |
| 12-22 | TOR | **Jakob Poeltl (C)** | Q | 14:45 | 14:50:27 | 69.5 |
| 12-22 | DAL / GS | Tobi Lawal (F) / De'Anthony Melton (G) | Q | 18:30 | 18:39:13 | 50.8 |

**Official PDF Q/D → AVAILABLE: 19** (e.g. Curry, Doncic, Luka Q→available 16:20 Dec 18; Boozer and Stewart 16:46 Dec 21).
**Bench → starter: 22** lineup changes (12 already `confirmed` at detection, 10 `expected`); 19 of the 22 actually started. Starter → bench: 23.
Notable confirmed promotions, with capture time, minutes to tip and box line:
- WSH: AD out, **Will Riley** moved bench→starter (expected) at 15:05, 54.9 min to tip. Riley started: 28 min, 10 PTS. No Kalshi legs.
- TOR: **Jamal Shead** confirmed starter at 15:52, 8.0 min to tip. 31 min, 8 AST. No Kalshi legs.
- UTAH: **Jaxson Hayes (C)** confirmed at 16:05, 24.7 min to tip, replacing Nurkic. 18 min, 5 REB.
- ORL: **Vucevic (C)** confirmed at 16:20, 9.9 min to tip (Dec 18): 33 min, 11 REB. Confirmed again Dec 21 at 15:36, 23.6 min to tip: 26 min, 7 REB. No Kalshi legs either day.
- MIL: **Burries** expected starter at 16:20, 39.9 min to tip, with Herro and LeVert out. 38 min, 16 PTS, 8 REB, 4 AST. No Kalshi legs.
- SAC: **Achiuwa** confirmed at 16:38, 21.1 min to tip. 37 min, 21 PTS, 11 REB.
- DEN: **Brazile** confirmed at 17:37, 22.8 min to tip. 30 min, 11 PTS, 9 REB.
- MEM: **Kris Murray** confirmed at 16:46, 13.2 min to tip. 28 min, 7 REB, 6 AST.
- **Kalshi coverage gap:** 10 of the 22 bench-to-starter changes were for players with no Kalshi legs at all (B. Smith, Riley, Shead, Collier, Vucevic ×2, D. Smith, Burries, Dieng, Kolek).

### 1.4 Shock pockets: season evidence (box_attempts.jsonl, 2026-10-20..12-22, 394 regular-starter absences)
Definitions: a "regular starter" started in at least 60% of the team's prior ≤10 games (at least 5 prior games). "Absent" means 0 minutes or not in the box. "Promoted" means a player who started fewer than half of his prior games with that starter, and starts today. Baselines are the same player's means in prior games with the absent starter playing. These are descriptive, not out-of-sample.

| Pocket | n player-games | Minutes (vs base) | Hit rates (vs own base) |
|---|---|---|---|
| Any bench→starter promotion | 555 | 28.3 (19.5) | PTS 10+ 0.577 (0.339); REB 6+ 0.366 (0.174); AST 4+ 0.283 (0.144) |
| Backup G promoted for absent G | 141 | 29.7 (21.1) | **AST 2+ 0.823 (0.591)**; AST 4+ 0.489 (0.275); AST 6+ 0.284 (0.090); PTS 10+ 0.681 (0.420) |
| Backup C promoted for absent C | 28 | 26.2 (16.9) | **REB 4+ 0.821 (0.571)**; REB 6+ 0.643 (0.386); REB 8+ 0.464 (0.268); PTS 10+ 0.429 (0.339) |
| Backup C promoted, prior avg ≥12 min | 23 | — | **REB 4+ 0.913**; REB 6+ 0.739 |
| Backup C/F promoted for absent C/F | 183 | 27.3 (18.2) | REB 4+ 0.738 (0.500); REB 6+ 0.530 (0.235); PTS 10+ 0.503 (0.298) |
| Other starters when a regular starter is absent | 1331 | 30.8 (29.8) | PTS 15+ 0.557 (0.494); 3PM 2+ 0.494 (0.465) |
| Other starting G when a starting G is absent | 240 | 32.1 (30.7) | AST 6+ 0.396 (0.278); PTS 15+ 0.613 (0.539) |
| Bench players who stay on the bench | 1688 | 17.1 (14.8) | PTS 10+ 0.283 (0.216) |

Reading for 85–95% locks: only the lowest strikes get near 85% (G promotion AST 2+: 82%; rotation-C promotion REB 4+: 91%, n=23). Those low strikes usually price above 0.70. Dec 17–22 examples of promoted players' own asks before → at detection:
- Brazile: PTS 10+ YES 0.35→0.36 (hit); REB 6+ YES 0.58→0.59 (hit).
- Achiuwa: PTS 10+ 0.46→0.50 (hit); REB 6+ 0.49→0.55 (hit).
- Hayes: REB 4+ 0.68→0.67 (hit); REB 6+ 0.38→0.43 (miss).
- K. Williams: AST 2+ 0.48→0.51 (hit).
- Jackson: PTS 10+ 0.35→0.42 (miss; played 3 min).

The market barely moved on these promotions, but the hit rates don't support 85%+ either, except possibly low-strike REB for rotation backup centers. That needs a forward test.
Inverse pocket (Q→available): 19 cases. Returning players mostly played normal minutes: Brown 25, Curry 34, Doncic 37, Pritchard 31. The exceptions were short outings: McConnell 16, Furphy 10, Naji Marshall 12, Tre Johnson 13. Nothing on disk labels minutes restrictions, so a "returning on restriction → NO legs" pocket is **not testable** from current files.

## 2. Deliverable 2 — Strategy Lab: stale Kalshi ladder and repricing-lag windows

### 2.1 Quote schema and cadence
- `logs/<date>/ladder.jsonl`: one row per Kalshi strike × side × capture. **Unchanged legs are skipped** (`runs.jsonl` `ladder_unchanged_skipped`), so carry the last row forward. `captured_at_pt` is when those values were first seen.
- Fields (verified): `ticker, event_ticker, series, market, threshold, player, team, side, ask, bid, yes_ask, yes_bid, no_ask, no_bid, last_price, volume, open_interest, market_status, price_band, is_mid_40_60, is_alt_70_95, ladder_key, raw_model_p, model_p, cal_p, pred_file, pred_generated, proj_min, own_status, is_starter, starter_status, qdtd_mates, p_if_mate_out, p_mix, captured_at_pt, minutes_to_tip, checkpoint, snap_slot, tip_pt`.
- `volume` and `open_interest` are **null on every row**, so depth is not logged. Every row has `market_status="active"`.
- Series: KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT. Rows: 6,542 / 21,750 / 15,826 / 5,350 for Dec 17 / 18 / 21 / 22.
- Cadence: median gap between consecutive captures per game is 13.8–15.6 min (range 5.7–23.6; Dec 17 includes an overnight gap). That is far coarser than the 1–3 min repricing seen below.

### 2.2 Public Kalshi read-only history (checked Dec 23 2026)
- `GET https://api.elections.kalshi.com/trade-api/v2/series/<SERIES>/markets/<ticker>/candlesticks?start_ts&end_ts&period_interval=1` → **HTTP 200**. Returns per-minute `yes_bid`/`yes_ask` OHLC (`close_dollars`), `volume_fp`, `open_interest_fp`. Candles appear only for minutes with activity, so carry forward. Works for settled Dec 17–22 markets. I pulled 924 team tickers for 9 team-games.
- `GET /trade-api/v2/markets/trades?ticker=<ticker>&limit=1000` → **HTTP 200**, trade-level `created_time` (Z), `yes_price_dollars`, `count_fp`, `taker_side`.
- Rate limit: HTTP 429 at about 8 requests/s. At 0.7 s spacing, retries succeeded.
- `/historical/trades` returned 0 trades for the test ticker; `/historical/markets/<t>/candlesticks` returned 404. The live endpoints above are enough.
- `/markets/<ticker>` gives rules. `rules_secondary`: "If a player is inactive, or active but never takes the court, the market settles to a fair price." This matches `kalshi_result` "scalar"/DNP in graded files.

### 2.3 Lag protocol
- `t_shock`: official PDF `source_stamp` (ET→PT) for OUT flips; NBA.com `nba_source_ts` (ET) for confirmed lineup changes.
- `t_quote`: first Kalshi candle after `t_shock` whose side ask is still within +2c of the pre-shock ask (`a0`, last candle before `t_shock`), with spread ≤6c and ask in 0.35–0.70.
- `t_reprice`: first candle after `t_shock` where the side ask has moved ≥10c from `a0`, or the spread blows out (liquidity pulled).
- Post-shock reference: median side ask over [`t_shock`+15, `t_shock`+30] min.
- Side asks: YES = `yes_ask`; NO ask = 1 − `yes_bid`.

### 2.4 Observed repricing (minute candles; OUT shocks on teams with candle pulls)
| Shock (t_shock PT) | Our capture | Teammate in-band legs at t_shock | Legs with post-shock reference ≥ +5c / ≥ +10c | Timing |
|---|---|---|---|---|
| WSH **A. Davis OUT**, 15:00 Dec 18 | 15:05:08 | 43 | 12 / 5 | Sarr 10+ PTS YES: 0.53 at 15:00, 0.51 at 15:01 (3,962 contracts traded), 0.58 at 15:03, 0.61 at 15:04, 0.62 at 15:05, about 0.63 after. George 15+ PTS 0.54→0.64; Coulibaly 4+ REB 0.45→0.56; Sarr 6+ REB 0.55→0.65 (miss, 5 REB). Stale window (ask ≤ a0+2c) lasted **0–2 min** |
| MIL **Herro + LeVert OUT**, 16:00 Dec 18 | 16:05:15 | 26 / 38 | Rollins 15+ PTS +6c, 4+ AST +8c, 6+ AST +7c | Rollins 15+ PTS YES: 0.54 at 16:00, 0.58 at 16:01 (5,208 contracts), 0.60 at 16:03, 0.64 at 16:05, about 0.60 after (hit, 19 PTS). Move began **+1 min** |
| TOR Poeltl OUT, 14:45 Dec 22 | 14:50:27 | 67 | 0 / 0 | Candle reference: no in-band leg ≥ +5c. Ladder snapshots: Murray-Boyles REB 6+ YES 0.63→0.69 at 14:50, 0.71–0.72 later (+8–9c, started at 0.63, in band); REB 8+ 0.38→0.45 |
| POR Holiday OUT, 14:30 Dec 17 | 14:38:54 | 61 | 0 / 0 | flat |
| ORL W. Carter OUT, 15:30 Dec 18 | 15:32:30 | 59 | 0 / 0 | flat. Bitadze 3PM asks showing 0.43–0.80 had bids of 0.01–0.06: **phantom asks on empty books**, not stale value |
| IND McConnell OUT, 18:15 Dec 21 | 18:20:24 | 50 | 0 / 0 | flat |
| GS Melton OUT, 18:30 Dec 22 | 18:39:13 | 42 | 0 / 0 | flat |

Ladder-snapshot view (all 21 OUT shocks and 22 promotions, before-shock vs last pre-tip): in-band teammate legs moved ≥10c only for AD/Riley (Sarr 10+ PTS 0.49→0.61), Herro/LeVert/Burries (Herro's own DNP legs; Ware 10+ PTS NO 0.35→0.22), ORL Black/Carter (Black 15+ PTS 0.55→0.45), and MEM Murray (Boozer legs, where spreads were 16–38c wide at 16:34).

Outcomes of the in-band legs that repriced up ≥10c after AD OUT: Sarr 10+ PTS hit (18), George 15+ PTS hit (18), Coulibaly 4+ REB hit (4), Coulibaly 5+ PTS hit (6), Sarr 6+ REB missed (5). That is 4 of 5, a tiny sample.

**Scratched players' own markets:** after the OUT, YES asks on DNP players drifted **up** while bids stayed put, i.e. the spread widened. AD 25+ PTS YES: 0.40 at 15:00 → 0.55 at 15:04 → 0.61 at 15:05, bid 0.40. AD legs last appeared in `ladder.jsonl` at 15:15. Herro 20+ PTS YES: 0.60 → 0.67–0.79 by 16:02–16:05, bid about 0.61. Herro legs last appeared at 16:20. Do not read a DNP player's YES ask as a probability; settlement is a fair-price scalar.

### 2.5 Market structure, fees, logging upgrades
- Where repricing happens: star scratches (AD; Herro + LeVert) moved secondary teammates' mid strikes within 1–3 min of the PDF stamp. Role-player scratches produced no measurable teammate moves. Bench→starter promotions moved the promoted player's own asks by 0–6c.
- Taker fee 0.07·P·(1−P): 1.59c at 0.35, 1.75c at 0.50, 1.68c at 0.40/0.60, 1.47c at 0.70. A +10c stale edge would clear the fee, but the observed post-shock asks were 0.56–0.78, not 0.85+.
- Liquidity: candlestick `volume_fp` shows bursts right at the shock (3,962 contracts on Sarr 10+ at 15:01; 5,208 on Rollins 15+ at 16:01). Thin alt strikes show asks far above bids (Bitadze, Boozer). Always require spread ≤5–6c.
- Detection latency is the binding constraint. Our logger trails the PDF stamp by a median 7.0 min, and the market reprices in about 1–3 min. Any lag capture needs:
  1. Event-driven polling of the official PDF index every 1–2 min from T-100 to tip, logging the PDF stamp and our fetch time separately.
  2. Kalshi candlesticks (1-min) or orderbook pulls for the affected team's ladders at shock +0 to +10 min, plus `volume`/depth (currently null).
  3. NBA.com inactive list and confirmed lineups polled every 1–2 min from T-60.
- Honest assessment: in the Dec 17–22 sample, the stale window after confirmed shocks was about 0–2 minutes and was **already closed before our logger saw the shock**. Post-shock teammate prices stayed well below 85%. Treat "85%+ lock at 0.35–0.70 after a shock" as **unsupported by current data**. The testable candidates are low-strike legs of promoted backups (e.g. rotation backup C REB 4+), which need forward logging.

## 3. Gaps
- No pregame logs for Dec 19–20; Dec 16 has graded files only. Four logged slates, 28 games.
- Minute candles were pulled for 9 team-games covering 8 of the 21 OUT shocks. The other OUT shocks were checked on 15-min ladder snapshots only, and none showed a ≥10c teammate move.
- Positions come from ESPN rosters (G/F/C only).
- Minutes restrictions are not labeled anywhere on disk.
