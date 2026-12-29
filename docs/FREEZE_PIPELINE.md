# Freeze pipeline

## Incident: October 28, 2026

The ladder maximum before repair was `2026-10-22T17:01:04.468169+00:00`
(43,311 rows). The Kalshi HTTP backoff row expired at
`2026-10-22T18:01:10.474870+00:00`; it was **not** blocking October 28.
Expired rows are already ignored by both transports. No backoff row was deleted.
The refresh lock was available, and future NBA/NHL games existed locally.

The standalone loop was not supervised by `ensure_running.sh`. Its previous
`while today_games has future starts` condition also made it exit every night;
there was no next-day restart. The saved loop log ends with an October 21 PT
backoff message. This explains why that worker stopped providing daily captures;
the exact external process termination time is not retained. The recorder has
its own slot-based capture path, but does not replace persistent refresh/list
publication. Previously manual refresh matched only today's NBA/NHL events,
so tomorrow and NFL contracts could not be mapped through that path.

The loop now survives empty slates, polls every 15 minutes, maps today/tomorrow
NBA/NHL/NFL events, and rebuilds lists after each attempt. Its lifetime flock
(`data/kalshi_refresh_loop.lock`) differs from the one-pull lock
(`data/kalshi_refresh.lock`) and recorder lifetime lock (`snapshots.db.lock`).
The existing shared HTTP spacing, per-series five-minute reservation, request
budget, and persisted 403/429 backoff remain in force. `ensure_running.sh` starts
the loop; repeated launchers exit through its lifetime lock.

## Operator commands

Run from the repository root. Local paper snapshots only; no order actions.

```sh
# Read-only, offline readiness, including predictions and latest version per tag
python3 -m scripts.freeze_status --date 2026-10-28
# One bounded public pull; skips an active backoff without deleting anything
SCHEDULER=0 python3 -m recorder.kalshi_refresh --budget 60
# Offline rebuild; repeat safely after a later refresh
SCHEDULER=0 python3 -m scripts.rebuild_freezes --date 2026-10-28 --date 2026-10-29
# Persistent app / recorder / refresh workers
bash scripts/ensure_running.sh
```

Without dates, rebuild uses today/tomorrow PT when a prediction file exists.
It builds Alt50 all/per sport, legacy daily Top50, per-sport Props50/All100,
then Unders. Alt50 uses only recorder market captures within five minutes,
rechecks status/expiry/ask/start, and labels this cached check explicitly;
it does not claim a new live verification. During HTTP backoff it fails closed.
The standard `daily_top50 --list alt50` CLI retains its live verification path.
No Odds API pulls are performed by the offline rebuild. Normal daily_top50 CLI
implicitly refreshes Kalshi; use the rebuild command to avoid repeated pulls.

Lists are append-only, content-versioned: identical rows reuse the previous
snapshot. Empty Alt50/Unders states are saved; legacy daily/per-sport lists retain
their existing no-empty-publication policy. Readiness and rejection counts are
saved in snapshot parameters, and Alt50 Markdown includes the reason. The page
also reads current readiness for an empty Alt50, including backoff ETA. Other
empty lists can be explained with `freeze_status` and their exclusion counts.
Predictions alone do not guarantee rows: missing mappings, unsupported models,
Out/cold-start players, appearance calibration, price age and venue gates can
exclude candidates. Props50 requires captured Dabble quotes; Unders requires
historically qualifying markets and all portfolio gates. Never fabricate rows
or relax these gates to fill a list.

Scheduled pregame capture uses `pregame_freeze.run` from the application scheduler
at T-6h, T-2h, T-60m. It writes `pick_log` and per-sport list snapshots.
Audit it offline with:

```sh
python3 -m scripts.pregame_freeze_check --date 2026-10-28
```

Grading is separate from rebuilding and can use free ESPN finals/box scores:

```sh
SCHEDULER=0 python3 -m daily_top50 --grade
```

Do not run grading to repair a missing capture, backdate freezes, remove active
backoff rows, spend Odds API credits, or place/accept/cancel orders. Existing NFL
pending grading is independent of this repair.

## Repair validation

One manual pull with budget 40 completed on October 28 without active backoff
or snapshot-run errors: 7,505 replayed quotes; 3,711 newly captured ladders
(NBA 2,800, NHL 612, NFL 299). Maximum capture advanced to
`2026-10-28T16:09:34.179056+00:00`.
The first rebuild published October 28 Alt50 ALL=50, NBA All100=100,
NHL All100=40, and October 29 NFL All100=10. Empty Alt50 per-sport versions
and October 29 Unders readiness were also recorded. That initial rebuild spent
several minutes repeating player-role checks, so later Alt50 subsets exceeded
the five-minute cached-price window and correctly remained empty. The repair
now caches role/risk checks within the candidate pass and shares one candidate
pool across sport lists to prevent that repeated work. The next scheduled
refresh/rebuild can populate those subsets with a new capture.
Legacy daily Top50 and Props50 remained empty: there were no eligible scheduled
pregame/Dabble rows. Unders remained empty under its qualification gates.
The NHL runtime also reported missing `awayTeam` input; no substitute model
probabilities were invented. Successful API capture does not override these
separate model/input readiness issues.

A stale offline retry exposed an empty-board supersession issue (snapshot 57).
The rebuild now retains an existing frozen Alt50 board if there is no fresh
capture; active HTTP backoff still fails closed. The existing Alt50 live ticker
verification path then revalidated the prior 50 tickers (no second ladder
refresh), publishing ALL=50 (snapshot 58) and NBA=50 (snapshot 59). This is an
audited new version, not deletion or rewriting of the transient empty version.
The readiness UI still warns when the underlying ladder source is stale.

