# CLA-954 — Walk-forward validation, pass 4: "What we ALREADY do (so these are NOT gaps)"

Claude Architect, Worker 6. Written 2026-12-30, 06:54–07:25 AM PT. Research and specification only. No bets were placed, no RFQs were created or accepted, no SQLite database or `-wal`/`-shm` file was opened, no production file was edited, no daemon was touched, and nothing was committed or pushed.

**Holdout.** No result for any game dated December 27 or later was read. Tests A (sections 4–5) use tracker legs with game dates December 3–26 only. Tests B and C (sections 6–7) use pool snapshots built December 26–29, for their pre-game quotes and anchor fields only; they contain no outcomes and none was joined.

Reference input: `research/discovery/external_models_gap_audit_2026-12-23.md`, lines 5–19, the 12-row table of external ideas the audit says we already cover.

Earlier reports on the same table: CLA-188 (walk-forward, pass 1), CLA-278 (prototype), CLA-376 (leg rules), CLA-467 (post-mortem), CLA-559 (cross-sport), CLA-652 and CLA-694 (live path). This report does not repeat them. Section 2 says what they left open.

---

## 1. Verdict

**The table's claim holds: none of the twelve covered ideas, alone or all together, improves the hit rate or calibration of 90%+ legs beyond the Kalshi mid. Reject the joint stack. Zero promotions.** Two things the live pool builder does with those ideas are measurably off against the mid on the builder's own legs, and both stay in shadow under the research-only hold.

| # | Test (all new in this pass) | Sample | Result | Verdict |
|---|---|---|---|---|
| A1 | **Joint stack.** One walk-forward model that adds every covered signal a leg carries (devig choice, width, steam, quote age, production model, side, class drift) to the mid | 7,370 test legs at mid 0.90+, 16 forward dates, Dec 9–26 | Brier **worse** than the mid by 6.9 ×10⁻⁵ (SE 4.5, t +1.5); log loss worse (t +1.8). Worse in 5 of 8 leg classes and in all three price bands | **REJECT** |
| A2 | Each covered row as its own arm | Same legs | No arm beats the mid. Best is a plain level shift at −1.0 ×10⁻⁵ (SE 0.8, t −1.2); the other five arms add nothing to it | **REJECT** all six |
| A3 | Selection: does the stack pick better legs? | Top 16 and top 40 per date; legs the stack moves across 0.90, 0.93, 0.96 | Top 16: 218 of 224 hit vs 216 of 224 for the mid (2 legs). At every threshold the legs the stack **demotes** out-hit the legs it **promotes** (91.9 vs 89.0, 95.2 vs 92.9, 99.1 vs 95.8) | **REJECT** as a selector |
| B | Live sharp anchor (`sharp_p`) against the mid on the pool builder's own legs. Outcome-free | 556 unique pre-game legs in the 90%+ region, 112 games, builds Dec 26–29 | The anchor sits **above** the mid on NHL spreads (+3.6 pp), NHL team totals (+2.7), NBA alt spreads (+2.0) and NCAAB game totals (+1.8), and **below** it on NBA team totals (−2.2 to −3.0) and NFL/NCAAF spreads (−1.4 to −1.8). 62 legs are 90%+ on the anchor and under 90% on the mid | **HOLD in shadow** (flag S954-1). Sealed test registered |
| C | Live ordering (`rank_p`) against ask, mid and drag-ratio ordering. Outcome-free | 156 pool snapshots with 40+ eligible legs at mid 0.90+ | `rank_p` builds the same ticket as ordering by ask. At a posted 4x it needs 48 legs and wins 11.9% (product of mids). Drag-ratio ordering needs 22 legs and wins 20.6%, in 156 of 156 snapshots. The cost: mean leg probability falls from 95.5% to 93.2% | **HOLD in shadow** (log S954-2). Confirms CLA-376 rule 5 on real snapshots |
| D | Coverage status, December 30 | Freebuff queue | The 8 cited studies that were unfinished on December 27 are still unfinished (7 `launched`, 1 `held`) | No change |

This pass made 100 looks. A two-sided Bonferroni bar at 5% is |z| ≥ 3.48. No outcome-based cell reaches it. The largest is NHL player NO ceilings running 3.4 pp above the mid (z 2.7, 307 legs, 9 dates), which is a statement about the mid, not about any covered idea, and player NO ceilings are excluded by standing order.

What this means for tickets:

- **Leg probability stays the mid** of a two-sided quote. Nothing in the table earns a weight next to it. The production model's weight, once the mid is in, is −0.016 (naive SE 0.056).
- **The live anchor is not a second opinion on 90%+ legs.** Where it disagrees with the mid it is the anchor that is off, by 2 to 3.6 pp in the classes above. A leg should never be admitted as a 90%+ leg on `sharp_p` when its mid is under 0.90.
- **`rank_p` is price ordering.** It fills tickets with the widest-quoted 97–99c legs. That maximises per-leg hit probability and halves the chance of winning the ticket at a given posted multiple.

---

## 2. What earlier passes left open

| Open item | Source | Closed here? |
|---|---|---|
| Each row was tested one at a time. Nobody tested whether several weak covered signals add up | CLA-188 §4–8, CLA-376 tests 3–6 | Yes: test A1, joint walk-forward |
| The live tail and margin formulas were scored at rungs the analyst constructed, not on legs the builder chose | CLA-188 §12 | Partly: test B scores the builder's own legs against the mid, without outcomes |
| Whether the live blend `rank_p` orders legs differently from the ask | CLA-467 (placer ranks by ask), CLA-376 (drag ratio arithmetic) | Yes: test C, 156 real snapshots |
| 8 cited studies unfinished | CLA-188 §3.1 | Re-checked: unchanged |
| S1 (power devig), S2a (MLB count tail), S2b (NHL ladder) promotion criteria | CLA-188 §11.5 | Status only (section 8); no new unsealed data exists |

