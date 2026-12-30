# Full autopsy of real Kalshi parlay tickets (GB-197)

Generated Dec 29 2026, about 8:30 PM PT. Research only. No bets placed, no live placement code changed, protected DBs opened read-only or not at all. Nothing here goes live until Blaine approves it.

## Scope and data

- Settled ledger: 635 tickets with per-leg grades in `data/real_kalshi_combos.jsonl` (latest `leg_grades` row per ticker), plus 5 cash-out-only tickets.
- Today (Dec 29): 24 more tickets from `data/real_bets/2026-12-29_*`, graded from Kalshi's public market results at about 7:50 PM PT. 21 had already lost, 3 were still open (D29_NBANHL_100X, D29_OPEN_1000X, D29_RINSER_NBA).
- Legs: 23,831 ticket-legs, 22,709 decided (hit or miss), 11,361 distinct (market, side) legs. 3,590 ticket-legs (15%) have no recorded price, mostly older NFL/CFB/NHL tickets; they are excluded from price-band tables.
- Enrichment: placement metadata (price, model_p, phase, start time, projected minutes) from receipts and legs files; ESPN NBA/NHL schedules and NBA box scores (minutes, starter flag) pulled into `research/autopsy/work/espn/`; pregame spreads from `data/game_lines.db` (read-only).
- NBA prop legs matched to box scores: 11,559 of 11,834. The unmatched ones are mostly voids (player not in the box score).
- Holdout: tickets placed Dec 28–29 (51 closed tickets). Rules were read on earlier tickets (train, 604 closed) and then checked on the holdout.
- Scripts and intermediate tables: `research/autopsy/work/` (`build_dataset.py`, `step1.py` … `step7_rules_v2.py`, `minutes.py`, `minutes2.py`).

## Money

- Ledger through the last settlement: 640 tickets, $1,849.47 staked, realized **-$471.74** including cash-outs (settlement rows alone show -$1,161.59 because cash-out proceeds sit on separate close rows).
- Dec 29: 21 tickets already lost, $94.88 staked. Counting those, realized is about **-$566.62**, with 3 tickets still open.
- Settled tickets that resolved YES: 17 of 635. Five of those are single NFL player markets, not parlays. Only two big parlays ever won: D27_NBA_YES90_100X (77 legs, cashed out +$257.32) and D27_NBA_YES90_250X (97 legs, cashed out +$259.09).

## Top findings

1. **90%+ legs are priced about right. They are not the leak.** Distinct legs priced 90%+: 4,012, hit 92.8% (95% CI 91.9–93.5) vs average price 92.9%. Pregame 90%+ legs: 93.2% vs 92.8%. Holdout 90%+: 93.5% vs 92.8%. By band (distinct legs): 90–92 hit 91.5% vs 90.5%; 92–95 hit 92.0% vs 93.0%; 95–98 hit 96.1% vs 95.8%; 98+ hit 98.0% vs 98.5%. So a 90% leg really does hit about 91–93% of the time.
2. **The leak is leg count.** A losing ticket missed a median of 5 legs (mean 5.4). Only 7.5% of losing tickets lost by a single leg, and 16.9% by one or two. Dec 28: 30 tickets, 0 wins, 2–8 misses each (median 4), leg hit rate 91.8%. Fixing any one leg type cannot save tickets that miss five legs.
3. **For a fixed payout, safer legs do not raise the chance of winning.** To reach a multiplier you need about ln(M) / -ln(h) legs at per-leg hit rate h. At 92% per leg, 1000x needs about 83 legs and wins about 0.10% of the time. At 98% per leg it needs about 342 legs and still wins about 0.20%. Across all tiers the win chance of a fair M-times ticket stays near 1/M. Higher per-leg floors mainly buy more legs.
4. **Results by payout tier match that math.** Under 10x: 52 tickets, 11 wins (21.2%). 10–25x: 46 tickets, 3 wins (6.5%). 25–75x: 106 tickets, 1 win. 75–175x: 136 tickets, 1 win. 175–375x: 105 tickets, 1 win. 375–750x: 113 tickets, 0 wins. 750x+: 97 tickets, 0 wins.
5. **A few leg types really are overpriced, and live legs are the clearest.** Live legs priced 90%+: 350 distinct, hit 89.7% vs price 93.5%. Pregame: 93.2% vs 92.8%. Weak pockets (distinct legs): NBA PRA props 76.4% vs 83.3% price (train), NBA assists at 90%+ 91.6% vs 93.9%, protected props at 90%+ 92.0% vs 93.2% (unprotected 93.1% vs 93.0%), NHL assists 86.0% vs 91.3%. College totals at 90%+ were weak in train (85.1% vs 92.4%) but fine in the holdout (93.9% vs 91.5%), so that one is not confirmed.
6. **The model is not better than the price, and a model_p ≥ side_ask gate does not help.** On distinct 90%+ legs with a model value, legs with model_p ≥ price hit 93.4% (price 92.2%) and legs with model_p < price hit 93.2% (price 93.5%). Brier score: price 0.0623, model 0.0681 on 90%+ legs (lower is better). model_p sits below the price on most 90%+ legs, so "model below ask" describes the typical leg, not a bad one. Of distinct missed legs with both values, 324 of 777 had model_p < price.
7. **Minutes risk is real but small, and pregame minutes filters do not catch it.** See the minutes section below.