## History metadata and retained exports (Worker 1, October 28)

Every new list freeze passes through `daily_top50.freeze`, which fills
`history_n`, `sample_size`, `rookie`, `history_status`, `history_source`,
`history_asof`, and `history_season`. Alt50, daily Top50, Props50/All100 and
Unders builders also attach these fields. Scheduled pregame `pick_log` captures
store the same fields in `entry_snapshot_json`; list builders preserve that
captured evidence rather than replace it with a later count. Metadata participates
in content hashing, so adding it to otherwise unchanged picks creates a version.
Existing immutable snapshots are not retroactively rewritten.

Counts are distinct observed same-season NBA appearances before the event date,
from local positive-minute box scores. Missing observations and leagues without
an appearance adapter remain unknown (`history_n`/`sample_size` null). A low
count never establishes rookie status; `rookie` remains null unless explicitly
known. Source/as-of fields distinguish observed evidence from complete careers.

Offline rebuild repairs Alt50 Markdown even during backoff. Each sport uses its
own tag and filename. Exports prefer that tag's latest non-empty snapshot and
label it historical, not reverified; absent a non-empty snapshot they explicitly
show an empty reason. This may intentionally differ from a newer empty readiness
snapshot. Retention never changes the stored snapshot or its prices.

Props50 requires actual scheduled pregame Dabble player-prop captures for the
specified event date and sport, plus matching latest cached `quotes` at the same
player/market/selection/strike. The latest quote must satisfy the existing two-hour
age check and contain a captured price/payout input. Populate through the normal
authorized Dabble quote ingestion and pregame scheduler, then rebuild offline.
Kalshi captures and predictions cannot populate a Dabble board. Existing historical
Dabble quotes alone do not establish current eligible captures. Do not invent
quotes, backdate captures, or bypass eligibility. Empty Props50 Markdown now states
whether the candidate pool was absent or candidates failed quote/model gates;
empty boards now publish append-only snapshots. Changed empty reasons, readiness counts, or exclusions create a new version; repeated identical evidence does not.

At the Worker 1 check, all 178 October 28 Unders candidates were overs (NBA
rebounds 70, assists 27, threes 41; NHL points 40). Assists/threes qualification
labels matched the candidate classifier. Qualification does not turn an over
contract into an under, so no classification or qualification changes were needed.


Props50 / Unders readiness (Worker 3)

`rules.readiness_counts` is persisted with each empty Props50 and Unders snapshot
and displayed by the empty-state UI. Props50 Markdown exports the same payload.
Props50 distinguishes `no_events`, `missing_candidate_pool`, `missing_quotes`,
`model_gate`, and `other_gate`, alongside scheduled event and candidate counts.
The first two reason counts are board-level 0/1 indicators; quote/model/other
counts are candidates rejected at the first failing gate, not independent totals
of every possible defect. A model count of zero after quote rejection does not
establish model readiness. No model or quote requirements are relaxed.

Unders inspects the offline pool even when qualification blocks admission.
Readiness includes over/under counts, qualifying markets and qualifying under
candidates, admitted/selected rows, and exclusions. `overs_only_pool` and
`no_candidates` are 0/1 indicators; `qualification_blocked` counts under candidates
outside qualifying markets. Other selections can exist, so over + under need
not equal the full pool. A qualifying market never converts over contracts into
unders. The existing 100-leg/Wilson, model, price, starter and ticket gates remain.

Operator path for real Dabble coverage:

1. Use the configured direct-feed collector in `feeds.tick`, selecting only Dabble
   with `DIRECT_FEEDS=api.dabble.com` in its existing configuration. It discovers active competition IDs and
   reads competition sport fixtures with cache/backoff. Retain real source URLs,
   event/player matches, timestamps, strikes, sides and captured prices. Inspect
   `direct_feed_state` and `quotes` for ingestion errors or missing price inputs.
   Do not run the historical `scripts/live_feed_pass.py` unchanged: it hardcodes
   October 21 and collects multiple feeds.
2. Run the normal pregame scheduler against those real captures for the intended
   date, producing `pick_log.ranking_source='scheduled_pregame'` before start.
   Quote ingestion alone is not a scheduled candidate pool. Inspect with
   `python3 scripts/pregame_freeze_check.py --date YYYY-MM-DD`.
3. Rebuild offline with `python3 scripts/rebuild_freezes.py --date YYYY-MM-DD`
   when its capture/backoff prerequisites permit; inspect Props50 readiness and
   Markdown together. Run `python3 -m unders_list --date YYYY-MM-DD` for the
   offline Unders snapshot. A remaining zero is a valid result. Never fabricate
   Dabble multipliers, use sportsbook/Kalshi prices as Dabble quotes, backdate a
   capture, or lower gates to fill a board.

Period quote evidence (Worker 2, October 28): new list snapshots persist
`params_json.period_availability`, keyed by sport, using `period_markets` canonical
periods and quote counts. Coverage uses local `quotes` for the list's PT event
date and sport, restricted to timestamped pregame observations captured before
event start and no later than list generation. Missing source tables/columns or
absent valid prices produce zero counts. These are stored observations, not
freshness/execution guarantees; model status remains UNAVAILABLE with null
probabilities (MLB F5 stays DEFERRED). Counts participate in versioning so an
unchanged board can retain changed coverage without rewriting old snapshots.
This adds metadata only; it creates no period candidates or period-only lists.
