# Head coach: a repeated fit is not a new edge

R1218 duplicated a concurrent lane's tail shrink and lost to the ask and incumbent. R1208's cap and historical-trends R164's earlier cap also lost. This round extends those results with an expanding-date comparison and game-equal training; its observations remain the same exposed paper archive, so it adds **zero independent forward legs**. The game-equal cap improves raw forecast loss but does not beat the ask or current engine. **NOT_GO; no model or policy change.**

The [protocol](PREREG.md) was committed as `d8a6262ae` before this calculation. Each test date November 19–27 uses only earlier, available November 6 onward grades to fit caps. Each ticker-derived event-day receives equal total weight for one cap; the comparison cap weights every side equally. Every test date and many related sides have already been studied, including R1208, R1218 and historical-trends R164: this chronological analysis is **exposed, not an untouched holdout or a new prospective score**. The expanding training sets overlap; event-day keys are imperfect game identifiers and multiple strikes, players and sides are dependent. Prices, actual depth, native settlement rules and original forecast/quote custody were not authenticated. The incumbent applies current parameters retrospectively. Four training-date files were absent, as recorded in [results](results.json).

| Raw p >90%, later Nov 19–27 | Mean p | Hit minus p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 93.52% | −10.35 pp | .15492 | .95881 |
| Game-weighted cap | 83.33% | −0.16 pp | .13985 | .45278 |
| Side-weighted cap | 79.18% | +4.00 pp | .14170 | .45864 |
| Recorded ask | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |

There were **731 sides, 608 wins, 124 proxy event-day keys and nine dates**. Game cap minus ask log loss was **+.04162**, proxy-game bootstrap 95% interval **[−.00573, +.09482]**; versus side-weighted cap **−.00585 [−.01811, +.00653]**; versus incumbent **+.04308 [−.00314, +.09497]**. Positive means worse for the game-weighted cap. The 5,000-replicate intervals condition on the fitted predictions, ignore repeated research and fitting uncertainty, and use imperfect clusters. Date bootstrap for cap minus ask was **[−.00366, +.10411]**, with only nine overlapping and dependent dates. These are descriptive, not statistical evidence of an edge. Raw log loss clips extreme probabilities at 1−10⁻⁶, so wrong model probabilities of one can dominate it.

Daily game-weighted caps were **83.2, 82.2, 82.4, 83.3, 83.4, 84.0, 83.7, 84.1, 84.0%**, respectively; corresponding side-weighted caps were **77.6, 78.7, 78.6, 78.6, 79.5, 80.2, 80.2, 80.6, 80.5%**. Both methods only change raw p >90%, creating a downward jump at 90% and potentially violating ladder monotonicity. `MODEL_CAP=0.95` in the existing engine instead treats the model as missing and falls back to ask in applicable cells; it is not a universal 95% ceiling.

| Raw band, unchanged by cap | Sides / wins | Mean model p / hit | Model / ask Brier | Model / ask log loss |
|---|---:|---:|---:|---:|
| 70–<80% | 3,061 / 2,294 | 75.03% / 74.94% | .18643 / .17976 | .55937 / .54174 |
| 80–90% inclusive | 2,913 / 2,384 | 84.58% / 81.84% | .14917 / .14478 | .47619 / .46247 |
| Combined 70–90% | 5,974 / 4,678 | 79.69% / 78.31% | .16826 / .16271 | .51881 / .50309 |

| High-tail sport / market | Sides / wins | Game cap / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|
| NBA player props | 300 / 230 | .55656 / .47542 | −$13.14 / $243.14 |
| NFL player props | 256 / 214 | .44718 / .44074 | +$4.02 / $209.98 |
| NHL player points | 175 / 164 | .28308 / .25774 | +$8.22 / $155.78 |

The fixed high-tail population costs **$608.90** and hypothetically loses **$0.90 (−0.15%)**, using one contract per side at each recorded ask plus the rounded-up 7% quadratic fee proxy. At ask +1¢, capped at 99¢, it costs **$616.02** and loses **$8.02 (−1.30%)**. These are not fills or realized P&L, and merely changing probabilities cannot change a fixed population's return. Sport and market results are exposed, selected and correlated; do not infer an edge. Market-level results, daily counts and source hashes are in [results.json](results.json).

The manager's separate 103-side warning was reported elsewhere as a November 29 all-market aggregate, not established as player-only; it was not processed in this round. R1209–R1211 and playbook-claims R164 already scored coaching, fatigue and form proxies on exposed, tiny later samples; they did **not** produce an authenticated forward coefficient test. R803 is formally **WAITING** under its existing December 18 noon Pacific minimum and finality, venue-rule and overlap gates; no cohort was opened. The December 2 college freeze still awaits finals after its 8:00 AM Pacific first tip, plus identity, settlement and applicable seal checks. The useful next score is newly eligible, seal-disjoint priced evidence, not a further re-fit of these same sides.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ constructions, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new hits**. Gross 750x/1000x payout requires joint win chance above **0.1333%/0.1000%** before costs; actual haircut, calibrated joint chance and day-wide ticket totals remain unknown.

Reproduce with `python3 -B research/codex_buckwild_2026-11-17/round_1219/score.py`; [verify.py](verify.py) independently rebuilt eligible high-tail sides, all 18 daily cap fits, Brier/log loss, sport/market totals and fixed-price cost; it passed. It does not verify custody, game identity, venue rules or execution. Comprehensive individual critique of every historical report and full regrading were not completed. No bets, orders, RFQs, tickets, protected-service changes or pushes were made.
