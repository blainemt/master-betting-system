# NBA effect-size register: deepening pass

Research date: October 21, 2026. Companion to `FACTORS_NBA.md`, which was read and left unchanged. This register distinguishes measured associations, model settings, descriptive splits, and actual tests against sportsbook lines. None is interchangeable with a profitable current prop adjustment.

## Conclusions

| Conclusion | Confidence |
|---|---|
| Rest has quantified historical effects on team margins, but estimates vary by sample. The later Entine–Small manuscript is preferable to silently recycling their earlier conference estimates. [E01, E02] | High for source distinction; Medium for present-day transport |
| Schedule congestion has different associations with paint scoring, shooting, and rebounding. Applying the same fatigue multiplier to all props is unsupported. [E03] | High for measured distinctions; Low for player-level coefficients |
| Assist attribution depends strongly on possession duration, dribbles, passer role, and scorekeeper. These are conditional recording probabilities after made baskets, not probabilities that any pass produces a basket. [E05] | High |
| Public statistics can stabilize quickly for style and slowly for conversion, but early-season/full-season correlations exaggerate independent forecast reliability. [E06–E08] | High for the methodological warning |
| Historical high-total and large-underdog anomalies are unstable. Later studies weaken the case for blanket contrarian rules. [M01–M04] | Medium |
| No verified study here establishes a currently executable NBA player-prop factor edge after vig, timing, and selection. Riordan's volatility analysis does not establish that. [M08, L01–L03] | High for the limits of this evidence |

## Reading the register

**Effect units matter.** `pp` means percentage points; OR and HR mean odds ratio and hazard ratio. An OR is not a change in win probability. A standardized effect or a logit/forward-lead coefficient is not a point spread. A statistical null is not an estimate of exactly no effect. “Effect size not quantified in sources” means no verified numerical magnitude for the requested outcome, not that the factor is irrelevant.

**Pricing:** Yes = direct evidence of incorporation for the stated market/era; Partly = mixed or narrow evidence; Unknown = no matching pricing test. An ordinary performance study cannot establish “No.” Public availability alone does not prove incorporation. Each table cites the relevant pricing test or explicitly states that none was verified.

**Code audit:** searched `models/`, including `models/projection_v4/`, `models/nhl_r2/`, `models/v2/`, plus `edge_lab/`, `feeds/`, `recorder/`, and `picks.py`. “Research” is not production approval. NHL matches do not count as NBA use. Paths/functions below are audit citations; no code was executed to fit or backtest anything.

| Code key | Exact inspected implementation | Interpretation |
|---|---|---|
| C-REST | `models/v2/nba/features.py::State.make`; `models/projection_v4/panels.py::lag_features` | Rest and back-to-back exist. Calendar-day gap in code differs from intervening rest days in papers; align definitions before applying a coefficient. |
| C-TRAVEL | `models/v2/nba/v3_features.py::V3State.make3` | `travel_km`, `east_zones`, `travel_missing`, `three_in_four`; venue-to-venue proxy, not actual itinerary or circadian acclimatization. |
| C-RATE | `models/v2/nba/features.py::State.make/update`; `models/nba.py::feats` | Minutes, starter rates, usage, team/opponent pace, broad position and stat history. No optical assist attribution model. |
| C-ROLE | `models/v2/nba/v3_features.py::V3State.make3`; `models/lab/vacated.py::allocation/panel` | Role priors and absence research; inferred target-game absence caveat remains. No validated causal redistribution coefficient. |
| C-ALT | `models/angles/metadata.py::enrich`; `edge_lab/games_rules.py::trigger` | Research venue indicator / altitude rule. The negative-results ledger marks NBA altitude tests untestable. |
| C-HOT | `models/angles/metadata.py::enrich`; `edge_lab/r2_features.py::features` | Recent-stat and hot/cold research. Not a within-game shot-difficulty-controlled hot-hand model. |
| C-HALF | `models/lab_bench_side/analyze.py::design` and module-level analysis | Exploratory arena/orientation half-scoring research; no verified bench identity or executable half-line validation. |
| C-PRICE | `recorder/news.py::quotes/measurements/capture`; `models/v2/games/train_eval.py::market_data/betsim` | Quote/news capture and game-price research. Does not retrospectively supply missing historical closes. |

## Data routes and cost

Keys in every factor row expand to these exact endpoints. Endpoint documents were fetched successfully; this does not claim the NBA endpoint itself accepted a live query. “Free” describes public access, not guaranteed bulk availability or a commercial redistribution license. Raw optical trajectories and medical records are not supplied by these public aggregates.

| Data key | Site / endpoint / required fields | Cost; evidence |
|---|---|---|
| B | NBA Stats `boxscoretraditionalv3`: minutes, points, assists, OREB/DREB, fouls, shooting | Free public box scores; [D01] |
| P | NBA Stats `playbyplayv3`: clock, substitutions, score, fouls, passes only where actually represented; reconstruct stints | Free public events; no raw ball tracking; [D02] |
| T | NBA Stats `leaguedashteamstats`: Base/Advanced, pace, ratings, shooting and rebounding | Free public aggregates; [D03] |
| U | NBA Stats `leaguedashplayerstats`: Base/Advanced, role/location/date filters | Free public aggregates; [D04] |
| V | NBA Stats `leaguedashptstats`: `PtMeasureType=Passing`, `Rebounding`, `Possessions`, `CatchShoot`, `PullUpShot` | Free public aggregates; optical event context needs separate licensing, price unverified; [D05] |
| S | NBA Stats `shotchartdetail`: shot sequence, location, period, clock, make/miss | Free public shots; defender trajectories not included; [D06] |
| N | NBA Official injury-report season page and timestamped report PDFs | Free public reports; [D07] |
| R | NBA Official referee assignments; join P/B by game; Covers referee table for descriptive checks | Free public pages; historical timestamp-safe assignment archive not established; [D08–D09] |
| Q | Local recorded sportsbook quotes via C-PRICE; retain book, time, strike, both prices and settlement | Existing local capture; external historical-odds fee and license unverified, no invented monthly price |
| G | B/P game dates + venue identity; separately validated venue coordinates/time-zone lookup | Free game data; lookup/actual itinerary not verified here. C-TRAVEL is existing proxy, not a newly validated endpoint |
| O | Original STATS/SportVU optical trajectories used by E05/E09 | Commercial/private research access; current cost unknown. V/S are partial public substitutes, not equivalent data |
| A | Exact local replication inputs: `data/raw/bench_side/cdnnba_{season}.tar.xz`, `shotdetail_{season}.tar.xz`, and `espn_YYYYMM.json`; acquired as third-party NBA feed mirrors plus ESPN `apis/site/v2/sports/basketball/nba/scoreboard?dates=YYYYMM&limit=1000` | Free public archive/feed inputs according to L04; direct NBA probes were blocked in that study. Cached paths are confirmed in `models/lab_bench_side/analyze.py::archive` and module-level reads; this run did not independently re-download archives |
| MED | NBA Injury and Illness Database used by E11 | Private audited medical data; public access and commercial cost unavailable. N/B are incomplete proxies |

## Rest, travel, congestion and venue effects

E01 sample: **2,415 games**, **2004–05 and 2005–06**, excluding postseason/openers. Rest means days without a game. Its model estimates changes in **margin**, despite some prose referring loosely to scoring. [E01] E02 is a separate **1999–2000** preliminary conference sample; do not combine its coefficients with E01. [E02]

