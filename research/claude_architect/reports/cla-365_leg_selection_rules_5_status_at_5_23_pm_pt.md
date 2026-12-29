# CLA-365 — Leg-Selection Rules from "§5. Status at 5:23 PM PT" (GB-145 follow-through)

**Author:** Claude Architect, Worker 7 · **Written:** Sun Dec 27 2026, 20:04–20:45 PT · **Status:** research / spec only.

No database opened (no `master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`, nor `odds_hist.db`). No order, RFQ, production-code edit, daemon action, commit or push. Nothing here goes into a live ticket or a Dabble slip until Blaine has seen it and said yes. The **research-only hold of Dec 27, 12:36 PM PT** applies.

**Holdout.** No result for a game dated Dec 27, 2026 or later was opened. Every measured number below comes from games on or before Dec 26.

**Runner note.** `python3` needed approval in this runner and was not used. Every number comes from single-line inline `jq` over JSONL extracts already on disk. The Python in §7 is an **unexecuted** spec. Extracts and programs are in `research/claude_architect/reports/CLA-365_scripts/` (README there).

**Evidence tags.** **[M]** measured in this run · **[R]** taken from a named repo report · **[S]** spec or design proposal · **[U]** unverified.

---

## 0. Bottom line

1. **What the topic is.** §5 of `research/discovery/all_sport_booster_universe.md` (GB-145, Dec 26) is a status note. At 5:23 PM PT it said eight follow-up studies had been queued: CLA-072 (multiplier mechanics), CLA-073 to CLA-078 (six booster briefs) and Freebuff FBQ-821. This report follows each one through, says which claims survived later work and a fresh pre-Dec-27 test, and turns what survived into one set of leg rules. All eight were delivered on Dec 26 between 5:42 and 5:57 PM PT (FBQ-821 later the same day). None produced a promotable rule. Their output is a **veto and construction rulebook**, not a new edge.
2. **Use the mid/ask as the leg probability; the rules are about which legs to admit, not how to re-price them.** A walk-forward class × band offset fitted on earlier days made the Brier score **worse** than the plain ask on 2,554 placed legs: 0.1142 vs 0.1138, 5 of 12 test days better [M]. That matches CLA-184, CLA-273 and CLA-274 [R].
3. **`*PROT` YES under 96¢ is still the weakest class on placed tickets.** 90–95¢: hit **85.7% vs ask 92.5%** (119 legs, 15 games, gap −6.8 pp, game-clustered SE 4.2). Under 90¢: 76.1% vs 82.8% (184 legs) [M]. That agrees with CLA-078 (84.6% on 188 legs), CLA-296 and CLA-359 (forward z −2.8) [R]. Caveat: 253 of the 303 placed `*PROT` legs are from Dec 21. Rule K2 keeps `*PROT` YES at **ask ≥ 96¢ and mid ≥ 95.5¢**.
4. **Independent team-level tail legs held up.** NO extreme Overs, YES Over floors and team-total floors at 85–95¢, NCAAB excluded: **93.1% vs 89.5%** (144 legs, 50 games, +3.6 ± 2.5 pp) [M]. NBA carries it (+6.0 ± 3.3, n = 77). NHL ran the other way: **86.7% vs 90.9%** (n = 30, ±7.0), in line with CLA-073's finding that rising NHL scoring is moving the NO Over 9.5 tail against the NO [R]. Rule K3 admits these legs only line-relative (distance from the close, §4.2) and only one per game. NHL NO Over 9.5 is shadow-only, and NHL tail NO is capped at 2 per ticket.
5. **Same-game legs cost price, not accuracy.** Placed legs hit at ask whatever the same-game count on the ticket: −0.8 ± 0.5 pp with 4–8 legs from the game, +0.7 ± 1.0 with 9+ [M]. The cost is in the quote: a flat surcharge of about **5–6% per same-game addition** (CLA-076, z 3.84 on one game) [R], and fill ÷ posted product falls to 0.45–0.62 on 250x–1000x tickets (CLA-072, FBQ-821, SLQ-084) [R].
6. **Long rungs have a capacity problem, and that problem is the binding rule.** With calibrated legs a ticket wins with probability about 1/posted. Measured fill haircuts put the posted multiple a target needs at about **140 / 363 / 805 / 1,530** for 100x / 250x / 500x / 1000x. That is **39 / 46 / 52 / 57 legs at a mean ask of 88¢** [M arithmetic on R ratios]. The win chance per ticket is **0.71% / 0.28% / 0.12% / 0.065%**, and the expected return on $5 before any leg edge is about **$3.57 / $3.45 / $3.11 / $3.27**. A rung whose admissible leg pool cannot reach its posted multiple is **skipped and reported**. It is never filled by relaxing the vetoes (§4.5).
7. **Two standing-order conflicts are resolved in favour of the standing orders.** CLA-074 (role-locked player NO ceilings) and the 95–99¢ NO-ceiling "boosters" stay **banned**: Blaine's order says no player NO ceiling traps. The data agree: tracked NBA rebounds NO at 98¢+ hit 89.5–91.1%, threes NO at 98¢+ 94.7–95.8% [M]. CLA-075 (live cushion boosters) stays research: live payout lift has never been measured, and auto cash-out stays locked off.
8. **Dabble 16-leg slips: the leg probability `pf` is calibrated only within ±8 pp, and the sign flips between folds** (60–70% band: 56.9% vs 64.9% before Dec 4, 68.8% vs 64.4% after) [M]. The 80%+ band is the one that held: 88.4% vs 87.9% (n = 121). Sixteen legs at a true 0.85 hit together 7.4% of the time; at the measured average of 0.65 it is 0.14%. Rule D1 ranks by `pf` with an NBA "less" haircut of 5 pp. 0 of 49 complete graded slips went 16 of 16 (CLA-361) [R].
9. **Still open from the 5:23 PM list:** NHL same-game credit, the `-1MISS` collection's multiplier, live-leg payout lift, and a second-game same-game surcharge sample. All four need quote probes that only Blaine can authorise (§9).

---

## 1. What §5 said, and where each item stands now

§5 (file unchanged since Dec 26 17:23:20 PT, 150 lines):

