# CLA-958: Walk-forward validation, C. Simulation & Correlation (pass 4)

**Claude Architect, Worker 5 · written December 30, 2026, about 7:10–7:45 AM PT · research, spec and shadow prototype only.**

No bet was placed, no RFQ was created or accepted, no production code was edited, no daemon was touched, and nothing was committed or pushed. No SQLite database or `-wal`/`-shm` file was opened. **Holdout:** no result from a game on or after December 27, 2026 was read. The tracker universe ends December 26, the NBA box table ends December 25, and the Dabble ledger was filtered to event dates of December 26 or earlier before any outcome was used.

Scope is the core six sports. The measurements in this pass are NBA (box scores for two seasons, and Kalshi legs), NHL (Kalshi legs) and Dabble slips (NBA, NHL, NFL and NCAAF legs). Standing rules are unchanged: Protected Picks stay on for every Kalshi parlay, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, and a capped ceiling rung is replaced by a different player, never by a tighter rung.

**How the numbers were produced.** `python3` was refused in this runner, so every number came from inline `jq` over JSON/JSONL/CSV files. The programs are in `CLA-958_scripts/PROGRAMS.md` and the outputs are beside it. The Python in §7 and in `CLA-958_scripts/cla958_joint_audit_shadow.py` has **not been executed**.

---

## 1. Verdict

**Reject, again, and now on a second season.** A simulation or correlation layer does not improve the hit rate or calibration of 90%+ legs, protected floors or NO ceilings, and it does not improve the joint probability of leg sets when it is fitted on earlier data and scored on later data. Nothing is promoted. One earlier flag is retired, and two items stay in shadow logging at $0.

| # | Test | Out-of-sample sample | Result | Verdict |
|---|---|---|---|---|
| 1 | Do **teammates' and opponents'** 90%+ legs depend on each other? | 1.35 million leg pairs, about 1,190 NBA games, 2025-26 and 2026-27 | Residual correlation inside ±0.01 in 2025-26 (SE 0.003–0.007) and inside ±0.025 in 2026-27 (SE 0.008–0.019), all 12 cells | **Independence confirmed** on a second season |
| 2 | **Same-player** legs on different stats: is the dependence stable? | 2025-26: 11,294 floor pairs. 2026-27: 1,581 | Floors +0.129 ± 0.018, then +0.047 ± 0.037. Ceilings +0.053 ± 0.012, then +0.035 ± 0.028. Floor with ceiling −0.032 ± 0.005, then −0.019 ± 0.016 | Sign stable, size roughly halves |
| 3 | A **joint credit** fitted on 2025-26 and applied to 2026-27 sets | 915 same-player floor sets, 171 games | All-hit 85.1% against 84.3% product. Brier change −0.00004 ± 0.00039 | **Reject** |
| 4 | Same, at the 97% rung (the protected-floor analogue) | 660 sets (2026-27); 4,221 sets (2025-26) | All-hit 91.7% against 91.5%; 91.45% against 91.48% | **No credit exists to fit** |
| 5 | Same-player credit on **Kalshi legs at mid 90c+** | 787 test sets, 83 games, 10 dates | Brier change −0.00056 ± 0.00031 (credit is worse, t −1.8) | **Reject** |
| 6 | **Game script, pre-game:** shift by expected margin | 9,853 legs, 171 games (2026-27) | Brier change +0.0000015 ± 0.000024 (ceilings), −0.000022 ± 0.000049 (floors) | **Reject** |
| 7 | **Game script, with perfect foresight** of the final margin bucket | same | Brier gain 0.00017 ± 0.00007 (ceilings) and 0.00025 ± 0.00013 (floors): 0.4–0.5% of the Brier score | Upper bound is tiny |
| 8 | CLA-192 flag: YES floors on **8+ point underdogs** | 633 floor legs, 56 games (closing spread, 2026-27) | +0.3 ± 1.1 pp. With an as-of rating in 2025-26: −0.7 ± 0.5 pp on 5,135 legs | **Retire the flag** |
| 9 | **NHL same-team** NO points stacks on Kalshi (mid 90c+) | 148 team stacks, 98 games | +6.0 ± 2.9 pp overall, but +1.0 ± 3.7 on Dec 3–14 and +17.5 ± 4.6 on Dec 15–26, when the legs themselves hit 98.7% against a 92.8% mid | **Shadow only** (not a stable credit) |
| 10 | **Dabble 16:** slip-factor simulation of the hit count | 52 slips after burn-in, 19 dates, 828 legs | Log score +0.021 ± 0.042 per slip (common factor), +0.006 ± 0.033 (side factor) | **Shadow only** |

Five facts carry the verdict.

1. **Legs on different players are independent, in two seasons.** This is the structural claim every ticket and Dabble slip rests on. It had been measured on December 2026 Kalshi legs only. It now holds on 1,021 games of 2025-26 and 171 games of 2026-27, for floors, ceilings and mixed pairs, among teammates and among opponents.
2. **Same-player dependence is real, but it is small at 90%+ and it is a minutes shock.** At the 94% rung it adds about 0.8 pp to a two-floor joint in 2025-26 and about 0.3 pp in 2026-27. At the 97% rung it adds nothing measurable at the set level in either season. Games in which a player logs under 80% of his usual minutes are 10–14% of floor legs and carry 32–47% of floor misses. Inside normal-minutes games the same-player correlation falls from 0.126 to 0.053 (2025-26) and from 0.045 to −0.012 (2026-27).
3. **A joint credit does not survive a walk-forward.** Fitted on a full prior season, it does not improve the Brier score of same-player sets in the next season. On Kalshi legs at the mid it makes the score worse.
4. **The realized game script moves 90%+ legs by 3–5 points in blowout losses, but none of it is knowable before tip.** Floors on teams that lost by 15 or more hit 91.1% against 94.1% expected (2025-26) and 89.3% against 94.4% (2026-27). The pre-game version of the same shift is zero. Even with the final margin known, the Brier gain is under half a percent.
5. **Leg accuracy outweighs any dependence term by an order of magnitude.** On a 10-leg ticket of 93% legs, two same-player floor pairs at the 2025-26 correlation raise the all-hit probability from 48.4% to 49.3%. A one-point error on each leg moves it from 48.4% to 43.4%.

---

## 2. What this pass adds

Earlier work on this topic, so this report does not repeat it:

| Brief | What it tested | Result |
|---|---|---|
| CLA-192 (pass 1) | Script-state mixture on 1,110 placed NBA legs; cross-game booster dispersion; Dabble slip factor on 43 slips | Rejected; three shadow items |
| CLA-282, 380, 471 | Four-factor copula, pair overlay at the mid, post-mortem of placed tickets | Overlay null; dependence is same-player only; miss-count variance 1.03× independent |
| CLA-563 | Total × margin coupling by sport; Dabble side × date factor | MLB and NHL over-tail coupling; side factor specified |
| CLA-656, CLA-683 (pass 2) | Steam contagion, re-quote rule, halftime state, cross-game ρ at 90%+ | Contagion closed; cross-game ρ 0.002 ± 0.005 |

The player-leg dependence results in those briefs all rest on Kalshi legs from December 3–26, 2026 or on placed tickets, which is one month of one season. Only the game-total work used several seasons. What was still untested, and is tested here:

- **A second, independent season.** The correlation table is fitted on 2025-26 and scored on 2026-27, which is the first real walk-forward of the dependence structure itself. This uses the two-season NBA player-game table that CLA-927 rebuilt this morning.
- **Set-level joints rather than pairs**, at the two rungs that matter (about 94% and about 97%).
- **The whole tracked candidate universe** (32,100 legs, CLA-781), not placed legs, for the Kalshi same-player and team-stack tests.
- **The pre-game script on a second season**, with an as-of rating for both seasons and the real closing spread in 2026-27, plus the perfect-foresight bound.
- **The minutes-shock decomposition** of same-player dependence.
- **Dabble on 52 test slips** (CLA-192 had 43), with a walk-forward recalibration of the leg probabilities and both a common and a side-loaded slip factor.
- **Two logged leads re-checked:** the overnight same-player YES lift (+4.8 pp at all mids) and CLA-192's underdog flag.

Not re-tested here: tail-total boosters and cross-sport total × margin coupling. No new game-line data has arrived since CLA-192, CLA-563, CLA-683, CLA-938 and CLA-949 measured them. Their results stand, and §5 restates them.

---

## 3. Data and method

### 3.1 Sources

| File | Rows used | Window | Role |
|---|---:|---|---|
| `CLA-927_scripts/pg927.jsonl` | 34,281 NBA player-games | Oct 2025 – Dec 25, 2026 | Minutes, points, rebounds, assists, margin, total; closing spread for 2026-27 |
| `CLA-927_scripts/rd927.jsonl` | 23,165 starter stat rows | same | Low and high of each starter's last 12 games, with tonight's value |
| `CLA-781_scripts/g781.jsonl` | 32,100 settled tracker legs | Dec 3–26, 2026 | Kalshi mid, width and outcome at the decision quote (tip − 30 min) |
| `data/iteration/dabble_2026-12-29/dabble_ledger.csv` | 1,734 leg rows with event date ≤ Dec 26 | Oct 21 – Dec 26, 2026 | Dabble slips with `model_p` and result |

### 3.2 Synthetic 90%+ legs from box scores

Market prices do not exist for 2025-26, so the two-season test uses legs built from each starter's own last 12 games. Every input is from games before tonight.

| Code | Plain name | Leg wins when tonight's stat is | Hit rate |
|---|---|---|---:|
| F1 | 94% floor | at or above the lowest of the last 12 | 93.1% |
| F0 | 97% floor | at or above that low minus 2 points (minus 1 rebound or assist) | 95.9% |
| C1 | 94% ceiling | at or under the highest of the last 12 | 94.2% |
| C0 | 97% ceiling | at or under that high plus 2 points (plus 1 rebound or assist) | 96.5% |

Floors with a strike under 1 are dropped. Three-pointers are not in the source table. This gives 81,608 legs in 1,228 games.

**Leg probability.** Each leg gets the hit rate of its own cell on all earlier dates, where a cell is stat × rung × depth bin. Depth is the distance from the 12-game mean to the strike in own standard deviations, cut at 1.25, 1.6, 2.0 and 2.4 (fixed before looking). A cell needs 150 earlier legs. 79,596 legs are scored: 69,743 in 2025-26 (137 dates from Nov 18, 2025) and 9,853 in 2026-27 (28 dates, Nov 11 – Dec 25, 2026).

These probabilities are weaker than a market mid: they know nothing about injuries or news. Dependence measured on them is therefore an **upper bound** on what remains once a leg is priced at the mid. The Kalshi tests in §4.4 and §4.5 are the direct check.

### 3.3 Conventions

- **Residual** = outcome − probability. **Residual correlation** ρ = Σ e₁e₂ / Σ √(p₁q₁p₂q₂), with the SE from game-level sums.
- **Set** = a group of legs that must all hit. **Gap** = all-hit rate − mean product of leg probabilities.
- **Brier change** = Brier(product) − Brier(candidate). Positive means the candidate is better.
- SEs are clustered by game for leg and set tests and by date for ticket and Dabble tests.
- Season A = 2025-26. Season B = 2026-27.

---

## 4. Results

### 4.1 The synthetic marginals are calibrated in both seasons

| Season | Rung | Legs | Hit | Mean p | SE (date) | Brier |
|---|---|---:|---:|---:|---:|---:|
| 2025-26 | 94% floor | 17,319 | 93.05% | 92.79% | 0.23 | 0.0643 |
| 2025-26 | 97% floor | 12,622 | 95.86% | 96.02% | 0.22 | 0.0397 |
| 2025-26 | 94% ceiling | 19,901 | 94.22% | 94.24% | 0.19 | 0.0536 |
| 2025-26 | 97% ceiling | 19,901 | 96.53% | 96.61% | 0.14 | 0.0333 |
| 2026-27 | 94% floor | 2,461 | 93.46% | 92.99% | 0.50 | 0.0607 |
| 2026-27 | 97% floor | 1,864 | 96.30% | 96.03% | 0.50 | 0.0356 |
| 2026-27 | 94% ceiling | 2,764 | 93.92% | 94.36% | 0.44 | 0.0554 |
| 2026-27 | 97% ceiling | 2,764 | 96.74% | 96.61% | 0.30 | 0.0313 |

No cell is more than 1.2 SE from its probability, so the dependence tests below are not driven by a level error.

### 4.2 Pair dependence by relation, direction and season

Residual correlation ± SE. "Other stat" means two different stats on one player (two rungs of the same stat are nested and are excluded).

**94% rung**

