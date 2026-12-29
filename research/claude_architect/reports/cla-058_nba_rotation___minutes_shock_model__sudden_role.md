# CLA-058 — NBA Rotation & Minutes-Shock Model: Sudden Role Changes, Coach Decisions and Late Scratches

Claude Architect (Worker 6) · written Sat 2026-12-26 PT · research/spec only. No SQLite file opened, no production code edited, no daemon touched, no order placed, nothing pushed.

**Evidence tags.** [V] computed in this session from the files named. [R] reported by a repo document, not re-run. [D] arithmetic on [V]/[R] numbers. [A] assumption. [H] hypothesis, not tested. [U] could not verify.

**Tooling note.** Python and DuckDB were not available in this runner, so every number tagged [V] comes from single-line `jq` programs over JSON/JSONL files. Parquet files were not read. The extracts and the programs are in `research/claude_architect/reports/CLA-058_scripts/` (see §10).

---

## Executive summary

1. **A minutes shock is common and it is what breaks floor legs.** For rotation players averaging 24+ minutes who played their team's previous game, 13.4% of appearances (318/2,380, Wilson 95% 12.1–14.8) finish 6 or more minutes under their prior-10 average, and 2.9% finish under 60% of it. Separately, 6.7% (170/2,550) do not play at all. [V]
2. **The damage is large and concentrated in points.** On a rolling 10th-percentile floor rung, points hit 91.6% without a shock and 53.5% with one; rebounds 89.6% vs 71.5%; assists 91.2% vs 71.9%. Priced Kalshi YES legs (ask 0.80–0.97, Dec 3–25) show the same: 89.9% at normal minutes, 72.3% at 60–80% of projected minutes, 49.0% below 60%. NO legs move the other way (87.6% → 96.7% → 100%). [V]
3. **Half of all shocks are blowouts, which earlier work showed cannot be predicted pregame.** Realized causes: blowout 49%, last seen in Q3 of a close game 11%, foul trouble 9%, first-half exit 7%, lost starting spot 5%, a returning teammate 8%, unexplained 10%. [V] CLA-021 already found the closing spread adds nothing to floor hit prediction [R]; this session's forecast sample agrees.
4. **Four early-warning flags mark the part that is predictable.** Starter benched in his last game, last game cut 8+ minutes short, 50+ baseline minutes of teammates returning tonight, and the player's own first game back. In December the flagged group had a 26.2% shock rate against 9.9% unflagged. The gap was much smaller in October–November (17.6% vs 14.7%), and I chose the flags after seeing the tables, so treat the December gap as optimistic. [V]
5. **The production minutes projection misses these cases.** Against the last pre-tip forecast (median 52 minutes before tip), flagged players averaged 1.9 minutes under projection with a 23.0% shock rate (31/135); unflagged players averaged 0.3 over with 9.0% (64/713). The projection is otherwise sound: unbiased, mean absolute error 3.93 minutes against 4.20 for a plain last-10 mean. [V]
6. **A 12-feature logistic model predicts shocks out of sample, modestly.** Fitted on Oct 29–Nov 30 and scored on Dec 1–25 (1,200 player-games, 134 games): AUC 0.605 (SE 0.027), Brier 0.1016 against 0.1037 for a constant (paired difference −0.0021, game-clustered SE 0.0008). Its top tier (9% of rows) had a 27.5% shock rate against 7.8% in the bottom tier. Without lineup-time information the AUC falls to 0.574. [V]
7. **The warning does not yet show up in leg results, so it must not become a veto.** Flagged YES legs hit 90.4% at a mean ask of 87.9 (208 legs, 102 player-games); unflagged 86.1% at 87.8. By model tier there is no pattern either. Rolling-rung floors in the top risk tier were 3–4 points lower for rebounds and assists and unchanged for points. The mixture arithmetic says a top-tier points floor should lose about 4.7 points of hit rate; the data on disk can neither confirm nor exclude that. [V][D]
8. **Late scratches are a status problem, not a modelling problem.** With a clean status in the last forecast, 0.6% of 24+ minute players sat (6/948). Listed Day-To-Day: 5/21. Still Questionable: 10/15. Two timing risks are real before the report is in: the second night of a back-to-back (13.4% absent vs 5.1% on one day of rest) and a previous game cut short (18.3% absent next game). [V]
9. **Saved beat notes carry status, not role.** Of 1,059 distinct ESPN/RotoWire notes (Nov 25–Dec 19), none mention a minutes restriction, 2 mention coming off the bench, 2 mention starting. "Questionable" a day ahead is still useful: 10/72 sat, and those who played had a 24.2% shock rate (15/62, 15.2–36.2). No coaching-change record exists in the files searched. [V]
10. **Recommendation.** Ship the feature builder and scorer in shadow, test a small minutes correction for the four flags, and add log-only leg codes. Keep hard gates to status and timing. Do not haircut or block floor legs on these flags until the pre-registered leg-level test in §7 passes; at the current flow that needs roughly 80–150 more slate dates.

---

## 1. Scope and how this differs from earlier reports

**Question.** Which abrupt minutes losses can be seen coming, how much do they cost points/rebounds/assists floor legs, and what should the leg-safety layer do about it?

**Definitions used throughout.**

| Term | Definition | Known before tip? |
|---|---|---|
| `b10` | Mean minutes over the player's previous 10 games played (minimum 5) | Yes |
| Core player | `b10 ≥ 24` | Yes |
| Expected to play | Played his team's previous game (`gap = 0`), same team | Yes |
| Absence | No minutes in a team game. "First absence" = absence with `gap = 0` | Outcome |
| Shock | Played, and `minutes ≤ b10 − 6` | Outcome |
| Severe shock | Played, and `minutes ≤ 0.6 × b10` (a subset of shock for core players) | Outcome |
| Floor rung | Player's own 10th-percentile value over his previous 20 games played (`K10`, index `floor(0.1·n)` of the sorted values, at least 10 games); leg = stat ≥ K10. Kept only when K10 ≥ 4 points, ≥ 2 rebounds, ≥ 2 assists | Yes |

**What earlier reports settled, and what is new here.**

| Report | Its subject | What this report adds |
|---|---|---|
| CLA-011 | Upward role changes, usage vacancy, tail shape; no code run | Downward shocks, measured; the production projection scored against realized minutes |
| CLA-021 | Foul trouble and blowouts as realized states; spread adds nothing pregame to floor hits [R] | Share of all shocks each cause explains; non-blowout early warnings |
| CLA-023 | Back-to-back and travel fatigue effects on output | Back-to-back as an absence-timing risk (13.4% sit) with no minutes effect for those who play |
| CLA-024 | Redistribution to survivors when a teammate is out | The reverse case: teammates returning and crowding minutes |
| CLA-039 | First-half exits and DNP rates for *PROT pricing | Reused, not re-derived. This sample's first-half-exit rate (0.9%, 22/2,380) matches its 1.11% for starters [R] |

Prior negative results that bound expectations [R, quoted from CLA-011 §4 and CLA-021 §3, not re-run]: a monotone minutes-hazard model improved hazard Brier but "does not reach prices" (FBQ-114); a shock hurdle (FBQ-291) and a scratch/void wedge (FBQ-703) found no edge; fixed blowout haircuts were harmful. Finding 7 above repeats that pattern on new data.

