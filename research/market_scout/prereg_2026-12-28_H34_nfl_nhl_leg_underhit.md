# Prereg H34: NFL/NHL legs on big combos underhit their asks (written Dec 28 2026 2:55 PM PT, before any Dec 29+ outcome)

Motivation: Dec 27 slate (in-sample, not scored here): NFL ticket-legs hit 74.6% vs ask 89.2% (n=197), NHL 79.1% vs 88.9% (n=43), NBA 95.6% vs 91.9% (n=1,824).

Test window: every combo fill in data/real_kalshi_combos.jsonl with slate_date 2026-12-29 through 2027-01-10. Score on or after Jan 11 2027 with grade_legs.py per slate, pregame unique legs (one per market ticker per slate), excluding voids.

H34a: NFL+NHL pregame unique legs hit rate minus mean side ask <= -3pp. PASS if the point estimate <= -3pp and the one-sided 90% bootstrap (clustered by game) upper bound < 0.
H34b: NBA pregame unique legs hit rate minus mean side ask >= 0.
Kill: if n(NFL+NHL unique legs) < 60, report INCONCLUSIVE. No re-cuts by stat type after looking.
Action if H34a passes: Bet Placer drops NFL/NHL props from combos >=100x unless model_p >= ask.
