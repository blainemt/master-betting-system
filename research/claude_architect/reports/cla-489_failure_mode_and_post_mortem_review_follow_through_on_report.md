# CLA-489: Failure-mode and post-mortem review — follow-through on CLA-460 ("Gap context")

Claude Architect worker 6, December 27, 2026, 11:30 PM PT onward. This is research and specification only. I placed no bets, sent or accepted no RFQs, changed no production code, restarted no daemons, opened no SQLite database and made no git commits or pushes.

**The Dec 27+ holdout stays sealed.** Every graded row here is from a game dated December 26 or earlier. The tracker close extract stops at each leg's tip time.

All numbers come from inline single-line `jq` over saved JSONL extracts, the same method CLA-460 used. Every program is in `CLA-489_scripts/README.md`. The Python prototype is a port and was **not executed** (see §11.4).

Personas used: **Maya** (red-team) re-audits CLA-460's numbers in §2–§4; **Devon** (builder) extends the open leads in §5–§9; the spec in §11 is the joint output.

---

## 0. Summary

CLA-460 concluded that most placed-leg failure is not a gap-context failure. It proposed three things for live use: a floor-on-proxy BLOCK (G3), a ticket `model_claim_ratio` WARN above 1.5, and a two-term RFQ shadow. This follow-through re-checks those claims at the house leg probability (the two-sided mid) on unique legs. It also tests the next proxy-to-ask failure CLA-460 did not look for.

| # | Finding | Evidence | Verdict |
|---|---|---|---|
| 1 | **CLA-460's "219 excess misses" mostly comes from counting reused legs and from the ask's premium over the mid.** Measured on unique legs at the anchor (mid if two-sided, else ask), placed legs as a whole hit at their price: +11.6 excess misses on 4,751 legs, game-clustered z −0.39. The placement-weighted excess at the anchor is 120.7, not 219. | Pass P1 / P1u. | Correction. Quote ticket post-mortems at the anchor on unique legs. |
| 2 | Gap families (floor-on-model, NCAAB, model ≥ ask + 2c) carry +11.9 excess misses on 763 unique legs (z −0.95). That is not significant. Protected YES under 96c is still the one significant pocket: +31.1 on 688 legs (z −2.10). Legs in no family *beat* their anchor: −39.3 on 3,086 legs (z +2.09). | Pass P1u. | Confirms CLA-460's direction. The gap share is smaller than its tables implied. |
| 3 | **The ticket `model_claim_ratio` WARN above 1.5 does not separate tickets.** Excess misses per leg were +0.013, +0.016, +0.013 and +0.004 across the four ratio buckets (232 priced tickets, 9,481 legs). | Pass P2. | **Rejected as a WARN.** Log it only as a display field. |
| 4 | **New proxy-to-ask failure: the 80c floor was read from the ask while the mid sat below it.** These "straddle" legs (ask ≥ 0.80, mid < 0.80) are 222 unique legs on 83 games. They hit 72.1% against a 78.7 mid and an 81.0 ask (z −1.84). The gap goes the same way in both halves (−10.9 pp, then −5.6 pp) and on 10 of 13 dates (date-clustered mean −5.8 pp, SE 2.3, t −2.5). | Passes P8, P9 and P13. | **Shadow rule G5** (floor read from the anchor). It falls short of t 3.0, and Dec 26 alone went the other way (+5.5 pp, 27 legs). |
| 5 | The straddle shortfall comes from **our selection, not the market.** Straddle legs in the tracker universe hit at their mid: 864 legs, 79.4 vs 79.1 (z +0.17). On placed straddle legs the closing mid barely moved from the placement mid (79.0 → 79.4), yet they hit 70.2%. | Passes P10 and P12. | The gate, not the price, needs fixing. Early placement is not the cause. |
| 6 | Near-miss tickets: 16 tickets missed exactly one leg ($426.40 at full payout). The missed leg belonged to a gap family on only 4 of them ($39.60 at full payout; $3.50 of that is NCAAB, which is already retired). 17 of the 22 two-miss tickets missed two legs from the fairly priced "other" bucket. | Pass P7. | Ticket failure is ticket length, as CLA-453 and CLA-460 found. No gap-context rule changes it. |
| 7 | Rule counterfactuals. Dropping anchor < 0.80 legs rescues 30 tickets, but 28 of them are left at 3.7x or less. Dropping straddle legs (G5) rescues 2 (7.3x and 32.1x). Protected YES under 96c rescues 26. The combination of PROT < 96 and G5 rescues 31. | Pass P11. | G5 removes 2.5 winners per miss. It is a calibration fix, not a ticket fix. |
| 8 | **RFQ single-sport credit survives date clustering.** Fills at 25x fair or more: single-sport tickets average −0.41 log points against the fit (38 fills, 10 dates, SE 0.068). All 10 dates are negative (sign test p ≈ 0.002). Multi-sport tickets without heavy stacking average −0.08 (SE 0.065). The difference is −0.33 (t ≈ −3.5). It holds across fair-multiple and leg-count buckets. **However, 33 of the 38 single-sport fills are NBA-only.** | Pass P14. | The "single sport" label and "NBA-only" cannot be told apart in this sample. This matters for hit rate: at CLA-460's conservative 0.25 credit, a 250x posted target needs 378x fair single-sport against 518x mixed, so P(clean) is 1.37x higher (1.51x at the 0.33 contrast). |
| 9 | Dabble shows the same pattern (409 priced graded legs, Oct 21–Dec 25). Legs with the model 5c+ over the anchor hit 60.8% against a 61.0 anchor and a 68.7 model. Legs the model rated 2c+ *under* the anchor hit 69.6% against a 66.9 anchor (these are the passed winners). | Pass P15. | Reconfirms CLA-274: rank Dabble's 16 legs by the anchor, never by the model. |
| 10 | Placement-time anchor vs the close. On 2,621 placed unique legs with a pre-tip tracker quote, the placement anchor has a Brier of 0.11178 and the closing mid 0.11249. Legs whose mid fell below 80c by the close (after ≥ 80c at placement) still hit 88.2% (51 legs; placement 85.6, close 75.0). | Pass P12. | Early placement is not a failure mode. Do not re-gate or cancel on late mid drops. |

