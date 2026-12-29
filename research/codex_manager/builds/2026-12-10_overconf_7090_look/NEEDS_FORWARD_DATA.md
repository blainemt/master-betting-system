# NEEDS_FORWARD_DATA

As of December 10, 2026, 9:25 p.m. PT, the registered first-look gate is not met. I recorded settlement and coverage counts only. No hit rates, reliability estimates, market or side outcome breakdowns, log-loss or Brier comparisons, confidence intervals, Holm tests, or score verdict were computed.

## Counts at the cutoff

- The prospective cohort contains 18,724 captures across seven PT dates, December 4–10. There are 14 distinct sport-date slates.
- In raw model-p `[0.70, 0.90)`, there are 3,787 captured sides: 3,323 settled binary sides with a valid recalibrated probability, 415 pending sides, and 49 `void_unclassified` sides.
- In raw model-p `[0.80, 0.90)`, 1,823 binary sides are settled.
- The cohort covers 81 captured games. All captured sides are graded or classified for 76 games; five games still have outstanding captures.

The settled-side minimums are met (500 in `[0.70, 0.90)` and 80 in `[0.80, 0.90)`). The 30-slate minimum is not met: 14 of 30. The all-games-settled-or-excluded condition is also not met: five games have outstanding captures. Therefore the registered look remains planned and unscored.

## Projected gate date

The observed pace is two captured sport-date slates per PT date. At that pace, 16 more slates require eight more capture dates, December 11–18. The projected earliest gate date is **December 19 PT**, after the December 18 slate has finished and its settlements are available. This is a projection; missed captures, late games, or settlement delays can move it later.

## Exposed candidate frozen for later use

`CANDIDATE_70_90.json` contains a separate proposed global haircut fit on 2,274 binary historical rows from the frozen training file, all exposed before December 4. It is explicitly labeled `proposed_exposed_only`. It is not a forward score, does not change the existing registered scorer or captured recalibrated probabilities, and is not evidence for promotion.
