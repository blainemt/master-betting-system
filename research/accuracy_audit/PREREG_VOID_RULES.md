# Void grading preregistration

Scope: deterministic real-entry settlement correction, with cached box scores only; no probability fitting or promotion. Research official public venue rules before implementing settlement. Never infer a fair settlement price or an unknown payout table.

Before outcomes: test absent players, explicit nonparticipation/zero minutes, missing box data (remain pending), postponed games, and unchanged ordinary wins/losses. Test Kalshi combos and Dabble Hedge entries with isolated temporary ledgers. Exclude void legs from binary hit counts. Resolve affected tickets with an explicit review flag when venue settlement inputs are unavailable.

A predictive model change requires earlier-date training and later-date evaluation, improved Brier and log-loss, and non-worsening bucket reliability with sample counts. This task changes settlement labels only: no predictive model will be promoted. Predictive metrics and temporal evaluation are unavailable unless suitable independently verified historical settlement labels exist; synthetic test fixtures are not accuracy evidence.
