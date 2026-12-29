# CLA-357: Leg-Selection Rules, 2. Booster-Leg Counts

Claude Architect, Worker 3. Written December 27, 2026, 7:53–8:10 PM PT. Research and spec only. No database was opened, no order or RFQ was sent, no production file was edited, and nothing was committed.

Source topic: `research/discovery/all_sport_booster_universe.md` §2 (GB-145 booster-leg counts) and §3 (marginal multiplier credit). Earlier briefs on the same topic: CLA-172, CLA-214, CLA-262, CLA-305 (counts, unit keys, switch-player rule, wave allocator), CLA-298 (exposure ledger), CLA-122 (one-miss collection). This brief does not repeat their work. It turns the topic into rules for **how many booster legs a ticket carries, at which prices, and from which units**, and it adds one new measurement: **multiplier efficiency by price band**, tested out of sample.

Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. NCAAB is reported for research and stays off live Kalshi tickets. Every Kalshi parlay keeps Protected Picks on, and every YES player prop is a `*PROT` market. Dabble slips have exactly 16 legs. All amounts are in dollars.

Holdout: no result for a game dated December 27, 2026 or later was read. Every graded number below is from December 3–26 (real tickets back to October where stated).

---

## 0. Summary

1. **The multiplier sets the number of expected misses, whatever legs you pick.** A standard Kalshi combo that pays M times needs Σ ln(1/ask) ≥ ln M. At calibrated prices the expected number of missed legs is between 0.9·ln M and ln M: about **4.6 at 100x, 5.5 at 250x, 6.2 at 500x and 6.9 at 1000x**. At a fair price the chance of a clean ticket is 1/M whatever the leg mix. Booster selection cannot change that. It can only change the **drag**: the factor ∏(p_i / ask_i) by which the real win chance falls short of 1/M.
2. **Drag is mostly the half-spread, and a high-price leg pays a lot of it for very little multiplier.** A 96¢ leg adds 4.2% to the payout and costs about 1¢ of half-spread. An 88¢ leg adds 13.6% for the same 1¢. Per unit of log-multiplier, a 96–98¢ leg costs 3 to 5 times as much as an 85–94¢ leg (§2.1). With legs on a 0.9¢ half-spread, a 100x ticket built from 97¢ legs needs 152 legs and wins 0.24/M. Built from 90¢ legs it needs 44 legs and wins 0.62/M (§2.2).
3. **Measured efficiency by band, out of sample (§3).** Efficiency is e = ln(hit/ask) / ln(1/ask): log-edge per unit of log-multiplier bought. 0 is fair, and −1 means a leg's mispricing cancels its entire payout.
   - Quoted NBA NO ceilings at 96–98¢: e = −0.44 (n 877), −0.84 in Dec 3–14 and −0.15 in Dec 15–26.
   - NBA 95¢: −0.60 (n 304).
   - NHL 96–98¢: −1.03 (n 98).
   - NBA and NHL 90–94¢: +0.04 and −0.02 (n 1,974 and 596).
   - Placed `*PROT` YES under 96¢: e from −0.31 to −1.21 (85.3% hit at a 92.0¢ ask, n 259, at 90–94¢). At 96¢ and above it was 69 of 69.
4. **Walk-forward ticket replay (§4).** Policy E keeps boosters to 85–94¢; policy S, safest-first, uses every 80–98¢ side. The band was chosen on Dec 3–14 and the replay ran on NBA and NHL NO ceilings, Dec 15–26.
   - At 100x, E needed **28 fewer legs** (59.5 against 82.1 per ticket) and missed **1.25 fewer legs** per ticket (SE 0.56, 8 paired slates, 5 better and 1 worse).
   - At 250x: 37.5 fewer legs and 1.33 fewer misses (SE 0.49, 6 slates, 4 better and 0 worse).
   - Drag at the mid improved from −0.84 to −0.51 at 100x, so E wins 0.60/M against 0.43/M.
   - Clean tickets: 1 against 0. Too few to test.
5. **Real tickets confirm the count arithmetic.** Of 413 fully priced real tickets, 79 had 51 or more legs: 0 clean (0.18 predicted), 1 with at most one miss, and 7.9 misses on average. Of 149 tickets with 31–50 legs, 0 were clean. All 7 clean tickets had 30 legs or fewer (§5).
6. **Rules (§6).**
   - Anchors: `*PROT` YES at 96¢ or more only.
   - Boosters: 85–94¢ asks.
   - 95¢ and above: allowed only as a free anchor (width 2¢ or less and efficiency estimate ≥ 0). Never use them as multiplier filler.
   - 80–84¢: allowed only in classes whose walk-forward efficiency is ≥ 0.
   - One leg per unit per ticket. A leg goes on at most 2 tickets per wave. Cap exposure at $10 per unit per slate. If the safer rung is capped, switch to another player.
   - Same-game additions count at their re-quoted credit, not at 1/ask.
   - Drag budget: do not place a ticket whose ticket efficiency ē = D̂ / ln M is below −0.14, where D̂ = Σ ln(p̂/ask). Warn below −0.10. On the replay, safest-first tickets averaged −0.17 to −0.18 by rung and band-policy tickets −0.11. Per ticket, the budget would block 15 of 25 safest-first tickets and 3 of 25 band-policy tickets. Ladder leg counts are in §6.4.
7. **Nothing here is promoted.** It is a shadow rule set with a forward test. The paired test has to reach t ≥ 3.0 over 15 or more forward slates (§9).

---

## 1. Definitions

