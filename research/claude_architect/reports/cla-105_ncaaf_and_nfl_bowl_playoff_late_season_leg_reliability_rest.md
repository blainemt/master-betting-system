# CLA-105: NCAAF and NFL bowl, playoff and late-season leg reliability: rest, opt-outs, motivation and weather

**Author:** Claude Architect (Worker 7). **Date:** 2026-12-26 PT. **Type:** research, spec and prototype only.
**Guardrails kept:** no database opened, no production code edited, no daemon touched, no bet or RFQ, nothing committed or pushed, no secrets read, no web tool used. Files written: this report and `CLA-105_scripts/` (extracts, README, an unexecuted prototype).

## Executive summary

1. **Late season does not change NFL game legs.** Tail totals and alternate spreads set relative to the closing line hit the same rates in weeks 15+, the final week and the playoffs as in weeks 1–14 (4,591 games, 2010–2026). A period-specific table did not improve the Brier score (it tied or lost in 14 of 16 rows and gained 0.0001 in the other two). Keep the CLA-086 line-relative offsets and add no period haircut.
2. **Late season does change NFL player legs, in four specific places.** Everything else stayed within about 2 points of its regular-season rate.
   - **Quarterback passing floors in the final week.** Above half the player's median they hit 63.6% against 72.8% expected (536 rows, 77 games).
   - **Quarterbacks on teams with 6 or fewer wins from week 15 on.** Passing floors hit 62.1% against about 73% (735 rows). The gap was negative in all six seasons, including 2026 so far. The same teams showed no gap in weeks 9–14, so this is a late-season effect, not a bad-team effect.
   - **Running backs on teams with 11 or more wins in the final week.** Rushing floors hit 52.7% against 66.2% (222 rows), negative in all five seasons. Even the lowest floors (35% of the median or less) went 21 of 27.
   - **Wind of 15 mph or more.** Passing floors above half the median hit 56–61% against 73%. This holds all season and matches CLA-026 and CLA-059.
   Taken together these four flags mark 1,663 late-season floor rows that hit 61.5% against 72.0% expected. A haircut learned only from earlier seasons lowered the Brier score in all five seasons that had one (0.2288 to 0.2192 overall). The 33,623 unflagged late-season rows were calibrated as they stood (69.3% against 68.9%).
3. **Rest shows up as absence first.** Regular players on 11+-win teams missed the final week 20.9% of the time (46 of 220), against 7.5% for all teams in weeks 4–14. Quarterbacks on those teams sat 22.7% of the time and played reduced volume another 9.1%.
4. **What stays safe.** In weeks 15–17 and the playoffs, floors already rated 90% or better hit 93.9% and 95.0% (687 and 242 rows) once the two flagged groups are removed. Playoff quarterback floors at half the median or less went 64 of 65. Reception floors at 35% of the median or less hit 95–98% in every period.
5. **Playoff rushing ceilings are the one leg type that gets safer.** A running back stayed under twice his median rushing yards in 96.3% of playoff games against 88.5% expected (163 rows), and in every one of five postseasons (196 of 202).
6. **NCAAF: the playoff looks like the regular season; non-playoff bowls are too few to certify anything.** In 19 bowls, underdog-side legs with 14 points of cushion went 13 of 19 against an 83.1% regular-season rate (one-sided p = 0.09). Favourite-side legs and total floors were at or above their regular-season rates; total ceilings at 17 and 21 points were about one game short. A 90% NCAAF leg needs about 21 points of spread cushion or 21–24 points of total cushion.
7. **Real placed legs do not test any of this yet.** Protected YES props in weeks 15–16 hit 29 of 45 against an 84.9% ask, but 11 of the 16 misses came from one game. Standard NO props stayed on their ask (85.6% against 86.2%, 104 legs).
8. **Recommendation.** Enforce four vetoes now (items in point 2) plus a final-week active-list check for players on 11+-win teams, because a veto costs only a forgone leg. Run six more flags in shadow. Section 8 has the filter table, section 10 the pseudocode, section 11 the shadow schema, section 12 the promotion rules.

**Main limits.** Baselines are box-score rates against a player's own trailing median, not market prices; no historical prop prices were readable in this runner. Weather is the observed kickoff value, not a forecast. The wins bucket is a proxy for clinch state. The floor panel only has players who logged a stat. I looked at roughly 400 cells; section 14 says which results survive that.

**Evidence labels.** `[C]` computed this pass with `jq` from local files. `[Q]` quoted from a committed report, not re-run. `[D]` arithmetic on `[C]` or `[Q]` numbers. `[H]` hypothesis or design choice. `[U]` outside fact, not verified.

---

## 1. Scope, data and method

**Standing rules applied.** Six core sports only; this brief covers NFL and NCAAF. Every Kalshi parlay keeps Protected Picks on, and every YES player prop is a `*PROT` contract. Dabble slips are exactly 16 legs. When a safer ceiling rung is at its exposure cap, the builder moves to a different player and never to a tighter rung. Leg hit probability and calibration come before quote value. Stakes are in dollars. This brief changes no stake: the only live action it proposes is a veto, which sets the flagged leg's stake to $0 and leaves the ticket stake as it was.

**This is a second pass.** An earlier worker built the extracts and a prototype in `CLA-105_scripts/` and stopped before writing the report. I checked its game table (period tags, team records on four known games), re-ran its two main tables from the extracts, and got the same figures the prototype quotes. Every number below was computed in this pass.

| Item | State |
|---|---|
| Databases, production code, daemons, git | Not touched |
| Python, DuckDB | Refused by the runner. All numbers come from single-line `jq` programs; the ones not already in the README are added to it |
| Odds API parquet (prop and alternate prices) | Not read (compressed). No leg here is compared with a historical market price |
| Web | Not used. No injury, depth-chart or forecast source was checked |
| Prototype `cla105_late_season_filters_proto.py` | **Not executed.** Edited to match this report; still untested |

**Inputs `[C]`**

| File | Content |
|---|---|
| `CLA-105_scripts/g105.jsonl` | 7,504 NFL games 1999–2026 (through Dec 25, 2026): closing spread and total, result, roof, observed wind and temperature, starting-QB change, each team's wins and losses before kickoff, period tag |
| `CLA-105_scripts/nfl_legs105.jsonl` | 68,865 tail legs for 4,591 games, 2010–2026, with walk-forward expected rates |
| `CLA-105_scripts/fl105.jsonl` | 144,297 player floor rows, 2021–2026 (player-game × market × rung at or below the prior median), with walk-forward expected rates |
| `CLA-105_scripts/ceil105.jsonl` | One row per player-game-market from the same panel (new this pass), for ceilings |
| `CLA-066_scripts/pg.jsonl` | Player-game stat rows 2020–2026, for the absence count |
| `CLA-062_scripts/gx.jsonl` | 311 completed 2026 NCAAF games with ESPN's DraftKings close |
| `CLA-103_scripts/panel_plc.jsonl` | Real placed Kalshi legs with ask and result |

**Definitions**

