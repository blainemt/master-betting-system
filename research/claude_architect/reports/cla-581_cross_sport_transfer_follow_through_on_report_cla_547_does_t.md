# CLA-581: Follow-through on CLA-547 — does the "marginal effect of adding one leg" carry over to all six core sports?

Claude Architect, worker 2. Written 2026-12-28 PT. Research only: no bets, no RFQs, no production edits, no database opened, no Dec 27+ outcome read (inputs end Dec 26; the tracker panel ends Dec 25). Python needs approval in this runner, so every number comes from single-line jq programs over saved sibling extracts. The programs are in `research/claude_architect/reports/CLA-581_scripts/README.md` (Q1–Q8).

Personas: **Maya** (red team) audits CLA-547's gate and gap table in §2–§3. **Devon** (builder) supplies the replacement rule in §5 and the spec in §8.

---

## 1. Answer first

1. **CLA-547's marginal-add gate can never say ADD.** It adds a leg only if `mid ≥ need + 0.005`, with `need = c·a + 1 − c`. When the dollar floor `f > 0`, credit `c < 1`, so `need > a`. And `mid ≤ a` always. So no leg can ever pass. On all 10,763 leave-one-out ticket-legs, **0** pass even with the ask itself as the probability. The gate is not a selector. It just re-states that, under a positive floor and calibrated prices, every added leg lowers expected return per dollar in every sport.
2. **Most of CLA-547's "−8 to −15 pp below need" is arithmetic, not leg accuracy.** Split `hit − need` into calibration `(hit − a)` plus the floor term `−(1 − c)(1 − a)`. At credit < 0.60 the gap is −9.5 pp. Of that, **8.0 pp is the floor term** and −1.5 pp is calibration (z −1.75). Calibration is null in every sport and band (|z| ≤ 1.85). The sport-by-sport pattern in CLA-547 §6 is the same arithmetic repeated, not a finding that transfers between sports.
3. **The real marginal decision is which leg to use to reach Blaine's requested rung, and the rule that carries over is spread efficiency.** Reaching a posted multiple with leg `i` spends `−ln a_i` of multiple and costs `−ln p_i` of survival. The ratio `e_i = ln a_i / ln mid_i` depends only on the spread-to-miss ratio `ρ = (a − mid)/(1 − a)`, not on the sport. In the unselected tracker universe (21,730 legs; NBA, NCAAB, NHL), legs with ρ > 0.60 hit **5.6 pp below their ask** (z −5.58) while staying calibrated to the mid (+0.4, z 0.67). This holds in all three sports: NBA −15.7, NCAAB −2.9, NHL −32.9 pp vs ask.
4. **Walk-forward replay: ordering legs by efficiency beats the placer's "safest ask first" ordering at the same posted multiple, in every sport tested.** Both arms ran under the live vetoes (ask < 98c, width ≤ 5c, ≤ 3 legs per game, one leg per player). Efficiency ordering cut realized misses per block by 0.26–0.29 across six floor×budget configs (z −1.89 to −2.98). The sign was negative in all 18 sport cells. The mid-predicted part of that gain is smaller: about +2 wins per 45 blocks (~+4 pp block win probability). The rest is luck on top of a real but small edge. Nothing clears the multiple-testing bar (|z| ≥ 3.55). Logged as shadow lead **S581-1**.
5. **The price side is sport-blind, with one correction.** Paid-vs-posted elasticity by dominant sport at ≥ 20x is NBA 0.55, NFL 0.58, NHL 0.62 (SE 0.02–0.05). Those are similar after allowing for the different posted sizes. But the floor `f` is not stable over time. Weekly medians ran $0.00089–$0.00243, and `f` falls with posted size ($0.0041 at 20–100x down to $0.0012 at 1000x+). At a paid rung `M`, the ticket keeps a share **`1 − f·M`** of a fair ticket's win probability, and that same quantity is the credit of the last leg. At f = $0.0016 the 500x rung keeps 20% and 1000x cannot be reached. At f = $0.0009, 500x keeps 55%.
6. **S547-1 (NHL solo player-NO) gets weaker under slate clustering.** z drops to 2.09, from 3.32 game-clustered. There were 4 misses against 9.9 expected over 8 slates, and dropping the three heaviest slates leaves 19 legs. It stays shadow-only and banned on live tickets.
7. **Dabble (16 legs, fixed payout):** the marginal cost of each leg is its miss probability, so anchor on the **mid, never the ask**. In a 16-leg proxy replay (NBA + NHL tracker legs, 14 slates), picking by mid instead of by ask cut misses from 1.43 to 0.50 per slip (z −2.26). All 16 legs hit on 7 slips by mid vs 4 by ask.
8. **NFL, NCAAF, MLB:** there are no bid/ask extracts with outcomes for these sports, so the ρ mechanism is untested there. The price side and calibration carry over (§4, CLA-547). Test plans are in §7.

