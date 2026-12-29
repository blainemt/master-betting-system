# CLA-727 — Leg-Selection Rules: follow-through on CLA-697 (Walk-Forward Validation of CLA-650 "Not found"), pass 2

Claude Architect, worker 5 · 2026-12-28, 08:24–09:05 AM PT · research, spec and prototype only. No bets, no RFQs, no production edits, no daemons touched, no commit, no push.

**Starting point.** CLA-697 showed that CLA-650's missing-evidence gate fails as a selection rule: blocking legs for a missing model probability or injury row would have halved expected winners. It kept the gate as an audit layer (v1.1 amendments A1–A4) and identified two existing cuts that do pay: *PROT under 96¢ and unprotected YES props. This pass does not re-run CLA-697's flag cells, fold splits or gate walk-forward. It turns CLA-697's conclusion into explicit **leg-selection rules** and tests the questions CLA-697 left open:

1. Which inclusion thresholds hold across folds, by class and price band?
2. Which vetoes still add expected wins when they are stacked?
3. Independence: same player, same team and same game.
4. Exposure: contract reuse across tickets and ladders.
5. Dabble 16-leg accuracy.
6. Can today's pool fill a 50x–1000x rung at all under the rules?

**Holdout.** Every graded row comes from a game dated Dec 26, 2026 or earlier. Sources: `CLA-650_scripts/j650.jsonl` (10,953 placed Kalshi ticket-legs, 277 tickets, Dec 3–26) and `CLA-088_scripts/legs_u.jsonl` (Dabble unique legs, Oct 21–Dec 25). The current `data/prewarm_pool/latest_pool.json` (written 08:26 AM PT Dec 28, 237 legs) was read for quotes and fields only. No Dec 27+ result was opened. No SQLite database was opened.

**Method.** `python3` cannot run in this runner. Every number below comes from an inline, read-only `jq` program; the programs are in `CLA-697`'s and this pass's `CLA-727_scripts/README.md`. SEs are game-clustered. Residual r = y − p2 in percentage points, where p2 is the leg price used in CLA-650/697 (placer mid → ask → tracker mid). Folds: **dev** Dec 3–15 and **test** Dec 16–26. The prototype `CLA-727_scripts/cla727_leg_rules_v1.py` has **not been executed**.

---

## 1. Verdict and executive summary

**Verdict: adopt `cla727.leg_rules.v1` as a shadow rule set (§6). Nothing is promoted to live code. The research-only hold stands, and Blaine decides.** The rule set uses only two accuracy vetoes that hold out of sample: *PROT YES under 96¢ and YES props without *PROT. Everything else in it is an independence or exposure rule. Those rules are justified by correlation and ladder-wipe risk, not by a claim that the legs they remove lose. 137 tests are logged. Three cells clear Holm (|z| ≥ 3.56). Two are structural correlations, and the third is placement-level and inflated by copies.

1. **Inclusion thresholds (test fold, legs at 80¢+).**
   - **PROT floors** are the only large class that sits below price: −1.3 (80–85¢), −3.4 (SE 1.9, 85–90¢), −3.5 (SE 2.2, 90–96¢). At **96¢+ all 116 hit** against a mean price of 97.0.
   - **NO ceilings** are calibrated in every band in both folds (test: +0.1, −0.0, +1.0, +1.9).
   - **Tail-total NO** at 90–96¢ is +5.0 (SE 2.5, n 55, 31 games).
   - **Alt-spread NO** below 90¢ is −8.0 / −7.9 in test against +7.6 / +2.2 in dev, so the sign is unstable.
   - Thresholds: **K2 *PROT ≥ 96¢, K3 ceilings ≥ 85¢ pregame, K4 boosters ≥ 90¢ with sharp agreement.**
2. **Stacked vetoes (same-price replacement counterfactual, realized wins 4).**
   - prot96 alone gives 7.49 expected wins; prot96 + unprotected-YES gives **9.22**. Both are positive in both folds.
   - Every further veto lowers expected wins in the test fold once those two are in place: NCAAB −0.26, in-play ceilings −0.32, alt-spread under 90¢ −0.18, legs under 85¢ −1.15.
   - So only K1/K2 are accuracy vetoes. NCAAB stays excluded because it is a standing order, not because of this test.
3. **Independence.** On unique contracts, legs on the **same player** are strongly coupled:
   - YES+YES r **+0.359 (SE 0.071, 1,443 pairs)**. These are mostly nested rungs of one stat.
   - NO-ceiling+NO-ceiling r +0.154 (SE 0.055).
   - YES floor + NO ceiling on the same player r **−0.114 (SE 0.032)**. This is a hedge, and it lowers the chance that every leg hits.
   - Different players: same team r −0.018 to +0.079, opposite teams r −0.017 to +0.019. Both are effectively zero, which agrees with CLA-087 and CLA-348.
   - Rule: **K5, one leg per player per ticket.**