- **Period.** `E` = weeks 1–14. `L` = week 15 to the week before the last. `F` = final regular-season week (18 from 2021, 17 before). `P` = postseason.
- **Wins bucket.** A team's regular-season wins before kickoff: `hi` 11 or more, `mid` 7–10, `lo` 6 or fewer. Used only in L, F and P.
- **Floor ratio.** Rung divided by the median of the player's previous 8 games (current or previous season, at least 4 games). Bands: ≤ 0.35, ≤ 0.50, ≤ 0.65, ≤ 0.80, ≤ 1.00. "Above half" means ratio over 0.50.
- **Ceiling multiple.** A NO leg at `c` times the same median, for `c` = 1.5, 2, 2.5. It hits when the player finishes below it.
- **Expected rate (walk-forward).** For a row in season S, the hit rate of the same market and band (or leg class) in all earlier seasons, every period pooled. Nothing from season S or later enters it. The first scored seasons are 2010 for game legs, 2021 for floors and 2022 for ceilings.
- **Standard error.** Residuals (result minus expected) are summed within each game, and the SE is the root of the sum of squared game sums divided by the row count. Rows from the same game therefore count as one cluster. Tables built from a grouped pass centre the residuals on the cell mean first; where I have both versions they differ by under one point, and I show the larger.
- **Brier score.** Mean squared difference between the result and the expected rate. Lower is better.

**What the panel cannot see.** A rested starter who is inactive has no stat row, so he is not in the floor panel. The floor tables measure players who took the field; section 4.6 counts the ones who did not.

---

## 2. What earlier reports established `[Q]`

| Finding | Source |
|---|---|
| Teams with a clinched berth and no seed leverage sat their established QB in 53.7% of final-week games (29 of 54); every other state 6–14% | CLA-059 item 4 |
| Team passing of 175+ yards: 82.5% with a regular QB in calm weather, 58.2% with a backup in 10+ mph wind | CLA-059 item 2 |
| Against closing prop lines (30,968 priced legs), wind, backup QB and late season all had intervals spanning zero | CLA-059 item 7 |
| Eliminated teams do not under-perform the market | CLA-059 item 5 |
| Non-playoff bowl teams lost 2.25 of 11 tracked starters against 1.07 in an ordinary week; playoff teams 0.63 | CLA-062 item 2 |
| The market moves about 4.5 points for an absent starting QB; a third of that arrives after the last daily check | CLA-062 items 3–4, CLA-029 |
| Bowl outcome spread was no wider than the regular season; 14 points of cushion is an 80% leg, 21 points a 90% leg | CLA-062 item 8 |
| NFL rushing has no 90% floor at 40+ yards for any tier | CLA-108 |
| Kalshi lists no NCAAF player-prop series | CLA-083 |

The third row matters for reading this report. The flags below are reasons not to trust a trailing-stat probability. They are not evidence that the market misprices these legs.

---

## 3. NFL game legs: tail totals and alternate spreads `[C]`

Leg classes follow CLA-086. `TC k` = total at or below close + k. `TF k` = total above close − k. `SF k` = favourite wins by no more than spread + k. `SD k` = favourite loses by no more than k.

### 3.1 By period (test seasons 2010–2026)

| Family | Period | Legs | Games | Hit | Expected | SE | Brier, pooled table | Brier, period table |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Total ceiling (TC 17–28) | E | 14,144 | 3,536 | 94.1% | 93.3% | 0.3 | 0.0543 | 0.0543 |
| | L | 2,444 | 611 | 92.5% | 93.3% | 0.9 | 0.0681 | 0.0681 |
| | F | 1,024 | 256 | 93.8% | 93.3% | 1.3 | 0.0573 | 0.0576 |
| | P | 752 | 188 | 91.9% | 93.3% | 1.7 | 0.0734 | 0.0734 |
| Total floor (TF 14–21) | E | 10,608 | 3,536 | 91.3% | 91.1% | 0.4 | 0.0779 | 0.0779 |
| | L | 1,833 | 611 | 91.6% | 91.1% | 1.0 | 0.0754 | 0.0757 |
| | F | 768 | 256 | 91.4% | 91.1% | 1.5 | 0.0769 | 0.0770 |
| | P | 564 | 188 | 92.0% | 91.1% | 1.7 | 0.0724 | 0.0726 |
| Favourite ceiling (SF 17–28) | E | 14,144 | 3,536 | 94.8% | 94.2% | 0.3 | 0.0481 | 0.0481 |
| | L | 2,444 | 611 | 94.2% | 94.2% | 0.8 | 0.0533 | 0.0533 |
| | F | 1,024 | 256 | 95.2% | 94.2% | 1.0 | 0.0445 | 0.0447 |
| | P | 752 | 188 | 95.9% | 94.2% | 1.2 | 0.0395 | 0.0394 |
| Favourite loses by ≤ k (SD 14–24) | E | 14,144 | 3,536 | 95.8% | 95.9% | 0.3 | 0.0397 | 0.0397 |
| | L | 2,444 | 611 | 97.0% | 96.2% | 0.6 | 0.0283 | 0.0285 |
| | F | 1,024 | 256 | 96.9% | 96.5% | 0.9 | 0.0303 | 0.0305 |
| | P | 752 | 188 | 95.3% | 96.1% | 1.3 | 0.0426 | 0.0425 |

No family moves by more than 1.7 points in any late period, and no gap reaches two standard errors. The period-specific table (same class and period from earlier seasons, shrunk toward the pooled rate) ties or loses on Brier in 14 of 16 rows, and its two wins are 0.0001 each.

The safest rungs held everywhere:

| Rung | E | L | F | P |
|---|---:|---:|---:|---:|
| TC 28 (total ≤ close + 28) | 97.6% | 96.9% | 96.5% | 95.7% |
| TC 24 | 95.7% | 94.1% | 95.3% | 94.1% |
| TF 21 (total > close − 21) | 95.8% | 95.9% | 96.5% | 95.7% |
| SF 28 | 98.2% | 98.2% | 98.8% | 98.4% |
| SF 24 | 96.4% | 95.9% | 96.9% | 96.8% |
| SD 21, spread 3.5–7 | 97.8% | 98.3% | 98.1% | 100% (69) |

### 3.2 Cells checked inside the late periods

| Cell | Family | Games | Hit | Expected | Gap | SE |
|---|---|---:|---:|---:|---:|---:|
| Indoor, L + F + P | TC | 300 | 90.6% | 93.3% | −2.7 | 1.5 |
| Indoor, E | TC | 968 | 93.3% | 93.3% | 0.0 | 0.7 |
| Outdoor wind 15+, E | TC | 265 | 96.2% | 93.2% | +3.0 | 1.0 |
| Outdoor wind 15+, L + F + P | TC | 94 | 95.5% | 93.2% | +2.2 | 1.8 |
| Outdoor wind 15+, E | TF | 265 | 89.2% | 91.1% | −1.9 | 1.7 |
| 32°F or colder, L + F + P | TC | 157 | 94.4% | 93.3% | +1.2 | 1.5 |
| Final week, a team with 11+ wins | TC / TF / SF / SD | 99 | 92.2 / 92.6 / 94.7 / 96.2 | | −1.1 / +1.5 / +0.5 / −0.9 | 1.5–2.5 |
| Final week, either starting QB changed | TC / TF / SF / SD | 86 | 93.3 / 91.5 / 93.9 / 96.5 | | 0.0 / +0.4 / −0.3 / 0.0 | 1.6–2.5 |
| Playoffs, spread ≤ 3 | SD 14 | 67 | 85.1% | 89.5% | −4.4 | 4.4 |
| Playoffs, spread ≤ 3 | SD 17 | 67 | 86.6% | 92.6% | −6.0 | 4.2 |

Reading:

- **Rest and quarterback changes do not move game legs.** The closing line absorbs them. This agrees with CLA-059's finding that eliminated and locked teams perform to the market.
- **Wind makes total ceilings safer by 2–3 points** and total floors slightly weaker, even though the closing total already reflects the forecast. This is the same direction CLA-086 saw.
- **Indoor late-season total ceilings ran 2.7 points low.** It is under two standard errors and one of many cells. Shadow only.
- **Playoff games with a spread of 3 or less** saw the slight favourite lose by more than 14 in 15% of games against 10.5% expected. Sixty-seven games; watch, do not act.

