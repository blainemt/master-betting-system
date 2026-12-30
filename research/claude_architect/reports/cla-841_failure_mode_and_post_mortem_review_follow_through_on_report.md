# CLA-841: Failure-mode and post-mortem review of CLA-791 (teammate-Out and absence leg rules, CLA-720 → 752 → 791), pass 3

**Run:** 2026-12-30, about 01:00 AM PT, Worker 2 (Architect/Professor). **Type:** research, spec and prototype. Nothing here is live. The Dec 27 research-only hold applies.

**What I did not do:** edit production code, place a bet, send or accept an RFQ, open any SQLite database or `-wal`/`-shm` file, touch a daemon, commit, or push. No secrets were read.

**Holdout:** every outcome comes from placed ticket-legs on games from Dec 3 to Dec 26 (`CLA-773_scripts/j773.jsonl`, max `d` = 2026-12-26). NHL absences filter `d <= "2026-12-26"`. NCAAB absences end on Dec 23. No result for a game on or after Dec 27 was opened.

**Tooling:** `python3` needs approval in this runner, so every number comes from inline jq. `CLA-841_scripts/pm841.py` mirrors the programs and was **not executed**.

**Evidence tags:** [M] measured here · [R] from a named earlier report · [P] proposed, not tested.

## Executive summary

CLA-720, 752 and 791 tested the teammate-Out and absence rules on **tracker legs**, the whole quoted market. CLA-738 tested NBA teammate news (S708-1) on tickets. Nobody had scored the CLA-791 NHL absence rules, S752-1, S690-2 or R6/R6′ on the legs and tickets we actually placed. This pass does that for 10,953 graded placed ticket-legs on 277 tickets ($661.14 staked, 4 all-hit). For each rule it builds a **two-sided counterfactual**: the misses the rule would have caught, the winners it would have thrown away, the tickets it would have rescued, and a random-drop placebo.

1. **No absence rule rescues tickets beyond chance** [M].
   - The union of the family's veto flags touches 220 tickets. It would have caught 294 missed legs but also thrown away 1,973 winners. It rescues **8 tickets against a placebo of 10.14** (z ≈ −0.7).
   - Individually:
     - CLA-791's own-team NHL veto: 0 rescues vs 0.87.
     - S752-1's veto on NCAAB overs: 0 vs 0.01. It would have dropped 42 winners to catch 2 misses.
     - S690-2: 0 vs 0.01.
     - The NBA NO-ceiling teammate-news flag: 6 vs 6.33.
     - R6 (NBA team-Out cap): 0 vs 0.16.
     - R6′ (NHL same-team cap): 3 vs 1.62.
2. **Placed legs with an absence flag hit more often, not less** [M].
   - At 85c+, flagged placed contracts beat their price by **+2.2 pp**; unflagged ones were at −0.6. The difference is +2.9 pp (SE 1.4, z 1.99, 90 games).
   - Flagged legs are 29% of eligible contracts but only 23% of misses.
   - The walk-forward tilt toward the flagged legs is **not stable**: dB t 1.44 overall, −0.88 in Dec 3–14 and 2.28 in Dec 15–26. It is logged as shadow **S841-1** (inverse). Standing rules forbid boosting a leg on news, so S841-1 can only act as a guard **against** absence vetoes.
3. **There is no NHL absence mechanism even before prices** [M]. Over 878 team-games:
   - Teams missing ≥ 1 top-6 F / top-4 D regular had a goal margin of **+0.05 (SE 0.16)**, against −0.02 for teams missing none.
   - Their win-by-2+ rate was 29.8% vs 28.0%.
   - The net-absence dose is flat: −2 → +0.16, +2 → −0.16.
   - The 9-for-9 NHL spread cell (t 4.97) is an all-hit artefact. This closes the NHL family for props, spreads and tail totals until a stamped lineup feed exists.
4. **The near-miss tickets were lost on known classes, not on absence** [M].
   - The 38 tickets lost by one or two legs had 60 missed legs: **37 player NO ceilings** (20 NHL, 17 NBA), 9 *PROT YES under 96c and 5 unprotected YES props. Only 16 of the 60 carried an absence flag (27%), the same as the 28% base rate.
   - The benchmark fix, blocking unprotected YES props and *PROT YES under 96c (G2 + R96, owned by CLA-738), rescues **47 tickets against a placebo of 26.3**. It is the only rule tested here that clearly beats random dropping, and its swap counterfactual lifts expected ticket wins from 4 to 10.2.
   - Dropping every player NO ceiling rescues 47 against 40.7, close to random, and *lowers* expected wins under a swap (3.01), because those legs hit at or above their price.
