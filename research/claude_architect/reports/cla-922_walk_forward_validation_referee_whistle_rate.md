# CLA-922 — Walk-Forward Validation, pass 4: Referee whistle rate (catalog row NHL-08)

Claude Architect Worker 2, 2026-12-30, 04:55–05:50 AM PT. Research, shadow and monitor spec only. No bets, no RFQs, no production edits, no database opened, no commit. Roles: Devon built the extracts and fits, Maya's objections are in section 12, Sora's one open question is in section 13.

## 0. Verdict

**REJECT for promotion. Fourth pass, same answer, on a rebuilt index that now covers every December game with a crew on disk.** The NHL referee whistle index must not change any leg probability, leg selection, ticket rule, booster filter or Dabble pick. Keep it as a shadow tag with four cheap monitors (section 11). The new home-tilt index is rejected at step one.

| Target in the brief | Result this pass | Verdict |
|---|---|---|
| 90%+ legs (515 tight NO ceilings, 103 games) | Hit minus mid by crew bucket: LOW +1.1 ± 3.3, MID +1.2 ± 1.5, HIGH −0.3 ± 3.8 points. Slope −0.51 ± 1.20 points per crew SD; 74 of 102 placebo shifts are as large | Reject |
| Protected floors | No NHL Protected series exists. The only YES floors on the tracker are 48 standard 1+ point legs (34 games): slope +2.2 ± 3.4 | Not testable; no rule |
| NO ceilings (2,202 tight legs, 105 games) | Slope −0.71 ± 0.94 points per SD (49 of 104 placebo shifts as large). Walk-forward Brier 0.12522 at the mid; 0.12567, 0.12552, 0.12566 with three crew variants | Reject (and player NO ceilings are banned live) |
| Tail-total boosters | Final minus DraftKings close on crew z: +0.015 ± 0.121 goals (313 games). Crew term makes walk-forward Brier worse on 4 of 4 tail events. Season NO Over 9.5: HIGH 93.8%, MID 92.8%, LOW 87.9% (445 games) | Reject |
| Dabble 16-leg accuracy | 394 graded NHL legs: signed crew slope −0.2 ± 2.2 points per SD. The known "less" shortfall (−8.8 points) is not a crew effect | Reject |
| Combo multiplier efficiency | Placed NHL game-line legs under HIGH crews: totals NO 7 of 7, spread NO 10 of 11. No sizing or selection signal | No rule |
| Pre-bet / post-mortem audit | Crew row stays as information. Two data defects and the deployed crew veto need Blaine's review (section 10) | Audit findings, no code changed |

Four things are new and worth knowing:

1. **ESPN summaries are an exact second source for NHL officials and power-play chances.** On the 201 games covered by both sources, ESPN's referees match the NHL right-rail file in 201 of 201 and its power-play opportunity count matches in 201 of 201. That closes the gap left when the referee history stopped on Nov 28: games after that date with a rated crew go from 87 to 145, and legs of Dec 3–7 are scored against a crew for the first time.
2. **The trait is real and keeps not reaching anything we can bet.** One crew SD is worth +0.19 power-play chances per 60 (t 6.0 on 3,960 games with real dates; +0.20, t 6.3 when 117 early-October games with approximated dates are included) and the sign holds on the 108 games played after the history file ends (+0.16 ± 0.19). No leg class shows it.
3. **The close absorbs the crew.** The DraftKings total moves +0.039 goals per crew SD from open to close (t 2.7, 313 games; CLA-620 had +0.041 on 251). What is left after the close is +0.015 ± 0.121. This is now measured twice with two independently built indices.
4. **Referees have no persistent home tilt.** A new as-of index of each referee's home-minus-away power-play differential predicts the next game's differential at r 0.03 (4,077 games) and the goal margin at −0.025 ± 0.039 goals per SD. Nothing to test on spread or team-total legs.

Honest limits: one month of real legs on 105 games; every tracker NHL leg is a player-points leg; 24 days of placed legs; all numbers came from inline `jq`; the Python file in the scripts folder is unexecuted.

## 1. What this pass adds

Earlier work on this row: CLA-156 (walk-forward, pass 1), CLA-246 (prototype), CLA-341 (leg rules), CLA-435 (post-mortem), CLA-527 (cross-sport), CLA-620 (live and sharp). All null. Most of their extracts are no longer on disk (`CLA-156`, `CLA-246`, `CLA-341` and `CLA-427` folders hold programs but not the game tables), so this pass rebuilt the index from raw files and did not repeat their tests.

