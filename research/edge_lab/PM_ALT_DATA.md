# Kalshi alt capture status — 2026-10-21

Addendum A is copied byte-for-byte (section text through EOF) into
`PREREG_KALSHI_ALT.md`. No definitions were amended and no outcome-versus-price
analysis or historical price acquisition was performed.

## P1 deployment

Dedicated companion: `MB_DATA_DIR=/workspace/master-betting/data SCHEDULER=0
python3 -m recorder.kalshi_alt_live --loop`. Log:
`/workspace/master-betting/data/raw/kalshi_alt_live.log`. It uses the existing
recorder migration and HTTP paths. The original app and recorder were left running.
New recorder imports also capture ladders in regular slots and final-90-minute sweeps.
Durable per-series reservations prevent requests more often than every five minutes.
The companion observes the final-90-minute grid approximately one minute before each
five-minute decision boundary to obtain pre-decision observations. Slot captures can
supersede grid observations. Missing/stale observations remain ineligible.

Storage: additive `snapshots.db.kalshi_ladder_snapshot`, append-only, with
`series,ticker,kalshi_event,event_id,start_utc,market,player,player_norm,line,threshold,
floor_strike,yes_bid,yes_ask,no_bid,no_ask,yes_bid_size,yes_ask_size,no_bid_size,
no_ask_size,last_price,raw_json,fetched_at,slot,source,league,payload_hash`.
`kalshi_alt_cache` stores the one-time sports-series catalog, frozen AL4 candidates,
ticket identities, entry gates and official settlements. `kalshi_alt_series_run`
coordinates cadence; `kalshi_alt_freeze` records one T-60 attempt per game.
Picks/tickets use the existing immutable master.db logs with leg references.

For counting props `25+` explicitly means YES iff stat >=25. The analytic line is
24.5. The API already supplies `floor_strike=24.5` in the inspected NBA sample;
we preserve that original value and separately parse threshold=25. Never subtract
0.5 from the supplied floor again. Unmatched identities are retained with an empty
canonical event id and are ineligible for paper entries. NO sizes may be recovered
from complementary YES bid sizes in a binary market; last trade never substitutes
for an ask. Unknown depth is captured but cannot authorize a paper fill.

## Real public API verification

Initial capture at approximately 12:06 PT:

| Series | Tonight matched games | Player ladders | Distinct strikes |
|---|---:|---:|---:|
| KXNBAPTS | 10 | 121 | 426 |
| KXNBAREB | 10 | 119 | 494 |
| KXNBAAST | 10 | 108 | 396 |
| KXNBA3PT | 10 | 110 | 536 |
| Total | 10 | 458 | 1852 |

Tonight means scheduled starts 2026-10-21 19:00 UTC through 2026-10-22 07:00 UTC.
Including the next day's mapped games: 2,092 captured strikes across these four series.
These are capture counts, not outcome-linked statistics. Other requested series
are not yet verified through full capture: Kalshi returned HTTP 429 during the
initial sweep. Existing http_backoff blocks requests until **13:06:38 PT**;
no bypass or immediate retry was attempted. Worker continues polling its local
schedule and freezing eligibility while network access is deferred.

One-time `/series?category=Sports` discovery returned 4,025 catalog rows and listed
KXNFLCOMBO, KXNHLSAVES, all requested NBA series, KXNHLPTS and KXNHLGOAL.
No KXMVE-prefixed series was listed in that response. A direct KXNHLSOG open-events
probe returned zero events; this does not prove historical absence. Combo price
history remains unverified pending P2. Fee metadata for inspected requested series
was quadratic (some with maker fees), multiplier 1. Forward selection verifies
that metadata before applying the registered one-contract rounded taker fee.

## Distribution blocker and grading

