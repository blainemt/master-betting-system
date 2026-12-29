# CLA-410 — Failure-mode and post-mortem review: opponent blitz rate and QB response (catalog item NFL-05)

Claude Architect, worker 5. Written December 27, 2026, 9:28–10:05 PM PT. Research, spec and prototype only.

**Hard override in force:** no live bets, no RFQs, no live model or production code changes. I touched no production file, database (`master.db`, `pm.db`, `snapshots.db` or any SQLite file), order, RFQ, daemon or git state. I opened no result for a game dated December 27, 2026 or later. Every ticket used has all its legs dated December 26 or earlier, checked from the date token in each leg's ticker, not from `slate_date`.

This is the fourth brief on this stat:

- **CLA-131:** walk-forward with a box-score stand-in for blitz rate.
- **CLA-221:** shadow prototype.
- **CLA-316:** leg rules built on real 2023–2025 charting.
- **CLA-410 (this brief):** the first to start from the money side, the **settled tickets we actually placed**, and ask whether blitz or QB-response failures cost us tickets.

Evidence labels:

- **[M]** measured in this run.
- **[C]** cited from an earlier report.
- **[P]** proposed, not tested.

Python was refused in this runner, so every number comes from single-line `jq` programs. They are saved in `CLA-410_scripts/README.md`.

---

## 1. Executive summary

1. **Verdict: no blitz or QB-response failure cost us a ticket, and no blitz rule would have saved one.**
   - **Data:** 202 settled Kalshi tickets with NFL legs (Sept 27 – Dec 26), carrying 2,422 NFL ticket-legs and $727.91 of stake. 199 lost.
   - **Rescues:** across every blitz-family veto I tested, the number of lost tickets that would have won is **0** [M].
   - **Why:** a typical losing ticket had 6 or more misses. 119 of 202 tickets missed 6+ legs, and only 7 missed exactly one leg. None of those 7 single misses carried a blitz flag.
2. **The placed-leg data does show a scary-looking blitz cell, but it is a QB-bust cluster in disguise.**
   - YES passing props (QB and receivers, priced, bought pre-game) against box-twin "blitz-heavy" defences hit **62.7% against an 81.9% ask**: 67 legs, 17 games, −19.2 ± 9.1 points. Other passing props ran −2.0 ± 5.1.
   - A cluster permutation test gives one-sided p = 0.045.
   - Twenty of the 25 placed legs that sat behind a **busted quarterback** were in that cell. A bust here means passing yards under 60% of his last-8 average: Mahomes 109 yds on Dec 21, Williams 120 on Dec 25, plus two week-12 games.
   - Remove the bust games and blitz-heavy legs run −4.4 ± 8.0 against +1.3 ± 5.2 for the rest (z ≈ −0.6).
3. **Blitzing does not predict QB busts.**
   - **2023–2025, real charting (1,274 QB starts):** the bust rate is 8.5% against blitz-light, 9.9% against blitz-heavy and 7.3% against top-tenth blitz defences.
   - **2026, box twin (410 starts):** 11.9% against blitz-light and 12.7% against blitz-heavy.
   - **QB response:** quarterbacks with a "bad" blitz split facing a blitz-heavy defence bust 11.0% of the time (100 starts) against 9.5% for "good" splits. That is noise.
   - The failure is real, but it is the same-QB cluster failing together. The blitz label does not let you see it coming.
4. **Two-sided counterfactual on the full eligible universe (2023–2025 floors rated 90%+, real charting)** [M]:
   - A blitz-heavy veto would have passed **776 winners to avoid 59 misses**: −1.1 misses net against equal-probability replacements.
   - The catalog's "blitz-heavy + bad response" veto passes 256 winners for 14 misses: −6.0 net, so it is harmful.
   - Only CLA-316's running-back lead (S1) is positive: +5.6 net misses saved on 53 legs.
5. **Walk-forward on placed legs.** Train on October–November (102 legs), test on December (84 legs, 7 games):
   - A blitz-bucket haircut ties a single pooled haircut: Brier 0.2025 vs 0.2025, ΔBrier +0.00004, t 0.01.
   - A PFF-blitz bucket is worse: ΔBrier +0.00094.
   - In training the blitz-heavy and blitz-light cells were almost equal (−4.9 and −4.2 points), so the December cluster could not have been learned in advance.
6. **What did cost tickets, measured as misses above the ask, priced ticket-legs:**

   | Cause | Misses above ask | Share of the +60.2 total |
   |---|---:|---:|
   | QB-bust passing clusters | +24.3 | 40% |
   | Player NO ceilings | +12.1 | 20% |
   | Blitz-heavy passing props outside bust games | +10.0 | 17% |
   | In-game buys | +8.4 | 14% |
   | Unknown-timing legs | +5.8 | 10% |
   | Rushing floors | +6.3 | 10% |

   The +10.0 blitz-heavy row is not significant once clustered by game (point 2).
7. **The concentration failures are the actionable part.**
   - **Dec 26:** one receiver floor (Washington's S. Diggs vs Minnesota, the league's most blitz-heavy defence on both measures) sat on **10 of 13 NFL tickets placed that day (77%)**. Those 13 tickets carried $79.12 of stake. He missed.
   - **Dec 21:** Kansas City's passing cluster sat on 18 tickets ($30.02) and killed 14.
   - **Dec 26 again:** Washington's passing cluster sat on 16 tickets ($93.99) and killed 15.
   - Even here no ticket was rescuable: the killed tickets had a median of 8–9 other misses.
8. **Proposed fixes** (§8). All are shadow-only until Blaine approves.
   - R1: no blitz veto; blitz fields are logged at weight 0.
   - R2: in-game legs are excluded from pre-game tickets.
   - R3: one leg on at most 40% of a wave's tickets.
   - R4: one offence's passing cluster on at most half a wave.
   - R5: at most 3 YES passing legs behind one QB per ticket.
   - R6: S1 is a tie-break only.
   - Protected Picks stays on for every ticket and `*PROT` stays mandatory on every YES player prop. Dabble stays at exactly 16 legs; the Dabble builder takes no NFL legs today (`build_dabble16_v2.py:65`).
9. **Promotion.** Nothing here clears the bar of a forward t ≥ 3.0.
   - To confirm even the −4.4-point residual at t = 3 would take about 440 flagged team-game clusters, more than one NFL season holds.
   - Blitz stays a logged field. The concentration caps (R3, R4) are risk controls that rest on exposure arithmetic, not on a t-statistic, so they need Blaine's decision rather than a test.

---

## 2. Data, panels and timing guards

### 2.1 Sources [M]

