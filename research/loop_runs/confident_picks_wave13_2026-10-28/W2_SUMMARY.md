# Wave13 W2 — NO / under placeable scoring

Expanded `engine/placeable.py` to consider explicit captured Kalshi prop asks from master quotes, including NBA/NHL unders, independently of scheduled picks and ladder availability. Latest observation identity includes player, event, market, side and line. Missing asks, missing players, ambiguous integer thresholds and post-start captures remain excluded. Existing ladder NO sides continue to use their captured NO ask and exact under model probability; calibrated display probabilities remain authoritative. Added side/contract-side scoring and admission counters.

Read-only audit: `W2_research.json`, as of 2026-10-28 19:10 UTC, current cached model artifacts. Network disabled; both databases opened read-only in transactions. Counts are candidate observations, potentially overlapping across sources, not unique executable contracts or live tickets.

| PT date / cohort | Scored | Model >=89% | Ask <=90c | Both | Both + <=15pp gap | Full admission |
|---|---:|---:|---:|---:|---:|---:|
| Oct 28 NBA under / NO props | 1,985 | 14 | 1,518 | 0 | 0 | 0 |
| Oct 28 NHL points under / NO | 210 | 95 | 145 | 31 | 28 | 0 |
| Oct 28 all scored sides | 4,489 | 135 | 3,802 | 31 | 28 | 0 |
| Oct 29 all scored sides | 390 | 84 | 324 | 22 | 20 | 0 |

The 31 Oct 28 threshold intersections are already reachable via the existing NHL points ladder NO path; this change does not claim incremental qualifying cached rows. Direct prop quote inventory has zero explicit asks at the audit cutoff, so the newly supported source adds zero rows in this cache. No midpoint, American price, or 1-YES price was substituted. NHL goals has 461 candidate observations without a cached model. NBA/NHL game models remain retired. Oct 29 scored props are NFL only.

All 28 Oct 28 numeric qualifiers fail confirmed starter/lineup evidence, as do all 20 Oct 29 numeric qualifiers. Full admission remains zero. Model >=89%, ask <=90c, <=15pp model/ask gap, lineup/starter, back-to-back and blowout rules are unchanged. No orders or pushes.

Validation: `python3 -m pytest -q tests/test_placeable.py tests/test_parlay_rules.py tests/test_top_lists.py tests/test_live_placeable.py tests/test_tail_runtime.py` — **83 passed**. New parametrized NBA/NHL fixtures demonstrate an explicitly priced under reaching admission at model 89% / ask 88c without a ladder, while missing asks and missing player identities remain excluded. Existing ladder tests verify captured NO pricing and under selection; threshold boundary and calibrated-probability tests remain passing.
