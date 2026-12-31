# CLA-962 — Walk-Forward Validation: Niche open models / repos (pass 4)

**Run:** 2026-12-30, 07:14 to 07:42 AM PT, Claude Architect worker 6. **Status:** research and shadow spec only. **0 promotions.**
**Reference input:** `research/discovery/external_models_gap_audit_2026-12-23.md`, lines 52–57 ("Niche open models / repos").
**Lineage (not repeated here):** CLA-196 (walk-forward, reject), CLA-286 (shadow prototype), CLA-384 (leg rules), CLA-475 (post-mortem), CLA-567 (cross-sport), CLA-660 (live and sharp), CLA-715 / 758 / 781 (gate replays).
**What is new in this pass:** (1) a second sport and a far longer chronology: 2026 MLB strikeout ladders, 147 forward dates; (2) forward evidence from Dec 27–29 that needs no results: quotes only; (3) the decision moved to 6 hours before start, where early tickets are built; (4) a measured "information share" that says how far the recipe is from break-even.
**Code and outputs:** `research/claude_architect/reports/CLA-962_scripts/` (`README.md` holds every program as run).
**Tooling:** `python3` needed approval in this runner, so every number comes from inline `jq`. The Python file in the scripts folder is an unexecuted port.
**Safety:** no SQLite database, parquet file or protected app opened; no network call; no order or RFQ; no production file edited; no daemon touched; no git command. No result for a game on or after 2026-12-27 was read: the Dec 27–29 rows used here are pre-start quotes and carry no outcome field (checked: `no_outcome_field: true`).

---

## Executive summary

1. **Verdict: REJECT again, on new data. 0 promotions in about 330 cells and arms.** The section's recipes (isotonic calibration plus EV selection, CLV as proof of edge, model-based veto) do not raise realized hit rate or calibration for 90%+ legs, protected floors, NO ceilings or tail-total boosters. The Kalshi mid stays the leg probability.
2. **New sport, 147 forward dates (MLB strikeout ladders, May–Sep 2026, 22,313 test legs).** An open-style model (as-of strikeout rate × expected batters, Poisson) with walk-forward isotonic calibration is worse than the 6-hour Kalshi mid by 0.0084 Brier (date-clustered z 7.9), and worse in 5 of 5 monthly folds (z 3.0 to 3.9 each). Isotonic adds nothing to the raw model (+0.00841 against +0.00823).
3. **EV selection picks the wrong legs in MLB too.** YES legs chosen because calibrated p beats the ask by 2c+ hit 82.4% against an 85.7c ask (−3.4 pp, 828 legs, z −2.4). YES legs the recipe did not choose hit 88.6% against 88.8c (−0.2 pp, 3,263 legs). The model's "edge" marks legs where the price knows more.
4. **A model veto has no information either.** MLB YES floors at 90%+ that the calibrated model put 5c+ below the mid hit 94.5% (128 legs); the rest hit 92.8% (1,272). The same holds in NCAAB at the 6-hour mark (846 disliked legs hit 94.6% against a 94.8 mid).
5. **At the 6-hour decision point (tracker legs, 16 forward dates Dec 8–26, 10,540 legs):** on the 4,697 legs with a mid of 90%+, the mid hit 94.0% against 93.8% claimed. Walk-forward isotonic on `cal_p` is worse by 0.00147 Brier (z 2.5); raw `cal_p` by 0.00241 (z 2.6); a "calibrated EV" map (isotonic on model minus mid) by 0.00016 (z 0.95). No class shows a gain (table in §4.1).
6. **Forward, without results (Dec 27–29, 2,907 legs):** the market closes about 1% of the model's gap between 6 hours and 10 minutes before start (slope 0.008 on graded dates, −0.006 on unseen dates). Buying at the 6-hour ask loses 0.7c to 1.7c of closing-line value in every flag cell of 100 or more legs. The SharpLab premise (positive CLV proves edge) gives the model EV flag no support.
7. **Information share: 3–6% measured, 50% needed.** The frozen isotonic map sits as far from the closing mid on unseen 90%+ legs (mean squared distance 13.0 × 10⁻⁴) as it did on graded dates (15.7), where that distance cost 14.9 × 10⁻⁴ of realized Brier. The recipe breaks even only if half of each model-vs-close gap is real. On graded dates 3% (isotonic) to 6% (`cal_p`) was real.
8. **16-leg slates (Dabble accuracy), 10 full NBA+NHL slates picked at 6 hours:** ranked by mid 150 of 160 legs hit (93.8%, 3 perfect slates); by ask 147 (1 perfect); by `cal_p` 145 (1); by model EV 130 (0). On the three unseen slates the closing mid expects 46.3 of 48 for mid ranking and 39.8 for EV ranking.
9. **Protected floors:** the recipe is silent. On 421 placed `*PROT` YES legs the EV flag fires 15 times (1 of 198 at 90c+). The 96c price rule does the work again: 24 of 24 at 96c+, 149 of 174 at 90–95c (85.6% against a 92.3c ask).
10. **One post hoc shadow lead, S962-1.** NBA legs whose `cal_p` sits 1c+ below the 6-hour mid hit 81.9% against an 85.6 mid (−3.7 pp, 563 legs, 14 dates, date-clustered z −1.75, negative on 11 of 14 dates, both sides). The walk-forward map that contains this cell does not beat the mid, so it is a watch cell, not a rule. 140 unseen legs are frozen for scoring.
11. **Measured progress toward the targets:** price-ranked 16-leg slates run at 92–94% leg accuracy and 96c+ protected floors at 24 of 24 in this pass. Nothing from this section moves those numbers.

---

## 1. What earlier passes settled, and the gap this pass fills

