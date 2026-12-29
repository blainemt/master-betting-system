# CLA-039 — First-Half Exit & DNP Void Rates by Sport, Position and Minutes Tier (Protected Picks Actuarial Base)

**Author:** Claude (Chief Quant & Pre-Live Auditor) · **Date:** Sat Dec 26 2026 (PT) · **Status:** research/spec only. No database opened, no production code edited, no orders, no git state change. Second run of this brief: the first run ended at its turn cap without a report and left only helper files.

## Executive summary

1. **The event *PROT pays on (enters in the first half, never appears after halftime, any cause) is now measured, not a prior.** NBA starters: **1.11%** of player-games (175/15,749, Wilson 95% 0.96–1.29%), 2025-26 and 2026-27. NFL skill-position regulars, weeks 1–16: **2.03%** (125/6,169, 1.70–2.41%), 2023–2025. NHL has no shift data on this box, so only a time-on-ice proxy: about **0.3%** of top-minute skaters are gone after roughly one period.
2. **NBA rates are flat across what the brief asked about.** Minutes tier among starters (0.72–1.33%), position (G 1.01%, F 1.20%, C 1.20%) and age (0.98–1.27%) all shrink to the pooled 1.11%. The second night of a back-to-back is lower, not higher (0.76% vs 1.19%). The one upward modifier with support is a starter who missed the previous 1–2 team games: 1.99% (17/856), ×1.46 after shrinkage.
3. **Role is the big NBA split: bench players trigger the clause far more often,** because coaches simply do not bring them back and the rule does not require an injury. Bench 18–24 min: 3.6%; bench 10–18 min: 8.5%; starters: 1.1%.
4. **NFL: QB is the highest regular cell, not the lowest.** Weeks 1–16: QB 2.84%, RB 2.20%, WR 1.83%, TE 1.51%. Weeks 17–18 are a different regime: 6.4% (50/779), and 10.7% in Week 18, from starters being rested.
5. **Fair insurance value per 90c leg:** NBA starter points floor **0.83–0.88c**; NFL regular **1.4–1.9c**; NBA bench 18–24 min **2.9c**; NFL weeks 17–18 **5.2c**. That is about 70% above CLA-038's 0.5c NBA prior, but still far below the +3.19c NBA screen premium that report measured (net −2.4c per star leg).
6. **Ticket effect at equal multiple:** an all-NBA-starter ticket gains ×1.16 expected payout at 16 legs and ×1.34 at 32 legs; P(ticket alive) at 16 legs of 0.90 rises from 18.5% to 21.8%. If the RFQ maker passes through the screen premium, the net ratio is 0.67 (16 legs) and 0.44 (32 legs). Break-even is about **0.85c per 90c NBA starter leg**.
7. **Late DNP does not create *PROT value** (STD voids it too), but it shrinks the multiple: NBA rotation players not on the ESPN feed about an hour before tip still sat out 1.9% of the time (36/1,854); those still tagged questionable sat 17.5% (7/40). NFL regulars listed Questionable were inactive 32% (28/87).
8. **Deliverables:** lookup JSON (66 cells), a tested reference module (`cla039_prot_value.py`) with `rank_prot_boosters()`, and all query scripts under `CLA-039_scripts/`. Weakest parts: NHL (proxy only), designation cells (n ≤ 59), and the unverified NFL/NHL rule text.

Confidence tags used below: **[V]** computed in this session from files named; **[A]** assumption; **[H]** hypothesis not tested.

---

## 1. What is being measured

### 1.1 The covered event

CLA-038 §2 quotes the *PROT rule: the contract resolves to the pre-tip fair price if the player "enters the game during the first half … but does not enter the game after the conclusion of the first half", unless the line is already reached, and "Injury, an injury designation, or being ruled out is not required". Inactive / never-takes-the-court is already a fair-price settlement on the standard contract. So three different rates matter, and only the first creates *PROT value:

| Symbol | Event | Who pays | Measured here |
|---|---|---|---|
| `e` | enters in 1H, no appearance after halftime (any cause) | *PROT only | NBA, NFL directly; NHL by proxy |
| `c` | line already reached at the time of such an exit | reduces `e` to `e_u = e·(1−c)` | NBA only (n=195 exits) |
| `d` | active/expected but never takes the court (late scratch, DNP) | STD and *PROT alike | NBA and NFL by designation |
| `t` | plays after halftime but far below normal minutes (token minutes, 2H exit, blowout rest) | **nobody** | NBA, NFL, NHL |

### 1.2 Data used (no SQLite anywhere)

