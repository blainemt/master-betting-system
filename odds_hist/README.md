# Historical prop lines

Runtime puller uses Python 3 stdlib (`urllib`). Set `MB_DATA_DIR` to the shared
app data directory and `ODDS_API_KEY` in the environment. An explicit
`--key-file /workspace/master-betting/config.env` overrides only this key.
Keys are never written to raw caches, URLs in the ledger, logs, or reports.

```
MB_DATA_DIR=/workspace/master-betting/data python3 -m odds_hist pull --sport basketball_nba --season 2024-25 --markets player_points --sample-games 37 --max-spend 390 --floor 35
MB_DATA_DIR=/workspace/master-betting/data python3 -m odds_hist eval --sport basketball_nba --season 2024-25 --markets player_points
```

`--limit-games 1` preserves the sample grid while doing a one-game cost probe.
Subtract probe spend from the next invocation's cap. Caps are per invocation;
`--run-set NAME --set-cap 90000 --sport-cap 54000` adds persistent cumulative
limits across invocations/resumes. A file lock serializes workers sharing the
same data directory. Cached responses always win, even after the cap is reached.
Successful empty responses are cached too. A lost HTTP response reserves its
worst-case cost in the ledger and stops. HTTP errors including 401 stop without
retry. The ledger stores headers and a conservative cost: maximum of last-call
cost and nonnegative used-counter delta. Upgrades/reset counter drops never
subtract from spend. Unexpected/missing headers stop after caching the response.
Concurrent usage by unrelated clients can inflate a delta; costs are conservative.

Documented worst-case cost is 1/listing and 10/market/region/event. Guards reserve
this amount **before** each request; regions are fixed to `us`. The quota floor
is checked against predicted post-call remaining, a stricter guard than checking
only current remaining. The first response establishes remaining; there is no
paid probe just to discover quota. No client can guarantee billing if the server
changes its documented cost formula unexpectedly.

Default sampling uses K evenly spaced dates, one game/date; off-days reduce the
sample and cached upcoming-event IDs avoid some listing calls. For larger pulls,
`--schedule-dates` samples K slots over existing regular-season schedule games,
so it skips off-days and can select multiple games/date. This uses schedule
identity only, never results to choose games. The first available games on each
selected date are deterministic (early-start bias is possible). NBA Cup finals
are excluded by date in schedule sampling. Full unsampled mode scans every date
and pulls every listed game on it. All dates use America/New_York season-day
boundaries; API snapshots are UTC. Explicit `--start-date/--end-date` supports
additional seasons without guessing regular-season boundaries.

Re-run identical commands to resume. The cache key hashes endpoint and canonical
query including event, market set, and requested date. The JSON is the original
API response; snapshot timestamp is the API's actual returned timestamp. SQLite
parsing is idempotent and recovers after interrupted parsing without repaying.
Market sets are separate paid contracts; requesting a larger set does not reuse
a prior subset response (the requested cache identity is exact).

Offline eval uses the project's numpy/pandas/scipy/sklearn/model dependencies.
It reads NBA ESPN boxes from `raw/nba_v2/box` plus `raw/nba_box`, NFL weekly CSVs
and game schedule, NHL official boxes/stats/names. It refits selected production
families using frozen prior feature panels; operational future-trained model
weights and historical current-roster daily predictions are never used.
Read the report caveats before interpreting real pregame snapshots as final
closing prices, pooled contracts as independent bets, or reused seasons as blind
OOS evidence. Source: https://the-odds-api.com/liveapi/guides/v4/#get-historical-event-odds

The authorized allocation driver is:

```
MB_DATA_DIR=/workspace/master-betting/data nohup python3 -m odds_hist.batch > /workspace/master-betting/data/logs/odds_hist/batch.log 2>&1 < /dev/null
```

It runs one command per sport/season/market set. NBA gets 440 scheduled slots
per season with a 17,872-credit invocation ceiling (54,000 sport cap, including
the 384-credit pilot); NFL 195 slots/season with 6,000 each (18,000 sport cap);
NHL 105 slots/season, 2,250 each (9,000 cap, including 2026–27 through October 20).
The 90,000 total cap and 10,000 floor are also enforced. The 9,000 unallocated
reserve is not spent; unused season allocation is not automatically reassigned.
PRA is omitted to prioritize the four requested NBA markets within their shares.
Missing 404 snapshots reduce achieved game counts and are not backfilled using
outcomes. Logs and a machine-readable command manifest live in data/logs/odds_hist.
The batch's per-job start-ledger markers conservatively count later same-sport
jobs on a rerun; persistent sport/total guards remain authoritative. Raw caches
are replayed even when an allocation has been exhausted.