4. **Stacked players underperform modestly.** A second leg on the same player within a ticket runs −9.1 (dev, SE 3.8) and −4.4 (test, SE 1.6) at placement level. On unique contracts the gap is −2.1 (SE 1.7), and after the 96¢ rule it is −3.8 (SE 2.7). The sign is the same in both folds and matches CLA-282's −3.8 pp, but it is not significant. As a ticket counterfactual, the cap is neutral to slightly negative (4.00 → 3.03, test fold 1 → 1). K5 is therefore an independence rule, not an accuracy veto.
5. **Contract reuse concentrates losses.**
   - 2,251 of 5,524 contracts sat on two or more tickets. Those contracts produced **71% of all ticket-slot misses** (1,171 of 1,648).
   - Contracts reused on 10+ tickets hit **72.4% against 85.3¢ (r −12.9, SE 4.9; 58 contracts, 23 games)**. After the 96¢ rule that falls to −4.2 (SE 4.5).
   - On Dec 25, one leg (a *PROT rebounds floor at 87.5¢) was the **lone miss on four rungs of the same ladder** (D25_50, D25_100, D25_500, D25_1000).
   - Rule: **K6, a contract on at most 3 rungs of one ladder.** This is an exposure rule. In expected wins it is neutral once K2 is in place (9.22 → 8.72).
6. **Multiplier feasibility is the binding constraint.**
   - At fair prices, 100x needs 28 legs at 85¢, 44 at 90¢ or 113 at 96¢. Labeled "100" ladder tickets in the panel had a median of 37 legs and a fair price product of 319x.
   - If the PROT 90–96¢ shortfall (−3.5 pp) were spread across 44 legs, the ticket's win probability would fall to **17%** of fair (0.961^44).
   - Today's pool under K1–K8 yields 3 *PROT legs and 12 Dec 28 boosters. Their fair multiplier (1 / product of mids) is **1.83x**.
   - **Rule K9: do not relax thresholds to fill a rung.** If a rung cannot be filled with compliant legs, it is not built.
7. **Dabble 16 legs.**
   - Dabble no-vig `q` is calibrated: 70–80 → 77.8/77.8 and 74.5/75.1; 80–90 → 87.3/85.1; 90+ → 97.7/91.2.
   - Since Nov 28 the slips drifted to a mean `q` of **0.611**. The realized leg hit rate was 64.3%, which gives P(16/16) ≈ 0.085%. 0 of 33 fully graded slips went 16/16.
   - A slip whose legs average 0.92 has a 26% chance of 16/16; at 0.96 it is 52%.
   - Rules: **D2 hard floor q ≥ 0.85, target mean ≥ 0.92**, one leg per player, at most 3 legs per event, exactly 16 legs.

---

## 2. Data

| Input | Rows | Use |
|---|---|---|
| `CLA-650_scripts/j650.jsonl` | 10,953 ticket-legs · 5,524 unique contracts · 277 tickets · Dec 3–26 | N1–N7 |
| `CLA-088_scripts/legs_u.jsonl` | 962 graded Dabble unique legs (565 with Dabble no-vig `q`) · 79 slips, 33 with all 16 graded | N8 |
| `data/prewarm_pool/latest_pool.json` | 237 legs, 08:26 PT Dec 28, pregame, 9 Dec 28 games plus some Dec 29 NCAAF/NHL | Worked examples (§7) |

Class codes follow CLA-650: PROT_FLOOR_YES, PROP_CEILING_NO, STD_PROP_YES (unprotected YES prop), TAIL_TOTAL_NO, ALT_SPREAD_NO, TOTAL_FLOOR_YES, MONEYLINE_YES/NO, SPREAD_YES. PROT floors appear only in the test fold, because *PROT series started mid-December.

---

## 3. N1 — calibration by class × price band × fold (inclusion thresholds)

Residual vs price, pp (game-clustered SE). Cells with fewer than 30 legs in both folds are omitted.