| Sport | Files | Coverage | How the event is detected |
|---|---|---|---|
| NBA | `data/nba_factors/summary_slim/*.json` (play-by-play), `data/raw/nba_v2/summary/*.json` (box + play-by-play), `research/freebuff_runs/ext007_work/nba_outcomes.parquet` (minutes, starter, pts/reb/ast), `data/nba_factors/athletes/*.json` (birth date, position) | 1,233 games 2025-26 + 342 games 2026-27; 30,882 player-games that entered in the first half | any play-by-play participation (including substitution in or out) in periods 1–2, none in period 3 or later |
| NBA designation | `data/raw/nba_v2/injuries/*.json` (164 ESPN snapshots parsed, 2026-11-25 → 2026-12-26) | 132 games, 3,375 box rows; median snapshot age 1.1 h before tip | status of each boxed player in the latest snapshot before tip |
| NFL | `research/nfl_specialist/ns9_cos028/raw/pbp_participation_{2023,2024,2025}.parquet` joined to `play_by_play_*.csv.gz` (quarter), `data/raw/nfl_week_*.csv` (position), `data/raw/nfl_v4/roster_weekly_2026.csv` (birth date) | 816 regular-season games, 18,172 QB/RB/WR/TE player-games with ≥1 first-half offensive snap | on the field for ≥1 offensive snap in Q1–Q2 and on **no** play (offense, defense or special teams) in Q3, Q4 or overtime |
| NFL designation | `research/nfl_specialist/ns5_work/injuries_2026.csv`, `data/raw/nfl_v2/snap_counts_2026.csv` | 2026 weeks 1–16; 1,531 skill-position report rows | no participation file for 2026, so the outcome is a snap-share proxy (§4.3) |
| NHL skaters | `research/matchup_features/scratch_nhl_toi.csv.gz` | 2026-27, 525 games, 17,645 skater-games with ≥5 prior games | **proxy**: time on ice ÷ own prior-10 mean |
| NHL goalies | `data/raw/nhl_box/*.json` | 468 games, 936 starts | starter's time on ice |

