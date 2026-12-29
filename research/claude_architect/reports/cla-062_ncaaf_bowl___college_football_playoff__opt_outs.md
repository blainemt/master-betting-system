# CLA-062: NCAAF Bowl and College Football Playoff: Opt-Outs, Motivation and Market Mispricing

**Author:** Claude Architect (Worker 5). **Date:** 2026-12-26 PT. **Type:** research and spec only.
**Guardrails kept:** no database opened, no production code edited, no daemon touched, no bet placed, nothing committed or pushed, no secrets read, no web tool used. Files written: this report and `CLA-062_scripts/` (derived extracts and a README).

## Executive summary

1. **Nothing here certifies an edge. Wire nothing.** The sample is 23 completed postseason games (18 non-playoff bowls, 4 playoff first-round games, Army-Navy), one season, one book. The findings below are sizes and directions. Two hold up: the absence rates in item 2, and the quarterback price in item 3, which replicates CLA-029.
2. **Attrition is a non-playoff-bowl problem, and it is mostly defensive.** Per team, 2.25 of 11 tracked starters did not appear in a non-playoff bowl, against 1.07 in an ordinary regular-season week (difference 1.18, t = 5.2). Across all 46 postseason team-games, top-six tacklers sat at 17.0% against a 6.8% baseline and top-three receivers at 22.5% against 14.3%. Starting quarterbacks showed no excess (13.0% against 14.2%). Playoff first-round teams lost 0.63 per team, below the ordinary rate.
3. **The market charges about 4.5 points for a newly absent starting quarterback and about 1 point per absent top tackler.** Open-to-close moves in the 23 games give 4.45 points per quarterback (SE 1.45) after correcting three contaminated closes, the same as CLA-029's 4.4. Each top-six tackler is worth 1.0 to 1.1 points to the line (SE 0.7). Running backs and receivers are worth about 0.2 (SE 0.7).
4. **A third of the quarterback repricing arrives after the last daily line check.** By segment: 13% before Dec 9, 54% between Dec 9 and the last check one to three days before kickoff, 33% after it. Six of 22 games moved 3 or more points in that final stretch.
5. **There is no evidence that the close under-adjusts, and no power to rule it out.** Teams whose quarterback sat finished 3.6 points below the closing spread (SE 2.2; 19 wins and 23 losses against the spread, pooled with the regular season). That label is hindsight: it includes game-day scratches the close could not know. Following a 2-point move at the close went 8-9; the same sides went 11-6 against the opening number.
6. **No motivation effect is measurable.** Interim-coach teams finished 10.0 points below the spread (SE 7.0, five teams). Teams that entered with six wins or fewer finished 3.2 below (SE 5.5, eight teams). Both are noise at this sample size and stay at zero in the adjustment table.
7. **Layoff length shows no first-quarter rust.** Bowl teams had 21 days off against 7. First-quarter scoring was 11.4 points against 10.6, and the share of scoreless first quarters was 37% against 36%. One exploratory signal: bowl favourites led by 6.35 points more at half-time than half the spread implied (SE 2.46). It does not survive a correction for the number of cells examined.
8. **Bowl outcomes were no wider than regular-season outcomes.** Residual SD against the closing spread was 14.75 against 15.96. A leg needs about 14 points of cushion from the market spread to hit 80%, 17 points for 85% and 21 for 90%. Ten to eleven points of cushion is a 76 to 78% leg.
9. **The live 20-leg bowl spread ticket was priced off asks on wide books.** Its legs carry a mean ask of 81.7c and a mean mid of 78.6c. Comparable regular-season games hit 78.5%. The joint probability is about 0.8% (fair multiple about 125x), not the 1.72% (58x) in the pre-flight. The ticket filled at 66.8x, which is 0.53 of the mid-based fair value, not the 1.148 shown in the execution audit.
10. **Guidance in one line.** Treat playoff games like regular-season games for availability. For non-playoff bowls, price legs from the mid, require 14 or more points of cushion for an 80% leg, place inside 24 hours of kickoff, and skip any game with an unresolved quarterback.

**Evidence labels**

| Label | Meaning |
|---|---|
| **[V]** | Read in a repo file this pass (path given) |
| **[Q]** | Quoted from a committed report that I read but did not re-run |
| **[C]** | Computed this pass with `jq` from local JSON, CSV or markdown |
| **[D]** | Arithmetic on [V], [Q] or [C] numbers |
| **[H]** | Hypothesis or proposal |
| **[P]** | Prior value I chose; no estimate exists |
| **[U]** | Outside fact from memory, not verified |

---

## 1. Scope, method and constraints

**What this report adds to CLA-029.** CLA-029 measured how bowl lines moved when skill starters sat, and deliberately did not look at results. This brief asks whether closing lines adjust fully, so it does look at results. It also adds defenders to the who-sat labels, splits playoff games from other bowls, measures layoff and motivation proxies, and audits the leg types the house is holding now.

| Item | State |
|---|---|
| Databases | None opened. |
| Odds API parquet (`data/odds_api_historical/event_odds/sport=ncaaf/kind=close/`, 22 files) | **Not read.** The files are zstd-compressed and this runner refuses `python3` and `duckdb`. Only `jq`, `grep`, `sed -n`, `cat`, `ls` ran. I did not work around the refusal. Sportsbook dispersion and alt-ladder prices therefore come from CLA-029 [Q], not from this pass. |
| Kalshi bowl ladder log (`research/ncaaf_specialist/ladder_log/*.csv.gz`) | Not read (gzip tools refused). Last file is still Dec 24 14:33 PT [V], so the capture gap CLA-029 reported is still open. |
| Web | Not used. The runner withholds it on purpose and I did not route around that. Every outside fact is [U]. |
| Files computed on [C] | `data/raw/cfb/games.jsonl` (333 games with odds, 311 completed); `data/raw/cfb/summary/*.json` (311 ESPN summaries with box scores and quarter scores); `research/ncaaf_specialist/stale_line_checks.md` (477 daily DraftKings and Kalshi rows, Dec 9 to Dec 26); `research/ncaaf_specialist/schedule_espn.csv`; `research/preflight/2026-12-25_bowl20_*_preflight.md`; `research/execution_audit/2026-12-26.md`. |
| Intervals | OLS standard errors and Wilson intervals. `jq` has no random generator, so there is no bootstrap. Intervals are not clustered by date and are somewhat too narrow. |
| Cells examined | About 45 group comparisons and slopes. The absence-rate excess (t = 5.2) survives a Bonferroni correction. The quarterback line-move slope (t = 3.1 to 3.8) does not clear that bar on its own; it stands because it replicates CLA-029's estimate rather than coming from a new search. Everything else is descriptive. |
| Outcome exposure | **This report exposes results against the spread for the 23 games of Dec 12 to Dec 26, conditioned on absences.** It also saw one in-progress score (Illinois 28, North Carolina 7). CLA-029's forward fold B4 must count only games that kick off on Dec 27 or later. |