---

## 4. NFL player floors `[C]`

Markets: QB passing yards, RB rushing yards, WR/TE receiving yards and receptions. Test seasons 2021–2026. Hit rates are slight upper bounds, because a player who dressed and logged no stat has no row (CLA-118 `[Q]`).

### 4.1 By period and ratio

| Market, ratio | E | L | F | P |
|---|---|---|---|---|
| Pass yards, ≤ 0.50 | 95.4% vs 95.6 (867) | 93.9% vs 95.7 (165), SE 2.0 | 93.0% vs 95.7 (43), SE 5.0 | 98.5% vs 95.7 (65), SE 1.6 |
| Pass yards, > 0.50 | 73.1% vs 73.1 (9,950) | **68.8% vs 72.8** (1,976), SE 1.9 | **63.6% vs 72.8** (536), SE 3.8 | 79.0% vs 73.6 (600), SE 3.3 |
| Receptions, ≤ 0.35 | 95.4% vs 94.5 (1,071) | 95.9% vs 94.5 (217), SE 1.5 | 95.1% vs 94.3 (61), SE 3.6 | 98.2% vs 94.4 (56), SE 1.9 |
| Receptions, ≤ 0.50 | 89.8% vs 89.0 (5,359) | 90.7% vs 89.0 (1,081), SE 1.0 | 88.7% vs 88.9 (291), SE 2.4 | 91.5% vs 88.6 (331), SE 1.8 |
| Receptions, > 0.50 | 64.2% vs 64.4 (21,203) | 64.8% vs 64.4 (4,312) | 63.4% vs 64.5 (1,203) | 65.3% vs 64.7 (1,212) |
| Receiving yards, ≤ 0.35 | 88.9% vs 88.7 (13,758) | 89.9% vs 88.7 (2,875), SE 0.8 | 87.6% vs 88.6 (768), SE 1.8 | 89.2% vs 88.6 (852), SE 1.6 |
| Receiving yards, ≤ 0.50 | 83.2% vs 83.2 (25,277) | 84.1% vs 83.2 (5,246) | 81.8% vs 83.1 (1,433), SE 1.7 | 83.8% vs 83.3 (1,522) |
| Rush yards, ≤ 0.35 | 91.6% vs 92.0 (1,543) | 91.9% vs 92.0 (335), SE 1.6 | 89.7% vs 92.3 (78), SE 4.1 | 91.7% vs 92.1 (121), SE 3.0 |
| Rush yards, ≤ 0.50 | 86.5% vs 85.7 (3,804) | 87.7% vs 85.7 (814), SE 1.4 | 84.0% vs 85.3 (206), SE 3.0 | 84.7% vs 85.9 (281), SE 2.8 |
| Rush yards, > 0.50 | 59.3% vs 58.1 (8,860) | 62.0% vs 58.3 (1,878), SE 1.7 | 57.4% vs 58.0 (517), SE 3.3 | **51.6% vs 58.2** (546), SE 3.1 |

Format: hit rate vs expected (rows). Game counts per cell run from 37 to 1,248 and are in the README program output.

Three things stand out. Quarterback passing floors above half the median weaken in weeks 15+ and more in the final week. Playoff quarterbacks do better than expected. Playoff running backs fall short above half the median. Receivers barely move in any period, which matches CLA-059.

A period-only table helps the Brier score only for passing (final week 0.2236 to 0.2212; weeks 15+ 0.1985 to 0.1978). For receivers the change is within 0.001 in either direction. The period alone is too blunt, so the next section splits by team state.

### 4.2 By team wins before kickoff

| Period | Market, ratio | Wins | Rows | Games | Hit | Expected | Gap | SE |
|---|---|---|---:|---:|---:|---:|---:|---:|
| F | Pass, > 0.50 | 11+ | 155 | 29 | 58.7% | 73.7% | −15.0 | 7.6 |
| F | Pass, > 0.50 | 7–10 | 243 | 43 | 69.5% | 73.0% | −3.5 | 4.8 |
| F | Pass, > 0.50 | ≤ 6 | 138 | 38 | 58.7% | 71.4% | −12.7 | 7.4 |
| L | Pass, > 0.50 | 11+ | 281 | 49 | 80.4% | 73.5% | +6.9 | 4.3 |
| L | Pass, > 0.50 | 7–10 | 990 | 167 | 70.9% | 73.2% | −2.3 | 2.4 |
| L | Pass, > 0.50 | ≤ 6 | 705 | 140 | **61.1%** | 71.8% | **−10.7** | 2.9 |
| L | Pass, ≤ 0.50 | ≤ 6 | 30 | 28 | 86.7% | 95.6% | −9.0 | 6.0 |
| F | Rush, > 0.50 | 11+ | 158 | 35 | **44.3%** | 58.3% | **−14.0** | 6.7 |
| F | Rush, ≤ 0.50 | 11+ | 64 | 28 | 73.4% | 85.7% | −12.3 | 7.8 |
| F | Rush, > 0.50 | 7–10 / ≤ 6 | 239 / 120 | 51 / 36 | 63.2% / 63.3% | 58.4 / 57.1 | +4.8 / +6.3 | 4.9 / 6.6 |
| L | Rush, ≤ 0.50 | 11+ | 127 | 48 | 94.5% | 86.1% | +8.3 | 2.3 |
| L | Rush, > 0.50 | ≤ 6 | 664 | 151 | 64.2% | 58.0% | +6.2 | 2.7 |
| F | Receptions, > 0.50 / ≤ 0.50 | 11+ | 324 / 80 | 37 / 30 | 61.1% / 86.3% | 64.8 / 89.1 | −3.7 / −2.9 | 3.4 / 4.3 |
| F | Receiving yards, > 0.50 / ≤ 0.50 | 11+ | 540 / 397 | 37 / 36 | 54.1% / 82.1% | 57.5 / 83.4 | −3.4 / −1.3 | 3.2 / 3.4 |
| L | Receptions, > 0.50 / ≤ 0.50 | 11+ | 549 / 149 | 52 / 52 | 69.9% / 93.3% | 64.4 / 89.0 | +5.6 / +4.3 | 2.5 / 2.9 |
| L | Receiving yards, ≤ 0.50 | 11+ | 723 | 52 | 87.4% | 83.6% | +3.8 | 1.6 |
| P | Pass, > 0.50 | 11+ | 432 | 63 | 80.1% | 73.6% | +6.5 | 3.9 |
| P | Rush, > 0.50 | 11+ | 402 | 63 | 50.5% | 58.3% | −7.8 | 3.4 |

Reading:

- **Top teams split by week.** In weeks 15–17 their players beat expectation in every market. In the final week their quarterbacks and running backs fall 12–15 points short. Their receivers who play fall only 1–4 points short.
- **Low-win quarterbacks are weak from week 15 on**, at every ratio.
- **Low-win running backs do better late** (+6.2). That makes their NO ceilings weaker (section 5).

**Is the low-win gap just bad teams?** No. Using win percentage with 8+ games played, quarterbacks on teams at 0.375 or lower hit 71.5% against 72.4% in weeks 9–14 (1,032 rows, gap −0.9, SE 2.2). In weeks 15+ the same group hit 58.9% against 71.4% (409 rows, 91 games, gap −12.5, SE 4.5). High-win teams (0.6875+) were +1.0 in weeks 9–14 and −15.0 in the final week.

### 4.3 Stability by season and a walk-forward haircut test

The haircut for season S is the sum of (hits − expected) over earlier seasons divided by (earlier rows + 50). It uses nothing from season S.

