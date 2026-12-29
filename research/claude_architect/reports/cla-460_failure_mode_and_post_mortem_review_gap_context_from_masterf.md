# CLA-460: Failure-mode and post-mortem review of the "Gap context" findings (MASTER_FINDINGS.md and queue.json)

Claude Architect worker 2, December 27, 2026, 10:52–11:25 PM PT. This is a research and specification brief only. I placed no bets, sent no RFQs, changed no production code, restarted no daemons, opened no SQLite database and made no git commits.

The **Dec 27+ holdout stays sealed.** Every graded row used here is from a game dated December 26 or earlier.

All numbers come from inline single-line `jq` over saved JSONL extracts. `python3` needed approval in this runner, so the Python prototype is a port that was **not executed**. Programs, check values and traps are in `CLA-460_scripts/README.md`.

---

## 0. Summary

The topic is the "Gap context" bullet of `research/discovery/2026-12-26_discovery.md`. It lists four open gaps:

1. Real-ask calibration of 90%+ legs, with NCAAB overconfidence.
2. Proxy-to-ask transfer.
3. The RFQ haircut and the leg-count markup.
4. Calibrator drift.

It names two deployable fixes: the NCAAB ask-or-0.94–0.95 cap and the split-sport RFQ rule.

This review asks which settled-ticket failures trace back to those gaps, and which fixes would have raised ticket hit rates.

| # | Finding | Evidence | Verdict |
|---|---|---|---|
| 1 | The gap families explain about a quarter of the excess misses on placed legs. NCAAB, model-over-ask legs and the floor applied to the model account for 53.5 of the 219 misses above the ask (24%). Protected YES under 96c accounts for 129.7 (59%). | 9,481 placed ticket-legs, Dec 3–26: 1,374 missed against 1,155 expected at the ask. | Most failure is not a gap-context failure. |
| 2 | **"NCAAB overconfidence" is selection on a noisy model, not a miscalibrated market.** When legs are *selected by the model*, the model overstates. When the same NCAAB universe is *selected by the ask*, the calibrator is *under*confident. The mid is right on both sides. | Tracker NCAAB legs at 80–98c, model 5c+ over the mid: 1,125 legs hit 85.8% against mid 86.3 and cal 94.5. Model 2c+ under the mid: 3,328 legs hit 90.0% against mid 89.7 and cal 81.9. | Leg probability = mid. The model weight for NCAAB is 0 (walk-forward w = −0.04). |
| 3 | Placed legs whose **raw** model sat at least 2c above the ask hit 81.3% against an 83.3 ask and an 88.5 model (745 unique legs, Dec 3–16). The model overstated by 7.2 pp; the ask overstated by only 2.0 pp. | Pass L, game-clustered z vs ask −0.6 (2–5c band) and −1.0 (5c+ band). | The damage is in *pricing* tickets with the model, not in *picking* these legs. A veto is not justified. |
| 4 | A model-over veto rescues no real tickets. The raw 2c veto "rescues" 24 tickets, but 23 of them are left at 5.2x or less (one at 21x). On Dec 26 the flagged legs out-hit their anchor (95 unique legs, 85.3% vs 83.3). | Passes M and K. | Rejected as a veto. Keep it as a flag that the model edge does not count. |
| 5 | **Floor applied to a proxy.** `D26_80_500X` and `D26_80_1000X` checked the 80c floor against the model, not the ask. 47 placements had asks under 80c. Their 25–26 unique legs hit 73.1% against a 76.5 ask and an 83.6 model. All 14 other floor-tagged tickets enforced the floor on the ask. | Passes E2 and F. | **Pre-bet BLOCK lint (G3).** This is the only gap-context fix that is a pure bug fix. It needs no forward test, but it still needs Blaine's sign-off as a code change. |
| 6 | Ticket-level replay. Dropping NCAAB plus Protected YES under 96c gives 36 "rescues" and raises expected clean tickets at the ask from 5.83 to 28.6, out of 232. Adding a model-over-ask 5c veto adds only 2 more rescues. | Pass B, rules R7 and R8. | The NCAAB part is already live (NCAAB is retired from live tickets). The model-over veto adds nothing. |
| 7 | **RFQ haircut.** A two-parameter fit, ln(P/A) = −0.541 + 0.203·ln(fair multiple), trained on Dec 1–16, cuts the Dec 17–26 mean absolute error from 0.731 to 0.354. Efficiency (fair ÷ posted multiple) is 1.00 under 25x fair, 0.72–0.85 at 25–99x, 0.69–0.78 at 100–399x, and 0.55 then 0.40 at 400x+. | Passes D and J. | It fits. It changes payout, not hit rate. |
| 8 | **Split-sport rule.** Single-sport tickets price 0.29 and 0.24 log points better than the fit in the two halves (SE 0.067 and 0.059). The "3+ sports cost more" effect *flips* once legs per game is controlled: +0.26 in Dec 1–16, then −0.11 in Dec 17–26. Heavy same-game stacking (more than 6 legs per game) costs +0.19 to +1.36. | Pass J2, 223 December fills. | The deployable fix as written (split by sport) is half right. Shadow two terms: a single-sport credit and a same-game stacking penalty. |
| 9 | **Drift.** For tracker legs at 90c+, hit minus mid by week stays within ±0.8 pp for NBA and, apart from one week at −1.8, within ±0.6 for NCAAB. NHL ran −1.6, +2.3, +5.8 and +5.1, but the last two weeks hold only 50 and 100 legs. The NCAAB calibrator sits 0.7–3.2 pp *under* the hit rate every week. | Pass C. | No drift in the mid. Monitor NHL. |
| 10 | Dec 26 forward day (34 placed tickets, 0 clean). Sum of P(clean): 0.581 at the anchor, 0.869 at the model. Misses: 216 against 179.3 at the anchor. Mid-anchor Brier 0.11665, model 0.11586, ask 0.11678 (395 unique legs). | Passes K and N. | The model does not lose to the anchor on Dec 26 placed legs. The loss came from ticket length and Protected YES under 96c, as CLA-453 found. |