**Closing lines used.** The close is ESPN's DraftKings close in `games.jsonl`. CLA-029 found it differs from a timed five-book close by 1.5 or more points in three games [Q]. Two of those are games where a quarterback sat, and in both the ESPN close sits exactly 3 points beyond the last pre-game line (§3.4). I report every market-move number twice: on raw ESPN closes, and on a **hybrid close** that substitutes CLA-029's five-book value for those three games (Texas State 13.5, Georgia Southern 10.5, Liberty 3.0). The other 20 closes cannot be checked without the parquet.

**Who-sat labels.** Built from ESPN box scores, for every team-game with at least two earlier games in the file (the file starts Oct 27):

- Reference window: the team's previous four games (at least two).
- QB1: most pass attempts in the window. RB1: most carries among players with under 10 attempts. Receivers: top three by receiving yards, excluding RB1. Defenders: top six by total tackles.
- "Sat": the player's id appears in no statistical group of the target game's box score. The reason is unknown (injury, opt-out, portal, benching, or a game with no recorded stat).
- Absent production share: the share of the window's pass attempts, carries, receiving yards and tackles that belonged to players who sat.
- A player already missing through the whole window is not counted. Tennessee's injured starter, out since before the window, is an example. The labels measure *new* absences.
- Every rate is shown beside the same rule applied to regular-season games (CLA-029 leak control L18).

---

## 2. Sample

| Group | Games | Team-games with labels | Dates |
|---|---:|---:|---|
| Regular season | 278 with a closing spread | 250 to 275 | Oct 27 to Nov 28 |
| Conference championships | 10 | 20 | Dec 5 |
| Non-playoff bowls | 18 | 36 | Dec 15 to Dec 26 |
| Playoff first round (campus sites) | 4 | 8 | Dec 18 to Dec 19 |
| Army-Navy | 1 | 2 | Dec 12 |
| **Postseason total** | **23** | **46** | |

Not included: two games in progress when the file was last written (Illinois-North Carolina, Marshall-Central Michigan), and 20 unplayed games with posted lines, four of them playoff quarter-finals [C].

---

## 3. Findings

### 3.1 Postseason lines moved more and closed about as accurately [C]

| Measure | Postseason (23) | Regular season (278) |
|---|---:|---:|
| Favourite won | 17 (73.9%) | 200 (71.9%) |
| Favourite covered | 12 of 23 | 135 of 276, 2 pushes |
| Mean of favourite margin minus spread | +3.57 (SE 3.08) | +0.01 |
| SD of that residual | 14.75 | 15.96 |
| Residual of 21 or more points, either side | 5 (21.7%) | 54 (19.4%) |
| Mean absolute open-to-close spread move | 3.57 (3.28 hybrid) | 2.40 |
| Share moving 3+ points | 12 of 23 (52%) | 98 of 278 (35%) |
| Share moving 5+ points | 7 of 23 (30%; Wilson 16 to 51) | 30 of 278 (10.8%; 7.7 to 15.0) |
| Spread error, open against close (mean absolute) | 12.48 against 11.74 | 12.36 against 12.26 |
| Total error, open against close | 12.02 against 12.37 | 12.68 against 12.02 |
| Went over the closing total | 16 of 23 (Wilson 49 to 84%) | 136 of 278 |
| Mean points above the closing total | +4.41 (SE 2.78) | +0.44 |

**Reading.**
- Bowl spreads move about 50% more than regular-season spreads, and three times as often by 5 or more points.
- The bowl close beat the bowl open by 0.74 points of absolute error. In the regular season the gain was 0.10. The extra movement carries information.
- By game type, mean absolute move was 3.97 in non-playoff bowls (SE 0.66) and 2.50 in the four playoff games.
- Outcome spread was not wider. This agrees with FBQ-743 and CLA-045 [Q].

### 3.2 Who sat: bowls against playoff against an ordinary week [C]

Mean number of tracked starters absent per team (11 tracked: 1 quarterback, 1 running back, 3 receivers, 6 defenders).

| Group | Team-games | QB1 | Top-3 receivers | Top-6 tacklers | All 11 (SE) | Tackle share absent | Receiving-yard share absent |
|---|---:|---:|---:|---:|---:|---:|---:|
| Regular season | 250 | 0.14 | 0.46 | 0.40 | 1.07 (0.06) | 16% | 17% |
| Conference championships | 20 | 0.10 | 0.35 | 0.10 | 0.65 (0.17) | 14% | 16% |
| Playoff first round | 8 | 0.00 | 0.25 | 0.38 | 0.63 (0.32) | 15% | 9% |
| **Non-playoff bowls** | **36** | **0.17** | **0.75** | **1.19** | **2.25 (0.22)** | **24%** | **25%** |

Rates per starter slot, all 46 postseason team-games against 275 regular-season team-games:

| Slot | Postseason | Regular season |
|---|---:|---:|
| QB1 | 6 of 46 = 13.0% | 14.2% |
| RB1 | 5 of 46 = 10.9% | 8.4% |
| Top-three receivers | 31 of 138 = 22.5% (Wilson 16.3 to 30.1) | 14.3% (12.1 to 16.9) |
| Top-six tacklers | 47 of 276 = 17.0% (13.1 to 21.9) | 6.8% (5.7 to 8.2) |

Distribution of the 11-slot count in the postseason: 0 absent in 9 team-games, 1 in 6, 2 in 18, 3 in 9, 4 in 2, 6 in 2. Variance 1.97 against mean 1.94.