---

## 3. Data, tools, conventions

`python3` was refused in this runner ("requires approval"). Every number comes from single-line `jq` programs. The programs, extracts and outputs are in `research/claude_architect/reports/CLA-954_scripts/` (see `README.md`). The Python prototype there was **not executed**.

| Source | Rows | Used for |
|---|---|---|
| `CLA-781_scripts/g781.jsonl` | 32,100 settled tracker legs, game dates Dec 3–26, one decision row per leg (last quote at or before tip − 30 min) | Test A |
| `data/prewarm_pool/pool_2026*.json` | 215 pool builds, Dec 26 7:19 PM to Dec 29 11:53 PM PT; 20,206 leg rows with a sharp anchor | Tests B, C (price fields only) |
| `research/freebuff_runs/queue/queue.json` | Status of 8 study IDs | Test D |
| `research/live_snipe/prewarm_pool.py` (read only, 1,459 lines at 07:08 AM) | `combine_probs` :1048, `leg_rank_p` :1063, `build_rungs` :1075, `TOTAL_SD`/`MARGIN_SD` :880–881 | Tests B, C |

Conventions:

- **Mid** = (own-side ask + own-side bid) / 2, bid above zero.
- **Gap** = realized hit rate minus mean claimed probability, in percentage points (pp). Negative means overconfident.
- **SE** in test A is clustered by slate date. In test B it is clustered by game and measures the price gap only.
- **Test A universe** = legs with a mid of 0.85 or more, width 8c or less, ask 0.99 or less. These are the placer's own existing filters (`--max-spread 0.08`, max price 0.99), applied first as CLA-694 advised. 16,111 legs; 10,149 at mid 0.90+.
- **Paired Brier difference** = Brier of the challenger minus Brier of the mid, ×10⁻⁵. Positive means the challenger is worse.
- Only NBA, NFL, NHL, NCAAB, NCAAF and MLB appear. The tracker universe at 0.90+ holds NBA, NCAAB and NHL legs; the pool snapshots add NFL and NCAAF. No MLB leg exists in either (off-season).

---

## 4. Test A — the joint covered stack

### 4.1 Feature definitions

Every feature uses only the leg's quotes at or before the decision time (tip − 30 min) and outcomes from strictly earlier slate dates.

| Feature | Audit row it stands for | Definition |
|---|---|---|
| offset | 1b Kalshi quote | `ln(m / (1 − m))`, `m` = mid |
| `xdev` | 1 Devig method | `logodds(power) − logodds(m)`. `power = ask^k` with `k` solving `ask^k + (1 − bid)^k = 1` by 40 bisection steps on [1, 8]; `power = ask` when `ask + 1 − bid ≤ 1` |
| `xw10` | 3, 10 Stale quotes, maker vs taker | `(ask − bid) × 10`, so 5c = 0.5 |
| `xst10` | 3 Steam | `(m − m₀) × 10`, clipped to ±1. `m₀` is the mid of the last quote at least 60 min older than the decision quote; 0 when there is none |
| `xage` | 2 Freshness weighting | `ln(1 + quote age in minutes) / 5` |
| `xmod` | 4, 6, 8, 9 Tail distributions, simulators, matchup/minutes/usage, goalie/xG (all enter through the production model) | `logodds(cal_p) − logodds(m)`, `cal_p` clipped to [0.02, 0.98], difference clipped to ±2 |
| `xside` | 11 Favourite-longshot / longshot NO | 1 for a NO leg, 0 for YES |
| `xdr10` | 7 Kalman / EWMA recalibration | `10 × Σ(y − m) / (n + 200)` over all legs of the same sport and leg class on strictly earlier dates. This is the Q = 0 filter CLA-188 found best |

Rows 5 (copulas) and 12 (risk engine) are ticket-level and have no per-leg feature. Row 2's multi-book consensus is not on tracker rows; test B covers the anchor it feeds.

### 4.2 Design

- Model: `P(hit) = sigmoid(offset + b·x)`, 8 weights including an intercept, ridge 0.01, 7 Newton steps from zero.
- Walk-forward: 22 slate dates. The first 6 (Dec 3–8) train only. For each later date the model is fit on all strictly earlier dates and scores that date. 16 test dates, 4,396 to 15,531 training legs per fit.
- Training uses every leg at mid 0.85+. Results are reported at mid 0.90+ and by class.
- Arms: the same procedure with the intercept plus one row's features.

### 4.3 Result: the stack loses to the mid

| Slice | n | Dates | Hit | Mid | Stack | Mid gap (SE) | Stack gap (SE) | Brier, mid | Stack − mid Brier ×10⁻⁵ (SE) | Log loss ×10⁻⁵ (SE) |
|---|---|---|---|---|---|---|---|---|---|---|
| **Mid 0.90+** | **7,370** | 16 | 94.17% | 93.81% | 93.93% | +0.35 (0.19) | +0.23 (0.20) | 0.05442 | **+6.9 (4.5)** | +69 (38) |
| Mid 0.85–0.90 | 4,345 | 15 | 87.94% | 87.42% | 87.74% | +0.52 (0.27) | +0.20 (0.30) | 0.10588 | +21.7 (11.8) | +101 (56) |
| All, mid 0.85+ | 11,715 | 16 | 91.86% | 91.44% | 91.64% | +0.41 (0.13) | +0.22 (0.14) | 0.07351 | +12.4 (5.5) | +81 (34) |
| 0.90+, width 5c or less | 6,977 | 16 | 94.30% | 93.82% | 93.93% | +0.47 (0.17) | +0.37 (0.18) | 0.05328 | +5.6 (4.3) | +57 (38) |
| 0.90+, G715 verdict PASS | 4,636 | 14 | 93.77% | 93.67% | 93.74% | +0.10 (0.22) | +0.02 (0.22) | 0.05803 | +4.0 (5.1) | +44 (41) |

