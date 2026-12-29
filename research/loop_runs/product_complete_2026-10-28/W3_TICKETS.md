# Worker 3 — Tickets, Dabble payouts, paper tickets (OWN files only)

Work in /workspace/master-betting. Local commits only; never push; never place orders; no secrets.

## Exclusive edit scope
YOU MAY EDIT: app_picks.py, picks_view.py, dabble_payouts.py, data/dabble_payouts.json (only if adding explicit PLACEHOLDER keys — never invent real Dabble multipliers), docs/PICKS.md, docs/DABBLE_PRICING.md, paper_leads.py, tests/test_picks*.py, tests/test_dabble*.py, tests/test_paper*.py, research/loop_runs/product_complete_2026-10-28/W3_SUMMARY.md
Minimal app.py route touch only if tickets page wiring requires it — prefer app_picks.

DO NOT EDIT: alt50.py, daily_top50.py, ui_games.py, research/live_snipe/*, unders_*, ui_home.py, ui_evidence.py, scripts/rebuild*

## Already done
parlay_rules on Alt50 calculator; Dabble admission explicit; hedge/all-in tables partially documented; paper angles on home.

## Goals
1. Ticket builder completeness per PRODUCT_BRIEF / REDESIGN_SPEC ticket section: shared-risk chips, weakest legs, what-must-happen, failure scenario, cross-ticket exposure note — using existing picks_view ticket_analysis semantics (do not break literal test strings).
2. Paper tickets: ensure paper: tagged entries can be listed/filtered and graded path is clear; CLV fields shown when present else "—".
3. Dabble: keep authoritative data/dabble_payouts.json; for any miss-count / size without Blaine's table, show explicit PLACEHOLDER / verify-in-app — never silent legacy demos. Document that Blaine must confirm partial-hit table for 16-pick hedges.
4. Two rankings remain: Most likely to hit vs Best value; preserve test literals.
5. Focused tests + commits + W3_SUMMARY.md.

Done when: tickets UX meets brief without inventing payouts; tests pass; blockers for Blaine (Dabble table) listed.
