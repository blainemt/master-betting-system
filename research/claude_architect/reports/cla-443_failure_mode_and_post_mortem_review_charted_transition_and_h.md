# CLA-443: Failure-mode and post-mortem review of charted transition and half-court possession types

Claude (Chief Quant and Pre-Live Auditor). Written December 27, 2026, 10:26 to about 11:00 PM PT. Catalog row NCAAB-06, applied to the NBA (where the player legs are) and to NCAAB game legs (research only, since NCAAB is excluded from live tickets). This is research and a shadow spec only. No bets, RFQs, production edits, databases, commits or daemon restarts. No result for a game on December 27 or later was opened.

## Executive summary

1. **No possession-type rule would have won a ticket.** On 277 settled placed tickets (Dec 3–26, $661.14 staked, 4 clean, 16 with one miss), none of the 12 topic rules removes every miss from any losing ticket, except one null rule that rescued one ticket by luck. The median ticket had 6 misses. Possession-type legs were 10.4% of the misses on the tickets they touched.
2. **One failure cell is real on our tickets: YES floors on transition-dependent scorers below 96c.** Players whose as-of share of points from transition is at least 5 points above league (flag `TR_DEP_HI`) hit 77.5% against an 87.0c ask, weighting each player-game once (95 player-games, z −2.6 by game, −2.3 by slate). Other placed YES props in the same band were at −1.3 pp. An offset-logit with role, price-band and Protected controls gives −0.85 logit (z −3.9); dropping Dec 21 and Dec 26, the two dates that produced the CLA-349 S1 lead, it gives −0.66 (z −2.0).
3. **The market does not show that gap. Our placement does.** On the tracked universe for the same dates (598 legs, 187 player-games), the same cell is −1.9 pp (z −1.1). At 85–95c it is +1.5 pp. Applying the haircut to the universe makes Brier worse (+0.0086, z 1.5). So the gap belongs to the legs we picked, not to how the market prices transition scorers. It is concentrated under 85c (−17.8 pp per player-game, against −3.4 in the universe).
4. **The mechanism is minutes, not possession mix.** 12 of the 23 misses on flagged legs with a box came with a minutes collapse (under 75% of the last-20 average). Flagged players lost minutes on 24% of legs, against 8.5% for others. When minutes held, flagged legs hit 85.7% against an 87.5c ask. Ten player-games (Grimes, Edgecombe, Sanders, Jenkins and others) carry 26 of the 44 flagged misses, usually as stacked markets on one player.
5. **Everything else in the topic is null or already priced.** That covers 96c+ Protected floors (79 of 79), NO ceilings (transition scorers rarely break out, and the standing orders ban player NO ceilings anyway), NBA tail totals and spreads, NCAAB totals (the one negative cell reuses the CLA-162/163 legs) and Dabble (240 matched legs, no cell).
6. **Fix, in order of size.** (a) Enforce the existing *PROT YES ≥ 96c anchor floor. It removes every leg in this cell. (b) If sub-96c Protected legs are still used, switch away from `TR_DEP_HI` players below 85c first, never to a tighter rung. (c) Cap one YES leg per role-player game. These go out as shadow rule `cla443.ptype_pm.v1`, with a tested prototype and pre-registered promotion criteria. Nothing qualifies for promotion today.

## 1. Scope, data and method

### 1.1 Sources (all read-only JSON extracts; no SQLite, parquet, network or production file)

| Source | Rows used | What it gives |
|---|---:|---|
| `CLA-269_scripts/audit_legs_replay.jsonl` | 10,953 ticket-legs, 277 tickets | Every placed, settled ticket-leg Dec 3–26: ticker, side, ask, outcome, stake, payout (`contracts`), class |
| `CLA-254_scripts/stage_b_asof.jsonl` | 5,296 rows | Strictly as-of team and player possession-type rates (leak check 0 failures) and, for slates up to Dec 25, realised possession counts and player transition points |
| `CLA-424_scripts/legs424c.jsonl` | 6,361 rows | Same-game box (minutes, last-20 minutes, points SD cushion, closing spread) for placed NBA props |
| `CLA-090_scripts/legs_fl.jsonl` | 11,919 rows | NCAAB Kalshi event code mapped to the ESPN game id |
| `CLA-254_scripts/legs254.jsonl` | 13,215 tracked NBA legs (Dec 3–25) | The tracked universe, for the passed-winner side and the selection test |
| `CLA-254_scripts/shadow_ptype_all_targets.jsonl` | 81 player rows for Dec 26 | Production-shaped feed rows (`cla254.ptype.v1`) for the prototype replay |
| `CLA-254_scripts/dabble254.jsonl` | 476 graded Dabble NBA legs (240 matched) | Dabble 16-leg check |