| Factor | Exact bucket | Quantified effect; sample/years above | Source | Priced? | Data endpoint + cost | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| Rest → margin | 0 days vs 3+ | −1.7719 points; SE 0.8268; p=.0322 | E01, Table 2 | Unknown; M05 tests a narrower fatigue spot | G+B, free | C-REST | Medium |
| Rest → margin | 1 day vs 3+ | −0.1328 points; SE 0.7924; p=.8669 | E01 | Unknown; no exact-bucket price test verified | G+B, free | C-REST | Low for nonzero effect |
| Rest → margin | 2 days vs 3+ | +0.3236 points; SE 0.8516; p=.7040 | E01 | Unknown; no exact-bucket price test verified | G+B, free | C-REST | Low for nonzero effect |
| Rest → win odds | 0 days vs 3+ | OR .75; CI [.53,1.06] | E01 | Unknown; M05 narrower | G+B, free | C-REST | Low |
| Rest → win odds | 1 day vs 3+ | OR 1.02; CI [.73,1.41] | E01 | Unknown; no matching test | G+B, free | C-REST | Low |
| Rest → win odds | 2 days vs 3+ | OR 1.14; CI [.80,1.62] | E01 | Unknown; no matching test | G+B, free | C-REST | Low |
| Equal-rest home advantage | Both teams same rest | +2.93 points; CI [2.46,3.40] | E01 | Unknown for residual; model is not ATS | G+B, free | Home flag C-RATE | Medium |
| Road trip → home margin | Visitor's 1st road game | Reference category | E01, Table 4 | Unknown; no matching test | G+B, free | No trip-order coefficient found | Medium for definition |
| Road trip → home margin | Visitor's 2nd road game | +1.0417 points; SE .5740; p=.06968 | E01 | Unknown; no matching test | G+B, free | No | Low |
| Road trip → home margin | Visitor's 3rd road game | +.1268 points; SE .7254; p=.8612 | E01 | Unknown; no matching test | G+B, free | No | Low |
| Road trip → home margin | Visitor's 4th+ road game | −.07701 points; SE .7180; p=.9146 | E01 | Unknown; no matching test | G+B, free | No | Low |
| Earlier rest estimate | 0 / 1 / 2 vs 3+ days | −2.26 / −1.09 / −.58 margin points; preliminary earlier-season fit, not E01's estimates | E02 | Unknown; not a market test | G+B, free | C-REST, coefficients not installed | Low for transport |
| Rest → home margin | More than 1 calendar day between games vs consecutive days | +1.1 points; 8,495 games, 1987–88 through 1994–95 | E04 | Unknown; spread used as alternative predictor, no betting return | G+B, free | C-REST | Medium historical |
| Rest → visitor margin | Same definition | Visitor improves 1.6 points; same E04 sample | E04 | Unknown; no return test | G+B, free | C-REST | Medium historical |
| Coast-to-coast direction | West→east vs east→west; home team did not travel, equal rest, neither B2B | Visitor +4 points; n=101; p=.07; E04 era | E04 | Unknown; no ROI | G+B, free | C-TRAVEL partial; no full interaction | Low |
| B2B sequence | Away→home | Win rate 54.4%; 2013–2020 B2Bs in different cities; abstract does not give sequence N | E12 | Unknown; outcome is wins, not ATS | G+B, free | C-TRAVEL/C-REST partial | Medium association |
| B2B sequence | Away→away | Win rate 39.2%; same sample | E12 | Unknown; not ATS | G+B, free | C-TRAVEL/C-REST partial | Medium association |
| B2B sequence | Home→away | Win rate 36.8%; same sample | E12 | Unknown; not ATS | G+B, free | C-TRAVEL/C-REST partial | Medium association |
| Return-home travel | Each additional 500 km | Authors report approximately 4% lower likelihood of winning; p=.038. Abstract does not establish a universal 4-pp linear rule | E12 | Unknown; no price test | G+B, free | C-TRAVEL, no sequence coefficient | Low for numeric transport |
| Distance buckets | 0–500 / 501–1,000 / 1,001–1,500 / 1,501+ km | Buckets verified; per-bucket effects not available in inspected abstract: effect size not quantified in sources | E12 | Unknown | G+B, free | Continuous C-TRAVEL only | Low |
| Travel direction | East / west / neutral; exclude away→home sequences | East vs west p=.024; east vs neutral p=.091; effect size not quantified in sources | E12 | Unknown; no price test | G+B, free | C-TRAVEL partial | Low for magnitude |
| Altitude | Denver / Utah, home vs road | No isolated point/prop coefficient verified; altitude did not improve the authors' selected home-advantage diagnosis | E13 | Unknown; no altitude-specific ATS estimate verified | G+T, free; elevation lookup not audited | Research C-ALT | Low for multiplier |

**Interpretation, Medium confidence:** raw sequence win rates mix location and team strength. Do not call the away→home gap a causal travel treatment. E12's remarkably tight abstract confidence intervals are not used as a precision claim. E01's small and nonmonotonic rested-day estimates do not support a steadily increasing rest bonus.

### Congestion by stat type

E03 examines **1,230 regular-season matches in 2016–17**, omits each team's opener, and says KPIs are normalized using possessions. Its “two-day” group actually means **two or more rest days**. Below are the paper's published table means; units are its possession-normalized KPI scale, not individual player-game projections. “Three-point score” is retained verbatim as a variable label because the table/methods mix scoring terminology; do not reinterpret it as made threes. [E03]

| Factor | Exact bucket order | Quantified mean ± SD; order 0 / 1 / 2+ rest days | Source | Priced? | Data endpoint + cost | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| Paint score | 0 / 1 / 2+ | 42.2±9.5 / 43.6±9.6 / 44.6±9.9 | E03, Table 2 | Unknown; no line test | T/P, free | No zone-specific fatigue term | Medium |
| Midrange score | Same | 15.4±7.0 / 15.2±7.2 / 15.3±7.0 | E03 | Unknown; no line test | T/S, free | No | Medium descriptive |
| Three-point score | Same | 28.7±10.5 / 28.9±10.4 / 29.6±10.8 | E03 | Unknown; no line test | T/S, free | No stat-specific fatigue term | Medium |
| Free throws | Same | 17.8±6.1 / 17.9±6.6 / 17.7±6.3 | E03 | Unknown; no line test | B/T, free | History C-RATE only | Medium descriptive |
| OREB | Same | 10.1±3.7 / 10.1±3.8 / 10.2±3.8 | E03 | Unknown; no line test | B/T, free | Possession proxy only C-RATE | Medium descriptive |
| Assists | Same | 21.9±5.2 / 22.7±5.2 / 23.1±5.3 | E03 | Unknown; no line test | B/T, free | Broad C-REST/C-RATE | Medium descriptive |
| Turnovers | Same | 13.1±3.8 / 13.4±3.9 / 13.5±3.6 | E03 | Unknown; no line test | B/T, free | Broad history C-RATE | Medium descriptive |
| DREB | Same | 33.0±5.0 / 33.5±5.4 / 33.4±5.3 | E03 | Unknown; no line test | B/T, free | No separate DREB prop | Medium descriptive |
| Steals | Same | 7.4±2.8 / 7.8±2.9 / 7.8±2.8 | E03 | Unknown; no line test | B/T, free | No dedicated steals fatigue term | Medium descriptive |
| Blocks | Same | 4.4±2.3 / 4.8±2.5 / 4.7±2.6 | E03 | Unknown; no line test | B/T, free | No | Medium descriptive |
| Personal fouls | Same | 20.4±4.3 / 19.7±4.2 / 19.8±4.2 | E03 | Unknown; no line test | B/T, free | No explicit foul-state model | Medium descriptive |

**Conclusion, High confidence:** these are group means, not adjusted causal effects or allocation rules for guards/bigs. The paper's outcome classifiers also use realized match stats, pace and final-margin classes; their classification accuracy is not pregame predictive evidence. Finer starter/bench, quarter, age and usage-tier congestion coefficients: no quantified evidence found here.

## Assist recording: role, dribbles and scorer context

E05's contextual sample is **82,493 potential assists from 1,227 games in 2015–16**. Its potential-assist definition requires a completed pass followed by a **made** field goal within **7 seconds**. Table effects are model probability differences at an average covariate vector, not production multipliers. [E05]

| Factor | Exact bucket | Quantified effect | Source | Priced? | Data endpoint + cost | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| Passer position | PG | +3.76 pp recording probability | E05, Table 3 | Unknown; no assist-price test | O private, cost unknown; V free proxy | C-RATE position only; no attribution model | Medium |
| Passer position | SG | +.59 pp | E05 | Unknown; no price test | O/V, same costs | Same | Medium |
| Passer position | SF | −.28 pp | E05 | Unknown; no price test | O/V, same costs | Same | Medium |
| Passer position | PF | −.33 pp | E05 | Unknown; no price test | O/V, same costs | Same | Medium |
| Passer position | C | −4.01 pp | E05 | Unknown; no price test | O/V, same costs | Same | Medium |
| Shooter dribbles | 0 | .58 recording probability, other covariates fixed | E05, Figure 5 | Unknown; no price test | O private; V partial/free | No | Medium |
| Shooter dribbles | 1 | .48 | E05 | Unknown; no price test | O/V | No | Medium |
| Shooter dribbles | 2 | .38 | E05 | Unknown; no price test | O/V | No | Medium |
| Shooter dribbles | 3 | .29 | E05 | Unknown; no price test | O/V | No | Medium |
| Shooter dribbles | 4 | .22 | E05 | Unknown; no price test | O/V | No | Medium |
| Shooter dribbles | 5 | .16 | E05 | Unknown; no price test | O/V | No | Medium |
| Shooter dribbles | 6 | .11 | E05 | Unknown; no price test | O/V | No | Medium |
| Shooter dribbles | 7 | .08 | E05 | Unknown; no price test | O/V | No | Medium |
| Shooter dribbles | 8 | .05 | E05 | Unknown; no price test | O/V | No | Medium |
| Shooter dribbles | 9 | .04 | E05 | Unknown; no price test | O/V | No | Medium |
| Shooter dribbles | 10 | .02 | E05 | Unknown; no price test | O/V | No | Medium |
| Scorer generosity persistence | Seasons ending 2014→2015 / 2015→2016 / 2014→2016 | Coefficient correlations .887 / .856 / .776 | E05, Table 6 | Unknown; persistence is not a price test | O/B, private/free respectively | No NBA scorer adjustment | Medium |
| Scorer home-bias persistence | Same pairs | .486 / .631 / .460 | E05 | Unknown; no price test | O/B | No | Medium |
| Scorer information ablation | Contextual vs no-scorer model; held-out folds | Misclassification .066 vs .070; mean log likelihood −.176 vs −.182 | E05, Table 5 | Unknown; classification is recorded assist, not prop over/under | O; private/cost unknown | No | Medium |