> CLA-072 (priority 0) was picked up by the Claude drain loop at 5:22 PM PT. CLA-073 through CLA-078 were picked up by parallel workers 5, 2, 3, 4, 7 and 8 at 5:23 PM PT. Freebuff job `queue/00_FBQ-821_…` … was still waiting for a free Freebuff slot at 5:23 PM PT.

| Item | Delivered | Headline finding | Later follow-through | Rule status here |
|---|---|---|---|---|
| CLA-072 multiplier mechanics | Dec 26 17:42 | Short tickets fill at Π asks (+1 tick). Long tickets: fill ÷ Π asks 1.29 (25–100x), 1.40 (100–300x), 1.52 (300–1,000x), 2.09 (1,000–3,000x). Three of four base legs were in play. | CLA-311: under 25x fills at product, small tickets lose. CLA-357: misses ≈ ln M, 95¢+ filler loses. | K-ladder sizing (§4.5): **construction rule**, no promotion needed (it is arithmetic on measured fills). |
| CLA-073 tail totals / alt spreads | 17:49 | Line-relative tails calibrated within ~1 pt in 5 sports. Asks 0.4–3.3¢ above history. NHL tail drifting against NO. Wind ≥ 15 mph and goalie-quality vetoes supported. Several "98¢" universe legs were in-play prices. | CLA-298: tail-total NO lead z 1.9 (shadow). This run: team tails +3.6 ± 2.5 pp, NHL −4.2 ± 7.0. | K3 distance thresholds, V3/V4 vetoes: **shadow**; the in-play price veto V1 is a data-hygiene rule. |
| CLA-074 role-locked NO ceilings | 17:57 | Class-A structural NO legs hit near their ask (95–96% at 94¢+). Promotion and vacancy vetoes measured with realised lineups. | CLA-367 (role-locked floors, YES side): KILL. | **Banned on live tickets** (standing order: no player NO ceiling traps). |
| CLA-075 live cushion scanner | 17:42 | The live ask is already a good probability at 90–99¢. Totals subset 144/144 on 34 games, too few to certify. NBA live spreads failed. Live payout lift never measured. | None. | **Research only.** No live boosters on placed tickets; cash-out stays off. |
| CLA-076 RFQ haircut mapper | 17:49 | Best maker quotes Π asks × 1.002. Same-game surcharge flat ~5.7%. Full-credit maker walks from 99–100¢ legs (p = 0.0096). | FBQ-821 and SLQ-085 maker fingerprints. | V6 (no 99–100¢ legs) and V7 (re-quote check): **construction rules**. |
| CLA-077 game-script stacking | 17:44 | Independent legs beat every same-game pairing at booster prices. Veto list V1–V10. | CLA-348: same-game NBA player legs independent vs mid. This run: same-game count does not move accuracy. | V5 same-game veto list: **shadow** (hit-probability vetoes). |
| CLA-078 protected builder | 17:42 | `*PROT` YES 90–94¢ 84.6% (159/188). Team tail NO 93.2% (69/74). NO ceilings at 95–99¢ a trap. Promotion 282/300 over ≥ 12 slates. | CLA-296, CLA-297, CLA-359: `*PROT` < 96¢ fails again. This run: −6.8 ± 4.2 pp. | K2 floor 96¢: **already the working rule** (CLA-171/261 sub-index); promotion bar adopted in §8. |
| FBQ-821 (Freebuff) | Dec 26 | H1–H3 supported. Long-ticket medians 0.61 / 0.45 / 0.47 posted at 250x / 500x / 1000x. | SLQ-084: the inflation rule is **TOO SHORT**; not validated out of sample. | Ratios used as **planning medians only** (§4.5). |

Count: 8 of 8 delivered, 0 promoted, 3 standing-order conflicts resolved toward the order (CLA-074, CLA-075, 95–99¢ NO ceilings).

---

## 2. Data used in this run

| Source | Rows | Window | Used for |
|---|---|---|---|
| `CLA-361_scripts/tickets.jsonl` → `CLA-365_scripts/uleg.jsonl` | 162 placed, graded core-sport tickets; 5,784 ticket-legs → 3,539 unique (day, leg) | Nov 30 – Dec 26 (16 placement days) | Class × band accuracy, same-game density, admission replay, walk-forward |
| `CLA-103_scripts/panel_trk.jsonl` | 25,712 tracked legs (ask, mid, outcome) | Dec 3 – Dec 25 | Player-prop 95¢+ bands, two folds |
| `CLA-088_scripts/legs_all.jsonl` (size 16) | 1,040 graded legs on 67 slips | Oct 21 – Dec 25 | Dabble calibration |
| GB-145 file and the eight follow-up reports | — | Dec 26 | Mechanics and rules (tagged [R]) |

Leg classes come from `tickets.jsonl` (CLA-361): `PROT_YES`, `PLAYER_YES_STD` (non-protected player YES), `PLAYER_NO`, `TAIL_NO` (team or game NO: extreme Overs, spreads, team totals), `TOTAL_YES` and `TEAM_YES` (game and team Over floors). NCAAB legs (`sp = cbb`) are reported separately and excluded from every rule.

---

## 3. Measurements (this run)

### 3.1 Placed legs by class and ask band, two chronological folds [M]

F1 = placed Nov 30 – Dec 12; F2 = Dec 16 – Dec 26. Cells: n · hit % · mean ask % · gap pp (day-clustered SE). Cells under 15 legs are omitted. No placed leg had an ask of 98¢ or more; the 95.5–98¢ band has only 29 legs.

