# CLA-402 — Leg-selection rules: follow-through on CLA-365 ("§5. Status at 5:23 PM PT", GB-145)

**Author:** Claude Architect, Worker 3 · **Written:** Sun Dec 27 2026, evening PT · **Status:** research and specification only.

No database was opened: not `master.db`, `pm.db`, `snapshots.db`, any `-wal`/`-shm` file, nor `odds_hist.db`. This run placed no order, sent no RFQ, edited no production code, touched no daemon and made no commit or push. The **research-only hold of Dec 27, 12:36 PM PT** applies. Nothing below goes into a live ticket, a Dabble slip or live model code until Blaine has seen it and said yes.

**Holdout.** No result for a game dated Dec 27, 2026 or later was opened. Inputs end between Dec 22 (NHL game file) and Dec 26 (placed tickets).

**Runner note.** `python3` was refused in this runner. Every number comes from inline `jq` over JSONL extracts already on disk. `CLA-402_scripts/cla402_rules.py` is an **unexecuted** spec. The programs (Q1–Q11), golden values and the multiple-testing ledger are in `CLA-402_scripts/README.md`.

**Evidence tags.** **[M]** measured in this run · **[R]** from a named repo report, not re-run · **[S]** specification or design proposal.

---

## 0. Bottom line

CLA-365 turned the eight GB-145 follow-up studies into one rulebook. This run re-tested its five load-bearing claims on pre-Dec-27 data, reproduced its golden values first (team tails 144 legs, 50 games, 93.1% vs 89.5%, +3.6 ± 2.5 pp), and then split each claim further. Three rules change, two keep their status with weaker evidence than CLA-365 claimed, and one is retired.

1. **The team-tail booster edge is in totals and team totals, not in spreads.** Excluding alt-spread and puck-line NO legs, placed team-tail legs hit **95.5% vs an ask of 89.6%: +5.9 pp, game-clustered SE 2.3, 89 legs, 46 games, Brier at ask 0.047** [M]. The edge holds in both folds: **+5.9 (SE 4.2) to Dec 12 and +5.8 (SE 3.0) after**. Spread NO legs ran at their ask, −0.2 ± 4.9 (55 legs), and flipped sign between folds (+10.5, then −3.9). That agrees with CLA-298, where alt-spread NO went 110 of 135 at 86.3¢ [R]. **Rule change:** K3 is split. K3a (totals and team totals) stays the first booster class in line for a forward test. K3b (alt-spread and puck-line NO) drops to shadow-only. The z is 2.6, so nothing is promoted.
2. **CLA-365's NHL shortfall is a puck-line problem, not rising scoring.** NHL total NO legs went **17 of 18 (94.4% vs 91.1%)**. NHL puck-line NO went **9 of 12 (75.0% vs 90.5%)**, and two of the three misses are nested rungs from one game (UTA@VAN, Dec 21) [M]. Scoring is still worth watching. December NO Over 10.5 is **92.7%** (165 games) against a three-season prior of 95.3% (z ≈ 1.6), which is too close for a fixed "Over 10.5 always admits" rule [M]. **Rule change:** NHL tail NO is admitted only when the ask sits at least 1¢ under an as-of base rate (§4.2).
3. **The ladder gate was too short at 250x and 500x, and length cannot buy 1000x.** On 162 placed tickets, 161 fills sit on a $0.0001 price grid (fill multiple = 10,000 ÷ integer ticks) [M], confirming CLA-394. Fill ÷ posted falls steadily with length: **0.73 / 0.68 / 0.62 / 0.48 / 0.13** for posted 25–100 / 100–300 / 300–1,000 / 1,000–3,000 / 3,000+ [M]. To reach the target fill on about 80–90% of tickets you need a posted product of **≈140 for 100x (20 of 22 reached it), ≈600 for 250x (9 of 10) and ≈1,100 for 500x (19 of 23)**. CLA-365 assumed 363 and 805, and tickets posted at 300–600 reached 250x only 14 of 23 times. **1000x fills happened on 7 of 44 tickets posted at 1,000 or more, whatever their length (3/23, 2/11, 2/10)** [M]. **Rule change:** new gate values, a cap that trims tickets back down to the gate, and a 1000x rung only when an authorised re-quote shows a price of 10 ticks or less.
4. **The `*PROT` 96¢ floor (K2) stays as the working rule, but it is not a hit-probability cliff.** Tracked player YES floors at 96–98¢ went 37 of 37 to Dec 15 and 35 of 38 after (92.1% vs mid 95.5%, −3.4 ± 4.5) [M]. CLA-394 found 45 of 48 at 96¢+ in Nov 8 – Dec 15 [R]. Pooled, 96¢+ floors hit about at their mid, and so do 90–96¢ floors in the tracked panel (−0.4 and −0.8 pp by fold) [M]. The sub-96¢ shortfall is in **placed** legs from the Dec 16–26 YES-floor regime (CLA-394) [R]. K2 is unchanged because it is the standing working rule and loosening it would be a promotion. The case for keeping it now rests on regime risk plus CLA-394's walk-forward gate (ON for Dec 28), not on a cliff.
5. **Dabble: the NBA "less" haircut (D1) fails walk-forward and is retired.** From the 4th graded date on (851 legs, 34 dates), Brier was 0.2100 with raw `pf`, 0.2099 with the fixed −5 pp haircut and 0.2120 with an adaptive league × side offset [M]. In the test window the NBA "less" gap is −2.6 pp, not −5.1. Rank by raw `pf`. On the 49 complete graded slips the legs hit **507 against 515.9 expected**. The best slip went 15 of 16, and none went 16 of 16 against about 0.85 expected (mean P16 1.73%) [M].
6. **Reuse (V10) is an exposure cap, not an accuracy veto.** Legs on 3–4 tickets ran −5.0 ± 1.8 pp, but legs on 5 or more ran +3.5 ± 3.0. The 3–4 bucket is player NO and sub-96¢ `*PROT` YES, both banned already. Reused team-level legs went 18 of 19 (tail NO 15 of 16) [M].
7. **K1 (winning-side game YES) is the least-tested class in the rulebook.** It has 11 placed legs at 80–95.5¢: 81.8% vs 85.1% [M]. CLA-365's worked examples get most of their capacity from K1. K1 stays (the standing order asks for winning-side anchors) and is shadow-logged from the first build.
8. **The CLA-365 prototype has four defects** (static review, §7): team-total legs and NHL Over-2.5 YES floors fall silently to K4; there is no upper length cap; the ladder constants are stale; and ties have no deterministic order. All four are fixed in `cla402_rules.py`.

