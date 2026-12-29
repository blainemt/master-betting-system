# CLA-369 — Leg-selection rules: Gap context (from MASTER_FINDINGS.md and queue.json)

Claude Architect, Worker 8. Written 2026-12-27, 8:04–8:50 PM PT. Research and specification only. I placed no bets, sent no RFQs, opened no SQLite database, edited no production code, and did not commit or push. No result for a game on Dec 27 or later was read. Under the 12:36 PM PT hold, nothing here goes live until Blaine has seen it and said yes.

## Executive summary

The "Gap context" heading of `research/discovery/2026-12-26_discovery.md` (lines 5–7) names four open gaps: how well 90%+ legs are calibrated against the real ask (NCAAB over-confidence), how well proxy prices transfer to the real ask, the RFQ haircut and leg-count markup, and calibrator drift across seasons. It also names two fixes: the NCAAB ask-or-0.94–0.95 cap and the split-sport RFQ rule. CLA-181, 184, 208, 271, 274 and 297 have already tested these. This brief turns what survived into selection rules and re-checks the leg rules walk-forward: train on Dec 3–16, test on Dec 17–25, hold out Dec 26.

1. **Use the bid/ask mid as the leg probability, and admit legs on it.** On 26,977 graded tracked legs, admitting legs by their mid gave hit rates within 0.4 pp of the stated probability in every band in the test window: 85–90c −0.1 pp, 90–95c +0.2, 95c+ +0.4. Admitting by the ask over-stated the 85–90c and 95c+ bands by 1.6 pp each. On one fixed set of legs the mid beats the ask on Brier by 0.0002 in the test window (date-clustered z about −2.2). It ties on the Dec 26 holdout. Small per leg, but a 40-leg ticket compounds it (section 5).
2. **The model neither promotes nor vetoes a leg.** When `cal_p` is 5 pp or more above the mid, legs hit at the mid (88.4% against a mid of 89.4%), not at the model (96.6%). When the model is 5 pp or more below the mid, they still hit at the mid (92.4% against 92.3%). That is the proxy-to-ask gap at leg level, and it held in both windows. The model is logged and never used to rank.
3. **NCAAB cap:** the ask cap is right but redundant. Among NCAAB legs the model rates 90%+, a mid-≥-90c screen keeps 970 forward legs that hit 94.1% and drops 335 that hit 82.7%. That is as good as `min(cal_p, ask) ≥ 0.90`, and its Brier is a little better (0.07609 against 0.07622). NCAAB stays off live Kalshi tickets under the standing order, so this rule covers research and Dabble only.
4. **Protected YES floors (`*PROT`) under 96c are the worst leg on any ticket.** Placed `*PROT` YES legs at 90–95c hit 85.2% against an ask of 92.3c (Dec 22–26, 182 legs; Dec 1–21 −7.7 pp). That is about the ask squared: each such leg cuts win probability by as much as it adds to the multiple. At 96c or higher they hit 85 of 85. **Rule:** a YES player prop is admitted only on a `*PROT` series at an ask of 96c or more. If none qualifies, switch to a different player; do not drop to a tighter rung, and do not swap in an unprotected YES.
5. **Wide quotes are a veto.** At an ask of 85c+, quotes 3–5c wide hit 2.9 pp under the ask in the test window (1,083 legs) and 1.2 pp under the mid. Quotes 2c or narrower hit within 0.5 pp. Rule: anchor legs need a width of 2c or less, core legs 5c or less, and any leg 6c or wider is vetoed.
6. **The RFQ haircut sets the rungs.** Across 223 December fills, the posted multiple was a median 0.72 of fair at 100–400x fair, 0.62 at 400–1,000x, 0.51 at 1,000–2,000x and 0.17 above 2,000x; no fill posted above 1,429x. So a **posted 100x ticket needs about 140x fair, 250x about 400x, 500x about 1,000x, and 1,000x about 3,000x or more**, with an unstable price. At the ask that means about 4.9, 6.0, 6.9 and 8.0 expected misses before any leg falls short of its price. **No ticket above 25x fair won** across about 200 such fills.
7. **Placed tickets ran about one miss worse than their asks, except the small ones.** On 162 placed tickets, those targeting 100x+ averaged 5.9–7.2 misses against 4.9–6.1 expected at the ask. Tickets under 100x matched their asks: 3.90 against 3.89. The extra miss lines up with points 4 and 5.
8. **No rule here makes these tickets profitable.** With mid-anchored legs on tight quotes, a posted 250x ticket returns about $0.43 per $1 staked in expectation and wins about 0.17% of the time. Adding ten `*PROT` legs at 90–95c cuts that to about $0.20 and 0.08%. The rules raise the chance of winning at each rung and lower the loss rate; they do not create an edge. That matches the note's own verdict: every completed study is NO EDGE after fees.
9. **Dabble 16:** rank by the two-sided no-vig probability. On 19 slates with at least 16 priced legs, the top 16 by no-vig averaged 11.4 hits against 11.1 expected. None hit 16 of 16, and 4 hit 14 or more. On the six slates where a choice existed and model values were present, ranking by `min(model, no-vig)` won 76 legs against 68 for no-vig alone: a shadow lead from about 100 legs, not a rule.

Drift (the fourth gap): the mid's gap at 90c+ moves by day, with an SD of 2.1 pp across dates for NBA and NCAAB, but it has no level bias. The drift monitor stays a display. A class gets demoted only by the kill rule in section 8.

---

## 1. What "Gap context" means here and how each item becomes a rule

| Item in the note (lines 6–7) | Status after CLA-181/184/208/271/274/297 | Leg-selection rule in this brief |
|---|---|---|
| Real-ask calibration of 90%+ legs; NCAAB over-confidence (FBQ-004, FBQ-033) | Confirmed. Model 90%+ NCAAB legs hit 91.2% against 94.8% claimed | **R1** probability = mid; **R2** admit on the mid; **R6** NCAAB mid ≥ 0.90 |
| Proxy-to-ask transfer (FBQ-031) | Confirmed. Model edge over the price does not survive | **R3** model logged only; **V1** no executable quote, no leg |
| RFQ haircut and leg-count markup (FBQ-005/016, GH-001, XRES-003) | Haircut set by the fair multiple; leg count adds nothing on its own; three-sport tickets cost more | **T1** rung-to-fair map; **T2** single-sport tickets; **T3** greedy fill by drag |
| Calibrator drift across seasons (FBQ-043) | Maps drift, but shorter windows do not help. No calibrator change | **R1** has no calibrator; **K1** class kill rule on a rolling mid gap |
| Fix: NCAAB ask or 0.94–0.95 cap | Ask half holds; the flat value fails | Kept only as the no-quote fallback for research, and only for NCAAB; never live |
| Fix: split-sport RFQ rule (FBQ-016) | Holds (three-sport tickets fill 0.31 log above prediction, CLA-297) | **T2** |

