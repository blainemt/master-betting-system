# CLA-388 — Leg-selection rules: "2. Top actionable discoveries across the harvest"

Written December 27, 2026, from 8:58 PM PT, by Claude Architect (worker 7). Research, spec and prototype only. No bets, RFQs, databases, production code, daemons, commits or pushes. No result for a game dated December 27, 2026 or later was opened.

Topic source: section 2 of `research/discovery/reddit_alpha/catalog.md` (lines 56–96). It is a 35-row index of Reddit threads, and it contains no single hypothesis. Two earlier briefs worked on the same table:

- **CLA-200 (walk-forward validation)** scored every row and rejected each one as a leg selector.
- **CLA-290 (implementation prototype)** turned the surviving method rules into a leg card, an anchor scorer, a selection-audit gate, a ticket audit and a 16-leg ranker.

This brief turns those results, plus four new checks, into explicit rules for Kalshi protected combos (100x, 250x, 500x and 1,000x ladders) and Dabble 16-leg slips. The rules cover inclusion thresholds, vetoes, exposure caps, independence requirements and promotion criteria. Programs P1–P9 and their check values are in `research/claude_architect/reports/CLA-388_scripts/README.md`.

## Executive summary

1. **No catalog row adds a leg, sets a leg's probability or vetoes a leg on a live ticket.** The core-six rows were already rejected (CLA-200, CLA-199/289, CLA-194/195/285/383). The rows on soccer, tennis and Bitcoin are out of scope. The table's value is its method lessons, and they are the backbone of the rules below:
   - the market mid is the leg probability;
   - any feature must be timestamped before the quote (the leakage audit in row 4);
   - cells picked from a back-test do not repeat forward;
   - score on log loss or Brier, never on back-test ROI (row 10).
2. **New check N1 — isotonic calibration (row 8) does not beat the mid.** This was a walk-forward fit with pool-adjacent-violators on all earlier tight legs, scored on 10,544 forward legs at mid ≥ 0.85 (Dec 10–26). Brier differences against the mid, in units of ×10⁻⁴:
   - **Isotonic on the mid:** +0.47 (SE 0.57). It ties the mid in both halves.
   - **Isotonic on the production `cal_p`:** +11.35 (SE 3.27). It is worse, and most of the gap is NCAAB (+26.3, SE 4.7). On NBA it ties (+0.06, SE 0.91).
   - **Rule K1:** the leg probability of record stays the two-sided mid on a tight quote, with no recalibration layer.
3. **New check N2 — "bet only on model–market consensus" (row 4) adds nothing.**
   - Legs where both the mid and `cal_p` are ≥ 0.90 hit +0.1 ± 0.2 pp against the mid (7,971 legs). Legs with mid ≥ 0.90 and `cal_p` < 0.90 hit +0.5 ± 0.5 (1,411). Consensus is not an admission rule.
   - One by-product is kept as a shadow flag, MODEL_DISAGREE. On NBA and NHL legs where `cal_p` sits more than 1 pp under the mid, hits ran −4.4 ± 2.7 pp against the mid (155 legs; both halves negative, −6.0 and −3.1). The deficit sits on player NO ceilings (−8.4 on 80 legs; YES −0.2 on 75), which are already banned on tickets.
4. **New check N3 — tracked band table with realised κ.** Multiplier per unit of miss risk is best at 85–94c and poorest at 96c+ on standard contracts:
   - κ is about 0.85–1.11 at 85–94c;
   - κ is 0.52 on NBA NO at 96–98c and 0.54 on NCAAB game legs at 98c+.

   This repeats CLA-357, CLA-361 and CLA-374. **Rule K2:** admit line legs at mid 0.85–0.97, and veto 98c+.
5. **New check N4 — placed line legs outside NCAAB: tail-total NO is the only line class above its ask.**
   - **Total NO:** 128 legs hit 93.8% against an 87.3c ask, +6.4 ± 1.8 pp, over 9 dates. Both halves are positive (+4.7 and +7.1).
   - **Spreads:** −4.6 ± 3.3 pp (145 legs), and −7.6 ± 3.5 pp at 80–85c.
   - **Total YES (overs):** −1.4 ± 4.3 pp (88 legs).

   This is the third look at overlapping data (CLA-364 +4.1, CLA-381 +7.8), so it does not count as three confirmations. **Rule B1:** tail boosters go on the NO side of the high total only. Spreads rank behind totals. TAIL_NO_PRIORITY stays a shadow lead until a forward test reaches t ≥ 3.0.
6. **The ladders lose money in expectation whatever the legs, and bad legs make it much worse.** All figures are for a $2.50 stake (§6.1):
   - **100x:** a compliant ticket needs about 49 legs. It wins 0.41% of the time and is worth −$1.49.
   - **100x with sub-96c `*PROT` floors:** swapping eight 97c `*PROT` floors for 93.5c ones cuts P(win) to 0.23% (−$1.93).
   - **100x with spread filler:** 82c spread fillers cut it to 0.15% (−$2.13).
   - **250x / 500x / 1,000x:** 59, 68 and 78 legs; P(win) 0.13%, 0.046% and 0.014%. Most evening pools cannot fill these rungs under the caps (CLA-377, CLA-374).
7. **Dabble (§6.4).** Sixteen legs ranked by probability at a mean of 94.5% give P(16 of 16) = 39.3%. Swapping three of them for "model beats market" legs at their realised 65.3% cuts that to 14.0%.
8. **Multiple-testing ledger: 16 new looks in this brief, 0 promotions (§10).** Two shadow flags (MODEL_DISAGREE, TAIL_NO_PRIORITY) and one proposed shadow veto (SPREAD_LT90) go to forward tests on the sealed holdout from December 27 onward, once Blaine releases it.

## 1. Scope, inputs and safety

**Sports.** Rules apply to NBA, NFL, NHL, NCAAB, NCAAF and MLB only.

- Catalog rows on soccer (5–8), tennis (32) and Bitcoin (17) are not used. Their methods are tested on our own legs where they generalise (row 8 → N1).
- NCAAB is scored for research but is never eligible for a live ticket (the standing CBB exclusion; `fast_parlay_placer.py` and `prewarm_pool.py` exclude it by default).
- MLB is out of season. MLB rows (1, 2, 18–25) are deferred to forward tests in the 2027 season.

**Inputs, all read-only extracts saved by earlier briefs. No database was read.**

| File | Rows | Dates | Used for |
|---|---|---|---|
| `CLA-290_scripts/legs_shadow.jsonl` | 22,573 tracked Kalshi legs asked at 80c+ | Dec 3–26 | N1, N2, N3: mid, ask, width, production `cal_p`, result, class |
| `CLA-359_scripts/placed_legs_d26.jsonl` | 10,217 settled placed contracts × side | to Dec 26 | N4: placed line legs outside NCAAB, Dec 1–26 |
| Sibling reports and memory notes (CLA-200, 290, 357, 361–364, 369, 374, 377, 380–386) | — | — | Rules that are cited, not re-derived |

