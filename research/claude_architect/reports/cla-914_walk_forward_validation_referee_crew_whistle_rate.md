# CLA-914 — Walk-Forward Validation, pass 4: Referee crew whistle rate (catalog row NBA-11)

Claude Architect Worker 3, 2026-12-30, 04:31–05:05 AM PT. Research, shadow and monitor spec only. No bets, no RFQs, no production edits, no database opened, no commit.

## 0. Verdict

**REJECT for promotion. Fourth pass, same answer, on 35% more games and a stricter baseline.** The crew whistle index must not change any leg probability, leg selection, ticket rule, booster filter or Dabble pick. It stays a shadow tag plus four cheap monitors (section 11).

| Target in the brief | Result this pass | Verdict |
|---|---|---|
| 90%+ legs (3,504 tight legs, 113 games) | Hit minus mid by crew bucket: LOW +0.7 ± 0.9, MID +0.1 ± 0.6, HIGH −0.4 ± 1.2 points. Walk-forward Brier 0.06179 at the mid; 0.06178, 0.06181, 0.06185 with the three crew variants | Reject |
| Protected star floors (YES floors, standard series as stand-in) | 90%+ YES floors: LOW +1.6 ± 1.7, MID −1.2 ± 1.3, HIGH +1.0 ± 2.1. Walk-forward 0.07338 at the mid; 0.07338, 0.07347, 0.07342 with crew | Reject |
| NO ceilings | 90%+: LOW +0.4 ± 1.1, MID +0.6 ± 0.6, HIGH −1.0 ± 1.5. Walk-forward 0.05781 vs 0.05780, 0.05781, 0.05787 | Reject (and player NO ceilings are banned live anyway) |
| Tail-total boosters | Final minus DraftKings close on crew z: +0.77 ± 0.83 points (placebo: 157 of 402 shifts as large). Crew term makes walk-forward Brier worse on 5 of 6 tail events | Reject |
| Dabble 16-leg accuracy | Best case +0.3 points of slip clear rate at the data-based ceiling (section 10); not measurable | Reject |
| Combo multiplier efficiency | Extreme-crew games do not cluster misses more (variance ratio 1.03 vs 1.00) | No rule |
| Pre-bet / post-mortem audit | Keep the crew row as information. Retire the `W1` warning. Two deployed items need Blaine's review (section 9) | Audit findings, no code changed |

Three things are new and worth knowing:

1. **The trait is real and still does nothing for legs.** One crew SD is worth +1.07 fouls per 48 (t 3.4, 405 games) and the same sign on 92 games no earlier pass had seen (+0.65 ± 0.73). No leg class shows it.
2. **The DraftKings total leans with the crew, but only suggestively.** Close minus open rises 0.44 points per crew SD on all 403 games (t 2.7), 0.33 winsorised at ±8 points (t 2.3) and 0.16 without the 14 games whose line moved 8 or more (t 1.2). CLA-612 had t 1.2 on 342 games. What is left after the close is +0.77 ± 0.83. Nothing usable either way.
3. **A convincing-looking lead died on an independent sample.** Assist legs beat the mid by 1.93 points per crew SD (t 3.4, 0 of 112 placebo shifts, both sides, both date blocks). Game-level assists show the effect only inside the 111 December leg games (+1.75, t 3.0) and nothing in the other 294 games of the season (+0.01, t 0.04). It is a one-month coincidence in which games high-whistle crews drew. Section 8 keeps it as a single pre-registered forward check, nothing more.

Honest limits: one season month of real legs, 113 games; the tracker universe has no Protected-series tickers, so Protected floors are judged on standard-series YES floors (CLA-303 and CLA-808 found the two mids equal); all numbers came from inline `jq`; the Python file is unexecuted.

## 1. What this pass adds

Earlier work on this row: CLA-022 (design), CLA-148 (walk-forward, pass 1), CLA-238 (prototype), CLA-333 (leg rules), CLA-427 (post-mortem), CLA-519 (cross-sport), CLA-612 (live and sharp). All null. This pass does not repeat them.

| | Earlier passes | This pass |
|---|---|---|
| 2026-27 games with officials | 344 | **447** (ESPN grading files fill Nov 18–30, Dec 23, Dec 26) plus 3 Dec 22 games from pregame crews |
| Rated games (every referee has 10+ prior games) | not reported | 405 |
| Real-leg games | 84 | **113 rated of 117** |
| Real legs | 13,215 (CLA-053 panel, to Dec 25) | 15,095 (CLA-781 tracker decision rows, Dec 3–26), 14,556 rated |
| Baseline | ask, or min(model, mid) | **tight mid** (the house anchor since CLA-781) |
| Untouched dates | none | **Dec 22, 23, 26**: 24 games, 2,221 legs at 75c+ |
| Game-level market test | 342 games, close only | 403 games with DraftKings open and close |

New tests: unseen-game persistence; three pre-specified walk-forward variants against the mid; a never-scored date block; per-market slopes with placebo; a game-level box check on an independent sample; total tails against the close with walk-forward; open-to-close absorption with placebo; replay of the deployed crew pace veto; same-game clustering; a power calculation.

Scope kept to NBA. NHL is row NHL-08 (CLA-922, pass 4, queued). NCAAB has no pregame officials on disk and is excluded from live tickets. NFL referee identity showed no persistence (CLA-148, r −0.02). NCAAF summaries list no officials. MLB umpires are row MLB-06.

## 2. Data and method

