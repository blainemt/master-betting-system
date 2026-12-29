# CLA-134 — Walk-forward validation: red-zone snap share (catalog NFL-08)

Claude Architect, Worker 6. Written 2026-12-26 (PT). Research and specification only: no production code, database, order, RFQ, daemon or git state was touched.

Scope: NFL only (the feature exists only for the NFL; nothing here touches soccer, tennis, UFC or any sport outside the six core sports). Standing rules are unchanged by this report: Protected Picks stay enabled on every Kalshi parlay, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, and a capped ceiling rung is replaced by a different player, never by a tighter rung.

Evidence tags: **[M]** measured in this session from files on disk; **[C]** cited from an earlier on-disk study and not recomputed; **[P]** proposal.

---

## 1. Verdict

**Reject for promotion. Log two shadow fields. The exact feature still has to be run in Python before the question is closed.**

| Pipeline | Verdict | Basis |
|---|---|---|
| 90%+ protected YES floors (rush yards, receiving yards, receptions) | **Reject** | 693 floor legs in 2026: top-minus-bottom red-zone tilt tercile +2.5 points, t 0.68. Multi-season stand-in (test seasons 2023–2026), 9,656 legs: +0.4 points, t 0.47, Brier never improved [M] |
| NO ceilings (yardage and receptions) | **Reject** | 3,320 ceiling legs in 2026: 0.0 points, t −0.02. Multi-season stand-in, 52,247 legs: −0.4 points, t −1.25 [M] |
| Touchdown legs (anytime-TD NO, 2+ TD NO, TD-driven breakouts) | **Reject as a selector** | Running backs: right sign, +5.6 points, t 0.99, walk-forward Brier worse. Receivers and tight ends: wrong sign, −6.7 to −10.5 points [M]. Two earlier play-by-play studies reached "no edge" against real prices [C] |
| Tail-total and alt-spread boosters | **Shadow only** | A team "finishing" stand-in separates NO-Over and NO-blowout tails by about 3 points (t −2.3 each) with consistent season signs, but it gives no walk-forward Brier gain and does not clear an 8-test correction [M] |
| Dabble 16-leg accuracy | **No change** | No leg class moved; nothing to re-rank |
| Combo multiplier efficiency | **No change** | No probability changes, so no multiplier changes |
| Pre-bet audit and post-mortem | **Add two shadow fields, no gating** | Section 7 |

Dollar effect of this report: **$0 re-allocated**. No stake, cap or leg choice changes.

Three things a reader should know before relying on the table:

1. **The catalog feature itself was not computed.** Red-zone *snap* share needs the participation file (`offense_players` per play) joined to play-by-play. Both are on disk for 2023–2025 but as parquet and gzip, and this runner refused Python, DuckDB and every gzip reader. Everything measured here uses stand-ins, described in section 3. The catalog already says 2026 has no participation file, so a stand-in is also all the live system could use this season.
2. **The main stand-in covers 94 games of one season.** It is red-zone carries plus targets parsed from ESPN play text. Its test set is 86 games. That is enough to rule out a large effect on floors and ceilings and not enough to rule out a 3-point one.
3. **The multi-season stand-in is weak.** A touchdown-based role measure tracks the play-text measure at only r = 0.12, so its clean null says little about red-zone usage itself.

---

## 2. What was asked and what could be answered

The brief asks whether red-zone snap share improves realised hit rate and calibration on 90%+ legs, protected floors, NO ceilings and tail-total boosters, by chronological walk-forward.

| Question | Answered here? | How |
|---|---|---|
| Is a player's red-zone role stable and different from his overall role? | Yes, on the stand-in | Section 5.1 |
| Does it move touchdown legs? | Yes, on the stand-in, 2026 only | Section 5.2 |
| Does it move 90%+ yardage and reception floors and NO ceilings? | Yes, on the stand-in (2026) and on a weak five-season stand-in | Sections 5.3, 5.4 |
| Does it move tail-total boosters? | Only through a team-level relative (trips and finishing rate) | Section 5.5 |
| Does it line up with real placed legs? | Described; 192 legs in 5 games is too few to test | Section 5.6 |
| Does the participation-based snap share behave differently from the touch-based stand-in? | **No** | Needs the Python job in section 7.1 |
| Does any of it beat a fresh Kalshi quote? | **No** new evidence | Touchdown markets are not recorded in the quote logs [C]; no historical asks for the floor and ceiling legs were joined |

---

## 3. Data and feature definitions

### 3.1 Sources

| Source | Path | Use | Readable here |
|---|---|---|---|
| Participation 2023–2025 | `research/nfl_specialist/ns9_cos028/raw/pbp_participation_{season}.parquet` | The exact feature | No. Column names confirmed from the file footer (`nflverse_game_id`, `play_id`, `possession_team`, `offense_players`) [M] |
| Play-by-play 2023–2026 | same folder, `play_by_play_{season}.csv.gz` | `yardline_100`, rusher and receiver ids | No |
| ESPN game summaries, 2026 | `data/raw/grading/espn_nfl_*.json` (80), `data/_guardian_backfill/2026-12-15/finals/nfl_summary/` (14), `.../2026-12-10/finals_dec10/nfl_summary/` (1) | Play text with `start.yardsToEndzone` | Yes. 94 unique games |
| Weekly player file 2020–2026 | `data/raw/nfl_week_2020..2025.csv`, `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` | Outcomes, touchdowns, field goals by distance | Yes |
| Game table | `CLA-081_scripts/gm.jsonl` | Closing spread and total | Yes |
| Rung probabilities | `CLA-081_scripts/preds.jsonl` | Walk-forward baseline for rush yards, receiving yards, receptions (test seasons 2022–2026) | Yes |
| Tail legs | `CLA-086_scripts/nfl_wf_legs.jsonl` | Tail-total and alt-spread legs with as-of expected rates | Yes |
| Real placed legs | `research/loss_autopsy/legs_all.jsonl` | 192 unique NFL player legs, Dec 14–25 | Yes |

