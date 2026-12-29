# Head coach: round 77 kept tuning a flawed player sample

The last opponent adjustment made NHL shot forecasts worse and relied on a list of players known after games. That is not a pregame edge. This round tested a different rink statistic against a simpler team forecast. Both adjustment directions made it worse. Next drill: obtain complete player histories and pregame rosters, then test a freshly frozen player prediction against a simultaneous native ask and size. Do not tune these same seasons until they appear to work.

## NHL visiting hits: NOT_GO for these fixed rink adjustments

We committed the [plan](PREREG.md) as `3656c21aaebfc273469790ce75a40e94cc9bd098` before running the test. The index compares a visiting team's hits at each rink with its own rate at other rinks, using earlier seasons only. It does not prove that the scorer caused any difference. We predicted whether the visiting team would record 20+ or 30+ hits, then tried the rink multiplier in both directions. Lower log loss is better; the gain below is baseline loss minus adjusted loss, so negative means the change hurt.

| Exposed 2025–26 replay | Games | Baseline → adjusted log loss | Gain [95% game interval] | 95% date interval | BY q |
|---|---:|---:|---:|---:|---:|
| 20+ hits, positive | 1,074 | .66806 → .76237 | −.09431 [−.12786, −.05974] | [−.12566, −.06161] | .00072 |
| 20+ hits, reverse | 1,074 | .66806 → .86267 | −.19461 [−.23248, −.15663] | [−.22952, −.16045] | .00072 |
| 30+ hits, positive | 1,074 | .22557 → .25053 | −.02497 [−.04431, −.00481] | [−.04587, −.00455] | .04239 |
| 30+ hits, reverse | 1,074 | .22557 → .28464 | −.05908 [−.08138, −.03743] | [−.08096, −.03790] | .00072 |

In 2024–25 all four changes were also worse: 1,151 games, with loss gains of −.10947, −.26516, −.04639 and −.10085 in the same order. The preregistered sample minimum was met, but no direction met the improvement gate. Eight comparisons ran; BH and BY use all eight. The q values describe worsening, not a winning direction, and do not correct for the much larger research search. Both seasons were previously examined. The game and date intervals do not fully account for repeated teams or arenas. Confidence is **moderate** that these exact fixed multipliers failed in this replay; whether a better feature or a profitable market exists is **unknown**.

For 2025–26 20+, observed hits were 51.30%; baseline/positive/reverse probabilities averaged 53.79%/50.06%/56.97%, with Brier .23762/.27115/.30489. For 30+, the corresponding figures were 5.87%, 3.17%/5.73%/7.60%, and .05499/.05878/.06626. The baseline's tail was too low and the Poisson assumption may be too narrow. The rink factors hit the clipping boundary and can be large; team style, neutral-site exclusions and venue identity may distort them. We excluded 125 and 195 games from the two evaluation years, respectively. These team thresholds are synthetic: there are no matched Kalshi asks, pregame size or settlements. Market log loss, ask calibration, fee-adjusted ROI and the +1¢ result are unknown. The [research-only index](rink_hits_index.csv), [code](score.py) and [full results](results.json) are local to this round; no feature was wired or promoted. An [independent scoring reconstruction](verification.json) reproduced all eight counts and losses using the saved rink index; it did not independently validate that index, source data or intervals. Its first attempt started before the index file was written and failed; the rerun passed.

## Forward paper: insufficient evidence to decide

The [read-only status refresh](results/STATUS.md) at 3:02 AM PT showed **zero internally graded entries**. We separately matched the existing Nov 25–29 cohort to 2,980 saved public settlement receipts, without new market queries; this overlaps earlier rounds. [Reconciliation](reconciliation.json) matches exact ticker/event and binary settlement, but does not independently establish identity, executable ask, depth or fill. Returns use the fee proxy .07 × price × (1 − price), recomputed after a +1¢ stress. Positive paper returns are not proof of profit.

| Frozen test | NFL wins / matched games or entries | College wins / matched games or entries | Saved-ask ROI / +1¢, NFL then college |
|---|---:|---:|---|
| W1 late windy under | 2/2 games | 9/13 games | +98.50% / +94.57%; +33.94% / +31.33% |
| W1e early windy under | 2/2 games | 10/19 games | +81.97% / +78.67%; −0.64% / −2.53% |
| W1a2 stadium-adjusted under | 1/1 game | 9/13 games | +85.39% / +81.97%; +33.94% / +31.33% |
| W1m model rungs | 27/32 entries in 2 games | 115/212 entries in 13 games | +58.82% / +55.85%; +9.29% / +7.08% |

The college late-under 95% game interval is −13.32% to +80.84%. Multiple model rungs in one game are dependent. Each wind test remains **NEEDS_FORWARD_DATA**; the frozen rule requires at least 40 qualifying windy games per sport and its other gates. Tiny NFL samples cannot support a reliable interval.

NBA S1L had 2,611 binary rungs in 25 games: adjusted / market-midpoint log loss .460480 / .460415, difference +.000065 [−.001107, +.001187] by game. Model / midpoint / hit averages were 41.82% / 41.94% / 42.05%. Another 74 final scalar results were excluded; midpoint is not an ask. S1P had 10 wins in 23 picks across 12 games; saved-ask ROI was −10.70% [−38.67%, +25.30%] or −12.57% at +1¢. Prior model / ask log loss was .61848 / .60004. S1P is below 150 legs; S1L still needs full cohort, identity and scalar checks. Both remain **NEEDS_FORWARD_DATA**.

N1b has **0 signals and 0 verified 30-minute follow-ups** against 100 required. N1c has no newly authenticated first-public goalie announcement paired with an exact-side quote; the prior audit found no verified qualifying signal against 60 required. CLV is unknown for both. Saved generic price movement does not establish CLV. Both remain **NEEDS_FORWARD_DATA**.

## Parlay readiness and next drill

This round built 0 paper combinations at 750x+, obtained 0 maker prices and settled 0/0. Cross-lane day totals, true fill haircut and joint win probability are unknown. Gross break-even is 0.133333% at 750x and 0.100000% at 1000x; the actual edge or gap is unknown. No newly independent 75–85% or 85–95% model-leg outcomes were established. Source ideas and a falsifiable open claim are in the [handoff](IDEAS_AND_CLAIM.md); the explicitly permitted write scope excludes editing the shared catalog or playbook.

Firecrawl credits used by this round: **0**; live remaining balance was **58,136** at 3:02 AM PT, above the 15,000 floor and subject to other activity. The collector was alive and was not edited or restarted. Normal Firecrawl collectors write outside this round's allowed directory, so none was run. Paper only; no bets, orders, RFQs, exchange tickets or pushes. The named sealed pools and 2026–27 historical holdout were not opened.
