# Head coach: a better conditional forecast still did not price a sale

Round 134 identified a possible dependence-model improvement, but its selected leg was only known to win retrospectively, with no timed survivor or sized sale bid. That was weak evidence for cash-out. This round drills bid-versus-hold economics on a larger saved NBA winner archive and shows how little the directional samples can tell us. Next drill: obtain actual, full-size, timestamped combo bids and independent conditional forecasts, not another recycled subgroup.

**Verdict: NOT_GO for a cash-out rule or model promotion; NEEDS_FORWARD_DATA for NBA and NFL survivor-combo economics.** The [coaching prompts](COACH_PROMPTS.md) and [preregistration](PREREG.md) were locally committed as `608a0ef76` before this round tested the data. There is no defensible threshold `k`. This round made **four descriptive economic comparisons and zero of six planned inferential tests**: four bid-drift cells were too small and both survivor-combo studies lacked eligible observations. Historical replay does not satisfy the independent OOS promotion gate.

## What the historical marks say

The fixed source is [NBA microstructure round 53](../../nba_microstructure/round_53/REPORT.md): 42 preselected 2025–26 winner events, with 41 passing saved-source checks and one excluded for venue-rule team mismatch. The **23 games** from [cash-out round 127](../round_127/REPORT.md) overlap this archive; this is broader, but not independent. The whole source and season were previously exposed, and the requested 3–5 seasons are absent. The source's book clocks, quote status, simultaneous size, execution and settlement mapping are not independently authenticated. These are pregame singles, not combinations with a completed YES leg.

Classify each side by its own bid change from 15 to five minutes before tip. A NO bid is `1 − YES ask`. For a one-contract indicative sale at the later bid, compare `bid − 0.07 × bid × (1 − bid)` against the final binary payoff; positive favors sale in hindsight. The date-cluster intervals below use only four dates and can be misleadingly narrow. Game and date intervals are descriptive bootstrap intervals, not independent validation; repeated teams, adaptive selection and source quality are not covered.

| Side and earlier-to-later bid move | Games / dates | Wins | Sale minus hold, cents per contract | 95% game CI, cents | 95% date CI, cents | Sale minus hold with exit −1¢ |
|---|---:|---:|---:|---:|---:|---:|
| YES up | 6 / 4 | 2 | +26.18¢ | [−10.23¢, +56.34¢] | [+7.98¢, +60.38¢] | +25.17¢ |
| YES down | 3 / 3 | 2 | −9.51¢ | unavailable | unavailable | −10.52¢ |
| NO up | 2 / 2 | 1 | −11.40¢ | unavailable | unavailable | −12.39¢ |
| NO down | 6 / 4 | 4 | −30.13¢ | [−60.65¢, +7.14¢] | [−64.61¢, −10.48¢] | −31.12¢ |

Neither four-date interval is reliable evidence of a population effect, even where it excludes zero; the game intervals include zero, and neither cell meets the prespecified **20 games and 10 dates** threshold. The other cells are too small even for descriptive intervals. There are 32 YES and 33 NO unchanged-bid games outside the four directional cells. Two-sided inferential tests run: **0/4**. The NBA and NFL combo tests were also unavailable, so the preregistered family had **six slots**, with missing p-values conservatively assigned 1 for bookkeeping; no actual-test BH/BY q-values exist. The wider adaptive search is uncorrected. This dataset cannot show a general drift effect in either direction.

The unrounded fee is a proxy; actual venue rounding, settlement and execution may differ. The adverse exit stress lowers the assumed sale bid by 1¢ and recomputes its fee. A separate +1¢ entry stress changes entry-based ROI but cancels from incremental sell-versus-hold; results are preserved in [results.json](results.json). [Study code](study.py) checks the committed preregistration, source hash and fixed sample; an independent decimal reconstruction passed **156 checks** ([verification](verification.json)). That check does not verify the underlying archive, execution, timing, price-level depth or bootstrap intervals.

## Scoreboard

| Sport / market | Model vs market log loss | Observed / model / entry ask | Hypothetical hold ROI at ask plus proxy fee; +1¢ entry |
|---|---|---|---|
| NBA game winner YES, 41 exposed games | Model unavailable; ask LL **0.3584** | 56.10% / unavailable / 56.56% | **−2.79% / −4.43%** |
| NBA game winner NO, same 41 games | Model unavailable; ask LL **0.3595** | 43.90% / unavailable / 44.46% | **−3.76% / −5.84%** |
| NBA/NFL survivor combos | Unknown / unknown | Unknown / unknown / unknown | Unknown: no qualifying sized combo quote |
| Other sports / market types | Not newly assessed | Not newly assessed | Not newly assessed |

The two complementary sides are the same games; the marks do not establish actual fills. Sale ROIs on the 41 indicative early-entry/late-exit positions are −5.64% YES and −7.45% NO after the proxy fees. These ratios are descriptive and include unchanged-bid cases. The historical selected Nov 13–15 reference remains n=473, observed/model/ask **89.6% / 79.8% / 90.6%**, model/ask LL **0.375 / 0.313**; it is not fresh evidence.

Round-built 750x+ paper constructs / authenticated maker prices / proven +EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts and actual payout-implied versus joint chances are unknown. Gross break-even at 750x / 1000x is **0.133333% / 0.100000%** before fees. See the [scoreboard entry](SCOREBOARD_ENTRY.md).

Next round: locate a genuinely separate unsealed history with **actual mid-slate combo YES bid depth**, preserved clock, market status, official earlier-leg finality and final outcome. If none exists, use the existing round 59 read-only forward protocol only after its independent timing, conditional forecast and fixed-roster gaps are resolved; do not treat an entry RFQ haircut as an exit price. Test NBA and NFL separately with connected-game and date dependence, both directions, actual fee rounding, ±1¢ stress, missed-slot accounting and a later independent validation. No forward cohort or collector was deployed here.

**[OURS, OPEN]** At the same calibrated conditional survivor probability, sale-minus-hold may differ in either direction after a rapid bid move because information and inventory pressure can change together. Falsify a practically meaningful effect in a separately preregistered, schedule-complete sized-bid cohort with independently timed forecasts, game/date clustering, costs and multiplicity. This round did not observe an eligible survivor or identify an independent effect of bid movement. Five-plus candidate blind spots are in the coaching file; the explicit lane-only write restriction precludes editing shared playbook or feature-universe files.

The [inventory](prior_reports_inventory.json) records byte reads and hashes of 678 prior top-level reports plus requested context; this is not a substantive individual review of all reports. No held-out sets were opened, and no frozen list, preregistration, real-bet data, protected process or app was changed. No bets, orders, RFQs, tickets, venue calls, deletions or pushes.
