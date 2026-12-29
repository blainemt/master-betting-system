# CLA-400: Leg-selection rules, follow-through on CLA-369 (gap context)

Claude Architect, Worker 2. Written 2026-12-27, 9:12–9:40 PM PT. This is research and specification only. I placed no bets, sent no RFQs, opened no SQLite database, edited no production code, and did not commit or push. I read no result for any game on Dec 27 or later. Under the 12:36 PM PT hold, nothing here goes live until Blaine has seen it and said yes.

Programs Q1–Q9, with check values, are in `research/claude_architect/reports/CLA-400_scripts/README.md`. Python was refused in this runner, so every number comes from inline jq. The reference code in section 10 has not been executed.

## Executive summary

CLA-369 turned the "Gap context" items into rules R1–R6, V1–V6, I1–I4, E1–E2, B1, T1–T4, D1–D4 and K1. This brief re-tests those rules four ways: it clusters standard errors by game instead of by date, keeps Dec 26 as a true holdout, **executes the ticket builder** on 33 past slate × sport pools, and checks the independence and RFQ assumptions behind it.

1. **Mid admission (R1, R2) holds.** With game-clustered SEs, every mid band in every window is within 1.6 pp of its hit rate (|z| ≤ 1.26). That includes the Dec 26 holdout: 85–90c +0.5, 90–95c +1.6, 95c+ −0.1. The ask's 95c+ band over-states by 1.2 pp in train (z −2.66) and 1.7 pp in test (z −2.52). Keep both rules unchanged.
2. **The 3–5c width rule is about price, not calibration.** Against the mid, 3–5c legs ran +0.8 pp in train, −1.8 in test and +3.2 in the holdout, so the sign flips (CLA-393 found the same). Against the ask they ran −3.5 pp in test (z −3.14) because the mid sits half a spread under the ask. Since p_leg is already the mid, the width cost is paid in the leg's drag. **Rule change:** keep the 6c+ veto. Drop "3–5c is CORE only, never ANCHOR" as a calibration rule; the builder's order already charges for width.
3. **The Protected-YES-below-96c veto (V3) survives game clustering.** At 90–95c the shortfall is 7.4 pp against the ask (z −3.20, 286 legs, 42 games, but only 5 dates). It sits in PTS (−8.3), AST (−7.1) and PRA (−8.0). REB is −3.3 and 3PT is +0.9 (80 legs). At 96c+ the legs went 92 of 92. The exact 95% lower bound is 96.8% against a mean ask of 97.5%, and at the ask 92 of 92 has a 9.7% chance. **So 96c+ `*PROT` legs are fair, not free:** give them the mid like any other leg.
4. **CLA-369's ticket builder (T3, "anchors first") costs win probability and capacity. Replace it with kappa order.** On the same NBA player-NO pools:
   - Anchors-first built a 100x ticket on **2 of 18** slates, using 74 legs including 7–15 at 98c+. Its P(win) at the mid was **0.38%**.
   - Ascending drag order (kappa order) built on **8 of 18**, using 34 legs with none at 98c+. Its P(win) was **0.56%**, 1.5 times higher at the same 140x fair multiple.
   - The mechanism: 95c+ anchors use up the six-per-game slots while adding almost no multiple.
   - Rule-built tickets were calibrated. Across the fifteen 100x tickets (one per slate, NBA and NHL), realized misses minus expected misses averaged **−0.004 per ticket** (SE about 0.53).
5. **Do not tighten same-player or same-team caps for accuracy.** Two NO legs on one NBA player (different stats) miss together 1.96 times as often as independence predicts (SE 0.27, 4,840 pairs, 117 games). Two NHL same-team player-points NO legs miss together 2.58 times as often (SE 0.66).
   - On an all-or-nothing ticket that clustering **raises** P(both hit): +1.26 pp per NBA same-player pair against the product of mids, of which +0.70 pp comes from the clustering itself.
   - The caps that cut these pairs (one per player; one per NHL team) made 250x unreachable on NBA and **every** NHL rung unreachable.
   - Keep CLA-369's I3 (at most 2 NO legs per player, 1 YES per player). Handle concentration through the wave-exposure rule, not by cutting legs from a ticket.
6. **The RFQ rung map (T1) is about right for single-sport tickets; widen the 1,000x target.** Among fills that posted within ±25% of each rung, the median fair multiples were 141 for 100x, 349 for 250x, 1,067 for 500x and 3,682 for 1,000x (interquartile range 1,580–6,325). New map: **140 / 400 / 1,050 / 3,700.**
   - Protected tickets posted 0.48 of fair against 0.66 for unprotected ones, but 45 of the 50 Protected fills were multi-sport. Within two-sport tickets Protected still priced lower: 0.72 against 0.90 below 400x fair, and 0.26 against 0.51 at 1,000x+. Single-sport Protected pricing is untested (5 fills). It is registered as forward test F9.
7. **"No ticket above 25x fair won" carries no evidence.** At the ask those 200 fills expected 1.25 wins, and zero wins has a 29% chance. CLA-369 cited it as support; drop it.
8. **CLA-369's two exposure rules disagree.** E1 allows 3 tickets per leg on a $20.00 wave; E2 allows 2. They merge into one rule (section 7.4).
9. **CLA-369's reference port has four defects.** The NCAAB no-quote path can never admit a leg. High-priced tail-total NO legs skip the booster cap. Its drag ratio is the half-spread only. Its exposure rule is missing. Section 10 gives a corrected sketch.
10. **Dabble.** The top 16 by no-vig hit 216 against 211.4 expected on 19 slates (z about 0.6). No leg in those 16s had a no-vig of 0.955 or more, so CLA-393's credit cap never bound. The late slates ran 9.3 hits above no-vig over 8 slips (z about 1.7): a note, not a correction.

**Bottom line in dollars.** Take a posted 250x NBA ticket at $2.50, legs calibrated at the mid. Kappa order (mean drag r̄ about 0.04) returns about **$1.23** in expectation. Anchors-first (r̄ about 0.12) returns about **$0.76**. Ten 90–95c `*PROT` YES legs (r̄ about 1.0 on their share) bring it to about $0.57. These rules raise win probability per rung. They do not make the ticket profitable: every rung is still below $2.50 back per $2.50 staked.

---

## 1. What was carried forward from CLA-369 and what was re-tested

