# CLA-372 — Leg-selection rules: Current gaps (from MASTER_FINDINGS.md and queue.json)

Claude Architect, Worker 5. Written 2026-12-27, 8:34–9:20 PM PT. Research and specification only. I placed no bets, sent or accepted no RFQs, opened no SQLite database, edited no production code, restarted nothing, and did not commit or push. No result for a game dated Dec 27 or later was read; every input stops at Dec 26. Under the 12:36 PM PT hold, nothing here goes live until Blaine has seen it and said yes.

## Executive summary

The "Current gaps" heading of `research/discovery/2026-12-24_discovery.md` (lines 5–9) lists four gaps. (1) Every study is NO EDGE at executable prices. (2) 90%+ legs need calibrated joint math: use the ask or 0.94–0.95, not the raw model. (3) RFQ fill against fair falls with leg count and same-game concentration; big-combo pricing is the main drag. (4) The recent wins are only conditional, for example "NBA NO miss0 +5.90 pp". CLA-369 (Worker 8, one hour earlier) turned the Dec 26 "Gap context" heading into rules. This brief does not repeat that work. It tests the parts of the Dec 24 list that CLA-369 did not test: **same-game concentration in the RFQ price**, the **NBA NO claim**, and **which vetoed legs actually cost placed tickets their wins**. It also restates everything as one rule set for the 100x/250x/500x/1,000x ladders and the 16-leg Dabble slip.

1. **Same-game concentration is a pricing cost. Leg count is not.** I fitted log(product of asks ÷ fill price) on 298 pregame, all-core fills posted at 25x+ (Nov 1–Dec 26, 18 days, date-clustered SE). Controlling for the fair multiple, a ticket where one game supplies **more than 25% of the legs** fills **0.43 log units worse** (SE 0.11, z −3.7). Legs over 30 add nothing (−0.015, SE 0.044). In bins, a share of 10–25% costs −0.13 (SE 0.10, not distinct from ≤10%), 25–40% costs −0.53 (SE 0.10) and 40%+ costs −0.44 (SE 0.14). The effect held walk-forward: −0.37 fitted before Dec 14, −0.48 refitted on Dec 14–26. Adding the structure terms cut out-of-sample squared error from 0.270 to 0.171. The sign held in all six month × multiple cells with fills on both sides.
2. **That cost is price only, not accuracy.** On 162 placed tickets, excess misses over the asks were the same with or without a high same-game share: +0.43 vs +0.41 per ticket through Dec 19, and +1.28 vs +1.28 on Dec 20–26. Same-game legs do not miss more often; the RFQ desk just pays less for them. For the same posted multiple, a share above 25% needs about **1.9 times the fair multiple**, which is about 0.65 more expected misses and **about half the win probability**.
3. **Two or more sports costs a smaller amount:** −0.20 (SE 0.13) with the share control in, −0.22 (SE 0.12) in the binned fit, the same in both walk-forward halves. This partly supports the note's 3-sport vs 1-sport gap (0.514 vs 0.860). Once fair multiple and concentration are controlled, the sport effect is about a third of that raw gap.
4. **The NBA NO "conditional win" does not replicate.** Placed NBA player NO legs at 80–99c hit +0.2 pp over the ask before Dec 20 (1,118 legs, SE 1.0) and +0.8 pp on Dec 20–26 (643, SE 1.4). NBA line NO legs: +1.9 (69) and −0.3 (140). No NBA NO uplift belongs in leg pricing.
5. **The leg probability is the mid.** On 26,977 tracked legs, the test-half (Dec 19–26) hit rate was within 0.8 pp of the mid in every NBA and NCAAB cell of 250+ legs except NCAAB 95–98c, where the mid was 1.6 pp *under* the hit rate. On NBA the ask sat 0.9–1.7 pp above the hit rate and lost to the mid on Brier in all three bands. On NCAAB the ask edged the mid by 0.0001–0.0002 because NCAAB hits ran above the mid. The NBA 85–90c band ran +1.6 pp over the mid in training and −0.1 in test, so a fitted offset would have hurt. The model (`cal_p`) and min(model, mid) never beat the mid by more than 0.0001 and lost clearly on NCAAB. This answers the "use ask or 0.94–0.95" gap: use the mid. The ask is a close second; the model and fixed caps are worse.
6. **Protected YES under 96c is the one veto that changes ticket outcomes.** On the 162 tickets, *PROT YES legs under 96c missed **116 times against 73.3 expected at their asks** (614 ticket-legs). That is 43 excess misses, while all admitted legs together ran 453 against 430.6. On Dec 20–26, placed *PROT YES legs at 90–95c hit 85.0% against an ask of 92.3% (286 legs, SE 2.7). At 96c+ they hit 92 of 92. Six of the 160 losing tickets missed **only** on legs the veto set below would have removed.
7. **Dabble:** legs used at 80%+ hit 88.4% against 87.9% claimed (121 legs). Legs whose probability came from the stored `manifest_model_p` hit 56.6% against 65.0% (410 legs). Across 49 complete 16-leg slips, none hit 16 of 16 and the best was 15. Rank by the two-sided no-vig price; never by the manifest model.
8. **No rule here creates an edge.** With clean legs and a game share of 25% or less, the pricing model gives a posted 250x ticket a win chance of about 0.19% and about $0.47 back per $1. With a share above 25% that halves to about 0.09% and $0.24. The rules raise the win chance at each rung; they do not make the tickets positive EV. That matches gap 1.

New shadow rules from this brief: **S1** (game share ≤ 25% of legs) and **S2** (prefer one sport). Rule **N1** drops any NBA NO uplift. Everything else in section 9 restates CLA-359/363/369 rules that these data still support, with the evidence re-measured here.

---

## 1. The four gaps and the rule each becomes

| Gap in the Dec 24 note | What this brief measured | Rule |
|---|---|---|
| G1. Every study is NO EDGE at executable prices; Dec 1–16 real-ask legs lose after fees | Admitted placed legs hit 0.3–1.1 pp over the ask in the 85–95c NO bands. Tickets still lose because of the RFQ haircut (section 3) and Protected leakage (section 7) | **R0**: no leg is admitted on a claimed edge. Rank legs on calibration and drag, never on quote EV. Stake is a dollar amount Blaine sets; nothing here sizes up |
| G2. 90%+ legs need calibrated joint math (NCAAB raw p over-stated about 3.5x on joint chance; use ask or 0.94–0.95) | Mid within 0.8 pp of hits in every large test cell except NCAAB 95–98c (mid 1.6 pp low). NCAAB `cal_p` is now *below* hits at mid 90%+ (90.2 vs 92.6) | **R1**: p_leg = mid. **R2**: admit on the mid. NCAAB stays off live tickets |
| G3. RFQ fill/fair falls with leg count and same-game concentration (median 0.514 for 3-sport vs 0.860 for 1-sport) | Concentration above 25% costs 0.43 log; 2+ sports cost 0.20; leg count costs nothing once the fair multiple is controlled | **S1** game share ≤ 25%; **S2** one sport preferred; **T1** rung-to-fair map with the structure penalty |
| G4. Recent wins are conditional only (NBA NO miss0 +5.90 pp) | +0.2 pp and +0.8 pp, both within one SE of zero | **N1**: no NBA NO uplift, NBA NO legs priced at the mid like every other class |