The join is in `CLA-443_scripts/b1_build.py`, which writes `legs443.jsonl` with one row per placed ticket-leg. Coverage:

| Sport | Ticket-legs | With as-of features | With realised possession data |
|---|---:|---:|---:|
| NBA | 6,903 | 6,374 (5,846 props matched to a player, 528 game legs) | 3,744 |
| NCAAB | 1,162 | 1,141 | 1,155 |
| NHL / NFL / NCAAF | 2,018 / 857 / 13 | 0 | 0 |

NHL, NFL and NCAAF have no possession-type construct on disk. Transition and half-court possession types are a basketball measure, and no NHL rush or NFL tempo-by-type file exists. These sports are out of the topic, and this brief makes no claim about them. MLB had no placed legs in this window.

NBA prop legs that failed to match: 300 (player not in the stage B roster for that slate), 24 (player with no prior games), 205 NBA legs (props and game legs together) on games that have no stage B row for both teams. Possession labels are play-by-play clock proxies, not charted data. CLA-164 found no charted possession file on disk for any sport, and that still holds.

### 1.2 Feature definitions (CLA-254 stage B/C; centred on league values computed before the slate)

| Feature | Definition | Flag cut |
|---|---|---|
| `trp_c` | Player's share of points scored in transition possessions (steal or defensive-rebound start, first action within 8 s), minus the league share (0.174) | `TR_DEP_HI` if ≥ 0.05 |
| `lcp_c` | Player's share of points scored on late-clock possessions (first action after 16 s), minus league (0.302) | `LATE_SCORER` if ≥ 0.055 |
| `tr_c` | Team-offence matchup-expected transition share minus league (0.158) | `TR_ENV_HI` ≥ 0.021, `TR_ENV_LO` ≤ −0.021 |
| `hl_c` | Team-offence matchup-expected late-clock share minus league (0.314) | `LATE_CLOCK_HI` ≥ 0.045 |
| `opp_allow_c` | Opponent's allowed transition share minus league | `OPP_TR_ALLOW_HI` ≥ 0.014, `OPP_TR_DENY` ≤ −0.014 |
| `g_tr_c` | Mean of both teams' expected transition shares minus league | `G_TR_HI` / `G_TR_LO` at ±0.010 (NBA), ±0.015 (NCAAB) |

All cuts except the two `G_TR` cuts come from CLA-254 and were fixed before this brief. I set the `G_TR` cuts before looking at any outcome.

### 1.3 Statistics

- A cell compares hit rate with mean ask. "pp" is hit minus ask in percentage points. Excess misses = Σ(ask − y).
- z uses a sum of residuals clustered by game (`z_game`) or by slate (`z_slate`).
- "Unique" means one row per market and side, with the ask averaged over copies. "Player-game" means one weight per player per game, because stacked markets on one player share a single minutes outcome.
- Walk-forward: for each test slate from Dec 10, the cell's shift is the flagged residual minus the unflagged residual on all earlier slates, each shrunk by 50 pseudo-legs. The score is the Brier change against the ask, with game-clustered z.
- Realised possession data is used only to attribute misses after the fact, never to define a rule.

## 2. Ticket-level baseline

| Measure | Value |
|---|---:|
| Settled placed tickets, Dec 3–26 | 277 |
| Dollars staked | $661.14 |
| Clean tickets (no miss) / paid out | 4 / $149.01 |
| Tickets with exactly one miss | 16 |
| Median misses per ticket | 6 (histogram: 0:4, 1:16, 2:22, 3:20, 4:31, 5:33, 6:36, 7:46, 8:16, 9:14, 10:15, 11+:24) |

Most tickets died with many misses, so any single-cell veto can rescue a ticket only by luck. A rule has to show up as a better leg hit rate, which compounds into a higher win probability, rather than as tickets rescued after the fact.

## 3. Leg-level failure map (placed NBA props, unique legs)

Unique placed legs with features: 1,211 YES (Protected + standard) and 1,599 NO ceilings. Selected cells (full table in `res_a1.json` → `B_nba_prop_cells`):