| CLA-369 item | Claim | Re-test here | Verdict |
|---|---|---|---|
| R1/R2 mid admission | Mid bands calibrated | Q1, game-clustered, Dec 26 held out | **Holds** |
| V2 width 3–5c | 3–5c hit 2.9 pp under the ask, 1.2 pp under the mid | Q1 by window against the mid and the ask | **Price effect only.** The 6c+ veto stays |
| V3 `*PROT` YES < 96c | −7.2 pp, SE 0.6 (date-clustered, 3 dates) | Q2, game-clustered, by stat | **Holds** (z −3.20). The shortfall is in PTS/AST/PRA |
| 96c+ `*PROT` "85 of 85" | Better than the ask | Q2 and an exact bound | **Fair, not proven better** (92 of 92, lower bound 96.8%) |
| T3 anchors-first greedy | Implicitly optimal | Q4, the builder executed on 33 pools | **Rejected.** Kappa order is 1.5x better P(win) and builds 4x as often on NBA |
| I3 ≤ 2 NO per player | Slate risk | Q5 pair test | **Keep.** Clustering helps all-or-nothing tickets |
| I4 / NHL team caps (CLA-385) | Joint misses | Q6 pair test and Q7 capacity | **Not a reason to cap for accuracy.** It kills NHL capacity |
| T1 rung map 140/400/1,000/3,000 | Posted/fair medians | Q3 window medians, log fit, Protected split | **Keep, with 1,000x → 3,700** |
| "No ticket > 25x won" | Support for small tickets | Q3 expected wins | **No evidence** (P = 0.29) |
| E1 vs E2 | Exposure | Arithmetic | **Inconsistent.** Merged |
| F4 forward test | Rule-built μ within ±0.4 | Q7 in-sample pre-check, Dec 3–26 | Point estimate −0.004 per ticket; SE too wide to pass |
| D1–D4 Dabble | No-vig ranking | Q8 | Holds; the credit cap is inert here |

## 2. Leg probability: game-clustered recheck (Q1)

Source: `CLA-274_scripts/panel_trk26.jsonl`, the last pre-game quote with ask ≤ 99c. Windows: train Dec 3–16, test Dec 17–25, holdout Dec 26. CLA-369's "test" included Dec 26, so the counts below differ from its counts.

### 2.1 Admission by anchor band

| Anchor | Window | Band | Legs | Games | Hit % | Stated % | Gap pp (SE) | z | Brier |
|---|---|---|---|---|---|---|---|---|---|
| ask | train | 85–90 | 3,245 | 610 | 86.5 | 87.1 | −0.6 (0.6) | −0.99 | 0.11673 |
| ask | train | 90–95 | 3,739 | 608 | 91.1 | 92.0 | −0.9 (0.5) | −1.90 | 0.08111 |
| ask | train | 95+ | 2,874 | 563 | 95.8 | 97.0 | **−1.2** (0.4) | **−2.66** | 0.03990 |
| ask | test | 85–90 | 1,439 | 231 | 85.7 | 87.1 | −1.4 (1.0) | −1.46 | 0.12230 |
| ask | test | 90–95 | 1,681 | 230 | 91.7 | 92.0 | −0.3 (0.9) | −0.36 | 0.07557 |
| ask | test | 95+ | 1,273 | 228 | 95.2 | 97.0 | **−1.7** (0.7) | **−2.52** | 0.04544 |
| ask | holdout | 85–90 | 223 | 19 | 83.9 | 87.0 | −3.1 (1.5) | −2.05 | 0.13532 |
| ask | holdout | 90–95 | 286 | 19 | 93.0 | 92.0 | +1.1 (1.1) | 0.94 | 0.06521 |
| ask | holdout | 95+ | 132 | 18 | 96.2 | 96.4 | −0.2 (1.9) | −0.10 | 0.03659 |
| mid | train | 85–90 | 3,495 | 605 | 88.0 | 87.4 | +0.7 (0.6) | 1.12 | 0.10529 |
| mid | train | 90–95 | 3,632 | 604 | 91.9 | 92.2 | −0.3 (0.5) | −0.54 | 0.07449 |
| mid | train | 95+ | 2,016 | 518 | 96.9 | 96.5 | +0.4 (0.5) | 0.87 | 0.03025 |
| mid | test | 85–90 | 1,477 | 230 | 87.3 | 87.4 | −0.2 (1.0) | −0.17 | 0.11080 |
| mid | test | 90–95 | 1,633 | 225 | 92.2 | 92.2 | 0.0 (0.7) | 0.02 | 0.07191 |
| mid | test | 95+ | 933 | 224 | 97.0 | 96.6 | +0.4 (0.6) | 0.66 | 0.02910 |
| mid | holdout | 85–90 | 257 | 19 | 87.9 | 87.4 | +0.5 (1.3) | 0.40 | 0.10529 |
| mid | holdout | 90–95 | 259 | 19 | 93.8 | 92.3 | +1.6 (1.2) | 1.26 | 0.05795 |
| mid | holdout | 95+ | 75 | 15 | 96.0 | 96.1 | −0.1 (1.9) | −0.03 | 0.03880 |

**Reading.** Clustering by game gives SEs close to CLA-369's date-clustered ones, so its conclusions stand. The mid is calibrated in all nine cells. In the holdout the mid's Brier is lower than the ask's in the 85–90c and 90–95c bands; the 95c+ cells hold different leg sets and cannot be compared. **R1 and R2 stand unchanged.**

### 2.2 Quote width at ask 85c+

| Width | Window | Legs | Games | Hit % | Gap vs mid (SE), z | Gap vs ask (SE), z | Brier (mid) |
|---|---|---|---|---|---|---|---|
| ≤2c | train | 6,570 | 601 | 90.4 | −0.1 (0.4), −0.36 | −0.9 (0.4), −2.28 | 0.08539 |
| ≤2c | test | 3,436 | 245 | 91.3 | +0.3 (0.6), 0.53 | −0.4 (0.6), −0.69 | 0.07757 |
| ≤2c | holdout | 503 | 19 | 89.9 | −0.2 (1.4), −0.16 | −0.9 (1.4), −0.69 | 0.08850 |
| 3–5c | train | 3,288 | 565 | 92.2 | +0.8 (0.6), 1.35 | −0.9 (0.6), −1.44 | 0.07149 |
| 3–5c | test | 957 | 176 | 88.7 | −1.8 (1.1), −1.61 | **−3.5 (1.1), −3.14** | 0.09766 |
| 3–5c | holdout | 126 | 17 | 93.7 | +3.2 (2.0), 1.60 | +1.5 (2.0), 0.74 | 0.05909 |
| 6c+ | holdout | 12 | 4 | 83.3 | −5.1 (17.1) | −11.4 (16.6) | 0.15260 |

**Reading.** Against the mid, the 3–5c gap goes +0.8, −1.8, +3.2. It is not a stable shortfall. Against the ask it is negative in two of three windows because the mid is 1.5–2.5c under the ask. The rule therefore belongs in pricing, which kappa order already handles (section 5.1). The 6c+ veto stays on CLA-393's evidence (−20.3 pp against the ask, game-clustered z −3.89, 399 legs). Last pre-game quotes rarely reach 6c, but build-time quotes do (CLA-208: 16–18% of 90c+ legs at 8c+ six hours out).

## 3. Protected YES floors (`*PROT`): game-clustered recheck (Q2)

Source: `CLA-359_scripts/placed_legs_d26.jsonl`, December placed `*PROT` YES legs with an ask. The gap is against the placed ask, because placed legs carry no bid.

### 3.1 By ask band

