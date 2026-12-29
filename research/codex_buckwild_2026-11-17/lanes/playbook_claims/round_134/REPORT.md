# Head coach review: missing quote size is not a tradeable edge

Round 133 correctly located missing NO size in a selected source, but repeating that custody blocker cannot price a parlay. Round 98 also showed that the cross-sport dependence comparison changed sign with weighting. This round drills a different question: do same-game pairs hit more or less often than the products of their stored model probabilities and saved asks? The answer is too uncertain to add a same-game bonus. Next, rotate to an independently custodied, pregame factor with completed-season history; do not keep slicing this same exposed pair archive.

**Verdict: NOT_GO for promotion; NEEDS_FORWARD_DATA for the frozen C3.2 and C3.4 claims and for economic execution.** Confidence is high in the independently checked point arithmetic, low in transportability and unknown for actual profitability. This is an amended discovery diagnostic on previously exposed data, not either original test and not an out-of-sample pass. The [preregistration](PREREG.md) and coaching board were committed as `ea3010705578d39824b5e3fda449a1a85aa29b65` before loading selected outcomes. Both claims remain OPEN / SPEC; no model change is justified.

## Same-game pair outcomes versus products

R96's historical selection chose at most one highest-saved-ask NO contract per player/game; this round requires component ask ≥75¢ and valid stored model probabilities. It includes NHL player-points NO and heterogeneous NBA player-prop NO. Results weight pairs equally; games with more selected players contribute more. A model probability here has not been authenticated as a frozen pregame forecast. Ask products are mathematical benchmarks, not combo prices. The source includes only exposed data through Nov 23; actual quote times, simultaneous size, settlement and game identity are not independently authenticated.

| Sport / benchmark | Legs / games / dates | Pairs | Joint hit rate | Product | Hit − product, 95% game-block CI | Date-block sensitivity CI | Two-sided p; BH q; BY q |
|---|---:|---:|---:|---:|---:|---:|---:|
| NHL points NO / ask | 1,021 / 93 / 12 | 5,367 | 71.98% | 71.06% | +0.92 pp [−3.10, +4.79] | [−3.06, +6.03] pp | .6609; .8720; 1.0000 |
| NHL points NO / model | 1,021 / 93 / 12 | 5,367 | 71.98% | 72.32% | −0.34 pp [−4.37, +3.64] | [−4.59, +4.92] pp | .8720; .8720; 1.0000 |
| NBA prop NO / ask | 1,082 / 93 / 13 | 6,003 | 73.48% | 76.41% | −2.93 pp [−7.05, +1.11] | [−6.89, +1.88] pp | .1562; .6247; 1.0000 |
| NBA prop NO / model | 1,082 / 93 / 13 | 6,003 | 73.48% | 72.08% | +1.40 pp [−2.95, +5.54] | [−2.79, +7.05] pp | .5189; .8720; 1.0000 |

The fixed family contains four tests and uses 5,000 resamples by game and separately by date. All replicates were finite. The game intervals and centered bootstrap p values are local exploratory inference; BY q=1 for all four and does not correct the much larger adaptive research history. Repeated players and teams, selected rungs, potential as-of errors and price mix can affect these estimates. A pair residual combines marginal miscalibration and dependence, so it cannot by itself estimate pair correlation or identify a same-game discount. The low date count also makes the date intervals fragile.

[Results](results.json) and [study](study.py) record the input hash and full precision. Independent [verification](verification.json) passed 20 scalar checks of pair enumeration, point estimates, input hash and multiple-test adjustment; it did not independently reproduce the bootstrap or authenticate quotes or results.

## Scoreboard and next drill

The [round scoreboard](SCOREBOARD_ENTRY.md) carries the earlier exposed single-leg sport/market scores with their original denominator and labels; they are not scores for the selected pairs above or new OOS findings. This round generated zero independently graded forward legs and zero 750x+ paper constructs, maker-priced constructs, settled constructs or hits; full-day totals are unknown. Gross payout-implied hit chance is 0.13333% at 750x and 0.10000% at 1000x. Actual maker payout, haircut, calibrated ticket joint probability and fee-adjusted EV gap are unknown. No 99%-versus-50% opportunity was established.

Continue with a different feasible claim or substantive pregame feature using 3–5 completed seasons, then an independently frozen forward native-price test. For same-game work, freeze pregame player/roster eligibility, synchronized sized component and combo asks, distinct-player joint predictions and DNP/void rules before games; separately assess paired joint log loss and actual-fill economics. The [original roster-concentration candidate](PREREG.md) is an unfiled idea, not an enrolled or tested claim; its novelty has not been established.

The round-only write restriction excludes the shared playbook, registry, integration map, class outline, feature universe and engine, so [handoff](PLAYBOOK_HANDOFF.md) records pending updates. The shared scoreboard is appended as allowed, without committing other lanes' staged content. Required broad historical review was incomplete: prior main-round reports were not all substantively examined, and reading the mass-search leaderboard inadvertently displayed already-published aggregate sealed-holdout summaries; none were used in this diagnostic. No protected raw pool was queried. No bets, orders, RFQs, Kalshi/Dabble tickets, deletions, protected-service edits or pushes occurred.