---

## 2. Data and method

### 2.1 Files read [V]

| Source | Coverage | Use |
|---|---|---|
| `data/raw/nba_v2/summary/*.json` | 344 final games, 2026-10-20 → 2026-12-26; 9,030 box rows (7,606 with a stat line, 1,424 dressed-but-DNP) | Minutes, starter flag, points/rebounds/assists/fouls, quarter scores |
| `reports/CLA-033_scripts/pq_2026_27.jsonl` | 7,631 player-games | Fouls by quarter; time of each player's last play-by-play event |
| `reports/CLA-053_scripts/fc_rows.jsonl` | 31,760 rows from `data/predictions/nba_2026-12-*.json` | Production status, projected minutes, spread, blowout probability at each forecast time |
| `reports/CLA-053_scripts/nba_panel_box.jsonl` | 13,215 graded tracker legs, Dec 3–25 (17 slate dates) | Priced leg outcomes with ask, calibrated probability, projected and actual minutes |
| `data/raw/nba_v2/injuries/*.json` | 222 ESPN snapshots, Nov 25 → Dec 26 | Note text and status. 1,059 distinct notes parsed through Dec 19 |
| `research/availability/*.md` | 23 daily narrative logs, Dec 1–26 | Keyword counts only |
| `research/availability/snapshots/*/nba_official/*.pdf.txt` | 294 official injury-report editions, Dec 8–26 | Format inspected; not parsed (§3.9) |

Not read: any parquet (including the 2025-26 box file CLA-039 used), `data/raw/lineups/rotowire/` (18 dated folders; not inspected) [U], any SQLite file.

### 2.2 Player-game table

Built in three `jq` passes (§10): `box_full.jsonl` → `pg1.jsonl` → `pg2.jsonl`.

- The ESPN box lists about 13.1 players per team-game: those who dressed. Injured inactives are usually missing. So absences are rebuilt from each team's schedule: every team game from a player's first appearance with a team to the end of the data (or to his last game with a former team) is a row, with zero minutes when he has no box line.
- Every feature uses only earlier games. Rows need at least 5 earlier games played, so the table starts on 2026-10-29.
- Result: 6,667 rows for 429 players (5,221 played, 1,446 absent). Core, expected to play: 2,550 rows, 2,380 played.
- Teammate context (`vret`, `vnew`, `vout`, `vprev`) is computed per team-game from the other players' rows. It uses who actually played tonight, which stands in for the final injury report. That is knowable only close to tip. [A]

### 2.3 Limits to keep in mind

- One partial season: 344 games, 58 slate dates of features. October–November rows have short histories (761 of the 2,380 core rows have fewer than 10 earlier games).
- Intervals are Wilson binomial intervals on player-games. They ignore clustering by game and by player, so they are too narrow. Only the model test in §3.6 uses a game-clustered standard error.
- The four flags in §3.4–3.5 were picked after looking at full-sample tables. Only the logistic model has a clean time split.
- Priced legs are tracker rows, not placed tickets, and several legs share one player-game. Player-game counts are shown beside leg counts.
- The 2025-26 season was not usable here (its box minutes are in parquet). Ticket T9 asks for a replication.

---

## 3. Results

### 3.1 Base rates by role and minutes tier [V]

Rows: expected to play (`gap = 0`), same team. Role from the share of starts in the previous 10 games: S ≥ 70%, B < 30%, M between.

| Role, `b10` | Rows | First absence | Played | Shock (≤ b10 − 6) | Severe (≤ 0.6·b10) | +6 or more | Mean / SD of (min − b10) |
|---|---|---|---|---|---|---|---|
| S, 32+ | 907 | 55 (6.1%) | 852 | 100 (11.7%) | 14 (1.6%) | 4.7% | −0.53 / 4.76 |
| S, 28–32 | 727 | 63 (8.7%) | 664 | 82 (12.3%) | 13 (2.0%) | 13.1% | +0.45 / 5.38 |
| S, 24–28 | 446 | 31 (7.0%) | 415 | 51 (12.3%) | 16 (3.9%) | 16.4% | +0.62 / 5.64 |
| S, 18–24 | 163 | 18 (11.0%) | 145 | 15 (10.3%) | 5 (3.4%) | 26.9% | +1.63 / 6.00 |
| M, 24–28 | 158 | 12 (7.6%) | 146 | 24 (16.4%) | 11 (7.5%) | 18.5% | −0.22 / 6.82 |
| B, 28–32 | 41 | 4 (9.8%) | 37 | 11 (29.7%) | 0 | 5.4% | −1.86 / 5.55 |
| B, 24–28 | 214 | 5 (2.3%) | 209 | 40 (19.1%) | 12 (5.7%) | 12.0% | −1.08 / 5.98 |
| B, 18–24 | 777 | 47 (6.0%) | 730 | 113 (15.5%) | 64 (8.8%) | 18.6% | +0.25 / 6.43 |
| B, 10–18 | 1,074 | 173 (16.1%) | 901 | 108 (12.0%) | 113 (12.5%) | 24.6% | +1.70 / 6.73 |
| **Core (24+), all roles** | **2,550** | **170 (6.7%)** | **2,380** | **318 (13.4%)** | **70 (2.9%)** | **10.8%** | **−0.10 / 5.42** |
| Core starters | 2,080 | 149 (7.2%) | 1,931 | 233 (12.1%) | 43 (2.2%) | 10.1% | +0.05 / 5.20 |

Reading:

- Among starters at 24+ minutes the shock rate is flat across tiers (11.7–12.3%). The severe rate falls as minutes rise (3.9% → 1.6%).
- A 24+ minute player who comes off the bench is the riskiest regular: 19–30% shock.
- "First absence" is not a late-scratch rate. It includes injuries announced a day ahead. Of the 170 core first absences, 37 were dressed and 133 were not in the box at all. §3.8 isolates the true late scratch.
- Early-season rows are noisier: 17.0% shock with fewer than 10 earlier games (129/761) against 11.7% with 10–19 (162/1,384). December's rate is 11.75% (141/1,200).

### 3.2 What a shock does to floor legs [V]

**Rolling 10th-percentile rungs** (core players who played, at least 10 earlier games; 1,711 player-games, own-return rows included):

| Minutes ÷ `b10` | Points ≥ K10 | Rebounds ≥ K10 | Assists ≥ K10 |
|---|---|---|---|
| < 0.60 | 35.5% (n=31) | 41.9% (31) | 33.3% (9) |
| 0.60–0.80 | 58.5% (118) | 79.8% (109) | 74.1% (54) |
| 0.80–0.90 | 80.4% (163) | 75.0% (132) | 86.8% (76) |
| 0.90–1.10 | 91.6% (668) | 90.1% (535) | 92.4% (344) |
| ≥ 1.10 | 95.6% (388) | 95.0% (317) | 91.8% (171) |
| **No shock** | **91.6% (1,213)** | **89.6% (987)** | **91.2% (590)** |
| **Shock** | **53.5% (155; 45.7–61.2)** | **71.5% (137; 63.5–78.4)** | **71.9% (64; 59.9–81.4)** |