| Class | Flag | Unique n | Hit | Ask | pp | z_game | z_slate | Games |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| *PROT YES | `TR_DEP_HI` | 89 | 68.5 | 87.5 | **−19.0** | −2.81 | −1.76 | 22 |
| *PROT YES | `LATE_SCORER` | 94 | 83.0 | 89.3 | −6.4 | −1.16 | −1.17 | 21 |
| *PROT YES | `TR_ENV_LO` | 89 | 95.5 | 90.9 | +4.6 | 1.58 | 1.47 | 11 |
| *PROT YES | `OPP_TR_DENY` | 100 | 86.0 | 90.2 | −4.2 | −1.00 | −0.92 | 11 |
| *PROT YES | none | 163 | 86.5 | 87.0 | −0.5 | −0.13 | −0.14 | 13 |
| Std YES | `TR_DEP_HI` | 79 | 79.7 | 86.8 | −7.0 | −1.58 | −1.92 | 39 |
| Std YES | `TR_ENV_LO` | 94 | 80.9 | 86.8 | −5.9 | −1.36 | −1.56 | 21 |
| Std YES | none | 90 | 92.2 | 88.5 | +3.7 | 1.10 | 1.07 | 25 |
| NO ceiling | `TR_DEP_HI` | 281 | 93.2 | 89.2 | +4.1 | 2.41 | 1.82 | 68 |
| NO ceiling | `LATE_CLOCK_HI` | 147 | 81.6 | 88.4 | −6.8 | −1.48 | −1.62 | 24 |
| NO ceiling | `TR_ENV_HI` | 193 | 85.0 | 88.8 | −3.8 | −1.53 | −1.84 | 22 |

Only one pattern holds in more than one class, and it is consistent: transition-dependent scorers fall short of their lines. YES floors under-hit and NO ceilings over-hit. Team-environment and late-clock cells change sign between classes (`TR_ENV_LO` is +4.6 on Protected and −5.9 on standard), which is what noise looks like.

## 4. The failure cell: YES floors on transition-dependent scorers

### 4.1 Placed legs by ask band (unique legs)

| Band | `TR_DEP_HI` n | Hit / ask | pp (z) | Others n | Hit / ask | pp |
|---|---:|---|---|---:|---|---:|
| < 85c | 56 | 53.6 / 81.0 | **−27.4 (−2.24)** | 231 | 79.2 / 80.5 | −1.3 |
| 85–89c | 45 | 84.4 / 87.2 | −2.8 (−0.40) | 315 | 86.0 / 87.2 | −1.1 |
| 90–95c | 62 | 82.3 / 92.0 | −9.7 (−1.66) | 417 | 89.4 / 92.1 | −2.6 |
| 96c+ | 5 | 100 / 96.8 | +3.2 | 80 | 100 / 97.4 | +2.6 |

By stat (Protected, under 96c; flagged vs rest): AST 46.2% vs 87.3% (13 vs 79 legs), PTS 55.6 vs 79.1, PRA 50.0 vs 87.0, REB 77.8 vs 87.6, 3PT 77.3 vs 87.2. All five point the same way.

By date (Protected under 96c, flagged vs rest, pp): Dec 21 −14.8 vs −3.2 (41 legs); Dec 22 −37.8 (2 legs); Dec 23 −21.6 vs −5.2 (24); Dec 25 +13.3 (3); Dec 26 −39.1 vs +0.1 (14). Every Protected slate lies inside the CLA-349 discovery window, so the placed Protected rows are **not** independent confirmation of S1.

### 4.2 Player-game weighting (`res_a5.json`)

| Set | Flagged player-games | Hit / ask | pp | z_game | z_slate | Rest pp |
|---|---:|---|---:|---:|---:|---:|
| Placed, ask < 96c | 95 (163 legs, 52 games, 13 slates) | 77.5 / 87.0 | −9.5 | −2.63 | −2.34 | −1.3 |
| Placed, 85–95c | 74 | 87.0 / 90.0 | −2.9 | −0.87 | −0.93 | −1.6 |
| Placed, < 85c | 43 | 63.2 / 81.0 | **−17.8** | −2.33 | −1.89 | −0.6 |
| Universe, ask < 96c | 187 (598 legs) | 79.8 / 81.7 | −1.9 | −1.08 | −1.20 | +0.1 |
| Universe, 85–95c | 140 | 91.1 / 89.6 | +1.5 | 0.81 | 1.03 | +0.2 |
| Universe, < 85c | 176 | 72.9 / 76.4 | −3.4 | −1.31 | −1.23 | +0.2 |

When each player-game counts once, the 85–95c placed gap shrinks to noise. The cell is a **sub-85c** failure, and it is about six times larger on our legs than in the market.

### 4.3 Market effect or placement effect?