**Promotions: 0.** One shadow lead (S581-1, efficiency ordering), two spec items for Blaine to review (rung-credit audit field and Dabble mid anchor), one retirement (the CLA-547 §8 gate as a selector). NCAAB stays off live tickets. `*PROT` stays on every YES player prop. Protected Picks stays on. Dabble stays at exactly 16 legs.

---

## 2. Maya audit 1: the CLA-547 gate is degenerate

For a ticket with ask product `A` (before the leg), floor `f`, and an added leg with ask `a` and true probability `p`, expected return per dollar changes by the factor `p·(A + f)/(A·a + f)`. The leg helps only if `p > need = (A·a + f)/(A + f) = c·a + 1 − c`, where `c = A/(A + f)`.

- `need − a = (1 − c)(1 − a) > 0` whenever `f > 0` and `a < 1`.
- The gate uses `p_hat = mid = a − w/2 ≤ a`.
- So `mid ≥ need + 0.005` is impossible. Q1 confirms it: **0 of 10,763** ticket-legs pass even when `p_hat = a`. Credit ranges from 0.0004 to 0.998, so no leg has `c = 1`.

**Consequence.** If Blaine's goal were expected return per dollar, the answer would be "never add a leg" in every sport. That is CLA-311/CLA-290's small- vs big-ticket result in another form. But Blaine asks for specific rungs (50x–1000x). So the right question is: **given a target multiple, which legs reach it with the most survival?** That question has a non-trivial, sport-blind answer (§5).

---

## 3. Maya audit 2: decomposing CLA-547's P5 gap table

`hit − need = (hit − a) − (1 − c)(1 − a)`. The first term is calibration, the only part that could depend on sport. The second is the floor term, fixed by `c` and `a`.

| Credit band | Sport | Ticket-legs | Slates | Mean c | Gap (pp) | Calibration hit − a (pp) | z (slate) | Floor term (pp) |
|---|---|---|---|---|---|---|---|---|
| < 0.60 | NBA | 2,823 | 28 | 0.333 | −8.8 | −1.2 | −1.40 | 7.6 |
| < 0.60 | NHL | 1,071 | 20 | 0.223 | −8.4 | +0.4 | 0.33 | 8.7 |
| < 0.60 | NFL | 576 | 13 | 0.270 | −15.4 | −5.7 | −1.85 | 9.7 |
| < 0.60 | NCAAB | 378 | 11 | 0.360 | −9.4 | −2.6 | −1.13 | 6.8 |
| < 0.60 | NCAAF | 32 | 1 | 0.170 | −7.7 | +0.7 | – | 8.4 |
| 0.60–0.90 | NBA | 2,453 | 29 | 0.763 | −2.8 | −0.4 | −0.48 | 2.4 |
| 0.60–0.90 | NHL | 703 | 18 | 0.779 | −0.2 | +2.5 | 1.41 | 2.7 |
| 0.60–0.90 | NFL | 224 | 11 | 0.791 | −3.5 | −1.3 | −0.49 | 2.2 |
| 0.60–0.90 | NCAAB | 314 | 10 | 0.784 | −4.7 | −2.3 | −1.08 | 2.4 |
| ≥ 0.90 | NBA | 1,267 | 26 | 0.955 | +0.3 | +0.8 | 0.78 | 0.5 |
| ≥ 0.90 | NHL | 509 | 13 | 0.952 | −2.8 | −2.2 | −1.32 | 0.6 |
| ≥ 0.90 | NFL | 112 | 9 | 0.972 | +2.2 | +2.5 | 0.73 | 0.3 |
| ≥ 0.90 | NCAAB | 288 | 11 | 0.945 | −4.9 | −4.3 | −1.23 | 0.5 |
| **< 0.60, all** | | 4,880 | 31 | 0.303 | **−9.5** | **−1.5** | −1.75 | **8.0** |
| **0.60–0.90, all** | | 3,704 | 33 | 0.770 | −2.5 | −0.1 | −0.11 | 2.5 |
| **≥ 0.90, all** | | 2,179 | 33 | 0.954 | −1.0 | −0.5 | −0.57 | 0.5 |
| **All** | | 10,763 | 41 | 0.595 | −5.4 | −0.8 | −1.20 | 4.6 |

(CLA-547 reported −9.6 pp at < 0.60. The 0.1 pp difference is rounding.)