## 1. Leg calibration

Distinct decided legs, hit rate vs average recorded price. "Ticket-legs" counts a leg once per ticket it sat on.

| price band | distinct legs | distinct hit | distinct avg price | ticket-legs | ticket-leg hit |
|---|---|---|---|---|---|
| <80 | 1,579 | 69.6% | 69.7% | 2,538 | 68.9% |
| 80–85 | 1,349 | 79.5% | 82.2% | 2,212 | 79.9% |
| 85–90 | 2,457 | 87.2% | 87.2% | 4,595 | 86.5% |
| 90–92 | 1,427 | 91.5% | 90.5% | 3,225 | 92.0% |
| 92–95 | 2,006 | 92.0% | 92.9% | 4,459 | 92.0% |
| 95–98 | 710 | 95.8% | 95.8% | 1,569 | 95.3% |
| 98+ | 222 | 97.7% | 98.5% | 549 | 97.3% |

Pregame vs live, 90%+ bands (ticket-legs):

| band | pregame hit / price | live hit / price |
|---|---|---|
| 90–92 | 92.0% / 90.5% | 90.3% / 90.7% |
| 92–95 | 92.7% / 93.0% | 87.4% / 93.0% |
| 95–98 | 95.0% / 95.8% | 97.5% / 95.7% |
| 98+ | 98.1% / 98.4% | 94.1% / 98.8% |

By sport (distinct legs):

| sport | 90–92 hit / price | 92–95 hit / price | 95–98 hit / price | 98+ hit / price |
|---|---|---|---|---|
| NBA | 91.1% / 90.5% | 92.6% / 92.9% | 95.5% / 95.8% | 97.9% / 98.5% |
| NHL | 94.1% / 90.5% | 92.0% / 93.0% | 95.2% / 95.7% | 80.0% / 99.0% (5 legs) |
| NFL | 90.2% / 90.5% | 87.6% / 93.0% | 97.1% / 96.1% | 100% / 98.3% (10 legs) |
| CBB | 91.7% / 90.5% | 91.1% / 92.9% | 96.3% / 95.5% | 100% / 98.8% (14 legs) |
| CFB | 88.2% / 90.4% | 80.0% / 93.1% (15 legs) | – | – |

Sport × market, legs priced 90%+ (distinct legs):