**Fixes that would have raised ticket hit rates.** In order of evidence:

- (a) Keep the leg probability on the two-sided mid, falling back to the ask, for every floor, ranking and ticket expectation.
- (b) BLOCK any ticket whose floor check reads the model instead of the ask (G3).
- (c) Keep NCAAB off live tickets. This is already the rule.
- (d) Keep the Protected YES 96c rule (G4). It is outside this topic, but it is 59% of the excess misses.
- (e) Size and target multiples using the RFQ fit, not the product of asks.

Nothing in this brief reaches the t ≥ 3.0 bar for a new live rule.

---

## 1. Scope, data and leakage controls

| Source | Rows | Dates | Used for |
|---|---|---|---|
| `CLA-453_scripts/legs453.jsonl` | 10,953 graded placed ticket-legs; 9,481 with an ask; 4,751 unique legs with an ask; 232 tickets | Dec 3–26 | Placed-leg calibration, rule counterfactuals, miss attribution, Dec 26 shadow |
| `CLA-274_scripts/panel_trk26.jsonl` | 26,977 graded tracker legs (NBA, NCAAB, NHL) | Dec 3–26 | Two-sided universe tests (passed winners), blend weight, drift |
| `CLA-181_scripts/fills_sp.jsonl` | 227 priced combo fills (223 in December) | Oct 28–Dec 26 | RFQ haircut and markup |

- **Sports.** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. The placed panel holds NBA (3,132 unique legs), NHL (778), NCAAB (550), NFL (289) and NCAAF (2). There are no MLB legs in December. No other sport appears.
- **Leakage.**
  - Every split is chronological: Dec 3–16 to train, Dec 17–26 to test.
  - The blend weights and the RFQ coefficients are fitted on the first half only.
  - Ask, bid, mid and model are all placement-time or last-pre-tip values.
