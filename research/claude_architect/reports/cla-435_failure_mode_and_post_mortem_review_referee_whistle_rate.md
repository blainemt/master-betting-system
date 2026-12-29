# CLA-435 — Failure-Mode and Post-Mortem Review: Referee Whistle Rate

*Audit brief, research only. Written 2026-12-27 (PT) by Claude (Chief Quant & Pre-Live Auditor). Personas: Devon built the joins and rules, Maya red-teamed them, and Sora's open questions are in §9.*

## Executive summary

1. **Scope.** I joined every placed Kalshi ticket-leg from Dec 3–26, 2026 to an as-of referee-crew whistle z: 277 tickets, 10,953 ticket-legs and 4,751 unique legs. The z comes from pregame crews where they exist. Coverage is NBA 99%, NCAAB 98% (post-game crew only) and NHL 61%. I also joined 17,057 tracker legs that were quoted but not placed, and 661 graded Dabble legs. Results from Dec 27 onward were not opened.
2. **The whistle signal on placed legs is real in this sample, but it does not reach tickets.** Pooled signed slope: +2.07 pp of hit-minus-ask per +1 z (t 3.02). A within-date crew shuffle beats it only at p = 0.034. Legs on the wrong side of the whistle hit 82.6% against an 88.3% ask, about 139 excess misses over 2,452 ticket-legs.
3. **No whistle rule rescues a ticket beyond chance.** The best rule (W3) rescues 14 of 273 lost tickets, while a within-date crew shuffle rescues 12.4 on average (p 0.52). The median ticket had 35 legs and 6 misses. Only 4 tickets were clean.
4. **The placed-leg signal is a selection or cluster artifact, not a market mispricing.** On unplaced tracker legs in the same NBA games the slope is −0.25 ± 0.44. The placed-minus-unplaced gap is +2.2 pp per z (bootstrap P ≤ 0 = 0.01). Slopes on placed legs flip sign by market: points ceilings +3.7, Protected rebound floors −4.9. Walk-forward Brier with a crew term is worse than the mid for NBA (+0.00004) and NCAAB (+0.0006).
5. **Under the current standing orders nothing is actionable.** The whistle-sensitive class is player NO ceilings, which are now banned. On the classes still allowed (Protected floors, tail-total NO, moneyline, alt spread), every veto fails the placebo or has the wrong sign. In placed tail-total NO legs, high-whistle crews hit 38 of 39.
6. **What actually lost the near-miss tickets was leg reuse and Protected legs priced under 96c, not the whistle.** One leg, Giannis Antetokounmpo 8+ rebounds YES Protected at 90c (MIA–BOS, Dec 25), cost five tickets that had only that miss. It was also one of the two misses on a sixth ticket.
7. **Leads, shadow only:**
   - L1: Dabble NBA unders under HIGH crews hit 54.2% vs 64.0% model (−9.8 ± 5.3).
   - L2: NHL points NO ceilings under HIGH crews are about −1.4 pp vs the mid, while LOW and MID crews beat the mid by 4–6 pp. Walk-forward Brier gain is −0.0009 over 5 folds, but CLA-246's Dec 26 forward day contradicts it.
   - Neither lead reaches the forward t ≥ 3.0 promotion bar.
8. **Deliverables:** a shadow post-mortem tagger (`cla435.whistle_postmortem.*.v1`), two crew-data integrity fixes for Blaine to review, and the promotion criteria in §8.

---

## 1. Scope, safety and data provenance

**Safety.** I opened no database or `-wal`/`-shm` file and did not scan `data/` recursively. I edited no production code and placed no bets. Every input is a JSONL extract from an earlier research brief under `research/claude_architect/reports/`. All of my code and outputs are in `research/claude_architect/reports/CLA-435_scripts/`.

**Holdout.** Placed legs run to Dec 26 (`d < 2026-12-27` is enforced in `s01_join.py`). Tracker legs tip before Dec 26, and Dabble legs end Dec 25.

