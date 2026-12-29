# CLA-446: Failure-mode and post-mortem review: barrel % and pull-air-ball % vs park and wind (catalog row MLB-03)

Claude Architect, Worker 5. Written 2026-12-27, 10:30 to about 11:00 PM PT. Research only: no bets, no RFQs, no production edits, no SQLite database opened, no commit. Scripts, extracts and every program body as run: `research/claude_architect/reports/CLA-446_scripts/` (see its `README.md`).

This is the fourth brief on catalog row MLB-03, after CLA-167 (walk-forward), CLA-257 (prototype) and CLA-352 (leg-selection rules). Those found nothing to promote. This brief asks a different question: did our **settled tickets and graded legs** fail in ways connected to barrel rate, pull-air rate, park or wind, and what fix would have raised the hit rate?

---

## 0. Verdict

1. **Our placed history has almost no MLB exposure, so this post-mortem cannot pin a single realised loss on barrel, pull-air, park or wind.** The whole record is one Kalshi combo: 9 MLB moneyline legs on 2026-09-23, a $0.9945 stake, settled NO with 6 of 9 legs hitting. There are no MLB legs in the December ledgers (`legs_all.jsonl`: 0 of 8,440 rows), the forward tracker or the Dabble files. That ticket lost because of how it was built: nine legs at about 59.5c, unmodeled, not Protected. Park and wind had nothing to do with it. Today's rules (legs at 85%+, Protected Picks, `*PROT` YES props) would have blocked it.
2. **Two-sided counterfactuals on the proxy panel (MLB tail-total legs, 2024–2025, 3,993 games) do not support any wind, park or heat veto.** The best rule found in the data, a wind-out 10+ mph veto on NO Over at close + 7, avoids 44 misses but passes 415 winners. Net, it gains 10.6 hits over two seasons, which is 2.7 per 1,000 pool legs. Run as a walk-forward (rules chosen on 2024 and applied to 2025), the six rules that switched on netted **+5.3 hits on 857 flagged legs**. That is noise level, and two of the six lost.
3. **New in this brief: park scored against real 2026 Kalshi quotes.** I decoded the event ticker of all 28,034 2026 Kalshi strikeout legs (CLA-166 parquet, column 1) and joined each to its home park. Every row passed the key check. Results:
   - **Static park beliefs lose in both directions.** At Coors Field, YES strikeout floors at 90c+ went 47 for 47 against a 91.0c mid. A "Coors suppresses strikeouts, avoid K floors" rule would have passed 47 winners and avoided no misses. The opposite play, NO strikeout ceilings at Coors, hit 88.0% against a 93.4c mid. The market over-adjusted for Coors in 2026. But these are 2 of 150 park-by-class cells, and |z| about 2 is what multiplicity predicts.
   - **An as-of park strikeout factor fails walk-forward.** Across terciles there is no monotone pattern. The fitted slope came out the wrong sign in all five test months (May to September), and Brier was **74 millionths worse** than the mid. Park strikeout surprise does not persist: its split-half correlation across 30 parks was 0.18 (SE about 0.19).
4. **Coverage defect found:** CLA-352's game table `g352.jsonl` has **no Sutter Health Park games** (the 2025 Athletics home park), and its 2025 season stops at 2025-08-16. The wind files carry those 81 games, but the closing-total join dropped them. Two of the three misses on our one MLB ticket came in games that involved the Athletics or a wind-exposed park, and the panel cannot even see that park.
5. **What would actually have raised hit rates:** construction rules that already exist (85%+ legs, Protected, 2 to 4 legs), not a barrel, park or wind feature. On the topic itself, the only cheap fix is to the post-mortem pipeline. Today it tags all three MLB misses as `unmodeled` with no context. Add observed-weather and park tags so that a 2027 MLB slate can be audited (§7 to §9). **Nothing is proposed for live use.** The barrel × pull-side × wind batter test still needs pitch-level Statcast restored (CLA-167 §8.3, CLA-257).

---

## 1. Data inventory: what the post-mortem files hold for MLB

| Source | MLB rows | Note |
|---|---:|---|
| `data/real_kalshi_combos.jsonl` (2,284 rows) | 1 ticket, 9 legs | `KXMVECROSSCATEGORY-S20262329A4453E6-68983F1FB46`, backfilled from the 2026-11-30 settlements pull; `n_legs_with_model_fields` = 0 |
| `research/loss_autopsy/counterfactuals_all.jsonl` | 3 | The three misses of that ticket, `root_cause` = `model_market_disagreement`, `sub_tags` = `["unmodeled"]`, `prot_status` = `non-PROT` |
| `research/loss_autopsy/calibration_leakage_ledger.json` | 9 legs | `mlb|MONEYLINE|yes`: 6 of 9, Wilson 95% [0.354, 0.879], no model, cal or ask forecasts |
| `research/loss_autopsy/legs_all.jsonl` (8,440 rows, Dec 1–25) | 0 | |
| `leg_misses.jsonl`, `legs_context.jsonl`, `legs_causal_tags.jsonl` | 0 | |
| `research/forward_tracker/log.jsonl`, `results.jsonl` | 0 | |
| `data/real_bets/` (568 files, Oct–Dec 2026) | 0 | The `MLB` text in the Nov 2 SAFE25 ticket id is a random ticker substring |
| Dabble (`research/freebuff_runs/dabble_hedge_legs.csv`, `research/loss_autopsy/dabble_entries/`) | 0 | `data/dabble_board/*.json` ends 2026-11-14 |

