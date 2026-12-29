# Lane 31 — Kalshi combo marginal legs and MLB fatigue / quick-hook

Research only. This prototype never places a bet. Every number below comes from deterministic synthetic rows inside `combo_and_mlb_hook.py`. Nothing here was fit on market fills, Statcast, or a book.

Core sports are NBA, NFL, NHL, NCAAB, NCAAF, and MLB. Soccer, tennis, UFC, and any other sport are rejected. A point-in-time timestamp must be strictly before 2026-12-28 00:00 America/New_York. Calendar dates from 2026-12-28 through 2027-02-25 inclusive are the holdout and are rejected. Dates after 2027-02-25 are also rejected (`not_pre_holdout`). The Dec 26 liquidity template is dated 2026-12-26, so the template itself sits before the holdout. Its cutoffs are preregistered choices, not estimates recovered from a production file.

## Verified in this lane

The unit tests check closed forms and gate decisions on synthetic fixtures:

- Fee-zero break-even marginal hit probability equals the candidate quote.
- A 10% fee on profit raises that break-even above the quote.
- Deltas for multiplier, joint hit probability, and EV match the product formulas.
- A small-sample model probability can show a positive raw EV and still stop after shrinkage.
- Liquidity boundaries, non-core sports, `*PROT`, Protected Picks, dollar stakes, exposure substitution, booster caps, holdout timestamps, pitch-floor fatigue, and the TTO hook formula.

## Hypothesized

These were chosen before any scoring and were not tuned on outcomes: calibration prior 0.50 with 20 pseudo-counts, the Dec 26 liquidity table, GB-145 correlation scores, the $50 player cap, ladder hard caps and joint floors, the 1.5/2.5 mph and 80/150 rpm fatigue cuts, the hook prior mean 0.35, the bullpen modifier, the 0.65 outs haircut, and the 0.92 fatigue strikeout multiplier. They are not claimed to be optimal.

Joint hit probability is the independence product. For same-direction legs, positive correlation raises P(all hit) relative to that product, so the product is a conservative EV input. GB-145 still warns above rho 0.15 and vetoes above rho 0.40 because the multiplier does not pay for the extra variance.

## CLA-302 — marginal leg

Decimal gross multiplier of a leg is `1 / best_quote`. Combo gross `M` is the product. Net dollars returned per $1 staked if the combo wins, with fee `f` on profit only:

```
R(M) = 1 + (M - 1) * (1 - f)
EV   = J * R(M) - 1
```

`J` is the product of model hit probabilities. Adding a leg with model probability `p` and quote `q` gives:

```
delta_multiplier     = M * (1/q - 1)          when f = 0, and M'/M = 1/q in general
delta_joint_hit_prob = J * (p - 1)
delta_ev             = J * p * R(M/q) - J * R(M)
break_even p         = R(M) / R(M/q)
```

When `f = 0`, break-even `p` equals `q`. When `f > 0`, break-even `p` is strictly above `q`.

Worked synthetic case in `quantitative_snapshot` (one core leg at hit 0.80 / quote 0.70, candidate hit 0.70 / quote 0.58):

| Fee on profit | Break-even p | Delta multiplier | Delta joint | Delta EV per $1 |
| --- | ---: | ---: | ---: | ---: |
| 0.00 | 0.580000 | 1.034483 | -0.240000 | 0.236453 |
| 0.10 | 0.598129 | same gross path | -0.240000 | 0.188808 |

Calibrated hit probability shrinks the model toward 0.50:

```
p_cal = (p_model * n_eff + 0.50 * 20) / (n_eff + 20)
```

Stopping rule: stop when `p_cal` is below break-even, when the post-add joint is below 0.001, or when the add would be leg 17. The sample candidate has model hit 0.72, quote 0.60, and `n_eff` 8:

```
p_cal = (0.72 * 8 + 10) / 28 = 0.562857
```

Raw delta EV is +0.291212 per $1. Calibrated delta EV is -0.090137. The leg stops with `marginal_calibration_hurts_true_win_rate`. On the three-leg sample book the gross multiplier is 4.634779, the joint is 0.314160, and EV is +0.456062 per $1 before that leg is considered. The add would change the joint by -0.087965 and the gross multiplier by +3.089853.

