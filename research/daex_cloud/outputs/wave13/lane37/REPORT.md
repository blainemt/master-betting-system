# Lane 37: adversarial audit of lane33 (GB-145 multiplier math)

**Every metric is synthetic. No real out-of-sample edge is claimed.** `audit_lane33.py` re-implements the math and search, and writes `audit_results.json`. It imports lane33 only to probe its input guards. lane33 was not modified.

**Verdict:** the arithmetic reproduces (399 values, no mismatches, both printed tables match). Several conclusions do not follow, because they describe lane33's "highest p first" router and not the slates or caps.

## Reproduced

| Claim | Result |
|---|---|
| G = product of 1/quote; profit-fee net; EV | Reproduces |
| Fair-quote EV = -f(1-P) | Reproduces (algebra and enumeration), under the profit-fee model only |
| 20 legs at .77: G 186.3x to 143.9x, EV -.070 to -.281 | Reproduces |
| Gross for net: 107.45 / 268.74 / 537.56 / 1075.19 | Reproduces |
| NFL 1000x EV -.359 to -.718 with the penalty | Reproduces, for c = .05 |
| Substitution in every feasible cell; leg count equal or one fewer | Reproduces (top player only) |
| Sample sizes 22.87 and 176 expected wins | Formula reproduces |
| Sport-independent algebra | True by construction, as lane33 says |

## Disputed

**1. "Small slates cannot reach the top ladders under these caps" is false for 2 of the 3 cells.** With safe rungs only, one leg per player and at most 3 per game:

- **NBA 500x is reachable.** A 24-leg slip gives 513x gross. The exact maximum is 586x.
- **NHL 1000x is reachable.** A 22-leg slip gives 1004x. The exact maximum is 1671x, which also clears 1000x net.
- **NBA 1000x is unreachable.** This part holds.

The router takes the highest p first, which gives the smallest multiplier per leg slot, and runs out of slots. Capping players therefore creates feasibility: NHL 1000x becomes feasible for lane33's own rule once the top 4 players are capped, and NBA 500x once the top 7 are. Reachable does not mean acceptable: both recovered cells have penalised fill/fair near .33-.35.

**2. The per-sport EV and leg/pair table measures the router, not the sports.** A search over the same legs and limits improves all 21 feasible cells, by +.057 to +.189 penalised EV and +.021 to +.089 independent EV. At a 1c markup, lower-p legs cost less EV per unit of multiplier.

| Cell | lane33 legs/pairs, penalised EV | Searched legs/pairs, penalised EV |
|---|---|---|
| NFL 100x | 20/6, -.469 | 15/1, -.280 |
| NHL 250x | 22/20, -.692 | 17/10, -.512 |
| NCAAB 1000x | 35/0, -.396 | 21/0, -.307 |

All searched values are still negative. The search uses .001 log-gross bins, so they are lower bounds on the best EV. A small case matches brute force.

**3. "The penalty matters more than the fee" is an input, not a finding.** The sizes of c are declared and the sign is unknown. For NFL 1000x, penalised EV is +.399 at c = -.05, -.120 at -.02, -.359 at 0 and -.718 at +.05. lane31's GB-145 pack treats same-game legs as positively correlated (rho .15 to .55), the opposite sign to lane33's penalty. lane33 does disclose that the sign is unverified.

**4. Material omission: fill/fair.** `bundles/LANE2` reports a median fill/fair of about .405 on one wave and requires at least .60. lane33 says the floor is not modelled and never mentions .405.

- Taking fill/fair as quoted G times model joint p, **11 of 21 routed cells fall below .60 under lane33's own penalised model**. None does under independence.
- Applying .405 to the 20-leg example gives EV -.623, against -.281 with the 1c markup.
- That one-wave figure may not transfer, and its exact definition is not in the bundle.

**5. Assumptions missing from the report.** The $5 stake and $25 player cap drive the substitution results but appear in neither the report nor the JSON `assumptions`. lane31 uses a $50 player cap.