ESPN coverage by week: 7 (1 game), 8 (13), 9 (3), 10 (13), 11 (13), 12 (16), 13 (14), 14 (15), 15 (1), 16 (5) [M].

### 3.2 The exact feature (not computed here) [P]

For team `t`, player `i`, and a set of prior games `W`:

```
plays(z)        = offensive scrimmage plays of t in W with yardline_100 <= z,
                  play_type in {run, pass}, excluding kneels, spikes, two-point tries, no-plays
rz_snap_share   = sum 1[i in offense_players(p)] over plays(20) / |plays(20)|
i10_snap_share  = same with z = 10
i5_snap_share   = same with z = 5
game_snap_share = same with z = 100
rz_snap_tilt    = shrunk(rz_snap_share) - game_snap_share
shrunk(share_z) = (player zone snaps + K_z * game_snap_share) / (team zone snaps + K_z),  K = 15, 8, 5 for z = 20, 10, 5
```

`W` is the team's previous six games of the same season, minimum two. Plays with no participation record leave both numerator and denominator.

### 3.3 Stand-in A: red-zone opportunity share from ESPN play text [M]

A play is kept when its ESPN type is Rush, Rushing Touchdown, Pass Reception, Pass Incompletion, Passing Touchdown, Pass Interception Return or Sack and it has a starting `yardsToEndzone` and possession team. The rusher is the first name in the text after any "reported in as eligible" sentence and any bracketed formation note; the target is the name after "pass … to" or "intended for". Names join to the weekly file on week, team and short name, with a first-initial fallback.

```
opp               = carries + targets
overall_opp_share = player opp / team opp                         (window W)
rz_opp_share      = (player opp inside 20 + 15 * overall_opp_share) / (team opp inside 20 + 15)
i10_opp_share     = (player opp inside 10 +  8 * overall_opp_share) / (team opp inside 10 +  8)
i5_opp_share      = (player opp inside 5  +  5 * overall_opp_share) / (team opp inside 5  +  5)
rz_opp_tilt       = rz_opp_share  - overall_opp_share      ("tilt")
i10_opp_tilt, i5_opp_tilt likewise                         ("tilt10", "tilt5")
```

`W` is the team's last six ESPN-covered games in weeks before the target week, minimum two. Every row is strictly prior to its game.

Extraction check against the official weekly file, 188 team-games [M]:

| Check | Result |
|---|---|
| Carries, ESPN text vs weekly file | 5,125 vs 5,125; equal in 129 team-games, within one in 173 |
| Targets | 5,668 vs 5,653; equal in 130, within two in 185 |
| Red-zone plays | 1,690 (9.0 per team-game) |
| Named red-zone opportunities matched to a player id | 1,531 of 1,532 |
| Inside-5 opportunities matched | 415 of 416 |
| Touchdowns on parsed plays | 459, of which 335 (73%) started inside the 20 |

Trap found and fixed: goal-line plays often begin "X reported in as eligible." The first version of the parser read the lineman as the rusher, which dropped the inside-5 match rate to 346 of 418 (83%) and removed exactly the goal-line carries this feature is about.

Red-zone opportunities by position: running backs 691 carries and 112 targets, wide receivers 20 and 390, tight ends 7 and 186, quarterbacks 119 carries [M].

Feature table: 1,515 player-game rows in weeks 9–16, 959 of them running backs, receivers or tight ends with at least six prior opportunities. A team window holds 33 red-zone opportunities on average and 9 inside the 5. Tilt quantiles (10th, 33rd, 50th, 67th, 90th): −0.049, −0.019, −0.003, +0.011, +0.046 [M].

### 3.4 Stand-in B: touchdown-based scoring role, 2020–2026 [M]

Over the player's previous eight games (same or previous season, minimum four):

```
td_share = (player rush+receiving TDs + 8 * overall_opp_share) / (team rush+receiving TDs + 8)
td_tilt  = td_share - overall_opp_share
```

How well it stands in for stand-in A, on 184 players with 15+ prior opportunities and four or more ESPN games:

| Group | Players | r(tilt A, td_tilt) | r(tilt5 A, td_tilt) | r(red-zone share, TD share) | r(overall share, TD share) |
|---|---:|---:|---:|---:|---:|
| All | 184 | 0.12 | 0.02 | 0.65 | 0.64 |
| RB | 68 | 0.26 | 0.23 | 0.71 | 0.71 |
| WR | 79 | 0.26 | 0.06 | 0.51 | 0.46 |
| TE | 37 | 0.49 | 0.38 | 0.70 | 0.48 |

Touchdown share is predicted as well by overall opportunity share as by red-zone share. Stand-in B is kept only because it is the one player measure that spans several seasons.

### 3.5 Stand-in C: team red-zone trips and finishing rate, 2020–2026 [M]

From the weekly file, per team over its previous eight games (minimum four):

```
short_fga = field-goal attempts under 40 yards (made + missed)   -> snap at or inside about the 22
rz_trips  = (offensive TDs + short_fga) / games
finishing = (offensive TDs + 6.5) / (offensive TDs + short_fga + 10)
game_gt   = rz_trips(home) + rz_trips(away)
game_gf   = mean(finishing(home), finishing(away))
```

