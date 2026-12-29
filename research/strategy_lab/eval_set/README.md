# CoS-024 eval set (Strategy Lab, paper only)

## What this is
21 legs from settled real tickets (6 forced Dec 3 shared legs, all misses, plus 15 drawn by a seeded rule), each with ticket id, leg, ask, cal p, model p, spread, gap8, sport and family in `cases.json`. The real outcomes are in a separate file, `outcomes.json`, which a rule under test must not read. Selection rule: `SELECTION_SPEC.md` (hash in `SELECTION_SPEC_SHA256.txt`, locked before the build) and `EVAL_SET_ADDENDUM_1.md` (the spec's quotas sum to 15 drawn, so 21 cases, not 20).

Counts: 21 cases = 11 hits, 10 misses (48%). Forced misses: McDavid PTS 3+ NO, O'Reilly PTS 2+ NO, Cissoko PTS 5+ YES, P. Williams REB 2+ YES, Okoro REB 2+ YES, K. George AST 4+ YES (E01-E06). Drawn: 4 more misses and 11 hits across nba, nhl and ncaab (E07-E21). All feature fields come from the leg's last pre-tip forward-tracker snapshot. Legs dated Dec 1 and most of Dec 2 are excluded because no tracker row (spread, gap8) exists for them.

## How to run
1. Write a decisions file: JSON object `{"E01": "keep", "E02": "drop", ...}` with one entry for every case_id in `cases.json`. Base your decision only on `cases.json`.
2. `python3 grade.py my_decisions.json` (add `--json` for machine output). The grader exits with an error if a case is missing or a value is not keep/drop.
3. Baselines are in `baselines/` (`keep_all.json`, `no_gap8.json`, `cap_ge_90.json`); their scores are in `baseline_scores.json`.

The grader (`grade.py`) is standard-library only and imports no model or builder code. It computes the keep-all and no-gap8 baselines itself from the case features.

## Scoring
Per case: a correct keep is a hit kept; a correct drop is a miss dropped.
- kept-leg hit rate = hits kept / legs kept
- misses dropped out of total misses
- hits wrongly dropped
- correct cases (correct keeps + correct drops)

## Pass rule
PASS only if all three hold:
1. the rule keeps at least 60% of the hits;
2. the kept-leg hit rate is above the keep-all baseline;
3. the rule drops no fewer misses than no-gap8.

## Caveat (blunt)
About 20 cases is a regression and sanity gate only. It cannot establish an edge: with 11 hits and 10 misses, one case moves the kept-leg hit rate by several points, and the Dec 3 shared legs were chosen because they missed. Promotion still needs the 14+ day out-of-sample test with multiple-comparison correction. The Dec 3 legs are in-sample for any rule tuned on Dec 3 (for example gap8 exclusion or a floor picked after seeing these misses), so a pass here on such a rule is circular. Note also that the pass rule is partly circular for no-gap8 itself: it is compared with its own misses-dropped count.
