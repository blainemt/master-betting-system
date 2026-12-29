Repo: /workspace/master-betting (git). Local commits only — NEVER push. Never print secrets. No Kalshi orders. No Odds API spend. Free ESPN/nflverse/local boxscores OK for grading.

GOAL: (1) Resolve or explicitly classify the 38 pending NFL pick_log rows from start_utc date 2026-10-23. (2) Dabble partial-hit / 16-pick hedge payout UX: data/dabble_payouts.json already has hedge["16"]; ensure UI + docs make Blaine confirm in-app and show a clear placeholder/warning where official table is unverified.

Facts to verify:
- pick_log: 38 NFL rows with result NULL and start_utc starting 2026-10-23 (Thu night). Also 49 NFL pending for 2026-10-30 (FUTURE — leave pending, correctly ungraded).
- Focus NFL Oct 23 + classification report. Don't boil the ocean on all NBA/NHL pending.
- models/real_voids.py, pick grading paths, research/cal89/backfill.py patterns exist.
- dabble_payouts.py + data/dabble_payouts.json + docs/DABBLE_PRICING.md.

Tasks:
1. For the 38 Oct-23 NFL pendings: attempt grade from local/ESPN boxscores. Win/loss/push/void (DNP/Out) as appropriate. If a market cannot be graded (missing stat, exotic), set an explicit classification in research/grading/NFL_PENDING_2026-10-23.md (e.g. ungradable_missing_box, wrong_sport_market like player_assists on NFL defender, awaiting_source) — only void/grade when rules clearly say so. Do not invent stats.
2. Leave Oct-30 NFL pendings untouched.
3. Dabble: add UI note on tickets/picks/hedge surfaces that 16-pick hedge multipliers come from saved Help Center table and Blaine must confirm in Dabble app for partial hits; if any size missing from JSON, mark placeholder. Wire dabble_payouts lookup into any ticket payout display that still hardcodes. Add/extend tests/test_dabble_pricing.py.
4. Avoid A/B/C/E file ownership. Commit, pytest focused, print before/after pending counts for NFL by date, commit hashes. End with DONE summary.