**Method.**

- "Tight" means a quote with a bid and a width under 5c (CLA-125).
- Walk-forward: N1 fits only on dates before the scored date, with 7 burn-in dates and then 15 test dates.
- N2–N4 fit nothing. They apply fixed bands, so every row is out of sample for the rule. The sample was still seen by earlier briefs, which is why §10 counts looks.
- Standard errors are clustered by slate date.
- `python3` was refused in this runner. Every number comes from single-line `jq` programs (P1–P9). The Python in §7 is a specification and has not been executed.

## 2. The 35 rows, reduced to rule outcomes

| Row(s) | Discovery | Best evidence on our legs | Rule outcome |
|---|---|---|---|
| 1 | BUM / CALL / SELL umpire skill (MLB) | CLA-199 rejected; CLA-289: BUM null against the mid | MLB 2027: display only on K and tail-total legs. Forward test F5 |
| 2 | ABS challenge EV | No Kalshi leg market | None |
| 3 | NBA crew-chief O/U tendencies | CLA-200: four seasons, chief-season spread 3.49 against 3.58 from noise, year-over-year r −0.24; P(residual ≥ +20) flat by crew third | **No crew veto or admission.** The live `NBA_FAST_PACE_Z` veto has no support and stays an owner review item (CLA-200) |
| 3 (NHL/NFL analogue) | Crew penalty rate on tail totals | CLA-148/156/238/246: null | Display only on NHL NO Over 9.5. Not a veto |
| 4 | NFL XGBoost ensemble; leakage audit; "top-3 consensus" | N2: consensus +0.1 ± 0.2 | **Audit rule A3** (every feature as-of ≤ quote time). No consensus admission |
| 9 | NBA rolling windows, positional splits, scrub NBA Cup | CLA-200: positional defence null (pass-through −0.20 ± 0.22); Cup scrub rejected | None |
| 10 | Optimise log loss, not ROI; date-cut replay | Already our method | **Promotion rule P1:** score on Brier and log loss |
| 11–14 | ~1,000 NN configs failed; 15M odds, no edge; Polymarket and LLMs failed | Consistent with CLA-290 F1 (mid beats every learned map) | Supports K1 (mid as probability) |
| 15 | Selling 1–10c longshots; makers +1.9% | CLA-200: at 90c+, taker −0.8 pp; maker gain not real (CLA-194: filled bids hit 1.8 pp less) | **Never buy under 85c on a ladder (K2). Score fills at the mid, never at the fill price (A6)** |
| 16, 33 | Cross-venue prices; Pinnacle power devig | CLA-195/285/383: book gap is not a veto; close-line lift is look-ahead; CLA-188: power devig calibrates on book prices | Book price is the anchor **only** for a Dabble leg with no Kalshi twin (D2) |
| 18–25 | MLB pitcher suppression, deception, fatigue, bullpen, pitch sim | Off-season; no December MLB Kalshi legs | Deferred (F5) |
| 26–27 | NBA TRV+, PRISM impact | CLA-330/348/349: usage and creation tiers null | Display only |
| 28 | NCAAB C-ARC | NCAAB is not live-eligible | Research only |
| 29 | Shrink early-season NFL ratings | Not active in late December | None |
| 30 | NFL OT Monte Carlo | Tail totals: 7 of 7 NFL total NO placed legs hit (n too small) | Covered by B1 |
| 34 | CLV grading | CLA-098: CLV biased in our ledger | Post-mortem display only. The grade is Brier against the mid (A7) |
| 35, 24, 31 | Data tooling | — | None |
| 5–8, 17, 32 | Soccer, Bitcoin, tennis | Out of scope | Method of row 8 tested as N1 |

## 3. New checks in this brief

### 3.1 N1 — Walk-forward isotonic calibration (row 8; P1, P2)

**Fit.**

- For each test date from the 8th tracked date onward, all tight legs dated earlier are binned at 0.5c on the input probability (the mid, or `cal_p`).
- Bins are merged by pool-adjacent-violators into a non-decreasing step function.
- The step function is applied to the test date's legs at mid ≥ 0.85 and capped at 0.995.
- Nothing is tuned.

**Table 1 — Brier against the mid, forward legs Dec 10–26 (×10⁻⁴, SE by date)**

| Subset | Legs | Dates | Hit | Mid | Isotonic(mid) | Isotonic(`cal_p`) | Raw `cal_p` |
|---|---|---|---|---|---|---|---|
| All | 10,544 | 15 | 91.9 | 91.4 | +0.47 (0.57) | +11.35 (3.27) | +22.23 (5.80) |
| NBA | 5,418 | 12 | 91.1 | 90.6 | +0.50 (0.97) | +0.06 (0.91) | −0.18 (0.96) |
| NHL | 601 | 8 | 92.5 | 90.0 | −1.71 (2.37) | +0.70 (2.77) | −2.62 (2.81) |
| NCAAB | 4,525 | 13 | 92.8 | 92.6 | +0.73 (1.18) | +26.28 (4.66) | +52.36 (6.23) |
| Standard YES props | 1,625 | 12 | 90.5 | 89.8 | +0.37 (1.36) | −1.52 (1.47) | −0.26 (1.59) |
| Player NO ceilings | 4,394 | 12 | 91.5 | 90.8 | +0.25 (1.10) | +0.73 (0.96) | −0.49 (1.00) |
| Mid ≥ 0.90 | 6,604 | 15 | 94.3 | 93.8 | +0.63 (0.62) | +12.21 (3.74) | +22.23 (5.45) |
| Dec 10–17 / Dec 18–26 | 5,248 / 5,296 | 8 / 7 | 92.0 / 91.8 | 91.3 / 91.5 | +0.65 / +0.30 | +12.63 / +10.08 | +24.25 / +20.22 |

**Reading.**

- Recalibrating the mid adds estimation noise and no information, in every subset and both halves. It joins CLA-290's as-of band map (+1.00 ± 0.39) on the rejected list.
- Isotonic does fix most of `cal_p`'s NCAAB miscalibration: +52 becomes +26. But the result is still far worse than the mid, and on NBA, NHL and props it only ties. A calibrated model is no better than the market here. Row 8's "calibration-first" lesson is right; the thing to calibrate against is the mid.
- On NHL, every probability runs about 2.5 pp under the hit rate (601 legs, 8 dates). This is the same NHL pattern CLA-290 saw, and Dec 26 again carries much of it. It is shown, not acted on.

### 3.2 N2 — Model–market consensus (row 4; P3, P9)

Fixed bands of `cal_p − mid`, at tight mid ≥ 0.85, Dec 3–26. Values are hit − mid in pp ± date-clustered SE.