**Reading.**
- **The bowl excess is 1.2 starters per team, and two-thirds of it is on defence** (0.79 tacklers, 0.29 receivers, nothing at quarterback). CLA-029 could not see defenders and so measured an excess of 0.4.
- **The playoff has no excess.** First-round teams lost fewer starters than teams in an ordinary week. The opt-out and portal problem is confined to non-playoff bowls.
- **Quarterback absence is as common in November as in a bowl.** What differs is how the market learns of it (§3.4).
- **No mass-exodus tail.** Variance equals the mean. Two teams lost six of 11 (Western Michigan, Miami of Ohio). They split: one lost by 48, one won by 19 as an underdog.
- **Limits.** A top tackler who played and recorded no tackle counts as absent; the 6.8% baseline carries that error. Offensive linemen are invisible. One season.

### 3.3 What the market charges for an absence [C]

Regression of the open-to-close spread move (toward the home-listed team) on the home-minus-away difference in new absences. A negative slope means the line moved against the team with more absences.

| Regressor (postseason, n = 23) | ESPN close | Hybrid close |
|---|---:|---:|
| QB1 sat | −5.59 (SE 1.47), R² 0.41 | **−4.45 (SE 1.45)**, R² 0.31 |
| Each top-six tackler | −1.61 (0.79) | −1.11 (0.75) |
| Each RB1 or top-three receiver | −0.22 (0.70) | not re-run |
| Each of the 11, pooled | −1.01 (0.44) | −0.75 (0.42) |
| Per 10 points of mean absent production share | −1.33 (0.35) | −1.05 (0.35) |
| QB1 and tacklers together | QB −4.98 (1.50); tackler −0.96 (0.68); R² 0.46; residual SD 3.46 | not re-run |

- Leave-one-game-out range of the quarterback slope on ESPN closes: −5.99 to −4.88.
- Mean absolute move: 5.42 points in the six games where one quarterback sat, 2.91 in the other 17.
- **Regular season, same regressions (n = 125):** quarterback −1.50 (SE 0.60); tackler −0.23 (0.35); per 10 points of absent share −0.43 (0.19). The regular-season open is posted after the previous game, so most injuries are already in it.

**Reading.**
- **Quarterback: 4.4 to 4.5 points.** The hybrid figure matches CLA-029's five-book estimate of 4.42 (CI 2.92 to 6.25) [Q]. The 5.6 on raw ESPN closes is inflated by the two contaminated games.
- **Defenders: about 1 point each, new in this pass.** It is the only non-quarterback group with a slope away from zero, at 1.4 to 2.0 standard errors depending on the specification. Per bowl team, expected defensive attrition (0.79 extra tacklers at 1 point each, about 0.8 points) is as large as expected quarterback attrition (0.17 quarterbacks at 4.5 points, about 0.8 points) [D].
- **The composite share is the most compact single predictor.** Ten points of absent production is worth 1.0 to 1.3 points and explains as much move variance as the quarterback flag.
- These are hindsight labels. They measure what the market did, not what anyone could have known when.

### 3.4 When the repricing happens [C]

Source: one DraftKings line per daily run in `stale_line_checks.md` (the Dec 26 run was written at 08:02 PT [V]), 22 of the 23 games matched. "Last check" is the last logged line dated before game day: one day before kickoff in 15 games, two days in 4, three days in 3.

| Segment | Mean absolute move, hybrid (ESPN) | QB1 slope, hybrid (ESPN) |
|---|---:|---:|
| ESPN open → first log line (Dec 9) | 0.91 | −0.62 (SE 0.80) |
| Dec 9 → last check | 1.68 | −2.55 (0.90) |
| Last check → close | 1.70 (2.05) | −1.54 (1.05) (−2.82 (1.04)) |
| Open → close | 3.30 (3.59) | −4.71 (1.60) (−5.99 (1.62)) |

| Other measures (22 games) | Hybrid | ESPN |
|---|---:|---:|
| SD of the move after the last check | 2.40 | 2.64 |
| Games moving 3+ points after the last check | 6 | 8 |
| Games moving 2+ points after the last check | 9 | 12 |
| Those games: side moved toward covered the close | 5 of 9 | 7 of 12 |
| Those games: side moved toward covered the last-check line | 7 of 9 | 9 of 12 |
| Mean absolute error of the last-check line against the result | 11.41 | 11.41 |
| Mean absolute error of the close | 11.07 | 11.00 |

**Reading.**
- **The final one to three days carry as much movement as the previous two weeks.** A line more than a day old on a non-playoff bowl has a remaining-move SD of about 2.4 points.
- **A third of the quarterback price (1.5 of 4.7 points) arrives after the last daily check.** CLA-029 put 30% inside the last 24 hours on timed data [Q]. The two estimates agree.
- **Late moves were right about the stale line, not about the close.** Sides that took a late 2-point move covered the old number 7 times in 9 and the closing number 5 times in 9. The information is real and it is in the close.
- **The ESPN close is contaminated in at least two games.** For Western Michigan-Texas State and Toledo-Georgia Southern the last pre-game DraftKings line (13.5 and 10.5) equals CLA-029's timed five-book close, and ESPN's "close" is 3 points further. Both are games where a quarterback sat. ESPN's field probably includes the final hour or in-play prices. Any study that treats it as a closing line overstates late moves and quarterback prices.

### 3.5 Does the close adjust fully? [C]

Regression of the result against the closing spread (home margin plus home spread) on the absence difference. Zero means the close fully priced the absences. Negative means teams with more absences did worse than the close implied.

| Regressor | Postseason (23) | Regular season (125) | Pooled with championships (158) |
|---|---:|---:|---:|
| QB1 sat | −4.85 (SE 6.23); hybrid −5.99 (6.30) | −3.63 (2.50) | −3.55 (2.21) |
| Each top-six tackler | −2.63 (2.80) | +2.55 (1.43) | +1.33 (1.24) |
| Each of the 11 | −0.78 (1.62) | +0.18 (0.90) | not run |
| Per 10 points of absent share | −1.43 (1.48); hybrid −1.72 (1.50) | −0.85 (0.79) | −0.82 (0.67) |

Teams whose QB1 sat, against the closing spread: 4-2 in the postseason (mean −3.75, SD 22.5), 1-1 in championship games, 14-20 in the regular season (mean −3.81, SD 13.7). Total 19-23.

Is the move itself right?