| Class | Band | Dev n/g · hit · p · r (SE) | Test n/g · hit · p · r (SE) · Brier |
|---|---|---|---|
| PROT_FLOOR_YES | 80–85 | — | 334/41 · 81.1 · 82.5 · −1.3 (3.6) · 0.152 |
| PROT_FLOOR_YES | 85–90 | — | 801/38 · 84.1 · 87.5 · **−3.4 (1.9)** · 0.134 |
| PROT_FLOOR_YES | 90–96 | — | 775/42 · 88.6 · 92.2 · **−3.5 (2.2)** · 0.101 |
| PROT_FLOOR_YES | 96+ | — | 116/17 · **100** · 97.0 · +3.0 · 0.001 |
| PROP_CEILING_NO | 80–85 | 255/50 · 88.6 · 82.8 · +5.8 (2.6) | 377/59 · 83.0 · 82.9 · +0.1 (3.2) · 0.142 |
| PROP_CEILING_NO | 85–90 | 601/53 · 88.7 · 87.5 · +1.1 (2.8) | 1,047/85 · 87.3 · 87.3 · −0.0 (1.8) · 0.110 |
| PROP_CEILING_NO | 90–96 | 493/36 · 91.1 · 91.9 · −0.9 (2.7) | 1,024/82 · 93.1 · 92.1 · +1.0 (1.9) · 0.065 |
| PROP_CEILING_NO | 96+ | — | 100/21 · 99.0 · 97.1 · +1.9 (0.9) · 0.010 |
| STD_PROP_YES | 80–85 | 46/20 · 80.4 · 82.9 · −2.5 (5.8) | 166/37 · 84.3 · 82.7 · +1.6 (3.1) · 0.132 |
| STD_PROP_YES | 85–90 | 130/25 · 89.2 · 87.6 · +1.6 (2.6) | 219/48 · 87.2 · 87.3 · −0.1 (2.8) · 0.112 |
| STD_PROP_YES | 90–96 | 98/25 · 87.8 · 91.6 · −3.8 (6.9) | 204/44 · 95.6 · 91.9 · +3.7 (1.5) · 0.044 |
| TAIL_TOTAL_NO | 80–85 | 16/4 · 100 · 83.8 · +16.2 | 54/33 · 87.0 · 82.5 · +4.6 (5.6) · 0.114 |
| TAIL_TOTAL_NO | 85–90 | 95/10 · 69.5 · 88.2 · −18.8 (15.7) | 71/39 · 94.4 · 87.1 · +7.2 (3.5) · 0.060 |
| TAIL_TOTAL_NO | 90–96 | 107/14 · 89.7 · 91.6 · −1.9 (8.3) | 55/31 · 96.4 · 91.4 · **+5.0 (2.5)** · 0.037 |
| ALT_SPREAD_NO | 80–85 | 42/25 · 90.5 · 82.9 · +7.6 (4.8) | 62/34 · 74.2 · 82.1 · −8.0 (6.4) · 0.197 |
| ALT_SPREAD_NO | 85–90 | 57/35 · 89.5 · 87.3 · +2.2 (4.8) | 113/55 · 79.6 · 87.5 · −7.9 (6.2) · 0.166 |
| ALT_SPREAD_NO | 90–96 | 148/55 · 96.6 · 91.9 · +4.7 (2.3) | 45/29 · 91.1 · 92.1 · −1.0 (5.2) · 0.080 |
| TOTAL_FLOOR_YES | 80–85 | 55/28 · 76.4 · 81.5 · −5.1 (8.7) | 36/21 · 86.1 · 82.2 · +3.9 (7.3) · 0.123 |
| TOTAL_FLOOR_YES | 85–90 | 40/21 · 82.5 · 87.3 · −4.8 (8.5) | 76/34 · 89.5 · 87.2 · +2.3 (5.5) · 0.094 |
| TOTAL_FLOOR_YES | 90–96 | 98/42 · 81.6 · 91.9 · **−10.3 (6.5)** | 34/14 · 94.1 · 92.8 · +1.3 (4.2) · 0.053 |

Reads, by lane:
- **Protected star floors.** Below 96¢ the class runs 1–4 pp under price, with no offsetting band. At 96¢+ it is 116/116, but only 17 games. A cluster SE on an all-hit cell is degenerate, so the 96+ cell is "no miss observed", not a measured edge. This is a third independent confirmation of the CLA-276/296 96¢ rule, on a different slice (class × band × fold).
- **NO ceilings.** Calibrated everywhere pregame, so the mid is the probability. Price level is not an accuracy lever for this class. The only weak cell is in-play 80–90¢ (CLA-697: −4.8 → −7.1).
- **Boosters.** Tail-total NO in the test fold beats price at every band, but dev at 85–90¢ is −18.8 on 10 games. Alt-spread NO below 90¢ flips sign. At 90–96¢ both booster classes are within noise of price or above it. Team-total/total floor YES at 90–96¢ is −10.3 in dev and +1.3 in test, so it is unstable. A 90¢ booster floor keeps the bands that do not flip.
- **Unprotected YES props (STD_PROP_YES)** are calibrated here, but they are banned on live tickets by standing order (*PROT mandatory). N2 shows that cutting them still adds expected wins at the ticket level. The CLA-697 T1 control was −3.4 across all prices.

---

## 4. N2 — which vetoes still pay when stacked (ticket counterfactual)

Each flagged leg is replaced by a leg at the same price that hits with probability p2. The fair multiplier is unchanged. Expected wins = Σ over tickets [all unflagged legs hit] × Π p2(replaced). Realized: 4 wins (dev 3, test 1). The prot96 figure differs from CLA-697's 7.35 because legs with no p2 fall back to `pr`, then 0.85.

| Veto stack | Legs replaced | Expected wins | Dev | Test | Δ test vs previous row |
|---|---|---|---|---|---|
| none | 0 | 4.00 | 3.00 | 1.00 | — |
| prot96 (K2) | 2,510 | 7.49 | 3.00 | 4.49 | +3.49 |
| + unprotected YES (K1) | 3,828 | **9.22** | 3.32 | **5.91** | +1.42 |
| + NCAAB (K8) | 4,990 | 10.35 | 4.69 | 5.65 | −0.26 |
| + in-play NO ceiling | 5,469 | 10.02 | 4.69 | 5.33 | −0.32 |
| + alt-spread NO < 90¢ | 5,727 | 9.84 | 4.69 | 5.15 | −0.18 |
| + any leg < 85¢ | 7,172 | 8.54 | 4.54 | 4.00 | −1.15 |
| player stack cap alone (K5) | 1,127 | 3.03 | 2.03 | 1.00 | — |
| reuse ≥ 6 tickets alone | 2,100 | 6.64 | 3.75 | 2.89 | — |
| prot96 + K1 + K5 | 4,217 | 8.25 | 2.34 | 5.91 | 0.00 vs 9.22-row |
| prot96 + K1 + reuse6 | 5,094 | 8.72 | 4.00 | 4.72 | −1.19 vs 9.22-row |
| prot96 + K1 + K5 + reuse6 | 5,466 | 8.13 | 3.02 | 5.11 | −0.80 vs 9.22-row |

