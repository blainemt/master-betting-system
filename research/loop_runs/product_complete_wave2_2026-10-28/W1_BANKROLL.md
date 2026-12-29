# Worker 1 — Paper bankroll path distributions

Work in /workspace/master-betting. Local commits only — never push. Never place/accept/cancel Kalshi orders. No secrets. No DraftKings evasion. Prefer zero Odds API spend (credits floor 10k). SCHEDULER=0 for tests.

## Exclusive edit scope
YOU MAY EDIT/CREATE:
- paper_bankroll.py (new)
- ui_paper_bankroll.py or extend ui_evidence.py / paper_leads.py for a Bankroll section
- app.py ONLY minimal route+nav wiring for /bankroll (or mount under /paper?view=bankroll)
- tests/test_paper_bankroll.py
- docs/PRODUCT_BRIEF.md (bankroll subsection only)
- research/loop_runs/product_complete_wave2_2026-10-28/W1_SUMMARY.md
- static/app.css only if needed for bankroll cards (keep design tokens)

DO NOT EDIT: alt50.py, daily_top50.py, unders_*, ui_games.py, dabble_payouts.py, recorder/*, models/* (except read-only imports), research/live_snipe/*

## Goal
Implement Blaine's deferred bankroll experiments as PAPER simulations (no assumed personal bankroll, no real stakes):
1. Given a sequence of paper ticket outcomes (stake, decimal_payout or American, hit/miss) OR synthetic Bernoulli paths from ticket joint probs, simulate:
   - banking (fixed fraction of bankroll per ticket, winnings banked aside)
   - partial reinvestment (fraction r of winnings reinvested)
   - full reinvestment
2. Report full path distributions: ending bankroll percentiles (p5/p50/p95), max drawdown distribution, ruin probability (hit floor), median time-to-target when target multiple set.
3. UI page or /paper section: inputs (start bankroll default $100 labeled PAPER, stake rule, n tickets, strategy) + results table/charts as HTML/CSS only (no CDN). Pull example tickets from existing paper: tagged pick_log / ticket forecasts when present; otherwise show empty state + synthetic demo clearly labeled SYNTHETIC.
4. Never invent historical wins. Missing outcomes → exclude or mark unavailable.
5. Tests with fixed RNG seed; escape user text.

Done when: focused tests pass; page returns 200 offline; W1_SUMMARY.md written. Attempt local git commit of YOUR files only; if .git lock/ro, leave changes staged-ready and note in SUMMARY.
