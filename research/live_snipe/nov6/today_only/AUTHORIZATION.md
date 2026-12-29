# Nov6 today-only Kalshi authorization — BLOCKED (no fills)

**As of:** 2026-11-06 06:26 PT

## Authorization (date-scoped)
User explicitly authorized **today only** (2026-11-06 PT): 3 tickets ≤$2 each all-in, ≤$6 total, targets 100x+/250x+/500x+, unstarted same-day games, mix props+game lines by merit. Future automatic betting **remains paused**. Not a standing resumption.

## Idempotency inventory (before any mutation)
- Balance: **<redacted>** (sufficient for $6)
- Nov6 PT fills: **0**
- Resting orders: **0**
- Snapshot: `data/real_bets/kalshi_nov6_preplace_inventory_2026-11-06.json`

## Decision
**ALL_THREE_BLOCKED_NO_FILLS** — `empty_certified_pool`

Gates (not weakened):
- `calibration_registry.operational_certificates`: **0**
- `megaparlay/certified_buckets.json`: **0** buckets (`no_deployable_pregame_buckets`)
- Board: zero audited segments certified for real-money parlays
- `require_ticket` probe: `NO_CERTIFIED_TICKET:missing_scope:model_version`

No RFQs, no orders, no code edits, LEG_FLOOR not disabled.

## Candidate evidence (not a ticket)
- NBA events in daily preds: ['401909287', '401909288', '401909289', '401909290', '401909291', '401909292', '401909293', '401909294', '401909295']
- NHL events: ['2026020262', '2026020263', '2026020264']
- Lists on disk for 2026-11-06: 19 files
- Predecision freeze sealed earlier this morning under `research/megaparlay/forecasts_nov6_predecision/`

## What would unblock (honest)
An independently audited registry release with non-empty operational certificates matching exact model/venue/side/strike/selection policy — then rebuild under `research/megaparlay/build.py` and place via existing `place_ab.py` only if certificates admit legs. Do not invent certificates.