| Band | Legs | Games | Dates | Hit % | Ask % | Gap pp (SE) | z |
|---|---|---|---|---|---|---|---|
| < 85c | 192 | 35 | 6 | 71.4 | 80.5 | −9.2 (4.2) | −2.20 |
| 85–89c | 206 | 37 | 5 | 84.0 | 87.0 | −3.0 (2.3) | −1.35 |
| 90–95c | 286 | 42 | 5 | 85.0 | 92.3 | **−7.4 (2.3)** | **−3.20** |
| 96c+ | 92 | 31 | 4 | 100.0 | 97.5 | +2.5 | n/a (no misses) |
| 90–95c, Dec 1–21 only | 104 | 11 | 1 | 84.6 | 92.3 | −7.7 (4.6) | −1.68 |
| 90–95c, Dec 22–26 only | 182 | 31 | 4 | 85.2 | 92.3 | −7.2 (2.5) | −2.88 |

CLA-369 reported an SE of 0.6 pp for Dec 22–26 from 4 date clusters. With 31 game clusters it is 2.5 pp. The point estimate does not change, but the z drops from about −12 to −2.9.

### 3.2 By stat (85–95c pooled)

| Sport / stat | Legs | Games | Hit % | Ask % | Gap pp (SE) | z |
|---|---|---|---|---|---|---|
| NBA PTS | 106 | 32 | 81.1 | 89.4 | −8.3 (4.0) | −2.10 |
| NBA AST | 72 | 28 | 83.3 | 90.5 | −7.1 (4.5) | −1.57 |
| NBA PRA | 25 | 15 | 80.0 | 88.0 | −8.0 (8.1) | −0.99 |
| NBA REB | 167 | 36 | 87.4 | 90.8 | −3.3 (2.1) | −1.59 |
| NBA 3PT | 80 | 31 | 91.3 | 90.4 | **+0.9** (3.4) | 0.26 |
| NFL (all stats) | 42 | ≤ 6 per stat | 69.0 | 89.4 | about −20 | thin |

### 3.3 The 96c+ band

92 of 92 hit (NBA REB 46, AST 25, other 21) on 4 dates, at a mean ask of 97.5%. The exact one-sided 95% lower bound on the hit rate is 0.05^(1/92) = **96.8%**, and P(92 of 92 | p = 0.975) = 0.097. So the data do not show these legs beating the ask. They show the legs are not short of it the way the 90–95c band is.

**Rule (V3, unchanged in substance):** a YES player prop is admitted only on a `*PROT` series at an ask of 96c or more, width 3c or less, priced at the mid like any other leg. If no such rung exists, switch players. Never take a tighter rung and never an unprotected YES.

**Shadow lead (not a rule):** 3PT `*PROT` at 85–95c ran at the ask (+0.9 pp, 80 legs, 31 games). It is registered as forward test F10. If it holds at t ≥ 3.0, a 3PT-only exception to V3 could be proposed. Until Blaine approves one, V3 applies to every stat.

## 4. RFQ: rung-to-fair map and what the win record says (Q3)

Source: `CLA-181_scripts/fills_sp.jsonl`, 223 fills on 17 dates from Dec 1 to Dec 26. Fair F is 1 / product of asks; posted is 1 / fill price.

### 4.1 Fair multiple needed for each posted rung

| Posted rung | Fills posting within ±25% | Dates | Fair q25 | **Fair median** | Fair q75 | Log fit (all, F ≥ 25) | Log fit, unprotected | Log fit, Protected | CLA-369 T1 | **CLA-400 T1** |
|---|---|---|---|---|---|---|---|---|---|---|
| 100x | 39 | 15 | 106 | **141** | 188 | 137 | 140 | 124 | 140 | **140** |
| 250x | 21 | 12 | 307 | **349** | 533 | 553 | 495 | 651 | 400 | **400** |
| 500x | 35 | 14 | 767 | **1,067** | 1,799 | 1,592 | 1,287 | 2,283 | 1,000 | **1,050** |
| 1,000x | 19 | 11 | 1,580 | **3,682** | 6,325 | 4,579 | 3,345 | 8,003 | 3,000 | **3,700**, flag `RUNG_PRICE_UNSTABLE` |

The log fit is ln(posted) = 1.378 + 0.656 ln(F), with residual SD 0.50 in logs (200 fills). That residual is large: a ticket built to the fair median of its rung posts within a factor of 1.65 of the rung about two times in three.

### 4.2 Protected Picks and sports count (posted / fair medians)

| Tickets | Fair 25–400x | 400–1,000x | 1,000x+ |
|---|---|---|---|
| Unprotected, 1 sport | 0.96 (16) | 0.71 (11) | 0.58 (6) |
| Unprotected, 2 sports | 0.90 (36) | 0.62 (13) | 0.51 (12) |
| Unprotected, 3 sports | 0.60 (31) | 0.36 (5) | 0.17 (14) |
| Protected, 1 sport | 0.91 (2) | 0.77 (1) | 0.59 (2) |
| Protected, 2 sports | 0.72 (15) | 0.57 (3) | **0.26** (15) |
| Protected, 3–4 sports | 0.85 (3) | 0.46 (1) | 0.07–0.27 (8) |

(Fill counts in parentheses.)

- The pooled Protected discount (0.48 against 0.66) mostly reflects that 45 of 50 Protected fills were multi-sport. With 2 sports held fixed, Protected tickets still priced 20% lower below 400x fair and about 50% lower at 1,000x+.
- The single-sport Protected cells hold 5 fills. The T1 map above is fitted to single-sport behaviour. It assumes that the Protected discount on one-sport tickets is small; that assumption is **untested** and registered as F9.
- The sport-count effect is the larger one: three-sport tickets at 1,000x+ posted 0.17 of fair. I1 (one sport per ticket) stays.

### 4.3 The win record carries no evidence

| Fair bucket | Fills | Expected wins at the ask (Σ product of asks) | Wins | P(this few or fewer), Poisson |
|---|---|---|---|---|
| ≥ 25x | 200 | 1.25 | 0 | 0.29 |
| < 25x | 23 | 4.97 | 2 | 0.13 |

The asks over-state leg probability (section 2.1), so the expected counts are upper bounds and the true P-values are larger. CLA-369's "no ticket above 25x won" is what a fair coin of this size produces three times in ten. It is not a reason to prefer small tickets. The reason to prefer them is the posted/fair haircut in 4.1.

### 4.4 Rung table, using the CLA-400 map

P(win) = F^−(1 + r̄), where r̄ is the multiple-weighted mean drag at p_leg = mid. Expected return is posted M × P(win).

