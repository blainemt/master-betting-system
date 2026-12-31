# CLA-899 — Walk-forward validation, pass 4: First-read target share (NFL-07)

Claude Architect, Worker 7 · written 2026-12-30 (PT) · research, specification and prototype only. No production code, database, order, RFQ, daemon or commit was touched. No result for a game on or after December 27, 2026 was opened.

Seventh brief on catalog item NFL-07 (`research/discovery/niche_micro_stats_catalog.md:45`), after CLA-133 (walk-forward), CLA-223 (prototype), CLA-318 (leg rules), CLA-412 (post-mortem), CLA-504 (cross-sport) and CLA-597 (live and sharp-market integration). It does not repeat them. It adds three tests on inputs none of them used.

Evidence labels: **[M]** measured in this run, **[C]** cited from an earlier report, **[P]** proposed and not tested.

How the numbers were produced: Python and DuckDB are refused in this runner, so every [M] number was printed by an inline `jq` program. The programs and extracts are in `research/claude_architect/reports/CLA-899_scripts/`. The Python file there is a specification and was not executed.

---

## 0. Verdict

**Nothing is promoted. Stake effect of this brief: $0.00. No ticket, rung, Protected setting or Dabble slip changes.**

| Item | Tested on | Result | Verdict |
|---|---|---|---|
| Charted first-read share (FTN `read_thrown`) | Not on disk, as in every earlier brief | Untested | **REJECT for live use; stays in shadow** |
| QB-specific "pair share" (the receiver's target share in games started by today's quarterback) | 9,363 WR/TE player-games, 2022–26 | Adds +0.4 points of R² beyond 8- and 16-game share. The pre-registered bar is 1 to 2 points [C: CLA-133 §10]. Floors, 90%+ legs and NO ceilings do not move | **REJECT** as a probability input or selector |
| Scripted-opening, early-down and first-quarter target share (new ESPN play-level twins) | 567 player-games, 2026 weeks 9–16 | +0.6 to +0.9 points of R², t 2.2 to 2.7, unstable across halves of the sample. Floors null | **REJECT** as a selector; keep as a prior for the charted-data job |
| First shared game with today's starter (`NEW_PAIR`), YES 75+ and 100+ receiving-yards breakouts | 85 and 89 legs, 2022–26 | Hit 17.6% against a rated 38.4%, and 7.9% against 20.4%. Same size in 2022–23 and 2024–26, and inside every team-total band. Walk-forward Brier gain t 2.29 and 1.84 | **SHADOW veto.** Below the forward t ≥ 3.0 bar, and measured against a research model, not a price |
| `NEW_PAIR` on 80 / 85 / 90% floors | 292 / 247 / 126 legs | −0.9 / −1.3 / −2.1 points, |z| under 0.8, sign flips between periods | **REJECT**: no floor veto |
| No game for this team in its last 16 (`NEW_TEAM_DEBUT`) on floors | 51 / 41 / 17 legs | −9.6 / −12.7 / −9.9 points, z −2.0 at best | **Shadow audit status only** (too few legs) |
| Receiver favoured by today's starter (`PAIR_FAV`) on YES 75+ breakouts | 302 legs | +7.5 points, z 2.67, positive in 5 of 5 seasons, walk-forward t 2.13 | **Shadow lead** |
| NO ceilings rated 90%+ | 3,581 and 6,291 legs | Every group within ±2.3 points, |z| under 1.7 | **REJECT** |
| Tail-total and spread boosters in new-starter games | 1,589 games, 2021–26 | 28 cells, largest |z| 1.60 | **REJECT** |

The short version: the share stat still earns nothing on 90%+ legs or protected floors. The one effect that survives is about the quarterback, as CLA-597 found, and this pass sharpens it. It is confined to the first game a receiver plays with a starter, it is gone by the second game, and it works through yards per target rather than through target share.

---

## 1. What is new relative to the earlier NFL-07 briefs

| Brief | What it established | What CLA-899 adds |
|---|---|---|
| CLA-133 | `read_thrown` unavailable; eight weekly-box twins add nothing beyond target share; fidelity bar of 1–2 points of R² | Two new twin families measured against that bar: QB-specific pair share and ESPN situational shares |
| CLA-223 | Band lookup loses to the receiver model | — |
| CLA-318 | Share level, stability, trend and tree rank null at 80/85/90; third-option WR −3 points (shadow) | Pair-share groups on the same floor panel (null) |
| CLA-412 | Placed misses are volume and sub-85c price; zero ticket rescues | The December placed ledger re-tagged with the new flags: zero legs affected |
| CLA-504 | Cross-sport usage rank null | — |
| CLA-597 | Breakouts fall after a starter change (25% vs 38.5%); "the effect is the change itself" | The change flag split into first shared game and familiar starter; dose-response by games together; team-total bands; mechanism (share, volume, yards per target); three clusterings; a tail-total and spread test |

Housekeeping finding [M]: several extracts the earlier briefs relied on are no longer on disk (`CLA-133_scripts/fr.jsonl`, `CLA-066_scripts/pg.jsonl`, `CLA-081_scripts/feat.jsonl` and `preds.jsonl`, `CLA-318_scripts/pp2.jsonl`, `CLA-412_scripts/legs_mech.jsonl`). The panel survives only as `CLA-597_scripts/jn.jsonl`. I copied it, `tg.jsonl` and `CLA-593_scripts/plays_pre27.jsonl` into this brief's folder (`in_*.jsonl`) so the work can be re-run.

---

## 2. Data, timing guards and the holdout