**Proxy panels used instead (graded legs we did not bet):**

- **Panel T, MLB tail totals.** `CLA-352_scripts/g352.jsonl` gives 3,993 test games (2024: 2,344; 2025: 1,649, ending Aug 16). Each row has the first-pitch wind label, roof, temperature, close and final, plus the CLA-121 market-only model M0, fit on earlier seasons only. Legs: NO Over floor(close + k) + 0.5 ("ceiling", k = 7, 8, 9) and YES Over floor(close − k) + 0.5 ("floor", k = 5, 6). These are model-priced legs, not Kalshi quotes.
- **Panel K, 2026 Kalshi strikeout ladders.** `CLA-256_scripts/k_legs_2026.jsonl` (28,034 rungs, 2,379 games, 2026-03-25 to 09-27) with the pre-game bid and ask, the mid and the outcome, plus the **home park decoded here** (`CLA-446_scripts/k_park_2026.jsonl`). These are real Kalshi quotes. Barrel and pull-air are not strikeout features, so this panel tests the **park** half of the topic only.

What is not on disk: 2026 MLB weather (no 2026 schedule pull), 2026 Kalshi MLB total ladders, batter-level Statcast beyond one day (2025-07-04), a park-orientation table and a park home-run factor by batting side. So no realised leg can be tied to barrel % or pull-air % directly. CLA-167 and CLA-257 established this, and nothing has changed since.

---

## 2. Settled-ticket autopsy: the 2026-09-23 MLB moneyline combo

| Leg (YES) | Park | Final | Outcome |
|---|---|---|---|
| MIL at PHI, MIL | Citizens Bank Park | — | hit |
| TB at NYY, NYY | Yankee Stadium | — | hit |
| CLE at BOS, BOS | Fenway Park | — | hit |
| CIN at ATL, ATL | Truist Park | — | hit |
| MIA at CHC, **CHC** | **Wrigley Field** | MIA 3, CHC 2 | **miss** |
| AZ at COL, AZ | Coors Field | — | hit |
| LAA at ATH, **LAA** | **Sutter Health Park** | LAA 3, ATH 7 | **miss** |
| HOU at SEA, SEA | T-Mobile Park | — | hit |
| SD at LAD, **LAD** | **Dodger Stadium** | SD 5, LAD 1 | **miss** |

Ticket facts (settlement row): 100 contracts at $0.0093, cost $0.93, fee $0.0645, stake **$0.9945**, max payout $100, settled 2026-09-24 02:43 UTC, P&L **−$0.9945**. Placement time unknown (no fill in `/portfolio/fills`).

**Pricing arithmetic.** A combo price of 0.93c over 9 legs implies a geometric-mean leg price of **0.5947**. With nine independent legs at 0.595, P(all 9) = 0.94%, so the price was fair before the 6.9% fee. P(at least 6 of 9) = 0.47. Six hits is the most likely result. The ticket did exactly what its price said it would.

**Attribution to the topic.**

- *Wind and park:* the misses came at Wrigley (the most wind-exposed park in the league), Sutter Health Park (an open-air minor-league park) and Dodger Stadium. All three are open-air, but so were seven of the nine games. There is no 2026 wind label on disk for that date, so a wind tag cannot be checked.
- *Moneyline mechanics:* both teams bat in the same wind and the same park. For a moneyline leg, a park or wind effect only matters through an asymmetry such as a fly-ball starter against a ground-ball starter, or a pull-heavy lineup against a balanced one. Testing that needs starter batted-ball profiles and lineups, which are not on disk. The scores (5, 10 and 6 total runs) give no sign of a wind blowout. The CHC loss was a 3–2 game.
- *Classification:* **construction failure, not a feature failure.** The ticket would fail every current gate: nine legs under 85%, no Protected Picks, no model fields. The fix that would have raised its hit rate is the existing rule set. Re-pricing it as a 3-leg ticket of 92% legs gives a 77.9% hit rate, against 0.94%.

**Post-mortem pipeline defect (on topic):** `counterfactuals_all.jsonl` gives each MLB miss `context_signals = [unmodeled]` and nothing else. The tagger has no MLB context at all: no park, roof, temperature or wind, and no flag saying whether weather was observed or forecast. §7 to §9 specify the tags, so that any 2027 MLB leg gets a reviewable context row.

---

## 3. Panel T: two-sided counterfactuals for wind, park and heat on MLB tail totals

