# CLA-153: Walk-Forward Validation — Pregame projected PP1 unit changes (NHL)

Claude Architect, Worker 8. Written 2026-12-27 (session started 11:54 PM PT on Dec 26). Research only: nothing was placed, no production file was edited, no database was opened.

## 1. Verdict

**Reject for placement. Keep three flags in shadow. Fix the capture job before this topic is tested again.**

A change in a team's first power-play unit (PP1) does not improve the hit rate or calibration of our 90%+ legs once the Kalshi ask is the baseline. The one large effect found is against our own raw NHL forecast, not against the market.

| Use | Result | Decision |
|---|---|---|
| Leg probability offset for players promoted to PP1 | Raw production forecast is 9.1 ± 2.5 points too low on points 1+ for these players, stable over three date blocks. Against the Kalshi ask the same players' NO legs hit 2.0 ± 2.5 points **above** the ask (112 legs) | Reject for placement. Hand to the NHL model owner as a model-side feature (shadow) |
| Veto on NO ceilings for promoted players | Model-90%+ NO points legs miss 4.4 ± 1.5 points more than modelled (556 legs). Real legs at a 90c+ ask: 23 of 26 hit against a 92.0c ask | Reject (26 real legs cannot carry a veto) |
| Prefer NO ceilings on players demoted from PP1 last game | Real legs +4.6 ± 2.1 points above the ask (86 legs, 9 dates, both halves positive). No effect against the production forecast | Shadow tag only; found among about twenty cells |
| Veto on NO ceilings at 90c+ for any current PP1 member (the level, not the change) | 141 legs hit 85.1% against a 92.4c ask on Dec 3–11 (−7.3 ± 2.9, both halves). On Dec 16–17 the same flag went 21 for 21 | Shadow tag only; not confirmed forward |
| Vacancy promotions (a PP1 player sits, someone moves up) | 39 of 489 team-games; the predicted replacement was on the unit 60.5% of the time; 32 forecast rows | Not testable at this sample |
| Protected YES floors | Production never gives points 1+ a 90% probability, and no real YES leg exists for a promoted player. Shots floors (1+ or 2+) at model 90%+: promoted players 30 of 32 | No evidence either way |
| Tail-total boosters | Fresh PP1 vacancy: game total −0.44 ± 0.45 against the close (36 games); sign flips between halves; NO Over (close + 3) 88.9% vs 88.2% | Reject |
| Dabble 16-leg slips | 18 graded legs on promoted players, 12 on demoted | Not testable |
| Walk-forward Brier, all rungs | Class offsets 0.12016 vs 0.11999 for a plain global offset (worse by 0.00014 ± 0.00006 against the level arm) | Reject |

Two things limit how far this goes:

- **The real topic was tested through a stand-in.** No readable history of pregame projected units exists. The stand-in is the realised unit from each team's previous game, built from ESPN power-play ice time. It reproduces tonight's unit with 83% accuracy, so it carries most of what a projection page would show, but not same-day news.
- **The DailyFaceoff archive on disk is not a pregame record.** 16 of its 21 captures ran between 5:43 PM and 8:02 PM PT on the slate day, after most games had started; the three afternoon captures fall on days with no NHL games (section 2.2).

No stake changes are proposed ($0 moved). Every recommendation below is a log field.

## 2. Data

### 2.1 What was used

| Source | Content | Size |
|---|---|---|
| `data/raw/grading/espn_nhl_*.json` | ESPN game summaries with power-play ice time per skater (`powerPlayTimeOnIce`) | 317 games, Oct 28–Dec 17 and Dec 26; 11,412 skater-games |
| `CLA-068_scripts/games.jsonl` | NHL schedule to Dec 22, used to find each team's true previous game | 600 games |
| `CLA-068_scripts/joined.jsonl` | Production v3 shots and points probabilities per player-game (from `data/predictions/nhl_*.json`) | 12,861 player-games; 10,708 joined |
| `CLA-060_scripts/ft_legs.jsonl`, `ft_results.jsonl` | Real Kalshi `KXNHLPTS` legs with the last pre-game ask, tracker model probability and settlement | 2,136 graded legs; 1,647 joined |
| `CLA-089_scripts/dabble_nhl_states.jsonl` | Graded Dabble NHL legs | 445 legs; 398 joined |

ESPN and NHL box scores agree on points for 100% of joined rows and on shots for 99.85%. Outcomes use the NHL value.

