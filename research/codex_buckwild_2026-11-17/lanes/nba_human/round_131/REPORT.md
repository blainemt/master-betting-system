# Head coach: the alias was easy; the missing player is the real problem

Round 130's strict union caught a real source disagreement but threw out entire histories for `SAN`/`SAS`. This round fixed that exact alias and recovered more of the historical sample. The 20+ rotation signal remains small and locally positive, but the prior confidence in the inputs was too generous: a spot check against an official NBA box found a player who actually appeared but is absent from the historical file. A game can therefore pass our team checks while its player histories are incomplete. Drill an authoritative, second-level clock and roster/game-spine source next; stop treating a clean union as proof of completeness.

**Verdict: NOT_GO for promotion; NEEDS_FORWARD_DATA for economics.** The 20+ rotation-variability comparison passes this round's *local developmental* gate; the other five do not. Confidence is high in the reproduced calculations on these files, low in generalization, and unknown for an executable edge. The [preregistration](PREREG.md) was committed as `1faaa070e` before this round's outcome computations. The 2024–26 validation seasons have already been repeatedly examined. No sealed current-season outcomes or named holdout pools were opened.

## Source integrity: alias and the omitted appearance

Mapping only exact `SAN` to `SAS` in team, opponent and period-feed team fields reduces shared-game team/date/home mismatches from **82, 82, 80, 82 to zero** across the four seasons. Bad union games fall from 91/89/134/157 to 10/8/59/80 respectively; seven period-only games remain in 2024–25. History resets still follow invalid games. The [audit](audit.json) records hashes and counts; this internal agreement is not an independent complete schedule.

As a post-hoc source check, the [NBA official scorer's report for Charlotte at San Antonio on Oct 19, 2022](https://statsdmz.nba.com/pdfs/20221019/20221019_CHASAS.pdf) confirms that matchup. For all 14 Charlotte player rows present in the historical file, the recorded minutes equal the floor of the NBA's minutes:seconds; their sum is 233 minutes versus the official team's 240:00. The official box records **Cody Martin at 00:56**, but his appearance is missing from the historical file entirely. This one checked game establishes a defect, not its frequency or the source's encoding across every season. [Reproducible comparison](source_check.py), [transcribed evidence](source_check.json).

Consequently, incomplete player histories can persist undetected even with a valid-looking team game. The older training seasons' rotation shares use truncated minutes; 2024–26 clocks also have unresolved malformed-second rows, which are excluded. Availability, DNPs and settlement are unmodeled. Different inclusion and refitting mean the change from R130 is not a causal estimate of the alias correction.

## P12: previously exposed historical validation

Discovery has 42,146 conditional player appearances. Validation has **27,503 appearances, 1,838 games and 295 dates** across 2024–25 and 2025–26. Forecasts condition on an appearing player. The fixed baseline and challengers use identical .01 ridge penalties, with discovery-only residualization and standardization. Gain is baseline minus challenger log loss; intervals are 95% game-cluster bootstrap intervals. Date-cluster sensitivity and per-season counts are in [predictive.json](predictive.json).

| Next-game floor | Prior-three team-game feature | LL gain [95% game CI] | BY q, 12 slots | Local gate |
|---|---|---:|---:|---|
| 10+ points | Rotation variability | −0.000046 [−0.000145, +0.000055] | 1.000 | fail |
| 10+ points | Largest win | −0.000140 [−0.000268, −0.000010] | 0.489 | fail |
| 10+ points | Largest loss | −0.000082 [−0.000220, +0.000055] | 1.000 | fail |
| 20+ points | Rotation variability | +0.000299 [+0.000164, +0.000432] | 0.0037 | pass, developmental only |
| 20+ points | Largest win | +0.000265 [+0.000028, +0.000508] | 0.382 | fail |
| 20+ points | Largest loss | +0.000279 [+0.000074, +0.000474] | 0.127 | fail |

The 20+ rotation signal's game/date CIs were both positive, and gains were +0.000244 in 2024–25, +0.000360 in 2025–26 and +0.000070 in November 2025. Its baseline/challenger LL was .315401/.315102 and Brier .096820/.096738; observed rate was 16.45% against baseline/challenger means 16.95%/16.91%. The gain is small and does not address Kalshi prices. The ten-plus maximum-win nominal interval excludes zero in the harmful direction but BY q=.489, so it is not a corrected discovery.

Six predictive tests ran; six prespecified economic slots were unavailable and assigned p=1 in the 12-slot BH/BY family. Those q values do not correct earlier adaptive research. CIs condition on fitted parameters, do not establish causation or represent full player/team dependence, and do not cure source selection. A separate Newton-score fit reproduced all six point gains to within 1.6×10⁻¹⁰; it did not independently verify source construction or confidence intervals ([verification](verification.json)).

## Market, scoreboard and parlay readiness

This round ran **zero economic tests**: no qualifying feature-matched, independently frozen model forecasts with sized native asks and settlement were available without opening the sealed current season. Therefore NBA points model-versus-ask LL, Brier, calibration and ROI after `.07 × ask × (1−ask)` fees and +1¢ stress are **unknown, n=0**. NBA game lines and other sports were not assessed; this is not evidence they are profitable or unprofitable. Newly graded independent forward legs in the 75–<85% and 85–<95% buckets: 0 / 0. Thus the round did not meet the head coach's requirement for a real priced economic test.

This round built **0** paper 750x+ tickets; 0 maker-priced, 0 settled and 0 hits. Day-wide totals, model joint probability, fill haircut and return are unknown. Gross payout-implied break-even is 0.133333% at 750x and 0.100000% at 1000x; the model-to-break-even gap is unknown. No executable 99%-versus-50% discrepancy was established. No model was promoted and no bet, order, RFQ or venue ticket was placed.

Next: rebuild 2022–26 samples from a verifiable full NBA box source retaining sub-minute appearances and actual seconds, and independently reconcile the full dated schedule; then preregister a new fixed comparison before use. In parallel, the separate prospective gate needs pregame model custody, sized timestamped native asks, and final settlement on an unsealed future cohort. Prior exposed prices cannot substitute for that evidence.