| sport | market | distinct | hit | price | gap |
|---|---|---|---|---|---|
| NBA | rebounds | 877 | 94.6% | 93.1% | +1.5 |
| NBA | threes | 550 | 92.4% | 92.9% | -0.5 |
| NBA | assists | 494 | 91.5% | 93.9% | -2.4 |
| NBA | points | 446 | 91.3% | 92.4% | -1.1 |
| NBA | team total | 110 | 93.6% | 92.2% | +1.4 |
| NBA | alt spread | 93 | 92.5% | 92.0% | +0.5 |
| NBA | total | 88 | 96.6% | 91.8% | +4.8 |
| NBA | steals | 68 | 92.6% | 91.5% | +1.1 |
| NBA | PRA | 18 | 83.3% | 92.6% | -9.3 |
| NHL | points | 218 | 95.0% | 91.8% | +3.2 |
| NHL | goals | 116 | 93.1% | 93.2% | -0.1 |
| NHL | assists | 54 | 88.9% | 93.0% | -4.1 |
| NHL | total | 42 | 92.9% | 92.7% | +0.2 |
| NHL | alt spread | 30 | 90.0% | 92.5% | -2.5 |
| NHL | team total | 23 | 91.3% | 93.5% | -2.2 |
| CBB | total | 234 | 88.9% | 92.0% | -3.1 |
| CBB | alt spread | 202 | 95.0% | 92.9% | +2.1 |
| CBB | moneyline | 37 | 97.3% | 94.0% | +3.3 |
| NFL | receiving yards | 128 | 91.4% | 93.7% | -2.3 |
| NFL | receptions | 53 | 92.5% | 92.7% | -0.2 |
| NFL | rushing yards | 38 | 97.4% | 94.5% | +2.9 |
| NFL | passing yards | 37 | 89.2% | 93.6% | -4.4 |
| NFL | touchdowns | 27 | 88.9% | 92.4% | -3.5 |

"Alt spread" here means a spread leg priced 85% or more. Side: YES legs at 92–95 hit 90.5% vs 92.9% price; NO legs in that band hit 93.1% vs 93.0%.

## 2. What causes ticket losses

Share of missed ticket-legs vs share of all ticket-legs (all prices):

| leg type | share of misses | share of legs | miss rate |
|---|---|---|---|
| NBA rebounds | 11.6% | 18.3% | 9.7% |
| NBA points | 8.7% | 9.9% | 13.4% |
| NHL points | 8.6% | 8.0% | 16.2% |
| NBA assists | 8.0% | 8.9% | 13.6% |
| NBA threes | 7.6% | 10.2% | 11.3% |
| NFL receiving yards | 6.4% | 4.4% | 22.2% |
| CBB total | 4.6% | 3.7% | 18.8% |
| NFL touchdowns | 3.8% | 1.8% | 32.6% |
| CFB moneyline | 3.3% | 1.6% | 30.5% |
| NBA PRA | 3.0% | 2.1% | 21.2% |
| NFL rushing yards | 2.6% | 1.5% | 27.2% |

Most of the high miss rates above come from legs priced under 85–90%, which the current 90% floor already excludes.

Situations (distinct decided legs, all prices):

| situation | distinct | hit | price |
|---|---|---|---|
| home team / player | 4,117 | 85.4% | 86.6% |
| away team / player | 3,912 | 85.9% | 86.7% |
| subject on a back-to-back | 1,331 | 87.8% | 86.9% |
| subject not on a back-to-back | 6,698 | 85.2% | 86.6% |
| college, priced 85%+ | 719 | 89.8% | 91.0% |
| pro, priced 85%+ | 5,692 | 90.8% | 90.7% |
| player props, 90%+ | 3,170 | 92.7% | 93.0% |
| game lines, 90%+ | 922 | 92.5% | 92.4% |
| live | 1,182 | 83.2% | 86.5% |
| pregame, placed 0–2h before start | 4,355 | 86.8% | 87.3% |

Home/away and back-to-backs show no meaningful gap. College legs priced 85%+ ran about 1.2 points behind price, a small gap.

Concentration: the same missed leg often sits on many tickets. Podziemski Dec 28 assists (95c, model 84.8%) and rebounds (97c, model 89.8%) each sat on 13 losing tickets; he played 31 minutes, so that was production, not minutes. Other repeat killers: Brandon Ingram assists Dec 26 (16 tickets, live, 72c), Pearsall Washington receiving yards Dec 27 (14 tickets, 91c). On losing tickets, 1,515 of 3,455 missed ticket-legs were in a game where the same ticket missed 2+ legs.

Correlation: same-game groups of legs hit together about as often as independence predicts (train, 4–6 legs from one game: 47.5% all-hit vs 52.9% independent; holdout 4–6: 63.5% vs 60.0%). Same-player multi-stat stacks: 1,537 ticket-player stacks, all legs hit 75.9% vs 77.3% if independent. Train YES+YES stacks did worse than independence (72.7% vs 79.1%); holdout YES+YES stacks did better (94.4% vs 84.9%). No stable correlation edge either way.