**Reading.** The z −3.21 that CLA-547 reported at credit < 0.60 tests `hit − need`. That is mostly a test that `need > a`, which is true by construction. Leg calibration (`hit − a`) is null in every sport × band cell. The NFL −5.7 at < 0.60 is the `*PROT` < 96c class that is already vetoed (CLA-547 §4.1). **The "marginal effect of adding one leg" splits into a sport-blind price term (credit) and a calibration term that carries over across sports and is null.** Credit itself is a property of the ticket size, which §4 restates in rung terms.

---

## 4. Price side: credit at a requested rung (sport-blind)

### 4.1 Floor stability (Q2): all-core fills, posted ≥ 20x

| Week | Fills ≥ 20x | Median f = P − A | Median posted | Median paid | Max paid |
|---|---|---|---|---|---|
| Nov 22–30 | 125 | $0.00168 | 1,639x | 370x | 1,667x |
| Dec 1–7 | 66 | $0.00243 | 176x | 114x | 833x |
| Dec 8–14 | 40 | $0.00098 | 159x | 119x | 1,429x |
| Dec 15–21 | 59 | $0.00144 | 539x | 294x | 1,429x |
| Dec 22–26 | 47 | $0.00089 | 44x | 32x | 2,500x |

| Posted region | Fills | Median posted | Median paid | Paid/posted | Median P − A |
|---|---|---|---|---|---|
| < 20x | 68 | 1x | 1x | 0.999 | $0.00103 |
| 20–100x | 54 | 62x | 45x | 0.809 | $0.00413 |
| 100–300x | 61 | 162x | 114x | 0.719 | $0.00220 |
| 300–1000x | 73 | 525x | 263x | 0.503 | $0.00154 |
| 1000x+ | 153 | 2,074x | 588x | 0.270 | $0.00116 |

### 4.2 Elasticity of paid on posted (Q3; `d ln paid / d ln posted`, which is the empirical credit)

| Slice | Fills | Slope | SE | Additive-floor credit at the slice centre (f = $0.0016) |
|---|---|---|---|---|
| < 20x | 68 | 0.993 | 0.009 | ≈ 1.00 |
| 20–100x | 54 | 0.966 | 0.113 | 0.92 |
| 100–300x | 61 | 0.836 | 0.109 | 0.79 |
| 300–1000x | 73 | 0.776 | 0.146 | 0.54 |
| 1000x+ | 153 | 0.241 | 0.046 | 0.21 |
| NBA-dominant, ≥ 20x | 187 | 0.553 | 0.022 | (mean posted ~670x) |
| NFL-dominant, ≥ 20x | 45 | 0.579 | 0.054 | (~1,290x) |
| NHL-dominant, ≥ 20x | 55 | 0.622 | 0.039 | (~300x) |
| NCAAB-dominant, ≥ 20x | 23 | 0.930 | 0.051 | (~220x) |

**Reading.** NBA, NFL and NHL slopes lie within 0.07 of each other even though their posted sizes differ by 4x. Sport adds nothing beyond size, which confirms CLA-547 §3 with a second model. The additive floor model fits below 300x and above 1000x. At 300–1000x it may understate credit (0.78 ± 0.15 measured vs 0.54 predicted, z 1.6, noise-level). Weekly `f` moved by a factor of 2.7. Any rung rule must use a walk-forward `f`, not a constant.

### 4.3 What a rung keeps

At paid rung `M`, the ticket needs `A* = 1/M − f`. With tight, calibrated legs (`e ≈ 1`), win probability ≈ `A*`. A fair ticket's win probability is `1/M`, so the ticket keeps the fraction **`1 − f·M`**. That equals `A*/(A* + f)`, the credit of the last leg. Stake-scaled, expected payout is `stake × (1 − f·M)`, before fees and before any spread loss.

| Paid rung | f = $0.0016: posted needed | keeps | EV of a $2.50 ticket | f = $0.0009: posted needed | keeps | EV of $2.50 |
|---|---|---|---|---|---|---|
| 50x | 54x | 0.92 | $2.30 | 52x | 0.955 | $2.39 |
| 100x | 119x | 0.84 | $2.10 | 110x | 0.91 | $2.28 |
| 250x | 417x | 0.60 | $1.50 | 323x | 0.775 | $1.94 |
| 500x | 2,500x | 0.20 | $0.50 | 909x | 0.55 | $1.38 |
| 1000x | unreachable | – | – | 10,000x | 0.10 | $0.25 |

