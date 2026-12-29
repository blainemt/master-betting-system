# Round 151 — correct college player/coaching integration

## Head-coach review

Round 150 found no Holm-qualified free-throw-attempt improvement against its unpriced historical baseline. The college player-points integration also had an unresolved correctness gap: round 149 fixed the standalone coaching selector, but round 105 still called the older version. Passing a historical walk-forward through that integration could give a team a coach whose assignment had already been corrected to another team.

## Result: NEEDS_FORWARD_DATA; integration fixed in research code

The new [integration](integrated_features.py) uses the existing round 103 player-points adapter and the globally version-aware round 149 coaching selector. In the synthetic regression, the old round 105 integration still attributes the coach to team A after a known correction moves the assignment to team B. The new integration returns no coach for A and the coach for B at the correction timestamp; just before that timestamp it returns the original assignment to A and none to B. It ignores unversioned coach observations and preserves the existing player, team, and complementary probability outputs. The old integrations and frozen models remain unchanged.

The [preregistered synthetic protocol](PREREG.md) and coaching questions were committed before implementation as `a93a89db6`. Five [new tests](test_integrated_features.py) passed, including moved assignment, equality and future correction boundaries, duplicate and conflicting versions, overlapping assignments, missing and expired coverage, no mutation and probability complements. The existing suites for rounds 103, 105 and 149 each passed six tests. Inputs, assignment identities and claimed coverage are still caller assertions, not proof of historically available data. The correction is not yet integrated into any existing pipeline.

## Empirical work remains open

This is one unfinished component of the requested NCAAB feature work, **not a completed historical walk-forward**. No real outcomes were inspected or scored; there are no fitted coefficients, effect sizes, confidence intervals, Holm-adjusted comparisons, market log loss, paper ROI, or 750x+ ticket results. A real study still needs eligible unclosed families and samples, authenticated historical source coverage, an advance preregistration, and a shared-ledger registration before outcome access. The round-specific write scope permits only this round and the three named shared logs, but the required `research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl` is outside that scope; this round did not bypass the registration requirement. The as-of fit, forward gate and sealed cohorts were not accessed. No trade, live database, placement code or protected process was touched.