By leg class, mid 0.90+:

| Class | n | Dates | Hit | Mid | Stack | Mid gap (SE) | Stack − mid Brier ×10⁻⁵ (SE) |
|---|---|---|---|---|---|---|---|
| NBA player NO ceilings | 2,253 | 12 | 93.87% | 93.43% | 93.53% | +0.44 (0.51) | −4.0 (6.5) |
| NBA player YES floors (standard-series twins of `*PROT`) | 778 | 12 | 92.29% | 92.43% | 92.75% | −0.14 (0.60) | +6.7 (10.4) |
| NHL player NO ceilings | 307 | 9 | 95.77% | 92.36% | 92.46% | +3.40 (1.28) | −21.2 (16.5) |
| NCAAB spread NO | 2,071 | 13 | 95.41% | 95.33% | 95.38% | +0.09 (0.64) | **+12.2 (5.6)** |
| NCAAB spread YES | 292 | 13 | 96.23% | 95.10% | 95.39% | +1.13 (1.67) | −2.4 (14.4) |
| NCAAB total NO (tail-total boosters) | 724 | 13 | 92.40% | 93.04% | 93.35% | −0.63 (1.47) | +20.9 (19.7) |
| NCAAB total YES | 836 | 13 | 93.42% | 92.87% | 92.83% | +0.55 (1.26) | +22.2 (13.5) |
| NCAAB moneyline | 109 | 14 | 97.25% | 95.94% | 96.05% | +1.31 (1.34) | +29.5 (19.0) |

By mid band:

| Band | n | Hit | Mid | Stack | Mid gap (SE) | Stack − mid Brier ×10⁻⁵ (SE) |
|---|---|---|---|---|---|---|
| 0.90–0.93 | 3,315 | 92.34% | 91.50% | 91.72% | +0.84 (0.33) | +4.1 (8.0) |
| 0.93–0.96 | 2,067 | 93.61% | 94.46% | 94.58% | −0.84 (0.53) | +9.6 (4.2) |
| 0.96–0.99 | 1,988 | 97.79% | 97.01% | 96.96% | +0.78 (0.41) | +8.8 (5.4) |

Reading:

- The stack is worse than the mid at 0.90+ on both scores, in every band, and in 5 of 8 classes. The three classes where it is nominally better (NBA NO ceilings, NHL NO ceilings, NCAAB spread YES) are all inside 1.3 SE, and the two NO-ceiling classes are where a level shift alone helps (section 4.4).
- The stack moves the mean claim up by 0.12 pp, toward the realized rate, and still loses on Brier. It gets the level slightly righter and the ordering wrong.
- The mid itself ran 0.35 pp under the realized rate at 0.90+ (SE 0.19) and 0.41 pp under at 0.85+ (SE 0.13, z 3.2). The sign flips between bands (+0.84, −0.84, +0.78), which is the noise pattern CLA-780 described. On G715 PASS legs the gap is +0.10 (0.22). It is not a usable offset: section 4.4 shows a walk-forward level shift recovers 1.0 ×10⁻⁵ at t −1.2.

### 4.4 Single-row arms

Paired Brier against the mid at mid 0.90+ (7,370 legs), ×10⁻⁵, date-clustered SE. Each arm is an intercept plus that row's features.

| Arm (audit row) | All 0.90+ | Player props | Lines (spread, total, moneyline) | YES floors only | Last-fold weights after the intercept |
|---|---|---|---|---|---|
| Level only | −1.0 (0.8) | −4.0 (2.0) | +1.5 (2.0) | +0.3 (2.9) | intercept +0.034 |
| Devig (1) | +1.1 (1.5) | −4.1 (2.0) | +5.4 (2.5) | +1.0 (3.0) | −0.086 |
| Width, steam, age (2, 3, 10) | +1.8 (3.7) | −4.4 (6.3) | +6.9 (5.3) | +6.9 (9.4) | −0.094, −0.496, +0.106 |
| Production model (4, 6, 8, 9) | +0.4 (1.0) | −3.5 (2.0) | +3.7 (2.2) | +0.7 (2.8) | −0.014 |
| Side (11) | −0.2 (1.7) | −2.9 (2.2) | +2.0 (3.5) | +1.0 (6.2) | −0.015 |
| Class drift (7) | −0.3 (1.9) | −2.7 (2.4) | +1.8 (3.2) | +0.3 (4.3) | −0.045 |

- No arm beats the mid overall.
- Every arm shows about −3 to −4 on player props. That is the intercept: props ran above the mid in this window, so any model carrying a level shift gains the same amount. Net of the level arm, the five feature arms (in table order) change the props score by −0.1, −0.5, +0.5, +1.1 and +1.3: nothing.
- On lines every arm is worse than the mid.
- The level arm on props (t −2.0) is one of 24 arm cells and comes from NO ceilings, which tickets do not use.

### 4.5 Frozen weights (all 22 dates, for the sealed test)

Fit once on all 16,111 legs and stored as `frozen_stack_v1.json`.

| Weight | Value | Naive SE | Naive z |
|---|---|---|---|
| intercept | −0.008 | 0.128 | −0.1 |
| `xdev` | −0.024 | 0.270 | −0.1 |
| `xw10` | −0.028 | 0.257 | −0.1 |
| `xst10` | −0.505 | 0.259 | −1.9 |
| `xage` | +0.082 | 0.132 | +0.6 |
| `xmod` | −0.016 | 0.056 | −0.3 |
| `xside` | −0.002 | 0.064 | 0.0 |
| `xdr10` | −0.083 | 0.301 | −0.3 |