| Input (under `research/claude_architect/reports/`) | Rows | Role |
|---|---|---|
| `CLA-269_scripts/audit_legs_replay.jsonl` | 10,953 | Every leg of 277 real Kalshi tickets, Dec 3–26 (class, side, ask `a`, grade `y`, stake, contracts) |
| `CLA-090_scripts/legs_fl.jsonl` | 25,712 | Tracker legs: Kalshi event → ESPN gid map; last pregame mid `lm` and ask `la` |
| `CLA-238_scripts/shadow_crew_games_dec2026.jsonl`, `…_2026-12-26.jsonl` | 613 + Dec 26 | NBA pregame crews from `research/context` with as-of season-centred `cw_z` |
| `CLA-238_scripts/crew_nba.jsonl`, `crew_ncaab.jsonl` | 4,035 / 2,696 | ESPN post-game crews with a strictly-prior as-of `zw` and realised whistles (`w`, `ew`) |
| `CLA-246_scripts/shadow_ref_games_dec2026.jsonl`, `…_2026-12-26.jsonl` | 87 + Dec 26 | NHL pregame referees with as-of `ref_z` (PP chances/60) |
| `CLA-341_scripts/gz.jsonl`, `CLA-246_scripts/res26.jsonl` | 4,535 / 600 | NHL realised PP chances/60; NHL API gid → teams |
| `CLA-088_scripts/legs_u.jsonl`, `CLA-341_scripts/dabble_nhl_crew.jsonl` | 1,089 / 446 | Graded Dabble legs (NBA by ESPN ev; NHL with crew z) |

**Crew z coverage on placed ticket-legs** (`s01_join.py` output):

| Sport | Ticket-legs | With z | Source |
|---|---|---|---|
| NBA | 6,903 | 6,862 | 5,108 pregame (`research/context`), 1,754 from the ESPN post-game crew rated strictly as-of |
| NCAAB | 1,162 | 1,144 | ESPN post-game crew only. No pregame NCAAB officials exist on disk (CLA-238), so NCAAB is a "crew known" upper bound and cannot be deployed |
| NHL | 2,018 | 1,227 | Pregame only. Dec 3, 4, 15 and 21 are unrated because NHL referee history stops at Nov 28 (CLA-148 / CLA-246) |
| NFL | 857 | 0 | No penalty-count source. Referee identity has no persistence (CLA-148: r −0.02) |
| NCAAF | 13 | 0 | ESPN NCAAF summaries list no officials (CLA-148) |
| MLB | 0 | — | Off-season |

The ESPN post-game crew equals the published pregame crew in 59 of 60 NBA games (CLA-148). Using it is therefore close to what was knowable before tip. The rating is always strictly prior-date.

**Data gap.** 1,472 of the 10,953 ticket-legs (13%) have no ask in `audit_legs_replay.jsonl`; they are mostly on Dec 20–23 and Dec 26. They count toward ticket miss totals but not toward leg cells.

---

## 2. Definitions (exact)

- `crew_z`: the season-centred, strictly as-of crew whistle index, divided by its season SD. It measures whistles per game in NBA and NCAAB and power-play chances per 60 in the NHL. It comes from the CLA-238 and CLA-246 raters (K 100, carry 0.6).
- `bucket`: LOW if z < −0.4307, HIGH if z > +0.4307, otherwise MID. These are standard-normal terciles. EXT means |z| ≥ 1.
- `whistle_dir s`:
  - +1 for YES floors: `PROT_FLOOR_YES`, `STD_PROP_YES`, `TOTAL_FLOOR_YES`.
  - −1 for scoring-side NO legs: `PROP_CEILING_NO`, `TAIL_TOTAL_NO`.
  - 0 for spreads and moneylines.
- `aligned_z = s × z`. A leg is **whistle-adverse** when aligned_z < −0.4307.
- **Excess misses** = Σ(ask − y). Positive means more misses than the price implied.
- **Signed slope**: OLS of (y − price) on aligned_z, with SE clustered by game, in pp per +1 z.
- **Rescued ticket**: a lost ticket whose every graded miss would have been vetoed. Its approximate payout is contracts × Π(ask of the vetoed legs). A winning ticket that had a leg vetoed loses contracts × (1 − Π ask).
- **Within-date placebo**: permute crew z across games of the same sport and date. This keeps the slate, class mix and ticket structure and breaks only the crew-to-game link. I ran 500 draws for slopes and 200–300 for rules.

---

## 3. Failure-mode findings on placed legs

### 3.1 Unique placed legs by crew bucket (hit vs ask; game-clustered SE)

Selected cells with at least 30 legs in the class. Full table: `out_s02.json → placed_unique_cells`.