This is the same in every sport. CLA-547's "keep `c ≥ 0.60`" becomes **paid rung ≤ 0.4/f**: 250x at f = $0.0016, 444x at f = $0.0009. For the placer's posted targets (220/650/1600 for the 100/250/500 rungs), f = $0.0016 gives paid ≈ 162x/320x/450x.

---

## 5. Accuracy side, re-posed: which leg should do the marginal work? (Devon)

### 5.1 Spread-to-miss ratio and calibration (Q4; tracker universe Dec 3–25, 80–99.5c, game-clustered z)

`ρ = (a − mid)/(1 − a)`. This is the half-spread as a share of the leg's ask-implied miss probability. Efficiency is `e = ln a / ln mid ≈ 1/(1 + ρ)`.

| Sport | ρ bin | Legs | Games | Mean ask | Mean width (c) | Hit / ask | Hit − ask (pp) | z | Hit − mid (pp) | z |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | ≤ 0.10 | 6,111 | 109 | 86.7 | 1.3 | 0.989 | −1.0 | −2.01 | −0.3 | −0.66 |
| NBA | 0.10–0.25 | 2,349 | 109 | 91.3 | 2.5 | 0.997 | −0.3 | −0.46 | +1.0 | 1.63 |
| NBA | 0.25–0.60 | 665 | 107 | 94.7 | 3.8 | 0.978 | −2.1 | −1.74 | −0.2 | −0.14 |
| NBA | > 0.60 | 422 | 86 | 96.0 | 23.7 | 0.837 | **−15.7** | −3.32 | −3.8 | −2.06 |
| NCAAB | ≤ 0.10 | 3,202 | 668 | 86.4 | 1.6 | 0.987 | −1.1 | −1.63 | −0.4 | −0.55 |
| NCAAB | 0.10–0.25 | 3,536 | 715 | 91.6 | 2.7 | 0.990 | −0.9 | −1.48 | +0.4 | 0.60 |
| NCAAB | 0.25–0.60 | 1,952 | 676 | 94.9 | 3.7 | 0.990 | −1.0 | −1.50 | +0.9 | 1.40 |
| NCAAB | > 0.60 | 2,027 | 634 | 98.0 | 8.7 | 0.971 | **−2.9** | −4.01 | +1.5 | 2.17 |
| NHL | ≤ 0.10 | 991 | 99 | 86.6 | 1.3 | 1.027 | +2.3 | 1.76 | +3.0 | 2.25 |
| NHL | 0.10–0.25 | 380 | 89 | 91.1 | 2.6 | 0.976 | −2.2 | −1.29 | −0.9 | −0.53 |
| NHL | 0.25–0.60 | 45 | 29 | 94.0 | 4.5 | 0.922 | −7.4 | −1.51 | −5.1 | −1.07 |
| NHL | > 0.60 | 50 | 26 | 96.9 | 52.0 | 0.660 | **−32.9** | −3.09 | −6.9 | −2.07 |
| **All** | ≤ 0.10 | 10,304 | 876 | 86.6 | 1.4 | 0.992 | −0.7 | −1.85 | 0.0 | −0.04 |
| **All** | 0.10–0.25 | 6,265 | 913 | 91.4 | 2.6 | 0.992 | −0.8 | −1.76 | +0.5 | 1.22 |
| **All** | 0.25–0.60 | 2,662 | 812 | 94.9 | 3.8 | 0.986 | −1.4 | −2.40 | +0.5 | 0.95 |
| **All** | > 0.60 | 2,499 | 746 | 97.6 | 12.1 | 0.942 | **−5.6** | **−5.58** | +0.4 | 0.67 |

**Reading.** The ask is a biased probability exactly where ρ is large. That happens mostly at 95–99c, where a 2–5c spread is as big as the miss probability. The mid stays calibrated in the pooled bins. The few cells with mid |z| > 2 have mixed signs and wide quotes. This is the same mechanism in all three sports. It also explains CLA-404's 98c+ inefficiency and the `*PROT` 96c+ rule: a 96c ask with a 1c spread already has ρ ≈ 0.13 (e ≈ 0.87), while a 90c tail NO with a 1c spread has ρ = 0.05 (e ≈ 0.95).

### 5.2 Walk-forward: does sport add anything once you use the mid? (Q5; date-blocked offsets learned only on earlier dates, k = 200, test Dec 15–25)

