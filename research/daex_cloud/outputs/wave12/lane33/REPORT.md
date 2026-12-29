# Lane 33: GB-145 combo-multiplier audit across the core 6 (CLA-580)

**All metrics are synthetic. Nothing here is a real out-of-sample edge.** No GB-145 source document or data is in this bundle. This audits the multiplier logic as the brief describes it, not any original GB-145 figures.

## Method

- Gross multiplier G = product of 1/quote. Net return = 1 + (G − 1)(1 − f), fee on profit only. EV per $1 = joint p × net − 1.
- Independent joint = product of leg p. Penalised joint = that × (1 − c)^m, where m counts same-game leg pairs and c is declared per sport.
- Declared assumptions: f = .07, quote = p + .01, at most 3 legs per game, 4 players per game, date 2026-12-26.
- Routing takes the safe rungs with the highest p until **gross** ≥ ladder. A capped player is skipped for another player's safe rung. Tighter rungs are never selected.
- Protected Picks must be enabled and `*PROT` is required on YES props. **Its one-miss payout terms are not modelled**: every figure assumes all legs must hit.

## Findings

1. **The algebra is sport-independent.** Identical inputs under six sport labels give identical outputs. This is true by construction and is not evidence that leg behaviour transfers.
2. **At fair quotes, EV = −f(1 − P).** At ladder-sized multipliers the fee therefore costs almost the whole rate f (−.0696 for 20 legs at .77).
3. **Markup compounds.** For 20 legs at .77, quoting 1 point above p cuts G from 186.3x to 143.9x and EV from −.070 to −.281.
4. **A gross ladder is not a net ladder.** A 7% fee on profit means 100x net needs 107.45x gross, 250x needs 268.74x, 500x needs 537.56x and 1000x needs 1075.19x.
5. **Where many legs share games, the declared penalty matters more than the fee.** For example, it moves NFL 1000x EV from −.359 to −.718, while the whole fee rate is .07.
6. **Small slates cannot reach the top ladders** under these caps: NBA 500x and 1000x, and NHL 1000x. This follows from the assumed 8-game slates, not from the sports themselves.

## Per-sport transfer table (synthetic)

Legs / same-game pairs, then EV per $1 independent → penalised.

| Sport | games, p range, c | 100x | 250x | 500x | 1000x |
|---|---|---|---|---|---|
| NBA | 8, .72–.82, .03 | 21/18, −.29 → −.59 | 24/24, −.31 → −.67 | infeasible | infeasible |
| NFL | 14, .70–.80, .05 | 20/6, −.28 → −.47 | 24/10, −.32 → −.59 | 26/12, −.33 → −.64 | 29/16, −.36 → −.72 |
| NHL | 8, .68–.80, .04 | 19/14, −.27 → −.59 | 22/20, −.30 → −.69 | 24/24, −.32 → −.75 | infeasible |
| NCAAB | 40, .70–.82, .03 | 24/0, −.31 → −.31 | 28/0, −.34 → −.34 | 32/0, −.37 → −.37 | 35/0, −.40 → −.40 |
| NCAAF | 30, .69–.81, .05 | 22/0, −.29 → −.29 | 26/0, −.33 → −.33 | 29/0, −.35 → −.35 | 32/2, −.38 → −.44 |
| MLB | 14, .69–.79, .02 | 19/5, −.27 → −.34 | 23/9, −.31 → −.42 | 25/11, −.33 → −.46 | 28/14, −.35 → −.51 |

Dabble 16-leg joint p, independent → penalised. This is joint probability only; Dabble payouts are not a product of quotes and are not modelled.

| NBA | NFL | NHL | NCAAB | NCAAF | MLB |
|---|---|---|---|---|---|
| .0258 → .0202 | .0214 → .0193 | .0155 → .0112 | .0374 → .0374 | .0295 → .0295 | .0174 → .0167 |

Exposure cap: with the top player capped, the router substituted another player in every feasible cell. Leg counts stayed equal or fell by one, because removing the safest leg raises the multiplier. Full figures are in `results_summary.json`.

## Verified vs hypothesized

**Verified by tests:** the multiplier, fee and joint formulas (independence checked by enumeration), the −f(1 − P) identity, the sport, date, `*PROT`, stake and 16-leg guards, and substitution to a different player's safe rung.

**Hypothesized or unverified:**
- Fee-on-profit at 7%. This is the brief's model with an assumed rate. From memory, Kalshi's standard fee is price-based per contract rather than a share of profit; combo fees must be checked against the current schedule.
- The markup, sport profiles, penalties and caps.
- The **sign** of same-game correlation. Positive correlation would raise joint p. The penalty is a stress assumption, and it also assumes the quote does not adjust for correlation.
- That combo quotes equal the product of leg quotes, and that 20–35 legs are accepted.
- The 60% fill/fair floor is not modelled.

## Preregistered real-data OOS plan

1. **Freeze** fee formula, penalties, leg-selection rule and code version before collecting.
2. **Window:** collection starts no earlier than 2027-02-26, after the holdout. Each sport starts with its next in-season slate. Holdout dates are never used.
3. **Log at decision time:** leg p, leg quotes, the actual combo quote, stated fee, game ids and ladder. Log combos that are skipped or infeasible too. No bets are needed.
4. **Score multiplier and fee:** actual combo quote against product of leg quotes, and charged or scheduled fee against the model, by sport and leg count.
5. **Score legs:** hit rate, Brier and ECE by sport, with intervals clustered by game.
6. **Score correlation:** observed joint hit rate of same-game pairs against the product of their p. Fit c on the first half of each season and test on the second, allowing c to be negative.
7. **Score joint tail:** observed against expected wins, pooled, descriptive only unless the count below is met.
8. **Transfer rule:** a sport keeps the shared penalty only if its out-of-sample pair interval covers it. Correct for six sports (α = .05/6). Otherwise it is marked "not transferred".

**Power.** Detecting a true joint probability of half the model's takes about 22.9 expected wins (80% power, two-sided α = .05, Poisson, independent combos). At joint p ≈ .0076 that is about 3,000 non-overlapping combos; at p ≈ .0006, about 38,000. A 20% shortfall takes about 176 expected wins. Shared legs reduce the effective count further. **Ladder-level calibration is effectively untestable; validate legs and pairs instead.**
