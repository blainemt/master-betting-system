# CLA-965: Walk-forward validation, BUM (Baseball Umpire Metric), pass 4

Catalog item 1, r/Sabermetrics thread 1yja7zz (posted Dec 12 2026, u/Medium-Green-7282).
Run Dec 30 2026, about 7:28 to 7:50 AM PT, Claude Architect worker 3. Research only: no bets, no RFQs, no production code, no SQLite, no commits.

Earlier reports on this topic: CLA-199 (pass 1), CLA-289 (prototype), CLA-387 (leg rules), CLA-478 (post-mortem), CLA-570 (cross-sport), CLA-663 (live and sharp), CLA-710 (pass 2), CLA-736 (follow-through). The umpire called-strike twin is CLA-170 through CLA-936. This pass does not repeat them. It adds seven tests that none of them ran on BUM (section 2).

## 1. Verdict

**REJECT for promotion. This is another null for the BUM family on leg accuracy; no earlier pass found an effect that replicated.** BUM stays a logged field with weight 0. It should not gate, veto, select, re-rung, size or boost any leg, and it should not break ties.

What this pass found, on 28,034 Kalshi strikeout rungs from 4,423 starts (Mar 25 to Sep 27 2026), with BUM frozen from 2023–2025:

1. **No level effect.** The whole-ladder residual against the Kalshi mid moves −0.010 rungs per SD of BUM (SE 0.029, t −0.33; 4,020 starts, 80 qualified umpires). The sign flips between halves (+0.037, then −0.063). The 95% range caps the effect at 0.09 strikeouts per SD, which is under 0.8 points on a 90c floor.
2. **No walk-forward gain in any of 12 arms.** With the mid as offset and monthly expanding refits, the BUM term loses to the intercept-only fit in 12 of 12 arms and wins 1 or 2 of 5 test months in every arm.
3. **90c+ floors, NO ceilings and the right tail are flat across BUM thirds.** No third differs from the rest of its class by more than 1.1 SE (the widest gap is +3.3 points on 64 high-third 96c+ floors, SE 3.1). The worst-graded umpires (BUM z ≤ −1) show floors at 93.6% against a 91.6c mid, 2.1 points over (SE 1.6), which is not a signal at 266 legs.
4. **The dispersion idea is still reversed.** Using the exact variance of a nested ladder, low-BUM umpires have 98% of the expected strikeout variance and high-BUM umpires 106%. The mechanism predicts the opposite.
5. **Any BUM veto or sort lowers slate hit rate**, because the replacement legs sit at lower mids. Vetoing the low third costs a Dabble-style 16-leg strikeout slate 3.1 points per leg and cuts all-16-hit dates from 31 to 16 of 125. Vetoing the high third costs 2.2 points and cuts them from 24 to 17 of 120, so the loss is from thinning the pool, not from BUM.
6. **Makers do not react.** Pre-game quote width is 1.85c, 1.83c and 1.81c in the low, middle and high thirds.
7. **One new lead, shadow only.** Opposing starters' strikeout residuals are positively coupled under low-BUM umpires and negatively coupled under high-BUM umpires. The low-minus-high contrast is +0.49 rungs² (SE 0.21, t 2.38), about 0.14 in correlation, with the same size in both halves and a random-label placebo p of 0.011. It is the largest of about 230 statistics in this pass, so a result this size is expected by chance. It is registered as forward test S965-1 (section 8) and changes nothing now.

**Practical effect on tickets: none.** No placed Kalshi or Dabble leg has ever been an MLB strikeout (CLA-736), MLB is out of season until late March 2027, and no data newer than Sep 27 2026 exists for this topic.

## 2. What is new in this pass

| Test | Earlier passes | This pass |
|---|---|---|
| Whole-ladder (ladder-sum) residual on BUM | Not run for BUM (CLA-936 ran it for the called-strike rating) | Section 4.1 |
| Dispersion with exact nested-ladder variance, per start | CLA-663 used a leg-level calibration slope | Section 4.2 |
| Monthly expanding mid-offset walk-forward by class (90c+ floors, 96c+ floors, NO ceilings 90c+ and 95c+, right tail, all) | CLA-663 ran 5 folds on all legs, tercile recalibration and a directional offset | Section 4.3, 12 arms |
| Class × BUM third bucket tables with ask, mid, hit, Brier | CLA-289 and CLA-663 reported 85c+ cells only | Section 4.4 |
| Same-game coupling split by BUM | CLA-710 measured the pooled coupling only (r 0.043) | Section 4.5 |
| Slate-selection replay with BUM veto and sort (4, 8 and 16 legs) | CLA-710 tested a tie-break inside 1c buckets | Section 4.6 |
| Maker reaction (quote width by BUM) and BUM × called-strike interaction | CLA-663 tested steam only | Section 4.7 |

