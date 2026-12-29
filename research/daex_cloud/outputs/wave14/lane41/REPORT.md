# Lane 41: reconciling Lane 37's reachability dispute with Lane 33

**Every metric is synthetic. No real out-of-sample edge is claimed.**

**Verdict: Lane 37 is right.** All the disputed claims in the brief reproduce. Lane 33's finding that small slates cannot reach the top ladders is wrong for NBA 500x and NHL 1000x.

**Independence caveat:** the same chat wrote Lane 33. `reconcile_reachability.py` shares no code with either lane and uses a different method, but it takes the same synthetic inputs.

## Method

- **Reachability (exact):** each leg multiplies gross by more than 1, so the maximum takes the 3 lowest-p safe legs in every game.
- **Witness routes:** several feasible starting points, then add, drop and swap moves. Each witness is a legal route.
- **Upper bound:** a Lagrangian relaxation, maximised game by game. It covers every legal route, including those no search visited.

## Lane 37 claims

| Claim | Result |
|---|---|
| NBA 500x is reachable | **Reproduces.** Maximum gross 586x; 24-leg witness |
| NHL 1000x is reachable | **Reproduces.** Maximum gross 1671x; 22-leg witness |
| NBA 1000x is unreachable | **Reproduces.** Maximum gross 586x (exact) |
| A search improves penalised EV in all 21 Lane 33 cells | **Reproduces**, by .057 to .189 |
| All searched EV values are negative | **Reproduces, and is stronger:** no legal route in any of the 23 reachable cells exceeds −.229 |

Lane 37's 23 penalised EVs match my witnesses to within .0001, and none exceeds its upper bound. My upper bounds sit at most .039 above the witnesses, so little EV is left to find.

## Selected cells

| Cell | Lane 33 EV | Lane 37 EV | Lane 41 EV | EV upper bound | Best possible fill/fair |
|---|---|---|---|---|---|
| NBA 500x | infeasible | −.6727 | −.6727 | −.6553 | .371 |
| NHL 1000x | infeasible | −.6965 | −.6965 | −.6955 | .327 |
| NFL 100x | −.4693 | −.2800 | −.2800 | −.2410 | .816 |
| NFL 1000x | −.7179 | −.5444 | −.5444 | −.5400 | .495 |

## Additional findings

- **Reachable is not placeable.** In 7 cells no legal route can reach the .60 fill/fair floor under the declared penalty: NBA 250x and 500x, NHL 250x, 500x and 1000x, and NFL 500x and 1000x. Both recovered cells are among them. Here fill/fair means quoted gross × penalised joint p.
- **16-leg limit.** `outputs/lane31` implements a GB-145 rule set that vetoes more than 16 legs. Within 16 legs only 6 of 24 cells are reachable: MLB, NCAAB, NFL and NHL 100x, and NCAAF 100x and 250x. Which rules govern these combos is undecided.

## What remains a synthetic assumption

- 7% fee on profit. The actual combo fee schedule was not checked.
- Quote = p + .01, and combo quote = product of leg quotes.
- Slate sizes, 4 players per game, p ranges and the 3-per-game limit. Every reachability result depends on these.
- Same-game penalties and their **sign**. The "EV is always negative" result holds for any penalty ≥ 0, because each leg is quoted above its hit probability. It need not hold if correlation is positive.
- That 17 to 35 leg combos are accepted, and that sub-cent quotes exist.
- Protected Picks one-miss payouts are not modelled.

Lane 37's other claims (guard bugs, missing stake and cap disclosure, power calculation, cap stress test) were outside this brief and are not re-tested here.

## Preregistered real-data OOS plan (not run)

1. **Freeze** code, fee formula, penalties, the .60 floor, both routing rules and the leg limit before collecting.
2. **Window:** starts no earlier than 2027-02-26. The holdout, 2026-12-28 to 2027-02-25, is never used. Each core-6 sport is observed for its first 8 in-season weeks on or after that date.
3. **Snapshot at decision time:** every eligible leg's p and quote, game, player, and the venue's combo quote and fee for each route requested. Record refusals and leg limits. No bets.
4. **Primary endpoints, per sport and ladder:**
   - share of slates where each ladder is reachable;
   - actual combo gross divided by the product of leg gross;
   - share of routes meeting .60 fill/fair;
   - model EV at the actual quote, search route against highest-p route, paired by slate.
5. **Calibration:** Brier score and ECE of leg p against outcomes, and observed against expected same-game pair hit rate, allowing negative penalties.
6. **Inference:** bootstrap clustered by slate date, Bonferroni across six sports (α = .05/6).
7. **Decision rules:** adopt the search route only if its paired EV gain interval is above zero and calibration does not worsen. Treat a penalty as transferred to a sport only if its out-of-sample interval covers it. No ladder-level profit claim: joint hit counts will be too small.

## Run

```
PYTHONDONTWRITEBYTECODE=1 python3 outputs/lane41/reconcile_reachability.py
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s outputs/lane41 -p 'test_*.py' -v
```