| Brief | Data | Result |
|---|---|---|
| CLA-196 | tracker legs Dec 3–25, 14 dates | isotonic + EV rejected (Brier +0.0028, z 3.7); category auto-block anti-predictive; CLV is a post-mortem field |
| CLA-286, 384 | placed and tracked legs through Dec 26 | `NEW_CATEGORY` and model-gap flags null; `*PROT` YES under 96c is the one live cut |
| CLA-475 | 277 placed tickets | no repo rule rescues tickets beyond the existing price rule |
| CLA-567 | NBA, NHL, NCAAB, NFL, NCAAF in December | model worse than mid in all sports |
| CLA-660, 715, 781 | 32,188 legs with live and sportsbook steam | 22 walk-forward arms null; gate effect is the width block |

Every one of those tests sits inside December 3–26 and reads the model at the first or last quote. Three things were missing: another season-length sample, a result from dates no earlier pass has seen, and the 6-hour decision point where pregame tickets are actually built. This pass supplies those. It does not re-run the category auto-block, half-Kelly sizing or shadow-fill replay; CLA-196, CLA-952 (Kelly is zero by arithmetic) and CLA-941 (fill model) closed them.

**Same-day sibling.** CLA-960 (the parent heading, serial runner, Python) finished while this brief ran. It also found isotonic recalibration worse than the mid (9 of 9 arms on four panels) and EV ranking harmful on 16-leg slates. The two runs share no code, so the agreement is independent. Two points of contact:

- Its lead S960-2 (NCAAB spread and total legs at mid 90c+ with the model 3+ pp above the mid: +1.95 pp over the mid, 682 legs) does not appear at the 6-hour quote here. 359 NCAAB legs with `cal_p` 2c+ above an ask of 90c+ hit 90.3% against a 91.5 mid (−1.2 pp, z −0.84; §4.2). The quote time and threshold differ, so this is a non-replication at another horizon, not a refutation.
- Its lead S960-1 (NCAAB YES-side legs at mid 95c+ out-hitting the mid) has the same sign as the NCAAB spread and moneyline rows of §4.1 (+0.8 and +2.3 pp at 90%+, z 1.3 and 1.8).

## 2. Data and method

### 2.1 Panels

| Panel | Source file | Legs used | Dates | Outcomes |
|---|---|---:|---|---|
| MLB strikeout ladders | `CLA-931_scripts/l931.jsonl` (6-hour Kalshi quote, as-of strikeout rate `ks`, expected batters `bf`) | 26,076 (22,313 in test folds) | Mar 25–Sep 27, 2026 (184; 147 in test) | graded |
| Tracker legs, graded | `CLA-953_scripts/wide.jsonl` (quote in force 6 h and 10 min before start, `cal_p`) | 14,089 with a clean close; 10,540 in walk-forward test folds | Dec 3–26 (21; 16 in test) | graded |
| Tracker legs, unseen | same file | 2,907 | Dec 27–29 (3) | **none read** |
| Placed legs | `CLA-949_scripts/b0_placed_u.jsonl` (unique placed legs with tracker twin mid) | 2,147 | Dec 3–26 | graded |

The tracker holds NBA props (YES and NO), NHL props (NO, a few YES) and NCAAB moneyline, spread and total. It logs standard series only, so protected floors are tested on placed legs (§6). No model-versus-market panel exists on disk for NFL, NCAAF or NHL game totals, so tail-total boosters are covered by NCAAB totals only; CLA-196's result on 18 tail tables stands for the rest.

### 2.2 Definitions

- `mid6`, `ask6`: mid and ask of the quote in force 6 hours before start. `mid_close`: mid of the quote in force 10 minutes before start. Two-sided quotes no wider than 5c; `ask6` from 80c to 99c.
- `gap = cal_p − mid6`. Flags: `EV2` when `cal_p − ask6 ≥ 0.02`, `EV5` when ≥ 0.05, `NEG` when `cal_p − mid6 ≤ −0.02`, else `NEU`. The 2c and 5c thresholds are the ones frozen in CLA-196 and CLA-286.
- Isotonic arm (`iso`): pool-adjacent-violators fit of outcome on `cal_p` in 2c bins, per sport, on strictly earlier dates. Calibrated-EV arm (`gapmap`): the same fit of `outcome − mid6` on `gap` in 1c bins, added to `mid6`. Both clipped to [0.005, 0.995].
- Tracker walk-forward: 21 graded dates in order; the first 5 are burn-in; each later date is scored by maps fit on all earlier dates of that sport (at least 200 legs).
- MLB walk-forward: test months May to September; each is scored by a map fit on all earlier dates. Model: `p = P(Poisson(ks × bf) ≥ rung)`.
- z values are date-clustered: sum over dates of the daily sums, divided by the root of the sum of squared daily sums. With 2 or 3 clusters (the unseen dates) I report no z.
- Distance to close: mean of `(p − mid_close)²` × 10⁴. If the close is efficient with respect to p, this equals p's Brier excess over the close. In general `excess = D × (1 − 2β)`, where β is the slope of `outcome − mid_close` on `p − mid_close`. β is the share of the gap that is real; break-even is β = 0.5.

### 2.3 Red-team checks run on these results (Maya's role)

- **Selection artefacts in quote-move tests.** A noisy 6-hour quote creates a model gap and a later reversal at once. I ran the drift test three ways (flag at 6 h, flag at 12 h with drift still measured from 6 h, and reversed). All three give the same answer (§5.1).
- **The proxy is checked against results where results exist.** On graded dates the distance to close predicts the realized Brier excess within 15% (§5.2).
- **In-sample map against walk-forward.** The frozen NBA gap map shows a steep left tail in-sample. Walk-forward it does not beat the mid, so the cell is filed as a lead, not a finding (§7).
- **The MLB model is not a straw man.** Its Brier (0.1690) beats a per-rung base rate fit on the test rows themselves (0.1795) and recovers 56% of the mid's advantage over that base rate.
- **Few clusters.** NCAAB has 2 unseen dates, NBA and NHL 3. Unseen numbers are point estimates.