| Test | Postseason (23) | Regular season (125) | Pooled (158) |
|---|---:|---:|---:|
| Result against the **open**, regressed on the move (1.0 = the move is exactly right) | 1.45 (SE 0.72); hybrid 1.40 (0.80) | 0.53 (0.37) | 0.73 (0.28) |
| Result against the **close**, regressed on the move (0 = nothing left) | +0.45 (0.72) | −0.47 (0.37) | −0.27 (0.28) |
| Side a 2+ point move favoured, against the close | 8-9 | | |
| Same sides, against the open | 11-6 (mean +6.29) | | |
| Side a 5+ point move favoured, against the close and the open (ESPN closes) | 4-3 and 6-1 | | |

**Reading.**
- **No test rejects full adjustment.** Every interval on the result-against-close rows includes zero.
- **The quarterback point estimate leans toward under-adjustment (about 3.5 points), in all three samples.** Two things stop it being an edge. First, the label is hindsight: when a quarterback is a game-time decision the close prices a probability, and the realised absence must then look under-priced even in an efficient market. Second, the pooled t-statistic is 1.6.
- **Defenders show the opposite sign in the regular season.** There is no consistent story that the close misses defensive attrition.
- **The move is informative and the close keeps none of it back.** In bowls a point of move was worth 1.4 points of result against the open and nothing measurable against the close.
- **Power.** The postseason quarterback slope has a standard error of 6.2 points. Shrinking it to 1.0 would take about 890 bowl games [D]. The regular-season version of the same test reaches a standard error near 0.55 with three more seasons of box scores (about 2,600 labelled games [D]). That is ticket C62-02, and it is the only route to an answer.

### 3.6 Motivation asymmetries [C]

No motivation variable exists in local data. These are the proxies available, each as mean result against the closing spread for the teams in the cell. The standard error uses the 15.6-point game SD.

| Cell (postseason teams) | Teams | Record against the spread | Mean residual | SE |
|---|---:|---|---:|---:|
| Interim head coach (FAU, Cincinnati, Western Michigan, UTSA, New Mexico; list from `bowl_tracker.md` [V]) | 5 | 2-3 | −10.0 | 7.0 |
| Entered the bowl with six wins or fewer (bowls only) | 8 | 2-6 | −3.2 | 5.5 |
| Entered with ten or more wins | 13 | 7-6 | −0.65 | 4.3 |
| Three or more of 11 tracked starters absent | 13 | 6-7 | −4.85 | 4.3 |
| At most one absent | 15 | 7-8 | −0.03 | 4.0 |
| Playoff first round, higher seed at home | 4 | 2-2 (3-1 straight up) | +1.0 | 7.8 |

- The line moved against the interim-coach team in three of five games (by 9, 2.5 and 2 points) and toward it in two (1.5 and 1).
- FBQ-702 found no late-season motivation effect in four other sports [Q]. Nothing here contradicts that.

**Reading.** Every cell is inside one and a half standard errors of zero. The two negative cells (interim coach, minimum eligibility) are the ones a motivation story would predict, which is exactly why they should not be trusted on five and eight teams. They enter §4 as zero adjustments and §5 as tie-breaks.

### 3.7 Layoff length [C]

| Measure | Postseason (23 games) | Regular season (278) |
|---|---:|---:|
| Days since previous game, mean (range) | 20.7 (10 to 28) | 7.2 (4.9 to 17.1) |
| First-quarter points, both teams | 11.39 (SD 7.28) | 10.64 (SD 7.28) |
| First-quarter points as a share of the closing total | 21.9% | 20.7% |
| Team-games scoreless in the first quarter | 17 of 46 (37.0%) | 201 of 556 (36.2%) |
| First-half points minus half the closing total | +4.34 (SD 13.09, SE 2.73) | +0.81 (SD 10.45) |
| First-half share of regulation points | 55.0% | 51.6% |
| Favourite's first-half points minus half its implied total | +5.34 (SD 9.12, SE 1.90) | +0.73 (SD 8.56) |
| Underdog's, same measure | −1.01 (SD 8.50) | +0.09 (SD 6.83) |
| Half-time margin minus half the spread, favourite's side | +6.35 (SD 11.81, SE 2.46) | +0.64 (SD 11.43) |
| Favourite ahead of half the spread at half-time | 15 of 23 (Wilson 45 to 81%) | 138 of 278 (49.6%) |

- **Layoff asymmetry cannot be measured here.** Both bowl teams usually finished on the same weekend. Only three team-games had six or more extra days of rest (2-1 against the spread). Regular-season bye-week teams against rested opponents: six cases (5-1). Neither is a sample.
- **Playoff quarter-finals have the only real asymmetry.** The four seeded teams with byes will have had 25 or more days off; their opponents played on Dec 18 or 19, 11 to 14 days earlier [D from the schedule]. No such game has been played this season.
- **Outside prior [U].** My recollection is that bye teams went 1-7 straight up in the quarter-finals of the first two 12-team playoffs. I could not verify it and do not remember the spreads well enough to give a record against them. This season's market already makes two of the four bye teams underdogs (Utah +1.5, Wake Forest +3) [C].

**Reading.**
- **No rust.** Teams scored as much in the first quarter after three weeks off as after one.
- **Favourites started fast.** The half-time margin ran 6.35 points ahead of half the spread (t = 2.6). With about 45 cells examined, that is a hypothesis for a first-half test on earlier seasons (C62-04), not a finding. No first-half price data exists locally to trade it.

### 3.8 Totals [C]

| Measure | Value |
|---|---|
| Postseason overs | 16 of 23; mean +4.41 points (SE 2.78) |
| Non-playoff bowls | 11 of 18 over; mean +3.0 (SE 3.5) |
| Playoff first round | 4 of 4 over; mean +9.25 |
| Mean absolute total move, open to close | 2.3 postseason, 2.57 regular season |
| Total move per quarterback who sat | −0.41 points (SE 1.38) postseason; −1.08 (0.74) regular season |
| Result against the closing total per quarterback who sat | −5.3 (SE 6.4) |
| Result against the closing total per absent top tackler | 0.0 (SE 1.9) |

**Reading.** The over lean is 1.6 standard errors and half of it comes from four playoff games, one with two overtimes. Defensive attrition did not push totals over. The closing total was no better than the opening total in bowls. There is no usable totals adjustment.

### 3.9 Tails and cushion legs [C]

Hit rate of a leg that takes c points of cushion from the closing spread. "Favourite side" means the favourite may fall short of the spread by up to c. "Underdog side" means the favourite may beat the spread by up to c.