| Relation | Direction | 2025-26 ρ | Pairs | 2026-27 ρ | Pairs |
|---|---|---:|---:|---:|---:|
| Same player, other stat | floor + floor | **+0.129 ± 0.018** | 11,294 | +0.047 ± 0.037 | 1,581 |
| Same player, other stat | ceiling + ceiling | **+0.053 ± 0.012** | 14,311 | +0.035 ± 0.028 | 1,981 |
| Same player, other stat | floor + ceiling | **−0.032 ± 0.005** | 25,304 | −0.019 ± 0.016 | 3,546 |
| Teammates | floor + floor | +0.004 ± 0.005 | 62,133 | −0.000 ± 0.012 | 7,434 |
| Teammates | ceiling + ceiling | +0.007 ± 0.004 | 81,975 | +0.002 ± 0.010 | 9,403 |
| Teammates | floor + ceiling | −0.003 ± 0.003 | 142,734 | −0.013 ± 0.009 | 16,707 |
| Opponents | floor + floor | −0.000 ± 0.005 | 75,360 | +0.009 ± 0.016 | 9,147 |
| Opponents | ceiling + ceiling | +0.003 ± 0.004 | 98,775 | +0.007 ± 0.010 | 11,547 |
| Opponents | floor + ceiling | +0.002 ± 0.003 | 172,477 | +0.004 ± 0.008 | 20,569 |

**97% rung**

| Relation | Direction | 2025-26 ρ | Pairs | 2026-27 ρ | Pairs |
|---|---|---:|---:|---:|---:|
| Same player, other stat | floor + floor | **+0.098 ± 0.033** | 6,239 | +0.095 ± 0.084 | 968 |
| Same player, other stat | ceiling + ceiling | **+0.037 ± 0.013** | 14,311 | −0.002 ± 0.023 | 1,981 |
| Same player, other stat | floor + ceiling | **−0.020 ± 0.006** | 18,759 | −0.011 ± 0.015 | 2,751 |
| Teammates | floor + floor | +0.008 ± 0.007 | 32,987 | +0.018 ± 0.015 | 4,125 |
| Teammates | ceiling + ceiling | +0.004 ± 0.004 | 81,975 | −0.002 ± 0.009 | 9,403 |
| Teammates | floor + ceiling | −0.007 ± 0.003 | 104,166 | −0.006 ± 0.010 | 12,560 |
| Opponents | floor + floor | +0.005 ± 0.007 | 40,508 | +0.023 ± 0.019 | 5,232 |
| Opponents | ceiling + ceiling | +0.006 ± 0.004 | 98,775 | −0.000 ± 0.009 | 11,547 |
| Opponents | floor + ceiling | −0.003 ± 0.003 | 126,196 | −0.005 ± 0.008 | 15,582 |

Reading:

- **Cross-player cells are zero.** The largest 2025-26 value is −0.007 ± 0.003 (teammate floor with ceiling, 97% rung). At these probabilities that is 0.03 pp of joint probability.
- **Same-player signs match CLA-380's Kalshi estimates** (YES+YES +0.169, NO+NO +0.110, mixed −0.051), at smaller sizes. All three signs repeat in 2026-27, and each estimate is about half its 2025-26 value or less, apart from the thin 97% floor pair cell.
- **In joint-probability terms the same-player effect is small.** ρ × √(p₁q₁p₂q₂) gives +0.84 pp for two 94% floors in 2025-26 and +0.31 pp in 2026-27; +0.38 pp for two 97% floors; +0.29 pp for two 94% ceilings; −0.19 pp for a floor with a ceiling.

### 4.3 Set-level joint, with a prior-season credit

A set is all legs of one kind that would sit together. The credit is one multiplier per set type, all-hit ÷ product, fitted on all of 2025-26 and applied unchanged to 2026-27.

| Set type | Season | Sets | Games | Legs per set | All-hit | Product | Gap (pp) | Credit from 2025-26 | Brier change in 2026-27 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Same player, 94% floors | A | 6,350 | 1,005 | 2.39 | 85.54% | 83.79% | **+1.76 ± 0.45** | 1.021 | (fit) |
| Same player, 94% floors | B | 915 | 171 | 2.36 | 85.14% | 84.32% | +0.81 ± 1.13 | | −0.00004 ± 0.00039 |
| Same player, 97% floors | A | 4,221 | 983 | 2.24 | 91.45% | 91.48% | −0.03 ± 0.44 | 1.000 | (fit) |
| Same player, 97% floors | B | 660 | 167 | 2.23 | 91.67% | 91.50% | +0.17 ± 1.16 | | 0.00000 |
| Same player, 94% ceilings | A | 7,375 | 1,007 | 2.47 | 86.96% | 86.51% | +0.44 ± 0.41 | 1.005 | (fit) |
| Same player, 94% ceilings | B | 1,047 | 171 | 2.45 | 86.91% | 86.89% | +0.03 ± 1.02 | | −0.00001 ± 0.00009 |
| Same player, 97% ceilings | A | 7,375 | 1,007 | 2.47 | 91.95% | 91.91% | +0.03 ± 0.33 | 1.000 | (fit) |
| Same player, 97% ceilings | B | 1,047 | 171 | 2.45 | 92.45% | 91.99% | +0.46 ± 0.79 | | 0.00000 |
| Team stack, one 97% floor per player | A | 1,696 | 970 | 4.04 | 85.73% | 86.63% | −0.90 ± 0.85 | 0.990 | (fit) |
| Team stack, one 97% floor per player | B | 243 | 150 | 3.73 | 89.71% | 87.14% | +2.57 ± 1.86 | | −0.00054 ± 0.00034 |
| Team stack, one 97% ceiling per player | A | 1,931 | 1,014 | 4.59 | 88.66% | 88.64% | +0.02 ± 0.72 | 1.000 | (fit) |
| Team stack, one 97% ceiling per player | B | 284 | 159 | 4.13 | 89.08% | 89.94% | −0.85 ± 1.89 | | 0.00000 |
| Game stack, one 97% floor per player | A | 845 | 845 | 7.90 | 73.85% | 75.58% | −1.74 ± 1.50 | 0.977 | (fit) |
| Game stack, one 97% floor per player | B | 117 | 117 | 7.25 | 79.49% | 76.51% | +2.97 ± 3.71 | | −0.00139 ± 0.00130 |

Reading:

- The only set type with a fitted credit worth the name is same-player 94% floors (+1.76 pp, z 3.9 in 2025-26). In 2026-27 the gap is +0.81 ± 1.13 and the credit does not improve the Brier score.
- **At the 97% rung there is no same-player credit in either season.** This is the rung that corresponds to the `*PROT` YES floors the house rule already requires (96c or higher).
- Team and game stacks carry a small *negative* 2025-26 fit that flips sign in 2026-27. Applying it makes the score worse. Those fitted "credits" are noise.
- The product of walk-forward leg probabilities is within 3 pp of the all-hit rate for every set type in both seasons, and within 2 pp for every same-player type.