| `cal_p − mid` | Legs | Hit − mid | Dec 3–14 | Dec 15–26 | NBA | NCAAB | NHL |
|---|---|---|---|---|---|---|---|
| < −3 pp | 2,579 | +0.4 ± 0.5 | +0.2 | +0.7 | (3 legs) | +0.4 (2,575) | (1) |
| −3 to −1 | 990 | −1.7 ± 0.8 | −0.7 | −3.1 | −3.0 ± 2.6 (143) | −1.1 ± 1.0 (835) | (12 legs, 8 of 12 hit) |
| −1 to +1 | 7,404 | +0.5 ± 0.3 | 0.0 | +1.1 | +0.5 (5,410) | +0.4 (1,575) | +1.1 (419) |
| +1 to +3 | 2,705 | +0.4 ± 0.7 | +0.6 | 0.0 | +1.4 (1,064) | −0.7 (1,016) | +0.2 (625) |
| > +3 | 1,297 | +0.2 ± 0.9 | +0.8 | −0.6 | — | +0.1 (1,266) | +4.1 (31) |

| Consensus rule | Legs | Hit − mid |
|---|---|---|
| Mid ≥ 0.90 and `cal_p` ≥ 0.90 | 7,971 | +0.1 ± 0.2 |
| Mid ≥ 0.90 and `cal_p` < 0.90 | 1,411 | +0.5 ± 0.5 |
| The same two, outside NCAAB | 4,086 / 62 | +0.2 ± 0.4 / 0.0 ± 3.4 |
| **MODEL_DISAGREE: outside NCAAB, `cal_p` < mid − 1 pp** | **155** | **−4.4 ± 2.7** (halves −6.0 / −3.1; YES −0.2 on 75, NO −8.4 on 80) |
| Outside NCAAB, the rest | 7,553 | +0.7 ± 0.3 |

**Reading.**

- Requiring the model to agree removes 1,411 legs that hit at their mid. Consensus is not an admission rule.
- The pattern across bands is not monotone. Legs where the model is far below the mid are fine; legs where it is slightly below are worst. So there is no monotone edge rule.
- Outside NCAAB, MODEL_DISAGREE matches CLA-382's −7.7 on 107 legs, which used a different cut (`cal_p` 2c or more under the ask). It is a **shadow flag** at z ≈ −1.6, and the deficit sits on player NO ceilings, which are already banned on live tickets. On YES legs it is −0.2. Nothing changes on a live ticket.

### 3.3 N3 — Tracked band table by class with realised κ (P4)

κ_real = mean ln(ask) ÷ ln(hit rate). κ > 1 means the leg returns more multiplier than it costs in real misses. Cells have n ≥ 25, tight quotes, Dec 3–26. The tracked panel has no `*PROT` series: "standard YES" is the unprotected contract.

| Class, sport | 85–90c | 90–94c | 94–96c | 96–98c | 98c+ |
|---|---|---|---|---|---|
| Standard YES, NBA | +2.0 ± 1.1, κ 1.11 (1,077) | 0.0 ± 0.7, κ 0.90 (692) | −1.0 ± 2.0, κ 0.71 (141) | +1.7 ± 1.9, κ 1.37 (57) | — |
| NO ceiling, NBA | +0.7 ± 0.5, κ 0.99 (1,933) | +0.8 ± 0.6, κ 0.99 (1,569) | −0.4 ± 0.9, κ 0.76 (628) | −1.1 ± 1.0, κ 0.52 (484) | 35 of 35 |
| NO ceiling, NHL | −0.1 ± 1.8, κ 0.93 (549) | +0.8 ± 1.5, κ 0.98 (438) | +0.9 ± 2.5, κ 0.96 (85) | — | — |
| Game legs, NCAAB (research only) | −0.4 ± 0.6, κ 0.88 (2,033) | 0.0 ± 0.7, κ 0.85 (2,267) | −0.4 ± 0.7, κ 0.73 (1,031) | +0.9 ± 0.4, κ 0.88 (1,502) | 0.0 ± 0.6, κ 0.54 (434) |

**Reading.**

- Every cell sits within about 2 pp of its mid. Bands do not change calibration; they change multiplier efficiency.
- At 85–94c a leg buys close to one unit of multiplier per unit of miss risk. At 94c+ on standard contracts the leg wastes multiplier, which is CLA-374's waste w ≈ 0.5 at 95c and ≈ 0.9 at 98c+.
- This backs K2: a ladder ticket should use as few legs as possible at 85–94c, plus the protected and booster anchors, rather than many 98c "locks".

### 3.4 N4 — Placed line legs outside NCAAB (P5, P6)

Placed legs on NBA, NFL, NHL, NCAAF and MLB, asked at 80c+, Dec 1–26. Values are hit − ask in pp ± date-clustered SE. The placed table carries an ask but no bid; CLA-290 showed that ask − 1c ties the mid.

| Kind, side | Legs | Dates | Ask | Hit | Hit − ask | Dec 1–17 | Dec 18–26 | Ask ≥ 90c |
|---|---|---|---|---|---|---|---|---|
| **Total NO (booster side)** | **128** | 9 | 87.3 | **93.8** | **+6.4 ± 1.8** | +4.7 (36) | +7.1 (92) | +5.5 ± 2.3 (45) |
| Total YES (over side) | 88 | 9 | 86.6 | 85.2 | −1.4 ± 4.3 | (4 legs) | −1.1 (84) | −5.1 ± 6.2 (23) |
| Spreads (both sides) | 145 | 10 | 86.0 | 81.4 | −4.6 ± 3.3 | +5.9 (20) | −6.3 (125) | +0.3 ± 4.4 (28) |
| Game YES (moneyline) | 11 | 5 | 85.5 | 90.9 | +5.5 ± 6.1 | | | |

By sport: total NO is NBA 85 legs (+6.4 ± 2.3), NHL 35 (+5.1 ± 3.5) and NFL 7 of 7. Spreads by ask band: 80–85c −7.6 ± 3.5 (62); 85–90c −3.7 ± 4.4 (55); 90–94c +3.6 ± 3.3 (22). Spread NO is NBA −3.5 ± 5.5 (92) and NHL −10.0 ± 12.3 (31).

**Reading.**

- The total NO effect is z ≈ 3.6 by date and positive in both halves. It is still in-sample: it is the class the standing order already prefers (vetted extreme tail totals), and CLA-364 and CLA-381 looked at overlapping legs.
- The placed asks are protected-ticket placement asks, not pre-game closes. The effect may partly reflect Kalshi's YES-taker premium on overs (row 15's mechanism), which would be real and persistent. The forward test decides.
- Spreads lose in the second half and under 90c. Total YES legs never beat their ask. Neither class is a booster.

## 4. The rule set

Status labels:

- **IN FORCE** = already a standing order or already in the placer and audit.
- **PROPOSED** = needs Blaine's yes before it touches live tickets.
- **SHADOW** = a logged flag with $0 at stake, plus a forward test.

### 4.1 Leg probability of record