No new raw data could be added. The 2026 pitch files, the FBQ-822 prediction CSV and the umpire-joined game table left the box in the Dec 29–30 offload (CLA-933, CLA-935, CLA-936 notes; not re-verified here). The only BUM-joined file left is `CLA-663_scripts/l663.jsonl`, which this pass used.

## 3. Data and method

**Panel.** `research/claude_architect/reports/CLA-663_scripts/l663.jsonl`: 28,034 Kalshi KXMLBKS YES rungs, 4,423 starter-starts, 2,044 games with both starters listed, Mar 25 to Sep 27 2026. Each row has the pre-game bid, ask and mid, the outcome, the plate umpire, and the prior-only BUM fields. Every rung has a pre-game width of 5c or less (mean 1.8c).

**Features.**

| Name | Definition |
|---|---|
| `bz` | (shrunk BUM − 0.38545) / 11.7413. BUM is pooled 2023–2025, season-decayed, shrunk with k = 220 close calls (CLA-289). Positive = more accurate umpire. SD across starts 0.945 |
| third | From the prior table: low `bz ≤ −0.41` (28 umpires, 1,340 starts), mid (25, 1,336), high `bz ≥ +0.37` (27, 1,344). UQ = unqualified (148 starts). NA = no umpire row (255 starts) |
| `R` | Ladder-sum residual per start: Σ over listed rungs of (outcome − mid). SD 1.859 rungs |
| `VN` | Exact variance of `R` for a nested ladder: Σᵢ Σⱼ (min(pᵢ, pⱼ) − pᵢ pⱼ). Mean 3.372 |
| Classes | F90: YES ask ≥ 0.90. F96: YES ask ≥ 0.96. N90, N95: NO ask ≥ 0.90, 0.95, scored as NO. RT: YES mid ≤ 0.25. ALL |

**Timing.** BUM is frozen at Dec 31 2025, so no 2026 outcome enters it. The plate umpire has no posting clock in any file. Every test therefore assumes the umpire was known when the quote was taken, which favours BUM. A null under that assumption is conservative.

**Statistics.** Standard errors cluster by date. Halves split at Jul 1 2026. Walk-forward test months are May to September; each month is scored with coefficients fitted on all earlier months. Brier score is on the leg outcome.

**Field trap found.** `sz` in `l663.jsonl` is labelled SELL z but is the called-strike rating `z` (slope 1.001, t 496). SELL therefore cannot be tested separately on this panel; its ladder-sum slope (+0.009, SE 0.030) reproduces CLA-936's +0.008.

**Tools.** Inline `jq` only; `python3 -c` needed approval in this runner. Every pass ran locally in under three minutes on 28,034 rows, so nothing was sent to cloud compute.

## 4. Results

### 4.1 Ladder-sum residual on BUM (per start)

| Regression | Slope per SD | SE | t | Starts |
|---|---|---|---|---|
| `R` on `bz`, all qualified | −0.010 | 0.029 | −0.33 | 4,020 |
| First half | +0.037 | 0.039 | 0.96 | 2,132 |
| Second half | −0.063 | 0.044 | −1.44 | 1,888 |
| Floor rungs only (mid ≥ 0.75) | −0.011 | 0.008 | −1.44 | 4,020 |
| Tail rungs only (mid ≤ 0.25) | +0.008 | 0.012 | 0.69 | 4,020 |
| `R` on shrunk accuracy, per point | −0.006 | 0.046 | −0.13 | 4,020 |
| Market's expected rungs on `bz` | +0.018 | 0.018 | 1.00 | 4,020 |

Clustering the first row by umpire instead of date gives SE 0.023 (t −0.42), so the null does not depend on the clustering choice.

Monthly slopes: −0.010, +0.009, +0.126, −0.012, −0.139, +0.018, −0.079 (March to September). Three are positive and four negative; May and July are each about 2 SE in opposite directions.

| Group | Starts | Mean `R` | SE |
|---|---|---|---|
| Low third | 1,340 | +0.019 | 0.047 |
| Middle third | 1,336 | −0.017 | 0.050 |
| High third | 1,344 | +0.025 | 0.053 |
| `bz ≤ −1` | 606 | +0.106 | 0.071 |
| `bz ≤ −1.5` | 251 | +0.063 | 0.117 |
| `bz ≥ +1` | 804 | +0.017 | 0.071 |
| Unqualified | 148 | +0.125 | 0.155 |
| No umpire row | 255 | +0.080 | 0.104 |

