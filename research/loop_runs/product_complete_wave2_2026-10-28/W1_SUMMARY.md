# W1 — PAPER bankroll path distributions

Implemented `paper_bankroll.py` pure stdlib engine and `/bankroll` read-only UI, desktop/mobile navigation, and bankroll subsection documentation.

- Banking, partial reinvestment, full reinvestment; fixed active-bankroll fraction or supplied PAPER stakes in engine. Net winnings split into active and locked bank; stake principal remains active on wins.
- Decimal gross payouts or American prices, ordered settled replay or seeded independent Bernoulli paths from supplied joint probabilities.
- Ending total wealth and maximum total-wealth drawdown p5/p50/p95, separate median active/banked funds, active-floor ruin probability, target reach probability and median tickets among paths reaching target. Engine returns full ending/drawdown sample arrays; UI shows HTML meter histograms.
- Default $100 explicitly hypothetical PAPER. Saved tagged pick_log rows provide one-leg examples, prices, outcomes, and probabilities; missing outcomes excluded from replay, missing prices unavailable. No historical results fabricated. Synthetic mode/demo explicitly labeled. No data refresh, API calls, orders, secrets, or real stakes.
- Limits: independent synthetic tickets, no validated cross-ticket dependence; historical display-order replay is deterministic (one path), not a bootstrap or realized funded portfolio. Saved single-pick probabilities are not inferred multi-leg joint probabilities. Banked funds cannot rescue active-floor ruin. Targets/drawdowns use total funds, ruin uses active funds. At most 500 tickets/5000 paths.

Validation: `SCHEDULER=0 python3 -m pytest -q tests/test_paper_bankroll.py tests/test_ui_evidence_dashboard.py` — 12 passed. Offline app.H.do_GET invocation with in-memory response for `/bankroll?paths=10` returned HTTP 200 and synthetic results. No CDN assets.

Local git add and commit both failed: `.git/index.lock` cannot be created because the git filesystem is read-only. Changes remain ready to stage once writable; nothing was staged or committed, and nothing was pushed. Concurrent worker changes are present in shared app.py and docs/PRODUCT_BRIEF.md; select only bankroll hunks when committing W1. Unrelated changes were preserved.
