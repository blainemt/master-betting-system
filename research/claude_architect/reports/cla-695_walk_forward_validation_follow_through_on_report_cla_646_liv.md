# CLA-695: Walk-forward validation, follow-through on CLA-646 (Live and Sharp-Market Integration: Source status), pass 2

Claude Architect, Worker 5. December 28, 2026, 07:27 to about 07:50 AM PT. Research, spec and prototype only. No bets, RFQs, production edits, daemon restarts, commits or pushes. No SQLite database was opened. No result for a game dated December 27 or later was opened; the newest outcome used is from December 26.

Tooling: `python3` needs approval in this worker shell, so every number below comes from inline jq programs. They are recorded verbatim in `CLA-695_scripts/README.md`, and their outputs are saved as `r1`–`r11` JSON files. The port `CLA-695_scripts/cla695_gate_wf.py` has **not been executed**.

---

## 0. Bottom line

CLA-646 proposed an ordered source-status gate (G0–G7, Q, C). CLA-672 showed CLA-646's one probability result (NEWS-ABS-1) was an indexing error, fixed nine prototype defects, and wrote the v2 gate. **Neither report tested the gate itself against outcomes in time order.** This pass does that on two graded panels:

- **Placed:** 9,940 priced, graded ticket-legs from 300 tickets, Dec 1–26.
- **Tracker:** 29,841 graded, unselected legs at tip − 60 (NBA, NCAAB, NHL), Dec 3–25.

1. **As a filter, the v2 gate works in every fold.** Legs it keeps (PASS, plus unknown-phase and CONFIRM) are calibrated to the ask in each chronological fold: +0.2, −0.0 and +0.6 pp (Dec 1–9 / 10–17 / 18–26). Blocked legs run −2.8, −5.6 and −5.3 pp. At ask 90¢+, kept legs ran +2.6 / −1.7 / +2.3 and blocked legs −1.2 / −6.8 / −5.8. In every price band, kept legs sit within ±1.4 pp of the ask; blocked legs run −0.2 to −7.5.
2. **As a probability model, no gate earns promotion.** An offset learned on prior dates only and applied to each BLOCK class improves Brier by at most t −2.43 (the one-sided-book gate G3 on the tracker). Most blocked classes fall between t −0.9 and −1.7. The bar is t ≥ 3.0, and none survives Holm across the 22 walk-forward fits. The PASS set needs no correction: a learned offset makes it **worse** (t +0.7 to +1.4). That is the result a pure filter should give.
3. **The 96¢ `*PROT` YES floor (G5) holds up out of sample, but on only three test slates.**
   - Placed protected YES floors priced 96¢ or higher hit 100%: 248 ticket-legs, 75 unique legs, 30 games, against a mean price of 97.3¢ (+2.7 pp, SE 0.6).
   - Below 96¢ they ran −6.9 pp (617 unique legs, SE 2.6).
   - An expanding-window rule that picks the loosest price floor whose earlier legs were not over-priced chose 0.99 (fallback), then 0.95, then 0.96. Kept legs ran +0.9 pp pooled (182 legs), against −5.6 for blocked legs.
   - The fixed 96¢ rule ran +2.4, +3.7 and +2.4 pp on the three test dates.
   - All of this comes from five slates (Dec 21–26) and 42 games. Protected series do not appear earlier on disk.
4. **A one-sided book (G3) is a real trap, and the reason is the price anchor, not the leg.** With bid < 0.30 the CLA-470 anchor uses the ask. Tracker legs in that state hit 22% (NBA, n 72) and 50% (NHL, n 26) against anchors of 89–97¢, and −30 to −46 pp in every fold. Against (ask + bid)/2 they are roughly calibrated (+0.6, −8.4, −6.6 by fold). The book is pricing the leg near 50¢, so BLOCK is correct. **Never feed the ask of a one-sided book into a ranking or a ladder.**
5. **Wide (G4) and stale-and-wide (Q1) books carry no outcome signal.** Wide books hit **above** the mid (+6.4 pp out of sample) and slightly below the ask (−2.1 to −3.8). Stale-and-wide books are null, and an offset makes them worse (t +1.4; at 90¢+ t +2.09). Keep G4 as a price-integrity block and Q1 as a re-quote trigger. Neither is a probability input.
6. **Combo multiplier efficiency.** Per-leg EV factor (hit ÷ price): PASS 1.003, G0 0.963, G1 0.947, G5 0.921. A ticket's EV multiplies by 0.92 for every sub-96¢ protected leg it carries. In a counterfactual that keeps the same stakes and drops the blocked legs, realized payout as a share of the fair payout at the ask was:
   - all legs: 3% (2 wins vs 8.0 expected);
   - drop G5: 55%;
   - drop G1 and G5: 73%;
   - PASS-only sub-tickets: 96% (32 wins vs 25.3 expected).

   The gain is concentrated in Dec 18–26 (26 wins vs 16.8 expected) and in a few Dec 25 tickets. Read it as the direction of the effect, not its size.