**Sources (all JSON or CSV, read-only).**
- `research/context/ref_history/nba_games_refs.csv`: 3,660 games, 2023-24 to 2025-26 (officials, fouls, free throws, points, minutes).
- `data/raw/nba_v2/summary/*.json` and `data/raw/grading/espn_nba_*.json`: 643 files, 447 unique finished 2026-27 games, Oct 20–Dec 26. Every one has officials and a DraftKings open and close total.
- `research/context/2026-12-DD.json`, Dec 8–26: 89 pregame NBA crews with fetch times and the production indices.
- `research/claude_architect/reports/CLA-781_scripts/g781.jsonl`: one decision row per settled tracker leg (last quote at least 30 minutes before tip), outcome, mid, width.

**Holdout.** The game extract drops any game with a Pacific date of Dec 27 or later before anything is stored. The leg file already stops at Dec 26. Context files for Dec 27–29 were not read. No Dec 27+ result was opened.

**Exact feature definition (unchanged from CLA-238, so results are comparable).**
- Per game: `w` = total fouls × 48 / minutes played.
- League mean as of the date: season-to-date mean blended with last season's mean at weight 30 games.
- Team term: each team's mean deviation from the league this season, shrunk with K = 8.
- Game residual `e` = `w` − league − home team term − away team term.
- Referee rating = sum of prior residuals / (prior games + 100). Ratings carry into a new season at 0.6.
- Crew index `cw` = sum of the three referee ratings. Only games on strictly earlier dates enter.
- `z` = (`cw` − mean) / SD over rated games of this season strictly before the date (prior-season moments until 100 exist).
- Rated = every referee in the crew has at least 10 prior games.
- Buckets: `HIGH` z ≥ 1.0, `LOW` z ≤ −1.0, `MID` otherwise. On 405 rated games: 65 HIGH, 267 MID, 73 LOW; z mean −0.08, SD 1.05. Two MID games entered from the history CSV without a score or close, so section 4 uses 403.

**Pregame honesty.** 86 pregame crews have a box on disk. 85 equal the crew that worked the game and their z agrees to 2e-16. One crew changed. All 89 pregame crews were fetched before tip, 88 of them at least 30 minutes before (the leg decision time); the median lead is 6.0 hours. Legs use the pregame crew wherever a snapshot exists (11,451 legs; 11,069 rated). Dec 3–7 and Dec 21 have no snapshot, so those legs use the crew of record; given 85 of 86, that is a small approximation and it is flagged in the coverage table.

**Leg filters.** Rated game, mid present, quote width 5c or less ("tight"). 14,039 legs pass. "90%+" means mid ≥ 0.90: 3,504 legs (875 YES floors, 2,629 NO ceilings).

**Errors.** Leg statistics use game-clustered standard errors. Walk-forward differences use date clusters. Placebo is a cyclic shift of z across games in date order, step 1.

**Coverage by date (legs / rated / with pregame crew row).**

| Dec | Legs | Rated | Pregame | | Dec | Legs | Rated | Pregame |
|---|---:|---:|---:|---|---|---:|---:|---:|
| 3 | 446 | 289 | 0 | | 16 | 1,607 | 1,480 | 1,607 |
| 4 | 286 | 286 | 0 | | 17 | 405 | 405 | 405 |
| 5 | 290 | 290 | 0 | | 18 | 1,494 | 1,494 | 1,494 |
| 6 | 862 | 862 | 0 | | 21 | 1,227 | 1,227 | 0 |
| 7 | 533 | 533 | 0 | | **22** | 372 | 233 | 372 |
| 8 | 304 | 304 | 304 | | **23** | 1,840 | 1,724 | 1,840 |
| 10 | 1,843 | 1,843 | 1,843 | | 25 | 713 | 713 | 713 |
| 11 | 131 | 131 | 131 | | **26** | 952 | 952 | 952 |
| 12 | 1,056 | 1,056 | 1,056 | | | | | |
| 13 | 734 | 734 | 734 | | Total | 15,095 | 14,556 | 11,451 |

Bold dates were never scored by an earlier whistle pass.

## 3. Does the trait still persist?

Slope of the realised residual on the as-of index, 405 rated games of 2026-27.

| Test | Games | Slope per crew SD | SE | t | r |
|---|---:|---:|---:|---:|---:|
| Fouls per 48, all | 405 | +1.07 | 0.31 | 3.4 | 0.17 |
| Free throws per 48 (free-throw index) | 405 | +1.82 | 0.55 | 3.3 | 0.16 |
| Points per 48 (points index) | 405 | −0.12 | 0.85 | −0.1 | −0.01 |
| Fouls, games earlier passes had | 313 | +1.17 | 0.35 | 3.3 | 0.19 |
| **Fouls, games no pass had seen** (Nov 18–30, Dec 23, Dec 26) | 92 | +0.65 | 0.73 | 0.9 | 0.09 |
| Fouls, Oct–Nov | 250 | +0.89 | 0.44 | 2.0 | 0.13 |
| Fouls, December | 155 | +1.54 | 0.43 | 3.6 | 0.28 |

The whistle and free-throw tendencies are real and hold their sign on unseen games. The crew points index has no persistence at all, which matters for the pace veto in section 9.

**What one crew SD is worth in the box score (raw per-48 totals for both teams, 405 games).**

| Stat | Per crew SD | SE | t |
|---|---:|---:|---:|
| Fouls | +1.33 | 0.31 | 4.3 |
| Free throws attempted | +1.60 | 0.56 | 2.9 |
| Free throws made | +1.15 | 0.47 | 2.5 |
| Possessions (per team) | +0.50 | 0.21 | 2.4 |
| Points | +1.85 | 0.87 | 2.1 |
| Field goals made | +0.32 | 0.34 | 0.9 |
| Rebounds | −0.23 | 0.41 | −0.6 |
| Threes made | +0.07 | 0.26 | 0.3 |
| Assists (team-adjusted) | +0.55 | 0.31 | 1.8 |

About one made free throw per game per crew SD, spread over roughly twenty players. That is the whole mechanism.

