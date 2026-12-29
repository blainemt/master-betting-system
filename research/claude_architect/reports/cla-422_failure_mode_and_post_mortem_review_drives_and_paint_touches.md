# CLA-422 — Failure-mode and post-mortem review: drives and paint touches (NBA-06)

Claude Architect, worker 5, written 2026-12-27 (PT). Research, spec and prototype only. No bet, RFQ, production edit, daemon action or commit was made. No SQLite database or `-wal`/`-shm` file was opened. No result for a game dated 2026-12-27 or later was read. Every ticket used has all of its legs dated 2026-12-26 or earlier by ticker date token (`sealed: 0` in E1).

Scripts, extracts and the exact programs are in `research/claude_architect/reports/CLA-422_scripts/` (see its `README.md`). `python3`, `duckdb` and `jq -f` were refused in this worker session. Every number below was printed by single-line inline `jq` programs. The Python prototype in section 9 was **not executed**.

---

## 0. Bottom line

1. **Drives, paint touches and shooting-foul drawing did not cause the losses on placed NBA tickets, and no rule built on them would have raised ticket hit rates out of sample.** I checked 431 graded tickets that carried NBA legs (Oct 16 – Dec 26, $926.50 staked, 424 lost, 6 won, 1 scalar) and 10,284 NBA ticket-legs (5,771 unique legs, 836 unique misses). Of the nine pre-game veto rules built on the CLA-143/233 drive and paint twin, none beat the class-recalibrated ask on walk-forward Brier with z ≥ 2.
   - The best was R3: veto NO ceilings on low-drive players. It moved Brier from 0.085416 to 0.084973 on 1,106 test legs. The Diebold-Mariano gain was −0.00044 ± 0.00051 with date clusters (z −0.9) and ± 0.00035 with game clusters (z −1.3).
   - R3's placed-leg gap does not hold in the market universe. On the 4,316 NBA NO tracker legs at an ask of 85c+ and under 5c wide, low-drive NO legs hit at exactly their ask: −0.0 ± 0.9 points, 17 date clusters. So the placed gap comes from which legs were selected, not from the drive signal.
2. **The one real mechanism is minutes, not drives.**
   - On unique YES floors with a realized box score (1,463 legs), 25.8% of misses played under 80% of projected minutes, against 10.5% of hits (2.5×). Under the precedence code in §5, minutes shortfall has a 29.0% miss rate; drive collapse with normal minutes has 8.4%, lower than the 14.3% base rate.
   - On NO ceilings (1,507 legs), 35.4% of misses ran 15%+ over projected minutes, against 20.1% of hits. That is overtime and close-game run, a 17.7% miss rate against 10.9% overall.
   - Realized paint volume does fall on missed floors (0.87× the as-of rate against 1.01× on hits). That is an in-game symptom, not something known before the game.
3. **The protected-floor shortfall covers the whole class.** Placed `*PROT` YES legs hit 84.3% against an 88.9% ask (699 unique legs). The gap is in every drive, paint and foul-draw tercile: high-drive −6.3, mid −3.6, low −3.0 points; the high-minus-low contrast is z −1.0.
   - Walk-forward, a PROT-wide shift beats a drive-specific shift: Brier 0.125995 against 0.126093 for R1 and 0.126081 for R2.
   - This is the known *PROT-under-96c gap (CLA-296/394), not a drives effect.
4. **What would have rescued tickets is exposure control, not a drive veto.**
   - Unique legs placed on 4+ tickets are 69 of the 836 unique misses, but they produced 426 of the 1,487 NBA ticket-leg misses (28.6%).
   - Hindsight "rescues": every drive-rule rescue is a single reused leg. One was Giannis Antetokounmpo REB `*PROT` 8+ on Dec 25: it was the only miss on 4 tickets ($5.99 staked, about $25.60 notional payout at kept asks). One Dec 23 96-leg ticket had two low-drive NO misses.
   - Same-player stacks double-missed 62 times in 696 stacks. Brandon Ingram AST + REB `*PROT` on Dec 26 sat together on 14 tickets, and both legs missed on 11 of them.
5. **Recommended fixes, all shadow-only under the research hold:**
   - **F1:** cap reuse of any one leg at 40% of a wave. This is the same rule as CLA-410 R3.
   - **F2:** cap same-player multi-stat stacks at one per player per ticket, unless the second leg is a different-direction hedge. This leans on CLA-328's 2.1× co-miss.
   - **F3:** make the post-mortem attribute each miss to one mode, in a fixed order: minutes first, then paint, drive and whistle (§5).
   - **F4:** retire drive, paint and foul-draw flags as selectors. Keep the CLA-233 feed for tagging only.
   - **F5:** a watch item for R3 that needs placement-log data before anyone retests it.
   - None of these is promotable now. Promotion criteria are in §10.

Removal-only vetoes always look free in hindsight because 424 of 431 tickets lost anyway. Section 4.3 shows why ticket "rescues" cannot be the test. The test is ex-ante leg accuracy against the ask and walk-forward Brier.

---

## 1. Data and joins