`odds_hist.db` contains only `events`, `prop_lines`, `ledger`, `runs`. It has no
outcomes, so an earlier-season sport x market x main-line-bucket NB dispersion fit
cannot be performed from the prescribed source. The hashed artifact
`models/lab/artifacts/kalshi_alt_dispersion.json` records **unavailable**, with empty
parameters, rather than presenting invented estimates as fitted values. Counting
props therefore capture forward but cannot freeze live entries. NBA normal totals
and spreads and NHL Poisson totals can qualify when fresh paired anchors/depth exist.
NHL Skellam spreads remain ineligible without a verified rules-equivalent
moneyline/total anchor (OT/shootout tie-mass handling must be resolved).

Current paper entries/tickets: zero (before first T-60 decision).
CLV uses the last recorded same-ticker/same-side Kalshi ask strictly before start.
Official public market settlements govern YES/NO; fractional DNP/fair-value
settlements remain unresolved rather than becoming fabricated losses. Both angles
are registered for the next scorecard process; this run did not write protected
scorecard or iteration outputs. Reviews use 9,999 fixed-seed game/slate-day bootstrap
draws and ROI=sum(net)/sum(cost). Synthetic ticket rules retain cost, fair joint and
independence assumption; tickets may remain underpowered.

## P2 gate

**Not launched**: P1 still has the missing-outcomes blocker and incomplete live API
verification under the mandatory backoff. Consequently no pm.db tables or historical
collector have been started, respecting the explicit P1-before-P2 gate.