| Source | Use | Coverage |
|---|---|---|
| `in_jn597.jsonl` (copy of CLA-597 `jn.jsonl`) | WR/TE player-games with the CLA-081 walk-forward probability `p` (each test season fitted on earlier seasons), outcomes for floors and breakouts, 8-game share `ts`, strict tree rank `rk8`, closing implied team total `itt` | 9,363 rows, 2022 to 2026 week 16 (four games) |
| `in_tg597.jsonl` | Team-games with the starting quarterback id | 2021–26 |
| `wk.jsonl` (built here) | nflverse weekly rows: targets, receptions, yards per player-game, all positions with a target plus zero-target WR/TE rows | 2021–26; the 2026 file is the December 26 guardian backfill |
| `snaps.jsonl`, `b0_targets.jsonl` (built here) | ESPN play-by-play: 10,006 scrimmage snaps with down, distance and team snap index; 4,886 classified targets joined to them (100% matched) | 81 games of 2026 kicking off before 2026-12-27 08:00 UTC |
| `g.jsonl` (built here) | nflverse game table: closing spread and total, final score, starters | 1,845 games, 2020 to 2026-12-26 |
| `research/loss_autopsy/legs_all.jsonl` | Placed Kalshi NFL receiving legs | 173 unique legs, Dec 14–26 |

**Baseline.** The comparison is against the CLA-081 research model, not against Kalshi prices. No pre-game quote history exists for unplaced NFL receiving legs: `data/raw/weekend_football/` holds one snapshot (December 26), and the forward tracker has no receiving rows [C: CLA-412]. Earlier briefs found the Kalshi mid to be the calibrated leg probability [C: CLA-261, CLA-274]. A gap against the model shows where the model is wrong. It does not show that a price is wrong.

**Baseline calibration [M].** On all rows the model is level, which is what makes group gaps readable.

| Leg class | Legs | Hit | Model | Gap | z | Brier |
|---|---:|---:|---:|---:|---:|---:|
| Floor rated 80%+ | 5,211 | 85.2% | 84.7% | +0.5 | 1.03 | 0.125 |
| Floor rated 85%+ | 4,532 | 89.1% | 88.7% | +0.4 | 0.76 | 0.096 |
| Floor rated 90%+ | 2,466 | 92.7% | 92.7% | +0.0 | 0.08 | 0.068 |
| YES 75+ yards, rated 0.30+ | 1,780 | 41.3% | 40.1% | +1.2 | 1.07 | 0.236 |
| YES 100+ yards, rated 0.15+ | 1,870 | 22.1% | 21.9% | +0.2 | 0.21 | 0.169 |
| NO 75+ yards, NO rated 0.90+ | 3,581 | 94.0% | 94.3% | −0.4 | −0.99 | 0.056 |
| NO 100+ yards, NO rated 0.90+ | 6,291 | 96.6% | 96.8% | −0.1 | −0.53 | 0.032 |

**Timing guards.**

- Every pair-share field uses the team's 16 games strictly before the game scored.
- Group thresholds (±0.03, at least 2 games on each side) were fixed before any outcome table was printed.
- Walk-forward folds are chronological by season: offsets for test season S are estimated on seasons before S.
- ESPN twins for week w use only ESPN games with week below w.
- One input is not strictly prior: today's starter is the realised starter from nflverse, the same caveat as CLA-597. Starters are announced before kickoff in almost all cases. An in-game replacement is not flagged. The live definition in §7 uses the announced starter only.

**Holdout.** ESPN files were filtered on kickoff time inside the extraction program, so no play from a sealed game was written. `data/raw/nfl_games.csv` was last modified on December 30 and so contains sealed results; it was filtered on game day before 2026-12-27 in the same pass that read it (latest game kept: 2026-12-26). Placed legs were filtered on the ticker date token.

**Measures.** Gap = hit rate − mean model probability, in points. z = Σ(y − p) ÷ √Σ(week sums)², clustered on season-week. Brier = mean (p − y)². Fidelity = added R² when a field joins the 8-game share in predicting the receiver's realised share of team targets that day, with an ordinary (unclustered) t.

**Scope.** NFL only. The stat does not exist for NBA, NHL, NCAAB or MLB and has no charted source for NCAAF. No other sport appears.

---

## 3. Feature definitions (exact)

### 3.1 Pair-share fields

For receiver `i` on team `T` in game `g` with starting quarterback `q`:

- `W16` = team `T`'s 16 games strictly before `g`, current or previous seasons.
- `H` = the games in `W16` in which `i` has a weekly row for `T`.
- `nq`, `no` = games in `H` started by `q`, and by anyone else.
- `ps` (pair share) = Σ targets to `i` ÷ Σ team targets over the `nq` games. Null if `nq = 0`.
- `po` (other share) = the same over the `no` games. Null if `no = 0`.
- `t16` = the same over all of `H`. Null if `H` is empty.
- `tilt = ps − po`, defined when `nq ≥ 2` and `no ≥ 2`.

This is the closest free stand-in for a first-read share that the earlier briefs had not tried: read order belongs to a quarterback and a scheme, so a share measured only in that quarterback's games should carry it if a box score can.

### 3.2 Groups

| Group | Rule | Player-games |
|---|---|---:|
| `NEW_TEAM_DEBUT` | `t16` null: no game for this team in its last 16 (new arrival, or back from a long absence) | 178 |
| `NEW_PAIR` | `nq = 0` and `t16` present: has team history, none with today's starter | 654 |
| `PAIR_FAV` | `nq ≥ 2`, `no ≥ 2`, `tilt > +0.03` | part of 3,432 mixed |
| `PAIR_UNF` | `nq ≥ 2`, `no ≥ 2`, `tilt < −0.03` | part of 3,432 mixed |
| `PAIR_NEU` | `nq ≥ 2`, `no ≥ 2`, `|tilt| ≤ 0.03` | part of 3,432 mixed |
| `SAME` | `no < 2` and `nq ≥ 4`: one starter throughout | 4,101 |
| `THIN` | everything else | 998 |

`NEW_PAIR` rows come from 260 of 2,628 team-games (9.9%).

### 3.3 ESPN situational twins

Over a team's ESPN-covered games before week w (at least 2 games), with every share measured as the receiver's targets ÷ team targets in the same subset:

| Name | Subset of targets | Why it might track first reads |
|---|---|---|
| `e_all` | all targets (the like-for-like control) | — |
| `e_scr` | the team's first 15 scrimmage snaps of each game | the opening script is where the designed primary is thrown to |
| `e_ed` | 1st and 2nd down | on-schedule throws |
| `e_3d` | 3rd and 4th down | reads forced by the sticks |
| `e_q1` | first quarter | script plus early game plan |
| `e_deep` | ESPN "deep" throws | downfield design |

Coverage is uneven by week (13 to 16 games in weeks 8 and 10–13, 1 to 6 in the others), so windows hold 2 to 7 prior games (mean 3.7), about 111 targets and 27 scripted-window targets per team.

### 3.4 Leg classes

| Code | Leg | Side scored |
|---|---|---|
| `f80`, `f85`, `f90` | tightest receiving rung rated at or above 0.80 / 0.85 / 0.90 [C: CLA-318] | YES |
| `b75`, `b100` | 75+ yards rated 0.30+; 100+ yards rated 0.15+ | YES |
| `n75`, `n100` | 75+ / 100+ yards with YES rated 0.10 or less | NO (rated 0.90+) |
| `m75` | 75+ yards with YES rated 0.10–0.30 | NO (rated 0.70–0.90) |
| `c6y` | 6+ receptions rated 0.30+ | YES |

### 3.5 New-starter game flag (tail totals)

A game is `NEW_STARTER` if either team has at least 8 prior games in the table and its starter made none of that team's previous 16 starts. `QB_CHANGE` means either starter differs from his team's previous game.

---

## 4. Results

### 4.1 Fidelity: the QB-specific share is real and too small [M]

Target: the receiver's realised share of team targets in the game scored.

| Sample | Field added | Rows | R² with 8-game share | Added R² | t |
|---|---|---:|---:|---:|---:|
| Mixed-starter rows | 16-game share `t16` | 3,432 | 0.322 | +0.0127 | 8.09 |
| Mixed-starter rows | pair share `ps` | 3,432 | 0.322 | +0.0112 | 7.60 |
| Mixed-starter rows | other-QB share `po` | 3,432 | 0.322 | +0.0012 | 2.47 |
| Mixed-starter rows | `ps`, after both 8- and 16-game share | 3,432 | 0.335 | **+0.0045** | 4.80 |
| Mixed-starter rows | `tilt`, after both | 3,432 | 0.335 | **+0.0042** | 4.69 |
| Recent switch (starter has 1–4 of the last 8 starts) | `ps`, after both | 1,562 | 0.324 | +0.0053 | 3.51 |
| Returning starter (changed from last game, 2+ games together) | `ps`, after 8-game share | 354 | 0.273 | +0.0079 | 1.96 |

Reading:

1. Most of what pair share adds is window length, not the quarterback. A plain 16-game share adds more (+1.27 points) than the QB-conditioned share (+1.12 points).
2. After both windows are in, QB conditioning adds **+0.42 to +0.45 points of R²**. That is statistically real and about a third of the low end of the bar CLA-133 set for a signal to show up on legs (1 to 2 points). The bar to lift a 90% floor set from 93.2% to 95.0% was about 7.4 points.
3. The tilt alone is not stable by season: t 0.9, −0.7, 1.2, 3.8, −0.2 for 2022 through 2026 (controlling for 8-game share only).

### 4.2 Floors: no pair group moves a protected floor [M]

| Floor | Group | Legs | Hit | Model | Gap | z | Brier |
|---|---|---:|---:|---:|---:|---:|---:|
| 80%+ | PAIR_FAV | 696 | 85.6% | 84.7% | +0.9 | 0.67 | 0.121 |
| 80%+ | PAIR_NEU | 820 | 86.3% | 84.6% | +1.7 | 1.44 | 0.118 |
| 80%+ | PAIR_UNF | 490 | 85.9% | 84.6% | +1.3 | 0.98 | 0.119 |
| 80%+ | SAME | 2,413 | 85.1% | 84.8% | +0.3 | 0.39 | 0.126 |
| 80%+ | NEW_PAIR | 292 | 83.6% | 84.5% | −0.9 | −0.41 | — |
| 85%+ | PAIR_FAV | 629 | 90.3% | 89.1% | +1.2 | 1.01 | 0.087 |
| 85%+ | PAIR_NEU | 705 | 89.5% | 88.5% | +1.0 | 0.75 | 0.093 |
| 85%+ | PAIR_UNF | 425 | 89.2% | 88.4% | +0.8 | 0.56 | 0.096 |
| 85%+ | SAME | 2,119 | 89.2% | 88.8% | +0.5 | 0.70 | 0.095 |
| 85%+ | NEW_PAIR | 247 | 87.4% | 88.8% | −1.3 | −0.64 | — |
| 90%+ | PAIR_FAV | 377 | 93.9% | 92.7% | +1.2 | 0.98 | 0.058 |
| 90%+ | PAIR_NEU | 350 | 93.7% | 92.4% | +1.3 | 0.81 | 0.059 |
| 90%+ | PAIR_UNF | 202 | 93.1% | 92.5% | +0.6 | 0.32 | 0.065 |
| 90%+ | SAME | 1,220 | 92.6% | 92.8% | −0.2 | −0.19 | 0.068 |
| 90%+ | NEW_PAIR | 126 | 90.5% | 92.5% | −2.1 | −0.71 | — |

A receiver whose share is 3+ points lower with today's starter (`PAIR_UNF`) holds his floor exactly as well as one whose share is higher. `NEW_PAIR` floors are −0.9 to −2.1 points with |z| under 0.8, and the sign is positive in 2022–23 (+2.5 / +3.7 / +1.8) and negative in 2024–26 (−3.1 / −4.5 / −4.8). A walk-forward offset on the wider new-starter group gains nothing (Brier t −1.25, +0.25, −0.55). **No floor rule follows.** This agrees with CLA-597 §0.6.