Test seasons 2024 and 2025. Each leg's probability is M0 (CLA-121, fit only on earlier seasons). "Excess" = hit rate − M0 (points). z is date-clustered (realized residuals). The "replacement" is an unflagged leg of the same class from the same seasons.

### 3.1 Flag tables (hit %, M0 %, z)

| Rule (veto the flagged leg) | 2024 flagged n / hit / M0 / z | 2025 flagged n / hit / M0 / z | Pooled flagged hit vs M0 (z, Brier) | Pooled unflagged hit vs M0 |
|---|---|---|---|---|
| C7 out10 (NO Over close+7, wind out ≥ 10) | 271 / 90.04 / 92.71 / −1.35 | 188 / 90.96 / 92.40 / −0.75 | 90.41 vs 92.58 (−1.53, 0.0863) | 92.73 vs 92.74 |
| C8 out10 | 271 / 93.73 / 94.69 / −0.69 | 188 / 92.02 / 94.66 / −1.42 | 93.03 vs 94.68 (−1.47, 0.0646) | 94.91 vs 94.79 |
| C9 out10 | 271 / 95.94 / 96.13 / −0.16 | 188 / 95.21 / 96.28 / −0.71 | 95.64 vs 96.19 (−0.59) | 96.41 vs 96.28 |
| C8 any wind out | 786 / 95.42 / 94.69 / +0.97 | 530 / 93.77 / 94.66 / −0.91 | 94.76 vs 94.67 (+0.14) | 94.66 vs 94.83 |
| C8 out10 outside Bay parks | 185 / 94.05 / 94.43 / −0.22 | 156 / 91.03 / 94.52 / −1.64 | 92.67 vs 94.47 (−1.34) | 94.88 vs 94.81 |
| C8 Oracle + Coliseum | 155 / 93.55 / 95.14 / −0.81 | 57 / 94.74 / 95.21 / −0.16 | 93.87 vs 95.16 (−0.79) | 94.74 vs 94.76 |
| C8 roof closed / dome | 448 / 92.86 / 94.93 / −1.62 | 262 / 96.18 / 94.84 / +1.05 | 94.08 vs 94.90 (−0.87) | 94.82 vs 94.75 |
| C8 hot (≥ 85 °F, open air) | 281 / 93.24 / 94.34 / −0.72 | 245 / 92.65 / 94.32 / −1.02 | 92.97 vs 94.33 (−1.22, 0.0651) | 94.95 vs 94.85 |
| C8 Coors Field | 78 / 92.31 / 92.90 / −0.20 | 47 / 89.36 / 93.45 / −0.92 | 91.20 vs 93.11 (−0.76) | 94.80 vs 94.83 |
| C8 Wrigley Field | 79 / 97.47 / 94.51 / +1.62 | 58 / 91.38 / 94.97 / −0.97 | 94.89 vs 94.70 (+0.10) | 94.68 vs 94.78 |
| C8 Sutter Health Park | 0 | 0 | — (not in panel, §5) | |
| F6 in10 (YES Over close−6, wind in ≥ 10) | 102 / 96.08 / 94.53 / +0.82 | 82 / 89.02 / 95.66 / −1.94 | 92.93 vs 95.03 (−1.13) | 95.41 vs 94.58 |
| F5 in10 | 102 / 91.18 / 90.27 / +0.33 | 82 / 84.15 / 91.50 / −1.89 | 88.04 vs 90.82 (−1.20) | 90.42 vs 90.03 |
| F6 hot | 281 / 94.31 / 93.27 / +0.79 | 245 / 93.06 / 93.90 / −0.49 | 93.73 vs 93.56 (+0.15) | 95.53 vs 94.75 |
| F6 Coors Field | 78 / 84.62 / 90.64 / −1.46 | 47 / 87.23 / 88.50 / −0.26 | 85.60 vs 89.84 (−1.34, 0.1243) | 95.60 vs 94.75 |
| F6 Wrigley Field | 79 / 93.67 / 94.84 / −0.43 | 58 / 96.55 / 95.16 / +0.57 | 94.89 vs 94.98 (−0.05) | 95.31 vs 94.58 |

Reading: no cell reaches |z| = 2. The wind-out signs on ceilings are consistent but small, matching CLA-167, CLA-257 and CLA-352. The wind-in floor lead from CLA-167 flips sign between seasons. The new heat cell (≥ 85 °F open air, the carry-physics proxy for barrels travelling farther) is negative in both seasons (−1.1 and −1.7 points) at z −1.2 pooled. That is the same size as wind out, and it overlaps it partly. Coors floors miss 4.2 points more than M0, but M0 is known to be miscalibrated at high closes (CLA-167 trap: centre by close band). Unflagged floors in the same table run +0.8 points above M0, so the class is not centred.

### 3.2 Two-sided counts (pooled 2024 + 2025)

