# Team-history freshness: root cause, fix, check, test (Nov 10, 2026)

Grok Bot, done by hand with Shell/Python (no Codex, no supervisor launch). Paper only: no bets, orders or RFQs. Frozen lists, `data/real_bets`, app.py, the recorder and stall_watchdog were not touched. All times are PT unless marked UTC.

## Bottom line
- **Root cause:** every NBA game-line forecast reads a one-time file, `research/gamelines_rebuild_2026_11_04/history_snapshot.json`. Its history ends **Nov 4** for NBA, NHL and CBB. Nothing ever appended later finals. The only filter is `r['date'] < date`, which drops future games but can't tell when recent past games are missing. So every forecast after Nov 4 quietly used Nov 4 history. Code paths:
  - `models/gamelines_certified.py::probability()`, the serving adapter
  - the engine paper producers (engine rounds 19/20, reused by 26–34)
  - `research/model_zoo/panels.py`, `research/engine/*`, `research/codex_nov5_*`

  This was not a date-cutoff bug, a schedule-cache bug or a team-ID bug. The history was simply frozen. Team-ID aliases did cause one separate problem: round 27's strict parser rejected 116 contracts (WAS/WSH and LA names).
- **Player history (props) is not the same bug.** `models/v2/nba/predict_daily.py` re-scans the season's scoreboards and fetches missing boxes on every run. The Nov 7–8 box files were captured at 12:32 PM Nov 9, four minutes before the saved Nov 10 props file was generated (12:36 PM). The props file is stale on **availability** and **age** (about 26 h before tip), not on game history.
- **Fix shipped (a pure correctness fix, not a model promotion):** a point-in-time refresh plus a check that fails loudly, wired into the NBA serving adapter. NHL/CBB have no refresh source yet, so they now abstain once the snapshot is more than 3 days old.
- **Live picks:** unchanged. All 96 game-line cells in `research/gamelines_certified_buckets.json` are uncertified, so `probability()` returns None before it ever reads history. That was true before this change and still is.
- **Test result:** fresh history is about a wash against the stale history: Brier slightly better, log loss slightly worse. Both still lose clearly to the market midpoint. **Promote nothing.**

## What changed (commit hash in COACH_LOG entry)
- `models/history_freshness.py` (new):
  - `known_finals(as_of)` returns NBA finals whose completion was **recorded before as_of**. Primary evidence is the first completed ESPN scoreboard receipt in the append-only recorder (`data/snapshots.db`, `fetched_at`). The fallback is a box file in `data/raw/nba_box` or `data/raw/nba_v2/box` whose mtime is before as_of and at least 2 h after tip. That fallback is flagged as proxy evidence, and the box's points must match.
  - `refresh()` only appends; existing rows are never changed. Pace and efficiency come from the box, using the snapshot's own convention: team poss = FGA−OREB+TOV+0.44·FTA, poss = the mean of both teams, pace = poss per 48 minutes (OT-normalized), eff = 100·pts/poss. This reproduces all 84 recent snapshot rows that have boxes, within 0.011. If no box was captured before as_of, the row is appended with null pace/eff (rest and schedule only) and flagged.
  - `audit()` / `require_fresh()` compare, per team, the last included game date with the latest known final before as_of. They raise `StaleHistoryError` when a team is missing a known final.
  - The CLI exits with code 2 and prints `STALE: ...` when history is stale.
- `models/gamelines_certified.py::probability()`: NBA now uses `fresh_nba_history(now, date)`. A stale result is printed to stderr and the adapter abstains (None). NHL/CBB abstain when the snapshot is more than `STALE_SNAPSHOT_DAYS=3` days old. `forecast()` and `forecast_game()` are unchanged.
- `tests/test_history_freshness.py`: 10 tests. They cover:
  - as-of cutoff on recorder receipts
  - append-only behaviour and alias/physical dedupe
  - a loud failure on a missing final
  - same-day and future finals excluded
  - box rates reproduce the snapshot
  - adapter routing and abstention for both NBA and NHL

  The existing gamelines tests still pass: 837 total in that run.
- `research/grok_work/freshness_2026-11-10/evaluate.py` + `evaluation.json`: the comparison below.

## Check output right now (7:51 AM PT Nov 10)
- `python3 -m models.history_freshness --raw-snapshot` → **STALE, all 30 teams** (every team last=Nov 4 or Nov 2; up to 3 known finals missing each).
- `python3 -m models.history_freshness` → **FRESH**, 30 teams. It appended 33 finals from Nov 5–9 (the same 33 round 29 found). **8 of them, all the Nov 9 games, have no box rates yet** (no Nov 9 box cached), so they update rest and schedule but not pace/efficiency. They'll get rates once a box exists, for example after the props rebuild below fetches yesterday's boxes.

## Zero change where history was already complete
For the Oct 29, Oct 30, Oct 31, Nov 2 and Nov 4 freezes (9:15 PM UTC each), the refresh appended **0** rows. The history was byte-identical, and the audit found **0** stale teams. On the Nov 5 freeze it also appended 0, and all 116 Nov 5 sides were identical. So the change only acts where history was actually missing.

## Leakage-safe comparison on identical settled legs
- **Population:** round 27's fixed `offered_rows.json`, i.e. Kalshi NBA game-total sides with a captured midpoint and an ESPN final. That is **870 sides (435 contracts), 15 games, 3 dates** (Nov 5, 6, 9), with a pseudo-freeze at 21:15 UTC (1:15 PM PT).
- **Arms:**
  - Old arm: the snapshot history before the target date. It reproduces round 27's incumbent raw to 1.1e-16.
  - Fresh arm: the same, plus finals recorded before that freeze.
  - Both use the same fit, covariance and calibrators, and are compared as raw probabilities.