Breakdown by fair-multiplier bucket for prot96 + K1: <75x 6.81 · 75–175x 1.27 · 175–375x 0.06 · 375–750x 1.05 · 750x+ 0.03. Nearly all of the gain comes from low-multiplier tickets. No rule rescues a 1000x ticket.

**Read.** K1 and K2 are the only vetoes that add expected wins in both folds. NCAAB exclusion helps in dev (+1.37) and hurts slightly in test, and it stays only because it is a standing order. Price floors below 85¢ and in-play ceiling vetoes remove legs that beat their price in this panel, so they are kept as **trap** rules from standing orders and CLA-641, not as accuracy rules. Reuse looks strong alone (+2.64) only because it overlaps prot96: the heavily reused legs were the 85–95¢ *PROT legs.

The 16 one-miss tickets show the same picture. In 13 of them the lone miss is vetoed by K0/K1/K2/K3/K8: K2 ×5 (four were the same Dec 25 leg), K1 ×3, K8 ×2, K0 no quote ×2, K3 ×1 (a 50¢ ceiling). The other three lone misses were NO ceilings at 86–89.5¢, which pass K3. Counting rescues this way is selection on the outcome. The expected-wins column above is the honest measure.

---

## 5. N3–N7 — independence and exposure

### 5.1 Pair correlation within a game (unique contracts)

Residual correlation corr(e_i, e_j), e = y − p2, over all leg pairs in a game. Y = YES prop (PROT or standard), C = NO ceiling, B = booster (tail total, alt spread, total floor), G = game line.

| Relation | Pair | Pairs / games | corr (SE) |
|---|---|---|---|
| same player | Y+Y | 1,443 / 74 | **+0.359 (0.071)** |
| same player | C+C | 1,550 / 116 | +0.154 (0.055) |
| same player | Y+C | 1,839 / 91 | **−0.114 (0.032)** |
| same team, different player | C+C | 10,893 / 146 | +0.079 (0.041) |
| same team | Y+Y | 7,163 / 96 | +0.043 (0.030) |
| same team | Y+C | 10,976 / 100 | −0.018 (0.014) |
| opposite team | C+C / Y+C / Y+Y | 14,982 / 14,554 / 8,516 | +0.019 / −0.006 / −0.017 (0.012–0.019) |
| any | B+B (two boosters, same game) | 1,529 / 192 | +0.03 |
| any | B+Y / B+C | 6,445 / 7,857 | +0.03 / +0.01 |
| any | B+G | 314 / 69 | +0.13 |

Implications:
- **Same-player YES floors** are mostly nested rungs of one stat (REB 1.5+ and REB 3.5+). Two of them behave like about 1.3 legs of information at the multiplier of 2. Kalshi's combo pricing charges for same-game correlation (CLA-268), so the coupling is not free.
- **A same-player YES floor plus a NO ceiling** is anti-correlated, so the ticket pays a multiplier for two legs and is more likely to lose one of them. This is the "ceiling trap" in numbers.
- **Different players** in the same game are effectively independent, including teammates. Game caps are about variance and blowout scripts, not about measured correlation.
- **Boosters** are independent of props in the same game (+0.01/+0.03). One booster per game is enough. Two boosters in one game (B+B +0.03) are also nearly independent, but two lines on the same game script (B+G +0.13) are not.

### 5.2 Player stacking within a ticket (test fold, legs at 80¢+, excluding NCAAB)

| Cut | Stacked (player twice or more) n/g · r (SE) | Single n/g · r (SE) |
|---|---|---|
| All props, player twice, placement level | 865 / 45 · −4.4 (1.6) | 3,768 / 100 · +0.7 (0.9) |
| All props, player 3+ times, placement level | 530 / 22 · −4.0 (2.8) | — |
| PROT only, same player | 702 / 25 · **−6.4 (1.4)** | — |
| PROT 90–96¢ | 318 / 26 · −9.1 (3.1) | 457 / 41 · +0.3 (2.4) |
| PROT 96+ | 43 / 7 · +3.3 (all hit) | 73 / 16 · +2.8 (all hit) |
| NO ceiling 90–96¢ | 248 / 29 · −4.9 (4.7) | 776 / 81 · +2.9 (1.2) |
| Unique contracts | 654 / 46 · −1.5 (1.5) | 2,062 / 100 · +0.6 (0.8) |
| Excluding prot96 legs | 632 / 41 · −2.3 (2.5) | 2,621 / 98 · +1.5 (1.0) |

Dev fold, all props: stacked 56 legs / 5 games −9.1 (3.8) vs single +1.2 (2.0).