**Net effect for Blaine, if adopted:** fewer 250x, 500x and 1000x rungs will pass the gate. The ones that pass will be shorter than today's 1000x tickets and will reach their target fill more often. The builder will skip a rung and say so, rather than lengthen a ticket in the hope of reaching it.

---

## 1. What CLA-365 claimed, and what this run found

| # | CLA-365 claim | Test here | Result | Status change |
|---|---|---|---|---|
| C1 | Team-level tail legs beat the ask by +3.6 ± 2.5 pp (K3) | Q1/Q2: split by series and fold | Totals and team totals +5.9 ± 2.3, stable across folds; spreads −0.2 ± 4.9, unstable | **K3 split into K3a and K3b** |
| C2 | NHL tail NO −4.2 ± 7.0, "scoring rising" | Q1 NHL by series; Q3 NHL game totals by month | Totals 17/18; puck line 9/12; Dec NO Over 10.5 92.7% | **NHL: base-rate cap; puck line to shadow** |
| C3 | NBA line-relative thresholds (+25 → 93.3%, +30 → 95.9%) | Q4: CLA-085 walk-forward legs, 147 games | +25: 95.2% (pred 92.4); +30: 97.3%; YES −25: 94.6%, but 89.7% in the Nov block | Thresholds **confirmed** as calibrated classes |
| C4 | Posted needed 140 / 363 / 805 / 1,530 for 100x / 250x / 500x / 1000x | Q6–Q8: 162 placed tickets | 140 / ≈600 / ≈1,100 / not reachable by length | **L1 re-based; L7 added** |
| C5 | `*PROT` YES < 96¢ is the weakest class (K2 at 96¢) | Q11 tracked panel; CLA-394 | No cliff at 96¢; the shortfall is a placed-leg regime from Dec 16–26 | K2 **kept**, rationale changed |
| C6 | Dabble NBA "less" haircut −5 pp (D1) | Q5 walk-forward | Brier −0.0001 fixed, +0.0020 adaptive | **D1 haircut retired** |
| C7 | V10: reused legs −2.9 ± 1.7 | Q9 | Non-monotone; confounded with banned classes | V10 **exposure only** |
| C8 | K1 winning-side legs carry ladder capacity | Q10 | 11 legs, 81.8% vs 85.1% | **Shadow-log K1** |

---

## 2. Data

| Source | Rows | Window | Used for |
|---|---|---|---|
| `CLA-365_scripts/uleg.jsonl` | 3,539 unique (day, leg), 162 tickets | Nov 30 – Dec 26 | Team tails by series, folds, reuse, K1 |
| `CLA-361_scripts/tickets.jsonl` | 162 graded tickets with fill price `P` | Nov 30 – Dec 26 | Fill ÷ posted, attainment, price grid |
| `CLA-084_scripts/g_2026.jsonl`, `g_hist.jsonl` | 600 and 3,935 NHL games, exact finals | 2026-27 to Dec 22; 2023-24 to 2025-26 | NHL tail base rates by rung and month |
| `CLA-085_scripts/nba_wf_legs.jsonl` | 2,352 legs (147 test games × 16) | Nov 16 – Dec 25, three walk-forward blocks | NBA line-relative thresholds |
| `CLA-088_scripts/legs_all.jsonl` (size 16) | 1,040 graded legs, 67 slips | Oct 21 – Dec 25 | Dabble walk-forward |
| `CLA-103_scripts/panel_trk.jsonl` | 25,712 tracked legs (ask, mid, outcome) | Dec 3 – Dec 25 | Player YES floors by band vs mid |

Caveats. The placed-leg sources (uleg, tickets) are a builder-selected sample, so a class that looks good there may owe some of it to selection. CLA-298's team-tail counts come from the same placed tickets, so they confirm the split but are **not independent evidence**. The tracked panel has team-level legs only for NCAAB, so it cannot test K3 in the core sports.

---

## 3. Measurements

### 3.1 Team tails by series (Q1) [M]

Placed legs, ex-NCAAB, ask 85–95.5¢. SE is game-clustered.

