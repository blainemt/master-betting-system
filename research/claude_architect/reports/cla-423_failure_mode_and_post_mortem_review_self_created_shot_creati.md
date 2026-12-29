# CLA-423 — Failure-mode and post-mortem review: self-created shot creation and efficiency (catalog NBA-07)

Claude Architect, Worker 2. Written 2026-12-27, about 10 PM PT. Research only: no bets, no RFQs, no production edits, no SQLite. Games from 2026-12-27 onward were not opened; the newest graded game is Dec 26.

Scripts, extracts and programs as run: `research/claude_architect/reports/CLA-423_scripts/` (see its `README.md`). Every number below came from inline `jq`. The Python port `cla423_postmortem.py` was written to the same definitions but **was never executed**, because `python3` needed approval in this runner.

---

## 0. Bottom line

1. **Self-created shot creation is not why our NBA legs failed.** This is the fifth brief on NBA-07, and it reaches the same answer from the post-mortem side. Creation band adds nothing once the scoring cushion is known. Floor misses come from lost minutes or lost shot volume, not from failed self-created shots. Ceiling breakouts come from shot volume (1.4 to 1.6 times the player's usual field-goal attempts) with an unchanged self-created share (0.91 to 1.05 times usual).
2. **The real failure is thin-cushion points floors bought at 85c to 89c, mostly on Protected tickets in late December.** The 301 unique YES points floors placed with an SD cushion under 1.5 hit 78.4% against an 84.7c average ask, a gap of −6.3 ± 3.2 points over 21 date clusters (t ≈ −2.0). The 36 placed floors with a cushion of 1.5 or more hit 94.4% against 91.1c. The 150 Protected points floors hit 76.0% against 86.8c (−10.8 ± 6.1, but only 6 slates).
3. **The gap is not a stable property of the cushion.** Before December, thin-cushion floors were priced correctly (56 legs, about +0.3 points). Priced legs we did not place, at the same cushion and asks, ran −1.9 ± 1.7. On the ask, the Brier score beats any cushion-based cap: 0.1645 against 0.1706 for `min(ask, class rate)`. The cushion **sorts** legs and should not be used as a **probability**.
4. **Ticket rescues are rare and fragile.** 337 of 561 settled tickets carried a points or threes leg. Seven of those were held to a full win. Only 10 lost to exactly one points or threes leg. The best gate (veto YES points floors with a cushion under 1.5) touches 188 tickets. None of those 188 won, so the gate costs no winners. Dropping the flagged legs turns 4 losers into winners. Nearly all of the $117 P&L improvement on priced tickets comes from **one** 19-leg $1.50 ticket.
5. **Supply is the binding limit.** Across 23 tracker slates (Dec 3 to 25), only 57 priced YES points floors had a cushion of 1.5 or more, about 2.5 per slate. A thin-cushion veto has to come with a different-player switch to threes, rebounds or assists floors, or with shorter tickets. Dropping to a tighter rung on the same player is not an option.
6. **"Passed winners" are priced, not missed.** The placed threes floors with a cushion of 1.5 or more went 59 for 59 against a 90.2c ask, which looks like a lead. But the unplaced tracker universe at the same cushion hit 92.3% against 89.9c (+2.4 ± 3.8, 65 legs). Do not chase it. Points NO 30+ ceilings ran +6.7 ± 2.8, but player NO ceilings are banned on live tickets, so that result is a research note only.

**Recommendation:** add a shadow-only pre-bet lint, `THIN_CUSHION` (section 7). It flags YES points floors with a cushion under 1.5 SD and proposes a different-player switch. It does not change any leg probability. It is promotable only on the forward test in section 8 (t ≥ 3.0, sealed Dec 27+ holdout). Nothing here is ready for live use.

---

## 1. Data and definitions

| Source | What it gives | Rows used |
|---|---|---|
| `CLA-305_scripts/ticket_legs_rung.jsonl` | Every real Kalshi ticket-leg Oct 16 to Dec 26: ticket, stake, ask paid, leg outcome `y`, Protected flag | 18,202 rows; 561 tickets |
| `CLA-234_scripts/pg234.jsonl` | ESPN NBA player-game box with self-created attempts (`sca`), unassisted/assisted makes, minutes, FGA, threes (2026-27, 49 dates, Oct 20 to Dec 25; missing Nov 18 to 30, Dec 22, 23, 26) | 7,578 |
| `CLA-234_scripts/feat234.jsonl` | As-of creation band (`high`/`mid`/`low` self-created attempt share, fixed cuts 0.227 / 0.340), `star` (high band and 20+ ppg), self-created eFG | 7,578 |
| `CLA-234_scripts/legs234.jsonl` | Tracker-priced graded points legs Dec 3 to 25 (bid, ask), mostly unplaced | 3,753 |
| `research/forward_tracker/log.jsonl` + `results.jsonl` | Last pre-tip threes quote per leg, finalized result (tips before Dec 27) | 3,736 graded |
| `CLA-088_scripts/legs_u.jsonl` | Graded Dabble legs | 235 NBA points/threes |

**Unique placed legs.** There are 982 points legs and 1,022 threes legs (one per ticker and side). Player-name join: 2,218 of 2,268 matched. The other 50 are Kalshi tokens that end in a position code. 1,878 have 8+ earlier games and so a cushion; 1,573 have a box line.

**Cushion (exact feature).** For a leg on slate date D at rung `th`, take the player's last 20 on-disk games before D. Let `pm` be the mean and `ps` the sample SD of points (or threes made):

```
z_yes = (pm - th + 0.5) / max(ps, 0.30 * pm, 0.30)
z_no  = (th - 0.5 - pm) / max(ps, 0.30 * pm, 0.30)
```

The cushion is null under 8 games. This is the CLA-329 classifier, with a 0.30 floor added for low-volume threes shooters.

**Miss mechanism (post-mortem only, where the box exists).** `minutes` if minutes < 0.75 × last-20 mean minutes. Otherwise `volume` if FGA < 0.75 × last-20 mean FGA. Otherwise `efficiency`.

**Statistics.** Gap = hit rate − mean ask, in percentage points. ± is a date-clustered standard error. Brier is computed against the ask unless stated otherwise. All rates are realised settlement outcomes. Cash-outs are not counted as wins: `y` is the leg result, and a ticket "win" means every leg hit.

---

## 2. Where the placed legs failed

### 2.1 By family, side and protection (unique legs, all dates)

| Family | Side | Protected | n | Hit % | Ask c | Gap | Brier (ask) |
|---|---|---|---:|---:|---:|---:|---:|
| points | YES | yes | 150 | 76.0 | 86.8 | **−10.8 ± 6.1** (6 slates) | 0.1883 |
| points | YES | no | 278 | 82.7 | 82.2 | +0.5 | 0.1366 |
| points | NO | no | 554 | 88.6 | 87.6 | +1.1 | 0.0983 |
| threes | YES | yes | 128 | 86.7 | 87.8 | −1.0 | 0.1097 |
| threes | YES | no | 376 | 83.5 | 83.3 | +0.2 | 0.1309 |
| threes | NO | no | 518 | 90.0 | 89.6 | +0.3 | 0.0853 |

The one clearly bad cell is Protected points floors. Its six slates are Nov 10, Dec 21, 22, 23, 25 and 26. Dec 21 (66 legs, 49 hit) and Dec 26 (40 legs, 34 hit, $879 of ticket stake exposed) carry most of the weight. Without Dec 21 the gap is −10.4 ± 6.4 on 84 legs.

### 2.2 Points floors by SD cushion

| Cushion | n | Hit % | Ask c | Gap |
|---|---:|---:|---:|---:|
| < 0.5 | 55 | 80.0 | 77.6 | +2.4 |
| 0.5 to 1.0 | 115 | 73.9 | 84.7 | −10.8 |
| 1.0 to 1.5 | 131 | 81.7 | 87.8 | −6.1 |
| 1.5 to 2.0 | 36 | 94.4 | 91.1 | +3.3 |
| 2.0+ | 0 | — | — | — |
| no history | 91 | 81.3 | 78.0 | +3.3 |

Pooled, a cushion under 1.5 gives 301 legs at 78.4% against 84.7c (−6.3 ± 3.2, 21 dates, Brier 0.1693). A cushion of 1.5 or more gives 36 legs at 94.4% against 91.1c (+3.3 ± 4.3, Brier 0.0548). **No placed points floor ever had a cushion of 2.0 or more.** The pool keeps one rung per player with the ask capped near 96c, so no anchor-grade points quote exists (the same trap CLA-329 found).

The pattern does not depend on protection:

| Dec 1 to 26, cushion < 1.5 | n | Hit % | Ask c | Gap |
|---|---:|---:|---:|---:|
| Protected | 124 | 75.8 | 86.8 | −11.0 ± 6.6 (5 slates) |
| Standard | 121 | 80.2 | 84.9 | −4.7 ± 2.6 (13 slates) |
| Standard, ask 85 to 95c | 77 | 84.4 | 89.1 | −4.7 ± 3.4 |
| Protected, ask 85 to 95c | 89 | 80.9 | 89.0 | −8.1 ± 5.3 |

Other cuts:

- **Role lock** (minutes ≥ 24 and starter share ≥ 0.8). With a cushion under 1.5: locked 201 legs, −6.5 ± 3.2; unlocked 100 legs, −6.1 ± 4.7. The role lock does not rescue a thin cushion.
- **By rung.** 5+: 103 legs, 72.8% against 81.3c (−8.5 ± 6.2). 10+: 200 legs, 83.5% against 85.1c (−1.6 ± 1.9). 15+: 77 legs, 80.5% against 85.1c. 20+: 33 legs, 87.9% against 85.2c. A 5+ floor priced near 81c means a low-volume player, so the 5+ rung is a thin-cushion proxy.

### 2.3 Creation band adds nothing once the cushion is fixed

YES points floors (unique legs with a band):

| Band | Cushion | n | Hit % | Ask c | Gap |
|---|---|---:|---:|---:|---:|
| high | < 1.0 | 62 | 82.3 | 84.8 | −2.5 ± 2.1 |
| high | 1.0 to 1.5 | 83 | 81.9 | 89.4 | −7.5 ± 4.3 |
| high | 1.5+ | 24 | 91.7 | 91.2 | +0.5 |
| mid | < 1.0 | 56 | 76.8 | 83.8 | −7.0 ± 7.9 |
| mid | 1.0 to 1.5 | 31 | 80.6 | 86.9 | −6.3 ± 7.6 |
| mid | 1.5+ | 8 | 100 | 92.9 | +7.1 |
| low | < 1.0 | 51 | 66.7 | 77.9 | −11.2 ± 6.2 |
| low | 1.0 to 1.5 | 17 | 82.4 | 81.1 | +1.2 |
| low | 1.5+ | 4 | 100 | 87.5 | +12.5 |

- No band cell reaches 2 SE in a direction that holds across cushion strata. The low-band, sub-1.0 cell (−11.2 ± 6.2) is the largest and is 1.8 SE.
- Star creators against non-stars: −4.6 ± 5.0 (92 legs) against −3.2 ± 2.6 (336 legs).
- This matches CLA-144, CLA-145, CLA-234, CLA-329 and CLA-330: creation share is a scoring-level proxy, and the scoring level is already in the cushion and in the ask.

### 2.4 Miss mechanism: opportunity, not shot-making

YES points floors with a box line:

| Mechanism | Misses (51) | Hits (198) | Miss share | Hit share |
|---|---:|---:|---:|---:|
| minutes lost (< 0.75 × mean) | 13 | 8 | 25% | 4% |
| shot volume lost (FGA < 0.75 × mean) | 19 | 14 | 37% | 7% |
| normal opportunity ("efficiency") | 19 | 176 | 37% | 89% |

- Missed floors played 0.88 × their usual minutes and took 0.69 × their usual FGA. Hits played 1.07 × and 1.16 ×.
- High-band misses split 6 minutes, 4 volume, 8 efficiency, falling 3.9 points short on average. Low-band misses split 5 / 5 / 4, falling 2.6 short. There is no sign that high creators fail through cold self-created shooting more than others.
- 27 more misses have no box line (Dec 22, 23, 26 and Nov 18 to 30 are not on disk).

The 63% of misses that are opportunity losses cannot be predicted from as-of creation data. CLA-145 found that 90%+ floor misses for high creators are mostly lost minutes. CLA-412 found that the NFL share drop is unpredictable. Injury and rotation news is the only lever, and the injury timing work (CLA-114) already covers it.

### 2.5 Ceiling breakouts (NO side, research only)

| Points NO cut | n | Hit % | Ask c | Gap |
|---|---:|---:|---:|---:|
| band high | 199 | 91.0 | 86.2 | +4.8 ± 2.5 |
| band mid | 141 | 83.0 | 88.3 | −5.3 ± 3.3 |
| band low | 173 | 90.2 | 89.0 | +1.2 ± 2.6 |
| rung 30+ | 105 | 94.3 | 87.6 | +6.7 ± 2.8 |
| rung 30+, star creators | 59 | 93.2 | 85.7 | +7.5 ± 4.2 |
| rung 20 to 25 | 311 | 88.1 | 88.3 | −0.2 |

- Breakout misses took 1.37 to 1.59 × their usual FGA, with a self-created share of 0.91 to 1.05 × usual. The breakout is about how many shots a player gets, not who creates them.
- The band signs flip between mid and high, which is what noise looks like.
- The 30+ result agrees with CLA-145 and CLA-234, where high rungs priced too low for the NO side. But **player NO ceilings are banned on live tickets**, so this goes nowhere. Logged as a watch item.

### 2.6 Threes floors

| Cut | n | Hit % | Ask c | Gap |
|---|---:|---:|---:|---:|
| Placed YES, cushion < 1.5 | 336 | 83.0 | 84.5 | −1.5 ± 2.1 |
| Placed YES, cushion 1.5+ | 59 | **100** | 90.2 | +9.8 ± 3.1 (16 slates; 14/14 before December, 45/45 in December) |
| Unplaced tracker YES, cushion 1.5+, ask ≥ 80c | 65 | 92.3 | 89.9 | +2.4 ± 3.8 (early half 88.6 vs 88.9; late half 96.7 vs 91.1) |
| Unplaced tracker YES, cushion < 1.5, ask ≥ 80c | 572 | 86.9 | 86.2 | +0.7 ± 0.9 |

Unplaced tracker threes YES by cushion: under 1.0, 77.3% against 77.5c (638 legs); 1.0 to 1.5, 86.3% against 85.3c (408); 1.5 to 2.0, 91.4% against 89.5c (58); 2.0+, 8 of 8 against 90.8c. The market prices the cushion. The 59-for-59 run on placed legs is selection plus luck.

---

## 3. Ticket post-mortem

### 3.1 Counts

| Quantity | Count |
|---|---:|
| Settled tickets (Oct 16 to Dec 26) | 561 |
| Held to a full win (no missed leg) | 10 |
| Carried at least one points or threes leg | 337 |
| … of which won | 7 |
| Lost with at least one points/threes miss | 238 |
| Lost **only** to points/threes legs | 26 |
| … only to points legs | 10 |
| Lost to exactly one points/threes leg (no other miss) | 10 (8 points, 2 threes) |

Leg counts on tickets with these legs: 4 had 5 or fewer legs, 12 had 6 to 10, 65 had 11 to 20, and 256 had 21 or more. Of the 561 tickets, 40 lost by exactly one leg. A typical loser missed 3 to 7 legs, so no single-family rule rescues most tickets.

### 3.2 The 10 single-miss tickets lost to this family

| Ticket | Slate | Legs | Stake | Missed leg | Ask | Cushion | Mechanism |
|---|---|---:|---:|---|---:|---:|---|
| S2026JV4HM | Oct 30 | 14 | $4.63 | F. VanVleet threes NO 3 | 0.60 | n/a | efficiency |
| S2026BYRNS | Oct 31 | 12 | $1.39 | A. Thompson points 10+ | 0.89 | n/a | volume |
| S20265IYBZ | Oct 31 | 19 | $1.38 | P. Achiuwa points 10+ | 0.70 | n/a | volume |
| S2026YHFPP | Oct 31 | 21 | $1.38 | P. Achiuwa points 10+ | 0.70 | n/a | volume |
| S2026JROHH | Dec 1 | 6 | $1.01 | B. Adebayo points 10+ | 0.92 | 0.88 | volume |
| S2026X6W7H | Dec 1 | 6 | $1.01 | A. Dosunmu points 10+ | 0.91 | 1.30 | efficiency |
| S2026RBMQO | Dec 10 | 15 | $1.05 | A. Simons threes 1+ | 0.83 | 0.77 | efficiency |
| S2026TBP4X | Dec 16 | 19 | $2.50 | N. Marshall points NO 15 | 0.87 | 0.86 | efficiency |
| S2026Q4YEA | Dec 25 | 5 | **$24.99** | B. Stirtz points 5+ | unpriced | 0.83 | efficiency |
| S2026YFZBU | Dec 25 | 19 | $1.50 | B. Stirtz *PROT points 5+ | 0.80 | 0.83 | efficiency |

- Every single-miss loss with a known cushion had a cushion under 1.5.
- The largest dollar loss here, Q4YEA ($24.99), was a 5-leg ticket. It carried three thin-cushion points floors: Podziemski 10+ at 1.16, Stirtz 5+ at 0.83 and Maxey 20+ at 0.70. Its ledger row has no asks, so its multiplier is unknown.
- The October rows have no cushion, because fewer than 8 earlier games were on disk.

### 3.3 Two-sided gate counterfactuals (`p_rules_tickets.jsonl`)

"Drop" removes the vetoed legs (shorter ticket, lower multiplier). "Replace" assumes a substitute leg at the same ask that hits with q = 0.91, which is optimistic given the supply in section 4. P&L uses fully priced touched tickets only, ignores fees and maker haircut, and uses the ask product as the multiplier.

| Gate | Tickets touched | Ticket-leg rows vetoed | … that missed | Winners lost | Tickets rescued by drop | Expected wins (replace, q 0.91) | P&L actual | P&L drop | P&L replace |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| R1a: YES points, cushion < 1.5 | 188 | 662 | 135 | **0** | 4 | 13.48 (vs 10) | −$284.09 | −$166.80 | −$151.07 |
| R1b: YES points + threes, cushion < 1.5 | 235 | 1,268 | 241 | 1 | 6 | 13.92 | −$372.67 | −$292.89 | −$251.27 |
| R1c: Protected YES points, cushion < 1.5 | 85 | 349 | 69 | 0 | 1 | 10.91 | −$159.37 | −$44.86 | −$29.12 |
| R1d: YES points, cushion < 1.0 | 139 | 385 | 84 | 0 | 3 | 12.65 | −$208.47 | −$92.57 | −$76.84 |
| R2: NO points, cushion < 1.0 (moot: NO ceilings banned) | 104 | 177 | 26 | 3 | 1 | 10.56 | −$156.69 | −$131.93 | −$130.52 |
| R4: low band, YES points, cushion < 1.0 | 72 | 99 | 37 | 0 | 0 | 10.00 | −$105.42 | −$105.42 | −$105.42 |
| R5: high band, YES points, cushion < 1.5 | 130 | 315 | 55 | 0 | 1 | 10.91 | −$205.85 | −$204.45 | −$204.45 |

Reading the table:

- **R1a is the only gate worth carrying forward.** It loses no winner and rescues 4 tickets by drop: JROHH, X6W7H, Q4YEA and YFZBU. But $114.50 of its $117.29 drop improvement is YFZBU alone: dropping its one Stirtz leg cuts a $1.50 ticket's multiplier from about 95x to about 76x, and the ticket would have paid out. JROHH and X6W7H add about $1.40 each (a $1 loss turned into about $0.37 profit), and Q4YEA is unpriced. With one ticket carrying the dollar result, the P&L figure is anecdote, not evidence.
- Gates keyed on creation band (R4, R5) rescue nothing beyond what the cushion already does. R5 rescues only YFZBU-type tickets, because Stirtz is in the mid band. R4 rescues nothing.
- Adding threes (R1b) costs a real winner and adds vetoes at a 19% miss rate that the market already prices (section 2.6).

---

## 4. Passed winners and replacement supply

| Unplaced tracker pool (Dec 3 to 25) | n | Hit % | Ask c | Gap |
|---|---:|---:|---:|---:|
| YES points, cushion < 1.0 | 820 | 75.2 | 78.3 | −3.1 |
| YES points, cushion 1.0 to 1.5 | 321 | 84.4 | 86.0 | −1.6 |
| YES points, cushion 1.0 to 1.5, ask 88 to 95c | 138 | 86.2 | 90.7 | −4.5 |
| YES points, cushion < 1.5, ask 85 to 95c | 353 | 86.7 | 88.6 | −1.9 ± 1.7 |
| … and quote width ≤ 3c | 295 | 86.1 | 88.5 | −2.4 ± 1.8 |
| YES points, cushion 1.5 to 2.0 | 55 | 90.9 | 88.6 | +2.3 |
| YES points, cushion ≥ 1.5 (all) | 57 | 91.2 | 88.6 | +2.6 ± 4.4 |
| YES points, cushion ≥ 2.0 | 2 | 100 | 90.5 | — |

- **Two-sided reading.** Passed thick-cushion floors did hit slightly above their ask, but only 57 existed in 23 slates. The thin-cushion legs we placed ran about 4 to 5 points worse than the thin-cushion legs we passed at the same asks (−6.3 against −1.9). That difference is selection noise or an artifact of the December cluster. The data do not show a pricing error the cushion can exploit.
- **Supply.** At about 2.5 thick-cushion points floors per slate, an R1a veto on a 40-leg wave cannot be filled with points floors. The switch list has to draw on other families (threes, rebounds, assists floors where the existing gates allow) or shorten the tickets. Shorter tickets raise ticket hit rates but lower multipliers, which conflicts with Blaine's ladders.
- **Dabble (16-leg slips).** The Dabble graded table has only 39 NBA points legs and 196 threes legs. Threes legs by cushion against the Dabble line: cushion below 0 (last-20 mean on the wrong side of the line) 7 of 19 (36.8%); 0 to 0.25, 61.8% (34); 0.25 to 0.5, 60.5% (38); 0.5+, 67.6% (34). Points: too few to read (n 3 to 9 per cell). The only actionable Dabble item is a lint: **never take a "more" threes leg whose last-20 mean is below the line.** It is based on 19 legs, so it is a review flag, not a rule. Dabble stays at exactly 16 legs; a flagged leg is swapped, never dropped.

---

## 5. Calibration and walk-forward

**Chronological split (YES points, cushion < 1.5).**

| Period | Cushion | n | Hit % | Ask c | Gap |
|---|---|---:|---:|---:|---:|
| Oct 21 to Nov 30 | < 1.0 | 35 | 77.1 | 75.9 | +1.2 ± 10.2 |
| Oct 21 to Nov 30 | 1.0 to 1.5 | 21 | 85.7 | 86.6 | −0.9 ± 4.0 |
| Dec 1 to 26 | < 1.0 | 135 | 75.6 | 84.1 | −8.6 ± 4.1 |
| Dec 1 to 26 | 1.0 to 1.5 | 110 | 80.9 | 88.0 | −7.1 ± 3.8 |
| Dec 1 to 15 | < 1.5 | 57 | 73.7 | 82.4 | −8.7 ± 4.4 |
| Dec 16 to 26 | < 1.5 | 188 | 79.3 | 86.9 | −7.6 ± 4.6 |

The gap appears in December and holds in both halves of December, but each half is only 1.7 to 2.0 SE. In October and November it was zero. The leg mix changed in December: Protected series from Dec 21, more 5+ rungs, and asks about 6c higher at the same cushion. A December-only effect cannot be told apart from that change in mix.

**Brier, December YES points with a cushion (n = 266):**

| Probability used | Brier |
|---|---:|
| Ask | **0.1645** |
| min(ask, CLA-329 class rate) | 0.1706 |
| CLA-329 class rate only (0.655 / 0.877 / 0.964) | 0.1717 |

The class rates were fixed by CLA-329 before this check and are not refitted on these legs. Even in the month where the thin-cushion gap is largest, the ask is the better probability. **The ask (or tight mid) stays the leg probability, and the cushion is a selection label.** This matches the standing finding "min(model, mid) holds / mid is the leg probability" (CLA-184, CLA-274).

**Calibration, cushion ≥ 1.5 placed points floors:** 34 of 36 hit (94.4%) against 91.1c, Brier 0.0548. With 36 legs the 95% interval is roughly 81% to 99%.

**Multiple-testing ledger entry for this brief:** 7 ticket gates, about 40 leg-level cells (band × cushion, rung, role, protection, period, NO band and rung, threes cushion, Dabble cushion), and 3 Brier arms. None reaches a forward t of 3.0. The strongest raw cell, placed threes floors with a cushion of 1.5 or more (+9.8 ± 3.1, t 3.2), fails its unplaced replication (+2.4 ± 3.8). It is in-sample, so it does not count as forward evidence.

---

## 6. Failure-mode catalogue (what to fix)

| # | Failure mode | Evidence | Fix | Status |
|---|---|---|---|---|
| F1 | Thin-cushion YES points floors bought at 85c to 92c | 301 legs, −6.3 ± 3.2; every single-miss loss with a known cushion had a cushion < 1.5 | `THIN_CUSHION` lint plus a different-player switch (section 7) | shadow |
| F2 | Low-ask 5+ floors on low-volume players | 103 legs, 72.8% against 81.3c | Covered by F1 (5+ rungs on sub-15 ppg players have a cushion < 1.0). Also consistent with the *PROT YES 96c+ rule (CLA-276, CLA-394), which, per CLA-394, blocks most of these on Protected tickets once its G1 gate is on (scheduled Dec 28) | existing gate |
| F3 | One Protected slate drives the Protected loss (Dec 21: 66 legs, 17 misses, 13 of them minutes or volume) | Dec 21 alone 49 of 66, 74.2% against 85.6c, −11.4 points | Slate-level concentration cap (CLA-329/CLA-305 already flag one points leg on 59% of a wave's dollars) | existing proposals |
| F4 | Opportunity loss (minutes, FGA) causes 63% of floor misses | Misses 0.88× minutes and 0.69× FGA, against 1.07× and 1.16× for hits | Not predictable from creation data. Keep the injury/rotation check before placement (Kalshi lags ESPN 10 to 20 minutes, CLA-114) | process |
| F5 | Ceiling breakouts are FGA spikes, not creation | NO misses 1.37× to 1.59× FGA, 0.91× to 1.05× self-created share | None (NO ceilings banned) | closed |
| F6 | Creation band or star flag as a selector | No stable cell across cushion strata; R4 and R5 rescue nothing | **Retire NBA-07 as a selector.** Keep only as an annotation | closed |
| F7 | Unpriced ledger rows hide the largest loss | Q4YEA $24.99 had no asks recorded | Placement audit must write asks for every leg. Rows with missing asks give a phantom ask product of 1 (see loss-autopsy traps) | audit |

---

## 7. Implementable spec: `THIN_CUSHION` pre-bet lint (shadow only)

**Inputs.** The slate's candidate legs (pool or receipts: `ticker`, `side`, `ask`, `bid`) and a player-game history file in the `pg234` layout, built only from games before the slate date.

**Per-leg feature (exact).** The cushion `z` as in section 1, computed on points for `KXNBAPTS*` and on threes made for `KXNBA3PT*`.

**Gate (points YES floors only; threes stay annotation-only).**

```
if series in {KXNBAPTS, KXNBAPTSPROT} and side == yes:
    if games_before < 8:                gate = NO_HISTORY      (no action)
    elif z < 1.5:                       gate = THIN_CUSHION    (propose switch)
    else:                               gate = PASS
elif side == no and player prop:        gate = NOT_FLOOR_SIDE  (already banned live)
else:                                   gate = PASS
```

**Switch rule (respects standing orders).**

1. Never replace a THIN_CUSHION leg with a tighter rung on the same player.
2. Candidates: Protected (`*PROT`) YES floors on a **different** player, any family the existing gates allow, with ask ≥ 0.96 where the *PROT 96c rule applies. For points floors the candidate also needs z ≥ 1.5. The candidate must not already be in the wave at its exposure cap, and must not be in the same game as another leg on the ticket beyond the existing same-game caps.
3. Rank candidates by mid (tight-width quotes only, width ≤ 5c), not by cushion and not by model edge.
4. If no candidate exists, flag the ticket `SHORTEN_OR_KEEP` for Blaine. Do not silently drop a leg: that changes the multiplier Blaine asked for.

**Prototype.** `CLA-423_scripts/cla423_postmortem.py` provides `tag_leg`, `attribute_miss` and `ticket_counterfactual`. It was not executed. Parity targets are in the scripts README.

**Shadow output schema `cla423.nba07.pm.v1` (one JSON line per leg):**

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `"cla423.nba07.pm.v1"` |
| `ticker`, `side`, `slate_date`, `family`, `protected`, `rung`, `ask` | | leg identity and quote |
| `matched`, `n_games` | bool, int | history join and number of earlier games |
| `pm20`, `ps20`, `min20`, `fga20` | float | last-20 means and SD (before the slate) |
| `z` | float or null | SD cushion |
| `gate` | str | `PASS`, `THIN_CUSHION`, `NO_HISTORY`, `NOT_FLOOR_SIDE` |
| `note` | str or null | switch instruction |
| `result` | 0/1 or null | filled at settlement only (post-mortem pass) |
| `mechanism` | str or null | `minutes`, `volume`, `efficiency` or `nobox` (post-mortem pass) |

**Post-mortem pass (daily, after settlement).** For each settled ticket, join its legs to the shadow rows. Fill `result` and `mechanism`. Emit `ticket_counterfactual` for the THIN_CUSHION set with q equal to the realised hit rate of that day's PASS legs, not a constant. Append one ledger row per day: date, flagged legs, flagged misses, flagged hits, rescued tickets, winners that would have been lost.

---

## 8. Promotion criteria (all required; none met today)

1. **Forward only.** Count from the Dec 27 slate onward, on the sealed holdout. No refit of the 1.5 cut.
2. **Leg level.** On at least 150 flagged THIN_CUSHION YES points legs over at least 15 slates, the date-clustered gap (hit − ask) must be ≤ −4 points with t ≤ −3.0. PASS legs over the same slates must not show the same gap (difference t ≥ 3.0).
3. **Brier.** Not required to beat the ask. The gate is a selection rule. But switched-in legs must show Brier no worse than the legs they replaced, at matched ask.
4. **Ticket level.** Zero winners lost per 100 flagged tickets, or fewer than 1 in expectation. Rescued tickets must come from at least 5 distinct slates. No single ticket may supply more than 30% of the dollar improvement (today one ticket supplies 98%).
5. **Supply.** The switch list fills at least 70% of flags on the same slate with a legal different-player leg.
6. **Review.** Blaine sees the forward table and says yes before anything touches the placer, the pool builder or Dabble slips.

**Kill criteria.** After 100 flagged legs, if the forward gap is within ±2 points of zero, retire the gate and close NBA-07 for points floors.

---

## 9. What this brief did not do

- No Dec 27+ outcome was read. The Dec 26 points and threes legs have outcomes from the ticket ledger but no box line (Dec 26 summaries are not on disk), so their mechanism is `nobox`.
- PRA and assist legs were out of scope: the `pg234` box lacks rebounds and assists. CLA-330 covers assist floors (star creators' assist floors are a separate shadow lead, F3 there).
- NCAAB was not reviewed. NCAAB legs are retired from live tickets, and there are no NCAAB self-creation extracts.
- The Python port did not run. Any reuse must first match the golden values in `CLA-423_scripts/README.md`.