The PROT-only placement cell passes Holm, but it is inflated by copies: the same stacked legs were repeated across waves. Collapsed to unique contracts, the gap is −2.1 (SE 1.7). The 96¢ rule removes most of it, and at 96¢+ stacked legs did not miss. **K5 is adopted for independence and multiplier efficiency (§5.1), not as an accuracy veto.**

### 5.3 Contract reuse across tickets (unique contracts)

| Tickets per contract | Contracts | Hit / p · r (SE), all | Test r (SE) | Test r after prot96 (SE) | Ticket slots missed |
|---|---|---|---|---|---|
| 1 | 2,853 priced (3,273 all) | 86.3 / 85.2 · +1.2 (0.7) | +0.6 (0.8) | +1.1 (0.9) | 477 |
| 2–3 | 1,412 (1,589) | 86.2 / 84.1 · +2.1 (1.4) | +0.1 (1.3) | +2.0 (1.2) | 529 |
| 4–9 | 553 (599) | 86.3 / 87.8 · −1.6 (1.7) | −2.2 (2.0) | −3.9 (3.7) | 454 |
| 10+ | 58 (63) | **72.4 / 85.3 · −12.9 (4.9)** | −10.8 (3.7) | −4.2 (4.5) | 188 |

At a threshold of 6+ tickets: dev gap −5.8, test gap −2.5. The sign is the same, and the gap shrinks to −1.8 (SE 3.2) after prot96. The most-reused misses were Dec 26 MEM–LAC *PROT assists/rebounds legs at 85–95¢ on 13–16 tickets each, and Dec 3 unprotected YES props at 74–77¢ on 12 tickets. K1/K2 remove all of them.

**Read.** Reuse does not predict misses once K1/K2 apply. It multiplies the damage when a leg does miss. When the same contract sits on every rung, the rungs of a ladder are one bet, not five. Under a fixed set of ticket win probabilities, P(at least one winning ticket) is highest when tickets share no legs. K6 therefore caps reuse to keep the ladder diversified. In expected wins it costs about 0.5 against 9.22, which is within the noise of replacement draws.

### 5.4 Game concentration within a ticket (test fold)

Legs from a game holding 1–2 / 3–5 / 6–9 / 10+ legs of the ticket: r +2.0 (2.0) / −1.3 (1.4) / +0.2 (1.0) / −1.3 (1.0). In dev: +7.6 / +3.5 / −0.7 / −1.4. The trend is weakly negative and not significant. K7, the game-share cap, is an exposure rule. The median 1000x-fair ticket in the panel had 10 legs from one game out of 50.

---

## 6. Specification — `cla727.leg_rules.v1`

Every rule is either an **accuracy veto** (A), backed by out-of-sample evidence, or an **exposure/structure rule** (E), backed by correlation, standing orders or ladder-wipe risk. A rule never changes a leg probability: p = mid (CLA-697 G11). CLA-697 v1.1 (A1–A4) remains the audit layer, and NOT_EVALUATED ≠ PASS.

### 6.1 Kalshi protected combos (50x / 100x / 250x / 500x / 1000x ladders)

| ID | Type | Rule | Evidence |
|---|---|---|---|
| K0 | E | Leg needs a two-sided quote (bid and ask) and a ticker on the slate date | Pool includes Dec 29 legs; null-price lone misses |
| K1 | A | Protected Picks on every ticket. Every YES player prop must be a `*PROT` series with `protected = true`, otherwise veto | Standing order; N2 +1.42 test wins |
| K2 | A | *PROT YES: mid ≥ **0.96**, width ≤ 5¢, `injury_status` recorded (otherwise switch players) | N1: −3.4/−3.5 below 96¢, 116/116 at 96+; N2 +3.49 test wins |
| K3 | E | NO ceiling, pregame: mid ≥ **0.85**. Below 85¢ is a "trap" (standing order). Prefer ≥ 0.90 | N1: calibrated 85–96¢ in both folds |
| K4 | A/E | Booster (tail-total NO, team-total NO/YES, alt-spread NO): mid ≥ **0.90**, width ≤ 3¢, `sharp_p` FOUND_FRESH and \|sharp_p − mid\| ≤ 3 pp (CLA-697 A1), **≤ 1 booster per game**. NHL boosters are tagged G6 until goalies are confirmed (about 2:30 PM PT) | N1: tail NO 90–96 +5.0; alt NO < 90 flips sign; §5.1 B+G +0.13 |
| K5 | E | **One leg per player per ticket.** No YES floor + NO ceiling on the same player. **Ceiling rule:** if player X's safer rung is blocked by a cap, take the next-best compliant leg on a *different* player, never a tighter rung on X | §5.1 +0.36 / −0.11; §5.2 |
| K6 | E | A contract may sit on at most **3 rungs of one ladder** and at most 3 tickets per wave set. Each wave uses a distinct `--label` | §5.3; Dec 25 four-rung wipe |
| K7 | E | ≤ 25% of a ticket's legs from one game (minimum 2 allowed) | §5.4, exposure only |
| K8 | E | No NCAAB legs (standing order; `--include-ncaab` never used) | Standing order |
| K9 | E | **Rung feasibility:** build a rung only if K0–K8 can fill it. Never relax K2/K3/K4 or tighten a rung on the same player to reach a multiplier. Report the unfilled rung to Blaine | §1 item 6, §7 |
| K10 | E | In play: no NO ceiling under 90¢. If the orderbook GET fails, exclude the leg (CLA-697 A2) | CLA-697 T3/T8, CLA-641 |