**Conclusion, High confidence:** model recording separately from shooter conversion. A role effect can reflect omitted pass quality; even the authors retain that caveat. The source does not authorize freezing historical scorer effects into current arena adjustments. Exact arena-by-stat generosity coefficients were plotted rather than tabulated in the inspected material; no chart-read false precision is entered.

## Shooting persistence and reliability

| Factor | Exact bucket | Quantified effect / sample / horizon | Source | Priced? | Data endpoint + cost | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| Player three-point percentage | Same-role historical attempts | Approximately 750 attempts at reported KR-21 reliability .7; seven prior seasons. This is retrospective reliability, explicitly not next-sample forecasting | E06 | Unknown; no line test | S/U, free | C-RATE rate shrinkage; no literal threshold | Medium |
| Player three-point percentage | In-season → rest-of-season | Fitted padding 242 attempts; seasons since 2001, approximately 750,000 player-game rows | E07 | Unknown; no price test | S/U, free | C-RATE shrinks rates; no verified installation of this exact pad | Medium |
| Plus/minus | In-season → rest-of-season | More than 1,000 league-average possessions of shrinkage advocated; same fit framework | E07 | Unknown; no price test | P/T, free | No matching plus/minus padding model | Medium |
| Within-game heat | Each additional prior make, controlling shot difficulty | Authors estimate 1.2% higher next-shot likelihood; over 83,000 shots, 2012–13. Not an across-games multiplier | E09 | Unknown; M02/M07 study team streaks, a different variable | O private/cost unknown; S free incomplete proxy | C-HOT does not implement this | Medium |
| Cornell experimental hot hand | Controlled shots after streaks | NBA transfer excluded; effect size not quantified in sources inspected at full-text level here | E14 | Unknown; not NBA betting | Not NBA endpoint | No | High for exclusion |

### Team-stat reliability by exact statistic

E08 fits early-season versus **same season final totals**, using the **four seasons preceding publication**; exact season labels were not stated in the opened article. Entries are the first game count at which **R² exceeds .5**. This is a reliability/horizon register, not a marginal effect on a prop. All rows: **pricing Unknown, no betting-line test**; public endpoint **T (`leaguedashteamstats`), free**, except proprietary-style shot-quality metrics require additional modeling. Code status below distinguishes broad inputs from exact threshold implementation. [E08]

| Factor | Exact statistic bucket | Quantified games threshold | Source | Priced? | Data endpoint + cost | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| Team-stat reliability | Pace | 4 games | E08 | Unknown; no line test | T, free | C-RATE pace; no exact threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | 3PAr | 4 games | E08 | Unknown; no line test | T, free | Shooting history C-RATE; no threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | FTR | 5 games | E08 | Unknown; no line test | T, free | FGA/FTA history C-RATE; no threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | KOBE shot quality | 5 games | E08 | Unknown; no line test | T free; optical model cost unknown | No | Medium descriptive; Low forecasting |
| Team-stat reliability | AST% | 6 games | E08 | Unknown; no line test | T, free | Assist history C-RATE; no threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | Opponent 3PAr | 7 games | E08 | Unknown; no line test | T, free | No exact attempt-rate model | Medium descriptive; Low forecasting |
| Team-stat reliability | Win% | 8 games | E08 | Unknown; no line test | T, free | Game history models/v2/games/train_eval.py::features; no threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | Net rating | 8 games | E08 | Unknown; no line test | T, free | No matching threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | TOV% | 10 games | E08 | Unknown; no line test | T, free | Turnover history C-RATE; no threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | KOBEdef | 10 games | E08 | Unknown; no line test | T free; optical model cost unknown | No | Medium descriptive; Low forecasting |
| Team-stat reliability | 2PT% | 11 games | E08 | Unknown; no line test | T, free | Shooting history C-RATE; no threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | ORB% | 11 games | E08 | Unknown; no line test | T, free | Possession proxy C-RATE; no threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | KOBE3s | 11 games | E08 | Unknown; no line test | T free; optical model cost unknown | No | Medium descriptive; Low forecasting |
| Team-stat reliability | TS% | 12 games | E08 | Unknown; no line test | T, free | No matching threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | eFG% | 12 games | E08 | Unknown; no line test | T, free | No matching threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | KOBE3sdef | 12 games | E08 | Unknown; no line test | T free; optical model cost unknown | No | Medium descriptive; Low forecasting |
| Team-stat reliability | Offensive rating | 13 games | E08 | Unknown; no line test | T, free | Broad scoring-form game features; no threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | Opponent eFG% | 14 games | E08 | Unknown; no line test | T, free | No matching threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | Opponent FTR | 14 games | E08 | Unknown; no line test | T, free | No matching threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | DRB% | 15 games | E08 | Unknown; no line test | T, free | No separate DREB model | Medium descriptive; Low forecasting |
| Team-stat reliability | REB% | 15 games | E08 | Unknown; no line test | T, free | Total REB history C-RATE; no threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | Opponent TOV% | 15 games | E08 | Unknown; no line test | T, free | No matching threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | FT% | 16 games | E08 | Unknown; no line test | T, free | Shooting history C-RATE; no threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | Defensive rating | 16 games | E08 | Unknown; no line test | T, free | Broad game defense history; no threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | SHAC | 16 games | E08 | Unknown; no line test | T free; optical model cost unknown | No | Medium descriptive; Low forecasting |
| Team-stat reliability | Opponent 2PT% | 18 games | E08 | Unknown; no line test | T, free | No matching threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | SHAC3s | 25 games | E08 | Unknown; no line test | T free; optical model cost unknown | No | Medium descriptive; Low forecasting |
| Team-stat reliability | 3PT% | 26 games | E08 | Unknown; no line test | T, free | Shooting history C-RATE; no threshold | Medium descriptive; Low forecasting |
| Team-stat reliability | SHACdef | 26 games | E08 | Unknown; no line test | T free; optical model cost unknown | No | Medium descriptive; Low forecasting |
| Team-stat reliability | SHAC3sdef | 28 games | E08 | Unknown; no line test | T free; optical model cost unknown | No | Medium descriptive; Low forecasting |
| Team-stat reliability | Opponent 3PT% | 33 games | E08 | Unknown; no line test | T, free | No matching threshold | Medium descriptive; Low forecasting |

**Conclusion, High confidence:** prioritize volume/style information over raw recent shooting conversion, but do not turn these game counts into hard cutoffs. Early and final samples overlap; independent future-game reliability remains unquantified by this article.

## Foul state, pressure and late-game scoring

