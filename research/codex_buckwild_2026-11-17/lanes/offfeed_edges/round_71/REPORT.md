# Head coach: round 70 settled the paperwork, not the betting question

Round 70 recovered settlement records but found only four matched early-versus-late games. Its NHL goalie pages had no independently verified news time. The drill this round was to compare both sides of the same windy-game market and check the price receipts. The comparison is still far too small to prove an edge, and the saved prices were already several minutes old. Next, capture fresher quotes and independently timed goalie news.

## Windy unders versus overs: NEEDS_FORWARD_DATA

The [plan](PREREG.md) was committed as `59018e279` before this calculation. These are the same exposed Nov 25–28 paper records studied in earlier rounds, not a new blind test. Each comparison buys one under and one over on the exact same market, using the respective saved asks and a fee proxy. Positive difference means the under earned more net dollars per contract; it does not establish that either side was profitable going forward.

| Sport | Settled games | Under wins | Under / over ROI at saved ask and fee | Under minus over net per contract | 95% game interval |
|---|---:|---:|---:|---:|---:|
| NFL | 2 | 2 | +98.50% / −103.35% | +$1.025 | +$0.960 to +$1.090 |
| College football | 11 | 7 | +22.66% / −31.64% | +$0.275 | −$0.283 to +$0.825 |

At one cent worse on each side the under / over returns were **+94.57% / −103.28%** for NFL and **+20.28% / −32.96%** for college. On college unders alone the game-bootstrap ROI interval was **−32.12% to +77.67%**. Two-game NFL intervals are misleadingly narrow: both games won, so the bootstrap cannot reproduce losses that did not occur. Those intervals are descriptive only, not evidence of certainty. The original W1 gate requires at least **40 windy games per sport**, as well as its other frozen conditions. Neither sport qualifies.

The two preregistered exploratory bootstrap calculations ran, with BH/BY over the two-sport family. College gave raw p=.353 and nominal BY q=.530. The NFL bootstrap gave p=.0001 and nominal BY q=.0003, but this is a **degenerate two-game bootstrap**, not credible significance; the family correction also inherits that invalid p-value. We make no inferential claim from either q-value. These observed, selected games are already exposed, prices may have changed, and game-level bootstrap uncertainty ignores selection and other common shocks. [Reproducible pairs and calculations](wind_sides_results.json).

## Could the paper prices actually be bought?

All **13/13** pairs match the exact saved market and the saved YES and NO asks. Their underlying snapshots preceded entry by **5 minutes 1 second to 38 minutes 11 seconds**. All 13 had positive stored YES ask and YES bid sizes, but the meaning and continued availability of those sizes are not verified, and the dataset does not store NO ask depth directly. A price from a prior snapshot is not evidence it remained available. [Quote audit](quote_audit.json). No fill, fee rounding or usable execution is established; apparent ROI is indicative only.

## Forward tests: still below the decision bar

The reconciled cohort ends Nov 28 at **5:24 PM PT**; these results are reused from round 70 and are not independent new data. The local read-only [status refresh](results/STATUS.md), run Nov 28 at **10:13 PM PT**, still shows zero grades in the collector database. Its generic price-move figures are not verified CLV.

| Test and sport | Previously matched paper results | Saved-ask ROI with fee proxy | At 1¢ worse |
|---|---:|---:|---:|
| W1a late windy under, NFL / college | 2/2 / 7/11 games | +98.50% / +22.66% | +94.57% / +20.28% |
| W1e early windy under, NFL / college | 2/2 / 10/18 games | +81.97% / +4.82% | +78.67% / +2.82% |
| W1a2 adjusted wind, NFL / college | 1/1 / 7/11 games | +85.39% / +22.66% | +81.97% / +20.28% |
| W1m model rungs, NFL / college | 27/32 in 2 games / 97/181 in 11 games | +58.82% / +6.12% | +55.85% / +4.00% |
| NBA S1P scorekeeper picks | 8/21 in 11 games | −20.95% | −22.63% |

Repeated W1m rungs in the same game are dependent. Game-clustered ROI intervals from the prior reconciliation were **−32.12% to +78.00%** for college W1a and **−46.51% to +9.80%** for S1P. S1P requires the full original scorekeeper gates; 21 picks are insufficient evidence of a useful strategy.

S1L scored **2,505 rungs in 24 games**, model/midpoint log loss **0.459918 / 0.459574**, model-minus-mid **+0.000344** [−0.000740, +0.001392] by game. Model/mid/actual averages were **41.92% / 42.00% / 42.36%**. This is a midpoint comparison, not an executable ask. The 150-leg minimum alone does not resolve 74 nonbinary scalar results excluded from S1L, mapping, repeated rungs or missing execution evidence; no S1 verdict is justified. For S1P only, model/ask log loss was **0.62461 / 0.59758**, Brier **0.21728 / 0.20456**, and hit/model/ask were **38.10% / 50.86% / 46.14%**. Model-minus-ask log-loss interval was [−0.00547, +0.05008].

N1b has **0 signals and 0 verified 30-minute follow-ups**, against 100 signals required. CLV is unknown. None of these forward strategies is certified; the reused receipts contain **2,841 queried tickers**, including **95 final scalar** results whose payout was not guessed. Future-at-cutoff entries were excluded. See [round 70 reconciliation](../round_70/reconciliation.json) for denominators and exclusions.

## Goalie source: page changes are not news timestamps

Built a [receipt-to-receipt status-change extractor](goalie_transitions.py) for the existing NHL goalie page data. Across **35 pages**, it found **730 recognized player observations**, **99 provisional page/player identities**, and **52 observed status changes**, including **43 to confirmed**; nine pages had no recognized matchup. [Output](goalie_transitions.json). These observations can repeat a game and do not verify goalie-team assignment, first public announcement, prior market expectation or usable market prices. Therefore there are **0 validated N1c signals**, no measured CLV and no economic test from this source. The prior round 52 matched quote snapshots for only four games and could not establish news chronology; this round did not reclassify them as signals.

Next round: obtain a separately timestamped first-public source and expected starter, map each goalie and game to the exact market, and freeze simultaneous, sufficiently deep asks before assessing the next 30-minute movement. For W1, independently record and recheck the ask at the actual paper decision time, complete scalar settlement mapping, and collect more games rather than repeatedly tuning this exposed cohort. Five ranked ideas and a falsifiable claim are in [the local handoff](IDEAS_AND_CLAIM.md). Shared catalog, playbook and shadow-feature tables were outside this round's allowed write scope; nothing was promoted.

## Parlay readiness and resources

This round built **0** paper 750x+ combinations, received **0** maker prices and settled **0/0**. Full-day counts, joint probability and fill haircut are unknown. Before costs, break-even is **0.1333% at 750x** and **0.1000% at 1000x**; the model-to-break-even gap is unknown. No newly independent calibrated legs were verified in the 75–<85% or 85–<95% bands. [Scoreboard entry](SCOREBOARD_ENTRY.md).

Firecrawl used **0 credits** this round; live remaining was **59,160 at 10:13 PM PT Nov 28**, above the 15,000 reserve and subject to concurrent use. The collector was running and was not edited. No bets, orders, RFQs, exchange tickets or pushes. The named sealed pools and historical 2026–27 holdout were not opened.