Late scratches: players who did not play were voided (23 matched DNP ticket-legs, all void), so scratches did not cause losses directly. The minutes problem is players who suited up but played far less than usual.

## Minutes risk (priority item: Bobby Portis, 4 minutes)

Portis, Dec 29 MIA @ DAL: bench player, 4 minutes, 0 rebounds. The leg was "Bobby Portis 2+ rebounds" YES (protected), priced 89c, model 86.7%, **projected minutes 16.9**. His last-5 average was about 17 minutes and he started about 10–20% of recent games. It sat on D29_OPEN_500X (already lost on another leg) and D29_OPEN_1000X (still open at grading time). The market had not finalized when checked.

NBA prop legs with box-score minutes, distinct legs:

| actual minutes | distinct | hit | price | YES hit | NO hit |
|---|---|---|---|---|---|
| 1–9 | 45 | 68.9% | 87.8% | 26.3% | 100% |
| 10–14 | 81 | 82.7% | 86.0% | 69.4% | 93.3% |
| 15–19 | 368 | 84.0% | 86.7% | 70.2% | 95.9% |
| 20–24 | 773 | 83.8% | 87.2% | 75.6% | 92.4% |
| 25–29 | 1,183 | 85.0% | 87.2% | 81.8% | 89.1% |
| 30+ | 3,005 | 89.2% | 87.7% | 90.4% | 87.1% |

When a player plays under half his last-5 minutes, YES props hit 43.6% (39 distinct legs). Low minutes only hurt the YES (over) side; NO legs benefit.

How many losses: of 471 distinct YES NBA prop misses, 44 (9.3%) came when the player played under 60% of his last-5 minutes, and 25 (5.3%) when he played under 15 minutes. 34 of those 44 were players who usually start. 72 tickets carried at least one such miss, but none lost only because of low-minute misses.

Pregame signals do **not** separate the risk. YES NBA props priced 85%+ (distinct):

| pregame signal | distinct | hit | price |
|---|---|---|---|
| last-5 minutes < 20 | 71 | 95.8% | 90.7% |
| last-5 minutes 20–25 | 210 | 91.4% | 90.3% |
| last-5 minutes 25–30 | 499 | 91.2% | 90.9% |
| last-5 minutes 30+ | 1,190 | 89.3% | 91.2% |
| bench (started < 50% of last 10) | 299 | 91.3% | 90.5% |
| starter (started ≥ 50% of last 10) | 1,671 | 90.1% | 91.1% |
| logged projected minutes 20–25 | 37 | 97.3% | 90.0% |
| logged projected minutes 30+ | 157 | 87.3% | 90.6% |
| pregame spread 10+ | 396 | 91.2% | 90.9% |
| pregame spread < 6 | 1,042 | 90.7% | 91.1% |

Bench and low-minute players mostly carry low thresholds (like 2+ rebounds), and those have hit well. A minutes floor of 25 or a starters-only rule would have removed legs that hit more often than higher-minute legs. Blowouts: 34.4% of YES NBA prop misses came in games with a final margin of 20+, vs 24.0% of YES legs overall, but the pregame spread did not predict it.

Ticket impact of minutes gates (all closed tickets, train / holdout):

| gate | legs dropped | misses removed | tickets rescued (train / holdout) |
|---|---|---|---|
| drop YES NBA props, last-5 minutes < 20 | 391 | 43 | 0 / 0 |
| drop YES NBA props, last-5 minutes < 25 | 1,392 | 164 | 8 / 0 |
| drop YES NBA props, bench (start rate < 0.5) | 1,190 | 153 | 2 / 0 |
| drop YES NBA props, logged projection < 25 | 85 | 4 | 0 / 0 |
| drop YES NBA props, pregame spread ≥ 10 | 1,409 | 145 | 4 / 0 |

The last-5 < 25 gate rescued 8 train tickets, but those were low-multiplier tickets and the rescued legs hit well on average, so this looks like noise rather than a minutes effect. Holdout: 0 rescued by any minutes gate.