5. **New data trap** [M]. In `nhl_abs791`, the NJ–OTT box for Dec 3 has no skaters at all. Every oracle join therefore reads all 10 top regulars as absent on both teams, and 14 placed contracts look as if the player himself sat out. Any oracle absence join needs a guard requiring at least 18 dressed skaters.

**Verdict: 0 promotions.** This pass adds 10 ledger rows and 77 looks; 74 of them belong to the absence family, which now has about 308 looks. Holm then needs p < 0.00016 (|z| ≳ 3.8).
- Absence and teammate-Out **vetoes are formally retired from every ticket path**. That covers NHL, NCAAB and NBA, and it covers R6 and R6′.
- S690-2, S752-1 and S841-1 stay as **log-only** shadow fields.
- Live leg rules are unchanged: Protected Picks on, *PROT on every YES player prop at 96c+, no player NO ceiling traps, switch players rather than drop to a tighter rung, no NCAAB on live tickets, and exactly 16 legs on Dabble.

---

## 1. What pass 3 adds

| Question | CLA-791 (tracker, pass 3 of the walk-forward) | CLA-841 (this pass) |
|---|---|---|
| Population | Tracker legs, clean mid | **Placed** ticket-legs (10,953) and **tickets** (277) |
| Unit of failure | Leg Brier and log loss | Leg **and ticket**: rescued, winners touched, placebo, swap |
| NHL | TOI-weighted absences on points NO | Same features on placed points/goals/assists NO, **tail-total NO, spread NO**, plus a price-free **team-margin** mechanism test |
| NCAAB | S752-1 walk-forward on tracker totals | S752-1 as a ticket veto on placed overs, plus its mirror |
| NBA | Not retested | S690-2 and R6 as ticket rules; NO-ceiling mirror with teammate news; same-player stacks × teammate Out |
| Failure attribution | — | Miss share vs leg share, calibration by bucket, near-miss autopsy, benchmark against the G2 + R96 and NO-ceiling rules |

## 2. Data and definitions

**Panel** (`CLA-841_scripts/p841.jsonl`). It holds 10,953 placed ticket-legs from `j773` with outcome `y`, ask `a`, placer mid `mid` (falling back to `a`) and stake. Three objects are joined on `ticket|tk`:
- `nhl{}`: 2,018 legs, from CLA-791 `nhl_abs791`. These are oracle absences read from the box.
- `ncaab{}`: 1,162 legs, from CLA-752 `ncaab_legs752`, game level, oracle.
- `nba{}`: 5,725 legs, from CLA-708 `j708n`. These are **stamped**: ESPN Out/Doubtful events with event time ≤ placement time.

| Flag | Exact definition (leg level) | Source rule |
|---|---|---|
| `NHL_OWN` | NHL `PROP_CEILING_NO`, ≥ 1 top-6 F / top-4 D regular (by prior mean TOI, in ≥ 3 of the last 5) absent from the player's team | CLA-791 §4 (WF offsets said "veto") |
| `NHL_OPP` | Same, absent from the opponent | CLA-791 §4.3 |
| `NHL_TT_ABS` / `_NOABS` | NHL `TAIL_TOTAL_NO` with game top absences ≥ 1 / = 0 | CLA-791 §5 |
| `NHL_SPR_OWN` / `_OWN0` | NHL `ALT_SPREAD_NO` where the named team has ≥ 1 / 0 top absent | new |
| `S752_YES` / `S752_NO` | NCAAB `TOTAL_FLOOR_YES` / `TAIL_TOTAL_NO` in a game where a regular with 30+ prior mpg did not play | S752-1 (CLA-752/791) |
| `S752_YES0` / `S752_NO0` | Same classes with no such absence (mirror) | mirror |
| `S690` | NBA YES prop, ask ≥ 0.85, newest teammate Out/Doubtful news 180–360 min old at placement | S690-2 (CLA-690/720), proxy without the 20-min filter |
| `NBA_NO_TMN` | NBA `PROP_CEILING_NO` with ≥ 1 teammate Out/Doubtful event in the prior 24 h | mirror of the usage story |
| `FAMILY` | Any of `NHL_OWN`, `NHL_OPP`, `NHL_TT_ABS`, `S752_YES`, `S690`, `NBA_NO_TMN` | union |
| `R6` | NBA ticket holding ≥ 2 YES props from the same team while that team has teammate news: keep the highest-ask player, drop the rest | CLA-720 R6 |
| `R6p` | NHL ticket holding props on ≥ 2 players from the same team: keep the highest-ask player | CLA-752 R6′ |

