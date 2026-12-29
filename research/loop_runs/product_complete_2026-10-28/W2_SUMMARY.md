# Worker 2 — Games live detail and PBP

Implemented within the assigned files. No app.py change was needed: the existing
Games / prop-detail routing already calls ui_games.render_live_game.

- Live state retains the newest 12 source scoring/foul/substitution events from
  the existing ESPN summary, athlete team identity, and optional team foul totals.
- Games detail shows source PBP text, period/clock, reported on-floor players by
  team, partial-unit labels, game-total fouls, and explicit unavailable/empty states.
  Existing score/lead/pace, minutes, injury notes, and risk badges remain wired.
- Live candidate cards retain fresh Model %, Kalshi ask, gap, and authoritative
  engine.parlay_rules failure chips. Paper combo preview now shows heuristic joint
  probability alongside failures when fresh inputs exist, or an explicit unknown.
- No extra ESPN endpoint, cache bypass, automatic polling, order, Odds API request,
  or external news request was introduced. Existing 15-second fetch cache remains.
- LIVE_STATE.md documents incomplete/lagging PBP, source ordering, partial units,
  game-total fouls, heuristic uncalibrated probabilities, dependence limitations,
  and illustrative quote/EV estimates.

Validation: 78 tests passed with offline fixtures/injected transports:

```sh
python3 -m pytest -q tests/test_live_state.py tests/test_live_ui.py tests/test_freshness.py tests/test_live_v2.py tests/test_parlay_rules.py
```

New coverage includes event filtering/order/12-event cap, optional team fields,
empty PBP, partial units, HTML escaping, and joint display with failed ticket rules.
git diff --check passed. No browser/live-network verification was performed.

Local commits were attempted separately for state/tests and UI/tests, but both
were blocked by the environment: `.git` is read-only and Git cannot create
`/workspace/master-betting/.git/index.lock`. Changes remain uncommitted. No push
was attempted. Other workers' existing changes were left untouched.

Intended chunks:
1. Expose cached NBA play events and team context in live state.
2. Deepen Games live detail and paper combo preview.
3. Document live Games evidence limitations and Worker 2 results.
