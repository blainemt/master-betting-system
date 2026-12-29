# CLA-412: failure-mode and post-mortem review of first-read target share

Claude Architect worker 6, December 27, 2026 (Pacific Time). Research only: no bets, RFQs, production edits, daemon restarts, commits or pushes. No SQLite database was opened. Games on or after December 27, 2026 were not opened (the latest graded game here is December 26). Python and DuckDB were refused in this runner, so every number comes from single-line `jq` programs. Programs, definitions and outputs are in `research/claude_architect/reports/CLA-412_scripts/` (see its README). Results marked [M] were measured in this run. Results marked [P] are cited from earlier briefs.

Catalog item: NFL-07 "first-read target share" (`research/discovery/niche_micro_stats_catalog.md:45`). This is the fourth brief on it, after CLA-133 (walk-forward twins), CLA-223 (prototype) and CLA-318 (leg rules). It is the first to grade the item against **placed, settled Kalshi tickets**.

---

## 1. Verdict

1. **No first-read or target-share rule would have won a single losing ticket.** [M] 130 placed tickets carried NFL receiving legs (October 4 to December 26). Only 2 won. Their median size is 37 legs and the median loser missed about 6.5 legs. Receiving legs were 24% of all misses on those tickets. Across 7 YES-side share rules and 1 NO-side rule, the YES rules rescued 0 tickets. The NO rule rescued 1.
2. **Half of the YES receiving misses came from a realized target-share drop, but no pre-game share feature predicts that drop.** [M] Of 74 YES misses with a box score, 37 (50%) had realized share at least 6 points below the 8-game share. Another 16 (22%) were team target-volume collapses, 18 (24%) were efficiency misses, and 3 drew zero targets. The pre-game "role-insecure" flag leaves the share-drop rate essentially unchanged (26.6% vs 24.0%). High-share players drop *more* often (36% vs 19%), which is regression to the mean. The failure mode is real, but on these proxies it is mostly noise. True FTN `read_thrown` is still not on disk.
3. **The fixable failures are price and stacking, not share.**
   - [M] YES receiving floors bought under 85c hit **64.6% against a 75.3c price** (99 priced legs). At 85c or more they hit **86.8% against 89.3c** (68 priced legs).
   - `*PROT` YES receiving legs under 90c hit **52% (under 85c, 25 legs, z −2.3)** and **70.6% (85–90c, 17 legs, z −2.5)**. All 16 `*PROT` legs at 90c or more hit 15 of 16.
   - YES floors stacked 3 or more per team-game ran **−11.8 points** under price. Misses within a team-game are over-dispersed: 1.84 times the variance that independent pricing implies. NO legs show no such clustering (0.97).
4. **The share flags replicate weakly and should stay shadow-only.**
   - [M] The composite role-insecure flag ran −12.0 points under price on placed legs, against −4.5 points for the rest. The difference has z ≈ −0.7.
   - On the 2022–2026 research panel it runs −2.5 points at the 85% floor (z −2.0). Walk-forward Brier gains are mixed (2 of 4 folds positive). In the 2026 season the flagged group out-hit its rating (+5.5 points at 85%).
   - The pre-registered deep-role NO-ceiling flag (CLA-133/CLA-223) is **null on placed legs**: 87.2% vs 87.0c over 47 legs.
5. **Promotions: none.** About 150 looks were taken in this brief, and all are added to the multiple-testing ledger (§11). Nothing reaches the forward t ≥ 3.0 bar. Three proposals go to shadow: a price-floor audit row, a same-team stack counter, and a role-insecure tag (§9).

---

## 2. Data and scope

| Source | What it gives | Rows used |
|---|---|---:|
| `CLA-410_scripts/tl_nfl.jsonl` (sibling, Dec 27) | Placed NFL ticket-legs with leg outcome, ticket result, ticket miss count, price paid | 1,054 receiving ticket-legs → **570 unique contracts** (ticker × side) |
| `CLA-066_scripts/pg.jsonl` | nflverse 2026 player-games through week 15 + 4 week-16 games | as-of twins and realized boxes |
| `CLA-133_scripts/fr.jsonl` | CLA-081 research-model rung probabilities | 196 placed legs on ladder rungs |
| `CLA-318_scripts/pp2.jsonl` | 9,363 WR/TE player-games 2022–2026 with model floors and strict rank | historical walk-forward |
| `CLA-088_scripts/legs_u.jsonl` | Dabble graded legs | 34 NFL receiving legs |