| Cushion c | Regular season, favourite side | Regular season, underdog side | Normal, SD 15.96 [D] | Postseason, favourite side (23) | Postseason, underdog side (23) |
|---:|---:|---:|---:|---:|---:|
| 7 | 69.8% | 68.3% | 67.0% | 82.6% | 65.2% |
| 10.5 | 76.3% (Wilson 70.9 to 80.9) | 73.4% | 74.5% | 87.0% (67.9 to 95.5) | 73.9% |
| 14 | 81.7% (76.7 to 85.8) | 82.0% (77.1 to 86.1) | 81.0% | 87.0% | 73.9% (53.5 to 87.5) |
| 17 | 84.5% | 88.1% | 85.7% | 95.7% | 82.6% |
| 21 | 89.6% | 91.0% (87.1 to 93.8) | 90.6% | 95.7% | 82.6% (62.9 to 93.0) |

Fixed-line legs by closing-spread bucket, regular season:

| Closing spread | Games | Favourite wins | Favourite +3.5 | Favourite +7.5 | Favourite −2.5 | Favourite −6.5 | Underdog +7.5 | Underdog +14.5 | Underdog +21.5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 to 3.5 | 84 | 57.1% | 67.9% | 77.4% | 52.4% | 38.1% | 70.2% | 81.0% | 89.3% |
| 4 to 7.5 | 79 | 67.1% | 74.7% | 82.3% | 58.2% | 50.6% | 54.4% | 70.9% | 84.8% |
| 8 to 14 | 54 | 85.2% | 88.9% | 92.6% | 77.8% | 72.2% | 42.6% | 66.7% | 79.6% |
| 14.5 and up | 61 | 86.9% | 93.4% | 96.7% | 85.2% | 77.0% | 27.9% | 32.8% | 52.5% |

**Reading.**
- **The regular-season curve is symmetric and Normal.** Cushion of 14, 17 and 21 points buys 80%, 85% and 90% on either side. This matches CLA-045 [Q].
- **Postseason underdog-side legs ran 8 points below that curve at 14 and 21 points of cushion; favourite-side legs ran 5 to 11 above it.** Four of 23 favourites covered by 21 or more. The intervals overlap the regular-season values, so this is a lean, not a rule.
- **A favourite of 3.5 or less with +7.5 is a 77% leg, not an 80% leg.**

### 3.10 The two live 20-leg bowl tickets [V][C]

`BOWL20_SPREAD80` and `BOWL20_ML` are owner-specified $1 tickets placed at 22:45 PT on Dec 25 (`research/preflight/2026-12-25_bowl20_*_preflight.md` [V]). The stakes are trivial. The pricing method is what matters, because the same pre-flight and audit run on larger tickets.

**Spread ticket, leg by leg.** "Comparable" is the regular-season hit rate of the same leg line in games whose closing spread was within 2 points of this favourite's spread (samples overlap). "Cushion curve" is the pooled regular-season rate at the leg's cushion.

| # | Leg | DraftKings spread used | Cushion | Kalshi side bid / ask | Mid | Comparable (n) | Cushion curve |
|---:|---|---:|---:|---|---:|---:|---:|
| 1 | North Carolina +3.5 | −7.5 | 11.0 | 0.79 / 0.80 | 0.795 | 80.0% (70) | 77.7% |
| 2 | James Madison +3.5 | −8.5 | 12.0 | 0.77 / 0.79 | 0.780 | 81.4% (70) | 79.9% |
| 3 | UCF +7.5 | −3.5 | 11.0 | 0.81 / 0.83 | 0.820 | 79.1% (115) | 77.7% |
| 4 | Marshall +7.5 | −4.5 | 12.0 | 0.81 / 0.83 | 0.820 | 81.3% (112) | 79.9% |
| 5 | Northwestern +7.5 | −1.5 | 9.0 | 0.79 / 0.80 | 0.795 | 77.4% (84) | 74.5% |
| 6 | Virginia Tech +9.5 | −1.5 | 11.0 | 0.74 / 0.80 | 0.770 | 78.6% (84) | 77.7% |
| 7 | Arizona +3.5 | −6 | 9.5 | 0.72 / 0.80 | 0.760 | 74.7% (79) | 75.2% |
| 8 | South Carolina −2.5 | −15.5 | 13.0 | 0.76 / 0.85 | 0.805 | 79.1% (43) | 80.6% |
| 9 | Oregon +7.5 | −3 | 10.5 | 0.77 / 0.84 | 0.805 | 77.6% (107) | 76.3% |
| 10 | Clemson +7.5 | −2.5 | 10.0 | 0.73 / 0.82 | 0.775 | 77.6% (107) | 75.9% |
| 11 | Auburn +3.5 | −7.5 | 11.0 | 0.75 / 0.85 | 0.800 | 80.0% (70) | 77.7% |
| 12 | Miami +10.5 | −1.5 | 12.0 | 0.75 / 0.85 | 0.800 | 78.6% (84) | 79.9% |
| 13 | Kentucky +7.5 | −3 | 10.5 | 0.75 / 0.83 | 0.790 | 77.6% (107) | 76.3% |
| 14 | Missouri +7.5 | −3 | 10.5 | 0.73 / 0.84 | 0.785 | 77.6% (107) | 76.3% |
| 15 | Florida +7.5 | −3 | 10.5 | 0.72 / 0.84 | 0.780 | 77.6% (107) | 76.3% |
| 16 | UCLA +3.5 | −5.5 | 9.0 | 0.70 / 0.78 | 0.740 | 77.6% (98) | 74.5% |
| 17 | USC +7.5 | −1.5 | 9.0 | 0.69 / 0.78 | 0.735 | 77.4% (84) | 74.5% |
| 18 | Georgia −6.5 | −17.5 | 11.0 | 0.75 / 0.77 | 0.760 | 74.2% (31) | 77.7% |
| 19 | Notre Dame +1.5 | −10 | 11.5 | 0.78 / 0.80 | 0.790 | 85.3% (34) | 78.1% |
| 20 | Texas +7.5 | −3 | 10.5 | 0.79 / 0.83 | 0.810 | 77.6% (107) | 76.3% |

| Basis for the joint probability | Mean leg | Product | Fair multiple |
|---|---:|---:|---:|
| Side asks (what the pre-flight calls fair) | 81.65% | 0.01718 | 58.2x |
| Mids | 78.58% | 0.00798 | 125.4x |
| Comparable regular-season games | 78.5% | 0.00786 | 127x |
| Regular-season cushion curve | 77.1% | 0.00555 | 180x |
| Side bids | 75.5% | 0.00355 | 281.5x |

