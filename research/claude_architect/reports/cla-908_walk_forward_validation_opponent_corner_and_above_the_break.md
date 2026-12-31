# CLA-908: Walk-forward validation of opponent corner and above-the-break three allowance, pass 4 (catalog item NBA-05)

Claude Architect, Worker 6. Written 2026-12-30, 04:14 to about 04:50 PT. Research only: no production code, database, order, RFQ, daemon or git state was touched. No game with a slate date of 2026-12-27 or later was read (the newest game used is from the Dec 25 slate).

## 1. Verdict

**Reject for promotion, for the fourth time, but for a sharper reason than before.**

Earlier passes said the signal was too small to see. This pass adds a full prior season (1,231 games of 2025-26, 3.6 times the earlier sample) and finds that the signal is real against a box-score baseline, yet it still fails every test that matters for a ticket:

1. **It is real against a box-score baseline.** In a month-by-month walk-forward over 2025-26, adding the opponent three-point allowance index improves the Brier score on 87,676 out-of-sample threes rungs by 1.6 ×10⁻⁴ (t = −3.6). The out-of-sample coefficient is 1.59 ± 0.21 (t = 7.5, standard error clustered by slate date).
2. **It is absent where our YES legs live.** On YES floors the baseline puts at 90% or higher, the index makes the Brier score worse (+2.1 ± 1.0 ×10⁻⁴) and the fitted coefficient has the wrong sign (−2.6 ± 1.8). Floors against the stingiest defences hit 95.3%, against the most permissive 92.5%.
3. **It is present on NO ceilings, which standing orders exclude.** NO ceilings at 90%+ bust 1.2 ± 0.3 points more often against permissive defences (4.4% against 3.2%), positive in all five folds. "No player NO ceiling traps" already keeps these off tickets, so there is nothing to select.
4. **It did not carry into this season.** With every coefficient frozen from 2025-26 and scored on 2026-27 (18,604 rungs), the Brier change is +0.4 ± 1.2 ×10⁻⁴ and the coefficient falls to 0.57 ± 0.40.
5. **Against real prices it adds nothing.** The frozen coefficient applied to 1,729 real Kalshi threes mids makes the Brier score worse in seven of eight cells (overall +2.0 ± 3.4 ×10⁻⁴). The residual coefficient after the mid is −0.26 ± 1.36; after the sportsbook consensus ladder it is −0.94 ± 1.11, which is 2.2 standard errors below the box-score value.
6. **It does not move game-total or margin tails.** Over 1,076 games of 2025-26, with no market line to hide behind, the share of games finishing 25 or more points over expectation is 9.8%, 8.6% and 8.4% across terciles of defensive three-point allowance.

About 280 comparisons were run in this pass. None is promoted. No stake, leg-selection, gate or sizing change is proposed. Dollars moved by this report: $0.

One earlier claim is corrected: CLA-142 reported that threes *made* against a defence do not carry over (0.05 ± 0.16). On the full season they do (0.62 ± 0.08), entirely through attempt volume. The 2026-27 figure is still 0.11 ± 0.14, so the two seasons disagree (section 4.2).

## 2. What this pass adds

Six earlier reports cover this topic: CLA-142 (walk-forward), CLA-232 (prototype), CLA-327 (leg rules), CLA-421 (post-mortem), CLA-513 (cross-sport), CLA-606 (live and sharp markets). All used 2026-27 only, 344 games. This pass does not repeat them. New here:

| New element | Why it matters |
|---|---|
| Full 2025-26 season rebuilt from play text (1,231 games, 22,207 player-games with as-of features) | Enough data to tell "no signal" from "small signal" |
| A text-distance corner proxy, checked against shot coordinates | The prior-season files carry no coordinates |
| Cross-season test: fit on 2025-26, freeze, score 2026-27 | First test on this topic with no parameter fitted inside the test window |
| Frozen coefficient applied to real Kalshi mids and to sportsbook ladders | Separates "real" from "unpriced" |
| Line-free tail-total and margin test on 1,076 games | Upper bound on any tail-total booster use |
| Coefficient estimated separately by probability region | Shows where the signal sits (middle rungs and NO side) and where it does not (YES floors at 90%+) |

Many sibling extracts named in earlier reports are no longer on disk (`g142.jsonl`, `feat142.jsonl`, `legs232.jsonl`, `tl421b.jsonl`, `nba_panel_box.jsonl`). Everything here was rebuilt from raw files, except the real-leg and sportsbook panels from `CLA-606_scripts/` and the Dabble panel from `CLA-421_scripts/`.

## 3. Data and method

### 3.1 Terms

- **Corner three / above-the-break three:** a three-point attempt from the straight section of the line near the baseline, or from anywhere else behind the arc.
- **Allowance:** what a defence gives up. "Frequency allowed" is the share of opponents' field-goal attempts that are threes from a zone.
- **As-of:** computed only from games that finished before the game being predicted.
- **Flat index:** natural log of the opponent's as-of three-point frequency allowed divided by the league's as-of frequency.
- **Zone index:** the same, with corner and above-the-break frequencies weighted by the player's own corner share over his last 20 games (shrunk toward the league share).
- **Zone class:** HI if the zone index is at least +0.03, LO if at most −0.03, MID otherwise (the CLA-421 thresholds). HI means a permissive opponent.
- **Rung:** a made-threes threshold k, from 1 to 6. A YES floor is "at least k"; a NO ceiling is "fewer than k".
- **Baseline:** a four-term logistic model of P(threes ≥ k) from the player's own last-20 mean only. It has no minutes, injury or price input.
- **ΔBrier:** Brier score of an arm minus Brier score of its reference, in units of 10⁻⁴. Negative is better. The ± is a standard error clustered by slate date.