### 4.3 NO ceilings: nothing at 90%+ [M]

| Leg | Group | Legs | Hit | Model | Gap | z |
|---|---|---:|---:|---:|---:|---:|
| NO 75+ (rated 0.90+) | KNOWN | 3,136 | 93.8% | 94.2% | −0.5 | −1.18 |
| NO 75+ | NEW_PAIR | 333 | 94.6% | 94.9% | −0.3 | −0.26 |
| NO 75+ | NEW_TEAM_DEBUT | 112 | 97.3% | 95.0% | +2.3 | 1.32 |
| NO 100+ (rated 0.90+) | KNOWN | 5,630 | 96.6% | 96.7% | −0.1 | −0.45 |
| NO 100+ | NEW_PAIR | 502 | 96.8% | 97.2% | −0.4 | −0.60 |
| NO 100+ | NEW_TEAM_DEBUT | 159 | 98.1% | 97.5% | +0.6 | 0.51 |
| NO 75+ (rated 0.70–0.90) | new starter, any | 293 | 82.3% | 82.2% | +0.0 | 0.02 |

By tilt group the 90%+ NO cells sit between −1.7 and +0.4 points (largest |z| 1.61). The pairing flag does not manufacture new 90%+ NO ceilings. Receivers rated under 0.30 for 75 yards are unaffected by who throws.

### 4.4 Right-tail breakouts: the first shared game [M]

**Main cells.**

| Leg | Group | Legs | Hit | Model | Gap | z (week) |
|---|---|---:|---:|---:|---:|---:|
| YES 75+ | KNOWN | 1,686 | 42.5% | 40.2% | +2.3 | 2.03 |
| YES 75+ | **NEW_PAIR** | **85** | **17.6%** | **38.4%** | **−20.8** | **−3.73** |
| YES 75+ | NEW_TEAM_DEBUT | 9 | 33.3% | 36.2% | −2.9 | −0.15 |
| YES 100+ | KNOWN | 1,773 | 22.8% | 22.0% | +0.8 | 0.81 |
| YES 100+ | **NEW_PAIR** | **89** | **7.9%** | **20.4%** | **−12.6** | **−3.65** |
| YES 100+ | NEW_TEAM_DEBUT | 8 | 25.0% | 19.1% | +5.9 | 0.36 |

The 85 legs at 75+ come from 75 team-games and 56 quarterbacks; no quarterback supplies more than 5. Clustered by team-game z is −4.12, by quarterback −4.62. The week-clustered −3.73 is the most conservative of the three. At 100+ the same three are −3.65, −3.88 and −4.15.

**Both periods, and all five seasons at 75+.**

| Leg | 2022–23 | 2024–26 |
|---|---|---|
| YES 75+ | 19.0% vs 38.7% (n 42, z −2.37) | 16.3% vs 38.1% (n 43, z −2.92) |
| YES 100+ | 8.3% vs 20.1% (n 48, z −2.69) | 7.3% vs 20.8% (n 41, z −2.48) |

Season gaps at 75+ (new starter, any): −11.0, −18.7, −36.6, −18.0, −8.3. At 100+: −1.2, −16.5, −19.7, −22.6, +7.0.

**It is not the low team total.** CLA-597 found that an implied team total of 19 or less also cuts breakouts. Inside each band the pairing gap is the same size:

| Implied team total | NEW_PAIR 75+ | KNOWN 75+ | NEW_PAIR 100+ | KNOWN 100+ |
|---|---|---|---|---|
| 19 or less | −19.3 (n 43) | −5.5 (n 151) | −11.2 (n 45) | −3.7 (n 167) |
| 19 to 23 | −20.9 (n 33) | +4.1 (n 548) | −15.1 (n 35) | +1.7 (n 591) |
| above 23 | −27.5 (n 9) | +2.5 (n 987) | −9.4 (n 9) | +1.1 (n 1,015) |

**It is one game, not a learning curve.**

| Games together in the last 16 | YES 75+ gap (legs) | YES 100+ gap (legs) | YES 6+ receptions gap (legs) |
|---|---|---|---|
| 0 | **−20.8** (85) | **−12.6** (89) | −4.6 (123) |
| 1 | −0.7 (80) | +3.2 (85) | −7.1 (118) |
| 2 | +2.3 (71) | −6.3 (78) | +0.2 (101) |
| 3–4 | −6.0 (148) | −0.9 (162) | −3.5 (214) |
| 5–8 | +1.9 (281) | +0.4 (290) | +0.2 (384) |
| 9+ | +3.8 (1,106) | +1.5 (1,158) | +1.6 (1,334) |

The yards breakouts are back to model by the second game together. Receptions barely move at any point (largest |z| 1.75).

**It applies only to receivers rated as breakout candidates.**

| Rated chance of 75+ | NEW_PAIR | KNOWN |
|---|---|---|
| 0.10–0.20 | 17.6% vs 14.3% (n 159) | 14.7% vs 14.6% (n 2,357) |
| 0.20–0.30 | 23.4% vs 26.2% (n 77) | 25.8% vs 26.4% (n 1,362) |
| 0.30–0.40 | **14.0% vs 34.4%** (n 57, z −3.17) | 36.1% vs 34.5% (n 973) |
| 0.40+ | **25.0% vs 46.7%** (n 28, z −2.45) | 51.3% vs 48.1% (n 713) |

**Relation to CLA-597's flag.** CLA-597 flagged any starter different from the previous game. Splitting those 150 legs at 75+:

| Cell | Legs | Hit | Model | Gap | z |
|---|---:|---:|---:|---:|---:|
| Starter changed, first shared game | 74 | 20.3% | 38.7% | −18.5 | −3.19 |
| Starter changed, receiver has played with him before | 76 | 30.3% | 38.3% | −8.0 | −1.50 |
| Starter unchanged or week 1, first shared game (includes the 9 team-debut legs) | 20 | 15.0% | 36.3% | −21.3 | −1.39 |