### 4.4 Kalshi same-player sets at the mid

From the tracker universe: NBA props with a quote width of 5c or less. One leg per player × stat × side (the highest mid, i.e. the safest rung), then every player-game with two or more such legs.

| Band of leg mids | Composition | Sets | Games | Leg hit | Leg mid | All-hit | Product | Gap (pp, game SE) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 90c+ | NO + NO | 550 | 117 | 93.95% | 93.73% | 473 | 464.9 | +1.47 ± 1.49 |
| 90c+ | YES + NO | 572 | 117 | 92.68% | 92.75% | 453 | 454.5 | −0.25 ± 1.68 |
| 90c+ | YES + YES | 30 | 28 | 91.30% | 92.72% | 26 | 25.2 | +2.57 ± 6.32 |
| **90c+** | **all** | **1,152** | **117** | | | **952** | **944.6** | **+0.64 ± 1.10** |
| 80–90c | NO + NO | 212 | 104 | 85.66% | 85.60% | 152 | 143.0 | +4.27 ± 3.39 |
| 80–90c | YES + NO | 1,148 | 117 | 85.29% | 85.12% | 586 | 590.7 | −0.41 ± 1.59 |
| 80–90c | YES + YES | 10 | 9 | | | 8 | 7.1 | (too few) |
| **80–90c** | **all** | **1,370** | **117** | | | **746** | **740.8** | **+0.38 ± 1.40** |

By set size at 90c+: two legs 88.3% against 87.2% (478 sets); three legs 81.1% against 81.3% (429); four or more 74.3% against 73.0% (245). By half: Dec 3–14, 388 against 389.2; Dec 15–26, 564 against 555.4.

**Walk-forward credit.** For each test date from December 12, the multiplier is all-hit ÷ product on all earlier dates in the same band and composition (50 earlier sets required).

| Band | Test sets | Games | Dates | All-hit | Product | With credit | Brier, product | Brier, credit | Brier change |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 90c+ | 787 | 83 | 10 | 643 | 643.7 | 648.8 | 0.14387 | 0.14443 | **−0.00056 ± 0.00031** |
| 80–90c | 943 | 83 | 10 | 512 | 511.4 | 507.7 | 0.23219 | 0.23316 | **−0.00097 ± 0.00062** |

Reading:

- **At the mid, the product is already right:** 643 all-hit sets against 643.7 expected at 90c+. A learned credit makes it worse in both bands.
- **The overnight lead does not reach the 90%+ band.** The December 30 overnight pass reported +4.8 pp for same-player YES sets at all mids (772 player-games, t 2.84). At 90c+ only 30 YES + YES sets exist in the standard series (26 hits against 25.2). The lead cannot be tested where our tickets sit, and it is not grounds to stack protected floors on one player. Stacked legs also cost price (CLA-268, CLA-944).

### 4.5 Team stacks on Kalshi: NBA independent, NHL not a stable credit

One 90c+ leg per player (the highest mid), teams with three or more such players in NBA and two or more in NHL.

| Sport | Window | Team stacks | Games | Legs per stack | Leg hit | Leg mid | All-hit | Product | Gap (pp) | Miss-count variance ratio |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA props | Dec 3–26 | 234 | 117 | 6.10 | 95.10% | 94.65% | 73.93% | 71.62% | +2.31 ± 2.84 | 0.91 |
| NHL NO points | Dec 3–26 | 148 | 98 | 3.30 | 93.03% | 92.29% | 83.11% | 77.12% | +5.99 ± 2.94 | 1.38 |
| NHL NO points | Dec 3–14 | 103 | 70 | 3.27 | 90.50% | 92.05% | 77.67% | 76.69% | +0.98 ± 3.72 | 1.77 |
| NHL NO points | Dec 15–26 | 45 | 28 | 3.36 | **98.68%** | 92.82% | 95.56% | 78.10% | +17.45 ± 4.57 | 0.42 |

Reading:

- **NBA:** stacks of six players per team behave as independent legs (variance ratio 0.91). This agrees with §4.2.
- **NHL:** the pooled +6.0 pp looks like another sighting of the same-team NO points dependence (CLA-192 item 6, CLA-380, CLA-921). The split says otherwise. In the first window the miss counts are overdispersed (1.77), yet the all-hit gap is only +1.0 pp. In the second window the whole gap is the legs themselves running 5.9 pp above their mid, with *under*-dispersed misses. A credit fitted on Dec 3–14 (1.013) "wins" on Dec 15–26 by 0.0032 ± 0.0009 Brier only because any upward shift wins in a window where 98.7% of legs hit. **That is a marginal drift, not a dependence credit.** It stays shadow item S958-1, with a forward test that controls for the leg-level hit rate (§8).
- The existing membership rule (at most two NHL NO points legs per team, CLA-656 item 5) is a model-risk cap and is not contradicted here.

### 4.6 Game script

**Realized margin (what a perfect script forecast would know).** Gap = hit rate − walk-forward probability, by the team's final margin.

| Leg | Final margin | 2025-26 legs | Gap (pp) | 2026-27 legs | Gap (pp) |
|---|---|---:|---:|---:|---:|
| Floors | lost by 15+ | 5,095 | **−2.96 ± 0.59** | 458 | **−5.07 ± 1.80** |
| Floors | lost by 5–14 | 6,116 | −0.79 ± 0.42 | 1,280 | +0.87 ± 0.81 |
| Floors | within 4 | 5,950 | +0.69 ± 0.41 | 794 | +0.86 ± 0.73 |
| Floors | won by 5–14 | 6,738 | +1.80 ± 0.32 | 1,258 | +1.74 ± 0.76 |
| Floors | won by 15+ | 6,042 | +1.02 ± 0.39 | 535 | −0.04 ± 1.63 |
| Ceilings | lost by 15+ | 6,864 | **+2.29 ± 0.28** | 586 | **+3.46 ± 0.71** |
| Ceilings | lost by 5–14 | 8,264 | +0.22 ± 0.30 | 1,662 | −0.01 ± 0.63 |
| Ceilings | within 4 | 7,862 | −1.05 ± 0.37 | 1,022 | +0.01 ± 0.85 |
| Ceilings | won by 5–14 | 8,864 | −1.23 ± 0.35 | 1,576 | −1.74 ± 0.80 |
| Ceilings | won by 15+ | 7,948 | −0.07 ± 0.32 | 682 | −0.17 ± 1.07 |