| ID | Rule | Status | Basis |
|---|---|---|---|
| K1 | `p = mid` of a tight quote (bid present, width < 5c). With no bid but an ask: `p = ask − 0.01` for audit and ledger rows only, never for admission. A quote 5c or wider gets `p = null` and cannot be admitted | PROPOSED (CLA-290 defect fix 2) | N1; CLA-290 F1 (ask − 1c ties the mid, +0.25 ± 0.28); CLA-125 (wide quotes overstate) |
| K1a | `*PROT` YES under 96c: `p_fair = p − 0.06` in ticket math | PROPOSED | CLA-290 F3 (−4.3 pp becomes +1.4 with the haircut) |
| K1b | No recalibration layer, ask-band map, isotonic or `min(cal_p, mid)` sets `p` | PROPOSED | N1 (+0.47 / +11.35); CLA-290 F2 |
| K1c | `cal_p` is logged. It never admits, ranks or vetoes on its own | PROPOSED | N2 (consensus null); CLA-382 (`cal_p` within 2c of the ask on 97.8% of legs) |

### 4.2 Inclusion thresholds for Kalshi ladders

A leg is admissible if **all** of the following hold:

| ID | Threshold | Status |
|---|---|---|
| K2.1 | Sport in {NBA, NFL, NHL, NCAAF, MLB}. NCAAB, soccer, tennis, UFC and everything else are inadmissible | IN FORCE |
| K2.2 | Pregame, with a verified start time later than the quote; no in-play legs (CLA-375) | IN FORCE |
| K2.3 | Tight quote (K1) | PROPOSED (CLA-363 vetoes width > 5c walk-forward) |
| K2.4 | **Line legs** (moneyline winning side, tail-total NO, alt spread): 0.85 ≤ mid ≤ 0.97 | PROPOSED (N3, CLA-357/361/374) |
| K2.5 | **`*PROT` YES player floors**: `*PROT` series only; ask ≥ 0.96 and ask ≤ 0.97; mid ≥ 0.955 | IN FORCE for `*PROT`; the 96c line is PROPOSED (CLA-383 P7: 92 of 92 at 96c+; 85–96c −3.0 to −9.2 in every band) |
| K2.6 | Standard (unprotected) YES player prop: never; re-route to `*PROT` (`placement_series`) | IN FORCE |
| K2.7 | Player NO ceiling: never on a live ticket | IN FORCE |
| K2.8 | 98c+ on any class: vetoed | PROPOSED (CLA-363; waste ≈ 0.9) |
| K2.9 | Worst acceptable ask: `w = ln(ask/p) / ln(1/ask) ≤ 0.20`, raised to 0.35 for `*PROT` 96c+ and tail NO legs. That is fair + 1c up to 92c and the fair cent itself at 94c+ | PROPOSED (CLA-381) |
| K2.10 | Probability floor: `p_fair ≥` Blaine's requested floor (for example 0.85 or 0.90), checked against `p_fair`, not the ask | IN FORCE (runbook: check his floor against leg probabilities) |

### 4.3 Vetoes (hard blocks in the pre-bet audit)