### 3.2 Sources

All read with inline `jq`. Python was refused in this session, so nothing here ran in Python.

| Source | Use | Size |
|---|---|---|
| `data/nba_factors/summary_slim/*.json` | 2025-26 play text with listed shot distance, team, players, score | 1,231 games, October 2025 to Apr 13 2026 (1,237 files less 2 from October 2026 and 4 All-Star-format games) |
| `data/raw/nba_v2/summary/*.json` | 2026-27 play text plus shot coordinates | 344 games, Oct 20 to Dec 25 2026 |
| `CLA-606_scripts/legs606_book.jsonl` | Real tracked Kalshi threes legs with bid, ask, mid, result and coordinate zone index | 2,150 legs, Dec 16 to 25; 1,729 with a two-sided quote at most 5c wide |
| `CLA-606_scripts/oa_threes.jsonl` | Sportsbook no-vig consensus threes ladders about 5 minutes before tip | 656 player-events joined, 4,456 rungs, 56 games |
| `CLA-421_scripts/dabble421.jsonl` | Graded Dabble threes legs with as-of zone index | 137 legs with features, 21 dates |

### 3.3 Zone classification without coordinates

The 2025-26 files have no shot coordinates, only text such as "makes 23-foot three point jumper". Two rules were built on 2026-27, where both exist, then applied to 2025-26.

**Is it a three?** The text says "three point", or the listed distance is 23 ft or more and the text does not say "two point". The second clause is needed because about 11% of three-point attempts are worded as "26-foot running jump shot" with no "three point".

