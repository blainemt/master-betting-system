# CLA-945 — Walk-forward validation of GB-145 section 4, "Blueprint: all-sport booster engine" (pass 4)

Claude Architect, Worker 8. Written Dec 30 2026, 6:27–6:55 AM PT.
Reference input: `research/discovery/all_sport_booster_universe.md` (GB-145), section 4.
Builds on CLA-179 (pass 1), CLA-788 (re-read pass), CLA-938 (booster-count pass 4) and the CLA-269 / 364 / 458 / 550 / 643 design chain. It does not repeat them.

Research only. No database, network call, order, RFQ, production file, daemon or git command was touched. No outcome for a game dated Dec 27 2026 or later was read. Every number came from inline `jq` on JSONL extracts; `python3` is refused in this runner, so the prototype in the scripts folder is unexecuted. Stakes are in dollars and every rule here stays at $0.00 (shadow).

## 0. Verdict

**Reject promotion of the booster engine as a hit-rate or calibration layer. Retire the CLA-179 vetting gate. Keep the tight Kalshi mid as the leg probability and keep three items in shadow.**

Pass 1 (CLA-179) tested the engine on legs we had placed, which carry our own selection. This pass replays the same frozen rules on the unselected tracker universe, at the level of de-duplicated units, and then asks the engine to build tickets. No engine layer beats the plain mid out of sample. Two layers are worse.

| Engine layer | New test in this pass | Result | Verdict |
|---|---|---|---|
| Track-record ("vetted") gate, CLA-179 thresholds frozen | 8,960 tracker sides and 2,601 units, Dec 7–26 | Vetted minus non-vetted, hit minus mid: −1.2 pts on sides (z −1.3), −2.0 pts on units (z −1.5). NBA + NHL only: −1.3 to +0.7 pts (z under 1). NCAAB units: −5.6 pts (z −5.1) | **Retire.** Fails replication; wrong sign |
| Class probability shift (CLA-179 "P3") | Same panel, four shift variants | Brier 0.06057 for the mid against 0.06066–0.06068 for every shifted forecast; worse in all six universes | **Reject** (fourth null for class offsets) |
| G715 PASS verdict as an accuracy gate (width already ≤ 4c) | Units | PASS minus HOLD: NBA −1.5 pts (z −1.2), NCAAB −2.9 pts (z −2.3) | **Reject** as an accuracy rule; keep as a quote-hygiene hold |
| One booster unit per game | 50 ticket cells and a leg-level check | No gain. Leg level −0.3 pts against other units (z −0.4) | Keep only as a **pricing** rule (same-game RFQ haircut) |
| Engine-built tickets against plain mid-ordered tickets | 4, 6, 8, 12 and 16 legs | Baseline tickets land within 2.3 pts of the product of mids at 4–12 legs (−5.1 at 16 legs with NCAAB, z −1.1). Vetted tickets land 1.5–10.5 pts under it in 9 of 10 cells | **Reject** engine composition |
| Tail-total and margin boosters, line-relative | 3,538 engine picks, 2024–2026, by sport and season; walk-forward sport × type offset | Picks calibrated within 2.0 pts in all seven sport-season cells. The offset does not improve Brier (−0.00003, z −0.5; worse in 2026-27) | **Shadow.** Plain Normal tail on the current line; no offsets |
| Core team tails on real asks | 82 unique placed contracts | 79 hit (96.3%) against a 92.2c mean ask. Exact binomial p = 0.11 | **Shadow.** Too few legs |
| Protected floors | 378 unique placed `*PROT` YES contracts, five slates | 90–95c: 43 misses in 293 (85.3% against 92.2c), 12.5–15.5% missed on each of the five slates. 96–99c: 85 of 85 | 96c floor **holds**; still five slates only |

What the data supports, in one line each:

- **Leg probability = tight Kalshi mid.** On 3,332 units the mid expected 189.2 misses and 191 occurred.
- **The only lever that raises ticket hit rate is the price floor.** Raising the floor from a 90c mid to a 94c mid lifts a six-leg core ticket from 69.9% to 75.6% clean, and both are calibrated. It costs multiple (1.37x to 1.24x at the product of asks). That is a risk choice, not an edge.
- **No class is drifting.** No class reached a cumulative z of ±3 on any date. Two of four class gaps change sign between the two halves of December and a third falls to zero.

Dollar reading, $5.00 stake on a six-leg core ticket paid at the product of asks (an upper bound on a real RFQ fill): plain mid-ordered tickets returned $4.77, the 94c-floor tickets $4.67 and vetted-only tickets $4.56.

## 1. Where this pass sits

| Pass | Report | What it tested | Outcome |
|---|---|---|---|
| 1 | CLA-179 | Blueprint rules on 3,179 placed legs; role lock; veto filters | Blueprint rejected; vetting gate, NBA role lock and `*PROT` twin pricing sent to shadow |
| Re-read | CLA-788 | Re-pricing boosters on the current line (55,048 line-relative legs) | Normal tail on the current line calibrated; same-day re-read gain ≤ 0.07 pts |
| Counts | CLA-938 | Ticket count budget on 3,268 synthetic tickets | Product of mids calibrated; class-ratio count rejected |
| **4** | **this report** | **Frozen pass-1 rules on the unselected universe, at unit level; engine-built tickets; sequential class monitor; tail offsets by sport and type** | **Reject; gate retired** |

CLA-179 set its promotion samples on legs dated Dec 27 or later. Those results are sealed under the holdout rule, so none of its five promotion counts can be scored. This pass therefore does the next best thing: it moves the frozen rules to a panel they were not fitted on.

## 2. Data and method

### 2.1 Panels