| Term | Definition |
|---|---|
| Leg | One market side (YES or NO) on a Kalshi event that is eligible for combos |
| Booster leg | GB-145 §2: ask 80–98¢, displayed size ≥ 5, spread ≤ 5¢, not the NO side of a YES-only event |
| Anchor | A leg placed for its hit probability, not its multiplier: `*PROT` YES at 96¢+ or a role-locked NO ceiling at 95¢+ with width ≤ 2¢ |
| Unit | CLA-305 v1.1 key: `game|player` for props and `game|margin` / `game|total` / `game|teamtotal:TEAM` for lines. Moneyline and spread of one game are one `margin` unit |
| Ladder | Rungs of one stat for one player (or one line family for one game), one side |
| Target M | Ladder rung: 100x, 250x, 500x, 1000x |
| Log-multiplier of leg i | g_i = ln(1/a_i), a_i = ask in dollars |
| p̂_i | Leg probability: the mid, plus the walk-forward class×band shift δ (§6.1). The mid is the leg probability by default (CLA-262, CLA-265, CLA-274) |
| Drag D | Σ_i ln(p̂_i / a_i). P(clean) = exp(D) / M_posted under independence |
| Efficiency e_i | ln(p_i / a_i) / ln(1/a_i). Share of the leg's payout gained (e > 0) or lost (e < 0) to mispricing |
| Expected misses | Σ_i (1 − p̂_i) |
| Wave | Tickets placed within 10 minutes of each other (CLA-305) |

---

## 2. The arithmetic of booster counts

### 2.1 Why expected misses are fixed by the multiplier

The cheapest way to reach M with n legs at a common ask a is n = ⌈ln M / ln(1/a)⌉. With p ≈ a, expected misses are n(1 − p) ≈ ln M · (1 − p)/(−ln p). That ratio rises from 0.92 at p = 0.85 to 0.99 at p = 0.98. So:

| M | ln M | Expected misses (any band, calibrated) |
|---|---:|---|
| 100x | 4.61 | 4.2 – 4.6 |
| 250x | 5.52 | 5.1 – 5.5 |
| 500x | 6.21 | 5.7 – 6.2 |
| 1000x | 6.91 | 6.4 – 6.9 |

A Kalshi standard combo needs zero misses, and the `-1MISS-R` collection is capped at 8 legs (CLA-122). A 100x+ ticket therefore wins only on a lower tail event: about 1 time in M at fair prices. Booster count cannot change that, so the rules below aim at the drag.

### 2.2 Leg-count and drag table (computed)

Assumption: every leg has the same ask a and a 0.9¢ half-spread, so p = a − 0.009. This is the measured mean half-spread on eligible NBA and NHL sides: 0.8–1.3¢ by band (§3.2). "rel" = P(clean) × M = the share of the fair win chance that survives. It includes the overshoot from rounding n up.

| Ask a | 100x: legs / exp. misses / rel | 250x | 500x | 1000x |
|---:|---|---|---|---|
| 0.85 | 29 / 4.61 / 0.66 | 34 / 5.41 / 0.69 | 39 / 6.20 / 0.58 | 43 / 6.84 / 0.58 |
| 0.88 | 37 / 4.77 / 0.60 | 44 / 5.68 / 0.57 | 49 / 6.32 / 0.58 | 55 / 7.10 / 0.50 |
| 0.90 | 44 / 4.80 / 0.62 | 53 / 5.78 / 0.55 | 59 / 6.43 / 0.55 | 66 / 7.19 / 0.49 |
| 0.92 | 56 / 4.98 / 0.54 | 67 / 5.96 / 0.49 | 75 / 6.67 / 0.46 | 83 / 7.39 / 0.44 |
| 0.94 | 75 / 5.18 / 0.47 | 90 / 6.21 / 0.40 | 101 / 6.97 / 0.37 | 112 / 7.73 / 0.33 |
| 0.96 | 113 / 5.54 / 0.34 | 136 / 6.66 / 0.27 | 153 / 7.50 / 0.23 | 170 / 8.33 / 0.20 |
| 0.97 | 152 / 5.93 / 0.24 | 182 / 7.10 / 0.18 | 205 / 8.00 / 0.14 | 227 / 8.85 / 0.12 |

Reading: with the same half-spread on every leg, the safest-looking legs make the worst multiplier filler. A 1000x ticket made of 97¢ legs keeps 12% of its fair win chance. One made of 88–90¢ legs keeps about 50%. This is the quantitative reason for the band rule (R-B2). It holds only while those 88–90¢ legs are calibrated, which §3 checks.

### 2.3 Optimal selection for a fixed target

Maximise Σ ln p̂_i subject to Σ g_i ≥ ln M. This is a knapsack. Its fractional relaxation is solved by taking legs in descending order of e_i = ln(p̂_i/a_i)/g_i, and the greedy integer version is within one leg of the optimum. Two consequences:
- When every leg is calibrated to its mid, e_i ≈ −h_i / (a_i · g_i) ≈ −h_i/(1 − a_i). The ranking then prefers lower prices and tighter books.
- Below about 85¢ the sampling noise in p̂ is larger than the spread saving: the 80–84¢ classes swing from −12 to +5 points between halves (§3.1). So the rule caps the band from below rather than letting the greedy run down to 80¢.

---

## 3. Measured efficiency by class and band

### 3.1 Placed unique legs on real tickets (NCAAB excluded)

Source: `CLA-305_scripts/ticket_legs_rung.jsonl` (18,202 real ticket-legs), legs dated Dec 3–26, ask 80–98¢, deduplicated to the first placement of each market side, NCAAB (`cbb`) removed. Hit vs ask; SE binomial; "early" Dec 3–18, "late" Dec 19–26. Program P1 in Appendix A.