After pulls:

```
MB_DATA_DIR=/workspace/master-betting/data OPENBLAS_NUM_THREADS=2 python3 -m odds_hist eval --sport all --season all --markets all
```

This writes `iteration/odds_hist_report.md` and `.json`. `python3 -m
odds_hist.report --reuse-workers` only reformats existing per-sport diagnostics;
normal reporting recomputes the workers. Scientific dependencies are the same
as the repository's offline model tools, plus pytest to run tests.

The pilot manifest `iteration/odds_hist_pilot_events.json` records its exact raw
response paths. Reproduce that evaluation without inheriting later snapshots:

```
MB_DATA_DIR=/workspace/master-betting/data python3 -m odds_hist eval --sport basketball_nba --season 2024-25 --markets player_points --event-ids-file /workspace/master-betting/data/iteration/odds_hist_pilot_events.json
```

Forecasts refit both the selected family and any selected lab-correction recipe
on earlier data, discarding future-fitted coefficients. Global BH covers model
vs market, incremental lab/angle probes, and each probe vs market, including all
tested signs. Inference uses one modal strike/player/game/market and paired date
clusters. Current-family selection reused past seasons; these are retrospective
temporal OOS diagnostics, not new blind confirmations. Unsupported announcement-
time clues stay untestable; the existing frozen experiment guards, model files,
master.db, and teammate/vacated-minutes sources are not mutated.

Historical schedule gotchas found live: NFL 2023 early listings contained many
obsolete future event IDs, so NFL/NHL automatically refresh each selected day's
listing (the date cache prevents repeat charges on repeated slots). Use
`--refresh-listings` to force this for NBA too. A listing's estimated start can
differ from the start in the historical odds response. The puller retains the
raw response and, within budget, requests the earlier corrected snapshot; eval
excludes **all** quotes later than five minutes before their own recorded start.
`python3 -m odds_hist.repair --sport basketball_nba --max-spend 1200 --floor 10000
--run-set odds-hist-2026-10-21 --sport-cap 54000` repairs previously cached data
under the same cumulative guards. No unsafe quote is silently scored as pregame.
A one-time NFL 2023 backfill used only its unspent 4,137-credit season share.

## Early-line edge search

`odds_hist.edge_pull` freezes a deterministic sample of already-covered 2025+
events and thresholds in `logs/edge_search/manifest.json`; it never calls the
listing endpoint. The persistent `edge-search-2026-10-21` run-set has a 10,000
credit cap, a 10,000 remaining floor, and NFL/NHL/NBA sport caps of 4,000/2,000/
4,000. Each client seeds its first-request floor guard from the last ledger
balance. Repeat the same command to resume cached responses and ledger caps.
Empty T24 quotes try T18/T12 as bounded opening proxies; they are not verified
first listings. Fallback calls share the sport cap and can reduce game coverage.

```sh
MB_DATA_DIR=/workspace/master-betting/data nohup python3 -m odds_hist.edge_pull > /workspace/master-betting/data/logs/edge_search_pull.log 2>&1 < /dev/null &
MB_DATA_DIR=/workspace/master-betting/data OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 nohup python3 -m odds_hist.edge_search > /workspace/master-betting/data/logs/edge_search/evaluation.log 2>&1 < /dev/null &
```

Run evaluation after the pull finishes. It reuses production-family historical
refit caches and writes `iteration/edge_search.md/json`, copying those reports
to the checkout's `data/iteration`. Workers run separately to avoid legacy pickle
module-name collisions. `--reuse-workers` rebuilds the report without refitting.

Primary tests cover 2025 NFL and 2025–26 onward NBA/NHL games. Residual fits
keep the market-logit coefficient at one and learn a ridge-regularized offset
from prior closed contracts. A daily feature must predate the snapshot's UTC
date. NBA prior-game DNP-based vacated usage is buffered by two calendar days;
target-game absence membership is excluded. Fixed disagreement thresholds use
leave-one-book-out consensus at identical strikes; an additional differing-strike rule uses fixed line gaps and executable price
bounds, registered separately before inspecting that rule’s outcomes. It does
not convert strike differences into model-implied probability edges. Game-cluster bootstrap
CIs and global BH cover the declared primary endpoints. Read the report's
limitations before interpreting these retrospective paper-execution results.