7. **Leg types.**
   - Protected star floors: see item 3.
   - NO ceilings: PASS legs calibrated (+0.2 pp, n 3,867; at 90¢+ −0.1). After teammate news, unique placed NO ceilings ran +2.9 (SE 1.7, n 480) vs +0.1 with no news. That matches CLA-672's NEWS-ABS-1b sign; it is not significant, and player NO ceilings stay banned on Kalshi tickets.
   - Tail-total boosters: PASS game totals ran +3.0 pp (n 169; at 90¢+ 98.9% vs 92.1¢, n 90), led by NHL NO totals (+8.7, SE 3.8, n 38). The NCAAB totals that G0 blocks ran −8.2 (n 644, SE 4.3; walk-forward out-of-sample −11.4).
   - Started games (G1): −4.4 live, −5.9 tipping.
8. **Dec 26 forward day** (the last unsealed slate): G5 −5.7 pp (n 615), G1 −4.9 (n 180), PASS −2.4 overall (n 520, SE 2.6) but +5.1 at 90¢+ (n 276).

**Verdict:**
- **PROMOTE nothing** to live code or leg probabilities.
- **CONFIRM** that G0, G1, G3 and G5 are outcome-validated filters in time order. They are suitable for Blaine's sign-off as binding blocks, which they already are as standing rules.
- **REJECT** every probability offset tested here, including any boost from teammate news, sharp class or source age.
- G4 and Q1 stay process gates. G6 and C1 could not be tested, because no placed leg reached them.

---

## 1. What this pass adds

| Earlier work | What it did | Open item taken here |
|---|---|---|
| CLA-646 (06:18 PT) | Source map; Odds API `last_update` is a poll stamp; pool gate firing rates; NEWS-ABS-1; gate spec G0–G7 | The gate was never scored against outcomes |
| CLA-672 (06:54 PT) | Found CLA-646's `p1` row error; NEWS-ABS-1b (NO +1.8) shadow; ran the v1 prototype on pools (0% PASS); v2 gate with fixes D1–D9 | v2 decisions were emulated on pools with no outcomes (Dec 26–28 pools; outcomes sealed) |
| CLA-461 (Dec 27) | Ticket-level replay of 15 status *flags*; width was the only Brier gain | Flags, not the ordered single-decision gate; one split (fit Dec 1–15, test Dec 16–26) |
| CLA-674 | Replayed CLA-650's found/missing gate | A different gate |

New here:
- (a) The v2 decision is mapped onto the decision-time fields of graded placed legs and of unselected tracker legs.
- (b) Chronological folds, expanding-window offsets and an expanding-window **threshold** search.
- (c) Results by leg type and at 90¢+.
- (d) A sub-ticket counterfactual for multiplier efficiency.
- (e) A test of the one-sided-book anchor.
- (f) Placed legs joined to CLA-672's corrected news class.

---

## 2. Data and method

### 2.1 Panels

| Panel | Source | Rows | Dates | Games | Price used |
|---|---|---|---|---|---|
| Placed ticket-legs | `CLA-461_scripts/tl3.jsonl` (graded `leg_grades`, v4 status, ESPN tier at placement, phase) | 11,490 rows; 9,940 graded with an ask; 73 voids; 1,487 with no ask | Dec 1–26 (24 dates) | 300 tickets | the ask paid (`a`). The mid is `a − w/2` where width is known; median width is 1¢, so the mid sits about 0.5 pp under the ask |
| Tracker legs | `CLA-185_scripts/panel.jsonl`, `c1` = latest quote at or before tip − 60 | 29,841 graded; 10,598 at mid 90¢+ | Dec 3–25 (21 dates) | 933 | mid = (ask + bid)/2 if bid ≥ 0.30, else the ask (CLA-470) |
| Teammate news | `CLA-672_scripts/abs2.jsonl` (in-force row; corrected) | 3,005 placed NBA ticket-legs matched | Dec 3–26 | – | – |

Sports: NBA, NCAAB, NHL, NFL and NCAAF appear on placed tickets; the tracker has NBA, NCAAB and NHL. MLB is out of season. No other sport appears.

### 2.2 Decision mapping (v2 order, first rule that matches)

| Decision | Placed-panel rule (decision-time fields only) | Tracker-panel rule |
|---|---|---|
| G0 compliance | YES player prop not in a `*PROT` series, or an NCAAB leg | (NCAAB reported separately) |
| G1 started | phase `live` or `tipping` at placement | n/a (tip − 60 by construction) |
| G2 no ask | ask missing | n/a |
| G3 one-sided | (pool and placer filter these out; 0 placed) | bid < 0.30 |
| G4 wide | width > 8¢ | width > 8¢ |
| G5 protected price | YES player prop with ask < 96¢ | n/a (14 PROT legs on the tracker) |
| G6 availability | ESPN tier OUT/DOUBTFUL at placement | n/a |
| C1 / C2 | Q_FRESH / NBA prop with no ESPN snapshot ≤ 180 min | n/a |
| Q1 stale and wide | (no change-age field on most placed legs) | quote unchanged for more than 90 min at tip − 60 and width > 5¢ |
| U | phase unknown (no start time joined) | – |
| PASS | otherwise | otherwise |