Terms used throughout:

- **Ask a, bid b, width w = a − b, mid m = (a + b)/2.** The own-side Kalshi quote at build time: the last pre-game quote before the ticket is built.
- **Leg probability p_leg.** The number used for admission, joint math and auditing (R1).
- **Efficiency κ = p_leg / a.** The ratio of what a leg delivers to what you pay for it.
- **Drag ratio r = ln κ / ln a.** This is the share of a leg's log-multiple that it hands back in lost win probability. With r = 0 a leg is priced fairly; with r = 1 its true probability is a², so it halves its own contribution. A ticket's win probability is `fair^-(1+r̄)`, where `r̄` is the multiple-weighted mean of r.
- **Fair multiple F = 1 / product of asks. Posted multiple = 1 / fill price.**
- **Gap** = hit rate minus the stated probability, in pp. Negative means the stated number was too high.

## 2. Data, split and method

| Source | Rows used | Dates | Content |
|---|---|---|---|
| `CLA-274_scripts/panel_trk26.jsonl` | 26,977 graded tracked legs (NBA 12,886; NCAAB 11,919; NHL 2,172) | Dec 3–26 | Last pre-game quote (a, b, m), `cal_p`, result, market family, side |
| `CLA-359_scripts/placed_legs_d26.jsonl` | 5,957 unique December placed legs (5,178 with an ask) | Dec 1–26 | Series, side, ask, result |
| `CLA-361_scripts/tickets.jsonl` | 162 placed tickets | Nov 30–Dec 25 | Legs (class, ask, result), target rung, misses |
| `CLA-181_scripts/fills_sp.jsonl` | 223 December combo fills | Dec 1–26 | Fill price, product of asks, fair multiple |
| `CLA-274_scripts/dabble_gap_legs_graded.jsonl` | 565 priced Dabble slip legs, 39 slates | Oct 21–Dec 25 | No-vig probability, model value, result |

- **Split.** Train Dec 3–16, test Dec 17–25, holdout Dec 26 (one date, 641 legs at an ask of 85c+). The thresholds in section 7 come from the earlier briefs and from the training window; the test and holdout numbers are reported as they came out.
- **Standard errors** are date-clustered unless a table says game-clustered. With 7 to 13 dates per window they are rough, and NHL is thinner still.
- **Placed legs are the builder's picks,** not a random draw, so class gaps on them mix price error with selection.
- **Python was refused in this runner.** Every number comes from the inline jq programs P1–P12 saved in `CLA-369_scripts/README.md` with check values. The Python in section 9 has not been executed.
- **Scope.** The panels cover NBA, NCAAB and NHL tracked legs, plus placed legs from every core sport. No leg from outside the six core sports appears in any table.

## 3. Leg probability and admission (tracked legs)

### 3.1 Admission by anchor band (P1)

Each anchor admits its own set: a leg enters a band when its anchor lands in that band.

| Anchor | Window | Band | Legs | Hit % | Stated % | Gap pp (SE) | Brier |
|---|---|---|---|---|---|---|---|
| ask | train | 85–90 | 3,245 | 86.5 | 87.1 | −0.6 (0.7) | 0.11673 |
| ask | train | 90–95 | 3,739 | 91.1 | 92.0 | −0.9 (0.3) | 0.08111 |
| ask | train | 95+ | 2,874 | 95.8 | 97.0 | −1.2 (0.4) | 0.03990 |
| ask | test | 85–90 | 1,662 | 85.4 | 87.1 | **−1.6** (0.7) | 0.12405 |
| ask | test | 90–95 | 1,967 | 91.9 | 92.0 | −0.1 (0.5) | 0.07406 |
| ask | test | 95+ | 1,405 | 95.3 | 96.9 | **−1.6** (0.4) | 0.04461 |
| mid | train | 85–90 | 3,495 | 88.0 | 87.4 | +0.7 (0.6) | 0.10529 |
| mid | train | 90–95 | 3,632 | 91.9 | 92.2 | −0.3 (0.3) | 0.07449 |
| mid | train | 95+ | 2,016 | 96.9 | 96.5 | +0.4 (0.5) | 0.03025 |
| mid | test | 85–90 | 1,734 | 87.4 | 87.4 | **−0.1** (0.5) | 0.10998 |
| mid | test | 90–95 | 1,892 | 92.4 | 92.2 | **+0.2** (0.5) | 0.07000 |
| mid | test | 95+ | 1,008 | 96.9 | 96.6 | **+0.4** (0.5) | 0.02983 |
| hybrid | test | 85–90 | 1,705 | 85.8 | 87.2 | −1.4 (0.8) | 0.12159 |
| hybrid | test | 90–95 | 1,943 | 92.4 | 92.1 | +0.3 (0.6) | 0.06995 |
| hybrid | test | 95+ | 1,258 | 95.9 | 96.7 | −0.9 (0.3) | 0.03939 |

"Hybrid" is CLA-208's width-dependent anchor: the ask at 2c or less, the mid at 3–7c, and the ask minus 0.37 of the width at 8c+.

**Reading.** Admitting by the mid gives calibrated bands in both windows. The ask's 95c+ band runs 1.2 to 1.6 pp high in both windows: a "96c" leg is really about 95%. At the 95c+ band the mid admits 28% fewer legs than the ask (1,008 against 1,405), and those it admits hit 96.9% against 95.3%. That is the anchor-leg pool.

### 3.2 Quote width at ask 85c+ (P2)