| Series / side | Legs | Games | Hit % | Ask % | Gap pp (SE) | Misses | Brier at ask |
|---|---|---|---|---|---|---|---|
| NBA spread NO | 38 | 17 | 94.7 | 89.1 | +5.7 (3.7) | 2 | 0.053 |
| NBA total NO | 26 | 17 | 92.3 | 88.8 | +3.5 (5.5) | 2 | 0.070 |
| NBA total YES | 12 | 9 | 91.7 | 89.6 | +2.1 (8.8) | 1 | 0.080 |
| NBA team total NO / YES | 13 / 2 | 4 / 2 | 100 / 100 | 88.3 / 90.5 | +11.7 / +9.5 | 0 | 0.014 |
| NHL total NO | 18 | 17 | 94.4 | 91.1 | +3.3 (5.8) | 1 | 0.057 |
| NHL total YES | 6 | 6 | 100 | 90.7 | +9.3 | 0 | 0.010 |
| **NHL puck line NO** | **12** | **11** | **75.0** | **90.5** | **−15.5 (15.7)** | **3** | **0.204** |
| NFL spread NO | 4 | 2 | 75.0 | 89.0 | −14.0 | 1 | 0.197 |
| NFL totals / team totals | 9 | 4 | 100 | 89.0 | +11 | 0 | 0.013 |
| **All SPREAD** | **55** | **31** | **89.1** | **89.3** | **−0.2 (4.9)** | 6 | 0.096 |
| **All TOTAL** | 67 | 43 | 94.0 | 89.7 | +4.3 (3.0) | 4 | 0.058 |
| **All TEAMTOTAL** | 19 | 7 | 100 | 88.7 | +11.3 (0.7) | 0 | 0.013 |
| **All ex-SPREAD** | **89** | **46** | **95.5** | **89.6** | **+5.9 (2.3)** | 4 | **0.047** |
| All (reproduces CLA-365) | 144 | 50 | 93.1 | 89.5 | +3.6 (2.5) | 10 | 0.066 |

### 3.2 The split holds in both folds (Q2) [M]

| Group | Fold | Legs | Games | Days | Hit | Ask | Gap (SE) | Brier |
|---|---|---|---|---|---|---|---|---|
| TOTALS (total + team total) | F1 ≤ Dec 12 | 27 | 15 | 2 | 96.3 | 90.4 | +5.9 (4.2) | 0.042 |
| TOTALS | F2 ≥ Dec 16 | 59 | 30 | 5 | 94.9 | 89.1 | +5.8 (3.0) | 0.051 |
| SPREAD | F1 | 14 | 7 | 2 | 100 | 89.5 | +10.5 (0.8) | 0.012 |
| SPREAD | F2 | 41 | 24 | 4 | 85.4 | 89.3 | −3.9 (6.3) | 0.125 |

Totals give the same answer in both folds. Spreads do not. The F1 spread cell is 7 games on 2 days, so its +10.5 says little. The thing to note is that spreads are the only team-tail group whose sign changed.

### 3.3 NHL scoring and the tail rungs (Q3) [M]

Exact NHL finals. The ticker suffix `-k` means Over k − 0.5, so `-10` is Over 9.5. Cells give the NO hit rate.

| Window | Games | Mean goals | NO Over 9.5 | NO Over 10.5 | NO Over 11.5 |
|---|---|---|---|---|---|
| 2023-24 | 1,312 | 6.23 | 92.4 | 94.9 | 98.8 |
| 2024-25 | 1,312 | 6.08 | 92.6 | 96.0 | 98.6 |
| 2025-26 | 1,311 | 6.25 | 92.9 | 95.0 | 98.3 |
| 2026-27 October | 218 | 6.37 | 94.0 | 96.3 | 99.1 |
| 2026-27 November | 209 | 6.30 | 92.8 | 93.8 | 98.6 |
| 2026-27 December (to Dec 22) | 165 | 6.40 | **90.3** | **92.7** | **97.0** |
| 2026-27 season | 600 | — | 92.3 | 94.2 | 98.2 |

Three-season NO rate for rungs 7–14 (`P(total < k)`): 55.1, 75.1, 82.5, 92.6, 95.3, 98.6, 99.3, 99.9.

The month-to-month rise in 11+-goal games (3.7% → 6.2% → 7.3%) is z ≈ 1.6 against the prior. It is not established, but it is large enough that a 94–95¢ NO Over 10.5 has no margin in December. Placed NHL total NO legs were mostly rung `-10` and went 11 of 11. The single miss was a **rung `-8` NO at 93¢** (CHI@PIT, Dec 8). Before the game, NO Over 7.5 is worth about 75%, so a 93¢ ask means the quote was in play or stale. This is the basis for veto V12.

### 3.4 NBA line-relative thresholds (Q4) [M]

CLA-085 walk-forward legs (147 test games, three blocks). `p0` is the walk-forward prediction made before each block.

| Leg | Offset from close | Hit | `p0` | Brier vs `p0` | Nov 16 / Dec 6 / Dec 16 blocks |
|---|---|---|---|---|---|
| NO Over | +20 | 88.4 | 88.0 | 0.103 | 87.2 / 85.2 / 92.6 |
| NO Over | **+25** | **95.2** | 92.4 | 0.046 | 94.9 / 94.4 / 96.3 |
| NO Over | +30 | 97.3 | 95.3 | 0.027 | 97.4 / 96.3 / 98.1 |
| YES Over | −20 | 90.5 | 88.2 | 0.087 | 79.5 / 94.4 / 94.4 |
| YES Over | **−25** | **94.6** | 91.5 | 0.052 | **89.7** / 96.3 / 96.3 |
| YES Over | −30 | 96.6 | 95.8 | 0.033 | 94.9 / 96.3 / 98.1 |
| NO favourite by | +25 | 97.3 | 94.7 | 0.027 | 100 / 96.3 / 96.3 |