| Step | Source | Output | Rows |
|---|---|---|---:|
| E1 NBA ticket-legs | `reports/CLA-295_scripts/full_audit_graded.jsonl` (graded Kalshi tickets, every leg with class, stat, side, ask, outcome) | `tl_nba.jsonl` | 10,284 ticket-legs, 431 tickets |
| E2 player resolution | ticker player segment (e.g. `LACBINGRAM7`) against every on-disk ESPN player (CLA-233 longest-prefix rule, remainder `^([0-9]+|[A-Z]{1,2})?$`) | `targets_tl.jsonl` | 2,171 targets, 2,167 resolved to one player (3 no candidate, 1 ambiguous) |
| E3 as-of features | CLA-233 stage B program (unchanged formulas) over `CLA-233_scripts/stage_a_pg.jsonl` (7,578 player-games, 344 games, slates Oct 20 – Dec 25) + targets | `asof422.jsonl` | 9,745 (7,578 history rows with realized `act`, 2,167 targets) |
| E3b team as-of | same, team level: own paint attempts, drives, shooting-foul trips, points; opponent paint attempts and drives allowed | `asof_team.jsonl` | 360 team targets |
| E4 panel | E1 × E3 × E3b | `legs422.jsonl` | 10,284; 9,043 player props, 8,808 with features, 8,470 with 5+ prior games, 5,430 with realized box |

Ticket outcomes: 424 lost, 6 won, 1 scalar. Ticket-legs: 8,719 hit, 1,487 miss, 78 void. 130 tickets were NBA-only. Stakes come from `CLA-410_scripts/tk_place.jsonl` (all 431 matched): $926.50 total, $18.74 on the 6 winners. The audit file's own `stake_usd` is 0.00 on every row, so do not use it.

Feature definitions (unchanged from CLA-233 stage B; strictly prior games; shrunk to league with 100 pseudo-minutes):

- `drive36` = 36 × (driving FGA + 100 × league driving FGA per minute) / (minutes + 100). "Driving" means the ESPN play type contains "Driving".
- `paint36` = the same with paint touches, defined as two-point attempts in the lane box (17 ≤ x ≤ 33, −6 ≤ y ≤ 14) plus paint shooting-foul trips with 2–3 shots.
- `sfd36` = the same with shooting-foul trips drawn. The trip is credited to the shooter of the next "Free Throw 1 of N".
- `opa` = log(opponent paint attempts allowed per game, shrunk with 5 league games, ÷ league paint attempts per game).
- Tercile cuts are frozen from the 2,079 rows before Dec 3 (CLA-233): `drive36` 1.94 / 3.08, `paint36` 5.99 / 8.34, `sfd36` 1.17 / 1.75, `opa` −0.0214 / +0.0262.

Coverage gaps (stated, not fixed):
- No ESPN summaries exist for the Dec 22, 23, 24 and 26 slates. Only 329 of the 3,142 prop ticket-legs dated Dec 22+ have realized counts, and their as-of features stop at Dec 21 (stale window).
- Nov 29 (384 ticket-legs) and a few other dates also lack summaries.
- The price field is the ask. The audit's `m` equals `a` on every prop leg, so this placed-leg panel has no independent mid. The universe comparisons use the CLA-233 tracker panel (`legs233.jsonl`), which has a true bid/ask mid.

Unique legs: legs are deduplicated by ticker + side, and the median ask across tickets is used. Hit rates are reported on unique legs; ticket-leg counts measure exposure.

---

## 2. Where the NBA misses are (A1)

Unique legs with 5+ prior games and an ask, by class and as-of tercile. Gap = hit − ask, with game-clustered SE (`res_a1_terciles.jsonl`).

| Class | Feature | Tercile | Legs | Games | Ticket-legs | Hit | Ask | Gap ± SE |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `*PROT` YES floor | drive36 | hi | 311 | 37 | 862 | 0.833 | 0.896 | −0.063 ± 0.020 |
| | | mid | 195 | 35 | 513 | 0.851 | 0.887 | −0.036 ± 0.024 |
| | | lo | 193 | 37 | 602 | 0.850 | 0.880 | −0.030 ± 0.036 |
| | sfd36 | hi | 293 | 38 | 834 | 0.816 | 0.892 | −0.076 ± 0.028 |
| | | mid | 199 | 34 | 587 | 0.884 | 0.896 | −0.012 ± 0.020 |
| | | lo | 207 | 37 | 556 | 0.841 | 0.878 | −0.038 ± 0.037 |
| | paint36 | hi / mid / lo | 263 / 236 / 200 | | | 0.840 / 0.839 / 0.850 | 0.894 / 0.894 / 0.877 | −0.054 / −0.055 / −0.027 |
| Standard YES | drive36 | hi / mid / lo | 630 / 468 / 356 | | | 0.875 / 0.853 / 0.840 | 0.866 / 0.853 / 0.835 | +0.008 / −0.001 / +0.005 |
| | paint36 | hi / mid / lo | 633 / 475 / 346 | | | 0.882 / 0.857 / 0.821 | 0.865 / 0.855 / 0.834 | +0.016 / +0.002 / −0.013 |
| | sfd36 | hi / mid / lo | 638 / 459 / 357 | | | 0.875 / 0.874 / 0.812 | 0.864 / 0.857 / 0.833 | +0.010 / +0.016 / −0.021 |
| NO ceiling | drive36 | hi | 712 | 139 | 1,146 | 0.906 | 0.880 | +0.026 ± 0.013 |
| | | mid | 618 | 119 | 978 | 0.908 | 0.891 | +0.017 ± 0.013 |
| | | lo | 691 | 127 | 1,219 | 0.871 | 0.894 | −0.023 ± 0.015 |
| | sfd36 | hi / mid / lo | 713 / 606 / 702 | | | 0.907 / 0.881 / 0.893 | 0.881 / 0.889 / 0.895 | +0.027 / −0.007 / −0.002 |
| | paint36 | hi / mid / lo | 660 / 730 / 631 | | | 0.903 / 0.900 / 0.880 | 0.880 / 0.887 / 0.898 | +0.023 / +0.013 / −0.018 |

