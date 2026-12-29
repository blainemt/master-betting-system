# Head coach: another decimal on exposed games does not win a parlay

R1242 tested a two-day lag, but the tiny improvement over the ask came from a repeatedly mined sample, and its gain over the existing engine was uncertain. Extending the lag to a week makes the candidate worse than both the incumbent and the two-day fit on that same sample. **NOT_GO: no change or promotion.** We need newly settled, independently verified forward observations, not another claim that these same games provide new evidence.

The [protocol](PREREG.md) was committed as `cf65b4998` before this fit. For each November 19–27 date and sport, it fits a blend of the retrospective current engine and recorded ask for raw model probabilities above 90%, using only grades dated at least seven calendar days earlier. It compares the same frozen paper-trial rows to the two-day fit from R1242. These are **exposed** dates and grades, not an untouched holdout or new prospective score. A seven-day gap does not establish when historical grades were available. The existing `MODEL_CAP=0.95` treats raw model p as missing and falls back to the ask in applicable engine cells; it is not a universal ceiling. The engine and parameters were not changed.

| Raw p >90%: 608/731 wins, nine dates, 124 ticker-derived event-day proxies | Mean p | Hit − p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 93.52% | −10.35 pp | .15492 | .68481 |
| Recorded ask | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |
| Seven-day shrink | 82.19% | +0.99 pp | .12423 | .41016 |
| Two-day shrink, R1242 | 82.22% | +0.96 pp | .12404 | .40933 |

Seven-day minus ask log loss is **−.00100**, with 95% fixed-prediction event-proxy interval **[−.00206, −.00001]** and date interval **[−.00211, −.00001]**. Seven-day minus incumbent is **+.00046**, with intervals **[−.00092, +.00182]** and **[−.00086, +.00239]**; seven-day minus two-day is **+.00083**, with intervals **[−.00018, +.00208]** and **[−.00066, +.00279]**. Positive favors the comparator. These resample just nine dates or 124 unverified event proxies, condition on fitted predictions, and omit fitting and extensive repeated-search uncertainty. They cannot establish a profitable or generalizable advantage. Losses clip probabilities to [.001,.999].

| Sport, raw p >90% | Wins / sides | Candidate / ask Brier | Candidate / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|---:|
| NBA | 230 / 300 | .15062 / .15062 | .47542 / .47542 | −$13.14 / $243.14 |
| NFL | 214 / 256 | .13547 / .13547 | .44074 / .44074 | +$4.02 / $209.98 |
| NHL | 164 / 175 | .06254 / .06345 | .25356 / .25774 | +$8.22 / $155.78 |

NBA forecasts equal the ask; NFL incumbent and candidate equal the ask. The aggregate candidate-versus-ask difference comes from NHL and is exposed, selected evidence. The [scoreboard entry](SCOREBOARD_ENTRY.md) breaks out every sport and prop type. Market groups share games and correlated rungs and are not independent validation sets.

| Raw p control | Wins / sides | Raw / ask Brier | Raw / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|---:|
| 70–<80% | 2,294 / 3,061 | .18643 / .17976 | .55937 / .54174 | −$65.60 / $2,359.60 |
| 80–90% inclusive | 2,384 / 2,913 | .14917 / .14478 | .47619 / .46247 | −$71.78 / $2,455.78 |
| Combined 70–90% | 4,678 / 5,974 | .16826 / .16271 | .51881 / .50309 | −$137.38 / $4,815.38 |

The fixed high-tail one-contract scenario at each recorded ask plus a rounded 7% quadratic fee costs **$608.90**, returns $608, and nets **−$0.90 (−0.15%)**. Ask +1¢, capped at 99¢ with recomputed fees, nets **−$8.02 / $616.02 (−1.30%)**. Reforecasting fixed sides cannot change their returns. Neither the asks, size, settlement, receipt timing nor execution were independently authenticated; these are hypothetical paper amounts, not actual fills or P&L. Event-day identifiers are proxies rather than verified game identities.

For the requested coaching, fatigue and hot-streak work, R1209–R1211 already scored separate proxies on just **12 exposed sides in three later games**, and each lost to the ask. Those studies do not supply a properly authenticated forward holdout or establish that the coefficients have no value. R803 remains formally **WAITING** under its December 18 noon Pacific minimum and original finality, native-settlement, sample and overlapping-seal conditions; no protected data were opened. The first priced Dec 2 college game remained in progress and its market had no result when checked at approximately 9:14 AM Pacific. The frozen cohort's independent start, identity, contract, settlement and applicable seal gates still apply.

The [results](results.json) contain fitted weights, input and protocol hashes, control and sport-market metrics, and intervals. Run `python3 -B research/codex_buckwild_2026-11-17/round_1243/score.py` to reproduce. The separate [verifier](verify.py) reconstructs rows and solves the bounded optimization independently; [verification](verification.json) reconciles counts, Brier, log loss and costs, with maximum weight difference below 1.5×10⁻⁷. It does not establish provenance or fills.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new hits**. A 750x/1000x gross payout requires joint hit probability above **0.1333%/0.1000%** before costs; calibrated joint chance and actual fill haircut remain unknown. Disk has approximately **13 GB free**. This round produced only small derived files; no eligible bulky files from this round were available for compression. The shared scoreboard has pre-existing uncommitted work: this round appends a pointer and commits its separate entry without staging others' edits. A full critique of all earlier rounds and complete settled-leg regrading remain unfinished. Paper only; no bets, orders, RFQs, protected-service changes or pushes.