| Arm | All (9,752 legs, 9 days) | NBA (5,233) | NCAAB (4,213) | NHL (306) |
|---|---|---|---|---|
| Ask | 0.09510 | 0.10347 | 0.08478 | 0.09406 |
| **Mid** | **0.09396** | **0.10167** | **0.08475** | 0.08908 |
| Mid + ρ-bin offset | 0.09400 | 0.10169 | 0.08477 | 0.08941 |
| Mid + sport × ρ-bin | 0.09400 | 0.10172 | 0.08486 | 0.08788 |
| Mid + sport × class × ρ-bin | 0.09407 | 0.10172 | 0.08500 | 0.08793 |

The mid beats the ask in every sport (−0.0011 overall, −0.0050 in NHL). Learned offsets add nothing: the NHL sport × ρ improvement of 0.0012 on 306 legs is noise. **The leg probability is the mid in every sport. Sport-specific corrections are not supported.**

### 5.3 Block-build replay: "safest ask first" vs efficiency ordering (Q6)

Setup: for each day × sport, build a block until its log posted multiple reaches budget T. Legs must satisfy the live vetoes: ask < 0.98, width ≤ 0.05, ≤ 3 legs per game, one leg per player or line family, ≤ 26 legs. Floor: mid ≥ 0.85 or ≥ 0.90 (Blaine's research priority). **Arm A** sorts by ask descending, which is the placer's current wave order ("safest (highest side_ask) first"). **Arm C** sorts by `e = ln a / ln mid` descending. Neither arm fits any parameters, so there is no look-ahead. Comparisons use only groups where both arms reach T. z is clustered by day × sport group.

| Floor | T (posted) | Groups (NBA/NCAAB/NHL) | A legs, ask, ρ | C legs, ask, ρ | A misses / ask-exp / mid-exp | C misses / ask-exp / mid-exp | Δ misses C − A (z) | Blocks won A → C | Mid-predicted wins A → C |
|---|---|---|---|---|---|---|---|---|---|
| 0.85 | 0.25 (1.28x) | 46 (13/19/14) | 7.9, 96.4, 0.335 | 2.0, 86.1, 0.038 | 0.41 / 0.27 / 0.36 | 0.13 / 0.28 / 0.29 | **−0.28 (−2.98)** | 28 → 40 | 31.8 → 33.7 |
| 0.85 | 0.35 (1.42x) | 43 (10/19/14) | 10.3, 96.2, 0.332 | 3.0, 86.2, 0.039 | 0.47 / 0.36 / 0.48 | 0.21 / 0.41 / 0.43 | −0.26 (−2.29) | 25 → 36 | 26.3 → 27.0 |
| 0.85 | 0.50 (1.65x) | 41 (8/19/14) | 14.1, 96.0, 0.320 | 4.0, 86.3, 0.039 | 0.59 / 0.51 / 0.67 | 0.29 / 0.55 / 0.57 | −0.29 (−2.12) | 22 → 31 | 20.6 → 22.2 |
| 0.90 | 0.25 | 45 (13/18/14) | 8.0, 96.4, 0.333 | 3.0, 91.2, 0.057 | 0.42 / 0.27 / 0.36 | 0.13 / 0.27 / 0.28 | −0.29 (−2.50) | 27 → 39 | 31.2 → 33.4 |
| 0.90 | 0.35 | 42 (10/18/14) | 10.4, 96.3, 0.330 | 4.1, 91.3, 0.058 | 0.48 / 0.36 / 0.48 | 0.21 / 0.36 / 0.38 | −0.26 (−2.12) | 24 → 33 | 25.8 → 28.2 |
| 0.90 | 0.50 | 38 (8/18/12) | 14.5, 96.2, 0.325 | 6.1, 91.4, 0.060 | 0.58 / 0.51 / 0.67 | 0.32 / 0.53 / 0.56 | −0.26 (−1.89) | 20 → 27 | 19.1 → 21.2 |

By sport, Δ misses per block (C − A) is negative in **all 18 sport × config cells**: NBA −0.13 to −0.54, NCAAB −0.17 to −0.22, NHL −0.14 to −0.50. At floor 0.85 and T 0.25, blocks won by sport were NBA 5 → 10, NCAAB 13 → 17, NHL 10 → 13.

**Maya's read, which should be taken as the conservative one:**
- **Real but small structural part.** Under a calibrated mid, the expected advantage is `Σ(a − mid)`, the gap between ask-implied and mid-implied misses. That is about 0.08 fewer misses per block (A 0.36 − 0.27 vs C 0.29 − 0.28), or +1.9 to +2.4 mid-predicted wins per ~45 blocks (~+4–5 pp block win probability). The realized −0.28 is about 3x that. The excess is luck: C's blocks also beat their own mid (0.13 misses vs 0.29 expected).
- **Six configs, overlapping groups, about 140 looks in this brief.** Bonferroni |z| ≥ 3.55. The best is −2.98. **Not promotable.**
- **Classes are not live classes.** The tracker's NBA/NHL `ceil` rows are player NO ceilings (banned on live tickets), NBA `floor` rows are standard YES (live needs `*PROT`), and NCAAB is excluded live. The replay tests spread arithmetic, which does not depend on class. It is not a live-class backtest.
- **Fewer legs is a side benefit, not a confound.** C reaches the same posted multiple with 2–6 legs instead of 8–15. That also lowers void/scratch exposure (CLA-398) and helps makers quote (the placer caps legs per rung for that reason). It does not change the paid price, because `P` depends on `A` only.
- **Possible stale-quote contamination.** CLA-292 found that 36% of tracker closes were stale. The width ≤ 5c veto removes the worst rows (arm A's mean ρ fell from 0.94–3.6 in the 95–99c cells to 0.33). The forward test must use live-book quotes taken at build time.

---

## 6. Shadow notes carried from CLA-547

### 6.1 S547-1: NHL solo player-NO ceilings (Q7)

| Cut | Legs | Hit − ask (pp) | z (game) | z (slate) | Misses |
|---|---|---|---|---|---|
| Full | 73 | +8.1 | 3.32 | **2.09** | 4 (9.9 expected) |
| Drop Dec 3 | 59 | +6.5 | 2.37 | 2.02 | 4 |
| Drop Dec 8 | 50 | +10.4 | 3.90 | 1.90 | 1 |
| Drop Dec 26 | 56 | +7.8 | 2.64 | 1.85 | 4 |
| Drop Dec 3, 8, 26 | 19 | +8.1 | 1.77 | 1.99 | 1 |

The probability of 4 or fewer misses against a Poisson mean of 9.9 is about 0.03 one-sided, which does not survive multiple-testing correction. The unselected tracker NHL ceilings at ρ ≤ 0.10 point the same way (+3.0 pp vs mid, z 2.25, n 991). That is a small, universe-wide lean toward NHL player unders, not a solo-leg effect. **Status: shadow, no live use** (player NO ceilings are banned on Kalshi). For Dabble NHL "less" legs it suggests anchoring on the Kalshi mid rather than the in-house model, which ran −12.5 pp on those legs in CLA-547 §6.

### 6.2 NFL opposing-offence floor pairs

No new data exists before the Dec 27 holdout. Status unchanged: a shadow warning only.

---

## 7. Sport by sport: analog, data, expected effect on leg hit probability, test plan

Shared across all sports: price = `A + f` (walk-forward `f`), leg probability = mid, rung keeps `1 − f·M`, rank marginal legs by `e = ln a / ln mid` within each class.

| Sport | Analog of the marginal leg | Data available now | Expected effect on leg hit probability | Test plan |
|---|---|---|---|---|
| **NBA** | Boosters: other-game tail totals, team totals, 1H/1Q lines. Anchors: `*PROT` star floors at 96c+ mid. | Placed legs 4,336; tracker 9,547 with bid/ask; fills 187 NBA-dominant | Ask overstates hit by 15.7 pp at ρ > 0.60; mid calibrated (−0.1 pp, z −0.34) | Forward shadow of S581-1 on live-eligible classes; ≥ 30 slates |
| **NFL** | `*PROT` rec/rush/pass-yard floors as anchors; game-total NO and team-total YES as boosters | Placed legs 589 (no bids); fills 45 NFL-dominant | Expect the same ρ mechanism (Sunday books are deep, so ρ should be low below 95c). `*PROT` < 96c stays vetoed. | Capture bid/ask in the shadow log for every NFL candidate; test ρ > 0.60 hit vs ask over ≥ 300 legs; pool with NCAAF for the block contrast |
| **NHL** | Tail-total NO (Over 9.5/10.5) and total YES. No NHL `*PROT` series, so boosters only. | Tracker 1,466 (99 games); placed legs 1,073; fills 55 | ρ > 0.60 rows lose 32.9 pp vs ask (n 50). Tight books are calibrated, with a slight lean toward under (S547-1, banned class) | Shadow S581-1 on tail/total legs only; keep goalie/referee booster filters (CLA-110/120/341) ahead of efficiency ordering |
| **NCAAB** (research only) | Spreads and totals on a huge slate | Tracker 10,717; placed 525 | ρ > 0.60: −2.9 pp vs ask (z −4.01), mid +1.5 | None for live tickets (excluded). Use as the large-n check of the mechanism only. |
| **NCAAF** | Bowl spreads and totals | 45 placed legs, 2 fills; no bids | Unknown; expect the same arithmetic | Log bid/ask in shadow; report separately, gate only at n ≥ 200; check ESPN bowl close contamination (CLA-029/062) |
| **MLB** (off-season) | Cross-game team-total YES; extreme game-total NO; pitcher K floors behind `*PROT` if Kalshi lists a protected series | None on Kalshi combos | Same price and spread arithmetic expected. Spring books may be thin, so expect a higher ρ. | Spring 2027: (1) confirm combo eligibility; (2) shadow-log ρ and e on every candidate; (3) check `P ≈ A + f` on the first 30 MLB-containing fills (kill sport-blindness if residual |z| ≥ 2); (4) measure K-floor × total-NO covariance before any same-game stack |

---

## 8. Spec (prototype; not executed, not wired)

### 8.1 Features (all known at build time)

| Name | Definition |
|---|---|
| `a`, `b` | leg side ask and bid from the live book at build time |
| `mid` | `(a + b)/2`; for a `*PROT` leg, its own mid |
| `w` | `a − b` |
| `rho` | `(a − mid)/(1 − a)` |
| `e` | `ln(a) / ln(mid)` (1 = no spread loss) |
| `f_wf` | median `P − A` over fills at posted ≥ 20x from the previous 14 days only (strictly before the slate) |
| `rung_keep` | `1 − f_wf · M` for paid rung `M` |
| `posted_needed` | `1 / (1/M − f_wf)`; `inf` if `f_wf · M ≥ 1` |
| `block_excess_exp` | `Σ (a − mid)` over the block's legs: expected extra misses relative to the ask |

### 8.2 Rules (order matters; standing orders first)

1. Standing-order eligibility is unchanged: sports NBA/NFL/NHL/NCAAF/MLB (NCAAB blocked); `*PROT` on every YES player prop with mid ≥ 0.96; no player NO ceilings; one leg per player; if the safer rung is capped, switch players; Protected Picks on.
2. Quote vetoes: `a < 0.98`, `w ≤ 0.05`.
3. Anchors (`*PROT` star floors, high-conviction winning-side YES) are chosen as today.
4. **S581-1 (shadow):** fill the remaining booster/filler slots in descending `e` (ties: higher `mid`), subject to mid ≥ Blaine's requested floor, until `posted_needed` is reached.
5. **Rung audit warning (spec for review):** if `rung_keep < 0.60`, warn that the paid rung keeps less than 60% of fair win probability. Report `posted_needed`. This is a warning, not a block.
6. **Dabble (spec for review):** rank the 16 legs by the Kalshi twin's mid where one exists, never by the ask. Exclude twins with ρ > 0.60 as anchors. Still exactly 16 legs.

### 8.3 Prototype Python (not executed)

```python
import math

def leg_eff(a: float, b: float) -> dict:
    mid = (a + b) / 2.0
    rho = (a - mid) / (1.0 - a) if a < 1 else float("inf")
    e = math.log(a) / math.log(mid) if 0 < mid < 1 else 0.0
    return {"mid": mid, "w": a - b, "rho": rho, "e": e}

def rung_terms(M: float, f_wf: float) -> dict:
    keep = 1.0 - f_wf * M
    posted = 1.0 / (1.0 / M - f_wf) if keep > 0 else float("inf")
    return {"rung_keep": keep, "posted_needed": posted}

def fill_block(anchors, candidates, M, f_wf, floor, legal):
    """anchors: legs already chosen under standing orders.
    candidates: dicts with ticker, side, a, b, game, player_key.
    legal(leg, chosen) -> bool applies ALL standing-order rules
    (NCAAB block, *PROT YES >= 0.96 mid, no player NO ceilings,
    one leg per player, <= 3 per game, switch-player rule)."""
    tgt = rung_terms(M, f_wf)
    need_log = math.log(tgt["posted_needed"]) if math.isfinite(tgt["posted_needed"]) else float("inf")
    chosen = list(anchors)
    G = sum(-math.log(l["a"]) for l in chosen)
    pool = []
    for c in candidates:
        x = leg_eff(c["a"], c["b"])
        if c["a"] >= 0.98 or x["w"] > 0.05 or x["mid"] < floor:
            continue
        pool.append({**c, **x})
    pool.sort(key=lambda l: (-l["e"], -l["mid"]))
    for l in pool:
        if G >= need_log or len(chosen) >= 26:
            break
        if legal(l, chosen):
            chosen.append(l)
            G += -math.log(l["a"])
    return {
        "schema": "cla581.block_eff.v1", "M": M, "f_wf": f_wf, **tgt,
        "reached": G >= need_log, "n_legs": len(chosen),
        "block_excess_exp": sum(l["a"] - (l["a"] + l["b"]) / 2 for l in chosen if "b" in l),
        "legs": [{"leg": f'{l["ticker"]}:{l["side"]}', "a": l["a"], "mid": l.get("mid"),
                  "rho": l.get("rho"), "e": l.get("e")} for l in chosen],
    }
```

### 8.4 Shadow output schema `cla581.block_eff.v1` (one row per rung per build, with both orderings)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `ts_build`, `slate_date`, `label`, `rung_M` | str / ISO / date / str / float | build identity; `ts_build` must precede the first game start |
| `f_wf`, `rung_keep`, `posted_needed` | float | §8.1 |
| `arm` | `A_ask_desc` / `C_eff_desc` | both are written for every rung |
| `legs` | list of {leg, sport, cls, a, b, mid, rho, e} | chosen legs |
| `n_legs`, `posted_reached`, `block_excess_exp` | int / float / float | |
| `y_legs`, `y_block` | list / int / null | filled after settlement only; never read before Blaine releases the holdout |

Write to `research/claude_architect/reports/CLA-581_scripts/shadow/` or wherever Blaine assigns. Do not wire into `fast_parlay_placer.py` or `prewarm_pool.py`.

---

## 9. Promotion criteria, kill conditions, ledger

**Candidate for promotion (after Blaine sees it):** S581-1 as a pre-bet audit recommendation ("C ordering would reach this rung with k fewer legs and X fewer expected misses"), plus the `rung_keep` warning. No placer change.

Promotion requires all of:
1. **Paper first.** Run both arms on every rung build, scored as single-contract legs at the build-time mid, over ≥ 30 slates, live-eligible classes only (`*PROT` YES 96c+, tail NO, total YES, team YES), in ≥ 3 of NBA/NFL/NHL.
2. **Forward t ≥ 3.0** (slate-clustered) on the contrast `(misses_C − misses_A)` at the same posted multiple, measured only on data after the Dec 27+ holdout is released.
3. **Calibration.** Mid Brier ≤ ask Brier in every sport, and no sport with |hit − mid| z ≥ 2 on C-chosen legs (sport-blindness check).
4. **Structural check.** The realized gain must be at least 50% of the mid-predicted `Σ(a − mid)` gain, so that a lucky run cannot pass alone.
5. Blaine says yes.

**Kill:** contrast ≥ 0 after 15 slates; C's average chosen mid falls below Blaine's floor; any `*PROT` leg recommended under a 96c mid; or the NFL ρ > 0.60 cell shows no ask shortfall over ≥ 300 legs (the mechanism fails to transfer to NFL).

**Multiple-testing ledger (CLA-581), about 140 looks:** Q1 decomposition 19 cells; Q2 floor weeks/regions 12; Q3 elasticity 10; Q4 calibration 37 cells; Q5 Brier arms 20; Q6 replays 10 exploratory arms + 4 unvetoed + 6 vetoed configs × 3 sports (24); Q7 jackknife 10; Q8 Dabble 1. Bonferroni two-sided 5% bar: |z| ≥ 3.55. **No CLA-581 cell clears it.** The largest are pooled ρ > 0.60 ask shortfall (z −5.58, which is a description of the ask, not a selection rule, and is consistent with CLA-404), NCAAB ρ > 0.60 (−4.01, research only) and the replay contrast (−2.98). CLA-547 counts are unchanged and still apply.

**Holdout:** untouched. Last day read: Dec 26 (fills, placed legs); Dec 25 (tracker panel).

---

## 10. What this changes

- **Retire** CLA-547 §8 rule 3 (`p_hat ≥ need + 0.005`) as a selector. It cannot pass any leg. Keep `need` only as an explanation of why every add costs EV at `c < 1`.
- **Restate CLA-547's credit lever as a rung lever:** a paid rung `M` keeps `1 − f·M` of fair win probability in every sport. At current floors, the 500x and 1000x rungs keep 0–55%, depending on a weekly `f` that moved by a factor of 2.7 in December.
- **New sport-blind shadow lead S581-1:** within each class, fill slots by spread efficiency `ln a / ln mid`, not by highest ask. It reaches the same posted multiple with fewer, tighter 86–92c legs, and in the replay it had fewer misses in all three sports with data.
- **No sport-specific offsets.** The mid is the leg probability in NBA, NCAAB and NHL. NFL, NCAAF and MLB need bid/ask capture before the spread mechanism can be confirmed there.
- **Open items:** S581-1 forward shadow; NFL/NCAAF/MLB bid/ask capture; S547-1 and the NFL opposing-floor note stay shadow.