- **Price field.** In the CLA-410 ledger `a` (price paid) and `m` are identical on every row, so "price" here means the ask paid. CLA-103 found the ask about 1 point above a calibrated mid. All gaps below would be about 1 point less negative against the mid.
- **Audit gap [M].** 152 of 570 placed receiving contracts have no recorded price: **145 of 312 graded YES legs**, but only 3 of 253 NO legs. Calibration statements on YES legs therefore rest on 167 priced legs.
- **Player join [M].** All 570 contracts matched exactly one nflverse player id (rule in README). Spot checks: T.J. Hockenson, Amon-Ra St. Brown, Cyrus Allen.
- **Boxes.** 531 contracts have a realized box. The 39 without one are mostly the December 26 games WAS@MIN and CIN@IND. Their outcomes are graded, but their mechanism is unlabeled.
- **Leakage control.** All twins use the team's previous 8 regular-season games strictly before the leg's week. Mechanism labels (§4) use realized data and are diagnostics only.
- **Scope.** NFL only: the receiving-target topic exists only in the NFL among the six core sports. No other sport appears in any table.

---

## 3. Post-mortem baseline: placed receiving legs [M]

Hit rate is over all graded legs. Price and gap are over priced legs. z is clustered by Kalshi game.

| Class | Graded | Games | Hit | Priced | Price | Gap | z | Brier at price |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All receiving | 565 | 58 | 78.9% | 418 | 83.4c | −1.9 | −0.8 | 0.135 |
| Standard YES floor | 219 | 35 | 72.1% | 109 | 78.4c | −2.2 | −0.4 | 0.169 |
| `*PROT` YES floor | 93 | 10 | 73.1% | 58 | 86.0c | **−17.0** | **−2.0** | 0.220 |
| ├ `*PROT` receptions | 35 | 6 | 80.0% | | 88.4c | −7.6 | −1.1 | 0.145 |
| └ `*PROT` receiving yards | 58 | 7 | 69.0% | | 84.0c | **−24.6** | **−2.6** | 0.281 |
| NO ceiling | 253 | 36 | 87.0% | 250 | 85.0c | +1.8 | +1.1 | 0.100 |

There were 5 voids, all `*PROT` or standard YES legs on December 20–24 (for example, St. Brown 4+ and 5+ receptions on Dec 20).

**Price band × class, YES legs [M]**

| Class | Price band | Legs | Games | Hit | Price | Gap | z |
|---|---|---:|---:|---:|---:|---:|---:|
| `*PROT` | < 85c | 25 | 7 | **52.0%** | 80.1c | **−28.1** | −2.32 |
| `*PROT` | 85–90c | 17 | 4 | 70.6% | 87.4c | −16.9 | −2.51 |
| `*PROT` | 90–96c | 11 | 5 | 90.9% | 92.2c | −1.3 | −0.13 |
| `*PROT` | ≥ 96c | 5 | 2 | 100% | 96.8c | +3.2 | (2 clusters) |
| Standard | < 85c | 74 | 29 | 68.9% | 73.7c | −4.8 | −0.70 |
| Standard | 85–90c | 27 | 17 | 92.6% | 86.8c | +5.8 | +1.13 |
| Standard | 90–96c | 7 | 5 | 85.7% | 92.4c | −6.7 | −0.44 |
| Standard | ≥ 96c | 1 | 1 | 100% | 99c | | |

These numbers match the standing finding that `*PROT` YES legs need 96c or more [P: CLA-276, CLA-296, CLA-394]. They also add that the `*PROT` receiving gap sits almost entirely under 90c. The z values with fewer than 8 clusters are unreliable and are shown only for direction.

---

## 4. Why the legs missed: realized mechanism [M]

Labels use realized data: `dsh` = realized share − as-of 8-game share; team volume = realized team targets ÷ team 8-game mean.

**YES floors (312 graded: 226 hits, 86 misses)**

| Label | Misses | Share of boxed misses | Hits with same label |
|---|---:|---:|---:|
| `share_drop` (dsh ≤ −0.06) | 37 | 50% | 24 |
| `efficiency` | 18 | 24% | 125 |
| `team_vol_drop` (≤ 0.80 × mean) | 16 | 22% | 49 |
| `zero_tgt` | 3 | 4% | 0 |
| no box (Dec 26 games) | 12 | | 28 |

| Mean on boxed legs | Hits | Misses |
|---|---:|---:|
| Realized − as-of share | +3.9 pts | **−7.1 pts** |
| Targets − expected (as-of share × realized team targets) | +0.99 | **−2.10** |
| Team volume ratio | 1.005 | 0.867 |
| Yards per target | 9.5 | 4.35 |

**NO ceilings (253 graded: 220 hits, 33 misses):** 16 `share_spike` (48%), 6 `team_vol_spike` (18%), 11 efficiency (33%). Misses averaged 11.7 yards per target, against 6.75 for hits.

**Is the share drop predictable before the game? [M]** These are share-drop rates (dsh ≤ −0.06) on 277 boxed YES legs:

| Pre-game split | Flagged | Rest |
|---|---:|---:|
| Role-insecure R7 (§6) | 26.6% (94) | 24.0% (183) |
| Share volatility `tssd ≥ 0.08` | 27.7% (94) | 23.5% (183) |
| High share `ts ≥ 0.22` | **36.0%** (100) | 18.6% (177) |

The dominant miss mechanism is a realized share collapse, but the available twins do not forecast it. The high-share row is mean reversion, not a signal: a 6-point drop is easier from a 25% base. This repeats CLA-133's required-fidelity bar [P]: a pre-game share feature must add about 7 R² points on next-game share before it can lift the 90% set. The free stand-ins (pool share, air-yards share) add under 1 point. First-read share proper (FTN `read_thrown`) remains untestable here.

**Game concentration [M].** The 86 YES misses fall in 43 games, but 6 games hold 34 of them (40%):

| Game | YES misses | Mechanism |
|---|---:|---|
| NE@KC (Dec 21) | 9 | 4 share drop, 5 team volume |
| CIN@IND (Dec 26) | 6 | no box |
| WAS@MIN (Dec 26) | 6 | no box |
| GB@CHI (Dec 25) | 5 | 4 team volume |
| DAL@LAR (Dec 20) | 4 | 4 share drop |
| DET@MIN (Dec 20) | 4 | 3 share drop |

---

## 5. Target-share cells on placed legs [M]

Columns: graded legs, games, hit, misses, priced legs, price, gap vs price, game-clustered z.

**YES floors**

| Cell | n | G | Hit | Miss | Priced | Price | Gap | z |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 312 | 73 | 72.4% | 86 | 167 | 81.0c | −7.4 | −1.38 |
| ts < 0.13 | 22 | 12 | 59.1% | 9 | 16 | 76.1c | −19.8 | −1.44 |
| ts 0.13–0.19 | 115 | 44 | 71.3% | 33 | 78 | 79.7c | −9.2 | −1.05 |
| ts 0.19–0.26 | 114 | 42 | 83.3% | 19 | 54 | 84.7c | −1.3 | −0.20 |
| ts ≥ 0.26 | 59 | 37 | 57.6% | 25 | 19 | 80.0c | −6.3 | −0.68 |
| WR/TE rank 1 | 124 | 57 | 70.2% | 37 | 57 | 80.6c | −3.4 | −0.53 |
| WR/TE rank 2 | 87 | 42 | 78.2% | 19 | 46 | 82.4c | −2.0 | −0.26 |
| WR/TE rank 3+ | 84 | 36 | 69.0% | 26 | 56 | 79.7c | −13.6 | −1.60 |
| RB | 17 | 10 | 76.5% | 4 | 8 | 85.4c | −22.9 | −1.48 |
| WR rank 3+ | 66 | 28 | 72.7% | 18 | 45 | 80.3c | −11.4 | −1.13 |
| Missed team's previous game | 9 | 8 | 66.7% | 3 | 6 | 80.6c | −14.0 | −0.64 |
| Fewer than 6 games in window | 59 | 30 | 64.4% | 21 | 28 | 80.9c | −16.6 | −1.11 |
| WR air-yards share ≥ 0.30 | 104 | 55 | 69.2% | 32 | 39 | 82.2c | −5.3 | −0.81 |
| `*PROT`, ts < 0.19 | 41 | 10 | 68.3% | 13 | 29 | 83.8c | −25.2 | −1.76 |
| `*PROT`, ts ≥ 0.19 | 52 | 9 | 76.9% | 12 | 29 | 88.1c | −8.8 | −1.13 |

The 3-game share-trend cells (down z +7.1 on 9 priced games; up −0.2) are small-cluster artifacts and are not used.

**NO ceilings**

| Cell | n | G | Hit | Miss | Price | Gap | z |
|---|---:|---:|---:|---:|---:|---:|---:|
| all | 253 | 36 | 87.0% | 33 | 85.0c | +1.8 | +1.10 |
| ts < 0.13 | 116 | 29 | 87.9% | 14 | 87.1c | +0.8 | +0.34 |
| ts 0.13–0.19 | 48 | 20 | **95.8%** | 2 | 87.5c | **+8.3** | **+3.39** |
| ts 0.19–0.26 | 51 | 26 | 76.5% | 12 | 80.6c | −4.6 | −0.79 |
| ts ≥ 0.26 | 37 | 17 | 86.5% | 5 | 81.2c | +4.9 | +0.76 |
| WR rank 3+ | 87 | 24 | 90.8% | 8 | 88.3c | +2.5 | +0.83 |
| Deep WR (air-yards ≥ 0.30) | 55 | 24 | 87.3% | 7 | 83.6c | +3.5 | +0.50 |
| Missed previous game | 15 | 7 | 80.0% | 3 | 90.0c | −10.0 | −1.02 |

