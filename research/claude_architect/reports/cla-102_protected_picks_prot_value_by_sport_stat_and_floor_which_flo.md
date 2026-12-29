# CLA-102 — Protected Picks (*PROT) Value by Sport, Stat and Floor: Which Floors Are Safest to Stack

**Author:** Claude Architect (Worker 3) · **Date:** Sat Dec 26 2026 (PT) · **Status:** research/spec/prototype only. No database opened, no production code edited, no orders or RFQs, no daemon touched, no git commit or push. Files written: this report and helper outputs under `research/claude_architect/reports/CLA-102_scripts/`.

---

## 0. Bottom line

1. **Floor depth against the player's own median decides almost everything.** Define the floor ratio ρ = rung ÷ median of the player's last 20 played games. On 14,094 NBA floor rows (3,001 player-games, 32 slates, Nov 7–Dec 25 2026) the hit rate falls from **97.7%** at ρ ≤ 0.35 to 92.7% (0.35–0.50), 84.5% (0.50–0.65), 76.5% (0.65–0.80) and 59.7% (0.80–1.00).
2. **Role is the second driver; minutes add little once role is known.** Established starters (started ≥ 80% of the window, ≥ 28 prior minutes) at ρ ≤ 0.35 hit **98.5%** (1,485/1,508, Wilson lower bound 97.7%) in points, rebounds and assists alike. Bench players at the same depth hit 90.5% (95/105).
3. **The floors named in the brief, checked directly:**
   - 10+ points is a 95% floor only when the median is 20 or more (median 20–25: 94.7%, n=266; median 25+: 135/135). At a median of 15–20 it is 84.5%.
   - 15+ points needs a median of 25+ (94.1%, n=135).
   - **20+ points is not a floor for anyone in this sample**: 76.3% even for medians of 25+ (n=135).
   - 2+ rebounds or assists needs a median of 6+ (95.9–98.5%). On a median of 4–6 it is a 90–92% leg, and that is where our Dec 21 deep-floor misses came from.
4. **A five-feature walk-forward model is calibrated at the top.** Four expanding date folds, 12,155 out-of-fold rows, 25 slates: predicted ≥ 0.97 hit 97.7% (predicted 98.4%), predicted 0.95–0.97 hit 96.6% (predicted 96.0%). Brier 0.1498 against 0.1513 for the raw last-20 frequency and 0.1713 for the base rate.
5. **The market already prices depth, and it is the better forecaster on its own.** On 2,665 real Kalshi YES legs the ask's Brier score was 0.1387 against 0.1459 for my model. Deep floors (ρ ≤ 0.65) hit within 1.5 points of their ask. Shallow floors (ρ 0.65–0.80) hit **2.7 ± 0.7 points under** their ask (n=1,060). So use the model to classify floors, and require the ask to agree: when the model said ≥ 0.90 and the ask agreed within 3 points, legs hit 94.0% (n=251); when the ask was more than 3 points lower, 88.6% (n=210).
6. **What we actually bought as "star floors" was mostly not deep.** Of 212 placed *PROT points/rebounds/assists YES legs I could match to a median (Dec 21–25), only 2 sat at ρ ≤ 0.35 and 114 (54%) sat above 0.65. Placed NBA *PROT YES legs hit 425/505 = 84.2% at a mean ask of 0.885.
7. **Protection is worth least on the safest floors.** A miss that the first-half clause could rescue (minutes collapse plus a missed line) happened on 0.33% of established-starter deep-floor rows (5/1,508), about 0.3c per 97c leg. For bench players it is 2.6–4.9%, but protection does not turn a bench floor into a safe one. In four slates of placed *PROT legs (255 player-games) the clause paid on 2 player-games (0.8%) and a DNP cancelled 3 (1.2%).
8. **NFL has no 97% floor.** The best cells are WR/TE receptions at ρ ≤ 0.25 with 7.5+ targets (97.8%, 223/228), receptions at 0.25–0.35 (95.6%), RB rushing yards at ρ ≤ 0.25 with 15+ carries (95.1%), QB passing yards at 0.35–0.50 with 30+ attempts (94.9%) and WR/TE receiving yards at ρ ≤ 0.25 (94.9%). Walk-forward by season (2023–2026, 89,713 rows): the 0.95–0.97 band hit 94.6%. A player in his first game back from an absence is a different leg: QB 14/21, WR/TE receiving yards 74.1% against 84.7%.
9. ***PROT exists only for NBA and NFL** in every file I searched (18 series). NHL, NCAAB, NCAAF and MLB legs stay standard with a `prot_unavailable` tag; their best floors are in §8.
10. **Stacking guide (§9):** stack Tier S (established starter, ρ ≤ 0.35, model ≥ 0.97, ask agrees) first, then Tier A; cap the booster block by a risk budget of Σ −ln(p) ≤ 0.22 (block survives ≥ 80%); never count ρ > 0.65, bench floors, "2+" on a median under 6, or 20+ points as floors. Promotion needs 300 graded shadow legs with at most 7 misses for Tier S (§11).

Evidence tags: **[V]** computed in this session from the files named; **[X]** exploratory count on a selected sample; **[A]** assumption; **[H]** hypothesis not tested.

---

## 1. Scope, data and method

### 1.1 Scope and standing rules

Six core sports only: NBA, NFL, NHL, NCAAB, NCAAF, MLB. Every Kalshi parlay keeps Protected Picks on, and every YES player prop is routed to its *PROT twin where one is listed. Nothing here proposes switching protection off; weak cells are handled by choosing a different leg. Dabble slips are exactly 16 legs. Stakes are in dollars.

### 1.2 Data used (no SQLite, no WAL/SHM)

| Sport | File | What it gave |
|---|---|---|
| NBA | `CLA-082_scripts/pg82.jsonl` (3,965 player-games 2026-27, strictly prior last-20 windows, start share, prior minutes, absence gap, DraftKings closing spread) | floor rows, features |
| NBA | `CLA-053_scripts/nba_panel_box.jsonl` (real Kalshi legs, last pre-tip quote, Dec 3–25) | 3,646 standard YES points/rebounds/assists legs with ask and result |
| NBA, NFL | `research/loss_autopsy/legs_all.jsonl` (placed ticket-legs with grades) | 514 unique placed NBA *PROT YES legs, 49 NFL; void reasons |
| NFL | `CLA-066_scripts/pg.jsonl` (nflverse weekly player stats 2020–2026) | 155,446 floor rows, 25,025 player-games |
| NHL | `CLA-083_scripts/nhl_pg.jsonl` (skater-games Nov 2–Dec 22 2026) | shots-on-goal floors |
| NCAAB | `CLA-083_scripts/ncaab_pg.jsonl` (player-games Nov 23–Dec 23 2026) | points/rebounds/assists floors |
| Reference | CLA-038 (rule text, screen premium), CLA-039 (first-half exit and DNP rates), CLA-037 (booster engine) | mechanics and actuarial base |

### 1.3 Session constraints

Python, DuckDB and awk were refused in this runner, so every number comes from single-line `jq` programs (including the Newton logistic fit). The prototype Python in §10 is a specification and **was never executed**. Parquet files could not be read. The session start was 8:02 PM PT; the gate file `research/live_snipe/preplacement_gate.py` was 4,060 lines when read.

### 1.4 Definitions