| Window | Width | Legs | Hit % | Ask | Mid | Hit − ask | Hit − mid (SE) |
|---|---|---|---|---|---|---|---|
| train | ≤2c | 6,570 | 90.4 | 91.2 | 90.5 | −0.9 | −0.1 (0.4) |
| train | 3–5c | 3,288 | 92.2 | 93.1 | 91.3 | −0.9 | +0.8 (0.4) |
| test | ≤2c | 3,939 | 91.1 | 91.6 | 90.9 | −0.5 | +0.3 (0.2) |
| test | 3–5c | 1,083 | 89.3 | 92.2 | 90.5 | **−2.9** | −1.2 (1.0) |
| test | 6–7c | 7 | 71.4 | 94.0 | 90.8 | — | — |
| test | 8c+ | 5 | 100 | 95.8 | 85.2 | — | — |

On last pre-game quotes, legs 6c or wider are rare. At build time, about 3 hours before tip, they are not: CLA-208 found 16–18% of 90c+ legs at 8c+ six hours out, and CLA-297 found 81% of Protected floors wider than 2c. CLA-181 found that 8c+ legs were 4–6% of legs but 36–45% of the shortfall. The test window's 3–5c shortfall against the ask (−2.9 pp) is the largest in this table, and it is the drag that compounds on long tickets.

### 3.3 Mid-anchored gap by sport, market and side, mid ≥ 85c (P3, game-clustered SE)

| Sport | Market | Side | Train n | Train gap | Test n | Test gap (SE) |
|---|---|---|---|---|---|---|
| NBA | assists | NO | 509 | −0.4 | 359 | +1.6 (1.2) |
| NBA | assists | YES | 241 | −0.0 | 174 | −1.2 (2.4) |
| NBA | points | NO | 629 | +0.1 | 468 | −0.6 (1.4) |
| NBA | points | YES | 170 | +2.0 | 144 | −1.5 (2.8) |
| NBA | rebounds | NO | 583 | +0.1 | 453 | +0.5 (1.5) |
| NBA | rebounds | YES | 393 | +1.9 | 305 | −0.6 (1.4) |
| NBA | threes | NO | 708 | +0.7 | 508 | +1.5 (1.2) |
| NBA | threes | YES | 178 | +1.9 | 148 | +0.5 (2.4) |
| NCAAB | spread | NO | 2,147 | 0.0 | 788 | −0.8 (1.2) |
| NCAAB | spread | YES | 248 | +4.9 | 151 | −0.8 (2.5) |
| NCAAB | total | NO | 1,253 | +0.6 | 435 | −0.4 (2.5) |
| NCAAB | total | YES | 1,220 | −1.2 | 419 | −0.8 (2.2) |
| NHL | points | NO | 756 | −0.5 | 234 | +4.2 (1.6) |

No cell is outside 2 SE in both windows. **No sport, market or side needs its own offset on the mid.** The NHL points NO +4.2 pp in the test window comes from 24 games, and the training window was −0.5. NBA YES props that rode above the mid in training (+1.9 to +2.0) dropped below it in the test window. That is one more reason not to give unprotected YES props credit; they are barred anyway.

### 3.4 Model against the mid (proxy-to-ask transfer, P4)

Legs with a mid of 85c+, bucketed by `cal_p − mid`:

| Bucket | Window | Legs | Hit % | Mid | Model | Hit − mid (SE) | Hit − model |
|---|---|---|---|---|---|---|---|
| model ≥ 5 pp above | train | 483 | 88.8 | 89.0 | 96.3 | −0.2 (1.5) | −7.5 |
| model ≥ 5 pp above | test | 224 | 88.4 | 89.4 | 96.6 | −1.0 (1.9) | **−8.2** |
| model 2–5 above | test | 320 | 90.3 | 90.8 | 93.8 | −0.5 (1.5) | −3.5 |
| agree (±2) | test | 3,330 | 91.7 | 91.4 | 91.8 | +0.3 (0.3) | −0.0 |
| model 2–5 below | test | 222 | 91.0 | 91.7 | 88.4 | −0.7 (1.2) | +2.6 |
| model ≥ 5 pp below | train | 1,356 | 91.4 | 91.8 | 81.3 | −0.4 (0.7) | +10.2 |
| model ≥ 5 pp below | test | 538 | 92.4 | 92.3 | 81.5 | +0.1 (1.3) | **+10.9** |

In every bucket, hit rate follows the mid. This is FBQ-031's NO EDGE verdict seen leg by leg. A model 7 pp above the market does not make a leg safer, and a model 10 pp below does not make it riskier. **The model is not a selector, a promoter or a veto** (agrees with CLA-306 and CLA-274).

### 3.5 Drift (P5)

Gap against the mid by date, legs with a mid of 90c+:

| Sport | Dates | Mean gap vs mid | SD across dates | Worst date | Mean gap vs model |
|---|---|---|---|---|---|
| NBA | 18 | −0.2 pp | 2.1 | Dec 11, −4.4 (26 legs) | −0.6 |
| NCAAB | 19 | +0.1 | 2.1 | Dec 17, −4.4 (116 legs) | +2.9 |
| NHL | 15 | +0.9 | 6.7 | Dec 9, −13.7 (9 legs) | 0.0 |

