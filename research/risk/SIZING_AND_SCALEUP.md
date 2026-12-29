# Sizing check and scale-up trigger (Risk & Bankroll)

Written Tue Dec 8 2026, 8:30 PM PT. Analysis only: no bets, no cancels, no money moved, no messages. Live Kalshi reads were GET-only. Code: `research/risk/sizing_sim.py` (Monte Carlo), `scaleup_power.py` (trigger power), `scaleup_tracker.py` (tracker). Raw outputs: `sizing_results.json`, `scaleup_power_results.json`.

## Bottom line

1. **There is no measured edge, so full Kelly is $0 and every ticket is buying information.** At 12-20 legs the price you pay is about 0.69 of the fair price (so each $1 ticket has an expected value of about $0.69 if legs hit at their asks). In 307 settled tickets of 8x or more since Oct 9 (live API), there were 0 hits against 3.52 expected even at break-even prices.
2. **The bankroll is <redacted> now, not $15.18.** Live at 8:23 PM PT: cash <redacted> plus open mark $2.9405. Bet Placer spent about $9.19 on five tickets after 6:03 PM; three of them (FX1, FX2, FX3, $7.09 all-in) have already lost, and FW1-FW3 ($3.14) are the only open tickets. With $0.11 in cash no $1 ticket can be placed until a deposit or a settlement frees cash.
3. **Blaine's 50% under $20 and 25% from $20 are not reasonable as growth rules.** At 20x, 25% per round is 9.4x full Kelly at a +10% edge, 3.8x at +25% and 1.9x at +50%; 50% per round is twice those. At 20x the log growth rate is negative at every edge up to +25% (-6.6% and -3.8% per round at +10% and +25% for the 25% rule). If true edge were +25%, ruin by round 200 is 94-95% (his rule) versus 13-22% for quarter-Kelly. They can only be defended as a budget for buying information, and as that, 50% is too fast.
4. **Recommended while the edge is unproven: about 10% of bankroll per round, as whole $1 tickets, at least 1 ticket.** That is 1 ticket at $15, 2 at $20, and 1 at $3 (the $1 minimum dominates below $10). It cuts the expected bankroll cost per round from about 15% (half rule) or 8% (25% rule) to about 3% at today's prices.
5. **Scale-up needs hundreds of graded tickets** (details in section 2). At a +25% edge, Tier 1 passes by 600 tickets only 69% of the time, median 175 tickets; Tier 2 (95% bound) median 275, 52% by 600. A $15-$20 bankroll with negative edge funds only about 10-65 tickets before it is gone (about B / $0.31 tickets), so the trigger cannot be reached from the bankroll unless the edge is real.

## 1. Sizing check

### 1a. What the tickets cost (live fills joined to the jsonl legs)