**Bound.** The 95% range of the slope is −0.067 to +0.048 rungs per SD. The ladder covers about 75% of the distribution (CLA-936), so the effect is at most 0.09 strikeouts per SD. A 90c floor has at most 8.5% of its mass one strikeout below the rung, so the leg probability moves by under 0.8 points per SD. CLA-936's split-half estimate already put the value of a perfect persistent umpire index at 0.09 rungs per start or less; BUM cannot exceed that.

### 4.2 Dispersion (does a less accurate umpire widen outcomes?)

| Third | Starts | Realised `R²` | Expected `VN` | Ratio | Excess (SE) |
|---|---|---|---|---|---|
| Low | 1,340 | 3.258 | 3.314 | 0.983 | −0.056 (0.110) |
| Middle | 1,336 | 3.469 | 3.376 | 1.027 | +0.092 (0.118) |
| High | 1,344 | 3.604 | 3.398 | 1.061 | +0.206 (0.117) |
| All starts | 4,423 | 3.455 | 3.372 | 1.025 | |

Excess variance on the low-third dummy: −0.205 (SE 0.147, t −1.39); −0.168 in the first half and −0.245 in the second. On `bz`: +0.118 (SE 0.075, t 1.58). The sign is opposite to the hypothesis in both halves. This agrees with CLA-663's leg-level slope (1.027 in low-BUM games) and with the buckets below: the right tail hits +1.15 points over its mid under high-BUM umpires and +0.11 under low-BUM umpires. None of it reaches t 2.

### 4.3 Chronological walk-forward, mid as offset

Model per class: log-odds(hit) = log-odds(mid) + a + b·x, ridge 1 on both, refit each month on all earlier months. "Intercept-only" sets b = 0. Qualified umpires only. Brier × 1,000.

Arm A, x = `bz`:

| Class | Legs | Hit % | Mid % | Brier mid | Brier intercept-only | Brier + BUM | Gain vs intercept-only (SE) | t | Months won |
|---|---|---|---|---|---|---|---|---|---|
| F90 | 1,701 | 91.65 | 91.48 | 76.432 | 76.656 | 76.691 | −0.035 (0.076) | −0.46 | 2 of 5 |
| F96 | 154 | 94.16 | 94.52 | 54.808 | 55.325 | 55.485 | −0.161 (0.384) | −0.42 | 2 of 5 |
| N90 | 4,152 | 92.24 | 93.09 | 71.027 | 70.999 | 71.033 | −0.034 (0.046) | −0.74 | 1 of 5 |
| N95 | 1,898 | 94.20 | 95.13 | 54.535 | 54.499 | 54.509 | −0.010 (0.031) | −0.32 | 2 of 5 |
| RT | 8,060 | 12.51 | 12.04 | 106.131 | 106.169 | 106.268 | −0.099 (0.058) | −1.71 | 1 of 5 |
| ALL | 21,541 | 43.37 | 43.09 | 160.347 | 160.426 | 160.523 | −0.097 (0.061) | −1.60 | 1 of 5 |

Arm B, x = 1 for the low third:

| Class | Brier + low flag | Gain vs intercept-only (SE) | t | Gain vs mid | t | Months won |
|---|---|---|---|---|---|---|
| F90 | 76.665 | −0.009 (0.011) | −0.81 | −0.233 | −1.16 | 2 of 5 |
| F96 | 55.526 | −0.201 (0.300) | −0.67 | −0.718 | −0.84 | 2 of 5 |
| N90 | 71.057 | −0.058 (0.041) | −1.41 | −0.030 | −0.28 | 2 of 5 |
| N95 | 54.534 | −0.035 (0.040) | −0.88 | +0.001 | 0.01 | 1 of 5 |
| RT | 106.307 | −0.138 (0.053) | −2.62 | −0.176 | −1.92 | 1 of 5 |
| ALL | 160.521 | −0.095 (0.042) | −2.27 | −0.174 | −2.31 | 2 of 5 |

- The BUM term loses to intercept-only in 12 of 12 arms. Against the plain mid, 10 arms lose and the two N95 arms are flat (+0.027 at t 0.32, +0.001).
- The fitted F90 slope on `bz` is negative in four of five refits (−0.06 to −0.14 log-odds per SD), yet it gives no out-of-sample gain. An in-sample sign that does not pay forward is the usual shape of noise.
- The only thing that beats the mid is the class intercept on NO ceilings (70.999 against 71.027), which is the known −1.0 point class deficit from CLA-936 and has nothing to do with BUM.

### 4.4 Bucket tables: hit rate and calibration by class and BUM third

Residual = hit − mid, in points. SE clusters by date.

