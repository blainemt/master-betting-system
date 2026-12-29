# Oct 29 PT Less capture gap

At 2026-10-29 02:59 UTC (Oct 28 PT), the offline rebuild remains empty: 55 candidates, 30 overs, 25 other selections, zero unders. There are zero scheduled_pregame NBA assists/threes under contracts still pregame for Oct 29 PT. CAPTURE_EVENTS_10_29.json lists NBA/NHL events and raw scheduled PROP capture counts; the evening NBA events 401909893–895 have zero. No eligibility relaxation was applied. No events are inside T-6h now; tomorrow evening is outside the capture window.

Concrete offline hook, callable even with SCHEDULER=0:

```bash
SCHEDULER=0 RECORDER=0 python3 -m scripts.unders_pregame_refresh
SCHEDULER=0 RECORDER=0 python3 -m scripts.unders_pregame_refresh --date 2026-10-29 --output /tmp/unders_readiness.json
```

Default slate is today PT. This lists upcoming NBA events in T-6h..T-0 (strictly before tip), counts exact scheduled assists/threes under contracts, and always runs unders_list.rebuild independently of ladder readiness. Counts indicate captured qualifying-market contracts, not admission through every lineup/quote/model gate. Run periodically as captures arrive; no background service was installed. Retained historical boards remain visible when current readiness is empty.

Populating Less requires pregame_freeze/scheduler writing ranking_source=scheduled_pregame legs. SCHEDULER=0 disables automatic freezes, so the tomorrow board remains empty unless captures are supplied through an operator-controlled capture path. The refresh command only rebuilds cached evidence and cannot generate missing captures.

No automatic pregame_freeze.run fallback was added: it also calls app_picks.api_rankings and freeze_early_season_spreads, whose documented behavior includes ESPN network polling. Enabling the general scheduler also permits paid Odds API paths. Under this task's no-Odds-API constraint, leave it disabled. The concrete ops gap is an audited capture-only entry point with all external dependencies constrained; until then use existing operator-controlled scheduled_pregame captures, then invoke this offline hook during T-6h..T-0. Do not enable the general scheduler as a workaround.