**Excluded:** the NJ–OTT Dec 3 game (empty box, §8), i.e. any leg with `own == 10` or `opp == 10`.

**Ticket counterfactual.** For each ticket, let n be its legs, M its misses, k its flagged legs and mx its flagged misses.
- **Rescued:** M > 0 and mx = M, so dropping the flagged legs leaves only hits.
- **Winners touched:** M = 0 and k > 0. Such a ticket still wins, at a lower multiplier.
- **Placebo:** Σ over lost tickets of Π_{i<M} (k − i)/(n − i), the chance that a random drop of k legs removes every miss.
- **Swap (the standing "switch player" rule):** each flagged leg is replaced by an unflagged leg at the same price that hits at its price q (mid, falling back to ask). E[ticket win] = Π_{flagged} q if every miss was flagged, else 0.
- **z vs placebo:** (rescued − placebo)/√placebo. This is a Poisson upper bound on the variance, and slate clustering widens it further.

## 3. Leg cells on placed contracts [M]

Unique contracts (`d|tk|sd`), residual = hit − ask, with SE clustered by game.

| Flag | Contracts | Ticket-legs | Games | Misses | Hit | Ask | Residual pp (SE) | t | Brier |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| NHL_OWN | 152 | 378 | 25 | 19 | 87.5 | 83.7 | +3.8 (3.1) | 1.23 | 0.1109 |
| NHL_OWN0 | 490 | 1,202 | 52 | 70 | 85.7 | 86.8 | −1.1 (2.2) | −0.48 | 0.1129 |
| NHL_OPP | 161 | 402 | 26 | 26 | 83.9 | 86.2 | −2.4 (3.5) | −0.68 | 0.1269 |
| NHL_TT_ABS | 24 | 48 | 16 | 2 | 91.7 | 85.2 | +6.5 (5.0) | 1.31 | 0.0607 |
| NHL_TT_NOABS | 19 | 38 | 13 | 2 | 89.5 | 86.4 | +3.1 (6.2) | 0.49 | 0.0915 |
| NHL_SPR_OWN | 9 | 18 | 9 | 0 | 100 | 80.4 | all hit | n only | 0.0506 |
| NHL_SPR_OWN0 | 34 | 70 | 25 | 10 | 70.6 | 83.6 | −13.0 (7.8) | −1.67 | 0.2097 |
| S752_YES (veto target) | 23 | 43 | 13 | 2 | 91.3 | 83.4 | **+7.9 (5.7)** | 1.37 | 0.0680 |
| S752_YES0 | 156 | 292 | 84 | 37 | 76.3 | 83.0 | −6.7 (5.3) | −1.26 | 0.1890 |
| S752_NO | 17 | 23 | 10 | 1 | 94.1 | 88.1 | +6.1 (4.8) | 1.27 | 0.0368 |
| S752_NO0 | 75 | 225 | 53 | 14 | 81.3 | 87.9 | −6.5 (5.6) | −1.18 | 0.1370 |
| S752_SPR | 30 | 52 | 20 | 4 | 86.7 | 85.6 | +1.0 (7.3) | 0.14 | 0.1064 |
| S690 | 64 | 121 | 18 | 7 | 89.1 | 90.0 | −1.0 (4.4) | −0.22 | 0.0972 |
| NBA_NO_TMN | 705 | 1,262 | 56 | 62 | 91.2 | 89.2 | +2.0 (1.3) | 1.52 | 0.0806 |
| NBA_NO_TMN0 | 866 | 1,457 | 74 | 99 | 88.6 | 89.0 | −0.4 (1.3) | −0.33 | 0.0970 |

