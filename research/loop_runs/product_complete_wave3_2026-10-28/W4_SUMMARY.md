# Worker 4 — Home and evidence dashboards

Completed 2026-10-28 within assigned scope.

- Home quick links: High-confidence paper scan (/hc), PAPER Bankroll (/bankroll), Alt50 (/top50?list=alt50), Status (/status).
- Home and Paper/CLV render the existing separate early-season spreads JSON ledger. Exported forward first-entry counts and grades remain separate from latest observations. Latest rows expose capture/start UTC, timing and quote basis. No promotion is inferred; CLV and GO eligibility are explicitly unmeasured. Missing artifacts render honest empty states.
- Calibration retains 89% reliability cohorts, saved model reliability and unders sport/market tables. Zero-size saved buckets suppress mean predictions and display Not enough data for hit rates. Existing required literals preserved.
- Product brief Home subsection updated. No core scanner, recorder, selection, ledger export or research calculation changes.

Validation:

- `python3 -m pytest -q tests/test_ui_home.py tests/test_ui_evidence_dashboard.py`: 12 passed, 4 subtests passed (1.22s).
- Coverage includes all four home links, candidates/network forbidden, read-only empty schema, populated/empty 89% buckets, populated/empty unders markets, HTML escaping, spread counts/quote basis, missing ledger, no invented positive GO badge, paper/CLV missing artifact.
- Stored local home render smoke with app_picks.candidates and app.fetch patched to raise: cold 1.3265s, cached 0.0007s; 32,565-byte output; all four links present. Under 1.5s on this workspace; timing depends on stored database size and machine load.
- `git diff --check` on edited code/tests/docs: clean.
- No push, orders, Odds API calls or refresh jobs performed. Existing unrelated workspace changes left untouched.
