# CLA-723: Leg-selection rules, follow-through on CLA-687 (walk-forward validation of CLA-655: live and sharp-market integration, B: pricing, devigging and execution), pass 2

**Worker 6, 2026-12-28 (08:16–08:50 PT). Research, spec and prototype only.**

- No bets were placed. No RFQs were created or accepted. No production code was edited. No daemon was touched. Nothing was committed or pushed.
- No SQLite database or `-wal`/`-shm` file was opened.
- Every number comes from inline `jq` passes over sibling extract files dated Dec 26 or earlier: `CLA-687_scripts/lp687.jsonl`, plus `CLA-715_scripts/placed_asof.jsonl` and `tickets715.json`. The Dec 27+ holdout stays sealed.
- `python3` needed approval in this runner, so the prototype `CLA-723_scripts/cla723_leg_rules.py` is **unexecuted**. The rule logic was executed as inline jq (`CLA-723_scripts/programs/`).

**What this pass builds on.** CLA-687 settled the pricing side, and this report does not repeat it:
- The tight Kalshi mid is the calibrated leg probability.
- No path, move or tail-model blend beats the mid.
- The NO Over tail-total mid has the best Brier score (0.08742).
- S655-3 is retired.
- A two-piece normal is needed only if in-play re-pricing is ever built.

**What this pass adds.** It turns those findings into leg-selection rules and runs **nine new tests, N2–N10 (136 looks)**, that CLA-687 did not run:
- switch-player vs tighter-rung calibration and cost;
- Dabble 16 per-game caps;
- a replay of the proposed rule flags on placed tickets;
- ladder feasibility and multiplier efficiency at the mid;
- spread tax by quote width;
- split-half admission calibration;
- same-team pair dependence;
- the re-screen rule.

---

## 0. Verdict

| # | Question | New test and data | Result | Rule consequence |
|---|---|---|---|---|
| 1 | Which probability do we admit legs on? | **N7:** split-half calibration of the eligible NBA+NHL leg set, 5,442 legs, 227 games, 19 dates | Floor 0.85: hit 91.0 vs mid 90.6 (+0.4, SE 0.4). H1 −0.2, H2 +1.0. Brier: mid 0.08097, ask 0.08100, cal_p 0.08093, all tied. Floor 0.90: 93.4 vs 93.0 (+0.4, SE 0.5). | **Admit on the tight mid against Blaine's floor.** Do not admit on cal_p or the ask; they add nothing. |
| 2 | When the safer rung is capped, take a tighter rung or switch player? | **N2:** rung rank within (date, player-stat, side). 2,627 NO stems and 654 YES stems whose safest rung is ≥ 90c. | Tighter rungs are calibrated at the same mid (NO 90–95: +2.1, SE 2.9). The real cost is the drop in probability: the next rung averages **79c (NO) and 75.6c (YES)**, against 94c and 93c for the safest rung. Only 1 of 654 YES second rungs is ≥ 90c. Switching is always possible: each (date, sport, side) cell has **82 other players** on average with a safest rung ≥ 90c (minimum 9). | **Switch player, never move to a tighter rung.** This is a hard veto (`V_TIGHTER_RUNG`). |
| 3 | Do per-game caps raise Dabble 16 accuracy? | **N3:** daily top-16 replay (one leg per player, NBA+NHL, mid 0.85–0.97), with caps of ∞/3/2/1 | Mean hits: 15.11 / 15.20 / 15.00 / 15.40, against 15.36–15.39 expected. Slates that could be completed: 19 / 15 / 13 / 5. Dispersion index 0.83–1.2, so misses are close to independent. | **Caps protect exposure, not accuracy.** Keep the cap at ≤ 3 per game. A cap of 1 or 2 makes most slates impossible to fill. |
| 4 | Which placed-ticket legs carried the excess misses? | **N4:** rule flags on 7,233 placed ticket-legs (195 tickets, Dec 1–23), de-duplicated to unique legs | Excess misses vs the ask: unprotected YES props **50.5**, `*PROT` YES under 96c **46.4**, NCAAB **33.7** (the flags overlap). Together the blocked legs carry **106.1 of 130.7 (81%)**. Rule-clean legs: unique +0.1 pp (z 0.12). Player NO ceilings: +0.1 (z 0.11). Game share > 3: −1.0 (z −1.37). | Keep the three hard blocks. Player NO ceilings are calibrated at the safest rung, so the trap is the tighter rung (row 2), not the class. |
| 5 | How should legs be ranked to reach 100x–1000x? | **N5:** greedy ladder replay on the eligible tracker universe, 19 dates | Ranking by kappa (κ) at floor 0.85 and cap 3: 100x needs **33.5 legs, R = Π(mid/ask) = 0.82**. Ranking by mid: **71 legs, R 0.50**. Floor 0.90: 58 legs, R 0.70. These are the safest-rung-first numbers (`n5c`). With the per-game cap of 3, 250x is reachable on 8/19 dates, 500x on 5 and 1000x on 4. | **Rank by κ** (CLA-382 replicated: about 1.66× P(win)). At a fixed multiplier, a lower floor gives a *higher* ticket P(win). |
| 6 | Does quote width matter? | **N6:** width bands 1c–5c | The mid is calibrated at every width. Tax per leg: 1c **0.0055 log**, 2c 0.011, 3c 0.0165, 5c 0.0275. | Correction to CLA-687 §7: the tax is negligible *per leg*, but over a 33–58-leg ticket it is **0.19–0.35 log**. Prefer narrow books; κ already does this. |
| 7 | Same-game and same-team dependence? | **N8:** all pairs of 90c+ legs in the same game | Same team, same side: 25 joint misses vs 12.8 expected. Excess +12.2 (SE 6.8, z 1.8). H1 +11.1, H2 +1.1, so it does not replicate. Opposite-team and mixed-side pairs: at or below expectation. | No new cap. Keep CLA-385's limit of one NHL NO points leg per team. Positive dependence raises the all-hit chance of one ticket and only costs across tickets. |
| 8 | Re-screen rule (G4) | **N10:** first tight mid vs last tight mid | Legs screened at 90c+ that then fell ≥ 2c: hit 89.9 vs first mid 92.9 (−3.0, SE 2.0) and vs last mid 89.6 (+0.3). Legs that rose ≥ 2c: +2.4 vs first, −0.3 vs last. | **Re-screen at the current mid and re-apply the floor.** No move offset (matches CLA-687 T1 and CLA-113). |
| 9 | Stability lead ("flat path +1.5") | **N10b:** split-half check | Every path type is below the mid in H1 and above it in H2 (flat −1.0 / +1.1). | **Rejected.** It is a period effect. |

**Bottom line.** Nothing in this pass changes the leg probability. The tight mid stays p_leg in every eligible class and band. The gains are all in **which legs go together**:
1. Never move to a tighter rung; switch player (N2).
2. Rank by κ inside Blaine's floor: at 100x that gives R 0.82 instead of 0.50 (N5).
3. Keep the three hard blocks: unprotected YES props, `*PROT` YES under 96c, and NCAAB. Together with the 98c veto they hold 81% of the excess misses on placed ticket-legs. The clean remainder hits at its ask on unique legs, so what is left is copy concentration, not mis-pricing (N4; CLA-715 found about 91% with in-play legs included).
4. Caps exist for exposure, not accuracy (N3, N8).

Across 136 looks, 0 promotions.

---

## 1. Scope, data and leakage control