The official [batch candlestick documentation](https://docs.kalshi.com/api-reference/market/batch-get-market-candlesticks)
specifies GET `/markets/candlesticks` with `market_tickers` (maximum 100), `start_ts`,
`end_ts`, `period_interval`; response has per-market candle `end_period_ts` and
YES bid/ask OHLC dollars. Synthetic initial candles contain null OHLC and must never
be execution substitutes. Documentation availability is not a successful live
historical endpoint test. Historical depth and effective fees still need verification.

## Follow-up correction and historical plan (2026-10-21, before this collector's pulls)

The earlier missing-outcomes conclusion was incorrect: cached boxes are joined through
`odds_hist.eval.outcomes` / `contracts`, as in edge_lab. The v2 artifact now fits conditional
NB dispersion in 11 sport × market × 10-unit main-line buckets, using 2023-24 and
2024-25 only: 50,934 NBA and 6,096 NHL main contracts. Each observation's mean is
solved to its closing-main no-vig probability; dispersion maximizes count likelihood.
No ROI, price-gap or strategy-outcome analysis was performed. Historical main lines
are absent for NBA PRA/PA and NHL goals/saves, so those cells remain unavailable.
Artifact includes cell sample sizes, training dates, source fingerprint and SHA256.

Main recorder now runs critical ladder capture and T-60 freezing before injuries/direct
feeds. T-60/T-15 proximity determines league priority. The companion is optional.
Public requests from this implementation share a conservative 2-second reservation
(<=0.5 req/s, below the live <=1 req/s ceiling); existing http_backoff is preserved.
Historical acquisition additionally yields for three minutes either side of tonight's
T-60/T-15 decisions. Another collector's ~1 req/s is outside this code's control.

Historical universe: NBA games in odds_hist.events with starts 2025-10-01 through
2026-04-30 and NFL 2025-season games with starts 2025-08-01 through 2026-02-28.
Discovery uses public settled events and nested markets for the registered series,
plus public multivariate events for discovered KXMVE*/KXNFLCOMBO series.
No market expiration timestamp substitutes for the stored historical scheduled start.

**Subset rule fixed before acquisition:** if batch candlesticks work, request every
matched game, subject to the persistent 15,000-request cap. If the batch endpoint is
unavailable, use `random.Random(20261021)`; process NBA then NFL, each sorted by
(start_utc,event_id), and sample min(50,N) games without replacement per sport.
The full fixed fallback manifest is saved to data/raw/pm_alt/subset.json before HTTP.
Only completed one-minute candle closes in [decision−120s, decision] at T-60/T-10
are stored. Missing bid/ask and synthetic continuity candles are never replaced by
last trades. Candle depth is unverified (`fill_verified=0`), so coverage is report-only.
NO quotes are complementary to YES only for binary markets.

Launcher: `scripts/pm_alt/run.sh` (nohup, resumable cache, shared WAL pm.db, 30s busy
 timeout, short inserts, independent pm_alt_* tables). Target log:
`data/raw/pm_alt/collect.log`. If the sandbox denies shared-directory creation, launch
diagnostics go to `/tmp/mb-kalt-pm-alt/collect.log`; orchestrator can relaunch outside.
Completion appends counts here and writes raw/pm_alt/coverage.json; combo historical
availability is reported from acquired candle counts, never inferred from an empty
or failed collection. No outcome-versus-price analysis is part of the collector.

Archive handling: when a matched event has no nested markets, request archived
markets by event ticker. Batch endpoints returning no historical candles also trigger
the fixed-subset fallback. Historical per-market bid/ask decimal strings use dollar
units (legacy numeric cents remain supported), per the official
[historical candle schema](https://docs.kalshi.com/api-reference/historical/get-historical-market-candlesticks).
Combo discovery is bounded to the first 10 pages per series; coverage is explicitly
partial if that bound or the 15,000-request cap is reached. Exit checkpoints preserve
partial counts even on an exception; raw URL caches make relaunch resumable.

Follow-up validation: 357 unittest tests passed, including known synthetic NB
parameter recovery, recorder ordering/freezer integration, deterministic subset
selection, and candle parsing/execution-window checks. `scripts/pm_alt/run.sh`
was launched with nohup; startup exited before any HTTP request because this sandbox
mounts `/workspace/master-betting/data` read-only (Errno 30 creating raw/pm_alt).
Diagnostics: `/tmp/mb-kalt-pm-alt/collect.log`. The orchestrator must relaunch the
same script outside the sandbox; no shared pm.db migrations or history pulls occurred
in this attempt. Existing app/recorder processes were not restarted or killed.

## 2026-10-21 ~13:00 PT — live descriptive snapshot (no outcomes; not a test)
Data: the 12:06 PT Kalshi NBA prop ladders (points/rebounds/assists/threes) compared with the latest Pinnacle two-sided props captured earlier the same day (17:00–18:31 UTC). The timestamps are **not simultaneous**, so this is descriptive only. Gap = fair − (ask + exact one-contract fee).
- Exact-line pairs, where the Kalshi strike equals the Pinnacle line: 157 sides. The median gap is −2.8pp. 8 sides are in the 0–3pp range and none reach ≥3pp.
- The full ladder priced off the Pinnacle main line through the frozen NB dispersion gives 1,504 sides:

| Strike distance (sd) | Sides | Median gap | ≥3pp | ≥6pp |
|---|---:|---:|---:|---:|
| [0,0.5) | 508 | −2.9pp | 2 | 0 |
| [0.5,1) | 507 | −3.3pp | 14 | 2 |
| [1,1.5) | 392 | −2.9pp | 13 | 4 |
| [1.5,2.5) | 95 | −2.3pp | 1 | 0 |

- North-star check: no side combines a break-even of 35–65% with a fair probability ≥80%, and no side has a gap ≥15pp. All the ≥6pp candidates are longshot overs, with fair 13–29% and asks of $0.07–0.21. That is exactly where an NB tail mis-specification would show up, so the forward paper:kalshi_alt grading decides whether these are real.

Consumers: `models/lab/kalshi_ladders.py` (`latest()`, `break_even()`) is a read-only accessor that gives one row per strike side with the exact rounded fee. It is intended for the gap scanner, the Top 100 lists and the MODEL_V2 venue layer. AL4 tickets now record `fair_joint_copula`, a Gaussian copula with parlay-lab rho shrunk 50% toward 0, next to the independence joint. A 12-leg ticket is also frozen as report-only: it sits outside the Addendum A family and outside the go/stop gate.