- **Three model fields, three caveats.**
  - `p_engine` is ask-capped. It is never 2c above the ask.
  - `cp` (cal_p) equals the ask on 1,549 of 3,799 unique legs, so it is often clipped.
  - `mp` (raw model_p) exists only for Dec 3–16 (2,725 unique legs).
  - Passes A, B and F use `cp // p_engine`, so their "model over ask" counts are a censored lower bound. Pass L uses raw `mp`.
- **Statistics.**
  - Hit-rate gaps are tested with a game-clustered z.
  - Brier scores are on unique legs.
  - Ticket counts are not independent, because legs are reused across tickets (CLA-452 trap). The report uses unique legs for every significance claim.

---

## 2. Failure attribution: how much of the miss excess is gap-context?

Each placed ticket-leg is assigned to the first family it matches (pass F):

| Family | Placements | Missed | Expected at ask | Excess | Share of excess | Unique legs | Unique hit | Unique ask |
|---|---|---|---|---|---|---|---|---|
| F0 floor applied to model (`D26_80_500X/1000X`, ask < 80c) | 47 | 13 | 11.1 | +1.9 | 0.9% | 25 | 72.0 | 76.6 |
| F1 NCAAB | 1,084 | 177 | 147.5 | +29.5 | 13.5% | 550 | 82.7 | 85.3 |
| F2 Protected YES < 96c (reference, not this topic) | 1,877 | 337 | 207.3 | +129.7 | 59.3% | 690 | 81.0 | 87.4 |
| F3 model (cal_p) ≥ ask + 2c | 552 | 141 | 118.9 | +22.1 | 10.1% | 223 | 77.1 | 78.9 |
| F4 standard leg, quote 5c+ wide | 367 | 61 | 35.2 | +25.8 | 11.8% | 257 | 82.9 | 89.5 |
| F5 everything else | 5,554 | 645 | 635.1 | +9.9 | 4.5% | 3,138 | 88.7 | 88.2 |
| **Total** | **9,481** | **1,374** | **1,155** | **+219** | | | | |

Reading:

- The "everything else" bucket (59% of placements) hits at its ask (88.7 vs 88.2). Once the named families are removed, placed legs are fairly priced.
- Gap-context families (F0, F1, F3) carry +53.5 misses, 24% of the excess. NCAAB is the biggest of them, and it is already retired from live tickets.
- F4 (standard wide quotes) is a proxy-to-ask problem in a broad sense: the ask is a poor proxy for the leg probability when the book is wide. CLA-453 already covered it (−5.4 pp at 5–7c, −11.4 pp at 8c+; the mid is right).

---

## 3. Gap 1: real-ask calibration of 90%+ legs and NCAAB "overconfidence"

### 3.1 Placed legs

From passes A and L.

| Cell | Unique legs | Hit | Ask | Model | Hit − ask (z) | Brier ask | Brier model |
|---|---|---|---|---|---|---|---|
| NCAAB, cal_p ≥ 0.90 | 153 | 87.6 | 92.0 | 93.4 | −4.4 (−1.22) | 0.10982 | 0.11500 |
| NCAAB, cal_p ≥ 0.90 and ≥ ask + 5c | 20 | 65.0 | 87.9 | 96.5 | −22.9 (−1.03) | 0.293 | 0.337 |
| Raw mp ≥ ask + 2c, all sports (Dec 3–16) | 745 | 81.3 | 83.3 | 88.5 | −2.0 | | |
| Raw mp ≥ ask + 2c, NCAAB | 167 | 77.8 | 81.8 | 88.6 | −4.0 (−0.85) | 0.16841 | 0.17867 |
| Raw mp ≥ ask + 5c, all sports | 282 | 75.9 | 79.0 | 87.4 | −3.1 (−0.98) | 0.17860 | 0.18953 |
| Raw mp within ±2c of ask | 1,364 | 89.4 | 89.2 | 89.1 | +0.2 (0.28) | 0.09322 | 0.09291 |
| Raw mp ≥ 2c under ask | 606 | 89.4 | 91.2 | 87.1 | −1.8 (−1.40) | 0.09191 | 0.09215 |