Rows are the same 147 games at different offsets, so they are not independent. The +25 thresholds give the stated hit rates. Whether Kalshi's ask is under them is a separate question: CLA-073 put asks 0.4–3.3¢ above history [R]. So K3a admits on distance **and** on `p_leg ≤ distance-table rate − 0.01`. The YES −25 floor had a weak November block, so it stays the lower-priority NBA booster.

### 3.5 Fills, the price grid and ladder capacity (Q6–Q8) [M]

`P` is the recorded fill price per $1 contract. 161 of 162 equal an integer number of $0.0001 ticks, so the achievable fill multiples near the top are **1,429 (7 ticks), 1,111 (9), 1,000 (10), 909 (11), 833 (12), 769 (13), 714 (14), 667 (15), 625 (16), 588 (17), 556 (18)**.

| Posted product (Π 1/ask) | Tickets | Median fill ÷ posted | Median fill | Max fill | ≥ 100x | ≥ 250x | ≥ 500x | ≥ 1000x |
|---|---|---|---|---|---|---|---|---|
| 100–140 | 12 | — | 100 | — | 6 | 0 | 0 | 0 |
| 140–300 | 22 | 0.68 (100–300 bucket) | 120 | 303 | **20** | 1 | 0 | 0 |
| 300–600 | 23 | 0.62 (300–1,000) | 270 | — | 22 | 14 | 1 | 0 |
| 600–1,000 | 10 | | 476 | 588 | 9 | **9** | 4 | 0 |
| 1,000–2,000 | 23 | 0.48 (1,000–3,000) | 625 | 1,429 | 23 | 21 | **19** | 3 |
| 2,000–4,000 | 11 | | 769 | — | 11 | 9 | 8 | 2 |
| 4,000+ | 10 | 0.13 (3,000+) | 833 | 1,000 | 10 | 10 | 9 | 2 |

What this means:
- With calibrated legs, P(win) ≈ 1/posted, so fill ÷ posted is the **expected return per dollar before any leg edge**. It falls from 0.68 to 0.13 as tickets get longer. A 1000x ticket posted at 6,000 returns about $0.65 per $5 at calibrated legs; a 100x ticket posted at 170 returns about $3.50.
- Above posted ≈ 2,000 the fill barely rises (625 → 769 → 833) while P(win) keeps falling by the full posted ratio. **Extra legs past the gate are pure miss risk.** This matches CLA-394's trim counterfactual ($14.76 → $20.98 value at mid on Dec 27, contingent on the maker keeping its price) [R].
- CLA-400 gives a posted map of 140 / 400 / 1,050 / 3,700 [R, not re-run]. The 250x figure differs from this run's 600 because of the attainment level chosen: tickets posted at 300–600 reached 250x 61% of the time (14 of 23), and those at 600–1,000 did 90% of the time (9 of 10). The §4.5 numbers target about 80–90%.
- The 1000x target behaves like a **maker ceiling**, not a length problem: about 16% of tickets reached it at every length. Without a quote showing ≤ 10 ticks, no number of legs makes it likely.

### 3.6 `*PROT` / player YES floors vs mid (Q11) [M]

Tracked panel, NBA/NFL player YES (protected and standard together; the panel has no series flag), ex-NCAAB, gap against mid.

| Band | F1 (Dec 3–15) n · hit · mid · gap (SE) | F2 (Dec 16–25) n · hit · mid · gap (SE) |
|---|---|---|
| 85–90¢ | 434 · 89.6 · 86.4 · +3.3 (1.6) | 429 · 84.8 · 86.0 · −1.1 (1.8) |
| 90–96¢ | 389 · 90.7 · 91.1 · −0.4 (1.5) | 464 · 90.3 · 91.1 · −0.8 (1.7) |
| 96–98¢ | 37 · 100 · 95.6 · +4.4 | 38 · 92.1 · 95.5 · −3.4 (4.5) |
| 98¢+ | 12 · 91.7 · 97.3 · −5.6 (7.8) | 15 · 100 · 96.9 · +3.1 |

The tracked universe shows no cliff at 96¢. Floors at 96–98¢ hit 72 of 75 (96.0%) against a mean mid of 95.55%. Floors at 90–96¢ are within 1 pp of their mid in both folds. The placed-leg shortfall (`*PROT` 90–95¢ −6.8 pp in CLA-365, −4.9 for all placed sub-96¢ legs) therefore looks like builder selection inside a bad regime, which is CLA-394's conclusion too [R].

### 3.7 Dabble walk-forward (Q5) [M]

For each graded date from the 4th (Oct 31) on, the offset is fitted only on earlier dates.

| League / side | Test legs | Dates | Hit | `pf` | Brier raw | Brier fixed haircut | Brier adaptive |
|---|---|---|---|---|---|---|---|
| NBA less | 309 | 26 | 64.1 | 66.7 | 0.2162 | 0.2162 | 0.2187 |
| NBA more | 85 | 16 | 62.4 | 57.9 | 0.2446 | 0.2446 | 0.2462 |
| NHL less | 319 | 27 | 71.2 | 71.2 | 0.1933 | 0.1933 | 0.1970 |
| NHL more | 100 | 11 | 69.0 | 59.7 | 0.2197 | 0.2197 | 0.2164 |
| NFL less / more | 22 / 16 | 1 / 1 | 77.3 / 62.5 | 85.6 / 55.3 | — | — | — |
| **All** | **851** | **34** | | | **0.2100** | **0.2099** | **0.2120** |