## CLA-303 — Dec 26 tight liquidity

Spread is ask minus bid, rounded to 6 decimals so a quote that sits on a published cap is not vetoed by binary noise. Equal to the cap is still inside the hard gate. The warning band is the top quartile of that cap.

| Series | Max spread | Preferred depth (USD) | Thin veto depth | Max age (s) | Min contracts |
| --- | ---: | ---: | ---: | ---: | ---: |
| NBA | 0.03 | 500 | 250 | 60 | 50 |
| NFL | 0.03 | 500 | 250 | 60 | 50 |
| NHL | 0.05 | 250 | 100 | 45 | 25 |
| NCAAB | 0.06 | 200 | 80 | 45 | 20 |
| NCAAF | 0.05 | 250 | 100 | 45 | 25 |
| MLB | 0.04 | 300 | 120 | 60 | 30 |

Veto when spread is above the max, age is above the max, depth is below the thin cutoff, contracts are below the minimum, the book is crossed, or `fill_fair` is present and below 0.60. `fill_fair` of 0.60 passes. A missing `fill_fair` skips that check. Warn when spread or age is inside the top quartile of its cap, or when depth is at least the thin cutoff and still below the preferred depth. Any other sport is `reject`, not a soft warn.

## CLA-304 — GB-145

One pack returns pass, warn, veto, or reject. The ticket decision is the worst check.

| Check | Pass | Warn | Veto or reject |
| --- | --- | --- | --- |
| Sport | Core 6 | — | Anything else (`reject`) |
| Protected Picks | `protected_picks` is true | — | Off or missing |
| `*PROT` | Marker present on every YES player prop | — | YES player prop ticker lacks `*PROT` |
| Stake | Positive USD, at most two decimal places, at most $1000 | — | Contracts, shares, non-USD, sub-cent, non-positive |
| Cash | `cash_before_usd` at least the stake | Field missing | Cash below the stake |
| Legs | 16 or fewer (Dabble cap) | — | 17 or more |
| Independence | Max pairwise rho at most 0.15 | Rho above 0.15 and at most 0.40 | Rho above 0.40, duplicate ticker+side, or opposite sides of one market |
| Exposure | Player book plus this stake at most $50 | A different eligible player is substituted | Over the cap and no substitute |
| Booster role | Hit at least 0.55 and gross lift at least 1.15, liquidity not vetoed | — | Role is `booster` and any of those fail |

Same-game rho is 0.15 across teams, 0.25 on the same team, 0.55 for the same player, and 0.90 for the same player and stat. Opposite sides of one ticker are rho 1 and a conflict veto. A NO player prop does not need `*PROT`. A YES player prop does.

## CLA-305 — booster counts

The booster used in the sensitivity table is exchangeable: same hit probability 0.64 and same quote 0.55, independent of the core and of the other copies. That is a math table. It is not a list of admitted markets. Real boosters still have to pass CLA-306 one at a time.

Hard cap = min(ladder cap, max(0, 16 - core legs)).

| Ladder | Target | Structural cap | Joint floor | Sample hard cap | Optimal n | n that first clears the target | EV per $1 at optimal n | Gross at the cap | Joint at the cap | Hit-prob dilution ratio at the cap | Multiplier lift at the cap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100x | 100 | 6 | 0.008 | 6 | 6 | 6 | 2.614795 | 167.438 | 0.021589 | 0.931281 | 36.126 |
| 250x | 250 | 8 | 0.004 | 8 | 8 | 7 | 3.894612 | 553.513 | 0.008843 | 0.971853 | 119.426 |
| 500x | 500 | 10 | 0.002 | 10 | 10 | 8 | 5.627547 | 1829.794 | 0.003622 | 0.988471 | 394.796 |
| 1000x | 1000 | 12 | 0.001 | 12 | 12 | 9 | 7.974027 | 6048.905 | 0.001484 | 0.995278 | 1305.112 |

