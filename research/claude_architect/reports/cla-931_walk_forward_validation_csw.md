# CLA-931: Walk-forward validation, CSW % (catalog MLB-01), pass 4

Claude Architect, Worker 2. Written 2026-12-30, 05:38 to about 06:15 AM PT. Research only: no bets, no RFQs, no production code edits, no SQLite access, no daemon restarts, no commits.

Personas: **Devon** built the walk-forward passes, **Maya** red-teamed the one cell that looked alive (section 6.4 and section 11), **Sora** read the leash result for a structural cause (section 6.5).

Earlier CSW reports this pass builds on and does not repeat: CLA-165 (walk-forward, pass 1), CLA-255 (prototype), CLA-350 (leg rules), CLA-444 (post-mortem), CLA-536 (cross-sport), CLA-629 (live and sharp).

---

## 0. Verdict

**CSW %: reject for promotion, for the fourth time on a walk-forward test. Stop spending compute on CSW as a selector. One non-CSW lead comes out of the work and goes to shadow.**

1. **No CSW feature beats the Kalshi mid out of sample on any leg class.** On 22,313 real 2026 strikeout legs scored strictly out of sample (monthly expanding folds, May to September, 147 slates), I fitted class-specific offsets on the mid for four features: CSW, swinging-strike rate, called-strike rate, and the gap between strikeout rate and CSW-implied strikeout rate. Of 44 feature-by-band Brier cells (the 8-leg 96c+ band left out), 39 are worse than the recalibrated mid and 5 are better. The best is CSW on 90c+ YES floors, at −0.67e-4 Brier with z −1.05. Five cells are worse at z ≥ 2.
2. **CSW does not find 90%+ legs.** Legs that a CSW model lifts across the 90% line hit 79.5% to 89.8%, depending on the feature. In 13 of 16 swap tests the legs it adds hit less often than the legs it drops, and no added set reaches the line it was promoted across.
3. **The two open CSW floor leads are really one leash effect.** CLA-350's low-swinging-strike lead and CLA-444's low-CSW-plus-short-leash lead both sit inside a wider pattern: 90c+ floors on starters with a short expected leash (`bf_exp` < 21.9) hit 94.9% against a 92.1% mid (528 legs, z 3.10). CSW only conditions it. With a short leash, low CSW is +4.7 points, middle CSW +3.5, high CSW −0.1. Without a short leash, low CSW is +2.3 (z about 1.1).
4. **The sharp form is a 2+ strikeout floor on a short-leash starter.** At a mid of 90c or more it hit 96.5% against a 92.2% mid and a 93.4% ask (312 starts, 123 pitchers, z 3.96 against the mid, z 2.96 against the ask). It holds in both halves, on quotes under 90 minutes old, on 2-cent quotes, and at the 6-hour price. It is a post-hoc cell in a family that has now printed about 750 cells. Fitted forward as an offset its Brier gain is not significant (z −0.34 for the cell itself, −0.9 to −2.0 for its parent flags), and it was flat in September. **Shadow only, as S931-1, filed under the leash family (MLB-04), not CSW.**
5. **NO ceilings: no CSW tier is safe.** NO legs priced 90%+ hit 92.6% against 93.5% claimed (4,498 legs, z −2.05) and under-hit in all seven months. Every CSW, swinging-strike and leash tier is negative. The standing ban on player NO ceilings is supported.
6. **Tail-total boosters: the low-combined-CSW warning keeps its sign but does not pass.** With cuts taken only from earlier seasons, games where both starters have low CSW bust NO Over close+7 more than the M0 price: −2.5 points high-minus-low, pooled z −2.2 over 2024 and 2025. That is the same size CLA-444 reported. A slope fitted on 2024 and scored on 2025 improves Brier by 1.0e-4 (z −1.13). The effect is 2025-heavy (z −2.37 in 2025, −0.78 in 2024). Stays a shadow warning. No 2026 game totals are on disk as flat files, so no forward season could be run.
7. **Tickets and Dabble-style slips do not move.** Ranking floors by any CSW model changes 3-leg all-hit by −4.9 to +0.7 points over 143 slates. A 16-leg slip of strikeout floors hits 23.4% whichever ranking is used.
8. **Nothing here can go on a live ticket in any case.** The repo records no MLB Protected strikeout series, and *PROT is mandatory on every YES player prop.

Measured position against the targets: strikeout floors at a 90c+ mid hit 92.9% out of sample at the mid's own ranking. CSW adds nothing to that. The leash cell is the only candidate that would raise it.

---

## 1. What is new in pass 4

| Earlier result | Gap it left | Pass 4 test |
|---|---|---|
| CLA-350 pass F: one pooled slope on the mid, monthly folds, swinging-strike and CSW only | A pooled slope can hide opposite-signed effects on floors and ceilings | Separate fits for floors, mid-ladder and ceilings, four features, intercept-only control (section 3) |
| CLA-350 and CLA-444: tier tables on the full season | In-sample tiers; no test of whether a model's 90%+ set is better | Swap test at 90% and 94% on out-of-sample predictions (section 4) |
| CLA-350 low-swinging-strike lead; CLA-444 `LOWCSW_SHORTLEASH_LEAD` (z 2.41) | Never decomposed; never forward-chained | CSW-by-leash grid, flag offsets fitted forward, month-by-month cell picker, leash-only control, robustness (section 6) |
| CLA-444 tail-total contrast with cuts from 2024 games | Cuts overlapped the test data; no fitted forward test | Season-forward cuts, one chronological offset fold, first-five-innings mechanism check (section 8) |
| CLA-444 ticket replay on rule ranks | No model-ranked or 16-leg replay | 3, 4, 8 and 16-leg replays under five rankings (section 7) |

---

## 2. Data, definitions and splits

**Inputs (flat files only; several earlier extracts have been removed from disk, so this pass rebuilt from what survives):**

| File | Rows | Content |
|---|---|---|
| `CLA-629_scripts/legs629_path.jsonl` | 26,076 | 2026 Kalshi `KXMLBKS` legs (2026-03-25 to 2026-09-27, 184 slates, 2,335 games, 4,075 starts): pre-game bid, ask, mid, result; strictly-prior CSW, swinging-strike rate, strikeout rate, expected batters; rest days; realized batters; 6-hour quote; last quote time |
| `CLA-629_scripts/g629_steam.jsonl` | 4,560 | 2023 to 2025 games: both starters' as-of CSW (`c2` mean, `cmin`), swinging-strike mean `w2`, strikeout-rate mean `k2`, closing total and no-vig over probability, final total, M0 tail prices `pc` (close+6 to +9) and `pf` |
| `CLA-631_scripts/j631.jsonl` | 6,476 | Runs through five innings (`r5`), joined on game id |

Gone from disk and therefore not used: `CLA-255_scripts/asof.jsonl`, `CLA-350_scripts/legs350.jsonl`, `CLA-444_scripts/g444.jsonl`. `CLA-525_scripts/mlb_sp_games.jsonl` has no 2026 rows, so the opponent's as-of strikeout rate could not be joined to the 2026 legs.

**Definitions.**

