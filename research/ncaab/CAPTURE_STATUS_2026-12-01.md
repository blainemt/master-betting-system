# NCAAB Kalshi ask capture — status 2026-12-01 ~7:55 AM PT

## Loop check (7:49 AM PT)
- Collect loop pid 2974746 alive (up 7h56m). data/cbb last written 03:42 PT; next 4-hour pass due ~07:42–07:50 PT. On cadence. Confidence high.
- DK line capture pid 2974765 alive; cbb_game_lines.sqlite3 written 07:49 PT; game_lines 49,966 rows (21,292 at 02:54 PT). Healthy. Confidence high.

## New: raw pre-tip Kalshi capture is running (paper only)
- Codex Manager had not built the capture (research/ncaab/capture/ did not exist). Built a lean step-1 version myself: `research/ncaab/capture/capture_asks.py --once`.
- Public GET /markets only, no auth, trading paths asserted out, 200-request cap, writes only under research/ncaab/capture/.
- Scheduler: `research/ncaab/capture/run_loop.sh` (nohup, every 30 min, 15-min timeout per pass). Started ~07:55 PT. Not a protected process; independent of 2974746/2974765/recorder/live DBs.
- First pass run_id 2026-12-01T15:30 (UTC): 3,511 open markets, 7 series. Rows with a finite yes-ask in (0,1): GAME 313/328, SPREAD 811/820, TOTAL 960/961, 1H 174/174, 1H SPREAD 299/299, 1H TOTAL 299/299, TEAM TOTAL 625/630. Events: GAME 164, SPREAD 56, TOTAL 56, 1H 58, 1H spread/total 23, team total 21. 3,232 of the rows are Dec 1 events.
- So pre-tip asks for alt totals, alt spreads, 1H and team totals now accumulate every 30 minutes. This is what n_ask>0 tests need. Confidence high that capture works; settlement/game_id join not built yet.

## Known gaps (next)
1. Forecast custody step (official model p fsynced before quotes) not in this script. Model is frozen code with price-free inputs, so forecasts can be rebuilt from as-of data/cbb snapshots, but that is weaker custody than the design. Add forecast-first step next.
2. event_ticker -> ESPN game_id mapping and settlement join not built.
3. Volume field not returned under the old key (API now returns *_dollars price strings); liquidity flag uses spread only for now.
4. Prereg clock: coaching_pace alt-total look needs 14 Pacific dates and 200 games with pre-tip asks, so earliest look ~Dec 14–15 PT.


## Update ~10:05 AM PT (loop run)
- Loops: collect pid 2974746 alive (10h up); data/cbb last pass 07:55 PT, next due ~11:55 PT (4-hour cadence). DK line capture pid 2974765 alive; cbb_game_lines.sqlite3 written 09:50 PT. Healthy. Confidence high.
- Kalshi ask capture: 6 passes so far (15:30Z–17:30Z run_ids), ~3,500–3,580 rows per pass, all 7 series every pass. Healthy. Confidence high.
- **Gap 2 closed: event_ticker -> ESPN game_id map built.** `research/ncaab/capture/build_event_map.py` -> `event_game_map.json`. Uses team names from market titles (GAME/SPREAD/1H/TEAMTOTAL), score_kalshi.name_key plus 6 verified aliases (UAlbany, Champion Christian, Seattle U, Miami (FL), UT Martin, Southern). Exactly-one-match rule, reads no prices. Result: 170/170 captured event codes mapped, all same-date, 0 duplicate game_ids. Dec 1: 56/56 Kalshi events mapped (schedule has 66 games); 56 have full-game totals, 21 team totals, 23 1H totals. Confidence high on the map; re-run it before each scoring pass (new events appear daily, new names may need aliases — unmapped ones are listed, never guessed).
- Still open: forecast custody step (gap 1), settlement join using games.parquet finals (next), volume field (gap 3).

## Update ~11:58 AM PT (loop run)
- Loops alive: 2974746 (data/cbb pass due ~11:55 PT), 2974765 (DB written 11:49 PT), Kalshi capture 3680127 (passes through 19:00Z, ~3,450–3,500 rows each). Healthy. Confidence high.
- Event map re-run: 208/208 event codes mapped, no new aliases needed.
- New: `research/ncaab/capture/settle.py` -> `settled_last_pretip.parquet` (last pre-tip quote per ticker + outcome from ESPN finals; strict '>' vs .5 strikes; drops unresolved teams/non-finals and counts them). First run: 0 settled (no Dec 1 finals yet; 560 post-tip quotes correctly excluded). First real settled rows expected after tonight's games plus the next data/cbb pass. Outcome code untested on real finals until then — verify on first settled batch (confidence medium until checked).
## Update ~2:00 PM PT (loop run)
- Loops alive (2974746, 2974765, Kalshi capture 3680127; last pass 21:30Z, 3,871 rows). Event map 229/229.
- **Settlement verified on real finals.** First 2 finished Dec 1 games (Southern Indiana @ West Georgia 68-84; Champion Christian @ Southern 57-109): 176 contracts settled. Checked game, 1H, total, 1H total and spread ladders by hand against the scores: all correct. Too few to score (2 games). Confidence high on the settle logic.
- **Problem found: model forecasts were not refreshing.** data/cbb/current_predictions.parquet last written Nov 30 22:25 PT. The 4-hour collect loop only runs collect+prepare, not model.build_features/evaluate. So captured Dec 2+ markets had no model forecast at all.
- **Fix (forecast custody, gap 1):** `research/ncaab/capture/forecast_snapshot.py` runs the frozen model on copies of the price-free inputs in a scratch dir (data/cbb is not written), applies the frozen production calibrator, writes `forecasts/forecast_<UTC>.parquet` + a sha256 manifest line. Reads no Kalshi prices. First run 21:54Z: 164 games (Dec 1–3); reproduces current_predictions for all 64 overlapping Dec 1 games exactly (max diff 0.0). 143 of 229 captured events now have a timestamped pre-tip forecast. Scheduled with `forecast_loop.sh` (nohup, every 2 h, niced, ~1.5 min wall). Confidence high.
- Scoring rule going forward: use the latest forecast whose created_at precedes the quote's observed_at, and both precede tip.