## 4. Game totals and tail-total boosters

403 rated games with a DraftKings close. SD of final minus close is 17.5 points.

| Crew bucket | Games | Mean final − close | Over close+10 | +15 | +20 | +25 | Under close−10 | −15 | −20 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| LOW | 73 | −2.3 | 26.0% | 12.3% | 9.6% | 6.8% | 30.1% | 20.5% | 16.4% |
| MID | 265 | −0.4 | 26.8% | 20.4% | 12.1% | 6.8% | 30.2% | 19.6% | 12.8% |
| HIGH | 65 | +1.0 | 32.3% | 27.7% | 9.2% | 4.6% | 29.2% | 18.5% | 7.7% |

Read as boosters: NO Over close+20 hit 90.8% under HIGH crews, 87.9% MID, 90.4% LOW; NO Over close+25 hit 95.4%, 93.2%, 93.2%. Two of the 21 cells lean the expected way: Over close+15 (18 of 65 HIGH against 9 of 73 LOW, z 2.3) and Under close−20 (5 of 65 against 12 of 73, z 1.6). The neighbouring rungs do not follow (Over +20: 9.2% vs 9.6%; Over +25: 4.6% vs 6.8%), so this is not a shifted distribution, and the walk-forward below gives the +15 rung a gain of only 0.0013 Brier at t −1.0.

- Slope of final minus close on z: **+0.77 ± 0.83 points** (t 0.9). Placebo: 157 of 402 shifts were as large.
- Absolute miss on z: −0.06 ± 0.51. Crews do not widen or narrow the distribution.

**Walk-forward on tail events.** Burn-in 150 rated games; 250 test games on 39 dates. Base model: the event's rate on earlier games (the rung is already relative to the close). Crew model: that rate plus a one-parameter crew term fitted on earlier games (ridge 5).

| Event | Rate | Brier, base | Brier, crew | Difference | t (date clusters) |
|---|---:|---:|---:|---:|---:|
| Over close+10 | 29.2% | 0.20782 | 0.20866 | +0.00085 | 0.8 |
| Over close+15 | 20.8% | 0.16525 | 0.16394 | −0.00131 | −1.0 |
| Over close+20 | 12.8% | 0.11253 | 0.11346 | +0.00093 | 0.9 |
| Under close−10 | 28.4% | 0.20491 | 0.20652 | +0.00161 | 1.0 |
| Under close−15 | 19.2% | 0.15600 | 0.15682 | +0.00082 | 2.2 |
| Under close−20 | 13.6% | 0.11841 | 0.12000 | +0.00159 | 1.1 |

Positive means the crew term is worse. It is worse on 5 of 6.

**Second-order: does the book move with the crew?** Suggestive, not established.

| Close minus open on z | Games | Slope per crew SD | SE | t |
|---|---:|---:|---:|---:|
| All games, raw | 403 | +0.44 | 0.17 | 2.7 |
| Winsorised at ±8 points | 403 | +0.33 | 0.14 | 2.3 |
| Winsorised at ±5 points | 403 | +0.25 | 0.13 | 1.9 |
| Without the 14 games that moved 8+ | 389 | +0.16 | 0.13 | 1.2 |
| Moves under 5 points only | 351 | +0.11 | 0.11 | 1.0 |

The raw slope passes the placebo (2 of 402 shifts as large) and holds in two of three date blocks (+0.44 on 178 games to Nov 17, −0.18 on 70 games Nov 18–30, +0.67 on 155 December games). But 13 of the 14 big moves are downward, several are plainly stale opens (two Christmas games "opened" 16 and 18 points above the close), and six of them fell on crews below −1. A sign count that ignores size gives the same mild lean: under LOW crews the line rose in 19 games and fell in 41; under HIGH crews 30 and 30 (z about 2.1). Mean move: −1.66 LOW, −0.51 MID, −0.14 HIGH.

My reading: the book probably takes some of the crew into the close, as CLA-620 found for the NHL, but this sample cannot size it; the honest range is +0.1 to +0.4 points per crew SD. CLA-612 saw t 1.2 on 342 games. The box-score effect is about +1.2 made free throws and +1.9 ± 0.9 points per SD, and the part left after the close is +0.77 ± 0.83 (+0.62 ± 0.86 without the big-move games). Nothing usable is left at the tails whichever way the absorption question falls.

Caveat: ESPN's "open" can be days old, so the move contains far more than the crew. The monitor in section 11 uses the winsorised form.

**Booster verdict:** no crew filter for NBA tail totals in either direction.

## 5. Legs: bucket tables at 90%+

Hit rate against the tight mid, in points; ± is one game-clustered SE.

| Class | LOW | MID | HIGH |
|---|---|---|---|
| All 90%+ (3,504 legs) | 654 legs, 93.9 vs 93.1, **+0.7 ± 0.9** | 2,385, 93.3 vs 93.2, **+0.1 ± 0.6** | 465, 92.7 vs 93.1, **−0.4 ± 1.2** |
| YES floors 90%+ (875) | 168, 94.0 vs 92.4, +1.6 ± 1.7 | 584, 91.3 vs 92.5, −1.2 ± 1.3 | 123, 93.5 vs 92.5, +1.0 ± 2.1 |
| YES floors 90–96 (814) | 156, 94.2 vs 92.1, +2.1 ± 1.8 | 544, 90.6 vs 92.1, −1.5 ± 1.4 | 114, 93.0 vs 92.1, +0.9 ± 2.2 |
| YES floors 96%+ (61) | 11 of 12 | 40 of 40 | 9 of 9 |
| NO ceilings 90%+ (2,629) | 486, 93.8 vs 93.4, +0.4 ± 1.1 | 1,801, 94.0 vs 93.4, +0.6 ± 0.6 | 342, 92.4 vs 93.4, −1.0 ± 1.5 |
| All 85–90 (2,981) | 584, 87.5 vs 87.4, +0.1 ± 1.4 | 2,019, 88.7 vs 87.4, +1.3 ± 0.7 | 378, 87.8 vs 87.5, +0.3 ± 1.7 |