| Flag | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Rows | Brier, no haircut | Brier, with haircut |
|---|---|---|---|---|---|---|---:|---:|---:|
| Final week, pass > 0.50 | 75.4 vs 73.0 | 59.0 vs 73.1 | 64.8 vs 73.5 | 60.7 vs 73.4 | 56.6 vs 71.1 | not yet played | 536 | 0.2236 | **0.2182** |
| Weeks 15+ and final, pass, ≤ 6 wins | 64.0 vs 71.7 | 65.2 vs 72.5 | 53.7 vs 72.9 | 61.7 vs 73.5 | 64.6 vs 72.2 | 58.9 vs 73.1 (56) | 876 | 0.2337 | **0.2241** |
| Final week, rush, 11+ wins | 60.6 vs 65.0 | 46.5 vs 66.6 | 51.5 vs 64.9 | 52.3 vs 66.7 | 53.6 vs 66.8 | not yet played | 222 | 0.2462 | **0.2340** |
| Playoffs, pass > 0.50 | 80.3 vs 74.3 | 73.0 vs 73.1 | 84.7 vs 74.2 | 80.0 vs 73.3 | 76.1 vs 73.0 | | 600 | 0.1553 | 0.1537 |
| Weeks 15–17, rush > 0.50 | 59.3 vs 58.0 | 66.2 vs 58.0 | 55.4 vs 58.3 | 62.1 vs 58.2 | 64.2 vs 58.7 | 68.5 vs 59.0 | 1,878 | 0.2290 | 0.2285 |
| Playoffs, rush > 0.50 | 37.2 vs 58.3 | 55.4 vs 57.9 | 55.5 vs 57.9 | 61.8 vs 58.3 | 50.0 vs 58.6 | | 546 | 0.2444 | 0.2488 (worse) |

Cells are hit rate vs expected, in percent. The first three flags are negative in four of five, six of six and five of five seasons, and the haircut lowers the Brier score each time. The playoff rushing-floor shortfall came mostly from 2021 and a haircut made the Brier score worse, so it is not a flag.

### 4.4 Starting-quarterback change `[C]`

"Changed" means the team's starter differs from its previous game. It is known when the starter is announced.

| Cell | Rows | Games | Hit | Expected | Gap | SE |
|---|---:|---:|---:|---:|---:|---:|
| E, receiving yards ≤ 0.50, changed | 2,078 | 210 | 78.6% | 82.9% | −4.3 | 1.5 |
| E, receiving yards > 0.50, changed | 2,905 | 210 | 53.6% | 57.3% | −3.7 | 1.5 |
| E, receptions > 0.50, changed | 1,786 | 210 | 60.7% | 64.2% | −3.5 | 1.7 |
| L / F / P, receiving yards ≤ 0.50, changed | 617 / 298 / 218 | 62 / 36 / 20 | 81.8 / 84.6 / 82.1 | 82.9 / 82.7 / 83.3 | −1.0 / +1.9 / −1.2 | 2.2 / 2.4 / 3.4 |
| L, pass > 0.50, changed | 109 | 26 | 59.6% | 72.0% | −12.3 | 8.1 |
| F, pass > 0.50, changed | 82 | 22 | 57.3% | 71.3% | −14.0 | 11.5 |
| F, rush > 0.50 / ≤ 0.50, changed | 117 / 42 | 30 / 22 | 47.9% / 73.8% | 57.8 / 85.4 | −10.0 / −11.6 | 6.0 / 9.1 |

A quarterback change costs receivers about 4 points in weeks 1–14 and nothing extra late. The late-season passing and rushing cells are large but rest on 22–30 games each. They overlap with the final-week flags above and add no separate rule.

### 4.5 Wind and cold `[C]`

Observed kickoff values, outdoor and open-roof games. Wind is missing for most 2022, 2023 and 2026 outdoor games; those rows sit in a separate "missing" bucket and show no gap.

| Cell | Rows | Games | Hit | Expected | Gap | SE |
|---|---:|---:|---:|---:|---:|---:|
| Pass > 0.50, wind 15+, E | 505 | 59 | 61.0% | 73.1% | −12.1 | 4.3 |
| Pass > 0.50, wind 15+, L + F + P | 257 | 31 | 56.4% | 73.1% | −16.7 | 6.8 |
| Pass > 0.50, wind 10–14, L + F + P | 469 | 63 | 65.7% | 73.0% | −7.4 | 4.1 |
| Pass ≤ 0.50, wind 15+, all periods | 61 | 45 | 96.7% (59 of 61) | 95.7% | +1.0 | |
| Receiving yards ≤ 0.50, wind 15+, L + F + P | 652 | 34 | 77.8% | 83.1% | −5.3 | 2.5 |
| Receiving yards ≤ 0.50, wind 15+, E | 1,290 | 61 | 81.9% | 82.9% | −1.1 | 1.7 |
| Receiving yards > 0.50, wind 15+, E / late | 1,707 / 876 | 61 / 34 | 52.3% / 51.5% | 57.5 / 57.3 | −5.2 / −5.9 | 2.0 / 2.6 |
| Receptions ≤ 0.50, wind 15+, L + F + P | 135 | 34 | 85.2% | 89.2% | −4.0 | 3.3 |
| Rush ≤ 0.50, wind 15+, E / late | 191 / 120 | 58 / 33 | 86.9% / 85.0% | 85.8 / 85.5 | +1.2 / −0.5 | 2.7 / 4.1 |
| Pass > 0.50, 32°F or colder, all periods | 625 | 77 | 68.2% | 73.3% | −5.1 | 3.3 |
| Pass ≤ 0.50, 32°F or colder, all periods | 45 | 39 | 91.1% | 95.6% | −4.5 | 4.3 |
| Receiver and rushing markets, 32°F or colder | | 74–77 | | | −2.0 to +2.8 | 1.7–2.8 |
| Indoor, all markets | | 298–512 | | | +0.3 to +3.8 | 0.5–1.2 |

Wind of 15 mph or more is the only weather input that moves floors, and it moves passing floors above half the median by 12–17 points. Pooled across periods the gap is −13.7 with an SE of 3.7 `[D]`. Passing floors at half the median or less were unaffected in 61 rows. Rushing floors do not move. Cold alone is weak.

### 4.6 Who does not play `[C]`

A regular has a stat row in each of his team's previous three games with 15 or more attempts, carries and targets across them. "Sat" means no stat row in the target game. "Reduced" means he played with under half his three-game average volume. The reason is unknown (rest, injury, benching).

| Period, team wins | QB sat | QB reduced | RB sat | WR sat | TE sat | All positions sat |
|---|---:|---:|---:|---:|---:|---:|
| Weeks 4–14, all teams | 8.0% (155 of 1,939) | 2.9% | 8.6% | 6.6% | 5.6% | 7.5% (763 of 10,227) |
| Weeks 15–17, 11+ wins | 3.2% (2 of 63) | 1.6% | 8.6% | 5.5% | 2.3% | 5.6% (19 of 339) |
| Weeks 15–17, ≤ 6 wins | **15.6% (30 of 192)** | 4.7% | 9.9% | 7.2% | 8.9% | 9.8% (106 of 1,078) |
| Final week, 11+ wins | **22.7% (10 of 44)** | 9.1% | 20.8% | 19.2% | 23.1% | **20.9% (46 of 220)** |
| Final week, 7–10 wins | 17.7% (11 of 62) | 6.5% | 19.0% | 15.6% | 20.6% | 17.7% (62 of 350) |
| Final week, ≤ 6 wins | 12.5% (6 of 48) | 8.3% | 16.8% | 7.6% | 11.5% | 12.3% (32 of 261) |
| Playoffs, 11+ wins | 4.5% (4 of 89) | 1.1% | 7.2% | 3.2% | 1.8% | 4.7% (22 of 465) |