| Term | Exact definition |
|---|---|
| Window | the player's previous 20 games played (NBA; at least 10), previous 8 games played in the current or previous season (NFL; at least 4) |
| Median `md` | median of the stat over the window |
| Floor rung `k` | a Kalshi-style "k+" line with k ≤ `md`. NBA ladders used: points 5,10,…,35; rebounds 2,4,…,14; assists 2,4,…,12. NFL: pass yards 125–275 by 25; rush yards 20–100 by 10; receiving yards 10,15,20,25,30,40,…,100; receptions 2–8 |
| Floor ratio ρ | `k / md` |
| Role tier (NBA) | `starter28`: start share ≥ 0.8 and prior mean minutes ≥ 28; `starter_lt28`; `mixed`: start share 0.2–0.8; `bench`: under 0.2. Start share is over the window, so it is known before tip |
| Usage tier (NFL) | window mean of pass attempts (≥ 30 high, 20–30 mid), carries (≥ 15, 10–15) or targets (≥ 7.5, 5–7.5) |
| Insurable miss (NBA proxy) | line missed and minutes < 50% of prior mean and ≤ 16. CLA-039 found no true first-half exit above 24 minutes and a starter median of 9 |
| Short-minutes miss | line missed with minutes between 50% and 80% of prior mean (blowout, fouls, second-half exit). **Not covered by *PROT** |
| Usage-collapse miss (NFL proxy) | line missed and attempts/carries/targets below 40% of the window mean |

Rows are not independent (one player-game yields several rungs and stats). Cell tables show Wilson bounds on the row count, which overstate precision; model results use standard errors clustered by slate date or week.

---

## 2. What is listed, and what the placed *PROT legs did

### 2.1 Listed *PROT series [V]

A string search of the placed-leg ledger, `data/real_kalshi_combos.jsonl` and the Dec 2 scout scan found 18 protected series, all NBA or NFL:

| Sport | Series |
|---|---|
| NBA | `KXNBAPTSPROT`, `KXNBAREBPROT`, `KXNBAASTPROT`, `KXNBA3PTPROT`, `KXNBAPRAPROT`, `KXNBASTLPROT`, `KXNBABLKPROT`, `KXNBASTOCKPROT`, `KXNBA2DPROT`, `KXNBA3DPROT` |
| NFL | `KXNFLPASSYDSPROT`, `KXNFLRSHYDSPROT`, `KXNFLRECYDSPROT`, `KXNFLRECPROT`, `KXNFLPASSTDSPROT`, `KXNFLTDPROT`, `KXNFLPASSINTPROT`, `KXNFLRRYDSPROT` |
| NHL, NCAAB, NCAAF, MLB | none found. Placed NHL legs were on standard `KXNHLPTS` / `KXNHLAST` |

### 2.2 Placed NBA *PROT YES legs, unique by ticker (Dec 21, 22, 23, 25) [V]

514 unique legs on 255 player-games: 425 hit, 80 missed, 9 void. Hit rate excluding voids **84.2%** (Wilson lower bound 80.7%) at a mean ask of 0.885.

| Split | Hit / graded | Rate | Mean ask |
|---|---|---|---|
| Ask ≥ 0.95 | 51 / 51 | 100% (lower bound 93.0%) | 0.970 |
| Ask 0.90–0.95 | 158 / 187 | 84.5% | 0.921 |
| Ask 0.85–0.90 | 111 / 131 | 84.7% | 0.870 |
| Ask 0.80–0.85 | 70 / 86 | 81.4% | 0.825 |
| Ask < 0.80 | 19 / 30 | 63.3% | 0.749 |
| Rebounds | 167 / 188 | 88.8% | 0.899 |
| Threes | 86 / 99 | 86.9% | 0.872 |
| Assists | 72 / 85 | 84.7% | 0.894 |
| PRA | 27 / 35 | 77.1% | 0.883 |
| Points | 73 / 98 | 74.5% | 0.865 |

Another 20 graded legs had no recorded ask (16 hit). By rung the weak spots are plain: points 5+ went 19/28 (these are low-usage players, not stars), points 10+ went 32/41, assists 2+ went 43/55 at a 0.895 ask, while assists 4+ went 23/24 and rebounds 6+ went 15/15.

### 2.3 How deep were the floors we placed? [V]

376 unique points/rebounds/assists legs; 212 matched a prior median. The other 164 belong to games missing from the summary folder (about a quarter of games are not on disk) or to players with fewer than 8 prior games.

| Floor ratio ρ | Legs | Hit | Rate | Mean ask | Model p (§4) |
|---|---|---|---|---|---|
| ≤ 0.35 | 2 | 2 | — | 0.915 | 0.909 |
| 0.35–0.50 | 49 | 42 | 85.7% | 0.908 | 0.892 |
| 0.50–0.65 | 47 | 40 | 85.1% | 0.885 | 0.871 |
| 0.65–0.80 | 88 | 71 (1 void) | 81.6% | 0.851 | 0.791 |
| 0.80–1.00 | 20 | 16 | 80.0% | 0.844 | 0.653 |
| above median | 6 | 6 | — | 0.861 | — |

Two readings. First, **54% of matched placed legs sat above ρ 0.65**, the zone where real legs lose to their ask (§5). Second, the 0.35–0.50 legs under-hit. All seven of those misses came on Dec 21:

| Leg | Median | Result | Minutes (prior mean) | Settled as |
|---|---|---|---|---|
| J. McDaniels 2+ ast | 4 | 0 | 32 (35) | miss |
| J. Randle 2+ ast | 4 | 1 | 22 (34) | miss |
| M. Diabate 5+ pts | 10 | 3 | 21 (29) | miss |
| Z. LaVine 10+ pts | 21 | 7 | 18 (32) | miss |
| B. Lopez 2+ reb | 4.5 | 0 | 20 (24) | miss |
| D. Wade 2+ reb | 5 | 1 | 21 (26) | miss |
| T. Maxey 2+ reb | 4 | 1 | 36 (35) | miss |

Five of the seven are a "2+" rung on a median of 4–5. A ratio of 0.4–0.5 looks deep, but on small integers one quiet game is enough (§3.3). All seven settled as plain misses, so the protection clause paid on none of them. Three came with a clear minutes shortfall (Randle, Diabate, LaVine), which is the uncovered kind.

### 2.4 Voids on placed legs [V]

| Event | Player-games (of 255) | Detail |
|---|---|---|
| Protection clause paid ("protected pre-tipoff fair price") | 2 (0.8%) | Ja Morant Dec 21 (2+ rebounds, had 1); Darius Garland Dec 23 (10+ points with 2, 4+ assists with 2, 1+ threes with 0) |
| Cancelled (never took the court) | 3 (1.2%) | Garland Dec 21, Hachimura Dec 25, Kuminga Dec 25 |

Garland is the textbook case from CLA-039: scratched on Dec 21, back on Dec 23, out again before halftime. A starter who missed his previous one or two games carried a first-half exit rate of 1.99% against 1.06% there. Two triggers in 255 player-games is consistent with CLA-039's blended rates; it is far too few to re-estimate them.

Placed NFL *PROT YES legs (Dec 21 and Dec 25): 49 unique, 35 hit, 14 missed (71.4%) at a mean ask of 0.842. Too few to split.

---

## 3. NBA floors from box scores [V]

Population: every player-game with at least 10 prior games, every ladder rung at or below the prior median. All features are strictly earlier than the game.

### 3.1 By stat and floor ratio

| ρ | Points | Rebounds | Assists | All | Last-20 frequency said |
|---|---|---|---|---|---|
| ≤ 0.35 | 98.2% (n=883) | 97.2% (781) | 97.4% (265) | **97.7%** (1,929) | 94.8% |
| 0.35–0.50 | 94.3% (1,072) | 91.4% (1,154) | 92.4% (511) | **92.7%** (2,737) | 89.9% |
| 0.50–0.65 | 83.7% (947) | 84.3% (421) | 89.4% (161) | 84.5% (1,529) | 83.6% |
| 0.65–0.80 | 76.8% (1,013) | 75.8% (1,598) | 77.3% (772) | 76.5% (3,383) | 76.8% |
| 0.80–1.00 | 59.6% (1,647) | 58.8% (1,666) | 61.1% (1,203) | 59.7% (4,516) | 62.8% |

