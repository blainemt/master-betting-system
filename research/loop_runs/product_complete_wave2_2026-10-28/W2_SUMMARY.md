# Worker 2 — Period market scaffolding

Implemented:
- `period_markets.py`: canonical NFL/NBA halves and quarters, NHL periods, MLB F5; exact feed aliases; sport compatibility checks; distinct three-way and alternate market identities.
- Pure cached quote availability and optional quote-copy tagging helper. Unknown markets remain unmapped. No probability, EV, candidate or list row is synthesized.
- `ui_games.py`: game-detail period chips from that event's stored quotes, explicit unsupported empties and unavailable model message. Stored quote presence does not claim freshness. MLB F5 always DEFERRED.
- Product brief period subsection documents supported metadata and deferred modeling/ingestion.

Limits: no period probability model or tested full-game transform exists. Existing freeze and ranking paths are unchanged; tag helper is available for future integration, not automatically applied. No period lists are published. Feed mappings are local deterministic aliases, not a claim that connected feeds currently ingest every period market. Player-period props and unknown settlement families remain unsupported.

Validation: `python3 -m pytest -q tests/test_period_markets.py tests/test_live_state.py` — 43 passed. Fixtures cover every canonical period, supported feed aliases, unsupported sport/market combinations, malformed or missing prices, quote copy semantics, explicit empty/quoted/deferred chips, game-detail wiring and cross-event isolation; existing live tests pass.

No external data calls, Odds API spend, orders, secrets, or pushes. Local commit only. Other workers' files were left untouched.

Commit attempt: Git is read-only in this environment (`.git/index.lock`: Read-only file system). Files remain in the working tree; no commit or push was made.

Final regression check including `tests/test_ui_evidence_dashboard.py`: 46 passed. Scoped `git diff --check` passed.