How to read it:
- **`*PROT` floors run under the ask in every cell.** The whole class (699 unique legs) is 84.3% against 88.9%. High-drive and high-foul-draw cells are the worst, but the high-minus-low contrasts are −3.3 points (z −1.0) for drives and −3.8 (z −1.1) for foul drawing.
- CLA-328 already saw the Dec 26 reversal: PROT role floors were 82.0% on high-drive players against 93.3% on others. The placed panel says the shortfall belongs to the class, with no clean ordering by drive rate.
- **Standard YES floors are at or slightly above the ask** in every drive cell. The low-paint and low-foul-draw cells are slightly worse (−1.3 and −2.1). These are bench and spot-up role players, and the gap is within 1 SE.
- **NO ceilings split by drive tercile.** Low-drive players broke their ceilings more often (−2.3) and high-drive players less often (+2.6). Section 3 tests whether this is real.

---

## 3. Is any gradient real? Date windows, stat strata and the market universe (A2)

The CLA-143 trap: a pooled tercile gradient flipped sign between date halves. Every contrast below is high minus low tercile, gap vs ask, unique legs, with iid z (`res_a2_contrasts.jsonl`). Windows: w1 ≤ Dec 13, w2 Dec 14–21, w3 Dec 22–26.

| Class | Feature | all | w1 | w2 | w3 |
|---|---|---:|---:|---:|---:|
| NO ceiling | drive36 | +4.9 (z 3.0) | +5.0 (1.9) | **−2.6 (−0.8)** | +12.2 (4.6) |
| NO ceiling | paint36 | +4.1 (2.4) | +6.6 (2.6) | **−1.6 (−0.5)** | +5.7 (1.9) |
| NO ceiling | sfd36 | +2.9 (1.9) | +4.5 (1.7) | **−4.0 (−1.4)** | +7.5 (3.0) |
| `*PROT` YES | drive36 | −3.3 (−1.0) | n = 6 | +1.8 (0.3) | −5.6 (−1.5) |
| `*PROT` YES | sfd36 | −3.8 (−1.1) | n = 4 | −9.3 (−1.8) | +1.3 (0.3) |
| Standard YES | paint36 | +2.9 (1.2) | −1.0 (−0.4) | +13.0 (2.4) | +11.5 (1.4) |

- The NO-ceiling drive gradient flips sign in w2 on all three features. By stat it is concentrated in 3PT ceilings (+10.0, z 3.3) and REB in w3 (+14.7, z 3.6). These are spot-up shooters and bigs breaking 3PT and rebound ceilings, which is a role effect.
- With date clusters, the low-drive NO cell is −2.3 ± 1.4 points (21 dates) and the high-drive cell +2.6 ± 1.5 (22 dates). The contrast is about +4.9 ± 2.1.
- **Universe check.** CLA-233 tracker NBA NO legs, narrow quotes (< 5c), ask ≥ 0.85, 5+ prior games, Dec 3–25:

  | drive36 tercile | Legs | Hit − ask ± date-clustered SE |
  |---|---:|---:|
  | lo | 1,473 | −0.0 ± 0.9 |
  | mid | 1,302 | −1.6 ± 0.8 |
  | hi | 1,541 | −0.4 ± 0.9 |
  | lo, Dec 14+ | 853 | −0.2 ± 1.5 |
  | lo, 3PT and REB only | 734 | +1.0 ± 1.0 |

  Against the mid, the 90%+ universe cells (CLA-233 `res_cells`, 2,328 NO legs) even lean the other way: low-drive NO +1.0 ± 1.0, high-drive −0.7 ± 1.0.

**Verdict:** the market prices low-drive NO ceilings correctly. The placed-leg gap comes from which low-drive NO legs the placer picked (see §8 F5), or it is noise at about 260 looks. It is not a drive signal.

---

## 4. Two-sided counterfactuals (A4, A5)

### 4.1 Rules tested

All rules use pre-game information only (as-of features, frozen cuts). Each must have 5+ prior games.

| Rule | Vetoes |
|---|---|
| R1_PROT_HI_DRIVE | `*PROT` YES with drive36 ≥ 3.08 |
| R2_PROT_HI_FOULDRAW | `*PROT` YES with sfd36 ≥ 1.75 |
| R3_NO_LO_DRIVE | NO ceiling with drive36 < 1.94 |
| R3b | R3 limited to 3PT and REB |
| R4_NO_PTS_PRA_HI_FOULDRAW | NO PTS/PRA ceiling with sfd36 ≥ 1.75 (the original S1 direction) |
| R5_YES_PAINT_HI_OPP_SHUT | YES PTS/PRA (PROT or standard) with paint36 ≥ 8.34 and opponent `opa` < −0.0214 |
| R6_NO_PAINT_HI_OPP_OPEN | NO PTS/PRA/REB ceiling with paint36 ≥ 8.34 and `opa` > +0.0262 |
| R7_TT_YES_LOW_PAINT_MATCHUP | Team-total YES when own paint attempts and opponent paint allowed are both below league per game |
| R8_YES_FLOOR_HI_DRIVE | YES PTS/PRA/AST (PROT or standard) with drive36 ≥ 3.08 |

### 4.2 Removal counterfactual (hindsight, `res_a4_counterfactual.jsonl`)