## Update ~3:58 PM PT (loop run)
- Loops alive: collect 2974746 (data/cbb last pass 11:58 PT, next due ~15:58), DK line capture 2974765 (DB written 15:50 PT, game_lines 106,737 rows), Kalshi capture 3680127 (last pass 23:30Z, 4,597 rows, all 7 series). Healthy. Confidence high.
- **Problem found and fixed: forecast loop's first scheduled pass (started 14:03 PT) wrote no forecast and no log line**, then slept 2 h. Cause not identified (no stderr was kept). Manual run of forecast_snapshot.py worked (23:53Z, 164 games). Restarted forecast_loop.sh (new pid 78514, stdout/stderr also to forecast_loop.nohup); its first pass wrote forecast_20261201T235457Z (164 games, Dec 1–3). Manifest now 4 snapshots. Confidence high it's running now; recheck next loop that a ~01:55Z snapshot appears.
- Event map 245/245. Settled rows still only the 2 early Dec 1 games; tonight's finals land after the next data/cbb pass. No scoring yet (prereg look still ~Dec 14–15 PT).


## Update ~7:55 PM PT (loop run)
- Loops alive: collect 2974746 (data/cbb last pass 16:18 PT, next due ~20:18), DK line capture 2974765 (DB written 19:50 PT, game_lines 135,847 rows), Kalshi capture 3680127 (last pass 03:30Z, 3,409 rows, all 7 series). One slow pass (02:00Z run finished 02:24Z) pushed the 02:30Z slot out; no other gaps. Healthy. Confidence high.
- Forecast loop 78514 confirmed working after restart: scheduled snapshot forecast_20261202T020238Z (163 games, Dec 1–3). Next due ~04:02Z.
- No new scoring; settled set grows after tonight's finals land in the next data/cbb pass. Prereg look still ~Dec 14–15 PT.


## Update ~9:55 PM PT (loop run)
- Loops alive: collect 2974746 (data/cbb pass 20:34 PT), DK capture 2974765 (DB 21:50 PT), Kalshi capture 3680127 (last pass 05:30Z, 2,529 rows; passes now take 15–20 min as the market count grows, still inside the 30-min slot most of the time), forecast loop 78514 (snapshot 04:13Z). Healthy. Confidence high.
- Event map 273/274; 1 unmapped: 26DEC05SEASJSU (San Jose St. vs Seattle, Dec 5) not in the ESPN schedule yet. Not guessed; recheck next loop.
- **First real settled batch:** 2,875 contracts (last pre-tip quote) over 52 Dec 1 games. Hit rate vs mean yes-ask by series: GAME 0.447 vs 0.453, SPREAD 0.290 vs 0.333, TOTAL 0.482 vs 0.517, TEAM TOTAL 0.487 vs 0.558, 1H 0.333 vs 0.342, 1H SPREAD 0.174 vs 0.269, 1H TOTAL 0.457 vs 0.537 (figures as printed by settle.py).
- Read: buying YES at the ask lost in every series that night, worst on alt/ladder markets (1H spread, team total, 1H total). Expected direction given spread+vig on deep ladders. One night, contracts heavily correlated within a game (effective n ~52 games), so this is descriptive only. Confidence low on the size, medium that ladder YES-asks run rich. Not a model test; the preregistered model-vs-ask look stays at ~Dec 14–15 PT (no peeking).
- Follow-up queued: same table for the NO side (1 - yes bid) once a few more nights settle, to see if ladder NO is the cheap side.


## Loop check 2026-12-02 7:55 AM PT
- Collect loop (pid 2974746) and game-line capture (pid 2974765) alive; cbb_game_lines.sqlite3 written 07:42 PT; data/cbb closes refreshed 05:37 PT.
- Kalshi ask capture (run_loop.sh) healthy: last run 15:00Z added 2,570 quotes across all 7 series (GAME/SPREAD/TOTAL/1H/1H spread/1H total/team total). Forecast custody loop healthy (last snapshot 15:26Z, n=121).
- Event map 273/274 (unmapped 26DEC05SEASJSU, Seattle vs San Jose St., no schedule match yet). Settled batch now 3,266 contracts / 56 games, all Dec 1 PT (1 of 14 Pacific dates needed). No sealed look; prereg stays frozen.

## Auto loop check 3:49 PM PT
- Settled 3355 contracts / 59 games over 2 Pacific dates (need 14). Loops and capture healthy.
