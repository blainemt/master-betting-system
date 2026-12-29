# Round 27828 — NHL assist-count distribution

## Head coach

R27827 improved an exposed scorer study against a simple baseline but had no matched ask and required post-inspection player exclusions. That is not evidence of an executable edge. The repeated historical comparisons remain vulnerable to adaptive selection, source defects and retrospective participation. A substantive individual critique of every earlier round remains unfinished. The [preregistration](PREREG.md) considered six ideas and selected the idea bank's heteroscedastic count equation for assists; no other idea was tested this round.

## Walk-forward result

On **5,953 appearances in 1,954 games by 47 historically selected players**, the fixed negative-binomial candidate did not improve either outcome at Holm-adjusted 5% significance. The sample includes 3,047 appearances in 2023–24 and 2,906 in 2024–25. The mean is calculated from up to 20 earlier player appearances; the two distributions use the same smoothed mean, so this tests a fixed dispersion assumption, not an estimated coefficient. Earlier games within an evaluation season update later forecasts. This is source-exposed historical data with chronological prediction, not a blind prospective holdout.

| Event | Score | Poisson | Negative binomial | Candidate − baseline | Game-clustered 95% CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 1+ assists | Brier | .244006 | .245168 | +.001162 | [−.000107, +.002391] | .2695 |
| 1+ assists | Log loss | .682641 | .685500 | +.002859 | [+.000200, +.005439] | .1848 |
| 2+ assists | Brier | .104514 | .104468 | −.000047 | [−.000261, +.000166] | 1.0000 |
| 2+ assists | Log loss | .363782 | .362443 | −.001340 | [−.002479, −.000198] | .1728 |

Lower loss is better. Intervals are unadjusted percentile intervals from 5,000 whole-game bootstrap draws; p-values are Holm-adjusted across the four registered comparisons. An interval excluding zero alone does not meet the adjusted test. Resampling games does not account separately for repeated players, dates, source selection or the larger adaptive research search. For 1+, candidate mean **38.91%** versus **44.35%** observed; for 2+, **13.32%** versus **12.13%** observed. The 70–90% candidate band contained just six 1+ forecasts (71.19% mean, four hits) and no 2+ forecasts, far too few to assess calibration.

Three players were quarantined because earlier source inspection found impossible goal/shot records, including a test-season record. That post-inspection exclusion can bias this selected sample and does not establish that the remaining feed is error-free. Earlier rink-study game IDs were excluded from scoring, while they could supply prior history. The R27827 goal study shares these games but tests a different event; its results are not independent of this study. Actual appearances were known retrospectively, so these scores are conditional on participation. No timestamp-matched Kalshi asks, fees, depth, fill or settlement validation are available: market log loss, ask ROI and executable value are unknown. Nothing is promoted or wired live.

## Custody and scoreboard

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/NHL_R27828_ASSISTS_LOOK.jsonl) were committed as `7ae92b77e` before scoring, and the implementation and two synthetic tests were committed as `262c7cecb`. The [scored record](../../codex_manager/look_ledger/NHL_R27828_ASSISTS_SCORED.jsonl) and [full metrics](results.json) record this as the family's first look. Tests cover prior-only history, minimum-history boundary, exclusion, ambiguous same-day rows and finite scores; they do not verify real-world feed availability. Source hashes were checked before and after scoring. Reproduction would rescore the registered look, so the script intentionally refuses to rerun when the scored record exists.

NHL player assists, paper historical only: scores and calibration above; market score and ask-based paper ROI unavailable. No priced 750x+ paper ticket, joint probability, fill-adjusted EV or new paper hit was produced. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x, before costs. The requested broader consolidation and regrading of every settled real/paper leg were not performed in this single-item research round; no claim is made that the aggregate scoreboard is current.

The as-of coefficient protocol remains unfit under its unchanged 30-slate and coverage gates, and was previously formally reported; it was not waived or retired here. The clock comparison, player-line reliability proposal and NHL v2/v3 work were completed in R27761, alt-line lane R74, and R27760 respectively. No fwd_dec3 gate check, sealed outcomes, live database, protected process, real-bet data or placement code was accessed; no orders or bets were placed. Disk had approximately 24 GiB free, below the 25 GiB trigger; this round created no bulky derived files to compress and did not delete files.