The smoothed last-20 frequency `(hits + 0.5)/(n + 1)` understates deep floors by about 3 points and overstates the shallowest by 3.

### 3.2 By role tier (the lookup a builder will use)

Full table with Wilson bounds: `CLA-102_scripts/cla102_nba_floor_lookup.json`.

| Cell (stat, ρ, role) | Hit / n | Rate | Wilson lower | Insurable misses | Short-minutes misses |
|---|---|---|---|---|---|
| Assists ≤ 0.35, starter28 | 224 / 227 | 98.7% | 96.2% | 0 | 1 |
| Points ≤ 0.35, starter28 | 767 / 779 | 98.5% | 97.3% | 3 | 4 |
| Rebounds ≤ 0.35, starter28 | 494 / 502 | 98.4% | 96.9% | 2 | 1 |
| **All three ≤ 0.35, starter28** | **1,485 / 1,508** | **98.5%** | **97.7%** | 5 | 6 |
| Rebounds ≤ 0.35, mixed | 81 / 83 | 97.6% | 91.6% | 2 | 0 |
| Rebounds ≤ 0.35, starter under 28 min | 115 / 119 | 96.6% | 91.7% | 0 | 0 |
| Points 0.35–0.50, starter28 | 596 / 622 | 95.8% | 93.9% | 1 | 12 |
| Assists 0.35–0.50, starter28 | 349 / 369 | 94.6% | 91.8% | 1 | 5 |
| Rebounds 0.35–0.50, starter28 | 560 / 605 | 92.6% | 90.2% | 5 | 5 |
| Points 0.35–0.50, bench | 147 / 159 | 92.5% | 87.3% | 3 | 8 |
| Rebounds ≤ 0.35, bench | 69 / 77 | 89.6% | 80.8% | 4 | 2 |
| Points 0.50–0.65, starter28 | 435 / 490 | 88.8% | 85.7% | 4 | 14 |
| Rebounds 0.35–0.50, bench | 175 / 203 | 86.2% | 80.8% | 7 | 8 |
| Rebounds 0.50–0.65, starter28 | 215 / 252 | 85.3% | 80.4% | 1 | 9 |
| Points 0.65–0.80, starter28 | 452 / 571 | 79.2% | 75.6% | 3 | 28 |

Minutes tier on its own (all roles): at ρ ≤ 0.35, 32+ minutes 98.5% (n=1,031), 28–32 98.3% (522), 24–28 94.7% (228), 18–24 93.9% (114). At ρ 0.35–0.50: 94.4%, 94.2%, 91.0%, 90.7%. The break is at 28 minutes, and above it more minutes do not help. In the fitted model the minutes weight is near zero once start share and depth are in (§4.2).

### 3.3 Absolute rungs by median tier

| Rung | Median tier → hit rate (n) |
|---|---|
| 10+ points | 10–15: 67.9% (710) · 15–20: 84.5% (414) · 20–25: **94.7%** (266) · 25+: **100%** (135) |
| 15+ points | 15–20: 58.7% (414) · 20–25: 85.0% (266) · 25+: **94.1%** (135) |
| 20+ points | 20–25: 62.0% (266) · 25+: 76.3% (135) |
| 25+ points | 25+: 60.0% (135) |
| 2+ rebounds | under 4: 73.6% (1,263) · 4–6: 90.5% (829) · 6–8: **95.9%** (393) · 8–10: **97.0%** (202) · 10+: **100%** (132) |
| 4+ rebounds | 4–6: 59.8% (829) · 6–8: 81.7% (393) · 8–10: 91.6% (202) · 10+: **100%** (132) |
| 6+ rebounds | 6–8: 55.7% · 8–10: 77.7% · 10+: 92.4% (132) |
| 8+ rebounds | 8–10: 57.4% · 10+: 86.4% (132) |
| 2+ assists | under 4: 68.1% (1,146) · 4–6: 91.7% (446) · 6–8: **97.0%** (200) · 8+: **98.5%** (65) |
| 4+ assists | 4–6: 65.9% · 6–8: 88.0% (200) · 8+: **96.9%** (65) |
| 6+ assists | 6–8: 64.0% · 8+: 83.1% (65) |

The 25+ median tier holds few players, so the 20+ points row is the weakest-supported line here; the model (§4.4) puts 20+ on a median of 31 at about 0.93, still not a top-tier floor.

### 3.4 Is a perfect 20-game window enough?

Established starters only. "At or below the last-20 minimum" means the player cleared the rung in all 20 games.

| ρ | Rung ≤ last-20 minimum | Rung above the minimum |
|---|---|---|
| ≤ 0.35 | 98.6% (n=1,250) | 97.7% (258) |
| 0.35–0.50 | 95.1% (776) | 93.5% (820) |
| 0.50–0.65 | 92.7% (206) | 87.2% (664) |
| 0.65–0.80 | 87.8% (98) | 79.1% (1,566) |

A 20-for-20 history adds 1–8 points, but a 20-for-20 leg at ρ 0.65–0.80 is still an 88% leg. Depth outranks streaks, as CLA-037 warned (30/30 has a 95% lower bound of 88.6%).

### 3.5 Injury status, blowout risk and minutes trend (established starters)

| Split | ρ ≤ 0.35 | 0.35–0.50 | 0.50–0.65 |
|---|---|---|---|
| Played the previous team game | 98.1% (1,566) | 93.9% (1,801) | 89.5% (948) |
| Missed the previous 1–2 games | 100% (102) | 96.8% (93) | **78.3%** (60) |
| Missed 3+ | 11/12 | 12/13 | 6/8 |
| Closing spread under 6 | 97.9% (933) | 94.0% (1,053) | 88.5% (567) |
| Spread 6–10 | 98.7% (473) | 94.2% (554) | 90.6% (286) |
| Spread 10+ | 98.5% (274) | 94.0% (300) | 85.9% (163) |
| Last-3 minutes down 4+ vs window | 61/61 | 94.4% (90) | 91.9% (37) |

- **Deep floors are blowout-proof in this sample.** A double-digit spread costs nothing at ρ ≤ 0.50. The Dec 25 blowout misses in CLA-038 §2.2 (Giannis 8+ rebounds, George 10+ points) were mid-depth floors.
- **A returning player is fine deep and fragile at mid depth** (78.3% against 89.5%, n=60), which fits a minutes restriction. [X]
- A falling minutes trend did not hurt floors.

### 3.6 What a miss looks like

| Role, ρ | Rows | Misses | Insurable | Short-minutes | Ordinary |
|---|---|---|---|---|---|
| Starter, ≤ 0.35 | 1,680 | 30 | 5 (17%) | 7 | 18 |
| Starter, 0.35–0.50 | 1,907 | 113 | 7 (6%) | 28 | 78 |
| Starter, 0.50–0.65 | 1,016 | 115 | 6 (5%) | 32 | 77 |
| Bench, ≤ 0.35 | 105 | 10 | 5 (50%) | 3 | 2 |
| Bench, 0.35–0.50 | 419 | 51 | 11 (22%) | 23 | 17 |
| Bench, 0.50–0.65 | 268 | 66 | 13 (20%) | 25 | 28 |

For starters, most misses come with normal minutes. Protection can rescue about one deep-floor miss in six and one mid-floor miss in seventeen.

---

## 4. Walk-forward NBA floor model [V]

### 4.1 Features (all known before tip)