- **CSW %** = (called strikes + swinging strikes) / pitches, foul-tip-inclusive as stored (CLA-165, CLA-255). `csw`, `sw` (swinging strikes per pitch), `ks` (strikeouts per batter) and `bf` (expected batters faced, recent starts) all use only starts before the game date.
- **Standardised features** (constants fixed from 2023 to 2025 starters, before any 2026 quote): `xcsw = (csw − 0.28206)/0.01947`; `xsw = (sw − 0.11781)/0.02045`; `xcs = ((csw − sw) − 0.1635)/0.0157`; `xkg = (ks − (1.739631·csw − 0.269345))/0.0266` (strikeout rate above its CSW-implied value).
- **Tier cuts** (frozen from 2023 to 2025, CLA-444): `csw` 0.273721 / 0.289983; `sw` 0.107911 / 0.125550; `bf` 21.899624 / 23.285714.
- **Fit classes by pre-game mid** (compared in tenths of a cent): floors `FL` mid ≥ 0.85; ceilings `CE` mid ≤ 0.15; `MID` otherwise.
- **Booked probability** is the pre-game mid (house rule). Residual = hit − mid on the leg's own side.
- **z** is date-clustered throughout: Σ over slates of summed residuals, divided by the root of the sum of squared slate sums. Brier differences use the centred version of the same clustering.

**Walk-forward design.** Five expanding folds. Test months are May, June, July, August and September 2026; each fold trains on every leg dated before the test month. Models, all with the logit of the mid as an offset:

- `recal`: intercept only (the mid, recalibrated per class). This is the control.
- one model per feature: intercept plus slope on the feature.

The reported CSW effect is Brier(feature model) − Brier(`recal`), so a class-level bias in the mid cannot be credited to CSW. Out-of-sample rows: 2,721 floors, 13,912 mid-ladder, 5,680 ceilings (22,313 in all).

**Holdout.** MLB 2026 ended September 27. Nothing here reads a result dated December 27 or later. Backtest 05 is untouched.

**Tooling.** `python3` was refused in this runner. Every number comes from an inline `jq` program; the bodies are in `CLA-931_scripts/README.md`. The Python in section 9 is an unexecuted port. All passes ran locally in seconds to about a minute, so nothing was sent to Runpod.

---

## 3. Class-specific walk-forward offsets (2026 strikeout legs)

### 3.1 Fitted slopes by fold (logit per one SD of the feature)

| Class | Fold (test month) | Train n | Test n | `recal` intercept | CSW | Swinging-strike | Called-strike | K over CSW |
|---|---|---|---|---|---|---|---|---|
| Floors | May | 278 | 437 | +0.511 | −0.141 | −0.370 | +0.373 | −0.422 |
| Floors | Jun | 715 | 621 | +0.198 | −0.059 | −0.103 | +0.075 | −0.148 |
| Floors | Jul | 1,336 | 549 | +0.212 | −0.037 | +0.018 | −0.077 | −0.021 |
| Floors | Aug | 1,885 | 670 | +0.163 | −0.095 | −0.037 | −0.075 | −0.076 |
| Floors | Sep | 2,555 | 444 | +0.116 | −0.034 | −0.029 | −0.004 | −0.036 |
| Mid-ladder | May | 2,456 | 2,712 | −0.061 | −0.027 | −0.061 | +0.057 | −0.119 |
| Mid-ladder | Jun | 5,168 | 2,835 | +0.008 | +0.005 | +0.023 | −0.029 | −0.015 |
| Mid-ladder | Jul | 8,003 | 2,653 | +0.024 | −0.007 | −0.000 | −0.010 | −0.015 |
| Mid-ladder | Aug | 10,656 | 3,181 | +0.029 | −0.028 | +0.002 | −0.042 | +0.009 |
| Mid-ladder | Sep | 13,837 | 2,531 | +0.006 | −0.037 | −0.019 | −0.023 | −0.014 |
| Ceilings | May | 1,029 | 1,257 | +0.037 | +0.146 | +0.051 | +0.113 | −0.219 |
| Ceilings | Jun | 2,286 | 1,236 | +0.115 | −0.001 | −0.053 | +0.077 | −0.130 |
| Ceilings | Jul | 3,522 | 1,111 | +0.075 | −0.004 | −0.073 | +0.102 | −0.126 |
| Ceilings | Aug | 4,633 | 1,210 | +0.083 | +0.061 | +0.002 | +0.080 | −0.084 |
| Ceilings | Sep | 5,843 | 866 | +0.078 | +0.032 | −0.014 | +0.067 | −0.067 |

Reading:

- On floors the CSW slope is negative in all five folds: higher CSW, lower hit rate relative to the mid. This is the low-CSW floor lead seen from the fitting side. The slope shrinks as data accumulates (−0.14 to −0.03).
- On ceilings the K-over-CSW slope is negative in all five folds and also shrinks (−0.22 to −0.07). The folds share training data, so five same-signed slopes are not five confirmations. Section 3.2 is the test.
- The ceiling intercept is positive in every fold (+0.04 to +0.12): YES at high rungs lands more often than the mid says. That is the NO-ceiling shortfall of section 5.

### 3.2 Out-of-sample Brier (22,313 legs, 147 slates)

Brier differences are ×1e-4; negative is better. z in brackets. "Recal vs mid" is the intercept-only model against the raw mid. The four feature columns are each against `recal`.

| Band (pre-game mid) | n | YES rate | Mean mid | Brier of mid | Recal vs mid | CSW | Swinging-strike | Called-strike | K over CSW |
|---|---|---|---|---|---|---|---|---|---|
| YES 96c+ | 8 | 100.0 | 96.2 | 14 | n too small | n too small | n too small | n too small | n too small |
| YES 90–96c | 1,392 | 92.9 | 92.1 | 662 | −0.06 (−0.03) | −0.68 (−1.05) | +0.61 (0.46) | +1.92 (1.54) | +0.99 (0.65) |
| YES 85–90c | 1,321 | 86.7 | 87.5 | 1,154 | +7.12 (1.41) | +1.55 (1.18) | +2.75 (1.21) | +0.97 (0.40) | +3.57 (1.53) |
| Mid-ladder | 13,912 | 48.8 | 48.3 | 2,064 | +1.47 (1.71) | −0.26 (−0.40) | +1.72 (1.99) | +1.58 (1.83) | +3.25 (2.42) |
| NO 85–90% | 1,829 | 12.9 | 12.5 | 1,122 | +0.43 (0.32) | +1.41 (1.16) | +0.32 (0.37) | +0.29 (0.20) | +0.81 (0.37) |
| NO 90–96% | 3,361 | 8.0 | 7.0 | 731 | −0.70 (−1.16) | +0.64 (1.28) | +0.74 (2.09) | −0.06 (−0.11) | +0.63 (0.81) |
| NO 96%+ | 490 | 4.5 | 3.3 | 431 | −0.37 (−0.77) | +0.47 (0.84) | +0.23 (0.93) | +0.36 (0.84) | +0.77 (1.23) |
| **All** | 22,313 | 43.7 | 43.2 | 1,608 | +1.25 (2.01) | +0.11 (0.26) | +1.41 (2.29) | +1.18 (1.78) | +2.48 (2.43) |
| YES 90c+ | 1,400 | 92.9 | 92.1 | 659 | −0.09 (−0.04) | −0.67 (−1.05) | +0.61 (0.47) | +1.90 (1.54) | +0.99 (0.65) |
| YES 85c+ | 2,721 | 89.9 | 89.9 | 899 | +3.41 (1.17) | +0.41 (0.50) | +1.65 (1.39) | +1.45 (1.10) | +2.24 (1.58) |
| NO 90%+ | 3,851 | 7.5 | 6.5 | 693 | −0.66 (−1.21) | +0.62 (1.34) | +0.68 (2.12) | −0.01 (−0.02) | +0.65 (0.93) |
| NO 85%+ | 5,680 | 9.3 | 8.4 | 831 | −0.31 (−0.48) | +0.87 (1.61) | +0.56 (1.39) | +0.09 (0.13) | +0.70 (0.76) |