The final week roughly doubles to triples the sit rate for every team group, and it is highest for top teams. Low-win quarterbacks are replaced at twice the normal rate from week 15. Playoff teams sit fewer regulars than in an ordinary week.

**What this means for a ticket.** A leg on a player who is inactive is cancelled. A starter who plays one series and sits keeps a live leg that then misses. Whether the protection clause pays in that case is not established in the repo records I read `[U]`, so the filters treat it as not covered.

### 4.7 Floors rated 90% or better, with and without the two vetoes `[C]`

Rows whose expected rate is 0.90 or more: pass yards ≤ 0.50, receptions ≤ 0.35, rush yards ≤ 0.35. "Vetoed" = quarterback or running back on an 11+-win team in the final week, or quarterback on a ≤ 6-win team in weeks 15+.

| Period | Group | Rows | Hits | Hit | Expected | SE | Brier |
|---|---|---:|---:|---:|---:|---:|---:|
| L | kept | 687 | 645 | 93.9% | 93.5% | 0.9 | 0.0575 |
| L | vetoed (low-win QB) | 30 | 26 | 86.7% | 95.6% | 6.0 | 0.1244 |
| F | kept | 134 | 126 | 94.0% | 93.8% | 3.3 | 0.0576 |
| F | vetoed | 48 | 42 | 87.5% | 93.5% | 5.9 | 0.1102 |
| P | kept (no veto applies) | 242 | 230 | 95.0% | 93.6% | 1.6 | 0.0476 |

By market inside those rows:

| Cell | Result |
|---|---|
| Final week, rush ≤ 0.35, 11+ wins | 21 of 27 (77.8%) |
| Final week, rush ≤ 0.35, other teams | 49 of 51 (96.1%) |
| Final week, pass ≤ 0.50, 11+ or ≤ 6 wins | 21 of 21 |
| Final week, pass ≤ 0.50, 7–10 wins | 19 of 22 (86.4%) |
| Weeks 15–17, pass ≤ 0.50, 7+ wins | 129 of 135 (95.6%) |
| Playoffs: pass ≤ 0.50 / receptions ≤ 0.35 / rush ≤ 0.35 | 64 of 65 / 55 of 56 / 111 of 121 |

Kept floors stay at 94–95% through the whole late season. The final-week quarterback row does not sort cleanly: at half the median or less, the misses were on mid-table teams. I therefore do not veto those legs by wins; I cap every final-week quarterback floor at 0.93 (40 of 43 overall) and require a confirmed starter.

### 4.8 The four veto flags together, walk-forward `[C]`

All late-season floor rows (L, F, P), 2021–2026. A row is flagged if any of LS1, LS2, LS3 or LS5a fires (section 8.2 defines them; LS5a uses observed wind here). The adjusted probability is the expected rate plus each fired flag's haircut, where a haircut for season S is learned only from seasons before S (weight 50, floor −20 points). 2021 has no earlier season, so its haircut is zero.

| Group | Rows | Hit | Expected | Adjusted | Brier, expected | Brier, adjusted |
|---|---:|---:|---:|---:|---:|---:|
| Not flagged | 33,623 | 69.3% | 68.9% | 68.9% | 0.1909 | 0.1909 |
| Flagged | 1,663 | **61.5%** | 72.0% | 64.9% | 0.2288 | **0.2192** |
| Flagged, 2021 (no prior) | 302 | 64.9% | 71.8% | 71.8% | 0.2255 | 0.2255 |
| Flagged, 2022 | 286 | 60.8% | 71.8% | 68.1% | 0.2299 | 0.2259 |
| Flagged, 2023 | 306 | 59.5% | 72.6% | 65.2% | 0.2346 | 0.2164 |
| Flagged, 2024 | 344 | 59.3% | 72.8% | 62.0% | 0.2351 | 0.2172 |
| Flagged, 2025 | 369 | 63.1% | 71.0% | 59.7% | 0.2201 | 0.2148 |
| Flagged, 2026 (weeks 15–16 so far) | 56 | 58.9% | 73.1% | 63.0% | 0.2269 | 0.2086 |

Calibration of flagged rows from 2022 on, by expected-rate band:

| Expected-rate band | Rows | Hit | Expected | Adjusted |
|---|---:|---:|---:|---:|
| 0.40–0.50 | 52 | 34.6% | 48.3% | 40.3% |
| 0.50–0.60 | 534 | 46.1% | 59.3% | 50.6% |
| 0.60–0.70 | 17 | 47.1% | 60.2% | 49.9% |
| 0.70–0.80 | 395 | 67.6% | 77.2% | 68.5% |
| 0.80–0.90 | 309 | 78.0% | 88.4% | 79.9% |
| 0.90+ | 54 | 85.2% | 93.8% | 85.1% |

The unflagged late-season rows are calibrated as they stand. The flagged rows miss by 10.5 points, in every season and in every band, and the walk-forward haircut lowers the Brier score in all five seasons that have a prior. After the haircut, flagged rows are within about 2 points of their hit rate in the bands that matter (0.70 and above). A flagged leg that a trailing model rates 0.94 is an 85% leg.

---

## 5. NFL player ceilings (NO legs) `[C]`

One row per player-game-market, test seasons 2022–2026. A row hits when the player finishes below `c` × his prior median.

| Market | c | E | L | F | P |
|---|---:|---|---|---|---|
| Pass yards | 1.5 | 92.2% vs 92.2 (1,959) | 92.7% (382) | 92.5% (106) | 90.6% (106) |
| Pass yards | 2 | 99.1% vs 99.2 | 99.2% | 99.1% | 100% |
| Receptions | 2 | 88.2% vs 88.7 (9,407) | 88.3% (1,890) | 88.7% (514) | 90.5% (496) |
| Receptions | 2.5 | 95.8% vs 96.3 | 96.8% | 97.1% | 96.8% |
| Receiving yards | 2 | 83.0% vs 83.4 (11,241) | 84.0% (2,323) | 83.2% (654) | 85.1% (604) |
| Receiving yards | 2.5 | 89.8% vs 89.9 | 90.1% | 89.9% | 91.1% |
| Rush yards | 1.5 | 77.0% vs 77.8 (3,009) | 77.2% (601) | 75.3% (170) | **89.0% vs 77.8** (163), SE 2.4 |
| Rush yards | 2 | 88.8% vs 88.6 | 88.5% | 87.1%, SE 2.3 | **96.3% vs 88.5**, SE 1.4 |
| Rush yards | 2.5 | 94.1% vs 93.5 | 93.3% | 91.8%, SE 1.9 | **98.8% vs 93.4**, SE 0.8 |

Ceilings are calibrated in every period except one: playoff rushing. By postseason, the 2× rushing ceiling hit 39 of 39 (2021), 38 of 41, 37 of 37, 38 of 40 and 44 of 45 (2025), against 87–92% in the same seasons' weeks 1–14.

Sub-groups:

| Cell | c | Rows | Games | Hit | Expected | Gap | SE |
|---|---:|---:|---:|---:|---:|---:|---:|
| Weeks 15+ and final, ≤ 6 wins, rush | 2 | 279 | 157 | 84.9% | 88.5% | −3.6 | 2.1 |
| Weeks 15+ and final, ≤ 6 wins, rush | 2.5 | 279 | 157 | 90.3% | 93.5% | −3.1 | 1.7 |
| Final week, 11+ wins, receptions | 2 | 140 | 30 | 94.3% | 88.7% | +5.6 | 1.8 |
| Final week, 11+ wins, receiving yards | 2 | 177 | 30 | 87.0% | 83.4% | +3.6 | 2.8 |
| Final week, 11+ wins, rush | 2.5 | 53 | 28 | 90.6% | 93.5% | −2.9 | 3.9 |