**Legs needed per rung at fair prices** (n = ln M / ln(1/p)). The RFQ's protected payout sits below the fair product: labeled "100" tickets had a fair product of 319x. Treat these counts as lower bounds.

| Mean leg price | 50x | 100x | 250x | 500x | 1000x |
|---|---|---|---|---|---|
| 0.85 | 24 | 28 | 34 | 38 | 43 |
| 0.90 | 37 | 44 | 52 | 59 | 66 |
| 0.93 | 54 | 63 | 76 | 86 | 95 |
| 0.96 | 96 | 113 | 135 | 152 | 169 |

**Multiplier efficiency.** When legs are calibrated, P(ticket wins) ≈ 1/fair multiplier whatever the composition. Leg choice can only help by (a) avoiding classes that sit below price, which is K1/K2, and (b) avoiding correlated duplication that Kalshi prices against the ticket (K5). Example: a 100x rung built from 44 PROT legs at about 92¢ that hit 3.5 pp under price wins with 0.961^44 = **17%** of its fair probability. The same rung built from calibrated legs (NO ceilings at 85–96¢, boosters at 90¢+) keeps about 100% of it.

### 6.2 Dabble 16-leg slips (Blaine places these himself)

| ID | Rule | Evidence |
|---|---|---|
| D1 | Exactly **16** legs. Any replacement keeps the count at 16 | Standing order |
| D2 | Use Dabble no-vig `q` (or the sharp no-vig) as the leg probability, never the model. Hard floor **q ≥ 0.85**, target slip mean **≥ 0.92** | N8 calibration; CLA-088: model weight negative 18 of 18 times |
| D3 | ≤ 1 leg per player, ≤ 3 legs per event | §5.1 same-player coupling; current median max per event = 3 |
| D4 | NHL slates: finalize after the goalie/injury window (about 2:30 PM PT) | Standing order |
| D5 | Do not drop legs for `NO_MODEL_P`: unmodeled legs were the best legs (76.1% vs 63.5%) | CLA-088 |
| D6 | Core-6 sports only, no NCAAB on slips that mirror live Kalshi rules | Standing order |

**P(16/16) and P(≥15/16) for independent legs:**

| Mean q | 0.60 | 0.70 | 0.80 | 0.85 | 0.90 | 0.92 | 0.94 | 0.96 | 0.97 |
|---|---|---|---|---|---|---|---|---|---|
| P(16/16) % | 0.03 | 0.33 | 2.8 | 7.4 | 18.5 | 26.3 | 37.2 | 52.0 | 61.4 |
| P(≥15) % | 0.3 | 2.6 | 14.1 | 28.4 | 51.5 | 63.0 | 75.1 | 86.7 | 91.8 |

N8 data. Before Nov 28: 49 slips, mean q 0.783, leg hit 69.0%. From Nov 28: 30 slips, mean q 0.611, leg hit 64.3%. Dabble `q` 90+ legs hit 97.7% (n 43, 32 events). 0 of 33 fully graded slips went 16/16, and 1 went 15/16. At the realized leg rates, P(16/16) is 0.26% and 0.085%, so the record is what the leg prices imply. The slips were not unlucky; they were built from 60–70% legs. **D2 is the single largest accuracy lever on Dabble.**

---

## 7. Worked examples

### 7.1 Historical — Dec 25 ladder wipe (K2 + K6)

`KXNBAREBPROT-26DEC25MIABOS-MIAGANTETOKOUNMPO7-8` YES at 87.5¢ was the **only miss** on D25_50 (8 legs), D25_100 (10), D25_500 (15) and D25_1000 (17). Under K2 it is vetoed (87.5 < 96). Under K6 alone it could have sat on at most 3 of the 4 rungs. With K2, the replacement is a different player's ≥ 96¢ *PROT floor, or the rung goes unfilled under K9. It is not the same player at a lower rebound rung, because REB 7+ was already the tighter rung for him.

### 7.2 Historical — Dec 26 D26W3_90_MAX (K1)

27 legs. The lone miss was `KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-4` YES at 92.5¢, a **non-PROT** YES prop. K1 vetoes it. The compliant substitute is the `*PROT` version of the same floor if it trades at ≥ 96¢. Otherwise it is a different player.

### 7.3 Today's pool (pre-registered, no results; Dec 28 08:26 PT)

Under K0–K8 (K2: *PROT mid ≥ 0.96, width ≤ 5¢, injury recorded, model_p present; K4: booster mid ≥ 0.90, width ≤ 3¢, \|sharp − mid\| ≤ 3 pp, one per game):

**K2-eligible *PROT floors (3 of 148):**

| Player | Market | Mid | Width | model_p | Game |
|---|---|---|---|---|---|
| Nikola Jokić | AST 3.5+ PROT | 0.970 | 4¢ | 0.940 | MIN–DEN |
| RJ Barrett | REB 1.5+ PROT | 0.965 | 3¢ | 0.981 | NOP–TOR |
| Miles Bridges | REB 1.5+ PROT | 0.965 | 3¢ | 0.981 | GSW–PHX |