| Check on 2026-27 (truth = the feed's three-point flag) | Value |
|---|---:|
| Attempts correctly detected | 25,339 |
| False detections | 49 (precision 99.8%) |
| Missed (no distance in the text, mostly heaves and running pull-ups) | 867 (recall 96.7%) |
| Player makes from text / box-score makes | 9,173 / 9,193 (99.8%) |

**Corner or above the break?** Each attempt gets a corner weight from its listed distance:

| Listed distance | Attempts | Corner by coordinates | Corner weight used |
|---|---:|---:|---:|
| 22 ft or less | 964 | 964 | 1.000 |
| 23 ft | 3,853 | 3,709 | 0.963 |
| 24 ft | 5,523 | 2,033 | 0.368 |
| 25 ft | 7,275 | 273 | 0.0375 |
| 26 to 34 ft | 7,696 | 12 | 0.0016 |
| 35 ft or more | 55 | 0 (39 heaves) | 0, and 0.709 dropped as heaves |
| No distance | 22 | 15 | 0.68 |

Proxy quality, 30 teams of 2026-27: correlation between proxy and coordinate corner frequency allowed is **0.72**, above the break **0.81**. Per team-game the correlations are 0.79 and 0.91. The all-three frequency does not depend on the split, so the flat index is unaffected by proxy error.

Caveat: listed distances are distributed differently in the two seasons (the 24 ft bucket is 13.1% of attempts in 2025-26 and 21.8% in 2026-27). The implied league corner share still agrees (27.0% against 27.6%), but the corner split in 2025-26 is the weaker half of this analysis. Section 4.3 shows the conclusions do not rest on it.

### 3.4 Features, model and folds

- **Opponent state:** sums over the opponent's earlier games in the same season of field-goal attempts, corner and above-the-break attempts and makes allowed. Needs 8 or more earlier games.
- **League state:** the same sums over all team-games on earlier slate dates.
- **Player state:** last 20 games in which the player appeared; mean threes made (`mu`), attempts per game (`a3`), shrunk corner share `cs = (corner + 2.76) / (corner + above + 10)`. Needs 8 or more earlier games and `a3 ≥ 1.5`.
- **Four features, each tested alone:** flat index; zone index; makes index (zone attempts × raw accuracy allowed); threes made allowed per game relative to league.
- **Baseline:** logit P(y ≥ k) = w · [1, z, z², ln(mu + 1) − 1] with z = (k − 0.5 − mu) / √(mu + 1); rungs with |z| < 4; ridge 0.5; six Newton steps.
- **Feature arms:** the baseline is held fixed and one coefficient is fitted on the feature as an offset (five Newton steps). This is slightly conservative compared with a joint refit.
- **Folds 1 to 5 (inside 2025-26):** test month December, January, February, March, April; train on every earlier slate of that season.
- **Fold 6 (cross-season):** train on all of 2025-26, freeze, score 2026-27.

Point-in-time guards: opponent and player blocks use strictly earlier games; league sums use strictly earlier slate dates; every fold trains only on earlier dates. The corner weights come from 2026-27 geometry and contain no outcome information.

## 4. Results

### 4.1 Coefficients by fold

| Fold | Train rungs | Test rungs | Flat | Zone | Makes index | Makes per game |
|---|---:|---:|---:|---:|---:|---:|
| 1 (test Dec 2025) | 14,249 | 18,136 | 1.16 | 1.29 | 0.63 | 0.57 |
| 2 (Jan 2026) | 32,385 | 22,159 | 1.53 | 1.59 | 0.73 | 0.88 |
| 3 (Feb) | 54,544 | 15,837 | 1.69 | 1.69 | 0.95 | 1.17 |
| 4 (Mar) | 70,381 | 22,928 | 1.49 | 1.51 | 0.85 | 1.09 |
| 5 (Apr) | 93,309 | 8,616 | 1.49 | 1.51 | 0.94 | 1.16 |
| 6 (all 2025-26 → 2026-27) | 101,925 | 18,604 | 1.50 | 1.51 | 0.97 | 1.21 |

The coefficient is stable from fold 2 on. Size: the zone index has a standard deviation of 0.058, so one standard deviation is worth 0.09 on the logit scale. That is about 2.2 points of probability at 50%, and 0.6 points at 93%.

### 4.2 Carry-over of a defence's allowance into its next game

Slope of tonight's deviation on the defence's as-of deviation, with the offence's own deviation as a control. Both teams need 10 or more earlier games.

| Quantity | 2025-26 (2,152 team-games, 146 dates) | 2026-27 (376 team-games, 30 dates) | CLA-142 |
|---|---:|---:|---:|
| Corner frequency allowed | 0.69 ± 0.07 | 0.58 ± 0.09 | 0.66 |
| Above-the-break frequency allowed | 0.71 ± 0.06 | 0.53 ± 0.09 | 0.55 |
| All-three frequency allowed | 0.71 ± 0.06 | 0.62 ± 0.10 | 0.61 |
| Corner accuracy allowed | −0.16 ± 0.16 | −0.22 ± 0.20 | −0.26 |
| Above-the-break accuracy allowed | 0.10 ± 0.16 | −0.23 ± 0.16 | −0.06 |
| Threes attempted against, per game | 0.72 ± 0.06 | 0.51 ± 0.14 | n/a |
| **Threes made against, per game** | **0.62 ± 0.08** | 0.11 ± 0.14 | 0.05 ± 0.16 |

- Attempt frequency carries over in both seasons. Accuracy does not, in either.
- Threes made against per game carries over strongly in 2025-26 and not in 2026-27. The gap between seasons is 3.2 standard errors on this specification.
- It is not a stage-of-season effect: within 2025-26 the makes slope (single-regressor form) is 0.56 ± 0.13 when the defence has 10 to 30 earlier games, 0.66 ± 0.14 at 31 to 55 and 0.69 ± 0.14 later.
- Scale: defences differ by about 0.99 made threes per game (one standard deviation). At a slope of 0.62, a one-SD permissive defence adds about 0.6 made threes to an opponent that averages 13.2, or 4.6%.

### 4.3 Walk-forward inside 2025-26 (folds 1 to 5)

87,676 out-of-sample rungs, 125 slate dates, 414 players, 14,764 player-games.

**ΔBrier against the baseline**

| Region (by baseline probability) | Rungs | Leg-side hit rate | Baseline says | Flat | Zone | Makes index | Makes per game |
|---|---:|---:|---:|---:|---:|---:|---:|
| All rungs | 87,676 | n/a | n/a | −1.50 ± 0.41 | **−1.61 ± 0.44** | −1.09 ± 0.31 | −1.71 ± 0.39 |
| YES floor ≥ 90% | 967 | 92.9% | 92.2% | +1.53 ± 0.97 | **+2.11 ± 1.00** | +1.24 ± 0.64 | +0.59 ± 0.75 |
| YES floor 85 to 90% | 1,644 | 88.8% | 87.4% | −0.26 ± 1.34 | +0.10 ± 1.42 | +0.74 ± 0.91 | +0.33 ± 1.05 |
| NO ceiling ≥ 90% | 39,160 | 96.4% | 96.6% | −0.18 ± 0.09 | −0.18 ± 0.10 | −0.10 ± 0.07 | −0.16 ± 0.08 |
| NO ceiling 85 to 90% | 6,327 | 87.3% | 87.7% | −1.55 ± 0.71 | −1.79 ± 0.75 | −1.36 ± 0.52 | −1.62 ± 0.60 |

**Leg-side hit rate by zone class** (gap = hit rate minus baseline, in points)

| Region | LO (stingy opponent) | MID | HI (permissive opponent) |
|---|---|---|---|
| YES floor ≥ 90% | 297 legs, 95.3% (+3.0 ± 1.2) | 376, 91.2% (−1.0 ± 1.5) | 294, 92.5% (+0.4 ± 1.6) |
| YES floor 85 to 90% | 484, 88.8% (+1.5 ± 1.4) | 652, 87.4% (+0.1 ± 1.2) | 508, 90.6% (+3.1 ± 1.3) |
| NO ceiling ≥ 90% | 12,041, 96.8% (+0.24 ± 0.21) | 15,518, 96.6% (−0.01 ± 0.21) | 11,601, 95.6% (−0.95 ± 0.25) |
| NO ceiling 85 to 90% | 1,958, 88.9% (+1.2 ± 0.7) | 2,477, 87.7% (0.0 ± 0.6) | 1,892, 85.2% (−2.5 ± 0.7) |

**Coefficient the out-of-sample data ask for, by region**

| Region | 2025-26 folds 1 to 5 | 2026-27 fold 6 |
|---|---:|---:|
| All rungs, zone index | 1.59 ± 0.21 | 0.57 ± 0.40 |
| All rungs, flat index | 1.61 ± 0.22 | 0.62 ± 0.37 |
| YES floor ≥ 90% | **−2.56 ± 1.83** | 2.39 ± 4.71 |
| YES floor 85 to 90% | 0.70 ± 1.13 | 1.24 ± 2.57 |
| YES 70 to 85% | 1.23 ± 0.48 | −0.59 ± 0.93 |
| Middle rungs, 30 to 70% | 1.61 ± 0.24 | 0.51 ± 0.47 |
| NO ceiling 85 to 90% | 2.30 ± 0.63 | −0.06 ± 1.44 |
| NO ceiling ≥ 90% | 2.17 ± 0.59 | 0.54 ± 1.18 |
| NO ceiling ≥ 95% | 2.42 ± 0.84 | −0.96 ± 1.76 |

**HI minus LO on NO ceilings at 90%+ (difference in bust rate, points)**

| Cut | Rungs | LO / MID / HI bust rate | HI − LO |
|---|---:|---|---:|
| All NO ≥ 90% | 39,160 | 3.2% / 3.5% / 4.4% | +1.19 ± 0.31 |
| Fold 1 / 2 / 3 / 4 / 5 | | | +1.69 ± 0.63 / +1.73 ± 0.64 / +0.25 ± 0.76 / +0.77 ± 0.60 / +1.53 ± 0.67 |
| Rung 3+ | 3,840 | 6.8% / 7.8% / 7.5% | +0.6 ± 1.1 |
| Rung 4+ | 9,321 | 4.3% / 4.6% / 6.3% | +2.0 ± 0.6 |
| Rung 5+ | 12,587 | 2.7% / 3.2% / 4.1% | +1.5 ± 0.4 |
| Rung 6+ | 13,376 | 1.8% / 1.6% / 2.4% | +0.6 ± 0.3 |
| Middle rungs, 30 to 70% (for scale) | 20,710 | | +6.4 ± 0.9 |

**Does it change which legs clear 90%?** Legs the zone arm lifts above 0.90 against legs it pushes below:

| Side | Added by the zone arm | Dropped by the zone arm |
|---|---|---|
| YES floors | 89 legs, 92.1% hit | 96 legs, 92.7% hit |
| NO ceilings | 541 legs, 89.5% hit | 451 legs, 89.4% hit |

The added and dropped sets hit at the same rate. The index reorders legs near the line without improving the set.

**Zone weighting against the flat index.** Paired ΔBrier, zone minus flat: −0.11 ± 0.13 on all rungs and −0.43 ± 0.32 for corner specialists (corner share 0.35 or more, 24,097 rungs). Corner and above-the-break weighting adds nothing measurable over a single all-threes index, as CLA-067 and CLA-142 found. Any future use should be the flat index, which also avoids the proxy error of section 3.3.

Reading of 4.3: the signal lives in the middle of the distribution and on the NO side. At a YES floor of 90%+, the player needs one or two makes from a large number of attempts, and a 4% change in attempt volume barely moves that. The YES 90%+ sample is thin (967 rungs) because a baseline without minutes rarely reaches 0.90, so "absent" here means "bounded at roughly ±3.6 on the coefficient", not "proved zero".

### 4.4 Cross-season test, coefficients frozen from 2025-26 (fold 6)

18,604 rungs of 2026-27, 35 slate dates, 297 players.

| Region | Rungs | Leg-side hit rate | Baseline says | Flat | Zone | Makes index | Makes per game |
|---|---:|---:|---:|---:|---:|---:|---:|
| All rungs | 18,604 | n/a | n/a | +0.15 ± 1.05 | +0.42 ± 1.17 | **+2.52 ± 1.03** | **+3.02 ± 1.16** |
| YES floor ≥ 90% | 191 | 93.2% | 93.0% | −1.63 ± 3.35 | −1.64 ± 3.27 | −0.53 ± 2.67 | −0.18 ± 3.36 |
| YES floor 85 to 90% | 298 | 91.6% | 87.3% | −1.90 ± 4.47 | −0.95 ± 4.40 | −1.29 ± 3.29 | −3.69 ± 3.86 |
| NO ceiling ≥ 90% | 8,143 | 96.2% | 96.5% | 0.00 ± 0.25 | −0.02 ± 0.27 | +0.31 ± 0.23 | +0.33 ± 0.26 |
| NO ceiling 85 to 90% | 1,370 | 85.6% | 87.7% | +1.25 ± 2.16 | +1.01 ± 2.33 | +1.56 ± 1.82 | +2.47 ± 2.03 |

| Zone class, 2026-27 | LO | MID | HI |
|---|---|---|---|
| YES floor ≥ 90% | 66 legs, 92.4% (−0.3 ± 3.1) | 68, 92.6% (−0.4 ± 3.3) | 57, 94.7% (+1.6 ± 2.9) |
| NO ceiling ≥ 90% | 2,840, 96.4% (0.0 ± 0.4) | 3,195, 96.3% (−0.1 ± 0.4) | 2,108, 95.7% (−0.7 ± 0.7) |
| NO ceiling 85 to 90% | 467, 85.2% (−2.5 ± 1.8) | 542, 85.8% (−1.9 ± 1.6) | 361, 85.9% (−1.8 ± 1.6) |

- The attempt-based arms neither help nor hurt this season. Both makes-based arms make the forecast significantly worse (t = 2.4 and 2.6), which matches the missing makes carry-over in 4.2.
- HI minus LO on NO ceilings at 90%+ keeps its sign (+0.7 ± 0.7 points) but is no longer distinguishable from zero. In the middle rungs it falls from +6.4 ± 0.9 to +0.3 ± 2.0.
- Swaps at 0.90: YES 13 added (92.3%) against 13 dropped (84.6%); NO 124 added (87.1%) against 114 dropped (86.8%).
- The frozen coefficient (1.51) and this season's own estimate (0.57 ± 0.40) differ by 2.4 standard errors (2.3 when the 2025-26 estimate's own error is included). Either the effect is weaker this season or 2025-26 overstated it. A precision-weighted pool of the two seasons gives 1.36 ± 0.19.

