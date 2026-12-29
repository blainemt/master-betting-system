# Wave11 W5 — End-to-end rebuild + ready board

SYSTEM READY (offline rebuild completed); TONIGHT EMPTY. **0 placeable legs; 0 confident paper tickets NOW.** This describes saved cached evidence, not live execution or calibrated readiness. Saved cal89 verdict remains NOT-READY.

## Production run

Ran `python3 scripts/confident_picks_rebuild.py --date 2026-10-28` end-to-end with the real cached builder and default production databases. Canonical report: `research/cal89/confident_board_2026-10-28.json`, generated 2026-10-28T19:56:05.745834+00:00. No `--write-placeable` invocation: admissions were zero. Existing placeable snapshot remains v1, n=0; no snapshot appended.

- Cached scored: 4,631; model >=89%: 139; asks <=90c: 3,952; intersection: 34; numeric gap admitted: 31; fully admitted: 0.
- Frozen/rebuild board considered: 408; numeric qualified: 31; fully admitted: 0; paper tickets: 0.
- All 31 numeric near misses fail only `Prop requires a starter in the confirmed lineup`: 30 NHL, 1 NBA.
- NHL recorder checks before and after the run: 560 projected starter rows, 0 confirmed rows (historical records, not unique skaters). No confirmed rows appeared, so the conditional second rebuild was unnecessary.
- Other frozen-board exclusions overlap: ask gate 305; model gate 305; lineup 408; blowout 53; bench/back-to-back 12; model/ask disagreement 3. These are diagnostic counts, not disjoint legs.

## Exact Blaine blockers / next evidence

Keep the shared gates unchanged. NHL needs genuine confirmed skater participation for the matching event/player/team, available before the quote cutoff and puck drop. Goalie confirmation and projected power-play units do not establish skater confirmation. If confirmation arrives after the stored quote, capture a subsequent valid pregame ask before rebuilding; backdating production evidence is not valid.

The one NBA numeric candidate is Jared McCain, points under 24.5, event 401909891, model 0.8908280647, ask 0.88; it also lacks confirmed starter/lineup evidence. A rule relaxation is not needed to explain this candidate's blocker. Broader model/price supply and cal89 NOT-READY remain separate issues. Availability alone does not authorize an order; Blaine's exact-leg approval and executable-quote checks remain required for any later execution.

## Handoff and UI changes

Neartip now performs one guarded rebuild into the canonical report directory read by the UI. The pipeline appends a placeable snapshot only when admitted legs exist; unchanged nonempty payloads retain the existing hash-based version deduplication. Daily `neartip-YYYY-MM-DD` capture slots remain stable across repeated polls, preserving recorder content deduplication. Explicit dates filter the event window to the PT slate. Invalid polling intervals fail early; an initial polling failure cannot cause an unbound-event crash.

Home and /status already share `confident_picks_card`; /placeable now selects the same latest canonical report before rendering rows/tickets. A newer empty report suppresses old nonempty snapshot tickets. Equal timestamps prefer the matching report; timestamp comparison parses UTC offsets rather than comparing strings. SYSTEM READY refers to a completed offline build, TONIGHT EMPTY refers to admissions, and calibration is shown independently.

## W6-style isolated proof

Re-ran `tests/test_nhl_confirm_to_tickets.py` with the real rebuild/scanner and unchanged gates. Its frozen 28-candidate fixture admits 0 before confirmation; 28/28 admit after synthetic timely confirmation in temporary databases. It returns one best ticket at each size 2, 3, 4. Valid combinations: 364 pairs, 3,012 triples, 15,453 quads. Returned independent joint probabilities: 0.9632506851, 0.9311200840, 0.8831684740. This is conditional pipeline proof, not production confirmation; the fixture's historical 28 candidates differ from today's refreshed 31 numeric candidates. Production databases remain untouched by that test.

## Verification and operating limits

Final focused rebuild/status/neartip/confirmation/parser suite: 62 passed, 1 skipped in 3.25s. The skipped parser case is the opt-in live dry call (W1_NHL_LIVE). Real production shared Home/status card and /placeable rendered SYSTEM READY / TONIGHT EMPTY / legs 0 / tickets 0 in direct read-only calls. Regression tests cover suppression of stale ticket rows, empty append prevention, append idempotence, offline fixture tickets, canonical single-pass handoff, and stable slots.

The sandbox denied the localhost :8787 HTTP probe (Operation not permitted); no claim of live HTTP verification or live-code reload. No port process was killed/restarted. No orders, no push. Other workers' files were left unstaged.

## Local commit blocked by environment

Attempted to stage only the ten W5 scoped files for commit `Wave11 W5: e2e rebuild + ready board`. Git failed: `Unable to create '/workspace/master-betting/.git/index.lock': Read-only file system`. The environment grants read-only access to .git and disallows permission escalation. No commit was created; implementation, refreshed board, tests, and documentation remain in the working tree. No push was attempted.