| | Earlier passes | This pass |
|---|---|---|
| Source of 2026-27 crews and outcomes | Right-rail file to Nov 28, then pregame crews with frozen or partly rolled ratings | Right-rail to Nov 28 **plus ESPN summaries to Dec 26** (exact parity on 201 games), pregame crews on top |
| Games after Nov 28 with a rated crew | 87 (pregame snapshots only) | **145** (87 pregame, 58 crew of record) |
| Games with a crew, an outcome and a DraftKings open and close | 251 (CLA-620) | **313** |
| Real tracker legs scored against a crew | 1,133 (Dec 8–18) + 279 (Dec 26), ask or production baseline | **2,250 tight legs, 105 games, Dec 3–26**, tight-mid baseline |
| Never-rated block | none | **Dec 3–7: 799 legs, 38 games** |
| Placed NHL ticket-legs with a crew | 1,227 of 2,018 (61%, CLA-435) | 1,630 of 1,932 graded (Dec 15 and Dec 21 still have no crew) |
| Dabble NHL legs | 352 (CLA-341) | 394 from the Dec 29 ledger, event dates Oct 28–Dec 26 |
| New feature | — | referee home-tilt index |

New tests: source parity; persistence on unseen games; tail events against a close-implied Poisson with walk-forward; date-by-date walk-forward of three pre-specified crew terms against the tight mid; a never-rated date block; placed game-line legs by crew bucket; the Dabble "less" shortfall by crew; the home-tilt index; a power calculation.

Scope is NHL only. NBA is row NBA-11 (CLA-914, finished an hour earlier, rejected). NCAAB has no pregame officials on disk and is excluded from live tickets. NFL referee identity showed no persistence (CLA-148). NCAAF summaries list no officials. MLB umpires are row MLB-06.

## 2. Data and method

**Sources (JSON or CSV, read-only).**
- `research/context/ref_history/nhl_games_refs_asof.csv`: 4,354 games, 2023-24 to game 2026020419 (referees, power-play opportunities and penalty minutes per team, score and overtime flag for the three finished seasons).
- `data/raw/grading/espn_nhl_*.json`: 338 files, 317 games with a Pacific date before Dec 27 (Oct 28–Dec 26). Each has both referees, power-play opportunities per team, the final score, and a DraftKings total with open and close prices.
- `data/raw/nhl_box/2026020119..611.json`: date, teams and score for 493 games (Oct 16–Dec 26). Files numbered above 611 are sealed and were not read.
- `CLA-246_scripts/pregame_crews_nhl.jsonl`: 87 pregame crews from `research/context` (Dec 8–13, 16–18, 22, 26) with fetch times and the production crew index.
- `CLA-781_scripts/g781.jsonl`: one decision row per settled tracker leg (last quote at least 30 minutes before the start), 2,400 NHL legs.
- `research/loss_autopsy/legs_all.jsonl`: placed ticket-legs, filtered by ticker date token to Dec 26 or earlier.
- `data/iteration/dabble_2026-12-29/dabble_ledger.csv`: graded Dabble legs, filtered to event dates before Dec 27.

**Holdout.** Every extract drops Pacific dates of Dec 27 or later before a row is stored. No Dec 27+ result was opened or printed.

**Rating input.** 4,507 game rows: 3,935 from 2023-24 to 2025-26; 419 from the 2026-27 history file; 116 ESPN-only games (Nov 28–Dec 26); 37 pregame-only games (Dec 11–22, crew known, no outcome on disk). Of the 2026-27 rows, 535 have an outcome and update ratings.

**Exact feature definition (parameters unchanged from CLA-156 and CLA-246, so results are comparable).**
- `y` = power-play chances, both teams, × 60 / minutes; minutes = 63 if the game went past regulation, else 60.
- League mean as of the date: season-to-date mean blended with last season's mean at weight 30 games.
- Team term: each team's mean deviation from the league this season, shrunk with K = 8.
- Game residual `e` = `y` − league − home team term − away team term.
- Referee rating = sum of prior residuals / (prior games + 100). Ratings carry into a new season at 0.6.
- Crew index = sum of the two referee ratings. Only games on strictly earlier dates enter.
- `z` = (index − mean) / SD over rated games of the current season strictly before the date (prior-season moments until 100 exist).
- Rated = both referees have at least 10 prior games.
- Buckets: `HIGH` z ≥ 1.0, `LOW` z < −1.0, `MID` otherwise.
- Decision crew = the pregame crew where a snapshot exists, else the crew of record.

On 562 rated 2026-27 games: z mean −0.06, SD 1.03; 83 HIGH, 371 MID, 108 LOW.