`pf` bands over all graded legs: < 60: 57.6 vs 55.3 (323); 60–70: 60.8 vs 64.7 (429); 70–80: 73.1 vs 76.0 (167); 80–90: 81.3 vs 84.6 (64); 90+: **96.5 vs 91.7** (57). Ranking by `pf` works (hit rates rise with every band). As a level, `pf` is off by 3–5 pp in alternating directions, and no offset fitted on earlier dates corrects it.

### 3.8 Reuse and K1 (Q9, Q10) [M]

| Tickets carrying the leg (same day) | Legs | Games | Hit | Ask | Gap (SE) |
|---|---|---|---|---|---|
| 1 | 1,605 | 156 | 89.4 | 88.4 | +1.0 (0.8) |
| 2 | 459 | 70 | 89.8 | 90.1 | −0.3 (1.8) |
| 3–4 | 308 | 48 | 84.4 | 89.4 | −5.0 (1.8) |
| 5+ | 75 | 21 | 92.0 | 88.5 | +3.5 (3.0) |

Of the 308 legs in the 3–4 bucket, 203 are player NO and 75 are `*PROT` YES on Dec 21–22. Team-level legs in that bucket went 18 of 19 (tail NO 15 of 16, Over floors 3 of 3). K1 (winning-side moneyline or spread YES, 80–95.5¢): 11 placed legs on 11 games, 81.8% vs 85.1%; the moneyline subset went 7 of 8.

---

## 4. Rules v2 (complete card)

Status labels as in CLA-365. **STANDING**: a Blaine standing order, already in force. **CONSTRUCTION**: arithmetic or hygiene that leaves leg probabilities and live model code alone, but still goes to Blaine before it is wired in. **SHADOW**: log only until §8 is met. **Δ** marks a change from CLA-365.

### 4.1 Universe and hard bans (unchanged)

| ID | Rule | Status |
|---|---|---|
| U1 | Live Kalshi: NBA, NFL, NHL, NCAAF, MLB. No NCAAB legs (no `--include-ncaab`). Research covers all six core sports; never soccer, tennis, UFC or anything else. | STANDING |
| U2 | Protected Picks on for every ticket. Every YES player prop is a `*PROT` market. No NHL player YES (no `*PROT` series). | STANDING |
| U3 | No player NO ceilings of any kind. | STANDING |
| U4 | `KXMVECROSSCATEGORY-R` collections only; `-1MISS`/`-2MISS` not measured. | CONSTRUCTION |
| U5 | Pregame only; no live boosters; auto cash-out stays locked off. | STANDING |

### 4.2 Inclusion thresholds

Definitions: `ask` and `bid` are for the chosen side; `mid = (bid + ask)/2`; `w = ask − bid`; `p_leg = mid` when `w ≤ 0.05` and size ≥ 5, otherwise reject (V2). Missing bid → reject, never a halved mid. `dist_from_close` is measured on the winning side against the as-of consensus close at build time. `base_rate(rung)` is the as-of historical NO (or YES) rate for that rung.

| Class | ID | Admit when (all hold) | Per-ticket cap | Status |
|---|---|---|---|---|
| Winning-side game YES (moneyline, favourite spread) | K1 | 0.80 ≤ ask ≤ 0.95; `p_leg` ≥ Blaine's floor; the matchup rating agrees on the side | 1 per game | STANDING anchor; **Δ shadow-logged** (11 legs of evidence) |
| `*PROT` YES star floor (NBA/NFL) | K2 | ask ≥ 0.96 and mid ≥ 0.955; ask < 0.98; star active after the injury check; safest rung; one rung per player; CLA-394 G1 regime gate logged | ≤ 6 | Working rule, unchanged; **Δ rationale** (regime, not cliff) |
| Total / team-total booster | **K3a Δ** | 0.85 ≤ ask ≤ 0.955; distance ≥ table below; `p_leg ≤ table rate − 0.01`; no other leg from that game (I1) | 1 per game; NHL ≤ 2 | SHADOW, first in line for a forward test |
| Alt-spread / puck-line NO | **K3b Δ** | Not admitted; logged with the K3a fields | — | SHADOW only |
| Everything else | K4 | Rejected | — | — |

K3a table (distance beyond the close, or NHL absolute rung):

| Sport | Leg | Admit at | Measured rate | Source |
|---|---|---|---|---|
| NBA | NO Over game total | close + 25 | 95.2% (147 games, walk-forward) | Q4 [M] |
| NBA | YES Over floor | close − 25 (lower priority) | 94.6%, Nov block 89.7% | Q4 [M] |
| NBA | Team total NO / YES | close + 14 / − 14 | placed 15/15 at 88–90¢; no table | [S], Q1 |
| NFL | YES Over floor | close − 21; veto wind ≥ 15 mph | 96.5% | CLA-073 [R] |
| NCAAF | NO Over | close + 24 | 94.9% | CLA-073 [R] |
| NHL | **NO Over, rung ≥ `-11` (Over 10.5), and ask ≤ `nhl_base − 0.01`** **Δ** | `nhl_base(k) = 0.5 × season-to-date + 0.5 × three-season prior`; today: Over 10.5 = 0.948, Over 11.5 = 0.984 | Q3 [M] |
| NHL | YES Over 2.5 | ask ≤ 0.955 | 97.0% | CLA-073 [R] |
| MLB | YES Over floor | scales with the total (Coors fails fixed offsets) | — | CLA-073 [R]; off-season |