```
z     = (md - k + 0.5) / (sd_w + 1)          # cushion in window-SD units; sd_w = population SD of the window
z2    = z * z
lsc   = ln(md + 1) - 2                        # scale of the stat
mt    = (pmin - 28) / 6                       # prior mean minutes
sr    = share of window games started (0..1)
gapi  = 1 if the player missed the team's previous game(s), else 0
lf    = clip( ln((fr + 0.5) / (nw - fr + 0.5)), -1, 4 )   # fr = window games at or above k, nw = window length
reb, ast = stat dummies (points is the base)
p     = sigmoid(w · [1, z, z2, lsc, mt, sr, gapi, lf, reb, ast])
```

### 4.2 Fit and folds

Slate dates were cut into five equal blocks. Fold B trains on all earlier blocks and predicts block B (B = 1..4). Newton steps, ridge 1.0 off the intercept, points/rebounds/assists pooled.

| Fold | Train rows | Test rows | Test dates | Weights `[1, z, z2, lsc, mt, sr, gapi, lf, reb, ast]` |
|---|---|---|---|---|
| 1 | 1,939 | 3,272 | Nov 14–Dec 2 | −0.075, 1.284, 0.170, −0.602, −0.124, 0.587, 0.014, 0.318, −0.630, −0.610 |
| 2 | 5,211 | 2,581 | Dec 3–10 | 0.035, 1.586, −0.065, −0.468, −0.003, 0.246, −0.181, 0.345, −0.482, −0.455 |
| 3 | 7,792 | 3,171 | Dec 11–16 | −0.133, 1.471, −0.033, −0.369, −0.019, 0.360, −0.359, 0.387, −0.323, −0.348 |
| **4 (frozen)** | 10,963 | 3,131 | Dec 17–25 | **−0.200, 1.297, 0.021, −0.324, −0.084, 0.450, −0.356, 0.418, −0.322, −0.277** |

Signs are stable from fold 2 on: cushion and start share help, a recent absence hurts, the minutes weight is about zero, and rebounds and assists floors are weaker than points floors at equal cushion.

### 4.3 Out-of-fold results (12,155 rows, 25 slate dates)

| Predicted band | n | Hit | Mean p | Hit − p (date-clustered SE) | Brier, model | Brier, last-20 frequency |
|---|---|---|---|---|---|---|
| ≥ 0.97 | 1,030 | 97.7% | 98.4% | −0.7 (0.5) | 0.0226 | 0.0225 |
| 0.95–0.97 | 768 | 96.6% | 96.0% | +0.6 (0.7) | 0.0328 | 0.0340 |
| 0.92–0.95 | 1,021 | 94.2% | 93.6% | +0.7 (0.8) | 0.0543 | 0.0565 |
| 0.88–0.92 | 1,075 | 90.2% | 90.1% | +0.1 (1.1) | 0.0876 | 0.0891 |
| 0.80–0.88 | 1,858 | 86.0% | 84.1% | +1.9 (0.7) | 0.1199 | 0.1226 |
| < 0.80 | 6,403 | 65.7% | 65.4% | +0.4 (0.6) | 0.2186 | 0.2200 |
| **All** | 12,155 | 78.1% | 77.5% | +0.5 (0.4) | **0.1498** | 0.1513 |

Base-rate Brier 0.1713. The model's gain over the last-20 frequency is small (−0.0015, clustered SE under 0.0005) but consistent in every fold. By fold the gap was +1.1, −0.5, −0.6, +1.9 points. By stat at p ≥ 0.95: points 97.1% vs 97.7% predicted (n=1,053), rebounds 97.2% vs 97.0% (570), assists 98.3% vs 97.0% (175). Established starters at p ≥ 0.95: 97.4% vs 97.5% (n=1,573).

The top band is slightly over-confident (98.4% predicted, 97.7% realised). **Cap any floor probability at 0.975 for planning.**

### 4.4 Worked examples from the frozen fold-4 weights

All established starters with no recent absence unless noted.

| Leg | Median, window record | Model p |
|---|---|---|
| 10+ points | 24, 20 of 20 | 0.980 |
| 10+ points, back from an absence | 24, 20 of 20 | 0.972 |
| 10+ points | 17, 18 of 20 | 0.907 |
| 15+ points | 27, 19 of 20 | 0.946 |
| 20+ points | 27, 17 of 20 | 0.836 |
| 20+ points | 31, 19 of 20 | 0.926 |
| 2+ rebounds | 4.5, 18 of 20 | 0.888 |
| 2+ rebounds | 7, 20 of 20 | 0.966 |
| 4+ rebounds | 10.5, 20 of 20 | 0.970 |
| 2+ assists | 4, 18 of 20 | 0.877 |
| 2+ assists | 7, 20 of 20 | 0.969 |
| 4+ assists | 8.5, 19 of 20 | 0.931 |
| 5+ points, bench, 20 minutes | 10, 17 of 20 | 0.855 |

---

## 5. Real Kalshi legs: does the ask already know? [V]

3,646 standard YES points/rebounds/assists legs from the forward tracker (Dec 3–25, last pre-tip quote); 2,831 matched a median and 2,665 an out-of-fold probability. These are legs the production pool looked at, not a random draw of rungs.

### 5.1 Hit rate against ask by floor ratio

| ρ | n | Hit | Mean ask | Hit − ask (date-clustered SE) |
|---|---|---|---|---|
| ≤ 0.35 | 42 | 95.2% | 0.936 | +1.6 (4.2) |
| 0.35–0.50 | 596 | 91.3% | 0.902 | +1.1 (1.5) |
| 0.50–0.65 | 485 | 85.8% | 0.857 | +0.1 (1.7) |
| **0.65–0.80** | 1,060 | 77.9% | 0.806 | **−2.7 (0.7)** |
| 0.80–1.00 | 525 | 76.4% | 0.752 | +1.2 (2.0) |
| above median | 122 | 69.7% | 0.777 | −8.1 (5.5) |
| not matched | 815 | 79.1% | 0.830 | −3.9 (1.6) |

Deep floors are fairly priced; the 0.65–0.80 band is the one place with a clear deficit. The unmatched group mixes games missing from disk with players who have fewer than 8 prior games; I could not separate the two, so "thin history under-hits" is a hypothesis. [H]

### 5.2 Model against ask

| Check | n | Hit | Model p | Ask |
|---|---|---|---|---|
| Brier, model / ask / tracker calibrated p | 2,665 | — | 0.1459 | 0.1387 / 0.1387 |
| Model ≥ 0.90, ask within 3 points or higher | 251 | **94.0%** | 0.926 | 0.935 |
| Model ≥ 0.90, ask more than 3 points lower | 210 | 88.6% | 0.938 | 0.857 |
| Model ≥ 0.92 and ask ≥ 0.92 | 137 | 95.6% | 0.943 | 0.946 |
| Model ≥ 0.95 and ask ≥ 0.95 | 23 | 95.7% | 0.961 | 0.962 |
| Model 0.95–0.97 (any ask) | 80 | 92.5% | 0.958 | 0.908 |
| Model < 0.90 but ask ≥ 0.95 | 61 | 95.1% | 0.826 | 0.960 |

The ask beats the box model as a forecaster, which is expected: it sees lineups and news. When the two disagree the truth sits about one third of the way from the ask to the model. So the model's job is to find and classify floors early, and the ask is a required second opinion:

```
p_use = min( 0.975,  0.35 * p_model + 0.65 * ask_std )     when ask_std < p_model - 0.03
p_use = min( 0.975,  p_model )                             otherwise
```

The 0.35 weight comes from two bands (0.92–0.95: 0.38; 0.95–0.97: 0.34) and is provisional. [X]

### 5.3 High asks on non-core players [X]

Among all 224 YES legs priced 0.95 or higher, 208 hit (92.9%) against a mean ask of 0.962. Split by whether the leg was a verified core floor (established starter, ρ ≤ 0.50):

