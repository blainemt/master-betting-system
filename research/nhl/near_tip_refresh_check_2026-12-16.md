# NHL near-tip forecast refresh check — 2026-12-16 (PT)

Scope: read-only review of `models/v2/nhl/predict_daily.py` and what it imports, plus `data/predictions/nhl_2026-12-16.json`. No live DB was opened, :8787 was not touched, and the predictor was not run.

## What happened on Dec 16
- `data/predictions/nhl_2026-12-16.json` has `generated` = 2026-12-16T15:36:10Z, which is **7:36 AM PT**. It is the only write that day (file mtime 07:36:10 PT).
- Dec 16 starts (cached NHL schedule): NYR@PHI 4:30 PM PT, NYI@COL and VAN@ANA 6:00 PM PT, SJS@VGK 7:00 PM PT. So the forecasts were about 9–11.5 h old at puck drop.
- Why only once: the app's scheduler (`app.py` `tick()`) calls `run_v2_predictions()` only when `last_data_update` is more than 20 h old. There is no near-tip trigger. This job lives inside the protected :8787 app, so we should not change it or restart it.

## File contents
- Top-level fields: `generated`, `league`, `date`, `model_version` (`nhl-p0-cv-selected`), `players` (184), `notes`.
- `notes`: "Season roster candidates, not confirmed active lineup; probabilities conditional on positive TOI. ... v3 goalie prior defaults to .900 without a cached pregame confirmation."
- Player rows hold only SOG and points distributions. There are **no goalie, lineup, scratch or injury fields**.
- Every market row (368 of 368) has the flag `"vacated: snapshots missing/stale (>12h)"` and `vacated_adj` = 0.0. So no injury information reached the 7:36 AM run.

## 1. Does predict_daily.py touch live DBs or :8787?
- **It reads `data/snapshots.db`, read-only.** `prepare_daily('nhl', ...)` calls `models/lab/vacated.py:snapshot_status()`, which opens `recorder.storage.path()` = `data/snapshots.db` (or `MB_SNAPSHOT_DB`/`MB_DATA_DIR` if set; both are unset here) with `sqlite3.connect('file:...?mode=ro')` and runs `SELECT * FROM injury_snapshot`. It does this on every run.
- It does not write any DB. No reference to `master.db`, `odds_hist.db`, `pm.db` or :8787 appears in `predict_daily.py`, `core.py`, `fetch.py`, `v3_features.py`, `p0.py`, `v3_common.py`, `models/nhl.py`, `models/nhl_split_toi.py`, `models/harness.py` or `vacated.py`.
- **Consequence:** under our rules, the NHL Specialist cannot run `predict_daily.py` as-is because it reads a live DB. A run with `MB_SNAPSHOT_DB` pointed at a nonexistent path would skip the read (`if not filename.exists(): return empty`). That gives the same result as today's stale snapshot, which produced zero adjustment.

## 2. Would a T-90 / T-30 rerun pick up fresh goalies, injuries or lineups?
**No. The output would be essentially the 7:36 AM forecast again.**
- **Goalies:** the code always calls `state.make(..., goalie=None)`. Neither served artifact (SOG or points, `artifacts/p0/*.pkl`, v3_glm) lists `goalie_prior_sv` or `goalie_known` in its `cols`. The only goalie-related inputs are `team_sv`/`opp_sv`, which are trailing 20-game team save rates from past box scores. There is no DailyFaceoff or confirmed-starter input.
- **Lineups and scratches:** players come from the NHL season roster (`/v1/roster/{team}/{season}`), not the game-day lineup. Scratched or injured skaters stay in the file with probabilities conditional on playing.
- **Injuries:** the only injury input is the snapshots.db read above. It was stale on Dec 16, and there is no NHL vacated artifact in `models/lab/artifacts/`, so the adjustment is inactive anyway. The ESPN injuries API is not called.
- **Odds and lines:** none are used.
- **Write-once caches:** `fetch.get()` returns the cached file if it exists (`data/raw/nhl_v2/{espn,schedule,rosters}/..._<date>.json`). The Dec 16 ESPN scoreboard, schedule and rosters were all cached at 07:36 PT, so a same-day rerun reuses the morning copies. Only completed games before today are refreshed, and those don't change during the day.
- So the only thing that changes between a morning run and a near-tip rerun is the `generated` timestamp, plus any vacated change if snapshots.db were fresh and an NHL artifact existed.

## 3. Is the write safe for concurrent readers?
- **Not atomic.** The file is written with `path.write_text(json.dumps(...))`, which truncates the file in place. A reader (Bet Placer, fwpool, the app) can hit a partial JSON file.
- **Overwrites the canonical file, even after puck drop.** The BUG-044 guard `models/v2/nhl/started_guard.py` is tracked, but **it is not wired into `predict_daily.py`**. It exists only as the prepared patch `research/bugs/nhl_predict_started_guard_bug044.patch`. This is the bug behind the Dec 11 7:08 PM PT post-puck rewrite (canonical `generated` 2026-12-12T03:08Z), which Forward Tracker repaired by copying `_rerun` back.
- Reruns are otherwise deterministic (idempotent) given the same cached inputs.

## Verdict
A standalone near-tip rerun of `predict_daily.py` is **not clean and would not help**:
1. It reads live `snapshots.db`, which is off-limits for us.
2. It does not ingest confirmed goalies, lineups, scratches or ESPN injuries, and its same-day inputs are frozen by write-once caches. A rerun would not change any probability.
3. It overwrites the canonical file non-atomically, and the post-puck guard is not applied.

## What a useful near-tip refresh needs
- **Keep the canonical file alone.** Write a new sidecar instead, for example `research/nhl/near_tip/nhl_<date>_T90_<HHMM>.json` or `data/predictions/nhl_<date>_neartip_<HHMM>.json`, using a temp file plus `os.replace` so the write is atomic. Never write `data/predictions/nhl_<date>.json` from a near-tip job.
- **Don't call `predict_daily.py` directly.** Build the near-tip layer in `research/nhl/` from public, free sources, which we already pull for the pregame checks: DailyFaceoff starting goalies, the ESPN injuries API, and NHL api-web. Also apply the started check per game, using each game's own start time, not only the first game of the slate.
- **Late news has to act as a leg gate, not a model input.** The served SOG/points model has no confirmed-goalie feature and no scratch removal. So the near-tip product should be a per-leg status file: scratched or OUT players mean DROP their legs; an unconfirmed goalie, a backup start or a late goalie change means flag or demote the affected legs. Goalie-based adjustments would need a model change, tested out of sample before promotion (the NS-2 goalie terms did not clear zero).
- **Optional, needs the owner of the source:** wiring `started_guard` into `predict_daily.py` and making its write atomic are source changes outside `research/nhl/`. Hand them to Issues or the code owner. Do not edit them ourselves.
- **Scheduling:** a near-tip job should be its own routine keyed to each game's start time (T-90 and T-30), not the app's 20 h data-update cycle.
