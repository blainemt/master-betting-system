# CLA-952 — Walk-forward validation: "Not found" (pass 4)

Claude Architect, Worker 7. Written 2026-12-30, 6:47–7:12 AM PT. Research, specification and prototype only: no bets, no RFQs, no database opened, no production code edited, nothing committed. No game dated 2026-12-27 or later was read.

## 1. Verdict

**Reject every method again. Zero promotions. Recommend closing this brief family.**

The topic is the "Not found" section of `research/discovery/2026-12-24_discovery.md`. It names no hypothesis, only generic tools the scout dismissed: conformal-prediction libraries (MAPIE, crepes), Kelly calculators, and an unread Kaggle page on calibration and clipping. CLA-186 (pass 1) tested the basic versions on one December panel and rejected them. It left three doors open: the methods assume tomorrow's legs behave like yesterday's, the gate certified a set average when a parlay needs every leg, and Kelly had no trustworthy ticket probability.

This pass walks through those three doors with the second-generation versions of the same tools, on three panels CLA-186 did not have. All of them fail to beat the fresh Kalshi mid (the midpoint of the leg's own-side bid and ask).

| Method | Test set | Result against the plain mid | Verdict |
|---|---|---|---|
| Adaptive recalibration: shift the mid by recent hit-minus-mid error (four windows, pooled, per class and per category) | 26,910 legs at mid 0.90+, 252 test dates, four panels | Brier flat or worse. Of 98 distinct cells, 5 reach \|z\| 1.96 (4.9 expected by chance), and 4 of the 5 go against the method | Reject |
| Online adaptive floor (the adaptive-conformal idea applied to the price floor) | same panels, mid 0.80+ | Same hit rate as a fixed floor of equal size on three panels (−0.06 to +0.02 points); 2.1 points worse on MLB | Reject |
| Leg-level certificate: each 2c price window must clear 90% by itself | 56,909 test legs | Does what it says (legs at the certified floor hit 91.1–91.9%), but it is a fixed cut at 91–93c. Per-category version is within ±0.09 points of taking the same number of legs by highest mid | Reject as a selector; log as an audit line (S952-1) |
| CLA-186's set-level gate, re-run on the new panels | same | Same fault on all four: admits legs from 83–89c, selected set hits 90.1–91.7% against 92.1–94.2% for a plain 90c floor | Reject (confirmed) |
| Venn-Abers calibration on the new universes | 26,910 legs | Brier worse in all four panels (+4.0 to +17.8 ×10⁻⁵, z 0.69 to 1.67) | Reject |
| Top 16 and top 8 per slate, one leg per game, ranked by adjusted score | 252 slates, 3,600 legs at K = 16 | By mid 3,388 hits; by the three adjusted scores 3,389, 3,385 and 3,384 | Reject |
| Kelly sizing with a calibrated ticket probability | 3,268 synthetic tickets | The product of mids now matches realized ticket wins (2,178 expected, 2,165 actual), and with that input Kelly stakes $0 on all 3,268 tickets | Reject as a sizing tool; keep the break-even leg edge as an audit number (S952-2) |
| Clip or shrink the Dabble model probability | 307 NHL Dabble legs, 16 test dates | Brier worse than the raw model (z 0.31 to 1.03). A 0.65 cap makes the top-16 expectation honest (70.4 expected, 69 actual; raw model said 78.0) | Reject as a calibrator; shadow S952-3 |

Three plain facts come out of the bucket tables and are worth keeping:

1. **The mid stays calibrated on every new panel.** At mid 0.90+ the hit-minus-mid gap is +0.41 points on tracker legs, −0.45 on period markets and −0.45 on MLB strikeout ladders, none beyond 1.3 standard errors.
2. **Slate-to-slate error does not carry over.** The lag-1 autocorrelation of the daily hit-minus-mid error is +0.04, +0.10, −0.14 and −0.42 on the four panels. An adaptive method has nothing to learn from yesterday.
3. **How high a mid buys a 90% or 95% leg.** A 2c price window first holds a 90% lower bound at 89–91c mid (93c on placed-leg asks). It first holds a 95% lower bound at 95c in the tracker universe and only at 97c+ on period markets, MLB ladders and placed legs.

Standing rules are untouched: Protected Picks stay enabled, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, and a capped safer rung still means switching player, not taking a tighter rung.

## 2. What this pass adds

Six earlier briefs carry this heading. Two readings of "Not found" were used:

- **Generic tools:** CLA-186 (walk-forward), CLA-276 (prototype), CLA-374 (leg rules). Result: conformal gate, Venn-Abers and Kelly rejected; `*PROT` YES under 96c fails; fixed price bands beat a learned floor.
- **Missing evidence:** CLA-465 (post-mortem), CLA-557 (cross-sport), CLA-650 (live and sharp). Result: legs with a missing ask, model or tracker quote hit at their price; never shift a probability because evidence is missing.

This pass stays with the first reading, because that is the one CLA-186 left unfinished. It does not repeat CLA-186's tests. New here:

| CLA-186 left open | Pass 4 test | Section |
|---|---|---|
| "The guarantee assumes tomorrow's legs look like yesterday's" (its reason 4) | Residual persistence, four adaptive shift arms, an online floor | 6.1, 6.2 |
| "Set-level precision is the wrong target for parlays" (reason 2) | A certificate on each 2c price window, pooled and per category, at 0.90 and 0.95 | 6.3 |
| "Kelly needs a joint probability we do not have" (reason 6); re-open condition in its §8.5 | CLA-938's synthetic tickets meet the condition; Kelly re-run with fill credit from CLA-941 | 6.6 |
| Priced legs for one month, three sports; no priced MLB legs | Period markets (49 dates), MLB strikeout ladders (184 dates), a rebuilt tracker panel, placed legs through Dec 26 | 3 |
| Dabble tested with Venn-Abers only | Shift, slope shrink and cap on the NHL Dabble table | 6.7 |

CLA-186's own extract files were offloaded from disk (its scripts folder now holds only the README and the prototype), so every panel here was rebuilt from newer sibling extracts.

## 3. Data

All inputs are JSONL extracts written by sibling briefs. Python and DuckDB need approval in this runner, so every number is from inline `jq`; programs are in `CLA-952_scripts/README.md`.

| Panel | Source extract | Legs at mid 0.80+ | At 0.90+ | Dates | Clusters | Quote time |
|---|---|---:|---:|---|---:|---|
| Tracker universe (`trk`) | `CLA-781_scripts/g781.jsonl` | 19,888 | 9,683 | 22, Dec 3–26 | 943 games | Tip minus 30 min |
| Period markets (`per`) | `CLA-939_scripts/per939_raw.jsonl` | 27,919 | 12,545 | 49, Nov 6–Dec 26 | 693 games | 2 h or more before start |
| MLB strikeout ladders (`mlb`) | `CLA-934_scripts/p934_legs.jsonl` | 12,543 | 6,045 | 184, Mar 25–Sep 27 | 3,936 starts | Last pre-game quote |
| Placed legs (`plc`) | `CLA-758_scripts/legs758.jsonl` | 3,932 | 2,035 | 17, Dec 1–26 | 348 games | Ask at placement |
| Synthetic tickets | `CLA-938_scripts/tk938.jsonl` | 3,268 scored tickets | | 15 | | Tracker mids and asks |
| Dabble NHL legs | `CLA-921_scripts/dab921.jsonl` | 396 with a model probability | | 33, Oct 28–Dec 26 | | Model only, no price |

- **Tracker universe:** NBA player props (YES floors, NO ceilings), NCAAB spreads, totals and moneylines, NHL player NO legs. Quotes up to 5c wide.
- **Period markets:** NBA quarters and halves, NHL periods: winner, spread, total, team total. One leg per market, on the favoured side. New universe since CLA-186.
- **MLB ladders:** Kalshi strikeout rungs for the 2026 season. YES on a low rung is a floor; NO on a high rung is a ceiling. These are the first priced MLB legs tested under this heading.
- **Placed legs:** unique pre-game legs from real tickets. They carry an ask and a `*PROT` flag but no mid, so every placed-leg number is against the ask.
- **Categories used below:** FLOOR (YES player prop), CEIL (NO player prop), TAIL (spread, total, team total), ML (winner), and PFLOOR (`*PROT` YES, placed legs only).
- **Holdout:** each source builder filtered on the ticker date token before joining results. The latest date in every panel is 2026-12-26 (MLB 2026-09-27).

## 4. Method

**Walk-forward rule.** Every shift, floor or calibrator applied on a slate uses only legs from strictly earlier dates of the same panel. The first five dates of each panel are fit-only. Test sets at mid 0.90+: 7,449 legs on 17 dates (tracker), 11,768 on 44 (period), 6,020 on 179 (MLB), 1,673 on 12 (placed).

**Adaptive shift arms.** Each arm adds a shift to the mid and clips to [0.50, 0.995]. The shift is the earlier hit-minus-mid sum divided by (leg count + 200), over four windows: all earlier dates ("expanding"), all earlier dates with weight 0.7 per date of age ("decayed"), the last three dates, and the last date. Class and category versions keep separate sums. No constant was tuned.

**Online floor.** The adaptive-conformal recipe moves a threshold after each observation in proportion to the error. Applied to the price floor: start at 90c; after each slate, take the legs within 3c above the floor and move the floor by 0.2c for every point their miss rate is above or below 10% (no move under 10 such legs; bounds 85c and 97c).

**Leg-level certificate.** For each 2c price window `[c, c+2)`, take the earlier legs in that window and compute a one-sided 90% lower bound on their hit rate, clustered by date. Walk down from 97c in 1c steps. Skip a window with under 50 earlier legs or under three dates. Stop at the first window whose bound is below the target. The floor is the lowest window that passed. CLA-186's gate is the same walk on cumulative sets (price at or above `c`). The per-category version uses 30 legs as the minimum and falls back to the pooled floor when a category has no evidenced window.

**Venn-Abers.** CLA-186's implementation, unchanged, on half-cent bins.

**Equal-count comparison.** A rule that is a function of the mid alone cannot re-rank legs. For any rule that can re-rank, I compare its hits with the same number of legs per date taken by highest mid, ties shared.

**Scores.** Hit rate, hit minus mid, Brier score (mean squared error of the probability; lower is better). Brier differences are paired by leg and summed by date; z is the mean divided by the date-clustered standard error. Positive differences mean worse than the mid.

## 5. Baseline bucket tables

### 5.1 By price band (all dates in each panel)

Percent. "Gap" is hit minus mean mid (minus mean ask for placed legs); z is date-clustered.

| Panel | Band | Legs | Hit | Mean mid | Mean ask | Gap | z | Brier of mid |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Tracker | 80–85c | 4,422 | 82.36 | 82.45 | 83.35 | −0.09 | −0.15 | 0.1452 |
| | 85–90c | 5,783 | 87.72 | 87.40 | 88.37 | +0.32 | 0.77 | 0.1075 |
| | 90–93c | 3,979 | 91.68 | 91.31 | 92.36 | +0.37 | 0.81 | 0.0763 |
| | 93–95c | 2,174 | 93.47 | 93.76 | 94.85 | −0.30 | −0.57 | 0.0611 |
| | 95–97c | 1,990 | 96.43 | 95.78 | 97.01 | +0.65 | 1.20 | 0.0344 |
| | 97c+ | 1,540 | 97.92 | 97.51 | 98.61 | +0.41 | 0.95 | 0.0204 |
| Period | 80–85c | 6,831 | 82.40 | 82.47 | 83.87 | −0.06 | −0.11 | 0.1449 |
| | 85–90c | 8,543 | 88.06 | 87.45 | 88.88 | +0.62 | 1.31 | 0.1051 |
| | 90–93c | 6,218 | 90.75 | 91.28 | 92.75 | −0.53 | −1.23 | 0.0839 |
| | 93–95c | 3,568 | 93.67 | 93.73 | 95.22 | −0.06 | −0.16 | 0.0593 |
| | 95–97c | 2,582 | 94.85 | 95.61 | 96.96 | −0.77 | −1.52 | 0.0489 |
| | 97c+ | 177 | 97.74 | 97.15 | 98.46 | +0.59 | 0.57 | 0.0221 |
| MLB | 80–85c | 2,932 | 81.65 | 82.44 | 83.35 | −0.79 | −1.20 | 0.1498 |
| | 85–90c | 3,566 | 87.27 | 87.47 | 88.37 | −0.21 | −0.38 | 0.1109 |
| | 90–93c | 2,767 | 91.04 | 91.38 | 92.36 | −0.34 | −0.64 | 0.0815 |
| | 93–95c | 1,998 | 93.44 | 93.86 | 94.86 | −0.41 | −0.76 | 0.0613 |
| | 95–97c | 1,106 | 94.94 | 95.70 | 96.82 | −0.76 | −1.22 | 0.0481 |
| | 97c+ | 174 | 97.13 | 97.32 | 98.51 | −0.20 | −0.16 | 0.0280 |
| Placed (ask) | 80–85c | 568 | 80.99 | | 82.31 | −1.32 | −0.99 | 0.1535 |
| | 85–90c | 1,329 | 87.74 | | 87.25 | +0.49 | 0.54 | 0.1072 |
| | 90–93c | 1,061 | 90.76 | | 91.04 | −0.28 | −0.35 | 0.0839 |
| | 93–95c | 662 | 91.54 | | 93.52 | −1.98 | −2.42 | 0.0777 |
| | 95–97c | 142 | 94.37 | | 95.39 | −1.03 | −0.65 | 0.0531 |
| | 97c+ | 170 | 98.82 | | 98.04 | +0.79 | 1.24 | 0.0115 |

No band on the three mid-priced panels is more than 1.6 standard errors from its mid. The mid is calibrated on universes it was never checked on under this heading (period markets, MLB ladders). Placed legs at 93–95c ask run 2 points under their ask, which is the known `*PROT` and standard-YES shortfall (section 6.8).

### 5.2 By leg category at mid 0.90+ (all dates)

| Panel | Category | Band | Legs | Dates | Hit | Mean mid | Mean ask | Gap | z |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| Placed | `*PROT` YES floor | 90–93c | 148 | 6 | 85.14 | | 91.07 | −5.94 | −6.09 |
| | | 93–96c | 115 | 5 | 86.96 | | 93.83 | −6.87 | −3.60 |
| | | 96c+ | 83 | 4 | 100.00 | | 97.54 | +2.46 | |
| Placed | Standard YES floor | 90–93c | 250 | 12 | 89.60 | | 91.00 | −1.40 | −0.58 |
| | | 93–96c | 150 | 13 | 88.67 | | 93.73 | −5.06 | −2.11 |
| Tracker | YES floor (NBA) | 90–93c | 565 | 18 | 90.97 | 91.22 | 91.98 | −0.25 | −0.24 |
| | | 93–96c | 287 | 18 | 93.38 | 94.00 | 94.79 | −0.62 | −0.44 |
| | | 96c+ | 62 | 18 | 98.39 | 96.64 | 97.65 | +1.75 | 1.02 |
| MLB | Strikeout floor | 90–93c | 1,091 | 172 | 92.94 | 91.37 | 92.46 | +1.57 | 2.11 |
| | | 93–96c | 442 | 140 | 92.99 | 93.85 | 95.22 | −0.86 | −0.73 |
| Tracker | NO ceiling | 90–93c | 1,565 | 19 | 92.52 | 91.36 | 92.21 | +1.16 | 1.98 |
| | | 93–96c | 1,177 | 19 | 94.31 | 94.22 | 95.15 | +0.09 | 0.12 |
| | | 96c+ | 505 | 18 | 96.24 | 96.66 | 97.66 | −0.42 | −0.56 |
| Placed | NO ceiling | 90–93c | 599 | 14 | 92.82 | | 91.03 | +1.79 | 1.66 |
| | | 93–96c | 434 | 14 | 94.01 | | 93.62 | +0.39 | 0.57 |
| MLB | Strikeout ceiling | 90–93c | 1,676 | 184 | 89.80 | 91.39 | 92.30 | −1.59 | −2.10 |
| | | 93–96c | 2,224 | 184 | 93.93 | 94.29 | 95.26 | −0.36 | −0.78 |
| | | 96c+ | 602 | 162 | 95.68 | 96.58 | 97.74 | −0.90 | −1.08 |
| Tracker | Tail total or spread | 90–93c | 1,823 | 19 | 91.17 | 91.28 | 92.60 | −0.12 | −0.14 |
| | | 93–96c | 1,645 | 19 | 94.29 | 94.26 | 95.57 | +0.02 | 0.03 |
| | | 96c+ | 1,907 | 19 | 97.75 | 97.08 | 98.33 | +0.67 | 1.65 |
| Period | Tail total or spread | 90–93c | 6,216 | 49 | 90.75 | 91.28 | 92.75 | −0.53 | −1.24 |
| | | 93–96c | 4,221 | 49 | 93.96 | 94.01 | 95.48 | −0.05 | −0.11 |
| | | 96c+ | 512 | 46 | 94.14 | 96.36 | 97.85 | −2.21 | −1.97 |
| Period | Period winner | 93–96c | 962 | 48 | 94.07 | 95.09 | 96.47 | −1.01 | −1.20 |
| | | 96c+ | 632 | 48 | 96.68 | 96.35 | 97.50 | +0.33 | 0.49 |

Thin cells not shown: tracker moneylines (147 legs across three bands; the 92 at 96c+ all hit), placed NO ceilings at 96c+ (35 legs, 94.3%), the one-date placed line cells, and four cells under 30 legs (program P2 in the scripts README prints all of them). This table is descriptive: 36 cells were looked at and about two should reach |z| 2 by chance. Section 6.8 says what I read into it.

## 6. Results

### 6.1 Adaptive recalibration and error persistence

Brier difference against the raw mid, ×10⁻⁵, with z in brackets. Positive is worse than the mid.

| Panel and group | Test legs | Dates | Brier of mid | Expanding | Decayed | Last 3 dates | Last date | Per class, expanding | Per class, decayed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Tracker, all | 7,449 | 17 | 0.05385 | −0.4 (−0.72) | −0.3 (−0.28) | +0.7 (0.60) | +0.1 (0.04) | +5.9 (1.19) | +4.8 (0.71) |
| Period, all | 11,768 | 44 | 0.06908 | +1.0 (0.16) | −4.2 (−0.67) | −0.9 (−0.12) | +2.6 (0.23) | +3.4 (0.37) | −7.5 (−1.13) |
| MLB, all | 6,020 | 179 | 0.06727 | +2.9 (1.26) | +10.0 (2.28) | +18.4 (2.93) | +9.0 (2.05) | −0.5 (−0.10) | +7.0 (1.71) |
| Placed, all | 1,673 | 12 | 0.07266 | +0.4 (0.07) | +5.0 (0.96) | +9.1 (1.03) | +2.6 (0.55) | −2.2 (−0.12) | +3.0 (0.22) |
| Tracker YES floors | 791 | 13 | 0.07309 | +0.3 (0.13) | +1.1 (0.25) | +5.5 (0.88) | −3.0 (−0.44) | +5.7 (1.78) | +8.1 (1.02) |
| Tracker NO ceilings | 2,628 | 14 | 0.05651 | −3.9 (−1.96) | −7.3 (−1.75) | −6.2 (−1.24) | −3.2 (−0.72) | +3.4 (0.72) | −0.4 (−0.06) |
| Tracker tails | 3,909 | 14 | 0.04910 | +1.6 (0.98) | +4.0 (1.10) | +4.6 (0.96) | +2.8 (0.91) | +7.8 (0.99) | +7.8 (0.68) |
| Period tails | 10,266 | 44 | 0.07236 | +1.0 (0.14) | −4.5 (−0.58) | −3.1 (−0.32) | +4.4 (0.31) | +3.1 (0.29) | −8.6 (−1.06) |
| MLB floors | 1,537 | 168 | 0.06540 | +4.2 (1.10) | +13.0 (1.52) | +19.5 (1.65) | +5.6 (0.65) | +0.7 (0.06) | +1.8 (0.31) |
| MLB ceilings | 4,483 | 179 | 0.06791 | +2.4 (0.86) | +9.0 (1.69) | +18.0 (2.30) | +10.1 (1.90) | −0.9 (−0.16) | +8.8 (1.67) |
| Placed `*PROT` YES | 345 | 5 | 0.09561 | −43.6 (−1.85) | −32.7 (−1.77) | −12.5 (−0.46) | −17.3 (−1.77) | −61.2 (−1.46) | −49.4 (−1.55) |
| Placed NO ceilings | 879 | 10 | 0.06633 | +18.3 (1.43) | +20.2 (1.62) | +16.8 (1.41) | +7.3 (1.17) | +6.3 (0.48) | +8.5 (0.87) |

Per-category arms for the tracker and period panels, and the period-winner and placed standard-YES rows, are in the scripts output; none reaches |z| 1.4.

- On the panel with the most dates (MLB, 179), reacting to recent slates makes the probability significantly worse: +18.4 for the three-date window (z 2.93).
- The one cell near significance in the method's favour is tracker NO ceilings under the pooled expanding shift (z −1.96). The same legs under their own class shift are worse than the mid (+3.4).
- The only group where every window helps is placed `*PROT` YES. That is the known protected-floor shortfall below 96c, a fixed level error first measured in CLA-178 and CLA-276, visible here on five test dates. A fixed rule already covers it. It also serves as a positive control: where a lasting level error exists, these arms do pick it up, so the flat results elsewhere are not a blind test.

**Why the adaptive arms fail: the daily error does not persist.**

| Panel | Dates with 20+ legs at 0.90+ | SD of daily hit-minus-mid | Lag-1 autocorrelation | z | Date design effect | Game design effect |
|---|---:|---:|---:|---:|---:|---:|
| Tracker | 21 | 1.32 pts | +0.04 | 0.16 | 0.84 | 1.45 |
| Period | 48 | 3.17 pts | +0.10 | 0.67 | 2.20 | 2.01 |
| MLB | 154 | 4.44 pts | −0.14 | −1.77 | 1.18 | 1.25 |
| Placed | 12 | 2.08 pts | −0.42 | −1.47 | 1.05 | 1.48 |

The design effect is the variance of the summed leg errors divided by the variance independent legs would give. Values of 1.2 to 2.2 at the game level say legs inside one game move together (nested rungs and strikes). The date-level values say little is shared across games. A good or bad slate is mostly within-game dependence plus chance, and it tells nothing about the next slate.

### 6.2 Online adaptive floor

| Panel | Floor path (min, mean, max) | Legs selected | Hit | Fixed floor of the same size | Difference |
|---|---|---:|---:|---:|---:|
| Tracker | 86.5, 87.8, 88.8 | 9,403 | 93.23 | 93.21 | +0.02 |
| Period | 86.0, 89.1, 93.2 | 13,442 | 92.08 | 92.14 | −0.06 |
| Placed | 87.7, 89.4, 90.8 | 1,748 | 91.99 | 92.03 | −0.04 |
| MLB | 85.0, 94.1, 97.0 | 2,017 | 92.61 | 94.75 | −2.14 |

On MLB slates (about 34 legs a day at 0.90+) the floor chased noise across its whole 85–97c range and picked low-priced legs on the wrong days. On the larger panels it settled near a constant and matched a fixed floor.

Fixed-floor reference on the same test dates (legs, hit rate):

| Floor | Tracker | Period | MLB | Placed (ask) |
|---|---|---|---|---|
| 88c | 9,320, 93.26 | 15,356, 91.68 | 7,531, 91.98 | 2,170, 91.57 |
| 90c | 7,449, 94.23 | 11,768, 92.50 | 6,020, 92.71 | 1,673, 92.05 |
| 92c | 5,445, 95.24 | 7,871, 93.44 | 4,197, 93.73 | 1,109, 92.52 |
| 93c | 4,431, 95.78 | 5,939, 94.12 | 3,265, 94.15 | 791, 93.30 |
| 95c | 2,770, 97.22 | 2,565, 95.05 | 1,273, 95.29 | 272, 97.43 |

### 6.3 Leg-level certificate

Target 0.90, walk-forward, test dates only.

| Panel | Rule | Floor (min, median, max) | Legs | Hit | Mean mid | Dates at 90%+ |
|---|---|---|---:|---:|---:|---:|
| Tracker | Plain 90c floor | | 7,449 | 94.23 | 93.82 | 17 of 17 |
| | Leg-level certificate | 89, 92, 92 | 6,528 | 94.52 | 94.21 | 17 of 17 |
| | Legs within 2c of the certified floor | | 1,869 | 91.76 | 91.63 | 15 of 17 |
| | Set-level gate (CLA-186) | 82, 83, 86 | 13,535 | 90.57 | 90.46 | 14 of 17 |
| | Legs the set gate adds below 90c | | 6,086 | 86.10 | 86.34 | 2 of 16 |
| Period | Plain 90c floor | | 11,768 | 92.50 | 92.95 | 37 of 44 |
| | Leg-level certificate | 91, 92, 92 | 8,555 | 93.34 | 93.80 | 42 of 44 |
| | Legs within 2c of the certified floor | | 3,798 | 91.89 | 92.41 | 33 of 44 |
| | Set-level gate | 84, 87, 88 | 17,986 | 91.13 | 91.20 | 30 of 44 |
| | Legs the set gate adds below 90c | | 6,218 | 88.55 | 87.89 | 17 of 44 |
| MLB | Plain 90c floor | | 6,020 | 92.71 | 93.16 | 133 of 179 |
| | Leg-level certificate | 91, 91, 94 (none on 19 dates) | 4,667 | 93.38 | 93.65 | 124 of 160 |
| | Legs within 2c of the certified floor | | 1,829 | 91.91 | 92.02 | 108 of 160 |
| | Set-level gate | 83, 84, 95 (none on 20) | 9,510 | 90.12 | 90.59 | 92 of 159 |
| | Legs the set gate adds below 90c | | 3,925 | 86.47 | 86.98 | 52 of 158 |
| Placed (ask) | Plain 90c floor | | 1,673 | 92.05 | 92.77 | 10 of 12 |
| | Leg-level certificate | 93, 93, 94 | 788 | 93.27 | 94.71 | 9 of 12 |
| | Legs within 2c of the certified floor | | 516 | 91.09 | 93.49 | 7 of 12 |
| | Set-level gate | 87, 89, 93 | 1,894 | 91.71 | 91.97 | 9 of 12 |
| | Legs the set gate adds below 90c | | 421 | 90.02 | 88.18 | 4 of 7 |

- **The leg-level certificate fixes CLA-186's fault.** The weakest legs it admits hit 91.1–91.9% on all four panels, where the set gate's added legs hit 86.1–88.6% on the three mid-priced panels.
- **It is still only a cut.** Pooled, it selects legs in mid order, so it cannot beat "same count by highest mid" (identical by construction). Its floor moved between 89c and 92c on tracker legs as dates were added, which is more noise than information.
- **The per-category version can re-rank, and it does not help:**

| Panel | Per-category certificate: legs | Hit | Same count by highest mid | Difference |
|---|---:|---:|---:|---:|
| Tracker | 5,929 | 94.91 | 94.87 | +0.04 (2 legs) |
| Period | 7,131 | 93.49 | 93.55 | −0.06 (−4 legs) |
| MLB | 4,319 | 93.38 | 93.29 | +0.09 (+4 legs) |
| Placed | 832 | 92.67 | 92.60 | +0.07 (+1 leg) |

**What mid buys what lower bound** (all unsealed dates; window is the 2c range starting at the price shown; lower bound is one-sided 90%, date-clustered):

| Window | Tracker: legs, hit, bound | Period | MLB | Placed (ask) |
|---|---|---|---|---|
| 97c+ | 1,540, 97.92, 97.35 | 177, 97.74, 96.42 | 174, 97.13, 95.57 | 117, 98.29, 97.06 |
| 96–98c | 2,122, 97.41, 96.92 | 1,139, 95.52, 94.74 | 591, 95.77, 94.70 | 103, 96.12, 94.49 |
| 95–97c | 1,990, 96.43, 95.73 | 2,582, 94.85, 94.20 | 1,106, 94.94, 94.13 | 142, 94.37, 92.32 |
| 94–96c | 2,007, 94.52, 93.89 | 3,245, 94.30, 93.81 | 1,734, 94.06, 93.39 | 429, 93.24, 92.11 |
| 93–95c | 2,174, 93.47, 92.80 | 3,568, 93.67, 93.15 | 1,998, 93.44, 92.75 | 662, 91.54, 90.49 |
| 92–94c | 2,457, 93.04, 92.56 | 4,000, 92.45, 91.92 | 1,868, 92.77, 92.02 | 706, 89.80, 88.31 |
| 91–93c | 2,678, 91.67, 90.97 | 4,117, 91.26, 90.61 | 1,940, 91.96, 91.18 | 721, 91.12, 89.37 |
| 90–92c | 2,653, 91.26, 90.59 | 4,156, 90.38, 89.71 | 1,831, 90.39, 89.52 | 674, 91.25, 90.38 |
| 89–91c | 2,568, 90.65, 90.09 | 4,037, 89.79, 89.14 | 1,564, 89.26, 88.27 | 676, 90.24, 88.90 |
| 88–90c | 2,433, 89.31, 88.68 | 3,846, 89.11, 88.24 | 1,521, 88.89, 87.86 | 640, 89.53, 87.64 |

Frozen floors from this table, for the next slate: 90% target 89c (tracker), 91c (period), 91c (MLB), 93c ask (placed); 95% target 95c (tracker), 97c (the other three). Frozen per-category floors at the 90% target: tracker YES floors 92c, NO ceilings 89c, tails 91c, moneylines 96c; period tails 91c, period winners 94c; MLB floors 89c, ceilings 92c; placed `*PROT` YES 96c.

At a 0.95 target, walk-forward: the tracker floor was 95–96c (2,616 legs, hit 97.17%; legs at the floor hit 96.53%). The other three panels certified only 97c and only on some dates (period 111 legs, MLB 20, placed 42), all at 97%+. A leg that is 95% with a margin is scarce outside tracker-universe tails at 95c+.

### 6.4 Venn-Abers on the new universes

| Panel | Test legs | Hit | Mean mid | Mean Venn-Abers | Brier mid | Brier Venn-Abers | Difference ×10⁻⁵ | z |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Tracker (rebuilt) | 7,449 | 94.23 | 93.82 | 93.75 | 0.05385 | 0.05389 | +4.0 | 0.69 |
| Period | 11,768 | 92.50 | 92.95 | 92.11 | 0.06908 | 0.06918 | +9.7 | 1.41 |
| MLB | 6,020 | 92.71 | 93.16 | 92.71 | 0.06727 | 0.06744 | +16.9 | 1.67 |
| Placed (on the ask) | 1,673 | 92.05 | 92.77 | 91.59 | 0.07266 | 0.07284 | +17.8 | 0.97 |

By category the difference ranges from −36.0 (placed `*PROT` YES, z −0.93, 345 legs on 5 dates) to +32.5 (placed NO ceilings, z 1.35). The calibrator corrects the mean on MLB exactly (92.71 against a 92.71% hit rate) and still loses on Brier, because it adds day-to-day noise to every leg. Selecting on its lower bound (0.90+) is identical to the same count by mid on every panel.

The tracker row repeats CLA-186's result on a rebuilt panel with a different quote time (+4.0 here, +6 there).

### 6.5 Best 16 and best 8 per slate

One leg per game (per pitcher start for MLB), highest score first, test dates only. This is the Kalshi stand-in for a 16-leg slip; real Dabble legs are in 6.7.

| Panel | Slates (with 16+ games) | Legs | By mid | By mid + class decayed shift | By mid + class expanding shift | By mid + category decayed shift |
|---|---|---:|---:|---:|---:|---:|
| Tracker, top 16 | 17 (14) | 243 | 237 | 238 | 237 | 238 |
| Period, top 16 | 44 (17) | 571 | 526 | 531 | 528 | 526 |
| MLB, top 16 | 179 (138) | 2,662 | 2,508 | 2,502 | 2,502 | 2,502 |
| Placed, top 16 | 12 (4) | 124 | 117 | 118 | 118 | 118 |
| **All, top 16** | 252 | 3,600 | **3,388** | 3,389 | 3,385 | 3,384 |
| Tracker, top 8 | 17 | 129 | 126 | 127 | 125 | 126 |
| Period, top 8 | 44 | 335 | 316 | 319 | 318 | 316 |
| MLB, top 8 | 179 | 1,409 | 1,329 | 1,331 | 1,334 | 1,331 |
| Placed, top 8 | 12 | 79 | 77 | 76 | 76 | 76 |

Perfect 16-leg slates by mid: 8 of 14 (tracker), 5 of 17 (period), 51 of 138 (MLB), 1 of 4 (placed). No adjusted score changes these by more than three slates either way (tracker 8 to 9, period 6 to 7, MLB 48 to 50, placed 2). Sixteen tracker legs by highest mid hit 97.5% per leg; sixteen period legs 92.1%; sixteen MLB legs 94.2%.

### 6.6 Kelly with a calibrated ticket probability

CLA-186 said to re-open Kelly only once a ticket-level probability matched realized wins on 300 or more tickets, within 20%. CLA-938 built that: 3,268 scored synthetic tickets (round-robin deals of de-duplicated 90%+ tracker units, 4 to 16 legs, Dec 8–26). The product of mids predicts 2,178 clean tickets and 2,165 came in clean (0.6% apart). The product of asks predicts 2,333.

With that input, for fill credit `keep` (paid multiple divided by posted multiple) and posted multiple `1 / product of asks`:

`Kelly fraction > 0  only if  keep × product(mid_i / ask_i) > 1`

Every mid is below its ask and `keep` is at most 1, so the left side is always under 1. Kelly stakes nothing on any ticket built from legs that are calibrated to the mid.

| Legs | Tickets | Clean rate | Product of mids | Product of asks | Return per $1 at full credit | Return at measured credit (0.89) | Kelly-positive tickets | Break-even edge per leg, full credit | Break-even edge, measured credit |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 4 | 1,600 | 79.19 | 79.32 | 82.58 | −4.1% | −14.6% | 0 | 0.94c | 3.72c |
| 8 | 785 | 62.55 | 63.28 | 68.59 | −8.8% | −18.8% | 0 | 0.94c | 2.32c |
| 12 | 508 | 51.57 | 50.94 | 57.49 | −9.8% | −19.7% | 0 | 0.94c | 1.85c |
| 16 | 375 | 38.67 | 41.05 | 48.22 | −19.1% | −28.0% | 0 | 0.93c | 1.62c |

- "Break-even edge per leg" is how far above its mid every leg must truly hit for the ticket to break even, stated in cents at a 93c leg. At full credit it is the half-spread (the leg must beat its ask). At the 0.89 credit CLA-941 measured on unseen fills under 25x, it is 1.6–3.7c.
- No cell with 100 or more legs in section 5 beats its mid by more than 1.6 points, and the two that reach 1.6 and 1.2 (MLB floors and tracker NO ceilings at 90–93c) have z of 2.1 and 2.0 among 36 cells looked at.
- These tickets are short (median posted multiple 1.2x to 2.1x). CLA-941's credit falls to 0.65 at 25–300x and 0.42 at 300–2,000x, which raises the required edge.
- The synthetic universes overlap, so the 3,268 tickets are not independent; the zero count does not depend on that.

So Kelly is not a sizing tool here. It restates one condition: stake only when every leg beats its ask by the fill haircut. Stakes stay flat dollar amounts under the existing contract-sizing rule.

**Multiplier efficiency by band.** The same arithmetic gives the share of fair value a ticket keeps at full credit when it reaches posted multiple X using legs from one band: `X ^ (−t)`, with `t = (ln ask − ln mid) / (−ln ask)`. Tracker means:

| Band | t | Kept at 10x | Kept at 50x |
|---|---:|---:|---:|
| 80–85c | 0.060 | 87% | 79% |
| 85–90c | 0.089 | 81% | 71% |
| 90–93c | 0.144 | 72% | 57% |
| 93–95c | 0.219 | 60% | 43% |
| 95–97c | 0.420 | 38% | 19% |
| 97c+ | 0.801 | 16% | 4% |

A half-spread of about 1c costs eight times more per unit of multiplier at 97c+ than at 85–90c. This matches CLA-374's waste table (98c+ about 0.9) on a rebuilt panel. It is the price of a higher certificate floor: safer legs, worse multiplier. The brief ranks hit probability first, so this is context, not a reason to lower any floor.

### 6.7 Dabble legs

396 graded NHL Dabble legs carry a model probability (33 dates). Test set from the ninth date: 307 legs on 16 dates, hit 64.5%, mean model 65.4%.

| Probability | Brier | Difference ×10⁻⁵ | z |
|---|---:|---:|---:|
| Raw model | 0.22833 | | |
| Model + walk-forward shift | 0.23198 | +365 | 1.03 |
| Walk-forward slope shrink toward the base rate | 0.23229 | +396 | 0.71 |
| Walk-forward cap (chosen 0.65 on 258 legs, 0.60 on 49) | 0.22984 | +151 | 0.31 |
| Base rate only | 0.23271 | +438 | 0.77 |

None beats the raw model. The fitted slope on earlier legs was 0 to 0.25, so on past data the model barely separated legs; it did slightly better than the base rate on the test dates, inside noise.

Top 16 by model on the seven dates with 16 or more graded legs: 69 hits of 112 (61.6%). The raw model expected 78.0, the shrunk model 71.5, the capped model 70.4. Top 8 on 13 dates: 70 of 104 (67.3%); expected 74.4 raw, 65.0 shrunk, 65.5 capped. A cap cannot re-rank, so it picks the same legs, but it tells the truth about how many will hit. Seven slates is a small sample and the legs are NHL only.

### 6.8 Protected floors, NO ceilings, tail boosters

Read from table 5.2.

- **Protected star floors.** Placed `*PROT` YES legs under 96c ask: 263 legs, 85.9% hit against a 92.3c mean ask. At 96c+: 83 legs on four dates, all hit. The frozen per-category certificate lands on 96c for this class by itself. That is the fourth independent route to the same number (CLA-178, CLA-276, CLA-808 and this one), on a few dates each time. Tracker-universe NBA YES floors, which include legs we did not place, are calibrated to the mid in every band. The shortfall belongs to the legs we chose, not to YES floors as a class (CLA-792 found the same split).
- **NO ceilings.** Tracker NO props at 90–93c hit 1.2 points over the mid (z 1.98) and placed NO props 1.8 over their ask (z 1.66). MLB strikeout ceilings at 90–93c hit 1.6 points under the mid (z −2.10). The signs disagree across sports, no cell clears z 2.1, and the walk-forward arms that would exploit them fail (6.1). The standing rule against player NO ceiling traps stands; nothing here argues for or against it.
- **MLB ladders.** Floors at 90–93c ran +1.6 and ceilings −1.6: pitchers struck out a little more than the low-90s mid implied at both ends in 2026. Two cells at z 2.1 out of 36. Not actionable out of season; noted for the MLB specialist.
- **Tail-total and spread boosters.** Tracker tails (NCAAB spreads and totals) are calibrated in every band, and at 96c+ hit 97.75% on 1,907 legs. Period-market tails at 96c+ hit 94.1% against a 96.4c mid (512 legs, z −1.97). One cell in 36, so I draw no rule from it, but period-market tails should not be assumed to carry the tracker tails' 96c+ record. CLA-939 owns that panel and its shadow rows.

## 7. Why the second-generation tools add nothing

1. **There is no drift to adapt to.** Daily error is uncorrelated from one slate to the next on 12 to 154 dates. Adaptive calibration and adaptive floors turn chance into shifts.
2. **A per-leg guarantee is a price cut.** Once the certificate is made leg-level, it says "take legs above about 91c", which the mid already says.
3. **Per-category floors re-rank on noise.** Within ±0.09 points of equal count on four panels, the same result as CLA-186's per-class gate (−1.2 points) and the pass-4 siblings' class offsets.
4. **Kelly is arithmetic.** With a calibrated ticket probability the stake is zero unless legs beat their asks, and none do.
5. **The one persistent error is already a rule.** Placed `*PROT` YES legs under 96c. Every adaptive arm found it; a fixed 96c floor handles it without the machinery.

## 8. Specification

Nothing is proposed for production. Three audit-only shadow fields are defined so the results above can be checked forward at no cost.

### 8.1 Feature definitions

| Field | Definition |
|---|---|
| `source` | `trk` (tracker quote at tip − 30 min), `per` (period market), `mlb` (strikeout ladder), `plc` (placed leg, ask only) |
| `mid_c` | Own-side mid in whole cents, `floor(mid × 100)`; the ask for placed legs |
| `win_n`, `win_hit` | Settled legs and hit rate in the 2c window `[mid_c, mid_c + 2)` on strictly earlier dates of the same source, quote width 5c or less |
| `win_lb90` | `win_hit − 1.2816 × date-clustered SE`; null under 50 legs or three dates |
| `cert90_floor_c`, `cert95_floor_c` | Lowest window that passed the top-down walk from 97c at target 0.90 and 0.95 |
| `cert_reason` | `ok`, `first_window_failed`, or `no_evidence` |
| `below_cert90` (S952-1) | Mid 0.90+ and `mid_c < cert90_floor_c` |
| `breakeven_leg_edge_c` (S952-2) | Per ticket: `93 × ((product of asks ÷ (product of mids × keep)) ^ (1 ÷ legs) − 1)`, with `keep` from the CLA-941 rung table (0.89 under 25x posted, 0.65 at 25–300x, 0.42 at 300–2,000x, 0.11 above) |
| `kelly_fraction` (S952-2) | `max(0, (P × M − 1) ÷ (M − 1))` with `P` = product of mids, `M` = keep ÷ product of asks. Expected to be 0 on every ticket; a positive value is a data error to investigate |
| `slip_expected_hits_raw`, `slip_expected_hits_capped` (S952-3) | Per Dabble slip of exactly 16 legs: sum of model probabilities, and the same with each NHL probability capped at 0.65 |

All inputs are legs settled before the slate date. Core six sports only.

### 8.2 Pseudocode

```
for each source S and slate date D:
    hist = settled legs of S with date < D, width <= 5c, mid >= 0.80
    for target in (0.90, 0.95):
        floor, reason = None, "no_evidence"
        for c in 97, 96, ..., 80:
            W = hist legs with c <= mid_c < c + 2
            if len(W) < 50 or dates(W) < 3: continue
            lb = hit_rate(W) - 1.2816 * clustered_se(W, by=date)
            if lb >= target: floor, reason = c, "ok"
            else:
                if floor is None: reason = "first_window_failed"
                break
    for each candidate leg L of S on D:
        write shadow row with below_cert90 = (L.mid >= 0.90 and L.mid_c < floor90)
for each built ticket T:
    keep = rung_keep(1 / prod(T.asks))
    edge = 93 * ((prod(T.asks) / (prod(T.mids) * keep)) ** (1 / len(T)) - 1)
    write breakeven_leg_edge_c = edge, kelly_fraction (expected 0)
for each 16-leg Dabble slip:
    write slip_expected_hits_raw and slip_expected_hits_capped
never change selection, stake, RFQ or any gate
```

The prototype is `CLA-952_scripts/cla952_cert_audit_shadow.py` (standard library only). **It has never been executed**; Python needs approval in this runner. Run `--selftest` first, then check it against the frozen floors in 6.3 (tracker 89 and 95, period 91 and 97, MLB 91 and 97, placed 93 and 97) using `CLA-952_scripts/u_all.jsonl` as history.

### 8.3 Shadow-output schema

One JSON object per leg (or per ticket, or per slip), appended to a research-side file such as `research/claude_architect/shadow/cla952_cert_audit_<date>.jsonl`:

```json
{
  "schema": "cla952.cert_audit.v1",
  "row_type": "leg",
  "asof_date": "2026-12-31",
  "source": "trk",
  "leg_id": "KXNBAREBPROT-26DEC31LALBOS-XXXXX8:yes",
  "category": "FLOOR",
  "mid": 0.915, "ask": 0.92, "width_c": 1, "mid_c": 91,
  "win_n": 2678, "win_hit": 0.9167, "win_lb90": 0.9097,
  "cert90_floor_c": 89, "cert95_floor_c": 95, "cert_reason": "ok",
  "below_cert90": false,
  "shadow_only": true,
  "y": null, "settled_ts": null
}
```

Ticket rows use `"row_type": "ticket"` with `ticket_id`, `n_legs`, `posted_multiple`, `keep`, `prod_ask`, `prod_mid`, `breakeven_leg_edge_c`, `kelly_fraction`. Slip rows use `"row_type": "dabble_slip"` with `slip_id`, `n_legs` (must be 16), `slip_expected_hits_raw`, `slip_expected_hits_capped`, `hits`. The leg id above shows the layout; the window values are the tracker row for 91–93c from section 6.3.

### 8.4 Promotion criteria

All three items are audit lines. None can become a veto, a selector or a stake rule under these criteria.

**S952-1 `below_cert90`** becomes a pre-bet audit warning only if, on dates after the holdout opens:
1. At least 20 new slate dates and 800 flagged legs.
2. Flagged legs hit under 90.0%, and under their mid by 1.5 points or more, date-clustered t of −3.0 or lower.
3. Unflagged legs in the next 2c above the floor hit within 1.0 point of their mid.
4. Dropping flagged legs beats the same count by highest mid by 0.5 points or more, paired by date, t of 3.0 or higher.
Stop logging if, after 20 dates, flagged legs are within 1.0 point of their mid. On current data they are (90.4–91.3% in the 90–92c windows), so I expect this to stop.

**S952-2 `breakeven_leg_edge_c`** is a description of each ticket, not a hypothesis; it needs no promotion. Add it to the pre-bet audit printout when Blaine approves. Any ticket with `kelly_fraction > 0` should be checked for a stale or crossed quote before placement.

**S952-3 capped Dabble expectation** replaces the raw expectation in slip reports only if, on 20 or more new slips of exactly 16 legs with 300 or more graded legs, the capped expectation is within 1.0 hit per slip of the realized mean and the raw expectation is not. Sports other than NHL need their own cap fitted the same way first.

If a certificate floor is ever used to pick a rung and the safer rung is at its exposure cap, the response is to switch to a different player, not to take the same player's tighter rung.

### 8.5 Registered forward test (sealed)

Frozen now, to be scored once Blaine opens results for games from 2026-12-27 onward. No Dec 27+ outcome has been read.

| Test | Frozen statement | Fails if |
|---|---|---|
| T1 | Tracker legs at tip − 30 min with mid in the 91–93c window hit between 89.0% and 94.5% (300 or more legs) | Hit outside the range |
| T2 | Period-market legs in the 91–93c window hit between 88.5% and 94.0% (300 or more legs) | Hit outside the range |
| T3 | Per-category certificate (frozen floors in 6.3) is within 0.5 points of the same count by highest mid on tracker legs | Gap of 0.5 or more either way |
| T4 | Decayed pooled shift, started from the Dec 26 state, does not beat the mid on Brier: paired z above −2.0 on tracker and period legs at 0.90+ | z of −2.0 or lower |
| T5 | No ticket built from pre-game legs with a two-sided quote has `kelly_fraction > 0` | Any such ticket |
| T6 | Daily hit-minus-mid error at 0.90+ has lag-1 autocorrelation between −0.45 and +0.45 over the first 12 or more new dates | Outside the range |

T1 to T3 failing would mean the certificate table has moved; T4 or T6 failing would be the first evidence of drift worth adapting to; T5 failing would mean a quote problem.

### 8.6 Rejected methods and the brief family

- **Adaptive calibration, adaptive floors, leg-level and set-level certificates, Venn-Abers:** no shadow run beyond S952-1. Re-open only if T4 or T6 fails, or if a score that is not a function of the Kalshi mid becomes available on the same legs.
- **Kelly:** closed. The re-open condition from CLA-186 was met and the answer is a stake of zero.
- **Family closure.** Four passes and seven briefs have now been spent on a heading that records an absence. I recommend the replenisher mark `disc:2026-12-24_discovery.md:not_found` closed and skip headings matching `status|not found|not done|verdict` (the same advice as CLA-186 §8.6). I did not open or edit the replenisher or the queue.

## 9. Multiple testing

| Family | Cells | Best for the method | Worst against | Verdict |
|---|---:|---|---|---|
| Adaptive shift arms | 112 (98 distinct) | z −1.96, tracker NO ceilings, expanding | z +2.93, MLB, last three dates | Reject |
| Per-category certificate against equal count | 4 | +0.09 points | −0.06 points | Reject as selector |
| Set-level gate replicate | 4 | none | −3.66 points (tracker) | Reject |
| Venn-Abers | 14 | z −0.93 (placed `*PROT`, 5 dates) | z +1.70 | Reject |
| Online floor | 4 | +0.02 points | −2.14 points (MLB) | Reject |
| Top 16 and top 8 | 24 | +5 legs of 571 (period) | −6 legs of 2,662 (MLB) | Reject |
| Kelly | 8 | 0 positive tickets | | Reject |
| Dabble recalibration | 4 | none | z +1.03 | Reject |
| Descriptive cells (no decision) | 56 | | | |

174 decision cells, 56 descriptive. Among the 112 distinct z-scored cells in the adaptive-shift and Venn-Abers families (98 + 14), five reach |z| 1.96 against 5.6 expected by chance, and only one of the five favours a method. The promotion bar is a forward date-clustered t of 3.0 or higher on unseen dates; nothing is within reach of it. Ledger: `CLA-952_scripts/multiple_testing_ledger.jsonl`.

## 10. Limits

- **No library was run.** MAPIE and crepes are not installed, web access is withheld and Python needs approval, so these are my `jq` implementations of the published ideas. The online floor is my adaptation of adaptive conformal inference to a price floor; its step size (0.2c per point) and 3c margin are single untuned choices. A smaller step converges to a fixed floor by construction.
- **Shift constants are single choices** (200 pseudo-legs, decay 0.7). The last-date and three-date windows bracket the aggressive end; I did not scan a grid, to keep the cell count honest.
- **Quote times differ by panel:** 30 minutes before tip (tracker), 2 hours or more (period), last pre-game quote (MLB), placement time (placed). Results are within-panel.
- **Placed legs have no mid** and are legs we selected; their certificate runs on the ask, and the placed panel is December only, 12 test dates.
- **The top-down walk can fail a category on a thin top window.** Placed NO props got no per-category certificate because 35 legs at 96c+ hit 94.3%, although the 90–93c window hit 92.8%. The per-category rule is therefore conservative for that class.
- **Synthetic tickets** are short, built from tracker units, and their universes overlap. Fill credit comes from CLA-941's real fills, which are longer and more same-game-heavy.
- **Dabble:** NHL only, 307 test legs, seven 16-leg slates; the test ranks graded legs and does not rebuild real slips.
- **NFL and NCAAF** have no priced panel on disk for this test; they are covered only by the 16 NCAAF and 509 NFL rows inside the placed panel.
- **The prototype is unexecuted.**
- **Sections 5.2 and 6.8 are descriptive.** No rule should be taken from a single cell there.

## 11. Files

| Path | Content |
|---|---|
| `research/claude_architect/reports/cla-952_walk_forward_validation_not_found.md` | This report |
| `research/claude_architect/reports/CLA-952_scripts/README.md` | Every `jq` program, shared definitions, golden values, traps |
| `.../CLA-952_scripts/u_trk.jsonl`, `u_per.jsonl`, `u_mlb.jsonl`, `u_plc.jsonl`, `u_all.jsonl` | Unified leg panels (64,282 rows in all) |
| `.../CLA-952_scripts/wf_shift.jsonl` | 30,308 legs at 0.90+ with walk-forward shifts |
| `.../CLA-952_scripts/wf_cert.jsonl` | 56,909 test legs with certificate and gate floors |
| `.../CLA-952_scripts/wf_va.jsonl` | 26,910 test legs with Venn-Abers bounds |
| `.../CLA-952_scripts/multiple_testing_ledger.jsonl` | Families, cells, verdicts |
| `.../CLA-952_scripts/cla952_cert_audit_shadow.py` | Shadow prototype `cla952.cert_audit.v1`, never executed |