3,842 team-games; 2.44 offensive touchdowns and 0.96 short attempts per team-game; league finishing rate 0.717. This is a team-level relative of the topic, not snap share. It is the only way red-zone information could reach a game total.

---

## 4. Walk-forward design

- **No look-ahead.** Every feature uses games before the target week. The only same-day inputs are the closing spread and total.
- **Baselines are themselves out-of-sample.** Yardage and reception rungs use the CLA-081 model fitted on seasons before the test season. The touchdown baseline is a nine-weight logistic (prior TDs, carries, targets, yards, implied team total, position) refitted for each test season 2022–2026 on all earlier seasons.
- **Leg families.** Floor = YES leg whose baseline probability is at least 0.85 (and separately 0.90). Ceiling = NO leg whose baseline probability is at least 0.85 or 0.90. Rungs: rush yards 25/40/50/60/75/100/125; receiving yards 15/25/40/50/75/100/125; receptions 2/3/4/5/6/8/10.
- **Tests.** (a) Residual contrast: mean of (outcome − baseline) in the top feature tercile minus the bottom tercile. (b) Walk-forward Brier change after adding the feature: an offset logistic refitted before each test week (touchdowns, 2026) or an additive tercile shift learned on earlier seasons (five-season and tail tests). Negative Brier change is an improvement.
- **Clustering.** Standard errors are clustered on game (2026 and tail tests) or season-week (five-season player test).
- **Tercile cuts.** Learned on earlier seasons in the multi-season tests. In the 2026-only contrasts the cuts come from the pooled 2026 rows, because one season cannot supply an earlier one; the walk-forward Brier rows beside them do not have that weakness.
- **Population caveat.** The weekly file lists only players with a stat line. Players who dressed and touched nothing are missing, so YES-floor hit rates are upper bounds and NO-leg hit rates are lower bounds.

---

## 5. Results

### 5.1 Is red-zone role stable, and is it different from overall role? [M]

Target: the player's share of his team's red-zone opportunities in the next ESPN-covered game. Rows weighted by the team's red-zone opportunities in that game; clustered on team-game.

| Group | Player-games | r: prior overall share | r: prior red-zone share (shrunk) | r: prior red-zone share (raw) | Tilt coefficient (SE), t | R² overall only → with tilt |
|---|---:|---:|---:|---:|---|---|
| RB + WR + TE | 671 | 0.616 | 0.609 | 0.565 | 0.39 (0.15), 2.69 | 0.379 → 0.389 |
| RB | 210 | 0.530 | 0.537 | 0.507 | 0.46 (0.23), 2.01 | 0.281 → 0.295 |
| WR | 308 | 0.250 | 0.176 | 0.082 | −0.08 (0.17), −0.46 | 0.063 → 0.063 |
| TE | 153 | 0.244 | 0.179 | 0.114 | 0.08 (0.25), 0.31 | 0.059 → 0.060 |

Inside the 5 (next-game share of inside-5 opportunities):

| Group | Player-games | r: prior overall share | r: prior inside-5 share | Tilt5 coefficient (SE), t | R² |
|---|---:|---:|---:|---|---|
| RB + WR + TE | 557 | 0.540 | 0.520 | 0.34 (0.15), 2.37 | 0.292 → 0.301 |
| RB | 174 | 0.453 | 0.439 | 0.34 (0.29), 1.18 | 0.205 → 0.213 |
| WR | 258 | 0.136 | 0.073 | −0.06 (0.19), −0.30 | 0.019 → 0.019 |
| TE | 125 | 0.240 | 0.120 | 0.14 (0.24), 0.59 | 0.058 → 0.061 |

Reading:

- A player's overall opportunity share predicts his next red-zone share as well as his own past red-zone share does.
- For running backs a separate red-zone role exists but is faint: about 40% of a measured tilt carries forward, and it adds one point of R².
- For receivers and tight ends there is no separate red-zone role at this window length. Their measured tilt is noise.

For reference, overall share predicts next-game overall share at r 0.78 (RB 0.67, WR 0.57, TE 0.42).

### 5.2 Touchdown legs [M]

**Baseline, five test seasons.** 21,258 player-games, 2022–2026. Touchdown rate 23.1%. Brier 0.1630 against 0.1774 for the base rate.

| Predicted TD probability | n | Mean predicted | Realised |
|---|---:|---:|---:|
| 5–10% | 566 | 9.2% | 7.2% |
| 10–15% | 5,202 | 12.8% | 10.8% |
| 15–20% | 5,544 | 17.3% | 17.4% |
| 20–30% | 5,530 | 24.3% | 26.8% |
| 30–40% | 2,471 | 34.3% | 37.0% |
| 40–50% | 1,151 | 44.5% | 41.8% |
| 50%+ | 794 | 59.3% | 57.2% |

90%+ NO legs from the same baseline:

| Leg | Bucket | n | Predicted NO | Realised NO |
|---|---|---:|---:|---:|
| NO anytime TD | TD probability ≤ 10% | 566 | 90.8% | 92.8% |
| NO 2+ TDs | 98%+ | 10,680 | 98.8% | 98.8% |
| NO 2+ TDs | 95–98% | 6,134 | 96.9% | 95.9% |
| NO 2+ TDs | 90–95% | 2,696 | 93.1% | 92.5% |
| NO 2+ TDs | under 90% | 1,748 | 82.6% | 85.7% |

NO anytime TD by season: 2022 88.7% (71), 2023 94.4% (108), 2024 91.0% (156), 2025 95.8% (144), 2026 92.0% (87). The 2+ TD probability is a Poisson conversion of the anytime probability. No market price is attached to any row in this table.