**6. "Verified by tests: ... `*PROT`, stake guards" is overstated.** Observed behaviour:

- `stake=float('nan')` passes the stake check and disables the exposure cap, so a capped player lands on the slip.
- A YES prop written `side="yes"`, or with no `side`, is accepted without `*PROT`.

lane33's synthetic pool does not trigger either, so its numbers are unaffected. Fix both before reusing the router.

**7. Smaller points.**

- 10 of the 21 routed cells miss their ladder on a net basis. The table columns are gross ladders, which the table itself does not say.
- "80% power" at ratio .5 comes from an approximation. An exact equal-tailed Poisson test gives .739 (.794 at ratio .8), so about 3,000 combos is somewhat low.

**Cross-lane conflict, not adjudicated.** lane33 says no GB-145 source is in the bundle, which is right for `bundles/`. However, `outputs/lane31` implements a "CLA-304 GB-145" pack with a 16-leg veto and joint floors (.001 at 1000x). All 21 lane33 Kalshi routes exceed 16 legs. lane31 is another synthetic prototype, so someone who owns GB-145 needs to say which rules apply.

## Synthetic assumptions (not evidence)

- **Fee:** 7% of profit. From memory and unverified here, Kalshi's standard fee is price-based, f·P(1-P) per contract. Under that form the gross needed is 106.93 / 267.43 / 534.93 / 1069.93, so the gross-for-net conclusion changes little. Check the current combo fee schedule.
- **Quotes:** p + .01 per leg, combo quote = product of leg quotes, and sub-cent prices allowed.
- **Slates:** game counts, 4 players per game, p ranges, penalties.
- **Limits:** 3 legs per game, $5 stake, $25 cap.
- **Market access:** that 19-35 leg combos are accepted. Protected Picks one-miss terms are not modelled.
- **Dabble:** joint probability only, no payout or EV.

## Verified vs hypothesized

**Verified (on synthetic inputs):** the reproductions, the reachability results (exact maximum gross), the existence of better routes, the guard behaviour.

**Hypothesized:** every input above, the sign and size of correlation, the alternative fee form, and whether any of this holds for real markets.

## Preregistered real-data OOS scoring plan

Nothing below has been run. No bets are needed.

1. **Freeze** before collection: code hash, both fee formulas, both routing rules (highest-p and EV search), c per sport, the .60 floor, stake and cap.
2. **Window:** starts no earlier than 2027-02-26. The holdout 2026-12-28..2027-02-25 is never used. Each core-6 sport runs for its first 8 in-season weeks after that date, or its next season's.
3. **Log at decision time:** every leg's p and quote, the actual combo quote, stated fee, game, team, player, ladder, and every skipped or infeasible request. Both routers run on the same snapshot.
4. **Primary endpoints:**
   - Fee: mean absolute error of each fee formula against the charged or scheduled fee.
   - Quote: median of actual combo gross over the product of leg gross, and median fill/fair, with the share below .60.
   - Legs: Brier and log loss of p against the leg quote.
   - Correlation: observed same-game pair joint rate minus the product of p.
5. **Router comparison:** paired difference in model EV at actual combo quotes, plus reachability counts. This is not realized profit.
6. **Inference:** bootstrap clustered by game date. Bonferroni across six sports (alpha = .05/6). Estimate c on the first half of each sport's window and test on the second, with negative c allowed.
7. **Decision rules:** adopt a fee formula only if its error is at most 1 cent per contract. Keep c for a sport only if the second-half interval covers it, otherwise mark it "not transferred". Make no ladder-level profitability claim unless the exact-power sample size is reached.

## Next steps

1. Withdraw or reword lane33 finding 6.
2. Label the table as one router's output.
3. Fix the NaN stake and `side` guards.
4. Add the fill/fair floor and the cap amounts.
5. Settle the GB-145 definition against lane31.

## Run

```
PYTHONDONTWRITEBYTECODE=1 python3 outputs/lane37/audit_lane33.py
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s outputs/lane37 -p 'test_*.py' -v
```