The ESPN files cover 306 of the 360 games played between Oct 28 and Dec 17 (85%), plus 11 games on Dec 26. Because some games are missing, a team's "previous game" is checked against the full schedule. The **primary sample** keeps only team-games whose previous real game is in the ESPN set: 489 team-games, of which 402 also have enough history for every label (7,236 skater-games; 7,028 with a production forecast, 40 slate dates from Oct 29 to Dec 11).

### 2.2 What could not be used

- **DailyFaceoff line pages** (`data/raw/lineups/dailyfaceoff/<date>/*.html.gz`, 21 dates, 667 pages) are gzipped. Every gzip reader and Python were refused in this runner, so the pages were not opened.
- Their capture times are in `data/raw/lineups/runs/*.json`. The capture for Nov 24 started at 03:46 UTC on Nov 25, which is 7:46 PM PT on the slate day. In total 16 captures ran between 5:43 PM and 8:02 PM PT (I checked the date part on four of them and assume the rest follow the same pattern), three ran near 2 PM PT (Nov 26, Dec 24, Dec 25), and two wrote zero rows (Dec 8, Dec 23). The schedule has no games on Nov 26, and Dec 24–25 are after its last row, so the three afternoon captures do not give a pregame slate.
- A page saved after puck drop shows the lineup that actually played, so it would leak if treated as a projection. Of 132 ESPN games dated Nov 24 to Dec 11, about 106 started before 6 PM PT and about 26 at 6 PM PT or later. At best roughly one game in five was captured before it began; a per-game comparison against each capture time was not done.
- `research/nhl/goalie_features_cache/nhl_games.pkl` (the production power-play ice-time history) is a pickle and was not read.
- No SQLite database was opened. Web access is withheld in this runner, so nothing was fetched.

### 2.3 What production already has

`models/v2/nhl/v3_features.py:38-43` (121 lines when read) builds `pp1`, `pp2`, `pp_rank` and `pp_team_share` from a decayed mean of each player's power-play ice time (`decay(h,'pp',3,1)`) ranked against team-mates' last-five-game means. So the forecast already knows the PP1 **level**. A one-game change moves a decayed mean only part of the way, which is the gap this brief tests.

The Dec 25 specialist checkpoint (`research/nhl/oos_toi_pp_alt_2026-12-25/run.py`, docstring) reports that the `pp` column is empty for every skater row dated Dec 9 or later because the fallback box score has no power-play split. I could not re-check that (pickle), but if it holds, the production PP features have been stale since Dec 9. Section 8 lists it as a ticket.

## 3. Feature definitions

All fields use only games before the one being predicted.

- **Team PP seconds** in a game: sum of skater PP seconds divided by 5.
- **Unit of a game**: the five skaters with the most PP seconds (ties broken by total ice time), defined only when team PP seconds ≥ 120.
- **Last-game unit**: the unit of the team's previous game.
- **Base unit**: the five skaters with the most total PP seconds over the five games before the previous one (at least three games needed).
- **Vacancy**: a last-game unit member who is not dressed tonight. Dressed status comes from tonight's box score, which a pregame lineup would also show for most players but not for game-time decisions. This favours the feature slightly.
- **Vacancy promotee**: for each vacancy, the dressed skater of the same position group (forward or defence) outside the last-game unit with the most PP seconds per game over the last five games.

Each dressed skater gets one label:

| Label | Rule | Primary rows with a forecast |
|---|---|---|
| Incumbent | in last-game unit and base unit | 1,444 |
| Promoted last game | in last-game unit, not in base unit | 378 (177 players) |
| Demoted last game | in base unit, dressed last game, not in last-game unit | 261 |
| Incumbent, unit-mate out | incumbent on a team with a vacancy | 104 |
| Vacancy promotee | predicted to fill a vacancy | 32 |
| Returning | in base unit, missed last game, dressed tonight | 14 |
| Not PP1 | none of the above | 4,795 |

The "projected unit" of this stand-in is the last-game unit minus absentees plus promotees. "PP1 member" in section 6.2 means the first, second or fourth row of the table.

## 4. Does the stand-in describe tonight's unit?

Primary sample, team-games where tonight's unit is defined.

| Group | Skater-games | On tonight's unit |
|---|---|---|
| In last-game unit and dressed | 2,252 | 85.1% |
| Incumbent | 1,489 | 88.9% |
| Promoted last game | 344 | 59.9% |
| Demoted last game | 249 | 44.6% |
| Vacancy promotee | 38 | 60.5% (mean 50% of team PP time) |
| Everyone else | 5,954 | 5.9% |