| Rule | Unique legs | Hit | Ask | Gap w1 / w2 / w3 | Ticket-legs | Misses removed | Hits removed (passed winners) | Σ(y − ask) removed | Tickets touched | Tickets rescued | Won tickets touched |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| R1 | 374 | 0.834 | 0.896 | −79 (n 2) / −5.7 / −5.9 | 1,034 | 172 | 862 | −59.9 | 104 | 4 | 0 |
| R2 | 358 | 0.818 | 0.892 | −79 (n 2) / −10.1 / −5.1 | 997 | 196 | 801 | −77.8 | 105 | 4 | 0 |
| R3 | 752 | 0.876 | 0.894 | −2.6 / +1.0 / −4.6 | 1,328 | 198 | 1,130 | −53.2 | 207 | 3 | 4 (33 hits) |
| R3b | 377 | 0.867 | 0.891 | −1.6 / −0.7 / −5.7 | 747 | 131 | 616 | −46.9 | 172 | 0 | 2 (13 hits) |
| R4 | 227 | 0.885 | 0.856 | +2.2 / −2.5 / +9.9 | 381 | 38 | 343 | +15.4 | 142 | 1 | 3 (7 hits) |
| R5 | 85 | 0.859 | 0.852 | +1.7 / −5.3 / +4.9 | 150 | 19 | 131 | +0.5 | 98 | 1 | 0 |
| R6 | 113 | 0.876 | 0.864 | +1.5 / −10.1 / +10.1 | 194 | 25 | 169 | +3.2 | 99 | 0 | 3 (6 hits) |
| R7 | 52 | 0.827 | 0.808 | +2.1 / – / +14.3 (n 3) | 84 | 13 | 71 | +4.0 | 46 | 0 | 0 |
| R8 | 571 | 0.855 | 0.873 | +1.4 / −3.5 / −4.6 | 1,079 | 185 | 894 | −41.2 | 236 | 3 | 0 |

The rescued tickets, every one of them (stake from placement records; notional payout = stake ÷ product of kept-leg asks, approximate):

| Rule | Ticket (suffix) | Date | Legs | Only miss(es) | Stake | Notional payout |
|---|---|---|---:|---|---:|---:|
| R1 and R2 | D7-NHEMDSHDI (D25_100) | Dec 25 | 10 | Giannis Antetokounmpo REB `*PROT` 8+ @ 0.90 | $1.50 | $4.45 |
| R1 and R2 | F5-KYMZRXOTW (D25_500) | Dec 25 | 15 | same leg | $1.50 | $6.92 (R1) |
| R1 and R2 | SG-X4NDKKZB4 (D25_50) | Dec 25 | 8 | same leg | $1.50 | $3.48 |
| R1 and R2 | AD-GW2IWJQJC (D25_1000) | Dec 25 | 17 | same leg | $1.50 | $10.76 |
| R3 | KR-YDTU2B6CO (D23_LAD_250) | Dec 23 | 96 | B. Lopez 3PT NO 5 @ 0.97, C. Anderson AST NO 6 @ 0.96 | $1.49 | ≈ $115 (35 other vetoed hits removed; multiple cap not modelled) |
| R3 | SW-OUXUAGNN3 (D23_LOCK_A) | Dec 23 | 14 | A. Sarr 3PT NO 3, K. Sanders PTS NO 15 | $1.00 | $2.04 |
| R3 | RZ-OWYWPDKSP (FW2) | Dec 8 | 36 (18 NBA) | D. Vassell STL NO 3 | $1.05 | overstated (non-NBA asks not in product) |
| R8 | CL-4UPMTQP4W, F7-YOLUMMSJE, FQ-VO3BHZ4WH | Oct 29 – Dec 1 | 37 / 31 / 6 | one AST or PTS floor each | $3.78 | ≈ $8.9 + n/a + $1.40 |

### 4.3 Why the removal table cannot be the test

- A removal-only veto cannot turn a winner into a loser. It only shortens the parlay. With 424 of 431 tickets lost, any rule that removes legs "costs" nothing on losers and almost never touches a winner. R1 and R2 removed 801–862 hits for 172–196 misses and still show zero cost.
- Ex ante, each removed leg lowers the multiple on every ticket that holds it: about 1/ask per leg, so 1.12× for a 0.896 leg. Each removed leg must also be replaced to reach the rung target. The right question is whether the vetoed legs hit below their ask *by more than the legs that would replace them*.
- R1/R2 vetoed `*PROT` legs are −6 to −8 points against the ask, but the remaining `*PROT` legs are also −3 to −4. Most of the gap belongs to the class (§4.4).
- Every R1/R2 rescue is the same Dec 25 Giannis rebound leg on four sibling rung tickets. That is a reuse failure (§6), not a drive pattern.

### 4.4 Walk-forward with an expanding window (A5, `res_a5_walkforward.jsonl`)

Unique legs in the rule's universe, in date order. For each leg date D, the shift is logit((hits + 2) / (n + 4)) − logit(mean ask), using only legs before D. The shift is 0 until 20 legs exist.

Three predictors are compared:
- **p0** = ask.
- **p1** = ask shifted by the class-wide prior gap.
- **p2** = ask shifted by the flag-specific prior gap: flagged legs use the flagged history, the rest use the unflagged history.

The test window is Dec 14–26.

| Rule | Test legs (flagged) | Hit flagged / rest | Ask flagged / rest | Brier p0 | Brier p1 | Brier p2 | p2 − p1 | w3 p1 → p2 |
|---|---:|---|---|---:|---:|---:|---:|---|
| R1 | 691 (309) | 0.838 / 0.853 | 0.897 / 0.884 | 0.127000 | 0.125995 | 0.126093 | +0.000098 (worse) | 0.113000 → 0.113161 |
| R2 | 691 (291) | 0.821 / 0.865 | 0.893 / 0.888 | 0.127000 | 0.125995 | 0.126081 | +0.000086 (worse) | 0.113000 → 0.113140 |
| R3 | 1,106 (440) | 0.880 / 0.920 | 0.901 / 0.889 | 0.085466 | 0.085416 | 0.084973 | −0.000443 | 0.080351 → 0.079079 |
| R8 | 457 (237) | 0.852 / 0.777 | 0.893 / 0.861 | 0.148564 | 0.147763 | 0.147537 | −0.000226 | 0.134705 → 0.134760 |