| Sport · class | LOW | MID | HIGH |
|---|---|---|---|
| NBA `PROP_CEILING_NO` | 92.7 vs 89.1 (**+3.6 ± 1.3**, n 669, 38 g) | 88.8 vs 89.3 (−0.5 ± 1.6, 589) | 84.9 vs 88.5 (**−3.6 ± 1.6**, 299, 17 g) |
| NBA `STD_PROP_YES` | 79.8 vs 87.3 (**−7.4 ± 2.4**, 213, 33 g) | 88.3 vs 87.7 (+0.7, 283) | 87.0 vs 88.3 (−1.2, 108) |
| NBA `PROT_FLOOR_YES` | 85.0 vs 88.2 (−3.2 ± 2.1, 353, 17 g) | 88.5 vs 90.6 (−2.2, 217) | 77.2 vs 87.9 (**−10.7 ± 4.3**, 123, **5 g**) — wrong sign for the hypothesis |
| NBA `TAIL_TOTAL_NO` | 97.9 vs 86.8 (+11.0, 47) | 82.6 vs 84.8 (23) | 94.1 vs 86.8 (+7.4, 17) — no high-crew failure |
| NHL `PROP_CEILING_NO` | 88.8 vs 86.1 (+2.7, 160) | 86.7 vs 87.4 (98) | 79.0 vs 85.2 (−6.1 ± 4.1, 81, 9 g) |
| NHL `TAIL_TOTAL_NO` | 80.0 vs 85.7 (20) | 9/9 | 9/9 |
| NCAAB `TAIL_TOTAL_NO` | 81.8 vs 88.0 (33) | 94.4 vs 88.7 (36) | 66.7 vs 85.9 (−19.3 ± 12.8, 21, 12 g) |
| NCAAB `TOTAL_FLOOR_YES` | 81.7 vs 83.8 (71) | 73.9 vs 83.0 (69) | 78.9 vs 82.0 (38) |

Extremes (`placed_unique_extremes`):
- NHL ceilings: z ≥ 1 gives 78.3% vs 87.0% (−8.6 ± 2.1, 60 legs, 5 games); z ≤ −1 gives 92.8% vs 84.7% (+8.1 ± 2.4, 83 legs).
- NBA ceilings: z ≥ 1 gives −3.9 ± 1.8 (222 legs, 11 games).

### 3.2 Signed slopes (pp per +1 aligned z), placed unique legs at the ask

| Group | b | SE | t | n / games |
|---|---|---|---|---|
| All sports, all signed classes | **+2.07** | 0.68 | 3.02 | 3,667 / 271 |
| … date-clustered (14 dates) | +2.07 | 0.71 | 2.91 | |
| … residualised on sport × class means | +1.61 | 0.65 | 2.48 | |
| … excluding Protected legs under 96c | +2.59 | 0.68 | 3.83 | 3,059 |
| NBA `PROP_CEILING_NO` | +2.21 | 0.71 | 3.11 | 1,557 / 92 |
| NHL `PROP_CEILING_NO` | +3.64 | 1.28 | 2.84 | 339 / 37 |
| NBA `STD_PROP_YES` | +2.99 | 1.47 | 2.04 | 604 / 81 |
| NBA `PROT_FLOOR_YES` | **−1.74** | 1.46 | −1.19 | 693 / 36 |
| NHL `TAIL_TOTAL_NO` | **−3.98** | 2.05 | −1.95 | 38 / 26 |
| NCAAB (all signed) | +1.37 | 3.58 | 0.38 | 268 / 136 |

- **Leave-one-date-out.** b stays between +1.57 (without Dec 25) and +2.55 (without Dec 21); t ranges from 2.28 to 3.64. No single slate creates the slope.
- **Within-date placebo** (`s03_robust.py`). Placebo mean +0.88, SD 0.63; observed +2.07; one-sided **p = 0.034**. The placebo mean is above zero, so about 0.9 pp of the raw slope is slate-level structure, not crew.

### 3.3 Miss attribution (all ticket-legs with an ask)