The same split on 25th-percentile rungs: points 80.5% → 39.9%, rebounds 80.0% → 54.6%, assists 80.8% → 53.1%.

**Priced tracker legs** (ask 0.80–0.97, projected minutes ≥ 20, points/rebounds/assists, Dec 3–25; ratio = actual ÷ projected minutes):

| Actual ÷ projected | YES legs: n (player-games) | YES hit | NO legs: n | NO hit |
|---|---|---|---|---|
| < 0.60 | 49 (25) | 49.0% (35.6–62.5) | 113 | 100% |
| 0.60–0.80 | 155 (83) | 72.3% (64.7–78.7) | 306 | 96.7% |
| 0.80–0.90 | 162 (91) | 80.2% | 329 | 94.5% |
| 0.90–1.10 | 789 (370) | 89.9% | 1,287 | 87.6% |
| ≥ 1.10 | 521 (251) | 92.7% | 871 | 80.4% |
| All | 1,676 | 87.0% (mean ask 87.7) | 2,906 | 87.7% (mean ask 88.9) |

Mean ask is 87.5–87.8 in every YES row and 88.7–89.5 in every NO row, so the ask carries no information about which state will occur.

| Market | YES hit, no shock | YES hit, shock (actual ≤ projected − 6) | Gap | NO hit, no shock | NO hit, shock |
|---|---|---|---|---|---|
| Points | 90.1% (444) | 50.0% (58) | 40 | 86.2% (893) | 97.4% (151) |
| Rebounds | 89.7% (640) | 74.1% (85) | 16 | 87.7% (867) | 95.3% (129) |
| Assists | 89.7% (397) | 69.2% (52) | 20 | 84.9% (762) | 97.1% (104) |

The two measurements agree: a shock costs a points floor about 38–40 points of hit rate and a rebounds or assists floor 16–20. I use **G = 0.39 / 0.17 / 0.20** below. A shock occurred on 11.6% of YES legs and 13.2% of NO legs.

### 3.3 Why shocks happen [V]

Each of the 318 core shocks is assigned to the first matching cause in this order.

| Cause (realized) | Shocks | Share | Mean minutes vs `b10` |
|---|---|---|---|
| Not seen after halftime (injury, ejection, coach) | 22 | 6.9% | −19.1 |
| Last event in Q3, game within 15 after three quarters | 36 | 11.3% | −10.7 |
| Regular starter came off the bench | 17 | 5.3% | −9.8 |
| Blowout (margin ≥ 15 after Q3 or ≥ 20 final) | 156 | 49.1% | −8.7 |
| Foul trouble (5+ fouls, or 2 in Q1, or 3 by half) | 30 | 9.4% | −8.6 |
| An 18+ minute teammate returned from absence | 26 | 8.2% | −9.0 |
| None of the above | 31 | 9.7% | −8.4 |

How strongly each condition is tied to a shock (labels overlap):

| Condition | Player-games | P(shock \| condition) | Share of shocks / of non-shocks carrying it |
|---|---|---|---|
| Not seen after halftime | 22 | 100% | 6.9% / 0.0% |
| Last event in Q3, close game | 44 | 81.8% | 11.3% / 0.4% |
| Lost starting spot tonight | 69 | 24.6% | 5.3% / 2.5% |
| Blowout, either side | 790 | 22.2% | 55.0% / 29.8% |
| Foul trouble | 410 | 16.1% | 20.8% / 16.7% |
| Teammate returned | 651 | 14.4% | 29.6% / 27.0% |
| Second night of back-to-back | 342 | 14.3% | 15.4% / 14.2% |

Without a blowout the shock rate is 9.0% (143/1,590) [D]. Foul trouble and a single returning teammate barely move it, which matches CLA-021's finding that fouls explain under 1% of large shortfalls [R].

Floor hit rate on the rolling rung by cause (small cells; read as direction only):

| Cause | Points | Rebounds | Assists |
|---|---|---|---|
| No shock | 92.0% (1,149) | 89.8% (939) | 91.4% (555) |
| Not seen after halftime | 2/11 | 3/9 | 1/5 |
| Last event in Q3, close game | 5/16 | 13/17 | 7/8 |
| Blowout, losing side | 24/40 (60%) | 20/31 (65%) | 12/17 |
| Blowout, winning side | 22/34 (65%) | 22/27 (81%) | 15/18 |
| Foul trouble | 8/12 | 10/14 | 2/2 |
| Lost start / teammate returned / other | 14/26 (54%) | 21/26 (81%) | 3/6 |

Early exits are the floor killers. Blowout shocks still clear a points floor about 60–65% of the time, and the losing side is worse on rebounds and assists, as CLA-021 reported [R].

### 3.4 Early-warning signals, one at a time [V]

Core players expected to play. Base: shock 13.4% (318/2,380), first absence 6.7% (170/2,550).

| Signal (known before tip) | Bin | Played | Shock rate | Mean min − b10 | Absence rate |
|---|---|---|---|---|---|
| **Trend break:** last-3 mean − `b10` | ≤ −4 | 105 | **24.8%** (17.5–33.8) | −1.9 | 11.8% |
| | −4 to −2 | 296 | 16.9% | −0.7 | 6.6% |
| | −2 to +2 | 1,416 | 12.6% | −0.2 | 6.6% |
| | ≥ +2 | 563 | 11.4% | +0.8 | 5.9% |
| **Last game** minutes − `b10` | ≤ −8 | 107 | **22.4%** (15.6–31.2) | −2.0 | **18.3%** (12.6–25.8) |
| | −8 to −4 | 307 | 16.6% | −0.7 | 5.0% |
| | −4 to +4 | 1,451 | 13.0% | −0.2 | 7.0% |
| | ≥ +4 | 515 | 10.5% | +0.9 | 3.9% |
| **Role** | Starter, started last game | 1,877 | 11.6% | +0.1 | 7.2% |
| | Starter, benched last game | 54 | **27.8%** (17.6–40.9) | −2.7 | 5.3% |
| | Mixed | 203 | 16.7% | −0.2 | 5.6% |
| | Bench | 215 | **21.4%** (16.4–27.4) | −1.5 | 2.7% |
| **Returning teammates' baseline minutes** (`vret`) | 0 | 1,562 | 12.7% | 0.0 | 6.5% |
| | 1–49 | 755 | 13.8% | −0.2 | 6.9% |
| | ≥ 50 | 63 | **25.4%** (16.3–37.3) | −1.7 | 7.4% |
| **Change in vacated minutes** vs last game | ≤ −20 | 360 | 17.8% | −0.9 | 8.9% |
| | 0 | 1,005 | 12.9% | −0.1 | 5.6% |
| | +1 to +20 | 265 | 10.2% | +0.6 | 3.3% |
| **Minutes SD, last 10** | < 5 | 1,520 | 12.3% | −0.1 | 6.3% |
| | 5–7 | 665 | 13.8% | −0.1 | 6.5% |
| | ≥ 7 | 195 | 20.0% (15.0–26.2) | +0.1 | 10.1% |
| **Rest** | Second night of back-to-back | 342 | 14.3% | +0.1 | **13.4%** (10.4–17.1) |
| | One day | 1,277 | 14.1% | −0.3 | 5.1% (4.1–6.4) |
| | Two or more | 761 | 11.7% | +0.2 | 5.9% |
| **Own return** (`gap ≥ 1`, played) | 1 game missed | 88 | 18.2% | −0.7 | n/a |
| | 2–3 | 30 | 20.0% | −1.2 | n/a |
| | 4–9 | 13 | 5/13 | −3.2 | n/a |
| `b10` level | 34+ | 360 | 15.6% | −1.4 | 5.8% |

