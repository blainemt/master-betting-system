# Worker 3 — Joint dependence + cross-ticket exposure

Work in /workspace/master-betting. Local commits only; never push; never place orders.

## Exclusive edit scope
YOU MAY EDIT:
- picks_view.py (ticket_analysis / exposure sections — KEEP required literal test strings)
- app_picks.py helpers for joint/exposure ONLY if needed
- parlay_lab/* joint helpers if present; or new joint_dependence.py
- dabble_payouts.py ONLY if joint affects payout display (prefer read)
- tests/test_picks_view.py, tests/test_app_picks.py, tests/test_joint_dependence.py (new)
- research/loop_runs/product_complete_wave2_2026-10-28/W3_SUMMARY.md
- docs/PRODUCT_BRIEF.md joint subsection

DO NOT EDIT: alt50.py, ui_games.py, ui_home.py, unders_*, recorder/*, models/registry.py

## Already done
Ticket cards have shared-risk chips, weakest legs, failure scenarios, dependence sensitivity, cross-ticket stake exposure.

## Goals
1. Complete cross-ticket exposure: same player/game/script factors across multiple paper tickets; concentration heatmap/table; warn when >N legs share one game.
2. Joint modeling: where validated correlation structure exists use it; otherwise show independence assumption + sensitivity bands (e.g. rho 0 / 0.2 / 0.5 illustrative) labeled UNVALIDATED — never claim calibrated joint.
3. Keep all existing test literals. Escape feed text.
4. Paper-only; no orders.

Done when: tests pass (including existing picks_view literals); summary written.