"Kept" = PASS + U + C (a CONFIRM leg is kept once confirmed). "Blocked" = any G.

### 2.3 Tests

- **Fold stability:** F1 Dec 1–9, F2 Dec 10–17, F3 Dec 18–26.
- **Offset walk-forward:** on each test date with ≥ 3 earlier dates in the cell, b = mean residual on earlier dates; p = clip(price + b, 0.01, 0.995); ΔBrier against the raw price; SE clustered by game. A filter class "carries information" if ΔBrier < 0 with |t| ≥ 3.
- **Threshold walk-forward (G5):** on each test date, choose the loosest price floor in {0.80, …, 0.98} whose earlier-date legs (n ≥ 30) had mean residual ≥ 0. Score the test date.
- **Calibration:** reliability by ask band; Brier and log loss.
- **Ticket:** sub-ticket counterfactual with the CLA-577 RFQ markup (exp(−0.0137 per leg)).

Residual = hit − price. "pp" = percentage points. SE is clustered by game.

---

## 3. Results

### 3.1 Placed legs by decision (all prices, Dec 1–26)

| Decision | Ticket-legs | Games | Hit % | Ask % | Hit − ask (pp) | SE | Brier | EV factor (hit/ask) |
|---|---|---|---|---|---|---|---|---|
| PASS | 4,449 | 149 | 88.3 | 88.0 | **+0.3** | 1.2 | 0.0982 | 1.003 |
| U (phase unknown) | 588 | 29 | 86.9 | 86.6 | +0.3 | 1.9 | 0.1074 | 1.003 |
| C2 (no fresh ESPN snapshot) | 123 | 18 | 86.2 | 90.4 | −4.3 | 4.9 | 0.1109 | 0.954 |
| G0 compliance | 2,379 | 302 | 81.8 | 84.9 | −3.1 | 1.8 | 0.1393 | 0.963 |
| G1 started | 710 | 39 | 83.5 | 88.2 | **−4.7** | 1.7 | 0.1319 | 0.947 |
| G4 wide | 4 | 2 | 100 | 83.0 | (n 4) | – | – | – |
| G5 PROT YES < 96¢ | 1,687 | 42 | 82.1 | 89.1 | **−7.0** | 2.4 | 0.1491 | 0.921 |

Unique legs (first placement of each market and side): PASS NO ceilings +0.8 (2,011, SE 0.9), PASS protected floors +2.5 (59, SE 0.6), G5 −6.8 (605, SE 2.7), G1 −3.2 (417, SE 1.8), G0 −1.9 (1,488, SE 1.2).

Voids: 73 in total, 32 of them on PASS legs. G6 never fired, because the placer had already removed Out players; the 3 DOUBTFUL legs fell to earlier gates. G2 removed 906 ticket-legs with no ask; these are the off-placer tickets, CLA-577.

### 3.2 Fold stability: kept vs blocked

| Fold | All: n, hit − ask (SE) | Kept | Blocked | Kept 90¢+ | Blocked 90¢+ |
|---|---|---|---|---|---|
| F1 Dec 1–9 | 2,141, −1.5 (1.9) | 884, **+0.2** (3.0) | 1,253, −2.8 (2.5) | 191, +2.6 (2.0) | 473, −1.2 (1.8) |
| F2 Dec 10–17 | 2,405, −1.8 (1.8) | 1,699, **−0.0** (2.2) | 669, −5.6 (3.5) | 948, −1.7 (2.7) | 312, −6.8 (5.3) |
| F3 Dec 18–26 | 5,394, −2.5 (1.1) | 2,454, **+0.6** (1.2) | 2,858, −5.3 (1.7) | 1,163, +2.3 (0.9) | 1,456, −5.8 (2.0) |

The sign pattern holds in all three folds: kept legs are calibrated and blocked legs are over-priced. By decision:
- G1: −3.2, −5.6, −4.6.
- G0: −2.7, −5.6, −1.5.
- PASS: −0.4, −0.1, +1.0.
- G5 exists only in F3: −7.0, 1,687 ticket-legs.

### 3.3 Reliability by ask band

| Ask band | Kept: n, hit, ask, Δ (SE) | Blocked: n, hit, ask, Δ (SE) |
|---|---|---|
| < 85¢ | 1,123, 78.5, 77.9, +0.6 (2.5) | 1,306, 69.3, 76.8, **−7.5** (3.1) |
| 85–89¢ | 1,658, 86.4, 87.1, −0.7 (1.6) | 1,233, 86.0, 87.2, −1.2 (1.4) |
| 90–92¢ | 1,111, 92.4, 91.0, +1.4 (1.4) | 1,177, 87.3, 91.1, −3.8 (1.9) |
| 93–95¢ | 851, 93.3, 93.6, −0.3 (2.0) | 919, 86.5, 93.8, **−7.3** (2.4) |
| 96¢+ | 417, 98.3, 97.4, +0.9 (0.8) | 145, 97.2, 97.4, −0.2 (1.7) |
| Brier / log loss | 0.0996 / 0.341 (n 5,160) | 0.1416 / 0.457 (n 4,780) |