- The projected unit names 83.1% of tonight's actual unit members; the base unit alone names 77.6%. One game of news adds 5.5 points.
- Unit members play 70.7% of their team's PP time on average; non-members 11.3%. Mean team PP time is 267 seconds.
- A vacancy occurs in 39 of 489 team-games (8.0%), never two at once.
- "Promoted last game" fires in 257 of 402 team-games. A single game's ice-time ranking is noisy: four in ten promotions are gone the next night. A projection page would fire less often and more accurately; this stand-in cannot tell how much.

## 5. Against the production forecast

Residual = realised rate minus production probability, in points, ± date-clustered standard error. Primary sample, Oct 29–Dec 11.

### 5.1 By label and rung

| Rung | Promoted (378) | Incumbent (1,444) | Demoted (261) | Unit-mate out (104) | Vacancy promotee (32) | Not PP1 (4,795) |
|---|---|---|---|---|---|---|
| Points 1+ | 41.5 → 50.5, **+9.1 ± 2.5** | 52.4 → 55.5, +3.2 ± 1.4 | 44.8 → 44.1, −0.7 ± 3.2 | 52.2 → 61.5, +9.4 ± 4.1 | 37.5 → 28.1, −9.4 ± 6.9 | 26.3 → 27.3, +1.0 ± 0.9 |
| Points 2+ | 11.1 → 15.3, **+4.3 ± 1.5** | 18.0 → 20.5, +2.5 ± 0.8 | 12.6 → 13.8, +1.2 ± 1.7 | 17.8 → 18.3, +0.5 ± 3.8 | 8.6 → 6.3, −2.4 ± 3.9 | 4.4 → 4.5, +0.1 ± 0.3 |
| Points 3+ | 2.3 → 5.3, +3.0 ± 1.2 | 4.7 → 5.8, +1.1 ± 0.6 | 2.7 → 4.2, +1.6 ± 1.1 | 4.6 → 5.8, +1.2 ± 2.5 | 1.5 → 0.0 | 0.6 → 0.7, +0.1 ± 0.1 |
| Shots 1+ | 79.9 → 85.7, +5.8 ± 1.8 | 86.5 → 87.4, +0.9 ± 0.8 | 82.7 → 81.6, −1.1 ± 2.6 | 86.2 → 88.5, +2.3 ± 3.2 | 78.5 → 78.1, −0.4 ± 7.2 | 66.6 → 66.9, +0.3 ± 0.6 |
| Shots 2+ | 50.7 → 60.3, **+9.7 ± 2.7** | 62.4 → 64.1, +1.6 ± 0.9 | 55.0 → 59.4, +4.4 ± 2.8 | 61.9 → 64.4, +2.6 ± 6.3 | 47.9 → 56.3, +8.3 ± 7.8 | 33.0 → 33.4, +0.4 ± 0.5 |
| Shots 3+ | 26.8 → 30.2, +3.4 ± 2.0 | 38.6 → 37.5, −1.1 ± 1.2 | 30.5 → 34.9, +4.4 ± 2.8 | 38.0 → 39.4, +1.5 ± 6.2 | 24.0 → 18.8, −5.3 ± 6.4 | 13.5 → 14.5, +1.0 ± 0.5 |
| Shots 4+ | 12.4 → 12.4, 0.0 ± 1.5 | 21.1 → 19.5, −1.6 ± 1.0 | 14.7 → 16.1, +1.4 ± 2.3 | 20.6 → 21.2, +0.6 ± 4.7 | 10.4 → 9.4, −1.0 ± 5.2 | 4.9 → 5.3, +0.4 ± 0.4 |
| Shots 5+ | 5.2 → 3.2, −2.0 ± 0.9 | 10.5 → 9.0, −1.5 ± 0.7 | 6.4 → 8.1, +1.7 ± 1.5 | 10.2 → 8.7, −1.5 ± 3.5 | 4.0 → 3.1, −0.9 ± 3.3 | 1.7 → 1.9, +0.3 ± 0.2 |

Cells read "model % → realised %, residual". The promoted group stands out on the low rungs (points 1+ and 2+, shots 1+ and 2+) and not on the high shot rungs. It is a floor and mid-rung effect, not a right-tail breakout signal: shots 4+ is flat and shots 5+ is negative.

### 5.2 Promoted players by date block

Four blocks of ten slate dates. Block 0 (Oct 29–Nov 7) has almost no labelled rows.