| Panel | Source (all JSONL, built by earlier briefs from repo files) | Rows used | Dates |
|---|---|---|---|
| Tracker sides | `CLA-781_scripts/g781.jsonl`: one row per settled tracker leg, last quote at or before tip − 30 min | 11,280 at ask 0.90–0.99, width ≤ 5c; 8,960 scored from Dec 7 | Dec 3–26 |
| Units | `CLA-938_scripts/u938.jsonl`: highest-mid leg per player-game or line-family-game, mid ≥ 0.90, ask ≤ 0.98, width ≤ 4c | 3,332; 2,601 scored from Dec 7 | 22 slates |
| Synthetic tickets | built here from units (`tk945.jsonl`) | 50 cells: 2 universes × 5 policies × 5 sizes | Dec 7–26 |
| Placed contracts | `CLA-792_scripts/P4_placed.jsonl`: 9,790 graded placed ticket-legs, sealed tickers already removed | unique contracts at ask 0.90–0.99, core sports | Dec 1–26, 17 slates |
| Line-relative tails | `CLA-788_scripts/bl788.jsonl`: NO Over, NO Under, NO home margin, NO away margin at line ± kσ, σ from earlier dates only | 55,048 (k = 1.28, 1.5, 1.75, 2.0) | Sep 23 2024 – Dec 26 2026 |

What the tracker holds: NBA standard player props (YES floors and NO ceilings), NHL points NO ceilings, and NCAAB moneylines, spreads and totals. It has **no `*PROT` series and no core-sport team lines**. So protected floors and core team tails are measured on the placed panel, and NCAAB lines serve only as a research stand-in for team-line behaviour. NCAAB stays off every live Kalshi ticket.

### 2.2 Protocol

- **Chronological.** Every statistic used on date *d* comes from dates before *d*. Cell statistics update after the whole date is scored. Scoring starts on the fifth slate (Dec 7), the first date a cell can meet the four-slate rule.
- **Frozen thresholds.** The vetting gate is CLA-179's: a sport × class cell is vetted once it has at least 60 graded legs at 90c+ on at least 4 slates with mean (hit − ask) of −1.5 pts or better. Nothing was re-tuned. Two pre-declared variants are reported beside it: finer cells (sport × market × side) and a mid-based bias rule (hit − mid ≥ −0.5 pts).
- **Benchmarks.** Mid = (bid + ask) ÷ 2 at the decision quote. Every comparison is against the mid first and the ask second.
- **Errors.** z-statistics are clustered by slate date. Where a cell has under about ten slates or five misses, the clustered z is unreliable and the table gives counts or an exact binomial instead.
- **Units.** Ladder rungs on one player move together. CLA-938 measured slate dispersion of 1.3–4.7 on sides and 0.6–1.5 on units, so the unit tables carry the inference and the side tables are shown for continuity with pass 1.

## 3. Results

### 3.1 The pass-1 vetting gate on the unselected universe

Tracker sides, ask 0.90–0.99, width ≤ 5c, Dec 7–26.

| Universe | Cells | Vetted n | Hit / mid / ask | Not vetted n | Hit / mid / ask | Diff in (hit − mid) | z |
|---|---|---:|---|---:|---|---:|---:|
| All | sport × class (frozen) | 7,303 | 93.4 / 93.3 / 94.3 | 1,657 | 93.7 / 92.5 / 93.8 | −1.2 | −1.29 |
| All | sport × market × side | 6,252 | 93.6 / 93.4 / 94.5 | 2,708 | 93.1 / 92.5 / 93.6 | −0.5 | −0.72 |
| NBA + NHL | sport × class (frozen) | 4,037 | 92.9 / 92.5 / 93.4 | 285 | 91.9 / 91.3 / 92.3 | −0.2 | −0.19 |
| NBA + NHL | sport × market × side | 2,986 | 93.1 / 92.5 / 93.4 | 1,336 | 92.1 / 92.2 / 93.1 | +0.7 | +0.83 |
| NCAAB | sport × class (frozen) | 3,266 | 94.0 / 94.3 / 95.5 | 1,372 | 94.1 / 92.7 / 94.1 | −1.7 | −1.40 |

Against the ask instead of the mid the frozen gate reads −0.9 pts (z −0.98).

Pass 1 found +1.7 pts (z 1.65) on placed legs and noted that nearly all of it came from what the gate rejected: `*PROT` YES at 90–95c and NCAAB totals. The tracker has no `*PROT` legs, and on it the gate has no positive effect in any universe.

The same gate at unit level:

| Universe | Rule | Vetted n | Hit / mid | Not vetted n | Hit / mid | Diff | z |
|---|---|---:|---|---:|---|---:|---:|
| All | frozen (bias against ask) | 1,015 | 93.0 / 94.3 | 1,586 | 95.3 / 94.5 | −2.0 | −1.54 |
| NBA + NHL | frozen | 806 | 93.9 / 94.2 | 782 | 94.8 / 93.7 | −1.3 | −0.72 |
| NCAAB | frozen | 209 | 89.5 / 94.6 | 804 | 95.8 / 95.3 | −5.6 | −5.13 |
| All | bias against mid | 996 | 93.0 / 94.2 | 1,605 | 95.3 / 94.6 | −1.9 | −1.41 |
| NBA + NHL | bias against mid | 597 | 94.0 / 94.0 | 991 | 94.6 / 94.0 | −0.6 | −0.30 |

The NCAAB unit result is the only cell in this report that clears a Bonferroni bar (section 6), and it points against the gate. The 209 vetted NCAAB units missed 22 times against 11.3 expected at the mid. The shortfall is spread over all five line classes and over 10 of the 12 slates on which any NCAAB cell was vetted:

| NCAAB class | Vetted n | Misses / expected | Not vetted n | Misses / expected |
|---|---:|---|---:|---|
| Moneyline | 32 | 2 / 1.6 | 55 | 1 / 2.7 |
| Spread NO | 26 | 2 / 1.1 | 373 | 13 / 13.3 |
| Spread YES | 24 | 3 / 0.9 | 48 | 1 / 1.6 |
| Total NO | 52 | 6 / 3.3 | 117 | 9 / 6.2 |
| Total YES | 75 | 9 / 4.5 | 211 | 10 / 13.7 |