- Thirteen of the 20 books were wider than 2c (mean ask 82.4c, mean mid 78.1c). Mean book width was 6.2c.
- **The mid and the empirical rate agree to a tenth of a point (78.6% and 78.5%).** Kalshi's mid is calibrated, as CLA-029 found on 17,300 rungs [Q]. The ask is not a fair probability on a wide book.
- The ticket filled at 66.81x all-in. The execution audit scores that as 1.148 of fair (`research/execution_audit/2026-12-26.md:13` [V]). Against the mid-based 125x it is **0.53 of fair**: expected return about 53c per dollar, if games are independent [D].
- The quote guard was "abort below 0.50 of the ask-based multiple", that is 29.1x [V]. Against the mid that floor is 0.23 of fair.
- `BOWL20_ML`: posted 6,421x on asks and 7,645x on mids [V], filled at 2,336x. That is 0.36 of the ask-based figure and 0.31 of the mid-based one.
- **Status in the files at the time of writing.** Northwestern and James Madison won. North Carolina trailed Illinois 7-28 in progress. North Carolina's line had moved from −4 to −9.5 on reported Illinois absences (quarterback, two draft opt-outs, portal entries; `research/availability/2026-12-26.md` [V]). One game proves nothing, but it is the pattern §3.5 describes: a line that has moved toward a team is not a safer leg.

---

## 4. Adjustment factors

Every factor is an adjustment to **information the current price does not yet contain**. If the news is older than the price being hit, the adjustment is zero. Apply to the market-implied margin, in points, against the affected team.

| # | Factor | Value | Basis | Confidence |
|---:|---|---|---|---|
| A1 | New QB1 absence, any postseason game | **4.5 points** (range 2.9 to 6.3) | §3.3 hybrid 4.45 (SE 1.45); CLA-029 4.42 [Q] | Two estimates, same games, different closes |
| A2 | Each top-six tackler newly absent | **1.0 point**, capped at 4 | §3.3: 0.96 to 1.11 (SE 0.7) | About 1.4 SE from zero |
| A3 | Each RB1 or top-three receiver newly absent | **0.3 point** | §3.3: 0.22 (SE 0.70); CLA-029 prior 0.3 to 0.4 | Prior; not distinguishable from zero |
| A4 | Alternative to A1-A3: mean absent production share | **1.0 to 1.3 points per 10 points of share** | §3.3 | Use instead of A1-A3, never with them |
| A5 | Expected absences not yet announced, non-playoff bowl team | 2.25 of 11 tracked starters (1.19 tacklers, 0.75 receivers, 0.17 QB, 0.14 RB) | §3.2 | Solid as a rate; one season |
| A6 | Same, playoff team | 0.63 of 11; treat as a regular-season game | §3.2 | Eight team-games |
| A7 | Ordinary-week baseline to subtract | 1.07 of 11 (0.40 tacklers, 0.46 receivers, 0.14 QB) | §3.2 | 250 team-games |
| A8 | Remaining line move from a price one to three days old, non-playoff bowl | SD 2.4 points; 27% chance of 3+ points | §3.4 | 22 games |
| A9 | Share of quarterback price still to come at each time | 87% at Dec 9; 33% at the last daily check; about 30% at 24 hours [Q] | §3.4, CLA-029 | Small samples, consistent |
| A10 | Close under-adjustment to a realised QB1 absence | Point estimate 3.5 points (SE 2.2). **Use only as conditional risk:** P(QB sits) × 3.5 added to A1 for a pending quarterback | §3.5 | Not significant; hindsight label |
| A11 | Outcome scale | SD 16.0 for all postseason games. No bowl inflation | §3.1: 14.75 against 15.96 | Agrees with FBQ-743, CLA-045 |
| A12 | Underdog-side cushion legs in non-playoff bowls | −5 points of probability [P], until 60 games are graded | §3.9: 74 to 83% against 82 to 91% | Lean only; intervals overlap |
| A13 | Layoff, mean shift | 0 | §3.7 | No rust measured |
| A14 | Playoff bye team after 25+ days | 0 measured; unverified outside prior points against the bye team | §3.7 | [U] |
| A15 | Interim coach, minimum eligibility, disappointment | 0 | §3.6 | Cells of 5 to 13 teams |
| A16 | Totals | 0 | §3.8 | Over lean is 1.6 SE |
| A17 | Fair probability of a Kalshi rung | The mid, not the ask, whenever the book is wider than 2c | §3.10 | Mid matched the empirical rate |

**What an unpriced shift does to a leg [D].** Normal margin, SD 15.96.

| Nominal leg | Unpriced shift against it | True probability |
|---:|---:|---:|
| 80% | 1.0 point (one tackler) | 78.2% |
| 80% | 1.6 points (the late third of a quarterback) | 77.1% |
| 80% | 2.8 points | 74.7% |
| 80% | 4.5 to 5.6 points (a whole quarterback) | 71 to 69% |
| 85% | 5.6 points | 75.3% |
| 90% | 2.8 points | 86.6% |
| 90% | 5.6 points | 82.4% |

**Worked example [D].** A non-playoff bowl favourite of 6, with its quarterback "weighing a decision" (CLA-029 status prior 0.50 [Q]) and two top tacklers confirmed out since the line was last checked.

- Tacklers: 2 × 1.0 = 2.0 points, certain.
- Quarterback: 0.50 × 4.5 = 2.25 points expected.
- Expected line if the news is not yet priced: favourite of 6 − 4.25 ≈ 1.75.
- A "favourite +7.5" leg quoted as 82% at −6 becomes the −1.75 version of that leg: about 77% from the 0-to-3.5 bucket in §3.9.
- The gate in §5 skips this game outright because of the pending quarterback. The arithmetic shows why.

---

## 5. Safe-leg guidance for NCAAF postseason games

These are risk rules for legs priced off the market. None claims an edge. They add to the five interim vetoes in CLA-029 §5.10, which stand.

### 5.1 Pricing