| Factor | Exact bucket | Quantified effect / sample / era | Source | Priced? | Data endpoint + cost | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| Foul-trouble model | Exactly Q+0 fouls | Forward-lead coefficient −.0400; adjusted t=−1.22; 2006–07 through 2009–10 | E10, Table 4 | Unknown; no line test | P, free | No | Low |
| Foul-trouble model | Exactly Q+1 fouls | −.1554; adjusted t=−1.41; same sample | E10 | Unknown; no line test | P, free | No | Low |
| Foul-trouble model | Exactly Q+2 fouls | −.4113; adjusted t=−.32; same sample | E10 | Unknown; no line test | P, free | No | Low |
| Coach response | Q+1 starter foul; O.J. Mayo | Benched immediately 95% of the time; 2009–10 threshold-foul subsample | E10, Table 2 | Unknown; no prop test | P/B, free | No conditional substitution hazard | Medium historical |
| Coach response | Same; Stephen Jackson | Benched 35%; same subsample | E10 | Unknown; no prop test | P/B, free | No | Medium historical |
| Home free throws | Non-clutch | Home coefficient .0058; approximately +.5 pp; 443 players, 360,452 FTs, 2005–2010 | E15, Table 1 | Unknown; no price test | P/B, free | No pressure coefficient | Medium |
| Home free throws | Moderately clutch vs ordinary home situation | Authors translate fitted interaction to −1 to −2 pp; same sample | E15 | Unknown; no price test | P/B, free | No | Medium |
| Road free throws | Pressure slope | Weighted coefficient .0624; t=1.5761; not statistically established | E15 | Unknown; no price test | P/B, free | No | Low |
| Intentional foul scoring | League-average FT shooter | 76% FT assumption yields about 1.55 expected points vs 1.09 ordinary PPP; 2018–19 reference | E16 | Unknown; no betting test | P/B, free; model assumptions from article | No intentional-foul channel | Medium model illustration |
| Foul decision | Down 8, 1:01 remaining | Fouling recommended if target FT accuracy ≤81%; model, not randomized effect | E16 | Unknown; no live-line test | P/B, free | No | Low for betting |
| Garbage/clutch shooting | Kevin Durant; 2013–14 through article date | Garbage eFG 55.5% on 658 FGA; clutch 58.1% on 841; difference +2.6 pp | E17 | Unknown; no line test | S/P, free | No leverage-adjusted shooting model | Low predictive |
| Garbage/clutch shooting | Kevin Love; same period | Garbage eFG 54.2% on 656 FGA; clutch 51.7% on 629; difference −2.5 pp | E17 | Unknown; no line test | S/P, free | No | Low predictive |
| Garbage/clutch shooting | Carmelo Anthony; same period | Garbage eFG 50.8% on 730 FGA; clutch 50.0% on 831; difference −.8 pp | E17 | Unknown; no line test | S/P, free | No | Low predictive |

E10's coefficients are on the paper's transformed forward-lead scale, not raw win-probability changes or minutes lost. The weak adjusted t-statistics do not justify a strong causal benching rule. Its examined games by season are **1,149 / 1,183 / 1,176 / 1,215**, respectively. [E10] E17 uses its own above/below-average win-probability-impact classification; its “garbage” category is broader than coaches emptying the bench. Selection and shot mix are not controlled by the simple splits. **Confidence: High** for these limitations.

## Referee effects: keep observational and reviewed-call evidence separate

E18 is the **December 2009 draft** corresponding to the later Price–Remer–Stone journal paper, not a claim that draft coefficients equal the final version. The draft reports **28,388 quarter observations across six seasons**; data begin **2002–03**. [E18] Its word “profitable” concerns league demand/revenue incentives, not bettor ROI.

| Factor | Exact bucket | Quantified effect / scope | Source | Priced? | Data endpoint + cost | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| Referee discretionary turnovers | Home favoritism | Draft summarizes bias advantages at approximately 5–10% across its studied bias types; not a home-only exact coefficient | E18 | Unknown; no sportsbook-return test | R+P, free | Rule scaffold `edge_lab/games_rules.py::trigger`; no validated crew adjustment | Medium historical |
| Referee discretionary turnovers | Losing during game | Same 5–10% summarized range; no invented margin bucket | E18 | Unknown; no price test | R+P, free | No live score-state coefficient | Medium historical |
| Referee discretionary turnovers | Down at least 2 games in playoff series | Same summarized range; playoff finding marginal; exact separate effect not extracted | E18 | Unknown; no price test | R+P, free | No | Low |
| Shooting fouls | Home / trailing during game | Draft summarizes 2–5% advantages for these bias types; not a team FTA multiplier | E18 | Unknown; no price test | R+P, free | No | Low for props |
| Attendance interaction | Each additional 1,000 fans | Discretionary-turnover home bias approximately +1%; draft model | E18 | Unknown; no price test | R+P plus attendance lookup, public/free | No | Low for current transfer |
| Reviewed late calls | Within 5 points, last 2 minutes | 113 games / 1,229 calls; no support for foul-call bias. Effect size not quantified in sources as a portable correction | E19 | Unknown; no betting test | R+P plus league reviewed decisions; public/free, historical coverage not audited | No reviewed-call model | Medium null within restricted sample |
| Referee O/U records | Individual official / crew / season | No reproducible, frozen out-of-sample crew-rule ROI verified from Covers; effect size not quantified in sources | D08–D09 | Unknown; descriptive record is not a validated strategy | R+Q, free pages; odds archive cost unknown | Research scaffold only | Low |

**Conclusion, High confidence:** E19 is a different outcome and restricted game state; it does not erase E18's whole-game turnover findings. Neither licenses a universal referee-over adjustment. Crew assignment, pace, teams and book selection must be separated.

## Load management: injury risk is not next-game scoring

E11 uses **1,233 player-seasons / 1,538,917 player-minutes**, **2014–15 through 2022–23**. Injury outcome requires **at least two consecutive games missed**. Reference is no missed rest/load-management games; reported HRs are adjusted observational associations. [E11]

| Factor | Exact bucket | Quantified effect | Source | Priced? | Data endpoint + cost | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| Rest/load-management games missed | 1–2 games | Injury HR 1.24; CI [.92,1.65] | E11 | Unknown; no injury/prop price test | MED private/cost unavailable; N+B free proxy | C-REST is not this exposure | Medium association |
| Same | 3–5 games | HR .91; CI [.39,1.80] | E11 | Unknown; no price test | MED; N+B proxy | No | Medium association |
| Same | 6+ games | HR 2.16; CI [.53,5.78] | E11 | Unknown; no price test | MED; N+B proxy | No | Low precision |

**Conclusion, High confidence:** the confidence intervals do not establish an injury-prevention benefit for these buckets. Nor do they establish that rest causes injuries. Conditioning/selection, treatment indication, and private medical covariates limit causal interpretation. A next-game points, minutes or efficiency coefficient is not supplied.

## Market-pricing tests

These are the verified studies directly addressing lines, prices, or market response. Missing ROI/hit rates remain missing. Totals thresholds are historical nominal score levels, not portable modern pace buckets. Market outcomes must retain pushes and actual side prices; no current profit estimate is imputed.

| Factor / study | Market, exact trigger | ROI / hit rate / line result | Sample / era | Later disappearance / pricing verdict | Confidence |
|---|---|---|---|---|---|
| High totals; Paul–Weinbach–Wilson | NBA full-game totals, upper tail | Abstract reports under hit rates above 52.4% at some thresholds, but no statistically significant rejection of no profitability; exact threshold Ns/ROI unavailable | 1995–96 through 2001–02; inspected abstract and M03 discussion | Later M03/M04 do not reproduce a robust blanket under edge. **Partly** | Medium historical |
| Favorites/streaks; Paul–Weinbach | Large home dogs; fade winning streaks | Abstract reports profitable subsets; effect size not quantified in sources as exact ROI/hit rate | 1995–96 through 2001–02; exact N/strike thresholds not in abstract | M03 documents fading home-dog anomaly; M07 finds era variation. **Partly** | Low for current strategy |
| Totals/favorites replication; Compton–Sigler | Full-game totals and spreads | Totals overall over 49.87%; all-underdog ATS 49.86%; no general edge | 10,325 games, 2000–01 through 2007–08 | Small high-total subsets not significant; big-home-dog finding fades by authors' account. **Yes/Partly**, depending subset | Medium, source table errors below |
| Updated high totals; Moore | Full-game totals, upper tail | Fair-bet null not rejected for high totals; some farther-tail hit rates exceed 52.4%; exact N/ROI unavailable | 2012–13 through 2018–19; abstract only | Explicitly more efficient than M01. **Partly**, no proven profitable rule | Medium |
| Fatigue; Ashman–Bowman–Lambrinos | Home B2B, visitor 1–2 rest days; amplified by home eastward travel 1–2 time zones | Home ATS underperformance reported; effect size not quantified in sources as hit rate/ROI | 19-year study; exact seasons/N unavailable in inspected abstract | No verified modern replication for this exact joint rule. **Partly** historical, current Unknown | Medium finding; Low magnitude |
| Opening vs close; Gandar–Zuber–Dare | NBA totals line revisions | Close more accurate; moves remove opening bias in direction/magnitude; effect size not quantified in sources as RMSE/ROI | Exact N/era not given by inspected abstract | Supports information incorporation by close. **Yes**, historically | Medium |
| Team streaks; Waggoner et al. | Spread and realized margin, winning/losing streaks; 6+ highlighted | Streak effects enter both lines and margins; exact coefficients/ROI not extracted | 34 regular seasons; abstract only | Season-specific heterogeneity; not a universal fade rule. **Partly** | Medium qualitative |
| Overall totals / bettor preference; Buchdahl | Closing full-game totals | 7,553 overs / 7,750 unders / 205 pushes; nonpush over/under 49.4%/50.6%, p=.11; ROI not supplied | 15,508 games across 12 seasons; exact years not established on opened page | No significant overall bias; **Partly** [M09] | Medium descriptive |
| Prop volatility; Riordan | PTS/REB/AST/3PM, book-specific errors | 807,720 lines / 13 books; no executable-rule ROI or factor hit rate demonstrated | Published 2025; season/date coverage not disclosed in readable text | No later independent replication verified. **Unknown**, not proof of unpriced tails | Low |
| Player absence; Dare–Dennis–Paul | Opening and closing NBA game lines with absence | Opening inefficiency corrected at close; slight overreaction insufficient to beat commission; exact ROI unavailable | 1996–97 through 2004–05 in publisher summary; exact N not extracted | **Yes at close**, historical game lines; prop transfer Unknown | Medium |
| News reaction; Unabated | Current prop repricing after availability news | Practitioner reports reaction windows 15–30 seconds, sometimes suspension within 10; no audited hit rate/ROI | Practitioner article dated 2026; no statistical sample | **Partly** evidence of fast reaction, not a factor backtest | Low |
| Local NBA angles | Rest/travel/pace/hot-cold and game rules | No promoted current NBA market edge; pseudo-line residuals are not actual-price profit | See local dated reports; historical game-line alignment missing | **Unknown** pricing; unavailable tests are not rejected bets | High for repo status [L01–L03] |