- **The raw mid is the best forecast.** Even the intercept-only recalibration loses to it overall (+1.25e-4, z 2.01).
- **CSW adds nothing.** Leaving out the 8-leg 96c+ band, 39 of 44 feature cells are worse than `recal`. The five better cells (CSW on YES 90–96c, mid-ladder and YES 90c+; called-strike on NO 90–96% and NO 90%+) have |z| ≤ 1.05.
- **Swinging-strike rate and K-over-CSW make it worse** (all legs: z 2.29 and 2.43). Fitting them adds noise the mid has already priced.
- **Protected-floor analogue.** Only 8 legs had a mid of 96c or more in five months, so that band cannot be tested by mid. By ask it can (section 5.3).

---

## 4. Does a CSW model find better 90%+ legs?

For each feature, take the out-of-sample set the model rates at or above a threshold and compare it with the `recal` set. "Added" legs are rated above the line only because of the feature. "Dropped" legs are rated below it only because of the feature. Hit rates are on the leg's own side.

| Side | Line | Mid set: n, hit (mid) | `recal` set: n, hit | CSW added / dropped | Swinging-strike added / dropped | Called-strike added / dropped | K over CSW added / dropped |
|---|---|---|---|---|---|---|---|
| YES | 90% | 1,400, 92.9 (92.1) | 2,013, 91.7 | 54 at 87.0 / 75 at 89.3 | 39 at 79.5 / 131 at 88.5 | 55 at 83.6 / 126 at 86.5 | 59 at 89.8 / 147 at 90.5 |
| YES | 94% | 208, 95.2 (94.5) | 546, 92.7 | 48 at 89.6 / 49 at 91.8 | 93 at 91.4 / 78 at 91.0 | 109 at 89.0 / 73 at 91.8 | 112 at 90.2 / 75 at 89.3 |
| NO | 90% | 3,851, 92.5 (93.5) | 3,474, 93.1 | 100 at 85.0 / 52 at 90.4 | 58 at 87.9 / 68 at 92.6 | 139 at 86.3 / 87 at 88.5 | 203 at 84.7 / 170 at 88.2 |
| NO | 94% | 1,791, 94.0 (95.3) | 1,443, 94.4 | 50 at 86.0 / 110 at 93.6 | 61 at 91.8 / 84 at 91.7 | 116 at 90.5 / 181 at 93.4 | 158 at 92.4 / 243 at 94.7 |

- In 13 of 16 swaps the added legs hit less often than the dropped legs.
- No added set reaches the line it was promoted across. The best is 89.8% at the 90% line and 92.4% at the 94% line.
- The plain mid set at 90c+ (1,400 legs, 92.9%) beats every model set. Selecting on the mid is the rule that works.

---

## 5. Bucket tables by frozen tier (test window, May to September)

Tiers use the frozen 2023 to 2025 cuts. "Months +" counts the test months (of 5) with a positive residual. These are descriptive; the walk-forward verdicts are in sections 3, 4 and 6.

### 5.1 YES floors

| Band | Tier | n | Hit | Mid | Residual | z | Brier ×1e-4 | Months + |
|---|---|---|---|---|---|---|---|---|
| YES 90c+ | all | 1,400 | 92.9 | 92.1 | +0.8 | 1.21 | 659 | 4 |
| YES 90c+ | CSW low | 398 | 95.0 | 91.9 | +3.1 | 2.55 | 488 | 4 |
| YES 90c+ | CSW mid | 484 | 91.7 | 92.1 | −0.4 | −0.33 | 759 | 2 |
| YES 90c+ | CSW high | 518 | 92.5 | 92.3 | +0.2 | 0.14 | 696 | 3 |
| YES 90c+ | Swinging-strike low | 323 | 95.0 | 91.9 | +3.2 | 2.57 | 487 | 5 |
| YES 90c+ | Swinging-strike mid | 488 | 93.2 | 92.1 | +1.1 | 0.99 | 633 | 3 |
| YES 90c+ | Swinging-strike high | 589 | 91.5 | 92.3 | −0.8 | −0.69 | 774 | 2 |
| YES 90c+ | Low CSW and short leash | 150 | 96.7 | 92.0 | +4.7 | 2.90 | 341 | 5 |
| YES 85–90c | all | 1,321 | 86.7 | 87.5 | −0.8 | −0.77 | 1,154 | 3 |
| YES 85–90c | CSW low | 455 | 88.6 | 87.6 | +1.0 | 0.68 | 1,009 | 4 |
| YES 85–90c | CSW mid | 425 | 84.5 | 87.4 | −2.9 | −1.71 | 1,325 | 1 |
| YES 85–90c | CSW high | 441 | 86.8 | 87.4 | −0.6 | −0.35 | 1,138 | 3 |
| YES 85–90c | Swinging-strike low | 372 | 86.0 | 87.5 | −1.5 | −0.89 | 1,202 | 1 |
| YES 85–90c | Low CSW and short leash | 162 | 89.5 | 87.5 | +2.0 | 0.77 | 953 | 5 |

The low-CSW and low-swinging-strike tiers look good only at 90c+. At 85 to 90c the low-swinging-strike tier flips sign (−1.5). A real pitch-quality effect would not stop at a price line. Section 6 shows what the 90c+ result is made of.

### 5.2 NO ceilings (full season, bid above zero)

| Cut | n | Hit | Claimed (1 − mid) | Residual | z |
|---|---|---|---|---|---|
| All NO 90%+ | 4,498 | 92.6 | 93.5 | −0.9 | −2.05 |
| Claimed 90–93% | 1,673 | 89.8 | 91.4 | −1.6 | −2.10 |
| Claimed 93–96% | 2,223 | 93.9 | 94.3 | −0.4 | −0.79 |
| Claimed 96%+ | 602 | 95.7 | 96.6 | −0.9 | −1.09 |
| CSW low / mid / high | 1,540 / 1,486 / 1,472 | 92.5 / 93.1 / 92.3 | 93.5 / 93.6 / 93.5 | −1.0 / −0.4 / −1.3 | −1.53 / −0.53 / −1.56 |
| Swinging-strike low / mid / high | 1,310 / 1,559 / 1,629 | 92.5 / 92.8 / 92.6 | 93.6 / 93.5 / 93.5 | −1.0 / −0.8 / −0.9 | −1.35 / −0.99 / −1.18 |
| Leash short / mid / long | 1,552 / 1,659 / 1,287 | 92.8 / 93.1 / 91.8 | 93.5 / 93.5 / 93.5 | −0.7 / −0.5 / −1.6 | −1.02 / −0.69 / −1.73 |
| Low swinging-strike and long leash, H1 / H2 | 166 / 144 | 88.0 / 91.0 | 93.8 / 93.2 | −5.8 / −2.2 | −2.19 / −0.84 |

