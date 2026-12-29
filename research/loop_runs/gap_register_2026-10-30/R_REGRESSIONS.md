# Final concurrent regression receipt

Required command: `python3 -m pytest -q tests/ -p no:cacheprovider`.

First R suite:1785passed,1skipped,58subtests,85.35s, R_PYTEST_final.log.
Final rerun after concurrent source hooks: **4failed,1795passed,1skipped,58subtests,182.97s**, R_PYTEST_final_after_hooks.log.

| Test | Observed failure |
|---|---|
| tests/test_performance.py::PropPerformanceTests::test_six_thousand_quotes_cold_picks | Rendered response lacks expected Dabble HEDGE16legs label; not a measured timing failure |
| tests/test_picks_view.py::PicksViewTests::test_small_lock_ignores_edge_large_fallback_marks_below | Built0legs, expected16 |
| tests/test_review_fixes.py::ReviewTests::test_all_sizes_cap_growth_and_cache | Rendered page lacks expected Recommended label |
| tests/test_review_fixes.py::ReviewTests::test_lock_preserves_stake_and_rejects_no_line_legs | app_picks.lock raises ValueError: Leg floor guard |

Concurrent source changes were observed in builder risk-floor wiring and Q1/report hooks. The lock trace directly identifies the guard; other failures concern fewer selected legs/rendering, with no isolated causal experiment claimed. R wrote no source fixes, changed no existing tests and did not weaken any gate. Owner must reconcile the intended policy and legacy caller/test contract. No further blind rerun is justified until source or expectations change. New M hook tests passed in the same full run; this does not make the complete suite green.