- **Sports.**
  - NBA and NHL carry the leg-level tests.
  - NCAAB appears only in the placed-ticket replay, where it is the excluded class.
  - NFL, NCAAF and MLB have no tracker quotes in the window. They inherit the rules by citation:
    - CLA-386 for NFL and MLB tail distances;
    - CLA-321 for the NFL rushing floor as a script leg;
    - CLA-691 for the NFL YES total floor skew.
  - Soccer, tennis and UFC appear in no input.
- **Inputs** (read-only, all ≤ Dec 26):

| Extract | Rows | Window | Used in |
|---|---|---|---|
| `CLA-687_scripts/lp687.jsonl` | 30,584 legs (tight pregame quotes; first, previous and last mid in half-cents; last ask and bid; cal_p) | Dec 3–26 | N2, N3, N5–N10 |
| `CLA-715_scripts/placed_asof.jsonl` | 7,358 placed ticket-legs (7,233 with an ask), 195 tickets | Dec 1–23 | N4 |
| `CLA-715_scripts/tickets715.json` | 131 tickets whose legs are complete | Dec 1–23 | N4b, §2 context |

- **Eligible universe for live-style rules (N5, N7, N8, N10):**
  - NBA or NHL player legs;
  - tight book (bid > 0, width ≤ 5c);
  - ask < 0.98;
  - YES legs only if ask ≥ 0.96 (the `*PROT` 96c proxy; the tracker quotes standard twins, and CLA-303 showed the `*PROT` mid equals the standard mid);
  - NO ceilings at the safest quoted rung of that player-stat.
- **Timing.**
  - Every price is a pregame quote stamped before tip.
  - The rules use only the quote available at the decision time (the last tight quote).
  - The first quote serves as the "screen" price in N10.
  - No rule has fitted parameters. The walk-forward evidence is chronological split-half replication (H1 = Dec 3–14, H2 = Dec 15–26) plus the CLA-687 walk-forward fits (T1, T2), which these rules inherit.
- **Standard errors.**
  - Clustered by game for leg cells.
  - Clustered by team-game for pair cells.
  - Binomial for slate counts.
- **De-duplication.** In N4, ticket-leg rows are copied up to 13 times across tickets (CLA-715). Leg-level z-scores use unique legs; excess misses use ticket-leg rows, which is the money-weighted view.

---

## 2. Context: what real tickets look like

The 131 tickets with complete legs placed Dec 1–23 (`tickets715.json`):
- **Legs per ticket:** median **34** (P25 20, P75 47).
- **Ask multiplier Π(1/ask):** median **164x** (P25 67x, P75 643x).
- **Wins:** 1, against **5.16** expected at the ask.

Splitting the tickets by the three hard blocks plus the 98c veto (N4b):

| Tickets | n | Dates | Legs | Wins | Expected wins at ask | Misses per ticket, expected / actual |
|---|---|---|---|---|---|---|
| Rule-clean | 9 | 2 | 34.8 | 0 | 0.17 | 4.75 / 4.33 |
| Any blocked leg | 122 | 14 | 35.7 | 1 | 4.99 | 4.62 / **5.20** |

Blocked tickets ran **+0.58 misses per ticket** over their asks, which matches CLA-295's +0.60. Only 9 tickets were fully clean, so the clean row is not evidence of anything except feasibility. Its message is that clean tickets are buildable.

---

## 3. New measurements

### N7. Admission: tight mid vs ask vs cal_p, split-half

Eligible legs, last tight quote, one leg per (date, player-stat, side) at the safest rung:

| Floor, side | Subset | n | Games | Hit | Mid | Ask | cal_p | Hit − mid (SE) | Brier mid / ask / cal |
|---|---|---|---|---|---|---|---|---|---|
| 0.85, all | All | 5,442 | 227 | 91.0 | 90.6 | 91.5 | 91.2 | +0.4 (0.4) | 0.08097 / 0.08100 / 0.08093 |
| | H1 | 2,628 | 127 | 90.3 | 90.5 | 91.3 | 91.1 | −0.2 (0.6) | 0.08721 / 0.08730 / 0.08717 |
| | H2 | 2,814 | 100 | 91.7 | 90.7 | 91.6 | 91.3 | +1.0 (0.5) | 0.07515 / 0.07512 / 0.07510 |
| | NBA | 4,347 | 117 | 91.2 | 90.8 | 91.7 | 91.3 | +0.4 (0.4) | 0.07934 / 0.07935 / 0.07924 |
| | NHL | 1,095 | 110 | 90.2 | 89.9 | 90.7 | 91.1 | +0.4 (1.1) | 0.08746 / 0.08757 / 0.08762 |
| 0.90, all | All | 3,102 | 225 | 93.4 | 93.0 | 93.9 | 93.5 | +0.4 (0.5) | 0.06185 / 0.06184 / 0.06176 |
| | H1 / H2 | 1,460 / 1,642 | | 92.2 / 94.4 | 92.9 / 93.0 | | | −0.7 (0.7) / +1.4 (0.7) | |
| 0.85, YES (`*PROT` proxy, ask ≥ 96c) | All | 84 | 62 | 95.2 | 95.5 | 96.5 | 96.0 | −0.3 (2.3) | 0.04526 / 0.04527 / 0.04534 |
| | H1 / H2 | 39 / 45 | | 100 / 91.1 | 95.6 / 95.5 | | | +4.4 / −4.3 (4.2) | |

Readings:
- **The mid is calibrated in both halves at both floors.** The halves move in opposite directions by about 1 pp. That pattern is a period level shift that every arm shares, and N10b shows it again.
- **cal_p ties the mid.** Its Brier is 0.00004 lower at floor 0.85, and it is worse on NHL. This is the fourth replication of "model ≈ mid" (CLA-682, CLA-687 T3, CLA-375).
- **Admitting on the ask would wrongly claim about 0.9 pp** of probability. That is enough to push a leg across Blaine's 0.85 or 0.90 floor. The floor must be checked against the mid.
- **The YES rows are thin.** There are only 84 YES legs at 96c+ in 18 dates, about 4.7 per date. The `*PROT` 96c floor rests on CLA-276, CLA-296 and CLA-359, not on this cell.

### N2. Tighter rung vs switching player

NBA+NHL player legs, grouped by (date, player-stat stem, side) and ranked by mid (rank 1 = safest rung quoted):

| Side | Mid band | Rung | n | Games | Hit | Mid | Hit − mid (SE) |
|---|---|---|---|---|---|---|---|
| NO | 85–90 | safest | 2,204 | 227 | 87.8 | 87.5 | +0.3 (0.7) |
| NO | 85–90 | tighter | 347 | 108 | 88.8 | 86.9 | +1.9 (1.8) |
| NO | 90–95 | safest | 2,383 | 225 | 92.5 | 92.2 | +0.3 (0.6) |
| NO | 90–95 | tighter | 74 | 53 | 93.2 | 91.1 | +2.1 (2.9) |
| NO | 95–98.5 | safest | 894 | 143 | 96.1 | 96.1 | 0.0 (0.6) |
| YES | 85–90 | safest | 1,100 | 118 | 89.2 | 87.4 | +1.7 (1.0) |
| YES | 90–95 | safest | 801 | 117 | 92.0 | 92.0 | 0.0 (1.0) |
| YES | 95–98.5 | safest | 105 | 74 | 95.2 | 96.1 | −0.9 (2.0) |
| YES | any | tighter | 8 | 7 | | | (too few) |