The NO 0.13–0.19 band is the only placed cell past |z| 3 on 20 or more clusters. It is post hoc: one band of four, chosen after looking, with no monotone pattern across bands. It goes to the ledger, not the shadow feed.

---

## 6. Two-sided counterfactuals [M]

### 6.1 Leg level

Each rule vetoes the flagged legs. "Caught" = misses removed. "Passed winners" = hits removed.

| Rule (pre-game) | Flagged | Caught | Passed winners | Hit flagged | Price flagged | Hit rest | Price rest |
|---|---:|---:|---:|---:|---:|---:|---:|
| R1 WR rank 3+ (YES) | 66 | 18 | 48 | 72.7% | 80.3c | 79.8% | 83.8c |
| R2 ts < 0.13 (YES) | 22 | 9 | 13 | 59.1% | 76.1c | 79.7% | 83.7c |
| R3 fewer than 6 games (YES) | 59 | 21 | 38 | 64.4% | 80.9c | 80.6% | 83.6c |
| R4 missed previous game (YES) | 9 | 3 | 6 | 66.7% | 80.6c | 79.1% | 83.5c |
| R5 `*PROT` with ts < 0.19 | 41 | 13 | 28 | 68.3% | 83.8c | 79.8% | 83.4c |
| R6 deep-WR NO 75+/100+ yards | 47 | 6 | 41 | 87.2% | 87.0c | 78.2% | 83.0c |
| **R7 role-insecure (R1 ∪ R2 ∪ R3 ∪ R4)** | 106 | 34 | 72 | 67.9% | 80.3c | 81.5% | 84.0c |
| R8 rank-1 only (YES) | 188 | 49 | 139 | 73.9% | 81.2c | 81.4% | 84.2c |

"Rest" includes NO legs, so its hit rate is higher by construction. The like-for-like YES comparison against price is:

| Rule | YES priced legs | Hit | Price | Gap | z |
|---|---:|---:|---:|---:|---:|
| R7 flagged | 63 | 68.3% | 80.3c | −12.0 | −1.37 |
| Not flagged | 104 | 76.9% | 81.5c | −4.5 | −0.85 |
| Difference | | | | −7.5 | ≈ −0.7 |

**R7 within price bands:**

| Price band | R7 flagged | Not flagged |
|---|---|---|
| < 85c | 58.1% vs 76.2c (43 legs, 25 games, z −1.99) | 69.6% vs 74.6c (56 legs) |
| 85–90c | 91.7% vs 87.0c (12 legs) | 81.3% vs 87.1c (32 legs) |
| 90–96c | 85.7% vs 91.3c (7 legs) | 90.9% vs 92.9c (11 legs) |

The R7 deficit lives under 85c, the band a price floor removes anyway. At 85–90c the flagged legs out-hit.

### 6.2 Ticket level

A losing ticket is rescued only if every one of its misses (across all sports) is a flagged leg. A winning ticket is "touched" if it contains a flagged hit that a veto would have forced out.

| Rule | Tickets with receiving legs | Won | Rescued | Losers touched | Winners touched (flagged hits) |
|---|---:|---:|---:|---:|---:|
| R1 | 130 | 2 | 0 | 27 | 1 (1) |
| R2 | 130 | 2 | 0 | 14 | 0 |
| R3 | 130 | 2 | 0 | 28 | 1 (1) |
| R4 | 130 | 2 | 0 | 10 | 1 (1) |
| R5 | 130 | 2 | 0 | 17 | 0 |
| R6 | 130 | 2 | **1** | 7 | 2 (6) |
| R7 | 130 | 2 | 0 | 37 | 1 (1) |
| R8 | 130 | 2 | 0 | 46 | 1 (1) |

**Ticket miss distribution [M].** The misses-per-ticket histogram (misses: tickets) is 0:3, 1:5, 2:7, 3:6, 4:12, 5:11, 6:15, 7:15, 8:12, 9:12, 10:13, 11:9, 12:3, 13:2, 14:4, 15:1. Ticket sizes are min 3, quartiles 30 / 37 / 52, max 150.

**Near misses [M].** 12 losing tickets missed by 2 legs or fewer. In only 4 of them were all the misses receiving legs, and every one was a NO ceiling:
- `MH527OO6A` (Nov 15, 56 legs): one miss, P. Washington NO 150+ yards, a team-volume spike. This is R6's single rescue.
- `L3CEE6RLF`, `O6Z5PDBOT`, `EQHM5AIM6` (Nov 23, 3–4 legs): WAS receivers' NO 2+ / 3+ / 4+ receptions and NO 25+ / 30+ yards, plus Gesicki NO 10+ yards. These are tight player NO ceilings, which current standing orders already ban.