## 3. Test A — MLB season replication (new sport, 147 forward dates)

### 3.1 Brier against the 6-hour Kalshi mid

| Band | Legs | Dates | Hit % | Mid % | z vs mid | Brier, mid | Δ raw model | z | Δ isotonic | z |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All rungs | 22,313 | 147 | 43.7 | 43.2 | 1.07 | 0.16080 | +0.00823 | 7.72 | +0.00841 | 7.90 |
| YES floors, mid 90%+ | 1,400 | 143 | 92.9 | 92.1 | 1.21 | 0.06586 | +0.00158 | 2.78 | +0.00157 | 2.90 |
| YES, mid 80–90% | 2,439 | 147 | 85.2 | 85.1 | 0.02 | 0.12618 | +0.00474 | 4.57 | +0.00513 | 4.51 |
| NO ceilings, NO mid 90%+ | 3,851 | 147 | 92.5 | 93.5 | −2.14 | 0.06929 | +0.00146 | 2.85 | +0.00198 | 3.48 |
| NO, NO mid 80–90% | 3,258 | 147 | 84.3 | 85.3 | −1.53 | 0.13130 | +0.00613 | 5.87 | +0.00587 | 5.82 |

Positive Δ means worse than the mid. NO bands show the NO-side hit rate and NO-side mid.

| Test month | Training legs | Test legs | Dates | Δ raw model | z | Δ isotonic | z |
|---|---:|---:|---:|---:|---:|---:|---:|
| May | 3,763 | 4,406 | 31 | +0.00513 | 3.07 | +0.00665 | 3.60 |
| June | 8,169 | 4,692 | 30 | +0.00866 | 3.73 | +0.00898 | 3.76 |
| July | 12,861 | 4,313 | 28 | +0.00814 | 3.47 | +0.00800 | 3.48 |
| August | 17,174 | 5,061 | 31 | +0.00692 | 3.05 | +0.00669 | 3.04 |
| September | 22,235 | 3,841 | 27 | +0.01307 | 3.98 | +0.01246 | 3.91 |

More training data does not close the distance: with 22,235 training legs the September fold is the worst. Isotonic repairs the model's level, and the level was not the problem.

### 3.2 EV selection (two-sided quotes, ask under 99.5c)

| Selection | Legs | Dates | Hit % | Price paid | Hit − price (pp) | z |
|---|---:|---:|---:|---:|---:|---:|
| YES, isotonic − ask ≥ 2c, ask 80c+ | 828 | 146 | 82.4 | 85.7 | −3.4 | −2.43 |
| same, ask 90c+ | 123 | 76 | 88.6 | 92.1 | −3.5 | −1.28 |
| YES, raw model − ask ≥ 2c, ask 80c+ | 1,041 | 145 | 84.4 | 87.0 | −2.5 | −2.18 |
| same, ask 90c+ | 334 | 124 | 89.8 | 91.7 | −1.9 | −1.26 |
| YES not selected, ask 80c+ | 3,263 | 147 | 88.6 | 88.8 | −0.2 | −0.37 |
| same, ask 90c+ | 1,657 | 144 | 92.3 | 92.6 | −0.3 | −0.45 |
| NO, bid − isotonic ≥ 2c, NO ask 80c+ | 692 | 140 | 82.4 | 85.3 | −2.9 | −1.86 |
| same, NO ask 90c+ | 85 | 67 | 89.4 | 91.2 | −1.8 | −0.56 |
| NO not selected, NO ask 80c+ | 6,623 | 147 | 89.0 | 90.6 | −1.7 | −3.29 |
| same, NO ask 90c+ | 4,123 | 147 | 92.1 | 93.9 | −1.9 | −3.84 |

On the YES side the recipe turns a −0.2 pp universe into a −3.4 pp pick list. On the NO side it turns −1.7 pp into −2.9 pp.

### 3.3 Model veto at 90%+

| Cell | Legs | Dates | Hit % | Mid % | Hit − mid (pp) | z |
|---|---:|---:|---:|---:|---:|---:|
| YES floors, isotonic 5c+ below mid | 128 | 85 | 94.5 | 92.4 | +2.1 | 0.94 |
| YES floors, all others | 1,272 | 143 | 92.8 | 92.1 | +0.7 | 0.95 |
| NO ceilings, model 5c+ against | 967 | 146 | 92.3 | 93.5 | −1.1 | −1.22 |
| NO ceilings, all others | 2,814 | 147 | 92.5 | 93.4 | −0.9 | −1.72 |

Dropping the legs the model dislikes would have removed 128 YES floors that hit above the rest, and left the NO ceilings unchanged.

### 3.4 Side note on NO ceilings

MLB NO ceilings at a NO mid of 90%+ hit 1.0 pp under their mid (3,851 legs, z −2.1) and 1.9 pp under their ask. CLA-931 found the same on a slightly longer window (4,498 legs, −0.9 pp, z −2.05), so this is a confirmation and not a new finding. It supports the standing rule against player NO ceilings as anchors.

## 4. Test B — bucket tables at the 6-hour decision point (tracker, Dec 8–26)

### 4.1 By class and band (10,540 test legs, 16 dates)

