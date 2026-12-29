# Round 015 — Same-game stacks of NBA points NO legs: joint hit vs product of prices (IDEA-355)
Paper only. Prereg: PREREG.md, committed before scoring. Code: run_r015.py (run.log, results.txt/json) and combo_markup.py (combo_markup.log). Inputs: round_014 rows and box.jsonl.

## Counterargument first
- **Everything is EXPOSED; nothing is held out.** A reuses the round 014 nights (48 games, Dec 3–13). B is historical box scores (309 games, Oct 20–Dec 14). They were never used for this question, but the games were already played.
- B uses synthetic lines (the next multiple of 5 that is ≥ ppg + 5), not real Kalshi prices. It measures correlation, not edge versus the market.
- A has only 47–48 games, so its CIs are ±10–30%.
- K=12 in B uses only games with ≥ 12 qualifying players (161 of 309). The cross-game control draws from all games, so the K=12 comparison has some selection mismatch. CIs at K=12 are very wide.
- The combo price check could not be scored. Only 6 of 105 real combo fills had every leg priced in the tracker within 3 h before placement, and none had NBA points NO legs.

## A. Kalshi legs (one leg per player, rung with ask closest to .90): 576 legs / 48 games / 10 dates
Hit .892, ask .892, mid .884.
| K | games | joint hit / Π ask (same game) | / Π mid | same-game vs cross-game BOOST |
|---|---|---|---|---|
| 3 | 48 | 0.993 [0.908, 1.079] | 1.023 [0.934, 1.111] | 0.988 [0.955, 1.035] |
| 5 | 48 | 0.989 [0.839, 1.131] | 1.039 [0.882, 1.190] | 0.993 [0.920, 1.054] |
| 8 | 47 | 1.021 [0.760, 1.290] | 1.106 [0.825, 1.402] | 1.052 [0.867, 1.168] |
On these nights, same-game stacks hit at about the ask product. The cross-game control was the same (R_cross 0.97–1.01 vs ask), so this slice shows no same-game boost beyond noise.

## B. Season box scores, synthetic high-line NO (3,526 legs / 309 games, hit .842, median cushion +7.2)
BOOST = joint hit of same-game stacks / joint hit of cross-game stacks drawn from the same leg pool.
| slice | K=3 | K=5 | K=8 | K=12 |
|---|---|---|---|---|
| ALL, both teams | 1.002 [0.951, 1.056] | 1.000 [0.921, 1.083] | **0.997 [0.866, 1.148]** | 1.221 [0.838, 1.708] |
| Oct 20–Nov 16 | 0.990 [0.954, 1.054] | 0.974 [0.907, 1.072] | 0.996 [0.812, 1.178] | 1.537 [0.772, 2.341] |
| Nov 17–Dec 14 | 1.003 [0.952, 1.062] | 1.008 [0.922, 1.104] | 1.011 [0.845, 1.169] | 1.158 [0.637, 1.732] |
| same team only, ALL | 1.010 [0.956, 1.065] | 1.041 [0.938, 1.159] | – | – |
- Mechanism (descriptive): the NO hit rate falls with the realized game total, by quartile .898 / .854 / .821 / .786. A low-scoring game helps every NO, which pushes toward positive correlation. Teammates share a fixed pool of points, which pushes the other way. At K ≤ 8 the two cancel to about independence.

## Combo pricing
Not scoreable from fills (0 NBA points NO combos with priced legs). The one reference point is from the Ideas OT736F study, not recomputed here. OT736F's payout implied 4.69% against an ask product of 4.02%, a markup of about 1.17×. Kalshi charged about 17% over the independent ask product on that stack. Even a real ~1.0–1.05 correlation boost would not cover that.

## Verdict (preregistered rule)
**INCONCLUSIVE, leaning toward no boost.** Not SUPPORTED: no K ≥ 8 BOOST has a CI lower bound above 1 in either half. Not FALSIFIED: the K=8 upper bound is 1.148, above 1. At K = 3, 5 and 8, same-game points NO stacks hit like independent legs, with every point estimate between 0.97 and 1.05. The K=12 point estimate of 1.22 is the only hint of a boost. Its CI is wide and selection-affected, so it is a watch item, not a finding.

## OT736F / ticket building
No change. Stacking many NO points legs in one game neither helps nor hurts the joint hit rate at K ≤ 8, so the parlay behaves like the product of its legs. Together with r013 (12 legs at about 0.74× the ask product), r014 (no cushion edge) and the ~1.17× combo markup, the conclusion stands: a ~3–5% priced 28-leg stack is about a 3–5% (or lower) real chance.

## Exposed vs held-out
Exposed: 576 Kalshi legs/48 games (A), 3,526 synthetic legs/309 games (B), 6 combos (unusable). Held-out: 0. Frozen forward held-out: Dec 15–21 legs. Steps: (1) refresh box with round_014/fetch_box.py 2026-12-21, (2) run_r014.py --from 2026-12-15 --to 2026-12-21, (3) python3 run_r015.py round_014/rows_2026-12-15_2026-12-21.csv. Primary read is A K=8, focusing on K=12 if enough games. Promotions: 0.

VERDICT_SUMMARY: same-game NBA points NO stacks ≈ independent (exposed): Kalshi legs K=8 joint/Πask 1.021 [0.760, 1.290], same/cross BOOST 1.052 [0.867, 1.168] (47 games); season box K=8 BOOST 0.997 [0.866, 1.148] (300 games), both halves ~1.0; K=12 1.22 [0.84, 1.71] watch item only; NO hit falls with game total (.898→.786); combo markup not scoreable (OT736F ref ~1.17×); INCONCLUSIVE by rule, no ticket change; held-out frozen Dec 15–21; confidence: moderate