The SEs are from the inverse Hessian and ignore same-game dependence, so true z values are smaller (CLA-376 measured dispersion of 1.67 by entity). No weight reaches 2 even so. A weight of 1.0 on `xmod` would mean "use the model"; the estimate is −0.016 with a naive 95% range of −0.13 to +0.09.

### 4.6 Selection

Does ranking by the stack choose legs that hit more often than ranking by the mid? Per test date, legs at mid 0.90+ and width 5c or less, one leg per entity (one player, or one team's line ladder, in one game), dates with more than twice the needed legs.

| Selection | Dates | Stack picks: hits | Mid picks: hits | Shared picks | Clean dates (all hit), stack / mid | Clean dates expected from the mids |
|---|---|---|---|---|---|---|
| Top 16, all classes | 14 | 218 of 224 (97.3%) | 216 of 224 (96.4%) | 174 | 9 / 7 | 10.1 |
| Top 16, player props (the Dabble-style slip) | 12 | 184 of 192 (95.8%) | 181 of 192 (94.3%) | 157 | 5 / 3 | 7.2 |
| Top 16, YES floors only | 9 | 137 of 144 (95.1%) | 138 of 144 (95.8%) | 130 | 4 / 4 | 4.0 |
| Top 40, all classes | 14 | 547 of 560 (97.7%) | 546 of 560 (97.5%) | 465 | 4 / 3 | — |

The differences are +2, +3, −1 and +1 legs. Many legs tie on the mid at 98.5c, so which tied leg the mid ordering takes is arbitrary, and a 2-leg difference is inside that. No selection gain.

Legs the stack moves across an admission threshold:

| Threshold | Promoted by the stack (stack at or above, mid below) | | | Demoted by the stack (mid at or above, stack below) | | |
|---|---|---|---|---|---|---|
| | n | Hit | Mid | n | Hit | Mid |
| 0.90 | 346 | 89.0% | 89.1% | 209 | 91.9% | 90.4% |
| 0.93 | 182 | 92.9% | 92.3% | 146 | 95.2% | 93.2% |
| 0.96 | 48 | 95.8% | 95.5% | 219 | 99.1% | 96.2% |

At all three thresholds the demoted legs out-hit the promoted legs. Promoted legs hit at their mid, not at the stack's higher claim. Using the stack to admit legs would swap better legs for worse ones.

The reordering is the steam weight. Of the 219 legs demoted at 0.96, 95 had a mid that rose 1c or more in the prior hour and none had one that fell; of the 346 promoted at 0.90, 128 had fallen and 9 had risen. Scored directly at mid 0.90+ in the test folds:

| Mid move over the prior 60+ min | n | Hit | Mid | Stack |
|---|---|---|---|---|
| Fell 1c or more | 572 | 94.2% | 92.6% | 93.3% |
| Flat | 5,325 | 94.3% | 93.9% | 94.1% |
| Rose 1c or more | 1,473 | 93.7% | 93.9% | 93.6% |

Legs that fell ran 1.6 pp above the mid (binomial z 1.5), which is where the fitted reversion comes from, and it does not carry to the margin sets above. This agrees with CLA-113: moves pass through to the mid and leave nothing to trade.

---

## 5. Test A, summary for the brief's four leg types

| Leg type | Sample in test folds | Mid calibration | Does the covered stack help? |
|---|---|---|---|
| 90%+ legs, all | 7,370 | +0.35 pp (0.19) | No. Brier worse, t +1.5 |
| Protected YES floors | 778 standard-series twins. `*PROT` tickers are not in the tracker; CLA-808 showed the `*PROT` mid equals the twin mid | −0.14 pp (0.60) | No. +6.7 (10.4); top-16 floors 137 vs 138 hits |
| NO ceilings (player) | 2,560 (NBA 2,253, NHL 307) | +0.44 (0.51) NBA; +3.40 (1.28) NHL | Only through a level shift; not a covered-row effect. Excluded from tickets by standing order regardless |
| Tail-total boosters (total NO) | 724 NCAAB | −0.63 pp (1.47) | No. +20.9 (19.7) |

---

## 6. Test B — the live sharp anchor on the builder's own legs (outcome-free)

CLA-188 scored the live anchor formulas at rungs it constructed and said so as a limit. The pool snapshots now store, for every leg the builder kept, the anchor it computed (`sharp_p`), its source, and the Kalshi quote at the same moment. The mid is calibrated on outcomes through December 26 (section 4.3 and every earlier pass), so the anchor-minus-mid gap on a tight pre-game quote estimates the anchor's calibration error on those exact legs without opening any result.

Filter: `phase = pregame`; build time at least 3 hours before the stored start (the stored start runs up to 3 hours late, CLA-303, so this is conservative); bid above zero; width 8c or less; ask 0.99 or less. One row per leg and side, the last such build. 672 unique legs; 556 with the mid or the anchor at 0.90 or more, across 112 games with date tokens Dec 26–30.

| Sport | Market | Side | Anchor source | Legs | Games | Anchor | Mid | Anchor − mid, pp (SE) |
|---|---|---|---|---|---|---|---|---|
| NHL | Spread | NO | `ml_margin_model`, SD 2.3 | 16 | 16 | 91.8% | 88.2% | **+3.6 (0.2)** |
| NHL | Team total | NO | derived from main total | 43 | 30 | 94.7% | 92.0% | **+2.7 (0.2)** |
| NHL | Team total | YES | derived from main total | 8 | 8 | 91.5% | 88.8% | +2.6 (0.1) |
| NBA | Spread | NO | `ml_margin_model`, SD 12 | 178 | 32 | 97.4% | 95.4% | **+2.0 (0.2)** |
| NCAAB | Game total | NO | normal shift from main, SD 16 | 39 | 35 | 92.2% | 90.4% | +1.8 (0.2) |
| NCAAB | Spread | NO | `ml_margin_model`, SD 11 | 73 | 35 | 97.2% | 96.4% | +0.9 (0.2) |
| NBA | Game total | NO | normal shift from main, SD 18 | 8 | 8 | 93.2% | 92.5% | +0.7 (0.2) |
| NFL | Game total | NO | normal shift from main, SD 13.5 | 5 | 5 | 93.0% | 92.3% | +0.7 (0.1) |
| NBA | Protected player prop (`*PROT`) | YES | one-sided over, hold-adjusted | 11 | 1 | 91.3% | 91.4% | −0.1 |
| NFL | Team total | YES / NO | derived from main total | 14 / 7 | 10 | 97.1 / 96.4% | 97.3 / 96.5% | −0.2 / −0.1 |
| NCAAF | Spread | NO | `ml_margin_model`, SD 15.5 | 15 | 5 | 94.2% | 95.6% | −1.4 (0.2) |
| NFL | Spread | NO | `ml_margin_model`, SD 13.5 | 18 | 10 | 91.1% | 92.9% | −1.8 (0.1) |
| NCAAB | Moneyline | YES | two-way devig | 3 | 3 | 94.1% | 96.2% | −2.1 (0.1) |
| NBA | Team total | NO | derived from main total | 50 | 30 | 92.8% | 95.0% | **−2.2 (0.1)** |
| NCAAF | Team total | YES | derived from main total | 7 | 5 | 94.6% | 97.1% | −2.6 (0.8) |
| NBA | Team total | YES | derived from main total | 55 | 32 | 91.8% | 94.8% | **−3.0 (0.1)** |

Admission flips among the 556 legs: 62 are 90%+ on the anchor and under 0.90 on the mid; 16 are the reverse; 225 (40%) differ by more than 2 pp; 20 by more than 5 pp.

Reading:

- **NHL.** The fixed-SD normal anchors claim 2.6 to 3.6 pp more than the market on the builder's own NHL team-total and spread legs. That is the same sign and about the size of the outcome-based results on NHL game totals: −4.3 pp at constructed rungs (CLA-188, 139 games), −4.8 on 150 games (CLA-278) and −4.1 on 51 placed legs (CLA-559). Three outcome tests and this price test agree. It also extends the finding from game totals to team totals and spreads, which are different anchor formulas of the same family.
- **NBA alt spreads (new).** 178 NO legs over 32 games: the margin model claims 97.4% where the market says 95.4%. CLA-188 tested the margin formula on NCAAB, NFL and NCAAF only.
- **NBA team totals (new).** The derived team-total anchor is 2.2 to 3.0 pp under the market on both sides. An anchor that is low on both YES and NO legs of the same market is too wide (SD too large), not biased in level.
- **Favourites.** The devigged moneyline anchor sits below the mid (NCAAB −2.1, 3 legs), and football spread anchors built from it sit 1.4 to 1.8 pp below. This is the direction CLA-188 measured for the proportional devig on outcomes (it under-states 90%+ favourites by 2.9 pp). The samples here are too small to add weight.
- **`*PROT` floors.** 11 legs from one game: the hold-adjusted one-sided anchor matches the mid. Too few to conclude; no sign of a problem.

What this is not: an outcome test. The SEs are for the mean price gap. If the mid were wrong in one of these classes over December 27–30, the conclusion for that class would change. Sealed test T1 (section 9.5) settles it when the holdout opens.

Pre-bet audit note: among 161 pool legs that also carry a production `model_p`, the 7 pp disagreement block fires on 19 whether the comparison number is the anchor or the mid. Switching the audit's reference to the mid would not change its block count on this sample.

---

## 7. Test C — the live ordering `rank_p` (outcome-free)

`combine_probs` sets `best_p` to the average of `model_p` and `sharp_p` when both exist, else whichever exists. `leg_rank_p` returns `0.5·best_p + 0.5·ask` pre-game, and the ask when there is no `best_p` or the leg is live. `build_rungs` sorts by `rank_p` descending, then ask descending. Half of `rank_p` is the ask by construction, and for most legs `best_p` is the anchor of section 6.

Test: in each pool snapshot, take pre-game legs passing the same filters as section 6 with a `rank_p` and a mid of 0.90 or more. Fill a ticket in each ordering, one leg per entity, until the product of asks reaches a posted multiple. Score the ticket by the product of mids, which CLA-938 found calibrated for all-hit probability on 3,268 synthetic tickets. 156 snapshots had 40 or more eligible legs (median 90, of which 44 are 2c wide or tighter), over 4 build days.

**Drag ratio** of a leg = `ln(mid) / ln(ask)`. It is the win probability a leg costs per unit of multiple it adds; 1.0 is a zero-width quote. A 99c ask on a 97c bid has a drag of 2.0; a 91c ask on a 90c bid has 1.06.

Medians over snapshots:

| Posted multiple (product of asks) | Ordering | Snapshots reaching it | Legs needed | Mean leg mid | Ticket drag | All-hit probability | Ask-implied probability |
|---|---|---|---|---|---|---|---|
| **4x** | `rank_p` (live) | 156 | 48 | 95.5% | 1.51 | **11.9%** | 24.4% |
| | Ask | 156 | 51 | 95.7% | 1.57 | 11.0% | |
| | Mid | 156 | 51 | 95.8% | 1.50 | 12.2% | |
| | Drag ratio, ascending | 156 | 22 | 93.2% | 1.12 | **20.6%** | |
| **10x** | `rank_p` (live) | 127 | 71 | 95.2% | 1.45 | **3.4%** | 9.7% |
| | Ask | 127 | 74 | 95.3% | 1.47 | 3.3% | |
| | Mid | 127 | 74 | 95.3% | 1.43 | 3.6% | |
| | Drag ratio, ascending | 127 | 39 | 93.2% | 1.14 | **6.8%** | |

- `rank_p`, ask and mid orderings build nearly the same ticket: 48 to 51 legs for 4x, win probability 11.0 to 12.2%. The blend adds nothing to price ordering.
- Those tickets are filled from the top of the price range, where quotes are widest relative to the distance from 100c. Each leg costs 1.5 times as much win probability as it adds in multiple, so a ticket posted at 4x on its asks wins 11.9% of the time, not 24.4%.
- Drag ordering reaches the same posted multiple with fewer than half the legs and 1.7 to 2.0 times the win probability. It beat `rank_p` in 156 of 156 snapshots at 4x.
- **The trade-off Blaine should see.** Drag ordering lowers the average leg from 95.5% to 93.2%. On "win each leg" the mid ordering is best. On "win the ticket at a given multiple" drag ordering is best. With a 0.90 mid floor both stay inside the 90%+ priority.
- Without the 0.90 floor (the placer's own 0.80 minimum price), drag ordering reaches 4x with 8 legs at 22.0% and 10x with 14 legs at 8.3%, by taking tight 80–90c legs. That breaks the 90%+ priority and is shown only for scale.

Dollar illustration, $5 ticket posted at about 4.1x. If the maker paid the product of asks, expected return is 0.119 × 4.10 × $5 = **$2.44** for the `rank_p` ticket and 0.2055 × 4.09 × $5 = **$4.20** for the drag ticket. At about 10.3x: **$1.75** and **$3.52**. Makers do not pay the product of asks (CLA-941, CLA-944), so these are upper bounds for both; the ratio between them is the finding, and it may narrow if makers already haircut wide legs.

The snapshots within one build day share most legs, so 156 snapshots are about 4 independent slates. The result is arithmetic on quotes, not a sampling claim: it holds whenever the top-priced legs are the widest, which was true in every snapshot.

---

## 8. Test D — coverage and promotion-criteria status, December 30

| Item | Status on Dec 27 (CLA-188) | Status on Dec 30 |
|---|---|---|
| XRES-001, GH-015, GH-016, FBQ-408, FBQ-421, FBQ-305, ESS-001 | `launched`, no result | `launched`, unchanged |
| FBQ-368 | `held` | `held`, unchanged |
| S1 power devig for the sportsbook anchor (needs 400 graded shadow legs with a 0.85+ side, 15 slates, 2 sports) | Not started | Not started. No shadow log exists. Test B gives the price-only direction (anchor below the mid on favourites) on 3 moneyline legs |
| S2a NB2 count tail for MLB totals | Waits for the 2027 season | Unchanged; no MLB slate until late March 2027 |
| S2b NHL ladder (needs 300 graded games with a stored market total) | 139 games | 150 games through Dec 26 (CLA-278). The unsealed count cannot grow until the holdout opens |

Row 7 of the audit table (Kalman / state space) still cites two studies with no result. Section 4.4's drift arm and CLA-188 §6 are the only tests of it, and both are null.

Two sibling pass-4 briefs finished while this one ran, and their memory notes agree with the results above. CLA-950 reports that the plain tight mid beats `min(model, mid)` and that 90c+ legs the model dislikes hit at their mid, which matches the zero model weight in section 4.5. CLA-949 reports that the NFL normal curve over-claims NO-Over booster slates, the same direction as the fixed-SD anchors in section 6. I read their index lines only and did not re-run either.

---

## 9. Specification

Nothing below changes live behaviour. All of it is shadow logging, and none of it goes live until Blaine has seen it and said yes.

### 9.1 Features (exact)

| Field | Definition |
|---|---|
| `p_mid` | `(side_ask + side_bid) / 2`; valid when `side_bid > 0` |
| `width_c` | `round(100 × (side_ask − side_bid))` |
| `drag` | `ln(p_mid) / ln(side_ask)`; undefined when `side_ask ≥ 1` |
| `anchor_gap` | `sharp_p − p_mid`; null when either is null |
| `anchor_flag` | `OVER` when `sharp_p ≥ 0.90`, `p_mid < 0.90` and `width_c ≤ 8`; `UNDER` when `p_mid ≥ 0.90` and `sharp_p < 0.90`; else `OK` |
| `strict_pregame` | `phase = pregame` and build time at least 3 h before `start_utc` |
| `entity` | series + game token + letters of the third ticker token (player code, team code, or empty for a game total) |
| `p_stack_v1` | `sigmoid(logodds(p_mid) + b·x)` with the frozen weights of section 4.5. Logged for the sealed test only |

### 9.2 Thresholds

| Rule | Value | Evidence |
|---|---|---|
| Probability carried for any leg | `p_mid` | Section 4; CLA-188, CLA-694 |
| A leg counts as 90%+ | `p_mid ≥ 0.90`, never on `sharp_p`, `best_p` or `rank_p` alone | Section 6: 62 `OVER` legs |
| Anchor disagreement worth a flag | `abs(anchor_gap) > 0.02` | Section 6: 40% of 90%+ legs |
| Drag reported per ticket | mean of `drag` over legs; warn above 1.25 | Section 7: live tickets 1.45–1.51, drag-ordered 1.12–1.14 |
| YES player props | `*PROT` series only; Protected Picks enabled on every ticket | Standing order |
| Safer ceiling rung at its exposure cap | Switch to a different player; never a tighter rung | Standing order |
| Dabble slips | Exactly 16 legs | Standing order |
| Covered-stack features (`xdev`, `xw10`, `xst10`, `xage`, `xmod`, `xside`, `xdr10`) | No weight | Section 4 |

### 9.3 Pseudocode

```
for each pool build B:
    for each leg L in B.legs:
        require sport(L) in {NBA, NFL, NHL, NCAAB, NCAAF, MLB}
        if L is a YES player prop: require a *PROT series
        p_mid   = (ask + bid) / 2 if bid > 0 else None
        drag    = ln(p_mid) / ln(ask) if p_mid and ask < 1 else None
        gap     = sharp_p - p_mid if sharp_p is not None and p_mid is not None else None
        flag    = OVER  if sharp_p >= 0.90 > p_mid and width_c <= 8
                  UNDER if p_mid >= 0.90 > sharp_p
                  OK    otherwise
        write shadow leg row (9.4)                      # nothing downstream reads it
    eligible = strict-pregame legs with p_mid >= 0.90, width_c <= 8, ask <= 0.99
    for ordering in (rank_p desc, ask desc, p_mid desc, drag asc):
        for target in (4, 10, and each live ladder rung):
            fill one leg per entity until product(ask) <= 1 / target
            write shadow ticket row: legs, product(ask), product(p_mid), mean drag, reached
# live selection, rungs, gate and audit keep using today's values
```

`CLA-954_scripts/cla954_anchor_rank_shadow.py` implements this as pure functions over one pool JSON. It was **not executed** here.

### 9.4 Shadow-output schema

Leg rows, one JSON object per leg per build, proposed path `research/claude_architect/shadow/cla954_leg_<YYYY-MM-DD>.jsonl`:

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla954.anchor_rank_shadow.v1` |
| `build_pt` | string | Pool `generated_pt` |
| `ticker`, `side`, `sport`, `kind` | string | Leg identity |
| `is_prot` | bool | `*PROT` series |
| `entity` | string | Section 9.1 |
| `ask`, `bid`, `width_c`, `p_mid` | number or null | Own-side quote |
| `sharp_p`, `sharp_source`, `sharp_books` | number, string, int or null | Live anchor |
| `model_p`, `best_p`, `rank_p` | number or null | Live blend |
| `anchor_gap`, `anchor_flag` | number or null, string | Section 9.1 |
| `drag` | number or null | Section 9.1 |
| `p_stack_v1` | number or null | Frozen stack, sealed test only |
| `strict_pregame` | bool | Section 9.1 |
| `result`, `graded_at_utc` | 0, 1 or null; string or null | Filled by the grader after the holdout opens |

Ticket rows, one per build × ordering × target, proposed path `…/cla954_ticket_<YYYY-MM-DD>.jsonl`: `schema`, `build_pt`, `ordering`, `target`, `reached`, `n_legs`, `prod_ask`, `prod_mid`, `mean_drag`, `mean_mid`, `legs` (list of ticker:side), `all_hit` (null until graded).

### 9.5 Sealed tests, registered now (run only after Blaine opens the holdout; Backtest 05 goes first)

Frozen inputs: `frozen_stack_v1.json`, `pool_sharp.jsonl` and `pool_all.jsonl` as written at 06:58–06:59 AM PT on December 30.

| ID | Test on game dates Dec 27 onward | Prediction | Reading |
|---|---|---|---|
| T1 | Section 6 legs: paired Brier of `sharp_p` minus `p_mid`, game-clustered | Above zero. NHL spread and team-total legs and NBA spread NO legs hit within 1.5 pp of their mid and at least 1.5 pp under their anchor | If the anchor scores better than the mid in a class, that class's finding is withdrawn |
| T2 | The 62 `OVER` legs | Hit rate under 0.90 and within 2 SE of their mean mid | If they hit 0.90 or more at 2 SE above the mid, the admission rule in 9.2 is wrong |
| T3 | `p_stack_v1` against `p_mid` on tracker legs at mid 0.90+ | Paired Brier difference at or above zero | Any result short of a date-clustered t of −3.0 closes the family for good |
| T4 | Section 7 tickets at 4x, one per slate (the first strict-pregame build of each day) | Drag-ordered tickets win more often than `rank_p` tickets; leg hit rates near 93% and 95.5% | Low power (one ticket per slate); read with the leg-level rates |

### 9.6 Promotion criteria

| Candidate | Promote when | Reject when |
|---|---|---|
| Joint covered stack, and each single arm | No path. Rejected on 7,370 forward legs. T3 is a closing check, not a route to promotion | — |
| S954-1 anchor flag as an admission rule ("90%+ only on the mid") | At least 300 graded `OVER` legs over at least 15 slates and 3 sports; their hit rate under 0.90; hit minus mid within ±1.5 pp; hit minus anchor at −2.0 pp or worse at 2 SE; and Blaine's sign-off | `OVER` legs hit their anchor (gap within ±1.0 pp) on 300 legs |
| S954-2 drag ordering for rung fill | Standing rule applies: paper-test first, forward t-stat ≥ 3.0 on realized all-hit frequency of paired shadow tickets (drag vs `rank_p`, one pair per slate and rung), each leg at mid 0.90+, `*PROT` on every YES prop; maker price recorded for both tickets so the comparison is in dollars returned per $5 staked; and Blaine's sign-off | Maker prices remove the gap (dollars returned per $5 within 5% of each other over 30 paired tickets), or drag-ordered legs hit more than 1.5 pp under their mid |
| S1, S2a, S2b from CLA-188 | Criteria unchanged | Unchanged |

---

## 10. Effect on the brief's priorities

| Priority | What this pass shows |
|---|---|
| Protected star floors | The mid is the probability (twins: −0.14 pp, SE 0.60). No covered signal sharpens it. The 96c `*PROT` floor from CLA-276/296/945 is untouched by this pass. In the pool, the `*PROT` anchor matched the mid on the 11 legs available |
| Right-tail breakouts | No covered row carries a right-tail signal. The production model term has zero weight next to the mid |
| Independent tail-total and spread boosters | The fixed-SD anchors mis-state these legs against the market: NHL +2.6 to +3.6 pp, NBA alt spreads +2.0, NCAAB game totals +1.8, NBA team totals −2.2 to −3.0. Admit boosters on the mid only |
| Dabble 16-leg accuracy | Top-16 player-prop selection: 184 of 192 by the stack against 181 of 192 by the mid over 12 dates; clean slips 5 and 3 against 7.2 expected from the mids. No gain. Per the CLA-055 notes, Dabble's own board is not on disk after Nov 14 and its graded slip legs carry no Kalshi quote, so the stack cannot be scored on Dabble legs directly; I did not re-check those files in this pass |
| Combo multiplier efficiency | `rank_p` fills tickets with a drag of about 1.5; drag ordering reaches the same posted multiple at 1.12 with under half the legs |
| Pre-bet audit | The audit's block count on pool legs is the same against the anchor or the mid (19 of 161). Add `anchor_flag` and ticket `mean_drag` as displayed fields |
| Post-mortem | For a missed booster, record `anchor_gap` at build time. A miss on an `OVER` leg is an expected miss of an over-claimed leg, not variance |

---

## 11. Multiple-testing ledger

| Family | Looks | Largest \|z\| | Direction |
|---|---|---|---|
| A1 joint stack: 5 slices, 8 classes, 3 bands | 16 | 2.3 (band 0.93–0.96) | Against the stack |
| A2 arms: 6 arms × 4 cells | 24 | 2.2 (devig arm on lines) | Against the arm |
| A3 selection: 4 top-K, 6 swap cells, 3 steam buckets | 13 | 2.2 (legs demoted at 0.96 above their mid) | Against the stack |
| Frozen weights | 8 | 1.9 naive (`xst10`) | — |
| B anchor cells and flips (price-only) | 23 | descriptive | — |
| C orderings × targets, two floors (price-only) | 16 | descriptive | — |
| **Total** | **100** | Bonferroni bar 3.48 | Nothing clears it |

Also seen and not a covered-row effect: mid gap at 0.85+ of +0.41 pp (z 3.2) and NHL NO ceilings +3.4 pp (z 2.7). Rows are in `CLA-954_scripts/multiple_testing_ledger.jsonl`.

---

## 12. Limits

- **One month, three sports with outcomes.** Test A covers 22 slate dates in December 2026 and NBA, NCAAB and NHL legs. There are no NFL, NCAAF or MLB tracker legs at 0.90+, and no `*PROT` tickers; the YES-floor rows are standard-series twins.
- **Tests B and C have no outcomes.** They rest on the mid being calibrated, which is established through December 26 and assumed for December 27–30. Sealed tests T1, T2 and T4 check it.
- **Four build days.** The pool archive starts December 26 at 7:19 PM PT. Snapshots within a day repeat legs. Unique-leg counts are small in several cells (NFL, NCAAF, NCAAB moneyline, `*PROT`).
- **Start-time filter.** Requiring a build at least 3 hours before the stored start is conservative and drops late quotes. The December 26 builds are mostly in play and contribute little.
- **Ticket payout.** Test C scores posted multiples as the product of asks. The maker sets the actual price. The win-probability column does not depend on that; the dollar illustration does.
- **Stack form.** One pooled linear model on log-odds. A model with interactions or per-class weights could differ. Earlier passes tested per-class offsets and lost (CLA-174, CLA-781 F2), and the swap sets in section 4.6 argue against more flexibility helping.
- **Naive SEs** in section 4.5 ignore within-game dependence.
- **Tie handling.** Top-K by the mid breaks ties by file order.
- **Prototype not executed.** `cla954_anchor_rank_shadow.py` was written but Python is refused in this runner.
- Line numbers for `prewarm_pool.py` refer to the file as read at 07:08 AM PT on December 30 (1,459 lines). Other agents edit it.

---

## 13. Reproduction

Everything is in `research/claude_architect/reports/CLA-954_scripts/`:

| File | Content |
|---|---|
| `README.md` | The `jq` programs P1–P12, field guides, check values |
| `f0.jsonl`, `f954.jsonl` | 16,111 feature rows (section 4.1); `f954` adds the as-of drift feature |
| `wf_full.jsonl` | 16 fold objects: weights, training count, scored test rows for the full stack |
| `wf_arms.jsonl` | 16 fold objects: weights and scores for the six arms |
| `s1_stack_cells.json`, `s2_arm_cells.json`, `s3_selection.json`, `s6_swap_profile.json` | Section 4 tables |
| `frozen_stack_v1.json` | Section 4.5 weights |
| `pool_sharp.jsonl`, `pool_all.jsonl` | Pool price extracts, 20,206 and 57,016 leg rows; no outcomes |
| `s4_anchor_cells.json` | Section 6 table |
| `rank_test.jsonl`, `s5_rank_floor90.json` | Section 7: per-snapshot fills without the floor, and the summary with the 0.90 floor |
| `multiple_testing_ledger.jsonl` | Section 11 |
| `cla954_anchor_rank_shadow.py` | Unexecuted prototype of section 9 |