None of the 12 near misses lost on a YES receiving floor.

**R6 two-sided arithmetic.** R6 rescues 1 loser, and only if the replacement leg also hits (about 0.87). It forces 6 winning legs out of the 2 winning tickets, which survive their replacements with probability about 0.87³ ≈ 0.66 each. The net effect is about +0.2 tickets over the whole period, on a flag that is null at leg level. It is not worth a rule.

### 6.3 Passed winners: what the pool offered [M]

There is no priced universe of unplaced NFL receiving legs on disk: the forward tracker has no `KXNFLREC` rows. As a stand-in, the research-model floors in `pp2.jsonl` for 2026 weeks 4–15 hit as follows:

| Model floor | Role class | Legs | Hit | Model p |
|---|---|---:|---:|---:|
| 90% | secure (rank 1, ts ≥ 0.19, 8 games) | 192 | **93.2%** | 92.9% |
| 90% | middle | 96 | 91.7% | 92.7% |
| 90% | R7-flagged | 25 | 88.0% | 92.1% |
| 85% | secure | 260 | 90.0% | 89.3% |
| 85% | middle | 264 | 86.0% | 88.1% |
| 85% | R7-flagged | 110 | 93.6% | 88.1% |

About 16 secure 90% floors per week were available and hit 93%. The placed YES receiving legs hit 72%. The difference is rung and price selection (mean price 81c, with 59% of priced YES legs under 85c), not the share signal: within 2026, the R7 flag *out*-hit at 85%.

---

## 7. Same-team stacking [M]

One contract per player (the highest-priced, safest rung), grouped by team-game.

| YES floors per team-game | Legs | Team-games | Hit | Price | Gap |
|---|---:|---:|---:|---:|---:|
| 1 | 25 | 25 | 76.0% | 78.7c | −2.7 |
| 2 | 44 | 22 | 72.7% | 80.5c | −7.8 |
| 3+ | 46 | 14 | 71.7% | 83.5c | **−11.8** |

| Side | Multi-leg team-games | Legs | Observed misses | Expected at price | Dispersion Σ(x−e)²/Σv |
|---|---:|---:|---:|---:|---:|
| YES | 36 | 90 | 25 | 16.2 | **1.84** |
| NO | 47 | 157 | 17 | 19.7 | 0.97 |

By a hand estimate, the mean bias (25 misses observed vs 16.2 expected) accounts for only about 0.16 of the YES dispersion, so roughly 1.7 remains, a χ² of about 60 on 36 df. This is the team-volume mechanism from §4: one pass-light script sinks every receiver on that team. CLA-318 found same-team floors independent *against the research model* over 2022–2026 [P: +0.004 ± 0.015]. Here the dependence shows *against the price* in a 61-team-game placed sample that includes NE@KC and GB@CHI. Treat it as an exposure-ledger fact to test forward, not a calibrated correlation.

---

## 8. Historical walk-forward of the share flags (2022–2026 panel) [M]

From `pp2.jsonl`, research-model floors, week-clustered. In the walk-forward, the offset is the flagged group's mean (y − p) over prior seasons, added to p in the test season. "Brier gain" = old − new (×10⁻⁴; positive helps).

| Floor | Flag | Flagged n | Hit | Model p | Gap | z | WF Brier gain 2023 / 2024 / 2025 / 2026 | 2026 test gap |
|---|---|---:|---:|---:|---:|---:|---|---:|
| 80% | R7 | 1,201 | 81.6% | 84.0% | −2.4 | −2.15 | −2 / −7 / +17 / −27 | +2.5 |
| 85% | R7 | 845 | 85.6% | 88.1% | −2.5 | −1.97 | +17 / −4 / +21 / −23 | +1.7 |
| 90% | R7 | 286 | 89.5% | 92.5% | −3.0 | −1.69 | +11 / +7 / −5 / +32 | −8.5 |
| 85% | WR rank 3+ | 715 | 85.3% | 88.1% | −2.8 | −2.07 | +20 / +8 / +9 / −16 | +0.6 |
| 85% | ts < 0.13 | 35 | 88.6% | 86.7% | +1.9 | +0.33 | | |
| 85% | fewer than 6 games | 68 | 80.9% | 88.3% | −7.5 | −1.61 | −435 / +31 / +23 / +158 | −19.2 |
| 85% | missed previous game | 115 | 84.3% | 88.3% | −4.0 | −1.10 | −93 / −54 / +96 / −215 | +11.4 |

The f90 pass stopped after the R7 row (a component group with an empty training fold), so components are shown at 80% and 85% only. The R7 signal is essentially the CLA-318 third-option-WR effect [P]. It is negative pooled, but unstable out of sample, and in 2026 it reverses at 80% and 85%. It does not clear any promotion bar.