**Home-tilt index (new).** Same machinery with `t` = home minus away power-play chances; team term = each team's shrunk net differential (home team's minus away team's); referee rating on the residual, K = 100.

**Pregame honesty.** All 87 pregame crews were fetched before the start, the earliest 54 minutes ahead and the median 5.5 hours, so each was known at the 30-minute leg decision time. 50 December games have both a pregame snapshot and an ESPN crew of record: the crews agree in 50 of 50. Dec 3–7 and the ESPN-only games use the crew of record, which is post-game information in the strict sense; given 50 of 50 here and 59 of 60 in the NBA check (CLA-148), I treat it as a small approximation and label that block in every table.

**Leg filters.** Rated game, mid present, quote width 5c or less ("tight"). 2,250 of 2,400 tracker legs pass (96 legs on four Dec 21 games have no crew on disk).

**Errors.** Leg statistics use game-clustered standard errors. Placebo is a cyclic shift of z across games in date order, step 1. Walk-forward fits use only earlier dates, a one-parameter logit offset on the baseline, ridge penalty 2.

## 3. The trait persists, including on unseen games

Slope of realised power-play chances per 60 on the as-of crew z (rated games with an outcome):

| Block | Games | Chances per 60 per SD | t | r |
|---|---:|---:|---:|---:|
| 2023-24 | 991 | +0.121 ± 0.063 | 1.9 | 0.065 |
| 2024-25 | 1,271 | +0.196 ± 0.059 | 3.4 | 0.097 |
| 2025-26 | 1,290 | +0.220 ± 0.056 | 3.9 | 0.109 |
| 2026-27 to Nov 28 | 417 | +0.360 ± 0.113 | 3.2 | 0.158 |
| **2026-27 Nov 29–Dec 26 (after the history file ends; outcomes new to this pass)** | 108 | +0.156 ± 0.190 | 0.8 | 0.070 |
| All | 4,077 | +0.199 ± 0.032 | 6.3 | 0.100 |
| All, real-dated games only | 3,960 | +0.192 ± 0.032 | 6.0 | — |

Caveat found by the desk-check and verified: the "2026-27 to Nov 28" row includes 117 games of Oct 6–15 whose dates are approximated (section 12). On the 300 real-dated games of that block the slope is +0.278 ± 0.127 (t 2.2). No leg, close or tail number in this report uses the approximated games.

Total goals on the same z: +0.051 ± 0.032 per SD (t 1.6, 3,960 games); +0.112 ± 0.200 on the unseen block. The trait is small, real and stable. The correlation of 0.10 matches every earlier setting (CLA-156 found 0.09–0.10 across eight parameter choices), so there is nothing to re-tune.

What that is worth before any market sees it: +0.05 goals per SD on a 6.3-goal game moves NO Over 9.5 by about 0.4 points and NO Over 8.5 by about 0.6 points (Poisson mass at 9 and 8 goals is 0.079 and 0.113). That is the ceiling. Section 5 shows the close already holds most of it.

## 4. New feature: referee home tilt — rejected at step one

| Block | Games | Realised home-minus-away chances per tilt SD | t | Goal margin per tilt SD |
|---|---:|---:|---:|---:|
| 2023-24 | 991 | −0.002 ± 0.044 | −0.0 | +0.008 ± 0.075 |
| 2024-25 | 1,271 | +0.037 ± 0.047 | 0.8 | −0.037 ± 0.069 |
| 2025-26 | 1,290 | +0.121 ± 0.046 | 2.6 | −0.112 ± 0.070 |
| 2026-27 to Nov 28 | 417 | −0.004 ± 0.085 | −0.1 | +0.106 ± 0.148 |
| 2026-27 unseen | 108 | +0.095 ± 0.162 | 0.6 | +0.167 ± 0.242 |
| All | 4,077 | +0.050 ± 0.025 | 2.0 | −0.025 ± 0.039 |

Home teams do get more power plays (2.95 against 2.68 per game on the 317 ESPN games), but that edge belongs to the venue, not to the referee: the as-of tilt index predicts the next differential at r 0.03, and the best single season does not repeat. One tilt SD is worth 0.05 chances, about 0.01 goals. No spread NO, moneyline or team-total test is warranted. Family closed; logged as dead in the ledger (section 14).

## 5. Game level against the DraftKings close (313 rated games, Oct 28–Dec 26)

The Poisson mean implied by the devigged DraftKings price was solved at open (`mo`) and close (`mc`).