- **Price paid versus fair.** For each ticket, fair ratio = (product of the legs' asks x payout) / all-in stake. If legs hit at their asks, this is the ticket's expected return per $1. By leg count (72 tickets with every leg ask logged): 1-9 legs median 0.89 (4 tickets); 10-19 legs mean 0.69, median 0.69, range 0.38-0.93 (14); 20-34 legs median 0.59 (31); 35+ legs median 0.45 (23). Dec 4 and later: under 20 legs 0.93 (1 ticket), 20-34 legs 0.68 (13), 35+ legs 0.65 (9). This matches Blindspots' Dec 8 finding (0.86 / 0.68 / 0.55 / 0.49).
- **Vig, split out.** Kalshi's fee is 7% x price x (1 - price) per contract, which is a median 6.9% of the cost on these tickets (checked: 24.53 contracts at $0.09 gives $0.1407, as logged). The rest of the gap, about 26% of fair at 10-19 legs (0.69 x 1.069 = 0.74 before the fee), is the maker's discount in the quote. Together: **expected return about $0.69 per $1 at 12-20 legs, $0.89 per $1 at 9 legs or fewer**, assuming legs hit at the ask and are independent.
- **Legs and the target range.** At 0.85 asks, 12 / 16 / 20 legs fair to 7.0x / 13.5x / 25.8x and quote about 4.9x / 9.3x / 17.8x all-in at fair ratio 0.69. At 0.90 asks the same legs quote about 2.4x / 3.7x / 5.7x. So **12-20 legs at asks of 0.85 or higher reach about 5x-18x, not 10x-50x**; 30x-50x needs about 23-26 legs at 0.85 asks.

### 1b. Required edge (what "positive Kelly" needs)

Let M be the all-in multiple (payout / stake including fee). The price-implied hit rate is 1/M. If the true hit rate is (1+e)/M, full Kelly for one ticket is e/(M-1) of bankroll, so **any e above 0 gives a positive Kelly, and e = 0 or below gives exactly $0.** That is the bar in rate terms: the true hit rate must beat the implied rate by any positive amount; the fee and maker discount are already inside 1/M.

What that means per leg, for a ticket that costs fair ratio 0.69 (12-20 legs) or 0.89 (9 legs): the legs must hit at (ask x r), with r = ((1+e)/fair ratio)^(1/legs).

| Legs | Fair ratio | e = 0 (break-even) | e = +10% | e = +25% | e = +50% |
|---|---|---|---|---|---|
| 12 | 0.69 | legs must hit 3.1% over ask | 4.0% | 5.1% | 6.7% |
| 16 | 0.69 | 2.35% | 3.0% | 3.8% | 5.0% |
| 20 | 0.69 | 1.9% | 2.4% | 3.0% | 4.0% |
| 9 | 0.89 | 1.3% | 2.4% | 3.9% | 6.0% |

Example: 16 legs at 0.90 asks need to hit 92.1% (not 90.0%) just to break even, and 93.4% for +25%.

**The $1 minimum is its own hurdle.** A $1 ticket is no more than full Kelly only if e >= (M-1)/bankroll. At M = 20: bankroll <redacted> needs +95%, $15 needs +127%, $7.50 needs +253%, $3 needs +633%. At M = 10: +45%, +60%, +120%, +300%. Any $1 ticket at these bankrolls is an overbet unless the edge is about double the price-implied rate.

### 1c. What the data says about the edge

- **Per-leg calibration (live GET of every leg's market result).** Jsonl tickets Dec 2-8, 1,075 distinct legs graded by the 8:00 PM PT pull (ticker + side): 190 missed, 184.6 expected from the asks; hit rate 0.8233 vs ask 0.8283. Ratio hit/ask = 0.994, 95% game-cluster bootstrap CI 0.957-1.029 (139 games). Legs with ask 0.85 or higher: 585 legs, 63 misses vs 58.8 expected, ratio 0.992, CI 0.958-1.021. **Dec 3 check reproduced: 389 legs, 61 misses, 63.9 expected from asks** (your 390 / 61 / 64.1; the difference is one leg without an ask).
- **Recent legs are worse.** Dec 4 and later legs (the tracker's Dec 4-8 sample, 347 graded legs in 69 games): hit 0.8127 vs ask 0.8542, ratio 0.951, 90% lower bound 0.914. Dec 4: 21 misses vs 16.8 expected; Dec 8: 38 vs 29.6 (only finished games so far, so this can move). That is the sample the 12-20 leg tickets would use, so I do not treat it as noise, but it is one week.
- **Required vs measured, 16 legs at fair ratio 0.69:** the legs must beat their asks by 2.35% to break even. Measured: -0.6% (all legs, CI -4.3% to +2.9%); only the top of that interval is above the +2.35% needed. Using the point estimate, ticket EV is 0.69 x 0.994^16 = about $0.63 per $1; with the Dec 4+ ratio it is about $0.31 per $1. I use **-31% (legs exactly at the ask)** as the "measured" edge below because the all-legs ratio is not significantly different from 1.
- **Tickets, hits vs price-implied probability (live fills since Oct 9, 333 settled):**

| Multiple band (all-in) | Tickets | Hits | Expected hits at break-even | All-in stake | Revenue | P&L |
|---|---|---|---|---|---|---|
| under 8x | 26 | 6 | 8.98 | $43.77 | $51.91 | +$8.14 |
| 8x to 60x | 55 | 0 | 2.35 | $161.30 | $0.00 | -$161.30 |
| 60x and up | 252 | 0 | 1.17 | $661.23 | $0.00 | -$661.23 |
| all | 333 | 6 | 12.50 | $866.30 | $51.91 | -$814.39 |

  For 8x and up: 307 tickets, 0 hits vs 3.52 expected, P(0 | break-even) = 2.7%, 95% upper bound on (true / implied) = 0.84, so these ticket types are below break-even with 95% confidence. For 8x to 60x alone (the new target range) it is 0 vs 2.35, P = 8.9%, upper bound 1.23: **not enough tickets there to rule break-even in or out, but there is not one win**. Tickets under 8x won +$8.14, from the 6 safe-stack wins between Oct 21 and Dec 1; that type is not what is being bought now. (Live API only covers Oct 9 on; lifetime realized P&L is -$2,883.41 on <redacted> net deposits as of 8:23 PM PT, cash + open all-in $3.14 identity.)

### 1d. Growth and ruin

Setup: a ticket at all-in multiple M pays M x stake with probability p = (1+e)/M. e is the edge versus implied (0% = break-even after fee and vig). Whole-dollar stakes, $1 minimum per ticket (all-in), up to 20 tickets per round, tickets independent (Blaine's no-shared-games rule makes that fair; shared games would raise ruin). 20,000 paths x 200 rounds, seed 7. Ruin = bankroll under $1 at the start of a round. Kelly rows use the growth-optimal total fraction over 5 tickets; when the Kelly dollars are under a whole ticket, the number of $1 tickets is randomized so expected stake equals the Kelly dollars (the $1 minimum still holds). "-31%" is the measured case; with it Kelly is $0 so the Kelly rows are no-bet. Capped at $1M.

**Theory (M = 20, 5 tickets per round, log growth per round):**

| Edge vs implied | True hit rate | 1-ticket full Kelly | 5-ticket total full Kelly | Dollars at $15 (full / quarter) | Log growth per round at full Kelly | Log growth at 25%/round | Log growth at 50%/round |
|---|---|---|---|---|---|---|---|
| -31% | 3.45% | 0.0% | 0.0% | $0.00 / $0.00 | +0.0000 | -0.1461 | -0.4274 |
| +0% | 5.00% | 0.0% | 0.0% | $0.00 / $0.00 | +0.0000 | -0.0854 | -0.3153 |
| +10% | 5.50% | 0.5% | 2.7% | $0.40 / $0.10 | +0.0013 | -0.0662 | -0.2802 |
| +25% | 6.25% | 1.3% | 6.5% | $0.98 / $0.24 | +0.0076 | -0.0377 | -0.2282 |
| +50% | 7.50% | 2.6% | 12.8% | $1.92 / $0.48 | +0.0283 | +0.0089 | -0.1438 |

Reading it: at +25% edge, full Kelly over 5 tickets is 6.5% of bankroll ($0.98 at $15). Blaine's 25% is 3.8x that, and loses 3.8% of log bankroll per round; his 50% is 7.7x, losing 22.8% per round. At 20x his 25% rule only turns positive at +50% edge (+0.9% per round) and his 50% rule never does within +50% (-14.4%). At 10x the 25% rule is positive from +25% (+0.6% per round) and the 50% rule at +50% (+1.2%). At 30x neither is positive at any edge tested (-2.7% and -23.9% at +50%). Exact one-round log growth for the real integer stakes (M=20): $15 with 7 tickets at $1 is -22.5% per round at 0% edge and -4.8% at +50%; $20 with 5 tickets at $1 is -8.5% at 0% and +0.9% at +50%; one $1 ticket at $15 is -2.5% at 0% and -0.2% at +50%.

**Monte Carlo, M = 20x, 200 rounds, start $15:**

| Policy | Edge | Ruined by round 30 | Ruined by round 200 | Median final | Ends above start | Tickets per path |
|---|---|---|---|---|---|---|
| Half the bankroll in $1 tickets | -31% | 99% | 100% | $0 | 0% | 49 |
| Half the bankroll in $1 tickets | +0% | 86% | 95% | $0 | 4% | 339 |
| Half the bankroll in $1 tickets | +10% | 79% | 86% | $0 | 14% | 681 |
| Half the bankroll in $1 tickets | +25% | 67% | 69% | $0 | 31% | 1277 |
| Half the bankroll in $1 tickets | +50% | 50% | 50% | $0 | 50% | 1977 |
| Blaine's rule (half in $1 tickets under $20; 25% over 5 tickets from $20) | -31% | 96% | 100% | $0 | 0% | 40 |
| Blaine's rule (half in $1 tickets under $20; 25% over 5 tickets from $20) | +0% | 83% | 100% | $0 | 0% | 81 |
| Blaine's rule (half in $1 tickets under $20; 25% over 5 tickets from $20) | +10% | 77% | 99% | $0 | 1% | 114 |
| Blaine's rule (half in $1 tickets under $20; 25% over 5 tickets from $20) | +25% | 68% | 95% | $0 | 5% | 189 |
| Blaine's rule (half in $1 tickets under $20; 25% over 5 tickets from $20) | +50% | 52% | 71% | $0 | 28% | 389 |
| Recommended: 10% in $1 tickets (min 1) | -31% | 67% | 100% | $0 | 0% | 48 |
| Recommended: 10% in $1 tickets (min 1) | +0% | 53% | 91% | $0 | 8% | 243 |
| Recommended: 10% in $1 tickets (min 1) | +10% | 48% | 82% | $0 | 17% | 482 |
| Recommended: 10% in $1 tickets (min 1) | +25% | 43% | 69% | $0 | 31% | 906 |
| Recommended: 10% in $1 tickets (min 1) | +50% | 34% | 49% | $550 | 51% | 1636 |
| Quarter-Kelly | -31% | full Kelly is $0: no bet | | | | |
| Quarter-Kelly | +0% | full Kelly is $0: no bet | | | | |
| Quarter-Kelly | +10% | 0% | 0% | $7 | 34% | 21 |
| Quarter-Kelly | +25% | 0% | 22% | $4 | 37% | 75 |
| Quarter-Kelly | +50% | 0% | 41% | $16 | 50% | 294 |
| Half-Kelly | -31% | full Kelly is $0: no bet | | | | |
| Half-Kelly | +0% | full Kelly is $0: no bet | | | | |
| Half-Kelly | +10% | 0% | 14% | $3 | 31% | 45 |
| Half-Kelly | +25% | 0% | 53% | $0 | 34% | 182 |
| Half-Kelly | +50% | 2% | 49% | $72 | 51% | 443 |

**Start $20:**

| Policy | Edge | Ruined by round 30 | Ruined by round 200 | Median final | Ends above start | Tickets per path |
|---|---|---|---|---|---|---|
| Half the bankroll in $1 tickets | -31% | 98% | 100% | $0 | 0% | 64 |
| Half the bankroll in $1 tickets | +0% | 82% | 94% | $0 | 6% | 438 |
| Half the bankroll in $1 tickets | +10% | 72% | 81% | $0 | 19% | 910 |
| Half the bankroll in $1 tickets | +25% | 59% | 61% | $0 | 39% | 1592 |
| Half the bankroll in $1 tickets | +50% | 39% | 39% | $1728 | 61% | 2443 |
| Blaine's rule (half in $1 tickets under $20; 25% over 5 tickets from $20) | -31% | 94% | 100% | $0 | 0% | 51 |
| Blaine's rule (half in $1 tickets under $20; 25% over 5 tickets from $20) | +0% | 78% | 100% | $0 | 0% | 105 |
| Blaine's rule (half in $1 tickets under $20; 25% over 5 tickets from $20) | +10% | 71% | 99% | $0 | 1% | 139 |
| Blaine's rule (half in $1 tickets under $20; 25% over 5 tickets from $20) | +25% | 60% | 94% | $0 | 6% | 229 |
| Blaine's rule (half in $1 tickets under $20; 25% over 5 tickets from $20) | +50% | 43% | 66% | $0 | 34% | 459 |
| Recommended: 10% in $1 tickets (min 1) | -31% | 55% | 100% | $0 | 0% | 62 |
| Recommended: 10% in $1 tickets (min 1) | +0% | 40% | 88% | $0 | 10% | 332 |
| Recommended: 10% in $1 tickets (min 1) | +10% | 36% | 77% | $0 | 21% | 626 |
| Recommended: 10% in $1 tickets (min 1) | +25% | 30% | 60% | $0 | 40% | 1185 |
| Recommended: 10% in $1 tickets (min 1) | +50% | 23% | 40% | $1291 | 60% | 1963 |
| Quarter-Kelly | -31% | full Kelly is $0: no bet | | | | |
| Quarter-Kelly | +0% | full Kelly is $0: no bet | | | | |
| Quarter-Kelly | +10% | 0% | 0% | $12 | 37% | 28 |
| Quarter-Kelly | +25% | 0% | 13% | $13 | 44% | 101 |
| Quarter-Kelly | +50% | 0% | 31% | $123 | 60% | 377 |
| Half-Kelly | -31% | full Kelly is $0: no bet | | | | |
| Half-Kelly | +0% | full Kelly is $0: no bet | | | | |
| Half-Kelly | +10% | 0% | 8% | $8 | 36% | 61 |
| Half-Kelly | +25% | 0% | 43% | $2 | 42% | 239 |
| Half-Kelly | +50% | 0% | 39% | $373 | 60% | 537 |

**Other multiples, ruined by round 200 (start $15 / $20):**

| Multiple | Edge | Half in $1 | Blaine rule | Recommended 10% | Quarter-Kelly | Half-Kelly |
|---|---|---|---|---|---|---|
| 10x | +0% | 93% / 91% | 99% / 98% | 83% / 77% | no bet / no bet | no bet / no bet |
| 10x | +25% | 46% / 36% | 63% / 56% | 45% / 35% | 31% / 21% | 44% / 32% |
| 10x | +50% | 22% / 14% | 25% / 18% | 22% / 14% | 22% / 13% | 23% / 14% |
| 30x | +0% | 96% / 95% | 100% / 100% | 94% / 92% | no bet / no bet | no bet / no bet |
| 30x | +25% | 78% / 72% | 99% / 99% | 78% / 72% | 8% / 4% | 47% / 36% |
| 30x | +50% | 64% / 55% | 92% / 90% | 63% / 54% | 40% / 30% | 59% / 50% |

What stands out:
- With the measured edge (-31%) every policy is ruined: 99-100% by round 200 for the half and 25% rules, 100% for the recommended 10%, and 96% / 95% for one $1 ticket a round. The recommended rule only slows it: 67% ruined by round 30 versus 96-99% for Blaine's rules (start $15).
- At 0% edge (break-even after fee and vig) ruin by round 200 is still 75-100%: one $1 ticket a round 75-81%, the recommended 10% rule 88-91%, half in $1 tickets 94-95%, Blaine's rule 100%. At a 5% hit rate and $1 minimum stakes, a $15-$20 bankroll is a coin flip to survive 30 rounds at best (one ticket a round: 36-47% ruined by round 30).
- Even at +25% edge, Blaine's rule is ruined 94-95% of the time by round 200 and median final is $0; quarter-Kelly is ruined 13% ($20) to 22% ($15). Even Kelly-size stakes are hurt by the $1 minimum: half-Kelly at +25% is ruined 43-53%.
- At +50% edge the half-bankroll rule ends above the start 50% (start $15) to 61% (start $20) of the time because it is a coin flip between ruin and compounding; quarter-Kelly ends above start 50%-59% with lower ruin (41% / 31%). Nothing here is near-safe.

### 1e. Recommendation

- **Measured edge is zero or negative, so the Kelly fraction is $0.** Any stake now is the price of information. Expected cost per round = fraction x 31% at today's prices: the half rule burns about 15.5% of bankroll per round, the 25% rule about 7.8%, a 10% rule about 3.1%.
- **Recommended: 10% of bankroll per round as whole $1 tickets, at least 1 ticket, at most 2-3 until Tier 1 is met** (1 ticket at $3-$19, 2 at $20-$29, 3 at $30-$39). This is the smallest fraction that still adds one graded 10x-30x ticket per round; going below one ticket is not possible with the $1 minimum.
- **Blaine's fractions: no, and 50% under $20 is the worse one.** Half in $1 tickets puts 7 tickets ($7, 47%) on a $15 bankroll and is ruined by round 30 in 86% of the break-even runs (vs 53% for the 10% rule). The 25%-at-$20 rule is ruined 78% by round 30 at break-even. At 20x both need an edge near +50% to grow, and nothing measured supports that.
- **Cheapest way to get the sample: shop for price, not size.** The fair ratio is observable at quote time, before buying. Buy only quotes at fair ratio 0.85 or higher (9 or fewer legs, 0.89 median; the best 16-17 leg ticket seen was 0.93) and log the rest as paper. Required per-leg edge falls from +2.35% (fair 0.69, 16 legs) to +0.7% (fair 0.89). Legs can also be graded without buying anything: every candidate leg and quote logged with its ask and graded the next day gives hundreds of legs a day at $0, which is the leg-level half of the trigger below.
- **Do not size from the model.** The model p has no information beyond the ask on placed legs (Blindspots Dec 8: hit .831 vs ask .833); sizing uses ask-implied joint, with the measured hit/ask ratio applied per leg.

## 2. Scale-up trigger

Definitions, all from live fills and settlements joined to the jsonl legs:
- Per ticket i: implied p_i = (cost + fee) / contracts = 1 / all-in multiple. Hit = settlement revenue above $0. mu = sum of p_i is the expected hit count at break-even; W = hits.
- **rho = true hit rate / implied rate.** rho > 1 means positive expected value after fee and maker discount. The ticket-level test is exact Poisson-binomial, each ticket weighted by its own p_i: lower bound rho_L(alpha) is the largest rho with P(X >= W | rho p_i) <= alpha. Upper bound rho_U is the smallest rho with P(X <= W | rho p_i) <= alpha. Posterior P(rho > 1) with a Gamma(1,1) prior is printed as a cross-check, not used as a trigger.
- **Leg level:** hit/ask over graded legs of all placed tickets (open tickets too; counting only legs of settled tickets would over-sample misses, since a lost parlay settles at its first miss). Game-cluster bootstrap (2,000 draws) for the bound. **r_req** is the per-leg ratio the paid prices demand: r_req = (product of 1/fair ratio_i)^(1/total legs). A leg hit/ask lower bound at or above r_req means the legs, at the prices paid, give ticket EV of at least 1.00.

### Tiers (count only tickets placed from Dec 9 on; sample resets at each tier change)

| Step | What changes | Must all be true |
|---|---|---|
| **Tier 0 (now)** | $1 tickets, about 10% of bankroll per round, 10x-30x | none |
| **Tier 1** | Stake per ticket $1 to $2; round cap 15% of bankroll (or quarter-Kelly of the lower bound if smaller, never under $1) | at least 60 graded tickets and at least 5 hits; ticket-level 90% lower bound rho_L >= 1.00 (P(X >= W at rho = 1) <= 0.10); at least 600 graded legs in at least 50 games; leg hit/ask 90% lower bound >= r_req |
| **Tier 2** | Raise multiples from 10x-30x to 30x-100x, stake up to quarter-Kelly of rho_L - 1 (round cap 25%) | at least 200 graded tickets and at least 12 hits; ticket-level 95% lower bound rho_L >= 1.00; at least 1,500 graded legs in at least 100 games; leg hit/ask 95% lower bound >= r_req (recomputed at the new leg counts); graded all-in P&L above $0 |
| **De-scale one tier** | back to Tier 0 or 1 | the last 60 graded tickets have P(X <= W at rho = 1) <= 0.10; or drawdown of 35% from peak bankroll; or the leg hit/ask 90% upper bound falls under r_req |
| **Stop** | information minimum only: at most 1 $1 ticket a day, paper otherwise; tell Grok Bot | at least 100 graded tickets and P(X <= W at rho = 1) <= 0.05; or bankroll under $1 |

How many tickets each tier likely needs (simulated, M = 20x, check every 25 tickets up to 600, 4,000 runs each; `scaleup_power.py`):

| True rho (edge) | Tier 1 passes by 300 / by 600 tickets, median | Tier 2 (95%) passes by 300 / by 600, median | Stop fires by 300 / by 600 |
|---|---|---|---|
| 0.69 (measured price gap, legs at ask) | 3% / 3%, 75 | 0.2% / 0.3% | 42% / 67% |
| 0.85 | 9% / 10%, 100 | 2% / 3% | 20% / 32% |
| 1.00 (break-even) | 21% / 27%, 125 | 8% / 13%, 263 | 8% / 11% |
| 1.10 (+10%) | 32% / 44%, 175 | 14% / 25%, 275 | 6% / 7% |
| 1.25 (+25%) | 50% / 69%, 175 | 31% / 52%, 275 | 3% / 3% |
| 1.50 (+50%) | 78% / 94%, 125 | 63% / 88%, 225 | 1% / 1% |
| 2.00 (+100%) | 99% / 100%, 75 | 96% / 100%, 200 | 0% / 0% |

Plain reading: the ticket-level tier needs 125-175 tickets at +25% to +50%, and a promotion at a true +25% edge is still a coin flip within 300 tickets. A false Tier 1 promotion when the true rate is 0.69 of break-even is 3% (10% at 0.85), and because a promotion also needs the leg bound, the real figure is lower. Hit-count tests are slow because a 10x-30x ticket hits only 3%-10% of the time. The leg-level bound is much faster (per-leg misses are common): for 16 legs at 0.88 asks and fair ratio 0.89, a true leg edge of +3% clears the bound in about 38 tickets, +4% in about 18; at fair ratio 0.69 it needs +4% (about 72 tickets) and +6% (about 15). At fair ratio 0.69 a leg edge under +2.35% never clears it. That is why Tier 1 requires both tests, and why the cheapest first step is to improve the price paid (section 1e).

Funding the sample: at expected return $0.69 per $1, 175 tickets cost about $54 in expected loss; from $15 at one ticket per round with true +25% edge, 64% of simulated paths are ruined within 200 rounds, so reaching 175 tickets alive is about a one-in-three event. If the edge is zero, the bankroll runs out near B / $0.31 tickets (about 10 at $3, 48 at $15, 65 at $20). The trigger can only be reached from this bankroll if the edge is real, from new deposits, or from paper tracking at $0.

## 3. Tracker

`python3 research/risk/scaleup_tracker.py [--since 2026-12-09] [--offline] [--no-legs] [--no-write] [--out PATH]`

It does GET-only calls (balance, fills, settlements, unresolved leg markets), joins the jsonl legs by market ticker, uses slate_date or ts_pt (or the fill date in PT if the ticket has no jsonl row) for the date, prints progress toward each tier and writes `scaleup_tracker_latest.json`. Checked: the Poisson-binomial functions equal scipy's binomial tail for equal p, and the printed lower bound maps back to alpha (rho_L = 0.4904 for 5 hits in 100 tickets at p = 0.05 gives P = 0.1000). Leg cache: `leg_results_cache.json`.

**Current output, default `--since 2026-12-09` (8:25 PM PT):**
```
SCALE-UP TRACKER  tickets since 2026-12-09   (live GET 2026-12-08 20:25 PT)
Bankroll: cash <redacted> + open mark $2.94 = $3.05
Tickets: 0 placed, 0 graded, 0 open | graded all-in $0.00, revenue $0.00, P&L $+0.00 | mean multiple n/ax
Ticket level: no graded tickets yet
Leg level: no graded legs yet (r_req n/a)
Sample P&L path: cum $+0.00, peak $+0.00, drawdown from peak $0.00 (0% of peak bankroll proxy)

Tier 1: stake $1 -> $2 per ticket (round cap 15% of bankroll)  -> not met
  [ ] graded tickets >= 60: 0 vs 60  (0% of the way)
  [ ] hits >= 5: 0 vs 5  (0% of the way)
  [ ] ticket-level 90% lower bound on rho >= 1.00 (hits beat sum of implied p): n/a vs 1.000
  [ ] graded legs >= 600: 0 vs 600  (0% of the way)
  [ ] distinct games >= 50: 0 vs 50  (0% of the way)
  [ ] leg hit/ask 90% lower bound >= r_req (price-required per-leg ratio): n/a vs n/a

Tier 2: raise multiples 10-30x -> 30-100x (and stake to quarter-Kelly of the lower bound)  -> not met
  [ ] graded tickets >= 200: 0 vs 200  (0% of the way)
  [ ] hits >= 12: 0 vs 12  (0% of the way)
  [ ] ticket-level 95% lower bound on rho >= 1.00 (hits beat sum of implied p): n/a vs 1.000
  [ ] graded legs >= 1500: 0 vs 1500  (0% of the way)
  [ ] distinct games >= 100: 0 vs 100  (0% of the way)
  [ ] leg hit/ask 95% lower bound >= r_req (price-required per-leg ratio): n/a vs n/a
  [ ] graded all-in P&L > $0: 0 vs 0.000

Current tier by this sample: 0
```

**Test on existing data, `--since 2026-12-04` (live GET 8:24 PM PT; saved as `scaleup_tracker_test_since_2026-12-04.json`):**
```
SCALE-UP TRACKER  tickets since 2026-12-04   (live GET 2026-12-08 20:24 PT)
Bankroll: cash <redacted> + open mark $2.94 = $3.05
Tickets: 24 placed, 21 graded, 3 open | graded all-in $26.80, revenue $0.00, P&L $-26.80 | mean multiple 201.5x
Ticket level: hits 0 vs 0.41 expected at break-even (sum of implied p); rho_hat 0.00
  P(X>=hits | rho=1) 1.000   P(X<=hits | rho=1) 0.653   rho 90% LCB 0.00   rho 95% LCB 0.00   rho 95% UCB 5.65   posterior P(rho>1) 0.244
Leg level: 347 graded legs in 69 games, hit 0.8127 vs ask 0.8542, ratio 0.9514 (90% LCB 0.9145, 95% LCB 0.9029); price-required per-leg ratio r_req 1.0121
Sample P&L path: cum $-26.80, peak $+0.00, drawdown from peak $26.80 (90% of peak bankroll proxy)

Tier 1: stake $1 -> $2 per ticket (round cap 15% of bankroll)  -> not met
  [ ] graded tickets >= 60: 21 vs 60  (35% of the way)
  [ ] hits >= 5: 0 vs 5  (0% of the way)
  [ ] ticket-level 90% lower bound on rho >= 1.00 (hits beat sum of implied p): 0.000 vs 1.000
  [ ] graded legs >= 600: 347 vs 600  (58% of the way)
  [x] distinct games >= 50: 69 vs 50  (100% of the way)
  [ ] leg hit/ask 90% lower bound >= r_req (price-required per-leg ratio): 0.915 vs 1.012

Tier 2: raise multiples 10-30x -> 30-100x (and stake to quarter-Kelly of the lower bound)  -> not met
  [ ] graded tickets >= 200: 21 vs 200  (10% of the way)
  [ ] hits >= 12: 0 vs 12  (0% of the way)
  [ ] ticket-level 95% lower bound on rho >= 1.00 (hits beat sum of implied p): 0.000 vs 1.000
  [ ] graded legs >= 1500: 347 vs 1500  (23% of the way)
  [ ] distinct games >= 100: 69 vs 100  (69% of the way)
  [ ] leg hit/ask 95% lower bound >= r_req (price-required per-leg ratio): 0.903 vs 1.012
  [ ] graded all-in P&L > $0: -26.797 vs 0.000

Current tier by this sample: 0   FLAGS: DE-SCALE: drawdown 90% of peak bankroll proxy (>= 35%)
```
The drawdown flag on this test is expected (the Dec 4-8 sample is all losses: 21 graded tickets, 0 hits, -$26.80, against 0.41 expected hits at break-even, so no tier or stop signal from hits yet).

## 4. Caveats

- "Rounds" are placement days; the sim does not model a dependency between tickets placed the same day (disjoint games only). Shared games raise ruin.
- p = (1+e)/M assumes the price-implied hit rate 1/M at the filled all-in price. Kalshi quotes after partial fills can be worse than the posted multiple; the multiples used here are filled all-in multiples.
- The fair ratio assumes independent legs at their asks. Same-game legs are positively correlated (D about 1.3-1.5), which raises the joint; the no-shared-games rule removes that, so use the full vig.
- The live API's fill history starts Oct 9 (older fills are in the historical tier and are not in the band table above).
- Leg results use public market results at the time of the pull; 135 legs were still active tonight and are excluded.
- Open mark of $2.9405 comes from /portfolio/balance portfolio_value; it is the exchange's mark, not cash.