Games per bucket: 22 LOW, 76 MID, 15 HIGH. Brier of the mid on all 90%+ legs: 0.06188. No bucket differs from its mid by 1.5 SE. The 96%+ YES floors hit 60 of 61 whatever the crew, which again agrees with the 96c Protected floor finding of the leg-rules briefs and gives the crew nothing to add.

**By market and side, 90%+ (legs, hit minus mid).**

| Market, side | LOW | MID | HIGH |
|---|---|---|---|
| Points YES | 19, −7.4 ± 7.8 | 91, −3.8 ± 3.5 | 20, +3.7 ± 4.8 |
| Points NO | 120, −2.5 ± 2.8 | 440, −0.1 ± 1.2 | 75, −0.8 ± 3.1 |
| Rebounds YES | 68, +6.0 ± 1.4 | 230, +0.3 ± 1.8 | 49, −0.6 ± 3.6 |
| Rebounds NO | 120, +1.7 ± 2.1 | 448, +0.6 ± 1.1 | 81, −0.9 ± 2.9 |
| Assists YES | 58, −1.6 ± 3.8 | 170, +0.1 ± 1.9 | 36, −2.1 ± 4.1 |
| Assists NO | 100, +3.4 ± 1.6 | 395, +0.1 ± 1.1 | 84, −3.4 ± 2.1 |
| Threes YES | 23, +4.2 ± 4.3 | 93, −4.7 ± 3.6 | 18, +8.6 ± 0.2 |
| Threes NO | 146, −0.2 ± 2.1 | 518, +1.5 ± 1.1 | 102, +0.9 ± 2.2 |

Twenty-four cells. The two that stand out (rebounds YES under LOW crews, 67 of 68; threes YES under HIGH, 18 of 18) are small near-all-hit cells whose clustered SE collapses toward zero and should not be read as a t. An exact binomial on 67 of 68 against a 92.5% mid gives about 0.03, unremarkable among 24 cells. Neither has a mechanism and neither appears in the slope table below.

**Slopes: points of hit rate above mid per crew SD.** "Signed" multiplies z by +1 for YES and −1 for NO, so a positive number means more whistles push the stat up.

| Set | Legs | Slope | SE | t |
|---|---:|---:|---:|---:|
| 90%+, all markets signed | 3,504 | +0.48 | 0.45 | 1.1 |
| 90%+, points signed | 765 | +1.26 | 0.97 | 1.3 |
| 90%+, assists signed | 843 | +1.27 | 0.77 | 1.7 |
| 90%+, rebounds signed | 996 | −0.19 | 0.68 | −0.3 |
| 90%+, threes signed | 900 | −0.07 | 0.70 | −0.1 |
| 90%+, YES floors (plain z) | 875 | +0.55 | 0.79 | 0.7 |
| 90%+, NO ceilings (plain z) | 2,629 | −0.42 | 0.50 | −0.8 |
| 75%+, all signed | 10,952 | +0.52 | 0.39 | 1.3 |
| 75%+, points signed | 2,804 | +0.67 | 0.59 | 1.1 |
| 75%+, assists signed | 2,189 | **+1.93** | 0.57 | **3.4** |
| 75%+, rebounds signed | 3,094 | −0.68 | 0.55 | −1.2 |
| 75%+, threes signed | 2,865 | +0.59 | 0.69 | 0.9 |
| All tight, all signed | 14,039 | +0.25 | 0.41 | 0.6 |

Placebo at 75%+ (112 shifts): pooled, 19 as large; points, 25 as large; pooled 90%+, 35 as large; assists, none.

The points lean that passes 1 and 2 reported (+1.2 ± 0.8 per index unit in CLA-148, +0.84 per SD in CLA-238) is still positive and still about one SE from zero: +1.26 ± 0.97 at 90%+, +0.67 ± 0.59 at 75%+. More data has not sharpened it. The assists row is taken apart in section 8.

## 6. Walk-forward on legs

**Design, fixed before scoring.** Training legs: rated, tight, mid ≥ 0.75, all dates strictly before the test date. Five burn-in dates (Dec 3–7), then 13 test dates (Dec 8–26, 96 games, 9,261 legs). Model: `p = sigmoid(logit(mid) + c × signed z)`, `c` by ridge Newton (penalty 20).

- **V1** points only, one coefficient (the CLA-238 convention; other markets stay at the mid).
- **V2** all markets, one coefficient.
- **V3** one coefficient per market.

**Fold coefficients (log-odds per signed crew SD).**

| Test date | Train legs | Test legs | V2 pooled | Points | Assists | Rebounds | Threes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dec 8 | 1,691 | 228 | −0.042 | −0.037 | +0.055 | −0.013 | −0.121 |
| Dec 10 | 1,919 | 1,298 | −0.030 | −0.035 | +0.070 | −0.001 | −0.111 |
| Dec 11 | 3,217 | 108 | +0.005 | −0.046 | +0.160 | −0.017 | −0.037 |
| Dec 12 | 3,325 | 793 | +0.009 | −0.021 | +0.153 | −0.030 | −0.028 |
| Dec 13 | 4,118 | 562 | +0.033 | +0.042 | +0.208 | −0.066 | −0.003 |
| Dec 16 | 4,680 | 1,157 | +0.035 | +0.040 | +0.213 | −0.061 | −0.001 |
| Dec 17 | 5,837 | 300 | +0.061 | +0.045 | +0.178 | −0.012 | +0.057 |
| Dec 18 | 6,137 | 1,169 | +0.059 | +0.033 | +0.161 | −0.004 | +0.064 |
| Dec 21 | 7,306 | 909 | +0.064 | +0.024 | +0.181 | +0.004 | +0.071 |
| Dec 22 | 8,215 | 167 | +0.045 | +0.014 | +0.144 | −0.028 | +0.076 |
| Dec 23 | 8,382 | 1,299 | +0.039 | +0.007 | +0.134 | −0.024 | +0.063 |
| Dec 25 | 9,681 | 516 | +0.043 | +0.027 | +0.162 | −0.040 | +0.054 |
| Dec 26 | 10,197 | 755 | +0.049 | +0.050 | +0.172 | −0.042 | +0.051 |