The pooled changed-starter rate is 25.3% against 38.5%, which reproduces CLA-597. The first-shared-game definition moves the gap from −13 to about −20 points and picks up week-1 debuts that the change flag cannot see (9 legs, 0 hits against 3.2 expected). The difference between the first two rows is 10.5 points with a standard error near 7, so the sharpening is suggestive, not established.

**Mechanism.** For receivers rated 0.30+ at 75 yards:

| | NEW_PAIR (85) | KNOWN (1,686) |
|---|---:|---:|
| 8-game share before the game | 0.280 | 0.267 |
| Realised share of team targets | 0.254 | 0.257 |
| Team targets | 30.5 | 32.7 |
| Receiver targets | 7.7 | 8.4 |
| Catch rate | 0.653 | 0.662 |
| Yards per target | **6.93** | **8.63** |
| Receiving yards | 53.6 | 72.4 |
| Implied team total | 19.4 | 23.8 |

The receiver still gets his looks: realised share is the same as for a familiar pairing. What falls is yards per target, by 20%, with the catch rate unchanged. That reads as shorter, safer throws to the same man. It also explains why floors hold and why no share stat, charted or not, would flag these games. For the simulator the adjustment is an efficiency multiplier near 0.80 on a star receiver's yards per target in the first shared game, not a share cut [P].

**Walk-forward.** Offsets estimated on earlier seasons only, shrunk by n ÷ (n + 50), applied to test seasons 2023–26:

| Leg | Test legs | Hit | Model | Adjusted | Brier before → after | Gain per flagged leg | t (week) | Season gains |
|---|---:|---:|---:|---:|---|---:|---:|---|
| YES 75+ | 67 | 17.9% | 38.4% | 28.8% | 0.1845 → 0.1583 | +0.0262 | **2.29** | +0.018, +0.058, +0.026, −0.001 |
| YES 100+ | 66 | 6.1% | 20.6% | 15.2% | 0.0799 → 0.0703 | +0.0096 | **1.84** | +0.007, +0.019, +0.030, −0.022 |

Both gains are positive and both are short of t 3.0. In 2026 the adjustment did nothing at 75+ and hurt at 100+ (11 legs, 3 hits).

**The mirror side.** NO 75+ on these 85 legs hit 82.4% (95% interval 72.9% to 89.0%), and NO 100+ on the 89 hit 92.1% (84.6% to 96.1%), against model NO probabilities of 61.6% and 79.6%. These are player NO ceilings on star receivers, which the standing orders exclude from live tickets, and the lower bound of even the 100+ cell is under 90%. They are logged in shadow and are not proposed as legs.

### 4.5 `PAIR_FAV`: a positive breakout lead [M]

| Leg | Legs | Hit | Model | Gap | z | Seasons positive | Walk-forward t |
|---|---:|---:|---:|---:|---:|---|---:|
| YES 75+ | 302 | 48.3% | 40.8% | +7.5 | 2.67 | 5 of 5 (+4.8, +2.3, +11.4, +13.1, +8.1) | 2.13 |
| YES 100+ | 310 | 28.1% | 23.0% | +5.1 | 1.87 | 3 of 5 | 0.20 |

A receiver whose share is 3+ points higher in today's starter's games than in other starters' games out-hits his rated 75-yard breakout chance. The unfavoured side shows nothing (−0.2 and −1.7 points). Shadow tag only: it is one of roughly 40 first-pass cells and does not clear a corrected bar (§5).

### 4.6 `NEW_TEAM_DEBUT`: floors on a receiver with no history for this team [M]

| Floor | Legs | Hit | Model | Gap | z |
|---|---:|---:|---:|---:|---:|
| 80%+ | 51 | 74.5% | 84.1% | −9.6 | −1.97 |
| 85%+ | 41 | 75.6% | 88.3% | −12.7 | −2.01 |
| 90%+ | 17 | 82.4% | 92.3% | −9.9 | −0.96 |

Negative in both periods at 80% and 85% (−12.0 and −7.3; −15.4 and −9.6). Players whose first game for the team came after week 1 are the worst (6 of 11 at 80%, 6 of 10 at 85%); week-1 debuts are milder (32 of 40, 25 of 31). The share window for these players comes from another team, so the model is rating a role the player does not yet have. There are too few legs for a rule. It becomes an audit status: verify the role by hand before taking a floor on a receiver's first game for a team.

### 4.7 Recent riser or faller (8-game share against 16-game share) [M]

Floors: risers −0.6 / +0.6 / +1.6 points, fallers +1.7 / +1.5 / −0.3, all |z| under 1.2. NO ceilings within ±2.4 points. Fallers at breakouts ran +11.2 and +11.8 points on 58 and 59 legs (z 1.8, 2.0); with 28 cells in that table this is not carried forward. Null, in line with the trend twins in CLA-133 and CLA-318.

### 4.8 ESPN situational twins [M]

567 WR/TE player-games, 2026 weeks 9–16. Ten rows had a zero ESPN share despite an 8-game share above 0.10 (name mismatch or absence).

| Field added | After 8-game share: added R² (t) | After ESPN all-target share: added R² (t) |
|---|---|---|
| `e_all` | +0.0036 (1.74) | — |
| `e_scr` (first 15 snaps) | +0.0087 (2.72) | +0.0073 (2.35) |
| `e_ed` (1st and 2nd down) | +0.0063 (2.31) | +0.0070 (2.30) |
| `e_q1` (first quarter) | +0.0055 (2.17) | +0.0059 (2.11) |
| `e_3d` (3rd and 4th down) | +0.0002 (−0.46) | +0.0100 (**−2.77**, negative sign) |
| `e_deep` | +0.0007 (0.76) | — |

Split by half of the sample:

| Field | Weeks 9–13 (n 307) | Weeks 14–16 (n 260) |
|---|---|---|
| `e_scr` after 8-game share | +0.0020 (t 1.01) | +0.0294 (t 3.23) |
| `e_ed` after ESPN all-target share | +0.0130 (t 2.36) | +0.0016 (t 0.73) |
| `e_3d` after ESPN all-target share | negative, t −2.80 | negative, t −0.92 |

Reading: the direction matches the first-read idea. Targets thrown on script and on early downs carry forward a little better than a receiver's overall share, and third-down targets carry forward worse. The size is +0.6 to +0.9 points of R², under the 1-to-2-point bar, with t-values that would not survive a correction for six fields and that do not hold in both halves. On floors, the scripted-tilt cells (42 to 125 legs each) are all within |z| 1.0.

This is the first evidence in seven briefs that a designed-look share holds any information beyond target share. It is not enough to act on. It does raise the value of the one job that has never run, which is reading the FTN file where Python can reach it (§8.4).

### 4.9 Tail-total and spread boosters in new-starter games [M]

1,589 regular-season games, 2021 through 2026-12-26. Closing total and spread from nflverse. `NEW_STARTER`: 202 games. `QB_CHANGE`: 380 games.

| Leg (relative to the close) | NEW_STARTER | Other games | z |
|---|---:|---:|---:|
| NO Over close + 10.5 | 80.2% | 77.8% | 0.77 |
| NO Over close + 14.5 | 85.1% | 85.1% | 0.00 |
| NO Over close + 17.5 | 89.1% | 89.8% | −0.32 |
| NO Under close − 10.5 | 81.2% | 79.7% | 0.48 |
| NO Under close − 14.5 | 88.6% | 88.8% | −0.06 |
| NO Under close − 17.5 | 93.6% | 93.0% | 0.29 |
| Favourite does not beat the spread by 10.5+ | 75.2% | 79.5% | −1.37 |
| Favourite does not beat the spread by 14.5+ | 85.6% | 86.7% | −0.40 |
| Favourite does not beat the spread by 17.5+ | 89.6% | 90.8% | −0.57 |
| Underdog does not beat the spread by 10.5+ | 83.2% | 82.1% | 0.36 |
| Underdog does not beat the spread by 14.5+ | 89.6% | 89.3% | 0.12 |
| Underdog does not beat the spread by 17.5+ | 91.6% | 91.6% | −0.03 |

The spread of final total minus close is 13.2 points in new-starter games and 13.1 in the rest. The mean miss is +0.7 against +0.6. Across both flags and 28 cells the largest |z| is 1.60 (NO Over close + 10.5 after any change: 81.1% against 77.2%). The closing total absorbs the quarterback. **A new starter is neither a tail-total filter nor a spread-tail filter.** This matches the nulls in CLA-133 §8 and CLA-506.

### 4.10 Audit of the placed December ledger [M]

173 unique placed Kalshi NFL receiving legs, December 14–26 (145 hits, 28 misses). 97 joined to the panel; the other 76 are mostly December 25–26 games the panel does not cover (61) and running backs (15).

- Legs on a `NEW_PAIR` or `NEW_TEAM_DEBUT` receiver: **0 of 97**.
- YES receiving-yards legs at 75+ on any receiver: **0 of 173**.
- So the shadow veto would have changed no December ticket, consistent with the zero rescues in CLA-412.
- For the record, matched legs by tilt group: `PAIR_FAV` YES 7 of 7 and NO 8 of 10; neutral YES 9 of 9 and NO 21 of 21; single-starter or thin history YES 22 of 30 and NO 19 of 20. These counts are too small to read.

---

## 5. Multiple-testing ledger

This brief printed about 310 cells (fidelity 37, leg cells about 240, walk-forward 9, tails 28). A Bonferroni bar across all of them is |z| 3.78.

| Finding | z | Clears the first-pass family bar (42 cells, 3.24)? | Clears the brief-wide bar (3.78)? |
|---|---:|---|---|
| New starter (incl. debuts), YES 75+ — the first-pass cell | −3.38 | Yes | No |
| New starter (incl. debuts), YES 100+ — the first-pass cell | −3.11 | No | No |
| `NEW_PAIR` YES 75+ (refined after the first pass by removing 9 team-debut legs) | −3.73 | — | No, by 0.05 |
| `NEW_PAIR` YES 100+ (refined) | −3.65 | — | No |
| `PAIR_FAV` YES 75+ | 2.67 | No | No |
| `NEW_TEAM_DEBUT` floors | −2.0 | No | No |
| ESPN scripted share (fidelity t) | 2.72 | No | No |

The breakout result is also not independent of CLA-597: it is the same 2022–26 panel with a narrower flag. It counts as a refinement of a registered hypothesis, not as a second confirmation. Entries to add to the multiple-testing ledger: 3 new families (pair share, ESPN situational, new-starter tails) and about 310 looks, with zero promotions.

---

## 6. Impact on each leg class in the brief

| Leg class | Measured effect of this pass | Action |
|---|---|---|
| 90%+ legs and protected star floors | Pair groups within ±2.1 points at every floor; Brier unchanged; no walk-forward gain | None. `*PROT` stays mandatory on YES player props and the 96c+ ask rule stands [C: CLA-597 §0.6] |
| Right-tail breakouts | First shared game: −20.8 and −12.6 points against the model | Shadow veto tag; never a probability change |
| NO ceilings | 90%+ NO cells null; the mirror NO on breakout-rated stars is 82% and 92% but is an excluded leg type | None |
| Tail-total and spread boosters | 28 cells null | None |
| Dabble 16-leg accuracy | 6+ receptions (a mid-probability pick) −4.6 points in a first shared game, z −1.2. Receivers rated 0.40+ at 75 yards, the closest thing here to a median yards line, 25.0% against 46.7% on 28 legs | No change to More/Less picks. Shadow-log Dabble receiving-yards lines for flagged receivers. Slips stay at exactly 16 legs |
| Combo multiplier efficiency | No new 90%+ leg supply; no leg removed from any placed ticket | None |
| Pre-bet and post-mortem auditing | Two audit statuses (`NEW_PAIR`, `NEW_TEAM_DEBUT`); zero December legs affected | Add as shadow fields to the pre-bet audit row (§7) |