Paired by slate (slates with at least 10 units on each side): vetted units did better on 2 of 14 slates, mean −4.2 pts, t −3.29. On NBA + NHL alone: 5 of 9 slates, −0.4 pts, t −0.23.

Reading: a cell becomes vetted just after it has run above its ask, and then it gives that back. The gate chases noise. This is not a reason to bet the reverse; it is one cell out of about 220 and it sits in a sport that stays off live tickets. It is a reason to stop treating a short class track record as information.

Fine-cell detail (sides, Dec 7–26), for the record:

| Cell | n | Vetted n | Hit | Mid | Ask |
|---|---:|---:|---:|---:|---:|
| NBA assists NO | 598 | 579 | 94.1 | 93.2 | 94.2 |
| NBA assists YES | 280 | 0 | 91.1 | 92.7 | 93.5 |
| NBA points NO | 684 | 670 | 92.1 | 92.5 | 93.3 |
| NBA points YES | 173 | 0 | 87.3 | 91.0 | 91.8 |
| NBA rebounds NO | 683 | 343 | 94.0 | 92.9 | 93.8 |
| NBA rebounds YES | 441 | 421 | 91.8 | 91.5 | 92.4 |
| NBA threes NO | 810 | 652 | 93.5 | 92.7 | 93.6 |
| NBA threes YES | 190 | 143 | 92.1 | 91.0 | 91.7 |
| NHL points NO | 463 | 178 | 93.7 | 91.6 | 92.6 |
| NCAAB moneyline YES | 138 | 83 | 96.4 | 95.6 | 96.1 |
| NCAAB spread NO | 2,182 | 1,979 | 95.4 | 95.1 | 96.2 |
| NCAAB spread YES | 340 | 290 | 96.8 | 94.7 | 95.7 |
| NCAAB total NO | 973 | 672 | 91.1 | 92.1 | 93.5 |
| NCAAB total YES | 1,005 | 242 | 92.5 | 92.2 | 93.6 |

### 3.2 Calibration: does any class shift beat the mid?

Brier score on tracker sides, Dec 7–26. "Ask + shift" is CLA-179's P3 (ask plus the cell's earlier mean of hit − ask, weight n ÷ (n + 100)). The two mid variants use hit − mid on class cells and on fine cells.

| Universe | n | Mid | Ask | Ask + shift | Mid + shift | Mid + fine shift |
|---|---:|---:|---:|---:|---:|---:|
| All | 8,960 | **0.06057** | 0.06066 | 0.06068 | 0.06066 | 0.06067 |
| NBA + NHL | 4,322 | **0.06632** | 0.06634 | 0.06638 | 0.06636 | 0.06639 |
| NCAAB | 4,638 | **0.05521** | 0.05536 | 0.05536 | 0.05535 | 0.05535 |
| NBA YES floors | 1,084 | **0.08183** | 0.08206 | 0.08199 | 0.08192 | 0.08194 |
| NBA NO ceilings | 2,775 | **0.06149** | 0.06149 | 0.06152 | 0.06150 | 0.06155 |
| NHL NO ceilings | 463 | 0.05889 | **0.05866** | 0.05898 | 0.05901 | 0.05901 |

Every shifted forecast is worse than the mid in every universe (paired z between 0.3 and 1.6 against the shift). The one cell where the mid is not best is NHL NO ceilings, where the ask scores better by 0.00024 (z 1.2): those legs hit 2.1 pts above their mid on this window. Section 3.4 shows that gap is a second-half effect only.

### 3.3 Bucket tables by class and price (units, all 22 slates)

| Class | Mid band | n | Hit | Mid | Ask | z against mid |
|---|---|---:|---:|---:|---:|---:|
| NBA NO ceiling | 90–92 | 97 | 93.8 | 91.1 | 92.1 | +1.27 |
| | 92–94 | 242 | 92.6 | 92.9 | 93.7 | −0.18 |
| | 94–96 | 400 | 95.0 | 94.9 | 95.8 | +0.13 |
| | 96–98.5 | 360 | 95.3 | 96.6 | 97.5 | −1.15 |
| | all | 1,099 | 94.4 | 94.7 | 95.5 | −0.25 |
| NBA YES floor (standard twin of `*PROT`) | 90–92 | 51 | 94.1 | 91.1 | 92.0 | +0.77 |
| | 92–94 | 124 | 93.5 | 92.9 | 93.7 | +0.25 |
| | 94–96 | 97 | 94.8 | 94.7 | 95.6 | +0.06 |
| | 96–98.5 | 43 | 100 (43 of 43) | 96.5 | 97.4 | n/a |
| | all | 315 | 94.9 | 93.7 | 94.5 | +1.08 |
| NHL NO ceiling | 90–92 | 233 | 93.1 | 90.8 | 91.7 | +1.86 |
| | 92–94 | 199 | 92.0 | 92.7 | 93.6 | −0.29 |
| | 94–96 | 83 | 95.2 | 94.4 | 95.4 | +0.31 |
| | 96–98.5 | 12 | 100 (12 of 12) | 96.1 | 97.2 | n/a |
| | all | 527 | 93.2 | 92.2 | 93.1 | +0.68 |
| NCAAB spread NO | all | 571 | 95.4 | 96.1 | 97.2 | −1.03 |
| NCAAB spread YES | all | 85 | 95.3 | 96.5 | 97.4 | −0.36 |
| NCAAB total NO | all | 234 | 92.7 | 94.4 | 95.7 | −0.88 |
| NCAAB total YES | all | 400 | 93.3 | 93.6 | 94.9 | −0.23 |
| NCAAB moneyline | all | 101 | 96.0 | 95.0 | 95.5 | +0.62 |