| Class | Group | Legs | Hit % | Mid % | Ask % | Residual (SE) | Brier | Expected Brier |
|---|---|---|---|---|---|---|---|---|
| F90 | All | 2,072 | 92.13 | 91.45 | 92.62 | +0.68 (0.61) | 0.0723 | 0.0779 |
| | Low | 619 | 92.25 | 91.54 | 92.71 | +0.71 (0.98) | 0.0713 | 0.0771 |
| | Middle | 643 | 91.91 | 91.42 | 92.58 | +0.49 (1.13) | 0.0748 | 0.0781 |
| | High | 631 | 91.44 | 91.41 | 92.63 | +0.03 (1.05) | 0.0777 | 0.0782 |
| | `bz ≤ −1` | 266 | 93.61 | 91.55 | 92.74 | +2.06 (1.56) | 0.0595 | 0.0770 |
| | `bz ≥ +1` | 367 | 91.28 | 91.30 | 92.48 | −0.01 (1.39) | 0.0794 | 0.0791 |
| F96 | All | 184 | 95.11 | 94.50 | 96.33 | +0.61 (1.47) | 0.0464 | 0.0519 |
| | Low | 58 | 94.83 | 94.57 | 96.33 | +0.26 (2.84) | 0.0489 | 0.0513 |
| | Middle | 50 | 92.00 | 94.41 | 96.22 | −2.41 (3.71) | 0.0738 | 0.0527 |
| | High | 64 | 96.88 | 94.54 | 96.41 | +2.34 (2.07) | 0.0309 | 0.0516 |
| F90–96 | All | 1,888 | 91.84 | 91.15 | 92.26 | +0.69 (0.66) | 0.0748 | 0.0804 |
| | Low | 561 | 91.98 | 91.23 | 92.34 | +0.75 (1.07) | 0.0737 | 0.0798 |
| | Middle | 593 | 91.91 | 91.17 | 92.27 | +0.73 (1.18) | 0.0749 | 0.0802 |
| | High | 567 | 90.83 | 91.06 | 92.20 | −0.23 (1.18) | 0.0830 | 0.0812 |
| F85–90 | All | 1,494 | 85.01 | 86.07 | 87.05 | −1.06 (1.00) | 0.1274 | 0.1197 |
| | Low | 440 | 85.45 | 86.00 | 86.97 | −0.55 (1.67) | 0.1235 | 0.1201 |
| | Middle | 433 | 83.37 | 86.12 | 87.13 | −2.75 (1.78) | 0.1388 | 0.1193 |
| | High | 475 | 85.05 | 86.03 | 87.02 | −0.98 (1.90) | 0.1279 | 0.1199 |
| N90 | All | 5,552 | 92.15 | 93.17 | 94.18 | −1.02 (0.43) | 0.0720 | 0.0631 |
| | Low | 1,621 | 92.66 | 93.18 | 94.21 | −0.52 (0.76) | 0.0676 | 0.0630 |
| | Middle | 1,683 | 92.34 | 93.15 | 94.18 | −0.82 (0.74) | 0.0705 | 0.0632 |
| | High | 1,729 | 91.96 | 93.18 | 94.17 | −1.22 (0.77) | 0.0733 | 0.0630 |
| N95 | All | 2,636 | 94.20 | 95.22 | 96.38 | −1.03 (0.49) | 0.0548 | 0.0454 |
| | Low | 774 | 94.70 | 95.19 | 96.38 | −0.49 (0.91) | 0.0504 | 0.0456 |
| | Middle | 808 | 94.31 | 95.23 | 96.40 | −0.92 (0.78) | 0.0537 | 0.0453 |
| | High | 829 | 94.21 | 95.22 | 96.35 | −1.01 (0.86) | 0.0545 | 0.0453 |
| RT | All | 10,563 | 12.58 | 11.92 | 12.84 | +0.66 (0.44) | 0.1067 | 0.1011 |
| | Low | 3,118 | 12.03 | 11.92 | 12.85 | +0.11 (0.81) | 0.1023 | 0.1011 |
| | Middle | 3,208 | 12.22 | 11.95 | 12.88 | +0.27 (0.79) | 0.1044 | 0.1013 |
| | High | 3,263 | 13.06 | 11.90 | 12.82 | +1.15 (0.80) | 0.1098 | 0.1009 |
| ALL | All | 28,034 | 42.67 | 42.40 | 43.28 | +0.27 (0.43) | 0.1613 | 0.1588 |

Slope of the residual on `bz` and the low-third-versus-rest gap, in points:

| Class | Slope per SD (SE) | t | First half | Second half | Low vs rest (SE) | t |
|---|---|---|---|---|---|---|
| F90 | −0.48 (0.62) | −0.77 | −0.59 | −0.41 | +0.45 (1.16) | 0.38 |
| F96 | +0.40 (1.77) | 0.23 | −1.60 | +3.85 | 0.00 (3.55) | 0.00 |
| F85–90 | −0.32 (1.00) | −0.32 | +0.52 | −1.03 | +1.28 (1.84) | 0.70 |
| N90 | −0.34 (0.48) | −0.70 | −0.47 | −0.20 | +0.50 (0.97) | 0.51 |
| N95 | −0.21 (0.51) | −0.40 | −0.19 | −0.24 | +0.48 (1.07) | 0.45 |
| RT | +0.33 (0.49) | 0.67 | +0.51 | +0.14 | −0.61 (1.02) | −0.59 |
| ALL | −0.16 (0.46) | −0.33 | +0.63 | −0.92 | +0.24 (0.91) | 0.26 |

Reading:

- **No cell clears t 2.** 90c+ floors hit 92.1% against a 92.6c ask in every third, within 0.8 points.
- **NO ceilings fail as a class, not by umpire.** They hit 1.0 point under the mid and 2.0 under the ask in all three thirds. The standing rule (no player NO ceiling traps) is unaffected.
- **Unassigned-umpire floors** (no umpire row): 121 legs at 95.9% against a 91.4c mid (+4.4, SE 1.8). This is CLA-355's missing-assignment lead on the same 2026 data, not a new observation.

### 4.5 Same-game coupling by BUM (new)

Per game with both starters listed, e = (R₁ − mean)(R₂ − mean). Its average is the covariance of the two starters' whole-ladder residuals.

| Group | Games | Covariance | SE | t | As correlation |
|---|---|---|---|---|---|
| All | 2,044 | −0.008 | 0.078 | −0.10 | 0.00 |
| Low third | 623 | +0.243 | 0.138 | 1.76 | +0.07 |
| Middle third | 623 | +0.002 | 0.138 | 0.01 | 0.00 |
| High third | 611 | −0.248 | 0.158 | −1.57 | −0.07 |
| Low minus high | 1,234 | +0.491 | 0.207 | 2.38 | 0.14 |
| Low minus high, first half | 650 | +0.493 | 0.220 | 2.24 | |
| Low minus high, second half | 584 | +0.499 | 0.358 | 1.39 | |

Robustness of the low-minus-high contrast (BUM is an umpire-level label, so the umpire is the right unit):

| Check | Result |
|---|---|
| SE clustered by umpire (28 low, 27 high) | 0.210, t 2.34 |
| Random-label placebo: 1,000 reassignments of the 80 umpires to thirds of the same sizes | Placebo SD 0.191; 6 of 1,000 at or above +0.491; 11 of 1,000 at or beyond ±0.491 (two-sided p 0.011) |
| Leave one umpire out | Contrast stays between +0.41 and +0.57 |
| Umpires with a positive covariance sum | 16 of 28 low, 10 of 25 middle, 12 of 27 high |

The monthly contrast is positive in 6 of 7 months (July is −0.37). The variance of the two-starter sum is the same in each third (6.92, 6.98, 6.79), so the split is between own variance and coupling, not in total game strikeouts.

Leg-level check: pairs of one leg from each starter.

| Pair type | Group | Pairs | Both hit % | Product of mids % | Both miss | Expected both miss (own miss rate) |
|---|---|---|---|---|---|---|
| NO ceilings, NO ask ≥ 0.90 | Low | 499 | 85.57 | 85.24 | 3 | 2.8 |
| | Middle | 503 | 83.10 | 84.80 | 1 | 3.7 |
| | High | 503 | 81.31 | 84.96 | 0 | 4.4 |
| Top listed rung, as NO | Low | 623 | 86.20 | 84.27 | 5 | 3.3 |
| | Middle | 623 | 84.59 | 84.97 | 3 | 3.9 |
| | High | 611 | 83.96 | 85.38 | 0 | 3.9 |
| YES floors, ask ≥ 0.90 | Low | 161 | 85.71 | 84.11 | 1 | 0.9 |
| | Middle | 172 | 83.14 | 83.74 | 2 | 1.4 |
| | High | 145 | 84.14 | 83.75 | 1 | 1.0 |
| YES floors, ask ≥ 0.80 | Low | 403 | 80.40 | 79.55 | 8 | 4.7 |
| | Middle | 428 | 80.61 | 79.30 | 4 | 4.4 |
| | High | 406 | 76.85 | 79.13 | 4 | 5.9 |

- Under high-BUM umpires, both opposing starters never cleared a high strikeout rung together: 0 of 611 games against 3.9 expected (exact probability 0.020). Under low-BUM umpires it happened 5 times against 3.3. The trend across thirds has z −2.1 for the top rung and −1.8 for the 90c+ NO pair.
- On 90c+ YES floors the pairs show nothing (1, 2 and 1 double misses).
- The date-clustered t on these pair cells is not usable: a cell with no double miss prints t −5.4 from a degenerate SE. The exact counts above are the evidence.