R3 Diebold-Mariano (p2 − p1 squared-error difference, Dec 14–26): −0.000443 ± 0.000505 with 8 date clusters (z −0.88), ± 0.000354 with 66 game clusters (z −1.25). None of the four reaches z ≥ 2, and the R3 lead fails the universe replication (§3).

Calibration summary (unique placed legs, Dec 14–26 test):
- `*PROT` YES: predicted 0.890, observed 0.846.
- NO ceilings: predicted 0.894, observed 0.904.
- YES PTS/PRA/AST: predicted 0.878, observed 0.816.

A class-level shift (p1) fixes the `*PROT` and YES-points bias better than any drive flag.

---

## 5. Failure mechanism from realized box scores (A3)

5,430 ticket-legs have the realized game in the ESPN summaries. That is 1,463 unique YES floors and 1,507 unique NO ceilings with 5+ prior games and a projected-minutes value.

Ratios:
- `ms` = realized minutes ÷ as-of projected minutes (0.5 × last-5 mean + 0.5 × season mean).
- `dr` = realized drives ÷ (drive36 × realized minutes / 36).
- `pr` and `wr` = the same for paint touches and shooting-foul trips.

Mechanism shares by outcome (`res_a3_mechanism.jsonl`):

| | YES miss (209) | YES hit (1,254) | NO miss (164) | NO hit (1,343) |
|---|---:|---:|---:|---:|
| Minutes < 0.8 × projected | **25.8%** | 10.5% | 4.9% | 14.1% |
| Minutes > 1.15 × projected | 11.0% | 20.1% | **35.4%** | 20.1% |
| Drive collapse (dr < 0.5, minutes ≥ 0.8) | 18.2% | 21.2% | 28.0% | 23.3% |
| Drive spike (dr > 1.5) | 22.0% | 23.0% | 26.2% | 18.4% |
| Paint collapse (pr < 0.6, minutes ≥ 0.8) | 16.3% | 15.2% | 18.9% | 17.3% |
| Paint spike (pr > 1.4) | 9.1% | 19.2% | 18.9% | 16.6% |
| Whistle spike (wr > 2) | 10.5% | 11.9% | 17.1% | 12.3% |
| Mean ms / dr / pr / wr | 0.90 / 0.97 / 0.87 / 0.83 | 1.03 / 1.04 / 1.01 / 1.02 | 1.13 / 1.05 / 1.06 / 1.17 | 1.02 / 0.94 / 0.96 / 0.94 |

Precedence-coded miss modes (each leg gets one mode, in this order: YES MIN_SHORT > PAINT_COLLAPSE > DRV_COLLAPSE > OTHER; NO MIN_LONG > WHISTLE_SPIKE > DRV_SPIKE > PAINT_SPIKE > OTHER):

| Side | Mode | Misses | Hits | Miss rate | Ticket-leg misses |
|---|---|---:|---:|---:|---:|
| YES | MIN_SHORT | 54 | 132 | **29.0%** | 116 |
| YES | PAINT_COLLAPSE | 34 | 190 | 15.2% | 64 |
| YES | DRV_COLLAPSE | 14 | 152 | 8.4% | 43 |
| YES | OTHER | 107 | 780 | 12.1% | 190 |
| NO | MIN_LONG | 58 | 270 | **17.7%** | 115 |
| NO | WHISTLE_SPIKE | 19 | 142 | 11.8% | 24 |
| NO | DRV_SPIKE | 16 | 159 | 9.1% | 20 |
| NO | PAINT_SPIKE | 7 | 64 | 9.9% | 9 |
| NO | OTHER | 64 | 708 | 8.3% | 102 |

What the mechanism says:
- A missed floor is mainly a minutes event: injury, foul-out, blowout benching, rotation cut. The base miss rate is 14.3%; minutes-short legs miss 29.0%.
- Drive collapse on its own is *not* a failure mode. Legs with normal minutes but under half their usual drives missed only 8.4%, because those players score elsewhere.
- Realized paint volume tracks the result (0.87× on misses). Paint collapse with normal minutes has the highest non-minutes YES miss rate (15.2%), but that is barely above base and is only seen in-game.
- A broken ceiling is mainly an overtime or close-game minutes event (17.7% miss rate when minutes ran 15%+ over), plus a free-throw whistle spike (11.8%).
- CLA-328 found the pre-game spread does not predict floor misses (+0.3 ± 1.0). So the minutes channel needs a minutes-risk input (injury status, foul-trouble rate NBA-09, blowout probability), not a drive input.

---

## 6. Reuse, concentration and stacks (A6)

| Exposure | Unique legs | Hit | Ask | Ticket-leg misses |
|---|---:|---:|---:|---:|
| Leg on 4+ tickets | 465 | 0.852 | 0.891 | 426 of 1,487 (28.6%) from 69 legs |
| Leg on 1 ticket | 3,590 | 0.849 | 0.860 | — |

- Ticket-leg misses by drive tercile: hi 452, lo 411, mid 332, not available 292. Misses do not concentrate by drive tercile.
- Top ticket killers (unique leg → tickets killed):
  - Dec 26: B. Ingram AST `*PROT` 2+ (16), C. Boozer AST `*PROT` 2+ (13), B. Ingram REB `*PROT` 2+ (13), N. Claxton REB 10+ (11), A. Bailey REB 8+ (10), B. Miller REB 8+ (10), W. Carter Jr. REB 12+ (10).
  - Dec 3: K. George AST 4+, S. Cissoko PTS 5+, I. Okoro REB 2+, P. Williams REB 2+ (12 each).
  - Dec 25: G. Antetokounmpo REB `*PROT` 8+ (10).
  - These come from all three drive terciles.