The model overstates every placed cell where it disagrees upward, by 4.5 to 11.5 pp. The ask also runs 2–4 pp high in those cells, which is the known ask-over-mid premium, but no cell is significant against the ask.

### 3.2 Universe two-sided test: the passed winners

Tracker legs with two-sided quotes at 80–98c (pass G). Model refers to `cal_p`.

| Sport | (cal − mid) band | Legs | Games | Hit | Mid | Cal | z vs mid |
|---|---|---|---|---|---|---|---|
| NCAAB | model ≥ 2c under mid (**passed by a model gate**) | 3,328 | 653 | 90.0 | 89.7 | 81.9 | +0.36 |
| NCAAB | agree | 2,190 | 578 | 90.2 | 90.7 | 90.8 | −0.56 |
| NCAAB | model 2–5c over | 1,144 | 530 | 89.9 | 89.6 | 92.9 | +0.27 |
| NCAAB | model 5c+ over (**picked by a model gate**) | 1,125 | 450 | 85.8 | 86.3 | 94.5 | −0.41 |
| NBA | model 2–5c over | 189 | 76 | 83.6 | 84.2 | 86.6 | −0.24 |
| NHL | model 2–5c over | 436 | 105 | 87.8 | 84.3 | 87.0 | +1.91 |

At 90c+ asks (pass C), NCAAB legs where the model was 2c+ over hit 93.0% against a cal of 97.4. Legs where it was 2c+ under hit 93.2% against a cal of 86.0.

**Mechanism.** The NCAAB calibrator's disagreement with the mid is noise.

- Selecting on cal_p ≥ 0.90 keeps the legs where the noise is positive. That gives the "NCAAB overconfidence" in FBQ-004/033 and CLA-181 (91.5% hit against a 95.0% claim).
- Selecting on ask ≥ 0.90 averages the noise out. The calibrator then reads as *under*confident: its mean is 91.2 against a 93.4 hit rate.
- The mid is right in all four cells.

This is regression to the mean on a noisy predictor, not a miscalibrated market.

**Two-sided implication.**

- A model-gated selector discards 3,328 NCAAB legs that hit at their mid (the passed winners) and adds 1,125 legs that also hit at their mid.
- The model gate costs nothing in hit rate against the market. Its only harm is believing the model's number.

### 3.3 Walk-forward model weight

In p = mid + w·(cal − mid), w is fitted on Dec 3–16 and scored on Dec 17–26 (pass I). The NBA weight is shown at its fitted value (1.15). In the scoring it is clamped to 1, so the w_train Brier equals the model Brier.

| Sport | Train legs | Test legs | w (train) | w (test only) | Brier mid | Brier model | Brier w_train | Brier ask |
|---|---|---|---|---|---|---|---|---|
| NCAAB | 5,690 | 2,097 | −0.044 | 0.002 | **0.09470** | 0.09989 | 0.09470 | 0.09498 |
| NBA | 4,923 | 3,754 | 1.15 | 0.38 | **0.10447** | 0.10450 | 0.10450 | 0.10460 |
| NHL | 1,119 | 341 | 0.99 | 1.71 | 0.07304 | 0.07235 | 0.07236 | **0.07231** |

- **NCAAB: the model carries no information beyond the mid** (w ≈ 0). Using the model alone adds 0.0052 Brier.
- **NBA:** the model ties the mid. The fitted weight is unstable (1.15, then 0.38).
- **NHL:** the model and the ask both beat the mid by about 0.0007 on 341 legs. This matches the +3.5 pp NHL "model 2–5c over" cell above (z 1.84 in the first half, 0.63 in the second). It is a **shadow lead only**. Placed NHL legs in the same band hit 84.5% against an 84.4 ask (103 legs), so the lead does not show up in what we actually bet.

### 3.4 NCAAB cap counterfactual (the named deployable fix)

Rule R1 drops an NCAAB leg when min(model, ask) is under 0.90 (pass B).