Not used: `research/availability/*.md` are narrative pass logs (23 daily files; I read the Dec 25 file's head). They point at the same ESPN snapshots parsed above, so I used the JSON directly. The official NBA injury-report PDFs and NHL shift charts are archived off-box (`data/raw/nba_injury_pdf/ARCHIVED_TO_DRIVE.md`, `data/raw/nhl_shifts/ARCHIVED_TO_DRIVE.md`).

### 1.3 Statistics

Each cell shows `k/n`, the Wilson 95% interval, and (in the script output and JSON) the Jeffreys interval. Sparse cells are shrunk with a beta-binomial empirical-Bayes prior fitted by method of moments across the sibling cells of the same table: `shrunk = (k + m·p0)/(n + m)`. When the between-cell variance estimate is ≤ 0 the cells are statistically indistinguishable and the shrunk value is the pooled rate (shown as `m = inf`). Code: `CLA-039_scripts/cla039_stats.py`.

### 1.4 Checks on the detection [V]

- **NBA.** A false exit would need a player to be on court after halftime with no recorded event and no substitution. Such a player would usually show more than 24 box minutes. Of 1,090 flagged exits, none had more than 24 minutes; the median was 9 minutes for starters (p90 15 for players averaging ≥24). All 34,143 box rows matched a play-by-play record.
- **NBA clustering.** Starter exits per game: 151 games with one, 9 with two, 2 with three (of 1,575 games). Dropping those 2 games gives 1.074%.
- **NFL clustering.** 125 games with one regular exit, 15 with two, 4 with three, 2 with four (both Week 18). Dropping games with three or more gives 2.25% instead of 2.52%.
- **Ejections** are part of the event: 11 of 175 NBA starter exits had a first-half ejection. Excluding them leaves 1.04%.

---

## 2. NBA results [V]

Population: player-games that entered in the first half, 2025-26 and 2026-27 combined. "Prior min" is the mean of the player's previous 10 games (minimum 3), so it is known before tip.

### 2.1 Role and minutes tier

| Cell | k / n | Raw rate | Wilson 95% | Shrunk `e` |
|---|---|---|---|---|
| **Starters, all** | 175 / 15,749 | **1.11%** | 0.96–1.29 | 1.11 |
| Starter, prior 32+ min | 42 / 4,679 | 0.90% | 0.66–1.21 | 1.07 |
| Starter, 28–32 | 54 / 4,768 | 1.13% | 0.87–1.47 | 1.12 |
| Starter, 24–28 | 47 / 3,532 | 1.33% | 1.00–1.76 | 1.14 |
| Starter, 18–24 | 25 / 1,938 | 1.29% | 0.88–1.90 | 1.13 |
| Starter, 10–18 | 5 / 691 | 0.72% | 0.31–1.68 | 1.10 |
| **Bench, all** | 915 / 15,133 | **6.05%** | 5.68–6.44 | 6.04 |
| Bench, 28+ | 11 / 856 | 1.29% | 0.72–2.29 | 1.6 |
| Bench, 24–28 | 39 / 2,061 | 1.89% | 1.39–2.58 | 1.95 |
| Bench, 18–24 | 187 / 5,141 | 3.64% | 3.16–4.18 | 3.65 |
| Bench, 10–18 | 458 / 5,398 | 8.48% | 7.77–9.26 | 8.47 |
| Bench, <10 | 193 / 1,447 | 13.34% | 11.68–15.19 | 13.19 |

Among starters the tier spread is noise: the fitted prior strength is about 21,000 pseudo-observations, so every starter tier shrinks to 1.07–1.14%. Among bench players the tier gradient is real and steep. By season: starters 1.15% (142/12,309) in 2025-26 and 0.96% (33/3,440) in 2026-27; the two intervals overlap.

### 2.2 Position, age, back-to-back, recent absence (starters)

| Split | Cells (k / n, rate) | Verdict |
|---|---|---|
| Position | G 72/7,160 = 1.01%; F 72/6,002 = 1.20%; C 31/2,587 = 1.20% | no effect (`m = inf`) |
| Age | <24: 55/4,334 = 1.27%; 24–28: 60/5,595 = 1.07%; 28–32: 41/3,814 = 1.08%; 32+: 18/1,832 = 0.98% | no effect (`m = inf`) |
| Back-to-back | 2nd night: 21/2,760 = 0.76% (0.50–1.16); rested: 154/12,989 = 1.19% (1.01–1.39) | lower on the 2nd night; shrunk ×0.80 |
| Recent absence | missed previous 1–2 team games: 17/856 = 1.99% (1.24–3.16); played previous game: 152/14,343 = 1.06% (0.91–1.24); missed ≥3: 1/206 = 0.49% | missed 1–2 raises it; shrunk ×1.46 |

The back-to-back result runs against the fatigue story. The likely reason is selection: fragile or managed players are held out of second nights, so those who do start are the healthier ones. I could not test that here. **[H]** I leave this modifier off by default in the reference function.

Players averaging ≥28 minutes (the prop-relevant core, n=10,429) give the same picture: 1.04% overall, starters 1.01% (96/9,551), back-to-back 0.70% vs 1.10%, missed 1–2 games 1.80% (9/499) vs 0.99%.

### 2.3 Timing and the "already cleared" share

- **First quarter only:** 0.43% of core starters (41/9,551) never appeared after Q1, so roughly 40% of covered exits happen in the first quarter.
- **Line already reached.** For the 195 exits by players averaging ≥24 minutes, the share whose final (= first-half) stat line had already reached a fraction of their prior-10 mean:

| Line ÷ player's mean | Points | Rebounds | Assists |
|---|---|---|---|
| 0.40 | 47/195 = 24% | 83/195 = 43% | 66/195 = 34% |
| 0.50 | 29/195 = 15% | 61/195 = 31% | 51/195 = 26% |
| 0.60 | 19/195 = 10% | 45/195 = 23% | 40/195 = 21% |
| 0.75 | 11/195 = 6% | 26/195 = 13% | 29/195 = 15% |

These replace the `r` priors in CLA-038 §4 (10–30%). Rebounds and assists clear more often because their lines are small integers. Not measured for threes, PRA, or bench players; the function uses the points curve for those. **[A]**

### 2.4 Comparison with the CLA-038 prior

CLA-038 §4 assumed 0.7% (range 0.4–1.2%) for NBA. The measured starter rate of 1.11% sits near the top of that range, and the lower Wilson bound (0.96%) is above the prior's central value.

---

## 3. NFL results [V]

Population: QB/RB/WR/TE with at least one first-half offensive snap, regular seasons 2023–2025. "Prior share" is the mean offensive snap share over the player's previous 4 games played (minimum 2). "Regular" means prior share ≥ 60%.

### 3.1 Regulars by position and part of season

| Cell | k / n | Raw rate | Wilson 95% | Shrunk `e` |
|---|---|---|---|---|
| **Regulars, weeks 1–16** | 125 / 6,169 | **2.03%** | 1.70–2.41 | — |
| QB | 36 / 1,268 | 2.84% | 2.06–3.91 | 2.44 |
| RB | 17 / 773 | 2.20% | 1.38–3.49 | 2.09 |
| WR | 55 / 3,002 | 1.83% | 1.41–2.38 | 1.89 |
| TE | 17 / 1,126 | 1.51% | 0.94–2.40 | 1.78 |
| **Regulars, weeks 17–18** | 50 / 779 | **6.42%** | 4.90–8.36 | 6.42 |
| QB / RB / WR / TE, weeks 17–18 | 12/168, 5/85, 20/384, 13/142 | 7.1 / 5.9 / 5.2 / 9.2% | wide | 6.42 (pooled) |

Week 18 alone is 10.7% (40/373); week 17 is 2.5% (10/406), in line with the rest of the season. So the late-season effect is a Week 18 effect: teams with nothing to play for pull starters at or before halftime. By season the all-weeks rate is stable: 2.72%, 2.47%, 2.39%.

Against CLA-038's priors: RB 2.5% prior vs 2.20% measured; WR/TE 1.8% vs 1.83% / 1.51%; **QB 1.0% vs 2.84%**. The QB prior was the one that was wrong. QBs leave for injury and are also benched at halftime, and both count.

### 3.2 Snap-share tier, rest and age

| Split | Result |
|---|---|
| Snap-share tier, all positions | ≥80%: 2.59%; 60–80%: 2.45%; 40–60%: 1.92%; 20–40%: 2.15%; <20%: 2.33%. No gradient (`m = inf`). |
| QB tier | ≥80% share: 2.98% (39/1,307). Part-time QBs are much higher (60–80%: 9/129 = 7.0%; below 60%: 19/148 = 12.8%), but those are small cells of backups and package players. |
| Rest | short week (≤5 days): 7/495 = 1.41%; normal: 142/5,214 = 2.72%; long (≥10 days): 26/1,239 = 2.10%. No short-week penalty; shrunk ×0.87. |
| Age (regulars) | <25: 2.58%; 25–28: 2.58%; 28–31: 2.29%; 31+: 2.11%. No effect. Birth dates come from the 2026 roster file, so players who left the league before 2026 are in "unknown" (540 rows, 2.96%). |

Exits happen about halfway through the first half: exiting regulars had a median 50% of their team's first-half offensive snaps, against 86% for non-exiters.

Unlike the NBA, low-share NFL players are not benched for the half in a way that triggers the clause: they still appear on special teams. If "no offensive snap after halftime" were the test instead, the <20% tier would be 11.3% rather than 2.3%. The contract wording ("enter the game") supports the any-play reading, but the NFL rule text has not been captured. **[A]**

### 3.3 Designation (2026, proxy outcome)

No participation file exists for 2026, so the outcome here is "offensive snap share below 50% of the player's baseline". On 2023–2025 regulars that proxy catches 146 of 175 true first-half-only exits (83%), and 146 of 323 proxy events are true exits (45%).

| 2026 regulars | Inactive (no snaps) | Played, share <50% of baseline |
|---|---|---|
| Questionable | 28/87 = **32.2%** (23.3–42.6) | 5/59 = 8.5% (3.7–18.4) |
| On report, no game status | 21/398 = 5.3% (3.5–7.9) | 15/377 = 4.0% (2.4–6.5) |
| Doubtful / Out | 3/3 and 91/91 | — |
| Not on report | — | 41/1,257 = 3.3% (2.4–4.4) |

Questionable players who suit up show a raw ×2.6 on the early-exit proxy, but on 5 events. Shrunk, the multiplier is ×1.36, and that is what the lookup uses. Treat it as direction-confirmed, size uncertain.

---

## 4. NHL results (proxy) [V for the counts, A for the mapping]

No *PROT series is listed for NHL in any capture CLA-038 found, and shift charts are not on this box. What can be measured is how often a skater's ice time collapses relative to his own prior-10 average. A skater who leaves after one period finishes near one third of normal ice time; one who leaves at the midpoint finishes near one half.

| Skater tier (prior TOI) | ≤40% TOI and ≤40% shifts ("about one period") | ≤55% TOI ("gone by mid-game") | <5:00 TOI |
|---|---|---|---|
| F 18+ min | 13/2,787 = 0.47% (0.27–0.80) | 19/2,787 = 0.68% | 0.18% |
| F 15–18 | 6/3,643 = 0.16% (0.08–0.36) | 21/3,643 = 0.58% | 0.16% |
| F 12–15 | 7/3,267 = 0.21% | 30/3,267 = 0.92% | 0.24% |
| F <12 | 8/2,001 = 0.40% | 31/2,001 = 1.55% | 1.45% |
| D 22+ min | 4/1,350 = 0.30% | 7/1,350 = 0.52% | 0.00% |
| D 18–22 | 9/2,620 = 0.34% | 17/2,620 = 0.65% | 0.27% |
| D <18 | 13/1,977 = 0.66% | 43/1,977 = 2.18% | 1.01% |
| **Prop-relevant (F ≥15, D ≥18)** | 32/10,400 = **0.31%** (0.22–0.43) | 64/10,400 = **0.62%** (0.48–0.78) | — |

Back-to-back (0.33% vs 0.34% on the strict proxy), position (C 0.69%, L 1.05%, R 1.02%, D 1.13% on the mid-game proxy) and age (0.79–1.14%) show no usable effect. These proxies include game misconducts and benchings, so for injury exits they are more likely too high than too low. They can also miss an exit when a player logged heavy first-period minutes, and they cannot place the exit at a period boundary.

**Starting goalies** (936 starts): out by the end of the first period 18/936 = 1.92% (1.22–3.02); out by the 30-minute mark 28/936 = 2.99% (2.08–4.29); out before the third period 43/936 = 4.59%. Only 8/936 = 0.85% left before the third with two or fewer goals against, which is the injury-like subset; the rest are performance pulls. Back-to-back starts are not higher (4/126 vs 39/810).

---

## 5. Late DNP after a designation, and token minutes

### 5.1 Never takes the court (voided on STD and *PROT alike)

NBA rotation players (prior ≥18 min), by ESPN feed status in the latest snapshot before tip (median 1.1 h before) **[V]**:

| Status about an hour before tip | DNP | Wilson 95% |
|---|---|---|
| Not listed | 36/1,854 = 1.94% | 1.41–2.68 |
| Day-to-day, text says questionable | 7/40 = 17.5% | 8.7–32.0 |
| Day-to-day, text says probable | 0/10 | 0–27.8 |
| Listed Out, fantasy tag GTD | 1/15 = 6.7% | 1.2–29.8 |
| Listed Out | 35/40 = 87.5% | 73.9–94.5 |

Two things to take from this. A clean feed does not mean a player plays: about 1 in 50 unlisted rotation players still sat, from rest, coach's decision or scratches the feed missed. And 5 of 40 "Out" players played, so the ESPN feed is stale often enough that it should not be the only gate. The classification is keyword-based on ESPN comments, not the official report, and the questionable/probable cells are small.

NFL (§3.3): Questionable regulars were inactive 32%; regulars on the report without a game status, 5.3%.

### 5.2 Did the designation raise the covered-event rate among those who played?

NBA: listed day-to-day and played, 0/46 first-half-only exits (Jeffreys upper bound 5.3%), against 22/1,803 = 1.22% for unlisted. Minutes below half of baseline: 2/46 = 4.3% against 50/1,803 = 2.8%. **Inconclusive** at this sample size; one month of snapshots cannot resolve a 1% event. The "missed previous 1–2 team games" split in §2.2 is the best available stand-in for a recent designation (×1.46).

### 5.3 Token minutes and what *PROT does not cover [V]

| Sport | Shortfall event (player appeared after halftime or otherwise not covered) | Rate |
|---|---|---|
| NBA core starters | under 10 minutes | 43/9,551 = 0.45% |
| NBA core starters | under half of baseline minutes (includes the covered exits) | 113/9,551 = 1.18% |
| NBA core starters | last seen in Q3, no Q4 event (blowout rest plus Q3 exits; see CLA-021) | 776/9,551 = 8.1% |
| NBA ≥28-min players coming off the bench | under half of baseline minutes | 61/878 = 6.9% |
| NFL regulars | snap share <25% / <50% of baseline | 108/6,948 = 1.55% / 323/6,948 = 4.65% |
| NFL regulars | share <50% of baseline but appeared after halftime | 177/6,948 = 2.5% |

For NBA starters, almost every severe minutes collapse is a covered first-half exit (about 1.0 of the 1.18 points). For NFL regulars, fewer than half of the snap-share collapses are covered. The 8.1% "done after Q3" rate is the large uncovered risk in the NBA, and it is a blowout problem, not an injury problem.

---

## 6. Translating a rate into protection value

### 6.1 Formulas

Let `q` be the fair STD YES probability given the player takes the court, `e_u = e·(1−c)`, and `F` the *PROT contract's own pre-tip fair price. The covered event is a subset of STD losses, so

```
v_prot = q + e_u·F,  F = v_prot   =>   v_prot = q / (1 − e_u)
fair premium        π* = q·e_u / (1 − e_u)            (≈ q·e_u)
break-even ask ratio    a_prot / a_std ≤ 1 / (1 − e_u)
leg log-edge        Δ = −ln(1 − e_u) − ln(a_prot / a_std)
```

For an N-leg ticket with independent legs, assuming a fair-price leg multiplies the payout by `F` (CLA-038's working assumption, still unverified on a settled combo **[A]**):

```
P(alive, STD)  = Π q_i                 P(alive, *PROT) = Π (q_i + e_u,i)
P(full payout) = Π q_i  (unchanged)    P(reduced payout) = Π(q_i + e_u,i) − Π q_i
E[payout *PROT] / E[payout STD]  =  Π 1/(1 − e_u,i)  ×  Π (a_std,i / a_prot,i)
```

Legs on the same player share one exit event, so count that player once.

### 6.2 Value grid [V, arithmetic]

| `e_u` | Fair premium at q=0.80 / 0.85 / 0.90 / 0.95 (cents) | Payout ratio at equal multiple, N=4 / 8 / 16 / 32 | P(alive) uplift at q=0.90, N=16 / 32 |
|---|---|---|---|
| 0.30% | 0.24 / 0.26 / 0.27 / 0.29 | 1.012 / 1.024 / 1.049 / 1.101 | 1.055 / 1.112 |
| 0.50% | 0.40 / 0.43 / 0.45 / 0.48 | 1.020 / 1.041 / 1.084 / 1.174 | 1.093 / 1.194 |
| 0.95% | 0.77 / 0.82 / 0.86 / 0.91 | 1.039 / 1.079 / 1.165 / 1.357 | 1.183 / 1.399 |
| 1.25% | 1.01 / 1.08 / 1.14 / 1.20 | 1.052 / 1.106 / 1.223 / 1.496 | 1.247 / 1.555 |
| 1.75% | 1.42 / 1.51 / 1.60 / 1.69 | 1.073 / 1.152 / 1.326 / 1.759 | 1.361 / 1.852 |
| 2.00% | 1.63 / 1.73 / 1.84 / 1.94 | 1.084 / 1.175 / 1.382 / 1.909 | 1.421 / 2.020 |
| 2.50% | 2.05 / 2.18 / 2.31 / 2.44 | 1.107 / 1.225 / 1.499 / 2.248 | 1.550 / 2.403 |
| 5.00% | 4.21 / 4.47 / 4.74 / 5.00 | 1.228 / 1.507 / 2.272 / 5.162 | 2.375 / 5.642 |

Worked example from the reference module: 16 identical NBA star points legs at q=0.90 (`e` 1.07%, `c` 0.15, `e_u` 0.91%). P(alive) goes from 18.5% to 21.8%; P(full payout) stays 18.5%; 3.2% of tickets survive with one leg settled at fair price; expected payout ×1.158. At 32 legs: 3.43% → 4.74% alive, ×1.340.

### 6.3 Fair value by cell at a 90c leg, against CLA-038's screen premiums

| Cell | Shrunk `e` | `c` used | `e_u` | Fair premium | Screen premium (CLA-038) | Net per leg |
|---|---|---|---|---|---|---|
| NBA starter 32+ min, points | 1.07% | 0.15 | 0.91% | 0.83c | +3.19c | −2.36c |
| NBA starter, any tier, points | 1.11% | 0.15 | 0.94% | 0.86c | +3.19c | −2.33c |
| NBA starter back after missing 1–2 games | 1.62% | 0.15 | 1.38% | 1.26c | +3.19c | −1.93c |
| NBA bench 24–28 min | 1.95% | 0.15 | 1.66% | 1.52c | +3.19c | −1.67c |
| NBA bench 18–24 min | 3.65% | 0.15 | 3.10% | 2.88c | +3.19c | −0.31c |
| NBA bench 10–18 min | 8.47% | 0.15 | 7.20% | 6.98c | +3.19c | +3.8c |
| NFL QB regular, weeks 1–16 | 2.44% | 0.15 [A] | 2.07% | 1.91c | +1.67c | +0.24c |
| NFL RB regular | 2.09% | 0.15 [A] | 1.78% | 1.63c | +1.67c | −0.04c |
| NFL WR regular | 1.89% | 0.15 [A] | 1.61% | 1.47c | +1.67c | −0.20c |
| NFL TE regular | 1.78% | 0.15 [A] | 1.51% | 1.38c | +1.67c | −0.29c |
| NFL regular, weeks 17–18 | 6.42% | 0.15 [A] | 5.46% | 5.20c | +1.67c | +3.5c |
| NHL F 18+ min (proxy, hypothetical product) | 0.41% | 0.10 [A] | 0.37% | 0.33c | none listed | — |
| NHL starting goalie, out by 30:00 (hypothetical) | 2.99% | 0.10 [A] | 2.69% | 2.49c | none listed | — |

Reading the net column needs three cautions. The screen premiums are averages from one Dec 2 scan (NFL n=18) and CLA-038 showed most of the premium is spread, so they are not the price a parlay actually pays. The NFL cleared share is an assumption. And the positive cells (deep NBA bench, NFL Week 18) are ones where the market very likely widens the premium too, or does not list the prop at all; no paired quote for those cells exists in the repo.

### 6.4 Ticket-level break-even

Multiple ratio from a per-leg premium `d` on 90c legs is `(0.90/(0.90+d))^N`:

| Premium per leg | N=8 | N=16 | N=32 | Net payout ratio for NBA starters (`e_u` 0.94%), N=16 / 32 |
|---|---|---|---|---|
| 0.50c | 0.957 | 0.915 | 0.838 | 1.07 / 1.13 |
| 0.85c | 0.928 | 0.860 | 0.740 | 1.00 / 1.00 |
| 1.67c | 0.863 | 0.745 | 0.555 | 0.87 / 0.75 |
| 3.19c | 0.757 | 0.573 | 0.328 | 0.67 / 0.44 |

So an all-*PROT NBA starter ticket is worth buying only if the RFQ maker charges less than about 0.85c per 90c leg. CLA-038's estimate at screen pass-through was 0.39 for 32 legs using a 0.6% prior; with the measured rate it is 0.44. Same conclusion, slightly less bad.

---

## 7. Lookup table

The full table (66 cells with `k`, `n`, raw rate, Wilson bounds, shrunk rate, quality flag, plus modifiers and the cleared-share curve) is `CLA-039_scripts/cla039_lookup.json`. The cells a ticket builder will actually hit:

| Key | `e` (shrunk) | Wilson 95% | n | Quality |
|---|---|---|---|---|
| `NBA\|starter\|32+` | 1.07% | 0.66–1.21 | 4,679 | measured |
| `NBA\|starter\|28-32` | 1.12% | 0.87–1.47 | 4,768 | measured |
| `NBA\|starter\|24-28` | 1.14% | 1.00–1.76 | 3,532 | measured |
| `NBA\|starter\|18-24` | 1.13% | 0.88–1.90 | 1,938 | measured |
| `NBA\|bench\|28-32` | 1.59% | 0.76–2.55 | 716 | measured |
| `NBA\|bench\|24-28` | 1.95% | 1.39–2.58 | 2,061 | measured |
| `NBA\|bench\|18-24` | 3.65% | 3.16–4.18 | 5,141 | measured |
| `NBA\|bench\|10-18` | 8.47% | 7.77–9.26 | 5,398 | measured |
| `NFL\|QB\|regular\|wk1-16` | 2.44% | 2.06–3.91 | 1,268 | measured |
| `NFL\|RB\|regular\|wk1-16` | 2.09% | 1.38–3.49 | 773 | measured |
| `NFL\|WR\|regular\|wk1-16` | 1.89% | 1.41–2.38 | 3,002 | measured |
| `NFL\|TE\|regular\|wk1-16` | 1.78% | 0.94–2.40 | 1,126 | measured |
| `NFL\|<pos>\|regular\|wk17-18` | 6.42% | 4.90–8.36 (pooled) | 779 | measured |
| `NHL\|skater\|F 18+ min\|P1-only proxy` | 0.41% | 0.27–0.80 | 2,787 | proxy |
| `NHL\|skater\|F 15-18\|P1-only proxy` | 0.23% | 0.08–0.36 | 3,643 | proxy |
| `NHL\|skater\|D 22+ min\|P1-only proxy` | 0.32% | 0.12–0.76 | 1,350 | proxy |
| `NHL\|skater\|D 18-22\|P1-only proxy` | 0.34% | 0.18–0.65 | 2,620 | proxy |
| `NHL\|goalie\|starter\|ev_first_half_only` | 2.99% | 2.08–4.29 | 936 | measured (TOI) |

| Modifier | Shrunk multiplier | Raw | Evidence | Default |
|---|---|---|---|---|
| NBA, missed previous 1–2 team games | ×1.46 | ×1.79 | 17/856 | on |
| NBA, second night of back-to-back | ×0.80 | ×0.68 | 21/2,760 | off (selection suspected) |
| NFL, Questionable and active | ×1.36 | ×2.55 | 5/59, proxy outcome | on |
| NFL, short week | ×0.87 | ×0.56 | 7/495 | off |
| NBA position, NBA age, NFL age, NHL back-to-back, NHL age | ×1.00 | — | no between-cell variance | — |

---

## 8. Reference function spec

Implemented and self-tested in `research/claude_architect/reports/CLA-039_scripts/cla039_prot_value.py`. It is a research module: it reads only `cla039_lookup.json` and is not imported by anything in production.

```python
prot_exit_rate(sport, flags=(), use_weak=False, bound="mid", **ctx) -> dict
#   sport: "NBA" | "NFL" | "NHL"
#   ctx  : NBA  starter: bool, prior_min: float | None        (prior-10 mean minutes, as of tip)
#          NFL  pos: "QB"|"RB"|"WR"|"TE", prior_share: float | None, week: int
#          NHL  pos: "C"|"L"|"R"|"D"|"G", prior_toi_min: float, nhl_variant: "P1-only proxy" | "gone-by-midgame proxy"
#   flags: "missed_1_2" (NBA), "questionable" (NFL) applied by default; "b2b" (NBA), "short_week" (NFL) only if use_weak
#   bound: "mid" = shrunk mean, "lo"/"hi" = Wilson bounds (use "lo" for a conservative buy decision)
#   returns {e, lo, hi, cell, quality, mult, k, n}

cleared_share(sport, stat="pts", line_to_mean=0.5) -> float
#   NBA: linear interpolation of the measured curve over line/mean in [0.40, 0.75] for pts / reb / ast
#        (other stats use the pts curve); NFL 0.15 and NHL 0.10 are assumptions

prot_leg_value(q, e, c=0.0, ask_std=None, ask_prot=None) -> dict
#   e_u = e*(1-c); v_prot = q/(1-e_u); fair_premium = v_prot - q
#   with quotes: premium_paid, net_edge = fair_premium - premium_paid,
#                log_edge = ln(v_prot/ask_prot) - ln(q/ask_std), breakeven_e_u = 1 - ask_std/ask_prot

rank_prot_boosters(legs, use_weak=False, bound="mid") -> list[dict]
#   legs: dicts with sport, q, the ctx keys above, optional stat, line_to_mean, flags, ask_std, ask_prot
#   sorts by log_edge when both asks are present, otherwise by ln(v_prot/v_std)

ticket_summary(valued_legs) -> dict
#   p_alive_std, p_alive_prot, survival_uplift, p_full_payout, p_reduced_payout,
#   ev_ratio_same_multiple, multiple_ratio_from_premiums, ev_ratio_net, expected_voided_legs
```

Self-test output (illustrative asks, not live quotes):

| Leg | Cell | `e_u` | Fair premium | Premium paid | Net | Log-edge |
|---|---|---|---|---|---|---|
| NFL QB, week 18 | `NFL\|QB\|regular\|wk17-18` | 5.46% | 5.08c | 2.00c | +3.08c | +0.0336 |
| NFL RB, Questionable | `NFL\|RB\|regular\|wk1-16` ×1.36 | 2.42% | 2.13c | 1.50c | +0.63c | +0.0072 |
| NBA bench 20 min | `NBA\|bench\|18-24` | 3.29% | 2.89c | 3.00c | −0.11c | −0.0012 |
| NFL WR1 | `NFL\|WR\|regular\|wk1-16` | 1.60% | 1.47c | 1.67c | −0.20c | −0.0022 |
| NBA starter rebounds, back from 1–2 missed | `NBA\|starter\|28-32` ×1.46 | 1.12% | 1.00c | 2.00c | −1.00c | −0.0112 |
| NBA star points floor | `NBA\|starter\|32+` | 0.91% | 0.83c | 3.19c | −2.36c | −0.0257 |

Integration notes for whoever wires this in:
- The standing rule (CLA-038 §7) routes every YES leg to *PROT when available and handles trap cells by replacing the leg. Under that rule use `rank_prot_boosters` to decide **which legs to keep**, dropping the most negative log-edge first, not to switch protection off.
- Feed `prior_min` / `prior_share` from pre-tip data only. The tiers were built from games before the one being priced.
- Collapse multiple legs on one player to a single exit event before calling `ticket_summary`.
- Refresh the lookup by re-running `q10`, `q20`, `q30`, `q11`, `q40` in that order; they take a few minutes in total.

---

## 9. What this changes

1. **Protection is worth least where it is marketed.** High-minute NBA starters have the lowest covered-event rate of any cell with a listed *PROT market (about 1.1%), and the rate does not move with age, position or tier. A "protected star floor" ticket is buying 0.8–0.9c of insurance per leg.
2. **If *PROT props exist on rotation players, that is where the insurance is real** (3–8% covered-event rates), because being left on the bench for the second half counts. Whether such markets are listed and how they are quoted is not in any file I read. **[H]**
3. **NFL *PROT is close to fairly priced at the screen** for regular QBs, RBs and WRs, and the QB cell is better than CLA-038 assumed. Week 18 needs its own handling: the covered-event rate is five times normal, but so is the chance the STD price already reflects it.
4. **Do not raise the NBA rate for back-to-backs or for veterans.** The data does not support either. Raise it for a starter returning after missing one or two games.
5. **The decision still hinges on the unmeasured RFQ premium.** The break-even is now pinned down (≈0.85c per 90c NBA starter leg; ≈1.5–1.9c per NFL regular leg). CLA-038 §8's twin-quote measurement is what settles it.

---

## 10. Limits and items not verified

- **NFL and NHL rule text.** The first-half template is verified for NBA only (CLA-038 §2). NFL numbers assume the same wording and the "any play" reading of "enters the game". NHL has no listed *PROT series; its numbers describe a hypothetical product.
- **NHL is a proxy.** Ice-time collapse cannot separate injury from misconducts or benching, and cannot place the exit at a period boundary. A real answer needs the archived shift charts.
- **Designation cells are small.** NBA: one month of ESPN feed snapshots, keyword classification, 40 questionable and 10 probable rows. NFL: 87 Questionable regulars and a proxy outcome. The official NBA injury report was not used.
- **Cleared share** is measured only for NBA points, rebounds and assists against a prior-10 mean, on 195 exits. NFL and NHL values are assumptions, and bench players were not measured separately.
- **NBA detection** relies on play-by-play participation, not a lineup feed. The minutes check found no contradiction, but a player who is on court after halftime with no event and no substitution would be miscounted as an exit. Lineup changes at a quarter break are not logged, so this can only happen to someone who starts a second-half quarter, records nothing, and is still on court when it ends. The 24-minute check catches that for starters; for bench players it does not, so the bench cells may be overstated by a few tenths of a point. **[H]**
- **Cause of exit is not classified.** The rates are all-cause by design, since the rule does not require an injury. I did not separate injury from illness, ejection or coach's decision beyond the ejection count.
- **Independence across legs** is assumed in the ticket math. Same-game exits may correlate slightly (the 2 NBA games with three starter exits suggest blowout or brawl nights), which the formulas ignore.
- **Combo settlement** at fair price scaling the payout by `F` is carried over from CLA-038 and remains unverified on a settled combo.
- **Age** uses ESPN athlete files for the NBA (174 starter rows unknown) and the 2026 roster for the NFL (survivorship toward players still active).
- **Screen premiums** in §6.3 are CLA-038's Dec 2 averages; I did not re-measure them.

---

## Appendix — files and reproduction

All under `research/claude_architect/reports/CLA-039_scripts/`:

| File | Purpose |
|---|---|
| `cla039_stats.py` | Wilson, Jeffreys, empirical-Bayes shrinkage, table printer |
| `q10_nfl_first_half_exit.py` → `out_nfl.json`, `nfl_player_games.csv.gz` | NFL participation-based exit rates |
| `q11_nfl_checks_and_designation.py` → `out_nfl_checks.json` | week concentration, clustering, 2026 designation |
| `q20_nba_first_half_exit.py` → `out_nba.json`, `nba_player_games.csv.gz` | NBA exit rates, cleared share, designation |
| `q30_nhl_exit_proxy.py` → `out_nhl.json` | NHL skater proxy and goalie rates |
| `q40_build_lookup.py` → `cla039_lookup.json` | clustering checks, lookup build, value grids |
| `cla039_prot_value.py` | reference function with self-test |
| `q00_inventory.py`, `q01_inspect.py`, `q02_inspect_nba.py` | input inventory and schema probes |
| `nba_core73_ids.txt`, `nfl_regular_*_patterns.txt` | left by the first run; not used |

Run each with `python3 <path>` from the repo root. None of them opens a database, writes outside this folder, or touches a service.