The blowout-loss effect is real and repeats: starters on a team that gets run out lose floors and keep ceilings. CLA-192 saw the same thing on Kalshi legs (81 of 100 floors against 92–93c asks). Winning by 15+ does *not* hurt floors (+1.0 pp in 2025-26): the "favourite rests its stars" story is not in the data at these rungs.

**Pre-game expected margin.** Expected margin = own average margin in earlier games − opponent's + 2.5 for home (10 earlier games required for each team). It sorts outcomes: teams rated 6+ better won by 8.9 on average.

| Leg | Expected margin | 2025-26 legs | Gap (pp) | P(lose by 15+) | 2026-27 legs | Gap (pp) |
|---|---|---:|---:|---:|---:|---:|
| Floors | underdog by 8+ | 5,135 | −0.72 ± 0.49 | 0.37 | 974 | −0.09 ± 0.90 |
| Floors | underdog by 3–8 | 5,317 | −0.37 ± 0.45 | 0.28 | 652 | +0.62 ± 1.26 |
| Floors | within 3 | 7,927 | +0.09 ± 0.35 | 0.17 | 990 | −0.75 ± 1.21 |
| Floors | favourite by 3–8 | 5,613 | +1.05 ± 0.39 | 0.09 | 661 | −0.31 ± 1.15 |
| Floors | favourite by 8+ | 5,949 | +0.26 ± 0.43 | 0.05 | 1,048 | +2.18 ± 0.82 |
| Ceilings | underdog by 8+ | 6,976 | −0.09 ± 0.34 | 0.37 | 1,258 | +0.30 ± 0.76 |
| Ceilings | underdog by 3–8 | 7,136 | +0.71 ± 0.33 | 0.28 | 822 | +0.38 ± 0.87 |
| Ceilings | within 3 | 10,568 | −0.38 ± 0.30 | 0.17 | 1,262 | +0.16 ± 0.82 |
| Ceilings | favourite by 3–8 | 7,364 | −0.21 ± 0.35 | 0.09 | 848 | −0.37 ± 0.86 |
| Ceilings | favourite by 8+ | 7,758 | −0.14 ± 0.31 | 0.05 | 1,338 | −1.06 ± 0.80 |

Even an 8+ point underdog loses by 15+ only 37% of the time, so a 3-point blowout penalty dilutes to under 1 pp before tip, and the other buckets add noise of the same size.

**2026-27 with the real closing spread** (the best pre-game script input there is):

| Leg | Closing spread | Legs | Games | Hit | Mean p | Gap (pp) |
|---|---|---:|---:|---:|---:|---:|
| Floors | underdog by 8+ | 633 | 56 | 94.47% | 94.16% | +0.31 ± 1.10 |
| Floors | underdog by 3–8 | 801 | 64 | 94.76% | 94.36% | +0.40 ± 1.03 |
| Floors | within 3 | 1,191 | 43 | 93.20% | 94.38% | −1.18 ± 1.15 |
| Floors | favourite by 3–8 | 886 | 67 | 95.49% | 94.20% | +1.28 ± 0.92 |
| Floors | favourite by 8+ | 814 | 55 | 96.07% | 94.34% | +1.73 ± 0.94 |
| Ceilings | underdog by 8+ | 822 | 56 | 96.47% | 95.57% | +0.90 ± 0.84 |
| Ceilings | underdog by 3–8 | 1,064 | 64 | 95.11% | 95.30% | −0.18 ± 0.84 |
| Ceilings | within 3 | 1,514 | 43 | 95.57% | 95.51% | +0.07 ± 0.76 |
| Ceilings | favourite by 3–8 | 1,108 | 67 | 94.86% | 95.45% | −0.60 ± 0.81 |
| Ceilings | favourite by 8+ | 1,020 | 55 | 94.80% | 95.61% | −0.81 ± 0.93 |

No cell reaches |z| 2. **CLA-192's shadow flag (YES floors on 8+ point underdogs, −8.4 ± 3.9 pp on 112 tracked legs) does not replicate:** +0.3 ± 1.1 pp on 633 legs in the same season. It is retired.

**Walk-forward.** Bucket shifts are fitted on 2025-26 and added to the 2026-27 probabilities.

| Leg | Legs | Games | Base Brier | Pre-game shift, Brier change | Realized-margin shift, Brier change |
|---|---:|---:|---:|---:|---:|
| Floors | 4,325 | 171 | 0.04986 | −0.000022 ± 0.000049 | +0.00025 ± 0.00013 |
| Ceilings | 5,528 | 171 | 0.04339 | +0.0000015 ± 0.000024 | +0.00017 ± 0.00007 |

The pre-game script layer adds nothing. A layer that knew the final margin bucket in advance would cut the Brier score by 0.5% (floors) and 0.4% (ceilings). This is the second independent confirmation of CLA-192's bound (about 0.5% of variance), now with the shifts fitted a full season earlier.

### 4.7 Same-player dependence is a minutes shock

Floors by tonight's minutes ÷ the player's as-of average minutes:

| Season | Rung | Minutes ratio | Share of legs | Hit | Mean p | Share of all misses |
|---|---|---|---:|---:|---:|---:|
| 2025-26 | 94% floor | under 0.6 | 3.0% | 61.8% | 92.8% | 16.4% |
| 2025-26 | 94% floor | 0.6–0.8 | 11.3% | 84.2% | 92.7% | 25.7% |
| 2025-26 | 94% floor | 0.8+ | 85.8% | 95.3% | 92.8% | 58.0% |
| 2025-26 | 97% floor | under 0.6 | 2.7% | 68.8% | 96.2% | 20.3% |
| 2025-26 | 97% floor | 0.6–0.8 | 10.8% | 89.7% | 96.0% | 27.0% |
| 2025-26 | 97% floor | 0.8+ | 86.5% | 97.5% | 96.0% | 52.7% |
| 2026-27 | 94% floor | under 0.6 | 2.2% | 65.5% | 92.7% | 11.8% |
| 2026-27 | 94% floor | 0.6–0.8 | 8.1% | 83.4% | 92.8% | 20.5% |
| 2026-27 | 94% floor | 0.8+ | 89.7% | 95.1% | 93.0% | 67.7% |
| 2026-27 | 97% floor | under 0.6 | 2.3% | 71.4% | 96.0% | 17.4% |
| 2026-27 | 97% floor | 0.6–0.8 | 8.3% | 89.6% | 96.1% | 23.2% |
| 2026-27 | 97% floor | 0.8+ | 89.7% | 97.5% | 96.0% | 59.4% |

Same-player floor pairs (94% rung), correlation of the two outcomes inside each minutes group:

| Season | All pairs | Minutes ratio 0.8+ | Minutes ratio under 0.8 |
|---|---:|---:|---:|
| 2025-26 | 0.126 (11,294) | 0.053 (9,799) | 0.148 (1,495) |
| 2026-27 | 0.045 (1,581) | −0.012 (1,427) | 0.048 (154) |

So: a short night (early exit, foul trouble, a blowout bench) takes all of a player's floors down together, and that is more than half of the same-player dependence. CLA-058 and CLA-927 already showed that minutes shocks are not forecastable from pre-game minutes features, and the mid carries what the injury report knows. A joint simulator would have to forecast the short night to earn anything, and nothing on disk does.

### 4.8 Cross-game tickets from box legs

Synthetic one-leg-per-game tickets: on each date with four or more games, the k-th highest-probability 97% leg from each game (k = 1 to 4, distinct players).

| Season | Leg | Tickets | Dates | Legs per ticket | Leg hit | Leg p | All-hit | Product | Gap (pp, date SE) | Miss-count variance ratio |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2025-26 | 97% floor | 492 | 123 | 7.88 | 96.85% | 97.13% | 77.64% | 79.81% | −2.17 ± 2.03 | 1.08 ± 0.10 |
| 2025-26 | 97% ceiling | 500 | 125 | 7.92 | 97.58% | 98.13% | 82.60% | 86.26% | −3.66 ± 1.88 | 1.30 ± 0.17 |
| 2026-27 | 97% floor | 68 | 18 | 8.34 | 97.71% | 96.82% | 80.88% | 76.69% | +4.19 ± 4.87 | 0.64 ± 0.09 |
| 2026-27 | 97% ceiling | 70 | 18 | 8.33 | 97.94% | 98.21% | 82.86% | 86.17% | −3.31 ± 3.80 | 0.95 ± 0.17 |

- **No stable cross-game dependence.** The variance ratios straddle 1 (1.08 and 1.30 in 2025-26, 0.64 and 0.95 in 2026-27). The one value above 1 by more than a standard error is ceilings in 2025-26 (z 1.7), and it does not repeat.
- **The ticket shortfall is a leg-selection effect.** Picking the highest-probability leg in each game picks the legs whose probability is most overstated. In 2025-26 the top-ranked floor per game hit 95.30% against 97.72% (978 legs), and ceilings ranked second to fourth ran 0.5–1.0 pp under. Eight legs each 0.5 pp short cost 3–4 pp of ticket probability with no correlation at all. This is the box-model version of the known rule that the model's favourite legs must be read at the mid (CLA-781: ask 95c+ realized 92.5%, mid 95c+ realized 95.9%).

### 4.9 Dabble 16-leg slips

106 graded 16-leg slips have every event date on or before December 26. 67 of them have `model_p` on all 16 legs and at least 14 legs graded win or loss. The first 15 slips are burn-in, which leaves **52 test slips on 19 dates (828 legs)**.

For each test slip, using only slips from earlier dates:

- **Raw:** independent legs at `model_p`.
- **Recalibrated:** `p = a + b × model_p` fitted on earlier distinct legs (at the last date a = 0.165, b = 0.69).
- **Common factor:** every leg's log-odds moves by `s × u`, with u a three-point normal shock shared by the slip. `s` is chosen from {0, 0.3, 0.6, 0.9} to maximize the log score of earlier slips.
- **Side factor:** the same, with the sign of the shock flipped for "less" legs (the D563-SIDE form).

| Model | Mean log score per slip | Change against the row above it (date SE) |
|---|---:|---:|
| Raw, independent | −2.413 | |
| Recalibrated, independent | −2.314 | +0.099 ± 0.114 |
| Common factor (walk-forward s: 0.3 on 41 slips, 0.6 on 11) | −2.293 | +0.021 ± 0.042 against recalibrated |
| Side factor (walk-forward s: 0.6 on 48 slips, 0.3 on 4) | −2.309 | +0.006 ± 0.033 against recalibrated |

Other facts from the same slips:

- Leg hit rate 60.9% against 65.8% raw `model_p` and 60.4% recalibrated. The engine overstates Dabble legs by about 5 pp and its slope is about 0.7. (The overnight pass found a slope of 0.57 on December legs alone.)
- Miss-count variance is 1.52× independent after recalibration (1.65× raw, on all 67 slips). The overdispersion is real, as CLA-192, CLA-471 and CLA-563 found.
- Modelling it adds 0.02 nats per slip (t 0.5). Fixed s = 0.3 scores −2.267 and s = 0.9 scores −2.424, so a strong factor is clearly worse than none.
- No test slip went 16 for 16. Misses per slip ranged from 2 to 12, median 6. At 60.9% a leg, sixteen independent legs all hit 0.04% of the time.

The slip-factor simulation stays in shadow (S958-2). **The lever for Dabble 16 is leg accuracy**, which sits 30+ points away from where a 16-leg slip needs it, and no dependence model moves that.

---

## 5. What this means, by leg class

| Leg class | What simulation or correlation changes | Rule (all existing; nothing new is promoted) |
|---|---|---|
| **Protected star floors** (`*PROT` YES, 96c+) | Nothing. At the 97% rung a same-player joint credit is absent in both seasons; teammates and opponents are independent. | Leg probability = tight mid. One leg per player. Multiply across players. |
| **NO ceilings at 90%+** | Nothing. Same-player ceiling pairs +0.04 to +0.05 in 2025-26, about 0 in 2026-27; cross-player zero. | Same. A floor and a ceiling on one player are mildly opposed (−0.02 to −0.03): keep the existing anti-aligned flag as an audit note. |
| **Right-tail breakouts** (a ceiling that breaks) | Ceilings break 1–2 pp more often in games the team wins by 5–14, and 2–3 pp less often in 15+ losses. Not forecastable before tip: every pre-game cell is under 1 pp. | No script veto and no script boost on ceilings. |
| **Tail-total and spread boosters** | Not re-tested (no new game-line data). Standing results: cross-game ρ 0.002 ± 0.005 at 90%+ (CLA-683); product of mids calibrated on 3,268 synthetic tickets (CLA-938); MLB and NHL total-NO-over plus margin-NO in one game count as one exposure (CLA-563). Box tickets here agree: no stable cross-game dependence. | One booster per game; multiply across games. |
| **Dabble 16** | Slip factor +0.02 nats per slip, t 0.5. Recalibrating the engine's leg probability matters five times more (+0.10) and is itself not significant on 52 slips. | Pick for leg accuracy. Never stack to chase 16 of 16. |
| **Combo multiplier efficiency** | A correct joint credit is worth at most +0.8 pp per same-player 94% pair and nothing at 97%. Stacking in one game is charged by the maker (CLA-268, CLA-942, CLA-944). | Correlation credit = 0 in every price or EV formula. Spread legs across players and games. |
| **Pre-bet and post-mortem audit** | Useful as a label only: flag same-player stacks, floor-with-ceiling pairs on one player, and three or more NHL NO points legs on one team. In a post-mortem, tag a floor miss as a minutes shock when minutes were under 80% of the as-of average (32–47% of floor misses). | Shadow fields in §7. |