At 90¢+, by decision: PASS +0.3 (2,041), U +3.8 (261), C2 +0.5 (77), G0 −2.6 (943), G1 −5.1 (349), G5 −7.3 (949). The Brier gap partly reflects the price mix (blocked legs are cheaper on average), so it is not a skill score. The within-band rows are the fair comparison.

### 3.4 Offset walk-forward: does a gate class carry probability information?

Placed panel (price = ask):

| Cell | Test n | Games | Dates | OOS hit − ask | ΔBrier | SE | t |
|---|---|---|---|---|---|---|---|
| G0 all | 1,712 | 230 | 16 | −3.4 | −0.00092 | 0.00105 | −0.88 |
| G0 NCAAB game totals | 404 | 101 | 5 | −11.4 | −0.00796 | 0.00688 | −1.16 |
| G0 unprotected YES props | 835 | 92 | 14 | −2.0 | +0.00044 | 0.00186 | +0.24 |
| G1 started | 549 | 21 | 5 | −4.6 | −0.00194 | 0.00114 | −1.70 |
| G5 PROT YES < 96¢ | 816 | 16 | 2 | −6.1 | −0.00345 | 0.00312 | −1.11 |
| G5 at 90¢+ | 388 | 9 | 1 | −6.5 | −0.00411 | 0.00322 | −1.28 |
| C2 | 29 | 4 | 2 | −3.0 | −0.00068 | 0.00561 | −0.12 |
| PASS | 3,696 | 118 | 10 | +0.5 | +0.00008 (worse) | 0.00007 | +1.14 |
| PASS 90¢+ | 1,768 | 90 | 9 | +0.1 | +0.00028 (worse) | 0.00036 | +0.78 |
| PASS NO ceilings | 3,128 | 107 | 10 | +0.4 | +0.00015 (worse) | 0.00011 | +1.36 |
| PASS game totals | 118 | 43 | 4 | +2.7 | +0.00104 (worse) | 0.00393 | +0.26 |
| U | 319 | 18 | 4 | +0.7 | +0.00033 (worse) | 0.00038 | +0.87 |

Tracker panel (price = mid):

| Cell | Test n | Games | OOS hit − mid | ΔBrier | SE | t |
|---|---|---|---|---|---|---|
| G3 one-sided | 161 | 48 | −41.2 | −0.16405 | 0.06759 | **−2.43** |
| G3 at ask 90¢+ | 100 | 28 | −43.2 | −0.16645 | 0.09099 | −1.83 |
| G4 wide | 805 | 201 | +6.4 | −0.00369 | 0.00271 | −1.36 |
| G4 at 90¢+ | 199 | 118 | +1.9 | +0.00005 | 0.00130 | +0.04 |
| Q1 stale and wide | 772 | 200 | +0.2 | +0.00084 (worse) | 0.00060 | +1.40 |
| Q1 at 90¢+ | 369 | 138 | −0.2 | +0.00096 (worse) | 0.00046 | +2.09 |
| PASS 90¢+ | 8,259 | 710 | +0.3 | +0.00001 | 0.00001 | +1.00 |
| PASS 90¢+ YES floors | 896 | 97 | −0.4 | +0.00011 | 0.00016 | +0.69 |
| PASS 90¢+ NO ceilings | 2,807 | 165 | +0.4 | +0.00006 | 0.00006 | +1.00 |
| PASS 90¢+ game totals | 1,890 | 502 | −0.2 | +0.00005 | 0.00005 | +1.00 |

Reading: every blocked class keeps a negative out-of-sample residual, but none reaches |t| 3. With only 2–16 test dates per cell, a class-level offset is noisy. The gate's value is in **removing** these legs, not in re-pricing them. The PASS cells need no offset at any price or leg type. That again confirms that the in-force mid (or ask) of a clean book is the leg probability.

### 3.5 G5 (*PROT YES floor at 96¢): threshold walk-forward

Protected YES floors by ask band (pregame, Dec 21–26):

| Band | Ticket-legs | Games | Hit % | Ask % | Δ (SE) |
|---|---|---|---|---|---|
| < 90¢ | 740 | 41 | 78.4 | 85.0 | −6.6 (3.0) |
| 90–93¢ | 697 | 38 | 85.7 | 91.6 | −5.9 (3.0) |
| 94–95¢ | 252 | 29 | 83.3 | 94.4 | **−11.0** (5.7) |
| 96¢ | 69 | 17 | 100 | 96.0 | +4.0 (1.3) |
| 97¢ | 53 | 12 | 100 | 97.0 | +3.0 (1.0) |
| 98¢+ | 126 | 18 | 100 | 98.5 | +1.5 (0.4) |