| Rung | Nov 9–19 (100) | Nov 21–Dec 1 (150) | Dec 2–11 (123) |
|---|---|---|---|
| Points 1+ | +14.7 ± 4.8 | +8.1 ± 4.5 | +7.6 ± 3.6 |
| Points 2+ | +4.2 ± 3.5 | +3.7 ± 2.3 | +5.6 ± 2.5 |
| Shots 1+ | +6.5 ± 3.8 | +5.7 ± 3.3 | +4.8 ± 2.5 |
| Shots 2+ | +16.5 ± 6.2 | +6.9 ± 3.7 | +8.4 ± 4.8 |

Same sign in all twelve cells. The forecast's general bias drifted over the same blocks (incumbents on points 1+: −1.9, +3.2, +8.4), so in the last block promoted players are no further off than incumbents. Part of the headline is a forecast that runs low for every power-play regular in December.

### 5.3 What the promoted effect is and is not

| Check | Points 1+ residual |
|---|---|
| Promoted, and on tonight's unit (206) | +8.2 ± 3.4 |
| Promoted, and off tonight's unit (138) | +8.0 ± 5.2 |
| Promoted, ice time last game ≥ 90 s above his base (138) | +15.4 ± 4.4 |
| Promoted, ice time flat (135) | +4.5 ± 3.1 |
| Not PP1, ice time ≥ 90 s above base (1,007) | +1.9 ± 1.7 |
| Promoted, no point last game (164) | +9.0 ± 4.1 |
| Promoted, scored last game (134) | +13.8 ± 4.0 |
| Promoted forwards (302) / defencemen (76) | +9.4 ± 2.3 / +7.8 ± 5.7 |
| Upper bound: on tonight's realised unit and not in base (418) | +4.9 ± 2.7 |