By month the residual is −5.0, −0.3, −1.2, −0.2, −0.8, −1.3, −1.5 (March to September): negative every month. No CSW, swinging-strike or leash tier makes a NO ceiling safe. The contact pitcher with a long leash is the worst cell (89.4% over the season against 93.5% claimed) and was picked as the worst cell in all five forward folds (section 6.3).

### 5.3 Protected-floor analogue: YES at an ask of 96c or more

| Cut | n | Slates | Hit | Mid | Ask |
|---|---|---|---|---|---|
| Ask 96–99c | 178 | 94 | 95.5 | 94.5 | 96.3 |
| of which width ≤ 2c | 28 | 26 | 96.4 | 95.5 | 96.3 |
| CSW low / mid / high | 45 / 50 / 83 | 42 / 40 / 59 | 97.8 / 94.0 / 95.2 | 94.3 / 94.5 / 94.5 | 96.3 |
| Ask 93–95c | 782 | 164 | 92.6 | 92.6 | 93.9 |
| Ask 90–92c | 1,008 | 171 | 91.4 | 90.0 | 91.0 |

Supply at 96c+ is about one leg per slate on the days it exists (178 legs on 94 of 184 slates). The legs hit the mid, not the ask. CSW tiers differ by nothing measurable (largest z 1.6 on 45 legs). CSW does not help pick protected-grade floors.

---

## 6. The open floor leads, decomposed and forward-chained

### 6.1 CSW tier by leash tier, YES floors at a 90c+ mid (full season, 1,543 legs)

Hit − mid in points, with n and z.

| | Leash short (`bf` < 21.9) | Leash mid | Leash long (`bf` ≥ 23.3) |
|---|---|---|---|
| CSW low | **+4.7** (176, z 3.15) | +2.3 (155, z 1.14) | +2.4 (104, z 1.15) |
| CSW mid | **+3.5** (198, z 2.34) | −2.9 (205, z −1.30) | −2.2 (140, z −0.86) |
| CSW high | −0.1 (154, z −0.03) | −0.7 (224, z −0.37) | +1.8 (187, z 1.06) |
| **Leash only** | **+2.8** (528, z 3.10) | −0.7 (584, z −0.62) | +0.6 (431, z 0.51) |

The same grid on swinging-strike tiers: short leash +4.1 / +4.1 / +0.9 for low / mid / high; mid leash +2.7 / −1.5 / −2.0; long leash +2.7 / +1.4 / −1.0.

The row and column margins say where the signal is. The short-leash column carries it (z 3.10 on its own). The low-CSW row is +2.3 to +4.7, but only its short-leash cell clears z 2. Both earlier "CSW" leads are mostly this column.

### 6.2 Flags as fitted offsets, walk-forward (YES 90c+ mid, 1,400 test legs)

| Flag (frozen cuts) | Slope by fold, May to Sep | Brier vs `recal` ×1e-4 (z) | Brier vs raw mid ×1e-4 (z) |
|---|---|---|---|
| Low CSW and short leash (CLA-444 lead) | +0.65, +0.62, +0.24, +0.69, +0.61 | −1.03 (−0.89) | −1.44 (−0.77) |
| Low swinging-strike (CLA-350 lead) | +0.53, +0.27, +0.22, +0.35, +0.38 | −1.61 (−1.54) | −2.02 (−1.07) |
| Low CSW alone | +1.12, +1.61, +0.74, +0.87, +0.51 | 0.00 (0.00) | −0.40 (−0.12) |
| Short leash alone | +0.33, +0.41, +0.17, +0.38, +0.43 | −1.15 (−0.92) | −1.56 (−0.84) |
| Short leash and CSW not high | +0.31, +0.39, +0.40, +0.62, +0.70 | −2.69 (−1.98) | −3.09 (−1.69) |
| Expected batters, continuous | −0.21, −0.13, −0.11, −0.19, −0.13 | −0.29 (−0.14) | −0.69 (−0.32) |

Every flag has the right sign in every fold, and every one except low CSW alone improves Brier against `recal` out of sample. None is significant. The best is "short leash and CSW not high" at z −1.98 against `recal`. Fitted on floors at 85c+ instead of 90c+, the CLA-444 flag gives −1.31e-4 (z −1.13) and the low-swinging-strike flag turns worse (+0.99e-4, z 1.46).

### 6.3 Month-by-month cell picker

Each month, pick the grid cell with the best residual in all earlier months (15+ legs), then grade that cell in the next month. This puts the selection step inside the test.

| Side | Grid | Cell picked, May to Sep | Out-of-sample: n, hit, mid | Residual | z | Monthly residuals |
|---|---|---|---|---|---|---|
| YES 90c+ | CSW × leash | low/short, low/mid, low/long, low/long, low/short | 128, 94.5, 92.0 | +2.5 | 1.29 | +3.1, +1.4, +3.7, −4.6, +7.8 |
| YES 90c+ | Swinging-strike × leash | mid/short, low/short, low/short, mid/short, mid/short | 139, 95.0, 91.8 | +3.1 | 1.69 | −1.1, +1.2, +4.2, +6.0, +3.4 |
| YES 90c+ | worst cell, CSW × leash | varies | 164, 90.9, 92.2 | −1.3 | −0.54 | −7.8, +3.2, −14.3, +8.2, +0.2 |
| NO 90%+ | best cell, CSW × leash | varies | 404, 92.6, 93.4 | −0.8 | −0.57 | |
| NO 90%+ | best cell, swinging-strike × leash | varies | 459, 92.6, 93.6 | −1.0 | −0.76 | |
| NO 90%+ | worst cell, swinging-strike × leash | low/long in all 5 | 284, 89.1, 93.5 | −4.4 | −2.14 | −7.2, −6.3, 0.0, −11.5, +4.2 |

- The CSW grid always picks a low-CSW cell, but a different leash each time. The swinging-strike grid always picks a short-leash cell, with low or mid swinging-strike. The stable element across both is not the same variable, which fits a leash effect that CSW partly proxies.
- Forward-chained, the best cell is +2.5 to +3.1 points with z 1.3 to 1.7. Positive, not proven.
- Vetoes do not persist: the worst floor cell flips sign month to month. This repeats CLA-444's finding that every CSW veto removes winners.
- No "best" cell rescues NO ceilings.

### 6.4 The sharp form: 2+ strikeout floors on short-leash starters (Maya's stress test)

Short leash by rung, YES at a 90c+ mid, full season:

| Group | n | Hit | Mid | Residual | z |
|---|---|---|---|---|---|
| Short leash, 2+ K | 312 | 96.5 | 92.2 | +4.3 | 3.96 |
| Short leash, 3+ K | 166 | 92.8 | 91.8 | +1.0 | 0.50 |
| Short leash, 4+ K or higher | 38 | 92.1 | 92.0 | +0.1 | 0.02 |
| Other leash, 2+ K | 396 | 92.4 | 92.2 | +0.2 | 0.16 |
| Other leash, 3+ K | 419 | 91.2 | 92.2 | −1.0 | −0.75 |
| Other leash, 4+ K or higher | 193 | 92.7 | 92.0 | +0.7 | 0.40 |

Stress tests on the short-leash 2+ K cell:

| Check | n | Hit | Mid | Ask | z vs mid (date) | z vs mid (pitcher) | z vs ask |
|---|---|---|---|---|---|---|---|
| Whole cell (123 pitchers, most legs from one pitcher: 10) | 312 | 96.5 | 92.2 | 93.4 | 3.96 | 4.06 | 2.96 |
| Quote width ≤ 2c | 167 | 95.2 | 91.8 | 92.5 | 2.05 | 2.09 | 1.67 |
| Quote width ≥ 3c | 145 | 97.9 | 92.6 | 94.4 | 3.99 | 4.11 | 2.80 |
| Last quote ≤ 90 min before first pitch | 283 | 96.1 | 92.2 | 93.4 | 3.37 | 3.50 | 2.42 |
| Last quote older than 90 min | 29 | 100.0 | 92.3 | 93.7 | | | |
| First half (to June 30) | 146 | 97.3 | 92.2 | 93.7 | 3.44 | 3.32 | 2.55 |
| Second half | 166 | 95.8 | 92.1 | 93.1 | 2.31 | 2.44 | 1.76 |
| Rest of 4 days or less (opener or bullpen role) | 0 | | | | | | |
| Short leash, all rungs, priced at the 6-hour mid ≥ 90c | 480 | 94.6 | 92.0 | 93.6 | 2.61 | 2.37 | 0.97 |
| Control: other leash at the 6-hour mid ≥ 90c | 960 | 91.9 | 92.0 | 93.6 | −0.18 | −0.19 | −1.90 |
| Short leash, mid 85–90c, all rungs | 459 | 88.2 | 87.5 | 88.4 | 0.45 | 0.54 | −0.11 |

Short leash at a 90c+ mid, all rungs, by month (April to September): +2.6, +2.2, +1.9, +3.8, +3.1, +2.8 on 74, 70, 85, 103, 119 and 76 legs. Positive in all six full months. The other-leash legs in the same months: +0.2, −0.5, +2.6, −1.1, −0.5, −2.7.

The 2+ K cell itself by month (March has one leg):

| Month | Apr | May | Jun | Jul | Aug | Sep | May–Sep | Control: other leash, 2+ K, May–Sep |
|---|---|---|---|---|---|---|---|---|
| n | 46 | 41 | 58 | 60 | 68 | 38 | 265 | 373 |
| Hit | 97.8 | 100.0 | 94.8 | 98.3 | 95.6 | 92.1 | 96.2 | 92.0 |
| Mid | 91.9 | 92.3 | 92.5 | 92.5 | 91.8 | 92.1 | 92.2 | 92.2 |
| Residual (z) | +5.9 (2.38) | +7.7 (3.71) | +2.3 (0.85) | +5.9 (3.34) | +3.7 (1.39) | 0.0 (0.00) | +4.0 (3.33) | −0.3 (−0.21) |

The cell fitted forward as a flag offset (same folds as section 6.2): slopes +1.44, +2.14, +1.00, +1.18, +1.01; out-of-sample Brier −0.98e-4 against `recal` (z −0.34) and −1.38e-4 against the raw mid (z −0.51). The hit-rate excess is large, but the fitted slope is steep enough that the few misses cost as much Brier as the many hits gain. On Brier this cell does not pass a walk-forward test.

What survives and what does not:

- September is flat (38 legs at 92.1% against a 92.1% mid). That is the month CLA-350 and CLA-444 tied to rising short outings, so the excess may not hold when hooks get quicker.
- It is not the stale-quote artefact of CLA-629 (fresh quotes: z 3.37), not an opener artefact (no such legs), not one pitcher (123 pitchers; pitcher-clustered z 4.06), and not one half.
- It weakens on tight quotes (z 2.05) and in the second half (z 2.31).
- It does not exist at 85 to 90c (+0.7, z 0.45). A real effect confined to one price band and one rung should be treated as fragile.
- It was found after slicing. This pass printed about 300 cells and the CSW family about 750 in all. Bonferroni at 750 two-sided looks needs |z| ≥ 3.99. The cell sits at 3.96, on the season where its parent leads were found.

### 6.5 Mechanism (Sora)

| 2+ K floors at a 90c+ mid | Starts | Expected batters | Realized batters | Realized − expected | Under 18 batters | K rate | CSW | Misses |
|---|---|---|---|---|---|---|---|---|
| Short leash | 312 | 20.23 | 21.60 | **+1.37** | 9% | 0.209 | 0.275 | 11 (3.5%) |
| Other leash | 396 | 23.25 | 23.21 | −0.04 | 5% | 0.199 | 0.274 | 30 (7.6%) |

Both groups are priced at the same 92.2c mid with nearly the same strikeout rate and the same CSW. The short-leash group then faces 1.4 more batters than its recent starts predict, while the other group lands on its expectation. The hypothesis this supports: **the market anchors a low floor on recent workload, and recent short workloads regress upward.** CSW has no part in it (0.275 against 0.274). CLA-444 could not reconcile its lead with the Poisson overstatement CLA-350 found; if the cause is regression of the leash and not strikeout skill, that conflict goes away. This is a hypothesis from one season, not a tested mechanism.

This belongs to the leash family (catalog MLB-04, retired by CLA-496 as a veto and a ticket rule). It is the opposite sign of a quick-hook veto: short-leash floors are safer than priced, not riskier.

---

## 7. Tickets, multiplier efficiency and 16-leg slips

One leg per pitcher (his safest rung), floors at an 85c+ mid, May to September. Rankings: the mid; the walk-forward CSW models; the mid plus a 3-point bonus for a flag. "Gross per $1" is the mean of (1 / product of asks) on all-hit tickets, with no fee and no RFQ haircut.