The two papers the note cites (leg-count markup in Kalshi parlays; calibration shifting near expiry) support S1/T1 and the pregame quote-age veto V6. I did not re-read them (web access is withheld in this runner).

## 2. Data, splits and method

| Source (under `research/claude_architect/reports/`) | Rows used | Dates | Used for |
|---|---|---|---|
| `CLA-079_scripts/obs.jsonl` | 298 pregame all-core fills posted 25x+ (333 at any multiple) | Nov 1–Dec 26, 18 placement days | Fill price `P`, product of asks `A`, legs, games, max legs per game, sports |
| `CLA-359_scripts/placed_legs_d26.jsonl` | 5,789 unique placed legs at 80–99c (NBA 3,729; NHL 980; NFL 539; NCAAF 38; NCAAB 503 reported apart) | Nov 15–Dec 26 | Leg calibration by class, band and half |
| `CLA-274_scripts/panel_trk26.jsonl` | 26,977 graded tracked legs; 16,000+ at mid 85c+ | Dec 3–26 | Mid vs ask vs model anchors |
| `CLA-361_scripts/tickets.jsonl` | 162 fully priced, graded placed tickets (5,784 ticket-legs) | Nov 30–Dec 26 | Veto attribution, accuracy by structure |
| `CLA-088_scripts/legs_all.jsonl` | 1,040 graded legs on 16-leg Dabble slips; 49 complete slips | Nov–Dec | Dabble calibration |

- **Splits.** Pricing: train before Dec 14, test Dec 14–26 (197/101 fills). Leg tables: train to Dec 19, test Dec 20–26 (the window when *PROT legs were placed). Tracked panel: train to Dec 18, test Dec 19–26. Thresholds on vetoes come from earlier briefs (CLA-359, 363, 369) and were not refit here. The 25% share cut was chosen in this brief (P7), so it is in-sample.
- **Standard errors.** Fills: date-clustered sandwich (18 days). Legs: game-clustered. Tickets: ticket-level (no day clustering, so they are too small).
- **Placed legs are the builder's picks,** not a random sample, so class gaps mix price error with selection.
- **Python was refused** ("requires approval"). Every number comes from inline `jq` programs; the bodies and check values are in `CLA-372_scripts/README.md`. The Python in section 12 has not been run.
- **Multiple testing.** 16 families, 179 cells, 4 confirmatory tests, logged in `CLA-372_scripts/multiple_testing_ledger.jsonl`. Nothing is promoted.
- **Trap found.** In `placed_legs_d26.jsonl` NCAAB is tagged `cbb`. A filter on `"ncaab"` silently keeps every NCAAB leg. My first leg table had that error; every table below uses the corrected filter except table 4.3, which says so.
- **Scope.** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. No other sport appears in any table. MLB has no priced placed legs in the window (all MLB rows have no ask), so no MLB number appears.

## 3. Gap 3: what the RFQ desk charges for ticket structure

Notation: fair multiple F = 1/A, where A is the product of the asks. Posted multiple M = 1/P. Efficiency r = A/P = M/F: the share of the at-ask fair multiple that the fill pays. r = 1 means the fill paid the product of the asks.

### 3.1 Raw medians (pregame, all-core, every leg priced; 333 fills)

| Grouping | Cells (n, median r) |
|---|---|
| Legs | ≤5: 4, 1.01 · 6–10: 12, 1.00 · 11–20: 66, 0.63 · 21–35: 82, 0.59 · 36+: 169, 0.48 |
| Posted multiple | <25x: 34, 1.01 · 25–100x: 61, 0.73 · 100–300x: 78, 0.65 · 300–1,000x: 127, 0.38 · 1,000x+: 33, 0.41 |
| Max game share of legs | ≤25%: 213, 0.63 · 25–50%: 94, 0.31 · 50–99%: 26, 0.46 |
| Sports | 1: 148, 0.50 · 2: 118, 0.63 · 3: 67, 0.55 |

These are confounded. Big November tickets were often one sport and concentrated, so the raw sport column even points the wrong way. Section 3.2 controls for the fair multiple and the month.

### 3.2 Within month × posted band (fills at 25x+; median r, n)

| Month, posted band | Game share ≤ 25% | Game share > 25% | 1 sport | 2+ sports |
|---|---|---|---|---|
| Nov, 100–300x | 0.75 (5) | 0.33 (17) | 0.67 (12) | 0.41 (10) |
| Nov, 300x+ | 0.42 (38) | 0.23 (41) | 0.29 (76) | 0.47 (3) |
| Dec, 25–100x | 0.76 (39) | 0.64 (18) | 0.96 (9) | 0.72 (48) |
| Dec, 100–300x | 0.72 (42) | 0.55 (14) | 0.86 (8) | 0.65 (48) |
| Dec, 300x+ | 0.55 (68) | 0.24 (12) | 0.71 (21) | 0.43 (59) |

Concentration is worse in all five cells with fills on both sides (and in the sixth, Nov 25–100x, 2 vs 2). The sport effect is worse in four of five, and the exception has 3 fills.

### 3.3 Regression (P5, P7): ln r on the fair multiple and structure, date-clustered SE

| Term | P5 coefficient (SE) | P7 coefficient (SE) |
|---|---|---|
| constant | 1.873 (0.337) | 1.955 (0.293) |
| ln fair multiple | −0.391 (0.044) | −0.387 (0.043) |
| game share > 25% | **−0.427 (0.114)** | — |
| game share 10–25% (vs ≤10%) | — | −0.132 (0.103) |
| game share 25–40% | — | **−0.529 (0.097)** |
| game share > 40% | — | −0.442 (0.144) |
| 2+ sports | −0.197 (0.130) | −0.215 (0.122) |
| legs > 30 | −0.015 (0.044) | — |
| December | +0.070 (0.144) | +0.069 (0.131) |
| ≤3 games | +0.073 (0.065) | — |

N = 298 fills, 18 days. Bin counts for P7: 38, 156, 68 and 36 fills.

- **Walk-forward (P6).** Train before Dec 14 (197 fills): share −0.369, sports −0.196. Refit on Dec 14–26 (101): share −0.475, sports −0.191. Predicting the test fills from the train fit, adding structure cut the mean squared error of ln r from 0.270 (fair multiple only) to 0.171.
- **Reading.** The haircut is a function of the fair multiple (−0.39 per log unit, i.e. the posted multiple grows only as F^0.61) plus a concentration charge. Leg count has no effect of its own: a 40-leg ticket and a 25-leg ticket at the same fair multiple fill at the same price. Gap 3's leg-count markup is the fair-multiple effect.

### 3.4 Price, not accuracy (P16)