Running-back ceilings on low-win teams late are 3–4 points weaker, the mirror of their stronger floors. Receiver ceilings on top teams in the final week look safer, but by season the 2× reception ceiling went 85%, 100%, 96%, 87%, 94%, so it is not stable enough to use.

**Rung choice.** The smallest multiple that gives a 90% NO leg differs by market: 1.5× for passing yards (92%), 2.5× for receptions (96%), 2.5× for receiving yards (90%, only just) and 2.5× for rushing yards (94% in weeks 1–14, 92–93% late), or 2× for rushing in the playoffs (96%). Kalshi's rushing rungs are 100, 110, 120 and 130 (CLA-108 `[Q]`), so a 90%+ NO leg at 100+ needs a back whose median is 40 or less in the regular season, or 50 or less in the playoffs. If that rung is at its exposure cap, the builder takes the same multiple on a different player.

---

## 6. NCAAF: bowls and the playoff `[C]`

2026 season, ESPN's DraftKings close. `r` = favourite margin minus the closing spread. Groups: regular season (278 games), conference title games (10), non-playoff bowls including Army–Navy (19), playoff first round (4). Kalshi has no NCAAF player props, so these are all game legs.

| Leg, cushion | Regular season | Title games | Non-playoff bowls | Playoff |
|---|---:|---:|---:|---:|
| Underdog side, 10 points (`r` ≤ 10) | 73.4% | 9 of 10 | 13 of 19 | 4 of 4 |
| Underdog side, 14 | 83.1% | 9 of 10 | **13 of 19** | 4 of 4 |
| Underdog side, 17 | 88.8% | 9 of 10 | 15 of 19 | 4 of 4 |
| Underdog side, 21 | 91.4% | 10 of 10 | 15 of 19 | 4 of 4 |
| Favourite side, 14 (`r` ≥ −14) | 82.0% | 9 of 10 | 16 of 19 | 4 of 4 |
| Favourite side, 17 | 84.9% | 10 of 10 | 18 of 19 | 4 of 4 |
| Favourite side, 21 | 89.9% | 10 of 10 | 18 of 19 | 4 of 4 |
| Total ceiling, close + 17 | 85.6% | 8 of 10 | 15 of 19 | 4 of 4 |
| Total ceiling, close + 21 | 89.6% | 10 of 10 | 16 of 19 | 4 of 4 |
| Total ceiling, close + 24 | 94.2% | 10 of 10 | 19 of 19 | 4 of 4 |
| Total floor, close − 17 | 87.4% | 10 of 10 | 18 of 19 | 4 of 4 |
| Total floor, close − 21 | 93.5% | 10 of 10 | 18 of 19 | 4 of 4 |
| Total floor, close − 24 | 95.7% | 10 of 10 | 19 of 19 | 4 of 4 |
| Mean `r` / SD | 0.0 / 16.0 | −1.8 / 10.1 | +4.1 / 16.0 | +1.0 / 7.6 |

Reading:

- **Bowl favourites covered by more than usual** (mean +4.1 points, SE 3.7 `[D]`). That hurt underdog-side legs: 13 of 19 at 14 points of cushion. Against the 83.1% regular-season rate the one-sided binomial probability of 13 or fewer is 0.087 `[C]`. It is one season and not significant. CLA-045 saw the same direction on 20 games `[Q]`.
- **Bowl totals ran 3.4 points over the close on average.** Total ceilings at 17 and 21 points went 15 and 16 of 19, about one game under the regular-season rate. Total floors went 18 of 19.
- **Outcome spread was the same as the regular season** (SD 16.0 both), as CLA-062 found.
- **Playoff games behaved like regular-season games**, on four games.
- **A 90% leg needs about 21 points of spread cushion, or 21 (floor) to 24 (ceiling) points of total cushion.** Fourteen points is an 82–83% leg. This agrees with CLA-062's 14 / 17 / 21 table.
- ESPN's close is 3 points past the last pre-game line in two bowls where a quarterback sat (CLA-062 `[Q]`). Tail counts at 14+ points move by at most one game.

Opt-out, portal and interim-coach effects were not re-measured here. CLA-062 found attrition is real (2.25 starters per team) but priced by the close, with no measurable motivation effect.

---

## 7. Real placed NFL legs `[C]`

Unique placed Kalshi contracts from `panel_plc.jsonl`. Weeks 15–16 = Dec 17–25, 2026. SE is clustered by date.

| Window | Leg class | Legs | Dates | Hit | Mean ask | Gap | SE | Brier of ask |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Weeks 8–14 | Prop NO | 260 | 7 | 83.5% | 83.6% | −0.2 | 2.2 | 0.1115 |
| Weeks 15–16 | Prop NO | 104 | 4 | 85.6% | 86.2% | −0.6 | 1.1 | 0.1166 |
| Weeks 8–14 | Prop YES, standard | 131 | 10 | 75.6% | 78.1% | −2.5 | 6.0 | 0.1716 |
| Weeks 15–16 | Prop YES, standard | 26 | 2 | 84.6% | 80.6% | +4.0 | 2.9 | 0.1294 |
| Weeks 15–16 | Prop YES, protected | 45 | 3 | **64.4%** | 84.9% | −20.5 | 9.1 | 0.2478 |
| Weeks 15–16 | Touchdown NO | 28 | 3 | 85.7% | 85.6% | +0.2 | 1.8 | 0.1185 |
| Weeks 15–16 | Game legs NO / YES | 18 / 12 | 4 / 4 | 88.9% / 75.0% | 83.4 / 82.5 | +5.4 / −7.5 | 8.6 / 22.3 | 0.1116 / 0.1864 |

Inside weeks 15–16: rushing NO 10 of 14 (ask 86.9%), receptions NO 32 of 36, receiving-yards NO 45 of 51, passing YES 9 of 13 (ask 86.7%), receiving-yards YES 19 of 30 (ask 80.1%).

The protected YES shortfall is one game. The New England–Kansas City game on Dec 21 carried 20 of the 45 legs and hit 9. The other four games hit 20 of 25 (80%). Neither team is in a flagged bucket (8–6 and 9–5 in the current table). So this sample says nothing about the flags. It does show that twenty YES floors in one game fail together, which is an exposure point, not a calibration one. Asks on wide protected books also overstate hit rates (CLA-125 `[Q]`).

No NCAAF bowl leg is in the placed panel (its NCAAF rows end Nov 28).

---

## 8. Filters for this period

### 8.1 Which leg types stay safe

| Leg type | Late-season evidence | Use |
|---|---|---|
| QB pass floor ≤ 0.50 × median, weeks 15–17, team with 7+ wins | 129 of 135 | Anchor |
| QB pass floor ≤ 0.50 × median, playoffs | 64 of 65 | Anchor |
| Reception floor ≤ 0.35 × median, any late period | 95.9% / 95.1% / 98.2% | Anchor |
| Rush floor ≤ 0.35 × median, weeks 15–17 and playoffs | 91.9% / 91.7% | Usable, not an anchor (CLA-108: no 90% rushing floor at 40+) |
| RB rush NO ceiling ≥ 2 × median, playoffs | 96.3%; 196 of 202 over five postseasons | Anchor in playoffs |
| QB pass NO ceiling ≥ 2 × median | 99%+ every period | Anchor |
| Reception NO ceiling ≥ 2.5 × median | 95.8–97.1% every period | Anchor |
| NFL total ceiling close + 28, favourite ceiling + 24 / + 28, total floor − 21 | 95.7–98.8% in L, F, P | Anchor, CLA-086 rules unchanged |
| NCAAF playoff game legs | 4 games, all tail legs hit | Regular-season rules |
| NCAAF total close ± 24 | 94–96% regular season; 19 of 19 bowls | Usable with the bowl gates |