**Assessment.** The direction is mechanically plausible: a loose zone is a shared game factor for both starters. No single umpire drives it, and the placebo puts it at about 1 in 90. But it is one contrast picked from about 230, so a Bonferroni reading is nowhere near significant, the per-umpire sign count is weak (16 of 28 against 12 of 27), and the second half alone is t 1.4. It does not move a single leg's probability. At a correlation of ±0.07, the joint probability of two 90c legs moves by ±0.6 points. It is a shadow lead only (S965-1, section 8).

### 4.6 Slate-selection replay

Each date: take the k safest legs (base), then repeat with a BUM rule (alt). "Dropped" legs left the slate; "added" legs replaced them.

| Replay | Dates | Base hit % | Alt hit % | All-hit dates, base → alt | Dropped: n, hit %, mid % | Added: n, hit %, mid % |
|---|---|---|---|---|---|---|
| 4 floors (ask ≥ 0.90), veto low third | 150 | 94.00 | 92.83 | 117 → 111 | 191, 94.76, 93.29 | 191, 91.10, 91.46 |
| 4 floors, veto high third (placebo) | 145 | 94.48 | 93.28 | 114 → 109 | 163, 96.93, 93.32 | 163, 92.64, 91.64 |
| 4 floors, high BUM first | 160 | 94.06 | 92.19 | 125 → 116 | 393, 93.13, 93.32 | 393, 90.08, 90.58 |
| 4 floors, low BUM first | 160 | 94.06 | 92.66 | 125 → 117 | 370, 94.05, 93.25 | 370, 91.62, 90.65 |
| 8 floors, veto low third | 101 | 92.33 | 91.83 | 54 → 53 | 216, 92.59, 92.90 | 216, 90.74, 90.70 |
| 8 floors, veto high third (placebo) | 100 | 92.88 | 92.75 | 55 → 58 | 206, 94.17, 92.88 | 206, 93.69, 90.75 |
| 16 safest rungs, veto low third | 125 | 89.00 | 85.90 | 31 → 16 | 539, 88.68, 88.91 | 539, 77.18, 77.97 |
| 16 safest rungs, veto high third (placebo) | 120 | 87.60 | 85.36 | 24 → 17 | 517, 88.97, 88.14 | 517, 80.66, 78.00 |

Every rule lowers the hit rate, and the mirror rule costs the same. Dropped legs hit at or above their mid; added legs hit at their (lower) mid. The 16-leg row is the Dabble shape: exactly 16 legs, and a BUM veto halves the count of all-16-hit dates.

### 4.7 Maker reaction and interaction with the called-strike rating

- **Quote width.** Mean pre-game width per start: 1.85c (low), 1.83c (middle), 1.81c (high). Slope −0.01c per SD (t −0.84). Makers neither widen nor shade for umpire accuracy, and CLA-663 found no steam toward it. There is no book shortcut to copy and none to fade.
- **Interaction.** The called-strike rating's ladder-sum slope is +0.088 (SE 0.054) under low-BUM umpires, −0.045 under middle and −0.014 under high. The product term is +0.042 (SE 0.035, t 1.20). A direction rating is not rescued by conditioning on inaccurate umpires. BUM and the called-strike rating correlate −0.59.

## 5. Multiple-testing ledger

| Pass | Statistics examined | Largest absolute t (or exact p) |
|---|---|---|
| 4.1 ladder-sum slopes, cells, months | about 30 | 1.97 (May slope), −1.96 (July slope) |
| 4.2 dispersion | 12 | 1.76 (high-third excess) |
| 4.3 walk-forward arms | 12 arms × 2 baselines | −2.62 (a loss) |
| 4.4 bucket cells and slopes | about 100 | 2.5 (unassigned floors, known from CLA-355) |
| 4.5 coupling | about 55 | 2.38 (low minus high; placebo p 0.011); exact p 0.012 to 0.020 (zero double misses, high third) |
| 4.6 replay | 8 | all negative |
| 4.7 width and interaction | 10 | 1.63 |

About 230 statistics in this pass, on top of the family's earlier counts. With that many, one or two results near t 2.4 are expected from noise alone. Nothing reaches the forward t 3.0 bar, and nothing in this pass is a forward test: all of it is 2026 data that earlier passes had already seen.

## 6. Effect on the brief's priorities