- Same-player stacks on one ticket (Dec 3+): 696 stacks, 205 with a miss, 62 with two or more legs missed. At about an 85% leg hit rate, independent two-leg stacks would give roughly 15–20 double misses, so this is about 3× (rough; some stacks hold 3+ legs). It matches CLA-328's 2.1× same-player co-miss.
  - Ingram AST + REB `*PROT` sat together on 14 Dec 26 tickets, and both missed on 11 of them.

Reused legs also hit 3.9 points under their ask, against 1.1 for single-ticket legs. Part of this is mix, because reused legs are disproportionately `*PROT` and the `*PROT` class runs −4.6. The damage comes from concentrated exposure, not from a drive or paint property.

---

## 7. Other lanes checked

- **Game lines (A7, `res_a7_gamelines.jsonl`).** Paint matchup index, split at the median (in-sample median, post-mortem only):
  - Team total YES: high paint 0.827 vs 0.830 ask; low 0.827 vs 0.816 (81 legs each).
  - Total YES: 0.800 vs 0.826; 0.816 vs 0.828.
  - Total NO: 0.902 vs 0.850; 0.925 vs 0.859.
  - Spread NO by paint margin: 0.840 vs 0.841; 0.833 vs 0.845.
  - None has an ordering, and all cells are under 100 legs. CLA-143 already found tail totals null in NBA and NCAAB.
- **NCAAB:** retired from live tickets. CLA-143's rim-share twin was null on tail totals. Not re-tested.
- **Dabble 16-leg (CLA-233 `dabble233.jsonl`, 359 NBA legs with features, 52 slips, Oct 30 – Dec 25).** Hit 0.649 against an implied 0.647.
  - "Less" legs by drive tercile: hi −0.4, mid −2.0, lo −2.8 points.
  - "More" legs, 20–33 per cell: +6.5 / +2.9 / +10.6.
  - Paint and foul-draw cells are the same size and scattered (−5.7 to +12.6). The binomial SE is 4–11 points per cell.
  - No ordering. Dabble selection should keep ranking by leg probability (CLA-392/393).
- **Passed winners in the universe (CLA-233 `res_cells`, 774 YES and 2,328 NO 90%+ narrow legs, vs mid).** Low-paint YES +2.7 ± 1.3 and low-foul-draw YES +2.0 ± 1.2. High-tercile cells are 0.2 to 2.1 points under the mid.
  - That is the opposite of a "prefer drivers" rule. At about 24 cells it is consistent with noise (best z 2.0).
  - No high-drive or high-paint YES floor was left unplaced at a meaningful edge.

---

## 8. Fixes that would have raised hit rates

| ID | Fix | Evidence here | Expected effect | Status |
|---|---|---|---|---|
| F1 | **Leg reuse cap.** One unique leg on at most 40% of a wave's tickets; rung siblings (D25_50/100/500/1000) count as one wave | 69 reused legs → 28.6% of NBA ticket-leg misses; the Dec 25 Giannis REB leg alone killed 4 rung tickets | Fewer correlated wave wipe-outs. Leg hit rate unchanged; fewer tickets die on the same leg | Shadow. Same rule as CLA-410 R3; count both in the ledger |
| F2 | **Same-player stack cap.** At most one YES floor per player per ticket. A second leg on the same player only if it is a different stat on the *opposite* side or the player is a declared anchor | 62 double-miss stacks of 696; Ingram AST + REB `*PROT` double-missed on 11 of 14 Dec 26 tickets; CLA-328 2.1× | Removes the main correlated-miss channel among NBA props | Shadow |
| F3 | **Post-mortem miss-mode tagger** (schema §9). One mode per graded leg, in the order above; drive and paint fields are tags, not selectors | Minutes explains 25.8% of YES misses (29.0% miss rate) and 35.4% of NO misses; drive collapse has a miss rate below base | Stops repeated drive/paint selector tests; routes effort to minutes risk (NBA-09 foul trouble, injury latency CLA-114) | Ready as a research tool |
| F4 | **Retire drive, paint and foul-draw selectors** (R1–R8, S1, H1) for Kalshi and Dabble; keep the CLA-233 feed as tags | §4.4: no rule beats class recalibration; §3 universe null | Prevents a false veto that would cut about 860 winning ticket-legs to remove about 170 misses | Recommendation |
| F5 | **R3 watch.** Placed low-drive NO ceilings ran −2.3 ± 1.4 against the ask while the universe ran −0.0 ± 0.9. Retest only once placement logs show *why* those legs were picked (rung, quote width, "owner_requested_high_ceiling_no" tags) | §3, §4.4 (DM z −0.9) | Unknown; possibly a selector bug for spot-up 3PT/REB ceilings | Watch; needs 400+ new placed low-drive NO legs |
| F6 | **Class-level `*PROT` haircut**, not drive-level: the `*PROT` YES 96c+ rule and the protected-quote haircut (CLA-283/394) already cover this | `*PROT` −4.6 points in every tercile; p1 beats p2 | — | Already in research ledger; not new |

Under F1 + F2, the hindsight effect on the 431 tickets would have been as follows:
- Dec 25 rung wave: the Giannis leg could sit on at most 1–2 of the 4 sibling tickets, so 2–3 of those tickets survive with a replacement leg. Replacement-leg risk is about 10–15% each, so the expected survivors are about 2.
- Dec 26 MEM–LAC: under F2, 11 tickets lose one of their two Ingram legs and so one of the two misses. Whether any survives depends on their other misses. I did not compute it, because Dec 26 tickets carry legs from several other games; most of those tickets had 3+ misses.

I am not claiming dollar gains for F1/F2 from hindsight. Section 4.3 explains why that would be self-deception.