The points coefficient changes sign during the month and settles near +0.03, about a third of a point of hit rate at 90%.

**Out-of-sample Brier (lower is better). Difference = crew minus mid; t on 13 date clusters; "dates" = test dates on which the crew model was better.**

| Test set | Legs | Hit | Mid | V1 | V2 | V3 | Best difference (t; dates) |
|---|---:|---:|---:|---:|---:|---:|---|
| **All 90%+** | 2,983 | 93.4% | **0.06179** | 0.06178 | 0.06181 | 0.06185 | V1 −0.00001 (t −0.5; 7 of 13) |
| **YES floors 90%+** | 763 | 92.0% | **0.07338** | 0.07338 | 0.07347 | 0.07342 | none better; V2 +0.00009 (t 1.9; 3 of 13) |
| **NO ceilings 90%+** | 2,220 | 93.8% | **0.05781** | 0.05780 | 0.05781 | 0.05787 | V1 −0.00001 (t −0.8; 6 of 13) |
| YES floors 96%+ | 49 | 100% | 0.00120 | 0.00120 | 0.00121 | 0.00125 | none |
| Points 90%+ | 659 | 92.3% | 0.07139 | 0.07137 | 0.07131 | 0.07137 | V2 −0.00008 (t −1.5; 9 of 13) |
| Assists 90%+ | 715 | 93.4% | 0.06051 | — | 0.06059 | 0.06061 | none |
| Assists 75%+ | 1,850 | 88.0% | 0.10323 | — | 0.10317 | 0.10274 | V3 −0.00049 (t −1.2; 8 of 13) |
| All 75%+ | 9,261 | 86.5% | 0.11334 | 0.11334 | 0.11331 | 0.11328 | V3 −0.00006 (t −0.5; 7 of 13) |

The largest gain anywhere is 0.0005 Brier with t −1.2. On the three classes the brief names, the mid is equal to or better than every crew variant to the fourth decimal. Promotion needs t ≤ −3.0.

## 7. Forward block and the `W1` warning

**Dates no earlier pass scored (Dec 22, 23, 26; 24 games).**

| Slope, signed, per crew SD | Earlier dates (89 games) | Unseen dates (24 games) |
|---|---|---|
| All 75%+ | +0.59 ± 0.42 (8,731 legs) | +0.14 ± 0.99 (2,221) |
| All 90%+ | +0.71 ± 0.45 (2,766) | **−0.87 ± 1.17** (738) |
| Points 90%+ | +1.34 ± 1.08 (597) | +0.64 ± 2.04 (168) |
| Points 75%+ | +0.48 ± 0.66 (2,245) | +1.77 ± 1.30 (559) |
| Assists 75%+ | +1.76 ± 0.62 (1,737) | +3.04 ± 1.21 (452) |
| Rebounds 75%+ | −0.39 ± 0.54 (2,465) | −2.47 ± 1.85 (629) |
| Threes 75%+ | +0.83 ± 0.76 (2,284) | −0.83 ± 1.45 (581) |

The pooled 90%+ lean that passes 1 and 2 carried (+0.71 here on their dates) turns negative on unseen dates. Walk-forward Brier on the unseen 90%+ legs (738 legs): mid 0.07127; V1 0.07126; V2 0.07131; V3 0.07119. The V3 gain is 0.00008 on three dates, which is not a test.

**Dec 26 alone (8 games, coefficients frozen through Dec 25).** 755 legs: mid 0.11469; V1 0.11466; V2 0.11475; V3 0.11448. The 248 legs at 90%+ hit 93.1%: mid 0.06371; V1 0.06368; V2 0.06375; V3 0.06359. Indistinguishable.