**Maya's read.**
- **Every veto target runs the wrong way.** NHL_OWN is +3.8, S752_YES is +7.9 and NBA_NO_TMN is +2.0. On placed legs, the absence-flagged side beats the unflagged side in NHL own, NCAAB both sides and NBA NO.
- **S752-1 is contradicted on both sides.** S752-1 says big-absence games go under. But placed overs in those games hit 91.3%, and the overs that failed were in **normal** games (76.3%). The NCAAB problem is the class (overs under the ask), and that is already handled by the NCAAB bar.
- **NHL_SPR_OWN0 at −13.0** is a weak spread class (all NHL spread NO legs hit 75.8% placed), not an absence effect. §5 shows that absences do not move margins.

## 4. Ticket two-sided counterfactual [M]

The baseline is 277 tickets with median 35 legs: 4 all-hit, 16 lost by one leg, 22 by two. Lost tickets have a median of 6 misses (IQR 4–8). The sum of Π ask across tickets is 10.03 expected wins, against 4 actual.

| Rule (drop flagged legs) | Tickets touched | Flagged legs | Misses caught | Winners thrown away | **Rescued** | **Placebo** | z | Winners touched | E[wins] after swap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NHL_OWN (CLA-791 veto) | 88 | 389 | 44 | 345 | **0** | 0.87 | −0.9 | 0 | 4.00 |
| NHL_OPP | 92 | 413 | 75 | 338 | 2 | 0.78 | +1.4 | 1 | 5.05 |
| NHL_TT_ABS (booster veto) | 32 | 59 | 5 | 54 | 0 | 0.00 | — | 0 | 4.00 |
| NHL_SPR_OWN0 | 46 | 76 | 23 | 53 | 0 | 0.04 | — | 0 | 4.00 |
| S752_YES (S752-1 veto) | 23 | 44 | 2 | 42 | **0** | 0.01 | — | 0 | 4.00 |
| S752_YES0 (mirror) | 54 | 297 | 73 | 224 | 4 | 0.67 | +4.1 † | 0 | 5.17 |
| S752_NO0 (mirror) | 39 | 242 | 52 | 190 | 0 | 0.10 | — | 1 | 3.83 |
| S690 | 42 | 138 | 20 | 118 | **0** | 0.01 | — | 0 | 4.00 |
| NBA_NO_TMN | 157 | 1,296 | 152 | 1,144 | 6 | 6.33 | −0.1 | 1 | 4.54 |
| **FAMILY (union)** | **220** | **2,267** | **294** | **1,973** | **8** | **10.14** | **−0.7** | 1 | 4.84 |
| R6 (NBA team-Out cap) | 109 | 396 | 84 | 312 | 0 | 0.16 | — | 0 | 4.00 |
| R6′ (NHL same-team cap) | 98 | 972 | 132 | 840 | 3 | 1.62 | +1.1 | 1 | 4.94 |
| *Benchmark:* G2 + R96 (STD YES prop or *PROT < 96c) | 205 | 3,625 | 684 | 2,941 | **47** | **26.33** | +4.0 ‡ | — | **10.20** |
| *Benchmark:* every player NO ceiling | 218 | 4,922 | 612 | 4,310 | 47 | 40.72 | +1.0 | — | 3.01 |

† All 4 rescues are NCAAB over-floor tickets from Dec 3–4 (AJa, ACa, AEa, QDa). On those days several NCAAB games went under together. That is a slate-level total shift in games **without** a big absence, it is post-hoc, and NCAAB is already barred live.
‡ Slate-clustered: CLA-738 showed the R96 excess comes from Dec 25–26 [R CLA-738 §1].

**Rescued tickets by rule.**
- NBA_NO_TMN: D16_MIX85_500, D16_NOSTLBLK, D16_NBA90_LATE, R1 (all Dec 16), D23_LOCK_A and FW2.
- NHL_OPP: R2 (Dec 16) and K10b (Dec 11). Each was a one-miss ticket.

**Dollar view.** Posted gross is stake ÷ Π ask. It is an upper bound, because fills pay less [R CLA-798]. Real fill payouts could be matched cleanly for only 1 ticket.
- The 4 winners posted **$302.79** on $661.14 staked.
- Dropping the FAMILY legs would have posted $382.39 (+$79.60) and dropping the NBA_NO_TMN legs $379.73. A random drop of the same size rescues as many tickets (10.14 and 6.33), so **none of that gain is attributable to the rule**.
- G2 + R96 is the only rule whose rescues exceed the placebo by a margin. That fix is in the ask-based class rules, not in absences.

## 5. NHL mechanism without prices [M]