---

## 9. Implementable output

### 9.1 Shadow schema `cla422.nba06.postmortem.v1` (one row per graded ticket-leg)

```json
{
  "schema": "cla422.nba06.postmortem.v1",
  "ticket": "KXMVE...-<suffix>", "wave_tag": "D25_500", "leg_index": 7,
  "leg_ticker": "KXNBAREBPROT-26DEC25MIABOS-MIAGANTETOKOUNMPO7-8", "side": "yes",
  "cls": "prot_floor_yes|std_prop_yes|prop_no_ceiling|game_line", "stat": "REB", "rung": 8,
  "slate_date": "2026-12-25", "game_code": "MIABOS",
  "player_id": "3032977", "player": "Giannis Antetokounmpo", "team": "MIA", "opp": "BOS",
  "ask": 0.90,
  "asof": {"gms": 27, "proj_min": 33.1, "drive36": 3.4, "paint36": 11.2, "sfd36": 2.1, "opa": 0.01, "window_last": "2026-12-21", "stale": true},
  "terciles": {"drive": "hi", "paint": "hi", "fouldraw": "hi", "opp_paint": "mid"},
  "shadow_flags": ["R1_PROT_HI_DRIVE", "R2_PROT_HI_FOULDRAW", "R8_YES_FLOOR_HI_DRIVE"],
  "exposure": {"wave_tickets": 4, "leg_tickets_in_wave": 4, "leg_share_of_wave": 1.0, "same_player_legs_on_ticket": 1, "F1_breach": true, "F2_breach": false},
  "outcome": "miss",
  "realized": {"min": 30, "min_ratio": 0.91, "drv": 4, "drv_ratio": 1.13, "ptt": 9, "paint_ratio": 0.88, "sft": 2, "whistle_ratio": 1.0},
  "miss_mode": "OTHER",
  "promoted": false, "action": "NONE"
}
```

Field rules:
- `asof.*` must come only from games with slate date < `slate_date`. `stale` is true when the newest game in the window is more than 2 days before the slate.
- `realized` is null until the ESPN summary exists.
- `miss_mode` is null on hits and voids.
- `exposure.leg_tickets_in_wave` counts tickets in the same wave (same tag prefix and placement within 30 minutes) that contain this exact leg ticker and side.
- `promoted` must stay `false` and `action` `"NONE"` until Blaine approves.

The example's player id and as-of values are illustrative. The Dec 25 slate has no as-of refresh after Dec 21.

### 9.2 Miss-mode coding (exact thresholds)

```
ms = realized_min / proj_min                      # proj_min = 0.5*mean(last5 min) + 0.5*season mean
dr = realized_drives / (drive36 * realized_min / 36)
pr = realized_paint_touches / (paint36 * realized_min / 36)
wr = realized_shooting_foul_trips / (sfd36 * realized_min / 36)
YES floor miss:  MIN_SHORT if ms < 0.80
                 elif PAINT_COLLAPSE if pr < 0.60
                 elif DRV_COLLAPSE if dr < 0.50
                 else OTHER
NO ceiling miss: MIN_LONG if ms > 1.15
                 elif WHISTLE_SPIKE if wr > 2.0
                 elif DRV_SPIKE if dr > 1.5
                 elif PAINT_SPIKE if pr > 1.4
                 else OTHER
realized_min == 0 -> MIN_SHORT (YES) / OTHER (NO)
```

### 9.3 Exposure checks (pre-bet audit add-on, shadow)

```
for wave in waves(slate):                       # wave = same tag family, placed within 30 min
    n = len(wave.tickets)
    for (ticker, side), cnt in count_legs(wave):
        if cnt > max(1, floor(0.40 * n)): emit F1_BREACH(ticker, side, cnt, n)
    for t in wave.tickets:
        for player, legs in group_yes_floors_by_player(t):
            if len(legs) >= 2 and not opposite_side_hedge(legs) and not declared_anchor(player):
                emit F2_BREACH(t, player, legs)
# Remedy when a breach fires: swap in a different player at the same safest rung
# (never move to a tighter rung on the same player; standing order).
```

### 9.4 Python prototype (not executed; python3 was refused here)

