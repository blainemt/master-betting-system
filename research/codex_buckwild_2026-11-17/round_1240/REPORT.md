# Head coach: another cap beat raw, but did not beat the incumbent

R1239's player-balanced shrink reproduced the same forecasts as R1230; reweighting those rows did not produce new evidence. This round tests a different cap, applied to the current engine output. It improves sharply on the raw model in an exposed sample, but its log loss is worse than the incumbent and the difference is uncertain. **NOT_GO: do not promote it.** Nine test dates of repeatedly examined outcomes cannot establish a new edge.

The [protocol](PREREG.md) was committed as `fcb818b65` before fitting and scoring. For each November 19–27 date, a pooled cap was fitted on earlier November 6–27 graded player-prop sides with original p >90%, then applied to the current retrospective engine output on that date's same high-tail population. A separate fitted raw-probability cap is a comparator. The archive, outcomes and model family are **exposed**; a later date does not establish historical grade availability or an untouched holdout. The engine's `MODEL_CAP=0.95` treats the raw probability as missing and uses ask fallback in applicable cells; it is not a universal ceiling. This round's cap can alter that fallback. Its threshold also may break continuity and ladder order. No engine parameters were changed.

| Original p >90%, November 19–27 | Mean p | Hit minus p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 93.52% | −10.35 pp | .15492 | .68481 |
| Raw-probability cap | 79.18% | +4.00 pp | .14170 | .45864 |
| Recorded ask | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |
| Incumbent cap | 81.06% | +2.11 pp | .12445 | .41091 |

There are **608 wins / 731 sides**, 124 ticker event-day proxies and nine dates. Candidate minus incumbent log loss is **+.00121**, with 95% fixed-prediction event-proxy bootstrap interval **[−.00425, +.00589]** and date interval **[−.00271, +.00521]**. Candidate minus ask is **−.00025**, event-proxy interval **[−.00507, +.00394]**, date interval **[−.00349, +.00277]**. Negative favors the candidate. These intervals do not account for fitting or repeated search; proxies are not independently verified games and there are only nine dates. They do not establish significance or generalization.

The earlier-date incumbent caps were **.845, .853, .854, .872, .872, .879, .878, .878, .878**; the corresponding raw caps were **.776, .787, .786, .786, .795, .802, .802, .806, .805**. The candidate changed **404/731** forecasts, including **102** where incumbent and ask happened to be equal; equality alone does not establish the fallback path. The [independent verifier](verification.json) reconstructs the source, exhaustively checks all 18 grid fits, and reconciles aggregates and R1239 baselines. [Results](results.json) preserve source, engine and protocol hashes.

| Sport / high-tail player props | Wins / sides | Candidate / ask Brier | Candidate / ask log loss | Hypothetical net / cost at ask + fee |
|---|---:|---:|---:|---:|
| NBA | 230/300 | .15017 / .15062 | .47257 / .47542 | −$13.14 / $243.14 |
| NFL | 214/256 | .13566 / .13547 | .44130 / .44074 | +$4.02 / $209.98 |
| NHL | 164/175 | .06393 / .06345 | .26074 / .25774 | +$8.22 / $155.78 |

| Market / high-tail player props | Wins / sides | Candidate / ask Brier | Candidate / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|---:|
| Assists | 37/45 | .13213 / .13085 | .42859 / .42188 | +$0.47 / $36.53 |
| Pass yards | 14/15 | .08362 / .08407 | .32388 / .32624 | +$1.31 / $12.69 |
| Points | 226/253 | .08753 / .08824 | .31842 / .32106 | +$5.91 / $220.09 |
| Points + rebounds + assists | 24/37 | .24513 / .24092 | .70057 / .68708 | −$3.35 / $27.35 |
| Rebounds | 51/70 | .16219 / .16427 | .50738 / .51763 | −$6.87 / $57.87 |
| Reception yards | 103/121 | .12960 / .12926 | .42666 / .42558 | +$1.85 / $101.15 |
| Receptions | 77/94 | .14502 / .14522 | .46363 / .46477 | +$2.84 / $74.16 |
| Rush yards | 20/26 | .16010 / .15883 | .49648 / .49051 | −$1.98 / $21.98 |
| Threes | 56/70 | .11038 / .10947 | .37311 / .36942 | −$1.08 / $57.08 |

In the unchanged raw 70–<80% band **2,294/3,061** hit, raw / ask Brier **.18643 / .17976**, log loss **.55937 / .54174**; in 80–90% inclusive **2,384/2,913** hit, Brier **.14917 / .14478**, log loss **.47619 / .46247**. Combined 70–90%: **4,678/5,974**, raw mean p **79.69%**, hit **78.31%**, raw / ask log loss **.51881 / .50309**, net **−$137.38 / $4,815.38**. Bands and market rows are descriptive, not independent trials.

For the fixed high-tail population, a hypothetical one-contract purchase at each recorded ask plus a rounded 7% quadratic fee proxy costs **$608.90**, pays $608 and nets **−$0.90 (−0.15%)**. With one cent added to each ask, capped at 99 cents and fees recalculated, net is **−$8.02 / $616.02 (−1.30%)**. A forecast change cannot change these fixed-side returns. Quotes, timing, available depth, settlement terms, fees and fills were not independently authenticated; these are not realized dollars.

The December 2 college freeze was not yet scoreable: the latest status receipt at 8:59 AM PT showed the only priced game whose recorded tip had passed at halftime. Score it only when final and the original identity, timing and exchange-settlement gates are met. R803 remains **WAITING** under its existing Dec 18 noon PT and finality, native-rule and overlapping-seal gates; its data were not processed. R1209–1211's exposed coaching, fatigue and streak proxies used only three later games and are not an independent forward alt-line test; no new human-factor coefficient evidence is claimed. This round adds **zero new independent forward legs**, builds **zero 750x+ tickets**, and has no verified maker payout, joint chance, fill haircut or positive-EV ticket. No bets, orders, RFQs, production changes, sealed data access or pushes.