| Rule | Flagged legs | Misses avoided | Winners passed | Net hits vs unflagged replacement | Net per 1,000 pool legs | 2024 excess (pts) | On in 2025? | 2025 net if on |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| C7 out10 | 459 | 44 | 415 | +10.6 | +2.67 | −2.67 | yes | **+3.5** (188 legs) |
| C8 out10 | 459 | 32 | 427 | +8.6 | +2.16 | −0.96 | no | 0 |
| C9 out10 | 459 | 20 | 439 | +3.5 | +0.89 | −0.19 | no | 0 |
| C8 any out | 1,316 | 69 | 1,247 | −1.3 | −0.33 | +0.73 | no | 0 |
| C8 out10 non-Bay | 341 | 25 | 316 | +7.5 | +1.89 | −0.38 | no | 0 |
| C8 Bay parks | 212 | 13 | 199 | +1.8 | +0.46 | −1.59 | yes | **−0.2** (57) |
| C8 roof | 710 | 42 | 668 | +5.3 | +1.32 | −2.07 | yes | **−5.3** (262) |
| C8 hot | 526 | 37 | 489 | +10.4 | +2.61 | −1.10 | yes | **+5.3** (245) |
| C8 Coors | 125 | 11 | 114 | +4.5 | +1.13 | −0.59 | no | 0 |
| C8 Wrigley | 137 | 7 | 130 | −0.3 | −0.07 | +2.96 | no | 0 |
| F6 in10 | 184 | 13 | 171 | +4.6 | +1.14 | +1.55 | no | 0 |
| F5 in10 | 184 | 22 | 162 | +4.4 | +1.10 | +0.91 | no | 0 |
| F6 hot | 526 | 33 | 493 | +9.5 | +2.37 | +1.04 | no | 0 |
| F6 Coors | 125 | 18 | 107 | +12.5 | +3.13 | −6.02 | yes | **+3.4** (47) |
| F6 Wrigley | 137 | 7 | 130 | +0.6 | +0.14 | −1.17 | yes | **−1.4** (58) |

How to read "net hits vs unflagged replacement": the flagged leg is swapped for an unflagged leg of the same class (the switch-games analogue of the switch-player rule). Net = flagged n × (unflagged hit − flagged hit). For floors at Coors the raw net mostly reflects price, not error: Coors floors carry a lower probability (M0 89.8% against 94.8%). Their error against M0 is −4.2 points.

**Walk-forward total (2025, the six rules 2024 switched on): +5.3 hits on 857 flagged legs, about +0.6 per 100 flagged legs.** Two of the six had negative nets, and the roof rule's 2024 shortfall reversed fully in 2025. This is the multiple-testing signature of selecting on noise.

**Ticket impact if the best pooled rule were on.** The C8 out10 veto raises the replaced leg by 1.88 points and touches 11.5% of legs, so the average leg gains 0.22 points. A 3-leg ticket of C8 ceilings (94.9% each, 85.5% ticket) gains **+0.6 points** (to 86.1%). That is in-sample. Out of sample, the walk-forward did not switch the rule on.

### 3.3 Sample size for any of these to be promotable

A 1.5-point shortfall at p = 0.93 has a per-leg SD of 0.255. A forward t of 3 needs (3 × 0.255 / 0.015)² ≈ 2,600 flagged legs. With a game-clustering design effect of about 1.3, that is about 3,400. There are about 270 wind-out-10 games a season, so **about 12 seasons**. This matches CLA-352's estimate of eleven. No wind, park or heat flag on totals can reach promotion from leg outcomes on any realistic timescale.

---

## 4. Panel K: park against real 2026 Kalshi strikeout quotes

Leg classes follow CLA-256 and CLA-166. **F90** = YES at ask ≥ 0.90. **C90** = NO with NO ask (1 − bid) ≥ 0.90. **F85** and **C85** = the 85–90c bands. **RT** = YES right tail at rung ≥ 8 that is in neither band. Probability = the mid (the leg-probability anchor, per the standing memory).

### 4.1 All parks, Coors and Sacramento (static, whole 2026 season)

| Class | All: n / hit / mid / z(date) | Coors (COL home) | Sacramento (ATH home) | Rest |
|---|---|---|---|---|
| F90 | 2,072 / 92.13 / 91.45 / +1.11 | 47 / **100.0** / 91.00 (z_null +2.16) | 73 / 91.78 / 91.69 / +0.03 | 1,952 / 91.96 / 91.45 / +0.80 |
| C90 | 5,552 / 92.15 / 93.17 / **−2.37** | 184 / **88.04** / 93.37 / −1.95 (game-clustered) | 193 / 91.19 / 93.21 / −0.75 | 5,175 / 92.33 / 93.16 / −1.95 |
| F85 | 1,494 / 85.01 / 86.07 / −1.06 | 46 / 86.96 / 85.88 / +0.21 | 45 / 82.22 / 86.12 / −0.68 | 1,403 / 85.03 / 86.07 / −1.01 |
| C85 | 2,169 / 86.26 / 86.35 / −0.13 | 81 / 81.48 / 86.14 / −1.17 | 75 / 85.33 / 86.43 / −0.27 | 2,013 / 86.49 / 86.36 / +0.17 |
| RT | 1,973 / 28.03 / 27.23 / +0.63 | 25 / 32.00 / 29.76 / +0.22 | 38 / **10.53** / 24.07 / −2.15 (game-clustered) | 1,910 / 28.32 / 27.26 / +0.80 |