| Class | Band | All | F1 | F2 |
|---|---|---|---|---|
| PROT_YES | < 85 | 111 · 69.4 · 79.7 · −10.3 | — | 111 · 69.4 · 79.7 · −10.3 |
| PROT_YES | 85–90 | 73 · 86.3 · 87.5 · −1.2 | — | 73 · 86.3 · 87.5 · −1.2 |
| PROT_YES | 90–95 | 113 · 85.0 · 92.3 · **−7.4** | — | 113 · 85.0 · 92.3 · −7.4 |
| PLAYER_NO | < 85 | 442 · 77.1 · 77.0 · +0.2 (2.0) | 247 · 73.7 · 76.9 · −3.2 | 195 · 81.5 · 77.0 · +4.5 |
| PLAYER_NO | 85–90 | 544 · 88.2 · 87.2 · +1.0 (1.1) | 265 · 89.8 · 87.2 · +2.6 | 279 · 86.7 · 87.2 · −0.5 |
| PLAYER_NO | 90–95 | 710 · 92.0 · 92.2 · −0.2 (0.9) | 282 · 92.2 · 92.1 · +0.1 | 428 · 91.8 · 92.3 · −0.5 |
| PLAYER_NO | 95.5–98 | 29 · 89.7 · 96.2 · −6.6 (5.8) | 10 · 80.0 · 96.2 | 19 · 94.7 · 96.3 |
| PLAYER_YES_STD | 85–90 | 164 · 91.5 · 87.3 · +4.1 (1.7) | 89 · 93.3 · 87.4 · +5.8 | 75 · 89.3 · 87.2 · +2.1 |
| PLAYER_YES_STD | 90–95 | 224 · 90.6 · 91.9 · −1.3 (2.3) | 136 · 89.7 · 91.8 · −2.1 | 88 · 92.0 · 92.0 · 0.0 |
| TAIL_NO | 85–90 | 67 · 89.6 · 87.2 · +2.3 (5.7) | 15 · 100 · 87.0 | 52 · 86.5 · 87.3 · −0.7 |
| TAIL_NO | 90–95 | 49 · 95.9 · 92.3 · **+3.6** (2.0) | 25 · 96.0 · 92.1 · +3.9 | 24 · 95.8 · 92.4 · +3.4 |
| TAIL_NO_CBB | < 85 | 68 · 66.2 · 76.8 · −10.6 (7.1) | 41 · 75.6 · 78.9 | 27 · 51.9 · 73.5 |
| TAIL_NO_CBB | 90–95 | 130 · 92.3 · 92.3 · +0.1 (2.7) | 94 · 93.6 · 92.6 | 36 · 88.9 · 91.4 |
| TOTAL_YES_CBB | 90–95 | 81 · 85.2 · 92.6 · −7.4 (5.0) | 79 · 84.8 · 92.7 | 2 |

Reading:
- **`*PROT` YES appears only in F2 and loses at every band under 96¢.** With game clustering (15 and 22 games), 90–95¢ is −6.8 ± 4.2 pp and under 90¢ is −6.7 ± 4.8 pp. Excluding Dec 21 leaves 50 legs at −2.6 ± 7.1. On its own this run is a **z ≈ −1.6** confirmation of a rule already established elsewhere (CLA-276, CLA-296, CLA-359), not new proof.
- **Non-protected player YES at 85–90¢ ran +4.1 pp in both folds.** Under the standing order every YES player prop must be `*PROT`, so this cannot be used. The useful point is that the protected twin of the same floor did worse than the standard series: the gap is in the `*PROT` contract, not in the player.
- **Player NO hits at its ask from 77¢ to 95¢** (1,696 legs). It is not a trap at those prices, but it is banned by the standing order anyway, and above 95.5¢ it turns negative (next table).

### 3.2 Tracked player props at 95¢ and above, two folds [M]

`panel_trk.jsonl`, NCAAB excluded, ask 85–99.5¢, mid present. F1 ≤ Dec 14, F2 ≥ Dec 15. Cells: n · hit · ask · mid.

| Family / side | 96–97¢ F1 | 96–97¢ F2 | 98¢+ F1 | 98¢+ F2 |
|---|---|---|---|---|
| assists NO | 55 · 96.4 · 96.5 · 95.6 | 58 · 96.6 · 96.6 · 95.4 | 37 · **91.9** · 98.2 · 97.1 | 45 · 97.8 · 98.4 · 97.1 |
| points NO | 79 · **91.1** · 96.3 · 95.2 | 79 · 97.5 · 96.5 · 95.4 | — | — |
| rebounds NO | 78 · 93.6 · 96.5 · 95.6 | 67 · 100 · 96.6 · 95.5 | 19 · **89.5** · 98.2 · 97.0 | 45 · **91.1** · 98.2 · 96.8 |
| threes NO | 81 · 97.5 · 96.5 · 95.5 | 68 · 92.6 · 96.4 · 95.3 | 24 · 95.8 · 98.3 · 97.2 | 38 · 94.7 · 98.3 · 96.7 |

At 98¢+, 6 of 6 cells hit below the ask and 5 of 6 below the mid. A 98¢ leg adds about 2% to the payout. A leg that truly hits 92–95% costs 3–6% of the ticket's win chance. That is the measured basis for veto V6 (no 98¢+ boosters) and for keeping the standing-order ban on NO ceilings.

### 3.3 Same-game density does not change accuracy [M]

Placed legs ex-NCAAB, ask ≥ 80¢, bucketed by the fewest same-game legs on any ticket carrying the leg (`kgmin`):

| Same-game legs on ticket | n | Days | Hit | Ask | Gap (day SE) |
|---|---|---|---|---|---|
| 1 (only leg from its game) | 134 | 11 | 88.8 | 85.1 | +3.7 (2.7) |
| 2–3 | 415 | 14 | 88.7 | 87.9 | +0.8 (2.5) |
| 4–8 | 1,231 | 13 | 88.4 | 89.2 | −0.8 (0.5) |
| 9+ | 667 | 11 | 90.1 | 89.4 | +0.7 (1.0) |

No monotone pattern. The lone-leg bucket is the best, but the difference from 4–8 is 4.5 ± 2.8 pp (z 1.6). Same-game stacking is a **pricing** cost (§3.6), and independence is required for the payout, not because stacked legs miss more.

### 3.4 Team-level tail legs by sport [M]

Ex-NCAAB, ask 85–95.5¢.

| Sport / class | Legs | Games | Hit | Ask | Misses |
|---|---|---|---|---|---|
| NBA tail NO | 77 | 21 | 94.8 | 88.9 | 4 |
| NBA total YES floor | 14 | 11 | 92.9 | 89.7 | 1 |
| NHL tail NO | 30 | 22 | **86.7** | 90.9 | 4 |
| NHL total / team YES | 9 | 9 | 100 | 91.2 | 0 |
| NFL tail NO / total YES | 13 | 4 | 92.3 | 88.9 | 1 |
| **All** | **144** | **50** | **93.1** | **89.5** | **10** |