Signals that did **not** separate shock rates: expected-margin proxy from prior scoring margins (13.5 / 11.9 / 14.5 / 13.6% across four bins), favorite vs underdog (14.2% vs 13.8%), prior fouls per 36 (13.1–13.5% below 4.5; 16.7% above, 19/114), count of earlier shocks in the last 10 (12.6 / 14.1 / 12.5 / 15.9%), a 38+ minute load in the previous game (14.4% vs 13.2%), and the size of the team's rotation in its previous game (§3.10).

Two things stand out. First, a downward trend break and a shortened last game predict *both* an absence and a shock. Second, back-to-backs predict absence only.

### 3.5 What the production projection misses [V]

Sample: each player's last forecast row before tip (median lead 0.87 hours), Dec 1–25, matched to the box by event id and name; 2,750 matched rows, 1,134 with projected minutes ≥ 24.

**Accuracy** (status "Not listed", projected ≥ 24, played; n = 942):

| Predictor of tonight's minutes | Mean absolute error |
|---|---|
| Production projected minutes (`pm`) | **3.93** |
| Last-10 mean (`b10`) | 4.20 |
| Last-3 mean | 4.36 |

Bias −0.08 minutes, residual SD 5.31. Shock rate against the projection (actual ≤ `pm` − 6): 11.9%. Severe (≤ 0.6·`pm`): 3.7%.

**Residuals by warning flag** (same population):

| Flag | n | Mean actual − projected | Shock vs projection | Severe |
|---|---|---|---|---|
| Starter, started last game | 761 | +0.05 | 11.3% | 3.0% |
| **Starter benched last game** | 24 | **−3.08** | 29.2% (7) | 16.7% (4) |
| Last game ≥ 8 below `b10` | 44 | **−2.36** | 22.7% (10) | 13.6% (6) |
| Other | 898 | +0.03 | 11.4% | 3.2% |
| **Returning teammates ≥ 50 min** | 48 | **−1.69** | 25.0% (12) | 8.3% |
| Returning teammates: none | 548 | −0.03 | 10.6% | 3.3% |
| **Own return**, 1–3 games missed | 46 | **−1.27** | 21.7% (10) | 6.5% |
| Own return, 4+ games missed | 4 | −5.60 | 2 of 4 | 1 of 4 |
| Last-3 mean ≥ 4 below `b10` | 33 | −0.90 | 15.2% | 9.1% |
| Minutes SD ≥ 7 | 90 | −0.09 | 15.6% | 5.6% |
| Second night of back-to-back | 93 | −0.21 | 12.9% | 4.3% |
| **Any of the four bold flags** | 135 | **−1.86** | **23.0%** (16.7–30.7) | 8.9% |
| None of the four | 713 | +0.33 | **9.0%** (7.1–11.3) | 2.5% |

The last two rows use the 848 of 942 rows that have a spread on file. The four-flag union covers 15.9% of them (135/848). A plain trend break is mostly absorbed by the projection already (residual −0.90); a benched starter, a shortened last game, crowding and a return are not.

**Spread and blowout fields in the forecast:**

| Cut | n | Mean residual | Shock vs projection | +6 or more |
|---|---|---|---|---|
| \|spread\| < 4 | 313 | +0.09 | 11.2% | 8.6% |
| \|spread\| 8–12 | 155 | +0.28 | 9.0% | 9.7% |
| \|spread\| ≥ 12 | 75 | −1.29 | 14.7% | 1.3% |
| Favorite by 8+ | 166 | −0.74 | 12.0% | 5.4% |
| Underdog by 8+ | 64 | +1.09 | 7.8% | 10.9% |
| Blowout probability ≥ 0.35 | 120 | −0.83 | 13.3% | 4.2% |
| Blowout probability < 0.35 | 728 | +0.12 | 10.9% | 9.3% |

Large spreads shave about a minute from favorites' means and remove the upside tail. The shock-rate difference is small (13.3% vs 10.9%), in line with CLA-021 [R].

**Stability of the flags across the two halves of the sample** (box table, shock vs `b10`):

| Flag | Oct 29–Nov 30 | Dec 1–25 |
|---|---|---|
| Starter benched last game | 3/18 | 12/36 |
| Last game ≥ 8 below `b10` | 10/51 (19.6%) | 14/56 (25.0%) |
| Returning teammates ≥ 50 | 4/16 | 12/47 (25.5%) |
| Own return | 8/54 (14.8%) | 19/77 (24.7%) |
| **Any flag** | **24/136 = 17.6%** (12.2–24.9) | **54/206 = 26.2%** (20.7–32.6) |
| **No flag** | **161/1,098 = 14.7%** | **106/1,071 = 9.9%** |
| Pooled | any 78/342 = 22.8% (18.7–27.5) | none 267/2,169 = 12.3% (11.0–13.8) |

The lift is 1.2× in the first half and 2.6× in December. Part of the difference is the noisy early-season baseline; part is that the flags were chosen with December in view. The pooled 1.9× is the fairer figure.

### 3.6 Shock model: walk-forward test [V]

**Target:** shock (played, minutes ≤ `b10` − 6). **Population:** core players expected to play, who played. **Train:** Oct 29–Nov 30 (1,180 rows, 15.0% shocks). **Test:** Dec 1–25 (1,200 rows, 11.75%). Logistic regression, 400 full-batch gradient steps, ridge 0.002. The feature list was drafted with the full-sample tables of §3.4 in view; the coefficients saw only the training window.

| # | Feature | Coefficient |
|---|---|---|
| 0 | Intercept | −2.4584 |
| 1 | Downtrend: `(b10 − last3) / 4`, clipped to ±2 | +0.3500 |
| 2 | Last-game drop: `(b10 − last) / 6`, clipped to ±2 | −0.1195 |
| 3 | Volatility: `sd10 / 4`, clipped to 0–3 | +0.2872 |
| 4 | Starter benched in last game | +0.0998 |
| 5 | Bench role (starts < 30% of last 10) | +0.5314 |
| 6 | Mixed role (30–70%) | −0.0312 |
| 7 | Returning teammates: `vret / 30`, clipped to 0–2 | +0.1693 |
| 8 | Newly absent teammates: `vnew / 30`, clipped to 0–2 | −0.0972 |
| 9 | Second night of back-to-back | +0.0794 |
| 10 | Fewer than 10 earlier games | +0.3538 |
| 11 | `(b10 − 30) / 5` | +0.1497 |
| 12 | `((b10 − 30) / 5)²` | +0.1158 |