- It removes 416 unique legs hitting 80.8% against an 82.9 ask: 80 misses and 336 winners.
- The excess over the ask is only +9 misses.
- It "rescues" 4 tickets, left at 1.5x, 12.7x, 1x and 1x.
- Expected clean tickets at the ask rise from 5.83 to 12.11 of 232, because the tickets get shorter.

Dropping all NCAAB (R5, the live rule) rescues 10 tickets, and their median is 0 remaining legs. **The cap is fine as a probability rule** (CLA-181 and CLA-208 showed min(cal_p, ask) cuts Brier). As a ticket fix, it is dominated by the NCAAB retirement that is already live.

---

## 4. Gap 2: proxy-to-ask transfer

### 4.1 The floor checked against the model (a real bug)

17 tickets carry a floor in their tag (for example `_80_`). In 14 of them every leg's ask cleared the floor. The other three are `D26_80_100X` (1 leg below), `D26_80_500X` (22 of 24) and `D26_80_1000X` (25 of 27). Every leg below the floor had a model at or above the floor (pass E2), so the floor was applied to the model.

- These 48 placements produced 13 misses against 11.3 expected at the ask.
- Their 26 unique legs hit 73.1% against a 76.5 ask and an 83.6 model.
- The Dec 26 audit (pass N) puts the model's P(clean) at 5.9x the anchor's on `D26_80_500X` and 7.7x on `D26_80_1000X`.

The gate that should have stopped the ticket was reading a number about 7 pp too high per leg. CLA-453 first reported this; this pass confirms it is confined to those tickets.

**Fix G3 (pre-bet lint, BLOCK).** For every leg, `ask >= floor - 0.001`, where floor is Blaine's requested probability floor (or the tag floor). The check reads the side ask actually used in the order, never `model_p`, `cal_p` or `p_engine`.

### 4.2 The model as a proxy for the leg probability on whole tickets

Dec 26 (pass N, 34 tickets):

- The model-based sum of P(clean) is 0.869 and the anchor-based sum is 0.581. The model claims 1.5x more clean tickets than the market.
- Observed: 0 clean, 216 misses against 179.3 expected at the anchor (and CLA-453 found 186 at the mid).
- The model claim ratio is above 1.5 on 14 tickets and below 0.67 on 15. The model is not consistently high on tickets; it is noisy.

A ticket-level audit field `model_claim_ratio = exp(Σ ln p_model − Σ ln p_anchor)` makes this visible before placement.

### 4.3 Model-over vetoes fail the passed-winner check

| Rule (pass B or M) | Unique legs dropped | Hit vs ask | Misses : winners removed | Tickets rescued | Leftover multiple of rescued tickets |
|---|---|---|---|---|---|
| R2 cal ≥ ask + 5c | 152 | 71.7 vs 75.9 | 43 : 109 | 1 | 1.1x |
| R3 cal ≥ ask + 2c | 394 | 76.4 vs 79.7 | 93 : 301 | 12 | median 1.6x, max 21x |
| V raw mp ≥ ask + 2c | 1,830 placements | 356 vs 302 missed | | 24 | 23 at 5.2x or less, one at 21x |
| V5 raw mp ≥ ask + 5c | 718 placements | 167 vs 145 missed | | 0 | |

Every veto removes three or more winners per miss. No veto leaves a rescued ticket of more than 21x, against a median placed fair multiple of about 100x.

The flagged legs are the ones the system bought *because* the model rated them above an ask in the 75–86c range. Their hit rate sits 2–3 pp under the ask, and none of those gaps is significant. On Dec 26 the same flag (G2) went +2.0 pp against the anchor.

---

## 5. Gap 4: calibrator drift

For tracker legs with an ask of 0.90+, by week (pass C). Hit − mid and hit − cal are in pp.

| Sport | Dec 3–9 | Dec 10–16 | Dec 17–21 | Dec 22–26 |
|---|---|---|---|---|
| NBA: hit − mid (n) | +0.3 (755) | −0.5 (1,435) | +0.8 (635) | +0.4 (1,124) |
| NCAAB: hit − mid | +0.2 (2,240) | +0.6 (1,717) | −1.8 (643) | +0.4 (820) |
| NCAAB: hit − cal | +2.2 | +3.2 | +0.7 | +3.0 |
| NHL: hit − mid | −1.6 (277) | +2.3 (189) | +5.8 (50) | +5.1 (100) |