Extremes by home park (excess, points): F90 runs from MIN −7.2 (62 legs) and SD −5.3 to DET +4.9 and COL +9.0. C90 runs from BAL −5.7, CLE −5.3 and COL −5.3 to NYM +3.2. With 30 parks × 5 classes = 150 cells, about 7 cells should reach |z| ≥ 2 by chance. The Coors and Sacramento cells are no more extreme than that.

**Two-sided counterfactuals for the a-priori park beliefs:**

| Prior belief applied as a rule | Misses avoided | Winners passed | Net vs a rest-of-league replacement |
|---|---:|---:|---:|
| "Coors suppresses strikeouts: veto YES K floors at 90c+ at Coors" | 0 | 47 | **−3.8 hits** (47 × (1 − 0.9196)) |
| "Coors suppresses strikeouts: prefer NO K ceilings at Coors" (as a booster) | — | — | **−7.9 hits** (184 × (0.9233 − 0.8804)) |
| "Hitter park, fewer strikeouts: veto YES right-tail Ks at Sacramento" | 34 | 4 | +6.8 hits on 38 legs (in-sample, one cell of 150) |

Both Coors beliefs lose, in opposite directions. The market already priced Coors strikeout suppression in 2026 and, if anything, priced too much. A static park rule built from public park factors would have cost hits.

### 4.2 Walk-forward as-of park factor

Definition: for pitcher-game g at home park H on date d, s_g = Σ over quoted rungs of (y − mid). The as-of factor is PF(H, d) = Σ_{g at H, date < d} s_g / (n_H,<d + 60). Positive means more strikeouts than the ladders priced at that park so far. Test window: 2026-05-01 to 09-27. Terciles of PF are cut at −0.032 and +0.058.

| Class | Low PF (K-suppressing so far): n / hit / mid | Middle | High PF (K-friendly so far) |
|---|---|---|---|
| F90 | 577 / 92.03 / 91.26 | 638 / 90.60 / 91.55 | 659 / 93.17 / 91.58 |
| C90 | 1,560 / 91.99 / 93.15 | 1,563 / 91.55 / 93.07 | 1,497 / **92.79** / 93.02 |
| F85 | 457 / 84.03 / 86.25 | 429 / 83.68 / 86.05 | 454 / 86.34 / 86.14 |
| C85 | 642 / 86.92 / 86.40 | 601 / 86.36 / 86.39 | 634 / 86.12 / 86.46 |

If the factor carried information, F90 would rise and C90 would fall from low to high. F90 is U-shaped, and C90 is *best* in the high-PF tercile, which is the wrong sign. **Two-sided:** vetoing F90 legs in the low-PF tercile would avoid 46 misses and pass 531 winners, a net −0.7 hits against a middle/high replacement. Vetoing C90 legs in the high-PF tercile would cost about 15 hits.

**Monthly walk-forward tilt** p′ = p + β · sign(class) · PF, with β fit by least squares on all earlier months:

| Test month | Train legs | Test legs | β | Brier mid | Brier tilt | Δ (millionths) |
|---|---:|---:|---:|---:|---:|---:|
| 2026-05 | 1,576 | 1,954 | −0.153 | 0.089801 | 0.090124 | +323 |
| 2026-06 | 3,530 | 2,091 | −0.022 | 0.082267 | 0.082231 | −36 |
| 2026-07 | 5,621 | 1,934 | −0.052 | 0.088470 | 0.088469 | −1 |
| 2026-08 | 7,555 | 2,183 | −0.045 | 0.086193 | 0.086201 | +8 |
| 2026-09 | 9,738 | 1,549 | −0.037 | 0.102495 | 0.102591 | +96 |
| **All** | | **9,711** | | | | **+74 (worse)** |

β is negative in every month: parks that ran K-friendly so far then ran slightly K-unfriendly, which is mean reversion. Park strikeout surprise has a split-half correlation of 0.182 across the 30 parks (March–June against July–September; SE about 0.19). Coors was positive in both halves (+0.07, then +0.19 strikeouts above the ladder per pitcher-game, on 72 and 74 games), but only about one SE each time.

### 4.3 Side finding (not park-driven): NO strikeout ceilings at 90c+ run 1.0 point short of the mid

C90 hit 92.15% against a 93.17c mid on 5,552 legs and 2,279 games (game-clustered z −2.44, independent-null z −3.02). Outside Coors and Sacramento it is still −0.83 points (z −1.95). The placer already drops player NO ceilings and the standing orders ban "player NO ceiling traps", so nothing changes. This is one more piece of 2026 evidence for the ban.