Fee is zero and 0.64 > 0.55, so each added copy raises model EV. The optimum sits on the cap. The cap is the Dabble room, the ladder cap, or the joint floor. It is not an interior EV peak. A booster quoted at 0.55 with model hit 0.40 has negative delta EV, and the optimum is 0. With 15 core legs the 1000x hard cap falls to 1. With 16 core legs it is 0.

The 1000x row still has a joint near 0.15%. The large EV is the arithmetic product of that joint and a four-digit multiplier under the synthetic hit rate. It is not a forecast of profit.

## CLA-306 — combo eligibility

A leg enters only when all of these are true:

1. Sport is one of the core six.
2. `pit_ts` parses and is strictly before 2026-12-28 00:00 America/New_York.
3. The New York calendar date is outside 2026-12-28..2027-02-25. Later dates fail as `not_pre_holdout`.
4. If a decision time is supplied, `pit_ts` is at or before that time. A later stamp is `future_vs_as_of`.
5. A YES player prop ticker contains `*PROT`.
6. CLA-303 is pass or warn.
7. The ticker and side are not already on the combo.
8. The leg does not oppose an existing leg on the same market, and it is not the other direction of the same player stat in the same event.

`2026-12-28T04:30:00Z` is still 2026-12-27 in New York and is eligible. `2026-12-28T05:00:00Z` is the deadline and is holdout.

## CLA-307 — MLB-05 velocity and spin

Pitch types map to fastball (FF, SI, FT, CT), breaking (SL, CB, CU, SW, KC), and offspeed (CH, SP, FS, FO). Rows at or after the decision time, inside the holdout, after the holdout, non-MLB, or of unknown type are counted and dropped.

The recent window is the last 15 eligible pitches in the group, but it shrinks so that at least 8 baseline pitches remain. Fatigue cannot fire until 18 pitches are present (8 baseline + 10 recent). Drop is baseline mean minus recent mean.

| | Moderate flag | Severe flag |
| --- | ---: | ---: |
| Velocity | drop at least 1.5 mph | drop at least 2.5 mph |
| Spin | drop at least 80 rpm | drop at least 150 rpm |

Either stream can flag the group. The sample fastball group keeps 20 baseline pitches at 96.0 mph and 2300 rpm and 15 recent pitches at 94.2 mph and 2240 rpm. Velocity drop is 1.8 mph. Spin drop is 60 rpm. Severity is moderate. One pitch timestamped at the decision instant and one holdout pitch are rejected, and the means do not move.

This flag adjusts the CLA-308 strikeout cap. It does not veto a ticket.

## CLA-308 — MLB-04 third-time-through hook

Opportunities are starts that reached a third time through the order. The score is shrunk toward 0.35:

```
hook = (hooks + 3.5) / (opportunities + 10)
bullpen_modifier = 0.70 + 0.50 * freshness     # freshness in [0, 1]
effective = min(1, hook * bullpen_modifier)
blend = effective * tto_weight                  # TTO 1/2/3+ weights 0.05 / 0.25 / 1
adjusted_remaining_outs = remaining * (1 - 0.65 * blend)
adjusted_ks = base_ks * (adjusted_outs / base_outs) * (0.92 if fatigue else 1)
```

Fewer than 8 real opportunities sets `low_history`. A fresh bullpen raises the hook score. Fatigue does not change the outs cap; it multiplies strikeouts by 0.92. If `k_prop_line` is set and adjusted strikeouts fall below it, the pre-bet audit warns `pitcher_k_cap_below_prop`. The warning is not a veto.

Sample manager: 6 hooks in 10 pre-holdout opportunities, one holdout start dropped. Hook propensity is 0.475. Freshness 0.80 gives modifier 1.10 and effective score 0.5225. Base expectation is 18 outs and 7 strikeouts with 14 outs already recorded. Adjusted outs are 16.6415 (delta -1.3585). Adjusted strikeouts are 5.953959. The sample line of 5.5 is still above that cap, so the K warning stays off. The separate unit test with a line of 50 does warn, and the ticket decision stays warn with an empty blocking list.

## Shadow output