| Placed tickets | Game share ≤ 25% | Game share > 25% |
|---|---|---|
| Nov 30–Dec 19: tickets, misses, expected at ask, excess (SE) | 95, 5.22, 4.79, +0.43 (0.18) | 32, 4.28, 3.87, +0.41 (0.39) |
| Dec 20–26 | 14, 7.71, 6.44, +1.28 (0.65) | 21, 7.57, 6.29, +1.28 (0.54) |

The concentrated tickets miss no more often than their asks imply, relative to the other tickets. This matches CLA-348 (same-game NBA player legs independent of the mid), CLA-359 (different players in one game: residual ρ 0.017) and CLA-268 (same-game costs price, not accuracy). So the desk is charging for a correlation that these legs do not show, and S1 avoids that charge. Same-player stacks are a different matter: two Protected floors on one player have ρ 0.34 (CLA-359). That is rule I3.

### 3.5 What the charge is worth at each rung

From the P7 fit, ln M = 0.613 ln F + 2.024 + structure. To post the same M:

- game share 25–40% instead of 10–25%: ln F rises by 0.397/0.613 = 0.65, so F is **×1.91**, about 0.65 more expected misses, and P(win) falls by 1.91^1.06 ≈ **×0.50**;
- 2+ sports: ln F rises by 0.215/0.613 = 0.35, F ×1.42, P(win) ×0.69.

## 4. Gap 2: the leg probability

### 4.1 Tracked legs (P11), width ≤ 5c, bands by mid; test half Dec 19–26

| Sport, mid band | n | Hit | Mid | Ask | `cal_p` | Hit − mid (SE) | Brier mid | Brier ask | Brier `cal_p` | Brier min(`cal_p`, mid) |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA 85–90 | 835 | 87.3 | 87.4 | 88.3 | 87.8 | −0.1 (1.3) | 0.11011 | 0.11027 | 0.11039 | 0.11020 |
| NBA 90–95 | 858 | 92.3 | 92.2 | 93.2 | 92.7 | +0.1 (1.0) | 0.07107 | 0.07122 | 0.07123 | 0.07110 |
| NBA 95–98 | 264 | 95.5 | 96.1 | 97.2 | 96.6 | −0.7 (1.2) | 0.04369 | 0.04388 | 0.04375 | 0.04370 |
| NCAAB 85–90 | 376 | 88.3 | 87.5 | 88.4 | 86.1 | +0.8 (2.0) | 0.10356 | 0.10338 | 0.10998 | 0.10874 |
| NCAAB 90–95 | 503 | 92.6 | 92.3 | 93.2 | 90.2 | +0.4 (1.3) | 0.06843 | 0.06835 | 0.07457 | 0.07436 |
| NCAAB 95–98 | 351 | 98.0 | 96.4 | 97.3 | 93.8 | +1.6 (0.8) | 0.01993 | 0.01973 | 0.02487 | 0.02512 |
| NHL 85–90 | 75 | 86.7 | 87.6 | 88.4 | 88.8 | −0.9 (3.9) | 0.11512 | 0.11603 | 0.11563 | 0.11488 |
| NHL 90–95 | 70 | 98.6 | 92.5 | 93.4 | 93.3 | +6.1 (2.4) | 0.01768 | 0.01658 | 0.01673 | 0.01774 |

Training half (to Dec 18), the largest cells: NBA 85–90 (1,827) +1.6 pp over the mid (SE 0.7); NBA 90–95 (1,537) −0.2; NCAAB 90–95 (2,138) −0.5; NCAAB 85–90 (1,513) −0.8; NHL 85–90 (438) +0.4; NHL 90–95 (379) +0.1.

- The mid is within 1 pp of the hit rate in every cell of 250+ legs in both halves, except NBA 85–90 in training (+1.6), which **reversed** to −0.1 in test, and NCAAB 95–98 in test (+1.6). An offset fitted on the training half would have been wrong in the test half. That matches CLA-361's walk-forward offsets (worse at 95–98c).
- On NBA the ask over-states the hit rate by 0.9–1.7 pp and loses to the mid on Brier in all three bands. On NCAAB the ask is 0.1–0.6 pp over the hit rate at 85–95c and *under* it at 95–98c, so it edges the mid on Brier by 0.0001–0.0002. Pooled over all tracked 90c+ legs, CLA-274 found the mid ahead (0.06007 vs 0.06013). Per leg that is small, but over a 40-leg NBA ticket a 1 pp over-statement per leg makes the joint at ask about e^(40 × 0.011) ≈ 1.5 times too high.
- **NCAAB `cal_p` is now conservative,** 2–3 pp under the hit rate at mid 90%+. The note's "raw p over-states" gap was about legs selected *by* the model (CLA-369: model 90%+ NCAAB legs hit 91.2% against 94.8% claimed). Selecting by the mid avoids it either way.
- The NHL 90–95 test cell (+6.1 on 70 legs, few slates) is noise until it repeats; no rule uses it.

### 4.2 Placed legs (P8), ex-NCAAB, hit − ask by class and band (game-clustered SE)

| Class | Band | Train to Dec 19: n, gap (SE) | Test Dec 20–26: n, gap (SE) |
|---|---|---|---|
| Player NO | 80–84 | 376, −1.2 (2.2) | 96, +4.3 (4.0) |
| Player NO | 85–89 | 755, +1.8 (1.1) | 277, −0.6 (1.9) |
| Player NO | 90–95 | 872, +0.4 (1.1) | 428, +1.1 (1.2) |
| Player NO | 96–99 | 106, −3.3 (2.6) | 122, −0.1 (1.2) |
| Standard player YES | 80–84 | 139, +0.5 (3.5) | 53, **−12.3 (7.0)** |
| Standard player YES | 85–89 | 283, +0.7 (1.9) | 63, −3.0 (4.5) |
| Standard player YES | 90–95 | 396, −0.5 (1.4) | 41, −4.4 (5.0) |
| *PROT YES | 80–84 | — | 147, **−8.2 (4.8)** |
| *PROT YES | 85–89 | — | 206, −3.0 (2.3) |
| *PROT YES | 90–95 | — | 286, **−7.4 (2.7)** |
| *PROT YES | 96–99 | — | 92, +2.5 (92 of 92) |
| Line NO | 80–84 | 48, −3.0 (6.7) | 74, −6.0 (5.1) |
| Line NO | 85–89 | 36, +4.6 (5.4) | 77, −0.3 (4.0) |
| Line NO | 90–95 | 42, +0.9 (4.3) | 41, +3.0 (3.3) |
| Line YES | 80–84 | 26, −1.5 (8.0) | 34, +0.5 (6.4) |
| Line YES | 85–89 | 29, +1.7 (5.4) | 34, +1.0 (6.9) |
| Line YES | 90–95 | (fewer than 25) | 25, −4.0 (6.2) |

### 4.3 Game-line legs at 85–95c by family (P9; this table includes NCAAB, all dates Nov 15–Dec 26)