Features 1 and 2 overlap (the last game is inside the last three), which is why feature 2 is negative once feature 1 is in.

| Metric | Train | Test (Dec) |
|---|---|---|
| Log loss, model / constant at the train rate | 0.4141 / 0.4227 | 0.3535 / 0.3663 |
| Brier, model / constant at the train rate | 0.1253 / 0.1275 | 0.1016 / 0.1047 |
| Brier, constant at the test's own rate | n/a | 0.1037 |
| Paired Brier difference vs own-rate constant | n/a | **−0.00212** (game-clustered SE 0.00084, 134 games) |
| AUC | 0.608 | **0.605** (Hanley–McNeil SE 0.027) |

Test calibration by quintile (predicted → observed): 8.6 → 7.9%, 10.3 → 8.8%, 11.6 → 11.7%, 13.4 → 11.3%, 17.6 → 19.2%. Top decile: 19.6 → 26.7% (32/120).

| Test tier | Rows | Mean predicted | Shock | Severe | Mean min − b10 |
|---|---|---|---|---|---|
| p < 0.10 | 321 | 8.9% | 7.8% (5.3–11.2) | 2.8% | +1.19 |
| 0.10–0.13 | 480 | 11.4% | 10.6% | 3.5% | +0.15 |
| 0.13–0.17 | 290 | 14.6% | 12.1% | 2.1% | −0.22 |
| p ≥ 0.17 | 109 | 19.9% | **27.5%** (20.0–36.6) | 7.3% | −2.19 |

The top tier is under-predicted (19.9% vs 27.5%), so the score ranks better than it calibrates at the top.

**Without lineup-time inputs** (features 7 and 8 removed; a T−24h version): test AUC 0.574, Brier 0.1022 vs 0.1037. Dropping the 23 short-history test rows as well: AUC 0.561, Brier 0.1007 vs 0.1015. Most of the usable signal needs to know who is back tonight.

### 3.7 Does the warning reach leg outcomes? [V]

**Rolling-rung floors on the December test rows, by model tier:**

| Tier | Points ≥ K10 | Rebounds ≥ K10 | Assists ≥ K10 |
|---|---|---|---|
| p < 0.10 | 89.2% (231) | 89.5% (190) | 89.0% (91) |
| 0.10–0.13 | 88.1% (396) | 89.6% (327) | 94.6% (186) |
| 0.13–0.17 | 87.9% (224) | 88.2% (187) | 89.6% (106) |
| p ≥ 0.17 | 89.1% (64) | 85.7% (49) | 86.2% (29) |

With the shock rates of §3.6 and the gaps of §3.2, the top tier's points floor should hit about 81% [D]. It hit 89.1% (57/64). The shortfall from expectation is about 1.6 standard errors (SE 4.9 points), so this neither confirms nor refutes the arithmetic. Rebounds and assists are 3–4 points lower in the top tier, as expected, on 49 and 29 legs. One structural reason the effect is muted: a rolling quantile rung already sits lower for a player whose minutes have been erratic.

**Priced YES legs (ask 0.80–0.97), by model tier:**

| Tier | Legs (player-games) | Shock rate | Hit | Mean ask | Hit − ask |
|---|---|---|---|---|---|
| p < 0.10 | 369 (180) | 8.9% | 84.8% | 87.7 | −2.9 |
| 0.10–0.13 | 608 (275) | 9.9% | 87.7% | 87.9 | −0.2 |
| 0.13–0.17 | 317 (142) | 11.7% | 87.1% | 87.8 | −0.7 |
| p ≥ 0.17 | 97 (45) | 21.6% | 84.5% | 87.5 | −3.0 |
| Own return | 84 (38) | 27.4% | 89.3% | 88.6 | +0.7 |

**Priced legs by the four-flag union:**

| Side | Group | Legs (player-games) | Shock vs b10 | Actual − projected min | Hit | Mean ask | Hit − ask |
|---|---|---|---|---|---|---|---|
| YES | Any flag | 208 (102) | 23.6% | −1.34 | 90.4% (85.6–93.7) | 87.9 | **+2.5** |
| YES | No flag | 1,267 (578) | 9.9% | +0.18 | 86.1% (84.1–87.9) | 87.8 | −1.7 |
| NO | Any flag | 376 (118) | 26.3% | −1.99 | 88.8% | 89.1 | −0.2 |
| NO | No flag | 1,994 (624) | 10.6% | +0.06 | 87.0% | 88.6 | −1.6 |

Flagged YES legs shocked more than twice as often and still out-hit their ask. With 102 player-games the standard error is about 3 points, so the honest reading is "no evidence of harm at the price", not "flags are good". Likely reasons [H]: the rung offered at a given ask is already lower for a player whose role is in doubt, and the market sees the same news.

By single flag (YES legs, hit vs ask): benched last game 93.1 vs 87.1 (29 legs, 18 player-games); last game cut short 93.2 vs 87.3 (59, 31); returning teammates 87.1 vs 88.0 (70, 30); own return 89.3 vs 88.6 (84, 38); trend break ≤ −4 83.6 vs 87.8 (61, 28); minutes SD ≥ 7 87.0 vs 87.4 (115, 59).

**A side observation on NO legs** [H]: in the model's two upper tiers NO legs hit 84.8% (500 legs, 155 player-games) and 83.4% (181, 57) against asks near 89. Volatile minutes cut both ways, and a player on a down-trend can snap back up. On 57 player-games the top-tier gap is about 1.2 standard errors. Logged in §5 as a code to watch, nothing more.

### 3.8 Late scratches, status and timing [V]

**Did not play, by status in the last forecast before tip** (projected minutes ≥ 24, Dec 1–25):

| Status in forecast | DNP | Wilson 95% |
|---|---|---|
| Not listed | 6 / 948 = 0.6% | 0.3–1.4 |
| Day-To-Day | 5 / 21 = 23.8% | 10.6–45.1 |
| Questionable | 10 / 15 = 66.7% | 41.7–84.8 |
| Out | 150 / 150 | n/a |

Of the 5 Questionable players who did play, 3 finished 6+ minutes under projection (mean −4.3). CLA-039 measured 1.94% DNP for unlisted players with 18+ prior minutes from the ESPN feed alone [R]; the lower figure here is for 24+ projected minutes and the forecast's merged status.

**Before the report is in**, two box-score facts raise absence risk for a core player who played the previous game:

| Condition | Absent | Comparison |
|---|---|---|
| Second night of a back-to-back | 53/395 = 13.4% (10.4–17.1) | one day of rest 5.1%; two or more 5.9% |
| Previous game ≥ 8 minutes under `b10` | 24/131 = 18.3% (12.6–25.8) | otherwise 6.0% (146/2,419) [D] |

Once the report is in, the back-to-back risk is gone: 0 of 93 unlisted players on a second night sat. So the back-to-back problem is about *when* a leg is placed, not whether.

### 3.9 Beat notes and lineup announcements in saved files [V]

**ESPN/RotoWire notes** (`data/raw/nba_v2/injuries/`): 1,059 distinct notes, Nov 25–Dec 19. Two snapshot files (one late on Dec 19, one on Dec 20) fail to parse and stopped the stream, so Dec 20–26 is not included.