### 8.2 Which become volatile, and the filter

| ID | Condition (all known before kickoff) | Measured | Action |
|---|---|---|---|
| LS1 | Final week, QB pass-yard YES, ratio > 0.50 | 63.6% vs 72.8% | **Veto** |
| LS1b | Final week, QB pass-yard YES, ratio ≤ 0.50 | 40 of 43 | Cap probability at 0.93; veto if the starter is not confirmed |
| LS2 | Week 15 or later (regular season), QB pass-yard YES, team wins ≤ 6 | 62.1% vs 73% (735 rows in L); 26 of 30 at ratio ≤ 0.50 | **Veto** |
| LS3 | Final week, RB rush-yard YES, team wins ≥ 11 | 52.7% vs 66.2%; 21 of 27 at ratio ≤ 0.35 | **Veto** |
| LS5a | Outdoor forecast wind ≥ 15 mph, QB pass-yard YES, ratio > 0.50 | 56.4–61.0% vs 73.1% | **Veto** |
| LS5b | Outdoor forecast wind ≥ 15 mph, receiving-yard YES | 77.8% vs 83.1% late; −1.1 early | Shadow, −5 points |
| LS4 | Final week, team wins ≥ 11, starting QB changed, pass or rush YES | 22–30 games per cell | Shadow, −13 points |
| LS8 | Indoor game, week 15 or later, NFL total ceiling | 90.6% vs 93.3% | Shadow, −3 points |
| LS9 | Week 15 or later (regular season), team wins ≤ 6, RB rush NO ceiling | 84.9% vs 88.5% at 2× | Shadow, −3 points |
| LS10 | Playoff game, spread ≤ 3, "favourite loses by ≤ k" | 85.1% vs 89.5% at 14 | Shadow, log only |
| BWL1 | Non-playoff bowl, underdog-side cushion leg | 13 of 19 at 14 points (83.1% regular season); 15 of 19 at 17 (88.8%) | Shadow, −6 points (kept small: 19 games) |
| BWL2 | Non-playoff bowl, any game leg | CLA-062 | Enforce CLA-062's gates: both quarterbacks resolved, placed inside 24 hours of kickoff, priced from the mid, cushion ≥ 14 / 17 / 21 points for 80 / 85 / 90% |
| REST | Final week, any YES prop on a team with ≥ 11 wins | 20.9% of regulars sat | Require the player on the active list and the starter confirmed; otherwise skip |

Rules that hold for every row:

- A veto removes the leg. The builder replaces it with the next eligible leg; it never relaxes a threshold to fill a slot.
- Every YES player prop is a `*PROT` contract, and Protected Picks stays on for the parlay.
- A Dabble slip is built only if 16 legs survive. Fewer than 16 means no slip.
- NO ceilings: minimum multiple of the median is 1.5 for passing yards, 2.5 for receptions, receiving yards and rushing yards, and 2.0 for rushing yards in the playoffs (section 5). At an exposure cap, change player, not rung.
- No more than one game's worth of correlated YES floors: section 7 shows 20 legs from one game missing together. The existing per-game exposure cap applies; this brief does not set a new dollar figure.
- NFL game legs get no late-season haircut.

### 8.3 Applying this to the current slate

NFL is in period L (week 16 is in progress; the game table runs through Dec 25). Team records from the game table, which counts only games with a closing line `[C]`:

- **11+ wins (REST and LS3 apply in the final week):** SF 13–1, BUF 13–2, CHI 12–3, DET 11–3, DEN 11–4. SEA, JAX and MIN are at 10 and may join.
- **6 or fewer wins (LS2 and LS9 apply now):** HOU 6–9, WAS 6–7, DAL 5–9, LV 5–9, NYJ 5–9, TB 5–9, ARI 4–10, ATL 4–10, IND 4–10, NO 4–10, BAL 4–9, PHI 4–11, TEN 3–11, LAC 2–12, MIA 1–13.

Re-derive both lists from the standings feed before use; four teams show 13 games, so the table is missing a game or a tie. In 2026 so far the LS2 group has hit 58.9% against 73.1% (56 rows).

NCAAF: remaining non-playoff bowls fall under BWL1 and BWL2. Playoff quarter-finals and later use regular-season rules plus the quarterback gate.

---

## 9. Feature definitions

| Feature | Definition | Source at bet time | Leak check |
|---|---|---|---|
| `period` | E, L, F, P from season, week, game type | Schedule | Fixed in advance |
| `team_wins_asof` | Regular-season wins before kickoff | Standings feed | Uses completed games only |
| `wins_bucket` | hi ≥ 11, lo ≤ 6, else mid; null in E | Derived | |
| `median_prior8` | Median of the player's previous 8 games in the market (current or previous season, minimum 4) | Player-week file | Strictly earlier games |
| `floor_ratio` | rung / `median_prior8` | Derived | |
| `ceil_ratio` | NO rung / `median_prior8` | Derived | |
| `qb_change` | Announced starter differs from the previous game's starter | Depth chart / inactives | In the backtest this is the actual starter; live it must come from the announcement |
| `qb_starter_confirmed` | Starter named by the team or on the active list | Inactives (90 minutes before kickoff) | |
| `indoor` | Roof is dome or closed | Schedule / venue | |
| `wind_mph` | Forecast sustained wind at kickoff, outdoor only | Forecast feed | **The backtest used observed wind.** A forecast is noisier, so the live effect will be smaller |
| `is_playoff`, `is_postseason` (NCAAF) | Event type | Schedule | |
| `qb_status_resolved` (NCAAF) | Both teams' top quarterback confirmed playing or out | Timestamped availability log (does not exist yet, CLA-029) | |
| `cushion_points` | Distance from the leg line to the current market spread or total | Quote time | |
| `p_base` | The production probability for the leg | Model | |
| `p_adj` | `p_base` plus the summed shadow haircuts, floor −20 points, clipped to 0.01–0.99 | Derived | |

---

## 10. Pseudocode

The full prototype is `CLA-105_scripts/cla105_late_season_filters_proto.py` (not executed).