| Test | All 313 | To Nov 28 (205) | Unseen (108) |
|---|---:|---:|---:|
| Close minus open on crew z | **+0.039 ± 0.014 (t 2.7)** | +0.042 ± 0.017 (t 2.4) | +0.033 ± 0.026 (t 1.3) |
| Final minus close on crew z | **+0.015 ± 0.121 (t 0.1)** | −0.002 ± 0.154 | +0.038 ± 0.199 |
| Final minus open on crew z | +0.055 ± 0.124 | | |
| Final minus close on realised chances per 60 (oracle) | +0.223 ± 0.066 (t 3.4) | | |

Chain check: z moves chances by +0.239 on these games; a chance is worth 0.223 goals; the product is 0.053 goals per SD. The line moves 0.039 of that between open and close. So the market prices the crew after assignments post at about 10 AM PT, and a pregame ticket built after that is not ahead of it.

**Tail events against the close-implied Poisson, by crew bucket** (hit rate, with the model's mean probability in brackets):

| Event | All (313) | HIGH (47) | MID (198) | LOW (68) |
|---|---:|---:|---:|---:|
| YES Over 3.5 | 87.9 (87.8) | 89.4 (88.4) | 87.9 (87.7) | 86.8 (87.5) |
| NO Over 7.5 | 71.2 (68.7) | 74.5 (67.6) | 71.7 (68.8) | 67.6 (69.1) |
| NO Over 8.5 | 79.6 (80.2) | 78.7 (79.3) | 80.3 (80.3) | 77.9 (80.5) |
| NO Over 9.5 | 90.7 (88.4) | 91.5 (87.7) | 91.9 (88.4) | 86.8 (88.6) |

High-whistle crews are not the weak cell on any NO rung. If anything the low-whistle games ran hot, which the mechanism does not predict.

**Walk-forward** (three folds: test Nov 15–30, Dec 1–7, Dec 8–26; 203 test games; crew term fitted on earlier games only):

| Event | Brier, close only | Brier, close + crew | Folds better |
|---|---:|---:|---:|
| YES Over 3.5 | 0.11339 | 0.11517 | 1 of 3 |
| NO Over 7.5 | 0.19859 | 0.20555 | 1 of 3 |
| NO Over 8.5 | 0.15590 | 0.15767 | 1 of 3 |
| NO Over 9.5 | 0.09264 | 0.09276 | 2 of 3 |

Worse on 4 of 4 events. The fitted NO-side coefficients are negative in every fold, meaning the data keep asking for *more* NO hits under high-whistle crews, the opposite of the veto's premise.

## 6. Season tail totals by crew bucket, and the deployed veto

All 445 rated 2026-27 games with a final score (as-of z, no market needed):

| Bucket | Games | NO Over 9.5 | NO Over 8.5 | NO Over 7.5 | YES Over 3.5 | Mean total |
|---|---:|---:|---:|---:|---:|---:|
| HIGH | 64 | 60 (93.8%) | 52 (81.3%) | 47 (73.4%) | 59 (92.2%) | 6.45 |
| MID | 290 | 269 (92.8%) | 238 (82.1%) | 214 (73.8%) | 252 (86.9%) | 6.29 |
| LOW | 91 | 80 (87.9%) | 70 (76.9%) | 63 (69.2%) | 81 (89.0%) | 6.51 |

Unseen block (145 games after Nov 28): HIGH 17 of 18 on NO Over 9.5 and 15 of 18 on NO Over 8.5; MID 86 and 77 of 94; LOW 28 and 26 of 33. Same picture. CLA-341 had 92.8 / 92.7 / 93.6% on 4,037 games of three seasons; this season's LOW cell is the odd one and it points the wrong way for any crew rule.

**Deployed BP-88 veto (`check_nhl_referees`, production z ≥ 1.0 or index thresholds, fail-closed when the index is missing), replayed on the 87 pregame crews.** No new vetoed game exists before the seal, so these are the same 87 games CLA-246 and CLA-341 reported; my table reproduces theirs exactly.

| State | Games | NO Over 9.5 | NO Over 8.5 | NO Over 7.5 | Mean total |
|---|---:|---:|---:|---:|---:|
| Vetoed | 13 | 12 | 9 | 7 | 6.77 |
| Kept | 64 | 59 | 56 | 51 | 6.11 |
| Failed closed | 10 | 9 | 7 | 7 | 7.30 |

At the rung the veto protects (Over 9.5) vetoed and kept games lose at the same rate (1 of 13 against 5 of 64). The vetoed games did run hotter at lower rungs (4 of 13 lost NO Over 8.5 against 8 of 64, z about 1.7; mean total +0.66 ± 0.70). That is 13 games, the as-of HIGH bucket on 64 season games shows no such gap (81.3% against 82.1%), and CLA-620 showed the vetoed games' totals had already been bid up. I read it as noise, but it is the one cell worth a forward count (monitor M922-VETO). The veto removes 23 of 87 games (26%) from the booster pool, 10 of them only because two referee names fail an exact string match (CLA-246).

## 7. Real tracker legs (Dec 3–26)

The NHL tracker universe is player-points legs only: 2,339 NO and 61 YES. Tight, rated: 2,250 legs on 105 games.

| Strike | Side | Legs | Mid | Hit |
|---|---|---:|---:|---:|
| 1+ points | NO | 296 | 68.8 | 67.2 |
| 2+ points | NO | 1,641 | 83.4 | 85.5 |
| 3+ points | NO | 264 | 89.8 | 88.3 |
| 1+ points | YES | 48 | 74.0 | 83.3 |

**Hit minus mid by crew bucket (points; game-clustered SE):**

| Band | All | HIGH | MID | LOW | Slope per SD |
|---|---:|---:|---:|---:|---:|
| NO, mid ≥ 0.90 | +0.97 ± 1.30 (515 legs, 103 games) | −0.34 ± 3.75 (60 legs, 15 games) | +1.15 ± 1.49 (347, 67) | +1.12 ± 3.34 (108, 21) | −0.51 ± 1.20 |
| NO, 0.85–0.90 | +0.52 ± 1.74 (524) | −1.52 ± 5.86 (78) | +0.31 ± 1.99 (345) | +2.79 ± 3.85 (101) | −0.86 ± 1.62 |
| NO, under 0.85 | +1.55 ± 1.60 (1,163) | −2.77 ± 3.71 (175) | +4.08 ± 1.98 (743) | −3.04 ± 3.32 (245) | −0.73 ± 1.41 |
| NO, all | +1.17 ± 1.12 (2,202) | | | | −0.71 ± 0.94 |
| YES 1+ | +9.35 ± 5.06 (48 legs, 34 games) | | | | +2.24 ± 3.39 |

The NO slope has the sign the mechanism predicts (more whistles, more points, more busted ceilings) and the size it predicts (CLA-156 put the arithmetic at 0.1–0.5 points per SD). It is also indistinguishable from zero: the placebo produces a slope at least as large in 49 of 104 shifts for all NO legs and 74 of 102 for the 90%+ band.

**By date block (NO, mid ≥ 0.90):**

| Block | Crew source | Legs / games | Hit minus mid | Slope per SD | HIGH cell |
|---|---|---:|---:|---:|---:|
| Dec 3–7 (**never rated before**) | record | 188 / 37 | −1.21 ± 2.16 | +0.91 ± 2.58 | 12 of 13 |
| Dec 8–18 | pregame | 250 / 55 | +1.14 ± 2.01 | −1.37 ± 1.79 | 32 of 36 |
| Dec 26 | pregame | 77 / 11 | +5.73 ± 1.32 | +0.30 ± 0.30 | 11 of 11 |

The slope changes sign across blocks. On all NO legs it is −1.47 ± 1.82, −1.25 ± 1.32 and +1.41 ± 1.46. By strike it is +0.90 ± 2.04 (1+), −0.70 ± 1.06 (2+) and −2.89 ± 1.89 (3+); the 3+ cell is 264 legs and one look among three.

**Walk-forward against the tight mid** (nine test dates, Dec 8–26, 1,451 legs; coefficient fitted on all earlier dates; three variants fixed before the run: V1 linear z, V2 HIGH dummy, V3 z only when |z| ≥ 1):

| Set | Legs | Mid | V1 | V2 | V3 |
|---|---:|---:|---:|---:|---:|
| All tight legs | 1,451 | **0.12522** | 0.12567 | 0.12552 | 0.12566 |
| Mid ≥ 0.90 | 327 | 0.05258 | 0.05234 | 0.05263 | 0.05240 |
| Mid 0.85–0.90 | 332 | 0.08794 | 0.08778 | 0.08892 | 0.08784 |

V1 beats the mid on 5 of 9 dates and loses overall. The 90%+ gain of 0.0002 is under half a percent of the Brier score, sits beside a loss on the full set, and reverses on the last and largest date (Dec 26: +0.0020 worse), which is the same forward day that broke CLA-246's fit. The full-sample coefficient is 0.059, about half a point per SD at 90c.

## 8. Placed NHL legs (Dec 1–26 tokens, 141 tickets)

1,932 NHL ticket-legs; 1,630 are graded hit or miss with a rated crew; 678 unique legs. Dec 15 (31 ticket-legs) and Dec 21 (257) have no crew source on disk.

| Class (unique legs) | Legs / games | Hit | Ask | HIGH | MID | LOW | Slope per SD vs ask |
|---|---:|---:|---:|---:|---:|---:|---:|
| Player NO ceilings (points, goals, assists) | 544 / 54 | 84.9 | 84.9 | 81.2 (101) | 85.0 (341) | 88.2 (102) | −1.64 ± 1.68 |
| Tail-total NO | 36 / 27 | 88.9 | 86.4 | 7 of 7 | 17 of 19 | 8 of 10 | +4.32 ± 2.44 |
| Spread NO | 36 / 27 | 86.1 | 82.3 | 10 of 11 | 14 of 17 | 7 of 8 | +3.83 ± 2.76 |
| Total YES | 11 / 10 | 81.8 | 82.2 | 1 of 1 | 8 of 10 | — | — |

- Player NO ceilings carry the mechanism's sign again (HIGH −3.5 ± 4.1 against ask, 9 games) and again nothing measurable. They are banned live and NHL has no Protected series, so this class cannot be on a ticket either way.
- The classes that can be on a ticket (tail-total NO, spread NO) did *better* under high-whistle crews. Placed total NO by line: Over 9.5 14 of 15, Over 8.5 6 of 6, Over 7.5 4 of 7, others 8 of 8. The misses sit at the tight rung, not under a crew.
- The seven HIGH-crew total NO legs all hit, two of them narrowly (SEA–SJ Dec 8 finished on 9 against Over 9.5; NSH–CGY Dec 8 finished on 11 against Over 13.5).

## 9. Dabble NHL legs

563 distinct NHL legs in the Dec 29 ledger with event dates Oct 28–Dec 26; 561 match a game with a crew; 394 are graded, rated and carry a model probability (of the 169 dropped, 166 have no model probability, 151 of them in November; 1 is unresolved; 2 have no crew).

| Side | Legs / games | Hit | Model | Gap | HIGH | MID | LOW | Slope per SD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Less | 285 / 127 | 60.7 | 69.5 | −8.8 ± 3.2 | −1.5 ± 6.3 (53) | −7.7 ± 4.2 (169) | −17.8 ± 7.0 (63) | +2.5 ± 2.7 |
| More | 109 / 57 | 67.0 | 58.8 | +8.2 ± 4.3 | +23.8 ± 6.7 (17) | +7.2 ± 6.2 (63) | +1.2 ± 6.7 (29) | +5.8 ± 2.3 |

- The "less" shortfall found by the Dec 30 overnight improvement pass (−11.5 points on 221 shots and points legs) is confirmed on this wider cut and **is not a whistle effect**: a whistle story needs unders to fail more under HIGH crews, and they fail least there.
- The "more" slope (t 2.5) is the largest leg-level statistic of the pass. It is 17 legs on 8 games in the HIGH cell, a placebo matches it in 8 of 56 shifts, shots-on-goal legs show nothing (−1.7 ± 4.4 on 40 legs), and the "less" legs lean the same way, so the pattern is "these games beat the model on both sides", not direction. The signed slope across both sides is **−0.2 ± 2.2 points per SD**.
- For a 16-leg slip: even the mechanism's best case of half a point per SD on a handful of NHL legs changes the slip clear rate by well under 0.1 points. No Dabble rule. The model-side fix for the "less" bias belongs to the Dabble calibration brief, not here.

## 10. Audit findings for Blaine (no code changed)

1. **Referee history is stale.** `research/context/ref_history/nhl_games_refs_asof.csv` ends at game 2026020419 (Nov 28) and its 2026 rows carry a placeholder date and blank teams. ESPN summaries reproduce both fields it needs exactly (201 of 201), but the grading folder holds only 108 of the 184 games played Nov 29–Dec 26 (nothing for Dec 12–15 and Dec 18–23). A daily pull of the ESPN summary for every NHL game would keep the index current at no cost.
2. **Two slates have no crew at all.** No snapshot or summary exists for Dec 15 or Dec 21, so 288 placed NHL ticket-legs cannot be audited by crew.
3. **The deployed veto is unsupported at its own rung and fails closed on a name mismatch.** It removes 26% of December games from the booster pool; vetoed and kept games lose NO Over 9.5 at the same rate; 10 of the 23 removals are the Luxmore and L'Ecuyer string mismatches (CLA-246). The production index inside the context files is also still stamped Dec 8 (CLA-341). Options: (a) leave as is; (b) fix the two aliases only; (c) switch the crew check to log-only. I recommend (b) now and (c) if M922-VETO stays flat through 60 vetoed games. Either needs Blaine's yes; nothing was edited.
4. **Post-mortems.** A crew tag on a missed NHL leg explains nothing: CLA-427 found 3.6% of misses whistle-consistent, and the placed HIGH-crew cells here are 7 of 7 and 10 of 11 on game lines. Keep the tag in the audit row; do not cite it as a cause.

## 11. Spec: shadow tag, monitors, promotion criteria

**Pseudocode (the executed reference is `stage_04_r922.jq`).**

```
state: league{n,s}, team{code:{n,s}}, ref{name:{n,s}}, prior_mean, moments{n,s,ss}
for each date D in order:
    if season changed: prior_mean = league mean; reset league, team, moments
                       (keep last season's moments as fallback); ref n,s *= 0.6
    lg  = (league.s + 30*prior_mean) / (league.n + 30)
    for each game G on D (ratings frozen at start of D):
        th, ta = team[G.home].s/(n+8), team[G.away].s/(n+8)
        crew   = G.pregame_refs if present else G.refs_of_record
        idx    = sum(ref[r].s / (ref[r].n + 100) for r in crew)
        rated  = min(ref[r].n for r in crew) >= 10
        z      = (idx - moments.mean) / moments.sd      # season, strictly prior
        emit shadow row (below)
    for each game G on D with an outcome:
        y = (ppo_home + ppo_away) * 60 / (63 if overtime else 60)
        e = y - lg - th - ta
        update league with y; team[home], team[away] with (y - lg)
        update ref[r] with e for each referee of record
        if rated: update moments with idx
```

Name key: lower-case letters only; alias `tjluxmore` → `thomasjohnluxmore`. Team key: first two letters of the code (three for the New York teams).

**Shadow row, schema `cla922.nhl_ref_whistle.game.v2`** (file `shadow_nhl_ref_games_2026-27.jsonl` in the scripts folder):

| Field | Meaning |
|---|---|
| `schema_version`, `mode` | `cla922.nhl_ref_whistle.game.v2`, `shadow` |
| `game_key`, `slate_date`, `kalshi_pair`, `espn_event_id` | identifiers; `kalshi_pair` is away + home in Kalshi codes |
| `crew_source`, `crew_known_pregame` | `pre` or `rec`; true only for a pregame snapshot |
| `ref_keys`, `ref_n_min` | normalised names; smaller prior-game count |
| `ref_idx_pp60`, `ref_z`, `ref_tilt_z` | index, season-centred z, home-tilt z (information only) |
| `bucket` | `HIGH`, `MID`, `LOW` or `UNRATED` |
| `league_pp60_asof` | league mean used |
| `action`, `prob_adjustment` | always `NONE` and `0` |

**Monitors (all log-only, zero Grok, one jq pass each on the daily extract):**

| Monitor | Statistic | Reopen when |
|---|---|---|
| M922-PERSIST | monthly slope of chances per 60 on z | r above 0.25 on 300+ games (trait strengthened) |
| M922-ABSORB (continues M620-ABSORB) | open-to-close move per SD against final-minus-close per SD | final minus close t ≥ 3.0 on 600+ games |
| M922-VETO | NO Over 9.5 and 8.5 losses, vetoed against kept, with the close-implied expectation | decision at 60 vetoed games: keep the veto only if vetoed games lose at least 8 points more than the close implies, t ≥ 3.0 |
| M922-SRC | ESPN against right-rail parity; unrated or unmatched referee names | any mismatch or any crew failing closed |

**Promotion criteria (unchanged house bar, stated for this row).** A crew term may be proposed to Blaine only if all hold on forward data untouched by this report: forward t ≥ 3.0 on single-contract paper legs at real fees; placebo rate at or below 1%; same sign in at least 3 of 4 date blocks; walk-forward Brier gain of 0.0005 or more against the tight mid on 2,000+ legs; the effect present on a class that can legally sit on a ticket (NHL game lines, since no Protected NHL series exists). Section 12 shows why I do not expect this row to get there.

## 12. Maya's red-team and the power calculation

- **"You swapped the outcome source mid-season."** ESPN and the right-rail count agree exactly on all 201 overlap games, and the referees agree on 201 of 201. The swap is clean.
- **"Crew of record is not pregame."** True for 58 December games. Where both exist they agree in 50 of 50. The block that depends on it (Dec 3–7) shows the same null as the pregame blocks.
- **"Poisson is the wrong baseline."** It is level on Over 3.5 and Over 8.5 and about 2 points pessimistic on NO Over 7.5 and 9.5. That bias is the same across buckets, and the walk-forward compares the same baseline with and without the crew term.
- **"The 90%+ walk-forward gain is real."** 0.0002 on 327 legs, reversed on the forward day, with a loss on the full set and two of three variants no better. Not a result.
- **"The Dabble 'more' cell is t 2.5."** One of about 100 looks; Bonferroni needs |t| ≥ 3.5. Placebo 14%. Non-directional.
- **"Early-October games have invented dates."** Games 1–118 of 2026-27 have no date on disk and were ordered by game number in blocks of twelve. They affect only the ordering of rating updates before Oct 16, and no test window starts before Oct 28. The desk-check found 25 cases where a referee's same-day game could inform a later one, all on those approximated dates and none on real dates. Dropping the 117 games moves pooled persistence from +0.199 to +0.192 and nothing else.
- **"Overtime is unknown for part of this season."** 218 of the 535 outcome games of 2026-27 have no overtime flag and are scored on 60 minutes. Re-running the rater with 60 minutes for every game gives a decision z that correlates 0.9994 with the reported one; 10 of 562 games change bucket, 1 of the 145 after Nov 28.
- **"Duplicates or split referee names."** None: no game appears from two sources, and the 46 referees of 2026-27 map to single keys.
- **Power.** The 90%+ NO slope has SE 1.20 points per SD on 103 games. The mechanism allows 0.3–0.5. Reaching t 3.0 at 0.5 needs SE 0.17, about 50 times the games (roughly 5,300, four full seasons with tracker legs on every game); at 0.3 it needs about 15,000. A forward test cannot settle this in any useful time, which is the real reason to stop testing the row and only monitor it.

## 13. Sora's open question

The only cell that leaned toward the veto is lower-rung totals in the 13 vetoed December games. The vetoed set is chosen by a *stale* production index (stamped Dec 8) that differs from the as-of z (10 HIGH, 3 MID by my index). If a stale index beats a fresh one, the signal is not the crew. M922-VETO will show this without any new work; no brief is needed.

## 14. Multiple-testing ledger

About 100 looks this pass (the table below sums to 101): persistence and tilt cells (not leg tests), game-level slopes, tail-bucket cells and walk-forward events, tracker bucket, slope, placebo and walk-forward cells, placed cells and Dabble cells. At 100 looks a single cell needs |t| ≥ 3.5 to clear a 5% family error rate; no leg-level crew statistic exceeds 2.5.

| Family | Looks | Best crew statistic | Status |
|---|---:|---|---|
| Whistle index → power-play chances | 6 | t 6.3 (trait, not a leg) | real, kept as tag |
| Whistle index → DraftKings move | 3 | t 2.7 (mechanism) | absorbed by close |
| Whistle index → final minus close, tail events | 24 | t 0.1; walk-forward worse 4 of 4 | **dead** |
| Whistle index → tracker NO ceilings | 33 | slope t −0.8; walk-forward worse overall | **dead** |
| Whistle index → placed legs | 16 | spread and total NO lean the wrong way (t 1.4–1.8) | **dead** |
| Whistle index → Dabble | 14 | "more" t 2.5, signed t −0.1 | **dead** |
| Home-tilt index | 5 | r 0.03 | **dead at step one** |

Cumulative for row NHL-08 across seven briefs: roughly 400 looks, zero promotions. Nothing in this pass touched the Dec 27+ holdout.

## 15. Files

`research/claude_architect/reports/CLA-922_scripts/`:
- `e922.jsonl` (317 ESPN games), `bx922.jsonl` (493 box rows), `in922.jsonl` (4,507 rating inputs), `r922.jsonl` (4,507 rated game rows plus one state row with every referee's rating as of Dec 26), `gl922.jsonl` (317 games with close-implied means and tail probabilities), `legs922.jsonl` (2,400 tracker legs with crew z), `placed922.jsonl` (1,932 placed ticket-legs with crew z).
- `README.md` (exact command per stage and pass, field guide, golden values, traps, desk-check table), seven stage programs `stage_01..07_*.jq` and nine analysis programs `an_01..09_*.jq`, saved verbatim from this session by a packaging worker.
- `shadow_nhl_ref_games_2026-27.jsonl`: 572 rows, schema `cla922.nhl_ref_whistle.game.v2`; HIGH 83, MID 371, LOW 108, UNRATED 10; 87 pregame crews, 485 crews of record; every row has `action` NONE. The 118 early-October games have no team codes, so their key is date plus game id.
- `r922_variant_ot60.jsonl`: desk-check variant of the rater with every game on 60 minutes; not used by any reported number.
- `cla922_nhl_ref_whistle.py`: Python port of the rater with a `--selftest`. **Unexecuted**: Python did not run in this runner, and a saved `.jq` file cannot be executed here either, so every number above came from the same programs pasted inline.