| Phrase family in the note text | Notes |
|---|---|
| "questionable" | 245 |
| "coach" | 16 |
| rest / load or injury management | 15 |
| off the bench / bench role | 2 |
| will start / starting lineup | 2 |
| minutes restriction / minutes limit | 0 |

Notes joined to the player's next game within 30 hours (players with `b10 ≥ 18`; 254 joined, median lead 23 hours):

| Note says | Joined | DNP | Played | Mean min − b10 | Shock | Severe |
|---|---|---|---|---|---|---|
| Questionable | 72 | 10 (13.9%) | 62 | −1.33 | 15 (24.2%; 15.2–36.2) | 5 (8.1%) |
| Probable | 15 | 1 | 14 | +0.11 | 2 | 1 |
| Illness | 20 | 8 (40%) | 12 | −1.16 | 2 | 0 |
| Rest / management | 10 | 9 | 1 | n/a | n/a | n/a |
| Ruled out / will miss | 94 | 94 | 0 | n/a | n/a | n/a |

So a "questionable" tag a day ahead is a usable early warning even when the player is later cleared: he sits 14% of the time and, if he plays, is shocked about twice as often as the base rate. CLA-039 found this cell inconclusive on 46 rows [R]; 62 rows here point the same way with an interval that excludes the 13.4% base.

**Narrative availability logs** (`research/availability/*.md`): phrase counts across 23 files: "g league" 185, "head coach" 106, "injury management" 88, "suspension" 19, "trade pending" 15, "personal reasons" 14, "not with team" 11, "starting lineup" 7, "will start" 6, "coach's decision" 3, "return to competition reconditioning" 2, "minutes limit" 1. The "coach" lines I sampled were NFL quotes and NFL inactive lists. No "interim coach" or "coaching change" phrase appears in the four days checked (Dec 1, 16, 23, 26).

**Official injury report text**: 294 editions on disk for Dec 8–26, each with a per-player reason such as "Injury/Illness - Right Hamstring Injury Management" or "G League - Two-Way". The layout wraps reasons across lines, so it needs a real parser (ticket T5). This is the best untapped early-warning source in the repo: it carries the management and reconditioning language that the ESPN notes lack. [H]

**Conclusion.** Role language ("will start", "off the bench", "minutes restriction") is nearly absent from what is saved. The role signal has to come from box-score trend breaks and from confirmed lineups (ticket T6).

### 3.10 Rotation tightening, foul trouble, coach changes [V]

Rotation size = players with 10+ minutes in a team-game (mean 9.36).

| Group | Signal | n | Shock | Severe |
|---|---|---|---|---|
| Bench, `b10` 15–26 | **Tonight's** rotation ≥ 1 smaller than the prior-5 mean | 211 | 17.5% | **14.7%** |
| | Tonight's the same | 912 | 15.2% | 9.6% |
| | Tonight's ≥ 1 larger | 186 | 14.0% | 4.8% |
| Bench, `b10` 15–26 | **Previous game's** rotation ≥ 1 smaller | 191 | 16.2% | 11.0% |
| | Previous game's the same | 939 | 14.6% | 9.4% |
| Starters 24+ | Tonight's rotation ≥ 1 larger (a blowout marker) | 279 | 32.6% | 3.6% |
| | Tonight's ≥ 1 smaller | 288 | 4.2% | 1.0% |

A tighter rotation tonight raises a bench player's severe-shock rate by half, but last game's rotation size does not predict it (11.0% vs 9.4%). Tightening is real and not forecastable from this feature.

Foul trouble: prior foul rate does not predict shocks below 4.5 per 36; the realized foul-trouble label lifts the shock rate from 13.4% to 16.1%. Coach changes: no record on disk; the feature is specified in §4.2 but untested. [U]

---

## 4. Model specification: MSM v0 (minutes-shock model)

Status of every part: **shadow only**. Nothing here changes a served probability.

### 4.1 Outputs per player-game at decision time `t`

| Field | Meaning | Source in v0 |
|---|---|---|
| `p_abs` | P(does not play) | Status lookup (§4.4) |
| `p_shock` | P(minutes ≤ `b10` − 6 \| plays) | Logistic score (§4.3), clipped to 0.03–0.45 |
| `p_sev` | P(minutes ≤ 0.6·`b10` \| plays) | `0.22 × p_shock` (70 of 318 shocks were severe) [D] |
| `flags` | Named early-warning flags | §4.2 |
| `min_adj` | Suggested correction to projected minutes | §4.5 |
| `d_yes[market]` | Suggested change to a YES floor probability | §4.6 |

### 4.2 Features

All box features use games strictly before the target game. "Known at" is the earliest time the value is final.

| Feature | Exact definition | Known at | Tested here |
|---|---|---|---|
| `b10`, `sd10` | Mean and sample SD of minutes, previous 10 games played (min 5) | Previous game final | Yes |
| `l3`, `last` | Mean of previous 3 games played; previous game | Same | Yes |
| `trend_break` | `l3 − b10 ≤ −4` | Same | Yes |
| `prev_game_cut` | `last − b10 ≤ −8` | Same | Yes |
| `sr10`, role | Share of starts in previous 10; S ≥ 0.7, B < 0.3 | Same | Yes |
| `benched_last` | Role S and did not start the previous game | Same | Yes |
| `gap` | Consecutive team games missed immediately before this one | Same | Yes |
| `own_return` | `gap ≥ 1` and status says available | Injury report | Yes |
| `vret` | Sum of `b10` over teammates with `b10 ≥ 15`, `gap ≥ 1`, available tonight | Injury report / lineup | Yes (using who played) |
| `vnew` | Sum of `b10` over teammates with `b10 ≥ 15`, `gap = 0`, out tonight | Injury report | Yes (same caveat) |
| `crowding` | `vret ≥ 50` | Injury report | Yes |
| `b2b` | Team's previous game within 1.5 days | Schedule | Yes |
| `short_history` | Fewer than 10 earlier games played | Previous game final | Yes |
| `status_uncertain` | Status Questionable or Day-To-Day in the newest snapshot, or a "questionable" note within 30 hours | Snapshot time | Yes (small n) |
| `mgmt_reason` | Official report reason contains "Management", "Reconditioning" or "Rest" | Report edition time | No (T5) |
| `starter_tonight` | Confirmed lineup says starting / not starting | About T−30 min | No (T6) |
| `coach_tenure_games` | Games since the team's head coach changed; flag when < 10 | Manual table | No [U] |
| `spread`, `blowout_p` | From the forecast file | Forecast time | Yes; weak (§3.5) |

Deliberately excluded after testing: prior foul rate, prior-shock count, previous-game load, previous-game rotation size, expected-margin proxy.

### 4.3 Shock score

`p_shock = sigmoid(w · x)` with `w` and `x` exactly as in the table of §3.6. Refit weekly on an expanding window once 30 slate dates exist. For a player with `gap ≥ 1` (own return), v0 uses the pooled empirical rate instead of the score: 0.21 (27/131, 14.6–28.3), and 0.35 when `gap ≥ 4` (5/13; wide) [A].

### 4.4 Absence layer