| Class | Band (mid6) | Legs | Dates | Hit % | Mid % | Ask % | z vs mid | Δ `cal_p` | z | Δ isotonic | z | Δ gap map | z |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA YES floors (standard twin) | 90%+ | 521 | 9 | 91.2 | 92.5 | 93.3 | −2.05 | +0.00010 | 0.54 | −0.00017 | −0.75 | +0.00002 | 0.05 |
| NBA YES | 80–90% | 1,252 | 9 | 83.1 | 84.5 | 85.3 | −1.38 | −0.00010 | −0.59 | +0.00015 | 0.32 | −0.00008 | −0.11 |
| NBA NO ceilings | 90%+ | 1,376 | 9 | 94.0 | 93.4 | 94.3 | 0.75 | 0.00000 | −0.01 | +0.00032 | 1.93 | +0.00028 | 1.38 |
| NBA NO | 80–90% | 2,060 | 9 | 84.9 | 84.6 | 85.4 | 0.26 | +0.00004 | 0.16 | +0.00038 | 0.82 | +0.00051 | 1.42 |
| NHL NO ceilings | 90%+ | 260 | 7 | 95.4 | 92.3 | 93.8 | 1.38 | −0.00054 | −0.97 | +0.00078 | 1.27 | −0.00012 | −0.13 |
| NHL NO | 80–90% | 536 | 7 | 87.9 | 84.7 | 85.9 | 1.78 | −0.00035 | −0.61 | 0.00000 | 0.00 | −0.00057 | −0.75 |
| NCAAB total tails | 90%+ | 823 | 13 | 91.0 | 92.8 | 94.4 | −1.20 | +0.00142 | 0.95 | +0.00044 | 0.38 | −0.00020 | −0.94 |
| NCAAB totals | 80–90% | 1,148 | 13 | 82.8 | 84.6 | 86.3 | −1.50 | +0.00569 | 1.83 | +0.00324 | 1.96 | +0.00031 | 0.75 |
| NCAAB spread | 90%+ | 1,603 | 13 | 96.0 | 95.2 | 96.6 | 1.26 | +0.00583 | 2.38 | +0.00335 | 2.47 | +0.00031 | 1.79 |
| NCAAB spread | 80–90% | 785 | 13 | 85.2 | 84.7 | 86.0 | 0.43 | +0.01215 | 2.66 | +0.00495 | 2.57 | +0.00089 | 1.39 |
| NCAAB moneyline | 90%+ | 114 | 14 | 98.2 | 95.9 | 96.4 | 1.81 | +0.00777 | 2.17 | +0.00532 | 2.25 | +0.00036 | 0.70 |
| NCAAB moneyline | 80–90% | 62 | 12 | 90.3 | 85.1 | 85.7 | 1.60 | +0.01751 | 1.78 | +0.00588 | 1.12 | +0.00155 | 1.59 |
| **All classes** | **90%+** | **4,697** | **16** | **94.0** | **93.8** | **95.0** | **0.76** | **+0.00241** | **2.55** | **+0.00147** | **2.52** | **+0.00016** | **0.95** |
| All classes | 80%+ | 10,540 | 16 | 88.7 | 88.7 | 89.8 | 0.02 | +0.00268 | 2.56 | +0.00150 | 2.70 | +0.00024 | 1.47 |

Reading it:

- **No class reaches the promotion bar and no class reaches z −2 in favour of any arm.** The best cell for a recipe arm is NHL NO ceilings with raw `cal_p` (−0.00054, z −0.97, 260 legs on 7 dates). CLA-660 saw the same sign in the same December window (z −1.45), so it is one observation, not two.
- **In NBA `cal_p` is a copy of the price.** It never sits 2c above the 6-hour ask (0 of 6,799 graded legs with a clean close), so the edge-nba recipe selects nothing there unless the isotonic map adds noise.
- **Waiting from 6 hours to 10 minutes does not sharpen 90%+ legs:** closing mid against 6-hour mid +0.00002 Brier (z 0.18). This agrees with CLA-953's paired-quote result.
- **Standard-twin NBA YES floors at 90%+ run 1.3 pp under their mid and 2.1 pp under their ask** (521 legs, z −2.05 against the mid). That is the tracker-side view of the known protected-floor shortfall below 96c.

### 4.2 EV selection at 6 hours

| Sport | Selection | Legs | Dates | Hit % | Ask % | Hit − ask (pp) | z |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | isotonic − ask ≥ 2c | 118 | 8 | 79.7 | 87.2 | −7.5 | −1.63 |
| NBA | not selected | 5,091 | 9 | 87.6 | 88.6 | −0.9 | −1.14 |
| NHL | isotonic − ask ≥ 2c | 302 | 7 | 86.8 | 84.1 | +2.7 | 1.05 |
| NHL | not selected | 494 | 7 | 92.5 | 91.2 | +1.4 | 1.12 |
| NCAAB | isotonic − ask ≥ 2c | 862 | 13 | 80.2 | 84.3 | −4.2 | −2.03 |
| NCAAB | `cal_p` − ask ≥ 2c | 878 | 13 | 85.0 | 88.2 | −3.3 | −1.84 |
| NCAAB | same, ask 90c+ | 359 | 13 | 90.3 | 93.0 | −2.7 | −1.48 |
| NCAAB | not selected | 3,673 | 14 | 92.2 | 93.3 | −1.1 | −2.02 |
| All | isotonic − ask ≥ 2c | 1,282 | 15 | 81.7 | 84.5 | −2.9 | −1.87 |
| All | same, ask 90c+ | 166 | 13 | 86.1 | 91.5 | −5.3 | −1.66 |
| All | not selected | 9,258 | 16 | 89.7 | 90.6 | −0.9 | −1.84 |
| All | not selected, ask 90c+ | 5,413 | 16 | 93.4 | 94.4 | −1.0 | −2.31 |

Per-date contrast (selected minus not selected, hit minus ask): −1.6 pp (SE 1.4) over 14 dates, negative on 9. NHL NO legs out-hit their price in this window whether or not the recipe selected them (+2.7 against +1.4), so the selection adds nothing there.

### 4.3 Model veto at 6 hours

NCAAB legs with mid 90%+ that the isotonic model put 5c+ below the mid: 846 legs, hit 94.6% against a 94.8 mid (z −0.48). The others: 1,694 legs, 94.5% against 94.3. NBA has no such legs; NHL has 4. This repeats CLA-950's last-quote result at the 6-hour mark.

