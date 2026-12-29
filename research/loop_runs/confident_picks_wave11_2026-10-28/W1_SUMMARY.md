# Wave11 W1 — NHL confirmed-skater capture

## Result

Capture hardening is implemented; live confirmation remains unproven because this sandbox cannot resolve RotoWire. No confirmation was manufactured in production. Admission thresholds and parlay_rules are unchanged. No orders, pushes, or secret access.

## Changes

- Parse explicit team-list status labels with HTMLParser: nested spans/bold, HTML entities, reordered status classes/attributes, and single-quoted attributes now work.
- Require both the exact visible “Confirmed Lines” / “Confirmed Lineup” (or reversed wording) and the is-confirmed class. Bare “Confirmed”, goalie labels, expected/projected/unconfirmed classes, contradictory line labels, script text, and malformed unclosed labels do not authorize skaters.
- Remove goalie rows from skater-confirmation evidence, even if a goalie row contains an explicit-looking line label. Confirmation stays within its own team's list and applies only to named active skaters. Existing event/date/pregame matching and scratch conflict rules remain.
- Prioritize published NHL skater capture before NHL gamecenter/roster requests in the recorder's existing scheduled jobs. The existing scripts/nhl_neartip_capture.py already calls Sources.nhl_published_lines directly and needs no changes.

## Live attempt and production observations

At 2026-10-28T19:55:41.132642+00:00, a direct request through the existing robots-aware recorder.http.Client to https://www.rotowire.com/hockey/nhl-lineups.php failed with:

```
URLError <urlopen error [Errno -3] Temporary failure in name resolution>
```

At 2026-10-28T19:56:20.565825+00:00, Sources.nhl_published_lines was independently attempted using production master event identities and an in-memory snapshot database. It failed with the same error before obtaining any response; raw_blob=0 and lineup_snapshot=0. No HTML receipt exists because the robots request could not resolve the host. Production snapshots were inspected read-only; live attempts did not write to production.

| Event | Matchup | Start UTC | Existing projected starter rows | Existing confirmed starter rows |
| --- | --- | --- | ---: | ---: |
| 401892596 | PHI@WSH | 2026-10-28 23:30 | 140 | 0 |
| 401892597 | CGY@EDM | 2026-10-29 00:30 | 140 | 0 |
| 401892598 | NJ@COL | 2026-10-29 01:00 | 140 | 0 |
| 401892599 | TOR@SEA | 2026-10-29 02:00 | 140 | 0 |

Counts above are historical snapshot rows across captures, not unique skaters. They do not contradict Wave10's 80 projected skaters. The historical HTML fixture remains projected with goalie-only confirmations.

## Verification

The expanded NHL tests cover nested positive labels; conflicting/ambiguous/goalie-only negative labels; team isolation; durable insertion/deduplication; and existing event/date/scratch behavior. A synthetic positive control inserts 10 confirmed Washington skaters and 10 projected Philadelphia skaters from the saved Wave9 fixture with a label injected only in memory. This is fixture evidence, not a live confirmed lineup or a production admission claim.

Validation command:

```
python3 -m pytest -q tests/test_recorder.py tests/test_recorder_nhl_lines.py tests/test_nhl_confirmed_lineup.py tests/test_nhl_confirm_to_tickets.py
```

Result: **67 passed, 1 skipped** in 4.29 seconds. The skipped test is the opt-in live dry call; separate live adapter attempts are documented above. `git diff --check` passed.

## Parent / near-tip handoff

Run the existing robots-aware capture from a network-enabled parent environment:

```
python3 scripts/nhl_neartip_capture.py --once --date 2026-10-28
```

This existing script writes production snapshots and Wave10 near-tip receipts, and rebuilds the paper board if confirmed skaters exist. W1 did not invoke it because its output paths are outside the exclusive scope. For a capture-only call, use Sources.nhl_published_lines(events) with current master identities and recorder.storage.connect(); successful capture stores compressed raw HTML and confirmed/projected rows with the HTTP receipt timestamp. Never infer skater confirmation from roster presence or a confirmed goalie. A network-enabled live run is still required to demonstrate actual published confirmed skaters and resulting admissions.