| Condition at decision time | `p_abs` | Basis |
|---|---|---|
| Status clean, report in, within about an hour of tip | 0.006 | 6/948 |
| Status clean, wider population (18+ min) | 0.019 | CLA-039 [R] |
| Day-To-Day | 0.24 | 5/21 |
| Questionable within an hour of tip | 0.67 | 10/15 |
| "Questionable" note about a day ahead | 0.14 | 10/72 |
| Report not yet in, second night of back-to-back | 0.13 | 53/395 |
| Report not yet in, previous game cut short | 0.18 | 24/131 |
| Report not yet in, one or more days of rest | 0.054 | 117/2,155 |

An absence voids a standard leg at fair price rather than losing it (CLA-038/039 [R]), so `p_abs` shrinks the multiple and wastes a slot; it does not bust the ticket.

### 4.5 Minutes distribution and correction

Three-component mixture for minutes given that the player plays, fitted on the 2,380 core rows [V]:

| Component | Weight (base) | Minutes ÷ `b10`: mean (SD) | Minutes − `b10`: mean (SD) |
|---|---|---|---|
| Normal | 86.6% | 1.05 (0.14) | +1.38 (3.91) |
| Moderate shock | 10.4% | 0.73 (0.06) | −8.05 (1.65) |
| Severe shock | 2.9% | 0.46 (0.13) | −15.41 (3.90) |

Player-specific weights: `w_sev = p_sev`, `w_mod = p_shock − p_sev`, `w_norm = 1 − p_shock`.

Suggested correction to the projected minutes, for shadow testing only. Take the single most negative applicable value, do not add them [A], and apply half of it because the flags were selected on the same December data [A]:

| Flag | Raw residual (§3.5) | `min_adj` v0 (half) |
|---|---|---|
| Starter benched last game | −3.1 | −1.5 |
| Previous game cut short | −2.4 | −1.2 |
| Crowding (`vret ≥ 50`) | −1.7 | −0.8 |
| Own return, 1–3 games missed | −1.3 | −0.6 |
| Own return, 4+ games missed | −5.6 (n = 4) | −2.0 (capped) |

### 4.6 Converting shock probability into a floor-leg adjustment

Mixture identity: `P(hit) = (1 − p_shock) · h0 + p_shock · h1`, so relative to a baseline that already contains the average shock rate `p̄`:

`d_yes = −(p_shock − p̄) × G`, with `p̄ = 0.12` and `G` = 0.39 (points), 0.17 (rebounds), 0.20 (assists) from §3.2.

| Case | `p_shock` | Points | Rebounds | Assists |
|---|---|---|---|---|
| Bottom tier | 0.08 | +1.6 pp | +0.7 | +0.8 |
| Tier 0.13–0.17 | 0.13 | −0.4 | −0.2 | −0.2 |
| Top tier (observed rate) | 0.24 | −4.7 | −2.0 | −2.4 |
| Any of four flags (pooled) | 0.23 | −4.3 | −1.9 | −2.2 |

This is arithmetic, not a measured effect. §3.7 shows the data do not confirm it at the leg level, and for priced legs the sign of the observed difference is the other way. Log `d_yes`; do not apply it.

The preferred long-run route is not a post-hoc shift. It is to feed the mixture of §4.5 into the existing chain (`mean = minutes × rate`) so each component scales the stat mean by its minutes ratio, and to let calibration judge the result (ticket T3).

### 4.7 In-game triggers (for the paper cash-out work in CLA-033 and CLA-064)

| Live event | Frequency (core) | Floor hit afterwards | Use |
|---|---|---|---|
| Entered in first half, no event after halftime | 0.9% (22/2,380) | Points 2/11, rebounds 3/9 | Strongest bust signal; this is also the *PROT event |
| Last event before Q4 in a game within 15 | 1.8% (44/2,380); 82% end as shocks | Points 5/16, rebounds 13/17 | Candidate alarm at the start of Q4 |
| Blowout label (margin ≥ 15 after Q3 or ≥ 20 final) | 33% of player-games (790/2,380) | Shock 22%; points floor 60–65% when shocked | Already covered by CLA-021 checkpoints [R] |

Detection needs the substitution stream, which the 2026-27 play-by-play has. No live prop quotes exist locally [R, CLA-021], so these stay paper triggers.

---

## 5. Leg-safety adjustments

| # | Condition at decision time | Evidence | Action now | Code (log name) |
|---|---|---|---|---|
| 1 | Status Questionable or Day-To-Day | DNP 67% / 24%; 3 of 5 Questionable who played were shocked | Keep off floor tickets until upgraded. Confirm the existing pre-check already does this (not verified here) [U] | `ms_status_uncertain` |
| 2 | "Questionable" note within 30 h, later cleared | DNP 14%; shock 24.2% (15/62) vs 13.4% | Log; prefer rebounds/assists over points for this player | `ms_recent_questionable` |
| 3 | Second night of back-to-back and the report is not in | Absent 13.4% vs 5.1% | Do not place before the report; no action after it | `ms_b2b_pre_report` |
| 4 | Previous game ≥ 8 min under `b10` | Absent next game 18.3%; shock 22.4%; residual −2.4 | Hold until status is confirmed; log; shadow `min_adj` | `ms_prev_game_cut` |
| 5 | Starter benched last game | Shock 27.8% (15/54); residual −3.1 | Log; shadow `min_adj`; no veto | `ms_role_benched_last` |
| 6 | Returning teammates ≥ 50 min | Shock 25.4% (16/63); residual −1.7 | Log; shadow `min_adj`; no veto | `ms_crowding_return` |
| 7 | Own first game back | Shock 20.6% (27/131); residual −1.3 | Log; shadow `min_adj`; no veto | `ms_own_return` |
| 8 | `p_shock ≥ 0.17` | Shock 27.5% in test tier; leg effect unconfirmed | Log `d_yes`; no veto | `ms_shock_tier_high` |
| 9 | NO leg, `p_shock ≥ 0.13` | NO legs hit 84–85% at asks near 89 (212 player-games) | Log only [H] | `ms_no_volatile_minutes` |
| 10 | Large spread, foul-prone player, heavy prior load, small prior rotation | No lift (§3.4, §3.10); spread null on hits in CLA-021 [R] | No action; do not add gates | none |

Market ordering under a shock, from §3.2: rebounds and assists floors lose 16–20 points, points floors about 39. If a flagged player must be used, his rebounds or assists floor is the less exposed leg [D].

What should **not** be done on this evidence: block or haircut YES floors on rows 5–8. Flagged YES legs hit 90.4% against an 87.9 ask.

---

## 6. Schemas

`minutes_shock_features` (one row per player per target game per build):

```json
{"game_id": "401910089", "player_id": "4433218", "team": "POR", "built_at": "2026-12-03T23:10:00Z",
 "n_prior": 15, "b10": 29.6, "sd10": 3.6, "l3": 27.3, "last": 21, "sr10": 0.9, "started_last": false,
 "gap": 0, "b2b": false, "vret": 52.4, "vnew": 0.0, "vout": 31.0, "vprev": 83.4,
 "status": "Not listed", "status_at": "2026-12-03T22:45:00Z", "recent_questionable": false,
 "mgmt_reason": null, "starter_tonight": null, "coach_tenure_games": null,
 "source_last_box_game": "401910071"}
```