### 4.5 Real Kalshi threes legs, frozen coefficient applied to the mid

Adjusted probability = sigmoid(logit(mid) + s · β · zone index), with s = +1 for YES and −1 for NO. Nothing is fitted in this window. 1,729 legs with a two-sided quote at most 5c wide, Dec 16 to 25, 7 slates, 122 team-game clusters.

| Cell | Legs | Hit | Mid | ΔBrier vs mid, β = 0.5 | β = 1.0 | β = 1.514 (frozen) |
|---|---:|---:|---:|---:|---:|---:|
| All | 1,729 | 83.8% | 0.827 | +0.23 ± 1.10 | +0.89 ± 2.22 | +2.01 ± 3.39 |
| YES, all | 552 | 82.6% | 0.806 | +0.97 ± 1.88 | +2.45 ± 3.74 | +4.50 ± 5.65 |
| NO, all | 1,177 | 84.4% | 0.837 | −0.11 ± 1.16 | +0.16 ± 2.35 | +0.84 ± 3.59 |
| YES, mid ≥ 0.85 | 184 | 92.4% | 0.891 | +1.79 ± 1.90 | +3.75 ± 3.75 | +5.94 ± 5.60 |
| YES plain series, mid ≥ 0.90 | 72 | 93.1% | 0.917 | +0.06 ± 0.61 | +0.24 ± 1.21 | +0.56 ± 1.82 |
| NO, mid ≥ 0.90 | 355 | 94.9% | 0.932 | +0.46 ± 0.68 | +1.02 ± 1.36 | +1.69 ± 2.06 |
| NO, mid 0.85 to 0.90 | 255 | 89.8% | 0.875 | −0.56 ± 1.48 | −0.91 ± 2.98 | −1.03 ± 4.53 |
| Either side, mid 0.30 to 0.70 | 111 | 63.1% | 0.654 | +0.97 ± 6.44 | +3.08 ± 12.8 | +6.43 ± 19.3 |