### Additional total buckets from M09

Same historical sample as M09 in the preceding table; exact calendar years unreported on the opened page. These are closing-line tests, not forecasts trained on score outcomes.

| Factor | Exact bucket | Quantified effect | Source | Priced? | Data endpoint + cost | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| Total-level bias | Closing total >203 | Over 48.8%, under 51.2%; 7,530 games in the bucket before push conditioning; p=.04 | M09 | Partly; no verified net profitable rule | Q+B; mixed-book archive, cost unknown | C-PRICE only | Low for edge |
| Total-level bias | Closing total ≤203 | Over 49.9%, under 50.1%; bucket N not separately supplied in prose | M09 | Partly; no verified profit | Q+B; same costs | C-PRICE only | Low for edge |
| Extreme totals | Closing total >225 | Over hit rate exceeds 50%; exact rate/N not quantified in inspected prose | M09 | Unknown at this bucket; no ROI | Q+B; same costs | No exact rule | Low |

**Conclusion, Medium confidence:** M09 explicitly warns about searching many thresholds and mixing bookmakers. Its directional split is not evidence that the largest totals always favor unders.

### Exact totals threshold inventory from M03

All entries below share **2000–01 through 2007–08**, **Gold Sheet lines**, and the authors' cumulative “point level” presentation. Treat as nested threshold rows as presented, not disjoint ten-point bins. The paper does not justify treating overlapping rows as independent discoveries. `W–L` is over winners versus under winners; percentages are reported, not newly estimated. All rows have **pricing Partly: none rejects a fair bet** in the authors' table; data route **Q + B**, box scores free, historical Gold Sheet price/license unknown; code **C-PRICE, no installed threshold rule**. [M03]

| Factor | Exact total point level | Quantified over W–L; hit rate | Source | Priced? | Data + cost | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| High total | 200 | 1252–1234; 50.36% | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 201 | 1139–1131; 50.18% | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 202 | 1022–1027; 49.88% | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 203 | 919–914; 50.14% | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 204 | 801–796; 50.16% | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 205 | 699–695; 50.14% | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 206 | 621–625; 49.84% | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 207 | 542–547; 49.77% | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 208 | 470–474; 49.79% | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 209 | 415–401; 50.86% | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 210 | Printed counts internally inconsistent; 51.91% reported; exclude counts | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 211 | 321–290; 52.54% | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 212 | 282–246; 53.41% | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 213 | 239–214; 52.76% (printed 52-76) | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 214 | 210–183; 53.43% | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 215 | 186–156; 54.39% | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 216 | 162–136; 54.39% | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 217 | 139–127; 52.26% | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 218 | 114–102; 52.78% | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 219 | 93–88; 51.38% | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |
| High total | 220 | 80–71; 52.98% | M03 Table 2 | Partly; not significant | Q+B; archive cost unknown, B free | C-PRICE only | Low for edge |

**Source integrity, High confidence:** M03 prints an impossible count/percentage combination at the total level flagged above. Its later-period home-underdog row also conflicts with the pooled/early counts and the narrative. That row is excluded rather than silently “corrected.” This lowers confidence in exact table reproduction as a validated betting dataset. These are reported historical results, not independently audited returns.

### Exact spread buckets from M03

Same data, pricing and cost context as the preceding table. Rows are pooled over **2000–01 through 2007–08**, unless labeled otherwise. [M03]

| Factor | Exact bucket | Quantified result | Source | Priced? | Data + cost | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| Large underdogs | +10 points or more, any location | 689 ATS wins; 52.08% | M03 Table 4 | Partly; no established profit | Q+B; historical fee unknown | C-PRICE only | Low for edge |
| Large home dogs | +10 or more, home | 50 ATS wins; 59.52%; pooled no-profit test not significant | M03 | Partly; era sensitive | Q+B; historical fee unknown | No exact installed rule | Low |
| Large home dogs, earlier period | Same, 2000–01 through 2003–04 | 25 ATS wins; 69.44%; authors' profitable early subset | M03 | Partly; later fades in narrative | Q+B; historical fee unknown | No exact installed rule | Low |
| Large road dogs | +10 or more, away | 639 ATS wins; 51.57% | M03 | Partly; no established profit | Q+B; historical fee unknown | No exact installed rule | Low |

### Prop volatility by book: descriptive errors, not returns

M08's metric is its own **coefficient of variation of errors**, not an outcome distribution SD, edge, or ROI. Exact per-cell sample counts and years were not published in the readable text. Pricing is **Unknown** for every row; no wager rule tested. [M08]

| Factor | Exact book/stat bucket | Quantified diagnostic | Source | Priced? | Data endpoint + cost | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| Relative error volatility | BetMGM assists | CV approximately .842 | M08 | Unknown; no ROI | Q+B; odds cost unknown, B free | No book-specific CV rule | Low |
| Relative error volatility | Hard Rock points | CV approximately .801; reported average difference greater than 5 points | M08 | Unknown; “difference” not verified signed bias | Q+B, same costs | No | Low |
| Relative error volatility | FanDuel / BetRivers / BetMGM / Bally rebounds | CV range .807–.813; per-book values not assigned in text | M08 | Unknown; no ROI | Q+B, same costs | No | Low |

**Conclusion, High confidence:** lack of correlation between vig and player volatility does not by itself show mispricing. Correctly priced distributions can have the same margin and very different dispersion. A profitable tails claim needs observed ladder probabilities and executable quotes.

## Arena / half orientation: local quantified follow-up

This is **local project evidence**, not a new external peer-reviewed estimate. Define D as regulation second-half total minus first-half total; each effect is D(home-right-first) minus D(home-left-first). Feed left/right is not a verified bench label or building compass direction. Training **2022–23**, test **2023–24**; **1,230 games per season**. All reported eligible-venue estimates below come from L04. Pricing **Unknown**, because matched historical half-lines are unavailable; data source **A (exact cached mirror archives and ESPN venue joins), free public inputs**; code **Research C-HALF**. [L04]

| Factor | Exact bucket | Quantified effect | Source | Priced? | Data + cost | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| Pooled total-half profile | Eligible arenas, orientation contrast | Train −5.351 points; test −5.413; test MSE improvement 1.81% | L04 | Unknown; no half-line returns | A, free cached inputs | C-HALF research | Low causal; Medium association |
| Physical end points | Right minus left per team-half | Train +.165; test −.520 points | L04 | Unknown | A, free cached inputs | C-HALF research | Low; failed transport |
| Physical end FG% | Same | Train +.098 pp; test −.498 pp | L04 | Unknown | A, free cached inputs | C-HALF research | Low; failed transport |
| Physical end 3P% | Same | Train +.117 pp; test −.073 pp | L04 | Unknown | A, free cached inputs | C-HALF research | Low; failed transport |

The arena inventory reproduces all eligible rows rather than selecting winners. `N` is train/test games; values are train/test D contrasts in points. All confidence labels are **Low for a causal bench or betting effect**, even if local screening retained the association. [L04]