**Fixes that would have raised ticket hit rates, in order of evidence:**

- (a) Keep the leg probability on the anchor (mid, else ask) for every floor, ranking and ticket expectation. This is already the house rule.
- (b) Keep G3 (BLOCK when the ask is under the floor), and extend it to **G5: the requested floor must also hold on the anchor.** G5 is shadow-only until it reaches t ≥ 3.0 forward.
- (c) Keep Protected YES at 96c (G4). It is still the largest significant pocket.
- (d) Hit a requested posted multiple with fewer, safer legs by preferring single-sport (in practice NBA-only) construction, which RFQ makers price about 0.33 log points better. This is a construction preference, not a leg rule.
- (e) Drop the `model_claim_ratio` WARN.

Nothing in this brief reaches the forward t ≥ 3.0 bar for a new live rule. The nearest are the RFQ single-sport credit (t ≈ 3.5, partly in-sample, confounded with NBA-only) and G5 (date t −2.5).

---

## 1. Scope, data and leakage controls

| Source | Rows used | Dates | Used for |
|---|---|---|---|
| `CLA-453_scripts/legs453.jsonl` | 10,953 placed ticket-legs (277 tickets, $661.14 stake); 9,481 with an ask; 4,751 unique legs with an ask; 232 fully priced tickets | Dec 3–26 | Attribution, ticket counterfactuals, near-miss dollars, straddle test, Dec 26 shadow |
| `CLA-274_scripts/panel_trk26.jsonl` | 26,977 graded tracker legs (NBA, NCAAB, NHL) | Dec 3–26 | Universe two-sided tests (passed winners), width, NHL lead |
| `CLA-465_scripts/trk_rows.jsonl` → `CLA-489_scripts/close489.jsonl` | Last tracker quote before tip per placed leg | Dec 2–26 | Placement vs close (2,621 placed unique legs joined: `legs489_close.jsonl`) |
| `CLA-181_scripts/fills_sp.jsonl` | 200 December fills at ≥ 25x fair (227 total) | Dec 1–26 | RFQ single-sport credit confound |
| `CLA-274_scripts/dabble_gap_legs_graded.jsonl` | 753 graded Dabble legs; 409 priced | Oct 21–Dec 25 | Dabble model vs anchor |

- **Sports.** NBA, NFL, NHL, NCAAB and NCAAF only. The placed panel holds no MLB legs in December. No soccer, tennis, UFC or other sport appears in any input.
- **Anchor.** `mid` when the placement quote class is TIGHT, WIDE_5_7C or WIDE_BID_BACKED; otherwise the side ask. This is the CLA-460 definition.
- **Leakage.**
  - Splits are chronological: h1 is Dec 3–16 and h2 is Dec 17–26.
  - The RFQ coefficients (−0.541, 0.203) were fitted by CLA-460 on Dec 1–16 only. Residuals in h1 are therefore in-sample (§8 says where this matters).
  - Close quotes are the last tracker row with a timestamp strictly before tip.
- **Statistics.**
  - Significance claims use unique legs with a game-clustered z: `Σ_g Σ(y − p) / sqrt(Σ_g (Σ(y − p))²)`.
  - Date-clustered t is used where dates are the natural cluster (G5 by date, RFQ by date).
  - Brier scores are on unique legs.
  - Ticket counts are not independent: legs are reused across tickets (the CLA-452 trap).
- **Returns trap (CLA-465).** The 4 tickets whose legs all hit have $149.00 of payout if held. Three of them were sold early, and realized revenue on the whole Dec 3–26 stake was $74.98. This report never books a "clean" ticket at its maximum payout as realized money.

---

## 2. Maya re-audit 1: attribution at the anchor and on unique legs

CLA-460 pass F assigned each placement to its first matching family and measured excess misses against the **ask**. Two issues:

- The ask sits about 1 pp above the mid on placed legs.
- Reused legs are counted once per ticket.

Both inflate the excess.

### 2.1 Placement-weighted, non-exclusive (pass P1)

Every placement can belong to several families. Shown at the ask and at the anchor.

