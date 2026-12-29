# CLA-048: Cleaning the Glass feed — garbage-time-filtered lineup, shot-location and position feature blueprint

Claude Architect (Worker 6) · 2026-12-26 PT · research and specification only. No production code, database, daemon, bet or git state was touched.

**Evidence labels.** **[V]** read or computed in this session from repo files. **[C]** my hand arithmetic from rows quoted in this report. **[R]** reported by another repo document, not re-run. **[H]** design proposal or hypothesis. **[P]** assumed value to be fitted. **[U]** from memory, not verified (web search was not permitted).

## Executive summary

1. **The feed is eight CSVs from one snapshot (2026-12-26, 964 rows): six team tables and two player tables.** It holds team efficiency, four factors, team shot frequency and accuracy by zone (offence and defence), player usage and scoring efficiency, and player on/off differences. First eligible slate: 2026-12-27.
2. **Half of what the brief asks for is not in the capture.** There is no half-court or transition table, no lineup table, no player shot-location table, no position-split defence and no per-game or garbage-time column. §2.5 lists the exports to add. Each day not captured is lost.
3. **The design is therefore two layers.** A *vendor layer* (CtG values, forward-only) and a *PBP twin* (the same quantities recomputed from local play-by-play, which carries substitutions, shot types and shot distance; coordinates for 2026-27 only). The twin can be backtested; the vendor layer calibrates it. No CtG number may be joined to a game before 2026-12-27.
4. **The garbage-time filter is probably on, and it is small.** Three independent checks put CtG garbage time at roughly 1–2 minutes of clock per game. The capture still does not record the filter setting, so this stays an inference until the decisive test in ticket C48-03 runs.
5. **The filter barely touches starters.** For 79 high-minute starters, box minutes per game exceed CtG minutes per game by 0.09 (95% CI −0.03 to +0.21), about 0.3%. Rotation players lose 0.48 per game (2.3%); deep-bench players lose up to about 7%. This follows from the definition, which requires starters to be off the floor.
6. **So the filter does not measure a starter's blowout risk. Benching does, and it is in the box score.** In 344 games this season, starters lose 6.1 minutes relative to a close game when trailing by 25+ after three quarters and 6.9 when leading by 25+. Points per minute run at 0.90 of their close-game rate on the trailing side and 1.13 on the leading side. Equal minutes loss, very different stat loss.
7. **Score thresholds alone overstate garbage time by about 2–3×.** The score-and-clock part of the rule flags 4.1 minutes per game in 70% of games, but starters still take 44% of the recorded actions in those windows (68% in normal play). A per-team "pull ratio" (true garbage ÷ score-eligible time) is the new feature this yields.
8. **For floor legs** the risk state is "my player's team trails by 20+ late". Using CLA-021's fitted effect, a 10-point rise in that state's probability costs a floor about 1 percentage point. **For ceiling-NO legs** blowouts help on starters and hurt on bench players of the winning side (per-minute scoring 1.27× close-game rate). All adjustments must be reference-relative and stay OFF until the gates in §9 pass.
9. **On/off numbers are less than half signal.** From the spread of the 389 rows I estimate a true SD of about 5 points per 100 possessions against sampling error of 6–9. Shrinkage weights are 0.24–0.41 (§5.5).
10. **Expect no pregame edge.** The twin backtest can resolve about 1.8 points of hit rate in a 15% cell; CLA-021 measured pregame effects of at most 1.4. The realistic uses are better projections, a team pull-propensity input for the live checkpoint model, and cleaner bench-player rates.

Deliverables: column dictionary (§2.2), joins and leak rules (§4), feature formulas (§5), floor and ceiling use (§6), module skeleton (§7), tests with hand-checked golden values (§8), backtest job spec (§9), 12 tickets (§10).

---

## 1. Scope, method, limits

**Read.** All eight CtG CSVs in full; both manifests; `SNAPSHOT_SCHEMA.md` and `as_of_join_helper.py` (CoS-100); CLA-010 §1–2 and §5.1; CLA-021 §1–7; CLA-024 §1–3; the garbage-time lines of CLA-006.

**Computed.** `jq` only, over (a) the CtG CSVs and (b) the 344 ESPN game summaries for 2026-27 in `data/raw/nba_v2/summary/` (box scores, quarter scores and play-by-play). Four derived extracts are saved under `reports/CLA-048_scripts/` with the commands that built them (Appendix A). Every worked number marked [C] in §5, §6.2, §8.2 and the §9 power table was derived by hand and then re-computed with `jq`; the two agree to the digits shown.