| Priority | Finding | Action |
|---|---|---|
| Protected star floors (90%+ legs) | 92.1% hit at a 92.6c ask in every BUM third; slope −0.5 points per SD (SE 0.6) | None. The quote stays the leg probability |
| Right-tail breakouts | Tail rungs +0.33 points per SD (SE 0.49); loses walk-forward | None |
| NO ceilings | −1.0 point under the mid in all thirds | None. No player NO ceiling traps; if a safer rung is capped, switch player |
| Tail-total boosters | Not testable. `j631.jsonl` (2023–25 closes) has no umpire id, and CLA-710 found −0.28 ± 0.47 per run on SBR totals | None. No umpire input to boosters |
| Dabble 16-leg accuracy | A BUM veto costs 2 to 3 points per leg | Do not filter on BUM |
| Combo multiplier efficiency | Pooled same-game coupling is zero; the BUM split is ±0.6 points on a pair at most | None now. S965-1 in shadow |
| Pre-bet and post-mortem audit | BUM adds no accuracy information | Log `bum_z` and the third as INFO only, merged with the MLB06 line |

Standing rules are unchanged. Every Kalshi parlay keeps Protected Picks on, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, and stakes stay in dollars.

## 7. Implementable output

### 7.1 Thresholds (frozen)

```
BUM_CENTER = 0.38545      BUM_SCALE = 11.7413       # 2023–2025 prior table, CLA-289
bum_z      = (bum100_shrunk - BUM_CENTER) / BUM_SCALE
third      = "low" if bum_z <= -0.41 else "high" if bum_z >= 0.37 else "mid"
qualified  = prior-table flag; unqualified → "UQ"; no umpire row → "NA"
weight in any leg probability, veto, sort or tie-break = 0
```

For 2027 the prior table must be rebuilt from 2024–2026 pitch data with the CLA-289 stage A and B programs before Opening Day. Those inputs are in the archive, not on the box.

### 7.2 Prototype (Python; not executed in this run, the numbers above came from jq)

```python
from collections import defaultdict

def start_rows(legs):
    """legs: dicts with gp, pid, d, mp (pre-game mid), y (0/1), bum_z, third.
    Returns one row per starter-start with the ladder-sum residual R and nested variance VN."""
    by = defaultdict(list)
    for l in legs:
        by[(l["gp"], l["pid"])].append(l)
    out = []
    for (gp, pid), ls in by.items():
        p = [l["mp"] for l in ls]
        R = sum(l["y"] - l["mp"] for l in ls)
        VN = sum(min(a, b) - a * b for a in p for b in p)
        out.append({"gp": gp, "pid": pid, "d": ls[0]["d"], "R": R, "VN": VN,
                    "bum_z": ls[0].get("bum_z"), "third": ls[0].get("third", "NA")})
    return out

def coupling_rows(starts):
    """One row per game with exactly two starters: e = product of centred residuals."""
    mu = sum(s["R"] for s in starts) / len(starts)
    g = defaultdict(list)
    for s in starts:
        g[s["gp"]].append(s)
    return [{"gp": gp, "d": v[0]["d"], "third": v[0]["third"],
             "e": (v[0]["R"] - mu) * (v[1]["R"] - mu)}
            for gp, v in g.items() if len(v) == 2]

def clustered_contrast(rows, a="low", b="high"):
    """OLS of e on a 0/1 flag (a vs b), SE clustered by date. Returns (diff, se, t, n)."""
    r = [dict(x, f=1.0 if x["third"] == a else 0.0) for x in rows if x["third"] in (a, b)]
    n = len(r); mx = sum(x["f"] for x in r) / n; my = sum(x["e"] for x in r) / n
    sxx = sum((x["f"] - mx) ** 2 for x in r)
    beta = sum((x["f"] - mx) * (x["e"] - my) for x in r) / sxx
    cl = defaultdict(float)
    for x in r:
        cl[x["d"]] += (x["f"] - mx) * ((x["e"] - my) - beta * (x["f"] - mx))
    se = sum(v * v for v in cl.values()) ** 0.5 / sxx
    return beta, se, beta / se, n
```

On the 2026 panel the jq equivalents return a contrast of +0.4912, SE 0.2067, 1,234 games. A port should reproduce those three numbers from `CLA-965_scripts/s965.jsonl` before it is trusted.

### 7.3 Shadow-output schema (`cla965.bum.shadow.v1`, one row per starter-start, written pre-game)