The mid has no level bias in any sport; it has daily noise of about 2 pp. NBA's model ran above the mid's calibration on all 18 dates. For NCAAB the sign flips because this set is selected on the mid, not the model (CLA-184's "two sets" trap). The model is over-confident on the legs it rates 90%+ (table 3.6) and under-confident on the legs the market rates 90%+. That fits a level problem in the model, not drift in the market, which is FBQ-043's finding again. A single bad date of −4.4 pp is within about 2 SD and must not trigger anything (rule K1).

### 3.6 NCAAB legs the model rates 90%+ (P6)

| Window | Set | Legs | Hit % | Model | Ask | Mid | Brier model | Brier mid | Brier min(model, ask) |
|---|---|---|---|---|---|---|---|---|---|
| train | all `cal_p` ≥ 0.90 | 3,333 | 91.7 | 94.5 | 93.2 | 92.0 | 0.07623 | 0.07049 | 0.07100 |
| test | all `cal_p` ≥ 0.90 | 1,305 | 91.2 | 94.8 | 92.6 | 91.7 | 0.08048 | **0.07609** | 0.07622 |
| test | kept, min(model, ask) ≥ 0.90 | 1,014 | 93.7 | 95.3 | 95.6 | 94.6 | 0.05878 | 0.05789 | 0.05806 |
| test | dropped by that screen | 291 | 82.5 | 93.3 | 82.3 | 81.5 | | | |
| test | kept, mid ≥ 0.90 | 970 | **94.1** | 95.3 | 95.8 | 94.9 | 0.05471 | 0.05431 | 0.05445 |
| test | dropped by mid | 335 | 82.7 | 93.4 | 83.4 | 82.5 | | | |

The mid screen equals or beats the cap on every line, in both windows. A rule with one anchor for every sport (R1, R2) replaces the NCAAB-specific cap. The cap stays useful in one case only: a leg with no two-sided quote, where `min(cal_p, ask)` is the fallback. That case is research-only.

### 3.7 One fixed set of legs, all anchors (P11): ask 85c+, any width

| Window | Legs | Dates | Hit % | Brier ask | Brier mid | Brier hybrid | Brier model | Brier min(model, mid) | Mid − ask (SE) |
|---|---|---|---|---|---|---|---|---|---|
| train Dec 3–16 | 9,858 | 13 | 91.0 | 0.08082 | 0.08076 | 0.08082 | 0.08307 | 0.08260 | −0.00007 (0.00008) |
| test Dec 17–25 | 4,393 | 7 | 90.8 | 0.08215 | **0.08195** | 0.08194 | 0.08419 | 0.08372 | −0.00020 (0.00009) |
| holdout Dec 26 | 641 | 1 | 90.5 | 0.08371 | 0.08392 | 0.08386 | 0.08382 | 0.08391 | +0.00021 |

On a fixed set the gain from the mid over the ask is small (z about −2.2 in the test window, a tie on Dec 26). Most of the mid's value comes from **which legs it admits** (table 3.1), and from the longer-run evidence: CLA-274 (6,007 legs, mid 0.33 pp under the hit rate, ask 0.68 over) and CLA-208 (the ask over-confident in all 8 checkpoint cells). The model and `min(model, mid)` are worse than the market in both windows.

## 4. Placed legs, tickets and fills

### 4.1 Unique placed legs by class and ask band (P7; gap against the placed ask)

| Class | Band | Dec 1–21 n | gap (SE) | Dec 22–26 n | gap (SE) |
|---|---|---|---|---|---|
| `*PROT` YES | <85c | 99 | −8.9 (1 date) | 93 | −9.6 (3.5) |
| `*PROT` YES | 85–89c | 82 | −5.3 (1 date) | 124 | −1.5 (1.1) |
| `*PROT` YES | 90–95c | 104 | **−7.7** (1 date) | 182 | **−7.2** (0.6) |
| `*PROT` YES | 96c+ | — | — | 85 | **+2.4** (85 of 85) |
| player prop NO | 85–89c | 585 | +1.4 (1.1) | 175 | +0.4 (3.4) |
| player prop NO | 90–95c | 774 | +0.4 (0.9) | 252 | +0.6 (1.6) |
| player prop NO | 96c+ | 24 | −9.0 (6.7) | 120 | −0.2 (0.5) |
| unprotected YES prop | 90–95c | 261 | −1.8 (1.9) | 40 | −2.2 (1.1) |
| game line YES | 90–95c | 110 | −6.0 (3.4) | 20 | −2.3 (7.1) |
| game line NO (spread/total) | 85–89c | 152 | −0.5 (1.7) | 46 | +4.2 (3.2) |
| game line NO (spread/total) | 90–95c | 183 | +1.2 (1.3) | 23 | +3.5 (4.1) |
| game line NO (spread/total) | 96c+ | 16 | +3.5 | — | — |

Classes come from a series-name match (README P7). The placed ask has no bid here, so gaps are against the ask, not the mid.

- **`*PROT` YES at 90–95c** fails in both windows at about −7.5 pp. With κ = 85.2/92.3 = 0.923 and ln κ ≈ ln a, its drag ratio is **r ≈ 1.0**: its true probability is about the square of its ask. CLA-184, 208, 271, 274, 297 and 359 found the same; CLA-297's walk-forward haircut is 6.45c.
- **At 96c+** `*PROT` YES legs went 85 of 85 (CLA-208: 89 of 89; CLA-274: 93 of 93). These counts overlap; they are not independent confirmations. The 96c line was drawn on this same data (CLA-297, 5.2), and selection may play a part.
- **Player-prop NO legs and game-line NO legs hit at or above the ask** in both windows. They are the efficient part of a ticket.
- **Game-line YES at 90–95c** ran 6 pp short in Dec 1–21. That is thin evidence (5 dates), but it points the same way as the 95c+ ask over-statement in 3.1.

### 4.2 Drag ratio by leg class (from 3.2 and 4.1)

| Leg class | κ = hit / ask | r = ln κ / ln a | Use |
|---|---|---|---|
| Tracked leg, width ≤2c | 0.990–0.995 | 0.06–0.11 | Anchor or core |
| Tracked leg, width 3–5c | 0.969–0.990 | 0.14–0.39 | Core only, at mid ≥ 0.90 |
| Player-prop NO, 85–95c (placed) | ≥ 1.0 | ≤ 0 (count as 0) | Core |
| Game-line NO / tail-total NO, 85–95c (placed) | ≥ 1.0 | ≤ 0 (count as 0) | Core or booster |
| `*PROT` YES, 96c+ | ≥ 1.0 | ≤ 0 (count as 0) | Anchor |
| `*PROT` YES, 85–89c | 0.928–0.983 | 0.13–0.45 | Vetoed (V3) |
| `*PROT` YES, 90–95c | 0.917–0.923 | **1.0–1.09** | Vetoed (V3) |
| Game-line YES, 90–95c | 0.935–0.975 | 0.31–0.85 | Mid ≥ 0.95 only |

### 4.3 Placed tickets: misses against the ask (P8, 162 tickets)

| Target rung | Tickets | Stake $ | Mean legs | Expected misses at ask | Realized misses | Wins |
|---|---|---|---|---|---|---|
| under 100x | 62 | 81.41 | 30.1 | 3.89 | **3.90** | 1 |
| 100x | 15 | 17.22 | 36.6 | 4.89 | 5.93 | 0 |
| 250x | 23 | 30.92 | 37.7 | 5.41 | 6.13 | 0 |
| 500x | 30 | 41.17 | 42.3 | 5.62 | 6.60 | 1 |
| 1,000x | 32 | 47.58 | 38.6 | 6.05 | 7.19 | 0 |

Expected misses here are the sum of (1 − ask) over legs. The extra miss on 100x+ tickets is about one per ticket, and it agrees with CLA-184 (6.21 against 5.14 on 131 tickets). Small tickets came out level. A plausible reading is that big tickets reach their multiple with the classes from table 4.2 that carry drag (`*PROT` YES under 96c and wide quotes). I did not test that leg by leg in this brief; it is forward test F4.

### 4.4 RFQ: posted against fair multiple (P9, 223 December fills)

| Fair bucket | Fills | Dates | Median fair | Median posted | Max posted | Posted / fair | Fill − product of asks (median $) | Posted ≥ 900x | Wins |
|---|---|---|---|---|---|---|---|---|---|
| under 25x | 23 | 9 | 11 | 10 | 17 | 1.00 | −0.0003 | 0 | 2 |
| 25–100x | 44 | 12 | 62 | 50 | 91 | 0.80 | 0.0044 | 0 | 0 |
| 100–400x | 63 | 16 | 188 | 120 | 370 | 0.72 | 0.0021 | 0 | 0 |
| 400–1,000x | 34 | 14 | 595 | 385 | 667 | 0.62 | 0.0008 | 0 | 0 |
| 1,000–2,000x | 31 | 13 | 1,356 | 625 | 1,429 | 0.51 | 0.0008 | 5 | 0 |
| 2,000x+ | 28 | 11 | 4,262 | 833 | 1,429 | 0.17 | 0.0010 | 12 | 0 |

- A **posted 1,000x rung is reached on only 17 of 59 fills at 1,000x+ fair,** and the price above 2,000x fair is close to flat, with a median posted near 833x. CLA-297 saw three-sport 1,000X tickets with fair multiples of 21,195x to 38,301x fill at 526x. Each extra leg at that level adds misses and almost no payout.
- Under 25x fair, fills sit at the product of asks. This matches CLA-181 and CLA-311, which found that small tickets fill at the product.
- **Wins:** 2 of 23 under 25x; 0 of about 200 at 25x fair or more.

## 5. Rung arithmetic and what each rule is worth

For a target posted multiple M, take the fair multiple F needed from table 4.4. With a multiple-weighted mean drag `r̄`:

- P(win) = F^−(1 + r̄)
- Expected return per $1 = M × P(win)
- Expected misses at the ask ≈ ln F
- Legs needed at a mean ask ā ≈ ln F / (−ln ā)

### 5.1 Rung table (P10; posted/fair ratios 0.72, 0.62, 0.51, and 0.33 assumed for 1,000x)

| Posted | Fair needed | Misses at ask | Legs at ā 0.92 / 0.88 / 0.85 | P(win), r̄ = 0 | r̄ = 0.063 | r̄ = 0.39 | r̄ = 1.0 | $ back per $1, r̄ = 0.063 |
|---|---|---|---|---|---|---|---|---|
| 100x | 139 | 4.9 | 59 / 39 / 30 | 0.72% | 0.53% | 0.11% | 0.005% | $0.53 |
| 250x | 403 | 6.0 | 72 / 47 / 37 | 0.25% | 0.17% | 0.024% | 0.0006% | $0.43 |
| 500x | 980 | 6.9 | 83 / 54 / 42 | 0.10% | 0.066% | 0.007% | 0.0001% | $0.33 |
| 1,000x | ~3,030 | 8.0 | 96 / 63 / 49 | 0.033% | 0.020% | 0.0014% | ~0 | $0.20 |

Placed tickets used 30–42 legs (table 4.3), which implies a mean ask of 0.85–0.87. So in practice the rungs are built from the 85–89c band, where every 1 pp of shortfall costs the most per leg.

### 5.2 Worked example A: a posted 250x NBA-only ticket, $2.50 stake

The legs are illustrative classes, not real players.

| Build | Legs | Log-multiple from each class | r for the class | P(win) | Expected value of the $2.50 |
|---|---|---|---|---|---|
| A1: rules applied. 5 anchors (`*PROT` YES at 96–97c, mid ≥ 0.95, width ≤2c), 30 core NO props at 88–92c (width ≤2c), 3 tail-total NO boosters at 90c | 38 | ln 403 = 6.0 in total | ≈0.06 | 0.17% | $1.06 |
| A2: same, but 10 of the core legs swapped for `*PROT` YES at 90–95c | 38 | 0.80 of the 6.0 from the swapped legs | 1.0 on that 0.80, 0.06 on the rest | 0.08% | $0.51 |
| A3: as A1, but every core leg on a 3–5c quote | 38 | 6.0 | ≈0.39 | 0.024% | $0.15 |

Arithmetic for A2: the drag on the swapped part is e^−0.80 = 0.449. On the rest it is e^(−0.06 × 5.2) = 0.732. So P(win) = 0.449 × 0.732 / 403 = 0.082%, against A1's 0.698 / 403 = 0.173%.

**What the rules buy:** about twice the win probability of A2, and about seven times that of A3, at the same posted multiple. **What they do not buy:** a positive expected value. A1 still returns about $1.06 of each $2.50 staked.

### 5.3 Worked example B: the safer rung is at its cap; switch the player

Player X has `*PROT` points 20+ at 97c (anchor) and 25+ at 91c. Rule E2 (section 7) caps any one leg at 2 tickets per wave. X's 20+ leg is already on two tickets, so it is capped. The builder must **not** take X 25+ (r ≈ 1.0, and it is a tighter rung) or an unprotected X 20+ YES (barred). It takes the next player Y whose `*PROT` floor has an ask of 96c+ and a width of 2c or less. If no such Y exists, the anchor slot is filled with a game-line NO or player-prop NO at mid ≥ 0.95. CLA-305 and CLA-306 found the switch-player rule +14.6 to +34 pp better than the tighter rung on these replays.

### 5.4 Worked example C: NHL tail-total booster

Take an NHL game NO on Over 9.5 goals at an ask of 94c, bid 93c, width 1c, mid 0.935, with goalies confirmed. It passes B1 (mid ≥ 0.90, width ≤ 3c, one per game). It adds ln(1/0.94) = 0.062 log-multiple at r ≈ 0. A second booster from the same game (NO Over 8.5 goals) is nested on the same total. It is priced at the hardest rung only (FBQ-032) and vetoed by I2. A booster from a different game is independent (CLA-087: cross-game correlation is about zero) and is allowed, up to 3 per ticket.

## 6. Dabble 16-leg slips

| No-vig band | Slates ≤ Dec 5: legs, hit %, no-vig % | Slates after Dec 5: legs, hit %, no-vig % |
|---|---|---|
| 90%+ | 43, 97.7, 91.2 | — |
| 80–90% | 56, 87.5, 85.0 | — |
| 70–80% | 101, 76.2, 76.7 | 4, 75.0, 70.7 |
| under 70% | 86, 53.5, 63.8 | 275, 64.7, 58.2 |

- On 19 slates with at least 16 priced legs, the top 16 by no-vig hit **216 against 211.3 expected** (11.4 per slip). **0 of 19 slips hit 16 of 16**; 4 hit 14 or more.
- On the 6 slates where a choice existed (more than 16 priced legs, model values present): no-vig ranking hit 68, model ranking 67, and `min(model, no-vig)` ranking 76. That is a shadow lead on about 100 legs, not a rule.
- Late slates hold far fewer 80%+ priced legs, and the no-vig probability **under-stated** legs under 70% by 6.5 pp (275 legs, 8 slates). Treat that as a note, not a correction: one regime, few slates.
- **Trap:** on early slates the stored `p_model` sits near 0.35 for legs with a no-vig of 0.70–0.90, so it is probably for the other side. Do not read the early model column.

## 7. The rules

All thresholds are on build-time quotes: the last two-sided pre-game quote at or before ticket build. Every rule is shadow until Blaine approves it.

### 7.1 Leg probability

- **R1 — leg probability.** p_leg = m when w ≤ 7c. For `*PROT` YES with a < 0.96, p_leg = a − 0.065 (CLA-297 walk-forward haircut). With no two-sided quote: Kalshi leg not admissible (V1). For a research or Dabble NCAAB leg with no quote, use min(`cal_p`, a, 0.945).
- **R2 — admission on p_leg, never on the ask or the model.** Tiers:
  - **ANCHOR**: p_leg ≥ 0.95 and w ≤ 2c; or `*PROT` YES with a ≥ 0.96 and w ≤ 3c.
  - **CORE**: 0.90 ≤ p_leg < 0.95 and w ≤ 5c; or 0.85 ≤ p_leg < 0.90 and w ≤ 2c, only for player-prop NO, game-line NO, or tail-total NO.
  - **BOOSTER**: tail-total or alt-spread NO extremes with p_leg ≥ 0.90 and w ≤ 3c (B1).
  - Everything else is rejected.
- **R3 — model.** `cal_p` is logged as `model_minus_mid`. It never ranks, admits or vetoes a leg (table 3.4).
- **R6 — NCAAB (research and Dabble only).** Admit at m ≥ 0.90. `min(cal_p, a) ≥ 0.90` is the no-quote fallback. Never on a live Kalshi ticket.

### 7.2 Vetoes

- **V1 — unpriced or proxy.** No executable own-side Kalshi quote: no Kalshi leg. Sportsbook-implied, synthetic or "proxy" prices do not qualify (FBQ-031, FBQ-033).
- **V2 — width.** w ≥ 6c: veto. 3–5c: CORE only, never ANCHOR.
- **V3 — Protected YES below 96c.** Veto. A YES player prop must be `*PROT` and a ≥ 0.96. Otherwise switch player; never a tighter rung and never unprotected.
- **V4 — game-line YES.** Admit only at m ≥ 0.95 (table 4.1).
- **V5 — in-play or stale quote.** The quote time must be before tip, and its age at build time 20 minutes or less (Kalshi lags ESPN injury news by 10–20 minutes, CLA-114).
- **V6 — player NO ceiling traps.** No player NO ceiling legs whose rung is inside the player's recent range. The standing order bars them; this brief adds nothing to it.

### 7.3 Independence and exposure

- **I1 — one ticket, one sport** (split-sport rule, FBQ-016; three-sport tickets fill about 0.31 log above prediction, CLA-297).
- **I2 — nested ladders.** At most one rung per player × stat × side, and one per game total line × side. If two are present, price only the hardest (FBQ-032).
- **I3 — same player.** At most one YES leg per player per ticket (same-player YES stacks −3.8 pp, CLA-282; CLA-346). NO legs on different stats of one player are allowed, up to 2.
- **I4 — same game.** At most 6 legs per game, and no game supplies more than 35% of ln F. Same-game NBA player legs are independent of the mid (CLA-348); the cap is for slate risk. In NHL, at most 1 leg per power-play unit pair (correlation 0.21 against 0.05, CLA-340).
- **E1 — per-leg dollar exposure.** The summed stakes of live tickets that contain a leg must not exceed 40% of the wave's total stake, and a leg's worst-case loss must not exceed $ cap = 0.4 × wave stake. Example: a wave of 8 tickets at $2.50 is $20.00, so the per-leg cap is $8.00, i.e. 3 tickets.
- **E2 — reuse.** A leg may appear on at most 2 tickets in a wave. Reused legs ran −2.9 pp (CLA-361; a lead, not proven). If the safer rung is capped, switch player (example B).
- **B1 — boosters.** At most 3 per ticket and 1 per game; tail-total NO at p_leg ≥ 0.90 and w ≤ 3c; NHL boosters only after the goalie check (around 2:30 PM PT).

### 7.4 Ticket construction

- **T1 — rung to fair multiple.** Fair target F* = 140x for posted 100x, 400x for 250x, 1,000x for 500x, and 3,000x for 1,000x. The 1,000x rung gets a flag, `RUNG_PRICE_UNSTABLE`, because its posted multiple is not predictable (table 4.4).
- **T2 — no three-sport mega tickets** (same as I1).
- **T3 — greedy fill.** Start with the anchors. Then add legs in ascending order of r, breaking ties by higher p_leg, then ticker. Stop when Σ −ln a ≥ ln F*. If the pool cannot reach ln F* with r̄ ≤ 0.15, do not build that rung (`RUNG_NOT_REACHABLE_CLEAN`); offer the next lower rung instead.
- **T4 — expected misses.** Record μ = Σ(1 − p_leg). If μ > 1.15 × ln F*, the ticket is carrying drag; rebuild it.

### 7.5 Dabble

- **D1 — exactly 16 legs** from two-sided no-vig prices. Rank by no-vig descending, ties by ticker. At most 1 leg per player and 3 per game.
- **D2 — short of 16.** If fewer than 16 priced legs exist, fill the rest from model-only legs at p_model − 0.07 and flag `DABBLE_UNPRICED_FILL`. CLA-274 found model 80%+ Dabble legs hit 80.0% against 87.1% claimed.
- **D3 — NHL slates** wait for goalie and injury reports (around 2:30 PM PT).
- **D4 — shadow only:** break ties by `min(model, no-vig)`.

### 7.6 Kill and demotion rule

**K1 — kill rule.** For each class × sport, keep a rolling 5-date gap of hit against p_leg, with at least 500 legs. If it is below −2.0 pp and the date-clustered z is below −2.5, demote the class one tier for the next slate. Lift the demotion when the next 5-date window is above −1.0 pp. No single date triggers K1; the SD by date is 2.1 pp (table 3.5).

## 8. Pre-bet audit and post-mortem

Pre-bet checks, each written into the immutable pre-bet snapshot:

1. Every leg has `p_leg`, its source, w, quote age, and tier. Missing fields block the ticket, which is better than an audit that is always BLOCK. CLA-297 found all 27 live receipts on Dec 27 were BLOCK, mostly over calibrated-probability fields; this audit records `p_leg_src` instead.
2. Count of V1–V6 vetoes in the final ticket: must be 0.
3. `n_prot_yes_under_96c` = 0; `n_yes_unprotected` = 0; NCAAB legs = 0; sports = 1.
4. μ (expected misses at p_leg) against ln F*, r̄, and fair against target posted.
5. Exposure: per-leg ticket count ≤ 2 and per-leg dollars within E1, using the wave ledger.

Post-mortem for each settled ticket:

- Realized misses against μ.
- Each missed leg tagged by tier, class, width bucket and `model_minus_mid` bucket.
- Fill price against the product of asks.
- K1 ledger update.

A miss on an ANCHOR leg gets its own line, because the ANCHOR tier's expected hit rate is 96%+.

## 9. Shadow output and reference code

### 9.1 Leg row — `cla369.leg.v1` (one per candidate leg per build)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `as_of`, `slate`, `sport`, `game_id`, `ticker`, `side`, `series` | strings | Identity; `as_of` is the build time |
| `cls` | string | `PROT_YES`, `PROP_NO`, `GAME_NO`, `TAIL_NO`, `GAME_YES`, `PROP_YES_UNPROT` |
| `ask`, `bid`, `mid`, `width_c`, `quote_age_min` | numbers | Build-time quote |
| `p_leg`, `p_leg_src` | number, string | R1 (`mid`, `prot_haircut`, `ncaab_fallback`) |
| `kappa`, `r_drag` | numbers | p_leg / ask; ln κ / ln ask |
| `tier` | string | `ANCHOR`, `CORE`, `BOOSTER`, `REJECT` |
| `vetoes` | array | `V1` … `V6` codes |
| `model_p`, `model_minus_mid` | numbers | Logged only (R3) |
| `nest_key`, `player_key`, `pp_unit` | strings | For I2–I4 |
| `y` | 0/1/null | Filled at grading |

### 9.2 Ticket row — `cla369.ticket.v1`

Fields: `ticket_id`, `wave`, `label`, `rung_posted`, `fair_target`, `fair_actual`, `n_legs`, `n_by_tier`, `sports`, `mu_misses`, `ln_fair`, `r_bar`, `p_win_est`, `ev_per_usd_est`, `n_veto`, `n_prot_yes_under_96c`, `max_legs_per_game`, `max_game_share_lnF`, `exposure_max_usd`, `reuse_max`, `flags` (`RUNG_PRICE_UNSTABLE`, `RUNG_NOT_REACHABLE_CLEAN`, `DRAG_REBUILD`), `stake_usd`, `fill_price`, and after settlement `misses`, `won`.

### 9.3 Dabble row — `cla369.dabble16.v1`

Fields: `slate`, `legs[16]` (each with `p_novig`, `p_model`, `src`), `exp_hits`, `n_unpriced_fill`, `nhl_goalie_ok`, then `hits` after settlement.

### 9.4 Reference Python (unexecuted; Python was refused in this runner)

```python
import math

def p_leg(leg):
    a, b = leg.get("ask"), leg.get("bid")
    if a is None or b is None or b > a:
        if leg["sport"] == "ncaab" and leg.get("cal_p") is not None and a is not None:
            return min(leg["cal_p"], a, 0.945), "ncaab_fallback"   # research/Dabble only
        return None, "unpriced"
    w = a - b
    if leg["cls"] == "PROT_YES" and a < 0.96:
        return a - 0.065, "prot_haircut"
    return (a + b) / 2.0, "mid"

def tier_and_vetoes(leg, p, src):
    v = []
    a, b = leg.get("ask"), leg.get("bid")
    if src == "unpriced":
        v.append("V1")
    w = round(((a or 0) - (b or 0)) * 100)
    if a is not None and b is not None and w >= 6:
        v.append("V2")
    if leg["cls"] == "PROP_YES_UNPROT" or (leg["cls"] == "PROT_YES" and (a or 0) < 0.96):
        v.append("V3")
    if leg["cls"] == "GAME_YES" and (p or 0) < 0.95:
        v.append("V4")
    if leg.get("in_play") or (leg.get("quote_age_min") or 0) > 20:
        v.append("V5")
    if v or p is None:
        return "REJECT", v
    if (p >= 0.95 and w <= 2) or (leg["cls"] == "PROT_YES" and a >= 0.96 and w <= 3):
        return "ANCHOR", v
    if leg["cls"] == "TAIL_NO" and p >= 0.90 and w <= 3:
        return "BOOSTER", v
    if (0.90 <= p < 0.95 and w <= 5) or (0.85 <= p < 0.90 and w <= 2 and leg["cls"] in ("PROP_NO", "GAME_NO", "TAIL_NO")):
        return "CORE", v
    return "REJECT", v

FAIR_TARGET = {100: 140, 250: 400, 500: 1000, 1000: 3000}

def build_ticket(pool, rung, wave_counts, max_reuse=2, max_per_game=6, max_boosters=3):
    target = math.log(FAIR_TARGET[rung])
    cand = []
    for leg in pool:
        p, src = p_leg(leg)
        t, v = tier_and_vetoes(leg, p, src)
        if t == "REJECT" or wave_counts.get(leg["ticker"], 0) >= max_reuse:
            continue
        a = leg["ask"]
        r = math.log(p / a) / math.log(a) if p < a else 0.0
        cand.append(dict(leg, p_leg=p, tier=t, r=max(r, 0.0)))
    if len({c["sport"] for c in cand}) > 1:
        raise ValueError("I1: build one ticket per sport")
    order = sorted(cand, key=lambda c: (c["tier"] != "ANCHOR", c["r"], -c["p_leg"], c["ticker"]))
    chosen, lnF, per_game, nests, yes_players, boosters = [], 0.0, {}, set(), set(), {}
    for c in order:
        if lnF >= target:
            break
        g = c["game_id"]
        if per_game.get(g, 0) >= max_per_game or c["nest_key"] in nests:
            continue
        if c["side"] == "yes" and c.get("player_key") and c["player_key"] in yes_players:
            continue
        if c["tier"] == "BOOSTER" and (sum(boosters.values()) >= max_boosters or boosters.get(g, 0) >= 1):
            continue
        add = -math.log(c["ask"])
        game_ln = sum(-math.log(x["ask"]) for x in chosen if x["game_id"] == g)
        if game_ln + add > 0.35 * target:
            continue
        chosen.append(c); lnF += add
        per_game[g] = per_game.get(g, 0) + 1; nests.add(c["nest_key"])
        if c["side"] == "yes" and c.get("player_key"):
            yes_players.add(c["player_key"])
        if c["tier"] == "BOOSTER":
            boosters[g] = boosters.get(g, 0) + 1
    if lnF < target:
        return None, "RUNG_NOT_REACHABLE_CLEAN"
    r_bar = sum(c["r"] * -math.log(c["ask"]) for c in chosen) / lnF
    mu = sum(1 - c["p_leg"] for c in chosen)
    flags = []
    if rung >= 1000: flags.append("RUNG_PRICE_UNSTABLE")
    if r_bar > 0.15: flags.append("RUNG_NOT_REACHABLE_CLEAN")
    if mu > 1.15 * target: flags.append("DRAG_REBUILD")
    return dict(legs=chosen, ln_fair=lnF, r_bar=r_bar, mu_misses=mu,
                p_win_est=math.exp(-(1 + r_bar) * lnF), flags=flags), None
```

Known gaps in this port: no unit tests (they could not be run); the per-leg dollar cap E1 has to be enforced by the wave loop, which is not shown; and the class labels have to come from the pool's series table, not the regex in README P7.

## 10. Promotion criteria and sealed forward tests

Standing rule: forward t ≥ 3.0, every tested version counted in the multiple-testing ledger, and one untouched holdout. I count **this brief as 6 new tested versions**: the ask, mid and hybrid anchors; the width veto; the `*PROT` < 96c veto; and the Dabble `min(model, no-vig)` tie-break.

Sealed forward tests, scored on slates from Dec 27 onward once Blaine allows them to be opened. None of their results has been looked at.

| Test | Prediction (registered here) | Pass | Fail |
|---|---|---|---|
| F1 mid admission | Legs admitted by mid in each band hit within ±1.0 pp of mean mid | ≥ 2,000 legs, ≥ 8 dates, every band within ±1.0 pp, and Brier(mid) − Brier(ask) on the fixed set < 0 with t ≤ −3.0 | Any band outside ±2.0 pp |
| F2 width veto | Ask 85c+ legs at 3–5c hit at least 1.5 pp under the ask | t ≤ −3.0 on the ask gap | Gap above −0.5 pp |
| F3 `*PROT` YES < 96c veto | 90–95c `*PROT` YES legs (on tickets or shadowed) hit at least 4 pp under the ask; 96c+ hit at least 96% | t ≤ −3.0 on ≥ 300 legs, ≥ 6 dates | Gap above −2.0 pp |
| F4 ticket drag | Rule-built shadow tickets: realized misses − μ (at p_leg) within ±0.4 per ticket; placed tickets with ≥ 5 vetoed legs run at least 0.7 misses over the ask | Both, on ≥ 60 tickets, ≥ 6 dates | Rule-built tickets over-run μ by > 0.8 |
| F5 RFQ map | Posted/fair medians stay within ±0.10 of table 4.4 per bucket | ≥ 60 fills, ≥ 4 dates | Any bucket moves by > 0.20 |
| F6 Dabble tie-break | `min(model, no-vig)` beats no-vig on choice slates | t ≥ 3.0 on hits per slip, ≥ 15 choice slates | Not ahead after 15 slates |

Promotion order if Blaine approves: F3 and F2 first (vetoes only remove legs and never add risk), then F1 (an anchor change that touches every leg), and F4 last (ticket construction). The `*PROT` veto needs Blaine's explicit decision in any case: the standing order makes `*PROT` mandatory on YES props, and this rule bars most of them below 96c.

## 11. Limits

- **Holdout.** Dec 26 is one date (641 legs). The test window is 7–8 dates. All SEs are rough.
- **Placed-leg classes** come from a series-name regex, and placed legs have no bid, so their gaps are against the ask.
- **The 96c `*PROT` line and the 6.45c haircut** were drawn on overlapping December data by earlier briefs. Not pre-registered.
- **The RFQ posted/fair medians** come from 223 fills over 16 dates, with nested ticket families. The 1,000x ratio (0.33) is my assumption between buckets.
- **Ticket-level EV numbers** assume independent legs. Placed big tickets over-ran their asks by about one miss, which these formulas do not capture beyond r̄.
- **No NFL, NCAAF or MLB tracked panel** with two-sided quotes exists here; those sports take R1 as written but have no table of their own. MLB has no legs in season.
- **Dabble numbers** rest on 19 slates (6 choice slates), and the early model field is suspect.
- **Python was refused.** The port in 9.4 is unexecuted.

## 12. Files

- `research/claude_architect/reports/CLA-369_scripts/README.md`: programs P1–P12 with check values and traps.
- No other output files. Inputs are listed in section 2.