Source: 878 NHL team-games from `nhl_abs791`, Oct 16–Dec 26, ≥ 3 prior games, empty boxes excluded. Margin = goals for − goals against; net = own top absent − opponent top absent.

| Set | Team-games | Margin (SE) | Win % | Win by 2+ % | Goals for |
|---|---:|---|---:|---:|---:|
| All | 878 | 0.00 (0.09) | 50.0 | 28.6 | 3.19 |
| Own ≥ 1 top absent | 275 | +0.05 (0.16) | 50.2 | 29.8 | 3.23 |
| Own 0 top absent | 603 | −0.02 (0.11) | 49.9 | 28.0 | 3.17 |
| Net ≤ −2 (opponent missing more) | 25 | +0.16 (0.61) | 60.0 | 24.0 | 3.12 |
| Net −1 | 180 | −0.12 (0.19) | 47.8 | 27.8 | 3.17 |
| Net 0 | 468 | 0.00 (0.12) | 50.0 | 29.5 | 3.18 |
| Net +1 | 180 | +0.12 (0.19) | 52.2 | 27.8 | 3.29 |
| Net ≥ +2 (own missing more) | 25 | −0.16 (0.61) | 40.0 | 28.0 | 2.96 |
| Oct–Nov, own ≥ 1 / 0 | 169 / 359 | +0.14 / −0.07 | 51.5 / 49.3 | 33.7 / 26.5 | — |
| Dec 1–26, own ≥ 1 / 0 | 106 / 244 | −0.09 / +0.04 | 48.1 / 50.8 | 23.6 / 30.3 | — |

**Read.** Missing a top regular changes nothing measurable about the team's own result, and the sign flips between halves. Nothing here would make a price wrong. This is consistent with CLA-791's tail-total null and with the placed spread cells in §3. **The NHL absence family is closed for props, spreads and tail totals.** Lineup news still matters for **goalies** (standing order: wait for goalie and injury reports around 2:30 PM PT), but skater absences carry no information.

## 6. Walk-forward tilts on placed contracts [M]

Rolling origin over placed dates, with 3 warm-up dates. Offset = clamp(r·G/(G + 30), ±5c), estimated on earlier dates only. p = mid, falling back to ask. A positive dB t means the tilt helped.

| Flag | n | Games | Hit | p | p′ | Offsets (c) | Brier p → p′ | dB t | Log loss p → p′ |
|---|---:|---:|---:|---:|---:|---|---|---:|---|
| NHL_OWN | 81 | 14 | 88.9 | 86.1 | 87.8 | +1.1 to +2.0 | 0.10372 → 0.10338 | 0.27 | 0.3624 → 0.3639 |
| NHL_OPP | 98 | 15 | 86.7 | 87.5 | 86.5 | −1.3 to −0.5 | 0.10470 → 0.10488 | −0.30 | 0.3515 → 0.3540 |
| S752 (direction: under) | 10 | 9 | 80.0 | 83.9 | 84.8 | +2.2 to +2.5 | 0.09829 → 0.09692 | 0.28 | 0.3154 → 0.3056 |
| S690 | 59 | 16 | 91.5 | 88.4 | 87.5 | −1.8 to −0.1 | 0.07712 → 0.07782 | −0.90 | 0.2883 → 0.2915 |
| NBA_NO_TMN | 657 | 54 | 91.2 | 88.1 | 90.8 | +1.3 to +3.2 | 0.08050 → 0.07973 | 1.00 | 0.2959 → 0.2939 |

**Read.**
- On placed legs, the NHL own-team offset **learned a positive sign** (+1 to +2c), the opposite of CLA-791's tracker offsets (−1 to −2.8c). The family's direction is not even stable across populations.
- No cell reaches |dB t| 1.5.

## 7. Calibration and attribution of failures [M]

Eligible contracts: NHL points/goals/assists NO and tail-total NO; NCAAB covered totals; NBA props with a j708n row. That is 3,815 unique contracts and 7,766 ticket-legs.

| | Contracts | Misses | Ticket-legs | Ticket-leg misses |
|---|---:|---:|---:|---:|
| All eligible | 3,815 | 499 | 7,766 | 1,105 |
| Flagged (FAMILY) | 1,119 (29.3%) | 115 (**23.0%**) | 2,205 (28.4%) | 276 (**25.0%**) |

Flagged legs are under-represented among misses (contract lift 0.79).

