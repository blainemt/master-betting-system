# Round 103 — college player-points pregame input adapter

## Head-coach review

Round 102 delivered a guarded college spread adapter, but no historical coefficient fit or betting edge. This round addresses the separate player-points input gap; synthetic software tests do not establish predictive performance.

## Work and verification

[player_points_adapter.py](player_points_adapter.py) combines prior-only player points form with the existing team fatigue, coach-identity and opponent-defense proxies. It requires an explicit player/team assignment known by the decision, caller-asserted 90-day player-appearance coverage, the earlier team coverage guards, at least seven prior appearances, a decision before tip, and a half-point threshold. It rejects ambiguous appearances, invalid values and prior results inconsistent with asserted complete coverage. The unvalidated baseline uses the latest up to ten prior scores, a five-point standard-deviation floor, a normal survival probability and an exactly complementary NO probability. It neither fits a coaching coefficient nor handles target outcomes or prices.

The [synthetic protocol](PREREG.md) and [coaching drill](COACH_PROMPTS.md) were committed as `ffcc05da2` before implementation and testing. Six new synthetic tests, seven round-91 player tests and seven round-101 team tests passed. Run the new tests with:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 nice -n 10 ionice -c3 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/round_103 -p 'test_*.py' -v
```

## Verdict and next work

**Historical walk-forward remains unfinished.** There is no real-data coefficient, delta log loss or Brier, clustered confidence interval, adjusted p-value, market comparison, ROI, ticket or promoted model. The normal baseline and variance floor are assumptions, not validated probabilities. Complete coverage, source-version receipt times and current player assignment are caller assertions, not verified facts; stale coach identity, incomplete roster history, DNP/void rules, corrections and actual exchange settlement remain unresolved. The adapter fails closed on a late supplied correction but cannot reconstruct an earlier source version from a corrected archive.

The inspected NBA and NCAAB player-appearance samples are closed; changing windows does not reopen them. A scored study requires an eligible unclosed sample and family, authenticated historical inputs, a complete walk-forward protocol and shared-ledger registration before scoring. The explicitly limited round write scope excludes the shared ledger; no stand-in or post-score registration was made. No as-of fit, forward gate, sealed outcomes, live databases, placement code or protected processes were accessed. The scoreboard has no new empirical result.
