# Round 016 — NBA points NO legs vs the ask by the pregame game total
Paper only. Prereg: PREREG.md, committed before scoring. Code: fetch_ou.py (ESPN pickcenter, DraftKings O/U and spread for all 381 games; ou.json) and run_r016.py (run.log, results.txt).

## Counterargument first
- **All EXPOSED.** A is the same 648 legs / 48 games (Dec 3–13) used in rounds 014–015. B is historical box scores. Nothing is held out.
- 27 LOW vs 21 HIGH games. With CIs of about ±5pp on the difference, this sample can only detect a very large effect.
- The O/U is ESPN's listed DraftKings line, which may be a near-close line rather than one captured at our snapshot time. Close enough for an "expected low-scoring game" split.

## A. Kalshi NO points legs (ask .80–.97, ≤ 4 h before tip). Season O/U median 226.5
| group | legs/games | hit | ask | y−ask pp | y−mid pp |
|---|---|---|---|---|---|
| ALL | 648/48 | .875 | .886 | −1.09 [−3.69, +1.48] | −0.15 [−2.69, +2.26] |
| LOW O/U (<226.5, median 217.5) | 367/27 | .886 | .887 | −0.12 [−3.73, +3.31] | +0.91 [−2.55, +4.29] |
| HIGH O/U (≥226.5, median 230.5) | 281/21 | .861 | .885 | −2.35 [−6.05, +1.23] | −1.54 [−5.21, +2.06] |
- **H1: LOW minus HIGH D = +2.23pp [−2.69, +7.27].** The CI spans 0.
- **H1b: slope −0.04pp per 10 O/U points [−3.33, +2.91].** Adjusted for ask band it is −0.03 [−3.24, +2.86]. That is flat.
- By O/U tercile the pattern is not monotone: low +0.5pp (25 games), mid −5.3pp (12 games), high +0.2pp (11 games). The LOW–HIGH gap comes from the middle tercile. Low-total games show no edge.
- Secondary, team implied total: tercile y−ask is −1.4 / −2.2 / +0.5pp (low/mid/high). Low minus high is −1.91pp [−7.84, +4.72], the opposite sign to the idea.

## B. Season box, synthetic high-line NO (3,526 legs / 309 games), descriptive
- NO hit rate by pregame O/U tercile: .843 / .835 / .849. Before any prices, the pregame total barely moves NO hits on lines set relative to the player's ppg. Round 015 found a strong link to the realized total (.898 → .786 by quartile), but the expected total does not carry much of it.
- 12-leg same-game hint, re-run with a new seed and 500 reps: ALL 1.142 [0.737, 1.390] (round 015 had 1.22 [0.84, 1.71]). Split by game total: LOW O/U 0.930 [0.530, 1.383] (78 games), HIGH O/U 1.106 [0.751, 1.621] (83 games). At 8 legs: ALL 0.977 [0.838, 1.195], LOW 0.989, HIGH 1.047.
- The 12-leg hint does not hold up. It shrank on re-run, it does not concentrate in low-total games (if anything it sits in high-total games, against the "slow game" story), and every CI is wide and includes 1.0.

## Verdict (preregistered rule)
**INCONCLUSIVE, with no evidence for the idea.** D is +2.23pp [−2.69, +7.27], so the lower bound is not above 0. Not FALSIFIED either, since the upper bound is above 0. The slope is flat, the tercile pattern is not monotone, and the team-total split has the wrong sign. Kalshi's prop asks appear to price in the expected game total already, and the pregame total does little even before prices.

## Ticket building
No change. Do not prefer low-total games for NO points legs. The 12-leg same-game stack hint is retired to "noise" unless the Dec 15–21 held-out revives it.

## Exposed vs held-out
Exposed: 648 Kalshi legs/48 games and 3,526 synthetic legs/309 games. Held-out: 0. Frozen forward held-out: Dec 15–21. Steps: refresh round_014 box/rows for Dec 15–21, run fetch_ou.py with those game ids, then run_r016.py pointed at the new rows. Promotions: 0.

VERDICT_SUMMARY: NBA points NO vs ask by pregame O/U (exposed): LOW−HIGH y−ask D +2.23pp [−2.69, +7.27] (648 legs/48 games), slope −0.04pp per 10 pts [−3.33, +2.91], terciles +0.5/−5.3/+0.2pp (not monotone), team-total D −1.91pp [−7.84, +4.72]; synthetic NO hit flat by O/U (.843/.835/.849); 12-leg same-game hint shrinks to 1.14 [0.74, 1.39], LOW O/U 0.93 / HIGH 1.11, not supported; INCONCLUSIVE by rule, no ticket change; held-out frozen Dec 15–21; confidence: moderate
