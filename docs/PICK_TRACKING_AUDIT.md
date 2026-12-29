# Pick tracking audit

All rendering paths below use stored inputs; freezing does not request odds.
The authoritative shared log is `$MB_DATA_DIR/master.db` (`pick_log`,
`ticket_log`, `p0_ledger`). Forecast fields reject UPDATE/DELETE. Settlement
fields and the separate `pick_settlement` diagnostics can be rerun.

| Surface | Freeze boundary | Finding / repair |
|---|---|---|
| `app.py` home / league game price buttons | `odds_btn` → `edge_log.surface` | Previously absent; captures each displayed side, price, model and no-vig reference. |
| `app.py` player props | `props_view` → `surface` | Previously absent; unknown Dabble price stays null. |
| `app_picks.py` ranked / excluded / model-only tables | `table` → `log_legs` | Removed probability filter: unsupported probabilities must still freeze. |
| Two HTML / API rankings | `_view`, `api_rankings` → `log_legs` | Previously absent; distinct most_likely / best_value attribution. |
| Raw candidates API | `api_candidates` → enrichment / `log_legs` | Previously absent. |
| Alternate suggestions | `view_alternates` → `surface` | Previously absent; freeze altered line and selected offer before rendering. |
| Lock / Core / Moonshot / 10 / 12 / 16 builds | `_view` → `log_ticket` | Previously displayed by `picks_view.render_tickets` without ticket logging. |
| Hedge / all-in comparisons | comparison loop → `log_ticket` | Previously missing; each displayed size has frozen legs / stake / payout. |
| Primary / alternative venue tickets | `ticket` → `log_ticket` | Already logged; exact frozen leg IDs and reduced-entry payout rules added. |
| Explicit locked ticket action | `lock` → `log_ticket` | Previously separate mutable ticket workflow; now also in audit ledger. |
| `scripts/tonight_report.py` | top 30 + comparisons → surface / log_ticket | Previously absent; isolated report database remains isolated by script policy. |
| `cappers.py` manual picks | `view` → `surface` | Previously separate capper table only; preserve capper attribution; unmatched events explicitly unresolved. |
| Angles / lab clues | enrichment flags + original angles/signals/clues | Preserve existing tags and attach market/sport lab verdicts as `lab:` metadata, not proof a given player satisfies that angle. |
| `picks.py`, `picks_view.py` pure builders / evaluators | Their application/report callers above | Pure computations do not independently expose responses. Historical model-lab forecast rows already originate in `forecasts`; retrospective aggregate lab tables are not new suggested bets. |
| Saved locked tickets / personal ledger | existing tickets / decisions / parlay_legs | Previously frozen suggested tickets now additionally use ticket_log; manual accepted bets retain their separate decisions history. |

## Identity and provenance

Pick IDs hash frozen contract, offer, forecast, source, ticket association,
version and snapshot. Repeated identical observations reuse that identity,
even when surfaces alternate; changed observations append. The original timestamp
never changes. Version is checkout Git SHA plus SHA256 of sorted model JSON
paths and contents (including coefficient files). Missing historical fields
remain unknown. Original coefficient bytes cannot be reconstructed honestly.
All-book snapshots retain available selected and opposite prices and timestamps.

Ticket logs capture exact pick-row IDs, legs, stake, offer/payout table and
Dabble reduced-leg rules. Legacy tickets resolve their pre-existing keys using
only observations at or before the original ticket timestamp.

## Grading and scorecards

`scripts/ensure_running.sh` launches `app.py`; its scheduler `tick` checks
America/Los_Angeles time and calls `models.iterate.run_iteration` once per local
date at/after **08:00**. Previously this gate was 06:00. The routine grades
pending frozen rows and tickets, then writes scorecards. Offline rerun:

```sh
MB_DATA_DIR=/workspace/master-betting/data SCHEDULER=0 ODDS_API_AUTO=off python3 models/iterate.py
```

Completed box scores produce win/loss/push; explicit cancellation/abandonment
produces void. Missing stats are unresolved, never guessed DNPs. Dabble pushes
and voids reduce the active entry; frozen payout rules and the $50,000 cap apply.
Unpriced non-DFS tickets remain unresolved instead of assuming a return.
Individual DFS leg ROI is undefined; ticket-level profit is reported separately.
Other singles use unit stake and the offered American price (Kalshi uses its
captured fee-adjusted implied probability).

`models.pick_tracking` reads our recorder `line_snapshot` plus stored pregame
quotes. Last paired precommence capture per book determines no-vig CLV at the
frozen line. Line CLV measures favorable threshold movement (spread sign is
reversed); ambiguous multi-alt captures do not invent a closing main line.
Missing closes explicitly say `no close captured`. This is a captured close,
not a claim of official closing-price coverage. Neither later quotes nor
current weights can replace the frozen entry forecast.

`data/iteration/pick_scorecard.{md,json}` reports N, settled N, game counts,
hit rate, offered-price ROI, deterministic 500-resample game-cluster 95% ROI
intervals, probability/line CLV, positive CLV rate, Brier/log loss and calibration
for model vs frozen market. Breakdowns cover tags, market, sport, ranking and
model version. N counts frozen observations, not independent games; repeated
surfaces can share outcomes. At least 100 binary outcomes plus negative ROI and
negative probability CLV flag a **demote candidate**; this hook changes no live
weights. The picks page includes a scorecard details panel.

## Pregame-only freezing (2026-10-21)

The Oct 20 grading run found 666 legs frozen at 11:11 PM PT, after their games
started (a late `/picks` page view). `edge_log.log_legs` — the single
`pick_log` INSERT path behind every surface above — now calls
`edge_log.pregame_split`: a leg is frozen only if its event start (from
`events.start_utc`, falling back to the leg's own `start_utc`) is strictly in the
future at freeze time. Unknown starts (e.g. unresolved capper events) cannot be
proven pregame and are not frozen. Rejected legs stay displayable and are marked
`started=True` with a `started` flag; `enrich` also adds the flag for started
candidates. `log_ticket` drops a ticket entirely if any leg is started/unknown.
Existing immutable rows are untouched; grading already excludes post-start rows.

`pregame_freeze.run` (called from the app scheduler `tick`, every 20 min) freezes
the candidate board (`ranking_source='scheduled_pregame'`) plus both rankings for
each event's date/league when its T-6h, T-2h or T-60m recorder slot opens; done
slots are recorded in `pregame_freeze_run(event_id, slot)`. Stored quotes only,
no network.