Brier by class (mid / ask): NBA NO ceiling 0.0524 / 0.0526; NBA YES floor 0.0482 / 0.0481; NHL NO ceiling 0.0639 / 0.0637; NCAAB spread NO 0.0429 / 0.0432; NCAAB total NO 0.0658 / 0.0663; NCAAB total YES 0.0626 / 0.0628.

Three things to carry forward:

- **Right-tail breakouts.** The top band of NBA NO ceilings (mid 96–98.5c) missed 17 times against 12.2 expected. It is the one core cell under its mid (z −1.15). That is where a breakout game costs most, and it fits the standing rule: when the safer ceiling rung is capped, switch player rather than take a tighter rung.
- **NCAAB team tails.** Total NO at a 90–92c mid hit 26 of 34 (8 misses against 3.0 expected); spread NO at 94–96c hit 130 of 143 (z −1.9). Both support keeping NCAAB off live tickets.
- **Standard YES floors at 96c+** went 43 of 43, the same picture the placed `*PROT` panel gives at 96c+ (section 3.6).

### 3.4 Sequential class monitor

Cumulative z after each slate = Σ(hit − mid) ÷ √Σ mid(1 − mid), units, Dec 3–26. This is the post-mortem monitor proposed in section 4.

| Class | n | Misses / expected | Final z | Path low (date) | Path high (date) | First half hit / mid | Second half hit / mid |
|---|---:|---|---:|---|---|---|---|
| NBA NO ceiling | 1,099 | 61 / 58.7 | −0.30 | −2.04 (Dec 12) | +0.35 (Dec 6) | 92.7 / 94.6 (n 480) | 95.8 / 94.7 (n 619) |
| NBA YES floor | 315 | 16 / 20.0 | +0.92 | 0 | +1.91 (Dec 10) | 96.8 / 93.8 (n 126) | 93.7 / 93.6 (n 189) |
| NHL NO ceiling | 527 | 36 / 41.0 | +0.82 | −1.60 (Dec 9) | +0.82 (Dec 26) | 90.8 / 92.0 (n 368) | 98.7 / 92.7 (n 159) |
| NCAAB lines | 1,391 | 78 / 69.4 | −1.06 | −1.17 (Dec 22) | +0.42 (Dec 3) | 94.8 / 94.9 (n 878) | 93.8 / 95.3 (n 513) |
| NBA + NHL | 1,941 | 113 / 119.7 | +0.64 | −1.48 (Dec 12) | +0.64 (Dec 26) | 92.5 / 93.5 | 95.9 / 94.1 |
| All | 3,332 | 191 / 189.2 | −0.14 | −1.18 (Dec 12) | 0 | 93.6 / 94.2 | 95.1 / 94.5 |

Halves split at Dec 14. No class touches ±3 on any date. NBA NO ceilings (−1.9 then +1.1 pts) and NHL NO ceilings (−1.2 then +6.0 pts) change sign between halves, and the NBA YES floor gap falls from +3.0 pts to +0.1. A class gate fitted on the first half would have been wrong on the second, which is the mechanism behind section 3.1.

### 3.5 Engine-built tickets against plain tickets

Each slate's units are sorted by mid and dealt round-robin into tickets, so each ticket spans the slate's price range (the CLA-938 construction). Policies:

- **B0** all units (the baseline).
- **E1** one unit per game (the game's highest mid).
- **E2** vetted units only.
- **E3** vetted and one per game.
- **E4** mid ≥ 0.94 (a pure price rule, no engine).

"Clean" is the share of tickets with no miss. "Gap" is clean minus the mean product of mids. "Return" is the realised payout per $1.00 if paid at the product of asks.

**NBA + NHL units (the live-eligible sports in the tracker)**

| Legs | Policy | Tickets | Clean | Product of mids | Gap (z) | Multiple at asks | Return per $1.00 |
|---:|---|---:|---:|---:|---|---:|---:|
| 6 | B0 | 259 | 69.9 | 69.1 | +0.8 (0.21) | 1.37x | 0.954 |
| 6 | E1 | 23 | 65.2 | 77.9 | −12.7 (−1.25) | 1.22x | 0.795 |
| 6 | E2 | 130 | 67.7 | 70.2 | −2.5 (−0.43) | 1.35x | 0.912 |
| 6 | E4 | 135 | 75.6 | 76.4 | −0.8 (−0.28) | 1.24x | 0.934 |
| 8 | B0 | 193 | 62.7 | 61.2 | +1.5 (0.32) | 1.52x | 0.949 |
| 8 | E1 | 14 | 71.4 | 72.1 | −0.7 (−0.06) | 1.29x | 0.909 |
| 8 | E2 | 95 | 57.9 | 62.8 | −4.9 (−0.61) | 1.48x | 0.858 |
| 8 | E4 | 100 | 67.0 | 69.9 | −2.9 (−0.85) | 1.32x | 0.887 |
| 16 | B0 | 93 | 39.8 | 38.3 | +1.5 (0.26) | 2.25x | 0.889 |
| 16 | E2 | 42 | 35.7 | 41.0 | −5.3 (−0.64) | 2.10x | 0.768 |
| 16 | E4 | 47 | 48.9 | 49.3 | −0.4 (−0.05) | 1.74x | 0.855 |

Four-leg and twelve-leg rows agree: B0 gaps +0.9 and +2.2; E2 +0.7 and −1.5; E4 −0.8 and +0.6. E1 and E3 form too few core tickets to read (4 to 37 per cell).

**All units, NCAAB lines included (research stand-in for team lines)**

| Legs | Policy | Tickets | Clean | Product of mids | Gap (z) | Return per $1.00 |
|---:|---|---:|---:|---:|---|---:|
| 6 | B0 | 425 | 72.0 | 71.2 | +0.8 (0.37) | 0.953 |
| 6 | E1 | 102 | 75.5 | 80.4 | −4.9 (−2.37) | 0.885 |
| 6 | E2 | 163 | 63.8 | 70.7 | −6.9 (−1.33) | 0.852 |
| 6 | E3 | 47 | 53.2 | 75.0 | −21.8 (−3.29) | n/a |
| 6 | E4 | 261 | 77.8 | 77.9 | −0.1 (−0.04) | 0.940 |
| 8 | B0 | 318 | 61.3 | 63.6 | −2.3 (−0.81) | 0.890 |
| 8 | E1 | 74 | 70.3 | 75.6 | −5.3 (−1.86) | 0.859 |
| 8 | E2 | 119 | 52.9 | 63.5 | −10.5 (−1.54) | 0.774 |
| 8 | E3 | 33 | 42.4 | 69.3 | −26.9 (−4.09) | n/a |
| 8 | E4 | 195 | 70.8 | 71.6 | −0.9 (−0.30) | 0.910 |
| 16 | B0 | 155 | 36.1 | 41.2 | −5.1 (−1.14) | 0.752 |
| 16 | E1 | 34 | 47.1 | 58.2 | −11.2 (−1.80) | 0.690 |
| 16 | E2 | 54 | 31.5 | 41.7 | −10.2 (−1.34) | 0.656 |
| 16 | E4 | 93 | 52.7 | 51.9 | +0.8 (0.14) | 0.864 |

Findings:

1. **Plain tickets are calibrated to the product of mids** at every size (gaps −2.3 to +2.2 pts, apart from −5.1 at 16 legs with NCAAB, z −1.1). This repeats CLA-938 on a later scoring window.
2. **The price floor is calibrated too.** E4 gaps are −2.9 to +0.9 pts. It raises the clean rate by about 6 pts at 6 legs and 9–17 pts at 16 legs, and it gives up multiple to do so. On NBA + NHL the baseline returns more per dollar than the floor at every size (0.975 / 0.954 / 0.949 / 0.927 / 0.889 against 0.952 / 0.934 / 0.887 / 0.904 / 0.855); with NCAAB included the floor returns more at 8 and 16 legs, because the low-band NCAAB legs it drops were the weak ones.
3. **Vetted-only tickets fall short of their own product of mids** in 9 of 10 cells (by 1.5–10.5 pts) and return less per dollar than the baseline in all 10.
4. **One unit per game does not raise accuracy.** With NCAAB included its tickets sit 2.9–11.2 pts under the product of mids at all five sizes (z −1.8 to −2.4; the five sizes reuse the same legs, so this is one test, not five). At leg level the game's highest-mid unit runs −0.3 pts against the other units in the same games (854 against 2,437, z −0.39; NBA + NHL −1.3 pts, z −0.90). There is no accuracy case for or against the rule. Its justification stays the one GB-145 measured: a same-game leg is paid at 92–96% of its standalone multiplier.
5. **Vetted plus one-per-game is the worst policy tested** (gaps −10 to −41 pts with NCAAB). It stacks the gate's noise chasing on top of fewer tickets.

**Sixteen legs (Dabble-size) reading.** On NBA + NHL units, 16 plain legs at a 90c+ mid finish clean 39.8% of the time and with at most one miss 78.5% (73.8% predicted from mids). With a 94c floor: 48.9% clean and 80.9% with at most one miss (83.3% predicted). These are Kalshi-priced legs, so they bound what leg quality can do for a 16-leg slip; they are not Dabble prices. Dabble's own graded legs were not re-run because the earlier extracts are no longer on disk.

### 3.6 Protected floors and NO ceilings on placed contracts

Unique placed contracts, core sports, ask 0.90–0.99, Dec 1–26. These carry our selection and include in-play placements, so they describe what we did, not the universe.

| Family | Contracts | Slates | Misses | Hit | Mean ask | Gap |
|---|---:|---:|---:|---:|---:|---:|
| NBA NO ceiling | 885 | 14 | 64 | 92.8 | 93.0 | −0.3 (z −0.35) |
| NHL NO ceiling | 258 | 9 | 17 | 93.4 | 92.4 | +1.0 (z 0.55) |
| NFL NO ceiling | 71 | 3 | 4 | 94.4 | 92.3 | +2.0 |
| NBA standard YES prop | 308 | 14 | 30 | 90.3 | 92.0 | −1.7 (z −1.05) |
| `*PROT` YES, ask 90–95c | 293 | 5 | 43 | 85.3 | 92.2 | −6.9 |
| `*PROT` YES, ask 96–99c | 85 | 4 | 0 | 100 | 97.6 | +2.4 |
| Core team tails (total NO + spread NO) | 82 | 9 | 3 | 96.3 | 92.2 | +4.1 |
| NBA total YES | 20 | 5 | 3 | 85.0 | 91.8 | −6.8 |

`*PROT` YES by slate (356 NBA and 22 NFL contracts):

| Slate | 90–95c contracts | Misses | Miss rate | 96–99c contracts | Misses |
|---|---:|---:|---:|---:|---:|
| Dec 21 | 109 | 16 | 14.7% | 9 | 0 |
| Dec 22 | 7 | 1 | 14.3% | 0 | 0 |
| Dec 23 | 71 | 11 | 15.5% | 30 | 0 |
| Dec 25 | 24 | 3 | 12.5% | 4 | 0 |
| Dec 26 | 82 | 12 | 14.6% | 42 | 0 |

`*PROT` YES against the standard twin's tracker mid:

| Ask band | Twin mid | Contracts | Misses | Hit | Mean ask | Mean twin mid |
|---|---|---:|---:|---:|---:|---:|
| 90–95c | ≥ 0.90 | 118 | 13 | 89.0 | 93.4 | 91.4 |
| 90–95c | < 0.90 | 128 | 22 | 82.8 | 91.1 | 87.8 |
| 90–95c | not tracked | 47 | 8 | 83.0 | 91.9 | n/a |
| 96–99c | ≥ 0.90 | 39 | 0 | 100 | 97.3 | 94.2 |
| 96–99c | < 0.90 or not tracked | 46 | 0 | 100 | 97.7 | n/a |

Reading:

- **The under-96c leak is steady, not a two-day artefact.** The miss rate sits between 12.5% and 15.5% on each of the five slates, about twice what a 92.2c ask implies. Five slates of five below the ask has a one-sided sign probability of 0.03. It is still only five slates in one two-week window.
- **The 96c floor holds but does not prove an edge.** 85 of 85 has probability 0.13 if the true rate equals the 97.6c ask, so the ask is not rejected. The one-sided 95% lower bound on the hit rate is 96.5%.
- **The twin mid is the better number but still high.** Under 96c, legs whose standard twin was at 90c+ hit 89.0% against a 91.4c twin mid; those with a twin under 90c hit 82.8% against 87.8c. Pricing off the twin removes 40–45% of the gap to the ask (4.4 pts down to 2.4, and 8.3 down to 5.0). The ask floor removes all of it on this sample.
- **Standing rule unchanged:** `*PROT` stays mandatory on every YES player prop and Protected Picks stays on. The measured fix is which `*PROT` legs count as 90%+ (ask 96c or higher), not whether to use them.
- **NO ceilings are priced at their ask** in all three sports on placed contracts (−0.3, +1.0, +2.0 pts, none near 2 standard errors).

**Core team tails on real asks.** 82 unique contracts: NBA total NO 25 (0 misses), NHL total NO 21 (1), NFL total NO 4 (0), NCAAF total NO 1 (0), NBA spread NO 16 (1), NHL spread NO 12 (1), NFL spread NO 3 (0). 79 of 82 hit against 6.4 misses priced in. The date-clustered z is 2.24, but with three misses that statistic overstates; the exact binomial probability of three or fewer misses at a 7.8% miss rate is 0.11. It is the most favourable number in the chain and it is not yet evidence. The pass-1 bar (150 legs, at least 141 hits, at least 40 each in NBA and NHL) is not met: NBA has 41 and NHL 33.

### 3.7 Tail-total and margin boosters, line-relative, 2024–2026

Kalshi does not log core team-line quotes in the tracker, so the larger test uses line-relative legs: strike = current DraftKings line ± kσ, with σ from earlier dates only, probability `pn` = Φ(cushion ÷ σ). The engine pick is one leg per game, the tail with the highest `pn`, at k = 1.5.

| Sport | Season | Picks with pn ≥ 0.93 | Slates | Misses | Hit | Mean pn | Gap (z) |
|---|---|---:|---:|---:|---:|---:|---|
| NBA | 2026-27 | 404 | 57 | 17 | 95.8 | 95.3 | +0.5 (0.55) |
| NHL | 2026-27 | 237 | 34 | 6 | 97.5 | 95.5 | +2.0 (2.03) |
| NFL | 2024-25 | 241 | 54 | 12 | 95.0 | 96.6 | −1.6 (−1.06) |
| NFL | 2025-26 | 285 | 61 | 12 | 95.8 | 96.3 | −0.5 (−0.49) |
| NFL | 2026-27 | 230 | 52 | 6 | 97.4 | 96.5 | +0.9 (0.88) |
| NCAAF | 2026-27 | 189 | 15 | 7 | 96.3 | 95.6 | +0.7 (0.87) |
| NCAAB | 2026-27 | 1,952 | 51 | 103 | 94.7 | 95.3 | −0.6 (−1.14) |

By probability band (NBA, NHL, NFL, NCAAF pooled): 93–96: 939 picks, 45 misses, 95.2% against 94.9; 96+: 647 picks, 15 misses, 97.7% against 97.3. All picks at 90+: 1,620, 63 misses, 96.1% against 95.8 (z 0.69). Brier 0.0371.

By tail type (same four sports, all legs at k = 1.5 with pn ≥ 0.93):

| Tail | n | Misses | Hit | Mean pn | Gap (z) |
|---|---:|---:|---:|---:|---|
| NO Over (line + 1.5σ) | 1,095 | 63 | 94.2 | 95.3 | −1.0 (−1.55) |
| YES Over floor (line − 1.5σ) | 793 | 29 | 96.3 | 94.9 | +1.5 (2.30) |
| NO home margin | 787 | 38 | 95.2 | 95.1 | +0.1 (0.17) |
| NO away margin | 753 | 32 | 95.8 | 95.0 | +0.7 (0.79) |

Totals are right-skewed, so a Normal tail is a little generous to the NO Over side and a little stingy to the low-side floor. Split at Dec 1 2025 (k = 1.5 and 2.0, pn ≥ 0.90): the low side is +0.9 pts before (740 legs, 96.5 against 95.6) and +1.0 after (2,144 legs, 96.7 against 95.7). The NO Over shortfall was −3.2 pts before (807 legs, 93.1 against 96.3) and −0.6 after (2,273 legs, 95.6 against 96.2).

**Does an engine correction for that help?** A walk-forward sport × tail-type offset (earlier mean of hit − pn, weight n ÷ (n + 200)), scored on k = 1.5 and 2.0 legs with pn ≥ 0.90:

| Universe | n | Slates | Brier, plain | Brier, with offset | Difference (z) |
|---|---:|---:|---:|---:|---|
| NBA, NHL, NFL, NCAAF, all dates | 10,898 | 196 | 0.04009 | 0.04006 | −0.00003 (−0.48) |
| Same, 2026-27 only | 7,187 | 81 | 0.03795 | 0.03799 | +0.00004 (+0.83) |
| NCAAB | 14,958 | 51 | 0.04127 | 0.04130 | +0.00003 (+1.93) |

By sport in 2026-27 the offset is worse in NBA (z 2.31) and NCAAF (z 1.58) and flat in NFL and NHL (z −0.2 and −0.4). By type it is worse on both margins (z 2.39 each) and flat on both totals. **Rejected.** The skew is real in sign but too small and too unstable for an offset; the usable form is a selection preference, logged as shadow lead S945-2 below.

MLB has no line history in a readable file (only SQLite, which is off limits), so the MLB arm of the blueprint remains untested.

## 4. Specification (shadow only)

### 4.1 Feature definitions

| Field | Definition |
|---|---|
| `mid` | (best bid + best ask) ÷ 2 at the decision quote, last quote at or before start − 30 min |
| `width_c` | (ask − bid) × 100, rounded |
| `unit` | player-game for props; line-family-game for totals, spreads and moneylines |
| `p_leg` | `mid` when `width_c` ≤ 4 and ask ≤ 0.98; otherwise null (not counted as a 90%+ leg) |
| `prot_counts_90` | `*PROT` YES only: true when the `*PROT` ask ≥ 0.96 |
| `twin_mid` | `*PROT` YES only: mid of the standard series twin (ticker with `PROT` stripped) |
| `tail_pn` | team tails without a tight quote: Φ((strike − current line) ÷ σ_wf), σ_wf from earlier dates only, at least 40 games |
| `vet179` | CLA-179 gate result for the leg's sport × class cell. **Tag only** |
| `class_cz` | cumulative Σ(hit − mid) ÷ √Σ mid(1 − mid) for the leg's class, through the previous slate |
| `game_k`, `player_k` | count of ticket legs already on the same game, same player |

### 4.2 Thresholds

| Rule | Value | Evidence |
|---|---|---|
| Leg counts as 90%+ | `p_leg` ≥ 0.90 | 3,332 units: 191 misses against 189.2 expected |
| Safe tier | `p_leg` ≥ 0.94 | calibrated at every ticket size (section 3.5) |
| `*PROT` YES counts as 90%+ | ask ≥ 0.96 | 85 of 85; under 96c missed 12.5–15.5% on five slates |
| Team tail without a quote | `tail_pn` ≥ 0.93 at k ≥ 1.5 (NFL margins k ≥ 1.75, CLA-788) | section 3.7 |
| Class offsets, vetting gate, G715 verdict as accuracy inputs | **not used** | sections 3.1, 3.2 |
| One unit per game | pricing rule only | section 3.5; GB-145 same-game credit 92–96% |
| Same player, two rungs | never | CLA-179: 3.7 times the independent co-miss rate |
| Ceiling rung at its exposure cap | switch player; never a tighter rung | standing rule; top-band ceilings are the weakest core cell |
| NCAAB | never on a Kalshi ticket | standing rule; section 3.3 |
| Dabble | exactly 16 legs | standing rule |
| Class monitor alarm | `class_cz` ≤ −3 → class to HOLD for review | section 3.4 (never reached Dec 3–26) |

### 4.3 Pseudocode

```
for leg in pool:                                  # pregame only
    if leg.sport not in CORE6 or leg.sport == NCAAB: skip
    if leg.width_c > 4 or leg.ask > 0.98:           leg.p = None
    else:                                           leg.p = leg.mid
    if leg.is_prot_yes:
        leg.counts_90 = leg.ask >= 0.96
    elif leg.is_yes_player_prop:
        skip                                        # YES props must be *PROT
    else:
        leg.counts_90 = leg.p is not None and leg.p >= 0.90
    leg.tags = {vet179: gate(cell_history_before_today),   # logged, never used
                class_cz: monitor[leg.cls]}
    if monitor[leg.cls] <= -3: leg.hold = "CLASS_DRIFT"

units = best p per (game, player or line family)
ticket: order by p descending; skip a unit if player_k > 0;
        count game_k > 0 as a pricing warning, not a block;
        if a ceiling rung is at its cap, take a different player
ticket_p = product of p over legs                  # not product of asks
after settlement (holdout-allowed dates only):
    monitor[cls] += (hit - p), variance += p * (1 - p)
```

### 4.4 Prototype

`CLA-945_scripts/cla945_engine_wf_shadow.py` (pure Python, no I/O beyond JSONL in and out, **unexecuted**). The jq programs that produced every table are in `CLA-945_scripts/README.md`.

### 4.5 Shadow-output schema `cla945.booster_engine_wf.v1`

One row per unit per pool build. The row below is an illustrative layout, not a real quote:

```json
{"schema": "cla945.booster_engine_wf.v1", "built_at": "2026-12-30T06:45:00-08:00",
 "slate_date": "2026-12-30", "sport": "nba", "cls": "no_ceiling", "unit": "26DEC30LALBOS|BOSJTATUM0",
 "ticker": "...", "side": "no", "ask": 0.95, "bid": 0.93, "mid": 0.94, "width_c": 2,
 "p_leg": 0.94, "counts_90": true, "tier": "safe", "is_prot_yes": false, "twin_mid": null,
 "tail_pn": null, "vet179": true, "g715": "PASS", "class_cz": -0.30, "hold": null,
 "game_k": 0, "player_k": 0, "outcome": null, "sealed": true}
```

`outcome` is filled only for dates Blaine has unsealed. `vet179` and `g715` are logged so the next pass can score them forward without rebuilding history.

### 4.6 Promotion criteria

Counted on unsealed forward slates, unit level, width ≤ 4c, six core sports.

| Item | Sample | Pass mark | Extra condition |
|---|---|---|---|
| Any engine tag as an admission rule (`vet179`, G715, class shift) | ≥ 1,500 units on ≥ 20 new slates | admitted − rejected (hit − mid) ≥ +1.0 pt, date-clustered t ≥ 3.0 | same sign in both halves; holds on NBA + NHL alone |
| Core team tails on real asks | 150 legs (pass-1 mark) with ≥ 40 each in NBA and NHL | ≥ 141 hits | exact binomial one-sided p ≤ 0.00135 against the mean ask |
| `*PROT` YES at 96c+ | 200 new unique contracts on ≥ 10 slates | ≥ 192 hits | passes with probability 0.94 if the true rate is 97.6%, 0.16 at 94%, 0.02 at 92% |
| Low-side total floor preference (S945-2) | 400 YES Over floors with a tight quote | hit − mid ≥ +1.0 pt, t ≥ 3.0 | and NO Over legs at the same distance not better |
| Class monitor | continuous | `class_cz` ≤ −3 holds the class; ≥ +3 opens a review, never a stake change | |

Nothing here raises a stake. Promotion changes only which legs may fill a ticket, and only after Blaine has seen the forward numbers and said yes.

## 5. Pre-bet and post-mortem audit hooks

Pre-bet (read-only lint on a built ticket):

1. Every leg has `p_leg` not null; ticket probability is the product of `p_leg`, shown beside the product of asks.
2. Every YES player prop is a `*PROT` series; any `*PROT` YES under 96c is flagged "not a 90%+ leg".
3. `player_k` = 0 on every leg; `game_k` > 0 is printed as a multiplier warning.
4. No leg from a class on `CLASS_DRIFT` hold; no NCAAB leg; Dabble slips have exactly 16 legs.
5. No ceiling rung tighter than the safest tracked rung for that player.

Post-mortem (unsealed dates only):

1. Update `class_cz` per class from units, not sides.
2. Classify each miss as priced (class within ±2 of its mid over the last 300 units) or drift.
3. Append the day's `vet179` and G715 tags with outcomes to the shadow file so the section 4.6 samples accumulate.
4. Report ticket clean rate beside the product of mids for the day's built tickets.

## 6. Multiple testing, limits and red-team notes

**Ledger.** This pass ran 218 cells in 11 families (`CLA-945_scripts/multiple_testing_ledger.jsonl`). A two-sided Bonferroni bar at 0.05 is |z| ≈ 3.7. Cells beyond it: the NCAAB vetted-unit contrast (z −5.13) and the vetted one-per-game ticket gaps with NCAAB (z −4.1 and −5.2, same legs). Both point against the engine. No cell in favour of any engine layer reaches 2.5.

**Maya's red-team notes.**

- The tracker covers 22 slates in one month and three market families. "The mid is calibrated" is established for NBA props, NHL points NO and NCAAB lines, not for NFL, NCAAF or MLB legs, and not for `*PROT` quotes.
- Units take the highest mid per player-game. That selection is made before the game, but it means the unit tables describe the safest rung, not every rung.
- Synthetic tickets have no fills. Return at the product of asks is an upper bound; CLA-798 and CLA-884 measured real RFQ fills well under it.
- The placed panel is our own selection, includes in-play placements, and holds `*PROT` on five slates only. The 96c result is 85 contracts.
- The vetted-gate reversal is strongest in NCAAB, where thin books make a short track record noisiest. On NBA + NHL the honest statement is "no effect", not "harmful".
- Clustered z with few slates or few misses overstates (the team-tail z of 2.24 against a binomial p of 0.11 is the example in this report).
- The line-relative tail panel uses DraftKings lines, not Kalshi quotes, and its NFL "open" is often a season-ahead line (CLA-754).
- `python3` did not run. The prototype has not been executed and its numbers are not the source of any table.

**Sora's contrarian items** (for `research/dreamer/CONTRARIAN_BACKLOG.md`; none tested beyond what is stated):

- **S945-1, gate-as-thermometer.** If a short class record reverses, the same statistic may time *when to stop trusting a class*, not when to start. Test as a variance alarm on forward slates only.
- **S945-2, low-side total floors.** YES Over at line − 1.5σ ran +0.9 and +1.0 pts over the Normal tail in two separate periods. Needs tight Kalshi quotes on core totals, which the tracker does not log yet.
- **S945-3, top-band ceilings.** NBA NO ceilings at a 96–98.5c mid were the only core cell under its mid (17 misses against 12.2). A hazard-style model of breakout games on that band is the one place a right-tail feature could still matter.

**By the brief's priorities.**

| Priority | What this pass adds |
|---|---|
| Protected star floors | 96c floor holds on every slate available (85 of 85); the under-96c leak is steady across five slates; twin mid halves the gap |
| Right-tail breakouts | Top-band NBA ceilings are the weakest core cell; totals are right-skewed by about 1 pt at 1.5σ |
| Independent tail-total and spread boosters | Line-relative picks calibrated in all seven sport-season cells; 79 of 82 on real asks, not yet significant |
| Dabble 16-leg accuracy | 16 Kalshi-priced legs: 39.8% clean at 90c+, 48.9% with a 94c floor; engine gates do not help |
| Combo multiplier efficiency | The floor trades multiple for hit rate; on NBA + NHL no policy beats the baseline return per dollar |
| Pre-bet and post-mortem auditing | Sequential class monitor specified and back-run; lint list in section 5 |

## 7. Reproducibility

Folder `research/claude_architect/reports/CLA-945_scripts/`:

| File | What |
|---|---|
| `README.md` | every jq program, in order, with the inputs it reads |
| `wf945_sides.jsonl` | 11,280 tracker sides with walk-forward gate flags and shifted forecasts |
| `u945.jsonl` | 3,332 units with walk-forward gate flags |
| `tk945.jsonl` | 6,357 synthetic tickets for 5 policies × 5 sizes × 2 universes |
| `cla945_engine_wf_shadow.py` | shadow layer (unexecuted) |
| `multiple_testing_ledger.jsonl` | families and cell counts |

Inputs reused, unmodified: `CLA-781_scripts/g781.jsonl`, `CLA-938_scripts/u938.jsonl`, `CLA-792_scripts/P4_placed.jsonl`, `CLA-788_scripts/bl788.jsonl`. Sibling extracts get deleted between sessions; if any is gone, its own README rebuilds it from `research/forward_tracker/log.jsonl`, `results.jsonl` and `research/loss_autopsy/legs_all.jsonl`.