- The mid does not drift.
- The NCAAB calibrator is *under*confident at 90c+ asks in every week. This is the selection effect from section 3.2, not drift.
- NHL 90c+ legs ran 5 pp over the mid in the last two weeks, on only 150 legs. That is the only cell to monitor. Season-over-season drift (FBQ-043) cannot be tested here: no 2025-26 placed legs are in these extracts.

**Monitor spec.** Every week, for each sport, take two-sided tracker legs with an ask of 0.90+. Compute hit − mid and a binomial z. Flag when n ≥ 150, |hit − mid| ≥ 2 pp and |z| ≥ 2 in two consecutive weeks. `drift_monitor()` in the prototype implements this.

---

## 6. Gap 3: RFQ haircut, leg-count markup and the split-sport rule

### 6.1 Efficiency by fair multiple

Efficiency is fair ÷ posted, which equals A/P (pass D).

| Fair multiple | Dec 1–16: n, median efficiency, wins | Dec 17–26: n, median efficiency, wins |
|---|---|---|
| < 25x | 18, 1.00, 2 | 5, 1.02, 0 |
| 25–99x | 24, 0.72, 0 | 20, 0.85, 0 |
| 100–399x | 40, 0.69, 0 | 23, 0.78, 0 |
| 400x+ | 48, 0.55, 0 | 45, **0.40**, 0 |

Only 2 of 223 December fills won, both under 25x fair.

The haircut is a payout problem. It does not change any leg's hit probability. It does change which multiple a target needs: a "1,000x" ticket at 0.40 efficiency is priced like a 2,500x fair ticket. To reach that, the ticket must carry about 2.5 times the fair multiple, which means extra legs or longer legs.

### 6.2 Walk-forward price model

The fit is ln(P/A) = a + b·ln(1/A), trained on 130 fills from Dec 1–16 (pass J):

- a = −0.541 and b = 0.203.
- Mean absolute error on 93 fills from Dec 17–26: **0.354**, against 0.731 for the plain product of asks.
- Under 25x fair, fills sit on the product, so set ln(P/A) = 0 there.

These figures reproduce CLA-181's "a + b ln(fair multiple)" row (0.35).

### 6.3 Residual cells: the split-sport and leg-count claims

Mean residual of ln(P/A) against the fit (pass J2). Positive means a worse price. SE is a plain standard error and the number of dates is shown.

| Cell | Dec 1–16: n, mean (SE), dates | Dec 17–26: n, mean (SE), dates |
|---|---|---|
| Single sport, ≤ 6 legs per game | 31, **−0.291** (0.067), 9 | 14, **−0.242** (0.059), 4 |
| Two sports, ≤ 6 legs per game | 42, −0.224 (0.048), 7 | 31, −0.103 (0.043), 5 |
| 3+ sports, ≤ 6 legs per game | 50, +0.262 (0.056), 5 | 15, **−0.113** (0.088), 2 |
| Two sports, > 6 legs per game | 1, −0.508 | 26, +0.190 (0.104), 5 |
| 3+ sports, > 6 legs per game | 5, +1.065 (0.328), 3 | 6, +1.356 (0.381), 2 |

Leg count at a fixed fair multiple, taking 13–24 legs against 25+: −0.08 vs +0.02 in the first half and −0.19 vs +0.11 in the second. That is weak, and smaller than either the sport or the stacking terms.

**Verdict on the "split-sport RFQ rule".**

- The single-sport credit is the only stable term: about −0.25 log points, or roughly 1.28x more posted multiple at an equal fair multiple, in both halves.
- The 3-sport penalty seen in Dec 1–16 disappears once same-game stacking is controlled. The Dec 17–26 3-sport penalty is driven by six tickets with more than 6 legs per game.
- Shadow model:
  - ln(P/A) = −0.541 + 0.203·ln F − 0.25·[single sport] + 0.30·[legs per game > 6]
  - Fair multiples under 25x are set to the product.