| Alignment | Ticket-legs | Misses | Hit vs ask | Excess |
|---|---|---|---|---|
| Whistle-adverse | 2,452 | 427 | 82.6 vs 88.3 (−5.7 ± 1.4) | 139.0 |
| Neutral | 2,414 | 298 | 87.7 vs 88.8 (−1.2 ± 1.2) | 28.1 |
| Whistle-favourable | 2,584 | 338 | 86.9 vs 88.3 (−1.4 ± 1.9) | 36.3 |
| No crew | 1,281 | 216 | — | — |
| Spread / moneyline | 750 | 95 | — | — |

Against the neutral rate, the adverse cell carries about 110 extra ticket-leg misses. This is the strongest-looking number in the review. §4 and §5 show why it still does not justify a rule.

### 3.4 Bound from the actual whistle count (not knowable pregame)

Splitting placed legs by realised whistle terciles shows how much even a perfect whistle forecast could have done (`realised_whistle_cells`):
- NHL points ceilings: rHIGH 79.5% vs 86.3% (−6.8 ± 2.8) against rLOW +5.9. This is the mechanistic cell, since power plays create points.
- NBA points-type ceilings: rHIGH is **+0.8**, rLOW +2.8. The realised whistle barely separates NBA ceiling outcomes. The pregame-crew effect on placed NBA ceilings (§3.2) is therefore larger than the realised whistle itself can explain, which is a red flag.
- NBA Protected floors: rHIGH −11.8 (4 games). Same wrong-sign cluster as §3.1.

Pregame or as-of z correlates with the realised whistle at r 0.23 (NBA, 67 games), 0.53 (NHL, 32 games) and 0.19 (NCAAB, 158 games). Combined with CLA-341's bound (a perfect NHL whistle forecast moves NO Over 9.5 by at most about 0.4 pp for a HIGH crew), the most a pregame crew can deliver is about r × the realised effect.

---

## 4. Ticket-level two-sided counterfactuals

Rules are applied to all 277 placed tickets (`s02_analysis.py`, `s03_robust.py`, `s07_permitted.py`). "Winners removed" are passed winners: legs a rule would have dropped that actually hit.

| Rule | Ticket-legs vetoed | Misses removed | Winners removed | Excess removed | Rescued (placebo mean, p) | ≈ $ delta |
|---|---|---|---|---|---|---|
| W1 HIGH crew → veto scoring-side NO | 805 | 155 | 650 | 58.0 (placebo 12.4, **p < 0.005**) | 1 (1.0, p 0.70) | +$2.10 |
| W2 LOW crew → veto YES floors | 1,647 | 272 | 1,375 | 81.1 (69.5, p 0.26) | 12 (11.1, p 0.57) | +$150.92 |
| W3 = W1 + W2 | 2,452 | 427 | 2,025 | 139.0 (81.9, **p 0.01**) | 14 (12.4, p 0.52) | +$170.21 |
| W4 z ≥ 1 → veto scoring NO | 649 | 136 | 513 | 57.7 | 1 | +$2.10 |
| W5 z ≤ −1 → veto YES floors | 529 | 113 | 416 | 49.0 | 1 (S2026YFZBU) | +$69.72 |
| W6 HIGH crew → veto tail-total NO | 92 | 22 | 70 | 10.9 | 0 | −$1.07 |
| W7 tail NO with no crew → fail closed | 5 | 0 | 5 | −0.7 | 0 | $0 |
| W8 BP-88 deployed veto (tail NO) | 2 | 0 | 2 | −0.4 | 0 | $0 |
| O1 ORACLE realised-HIGH → veto scoring NO | 1,192 | 198 | 994 | 50.3 | 7 | +$58.92 |
| O2 ORACLE realised-LOW → veto YES floors | 498 | 86 | 412 | 21.9 | 3 | +$79.41 |
| **Classes still allowed under current standing orders** (no NCAAB, no player NO ceilings, YES props must be Protected) | | | | | | |
| P1 LOW crew → veto Protected floors | 1,104 | 157 | 947 | 42.3 (43.3, p 0.52) | 12 (8.7, p 0.33) | — |
| P2 HIGH crew → veto Protected floors (wrong sign) | 367 | 72 | 295 | 37.1 (16.1, p 0.09) | 0 | — |
| P3 HIGH crew → veto NBA/NHL tail NO | 39 | **1** | 38 | −4.0 | 0 | — |
| P4 LOW crew → veto NBA/NHL total floor YES | 65 | 16 | 49 | 6.7 (1.0, p 0.04) | 0 | — |