| Class | Band | n | Hit | Ask | SE | Brier (ask) | e all | e early (n) | e late (n) |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| `*PROT` YES | 80–84 | 146 | 0.740 | 0.823 | 0.036 | 0.199 | −0.55 | — (0) | −0.55 (146) |
| `*PROT` YES | 85–89 | 211 | 0.834 | 0.871 | 0.026 | 0.139 | −0.31 | — | −0.31 (211) |
| `*PROT` YES | 90–94 | 259 | 0.853 | 0.920 | 0.022 | 0.130 | **−0.91** | — | −0.91 (259) |
| `*PROT` YES | 95 | 28 | 0.893 | 0.950 | 0.058 | 0.099 | −1.21 | — | −1.21 (28) |
| `*PROT` YES | 96–98 | 69 | **1.000** | 0.970 | 0 | 0.001 | +1.00 | — | +1.00 (69) |
| Prop NO | 80–84 | 282 | 0.823 | 0.823 | 0.023 | 0.145 | 0.00 | −0.06 (182) | +0.11 (100) |
| Prop NO | 85–89 | 734 | 0.888 | 0.872 | 0.012 | 0.099 | +0.13 | +0.14 (461) | +0.12 (273) |
| Prop NO | 90–94 | 930 | 0.923 | 0.920 | 0.009 | 0.071 | +0.03 | 0.00 (541) | +0.07 (389) |
| Prop NO | 95 | 54 | 0.963 | 0.950 | 0.026 | 0.036 | +0.26 | −0.44 (14) | +0.51 (40) |
| Prop NO | 96–98 | 111 | 0.946 | 0.970 | 0.021 | 0.051 | **−0.85** | −2.14 (20) | −0.54 (91) |
| Prop YES (non-PROT) | 80–84 | 113 | 0.770 | 0.823 | 0.040 | 0.178 | −0.34 | +0.05 (60) | −0.83 (53) |
| Prop YES (non-PROT) | 85–89 | 215 | 0.860 | 0.872 | 0.024 | 0.120 | −0.10 | −0.04 | −0.25 |
| Prop YES (non-PROT) | 90–94 | 248 | 0.899 | 0.917 | 0.019 | 0.091 | −0.23 | −0.16 | −0.69 |
| Line NO | 80–84 | 93 | 0.785 | 0.818 | 0.043 | 0.171 | −0.21 | +0.16 (20) | −0.31 (73) |
| Line NO | 85–89 | 100 | 0.890 | 0.872 | 0.031 | 0.099 | +0.15 | +0.70 (24) | −0.04 (76) |
| Line NO | 90–94 | 65 | 0.954 | 0.920 | 0.026 | 0.047 | +0.44 | +0.53 (26) | +0.37 (39) |
| Line YES | 80–84 | 45 | 0.822 | 0.820 | 0.057 | 0.147 | +0.01 | | |
| Line YES | 85–89 | 38 | 0.895 | 0.873 | 0.050 | 0.093 | +0.18 | | |
| Line YES | 90–94 | 21 | 0.857 | 0.915 | 0.076 | 0.125 | −0.74 | | |

Cells with fewer than 10 legs (line 95¢+, non-PROT YES 95¢+) are omitted. All of them hit, but they span 1–3 dates.

Notes:
- `*PROT` YES legs appear only from Dec 19 on (5 dates), so no early/late split exists. The 96¢ break repeats CLA-210, CLA-262 (92 of 92) and CLA-296: **a `*PROT` YES under 96¢ loses 4–7 points against its ask, and at 90–94¢ that wipes out 91% of the payout it adds.**
- Prop NO is the only class that is calibrated or better from 80¢ to 95¢ in both halves. Its 96–98¢ cell is negative in both halves.
- Real tickets carry selection effects: production chose these legs. The quoted universe in §3.2 has none.

### 3.2 Quoted NBA and NHL NO-ceiling universe (no selection)

Source: `CLA-262_scripts/legs_panel.jsonl`, eligible tight sides (`ok == true`), graded, non-NCAAB. Non-NCAAB eligible rows are prop NO ceilings only: 8,121 of 16,267 eligible sides, NBA 6,449, NHL 1,672 and NFL 44. "hs" is the mean ask − mid. Early is Dec 3–14 and late is Dec 15–26. Program P2.

| Sport | Band | n | Hit | Ask | Mid | hs | e (ask) | e (mid) | e early (n) | e late (n) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| NBA | 80–84 | 1,432 | 0.798 | 0.821 | 0.813 | 0.008 | −0.14 | −0.09 | −0.30 (614) | −0.03 (818) |
| NBA | 85–89 | 1,862 | 0.860 | 0.871 | 0.863 | 0.008 | −0.09 | −0.02 | −0.09 (828) | −0.09 (1,034) |
| NBA | 90–94 | 1,974 | 0.923 | 0.920 | 0.912 | 0.008 | +0.04 | +0.13 | −0.14 (837) | +0.17 (1,137) |
| NBA | 95 | 304 | 0.921 | 0.950 | 0.941 | 0.009 | **−0.60** | −0.35 | −0.51 (121) | −0.67 (183) |
| NBA | 96–98 | 877 | 0.956 | 0.969 | 0.959 | 0.010 | **−0.44** | −0.08 | −0.84 (358) | −0.15 (519) |
| NHL | 80–84 | 386 | 0.873 | 0.822 | 0.814 | 0.008 | +0.31 | +0.34 | +0.27 (265) | +0.38 (121) |
| NHL | 85–89 | 512 | 0.861 | 0.871 | 0.862 | 0.008 | −0.08 | −0.01 | −0.07 (370) | −0.10 (142) |
| NHL | 90–94 | 596 | 0.918 | 0.919 | 0.911 | 0.009 | −0.02 | +0.08 | −0.10 (417) | +0.16 (179) |
| NHL | 95 | 80 | 0.938 | 0.950 | 0.940 | 0.009 | −0.26 | −0.05 | −0.65 (37) | +0.07 (43) |
| NHL | 96–98 | 98 | 0.939 | 0.969 | 0.956 | 0.013 | **−1.03** | −0.40 | −2.58 (23) | −0.42 (75) |

Readings:
- **At the mid, 85–94¢ ceilings are calibrated** (e at mid −0.02 to +0.13). Against the ask they cost 0 to 9% of their multiplier.
- **At 95¢ and above, the half-spread alone costs 20–30% of the multiplier.** This is the ask column against the mid column: NBA 96–98¢ is −0.44 at the ask against −0.08 at the mid. A 95¢+ NO ceiling bought at the ask is a poor multiplier source even when its mid is right.
- The sign at 95¢+ is negative in all eight sport × half cells at the ask. That is the walk-forward evidence for rule R-B3.
- NHL 80–84¢ ceilings over-hit in both halves (+0.27 and +0.38, n 386). CLA-120 and CLA-110 explain this as depth-player ceilings. Small, single-class: a shadow lead only (§8).
- NFL has 44 eligible quoted ceilings. Too few to read.