Jaden McDaniels REB 1.5+ (0.965) sits exactly at the 5¢ width cap. He is in the same game as Jokić, so K7 still allows him on a 12+ leg ticket. 44 NBA *PROT legs are at 85–90¢ and 38 at 90–96¢. All 82 are K2 vetoes.

**K4-eligible boosters on the Dec 28 slate (12, one per game):** CLE–BOS `CLE17` spread NO 0.975 (sharp 0.983) · GSW–PHX `GSW17` NO 0.975 (0.981) · MIN–DEN `MIN21` NO 0.97 (0.983) · NOP–TOR `NOP22` NO 0.965 (0.981) · NYG–DET `NYG4` team-total YES 0.975 (0.967) · DUKE–ARIZ `ARIZ10` team-total YES 0.985 (0.971) · ARMY–VT `VT38` team-total NO 0.955 (0.950) · NHL team-total NO, **G6 pending goalies**: LA–VAN `VAN6` 0.96, TB–CAR `TB6` 0.95, EDM–WSH `EDM6` 0.935, NSH–FLA `NSH6` 0.935, VGK–MIN `VGK6` 0.93. ECU–SCAR and HOU–ORE are Dec 29 and fail K0 for a Dec 28 ticket.

**Feasibility.** 3 + 12 = 15 legs. Fair product 0.547, so the **fair multiplier is 1.83x**. Without the 5 NHL legs it is about 1.5x. Even with every compliant leg, no 50x+ rung can be built from today's pool. The pool has no NO-ceiling legs, and 82 *PROT legs are below 96¢. Under K9 the correct output is: **"50x–1000x rungs: not fillable under v1; nothing built."** If Blaine wants a ladder anyway, the decision is his. The cost of filling 100x with 85–95¢ *PROT legs is quantified in §6.1: about 17% of fair win probability. This report recommends no relaxation.

**A compliant small ticket** (K0–K8, before NHL goalie confirmation), 7 legs, one game cap respected: Jokić AST 3.5+ PROT · Barrett REB 1.5+ PROT · Bridges REB 1.5+ PROT · CLE17 NO · NYG4 YES · ARIZ10 YES · VT38 NO. Price product 0.970 × 0.965 × 0.965 × 0.975 × 0.975 × 0.985 × 0.955 ≈ 0.81, about 1.24x fair. This is a shadow construction only. No order, RFQ or dry-run was sent.

### 7.4 Dabble (synthetic)

A slip of 16 legs averaging q 0.93, one per player and at most 3 per event, gives P(16/16) = 0.93^16 ≈ 31%. Replace four of them with 0.65 legs, which is typical of the post-Nov 28 slips: P(16/16) becomes 0.93^12 × 0.65^4 ≈ 0.419 × 0.179 ≈ 7.5%, about a quarter of the original. D2 is designed to stop exactly that. The four 0.65 legs fail D2's 0.85 floor and must be swapped for other players at q ≥ 0.85 so the slip stays at 16.

---

## 8. Shadow output schema (`cla727.leg_rules.v1`)