Game-clustered: all +3.6 ± 2.5; NBA tail NO +6.0 ± 3.3; NHL tail NO −4.2 ± 7.0.

### 3.5 Walk-forward re-pricing does not beat the ask [M]

For each test day from the 4th placement day on: offset = Σ(y − ask) / (n + 50) over strictly earlier days for the same class × band, forecast = ask + offset clipped to [0.01, 0.995], ex-NCAAB.

| Class | Test legs | Days | Brier at ask | Brier walk-forward | Δ (×1e-4) |
|---|---|---|---|---|---|
| PLAYER_NO | 1,600 | 12 | 0.1073 | 0.1077 | +3.7 |
| PLAYER_YES_STD | 405 | 11 | 0.1159 | 0.1170 | +10.7 |
| PROT_YES | 303 | 3 | 0.1578 | 0.1574 | −3.6 |
| TAIL_NO | 179 | 8 | 0.0901 | 0.0905 | +3.5 |
| TEAM_YES | 25 | 7 | 0.1910 | 0.1908 | −1.9 |
| TOTAL_YES | 42 | 6 | 0.0821 | 0.0821 | +0.1 |
| **All** | **2,554** | **12** | **0.1138** | **0.1142** | **+3.8** (5 of 12 days better) |

Only `*PROT` YES gains from a correction (−3.6e-4 on 3 days), which is consistent with that class being mispriced and the rest not. Conclusion: **use the ask (or mid, when the quote width is ≤ 5¢) as the leg probability, and handle the bad classes with vetoes.**

### 3.6 Admission replay [M]

The §4 rules applied to placed legs ex-NCAAB, ask ≥ 80¢:

| Group | Fold | Legs | Days | Hit | Ask | Gap | Brier |
|---|---|---|---|---|---|---|---|
| ADMIT: team tail 85–95¢ | F1 | 43 | 2 | 97.7 | 90.3 | +7.4 | 0.030 |
| ADMIT: team tail 85–95¢ | F2 | 101 | 5 | 91.1 | 89.2 | +1.9 | 0.081 |
| ADMIT: `*PROT` YES ≥ 96¢ | F2 | 5 | 2 | 100 | 96.2 | +3.8 | 0.002 |
| REJECT: `*PROT` YES < 96¢ | F2 | 262 | 3 | **83.2** | 88.1 | **−4.9** | 0.141 |
| REJECT: player NO (standing order) | F1 / F2 | 673 / 816 | 7 / 6 | 89.3 / 89.7 | 88.6 / 89.6 | +0.7 / +0.1 | 0.094 / 0.091 |
| REJECT: player YES not `*PROT` | F1 / F2 | 273 / 207 | 8 / 5 | 89.7 / 88.4 | 89.0 / 88.5 | +0.7 / −0.1 | 0.092 / 0.100 |
| REJECT: other team legs outside 85–95¢ | F2 | 62 | 5 | 85.5 | 81.8 | +3.7 | 0.125 |

The rules keep the one class that ran above its price in both folds and drop the one that ran clearly below it. They also drop about 2,000 player legs that were priced fairly, because the standing orders forbid them. That is the cost of the rule set: **fewer admissible legs**, which is why the capacity gate in §4.5 binds.

### 3.7 Dabble 16-leg calibration [M]

`legs_all.jsonl`, slips of size 16, graded, `pf` present: 1,040 legs on 67 slips over 37 dates. F1 ≤ Dec 3, F2 after.

| `pf` band | F1 n · hit · pf · Brier | F2 n · hit · pf · Brier |
|---|---|---|
| < 60 | 105 · 46.7 · 56.5 · 0.261 | 218 · 62.8 · 54.8 · 0.239 |
| 60–70 | 288 · 56.9 · 64.9 · 0.247 | 141 · 68.8 · 64.4 · 0.220 |
| 70–80 | 164 · 72.6 · 76.1 · 0.199 | 3 |
| 80+ | 121 · **88.4 · 87.9** · 0.098 | — |

| League / side | n | Hit | pf |
|---|---|---|---|
| NBA less | 474 | 60.1 | 65.2 |
| NBA more | 89 | 62.9 | 57.9 |
| NHL less | 339 | 70.5 | 71.3 |
| NHL more | 100 | 69.0 | 59.7 |
| NFL less / more | 22 / 16 | 77.3 / 62.5 | 85.6 / 55.3 |

`pf` is over-confident on NBA "less" (−5.1 pp, n = 474) and under-confident on "more" in both sports. Below 80% its error changes sign between folds, so it ranks legs but cannot be trusted as a level. All-16 probabilities: 0.663^16 = 0.14%, 0.80^16 = 2.8%, 0.85^16 = 7.4%, 0.90^16 = 18.5%.

---

## 4. Rules

Every rule carries a status. **STANDING** means a Blaine standing order, already in force. **CONSTRUCTION** means arithmetic or hygiene that changes neither leg probabilities nor live model code, but still goes to Blaine before it is wired in. **SHADOW** means log only until it meets §8.

### 4.1 Universe and hard bans (Kalshi)

| ID | Rule | Status |
|---|---|---|
| U1 | Sports: NBA, NFL, NHL, NCAAF, MLB only. **No NCAAB/WCBB legs** on live tickets (no `--include-ncaab`). No soccer, tennis, UFC, darts, cricket or international basketball, even though GB-145 lists them as eligible. | STANDING |
| U2 | Protected Picks on for every ticket. Every YES player prop is a `*PROT` market. NHL has no `*PROT` series, so **no NHL player YES** legs. | STANDING |
| U3 | **No player NO ceilings** of any kind: CLA-074 classes A–H, role-locked NO, and "near-certain" 95–99¢ NO. | STANDING (data agree, §3.2) |
| U4 | Use `KXMVECROSSCATEGORY-R`-family collections only. The `-1MISS`/`-2MISS` collections are unmeasured (CLA-072 §6). | CONSTRUCTION |
| U5 | No in-game legs, no live boosters, no cash-out. | STANDING / research (CLA-075) |

### 4.2 Inclusion thresholds by leg class (Kalshi)