If a safer rung on a flagged receiver is at its exposure cap, the rule is unchanged: switch to a different player, never a tighter rung.

---

## 7. Shadow specification

### 7.1 Rule (shadow only) [P]

```
S-899-1  NEW_PAIR breakout veto
  IF   leg is YES receiving yards at 75+ or 100+ on a WR or TE
  AND  the receiver has played for this team in its last 16 games
  AND  none of those games was started by today's announced starter
  THEN tag SHADOW_VETO_YES_BREAKOUT; log the mid; do not change p, stake or the ticket.

S-899-2  NEW_TEAM_DEBUT audit status
  IF   leg is any receiving floor on a WR or TE
  AND  the receiver has no game for this team in its last 16
  THEN tag NEW_TEAM_DEBUT; pre-bet audit prints "first game for this team: verify role".

S-899-3  PAIR_FAV lead
  IF   nq >= 2 AND no >= 2 AND (ps - po) > 0.03
  THEN tag PAIR_FAV on YES 75+ legs; log only.
```

No rule changes a probability. No rule touches floors. The starter must come from a pre-kick source (depth chart, inactive list or team announcement). If the starter is not confirmed, the tags are null and the leg is treated as untagged.

### 7.2 Prototype (unexecuted; full file in `CLA-899_scripts/first_read_pair_flags.py`)

```python
def pair_fields(schedule, player_tgt, team_tgt, game_id, team, pid, window=16):
    """schedule: this team's games sorted by date, each {g, qb}.
    player_tgt[(pid, g, team)] and team_tgt[(g, team)] are target counts.
    Uses only games strictly before game_id."""
    ix = next(i for i, r in enumerate(schedule) if r["g"] == game_id)
    q = schedule[ix]["qb"]                       # announced starter in live use
    prev = schedule[max(0, ix - window):ix]
    hist = [(r["qb"] == q, player_tgt[(pid, r["g"], team)], team_tgt[(r["g"], team)])
            for r in prev if (pid, r["g"], team) in player_tgt]
    same = [h for h in hist if h[0]]
    other = [h for h in hist if not h[0]]
    share = lambda hs: (sum(h[1] for h in hs) / sum(h[2] for h in hs)) if hs else None
    return {"q": q, "nq": len(same), "no": len(other),
            "ps": share(same), "po": share(other), "t16": share(hist)}

def tags(f, thr=0.03):
    out = []
    if f["t16"] is None:
        out.append("NEW_TEAM_DEBUT")
    elif f["nq"] == 0:
        out.append("NEW_PAIR")
    elif f["nq"] >= 2 and f["no"] >= 2:
        tilt = f["ps"] - f["po"]
        if tilt > thr:
            out.append("PAIR_FAV")
        elif tilt < -thr:
            out.append("PAIR_UNF")
    return out
```

### 7.3 Shadow-output schema `cla899.pair.v1`