What a tighter rung costs (stems whose safest rung is ≥ 90c and which have ≥ 2 rungs quoted):

| Side | Stems | Mean safest-rung mid | Mean next-rung mid | Next rung still ≥ 90c |
|---|---|---|---|---|
| NO ceilings | 2,627 | 94c | **79c** | 75 (2.9%) |
| YES floors | 654 | 93c | **75.6c** | 1 (0.2%) |

How available a switch is: across the 51 (date, sport, side) cells, other players' safest rungs at ≥ 90c number 82 per cell on average, with a minimum of 9.

Readings:
- **Tighter rungs are not mis-priced; they are lower-probability.**
  - Dropping one rung costs about 15–17 pp of hit probability on average.
  - In 97–99.8% of cases the tighter rung falls below a 90% floor.
- **They also stack on a player who is already exposed.** Same-entity double misses run 3.8× (CLA-362), and a stacked ticket risks the same player twice.
- **A switch at the same price band is almost always available** (82 candidates per cell on average).
- **Rule:** a player-stat may supply only its safest admitted rung to a ticket. If that rung is at its exposure cap, the builder moves to the next player in κ order. This standing order is now a hard veto with data behind it.
- **On placed tickets, no ticket ever carried two rungs of the same player-stat-side** (N4, `f_stack` = 0). The placer already respects the rule, and the veto makes it explicit for the RFQ path.

### N3. Dabble 16: per-game caps