Definitions used throughout:
- `ask` = the chosen side's ask; `mid` = (bid + ask)/2 for that side; `w` = ask − bid.
- `p_leg = mid` when `w ≤ 0.05`, otherwise the leg is rejected (V2).
- `start_utc` = game start, confirmed by a second source (ESPN schedule), not only the pool field (the CLA-303 pool start trap: +3 h on Dec 26).
- `close_total`, `close_spread` = DraftKings or consensus line as of build time (never the final close if the build is earlier).
- `dist_total` = |rung − close_total| on the side the leg wins; `dist_margin` likewise for spreads.

| Class | ID | Admit when (all must hold) | Per-ticket cap |
|---|---|---|---|
| Winning-side YES game leg (moneyline, favourite spread YES, alt spread) | K1 | 0.80 ≤ ask ≤ 0.95; `p_leg` ≥ Blaine's floor; the matchup rating (model or rating sheet) picks the same side; no V-veto | 1 per game |
| `*PROT` YES star floor (NBA/NFL) | K2 | **ask ≥ 0.96 and mid ≥ 0.955**; ask ≤ 0.98 (V6); star confirmed active at build time; safest available rung for the player; one rung per player | **≤ 6 per ticket** |
| Independent team-level tail booster | K3 | 0.85 ≤ ask ≤ 0.955; line-relative distance at or beyond the class threshold below; game has **no other leg** on the ticket | 1 per game; NHL ≤ 2 per ticket |
| Everything else | K4 | Rejected | — |

K3 distance thresholds (CLA-073 tables, [R], fitted before 2026-27 and checked on 2026-27):

| Sport | Leg | Admit at ~90% | Admit at ~95% | Notes |
|---|---|---|---|---|
| NBA | NO Over total | rung ≥ close + 25 (93.3%) | ≥ close + 30 (95.9%) | BP-88 rule (line ≥ 255.5 and +25) audited sound, 95.6% |
| NBA | YES Over floor | rung ≤ close − 25 | ≤ close − 30 | NBA is symmetric |
| NFL | NO favourite by X | X ≥ close spread + 18–19 | + 24 | Line-relative only: "NO fav 14.5+" is 85% for small favourites and 56% for 10.5+ |
| NFL | YES Over floor | close − 14 (86.5%) is **not** enough; use ≥ 21 under (96.5%) | ≥ 21 under | Veto V4 (wind) |
| NHL | NO Over | **10.5 or higher** (93.6% this season) | 11.5 (98.1%) | NO Over 9.5 is SHADOW (91.9% this season, scoring rising) |
| NHL | YES Over 2.5 | 97.0% this season | — | Only at ask ≤ 0.955 (V6 cuts the usual 98¢ quote) |
| NCAAF | NO Over | ≥ close + 24 (94.9%) | — | |
| MLB | YES Over floor | scale with the total, not a fixed run gap | — | Coors fails fixed offsets (86.5% vs 95.3%); 2027 season |

### 4.3 Vetoes (apply in order; any hit rejects the leg)

| ID | Veto | Evidence | Status |
|---|---|---|---|
| V1 | Game started, or quote timestamp ≥ `start_utc` − 2 min | GB-145's "98¢" examples were in-play (CLA-073 §7.2); three of four base legs were in play (CLA-072) | CONSTRUCTION |
| V2 | Quote width `w` > 5¢, or displayed size < 5 | CLA-125 quote-width trap | CONSTRUCTION |
| V3 | NHL tail NO when **both** starters are in the worst as-of goalie-quality tercile and the last-10 environment is high | Over 9.5 8.9% vs 4.4%, z ≈ 2.7 (CLA-073) | SHADOW (first in line) |
| V4 | NFL YES Over floors with forecast wind ≥ 15 mph | −5 pts in both eras (CLA-073) | SHADOW |
| V5 | Same-game combinations CLA-077 V1–V4: favourite win/cover + favourite scorer NO; `*PROT` points YES + same game or own team total NO; points NO + own team-total YES; underdog `*PROT` YES + favourite win/cover/blowout | κ 1.08–1.61 (CLA-077) | SHADOW (V1 and V3 are moot under U3) |
| V6 | Ask ≥ 0.98 on any leg; ask ≥ 0.97 on any booster | 98¢+ legs hit below ask (§3.2); the full-credit maker walks from 99–100¢ legs, p = 0.0096 (CLA-076); 98–100¢ additions changed payout by −0.1% on average (CLA-078) | CONSTRUCTION |
| V7 | After adding a leg the re-quote's best price is worse than before, or the best maker dropped out | CLA-072 §9, CLA-076 §5 | CONSTRUCTION |
| V8 | `*PROT` star listed questionable or doubtful at build time, or injury check not yet done (NHL: before the ~2:30 PM PT goalie confirmations) | Standing pregame timing; CLA-114 (Kalshi lags ESPN 10–20 min) | STANDING |
| V9 | NCAAB, or any sport outside U1 | — | STANDING |
| V10 | A leg already on 3 or more open tickets in the same wave (exact ticker) | Reused legs −2.9 ± 1.7 pp (CLA-361); exposure | SHADOW (accuracy) / CONSTRUCTION (exposure cap) |

### 4.4 Independence and exposure caps (dollars)