**Reading the table (Maya):**
- **Rescues are chance.** Every rule that removes hundreds of legs rescues about as many tickets as a random crew assignment does. Tickets carry a median of 6 misses, so a leg-level edge cannot flip a ticket.
- **W1 removes truly bad legs but saves almost no tickets.** Its excess is 4.7× the placebo, yet the high-crew NO-ceiling misses sat on tickets with several other misses. It is also moot: player NO ceilings are banned on live tickets (`CLAUDE_TWIN_RUNBOOK.md:21`, "No player NO ceiling traps").
- **The dollar gains are concentrated.** W2's +$150.92 is mostly one ticket. S2026YFZBU (D25A_50, 107.9 contracts) was lost only by Bryce Stirtz 5+ points YES Protected at 80c (OKC–MIN, crew z −3.24). The same ticket carried CLA-423's gate P&L.
- **Shrunk payouts are not counted.** The approximate $ delta ignores that a shorter combo re-prices through RFQ. Treat it as an upper bound.
- **The oracle bound is small.** Even with the realised whistle known, O1 and O2 together rescue 10 tickets.

### 4.1 Near-miss tickets (1–2 misses): what actually lost them

Source: `out_s05.json → near_miss`. 36 lost tickets had one or two misses:
- 10 tickets: one miss, not whistle-adverse.
- 6 tickets: one miss, whistle-adverse.
- 16 tickets: two misses, neither adverse.
- 4 tickets: two misses, one adverse.
- 2 tickets: two misses, both adverse.

The 8 tickets whose every miss was adverse break down as follows:

| Cause | Tickets | Whistle link |
|---|---|---|
| Giannis Antetokounmpo 8+ rebounds YES Protected at 90c (MIA–BOS, Dec 25, z −0.99) | 5, lost only by it (D25_50, D25_100, D25_500, D25_1000, plus D25_250 together with K. Thompson PRA YES Protected at 88c) | Rebounds are not whistle-driven; no realised row for that game. The cost is **leg reuse** and **Protected legs under 96c** |
| Bryce Stirtz 5+ points (Protected at 80c on D25A_50; standard on the Dec 25 manual combo, ask missing) | 2 | The crew forecast was right (realised 32 whistles vs league 42.7), but an 80c Protected floor is far below the 96c line (CLA-276 / CLA-394) |
| GB100, Dec 10: G. Santos REB YES (z −0.95) + K. Durant 3PT NO (z +0.82) | 1 | Rebounds and threes have no free-throw path. Coincidence |

The fixes that would have raised ticket hit rates in this sample are not whistle fixes:
- (a) Protected YES only at 96c or above (the existing CLA-394 G1 gate). This removes every Protected leg in the table above.
- (b) Wave leg-reuse caps (CLA-410 R3: a leg on at most 40% of a wave). The Giannis leg sat on 10 placed tickets on Dec 25.

---

## 5. Universe check and walk-forward (tracker legs at the mid)

I used 17,057 tracker legs with a pregame mid of 0.80–0.995 and a quote 5c wide or less (`s04_universe_wf.py`).

**Signed slopes, pp per aligned z, game-clustered:**

| Group | Unplaced | Placed subset of the tracker |
|---|---|---|
| NBA all | −0.25 ± 0.44 (6,082) | +1.96 ± 0.69 (1,433) |
| NBA ceilings | +0.06 ± 0.51 | +1.92 ± 0.94 |
| NBA points ceilings | −0.71 ± 0.90 | **+4.04 ± 1.15** |
| NBA rebound floors | −2.39 ± 0.88 (wrong sign) | −1.78 |
| NHL points ceilings | +1.85 ± 0.94 (619) | +6.26 ± 2.29 (71) |
| NCAAB total YES | +2.00 ± 1.16 | — |
| NCAAB total NO | +0.16 ± 1.12 | — |

- **Placed-minus-unplaced, NBA:** +2.21 pp per z, game bootstrap 95% interval [0.64, 3.68], P ≤ 0 = 0.010.
- **The gap is not a game effect.** Unplaced legs in games that also had placed legs show −0.25, the same as unplaced legs in other games (−0.27). The whistle does not move the market's legs; it only correlates with the outcomes of the legs we chose.
- **Possible mechanism (hypothesis H1, unverified).** Placed points ceilings may be star, high-free-throw-rate players at tight rungs. The tracker has no per-player free-throw rate, so I could not test it.