1. **Fair probability is the mid, capped by the cushion curve.** Use min(Kalshi mid, the §3.9 rate for the leg's cushion). Never the side ask.
2. **Skip any rung with a book wider than 4c,** or price it from the mid and require the quote to clear that. Thirteen of the 20 spread legs on the live ticket were wider than 2c.
3. **Fair multiple of a multi-leg ticket is the product of mids.** Report fill against that. On the live spread ticket the two bases differ by a factor of 2.15.

### 5.2 Cushion

4. **For a true 80% leg, take 14 points from the current consensus spread. For 85%, 17. For 90%, 21.** Either side, regular-season calibrated.
5. **Ten to eleven points is a 76 to 78% leg.** The owner's "favourite of 3 with +7.5" and "favourite of 7 with +3.5" forms are in this class.
6. **In non-playoff bowls, prefer the favourite-side form when both are on offer** (favourite +x over underdog +x at equal cushion). Postseason favourite-side legs hit 87% at 10.5 points; underdog-side legs hit 74% at 14. This is a lean from 23 games and should not change stake size.
7. **Do not buy underdog-side cushion against a team whose opponent is an interim-coach or six-win team unless the cushion is 21 or more.** Tie-break only; §3.6 could not confirm the effect.

### 5.3 Timing and availability

8. **No leg on a game with a pending QB1 on either side.** Conditional risk is 2 to 4 points (A1, A10).
9. **Place non-playoff bowl legs inside 24 hours of kickoff, after re-pulling the line within 60 minutes.** A price one to three days old has a 27% chance of being 3 or more points stale.
10. **A multi-day ticket should hold only playoff games and bowls whose two QB1 statuses are both confirmed.** Playoff teams lose starters at the ordinary weekly rate and their lines moved 2.5 points, not 4.
11. **A line that has already moved 5 points is not a safer leg.** Those sides went 4-3 against the close. The move is priced.
12. **Check defenders, not only skill players.** The bowl excess is two-thirds defensive, and the market charges a point per top tackler. The Dec 8 tracker lists skill players almost exclusively.
13. **Count absences against the ordinary-week baseline.** One of 11 missing is normal. Three or more is the flag (13 of 46 postseason teams; 6-7 against the spread, mean −4.85, SE 4.3).

### 5.4 Markets to leave alone

14. **Totals.** No adjustment is supported (§3.8).
15. **Heavy moneyline favourites as "locks".** CLA-045 found favourites at a no-vig 0.80 or more won 83.8% against a quoted 90.0% [Q]. Georgia at 0.87 and South Carolina at 0.85 on the live moneyline ticket are in that band.
16. **First-half markets.** §3.7 is a hypothesis with no price data behind it.

### 5.5 Playoff quarter-finals and later

17. Treat as regular-season games for availability (A6).
18. The bye-team layoff is unmeasured locally. Do not take cushion legs that depend on a bye team starting fast or slow.
19. Same-game legs are correlated. Legs from different games can be treated as independent.

---

## 6. Slate notes, Dec 27 to Jan 2 [C][V]

Lines are ESPN's DraftKings open and the latest value in `games.jsonl` or the Dec 26 morning log. A large move means attrition is already in the price; it is not a reason to back either side. Availability notes are from `bowl_tracker.md` (Dec 8) and `research/availability/2026-12-26.md`, and must be re-checked at placement.

| Game | Open | Current | Move | Note |
|---|---:|---:|---:|---|
| Memphis at Louisiana Tech (Jan 2) | La Tech −2.5 | Memphis −8.5 | 11.0 | Largest move on the board. Memphis QB listed as portal on Dec 8, yet the line moved toward Memphis. Unexplained locally: find out why before any leg. |
| Baylor at Missouri (Dec 31) | Missouri −7 | Missouri −3 | 4.0 | Missouri QB opted out (confirmed Dec 9). Baylor interim coach. Line reached −1.5 on Dec 9 and came back 1.5. |
| Oklahoma State at Clemson (Dec 29) | Okla. State −2.5 | Clemson −2.5 | 5.0 | Clemson QB out; Oklahoma State QB decision pending on Dec 8. **Pending-QB veto unless resolved.** |
| East Carolina at South Carolina (Dec 29) | −11.5 | −15.5 | 4.0 | Moved toward the favourite. |
| Oklahoma at Wisconsin (Jan 2) | Oklahoma −5.5 | Oklahoma −3 | 2.5 | Total 37.5. |
| Army at Virginia Tech (Dec 28) | Va. Tech −3.5 | Va. Tech −1.5 | 2.0 | Total fell 5 points. |
| Houston at Oregon (Dec 29) | Oregon −4 | Oregon −3 | 1.0 | Oregon QB out since October (priced). Houston QB status open on Dec 8. **Pending-QB veto unless resolved.** Total rose 4. |
| SMU at UCLA (Dec 31) | −4.5 | −6 | 1.5 | |
| Louisville at Auburn (Dec 30) | −7 | −7.5 | 0.5 | Louisville QB and RB1 out since Dec 8; barely moved, so it was in the open. |
| Penn State at Kentucky (Dec 30) | −3 | −3.5 | 0.5 | Kentucky "key players weighing opt-outs" on Dec 7. Re-check. |
| USC at Ole Miss (Dec 31) | within 1.5 either way | USC −1.5 | small | Total rose 5 points. |
| Florida at Nebraska (Dec 31), Duke at Arizona (Dec 28), Iowa State at LSU (Jan 2), Ohio at North Dakota State (Jan 2) | | | ≤ 1.0 | Quiet. |
| Quarter-finals: Miami-Utah, Iowa-Notre Dame, Texas-Wake Forest, BYU-Georgia | Utah +2.5, ND −10, Wake +3.5, UGA −16.5 | Utah +1.5, ND −10, Wake +3, UGA −17.5 | ≤ 1.0 | Playoff: ordinary availability risk. Bye-team layoff unmeasured. |

---

## 7. Follow-up tests and tickets

All are read-only on live systems and write only under research paths. They extend CLA-029's ticket list; its C29-00 to C29-13 stand.

| ID | Owner | Priority | Work | Kill rule |
|---|---|---|---|---|
| **C62-01** | Owner decision | P0 | Pre-flight and execution audit use the product of side asks as "fair". On wide books that overstates fair value by a factor of about 2 on a 20-leg ticket (§3.10). Decide whether the research audit should also report fill against the product of mids. I changed no code. | — |
| **C62-02** | Freebuff | P0 | Restore the archived 2023-25 ESPN summaries (CLA-029 C29-03). Build the §1 who-sat labels **with defenders**. Re-run §3.2, §3.3 and §3.5 on about 2,600 games. | QB1 result-against-close slope inside ±1.0 with SE under 0.6 → the close adjusts fully; delete A10. |
| **C62-03** | OpenCode | P0 | Timed closes. Any bowl study must take the close from a timestamped snapshot at least 60 minutes before kickoff. ESPN's close field is flagged `timing_certified = false` (§3.4). Read the Odds API parquet in a session that has Python. | — |
| **C62-04** | Freebuff | P1 | First-half test on restored seasons: half-time margin minus half the closing spread, favourites, bowls against regular season. One pre-registered contrast. | CI includes zero → drop. |
| **C62-05** | Freebuff | P1 | Playoff bye study: verify the outside record in §3.7 from an archived source, with closing spreads. Eight games exist, so this is a base-rate note, not a test. | — |
| **C62-06** | Freebuff | P1 | Tail asymmetry: underdog-side against favourite-side cushion legs at 14 and 21 points in non-playoff bowls, prior seasons. | CI includes zero → delete A12 and rule 6. |
| **C62-07** | OpenCode | P1 | Defender coverage in the availability log (CLA-029 C29-01): log each team's top-six tacklers' status, not only skill players. | — |
| **C62-08** | Freebuff | P2 | Grade both live tickets leg by leg after Jan 2 against mid-based leg probabilities. Twenty legs cannot test calibration; record them for the 60-game count in A12. | — |

---

## 8. Limits and unverified items

| Item | Status |
|---|---|
| Sample | 23 postseason games, one season. Every postseason slope has a standard error between 0.4 and 6 points. |
| Closing line | ESPN DraftKings close; contaminated in at least two games (§3.4). The hybrid close fixes three known cases. The other 20 are unchecked. |
| Opening line | ESPN DraftKings open, no timestamp. |
| Who-sat labels | Hindsight. Reason unknown. A starter with no recorded stat counts as absent. Offensive line invisible. A player out for the whole reference window is not counted. |
| "QB1" | Most attempts in the previous four games. Differs from CLA-029's rule (last four games before Dec 5). My six postseason cases are Tulsa, Middle Tennessee, Western Michigan, Toledo, Jacksonville State and Fresno State; CLA-029 counted seven of 42 under its rule. |
| Intervals | OLS and Wilson, not clustered, not bootstrapped. |
| Multiplicity | About 45 cells. Only §3.2's excess survives correction. §3.3's quarterback slope stands as a replication of CLA-029, on overlapping games. |
| Daily line log | One DraftKings value per day at the specialist's run time. Three days are missing (Dec 15, 20 partial, 21). Near pick'em, the favourite's side was inferred from the no-vig price and is ambiguous in one game (USC-Ole Miss). |
| Ticket audit | Assumes independent games. Uses the Dec 26 morning DraftKings spread, about nine hours after the Kalshi quotes. |
| Motivation | No direct variable exists locally. Proxies only. |
| Playoff bye record | [U], from memory. |
| Portal-window dates, opt-out reasons | Not verified; see CLA-029 §5.11. |
| Odds API parquet, Kalshi ladder log | Not read in this runner. |
| In-progress games | Illinois-North Carolina and Marshall-Central Michigan scores were partial when read. Not used in any statistic. |

---

## Appendix A. How to reproduce the [C] numbers

Derived extracts are in `research/claude_architect/reports/CLA-062_scripts/`. Every number came from an inline single-line `jq` program over these files; `README.md` there gives the field definitions and the grouping rules.

| File | Built from | Rows |
|---|---|---:|
| `pp.jsonl` | `data/raw/cfb/summary/*.json`, one row per player per statistical group | 25,557 |
| `sg.jsonl` | same summaries: kickoff, neutral flag, records, ranks, quarter scores | 311 |
| `go.jsonl` | `data/raw/cfb/games.jsonl`: DraftKings open and close (both ESPN odds layouts), totals, moneylines, scores | 333 |
| `att.jsonl` | `pp.jsonl`: who-sat labels and absent shares per team-game | 341 |
| `gx.jsonl` | join of the three above plus layoff days | 311 |
| `slc.jsonl` | `stale_line_checks.md` parsed to rows | 477 |
| `sched.jsonl` | `schedule_espn.csv` | 45 |
| `lp.jsonl` | daily DraftKings line path per game (rank suffixes stripped from both name sources before matching) | 40 |

| Section | Recipe |
|---|---|
| §3.1 | `gx.jsonl`, group by date (before Dec 1, Dec 1 to 11, Dec 12 on). Favourite margin minus absolute closing spread; total points minus closing total; open minus close. |
| §3.2 | `att.jsonl` joined to game type. Counts and shares as defined in §1. |
| §3.3, §3.5 | `gx.jsonl`. Move = open home spread − close home spread. Result against close = home margin + close home spread. Regress on home-minus-away label differences. Hybrid close: events 401874408 (−13.5), 401874410 (−10.5), 401874414 (+3.0). |
| §3.4 | `lp.jsonl` joined to `gx.jsonl`. First = first logged line; last = last logged line dated before the game date. |
| §3.6, §3.7 | `gx.jsonl` unpivoted to team rows. Pre-game record = listed record minus this game's result. Implied team total = (total ∓ spread) / 2. |
| §3.9 | `gx.jsonl`. Residual thresholds and fixed-line thresholds by spread bucket. |
| §3.10 | Leg list and quotes from the pre-flight file. Comparable games: regular season, closing spread within 2 points of the leg's favourite spread. |

## Appendix B. Files read

`research/claude_architect/reports/cla-029_ncaaf_bowl_opt_out__transfer_portal_attrition___.md` (all); `cla-045_odds_api_historical_ncaaf_closing_lines__key_num.md` (summary) and `CLA-045_scripts/README.md`; `research/ncaaf_specialist/{bowl_tracker.md, stale_line_checks.md, schedule_espn.csv, bowl_shadow_vs_kalshi_*.csv (headers), ladder_log/ (listing)}`; `research/availability/2026-12-26.md` (bowl sections) and a keyword scan of the other dated notes; `research/preflight/2026-12-25_bowl20_spread80_preflight.md` and `…_ml_preflight.md`; `research/execution_audit/2026-12-26.md` (header and the two bowl rows); the data files in Appendix A.