| ID | Rule |
|---|---|
| I1 | Boosters (K3) come from games with no other leg on the ticket. |
| I2 | Across games, treat legs as independent. Bust dispersion per slate is binomial (0.91–1.10, CLA-073) and cross-game correlation is ≈ 0 (CLA-087). |
| I3 | Nested rungs on the same game (NO Over 9.5 on ticket A, NO Over 10.5 on ticket B) count as **one** exposure for E1. This fixes the CLA-078 gap (a): the slate-wide NO rule matched exact rungs. |
| I4 | One rung per player per ticket. If the safer rung is at its exposure cap, **switch to another player**; never drop to a tighter rung on the same player. |
| E1 | Per game: total stake of open tickets with any leg from that game ≤ **40% of the wave's stake**. With 10 tickets at $5 ($50) the cap is $20, so a game sits on at most 4 of the 10 tickets. |
| E2 | Per leg (exact ticker or nested rung): ≤ max($15, 30% of the wave's stake). |
| E3 | Per player: ≤ 3 tickets per wave; vary players across tickets (runbook). |
| E4 | Per sport: no sport supplies more than 60% of a ticket's legs when another core sport has admissible legs that slate. |

Worked E1 example: a wave of 12 tickets at $5 = $60. The game cap is $24, so no game appears on more than 4 tickets. The leg cap is max($15, $18) = $18, so a single booster sits on at most 3 tickets. That is also V10's limit, so V10 and E2 agree at this wave size.

### 4.5 Ladder construction and the capacity gate (100x / 250x / 500x / 1000x)

Planning ratios (fill multiple ÷ posted product) are CLA-072's buckets, cross-checked against SLQ-084's posted ÷ target medians (1.45 / 1.61 / 1.53 at 250x / 500x / 1000x). SLQ-084 marks the curve **unvalidated out of sample**, so these are planning medians, not guarantees.

| Target | Posted needed (target × ratio) | ln(posted) | Legs at mean ask 88¢ | Legs at 92¢ | P(win), calibrated legs | Expected return on $5 before leg edge |
|---|---|---|---|---|---|---|
| 100x | 140 (×1.40) | 4.942 | 38.7 | 59.3 | 0.71% | $3.57 |
| 250x | 363 (×1.45) | 5.893 | 46.1 | 70.7 | 0.28% | $3.45 |
| 500x | 805 (×1.61) | 6.691 | 52.3 | 80.2 | 0.12% | $3.11 |
| 1000x | 1,530 (×1.53) | 7.333 | 57.4 | 87.9 | 0.065% | $3.27 |

Rules:
- **L1. Capacity gate.** Let `C = Σ ln(1/ask)` over the admissible, non-vetoed legs after the caps in §4.4. Build rung T only if `C ≥ ln(T × ratio_T) + 0.10`; the margin covers re-quote drift of 1.8–2.1% (CLA-078). Otherwise **skip the rung and tell Blaine which rung was skipped and why**. Never lower K2's 96¢ floor, break I1–I4 or add player NO legs to reach a rung.
- **L2. Fill order (by κ, then hit probability).** CLA-361's real κ by band: 85–90¢ 0.97, 90–95¢ 0.95, 95–98¢ 0.77, 98¢+ 0.31. Fill in this order: (a) K1 winning-side game legs, highest `p_leg` first; (b) K3 boosters at 85–95¢, highest `p_leg` first; (c) K2 `*PROT` anchors. K2 legs sit at 96–98¢ (κ 0.77), so they add little payout per unit of risk: use them as the anchor the standing order asks for, capped at 6.
- **L3. Same-game additions** beyond one leg per game are allowed only to pass L1 on 250x+, and only if ask ≤ 0.92 (a flat 5.7% surcharge makes any same-game leg at ≥ 0.943 lower the payout; CLA-076) and V5 passes. Then re-quote (V7).
- **L4. Swap before add.** When a booster is available, swap it for the weakest core leg at an equal posted price rather than appending it (CLA-072 §9).
- **L5. Small tickets.** Under 25x, fill equals the product of asks and these tickets lost in CLA-311. Do not split a ladder into extra small rungs to use up legs.

### 4.6 Dabble 16-leg slips

| ID | Rule | Status |
|---|---|---|
| D0 | Exactly 16 legs. Blaine places Dabble slips himself. On NHL slates, finalise after the ~2:30 PM PT goalie and injury reports. | STANDING |
| D1 | Rank by `pf_adj` = `pf` − 0.05 on NBA "less" legs, `pf` otherwise (NBA less −5.1 pp on 474 legs). Take the 16 highest `pf_adj` that pass D2–D4. Prefer `pf_adj` ≥ 0.80, the only band that held (88.4% vs 87.9%). | SHADOW (the haircut) |
| D2 | ≤ 2 legs per game, ≤ 1 per player, ≤ 6 per team-sport-date block. | CONSTRUCTION |
| D3 | Core 6 sports only; NCAAB excluded by default, to match Kalshi. | STANDING / CONSTRUCTION |
| D4 | No leg with `pf_adj` < 0.65 while any leg ≥ 0.65 remains unused. | CONSTRUCTION |
| D5 | Report `P16 = Π pf_adj` on the slip card. At mean 0.80 it is 2.8%; at 0.85, 7.4%. If `P16 < 1%`, say so plainly on the card. | CONSTRUCTION |

---

## 5. Worked examples

These are illustrations of how the rules act. They are **not pick lists**: no Dec 27+ data was opened, and the leg values are synthetic or taken from Dec 26 GB-145 rows.

### 5.1 Rejections taken from GB-145's Dec 26 board

| GB-145 leg | Ask | Outcome under these rules |
|---|---|---|
| TOR@ORL NO Over 235.5 | 98¢ | **Reject V1**: in play (tipped 4:00 PM PT; pregame truth ~86%). Also V6. |
| PIT@CAR NO Over 9.5 | 94¢ | **Reject V1** (in play at the snapshot). Pregame, NO Over 9.5 is SHADOW anyway; use NO Over 10.5. |
| NYI@BOS NO Over 9.5 | 85¢ | Reject V1 (in play); pregame SHADOW. |
| D. Robinson 1+ 3PM `*PROT` YES | 93¢ | **Reject K2** (ask < 96¢). |
| Claxton 2+ reb `*PROT` YES | 98–99¢ | **Reject V6**; it also cut the best quote to 0.894x when added same-game. |
| Max Christie NO 5+ 3PM | 98¢ | **Reject U3** (player NO ceiling) and V6. |
| NFL WAS NO wins by 14.5+ | 97¢ | Reject V6 (booster ≥ 97¢); also line-relative check needed. |
| MIN@UCF NO Over 63.5 (NCAAF) | 97¢ | Reject V6 at 97¢. Admit at ≤ 95.5¢ if the rung is ≥ close + 24. |

### 5.2 A 250x rung on a 20-game core slate (synthetic numbers)

Admissible pool after vetoes: 20 games (10 NBA, 8 NHL, 2 NFL).
- K1: 20 winning-side YES legs, mean ask 0.82 → 20 × 0.1985 = 3.97.
- K3: boosters are only allowed from games with no other leg (I1). Every game already carries a K1 leg, so for 250x the builder must choose. **Option A (independent-only)**: keep K1 on 12 games and use K3 on the other 8 (mean ask 0.90): 12 × 0.1985 + 8 × 0.1054 = 3.225. Plus 6 K2 anchors at 0.965: 6 × 0.0356 = 0.214. Total C = 3.44, posted ≈ 31x. That is **below 100x**, so A supports no ladder rung.
- **Option B (L3 same-game, ask ≤ 0.92)**: K1 on 20 games (3.97), plus a same-game total-tail leg on 16 of them at 0.90, which passes V5 (16 × 0.1054 = 1.686), plus 6 K2 at 0.965 (0.214). C = 5.87, posted ≈ 354.
- Gate L1 for 250x needs ln(363) + 0.10 = 5.99. **5.87 < 5.99, so the 250x rung is skipped.** 100x needs 5.04: passes. Build 100x by dropping the weakest legs until C ≈ 5.04–5.2.
- 100x ticket as built: ~38 legs, expected misses Σ(1 − p) ≈ 0.18 × 16 + 0.10 × 14 + 0.035 × 6 + … ≈ 4.5. P(win) ≈ 1/150 ≈ 0.67% on calibrated legs. At $5 the fill multiple is about 100x, so the ticket pays ~$500 if it wins. Expected return is ~$3.40–3.60 before any edge from the team-tail class.
- **Report line to Blaine:** "100x placed-ready; 250x/500x/1000x skipped: admissible capacity 5.87 < 5.99 needed."

### 5.3 Switch-player rule

`*PROT` YES: Player X 10+ pts at 97¢ is already on 3 tickets (E3 cap). The tighter rung X 15+ pts at 91¢ is the next candidate, but it is **rejected twice**: by I4 (tighter rung on a capped player) and by K2 (< 96¢). The builder moves to Player Y 8+ reb at 96¢ from another game.

### 5.4 Dabble 16 (synthetic pool)

Pool of 30 legs. Rank by `pf_adj`: an NBA "less" leg at `pf` 0.84 becomes 0.79. Take the 16 highest subject to ≤ 2 per game and ≤ 1 per player. Suppose the chosen 16 average 0.81 (the geometric mean is what matters): P16 ≈ 0.81^16 ≈ 3.4%. The card shows "P16 3.4%; 11 legs ≥ 0.80; 2 NBA less legs haircut." NHL slate: hold until the 2:30 PM PT goalie report, then rerun D1–D4.

---

## 6. Pre-bet audit and post-mortem

**Pre-bet (immutable snapshot, per ticket):**
1. Freeze every leg: ticker, side, bid, ask, mid, `w`, size, `start_utc` (two sources), class, K/V decisions with reasons, quote timestamp.
2. Assert U1–U4: Protected Picks on; every YES player prop is `*PROT`; no NCAAB; no player NO.
3. Recompute C and the L1 gate; store `ratio_T` used.
4. Check exposure E1–E4 against open tickets (`data/real_kalshi_combos.jsonl` and `data/real_bets/`). Check duplicates by exact ticker set.
5. Re-quote after the last change; store every maker's quote, not just the best (V7).
6. Never `--skip-audit`.

**Post-mortem (per settled ticket and per wave):**
- Per leg: outcome, ask and mid at build time, class, band, which veto it nearly tripped. Missed legs by class against `Σ(1 − p_leg)` expected.
- Per ticket: realised fill ÷ posted (does the ratio still match §4.5?), expected misses vs actual, best maker.
- Ledger traps to avoid: `legs_all.jsonl` counts cash-outs as wins; join fills by mve id; Dec 27+ outcomes go to the forward-test ledger only, never back into fitting.

---

## 7. Prototype (unexecuted Python spec)

```python
import math

KAPPA_BAND = [(0.85, 0.90, 0.97), (0.90, 0.955, 0.95), (0.955, 0.98, 0.77), (0.98, 1.01, 0.31)]
RATIO = {100: 1.40, 250: 1.45, 500: 1.61, 1000: 1.53}   # CLA-072 / SLQ-084 planning medians
CORE = {"nba", "nfl", "nhl", "ncaaf", "mlb"}            # NCAAB excluded on live tickets
PROT_SPORTS = {"nba", "nfl"}

NHL_TAIL_MIN = 10.5
DIST = {("nba", "tail_no"): 25, ("nba", "total_yes"): 25,
        ("nfl", "spread_no"): 18.5, ("nfl", "total_yes"): 21,
        ("ncaaf", "tail_no"): 24}

def p_leg(leg):
    w = leg["ask"] - leg["bid"]
    return None if w > 0.05 or leg["size"] < 5 else (leg["ask"] + leg["bid"]) / 2

def vetoes(leg, now_utc):
    v = []
    if leg["sport"] not in CORE:                               v.append("V9")
    if leg["quote_ts"] >= leg["start_utc"] - 120 or now_utc >= leg["start_utc"]:
        v.append("V1")
    if p_leg(leg) is None:                                     v.append("V2")
    if leg["ask"] >= 0.98:                                     v.append("V6")
    if leg["cls"] == "player_no":                              v.append("U3")
    if leg["cls"] == "player_yes" and not leg["is_prot"]:      v.append("U2")
    if leg["cls"] == "player_yes" and leg["sport"] not in PROT_SPORTS: v.append("U2")
    if leg["cls"] == "prot_yes" and leg.get("star_status") != "active": v.append("V8")
    return v

def klass(leg):
    a, m = leg["ask"], p_leg(leg)
    if leg["cls"] == "game_win_side" and 0.80 <= a <= 0.95:
        return "K1"
    if leg["cls"] == "prot_yes" and a >= 0.96 and m is not None and m >= 0.955:
        return "K2"
    if leg["cls"] in ("tail_no", "total_yes", "team_yes", "spread_no") and 0.85 <= a <= 0.955 and a < 0.97:
        if leg["sport"] == "nhl" and leg["cls"] == "tail_no":
            return "K3" if leg["rung"] >= NHL_TAIL_MIN else "SHADOW_NHL95"
        need = DIST.get((leg["sport"], leg["cls"]))
        if need is not None and leg["dist_from_close"] >= need:
            return "K3"
    return "K4"

def capacity(legs):
    return sum(math.log(1 / l["ask"]) for l in legs)

def build_rung(pool, target, open_exposure, wave_stake, now_utc):
    ok = []
    for l in pool:
        v = vetoes(l, now_utc)
        k = klass(l)
        l["_k"], l["_v"] = k, v
        if not v and k in ("K1", "K2", "K3"):
            ok.append(l)
    ok.sort(key=lambda l: ({"K1": 0, "K3": 1, "K2": 2}[l["_k"]], -p_leg(l)))
    ticket, games, players, n_prot, n_nhl_tail = [], {}, set(), 0, 0
    for l in ok:
        g = l["game"]
        if l["_k"] == "K2" and (n_prot >= 6 or l["player"] in players):
            continue
        if l["_k"] == "K3" and g in games:
            continue                                        # I1
        if l["_k"] == "K3" and l["sport"] == "nhl" and n_nhl_tail >= 2:
            continue
        if l["_k"] == "K1" and g in games:
            continue
        if exposure_breach(l, open_exposure, wave_stake):   # E1-E3, nested rungs as one (I3)
            continue                                        # caller switches player (I4)
        ticket.append(l); games[g] = games.get(g, 0) + 1
        if l["_k"] == "K2": n_prot += 1; players.add(l["player"])
        if l["_k"] == "K3" and l["sport"] == "nhl": n_nhl_tail += 1
    need = math.log(target * RATIO[target]) + 0.10
    if capacity(ticket) < need and target >= 250:
        ticket = add_same_game(ticket, ok, need)             # L3: ask <= 0.92, V5 passes
    if capacity(ticket) < need:
        return {"status": "SKIPPED", "target": target, "capacity": capacity(ticket), "need": need}
    ticket = trim_to(ticket, need)                            # drop lowest-p legs while above need
    return {"status": "READY_FOR_REQUOTE", "target": target, "legs": ticket,
            "capacity": capacity(ticket), "need": need,
            "exp_misses": sum(1 - p_leg(l) for l in ticket)}
```

`exposure_breach`, `add_same_game` and `trim_to` follow §4.4 and §4.5 directly. The re-quote check V7 runs after this function, in the placer's dry run.

---

## 8. Shadow-output schema and promotion criteria

**Shadow file** (proposed): `research/claude_architect/reports/CLA-365_scripts/shadow/<slate>_legs.jsonl`, one row per candidate leg per build:

```json
{"schema":"cla365.v1","slate":"2026-12-28","build_ts":"...Z","ticker":"...","side":"no",
 "sport":"nba","cls":"tail_no","is_prot":false,"game":"...","player":null,
 "bid":0.89,"ask":0.91,"mid":0.90,"w":0.02,"size":40,"start_utc":"...Z","start_src2":"espn",
 "close_line":224.5,"rung":250.5,"dist_from_close":26.0,
 "klass":"K3","vetoes":[],"shadow_flags":["V3_goalie_low_tercile"],
 "kappa_band":0.95,"decision":"ADMIT","ticket_ids":[],"rung_target":100,
 "outcome":null,"graded_ts":null}
```

Ticket rows add `capacity`, `need`, `ratio_used`, `exp_misses`, all maker quotes, `fill_price` and the realised ratio.

**Promotion criteria** (any SHADOW rule: V3, V4, V5, V10, D1 haircut, NHL NO Over 9.5 admission, the K3 distance thresholds as a selector):
1. Graded only on games after the rule's freeze date. Dec 27+ games stay the untouched holdout until the rule is frozen in writing.
2. A 90%+ admission class: ≥ 282 hits in 300 settled shadow legs over ≥ 12 slates (CLA-078; passes a true-90% class 1.0% of the time and a true-95% class 82.5%).
3. A veto: the vetoed legs' hit-minus-mid gap at **forward t ≤ −3.0** (game-clustered), and admitted legs' Brier no worse than mid.
4. Brier against the mid on the forward window must improve on ≥ 60% of slates.
5. Every variant is entered in the multiple-testing ledger; one holdout slate set is never opened during tuning.
6. Blaine sees the result and says yes before anything touches a live ticket, a Dabble slip or live model code.

**Multiple-testing ledger for this run:** 24 class × band cells (×2 folds), 24 tracked-panel cells, 4 density buckets, 6 walk-forward classes, 8 sport cells, 7 clustered checks, 13 Dabble cells: **86 cells**, no variant selected or promoted. The largest |gap/SE| with game clustering is `*PROT` YES 90–95¢ at −1.6 (team tails +1.4), so nothing here reaches the t ≥ 3.0 bar on its own.

---

## 9. What is still open from the 5:23 PM list

| Gap | Why it matters | Needs |
|---|---|---|
| Same-game surcharge from a second game, and a quote taken well before tip | The 5–6% figure rests on DET@CHI alone | Authorised quote probe (create, read, delete, never accept). Blaine's call. |
| NHL same-game credit | CLA-077's only qualifying pairings are NHL | Same |
| `-1MISS` collection multiplier | Could change ladder arithmetic for Protected Picks | Same |
| Live-leg payout lift | CLA-075 cannot move without it | Same, plus a daily read-only export of in-game quotes |
| Long-ticket ratio curve out of sample | SLQ-084: TOO SHORT (7 EV days) | More graded fills; re-run after 14+ days |
| `*PROT` YES < 96¢ beyond Dec 21 | 253 of 303 legs are one slate | Forward shadow log (already accruing) |

---

## Appendix A. Commands (inline jq; see the scripts README for exact bodies)

1. Unique-leg extract from `CLA-361_scripts/tickets.jsonl` → `uleg.jsonl` (3,539 rows).
2. Class × band, two folds, day-clustered SE → `class_band.jsonl`.
3. Tracked panel, family × side × band × fold (ask, mid, hit).
4. Same-game density buckets on `kgmin`.
5. Walk-forward class × band offset with shrinkage n + 50; Brier vs ask; days better.
6. Admission replay by rule group and fold.
7. Game-clustered SE for seven key cells.
8. Dabble `pf` band × fold, league × side.
9. Arithmetic: ladder posted, legs per ask, P(win), expected return on $5; p^16 values.

Reference-file check at write time: `research/discovery/all_sport_booster_universe.md` is 150 lines, last modified Dec 26 17:23:20 PT, unchanged during this run.