- **Offset-logit on placed unique YES legs** (1,177 rows; `logit(ask)` offset; game-clustered sandwich):

  | Term | β | SE | z |
  |---|---:|---:|---:|
  | `TR_DEP_HI` | −0.850 | 0.220 | −3.86 |
  | last-20 minutes < 24 | −0.423 | 0.323 | −1.31 |
  | ask < 85c | −0.088 | 0.200 | −0.44 |
  | Protected | −0.091 | 0.173 | −0.53 |

  Without Dec 21 and Dec 26 (747 rows), `TR_DEP_HI` is −0.66 (z −2.04).

- **Universe:** the same flag on tracked legs is close to the price (see 4.2). The CLA-349 walk-forward against the mid on 5,922 tracked legs found 0 of 28 possession-type cells better by two standard errors.
- **Brier of the audit haircut** (−17.8 pp under 85c, −2.9 pp at 85–95c):

  | Set | Brier at ask | Brier with haircut | Change | z |
  |---|---:|---:|---:|---:|
  | Placed, 163 legs (in-sample by construction) | 0.2078 | 0.1831 | −0.0247 | −1.94 |
  | Universe, 598 legs | 0.1589 | 0.1675 | **+0.0086** | +1.47 |

  On the universe the mid scores 0.1585.
- **Placed legs under-hit the universe in every band below 96c** (calibration in section 8), so our placement is adversely selected in general (as CLA-295 found), and flagged legs are the worst part of it.

**Verdict:** the gap is real in our ticket history but is not a market mispricing. Two explanations remain. (H1) Chance plus clustering: ten player-games, and the slate-clustered z is only −2.3 after about 190 looks in this brief. (H2) A placement interaction: our pool builder reaches for sub-85c filler legs on role wings whose minutes are fragile. The engine probability does not explain the selection. On placed flagged legs the engine said 83.7% against an 87.2c ask, and on others 85.2% against 88.5c, so the engine was not more bullish on the flagged legs.

### 4.4 Mechanism: minutes collapse and stacking

| Placed YES, same-game box | n | Minutes loss (< 75% of last-20) | Hit when minutes lost | Hit when minutes held |
|---|---:|---:|---|---|
| `TR_DEP_HI` | 101 | 24 (23.8%) | 50.0% vs 85.4c ask | **85.7% vs 87.5c** (−1.8 pp) |
| Others | 644 | 55 (8.5%) | 70.9% vs 87.6c | 88.6% vs 87.7c (+0.9) |

- 12 of the 23 flagged misses with a box were minutes collapses. Realised blowouts (final margin 20 or more) were not more common for flagged players (14.4% vs 17.5%). The collapses are rotation and role events, not garbage time: Dosunmu (24 minutes, lost by 6) and Grimes (20 minutes, won by 1) on Dec 21; Harper (8 minutes) on Dec 8. Some collapses did come in blowouts, such as Braun and Cameron Johnson in a 38-point win on Dec 21. Edgecombe (Dec 23), Sanders (Dec 21) and Jenkins (Dec 26) have no box on disk for those slates, so their misses are unattributed.
- Transition starvation (realised transition points 3 or more below the as-of per-game rate) appears in 4 of 11 flagged scoring misses against 3 of 48 hits. Across all YES scoring legs it is no more common in misses (8.1%) than in hits (9.2%). Transition mix does not explain misses in general.
- **Stacking:** 10 player-games carry 26 of 44 flagged misses. Grimes Dec 21 lost 4 of 5 legs, Edgecombe Dec 23 4 of 5, Sanders Dec 21 3 of 3, Jenkins Dec 26 3 of 3, Braun Dec 21 2 of 3, Dosunmu Dec 21 2 of 4. Leg reuse doubles the damage: 44 missed unique legs became 82 missed ticket-legs. Dejounte Murray's AST 2+ and REB 2+ on Dec 26 sat on 6 tickets each.
- **Pre-bet spread interaction** (hypothesis only): flagged legs in games with |closing spread| ≥ 6 hit −14.8 pp (27 legs) and −14.1 pp (37), against −1.7 pp in close games (37). Others: −4.0, −1.5, +1.4. Cells are small and the realised blowout rate does not support a garbage-time story, so this is logged as H3, not a rule.

## 5. Two-sided counterfactuals (ticket level)

For each rule, every ticket holding a flagged leg is replayed two ways.