| Posted | Fair F* | ln F* (expected misses) | P(win), r̄ = 0 | **r̄ = 0.04 (kappa order)** | r̄ = 0.12 (anchors-first) | r̄ = 1.0 (`*PROT` < 96c) | Back per $2.50, r̄ 0.04 / 0.12 |
|---|---|---|---|---|---|---|---|
| 100x | 140 | 4.94 | 0.714% | **0.586%** | 0.395% | 0.005% | **$1.47** / $0.99 |
| 250x | 400 | 5.99 | 0.250% | **0.197%** | 0.122% | 0.0006% | **$1.23** / $0.76 |
| 500x | 1,050 | 6.96 | 0.095% | **0.072%** | 0.041% | ~0 | **$0.90** / $0.52 |
| 1,000x | 3,700 | 8.22 | 0.027% | **0.020%** | 0.010% | ~0 | **$0.49** / $0.25 |

The 500x and 1,000x rows use the CLA-400 fair targets. For 1,050 and 3,700 the P(win) values are exp(−(1 + r̄) × ln F*).

## 5. Ticket construction: the builder executed (Q4, Q7)

Source: `CLA-268_scripts/stage1_legs_panel.jsonl`. These are graded tracked legs with player, stat, ladder and game keys, Dec 3–26. The tracked pool holds no `*PROT` legs, no unprotected YES legs (barred) and no NCAAB legs (excluded from live tickets). So every replay is built from **player-prop NO ceilings only**: NBA (18 slates, median pool 208 admitted legs over 6 games) and NHL (15 slates, median 60 legs over 6 games).

One ticket is built per slate × sport × rung. Rungs are built independently from the full pool, so a slate's 100x and 250x tickets share most of their legs.

The drag ratio used for ordering is r = ln(m/a) / ln(a). For a quoted leg this is the share of the leg's log-multiple lost to paying the ask over the mid. With w = 1c it is 0.039 at 86c and 0.103 at 95c. **Ascending r is the same thing as ranking by kappa (κ = m / a) weighted by the multiple each leg buys.** It prefers the cheapest tight-quoted legs.

### 5.1 Anchors-first against kappa order, same pools (Q4; 100x and 250x; per-game cap 0.35 of ln F*)

| Sport | Arm | Order | Ask cap | Per game | Per player | 100x built | Legs | μ (mid) | Misses | P(win) at mid | 250x built | Legs | P(win) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | a: CLA-369 T3 | anchors first, then r | 0.99 | 6 | 2 | **2 / 18** | 73.5 | 5.30 | 1.5 | **0.376%** | 1 / 18 | 78 | 0.131% |
| NBA | b | r only | 0.99 | 6 | 2 | **8 / 18** | 34.5 | 4.81 | 4.88 | **0.562%** | 7 / 18 | 42.6 | 0.182% |
| NBA | c | r only | 0.97 | 6 | 2 | 8 / 18 | 34.5 | 4.81 | 4.88 | 0.562% | 7 / 18 | 42.6 | 0.182% |
| NBA | d | r only | 0.97 | 3 | 1 | 4 / 18 | 35.0 | 4.83 | 3.0 | 0.551% | **0 / 18** | — | — |
| NBA | e | r only | 0.97 | 4 | 1 | 5 / 18 | 34.8 | 4.84 | 3.8 | 0.544% | 4 / 18 | 43 | 0.181% |
| NHL | a: CLA-369 T3 | anchors first | 0.99 | 6 | 2 | 7 / 15 | 46.1 | 4.98 | 4.71 | 0.502% | 5 / 15 | 53.4 | 0.165% |
| NHL | b | r only | 0.99 | 6 | 2 | 7 / 15 | 42.6 | 4.94 | 4.86 | 0.517% | 6 / 15 | 53.3 | 0.164% |
| NHL | d | r only | 0.97 | 3 | 1 | **0 / 15** | — | — | — | — | 0 / 15 | — | — |
| NHL | e | r only | 0.97 | 4 | 1 | 3 / 15 | 41.7 | 4.90 | 4.33 | 0.539% | 0 / 15 | — | — |

**What this shows.**

- **Ordering.** On NBA, anchors-first fills a ticket's per-game slots with 95–99c legs that each add 0.01–0.05 log-multiple. The windowed run (5.2) found 7–15 legs at 98c+ in each anchors-first ticket. The ticket then runs out of slots before it reaches ln F*, so 16 of 18 slates could not build a 100x ticket. When it does build, it needs about 74 legs at a mean ask of 0.93–0.94, and P(win) is 1.5 times lower than kappa order's at the same fair multiple. NHL pools hold few 95c+ legs, so the order matters little there.
- **The 97c price cap** (arm c against b) changes nothing: kappa order never reaches 98c+ legs before ln F* is met. Keep it as a lint, consistent with CLA-363's 98c+ veto and CLA-374's waste of about 0.9 at 98c+.
- **Tighter caps** (arms d, e) do not improve calibration; μ and misses match in every arm. They cut capacity: NBA 250x went from 7 slates to 0 (d) or 4 (e), and NHL went to 0.

### 5.2 Windowed replay: anchors-first against kappa order

| Sport | Arm | Rung | Window | Slates | Built | Legs | Mean ask | 98c+ legs | μ | Misses | r̄ | Expected wins | Wins |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | a: CLA-369 | 100x | train | 11 | 1 | 78 | 0.939 | 7 | 5.34 | 0 | 0.122 | 0.0037 | 1 |
| NBA | a: CLA-369 | 100x | test | 6 | 1 | 69 | 0.931 | 15 | 5.26 | 3 | 0.103 | 0.0039 | 0 |
| NBA | a: CLA-369 | 250x | test | 6 | 1 | 78 | 0.926 | 15 | 6.27 | 5 | 0.094 | 0.0013 | 0 |
| NBA | a: CLA-369 | 500x | test | 6 | 1 | 88 | 0.925 | 15 | 7.15 | 5 | 0.090 | 0.0005 | 0 |
| NBA | d: 3 per game, 1 per player | 100x | train | 11 | 2 | 34.5 | 0.864 | 0 | 4.85 | 3 | 0.040 | 0.0108 | 0 |
| NBA | d: 3 per game, 1 per player | 100x | test | 6 | 2 | 35.5 | 0.869 | 0 | 4.82 | 3 | 0.041 | 0.0113 | 0 |

The one anchors-first win (a 78-leg NBA ticket on a training slate with zero misses, where μ = 5.34) has a Poisson chance of 0.0048. It is one ticket and is no evidence for the rule. It may hint at a slate-wide factor in NO ceilings, which section 11 lists as an open question.

### 5.3 Final CLA-400 builder (Q7): kappa order, ask ≤ 0.97, ≤ 6 per game, ≤ 2 NO per player, one rung per ladder