---

## 5. Coverage defects found (fix before any further MLB-03 brief)

1. **Sutter Health Park is missing from `g352.jsonl`.** The wind files (`CLA-167_scripts/wx.jsonl`, `CLA-257_scripts/gw.jsonl`) carry all 81 of its 2025 games, but none survive the closing-total join, probably because of a team-code mapping in the CLA-121 feature build. Every 2025 MLB-03 total-leg test so far (CLA-167, 257, 352 and this one) has excluded the Athletics' home park. It is open-air and its run environment is unlike the Coliseum's.
2. **The 2025 test season stops at 2025-08-16** (1,649 of about 2,430 games). Late-season weather (cooling, wind shifts) is absent from every 2025 cell.
3. **No 2026 weather and no 2026 Kalshi MLB total ladders.** Only strikeout ladders were decoded. Even a 2026 post-mortem of wind against real tail-total quotes cannot be run yet.
4. **No context in the post-mortem tagger for MLB** (§2). The three MLB misses carry only `unmodeled`.

---

## 6. Impact by priority lane

| Lane | Finding for barrel / pull-air / park / wind | Action |
|---|---|---|
| Protected star floors (`*PROT` YES) | No MLB `*PROT` leg has ever been placed. On 2026 strikeout floors (the closest MLB star floor), park adds nothing to the mid walk-forward, and the Coors floor belief was wrong-signed. | None. If MLB props return in 2027, rank by mid with `*PROT` mandatory; no park haircut. |
| Right-tail breakouts | Strikeout right tail overall +0.8 points vs the mid (z 0.6). Sacramento 4 of 38 is one cell of 150. | Watch-list tag only (`MLB_PARK_ATH_SAC`). |
| Independent extreme tail-total boosters | No MLB booster has ever been placed. Wind, heat and park vetoes are null walk-forward (§3). Same-slate MLB games are independent (CLA-352: residual pair correlation 0.0005). | Keep the CLA-352 wind-blind distance thresholds (NO Over at close + 9 for 96%). No wind veto, no wind-aware rung. |
| Dabble 16-leg accuracy | No MLB Dabble legs on disk. | If MLB is offered in 2027, Dabble stays at exactly 16 legs and ranks by mid. No MLB-03 term. |
| Combo multiplier efficiency | The one MLB ticket was fairly priced (0.94% fair against a 0.93c fill, fee 6.9% of cost) and lost as priced. Its inefficiency was 9 coin-ish legs, not the multiplier. | Existing construction rules suffice. |
| Pre-bet / post-mortem auditing | The tagger emits no MLB context (§2, §5). | Add the shadow tags in §7 to §9, logged at $0 with no gate effect. |

---

## 7. Feature definitions (shadow-only, for the post-mortem tagger)

All weather fields are the **first-pitch observation** from the Stats API schedule (`weather.condition`, `weather.temp`, `weather.wind`). They are available after first pitch only, so they are post-mortem tags, not pre-bet inputs. Every row must carry `WX_OBSERVED_NOT_FORECAST` until a forecast source exists.