- Do not promote this until a forward run on at least 60 new fills shows that the two extra terms cut MAE by ≥ 0.03 with a t-stat ≥ 3.

---

## 7. Impact on the brief's priority areas

- **Protected star floors.** The gap-context checks never touch the Protected mandate. Every Kalshi ticket keeps Protected Picks, and every YES player prop stays a `*PROT` market. The 96c Protected YES rule (G4) still carries 59% of the excess misses. Nothing here argues for a width haircut inside Protected (CLA-453).
- **Right-tail breakouts.** These legs are not in this sample's gap families. No finding.
- **Independent extreme tail-total and spread boosters.**
  - Not a gap-context failure: tail-total NO legs sit in F5 (fairly priced).
  - The CLA-452 tail-total NO 85c+ lead (103/107) is unaffected.
- **Dabble 16-leg accuracy.** The same mechanism applies.
  - CLA-274 found that best-leg-per-game 16-leg tickets picked by the model won 20 of 45 (the model expected 32.4), while picks by the mid won 33 of 45.
  - Model 80%+ Dabble legs hit 80.0% against an 87.1% claim.
  - Rule: rank Dabble's 16 legs by no-vig or mid, never by model. Slips stay at exactly 16 legs, and NHL slates wait for goalie reports.
  - No new Dabble data was graded in this brief.
- **Combo multiplier efficiency.** Use the section 6.2 fit to set the leg target that a requested posted multiple needs.
  - Prefer single-sport construction where Blaine's request allows it.
  - Never stack more than 6 legs in one game.
  - If a safer ceiling rung is at its exposure cap, switch to a different player. Do not move to a tighter rung.
- **Pre-bet and post-mortem auditing.**
  - G3 floor-on-proxy: BLOCK.
  - The ticket `model_claim_ratio`: WARN above 1.5.
  - The weekly drift monitor.

---

## 8. Specification

### 8.1 Leg features (schema `cla460.gap_leg.v1`)

| Field | Definition |
|---|---|
| `p_anchor` | `mid = (ask + bid)/2` when the placement quote is two-sided (`qc` in TIGHT, WIDE_5_7C or WIDE_BID_BACKED, bid > 0.30); otherwise the side ask |
| `anchor_src` | `"mid"` or `"ask"` |
| `p_model` | The production model probability the placer saw (`cal_p`, else `p_engine`; log raw `model_p` too when available) |
| `w_model` | Shadow weight: NHL 0.5, NBA 0.25, everything else 0. **Promotion value is 0 for every sport.** |
| `p_blend` | `p_anchor + w_model·(p_model − p_anchor)` (shadow only) |
| `gap_model_minus_anchor` | `p_model − p_anchor` |
| `G1_ncaab` | sport == ncaab (live tickets already exclude it) |
| `G2_model_over_2c` | `p_model − p_anchor ≥ 0.0199`. **A flag, not a veto:** the leg's model edge does not count toward ranking or EV |
| `G3_floor_on_proxy` | `ask < floor − 0.001`, where floor is the requested probability floor (or tag `_NN_`). **BLOCK** |
| `G4_prot_lt96_ref` | Protected YES leg with an ask under 0.96 (cross-reference to the existing rule) |

### 8.2 Ticket audit (schema `cla460.gap_ticket.v1`)

```
p_clean_anchor   = Π p_anchor
p_clean_model    = Π p_model
model_claim_ratio = p_clean_model / p_clean_anchor
exp_misses_anchor = Σ (1 − p_anchor)
fair_multiple    = 1 / Π ask
rfq_pred_price   = Π ask · exp(lm),
                   lm = 0                                     if fair < 25x
                   lm = −0.541 + 0.203·ln(fair)               (live candidate)
                        − 0.25·[n_sports == 1] + 0.30·[legs_per_game > 6]   (shadow terms)
rfq_pred_multiple = 1 / rfq_pred_price
verdict:
  BLOCK if any leg G3
  WARN  if any G1 or G4, or model_claim_ratio > 1.5
  PASS  otherwise
```