Per leg (one row per pool leg per build):
```
{"ruleset":"cla727.leg_rules.v1","kind":"leg","build_ts":str,"slate":str,
 "ticker":str,"side":"yes"|"no","leg_type":str,"sport":str,"player":str|null,"game_key":str,
 "mid":float|null,"width":float|null,"sharp_p":float|null,"model_p":float|null,"injury_status":str|null,
 "vetoes":[str],            # K0..K10 codes, e.g. "K2_prot_mid_below_96"
 "tags":[str],              # e.g. "G6_wait_for_goalies"
 "eligible":bool,"p_used":float,   # p_used == mid always
 "evidence_class_blind":bool,"gate_coverage":float}   # from CLA-697 v1.1
```
Per ticket/rung:
```
{"ruleset":"cla727.leg_rules.v1","kind":"ticket","ladder_id":str,"rung":"50|100|250|500|1000","n_target":int,
 "n_legs":int,"filled":bool,"unfilled_reason":str|null,     # K9
 "fair_multiplier":float,"p_all_hit_at_mid":float,"max_game_share":float,
 "players_unique":bool,"boosters_per_game_max":int,"contract_rung_counts_max":int,
 "protected_picks":true,"legs":[ticker|side],"switch_player_events":[{"from":str,"reason":str}]}
```
Per Dabble slip (audit of Blaine's slip):
```
{"ruleset":"cla727.leg_rules.v1","kind":"dabble","n_legs":16,"is_16":bool,"min_q":float,"mean_q":float,
 "p16_at_q":float,"vetoes":["D1_not_16"|"D2_leg_below_85"|"D3_player_twice"|"D3_event_over_3"],"target_mean_met":bool}
```
Post-mortem join key: `(ticker, side, slate)`. A miss is then classed as *vetoed but placed anyway*, *passed with gate run*, or *passed with gate blind*.

Prototype: `CLA-727_scripts/cla727_leg_rules_v1.py` (stdlib, unexecuted, no network or order path). It provides `leg_vetoes`, `assemble_ticket` (greedy by mid with K4–K7 and the switch-player rule), `shadow_rows` and `dabble_check`, plus synthetic asserts in `__main__`. Core pseudocode:

```
eligible = [l for l in pool if not leg_vetoes(l)]             # K0-K4, K8, K10
used = Counter()                                               # contract -> rungs used (K6)
for rung in ladder (smallest first):
    t = []
    for l in sorted(eligible, by mid desc):
        if player(l) in t.players or player(l) in blocked: continue     # K5
        if used[l] >= 3: blocked.add(player(l)); continue               # K6 -> switch player
        if booster(l) and t.boosters_in(game(l)) >= 1: continue         # K4
        if t.game_count(game(l)) + 1 > max(2, 0.25 * n_target): continue  # K7
        t.add(l)
        if len(t) == n_target: break
    emit(rung, t, filled = len(t) == n_target)                 # K9: unfilled -> do not build
    used.update(t)
```

---

## 9. Promotion criteria

- **K1, K2, K8** are already standing orders or existing rules. This pass adds a third confirmation, and nothing needs promoting.
- **K3–K7, K9, K10 and D2–D3 as shadow rules.** Run on every prewarm build for at least 5 slates. Pass if (a) no leg probability changes; (b) 100% of rows carry the schema in §8; (c) the forward K5/K6 counterfactual on the sealed Dec 27+ data does not lower expected wins by more than 0.5 per 100 tickets; (d) K9 unfilled-rung reports match what was actually buildable. Then Blaine decides.
- **Any rule as a probability adjustment** (stacked-player discount, reuse discount, booster uplift). None qualifies. The bar is: paper test on single contracts; at least 300 forward legs on 40 games per arm after the holdout opens; game-clustered walk-forward ΔBrier > 0 at z ≥ 3.0; Holm across this ledger and CLA-650/697 (401 tests together); same sign in both folds; Blaine's sign-off.
- **Forward checks pre-registered for the Dec 27+ sequence (Backtest 05 first):**
  1. *PROT ≥ 96¢ legs hit ≥ 95%.
  2. *PROT 85–96¢ legs run below price.
  3. Same-player YES+YES residual correlation > 0.2.
  4. Tail-total NO at 90¢+ is not below price by more than 2 pp.

---

## 10. Impact on winning each parlay leg

| Lane | Finding | Rule |
|---|---|---|
| Protected star floors | Below 96¢: −1 to −4 pp. 96¢+: 116/116 | K2 (≥ 96¢), K5 (one per player) |
| Right-tail breakouts | Not tested here; this pass has no breakout features. A breakout YES must still be *PROT at ≥ 96¢ | K1/K2 |
| NO ceilings | Calibrated at 85–96¢ in both folds. Same-player YES + NO is anti-correlated | K3, K5, ceiling switch-player rule |
| Independent tail-total / spread boosters | Tail NO 90–96 +5.0 (test). Alt NO < 90 unstable. Independent of props | K4: ≥ 90¢, sharp agreement, one per game |
| Dabble 16 | Slips averaged q 0.61, P(16/16) ≈ 0.1%. q is calibrated | D2: floor 0.85, mean ≥ 0.92 |
| Combo multiplier efficiency | Only K1/K2 add expected wins. High rungs need many legs. Correlated duplicates are priced against the ticket | K5, K9 (do not relax to fill) |
| Pre-bet / post-mortem audit | 71% of ticket-slot misses came from reused contracts. One leg wiped four rungs | K6 plus the §8 schema and join key |

---

## 11. Multiple-testing ledger and limitations

Ledger (`CLA-727_scripts/multiple_testing_ledger.jsonl`): N1 27 · N2 12 · N3 20 · N4 16 · N5 23 · N6 20 · N7 8 · N8 11 = **137 tests**. Holm at α 0.05 needs |z| ≥ 3.56. Three cells reach it:
- same-player Y+Y correlation (z 5.1);
- same-player Y+C correlation (z −3.56, exactly at the bar);
- PROT-only same-player stacking at placement level (z −4.6, copy-inflated; unique contracts z −1.2).

The first two are structural, from nested rungs and hedges, and they support independence rules, not probability offsets. **0 probability or selection promotions.** Cumulative with CLA-650/697: 401 tests.

Limitations:
- **Player key.** The player is parsed from the ticker's third segment with trailing digits stripped, and the team is its first three characters. Rare collisions (two players with the same code) would blur "same player" toward "same team".
- **Nested rungs.** The same-player Y+Y correlation mixes nested rungs of one stat with different stats. It is not split here.
- **Counterfactual.** It assumes a replacement leg at the same price hits at p2, which is reasonable where N1 shows calibration. It ignores RFQ repricing, so expected wins are counts, not dollars. Dollar stakes are not modeled, because stakes varied by wave.
- **Dabble.** The table predates Dec 11 for most leg rows (CLA-088). No December Dabble slips after the CLA-088 regrade were added in this pass.
- **Pool.** The pool's `best_p` is used as `sharp_p`. Bookmaker `last_update` is not in the pool, so FOUND_FRESH is not checked in §7.3.
- **Execution.** No Python ran. Every figure is reproducible from the jq programs described in `CLA-727_scripts/README.md`.