## 5. Test C — forward tests on Dec 27–29 that need no results

### 5.1 Does the market move toward the model? (CLV, the SharpLab measure)

Drift is `mid_close − mid6` in cents. Taker CLV is `mid_close − ask6`.

| Period | Sport | Flag at 6 h | Legs | Dates | Mean gap (c) | Drift (c) | SE | Taker CLV (c) |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Graded | NBA | NEU | 6,771 | 14 | +0.46 | +0.03 | 0.04 | −0.84 |
| Graded | NCAAB | EV2 | 515 | 18 | +4.80 | +0.16 | 0.04 | −1.29 |
| Graded | NCAAB | EV5 | 572 | 18 | +9.55 | +0.08 | 0.05 | −1.33 |
| Graded | NCAAB | NEG | 2,591 | 19 | −8.02 | −0.09 | 0.05 | −1.57 |
| Graded | NCAAB | NEU | 2,388 | 19 | +0.70 | +0.05 | 0.03 | −1.52 |
| Graded | NHL | EV2 | 104 | 12 | +3.48 | −0.01 | 0.08 | −0.93 |
| Graded | NHL | NEU | 1,115 | 12 | +1.46 | −0.34 | 0.08 | −1.55 |
| Unseen | NBA | NEU | 1,742 | 3 | +0.40 | +0.06 | — | −0.71 |
| Unseen | NCAAB | EV2 | 113 | 2 | +4.39 | +0.19 | — | −0.81 |
| Unseen | NCAAB | EV5 | 163 | 2 | +9.55 | +0.13 | — | −0.83 |
| Unseen | NCAAB | NEG | 329 | 2 | −9.44 | +0.16 | — | −0.86 |
| Unseen | NCAAB | NEU | 234 | 2 | +0.61 | +0.16 | — | −0.94 |
| Unseen | NHL | EV2 | 15 | 3 | +3.32 | −0.33 | — | −1.33 |
| Unseen | NHL | NEU | 300 | 3 | +1.29 | −0.41 | — | −1.72 |

A model gap of +5c to +10c is followed by 0.1c to 0.2c of drift on graded dates. On the unseen NCAAB dates every flag drifted +0.13c to +0.19c, including the legs the model disliked by 9c. Taker CLV is negative in every row shown. Four cells of under 30 legs are left out of the table (NBA `NEG` 28 and 9 legs, NHL `NEG` 5 and 2 legs); the 2-leg cell is the only positive one (+0.25c). All cells are in `res_w1a_clv_cells.json`.