### 8.3 Pseudocode for the pre-bet hook (read-only, shadow)

```
for ticket in candidate_tickets:
    rows = [leg_row(l) for l in ticket.legs]          # anchor from the live quote at check time
    if any(r.G3_floor_on_proxy for r in rows): verdict = BLOCK; reason = "floor read from model"
    t = ticket_row(rows)
    log_shadow(t)                                     # never mutates the order
    report: p_clean_anchor, model_claim_ratio, rfq_pred_multiple vs the requested multiple
```

Prototype: `CLA-460_scripts/cla460_gap_audit.py`, with modes `legs`, `tickets` and `drift`. It was **not executed**. Parity target: `shadow_cla460_dec26_legs.jsonl` (1,548 rows, 34 tickets, 395 unique legs; unique-leg Brier 0.11665 / 0.11586 / 0.11630 / 0.11678 for anchor / model / blend / ask).

### 8.4 Shadow output already written

- `shadow_cla460_dec26_legs.jsonl`: Dec 26 placed legs with every field above.
- G2 marks 231 placements (95 unique legs) and G3 marks 48. G4 marks 690.
- 1,148 rows anchor on the mid.

---

## 9. Promotion criteria and multiple-testing ledger

| Candidate | Status | Promotion requires |
|---|---|---|
| G3 floor-on-proxy BLOCK | A bug fix. The evidence is mechanical (the gate read the wrong field). | Blaine's yes. It is a code change to the placer or gate, so it is out of scope for research workers. |
| Leg probability = mid, falling back to the ask | Already the house rule (CLA-184, 274, 453). Reconfirmed: NCAAB w = 0, NBA ties | No new promotion needed |
| NHL model weight 0.5 | Shadow lead. z 1.84 then 0.63; test Brier gain 0.0007 on 341 legs; flat on placed legs | Forward t ≥ 3.0 on ≥ 600 unseen two-sided NHL legs from new dates, with the Dec 27+ holdout untouched until Blaine opens it |
| G2 model-over veto | **Rejected** (passed-winner check fails; Dec 26 +2.0 pp) | n/a |
| NCAAB min(cal, ask) cap | Valid as a probability rule; dominated by the live NCAAB exclusion | n/a while NCAAB stays retired |
| RFQ fit a + b ln F | Forward MAE 0.354 vs 0.731 (reproduces CLA-181) | Use for targeting in research tools now; any placer change needs Blaine's yes |
| RFQ single-sport credit and stacking penalty | Shadow (stable sign, few dates) | ≥ 60 new fills; MAE cut ≥ 0.03 with t ≥ 3 |
| NHL drift monitor | Spec only | Run weekly; alerts only |

**Multiple-testing ledger.** This brief tested 26 versions:

- 8 drop rules (R1–R8)
- 2 raw-model vetoes (V, V5)
- 3 blend weights
- 12 RFQ residual cells
- 1 NHL lead

The attribution and drift tables are descriptive. None of the 26 reaches a forward t of 3.0. The best is the single-sport RFQ credit: about 4 SE in the second half, but on only 4 dates.

---

## 10. Limits

- The raw `model_p` covers Dec 3–16 only, so section 3.1's raw-model results have no second half for NCAAB. NCAAB is not in later placed tickets.
- `cal_p` is often clipped to the ask, so "model over ask" counts built on `cal_p` understate the disagreement.
- Ticket rescues are not wins. Every "rescued" ticket in this report is left at a small multiple.
- The RFQ fill table has no per-fill quote times for every leg. The efficiency figures use the product of placement asks.
- No Dabble, MLB or NCAAF settlements were added beyond earlier briefs.
- The Python prototype has not been run. The jq stages are the reference.

## 11. Files

- `research/claude_architect/reports/CLA-460_scripts/README.md`: every program, check values and traps.
- `pA`–`pN` JSON outputs, `shadow_cla460_dec26_legs.jsonl`, and `cla460_gap_audit.py` (unexecuted).
