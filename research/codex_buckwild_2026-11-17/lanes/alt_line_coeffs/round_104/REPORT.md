# Round 104 — version-aware coaching-tenure input

## Head-coach review

Round 103 delivered a guarded college player-points adapter but no coefficient or historical score. Its last-known coach ID does not establish current assignment or yield a numeric tenure feature. This round addresses that specific unfinished part of the college feature extractor. Passing synthetic tests is not evidence of predictive improvement.

## Work and verification

[coaching_tenure.py](coaching_tenure.py) accepts versioned, caller-supplied head-coach assignments and returns elapsed tenure in days only when an assignment is effective and its asserted source coverage reaches the decision time. It uses versions known by the decision, so later corrections do not affect the earlier answer; it rejects ambiguous overlapping active assignments and conflicting equal-time versions. Start is inclusive, end exclusive, and coverage inclusive. Unknown or insufficiently covered assignments return missing. It reads no external files, game outcomes or prices. It does not modify any frozen model or existing adapter.

The [synthetic contract](PREREG.md) and coaching drill were committed as `148e69901` before implementation and tests. Seven new synthetic tests passed, plus six tests each for the earlier round-90 team extractor and round-103 player adapter. The new suite can be run with:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 nice -n 10 ionice -c3 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/round_104 -p 'test_*.py' -v
```

## Limits and remaining work

**The requested NCAAB walk-forward is unfinished.** No historical outcomes were scored; no real coefficient, Brier or log-loss delta, game-clustered confidence interval, Holm-adjusted p-value, market comparison, paper ROI, ticket, or promotion resulted. Coverage, assignment, start date and receipt time are caller assertions. A coverage-through time later than the receipt is a forward assertion, not independent proof that the coach actually remained in the job. A retrospectively corrected archive or an asserted interval cannot by itself authenticate what was known pregame. The new extractor has not been integrated with the prior adapters, and no authenticated versioned coaching source was established.

Earlier rounds report the inspected player-appearance samples and overlapping college team-score sample at their look caps; a new window cannot reopen them. The requested historical look also requires registration in `research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl` before scoring, while the round-specific write scope permits only this directory and the three named shared logs. No substitute or retrospective registration was made. An authorized future study needs an eligible unclosed sample and families, defensible source provenance, a frozen full design and advance shared-ledger registration. The closed as-of fit, fwd_dec3 look and sealed cohorts were not accessed. No live database, real-bet data, placement code or protected process was touched. There is no new numerical result to add to the scoreboard.