Slope of drift on the model gap (1.0 would mean the market fully adopts the model's view by the close):

| Selection | Period | Legs | Dates | Slope | SE |
|---|---|---:|---:|---:|---:|
| Flag at 6 h | Graded, all sports | 14,089 | 21 | +0.008 | 0.004 |
| Flag at 6 h | Unseen, all sports | 2,907 | 3 | −0.006 | — |
| Flag at 6 h | Graded NBA / NCAAB / NHL | 6,799 / 6,066 / 1,224 | 14 / 19 / 12 | +0.048 / +0.010 / +0.065 | 0.047 / 0.003 / 0.046 |
| Flag at 6 h | Unseen NBA / NCAAB / NHL | 1,751 / 839 / 317 | 3 / 2 / 3 | −0.101 / 0.000 / +0.105 | — |
| Flag at 12 h, drift from 6 h | Graded, all sports | 5,842 | 21 | +0.007 | 0.004 |
| Flag at 12 h, drift from 6 h | Unseen, all sports | 605 | 2 | +0.012 | — |
| Reverse (flag at close) | Graded, all sports | 14,089 | 21 | −0.031 | 0.004 |

The forward and lagged selections agree at about 0.01. The reverse slope is negative because the model does not move while the price does. CLA-196 measured a correlation of 0.03 between first-quote edge and later move; this is the same fact at a fixed horizon, with a selection control, repeated on unseen dates.

### 5.2 Distance to the closing mid, and the information share

Mean squared distance to `mid_close`, × 10⁻⁴. Graded rows use walk-forward maps; unseen rows use maps frozen on Dec 3–26 (`frozen_maps_v1.jsonl`).

| Period | Cell | Legs | mid6 | ask6 | `cal_p` | Isotonic | Gap map | Realized excess: `cal_p` | Realized excess: isotonic |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Graded | NBA 90%+ | 1,888 | 0.90 | — | 1.43 | 2.35 | 3.45 | +1.75 | +3.28 |
| Graded | NCAAB 90%+ | 2,523 | 0.84 | — | 50.00 | 26.63 | 2.03 | +44.81 | +24.72 |
| Graded | NHL 90%+ | 260 | 0.94 | — | 3.76 | 6.58 | 3.61 | −9.85 | +3.34 |
| Graded | **All 90%+** | **4,671** | **0.87** | — | **27.79** | **15.70** | **2.69** | **+24.36** | **+14.86** |
| Unseen | NBA 90%+ | 615 | 1.94 | 3.02 | 2.44 | 3.14 | 2.38 | sealed | sealed |
| Unseen | NCAAB 90%+ | 532 | 0.81 | 1.86 | 60.91 | 26.24 | 1.45 | sealed | sealed |
| Unseen | NHL 90%+ | 112 | 0.95 | 4.34 | 3.16 | 3.75 | 8.06 | sealed | sealed |
| Unseen | **All 90%+** | **1,259** | **1.38** | **2.64** | **27.21** | **12.96** | **2.49** | sealed | sealed |

"Realized excess" is Brier of the arm minus Brier of the closing mid on the same legs, × 10⁻⁴.

- On graded 90%+ legs the distance (27.8 for `cal_p`, 15.7 for isotonic) predicted the realized excess (24.4 and 14.9). The information share β is (27.79 − 24.36) / (2 × 27.79) = **0.06** for `cal_p` and (15.70 − 14.86) / (2 × 15.70) = **0.03** for isotonic. Break-even is 0.50.
- On unseen legs the distances are the same size (27.2 and 13.0). Unless β jumped roughly tenfold in three days, the recipe is again worse than the close by about 0.0012 (isotonic) to 0.0024 (`cal_p`) Brier. That is the sealed forecast T962-1.
- The 6-hour mid sits 1.4 × 10⁻⁴ from the close and the 6-hour ask 2.6 × 10⁻⁴. `cal_p` and isotonic are 5 to 10 times further from the close than the ask is. The gap map (2.5) is about as close as the ask only because it is the mid plus a small offset. The 6-hour mid is the closest estimate in 13 of 13 unseen cells.
- The frozen NCAAB map shows why. On legs asked 80c+, `cal_p` ranges from 0.60 to 1.00 while the realized hit rate across that range runs only from 84.3% to 94.2%. A 23c range of model-minus-mid gap maps to a 0.5 pp range of realized residual.

### 5.3 16-leg slates picked at 6 hours (Dabble accuracy)

NBA and NHL legs, ask 80–99c, at most 2 legs per game and one per player, exactly 16 legs where the pool allows.

| Ranking | Graded, 10 full slates: hits of 160 | Leg hit % | Perfect slates | Expected hits at close | Unseen, 3 slates: expected hits of 48 at close |
|---|---:|---:|---:|---:|---:|
| 6-hour mid | 150 | 93.8 | 3 | 153.6 | 46.27 |
| min(`cal_p`, mid) | 150 | 93.8 | 3 | 153.6 | 46.26 |
| 6-hour ask | 147 | 91.9 | 1 | 153.3 | 46.05 |
| `cal_p` | 145 | 90.6 | 1 | 153.5 | 46.19 |
| Model EV (`cal_p` − ask) | 130 | 81.3 | 0 | 132.1 | 39.83 |

Including five short slates (204 legs): mid 190, ask 185, `cal_p` 184, EV 170. EV ranking gives up about two legs per 16-leg slip because it reaches for cheaper legs (mean 6-hour mid about 0.83 against 0.96). Mid ranking and `min(cal_p, mid)` pick the same slips.

## 6. Test D — protected floors and other placed legs

Unique placed legs with a tracker twin, Dec 3–26. `EV2`: `cal_p − ask ≥ 2c`. `NEG5`: `ask − cal_p ≥ 5c`.

| Class | Ask band | Flag | Legs | Dates | Hit % | Ask % | Twin mid % | Misses |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `*PROT` YES (NBA) | 96c+ | NEU | 23 | 3 | 100.0 | 97.1 | 94.2 | 0 |
| `*PROT` YES | 96c+ | NEG5 | 1 | 1 | 100.0 | 98.0 | 94.5 | 0 |
| `*PROT` YES | 90–95c | NEU | 164 | 4 | 85.4 | 92.2 | 89.5 | 24 |
| `*PROT` YES | 90–95c | NEG5 | 9 | 2 | 100.0 | 93.8 | 91.1 | 0 |
| `*PROT` YES | 90–95c | EV2 | 1 | 1 | 0.0 | 90.0 | 87.5 | 1 |
| `*PROT` YES | under 90c | NEU | 207 | 4 | 81.6 | 83.7 | 81.7 | 38 |
| `*PROT` YES | under 90c | EV2 | 14 | 1 | 78.6 | 83.3 | 82.9 | 3 |
| Player NO (NBA) | 90–95c | NEU | 163 | 7 | 90.8 | 92.1 | 90.6 | 15 |
| Player NO (NBA) | 90–95c | NEG5 | 27 | 3 | 100.0 | 92.5 | 91.8 | 0 |
| Player NO (NHL) | 90–95c | NEU | 32 | 2 | 90.6 | 91.4 | 90.1 | 3 |
| Standard YES prop (NBA) | 90–95c | NEU | 101 | 6 | 91.1 | 91.9 | 91.0 | 9 |
| Standard YES prop (NBA) | 90–95c | NEG5 | 20 | 2 | 80.0 | 91.7 | 91.0 | 4 |

- The EV flag fires on 15 of 421 placed protected floors and on 1 of the 198 asked 90c+. The recipe has nothing to say about the leg type that anchors every ticket.
- A model-dislike veto would have removed 12 protected floors, and all 12 hit. On NBA player NO legs it would have removed 27, and all 27 hit. On standard NBA YES props the same flag marks 20 legs that hit 80%. Three small cells with opposite signs: no rule.
- Protected floors at 90–95c hit 85.6% (149 of 174) against a 92.3c ask and an 89.6 twin mid. At 96c+ they are 24 of 24. The twin mid is the better number below 96c, as CLA-948 and CLA-949 found.
- The full table (51 cells, including NCAAB props and NBA game-line legs that sit on one date) is in `res_w4_placed_ev.jsonl`.

## 7. Shadow lead S962-1 (post hoc, not a rule)

While freezing the NBA gap map I saw a steep left tail and checked it by date.

| Cell (NBA, 6-hour quote, graded Dec 3–26) | Legs | Dates | Hit % | Mid % | Hit − mid (pp) | z |
|---|---:|---:|---:|---:|---:|---:|
| `cal_p` 1c+ below mid, all | 563 | 14 | 81.9 | 85.6 | −3.7 | −1.75 |
| same, excluding Dec 10 and Dec 12 | 442 | 12 | 82.1 | 85.6 | −3.5 | −1.37 |
| YES, mid 80–90% | 237 | 13 | 80.6 | 84.0 | −3.4 | −1.27 |
| NO, mid 80–90% | 237 | 14 | 80.6 | 84.5 | −3.9 | −1.38 |
| YES, mid 90%+ | 37 | 11 | 86.5 | 91.6 | −5.1 | −1.29 |
| NO, mid 90%+ | 52 | 14 | 90.4 | 93.1 | −2.7 | −0.76 |
| `cal_p` at or above mid − 0.5c | 6,123 | 14 | 88.1 | 87.9 | +0.2 | 0.38 |

For it: the sign holds on 11 of 14 dates, on both sides and in both bands. Against it: z is −1.75, the cell was found by looking, and the walk-forward gap map that includes it does not beat the mid in any NBA cell (+0.00002 to +0.00051). The market does not correct these legs before the close (drift −0.09c graded, +0.29c on 138 unseen legs). The mechanism is not established; one reading is a price that rose after the model snapshot. It is a further look at the frozen-model-against-moving-price family that holds S660-1 and S662-1, and CLA-953 retired a neighbouring riser flag after it reversed on Dec 26. I count it in that family. 140 unseen legs are frozen (sealed test T962-3).

## 8. What this means for each leg type

| Leg type | Does anything in this section help? | What the data say to do |
|---|---|---|
| Protected star floors | No. EV flag fires on 1 of 198 at 90c+; model veto removes winners | Keep the 96c+ price rule (24 of 24 here); below 96c use the twin mid, not the protected ask |
| Right-tail breakouts / NO ceilings | No. NBA NO 90%+ arms +0.00028 to +0.00032 worse; MLB NO ceilings worse with the model (z 3.5) and 1.0 pp under their own mid | No player NO ceiling anchors; the mid is the probability |
| Tail-total boosters | No gain on NCAAB total tails (823 legs; best arm −0.00020, z −0.94). No model-versus-market panel for other sports | Keep vetting boosters on price and independence (CLA-938, CLA-945) |
| 90%+ legs overall | No. Isotonic +0.00147 (z 2.5) worse; MLB +0.0016 (z 2.9) worse | Leg probability = mid of a two-sided quote |
| Dabble 16-leg accuracy | No. EV ranking loses about 2 legs per slip | Rank by mid: 93.8% leg hit, 3 perfect slates of 10 |
| Combo multiplier efficiency | EV ranking raises the posted multiple by taking cheaper legs, and those legs fall 2.9 pp short of their ask against 0.9 pp for the rest | Do not rank by model EV; ordering questions belong to the drag ordering in CLA-954 |
| Pre-bet audit | One watch cell (S962-1) | Log it in shadow; no block |
| Post-mortem audit | CLV stays a valid after-the-fact field; taker CLV runs −0.7c to −1.7c because the entry pays the half-spread | Report CLV against the mid, never as proof of edge |

## 9. Implementable spec (shadow only)

### 9.1 Features and thresholds

| Name | Definition | Threshold |
|---|---|---|
| `mid6`, `ask6` | quote in force 6 h before start; two-sided; width ≤ 5c | `ask6` in [0.80, 0.99] |
| `ev_cal` | `cal_p − ask6` | `EV2` ≥ 0.02; `EV5` ≥ 0.05; `NEG` when `cal_p − mid6 ≤ −0.02` |
| `ic` | frozen isotonic of outcome on `cal_p`, 2c bins, per sport | map `cla962.v1`, fit through Dec 26 |
| `ig` | `mid6` + frozen isotonic of residual on gap, 1c bins, gap clipped to ±15c | same |
| `ev_iso` | `ic − ask6 ≥ 0.02` | boolean |
| `s962_1` | sport is NBA and `cal_p − mid6 < −0.005` | boolean, shadow |
| `dist_close` | `(p − mid_close)²` for each p | reported as mean × 10⁴ |
| `beta` | `(D − realized excess) / (2 D)` | break-even 0.50 |

### 9.2 Pseudocode

```
def pav(bins):                       # bins sorted by key: (sum_y, n, lo, hi)
    stack = []
    for b in bins:
        stack.append(b)
        while len(stack) >= 2 and mean(stack[-2]) > mean(stack[-1]):
            q = stack.pop(); p = stack.pop()
            stack.append(merge(p, q))          # sums add; lo from p, hi from q
    return stack

def lookup(blocks, i):               # nearest block by bin index
    return mean(min(blocks, key=lambda b: 0 if b.lo <= i <= b.hi else min(abs(i-b.lo), abs(i-b.hi))))

for date D in forward dates (after 5 burn-in dates):
    for sport S:
        train = graded legs of S with date < D          # strictly earlier
        if len(train) < 200: skip
        B = pav(bin(train, key=floor(cal_p*50), value=y))
        G = pav(bin(train, key=round(clip(cal_p-mid6, -0.15, 0.15)*100), value=y-mid6))
        for leg in legs of S on D:
            leg.ic = clip(lookup(B, floor(leg.cal_p*50)), 0.005, 0.995)
            leg.ig = clip(leg.mid6 + lookup(G, round(clip(leg.cal_p-leg.mid6)*100)), 0.005, 0.995)

score(arm) = mean((y - arm)^2) - mean((y - mid6)^2)      # z by date clusters
p_leg = mid6                                             # unchanged: no arm replaces it
```

The exact `jq` programs are in `CLA-962_scripts/README.md`. `cla962_iso_ev_shadow.py` is a Python port that has not been executed.

### 9.3 Shadow-output schema (`shadow_cla962_dec27_29.jsonl`, 2,934 rows; 2,907 with a close no wider than 5c)

| Field | Type | Meaning |
|---|---|---|
| `l` | string | ticker and side |
| `d`, `sp`, `cls`, `g` | string | Pacific date, sport, class, game id |
| `a3`, `b3`, `m3` | number | 6-hour ask, bid, mid |
| `c3` | number | `cal_p` at the 6-hour quote |
| `a0`, `b0`, `m0` | number | ask, bid, mid 10 minutes before start |
| `ic`, `ig` | number | frozen isotonic and gap-map probabilities |
| `ntr` | integer | training legs behind the frozen map |
| `ev_cal` | string | `EV5`, `EV2`, `NEG` or `NEU` |
| `ev_iso` | boolean | `ic − a3 ≥ 0.02` |
| `frozen` | string | `cla962.v1` |

No outcome field exists in the file. Scoring needs one join on `l` after Blaine opens the Dec 27+ results.

### 9.4 Promotion criteria

Unchanged from the standing orders: paper test on single contracts first, every version counted in the ledger, one untouched holdout, forward date-clustered t ≥ 3.0. For this family I add two conditions, because three dates cannot carry a t of 3:

1. At least 20 forward dates and 1,500 forward legs in the cell being promoted.
2. For any model-probability arm, the information share β must have a 90% lower bound above 0.50. Measured so far: 0.03 to 0.06.

S962-1 would need a cumulative date-clustered t ≤ −3.0 across graded and forward dates, with the forward dates alone negative. It stands at −1.75.

### 9.5 Sealed forward tests (registered, not scored)

Stored in `sealed_forecast_dec27_29.json`.

| ID | Cell | Unseen legs | Forecast if the close is efficient | What the recipe needs |
|---|---|---:|---|---|
| T962-1 | Brier of frozen isotonic minus Brier of closing mid, mid6 90%+ | 1,259 | +0.0012 (isotonic), +0.0024 (`cal_p`) | below zero |
| T962-2 | hit rate of `ev_iso` legs against their 6-hour ask | 350 (80 at 90c+) | 84.4% against an 85.4c ask (−1.0 pp); graded record −2.9 pp | above 85.4% |
| T962-3 | S962-1 legs, hit minus 6-hour mid | 140 | 0 pp (close mid 85.8 against mid6 85.5) | lead says −3.7 pp |
| T962-4 | three 16-leg slates, hits of 48 | 48 per arm | mid 46.3, `cal_p` 46.2, ask 46.1, EV 39.8 | EV or `cal_p` above mid |

## 10. Multiple-testing ledger (this pass)

| Family | Cells or arms | Type | Best result | Verdict |
|---|---:|---|---|---|
| MLB Brier, raw and isotonic × 5 bands and 5 folds | 20 | walk-forward | none better than mid; smallest z against 2.78 | reject |
| MLB EV selection and veto | 15 | walk-forward | every EV pick list below its price | reject |
| Tracker 6-hour arms (`cal_p`, isotonic, gap map, close) × 12 cells + 2 totals | 56 | walk-forward | NHL NO 90%+ `cal_p` −0.00054, z −0.97 | null |
| Tracker EV selection, veto, pooled, per-date contrast | 34 | walk-forward | NHL +2.7 pp against +1.4 unselected | null |
| Drift cells by flag | 26 | outcome-free | NCAAB EV2 +0.16c on a 4.8c gap | reject (CLV premise) |
| Drift slopes, three selections | 18 | outcome-free | 0.008 pooled | reject |
| Distance to close: 5 estimators × 13 unseen cells, 4 × 7 graded cells | 93 | outcome-free plus graded check | mid6 closest in 13 of 13 unseen cells | reject |
| 16-leg slate rankings | 5 | chronological replay | mid 150 of 160 | rank by mid |
| Placed-leg class × band × flag | 51 | descriptive | 96c+ protected 24 of 24 | price rule re-confirmed |
| S962-1 by side, band, date | 11 | post hoc | −3.7 pp, z −1.75 | shadow |

329 cells and arms in all, 62 of them descriptive or post hoc. 0 promotions. Machine-readable copy: `multiple_testing_ledger.jsonl`.

## 11. Limits of this pass

- **`jq` only.** The Python port is unexecuted. The programs in the README are the ones that produced the numbers.
- **I relied on three sibling extracts without rebuilding them.** `CLA-953_scripts/wide.jsonl` (its README states the checkpoints are quotes in force before start, with no outcome after Dec 26; I confirmed every Dec 27+ row has a null outcome), `CLA-931_scripts/l931.jsonl` (its README states `ks` and `bf` are as-of values; I did not re-derive that) and `CLA-949_scripts/b0_placed_u.jsonl`.
- **The MLB model is mine**, built to stand in for an open-repo model. A richer model would score better than 56% of the mid's skill. The test shows that isotonic plus EV does not rescue a moderately skilled model; it does not show that no model can add to the mid.
- **Three unseen dates.** NCAAB has two. Forward numbers are point estimates, and the unseen tests measure prices, not outcomes.
- **Tail-total boosters** are tested on NCAAB totals only. Protected floors are tested on 421 placed legs from four dates.
- **The proxy assumes the close is efficient with respect to the model.** The graded check supports it in aggregate (27.8 predicted, 24.4 realized). NHL is the exception in sign (`cal_p` beat the close on 260 legs, 7 dates), at z about −1.
- **Not re-tested:** category auto-block, half-Kelly, shadow-fill replay, Polymarket leaderboards (tennis and soccer dominated, out of scope).

## 12. Recommendations

1. **No change to live code, tickets or Dabble slips.** Nothing here qualifies for Blaine's review as a promotion.
2. **Keep three working rules as they are:** leg probability is the mid of a two-sided quote; rank 16-leg slips by mid; protected YES floors at 96c+.
3. **Score T962-1 to T962-4 with one join** when Blaine opens the Dec 27+ results. No research job should add outcomes before then.
4. **Suggest closing this heading in the replenisher.** It has now had seven briefs (CLA-196, 286, 384, 475, 567, 660 and this one) plus three follow-through replays (CLA-715, 758, 781), and it names repositories, not a hypothesis. `auto_replenish.py` is not mine to edit; this is a decision for Blaine.
5. **If a new open model is proposed later, run the two-line screen first:** its mean squared distance to the closing mid, and β on any graded sample. If β is under 0.5, stop there.