`shadow_sample.json` is schema `daex.shadow.combo_mlb_hook.v1`. Top-level keys are `shadow`, `synthetic_walk_forward`, and `quantitative_snapshot`. `research_only` is true and `place_bets` is false.

The shadow object is the pre-bet record a parlay builder can read without placing:

| Field | Role |
| --- | --- |
| `combo` | Dollar stake, cash before, Protected Picks, leg list, gross multiplier, joint, EV, legs remaining out of 16 |
| `marginal_leg` | CLA-302 deltas, break-even, calibrated probability, stop reasons |
| `liquidity` | CLA-303 decision per leg |
| `gb145` | CLA-304 checks and any player substitution |
| `booster_plan` | CLA-305 four-ladder sensitivity tables |
| `eligibility` / `candidate_eligibility` | CLA-306 |
| `mlb_fatigue` / `mlb_tto_hook` | CLA-307 and CLA-308 shadow features |
| `pre_bet_audit` | pass, warn, or veto plus blocking reasons |

Sample audit decision is warn. The blocking list is empty. The only warning is `marginal_stop`. Dollar stake, Protected Picks, and the 16-leg cap all pass. Removing the marginal candidate, and clearing the K line, leaves a pass even though the fastball fatigue flag is on.

## Synthetic walk-forward

Twenty-seven decision days, 2026-12-01 through 2026-12-27. Two fixed core legs. The candidate quote is 0.56. Model hit probability cycles through 0.50, 0.53, 0.56, 0.59, 0.62, 0.65. Even days use `n_eff` 4. Odd days use `n_eff` 100. The synthetic truth is defined as the calibrated probability. A single lattice draw uses `u = ((i * 17 + 3) % 100) / 100`.

| Metric | Value |
| --- | ---: |
| Days | 27 |
| Add | 8 |
| Stop | 19 |
| Stops with raw EV still positive | 4 |
| Mean calibrated hit probability, adds | 0.600000 |
| Mean calibrated hit probability, stops | 0.513421 |
| Mean model delta EV, adds | 0.130049 |
| Mean model delta EV, stops | -0.023956 |
| Lattice hit rate, adds | 0.250000 |
| Lattice hit rate, stops | 0.789474 |
| Lattice separates hits in the useful direction | false |

The rule does keep the higher calibrated probabilities and the higher model delta EV. The 27-point lattice hit rate runs the other way (0.25 on adds, 0.79 on stops). That check does not support promotion.

## Promotion criteria

Score these only on the holdout window 2026-12-28 through 2027-02-25, which this lane does not touch.

1. Marginal stop: accepted legs realize a hit rate at least as high as their quotes, combo dollar EV has a lower confidence bound above 0, and the calibration stop loses less realized EV than a raw-EV-only add rule.
2. Liquidity: vetoed quotes have worse fill/fair than passed quotes. The margin has to be declared before looking at the holdout. These cutoffs were not estimated from fills.
3. GB-145: zero YES player props without `*PROT`, zero non-USD stakes, zero duplicate or conflicting legs. That is a compliance check.
4. Booster n: realized joint rate on the chosen count stays at or above that ladder's floor, and out-of-sample dollar EV is positive. The synthetic cap-EV above is not that test.
5. MLB-05 and MLB-04 stay shadow features until they improve pre-registered outs and strikeout log loss on the holdout. They do not become vetoes on this prototype.

## Assumptions

- Best quote is the YES ask in (0, 1). Gross decimal odds are `1 / ask` and include the stake.
- The sample fee is 0. The fee illustration uses 10% of profit.
- Stake is one combo ticket in USD, shared across legs. Player exposure adds that stake once per player to the outside book.
- Empty books have joint 1, gross 1, and EV 0, which is the identity before the first leg.
- Pitch means are rounded to 6 decimals so a constant velocity does not show up as a binary residue.
- No database, network, secret, or live order is used.

## Next steps

Keep the holdout sealed. If a later lane scores real pre-holdout quotes, refit none of the cutoffs on that same slice; write the scoring rule first. Until the holdout criteria above pass, the audit may warn and may block policy violations, and it must not send an order.