**Hit rate by signed zone class** (FAV = the opponent's allowance favours the leg's side)

| Cell | UNFAV | MID | FAV |
|---|---|---|---|
| YES, mid ≥ 0.85 | 39 legs, mid 0.884, hit 97.4% (+9.0 ± 2.5) | 92, 0.894, 93.5% (+4.1 ± 2.9) | 53, 0.889, 86.8% (−2.1 ± 5.8) |
| NO, mid ≥ 0.90 | 92, 0.930, 96.7% (+3.7 ± 2.4) | 144, 0.932, 96.5% (+3.3 ± 1.5) | 119, 0.935, 91.6% (−1.9 ± 2.6) |
| NO, mid 0.85 to 0.90 | 71, 0.875, 87.3% (−0.1 ± 3.6) | 126, 0.875, 92.1% (+4.5 ± 2.4) | 58, 0.875, 87.9% (+0.5 ± 4.5) |
| All legs | 450, 0.824, 84.0% (+1.7 ± 1.8) | 808, 0.823, 83.9% (+1.6 ± 1.4) | 471, 0.837, 83.4% (−0.3 ± 2.0) |

**Residual coefficient after the mid** (what the legs themselves ask for on top of the price): all −0.26 ± 1.36; YES −1.00 ± 1.97; NO +0.13 ± 1.54; mid ≥ 0.85 −1.29 ± 2.41; mid ≥ 0.90 −1.98 ± 2.85 (427 legs).

**Protected threes floors** (`KXNBA3PTPROT`, 102 legs, Dec 21 to 25, ask only on file): hit 87.3% against a mean ask of 0.871. By opponent class: LO 20 legs, 90.0% (ask 0.849); MID 61, 88.5% (0.875); HI 21, 81.0% (0.881). 100 of the 102 were priced under 96c.