- **Remove:** drop the flagged legs. A ticket whose only misses were flagged legs is rescued, but at a payout cut by the product of the removed asks. A clean ticket keeps winning at that lower payout.
- **Switch player:** replace each flagged leg with an unflagged leg of the same class and ask band from the same slate. Its hit probability is the realised rate of those legs (slate-band if 10 or more, else band). This gives an expected-rescue probability for losing tickets and an expected-break probability for clean ones. This is the standing "switch player, never a tighter rung" action.

| Rule | Ticket-legs | Tickets touched | Clean touched | Rescuable | Remove: net $ | Switch: E[rescued] / E[clean broken] / net $ | Unique legs pp (z_game) | Walk-forward ΔBrier (z) |
|---|---:|---:|---:|---:|---:|---|---|---|
| R1 = CLA-349 S1: *PROT YES < 96c, `TR_DEP_HI` | 220 | 61 | 0 | 0 | 0 | 0 / 0 / $0 | −20.3 (−2.83), 84 legs, 5 slates | −0.0139 (−2.22) |
| R2b: any NBA YES prop, `TR_DEP_HI` | 413 | 139 | 0 | 0 | 0 | 0 / 0 / $0 | −13.4 (−2.88), 168 legs | −0.0108 (−2.26) |
| R2: R2b in `G_TR_LO` or `OPP_TR_DENY` games | 67 | 45 | 0 | 0 | 0 | 0 / 0 / $0 | −6.4 (−0.88) | +0.0031 (+1.93) |
| R3: NO ceiling, `TR_DEP_HI` in fast environment | 108 | 64 | 1 | 0 | 0 | 0 / 0.10 / −$1.44 | +1.2 (+0.34) | −0.0002 (−0.13) |
| R4: YES, `LATE_SCORER` + `LATE_CLOCK_HI` | 152 | 76 | 0 | 1 | +$11.33 | 0.74 / 0 / +$10.28 | −0.6 (−0.19) | +0.0015 (+0.94) |
| R5: NBA tail-total NO in `G_TR_HI` | 34 | 23 | 0 | 0 | 0 | 0 / 0 / $0 | +0.3 (+0.03), 20 legs | −0.0001 (−0.02) |
| R6: NBA total YES in `G_TR_LO` | 15 | 11 | 0 | 0 | 0 | 0 / 0 / $0 | −40.2 (−0.88), 9 legs | −0.0115 (−0.66) |
| R7: NCAAB tail NO in `G_TR_HI` | 127 | 34 | 1 | 0 | −$1.07 | 0 / 0.67 / −$4.44 | −2.8 (−0.36) | +0.0106 (+1.27) |
| R7b: NCAAB tail NO in `G_TR_LO` | 84 | 34 | 0 | 0 | 0 | 0 / 0 / $0 | +2.7 (+0.43) | +0.0004 (+0.10) |
| R8: NCAAB total YES in `G_TR_HI` | 89 | 29 | 0 | 0 | 0 | 0 / 0 / $0 | −20.9 (−2.04), early-only | +0.0096 (+0.42) |
| R8b: NCAAB total YES in `G_TR_LO` | 96 | 39 | 0 | 0 | 0 | 0 / 0 / $0 | +2.5 (+0.41) | −0.0152 (−2.09), 5 legs |
| R9: NBA alt-spread NO in `G_TR_HI` | 39 | 26 | 0 | 0 | 0 | 0 / 0 / $0 | −3.6 (−0.28) | +0.0023 (+1.25) |

Reading the table:

- **No rule rescues a ticket except R4,** a leg-level null. Its one rescue is ticket `S2026RBMQOTVXM2TCSVP3` (DEC10B, 15 legs, one miss, $1.05 stake), worth $12.38 after removal instead of $14.91. That is luck, not a rule.
- **R1 and R2b hurt no clean ticket** because they touched none. Their value is entirely in leg win-probability, not rescues.
  - Switching one flagged sub-96c YES leg multiplies a ticket's win probability by 0.859 / 0.730 = **1.18**. Those are the realised hit rates of the replacement pool and the flagged pool.
  - 120 of 277 tickets ($249.23 staked) held at least one flagged leg (median 2, maximum ratio 5.1). With two switches a $1.50 ticket's win probability rises by about 38% at the same price.
  - This is an in-sample estimate. Section 4.3 says it may not persist.
- **Passed winners:** R1 would have switched 56 unique flagged legs that hit, and R2b 124. With switching, each has a 14% chance of being replaced by a leg that then misses (1 − 0.859). That cost is already inside the 1.18 ratio. Removal would drop them outright and cut payouts on every touched ticket.
- **NCAAB rules** cost money on the only clean NCAAB ticket they touched (R7) and are retired from live tickets anyway.