**Red-zone add-on, 2026.** 1,220 player-games in 86 games, weeks 9–16. Baseline predicted 22.9%, realised 24.1%, Brier 0.1638. Cells show predicted → realised TD rate. Walk-forward test weeks 13–16 (782 player-games, 49 games).

| Group (n) | Feature | Bottom tercile | Middle | Top tercile | Top − bottom residual (SE), t | Walk-forward Brier change [95% CI] |
|---|---|---|---|---|---|---|
| All (1,220) | tilt | 23.2 → 26.5 | 19.6 → 16.0 | 26.0 → 29.7 | +0.3 (2.7), 0.12 | +0.0003 [−0.0006, +0.0013] |
| All | tilt10 | 23.0 → 28.8 | 18.9 → 16.0 | 26.9 → 27.5 | −5.1 (2.9), −1.79 | +0.0010 [−0.0003, +0.0023] |
| All | tilt5 | 23.8 → 29.5 | 18.3 → 16.3 | 25.8 → 25.4 | −6.0 (2.5), −2.39 | −0.0002 [−0.0010, +0.0007] |
| RB (330) | tilt | 26.1 → 25.2 | 25.8 → 22.9 | 39.9 → 44.6 | +5.6 (5.6), 0.99 | +0.0023 [−0.0039, +0.0085] |
| RB | tilt10 | 23.5 → 26.1 | 26.6 → 22.0 | 41.7 → 44.6 | +0.2 (6.3), 0.03 | +0.0071 [−0.0011, +0.0152] |
| RB | tilt5 | 25.1 → 25.2 | 25.1 → 23.9 | 41.6 → 43.6 | +1.9 (5.9), 0.32 | +0.0030 [−0.0003, +0.0064] |
| WR + TE (750) | tilt | 23.6 → 29.9 | 19.6 → 17.7 | 20.1 → 19.6 | −6.7 (3.3), −2.04 | −0.0005 [−0.0021, +0.0011] |
| WR + TE | tilt10 | 23.8 → 31.9 | 19.1 → 17.3 | 20.4 → 18.0 | −10.5 (3.9), −2.68 | −0.0014 [−0.0043, +0.0014] |
| WR + TE | tilt5 | 24.6 → 30.2 | 18.1 → 19.4 | 20.6 → 17.6 | −8.6 (3.6), −2.39 | −0.0009 [−0.0038, +0.0021] |

Reading:

- **Running backs:** the sign is the expected one and the size is not established. Adding the feature made walk-forward Brier worse in all three versions.
- **Receivers and tight ends:** the sign is the opposite of the hypothesis. Players whose red-zone share had run *below* their overall share scored more often than the baseline predicted. This fits section 5.1: their tilt does not persist, so a low reading marks a player whose recent touchdown count understates his role. The walk-forward coefficient was negative in all four test weeks in all three versions, but no Brier interval excludes zero.
- **Practical rule:** for receivers and tight ends, use overall target share and ignore red-zone share. Do not read a high recent red-zone share as a touchdown signal.

90%+ touchdown NO legs in 2026 by inside-5 tilt:

| Leg | Low tilt5 | Middle | High tilt5 |
|---|---|---|---|
| NO anytime TD, TD probability ≤ 12% (predicted NO about 89.7%) | 81.8% (11) | 94.3% (88) | 86.5% (37) |
| NO 2+ TDs at 90%+ (predicted → realised) | 96.8 → 97.5% (315) | 98.2 → 98.5% (410) | 97.3 → 97.9% (389) |

Nothing separates. The first row has too few legs to read.

### 5.3 Protected floors and NO ceilings, 2026, stand-in A [M]

4,013 legs from 773 player-games in 86 games. Cells show predicted → realised hit rate by tilt tercile.

| Family | Threshold | Feature | Legs | Bottom tercile | Middle | Top tercile | Top − bottom residual (SE), t |
|---|---|---|---:|---|---|---|---|
| YES floors, all markets | 0.85 | tilt | 693 | 91.7 → 89.8 | 90.5 → 92.9 | 90.0 → 90.5 | +2.5 (3.7), 0.68 |
| YES floors, all markets | 0.85 | tilt5 | 693 | 91.7 → 90.6 | 90.1 → 89.9 | 90.4 → 92.6 | +3.3 (3.7), 0.89 |
| YES floors, all markets | 0.90 | tilt | 361 | 93.8 → 91.8 | 93.7 → 90.7 | 93.0 → 90.9 | −0.1 (4.9), −0.02 |
| YES floors, all markets | 0.90 | tilt5 | 361 | 93.8 → 90.2 | 93.2 → 90.7 | 93.5 → 92.6 | +2.7 (5.0), 0.53 |
| NO ceilings, all markets | 0.85 | tilt | 3,320 | 94.5 → 94.9 | 95.0 → 94.8 | 94.7 → 95.0 | −0.0 (1.2), −0.02 |
| NO ceilings, all markets | 0.85 | tilt5 | 3,320 | 94.4 → 94.7 | 95.3 → 94.7 | 94.6 → 95.3 | +0.4 (1.4), 0.30 |
| NO ceilings, all markets | 0.90 | tilt | 2,701 | 96.2 → 96.8 | 96.7 → 96.1 | 96.5 → 97.1 | +0.1 (1.0), 0.05 |
| NO ceilings, all markets | 0.90 | tilt5 | 2,701 | 96.1 → 96.2 | 96.8 → 96.7 | 96.4 → 97.1 | +0.6 (1.2), 0.52 |

By market (top − bottom residual in points, t in brackets):