| Source | Use |
|---|---|
| `CLA-295_scripts/full_audit_graded.jsonl` | 568 graded Kalshi tickets with per-leg ticker, side, class, ask, mid and outcome. 202 carry NFL legs. |
| `data/real_kalshi_combos.jsonl` (read-only, jq) | Placement time and stake per combo ticker. 196 of 202 tickets matched a time; all 202 matched a stake. |
| `CLA-221_scripts/sched221.jsonl` | 2026 schedule: kickoff, closing spread and total, listed QBs. |
| `CLA-131_scripts/bzf.jsonl` (weeks 1–15) + `CLA-221_scripts/feat221_w16.jsonl` (week 16) | As-of box-twin blitz rank (`bz16r`, the opponent defence's DB-QB-hit rate over 16 games, ranked within the week), pressure rank (`prr`), QB blitz response (`r_ypd`). Strictly prior games. |
| `data/_guardian_paid_feeds/pff/2026-12-26/pass_rush_summary.csv` | PFF non-lineman pass rushes per defensive pass play by team, a second blitz proxy. **Snapshot captured 2026-12-26 09:25 PT**, so it is look-ahead for every game before Dec 26 (descriptive only) and valid pre-game for Dec 26 games. |
| `CLA-221_scripts/qb_pg.jsonl` | QB game lines 2020 to week 16 of 2026, for the as-of last-8 passing average and the bust label. |
| `CLA-316_scripts/legs_scored.csv`, `tg_features.csv` | 2023–2025 model-rated floors and ceilings with **real** charted rush counts (five-plus rushers), pressure and QB response; used for the universe counterfactual and the bust mechanism test. |
| `research/dabble_tracking/picks_log.jsonl` | 406 Dabble legs. 0 are NFL (286 NHL, 120 NBA). |

### 2.2 Measure quality [M] [C]

| Check | Value |
|---|---|
| Box twin vs real five-plus-rusher rate (2023–2025) [C: CLA-316] | r = 0.29 |
| Box twin (as-of, Dec legs) vs PFF non-DL rush rank, 32 defences [M] | r = 0.54 |
| PFF non-DL pass rushes per defensive pass play, range [M] | 0.27 (CIN) to 1.00 (MIN); league mean 4.47 rushers per pass play |
| Real blitz rate split-half persistence [C: CLA-316] | 0.62 |
| QB blitz split, season to season [C: CLA-316] | r = −0.23 (noise) |

So 2026 can only be scored on a weak twin. The real-charting evidence is 2023–2025 against a model baseline, because no Kalshi NFL prices exist for those seasons.

### 2.3 The placed panel [M]

| Item | Count |
|---|---:|
| Graded tickets with NFL legs | 202 (199 lost, 2 won, 1 scalar settlement) |
| Stake on those tickets | $727.91 |
| Mean legs per ticket (all sports) | 33.8 |
| NFL ticket-legs | 2,422 |
| … pre-game / in-game / unknown time | 2,130 / 246 / 46 |
| Unique pre-game priced NFL legs | 776 in 77 games |
| … hit vs ask | 79.3% vs 81.6% (−2.3 ± 1.6, game-clustered), Brier 0.153 |
| NFL share of all misses on these tickets | 49.6% |
| Tickets whose every miss was an NFL leg | 71 |

Misses per ticket:

| Misses | 0 | 1 | 2 | 3 | 4 | 5 | 6+ |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tickets | 3 | 7 | 11 | 18 | 20 | 24 | 119 |

Ticket length:

| Legs | Tickets | Won | Mean misses |
|---|---:|---:|---:|
| ≤ 6 | 7 | 0 | 2.0 |
| 7–12 | 27 | 0 | 4.9 |
| 13–24 | 51 | 3 | 5.1 |
| 25–40 | 58 | 0 | 7.1 |
| 41+ (mean 63) | 59 | 0 | 8.0 |

### 2.4 Timing guards

- A leg is **pre-game** if its ticket's placement time precedes that game's kickoff. Kickoff comes from the schedule in Eastern time, with daylight time before Nov 1.
- Four placement-time formats are parsed: offset ISO, fractional ISO, `Z` and `… PT`.
- Timing is per ticket, so one leg can be pre-game on one ticket and in-game on another. That is why 32 of 195 overlapping legs differ from CLA-221's per-leg labels.
- Blitz and pressure ranks, QB response and the last-8 QB average use only games before the one scored.
- The PFF snapshot is the exception and is labelled look-ahead wherever used.
- The QB-bust label uses the game's **outcome**, so it is a post-mortem category. It is never a pre-bet feature.
- Calibration tables use **unique** legs (one row per ticker and side, ask averaged over copies), with standard errors clustered on game. Ticket-impact tables use ticket-legs.

---

## 3. Failure inventory: what actually killed the tickets

### 3.1 Misses above the ask, by cause (A1, priced ticket-legs, categories assigned in this order) [M]

| Category | Ticket-legs | Unique | Games | Misses | Priced | Priced misses | Expected (Σ 1−ask) | Excess | Tickets with a miss here |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 In-game buy | 246 | 193 | 23 | 76 | 165 | 38 | 29.6 | **+8.4** | 25 |
| 2 Unknown time | 46 | 34 | 17 | 15 | 19 | 8 | 2.2 | +5.8 | 5 |
| 3 YES passing prop, QB bust (post-mortem label) | 60 | 34 | 12 | 41 | 44 | 31 | 6.7 | **+24.3** | 25 |
| 4 YES passing prop vs blitz-heavy (no bust) | 201 | 91 | 26 | 57 | 134 | 33 | 23.0 | +10.0 | 32 |
| 5 Other YES passing props | 426 | 201 | 57 | 73 | 267 | 43 | 45.2 | −2.2 | 33 |
| 6 YES rushing props | 148 | 81 | 51 | 47 | 74 | 22 | 15.7 | +6.3 | 22 |
| 7 YES touchdown props | 157 | 99 | 69 | 80 | 52 | 25 | 22.1 | +2.9 | 18 |
| 8 Player NO ceilings | 732 | 531 | 53 | 118 | 649 | 108 | 95.9 | +12.1 | 43 |
| 9 Game lines | 395 | 254 | 133 | 133 | 97 | 17 | 24.4 | −7.4 | 40 |

Reading:

- The QB-bust row is 40% of all priced excess misses in 2.5% of NFL ticket-legs.
- The blitz-heavy row looks bad by ticket-leg count. §4.3 shows it is not significant once legs are clustered by game.
- In-game buys are a known failure (CLA-217, CLA-221, CLA-396). The Dec 26 "D26LATE" tickets were placed past a started-game BLOCK [C: CLA-396].

### 3.2 The legs that killed the most tickets (K1) [M]

| Leg | Date | Tickets it missed on | Stake on those tickets | Mean ask | Twin blitz bucket | PFF bucket |
|---|---|---:|---:|---:|---|---|
| WAS S. Diggs receptions `*PROT` | Dec 26 | 12 | $58.93 | 0.90 | hi | hi |
| IND T. Warren receiving yds | Nov 1 | 8 | $14.32 | 0.79 | lo | hi |
| JAC P. Washington receiving yds | Nov 1 | 8 | $14.32 | 0.85 | mid | lo |
| ARI J. Love rushing yds | Nov 1 | 8 | $14.32 | 0.77 | mid | lo |
| DEN J. Dobbins rushing yds | Nov 1 | 8 | $14.32 | 0.77 | hi | hi |
| NYJ O. Cooper receiving yds | Nov 1 | 7 | $12.82 | 0.83 | mid | mid |
| WAS S. Diggs receiving yds `*PROT` | Dec 26 | 7 | $38.05 | 0.89 | hi | hi |
| PHI team total 15+ | Nov 8 | 7 | $11.80 | 0.65 | mid | hi |
| BUF K. Coleman receiving yds | Nov 1 | 6 | $11.33 | 0.72 | hi | hi |
| CHI C. Williams passing yds `*PROT` | Dec 25 | 5 | $4.88 | 0.93 | hi | hi |

The top killers are spread across all three blitz buckets. What they share is **reuse**: the same leg copied onto most of a day's tickets.

### 3.3 Wave concentration (W1, YES passing clusters by team-game) [M]

| Team-game | QB yards ÷ last-8 | Tickets carrying it | Stake | Tickets with a miss from it |
|---|---:|---:|---:|---:|
| SEA, wk 16 vs LA | 0.79 | 19 | $49.99 | 3 |
| KC, wk 15 vs NE | **0.41** | 18 | $30.02 | **14** |
| WAS, wk 16 at MIN | n/a (box not on disk) | 16 | $93.99 | **15** |
| LA, wk 16 at SEA | 1.01 | 15 | $44.44 | 1 |
| MIN, wk 16 vs WAS | n/a | 13 | $79.04 | 6 |
| DEN, wk 16 vs BUF | 1.26 | 11 | $12.67 | 0 |
| BUF / IND / JAX, wk 8 | 1.12 / 0.72 / 0.87 | 8 each | $14.32 each | 8 each |

Largest single-leg share of a placement day's NFL tickets:

| Day | NFL tickets | Top leg | Share | Result |
|---|---:|---|---:|---|
| Nov 1 | 6 | MIN A. Jones | 83% | hit |
| Nov 5 | 7 | PHI team total 15+ | **100%** | miss |
| Nov 28 | 9 | JAC J. Cameron | 67% | hit |
| Dec 22 | 9 | SEA J. Smith-Njigba | 56% | hit |
| Dec 26 | 13 | WAS S. Diggs | **77%** | miss |

Would removing the killing cluster have saved a ticket? On none of the tickets killed by Diggs (17), KC week 15 (14), WAS week 16 (15), CHI week 16 (6) or MIN week 16 (4) was that cluster the only miss. Their median count of *other* misses was 8–10. The concentration cost is a correlated wave loss on top of tickets that were already long shots.

---

## 4. The topic: did blitz or QB response cause failures?

### 4.1 Placed props by opponent blitz bucket (L1, unique pre-game priced player props) [M]

| Bucket | Twin: legs / games | Hit vs ask (gap ± SE) | PFF: legs / games | Hit vs ask (gap ± SE) |
|---|---|---|---|---|
| Blitz-heavy | 292 / 37 | 79.8 vs 84.3 (−4.5 ± 2.9) | 212 / 35 | 76.4 vs 82.7 (−6.3 ± 3.6) |
| Middle | 174 / 31 | 81.0 vs 82.3 (−1.3 ± 3.6) | 252 / 34 | 82.5 vs 83.2 (−0.7 ± 2.1) |
| Blitz-light | 246 / 41 | 76.4 vs 80.1 (−3.7 ± 2.4) | 248 / 39 | 77.4 vs 81.2 (−3.8 ± 2.7) |

Neither measure is monotone. Blitz-light is as bad as blitz-heavy on the twin, and the PFF middle bucket is the best.

Cells with at least 15 unique legs (twin bucket: legs, hit, gap):

| Group | All | Heavy | Middle | Light |
|---|---|---|---|---|
| `*PROT` YES receiving | 46 legs, 69.6 vs 86.5 (−17.0 ± 8.7, 7 games) | 22, 54.5%, −32.4 (4 games) | 10, 80.0%, −5.8 | 14, 85.7%, −0.7 |
| Standard YES receiving | 87, 74.7 vs 78.7 (−4.0 ± 6.4) | 33, 63.6%, −13.8 ± 9.9 | 25, 88.0%, +7.3 | 29, 75.9%, −2.5 |
| Standard YES rushing | 18, 66.7 vs 76.5 | 7, 71.4% | 7, 57.1% | 4, 75.0% |
| YES touchdowns | 40, 52.5 vs 58.2 | 13, 61.5% | 11, 36.4% | 16, 56.3% |
| NO ceiling, receiving | 235, 87.2 vs 85.0 (+2.3 ± 1.9) | 102, +2.1 | 54, +3.0 | 79, +2.0 |
| NO ceiling, rushing | 69, 78.3 vs 86.1 (−7.8 ± 5.7) | 32, −9.0 | 18, +3.6 | 19, −16.7 |
| NO ceiling, touchdowns | 146, 77.4 vs 82.9 (−5.5 ± 2.5) | 53, +0.1 | 37, −7.1 | 56, −9.8 |
| NO ceiling, QB | 36, 91.7 vs 88.3 | 15, −1.7 | 6, +7.8 | 15, +6.6 |

The protected star floors (`*PROT` YES receiving) against blitz-heavy defences look worst: 22 legs at 54.5%. Those 22 legs come from 4 games, and §4.3 shows they are the bust games.

### 4.2 Candidate flags on placed legs (L2) [M]

Each flag is compared with the unflagged legs in the same eligible class.

| Flag (definition in §7) | Flagged: legs / games, hit vs ask, gap ± SE | Unflagged: legs / games, gap ± SE | Difference | Games holding most flagged legs |
|---|---|---|---:|---|
| HI_BLITZ (twin), YES QB/receiving props | 67 / 17, 62.7 vs 81.9, **−19.2 ± 9.1** | 94 / 32, −2.0 ± 5.1 | −17.2 | LA@SEA 11 legs (0 missed), NE@KC 10 (6), GB@CHI 10 (6) |
| HI_BLITZ_BAD_RESPONSE | 13 / 4, 53.8 vs 82.4, −28.6 ± 18.3 | 148 / 39, −7.5 ± 5.4 | −21.1 | NE@KC 10 of 13 |
| HI_PRESSURE (twin) | 51 / 17, 78.4 vs 82.9, −4.5 ± 8.6 | 110 / 34, −11.3 ± 6.2 | **+6.8** | |
| `*PROT` receiving vs HI_BLITZ | 22 / 4, 54.5 vs 87.0, −32.4 ± 5.9 | 24 / 5, −2.8 ± 12.0 | −29.6 | NE@KC 8, WAS@MIN 7, GB@CHI 5 |
| S1 (RB rushing, rank ≥ 0.90) | 4 / 4, 75.0 vs 81.6 | 21 / 16, −1.0 ± 10.9 | −5.6 | |
| S1T (RB rushing, heavy third) | 10 / 9, 80.0 vs 78.1, +1.9 ± 14.0 | 15 / 12, −4.3 ± 14.1 | +6.2 | |
| PFF_HI_BLITZ, YES QB/receiving/rushing (look-ahead) | 68 / 17, 69.1 vs 82.6, −13.5 ± 6.4 | 118 / 37, −5.1 ± 6.2 | −8.4 | WAS@MIN 21, GB@CHI 10 |
| PFF_HI_BLITZ, YES QB/receiving only | 58 / 15, 65.5 vs 83.1, −17.6 ± 6.4 | 103 / 34, −4.4 ± 7.3 | −13.2 | |
| LO_BLITZ NO ceiling | 169 / 23, 78.1 vs 81.7, −3.6 ± 2.6 | 317 / 35, −0.3 ± 2.3 | −3.3 | |

Cluster permutation (P1). Unit = one offence team-game of YES passing props (61 clusters). Statistic = flagged clusters' summed excess misses (misses − Σ(1−ask)). 4,000 seeded relabellings (Park-Miller, seed 12345).

| Flag | Flagged clusters | Observed excess | Permutation mean | One-sided p | Oct–Nov part | December part |
|---|---:|---:|---:|---:|---:|---:|
| HI_BLITZ | 21 of 61 | 12.9 | 5.2 | **0.045** | +3.8 | +9.1 |
| PFF_HI_BLITZ (look-ahead) | 17 | 10.2 | 4.2 | 0.086 | +4.1 | +6.1 |
| HI_BLITZ_BAD_RESPONSE | 5 | 3.7 | 1.3 | 0.16 | −0.9 | +4.6 |
| HI_PRESSURE | 18 | 2.3 | 4.5 | 0.67 | +3.6 | −1.3 |

HI_BLITZ is the strongest result this brief produced. About 25 inferential tests were run here (§10), so p = 0.045 is not a finding. It still needed explaining, which §4.3 does.

### 4.3 Decomposition: the blitz cell is the QB-bust cell [M]

Busted passing games, December and late November (team-game, QB passing yards vs his last-8 average):

| Team-game | QB | Attempts / yards | Ratio | Twin blitz rank of opponent | Placed pre-game passing legs |
|---|---|---|---:|---:|---|
| KC vs NE, Dec 21 | Mahomes | 27 / 109 | 0.41 | 0.81 | 8 legs, 6 missed |
| CHI vs GB, Dec 25 | C. Williams | 28 / 120 | 0.43 | 0.87 | 8 legs, 6 missed |
| Two week-12 games (GB at LA, KC at BUF) | | | < 0.6 | hi | rest of the 20 |

Unique pre-game priced YES passing props:

| Subset | Legs / games | Hit vs ask | Gap ± SE |
|---|---|---|---:|
| QB-bust team-games (ratio < 0.6) | 25 / 8 | **28.0 vs 83.3** | −55.3 ± 5.0 |
| … of which against a blitz-heavy defence | 20 legs in 4 games | | |
| No bust, blitz-heavy | 47 / 15 | 76.6 vs 80.9 | −4.4 ± 8.0 |
| No bust, other | 89 / 29 | 83.1 vs 81.9 | +1.3 ± 5.2 |

The difference outside bust games is −5.7 points with a combined SE of about 9.5 (z ≈ −0.6).

Same-team pair dependence among placed passing props (mean product of standardised residuals):

- All clusters: **+0.644** over 307 pairs.
- Excluding bust games: **+0.133** over 247 pairs.
- The 2023–2025 universe value is +0.098 ± 0.021 [C: CLA-316].

The placed sample's extreme dependence is entirely the bust games.

### 4.4 Mechanism: does blitzing cause busts? (Q2) [M]

QB passing yards ÷ the same QB's prior last-8 average (games with 15+ attempts, prior and current season). A bust is a ratio below 0.6.

| Sample | Opponent blitz bucket | Starts | Mean ratio | SD | Bust (< 0.6) | Below 0.75 |
|---|---|---:|---:|---:|---:|---:|
| 2023–2025, real five-plus-rush rank (no QB change) | Light | 434 | 1.004 | 0.322 | 8.5% | 23.0% |
| | Middle | 406 | 1.009 | 0.334 | 9.9% | 23.9% |
| | Heavy (0.667–0.90) | 284 | 1.011 | 0.304 | 9.9% | 20.8% |
| | Top tenth (≥ 0.90) | 150 | 1.046 | 0.326 | **7.3%** | 16.0% |
| 2026, box twin | Light | 143 | 1.019 | | 11.9% | 25.2% |
| | Middle | 125 | 1.105 | | 5.6% | 15.2% |
| | Heavy | 142 | 0.937 | | 12.7% | 27.5% |

QB response, starts against a blitz-heavy defence only (2023–2025 real):

| Response bucket (as-of split) | Starts | Mean ratio | Bust |
|---|---:|---:|---:|
| Bad (≤ −0.342 yds/dropback) | 100 | 1.006 | 11.0% |
| Middle | 120 | 1.048 | 6.7% |
| Good (≥ 0.127) | 210 | 1.015 | 9.5% |

On 1,274 charted starts, the defences that blitz most produce the *fewest* busts. A "bad blitz response" moves the bust rate by 1.5 points (11.0% against 9.5%; SE about 3.7). The box twin shows heavy and light defences equal on busts (12.7% against 11.9%).

The Mahomes and Williams games were left-tail draws that happened to fall in the heavy bucket. In a 61-cluster panel, that is enough to make a cell look significant.

### 4.5 The one clean pre-game blitz case: Washington at Minnesota, Dec 26 [M]

This is the only placed game where the PFF snapshot (09:25 PT) predates kickoff, and Minnesota ranks most blitz-heavy on both measures (twin rank 0.94, PFF rank 1.00).

- **What hit:** Washington's pre-game QB floors (Daniels passing yards `*PROT`, several rungs), A. Williams and C. Okonkwo receiving floors, and J. Croskey-Merritt rushing.
- **What missed:** S. Diggs receptions and receiving yards `*PROT`. That one player was carried on 10 of 13 tickets that day. Daniels' rushing-yards `*PROT` also missed (in-game and pre-game copies).
- **Reading:** the quarterback did not fail against the blitz. One receiver did, and the damage came from copying him onto 77% of the day's tickets. That is a reuse failure (R3), not a blitz failure.

---

## 5. Two-sided counterfactuals

### 5.1 Ticket rescue: veto the flagged legs, would the ticket have won? (T2) [M]

Rule: a lost ticket is rescued if it has no ungraded legs and every one of its misses is a flagged leg. The veto shortens the ticket; it is not a replacement.

| Flag | Tickets carrying it | Stake on them | Flagged ticket-legs (miss / hit) | Lost tickets where a flagged leg missed | **Rescued** | Winners that carried it |
|---|---:|---:|---|---:|---:|---|
| HI_BLITZ | 90 | $261.46 | 297 (107 / 185) | 59 | **0** | 0 |
| HI_BLITZ_BAD_RESPONSE | 33 | $74.11 | 59 (27 / 32) | 16 | **0** | 0 |
| `*PROT` receiving vs HI_BLITZ | 46 | $168.75 | 108 (45 / 58) | 30 | **0** | 0 |
| S1 | 26 | $126.62 | 30 (7 / 23) | 7 | **0** | 0 |
| S1T | 39 | $148.09 | 65 (19 / 46) | 17 | **0** | 0 |
| PFF_HI_BLITZ | 64 | $178.83 | 356 (104 / 247) | 38 | **0** | 0 |
| HI_PRESSURE | 67 | $236.32 | 277 (74 / 198) | 39 | **0** | 0 |
| IN_GAME (control) | 35 | $134.87 | 246 (76 / 170) | 25 | 2 ($3.54; 3-leg tickets reduced to 0–1 legs) | 0 |
| QB_CLUSTER_OVER_CAP3 (control) | 21 | $115.96 | 70 (14 / 54) | 11 | **0** | 0 |
| LO_BLITZ NO ceiling (control) | 55 | $104.12 | 268 (54 / 214) | 24 | 3 ($3.00; 2-leg tickets) | **2 winners carried 5 and 7 of these legs** |

Caveat on the QB_CLUSTER_OVER_CAP3 row: T1 ranks legs by ask with unpriced legs counted as 0, so unpriced legs are always cut first. 288 NFL YES passing ticket-legs have no ask, so that row partly measures "unpriced", not "4th-best". §5.3 (C1) uses priced legs only and is the version to quote.

The two non-zero rescue rows are trivial: the veto empties the ticket. The last row shows the cost side. Both real winning tickets carried LO_BLITZ NO-ceiling legs. With replacement at 86% a leg, they would have survived only 0.86⁵ = 47% and 0.86⁷ = 35% of the time.

**Replacement view (rule 4.6 of CLA-316: switch player).** Replacing every flagged leg with an equal-ask unflagged leg can rescue a ticket only if all its unflagged legs hit. Of the 7 single-miss tickets, the missed leg was never a blitz-flagged leg:

- NHL NO ceiling at 0.92;
- NFL NO ceiling at 0.97;
- NFL standard YES prop at 0.86;
- an NBA game line;
- three NBA standard YES props.

So the expected number of tickets rescued by any blitz-family switch rule is **0**, and the expected number put at risk is 0 (no winning ticket carried a blitz-flagged YES prop).

### 5.2 The eligible universe: missed legs against passed winners (U1, 2023–2025, real charting, model baseline) [M]

Eligible: QB passing and WR/TE receiving floors rated 90%+ (RB rushing floors rated 90%+ for S1; player NO ceilings for LO_BLITZ). "Net misses saved" = flagged misses − flagged legs × (1 − unflagged hit rate), the gain from replacing each vetoed leg with an average unflagged leg at the same probability.

| Veto | Flagged legs (games) | Model p | Hit | Gap ± SE | Unflagged hit | **Winners passed** | **Misses avoided** | **Net misses saved** |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| HI_BLITZ (real rate) | 835 (386) | 92.5 | 92.9 | +0.5 ± 1.0 | 92.8 | 776 | 59 | **−1.1** |
| HI_BLITZ_BAD_RESPONSE | 270 (144) | 92.4 | 94.8 | +2.4 ± 1.5 | 92.6 | 256 | 14 | **−6.0** |
| HI_PRESSURE | 794 (369) | 92.4 | 91.3 | −1.1 ± 1.1 | 93.6 | 725 | 69 | +18.2 |
| S1 (RB rush vs top-tenth blitz) | 53 (53) | 92.7 | 83.0 | −9.7 ± 5.2 | 93.5 | 44 | 9 | +5.6 |
| LO_BLITZ NO ceiling | 2,443 (411) | 93.6 | 93.2 | −0.4 ± 0.5 | 93.7 | 2,277 | 166 | +12.1 |

Reading:

- The topic's own vetoes destroy winners: HI_BLITZ is net zero, and HI_BLITZ_BAD_RESPONSE is net negative.
- HI_PRESSURE looks positive here, but CLA-316 showed it flips sign by season (−2.9, +2.0, −3.3 points) and makes walk-forward Brier worse (t +2.29) [C]. It passes 725 winners for a gain of 18 misses, 2.3 points per vetoed leg.
- S1 is the only positive, stable lead. It is 53 legs; CLA-316 gives t −2.74 against a bar of about 3.5 [C].
- LO_BLITZ NO ceiling is half a point per leg on 2,443 legs: noise-sized, and the placed panel's winners show its cost.

### 5.3 Concentration caps on placed tickets (C1, priced ticket-legs) [M]

Keep the k highest-ask YES passing legs behind each QB on a ticket; cut the rest.

| Cap per QB per ticket | Kept: legs, misses, expected, ratio | Cut: legs, misses, expected, ratio | Tickets rescued |
|---|---|---|---:|
| 1 | 285, 69, 45.9, 1.50× | 228, 55, 39.8, 1.38× | 0 |
| 2 | 417, 100, 70.0, 1.43× | 96, 24, 15.6, 1.54× | 0 |
| 3 | 476, 119, 80.1, 1.49× | 37, 5, 5.6, 0.89× | 0 |

Every subset misses about 1.4–1.5 times its asks: NFL props were over-priced on these tickets overall, as CLA-295 found [C]. The legs a cap cuts are no worse than the ones it keeps, so caps do not improve leg calibration.

Positive dependence actually *raises* a single ticket's all-hit chance above the product of its legs [C: CLA-316]. The case for caps is the wave: KC and WAS each took out 14–15 tickets at once.

---

## 6. Walk-forward, calibration and Brier

### 6.1 Placed-leg walk-forward (WF1) [M]

- **Panel:** unique pre-game priced YES player props (QB, receiving, rushing).
- **Split:** train on legs dated before Dec 1 (102 legs), test on Dec 1–26 (84 legs, 7 games).
- **Haircuts:** shrunk with 50 pseudo-legs.

| Feature | Train haircut, pooled | Train haircut, heavy / middle / light | Brier: ask | Pooled haircut | Bucket haircut | ΔBrier (bucket − pooled) | t (game-clustered) |
|---|---:|---|---:|---:|---:|---:|---:|
| Twin blitz bucket | −4.2 | −4.9 / +1.6 / −4.2 | 0.2095 | 0.2025 | 0.2025 | +0.00004 | 0.01 |
| PFF blitz bucket | −4.2 | −4.6 / −1.7 / −1.3 | 0.2095 | 0.2025 | 0.2034 | +0.00094 | 0.21 |

A single pooled NFL-prop haircut of about 4 points beats the raw ask (−0.0070 Brier). That is the known NFL over-pricing and has nothing to do with blitzing. The blitz bucket adds nothing.

### 6.2 Universe calibration and Brier by real blitz bucket [C: CLA-316 §2.2, §2.5]

- 2,911 floors rated 90%+:
  - blitz-heavy: 92.6% hit (+0.08 ± 0.94);
  - middle: 92.5% (+0.05 ± 0.89);
  - blitz-light: 92.8% (+0.28 ± 0.79).
- Walk-forward bucket correction against pooled: all floors ΔBrier +0.000092 (t +2.36, worse); QB floors −0.000014; WR/TE −0.000031.
- The only negative is RB rushing, −0.000631 (t −3.58, one season, 169 legs).

### 6.3 QB-change control [M]

Pre-game priced passing props where the game's passer differs from the expected starter:

| Group | Legs | Games | Hit vs ask |
|---|---:|---:|---|
| QB changed | 10 | 5 | 80.0 vs 79.1 |
| No change | 127 | 37 | 73.2 vs 81.1 |
| Unknown (Dec 26 box not on disk) | 24 | 2 | 66.7 vs 86.8 |

Starter changes did not drive these failures. The starter check (CLA-316 V-4) stays a sound guard but explains nothing here.

---

## 7. Exact feature definitions (as coded in the jq stages)

| Field | Definition |
|---|---|
| `team` | Player legs: the team whose Kalshi code (`JAX`→`JAC`, `LA`→`LAR`) prefixes the player key; the longest match wins. Game lines: the backed side (GAME/SPREAD YES → named team; NO → the other team; TEAMTOTAL → named team; TOTAL → none). |
| `opp` | The other team in the game. |
| `br` | `bz16r` of the `(game, team)` row: within-week rank (0–1) of the opponent defence's DB-QB-hit rate per dropback over its last 16 games, prior games only (`bzf.jsonl` weeks 1–15, `feat221_w16.jsonl` week 16). |
| `bb` | Bucket of `br`: < 0.3334 `lo`, < 0.6667 `mid`, else `hi`. |
| `pr`, `pb` | Same for the all-QB-hit (pressure) rank `prr`. |
| `resp` | Expected starter's shrunk blitz response, yards per dropback against heavy-blitz opponents minus others (`r_ypd`); `bad` ≤ −0.342, `good` ≥ 0.127. |
| `pff_r`, `pffb` | Rank among 32 of (LB + CB + S pass-rush snaps) ÷ (team maximum defensive pass-play snaps), from the PFF 2026-12-26 snapshot. `pff_asof_ok` only for legs dated Dec 26 or later. |
| `timing` | `pre_game` if the ticket's earliest placement time < kickoff (schedule ET + 4 h before Nov 1, + 5 h after), `in_game` if ≥, `unknown` if no time. |
| `qr` (post-mortem only) | Game passer's passing yards ÷ the mean of his previous 8 games with 15+ attempts in the same or previous season (≥ 3 such games); bust if < 0.6. |

Flags (eligible class first, then condition):

| Flag | Eligible | Fires when |
|---|---|---|
| `HI_BLITZ` | YES `prot_floor_yes` / `std_prop_yes`, family QB or receiving | `bb == hi` |
| `HI_BLITZ_BAD_RESPONSE` | Same | `bb == hi` and `resp ≤ −0.342` |
| `S1_RB_TOP_BLITZ` | YES prop, rushing family | `br ≥ 0.90` (CLA-316 also accepts a real rate ≥ 33%) |
| `HI_PRESSURE` | YES QB or receiving prop | `pb == hi` |
| `PFF_HI_BLITZ` | YES QB, receiving or rushing prop | `pffb == hi` |
| `IN_GAME` | Any | `timing == in_game` |
| `QB_CLUSTER_OVER_CAP3` | YES QB or receiving prop | The leg ranks 4th or lower by ask among YES passing legs behind its team in one game on that ticket |
| `LEG_REUSE_SHARE` (new, R3) | Any | Tickets in the wave carrying the leg ÷ tickets in the wave |
| `TEAM_GAME_WAVE_SHARE` (new, R4) | YES QB or receiving prop | Tickets carrying any YES passing leg of that offence-game ÷ tickets in the wave |

---

## 8. Fixes that would have raised ticket hit rates (proposed rules)

All rules are **[P]**, shadow-only, `promoted=false`, `leg_adjust_pp=0` and `max_stake_change_usd=0` until Blaine says yes. Standing orders are unchanged:

- Protected Picks on every Kalshi ticket.
- `*PROT` on every YES player prop.
- No NCAAB legs on live tickets.
- Dabble slips are exactly 16 legs.
- When a safer ceiling rung is at its exposure cap, switch players; never take a tighter rung on the same player.
- Stakes are in dollars.

| ID | Rule | Threshold | What it would have done on the 202 tickets | Evidence |
|---|---|---|---|---|
| **R1** | No blitz, pressure or QB-response veto. Fields are logged with weight 0. | `leg_adjust_pp = 0` for HI_BLITZ, HI_BLITZ_BAD_RESPONSE, HI_PRESSURE, PFF_HI_BLITZ | 0 tickets rescued, 0 put at risk; on the universe, avoids passing 776 winners (HI_BLITZ) and avoids a net loss of 6 misses (bad response) | §5.1, §5.2, §6.1 |
| **R2** | In-game legs never go on a ticket built from pre-game features. Re-check kickoff at submit time, not at pool build. | `placed_at < kickoff − 5 min` for every leg | Removes 246 ticket-legs with +8.4 excess misses; trivially "rescues" two 3-leg tickets | §3.1; CLA-221 [C]; CLA-396: D26LATE placed past a started-game BLOCK [C] |
| **R3** | Leg-reuse cap per wave: one leg (ticker and side) on at most `ceil(0.40 × wave tickets)` tickets. When binding, switch to a different player in a different game (never a tighter rung on the same player). | 40% | Dec 26: Diggs on at most 6 of 13 tickets instead of 10. Nov 5: PHI team total 15+ on at most 3 of 7 instead of 7. Wave survival improves only if the replacements are independent; no single ticket is rescued (8–10 other misses) | §3.2, §3.3 |
| **R4** | Team-game wave cap: an offence's YES passing cluster on at most half the wave's tickets. | `max(1, floor(0.50 × wave))`, matching CLA-316 C-3 | The wave is all NFL tickets placed in one window, not just those carrying the cluster. KC wk 15 sat on 18 tickets, mostly in the Dec 21 wave of 22 NFL tickets (cap 11). WAS wk 16 sat on 16 tickets; the Dec 26 wave had 13 NFL tickets (cap 6). On a five-ticket $2.50 ladder the cap is 2 tickets, $5.00 on one QB's day | §3.3; CLA-316 C-3 [C] |
| **R5** | At most 3 YES passing legs behind one QB per ticket; one leg per player per ticket. | 3 | Cuts 37 priced ticket-legs (5 misses vs 5.6 expected): neutral on accuracy, reduces correlated exposure | §5.3; CLA-312, CLA-316 [C] |
| **R6** | S1 is a tie-break only: between two candidates whose probabilities round to the same whole point, prefer the RB rushing floor not facing a top-tenth blitz defence. | `br ≥ 0.90`, or real rate ≥ 33% once charting exists | +5.6 net misses saved per 53 vetoes in the universe; free when it binds | §5.2; CLA-316 [C] |

**Post-mortem auditing fix (A-1, no live effect).** Every NFL post-mortem tags each missed leg with its A1 category. When any team-game shows `qr < 0.6`, all YES passing misses behind that QB are reported as one event, `QB_BUST_CLUSTER`, counted once by team-game. This stops a future review from reading a bust as a blitz, pressure or "bad response" signal, which is what the raw placed-leg table invites.

**Pre-bet audit fields (A-2).** Write `leg_reuse_share`, `team_game_wave_share` and the blitz fields into the pre-bet receipt. The reuse and team-game shares feed R3/R4; the blitz fields are kept only for the forward test.

### 8.1 What each priority gets

| Priority | Reading |
|---|---|
| Protected star floors (`*PROT` YES) | The worst cell (22 `*PROT` receiving legs vs blitz-heavy defences at 54.5%) is four bust games. On the universe, floors are flat across real blitz buckets. No change; `*PROT` stays mandatory. |
| Right-tail breakouts | Blitz raises single-snap 20-yard plays (8.9% vs 7.6%) but not leg-level breakouts [C: CLA-316 §2.7]. No placed right-tail NFL legs were priced in enough number to test. No rule. |
| Independent tail-total / spread boosters | Placed game lines are mostly unpriced (97 of 395 ticket-legs). Universe tail totals and spreads are flat by the two defences' blitz mix [C: CLA-316 §2.7]. Blitz is not a booster filter. |
| Dabble 16-leg accuracy | 0 NFL legs among 406 logged Dabble legs; the builder keeps `DABBLE_SPORTS = ('nba', 'nhl')`. If NFL returns: exactly 16 legs, at most 2 behind one QB, backups (`N_BACKUPS = 6`) refill vetoed legs so a slip is never 15 or 17. |
| Combo multiplier efficiency | R1 changes no price. R3/R4/R5 switch legs at equal probability, so the multiplier is unchanged when a replacement exists at the same ask. An 8-leg ticket of 93% legs hits 0.93⁸ = 56.0%; with one true 84.7% leg (S1 point estimate) it hits 51.0%. R6 recovers that at no multiplier cost when it binds. |
| Pre-bet and post-mortem auditing | A-1 and A-2 above. These are the main deliverables here. |

---

## 9. Implementation spec

### 9.1 Pseudocode (Python-style; the jq stages in `CLA-410_scripts/README.md` are what ran)

```python
PROMOTED = False                     # constant; flags never move a price or a stake
REUSE_CAP_SHARE = 0.40               # R3
TEAM_GAME_WAVE_SHARE = 0.50          # R4
QB_CLUSTER_CAP = 3                   # R5
S1_RANK = 0.90                       # R6 tie-break
BUST_RATIO = 0.60                    # post-mortem only, never pre-bet

def bucket(rank):
    if rank is None: return None
    return "lo" if rank < 0.3334 else ("mid" if rank < 0.6667 else "hi")

def leg_flags(leg, feat):            # feat: as-of row for (game_id, team)
    yes_prop = leg.side == "yes" and leg.cls in ("prot_floor_yes", "std_prop_yes")
    passing = leg.family in ("qb", "recv")
    f = []
    if yes_prop and passing and bucket(feat.def_blitz_rank) == "hi": f.append("HI_BLITZ")
    if ("HI_BLITZ" in f and feat.qb_resp_ypd is not None and feat.qb_resp_ypd <= -0.342):
        f.append("HI_BLITZ_BAD_RESPONSE")
    if yes_prop and leg.family == "rush" and (feat.def_blitz_rank or 0) >= S1_RANK:
        f.append("S1_RB_TOP_BLITZ")
    if yes_prop and passing and bucket(feat.def_pressure_rank) == "hi": f.append("HI_PRESSURE")
    if leg.placed_at is not None and leg.placed_at >= leg.kickoff: f.append("IN_GAME")
    return f

def wave_checks(wave):               # wave: list of tickets for one placement window
    n = len(wave); out = []
    reuse = count_tickets_per(wave, key=lambda l: (l.ticker, l.side))
    for key, k in reuse.items():
        if k > ceil(REUSE_CAP_SHARE * n): out.append(("R3_REUSE", key, k, n))
    tg = count_tickets_per(wave, key=lambda l: (l.game_id, l.team),
                           where=lambda l: l.side == "yes" and l.family in ("qb", "recv"))
    for key, k in tg.items():
        if k > max(1, floor(TEAM_GAME_WAVE_SHARE * n)): out.append(("R4_TEAM_GAME", key, k, n))
    return out                        # shadow: logged, never enforced while PROMOTED is False

def ticket_checks(ticket):
    out = []
    for (g, team), legs in group_yes_passing(ticket).items():
        if len(legs) > QB_CLUSTER_CAP: out.append(("R5_QB_CAP", g, team, len(legs)))
    if any("IN_GAME" in l.flags for l in ticket.legs): out.append(("R2_IN_GAME",))
    return out

def replacement(blocked_leg, pool, ticket):
    # switch player, never a tighter rung on the same player
    cands = [c for c in pool if c.player != blocked_leg.player
             and c.game_id != blocked_leg.game_id
             and c.prob_rounded >= blocked_leg.prob_rounded]
    cands.sort(key=lambda c: (-c.prob, "S1_RB_TOP_BLITZ" in c.flags))   # R6 tie-break only
    return cands[0] if cands else None

def postmortem_category(leg, qb_ratio):
    if leg.timing == "in_game": return "1_in_game"
    if leg.timing == "unknown": return "2_unknown_time"
    yes_pass = leg.side == "yes" and leg.cls in ("prot_floor_yes", "std_prop_yes") and leg.family in ("qb", "recv")
    if yes_pass and qb_ratio is not None and qb_ratio < BUST_RATIO: return "3_pass_yes_qb_bust"
    if yes_pass and leg.blitz_bucket == "hi": return "4_pass_yes_hiblitz"
    if yes_pass: return "5_pass_yes_other"
    if leg.side == "yes" and leg.family == "rush": return "6_rush_yes"
    if leg.side == "yes" and leg.family == "td": return "7_td_yes"
    if leg.cls == "prop_no_ceiling": return "8_no_ceiling"
    return "9_game_line"
```

An unexecuted standard-library port with tests (`cla410_postmortem.py`, `test_cla410_postmortem.py`) is in `CLA-410_scripts/` if the packaging step finished. See the README there for what ran and what did not.

### 9.2 Shadow-output schema `cla410.nfl05.postmortem.v1`

One row per NFL ticket-leg (post-mortem) or per candidate leg (pre-bet; outcome fields null). The sample file `CLA-410_scripts/shadow_cla410_postmortem.jsonl` covers the 2,422 settled ticket-legs.

| Field | Type | Notes |
|---|---|---|
| `schema_version` | str | `cla410.nfl05.postmortem.v1` |
| `generated_at_utc` | str | ISO time |
| `ticket`, `leg_ticker`, `side` | str | |
| `leg_class` | str | `prot_floor_yes`, `std_prop_yes`, `prop_no_ceiling`, `game_line` |
| `stat_family` | str | `qb`, `recv`, `rush`, `td`, `game` |
| `game_id`, `team`, `opponent` | str | nflverse game id; team per §7 |
| `timing`, `mins_before_kick` | str, int | |
| `ask`, `outcome` | float, str | `outcome` null pre-bet |
| `features.def_blitz_rank_twin`, `def_pressure_rank_twin`, `qb_resp_ypd`, `pff_nondl_rush_rank`, `pff_asof_ok` | float / bool | `pff_asof_ok` false = look-ahead |
| `buckets.blitz`, `pressure`, `pff_blitz` | str | `lo` / `mid` / `hi` |
| `flags` | list[str] | §7 |
| `cluster.team_game_key`, `same_qb_yes_pass_legs_on_ticket`, `tickets_carrying_team_game_pass_legs` | str, int, int | R4/R5 inputs |
| `reuse.tickets_carrying_this_leg` | int | R3 input |
| `postmortem.qb_yards_ratio`, `qb_bust`, `miss_category` | float, bool, str | Post-mortem only; never read pre-bet |
| `promoted`, `action`, `leg_adjust_pp`, `max_stake_change_usd` | false, `NONE`, 0, 0 | Contract: any other value fails the audit |

---

## 10. Multiple-testing ledger and promotion criteria

**Tests counted for this brief.**

- About 25 inferential tests:
  - 9 flag contrasts (L2);
  - 4 permutations (P1);
  - 5 universe vetoes (U1);
  - 4 mechanism splits (Q2);
  - 2 walk-forwards (WF1);
  - 3 cap levels (C1).
- About 66 descriptive cells (L1), which are not counted as tests.
- **Cumulative on NFL-05:** CLA-131 414, CLA-221 16, CLA-316 about 116, CLA-410 about 25, so about 570.
- A 5% family bar for 570 looks is about |z| 3.9. Nothing on this stat reaches it. The best placed-leg result here is p = 0.045 one-sided; the best universe result is CLA-316's RB walk-forward at t −3.58 on one season.

**Promotion criteria (unchanged standing bar plus specifics).**

1. **Forward t ≥ 3.0**, with the standard error clustered on offence team-game, on legs dated after the sealed holdout. The holdout starts Dec 27, 2026 and stays untouched until Blaine opens it.
2. **Paper-test first** on single contracts, at mid and ask, with the pooled NFL haircut as the comparator (not the raw ask, which the pooled haircut already beats).
3. **Sample.**
   - For the HI_BLITZ residual (−4.4 points, SE 8.0 on 15 clusters), t = 3 needs SE ≤ 1.47, about 15 × (8.0 / 1.47)² ≈ 440 flagged team-game clusters. That is not reachable this season, so expect no promotion before the 2027 season.
   - S1 needs about 150 flagged RB floors (CLA-316).
4. **QB-bust games are reported both ways.** A blitz result must hold with bust team-games removed, because the bust label is outcome-based and cannot be used live.
5. **R3/R4/R5 are risk caps, not edges.** They are justified by exposure arithmetic (a single leg on 77% of a wave; one offence's cluster killing 14–15 tickets) and need Blaine's explicit yes, not a t-statistic. Shadow them for one full slate week and report how often they would bind and how often a same-probability replacement existed.

---

## 11. Limitations

- 2026 blitz is measured only by a box twin (r 0.29 with real charting) and a look-ahead PFF snapshot. A real 2026 charted rate was not on disk.
- The placed panel is small and clustered: 61 passing-prop team-games, of which 3–4 dominate every cell.
- Older tickets lack asks on most game lines (97 of 395 priced), so booster and game-line conclusions lean on CLA-316's universe.
- The QB-bust label covers 410 of 456 2026 team-games. Week-16 Saturday games (WAS@MIN, CIN@IND) have no final score or box score on disk, so their ratio is null. As a result, the WAS cluster's 15 ticket kills fall in A1 category 4 (blitz-heavy, no bust), not category 3, even though only S. Diggs and Daniels' rushing floor missed among the pre-game WAS legs.
- WF1 is a single chronological split. No qualifying leg is dated Dec 1–14, so the Dec 1 and Dec 15 cut dates give identical results.
- Two-sided counterfactuals assume equal-probability replacements exist. I did not check the historical pools for them.
- The universe baseline is a model probability, not a Kalshi mid. No 2023–2025 NFL prop prices exist.
- Python was refused, so no Python ran. Every number comes from jq; the programs are in the README.

---

## 12. Files

All under `research/claude_architect/reports/CLA-410_scripts/`:

| File | Content |
|---|---|
| `tl_nfl.jsonl` | 2,422 NFL ticket-legs from the CLA-295 graded audit, with ticket outcome, miss counts and the ticker date |
| `tk_place.jsonl` | Earliest placement time, stake and tag per combo ticker (604 tickers) |
| `pff_team.jsonl` | PFF team blitz proxy (32 defences) |
| `legs410.jsonl` | Joined panel: timing, team, opponent, twin and PFF buckets, QB response, game blitz mean, closing spread and total |
| `tk410.jsonl` | One row per ticket with all legs (all sports) and NFL flags |
| `qbx.jsonl` | QB start rows 2023–2026 with the last-8 average and yards ratio |
| `res_l1_cells.json`, `res_l2_flags.json`, `res_t2_rescue.json`, `res_u1_universe.json`, `res_a1_attrib.json` | Stored outputs |
| `README.md` | Every program body, inputs and printed outputs |
| `shadow_cla410_postmortem.jsonl`, `cla410_postmortem.py`, `test_cla410_postmortem.py` | Shadow sample and an unexecuted port, written by the packaging step |