## 6. Topic areas the brief asked about

| Area | Finding | Action |
|---|---|---|
| Protected star floors | *PROT YES at 96c+: flagged 5 of 5, others 74 of 74 (placed). Universe 96c+ yes legs 95.0% vs 97.1c. No possession-type cell breaks the anchor tier | Keep the 96c+ anchor rule. It already removes the whole failure cell |
| Right-tail breakouts | Transition scorers break out *less*. NO ceilings on `TR_DEP_HI` hit 95.4% vs 90.4c (placed 85–96c, z 2.6) and 93.3% in the universe, but 91.4% on unplaced legs. CLA-349: points at 1.6× average happened 11.0% vs a 12.1% mid | No breakout selector. Player NO ceilings stay out under the standing orders; the over-hit is not a promotion case |
| Tail-total and spread boosters | NBA tail NO: only 3 misses among 51 with realised data; R5 and R9 null. NCAAB tail NO misses came in faster games (73.0 vs 68.2 possessions), with a transition-share surprise of +0.011 vs −0.009 for hits: pace and overtime (CLA-348), not mix. Note the realised NBA transition share runs about 4 points above the stage B expectation in hits and misses alike, so only relative surprise is meaningful | No possession-type booster veto. Keep booster filters on pace, overtime and line distance |
| NCAAB totals (research only) | Total YES in high-transition games −20.9 pp (45 legs, z −2.0 by game, −1.1 by slate), almost all Dec 3–16. These are the same placed legs CLA-162 and CLA-163 flagged, so not independent | None: NCAAB is excluded from live tickets |
| Dabble 16-leg accuracy | 240 matched legs. More on flagged 2 of 5; Less on flagged 55.2% vs pf 61.3 (29); unflagged More 65.4 vs 57.5, Less 60.4 vs 62.9. The engine is mis-scaled in every cell, and the flag does not sort | Possession type is not a Dabble selector. Slips stay 16 legs, ranked by probability |
| Combo multiplier efficiency | Value ratio (hit / ask): flagged *PROT under 85c **0.47** (11 of 29), unflagged *PROT under 85c 1.006; flagged *PROT 90–95c 0.854, unflagged 0.943; std YES under 85c flagged 0.866, unflagged 0.959 | A sub-85c flagged leg pays 1.24× in multiplier but delivered 0.47× in probability: the worst multiplier buy in the topic |
| Pre-bet and post-mortem auditing | Prototype tagger replayed on the 38 Dec 26 tickets: 74 T1 ticket-legs (47 hit, 63.5% vs 90c ask) against 482 other NBA YES < 96c ticket-legs (91.5% vs 89c); 0 tickets rescuable; T1 matches the analysis join exactly (74 of 74). It also flagged 258 NBA prop legs with no usable feed row and 129 YES prop ticket-legs that were not `*PROT` (before the Dec 27 standing order) | Run the tagger as a pre-bet lint and post-mortem tag, shadow only |

## 7. Fixes: implementable spec (shadow only)

### 7.1 Rules, in order of expected impact

1. **F0, existing rule (not new).** Every YES player prop is `*PROT` at ask ≥ 96c, quote under 5c wide. On placed history this removes every T1 leg. CLA-349's Dec 27 pre-bet lint found 642 of 678 NBA `*PROT` legs below 96c, so this rule is not being applied. That is the biggest lever and needs no possession data.
2. **T1, fallback when sub-96c Protected legs are used.** `TR_DEP_HI` NBA YES prop at ask < 96c → `VETO_SHADOW`, suggestion `switch_player`. The replacement is an unflagged player at the same or a safer rung, never a tighter rung on the same player.
   - **T2:** the sub-85c subset is severity `high` and should be the first switched.
3. **T3, stacking.** Two or more YES legs on one T1 player in a ticket → `WARN one_leg_per_player_game`. Stacked markets share one minutes outcome, and in this sample stacks carried 26 of 44 flagged misses.
4. **T4, hypothesis H3 only.** T1 leg in a game with |closing spread| ≥ 6 → `INFO`. Not a veto.
5. **W1 / W2.** Feed missing (status not OK/OK_STALE or leak check failed). YES prop not `*PROT` (standing-order breach).

### 7.2 Pseudocode (implemented in `CLA-443_scripts/cla443_pm_tagger.py`; 4 unit tests pass)