| Group | Hit / n | Rate | Mean ask |
|---|---|---|---|
| Core floor, ask ≥ 0.95 | 95 / 99 | 96.0% | 0.961 |
| Everything else, ask ≥ 0.95 | 113 / 125 | 90.4% | 0.963 |

A high ask alone is not a safety certificate. The second row includes unmatched legs, and the interval is not date-clustered, so treat the 6-point gap as a lead, not a finding.

### 5.4 Injury tag on the leg (ρ ≤ 0.65)

| Tag at last pre-tip quote | n | Hit | Ask |
|---|---|---|---|
| Not listed | 1,084 | 89.1% | 0.884 |
| Day-to-day | 24 | 91.7% | 0.898 |
| Questionable | 15 | 80.0% | 0.845 |

The tagged cells are too small to price. Direction for Questionable is negative, as expected.

---

## 6. Void, DNP and exit rates, and what protection is worth

### 6.1 Rates by role and status

| Event | Cell | Rate | Source |
|---|---|---|---|
| First-half exit (what *PROT pays on) | NBA starters | 1.11% (175/15,749); 0.96% in 2026-27 | CLA-039 §2.1 |
| | NBA bench 18–24 min / 10–18 min | 3.6% / 8.5% | CLA-039 §2.1 |
| | Starter who missed the previous 1–2 games | 1.99% (17/856) | CLA-039 §2.2 |
| | NFL regulars weeks 1–16: QB / RB / WR / TE | 2.84 / 2.20 / 1.83 / 1.51% | CLA-039 §3.1 |
| | NFL regulars, week 18 | 10.7% (40/373) | CLA-039 §3.1 |
| Minutes collapse (my proxy, per player-game) | NBA starters / mixed / bench | 0.83% (11/1,323) / 5.8% (36/625) / 7.5% (79/1,053) | this report [V] |
| Short-minutes game (50–80% of prior mean) | NBA established starters | 8.4% (87/1,032); 48 of the 87 in games decided by 15+ | this report [V] |
| | Established starter back from 1–2 missed games | 15.8% (9/57), no collapse in 57 | this report [V] |
| Never takes the court (void on STD and *PROT alike) | NBA rotation player, not listed an hour before tip | 1.94% (36/1,854) | CLA-039 §5.1 |
| | Listed questionable | 17.5% (7/40) | CLA-039 §5.1 |
| | NFL regular listed Questionable | 32% (28/87) | CLA-039 §3.3 |
| Placed *PROT legs, Dec 21–25 | clause paid / cancelled | 0.8% / 1.2% of 255 player-games | §2.4 [V] |

My collapse proxy for starters (0.83%) matches CLA-039's play-by-play rate for the same season (0.96%), so the proxy is a fair stand-in.

### 6.2 Insurance value by floor

`e_u` = share of floor rows that were insurable misses. Value per leg = `e_u × F` with F the leg's fair price.

| Cell | Rows | Insurable misses | `e_u` | Value at F | Hit rate | Hit + insured |
|---|---|---|---|---|---|---|
| Established starter, ρ ≤ 0.35 | 1,508 | 5 | 0.33% | 0.3c at 97c | 98.5% | 98.8% |
| Established starter, 0.35–0.50 | 1,596 | 7 | 0.44% | 0.4c at 94c | 94.3% | 94.7% |
| Established starter, 0.50–0.65 | 870 | 5 | 0.57% | 0.5c at 88c | 88.5% | 89.1% |
| Mixed role, ρ ≤ 0.50 | 555 | 4 | 0.72% | 0.7c at 92c | 92.8% | 93.5% |
| Bench, ρ ≤ 0.35 | 105 | 5 | 4.8% | 4.3c at 90c | 90.5% | 95.2% |
| Bench, 0.35–0.50 | 419 | 11 | 2.6% | 2.3c at 87c | 87.8% | 90.5% |
| Bench, 0.50–0.65 | 268 | 13 | 4.9% | 3.9c at 80c | 75.4% | 80.2% |

- Protection is worth roughly ten times more on a bench floor than on a star floor, and the bench floor is still the worse leg after the insurance is counted (95.2% against 98.8%).
- The deeper the floor, the less there is to insure: a player who leaves early has more often already cleared a deep line (CLA-039 §2.3: 24% cleared at 0.40 of the mean for points, 43% for rebounds).
- CLA-038 measured the screen premium at about +3.2c per NBA leg, and CLA-039 put break-even near 0.85c. The deep-floor value here (0.3–0.4c) is below both. That does not change the standing rule. It means protection should never be the reason a leg is called safe, and it should not be counted against blowout or minutes risk when sizing.

**Dollar view.** A $10 ticket at 100× pays $1,000. With eight Tier S floors, protection keeps roughly 8 × 0.33% = 2.6% more tickets alive. At a 1% win chance that is about $0.26 of expected payout on the $10 stake. With eight NFL regular legs (CLA-039 `e_u` about 1.6%) it is about 13%, or $1.30.

---

## 7. NFL floors [V]

155,446 floor rows, 25,025 player-games, regular seasons 2020–2026 (2026 through week 16). The weekly file lists only players who recorded a stat, so inactive players and zero-touch games are absent; hit rates are therefore slightly flattering for fringe players and about right for regulars.

### 7.1 By market and floor ratio

| ρ | QB pass yards | RB rush yards | WR/TE rec yards | WR/TE receptions | RB receptions | RB rec yards |
|---|---|---|---|---|---|---|
| ≤ 0.25 | — | 94.6% (572) | 92.4% (9,735) | 97.8% (228) | — | 83.2% (161) |
| 0.25–0.35 | 14/14 | 91.0% (1,638) | 85.7% (9,444) | 95.2% (1,201) | 84.6% (65) | 77.4% (469) |
| 0.35–0.50 | 94.7% (1,287) | 83.4% (3,230) | 77.4% (15,040) | 88.8% (5,567) | 83.7% (559) | 67.2% (1,396) |
| 0.50–0.65 | 88.5% (3,773) | 70.6% (3,578) | 68.3% (13,229) | 81.9% (3,669) | 77.1% (446) | 59.3% (1,695) |
| 0.65–0.80 | 76.7% (4,409) | 60.8% (3,965) | 58.9% (12,850) | 71.3% (9,091) | 65.9% | 51.2% |
| 0.80–1.00 | 58.2% (5,812) | 49.3% (5,069) | 50.0% (15,464) | 55.9% (12,230) | 52.8% | 43.9% |

At the same ratio NFL floors are far weaker than NBA floors (ρ ≤ 0.35: NBA 97.7%, rush yards 91–95%, receiving yards 86–92%). Passing yards is the sturdiest yardage market; RB receiving is not a floor market at any depth.

### 7.2 Best cells with usage tier (lookup: `CLA-102_scripts/cla102_nfl_floor_lookup.json`)

| Cell | Hit / n | Rate | Wilson lower | Usage-collapse misses |
|---|---|---|---|---|
| WR/TE receptions, ρ ≤ 0.25, 7.5+ targets | 223 / 228 | 97.8% | 95.0% | 4 (1.8%) |
| WR/TE receptions, 0.25–0.35, 7.5+ targets | 1,076 / 1,125 | 95.6% | 94.3% | 30 (2.7%) |
| RB rush yards, ρ ≤ 0.25, 15+ carries | 503 / 529 | 95.1% | 92.9% | 10 (1.9%) |
| QB pass yards, 0.35–0.50, 30+ attempts | 1,123 / 1,183 | 94.9% | 93.5% | 16 (1.4%) |
| WR/TE rec yards, ρ ≤ 0.25, 7.5+ targets | 5,174 / 5,452 | 94.9% | 94.3% | 118 (2.2%) |
| RB rush yards, 0.25–0.35, 15+ carries | 953 / 1,036 | 92.0% | 90.2% | 37 (3.6%) |
| WR/TE receptions, 0.35–0.50, 7.5+ targets | 2,580 / 2,849 | 90.6% | 89.4% | 129 |
| WR/TE rec yards, ρ ≤ 0.25, 5–7.5 targets | 3,352 / 3,725 | 90.0% | 89.0% | 184 |
| WR/TE rec yards, 0.25–0.35, 7.5+ targets | 3,159 / 3,535 | 89.4% | 88.3% | 147 |
| QB pass yards, 0.50–0.65, 30+ attempts | 2,659 / 2,992 | 88.9% | 87.7% | 70 |

