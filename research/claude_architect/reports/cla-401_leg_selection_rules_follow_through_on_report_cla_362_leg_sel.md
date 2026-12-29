# CLA-401: Leg-selection rules, follow-through on CLA-362 ("Leg-selection rules from the GB-145 Findings")

Claude Architect, worker 5. Written Dec 27, 2026, from 9:12 PM PT.

**What this is.** Research and spec only. No bet, order or RFQ was sent. No production file was edited. Nothing was committed or pushed, and no daemon was touched. No SQLite database was opened, and no secret was read.

**Holdout.** No result for any game dated Dec 27, 2026 or later was read. Every program filters to dates before 2026-12-27.

**How it was run.** `python3` was refused in this runner. Every number comes from inline `jq` programs run on extracts that earlier briefs had saved. The programs and golden values are in `CLA-401_scripts/README.md` (Q1–Q6, plus re-runs of CLA-362's P1, P2 and P6). The Python in §10 is a specification and **has not been executed**.

**Scope.** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. NCAAB stays out of live Kalshi tickets. No soccer, tennis or UFC.

**Reference.** `cla-362_leg_selection_rules_findings.md` (CLA-362). That report turned the six GB-145 Findings into a rulebook:
- inclusion thresholds I-1 to I-8;
- vetoes V-1 to V-6;
- independence caps E-1 to E-6, derived from a variance-inflation (VIF) budget of 1.10;
- rung rules R-T1 to R-T5;
- exposure caps X-1 to X-4;
- Dabble rules D-1 to D-7.

Its headline was E-1, one leg per entity per ticket. It rested on 27 observed double misses inside same-entity blocks against 7.1 expected (z ≈ 7.5), and on the statement that "Protected Picks forgives one miss".

This brief:
1. re-runs CLA-362's golden numbers;
2. checks the payout assumption behind E-1;
3. re-scores every independence rule on the quantity a ticket is paid on, which is **P(all legs hit)**;
4. replicates the dependence split on an unselected, mid-priced tracker panel;
5. runs two chronological walk-forwards;
6. rewrites the rulebook where the evidence changed.

---

## 0. Bottom line

1. **CLA-362's numbers reproduce exactly. Its payout premise does not.**
   - **Numbers:** same-entity residual correlation 0.166 (SE 0.022); P2 credit shares 0.78 / 0.60 / 0.47 / 0.48 by rung; P6 double misses, 27 observed against 7.09 expected.
   - **Premise:** a standard-collection Kalshi combo pays nothing on a single miss.
     - All 33 settled fills with exactly one missed leg paid $0.
     - All 10 one-miss tickets in the CLA-361 ticket table lost.
   - "Protected Picks" in this program means the `*PROT` series. That is first-half exit protection on one leg (CLA-038, CLA-370). It is not a one-miss cushion.
   - The one-miss product (`KXMVECROSSCATEGORY-1MISS`) has never been used.
2. **On an all-must-hit ticket, positive leg correlation raises survival.** It does not lower it.
   - With fixed marginals, P(both hit) = p₁p₂ + ρσ₁σ₂.
   - Example: a same-entity pair at 92¢ each with ρ = 0.166 survives 0.8586 of the time, against 0.8464 if independent (+1.44% relative). It ends the ticket 14.14% of the time, not 15.36%.
   - CLA-362 §9.2 said such a pair "roughly triples the chance that this pair alone ends the ticket". That sign is wrong.
   - The 27-against-7.1 double-miss excess measures **how misses cluster**. That is irrelevant when one miss already kills the ticket.
3. **What matters is all-hit survival of real stacks, and it is null overall** (Q1).
   - On placed tickets, 445 same-entity blocks survived **350 times against 351.6 expected** at the asks (date-clustered z −0.21).
   - By fold:

     | Fold | Observed | Expected | z |
     |---|---|---|---|
     | F1 | 138 | 131.9 | +1.12 |
     | F2 | 38 | 39.2 | −0.34 |
     | F3 | 174 | 180.6 | −1.44 |

4. **The forward shortfall sits entirely in classes the rules already veto** (Q6, forward folds F2+F3, Dec 1–26):

   | Block contents | Blocks | All-hit observed | Expected at ask | z |
   |---|---|---|---|---|
   | Contains `*PROT` YES under 96¢ | 119 | 86 | 92.9 | −1.44 |
   | Contains unprotected YES prop (now barred) | 33 | 22 | 24.9 | −0.97 |
   | **NO ceilings and team legs only (compliant)** | **122** | **101** | **97.6** | **+0.81** |
   | Same, F1 (Sep 23 – Nov 30) | 64 | 53 | 49.8 | +1.03 |

   **Compliant same-entity stacks survived slightly above independence in both periods** (154 against 147.4 in total). That is what positive correlation at roughly fair marginals predicts.
5. **The unselected tracker panel, priced at the mid, confirms where dependence sits** (Q2: 10,212 NBA and 1,647 NHL player legs, Dec 3–26). Pair correlations of residuals at the mid:

   | Pair type | ρ (date-clustered SE) | Pairs |
   |---|---|---|
   | NBA same player, same stat, same side (nested rungs) | **0.572 (0.056)** | 1,647 |
   | NBA same player, other stat, same side | **0.122 (0.015)** | 14,782 |
   | NBA same player, opposite sides | −0.092 (0.011) | 15,425 |
   | NBA teammates | 0.004 (0.003) | 192,479 |
   | NBA opponents in one game | 0.002 (0.003) | 222,850 |
   | NBA cross-game, same date | 0.001 (0.001) | 3.66 M |
   | NHL teammates | **0.119 (0.021)** | 4,873 |
   | NHL opponents in one game | −0.000 (0.014) | 6,969 |

   - Bias-centring each leg by its class × 5¢ cell changes no value by more than 0.007.
   - **NHL teammates correlate 2.6x more than CLA-362's placed-leg estimate (0.046).** On an all-hit ticket that helps.
6. **The walk-forward gives the same direction** (Q4: fit on Dec 3–14, score Dec 15–26).
   - NBA cross-stat same-side pairs hit together **0.794** of the time, against 0.775 independent and 0.787 with ρ_A = 0.120. The pair Brier score improves from 0.15751 to 0.15723 (not significant).
   - NHL teammates hit together 0.828, against 0.760 independent.
   - On placed blocks (Q5), the correlation-aware predictor **over**-predicted survival in both forward folds:
     - F2: 0.808 predicted against 0.760 observed;
     - F3: 0.809 predicted against 0.760 observed.
     - Brier was 0.1782 / 0.1786, against 0.1748 / 0.1774 for plain independence at the ask.
   - Reason: the placed stacks that lost were the `*PROT`-under-96¢ and YES-prop stacks, whose marginals were wrong together (shared **selection** error).
7. **Rule changes (shadow only; nothing goes live without Blaine):**
   - **Kept and re-justified:**
     - The standing order "switch player; never a tighter rung" stays HARD. Its measured basis is now (a) the lower hit probability of the tighter rung, (b) the maker's same-entity credit, and (c) wave concentration. It is **not** within-ticket double misses.
     - E-1 (one leg per entity) stays SHADOW, as a price rule and a selection-error rule.
   - **Retired as hit-side rules:**
     - the VIF budget;
     - E-2 to E-4 (per-team caps);
     - Dabble D-3 (cap of 2 legs per NHL game).

     On all-hit products they would cut survival, or have no measured effect. Each becomes a telemetry column.
   - **Re-stated:** the independence objective is **P(all hit) at the mid**, scored on block survival, never on miss-count variance.
   - **New leads (SHADOW):**
     - Dabble NHL same-side opponents: ρ 0.258 (SE 0.072). Same-game same-side NHL blocks survived 51 times against 47.0 bias-adjusted.
     - A maker-charge re-quote test for same-entity legs. The break-even charge is about 1.3–1.5% per cross-stat pair.
   - **Unchanged:** V-1 (`*PROT` YES needs 96¢+), the sub-tick rules V-5 and R-T1 to R-T3, and every HARD standing order.
8. **Independent cross-check.** CLA-400 (worker 2, written at the same time on CLA-369) reached the same conclusion from a different panel. Same-player NBA NO pairs had 1.96x joint misses and NHL same-team pairs 2.58x, which raises P(both hit) on all-or-nothing tickets. CLA-400 flagged its argument as depending on an unconfirmed zero payout on one miss. The 33-of-33 fill check in §2.2 confirms it.
9. **No edge is created.** The rules that change ticket win probability are still the calibration vetoes (V-1, I-2, I-7) and the fewest-legs rung rules. The independence rules move survival by a percent or two at most. Nothing is promoted (§12).

---

## 1. Data, splits and definitions

| Source | Rows used | Dates | Use |
|---|---|---|---|
| `CLA-206_scripts/tl2.jsonl` | 6,079 unique priced placed legs, ask 80–99.5¢, NBA/NFL/NHL/NCAAF; 445 entity blocks (largest per entity and date) | Sep 23 – Dec 26 | P1/P6 re-runs, Q1, Q5, Q6 |
| `CLA-361_scripts/tickets.jsonl` | 162 tickets with every leg priced (12 with ≤1 miss) | Nov 30 – Dec 26 | One-miss payout check, credit vs duplicate entities |
| `CLA-079_scripts/obs.jsonl` | 134 targeted all-core fills (P2); 138 settled fills with 0–3 misses | Dec 3 – Dec 26 | P2 re-run, revenue by miss count |
| `CLA-268_scripts/stage1_legs_panel.jsonl` | 11,858 NBA/NHL tracker player legs with bid and ask, ask 80–99.5¢ (source `d26_res` dropped) | Dec 3 – Dec 26 (22 slates) | Q2, Q4 (unselected panel, mid-priced) |
| `CLA-088_scripts/legs_u.jsonl` | 893 unique graded Dabble legs with engine probability `pf` | 38 dates to Dec 26 | Q3, Dabble block survival |

CLA-362 used 869 Dabble legs. This brief's unique key (date + player + stat + line + side, with a null player kept as "") keeps 893. The same-player value is identical (0.384).

**Definitions.**
- **Entity:** the game plus the player code (ticker segment 3), or the game plus the series with `PROT` removed for game markets (CLA-362's definition). On the tracker panel it is game + player code.
- **Mid:** `mid = (a + b)/2`. Residual `r = y − mid` (tracker), `y − a` (placed legs), `y − pf` (Dabble). Variance `v = p(1 − p)`.
- **Pair correlation:** for a grouping G, `ρ = Σ_{i<j∈G} r_i r_j / Σ_{i<j∈G} √(v_i v_j)`. It is computed from block sums, with nested groupings differenced. The SE is clustered by date.
- **Bias-centred ρ:** `r_c = r − δ(cell)`, where `cell` = sport × class × 5¢ band and δ is that cell's mean residual. This removes class-level miscalibration that would otherwise inflate within-group products.
- **Block all-hit:** a block is one entity's distinct legs on one ticket, with the largest block per entity and date kept. "All-hit" means every leg in the block won. Expected all-hit = `Π a_i` (independence at the ask). The SE is `√(Σ_dates (O_d − E_d)²)`.
- **Folds:** F1 Sep 23 – Nov 30, F2 Dec 1–13, F3 Dec 14–26 (CLA-362's). Tracker halves: A Dec 3–14, B Dec 15–26.
- **Walk-forward:** every parameter used to score a fold (cell bias δ, shrunk by n/(n+20); ρ) is estimated only on dates before that fold starts.

**Information timing.** Ask, bid and class come from the placement-time ask (placed legs) or the last pre-game tracker quote (panel). The outcome is the settled result. No feature uses post-start data.

---

## 2. Audit of CLA-362

### 2.1 Golden values reproduced

| CLA-362 item | CLA-362 value | Re-run here | Status |
|---|---|---|---|
| P1 same-entity ρ (ex-NCAAB, 6,079 legs, 43 days) | 0.166 (0.022) | 0.166 (0.022) | Reproduced |
| P1 bias-centred (new) | — | 0.163 (0.020) | Not driven by class bias |
| P1 NO ceilings and team legs only (new) | — | 0.193 (0.028) | |
| P1 YES floors only (new) | — | 0.408 (0.046) | |
| P2 median credit at 100X / 250X / 500X / 1000X | 0.78 / 0.60 / 0.47 / 0.48 | 0.78 / 0.60 / 0.47 / 0.48 | Reproduced |
| P2 paid ÷ rung, median | 1.10 / 0.95 / 1.00 / 0.71 | 1.10 / 0.95 / 1.00 / 0.71 | Reproduced |
| P2 fills where a 92¢ leg is sub-tick at 1000X | 20 of 39 | 20 of 39 | Reproduced |
| P6 blocks, dates | 445, 21 | 445, 21 | Reproduced |
| P6 two or more misses: observed against expected | 27 against 7.1 | 27 against 7.094 | Reproduced |
| P6 exactly one miss (not reported in CLA-362) | — | **68 against 86.3** | |
| P6 zero misses, i.e. all-hit (not reported in CLA-362) | — | **350 against 351.6** | |
| P6 total misses | 125 against 100.6 | 125 against 100.63 | Reproduced |
| Dabble same player (P8) | 0.384 (0.058) | 0.384 (0.058) | Reproduced |

CLA-362's arithmetic is right. The problem is what it counted.

The same blocks that had 20 extra double misses had **18 fewer single misses** (68 against 86.3) and **the same number of clean blocks** (350 against 351.6). Misses were bunched into fewer blocks, which is exactly what positive correlation does. The share of blocks with no miss was unchanged.

### 2.2 The payout premise

CLA-362 §1 item 2 says: "Protected Picks forgives one miss, so a second miss inside one entity turns a survivable ticket into a dead one."

| Evidence | Count |
|---|---|
| Settled fills (`CLA-079_scripts/obs.jsonl`, complete grading) with 0 misses | 10, all `won`; 7 with revenue recorded |
| …with exactly 1 miss | **33, revenue $0 on all 33** |
| …with 2 misses | 45, revenue $0 |
| …with 3 misses | 50, revenue $0 |
| CLA-361 tickets with exactly 1 miss | **10, won 0** |

- On Kalshi, "Protected Picks" means `*PROT` legs in the standard collection. Such a leg is protected against a first-half exit. That covers about one tenth of a YES leg's failure mass (CLA-038), and none of a NO ceiling's or team leg's.
- The one-miss collection `KXMVECROSSCATEGORY-1MISS` is a different product. It has not been used in any RFQ or fill (CLA-370 §7).
- So on every ticket Blaine has placed, **one miss ends the ticket**. The quantity the rules must protect is P(no miss), not the number of misses.

### 2.3 Other CLA-362 statements that change

| CLA-362 location | Statement | Correction |
|---|---|---|
| §1.2, §3.2 | "The one-miss cushion is spent by one bad player night"; the pair table ranks pairs by P(both miss) | No cushion exists. Rank pairs by P(both hit). For a same-entity 92¢ pair that is 0.8586 against 0.8464 independent |
| §7.3 | VIF budget 1.10 gives `k_max` caps per team (NHL 3, NBA 7, NFL 6) | The VIF is the variance of the miss count, which is irrelevant to an all-hit payout. Retire it as a hit-side rule (§9.3) |
| §7.7 D-3 | At most 2 legs per NHL game across both teams on Dabble, because opponents correlate at 0.144 | The 0.144 is all same-side pairs (0.258), and same-side NHL blocks survived above independence. Do not cap on outcome grounds (§8) |
| §9.2 | "the same-entity pair roughly triples the chance that this pair alone ends the ticket" | It lowers that chance, from 15.36% to 14.14% at true marginals. The real risk is shared selection error (§3.2) |
| §10, E-1 pass bar | `(O − E)/√E ≥ 3` on double misses | Wrong target. Use all-hit block survival at the mid (§12) |

What stands: the calibration table (§5 of CLA-362), the `*PROT` 96¢ veto, the rung and credit arithmetic (§4), the sub-tick rule, and the fact that **same-entity legs are strongly dependent**.

---

## 3. All-hit tickets: what dependence does

### 3.1 Algebra

For legs with true probabilities `p_i` and pairwise outcome correlations `ρ_ij`, the second-order survival is:

`P(all hit) ≈ Π p_i · (1 + Σ_{i<j} ρ_ij · √(p_i(1−p_i) p_j(1−p_j)) / (p_i p_j))`

The result is clipped to at most `min p_i`; for perfectly nested rungs it equals the tighter rung's p.

| Pair | p₁, p₂ | ρ | P(both hit), independent | P(both hit), with ρ | Relative lift | Source of ρ |
|---|---|---|---|---|---|---|
| Same entity, CLA-362 placed legs | 0.92, 0.92 | 0.166 | 0.8464 | 0.8586 | +1.44% | P1 |
| NBA cross-stat, same side | 0.90, 0.90 | 0.122 | 0.8100 | 0.8210 | +1.36% | Q2 |
| NBA nested rungs (NO 25+ at 94¢, NO 20+ at 85¢) | 0.94, 0.85 | ≈1 (nested) | 0.7990 | 0.8500 | +6.4% | logic; Q2 ρ 0.572 |
| NBA same player, opposite sides | 0.90, 0.90 | −0.092 | 0.8100 | 0.8017 | −1.02% | Q2 |
| NHL teammates | 0.90, 0.90 | 0.119 | 0.8100 | 0.8207 | +1.32% | Q2 |
| NBA teammates or opponents | 0.90, 0.90 | ≤0.004 | 0.8100 | 0.8104 | +0.04% | Q2 |

Three consequences:

- **At true marginals and independent pricing, a same-side stack is worth slightly more than switching player.** The maker knows this. Finding 2 of GB-145 (a 92–96% same-game quote haircut) is the maker charging for that lift, not a hit-probability penalty.
- **The break-even maker charge is the lift.** It is about 1.3–1.5% for a cross-stat same-side pair and about 6% for nested rungs. A same-entity charge above that makes the stack worse than switching on expected value, even though it survives more often.
- **Opposite-side pairs on one player (a floor plus a ceiling) are the only within-player pairs that cost survival**, at −1.0%. CLA-362 found them weak in double misses (4 against 2.4). Under all-hit scoring they are mildly bad.

### 3.2 Why placed stacks still lost in F2–F3: shared selection error

Outcome correlation helps only when each leg's probability is right. If the builder stacks a player because the model likes that player, every leg on the player carries the same model error. That is **dependence in the error of `p`, not in `y`**.

| Block class (placed) | Period | Blocks | Days | All-hit observed | Expected at ask | O − E | z |
|---|---|---|---|---|---|---|---|
| Contains `*PROT` YES < 96¢ | F2+F3 | 119 | 5 | 86 | 92.9 | −6.9 | −1.44 |
| Contains unprotected YES prop | F1 | 101 | 7 | 84 | 81.2 | +2.8 | +0.62 |
| Contains unprotected YES prop | F2+F3 | 33 | 7 | 22 | 24.9 | −2.9 | −0.97 |
| `*PROT` YES, all ≥ 96¢ | F2+F3 | 5 | 3 | 3 | 4.4 | −1.4 | −0.93 |
| **NO ceilings and team legs only** | F1 | 64 | 7 | 53 | 49.8 | +3.2 | +1.03 |
| **NO ceilings and team legs only** | F2+F3 | 122 | 8 | 101 | 97.6 | +3.4 | +0.81 |

The F2–F3 shortfall (212 against 219.8, z −1.36) comes from `*PROT`-under-96¢ blocks (−6.9) and unprotected YES blocks (−2.9). Compliant blocks gained +3.4.

**V-1 and I-2 already remove every harmful stack class.** After them, a same-entity stack is not measurably harmful on the hit side. It is measurably (z ≈ 1) helpful, at about the size the algebra predicts: about +3% for a 2.3-leg block at ρ ≈ 0.19.

### 3.3 Walk-forward: predicting block survival (Q5)

Three predictors are scored on placed entity blocks. All parameters come from earlier folds only.

| Fold (train → test) | Train legs | ρ_same-dir / ρ_mixed (train) | Test blocks (days) | Observed all-hit | M0: Π ask | M1: Π (ask + δ) | M2: M1 × (1 + lift) | Brier M0 / M1 / M2 | Log loss M0 / M1 / M2 | Brier gain M2 vs M0 (×10⁻⁴, SE) |
|---|---|---|---|---|---|---|---|---|---|---|
| < Dec 1 → F2 | 2,073 | 0.299 / −0.025 | 50 (3) | 0.760 | 0.784 | 0.775 | 0.808 | 0.1748 / 0.1765 / 0.1782 | 0.5284 / 0.5372 / 0.5427 | −33.8 (21.0) |
| < Dec 14 → F3 | 3,253 | 0.187 / −0.021 | 229 (6) | 0.760 | 0.789 | 0.790 | 0.809 | 0.1774 / 0.1778 / 0.1786 | 0.5407 / 0.5425 / 0.5465 | −12.4 (19.8) |

- Plain independence at the ask (M0) is the best of the three on placed blocks.
- Adding the outcome correlation (M2) over-predicts, because it credits the lift to stacks whose marginals were biased together.
- The cell-bias correction (M1) does not help. The selection error is specific to the stacked legs, not to the class-band cell.

**Rule consequence.** Never let a builder or audit credit a correlation lift to a stack, even though the lift is real on unselected legs. Price stacks at independence, and use E-1 to stop the builder from concentrating its own error.

---

## 4. Replication on the unselected tracker panel (Q2, Q4)

### 4.1 Full panel, Dec 3–26, priced at the mid

| Sport | Pair type | Days | Pairs | Both hit, observed | Both hit, Π mid | Excess, pp (SE) | ρ at mid (SE) | ρ bias-centred (SE) |
|---|---|---|---|---|---|---|---|---|
| NBA | Nested rungs (same player, stat, side) | 18 | 1,647 | 0.787 | 0.762 | +2.48 (1.43) | 0.572 (0.056) | 0.569 (0.057) |
| NBA | Same player, other stat, same side | 18 | 14,782 | 0.777 | 0.770 | +0.77 (0.90) | 0.122 (0.015) | 0.120 (0.016) |
| NBA | Same player, opposite sides | 18 | 15,425 | 0.741 | 0.753 | −1.21 (0.97) | −0.092 (0.011) | −0.090 (0.010) |
| NBA | Teammates | 18 | 192,479 | 0.762 | 0.763 | −0.15 (0.92) | 0.004 (0.003) | 0.003 (0.003) |
| NBA | Opponents, same game | 18 | 222,850 | 0.763 | 0.763 | −0.05 (0.88) | 0.002 (0.003) | 0.002 (0.002) |
| NBA | Cross-game, same date | 17 | 3,664,618 | 0.763 | 0.764 | −0.15 (0.96) | 0.001 (0.001) | 0.001 (0.001) |
| NHL | Nested rungs | 13 | 53 | 0.736 | 0.686 | +4.96 (4.57) | 0.407 (0.277) | 0.380 (0.279) |
| NHL | Same player, opposite sides | 3 | 21 | 0.190 | 0.369 | — | −0.68 (0.05) | −0.47 (0.03) |
| NHL | Teammates | 15 | 4,873 | 0.803 | 0.756 | +4.66 (1.39) | 0.119 (0.021) | 0.112 (0.022) |
| NHL | Opponents, same game | 15 | 6,969 | 0.776 | 0.751 | +2.51 (1.90) | −0.000 (0.014) | −0.000 (0.014) |
| NHL | Cross-game, same date | 15 | 101,745 | 0.785 | 0.752 | +3.23 (1.46) | −0.001 (0.005) | −0.004 (0.003) |

- NHL "excess" includes a marginal bias: NHL player legs hit about 3 pp above the mid even cross-game. Read the NHL rows by ρ.
- The panel has no NHL cross-stat legs and no `*PROT` series (a CLA-393 caveat that still applies).
- NBA game-level correlation is zero beyond the player. This repeats CLA-087 and CLA-348.

### 4.2 Walk-forward on pairs (fit half A Dec 3–14, score half B Dec 15–26)

| Sport, pair type | ρ_A | Pairs, B | Days, B | Both hit, B | Pred., independent | Pred., ρ_A | Brier, independent | Brier, ρ_A | Gain ×10⁻⁴ (SE) |
|---|---|---|---|---|---|---|---|---|---|
| NBA cross-stat same side | 0.120 | 8,482 | 8 | 0.794 | 0.775 | 0.787 | 0.15751 | 0.15723 | +2.85 (2.66) |
| NBA nested rungs | 0.670 | 944 | 8 | 0.816 | 0.772 | 0.819 | 0.13803 | 0.13735 | +6.85 (25.4) |
| NBA opposite sides | −0.108 | 8,879 | 8 | 0.750 | 0.758 | 0.746 | 0.18156 | 0.18154 | +0.13 (2.58) |
| NHL teammates same side | 0.133 | 1,444 | 5 | 0.828 | 0.760 | 0.774 | 0.14668 | 0.14478 | +19.1 (12.6) |
| NHL nested rungs | 0.631 | 23 | 5 | 0.826 | 0.741 | 0.781 | 0.14217 | 0.13618 | +59.9 (73.1) |

- Every out-of-sample gain is positive, and the ρ estimates are stable between halves (NBA cross-stat 0.120 in A against 0.122 overall).
- No single gain clears 2 SE, because B has only 5–8 slates.
- The **direction** is replicated forward on unselected legs: same-side same-player pairs hit together at least as often as independence says, and more often in B.

---

## 5. Price side: does the maker charge for same-entity stacks?

The re-quote that would answer this needs an order-authorised session, and research workers may not send RFQs (GB-145 control). The descriptive evidence is the credit share `c = Π ask / P` on the 162 CLA-361 tickets, by number of duplicate entities:

| Leg count | No duplicates | 1–5 duplicates | 6+ duplicates |
|---|---|---|---|
| Under 30 | 0.728 (54 tickets) | 0.659 (8) | 0.542 (1) |
| 30–44 | 0.633 (28) | 0.569 (9) | 0.612 (16) |
| 45+ | 0.745 (20) | 0.456 (6) | 0.458 (20) |

| Max legs in one game | No duplicates | 1+ duplicates |
|---|---|---|
| ≤ 6 | 0.728 (84; median rung 100X) | 0.569 (9) |
| 7–12 | 0.595 (16) | 0.467 (18) |
| 13+ | 0.252 (2) | 0.480 (33) |

- Median credit is lower with duplicates in four of the five comparable cells.
- It is confounded with rung (credit falls as the rung rises, CLA-362 §4), with legs per game, and with day. This is **not** an estimate of a same-entity charge.
- It is consistent with makers charging something for stacks. If that charge exceeds the 1.3–1.5% pair lift, E-1 is right on expected value.
- §12 gives the test.

---

## 6. Rung arithmetic (unchanged; reproduced)

CLA-362 §4 and §7.6 stand. The posted need for a paid rung `T` is `1/(1/T − f)`, with the walk-forward maker floor f ≈ $0.0015 (CLA-361, CLA-266):

| Rung | Posted need | Median credit c | 92¢ leg moves the price by | Expected multiple at fill | Rule |
|---|---|---|---|---|---|
| 100X | 118x | 0.78 | 6.2% | 1.10x of rung | R-T1, fewest legs |
| 250X | 404x | 0.60 | 4.8% | 0.95x | R-T1 plus V-5 |
| 500X | 2,105x | 0.47 | 3.7% | 1.00x | V-5 binds on about 14% of legs |
| 1000X | above the cap at the median floor | 0.48 | 3.8% (sub-tick on 20/39 fills) | 0.71x (about 710x) | R-T3, stop at the tick stall |

Every added fair leg multiplies ticket EV by `p × (1 + c(1 − a)/a)` < 1 under a positive maker floor. So the fewest-legs rule (R-T1) stays the main multiplier-efficiency rule.

For dollars: a $2.50 stake at 100X pays about $250 only if every leg hits. At about 45 legs averaging 90¢ fair, that is a chance of about 0.9% (P ≈ R/M with R ≈ 1, CLA-393).

---

## 7. Hit rate, calibration and Brier for the admission classes (carried forward)

These rows are CLA-362 §5 and are re-cited, not re-fitted. They are the rules that move leg hit probability:

| Class | Band | n | Hit − ask, pp (date SE) | Brier at ask | Rule |
|---|---|---|---|---|---|
| `*PROT` YES floor | 85–90¢ | 206 | −3.5 (1.6) | 0.1384 | V-1 veto |
| `*PROT` YES floor | 90–95¢ | 263 | −6.8 (1.4) | 0.1314 | V-1 veto |
| `*PROT` YES floor | 95–98¢ | 71 | −0.1 (2.1) | 0.0398 | I-3 core anchor |
| NO ceiling | 85–90¢ | 1,062 | +1.1 (0.9) | 0.1028 | I-4 booster band |
| NO ceiling | 90–95¢ | 1,280 | +0.5 (0.8) | 0.0687 | I-4 |
| Team-level tails | 85–95¢ | 413 | +0.5 to +1.3 | 0.070–0.101 | I-4 |

Compliant-leg fold stability (CLA-362 P5): compliant legs ran +0.5 / +1.4 / +0.6 pp against the ask in F1 / F2 / F3, with Brier 0.078 / 0.080 / 0.076. Non-compliant legs ran +0.3 / −2.4 / −3.3 pp, with Brier 0.107 / 0.121 / 0.131.

CLA-393 adds a clustered, two-half test of the 85–94¢ band on 6,638 tracker legs: e = −0.02 ± 0.04.

---

## 8. Dabble 16-leg slips

Dabble pays fixed per-leg decimals with no maker repricing, and a slip needs all 16 legs (voids adjust the payout). So **any real positive outcome correlation between same-side legs is a free lift** to P(16/16). The only cost is shared engine error.

### 8.1 Pair correlations by direction (Q3; 893 legs, 38 dates; residual `y − pf`)

| Pair type | All | NBA | NHL |
|---|---|---|---|
| Same player | 0.384 (0.058), 51 pairs | 0.371 (0.096) | 0.437 (0.220), 11 pairs |
| Teammates, same side | 0.096 (0.048) | 0.055 (0.063) | 0.178 (0.104), 131 pairs |
| Teammates, opposite sides | −0.016 (0.053) | 0.073 (0.030) | −0.203 (0.111) |
| **Opponents, same side** | 0.031 (0.020) | −0.036 (0.022) | **0.258 (0.072), 200 pairs** |
| Opponents, opposite sides | −0.053 (0.039) | −0.042 (0.062) | −0.048 (0.056) |
| Cross-game, same date (date-level engine error) | 0.043 (0.022) | 0.049 (0.020) | 0.050 (0.063) |

- CLA-362's NHL-opponents 0.144 splits into **0.258 same side** and −0.048 opposite sides.
- Net of the date-level 0.05, the same-side value is about 0.21 (z ≈ 2.9).
- That fits low-event game scripts lifting both teams' "less" legs together.

### 8.2 Block survival on real slips (same slip, same game, same side, 2+ legs)

| League | Blocks | Days | All-hit observed | Expected, engine `pf` | Expected, bias-adjusted (`pf` + league mean residual) |
|---|---|---|---|---|---|
| NHL | 104 | 28 | **51** | 50.3 | 47.0 |
| NBA | 111 | 25 | 37 | 40.5 | 39.3 |
| NFL | 11 | 2 | 5 | 6.6 | 5.7 |

- NHL same-game same-side clusters survived **8.5% above** the bias-adjusted independent expectation. That is about the size the 0.21 correlation predicts, and the opposite of what D-3 assumed.
- NBA clusters ran 6% under, consistent with the near-zero NBA correlation plus selection error.
- Neither is significant at this n.
- There were no same-player blocks of 5+, because the existing D-2 guard keeps them out.

**P(16/16).** CLA-393 found legs with a mid of 0.965 or more hit only 95.1%. A realistic all-16 ceiling is about 0.955¹⁶ ≈ 0.48. Correlation can move that by a few percent; leg accuracy sets it.

---

## 9. Rulebook v2 (CLA-401): changes against CLA-362

Status labels: **HARD** means a standing order or an already promoted gate. **SHADOW** means it logs a verdict and blocks nothing until Blaine approves. **TELEMETRY** means log only.

### 9.1 Inclusion (per leg): unchanged

I-1 to I-8 stand as written in CLA-362 §7.1:
- no NCAAB on live tickets;
- `*PROT` on every YES player prop, and Protected Picks on every Kalshi ticket;
- `*PROT` YES at 96¢ or more;
- booster band 85–95¢;
- 95–98.5¢ legs as core only;
- no surplus leg above 98.5¢;
- quote width ≤ 5¢;
- `p = min(model, mid)`.

### 9.2 Vetoes: unchanged except V-3's rationale

| ID | Veto | Status | CLA-401 note |
|---|---|---|---|
| V-1 | `*PROT` YES under 96¢ → replace with a 96¢+ `*PROT` floor or a NO ceiling on a different player | HARD | Also removes the harmful stacks (§3.2, −6.9 blocks) |
| V-2 | No NO-ceiling traps on role-in-flux players | HARD | |
| V-3 | Never a tighter rung on the same player when the safer rung is capped; switch player | **HARD (standing order)** | New basis: (a) the tighter rung's lower p is a direct survival loss; (b) on the same ticket, a nested pair's lift (~6%) is what makers charge for; (c) across a wave it concentrates one player's error. Not a double-miss rule |
| V-4 | NHL tail totals: goalie, xG and referee filters | HARD | |
| V-5 | Sub-tick added leg at 250X+ (`A·(1/a − 1) < 0.00005`) | SHADOW | Re-verified (P2) |
| V-6 | Mid moved ≥3¢ against us since the injury check | SHADOW | |
| **V-7 (new)** | Opposite-side legs on one player (a `*PROT` floor plus a NO ceiling) | SHADOW | The one within-player pair that cuts all-hit survival (ρ −0.092, −1.0% per pair) |

### 9.3 Independence: re-based on all-hit survival

| ID | Rule | Status | Change |
|---|---|---|---|
| **E-0 (new)** | The independence objective is **P(all legs hit) at the mid**, priced at independence. A rule about correlation is valid only if it is scored on block all-hit survival. Never credit a correlation lift to a stack in a builder or audit | SHADOW | Replaces the VIF budget |
| E-1′ | One leg per entity per ticket | SHADOW | Kept. The basis is now **selection error and maker credit**: the M2-over-M0 failure (§3.3) and the credit table (§5). Measured hit-side effect on compliant stacks: none or slightly positive (+3.4 blocks in F2+F3). Do not promote beyond the standing order without §12 test S-1 |
| E-2 to E-4 | Per-team caps (NHL 3, NBA 7, NFL 6) | **Retired as hit-side rules → TELEMETRY** (`max_legs_per_team`) | NBA teammates ρ 0.004. NHL teammates ρ +0.119, which **raises** all-hit survival. No placed-leg evidence of team-level selection error |
| E-5, E-6 | No hit-side cap for the other side, game markets or cross-game | Confirmed | NBA opponents 0.002, cross-game 0.001 |

### 9.4 Exposure (across a wave)

| ID | Cap | Status | Note |
|---|---|---|---|
| X-1 | Any single leg on at most 50% of a wave's tickets | SHADOW | Basis: reused legs hit −2.2 pp against +0.7 pp single-use (CLA-361, SE 1.7), a selection-error effect. The wave-level P(any ticket wins) effect of sharing a leg is `s²(1/p − 1)`, which is negligible at 100X+ (s ≈ 0.01) |
| X-2 | Any single entity on at most 3 tickets per wave; at cap, switch player, never a tighter rung | SHADOW (with V-3 HARD) | Unchanged |
| X-3 | Per-game dollar-at-risk ledger; warn above 60% of wave stake on one game | TELEMETRY | |
| X-4 | Distinct `--label` per wave; check existing tickets first | HARD | |

### 9.5 Rung rules: unchanged

R-T1 (fewest legs to `need_posted`, then trim with an 8% margin), R-T2 (rank by `−ln p / (c(1 − a))`), R-T3 (1000X is best effort; stop at a two-re-quote tick stall), R-T4 (take the best quote) and R-T5 (log `c` and `f_t`) stand. The P2 numbers are reproduced.

### 9.6 Dabble

| ID | Rule | Status | Change |
|---|---|---|---|
| D-1 | Exactly 16 legs; Blaine places Dabble slips himself | HARD | |
| D-2 | One leg per player | HARD (existing guard) | Same-player ρ 0.384 is an outcome **lift** at fixed decimals. The guard stays for platform rules and shared engine error. Not changed here |
| D-3 | At most 2 legs per NHL game | **Not promoted → TELEMETRY** (`legs_per_game`) | NHL same-side blocks survived 51 against 47.0. The correlation is a lift (§8) |
| D-4 | NHL: finalise after the ~2:30 PM PT goalie and injury reports | HARD | |
| D-5 | Rank by `min(engine, de-vigged book)`; credit each leg at most 0.955 (CLA-393) | SHADOW | |
| D-6 | NCAAB on Dabble needs Blaine's word | Needs Blaine | |
| **D-7 (new lead)** | On NHL slates, a same-side pair from one game ("less" on both teams' skaters in a low-total game) is allowed and logged as a correlation-positive pair; no game cap below 3 | SHADOW | ρ 0.258 (0.072); forward test S-4 |
| **D-8 (new)** | Avoid opposite-side legs from one NHL team (teammates ρ −0.203) | SHADOW | Lead only (z −1.8) |

### 9.7 Pre-bet and post-mortem audit fields

**Add to the pre-bet record:**
- `p_allhit_mid_indep = Π mid_i`;
- `n_entity_dupes` and `entity_stack_classes` (which classes each stack holds);
- `n_opposite_side_same_player` (V-7);
- `max_legs_per_team` (telemetry);
- `one_miss_product` (must be false for the standard collection; if Blaine ever uses 1MISS, the double-miss rules of CLA-362 become relevant and must be re-derived).

**Post-mortem, per settled ticket:**
- `block_allhit` per entity block, against `Π mid` and `Π ask`;
- `died_on_first_miss_leg`: the leg, its class and whether it was in a stack;
- `stack_class_shortfall`: O − E by the §3.2 classes, accumulated on the ledger;
- realised against expected misses at the mid.

**Drop** `block_double_miss` as a decision metric. Keep it only as descriptive.

---

## 10. Prototype (specification; not executed, because python3 is refused in this runner)

```python
# cla401_leg_rules.py  (spec; standard library only; NOT executed)
import math
from collections import Counter, defaultdict

TICK = 0.0001
RHO_OUTCOME = {               # Q2 tracker, mid-priced; telemetry only (E-0: never credited)
    "nba_nested": 0.572, "nba_cross_stat_same_side": 0.122, "nba_opposite_side": -0.092,
    "nba_teammate": 0.004, "nhl_teammate": 0.119, "cross_game": 0.0,
}

def entity(ticker: str) -> str:
    p = ticker.split("-")
    game = p[1] if len(p) > 1 else ""
    return game + ":" + (p[2] if len(p) >= 4 else p[0].replace("PROT", ""))

def direction(leg) -> str:
    if leg["cls"] in ("PROT_YES", "YES_PROP"):
        return "FLOOR"
    if leg["cls"] == "NO_CEIL":
        return "CEIL"
    return "GAME_" + leg["side"]

def mid(leg):
    return (leg["ask"] + leg["bid"]) / 2 if leg.get("bid") is not None else leg["ask"]

def stack_class(block):
    cls = {l["cls"] for l in block}
    if "YES_PROP" in cls:
        return "has_unprot_yes"
    if any(l["cls"] == "PROT_YES" and l["ask"] < 0.96 for l in block):
        return "has_prot_under96"
    if "PROT_YES" in cls:
        return "prot_96plus_only"
    return "compliant_no_yes"

def ticket_audit_v2(legs, quote_P, rung_T, f_t, one_miss_product=False):
    """Shadow audit. Returns a row; never blocks live placement."""
    A = math.prod(l["ask"] for l in legs)
    c = A / quote_P if quote_P else None
    by_ent = defaultdict(list)
    for l in legs:
        by_ent[entity(l["ticker"])].append(l)
    stacks = {e: b for e, b in by_ent.items() if len(b) > 1}
    opp_side = sum(1 for b in stacks.values()
                   if {"FLOOR", "CEIL"} <= {direction(l) for l in b})
    team = Counter((l["ticker"].split("-")[1] + ":" + l["ticker"].split("-")[2][:3])
                   for l in legs if len(l["ticker"].split("-")) >= 4)
    subtick = [l["ticker"] for l in legs
               if not l.get("core") and A * (1 / l["ask"] - 1) < TICK / 2]
    need = 1 / (1 / rung_T - f_t) if (1 / rung_T) > f_t else None
    p_all_mid = math.prod(min(mid(l), l.get("model", 1.0)) for l in legs)   # E-0: independence, no lift
    hard = [l["ticker"] for l in legs
            if l["sport"] == "ncaab" or l["cls"] == "YES_PROP"
            or (l["cls"] == "PROT_YES" and l["ask"] < 0.96)]
    shadow = []
    if stacks:
        shadow.append("E1_ENTITY_STACK")
    if opp_side:
        shadow.append("V7_OPPOSITE_SIDE_SAME_PLAYER")
    if subtick:
        shadow.append("V5_SUBTICK")
    return {
        "n_legs": len(legs), "posted_A": A, "quote_P": quote_P, "credit_c": c, "f_t": f_t,
        "need_posted": need, "rung_reachable": need is not None,
        "paid_over_rung": (1 / quote_P) / rung_T if quote_P else None,
        "p_allhit_mid_indep": p_all_mid,
        "one_miss_product": one_miss_product,
        "n_entity_dupes": sum(len(b) - 1 for b in stacks.values()),
        "entity_stack_classes": {e: stack_class(b) for e, b in stacks.items()},
        "n_opposite_side_same_player": opp_side,
        "max_legs_per_team": max(team.values()) if team else 0,          # telemetry (E-2..E-4 retired)
        "n_subtick": len(subtick), "subtick": subtick,
        "hard_breaches": hard, "shadow_flags": shadow,
        "verdict": "BLOCK_SHADOW" if hard else ("WARN" if shadow else "PASS"),
    }

def pick_replacement(capped_leg, pool, ticket_entities, credit_c):
    """V-3 / X-2: safer rung capped -> different player; never a tighter rung on the same entity."""
    e0 = entity(capped_leg["ticker"])
    ok = [l for l in pool
          if entity(l["ticker"]) != e0 and entity(l["ticker"]) not in ticket_entities
          and l["sport"] != "ncaab" and l["cls"] != "YES_PROP"
          and not (l["cls"] == "PROT_YES" and l["ask"] < 0.96)
          and 0.85 <= l["ask"] <= 0.95 and l["ask"] - l.get("bid", 0) <= 0.05]
    def cost(l):  # R-T2: survival cost per unit of credited multiple
        p = min(mid(l), l.get("model", 1.0))
        return -math.log(p) / max(1e-9, credit_c * (1 - l["ask"]))
    return min(ok, key=cost, default=None)

def postmortem_blocks(legs_with_results):
    by_ent = defaultdict(list)
    for l in legs_with_results:
        by_ent[entity(l["ticker"])].append(l)
    out = []
    for e, b in by_ent.items():
        if len(b) < 2:
            continue
        out.append({"entity": e, "k": len(b), "stack_class": stack_class(b),
                    "allhit": int(all(l["y"] == 1 for l in b)),
                    "exp_ask": math.prod(l["ask"] for l in b),
                    "exp_mid": math.prod(mid(l) for l in b)})
    return out

def dabble_check_v2(slip):
    assert len(slip) == 16, "Dabble slips are exactly 16 legs"
    by_player = Counter(l["player"] for l in slip)
    by_game = Counter(l["event"] for l in slip)
    nhl_same_side_pairs = Counter((l["event"], l["side"]) for l in slip if l["league"] == "nhl")
    nhl_team_opposite = defaultdict(set)
    for l in slip:
        if l["league"] == "nhl":
            nhl_team_opposite[(l["event"], l["team"])].add(l["side"])
    return {
        "player_dupes": {k: v for k, v in by_player.items() if v > 1},          # D-2 HARD
        "legs_per_game": dict(by_game),                                          # D-3 telemetry
        "nhl_same_side_game_pairs": {f"{k[0]}|{k[1]}": v for k, v in nhl_same_side_pairs.items() if v >= 2},  # D-7 log
        "nhl_team_opposite_sides": [f"{k[0]}|{k[1]}" for k, s in nhl_team_opposite.items() if len(s) > 1],    # D-8 shadow
        "p16_capped": math.prod(min(l["p"], 0.955) for l in slip),               # D-5
    }
```

### 10.1 Shadow output schema (`cla401_leg_rules_shadow.jsonl`, one line per ticket or slip)

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla401.leg_rules.v2` |
| `ts_pt`, `slate_date`, `label`, `product` | string | Build time (PT), wave, `kalshi_combo` or `dabble16` |
| `rung_T`, `stake_usd` | number | Blaine's rung and stake in dollars |
| `n_legs`, `posted_A`, `quote_P`, `credit_c`, `f_t`, `need_posted`, `rung_reachable`, `paid_over_rung` | numbers / bool | Rung arithmetic (§6) |
| `p_allhit_mid_indep` | number | E-0 survival, independence at the mid; no correlation credit |
| `one_miss_product` | bool | Must be false for the standard collection |
| `n_entity_dupes`, `entity_stack_classes` | int, object | E-1′ and the §3.2 class of each stack |
| `n_opposite_side_same_player` | int | V-7 |
| `max_legs_per_team` | int | Telemetry (retired E-2 to E-4) |
| `n_subtick`, `subtick` | int, list | V-5 |
| `hard_breaches` | list | NCAAB, unprotected YES, `*PROT` < 96¢ |
| `shadow_flags` | list | `E1_ENTITY_STACK`, `V7_OPPOSITE_SIDE_SAME_PLAYER`, `V5_SUBTICK` |
| `verdict` | `PASS` / `WARN` / `BLOCK_SHADOW` | Never blocks live |
| `dabble.*` | object | `player_dupes`, `legs_per_game`, `nhl_same_side_game_pairs`, `nhl_team_opposite_sides`, `p16_capped` |
| `post.blocks[]` | list | `{entity, k, stack_class, allhit, exp_ask, exp_mid}` after settlement |
| `post.died_on_first_miss_leg` | object | `{ticker, cls, in_stack}` |
| `post.paid_usd` | number | Settled revenue in dollars |

---

## 11. Worked examples

Prices are illustrative and come from the GB-145 Dec 26 quotes that CLA-362 used. No outcome after Dec 26 is used.

### 11.1 CLA-362 §9.2, corrected: a same-entity stack on a 100X ticket

The ticket holds DETCHI Tre Jones NO 20+ pts at 96¢. The builder proposes Tre Jones NO 4+ 3PM at 93¢ (same player, other stat, same side).

| Option | P(both legs hit) | Note |
|---|---|---|
| Stack (ρ 0.122, NBA cross-stat) | 0.96·0.93 + 0.122·√(0.0384·0.0651) = 0.8928 + 0.0061 = **0.8989** | Real lift, but the maker charges for it, and placed stacks did not earn it (§3.3) |
| Switch: a 93¢ NO ceiling on another player in another game | 0.96·0.93 = 0.8928, or 0.8966 if the single-entity +0.4 pp calibration holds | Independent; the maker credits it fully |
| E-0 audit value | 0.8928 for both | No lift is credited to the stack |

**Verdict.** E-1′ (SHADOW) flags the stack and recommends the switch. The reason is not double misses. On the hit side the two options are within 0.25 pp. At these prices the stack's lift is 0.0061/0.8928 = 0.68%, or only 0.26% over the switch if the replacement's single-entity +0.4 pp calibration holds. Any same-entity maker charge above that makes the stack worse, and the descriptive credit data in §5 point that way.

If Tre Jones NO 20+ is also on 3 tickets in the wave, X-2 blocks him, and V-3 says switch players.

### 11.2 The tighter-rung trap (V-3, HARD)

Tre Jones NO 20+ (96¢) is at its X-2 cap. The builder offers Tre Jones NO 15+ at 85¢ instead. The alternative is Player B NO ceiling at 93¢, from another game.

| Option | Survival factor | R-T2 cost at c = 0.78: `−ln p / (c(1 − a))` |
|---|---|---|
| Tighter rung, same player (85¢) | 0.85 | 0.1625 / (0.78 · 0.15) = **1.39** |
| Switch player (93¢) | 0.93 | 0.0726 / (0.78 · 0.07) = **1.33** |

The switch is cheaper per unit of credited multiple. It also keeps the wave from riding one player's error. **Switch player.**

### 11.3 Opposite-side pair on one player (V-7, new SHADOW)

A builder proposes Claxton `*PROT` YES 2+ reb at 98¢ and Claxton NO 12+ reb at 92¢.
- At ρ −0.092, P(both) = 0.9016 − 0.092·√(0.0196·0.0736) = 0.9016 − 0.0035 = **0.8981**.
- An independent 92¢ leg from another game keeps 0.9016.
- **V-7 flags the pair.** Use a different player for the 92¢ slot.

### 11.4 NHL teammates on a 250X ticket (E-2 retired)

The pool offers three NHL tail-total NO legs from three games, plus a fourth leg: a Colorado skater NO SOG ceiling next to two other COL skater NO ceilings already on the ticket.

| Check | Verdict |
|---|---|
| CLA-362 E-2 (NHL team cap 3) | Allowed at 3, blocks the 4th |
| CLA-401 | No hit-side cap. NHL teammate same-side pairs correlate +0.12, which **raises** all-hit survival (Q4 forward: 0.828 observed against 0.760 independent) |
| What does block | V-5 (sub-tick at 250X: is the leg's price move under half a tick?) and R-T1 (is the rung already met?) |
| Logged | `max_legs_per_team` = 3 or 4, as telemetry |

### 11.5 1000X tick stall (unchanged from CLA-362 §9.3)

`A = 0.0005`, `P = 0.0012`, `f_t = 0.0007`, `c = 0.42`. A 92¢ leg moves P by 0.00004, under half a tick. **Stop** and report the realised multiple (about 833x). A $2.50 stake would pay about $2,083 if every leg hits.

### 11.6 Dabble 16 on an NBA and NHL night

1. Rank by `min(engine, de-vigged book)`, with each leg credited at most 0.955 (D-5).
2. D-2: one leg per player (HARD).
3. NHL COL@VGK: the engine offers COL skater A "less" 2.5 SOG (0.72), VGK skater B "less" 2.5 SOG (0.70) and COL skater C "more" 0.5 points (0.68).
   - CLA-362 D-3 would cap the game at 2.
   - CLA-401: keep A and B. They are a same-side opponents pair, and at ρ ≈ 0.21 (net) P(both) = 0.504 + 0.21·√(0.2016·0.21) = 0.504 + 0.043 = **0.547**, against 0.504.
   - Drop C under D-8 (opposite side to teammate A, ρ −0.20), and replace it from another game.
4. D-4: finalise NHL legs after the ~2:30 PM PT goalie report, at exactly 16 legs.

---

## 12. Promotion criteria and testing ledger

Every change follows the runbook:
- paper-test on single contracts first;
- count every version in the multiple-testing ledger;
- keep one untouched holdout (graded slates from Dec 27, 2026 onward, opened only when Blaine unseals them);
- require a forward t-stat of at least 3.0;
- get Blaine's explicit approval.

| Test | Rule | Forward protocol | Pass bar |
|---|---|---|---|
| S-1 | E-1′ as a hit-side rule | Grade every **compliant** same-entity block the builder proposes (shadow-logged, placed or not): all-hit O against Π mid | Promote as a hit-side veto only if `(O − E)/SE ≤ −3.0` on ≥ 8 dates. If `(O − E)/SE ≥ +2`, report to Blaine that the standing order costs survival (no change without him) |
| S-2 | Maker same-entity charge | Order-authorised sessions only: for a ticket at the rung, re-quote once with a same-entity cross-stat leg and once with a cross-game leg at the same ask (±1¢). Log ΔlnP for each | Charge = ΔlnP(stack) − ΔlnP(cross-game). E-1′ is confirmed on price if the median charge is > 1.5% over ≥ 20 pairs with t ≥ 3 |
| S-3 | V-7 opposite-side veto | All-hit survival of opposite-side same-player pairs against Π mid on the tracker panel | ρ ≤ −0.05 with t ≤ −3 on ≥ 10 forward dates (in sample: −0.092, t −8.4) |
| S-4 | Dabble D-7 NHL same-side pairs | Forward Dabble NHL same-side opponents ρ net of the date level, and block survival O/E | Net ρ ≥ 0.10 with t ≥ 3 on ≥ 15 NHL dates, and O/E ≥ 1.05 |
| S-5 | E-0 audit value | Calibration of `p_allhit_mid_indep` on settled tickets, by decile of log survival | Mean predicted within 1 SE of observed. With all-hit rates near 1% this needs a few hundred tickets: track the cumulative log-score instead |
| Kept | V-1, V-5, R-T1 to R-T3 | As in CLA-362 §10 | Unchanged |

**Ledger for this brief.** Every cell computed counts toward the family:

| Family | Cells |
|---|---|
| Q1 block all-hit by fold, sport, direction, class | 12 |
| Q2 tracker pair types × sport | 12 (10 non-empty) |
| Q3 Dabble pair types × league | 18 |
| Q4 pair walk-forward | 7 |
| Q5 block walk-forward (2 folds × 3 models) | 6 |
| Q6 block class × period | 7 |
| P1 / P2 / P6 re-runs and P1 variants | 10 |
| Credit tables | 15 |
| Dabble blocks | 3 |
| Fills by miss count | 4 |
| **Total** | **94** |

Bonferroni at 94 cells needs |z| ≥ 3.47.

- **Survivors:**
  - the dependence estimates: NBA nested 10.2, cross-stat 8.1, opposite side −8.4, NHL teammates 5.7, placed same-entity 7.5, Dabble same player 6.6;
  - the payout fact, which is a count and not a test (33 of 33 and 10 of 10).
- **Non-survivors:** every **survival** result (all |z| ≤ 1.5) and Dabble NHL same-side opponents (raw 3.6, but about 2.9 net of the date level).
- **Nothing is promoted.** The two rule retirements (VIF team caps, D-3) are not promotions. They withdraw unpromoted shadow proposals whose stated mechanism was wrong.

---

## 13. What this brief does not change, and open items

**Not changed:**
- Protected Picks stays on for every Kalshi ticket.
- `*PROT` stays mandatory on every YES player prop.
- `*PROT` YES needs 96¢ or more.
- No NCAAB on live Kalshi tickets.
- Dabble slips stay at exactly 16 legs, and Blaine places them himself.
- "Switch player, never a tighter rung" stays a HARD standing order.
- Live cash-out stays off.
- Stakes stay in dollars at Blaine's request.

**Open items:**
1. **The maker's same-entity charge** (S-2). This decides whether E-1′ is an EV rule or only a selection-error guard. It needs an order-authorised session; research workers may not send RFQs.
2. **1MISS collection.** If Blaine ever uses it, positive correlation becomes harmful (it raises P(≥2 misses)), and CLA-362's double-miss rules apply to that product only.
3. **MLB and NCAAF.** There are no priced, settled combo stacks on disk. The rules apply by construction; no sport-specific ρ exists.
4. **`*PROT` series on the tracker panel.** It is still missing, so the YES-floor stack correlation (0.408 on placed legs) has no unselected replication.
5. **Revenue field.** Three of the ten zero-miss fills have no revenue recorded. This does not affect the one-miss result (33 of 33 at $0).
