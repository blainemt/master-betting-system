# Daily view performance (2026-10-28)

Stdlib cProfile attributed Picks cost to repeated ledger history/provenance preparation,
blowout snapshot reads and calibration JSON reads. Games repeated quote history and
model-version hashing for each odds button; its hidden line tables dominated HTML.

Changes share immutable reads within a request (not across writer transactions),
coalesce feed updates for 90 seconds, and defer large detail tables. Manual board,
news, ticket and event-state changes invalidate Picks immediately; event starts
also expire pregame pages. Games invalidates at event-state/start boundaries.
Ledger writers remain active. Calibration values and model/rule math are unchanged.

Games lists link to `/games/<event_id>` for full stored lines. Only NBA events with
state `in` fetch live ESPN state on that detail page; the listing never fetches it.
Picks links to `details=1` for full tables/alternates; default alternates cap at five.

## Curl measurements

Same box, existing scheduler process on 8787 left running throughout. Updated code
was served by a temporary read-only benchmark listener on 127.0.0.1:8788 (importing
app.H without starting a second scheduler/recorder). The existing 8787 process
requires its normal code reload to use these changes; it was not restarted.

| Route | Before curl | Before HTML | After first curl | After p95 (20 requests) | After HTML |
| --- | ---: | ---: | ---: | ---: | ---: |
| /picks | 12.790606s | 759123 bytes | 2.741052s | 0.004054s | 471214 bytes |
| /games | 5.723593s | 2007887 bytes | 1.190932s | 0.002842s | 267860 bytes |

The p95 sample includes one cold request per route. Cache-miss Picks latency still
exceeds 2.5 seconds; warmed daily navigation meets the requested p95 target. Cache
freshness is bounded at 90 seconds; it does not require feed writers to stop.

Reproduce with `curl -s -o /tmp/view.html -w '%{time_total} %{size_download}\n' URL`,
20 times per route. Timing is recorded rather than asserted in CI.

## Follow-up: shared preparation and bounded ticket work

Profile (stdlib cProfile, instrumented cold render: 5.40s) attributed 1.58s to
candidates, 1.21s to five enrich calls, 0.88s to ledger writes/preparation, and
0.75s to ranking 3,841 legs. Instrumented times include profiler overhead.

Page-only candidate and initial enrichment caches now share preparation across
filter/sort/ticket requests. They retain the existing 90-second feed freshness,
explicit board/news/ticket/event-state invalidation, and event-start expiry.
Copies isolate mutable rows; downstream cache entries inherit the original
preparation timestamp so stacked caches cannot extend freshness. API and lock
validation continue to rebuild current candidates. Enrichment reads angle rows
once per request instead of querying once per leg.

Simulations require `tickets=1` and an explicit `size`; ticket links supply size.
Default comparisons calculate only the selected size; `details=1` restores all
sizes. All admission checks run, but only 80 audit rows render. Paper leads render
10 rows by default, 100 with details. Required ranking, evidence, dependency,
rule-admission, empty-ticket and rollover markers remain.

Measured with curl on this box, fresh temporary listener importing app.H on 8788
(no additional scheduler/recorder). Existing app.py on 8787 was left running.

| Route / state | Before | After | After bytes |
| --- | ---: | ---: | ---: |
| /picks, cold process | 2.93s (reported after wave4 restart) | 2.422842s | 446753 |
| /picks?sort=probability, warm preparation/new HTML | — | 1.345649s | 447120 |
| /picks, cached repeat | 0.002871s | 0.003807s | 446753 |
| /picks?tickets=1&size=13, after Picks | 2.196417s | 1.187886s | 231859 |
| same tickets, cached repeat | — | 0.002534s | 231859 |

Before Picks payload: 471234 bytes; before tickets: 288434 bytes. Timings vary
with feed contents and concurrent writers. Warm targets are met; completely cold
Picks still exceeds 2.0s. No network odds fetches or orders are used by these views.

**Restart required:** restart only the existing `app.py` process using its normal
launcher/environment (for a foreground launch: stop that app process, then run
`python3 app.py` from the repository). Do not start a second scheduler alongside
the existing app. Then warm `/picks` once and measure `/picks`, a new sort query,
and `/picks?tickets=1&size=13` with the curl command above.

Validation: focused daily-view, app-picks, picks-view, probability and paper-lead
unit tests; freshness/mutation isolation, bounded audit, and deferred simulations
are covered without wall-clock assertions. Existing snapshot connection warnings
and the local NHL runtime availability warning remain.