**Walk-forward**, one signed logit offset refit on all earlier dates and scored on each later date:

| Set | Test legs | Folds (better) | Brier mid | Brier with crew term | Δ |
|---|---|---|---|---|---|
| Tracker, all sports | 10,683 | 17 (7) | 0.09925 | 0.09942 | +0.00017 |
| NBA all | 6,894 | 14 (4) | 0.10083 | 0.10087 | +0.00004 |
| NBA ceilings | 4,686 | 14 (6) | 0.09572 | 0.09576 | +0.00003 |
| NBA floors | 2,208 | 14 (7) | 0.11167 | 0.11184 | +0.00017 |
| NHL ceilings | 381 | 5 (3) | 0.06891 | **0.06800** | **−0.00091** |
| NCAAB all | 3,098 | 16 (7) | 0.09925 | 0.09987 | +0.00062 |
| Placed at ask, all | 3,202 | 11 (7) | 0.10470 | 0.10418 | −0.00052 |
| Placed at ask, NBA ceilings | 1,258 | 10 (8) | 0.09152 | 0.09081 | −0.00071 |

The crew term helps only on the placed selection and on NHL ceilings. On NBA and NCAAB tracker legs it is worse than the mid, which repeats CLA-148, CLA-238, CLA-156 and CLA-341. The NHL ceiling gain is small, covers 5 folds and was contradicted out of sample by CLA-246's Dec 26 forward day: a crew term fitted on Dec 8–18 raised Brier from 0.12126 to 0.12428, and HIGH crews hit 86.3% vs 82.9%.

**Passed winners.** In the unplaced universe no whistle cell hides winners the selection skipped:
- NBA ceilings in LOW crews: −0.5 ± 0.9 vs the mid.
- NBA floors in HIGH crews: +1.4 ± 2.1.
- NHL points ceilings in LOW or MID crews beat the mid by +3.1 and +6.0. That is the general NHL NO-ceiling cushion, which is largest in MID crews, not a whistle edge. NHL player props cannot go on a Kalshi ticket anyway: no NHL Protected series exists and NO ceilings are banned (CLA-341).

---

## 6. Dabble 16-leg accuracy

Source: `s05_selection_dabble.py`. 343 NBA and 318 NHL graded Dabble legs with crew z, Oct 21–Dec 25. The price is Dabble's model probability `pf`.

| League · side | LOW | MID | HIGH | Signed slope |
|---|---|---|---|---|
| NBA "less" | 64.5 vs 61.0 (+3.5 ± 4.0, 107) | 61.0 vs 63.9 (59) | **54.2 vs 64.0 (−9.8 ± 5.3, 107, 39 g)** | +3.14 ± 2.28 (t 1.38, all NBA) |
| NBA "more" | 70.3 vs 56.0 (37) | 60.9 vs 56.5 (23) | 50.0 vs 62.6 (10) | |
| NHL "less" | 69.1 vs 72.0 (110) | 63.7 vs 73.8 (80) | 72.9 vs 73.4 (59) | +0.98 ± 2.50 (t 0.39) |
| NHL "more" | 59.5 vs 59.4 (37) | 64.7 vs 58.4 (17) | 93.3 vs 59.2 (15, 8 g) | |

- **Lead L1 (shadow):** NBA Dabble unders in HIGH-whistle games. The direction matches the mechanism, but the t is under 2 and the evidence is the most-tested cell of a fresh table.
- **NHL Dabble:** null, which agrees with CLA-341 (+2.0 ± 2.4 on 352 legs).
- Every 16-leg slip that contains a HIGH-crew NBA under should carry the shadow flag below. It must not change slip construction until §8 is met.

---

## 7. Pre-bet and post-mortem audit failures found

These are verified from earlier briefs and re-checked against this join.