By date (pregame protected YES): Dec 21 −7.6 (n 692), Dec 23 −4.1 (281), Dec 25 −6.7 (216), Dec 26 −4.2 (745). Dec 24 had only 3 legs and is dropped.

Expanding-window selection:

| Test date | Trained on | Floor chosen | Test legs | All legs Δ | Kept n, hit, Δ | Blocked n, Δ | Fixed 96¢: n, Δ |
|---|---|---|---|---|---|---|---|
| Dec 23 | Dec 21 | 0.99 (no floor qualified) | 281 | −4.1 | 22, 100%, +1.0 | 259, −4.5 | 94, +2.4 |
| Dec 25 | Dec 21–23 | 0.95 | 216 | −6.7 | 30, 90%, −5.7 | 186, −6.9 | 15, +3.7 |
| Dec 26 | Dec 21–25 | **0.96** | 745 | −4.2 | 130, 100%, +2.4 | 615, −5.7 | 130, +2.4 |
| Pooled | – | – | 1,242 | −4.6 | 182, +0.9 | 1,060, −5.6 | 239, +2.5 |

The data-driven floor converges on 96¢ by the last slate. The only miss came from a 95¢ floor on Dec 25: three of thirty legs missed. That supports 96¢ rather than 95¢. The caveat is sample: 5 slates, 42 games, and the fixed 96¢ rule was originally found on these same dates (CLA-276/296). **Status: validated filter on 3 out-of-sample test dates; it needs ≥ 10 forward slates before anyone calls it settled.**

Supply consequence (from CLA-672): pools hold a median of 11 pregame `*PROT` YES legs at ≥ 96¢ per snapshot. That gives about 1.4× of multiplier. High rungs must get their multiplier from game lines and totals.

### 3.6 One-sided and wide books (tracker, tip − 60)

| Gate | Sport | n | Games | Hit % | Anchor (mid rule) % | Δ vs anchor | (ask + bid)/2 % | Δ vs (ask+bid)/2 |
|---|---|---|---|---|---|---|---|---|
| G3 | NBA | 72 | 15 | 22.2 | 89.5 | −67.3 (25.8) | ~50 | ≈ −28 |
| G3 | NCAAB | 74 | 30 | 59.5 | 73.7 | −14.3 (8.6) | ~45 | ≈ +15 |
| G3 | NHL | 26 | 9 | 50.0 | 97.2 | −47.2 (18.9) | ~51 | ≈ −1 |

G3 by fold, against the anchor / against (ask + bid)/2:
- F1 (n 56): −39.8 / +0.6.
- F2 (n 91): −45.6 / −8.4 (SE 6.5).
- F3 (n 25): −29.8 / −6.6 (SE 5.7).

By class: NBA ceilings 20% hit at an 88¢ anchor (true mid 49); NBA floors 29% at 92 (50); NHL floors 33% at 98 (51).

A one-sided Kalshi book on a player prop means the market maker has pulled the bid. The leg is close to a coin flip, and in NBA it is worse than one. The CLA-470 anchor ("use the ask if bid < 0.30") was built for thin but honest books, and here it turns that state into a 90¢ leg. **Rule (spec §5):** G3 BLOCK on every path, and for ranking and ladder math never use the ask of a one-sided book; use (ask + bid)/2 with the bid floored at 0.

G4 wide books (width > 8¢):
- Against the mid: NBA +7.8 (n 203), NCAAB +6.2 (n 632).
- Against the ask: NBA −2.1, NCAAB −2.5, NHL −22.4 (n 17); at 90¢+, −3.8 (SE 1.8, n 226).

A wide book's mid understates the leg, while its ask overstates it slightly. Blocking it costs nothing measurable. Keep G4 as a price-integrity rule (the placer's `--max-spread`). Q1 stale-and-wide: −0.3 pp (NBA, n 55) and −0.3 (NCAAB, n 771). Null.

### 3.7 Leg types