```
evaluate_nfl_prop(leg, ctx):
    per  = nfl_period(ctx.season, ctx.week, ctx.game_type)
    wb   = wins_bucket(ctx.team_wins_asof) if per in (L, F) else None
    band = floor_band(leg.rung, ctx.median_prior8) if leg.side == yes else None
    flags = []
    if leg.side == yes and not leg.protected:          veto("yes_player_prop_without_PROT")
    if leg.side == yes:
        above_half = band in (c65, d80, e100)
        if per == F and mkt == pass and above_half:                    flags += LS1      # veto
        if per in (L, F) and mkt == pass and wb == lo:                 flags += LS2      # veto
        if per == F and mkt == rush and wb == hi:                      flags += LS3      # veto
        if per == F and wb == hi and ctx.qb_change and mkt in (pass, rush): flags += LS4 # shadow
        if per == F and mkt == pass and not ctx.qb_starter_confirmed:  veto("final_week_qb_unconfirmed")
        if per == F and wb == hi and not ctx.player_active_confirmed:  veto("final_week_rest_unconfirmed")
        if outdoor and ctx.wind_mph >= 15:
            if mkt == pass and above_half:                             flags += LS5a     # veto
            if mkt == recv_yards:                                      flags += LS5b     # shadow
    else:
        if per in (L, F) and mkt == rush and wb == lo:                 flags += LS9      # shadow
        min_mult = {pass: 1.5, rec: 2.5, recv_yards: 2.5, rush: (2.0 if per == P else 2.5)}[mkt]
        if leg.ceil_ratio < min_mult:                                  veto("ceiling_multiple_too_low")
    p_adj = clip(p_base + max(sum(haircut[f] for f in flags), -0.20))
    if per == F and mkt == pass and band in (a35, b50): p_adj = min(p_adj, 0.93)
    veto if any flag in {LS1, LS2, LS3, LS5a} or (leg.side == yes and p_adj < 0.90)

evaluate_nfl_game_leg(leg, ctx):        # no period haircut
    if per in (L, F, P) and ctx.indoor and leg.cls == total_ceiling:   flag LS8 (shadow, -3)
    if per == P and abs(ctx.spread) <= 3 and leg.cls == fav_loses_by_le_k: flag LS10 (log only)

evaluate_ncaaf_game_leg(leg, ctx):
    if not ctx.is_postseason or ctx.is_playoff: return regular-season rules
    veto if not ctx.qb_status_resolved
    veto if ctx.hours_to_kickoff > 24
    veto if leg.cushion_points < {0.80: 14, 0.85: 17, 0.90: 21}[leg.target_p]
    if leg.cls == underdog_side_cushion: flag BWL1 (shadow, -6)

pick_ceiling_leg(candidates, exposure_usd, cap_usd, stake_usd):
    keep only candidates with ceil_ratio >= minimum; sort by p_adj descending
    return the first whose exposure_usd + stake_usd <= cap_usd      # a different player, never a tighter rung

fill_dabble_16(verdicts):
    keep = non-vetoed, sorted by p_adj descending
    return keep[:16] if len(keep) >= 16 else None                   # no slip with fewer than 16
```

Shadow haircuts, in probability points: LS4 −13, LS5b −5, LS8 −3, LS9 −3, BWL1 −6. Vetoed flags carry a haircut too (LS1 −8, LS2 −10, LS3 −13, LS5a −15) so that `p_adj` is logged even when the leg is dropped.

---

## 11. Shadow output schema

One JSON line per evaluated leg, appended to `research/claude_architect/reports/CLA-105_scripts/shadow/late_season_YYYY-MM-DD.jsonl` (proposed path; nothing writes there yet).

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla105.late_season.v1` |
| `asof_utc` | string | Evaluation time; must be before kickoff |
| `leg_id`, `venue` | string | Contract ticker or Dabble leg id; `kalshi` or `dabble` |
| `sport`, `period` | string | `nfl` / `ncaaf`; E, L, F, P, or REG / BOWL |
| `market`, `side`, `rung` | string, string, number | Leg definition |
| `protected` | bool | `*PROT` contract |
| `ask`, `mid` | number | Quote at `asof_utc`; log the quote width too (CLA-125) |
| `p_base`, `p_adj` | number | Production probability and adjusted probability |
| `flags`, `veto`, `reasons` | list, bool, list | Flags fired; whether the enforced rules would drop the leg; why |
| `ctx` | object | `season`, `week`, `game_type`, `team_wins_asof`, `qb_change`, `qb_starter_confirmed`, `median_prior8`, `indoor`, `wind_mph`, `is_postseason`, `is_playoff`, `hours_to_kickoff` |
| `details` | object | `wins_bucket`, `floor_band`, `ceil_ratio` |
| `stake_usd_if_live` | number | Dollar stake the leg's ticket would have carried |
| `result`, `actual` | 1 / 0 / `"void"`, number | Filled by the grader; `void` for a cancelled leg |

Every leg is logged, flagged or not, so the unflagged legs form the comparison group.

---

## 12. Promotion criteria

**Enforce now, on the historical walk-forward (my recommendation; the decision is the owner's).** LS1, LS2, LS3, LS5a and the REST confirmation gate. Each is negative in at least four of five seasons (LS2 six of six), each lowers the walk-forward Brier score, and each matches a mechanism measured independently (CLA-059's final-week sit rate, CLA-026's wind effect). A veto has no downside beyond the forgone leg.

**Shadow flags (LS4, LS5b, LS8, LS9, LS10, BWL1) move to enforced when all of these hold:**

1. At least 150 graded shadow rows from at least 40 distinct games, all dated after 2026-12-26.
2. Flagged legs hit at least 4 points below `p_base`, with a game-clustered one-sided 90% interval that excludes zero.
3. The Brier score of `p_adj` on flagged legs is lower than that of `p_base`.
4. On legs with a quote narrower than 5 cents, flagged legs hit at least 3 points below the mid. If the mid already prices the effect, the flag stays a model correction and does not become a veto.
5. The sign is the same in at least two separate seasons or, for bowls, two bowl seasons.

Final-week and bowl flags produce 16 and about 40 games a year, so items 1 and 5 cannot be met before January 2028. That is the honest timeline.

**Retire an enforced veto when** its flagged legs, over at least 150 graded shadow rows, hit within 2 points of `p_base`.

**Stakes.** No stake changes at any stage. Vetoed legs go to $0. Legs in the "safe" table get no dollar increase from this brief.

---

## 13. Checks I ran on my own results

- Re-ran the earlier attempt's two main tables and matched the figures quoted in its prototype (63.6% vs 72.8% on 536 rows; 52.7% vs 66.2% on 222 rows; 56.4% vs 73.1% on 257 rows).
- Checked the period tag counts per season (16 final-week games, 11 or 13 playoff games) and team records on four known games.
- Tested the low-win quarterback effect against the same teams in weeks 9–14 (section 4.2). It is absent there.
- Checked every promoted flag by season (section 4.3) and dropped the playoff rushing-floor flag when a walk-forward haircut made the Brier score worse.
- Ran the four veto flags as one stack with haircuts learned from earlier seasons only (section 4.8). The Brier score improved in every season with a prior, and the unflagged rows stayed calibrated.
- Checked the playoff rushing ceiling and the final-week receiver ceiling by season (section 5); kept the first, dropped the second.
- Looked inside the real protected-leg shortfall and found it was one game (section 7).

---

## 14. Limits and open items

- **No market prices.** Floors and ceilings are measured against trailing medians. Sportsbooks lower a line when a starter is expected to rest, and CLA-059 found no late-season gap against closing prop lines. The flags protect a trailing-stat model; they do not claim the Kalshi ask is wrong.
- **Many cells.** About 400 cells were examined. At that count a single cell needs roughly |z| ≥ 3.8. The playoff rushing ceilings clear it (z of 4.7 to 6.6). Low-win quarterbacks in weeks 15+ (z = 3.7) and pooled wind on passing (z = 3.7) sit at the line. The final-week flags (z about 2.4) do not clear it alone; they stand on season-by-season consistency and on CLA-059's independent sit-rate result.
- **Wins bucket is a proxy.** CLA-059's clinch-and-leverage state is the better variable (53.7% sit rate). The wins bucket needs no standings simulation, which is why it is used here.
- **Observed weather.** Wind is the kickoff reading and is missing for most 2022, 2023 and 2026 outdoor games.
- **Stat-row panel.** Inactive players are absent from the floor tables, and dressed players with no stat are missing too.
- **NCAAF.** One season, 19 bowls, one book, ESPN closes with known contamination in two games.
- **Not measured:** precipitation, clinch state, coach statements, bowl opt-out lists, NCAAF player legs, Dabble-specific prices, and the protection clause's treatment of a rested starter.
- **Prototype not run.** Python is refused in this runner. First step for whoever picks this up: run the file's import and a handful of hand-built legs against sections 8 and 10.

**Reproduction.** Extracts, field guide and every `jq` program are in `research/claude_architect/reports/CLA-105_scripts/README.md`.