**Mirror side (EE² axis 3).** The inverse of "favourite blowout hurts the stars" was checked directly: floors on teams that *won* by 15+ ran +1.0 pp (2025-26) and −0.0 pp (2026-27), and floors on pre-game favourites of 8+ ran +0.3 and +2.2 pp. The damage is on the losing side of a blowout, and it is not predictable.

**Second-order (EE² axis 4).** The maker prices same-game stacks below the leg product. These results say the true joint for different players equals the leg product. So the stacking charge is a pure cost for cross-player same-game legs, and only for same-player legs is there any real dependence behind it, small and positive. That is an argument for one leg per player and few legs per game, which is already the rule.

---

## 6. Why the overnight same-player lead and these results do not conflict

The overnight pass measured same-player YES sets at **all** mids and found +4.8 pp. Residual correlation of about +0.13 on two legs near 70c is worth 0.13 × 0.21 ≈ 2.7 pp per pair, and several legs compound. On two legs at 93c the same correlation is worth 0.8 pp, and at 97c 0.4 pp. The dependence does not vanish at 90%+. Its value shrinks with p × (1 − p), and it falls under the sampling noise of every panel on disk. Since tickets are built from 90%+ legs, the practical credit is zero.

---

## 7. Shadow specification

Nothing here changes a leg probability, a ticket or a slip. It is an audit record written beside a candidate ticket.

### 7.1 Feature definitions

| Field | Definition | Threshold |
|---|---|---|
| `p_leg` | Tight mid of the leg at the decision quote (width ≤ 5c) | 0.90 floor for a leg; 0.96 for `*PROT` YES |
| `p_all_indep` | Product of `p_leg` over the ticket | This is the ticket probability of record |
| `miss_pmf` | Poisson-binomial distribution of the number of misses at `p_leg` | Report P(0), P(1), P(2+) |
| `same_player_pairs` | Count of leg pairs on one player and different stats, by direction: `FF` (two YES floors), `CC` (two NO ceilings), `FC` (one of each) | Any `FF` or `CC` → `SAME_PLAYER_STACK`; any `FC` → `ANTI_ALIGNED` |
| `credit_ref` | Π over same-player pairs of 1 + ρ_ref × √(q₁q₂ / (p₁p₂)), with ρ_ref = +0.05 (FF), +0.035 (CC), −0.02 (FC), the 2026-27 values in §4.2 | **Reference only.** Never multiplied into `p_all_indep` |
| `nhl_team_no_count` | Largest number of NHL NO points legs on one team | 3 or more → `NHL_TEAM_NO_GT2` |
| `minutes_shock` (post-mortem only) | For a missed NBA floor: tonight's minutes ÷ as-of average minutes under 0.8 | Tag `MINUTES_SHOCK` |

### 7.2 Prototype (unexecuted)

```python
# cla958_joint_audit_shadow.py -- UNEXECUTED sketch; research only, writes nothing.
from math import sqrt

RHO_REF = {"FF": 0.05, "CC": 0.035, "FC": -0.02}  # 2026-27 same-player values, CLA-958 section 4.2

def poisson_binomial_misses(ps):
    """Distribution of the number of missed legs for independent legs."""
    pmf = [1.0]
    for p in ps:
        q = 1.0 - p
        nxt = [0.0] * (len(pmf) + 1)
        for k, w in enumerate(pmf):
            nxt[k] += w * p        # leg hits: miss count unchanged
            nxt[k + 1] += w * q    # leg misses
        pmf = nxt
    return pmf

def pair_direction(a, b):
    kinds = sorted(("F" if x["side"] == "yes" else "C") for x in (a, b))
    return "".join(kinds).replace("CF", "FC")

def ticket_audit(legs):
    """legs: dicts with ticker, sport, game, team, player (or None), stat, side, mid, width."""
    flags, pairs = set(), {"FF": 0, "CC": 0, "FC": 0}
    ps = [x["mid"] for x in legs]
    p_all = 1.0
    for p in ps:
        p_all *= p
    credit_ref = 1.0
    for i in range(len(legs)):
        for j in range(i + 1, len(legs)):
            a, b = legs[i], legs[j]
            if a["player"] is None or a["player"] != b["player"] or a["game"] != b["game"]:
                continue
            if a["stat"] == b["stat"]:
                flags.add("SAME_LADDER")          # nested rungs: builder must keep one
                continue
            d = pair_direction(a, b)
            pairs[d] += 1
            flags.add("ANTI_ALIGNED" if d == "FC" else "SAME_PLAYER_STACK")
            pa, pb = a["mid"], b["mid"]
            credit_ref *= 1.0 + RHO_REF[d] * sqrt((1 - pa) * (1 - pb) / (pa * pb))
    nhl = {}
    for x in legs:
        if x["sport"] == "nhl" and x["side"] == "no" and x["player"] is not None:
            key = (x["game"], x["team"])
            nhl[key] = nhl.get(key, 0) + 1
    nhl_max = max(nhl.values()) if nhl else 0
    if nhl_max >= 3:
        flags.add("NHL_TEAM_NO_GT2")
    if any(x["width"] > 0.05 for x in legs):
        flags.add("WIDE_QUOTE")
    pmf = poisson_binomial_misses(ps)
    return {
        "schema": "cla958.joint_audit_shadow.v1",
        "n_legs": len(legs),
        "p_all_indep": p_all,
        "p_miss0": pmf[0],
        "p_miss1": pmf[1] if len(pmf) > 1 else 0.0,
        "p_miss2plus": max(0.0, 1.0 - sum(pmf[:2])),
        "same_player_pairs": pairs,
        "credit_ref": credit_ref,            # reference only; never applied
        "nhl_team_no_max": nhl_max,
        "flags": sorted(flags),
    }
```

### 7.3 Shadow output schema

One JSON line per candidate ticket, appended to a research-side file (suggested: `research/claude_architect/reports/CLA-958_scripts/shadow/joint_audit_<slate>.jsonl`):