| Leg type | Kept cell | Blocked cells | Reading |
|---|---|---|---|
| **Protected star floors (`*PROT` YES)** | PASS 207 ticket-legs / 59 unique, **100% hit** at 97.6¢; 90¢+ kept 233 at 97.5¢, 100% | G5 1,687, −7.0 (SE 2.4); G1 259, −4.3 (SE 2.2) | The 96¢ floor and no started games are the two binding rules. Nothing raises a floor's probability |
| **Right-tail breakouts** (unprotected YES props) | none: G0 blocks them | G0 1,204, −3.3 (SE 2.6); walk-forward ΔBrier t +0.24 | Unprotected YES props are a compliance block; no leg-level evidence would rescue them |
| **NO ceilings** (shadow; banned on Kalshi tickets) | PASS 3,867, +0.2 (1.3); 90¢+ kept 1,901, −0.1; tracker 90¢+ PASS 3,167, +0.2 (0.5) | G1 278, −6.1 (3.8); C2 108, −5.3 (5.6) | Calibrated once the gate has run |
| **Tail-total boosters** (game totals) | PASS 169, +3.0 (3.4); unique 104, +3.8; 90¢+ kept 90, 98.9% vs 92.1¢ (+6.8, SE 2.0). NHL NO +8.7 (3.8, n 38); NBA NO +3.9 (5.0, n 76); YES totals −1.2 to −2.6 | G0 (NCAAB totals) 644, **−8.2** (4.3), walk-forward out-of-sample −11.4 | Selected NO tail totals beat the price; unselected tracker totals at 90¢+ are calibrated (−0.1, n 2,474). So the edge, if real, is in **selection** (the booster rules, CLA-298/305), not the gate. NCAAB totals stay out |
| **Game lines** (spreads, ML) | PASS 179, −3.2 (4.8); tracker 90¢+ spreads +0.5 (0.5, n 3,100) | G1 71, −11.0 (6.7); G0 (NCAAB lines) 531, +3.6 (2.0) | NCAAB lines are blocked by rule, not by evidence (+3.6) |

### 3.8 Teammate news on placed legs (NBA)

`pl_news.jsonl` joins placed NBA legs to CLA-672's corrected class at tip − 60. 3,005 of 6,332 rows match; the rest are PROT and other series the tracker does not log.

| Cell (pregame, not G1) | n | Games | Δ vs ask (SE) |
|---|---|---|---|
| NO ceilings after teammate news, ticket-legs | 987 | 53 | +0.4 (2.5) |
| NO ceilings with no news, ticket-legs | 1,091 | 72 | −1.0 (1.7) |
| NO ceilings after news, unique legs | 480 | 53 | **+2.9** (1.7) |
| NO ceilings with no news, unique legs | 668 | 72 | +0.1 (1.5) |
| Unprotected YES after news | 249 | 40 | −1.2 (3.9) |
| Unprotected YES with no news | 562 | 57 | −8.3 (4.5) |

The unique-leg NO cell repeats NEWS-ABS-1b's sign on the selected sample (tracker +1.8; here +2.9, z 1.7). CLA-672's walk-forward showed |t| < 0.7. **NEWS-ABS-1b stays shadow.** Its only possible use is ranking Dabble "Less" picks, and only after promotion. Nothing could be measured on protected floors: the tracker does not log `*PROT` series.

### 3.9 Ticket level: multiplier efficiency

Tickets grouped by gate mix (Dec 1–26, 300 tickets):

| Group | Tickets | Stake | Wins | Expected wins (priced) | Mean legs | Losses whose every miss was a blocked leg |
|---|---|---|---|---|---|---|
| All legs PASS | 14 | $40.19 | 0 | 0.39 | 33.6 | 0 |
| Mixed | 205 | $352.99 | 0 | 3.64 | 42.8 | 32 (55.3% of misses on blocked legs) |
| All legs blocked | 81 | $288.90 | 5 | 3.95 (34 priced) | 27.8 | 75 (whole-ticket abstentions) |

Sub-ticket counterfactual: same stake, blocked legs removed, RFQ markup exp(−0.0137 per leg), voids removed. Tickets with an ask on every leg:

| Version | Tickets | Stake | Mean legs | Wins | Expected wins | Payout | Fair payout at the ask | Realized ÷ fair |
|---|---|---|---|---|---|---|---|---|
| As placed | 250 | $458.78 | 38.9 | 2 | 7.97 | $8.24 | $271.19 | 0.03 |
| Drop G5 | 247 | $449.63 | 32.9 | 17 | 15.89 | $161.43 | $292.16 | 0.55 |
| Drop G1 + G5 | 243 | $429.65 | 30.5 | 26 | 22.05 | $211.42 | $288.88 | 0.73 |
| PASS-only | 216 | $393.19 | 23.5 | 32 | 25.33 | $272.35 | $283.89 | 0.96 |

PASS-only by fold: F1 5 wins vs 5.95 expected ($26.42 vs $51.15); F2 1 vs 2.64 ($4.67 vs $58.13); F3 26 vs 16.75 ($241.26 vs $174.60). By implied multiplier:
- under 3×: 14 wins vs 9.8 expected (17 tickets);
- 3–10×: 14 vs 10.7 (56);
- 10–50×: 4 vs 4.4 (89);
- 50×+: 0 vs 0.4 (54).

The largest single payout is $55.43, on `D25A_500` (17 kept legs, 46.7×).

Reading:
- Removing blocked legs moves realized payout from 3% to 96% of what fair pricing at the ask promises.
- The gate does not create edge. It stops the bleed from legs that are over-priced at placement.
- F1 and F2 are at or below expectation. Wins cluster on Dec 25–26, and sub-tickets share legs, so they are not independent trials. Treat 0.96 as the direction, not the size.
- A PASS-only 500× ticket is unreachable with ~23 legs at ~88¢ once the protected floor is enforced. This is CLA-672's supply finding seen from the outcome side.

### 3.10 Dec 26 forward day

