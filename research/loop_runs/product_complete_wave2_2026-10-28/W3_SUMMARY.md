# W3 — Joint dependence and cross-ticket exposure

Completed paper analytics for displayed builds:
- Added player/game/assumed script concentration table, including different markets on the same player, sport-scoped games, affected ticket names, leg occurrences, stake and percentage of displayed stake.
- Stake counts once per ticket per factor; duplicate ticket names remain separate builds. Factor totals overlap and must not be added. Exact repeated-leg accounting also deduplicates within each ticket.
- Configurable same-game warning defaults to >3 cross-build leg occurrences and reports the maximum in one ticket. Unknown game IDs never establish a shared game.
- Kept independence baseline and all required UI literals. Expanded deterministic illustrative Gaussian sensitivity to rho .20/.50 while retaining .10/.25. Explicit UNVALIDATED label, scenario range (not confidence interval), latent-correlation explanation, and exact probability boundary handling.
- Existing correlation artifacts are research-only and do not establish validated dependence for these exact legs. No artifact was promoted into a calibrated joint claim. Validated ticket-level joint modeling remains deferred; exposure covers displayed builds rather than the saved ledger.
- All factor/feed values render through HTML escaping. No payout, order, network, or execution changes.

Validation: targeted joint, Picks view, app Picks, and core Picks tests (result recorded below). Existing Picks literal checks preserved. Local commit only; no push and no orders.

Final test result: `python3 -m pytest tests/test_joint_dependence.py tests/test_picks_view.py tests/test_app_picks.py tests/test_picks.py -q` — 40 passed, 4 subtests passed. `git diff --check` passed for scoped changes.
