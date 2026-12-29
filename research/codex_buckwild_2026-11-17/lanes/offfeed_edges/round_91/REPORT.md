# Head coach: the last scorekeeper test did not deliver a usable player edge

Round 90's arena block result missed its preset threshold and did not predict a player prop. Stop treating arena patterns as a bet. This round tested a missing input for NHL player shots: how many shots the opponent allowed in earlier sampled games. The fixed adjustment did not improve the forecast. Next drill: acquire complete player histories, confirmed pregame rosters and timestamped player-shot asks; do not keep tuning these same exposed seasons.

## Verdict: NOT_GO for this fixed historical adjustment

The [preregistration](PREREG.md) was committed as `75460f018` before the outcomes were calculated. It uses only earlier sampled games to estimate player shot rate and opponent shots allowed, compares the normal direction and its reverse, and evaluates 2+ and 3+ shots. A positive log-loss gain means the adjustment improved prediction. In 2024–25 there were 6,131 player appearances in 180 games; in 2025–26 there were 6,060 in 180 games. The 2025–26 figures below are a chronological replay, but both years have been exposed in prior research.

| Shots floor / adjustment | 2024–25 gain | 2025–26 gain [95% game interval] | 2025–26 BY q |
|---|---:|---:|---:|
| 2+ / same direction | −.000761 | −.000032 [−.001743, +.001613] | 1.000 |
| 2+ / reverse | −.002300 | −.003100 [−.004915, −.001299] | .0174 |
| 3+ / same direction | −.000695 | −.000128 [−.001748, +.001486] | 1.000 |
| 3+ / reverse | −.002392 | −.002997 [−.004793, −.001284] | .0174 |

The adjusted forecast missed the fixed improvement rule for every case. The small BY values for the reversed adjustment identify **worse** forecasts, not an edge. In 2025–26 the 2+ baseline / same-direction log loss was .644277 / .644309, Brier .225956 / .225888, and observed / baseline / adjusted rates 42.79% / 49.12% / 49.19%. At 3+ the corresponding loss was .490692 / .490821, Brier .159273 / .159358 and rates 22.31% / 25.95% / 26.07%. Eight comparisons ran; BH and BY use the preregistered 12-test local family, with four unavailable economic comparisons set to p=1. This does not correct for the much larger adaptive research history. [Code and all results](results.json); [independent arithmetic reconstruction](verification.json) matched the four later-season scores and counts using the same source, not independent raw NHL data or intervals.

The data contain 899 sampled games from 2021–26, not complete game histories. Players qualify only if they actually appeared, which is known after the game. Team tactics, goalie, team composition, rink attribution and shared prior histories can affect the result; resampling games does not capture all team, player, date and rink dependence. The baseline was overconfident. Confidence is **high** that this exact rule missed its stated gate, **low** about generalizing to a stronger complete-history model, and **unknown** about any priced edge. It is not a causal scorer-bias test. No player-side model probability was independently frozen before a matching native ask with depth and settlement, so model-versus-ask log loss, calibration, fee-adjusted ROI and +1¢ ROI are **unknown**. No feature is promoted.

## Existing forward paper: NEEDS_FORWARD_DATA

The existing status report ran through a [round-local read-only wrapper](refresh_status.py); at 12:31 PM PT it shows internally graded / recorded W1 0/16, W1e 0/22, W1a2 0/15, W1m 0/261, S1P 0/24 and N1b 0/0. The unmodified status program would open the collector database writable and overwrite a shared status file, outside this round's scope. Zero internal grades do not establish that games are unsettled; the later 24th S1P entry has not been reconciled here. Saved price movement is not authenticated CLV.

The following are **older overlapping public-settlement matches**, not new independent grades or proven fills: W1 late under NFL 2/2 and CFB 9/13, fee-inclusive-cost ROI +95.16% and +32.80% (CFB 95% game interval [−12.88%, +78.12%]), +1¢ +91.42% and +30.30%. W1e early under NFL 2/2 and CFB 10/19, older ask-only ROI +81.97% and −0.64%; +1¢ +78.67% and −2.53%. W1a2 adjusted NFL 1/1 and CFB 9/13, old ask-only ROI +85.39% and +33.94%; +1¢ +81.97% and +31.33%. W1m NFL 27/32 rungs in two games and CFB 115/212 in 13 games, old ask-only ROI +58.82% and +9.29%; +1¢ +55.85% and +7.08%. Rungs within a game are dependent. Each sport requires at least 40 eligible windy games and all original conditions.

S1L previously matched 2,611 rungs in 25 NBA games: adjusted/midpoint log loss .460480/.460415, difference +.000065 [−.001107, +.001187] by game; actual/model/midpoint 42.05%/41.82%/41.94%. Its raw count exceeds 150, but eligibility and scalar settlement still need verification; midpoint is not an executable ask. S1P previously reconciled 10 wins in 23 picks across 12 games, old fee-proxy ROI −10.70% [−38.67%, +25.30%], −12.57% at +1¢, model/ask log loss .61848/.60004. It needs 150 eligible legs. N1b has zero signals and verified 30-minute follow-ups versus 100; N1c has no independently authenticated first-public goalie signal paired with an exact-side quote versus 60. Their CLV remains unknown. See [scoreboard](SCOREBOARD_ENTRY.md).

## Next work and operations

Build the full prior-only NHL player and opponent histories, record expected availability before quotes, and collect actual SOG contract side, quote time, displayed size and settlement. Five ranked new source ideas and an open claim are in [the local handoff](IDEAS_AND_CLAIM.md); the shared catalog and playbook are outside this round's write scope. This round built 0 paper 750x+ combinations, obtained 0 maker prices and settled 0/0. All-source daily counts, model joint chance and actual fill haircut are unknown. Before fees, break-even is .133333% at 750x and .100000% at 1000x; the model gap is unknown. New independently graded 75–<85% / 85–<95% legs: 0/0.

Firecrawl used **0 credits**; live balance was **56,864** at 12:31 PM PT, above the 15,000 reserve and subject to concurrent use. No pages were fetched. The collector was alive and untouched. No orders, RFQs, bets, exchange tickets or pushes; no protected holdout was opened.

A local Git race occurred when an outdated private index was committed after other lanes moved HEAD. Commit `75460f018` unintentionally reverted unrelated tracked paths in the Git tree; the working files were not removed. Corrective commit `9bb4d7429` restored all 26 affected paths while preserving subsequent changes. The affected lane directories match their pre-error tree; the shared append-only files were merged with newer commits. Both commits remain in local history. Future commits use a current-HEAD tree and atomic compare-and-swap.