| Sport | Rung | Train built / slates | Test | Holdout | Legs | Mean ask | μ | Misses (mean) | Σ(misses − μ) | P(win) at mid | Same-player pairs per ticket |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | 100x | 4 / 11 | 3 / 6 | 1 / 1 | 34–35 | 0.866 | 4.81 | 4.75 / 4.33 / 7 | −0.22 / −1.46 / +2.21 | 0.56% | 2.7–4 |
| NBA | 250x | 3 / 11 | 3 / 6 | 1 / 1 | 42–44 | 0.867 | 5.86 | 5.0 / 6.0 / 7 | −2.57 / +0.40 / +1.16 | 0.18% | 4.3–7 |
| NBA | 500x | 2 / 11 | 3 / 6 | 0 / 1 | 48–51 | 0.869 | 6.73 | 3.5 / 6.67 | −6.38 / −0.31 | 0.07% | 4–5 |
| NBA | 1,000x | 2 / 11 | 2 / 6 | 0 / 1 | 57–61 | 0.871 | 7.81 | 4.0 / 5.0 | −7.58 / −5.69 | 0.02% | 5–6 |
| NHL | 100x | 5 / 11 | 1 / 3 | 1 / 1 | 42–45 | 0.889 | 4.94 | 5.2 / 1 / 7 | +1.29 / −3.91 / +2.03 | 0.52% | 0 |
| NHL | 250x | 5 / 11 | 0 / 3 | 1 / 1 | 53–55 | 0.893 | 6.02 | 6.0 / 7 | −0.21 / +1.02 | 0.16% | 0 |
| NHL | 500x | 3 / 11 | 0 / 3 | 1 / 1 | 60–63 | 0.893 | 6.91 | 7 / 7 | +0.29 / +0.07 | 0.06% | 0 |
| NHL | 1,000x | 1 / 11 | 0 / 3 | 0 / 1 | 71 | 0.894 | 7.99 | 13 | +5.01 | 0.02% | 0 |

**Pre-check for CLA-369's F4** (in-sample, Dec 3–26; this is not the sealed test). The cleanest independent unit is the 100x ticket, one per slate × sport. Over the 15 such tickets, Σ(misses − μ) = +0.53 (NBA) − 0.59 (NHL) = **−0.06, or −0.004 per ticket**. The SE is about 2.0 / √15 ≈ 0.53, so the test has no power to pass F4's ±0.4 at t ≥ 3. The larger NBA rungs came in under μ (−0.3 to −3.8 per ticket), but they share legs with the 100x tickets on the same 4–5 slates, so that is not independent evidence. Wins: 0, against Σ P(win) of about 0.08 across the fifteen 100x tickets.

**Capacity at the CLA-400 caps, from player NO legs alone:** NBA reaches 100x on 8 of 18 slates, 250x on 7, 500x on 5 and 1,000x on 4. NHL reaches 100x on 7 of 15, 250x on 6, 500x on 4 and 1,000x on 1. Live tickets also have `*PROT` YES 96c+ legs, game-line NO legs and tail-total NO boosters, which add capacity. They are not in this panel.

## 6. Independence: what the pair tests say (Q5, Q6)

Legs are `PROP_CEILING_NO` at mid ≥ 0.85 and width ≤ 5c; for the same-player test, one rung (the highest mid) per player × stat. Expected joint misses use the product of (1 − mid). SEs are clustered by game.

### 6.1 Joint misses against independence

| Pair type | Sport | Pairs | Joint misses observed | Expected | Ratio (SE) | Effect on P(both hit) per pair |
|---|---|---|---|---|---|---|
| Same player, different stats | NBA | 4,840 (117 games) | 69 | 35.3 | **1.96 (0.27)** | **+1.26 pp** (+0.70 from clustering, +0.56 from marginals) |
| Same game, same team | NBA | 4,252 | 17 | 15.5 | 1.10 (0.33) | +0.04 pp |
| Same game, opposite teams | NBA | 4,841 | 13 | 17.6 | 0.74 (0.26) | −0.10 pp |
| Same game, same team | NHL | 2,802 | 63 | 24.4 | **2.58 (0.66)** | **+1.38 pp** |
| Same game, opposite teams | NHL | 3,848 | 27 | 34.1 | 0.79 (0.30) | −0.18 pp |

The single-leg misses in the same-player pairs were 796 against 823.3 expected at the mid, so those legs ran slightly *better* than the mid.

**Why clustered misses help an all-or-nothing ticket.** P(both hit) = 1 − P(miss₁) − P(miss₂) + P(both miss). Raising P(both miss) at fixed marginals raises P(both hit). A ticket loses the same amount whether it misses one leg or two, so a second miss that arrives with the first costs nothing. This confirms CLA-362's "3.8x double misses" (here 1.96x) and CLA-385's NHL "2.3x" (here 2.58x) as facts about the data, but it reverses how they should be used. **They are not reasons to cap legs inside a ticket.** They are reasons to watch wave exposure: when one player busts, every ticket that holds him dies together.

What would cost win probability is *negative* dependence: anti-aligned pairs (CLA-380), here the opposite-team rows. Both opposite-team ratios are below 1 but within about 1 SE of it (0.74 ± 0.26 and 0.79 ± 0.30). No veto is justified yet; it is registered as F11.

**Caveat on Protected Picks.** This argument assumes a ticket pays only when every leg hits. If Protected Picks pays a reduced amount on a ticket with one miss, clustered misses move probability from "one miss" to "two misses" and would cost money. The payout mechanics are not in any input here. Before relying on section 6, Blaine or the placer documentation should confirm what a Protected ticket pays on one miss.

**Worked example (pair arithmetic).** Player X has NO on points 25+ at mid 0.90 and NO on rebounds 12+ at mid 0.92. Under independence P(both hit) = 0.828. With the measured ratio, P(both miss) = 1.96 × 0.10 × 0.08 = 0.0157, so P(both hit) = 1 − 0.10 − 0.08 + 0.0157 = **0.836**, 0.8 pp higher. Cutting the rebounds leg would force a replacement from another player at about 0.866 for the same multiple, with P(win) contribution unchanged at best. So the second leg on X stays, subject to the wave cap.

## 7. CLA-400 rule set (deltas from CLA-369 in bold)

Every threshold is on build-time quotes: the last two-sided pre-game quote at or before ticket build, at most 20 minutes old. Every rule is shadow until Blaine approves it. Scope is the six core sports. NCAAB stays off live Kalshi tickets. Protected Picks is on for every Kalshi ticket, and every YES player prop must be `*PROT`.

### 7.1 Leg probability and admission

- **R1. p_leg = mid** when width ≤ 7c. No two-sided quote means no Kalshi leg (V1). *Unchanged.*
- **R2. Admit** when p_leg ≥ 0.90 and width ≤ 5c, or 0.85 ≤ p_leg < 0.90 and width ≤ 2c (player NO, game-line NO or tail-total NO only). **Tier labels (ANCHOR / CORE / BOOSTER) are for audit only and do not change the order** (7.3).
- R3. `cal_p` is logged as `model_minus_mid` and never ranks, admits or vetoes. *Unchanged; CLA-369 table 3.4.*
- R6. NCAAB is research and Dabble only, at mid ≥ 0.90. *Unchanged.*

### 7.2 Vetoes