---

## 9. Fixes, ranked by impact on winning each leg

| # | Fix | Evidence [M] | Status |
|---|---|---|---|
| F1 | **Price floor for NFL receiving YES legs**: no standard YES receiving floor under 85c, and no `*PROT` YES receiving floor under 96c (the current rule; 90c is the measured cliff here) | < 85c: 64.6% vs 75.3c on 99 legs. `*PROT` < 90c: 59.5% vs 83.1c on 42 legs (25 + 17 combined). ≥ 85c: 86.8% vs 89.3c. | Restates standing rule CLA-276/296/394. Add a pre-bet audit row (below). |
| F2 | **Same-team YES receiving stack counter**: at most 2 YES receiving floors per team-game per ticket, counted as one correlated exposure unit. If the next-safest choice is a third teammate, switch game, not rung. | 3+ stacks −11.8 pts; dispersion 1.84 (YES) vs 0.97 (NO); 40% of YES misses in 6 games | Shadow (pre-registered §10.5) |
| F3 | **Role-insecure tag (R7)** as a tie-breaker between otherwise equal candidates, never a veto | Placed −12.0 vs −4.5 (z ≈ −0.7); history −2.5 at 85% (z −2.0); WF 2 of 4 folds positive; 2026 reversed | Shadow tag only |
| F4 | **Retire the deep-WR NO-ceiling haircut lead** (CLA-133/223) | Placed 87.2% vs 87.0c on 47 legs; 1 ticket rescued vs 6 winning legs forced out | Fails its first real-ticket check. Keep the pre-registered forward test to its sunset, then close. |
| F5 | **Post-mortem schema**: log `dsh`, team volume ratio, targets − expected and the mechanism label for every graded receiving leg | §4 decomposition: share drop 50%, team volume 22%, efficiency 24% | Audit-only (no betting effect) |
| F6 | **Record the price on every placed YES leg** | 145 of 312 graded YES receiving legs unpriced | Audit-only |
| F7 | **Data**: FTN `read_thrown` is still absent. Until it arrives, no first-read feature can meet the required-fidelity bar (about 7 R² points). | [P] CLA-133, CLA-223 | Data request |

**Dabble 16-leg [M].** Only 34 NFL receiving legs appear in graded Dabble slips (Oct 29 – Dec 17). Box grading agrees with all 6 already-settled grades. They hit 22 of 34 (64.7%) against a mean model p of about 0.57. R7-flagged legs hit 9 of 13, against 13 of 21 for the rest. Dabble NFL receiving legs are rare and nowhere near 90% floors, so this topic cannot move 16-leg accuracy. Dabble slips stay exactly 16 legs, and nothing here changes their construction.

**Combo multiplier efficiency.** A YES receiving floor bought at 75c spends about 1.33× of multiplier per leg but hit 64.6%, which is a waste of about 10 points of probability per leg. Moving these legs to 85c+ floors, or replacing them with a different player's safer rung, buys more ticket probability per unit of multiplier than any share rule.

---

## 10. Implementable output

### 10.1 Feature definitions (all as-of the kickoff week W; team's previous 8 regular-season games)

| Field | Definition |
|---|---|
| `ts8` | Σ player targets ÷ Σ team targets over window games in which the player recorded a stat row |
| `ts8_all` | Same over all 8 team games (0 targets when absent) |
| `rk_wt8` | 1 + count of team WR/TE with more window targets (QBs excluded) |
| `np8` | Window games with a player row |
| `played_prev` | Player had a row in the team's previous game |
| `ays8` | Player air yards ÷ team air yards over games played |
| `tssd8` | Sample SD of per-game share over games played |
| `role_insecure` | `ts8 < 0.13` or (`pos == WR` and `rk_wt8 ≥ 3`) or `np8 < 6` or `not played_prev` |
| `stack_k` | Count of distinct players with a YES receiving floor on the same ticket, team and game |
| `px_floor_ok` | Standard YES: `ask ≥ 0.85`; `*PROT` YES: `ask ≥ 0.96` |
| post-mortem only: `dsh` | realized game share − `ts8` |
| post-mortem only: `vol_ratio` | realized team targets ÷ team 8-game mean targets |
| post-mortem only: `mech` | as defined in the README (`share_drop`, `team_vol_drop`, `efficiency`, `zero_tgt`; NO side `share_spike`, `team_vol_spike`, `efficiency`) |

### 10.2 Pseudocode (shadow only)