- In the YES ≥ 0.85, NO ≥ 0.90 and Protected cells, the legs the index calls favoured hit *less* often than the ones it calls unfavoured. (The NO 0.85 to 0.90 cell shows no ordering.) This is the same pattern CLA-606 registered as F-606b and CLA-421 called a sign disagreement. It rests on the same seven slates, so it is one observation, not three.
- The panel cannot separate "fully priced" (residual 0) from "unpriced at box strength" (residual 1.5): the estimate −0.26 ± 1.36 is 1.3 standard errors from 1.5. What it does show is that applying the adjustment costs accuracy on average and never helps beyond noise.

### 4.6 Sportsbook consensus ladder

Same test against the no-vig consensus of up to 10 books about five minutes before tip. 4,456 rungs, 656 player-events, 56 games, 8 slates (Dec 15 to 25). The feature here is this pass's own as-of zone index.

| Cell | Rungs | Residual coefficient after the book price |
|---|---:|---:|
| All rungs | 4,456 | −0.94 ± 1.11 |
| Book probability 0.30 to 0.70 | 964 | −1.18 ± 1.29 |
| Main line only | 637 | −0.97 ± 1.52 |
| Book probability ≥ 0.85 | 243 | −6.1 ± 4.0 |
| Book probability ≤ 0.15 | 2,220 | +0.39 ± 1.77 |

ΔBrier against the book from adding the frozen coefficient: +4.24 ± 2.77 (β = 1.514), +1.19 ± 1.03 (β = 0.57), +11.3 ± 8.1 in the 0.30 to 0.70 range.

| Main-line "over" rate by zone class | LO | MID | HI |
|---|---|---|---|
| Main line | 193 lines, 48.7% (book 48.1%) | 306, 49.7% (48.8%) | 138, 47.1% (48.8%) |
| Any rung priced 0.30 to 0.70 | 278, 48.9% (48.2%) | 465, 50.1% (47.5%) | 221, 44.8% (46.9%) |