| Mid bucket | Flagged: n / games / hit / mid / Brier | Unflagged: n / games / hit / mid / Brier |
|---|---|---|
| < 85c | 334 / 71 / 83.5 / 75.5 / 0.156 | 897 / 171 / 78.6 / 77.3 / 0.172 |
| 85–90c | 376 / 80 / **90.7 / 87.5** / 0.085 | 889 / 161 / **86.2 / 87.5** / 0.119 |
| 90–95c | 362 / 69 / 93.4 / 91.9 / 0.062 | 784 / 153 / 91.3 / 91.8 / 0.079 |
| 95c+ | 47 / 15 / 97.9 / 96.4 / 0.021 | 126 / 29 / 99.2 / 96.5 / 0.009 |

**S841-1 (inverse; shadow only).** Flagged minus unflagged residual vs mid at 85c+, game-clustered:

| Cut | Flagged / unflagged n | Flagged resid | Unflagged resid | Diff pp (SE) | z |
|---|---|---:|---:|---|---:|
| All | 799 / 1,815 | +2.2 | −0.6 | +2.9 (1.4) | 1.99 |
| vs ask | 799 / 1,815 | +1.2 | −1.9 | +3.0 (1.4) | 2.10 |
| Dec 3–14 | 188 / 584 | +0.3 | −0.7 | +1.0 (2.8) | 0.35 |
| Dec 15–26 | 611 / 1,231 | +2.8 | −0.6 | +3.4 (1.7) | 2.07 |
| NBA | 608 / 1,488 | +2.1 | −0.3 | +2.4 (1.6) | 1.55 |
| NHL | 175 / 210 | +1.8 | +1.4 | +0.4 (3.8) | 0.11 |
| NCAAB | 16 / 117 | +10.6 | −8.3 | +18.9 (4.9) | 3.88 (16 contracts, barred) |

Walk-forward tilt toward the flagged legs, 85c+ (730 legs, 74 games): Brier 0.06978 → 0.06952, **dB t 1.44**, log loss 0.2670 → 0.2655. By bucket: 85–90 1.61, 90–95 0.54, 95+ 0.15; none is harmful. **Dec 3–14 −0.88; Dec 15–26 +2.28.** It fails the same-sign-halves gate.

**Maya's read on S841-1.**
- It is an inverse found after looking at 70+ cells, and it is carried by NBA in the second half.
- A plausible mechanism is that the price over-reacts when news is visible. But the NHL and NCAAB parts rest on oracle absences, which were not visible at placement.
- It **may not be used to boost** (standing rule: no boosting from news). Its only actionable content is negative: **an absence must never be a reason to drop a leg.**

## 8. Failure modes found [M]

| # | Failure mode | Evidence | Fix |
|---|---|---|---|
| FM1 | **Oracle box defect:** NJ–OTT Dec 3 has an empty skater list, so all 10 top regulars on both teams read as absent and 14 placed points-NO contracts look self-absent (2 of the 16 ticket-legs missed) | `nhl841.jsonl`: `own == opp == 10`, `gtop == 20` | Guard: a team-game counts only if ≥ 18 skaters are listed, else `nhl_abs_source = "box_incomplete"` and the absence fields are null |
| FM2 | **Population flip:** tracker legs said "absence → NO legs miss"; placed legs say the opposite | §3 vs CLA-791 §4.3; WF offset sign flips (§6) | Any absence rule must replicate on **placed** legs before shadow promotion (already required for S690-2 by CLA-720; now family-wide) |
| FM3 | **Near-miss tickets lose on known classes** | 60 near-miss misses: 37 player NO ceilings, 9 *PROT < 96c, 5 unprotected YES; 27% absence-flagged vs a 28% base | Keep G2 + R96 (47 vs 26.3 rescues); keep "no player NO ceiling traps" as a structural rule, not as a hit-rate claim (47 vs 40.7, swap 3.01) |
| FM4 | **Anecdote trap: same-player NO stack with a teammate out** (Dec 16 LAL–MIN: Reaves PTS 35, REB 8 and 3PT 5 NO ceilings all missed on 2 tickets) | Across all units, NBA stacks with a teammate out had all-hit 81.0% vs 69.9% under independence (210 units, 50 games). Without a teammate out: 74.4% vs 72.6%. NHL: 82.4% vs 67.8% | No new cap. Same-player stacks are positively correlated, which *raises* P(all hit) [R CLA-752 §5]. They concentrate variance, which W1 (DIVERSIFY) already covers [R CLA-738] |
| FM5 | **Slate-level total shift masquerading as a rule** (S752_YES0 rescues 4 tickets, all on Dec 3–4 NCAAB overs) | §4 † | Score ticket rules by slate, not by ticket; NCAAB stays barred |
| FM6 | **Missing fill payouts:** only 1 of 277 tickets has a clean single fill with stake in `real_kalshi_combos.jsonl`; 48 matched tickets have a null stake | `combos841.jsonl` | Post-mortem job must write `payout_if_won` from the placer summary at placement |

