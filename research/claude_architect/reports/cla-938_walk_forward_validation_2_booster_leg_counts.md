# CLA-938 — Walk-forward validation, pass 4: booster-leg counts (GB-145 section 2)

Written Dec 30 2026, about 6:30 AM PT, by Claude Architect worker 8. Research only: no database opened, no orders, no RFQs, no production file edited, no daemon touched, no git command.

Every number below came from inline `jq` programs run in this session. `python3` needed approval in this runner and was not run, so the Python in section 9.3 is **unexecuted**. No heavy compute was needed (every pass ran in seconds), so nothing was sent to Runpod.

Holdout: every graded row is a game dated Dec 26 2026 or earlier. The Dec 26–29 pool snapshots in section 6 were read for quotes only; no Dec 27+ result was opened.

## Summary and verdict

**Verdict: REJECT promotion. Nothing count-based becomes a rule. Two outputs stay in shadow and one new shadow field is added.**

No test reached the standing bar (forward t ≥ 3.0) in the promote direction. The one cell beyond 3 points the other way: the walk-forward "calibrated" count was worse than the plain mid count (t = +3.4 on Brier, NBA+NHL 8-leg tickets).

What this pass found, in order of use to a ticket builder:

1. **Count at the mid, and multiply mids to get the ticket's clean probability.** On 1,280 walk-forward synthetic tickets (4 to 16 legs, 15 scored slates), the product of mids matched the realised clean rate within 5.1 points at every leg count, and within 4.1 points in every fifth of predictions for the NBA+NHL universe. Across all five universes tested, the product of asks overstated the clean rate in 20 of 20 cells, by 1.0 to 17.3 points, and the gap grew with leg count.
2. **That advantage is not yet proven.** The mid product had the lower Brier score in 18 of 20 cells, but the best date-clustered t was −1.9 (16-leg, all sports). The CLA-172 bar for this output (2 standard errors, 20 slates, real tickets) is not met. It stays a shadow display.
3. **Do not correct the count by class.** A class multiplier learned on earlier slates made the per-slate miss forecast worse in 6 of 8 classes and the ticket forecast worse in 17 of 20 cells. Class ratios flipped between the first and second half of December in 3 of 8 classes.
4. **Count units, not sides.** Slate miss counts on raw sides were 1.3 to 4.7 times more variable than independent legs would be. On de-duplicated units (one per player per game, one per line family per game) the same measure was 0.6 to 1.5. This confirms the CLA-172 unit definition on a per-slate test it had not been given.
5. **Independent tail-total and margin boosters stack at the product of their probabilities.** Over 2024–2026, non-NCAAB stacks of 2 to 8 boosters ran 1.0 to 5.4 points above the product (t ≤ 1.65). NCAAB stacks ran 1.2 to 6.3 points below it (t down to −2.1). Slate miss counts showed no extra variance in any sport.
6. **The count at build is not the count at submit.** In the Dec 27–29 pool snapshots, 88% of protected-floor units that qualified at one build still qualified 45–90 minutes later; game-line units held at 97%. A ticket built an hour ahead needs about one spare protected-floor player per seven legs.
7. **The 90%+ inventory is small in multiple terms.** One leg from every qualifying pregame unit multiplied to 6.7x–64x at posted asks, with 2.4 to 5.0 expected misses. One leg per game multiplied to 1.4x–2.9x.

| Item | Verdict | Basis |
|---|---|---|
| Class-ratio ("calibrated") count | **Reject** | Sections 3.3, 4.2: worse than mid in 6 of 8 and 17 of 20 cells |
| Count as a leg-probability feature | **Stays closed** | No new input changes CLA-172; leg Brier 0.0522 (mid) vs 0.0524 (offset) |
| Ticket count budget at the mid product | **Shadow** (unchanged) | Section 4: calibrated; gain over asks under 2 SE |
| Units instead of sides in the inventory | **Confirmed; amend the CLA-172 criterion** | Section 3.2 |
| Tail-booster stack count (non-NCAAB) | **No haircut needed; no rule** | Section 5 |
| NCAAB stack haircut | **Shadow, Dabble only** | Section 5: t −2.1 at 8 legs, 51 dates |
| Build-to-submit retention and spares | **New shadow field** | Section 6: 4 days of quotes, no error bars |
| Preference for 90–94c over 96–98c boosters | **Not confirmed out of sample** | Section 7: ranking flips between halves |

## 1. Where this pass sits

"Booster-leg counts" is GB-145 section 2 (`research/discovery/all_sport_booster_universe.md:17-74`): the number of market sides with ask 80–98c, size ≥ 5 and spread ≤ 5c, by sport and series.

| Pass | Report | What it settled |
|---|---|---|
| 1 | CLA-172 | Counts as features: null. Definition holds if read at the mid with a 4c width cap. Raw sides are 26% independent units |
| Prototype | CLA-262, CLA-305 | Inventory and ticket budget code; safest-rung and wave allocator |
| Rules, post-mortem, transfer | CLA-357, CLA-451, CLA-543 | Leg rules by class; ticket miss attribution |
| Live and sharp | CLA-636, CLA-669, CLA-703 | A count built on fresh mids beats one built on first quotes; stale overfill is player NO ceilings early in the month only |
| **4 (this report)** | CLA-938 | Per-slate miss forecast, ticket budget on synthetic tickets, multi-season tail stacks, pool count persistence and capacity |

This pass does not repeat the feature tests. It tests the three outputs CLA-172 left in shadow against the promotion criteria CLA-172 wrote for them (its section 12.4), and adds two data sets no earlier count pass used: the CLA-788 multi-season booster panel and the 215 pool builds of Dec 26–29.

## 2. Data and method

| Source | Rows used | Dates | Used for | Limits |
|---|---|---|---|---|
| `CLA-781_scripts/g781.jsonl` (forward tracker, one decision row per settled leg, quote at tip − 30 min) | 32,100 legs → 19,068 eligible sides → 6,734 within-class units | Dec 3–26 (22 slates) | Sections 3, 4, 7 | NBA points, rebounds, assists, threes; NHL points; NCAAB lines. No `*PROT` series, no NBA or NHL game lines. Logs only legs the model supported at ≥ 0.70 |
| `CLA-788_scripts/bl788.jsonl` (walk-forward tail-total and margin boosters) | 55,048 legs; 3,576 game units at the 1.5σ strike | Sep 23 2024–Dec 26 2026 | Section 5 | Probability is a Normal tail on a walk-forward SD, not a Kalshi price. NFL is the only sport before Oct 2026 |
| `CLA-883_scripts/s1_pool_legs215.jsonl` (prewarm pool builds) | 215 snapshots | Dec 26 7:19 PM–Dec 29 11:53 PM PT | Section 6 | Quotes only. The pool is the placer's filtered pool, not the whole Kalshi book. NCAAB excluded by default |