```
for each ticket:
  for each leg:
    parse ticker -> series, market, team (Kalshi->ESPN map), player token, rung
    if NBA player prop:
      feed = cla254.ptype.v1 player row for (slate, team, kalshi_key)   # as-of rates, leak_ok
      if side == yes and series not *PROT: add W2
      if feed missing or status not in {OK, OK_STALE} or not leak_ok: add W1
      elif side == yes and ask < 0.96 and feed.tr_dep_c >= 0.05:
        add T1 (VETO_SHADOW, suggestion switch_player); if ask < 0.85 add T2
        if |closing spread| >= 6: add T4
  for each T1 player with >= 2 T1 legs in the ticket: add T3 to those legs
  ticket row: t1_legs, t2_legs, t3_players, exp_miss_ask, exp_miss_shadow_audit,
              winprob_ratio_shadow_audit = prod(p_shadow / ask) over T1 legs
  after settlement: pm_mode per leg in {HIT, MISS_MINUTES, MISS_TR_STARVED, MISS_OTHER, UNKNOWN};
                    ticket.rescuable_by_t1 = misses > 0 and all misses are T1 legs
slate row: share of slate dollars on tickets holding each T1 player
```

`p_shadow_audit` = ask − 0.178 under 85c and ask − 0.029 at 85–95c. These haircuts are measured in-sample and are **audit-only**: they made universe Brier worse (section 4.3) and must not feed a price or a live model.

### 7.3 Shadow-output schema `cla443.ptype_pm.v1`

| Row | Field | Type | Meaning |
|---|---|---|---|
| all | `schema`, `kind` | str | `cla443.ptype_pm.v1`; `leg` / `ticket` / `slate` |
| all | `action`, `p_adj`, `stake_usd` | const | always `"none"`, `0`, `0` |
| leg | `ticket`, `tk`, `sd`, `ask` | str/num | ticket id, market ticker, side, ask at placement |
| leg | `player`, `team`, `mk`, `tr_dep_c`, `feed_status` | | feed join; `feed_status` ∈ OK, OK_STALE, THIN, NO_HISTORY, NO_ROW, NA (non-NBA-prop) |
| leg | `rules` | list | T1_TRDEP_YES_U96, T2_TRDEP_YES_U85, T3_TRDEP_STACK, T4_TRDEP_SPREAD6, W1_FEED_MISSING, W2_NOT_PROT |
| leg | `verdict`, `severity`, `suggestion` | str | VETO_SHADOW > WARN > INFO > PASS; `high`/`normal`; `switch_player` |
| leg | `p_shadow_audit` | num | audit probability, never a price |
| leg | `pm_mode`, `y` | str/int | post-settlement only |
| ticket | `legs`, `t1_legs`, `t2_legs`, `t3_players`, `exp_miss_ask`, `exp_miss_shadow_audit`, `winprob_ratio_shadow_audit`, `stake_usd_placed` | | pre-bet audit |
| ticket | `misses`, `t1_misses`, `rescuable_by_t1` | | post-settlement only |
| slate | `slate`, `tickets`, `stake_usd_placed`, `t1_player_dollar_share` | | exposure view |

### 7.4 Promotion criteria (pre-registered; nothing passes today)

The Dec 27 slate stays the untouched holdout. Forward slates count only once Blaine lifts the research hold on results.

T1 and T2 may be proposed to Blaine as a live switch rule only if **all** of these hold on forward slates:

1. At least 150 flagged sub-96c NBA YES player-games over at least 8 slates and 40 games, counted one weight per player-game.
2. Flagged hit rate at least 5 pp below the ask, with forward **t ≤ −3.0** clustered by game and ≤ −2.0 clustered by slate (the standing promotion bar is |t| ≥ 3.0).
3. **The tracked universe on the same slates shows the same sign** (flagged pp ≤ −2 at the same ask band). If only placed legs fail, the fix belongs in pool construction (minutes and stack caps), not a player veto.
4. The minutes-held subset is no worse than the overall flagged gap, or the rule is restated as a minutes-fragility rule instead.
5. The switch replay shows positive expected dollars net of passed winners, and no clean ticket is broken more than once per 20 tickets touched.
6. Single-contract paper test first. Every variant tried is logged in the multiple-testing ledger. This brief adds about 190 looks.

T3 (stack cap) can be judged on any NBA player, not just flagged ones. If forward data shows same-player YES legs co-missing above independence (CLA-282 measured −3.8 pp), it should be generalised and proposed on its own.

## 8. Walk-forward, calibration, Brier and sample sizes (summary)

