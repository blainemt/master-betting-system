Repo: /workspace/master-betting (git). Local commits only — NEVER push. Never print secrets. No Kalshi orders. No Odds API.

GOAL: Make the ticket builder (/picks?tickets=1) a coherent daily tool for Dabble 10/12/16 hedge (and smaller) using saved dabble_payouts.json, parlay_rules, and clear Blaine-confirm notes for partial hits.

Context:
- app_picks.py ticket UI; dabble_payouts.py; data/dabble_payouts.json (hedge 16 exists); docs/DABBLE_PRICING.md; engine/parlay_rules.py.
- Quick links on home already mention size=10 etc.
- Worker A may be speeding /picks — coordinate by touching ticket-specific functions/markup; avoid broad candidates() rewrites unless necessary for tickets path only.

Tasks:
1. Ticket page shows: selected legs, per-leg Model %, rule admit/fail badges, joint hit chance, EV, Dabble multiplier from tables() for chosen size/mode, payout $ for stake, and a visible "confirm partial-hit multipliers in Dabble app" banner.
2. Missing table sizes → unknown placeholder (not a fake number).
3. Prefer legs that pass parlay_rules; show why rejected legs are excluded.
4. Tests for payout lookup + banner. Commit. Curl '/picks?tickets=1&book=Dabble&mode=hedge&size=16' → 200. DONE.