| Ranking | Legs | Slates | Leg hit | All-hit | Product of mids | Gross per $1 |
|---|---|---|---|---|---|---|
| Mid | 3 | 143 | 93.7 | 81.8 | 81.6 | 0.964 |
| CSW model | 3 | 143 | 93.7 | 82.5 | 81.4 | 0.973 |
| Swinging-strike model | 3 | 143 | 93.0 | 79.7 | 81.0 | 0.946 |
| Called-strike model | 3 | 143 | 91.8 | 76.9 | 81.1 | 0.913 |
| K-over-CSW model | 3 | 143 | 93.2 | 80.4 | 80.9 | 0.958 |
| Mid + low CSW and short leash | 3 | 143 | 93.0 | 81.8 | 80.7 | 0.974 |
| Mid + short leash | 3 | 143 | 94.2 | 83.2 | 80.1 | 0.999 |
| Mid | 4 | 141 | 93.1 | 75.9 | 75.4 | 0.958 |
| CSW model | 4 | 141 | 93.4 | 78.0 | 75.1 | 0.983 |
| Mid + low CSW and short leash | 4 | 141 | 93.6 | 78.7 | 74.4 | 1.004 |
| Mid + short leash | 4 | 141 | 94.5 | 80.1 | 73.9 | 1.031 |
| Mid | 8 | 132 | 92.1 | 51.5 | 52.8 | 0.897 |
| Mid + short leash | 8 | 132 | 92.5 | 54.5 | 51.5 | 0.968 |
| Mid + forward-picked CSW cell | 8 | 132 | 92.7 | 55.3 | 52.2 | 0.974 |
| **Mid** | **16** | 94 | 91.1 | **23.4** | 22.9 | 0.849 |
| Mid + low CSW and short leash | 16 | 94 | 91.1 | 23.4 | 22.7 | 0.855 |
| Mid + short leash | 16 | 94 | 91.1 | 24.5 | 22.5 | 0.891 |
| Mid + forward-picked cell (either grid) | 16 | 94 | 91.0–91.2 | 23.4 | 22.7 | 0.851–0.853 |

- **CSW models do not improve tickets.** The CSW-model ranking moves 3-leg all-hit by one slate in 143 and 4-leg by three in 141. The other three models are flat or worse.
- **The leash tilt is the only ranking that helps, and not significantly.** 4-leg all-hit 80.1% against 75.9% is six slates of 141.
- **Multiplier efficiency.** Mid-ranked tickets return $0.96 per $1 at the ask before fees on 3 and 4 legs, falling to $0.85 on 16. Floors at the ask are a hit-rate tool, not a value source, which matches every earlier note that the mid is the leg probability and the ask overstates it.
- **16-leg accuracy.** A 16-leg slip of strikeout floors averages 1.43 misses and hits all 16 on 23.4% of the 94 slates that can fill it. No CSW or leash ranking changes that by more than one slate. No MLB Dabble legs exist on disk, so this is a Kalshi-quote proxy for a Dabble slip, not a Dabble test.

---

## 8. Tail-total and spread boosters (2023 to 2025 games)

Combined CSW `c2` is the mean of the two starters' as-of CSW. Tercile cuts come only from earlier seasons: 0.27719 / 0.28952 for the 2024 test (from 2023), 0.27692 / 0.28858 for the 2025 test (from 2023 and 2024). Each NO Over leg at close+k loses when the final total exceeds the close by more than k.

### 8.1 Season-forward tiers

| Test season | Tier | Games | Mean close | Total − close | Over rate − close prob | Bust close+6 | Bust close+7 (M0 price) | Bust close+8 | Runs through 5, residual | Runs after 5, residual |
|---|---|---|---|---|---|---|---|---|---|---|
| 2024 | low CSW | 597 | 8.71 | +0.36 | −0.5 | 9.9 | 8.5 (7.6) | 6.2 | −0.05 | +0.41 |
| 2024 | mid | 646 | 8.25 | +0.49 | +0.1 | 10.4 | 8.1 (7.1) | 5.6 | −0.16 | +0.64 |
| 2024 | high CSW | 491 | 7.84 | +0.48 | −0.3 | 8.8 | 6.5 (6.8) | 3.9 | +0.05 | +0.44 |
| 2025 | low CSW | 506 | 8.77 | +0.41 | −3.8 | 11.9 | 9.3 (7.7) | 6.5 | −0.00 | +0.42 |
| 2025 | mid | 389 | 8.40 | +0.31 | −2.6 | 9.8 | 6.2 (7.4) | 4.4 | −0.16 | +0.47 |
| 2025 | high CSW | 362 | 7.89 | −0.16 | −5.8 | 8.8 | 4.7 (7.0) | 3.6 | −0.59 | +0.43 |

Rates are per cent. Run residuals are against a fixed share of the close (0.595 of the close through five innings, from training seasons).

### 8.2 High minus low contrasts (z in brackets)

| Quantity | 2024 | 2025 | Pooled |
|---|---|---|---|
| Total − close, runs | +0.12 (0.49) | −0.58 (−1.96) | −0.18 (−0.91) |
| Over rate − closing over probability, points | +0.2 (0.07) | −2.0 (−0.58) | null |
| Runs through five innings, residual | +0.09 (0.48) | −0.59 (−2.99) | −0.24 (−1.72) |
| Runs after the fifth, residual | +0.02 (0.13) | +0.02 (0.07) | null |
| Bust close+7 − M0 price, points | −1.3 (−0.78) | −4.0 (−2.37) | **−2.5 (−2.20)** |
| Bust close+8, raw rate, points | −2.3 (−1.76) | −2.9 (−2.02) | (close differs by tier) |
| YES Over close−5 miss rate, points | −3.5 (−2.55) | +1.7 (0.85) | sign flips |

- **Main totals are priced.** The over rate against the closing probability does not differ by CSW tier in either season.
- **The mechanism shows where it should, but in one season only.** In 2025 the whole 0.58-run gap is in innings one to five (−0.59, z −2.99) and none after the fifth. In 2024 there is no gap in either half of the game.
- **The tail lead keeps its sign.** High-CSW games bust NO Over close+7 less than the M0 price and low-CSW games more, in both seasons; pooled −2.5 points, z −2.2. CLA-444 had z −2.12 with overlapping cuts, so clean cuts change nothing.
- **The YES Over low tail flips sign between seasons.** No rule.

### 8.3 Fitted tail offset, one season to the next

Logit of the M0 price as offset, intercept plus slope on standardised `c2` (and three alternatives), against intercept only. M0 tail prices exist for 2024 and 2025 only, so there is one chronological fold.

| Fold | Leg | Slope on `c2` | Brier vs intercept-only ×1e-4 (z) | Same for `cmin` | Swinging-strike mean | Strikeout-rate mean |
|---|---|---|---|---|---|---|
| Train 2024, test 2025 (chronological) | NO Over close+6 | −0.032 | −0.30 (−0.57) | −0.66 (−0.74) | −0.45 (−1.60) | −0.20 (−0.51) |
| | NO Over close+7 | −0.071 | −1.02 (−1.13) | −1.05 (−1.12) | −0.52 (−1.37) | −0.19 (−0.95) |
| | NO Over close+8 | −0.084 | −0.64 (−0.96) | −1.10 (−0.98) | −0.41 (−0.93) | +0.02 (0.41) |
| Train 2025, test 2024 (reversed, for symmetry only) | NO Over close+7 | −0.211 | +0.71 (0.49) | +0.30 (0.23) | +0.78 (0.56) | +0.58 (0.68) |

The slope is negative in both seasons (−0.07 fitted on 2024, −0.21 on 2025). Out of sample it improves Brier by about 1e-4 with z near −1. Strikeout rate alone does nothing (high-minus-low on bust close+7 minus M0: −1.4 points, z −0.9 in 2024; −0.7, z −0.35 in 2025), so this is not strikeout rate under another name. Within the middle strikeout-rate tercile the CSW contrast is −0.05 point in 2024 (z −0.02) and −6.0 in 2025 (z −2.09).

