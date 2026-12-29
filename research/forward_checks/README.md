# Forward checks

Small, re-runnable trackers for pre-registered questions that the daily
`research/forward_tracker` log does not already answer. Public Kalshi GET only
(no auth, no orders). No `data/` scans, no live DB access.

## NO-leg price convention

On current placement receipts (`ask_at_place` / `bid_at_place`) the YES quote is
stored for every leg, including NO legs. Grading a NO leg against raw
`ask_at_place` is wrong (a 0.88 NO ask shows up as 0.14).

The ask used here is the place-time ask of the *bought* side, same rule as
`research/strategy_lab/exp157_floor_tier_score_v2.ask_of`:

1. `side_ask` when present (Dec 3 receipts have this; it is the NO ask on NO legs).
2. Else, for NO: `1 - bid_at_place` (or `1 - yes_bid_at_place`). Fall back to the
   pool-time side-correct fields `live_ask` / `ask`.
3. Else, for YES: `ask_at_place`, then `live_ask` / `ask`.

Each jsonl row records `ask`, `ask_source`, `ask_resolution`, the raw YES
fields, and `live_ask`, so a later audit can see how the number was resolved.
`side_ask` can differ from pool-time `live_ask` by a tick when the book moved
between build and fill; the tracker grades against the place-time side ask.

## Trackers

### R4 NHL points NO, ask >= 0.90 (out of sample)

Hypothesis: those legs hit about 10.5 points under the ask (Model Researcher R4,
commit 002c96813; TEST 2025-26: hit .8435 vs ask .9485, n=850). First OOS
batch: the 15 such legs on ticket Bd (order `01a23d23-f768-71d2-9692-3c2bf63df178`,
placed 10:21:33 AM PT on 2026-12-03). See
`research/blindspots/2026-12-03_bd-nhl-no-90-block-bypassed.md`.

```
python3 research/forward_checks/r4_nhl_no90_grade.py
```

Writes `r4_nhl_no90_oos.jsonl` (result blank until the market settles) and
`r4_nhl_no90_report.json`. Idempotent.

### CBB legs at the ask (target n >= 200)

There was no ask-matched graded CBB sample as of 2026-12-03 (Blindspots target
#6, n_ask=0). This tracker starts with the 62 CBB legs on Dec 3 placed tickets
(29 TOTAL YES, 27 SPREAD NO, 1 SPREAD YES, 5 ML YES) and is meant to be re-run
as later slates are ingested. CBB legs are not trusted at the ask until 200
ask-matched legs have been graded. See
`research/blindspots/2026-12-03_cbb-pcal-all-cohort-overstates-spreads.md`.

```
python3 research/forward_checks/cbb_at_ask_tracker.py
python3 research/forward_checks/cbb_at_ask_tracker.py --ingest research/live_snipe/<next_slate>/placed_*.json
```

Writes `cbb_at_ask_legs.jsonl`, `cbb_at_ask_report.json`, and
`cbb_at_ask_report.md`. Reports per-kind n, mean ask, hit rate, gap
(hit − ask), a leg-level Wilson 95% interval on the hit rate, and a
game-clustered Jeffreys conservative gap. Segments with n<30 or games<10 are
flagged SMALL; that is not a result.

Default ingest is only `research/live_snipe/dec03_hp/placed_*.json`. Do not
silently backfill older slates: those were not part of this forward sample and
often lack `side_ask`.