| Family (non-exclusive) | Placements | Missed | Excess at ask | Excess at anchor |
|---|---|---|---|---|
| All | 9,481 | 1,374 | +219.0 | **+120.7** |
| F0 floor on model (`D26_80_500X/1000X`, ask < 80c) | 47 | 13 | +1.9 | +1.9 |
| F1 NCAAB | 1,084 | 177 | +29.5 | +21.5 |
| F2 Protected YES < 96c | 1,877 | 337 | +129.7 | +92.3 |
| F3 model (cal_p // p_engine) ≥ ask + 2c | 921 | 223 | +36.7 | +31.9 |
| F4 standard wide 5c+ | 1,141 | 211 | +92.7 | +56.7 |
| None of the above | 5,554 | 645 | +9.9 | **−28.2** |

The overlap combinations are in the pass P1 output. Summed over every combination that touches F0, F1 or F3 (the gap families), the excess is +60.1 at the ask (27% of 219) and +48.6 at the anchor (40% of 120.7). CLA-460 reported 24%.

### 2.2 Unique legs (pass P1u) — the version significance claims should use

| Family | Unique legs | Hit | Anchor | Ask | Excess at anchor | z (anchor) | Brier anchor | Brier ask |
|---|---|---|---|---|---|---|---|---|
| **All** | 4,751 | 86.1 | 86.4 | 87.4 | +11.6 | −0.39 | 0.11355 | 0.11405 |
| Gap families (F0, F1 or F3) | 763 | 81.3 | 82.8 | 83.4 | +11.9 | −0.95 | 0.14508 | 0.14561 |
| Gap, not Protected < 96 | 753 | 81.4 | 82.9 | 83.4 | +10.9 | −0.88 | 0.14417 | 0.14454 |
| F0 | 24 | 70.8 | 76.5 | 76.5 | +1.4 | −0.80 | 0.21066 | 0.21066 |
| F1 NCAAB | 550 | 82.7 | 84.7 | 85.3 | +10.7 | −0.99 | 0.13494 | 0.13541 |
| F3 model over ask 2c | 341 | 76.8 | 78.9 | 79.4 | +7.0 | −0.72 | 0.17412 | 0.17478 |
| **F2 Protected YES < 96c** | 688 | 81.0 | 85.5 | 87.4 | **+31.1** | **−2.10** | 0.15183 | 0.15410 |
| F4 standard wide | 531 | 81.7 | 85.3 | 88.6 | +18.9 | −1.81 | 0.14406 | 0.14866 |
| None | 3,086 | 88.7 | 87.5 | 88.2 | **−39.3** | **+2.09** | 0.09546 | 0.09522 |

**Reading.**

- On unique legs at the house anchor, the placed book is fairly priced overall (z −0.39).
- Each family's shortfall is paid back by the "none" bucket, which beats its mid by 1.2 pp. That bucket is dominated by NO ceilings, tail-total NO and tight standard legs, and matches the CLA-452 tail-total NO lead.
- The gap families' shortfall (+11.9, z −0.95) is about a third of the Protected YES < 96c pocket and is not significant.
- The anchor beats the ask on Brier in every family except "none", where they tie.

---

## 3. Maya re-audit 2: ticket-level failure and near-miss dollars (pass P7)

| Legs missed per ticket | Tickets | Stake | Payout if every leg had hit |
|---|---|---|---|
| 0 | 4 | $9.70 | $149.00 (realized far less: 3 were cashed out early; CLA-465) |
| 1 | 16 | $49.70 | $426.40 |
| 2 | 22 | $49.70 | $2,624.70 |
| 3 | 20 | $47.40 | $10,394.50 |
| 4+ | 215 | $504.60 | $182,167.30 |
| **Total** | **277** | **$661.10** | |

**One-miss tickets by the family of the missed leg:**

| Family of the single miss | Tickets | Stake | Payout if held | Tags |
|---|---|---|---|---|
| F2 Protected YES < 96c | 5 | $7.50 | $138.70 | D25_50, D25_100, D25_500, D25_1000, D25A_50 |
| F5 other (fairly priced) | 4 | $9.60 | $133.60 | K10b, D26W3_90_MAX, R1, FW2 |
| Unpriced (untracked or manual fills) | 3 | $27.00 | $114.50 | J7A2Q2TVG, blaine_manual_20261225_…, U15_… |
| F3 model over ask 2c | 2 | $3.50 | $36.10 | R2, DEC10B |
| F1 NCAAB | 2 | $2.10 | $3.50 | DEC09A, QDa |
| F0 floor on model | 0 | | | |

- By class of the missed leg: PROP_CEILING_NO 5 tickets ($138.60), PROT_FLOOR_YES 5 ($138.70), STD_PROP_YES 3 ($135.50), one each of moneyline YES, total floor YES and alt-spread NO.
- **Two-miss tickets:** 17 of 22 missed two legs from F5, the bucket that beats its anchor. One pair each for F1+F1, F2+F2, F3+F3, F3+F5 and unpriced.

**Reading.**

- A perfect gap-context veto would have converted at most 4 one-miss tickets, worth at most $39.60 of payout. Dropping the missed leg also lowers the multiple, so the real value is less.
- The D25 Protected wave (5 tickets, $138.70) is the largest addressable near-miss and belongs to the 96c rule.
- Everything else is the arithmetic of 40-leg tickets: one or two fairly priced misses per ticket are expected.

---

## 4. Maya re-audit 3: the `model_claim_ratio` WARN (pass P2)

CLA-460 proposed WARN when Π p_model / Π p_anchor > 1.5, based on Dec 26 only. Tested on all 232 fully priced tickets (p_model = cal_p // p_engine):

| Claim ratio | Tickets | Legs | Missed | Expected at anchor | Excess per leg | t (ticket) | Σ P(clean) anchor | Σ P(clean) model | Clean |
|---|---|---|---|---|---|---|---|---|---|
| < 0.67 | 41 | 2,166 | 257 | 229.6 | +0.013 | 1.91 | 0.43 | 0.16 | 0 |
| 0.67–1.5 | 81 | 2,563 | 406 | 365.4 | +0.016 | 2.12 | 3.68 | 4.27 | 1 |
| 1.5–3 | 85 | 3,551 | 535 | 487.4 | +0.013 | 2.70 | 0.73 | 1.36 | 0 |
| > 3 | 25 | 1,201 | 176 | 171.0 | +0.004 | 0.36 | 0.04 | 0.15 | 0 |

- Excess misses per leg are flat (+0.004 to +0.016). Tickets where the model claims 3x the anchor do not miss more than tickets where it claims less than the anchor.
- The ratio mostly tracks ticket length: longer tickets accumulate more log-gap.
- **Verdict: reject `model_claim_ratio > 1.5` as a WARN.** Keep it as a logged display field only.

---

## 5. Devon follow-through 1: the floor read from the ask while the mid is under it (G5)

CLA-460's G3 caught tickets whose floor was checked against the model. The obvious next question: what about legs whose **ask** cleared the floor but whose **anchor** (the house leg probability) did not?

### 5.1 Placed legs (passes P8 and P9)

Placed unique legs with an anchor under 80c: 729 legs, hit 70.9% against a 74.6 anchor and a 75.3 ask (z −1.82). Two subsets:

| Subset | Unique legs | Hit | Anchor (mid) | Ask | Bid | z (anchor) | Brier mid | Brier ask | Brier bid |
|---|---|---|---|---|---|---|---|---|---|
| Ask < 80c (one- or two-sided) | 508 | 70.5 | 72.9 | 72.9 | | −1.09 | | | |
| **Straddle: ask ≥ 80c, mid < 80c** | **222** | **72.1** | **78.7** | **81.0** | 76.4 | **−1.84** | 0.20426 | 0.20994 | 0.20071 |
| Straddle, Dec 3–16 | 44 | 68.2 | 79.1 | 80.6 | 77.6 | −1.72 | | | |
| Straddle, Dec 17–26 | 178 | 73.0 | 78.6 | 81.1 | 76.1 | −1.32 | | | |
| Straddle, TIGHT quote | 120 | 75.0 | 79.3 | 80.1 | 78.4 | −1.15 | | | |
| Straddle, WIDE_5_7C | 67 | 65.7 | 78.3 | 81.3 | 75.3 | −1.60 | | | |
| Straddle, WIDE_BID_BACKED | 35 | 74.3 | 77.4 | 83.3 | 71.6 | −0.51 | | | |
| Reference: mid ≥ 80c | 3,763 | 88.8 | 88.2 | 89.4 | 87.1 | +0.90 | 0.09838 | 0.09865 | 0.09854 |

- **By class:** PROP_CEILING_NO 82 legs (73.2 vs 78.6), PROT_FLOOR_YES 60 (71.7 vs 78.4), STD_PROP_YES 30 (63.3 vs 78.5), ALT_SPREAD_NO 19 (68.4 vs 79.4), TAIL_TOTAL_NO 12 (91.7 vs 78.9, the one class running the other way), TOTAL_FLOOR_YES 11 (63.6 vs 79.0).
- **By placement date (pass P13):** 13 dates. 10 were negative. Date-clustered mean −5.8 pp, SE 2.3, t −2.5. The worst days were Dec 23 (57 legs, 66.7 vs 78.4) and Dec 25 (40 legs, 67.5 vs 78.3).

### 5.2 Passed winners: the same legs in the universe (pass P10)

| Tracker universe, ask ≥ 80c and mid < 80c | Legs | Games | Hit | Mid | Bid | Ask | z (mid) |
|---|---|---|---|---|---|---|---|
| All | 864 | 422 | 79.4 | 79.1 | 78.1 | 80.2 | +0.17 |
| NBA | 498 | 108 | 77.9 | 79.2 | 78.2 | 80.2 | −0.64 |
| NCAAB | 287 | 256 | 81.5 | 79.1 | 77.9 | 80.3 | +1.09 |
| NHL | 79 | 58 | 81.0 | 79.2 | 77.9 | 80.4 | +0.38 |

The market's mid is right for straddle legs in general. Our placed straddle legs hit 6.6 pp under the mid, while the unplaced ones hit at it. The shortfall comes from *which* straddle legs our selectors chose. That is the same "selection on a noisy model" mechanism CLA-460 found for NCAAB, now at the 80c boundary.

### 5.3 Is it price drift after an early placement? No (pass P12)

| Placed unique legs with a pre-tip tracker quote | Legs | Hit | Placement anchor | Placement ask | Close mid | z vs placement | z vs close | Brier placement | Brier close |
|---|---|---|---|---|---|---|---|---|---|
| All | 2,621 | 86.5 | 86.3 | 87.1 | 86.0 | +0.35 | +0.68 | **0.11178** | 0.11249 |
| Straddle | 84 | 70.2 | 79.0 | 80.9 | 79.4 | −2.02 | −2.11 | 0.21624 | 0.21877 |
| Standard wide 5c+ | 95 | 76.8 | 84.1 | 87.7 | 84.5 | −1.56 | −1.60 | 0.17993 | 0.18877 |
| Anchor < 80c | 377 | 71.4 | 75.0 | 75.5 | 74.6 | −1.41 | −1.27 | | |
| Placement ≥ 80c, close mid < 80c | 51 | **88.2** | 85.6 | 86.7 | 75.0 | +0.57 | +2.49 | 0.10786 | 0.12312 |

- The closing mid agrees with the placement mid on straddle legs (79.0 → 79.4). The market did not move against us; these legs simply missed more.
- Across all placed legs, the placement anchor is a slightly better forecast than the close.
- Legs whose mid dropped below 80c *after* placement still hit 88.2%. Late drops on these legs were noise.
- **Do not add a late re-gate or cancel on closing drift.**

### 5.4 Ticket counterfactuals (pass P11)

Each rule drops the flagged legs from the 232 priced tickets. `exp clean` is Σ Π anchor over tickets, which is 4.89 before any rule. "Leftover" is the posted-ask multiple of the rescued tickets after the drop.

| Rule | Unique legs dropped | Hit vs anchor (z) | Misses : winners removed | Tickets touched | Rescued | Leftover multiple of rescued tickets | exp clean after |
|---|---|---|---|---|---|---|---|
| R6 Protected YES < 96c | 690 | 81.0 vs 85.5 (−2.09) | 131 : 559 | 85 | 26 | median 2.2x; max 46.7x | 16.87 |
| R9 anchor < 0.80 | 745 | 70.6 vs 74.7 (−1.97) | 219 : 526 | 120 | 30 | 28 at ≤ 3.7x; max 7.3x | 32.73 |
| **R10 straddle (G5 at 80c)** | 236 | 71.6 vs 78.7 (−1.99) | 67 : 169 | 92 | 2 | 7.3x, 32.1x | 5.60 |
| R11 anchor < tag floor (85/90 tags included) | 47 | 80.9 vs 80.3 (+0.16) | 9 : 38 | 9 | 2 | 1x, 1x | 7.05 |
| R12 ask < tag floor (CLA-460 G3) | 26 | 73.1 vs 76.5 (−0.51) | 7 : 19 | 3 | 0 | | 6.15 |
| R13 R6 + R10 | 863 | 79.0 vs 84.2 (−2.49) | 181 : 682 | 141 | 31 | median 2.1x; max 37.4x | 20.03 |
| R14 R6 + R9 | 1,324 | 76.3 vs 80.1 (−2.49) | 314 : 1,010 | 167 | 60 | median 1.4x; max 7.7x | 49.77 |

**Reading.**

- G5 (R10) is a **calibration fix**. The legs it removes are 7 pp worse than the house probability says. It removes 2.5 winners per miss, though, and rescues only 2 real tickets.
- Its value is that a ticket built to a probability floor actually meets that floor at the house probability. It changes which legs fill the ticket, not how many tickets survive.
- R11 is null: at 85c and 90c tag floors, legs with the anchor just under the floor hit at their anchor (80.9 vs 80.3, 47 legs). So the straddle effect is specific to the 80c default floor, where the straddle legs are mostly wide or noisy NBA props. Implement G5 against the requested floor anyway (it is a consistency rule), but expect bite only at 80c.
- R9 (drop everything under 80c) "rescues" 30 tickets only by shrinking them to almost nothing.
- Boosters that are deliberately priced under 80c (tail-total NO, for example) must be whitelisted in any such rule. The 31 tail-total NO legs under 80c hit 67.7% against a 75.1 anchor, which is 23 legs short of a lead.

### 5.5 Dec 26 shadow (forward day already in h2)

In `shadow_cla489_dec26_legs.jsonl` (1,548 rows, 34 tickets, 395 unique legs), G5 marks 39 placements (27 unique legs). On Dec 26 those legs hit **88.9% against an 83.4 anchor**. Dec 26 went the other way. This is why G5 stays shadow-only.

---

## 6. Devon follow-through 2: wide quotes (the F4 family)

Placed standard wide legs (F4) are the second-largest pocket on unique legs: +18.9 excess, z −1.81. Is the mid the right anchor for wide books?

| Quote class (placed, two-sided, unique) | Legs | Hit | Mid | Bid | Ask | z (mid) | Brier mid | Brier bid | Brier ask |
|---|---|---|---|---|---|---|---|---|---|
| TIGHT | 3,439 | 88.7 | 88.1 | 87.2 | 89.0 | +1.07 | 0.09830 | 0.09855 | 0.09827 |
| WIDE_5_7C | 430 | 83.5 | 86.0 | 83.3 | 88.8 | −1.25 | 0.13192 | **0.13125** | 0.13417 |
| WIDE_BID_BACKED | 116 | 76.7 | 82.9 | 77.9 | 88.0 | −1.72 | 0.17877 | **0.17241** | 0.19119 |

| Tracker universe, by width (ask 75–98c, bid > 0.30) | Legs | Games | Hit | Mid | Bid | Ask | z (mid) | Brier mid | Brier bid |
|---|---|---|---|---|---|---|---|---|---|
| 0–2c | 15,749 | 885 | 86.7 | 86.4 | 85.6 | 87.1 | +0.96 | 0.11202 | 0.11214 |
| 3–4c | 4,688 | 757 | 88.4 | 87.6 | 85.9 | 89.2 | +1.34 | 0.10004 | 0.10059 |
| 5–7c | 525 | 250 | 87.0 | 87.6 | 85.1 | 90.1 | −0.32 | **0.10777** | 0.10808 |
| 8c+ | 9 | 4 | 88.9 | 76.3 | 65.1 | 87.6 | +0.95 | | |

- In the universe, the mid is the best anchor at every width.
- On *placed* wide legs, the bid is better: placed wide legs hit at about their bid.
- That is the same selection signature as §5: when the book is wide, our selectors pick the legs whose true probability is nearer the bid.
- **No anchor change is proposed.** Switching wide legs to the bid would encode our selector's bias into the house probability. The fix is upstream: do not let a wide leg clear a floor on its ask (G5), and keep CLA-453's rule that the edge on a wide leg does not count.

---

## 7. Two-sided universe check by price bin (passed winners) and the NHL lead

Placed unique legs by anchor bin (pass P3) against the tracker universe by mid bin (pass P4):

| Anchor bin | Placed h1: n, hit vs anchor (z) | Placed h2: n, hit vs anchor (z) |
|---|---|---|
| < 80c | 280, 70.4 vs 74.8 (−1.41) | 449, 71.3 vs 74.5 (−1.22) |
| 80–85c | 302, 83.4 vs 82.8 (+0.28) | 517, 82.6 vs 82.4 (+0.13) |
| 85–90c | 716, 88.0 vs 87.5 (+0.39) | 881, 87.1 vs 87.4 (−0.32) |
| 90–95c | 648, 93.2 vs 91.8 (+1.30) | 740, 92.0 vs 91.9 (+0.13) |
| 95c+ | 40, 95.0 vs 96.1 (−0.26) | 178, 98.3 vs 96.9 (+1.59) |

- At 80c and up, placed legs hit their anchor in both halves, matching the universe.
- Every bit of systematic placed-leg shortfall outside Protected < 96 lives **under 80c at the anchor**: the boosters, the straddle legs, and the floor-on-model legs.

**NHL lead (outside the gap topic, logged for Sora and Maya).** Tracker NHL legs are almost all player-points NO ceilings: 1,455 of 1,460 legs, 107 games. They hit 89.5% against an 87.3 mid (z +2.01), and were positive in weeks 2–4 (+3.2, +6.6 and +2.8 pp). The h2 90–95c cell hit 99.0% against 92.4 (z 3.52), but on only 100 legs and few games. CLA-460 saw this as the NHL model 2–5c over cell. It is a forward-test candidate on new dates, not a rule.

---

## 8. Devon follow-through 3: the RFQ single-sport credit under date clustering (pass P14)

These are residuals of ln(P/A) against CLA-460's Dec 1–16 fit, for fills at 25x fair or more. Positive means a worse posted price. SE is across date means.

| Cell | Fills | Dates | Mean residual | Date mean (SE) |
|---|---|---|---|---|
| All ≥ 25x fair | 200 | 16 | +0.003 | −0.059 (0.075) |
| **Single sport** | 38 | 10 | −0.390 | **−0.412 (0.068)** |
| Multi-sport, ≤ 6 legs per game | 125 | 13 | −0.018 | −0.083 (0.065) |
| Multi-sport, > 6 legs per game | 37 | 10 | +0.477 | +0.480 (0.217) |
| Single, NBA only | 33 | 7 | −0.382 | −0.415 (0.089) |
| Single, NCAAB only | 4 | 2 | −0.507 | |
| Single, no Protected legs | 33 | 9 | −0.397 | −0.419 (0.075) |
| Single, 13–24 legs / 25+ legs | 10 / 27 | 5 / 8 | | −0.359 (0.075) / −0.459 (0.076) |
| Single, 25–99x / 100–399x / 400x+ fair | 8 / 10 / 20 | 7 / 7 / 7 | | −0.244 / −0.444 / −0.464 |
| Multi, Protected share 1–49% | 25 | 4 | +0.440 | +0.306 (0.133) |

- **Single-sport dates:** Dec 2, 4, 8, 10, 12, 16, 17, 18, 21 and 26. Every date mean is negative, from −0.14 to −0.88.
- **The out-of-sample dates** (Dec 17, 18, 21, 26; 13 fills) average −0.26.
- **The contrast with multi-sport unstacked tickets is −0.33 log points (t ≈ −3.5).** Part of it is in-sample, because the Dec 1–16 residuals were fitted on the same fills, and the h2 part alone rests on 4 dates.
- **Confound:** 33 of the 38 single-sport fills are NBA-only. In this sample "single sport" cannot be separated from "NBA-only", "fewer distinct games" or "no NCAAB/NHL legs". The credit is stable across Protected share, leg count and fair multiple, which rules out those three.

**Why this matters for hit rate, not just payout.** With the fit, posted multiple = 1.718 · F^0.797, where F is the fair multiple. With a single-sport credit c, it is 1.718 · e^c · F^0.797. The table uses CLA-460's conservative split-half value, c = 0.25 (2.206 · F^0.797). The date-clustered contrast above (c = 0.33) would give a ratio of 1.51 instead of 1.37.

| Requested posted multiple | Fair multiple needed, mixed sports | Fair multiple needed, single sport | P(clean) ratio |
|---|---|---|---|
| 250x | 518x | 378x | 1.37 |
| 500x | 1,235x | 902x | 1.37 |
| 1,000x | 2,947x | 2,153x | 1.37 |

For the same posted multiple Blaine requests, a single-sport ticket needs c/0.797 ≈ 0.31 log points less fair multiple, which means fewer or safer legs. That is about 37% higher probability of the ticket cashing (51% at c = 0.33). Heavy same-game stacking (more than 6 legs per game) costs about 0.48 log points. That means 1.83x the fair multiple for the same posted target, or P(clean) divided by 1.83.

---

## 9. Dabble (pass P15)

Data: 753 graded Dabble legs from CLA-274 (Oct 21–Dec 25, 32 slates). 409 of them have a priced anchor.

| Model minus anchor | Legs | Slates | Hit | Model | Anchor | Brier model | Brier anchor |
|---|---|---|---|---|---|---|---|
| ≤ −2c (**passed by a model ranker**) | 79 | 20 | 69.6 | 60.9 | 66.9 | 0.21397 | **0.20319** |
| Agree (±2c) | 109 | 20 | 70.6 | 66.8 | 66.7 | 0.19788 | 0.19791 |
| +2 to +5c | 96 | 19 | 68.8 | 67.1 | 63.5 | 0.20667 | 0.20886 |
| ≥ +5c (**picked by a model ranker**) | 125 | 20 | 60.8 | 68.7 | 61.0 | 0.24443 | **0.23477** |
| Model ≥ 0.80, priced | 50 | 10 | 82.0 | 87.0 | 83.4 | 0.14330 | 0.13235 |

By sport (all 753): NBA 416 legs hit 63.5 (model 65.4); NHL 297 legs hit 63.0 (model 67.3); NFL 40 legs hit 67.5 (model 73.1).

A 16-leg Dabble slip ranked by model fills with the ≥ +5c legs, which hit 8 pp under the model's claim. Ranking by anchor puts in the ≤ −2c legs instead, which hit 2.7 pp *over* their anchor. **Rule (already CLA-274): rank Dabble's 16 legs by anchor (no-vig or mid), never by model.** Slips stay at exactly 16 legs, and NHL slates wait for the goalie and injury reports (about 2:30 PM PT).

---

## 10. Impact on the brief's priority areas

- **Protected star floors.** Every Kalshi ticket keeps Protected Picks, and every YES player prop stays `*PROT`.
  - The 96c Protected YES rule is still the only significant placed-leg pocket on unique legs (z −2.10). It is also the largest addressable near-miss: the D25 wave, 5 tickets and $138.70 of payout if held.
  - G5 also catches 60 Protected straddle legs (71.7 vs 78.4). Nothing here argues for a width haircut inside Protected.
- **Right-tail breakouts.** These legs are not in this sample's gap families. No finding.
- **Independent extreme tail-total and spread boosters.**
  - Tail-total NO legs sit mostly in the "none" bucket, which beats its anchor (z +2.09).
  - The 12 tail-total NO straddle legs hit 91.7% against 78.9.
  - Any G5 or R9 implementation must whitelist deliberate sub-80c boosters. Alt-spread NO straddle legs ran 68.4 vs 79.4 (19 legs), so they are not whitelisted.
- **Dabble 16-leg accuracy.** See §9: rank by anchor.
- **Combo multiplier efficiency.**
  - Use the CLA-460 fit to compute the fair multiple a requested posted multiple needs.
  - Prefer single-sport (in practice NBA-only) construction when Blaine's request allows it (1.37x P(clean) at the same posted multiple).
  - Never stack more than 6 legs in one game.
  - If a safer ceiling rung is at its exposure cap, switch to a different player. Do not move to a tighter rung.
- **Pre-bet and post-mortem auditing.**
  - Keep the G3 BLOCK.
  - Add G5 as a shadow WARN.
  - Drop the claim-ratio WARN.
  - Quote post-mortem excess at the anchor on unique legs.
  - Book cash-outs at realized revenue (CLA-465).

---

## 11. Specification

### 11.1 Leg features (schema `cla489.gap_leg.v2`, extends `cla460.gap_leg.v1`)

| Field | Definition |
|---|---|
| `p_anchor` | `(ask + bid)/2` when the placement quote class is TIGHT, WIDE_5_7C or WIDE_BID_BACKED (bid > 0.30); else the side ask |
| `anchor_src` | `"mid"` or `"ask"` |
| `width_c` | `round((ask − bid)·100)`; null if there is no bid |
| `floor_eff` | Blaine's requested probability floor. Else the tag floor (`_NN_`, `_NNX` or `_NN` at the end of the tag, with NN in 70, 75, …, 95). Else the placer default 0.80 |
| `G3_floor_on_proxy` | `ask < floor_eff − 0.001`. **BLOCK** (CLA-460; needs Blaine's yes as a code change) |
| `G5_floor_on_anchor` | `ask ≥ floor_eff − 0.001 AND p_anchor < floor_eff − 0.001 AND cls ∉ BOOSTER_WHITELIST`. **Shadow WARN**: the leg does not meet the floor at the house probability. Remedy: swap in a different leg (a different player, or a safer rung) that clears the floor on the anchor. Never move a player to a tighter rung |
| `BOOSTER_WHITELIST` | `{TAIL_TOTAL_NO}` when the leg was added as a vetted booster (goalie, xG and referee filters passed) |
| `G2_model_over_2c` | `p_model − p_anchor ≥ 0.0199`. A flag: the model edge does not count |
| `G4_prot_lt96_ref` | Protected YES with an ask under 0.96 (existing rule) |

### 11.2 Ticket audit (schema `cla489.gap_ticket.v2`)

```
p_clean_anchor     = Π p_anchor
exp_misses_anchor  = Σ (1 − p_anchor)
fair_multiple F    = 1 / Π ask
n_sports, max_legs_per_game
lm_pred            = 0                                        if F < 25
                   = −0.541 + 0.203·ln F                       (live-candidate fit)
                     − c_single·[n_sports == 1] + 0.48·[max_legs_per_game > 6]   (shadow terms)
                     c_single = 0.25 (conservative, CLA-460 split halves); 0.33 = CLA-489 date-clustered contrast
posted_pred        = F · exp(−lm_pred)
fair_needed(T)     = solve F·exp(−lm_pred(F)) = T  (closed form: F = (T / exp(0.541 + c))^(1/0.797),
                     c = c_single·single − 0.48·stack)
model_claim_ratio  = Π p_model / Π p_anchor     (display only; CLA-489 rejected it as a WARN)
verdict:
  BLOCK if any leg G3
  WARN  if any leg G4, or any leg G5 (shadow), or max_legs_per_game > 6
  PASS  otherwise
```

### 11.3 Pre-bet hook pseudocode (read-only, shadow)

```
for ticket in candidate_tickets:
    rows = [leg_row(l, live_quote(l), floor_eff) for l in ticket.legs]
    if any(r.G3): verdict = BLOCK
    g5 = [r for r in rows if r.G5]
    for r in g5:
        alt = best_alternative(r.game, r.cls, exclude_players=ticket.players,
                               rule="p_anchor >= floor_eff and ask >= floor_eff",
                               rank_by="p_anchor")          # switch player, never a tighter rung
        log_shadow(r, alt)
    t = ticket_row(rows)
    log_shadow(t)              # never mutates or sends an order
    print p_clean_anchor, posted_pred vs requested multiple, fair_needed(requested), g5 count
```

### 11.4 Prototype

`CLA-489_scripts/cla489_followthrough_audit.py` has modes `legs`, `tickets`, `fair-needed` and `rfq-cells`. It is standard-library Python, read-only on JSONL, and writes only beside itself. It was **not executed**: `python3` is not available in this runner (worker constraint). The parity target is `shadow_cla489_dec26_legs.jsonl`:

- 1,548 rows, 34 tickets, 395 unique legs.
- G2 marks 231 rows, G3 88, G4 690 and G5 39.
- G5 unique legs: 27, hitting 88.9 against an 83.4 anchor.

**G3 differs from CLA-460.** CLA-460 counted 48 rows; this file counts 88 because untagged tickets now default to the 0.80 floor. The extra 40 are deliberately sub-80c legs on tickets with no floor tag. In production, G3 must use the floor Blaine actually requested, not the placer default, or it will BLOCK intended boosters.

### 11.5 Promotion criteria

| Candidate | Status | Promotion requires |
|---|---|---|
| G3 floor-on-proxy BLOCK | Bug fix (CLA-460) | Blaine's yes; it is a placer or gate code change |
| **G5 floor-on-anchor WARN** | Shadow. Placed z −1.84 on unique legs, date t −2.5 on 13 dates, 10 of 13 dates negative; Dec 26 +5.5 pp (27 legs) | Forward: ≥ 300 new unique G5-flagged legs on ≥ 10 new dates, hit − anchor ≤ −3 pp with date-clustered t ≤ −3.0, and the universe straddle control still at the mid (\|z\| < 2). Then Blaine's yes |
| `model_claim_ratio` WARN | **Rejected** (flat excess per leg across buckets) | n/a |
| Wide-quote bid anchor | **Rejected** (universe mid beats bid at 5–7c; the placed gap is selection) | n/a |
| RFQ single-sport credit (−0.25 conservative; −0.33 contrast) | Shadow. t ≈ −3.5 (partly in-sample), 10 of 10 dates; confounded with NBA-only | ≥ 60 new fills including ≥ 15 single-sport non-NBA or multi-sport NBA-heavy fills to break the confound; MAE cut ≥ 0.03 with t ≥ 3. Use it in research targeting now; any placer change needs Blaine's yes |
| RFQ stacking penalty (+0.48) | Shadow (SE 0.217) | Same fill test |
| NHL points NO-ceiling lead | Shadow (z 2.01 on 107 games) | ≥ 600 new two-sided NHL legs on new dates, t ≥ 3.0, holdout opened only by Blaine |
| "Do not re-gate on late drift" | Descriptive (51 legs) | No rule change; it argues *against* adding one |

---

## 12. Multiple-testing ledger

This brief tested **12 decision rules or versions**:

- 4 claim-ratio buckets (counted as 1 rule)
- R9, R10, R11, R12, R13, R14 (6), with R6 recomputed as a reference
- The G5 Dec 26 forward check (1)
- The wide-quote bid anchor (1)
- The RFQ single-sport credit with confound splits (1) and the stacking term (1)
- The Dabble model-vs-anchor ranking (1)

Descriptive tables (attribution, calibration bins, closing drift, NHL weeks and the RFQ sub-cells) add about 40 more cells. None of the 12 rules reaches a forward t of 3.0. The ledger rows are in `CLA-489_scripts/multiple_testing_ledger.jsonl`. Including CLA-460's 26 versions, this gap-context line of work stands at 38 tested versions.

---

## 13. Limits

- **G5 stops short of the bar.** Its evidence is −1.84 z on 222 unique legs, and the Dec 26 forward day contradicts it. The straddle set overlaps heavily with wide quotes (102 of 222), so G5 and the CLA-453 width rule are not independent.
- **The model fields are censored.** `cp` is often clipped to the ask, `p_engine` is ask-capped, and raw `mp` exists only for Dec 3–16. Model-based buckets (claim ratio, F3) are therefore lower bounds on disagreement.
- **Tracker coverage.** The tracker universe covers NBA props, NCAAB games and NHL player points only. NFL placed legs and Protected markets have no universe twin.
- **Close quotes.** These exist for 2,621 of 4,751 placed unique legs. Protected markets are not in the tracker.
- **RFQ.** The fit's h1 residuals are in-sample. Single-sport fills come from 10 dates, mostly NBA-only. The table has no per-leg quote times.
- **Dabble.** The graded legs end Dec 25 and only 409 are priced. No new Dabble slips were graded here.
- **Prototype.** The Python prototype was not run; the jq programs in the README are the reference.

## 14. Files (all under `research/claude_architect/reports/CLA-489_scripts/`)

- `README.md`: every program verbatim, with check values and traps.
- `close489.jsonl`: last pre-tip tracker quote per placed leg.
- `legs489_close.jsonl`: 2,621 placed unique legs joined to their close quotes.
- `shadow_cla489_dec26_legs.jsonl`: schema `cla489.gap_leg.v2` for Dec 26.
- `cla489_followthrough_audit.py`: prototype (not executed).
- `multiple_testing_ledger.jsonl`.