### 8.4 What a veto would have done

| Test season | NO Over close+7, all games | Dropping the low-CSW tier |
|---|---|---|
| 2024 | 92.2% hit (1,734) | 92.6% (1,137) |
| 2025 | 93.0% hit (1,257) | 94.5% (751) |

A gain of 0.4 to 1.5 points in leg hit rate for a third of the supply. Not enough evidence to change the booster builder. The warning tag stays in shadow.

**Not testable from flat files:** spread boosters (no run-line tail prices on disk), any 2026 game total (finals and closing totals for 2026 are not on disk as JSON or parquet readable here; `legs629_path` holds both starters' as-of CSW for 1,740 games of 2026, ready to join).

---

## 9. Impact by leg class

| Leg class | Does CSW improve realized hit rate or calibration? | Evidence | Action |
|---|---|---|---|
| 90%+ YES legs | No | Brier −0.67e-4, z −1.05 at best; added legs hit 79.5–89.8% | Reject. Select on the mid |
| Protected star floors (96c+) | No | 178 legs at an ask of 96c+ hit 95.5%; tiers flat. No MLB *PROT strikeout series exists | Reject. All K YES legs stay shadow-only |
| Right-tail breakouts / NO ceilings | No | NO 90%+ hits 92.6% vs 93.5% in every tier and every month | Reject. Keep the ban on player NO ceilings |
| Tail-total boosters | Not shown | −2.5 points, pooled z −2.2; forward Brier z −1.13; 2025-heavy | Keep the shadow warning `LOW_C2_TAIL_WARN`. No builder change |
| Spread boosters | Untestable here | No tail spread prices on disk | None |
| Dabble 16-leg accuracy | No | 16-leg proxy slip 23.4% under every ranking | Reject |
| Combo multiplier efficiency | No | $0.96 per $1 at the ask on 3 and 4 legs under mid ranking; CSW ranking within noise | Reject |
| Pre-bet audit | Log only | Section 10 fields | Add the shadow row; no gate reads it |
| Post-mortem audit | Unchanged from CLA-444 | Same-day CSW collapse is variance, not a pre-game cause | No new tag |
| **Non-CSW lead S931-1** | Possibly, for 2+ K floors | 96.5% vs 92.2% mid, 312 starts, z 3.96, post hoc | Shadow only, leash family |

---

## 10. Implementable output

### 10.1 Feature definitions and thresholds

| Name | Definition | Threshold |
|---|---|---|
| `csw_asof` | (called + swinging strikes) / pitches over the pitcher's starts before the game date, same season, shrunk as in CLA-255 | tiers at 0.273721 / 0.289983 |
| `swstr_asof` | swinging strikes / pitches, same window | 0.107911 / 0.125550 |
| `bf_exp` | expected batters faced from recent starts (CLA-255 `bf_exp`) | short leash: < 21.899624 |
| `c2` | mean of the two starters' `csw_asof` | low tier: below the lower tercile cut from all earlier seasons (0.276258 from 2023 to 2025, for 2026 and 2027 use until refreshed) |
| `S931_1` | `bf_exp` < 21.899624 and rung = 2 and pre-game mid ≥ 0.900 and rest ≥ 5 days | tag only |
| `LOW_C2_TAIL_WARN` | game `c2` in the low tier, on any NO Over leg at close+6 or beyond | tag only |
| `p_leg` | the pre-game mid on the leg's side | never adjusted by any field above |

### 10.2 Prototype (Python, not executed in this runner)

```python
CSW_CUTS = (0.273721, 0.289983)
SW_CUTS = (0.107911, 0.125550)
BF_SHORT = 21.899624
C2_LOW_2026 = 0.2762585   # lower tercile of c2 over 2023-2025 games


def tier(x, cuts):
    if x is None:
        return None
    return 0 if x < cuts[0] else (1 if x < cuts[1] else 2)


def k_leg_shadow_row(leg):
    """leg: dict with slate_date, game_pk, pitcher_id, rung, yes_bid, yes_ask,
    csw_asof, swstr_asof, bf_exp, rest_days. Returns one shadow row.
    p_leg is always the mid; no field here changes it."""
    bid, ask = leg["yes_bid"], leg["yes_ask"]
    if bid is None or ask is None:
        return {**leg, "schema": "cla931.mlb01.wf.leg.v1", "action": "LOG_ONLY",
                "tags": ["NO_QUOTE"], "p_leg": None, "stake_usd": 0.0}
    mid_m = round((bid + ask) * 500)          # mid in tenths of a cent
    side = "yes" if mid_m >= 500 else "no"
    p_leg = mid_m / 1000 if side == "yes" else 1 - mid_m / 1000
    tags = []
    short = leg.get("bf_exp") is not None and leg["bf_exp"] < BF_SHORT
    rest_ok = leg.get("rest_days") is not None and leg["rest_days"] >= 5
    if side == "yes" and mid_m >= 900 and leg["rung"] == 2 and short and rest_ok:
        tags.append("S931_1_SHORT_LEASH_2K")
    if side == "no":
        tags.append("K_NO_CEILING_BANNED")
    return {
        "schema": "cla931.mlb01.wf.leg.v1",
        "slate_date": leg["slate_date"], "game_pk": leg["game_pk"],
        "pitcher_id": leg["pitcher_id"], "rung": leg["rung"], "side": side,
        "yes_bid": bid, "yes_ask": ask, "width_c": round((ask - bid) * 100),
        "p_leg": p_leg,
        "csw_asof": leg.get("csw_asof"), "csw_tier": tier(leg.get("csw_asof"), CSW_CUTS),
        "swstr_asof": leg.get("swstr_asof"), "swstr_tier": tier(leg.get("swstr_asof"), SW_CUTS),
        "bf_exp": leg.get("bf_exp"), "short_leash": short,
        "tags": tags,
        "action": "SHADOW_ONLY",              # no MLB *PROT strikeout series exists
        "prot_status": "NO_MLB_PROT_K_SERIES",
        "stake_usd": 0.0,
    }


def total_leg_tags(c2, side, strike_minus_close):
    """Tag for a NO Over tail booster; never blocks, never reprices."""
    if side == "no" and strike_minus_close >= 6 and c2 is not None and c2 < C2_LOW_2026:
        return ["LOW_C2_TAIL_WARN"]
    return []
```

Walk-forward fit (as run in `jq`; pseudocode):

```
for class in (floors mid>=0.85, mid-ladder, ceilings mid<=0.15):
  for test_month in (May..Sep):
    train = legs in class dated before test_month
    a1      = Newton fit of  y ~ sigmoid(logit(mid) + a)            # recal
    (a, b)  = Newton fit of  y ~ sigmoid(logit(mid) + a + b*x)      # one feature
    score test legs: Brier(feature) - Brier(recal), clustered by slate
```

### 10.3 Shadow-output schema `cla931.mlb01.wf.leg.v1`

Suggested path `research/shadow/mlb_csw_shadow.jsonl` (not created). One row per starter per rung per capture, written 60 to 30 minutes before first pitch (CLA-629 timing).

| Field | Type | Note |
|---|---|---|
| `schema` | str | `cla931.mlb01.wf.leg.v1` |
| `capture_ts`, `first_pitch_ts` | int | Unix seconds; `quote_age_min` derived |
| `slate_date`, `game_pk`, `pitcher_id`, `rung`, `side` | | leg key |
| `yes_bid`, `yes_ask`, `width_c`, `p_leg` | float | `p_leg` = mid on the leg's side |
| `csw_asof`, `csw_tier`, `swstr_asof`, `swstr_tier` | float, int | logged, never read by a gate |
| `bf_exp`, `short_leash`, `rest_days` | float, bool, int | |
| `c2`, `c2_tier` | float, int | on game-total rows only |
| `tags` | [str] | `S931_1_SHORT_LEASH_2K`, `LOW_C2_TAIL_WARN`, `K_NO_CEILING_BANNED`, `NO_QUOTE` |
| `action` | str | `SHADOW_ONLY` or `LOG_ONLY` |
| `prot_status` | str | `NO_MLB_PROT_K_SERIES` until a Protected series is listed |
| `stake_usd` | float | always 0 |
| `y`, `realized_k`, `realized_bf` | int | filled at grading |

---

## 11. Promotion criteria

Nothing is promoted. No research change goes into live tickets or model code without Blaine's sign-off.

| Item | Status now | What would move it |
|---|---|---|
| CSW, swinging-strike, called-strike, K-over-CSW as selectors, offsets, vetoes or tie-breaks on any strikeout leg | **Rejected.** Close the family | Nothing planned. Do not queue further CSW selector tests for 2027. Keep logging the raw fields at zero cost |
| S931-1: 2+ K floor, short leash, mid ≥ 90c, rest ≥ 5 | Shadow, leash family | All of: (a) 2027 forward shadow only, definition frozen as in 10.1; (b) n ≥ 250 tagged starts captured 60 to 30 minutes before first pitch; (c) hit − mid ≥ +3.0 points with date-clustered t ≥ 3.0; (d) hit above the ask as well; (e) positive on quotes ≤ 2c wide taken alone; (f) control cell (other leash, 2+ K, mid ≥ 90c) within ±1.5 points of its mid; (g) paper-tested on single contracts first; (h) a Protected strikeout series exists, otherwise it stays unplaceable; (i) Blaine's yes |
| `LOW_C2_TAIL_WARN` on NO Over close+6 and beyond | Shadow warning | 2026 forward test first (1,740 games already have both starters' CSW; needs 2026 closing totals and finals): same sign and pooled three-season t ≥ 3.0 against the M0 price, and a real Kalshi tail quote in place of M0 |
| Ban on strikeout NO ceilings | Supported | No change |

**Power, stated plainly.** S931-1 supplied 312 starts in 2026 (about 1.7 per slate). At a true excess of +4 points, t ≥ 3.0 needs about 270 starts, so one season can decide it. At +3 points it needs about 475, which runs into 2028. The tail warning at its pooled size (−2.5 points) would add about z 1.7 from 2026, giving roughly 2.8 over three seasons: it cannot reach 3.0 on 2026 alone unless the effect is nearer its 2025 size.

---

## 12. Red-team notes, multiple testing and limits (Maya)

- **Look count.** This pass printed about 300 cells: 60 Brier cells, 24 swap rows, 30 ticket rows, 32 tier cells, 56 total-game cells, 27 grid cells, 8 picker results, 7 ask-band cells, 43 flag and leash cells, 18 robustness cells. The CSW family stood at about 450 before, so about 750 now, with no promotion. Bonferroni at 300 looks needs |z| ≥ 3.76; at 750, |z| ≥ 3.99.
- **Largest |z| values:** 4.06 and 3.96 (S931-1, pitcher- and date-clustered), 3.84 and 3.54 (single months of the CLA-444 flag: 33 and 30 legs, all hits), 3.15 and 3.10 (short-leash cells). All are leash cells; none is a CSW contrast. The largest pure-CSW out-of-sample statistic is z −1.05.
- **S931-1 is post hoc.** The rung split was made after the leash margin showed. It is graded on the season in which its parent leads were found, so 2026 gives it no independent confirmation. Its forward-chained relatives score z 1.3 to 2.0, its own forward Brier gain is z −0.34, and its last month is flat.
- **S931-1 conflicts with an earlier reading.** CLA-447 reported the pitcher leash as priced and CLA-496 retired MLB-04 as a veto. Both tested leash as a risk. This is the opposite sign in one price band, so it does not contradict them, but it does mean the family already has many looks of its own that are not counted above.
- **Price-band confinement.** Nothing at 85 to 90c. If 2027 shows the excess only on wide quotes, read it as a mid-versus-ask artefact and drop it.
- **Uncentred z.** The cell z tests a zero mean residual by slate. Pitcher clustering gives the same answer for S931-1 (4.06).
- **Tail totals are graded against M0, not a market quote.** M0 is our parity model. A tail that M0 misprices may be correctly priced on Kalshi.
- **Run-residual model is crude.** A fixed share of the close through five innings; it is a mechanism check, not a price.
- **Push handling.** NO Over at close+k is graded as a loss only when the total exceeds the line, so an integer tie counts as a hit. Kalshi lists half-run strikes, so the effect on rates is small.
- **CSW is foul-tip-inclusive** as stored. Strict CSW still needs a re-pull. Given four nulls, that is not worth a job.
- **Opponent adjustment was not run.** The 2026 starter game table needed for the opponent's as-of strikeout rate is not on disk.
- **No Python ran.** The port in 10.2 is a desk translation.
- **Fees and RFQ haircuts** are excluded from every "gross per $1" figure.

---

## 13. Files

All under `research/claude_architect/reports/CLA-931_scripts/`.

| File | Rows | Content |
|---|---|---|
| `README.md` | | every program body as run, with inputs |
| `l931.jsonl` | 26,076 | 2026 legs (copy of the fields used; the opponent fields are null because no 2026 starter table is on disk) |
| `wf931.jsonl` | 22,328 | 15 fold-coefficient rows plus 22,313 out-of-sample predictions (`p1` recal, `pc`, `ps`, `pcs`, `pk`) |
| `g931.jsonl` | 4,560 | 2023 to 2025 games with `c2`, close, final, M0 tail prices and runs through five |
| `res_a1_brier_bands.jsonl` | 12 | section 3.2 |
| `res_a2_selection_swaps.jsonl` | 24 | section 4 |
| `res_a4_topk.jsonl`, `res_c8_tilt_tickets.jsonl` | 10, 20 | section 7 |
| `res_a5_bucket_tiers.jsonl`, `res_c10_no_ceilings.json` | 4, 1 | section 5 |
| `res_c1_grid_y90.json`, `res_c2_cell_picker.jsonl`, `res_c6_flag_offset_wf.jsonl`, `res_c7_leash.json`, `res_c9_leash_robust.json`, `res_c11_s931_wf.json` | | section 6 |
| `res_b1_totals_tiers.jsonl`, `res_b2_tail_offset_wf.jsonl`, `res_b3_tail_stratified.jsonl` | 2, 24, 2 | section 8 |