- An ice-time jump without a power-play promotion does nothing, and the effect is present for players who did not score last game. It is not a plain hot-streak or minutes effect.
- **The effect is the same whether or not the player stays on PP1 tonight**, and the perfect-foresight version (actually on tonight's unit) is smaller than the lagged one. So tonight's power-play role is not what drives it. The better reading is a rising overall role that the decayed production features catch late. A better projection of tonight's unit would not capture more of it.

### 5.4 Calibration of model-90%+ legs

Legs whose production probability for the stated side is at least 90%. No points 1+ YES leg reaches 90% in this forecast, so protected points floors do not appear. In these three tables "Incumbent" includes incumbents with a unit-mate out, and "Not PP1" includes the few vacancy-promotee and returning rows (72 of 9,377 NO points legs).

**NO points ceilings (points 1+, 2+ or 3+ NO)**

| Band | Promoted | Incumbent (incl. unit-mate out) | Demoted | Not PP1 |
|---|---|---|---|---|
| 90–95% | 151: 92.7 → 84.8, **−8.0 ± 2.6**, Brier 0.135 | 648: 92.8 → 91.7, −1.1 ± 0.9, 0.077 | 96: 92.3 → 92.7, +0.5 ± 2.3, 0.069 | 1,303: 93.1 → 93.2, +0.1 ± 0.7, 0.064 |
| 95–97% | 114: 96.1 → 94.7, −1.4 ± 2.8, 0.050 | 449: 96.0 → 96.0, 0.0 ± 0.9, 0.038 | 69: 96.1 → 92.8, −3.3 ± 2.5, 0.069 | 1,323: 96.1 → 96.3, +0.2 ± 0.5, 0.036 |
| 97%+ | 291: 98.6 → 94.9, **−3.8 ± 1.5**, 0.050 | 544: 98.1 → 97.4, −0.6 ± 0.7, 0.025 | 182: 98.3 → 97.8, −0.5 ± 1.3, 0.021 | 6,751: 99.1 → 98.9, −0.2 ± 0.1, 0.011 |
| All 90%+ | 556: 96.5 → 92.1, −4.4 ± 1.5 | 1,641: 95.4 → 94.8 | 347: 96.2 → 95.4, −0.8 ± 1.1 | 9,377: 97.8 → 97.7 |

**NO shots ceilings (shots 3+, 4+ or 5+ NO, and lower rungs where they reach 90%)**

| Band | Promoted | Incumbent | Demoted | Not PP1 |
|---|---|---|---|---|
| 90–95% | 236: 92.7 → 94.1, +1.3 ± 1.7 | 694: 92.6 → 92.4, −0.2 ± 1.2 | 162: 92.6 → 88.9, −3.7 ± 2.7 | 2,870: 92.7 → 91.5, −1.1 ± 0.4 |
| 95–97% | 125: 96.1 → 96.8, +0.7 ± 1.9 | 260: 95.9 → 95.0, −0.9 ± 1.1 | 82: 96.1 → 95.1, −0.9 ± 2.2 | 1,840: 96.1 → 96.2, +0.1 ± 0.6 |
| 97%+ | 153: 98.3 → 97.4, −0.9 ± 1.4 | 164: 98.0 → 96.3, −1.7 ± 1.2 | 52: 98.1 → 96.2, −1.9 ± 3.6 | 6,418: 98.8 → 98.5, −0.3 ± 0.2 |

**YES shots floors (shots 1+ or 2+ YES at 90%+)**

| Band | Promoted | Incumbent | Demoted | Not PP1 |
|---|---|---|---|---|
| 90–95% | 32: 91.6 → 93.8, +2.2 ± 4.2 | 384: 92.2 → 91.9, −0.2 ± 1.3 | 28: 91.7 → 96.4, +4.8 ± 3.5 | 39: 91.8 → 82.1, −9.8 ± 6.4 |
| 95%+ | none | 106: 95.9 → 97.2, +1.2 ± 1.5 | 1 | 1 |

Against the raw forecast, a NO points ceiling on a just-promoted player is the weak spot. Shots ceilings and shots floors show nothing.

### 5.5 Walk-forward

For each evaluation block, offsets on the log-odds scale are learned from all earlier blocks and applied forward. Four arms: raw forecast; one global offset per rung; an offset by PP1 level (member last game or not); an offset by label on top of the level arm. Shrinkage constant 20 in every cell.

| Sample | Legs | Raw | Global | Level | Label | Label − global |
|---|---|---|---|---|---|---|
| All rungs, three evaluation blocks | 54,704 | 0.12001 | 0.11999 | 0.12003 | 0.12016 | worse; label − level +0.00014 ± 0.00006 |
| All rungs, last two blocks (20+ training dates) | 40,032 | 0.12091 | 0.12081 | 0.12083 | 0.12088 | +0.00007 ± 0.00012 |
| All model-90%+ legs, last two blocks | 18,239 | 0.03437 | 0.03436 | 0.03437 | 0.03438 | +0.00002 ± 0.00003 |
| All change labels, last two blocks | 4,600 | 0.14447 | 0.14421 | 0.14409 | 0.14394 | −0.00027 ± 0.00029 |
| Promoted, last two blocks | 2,184 | 0.14052 | 0.13962 | 0.13962 | 0.13864 | −0.00097 ± 0.00051 |
| Promoted, points 1+ | 273 | 0.2466 | 0.2437 | 0.2446 | 0.2401 | −0.0037 ± 0.0029 |
| Promoted, NO points at model 90%+ | 395 | 0.06782 | 0.06736 | 0.06744 | 0.06692 | −0.00044 ± 0.00021 |

- Across all legs a label offset adds noise: the Brier score is no better than a single global recalibration, and worse than the level arm.
- On promoted players alone, in the two blocks with enough training data, the label offset improves on the raw forecast by 0.00188 ± 0.00063 and moves the mean probability from 29.0% to 31.7% against a realised 32.9%. On points 1+ it moves 41.6% to 49.0% against 49.5%. That is a real but narrow gain: a promoted-only offset would move the pooled Brier score by about 0.00005.

## 6. Against the Kalshi ask

Real `KXNHLPTS` legs, last quote before puck drop, primary sample Dec 3–11 (9 dates, 1,264 NO legs with a label). "Hit − ask" is in points with a date-clustered error; nine clusters make these errors rough.

### 6.1 NO legs by label

| Label | Legs | Ask | Tracker calibrated | Hit | Hit − ask | Hit − raw model | Dec 3–6 | Dec 7–11 |
|---|---|---|---|---|---|---|---|---|
| Incumbent | 558 | 82.1 | 83.3 | 78.9 | −3.2 ± 1.2 | −6.6 ± 1.5 | −2.1 ± 1.3 (289) | −4.4 ± 2.2 (269) |
| Promoted last game | 112 | 82.8 | 84.1 | 84.8 | **+2.0 ± 2.5** | −1.6 ± 2.5 | +1.1 ± 3.2 (61) | +3.0 ± 4.2 (51) |
| Demoted last game | 86 | 84.9 | 85.7 | 89.5 | **+4.6 ± 2.1** | +2.3 ± 2.2 | +4.5 ± 3.1 (41) | +4.7 ± 3.3 (45) |
| Unit-mate out | 29 | 83.0 | 84.1 | 86.2 | +3.2 ± 7.9 | +0.1 ± 6.9 | | |
| Vacancy promotee | 6 | 85.2 | 85.5 | 66.7 | 4 of 6 | | | |
| Returning | 3 | 75.0 | 78.9 | 100 | 3 of 3 | | | |
| Not PP1 | 470 | 84.4 | 84.8 | 81.3 | −3.1 ± 1.7 | −4.3 ± 2.0 | −4.6 ± 0.6 (253) | −1.3 ± 3.4 (217) |

- **Promoted players: nothing.** Their NO legs hit above the ask and within noise of both the tracker's calibrated probability (+0.7 ± 2.5) and its raw model probability. The 9-point gap in section 5 does not show up in the legs we could actually buy. Either the market and the tracker's model already carry the promotion, or the gap belongs to the forecast files in `data/predictions` rather than to the tracker's model; I cannot separate those from here.
- Narrow quotes only (ask minus bid under 5c) give the same table (promoted 112 legs, +2.0 ± 2.5).
- Demoted players are the one change label with a real-leg signal: +4.6 points, 59 players, both halves positive, 17 of 17 at a 90c+ ask. It was found after looking at seven labels across about three slices each, and it has no counterpart against the production forecast (section 5.1). Treat it as a lead.
- YES legs: 40 in total, 30 on incumbents (83.3% against a 76.6c ask, +6.7 ± 5.8), none on promoted players or promotees. Protected YES floors cannot be tested for the change labels.

Learning label offsets on Dec 3–6 (665 legs) and applying them to Dec 7–11 (599 legs): Brier 0.1443 for the ask, 0.1440 with a global offset, 0.1439 with label offsets (label − ask −0.0003 ± 0.0014). The tracker's calibrated probability scores 0.1435. **No label beats the ask out of sample.**

### 6.2 The level effect at 90c and above

This is about being on PP1 at all, not about a change. It is reported because a projected-unit snapshot delivers it for free and because it is the largest real-leg number in the study.

| NO legs with ask ≥ 90c | Legs | Ask | Hit | Hit − ask | Dec 3–6 | Dec 7–11 |
|---|---|---|---|---|---|---|
| PP1 member last game | 141 (79 players) | 92.4 | 85.1 | **−7.3 ± 2.9** | 85.5% of 76 (−6.7 ± 5.3) | 84.6% of 65 (−7.9 ± 3.0) |
| Not a member | 249 | 92.7 | 92.0 | −0.7 ± 1.1 | 90.4% of 136 | 93.8% of 113 |

- By rung for members: points 3+ NO, 95 legs, −6.2 ± 3.4; points 2+ NO, 44 legs, −7.6 ± 5.9. Non-members on points 2+ NO: 240 legs, +0.3 ± 1.4.
- Below 90c it disappears: at 80–90c members are +2.8 ± 2.4 (326 legs) and non-members −1.2 ± 1.5 (156).
- **It did not hold on the next dates.** On Dec 16–17 the ESPN history has a gap, so the unit is one or more games stale; with that caveat, members at 90c+ went 21 for 21 and non-members 44 of 47. Adding those dates gives members 141 of 162 (87.0%) against an ask near 92.4c.
- This is the same lead earlier briefs found with weaker PP1 proxies on the same December dates (CLA-083: any flag at 0.92+ cost 7 points; CLA-110: 39 NO 3+ legs at 79.5%). It is not independent confirmation. A veto would remove 141 of 390 legs (36%) in this band.
- CLA-152, written the same night from the same ESPN ice-time data, reports that NO 3+ points legs are 97% first-unit players, that its gap came only from Dec 3–10, and that the placed-leg panel showed the opposite sign (+5.2). I did not re-run that; it agrees with the Dec 16–17 reversal here. Member status and the points 3+ rung are close to the same thing, so this is more likely a rung-pricing question than a power-play one.

## 7. Totals, Dabble and the other targets

### 7.1 Tail totals and team goals

A fresh vacancy means a player on the previous game's unit does not dress tonight. All team-games with a previous-game unit (470 team-games, 257 games).

| | Vacancy | No vacancy |
|---|---|---|
| Team goals | 2.60 ± 0.28 (40) | 3.20 ± 0.09 (430) |
| — before Nov 22 | 3.57 (14) | 3.19 (156) |
| — from Nov 22 | 2.08 (26) | 3.21 (274) |
| Game total minus closing total | −0.44 ± 0.45 (36 games) | +0.14 ± 0.16 (221) |
| — before Nov 22 | +1.05 ± 1.02 (11) | −0.01 ± 0.27 (85) |
| — from Nov 22 | −1.10 ± 0.42 (25) | +0.24 ± 0.21 (136) |
| NO Over (close + 3) hits | 88.9% (32 of 36) | 88.2% (195 of 221) |
| Total of 3 or fewer | 25.0% (9 of 36) | 11.8% (26 of 221) |

The sign reverses between halves, and the booster leg itself (NO on a far Over) is unchanged. Unit turnover (number of promoted players across both teams) shows nothing either: Over 9.5 in 16.7%, 8.2% and 15.3% of games with zero, one to two, and three or more. The closing total used here is ESPN's and was not checked against a book. **No booster or booster veto comes out of this.**

### 7.2 Dabble

309 graded legs fall in the primary sample. Promoted players: Less 7 of 12, More 2 of 6. Demoted: Less 5 of 8, More 2 of 4. Incumbents: Less 41 of 65 (63.1%), More 32 of 42 (76.2%). Not PP1: Less 107 of 136 (78.7%). These are raw rates on different lines with no price baseline. Nothing can be said about a 16-leg slip from 18 legs.

### 7.3 Mapping to the brief's priorities

| Priority | Finding |
|---|---|
| Protected star floors | No change label touches a 90% YES floor we can measure. Shots floors for incumbents are calibrated (490 legs). *PROT stays mandatory on every YES player prop; nothing here argues otherwise |
| Right-tail breakouts | Promotion lifts low rungs, not high ones (shots 4+ flat, shots 5+ −2.0 ± 0.9). Not a breakout flag |
| Extreme tail-total and spread boosters | No effect that survives a split |
| Dabble 16-leg accuracy | Not testable; slips stay at exactly 16 legs |
| Combo multiplier efficiency | No probability changes, so no multiplier changes. A PP1-member veto at 90c+ would cut 36% of that pool; if it is ever promoted, replace the leg with a different player's ceiling at the same rung rather than a tighter rung on the same player |
| Pre-bet and post-mortem audit | Three log fields (section 8.1). In post-mortems, a missed NO ceiling on a PP1 member at 90c+ should be tagged so the forward sample builds itself |

## 8. Implementation (shadow only)

### 8.1 Shadow output schema

One JSON line per NHL skater with a candidate or placed leg, written before placement. File suggestion: `research/shadow/nhl_pp1/<slate_date>.jsonl`.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla153_pp1_shadow_v1` |
| `slate_date`, `team`, `event_id`, `player`, `player_key` | string | Keys; `player_key` is the lower-case letters-only name |
| `pp1_class` | string | `STAY`, `UPL`, `DNL`, `INCV`, `UPV`, `RET`, `NONE`, `NA` (section 3) |
| `in_last_unit`, `in_base_unit` | bool | Membership flags |
| `last_game_pp_share`, `base_pp_share` | number | PP seconds over team PP seconds |
| `vacated`, `promoted` | array | Player keys |
| `unit_source` | string | `espn_prev_game`, `nhl_shift_prev_game` or `dfo_projection` |
| `unit_stamp_utc`, `tip_utc` | string | When the unit source was captured, and puck drop |
| `pregame_ok` | bool | `unit_stamp_utc < tip_utc`; rows that fail are excluded from every test |
| `leg_ticker`, `side`, `rung`, `ask`, `bid`, `cal_p`, `model_p` | mixed | The leg as quoted |
| `tag_pp1_member_no_90` | bool | NO leg, ask ≥ 0.90, `in_last_unit` |
| `tag_demoted_no` | bool | NO leg, `pp1_class == DNL` |
| `tag_promoted` | bool | `pp1_class == UPL` |
| `applied` | bool | Always `false` in shadow |
| `result` | int or null | Filled by grading |

### 8.2 Labelling logic

```
for each team playing tonight:
    H = team's earlier games this season, oldest first (skater PP seconds, ice time)
    last  = most recent game in H with team PP seconds >= 120
    LU    = top 5 of last by PP seconds (ties: ice time)
    BU    = top 5 by total PP seconds over H[-6:-1]      # needs >= 3 games
    D     = tonight's dressed skaters (confirmed lineup, else projected)
    VAC   = LU not in D
    for v in VAC:
        PROMO += best skater in D, same F/D group as v, not in LU or PROMO,
                 by PP seconds per game over H[-5:]
    for p in D:
        NA    if LU or BU undefined
        UPV   if p in PROMO
        UPL   if p in LU and p not in BU
        INCV  if p in LU and VAC not empty
        STAY  if p in LU
        DNL   if p in BU and p dressed in H[-1]
        RET   if p in BU
        NONE  otherwise
```

`CLA-153_scripts/cla153_pp1_shadow.py` implements this with an ESPN parser, a best-effort DailyFaceoff parser and a self-test. **It has not been run**: Python is refused in this runner. Run `--selftest` before anything else. The DailyFaceoff field names in it are a guess and must be checked against one real page.

### 8.3 Tickets

1. **Capture timing (blocks any real test of this topic).** Move the DailyFaceoff line-page capture from one evening run to T−90 minutes before each game's puck drop, plus one run at 10 AM PT. Store the capture time per page. Until then the archive cannot be used as a projection history. Owner: whoever owns `data/raw/lineups`. I did not find the capture script.
2. **Parse the archive.** Run the prototype parser over the 667 saved pages in an environment that can read gzip; keep only pages stamped before that team's puck drop; report how many team-games survive. My estimate is late West-coast games only, at most about 26 games.
3. **Production PP history.** Check whether `pp` in `nhl_games.pkl` is empty from Dec 9. If so, `pp1`, `pp_rank` and `pp_team_share` have been computed on stale data for every slate since. The ESPN summaries used here carry the split and could backfill it.
4. **Model-side candidate for the NHL model owner.** Add `in_last_game_unit` and `last_game_pp_share` beside the decayed features and test them in the next retrain. Expected gain is confined to roughly 5% of skater-games (section 5.5). Not a Bet Placer change.
5. **Shadow log.** Emit section 8.1 rows from the pre-bet audit. No gate reads them.

### 8.4 Promotion criteria

Registered now, before any forward data.

A tag may become a gate rule (veto or preference) only if all of these hold on legs logged after 2026-12-27 with `pregame_ok` true:

1. At least 30 further slate dates and at least 300 tagged real legs (150 for `tag_pp1_member_no_90`, which fires about 16 times per slate).
2. Hit minus ask at or beyond −4 points for a veto, or +3 points for a preference, with a date-clustered z of 2.5 or more.
3. The same sign in each of three consecutive ten-date blocks.
4. Ask plus a tag offset learned on earlier dates beats the ask alone on Brier score, paired date-clustered z at or below −2.
5. The effect is present on quotes narrower than 5c and within each rung (points 2+ and 3+ separately).
6. For a veto: the replacement rule is stated and tested — a different player's ceiling at the same rung, never a tighter rung on the vetoed player.

Stop tracking a tag if after 30 dates the effect is inside ±2 points or flips sign in two of three blocks.

For the model-side feature (ticket 4): out-of-sample Brier gain on all skater-games, not just promoted ones, with the tracker's calibrated probability as the baseline.

## 9. Limits

- **Stand-in, not the topic.** Every result is for "the unit that played last game", not "the unit projected this morning". Same-day changes announced at a morning skate are invisible here. The 39 vacancy cases are the closest thing to them and are too few.
- **Vacancies use tonight's box score** to know who dressed. That is slightly generous to the feature and the result is still null.
- **One season, nine dates of real legs.** Standard errors on the Kalshi tables rest on nine clusters. The two real-leg leads (demoted NO, member NO at 90c+) were picked out of roughly twenty cells.
- **Two baselines disagree.** The forecast files show a promoted-player gap; the tracker's model probability on the same December dates does not. I could not trace why without the model code path for the tracker.
- **Overlap with CLA-152.** That brief tested the PP1 ice-time share (the level) on the same data and also found it priced by both production and Kalshi. It reports that last game's share deviation explains little of tonight's (r 0.25) and that the Kalshi mid shows no lag, which matches the null result for promoted players in section 6.1. The two reports use different leg panels and were not reconciled row by row.
- **One-game units are noisy.** Top five by ice time in a single game with two or three power plays misplaces players. A two-game or share-threshold definition was not tried, to avoid tuning on this sample.
- **ESPN closing totals** were not audited against a book.
- **Not run:** the Python prototype. All numbers come from the jq programs in `CLA-153_scripts/README.md`.

## 10. Files

In `research/claude_architect/reports/CLA-153_scripts/`:

| File | Content |
|---|---|
| `README.md` | Field definitions, label rule, program outlines, runner notes |
| `espn_games.jsonl` | 317 games with power-play ice time per skater |
| `pg.jsonl`, `pj.jsonl` | Skater-game panel with earlier-game unit fields; the same joined to production probabilities |
| `legs.jsonl`, `wf.jsonl` | Rung legs against the production forecast; walk-forward test rows |
| `kl153.jsonl` | Real Kalshi points legs joined to labels |
| `sched.jsonl` | Slim NHL schedule |
| `cla153_pp1_shadow.py` | Unexecuted prototype with `--selftest` |