```json
{
  "schema": "cla958.joint_audit_shadow.v1",
  "ts_pt": "2026-12-30 07:40:00",
  "slate": "2026-12-30",
  "ticket_label": "<label>",
  "n_legs": 10,
  "p_all_indep": 0.4840,
  "p_miss0": 0.4840, "p_miss1": 0.3643, "p_miss2plus": 0.1517,
  "same_player_pairs": {"FF": 0, "CC": 0, "FC": 0},
  "credit_ref": 1.0,
  "nhl_team_no_max": 1,
  "flags": [],
  "outcome_all_hit": null,
  "outcome_misses": null
}
```

`outcome_*` are filled by the grader after settlement. Post-mortem rows add `minutes_shock_legs` (count of missed NBA floors with minutes ratio under 0.8).

---

## 8. Promotion criteria and sealed forward tests

Standing gate: no promotion without a forward t-stat of 3.0 or more, every tested version counted, and Blaine's yes. The tests below are registered now. None may be run until Blaine opens the December 27+ holdout. Each has one frozen specification.

| ID | Frozen claim | Test | Promote if | Otherwise |
|---|---|---|---|---|
| T958-1 | Same-player NO + NO sets at mid 90c+ (width ≤ 5c, one leg per stat and side): joint = product × 1.017 (the Dec 3–26 ratio, 473 ÷ 464.9) | Brier(product) − Brier(credit), game-clustered, on at least 400 new sets in 40 games | t ≥ 3.0 | Close same-player credit at 90%+ for good |
| T958-2 (S958-1) | NHL same-team NO points stacks (2+ players, mid 90c+): joint = product × 1.078 (0.8311 ÷ 0.7712) | Same statistic on at least 150 new stacks in 60 games, **and** leg hit within 2 pp of leg mid in the test window | t ≥ 3.0 and the leg-level condition holds | Stays an audit label; the cap of two per team stays as model-risk control |
| T958-3 (S958-2) | Dabble 16 hit count: common slip factor s = 0.3 on recalibrated legs | Mean log-score gain per slip against recalibrated independent, date-clustered, on at least 60 new slips | t ≥ 3.0 | Simulate Dabble slips as independent legs at recalibrated p |
| T958-4 | Null prediction: NBA floors on 8+ point closing underdogs hit within 2 pp of floors on other teams at the same mid | Game-clustered difference on at least 300 flagged legs | (nothing to promote) | If the gap exceeds 2 pp with \|t\| ≥ 3, re-open the flag |

What would change the verdict on the topic as a whole: a pre-game forecast of short-minutes nights that beats the mid. That is the only path by which a joint simulator could earn a credit (§4.7), and it belongs to the minutes and injury-latency lane, not to this one.

---

## 9. Multiple-testing ledger

Counted versions in this pass: **27, of which 0 promoted.**

| Family | Versions | Out-of-sample winners at t ≥ 3 |
|---|---:|---:|
| Set-level joint credit, box legs, 2025-26 → 2026-27 (7 set types) | 7 | 0 |
| Kalshi same-player credit, walk-forward (2 bands) | 2 | 0 |
| NHL same-team credit (1 split) | 1 | 0 (the Dec 15–26 "win" is a marginal drift, §4.5) |
| Script shift: pre-game and realized, floors and ceilings | 4 | 0 (realized-margin arms are not usable before tip) |
| Underdog flag: closing spread and as-of rating | 2 | 0 |
| Minutes-conditioned same-player dependence | 2 | descriptive |
| Dabble slip factor: 2 forms × 4 strengths, plus recalibration | 9 | 0 |

The 36 pair-correlation cells in §4.2 are descriptive estimates, not selection arms. The ledger file is `CLA-958_scripts/multiple_testing_ledger.jsonl`.

---

## 10. Limits

- **The box legs are not market legs.** Their probabilities come from each player's own 12-game window. They are calibrated on average (§4.1) but know no news. Dependence measured on them overstates what is left at the mid. The Kalshi tests are the direct evidence, and they cover 18 dates and 117 NBA games only.
- **2026-27 is a short sample:** 171 games, November 11 to December 25. Several 2026-27 cells have SEs three to four times their 2025-26 counterparts, so "halves" in fact 2 is a statement about point estimates.
- **No threes, no NHL or NFL box legs.** The two-season table has points, rebounds and assists for NBA starters with 12 earlier games.
- **Few `*PROT` tickers are in the tracker universe** (14 rows). YES legs there are the standard-series twins. CLA-808 found the protected mid equals the twin mid, which is the bridge to protected floors.
- **The 2025-26 credit rows in §4.3 are in-sample fits.** Only the 2026-27 rows are tests.
- **Dabble:** 39 of 106 slips lack `model_p` on some leg or have fewer than 14 graded legs, and were dropped. Same-date slips are often revisions that share legs, which is why SEs are clustered by date. The recalibration is linear in probability and clipped to 0.02–0.98.
- **Variance ratios on rare misses are noisy.** They are reported with date-clustered SEs and should be read as "no stable departure from 1".
- **No Python ran.** The §7 prototype is a sketch.
- **No tail-total or cross-sport coupling re-test** (§2).

---

## 11. Files

All under `research/claude_architect/reports/CLA-958_scripts/`:

| File | Contents |
|---|---|
| `PROGRAMS.md` | Every jq program used, in run order |
| `legs958.jsonl`, `lp958.jsonl`, `lpe958.jsonl` | Synthetic legs; with walk-forward p; with expected margin and team closing spread |
| `em958.jsonl` | As-of expected margin per team-game |
| `pairs_r1.jsonl`, `pairs_r0.jsonl`, `out_p2_pair_rho.jsonl` | Per-game pair sums (94% and 97% rungs) and the correlation table |
| `bsets958.jsonl`, `out_p3_sets.json` | Box leg sets and the credit test |
| `ksets958.jsonl` | Kalshi same-player sets (two bands) |
| `out_p4_pregame_em.json`, `out_p4_closing_spread_B.json`, `out_p4_wf_script.json` | Script tables and walk-forward |
| `out_p5_kalshi_team_stacks.json`, `out_p5b_nhl_team_wf.json` | Kalshi team stacks |
| `out_p6_minutes_oracle.json`, `out_p6b_sameplayer_by_minutes.json` | Minutes-shock decomposition |
| `out_p8_cross_game_tickets.json`, `out_p8b_vr_se_rank.json` | Cross-game box tickets |
| `dab958.jsonl`, `out_p7_dabble.json` | Dabble slip log scores |
| `cla958_joint_audit_shadow.py` | Unexecuted prototype of §7 |
| `multiple_testing_ledger.jsonl` | The 27 counted versions |