The residual is 2.2 standard errors below the box-score coefficient. Against a box baseline, permissive opponents add 6.4 points to middle-rung "over" rates; against the book they add nothing (HI minus LO is −4.1 points raw and −2.8 after the book's own probabilities; wrong sign, within noise). The books already carry the matchup, and CLA-606 showed the Kalshi mid is at least as accurate as the books on these legs.

### 4.7 Game-total and margin tails, no market line

For each game: residual = final total minus an as-of expectation (each team's scoring average plus the opponent's points allowed, less the league average). The driver is the two defences' summed three-point frequency excess, in points of field-goal attempts. A line-free test is an upper bound: if the allowance does not move the tails before the market's total is taken into account, it cannot do so afterwards.

2025-26, 1,076 games with both teams past 10 games (residual mean −1.2, SD 19.3):

| Tercile of defensive three-point allowance | Games | Residual SD | ≥ +20 | ≥ +25 | ≤ −20 | ≤ −25 | Margin miss ≥ 20 |
|---|---:|---:|---:|---:|---:|---:|---:|
| LO (−3.5) | 358 | 19.7 | 15.4% | 9.8% | 15.4% | 10.6% | 17.3% |
| MID (−0.1) | 359 | 19.1 | 11.4% | 8.6% | 16.4% | 9.7% | 21.4% |
| HI (+3.6) | 359 | 19.0 | 13.1% | 8.4% | 17.3% | 10.6% | 15.6% |

| Slope (date-clustered) | 2025-26 | 2026-27 (188 games) |
|---|---:|---:|
| Total residual on frequency excess (points per point) | −0.15 ± 0.17 | +0.68 ± 0.33 |
| Absolute total residual on frequency excess | +0.03 ± 0.11 | −0.41 ± 0.24 |
| Total residual on threes-made-allowed excess (points per make) | −0.50 ± 0.42 | +0.01 ± 1.09 |
| Absolute total residual on combined three-point environment | +0.04 ± 0.06 | −0.16 ± 0.13 |
| Absolute margin residual on combined environment | +0.04 ± 0.05 | −0.02 ± 0.10 |
| Combined made threes on threes-made-allowed excess | +0.52 ± 0.13 | +0.58 ± 0.21 |

- Permissive defences do produce more made threes in the game (+0.52 ± 0.13 per allowed make), but that does not show up in total points or in the width of the total or margin distributions.
- The one nominal 2026-27 cell (+0.68 ± 0.33, 30 dates) has the opposite sign in the season with six times the games.
- No use for tail-total or spread boosters, on either tail.

### 4.8 Dabble threes legs

137 graded threes legs with as-of features (108 "less", 29 "more", 21 dates): hit 59.1% against a mean slip probability of 0.632. Brier 0.2433 unadjusted and 0.2438 with the frozen coefficient. By signed class: UNFAV 49 legs, 55.1%; MID 56, 60.7%; FAV 32, 62.5%. The spread of +7.4 ± 11.1 points has the right sign and the size the box-score middle-rung result predicts, but section 4.6 says book main lines, which Dabble lines follow, already contain it. Registered as shadow hypothesis H-908a (section 7.4), nothing more.

## 5. What it means for each leg class

| Use | Finding | Decision |
|---|---|---|
| Protected star floors (`*PROT` YES at 90%+) | Wrong-signed against the box baseline (−2.6 ± 1.8), wrong-signed on 102 real Protected legs (HI 81.0% against LO 90.0%) | No veto, no boost. The 96c+ rule from earlier briefs is untouched |
| Right-tail breakouts / NO ceilings | Real against the box baseline (+1.2 ± 0.3 points of bust rate, HI against LO); not visible against real mids (favoured NO ceilings hit 91.6%, unfavoured 96.7%) | Standing orders already exclude player NO ceilings. Shadow tag only |
| Independent tail-total and spread boosters | No effect on either tail in 1,076 games | Reject |
| Dabble 16-leg accuracy | Right sign, +7.4 ± 11.1 points on 137 legs; book lines show no residual | Shadow hypothesis H-908a; no change to slip building |
| Combo multiplier efficiency | Upper bound if the full box effect existed at 93c floors and were unpriced: +0.6 points per leg, a 10-leg ticket from 48.4% to 51.6%. Measured effect on those floors: none | No change |
| Pre-bet audit | The flat index is cheap to compute as-of | Log it as an information tag; it never blocks or passes a leg |
| Post-mortem audit | A missed YES floor against a stingy defence is not explained by the matchup (those floors hit *more* often) | Do not use "tough three-point defence" as a failure cause; CLA-421 reached the same conclusion from ticket autopsies |

## 6. Why a forward test cannot rescue it this season

- Per-leg effect at a 93c leg, one standard deviation of the index: 0.59 points at the 2025-26 coefficient, 0.22 points at this season's.
- The residual coefficient on real legs has a standard error of 1.36 from 1,729 legs over 7 slates.
- To see a coefficient of 1.5 at t = 3 the standard error must fall to 0.5: about 12,800 two-sided threes legs, or roughly 52 slates like these.
- To see this season's 0.57 at t = 3: about 88,000 legs, or roughly 360 slates, which is two full seasons.
- The sportsbook test already puts the unpriced share at 2.2 standard errors below full strength.

The promotion bar (forward t ≥ 3.0 on real fees) is therefore out of reach before the 2026-27 season ends unless the effect is both at full box strength and unpriced, which sections 4.4 to 4.6 argue against.

## 7. Implementable output

### 7.1 Feature definition (flat index, recommended form)

```
is_three(play)    = text contains "three point"
                    OR (listed_distance_ft >= 23 AND text lacks "two point")
                    ; free throws excluded; attempts with distance >= 35 ft weighted 0.291
D(team, t)        = sums over the team's games finished before t, same season:
                    fga_allowed, tpa_allowed
L(t)              = the same sums over all team-games on slate dates before t
flat_idx          = ln( (D.tpa_allowed / D.fga_allowed) / (L.tpa / L.fga) )
status            = "OK" if opponent has >= 8 earlier games else "THIN"
class             = HI if flat_idx >= +0.03 ; LO if flat_idx <= -0.03 ; else MID
```

Optional zone form (no measured gain over flat): corner weight by listed distance {≤22: 1.0, 23: 0.963, 24: 0.368, 25: 0.0375, 26–34: 0.0016, none: 0.68}; `cs = (corner + 2.76) / (corner + above + 10)` over the player's last 20 games; `zone_idx = ln(cs · idx_corner + (1 − cs) · idx_above)`. Where shot coordinates exist, use them instead (corner when y ≤ 9 ft from the baseline, CLA-142 section 3.2).

### 7.2 Frozen shadow coefficients

| Leg region | Shadow coefficient | Source |
|---|---:|---|
| YES floor, price or model ≥ 0.85 | 0 | −2.56 ± 1.83 and 0.70 ± 1.13; wrong-signed on real legs |
| NO ceiling ≥ 0.85 | 1.36 (logged, never applied) | pooled two-season estimate 1.36 ± 0.19; NO region 2.2 ± 0.6 in 2025-26, 0.5 ± 1.2 in 2026-27 |
| Middle rungs 0.30 to 0.70 (Dabble range) | 1.36 (logged, never applied) | 1.61 ± 0.24 in 2025-26, 0.51 ± 0.47 in 2026-27 |

### 7.3 Pseudocode for the shadow writer

```
for leg in candidate_nba_threes_legs(slate):
    opp   = opponent_team(leg)
    state = asof_defence_state(opp, before=leg.tip_time)      # section 7.1
    if state.games < 8:
        emit(leg, status="THIN", flat_idx=None, cls="NA"); continue
    idx  = log((state.tpa / state.fga) / (league.tpa / league.fga))
    cls  = "HI" if idx >= 0.03 else "LO" if idx <= -0.03 else "MID"
    s    = +1 if leg.side == "yes" else -1
    beta = 0.0 if (leg.side == "yes" and leg.mid >= 0.85) else 1.36
    p_shadow = sigmoid(logit(leg.mid) + s * beta * idx)       # logged only
    emit(leg, status="OK", flat_idx=idx, cls=cls,
         signed_cls=("FAV" if s*idx >= 0.03 else "UNFAV" if s*idx <= -0.03 else "MID"),
         p_mid=leg.mid, p_shadow=p_shadow)
# The writer never returns a pass/fail value and is not imported by any gate.
```

### 7.4 Shadow output schema `cla908.nba05_wf4.v1`

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla908.nba05_wf4.v1` |
| `slate_date` | date | Pacific slate date |
| `asof_utc` | timestamp | Time the state was computed; must precede tip |
| `ticker`, `side` | string | Kalshi market and side, or `dabble:<player>:<line>` |
| `series_protected` | bool | True for `*PROT` series |
| `player`, `team`, `opp` | string | |
| `rung_k` | int | Threes threshold |
| `bid`, `ask`, `mid` | number | Quote at `asof_utc`; `mid` null if one-sided |
| `opp_games` | int | Opponent games in the state |
| `flat_idx`, `zone_idx` | number | Section 7.1; null when `status` is `THIN` |
| `cls`, `signed_cls` | string | HI / MID / LO / NA and FAV / MID / UNFAV / NA |
| `beta_used`, `p_shadow` | number | Section 7.2; informational |
| `status` | string | OK / THIN / NO_QUOTE |
| `result` | int or null | Filled at grading; never read by any pre-bet step |
| `hypothesis` | string | `H-908a`, `H-908b` or empty |

Registered shadow hypotheses (each counts as one look when graded):

- **H-908a (Dabble):** threes legs whose signed class is FAV out-hit UNFAV legs. Pass mark: difference ≥ 5 points with t ≥ 3.0 on at least 800 graded legs per arm. Current: +7.4 ± 11.1 on 32 and 49 legs.
- **H-908b (sign reversal on priced floors):** YES threes floors at mid ≥ 0.85 against LO-class opponents out-hit their mid. This merges CLA-606's F-606b and CLA-421's F-421a; it is not a new look. Pass mark: +4 points against the mid with t ≥ 3.0 on at least 300 legs from slates after Dec 26, clustered by team-game. Current, same data as F-606b: +9.0 ± 2.5 on 39 legs.

### 7.5 Promotion criteria and kill rule

Promotion (all required, then Blaine's sign-off):

1. Forward t ≥ 3.0 against the Kalshi mid at real fees, on slates after the shadow writer starts, clustered by team-game.
2. Same sign in both the Protected and the plain series, and in at least two calendar months.
3. Paper-tested on single contracts first; every graded version entered in the multiple-testing ledger; the Dec 27+ holdout stays sealed until then.
4. Survives a continuous control for the mid and for quote width (CLA-069's lesson: a tercile contrast is not enough).

Kill rule: if the pooled real-leg residual coefficient is still within one standard error of zero after 6,000 graded two-sided threes legs, stop logging and mark the family closed.

## 8. Multiple-testing ledger

| Pass | Looks | Promoted |
|---|---:|---:|
| CLA-142 | about 180 | 0 |
| CLA-421 | 114 | 0 |
| CLA-606 | about 150 | 0 |
| CLA-232, CLA-327, CLA-513 | not restated here; see those reports | 0 |
| **CLA-908 (this pass)** | **about 280** | **0** |

With 280 looks the Bonferroni threshold is |t| ≥ 3.7. Cells that clear it are all box-score facts, not price edges: attempt-frequency carry-over (t from 9 to 13), makes carry-over in 2025-26 (t = 7.8), the all-rung coefficient (t = 7.5), the middle-rung HI − LO contrast (t = 7.1), the NO-ceiling contrasts (t = 3.8), the all-rung Brier gain of the makes-per-game arm (t = −4.4). The zone arm's all-rung Brier gain (t = −3.6) sits just under the line. The largest cell against a real price is the wrong-signed YES result in 4.5 (t = 3.6, shared with F-606b), below the threshold.

Hypothesis-family status for `hypothesis_families.jsonl` (not written by this worker): NBA-05 opponent zone allowance: real against box baseline, priced against book and mid, closed for promotion; two shadow hypotheses open.

## 9. Limits of this pass

- **No Python.** Every number came from inline `jq`. The programs are saved verbatim in `CLA-908_scripts/README.md`; they were not re-run from that file.
- **Baseline without minutes, injuries or price.** A gain against it is necessary for an edge, not sufficient. This is why sections 4.5 and 4.6 exist.
- **Thin YES 90%+ sample** in the box walk-forward (967 and 191 rungs). The conclusion for Protected floors leans on the real-leg panel as well.
- **Corner proxy error** in 2025-26 (team-level correlation 0.72 with coordinates; season-dependent distance listings). The flat index, which needs no split, gives the same answers.
- **Three-point detection misses 3.3% of attempts** (no listed distance). Makes are 99.8% complete, so rung outcomes are essentially exact.
- **Real-leg and book panels cover 7 and 8 slates in one fortnight.** Team-game clustering helps, but slate-level shocks remain.
- **The two seasons disagree** on the size of the effect (1.59 against 0.57, 2.3 standard errors). This pass cannot say which is closer to the truth.
- **No results from Dec 27 onward** were opened; the Dec 26 slate has no summary files on disk and was not used.

## 10. Files

| File | Content |
|---|---|
| `research/claude_architect/reports/CLA-908_scripts/g26.jsonl` | 2025-26 per-game shot counts by listed-distance bucket, per team and player |
| `…/g27.jsonl` | Same for 2026-27, with coordinate-zone cross-tab and detection check |
| `…/feat26.jsonl`, `…/feat27.jsonl` | As-of team-game (`rt: "tg"`) and player-game (`rt: "pl"`) feature rows |
| `…/oof908.jsonl` | 6 weight rows and 106,280 out-of-sample rung rows with baseline and four arm probabilities |
| `…/README.md` | Field guide, every program in run order, check values, pitfalls |