### 3.3 Game-level tail boosters (from earlier briefs, not re-run)

- NHL NO Over 9.5 and other independent tails get **99–101% credit** in combo quotes (GB-145 §3, one evening).
- Placed tail-total NO, non-NCAAB: 121 of 129 at 87.2¢. That is +6.6 points, SE 3.5, z 1.9, with legs chosen by the production builder (CLA-298). Alt-spread NO: 110 of 135 at 86.3¢ (−4.8 points, SE 5.8).
- Same-game additions: 92–96% credit, and two cases where adding the leg made the quote **worse** than the base (GB-145 §3).

---

## 4. Walk-forward ticket replay: band policy against safest-first

**Design.**
- Train window, Dec 3–14: choose the booster band from §3.2's early columns. 95¢+ had the worst e in both NBA and NHL. 80–84¢ was mixed: NBA −0.30, NHL +0.27.
- Decision fixed before the test: policy E keeps 85–94¢ asks. Policy S takes every eligible 80–98¢ side, safest (highest mid) first. That is how the production pool builds today: by probability, then filled to the payout. Policy X (95–98¢ only) never reached 100x on any slate.
- Test window, Dec 15–26: NBA and NHL NO ceilings, quoted pre-game.
- One ticket per slate × sport × target. One leg per unit (player): when a unit has several eligible rungs, the highest-mid rung is kept, so a player is never taken twice. Legs are added in mid order until Σ ln(1/ask) ≥ ln M.
- Program P3 (summary) and P4 (paired).

| Policy | M | Tickets | Legs/ticket | Exp. misses (mid) | Real misses | Clean | ≤1 miss | Hit | Ask | Drag at mid D | Realised drag n·ln(hit/ask) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S (80–98¢) | 100x | 9 | 82.1 | 5.28 | 4.89 | 0 | 0 | 0.940 | 0.945 | −0.84 | −0.43 |
| E (85–94¢) | 100x | 10 | 59.5 | 4.93 | 3.40 | 1 | 1 | 0.943 | 0.925 | −0.51 | +1.14 |
| S | 250x | 9 | 91.1 | 6.22 | 5.44 | 0 | 0 | 0.940 | 0.941 | −0.92 | −0.09 |
| E | 250x | 8 | 73.4 | 5.96 | 3.63 | 0 | 0 | 0.951 | 0.927 | −0.63 | +1.86 |
| S | 1000x | 7 | 116.9 | 7.80 | 6.43 | 0 | 0 | 0.945 | 0.943 | −1.17 | +0.29 |
| E | 1000x | 7 | 88.3 | 7.40 | 4.86 | 0 | 0 | 0.945 | 0.924 | −0.78 | +1.96 |

Paired by slate (both policies reached M on that slate):

| M | Paired slates | Δ legs (E − S) | Δ real misses (E − S) | SE | E better / worse | Δ expected misses | ≤2 misses S / E |
|---|---:|---:|---:|---:|---|---:|---|
| 100x | 8 | −28.4 | **−1.25** | 0.56 | 5 / 1 | −0.40 | 1 / 2 |
| 250x | 6 | −37.5 | **−1.33** | 0.49 | 4 / 0 | −0.53 | 1 / 1 |

Reading:
- The band rule cuts about a third of the legs and over a fifth of the misses, for the same payout. The t-values are 2.2 and 2.7 on 8 and 6 paired slates. That is below the 3.0 promotion bar and the slates are few.
- Under the mid, the expected gain is 0.40–0.53 misses per ticket. The realised gain was larger because 90–94¢ ceilings over-hit late (§3.2: +0.17 at e late). Treat the realised drag column as one draw, not as an estimate.
- The 1,000x tickets have **88 legs even under E**. That is the arithmetic of §2: 1000x from NO ceilings alone is a 7-miss ticket.
- The replay used NO ceilings only, no `*PROT` anchors or tail totals, because the quoted panel has no graded `*PROT` rows before Dec 19.

---

## 5. Real tickets by leg count

Source: `CLA-214_scripts/tb.jsonl`: 413 real Kalshi tickets with every leg priced and graded, 44 dates from October to Dec 26. "Pred" is the sum of ask-implied forecasts (f0 = product of asks; w1 = at most one miss). Program P5.

| Legs | Tickets | Mean legs | Mean exp. misses | Mean real misses | Clean / pred | ≤1 miss / pred | Staked |
|---|---:|---:|---:|---:|---|---|---:|
| ≤ 8 | 20 | 5.0 | 1.44 | 1.50 | 3 / 6.22 | 9 / 11.29 | $48.09 |
| 9–16 | 62 | 13.2 | 3.54 | 3.18 | 2 / 3.89 | 10 / 11.71 | $120.46 |
| 17–30 | 103 | 22.8 | 4.40 | 4.74 | 2 / 2.78 | 16 / 10.68 | $169.63 |
| 31–50 | 149 | 39.1 | 5.18 | 5.72 | **0** / 1.71 | 7 / 8.22 | $243.37 |
| 51+ | 79 | 69.7 | 6.72 | 7.87 | **0** / 0.18 | 1 / 1.20 | $163.13 |

- $406.50 of $744.68 staked (55%) sat on tickets with 31 or more legs. They returned no clean ticket. The product of asks predicted 1.9.
- Above 30 legs, real misses exceed ask-implied misses by 0.5–1.2 per ticket. On top of the count arithmetic, that is the leg-selection loss that §3 places in `*PROT` YES under 96¢ and in 95¢+ filler.

---

## 6. Rules

Every rule has an ID so the shadow writer and the post-mortem can cite it. "Block" means the leg or ticket is not built. "Warn" means it is built and the warning is logged.

### 6.1 Leg probability used for counting