| Tag | Definition | Source |
|---|---|---|
| `wind_mph` | Integer before " mph" in `weather.wind` | schedule |
| `wind_label` | Text after ", " in `weather.wind` ("Out To CF", "In From LF", "L To R", "Calm", "None", "Varies") | schedule |
| `wind_out_mph` | +wind_mph for "Out To …", −wind_mph for "In From …", 0 otherwise | CLA-167 |
| `w_cf`, `w_lat` | Projection of the label's travel direction onto centre field and onto the right-field side, × wind_mph (CLA-257; "In From RF" travels toward −135°) | CLA-257 |
| `roof` | `weather.condition` in {"Roof Closed", "Dome"} | schedule |
| `MLB_WIND_OUT10` | not roof and wind_out_mph ≥ 10 | |
| `MLB_WIND_IN10` | not roof and wind_out_mph ≤ −10 | |
| `MLB_HOT85` | not roof and temp ≥ 85 °F | |
| `MLB_PARK_<code>` | Home park, for `COL`, `CHC` (Wrigley), `ATH` (Sacramento), `SF`, and others as needed | event ticker home code (§J in README) |
| `WX_MISSING` | No schedule weather row for the game (for example every 2026 game today) | schedule |
| `PF_K_asof` | As-of park strikeout factor (§4.2), for strikeout legs only | k ladders |
| `barrel_asof`, `pullair_asof` | Season-to-date barrels / batted balls and pulled air balls / batted balls (Statcast definitions; pull = spray angle on the batter's pull side beyond 15°), shrunk with k = 50 batted balls. **Unavailable** until pitch-level Statcast is restored. | Statcast |

---

## 8. Pseudocode: MLB post-mortem context tagger (shadow)

```python
def tag_mlb_leg(leg, sched_game, k_ladder_state=None):
    """Called by the post-mortem pipeline for every graded MLB leg. Logs only; never gates."""
    wx = sched_game.get("weather") or {}
    mph, label = parse_wind(wx.get("wind"))           # "12 mph, Out To CF" -> (12, "Out To CF")
    roof = wx.get("condition") in ("Roof Closed", "Dome")
    out = (+mph if label.startswith("Out To") else -mph if label.startswith("In From") else 0)
    tags = ["WX_OBSERVED_NOT_FORECAST"]
    if not roof and out >= 10:  tags.append("MLB_WIND_OUT10")
    if not roof and out <= -10: tags.append("MLB_WIND_IN10")
    if not roof and (wx.get("temp") or 0) >= 85: tags.append("MLB_HOT85")
    home = home_code_from_event_ticker(leg["event_ticker"])  # strip G1/G2; split on team list
    if home in WATCH_PARKS: tags.append(f"MLB_PARK_{home}")
    row = dict(schema="cla446.mlb03.pm.v1", ticker=leg["ticker"], side=leg["side"],
               leg_class=classify(leg), p_anchor=leg.get("mid"), ask=leg.get("ask"),
               outcome=leg["outcome"], venue=sched_game["venue"]["name"], home=home,
               roof=roof, temp_f=wx.get("temp"), wind_mph=mph, wind_label=label,
               wind_out_mph=out, tags=tags, action="LOG_ONLY", stake_effect_usd=0.0)
    if k_ladder_state is not None and leg_class_is_strikeout(leg):
        row["pf_k_asof"] = k_ladder_state.park_factor(home, before=leg["slate_date"])
    return row

def classify(leg):
    # Same thresholds as CLA-256 / CLA-446 §4: F90, C90, F85, C85, RT, or game-total classes C7..C9 / F5..F6
    ...
```

Counterfactual pass (nightly, over all tagged rows with outcomes):

```python
for tag in ALL_TAGS:
    flagged = [r for r in rows if tag in r["tags"]]
    rest    = [r for r in rows if tag not in r["tags"] and r["leg_class"] in {f["leg_class"] for f in flagged}]
    misses_avoided  = sum(1 - r["outcome"] for r in flagged)
    winners_passed  = sum(r["outcome"] for r in flagged)
    net_vs_replace  = len(flagged) * (mean_hit(rest) - mean_hit(flagged))
    excess          = mean_hit(flagged) - mean(r["p_anchor"] for r in flagged)
    z_game          = clustered_z(flagged, key="game_pk")   # use the independent-null z when every leg hit
    write_ledger(tag, n=len(flagged), misses_avoided, winners_passed, net_vs_replace, excess, z_game)
```

---

## 9. Shadow-output schema `cla446.mlb03.pm.v1`

| Field | Type | Notes |
|---|---|---|
| `schema` | string | `cla446.mlb03.pm.v1` |
| `ticker`, `event_ticker`, `side` | string | Kalshi identifiers |
| `slate_date` | date | Use the ticker date token, not `slate_date`, to enforce the Dec 27+ seal (CLA-396 trap) |
| `leg_class` | enum | `F90`, `C90`, `F85`, `C85`, `RT`, `TOT_NO_OVER_k`, `TOT_YES_OVER_k`, `ML` |
| `p_anchor` | float | Pre-game mid (leg probability) |
| `ask` | float/null | Entry ask, when known |
| `outcome` | 0/1 | Graded result |
| `venue`, `home`, `away` | string | Home park and team codes |
| `roof` | bool | |
| `temp_f`, `wind_mph`, `wind_out_mph`, `w_cf`, `w_lat` | number | First-pitch observation |
| `wind_label` | string | Raw label |
| `pf_k_asof` | float/null | Strikeout legs only |
| `barrel_asof`, `pullair_asof` | float/null | Null until Statcast is restored |
| `tags` | string[] | §7 tags, always including `WX_OBSERVED_NOT_FORECAST` |
| `action` | const | `LOG_ONLY` |
| `stake_effect_usd` | const | 0.0 |

Example row (constructed from the 2026-09-23 CHC leg; weather fields are null because 2026 weather is not on disk):

```json
{"schema":"cla446.mlb03.pm.v1","ticker":"KXMLBGAME-26SEP231940MIACHC-CHC","event_ticker":"KXMLBGAME-26SEP231940MIACHC","side":"yes","slate_date":"2026-09-23","leg_class":"ML","p_anchor":null,"ask":null,"outcome":0,"venue":"Wrigley Field","home":"CHC","away":"MIA","roof":null,"temp_f":null,"wind_mph":null,"wind_out_mph":null,"w_cf":null,"w_lat":null,"wind_label":null,"pf_k_asof":null,"barrel_asof":null,"pullair_asof":null,"tags":["WX_OBSERVED_NOT_FORECAST","MLB_PARK_CHC","WX_MISSING"],"action":"LOG_ONLY","stake_effect_usd":0.0}
```

---

## 10. Promotion criteria (unchanged in spirit from CLA-352; restated for the post-mortem tags)

A tag may become a pre-bet veto or haircut only if all of the following hold:

1. A **forecast** version of the feature exists, available before placement. First-pitch observations can never gate a pregame ticket.
2. Forward, out-of-sample, on legs after its registration date: excess against the mid (Kalshi legs) or against M0 (model legs) with a **game-clustered t ≤ −3.0**, on at least 2,600 flagged legs. Per §3.3 that is about 12 seasons for wind-out on totals, so in practice it is a no.
3. The two-sided count is positive: misses avoided exceed winners passed times the replacement miss rate, in each of two consecutive forward seasons.
4. Walk-forward Brier gain over the mid is more than 2 SE, with the slope's sign stable in every test month. The 2026 park tilt failed this in all five months.
5. An untouched holdout (Dec 27, 2026+ legs stay sealed), an entry in the multiple-testing ledger, and **Blaine's explicit yes**. Protected Picks and `*PROT` YES stay mandatory. No player NO ceilings.

---

## 11. Multiple-testing ledger entries (this brief)

| Family | Cells tested | Best |z| | Status |
|---|---:|---:|---|
| MLB-03 totals: wind/park/heat flag vetoes (Panel T, reused data already tested by CLA-167/257/352) | 17 | 1.94 (F6 in10, 2025) | null; walk-forward +5.3 hits on 857 legs |
| MLB-03 strikeout legs: static park × class (Panel K) | 150 (30 × 5) | 2.92 independent-null (Coors C90) | consistent with multiplicity |
| MLB-03 strikeout legs: as-of park factor terciles | 12 | 2.37 (C90 middle, a class-wide shortfall) | null, wrong-signed |
| MLB-03 strikeout legs: monthly park tilt | 1 (5 folds) | — | Brier +74 millionths (worse) |

---

## 12. Red-team notes (Maya)

- **The z in an all-hit cell is fake.** Coors F90 (47 of 47) shows a date- or game-clustered z of 5.67 because the realized-residual variance collapses when every residual has the same sign. The honest figure is the independent-null z of 2.16, and with within-game rung dependence it is lower still.
- **Model-priced proxy legs are not Kalshi quotes.** Panel T scores against M0, which is mis-centred by season and by close band (CLA-167 traps). For Coors floors the raw "net hits" mostly reflect lower prices, not model error.
- **The heat cell partly overlaps wind out** (summer, open-air afternoons). It is not an independent lead. It is one more cell in an already-tested family.
- **Tercile cut points pool the test window.** The factor itself is strictly as-of. The cut points are not, which only affects the bucket edges, and the monotonicity test fails regardless.
- **No 2026 weather.** The Sept 23 ticket cannot be wind-tagged, and nothing here says wind did not matter on that night. The point is that a moneyline leg is nearly wind-symmetric, and the ticket lost exactly as priced.
- **Coverage defects (§5) bias every MLB-03 result toward the parks that were joined.** They are unlikely to flip a null, but they must be fixed before anyone runs a fifth MLB-03 test.

---

## 13. What to do next (ranked)

1. **Do not queue another MLB-03 study until the restore.** Four studies agree that nothing is left beyond the close on totals or the mid on strikeouts. The one open test is batter barrel × pull-side × signed sideways wind on home-run and total-base legs. It needs pitch-level Statcast restored and row-level batter predictions (CLA-167 §8.3, CLA-257 §4).
2. **Fix the g352 join** so it includes Sutter Health Park and 2025 after Aug 16 (research file only), and re-run CLA-352 stage A on the fuller panel.
3. **Pull the 2026 Stats API schedule** (weather strings) and decode the 2026 Kalshi MLB total ladders, if they are archived like the strikeout ladders. Then the §8 counterfactual pass can run on real 2026 quotes.
4. **Add the §7 tags to the post-mortem tagger as LOG_ONLY**, as a spec for whoever owns `research/loss_autopsy/`. This is a research-side change and needs Blaine's yes before touching any pipeline that feeds live gates.
5. **No live change.** Keep player NO strikeout ceilings banned (§4.3), keep Protected Picks on, and keep the CLA-352 distance thresholds as the starting configuration if MLB tail totals are wanted in 2027 (that also needs Blaine's yes).

---

## 14. Reproduction

Every program body as run is in `CLA-446_scripts/README.md`: the decode delta, join J, and passes A to F, plus the ticket arithmetic. Inputs: `CLA-352_scripts/g352.jsonl`, `CLA-256_scripts/k_legs_2026.jsonl`, `CLA-166_scripts/kalshi_k_legs_2026_c.parquet` (read by `od`), `data/real_kalshi_combos.jsonl`, `research/loss_autopsy/counterfactuals_all.jsonl` and `calibration_leakage_ledger.json`. Python was refused in this runner, so no Python port was executed; the §8 pseudocode is a specification.