- **Caveats:**
  - This is a retrospective check, not a prospective one. Nov 9 outcomes were already seen in earlier rounds.
  - 15 games is small, and the sides within a game are strongly correlated.
  - Nov 7–8 finals enter the Nov 9 arm only through box-file mtimes (12:03 PM–12:32 PM Nov 9, before the 1:15 PM freeze).

Lower is better. Game-weighted and row-weighted results are identical here.

| Population | Arm | Log loss | Brier |
|---|---|---:|---:|
| All 870 sides / 15 games | Old (stale) | 0.406138 | 0.129444 |
| | Fresh | 0.406223 | 0.128921 |
| | Market midpoint | **0.387647** | **0.121086** |
| Changed games only: 754 sides / 13 games (Nov 6, 9) | Old | 0.405478 | 0.129443 |
| | Fresh | 0.405576 | 0.128840 |
| | Market | 0.388751 | 0.121469 |
| Nov 5 (116 / 2 games, history already complete) | Old = Fresh | 0.410430 | 0.129452 |
| | Market | 0.380475 | 0.118601 |
| Nov 6 (406 / 7 games; 2 finals appended, 4 stale teams fixed) | Old | 0.409052 | 0.129334 |
| | Fresh | 0.409518 | 0.129539 |
| | Market | 0.346430 | 0.102891 |
| Nov 9 (348 / 6 games; 25 finals appended, 30 stale teams fixed) | Old | 0.401309 | 0.129570 |
| | Fresh | 0.400977 | 0.128023 |
| | Market | 0.438124 | 0.143143 |

- Largest single probability change: **9.45 pts**. 13 of 15 games changed. The two unchanged games are the Nov 5 games.
- **Selected legs.** The rule is unchanged from round 27: raw ≥ 85% and raw − side ask ≥ 3 pts. It is a diagnostic, not an admission rule.
  - Old: **31/32 hits (96.9%)** vs mean p **91.0%** (market mid 83.8%), 8 games.
  - Fresh: **16/17 hits (94.1%)** vs mean p **89.9%** (market mid 82.9%), 5 games.

  Both look underconfident on this tiny, winning-heavy, two-date sample. Neither difference means anything statistically.
- **Read:** fresh history is the correct input, but on this sample it gives no accuracy gain. Brier is −0.0005, log loss is +0.0001, and it is worse on Nov 6 but better on Nov 9. The market beats both overall. This agrees with round 32 (Brier lower, log loss slightly worse, market better). **No promotion into picks.** The fix ships only as a correctness fix and guard, with zero effect on dates whose history was complete and, today, zero effect on live picks.

## 11 AM rebuild (fresh inputs)
- **Game lines (team history):** run `python3 -m models.history_freshness` first. It must print `FRESH` (exit code 0); exit code 2 means stop. Any game-line forecast should get history from `models.history_freshness.fresh_nba_history(as_of, '2026-11-10')`, not straight from the snapshot. The adapter now does this automatically. Research producers that read `history_snapshot.json` directly (engine paper producers, model_zoo) are **not** patched; they're frozen research artifacts.
- **Props (player availability), what the Dabble16, paper trial and Kalshi retry need:** rebuild the Nov 10 file with fresh injuries and rosters:
  ```
  cd /workspace/master-betting
  cp -p data/predictions/nba_2026-11-10.json data/predictions/nba_2026-11-10.saved_20261109T1236PT.json   # many sealed registrations hash this file; keep the original bytes
  python3 models/v2/nba/predict_daily.py --date 2026-11-10
  ```
  I already saved a byte-identical copy (sha256 eb21a1fc…) at `research/grok_work/freshness_2026-11-10/nba_2026-11-10.saved_20261109T1236PT.json`. I did **not** run the rebuild myself, because it overwrites a file that frozen prospective tests reference. That decision belongs to the routine or Blaine.

  Caveats for that command:
  1. It must run **before 4:00 PM PT**. It uses the UTC date, and after 4 PM PT it refuses `--date 2026-11-10` as historical.
  2. It caches injuries and rosters **per UTC day** (`data/raw/nba_v2/injuries/2026-11-10.json`, `rosters/2026-11-10/`). Neither exists yet, so the first run fetches fresh data. A second run later the same day silently reuses the first run's injuries. For a truly fresh re-run, rename (don't delete) those cache entries first. This is a separate staleness risk I did not fix: `predict_daily.py` has someone else's uncommitted edits, so I left it alone.
  3. It refuses to run once any Nov 10 game is final. The first tip is 4:30 PM PT (00:30 UTC), so the morning is safe.
  4. It also fetches Nov 9 boxes, which gives the 8 Nov 9 rows in the team-history refresh their pace/efficiency.
- Availability changes for the routines: see [AVAILABILITY_NOV10.md](AVAILABILITY_NOV10.md). There are 11 new Outs, 7 downgrades and 1 unresolved (Goodwin).

## Not done / open
- NHL and CBB history are just as stale (snapshot ends Nov 4). I added only an abstain guard, not a refresh. Next would be the NHL play-by-play and CBB features sources.
- Box-file mtime is a proxy for capture time. Rewrites would only push it later (conservative), but it isn't a signed receipt.
- There is no prospective result yet. The real test is grading Nov 10 and later dates with the fresh arm frozen before tip.