NHL NO Over 9.5 (`-10`) stays SHADOW: its December rate is 90.3%.

### 4.3 Vetoes (any one rejects the leg)

| ID | Veto | Status |
|---|---|---|
| V1 | Game started, or quote timestamp ≥ start − 2 min (start confirmed by a second source) | CONSTRUCTION |
| V2 | `w` > 5¢, size < 5, or a missing bid | CONSTRUCTION |
| V3 | NHL tail NO when both starters are in the worst goalie tercile and the environment is high | SHADOW |
| V4 | NFL YES Over floor with forecast wind ≥ 15 mph | SHADOW |
| V5 | CLA-077 same-game pairings (favourite cover + favourite-scorer NO; `*PROT` points YES + own team total NO; underdog `*PROT` YES + favourite blowout) | SHADOW |
| V6 | Ask ≥ 0.98 on any leg; ask > 0.955 on any booster | CONSTRUCTION |
| V7 | Re-quote after the last change is worse, or the best maker dropped out | CONSTRUCTION |
| V8 | `*PROT` star questionable/doubtful, or injury check not done (NHL: before ~2:30 PM PT goalie confirmations) | STANDING |
| V9 | NCAAB or any non-core sport on a live ticket | STANDING |
| V10 **Δ** | Leg on ≥ 3 open tickets in the wave: **exposure cap only** (the accuracy signal is confounded) | CONSTRUCTION |
| **V12 Δ (new)** | Team or game tail leg whose ask exceeds `base_rate(rung)` by more than 8¢: treat as in-play or stale and reject. Example: NHL `-8` NO at 93¢ against a 75% base (Dec 8, missed). | CONSTRUCTION (hygiene) |

### 4.4 Independence and exposure (dollars; unchanged except I5)

| ID | Rule |
|---|---|
| I1 | Boosters (K3a) only from games with no other leg on the ticket. |
| I2 | Across games, treat legs as independent (CLA-087: cross-game correlation ≈ 0). |
| I3 | Nested rungs on one game or player count as one exposure. |
| I4 | One rung per player per ticket. If the safer rung is at its cap, **switch to another player**; never move to a tighter rung on the same player. |
| I5 **Δ** | NBA: at most 1 game-line leg per game, because every main NBA pair type correlates positively (spread + total 0.19, two rungs of one total 0.49; CLA-394) [R]. |
| E1 | Per game: ≤ 40% of the wave's stake on tickets carrying that game. |
| E2 | Per leg (or nested rung): ≤ max($15, 30% of wave stake). |
| E3 | Per player: ≤ 3 tickets per wave. |
| E4 | Per sport: ≤ 60% of a ticket's legs when another core sport has admissible legs. |

### 4.5 Ladder construction **Δ**

| Target | Posted needed `P_need` (≈80–90% attainment) | Gate `ln(P_need) + 0.10` | Trim cap `gate + 0.35` (posted ≤) | Legs at mean ask 0.88 / 0.90 | Expected return on $5 at calibrated legs |
|---|---|---|---|---|---|
| 100x | 140 | 5.04 | 5.39 (≈ 220) | 39 / 48 | ≈ $3.40 (ratio 0.68) |
| 250x | 600 | 6.50 | 6.85 (≈ 950) | 51 / 62 | ≈ $3.10 (ratio 0.62) |
| 500x | 1,100 | 7.10 | 7.45 (≈ 1,720) | 56 / 67 | ≈ $2.40 (ratio 0.48) |
| 1000x | **quote-gated** | — | — | — | ≤ $0.65 if built by length |

