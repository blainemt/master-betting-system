# Worker 2 — Period quote coverage in freeze params

Completed October 28, 2026.

- Added offline `freeze_period_availability` in `period_markets.py`, using the existing `period_availability` mapping and validation.
- All new snapshots through `daily_top50.freeze` persist `params_json.period_availability`, keyed by sport. Per-sport boards include that sport; combined boards include all canonical sports.
- Counts are stored quote observations for the list's PT event date, filtered to timestamped pregame captures before event start and at or before generation time. They are not current executable offers or freshness checks.
- Missing quote/event source tables or required columns fail closed to zero coverage. Unsupported/empty periods remain explicit. Model status stays UNAVAILABLE and probabilities remain null; MLB F5 stays DEFERRED.
- Coverage participates in content hashing: changes append a version even when picks are unchanged; identical evidence reuses the snapshot. Existing snapshots are never rewritten. Existing empty-board publication rules remain intact.
- Added regression tests for missing sources, date/sport/time/pregame/price filtering, persistence, idempotence, immutable previous evidence, and no period list rows. Added a short pipeline documentation note.

Validation:

`python3 -m pytest -q tests/test_period_markets.py tests/test_daily_top50.py tests/test_history_freeze.py tests/test_top_lists.py tests/test_alt50.py tests/test_unders_list.py tests/test_freeze_status.py`

Result: **108 passed, 5 subtests passed**.

`python3 -m compileall -q period_markets.py daily_top50.py` also passed.

No rebuild against production data was needed for validation. No API calls, orders, pushes, fabricated probabilities, or period-only lists. Status/freeze_status consumers can read the persisted field; their rendering code was outside this worker's edit scope.