1. **NHL referee name mismatches make BP-88 fail closed.** "T.J. Luxmore" vs "Thomas John Luxmore", and "Frederick L’Ecuyer" with a typographic apostrophe, leave the production crew index null on 10 December games. `check_nhl_referees` (`research/live_snipe/tail_total_boosters.py:899`) then fails closed and removes booster candidates (CLA-246). On placed tickets the deployed veto (W8) touched only 2 legs, both winners, and the high-crew tail-NO legs went 38 of 39 (P3). **Fix F2 (spec only, needs Blaine's sign-off because it touches production):** an alias table plus NFKD-plus-apostrophe normalisation before the crew-index lookup.
2. **The production crew index in `research/context/<date>.json` is stamped as of 12/8/26 and is not refreshed daily** (CLA-341). **Fix F3 (spec):** rebuild the index each game day from ratings strictly before the slate, as the CLA-238 Stage B rater does.
3. **The NBA fast-pace veto** (`NBA_FAST_PACE_Z = 1.0`, `tail_total_boosters.py:52`) never fired on a placed tail leg here. No evidence for or against it.
4. **Post-mortem gap.** `audit_legs_replay.jsonl` carries no crew field and lacks the ask on 13% of legs, so no settled-ticket review can test the whistle without a fresh join. **Fix F1 (shadow, research-side):** the tagger in §8.1.
5. **Trap for later briefs.** A within-date placebo on placed legs has a positive mean (+0.88 pp per z). Always compare against the placebo, never against zero.

---

## 8. Implementable output

### 8.1 Shadow post-mortem tagger (prototype; ran on this data)

`CLA-435_scripts/whistle_postmortem_tagger.py IN.jsonl OUT.jsonl`, where the input is shaped like `legs435.jsonl`. It ran on all 277 tickets and wrote `shadow_cla435_postmortem_dec2026.jsonl` (10,953 leg rows and 277 ticket rows). 15 tickets are `whistle_only_loss: true`.

Schema `cla435.whistle_postmortem.leg.v1`:

| Field | Type | Meaning |
|---|---|---|
| `ticket`, `slate_date`, `sport`, `ticker`, `side`, `leg_class` | str | identity |
| `ask`, `graded`, `hit` | float / bool / int | price and outcome |
| `crew_z`, `crew_source` (`pregame_ctx` / `espn_crew_asof` / null), `crew_known_pregame` | float / str / bool | as-of crew rating and where it came from |
| `crew_bucket` | LOW / MID / HIGH / MISSING | ±0.4307 cut-points |
| `whistle_dir`, `aligned_z`, `adverse` | int / float / bool | as defined in §2 |
| `realised_whistle_resid` | float | post-game only, for grading |
| `bp88_veto` | bool / null | deployed veto state |
| `action` = `NONE`, `weight` = 0, `p_shift` = 0, `stake_delta_usd` = 0 | — | shadow guarantees |

Schema `cla435.whistle_postmortem.ticket.v1`: `n_legs`, `n_graded`, `n_miss`, `n_adverse_legs`, `n_adverse_miss`, `n_crew_missing`, `whistle_only_loss`, `adverse_miss_tickers`, `excess_adverse`, `action: NONE`, `audit_status: INFO`.

Pseudocode for a forward run each settled slate:

```
for leg in settled_ticket_legs(slate):            # from data/real_bets/<slate>_<label>.json, read-only
    gid  = kalshi_event_to_espn_gid(leg.event)     # CLA-090 map, else date+team resolver (s01_join.resolve)
    crew = pregame_crew(gid)                        # research/context/<slate>.json officials
    z    = rate(crew, ratings_snapshot(before=slate))  # CLA-238 / CLA-246 rater; centre on current season
    emit tag_leg(leg, z)                            # schema leg.v1, action NONE
emit tag_ticket(...)                                # schema ticket.v1
append to research/claude_architect/reports/CLA-435_scripts/shadow_forward/<slate>.jsonl
```

### 8.2 Shadow flags for the two leads (do not gate anything)

- **L1 `DABBLE_NBA_UNDER_HIGH_CREW`:** Dabble NBA "less" leg with a pregame `crew_z > 0.4307`. Log the slip, leg, `pf` and outcome.
- **L2 `NHL_PTS_CEILING_HIGH_CREW`:** tracker NHL points NO leg with `ref_z > 0.4307`. Log the mid and outcome. This is research only, because the class is not ticket-eligible.

### 8.3 Promotion criteria (all required; Blaine sign-off before anything goes live)

1. Forward, out-of-sample from Dec 28, at least 30 games and 150 legs per lead. Grade with the mid, not the ask, as the leg probability.
2. Forward signed t ≥ 3.0, game-clustered.
3. Within-date placebo p < 0.01.
4. Walk-forward Brier gain over the mid in at least 60% of folds, with the same sign in both halves.
5. The effect appears on **unplaced** legs. A placed-only effect is a selection finding, not a pricing edge.
6. It survives the CLA-341 bound: the implied effect must not exceed what a perfect realised-whistle forecast could deliver.
7. Ticket-level: rescues beat the placebo by at least 2 SD.
8. Every version tested is counted in the multiple-testing ledger (§10).
9. Live constraints still bind: Protected Picks on every ticket, `*PROT` on every YES prop, Dabble exactly 16 legs, no NCAAB on Kalshi, no player NO ceilings, and when a safer rung is capped, switch players rather than drop to a tighter rung.

---

## 9. Verified facts vs hypotheses

**Verified** by computation in `CLA-435_scripts/` (outputs `out_s02.json` … `out_s07.json`):
- Every number in §3–§6.
- Coverage counts.
- The near-miss leg lists.
- Placebo p-values.
- Walk-forward Brier.
- Tagger output: 277 ticket rows, 15 whistle-only losses.

**Taken from earlier briefs and not re-derived:**
- NBA pregame crew equals the ESPN crew in 59 of 60 games (CLA-148).
- NHL alias failures and the Dec 26 forward failure (CLA-246).
- The NHL realised-whistle bound and the absence of an NHL Protected series (CLA-341).
- The Protected-under-96c gap (CLA-276, CLA-394).
- Leg-reuse cost (CLA-410, CLA-424).

**Hypotheses, not verified:**
- H1: placed points ceilings are whistle-sensitive because selection favours high-free-throw-rate stars. Needs per-player free-throw rate on unplaced legs.
- L1 and L2 (§8.2).
- Sora's contrarian questions:
  - Does crew whistle act through foul-out *minutes* risk rather than free-throw points? A hazard model of 5th-foul timing would test it.
  - Is crew assignment for national-TV games non-random, so that crew is a proxy for game importance?
  - Does the NCAAB matchup whistle (CLA-344 lead, z 2.4) carry the NO-Over signal that crew identity lacks?

**Could not verify:**
- NFL and NCAAF: no penalty-count or officials data.
- NHL Dec 3, 4, 15 and 21: no rating after Nov 28.
- MIA–BOS Dec 25 realised whistles: missing row.
- RFQ re-pricing of shortened combos: the $ deltas are approximations.

---

## 10. Multiple-testing ledger entry (to be recorded by the ledger owner; I did not edit it)

- **Looks:** about 280 (cells, slopes and placebo or walk-forward variants), including 15 rule versions (W1–W8, O1–O2, P1–P4) and 18 walk-forward versions.
- **Bonferroni threshold:** at 280 looks, |t| ≈ 3.6. The only result above it is placed NBA points ceilings at t 3.65, which fails on unplaced legs (−0.71).
- **Promotions:** none. Two shadow leads (L1, L2), no live change.

## 11. Reproduction

All commands run from the repo root and use only the `python3` standard library:

```
python3 research/claude_architect/reports/CLA-435_scripts/s01_join.py              # -> legs435.jsonl, dabble435.jsonl
python3 research/claude_architect/reports/CLA-435_scripts/s01b_cov.py              # coverage by date
python3 research/claude_architect/reports/CLA-435_scripts/s02_analysis.py          # -> out_s02.json
python3 research/claude_architect/reports/CLA-435_scripts/s03_robust.py            # -> out_s03.json (placebo, LODO)
python3 research/claude_architect/reports/CLA-435_scripts/s04_universe_wf.py       # -> out_s04.json (tracker, walk-forward)
python3 research/claude_architect/reports/CLA-435_scripts/s05_selection_dabble.py  # -> out_s05.json
python3 research/claude_architect/reports/CLA-435_scripts/s06_mechanism.py         # -> out_s06.json
python3 research/claude_architect/reports/CLA-435_scripts/s07_permitted.py         # -> out_s07.json
python3 research/claude_architect/reports/CLA-435_scripts/whistle_postmortem_tagger.py \
  research/claude_architect/reports/CLA-435_scripts/legs435.jsonl \
  research/claude_architect/reports/CLA-435_scripts/shadow_cla435_postmortem_dec2026.jsonl
```

The random seeds are fixed (435, 4357, 7).