Per date: NBA+NHL legs with a mid of 0.85–0.97, one leg per player (the player's highest mid), ranked by mid, then the cap applied. The first row reproduces CLA-687 T6 exactly (15.11 hits, 6/19 all-16).

| Mid band | Per-game cap | Slates complete | Mean hits | Expected | All 16 hit | Expected all-16 (Σ Π mid) | ≥ 15 hit | Dispersion | Games per slip |
|---|---|---|---|---|---|---|---|---|---|
| 0.85–0.97 | none | 19 / 19 | 15.11 | 15.36 | 6 | 10.1 | 15 | 0.87 | 6.2 |
| | **3** | 15 | 15.20 | 15.39 | 5 | 8.1 | 13 | 0.83 | 8.2 |
| | 2 | 13 | 15.00 | 15.37 | 4 | 6.9 | 9 | 1.20 | 9.8 |
| | 1 | 5 | 15.40 | 15.38 | 4 | 2.7 | 4 | 2.17 | 16 |
| 0.90–0.97 | none / 2 / 1 | 18 / 12 / 5 | 15.17 / 15.08 / 15.40 | 15.41 / 15.39 / 15.38 | 6 / 4 / 4 | 9.9 / 6.5 / 2.7 | | 0.96 / 1.16 / 2.17 | |
| 0.85–0.97, YES only | none / 2 | 17 / 7 | 15.18 / 15.29 | 15.03 / 15.20 | 7 / 3 | 6.4 / 3.1 | | 0.85 / 0.65 | |
| 0.85–0.985 | none / 2 | 19 / 13 | 15.05 / 15.08 | 15.43 / 15.43 | 5 / 4 | 10.9 / 7.4 | | 1.03 / 1.47 | |

Readings:
- **No cap changes mean hits** beyond noise (±0.25 hits; the binomial SE per arm is about 0.2).
- **The dispersion index is about 1 without a cap.** The miss count of an uncapped slip is about as variable as independent legs would make it, so same-game legs do not cluster misses at these prices.
- **Caps cost feasibility.** Cap 2 completes 13 of 19 slates; cap 1 completes 5. Dabble must be exactly 16 legs and is never padded, so a hard cap of 1 or 2 per game would cancel most NBA+NHL slips.
- **Cap 3 keeps 15 of 19 slates** and spreads a slip over about 8 games. It is the exposure cap used below.
- **Widening the band to 98.5c adds nothing** (15.05 hits, 5 all-16). It is consistent with the 96c Dabble top-cap shadow rule (CLA-390).
- **The uncapped all-16 count (6 vs 10.1 expected) is a 1.9-SD shortfall** on 19 slates. It is the same slates as T6, and mean hits are only −0.25. It is logged, not acted on; a forward check is in §8.
- **Caveat:** these are Kalshi proxies for Dabble picks. Dabble lines and payouts differ.

### N4. Rule flags on placed legs, Dec 1–23

There are 7,233 placed ticket-legs with an ask, and 130.7 excess misses in total (Σ(ask − y)). "Unique" de-duplicates legs across tickets. The game key is the ticker event code.

| Flag | Ticket-legs | Tickets | Excess misses | Unique legs | Games | Dates | Hit | Ask | Hit − ask | z |
|---|---|---|---|---|---|---|---|---|---|---|
| NCAAB leg | 1,173 | 102 | **33.7** | 634 | 184 | 10 | 82.3 | 85.3 | −3.0 | −1.51 |
| `*PROT` YES, ask < 96c | 888 | 47 | **46.4** | 392 | 24 | 3 | 82.7 | 87.6 | −4.9 | −1.92 |
| `*PROT` YES, ask ≥ 96c | 91 | 12 | −2.1 | 39 | 17 | 2 | 100 | 97.4 | +2.6 | |
| YES prop without `*PROT` | 1,424 | 140 | **50.5** | 1,031 | 237 | 13 | 82.8 | 83.7 | −0.9 | −0.61 |
| Player NO ceiling (all rungs) | 4,068 | 154 | 23.4 | 2,185 | 279 | 13 | 87.5 | 87.4 | +0.1 | 0.11 |
| Game line YES | 363 | 18 | 12.4 | 236 | 18 | 2 | 86.4 | 90.3 | −3.8 | −1.63 |
| Game line NO (tail/spread NO) | 656 | 20 | 8.8 | 477 | 22 | 2 | 89.3 | 90.1 | −0.8 | −0.61 |
| Game share > 3 on the ticket | 4,744 | 133 | 98.8 | 2,840 | 113 | 13 | 87.9 | 88.8 | −1.0 | −1.37 |
| Ask ≥ 98c | 129 | 9 | −2.0 | 92 | 18 | 2 | 100 | 98.5 | +1.5 | |
| **Rule-clean** (none of NCAAB, `*PROT` < 96, unprotected YES, 98c+) | 4,134 | 168 | 24.6 | 2,394 | 142 | 13 | 87.8 | 87.7 | **+0.1** | 0.12 |
| … clean and game share > 3 | 3,224 | 129 | 36.6 | 1,887 | 113 | 13 | 88.7 | 88.9 | −0.2 | −0.30 |
| … clean and game share ≤ 3 | 910 | 114 | −12.0 | 644 | 119 | 13 | 85.2 | 83.9 | +1.4 | 0.88 |

Readings:
- **The blocked legs carry 106.1 of the 130.7 excess misses (81%).** That is the total of 130.7 minus the 24.6 on clean legs. The per-flag sums (33.7 + 46.4 + 50.5) overlap: NCAAB YES props are also unprotected.
  - Rule-clean unique legs hit at their ask (+0.1 pp). Their 24.6 ticket-leg excess sits in heavily shared games (next bullet).
  - This is the same conclusion as CLA-715 (about 91%), reached on a different cut: no in-play flag, and the game key comes from the ticker.
- **Player NO ceilings are calibrated at the ask** (+0.1 on 2,185 unique legs). The standing order "no player NO ceiling traps" is therefore read as two vetoes:
  - no tighter ceiling rung (N2);
  - no ceiling class that has failed walk-forward (NFL late-season, CLA-105; NBA rebound/assist ladders, CLA-109).
  It is not read as a ban on the whole class.
- **Game share > 3 looks like a cost at ticket-leg level**: clean legs with game share > 3 ran +36.6 excess misses vs −12.0 with share ≤ 3. At unique-leg level the gap is 1.6 pp (z under 1). The cost comes from copying the same game across many tickets: one miss in a heavily shared game sinks many tickets at once. That is an exposure effect, so the response is a wave-level exposure cap, not an accuracy veto.
- **The game-line YES cell (−3.8, 2 dates, 18 games) is too thin** to act on. Game-line YES anchors stay admitted on the mid.

### N5. Ladder feasibility and multiplier efficiency at the mid

Greedy builder per date over the eligible universe:
- one leg per player;
- per-game cap as shown;
- legs added in rank order until Π(1/ask) reaches the rung.

R = Π mid × Π(1/ask) = Π(mid/ask) is the share of the ask-implied multiplier backed by real probability, so **P(win) = R / M**.

| Floor | Game cap | Rank | Max width | Pool per date | 100x: dates / legs / P(win) / R | 250x: dates / legs / R | 500x: dates / legs / R | 1000x: dates / legs / R |
|---|---|---|---|---|---|---|---|---|
| 0.85 | 3 | **κ** | 5c | 137 | 11 / **33.1** / 0.79% / **0.83** | 8 / 40.0 / 0.79 | 5 / 45.2 / 0.77 | 4 / 51.5 / 0.74 |
| 0.85 | 3 | mid | 5c | 137 | 1 / 70 / 0.47% / 0.50 | 0 | 0 | 0 |
| 0.85 | 3 | κ | 1c | 89 | 11 / 33.1 / 0.79% / 0.83 | 7 / 39.7 / 0.80 | 4 / 45.0 / 0.77 | 2 / 49.5 / 0.75 |
| 0.85 | none | κ | 5c | 137 | 17 / 33.7 / 0.78% / 0.82 | 17 / 41.8 / 0.78 | 16 / 47.3 / 0.76 | 16 / 53.5 / 0.73 |
| 0.85 | 2 | κ | 5c | 137 | 4 / 33.0 / 0.79% / 0.83 | 1 / 40 / 0.79 | 1 / 46 / 0.74 | 0 |
| 0.90 | 3 | κ | 5c | 98 | 2 / 54.5 / 0.67% / 0.68 | 1 / 65 / 0.61 | 0 | 0 |
| 0.90 | none | κ | 5c | 98 | 12 / 57.8 / 0.68% / 0.70 | 10 / 71.0 / 0.65 | 9 / 79.9 / 0.61 | 8 / 88.9 / 0.58 |
| 0.90 | none | mid | 5c | 98 | 12 / 77.9 / 0.48% / 0.50 | 10 / 91.5 / 0.44 | 9 / 101.2 / 0.41 | 8 / 110.5 / 0.38 |
| 0.90 | none | κ | 1c | 55 | 8 / 56.1 / 0.72% / 0.74 | 6 / 70.2 / 0.68 | 2 / 74 / 0.67 | 2 / 86 / 0.63 |

**Fork defect D1 (corrected).** The table above picked each player's leg by the highest κ across all of that player's rungs. κ favours lower prices, so it could pick a tighter rung while the safer one was admitted, which breaks V_TIGHTER_RUNG. The re-run takes the safest rung per player-stat first, then the best κ per player (`n5c_ladder_safest_rung.json`):

| Arm | 100x legs / R | 250x dates / R | 1000x dates / R |
|---|---|---|---|
| 0.85, cap 3, κ | 33.5 / 0.82 | 8 / 0.79 | 4 / 0.74 |
| 0.85, cap 3, mid order | 71 / 0.50 | 0 | 0 |
| 0.85, no cap, κ | 34.5 / 0.82 | 17 / 0.78 | 16 / 0.72 |
| 0.90, cap 3, κ | 54.5 / 0.68 | 1 / 0.61 | 0 |
| 0.90, no cap, κ | 58.2 / 0.70 | 10 / 0.65 | 8 / 0.57 |
| 0.90, no cap, mid order | 78.4 / 0.50 | 10 / 0.44 | 8 / 0.38 |

The conclusions are unchanged. Use the `n5c` numbers.

Realized: under the corrected build, no ticket hit all its legs, against at most 0.13 expected wins per arm; the outcome adds no information. In the uncorrected table, the one cap-2 "win" at 100x came from a tighter-rung pick, so it is void.

Readings:
- **Rank by κ = ln(ask)/ln(mid).** At equal multipliers it gives R 0.82 vs 0.50 at floor 0.85 and 0.70 vs 0.50 at floor 0.90. That is 1.4–1.6× the ticket P(win) for the same rung, which replicates CLA-382's 1.8×.
  - κ penalises the half-cent tax most on high-priced legs. At 1c width: κ(0.855) = 0.963, κ(0.955) = 0.887, κ(0.965) = 0.855.
- **A lower floor wins at a fixed multiplier.** Floor 0.85 reaches 100x in about 33.5 legs with R 0.82. Floor 0.90 needs 58 legs and gets R 0.70.
  - Every leg is calibrated (N7), so the only difference is how much spread tax the ticket pays.
  - Blaine's floor binds. Within it, κ order is optimal, and *raising* the floor lowers ticket P(win) at the same rung. Say so when he asks for a 90% floor at 500x or above.
- **A width cap of 1c is not needed.** κ already picks narrow books (the R values are the same at 100x), and a hard 1c cap shrinks the pool by 35–45%.
- **Props alone cannot fill the higher rungs at cap 3.** At floor 0.85 they reach 250x on 8 of 19 dates and 1000x on 4. At floor 0.90 they reach 250x on 1 date and never 500x.
  - Real tickets reach 164x at a median of 34 legs by adding game-line YES anchors and tail-total boosters, which the tracker does not quote for NBA or NHL.
  - The 250x–1000x rungs therefore need either Blaine's sign-off on more legs or vetted boosters (CLA-357: misses ≈ ln M; CLA-402: P_need 140/600/1100).
- **Correction to CLA-687 §7.** CLA-687 called the ask − mid tax (about 0.01 log per leg) negligible next to the 0.40-log RFQ markup. On the real ticket sizes it is not: 33–58 legs × 0.0055–0.011 log comes to **0.19–0.35 log**, comparable to the markup.
  - This holds if the payout tracks Π(1/ask), which is how the placer does its ladder arithmetic.
  - If an RFQ maker prices off its own fair value instead, the tax is not paid. κ ranking is still never worse.

### N6. Spread tax by quote width

Eligible-style NBA+NHL legs, mid ≥ 0.85, ask < 0.98:

| Width | n | Games | Hit | Mid | Ask | Tax per leg (log) |
|---|---|---|---|---|---|---|
| 1c | 3,855 | 219 | 90.5 | 90.1 | 90.6 | 0.0055 |
| 2c | 2,402 | 217 | 91.1 | 90.3 | 91.3 | 0.0110 |
| 3c | 891 | 175 | 91.6 | 90.4 | 91.9 | 0.0165 |
| 4c | 301 | 96 | 89.4 | 90.1 | 92.1 | 0.0220 |
| 5c | 123 | 52 | 89.4 | 89.9 | 92.4 | 0.0275 |

The mid is calibrated at every width (CLA-384 agrees). At 4–5c the ask overstates the hit rate by 2.7–3.0 pp. A leg admitted on its ask at those widths would be the most mis-admitted leg on a ticket. Width affects price, not accuracy, so it enters through κ and the 5c veto.

### N8. Pair dependence among 90c+ legs (independence requirement)

Pairs of eligible legs at 90c+ on the same date. Different-game pairs are a sample of 1 in 7 by game id, used as a control.

| Relation | Sides | Pairs | Joint misses | Expected | Ratio |
|---|---|---|---|---|---|
| Different game | same | 16,273 | 49 | 67.1 | 0.73 |
| Different game | mixed | 6,658 | 10 | 27.6 | 0.36 |
| Opposite team | same | 3,491 | 11 | 13.8 | 0.80 |
| Opposite team | mixed | 1,444 | 3 | 5.5 | 0.54 |
| **Same team** | **same** | 3,187 | **25** | 12.8 | **1.96** |
| Same team | mixed | 1,233 | 2 | 4.7 | 0.43 |

Same team, same side, clustered by team-game:

| Subset | Pairs | Clusters | Joint | Expected | Excess (SE) |
|---|---|---|---|---|---|
| All | 3,187 | 385 | 25 | 12.8 | +12.2 (6.8), z 1.8 |
| NBA | 2,504 | 234 | 13 | 8.7 | +4.3 (4.3) |
| NHL | 683 | 151 | 12 | 4.1 | +7.9 (5.3) |
| H1 / H2 | 1,616 / 1,571 | 200 / 185 | 18 / 7 | 6.9 / 5.9 | +11.1 (5.8) / **+1.1 (3.6)** |

Readings:
- **Only same-team same-side pairs show any co-miss excess**, and it does not replicate in H2.
  - NHL is the strongest cell: 12 vs 4.1 joint misses (CLA-385 found 2.3×).
  - Different-game and mixed-side ratios sit below 1. Those cells hit slightly above their mids, so their joint misses run below the product of the mids.
- **For a single all-or-nothing ticket, positive dependence raises P(all hit)** at fixed marginals (CLA-401: "stacks 350 vs 351.6 all-hit"). The cost appears only across tickets that share legs.
- **Independence rule:** keep the existing caps (≤ 3 per game; NHL NO points ≤ 1 per team, from CLA-385). Add no new same-team veto. Boosters must come from games that are independent of the ticket's other legs. Cross-game dependence is about zero (CLA-087), so "different game from any other leg on the ticket" is enough.

### N10. Re-screen at the current mid (G4), and the stability non-lead

Eligible legs with at least 2 tight quotes. "First" is the first tight quote (the screen) and "last" is the decision quote.

| Cell | n | Games | Hit | First mid | Last mid | Hit − first (SE) | Hit − last (SE) | Brier first / last |
|---|---|---|---|---|---|---|---|---|
| Screened ≥ 90, all | 2,752 | 217 | 93.5 | 92.9 | 92.7 | +0.6 (0.5) | +0.8 (0.5) | 0.06107 / 0.06103 |
| Screened ≥ 90, fell ≥ 2c | 238 | 105 | 89.9 | 92.9 | 89.6 | **−3.0 (2.0)** | +0.3 (2.0) | 0.09176 / 0.09051 |
| Screened ≥ 90, fell below 90 | 272 | 130 | 91.5 | 90.8 | 88.3 | +0.7 (1.7) | +3.2 (1.7) | 0.07829 / 0.07805 |
| Screened < 90, rose to ≥ 90 | 272 | 122 | 91.2 | 88.6 | 90.8 | +2.6 (1.6) | +0.4 (1.6) | 0.08082 / 0.08019 |
| Screened ≥ 85, fell ≥ 2c | 484 | 144 | 86.6 | 90.1 | 86.7 | **−3.5 (1.8)** | −0.2 (1.8) | 0.11647 / 0.11515 |
| Screened ≥ 85, rose ≥ 2c | 420 | 118 | 91.2 | 88.8 | 91.4 | +2.4 (1.3) | −0.3 (1.3) | 0.08076 / 0.08047 |

N10b, split-half by path type (90c+):

| Path type | H1 hit − mid (n) | H2 hit − mid (n) |
|---|---|---|
| Flat (range ≤ 0.5c) | −1.0 (203) | +1.1 (307) |
| Moved and returned | +0.5 (523) | +3.4 (371) |
| Net move | −1.1 (658) | +0.6 (690) |
| Single quote | −3.4 (86) | +1.2 (286) |

Readings:
- **The latest mid is right and the stale screen is wrong by about the size of the move.** The last mid has the lower Brier in every moved cell. This is one-for-one pass-through again (CLA-113, CLA-645).
- **Rule:** re-quote every leg at submission. If the mid moved by ≥ 4 half-cents (2c) since the screen, re-apply the floor and κ on the current mid. Apply no offset in either direction.
- The "fell below 90" cell (+3.2 vs last) and the risers (+2.4 vs first) are mirror images of the same pass-through. Neither is a "buy the dip" signal: CLA-687 T1's walk-forward found no gain from move weights.
- **N10b rejects the apparent "stable path +1.5 pp" lead.** All four path types are below the mid in H1 and above it in H2. It is a slate-period effect, the same one seen in N7.

---

## 4. Leg-selection rules v723 (explicit)

All thresholds are in integer half-cents (`hc(p) = round(200·p)`). The mid is `(bid + ask)/2` on a tight book. **p_leg = tight mid.** The first failing veto decides. Every check is recorded, and a check with no data is NOT_EVALUATED. NOT_EVALUATED never counts as PASS.

### 4.1 Leg admission (every format)

| Code | Condition | Action | Evidence |
|---|---|---|---|
| V_SCOPE | Sport not in NBA, NFL, NHL, NCAAB, NCAAF, MLB | Veto | Standing order |
| V_NCAAB | NCAAB leg (label or `KXNCAAMB`/`KXNCAAB` series prefix) on a live ticket or Dabble slip | Veto (research only) | N4 −3.0 pp, 33.7 excess misses; CLA-715 |
| V_NO_QUOTE / V_CROSSED | ask ≤ 0 or ≥ 1, bid ≤ 0, or bid ≥ ask | Veto | CLA-687 v2 defects 4–5 |
| V_WIDE | `hc(ask) − hc(bid) > 10` (wider than 5c) | Veto | N6; CLA-363 |
| HOLD_REQUOTE | Quote stamp missing, in the future, or > 15 min old at submission | Re-GET once after 5 min, then drop | CLA-687 G2 |
| V_INPLAY / HOLD_PHASE | Event verified started, or `phase == "live"`, `is_live` or `live`; no verified start | Veto / hold | CLA-655 P4 −10.4 pp; CLA-715 −5.1 pp; CLA-649 start-time trap |
| V_BELOW_FLOOR | `hc(mid) < hc(floor)`, where floor is Blaine's requested probability floor (default 0.85; 0.90 when he asks) | Veto | N7: the mid is calibrated, the ask over-claims by 0.9 pp |
| V_YES_PROP_NOT_PROT | YES player prop not on a `*PROT` series. Test the series suffix, not a substring: "Protas" is a player name. | Veto | Standing order; N4 50.5 excess misses |
| V_PROT_UNDER_96 | `*PROT` YES with `hc(ask) < 192` | Veto | N4 −4.9 pp, 46.4 excess misses; CLA-276, CLA-296, CLA-359 |
| V_98C_FILLER | `hc(ask) ≥ 196` | Veto | κ ≈ 0.31 waste (CLA-361, CLA-404) |
| V_TIGHTER_RUNG | Not the safest admitted rung of its (player, stat, side) | Veto → switch player | **N2**: −15 to −17 pp, calibrated; 82 alternatives per cell on average |
| V_NOT_FOUND / HOLD_INJURY | Prop with `injury_found == false` / marker missing or status changed ≤ 30 min ago | Veto / hold | CLA-687 v2 defect 1 |
| RESCREEN | \|hc(mid_now) − hc(mid_screen)\| ≥ 4 | Re-run V_BELOW_FLOOR and κ on mid_now; no offset | **N10** |
| BOOSTER_ADMIT | Extreme tail total or alt spread on the NO Over / far-side tail at a mid of 0.90–0.97, with p_leg = mid (no tail-model blend), from a game with no other leg on the ticket | Admit as booster | CLA-687 T2 (mid best Brier); CLA-403 (total NO only; spreads shadow); CLA-364 NHL NO 9.5 prior |

### 4.2 Kalshi protected combos (100x / 250x / 500x / 1000x)

1. **Protected Picks on every ticket.** Every YES player prop is `*PROT` at an ask of 96c or more (V_YES_PROP_NOT_PROT, V_PROT_UNDER_96).
2. **Composition.**
   - Anchors: high-conviction winning-side YES game legs on the mid.
   - `*PROT` YES floors at 96c+.
   - Player NO ceilings at the **safest rung only**.
   - At most one vetted booster per independent game.
   - Pregame only.
3. **Rank** admitted legs by **κ = ln(ask)/ln(mid)**, descending. Tie-break on narrower width, then on higher mid.
4. **Exposure caps per ticket.**
   - One leg per player.
   - ≤ 3 legs per game.
   - NHL NO points ≤ 1 per team (CLA-385).
   - Never two rungs of one player-stat.
   - If the next leg in κ order breaks a cap, skip it and take the next player. Never take that player's tighter rung.
5. **Build.** Add legs in κ order until Π(1/ask) ≥ M.
   - If the admitted pool is exhausted first, **do not build the rung**. Report it as infeasible and never pad with sub-floor or 98c legs.
   - Expect 100x at about 33 legs at floor 0.85, and about 58 legs at floor 0.90 (N5).
6. **Report per ticket:** n_legs, Π(1/ask), P(win) at the mid, R = Π(mid/ask), and the largest game share.
   - Flag R < 0.70: about 0.36 log of spread tax before the RFQ markup.
   - Flag fewer than 5 fair ticks or `rfq_multiple / fair < 0.35`: the CLA-470 accept rule, shadow only.
7. **Waves.** Use a distinct `--label` per wave, and vary players across tickets.
   - Any one game should appear on at most half of a wave's tickets. This is the copy-exposure lesson from N4: game share > 3 copied over 133 tickets carried 98.8 excess misses.
   - Overlap ≥ 0.5 between waves is allowed (CLA-391).
8. **Stakes in dollars**, at Blaine's request. Always pass `--stake` (the placer defaults to $5).

### 4.3 Dabble 16-leg slips

1. **Exactly 16 legs.** Admitted legs only, at a mid of 0.85–0.97 (the 96c top cap stays a shadow rule).
2. **One leg per player. ≤ 3 legs per game.** N3: cap 3 completes 15 of 19 slates; caps of 1 or 2 complete 5 and 13.
3. **Rank by p_leg (the mid).** The ranking key does not matter pregame (CLA-687 T6), so use the mid for transparency.
4. **Re-quote ≤ 15 min before** Blaine builds the slip. On NHL slates, finalise only after the goalie and injury window (about 2:30 PM PT).
5. If fewer than 16 legs qualify, output `complete = false` with the shortfall and never pad. Blaine places Dabble slips himself.

### 4.4 Pseudocode

```
for leg in pool (GET-only quotes, stamped at submission):
    q = requote(leg)                                  # <= 15 min old or HOLD
    v = first_failing([scope, ncaab, quote, width, phase, floor_on_mid,
                       yes_prot, prot96, filler98, injury])
    if moved(q.mid, leg.screen_mid) >= 4 hc: re-run floor_on_mid  # no offset
    leg.p = q.mid; leg.kappa = ln(q.ask) / ln(q.mid)
admitted = [l for l in pool if no veto]
admitted = safest_rung_only(admitted)                 # V_TIGHTER_RUNG
kalshi(M): sort admitted by (-kappa, width, -p)
           take legs while caps hold (player 1, game 3, NHL NO pts team 1, booster game exclusive)
           stop at prod(1/ask) >= M  else INFEASIBLE (never pad)
           emit n, prod(1/ask), prod(p), R = prod(p/ask), max_game_share
dabble16:  filter 0.85 <= p <= 0.97; one per player; sort by -p; game cap 3; take 16
           complete = (len == 16); never pad
```

The unexecuted Python port is `CLA-723_scripts/cla723_leg_rules.py`. The executed jq equivalents are `programs/n9_worked_example_dec26.jq` (admission, Dabble 16 and the 100x build) and `programs/n5_ladder_feasibility.jq`.

### 4.5 Shadow-output schema `cla723.leg_rules.v1`

Leg rows:

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla723.leg_rules.v1` |
| `slate_date`, `decided_at` | str | Slate date (PT) and true-UTC ISO decision time |
| `leg` | str | `ticker:side` (post-mortem join key) |
| `sport`, `cls` | str | Core sport; class: `prot_yes_floor`, `prop_no_ceiling`, `line_yes_anchor`, `tail_no_booster`, `spread_booster` |
| `player_key`, `game_key`, `team` | [str], str, str | (sport, game, normalised player), ticker event code, team |
| `bid`, `ask`, `mid`, `width_hc` | float, float, float, int | Re-quoted at submission |
| `screen_mid`, `moved_hc` | float, int | First-screen mid and the move since the screen |
| `p_leg`, `kappa` | float | The mid, and ln(ask)/ln(mid) |
| `rung_rank` | int | 1 = safest quoted rung of the player-stat-side |
| `vetoes`, `holds`, `not_evaluated` | [str] | Codes from §4.1 |
| `admit` | bool | No veto and no hold |
| `selected_for` | [str] | For example `K100_w1`, `K250_w1`, `D16` |

Ticket rows:

| Field | Type | Meaning |
|---|---|---|
| `ticket_id`, `rung_target` | str, int | Ticket id and target multiplier |
| `n_legs` | int | Number of legs |
| `mult_ask`, `pwin_mid`, `r_mid` | float | Π(1/ask), Π p, Π(p/ask) |
| `max_game_share`, `players_unique` | int | Largest number of legs from one game; distinct players |
| `feasible` | bool | Pool reached the rung |
| `flags` | [str] | `R_LT_070`, `RFQ_ACCEPT_FAIL` |

Dabble summary: `{n, complete, expected_hits, p_all16, legs}`.

Post-mortem joins `leg` + `decided_at` to `data/real_bets/<slate>_<label>.json` and `data/real_kalshi_combos.jsonl` (read-only). It reports hit − p_leg by veto code and by `cls`, and actual vs expected misses per ticket.

---

## 5. Worked examples (Dec 26 slate, `programs/n9_worked_example_dec26.jq`)

The Dec 26 tracker slate has 1,244 NBA+NHL player legs over 19 games (NBA 619 NO / 338 YES; NHL 280 NO / 7 YES).

**Vetoes applied:**
- below the 0.85 floor: 659;
- YES under 96c (`*PROT` proxy): 129;
- 98c+ filler: 23.

That leaves 229 admitted players (best κ leg each). Only 5 YES floors had an ask of 96–98c. Sixty YES legs were priced at 90c+ but their ask was under 96c. They all fail V_PROT_UNDER_96 even though they are "90% legs", and that is the rule working as intended.

### Example A: Dabble 16 (cap 3 per game, one per player, mid 0.85–0.97, ranked by mid)

| # | Player | Market, side, rung | Mid | Ask |
|---|---|---|---|---|
Each player's leg is the highest mid (the safest rung), the same rule as N3. This corrects fork defect D2: the first draft took each player's best-κ leg, which gave a 12-NHL slip with 16/16, Σ mid 15.24 and P 0.459.

| # | Player (team) | Market, side, rung | Mid | Ask | Hit |
|---|---|---|---|---|---|
| 1 | Dyson Daniels (ATL) | points NO, 20 | 0.965 | 0.97 | **miss** |
| 2 | Kelly Oubre Jr. (IND) | assists NO, 4 | 0.965 | 0.97 | hit |
| 3–4 | Danny Wolf, Day'Ron Sharpe (BKN) | threes NO 5; points NO 20 | 0.965 | 0.97 | hit |
| 5 | Jeremiah Fears (NO) | assists **YES**, 2 (`*PROT` proxy, ask 97c) | 0.965 | 0.97 | hit |
| 6 | Jamal Shead (TOR) | points NO, 20 | 0.965 | 0.97 | hit |
| 7 | Norman Powell (CHI) | assists NO, 6 | 0.965 | 0.97 | hit |
| 8 | Kingston Flemings (ATL) | rebounds NO, 8 | 0.960 | 0.97 | hit |
| 9 | Anthony Black (ORL) | threes NO, 4 | 0.960 | 0.97 | hit |
| 10 | RJ Barrett (TOR) | assists NO, 8 | 0.960 | 0.97 | hit |
| 11 | Ausar Thompson (DET) | assists **YES**, 2 (`*PROT` proxy, ask 97c) | 0.960 | 0.97 | hit |
| 12 | Isaac Okoro (CHI) | threes NO, 4 | 0.960 | 0.97 | hit |
| 13–14 | Caleb Martin, Daniel Gafford (DAL) | points NO 20; assists NO 6 | 0.960 | 0.97 | hit |
| 15–16 | Cam Spencer, Cameron Boozer (MEM) | rebounds NO 8; assists NO 8 | 0.960 | 0.97 | hit |

- Expected hits Σ mid = **15.40**. P(all 16) = Π mid = **0.540**. Realized: **15/16** (Dyson Daniels reached 20 points). One slate proves nothing; the 19-slate replay is in N3.
- **Check before use:**
  - The slip is all NBA across only 7 games. Most of those games carry 2–3 legs, so the per-game cap of 3 is doing the work.
  - No goalie wait applies to this slip. Had NHL legs ranked in, the 2:30 PM PT goalie window would be mandatory.
  - Every leg is at a 96–96.5c mid with a 97c ask, the top of the band. On Dabble these would be the "less" picks near the 96c top-cap shadow (CLA-390). That cap was not applied here.

### Example B: Kalshi 100x from the same admitted pool (κ order, floor 0.85, cap 3 per game)

- **κ order:**
  - It starts with 1c-wide books at a mid of 0.855: Jrue Holiday, Ace Bailey, Yves Missi and Zion Williamson points NO; Desmond Bane assists NO; Tristan da Silva points NO; Wendell Carter Jr. and Nic Claxton rebounds NO. Each has ask 0.86 and κ 0.963.
  - Then 0.875 legs (Devin Booker, Carter Verhaeghe, Brayden Schenn, at κ 0.957), and so on.
- **Result:** 33 legs reach **107.5x**. P(win) at the mid is **0.77%**, so R = 0.83.
  - The ticket spans 16 games (10 of its legs are NHL).
  - Realized: 9 misses, against Σ(1 − mid) = 4.52 expected. The ticket loses. This is a bad slate for 85c NO ceilings, and the 100x probability says so plainly: about 1 in 130.
- **The lesson for Blaine's ladder.** A props-only 100x ticket at an 85% floor is a 33-leg ticket with a 0.8% win chance. The rules make the trade-off explicit:
  - At floor 0.90 the same rung needs about 58 legs and wins less often (R 0.70).
  - Asking for 250x–1000x on Dec 26 at cap 3 would have been infeasible on most dates (§3 N5). The builder returns INFEASIBLE rather than padding.
  - Any 250x+ ticket needs game-line YES anchors and vetted independent boosters.

### Example C: a capped safer rung (switch player)

Say Jrue Holiday points NO at the safest rung (0.855 mid) is already at its wave exposure cap.
- His next-tighter points NO rung would sit around 15–17 pp lower (N2 mean 94 → 79 for 90c+ stems), which falls under the 0.85 floor. Even if it cleared the floor, it is vetoed by V_TIGHTER_RUNG.
- The builder takes the next κ leg instead: another 0.855 1c-wide book from a different game (one of the eight listed). The ticket's P(win) is unchanged to four decimals.

### Example D: a re-screen

A leg screened at 0.93 that is re-quoted at 0.905 at submission (−5 half-cents) is re-admitted on 0.905. It still clears a 0.90 floor, and its κ is recomputed. A leg screened at 0.91 and re-quoted at 0.885 falls under a 0.90 floor and is dropped. N10 shows such legs hit at the new mid (89.9 vs 89.6), not the screen (92.9).

---

## 6. Impact by objective

| Objective | Pass-2 finding | Rule |
|---|---|---|
| **Protected star floors (`*PROT` YES)** | Standard twins at 96c+ hit 95.2 vs 95.5 mid (84 legs, thin). Placed `*PROT` under 96c: −4.9 pp and 46.4 excess misses. `*PROT` at 96c+: 39/39 unique legs hit. | V_PROT_UNDER_96 and V_YES_PROP_NOT_PROT stay hard. Supply is about 4.7 per date, so `*PROT` floors are anchors, not ticket fillers. |
| **Right-tail breakouts** | Tighter rungs (the breakout side of a ladder) are calibrated but 15–17 pp lower. Pregame tail skew is about 0 (CLA-687 T2). | No breakout leg as a tighter rung on an existing player. A YES breakout enters only as that player's safest rung and only above the floor. In-play breakouts stay blocked (S655-2 is an untested shadow). |
| **Independent tail-total / spread boosters** | The NO Over mid is the best price (CLA-687). Placed game-line NO legs: −0.8 pp, n.s. Only same-team same-side pairs co-miss. | BOOSTER_ADMIT at a 0.90–0.97 mid, from a game with no other ticket leg, one per game. Spreads stay shadow (CLA-403). |
| **Dabble 16 accuracy** | Caps do not change hits. Cap 3 keeps 15 of 19 slates. Uncapped all-16 ran 6 vs 10.1 expected (1.9 SD, logged). | Exactly 16, one per player, ≤ 3 per game, 0.85–0.97, re-quote ≤ 15 min, NHL after goalies, never pad. |
| **Combo multiplier efficiency** | κ order (safest rung first): R 0.82 vs 0.50 (mid order) at 100x. Spread tax is 0.19–0.35 log per ticket at real sizes. | Rank by κ. Report R. Flag R < 0.70. |
| **Pre-bet / post-mortem audit** | Rule-clean placed legs +0.1 pp vs the ask (unique legs). Blocked legs carry 81% of excess misses. Blocked tickets +0.58 misses per ticket. | Shadow schema §4.5. The post-mortem reports hit − p_leg by veto code and misses vs expected per ticket. |

---

## 7. Shadow leads carried, retired or new

| Lead | Status after this pass |
|---|---|
| S655-3 (NHL NO fall reversion) | Retired by CLA-687. Not re-tested. |
| S687-1 (YES Over book move, Kalshi lagging) | Shadow; needs per-book `last_update`. Unchanged. |
| S687-2 (NHL NO points 80–85c level +5.4) | Below every floor. Record only. |
| "Stable path +1.5 pp" (N10) | **Rejected** (N10b period effect). |
| S723-1: uncapped Dabble all-16 shortfall (6 vs 10.1) | **New shadow, monitoring only.** On forward slates, count all-16 vs Σ Π mid for the v723 Dabble builder. Act only if the cumulative shortfall reaches z ≤ −3.0 over ≥ 40 slates. |
| S723-2: same-team same-side co-miss (NHL 12 vs 4.1) | **New shadow.** It supports CLA-385's NHL per-team cap but fails H2 in NBA+NHL pooled. Forward bar: excess z ≥ 3.0 over ≥ 300 team-game clusters before any new NBA team cap. |

---

## 8. Promotion criteria and forward test

These need Blaine's sign-off before any live wiring. No item here changes a leg probability.

| Item | Type | Forward pass bar |
|---|---|---|
| V_TIGHTER_RUNG, safest-rung-only builder | Process rule (standing order made explicit) | Shadow on 5 forward slates: 0 admitted tighter rungs; switch available in ≥ 99% of capped cases; report the P(win) change vs the alternative |
| κ ranking in the ladder builder | Construction | 10 forward slates, paper only: R(κ) − R(mid order) > 0 on ≥ 9 of 10; ticket P(win) at the mid reported per rung |
| RESCREEN at submission | Process | 0 legs admitted on a stale screen mid; hit − mid_now within ±1 SE on ≥ 200 re-screened legs |
| Dabble v723 builder (cap 3, 0.85–0.97, never pad) | Construction | 20 forward slates: hits within 1 SE of Σ mid; completion rate reported; S723-1 tracked |
| Wave exposure (one game on ≤ 50% of a wave's tickets) | Exposure | Shadow: report the share of wave tickets killed by the single most-shared miss, vs CLA-399's reach cost |
| S723-1, S723-2 | Shadow monitoring | As in §7, with t or z ≥ 3.0 after Holm and a forward-only sample |

General rules for every item:
- Count every version in the ledger.
- Use Holm across families.
- Keep the Dec 27+ holdout untouched.
- Paper-test on single contracts first.
- Promote nothing without Blaine's yes.

---

## 9. Multiple-testing ledger (`CLA-723_scripts/multiple_testing_ledger.jsonl`)

| Family | Looks | Largest \|z\| | Note | Promoted |
|---|---|---|---|---|
| N2 switch vs tighter rung | 13 | 1.7 | Tighter rungs calibrated; the cost is the drop in probability | No |
| N3 Dabble caps | 11 | about 1.9 (all-16 count) | Caps cost feasibility, not hits | No |
| N4 placed rule flags + N4b tickets | 14 | 1.92 (`*PROT` < 96) | Hard blocks confirmed (CLA-715); the large z on the 98c+ and `*PROT` ≥ 96 cells comes from degenerate all-hit SEs | No |
| N5 ladder feasibility | 40 | descriptive | κ > mid order | No |
| N6 width tax | 5 | descriptive | Calibrated at all widths | No |
| N7 admission split-half | 25 | 2.0 (H2 +1.4, SE 0.7) | Period shift; the mid is calibrated | No |
| N8 pair dependence | 13 | 1.9 (H1 same-team) | Fails H2 | No |
| N10 re-screen + stability | 15 | 3.4 ("moved and returned", H2 only: +3.4, SE 1.0; H1 +0.5) | Pass-through; stability lead rejected as a period effect | No |
| **Total** | **136** | 3.4, against a Holm 5% bar of about \|z\| 3.56 | Nothing clears the bar; the largest cell fails split-half | **0** |

With CLA-655 (82 looks) and CLA-687 (192), this topic now has **410 looks and 0 promotions**.

---

## 10. Red team (Maya) and limitations

1. **The tracker universe is not the ticket universe.** NBA and NHL game lines and tail totals are absent from `lp687`, so N5 is a props-only proxy. Real tickets (median 34 legs, 164x) use anchors and boosters that the tracker does not quote. The κ result is structural (it follows from width and price), but the feasibility counts are lower bounds.
2. **`*PROT` is a proxy.** The tracker quotes standard twins. The YES ≥ 96c set has 84 legs and is thin; the `*PROT` rules rest on CLA-276, CLA-296, CLA-303 and CLA-359.
3. **N4 placed legs are not quoted as of placement in this cut.** The ask in N4 is the fill ask, and in-play legs are not separated out. CLA-715 did both and reached the same conclusion.
4. **Dabble is proxied by Kalshi prices** (N3, Example A). Dabble lines, payouts and insured-miss rules differ.
5. **Realized ticket outcomes in N5 carry no information** (expected wins ≤ 0.13 per arm). Every ticket claim is at the calibrated mid, and N7 is what licenses that.
6. **The H1/H2 level shift** (about ±1 pp in every cell) is unexplained. It looks like a slate mix effect, such as more NHL in H2 or holiday rotations. It is shared by every arm, so it does not favour any rule, but it inflates naive pooled z-scores.
7. **The N8 different-game control is a 1-in-7 sample** by the last character of the game id. It is a control, not an estimate.
8. **The Python port is unexecuted.** Its unit tests encode the Dec 26 κ ordering and the veto table. It needs one run before any shadow use.

---

## 11. Files

- Report: this file.
- `research/claude_architect/reports/CLA-723_scripts/`:
  - Results:
    - `n2_switch_vs_tighter.json`
    - `n3_dabble_caps.json`
    - `n4_placed_rule_flags.json`
    - `n4b_ticket_clean_dirty.json`
    - `n5_ladder_feasibility.json` (fixed version; an earlier run had a jq `index(.)` bug that dropped the 250x–1000x rungs)
    - `n5c_ladder_safest_rung.json` (the D1 correction: safest rung per player-stat before κ; **use these numbers**)
    - `n6_width_tax.json`
    - `n7_admission_split_half.json`
    - `n8_pair_dependence.json`
    - `n8b_same_team_cluster.json`
    - `n9_worked_example_dec26.json`
    - `n10_rescreen_stale.json`
    - `n10b_stability_split_half.json`
  - `programs/*.jq`: every executed program, verbatim.
    - `n9_worked_example_dec26.jq` holds Example B; its Dabble part has defect D2.
    - `n9b_dabble_example_dec26_fixed.jq` is the corrected Example A.
  - `multiple_testing_ledger.jsonl`: 136 looks, 0 promoted.
  - `cla723_leg_rules.py`: rules v723, schema `cla723.leg_rules.v1`, with unittest. Unexecuted.
  - `README.md`: programs, golden values, defect check.

Stakes, where mentioned, are in dollars. The research-only hold (Dec 27, 12:36 PM PT) applies: nothing here changes live pools, tickets, Dabble slips or models without Blaine's explicit yes.