`minutes_shock_scores` (one row per feature row):

```json
{"game_id": "401910089", "player_id": "4433218", "model": "msm_v0", "fit_through": "2026-11-30",
 "p_abs": 0.006, "p_shock": 0.24, "p_sev": 0.053, "tier": "4_ge0.17",
 "flags": ["ms_prev_game_cut", "ms_role_benched_last", "ms_crowding_return"],
 "min_adj": -1.5, "d_yes": {"player_points": -0.047, "player_rebounds": -0.020, "player_assists": -0.024},
 "applied": false}
```

Rules: the builder must refuse to write when the newest box game on disk is older than the previous slate date. `applied` stays `false` until a gate in §7 passes.

---

## 7. Validation design and acceptance gates

**Split.** Expanding window by slate date, weekly refit, at least 30 slate dates of training. Never shuffle rows. Standard errors clustered by slate date (this report used game clusters; dates are stricter).

**Leak controls.** Box features from games strictly earlier. Status and `vret`/`vnew` from the newest snapshot at or before the decision time, never from the target box. Forecast fields from the last row at or before the decision time. Flags and thresholds frozen as written in §4.2 before the forward window opens.

| Gate | Metric | Pass | Kill |
|---|---|---|---|
| G1 minutes | Paired Brier difference on shock vs own-rate constant; AUC | Difference < 0 with a date-clustered 95% interval excluding 0 on ≥ 60 forward slate dates, and AUC ≥ 0.58 | Interval includes 0 after 90 dates |
| G2 projection | Mean absolute error of `pm + min_adj` vs `pm`; mean residual on flagged rows | Improvement ≥ 0.05 min with interval excluding 0; flagged residual within ±0.5 | No improvement after 90 dates |
| G3 leg level | Hit − ask on YES legs (ask 0.80–0.97), flagged or top tier minus the rest, clustered by player-game and date | Difference ≤ −2 pp with interval excluding 0. Only then may a code in §5 become a block or `d_yes` be applied | Interval includes 0 after 150 dates: retire the leg codes, keep the minutes correction if G2 passed |
| G4 status | DNP rate by status cell | Cells within their §4.4 intervals | Recalibrate the table |

**Power for G3** [D]. To detect a 3.4 pp hit-rate difference (the arithmetic for the flagged group) at 80% power with flagged legs about 15% of the flow: about 900 flagged player-games; for 4.7 pp, about 470. The repo holds 102 flagged player-games over 17 slate dates, about 6 per date. So G3 needs roughly 80–150 further slate dates, most of a season. G1 and G2 can be judged much sooner.

---

## 8. Tickets

| # | Ticket | Output | Acceptance |
|---|---|---|---|
| T1 | Feature builder from box files (schedule-based absences, as-of features) | `minutes_shock_features` | Reproduces 2,550 core rows, 170 first absences, 318 shocks on the files as of 2026-12-26 |
| T2 | Shadow scorer writing `minutes_shock_scores` beside the daily forecast | Scores with `applied: false` | No consumer reads it; row count equals forecast players with ≥ 5 games |
| T3 | Minutes-correction shadow test, then the mixture fed into `minutes × rate` | G2 report | G2 pass/fail with date-clustered interval |
| T4 | Log-only codes of §5 in the blow-up veto log (CLA-053 format) | Codes in the veto log | Codes present on Dec 26 replay; zero blocks |
| T5 | Parser for the 294 saved official report editions | Player, status, reason class, edition time | Hand-check 3 editions; then the shock table by reason class |
| T6 | Read `data/raw/lineups/rotowire/` and derive `starter_tonight` | Flag plus confirmation time | Replaces `benched_last` if it beats it on G1 |
| T7 | First-half-exit and Q3-exit detectors from the substitution stream | Paper triggers for CLA-033/064 | Reproduces 22 and 44 events |
| T8 | Find and quarantine the two unparseable injury snapshots (Dec 19 and Dec 20) | Clean note stream through Dec 26 | Note extract runs end to end |
| T9 | Replicate §3.1–3.6 on 2025-26 from the parquet box file, in Python | Same tables, about 3.5× the rows | Flag lifts and model AUC reported with date-clustered intervals |
| T10 | Hand-maintained coach-change table | `coach_tenure_games` | Only if T9 shows residual unexplained shocks clustering by team |

Order: T1, T2, T8, T9 first (cheap, and T9 decides how much of §3.4 survives); then T3–T6; T7 and T10 last.

---

## 9. What was not verified

- **One partial season.** Every [V] number is from 344 games. The flag lifts differ sharply between October–November and December.
- **Flag selection.** The four flags were chosen after seeing the tables that score them. The logistic test is the only split-sample result, and its feature list was also drafted with the full tables in view.
- **Unclustered intervals.** Wilson intervals treat player-games as independent.
- **Lineup-time features use hindsight.** `vret` and `vnew` come from who actually played. A live build must take them from the report, where upgrades can be late or wrong.
- **Exit detection** relies on a player's last play-by-play event. A player who stayed on court in Q4 without recording any event would be misread as a Q3 exit; 82% of those cases were shocks, so most are genuine.
- **Name joins.** Forecast and tracker rows were matched to the box by lower-cased letters of the name. Players with accented names may have dropped out; the match rate was not measured.
- **Tracker legs are not placed tickets.** No statement here is about realized profit.
- **Not parsed:** official report text, RotoWire lineup folders, notes after Dec 19, the 2025-26 season.
- **Production gates.** I did not re-read the current pre-check code, so row 1 of §5 may already be enforced.
- **Coach changes:** no data found; nothing measured.

---

## 10. Reproduction

All files are in `research/claude_architect/reports/CLA-058_scripts/`. `README.md` there holds the exact `jq` programs.

| File | Rows | Content |
|---|---|---|
| `box_full.jsonl` | 344 games | Every box line incl. dressed DNPs, fouls, quarter scores |
| `pg1.jsonl` | 6,667 | Player-game rows incl. schedule-based absences, as-of features, rolling rungs |
| `pg2.jsonl` | 6,667 | `pg1` plus teammate context (`vret`, `vnew`, `vout`, `vprev`, `nret`) |
| `pred.jsonl` | 3,242 | Played rows with `b10 ≥ 20`: model score, outcomes, rung hits |
| `fcj.jsonl` | 2,750 | Last pre-tip production forecast joined to the box row |
| `notes.jsonl` | 1,059 | Distinct ESPN/RotoWire notes, Nov 25–Dec 19 |

Source reports cited: `CLA-011_nba_breakout_minutes_tails.md`, `cla-021_nba_foul_trouble__blowout_benching___garbage_tim.md`, `cla-023_nba_back_to_back__3_in_4__altitude___travel_fati.md`, `cla-024_nba_lineup_synergy___teammate_out_usage_assist_r.md`, `cla-039_first_half_injury_exit___dnp_void_rates_by_sport.md`, `cla-053_blow_up_veto_implementation_bridge__turning_cla.md`.