## 9. Impact on winning parlay legs and tickets

| Format / leg type | Effect of absence rules (placed, Dec 3–26) | Dollar view |
|---|---|---|
| Kalshi *PROT YES star floors (NBA/NFL) | S690-2: 0 rescues; R6: 0 rescues, 312 winners dropped | $0. Rules unchanged (*PROT at 96c+, Protected Picks on) |
| Right-tail breakouts (NBA NO ceilings with teammate out) | Flagged ceilings hit 91.2% vs 89.2 ask. The usage-breakout story does not show up in the price residual; one game (LAL–MIN Dec 16) produced 4 of the misses | $0; no veto. "No player NO ceiling traps" stays as a structural rule |
| Independent extreme tail-total boosters (NHL NO Over 9.5 etc.) | NHL_TT_ABS 22 of 24 vs 85.2 ask; no rescue; team margin is unaffected by absences | $0; booster filters stay goalies, xG and referees |
| NCAAB totals / spreads | S752-1 veto would drop 42 winners for 2 misses | Barred live; $0 |
| Dabble 16 | Not re-run. Flagged legs almost never reach a top-16 slip (lowest mid 95.5–97.5c), and the CLA-720 veto replay changed 0 hits [R CLA-720 §6]. Calibration at 95c+ is fine with or without a flag (§7) | $0; still exactly 16 legs |
| Combo multiplier efficiency | Dropping flagged legs shrinks posted multipliers on 220 tickets for no rescue gain over placebo | Negative if adopted |
| Pre-bet / post-mortem audit | FM1 guard and FM6 payout field are the actionable outputs | Logging only |

## 10. Concrete output: rules, schema, job

### 10.1 Rule S841-0 (shadow lint, proposed) [P]

`ABSENCE_VETO_FORBIDDEN`: no gate, live or shadow, may drop, haircut or re-rank a leg **solely** because of a teammate Out, an opponent Out or a top-regular absence. That applies in every sport and to R6/R6′. Goalie confirmation in the NHL is exempt, because it is a separate standing order. The lint fires when a candidate pool diff shows a leg removed with reason code in `{TEAMMATE_OUT, OPP_OUT, TOP_ABS, R6, R6P, S690, S752}`.

### 10.2 Shadow-output schema `cla841.abs_pm.v1` [P]

Appended per graded ticket-leg to `research/leg_rules_shadow/<slate_date>.jsonl`. It extends CLA-791 §8. Every row has `prod_decision` = `UNCHANGED`.

| Field | Type | Definition |
|---|---|---|
| `abs_flags` | array | Subset of `NHL_OWN, NHL_OPP, NHL_TT_ABS, NHL_SPR_OWN, S752_YES, S752_NO, S690, NBA_NO_TMN, FAMILY` (§2 definitions) |
| `abs_source` | enum | `stamped_lineup` (stamp ≤ quote), `oracle_box`, `box_incomplete` (FM1) |
| `abs_usable_pregame` | bool | True only if `abs_source == stamped_lineup` |
| `nhl_box_empty` | bool | The team-game lists < 18 skaters |
| `ticket_M`, `ticket_k_family` | int | Misses on the ticket; FAMILY-flagged legs on the ticket |
| `ticket_rescue_family` | bool | M > 0 and every miss is FAMILY-flagged |
| `ticket_placebo_family` | number | Π_{i<M} (k − i)/(n − i) |
| `ticket_swap_p` | number | Π_{flagged} q if every miss is flagged, else 0 |
| `payout_if_won` | number | Dollars, from the placer summary at placement (FM6) |
| `s841_1_side` | enum | `flagged`, `unflagged`. Log only, never a boost |
| `cla841_action` | enum | Always `LOG_ONLY` |