**`W1_PTS_YES_LOW_WHISTLE` (CLA-333's warning: points YES legs under low-whistle crews; the placed cell was 23 of 39 against an 84% ask).** Points YES legs with mid 0.75–0.90:

| | LOW | MID | HIGH |
|---|---|---|---|
| Earlier dates | 140 legs, 18 games: 81.4 vs 82.3, −0.9 ± 2.2 | 433: 84.5 vs 81.7, +2.8 ± 1.4 | 78: 83.3 vs 82.4, +1.0 ± 5.9 |
| Unseen dates | 24 legs, 4 games: 83.3 vs 82.6, +0.7 ± 6.8 | 121: 76.0 vs 82.8, −6.8 ± 3.2 | 14: 78.6 vs 81.6, −3.0 ± 2.4 |
| All 75%+ | 183 legs, 22 games: 82.0 vs 83.3, **−1.3 ± 2.1** | 645: 83.4 vs 83.3, +0.1 ± 1.3 | 112: 84.8 vs 83.8, +1.0 ± 4.3 |

On Dec 26 the single LOW game went 7 of 7. `W1` has now failed in CLA-427's out-of-window test, on the wider tracker universe and on unseen dates. **Recommendation: retire the tag** so the audit stops printing a warning with no evidence behind it.

## 8. The assists lead, and why it is rejected

This is the cautionary part of the pass. By the usual checks the lead looked strong:

| Check on assist legs, 75%+ | Result |
|---|---|
| Signed slope, all dates | +1.93 ± 0.57, t 3.4 (2,189 legs, 113 games) |
| Placebo | 0 of 112 shifts as large (placebo SD 0.62) |
| First half (to Dec 13) / second half | +2.64 ± 0.86 / +1.21 ± 0.71 |
| Earlier dates / unseen dates | +1.76 ± 0.62 / +3.04 ± 1.21 |
| YES legs / NO legs (plain z) | +3.18 ± 1.20 / −1.62 ± 0.70 (consistent) |
| Pregame crews only | +2.56 ± 0.61, t 4.2 (1,673 legs, 86 games) |
| Fold coefficient | positive in all 13 folds, +0.13 to +0.21 from Dec 11 |

Three things say it is not real:

1. **No mechanism.** More free throws mean fewer assisted baskets, not more. The realised whistle does not move assist legs: +0.11 ± 0.13 points per extra foul per 48 (t 0.85, 2,154 legs).
2. **Independent games show nothing.** Team-adjusted game assists per crew SD:

| Games | n | Slope | SE | t |
|---|---:|---:|---:|---:|
| The leg games (Dec 3–26) | 111 | +1.75 | 0.58 | 3.0 |
| **Every other rated game this season** | 294 | **+0.01** | 0.37 | 0.0 |
| December | 155 | +1.30 | 0.47 | 2.8 |
| October–November | 250 | −0.11 | 0.42 | −0.3 |

   The leg slope is the December game-level slope seen through props. It says high-whistle crews happened to work high-assist games in December. Two and a half months before that, with more than twice the games, the relationship is zero.
3. **It does not pay out of sample.** Walk-forward gain on assist legs 0.0005 Brier (t −1.2); at 90%+ the crew model is worse (0.06061 vs 0.06051).

About 200 cells were examined this pass (section 12); one |t| ≥ 3 by chance is unremarkable.

Lesson for the gate: a date-block split inside one month and a placebo both passed here. The check that caught it was the same quantity measured at game level on games outside the leg window. That check costs one `jq` pass and should come before any "unseen dates" claim.

Disposition: **rejected.** One pre-registered forward check stays open (`M914-AST`, section 11): team-adjusted assists on crew z over the first 150 rated games dated after Dec 26, evaluated once. I expect it to return null.

## 9. Audit of deployed rules (for Blaine's review; nothing was changed)

**a. `NBA_FAST_PACE_Z` in `research/live_snipe/tail_total_boosters.py` (BP-88) vetoes NBA total boosters when the production crew pace z is 1.0 or more.** Replay on the 86 December pregame games with a box on disk:

| | Games | Realised possessions | Mean final − close | Over close+10 | +15 | +20 |
|---|---:|---:|---:|---:|---:|---:|
| Vetoed (pace z ≥ 1) | 6 | 99.4 | +4.5 | 2 | 1 | 1 |
| Kept | 80 | 100.1 | +0.3 | 24 | 14 | 8 |

Correlation of the production pace z with realised possessions: −0.01. Vetoed games were not faster. The crew points index has no persistence this season (r −0.01, 405 games, section 3). Six games is far too few to judge the tail rates, but nothing here supports the veto, and it removes about 7% of games from the booster pool. Recommendation: review; a shadow count costs nothing (`M914-PACEVETO`).

**b. The production whistle index is stamped through 2025-26** (`crew_index_asof_through_2025_26` in the context files) and is not refreshed in season. It correlates 0.73 with the season-centred as-of z used here, and 0.14 with realised fouls against 0.17 for the as-of z. It is weaker, not broken. Since no rule should act on it, the practical step is a `PROD_INDEX_STALE` flag in the audit row, not a rebuild.

**c. Same-game clustering.** For tight legs at 85%+ (6,485 legs), the game-level variance ratio (squared sum of leg residuals over the binomial sum) is 0.98 LOW, 1.00 MID, 1.10 HIGH; 1.03 for |z| ≥ 1 against 1.00. Extreme crews do not make a game's legs fail together. The tracker universe mixes YES and NO on the same ladders, which cancels part of any shared shock; at player level the ratios are 1.36, 1.08, 1.29 on 22, 76 and 15 games, which I would not read as a finding. No crew term belongs in ticket correlation or multiplier pricing.

**d. Pregame crew integrity.** 85 of 86 pregame crews equal the crew of record. A `CREW_CHANGED` flag for the post-mortem is enough.

## 10. Why further walk-forward passes cannot succeed soon

**Ceiling from arithmetic.** One crew SD adds about 1.15 made free throws per game. A star taking a quarter of his team's free throws gains about 0.14 points. With a points SD of 7, a 90% floor sits where the density is 0.175 per SD, so the floor moves 0.14 × 0.175 / 7 = **0.35 points of hit rate per crew SD** (0.58 if the whole +1.85 point effect is used; 0.56 at an 80% floor). That is before the market takes its share.

**Ceiling from data.** With the realised free-throw surplus known exactly, points legs gain only 0.06 ± 0.06 points per extra attempt per 48 (2,760 legs). One crew SD is 1.3–1.8 attempts, so a perfect whistle forecast is worth about **0.1 points per crew SD**, with an upper 95% bound near 0.3.

**Smallest slope this sample could confirm at t = 3, and the games needed for the ceiling.**

| Leg set | SE now (113 games) | Detectable at t 3 | Assumed true effect | Games needed | Seasons of full coverage (1,230 games) |
|---|---:|---:|---:|---:|---:|
| Points 75%+ | 0.59 | 1.77 | 0.5 (generous) | 1,416 | 1.2 |
| Points 75%+ | 0.59 | 1.77 | 0.3 (upper data bound) | 3,934 | 3.2 |
| Points 75%+ | 0.59 | 1.77 | 0.1 (data estimate) | 35,400 | 29 |
| Points 90%+ | 0.97 | 2.91 | 0.4 | 5,981 | 4.9 |
| All 90%+ signed | 0.45 | 1.35 | 0.3 | 2,288 | 1.9 |
| YES floors 90%+ | 0.79 | 2.37 | 0.4 | 3,967 | 3.2 |
| NO ceilings 90%+ | 0.50 | 1.50 | 0.3 | 2,825 | 2.3 |

The tracker covered 117 games in 24 days. Even the generous row needs more than a full season of every game.

**And the prize is small.** If two legs of a six-leg ticket at 0.93 each really gained the generous 0.5 points, the ticket's chance goes from 64.70% to 65.40%; at the data estimate of 0.1 it goes to 64.84%. A 16-leg Dabble slip at 0.97 per leg clears 61.43%; five legs at +0.1 make it 61.74%. These assume the effect exists, is unpriced, and that enough extreme-crew games are on the slate (32% of legs sit in HIGH or LOW games).

Conclusion: stop re-running this family on monthly data. Let the monitors accumulate.

## 11. Implementable output

### 11.1 Thresholds (frozen)

| Item | Value |
|---|---|
| Rater | K 100 (referee), K 8 (team), league prior weight 30 games, season carry 0.6 |
| Rated crew | every referee ≥ 10 prior games |
| z centring | rated games of this season strictly before the date; prior-season moments until 100 exist |
| Buckets | HIGH z ≥ 1.0; LOW z ≤ −1.0 |
| Snapshot rule | score a slate with the latest rating snapshot dated before it |
| Usable pre-bet | crew fetched before tip and before the snapshot time of the ticket |
| Probability shift | **0.0, always** |
| Action | **NONE, always** |

### 11.2 Shadow schemas

`cla914.crew_whistle.monitor_game.v1`, one row per NBA game per slate:

| Field | Type | Notes |
|---|---|---|
| `schema`, `generated_at_utc`, `sport`, `slate` | string | sport is `nba` |
| `kalshi_event`, `espn_event_id` | string | `26DEC26AWYHOM` form; ESPN codes mapped GS→GSW, NY→NYK, SA→SAS, NO→NOP, UTAH→UTA, WSH→WAS |
| `crew` | list of string | normalised names |
| `crew_source` | string | `pregame_context` or `postgame_summary` |
| `fetched_at`, `tip_pt` | string or null | |
| `crew_usable_prebet` | bool | |
| `snapshot_asof` | string | date of the rating snapshot used |
| `crew_n_min` | number | smallest referee game count |
| `cw_idx`, `cw_z` | number or null | |
| `bucket` | string | `HIGH`, `MID`, `LOW`, `UNRATED` |
| `prod_whistle_z`, `prod_pace_z` | number or null | copied from the context file |
| `bp88_pace_veto` | bool | `prod_pace_z ≥ 1.0` |
| `dk_total_open`, `dk_total_close` | number or null | filled after the game for the monitors |
| `p_shift` | number | 0.0 |
| `action` | string | `NONE` |
| `flags` | list | `PROD_INDEX_STALE`, `CREW_CHANGED`, `CREW_UNRATED`, `NO_PREGAME_CREW` |

`cla914.crew_whistle.monitor_stat.v1`, one row per monitor per run: `schema`, `monitor`, `window_start`, `window_end`, `n_games`, `slope`, `se`, `t`, `placebo_exceed`, `threshold`, `status` (`OK`, `ALERT`, `INSUFFICIENT`).

### 11.3 Monitors (zero Grok, weekly, a few seconds of `jq` each)

| Id | Statistic | Today | Alert |
|---|---|---|---|
| `M914-PERSIST` | Fouls-per-48 residual on z, trailing 300 rated games | +1.07, t 3.4 | t < 2: the trait has faded, drop the tag |
| `M914-ABSORB` | Final minus close on z, season to date; also log close minus open (winsorised at ±8) on z | +0.77 ± 0.83; move +0.33, t 2.3 | final-minus-close t ≥ 3 on 600+ games: reopen tail totals |
| `M914-AST` | Team-adjusted assists on z, games after Dec 26 only, evaluated once at 150 games | not started | t ≥ 3: reopen assists; otherwise close for good |
| `M914-PACEVETO` | Count of BP-88 pace-vetoed NBA games and their over-tail outcomes | 6 of 86, no speed difference | none; quarterly review item |

### 11.4 Pseudocode

```
for each slate date D:
    snap  = latest rating snapshot with asof < D            # never the end state
    for each NBA game g on D with a pregame crew fetched before tip:
        r     = [snap.R[ref].resid_sum / (snap.R[ref].n + 100) for ref in g.crew]
        n_min = min(snap.R[ref].n for ref in g.crew)
        cw    = sum(r)
        z     = (cw - snap.mu) / snap.sd if n_min >= 10 else None
        bucket = UNRATED if z is None else HIGH if z >= 1 else LOW if z <= -1 else MID
        write monitor_game row with p_shift = 0.0, action = "NONE"
after games settle (never for sealed dates until the holdout is released):
    update ratings with each game's residual (fouls/48 - league - team_home - team_away)
    recompute M914-PERSIST, M914-ABSORB, M914-AST, M914-PACEVETO; write monitor_stat rows
```

Prototype: `CLA-914_scripts/cla914_whistle_monitor.py` (standard library only, **never executed**; the `jq` programs in the README are the reference).

### 11.5 Promotion criteria (pre-registered; all must hold)

1. A single cell named in advance, scored only on games after registration: leg slope with game-clustered t ≥ 3.0 on at least 150 new rated games.
2. Walk-forward Brier below the tight mid with date-clustered t ≤ −3.0 on at least 20 dates, better on at least 70% of them.
3. Sign matches the mechanism (points and totals up with z), and the realised whistle moves the same legs the same way with t ≥ 2.
4. The same quantity at game level shows the effect on games outside the leg window (the check that killed section 8).
5. Cyclic-shift placebo: at most 1% of shifts as large.
6. Present in both halves and on both YES and NO sides.
7. Paper test on single contracts, counted in the multiple-testing ledger, one untouched holdout, then Blaine's sign-off.

Kill rule: a family that fails criterion 2 in three consecutive passes is closed until a monitor alerts. NBA-11 has now failed four.

## 12. Multiple-testing ledger for this pass

| Family | Cells | Largest |t| | Note |
|---|---:|---:|---|
| Persistence diagnostics | 11 | 4.3 | Not a selection test |
| Game tail bucket cells | 21 | 2.3 | Over close+15, HIGH vs LOW; neighbouring rungs flat |
| Game tail walk-forward | 6 | 2.2 against | One t −1.0 in favour |
| Total move and close residual | 2 | 2.7 | Move; placebo 2 of 402 |
| Leg bucket cells, 90%+ | 45 | — | Two all-hit cells with collapsed SE |
| Leg slopes | 28 | 3.4 | Assists 75%+ |
| Leg walk-forward (3 variants × 11 sets) | 33 | 1.9 against | Primary: 3 variants on 90%+ |
| Block split and mediation | 23 | 4.2 | Assists, same data as above |
| `W1` forward cells | 12 | 2.1 | A MID cell, not `W1` |
| Game box slopes | 15 | 3.0 | Assists in leg games |
| Pace veto replay | 1 | — | 6 vetoed games |
| Same-game clustering | 3 | — | |
| Robustness re-checks after the desk-check | 7 | 2.3 | Winsorised and trimmed move slopes, strict unseen block |
| **Total** | **207** | | About 0.6 cells with \|t\| ≥ 3 expected by chance |

File: `CLA-914_scripts/multiple_testing_ledger.jsonl`. The cumulative count for the whistle family across CLA-148, 156, 238, 246, 333, 341, 427, 435, 519, 527, 612 and 620 is several hundred more; no cell in any of them has passed a forward test.

## 13. EE² check

- **Horizontal.** NBA here. NHL is CLA-922. NCAAB has no pregame officials and is off live tickets. NFL referee identity has no persistence. NCAAF has no officials on disk. MLB umpires are a separate row. Periods: not tested; the full-game effect is one made free throw, so quarter and half markets have less to find.
- **Vertical.** Data (447 games, 85 of 86 pregame crews correct) → index (persists) → calibration (no gain) → book reaction (close moves) → ticket correlation (none) → audit (two review items).
- **Mirror.** Both sides tested everywhere: YES and NO legs, over and under tails, HIGH and LOW crews. No side works.
- **Second-order.** DraftKings appears to move the total 0.1 to 0.4 points per crew SD by the close (suggestive; section 4). Any future edge would have to sit in the hours between crew posting (median 6.0 hours before tip) and that move, and CLA-612 found no lag in Kalshi mids.
- **Automation.** Four monitors, weekly, no Grok.

## 14. Recommendations (each needs Blaine's yes; none was acted on)

1. Keep crew whistle out of every probability, selection and sizing path. No change needed; this confirms the current state.
2. Review the BP-88 `NBA_FAST_PACE_Z` veto: it rests on a crew pace trait with no measured persistence and removes about 7% of NBA booster games.
3. Retire the `W1_PTS_YES_LOW_WHISTLE` warning and the `WHISTLE_HEADWIND` audit warning; keep the crew row as information with the four flags.
4. Mark NBA-11 closed in the family ledger and stop queueing walk-forward re-runs of it. Reopen only on a monitor alert. Point the freed cycles at families with unpriced signal.
5. Add the game-level out-of-window check (criterion 4) to the standard gate for any micro-stat lead.

## 15. Reproducibility and limits

- Folder: `research/claude_architect/reports/CLA-914_scripts/`. `README.md` holds programs P1–P22 as run, with a desk-check section; `README_addendum.md` holds P23–P25 (the robust move slopes, the strict unseen block and the crew fetch lead), which were run after that desk-check and changed two statements in this report. Extracts: `nba_hist.jsonl`, `ga_nba_raw.jsonl`, `crew_nba.jsonl`, `pregame_nba.jsonl`, `gz914.jsonl` (450 games with as-of and pregame z, close, open), `legs914.jsonl` (15,095 legs with crew z), `wf914.jsonl` (fold and row records), `box_team_raw.jsonl`, `prod_idx_nba.jsonl`.
- **Extracts are not durable.** `CLA-148_scripts/ctx_off.jsonl` and `nba_2026.jsonl` were on disk at 04:31 AM PT and gone by 04:43, with no delete from this session; most earlier whistle extracts were already missing. Everything here was rebuilt from raw files, and the README is written so it can be rebuilt again.
- Python and DuckDB were refused in this runner. All numbers are from inline `jq`. `cla914_whistle_monitor.py` has never been run.
- Legs on Dec 3–7 and Dec 21 use the crew of record instead of a pregame snapshot (none exists).
- The tracker universe has standard-series tickers only. Placed Protected legs were covered by CLA-427 through Dec 26 and were not re-scored.
- Team-adjusted assists use full-season team means for variance reduction; the crew z is as-of.
- ESPN open lines may be stale; the close-minus-open slope is evidence about the book, not a tradable signal.
- No Dec 27+ result was read. No production file, daemon, database or git state was touched.