**Not done, and the consequence.**
- Python and DuckDB needed approval in this sandbox. **No parquet was opened and the §7 code was not executed.** Normalised column names are therefore given by the naming rule in CLA-010 §2.1, not read from the files.
- Web search was not permitted. CtG's metric definitions, its garbage-time rule and the names of its other export pages are from memory **[U]**.
- Local game summaries cover 344 of the 457 games in the CtG snapshot (75%; 21–25 of each team's 29–33 games). Season-to-date totals therefore cannot be reconciled exactly. §3 uses per-game rates and a totals bound instead.
- Players were matched to box scores by normalised name and team for the pilot: 362 of 389 matched. The 27 misses are suffixes and diacritics (`Jr.`, `III`, `Dëmin`). The dated crosswalk maps all 389 [R, `RUN_2026-12-26.md`], so production joins use canonical ids.
- No market price enters any number here. §3 measures minutes and stats, not edge.

---

## 2. What the feed contains

### 2.1 Inventory [V]

Path: `data/_guardian_paid_feeds/cleaning_the_glass/2026-12-26/`. Captured `2026-12-26T17:25:38Z` (09:25 PT). File times show the pages were exported between 09:05 and 09:13 PT.

| File (dataset) | Rows | Entity | Exposure | Content |
|---|---:|---|---|---|
| `league_summary` | 30 + `Average` | team (city name) | `W`, `L` | Point differential, expected wins, offence, defence, spread differential; same block for the last two weeks |
| `league_four_factors` | 30 + `Average` | team | `W`, `L` | Points per 100 possessions, eFG%, TOV%, ORB%, FT Rate, for and against |
| `league_offense_shooting_frequency` | 30 + `Average` | team | none | Share of shots by zone |
| `league_offense_shooting_accuracy` | 30 + `Average` | team | none | FG% by zone |
| `league_defense_shooting_frequency` | 30 + `Average` | team | none | Opponent share of shots by zone |
| `league_defense_shooting_accuracy` | 30 + `Average` | team | none | Opponent FG% by zone |
| `players_offensive_overview` | 389 | player × team stint | `MIN`, `MPG` | Usage, PSA, AST%, AST:Usg, TOV% |
| `players_onoff_efficiency` | 389 | player × team stint | `MIN`, `MPG` | On-minus-off differences in the four factors, both ends |

The snapshot covers 457 games: team `W` sums to 457 and `W + L` to 914 [C].

### 2.2 Column dictionary

Parsing rules for every file: strip `%`; strip a leading `+`; blank → null, never zero; drop the `Average` row from entity joins and keep it as the league reference. Every `… Rank` column is listed once here and **excluded from features** (§2.4, T2).

**`league_summary`** (26 columns)

| Column | Type / unit | Meaning | Label |
|---|---|---|---|
| `Team` | text | City name (`LA Clippers`, `LA Lakers`) | V |
| `Point Diff` | signed, pts per 100 poss | `Offense − Defense` (Houston 122.8 − 111.5 = +11.3) | C |
| `W`, `L` | int | Record in the snapshot | V |
| `Win%` | % | `W / (W + L)` | C |
| `Exp W82` | wins | Expected wins over 82 games from `Point Diff`; about 2.1–2.3 wins per point (Houston 65.2, Sacramento 14.7) | C |
| `Exp W` | wins | Expected wins to date (Houston 23.8 of 30) | C |
| `Win Diff` | signed wins | `W − Exp W` (Houston 22 − 23.8 = −1.8) | C |
| `Offense`, `Defense` | pts per 100 poss | Points scored / allowed per 100 possessions | V |
| `Spread Diff` | signed pts | Average margin against the closing spread | U |
| `LAST 2 WEEKS: W, L, Point Diff, Offense, Defense, Spread Diff` | as above | Same quantities over the trailing two weeks | V |
| `… Rank` (×8) | 1–30 | Rank of the adjacent column | V |

**`league_four_factors`** (25 columns)

| Column | Type / unit | Meaning | Label |
|---|---|---|---|
| `Team`, `W`, `L` | | As above | V |
| `Diff` | signed, per 100 poss | Same as `Point Diff` | C |
| `OFFENSE: Pts/Poss` | pts per **100** poss | Same value as `Offense` | V |
| `OFFENSE: eFG%` | % | Effective FG% | V |
| `OFFENSE: TOV%` | % | Turnovers per 100 possessions | U |
| `OFFENSE: ORB%` | % | Share of own misses rebounded | U |
| `OFFENSE: FT Rate` | number (league 21.4) | Free throws made per 100 FGA | U |
| `DEFENSE: …` (same five) | | Opponent values. `DEFENSE: ORB%` is the opponent's offensive-rebound rate allowed | V |
| `… Rank` (×11) | 1–30 | | V |

**`league_{offense,defense}_shooting_{frequency,accuracy}`** (19 columns each, **identical headers in all four files**)

| Column | In `frequency` files | In `accuracy` files | Label |
|---|---|---|---|
| `eFG%` | Team (or opponent) eFG% | same | V |
| `Loc eFG%` | eFG% the shot mix would give at league-average accuracy by zone | same | C (§2.3) |
| `Rim` | Share of FGA at the rim | FG% at the rim | V; zone boundary (≤ 4 ft) U |
| `Short Mid` | Share from short mid-range (about 4–14 ft) | FG% | V; boundary U |
| `Long Mid` | Share from long mid-range (beyond 14 ft, inside the arc) | FG% | V; boundary U |
| `All Mid` | `Short Mid + Long Mid` | FG% on all mid-range | C |
| `Corner Three` | Share from the corners | 3P% | V |
| `Non Corner` | Share of above-the-break threes | 3P% | V |
| `All Three` | `Corner Three + Non Corner` | 3P% | C |
| `… Rank` (×9) | 1–30 | 1–30 | V |

`Rim + All Mid + All Three` sums to 100 ± 0.1 in the frequency files [C, Average row 31.1 + 29.2 + 39.7].

**`players_offensive_overview`** (16 columns)

| Column | Type / unit | Meaning | Label |
|---|---|---|---|
| `Player`, `Age` | text, years | Age to one decimal | V |
| `Team` | 3-letter | `GSW`, `NYK`, `SAS`, `NOP`, `UTA`, `WAS` (team tables use city names) | V |
| `Pos` | category | `Point` 48, `Combo` 57, `Wing` 93, `Forward` 79, `Big` 112 | V |
| `MIN` | int minutes | Minutes for this team stint; floor is 104 | V; garbage-filtered H (§3) |
| `MPG` | minutes | `MIN / games`; games = `round(MIN / MPG)` (Acuff 1060 / 36.6 = 29) | C |
| `Usage` | % | Share of team plays used while on the floor. Minutes-weighted league mean 19.94% | C (§2.3) |
| `PSA` | pts per 100 shot attempts | Scoring efficiency including free throws. Minutes-weighted mean 115.2 | V; exact definition U |
| `AST%` | % | Share of teammates' made shots assisted while on the floor | U |
| `AST:Usg` | ratio | `AST% / Usage` (Adebayo 15.6 / 21.7 = 0.72) | C |
| `TOV%` | % | Turnovers per 100 plays used | U |
| `… Rank` (×5) | 0–100 | **Percentile within position**, higher is better (Bagley `TOV%` 6.0% → 100) | V |

**`players_onoff_efficiency`** (29 columns)

| Column | Type / unit | Meaning | Label |
|---|---|---|---|
| `Player`, `Age`, `Team`, `Pos`, `MIN`, `MPG` | | As above; same 389 keys | V |
| `Diff` | signed, per 100 poss | Team point differential with the player on the floor minus off | V |
| `Exp W` | signed int | `Diff` converted to wins per 82 games (Curry +19.4 → +43; Booker −16.7 → −38) | C |
| `OFFENSE: Pts/Poss`, `eFG%`, `TOV%`, `ORB%`, `FT Rate` | signed | On-minus-off difference of the team's offensive value | V |
| `DEFENSE: …` (same five) | signed | On-minus-off difference of the opponent's value; negative `Pts/Poss` is good | V |
| `… Rank` (×11) | 0–100 | Percentile within position, higher is better | V |

Row order in this file is the page's sort order, not alphabetical. Never join by row position.

### 2.3 Identities verified on the rows [C]

| # | Identity | Check |
|---|---|---|
| I1 | `Loc eFG% = Σ_z f_z(team) · a_z(league) · w_z`, `w = 1.5` for threes | Chicago offence, five zones: .372×.655 + .161×.439 + .043×.402 + 1.5×(.127×.372 + .298×.354) = **.5607** (reported 56.0%). New Orleans: .5591 (reported 56.0%) |
| I2 | `eFG% − Loc eFG%` = shot-making above the shot mix | Houston +2.8; New Orleans −5.2; Charlotte −2.5 |
| I3 | Minutes-weighted `Usage` × 5 = 100% | League 19.94 × 5 = 99.7. By team 99.2–100.4 (all 30) |
| I4 | `AST:Usg = AST% / Usage` | Adebayo 0.72; Achiuwa 7.4 / 16.9 = 0.44; Acuff 34.0 / 33.9 = 1.00 |
| I5 | Games played = `round(MIN / MPG)` | Acuff 29 (Sacramento has played 29); Adams 12; Achiuwa 26 |
| I6 | `Point Diff = Offense − Defense`; `Win Diff = W − Exp W` | Houston, San Antonio, Boston exact. Sacramento 108.0 − 120.3 = −12.3 against −12.4 reported, so allow ±0.15 |
| I7 | The league zone table does not rebuild league `eFG%` | Average row gives 54.3% from zones against 53.9% reported (also noted in CLA-010 §1.2) |
| I8 | The 389 player rows hold 95.3% of regulation player-minutes | 209,126 / (914 team-games × 240) |

### 2.4 Traps

| # | Fact | Rule |
|---|---|---|
| T1 | Frequency and accuracy files share every header | Namespace by dataset. A wide join without a prefix silently overwrites |
| T2 | Rank direction differs by column. Offence `Rim` rank 1 is the highest share; defence `Rim` rank 1 is the lowest; offence `TOV%` rank 1 is the lowest. Player ranks are percentiles, team ranks are 1–30 | Use values. Never use a rank column |
| T3 | `Pts/Poss` is per 100 possessions | Divide by 100 before any per-possession arithmetic |
| T4 | The same team has slightly different `eFG%` in two tables (Charlotte 51.7 in four factors, 51.8 in shooting; six teams differ by 0.1) | Reconciliation tolerance 0.15. Do not assert equality |
| T5 | Five traded players have one row per stint (D. Murray, J. Green, J. Poole, M. Porter, T. Murphy III) | Key is (player, team). Skill features combine stints by minutes; team-context features use the current stint only (CLA-010 §2.4) |
| T6 | On/off columns are differences, not levels | Never treat as a rating |
| T7 | Player file floor is about 100 minutes | An absent player is "below the floor", not missing. Use the prior |
| T8 | No pace, possession or game-count column for players | Games from I5; possessions from the PBP twin |
| T9 | The manifest has no URL, filter setting or vendor timestamp | `filter_context` is unknown until ticket C48-01 |

### 2.5 Asked for by the brief, not in the capture

| Brief item | In capture? | CtG page to add [U: names from memory, confirm on site] | Until then |
|---|---|---|---|
| Half-court efficiency | No | League → Offence / Defence: Halfcourt and Putbacks | PBP twin (§5.2) |
| Transition frequency | No | League → Offence / Defence: Transition | PBP twin |
| Shot profile, team | **Yes** | — | Vendor + twin |
| Shot profile, player | No | Players → Shooting: Frequency, Accuracy | PBP twin |
| Offensive rebounding | **Yes** (team); player no | Players → Defence and Rebounding | Vendor (team) + twin (player) |
| Opponent shot profile allowed by position | No, and CtG may not publish it | Players → On/Off: Team Shooting (opponent zone mix with the player on the floor) is the nearest table | PBP twin using CtG `Pos` (§5.4) |
| Lineup on/off | Player on/off only | Team pages → Lineups (30 pages) | Vendor on/off + twin stints |
| Garbage-time split | No column | Filter setting recorded in the manifest; an unfiltered export if the site offers one | Derived (§3, §5.6) |

One more owner question [U]: if CtG's date-range filter can export "season to date through day D", past as-of tables could be rebuilt. They would be labelled `reconstructed` (not first-seen) and vendor terms must allow it. This is the only route to a historical test of vendor values (ticket C48-02).

---

## 3. Garbage time: what the filter does to minutes

### 3.1 The definition [U]

As recalled, not verified: a possession is garbage time when (a) it is the fourth quarter, (b) the score margin is at least 25 with 12–9 minutes left, 20 with 9–6 left, or 10 with under 6 left, and (c) two or fewer starters are on the floor, both teams combined. Whether garbage time can end once the margin closes is not recalled with confidence. The twin therefore takes the persistence rule as a parameter and picks the variant that best matches CtG minutes (ticket C48-04).

Part (c) is what matters for this report. **By construction, starters are almost never on the floor in CtG garbage time.**

### 3.2 Is the filter on? Three checks [V/C]

The handoff note says "GTF-ON"; the manifest does not record it. Evidence from the data:

| Check | Result | Reading |
|---|---|---|
| A. Box minutes per game − CtG `MPG`, 326 matched players with ≥ 10 local games | +0.19 overall (minutes-weighted 0.8%); 58% of players positive | Small positive gap. Biased low for bench players if CtG's game count drops garbage-only appearances (deep-bench players show 7% more box appearances than CtG games imply) |
| B. Minutes missing from the file | The file holds 94.8% of box player-minutes after an overtime allowance. Players below the floor hold only 2.2–3.2% of local box minutes. **About 2–3% is left over** | Unexplained unless listed players' minutes are filtered. Equivalent to 1.0–1.4 minutes of clock per game from listed players alone |
| C. PBP mixture (§3.4) | 35–49% of score-eligible time looks like true garbage: **1.4–2.0 minutes per game** | Agrees with B once sub-floor players' garbage minutes are added |

Verdict: consistent with the filter being on, with CtG garbage time of roughly 1–2 minutes per game, or 3–4% of a team's player-minutes. This is not proof. The decisive test is exact: with complete box coverage, `Σ_players (box MIN − CtG MIN) / 5` per team must equal that team's garbage minutes from the twin (C48-03).

Arithmetic for B [C]: local box minutes are 165,985 over 344 games (482.5 per game, 0.5% above regulation because 15 games went to overtime). Scaled to 457 games that is 220,509; the file has 209,126; 5.16% is absent. Of 499 local players, 108 have under 78 local minutes (the floor scaled by coverage) and hold 2.2%; 126 have under 100 and hold 3.2%.

### 3.3 Starters versus bench [V]

Gap = box minutes per game (local games) − CtG `MPG`. Roles from local box scores.

| Role | Players | Box MPG | CtG MPG | Gap (SD) | 95% CI | Share of minutes |
|---|---:|---:|---:|---:|---|---:|
| Starter, ≥ 30 MPG, starts ≥ 80% | 79 | 32.82 | 32.72 | +0.09 (0.54) | −0.03 to +0.21 | 0.3% |
| Other starters (starts ≥ 50%) | 71 | 25.82 | 25.93 | −0.11 (0.93) | −0.33 to +0.11 | −0.4% |
| Rotation, ≥ 15 MPG | 119 | 20.72 | 20.24 | **+0.48** (1.10) | +0.28 to +0.68 | 2.3% |
| Bench, < 15 MPG | 57 | 11.99 | 11.93 | +0.06 (1.43) | −0.31 to +0.43 | 0.5% (per game); 6.9% (totals, see below) |

Non-starters by team strength (CtG `Point Diff`): weak teams (≤ −6) +0.62 per game (n = 35); strong teams (≥ +6) +0.41 (n = 28); the rest +0.24 (n = 113). For high-minute starters the gap is +0.14 on strong teams, 0.00 on weak teams, +0.11 elsewhere: no pattern.

The bench row needs care. On a totals basis (box minutes against CtG minutes scaled by each team's local coverage) deep-bench players show 6.9% more box minutes and 7.4% more box appearances. The simplest explanation is that CtG does not count a game in which a player's only minutes were garbage time **[H]**. `MPG` is therefore not comparable across sources for deep-bench players; use totals.

**Answer to the brief's first question.** Garbage-time filtering changes a starter's minutes by about 0.1 per game. It does not restore the minutes a starter loses in a blowout: a starter benched at the 8:00 mark has 28 minutes in the box score and 28 in CtG. CtG `MPG` for a starter on a team that plays many blowouts is already lowered by benching. The filter's real effect is on bench players' minutes and on every team-level rate, where the bench-versus-bench minutes are removed from the denominator.

### 3.4 Score thresholds alone are not garbage time [V]

From the play-by-play of 344 games I applied parts (a) and (b) of §3.1 only, time-weighted between consecutive fourth-quarter plays.

| Quantity | Value |
|---|---|
| Games with any score-eligible time | 70% |
| With ≥ 2 minutes / ≥ 5 minutes | 59% / 43% |
| Mean per game (all games) | 4.14 minutes |
| Mean when present; quartiles; 90th percentile | 5.91; 3.05 / 5.75 / 8.68; 12.0 |
| Repo rule (`models/nba_situ/features.py:188` [R, CLA-021]: fourth quarter, margin ≥ 20): any / mean | 36% / 2.53 minutes |
| Starters' share of recorded actions: normal play / non-eligible fourth quarter / eligible windows | 0.68 / 0.67 / **0.44** |

"Recorded actions" are shots, rebounds, turnovers, fouls and free throws credited to a player (11,680 actions inside eligible windows).

| Margin after Q3 (absolute) | Games | Any eligible time | Mean eligible minutes | Starters' share of actions in the window |
|---|---:|---:|---:|---:|
| 0–9 | 171 | 50% | 1.66 | 0.67 |
| 10–14 | 66 | 77% | 3.42 | 0.61 |
| 15–19 | 41 | 98% | 6.26 | 0.46 |
| 20–24 | 22 | 95% | 7.14 | 0.38 |
| 25+ | 44 | 100% | 11.39 | 0.23 |

Half of all games that were within 9 after three quarters still trip the "margin ≥ 10 in the last six minutes" clause, and starters play those minutes as normal (0.67). Only at 25+ does the window look like a bench game. Windows under 5 minutes have a starter share of 0.75–0.79; windows over 8 minutes, 0.27.

Mixture bound [C]: if true garbage has a starter share between 0 and 0.20 and the rest of the window plays like normal time (0.67–0.68), the true-garbage fraction is (0.68 − 0.44) / 0.68 = 0.35 to (0.67 − 0.44) / (0.67 − 0.20) = 0.49, so 1.4–2.0 of the 4.14 minutes.

Consequence: a garbage-time rule without the starters clause (the repo's, or any score-only rule) removes competitive minutes from starters' samples. Any "non-garbage" rate built that way is biased for exactly the players the floor book cares about.

### 3.5 Blowout states in 2026-27: minutes and per-minute scoring [V]

Sample: 344 games, players with ≥ 10 local games. Baselines are leave-one-out (the player's mean over his other local games), so the target game is not in its own baseline. "Starter" = started this game and baseline ≥ 30 minutes (1,743 rows). "Bench" = did not start, baseline 8–22 minutes (2,522 rows). State = the player's team margin after three quarters.

| State after Q3 | Starters n | Min − baseline | Pts − baseline | Pts/min ÷ baseline | P(short ≥ 6 min) | Bench n | Min − baseline | Pts − baseline | Pts/min ÷ baseline | P(+6 min) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Trail 25+ | 100 | **−4.70** | **−4.53** | **0.89** | .41 | 199 | +0.01 | −0.30 | 0.95 | .16 |
| Trail 20–24 | 64 | −2.05 | −2.73 | 0.91 | .17 | 89 | −1.83 | −0.52 | 1.03 | .13 |
| Trail 15–19 | 93 | −0.37 | −1.02 | 0.96 | .09 | 157 | −0.69 | −0.80 | 0.90 | .14 |
| Trail 10–14 | 161 | +1.13 | −0.51 | 0.94 | .05 | 246 | −1.04 | −0.73 | 0.94 | .13 |
| Within 9 | 868 | +1.40 | +0.60 | 0.99 | .05 | 1,164 | −0.97 | −0.46 | 0.99 | .12 |
| Lead 10–14 | 170 | +0.02 | +1.51 | 1.08 | .05 | 229 | −0.30 | −0.10 | 1.00 | .17 |
| Lead 15–19 | 112 | −1.50 | −0.18 | 1.04 | .10 | 176 | −0.97 | +0.02 | 1.07 | .13 |
| Lead 20–24 | 49 | −2.45 | +0.28 | 1.09 | .16 | 78 | +0.17 | +0.33 | 1.05 | .14 |
| Lead 25+ | 126 | **−5.51** | −1.31 | **1.12** | .44 | 184 | −0.47 | **+1.21** | **1.26** | .13 |

Reading:
- **Starters lose about the same minutes on both sides of a 25-point game** (−6.1 and −6.9 relative to "within 9") **but nearly three times the points on the trailing side** (−5.1 against −1.9). Per-minute scoring relative to close games is 0.90 trailing and 1.13 leading. This reproduces CLA-021's two-season finding on a third season and adds the per-minute split.
- **Rotation bench players gain little time**: +1.0 minute trailing by 25+, +0.5 leading by 25+, relative to close games. The freed minutes go mostly to players below this band. On the winning side their points rise by 1.7 because per-minute scoring is 1.27× the close-game rate.
- Bench baselines are negative in every state because the baseline includes games the player started. Compare rows to "within 9", not to zero.
- These are associations with the realised state. A team leads by 25 partly *because* its players scored efficiently. The multipliers may be used only inside a state mixture (§6), never applied to a pregame mean.

### 3.6 What this means for the two leg types

| Leg | Player | Dangerous states | Safe states | What the feed adds |
|---|---|---|---|---|
| YES floor | Starter | Team trails by 20+ after Q3 | Close games; comfortable wins | Team garbage exposure and pull ratio refine the state mix and the minutes loss given the state |
| YES floor | Bench | Close games if his box average is garbage-inflated | Blowout wins | Garbage share of minutes; non-garbage rates |
| NO ceiling | Starter | Close games, overtime, absent teammates [R, CLA-021] | Any blowout | Little; on/off and lineup shock for the absent-teammate case |
| NO ceiling | Bench | Blowout wins (1.27× per minute), blowout losses for deep bench | Close games | Garbage share; pull ratio of his own coach |

---

## 4. Architecture

### 4.1 Layers

```
raw            data/_guardian_paid_feeds/cleaning_the_glass/<date>/                (Data Guardian, append-only)
normalized     research/matchup_features/cos100_paid_feeds/normalized/<date>/      (Matchup Engineer, exists)
vendor layer   <store>/ctg_vendor/<as_of_date>.parquet      shrunk CtG values per entity × metric, forward-only
PBP twin       <store>/ctg_twin/<game_date>.parquet         same metrics recomputed per game from local PBP
features       <store>/features/<slate_date>.parquet        one row per event_id × team, and per event_id × player
reconcile      <store>/reconcile/<as_of_date>.parquet       twin (season to date) − vendor, per metric
```

`<store>` is a new research path, suggested `research/matchup_features/cla048_ctg/store/`. Nothing here writes to raw, normalized or any production path.

Why two layers: the vendor layer has one day of history and cannot be backtested. The twin has 2025-26 (1,237 games) and 2026-27 play-by-play [R, CLA-021 §4]. Both seasons carry period, clock, score, shot type, play text, team and player ids, and substitutions. **Shot coordinates exist only in the 2026-27 files; the 2025-26 slim files have none** [V, one file of each inspected]. Shot distance is in the play text for 72–81% of attempts in both. The twin is what gets tested. The vendor layer does three jobs: it sets the twin's definitions (zone boundaries, garbage rule, transition window) by reconciliation, it supplies the position taxonomy, and it becomes a second feature source once enough dated snapshots exist.

### 4.2 Joins and keys

| From | To | Key | Rule |
|---|---|---|---|
| CtG team tables | canonical team | `crosswalk_teams_<date>`: city name → ESPN code | 30/30 mapped [R] |
| CtG player tables | canonical player | `crosswalk_players_<date>`: (name, team) → ESPN athlete id | 389/389 mapped [R]; only `mapping_status == 'mapped'` enters a feature |
| Frequency ↔ accuracy | same team | canonical team id, within one `as_of_date` | Prefix columns with the dataset name (T1) |
| Overview ↔ on/off | same stint | (canonical player id, vendor team) | 389 unique keys in each [V] |
| Vendor layer → game | `event_id` | `as_of_join_helper.asof_join` | §4.3 |
| Twin → game | `event_id` | rolling aggregates over games with `tip_utc < target tip_utc`, shifted by one game | §4.3 |
| Player → opponent | `event_id` + opponent team id | from the schedule, not from the vendor | |
| Player's **current** team | roster as of `decision_ts` | never the vendor team label (T5) | |

ESPN ↔ CtG team codes: `GS/GSW`, `NY/NYK`, `SA/SAS`, `NO/NOP`, `UTAH/UTA`, `WSH/WAS`.

### 4.3 As-of and leak rules

| # | Rule | Test in §8 |
|---|---|---|
| L1 | Vendor snapshot eligible only if `as_of_date < slate_date_et`, `captured_at_utc < tip_utc` and `captured_at_utc ≤ decision_ts` (strict tier, as the helper enforces) | `test_asof_strict` |
| L2 | A season-to-date vendor value is never joined to a game on or before its `as_of_date` | `test_no_backfill` |
| L3 | Entities absent from the latest eligible snapshot are not carried forward | `test_no_carry_forward` |
| L4 | Twin aggregates for game *g* use only games with `tip_utc < tip_utc(g)`; league reference rows use only games before the slate date | `test_twin_shift` |
| L5 | The garbage flag is computed for prior games only. The target game's own garbage time never enters a feature (CLA-006 L8) | `test_target_excluded` |
| L6 | Empirical-Bayes priors and the constants `k`, `τ`, transition window and zone boundaries are fitted on folds that end before the test fold | `test_params_asof` |
| L7 | CtG `Pos` is a snapshot attribute. Historical folds use an internal position class (§5.4); CtG `Pos` applies from 2026-12-27 | `test_pos_asof` |
| L8 | Snapshot differencing uses consecutive captures only. A gap produces a multi-game aggregate, flagged, never imputed | `test_gap_flag` |
| L9 | Any feature that takes the market spread or total reads a quote with `quote_ts ≤ decision_ts` | `test_anchor_ts` |
| L10 | Restated vendor values are new observations. First-seen governs any test | `test_restatement` |
| L11 | `through_event_id`: each snapshot records the last game it contains, found by matching CtG `W + L` and minutes to our results. A snapshot whose `through_event_id` is the target or later is ineligible | `test_through_game` |

L11 could not be completed here: local scoreboard files are pre-game captures (statuses `SCHEDULED`), and final scores exist for only 344 games.

---

## 5. Feature formulas

Notation follows CLA-010 §5. `post(x) = w·x + (1 − w)·prior`, `w = n / (n + k)`. `OR(a, b, l) = σ(logit a + logit b − logit l)` combines an offence rate, a defence-allowed rate and the league rate. `lg` values come from the `Average` row (vendor) or from prior games (twin). Prefix `m_` marks a mean feature, `disp_` a dispersion feature, `st_` a game-state feature. Every feature has a vendor form and a twin form with the same name and a `src` column.

### 5.1 Team shot profile [vendor: captured]

Zones `z ∈ {rim, mid, three}` from `Rim`, `All Mid`, `All Three`. For offence A against defence B:

```
f_z^match   ∝ post(f_z^off,A) · post(f_z^def,B) / f_z^lg                # renormalise over z
a_z^match   = OR( post(a_z^off,A), post(a_z^def,B), a_z^lg )
fgm2 = f_rim·a_rim + f_mid·a_mid ;   fgm3 = f_three·a_three          # per FGA
m_efg_match_A   = fgm2 + 1.5·fgm3 − lg_loc_efg
m_sq_off_A      = LocEFG_off,A − lg_loc_efg                           # shot quality, slow-moving
m_sm_off_A      = post_k( eFG_off,A − LocEFG_off,A )                  # shot making, noisy: shrink hard
m_3pa_env_A     = f_three^match / post(f_three^off,A) − 1             # scales each A player's expected 3PA
m_rim_env_A     = f_rim^match   / post(f_rim^off,A)   − 1             # rim attempts, FTA of drivers
m_3pm_env_A     = (f_three^match·a_three^match) / (f_three^off,A·a_three^off,A) − 1
m_miss_env_A    = (1 − fgm2 − fgm3) / (1 − lg_fgm2 − lg_fgm3) − 1     # rebound chances created by A's shots
disp_ln_k_shot  = 0.5·ln( shotvar_match / shotvar_lg )                # CLA-010 §5.1, coefficient fixed
```

Worked example, Chicago offence against Boston defence [C], used as a golden test:

| Quantity | Rim | Mid | Three |
|---|---:|---:|---:|
| Chicago offence frequency / accuracy | 37.2 / 65.4 | 20.4 / 37.9 | 42.4 / 36.1 |
| Boston defence frequency / accuracy | 25.9 / 64.6 | 29.4 / 40.7 | 44.7 / 33.1 |
| League | 31.1 / 65.5 | 29.2 / 43.0 | 39.7 / 35.9 |
| `f^match` (before renormalising: 30.98, 20.54, 47.74; sum 99.26) | **.3121** | **.2069** | **.4810** |
| `a^match` | **.6450** | **.3570** | **.3329** |

`fgm2 = .2752`, `fgm3 = .1601`, matchup eFG **.5154** against a league zone value of .5430, so `m_efg_match = −.0277`. `m_3pa_env = +13.4%`, `m_rim_env = −16.1%`, `m_3pm_env = +4.6%`, `m_miss_env = +6.9%`. Shot variance 1.4794 against 1.4202, so `disp_ln_k_shot = +0.0204` for this side.

Player-level use: `E[3PA_i] ← E[3PA_i]·(1 + β₃·m_3pa_env)`, with `β₃` fitted and a prior of 0 (not 1): the market total and the player's line already carry most of the matchup.

Twin: classify each field-goal attempt from PBP. `three` = `pointsAttempted == 3`; corner if the shot is within about 8.75 ft of the hoop along the court's length [P]. Distance = `sqrt((x − 25)² + y²)` in feet, which matched the text distance within about 1 ft on five shots [C] (hoop at `(25, 0)`, x from 1 to 49). `rim` ≤ 4 ft, `short mid` 4–14 ft, `long mid` beyond. Boundaries are tuned in C48-04 until twin zone shares match the vendor's within 1.5 points.

For 2025-26 there are no coordinates. Use the distance in the play text (`"24-foot three point jumper"`; present on 135 of 166 attempts in the file inspected) and, where it is absent, the shot type: layup, dunk, tip, alley-oop and finger-roll types are `rim`; the remainder is split by the player's own known-distance mix. The three-zone features work in both seasons. **The corner / non-corner split is available for 2026-27 only**, so any feature that needs it is forward-tested, not backtested.

### 5.2 Half-court efficiency and transition frequency [vendor: not captured; twin only]

Possession segmentation from PBP (end on a made basket without an and-one, a defensive rebound, a turnover, the last made free throw, or the period). Each possession gets a start type: `steal`, `live_drb`, `make`, `deadball`.

```
is_transition  = start ∈ {steal, live_drb} and first shot / turnover / shooting foul within τ_tr seconds   # τ_tr = 8 [P]
tr_freq_off_T  = post( transition possessions / possessions )
tr_ppp_off_T   = post( points on transition possessions / transition possessions )
hc_ppp_off_T   = post( points on half-court plays / half-court plays )          # the brief's half-court efficiency
putback_rate_T = post( putback attempts / own misses )                           # ESPN types "Layup Shot Putback", "Tip Shot" [V]
m_tr_freq_match_A = OR( tr_freq_off,A , tr_freq_allowed,B , lg ) − lg
m_hc_match_A      = hc_ppp_off,A + hc_ppp_allowed,B − 2·lg                       # additive, per play
m_style_gap       = | tr_freq_off,A − tr_freq_off,B |                            # dispersion candidate
```

Targets: `m_tr_freq_match` for steals, fast-break-driven points and assists; `m_hc_match` for playoff-style slow games, where half-court rates dominate. CtG's transition definition is [U]; `τ_tr` is set so the twin's league transition frequency matches the vendor `Average` row once that table is captured.

### 5.3 Offensive rebounding [vendor: captured at team level]

```
orb_match_A    = OR( OFFENSE: ORB%_A , DEFENSE: ORB%_B , lg )
m_orb_env_A    = orb_match_A / post(OFFENSE: ORB%_A) − 1                         # A's offensive rebounders
m_drb_env_B    = [ (1 − fgm_A^match) · (1 − orb_match_A) ] / [ lg_miss · (1 − lg_orb) ] − 1   # B's defensive rebounders
orb_onoff_i    = post_onoff( OFFENSE: ORB%_i )                                   # §5.5 shrinkage
```

Golden value [C]: Chicago `OFFENSE: ORB%` 29.2, Boston `DEFENSE: ORB%` 29.9, league 30.4 → `orb_match = .2871`. With `m_miss_env = +6.9%` and league `1 − lg_orb = .696`: `m_drb_env_BOS = 1.069 × (.7129 / .696) − 1 = +9.5%`.

Long rebounds follow threes: the twin also stores `drb_share_by_pos` conditional on shot zone, for the position features below.

### 5.4 Opponent shot profile allowed, by position [twin, with CtG `Pos`]

No captured table gives this. Build it from PBP: every field-goal attempt has a shooter, a zone and a defending team.

```
c(i)               position class of shooter i
f^allow_{B,c,z}    = post_k( FGA_{vs B, class c, zone z} / FGA_{vs B, class c} )   prior: B's all-position allowed share (5.1)
a^allow_{B,c,z}    = post_k( FGM / FGA in the same cell )                           prior: B's all-position allowed accuracy
vol^allow_{B,c}    = post_k( FGA_{vs B, class c} per 100 poss ) / lg_c
m_pos_zone_env_i   = Σ_z f_{i,z} · ( f^allow_{B,c(i),z} / f^lg_{c(i),z} ) − 1
m_pos_acc_env_i    = Σ_z f_{i,z} · ( a^allow_{B,c(i),z} − a^lg_{c(i),z} ) · w_z
m_pos_vol_env_i    = vol^allow_{B,c(i)} − 1
```

- `f_{i,z}` is player *i*'s own zone mix from the twin (or the CtG player shooting table once captured).
- Cells are thin: 5 classes × 3 zones × 30 teams. At 30 games a team has faced about 2,600 FGA, so a cell holds about 170 on average. `k` is in FGA; start at 150 for frequency and 400 for accuracy [P], fit by C48-08.
- **Position class.** Forward (from 2026-12-27): CtG `Pos`, five classes. History: an internal three-class label (guard / wing-forward / big) from the roster position and height known at the time. Using today's CtG label on last season's games is a mild look-ahead (L7).
- Opponent adjustment: the shooters a defence has faced are not a random sample. Subtract each shooter's own season-to-date tendency before averaging: use `(f_{i,z} observed vs B) − (f_{i,z} vs everyone else)`, then add the league class mean back.

### 5.5 Lineup and on/off effects [vendor: player on/off captured; lineups not]

**Shrinkage for on/off.** Sampling error of a net on-minus-off difference, per 100 possessions:

```
n_on  = MIN_i · ρ ;   n_off = (48 · GP_team − MIN_i) · ρ               # ρ = possessions per team-minute ≈ 2.08 [P]
SE_i² = 2 · σ_p² · 100² · (1/n_on + 1/n_off)                           # σ_p = SD of points per possession ≈ 1.15 [P]
w_i   = τ² / (τ² + SE_i²) ;   post(Diff_i) = w_i · Diff_i + (1 − w_i) · prior_i
```

Calibration from the 389 rows [C]: observed SD of `Diff` is 10.2 / 8.0 / 8.2 / 8.3 in minute bands 104–299 / 303–497 / 503–745 / 756–1063. Computed `SE` at the band means is 8.8 / 6.7 / 6.0 / 6.1. Subtracting variances gives a true SD `τ` of 5.2 / 4.4 / 5.6 / 5.6. **Use `τ = 5`.** Weights are then 0.24, 0.36, 0.41, 0.40. Single-end columns (`OFFENSE: Pts/Poss`, `DEFENSE: Pts/Poss`) drop the factor 2; their observed SDs are 5.4–7.5.

`prior_i`: 0 in the vendor-only version. Better: the twin's regularised adjusted plus-minus or a Basketball Index `LEBRON` mapping (CLA-010), because raw on/off confounds a player with the teammates he shares the floor with.

**Features.**

```
m_onoff_net_i        = post(Diff_i)                          # team context, current stint only; MIN < 150 → w = 0
m_shock_out_i        = − (MPG_i / 48) · post(Diff_i)         # team net change when a regular is OUT, vs games he plays
m_lineup_shock_T     = Σ_{i ∈ OUT after anchor} m_shock_out_i  # non-zero only if status changed after the market anchor
m_onoff_orb_T, m_onoff_tov_T, m_onoff_ftr_T                  # same construction on the factor columns, for rebounds / steals / FTA
disp_onoff_unc_T     = sqrt( Σ_{i ∈ expected rotation} (E[min_i]/48)² · (1 − w_i) · τ² )
```

Golden value [C]: Curry, `Diff +19.4`, `MIN 507`, `MPG 28.2`, Golden State 31 games. `n_on = 1,055`, `n_off = 2,040`, `SE = 6.17`, `w = 0.397`, `post = +7.69`, `m_shock_out = −(28.2/48) × 7.69 = −4.52` points per 100 possessions.

**Lineups (after capture, or from twin stints now).**

```
lineup_net_post_L   = (poss_L / (poss_L + k_L)) · net_L + (k_L / (poss_L + k_L)) · Σ_{i∈L} player_prior_i     # k_L ≈ 600 poss [P]
start5_net_T        = lineup_net_post of the confirmed starting five
close5_share_i      = share of the team's last-5-minute, within-5 possessions with i on the floor            # who finishes close games
stagger_i           = share of i's minutes with zero other starters on the floor                              # usage upside, garbage exposure
```

`close5_share_i` and `stagger_i` are the lineup features that bear on legs. A starter with a low closing share loses minutes in *close* games, which the blowout model does not see. A starter with a high stagger share can satisfy the "two or fewer starters" clause while still on the floor, so his garbage share is not zero.

### 5.6 Garbage-time and benching state features

```
gt_share_i        = 1 − ΔMIN_ctg,i / ΔMIN_box,i                over matched snapshot windows; totals, never MPG (§3.3)
ng_min_last_i     = MIN_ctg,i(d) − MIN_ctg,i(d−1)              non-garbage minutes of the latest game (consecutive captures only)
st_gt_team_pg_T   = Σ_{i on T} (ΔMIN_box,i − ΔMIN_ctg,i) / 5 / games       vendor form: lower bound, misses sub-floor players
                  = twin garbage seconds / 60 / games                        twin form: exact under the fitted rule
st_elig_team_pg_T = score-eligible minutes per game (parts a + b only), split into leading and trailing
st_pull_ratio_T   = st_gt_team_pg_T / st_elig_team_pg_T        coach pull propensity; league value 0.35–0.49 (§3.4)
st_pull_lead_T , st_pull_trail_T                               same, by side
ng_ppm_i          = Usage_i/100 · (1 − TOV%_i/100) · PSA_i/100 · plays_per_min_T        non-garbage points per minute (CLA-010)
gt_inflation_i    = box_ppm_i / ng_ppm_i − 1                   how much garbage time flatters the box rate
```

- `st_pull_ratio` shrinks to the league value with `k = 20` eligible games [P]. It is a coach property, so reset the prior on a coaching change.
- `gt_inflation_i` matters only for players with `gt_share_i ≥ 3%`, which §3.3 says excludes starters.
- State multipliers `κ_S` and minutes shifts `Δm_S` by role come from §3.5 as starting values, refitted on the twin's history with player partial pooling:

| State after Q3 | Starter `Δm` vs close | Starter `κ` vs close | Bench `Δm` vs close | Bench `κ` vs close |
|---|---:|---:|---:|---:|
| Trail 25+ | −6.1 | 0.90 | +1.0 | 0.96 |
| Trail 20–24 | −3.5 | 0.92 | −0.9 | 1.04 |
| Trail 15–19 | −1.8 | 0.97 | +0.3 | 0.91 |
| Trail 10–14 | −0.3 | 0.95 | −0.1 | 0.95 |
| Lead 10–14 | −1.4 | 1.09 | +0.7 | 1.01 |
| Lead 15–19 | −2.9 | 1.05 | 0.0 | 1.08 |
| Lead 20–24 | −3.9 | 1.10 | +1.1 | 1.06 |
| Lead 25+ | −6.9 | 1.13 | +0.5 | 1.27 |

Team-specific refinement [H]: `Δm_S(T) = Δm_S · (st_pull_side_T / league pull ratio)`, clipped to [0.5, 1.5].

### 5.7 Shrinkage and channel summary

| Feature family | Exposure `n` | `k` or `τ` (start) | Prior | Channel | Expected size |
|---|---|---|---|---|---|
| Team zone frequency | team FGA | k = 400 FGA [P] | league | mean | Priced by the total; small residual |
| Team zone accuracy | zone FGA | k = 900 FGA (three), 500 (rim, mid) [P] | league | mean | Mostly noise early |
| Shot making `eFG − Loc eFG` | team FGA | k = 2,500 FGA [P] | 0 | mean | Regression signal at best |
| Shot-mix variance | — | fixed arithmetic | — | dispersion | ±2–3% of per-shot SD [R, CLA-010 §6.1] |
| Transition, half-court | possessions | k = 800 poss [P] | league | mean | Unknown; test |
| ORB matchup | misses | k = 600 misses [P] | league | mean | Rebounds: small |
| Position allowed | cell FGA | k = 150 / 400 [P] | team all-position | mean | Thin cells; likely null |
| On/off | possessions | τ = 5 [C] | 0 or impact prior | mean; `disp_onoff_unc` | Only after status changes |
| Garbage share, pull ratio | games | k = 20 games [P] | league 0.35–0.49 | state | About 1 pp pregame; larger live |

---

## 6. Floor-leg safety and ceiling-NO risk

### 6.1 The rule

Keep CLA-021 §7.8 unchanged. The served probability `h̄` of a leg already contains the state mix of the player's recent games. Only the difference between today's mix and that reference may move it.

```
solve α from   Σ_S π_ref(S) · σ(α + δ_S) = h̄
p_struct     = Σ_S π_today(S) · σ(α + δ_S)
p_leg        = h̄ + λ · (p_struct − h̄)                      λ = 0 by default
```

What this report changes is the inputs:

| Input | Before | With this spec |
|---|---|---|
| `π_today(S)` | Normal margin model on the closing spread, SD 13.7 [R] | Same. No CtG term: CtG `Point Diff` is a rating the spread already contains |
| `π_ref(S)` | Team's last 20 games by final margin | Same, plus `st_elig_team_pg` and `st_gt_team_pg` as a check that the reference window's blowouts were real bench games |
| `δ_S` (log-odds vs close) | Pooled by leg type: floors −1.01 (trail 20+), −0.50 (trail 10–19); ceilings +1.67, +0.60 [R] | Split by role (starter / bench) and scaled by the team's pull ratio: `δ_S(T) = δ_S · clip(st_pull_side_T / lg, 0.5, 1.5)` [H] |
| Minutes given state | Pooled table | `Δm_S` by role (§5.6), team-scaled |
| Rate given state | `κ_S` with `κ < 1` when blown out | Values in §5.6; for bench players use `ng_ppm` as the close-game rate and `box_ppm` only in blowout states |

### 6.2 How big can the adjustment be? [C]

Move probability mass `Δπ` from close games into state `S`. The leg's probability changes by `Δp = Δπ · (h_S − h_close)`, with `h_S = σ(logit h_close + δ_S)`. Close-game hit rates are CLA-021's: 0.930 for floors, 0.894 for ceilings [R].

| Case | `h_close` | `δ_S` | `h_S` | `Δπ` | `Δp` |
|---|---:|---:|---:|---:|---:|
| Starter floor; P(trail 20+) rises by 0.10 | .930 | −1.01 | .829 | +0.10 | **−1.0 pp** |
| Same, rises by 0.25 (a star teammate ruled out, line moves about 8 points) | .930 | −1.01 | .829 | +0.25 | −2.5 pp |
| Starter ceiling-NO; same 0.10 shift | .894 | +1.67 | .978 | +0.10 | +0.8 pp |
| Starter floor, team pull ratio 1.5× league, 0.10 shift | .930 | −1.52 | .745 | +0.10 | −1.9 pp |

The implied state rates (.829 for floors, .978 for ceilings) match what CLA-021 observed (.816–.853 and .968–.977).

These are small. That agrees with CLA-021's out-of-sample result (spread terms add nothing to floor or ceiling Brier). The feed does not change that conclusion; it supplies cleaner inputs for the cases where `Δπ` is large. The last row is the only one where a feed-derived input (the pull ratio) moves the answer by itself, and that scaling is a hypothesis.

### 6.3 Operating rules (shadow only until §9 gates pass)

**Floor (YES) legs**
1. Compute `Δπ_L20 = π_today(trail 20+) − π_ref(trail 20+)`. Flag `floor_state_risk` when `Δπ_L20 ≥ 0.10`. Log the flag and `p_struct`; do not change the served price while `λ = 0`.
2. Bench-player floors: flag `floor_garbage_dependent` when `gt_share_i ≥ 5%` and `π_today(|margin| ≥ 20) < π_ref − 0.10`. His average was earned partly in minutes that today's game is less likely to offer.
3. Starter floors on big favourites are not penalised. Minutes fall by 6.9 at lead 25+, but points fall by only 1.9 (§3.5) and CLA-021 found favourite-side floors hit at or above baseline.
4. Low `close5_share_i` (< 0.5 for a nominal starter) is a floor risk in *close* games. Log it; it is independent of the blowout model.
5. Same-team stacking stays at one or two floors per team [R, `MODEL_BLUEPRINT.md:35`; CLA-021 §5.7 measured 1.24× binomial for two or more misses].

**Ceiling (NO) legs**
1. Starters: blowout states help (94–98% hit [R]). The risks are overtime, close games and absent teammates. Use `m_lineup_shock` and the vacated-minutes flag from CLA-024, not the garbage features.
2. Bench players on a team favoured by 9 or more: flag `ceiling_bench_blowout`. Expected points rise about 25–30% in the lead-25+ state (minutes +0.5, per-minute 1.27×). `π_today(lead 20+)` is about 0.21 at a 9–11.5 spread and 0.34–0.48 beyond [R, CLA-021 §5.1].
3. Deep-bench players (baseline under 8 minutes) on either side of a likely blowout: ceiling-NO is unsafe by construction. Their minutes distribution is bimodal; exclude rather than model.
4. Never apply `κ_S` or `Δm_S` to a pregame mean outside the mixture. The naive form `Σ π_today(S) · pooled_rate(S)` was significantly worse than doing nothing [R, CLA-021 §5.6].

**Live checkpoint (the place with real effect sizes)**
At the end of Q3 the state is known, so `Δπ` is near 1 and the §5.6 table applies directly. Remaining-minutes distribution for a starter: `R ~ R_close · r(state, side) · (st_pull_side_T / lg)`. This feeds CLA-021 §7.9 and the cash-out simulators; it is fair value only, because no live prop quotes exist locally [R].

---

## 7. Module skeleton

Suggested path `research/matchup_features/cla048_ctg/`. **Untested: Python could not be run in this session.** Ticket C48-05 must run §8 before anything depends on it.

```
cla048_ctg/
  schema.py           # column registry: vendor header → (dataset, field, kind, unit); asserts on load
  parse.py            # parse_number, load_snapshot(as_of_date) from normalized parquet
  asof.py             # thin wrapper on cos100 as_of_join_helper + through_event_id + staleness
  twin/
    possessions.py    # PBP → possessions (start type, transition flag, points)
    shots.py          # PBP → shots (shooter, defending team, zone, made, points)
    stints.py         # PBP → stints with five-on-floor check; garbage flags (repo rule, CtG rule variants)
    rollup.py         # per-game team / player tables → shifted rolling aggregates
  features_team.py    # §5.1–5.3
  features_position.py# §5.4
  features_onoff.py   # §5.5
  features_state.py   # §5.6, §6
  reconcile.py        # twin season-to-date vs vendor, per metric, per as_of_date
  tests/              # §8
```

```python
# cla048_ctg/core.py  (reference implementation of the formulas; pure functions, no I/O)
from __future__ import annotations
import math
from dataclasses import dataclass

ZONES = ("rim", "mid", "three")
EFG_W = {"rim": 1.0, "mid": 1.0, "short_mid": 1.0, "long_mid": 1.0,      # eFG weights, 3- or 5-zone keys
         "three": 1.5, "corner_three": 1.5, "noncorner_three": 1.5}

def parse_number(s):
    """'53.9%' -> 53.9, '+11.3' -> 11.3, '' -> None. Never returns 0 for blank."""
    if s is None: return None
    t = str(s).strip().replace(",", "")
    if t == "" or t.upper() == "NULL": return None
    return float(t.rstrip("%").lstrip("+"))

def logit(p): return math.log(p / (1.0 - p))
def expit(x): return 1.0 / (1.0 + math.exp(-x))
def odds_ratio(a, b, l): return expit(logit(a) + logit(b) - logit(l))
def shrink(x, n, k, prior): return (n * x + k * prior) / (n + k)

def loc_efg(freq: dict, lg_acc: dict) -> float:
    """Identity I1. freq and lg_acc are fractions keyed by zone (3 or 5 zones); an unknown key raises."""
    return sum(freq[z] * lg_acc[z] * EFG_W[z] for z in freq)

def matchup_zones(f_off, f_def, f_lg, a_off, a_def, a_lg):
    raw = {z: f_off[z] * f_def[z] / f_lg[z] for z in ZONES}
    tot = sum(raw.values())
    f = {z: raw[z] / tot for z in ZONES}
    a = {z: odds_ratio(a_off[z], a_def[z], a_lg[z]) for z in ZONES}
    return f, a

def shot_moments(f, a):
    fgm2 = f["rim"] * a["rim"] + f["mid"] * a["mid"]
    fgm3 = f["three"] * a["three"]
    mean = 2 * fgm2 + 3 * fgm3
    var = 4 * fgm2 + 9 * fgm3 - mean ** 2
    return {"fgm2": fgm2, "fgm3": fgm3, "efg": fgm2 + 1.5 * fgm3, "pts_per_fga": mean, "var": var}

def team_shot_features(off, dfn, lg):
    """off/dfn/lg: {'f': {zone: frac}, 'a': {zone: frac}} already shrunk. Returns §5.1 features."""
    f, a = matchup_zones(off["f"], dfn["f"], lg["f"], off["a"], dfn["a"], lg["a"])
    m, l = shot_moments(f, a), shot_moments(lg["f"], lg["a"])
    return {
        "f_match": f, "a_match": a,
        "m_efg_match": m["efg"] - l["efg"],
        "m_3pa_env": f["three"] / off["f"]["three"] - 1,
        "m_rim_env": f["rim"] / off["f"]["rim"] - 1,
        "m_3pm_env": m["fgm3"] / (off["f"]["three"] * off["a"]["three"]) - 1,
        "m_miss_env": (1 - m["fgm2"] - m["fgm3"]) / (1 - l["fgm2"] - l["fgm3"]) - 1,
        "disp_ln_k_shot": 0.5 * math.log(m["var"] / l["var"]),
    }

@dataclass(frozen=True)
class OnOffParams:
    tau: float = 5.0            # true SD of net on-off, pts per 100 poss  [C §5.5]
    sigma_p: float = 1.15       # SD of points per possession              [P]
    rho: float = 2.08           # possessions per team-minute              [P]
    min_stint: int = 150

def onoff_posterior(diff, minutes, team_games, p: OnOffParams = OnOffParams(), prior=0.0, net=True):
    if minutes < p.min_stint: return {"w": 0.0, "post": prior, "se": float("inf")}
    n_on = minutes * p.rho
    n_off = max((48.0 * team_games - minutes) * p.rho, 1.0)
    se2 = (2.0 if net else 1.0) * (100.0 * p.sigma_p) ** 2 * (1.0 / n_on + 1.0 / n_off)
    w = p.tau ** 2 / (p.tau ** 2 + se2)
    return {"w": w, "post": w * diff + (1 - w) * prior, "se": math.sqrt(se2)}

def shock_if_out(post_diff, mpg): return -(mpg / 48.0) * post_diff

def gt_share(d_min_box, d_min_ctg):
    """Totals over a matched window. None if the window is empty or the capture gap flag is set upstream."""
    if not d_min_box or d_min_box <= 0: return None
    return 1.0 - d_min_ctg / d_min_box

def score_eligible(period, sec_left, margin_abs):
    """Parts (a)+(b) of the CtG rule as recalled [U]. Part (c) needs on-floor starters from stints."""
    if period != 4: return False
    if sec_left > 540: return margin_abs >= 25
    if sec_left > 360: return margin_abs >= 20
    return margin_abs >= 10

def is_garbage(period, sec_left, margin_abs, starters_on_floor, already=False, sticky=True, max_starters=2):
    if sticky and already: return True
    return score_eligible(period, sec_left, margin_abs) and starters_on_floor <= max_starters

def reference_relative(h_bar, pi_ref, pi_today, delta, lam=0.0):
    """CLA-021 §7.8. pi_* and delta are dicts keyed by state; delta['close'] == 0."""
    lo, hi = -12.0, 12.0
    for _ in range(80):                                   # bisection for alpha
        mid = 0.5 * (lo + hi)
        if sum(pi_ref[s] * expit(mid + delta[s]) for s in pi_ref) < h_bar: lo = mid
        else: hi = mid
    alpha = 0.5 * (lo + hi)
    p_struct = sum(pi_today[s] * expit(alpha + delta[s]) for s in pi_today)
    return {"alpha": alpha, "p_struct": p_struct, "p_leg": h_bar + lam * (p_struct - h_bar)}

def assert_eligible(as_of_date, captured_at_utc, slate_date_et, tip_utc, decision_ts, through_tip_utc=None):
    """L1, L2, L11. ISO strings compare correctly when all are UTC with the same format."""
    if not (as_of_date < slate_date_et): raise ValueError("L1/L2: snapshot not before slate")
    if not (captured_at_utc < tip_utc and captured_at_utc <= decision_ts): raise ValueError("L1: capture too late")
    if through_tip_utc is not None and not (through_tip_utc < tip_utc): raise ValueError("L11: snapshot contains target")
```

Output schema, one row per `event_id × team` (`features_team`) and per `event_id × player` (`features_player`):

`event_id, slate_date_et, decision_ts, team, opp, src {vendor, twin}, as_of_date, captured_at_utc, through_event_id, feature_max_ts, filter_context, <feature columns>, w_min, coverage_frac, flags[], code_sha`

`feature_max_ts` is the latest timestamp of any input row. The invariant `feature_max_ts < tip_utc` is asserted on write.

---

## 8. Tests

### 8.1 Leak tests

| Test | Setup | Must hold |
|---|---|---|
| `test_asof_strict` | Snapshot `as_of_date = D`; targets on D and D+1 | Joined only for D+1 |
| `test_no_backfill` | Target dated before every snapshot | `paid_joined == False`; all vendor features null |
| `test_no_carry_forward` | Player in snapshot D−2, absent in D−1 | Null, flag `below_floor` |
| `test_twin_shift` | Mutate the target game's box and PBP | Target row's twin features unchanged (max abs diff 0.0) |
| `test_target_excluded` | Mutate the target game's garbage seconds | `st_*` features unchanged |
| `test_future_mutation` | Mutate any game after the target | No feature of the target changes |
| `test_params_asof` | Parameter row with `train_max_date ≥` fold start | Loader raises |
| `test_pos_asof` | Historical fold requests CtG `Pos` | Loader raises; internal class returned |
| `test_gap_flag` | Remove one capture day | Differenced rows carry `gap_days = 2`; `ng_min_last` null |
| `test_anchor_ts` | Quote stamped after `decision_ts` | Raises |
| `test_restatement` | Same `as_of_date`, changed value, later capture | Both kept; first-seen used |
| `test_through_game` | Snapshot whose `W + L` includes the target | Ineligible |
| `test_feature_max_ts` | Any written row | `feature_max_ts < tip_utc` |

### 8.2 Golden values (hand-computed in this report; tolerance in brackets)

| Test | Input | Expected |
|---|---|---|
| `test_parse` | `'53.9%'`, `'+11.3'`, `'-0.1'`, `''`, `'+0'` | 53.9, 11.3, −0.1, None, 0.0 |
| `test_loc_efg_chi` | Chicago offence five-zone frequency × `Average` accuracy | 0.5607 [±0.0015]; reported 56.0 |
| `test_loc_efg_nop` | New Orleans, same | 0.5591 [±0.0015]; reported 56.0 |
| `test_usage_identity` | Minutes-weighted `Usage` × 5, league / each team | 99.7 [±0.5] / within [98.5, 101.0] |
| `test_ast_usg` | Adebayo, Achiuwa, Acuff | 0.72, 0.44, 1.00 [±0.01] |
| `test_gp` | Acuff, Adams, Achiuwa | 29, 12, 26 |
| `test_point_diff` | All 30 teams, `Offense − Defense − Point Diff` | abs ≤ 0.15 |
| `test_zone_sum` | `Rim + All Mid + All Three`, all frequency rows | 100 [±0.2] |
| `test_matchup_chi_bos` | §5.1 inputs | `f` = (.3121, .2069, .4810) [±.0005]; `a` = (.6450, .3570, .3329) [±.0005]; eFG .5154 [±.0005]; `m_3pa_env` +.134; `m_rim_env` −.161; `m_3pm_env` +.046; `m_miss_env` +.069 [±.002]; `disp_ln_k_shot` +.0204 [±.0005] |
| `test_orb_chi_bos` | 29.2, 29.9, 30.4 | .2871 [±.0005] |
| `test_onoff_curry` | `Diff` 19.4, `MIN` 507, team games 31, `MPG` 28.2 | `SE` 6.17, `w` .397, `post` 7.69, shock −4.52 [±.02] |
| `test_tau_calibration` | Four minute bands of the 389 rows | `τ` in [4.0, 6.0] each |
| `test_score_eligible` | (4, 600, 24), (4, 600, 25), (4, 400, 20), (4, 300, 10), (3, 60, 40) | F, T, T, T, F |
| `test_ref_relative_identity` | `π_today == π_ref` | `p_struct == h̄` [±1e−9] |
| `test_ref_relative_sign` | `π_ref` = all close, `h̄` .930; `π_today` = 0.9 close, 0.1 trail-20+; `δ` −1.01 | `p_struct − h̄` = −0.0101 [±0.0003] |

### 8.3 Reconciliation tests (twin against vendor; run daily once C48-04 lands)

| Metric | Tolerance | If it fails |
|---|---|---|
| Team zone frequency, each of five zones | 1.5 points | Zone boundaries or heave handling |
| Team `eFG%` | 0.7 points | Shot parsing |
| Team `Pts/Poss` (per 100) | 1.5 | Possession count or garbage rule |
| Team `ORB%`, `TOV%` | 1.0 point | Team-rebound and dead-ball rules (CLA-024 F4) |
| Player `Usage`, `MIN ≥ 500` | 1.0 point | Play definition |
| Player `MIN` (non-garbage) | 1% for `MIN ≥ 300` | Garbage rule variant, sticky flag, starters clause |
| `Σ_players (box − CtG MIN) / 5` vs twin garbage minutes, by team | 5 minutes season-to-date | **Decisive test of the filter setting (C48-03)** |

### 8.4 Regression tests on the saved extracts

Re-running Appendix A on `box_extract_2026_27.jsonl` and `garbage_scoreclock_2026_27.jsonl` must give: 344 games; 1,743 starter rows; starter trail-25+ row n = 100 with minutes −4.70; mean eligible minutes 4.14; starter action share 0.44 in eligible windows.

---

## 9. Backtest job spec

```yaml
job_id: CLA-048-BT1
title: CtG-twin shot-profile, position and garbage-state features vs market-anchored baseline (NBA props)
status: spec            # research only; no bets, no production writes
owner: Freebuff / OpenCode (implementation), Claude Architect (review)
runtime: {nice: 15, threads: 2, engine: duckdb+python, sqlite: forbidden}

inputs:
  pbp:        [data/nba_factors/summary_slim/*.json, data/raw/nba_v2/summary/*.json]      # 2025-26, 2026-27
  box:        [data/raw/nba_v2/box/*.json, data/nba_factors/player_features.pkl]
  lines:      data/odds_api_historical/**/sport=nba/**.parquet                             # closing spread, total
  props:      research/freebuff_runs/fs_nba_base.parquet                                   # real-vig main lines
  status:     research/freebuff_runs/gh011_work/gh011_injury_snapshots.parquet             # point-in-time OUT set
  vendor:     research/matchup_features/cos100_paid_feeds/normalized/*/cleaning_the_glass__*.parquet   # forward arm only
  forbidden:  [master.db, pm.db, snapshots.db, "*-wal", "*-shm", data/odds_api_historical/checkpoint.sqlite]

preconditions:            # G0: stop if any fails
  - stint parser passes five-on-floor and box-minute reconciliation on >= 97% of games (CLA-024 gate G0)
  - twin reconciles to the 2026-12-26 vendor snapshot within the tolerances of section 8.3
  - every leak test in section 8.1 passes, including mutation tests
  - the prop table is restricted to seasons with PBP (2025-26 onward); earlier rows are dropped, not imputed
  - arms use three zones only (rim, mid, three); 2025-26 has no shot coordinates, so no corner split enters the backtest
  - share of 2025-26 attempts zoned from text distance or shot type >= 97%; the rest allocated by the stated rule and counted

units:
  A_main_lines:  player x game x stat in {PTS, REB, AST, 3PM}, over/under at the posted line
  B_rungs:       lagged-quantile floor (P10) and ceiling (P90) proxies for high-minute starters and for bench 8-22 min
  C_minutes:     P(shortfall >= 6), P(+6), by role

baseline:
  B0: market-anchored residual model already in the repo (line, price, lagged player distribution, closing spread and total)

arms:                     # frozen before running; each adds to B0
  A1: team shot profile          (5.1: m_3pa_env, m_rim_env, m_3pm_env, m_miss_env)
  A2: transition and half-court  (5.2)
  A3: rebounding                 (5.3)
  A4: position-allowed profile   (5.4)
  A5: on/off and lineup shock    (5.5; non-zero only when status changes after the anchor)
  A6: garbage and pull state     (5.6 + reference-relative rule of 6.1, lambda fitted in-fold)
  A7: all of the above
  N1: placebo: opponent features shuffled across opponents within date        # must show no gain

folds:
  scheme: expanding walk-forward by calendar month
  first_test_month: 2025-12          # first month with >= 300 prior games in 2025-26
  embargo_days: 3
  params_refit: at each fold start, on data ending before the embargo

metrics:
  primary:   delta Brier and delta log loss vs B0, per stat and per unit
  secondary: calibration slope and intercept; reliability by decile; hit rate in flagged cells of section 6.3
  intervals: bootstrap clustered by game AND by date (report both; the wider governs)
  multiplicity: Benjamini-Hochberg across arms x stats x units at q = 0.10; Holm for the promoted claim

gates:
  G1: an arm's delta Brier interval excludes 0 in the pooled test AND has the right sign in >= 2/3 of folds
  G2: no stat or unit is significantly worse
  G3: placebo N1 shows no gain
  G4: for A6, lambda fitted in-fold is > 0 and the flagged-cell hit-rate gap has the predicted sign
  G5: forward confirmation on the vendor layer: >= 30 slate days from 2026-12-27 with the same sign
  promote: only if G1-G5 all pass; otherwise features stay as projection inputs and lambda stays 0

outputs:
  dir: research/matchup_features/cla048_ctg/bt1/
  files: [fold_metrics.parquet, cell_hit_rates.parquet, reconcile.parquet, RESULT.md, prereg.json (hash recorded before run)]
```

**Power [C].** For a hit rate near 0.915 and a flagged cell holding 15% of legs, the detectable gap at 80% power and two-sided 5% is `δ = sqrt(4.789 / N_eff)`, with `N_eff = N / 1.5` for several legs per game.

| Sample | Games | Legs (about 14.6 per game: CLA-021's 11,746 starter-games in 2,421 games × 3 stats) | `N_eff` | Detectable gap |
|---|---:|---:|---:|---:|
| Twin, 2025-26 plus 2026-27 to date | about 1,580 | 23,000 | 15,400 | 1.8 pp |
| Vendor layer, rest of 2026-27 | about 770 | 11,250 | 7,500 | 2.5 pp |
| Vendor layer, 30 slate days (G5) | about 220 | 3,200 | 2,100 | 4.8 pp (sign check only) |

CLA-021 measured pregame state effects of at most 1.4 pp. **The likely outcome is NO EDGE at the pregame rung level.** The test is still worth running once, because arms A1–A4 have not been tested with coordinate-based zones and a position split, and because A6's inputs are needed by the live checkpoint model regardless.

**Prior nulls to respect [R].** CoS-095B (causal NBA impact priors, 0 of 48 out-of-sample groups pass); the `foul_exposure` matchup recipe (not promoted); twenty-plus blowout studies summarised in CLA-021 §3; the teammate-out studies in CLA-024 §2.1. This job must not re-run those designs under new names.

---

## 10. Tickets

| # | Priority | Ticket | Owner | Done when |
|---|---|---|---|---|
| C48-01 | P0 | Record per file in the manifest: URL, garbage-time filter setting, date range, minimum-minutes filter, vendor timestamp. Add the §2.5 exports to the 06:15 PT routine after confirming page names and vendor terms | Data Guardian | Next manifest carries `filter_context`; new files validate |
| C48-02 | P1 | Check whether CtG date filters allow "through day D" exports. If yes and terms allow, pull weekly as-of tables for 2025-26 and 2026-27, labelled `reconstructed` | Data Guardian + owner | Decision recorded |
| C48-03 | P0 | Decisive filter test: complete 2026-27 box coverage (113 games missing locally), then `Σ (box − CtG MIN) / 5` by team against twin garbage minutes | Matchup Engineer | Filter setting confirmed or refuted; result in `reconcile/` |
| C48-04 | P0 | Build the twin (`possessions`, `shots`, `stints`) with five-on-floor and box-minute checks; fit zone boundaries, garbage-rule variant and `τ_tr` by reconciliation | Freebuff | §8.3 passes on the 12-26 snapshot |
| C48-05 | P0 | Implement `core.py` and the §8.1–8.2 tests; assert every vendor column name against the normalised parquet schema | OpenCode | All tests green; schema assertion in CI |
| C48-06 | P1 | Daily differencing job: `gt_share`, `ng_min_last`, `st_gt_team_pg` (vendor form), with gap flags | Matchup Engineer | Three consecutive days produce consistent rows |
| C48-07 | P1 | `st_pull_ratio` by team and side from the twin; report league distribution and season-to-season stability by coach | Freebuff | Table + split-half correlation |
| C48-08 | P1 | Fit shrinkage constants (§5.7) by split-half reliability on the twin | Freebuff | `k` table with intervals |
| C48-09 | P1 | Run CLA-048-BT1 with the prereg hash recorded first | Freebuff | `RESULT.md` with all gates |
| C48-10 | P2 | Refit `Δm_S`, `κ_S` by role with player partial pooling on 2025-26 plus 2026-27; hand to the CLA-021 live checkpoint model (its T6) | NBA Specialist | Parameter rows in `fbg_params` |
| C48-11 | P2 | Shadow logger for the §6.3 flags on the daily pool (`floor_state_risk`, `floor_garbage_dependent`, `ceiling_bench_blowout`), no effect on selection | Slate Planner (shadow) | 30 slate days logged |
| C48-12 | P2 | Complete `through_event_id` for every snapshot from a final-score source | Matchup Engineer | L11 test passes on real data |

---

## 11. Unverified items and risks

| # | Item | Why it matters | Resolved by |
|---|---|---|---|
| U1 | CtG's garbage-time rule, including whether it is sticky | Sets the twin's rule and the meaning of `MIN` | C48-01, C48-04 |
| U2 | Whether the export had the filter on | Everything in §3 is an inference: three checks agree, none is exact | C48-03 |
| U3 | Whether CtG's game count drops garbage-only appearances | Makes `MPG` gaps misleading for bench players | C48-03 (totals by player) |
| U4 | Definitions of `Usage`, `PSA`, `AST%`, `TOV%`, `FT Rate`, zone boundaries, heave exclusion, `Spread Diff` | Column dictionary rows marked U | Vendor glossary; §8.3 reconciliation |
| U5 | Names and columns of the uncaptured pages | §2.5 is from memory | C48-01 |
| U6 | Local coverage is 344 of 457 games; the missing 113 may not be random | §3 tables | C48-03 |
| U7 | 27 of 389 players unmatched in the pilot join | Slight selection in §3.3 | Canonical ids in production |
| U8 | `σ_p = 1.15`, `ρ = 2.08` behind `τ = 5` | On/off weights move by about ±0.05 if these are off by 10% | C48-08 |
| U9 | §3.5 multipliers are associations with the realised state | Misuse outside the mixture double-counts (the error that sank earlier simulators) | §6.3 rule 4; `test_ref_relative_identity` |
| U10 | Vendor terms for recurring capture and for date-range backfill | Legal, not technical | Owner |
| U11 | ESPN integer box minutes | ±0.5 per player-game; unbiased in aggregates, noisy per row | Use PBP seconds in the twin |
| U12 | No market price in any number here | Nothing in this report is an edge claim | §9 |
| U13 | 2025-26 play-by-play has no shot coordinates; I inspected one file per season | Corner-three and exact-distance features cannot be backtested; zone assignment for about a fifth of 2025-26 attempts rests on shot type | C48-04 reports the zoned share; §9 precondition |
| U14 | §3 tables are single-season, one pass, no independent recompute | Treat as a pilot | C48-03, C48-10 |

---

## Appendix A. Reproduction

Files written by this session, all under `research/claude_architect/reports/CLA-048_scripts/`:

| File | Rows | Content |
|---|---:|---|
| `box_extract_2026_27.jsonl` | 344 | Per game: id, date, teams with quarter scores, every player's minutes, points, rebounds, assists, threes, starter flag |
| `ctg_players_offense.jsonl` | 389 | CtG `players_offensive_overview` as JSON lines with ESPN team codes |
| `ctg_vs_box_players.jsonl` | 389 | The join of the two above (name + team), with CtG and box games and minutes |
| `garbage_scoreclock_2026_27.jsonl` | 344 | Per game: score-eligible seconds, repo-rule seconds, action counts by starter / bench inside and outside eligible windows |
| `reproduce.sh` | — | The `jq` commands that built and summarised these files |

Sandbox notes for whoever re-runs it: `jq` over a glob needed the form `cat <glob> | jq …`; `--rawfile` and `--slurpfile` were refused; Python, DuckDB and `awk` were refused. `reproduce.sh` uses shell variables for paths, which this sandbox also refuses, so here its commands must be pasted with the paths written out. Each summary in §3 is one `jq -s` pass over an extract and takes a few seconds.