```
for ticket in candidate_tickets:
    for leg in ticket.legs where leg.series in {KXNFLREC, KXNFLRECYDS, *PROT variants}:
        tw = twins(leg.player_id, leg.team, leg.week)          # strictly before kickoff week
        flags = []
        if leg.side == "yes" and not px_floor_ok(leg):  flags.append("PX_FLOOR")
        if leg.side == "yes" and tw.role_insecure:      flags.append("ROLE_INSECURE")
        k = stack_k(ticket, leg.team, leg.game)
        if leg.side == "yes" and k >= 3:                flags.append("STACK3")
        emit shadow_row(leg, tw, flags, action="NONE", promoted=False)
after settlement:
    attach dsh, vol_ratio, mech, outcome to each shadow row
```

### 10.3 Prototype Python (not executed: Python was refused in this runner)

```python
"""CLA-412 shadow tagger for NFL receiving legs. Research only; never places or blocks bets."""
from dataclasses import dataclass, asdict
from typing import Iterable

PROT_MIN, STD_MIN = 0.96, 0.85

@dataclass
class Twins:
    ts8: float | None
    ts8_all: float | None
    rk_wt8: int
    np8: int
    played_prev: bool
    ays8: float | None
    tssd8: float | None

def twins(rows: list[dict], team: str, pid: str, week: int) -> Twins:
    """rows: nflverse player-game dicts (pid, pos, tm, w, tgt, ray) for one season, REG only."""
    team_rows = [r for r in rows if r["tm"] == team and r["w"] < week]
    weeks = sorted({r["w"] for r in team_rows})[-8:]
    win = [r for r in team_rows if r["w"] in weeks]
    tt = {w: sum(r["tgt"] for r in win if r["w"] == w) for w in weeks}
    tay = {w: sum(r.get("ray", 0) for r in win if r["w"] == w) for w in weeks}
    mine = {r["w"]: r for r in win if r["pid"] == pid}
    played = [w for w in weeks if w in mine]
    ts8 = (sum(mine[w]["tgt"] for w in played) / sum(tt[w] for w in played)
           if played and sum(tt[w] for w in played) > 0 else None)
    tot_all = sum(tt.values())
    ts8_all = sum(mine[w]["tgt"] for w in played) / tot_all if tot_all > 0 else None
    totals: dict[str, tuple[str, int]] = {}
    for r in win:
        if r["pos"] == "QB":
            continue
        pos, t = totals.get(r["pid"], (r["pos"], 0))
        totals[r["pid"]] = (pos, t + r["tgt"])
    my_t = totals.get(pid, ("", 0))[1]
    rk = 1 + sum(1 for p, (pos, t) in totals.items() if pos in ("WR", "TE") and t > my_t)
    shares = [mine[w]["tgt"] / tt[w] for w in played if tt[w] > 0]
    sd = None
    if len(shares) > 1:
        mu = sum(shares) / len(shares)
        sd = (sum((s - mu) ** 2 for s in shares) / (len(shares) - 1)) ** 0.5
    ay_den = sum(tay[w] for w in played)
    ays8 = sum(mine[w].get("ray", 0) for w in played) / ay_den if ay_den > 0 else None
    return Twins(ts8, ts8_all, rk, len(played), bool(weeks) and weeks[-1] in mine, ays8, sd)

def role_insecure(tw: Twins, pos: str) -> bool:
    return ((tw.ts8 is not None and tw.ts8 < 0.13) or (pos == "WR" and tw.rk_wt8 >= 3)
            or tw.np8 < 6 or not tw.played_prev)

def px_floor_ok(ask: float | None, is_prot: bool) -> bool | None:
    if ask is None:
        return None                       # audit gap: unpriced leg
    return ask >= (PROT_MIN if is_prot else STD_MIN)

def tag_ticket(ticket_id: str, legs: Iterable[dict], rows: list[dict], decision_ts: str) -> list[dict]:
    legs = list(legs)
    stack: dict[tuple, set] = {}
    for lg in legs:
        if lg["side"] == "yes":
            stack.setdefault((lg["game"], lg["team"]), set()).add(lg["pid"])
    out = []
    for lg in legs:
        tw = twins(rows, lg["team"], lg["pid"], lg["week"])
        k = len(stack.get((lg["game"], lg["team"]), set())) if lg["side"] == "yes" else 0
        flags = []
        pf = px_floor_ok(lg.get("ask"), lg["is_prot"])
        if lg["side"] == "yes" and pf is False:
            flags.append("PX_FLOOR")
        if lg["side"] == "yes" and pf is None:
            flags.append("UNPRICED")
        if lg["side"] == "yes" and role_insecure(tw, lg["pos"]):
            flags.append("ROLE_INSECURE")
        if k >= 3:
            flags.append("STACK3")
        out.append({"schema_version": "cla412.recv_pm.v1", "mode": "shadow", "ticket_id": ticket_id,
                    "leg_ticker": lg["ticker"], "side": lg["side"], "is_prot": lg["is_prot"],
                    "decision_ts": decision_ts, "player_id": lg["pid"], "pos": lg["pos"],
                    "team": lg["team"], "game": lg["game"], "week": lg["week"], "ask": lg.get("ask"),
                    **asdict(tw), "stack_k": k, "flags": flags, "action": "NONE", "promoted": False,
                    "stake_effect_usd": 0.0})
    return out
```