| ID | Veto | Evidence |
|---|---|---|
| V1 | Any YES player prop not on a `*PROT` series | Standing order; CLA-290 F8 compliance counter |
| V2 | `*PROT` YES under 96c | Placed −3.0 to −9.2 pp in every band under 96c (n 684, CLA-383 P7); CLA-359 forward z −2.8 |
| V3 | NCAAB leg, or any sport outside the six | Standing order |
| V4 | Player NO ceiling (including "safer" ceiling rungs) | Standing order: no ceiling traps |
| V5 | A tighter rung on a player whose safer rung is at cap. **Switch player** | Standing order; CLA-306, CLA-305 (safest rung +14.6 pp) |
| V6 | Quote width ≥ 5c, or no bid at admission | CLA-125, CLA-363 |
| V7 | 98c+ | N3, CLA-363, CLA-374 |
| V8 | Anti-aligned same-game pair (for example team A ML YES with team A's opponent on an alt spread; an over and an under on one game) | CLA-380: only anti-aligned pairs cost |
| V9 | Feature or flag with any input timestamp after the quote time (row 4 leakage rule) | CLA-383 (book close lift vanishes at ≤ 30 min lag); CLA-285 |
| V10 | Tail-total leg on the **over** side used as a booster | N4: total YES −1.4 ± 4.3, −5.1 at 90c+ |

No veto may be relaxed to reach a rung (CLA-377 L1).

### 4.4 Exposure caps and independence requirements

| ID | Cap or requirement | Status | Basis |
|---|---|---|---|
| X1 | One leg per player per ticket (one rung only) | PROPOSED | CLA-362: same-entity double misses 3.8×; CLA-359 same-player dependence |
| X2 | At most 3 legs per game per ticket, and at most 2 line legs per game | PROPOSED | CLA-377 capacity basis; CLA-374 same-game line correlation 0.105–0.166 |
| X3 | NHL: at most 1 player leg per team per ticket | PROPOSED | CLA-385: same-team double misses 2.3× |
| X4 | Cross-game legs are treated as independent; same-game props as independent; same-game line legs carry ρ ≈ 0.1–0.17 in the audit's joint probability | IN AUDIT | CLA-087/374: cross-game 0; props 0.003–0.016 |
| X5 | Wave cap: a single leg in at most half the tickets of one wave (round down, minimum 1); a single player in at most half; each wave has a distinct `--label` | PROPOSED (design value) | CLA-293 wave duplicate exposure; runbook "vary players across tickets" |
| X6 | Exact-id duplicate check against open tickets before placement | IN FORCE | Runbook; CLA-293 |
| X7 | Flat dollar stakes per ticket at Blaine's requested amount; no conviction sizing | IN FORCE | CLA-194: top 5% of tickets by stake won 0 of 15 |

### 4.5 Ranking, fill order and the capacity gate per rung

| ID | Rule | Status |
|---|---|---|
| R1 | Fill order on Kalshi ladders: (a) `*PROT` YES 96–97c floors on stars, one per player; (b) moneyline winning-side legs; (c) tail-total NO boosters (B1); (d) remaining admitted line legs, ranked by κ = ln(ask) / ln(mid), highest first | PROPOSED (κ rank: CLA-382 reached 100x with P(win) 0.74% against 0.41% for mid rank on the Dec 27 seed; CLA-384 the same) |
| R2 | Capacity gate. Compute `C` = Σ ln(1/ask) over the best compliant legs under X1–X3. Build rung M only if `C ≥ ln F(M) + 0.5`, with F(100) = 140, F(250) = 400, F(500) = 1,000 and F(1,000) = 3,000 (CLA-369 RFQ map). ln F + 0.5 is 5.44, 6.49, 7.41 and 8.51 | PROPOSED (CLA-377 L1) |
| R3 | When a rung fails R2, report "rung not buildable" and the shortfall in ln units. Do not admit vetoed legs, and do not raise the per-game cap | PROPOSED |
| R4 | Stop adding legs once the posted multiplier reaches the rung. No 98c "lock" fillers (V7) | PROPOSED |

### 4.6 Boosters (independent extreme tail totals and spreads)

| ID | Rule | Status |
|---|---|---|
| B1 | Tail boosters are on the NO side of a high total ("NO Over X") at 0.85 ≤ mid ≤ 0.96. One per game. A same-game pair with a moneyline leg is allowed unless CLA-380's pair check marks it anti-aligned (V8) | PROPOSED; shadow TAIL_NO_PRIORITY (N4 +6.4 ± 1.8) |
| B2 | NHL NO Over 9.5: admit at ask ≤ 0.93 (2026-27 base rate P(total ≥ 10) = 7.5%, prior 0.925, CLA-364). Above 0.93, admit only when both starting goalies are confirmed after the 2:30 PM PT reports and neither is a backup. Crew penalty rate is display only | PROPOSED |
| B3 | Alt spreads: admissible at mid ≥ 0.85, ranked behind every tail NO leg. Shadow veto SPREAD_LT90 under 0.90 | SHADOW (N4: 80–85c −7.6 ± 3.5; 85–90c −3.7 ± 4.4) |
| B4 | Booster legs count toward X2 and X5 like any other leg | PROPOSED |

### 4.7 Dabble 16-leg slips

| ID | Rule | Status |
|---|---|---|
| D1 | Exactly 16 legs. With fewer than 16 admissible legs, write no slip (never 15 or 17) | IN FORCE |
| D2 | Leg probability: the mid of the Kalshi twin on the same line. With no twin, use the power-devigged two-sided sportsbook price (CLA-188). Twinned legs rank above untwinned legs at equal probability | PROPOSED |
| D3 | Rank by probability, never by edge or `cal_p` | PROPOSED (CLA-290 F7: 230 of 240 by mid against 208 by edge) |
| D4 | Floor: every leg p ≥ 0.90; prefer the top 16 by p | PROPOSED |
| D5 | One leg per player; at most 3 per game; at most 2 per team; NHL at most 1 player leg per team (X3) | PROPOSED |
| D6 | Safer rung capped → switch player (V5) | IN FORCE |
| D7 | NHL slates: finalize after the ~2:30 PM PT goalie and injury reports | IN FORCE |
| D8 | NCAAB legs excluded by default, matching the standing betting exclusion | PROPOSED (conservative reading) |
| D9 | Blaine places the slip himself. The output is a list, with $0 placed by any agent | IN FORCE |

### 4.8 Pre-bet audit (every ticket and slip)

| ID | Check | Fails the audit? |
|---|---|---|
| A1 | `prot_violations`, `ncaab_legs`, `no_ceiling_legs`, `out_of_scope_legs`, `wide_legs`, `ge98_legs`, `antialigned_pairs`, `dup_player_legs`, `per_game_over_cap` all 0 | Yes |
| A2 | Protected Picks enabled on the ticket | Yes |
| A3 | Every leg's flag and feature inputs carry an as-of timestamp ≤ the quote time | Yes |
| A4 | Display `expected_misses` = Σ(1 − `p_fair`), `p_ticket_fair` = Π `p_fair` (same-game line pairs adjusted by X4), `breakeven_mult`, `value_per_usd` | Display |
| A5 | Warn when `value_per_usd` < 0.85 | Display (CLA-290 F5) |
| A6 | Immutable pre-bet snapshot written; never `--skip-audit` on a live ticket | Yes |
| A7 | Shadow flags MODEL_DISAGREE, TAIL_NO_PRIORITY, SPREAD_LT90 logged | Display |

### 4.9 Post-mortem

- Grade each leg on result against `p_fair`. Grade the ticket on missed legs against `expected_misses`, and on all-legs-hit; never on the ledger's `ticket_won` flag, which counts cash-outs and protection payouts (CLA-098, CLA-290 F6).
- Brier against the mid is the grade. CLV is a display field (row 34; CLA-098).
- Every flag and rule is reported with its forward n, hit − `p_fair`, and a date-clustered SE.

## 5. Why each priority lands where it does

| Priority | Rules | What decides it |
|---|---|---|
| Protected star floors | K2.5, V1, V2, R1(a) | 96c+ `*PROT` YES 92 of 92 placed; every sub-96c band −3.0 to −9.2 pp |
| Right-tail breakouts | No admission rule | CLA-378: ladder breakouts are calibrated at the mid; there is no edge to select on, and YES breakout props under 96c are vetoed as `*PROT` |
| Extreme tail-total and spread boosters | B1–B4, V10 | N4: total NO +6.4 ± 1.8; spreads −4.6; overs −1.4 |
| Dabble 16-leg accuracy | D1–D9 | Ranking by mid beats ranking by edge by about 1.5 legs per slip |
| Combo multiplier efficiency | K2.4, K2.8, K2.9, R1(d), R2 | κ about 1 at 85–94c, 0.5 at 96c+; waste cap |
| Pre-bet and post-mortem auditing | A1–A7, §4.9 | Compliance counters; leakage timestamps; expected misses match fair values (CLA-290: 1,174 against 1,199) |

## 6. Worked examples

All probabilities below are true-hit estimates measured earlier:

- line legs and 96c+ `*PROT` legs: ask − 0.009 (CLA-103 and CLA-280: the ask runs about 0.9 pp above the hit rate at 85c+);
- `*PROT` at 93–96c: ask − 0.079 (CLA-383 P7);
- spreads at 80–85c: ask − 0.075 (N4).

Stakes are $2.50 per ticket. These are illustrations, not tickets.

### 6.1 Ladders (P7)

The anchor block on the 100x ticket is eight `*PROT` floors at 97c, six moneyline winners at 86c and eight tail-total NO legs at 88c. Fill is 90c line legs added until the fair multiple reaches F.

| Ticket | Legs | Fair multiple | P(win) | Expected misses | EV per $2.50 | Mean waste w̄ |
|---|---|---|---|---|---|---|
| **A: 100x, compliant** | 49 (27 fill) | 151× | 0.406% | 5.18 | −$1.49 | 0.20 |
| A′: the eight `*PROT` floors at 93.5c instead (true hit 85.6%) | 46 | 148× | 0.227% | 5.69 | −$1.93 | 0.32 |
| A″: fill with 82c spreads (true hit 74.5%) | 36 | 141× | 0.148% | 5.81 | −$2.13 | 0.41 |
| B: 250x (10 `*PROT` + 8 ML + 10 tail NO + 31 fill) | 59 | 427× | 0.130% | 6.25 | −$1.69 | 0.20 |
| C: 500x (same anchors + 40 fill) | 68 | 1,101× | 0.046% | 7.23 | −$1.93 | 0.24 |
| D: 1,000x (same anchors + 50 fill) | 78 | 3,157× | 0.014% | 8.32 | −$2.14 | 0.28 |

**Reading.**

- **Sub-96c `*PROT` floors (A′).** Using them looks harmless because each one is "93.5% to hit". It cuts P(win) by 44%, from 0.406% to 0.227%. This is V2 in dollars: −$0.44 per $2.50 ticket.
- **Cheap spread fillers (A″).** They reach the multiple in fewer legs, but they cut P(win) by 64%. Fewer legs is not the goal; the goal is more multiplier per unit of miss risk (κ). That is why R1 ranks by κ and K2.4 starts at 85c.
- **Capacity.** At three legs per game, ticket A needs at least 17 games and B needs 20. CLA-377 measured a compliant capacity of ln 6.08 on the Dec 27 morning pool at ≤ 3 per game. Against R2's bars (5.44, 6.49, 7.41 and 8.51), only the 100x rung passes; 250x falls short by 0.41. CLA-374's Dec 28 pool reached only 3.15× under the caps. R2 would have reported "250x/500x/1,000x not buildable" on both pools rather than relax V2 or X2.

### 6.2 Protected star floor with a capped safer rung

The pool offers Player A points `*PROT` at 20+ (ask 0.97, mid 0.965) and 25+ (ask 0.91). Player A's 20+ rung already appears in half the wave's tickets (X5 cap reached).

- Dropping to 25+ is blocked twice: V5 (a tighter rung on a capped player) and V2 (`*PROT` under 96c; its `p_fair` is 0.905 − 0.06 = 0.845).
- **Action: switch player.** Take Player B rebounds `*PROT` 8+ (ask 0.965, mid 0.96, width 1c). B is on a different team in a different game, which keeps X2 and X3 satisfied.
- If no other player has an admissible `*PROT` rung at 96c+, the slot is left empty and filled by a line leg under R1(d).

### 6.3 NHL tail-total booster

Two games are on the board after the 2:30 PM PT reports:

| Leg | Ask / mid | Goalies | Crew penalty rate | Decision |
|---|---|---|---|---|
| Game 1, NO Over 9.5 | 0.92 / 0.915 | both starters confirmed | above average | **Admit** (B2: ask ≤ 0.93). The crew rate is a display field, not a veto (row 3; CLA-148 and related) |
| Game 2, NO Over 9.5 | 0.95 / 0.945 | home backup starts | — | **Veto** (B2: above 0.93 and a backup goalie). The ask is 2.5 pp above the 0.925 base rate with nothing to justify it |
| Game 1, a second tail leg (NO Over 8.5) | — | — | — | Not taken: Game 1 already carries its one booster (B1) |

### 6.4 Dabble 16 (P8)

Sixteen legs, each with a Kalshi twin, ranked by mid with probabilities 0.97 down to 0.92 (mean 0.945):

| Slip | P(16 of 16) | P(≤ 1 miss) | Expected misses |
|---|---|---|---|
| Top 16 by mid (D3) | **39.3%** | 77.2% | 0.91 |
| Same, with legs 14–16 swapped for "model 3+ pp over the no-vig price" legs at their realised 65.3% (CLA-195/CLA-383) | 14.0% | 46.2% | 1.71 |

Swapping three legs on edge cuts the chance of a perfect slip by almost two-thirds. D3 forbids it. On an NHL slate, the 16 are fixed only after the goalie reports (D7). If a player's safer line is at cap, the next player by mid takes the slot (D6), never the same player's harder line.

## 7. Prototype (Python, standard library; specification, not executed)

```python
"""cla388_leg_rules — admission, ticket builder, audit and Dabble ranker (spec; unexecuted)."""
import math

CORE_LIVE = {"nba", "nfl", "nhl", "ncaaf", "mlb"}          # NCAAB is never live
F_MAP = {100: 140, 250: 400, 500: 1000, 1000: 3000}       # CLA-369 fair-multiple targets
PROT_HC, PROT_MIN_ASK = 0.06, 0.96

def leg_card(r):
    """r: dict with ticker, side, sport, series, game, team, player, ask, bid, start_ts, quote_ts, cal_p, feat_ts."""
    ask, bid = r.get("ask"), r.get("bid")
    width_c = None if (ask is None or bid is None) else round((ask - bid) * 100, 1)
    tight = width_c is not None and width_c < 5
    p = (ask + bid) / 2 if tight else None                  # K1: wide or one-sided -> no admission
    prop = not any(k in r["series"] for k in ("TOTAL", "SPREAD", "GAME"))
    prot = "PROT" in r["series"]
    kind = ("prot_floor" if prop and r["side"] == "yes" else
            "no_ceiling" if prop else
            "tail_total" if "TOTAL" in r["series"] else
            "alt_spread" if "SPREAD" in r["series"] else "game_line")
    p_fair = None if p is None else p - (PROT_HC if (prot and r["side"] == "yes" and p < PROT_MIN_ASK) else 0.0)
    flags = []
    if r.get("cal_p") is not None and p is not None and r["sport"] != "ncaab" and r["cal_p"] < p - 0.01:
        flags.append("MODEL_DISAGREE")                      # shadow (N2)
    if kind == "tail_total" and r["side"] == "no":
        flags.append("TAIL_NO_PRIORITY")                    # shadow (N4)
    if kind == "alt_spread" and p is not None and p < 0.90:
        flags.append("SPREAD_LT90")                         # shadow (B3)
    return dict(r, width_c=width_c, tight=tight, p=p, p_fair=p_fair, kind=kind, prop=prop, prot=prot,
                kappa=(math.log(ask) / math.log(p)) if (p and 0 < p < 1) else None, flags=flags)

def vetoes(c, floor):
    v = []
    if c["sport"] not in CORE_LIVE: v.append("V3_SCOPE")
    if not c["tight"]: v.append("V6_WIDE")
    if c["start_ts"] <= c["quote_ts"]: v.append("K2.2_NOT_PREGAME")
    if c.get("feat_ts") and c["feat_ts"] > c["quote_ts"]: v.append("V9_LOOKAHEAD")
    if c["kind"] == "no_ceiling": v.append("V4_NO_CEILING")
    if c["kind"] == "prot_floor" and not c["prot"]: v.append("V1_UNPROTECTED_YES")
    if c["ask"] is not None and c["ask"] >= 0.98: v.append("V7_GE98")
    if c["kind"] == "prot_floor" and c["prot"] and (c["ask"] < PROT_MIN_ASK or c["ask"] > 0.97): v.append("V2_PROT_BAND")
    if c["kind"] in ("tail_total", "alt_spread", "game_line") and c["p"] is not None and not (0.85 <= c["p"] <= 0.97):
        v.append("K2.4_LINE_BAND")
    if c["kind"] == "tail_total" and c["side"] == "yes": v.append("V10_OVER_BOOSTER")
    if c["p"] is not None and c["ask"] is not None:
        w = math.log(c["ask"] / c["p"]) / math.log(1 / c["ask"])
        wcap = 0.35 if (c["prot"] or (c["kind"] == "tail_total" and c["side"] == "no")) else 0.20
        if w > wcap: v.append("K2.9_WASTE")
    if c["p_fair"] is not None and c["p_fair"] < floor: v.append("K2.10_FLOOR")
    return v

def fill_rank(c):
    tier = {"prot_floor": 0, "game_line": 1, "tail_total": 2, "alt_spread": 3}[c["kind"]]
    return (tier, -(c["kappa"] or 0))                          # R1

def build_ticket(cands, rung, floor, wave_counts, wave_size, capped_players=frozenset()):
    """Greedy R1 fill under X1-X3/X5; returns (legs, status). Never relaxes a veto (R3)."""
    ok = [c for c in cands if not vetoes(c, floor)]
    target = math.log(F_MAP[rung])
    cap_leg = max(1, wave_size // 2)
    legs, per_game, per_game_line, per_team_nhl, players, ln_m = [], {}, {}, {}, set(), 0.0
    for c in sorted(ok, key=fill_rank):
        if ln_m >= target: break
        pl, g = c.get("player"), c["game"]
        if pl and (pl in players or pl in capped_players): continue          # X1, V5: switch player
        if wave_counts.get(c["ticker"] + ":" + c["side"], 0) >= cap_leg: continue   # X5
        if per_game.get(g, 0) >= 3: continue                                  # X2
        if not c["prop"] and per_game_line.get(g, 0) >= 2: continue          # X2
        if c["kind"] == "tail_total" and any(l["game"] == g and l["kind"] == "tail_total" for l in legs): continue  # B1
        if c["sport"] == "nhl" and pl and per_team_nhl.get(c["team"], 0) >= 1: continue  # X3
        legs.append(c); ln_m += -math.log(c["ask"])
        per_game[g] = per_game.get(g, 0) + 1
        if not c["prop"]: per_game_line[g] = per_game_line.get(g, 0) + 1
        if pl: players.add(pl)
        if c["sport"] == "nhl" and pl: per_team_nhl[c["team"]] = per_team_nhl.get(c["team"], 0) + 1
    need = target + 0.5                                                       # R2 margin, checked on the pool
    pool_cap = sum(-math.log(c["ask"]) for c in legs)
    if pool_cap < target:
        return [], {"status": "not_buildable", "short_ln": round(need - pool_cap, 3)}
    return legs, {"status": "ok", "ln_mult": round(ln_m, 3)}

def audit(legs, protected_picks_on):
    p_fair = math.prod(l["p_fair"] for l in legs)
    counts = {k: 0 for k in ("prot_violations", "ncaab_legs", "no_ceiling_legs", "wide_legs", "ge98_legs", "dup_player_legs")}
    seen = set()
    for l in legs:
        counts["prot_violations"] += int(l["kind"] == "prot_floor" and not l["prot"])
        counts["ncaab_legs"] += int(l["sport"] == "ncaab")
        counts["no_ceiling_legs"] += int(l["kind"] == "no_ceiling")
        counts["wide_legs"] += int(not l["tight"])
        counts["ge98_legs"] += int(l["ask"] >= 0.98)
        if l.get("player"):
            counts["dup_player_legs"] += int(l["player"] in seen); seen.add(l["player"])
    return {"schema": "cla388.ticket_audit.v1", **counts,
            "protected_picks_on": protected_picks_on,
            "audit_pass": protected_picks_on and not any(counts.values()),
            "p_ticket_fair": p_fair, "breakeven_mult": 1 / p_fair,
            "expected_misses": sum(1 - l["p_fair"] for l in legs),
            "stake_usd": 0.0, "acted_on": False}

def dabble16(cands, capped_players=frozenset()):
    """D1-D6: exactly 16, rank by probability (twinned first at equal p), floor 0.90."""
    pool = [c for c in cands if c["p"] is not None and c["p"] >= 0.90 and c["sport"] != "ncaab"]
    pool.sort(key=lambda c: (-c["p"], 0 if c.get("twin") else 1))
    out, players, per_game, per_team = [], set(), {}, {}
    for c in pool:
        pl, g, t = c["player"], c["game"], c.get("team")
        if pl in players or pl in capped_players: continue
        if per_game.get(g, 0) >= 3 or per_team.get(t, 0) >= (1 if c["sport"] == "nhl" else 2): continue
        out.append(c); players.add(pl)
        per_game[g] = per_game.get(g, 0) + 1; per_team[t] = per_team.get(t, 0) + 1
        if len(out) == 16: return out
    raise ValueError("short_pool: fewer than 16 admissible legs")
```

Known limits of the spec:

- `build_ticket` applies R2 to the legs it selected, not to the whole compliant pool. A production version should compute pool capacity first (CLA-377 schema) and report the shortfall before building.
- The same-game line correlation (X4) is not in `audit`'s product. Add a pairwise adjustment before using `p_ticket_fair` for anything but display.
- No unit tests were run. Suggested tests:
  - the A/A′/A″ tickets of §6.1 reproduce P7's P(win) to 1e-6;
  - the §6.2 case returns Player B;
  - a 15-leg pool raises in `dabble16`;
  - every veto fires on a one-leg fixture.

## 8. Shadow-output schemas

All rows are JSON Lines with `stake_usd: 0.0` and `acted_on: false`. Proposed path: `research/claude_architect/reports/CLA-388_scripts/shadow/{legs,tickets,slips}_YYYY-MM-DD.jsonl`. Nothing writes them today.

**`cla388.leg_rule.v1`** (one row per candidate leg per pre-bet pass)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `leg`, `slate_date`, `sport`, `series`, `side`, `game`, `team`, `player` | string | Identity (`leg` = `TICKER:side`) |
| `quote_ts`, `start_ts`, `feat_ts_max` | ISO time | Quote time, verified start, latest input timestamp of any flag |
| `ask`, `bid`, `mid`, `width_c` | number | Quote |
| `kind` | string | `prot_floor`, `no_ceiling`, `tail_total`, `alt_spread`, `game_line` |
| `p`, `p_fair`, `kappa`, `waste_w` | number or null | K1, K1a, R1, K2.9 |
| `cal_p` | number or null | Logged only (K1c) |
| `vetoes` | array of strings | IDs from §4.3 and K2 that fired |
| `admitted` | bool | `vetoes` is empty |
| `flags` | array of strings | `MODEL_DISAGREE`, `TAIL_NO_PRIORITY`, `SPREAD_LT90` |
| `placement_series` | string | `…PROT` for any YES player prop |
| `y` | 0/1/null | Filled by the post-mortem |
| `stake_usd`, `acted_on` | number, bool | 0.0, false |

**`cla388.ticket_audit.v1`** (one row per built or placed ticket)

| Field | Type | Meaning |
|---|---|---|
| `ticket_id`, `label`, `slate_date`, `rung` | string or int | Identity; `rung` ∈ {100, 250, 500, 1000} |
| `n_legs`, `legs` | int, array | Leg ids |
| `pool_capacity_ln`, `rung_need_ln`, `buildable` | number, number, bool | R2 |
| `prot_violations`, `ncaab_legs`, `no_ceiling_legs`, `wide_legs`, `ge98_legs`, `antialigned_pairs`, `dup_player_legs`, `per_game_over_cap`, `lookahead_legs` | int | A1, A3. All must be 0 |
| `protected_picks_on` | bool | A2 |
| `p_ticket_fair`, `breakeven_mult`, `expected_misses`, `value_per_usd` | number | A4 |
| `warn_value` | bool | A5 |
| `audit_pass` | bool | All A1–A3 checks clean |
| `n_missed`, `won_all_legs` | int, bool | Post-mortem |
| `stake_usd`, `acted_on` | number, bool | 0.0, false |

**`cla388.slip16.v1`** (one row per Dabble slip)

| Field | Type | Meaning |
|---|---|---|
| `slate_date`, `legs` (exactly 16), `players`, `games`, `teams` | — | D1, D5 |
| `twinned_legs`, `untwinned_legs` | int | D2 |
| `p_min`, `expected_hits`, `p_all16` | number | D4; Σ p; Π p |
| `skipped_capped_players` | array | D6 |
| `nhl_wait_ok` | bool | D7 |
| `stake_usd`, `acted_on` | number, bool | 0.0, false. Blaine places Dabble slips himself |

## 9. Promotion criteria and forward tests

Nothing here goes into live parlays, Dabble slips or live model code until Blaine has seen it and said yes. The holdout is every slate from December 27, 2026 onward. No stage has read it, and it stays sealed until Blaine releases it. Each test below is fixed now and counted in the ledger.

| Test | Item | Forward sample | Pass (all required) | Otherwise |
|---|---|---|---|---|
| F1 | K1 mid as probability (against isotonic and `cal_p`) | 3,000 tight legs at mid ≥ 0.85, 15+ dates | Isotonic(mid) not better than the mid by t ≥ 3.0; hit − mid within ±1.5 pp per class | Re-open calibration |
| F2 | V2 / K2.5 `*PROT` 96c line | 200 `*PROT` YES legs at 96c+ and 200 under 96c | 96c+: hit ≥ 96% and ≥ ask − 1 pp. Under 96c: hit − ask ≤ −3 pp with t ≤ −3.0 | Raise the line to 97c, or relax only on t ≥ 3.0 the other way |
| F3 | TAIL_NO_PRIORITY | 150 placed or tracked tail-total NO legs outside NCAAB, 10+ dates | Hit − mid ≥ +2 pp with t ≥ 3.0, positive in both halves | Keep as an ordinary admitted line leg |
| F4 | SPREAD_LT90 veto | 120 spread legs at 85–90c outside NCAAB | Hit − mid ≤ −3 pp with t ≤ −3.0 | Drop the flag |
| F5 | MLB rows 1, 18–25 (2027 season) | 600 MLB K and tail-total legs | Brier better than the mid with t ≥ 3.0 on an as-of feature | No MLB rule |
| F6 | MODEL_DISAGREE | 300 flagged NBA/NHL legs | Hit − mid ≤ −3 pp with t ≤ −3.0, on YES and line legs (not only NO ceilings) | Drop |
| F7 | R1 κ fill order (with CLA-382/384) | 20 slates replayed at build time | P(win) at fair under κ order ≥ 1.3× mid order, with a paired t ≥ 3.0 on log P(win) | Rank by mid |
| F8 | D3/D4 Dabble ranker | 20 slates with a Kalshi twin on 12+ legs | Mean hits ≥ current builder; any claimed gain paired t ≥ 3.0 | Keep the current builder |

Rules F1–F8 use the Stage C selection-audit gate from CLA-290 before any forward test: picked cells must beat all legs by 1.5 pp at z ≥ 2 and be positive on 60% or more of dates. A promoted item starts as a $0 shadow for two weeks. After Blaine approves it, it carries at most $1 of exposure per ticket for two more weeks. It is demoted if its 14-day hit − `p_fair` falls below −2 pp with z ≤ −2.

## 10. Multiple-testing ledger (this brief)

| Check | Looks | Result |
|---|---|---|
| N1 isotonic(mid), isotonic(`cal_p`), raw `cal_p` against the mid | 3 | 0 better; isotonic(mid) ties |
| N2 five `cal_p − mid` bands, two consensus rules | 7 | 0 admission rules; one shadow flag (MODEL_DISAGREE, z −1.6) |
| N2 MODEL_DISAGREE cut (outside NCAAB, −1 pp) | 1 | Shadow |
| N3 band table (17 descriptive cells) | 0 (descriptive; it backs existing K2 bands) | — |
| N4 five pooled kind × side classes | 5 | One lead (total NO, z 3.6 in-sample, third look at overlapping data); spreads shadow |
| **Total** | **16** | **0 promotions** |

## 11. Limits

- **Python did not run.** Every number comes from the `jq` programs in the README. §7 is an unexecuted specification.
- **Tracked panel coverage.** NBA, NHL and NCAAB only. Every tracked game leg at 85c+ is NCAAB, so line-leg evidence outside NCAAB comes only from the placed table: 375 legs, 11 dates, ask only, placement-time quotes.
- **No `*PROT` quotes in the tracked panel.** Protected-floor evidence is the placed table (Dec 21–26) via CLA-383 and CLA-290. Four to five slate clusters make the SEs optimistic.
- **Total NO lead.** The +6.4 overlaps with the legs CLA-364 and CLA-381 used, and it was found on the class the strategy already favoured. Treat it as one in-sample result.
- **Worked examples.** They use measured average gaps, independence across games, and the CLA-369 fair map. Real tickets carry same-game line correlation (X4) and RFQ markups that vary by size (CLA-290 F5: $0.92 of fair value per $1 at 8 legs or fewer, $0.40 at 21–50 legs).
- **Design values.** The wave cap (X5, half the tickets) and the NHL booster price line (B2, 0.93 = prior + 0.5c) are design values grounded in cited mechanisms, not fitted thresholds. F3 and F2-style forward tests should be extended to them before they are relied on.
- **Dabble.** No Dabble board after Nov 14 is on disk, so D2–D5 are evaluated on Kalshi twins (CLA-290 F7), not on Dabble lines.

## 12. Files

| File | Contents |
|---|---|
| `research/claude_architect/reports/cla-388_leg_selection_rules_2_top_actionable_discoveries_across_the.md` | This report |
| `research/claude_architect/reports/CLA-388_scripts/README.md` | Programs P1–P9 with check values and traps |
| `research/claude_architect/reports/CLA-388_scripts/n1_iso_rows.jsonl` | 10,544 forward rows with walk-forward isotonic probabilities |