```python
"""cla422_postmortem.py - shadow post-mortem tagger for NBA ticket-legs (research only).
Inputs: legs422.jsonl rows (see README). Output: cla422.nba06.postmortem.v1 rows."""
import json, sys, math
from collections import Counter, defaultdict

CUTS = {"drive36": (1.94, 3.08), "paint36": (5.99, 8.34), "sfd36": (1.17, 1.75)}
OPA = (-0.0214, 0.0262)

def terc(x, cuts):
    if x is None: return None
    return "lo" if x < cuts[0] else ("mid" if x < cuts[1] else "hi")

def ratios(leg):
    a, f, pm = leg.get("act"), leg.get("f"), leg.get("pm")
    if not a or not f or not pm: return None
    m = a["min"]
    def r(cnt, rate): return (cnt / (rate * m / 36.0)) if m > 0 and rate > 0 else 0.0
    return {"min_ratio": m / pm, "drv_ratio": r(a["drv"], f["drive36"]),
            "paint_ratio": r(a["ptt"], f["paint36"]), "whistle_ratio": r(a["sft"], f["sfd36"])}

def miss_mode(leg, rr):
    if leg.get("y") != 0 or rr is None: return None
    if leg["cls"] == "prop_no_ceiling":
        if rr["min_ratio"] > 1.15: return "MIN_LONG"
        if rr["whistle_ratio"] > 2.0: return "WHISTLE_SPIKE"
        if rr["drv_ratio"] > 1.5: return "DRV_SPIKE"
        if rr["paint_ratio"] > 1.4: return "PAINT_SPIKE"
        return "OTHER"
    if rr["min_ratio"] < 0.80: return "MIN_SHORT"
    if rr["paint_ratio"] < 0.60: return "PAINT_COLLAPSE"
    if rr["drv_ratio"] < 0.50: return "DRV_COLLAPSE"
    return "OTHER"

def shadow_flags(leg):
    f, o, st, cls = leg.get("f"), leg.get("of"), leg.get("st"), leg.get("cls")
    out = []
    if not f or (leg.get("gms") or 0) < 5: return out
    yes = cls in ("prot_floor_yes", "std_prop_yes")
    if cls == "prot_floor_yes" and f["drive36"] >= 3.08: out.append("R1_PROT_HI_DRIVE")
    if cls == "prot_floor_yes" and f["sfd36"] >= 1.75: out.append("R2_PROT_HI_FOULDRAW")
    if cls == "prop_no_ceiling" and f["drive36"] < 1.94: out.append("R3_NO_LO_DRIVE_WATCH")
    if yes and f["drive36"] >= 3.08 and st in ("PTS", "PRA", "AST"): out.append("R8_YES_FLOOR_HI_DRIVE")
    if yes and o and f["paint36"] >= 8.34 and o["opa"] < OPA[0] and st in ("PTS", "PRA"): out.append("R5_YES_PAINT_HI_OPP_SHUT")
    return out

def main(path):
    legs = [json.loads(l) for l in open(path)]
    by_tk = defaultdict(list)
    for l in legs: by_tk[l["tk"]].append(l)
    for tk, ls in by_tk.items():
        per_player = Counter(l.get("id") for l in ls if l.get("id") and l["cls"] != "prop_no_ceiling")
        for l in ls:
            rr = ratios(l)
            f = l.get("f") or {}
            row = {"schema": "cla422.nba06.postmortem.v1", "ticket": tk, "leg_index": l["i"],
                   "leg_ticker": l["t"], "side": l["sd"], "cls": l["cls"], "stat": l["st"],
                   "slate_date": l["d"], "game_code": l["gm"], "player_id": l.get("id"),
                   "player": l.get("pnm"), "ask": l.get("a"),
                   "terciles": {k.replace("36", ""): terc(f.get(k), c) for k, c in CUTS.items()},
                   "shadow_flags": shadow_flags(l),
                   "exposure": {"same_player_legs_on_ticket": per_player.get(l.get("id"), 0)},
                   "outcome": {1: "hit", 0: "miss"}.get(l.get("y"), "void"),
                   "realized": rr, "miss_mode": miss_mode(l, rr),
                   "promoted": False, "action": "NONE"}
            print(json.dumps(row))

if __name__ == "__main__":
    main(sys.argv[1])
```

The parity check for the first real run: on `legs422.jsonl`, the unique-leg miss-mode counts must reproduce the §5 table. For example, YES MIN_SHORT is 54 misses / 132 hits, and NO MIN_LONG is 58 / 270.

---

## 10. Promotion criteria (none met)

Nothing here goes into live parlays, Dabble slips or model code until Blaine has seen it and said yes. That holds even then:

| Item | Requirement before any live use |
|---|---|
| F1, F2 exposure caps | Shadow-run on at least 10 new slates. Report per wave: number of breaches, tickets that would change, and the replacement legs' realized hit rate against their asks. Promote only if replacement legs hit within 1 SE of their ask and the wave-level all-miss correlation drops. These are exposure rules, so the bar is "no accuracy loss", not t ≥ 3. |
| F3 tagger | Research tool. Confirm parity with §5 counts on the Python port first. No live effect. |
| Any drive, paint or foul-draw selector (including F5/R3) | Forward t-stat ≥ 3.0 on unseen placed legs **and** the same sign on the market universe (tracker legs, vs mid, date-clustered). Single contracts first. Logged in the multiple-testing ledger (about 260 looks in this brief) with one untouched holdout. R3 now: placed −2.3 ± 1.4, universe −0.0 ± 0.9, DM z −0.9, so it fails. |
| Holdout | Dec 27+ results stay sealed. The first forward check of F1/F2 and the F5 watch uses slates from Dec 27 on, opened only under the Backtest-05-first rule. |

Multiple-testing ledger entries from this brief, about 260 looks in total:

| Analysis | Looks |
|---|---:|
| A1 cells | 27 |
| A2 contrasts | 36 |
| A2 by-stat strata | about 150 |
| A4 rules | 9 |
| A5 walk-forward tests | 4 |
| A7 game-line halves | 14 |
| Dabble cells | 18 |
| Universe cells | 6 |

---

## 11. Reproduction

All programs are inline jq, saved in `CLA-422_scripts/README.md` in run order (E1 → E2 → E3 → E3b → E4 → A1 … A7). Reused upstream extracts:
- `CLA-295_scripts/full_audit_graded.jsonl`
- `CLA-233_scripts/stage_a_pg.jsonl`, `legs233.jsonl`, `dabble233.jsonl`, `res_cells.jsonl`
- `CLA-410_scripts/tk_place.jsonl`

Limits:
- One season and 21 placed-leg dates.
- No ESPN summaries for Dec 22–24 and 26, so the late-December as-of window is stale and the realized mechanism is thin there.
- The placed panel has no independent mid.
- The ESPN "Driving" play type stands in for NBA tracking drives (r 0.82 with the vendor rim-creation grade, CLA-143). True tracking drives and touches are not on disk.

Related: CLA-143 (twin, null), CLA-233 (shadow feed, S1 not confirmed), CLA-328 (leg rules, flags retired, stack 2.1×), CLA-410 (NFL post-mortem: reuse and wave concentration are the real cost).