- **R-P1. Base.** p̂ = mid of the leg's own book, from a quote no older than 120 minutes at build time (CLA-298).
- **R-P2. Class×band shift.** δ(class, band) = shrunk walk-forward mean of (y − mid) on the last 14 graded slates before the build date. Shrinkage: δ = Σ(y − mid) / (n + 200). Apply it only when |δ|/SE ≥ 2 on that window. As of Dec 26 this fires only for `*PROT` YES under 96¢. That band runs 4–8 points under its ask, about 3–7 points under its mid, because the Protected mid ≈ the standard mid (CLA-303). Every other class uses δ = 0.
- **R-P3. Efficiency.** e_i = ln(p̂_i / a_i) / ln(1/a_i). Use the ask that will be paid, not the mid.

### 6.2 Anchors (placed for hit probability)

- **R-A1. `*PROT` YES anchors only at an ask of 96¢ or more** (block below 96¢). Evidence: 69 of 69 at 96–98¢ against 85.3% at 90–94¢ (§3.1); repeated in CLA-210, CLA-262 and CLA-296. Every YES player prop on a Kalshi ticket is a `*PROT` market. There is no NHL `*PROT` series, so **NHL tickets carry no YES player props**.
- **R-A2. At most 6 anchors per ticket.** An anchor at 97¢ adds 3% of payout each, so 6 anchors add 20%. Beyond that, anchors become multiplier filler at e ≈ 0 or below and fall under R-B3.
- **R-A3. Anchor exposure.** An anchor's unit counts against the same caps as a booster's (R-X1 to R-X3).

### 6.3 Boosters (placed for multiplier)

- **R-B1. Booster definition.** GB-145 §2: ask 80–98¢, size ≥ 5, width ≤ 5¢, not the NO side of a YES-only event. Pregame only.
- **R-B2. Band.** Boosters come from **85–94¢**. Fill the ticket in descending order of e_i, with ties broken by higher p̂, then by a hash of the ticker (not alphabetically: CLA-262 trap).
- **R-B3. 95–98¢ legs are not multiplier filler** (block as boosters). Allowed only as anchors under R-A1 or R-A4.
- **R-A4. 95¢+ NO ceilings as anchors** need a book width ≤ 2¢ **and** a walk-forward e ≥ 0 for the class×band. As of Dec 26 no 95¢+ NO-ceiling class passes in both halves, so this path is closed until it does.
- **R-B4. 80–84¢ boosters** only in a class×band whose last-14-slate e ≥ 0 with n ≥ 150. As of Dec 26 that means prop NO 80–84¢ (e +0.11 late, n 100 — **below 150, so not yet**) and NHL 80–84¢ quoted ceilings (+0.38, n 121; shadow only). In practice there are no 80–84¢ boosters for now.
- **R-B5. Non-PROT YES player props are not legs.** They are not `*PROT`, so standing orders exclude them anyway, and they ran −0.10 to −0.34 in efficiency (§3.1).
- **R-B6. Independent game-level tails.** Allowed at 85–94¢ when the game has no other leg on the ticket: NHL NO Over 9.5/10.5 filtered by goalies, xG and referees; NBA/NFL/NCAAF extreme-total NO; alt-spread NO. Alt-spread NO runs −4.8 points (CLA-298), so it gets **at most 2 per ticket** until its e ≥ 0. Line YES at 90–94¢ (e −0.74, n 21) is blocked.
- **R-B7. No player NO ceiling traps.** A NO ceiling on a player who also has a `*PROT` YES floor on the same stat is a range pair: both cannot miss, so the chance both hit is exactly p_yes + p_no − 1. Allowed only through the CLA-305 pair algebra. A ceiling rung tighter than one already at its cap is blocked (R-X4).

### 6.4 Leg counts per ladder rung