- V1. No executable own-side quote: no leg. *Unchanged.*
- **V2. Width ≥ 6c: veto. Remove the 3–5c "never ANCHOR" clause.** Its gap against the mid flips sign across windows (2.2). The mid already charges for the spread.
- **V2b. Ask ≥ 0.98: veto** (CLA-363, CLA-374). It changes nothing in the kappa builder (5.1); it is a lint against hand-built tickets.
- V3. A YES player prop must be `*PROT` at ask ≥ 0.96 and width ≤ 3c. Otherwise switch players; never a tighter rung, never unprotected. **Price these legs at the mid, with no extra credit** (3.3).
- V4. Game-line YES only at mid ≥ 0.95. *Unchanged.*
- V5. In-play or stale (> 20 minutes) quote: veto. *Unchanged.*
- V6. Player NO ceilings with a rung inside the player's recent range: veto (standing order). *Unchanged.*

### 7.3 Ticket construction

- **T1. Fair target F\* = 140 / 400 / 1,050 / 3,700 for posted 100x / 250x / 500x / 1,000x.** The 1,000x rung carries `RUNG_PRICE_UNSTABLE`: its fair interquartile range is 1,580–6,325.
- T2 / I1. One sport per ticket. *Unchanged.*
- **T3. Kappa order.** Sort admitted legs by ascending r = ln(m/a) / ln(a), then descending p_leg, then ticker. Add legs until Σ −ln(ask) ≥ ln F\*, subject to the caps in 7.4.
- **T3a. Anchor budget.** To honour the standing order ("anchor with high-conviction winning-side YES legs and safe `*PROT` YES floors"), up to **4** anchors (`*PROT` YES 96c+ or game-line YES at mid ≥ 0.95) may be placed first, regardless of r. More than 4 is the anchors-first failure in 5.1. Four anchors at 97c and 1c wide add 0.12 log-multiple at r ≈ 0.17, which costs about 2% of P(win) and 4 of the 36 game slots.
- T4. If μ = Σ(1 − p_leg) > 1.15 × ln F\*, flag `DRAG_REBUILD`. *Unchanged.*
- **T5. Capacity.** If the pool cannot reach ln F\* with r̄ ≤ 0.10, emit `RUNG_NOT_REACHABLE_CLEAN` and offer the next lower rung. (CLA-369 used 0.15. Kappa-built tickets ran r̄ of about 0.04, and anchors-first tickets 0.09–0.12.)

### 7.4 Independence and exposure

- I2. One rung per player × stat × side, and one per game total line × side. *Unchanged.*
- I3. At most **2 NO legs per player** (different stats) and **1 YES leg per player**. *Kept; the pair test supports it (6.1).* The YES cap rests on marginal shortfall in stacked YES legs (CLA-282: −3.8 pp), not on dependence.
- **I4. At most 6 legs per game, and no game supplies more than 25% of ln F\*.** The 25% replaces 35%: CLA-372 found game shares over 25% cost fill price, not accuracy. **No per-team cap in NHL.** The one-per-team rule (CLA-385) cuts every NHL rung and, for all-or-nothing tickets, lowers P(win).
- **E. Wave exposure (replaces E1 and E2).** For a wave of tickets with stakes s_i and total S, a leg may appear on at most `min(2, floor(0.40 × S / s_max))` tickets. Examples:
  - 8 tickets at $2.50 (S = $20.00): floor(8.00 / 2.50) = 3, so the cap is 2 tickets.
  - 4 tickets at $2.50 (S = $10.00): floor(4.00 / 2.50) = 1, so no reuse.
  - 6 tickets at $5.00 (S = $30.00): floor(12.00 / 5.00) = 2, so 2 tickets.
- **E-player.** The same cap applies to a **player** (any of his legs) across the wave, because his legs miss together (6.1).
- B1. Boosters: at most 3 per ticket and 1 per game. Tail-total NO at p_leg ≥ 0.90 and width ≤ 3c. NHL boosters only after the goalie check (about 2:30 PM PT). **Apply B1 by class, not by tier**, so a 95c+ tail-total NO cannot skip the cap.

### 7.5 Dabble (16 legs, Blaine places)

- D1. Exactly 16 legs, ranked by two-sided no-vig probability, ties by ticker. At most 1 leg per player and 3 per game. *Unchanged.* The Dabble per-player cap is kept for slip diversity; whether Dabble pays on one miss is not in these inputs.
- D2. With fewer than 16 priced legs, fill from model-only legs at p_model − 0.07 and flag `DABBLE_UNPRICED_FILL`. *Unchanged.*
- D2b. Credit each leg with min(no-vig, 0.955) when estimating the slip (CLA-393). It did not bind on these 19 slates (8).
- D3. NHL slates wait for goalie and injury reports. *Unchanged.*
- D4. `min(model, no-vig)` tie-break: shadow only. *Unchanged.*

### 7.6 Kill rule

- K1. *Unchanged:* per class × sport, a rolling 5-date gap against p_leg with ≥ 500 legs. Demote at gap < −2.0 pp and z < −2.5. **Compute the z with game clustering** (section 2 shows date clustering with 4 dates gives SEs 4x too small).

## 8. Dabble check (Q8)

| Slips (≥ 16 priced legs) | Hits | Expected (no-vig) | Expected (capped at 0.955) | Slips with any leg ≥ 0.955 |
|---|---|---|---|---|
| 19 (all) | 216 | 211.35 | 211.35 | 0 |
| 11 (≤ Dec 5) | 128 | 132.59 | | |
| 8 (after Dec 5) | 88 | 78.75 | | |

Hit distribution: 15 of 16 once, 14 three times, 13 five times, 12 or fewer ten times. No slip hit 16 of 16. With about 16 × 0.66 × 0.34 ≈ 3.6 of variance per slip, the pooled excess (+4.65 hits) has z of about 0.6. The late excess (+9.25 over 8 slips) has z of about 1.7. That is consistent with CLA-369's note that late-slate no-vig under-states legs below 70%. It is one regime on 8 slates, so it is not a correction.

## 9. Worked examples

### 9.1 A posted 250x NBA ticket, $2.50, one slate

Pool: about 208 admitted NBA legs over 6 games (median slate).

| Build | Legs | Mean ask | μ | r̄ | P(win) at mid | Expected back |
|---|---|---|---|---|---|---|
| CLA-400: 2 `*PROT` YES anchors at 97c (T3a), then kappa order: about 40 NO ceilings at 85–90c and 1–2c wide, ≤ 6 per game, ≤ 2 per player | ~42 | 0.867 | 5.86 | ~0.04 | ~0.18–0.20% | 250 × $2.50 × 0.0019 ≈ **$1.19** |
| CLA-369 T3: anchors first | ~78 | 0.926 | 6.27 | ~0.09–0.12 | ~0.12–0.13% | ≈ **$0.79** |
| As CLA-400, with 10 core legs swapped for `*PROT` YES at 90–95c (vetoed by V3) | ~42 | ~0.88 | ~6.6 | ~0.19 overall | ~0.09% | ≈ **$0.57** |

The last row follows CLA-369 example A2: the swapped part carries r of about 1.0 on about 0.8 of ln F\*, so P(win) ≈ e^−0.8 × e^(−0.04 × 5.2) / 400 ≈ 0.091%. It is shown only to price the veto.