| Factor | Exact arena bucket | N; quantified train/test points | Source | Priced? | Data + cost | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| Half orientation | American Airlines Center | 41/41; -20.57 / -13.89 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; retained observational |
| Half orientation | Ball Arena | 41/41; -6.98 / -21.42 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; rejected |
| Half orientation | Barclays Center | 41/41; -19.41 / -12.55 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; retained observational |
| Half orientation | Capital One Arena | 41/41; -2.70 / -7.50 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; rejected |
| Half orientation | Chase Center | 41/41; -18.49 / -10.85 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; retained observational |
| Half orientation | Delta Center | 41/41; -5.04 / -20.02 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; rejected |
| Half orientation | FedExForum | 41/41; +19.66 / +6.87 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; rejected |
| Half orientation | Fiserv Forum | 41/41; +10.16 / +8.13 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; rejected |
| Half orientation | Frost Bank Center | 37/39; -11.08 / -8.03 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; rejected |
| Half orientation | Gainbridge Fieldhouse | 41/41; -5.52 / -15.77 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; rejected |
| Half orientation | Golden 1 Center | 41/41; +4.49 / +8.76 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; rejected |
| Half orientation | Kaseya Center | 41/41; +16.88 / +15.48 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; retained observational |
| Half orientation | Kia Center | 41/40; +14.30 / +13.80 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; retained observational |
| Half orientation | Little Caesars Arena | 40/40; -0.65 / -4.28 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; rejected |
| Half orientation | Madison Square Garden | 41/41; -15.96 / -21.00 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; retained observational |
| Half orientation | Moda Center | 41/41; -10.78 / -3.88 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; rejected |
| Half orientation | Mortgage Matchup Center | 41/41; -23.54 / -4.04 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; rejected |
| Half orientation | Paycom Center | 41/41; +12.66 / +15.24 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; rejected |
| Half orientation | Rocket Arena | 41/40; -24.02 / -13.20 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; retained observational |
| Half orientation | Scotiabank Arena | 41/41; -18.69 / -11.01 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; retained observational |
| Half orientation | Smoothie King Center | 41/40; -13.28 / -11.85 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; retained observational |
| Half orientation | Spectrum Center | 41/41; -9.76 / -17.47 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; rejected |
| Half orientation | State Farm Arena | 41/41; -6.20 / -14.31 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; rejected |
| Half orientation | TD Garden | 41/41; -10.61 / -7.65 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; retained observational |
| Half orientation | Target Center | 41/41; +8.89 / +16.02 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; rejected |
| Half orientation | Toyota Center (Houston) | 41/41; -14.60 / -12.66 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; retained observational |
| Half orientation | United Center | 41/41; +12.78 / +7.99 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; rejected |
| Half orientation | crypto.com Arena | 82/82; -5.81 / -8.64 | L04 | Unknown; no matched half-lines | A, free cached inputs | C-HALF research | Low causal; rejected |

**Conclusion, High confidence:** these estimates can motivate a fresh, preregistered half-market study only after venue orientation and decision-time availability are verified. They do not establish an optical basket advantage, coach proximity mechanism, or full-game scoring shift. The podcast's alleged historical earnings are excluded.

## Unverified leads (excluded)

“Excluded” below means excluded as a transferable quantified effect or betting rule; some underlying papers are verified and catalogued for traceability.

| Lead | What verification established / why excluded |
|---|---|
| FiveThirtyEight fatigue, travel, altitude Elo constants | Live search returned historical methodology excerpts, but opening the methodology redirected to unrelated ABC politics. No intact methodology/archive was verified. Remembered constants are not entered as resolved-source coefficients. An Elo setting would still be a model calibration, not a causal points/prop effect. |
| Entine–Small remembered coefficient | Resolved through author manuscript E01 and separate preliminary poster E02; only sample-specific estimates retained. Later papers' loose paraphrases must not replace the original tables. |
| Huyghe travel paper as PLOS ONE | Verified publication is a narrative review in *Sports*; PubMed abstract opened [E20]. No new coefficient is attributed to the review. Original travel estimates are E04/E12. |
| Roy–Forest time-zone × evening buckets | Publisher summary opened [E21]; direction finding verified, exact NBA bucket percentages/sample splits unavailable. No quantified evidence found at requested day/evening × direction × zone granularity. |
| Esteves congestion coefficients | Search identified title/authors and rest design; PubMed page returned an empty disclosure shell and publisher fetch timed out. No numerical coefficient copied from secondary memory. E03 is separate work, not Esteves. |
| Charest as Sleep Health | Quantified B2B paper verified in *Journal of Clinical Sleep Medicine* [E12]. A different schedule paper must not be silently merged with it. |
| Price–Remer–Stone as AEJ Applied | Verified final venue is *Journal of Economics & Management Strategy*. E18 explicitly labels draft estimates; no bettor-profit interpretation. |
| Scorecasting referee / foul-trouble claims | Search found summaries and secondary citations, but no independently verified exact NBA coefficient with denominator and design beyond the original studies retained here. |
| Miller–Sanjurjo large shooting effect | Bibliographic/abstract page opened [E14]; experimental/non-NBA estimates cannot become NBA game-prop multipliers. Full-text mirror access failed. |
| Goldman–Rao “Live by the Three” | Search located risk-choice paper; no full primary text with a verified score/time bucket table was retrieved. No quantitative attempt-rate correction entered. E15 covers the separate pressure paper. |
| van Bommel / Ehrlich “quarter+1” | No matching attributed quantified study verified. Actual primary Q+1 paper located is Maymin–Maymin–Shen [E10]. |
| Maymin acceleration | Official Sloan abstract opened [E22]; play classification/tracking study, not a verified fatigue/prop response coefficient. |
| Cleaning the Glass exact garbage-time thresholds | Secondary pages quote definitions but differ on boundary wording; current primary definition not verified. Definitions are filters, not effect estimates. No removal percentage or player-minutes loss invented. |
| Ryan Davis | Search located RAPM discussion, not a specific verified rest/usage/stabilization coefficient. No quantified evidence found for the unspecific lead. |
| Covers / RefMetrics official-specific O/U rules | Covers page resolves [D09]. No frozen historical crew-rule ROI, precise era, same-book close, and independent later test verified. RefMetrics lead remains unverified. |
| Sam Parr / Shaan Puri bench-side halftime anecdote | Local investigation L04 already separates the alleged mechanism from measurable arena/orientation associations. No verified wager ledger/ROI; no earnings number carried forward. |
| Taylor–Trogdon tanking; Price et al. intentional losing | Taylor–Trogdon publisher abstract opened [E23]; incentive response exists qualitatively, but exact portable margin, minutes, player-stat, or ATS effect unavailable. No current lottery-era transfer. Price lead not numerically verified. |
| Pace vs totals overreaction | No verified primary factor-specific rule with frozen pace buckets, executable closes and independent profit found. Narsu's pace reliability is not a market inefficiency. |
| Peer-reviewed / arXiv / SSRN recent NBA prop-efficiency studies | Searches returned practitioner articles, repositories, game moneyline papers and unsupported performance claims. No verified academic factor-specific prop ROI study identified. M08 retained only as descriptive practitioner evidence. |
| DvP, drop/switch, vacated creation/rebounding, usage tiers, blowout minutes | No new portable coefficients by exact role/threshold verified. Existing first-pass decomposition remains; local failed/untestable work L01–L03 is not overwritten. |

## Implications for our app

| Priority / conclusion | Quantified scale versus noise or line | Plausibly unpriced? | Confidence |
|---|---|---|---|
| Encode rest correctly and avoid double counting | E01 B2B margin shift −1.7719 points is material but smaller than ordinary game noise; the earlier E02 model RMSE is 11.39 points. These are different eras/models and are not a standardized pooled estimate. [E01–E02] | Historical narrow fatigue anomaly M05 warrants research, not a blanket fade. Current residual unknown. | Medium |
| Separate rate/role information from hot shooting | Player shooting shrinkage requires substantial attempts; fast team-style thresholds and slow opponent-shooting thresholds come from overlapping-sample reliability, not future-game proof. [E06–E08] | Residual role/news mistakes are plausible; generic recent streak rules lack robust transport. | Medium |
| Treat assist recording as a separate layer | PG/C conditional attribution differences and dribble gradients are large on the recording-probability scale [E05]. They are not assist-count shifts until passed through opportunity and made-shot distributions. | Venue/scorer effects could matter for assist props, but no verified contemporary price residual. | Medium performance; Low edge |
| Keep injury-return and availability scenarios explicit | E11 HR intervals are broad and measure injury, not scoring. Unabated's scenario example changes Gafford from 11.43 to 12.4 projected points while leaving 23.5 minutes fixed [M10]; that is an illustrative provider forecast, not an observed causal effect. | Timestamped news and contemporaneous quote lag are plausible; capture with C-PRICE. No profit established. | Medium research priority |
| Do not deploy the arena-half anomaly | Local test orientation contrast −5.413 points can be compared with local baseline half-total RMSE approximately 12.84 and 12.86 points, derived as square roots of MSE 164.770 and 165.481. These are scoring-model errors, not closing-line residual SDs. [L04; arithmetic derived] | Unknown: bench mapping, contemporaneous orientation and actual half-lines missing. | High for withholding deployment |
| Benchmark at actual prices | A $110 stake to win $100 needs 52.38% wins absent pushes, from the payout arithmetic discussed by M03. A mean shift matters only through the full outcome distribution at the specific strike and price. [M03; arithmetic] | Only a positive residual after vig and feasible execution is an edge. | High |