| Family, side | n | Hit | Ask | Gap (SE) |
|---|---|---|---|---|
| Game total YES | 186 | 86.6 | 90.3 | −3.8 (3.6) |
| Game total NO | 152 | 92.1 | 89.6 | +2.5 (2.6) |
| Spread NO | 259 | 88.8 | 90.0 | −1.2 (2.1) |
| Team total YES | 42 | 85.7 | 89.0 | −3.3 (5.3) |
| Team total NO | 25 | 96.0 | 88.8 | +7.2 (5.2) |

By sport, same filter: NCAAB YES −5.0 (172, SE 3.7); NBA NO +4.0 (126, SE 2.9). YES on totals is under its ask, and NO on totals is over it. That is the direction of CLA-363's game-total YES lead and of CLA-364's team-tail booster lead. Neither is significant here; they stay leads.

### 4.4 Drag ratio by class (P12, ex-NCAAB, Nov 15–Dec 26)

`burn = ln(hit)/ln(ask)`: the number of real misses per miss the ask implies, in log terms. 1.0 is fair. Above 1 the leg returns less win probability than it adds in multiple. (CLA-361's κ is the reciprocal.)

| Class | 80–84c | 85–89c | 90–95c | 96–99c |
|---|---|---|---|---|
| Player NO | 1.01 (472) | **0.90** (1,032) | **0.91** (1,300) | 1.57 (228) |
| *PROT YES | 1.54 (147) | 1.25 (207) | **2.04** (287) | 0 (94, no misses) |
| Standard player YES | 1.19 (192) | 1.00 (346) | 1.12 (437) | 1.21 (54) |
| Line NO | 1.30 (122) | 0.89 (113) | 0.75 (83) | — |
| Line YES | 1.02 (60) | 0.89 (63) | 0.88 (41) | — |

Reading for selection: fill a rung with player NO and line NO at 85–95c, plus *PROT YES only at 96c+. A *PROT YES at 90–95c burns about two misses for every one its price pays for. Player NO filler at 96c+ burns 1.6 (CLA-357's "95c+ filler loses").

## 5. Gap 4: the NBA NO conditional win (P10)

| NBA NO, excluding *PROT, 80–99c | Train to Dec 19: n, hit, ask, gap (SE) | Test Dec 20–26 |
|---|---|---|
| Player NO | 1,118, 89.9, 89.7, +0.2 (1.0) | 643, 91.4, 90.6, +0.8 (1.4) |
| Line NO | 69, 88.4, 86.5, +1.9 (5.9) | 140, 85.7, 86.0, −0.3 (3.3) |

The +5.90 pp claim came from a narrow conditional cut ("miss0"). On every placed NBA NO leg, the gap is within one SE of zero in both halves. Rule **N1**: NBA NO legs get no uplift and are priced at the mid like any other leg. Section 4.3's NBA line NO +4.0 includes Nov 15–Dec 19 and is not separate evidence.

## 6. Gap 1: the rung arithmetic and what the rules buy

From the P7 fit (December level), with r̄ the mean drag (burn − 1) of the legs, P(win) ≈ F^−(1 + r̄). The rows use r̄ = 0.06, about the admitted-leg level.

| Posted | Structure | Fair F needed | Expected misses at ask (ln F) | P(win) | $ back per $1 | Expected value of a $2.50 ticket |
|---|---|---|---|---|---|---|
| 250x | 1 sport, game share 10–25% | 373 | 5.9 | 0.19% | $0.47 | $1.18 |
| 250x | 1 sport, game share 25–40% | 712 | 6.6 | 0.095% | $0.24 | $0.59 |
| 250x | 2+ sports, game share 10–25% | 529 | 6.3 | 0.13% | $0.32 | $0.81 |
| 500x | 1 sport, game share 10–25% | 1,155 | 7.1 | 0.057% | $0.28 | $0.71 |
| 500x | 1 sport, game share 25–40% | 2,207 | 7.7 | 0.029% | $0.14 | $0.36 |
| 1,000x | 1 sport, game share 10–25% | 3,577 | 8.2 | 0.017% | $0.17 | $0.43 |
| 1,000x | 1 sport, game share 25–40% | 6,836 | 8.8 | 0.009% | $0.09 | $0.22 |

- **100x is outside the fit.** The log-linear model puts F under M at 100x (F 84), which the fills do not support. Use CLA-369's empirical map for 100x (F ≈ 140) and apply the same ×1.9 concentration and ×1.4 multi-sport factors.
- **1,000x is unstable.** No fill in CLA-369's 223 December fills posted above 1,429x, and above 2,000x fair the posted multiple was nearly flat. The 1,000x row is an extrapolation; it carries the flag `RUNG_PRICE_UNSTABLE`.
- **Legs needed** ≈ ln F ÷ (−ln ā). At 250x with F 373 and mean ask 0.88 that is 46 legs; at a 25–40% share, 51 legs.
- **r̄ = 0.06 is conservative.** It is CLA-369's working value. The admitted classes in table 4.4 run at burn 0.9–1.0 (r̄ near 0 or below), but placed tickets still ran 0.4–1.3 misses over their asks (table 3.4).
- **What the rules buy.** At a fixed posted multiple, S1 roughly doubles the win chance, and V1 (no *PROT YES under 96c) adds more: ten *PROT legs at 90–95c (0.81 of log-multiple at burn 2.04) lift r̄ by about 0.13 on a 250x ticket, multiplying P(win) by 373^−0.13 ≈ 0.45. **What they do not buy:** positive EV. Every row returns less than $1 per $1.

## 7. Which vetoes would have changed placed tickets (P13, P14)

The veto set, with thresholds from CLA-359/363/369 (not refit here), applied to the 5,784 legs on 162 placed tickets:

| Veto | Ticket-legs | Hit | Mean ask | Misses | Expected at ask | Misses per unit ln multiple |
|---|---|---|---|---|---|---|
| Admitted (no veto) | 3,008 | 84.9 | 85.7 | 453 | 430.6 | 0.94 |
| V1 *PROT YES under 96c | 614 | 81.1 | 88.1 | **116** | **73.3** | **1.46** |
| V2 player NO filler at 96c+ | 68 | 89.7 | 96.3 | 7 | 2.5 | 2.75 |
| V3 line/tail leg under 85c | 377 | 75.1 | 77.5 | 94 | 84.9 | 0.97 |
| V4 NCAAB | 758 | 88.0 | 89.3 | 91 | 81.4 | 1.03 |
| V5 game share over 25% (leg beyond the cap) | 959 | 85.5 | 86.6 | 139 | 128.2 | 0.99 |

By half (hit − ask, pp): V1 −6.9 on Dec 20–26 (614; all *PROT legs fall in that window); V2 −13.2 before Dec 20 (42) and +4.0 after (26); V3 −3.0 (349) and +4.8 (28); V4 −1.4 and +0.2; V5 −1.0 and −1.3; admitted −1.0 and +0.3.

- **V1 does the work.** It removes 11% of ticket-legs but carries 43 of the 99 misses in excess of the asks across all six rows (admitted legs carry 22). V2's sample is tiny, but its drag is consistent with section 4.4.
- **V3, V4 and V5 hit about at their asks.** V3 and V4 rest on earlier briefs' forward results and on the standing order (V4). V5 is a pricing rule (section 3), not an accuracy veto. It shows here only as a check that the extra same-game legs are not worse legs.
- **Ticket level (V1–V4).** 102 of 162 tickets carried at least one vetoed leg. Per ticket, 4.07 misses came from admitted legs and 1.48 from vetoed ones. Two tickets won. Six lost **only** on vetoed legs: with those legs removed they would have survived, at a lower multiple. 17 more lost on exactly one admitted miss. This is the post-mortem split the audit should write (section 11).

## 8. Dabble 16-leg slips (P15)

| Probability band used (`pf`) | Legs | Hit | `pf` | Brier |
|---|---|---|---|---|
| under 60% | 323 | 57.6 | 55.3 | 0.246 |
| 60–70% | 429 | 60.8 | 64.7 | 0.238 |
| 70–80% | 167 | 73.1 | 76.0 | 0.197 |
| 80%+ | 121 | **88.4** | **87.9** | 0.098 |

| Source of `pf` | Legs | Hit | `pf` |
|---|---|---|---|
| `p_est` | 566 | 71.0 | 68.3 |
| `manifest_model_p` | 410 | **56.6** | **65.0** |
| `blend_p` | 64 | 65.6 | 57.4 |

| League, side | Legs | Hit | `pf` |
|---|---|---|---|
| NBA less | 474 | 60.1 | 65.2 |
| NBA more | 89 | 62.9 | 57.9 |
| NHL less | 339 | 70.5 | 71.3 |
| NHL more | 100 | 69.0 | 59.7 |

- 49 complete slips averaged 10.5 expected hits. Hits per slip: 5 (2), 6 (2), 7 (5), 8 (4), 9 (4), 10 (9), 11 (4), 12 (6), 13 (7), 14 (5), 15 (1). None hit 16.
- A 16-leg slip at a mean probability of 0.66 wins about 0.13% of the time; at 0.88 it wins about 13%. Accuracy per leg is the whole game.
- The manifest model over-stated by 8.4 pp; NBA "less" legs by 5.1 pp. CLA-274 and CLA-369 found two-sided no-vig 80%+ legs hit 91.9% (99 legs) and the top 16 by no-vig hit at expectation. **D1:** rank by two-sided no-vig; **D2:** a leg whose only probability is the manifest model enters at `p − 0.08`, and only to complete 16.

## 9. The rules

Every rule is shadow until Blaine approves it. Thresholds are on build-time quotes: the last two-sided pregame quote at or before ticket build. Ask a, bid b, width w = a − b, mid m = (a + b)/2.

### 9.1 Leg probability and admission

- **R0 — no edge claims.** No leg is admitted or ranked on a model-over-price edge or quote EV (G1). The model is logged as `model_minus_mid` only.
- **R1 — p_leg = m** when w ≤ 5c. *PROT YES with a < 0.96 is vetoed (V1), so it needs no haircut. With no two-sided quote the leg is not admissible on Kalshi.
- **R2 — admission tiers on p_leg** (same as CLA-369 R2):
  - ANCHOR: *PROT YES at a ≥ 0.96 and w ≤ 3c; or any NO leg at m ≥ 0.95 and w ≤ 2c.
  - CORE: player-prop NO or game-line NO at 0.85 ≤ m < 0.95 and w ≤ 5c (w ≤ 2c below 0.90).
  - BOOSTER: independent extreme tail-total or alt-spread NO at m ≥ 0.90, w ≤ 3c (B1).
  - Anything else is rejected.
- **N1 — no class uplifts.** NBA NO (section 5) and every other "conditional win" are priced at the mid. A class gets a non-zero offset only through the promotion path in section 13.

### 9.2 Vetoes

- **V1 — *PROT YES under 96c.** Veto. A YES player prop must be `*PROT` at a ≥ 0.96. If none qualifies for that player, **switch to a different player**; never drop to a tighter rung, and never use an unprotected YES.
- **V2 — player NO filler at 96c+.** Not admitted as filler (burn 1.57). Allowed only as an ANCHOR when m ≥ 0.97 and w ≤ 1c, at most 2 per ticket.
- **V3 — line or tail leg under 85c.** Veto (burn 1.30 for line NO at 80–84c).
- **V4 — NCAAB on live Kalshi tickets.** Veto (standing order). Research and Dabble only.
- **V5 — standard (unprotected) YES player props.** Veto (standing order; −12.3 pp at 80–84c in the test half).
- **V6 — stale or in-play quote.** Quote time before start, and quote age at build 20 minutes or less (CLA-114: Kalshi lags ESPN injury news by 10–20 minutes).
- **V7 — width.** w ≥ 6c: veto.
- **V8 — player NO ceiling traps.** No NO ceiling whose rung sits inside the player's recent range (standing order).

### 9.3 Independence and exposure

- **S1 — game share (new).** No game supplies more than **25% of a ticket's legs**: `max_g n_g ≤ floor(0.25 × n)`. A 40-leg ticket can hold at most 10 legs from one game. A slate with fewer than 4 games cannot build a clean rung; the builder offers the next lower rung or a smaller ticket (`RUNG_NOT_REACHABLE_S1`).
- **S2 — one sport preferred (new).** Build single-sport tickets when the pool allows. A two-sport ticket is allowed only if the single-sport pool cannot reach ln F* under S1 and V1–V8. Its F* is raised ×1.42 (section 3.5). Three-sport tickets: never.
- **I1 — nested ladders.** At most one rung per player × stat × side and one per game-total line × side; price only the hardest rung (FBQ-032).
- **I2 — same player.** At most one YES leg per player per ticket (Protected–Protected same-player ρ 0.34, CLA-359). At most 2 NO legs per player, on different stats.
- **I3 — game-script pairs.** No spread with its own team total, and no moneyline with its own spread (CLA-359 section 5.2). A game total with a spread is allowed.
- **B1 — boosters.** At most 3 per ticket and 1 per game. Each booster counts toward its game's S1 share. NHL boosters (for example NO Over 9.5 goals) only after the goalie check, around 2:30 PM PT.
- **E1 — reuse across a wave.** A leg may sit on at most 2 tickets in one wave (reused legs −2.9 pp, CLA-361, a lead). If the safer rung of a player is at this cap, switch players.
- **E2 — dollar exposure.** Summed stakes of the wave's tickets that contain one leg ≤ 40% of the wave's total stake. Example: 8 tickets at $2.50 is $20.00 in the wave, so one leg can sit on tickets worth at most $8.00. E1 already limits a leg to $5.00 there.

### 9.4 Ticket construction for the ladders

- **T1 — target fair multiple.** F* by rung for a single-sport ticket meeting S1: 100x → 140 (CLA-369 empirical), 250x → 373, 500x → 1,155, 1,000x → 3,577 with `RUNG_PRICE_UNSTABLE`. A two-sport ticket multiplies F* by 1.42. A build that breaks S1 is not offered.
- **T2 — greedy fill.** Order the anchors first, then CORE legs ascending by class burn (table 4.4), ties by higher m, then ticker. Add a leg only if S1, S2, I1–I3, B1, E1 and E2 still hold. Stop when Σ −ln a ≥ ln F*. If the pool runs out first, do not build the rung.
- **T3 — expected misses.** μ_mid = Σ(1 − m). If μ_mid > 1.15 × ln F*, the ticket carries too much drag: rebuild with fewer, cleaner legs.
- **T4 — predicted posted multiple.** Log `M_hat = exp(0.613 ln F + 2.024 + structure)` from the P7 fit. If the RFQ quote comes back more than 0.5 log units below M_hat, flag `RFQ_QUOTE_LOW`. The flag is information for Blaine; research workers never send or accept RFQs.

### 9.5 Dabble 16

- **D1 — exactly 16 legs,** ranked by two-sided no-vig probability, ties by ticker. At most 1 leg per player and 3 per game.
- **D2 — fill-ins.** If fewer than 16 no-vig-priced legs exist, a manifest-model leg enters at `p_model − 0.08` and is flagged `DABBLE_MODEL_FILL`. If the 16th leg is under 0.60 after that, report the slip as weak; Blaine decides.
- **D3 — NHL slates** wait for goalie and injury reports (around 2:30 PM PT).

### 9.6 Kill rule

- **K1.** For each class × sport, keep a rolling 5-date gap of hit against p_leg, minimum 300 legs. If the gap is below −2.0 pp and z < −2.5, demote the class one tier for the next slate; restore it when the next window is above −1.0 pp. One date never triggers K1.

## 10. Worked examples

All legs are illustrative classes, not real players or live quotes. Stakes are in dollars.

**Example A — a posted 250x NBA-only ticket, $2.50 stake, five-game slate.**
The pool has 5 games. S1 allows at most `floor(0.25 × n)` legs per game. Target ln F* = ln 373 = 5.92.

- *Build A1 (rules applied):* 4 *PROT YES anchors at 96–97c (one per player, different games) give 0.14 of log-multiple. 2 NO Over tail-total boosters at 90c (games 1 and 2) give 0.21. 44 player NO legs at 86–90c (mean ask 0.88, 0.128 each) give 5.62. Total 5.97 ≥ 5.92 on 50 legs, with at most 12 from one game (24%; the cap is `floor(12.5)` = 12, so 5 games × 12 = 60 slots are enough). Predicted posted 250x. P(win) ≈ 373^−1.06 ≈ 0.19%. Expected value of the $2.50 is about $1.18. A four-game slate could not hold 50 legs under S1 (4 × 12 = 48), so on four games the builder offers 100x instead (`RUNG_NOT_REACHABLE_S1`).
- *Build A2 (concentrated):* the same classes, but 19 of the 50 legs come from the marquee game (38%). To post 250x the desk now needs F ≈ 712. That means about 5 more legs (ln(712/373) = 0.65, at 0.128 per leg), about 0.65 more expected misses, and P(win) ≈ 0.095%: half of A1, for the same $2.50 and the same posted multiple.
- *Build A3 (with *PROT YES under 96c):* A1 with 10 core NO legs swapped for *PROT YES at 90–95c. The swapped legs carry about 0.81 of the 5.92 log-multiple at burn 2.04, so r̄ rises from 0.06 to about (0.81 × 1.04 + 5.11 × 0.06)/5.92 ≈ 0.19. P(win) ≈ 373^−1.19 ≈ 0.085%, under half of A1.

**Example B — the safer rung is at its cap; switch the player.** Player X has `*PROT` points 20+ at 97c and 25+ at 91c. X 20+ is already on two tickets in this wave (E1 cap). The builder must not take X 25+ (V1: 91c, burn about 2.0, and a tighter rung) or an unprotected X 20+ YES (V5). It takes player Y's `*PROT` floor at 96c+ and w ≤ 3c, from a game that still has room under S1. If no Y qualifies, the anchor slot goes to a NO leg at m ≥ 0.95, w ≤ 2c.

**Example C — an NHL tail-total booster.** NO on Over 9.5 goals at a 94c ask, 93c bid, goalies confirmed after 2:30 PM PT. It passes B1 (m 0.935 ≥ 0.90, w 1c) and adds 0.062 log-multiple. It counts as one leg of that game toward S1. A second NO from the same game (Over 8.5) is a nested rung and fails I1. A booster from a different game is allowed, up to 3 per ticket (cross-game correlation is about zero, CLA-087).

**Example D — post-mortem of a lost 500x ticket.** A 48-leg ticket lost with 9 misses against 7.1 expected at the asks. The audit splits the misses: 4 from 8 *PROT YES legs at 90–95c (expected 0.62: V1 legs), 5 from 40 admitted legs (expected 6.5). The verdict is `LOST_BROAD` (two or more admitted misses), but the excess columns show where the damage came from: the vetoed legs ran +3.4 misses over their asks and the admitted legs −1.5. The ticket would still have lost without the V1 legs, but the V1 breach is logged against the builder. A different ticket whose only misses were 2 *PROT YES legs at 92c gets `LOST_ON_VETOED`: it would have survived, at a lower multiple, under the rules. One admitted miss and nothing else gets `LOST_ON_ONE_ADMITTED`: variance at the asks, with no rule failure.

**Example E — Dabble 16 on an NBA + NHL night.** The pool has 23 two-sided legs at no-vig 0.62–0.93 and 5 legs with only a manifest-model value. D1 takes the 16 highest no-vig legs, with at most 1 per player and 3 per game. If the 16th is at 0.64 and a model-only leg says 0.75, it enters as 0.67 (D2) and wins the slot, with `DABBLE_MODEL_FILL` set. Expected hits are the sum of the 16 probabilities; the slip is reported with P(16 of 16) as the product. On NHL slates the slip is final only after the 2:30 PM PT goalie report.

## 11. Pre-bet audit and post-mortem

**Pre-bet checks.** Each is written into the immutable pre-bet snapshot. A missing field blocks the ticket.

1. Every leg has `p_leg` (= mid), `p_leg_src`, w, quote time and age, tier, class and game code.
2. V1–V8 vetoes in the final ticket: 0. `n_prot_yes_under_96c` = 0; `n_yes_unprotected` = 0; NCAAB legs = 0; `protected_picks` = true.
3. `game_share_max` ≤ 0.25 (S1); `n_sports` = 1, or 2 with `S2_waiver` set; nested-rung, same-player and game-script checks pass.
4. `lnF`, `F_target`, `mu_mid`, `M_hat` and `structure_penalty_ln` are recorded. `mu_mid ≤ 1.15 × ln F*`.
5. Wave checks: per-leg ticket count ≤ 2, per-leg dollar exposure ≤ 40% of the wave stake, and no exact duplicate ticket (ticker set) already placed.

**Post-mortem** (after settlement):

1. Misses split by `admitted` and `vetoed_class`, each against its expected misses at ask and at mid.
2. Verdict: `WON`, `LOST_ON_VETOED` (every miss on a vetoed leg), `LOST_ON_ONE_ADMITTED` (one admitted miss), or `LOST_BROAD` (two or more admitted misses).
3. Fill audit: ln(A/P) against the prediction from section 3.3; the residual is logged.
4. Feeds: each graded leg goes to the K1 rolling window, and each fill residual to the S1 forward test (section 13).

## 12. Shadow output schema and prototype

### 12.1 `cla372.leg.v1` (one row per candidate leg per build)

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `"cla372.leg.v1"` |
| `build_ts` | str | ISO time of the build |
| `ticker`, `side` | str | Kalshi contract and side |
| `sport`, `series`, `game` | str | `game` = event code shared by every contract on one game |
| `cls` | str | `PROT_YES`, `PLAYER_NO`, `LINE_NO`, `LINE_YES`, `TAIL_NO`, `PLAYER_YES_STD` |
| `ask`, `bid`, `width`, `mid` | float | Build-time quote |
| `quote_age_min` | float | Minutes since the quote |
| `p_leg`, `p_leg_src` | float, str | `mid` (R1) |
| `model_p`, `model_minus_mid` | float | Logged only (R0) |
| `burn_class` | float | From table 4.4 for `cls` × band |
| `tier` | str | `ANCHOR`, `CORE`, `BOOSTER`, `REJECT` |
| `veto` | list[str] | V1–V8 codes that fired |
| `player_key`, `stat`, `rung` | str, str, float | For I1/I2 |

### 12.2 `cla372.ticket.v1` (one per built ticket)

| Field | Definition |
|---|---|
| `rung` | 100, 250, 500 or 1000 |
| `n_legs`, `n_games`, `n_sports` | Counts |
| `game_share_max` | max over games of legs in the game ÷ `n_legs` |
| `lnF` | Σ −ln ask |
| `F_target` | T1 value (×1.42 for two sports) |
| `structure_penalty_ln` | −0.132, −0.529 or −0.442 by share bin, plus −0.215 if 2+ sports |
| `M_hat` | exp(0.613 lnF + 2.024 + `structure_penalty_ln`) |
| `mu_mid`, `mu_ask` | Σ(1 − mid), Σ(1 − ask) |
| `rbar` | Multiple-weighted mean of (burn − 1) |
| `p_win_hat` | exp(−lnF × (1 + rbar)) |
| `stake_usd` | Dollars |
| `ev_usd_hat` | `stake_usd × M_hat × p_win_hat` |
| `flags` | `RUNG_PRICE_UNSTABLE`, `RUNG_NOT_REACHABLE_S1`, `S2_waiver`, `RFQ_QUOTE_LOW` |
| `audit` | `PASS` or `BLOCK:<reasons>` |

### 12.3 `cla372.postmortem.v1`

`ticket_id`, `won`, `misses_admitted`, `exp_admitted_ask`, `misses_vetoed`, `exp_vetoed_ask`, `verdict`, `fill_P`, `fill_lnr`, `fill_lnr_pred`, `fill_resid`.

### 12.4 Prototype Python (specification; not executed, because Python was refused in this runner)

```python
"""CLA-372 shadow leg/ticket rules. Research only: reads candidate legs, writes shadow rows.
Never places orders, never sends or accepts RFQs."""
import math
from collections import Counter, defaultdict

BURN = {  # table 4.4, ex-NCAAB, Nov 15 - Dec 26
    ("PLAYER_NO", "85-89"): 0.90, ("PLAYER_NO", "90-95"): 0.91, ("PLAYER_NO", "80-84"): 1.01,
    ("PLAYER_NO", "96-99"): 1.57, ("PROT_YES", "96-99"): 1.00, ("LINE_NO", "85-89"): 0.89,
    ("LINE_NO", "90-95"): 0.75, ("TAIL_NO", "90-95"): 0.90,
}
F_TARGET = {100: 140.0, 250: 373.0, 500: 1155.0, 1000: 3577.0}
SHARE_PEN = [(0.10, 0.0), (0.25, -0.132), (0.40, -0.529), (1.01, -0.442)]

def band(a):
    return "80-84" if a < 0.85 else "85-89" if a < 0.90 else "90-95" if a < 0.96 else "96-99"

def leg_row(leg):
    a, b = leg["ask"], leg.get("bid")
    w = None if b is None else round(a - b, 4)
    m = None if b is None else (a + b) / 2
    veto = []
    if leg["cls"] == "PROT_YES" and a < 0.96: veto.append("V1")
    if leg["cls"] == "PLAYER_NO" and a >= 0.96 and not (m and m >= 0.97 and w <= 0.01): veto.append("V2")
    if leg["cls"] in ("LINE_NO", "LINE_YES", "TAIL_NO") and a < 0.85: veto.append("V3")
    if leg["sport"] == "ncaab": veto.append("V4")
    if leg["cls"] == "PLAYER_YES_STD": veto.append("V5")
    if leg.get("quote_age_min", 99) > 20 or leg.get("in_play"): veto.append("V6")
    if w is None or w >= 0.06: veto.append("V7")
    if leg.get("ceiling_trap"): veto.append("V8")
    tier = "REJECT"
    if not veto:
        if leg["cls"] == "PROT_YES" and a >= 0.96 and w <= 0.03: tier = "ANCHOR"
        elif leg["side"] == "no" and m >= 0.95 and w <= 0.02: tier = "ANCHOR"
        elif leg["cls"] == "TAIL_NO" and m >= 0.90 and w <= 0.03: tier = "BOOSTER"
        elif leg["cls"] in ("PLAYER_NO", "LINE_NO") and 0.85 <= m < 0.95 and (w <= 0.05 if m >= 0.90 else w <= 0.02):
            tier = "CORE"
    return {**leg, "schema": "cla372.leg.v1", "width": w, "mid": m, "p_leg": m, "p_leg_src": "mid",
            "burn_class": BURN.get((leg["cls"], band(a)), 1.0), "tier": tier, "veto": veto}

def share_penalty(share):
    for hi, pen in SHARE_PEN:
        if share <= hi: return pen
    return SHARE_PEN[-1][1]

def fits(ticket, leg, n_final_guess, usage, wave_cap=2):
    games = Counter(l["game"] for l in ticket)
    if games[leg["game"]] + 1 > math.floor(0.25 * max(n_final_guess, len(ticket) + 1)): return False  # S1
    if len({l["sport"] for l in ticket} | {leg["sport"]}) > 1: return False                          # S2 (strict)
    key = (leg.get("player_key"), leg.get("stat"), leg["side"])
    if key[0] and any((l.get("player_key"), l.get("stat"), l["side"]) == key for l in ticket): return False  # I1
    if leg["side"] == "yes" and leg.get("player_key") and any(
            l.get("player_key") == leg["player_key"] and l["side"] == "yes" for l in ticket): return False  # I2
    if leg["tier"] == "BOOSTER" and (sum(l["tier"] == "BOOSTER" for l in ticket) >= 3 or any(
            l["tier"] == "BOOSTER" and l["game"] == leg["game"] for l in ticket)): return False            # B1
    if usage[leg["ticker"]] >= wave_cap: return False                                                     # E1
    return True

def build_ticket(pool, rung, usage, mean_ask_guess=0.88):
    target = math.log(F_TARGET[rung])
    n_guess = int(math.ceil(target / -math.log(mean_ask_guess)))
    legs = [leg_row(l) for l in pool]
    order = sorted([l for l in legs if l["tier"] != "REJECT"],
                   key=lambda l: (l["tier"] != "ANCHOR", l["burn_class"], -l["mid"], l["ticker"]))
    ticket, lnF = [], 0.0
    for leg in order:
        if lnF >= target: break
        if fits(ticket, leg, n_guess, usage):
            ticket.append(leg); lnF += -math.log(leg["ask"])
    if lnF < target:
        return {"schema": "cla372.ticket.v1", "rung": rung, "audit": "BLOCK:RUNG_NOT_REACHABLE_S1"}
    n = len(ticket)
    share = max(Counter(l["game"] for l in ticket).values()) / n
    pen = share_penalty(share)
    rbar = sum((l["burn_class"] - 1.0) * -math.log(l["ask"]) for l in ticket) / lnF
    mu_mid = sum(1 - l["mid"] for l in ticket)
    flags = ["RUNG_PRICE_UNSTABLE"] if rung == 1000 else []
    audit = "PASS" if share <= 0.25 and mu_mid <= 1.15 * target else "BLOCK:S1_or_T3"
    for l in ticket: usage[l["ticker"]] += 1
    return {"schema": "cla372.ticket.v1", "rung": rung, "legs": [l["ticker"] for l in ticket],
            "n_legs": n, "n_games": len({l["game"] for l in ticket}), "n_sports": 1,
            "game_share_max": round(share, 3), "lnF": round(lnF, 4), "F_target": F_TARGET[rung],
            "structure_penalty_ln": pen, "M_hat": round(math.exp(0.613 * lnF + 2.024 + pen), 1),
            "mu_mid": round(mu_mid, 3), "mu_ask": round(sum(1 - l["ask"] for l in ticket), 3),
            "rbar": round(rbar, 4), "p_win_hat": math.exp(-lnF * (1 + rbar)), "flags": flags, "audit": audit}

def postmortem(ticket_legs, won, fill_P):
    adm = [l for l in ticket_legs if not l["veto"]]; vet = [l for l in ticket_legs if l["veto"]]
    ma = sum(1 - l["y"] for l in adm); mv = sum(1 - l["y"] for l in vet)
    verdict = "WON" if won else "LOST_ON_VETOED" if ma == 0 else "LOST_ON_ONE_ADMITTED" if ma == 1 else "LOST_BROAD"
    A = math.prod(l["ask"] for l in ticket_legs)
    return {"schema": "cla372.postmortem.v1", "won": won, "misses_admitted": ma,
            "exp_admitted_ask": sum(1 - l["ask"] for l in adm), "misses_vetoed": mv,
            "exp_vetoed_ask": sum(1 - l["ask"] for l in vet), "verdict": verdict,
            "fill_P": fill_P, "fill_lnr": math.log(A / fill_P)}

# usage = defaultdict(int)  # one per wave
```

Known simplifications in this spec: `fits` applies S1 against a guessed final leg count, so a ticket that ends shorter than the guess can exceed 25%. That is why `build_ticket` re-checks the share and blocks. `n_sports` is forced to 1 because the strict S2 branch is on; a two-sport build needs `F_target × 1.42` and the `S2_waiver` flag.

## 13. Promotion criteria and sealed forward tests

The standing rule applies: forward t ≥ 3.0, every version counted, one untouched holdout, Blaine's yes before anything reaches a live ticket.

| Rule | Forward test (data from Dec 27 on, graded only after the research seal is lifted) | Pass |
|---|---|---|
| S1 game share | Residual ln(A/P) of every new pregame all-core fill at 25x+ against the fair-multiple-only fit from section 3.3. Contrast share > 25% vs ≤ 25% | Contrast ≤ −0.20 with date-clustered t ≤ −3.0 on at least 40 fills and 8 days; the sign holds in each posted band with 5+ fills on both sides |
| S1 accuracy-neutral | Excess misses per ticket (vs ask), share > 25% vs ≤ 25% | Difference within ±0.5 misses (if concentrated tickets miss *more*, S1 becomes an accuracy veto as well) |
| S2 one sport | Same residual contrast, 2+ sports vs 1 | t ≤ −3.0; until then S2 stays a preference, not a veto |
| V1 *PROT under 96c | Graded *PROT YES legs at 85–95c, hit − ask | Stays a veto unless the gap is ≥ −1 pp on 300+ legs over 5+ dates |
| N1 | NBA NO player legs, hit − mid | Any uplift needs t ≥ 3.0 on 1,000+ legs out of sample |
| D2 manifest haircut | Manifest-model Dabble legs, hit − p_model | Haircut kept while the gap is ≤ −5 pp |

Holdout: keep Dec 30–31 fills and legs untouched until every rule above has its forward verdict.

## 14. Limits

- **Small fill sample.** 298 fills over 18 days; the share bins hold 36–156 fills each. The 25% cut was picked here (P7) and is in-sample, although the 25–40% and 40%+ bins agree with each other.
- **Fair multiple at the ask.** A uses the product of asks at fill time as logged, not the mids. If concentrated tickets had wider quotes, part of the S1 cost could be spread rather than RFQ markup. The accuracy test (section 3.4) says the legs themselves were no worse.
- **Selection.** Placed legs and tickets were chosen by the builder, so class gaps mix pricing with selection. The tracked panel (section 4.1) has no such selection, and it agrees on the mid.
- **Protected window.** All *PROT YES placed legs fall on Dec 20–26, so V1 has no training-window replicate in this table. CLA-297 and CLA-369 show the same sign on Dec 1–21 tracked and placed rows.
- **Sports coverage.** NFL (539 placed legs) and NCAAF (38) enter only the pooled tables. MLB has no priced legs in the window. NHL tracked cells are thin.
- **Dabble.** `pf` mixes sources; only 49 complete slips; no slip reached 16.
- **No Python.** Every number is from inline jq, with programs and check values in the README. The Python above is unexecuted.

## 15. Files

- `research/claude_architect/reports/cla-372_leg_selection_rules_current_gaps_from_masterfindings_md_and.md` (this report)
- `research/claude_architect/reports/CLA-372_scripts/README.md`: inputs, every program body or definition, and check values
- `research/claude_architect/reports/CLA-372_scripts/multiple_testing_ledger.jsonl`: 16 families, 179 cells, 4 confirmatory tests, nothing promoted
