# Head coach: a better-looking rink number still has to beat a fair baseline

Round 68 showed that its rink adjustment made an NHL team-shot forecast worse. It did not test individual players, and neither result established a price advantage. This round checked individual shot attribution and tested player forecasts. The rink correction did not pass its pre-set two-season standard; against a general calibration correction, it also failed. Next, build complete prior-player histories and test on genuinely new, independently frozen forecasts matched to real asks. Do not keep tuning these exposed seasons.

## Player shots: NOT_GO

We sampled 60 evenly spaced completed regular-season games from each season 2021–22 through 2025–26. All **300 games** passed source checks: every skater's shot count matched the official event feed, every team total reconciled, and each shooter mapped uniquely to a game roster. The compact file contains **11,998 player-game rows**, including **2,679 zero-shot skater rows**. This is a sparse sample, not five full seasons. The home-team ID stands in for rink; it does not prove the physical venue. Goalie shots were taken from events because their boxscore shot field can be absent. [Source and checks](source_audit.json), [compact data](players.csv.gz), [extractor](collect_players.py).

Before downloading or scoring, we committed the [plan](PREREG.md) as `ea5cc4b1b`. It compares a player's prior sampled shots with that same forecast adjusted for the rink's prior-season visiting-player residual. We predict 2+ and 3+ shots only for visiting skaters who actually played; playing status is known afterward, so this is not an actionable pregame roster model. The 2025–26 replay and 2024–25 validation were already exposed in earlier work. They are not blind confirmation.

| 2+ shots | Eligible player-games / games | Player-only / rink log loss | Improvement, 95% game interval | BY q |
|---|---:|---:|---:|---:|
| 2024–25 | 877 / 60 | 0.64345 / 0.63537 | +0.00807 [+0.00042, +0.01706] | 0.235 |
| 2025–26 | 896 / 60 | 0.67614 / 0.66689 | +0.00925 [+0.00215, +0.01633] | 0.0866 |

Positive improvement means lower log loss. The original gate required corrected significance in **both** seasons, and 2024–25 did not pass. For 2024–25 the centered bootstrap test gives p=0.0564 even though the percentile interval barely excludes zero; those methods need not agree exactly. The 3+ intervals cross zero in both seasons. The four prespecified tests ran, with BH and BY applied to that four-test family. Date-cluster intervals for 2+ were [+0.00030, +0.01701] and [+0.00202, +0.01639]; the sampled games happen to fall on 60 dates each year. [All metrics and code](player_results.json).

The simple baseline was too high: in 2025–26 it predicted **51.50%**, the rink version **48.90%**, and **41.63%** of these player appearances reached 2+. That raised a more basic question: is the rink version merely shrinking a generally high forecast?

## A tougher control: NOT_GO

After seeing the first results, we committed a [separate control plan](PREREG_v2.md) as `7c9c24e66` before calculating it. It replaces the player-only baseline with a **leaguewide correction learned from prior seasons**, then compares that with the individual rink adjustment. This is a post-observation diagnostic, not an independent replication.

| 2+ shots | Global / rink log loss | Global minus rink, 95% game interval | BY q |
|---|---:|---:|---:|
| 2024–25 | 0.63967 / 0.63537 | +0.00429 [−0.00276, +0.01259] | 1.00 |
| 2025–26 | 0.66466 / 0.66689 | −0.00222 [−0.00839, +0.00357] | 1.00 |

Both intervals include zero, and the sign reverses. The 2025–26 global forecast averaged **48.53%**, still above the **41.63%** observed. The four planned follow-up tests ran; BH and BY cover those four, not the much larger research program. This does not prove why the correction helped the weak player-only baseline, or that scorekeepers caused any difference. Repeated players, sampled games and uncertain physical rink identities limit generalization. Bootstrap intervals hold the estimated correction fixed and do not capture its estimation uncertainty. [Control results](player_global_results.json) and [code](test_global.py).

There are no independently custodied prequote player forecasts matched to native asks, displayed size and final settlement. Model-versus-ask log loss, fee-adjusted ROI, 1¢ stress and actual fill haircut are therefore unavailable. **Economic verdict: NEEDS_FORWARD_DATA.** Nothing was promoted or wired.

## Existing forward tests

At **8:50 PM PT Nov 28**, the read-only [collector inventory](status_fast.json) showed **zero stored grades** for W1 and S1, and **zero N1b signals or 30-minute follow-ups**. The local copy of `report_status.py` was run with a read-only database connection and writes only in this round; its displayed quote moves are not verified CLV.

We also extended the prior partial exact-ticker [settlement reconciliation](reconciliation.json) for the same Nov 25–Nov 28 **5:24 PM PT** cohort: **2,108 prior receipts reused, 300 additional tickers queried, 433 still unqueried**. Some previously queried markets remained unresolved and were not re-queried. These are overlapping, selected provisional records; they do not prove fills or complete eligibility and settlement checks.

- **Wind W1a / W1e / W1a2:** NFL matched 2/2, 2/2 and 1/1; CFB matched 1/2, 1/1 and 1/2. **W1m:** NFL 27/32 rungs in two games and CFB 18/36 in two games. Indicative fee-proxy ROI was +58.82% and +3.69%, or +55.85% and +1.52% at 1¢ worse. Related rungs are not independent; the frozen gate requires at least **40 windy games per sport**, plus its other conditions. **NEEDS_FORWARD_DATA.**
- **NBA S1L:** 2,264 matched rungs / 24 games; model versus midpoint log loss **0.459745 vs 0.459551**, difference **+0.000194** [−0.001008, +0.001318] by game. Model mean **41.27%**, midpoint **41.41%**, observed **41.96%**. The 150-leg count alone does not cure missing settlements or other checks; midpoint is not an executable ask. **NEEDS_FORWARD_DATA.**
- **NBA S1P:** 7 wins in 18 matched picks / 10 games; indicative fee-proxy ROI **−21.99%** [−50.72%, +15.01%] by game, or **−23.60%** with 1¢ worse price. Missing outcomes and execution checks prevent a final verdict. **NEEDS_FORWARD_DATA.**
- **N1b:** zero signals / zero verified 30-minute follow-ups versus the 100-signal threshold. **NEEDS_FORWARD_DATA.**

The fee proxy is `0.07 × price × (1 − price)`; actual fee rounding and execution are not established. Rungs, dates and players overlap, and these matches should not be summed as independent trials.

## Parlay readiness and next drill

This round built **0** paper 750x+ combinations, observed **0** maker prices and settled **0/0**. Whole-day counts, joint model probability and fill haircut are unknown. Gross break-even chances are **0.1333% at 750x** and **0.1000% at 1000x**, before costs; the model-to-break-even gap is unknown. No newly independent graded legs fall in the 75–<85% or 85–<95% buckets. The [scoreboard entry](SCOREBOARD_ENTRY.md) separates available sport and market results. [Five ranked ideas and an open claim](IDEAS_AND_CLAIM.md) are retained locally because shared catalog and playbook files are outside the round's allowed write scope.

Next, collect complete recent-season skater histories with dated physical venues and pregame rosters, then freeze a league-calibrated player forecast **before** capturing same-side native asks and size. Establish rules and settlement before judging paper ROI. In parallel, the collector owner should finish settlement reconciliation and repair the forward grader; the protected collector was running and was not changed.

Firecrawl used **0 credits** this round; live remaining was **59,316 at 8:50 PM PT**, above the 15,000 reserve and subject to concurrent use. The NHL data came from free official public endpoints. No bets, orders, RFQs or exchange tickets were placed. The 2026–27 holdout and named sealed pools were not opened.