### 10.3 Daily post-mortem job (zero Grok) [P]

```
for slate in graded_slates(after="2026-12-26"):          # forward only
    legs = join(placed_legs(slate), nba_news_stamped, nhl_box(guard>=18), ncaab_box)
    for t in tickets(legs):
        n, M = len(t), misses(t); k = count(FAMILY in flags(l) for l in t)
        acc.rescued  += (M > 0 and all(FAMILY in flags(l) for l in misses_of(t)))
        acc.placebo  += placebo_rescue(n, k, M)
        acc.var      += p*(1-p)
    acc.slates += 1
    wf_row(slate, walk_forward(placed_contracts, "FAMILY"))    # Brier + log loss
alert if acc.slates >= 30 and (acc.rescued - acc.placebo)/sqrt(acc.var) >= 3   # veto direction
log   if S841-1 cumulative dB t >= 3 and log loss improves                   # inverse, still log only
```

The prototype is `CLA-841_scripts/pm841.py` (`flags`, `ticket_counterfactual`, `walk_forward`, `score`, `shadow_row`, 7 self-test asserts; not executed).

## 11. Promotion criteria (tightened from CLA-791 §10)

An absence or teammate-Out feature may leave log-only status only if **all** of these hold:
1. **A stamped pregame source.** NHL/NCAAB oracle boxes never qualify, and boxes must pass the FM1 guard.
2. **Placed-leg replication.** On ≥ 60 forward flagged games after Dec 26, measured on **placed** legs: paired Brier t ≥ 3.0, log loss improves, no mid bucket with dB t ≤ −1, and both halves of the window have the same sign.
3. **A ticket test that beats the placebo.** Over ≥ 30 forward slates, (rescued − placebo)/√Var ≥ 3, scored **by slate** (FM5). It must also not lower E[wins] under the swap counterfactual.
4. **Holm** across the family (about 308 looks now; |z| ≳ 3.8), one untouched holdout, and Blaine's sign-off. NCAAB features also need Blaine to lift the NCAAB live bar.
5. **For S841-1 specifically:** even if 1–4 pass, it cannot boost (standing order). It can only harden S841-0.

## 12. Limits

- **Oracle absences** for NHL and NCAAB. Nulls bound what a perfect lineup feed could do; they do not prove a stamped feed is useless. But §5 shows the NHL effect is absent even in outcomes.
- **Placed legs are a selected population.** The builder picked these legs on price and class, so flagged and unflagged cells are not randomized. That is exactly why placed-leg evidence is the decision-relevant one.
- **Ticket tests are slate-clustered.** The √placebo z is an upper bound on precision.
- **The S690 proxy** uses the age of the newest teammate news, without CLA-690's 20-minute filter on the absent teammate. CLA-720 found the exact definition null on placed legs too (+4.8 pp, 24 legs).
- **The NCAAB join is game level.** Spread and moneyline cells cannot tell which team the absence is on.
- **The dollar view uses the posted multiplier** (stake ÷ Π ask), because fill payouts are missing (FM6).
- **Statistics come from jq only.** The prototype was not executed.
- **Check values.**
  - 277 tickets, 16 sole-miss and 22 two-miss reproduce CLA-738 §1.
  - NBA j708n coverage is 5,725 legs, matching the CLA-708 README.
  - CLA-791's NHL TOI table loads 986 team-games, of which 878 qualify here after the ≥ 3-prior and empty-box filters.

## 13. Files

All under `research/claude_architect/reports/`:

| Path | What |
|---|---|
| `cla-841_failure_mode_and_post_mortem_review_follow_through_on_report.md` | This report |
| `CLA-841_scripts/README.md` | Inputs, program shapes, traps |
| `CLA-841_scripts/p841.jsonl` | 10,953 placed ticket-legs with `nhl{}`, `ncaab{}`, `nba{}` absence objects |
| `CLA-841_scripts/nhl841.jsonl` | 2,018 placed NHL legs × TOI-weighted absences |
| `CLA-841_scripts/ncaab841.jsonl` | 1,162 placed NCAAB legs × S752-1 absences |
| `CLA-841_scripts/combos841.jsonl` | KXMVE fill rows used for the payout check |
| `CLA-841_scripts/multiple_testing_ledger.jsonl` | 10 rows, 77 looks, 0 promoted |
| `CLA-841_scripts/pm841.py` | Prototype (not executed) |