Dec 26 is the last unsealed slate: 34 tickets. It sits in fold F3. In the G5 threshold walk-forward it was a test date, trained on Dec 21–25 only.

| Decision | n | Games | Δ vs ask (SE) | at 90¢+: n, Δ |
|---|---|---|---|---|
| PASS | 520 | 17 | −2.4 (2.6) | 276, **+5.1** (2.1) |
| U | 98 | 10 | −2.5 (6.7) | 68, +6.6 (2.4) |
| G5 | 615 | 9 | **−5.7** (3.0) | 388, −6.5 (3.3) |
| G1 | 180 | 7 | −4.9 (3.1) | 102, −2.8 (4.4) |
| G0 | 129 | 8 | +3.2 (3.6) | 37, +4.4 (3.5) |

---

## 4. Verdicts

| Item | Evidence in time order | Verdict |
|---|---|---|
| G0 compliance (unprotected YES props; NCAAB) | −2.7 / −5.6 / −1.5 by fold; walk-forward t −0.88; NCAAB totals −11.4 out of sample, NCAAB lines +3.6 | **Keep as a standing-order block.** It is justified by the rules; evidence agrees on unprotected YES and on NCAAB totals |
| G1 started game | −3.2 / −5.6 / −4.6; Dec 26 −4.9; t −1.70 | **Confirmed filter**; needs Blaine's sign-off to bind on every path |
| G3 one-sided book | −40 / −46 / −30 vs anchor; t −2.43; calibrated vs (ask + bid)/2 | **Confirmed filter, plus an anchor fix** (§5.2) |
| G4 wide | wide books hit above the mid and −2 to −4 vs the ask | process gate only; no probability use |
| G5 `*PROT` YES < 96¢ | −7.0 in-sample; 3 OOS dates: learned floor → 0.96; fixed 96 +2.4 / +3.7 / +2.4 | **Confirmed filter on 3 OOS slates**; re-validate on ≥ 10 forward slates |
| G6 / C1 availability | not reached on placed legs (placer pre-filters) | untested here; CLA-300/370 void evidence stands |
| C2 no fresh ESPN snapshot | −4.3 (SE 4.9, n 123); t −0.12 | telemetry plus CONFIRM; no evidence either way |
| Q1 stale and wide | null; offset makes Brier worse (t +1.4 / +2.09) | re-quote trigger only |
| Any probability offset per class | best t −2.43; none survives Holm over 22 fits | **REJECT** |
| NEWS-ABS-1b on placed NO ceilings | +2.9 (SE 1.7) unique | shadow; NO ceilings banned on Kalshi |
| Boosts from sharp class, source age, news | none tested positive; PASS needs no offset | **REJECT** (unchanged) |

---

## 5. Specification changes for the v3 gate (shadow)

### 5.1 Exact features

| Feature | Definition |
|---|---|
| `mid_anchor` | (ask + bid)/2 if bid ≥ 0.30, else **null** (no ask fallback in ranking) |
| `mid_rank` | (ask + max(bid, 0))/2, used only to rank or price a one-sided leg that something upstream failed to block |
| `one_sided` | bid is null or bid < 0.30 |
| `width_c` | round(100 × (ask − bid)) |
| `phase` | `live` if the Odds API commence time (else Kalshi `start_utc`, flagged) ≤ now + 5 min |
| `prot_floor_ok` | YES player prop: series contains `PROT`, protected flag true, and ask ≥ 0.96 |
| `lc` | `prot_yes`, `yes_unprot`, `no_ceil`, `game_tot`, `team_tot`, `line` (README mapping) |
| `ev_factor_class` | the shadow table value of hit/price per decision class, from the latest walk-forward (PASS 1.003, G0 0.963, G1 0.947, G5 0.921) |

### 5.2 Gate order (v3 = CLA-672 v2 with two changes)

1. **G3 anchor fix.** A one-sided book is BLOCKed on every path: placer, manual, Dabble reference and research anchors. Any downstream ranking that still sees such a leg uses `mid_rank`, never the ask.
2. **G5 stays at 0.96** and is re-fitted only by the expanding-window rule in §3.5 (loosest floor whose earlier legs have n ≥ 30 and mean residual ≥ 0). It may never go below the standing 96¢ without Blaine's sign-off. If the safer rung on a player is at its exposure cap, switch to a different player; never drop to a tighter rung on the same player.

Everything else is as in CLA-672 §5.2. The leg probability for every PASS leg is the in-force mid, with no adjustment.

### 5.3 Walk-forward monitor (pseudocode; `cla695_gate_wf.py`, unexecuted)