### 9.2 The safer rung is capped: switch players

The wave has 8 tickets at $2.50, so E caps each leg and each player at 2 tickets. Player X's `*PROT` points 20+ at 97c is on two tickets already. The builder must not take X's 25+ at 91c (a tighter rung, vetoed by V3), an unprotected X 20+ YES (barred) or X's NO legs (the player is capped under E-player). It takes the next anchor by r: player Y's `*PROT` rebounds 8+ at 96c, 1c wide. If no anchor qualifies, it fills the slot from the kappa queue. It does not lower the anchor standard.

### 9.3 NHL 100x from player NO legs

A 6-game NHL slate with about 60 admitted player-points NO legs at a mean ask of 0.889 needs about 42 legs (ln 140 / −ln 0.889 = 4.94 / 0.118). With ≤ 6 per game the cap allows 36, so a 100x NHL ticket needs boosters or anchors. Three tail-total NO boosters at 90–94c (one per game, after the goalie check) add 0.19–0.32 log-multiple. Two `*PROT` YES anchors at 96c add 0.08. The remainder still needs about 38 player NO legs ((4.94 − 0.32 − 0.08) / 0.118). A 6-game slate cannot supply that under the caps, because the boosters and anchors also use game slots (36 in total). **Build NHL 100x only on slates with at least 7 games, where 6 per game allows 42 or more legs. Otherwise emit `RUNG_NOT_REACHABLE_CLEAN` and offer a smaller ticket.** The replay built NHL 100x on 7 of 15 slates.

### 9.4 Pre-bet audit lines for a CLA-400 ticket

```
order_rule=kappa  n_anchor=2 (<=4)  sports=1  ncaab=0  n_prot_yes_under_96c=0  n_yes_unprot=0
n_veto=0  max_width_c=5  max_ask=0.97  max_per_game=6  max_game_share_lnF=0.19 (<=0.25)
same_player_no_pairs=4  max_tickets_per_leg=2 (cap 2)  max_tickets_per_player=2 (cap 2)
ln_fair=6.01 (target 5.99)  mu=5.86 (<= 1.15*5.99=6.89)  r_bar=0.041 (<=0.10)  rung_flag=none
```

Post-mortem, per settled ticket: misses against μ; each miss tagged by class, width bucket, and whether it shared a player or game with another miss; fill price against the product of asks and against the T1 map; then the K1 and E ledgers are updated.

## 10. Shadow output and reference code

### 10.1 `cla400.leg.v1`: one row per candidate leg per build

CLA-369's `cla369.leg.v1` fields, plus:

| Field | Type | Meaning |
|---|---|---|
| `r_mid` | number | ln(mid / ask) / ln(ask); the T3 sort key |
| `rank` | integer | Position in kappa order (anchors under T3a take 0…3) |
| `anchor_slot` | boolean | Placed under T3a |
| `player_key`, `team_key`, `game_id` | strings | For I3, I4, E-player and the pair ledger |
| `wave_tickets_leg`, `wave_tickets_player` | integers | E counters at build time |
| `veto_codes` | array | V1, V2, V2b, V3, V4, V5, V6 |

### 10.2 `cla400.ticket.v1`

CLA-369's ticket fields, plus `order_rule`, `n_anchor`, `fair_target` (from the new T1), `max_game_share_lnF`, `same_player_no_pairs`, `max_tickets_per_leg`, `max_tickets_per_player`, `protected` (always true for Kalshi), `posted_over_fair` (filled after the fill), and `capacity_flag`.

### 10.3 `cla400.pairs.v1`: daily, after grading

`slate`, `sport`, `pair_type` (`same_player`, `same_team`, `opp_team`), `pairs`, `joint_miss_obs`, `joint_miss_exp`, `single_miss_obs`, `single_miss_exp`. This feeds F11.

### 10.4 Corrected reference port (unexecuted; Python was refused in this runner)

```python
import math

FAIR_TARGET = {100: 140, 250: 400, 500: 1050, 1000: 3700}
ANCHOR_BUDGET = 4

def quote(leg):
    a, b = leg.get("ask"), leg.get("bid")
    if a is None or b is None or b > a or a >= 1.0:
        return None
    return a, b, round((a - b) * 100), (a + b) / 2.0

def vetoes(leg, q):
    v = []
    if q is None:
        return ["V1"]                       # unpriced: no Kalshi leg (the NCAAB fallback is research-only, handled elsewhere)
    a, b, w, m = q
    if w >= 6: v.append("V2")
    if a >= 0.98: v.append("V2b")
    if leg["cls"] == "PROP_YES_UNPROT": v.append("V3")
    if leg["cls"] == "PROT_YES" and (a < 0.96 or w > 3): v.append("V3")
    if leg["cls"] == "GAME_YES" and m < 0.95: v.append("V4")
    if leg.get("in_play") or (leg.get("quote_age_min") is None) or leg["quote_age_min"] > 20: v.append("V5")
    if leg.get("ceiling_inside_range"): v.append("V6")
    return v

def admitted(leg, q):
    a, b, w, m = q
    if m >= 0.90 and w <= 5: return True
    return 0.85 <= m < 0.90 and w <= 2 and leg["cls"] in ("PROP_NO", "GAME_NO", "TAIL_NO")

def is_anchor(leg, q):
    a, b, w, m = q
    return (leg["cls"] == "PROT_YES" and a >= 0.96 and w <= 3) or (leg["cls"] == "GAME_YES" and m >= 0.95 and w <= 2)

def build_ticket(pool, rung, wave, stake, wave_stake, max_stake):
    target = math.log(FAIR_TARGET[rung])
    reuse_cap = min(2, math.floor(0.40 * wave_stake / max_stake))
    cand = []
    for leg in pool:
        q = quote(leg)
        if vetoes(leg, q) or not admitted(leg, q):
            continue
        if wave["leg"].get(leg["ticker"], 0) >= reuse_cap or wave["player"].get(leg.get("player_key"), 0) >= reuse_cap:
            continue
        a, b, w, m = q
        cand.append(dict(leg, ask=a, mid=m, w=w, la=-math.log(a), r=math.log(m / a) / math.log(a), anchor=is_anchor(leg, q)))
    if len({c["sport"] for c in cand}) > 1:
        raise ValueError("I1: filter the pool to one sport before building")
    anchors = sorted([c for c in cand if c["anchor"]], key=lambda c: (c["r"], -c["mid"], c["ticker"]))[:ANCHOR_BUDGET]
    rest = sorted([c for c in cand if c not in anchors], key=lambda c: (c["r"], -c["mid"], c["ticker"]))
    chosen, lnF = [], 0.0
    per_game, game_ln, nests, no_per_player, yes_players, boosters = {}, {}, set(), {}, set(), {}
    for c in anchors + rest:
        if lnF >= target:
            break
        g, pk = c["game_id"], c.get("player_key")
        if per_game.get(g, 0) >= 6 or c["nest_key"] in nests:
            continue
        if game_ln.get(g, 0.0) + c["la"] > 0.25 * target:
            continue
        if pk and c["side"] == "yes" and pk in yes_players:
            continue
        if pk and c["side"] == "no" and no_per_player.get(pk, 0) >= 2:
            continue
        if c["cls"] == "TAIL_NO" and (sum(boosters.values()) >= 3 or boosters.get(g, 0) >= 1):
            continue                          # B1 by class, whatever the tier
        chosen.append(c); lnF += c["la"]
        per_game[g] = per_game.get(g, 0) + 1; game_ln[g] = game_ln.get(g, 0.0) + c["la"]; nests.add(c["nest_key"])
        if pk and c["side"] == "yes": yes_players.add(pk)
        if pk and c["side"] == "no": no_per_player[pk] = no_per_player.get(pk, 0) + 1
        if c["cls"] == "TAIL_NO": boosters[g] = boosters.get(g, 0) + 1
    if lnF < target:
        return None, "RUNG_NOT_REACHABLE_CLEAN"
    r_bar = sum(c["r"] * c["la"] for c in chosen) / lnF
    mu = sum(1 - c["mid"] for c in chosen)
    flags = []
    if rung >= 1000: flags.append("RUNG_PRICE_UNSTABLE")
    if r_bar > 0.10: flags.append("RUNG_NOT_REACHABLE_CLEAN")
    if mu > 1.15 * target: flags.append("DRAG_REBUILD")
    for c in chosen:                          # the caller commits these only if the ticket is placed
        wave["leg"][c["ticker"]] = wave["leg"].get(c["ticker"], 0) + 1
        if c.get("player_key"): wave["player"][c["player_key"]] = wave["player"].get(c["player_key"], 0) + 1
    return dict(legs=chosen, ln_fair=lnF, r_bar=r_bar, mu_misses=mu,
                p_win_mid=math.exp(sum(math.log(c["mid"]) for c in chosen)), flags=flags,
                n_anchor=sum(c["anchor"] for c in chosen)), None
```