In concrete lines: a 70-yard median receiver's 15+ yards; an 80-yard median back's 20+ yards; a 250-yard median quarterback's 125+ yards; an 8-catch median receiver's 2+ receptions.

A third to a half of deep NFL misses arrive with a usage collapse (WR/TE receiving yards at ρ ≤ 0.25: 338 of 741). CLA-039 found fewer than half of such collapses are true first-half exits, so the insurable share is roughly 0.6–1.2% per leg, in line with its 1.5–2.4% exit rates. This is where the protection wrapper carries real value.

### 7.3 Status splits (ρ ≤ 0.50)

| Split | QB pass yards | RB rush yards | WR/TE rec yards | WR/TE receptions |
|---|---|---|---|---|
| Played the previous week (or a bye) | 95.8% (1,197) | 87.3% (4,944) | 84.7% (31,096) | 90.5% (6,399) |
| First game back after missing 2+ weeks | **66.7% (14/21)** | 81.6% (141) | **74.1%** (976) | 83.5% (158) |
| First game of the season | 86.7% (83) | 82.3% (355) | 77.6% (2,147) | 87.2% (439) |
| Weeks 17–18 | 96.3% (107) | 87.1% (488) | 84.6% (3,164) | 90.0% (638) |
| Weeks 1–16 | 94.6% (1,194) | 86.8% (4,952) | 83.9% (31,055) | 90.2% (6,358) |

Return games and Week 1 cost 3–10 points in the larger cells (the quarterback return cell is 21 rows); do not stack them. Weeks 17–18 show no drop here only because rested starters who sit out are not in the file. CLA-039's Week 18 exit rate (10.7%) still applies to anyone who dresses.

### 7.4 Walk-forward lookup by season

Predictor: the hit rate of the cell (market/position × ratio bucket × usage tier) in all earlier seasons, shrunk toward the market × ratio rate with 30 pseudo-rows. Test seasons 2023–2026, 89,713 rows, 70 weeks.

| Predicted band | n | Hit | Mean p | Hit − p (week-clustered SE) | Brier, lookup | Brier, last-8 frequency |
|---|---|---|---|---|---|---|
| ≥ 0.97 | 39 | 100% | 97.3% | — | 0.0007 | 0.0056 |
| 0.95–0.97 | 4,349 | 94.6% | 95.4% | −0.8 (0.6) | 0.0512 | 0.0541 |
| 0.92–0.95 | 536 | 92.7% | 93.7% | −1.0 (1.1) | 0.0671 | 0.0671 |
| 0.88–0.92 | 8,578 | 90.0% | 89.4% | +0.5 (0.5) | 0.0903 | 0.0943 |
| 0.80–0.88 | 11,218 | 84.4% | 83.9% | +0.5 (0.5) | 0.1314 | 0.1362 |
| < 0.80 | 64,993 | 61.9% | 61.6% | +0.3 (0.5) | 0.2263 | 0.2359 |
| **All** | 89,713 | 69.2% | 68.9% | +0.3 (0.4) | **0.1919** | 0.2000 |

Base-rate Brier 0.2132. By season the gap was +0.3, +0.8, −0.9, +1.0 points. At p ≥ 0.92: QB pass yards 93.4% vs 95.0% (n=618), RB rush yards 92.9% vs 94.6% (476), WR/TE receiving yards 94.5% vs 95.3% (3,023), receptions 95.8% vs 95.5% (807). Plan NFL top cells at **0.945**, not at their table rates. No NFL ask panel was readable here, so the market cross-check of §5 has not been done for NFL. [H]

---

## 8. NHL, NCAAB, NCAAF, MLB (no *PROT listed) [V]

These legs stay standard and carry `prot_unavailable = true`.

**NHL shots on goal** (14,901 floor rows, Nov 2–Dec 22 2026):

| Leg | Prior median SOG, ice time | Hit / n |
|---|---|---|
| 1+ SOG | 4+, 18+ min | 96.1% (98/102) |
| 1+ SOG | 3–4, 18+ min | 92.6% (636) |
| 1+ SOG | 3–4, under 18 min | 88.7% (204) |
| 1+ SOG | 2–3, 18+ min | 87.4% (1,536) |
| 2+ SOG | 4+, 18+ min | 89.2% (102) |
| 2+ SOG | 3–4, 18+ min | 77.2% (636) |

One NHL cell reaches 95%, on about a hundred rows. Skater points and goals have no floor rung.

**NCAAB** (36,995 floor rows, Division I games, last-10 window, Nov 23–Dec 23 2026), established starters:

| ρ | Points | Rebounds | Assists |
|---|---|---|---|
| ≤ 0.35 | 94.9% (1,175) | 97.1% (685) | 94.7% (169) |
| 0.35–0.50 | 89.1% (1,515) | 89.8% (1,238) | 89.3% (591) |
| 0.50–0.65 | 81.3% (1,121) | 83.6% (573) | 78.7% (235) |

College floors run 3–5 points under NBA floors at the same ratio, and only deep rebounds clear 95%.

**NCAAF:** Kalshi lists no NCAAF player-prop series (CLA-083). **MLB:** out of season, and no player-game table is on disk. Nothing to rank for either.

---

## 9. Stacking guide

### 9.1 Tiers

| Tier | Definition (all conditions) | Evidence | Plan p |
|---|---|---|---|
| **S** | NBA points, rebounds or assists; start share ≥ 0.8; prior minutes ≥ 28; ρ ≤ 0.35; model p ≥ 0.97; STD ask ≥ model − 0.03; for "2+" rungs median ≥ 6 | 1,485/1,508 = 98.5% (lower 97.7%); out-of-fold ≥ 0.97 band 97.7% | 0.975 |
| **A** | NBA points or assists, established starter, ρ 0.35–0.50; or rebounds ρ ≤ 0.35 for a starter under 28 min or a mixed-role player; model p ≥ 0.95; ask agrees | 945/991 = 95.4% (lower 93.9%); 196/202 = 97.0% | 0.955 |
| **A-NFL** | The first five cells of §7.2; played the previous week; not Week 1; QB/RB/WR/TE regular | 94.9–97.8% in sample; walk-forward 94.6% | 0.945 |
| **B** | NBA rebounds, established starter, ρ 0.35–0.50; NFL rush yards 0.25–0.35 with 15+ carries; NHL 1+ SOG with median 4+ and 18+ min; NCAAB rebounds ρ ≤ 0.35 for an established starter, where such a market is listed | 92.0–97.1% | 0.925 |
| **Not a floor** | ρ > 0.65 in any sport; any NBA bench floor; "2+" on a median under 6; 20+ points; returning NBA player at ρ > 0.50; NFL first game back or Week 1; RB receptions or receiving yards; any leg where the ask is more than 3 points under the model and the blended p falls below the tier | 59–88%; real legs at ρ 0.65–0.80 ran 2.7 points under ask | — |

Rank inside a tier by `p_use` (true hit probability), then by lower `e_u`-adjusted fragility (fewer short-minutes misses: points before rebounds at 0.35–0.50), then by payout contribution. Quote EV is the last tie-breaker.