Minutes recommendation: do not add a blanket 25-minute or starters-only gate. Instead (paper only): (a) record projected minutes and a minutes-volatility measure (share of recent games under 60% of average) on every prop leg; (b) test a gate only on YES props where the threshold is high relative to the player's minutes, which is where a short night actually kills the leg; (c) for bench players on very low thresholds, the historical record is fine, and Portis is one bad draw from a player projected for 17 minutes. A projected-minutes floor would have removed him, but the same rule removes many winners.

## 3. Ticket math

Independent legs, fair pricing. Legs needed = ceil(ln(M) / -ln(h)).

| per-leg hit rate | 50x legs / P(win) | 100x legs / P(win) | 250x legs / P(win) | 500x legs / P(win) | 1000x legs / P(win) |
|---|---|---|---|---|---|
| 90% | 38 / 1.82% | 44 / 0.97% | 53 / 0.38% | 59 / 0.20% | 66 / 0.10% |
| 92% | 47 / 1.99% | 56 / 0.94% | 67 / 0.37% | 75 / 0.19% | 83 / 0.10% |
| 95% | 77 / 1.93% | 90 / 0.99% | 108 / 0.39% | 122 / 0.19% | 135 / 0.10% |
| 98% | 194 / 1.99% | 228 / 1.00% | 274 / 0.39% | 308 / 0.20% | 342 / 0.20% |

Win chance by leg count:

| legs | 90% legs | 92% legs | 95% legs | 97% legs | 98% legs |
|---|---|---|---|---|---|
| 10 | 34.9% | 43.4% | 59.9% | 73.7% | 81.7% |
| 20 | 12.2% | 18.9% | 35.9% | 54.4% | 66.8% |
| 40 | 1.5% | 3.6% | 12.9% | 29.6% | 44.6% |
| 60 | 0.18% | 0.67% | 4.6% | 16.1% | 29.8% |
| 80 | 0.02% | 0.13% | 1.65% | 8.7% | 19.9% |

Check against history: on 502 fully priced closed tickets, the market-implied win probabilities add up to 16.4 expected wins and the observed leg rates give 20.4; actual wins were 13. So tickets won about as often as their prices implied, or a bit less. By era: before Dec 25, 504 tickets, 14 wins, average 31 legs, leg hit 82.5%. Dec 25–27: 91 tickets, 3 wins, average 48 legs, leg hit 89.4%. Dec 28–29: 51 tickets, 0 wins, average 61.5 legs, leg hit 91.3%, expected wins from prices 0.32.

By payout multiple (actual fill multiple where recorded):

| payout | tickets | wins | avg legs | leg hit | median misses | P&L | ROI |
|---|---|---|---|---|---|---|---|
| <10x | 52 | 11 (21.2%) | 12.8 | 86.7% | 1.0 | -$78.31 | -58% |
| 10–25x | 46 | 3 (6.5%) | 28.1 | 89.5% | 3.0 | -$40.81 | -37% |
| 25–75x | 106 | 1 (0.9%) | 33.0 | 87.4% | 4.0 | -$365.38 | -97% |
| 75–175x | 136 | 1 (0.7%) | 36.1 | 84.8% | 5.0 | -$127.12 | -30% |
| 175–375x | 105 | 1 (1.0%) | 39.5 | 84.6% | 6 | -$36.82 | -11% |
| 375–750x | 113 | 0 | 44.1 | 83.9% | 7 | -$234.64 | -93% |
| 750x+ | 97 | 0 | 43.1 | 81.8% | 7 | -$226.09 | -78% |

Leg count and composition that maximize hit chance per tier: because legs are priced close to fair, no composition beats about 1/M for an M-times ticket. The lever that raises hit chance is a lower payout target, not a different mix. Within a tier, prefer pregame legs, avoid live legs, and prefer the leg types that met or beat their price (NBA rebounds, NBA totals, NHL points, alt spreads). Those choices trim misses but do not change the order of magnitude.

## 4. Rule backtests

Counterfactual: remove the legs a rule would drop from each historical ticket, then regrade the remaining legs. "Rescued" = a losing ticket whose every missed leg was removed and whose remaining legs all hit. Tickets left with fewer than 2 legs count as not placed. Removing legs also cuts the payout, so rescued tickets would have paid much less than the original ticket.