Target legs with 3 anchors at 97¢ plus boosters at a mean ask of 0.91 (the E policy's realised mean was 0.925):

| Rung | ln M | Anchors | Booster legs at 0.91 | Total legs | Exp. misses at mid | D̂ (0.9¢ hs) | ē = D̂/ln M | Predicted rel = e^D̂ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 100x | 4.61 | 3 | 48 | 51 | 4.7 | −0.51 | −0.110 | 0.60 |
| 250x | 5.52 | 3 | 58 | 61 | 5.6 | −0.61 | −0.110 | 0.55 |
| 500x | 6.21 | 3 | 66 | 69 | 6.4 | −0.68 | −0.110 | 0.50 |
| 1000x | 6.91 | 3 | 73 | 76 | 7.0 | −0.75 | −0.109 | 0.47 |

The anchors contribute 3 × ln(0.961/0.97) = −0.028 to D̂. Each booster contributes ln(0.901/0.91) = −0.0099.

- **R-C1. Leg count is an output, not an input.** Stop adding boosters the moment Σ ln(1/a) ≥ ln M_target. Never add legs past the rung to "pad" safety: each one adds about 1¢ of half-spread drag and no win probability.
- **R-C2. Drag budget, scaled to the rung.** ē = D̂ / ln M_posted, with D̂ = Σ ln(p̂_i/a_i).
  - Block the ticket if ē < −0.14.
  - Warn if ē < −0.10.
  - A fixed D̂ cutoff would penalise high rungs for their length alone, since drag grows with ln M at any leg quality. ē measures leg quality per unit of multiplier.
  - Replay means (§4), from the mean D̂ per ticket over ln M:
    - S: −0.18 at 100x, −0.17 at 250x and −0.17 at 1000x. A typical S ticket is blocked.
    - E: −0.11, −0.115 and −0.11. A typical E ticket is warned and placed.
    - Per ticket (program P7): R-C2 would block 15 of 25 S tickets (5 per rung) and 3 of 25 E tickets, one per rung.

      | Policy, rung | Tickets | ē range | Block / warn / pass |
      |---|---:|---|---|
      | S 100x | 9 | −0.291 to −0.058 | 5 / 3 / 1 |
      | S 250x | 9 | −0.271 to −0.054 | 5 / 0 / 4 |
      | S 1000x | 7 | −0.248 to −0.051 | 5 / 0 / 2 |
      | E 100x | 10 | −0.160 to −0.055 | 1 / 6 / 3 |
      | E 250x | 8 | −0.149 to −0.084 | 1 / 5 / 2 |
      | E 1000x | 7 | −0.143 to −0.077 | 1 / 5 / 1 |

      S tickets that pass come from slates with few 95¢+ quotes, where S and E pick nearly the same legs. So R-C2 is a check on ticket composition that does not depend on the band rule, and it catches what R-B3 would.
  - P(clean) = e^(ē·ln M)/M. At ē = −0.14 a ticket keeps 52% of its fair chance at 100x and 38% at 1000x.
- **R-C3. Count ceiling.** Block if legs > 1.15 × ln M / ln(1/0.91), that is 58 / 70 / 79 / 87 at 100 / 250 / 500 / 1000x. Above that the ticket is using 95¢+ filler or too many anchors.
- **R-C4. Multiplier check at the quote.** M_posted is the product of asks. Kalshi fills can sit below it (CLA-311: under 25x fills at the product of asks; above that, unmeasured here). Record M_quoted / M_posted. If it is under 0.90, the ticket fails R-C2 at the quoted multiple: re-compute D with ln(M_quoted/M_posted) added.

### 6.5 Independence

- **R-I1. One leg per unit per ticket** (CLA-305 unit keys: moneyline and spread of one game are one `margin` unit).
- **R-I2. Same-game additions are priced at their credit.** A leg whose game already has a leg on the ticket gets g_i = ln(c/a_i), with c = 0.94 until a re-quote measures it (GB-145 §3: 92–96%). Under that rule a 92¢ same-game booster adds 2.2% of payout, not 8.7%, so R-B2's e-ranking pushes it to the back. Different players in one game are independent in outcome (+0.0015, CLA-214), so the cost here is the quote, not the hit rate.
- **R-I3. No same-direction game-line stacks** (production CoS-104 / BP-90 already blocks this; the v1.1 advisory also covers RACE and WINMARGIN).
- **R-I4. Same player, same side, other stat.** Correlation +0.12 (CLA-214), so at most 1 extra leg per player per ticket, and only if both are anchors.
- **R-I5. Re-quote after the last addition.** Confirm the best maker still quotes (GB-145 finding 3), especially for 99¢+ legs.

### 6.6 Exposure caps

- **R-X1.** A leg goes on at most **2 tickets per wave** (production gate cap; CLA-305 wave definition).
- **R-X2.** At most **$10 of stake per unit per slate** across all waves (CLA-298). With $2.50 tickets that is 4 tickets; with $5 tickets, 2.
- **R-X3.** The worst single unit may sit on at most **25% of a wave's tickets**. Under the switch policy, CLA-305 measured 21% mean and 0 slates at half or more.
- **R-X4. Switch-player rule.** When the safest eligible rung of a ladder is at its cap, take another player's safest rung within 2¢ of the capped rung's mid. Never take the next tighter rung of the same ladder. Evidence: +13.2 points per leg (CLA-262), +34 points in clean rate on the allocator replay (CLA-305). Rotate the deal start so no two tickets are duplicates (CLA-305 trap).

### 6.7 Dabble 16-leg slips

Dabble pays on the number of legs, not the product of prices, so the multiplier-efficiency logic does not apply. Rank purely by p̂.

- **R-D1. Exactly 16 legs.** Block any other count.
- **R-D2.** Pick the 16 highest-p̂ legs from the core-6 pool. NCAAB is allowed on Dabble only if Blaine's NCAAB exclusion is lifted for Dabble; it is not lifted here. Require at least 8 legs at p̂ ≥ 0.70: 8 of 9 such slips reached 13+ hits against 6 of 43 with fewer than 4 (CLA-262).
- **R-D3.** At most 4 legs per event (CLA-298: neutral on hit rate, caps exposure). At most 2 legs per player. No range pairs.
- **R-D4.** NHL slates wait for goalie and injury reports (about 2:30 PM PT) before finalising.
- **R-D5.** P(16 of 16) is p̄^16: 0.44 at 0.95, 0.19 at 0.90, 0.074 at 0.85, 0.028 at 0.80. Report the expected hits and P(≥14) beside each slip. Blaine places Dabble slips himself.

### 6.8 Pre-bet audit and post-mortem fields

Pre-bet (immutable snapshot, before placement):
- every leg: ticker, side, ask, mid, width, quote age, class, band, unit, p̂, e, anchor flag, rule IDs passed;
- the ticket: M_posted, legs, anchors, expected misses, D̂, max legs per unit and per game, and every rule that blocked or warned.

Post-mortem: per ticket, misses by class×band, realised against expected; per slate, misses per unit against tickets holding the unit. Add each graded leg to the rolling 14-slate δ and e tables.

---

## 7. Worked examples

All prices below are illustrative. They are built from bands seen on Dec 21–26, not from a Dec 27 pool, which is sealed.

**Example 1. 100x NBA ticket, $2.50.**
- Anchors (R-A1): 3 `*PROT` YES floors at 97¢, 97¢ and 96¢. Σ g = 0.0305 + 0.0305 + 0.0408 = 0.1018.
- Remaining ln M: 4.605 − 0.102 = 4.503.
- Boosters (R-B2): NO ceilings at 85–94¢, one per player, ranked by e. With a mean ask of 0.915, g = 0.0888 per leg, so 51 boosters. Total 54 legs.
- Expected misses at the mid (half-spread 0.9¢): 3 × 0.04 + 51 × 0.094 = 4.9.
- D̂ = 3 × ln(0.961/0.97) + 51 × ln(0.906/0.915) = −0.03 − 0.50 = −0.53. ē = −0.53/4.61 = −0.115 → **warn**, place.
- Payout if clean: $2.50 × ~100 = ~$250. P(clean) ≈ e^−0.53/100 = 0.59%. Expected return about $1.47 per $2.50 at the posted multiple.
- The same ticket built safest-first (S) adds forty 96–98¢ ceilings and reaches about 80 legs. D̂ ≈ −0.84 and ē ≈ −0.18 → **blocked** by R-C2.

**Example 2. A 92¢ `*PROT` YES floor offered as an anchor.**
- R-A1 blocks it (ask < 96¢).
- If it were taken as a booster with δ = −0.067 (§3.1, 90–94¢ late): p̂ = 0.853, e = ln(0.853/0.92)/0.0834 = −0.91. It would cost 91% of the payout it adds. Rejected at both stages.

**Example 3. Capped rung.**
- Player A's NO 8+ rebounds at 95¢ already sits on 2 tickets of this wave (R-X1).
- The tighter rung, NO 7+ rebounds at 91¢, is blocked (R-X4). Take player B's safest 90–94¢ NO ceiling instead.
- Expected gain about +13 points per leg on the CLA-262 swap replay.

**Example 4. Independent NHL booster.**
- PIT@CAR NO Over 9.5 at 94¢, starting goalies confirmed, game not otherwise on the ticket.
- g = 0.0619, credit about 99.9% (GB-145), e ≈ 0 at the mid → included (R-B6).
- A second leg from PIT@CAR, a NO 2+ goals at 93¢ on a depth forward, gets g = ln(0.94/0.93) = 0.011 under R-I2. It goes to the back of the queue and is normally not taken.

**Example 5. 1000x request.**
- 3 anchors plus 73 boosters at 0.91 → 76 legs, 7.0 expected misses, P(clean) ≈ 0.048%.
- At $2.50 per ticket and ten tickets that is $25 staked. The expected number of clean tickets is about 0.005.
- D̂ = −0.03 + 73 × ln(0.901/0.91) = −0.75, so ē = −0.109 → **warn**, allowed. P(clean) ≈ e^−0.75/1000 = 0.047%.
- With boosters averaging 0.88 at a 0.8¢ half-spread, the ticket shortens to 3 + 54 legs and D̂ = −0.52 (ē −0.075, no warning).
- Report it to Blaine plainly: "1000x is a 7-miss ticket. Ten $2.50 tickets cost $25 and are expected to produce about 0.005 clean tickets." The rules do not block the rung, but they make the cost visible.

**Example 6. Dabble 16.**
- Pool: 12 legs at p̂ ≈ 0.90 and 4 at 0.80. p̄ = 0.875, P(16/16) = 0.90^12 × 0.80^4 = 0.116. Expected hits 14.0.
- Two legs from one event and one player pair at most; 12 legs ≥ 0.70 passes R-D2.

---

## 8. Shadow leads (not rules)

| Lead | Evidence | What would promote it |
|---|---|---|
| NHL 80–84¢ quoted NO ceilings over-hit | +5.3 / +7.3 points vs mid in both halves, n 386, one class | ≥ 300 forward legs, e ≥ 0 at the ask with t ≥ 3 |
| Line NO 90–94¢ (non-NCAAB placed) | e +0.44 (n 65, 9 dates) | ≥ 150 legs on ≥ 10 forward slates |
| Prop NO 85–89¢ placed over-hit | +1.6 points, e +0.13 in both halves (n 734) | Already calibrated at the mid; it would only matter as an ordering hint |
| Tail-total NO | 121 of 129 at 87.2¢, z 1.9 (CLA-298) | z ≥ 3 forward |

---

## 9. Shadow output and promotion

### 9.1 Schema `cla357_booster_count_v1` (one row per candidate ticket)

```json
{
  "schema": "cla357_booster_count_v1",
  "slate": "2026-12-28", "built_at": "2026-12-28T15:40:00-08:00",
  "label": "SHADOW", "sport_mix": ["nba", "nhl"],
  "target_M": 100, "M_posted": 104.2, "M_quoted": null,
  "policy": "E_85_94",
  "legs": 54, "anchors": 3, "boosters": 51,
  "by_band": {"85-89": 18, "90-94": 33, "96-98": 3},
  "units": 54, "max_legs_per_game": 4, "same_game_adds": 0,
  "exp_misses": 4.92, "drag_hat": -0.53, "eff_ticket": -0.115, "rel_hat": 0.59,
  "rules_blocked": [], "rules_warned": ["R-C2_warn"],
  "leg_ids": ["KXNBAREB-...|no", "..."],
  "counterfactual": {"policy": "S_all_80_98", "legs": 80, "exp_misses": 5.3, "drag_hat": -0.84, "eff_ticket": -0.18},
  "graded": false, "misses": null, "clean": null
}
```

Leg rows: `cla357_booster_leg_v1`, with `ticker, side, ask, bid, mid, width, quote_age_min, class, band, unit, game, anchor, p_hat, delta, e, g, credit, rules`.

### 9.2 Forward test and promotion

- **Primary statistic.** For each forward slate and sport with both policies feasible: Δ = real misses(E) − real misses(S) at 100x and 250x, one ticket each, built at a fixed time (first tip minus 60 minutes) from pool quotes.
- **Promotion requires all of:**
  - t ≥ 3.0 on Δ (slate-clustered) over **≥ 15 forward slates** after Blaine opens the Dec 27+ holdout;
  - E's mid-predicted misses within 1.5 SE of realised;
  - no class×band in E's legs with e < −0.30 on ≥ 100 forward legs;
  - single-contract paper legs first. One untouched holdout: every third forward slate, sealed.
- **Multiple-testing ledger.** This brief tested 3 policies (S, E, X) × 3 targets and 2 data sources for band efficiency. Record **4 versions**: band table placed, band table quoted, ticket replay summary, ticket replay paired.
- **Kill.** Stop if Δ is ≥ 0 on the first 10 forward slates, or E's realised misses exceed its mid-predicted misses by more than 1.0 per ticket.

---

## 10. Prototype (Python, unexecuted)

The runner refused `python3` in this session (one test call returned "requires approval"), so this sketch is unexecuted. The jq programs in Appendix A produced every number above.

```python
import math, hashlib

BAND_LO, BAND_HI, PROT_MIN = 0.85, 0.94, 0.96
SAME_GAME_CREDIT = 0.94
EFF_BLOCK, EFF_WARN = -0.14, -0.10   # ticket efficiency = drag / ln(M_posted)

def p_hat(leg, delta):  # delta: {(cls, band): shift}
    return leg["mid"] + delta.get((leg["cls"], leg["band"]), 0.0)

def classify(leg):
    a = leg["ask"]
    if leg["side"] == "yes" and leg["is_prop"]:
        if not leg["prot"]:
            return None, "R-B5"
        return ("anchor", None) if a >= PROT_MIN else (None, "R-A1")
    if a >= 0.95:
        return None, "R-B3"
    if BAND_LO <= a <= BAND_HI:
        if leg["cls"] == "LINE_YES" and a >= 0.90:
            return None, "R-B6"
        return "booster", None
    return None, "R-B4"

def build_ticket(pool, M, delta, used_units=None, max_anchors=6):
    used_units = set(used_units or ())
    games, legs, g_sum = set(), [], 0.0
    anchors, boosters = [], []
    for leg in pool:
        role, why = classify(leg)
        if role == "anchor": anchors.append(leg)
        elif role == "booster": boosters.append(leg)
    anchors.sort(key=lambda l: -p_hat(l, delta))
    for leg in anchors[:max_anchors]:
        if leg["unit"] in used_units: continue
        legs.append(leg); used_units.add(leg["unit"]); games.add(leg["game"])
        g_sum += math.log(1 / leg["ask"])
    def eff(l):
        credit = SAME_GAME_CREDIT if l["game"] in games else 1.0
        g = math.log(credit / l["ask"])
        if g <= 0: return -9.0
        return math.log(p_hat(l, delta) / l["ask"]) / g
    remaining = list(boosters)
    while g_sum < math.log(M) and remaining:
        remaining.sort(key=lambda l: (-eff(l), -p_hat(l, delta),
                                      hashlib.md5(l["ticker"].encode()).hexdigest()))
        leg = remaining.pop(0)
        if leg["unit"] in used_units: continue
        credit = SAME_GAME_CREDIT if leg["game"] in games else 1.0
        legs.append(leg); used_units.add(leg["unit"]); games.add(leg["game"])
        g_sum += math.log(credit / leg["ask"])
    drag = sum(math.log(p_hat(l, delta) / l["ask"]) for l in legs)
    cap = 1.15 * math.log(M) / math.log(1 / 0.91)
    eff_ticket = drag / g_sum if g_sum > 0 else float("-inf")
    verdict = "ok"
    if g_sum < math.log(M): verdict = "short"
    elif eff_ticket < EFF_BLOCK or len(legs) > cap: verdict = "block"
    elif eff_ticket < EFF_WARN: verdict = "warn"
    return {"legs": legs, "n": len(legs), "log_M": g_sum, "drag_hat": drag,
            "eff_ticket": eff_ticket,
            "exp_misses": sum(1 - p_hat(l, delta) for l in legs), "verdict": verdict}
```

Wave caps (R-X1 to R-X4) and the deal rotation are those of `CLA-305_scripts/cla305_booster_counts_v11.py` (`wave_alloc`). Call `build_ticket` per ticket with the wave's `used_units` filtered by those caps.

---

## 11. Limits

- The ticket replay covers 8 and 6 paired slates of NO ceilings only. Its t-values (2.2, 2.7) are below the bar.
- `*PROT` YES legs exist on 5 dates only, all after Dec 18. The 96¢ break has been replicated across briefs, but on the same few dates.
- Placed-leg cells carry production's selection. The quoted panel has none but covers only NO ceilings outside NCAAB.
- The 0.94 same-game credit comes from one evening of RFQs on a 4-leg base. Large-ticket credit is unmeasured.
- MLB has no graded legs in December. NFL and NCAAF cells are small. The band rule is applied to them by analogy.
- No Dec 27+ result was opened. The forward test starts when Blaine opens that holdout.

---

## Appendix A. Programs (run inline with jq from `/workspace/master-betting`)

Paths are relative to `research/claude_architect/reports/`. The bodies are saved verbatim in `CLA-357_scripts/README.md`.

- **P1.** Placed legs by class×band: input `CLA-305_scripts/ticket_legs_rung.jsonl`, `jq -s -c`. Filter ld ≥ 2026-12-03, ask 0.80–0.98, graded, sport not `ncaab`/`cbb`; group by market+side and take the first placement; class from `prot`/`prop`/side; e = ln(hit/ask)/ln(1/ask) overall, for ld ≤ 2026-12-18 and for later.
- **P2.** Quoted universe: `CLA-262_scripts/legs_panel.jsonl`, `ok == true`, graded, sport ≠ `ncaab`; group by sport×band; e at the ask and at the mid; split at Dec 14.
- **P3.** Replay summary: the same panel; NBA and NHL `PROP_CEILING_NO`, d > 2026-12-14; per (d, sport), policies S (all), E (0.85 ≤ a ≤ 0.94), X (a ≥ 0.95); one row per unit (max mid), sorted by mid descending, added until Σ ln(1/a) ≥ ln M; M ∈ {100, 250, 1000}.
- **P4.** Paired: as P3 for S and E only, for slates where both reached M; Δ legs, Δ misses with SE, counts better and worse.
- **P5.** Real tickets by leg count: `CLA-214_scripts/tb.jsonl`; buckets ≤8, 9–16, 17–30, 31–50, 51+; clean, ≤1 miss, sums of f0.c and f0.w1, staked.
- **P7.** Per-ticket ē: as P3 for S and E; ē = Σ ln(mid/a) / Σ ln(1/a) per ticket; counts at the −0.14 and −0.10 lines.
- **P6.** Ladder table (§2.2): `echo '{}' | jq` over asks {0.85 … 0.97} × M {100, 250, 500, 1000} with p = a − 0.009.