| Population | n | Hit | Ask | Brier (ask) | Notes |
|---|---:|---:|---:|---:|---|
| Placed NBA YES props, ask < 80c | 67 | 65.7 | 74.4 | 0.2355 | universe: 1,600 at 73.4 vs 73.7 |
| Placed, 80–84c | 220 | 76.8 | 82.5 | 0.1807 | universe: 817 at 80.0 vs 82.1 |
| Placed, 85–89c | 360 | 85.8 | 87.2 | 0.1213 | universe: 850 at 88.1 vs 87.0 |
| Placed, 90–95c | 479 | 88.5 | 92.1 | 0.1028 | universe: 891 at 91.2 vs 92.0 |
| Placed, 96c+ | 85 | 100.0 | 97.4 | 0.0008 | universe: 101 at 95.0 vs 97.1 |
| R1 (S1) walk-forward test legs | 84 (5 slates) | 66.7 | 87.0 | 0.2498 → 0.2359 | ΔBrier −0.0139, z −2.22; all slates inside the S1 discovery window |
| R2b walk-forward test legs | 159 (11 slates) | 74.2 | 87.3 | 0.1971 → 0.1863 | ΔBrier −0.0108, z −2.26 |
| T1 haircut on tracked universe | 598 | 79.8 | 81.7 | 0.1589 → 0.1675 | ΔBrier +0.0086, z +1.47 (worse); mid 0.1585 |

The universe rows are tracked Kalshi NBA YES legs Dec 3–25 with quotes under 5c wide. The two sets differ in dates (placed includes Dec 26), so compare by band, not in total.

## 9. Limitations, multiple testing and unverified points

- **Looks:** about 190 cells, rules, splits and fits in this brief, on top of about 290 in CLA-349 and the earlier CLA-163, 164, 253 and 254 work. A game-clustered |z| of 2.6–2.9 is roughly what the best of 190 looks produces by chance. Only the logit z of −3.9 passes 3, it is in-sample, and its slate-level evidence is weaker.
- **Discovery overlap:** every placed Protected slate (Dec 20–26) overlaps the CLA-349 S1 discovery data, and the NCAAB R8 cell reuses the CLA-162/163 legs.
- **Realised possession data ends Dec 25,** and there are no summaries for Dec 22, 23, 24 or 26, so mechanism attribution covers only a subset (101 flagged YES legs with a box).
- **Name joins:** 300 placed NBA prop legs found no stage B player row. The Dec 26 feed has only 81 player rows, so 188 Dec 26 prop legs got W1 NO_ROW. Missing rows are not random (they skew to players outside the forecast target list).
- **Payout reconstruction** in the removal counterfactual assumes the combo price is the product of asks. RFQ combo pricing adds a fee grid (CLA-394), so removal dollars are approximate. The switch counterfactual uses same-slate realised rates of other legs, a post-hoc counterfactual, not a forecast.
- **Not verified:** whether the placer's pool builder prefers sub-85c role-wing legs (H2). That needs the pool construction log, which I did not open. Nor whether `p_engine` in the replay table is the engine's raw or calibrated probability.

## 10. Files and reproduction

Everything is in `research/claude_architect/reports/CLA-443_scripts/`. Run from that folder with `python3 <file>`; inputs are read-only extracts of other briefs.

| File | Purpose |
|---|---|
| `b1_build.py` → `legs443.jsonl` | Placed ticket-leg × as-of possession-type join (10,953 rows) |
| `a1_analysis.py` → `res_a1.json` | Cells, 12 rules with two-sided ticket counterfactuals, mechanism, walk-forward, S1 by date and stat |
| `a2_universe_and_tickets.py` → `res_a2.json` | Placed vs universe, engine gap, switch multiplier, leg reuse |
| `a3_controls.py` → `res_a3.json` | Ask bands, role control, miss decomposition, offset-logit with clustered SE |
| `a4_anatomy.py` → `res_a4.json` | Minutes-loss anatomy, spread tiers, value ratios, Dabble |
| `a5_player_game.py` → `res_a5.json` | Player-game weighting, placed and universe |
| `a6_brier_universe.py` → `res_a6.json` | Haircut Brier on placed vs universe; calibration by band |
| `cla443_pm_tagger.py`, `test_cla443_pm_tagger.py` | Prototype tagger and attributor (`python3 -m unittest test_cla443_pm_tagger -v`: 4 tests pass) |
| `b2_dec26_replay.py` → `tickets_dec26.json`, `shadow_pm_dec26.jsonl` | Prototype replay on 38 settled Dec 26 tickets; cross-check 74 of 74 with the join |
| `p0_inspect.py` | Schema inspection |

All of these scripts were executed in this session; Python was available.