| rule | train rescued / 604 | holdout rescued / 51 | median legs after | median implied payout after | note |
|---|---|---|---|---|---|
| as placed | 12 wins | 0 wins | 33 | 254x | baseline |
| drop legs priced < 90% | 101 | 1 | 19 | 4x | wins mostly by shrinking tickets to small payouts; 146 tickets left with < 2 legs |
| drop live legs | 4 | 0 | 30 | 179x | live legs are overpriced, but rarely the only misses |
| drop NBA PRA | 1 | 0 | 32 | 228x | weak legs, small volume |
| drop NFL yardage/TD props | 7 | 0 | 30 | 178x | NFL mostly before the holdout |
| drop CBB totals | 4 | 0 | 30 | 174x | not confirmed in holdout |
| model_p ≥ side_ask gate | 13 | 1 | 24 | 77x | no leg-level edge; drops winners too (8 of 12 wins kept) |
| drop YES NBA props, last-5 min < 25 | 8 | 0 | 31 | 162x | removed legs hit well; not supported |
| drop YES NBA props, bench | 2 | 0 | 31 | 159x | not supported |
| drop same-player AST+REB stacks | 2 | 0 | 31 | 179x | small |
| drop all same-player multi-stat stacks | 17 | 0 | 26 | 136x | train only |
| 90% floor + no live + no PRA + no NFL yardage/TD + no CBB totals | 109 | 1 | 16 | 3x | same shrinkage effect as the 90% floor |
| previous + no AST+REB stacks | 114 | 5 | 16 | 3x | holdout rescues are small-payout tickets |

Reading the table: rules that drop weak leg types rescue very few tickets, because losing tickets miss about 5 legs spread across types. The only rule that rescues many tickets is the hard 90% floor, and it does so by turning big parlays into roughly 3–4x tickets. That is consistent with the tier table, where tickets under 10x won 21% of the time.

Multiple testing: about 27 rule variants were tried (22 single rules and 5 combinations), plus the bucket comparisons above. With that many looks, a rule that rescues a handful of tickets in train and none in the holdout should be treated as noise. No rule showed a holdout-confirmed improvement in winning big parlays. The holdout has 51 tickets and 0 wins, so it can reject rules but cannot confirm a small gain.

## 5. Ranked recommendations (all need Blaine's approval before any live change)

1. **Treat the payout tier as the hit-rate decision.** If the goal is that every leg lands, the realistic path is lower multipliers with fewer legs, or accepting that 500x–1000x tickets win well under 1% of the time however safe each leg is. Evidence: tier table, 0 wins in 210 tickets at 375x+.
2. **Pregame only, strictly.** Live legs priced 90%+ hit 89.7% vs 93.5% price. Backtest: 4 train tickets rescued, 0 holdout. Low cost, small gain.
3. **Blacklist NBA PRA props, and require 95%+ for NBA assist props.** PRA: 76.4% vs 83.3% (train), holdout 80.0% vs 83.5% on small n. NBA assists 90%+: 91.5% vs 93.9%. Backtest rescues: PRA 1, AST<95 1. Small.
4. **Do not add a model_p ≥ side_ask gate.** It does not separate winners from losers (93.4% vs 93.2%) and the price beats the model on Brier score.
5. **Do not add a blanket minutes floor or starters-only rule.** Low-minute and bench YES props priced 85%+ hit 91–96%. Log projected minutes and minutes volatility, and test a threshold-relative minutes gate on paper.
6. **Keep the 90% floor, but know what it does.** It removes legs priced under 90%, which hit less often, but it does not make 60–80 leg tickets likely to win.
7. **Correlation:** no stable edge from same-player or same-game stacking. Do not ban stacks on the Podziemski case alone; train YES+YES stacks were worse than independence, holdout stacks were better.
8. **Data to add:** projected minutes on every prop leg (only 784 of 11,834 NBA prop ticket-legs have it logged), a minutes-volatility feature, confirmed starting lineups and NHL starting goalies before placement, and the actual fill multiple on every ticket so tier results don't rely on fallbacks.

## Caveats

- 15% of ticket-legs have no recorded price.
- Counterfactual payouts use the product of leg prices, not real RFQ quotes, and ignore combo pricing discounts.
- Dec 29 grading is partial: 3 tickets still open, and some legs (including Portis) were not finalized.
- Holdout is short (Dec 28–29).