There is **no defensible universal “typical NBA prop line SD”** in the verified sources. Estimate predictive outcome SD by player, stat and role; separately estimate uncertainty in the mean. The historical game-margin RMSE, possession-normalized group SDs, and Riordan error CVs are different objects. Do not compare them as if they were the same scale. **Confidence: High.**

The best next research targets are assist opportunity/recording context and timestamped availability scenarios. Rest and travel already exist in the feature stack; adding remembered constants would mostly duplicate information. Every proposed factor must improve a frozen model-plus-market residual test at the same strike, actual price and decision time before promotion. The local negative and projection results remain binding evidence about what has and has not been established. [L01–L03] **Confidence: High for process; Low for any claimed new profit.**

## Sources

External URLs below were opened live or fetched successfully. A readable abstract is explicitly labeled; a search snippet alone is not full-text verification. Failed/redirected lead URLs are deliberately not listed as verified sources. Multiple URLs within a row are verification of the same work and do not inflate the work count. Local citations have repository paths, not invented public URLs.

| ID | Author(s), year, title, venue, URL | Verification note |
|---|---|---|
| E01 | Oliver A. Entine and Dylan S. Small (2007 manuscript; published 2008), *The Role of Rest in the NBA Home-Court Advantage*, Journal of Quantitative Analysis in Sports. https://faculty.wharton.upenn.edu/wp-content/uploads/2012/04/Nba.pdf ; publication record https://ideas.repec.org/a/bpj/jqsprt/v4y2008i2n6.html | Opened full author manuscript and bibliographic record; coefficients attributed to manuscript tables, not assumed identical to inaccessible typeset version. |
| E02 | Oliver Entine and Dylan Small (2007), *How Much of the NBA Home Court Advantage Is Explained by Rest?*, New England Symposium on Statistics in Sports. https://www.nessis.org/nessis07/Dylan_Small.pdf | Opened full slides; preliminary earlier-season sample. |
| E03 | Jianzhe Yang, Chao Wu, Changjing Zhou, Shaoliang Zhang, Anthony S. Leicht and Miguel-Ángel Gómez (2021), *Influence of Match Congestion on Performances in the National Basketball Association*, Frontiers in Psychology. https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2021.630769/full | Opened full methods and tables; normalized KPI terminology preserved. |
| E04 | Kyle Steenland and James A. Deddens (1997), *Effect of Travel and Rest on Performance of Professional Basketball Players*, Sleep. https://stacks.cdc.gov/view/cdc/196685/cdc_196685_DS1.pdf | Opened full CDC-hosted paper; calendar spacing distinguished from rest days. |
| E05 | Matthew van Bommel and Luke Bornn (2017), *Adjusting for scorekeeper bias in NBA box scores*, Data Mining and Knowledge Discovery. https://www.lukebornn.com/papers/vanbommel_dmkd_2017.pdf | Opened full PDF; Tables 3/5/6 and labeled Figure 5 values. |
| E06 | Darryl Blackport (2014), *How Long Does It Take For Three Point Shooting To Stabilize?*, Nylon Calculus / FanSided. https://fansided.com/2014/08/29/long-take-three-point-shooting-stabilize/ | Opened full article; retrospective limitation retained. |
| E07 | Kostya Medvedovsky (2020), *NBA Stabilization Rates and the Padding Approach*, author's blog. https://kmedved.com/2020/08/06/nba-stabilization-rates-and-the-padding-approach/ | Opened full article; numerical prose used, no unread image values invented. |
| E08 | Krishna Narsu (2017), *Nylon Calculus: When can we trust a team's stats?*, FanSided. https://fansided.com/2017/12/21/nylon-calculus-team-stats-noise-stabilization-thunder/ | Opened full table and methodology; all listed metrics retained with overlapping-sample caveat. |
| E09 | Andrew Bocskocsky, John Ezekowitz and Carolyn Stein (2014), *Heat Check: New Evidence on the Hot Hand in Basketball*, working paper / Sloan-related research. https://carolynstein.github.io/files/papers/hot_hand.pdf | Opened full author PDF; its abstract's percentage wording retained. |
| E10 | Allan Maymin, Philip Maymin and Eugene Shen (2012), *How Much Trouble is Early Foul Trouble? Strategically Idling Resources in the NBA*, International Journal of Sport Finance. https://philipmaymin.com/papers/Maymin%20Maymin%20and%20Shen%20-%20Early%20Foul%20Trouble%20-%20IJSF%202012.pdf | Opened full paper; adjusted t-statistics and transformed coefficient scale preserved. |
| E11 | Mackenzie M. Herzog, Alexandra Brink, Rahul Gondalia, John P. DiFiori and Christina D. Mack (2026), *The Relationship Between Games Missed for Rest or Load Management and Injury in the National Basketball Association, 2014–15 Through 2022–23*, Sports Medicine. https://pmc.ncbi.nlm.nih.gov/articles/PMC13499730/ | Opened full article; private medical-data and observational limits retained. |
| E12 | Jonathan Charest, Charles H. Samuels, Celyne H. Bastien, Doug Lawson and Michael A. Grandner (2021), *Impacts of travel distance and travel direction on back-to-back games in the National Basketball Association*, Journal of Clinical Sleep Medicine. https://pubmed.ncbi.nlm.nih.gov/34170248/ | Opened (abstract only); PMC challenge prevented full-table reading. |
| E13 | Austin R. Harris and Paul J. Roebber (2019), *NBA team home advantage: Identifying key factors using an artificial neural network*, PLOS ONE. https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0220630 | Opened full article; first-pass author name corrected to Austin. |
| E14 | Joshua B. Miller and Adam Sanjurjo (2018; arXiv posting 2019), *Surprised by the Hot Hand Fallacy? A Truth in the Law of Small Numbers*, Econometrica / arXiv. https://arxiv.org/abs/1902.01265 | Opened (abstract only); numeric experimental estimates excluded. |
| E15 | Matt Goldman and Justin M. Rao (2012), *Effort vs. Concentration: The Asymmetric Impact of Pressure on NBA Performance*, MIT Sloan Sports Analytics Conference. https://assets-global.website-files.com/5f1af76ed86d6771ad48324b/655553752b90bfcd293461d1_SSAC12%20-%2016-Goldman_Rao_Sloan2012_updated.pdf | Opened full paper, Table 1 and interpretation. |
| E16 | Mike Beuoy (2019), *The Hackulator: A Win Probability Based Guide for When to Foul*, inpredictable. https://www.inpredictable.com/2019/04/the-hackulator-win-probability-based.html | Opened full article; model inputs/results, not causal experiment. |
| E17 | Mike Beuoy (2014), *Shooting Performance – Clutch vs. Garbage Time*, inpredictable. https://www.inpredictable.com/2014/04/shooting-performance-clutch-vs-garbage.html | Opened full article; descriptive dated player splits. |
| E18 | Joseph Price, Marc Remer and Daniel F. Stone (2009 draft; journal article 2012), *Sub-Perfect Game: Profitable Biases of NBA Referees*, working paper / Journal of Economics & Management Strategy. https://scispace.com/pdf/subperfect-game-profitable-biases-of-nba-referees-2ca0d0xhgq.pdf ; final bibliographic page https://onlinelibrary.wiley.com/doi/abs/10.1111/j.1530-9134.2011.00325.x | Opened full draft and final abstract; no assertion that draft magnitudes equal final-version coefficients. |
| E19 | Christian Deutscher (2015), *No referee bias in the NBA: New evidence with leagues' assessment data*, Journal of Sports Analytics. https://journals.sagepub.com/doi/pdf/10.3233/JSA-150012?download=true | Opened full PDF; restricted close-game sample, no betting return. |
| E20 | Thomas Huyghe, Aaron T. Scanlan, Vincent J. Dalbo and Julio Calleja-González (2018), *The Negative Influence of Air Travel on Health and Performance in the National Basketball Association: A Narrative Review*, Sports. https://pubmed.ncbi.nlm.nih.gov/30200212/ | Opened (abstract only); lead correction only. |
| E21 | Jonathan Roy and Geneviève Forest (2018 issue; online 2017), *Greater circadian disadvantage during evening games for the National Basketball Association (NBA), National Hockey League (NHL) and National Football League (NFL) teams travelling westward*, Journal of Sleep Research. https://onlinelibrary.wiley.com/doi/10.1111/jsr.12565 | Opened (summary/abstract only); numerical bucket estimates excluded. |
| E22 | Philip Maymin (2013), *Acceleration in the NBA: Towards an Algorithmic Taxonomy of Basketball Plays*, MIT Sloan Sports Analytics Conference. https://www.sloansportsconference.com/research-papers/acceleration-in-the-nba | Opened official abstract page; no prop-effect claim. |
| E23 | Beck A. Taylor and Justin G. Trogdon (2002), *Losing to Win: Tournament Incentives in the National Basketball Association*, Journal of Labor Economics. https://www.journals.uchicago.edu/doi/full/10.1086/323930 | Opened (abstract only); numerical tanking coefficient excluded. |
| M01 | Rodney J. Paul, Andrew P. Weinbach and Mark Wilson (2004), *Efficient markets, fair bets, and profitability in NBA totals 1995–96 to 2001–02*, Quarterly Review of Economics and Finance. https://ideas.repec.org/a/eee/quaeco/v44y2004i4p624-632.html | Opened bibliographic record (abstract only via live publisher search summary); abstract available in live publisher search summary only, publisher full fetch blocked. Numerical interpretation also supported by full M03 discussion; not full-text access to M01. |
| M02 | Rodney J. Paul and Andrew P. Weinbach (2005), *Bettor Misperceptions in the NBA: The Overbetting of Large Favorites and the “Hot Hand”*, Journal of Sports Economics. https://journals.sagepub.com/doi/abs/10.1177/1527002504266861 | Opened (abstract only). |
| M03 | William Compton and Kevin Sigler (2012), *NBA Gambling Inefficiencies: A Second Look*, The Sport Journal. https://thesportjournal.org/article/nba-gambling-inefficiencies-a-second-look/ | Opened full article and tables; internal inconsistencies explicitly flagged. |
| M04 | Evan Moore (2021), *A comment on Paul, Weinbach, and Wilson's (2004) “Efficient markets, fair bets, and profitability in NBA totals 1995–96 to 2001–02”*, Quarterly Review of Economics and Finance. https://ideas.repec.org/a/eee/quaeco/v82y2021icp26-29.html | Opened (abstract only); publisher direct fetch blocked. |
| M05 | Thomas Ashman, R. Alan Bowman and James Lambrinos (2010), *The Role of Fatigue in NBA Wagering Markets: The Surprising “Home Disadvantage Situation”*, Journal of Sports Economics. https://ecscholar.eckerd.edu/esploro/outputs/journalArticle/The-Role-of-Fatigue-in-NBA/992681023306111 | Opened (abstract only); no ROI or exact season span invented. |
| M06 | John M. Gandar, Richard A. Zuber and William H. Dare (2000), *The Search for Informed Traders in the Totals Betting Market for National Basketball Association Games*, Journal of Sports Economics. https://ideas.repec.org/a/sae/jospec/v1y2000i2p177-186.html | Opened (abstract only); author is Dare, not Lamb for this paper. |
| M07 | Benjamin Waggoner, Daniel Wines, Brian P. Soebbing, Chad S. Seifried and Jean Michael Martinez (2014), *“Hot Hand” in the National Basketball Association Point Spread Betting Market: A 34-Year Analysis*, International Journal of Financial Studies. https://repository.lsu.edu/kinesiology_pubs/326/ | Opened (abstract only); publisher/mirror access failed; no coefficients fabricated. |
| M08 | Jonathan Riordan (2025), *Analyzing Volatility and the Efficiency of Sportsbooks*, Medium. https://medium.com/@jriordan1/analyzing-volatility-and-the-efficiency-of-sportsbooks-725b1e958575 | Opened full readable article; unaudited practitioner dataset; no betting-rule profit proof. |
| M09 | Joseph Buchdahl (n.d.; article date not established), *Is there bias in the NBA Total Points betting market?*, Pinnacle article republished by Sports Trading Network. https://www.sportstradingnetwork.com/article/is-there-bias-in-the-nba-total-points-betting-market/ | Opened full page; overall totals test in the market-pricing table. |
| M10 | Unabated editorial team, with Justin Phan, John Raudebaugh and Stephen Byron Keech (2026 page date), *Fine Tune Your NBA Prop Betting Strategy Using Unabated NBA*, Unabated. https://unabated.com/post/fine-tune-your-nba-prop-betting-strategy-using-unabated-nba | Opened full article; provider scenario and reaction-window claims, not audited profit. |
| D01 | nba_api contributors (n.d.), *BoxScoreTraditionalV3*, endpoint documentation, GitHub. https://raw.githubusercontent.com/swar/nba_api/master/docs/nba_api/stats/endpoints/boxscoretraditionalv3.md | HTTP success; document read. |
| D02 | nba_api contributors (n.d.), *PlayByPlayV3*, endpoint documentation, GitHub. https://raw.githubusercontent.com/swar/nba_api/master/docs/nba_api/stats/endpoints/playbyplayv3.md | HTTP success; document read. |
| D03 | nba_api contributors (n.d.), *LeagueDashTeamStats*, endpoint documentation, GitHub. https://raw.githubusercontent.com/swar/nba_api/master/docs/nba_api/stats/endpoints/leaguedashteamstats.md | HTTP success; document read. |
| D04 | nba_api contributors (n.d.), *LeagueDashPlayerStats*, endpoint documentation, GitHub. https://raw.githubusercontent.com/swar/nba_api/master/docs/nba_api/stats/endpoints/leaguedashplayerstats.md | HTTP success; document read. |
| D05 | nba_api contributors (n.d.), *LeagueDashPtStats*, endpoint documentation, GitHub. https://raw.githubusercontent.com/swar/nba_api/master/docs/nba_api/stats/endpoints/leaguedashptstats.md | HTTP success; document read. |
| D06 | nba_api contributors (n.d.), *ShotChartDetail*, endpoint documentation, GitHub. https://raw.githubusercontent.com/swar/nba_api/master/docs/nba_api/stats/endpoints/shotchartdetail.md | HTTP success; document read. |
| D07 | NBA (2026), *NBA Injury Report: 2026–27 Season*, NBA Official. https://official.nba.com/nba-injury-report-2026-27-season/ | Opened official report page. |
| D08 | NBA (2026 live page), *Referee Assignments*, NBA Official. https://official.nba.com/referee-assignments/ | Opened official assignments. |
| D09 | Covers staff (n.d.; live season-dependent page), *NBA Referees Betting Stats and Records*, Covers. https://www.covers.com/sport/basketball/nba/referees/statistics | Opened; no fixed historical backtest inferred. |
| L01 | Project research team (2026), *Papers Review*, *Strategy Conclusions*, *Negative Results*, repository. `research/PAPERS_REVIEW.md`; `research/STRATEGY_CONCLUSIONS.md`; `research/NEGATIVE_RESULTS.md` | Read/targeted searches; prior review claims rechecked externally where retained. No public URL. |
| L02 | Project research team (2026), *Edge Lab hypotheses and results*, repository. `research/edge_lab/HYPOTHESES*.md`; `research/edge_lab/RESULTS*.md` | Read relevant NBA definitions/results and availability caveats; no rerun. No public URL. |
| L03 | Project research team (2026), *Projection Results*, repository. `research/projection/RESULTS.md` | Read opportunity decomposition and non-blind/selection limitations. No public URL. |
| L04 | Project research team (2026), *NBA bench-side clue: results* and *Source Investigation*, repository. `research/bench_side/RESULTS.md`; `research/bench_side/SOURCE.md` | Read local full report; exact arena table reused, no independent replication. No public URL. |

Verified external works/pages: **42** (effect/lead works E01–E23, market works M01–M10, data documents D01–D09); local reports excluded from this count. Verification quality varies as labeled; abstract-only does not mean numerical full-text verification.
