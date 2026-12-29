# Round 27805 — opposing-team fumbles joint forecast

## Head-coach review

R27804 improved its 2+ fumble score against a simple Poisson baseline but missed on the 3+ tail and had no matched market. Repeated use of exposed data and weak controls has not proved a betting edge. This round's [preregistration](PREREG.md) considers six ideas and tests one fixed dependence equation. I opened the available 312 previous round reports; an individual substantive critique of each remains unfinished.

## Historical result

For **544 NFL games** in the 2024 and 2025 regular seasons, the joint event was both teams recording at least one fumble. Each side's prior-only mean came from its preceding recorded team-games; the two models share the same negative-binomial marginal probabilities. The candidate adds a fixed positive FGM copula coefficient of 0.5 to the independent product. This is a narrow proxy for the idea bank's weather/fumble dependence idea: weather, rushing-only fumbles and game totals were not tested.

| Metric | Independent | Fixed copula | Copula − independent | 95% game-bootstrap CI | Holm-adjusted p |
|---|---:|---:|---:|---|---:|
| Brier | 0.259046 | 0.253803 | −0.005243 | [−0.007654, −0.002888] | 0.000400 |
| Log loss | 0.714779 | 0.702478 | −0.012301 | [−0.017778, −0.006928] | 0.000400 |

Both improvements meet the preregistered two-comparison Holm criterion. **They do not establish positive dependence.** The individual side forecasts averaged **57.98%** against **66.73%** observed, and the joint occurred **241/544 times (44.30%)**, against **33.64%** under independence and **36.45%** under the copula. Underpredicted marginals alone can explain part or all of the gain from raising the joint probability. There were no candidate forecasts in the 70–90% band. CIs are unadjusted percentiles from 5,000 game resamples and do not separately address repeated teams or shared-week effects; the local Holm correction does not account for the wider adaptive research program.

The seasons were already exposed to research. The prior-only features and fixed equation make this an out-of-fit historical evaluation, not an independently blinded prospective test. Counts sum recorded player fumbles and are not certified official totals, fumbles lost, or a contract grade; the sample conditions on retrospective player records. No timestamped Kalshi asks, contract terms, depth, fees or fills were joined. Market log loss, paper ROI and executable edge are unavailable. No coefficient or model is promoted or wired live.

## Custody and checks

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/NFL_R27805_OPPOSING_FUMBLES_LOOK.jsonl) were committed as `9f2ca4f73` before reading this round's historical outcome rows. [Study code](study.py) verifies registration, the previous round's preparation code, identical historical source hashes and exact sample counts before scoring; [results](results.json) and the [scored entry](../../codex_manager/look_ledger/NFL_R27805_OPPOSING_FUMBLES_SCORED.jsonl) retain the evidence. Three synthetic tests passed for reciprocal pairing, probability bounds and Holm adjustment. The 1,088 team-game rows are the same underlying team-game seasons examined in R27774 and R27804; this is conservatively their **third and final** sample look. Do not reopen that sample or shift its window.

The prior as-of A1/A3/A4 coefficient prereg remains formally unfit and unscored under its original 30-slate and coverage gates. The fwd_dec3 gate was not checked; no sealed outcomes, live database, real-bet files, placement code or protected processes were accessed. A broad settled-leg regrade was not performed in this single-item round. The shared scoreboard already contains unrelated working-tree changes; this round's [scoped entry](SCOREBOARD_ENTRY.md) records its contribution separately. No priced 750x+ paper ticket or hit was produced. At fair gross odds the pre-cost break-even chances are 0.1333% at 750x and 0.1000% at 1000x; joint payout probability, fill-adjusted EV and paper ROI remain unavailable. Free disk was approximately 4.7 GiB, below the 25 GiB trigger; this round produced no bulky derived files of its own to compress and deleted nothing.