### 9.2 What a stack costs and pays

Per-leg payout gain is 1/ask when the maker passes the ask through. Plan values:

| Legs added | Tier S (p 0.975, ask 0.97) | Tier A (0.955, 0.95) | Tier B (0.925, ask 0.925) | Shallow ρ 0.65–0.80 (0.779, ask 0.806) |
|---|---|---|---|---|
| 4 | survive 90.4%, payout ×1.13 | 83.2%, ×1.23 | 73.2%, ×1.37 | 36.8%, ×2.37 |
| 6 | 85.9%, ×1.20 | 75.9%, ×1.36 | 62.6%, ×1.60 | 22.3%, ×3.65 |
| 8 | 81.7%, ×1.28 | 69.2%, ×1.51 | 53.6%, ×1.87 | 13.6%, ×5.62 |
| 12 | 73.8%, ×1.44 | 57.5%, ×1.85 | 39.2%, ×2.55 | 5.0%, ×13.3 |
| 16 | 66.7%, ×1.63 | 47.9%, ×2.27 | 28.7%, ×3.48 | 1.8%, ×31.5 |

In dollars, on a $10 stake whose core pays 100× ($1,000):

- add 6 Tier S floors: payout about $1,201, and the booster block survives 85.9% of the time;
- add 6 Tier A floors: about $1,360 at 75.9%;
- add 6 shallow floors: about $3,647 at 22.3%, and expected value falls to 0.815 of the core alone, because those legs hit below their price.

### 9.3 Rules

1. **Risk budget.** Booster block `Σ −ln(p_use) ≤ 0.22` (block survives at least 80%). Costs per leg: S 0.025, A 0.046, A-NFL 0.057, B 0.078. That is 8 S legs, or 5 S + 2 A, or 3 S + 3 A, or 4 S + 2 A-NFL, or 4 A. For a 16-leg Dabble slip, where there is no core, use the last row of §9.2 instead.
2. **Payout test on the actual quote (a stop rule, not a selection rule).** Add a floor only if `ln(1 / ask_prot) ≥ −ln(p_use + e_u)`. With a Tier S leg at its planning value (0.975 + 0.003 insured = 0.978 alive) this passes at a *PROT ask of 0.97 or lower and fails at 0.98: a 98c leg adds 2.0% of payout for 2.2% of planned risk. With Tier A (0.959 alive) it passes at 0.95 and fails at 0.96. At CLA-038's screen premium of 2–3c many Tier S legs would fail on screen prices; the RFQ price is what counts and it is still unmeasured. If few legs pass, the block is smaller. Do not fill it with shallower floors.
3. ***PROT routing.** Every YES player prop goes to its *PROT twin when listed (BP-85 default). If no twin exists (NHL, NCAAB, unlisted player), keep the standard leg and tag `prot_unavailable`. Never route a NO leg to *PROT.
4. **Exposure cap.** If the chosen floor rung is at its exposure cap, switch to a different player in the same or a higher tier. Do not move to a tighter rung (a higher line) on the same player; one rung up is typically a full tier down (10+ → 15+ on a median of 24 goes from 0.98 to about 0.93). The same holds for ceilings: if the safer NO ceiling rung is capped, change player rather than dropping to a tighter rung.
5. **One exit event per player.** Several floors on one player share his minutes; count the player once in the risk budget at his weakest leg's p, and at most 2 floor legs per player.
6. **Per-game cap.** At most 3 floor legs from one game. Deep floors were blowout-proof here, but five of the seven deep misses on Dec 21 came in clusters by slate, and CLA-087 found same-player dependence is not zero.
7. **Small-integer guard.** "2+" rungs need a median of 6 or more; "4+" rebounds needs 10 or more; "4+" assists needs 8 or more.
8. **Status guard.** NBA: a player who missed the previous 1–2 games is allowed only at ρ ≤ 0.50; anyone tagged Questionable is out of Tier S and A. NFL: no first game back, no Week 1, and in Week 18 only teams with something to play for (CLA-039).
9. **Market agreement.** Tier S and A need the STD ask within 3 points of the model or above it. A lower ask means the market knows something; use the blended p of §5.2 and re-tier.
10. **Cross-ticket consistency.** Respect BP-87: a YES floor must not contradict a NO ceiling on the same player elsewhere on the slate, and the NO-leg gates stay as they are.
11. **Dabble.** A 16-leg slip of 97.5% legs survives 66.7%; of 95% legs 44.0%; of 92% legs 26.3%. Dabble lines sit near the median (ρ about 0.9–1.0, the 60% zone), so deep floors cannot be manufactured there; use the ratio only to rank whichever lines are offered. [A]

---

## 10. Prototype (specification; not executed in this session)

```python
# cla102_floor_rank.py  -- research prototype, never imported by production, never run here.
import math, statistics

W = [-0.200, 1.297, 0.021, -0.324, -0.084, 0.450, -0.356, 0.418, -0.322, -0.277]   # fold-4 weights, section 4.2
P_CAP, BLEND_W, AGREE = 0.975, 0.35, 0.03
PLAN_P = {"S": 0.975, "A": 0.955, "A-NFL": 0.945, "B": 0.925}
MIN_MEDIAN = {("reb", 2): 6, ("ast", 2): 6, ("reb", 4): 10, ("ast", 4): 8}

def nba_floor_features(window, k, pmin, start_share, gap, stat):
    """window: stat values of the previous <=20 games played, strictly before tip (>=10 needed)."""
    md = statistics.median(window); nw = len(window)
    sd = statistics.pstdev(window); fr = sum(v >= k for v in window)
    z = (md - k + 0.5) / (sd + 1.0)
    lf = max(-1.0, min(4.0, math.log((fr + 0.5) / (nw - fr + 0.5))))
    x = [1.0, z, z * z, math.log(md + 1.0) - 2.0, (pmin - 28.0) / 6.0, start_share,
         1.0 if gap >= 1 else 0.0, lf, float(stat == "reb"), float(stat == "ast")]
    return {"md": md, "rho": k / md if md > 0 else 9.9, "fr": fr, "nw": nw, "x": x}

def p_model(x):
    return 1.0 / (1.0 + math.exp(-sum(w * v for w, v in zip(W, x))))

def p_use(pm, ask_std):
    if ask_std is not None and ask_std < pm - AGREE:
        pm = BLEND_W * pm + (1.0 - BLEND_W) * ask_std
    return min(P_CAP, pm)

def nba_tier(f, stat, k, pmin, start_share, gap, status, pu):
    if status in ("Questionable", "Doubtful", "Out") or f["nw"] < 10 or f["rho"] > 0.65:
        return None
    if f["md"] < MIN_MEDIAN.get((stat, k), 0) or (stat == "pts" and k >= 20 and f["rho"] > 0.50):
        return None
    if gap >= 1 and f["rho"] > 0.50:
        return None
    starter28 = start_share >= 0.8 and pmin >= 28
    if starter28 and f["rho"] <= 0.35 and pu >= 0.97: return "S"
    if starter28 and stat in ("pts", "ast") and f["rho"] <= 0.50 and pu >= 0.95: return "A"
    if stat == "reb" and f["rho"] <= 0.35 and start_share >= 0.2 and pu >= 0.95: return "A"
    if starter28 and stat == "reb" and f["rho"] <= 0.50 and pu >= 0.92: return "B"
    return None

def build_booster_block(cands, budget=0.22, max_per_player=2, max_per_game=3, capped=frozenset()):
    """cands: dicts with tier, p_use, e_u, ask_prot, player, game, leg_id. Returns the chosen legs."""
    order = {"S": 0, "A": 1, "A-NFL": 2, "B": 3}
    chosen, spent, per_player, per_game, player_cost = [], 0.0, {}, {}, {}
    for c in sorted(cands, key=lambda c: (order[c["tier"]], -c["p_use"], c["ask_prot"])):
        if c["leg_id"] in capped:            # exposure cap: drop the player, never step up a rung on the same player
            per_player[c["player"]] = max_per_player
            continue
        if per_player.get(c["player"], 0) >= max_per_player or per_game.get(c["game"], 0) >= max_per_game:
            continue
        alive = min(0.999, c["p_use"] + c.get("e_u", 0.0))
        if math.log(1.0 / c["ask_prot"]) < -math.log(alive):      # payout test, rule 2
            continue
        # one exit event per player: charge only the top-up to that player's weakest chosen leg
        cost = max(0.0, -math.log(c["p_use"]) - player_cost.get(c["player"], 0.0))
        if spent + cost > budget:
            continue
        chosen.append(c); spent += cost
        player_cost[c["player"]] = player_cost.get(c["player"], 0.0) + cost
        per_player[c["player"]] = per_player.get(c["player"], 0) + 1
        per_game[c["game"]] = per_game.get(c["game"], 0) + 1
    return chosen
```

