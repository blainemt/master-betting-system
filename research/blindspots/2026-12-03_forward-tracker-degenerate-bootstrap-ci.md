# Forward tracker bootstrap CIs are degenerate on near-perfect segments (floor-80 "edge" is not significant)

Date: 2026-12-03 5:40 AM PT (Blindspots pass 49)
Responsible: Forward Tracker (grader.py owner); Strategy Lab and Risk & Bankroll as consumers of floor-test numbers
Confidence: high (statistical flaw, re-derived); money at stake: moderate now (cash ~$2.71), high once a floor is picked for scaling

## Claim
research/forward_tracker/report_2026-12-0{2,3}.md prints game-clustered percentile-bootstrap CIs that exclude zero for
segments with 0 or 1-2 misses over 6-13 games. With every resampled game a win, the hit rate has zero bootstrap variance, so the
CI only reflects variation in the ask. The table reads as a significant edge where none is shown.

## Evidence (report_2026-12-03.json, 146 graded legs, 13 games)
| segment | n | games | hit | ask | bootstrap hit-ask CI | exact (Clopper-Pearson) lower - ask, legs as independent | same, n = games |
|---|---|---|---|---|---|---|---|
| floor 80 | 78 | 13 | .949 | .889 | [+.026, +.103] | -.015 | -.214 |
| model_floor 80 | 74 | 13 | .946 | .874 | [+.022, +.120] | -.007 | -.204 |
| price .90-.95 | 33 | 13 | 1.000 | .919 | [+.075, +.084] | -.025 | -.166 |
| price .95+ | 7 | 6 | 1.000 | .953 | [+.043, +.050] | -.362 | -.412 |
| model .90-.95 | 21 | 10 | 1.000 | .928 | [+.059, +.084] | -.089 | -.237 |
| price .80-.85 | 22 | 8 | .909 | .817 | [+.031, +.185] | -.109 | -.305 |

The exact bound treating legs as independent is the most generous possible, and it still crosses zero for every row. The
pnl_ci column has the same flaw (floor 80: [+.019, +.096]). Also, nightly_deep_2026-12-03/REPORT.md line 19 states the 146
rows are a selected post-slate seed import, not a prospective test. So the CI is degenerate, and the sample is selected.

Contrast: R4 (n 850) found NHL points NO at .90-.98 hits .844 vs ask .949. Thirteen all-win games at .90+ cannot overturn that.

## Reproduction
python3 with scipy: for each segment in report_2026-12-03.json with hit_minus_ask_ci[0] > 0, compute
beta.ppf(.025, k, n-k+1) - ask with (k, n) at the leg level and at the game level (k = hit*games). Script is inline in the
pass-49 log entry; no data/ access needed.

## Concrete test / fix
1. grader.py: when a segment has 0 misses (or fewer than 3 missed games), print "n/a (too few misses)" instead of a bootstrap CI.
   Better: report a cluster-aware exact or Bayesian bound (Beta(0.5,0.5) on game-level hit share), or a bootstrap of a
   Beta-smoothed hit rate.
2. Acceptance: re-run on report_2026-12-03 inputs. The floor 80, model_floor 80, and .90-.95 rows must no longer show a CI that
   excludes zero.
3. Strategy Lab / Risk: do not cite forward-tracker floor or price-band CIs as evidence for the Dec 3 floor choice until the
   tracker has prospective rows from 30+ games and at least 5 missed games per segment.