| Family, threshold | Feature | Rush yards | Receiving yards | Receptions |
|---|---|---|---|---|
| Floors 0.85 (113 / 261 / 319 legs) | tilt | −2.2 (−0.50) | +5.0 (1.00) | +3.4 (0.73) |
| Floors 0.85 | tilt5 | −3.0 (−0.67) | +4.6 (1.14) | +2.0 (0.38) |
| Floors 0.90 (59 / 149 / 153) | tilt | −4.6 (−0.83) | −2.7 (−0.59) | +2.2 (0.28) |
| Floors 0.90 | tilt5 | −9.9 (−1.46) | +0.3 (0.06) | +11.6 (1.69) |
| Ceilings 0.85 (728 / 1,257 / 1,335) | tilt | −0.9 (−0.34) | +0.3 (0.14) | +1.3 (0.81) |
| Ceilings 0.85 | tilt5 | +0.1 (0.02) | +0.7 (0.34) | +0.4 (0.26) |
| Ceilings 0.90 (558 / 1,025 / 1,118) | tilt | −1.9 (−1.02) | +0.4 (0.24) | +1.2 (0.95) |
| Ceilings 0.90 | tilt5 | −1.3 (−0.51) | +1.6 (0.91) | +0.2 (0.17) |

32 contrasts, none at |t| ≥ 1.96; the largest is 1.69. The two rushing-floor cells at 0.90 lean the way the hypothesis says (goal-line-heavy backs have less safe yardage floors: −4.6 and −9.9 points) but rest on 59 legs.

Side observation: 2026 floors rated 0.90+ in weeks 9–16 hit 91.1% against 93.5% predicted (361 legs). The baseline ran about 2 points hot here whatever the tilt.

### 5.4 Floors and ceilings, 2022–2026, stand-in B [M]

78,128 legs in 2022–2026; test seasons 2023–2026 (82 weeks). Tercile cuts and shifts learned on earlier seasons only.

| Family | Threshold | Legs | Predicted | Realised | Brier change [95% CI] | Top − bottom residual (SE), t | Season signs 2023→2026 |
|---|---|---:|---:|---:|---|---|---|
| YES floors, all | 0.85 | 9,656 | 90.7% | 91.1% | +0.00005 [−0.00001, +0.00010] | +0.4 (0.9), 0.47 | +, +, −, + |
| YES floors, all | 0.90 | 5,274 | 93.3% | 93.4% | +0.00014 [−0.00001, +0.00030] | −0.5 (1.1), −0.48 | −, −, −, + |
| Rush-yard floors | 0.90 | 660 | 92.9% | 92.9% | +0.00007 [−0.00025, +0.00040] | +3.7 (2.6), 1.42 | −, +, +, + |
| Receiving-yard floors | 0.90 | 2,114 | 93.7% | 93.6% | +0.00005 [−0.00014, +0.00025] | −1.7 (1.3), −1.31 | −, +, −, + |
| Reception floors | 0.90 | 2,500 | 93.2% | 93.3% | +0.00025 [+0.00008, +0.00041] | −0.2 (1.3), −0.17 | +, −, −, + |
| NO ceilings, all | 0.85 | 52,247 | 94.8% | 94.7% | +0.00001 [−0.00002, +0.00003] | −0.4 (0.4), −1.25 | −, −, +, − |
| NO ceilings, all | 0.90 | 42,546 | 96.5% | 96.4% | 0.00000 [−0.00001, +0.00002] | −0.3 (0.3), −0.92 | −, −, +, − |
| Receiving-yard ceilings | 0.90 | 15,839 | 96.6% | 96.3% | +0.00001 [−0.00004, +0.00006] | −0.7 (0.5), −1.54 | −, −, +, − |

All 16 cells tested (the eight above plus the 0.85 and remaining per-market rows) had a Brier change of zero or worse, and none reached |t| 1.96. Two useful by-products: the CLA-081 baseline is calibrated at 90%+ over four test seasons (floors 93.3% predicted, 93.4% realised; ceilings 96.5% and 96.4%), and a touchdown-heavy scoring role does not weaken yardage legs.

Because stand-in B tracks stand-in A at r 0.12, this table rules out a scoring-role effect. It is weak evidence about red-zone usage as such.

### 5.5 Tail-total and alt-spread boosters, stand-in C [M]

Test seasons 2022–2026, 1,367 games. Leg classes from CLA-086: `TC` NO Over (close + 17/21/24/28), `TF` YES Over (close − 14/17/21), `SF` NO favourite by more than spread + 17/21/24/28, `SD` NO underdog by 14/17/21/24. Baseline is the as-of class rate by wind bucket. T1 to T3 are feature terciles with cuts from earlier seasons.