- **L1 v2. Capacity gate.** `C = Σ −ln(ask)` over admissible, non-vetoed legs after caps. Build rung T only if `C ≥ gate_T`. Otherwise **skip it and report the shortfall in nats**. Never relax K2, U2–U3 or I1–I4 to pass the gate.
- **L2. Fill order** (unchanged): K1 by `p_leg`, then K3a by `p_leg`, then K2 anchors (≤ 6). Ties break on ticker, so jq and Python agree.
- **L3. Same-game additions** only to pass the gate on 250x and 500x, only at ask ≤ 0.92, only if V5 passes, and never two NBA game lines from one game (I5).
- **L4. Swap before add** (unchanged).
- **L5. No splitting into small rungs** (fills under 25x equal the product; CLA-311).
- **L6 (new). Trim cap.** After the gate passes, drop the lowest-`p_leg` non-anchor legs while `C` stays ≥ gate. A ticket that still has `C > gate + 0.35` is a construction error: do not submit.
- **L7 (new). 1000x is quote-gated.** Build a 1000x rung only after an **authorised** re-quote (create, read, delete, never accept; Blaine's call) prices the trimmed ticket at ≤ 10 ticks ($0.0010 per contract). Otherwise skip it and report "1000x skipped: maker ceiling (7 of 44 historical)".

### 4.6 Dabble 16-leg slips **Δ**

| ID | Rule | Status |
|---|---|---|
| D0 | Exactly 16 legs; Blaine places the slip; NHL slates wait for the ~2:30 PM PT goalie and injury reports. | STANDING |
| D1 **Δ** | Rank by **raw `pf`** (the NBA "less" haircut is retired, §3.7). Prefer legs with `pf` ≥ 0.80; 90+ legs hit 96.5% on 57. | CONSTRUCTION |
| D2 | ≤ 2 legs per game, ≤ 1 per player, ≤ 6 per team-sport-date block. | CONSTRUCTION |
| D3 | Core 6 sports only; NCAAB excluded by default, to match Kalshi. | STANDING / CONSTRUCTION |
| D4 | No leg with `pf` < 0.65 while an unused leg ≥ 0.65 is available. | CONSTRUCTION |
| D5 | Show `P16 = Π pf` and the count of legs ≥ 0.80 on the card. If P16 < 1%, say so. The historical mean is 1.73%. | CONSTRUCTION |
| D6 (new) | If fewer than 16 legs pass D2–D4, return no slip (never 15 or 17) and report which cap bound. | STANDING (16 legs) |

---

## 5. Worked examples

These use synthetic quotes and historical rates. They are illustrations, not pick lists. No Dec 27+ result was opened.

### 5.1 A 100x rung that passes

Pool after vetoes and caps: 12 K1 legs at mean 0.85 (12 × 0.1625 = 1.950); 9 K3a totals at 0.90 from 9 other games (0.948); 6 K2 anchors at 0.965 (0.214). C = 3.112, posted ≈ 22x, so the 100x gate (5.04) fails on independent legs alone.

L3 (allowed only at 250x+ in CLA-365) is **not** used at 100x. The builder needs 1.93 more nats from independent games. Suppose the slate has 20 further games with an admissible K1 or K3a leg at 0.90: adding 19 of them gives 3.112 + 19 × 0.1054 = 5.114 ≥ 5.04. Posted ≈ 166, under the trim cap (≈ 220). The ticket has 46 legs, about 4.6 expected misses, and P(win) ≈ 1/166 = 0.60% at calibrated legs. Fills at posted 140–300 had a median of 120x, so a winning $5 ticket pays about $600, and the expected return is about 5 × 120/166 ≈ $3.61 before any leg edge.

The prize from K3a, if its edge were real: 9 independent totals at a true 95.9% instead of 90% would raise P(win) by (0.959/0.90)^9 ≈ 1.77×. That has not been shown forward (z 2.6 in sample), which is why K3a is the first item in §8.

### 5.2 The same slate at 250x and 500x

The 250x gate is 6.50 and the 500x gate 7.10. With L3 same-game additions (16 totals at 0.90, ask ≤ 0.92, V5 pass, no second NBA game line per game): 5.114 + 16 × 0.1054 = 6.80. **250x passes** (6.80 ≥ 6.50, posted ≈ 900, under the trim cap of 950). 500x fails (6.80 < 7.10). Under CLA-365's gate (5.99) the builder would have stopped at posted ≈ 400, where only 14 of 23 historical tickets reached 250x.

Report line: "100x and 250x ready for re-quote; 500x skipped (capacity 6.80 < 7.10); 1000x skipped (no ≤ 10-tick quote)."

### 5.3 1000x

A 90-leg ticket posted at 6,000 fills near 833x (12 ticks) at best, and P(win) ≈ 1/6,000. That is $5 × 833/6,000 ≈ $0.69 back on average. L7 skips it unless an authorised quote on a trimmed ticket (posted ≈ 1,600–2,500) comes back at ≤ 10 ticks.

### 5.4 NHL tail choices on one game (illustrative quotes)

| Candidate | Ask | Decision |
|---|---|---|
| NO Over 9.5 (`-10`) | 0.93 | SHADOW: rung below `-11`; December rate 90.3% |
| NO Over 10.5 (`-11`) | 0.94 | SHADOW: `nhl_base` 0.948 − 0.01 = 0.938 < 0.94 |
| NO Over 10.5 (`-11`) | 0.93 | **K3a admit** (≤ 0.938; NHL cap 2 per ticket) |
| NO Over 11.5 (`-12`) | 0.97 | Reject V6 (booster > 0.955; adds about 3% payout) |
| Puck line NO | 0.90 | K3b SHADOW |
| NO Over 7.5 (`-8`) | 0.93 | **Reject V12**: base 0.751, ask 18¢ rich, so the quote is in play or stale |

### 5.5 Switch player (I4)

`*PROT` YES: Player X 10+ points at 97¢ is on 3 tickets (E3 cap). The tighter rung, X 15+ at 91¢, is rejected by I4 and again by K2 (under 96¢). The builder takes Player Y 8+ rebounds at 96¢ from another game. If no 96¢+ anchor remains, the ticket carries fewer than 6 anchors. The builder does not drop under 96¢.

### 5.6 Dabble 16

Pool of 30 legs ranked by raw `pf`. Take the top 16 subject to ≤ 2 per game, ≤ 1 per player and ≤ 6 per block. Suppose 7 legs are ≥ 0.80 and the geometric mean is 0.78: P16 ≈ 0.78^16 ≈ 1.9%. Card: "P16 1.9%; 7 legs ≥ 0.80; NBA less not haircut (retired, CLA-402)." On an NHL slate, rerun after the 2:30 PM PT report.

---

## 6. Pre-bet audit and post-mortem (additions to CLA-365 §6)

Pre-bet (immutable snapshot, every ticket):
1. Everything in CLA-365 §6: freeze each leg; assert U1–U4; recompute C; check E1–E4 against open tickets; re-quote and store every maker's quote; never `--skip-audit`.
2. **Δ** Store `k3_sub` (K3a or K3b), `base_rate`, `v12_gap`, `dist_from_close`, the table rate used, `gate`, `trim_cap` and the posted product. Assert `C ≤ gate + 0.35`.
3. **Δ** For 1000x, store the authorised quote in ticks. No quote means no 1000x ticket.

Post-mortem (per ticket and per wave):
- Fill ticks against posted. Refit the §4.5 attainment table monthly on all graded fills.
- K3a and K3b legs graded against `p_leg`, clustered by game.
- NHL monthly NO rates by rung, appended to the Q3 table.
- Ledger traps: `legs_all.jsonl` counts cash-outs as wins; join fills by mve id; Dec 27+ outcomes go only to the forward ledger.

---

## 7. Prototype and the CLA-365 defects

`CLA-402_scripts/cla402_rules.py` (unexecuted) implements §4: `p_leg`, `vetoes` (with V12), `klass` (K3a/K3b split, NHL base-rate cap), `build_rung` (gate, trim cap, L7 quote gate, deterministic ties), `fill_multiple` (tick grid) and `dabble16` (raw `pf`, D2/D4, exactly 16 or `None`).

Defects found in CLA-365 §7 by static review:

| # | Defect | Effect | Fix |
|---|---|---|---|
| 1 | `DIST` has no team-total keys, and `klass` never maps `team_yes`/team totals | Team-total legs (the 19/19 group) always fall to K4 | `teamtotal_no/yes` keys |
| 2 | NHL `total_yes` (Over 2.5) has no `DIST` entry | The 97% NHL floor is silently rejected | Explicit NHL `rung ≤ 3` branch |
| 3 | `trim_to` has only a lower bound | Over-long tickets can pass (§3.5 waste) | Trim cap L6, `TRIM_FAILED` status |
| 4 | Sort key `(-p_leg)` has no tie-break | jq/Python parity break (CLA-394 defect class) | Tie on ticker |
| 5 | `RATIO` constants 1.40/1.45/1.61/1.53 | 250x/500x tickets too short; 1000x unreachable by length | `P_NEED` 140/600/1,100; 1000x quote-gated |
| 6 | `a <= 0.955 and a < 0.97` | Redundant | Removed |

---

## 8. Shadow-output schema and promotion criteria

Shadow file (proposed): `research/claude_architect/reports/CLA-402_scripts/shadow/<slate>_legs.jsonl`, one row per candidate leg per build.

```json
{"schema":"cla402.v2","slate":"2026-12-28","build_ts":"...Z","ticker":"...","side":"no",
 "sport":"nhl","cls":"total_no","k3_sub":"K3a","is_prot":false,"game":"...","player":null,
 "bid":0.92,"ask":0.93,"mid":0.925,"w":0.01,"size":40,"start_utc":"...Z","start_src2":"espn",
 "rung":11,"close_line":6.0,"dist_from_close":null,"table_rate":0.948,"base_rate":0.948,"v12_gap":-0.018,
 "klass":"K3a","vetoes":[],"shadow_flags":[],"g1_gate":"ON",
 "decision":"ADMIT","ticket_ids":[],"rung_target":250,
 "outcome":null,"graded_ts":null}
```

Ticket rows add `capacity`, `gate`, `trim_cap`, `posted`, `quote_ticks`, `fill_ticks`, `fill_mult`, `reached_target`, `exp_misses`, every maker quote and `p_win_mid`.

Promotion criteria (all must hold; Blaine decides):
1. Grade only games after the freeze date of this card. The Dec 27+ holdout stays closed until the card is frozen in writing.
2. **K3a as a selector:** game-clustered forward gap vs mid with **t ≥ 3.0**, Brier no worse than mid on ≥ 60% of slates, ≥ 12 slates. Power: if the +5.9 pp effect is real, about 63 games are needed for t = 3 at the current SE per game. If it is half that size, about 250 games (about 36 slates at 7 qualifying games each).
3. **K3b re-admission:** forward gap ≥ 0 with t ≥ 2 on ≥ 100 legs, and no sign flip between halves.
4. **NHL base-rate cap:** compare admitted NHL tail NO legs with the shadow `-10` group. Promote only if admitted legs beat their mid at t ≥ 3.0, or if `-10` legs fail against theirs at t ≤ −3.0.
5. **L1/L7 constants:** refit monthly. A rung's `P_need` is valid when ≥ 20 graded tickets in the band reach target at ≥ 80%.
6. Every variant goes into the multiple-testing ledger. One holdout slate set is never opened during tuning.
7. Blaine sees the result and says yes before anything reaches a live ticket, a Dabble slip or live model code.

**Multiple-testing ledger for this run:** 163 cells (README breakdown). No variant was selected or promoted. Largest clustered |z|: ex-spread team tails +2.6; reuse 3–4 tickets −2.8 (confounded). Nothing reaches t ≥ 3.0.

---

## 9. Still open

| Gap | Needs |
|---|---|
| Is the K3a edge (+5.9 pp) real out of sample? | Forward shadow log from the next slate (§8.2) |
| Does the maker keep its price on a trimmed ticket, and what does a trimmed 1000x quote cost in ticks? | Authorised quote probe (create, read, delete, never accept): Blaine's call |
| Same-game surcharge from a second game; NHL same-game credit; `-1MISS` multiplier | Same probe (carried from CLA-365 §9) |
| NBA team-total distance table | Build from `CLA-085_scripts/nba_feat.jsonl` as-of team totals (not done here) |
| NHL scoring trend into January | Append monthly rates to Q3 |
| K1 calibration | Shadow-log every K1 leg from the first build |

---

## Appendix. Reproduction

Programs Q1–Q11 and golden values: `CLA-402_scripts/README.md`. The first check is that Q1's "All" row reproduces CLA-365's golden value exactly (144 legs, 50 games, 93.1% vs 89.5%, +3.6, SE 2.5). It does.