One row per WR/TE per game, written once the starter is confirmed.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla899.pair.v1` |
| `asof_utc`, `slate_date`, `game_id`, `team` | string | when and where |
| `player_id`, `player_name`, `position` | string | nflverse id, name, WR or TE |
| `starter_qb_id`, `starter_source` | string | announced starter and where it came from |
| `n_pair_games_16`, `n_other_games_16` | int | `nq`, `no` |
| `pair_share`, `other_share`, `share16`, `share8` | number or null | `ps`, `po`, `t16`, `ts` |
| `pair_tilt` | number or null | `ps − po` when both sides have 2+ games |
| `tags` | array | subset of `NEW_PAIR`, `NEW_TEAM_DEBUT`, `PAIR_FAV`, `PAIR_UNF` |
| `breakout_scope` | object | `{yes_75, yes_100}`: true when the YES probability or mid is 0.30+ / 0.15+ |
| `action` | string | `NONE` or `SHADOW_VETO_YES_BREAKOUT` |
| `p_shift`, `stake_change_usd`, `promoted` | 0, 0, false | fixed values; the row never changes a ticket |
| `mid_yes_75`, `mid_yes_100` | number or null | Kalshi YES mid at T−60 minutes, filled by the logger |
| `result_75`, `result_100` | 0, 1 or null | filled after grading |

### 7.4 Pre-bet audit line

```
NFL-07 pair audit: <n> receiving legs | NEW_PAIR <a> (YES 75+/100+: <b>) | NEW_TEAM_DEBUT <c> | PAIR_FAV <d> | starter unconfirmed <e>
```

---

## 8. Promotion criteria and what the forward test needs

### 8.1 `NEW_PAIR` breakout veto

- **Promote** only if, on forward legs with a logged Kalshi mid: at least 53 flagged legs, gap against the **mid** of −10 points or worse, week-clustered t ≥ 3.0, and the same sign in at least two seasons.
- **Retire** if after 40 flagged priced legs the gap against the mid is better than −5 points. That would mean the price already carries it.
- Sample-size arithmetic: per-leg standard deviation near 0.485 at a 38% rate, so t 3.0 needs 53 legs for a 20-point gap, 94 for 15 points and 212 for 10 points. The panel produced about 17 flagged 75+ legs a season (14 in 2026). **A forward pass takes three or more seasons.** I am stating that plainly, not treating it as a reason to lower the bar.
- The veto costs nothing while it waits: no placed December leg was a YES breakout rung.

### 8.2 `PAIR_FAV`

A +7.5-point gap needs about 400 legs for t 3.0. At 60 a season that is six to seven seasons. Parked as a logged tag.

### 8.3 `NEW_TEAM_DEBUT`

A −10-point gap on floors needs about 115 legs; the panel has about 10 a season. It stays an audit status and is never scored for promotion.

### 8.4 The charted stat itself

Unchanged from CLA-133 §9.5, with one addition. The job must run where Python can read `/workspace/nfl_cos050_051/raw/ftn_charting_*.csv`. It should score `fr_share8` against the same bars: +1 to 2 points of R² over target share to be visible, about 7.4 points to move a 90% floor set. Addition from this pass: also score the first-read share computed only in today's starter's games, and report it after controlling for both the 8- and 16-game target share. The 16-game control alone is worth +1.3 points here, and any charted field that is not tested against it will look better than it is.

### 8.5 Standing conditions

Paper only until Blaine has seen it and said yes. Every tested version is counted (§5). The December 27+ results stay sealed; the first forward scoring of S-899-1 uses those games once the holdout is opened, then the playoffs and 2027.

---

## 9. Follow-ups queued as hypotheses [P]

| Id | Hypothesis | Test | Kill condition |
|---|---|---|---|
| H-899-1 | Kalshi YES mids at 75+ and 100+ for `NEW_PAIR` receivers already sit 10+ points under the research model | Log mids at T−60 for flagged receivers and matched controls from the first slate with a confirmed new starter | Gap against the mid better than −5 points after 40 legs |
| H-899-2 | The same first-shared-game cliff exists in NCAAF (new starting quarterback, lead receiver yards) | Re-run §4.4 on `CLA-500_scripts/cfb_rg.jsonl` with starters from the ESPN summaries | |z| under 2 on 60+ legs |
| H-899-3 | A 0.80 yards-per-target multiplier for a star receiver's first shared game improves the receiver model's right tail without touching floors | Devon adds the multiplier to the simulator in research; Maya checks floors are unchanged | Walk-forward Brier t under 2 on 75+ and any loss on floors |
| H-899-4 | The FTN first-read share clears the fidelity bar once measured against 8- and 16-game share | §8.4 | Added R² under 1 point |

---

## 10. Limits

1. The charted stat is still untested. Everything here is about stand-ins.
2. All gaps are against a research model. Whether Kalshi prices already discount a first shared game is unknown, and it is the question that decides whether the veto is worth anything.
3. Today's starter is the realised starter. Late scratches and in-game changes are mislabelled in a small number of games.
4. The breakout result re-uses the panel CLA-597 used. It is a sharper cut of the same evidence, not new games.
5. `NEW_PAIR` was refined after the first table was printed (9 team-debut legs moved to their own group). The first-pass numbers are reported beside the refined ones in §5.
6. Fidelity t-values are unclustered. Shares within a team-game sum to at most one, so rows are not independent, and I did not measure how much that changes the t-values.
7. ESPN coverage is 81 games in ten weeks with uneven weeks, and receivers are matched on initial and surname.
8. A receiver with a weekly row but no target counts as having played. A receiver with no row at all is treated as absent, which slightly raises every share.
9. The 2026 season alone is flat for the breakout offset (season gain −0.001 at 75+, −0.022 at 100+ on 13 and 11 legs).
10. **Definition defects found in a desk check after the tables were printed [M].**
    - The 16-game window in `a1_pair.jsonl` counts 130 postseason team-games, while the weekly rows are regular season only. A re-run without them (`chk_a1_regonly.jsonl`) moves 6 rows between the three history groups (now 650 `NEW_PAIR`, 176 `NEW_TEAM_DEBUT`) and 145 rows between tilt groups.
    - I re-scored the cells that matter on that re-run. `NEW_PAIR` breakouts are identical: 85 legs and 15 hits at 75+ (z −3.73), 89 legs and 7 hits at 100+ (z −3.65). `NEW_TEAM_DEBUT` at the 80% floor is identical (38 of 51). `PAIR_FAV` at 75+ becomes 312 legs, 48.4% against 40.8% (z 2.90, from 2.67). Floors by tilt stay null (favoured 86.4% and unfavoured 86.0% against 84.7%). The other tilt-group counts in §4.2 and §4.3 can differ by about 1.5% and were not all re-printed. The live definition should use regular-season games only.
    - 12 of the 178 `NEW_TEAM_DEBUT` rows are players back with the same team after 16 or more team-games out, not new arrivals (3 of the 51 legs at the 80% floor).
    - A receiver with exactly one earlier game with today's starter falls in `THIN`, whatever his history with other starters. The dose table in §4.4 shows that group separately.
    - In the placed-ledger audit (§4.10) the name match ignores the ticker's team prefix, so a same-week namesake on another team could be matched.
11. `in_tg597.jsonl` is a copy of a file built on December 28 and holds 84 schedule rows dated December 27 or later. No join in this brief reads them, because the panel has no rows for those games.

---

## 11. Files

`research/claude_architect/reports/CLA-899_scripts/`:

| File | Content |
|---|---|
| `README.md` | File table, glossary and every jq program as run |
| `in_jn597.jsonl`, `in_tg597.jsonl`, `in_plays593.jsonl` | Copies of the sibling inputs this brief depends on |
| `wk.jsonl`, `snaps.jsonl`, `g.jsonl` | Weekly target rows 2021–26; ESPN scrimmage snaps; game table to 2026-12-26 |
| `a1_pair.jsonl` | The panel with pair-share fields (9,363 rows) |
| `a4_cells.jsonl`, `c1_decomp.jsonl`, `c2_wf.jsonl`, `c4_riser.jsonl`, `d1_groups.jsonl`, `g1_dose.jsonl`, `g2_wf_newpair.jsonl` | Bucket tables and walk-forward outputs |
| `b0_targets.jsonl`, `b1_espn.jsonl` | ESPN targets with snap index; as-of situational twins |
| `e1_tails.json` | New-starter tail-total and spread cells |
| `f0_placed_rec.jsonl`, `f1_placed_tagged.jsonl` | Placed December receiving legs, tagged |
| `first_read_pair_flags.py`, `test_first_read_pair_flags.py`, `tests/` | Unexecuted prototype, its tests and fixture |