| Field | Type | Note |
|---|---|---|
| `schema`, `slate_date`, `gp`, `pid` | string, date, int, int | Keys |
| `hp_id`, `hp_first_seen_utc` | int, timestamp | Umpire and the time the assignment was first seen. Rows without a clock are flagged `NO_CLOCK` and excluded from forward tests |
| `quote_utc`, `n_rungs`, `mids[]`, `asks[]`, `bids[]` | timestamp, int, arrays | Ladder as quoted at T−60 min |
| `bum_z`, `third`, `qualified`, `prior_through` | float, string, bool, date | Frozen prior; `prior_through` must be before `slate_date` |
| `EK`, `VN` | float | Σ mids; nested variance |
| `opp_pid`, `pair_listed` | int, bool | Opposing starter and whether both ladders are listed |
| `weight` | float | Always 0 |
| `R`, `hits`, `graded_utc` | float, int, timestamp | Filled after settlement only |

## 8. Promotion criteria and registered forward test

**BUM as a leg input (level, veto, sort, tie-break): closed.** Every pass on 2026 data is null. Do not run another BUM brief on 2023–2026 data. Reopening needs all of:

1. 2027 shadow rows with a real `hp_first_seen_utc` earlier than the quote.
2. A forward t of at least 3.0 on the mid-offset slope in a pre-registered class, with the same sign in both halves of the season.
3. A gain over the intercept-only fit in at least 4 of 5 monthly folds.
4. A placebo pass: the mirror rule must not show the same gain.
5. The result entered in the multiple-testing ledger and one untouched holdout month kept.
6. Blaine's sign-off before any live use.

**S965-1 (shadow lead, sealed until graded).** Hypothesis: the covariance of opposing starters' ladder-sum residuals is higher in low-third umpire games than in high-third games.

- Statistic: low-minus-high contrast of `e` from section 7.2, date-clustered.
- Frozen thresholds: thirds from the prior table rebuilt through 2026; no other parameter.
- Sample: all 2027 regular-season games with both ladders listed and a clocked assignment. A full season gives about 600 games per third.
- Pass: contrast positive with t ≥ 3.0, positive in both halves, and at least 8 more top-rung double clears in the low third than in the high third.
- Inference: cluster by umpire and report the random-label placebo p alongside the t.
- Expected under the 2026 estimate: t about 2.4 at the same sample size, so it will pass only if the true effect is larger than what 2026 showed. That is intended.
- Retire: Nov 15 2027, or on Aug 1 2027 if the first-half contrast is negative.
- Use if it passes: a correlation term for two same-game opposing-starter strikeout legs in the combo joint probability (±0.07), never a leg-level change.

## 9. Red-team notes (Maya)

- **Leak direction.** The umpire is assumed known at quote time. That can only help BUM, and it still shows nothing.
- **Frozen prior.** BUM is from 2023–2025. The 2026 ABS challenge system overturns some original calls, so an accuracy grade on original calls should matter less in 2026 than in the thread's sample. That weakens the mechanism further; it does not rescue it.
- **Same data again.** Every number here is from the 2026 panel that CLA-289, 663 and 710 used. This pass adds tests, not observations. The coupling lead is therefore post hoc and its t is not a forward t.
- **Thin cells.** F96 has 50 to 64 legs per third. The +2.3 and −2.4 point gaps there are within 1.2 SE.
- **Degenerate SEs.** Pair cells with zero double misses need exact counts. The printed t of −5.4 on the high-third NO pair is an artefact.
- **Not tested.** Run totals and tail totals by BUM on 2026 data: the game-total extracts left on the box (`CLA-631_scripts/j631.jsonl`, `CLA-933_scripts/g933.jsonl`, `CLA-931_scripts/g931.jsonl`) cover 2023–2025 and carry no umpire id, and the 2026 umpire map in `l663.jsonl` has no game-total file to join. Walks, in-season BUM and edge-specific tilt need the archived pitch files. CLA-710 covered 2024–25 SBR totals (null).

## 10. Files

Folder `research/claude_architect/reports/CLA-965_scripts/`:

| File | Content |
|---|---|
| `s965.jsonl` | 4,423 starter-starts with BUM fields, `R`, `Rhi`, `Rlo`, `Rmid`, `V`, `VN`, mean width `W` |
| `res_p1_p4_start_level.json` | Sections 4.1, 4.2, 4.5 (pooled) and 4.7 |
| `res_p3b_coupling_halves.json` | Section 4.5 halves, months and game-sum variance |
| `res_p5_wf_mid_offset.json` | Section 4.3, both arms |
| `res_p6_bucket_tables.json` | Section 4.4 |
| `res_p7_same_game_pairs.json` | Section 4.5 leg-level pair covariances |
| `res_p8_pair_counts_replay.json` | Section 4.5 double-miss counts and section 4.6 replays |
| `res_p9_coupling_placebo.json` | Section 4.5 umpire-clustered SE, random-label placebo, leave-one-umpire-out |
| `README.md` | The jq programs |

Input (read only): `research/claude_architect/reports/CLA-663_scripts/l663.jsonl`.