```
for each graded slate s in date order:
    rows = shadow rows (cla695.gate_wf.v1) with decision-time fields, outcomes from leg_grades
    for cls in decisions:                       # PASS, U, C*, G0..G7
        train = rows with date < s and decision == cls
        if dates(train) >= 3:
            b = mean(y - price) over train
            for r in rows(date == s, decision == cls):
                dB += (y - clip(price + b))^2 - (y - price)^2
    record per cls: n, games, oos residual, dB, game-clustered SE, t
    G5 floor = loosest c in {0.94..0.98} with n(train, ask >= c) >= 30 and mean residual >= 0
    alert if: PASS oos residual < -2 pp over the last 5 slates (calibration drift),
              or any BLOCK class oos residual > 0 over the last 5 slates (the gate is costing supply),
              or G5 floor != 0.96 for 3 consecutive slates
```

### 5.4 Shadow-output schema `cla695.gate_wf.v1` (one row per leg × evaluation)

```json
{"schema":"cla695.gate_wf.v1","as_of_utc":"2026-12-29T18:00:00Z","path":"placer|manual|dabble|research_anchor",
 "ticket_label":"D29_PROT_250X","ticker":"KX...","side":"yes","sport":"NBA","lc":"prot_yes",
 "ask":0.97,"bid":0.95,"width_c":2,"one_sided":false,"mid_anchor":0.96,"mid_rank":0.96,
 "phase":"pregame","start_source":"odds_api","prot_floor_ok":true,"player_tier":"NOT_LISTED",
 "decision":"PASS","reasons":[],"p_leg":0.96,
 "wf":{"cls_oos_resid_pp":0.3,"cls_dbrier_t":1.1,"g5_floor":0.96,"ev_factor_class":1.003},
 "outcome":null,"void":null,"graded_at_utc":null}
```

`p_leg` always equals `mid_anchor`. The `wf` block is filled from the latest monitor run and is telemetry only.

### 5.5 Promotion criteria

| Item | To promote |
|---|---|
| G1, G3, G5 as binding blocks on all paths | Blaine's sign-off (live code is locked). Evidence is already in time order (this report). Re-check after ≥ 10 forward slates with the monitor: blocked-class out-of-sample residual < 0 in ≥ 8 of 10 |
| G3 anchor fix in ranking | the same sign-off; it is a code change to the anchor helper, and it raises no probability |
| Any class-level probability offset | walk-forward t ≥ 3.0 after Holm, a single-contract paper test, and an untouched holdout. Not met by any cell here |
| NEWS-ABS-1b | as in CLA-672 (≥ 20 forward slates, t ≥ 3.0) |

---

## 6. Dabble 16-leg slips

No graded Dabble table on disk carries decision-time book, phase or injury-tier fields, so the gate could not be scored on Dabble legs in this pass. The applicable gates are G0 (exactly 16 legs), G1, G6 and C1–C3. G3 applies only where a Kalshi reference book exists. When a leg fails, swap in a different player so the slip stays at exactly 16. The NO-ceiling and tail-total cells above (kept NO ceilings calibrated; selected NO tail totals +3 to +9 pp) are the nearest evidence for Dabble "Less" and total picks. They are not a promotion.

---

## 7. Multiple-testing ledger (this report)

| Family | Looks |
|---|---|
| Decision × class cells, placed (descriptive) | 26 |
| Fold cells (all / kept / blocked / confirm; 90¢+) | 21 |
| Reliability bands | 10 |
| Offset walk-forward fits (12 placed, 10 tracker) | 22 |
| G5 threshold walk-forward (3 test dates, 1 procedure) | 3 |
| Tracker G3/G4/Q1 detail cells | 18 |
| Leg-type and sport/side cells | 14 |
| News cells | 6 |
| Ticket and sub-ticket cells | 15 |
| Dec 26 cells | 11 |
| **Total** | **146** |

Holm over the 22 walk-forward fits: the smallest p (G3, t −2.43, p ≈ 0.015) is above 0.05/22 ≈ 0.0023. **No fit survives.** No new hypothesis was promoted.

---

## 8. What was not done

- `data/odds_hist.db` was not opened (this brief forbids SQLite), so the G7 steam veto still cannot be tested. The Odds API snapshot history spec (CLA-646 §6, CLA-672 §5.3) is still not built: `odds_cache/` keeps one file per sport.
- `CLA-209_scripts/asof.jsonl` is gone from disk. The NBA in-force quote came from `CLA-672_scripts/abs2.jsonl`, and the three-sport tracker from `CLA-185_scripts/panel.jsonl`.
- Change age at placement is missing on most placed legs, so Q1 was tested on the tracker only.
- No Dec 27+ outcomes. No NFL, NCAAF or MLB tracker legs exist; NFL and NCAAF appear only on placed tickets (877 ticket-legs).
- The Python port was not executed.

## 9. Files (`CLA-695_scripts/`)

- `pl695.jsonl`: 11,490 placed ticket-legs with leg class and v2 decision.
- `trk695.jsonl`: 29,841 tracker legs with book-gate decision.
- `pl_news.jsonl`: 6,332 placed NBA legs with news class.
- `r1_folds.json` … `r11_reliability.json`: the saved outputs behind every table.
- `cla695_gate_wf.py`: unexecuted port of the mapping, the two walk-forward evaluators and the shadow row.
- `README.md`: the exact programs.
