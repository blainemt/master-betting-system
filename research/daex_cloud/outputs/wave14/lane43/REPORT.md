# Lane 43: the fill/fair floor and the GB-145 16-leg conflict

**Every metric is synthetic. No real out-of-sample edge is claimed.** This report does not decide which GB-145 definition is authoritative. The same chat wrote Lane 33, so treat this as a re-check rather than a fully independent review.

## Lane 37 point 1: fill/fair

| Claim | Result |
|---|---|
| Lane 33 omitted the floor | **Reproduces, with context.** It did not model or analyse it, though its report says "not modelled". It never mentions .405 |
| 11 of 21 routed cells fall below .60 under the penalised model | **Reproduces.** NBA 100x, 250x; NFL 100x, 250x, 500x, 1000x; NHL 100x, 250x, 500x; MLB 500x, 1000x |
| .405 on the 20-leg example gives EV −.623 | **Reproduces** (−.62297) |

Context that changes how to read these:

- **All 11 depend on the penalty.** Under independence, 0 of 21 are below .60.
- **The definition matters.** Here, as in Lane 37, fill/fair = quoted gross × model joint p. Using payout net of fee gives **13** below .60. The bundle does not define it.
- **−.623 describes a fill the floor would reject.** .405 is below .60. A fill at exactly .60 still gives EV −.442. Break-even needs fill/fair 1.075.
- .405 is one observed wave median (Lane 2 brief). It replaces the 1c markup in the example and is not added to it.
- **Lane 31 checks fill/fair per leg, not per combo.** Its liquidity gate vetoes .599 and passes .600, but **passes a quote with no `fill_fair` at all**. `evaluate_gb145` does not check fill/fair.

## Lane 37 point 2: GB-145

| Claim | Result |
|---|---|
| All 21 Lane 33 routes exceed 16 legs | **Reproduces** (19 to 35) |
| Lane 31's CLA-304 GB-145 pack vetoes more than 16 legs | **Reproduces.** Run on all 21 routes, it vetoes every one, for the leg cap alone |
| That CLA-304 pack also has joint floors | **Disputed.** `evaluate_gb145` checks no joint floor. The floors are in the CLA-305 booster table; `marginal_leg_effect` has a separate .001 stop. A 16-leg ticket with a near-zero joint passes CLA-304 |

The floors exist in Lane 31, so the conflict is real. Only their location is misstated.

## Consequences of each rule

| Rule set | What happens |
|---|---|
| Lane 33 (no leg limit) | 21 of 24 cells routed by highest p; all negative EV. Lower-p routing reaches 23 (Lane 41) |
| CLA-304 as coded (≤16 legs) | All 21 routes vetoed. Only 6 cells are reachable with ≤16 legs: MLB, NCAAB, NCAAF, NFL, NHL 100x and NCAAF 250x |
| CLA-304 plus the CLA-305 joint floors | See below |

Cutting a Lane 33 route to 16 legs passes CLA-304 but no longer reaches its ladder.

**Joint floors.** Each floor times its ladder is .8 at 100x and exactly 1.0 at 250x, 500x and 1000x. A route reaching the ladder gross meets the floor only if gross × joint ≥ that product. With every leg quoted above its hit probability, gross × joint < 1, so **the 250x–1000x floors cannot be met by any such route.** At 100x, none of Lane 33's routes meets .008.

Best routes found within 16 legs (all reach .60 fill/fair and pass CLA-304):

| Cell | Legs | Fill/fair indep → pen | EV indep → pen | Meets joint floor indep / pen |
|---|---|---|---|---|
| MLB, NCAAB, NCAAF 100x | 14 | .822 → .822 | −.235 → −.235 | yes / yes |
| NFL 100x | 15 | .814 → .774 | −.242 → −.280 | yes / no |
| NHL 100x | 14 | .822 → .643 | −.235 → −.401 | yes / no |
| NCAAF 250x | 16 | .796 → .796 | −.259 → −.259 | no / no |

The penalised column optimises with the penalty; the independent column without it. These routes come from a binned search, so a "no" at 100x means none was found. For NCAAF 250x it is certain.

Not evaluated: CLA-305's booster-count caps (6/8/10/12), because these synthetic routes have no core/booster split. The pool has no team ids, so CLA-304's same-team correlation warning could not trigger. CLA-304 also uses a $50 player cap; Lane 33 used $25.

## Verified vs hypothesized

**Verified (synthetic inputs):** the counts and EVs above, Lane 33 route reconstruction, and the behaviour of Lane 31's gates as coded.

**Hypothesized:** the 7% profit fee, p + .01 quotes, combo quote as the product of leg quotes, penalties and their sign, slate sizes, the joint floors and 16-leg cap as policy, and that long combos are accepted.

## Open decisions for the owner

1. Which GB-145 definition governs these combos, and does the 16-leg cap apply to Kalshi? Lane 31 names it a Dabble cap. The Dabble rule says exactly 16; the gate allows 16 or fewer.
2. Is fill/fair a combo-level rule, on gross or net payout, and should a missing value fail?

## Preregistered OOS scoring plan (not run)

1. **Freeze** both rule sets, both fill/fair bases, fee formula, penalties and code before collecting.
2. **Window:** no data before 2027-02-26, so the 2026-12-28 to 2027-02-25 holdout is never used. Each core-6 sport is observed for its first 8 in-season weeks from then.
3. **Log at decision time,** without placing bets: leg p and quotes, the actual combo quote and fee, fair value inputs, leg count, game ids, refusals, and every route either rule set vetoes.
4. **Endpoints by sport and ladder:** share of requested routes meeting .60 on each basis; share of requests with missing `fill_fair`; median actual combo gross over the product of leg gross; share reachable under ≤16 and uncapped; EV at actual quotes.
5. **Calibration:** Brier and ECE of leg p; observed against expected same-game pair rate, negative penalties allowed.
6. **Inference:** bootstrap clustered by slate date, α = .05/6 across sports.
7. **Decisions:** results inform, but do not by themselves choose, the authoritative definition. Never lower the .60 floor on these results. No ladder-level profit claim, since joint hits will be too few.