Fixes against CLA-369's port:

1. The width of an unpriced leg is no longer computed from `(a or 0) - (b or 0)`. That expression made the NCAAB fallback dead code.
2. B1 is applied by class.
3. Kappa order replaces anchors-first; anchors are capped at 4.
4. Exposure is enforced per leg and per player through the `wave` ledger.
5. A missing quote age counts as stale.
6. A sub-96c `*PROT` YES gets no haircut path: it is vetoed.

Known gaps: there are no unit tests (they could not be run). The `wave` ledger should be committed only after a fill is verified. Class labels must come from the pool's series table.

## 11. Promotion criteria, sealed forward tests and the testing ledger

Standing rule: forward t ≥ 3.0, every tested version counted in the multiple-testing ledger, and one untouched holdout. **This brief adds 12 tested versions:**

- Builder arms a–e (5).
- The windowed anchors-first and 3-per-game arms (2).
- The final builder (1).
- The NHL one-per-team arm (1).
- The RFQ log fit and the Protected split (2).
- The Dabble credit cap (1).

The pair tests are diagnostics, not selection rules, but they are listed in the ledger.

Sealed forward tests are scored on slates from Dec 27 onward, once Blaine allows those results to be opened. None has been looked at.

| Test | Prediction registered here | Pass | Fail |
|---|---|---|---|
| F7 kappa order | On each slate, the kappa-built ticket's P(win) at the mid is ≥ 1.3 times the anchors-first ticket's at the same F\*. Kappa-built tickets have misses − μ within ±0.5 per ticket. 98c+ legs that anchors-first admits hit no better than their mid | ≥ 30 slate × sport pools, ≥ 60 kappa tickets, \|t\| < 2 on misses − μ, and the P(win) ratio ≥ 1.3 on ≥ 75% of pools | Kappa tickets over-run μ by > 0.8 per ticket |
| F8 same-player pairs | NBA same-player NO pairs: joint misses ≥ 1.3 times independence, and joint hits ≥ independence | ≥ 2,000 pairs, ≥ 40 games, t ≥ 3 on the joint-hit lift being ≥ 0 | Joint-hit lift < −0.5 pp |
| F9 Protected single-sport RFQ | Single-sport Protected fills post within 0.8–1.2 of the T1 map | ≥ 30 fills, ≥ 4 dates | Median below 0.7 of the map: then raise F\* by 1/ratio |
| F10 3PT `*PROT` 85–95c | Hits within ±2 pp of the ask | t-test on ≥ 150 legs, ≥ 6 dates | Gap below −4 pp |
| F11 opposite-team pairs | Joint misses within 0.6–1.2 of independence (no anti-alignment) | ≥ 3,000 pairs per sport | Ratio < 0.5 with t ≤ −3: then add an opposite-team veto |
| F4′ (replaces CLA-369 F4) | Rule-built tickets: misses − μ within ±0.4 per ticket | ≥ 60 one-per-slate tickets, ≥ 8 dates | Over-run > 0.8 per ticket |

CLA-369's F1, F2, F3, F5 and F6 stay registered as written. F2 (the width veto) should be read against the **mid**, not the ask: section 2.2 shows the ask gap is mostly the half-spread.

**Promotion order if Blaine approves:**

1. V2 (6c+) and V3: vetoes only remove legs.
2. T3 kappa order with the T3a anchor budget. It changes which legs fill a ticket, not the leg probabilities. In-sample it raised P(win) by 1.5x and NBA capacity by 4x.
3. The new T1 map.
4. The merged exposure rule E.

The no-team-cap NHL rule and the I3 confirmation depend on how Protected Picks pays on a one-miss ticket (section 6). That needs Blaine's confirmation before promotion.

## 12. Limits

- **Placed `*PROT` legs cover 4–6 dates.** Game clustering helps, but the date count is small, and 84% of one band came from one early date (CLA-393).
- **The builder replay uses NO ceilings only.** It holds no `*PROT` anchors, game lines or boosters, so capacity numbers are lower bounds and the T3a anchor cost is computed, not replayed.
- **Replayed rungs share legs within a slate,** so only the 100x ticket per slate × sport is an independent unit (15 tickets). Every ticket-level statistic is weak.
- **The pair tests use one rung per player × stat** and identify teams by a ticker heuristic. Same-player pairs are NBA only (NHL props here are points only).
- **The RFQ map rests on 223 fills.** Single-sport Protected fills number 5. The 1,000x target has a fair interquartile range of about 4x.
- **Tracked legs are NBA, NCAAB and NHL.** NFL, NCAAF and MLB take the rules as written without a panel of their own; MLB has no legs in season.
- **Dabble rests on 19 slates.** Whether Dabble and Protected Kalshi tickets pay anything on one miss is not in these inputs, and section 6 depends on it.
- **Python was refused,** so the port in 10.4 is unexecuted.

## 13. Files

- `research/claude_architect/reports/CLA-400_scripts/README.md`: programs Q1–Q9 with check values and the traps found.
- This report.
- Inputs are listed in the README. No new extracts were written.