### 10.4 Shadow-output schema `cla412.recv_pm.v1` (one row per NFL receiving leg on a candidate or placed ticket)

| Field | Type | Notes |
|---|---|---|
| `schema_version` | str | `cla412.recv_pm.v1` |
| `mode` | str | always `shadow` |
| `ticket_id`, `leg_ticker`, `side`, `is_prot` | str/str/str/bool | |
| `decision_ts` | ISO PT | must precede kickoff |
| `player_id`, `pos`, `team`, `game`, `week` | | nflverse ids |
| `ask` | float \| null | null raises `UNPRICED` |
| `ts8`, `ts8_all`, `rk_wt8`, `np8`, `played_prev`, `ays8`, `tssd8` | | §10.1 |
| `stack_k` | int | YES receiving players, same ticket/team/game |
| `flags` | list[str] | `PX_FLOOR`, `UNPRICED`, `ROLE_INSECURE`, `STACK3` |
| `action` | str | always `NONE` |
| `promoted` | bool | always false |
| `stake_effect_usd` | float | always 0.0 |
| settlement add-on: `outcome` | `hit`/`miss`/`void` | written after grading only |
| settlement add-on: `dsh`, `vol_ratio`, `tgt_minus_exp`, `mech` | | post-mortem diagnostics; never fed back as features |

### 10.5 Pre-registered forward test and promotion criteria

- **Window:** NFL week 17 of 2026 through the end of the 2026 regular season and playoffs; extend into 2027 weeks 1–10 if the sample is short. The December 27+ holdout stays sealed for this brief and is not part of any fit.
- **Unit:** single contracts, never tickets. Clustered by team-game.
- **Hypotheses (one-sided, fixed now):**
  - H1 `STACK3`: YES floors with `stack_k ≥ 3` run below price by more than `stack_k ≤ 2` floors.
  - H2 `ROLE_INSECURE`: flagged YES floors at 85c+ run below price by more than unflagged floors at 85c+.
  - H3 `PX_FLOOR` (a confirmation of the standing rule): YES receiving floors under the floor run below price.
- **Promotion bar:** forward t ≥ 3.0 on the gap difference with at least 150 graded YES legs across at least 40 team-games, and a Brier gain at least 5 × 10⁻⁴ after the existing price anchor. The gain must have the same sign in each half of the window, and the hypothesis must survive Holm correction across H1–H3.
- **Then:** single-contract paper test before any ticket use, and Blaine's explicit yes before anything touches live parlays, Dabble slips or model code.
- **Kill:** H2 is retired if the forward gap difference is ≥ 0 after 100 legs. The deep-WR NO-ceiling lead (F4) closes at its CLA-223 sunset if still null.

---

## 11. Multiple-testing ledger entries (this brief)

| Block | Looks |
|---|---:|
| Placed-leg cells (§5) | 41 |
| Leg and ticket counterfactual rules (§6.1–6.2) | 8 |
| Price band × class and × R7 (§3, §6.1) | 18 |
| Stack size and dispersion (§7) | 5 |
| Share-drop predictability splits (§4) | 6 |
| Historical pooled and walk-forward (§8) | 66 |
| 2026 universe by role class (§6.3) | 6 |
| Dabble (§9) | 8 |
| **Total** | **≈ 158** |

Results at |z| ≥ 3: NO ts 0.13–0.19 (+3.39, post hoc), YES 3-game trend down (+7.13, 9 priced clusters), `*PROT` ≥ 96c (+3.33, 2 clusters), R7 ≥ 96c (+4.01, 3 clusters). Only the first has more than 10 clusters. None is promotable.

---

## 12. Limitations

- The placed sample is small and clustered: 58 games in total, but only 7–10 games for `*PROT` receiving legs, all December 20–26. Clustered SEs with fewer than about 15 clusters are optimistic.
- Price is the ask paid as recorded in the CLA-410 ledger. It is missing for 46% of graded YES legs, and the missing legs may differ from the priced ones (for example, early-season tickets).
- December 26 games (12 YES misses) have outcomes but no box, so §4 counts exclude them.
- Twins come from nflverse weekly rows. A player with no stat row in a game is treated as absent from that game. A dressed player with zero targets and no other stat is indistinguishable from an inactive one.
- "Passed winners" uses research-model floors, not quoted Kalshi rungs, because no priced universe of unplaced NFL receiving legs is on disk.
- First-read share itself (FTN `read_thrown`) remains untested. Every share feature here is a target-share proxy.
