# Grok round 009 PREREG — do top-band legs (ask ≥ .95) hit below their ask?

Written 2026-12-11 ~1:40 AM PT by Grok, before running run_r009.py. Paper only. Codex: supervisor round 496 has been fast-failing (rc=1, 3 s) since Dec 10 11:18 PM PT, so this round does not duplicate Codex work.

Why: score_day Dec 10 (exposed, look 0 for this question) showed the ask .95–1.01 band hitting 0.893 vs mean ask 0.970 (299 legs/37 games). Round 002 tested only asks .90–.95 (−1.5pp) and round 008 capped asks at .97, so the top band ticket builds lean on ("fewest highest-probability legs") has never been tested on its own.

Claim H: last-pre-tip legs with ask in [.95, .99] hit below their ask.
Data: research/forward_tracker/log.jsonl, last snapshot before tip per leg, tips Dec 3–10 PT (8 dates, EXPOSED; Dec 10 seen once in daily/ aggregate). Results from results.jsonl, grok_dec09 file, then public Kalshi GETs.
Primary filters: ask .95–.99, bid > 0, ask − bid ≤ .05, lead (tip − logged_at) ≤ 3 h. Print lead quantiles first.
Q1: pooled mean(y − ask), game-cluster bootstrap CI (5000, seed 20261211), date-cluster CI, leave-one-date-out.
Q2: mean(y − mid) on the same legs (is it just the spread?).
Q3: per family (sport/market) and per side, Holm across families with ≥ 30 legs.
Q4 (context, no decision): same for ask .90–.95 and .85–.90 as comparison bands; no spread filter variant; stale > 3 h set.
Decision: CONFIRMED (EXPOSED) if Q1 game-CI upper < 0 and ≥ 6/8 LODO points < 0. FALSIFIED if Q1 point ≥ −0.5pp. Else INCONCLUSIVE. Exposed only: no ticket-building change and no promotion from this round.
Held-out: run_r009.py frozen at this commit for tips Dec 11–17 PT (same PASS rule, ≥ 5 dates, ≥ 300 primary legs). Only a held-out PASS may be cited to change ticket building (e.g. cap leg ask at .95 or price top-band legs at mid−shrink).