NFL uses the lookup instead of the logistic: `p_model = (h_cell + 30 * p_parent) / (n_cell + 30)` from `cla102_nfl_floor_lookup.json`, with cell = market/position × ratio bucket × usage tier and parent = market/position × ratio bucket, capped at 0.945. Wiring point when promoted: the score feeds the existing `rank_legs_for_strategy` ordering in `preplacement_gate.py` (default mode `protected_yes_star_floor`); nothing in this report changes that file.

### 10.1 Shadow-output schema

One row per candidate YES floor per slate, written before tip: `data/derived/prot_floor_shadow/floor_shadow_YYYY-MM-DD.jsonl`.

```json
{
  "schema": "cla102_floor_shadow.v1",
  "ts_utc": "2026-12-27T23:40:00Z", "slate_date": "2026-12-27", "sport": "NBA",
  "game_key": "26DEC27BOSIND", "tip_utc": "2026-12-28T00:10:00Z",
  "player": "Example Player", "player_id": "espn:0000", "team": "BOS",
  "stat": "pts", "rung": 10, "std_ticker": "KXNBAPTS-...-10", "prot_ticker": "KXNBAPTSPROT-...-10",
  "prot_available": true, "prot_unavailable_reason": null,
  "window_n": 20, "median": 24.0, "window_sd": 6.5, "window_hits": 20, "rho": 0.417,
  "prior_min": 34.1, "start_share": 1.0, "gap_games": 0, "injury_status": "Not listed",
  "role_tier": "starter28", "usage_tier": null, "closing_spread": -6.5,
  "p_model": 0.980, "ask_std": 0.965, "ask_prot": 0.985, "ask_agrees": true, "p_use": 0.975,
  "e_u": 0.0033, "tier": "S", "risk_cost": 0.0253, "payout_test_pass": false,
  "selected": false, "skip_reason": "payout_test",
  "weights_version": "cla102_fold4_2026-12-16", "lookup_version": "cla102_floor_lookup.v1",
  "grade": {"result": null, "actual": null, "minutes": null, "entered_2h": null,
            "insurable_miss": null, "short_minutes_miss": null, "kalshi_settlement": null}
}
```

Rules: every field before `grade` is frozen at write time; `grade` is filled after settlement from the box score and the Kalshi settlement text ("protected pre-tipoff fair price", "Cancelled"); rows are written for rejected candidates too, with `tier: null` and a `skip_reason`, so the "not a floor" classes can be audited.

### 10.2 Promotion criteria

| Gate | Requirement | Pass chance if true rate is… |
|---|---|---|
| Tier S live | ≥ 300 graded shadow legs over ≥ 15 slates; at most 7 misses (97.7%; Wilson lower 95.3%); mean `p_use` within 1.5 points of the hit rate; Brier no worse than the STD ask's Brier on the same legs + 0.002 | 98.5%: 0.92 · 97.5%: 0.52 · 96%: 0.09 |
| Tier A / A-NFL live | ≥ 300 graded legs over ≥ 15 slates (NFL: ≥ 6 weeks); at most 17 misses (94.3%; Wilson lower 91.1%); same calibration and Brier tests | 95.5%: 0.87 · 92%: 0.08 |
| Tier B live | ≥ 300 graded legs; Wilson lower ≥ 88%; at most 2 per ticket even after promotion | — |
| Early stop (any time) | 3 or more misses in the first 60 Tier S legs | fires 6% of the time at 98.5%, 58% at 95% |
| Demotion after promotion | rolling 200-leg hit rate under 95% for S or under 91% for A; or hit − ask below −2 points with a date-clustered interval excluding zero | — |
| Protection ledger | log every clause payment and cancellation; re-estimate `e_u` once 20 clause payments are captured (CLA-038 §8.4) | — |

Until Tier S passes, keep CLA-037's interim cap of 6 boosters per ticket.

---

## 11. Caveats and items not verified

- **One NBA season, 32 slate dates**, and about a quarter of games are missing from the summary folder. Elite-scorer cells (median 25+) rest on 135 player-games.
- **Rows are correlated.** Cell tables use Wilson bounds on rows; treat them as optimistic. Model tables use date- or week-clustered errors.
- **Insurable-miss proxy.** Minutes under half of normal and at most 16 stands in for "first half only". It matches CLA-039's rate for starters, but it is not the play-by-play flag (that file is gzip-compressed and unreadable here).
- **The ask beats the model.** The model is a classifier and an early screen, not an edge. The blend weight (0.35) is from two bands.
- **Tracker selection.** Real-leg tables cover legs the production pool examined; 815 legs had no match. §5.3 is exploratory.
- **Placed-leg match rate** was 212 of 376; the depth mix in §2.3 describes the matched 56%.
- **NFL.** Weekly stats omit inactive and zero-stat players; the ladders are my reading of listed rungs; no NFL ask panel was read; the NFL *PROT rule text is still uncaptured (CLA-038 §2.1); the usage-collapse proxy overstates the covered share.
- **RFQ pricing of *PROT** is still unmeasured (CLA-038 §8.2), so the payout test in §9.3 must run on the live quote.
- **NHL and NCAAB** tables are one season segment each; NCAAF and MLB could not be ranked.
- **No Python ran.** §10 is a specification; the numbers it encodes were computed with `jq`.
- **Other agents edit production files during a run.** Line references are to the 4,060-line gate file as read tonight.

---

## Appendix — files (all under `research/claude_architect/reports/CLA-102_scripts/`)

| File | Rows | Content |
|---|---|---|
| `nba_floor_rows.jsonl` | 14,094 | one row per NBA player-game × stat × rung at or below the prior median, with features and outcome |
| `nba_floor_oof.jsonl` | 4 + 12,155 | fold weights, then out-of-fold predictions (`p`) with all row fields |
| `cla102_nba_floor_lookup.json` | all populated cells | stat × ratio bucket × role tier: n, hits, rate, Wilson lower, insurable and short-minutes misses |
| `nfl_floor_rows.jsonl` | 155,446 | NFL floor rows 2020–2026 |
| `cla102_nfl_floor_lookup.json` | all populated cells | market/position × ratio bucket × usage tier: n, hits, rate, Wilson lower, usage-collapse misses |
| `std_yes_joined.jsonl` | 3,646 | real standard Kalshi YES legs with median, role fields and out-of-fold p |
| `prot_yes_joined.jsonl` | 376 | unique placed *PROT points/rebounds/assists YES legs with median, minutes and out-of-fold p |
| `README.md` | — | build programs and field notes |