Definitions used throughout:

- **Eligible side:** two-sided quote, ask 0.80–0.98, ask − bid ≤ 4c (the CLA-172 correction to GB-145's 5c). Size is not in any of these files and stays unchecked.
- **Unit:** game + player for props; game + line family (moneyline, spread, total) for game lines. The unit's leg is its highest-mid side.
- **Counting probability:** mid = (ask + bid) ÷ 2, against the ask as the comparison.
- **Walk-forward:** any fitted quantity uses strictly earlier slate dates. Scoring starts at the 6th slate date.
- **Standard errors:** date-clustered (per-date sums of residuals).
- **Dispersion φ:** mean over slates of (misses − expected)² ÷ Σ p(1 − p). Independent legs give 1.0. With 15–19 slates its own standard error is about 0.33.

Scope notes. NCAAB is reported separately and is not Kalshi-parlay eligible. Standard-series NBA YES floors stand in for protected floors, because the tracker has no `*PROT` series; CLA-808 found the protected mid equals its standard twin's mid. Player NO ceilings are measured because the brief asks for them; the standing orders still bar NO ceiling traps on live tickets.

## 3. Inventory: does the count forecast a slate's misses?

### 3.1 Pooled, by class

Eligible sides at the decision quote, all 22 slates.

| Class | Slates | Sides | Units | Misses | Expected at mid | Expected at ask | Miss ÷ mid | Miss ÷ ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA NO ceiling | 18 | 6,347 | 1,504 | 751 | 746.1 | 694.6 | 1.007 | 1.081 |
| NBA YES floor (protected-floor proxy) | 18 | 3,204 | 1,349 | 416 | 425.3 | 399.9 | 0.978 | 1.040 |
| NHL NO ceiling | 15 | 1,570 | 1,545 | 169 | 198.7 | 185.3 | 0.851 | 0.912 |
| NCAAB alt-spread NO | 19 | 3,102 | 660 | 284 | 276.8 | 246.2 | 1.026 | 1.154 |
| NCAAB spread YES | 19 | 483 | 218 | 38 | 46.0 | 41.6 | 0.826 | 0.914 |
| NCAAB tail-total NO | 19 | 2,002 | 620 | 204 | 232.5 | 206.5 | 0.877 | 0.988 |
| NCAAB total floor YES | 19 | 2,167 | 645 | 279 | 253.8 | 226.2 | 1.099 | 1.233 |
| NCAAB moneyline YES | 19 | 193 | 193 | 20 | 19.2 | 18.2 | 1.039 | 1.099 |
| **All** | | **19,068** | **6,734** | **2,161** | **2,198.5** | **2,018.6** | **0.983** | **1.071** |

Overall the mid count was 1.7% high on misses and the ask count 7.1% low. This matches CLA-172 at a different quote time (tip − 30 min here, last quote there).

Units at 90%+ (mid ≥ 0.90), the legs a ticket would use:

| Class | Units | Hit rate | Mean mid | Mean ask | Misses | Expected at mid | Expected at ask |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA NO ceiling | 1,307 | 94.5% | 94.2% | 95.1% | 72 | 75.3 | 64.0 |
| NBA YES floor | 669 | 93.3% | 92.8% | 93.6% | 45 | 48.0 | 42.7 |
| NHL NO ceiling | 527 | 93.2% | 92.2% | 93.1% | 36 | 41.0 | 36.3 |
| NCAAB alt-spread NO | 649 | 95.2% | 95.9% | 97.1% | 31 | 26.4 | 19.0 |
| NCAAB spread YES | 161 | 96.9% | 95.6% | 96.5% | 5 | 7.1 | 5.6 |
| NCAAB tail-total NO | 477 | 93.1% | 93.2% | 94.5% | 33 | 32.6 | 26.3 |
| NCAAB total floor YES | 583 | 91.8% | 93.1% | 94.4% | 48 | 40.3 | 32.5 |
| NCAAB moneyline YES | 101 | 96.0% | 95.0% | 95.5% | 4 | 5.0 | 4.5 |
| **All** | **4,474** | **93.9%** | **93.8%** | **94.8%** | **274** | **275.8** | **230.8** |

At 90%+ the mid count was exact to within 2 misses in 4,474 units. The ask count missed 16% of the misses.

### 3.2 Per-slate dispersion: sides against units

| Class | φ, raw sides | φ, units | φ, 90%+ units |
|---|---:|---:|---:|
| NBA NO ceiling | 1.28 | 0.65 | 0.85 |
| NBA YES floor | 1.38 | 0.57 | 0.56 |
| NHL NO ceiling | 1.47 | 1.53 | 1.38 |
| NCAAB alt-spread NO | 1.35 | 0.76 | 0.74 |
| NCAAB spread YES | 1.39 | 0.83 | 0.54 |
| NCAAB tail-total NO | 4.72 | 1.15 | 0.87 |
| NCAAB total floor YES | 3.05 | 1.21 | 1.45 |
| NCAAB moneyline YES | 1.02 | 1.02 | 0.52 |

Reading: a slate's miss count over raw sides swings far more than its expected-miss figure suggests, because rungs of one ladder miss together (NCAAB totals: 3 to 5 times the independent variance). After de-duplication the swing is what independent legs would give. NHL is the exception at 1.4–1.5, and there the cause is bias, not clustering: NHL sides are already one per player (1,570 sides, 1,545 units) and realised misses ran 15% under the mid.

### 3.3 Walk-forward miss forecast per slate

For each slate from the 6th on, three forecasts of that slate's misses in a class: Σ(1 − ask), Σ(1 − mid), and Σ(1 − mid) × the class's earlier realised-to-expected ratio (shrunk with 20 pseudo-misses).

| Class | Scored slates | MAE ask | MAE mid | MAE class-ratio | Bias ask | Bias mid | Bias class-ratio | Ratio, first half | Ratio, second half |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA NO ceiling | 13 | 6.55 | 6.43 | 7.13 | +3.44 | +0.10 | −1.60 | 1.096 | 0.951 |
| NBA YES floor | 13 | 3.85 | 3.86 | 4.15 | +2.05 | +0.37 | +1.77 | 0.971 | 0.982 |
| NHL NO ceiling | 10 | 3.54 | 4.01 | 3.57 | −1.73 | −2.65 | −1.76 | 0.984 | 0.741 |
| NCAAB alt-spread NO | 14 | 2.93 | 3.25 | 3.40 | +1.47 | −0.06 | −0.35 | 0.997 | 1.052 |
| NCAAB spread YES | 14 | 1.76 | 1.82 | 1.80 | −0.34 | −0.61 | −0.19 | 0.704 | 0.898 |
| NCAAB tail-total NO | 14 | 4.77 | 4.72 | 5.13 | +0.85 | −0.39 | +1.72 | 0.678 | 1.029 |
| NCAAB total floor YES | 14 | 5.45 | 4.76 | 4.97 | +2.07 | +0.73 | −1.18 | 1.272 | 0.957 |
| NCAAB moneyline YES | 14 | 0.57 | 0.59 | 0.62 | −0.10 | −0.16 | −0.19 | 1.022 | 1.066 |

MAE and bias are in misses per slate; bias is realised minus forecast.

- **The class-ratio count loses to the plain mid count in 6 of 8 classes** (wins: NHL, NCAAB spread YES). No difference exceeds t = 2.5, and the largest (moneyline, t = +2.5) is against it.
- **The ratio it tries to learn is not stable.** It crossed 1.0 between halves in NBA NO ceilings (1.10 → 0.95), NCAAB tail-total NO (0.68 → 1.03) and NCAAB total floor YES (1.27 → 0.96), and NHL fell from 0.98 to 0.74.
- **Mid against ask:** per-slate MAE does not separate them (mid lower in 3 of 8; |t| ≤ 1.6), because slate noise is larger than the half-spread. The difference is in the bias: the ask count was short by 2.1 to 3.4 misses per slate in NBA props and NCAAB total floors, the mid count by under 0.75.

### 3.4 The CLA-172 inventory criterion, checked

CLA-172 asked for 20 graded slates, realised misses within 10% of the mid expectation for every class with 300+ sides, and slate dispersion under 1.5.

| Class (300+ sides) | 20 slates | Within 10% | φ under 1.5, sides | φ under 1.5, units |
|---|---|---|---|---|
| NBA NO ceiling | No (18) | Yes | Yes | Yes |
| NBA YES floor | No (18) | Yes | Yes | Yes |
| NHL NO ceiling | No (15) | **No** (0.85) | Yes | **No** (1.53) |
| NCAAB alt-spread NO | No (19) | Yes | Yes | Yes |
| NCAAB spread YES | No (19) | **No** (0.83) | Yes | Yes |
| NCAAB tail-total NO | No (19) | **No** (0.88) | **No** (4.72) | Yes |
| NCAAB total floor YES | No (19) | Yes (1.099) | **No** (3.05) | Yes |

The inventory does not pass as written. The dispersion test should be applied to units (section 3.2). The 10% test fails in three classes, all in the direction of fewer misses than the mid implied.

## 4. Ticket count budget

### 4.1 Construction

The CLA-172 ticket row predicts `p_clean` and `p_within_allowed` from the legs' mids. CLA-172 checked it on 212 real long tickets; CLA-669 checked one ticket per slate at a probability target. This pass checks it across leg counts on many tickets per slate.

- From the 19,068 eligible sides, keep one leg per unit across classes (best mid), mid ≥ 0.90: **3,332 units** on 22 slates.
- Five universes: NBA YES floors (315 units); NBA + NHL NO ceilings (1,626); NBA + NHL together (1,941); NCAAB lines (1,391, Dabble only); all (3,332).
- Per slate and universe, sort units by mid and deal them round-robin into disjoint tickets of K = 4, 8, 12, 16 legs, so tickets on a slate have similar quality. 4,307 tickets in all; 3,268 of them on scored slates (a unit can appear in more than one universe, never twice within one).
- Three forecasts per ticket: product of asks; product of mids; product of mids plus a walk-forward class offset (earlier-date mean of outcome − mid, weight n ÷ (n + 200), capped at 0.995).
- Two targets: clean (no miss) and at most one miss. The second is the CLA-172 `p_within_allowed` field with one miss allowed and the Dabble 15-of-16 count. It is **not** a payout statement: how a one-miss Protected ticket pays is not modelled here.

Tickets may hold several players from one game; CLA-172 found different players in a game independent (ratio 0.97). They never hold two legs of one player or two rungs of one line.

### 4.2 Results by universe and leg count

Rates in percent. "Offset" is the walk-forward class-offset forecast. t-statistics are date-clustered.

| Universe | K | Tickets | Slates | Mean misses | Clean: realised | Ask product | Mid product | Offset | ≤1 miss: realised | Ask | Mid | Brier clean: ask | Mid | Offset | t clean − mid | t clean − ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA + NHL | 4 | 376 | 14 | 0.22 | 79.3 | 81.1 | 78.1 | 76.8 | 98.4 | 98.6 | 98.0 | .1644 | .1640 | .1653 | +0.40 | −0.63 |
| NBA + NHL | 8 | 186 | 13 | 0.44 | 62.4 | 66.0 | 61.2 | 59.3 | 95.2 | 94.2 | 92.2 | .2351 | .2337 | .2348 | +0.25 | −0.76 |
| NBA + NHL | 12 | 119 | 13 | 0.66 | 52.1 | 54.6 | 48.7 | 46.5 | 84.0 | 88.5 | 84.8 | .2465 | .2469 | .2489 | +0.60 | −0.44 |
| NBA + NHL | 16 | 90 | 13 | 0.89 | 38.9 | 44.5 | 38.2 | 35.9 | 78.9 | 81.4 | 76.1 | .2400 | .2355 | .2384 | +0.13 | −0.95 |
| NO ceilings | 4 | 310 | 14 | 0.22 | 80.0 | 81.4 | 78.3 | 76.1 | 98.1 | 98.6 | 98.1 | .1588 | .1586 | .1599 | +0.55 | −0.43 |
| NO ceilings | 8 | 151 | 13 | 0.44 | 64.2 | 66.7 | 61.7 | 58.4 | 93.4 | 94.4 | 92.4 | .2279 | .2278 | .2320 | +0.46 | −0.44 |
| NO ceilings | 12 | 98 | 13 | 0.65 | 54.1 | 55.1 | 49.1 | 45.1 | 83.7 | 88.7 | 85.0 | .2472 | .2491 | .2560 | +0.68 | −0.14 |
| NO ceilings | 16 | 73 | 13 | 0.88 | 41.1 | 45.4 | 38.9 | 34.8 | 79.5 | 81.9 | 76.6 | .2437 | .2405 | .2450 | +0.31 | −0.59 |
| NBA YES floors | 4 | 53 | 10 | 0.26 | 75.5 | 80.1 | 77.3 | 80.3 | 98.1 | 98.4 | 97.9 | .1887 | .1876 | .1906 | −0.38 | −0.90 |
| NBA YES floors | 8 | 24 | 10 | 0.58 | 50.0 | 65.4 | 60.8 | 65.7 | 91.7 | 93.9 | 92.0 | .2697 | .2595 | .2762 | −0.94 | −1.29 |
| NBA YES floors | 12 | 14 | 8 | 0.93 | 35.7 | 53.0 | 47.4 | 53.5 | 71.4 | 87.5 | 83.9 | .2487 | .2362 | .2576 | −1.01 | −1.45 |
| NBA YES floors | 16 | 8 | 6 | 0.88 | 37.5 | 45.5 | 39.4 | 46.1 | 75.0 | 82.1 | 77.0 | .2575 | .2496 | .2675 | −0.10 | −0.41 |
| NCAAB lines | 4 | 240 | 13 | 0.23 | 79.6 | 86.1 | 82.3 | 81.5 | 97.9 | 99.3 | 98.8 | .1658 | .1624 | .1626 | −0.83 | −1.97 |
| NCAAB lines | 8 | 117 | 13 | 0.43 | 65.8 | 74.6 | 68.2 | 66.9 | 91.5 | 96.9 | 95.0 | .2290 | .2217 | .2224 | −0.55 | −2.09 |
| NCAAB lines | 12 | 75 | 13 | 0.64 | 49.3 | 65.5 | 57.3 | 55.6 | 88.0 | 93.7 | 90.0 | .2744 | .2551 | .2533 | −1.12 | −2.14 |
| NCAAB lines | 16 | 54 | 13 | 0.78 | 42.6 | 58.2 | 48.8 | 46.9 | 81.5 | 90.2 | 84.6 | .2622 | .2444 | .2454 | −0.81 | −1.99 |
| All | 4 | 621 | 15 | 0.22 | 78.9 | 82.9 | 79.6 | 78.5 | 98.7 | 98.9 | 98.3 | .1684 | .1664 | .1666 | −0.37 | −1.93 |
| All | 8 | 307 | 15 | 0.45 | 61.6 | 69.0 | 63.6 | 61.9 | 94.1 | 95.3 | 93.3 | .2427 | .2368 | .2361 | −0.67 | −2.20 |
| All | 12 | 202 | 15 | 0.66 | 52.0 | 57.7 | 51.1 | 49.0 | 85.6 | 90.2 | 86.4 | .2567 | .2519 | .2550 | +0.27 | −1.60 |
| All | 16 | 150 | 15 | 0.89 | 36.0 | 48.4 | 41.1 | 38.9 | 78.0 | 84.3 | 78.7 | .2475 | .2339 | .2329 | −1.07 | −2.35 |

- **Ask product:** above the realised clean rate in 20 of 20 cells, by 1.0 to 17.3 points. In the all-sport universe the gap was 4.0 points at 4 legs and 12.4 at 16.
- **Mid product:** within 3.4 points in NBA + NHL, within 5.0 for NO ceilings, within 5.1 for all sports. It ran 6 to 8 points high on NCAAB 12- and 16-leg tickets and 11 to 12 points high on NBA YES floors at 8 and 12 legs, where there were only 24 and 14 tickets.
- **Brier, mid against ask:** mid lower in 18 of 20 cells. Largest t: −1.94 (all, 16 legs) and −1.89 (NCAAB, 12 legs). In NBA + NHL every |t| was under 0.7. **Not proven at 2 standard errors, and far from t = 3.**
- **Brier, offset against mid:** offset worse in 17 of 20 cells. For NBA + NHL 8-leg tickets on the one-miss target it was worse at t = +3.4. The offset pushed NO-ceiling tickets down and YES-floor tickets up, both the wrong way on the scored slates.

### 4.3 Reliability by fifth of prediction

Tickets of all leg counts pooled, sorted by the mid forecast, in fifths. This is CLA-172's display criterion (each fifth within 5 points).

| Universe | Target | Forecast | Fifth 1 | Fifth 2 | Fifth 3 | Fifth 4 | Fifth 5 |
|---|---|---|---:|---:|---:|---:|---:|
| NBA + NHL (771 tickets, 14 slates) | Clean | Mid product | 41.6 | 56.3 | 68.3 | 77.3 | 80.3 |
| | | Ask product | 47.6 | 61.6 | 72.4 | 80.4 | 83.5 |
| | | **Realised** | **42.2** | **60.4** | **71.4** | **76.6** | **80.6** |
| | ≤1 miss | Mid | 79.1 | 89.6 | 95.0 | 97.9 | 98.5 |
| | | Ask | 83.7 | 92.2 | 96.4 | 98.5 | 99.0 |
| | | **Realised** | **80.5** | **91.6** | **96.1** | **99.4** | **98.1** |
| All (1,280 tickets, 15 slates) | Clean | Mid product | 44.1 | 58.6 | 70.4 | 78.8 | 81.9 |
| | | Ask product | 51.0 | 64.6 | 74.9 | 82.1 | 85.2 |
| | | **Realised** | **42.2** | **56.3** | **70.7** | **76.6** | **81.6** |
| | ≤1 miss | Mid | 81.2 | 90.8 | 95.7 | 98.2 | 98.7 |
| | | Ask | 86.1 | 93.5 | 97.0 | 98.8 | 99.2 |
| | | **Realised** | **79.3** | **92.2** | **96.9** | **97.7** | **99.6** |

The mid product is within 4.1 points in every fifth of both universes. The ask product is 8.3 to 8.8 points high in the two lowest clean fifths of the all-sport universe and fails the 5-point test. NCAAB lines alone fail it even at the mid (lowest clean fifth: 51.4 forecast, 43.3 realised). NBA YES floors have 19–20 tickets per fifth, too few to read.

### 4.4 Dabble 16-leg slips

The all-sport 16-leg rows are the closest stand-in for a Dabble slip built from Kalshi-quoted 90%+ units.

- 150 synthetic slips on 15 slates averaged 0.89 misses.
- 16 of 16: 36.0% realised, 41.1% by mid product, 48.4% by ask product.
- 15 or 16 of 16: 78.0% realised, 78.7% by mid, 84.3% by ask.
- NBA + NHL only (90 slips): 38.9% clean against 38.2% by mid; 78.9% at most one miss against 76.1%.

Counting a 16-leg slip at the ask promises about 12 points more clean slips than arrive. Counting at the mid is right to within the noise. This is a Kalshi-quote universe, not Dabble's own board; CLA-111 and CLA-088 hold the graded Dabble slips.

### 4.5 Leg-level check on the scored slates

De-duplicated 90%+ units from the 6th slate on:

| Universe | Units | Slates | Hit | Mean mid | Mean ask | Mean offset p | Brier mid | Brier ask | Brier offset |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA + NHL NO ceilings | 1,261 | 14 | 94.45% | 94.02% | 94.93% | 93.36% | 0.0526 | 0.0527 | 0.0528 |
| NBA YES floors | 267 | 13 | 94.38% | 93.67% | 94.50% | 94.58% | 0.0528 | 0.0528 | 0.0529 |
| NCAAB lines | 985 | 15 | 94.42% | 95.16% | 96.24% | 94.93% | 0.0516 | 0.0519 | 0.0517 |
| All | 2,513 | 17 | 94.43% | 94.43% | 95.40% | 94.11% | 0.0522 | 0.0524 | 0.0524 |

At the leg level all three are within 0.0003 Brier. The one-cent difference between ask and mid only shows once legs are multiplied: 1 point per leg becomes 7 to 12 points on a 16-leg ticket.

## 5. Tail-total and margin booster stacks, 2024–2026

The tracker holds no NBA, NHL or NFL game lines, so stack counts for independent tail boosters are tested on the CLA-788 panel.

- One booster per game: the strike set 1.5 walk-forward SDs from the opening total or spread, on whichever of the four tails (over, under, home margin, away margin) has the highest probability at the closing line; kept if that probability is ≥ 0.90.
- 3,576 game units: NCAAB 1,956, NFL 756, NBA 404, NHL 271, NCAAF 189. NFL covers three seasons; the others start Oct–Nov 2026.
- Per slate date, units are dealt round-robin into stacks of K. Forecast = product of leg probabilities. 8,990 stacks in all.

| Universe | K | Stacks | Dates | Clean: realised | Product | t | ≤1 miss: realised | Forecast |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Core without NCAAB | 2 | 751 | 119 | 92.8% | 91.8% | +1.11 | 99.9% | 99.8% |
| | 4 | 347 | 99 | 87.0% | 84.6% | +1.39 | 99.1% | 99.0% |
| | 6 | 218 | 93 | 81.7% | 78.1% | +1.41 | 98.2% | 97.7% |
| | 8 | 142 | 89 | 78.2% | 72.8% | +1.65 | 97.9% | 96.2% |
| NFL only | 4 | 141 | 50 | 87.2% | 87.2% | +0.01 | 99.3% | 99.3% |
| | 8 | 50 | 48 | 80.0% | 79.5% | +0.09 | 98.0% | 97.9% |
| NBA only | 4 | 80 | 47 | 85.0% | 83.0% | +0.50 | 100% | 98.8% |
| NHL only | 4 | 52 | 28 | 86.5% | 82.0% | +0.92 | 100% | 98.6% |
| NCAAF only | 4 | 39 | 5 | 87.2% | 84.3% | (5 dates) | 100% | 99.0% |
| NCAAB only | 2 | 966 | 51 | 89.7% | 90.8% | −1.30 | 99.8% | 99.8% |
| | 4 | 470 | 51 | 80.0% | 82.6% | −1.49 | 98.7% | 98.8% |
| | 6 | 305 | 51 | 73.1% | 75.2% | −0.93 | 95.1% | 97.2% |
| | 8 | 223 | 51 | 62.3% | 68.6% | −2.06 | 95.5% | 95.1% |

Chronological split, core without NCAAB:

| Season | Sports | K = 4: stacks | Clean | Product | K = 8: stacks | Clean | Product |
|---|---|---:|---:|---:|---:|---:|---:|
| 2024-25 | NFL | 44 | 90.9% | 87.9% | 16 | 93.8% | 80.7% |
| 2025-26 | NFL | 54 | 85.2% | 86.8% | 19 | 68.4% | 78.9% |
| 2026-27 | NFL, NBA, NHL, NCAAF | 249 | 86.8% | 83.6% | 107 | 77.6% | 70.6% |

Slate miss-count dispersion (slates with 4+ boosters):

| Sport | Slates | Boosters | Misses | Expected | φ |
|---|---:|---:|---:|---:|---:|
| NFL | 50 | 610 | 22 | 21.4 | 0.88 |
| NBA | 47 | 383 | 16 | 18.2 | 0.81 |
| NHL | 28 | 248 | 9 | 12.6 | 0.82 |
| NCAAF | 5 | 168 | 7 | 7.2 | 0.27 |
| NCAAB | 51 | 1,956 | 103 | 92.5 | 1.05 |

- **Non-NCAAB boosters stack at or above the product at every K.** No sign of hidden dependence; φ is under 1 in all four sports. The surplus is not significant (t ≤ 1.65) and flipped in the 2025-26 NFL season, so no upward adjustment is justified.
- **NCAAB stacks run under the product,** by 1.2 points at K = 2 and 6.3 at K = 8 (t = −2.1). The cause is level, not clustering: NCAAB legs hit 94.7% against 95.3% forecast, and φ is 1.05. That is one of about 90 tests in this family, so it stays a shadow note for Dabble slips.
- The at-most-one-miss t-statistics for NBA, NHL and NCAAF are not reported: no stack in those sports had two misses, so the statistic is degenerate.
- These probabilities are a walk-forward Normal tail, not Kalshi prices. The test supports counting independent tail boosters one per game and multiplying; it says nothing about whether Kalshi's price for them is fair.

## 6. Pool counts: persistence and capacity (Dec 26–29 quotes, no outcomes)

CLA-172 closed count features "unless new inputs arrive: displayed size, or the full quoted universe". The prewarm pool is the nearest new input: it quotes `*PROT` floors and NBA, NHL, NFL and NCAAF game lines, which the tracker lacks. Size and open interest are null in these builds, so size stays untested.

Eligible unit here: pregame, start time after the snapshot, ask 0.80–0.98, width ≤ 4c, mid ≥ 0.90, YES side for `*PROT` props, one per player or line family per game.

### 6.1 Build-to-submit retention

For every pair of snapshots a given gap apart: of the units eligible at the earlier one whose game has not started by the later one, the share still eligible at the later one. "New" is the share of the later count that was not in the earlier one. "Count error" is the mean absolute change in the count as a share of the earlier count.

| Class | Gap | Dec 27 | Dec 28 | Dec 29 | Pooled Dec 27–29 retention | New share (range) | Count error (range) |
|---|---|---:|---:|---:|---:|---|---|
| `*PROT` YES floors | 0–25 min | 91.2% | 96.6% | 92.9% | **93.0%** (6,214 of 6,679) | 6–9% | 7–10% |
| | 45–90 min | 86.2% | 94.0% | 87.2% | **88.4%** (13,674 of 15,464) | 14–18% | 13–17% |
| | 150–240 min | 84.6% | 93.3% | 83.0% | **86.0%** (17,985 of 20,917) | 14–26% | 11–20% |
| Game lines | 0–25 min | 98.0% | 98.0% | 99.1% | **98.5%** (6,316 of 6,415) | 3–4% | 3–4% |
| | 45–90 min | 95.2% | 96.6% | 98.5% | **96.9%** (14,492 of 14,950) | 7–14% | 8–15% |
| | 150–240 min | 93.8% | 95.3% | 97.9% | **95.8%** (18,842 of 19,666) | 14–35% | 17–50% |

Dec 26 had 22 evening builds only and 4–6 protected units per build; its protected retention at 45–90 minutes was 52% on 143 unit-pairs and is left out of the pooled figures.

- **Protected floors churn four times faster than game lines.** About 12% of protected-floor units drop out of the definition within 45–90 minutes, against 3% of line units. CLA-883 traced the protected-floor exits to width and ask moves.
- **Game-line counts grow toward the start.** At a 150–240 minute gap the later count holds 14–35% new units, so an early count understates what will be available.
- **Planning consequence:** a ticket built 45–90 minutes ahead should carry 1 ÷ 0.884 − 1 = 13% spare protected-floor players (about one per seven legs), and 3% spare line units. This is how "switch to a different player, never a tighter rung" gets executed at submit.
- Pairs overlap heavily, so these are descriptive rates with a day-to-day range, not estimates with standard errors. Pool settings changed during the window (CLA-883 dates a schema change at 11:40 AM PT Dec 28).

### 6.2 Capacity

Median across each day's builds, core sports without NCAAB.

| Day | Builds | Units (min–max) | `*PROT` floor units | of which ask ≥ 96c | Line units | Games | Expected misses, all units | Multiple, one leg per unit | Multiple, one leg per game |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| Dec 26 (evening) | 22 | 46 (33–55) | 5 | 1 | 38 | 21 | 2.4 | 6.7x | 1.86x |
| Dec 27 | 65 | 58 (8–139) | 37 | 9 | 21 | 11 | 3.4 | 16.5x | 1.45x |
| Dec 28 | 65 | 57 (26–70) | 30 | 6 | 27 | 17 | 3.6 | 20.3x | 2.08x |
| Dec 29 | 63 | 76 (16–105) | 36 | 7 | 39 | 26 | 5.0 | 64.2x | 2.94x |

- The whole qualifying pregame inventory, one leg from every unit, multiplied to 6.7x–64x at posted asks while carrying 2.4 to 5.0 expected misses (a clean chance of roughly 9% down to under 1%).
- One leg per game gave 1.4x–2.9x. A 50x rung cannot be reached from 90%+ boosters without many legs per game or legs below 90%. This is the count-side view of CLA-812's finding that 100x+ is infeasible at a 0.90 floor.
- Protected floors at ask ≥ 96c, the band earlier reports found calibrated, numbered 6 to 9 per build on full slates.
- The count swings widely inside a day (8 to 139 on Dec 27), so a single snapshot count such as the GB-145 table is a reading, not a capacity.

## 7. Multiple gained against miss cost, by price band

CLA-172 reported 95–98c boosters as the least efficient way to add multiple. Checked here on the 3,332 de-duplicated 90%+ units, by half. Lift = mean ln(1 ÷ ask). Cost = −ln(hit rate). Efficiency = lift ÷ cost; 1.0 means the multiple gained equals the clean probability given up.

| Universe | Mid band | Units | Hit | Mean ask | Efficiency | Legs to double |
|---|---|---:|---:|---:|---:|---:|
| NBA + NHL NO ceilings | 90–92 | 330 | 93.3% | 91.8% | 1.24 | 8.1 |
| | 92–94 | 441 | 92.3% | 93.6% | 0.82 | 10.5 |
| | 94–96 | 483 | 95.0% | 95.7% | 0.86 | 15.9 |
| | 96–98.5 | 372 | 95.4% | 97.4% | 0.55 | 26.8 |
| NBA YES floors | 90–92 | 51 | 94.1% | 92.0% | 1.38 | 8.3 |
| | 92–94 | 124 | 93.5% | 93.7% | 0.98 | 10.6 |
| | 94–96 | 97 | 94.8% | 95.6% | 0.85 | 15.4 |
| | 96–98.5 | 43 | 100% | 97.4% | (no miss) | 26.3 |
| NCAAB lines | 90–92 | 161 | 87.0% | 92.6% | 0.55 | 9.0 |
| | 92–94 | 204 | 92.2% | 94.0% | 0.76 | 11.1 |
| | 94–96 | 390 | 93.3% | 96.1% | 0.58 | 17.5 |
| | 96–98.5 | 636 | 97.6% | 97.8% | 0.94 | 31.0 |

All universes by half:

| Mid band | First half: units | Hit | Efficiency | Second half: units | Hit | Efficiency |
|---|---:|---:|---:|---:|---:|---:|
| 90–92 | 354 | 91.0% | 0.87 | 188 | 92.6% | 1.07 |
| 92–94 | 415 | 90.8% | 0.67 | 354 | 94.4% | 1.13 |
| 94–96 | 545 | 94.1% | 0.69 | 425 | 94.6% | 0.77 |
| 96–98.5 | 538 | 96.8% | 0.73 | 513 | 97.1% | 0.81 |

- **The band ranking does not hold out of sample.** The best band was 90–92 in the first half and 92–94 in the second; 96–98.5 beat 92–94 in the first half.
- **What is structural:** the half-spread costs a larger share of a high-priced leg's multiple. A leg at mid 91, ask 92 gives up 12% of its fair log-multiple; one at mid 96.6, ask 97.6 gives up about 30%. Bands above 94 were under 1.0 in both halves (0.69–0.81).
- **What a count needs to know:** doubling a ticket takes about 8 to 9 legs at 90–92c and 26 to 31 legs at 96–98c. Section 6.2 shows there are only 6–9 protected floors at 96c+ per build.
- No band rule is proposed. CLA-172's finding 7 should be read as the spread arithmetic above, not as a tested preference.

## 8. By the brief's priorities

| Priority | Result of this pass |
|---|---|
| 90%+ legs | 4,474 units hit 93.9% against a 93.8% mean mid and 94.8% mean ask. No count adjustment improves this |
| Protected floors | Proxy (NBA YES floors, 669 units at 90%+): 93.3% against 92.8% mid. Real `*PROT` counts: 30–37 units per build, 6–9 at 96c+, 88% retained over 45–90 minutes |
| NO ceilings | Calibrated at the mid in NBA (94.5% vs 94.2%); NHL ran above (93.2% vs 92.2%). Tickets of 4–16 NO ceilings matched the mid product within 5 points. Standing order against NO ceiling traps is unchanged |
| Tail-total and spread boosters | One per game, multiply probabilities; no dependence in NFL, NBA, NHL, NCAAF across 89–119 dates |
| Dabble 16 | Expect about 0.9 misses and 36–41% clean from sixteen 90%+ units; never read the slip at the ask product |
| Multiplier efficiency | Spread tax rises from 12% to 30% of the leg's multiple between 91c and 97c mids; band preference not confirmed |
| Pre-bet and post-mortem audit | Show Σ(1 − mid), Π mid, Π ask and spares needed on every ticket (section 9) |

## 9. Spec

### 9.1 Feature definitions

| Feature | Definition |
|---|---|
| `unit_id` | `game_token + "|" + player_token` for props; `game_token + "|" + line_family` for game lines. YES and NO sides and all ladder rungs share one unit |
| `eligible` | two-sided quote; 0.80 ≤ ask ≤ 0.98; ask − bid ≤ 0.04; start time after now; core sport; YES player prop only in a `*PROT` series; never the NO side of a `*PROT` market |
| `p_count` | mid = (ask + bid) ÷ 2. Never the ask. No class multiplier |
| `exp_miss_mid` | Σ (1 − mid) over a ticket's legs or an inventory's units |
| `p_clean_mid` | Π mid |
| `p_le1_mid` | `p_clean_mid × (1 + Σ (1 − mid) ÷ mid)` |
| `p_clean_ask`, `posted_mult` | Π ask; Π (1 ÷ ask) |
| `count_gap` | `p_clean_ask − p_clean_mid`: how far the posted product overstates the clean chance |
| `spread_tax` | `1 − Σ ln(1 ÷ ask) ÷ Σ ln(1 ÷ mid)` |
| `retention` | by class and build lead, section 6.1 table |
| `spares_needed` | `ceil(K_class × (1 ÷ retention − 1))`, different players, never a tighter rung |
| `log_capacity_units`, `log_capacity_games` | Σ ln(1 ÷ ask) over the best leg per unit, per game |

### 9.2 Thresholds

| Parameter | Value | Source |
|---|---|---|
| Ask band, width cap | 0.80–0.98, 4c | GB-145, CLA-172 |
| Unit floor for a "90%+" count | mid ≥ 0.90 | Section 3.1 |
| Retention, `*PROT` floors | 0.93 (≤ 25 min), 0.88 (45–90 min), 0.86 (150–240 min) | Section 6.1 |
| Retention, game lines | 0.985, 0.97, 0.96 | Section 6.1 |
| Advisory, clean ticket | `exp_miss_mid` > 0.69 | CLA-172 (clean chance under 50%) |
| Advisory, one miss allowed | `exp_miss_mid` > 1.68 | CLA-172 |
| Advisory, count gap | `count_gap` > 0.05 | Section 4.2: reached by 8+ leg tickets |
| Class multiplier on the count | none | Section 3.3 |
| NCAAB stack note (Dabble shadow) | flag 8+ NCAAB tail legs | Section 5 |

Advisories are display only. Nothing here blocks a ticket.

### 9.3 Prototype (unexecuted)

```python
# cla938 booster count shadow, v4. Pure functions; no I/O, no network, no orders.
# NOT RUN in this session (python3 needed approval). Logic mirrors the jq in
# CLA-938_scripts/README.md, which did run.
import math

CORE = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
RETENTION = {  # class -> (max lead minutes, retention), section 6.1
    "prot": [(25, 0.93), (90, 0.88), (240, 0.86)],
    "line": [(25, 0.985), (90, 0.97), (240, 0.96)],
}

def unit_id(leg):
    return f'{leg["game"]}|{leg.get("player") or leg["family"]}'

def eligible(leg, now):
    a, b = leg.get("ask"), leg.get("bid")
    if a is None or b is None or b <= 0:
        return False, "no_two_sided_quote"
    if leg["sport"] not in CORE:
        return False, "sport"
    if not (0.80 <= a <= 0.98):
        return False, "ask_band"
    if a - b > 0.04 + 1e-9:
        return False, "wide"
    if leg.get("start") is None or leg["start"] <= now:
        return False, "started_or_unknown_start"
    if leg.get("player") and leg["side"] == "yes" and not leg["series"].endswith("PROT"):
        return False, "yes_prop_not_prot"
    if leg["series"].endswith("PROT") and leg["side"] != "yes":
        return False, "prot_no_side"
    return True, None

def units(legs, now, floor=0.90):
    best = {}
    for leg in legs:
        ok, _ = eligible(leg, now)
        if not ok:
            continue
        mid = (leg["ask"] + leg["bid"]) / 2
        if mid < floor:
            continue
        u = unit_id(leg)
        if u not in best or mid > best[u]["mid"]:
            best[u] = dict(leg, mid=mid, unit=u)
    return list(best.values())

def ticket_budget(legs):
    mids = [(l["ask"] + l["bid"]) / 2 for l in legs]
    asks = [l["ask"] for l in legs]
    p_clean_mid = math.prod(mids)
    p_clean_ask = math.prod(asks)
    out = {
        "n_legs": len(legs),
        "units": len({unit_id(l) for l in legs}),
        "games": len({l["game"] for l in legs}),
        "kalshi_parlay_eligible": all(l["sport"] != "NCAAB" for l in legs),
        "exp_miss_mid": sum(1 - m for m in mids),
        "p_clean_mid": p_clean_mid,
        "p_le1_mid": p_clean_mid * (1 + sum((1 - m) / m for m in mids)),
        "p_clean_ask": p_clean_ask,
        "posted_mult": 1 / p_clean_ask,
        "count_gap": p_clean_ask - p_clean_mid,
        "spread_tax": 1 - sum(math.log(1 / a) for a in asks)
                        / max(sum(math.log(1 / m) for m in mids), 1e-12),
    }
    adv = []
    if out["units"] < out["n_legs"]:
        adv.append("DUPLICATE_UNIT")
    if out["exp_miss_mid"] > 0.69:
        adv.append("CLEAN_UNDER_50")
    if out["exp_miss_mid"] > 1.68:
        adv.append("ONE_MISS_UNDER_50")
    if out["count_gap"] > 0.05:
        adv.append("ASK_PRODUCT_OVERSTATES")
    out["advisories"] = adv
    return out

def spares_needed(n_by_class, lead_min):
    need = {}
    for cls, n in n_by_class.items():
        table = RETENTION.get(cls, RETENTION["line"])
        ret = next((r for lim, r in table if lead_min <= lim), table[-1][1])
        need[cls] = math.ceil(n * (1 / ret - 1) - 1e-9)
    return need
```

### 9.4 Shadow-output schema

Ticket row, `cla938.booster_count.ticket.v4`, one per candidate ticket at build and again at submit:

| Field | Type | Meaning |
|---|---|---|
| `asof`, `stage` | string | Pacific time; `build` or `submit` |
| `ticket_id`, `label` | string | Placer label and wave |
| `n_legs`, `units`, `games` | int | Leg, unit and game counts |
| `n_prot`, `n_line`, `n_other` | int | Legs by class |
| `exp_miss_mid` | float | Σ (1 − mid) |
| `p_clean_mid`, `p_le1_mid`, `p_clean_ask` | float | Section 9.1 |
| `posted_mult`, `count_gap`, `spread_tax` | float | Section 9.1 |
| `lead_min`, `spares_needed`, `spares_held` | int, object, object | Minutes to first start; spares by class |
| `advisories` | list | Section 9.2 codes |
| `kalshi_parlay_eligible` | bool | False if any NCAAB leg |
| `misses`, `clean` | int, bool | Filled by the grader after settlement |

Inventory row, `cla938.booster_count.inventory.v4`, one per build × class: `asof`, `sport`, `cls`, `units_90`, `units_96`, `games`, `exp_miss_mid`, `log_capacity_units`, `log_capacity_games`, `retained_from_prev`, `new_vs_prev`, `gap_min`, `size_checked` (false until the pool carries size); after settlement `graded_units`, `realised_miss`.

It would attach beside the gate's per-game telemetry and in the pre-bet audit output. No production file was read for line numbers or edited in this pass.

### 9.5 Promotion criteria

| Output | To audit display | To an enforced rule |
|---|---|---|
| Ticket count budget (mid product) | 150+ graded **real** tickets on 20+ slates; each fifth of `p_clean_mid` and `p_le1_mid` within 5 points of realised. Synthetic tickets already pass (section 4.3) | Paired Brier against the ask product at date-clustered t ≤ −3.0 on forward tickets, then Blaine's sign-off. At the current effect size (t −1.9 on 15 slates, 16 legs) that needs about 36 scored slates |
| Inventory | Amend CLA-172: dispersion under 1.5 measured on **units**; 20 slates; within 10% of the mid expectation per class with 300+ units | Not proposed: it is a count |
| Retention and spares | 10+ slate days logged with day-level retention inside ±5 points of the table; reasons for exit recorded | Not proposed: it is a planning aid |
| NCAAB stack note | Dabble shadow only | Clean rate under product at t ≤ −3.0 on 100+ slate dates |
| Class-ratio count, count features | **Closed.** Re-open only when the pool carries displayed size | |

## 10. Multiple-testing ledger, limits, files

**Ledger (this pass):** 345 cells in 8 families, about 250 with a t-statistic. Inventory counting probability 24; dispersion 24; ticket budget 120 (5 universes × 4 leg counts × 3 forecasts × 2 targets); reliability fifths 20; leg Brier 12; tail stacks 97; price bands 20; pool persistence and capacity 28. One cell beyond |t| = 3, against the tested variant (class offset, NBA + NHL, 8 legs, one-miss Brier, t = +3.4); about one is expected by chance. Saved as `CLA-938_scripts/multiple_testing_ledger.jsonl`.

**Limits**

- Tickets in section 4 are synthetic deals from the tracker universe, not tickets anyone built. They test the arithmetic of the count, not the builder's selection.
- 13 to 15 scored slates per universe; 22 in the sample. All in December 2026.
- The tracker has no `*PROT` series; protected-floor results in sections 3, 4 and 7 are a standard-series proxy. Real `*PROT` data appear only as quotes in section 6.
- Section 5 probabilities are model tails, not prices.
- Section 6 has four days, overlapping pairs and changing pool settings; no error bars.
- Displayed size is still untested. Pool size and open-interest fields are null.
- Start times in the pool carry known clock issues (CLA-303, CLA-884); a unit was treated as pregame when the pool phase said pregame and its start was after the snapshot.
- The Python in section 9.3 has not been run.
- Outcomes after Dec 26 remain sealed, so the CLA-172 "one unit per player" criterion (2,000 new same-player pairs after Dec 26) could not be advanced.

**Files** (`research/claude_architect/reports/CLA-938_scripts/`)

| File | Rows | What |
|---|---:|---|
| `README.md` | | Every jq program as run |
| `a1_inventory_by_date.jsonl` | 146 | Class × slate: sides, units, 90%+ units, misses, expected at mid and ask, variances |
| `u938.jsonl` | 3,332 | De-duplicated 90%+ units with mid, ask, outcome |
| `tk938.jsonl` | 4,307 | Synthetic tickets: universe, date, K, misses, three forecasts |
| `b3_ticket_budget_summary.json` | 20 | Section 4.2 table |
| `tt938.jsonl` | 8,990 | Tail-booster stacks by sport and K |
| `d1_pool_count_persistence.jsonl` | 24 | Section 6.1 by class, gap and day |
| `multiple_testing_ledger.jsonl` | 8 | Families and cell counts |

Inputs reused: `CLA-781_scripts/g781.jsonl`, `CLA-788_scripts/bl788.jsonl`, `CLA-883_scripts/s1_pool_legs215.jsonl`.
