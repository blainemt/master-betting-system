# Worker 2 — paper tickets from admitted placeable legs

Completed within hc_scanner.py, ui_hc_scanner.py, ui_placeable.py and tests/test_hc_scanner.py. No push, orders, commit, production snapshot writes or rebuilds.

## Changes

- HC already loaded frozen list:placeable rows. Restricted its bounded exhaustive search to 2–4 legs, selecting the highest independent joint probability ticket at each size. Every candidate still passes unchanged engine.parlay_rules.combo_reasons, including admission, player/game correlation caps, joint probability floor and EV floor. Two admitted legs alone do not guarantee a compatible ticket.
- Extracted shared paper ticket rendering for HC and placeable. Both show each ticket as `PAPER ticket / not placed`, its `joint_p`, estimated return on a $10 stake including stake, and its legs. Returns retain the shared quote estimator's fitted markup and 7% fee. Placeable shows scan counts, truncation and leg/ticket rejection reasons.
- Existing empty-snapshot behavior remains explicit. No fabricated production tickets or relaxed gates.

## Fixture proof

Added a parametrized end-to-end fixture for 2, 3 and 4 synthetic confirmed NHL/NBA prop legs. It passes candidates through engine.placeable.select, saves admitted rows into a temporary list:placeable snapshot, reads them through HC, and renders both UI pages. Each resulting ticket is checked against combo_reasons and its probability/return calculations. Network sockets are forbidden; database bytes must remain unchanged during scanning and rendering.

Synthetic legs use Model 94% and ask 85 cents, distinct games/players, and explicit confirmed starter/lineup evidence. The two-leg ticket has joint_p 88.36%; its $10 return follows quote_estimate including the fee. Existing tests retain correlation and negative EV rejection coverage. Existing five-leg expectations were updated to the requested four-leg maximum.

## Production observation (2026-10-28)

Read-only inspection of data/master.db found list:placeable version 1, created 2026-10-28T18:36:10.304913+00:00, with zero saved legs. HC therefore considered/admitted 0 placeable legs and produced 0 tickets. Across all supported latest frozen lists, it considered 290 rows, admitted 0, and produced 0 tickets. Overlapping leg failure counts: confirmed lineup 246; Model probability 230; ask 201; blowout 42; bench/back-to-back 10. These are observations of the current frozen snapshots, not live revalidation. The synthetic fixture proves the available ticket path despite the production empty state.

## Validation

- `python3 -m pytest -q tests/test_hc_scanner.py tests/test_placeable.py tests/test_parlay_rules.py` — 83 passed.
- `python3 -m pytest -q tests/test_product_smoke.py tests/test_evidence_pages.py tests/test_ui_evidence_dashboard.py` — 12 passed, 20 subtests passed.
- `git diff --check -- hc_scanner.py ui_hc_scanner.py ui_placeable.py tests/test_hc_scanner.py` — clean.