| Class (legs) | Feature | Hit rate T1 / T2 / T3 | T3 − T1 residual [95% CI] | After total × spread control: T3 − T1 [95% CI], t | Brier change vs control [95% CI] |
|---|---|---|---|---|---|
| TC (5,468) | finishing `gf` | 95.1 / 92.3 / 91.9 | −3.2 [−6.0, −0.5] | −3.2 [−5.9, −0.4], −2.26 | −0.00002 [−0.00021, +0.00016] |
| TC | trips `gt` | 93.6 / 93.9 / 91.9 | −1.8 [−4.9, +1.4] | −1.8 [−4.9, +1.4], −1.11 | +0.00005 [−0.00009, +0.00019] |
| SF (5,468) | finishing `gf` | 96.7 / 95.2 / 93.6 | −3.0 [−5.2, −0.8] | −2.6 [−4.8, −0.4], −2.31 | +0.00008 [−0.00003, +0.00020] |
| SF | trips `gt` | 96.3 / 95.5 / 93.4 | −2.9 [−5.4, −0.4] | −2.4 [−4.9, +0.1], −1.87 | −0.00003 [−0.00017, +0.00010] |
| TF (4,101) | trips `gt` | 93.6 / 93.0 / 91.3 | −2.2 [−5.4, +0.9] | −1.2 [−4.3, +2.0], −0.71 | −0.00009 [−0.00024, +0.00005] |
| TF | finishing `gf` | 92.3 / 93.7 / 92.5 | +0.2 [−2.6, +3.1] | +0.9 [−1.9, +3.8], 0.64 | +0.00012 [−0.00008, +0.00031] |
| SD (5,468) | trips `gt` | 96.6 / 95.9 / 96.9 | +0.2 [−1.8, +2.1] | +0.7 [−1.3, +2.6], 0.68 | +0.00007 [−0.00002, +0.00016] |
| SD | finishing `gf` | 97.0 / 95.4 / 96.8 | −0.4 [−2.1, +1.4] | −0.1 [−1.8, +1.7], −0.09 | +0.00016 [−0.00003, +0.00036] |

Season-by-season T3 − T1 (2022 → 2026, before the control):

- TC with `gf`: −1.7, −2.0, −3.0, −4.1, −5.0. All five negative.
- SF with `gt`: −4.6, −3.9, −2.7, −1.1, −1.5. All five negative.
- SF with `gf`: −5.2, −4.0, −6.8, +2.6, −3.3.

The closing total on its own does not produce the pattern (T3 − T1: TC +0.5, SF −0.5).

Reading:

- When both teams have been finishing red-zone trips with touchdowns instead of short field goals, NO-Over tail legs and NO-blowout legs hit about 3 points less often (roughly 92% against 95% for TC, 93.6% against 96.7% for SF). A plausible mechanism is that points arriving in sevens widen the score distribution for a given total.
- The evidence does not meet a promotion bar. Eight feature-by-class tests were run; clearing them jointly needs |t| ≥ 2.73 and the best two are 2.3. Adding the shift did not improve walk-forward Brier in any class once total and spread size were controlled. Before that control one cell (TF with trips) showed a borderline gain, −0.00021 [−0.00041, −0.00000], which fell to −0.00009 [−0.00024, +0.00005] after it.
- CLA-127 found a similar "two good offences break NO-Over and NO-blowout legs" pattern that came from 2022–2023 only. This one is steadier across seasons, and may be the same effect seen through a different lens.
- Size in dollars: at a leg bought at 93.3¢ that truly hits 91.9%, the shortfall is about $1.50 of expected value per $100 staked on that leg alone. It matters only inside long combos, and only if it is real.

Verdict: shadow only, with a pre-registered confirmation test (section 8).

### 5.6 Real placed legs, Dec 14–25 [M]

192 unique placed NFL player legs in the autopsy ledger, from five games. 190 joined to stand-in A (NE–KC 90, LA–SEA 78, BUF–DEN 11, SF–LAC 8, PIT–JAX 3).

| Family | Legs | Hit | Mean ask |
|---|---:|---:|---:|
| NO ceilings (receptions, receiving yards, rush yards) | 102 | 90.2% | 87.9¢ |
| NO touchdown (anytime and 2+) | 28 | 85.7% | 85.7¢ |
| YES floors, protected and standard | 60 | 80.0% | 82.1¢ on the 43 with a recorded ask (those hit 76.7%) |

Split by the sign of the red-zone tilt:

| Family | Tilt below 0 | Tilt 0 or above |
|---|---|---|
| NO ceilings | 35 of 39 (89.7%), ask 87.9¢ | 55 of 61 (90.2%), ask 87.8¢ |
| YES floors | 25 of 28 (89.3%), ask 82.2¢ | 23 of 32 (71.9%), ask 82.0¢ |
| NO touchdown | 11 of 13 | 13 of 15 |

Split by red-zone opportunity share: NO ceilings 19 of 23 (82.6%) at 0.12 or more against 71 of 77 (92.2%) below; YES floors 9 of 13 against 39 of 47.

These splits are not evidence. Six of the nine YES-floor misses in the positive-tilt group are two receivers in one game (four legs on one player, two on another, both NE–KC), and three of the four high-share ceiling misses are one running back in the same game. With five games there is no usable error bar. The table is here so the post-mortem has the join.

Two things the ledger does show:

- Anytime-TD NO legs are being placed (28 unique, Dec 17–25) while the standing research verdict is to avoid them (section 5.7). They went 24 of 28 at an 85.7¢ average ask, which is break-even before fees.
- The ledger `team` field is empty on many of these rows. A first join that trusted it matched 130 legs; parsing the team from the ticker's player code matched 190. A join on the `team` field silently drops about a third of the legs.

### 5.7 Earlier studies on real play-by-play [C]

Two Freebuff jobs (run with Python on the 2023–2026 play-by-play) already built red-zone, inside-10 and inside-5 carry, target and touch shares plus lagged whole-game snap share. Neither used the participation file, so neither tested snap share proper. Numbers are from their result files, not recomputed.

| Study | Test | Result |
|---|---|---|
| `nfl-03_attd_walkforward_redzone_goal_line_vulture.json` | Model with red-zone features vs base rate, 2024 (5,785) and 2025 (5,977) | Brier 0.1371 vs 0.1540; 0.1362 vs 0.1498 |
| same | vs Kalshi, week 15 2026, 284 markets in 16 games | Model 0.1736, market 0.1694. Market better |
| same | vs Underdog, weeks 8–15 2026, 1,853 quotes | Model 0.1205, market 0.1196. Tie |
| same | Anytime-TD NO at NO ask ≥ 80¢, 179 legs, one week | Hit 82.7% against an 89.7¢ mean ask (90.9¢ with the fee): −8.2 points after the fee [−13.7, −3.3] |
| same | Goal-line "vulture" features removed, 11,762 rows | Brier change 0.0001 [−0.0003, +0.0005]. No contribution |
| `fbq692_nfl_f3_attd_rb_inside_10_touch_share_vs_qb_rush_vulture.json` | Lead backs with a vultured goal line vs bell-cows | TD rate −6.8 points [−17.4, +3.1] in 2024; −12.4 [−25.6, −0.5] in 2025. Adding the feature blocks did not improve Brier |
| both | Verdict | "NO EDGE"; "AVOID ATD NO stands" |

Both studies also record that `KXNFLTD` is absent from the quote-time log and the forward tracker, so no touchdown result can be checked against a fresh quote across 15+ dates.

The bell-cow gap in the second study agrees in sign with the running-back row in section 5.2. Red-zone usage does carry touchdown information for lead backs. It has not been shown to carry information the price lacks.

### 5.8 Dabble 16-leg slips and combo multipliers

No Dabble NFL leg was re-graded here. Since no leg class moved, there is no re-ranking to apply to the 16 legs and no change to combo multiplier estimates. The one candidate that could later matter for long combos is the tail flag in section 5.5, which touches game-total boosters and not Dabble player legs.

---

## 6. Why the feature is not promoted

1. **It mostly restates overall role.** Next-game red-zone share is predicted by overall opportunity share at r 0.62 and by past red-zone share at r 0.61. The separate component is small for running backs and absent for receivers and tight ends.
2. **The legs we place most are yardage and reception legs, and a red-zone snap is a short-field snap.** Neither 693 floors nor 3,320 ceilings in 2026 moved, and neither did 9,656 floors and 52,247 ceilings over four test seasons on the weaker stand-in.
3. **Where it should matter most, touchdown legs, it failed in walk-forward** and pointed the wrong way for receivers.
4. **Nothing was shown against a price.** The earlier studies with real asks found the market at least as good.
5. **The exact feature could still differ.** Snap share sees players who are on the field without touching the ball (blocking tight ends, decoy receivers, the back who plays between the 20s and leaves at the goal line). The touch-based stand-in cannot see them. Section 7.1 closes that gap.

---

## 7. Implementation

### 7.1 Job to run the exact feature [P]

`research/claude_architect/reports/CLA-134_scripts/rz_snap_share_prototype.py` implements section 3.2 with pandas: it loads play-by-play and participation for 2023–2025, counts snaps and opportunities per player per game overall and inside the 20, 10 and 5, then emits strictly-prior six-game window rows. **It has not been executed**; this runner could not run Python. It asserts the point-in-time rule and prints participation coverage per season.

Tests to run on its output, in this order, with test seasons 2024 and 2025:

| Step | Test | Pass mark |
|---|---|---|
| 1 | Distinctness: next-game red-zone snap share on prior game snap share plus `rz_snap_tilt` | Tilt coefficient ≥ 0.5 with team-game-clustered t ≥ 3, for at least one position group |
| 2 | Agreement: correlation of `rz_snap_tilt` with `rz_opp_tilt` | Report only. If above 0.8, the 2026 stand-in is adequate and steps 3–4 can use it |
| 3 | Legs: sections 5.2–5.4 repeated with `rz_snap_tilt`, `i5_snap_tilt` | Section 8, P1 |
| 4 | Leak canary: the same legs with full-season shares in place of as-of shares | Report beside step 3. Earlier briefs found a season snapshot inflates effects two to four times |
| 5 | Fallback: predict 2025 using 2024 shares only | Tells us what a stale participation file is worth in a season with none |

About 816 regular-season games sit in the 2023–2025 files. Detecting a 5-point touchdown-rate gap for running backs at t 2.8 needs roughly 850 games at the noise level measured here (5.6 points of standard error on 86 games), so the backfill is about large enough for that one question and no larger.

### 7.2 Pseudocode for the 2026 stand-in (what a live shadow would run) [P]

```
inputs : play rows for the season so far  (game_id, week, posteam, yards_to_endzone,
                                           play_kind in {run, pass, sack}, rusher_id, target_id)
         decision game G for team T in week w

hist   = T's games with week < w, most recent 6            # strictly prior
if len(hist) < 2: emit nulls and stop

for each player i with an opportunity in hist:
    opp_all   = carries + targets in hist
    overall   = opp_all / team opp_all
    for z, K in {(20, 15), (10, 8), (5, 5)}:
        opp_z   = carries + targets starting at yards_to_endzone <= z
        share_z = (opp_z + K * overall) / (team opp_z + K)
        tilt_z  = share_z - overall
    emit row (section 7.3)

text-source guard: strip "… reported in as eligible." and bracketed formation notes
                   before reading the rusher name; reject the game if parsed team
                   carries differ from the official total by more than 2
```

Team tail flag:

```
for team T before game G: last 8 games (same or previous season), need >= 4
    finishing = (off_TDs + 6.5) / (off_TDs + short_FGA + 10)      # short = under 40 yards
game_gf  = mean of the two teams' finishing
td_heavy = game_gf >= the top-tercile cut from all earlier seasons
```

### 7.3 Shadow-output schema [P]

One JSON line per player-game, written before kickoff, never read by the gate:

| Field | Type | Meaning |
|---|---|---|
| `asof_ts` | ISO-8601 UTC | When the row was computed |
| `season`, `week`, `game_id`, `team` | int, int, str, str | nflverse keys |
| `gsis_id`, `player`, `pos` | str | Player |
| `src` | `participation` \| `pbp_opp_proxy` \| `espn_text_proxy` | Which definition produced the row |
| `window_games` | int | Prior team games used (2–6) |
| `rz_team_plays`, `i5_team_plays` | int | Denominators in the window |
| `game_snap_share`, `rz_snap_share`, `i10_snap_share`, `i5_snap_share`, `rz_snap_tilt`, `i5_snap_tilt` | float or null | Null unless `src = participation` |
| `overall_opp_share`, `rz_opp_share`, `i10_opp_share`, `i5_opp_share`, `rz_opp_tilt`, `i10_opp_tilt`, `i5_opp_tilt` | float | Section 3.3 |
| `parse_ok` | bool | Text source passed the carries check |

One JSON line per game:

| Field | Type | Meaning |
|---|---|---|
| `game_id`, `asof_ts` | str | |
| `home_finishing8`, `away_finishing8`, `home_rz_trips8`, `away_rz_trips8` | float | Section 3.5 |
| `game_gf`, `game_gt` | float | |
| `td_heavy_flag` | bool | Both-team finishing in the top tercile of earlier seasons |
| `gf_cut_used` | float | The cut, so the flag can be re-derived |

Two fields for the pre-bet audit and the post-mortem leg record, logged only:

| Field | On which legs | Value |
|---|---|---|
| `rz_opp_tilt` | NFL player legs | From the player row |
| `td_heavy_flag` | NFL total and spread tail legs (`KXNFLTOTAL`, `KXNFLSPREAD`, `KXNFLTEAMTOTAL`) | From the game row |

The audit must print them and must not change `action`. The post-mortem should tabulate misses by each field monthly.

---

## 8. Promotion criteria [P]

**P1. Player legs, exact feature.** All four required:

1. Step 1 of section 7.1 passes for the position group in question.
2. Adding the feature to the production leg probability lowers Brier on legs rated 90%+ with a season-week-clustered 95% interval that excludes zero pooled, and the same sign in each test season.
3. On at least 300 real quoted legs across at least 15 slate dates, with quotes under 5¢ wide, flagged legs miss the fresh Kalshi mid by at least 2 points with the interval excluding zero.
4. The leak canary (step 4) is reported next to the as-of result.

**P2. Tail flag.** Both required:

1. Out-of-sample replication on seasons 2010–2019 (the tail-leg file already covers them; the weekly kicking file must be downloaded for those years): `td_heavy` T3 − T1 residual on `TC` and on `SF` at or below −2 points with game-clustered t at or below −2.73 for each.
2. Walk-forward Brier change on those seasons negative with an interval excluding zero.

If both pass, the first live use is a veto, not a tilt: do not use a NO-Over or NO-blowout tail booster in a `td_heavy` game, and replace it with a booster from another game.

**Kill rules.** Drop the tail flag if the 2010–2019 contrast is above −1 point on either class. Drop the player feature if step 1 fails for running backs.

**What will not confirm it.** One more live season cannot: a season has about 272 games, which gives a standard error near 3 points on the tail contrast, the size of the effect itself.

---

## 9. Limitations

- The catalog feature (snap share from participation) was not computed. Every player-level number here is opportunity share.
- Stand-in A covers 94 games of 2026 and none before week 7. Windows hold two to six games.
- Tercile cuts in the 2026 contrasts are in-sample.
- Short-name joins can merge two players on one team with the same initial and surname. Totals reconcile, so this is rare, but it was not audited player by player.
- The weekly file omits players with no stat line (section 4).
- The touchdown baseline was built for this brief and is not the production model. No production NFL touchdown probability was scored.
- The team stand-in counts short field-goal attempts, so a drive that ends in a turnover or on downs inside the 20 is not a trip. Offensive touchdowns from outside the 20 are counted as trips (27% of parsed touchdowns in 2026 started outside the 20).
- The tail baseline is a class rate by wind bucket, not a market price. The control for total and spread size was added as a coarse nine-cell table.
- No Kalshi ask was attached to any backtest leg. Section 5.6 is the only table with prices.
- NCAAF was not examined. ESPN college summaries carry the same `yardsToEndzone` field, so stand-in A could be ported, but the play text differs.

---

## 10. Reproduction

Folder: `research/claude_architect/reports/CLA-134_scripts/`. `README.md` lists every program in run order with golden values.

| File | Rows | Content |
|---|---:|---|
| `espn_rz_raw.jsonl` | 190 | Per game-team: red-zone play counts and per-name carries and targets by zone (one game appears twice across the two source folders) |
| `rz_tg.jsonl` | 188 | De-duplicated, joined to player ids and official totals |
| `pgt.jsonl` | 37,778 | Player-games 2020–2026 with touchdowns and first downs |
| `tdfeat.jsonl` | 32,385 | As-of touchdown, volume and scoring-role features |
| `tdpred.jsonl` | 21,263 | Five coefficient rows plus 21,258 walk-forward touchdown probabilities |
| `rzf.jsonl` | 1,515 | Stand-in A feature rows for 2026 |
| `trz.jsonl` | 3,818 | Team-game offensive touchdowns and short field-goal attempts |
| `rz_snap_share_prototype.py` | — | Unexecuted pandas prototype of the exact feature |

All computation was done with single-line `jq` programs because Python, DuckDB and gzip readers were refused in this runner. Where Python is available, port the programs to pandas; the logic is the specification.
