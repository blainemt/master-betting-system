# NFL effect-size register: quantified evidence and market tests

Research date: 2026-10-21. This deepening pass supplements, and does not change, `research/library/FACTORS_NFL.md`. Only this file was written. No app code, model output, or git state was changed.

**High confidence:** an effect on football performance is not an effect on betting profit. The strongest additional evidence here is the direct comparison of rest benefits with sportsbook adjustments [E01], the positional and temporal decomposition of pressure [E07], and the price-conditioned prop tables recovered from the original PFF chart images [P01–P06]. **Medium confidence:** opportunity deserves more modeling effort than narrow efficiency splits. **Low confidence:** any listed historical rule remains profitable at today's executable prices.

## How to read the register

Numbers are published estimates, unless explicitly labeled arithmetic derived from a cited table. Correlation is not a yards multiplier; fantasy-point prediction is not prop-line prediction; injury incidence is not an expected yardage haircut; descriptive splits are not causal effects. Each citation ID resolves to author, year, title, venue, URL, and access status in Sources. `n.r.` means the source did not report the particular sample count, years, interval, price, or endpoint; it is not permission to infer it.

**Market labels:** Yes = factor demonstrably incorporated or contractually priced; Partly = measured adjustment or historical residual inefficiency; Unknown = no verified factor-specific price test. No = demonstrated omission. None of the generic football correlations justifies No. Confidence grades assess the evidence and transportability, not confidence in a wager.

**Important source defects.** The modern wind vendor's QB table contains a seasonal-count reconciliation problem and an incorrect thin-sample sentence; its estimates are retained only as **Low-confidence reported observations**, never validated coefficients [E03]. The older weather paper's prose overstates some significance relative to its own tables; use the printed table probabilities [E02]. PFF prop charts have different counts across adjacent panels and do not fully document stake convention or quote selection [P00–P06]. These defects are not silently repaired.

## Data and code keys used in every table

Keys are exact acquisition/code specifications, not links to unstated assumptions. The corresponding key expands wherever it appears in a row. Costs refer to downloading the public data; licensed underlying charting is separate.

| Data key | Exact site / endpoint / loader and cost | Constraint |
|---|---|---|
| G | `nflreadr::load_schedules(seasons)`; free [D03] | Rest, roof, venue, surface, referee, final scores, spread and total. Historical closing values have no independently verified decision-time provenance in our archive. |
| W | NWS `/points/{latitude},{longitude}` then returned `forecastHourly` / `forecastGridData`; free [D10]. Historical weather: Open-Meteo `archive-api.open-meteo.com/v1/archive` with `hourly=temperature_2m,precipitation,wind_speed_10m,wind_direction_10m,wind_gusts_10m`; free noncommercial access, commercial subscription price not verified [D11–D12] | Reanalysis is realized weather, not the forecast visible to bettors. Archive issued forecasts, roof decision and fetch time separately. |
| B | `nflreadr::load_pbp(seasons)`; free [D01] | Aggregate QB, team, down/distance, score, clock, target depth, plays and penalties from earlier games. |
| S | `nflreadr::load_player_stats(seasons, summary_level="week")`; free [D02] | Receiving/rushing/passing counts, shares and air yards. No measured player-route denominator. |
| C | PFF Premium Stats (`premium.pff.com/nfl/teams`) / licensed charting; paid, bulk-access $/month not verified [E07–E09, P00] | Source pages advertise PFF+ at **$9.99/month** [P00]; this is not a verified price or entitlement for a route/coverage data feed. |
| F | `nflreadr::load_participation(seasons, include_pbp=TRUE)` and `load_ftn_charting(seasons)`; free [D04–D05] | Participation released after postseason; free FTN subset is play charting, not complete receiver routes. Do not substitute it for C. |
| N | `nflreadr::load_nextgen_stats(stat_type="passing" / "receiving" / "rushing")`; free [D09] | Public weekly aggregates, not all tracking, ESPN receiver scores or pressure-to-sack charting. |
| A | `nflreadr::load_pfr_advstats(stat_type="pass", summary_level="week")`; free [D06] | Pressure/sack proxy; not ESPN PBWR/PRWR or PFF assignment data. |
| I | `nflreadr::load_injuries(seasons)`; free [D08]; original studies' medical surveillance/gamebooks | Public reports are not the proprietary injury-surveillance denominator. No public endpoint/cost for the latter verified. |
| O | `nflreadr::load_officials(seasons)`; free [D07]; `nflpenalties.com` public crew tables, no stable bulk endpoint/fee verified [D13] | Capture assignment before the quote; a postgame referee field does not prove pregame availability. |
| Q | Timestamped paired sportsbook quotes at identical player/game/market/strike via existing recorder | Historical article's exact book export endpoint and cost n.r.; our provider cost not re-verified. No comprehensive free prop-price archive claimed. |
| R | ESPN receiver analytics open/catch/YAC scores, as used by Hoopes [E10, E12] | Public score displays; no stable documented bulk endpoint or commercial-feed $/month verified. Do not manufacture an API. |

| Code key | Grepped path / function; what actually exists |
|---|---|
| K-W | `models/v2/nfl/core.py::build`: prior-game `prior_wind`, `prior_temp`, current venue `dome`. **No current forecast effect.** `edge_lab/games_rules.py` weather branch requires `pregame_weather_verified` and otherwise abstains. |
| K-G | `models/v2/nfl/core.py::build`: home, rest, total, implied total; `models/projection_v4/panels.py::raw/lag_features`: lagged rest plus closing spread/total context. `models/v2/games/train_eval.py::features` builds team Elo and rest. No publication-time news proof. |
| K-S | `models/v2/nfl/core.py::STATS/build`: lagged targets, receptions, receiving/rushing/passing yards, attempts, carries, shares, WOPR, snaps. |
| K-R | `models/v2/nfl/v3_features.py::enrich`: **proxy** routes and TPRR from snaps × projected team dropbacks; shrunk aDOT, catches, yards/reception and yards/attempt. `models/projection_v4/panels.py::raw`: another route proxy. No measured route, slot, coverage, ESPN receiver-score or tackle feature. |
| K-E | `models/v2/nfl/v3_sources.py::main` aggregates PBP team EPA/dropbacks and caches FTN. `v3_features.py::enrich` consumes prior pass EPA and opponent-role aggregates. No pressure-source/time or clean-pocket split found. |
| K-Q | `recorder/news.py::transitions/direction/analyze` collects news/quote transitions; no verified NFL absence-to-opportunity coefficient. |
| K-L | `edge_lab/games_rules.py`: key-number, weather, referee and rematch rule branches; research implementation is not validated production use. `research/edge_lab/RESULTS_GAMES.md` reports their eligibility and failures [L02]. |
| No | No matching predictive feature found after searching `models/` (including projection_v4, nhl_r2 and v2), `edge_lab/`, `feeds/`, `recorder/`, and `picks.py`. NFL-specific absence is not inferred from unrelated NHL/NBA matches. |

## Rest, travel, attendance and playing surface

E01 uses regular-season game and point-spread state-space models over **2002–2023**. Rest means days between games, not off-days. Its MNF category requires the disadvantaged team to have **at most 6 days** and a difference of **at least 1 day**; mini requires exactly one team on **9–11 days**, difference **at least 2**; a bye ordinarily creates **6–8 extra days** [E01]. These are fitted categories, not independent estimates for each possible rest-day pair.

| Factor | Exact supported bucket | Quantified effect; sample/era | Source | Priced? / market evidence | Data + cost key | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| Bye | Before practice-rule change | Margin +2.21 points; 95% CrI [0.61,3.80]; 2002–2010, subgroup n.r. | E01 | Partly: line +0.39 [0.00,0.78] | G/free | K-G; no CBA interaction | High historical |
| Bye | After practice-rule change | +0.31 points [-1.01,1.64]; 2011–2023 | E01 | Yes: line +0.97 [0.65,1.28]; potential overpricing not reliably profitable | G/free | K-G; no era split | High |
| Mini-bye | Defined above | +0.48 points [-0.65,1.57]; pooled era | E01 | Partly: line −0.06 [-0.33,0.21] | G/free | Generic rest only, K-G | High |
| MNF recovery | Defined above | +0.14 points [-0.86,1.18]; pooled era | E01 | Yes: line +0.37 [0.14,0.61] | G/free | Generic rest only, K-G | High |
| Home field | Strength-adjusted, current endpoint | 2023 +1.65 points | E01 | Yes: line +1.74 points | G/free | K-G | High |
| Home field | Independent state-space survey | 2023 +1.73 points, CrI [1.07,2.39]; NFL 2002–2023 | E14 | Unknown in this survey; compare E01 | G/free | K-G; no time-varying venue estimate found | High |
| Empty stands | No spectators, 2020 | Home 67–77, 46.53%; mean home margin −0.714 points; n=144 | E15 | Unknown: outcome comparison, not spread residual | G/free; attendance requires original archive | Home only K-G | Medium descriptive |
| Reduced stands | Some spectators, 2020 | Home 67–55, 54.92%; mean margin +1.336 points; n=122 | E15 | Unknown; attendance not randomized | G/free; attendance archive | No attendance feature | Medium descriptive |
| Historical stands | Pooled historical benchmark | Home 6,822–4,943, 57.99%; n=11,765, 1970–2019 | E15 | Unknown; not an adjusted causal crowd estimate | G/free | Home only K-G | Medium |
| Pacific vs Eastern teams | Evening kickoff after 8 p.m. Eastern, either coast | ATS excess +5.26 ±1.33 points; n=106, 1970–2011 | E16 | Partly: directly tested spread; no verified modern replication | G/free, historical spread archive | No circadian feature | Medium historical; Low current edge |
| Same matchup | Daytime control at 1/4 p.m. Eastern | ATS excess +0.16 ±0.80 points; n=293 | E16 | Yes/compatible with no residual; not a verified early-kickoff penalty | G/free | No | Medium |
| Westward evening travel | Direction × game time | NFL F(2,1279)=2.86, p=.058; winning-probability change: effect size not quantified in abstract; five-season window | E17 | Unknown; no betting-line test | G/free + actual travel itinerary unavailable | No | Low quantitative adjustment |
| Short rest injuries | 4 days between games | 1.26 injuries/team-game, CI [1.06,1.49] | E18 | Unknown; not prop outcomes | I/free reports; original gamebooks | Rest only K-G | Medium |
| Normal-rest injuries | 6–8 days | 1.53 [1.46,1.60]; short-vs-normal p=.03 | E18 | Unknown | I | Rest only K-G | Medium |
| Long-rest injuries | At least 10 days | 1.34/team-game; short-vs-long p=.56; all rest rows: 2,846 injuries, 2013–2016 | E18 | Unknown; no justified generic TNF injury penalty | I | Rest only K-G | Medium |
| Surface injury | Synthetic vs natural, lower extremity | IRR 1.16, CI [1.10,1.23], 2012–2016 regular season; all teams; injury count n.r. in abstract | E19 | Unknown; not a per-game prop probability | G/free surface; I surveillance restricted | No surface injury model | High association; Low prop translation |
| Surface mechanism | Noncontact/surface-contact anatomical groupings | IRRs range 1.20–2.03; individual knee/ankle/time-loss coefficients not exposed in abstract | E19 | Unknown; do not assign range endpoints to invented subgroups | G/I | No | Medium |
| Denver altitude | Long-field punts; Broncos home/away, 2010–2014 | Gross punt +2.1 yards; net punt +3.1 yards; punt count n.r. in retrieved text | E20 | Unknown; no totals/prop test | B/G free; flight/hang-time data not in public loader | No NFL altitude adjustment | Medium descriptive |

**High-confidence conclusion:** there is no evidence here for a portable days-off multiplier. The rest study estimates practice/calendar categories. Its full text also contains an internally inconsistent early-postseason win/loss count; that passage is excluded. **Medium-confidence conclusion:** surface and attendance effects concern different mechanisms and outcomes from ordinary player-yard projections.

## Weather: continuous estimates, buckets, and market residuals

### Peer-reviewed estimates

E02 Table 2 is an OLS model of **combined team-game output**, **5,008 games, 1984–2004**. Wind unit in the paper is **0.1 mph**, rainfall **0.01 inch**, snow **0.1 inch**, temperature °F, humidity percentage points [E02]. Coefficients below retain those source units. They must not be applied as individual-QB coefficients.

| Factor | Granularity | Quantified coefficient (rush yards; pass yards; turnovers; total points), with corresponding p-values | Source | Priced? | Data/cost | Used | Confidence |
|---|---|---|---|---|---|---|---|
| Wind | Per 0.1 mph | +.0313; −.2989; −.0004; −.0370. p=.1621, <.0001, .5757, <.0001 | E02 | Partly; historical totals test below | W+B/free noncommercial | K-W | Medium historical |
| Rain | Per .01 inch | +.0439; −.2596; +.0035; −.0190. p=.2265,.0002,.0050,.0288 | E02 | Partly | W+B | K-W, no rain | Medium |
| Temperature | Per °F | −.2346; +.0644; −.0008; −.0252. p=.0001,.5756,.6817,.0766 | E02 | Partly | W+B | K-W | Medium |
| Snow | Per .1 inch | +.0825; +.0298; −.0032; −.0290. p=.7147,.9456,.6837,.5916 | E02 | Unknown; all noisy | W+B | No snow feature | Low adjustment |
| Humidity | Per percentage point | −.0596; +.3200; −.0016; +.0216. p=.2012,.0004,.3247,.0524 | E02 | Unknown for isolated modern feature | W+B | No | Medium historical |

### New vendor estimates: retain as low-confidence leads

E03 reports qualifying QB starts **2006–2025**: primary passer, **at least 10 attempts**, **at least 8 qualifying games/season**, compared with the same QB's leave-one-out season baseline. It claims **4,555 starts / 107 QBs** [E03]. Bands sum to that start count, but its displayed season counts sum to a different population; the prose also incorrectly calls the **134-start** strong/dry cell below its **40-start** minimum [E03]. We verified what the page reports, not its underlying archive. No opponent, availability, direction or score controls; no historical prop-line test. Completion changes are percentage points. Wind-band labels reproduce the source; exact endpoint inclusion at shared boundaries is not documented.

| Factor | Exact wind bucket | n; Δpass yards; ΔYPA; Δcompletion pp; ΔINT; Δsacks | Source | Priced? | Data/cost | Used | Confidence |
|---|---|---|---|---|---|---|---|
| QB wind | <10 mph | 3,354; +3.0; +.07; +.43; .00; −.02 | E03 | Unknown, no prop quotes | W+S; free noncommercial | K-W | Low |
| QB wind | 10–15 mph | 907; −6.4; −.17; −.94; +.02; +.06 | E03 | Unknown | W+S | K-W | Low |
| QB wind | 15–20 mph | 246; −6.3; −.17; −1.36; .00; −.06 | E03 | Unknown; yardage t=−1.38 | W+S | K-W | Low |
| QB wind | 20+ mph | 48; −55.3; −1.17; −5.13; −.06; +.38 | E03 | Unknown; thin tail | W+S | K-W | Low |
| QB wind × dry | <10 / 10–15 / 15–20 / 20+ mph | n=2,746/652/134/18; Δyards +5.3/−5.4/−2.3/−47.5 | E03 | Unknown | W+S | K-W | Low |

E04 reports outdoor totals **2006–2025**, **3,474 games**, season-adjusted versus calm control. Dry/mild means dry and **above 40°F**. Its point differences below are adjusted differences, not subtraction of the raw pooled means. Stadium wind direction and opponent strength are not isolated [E04].

| Factor | Bucket | n; raw points; adjusted Δpoints; dry Δ(n); dry/mild Δ(n) | Source | Priced? | Data/cost | Used | Confidence |
|---|---|---|---|---|---|---|---|
| Totals wind | <5 mph | 927;44.9; reference; dry n=808; dry/mild n=695 | E04 | Unknown: no quoted-total residual in this table | W+G | K-W | Low vendor |
| Totals wind | 5–10 mph | 1,623;44.8;0.0; +.5(1,274); +.9(1,075) | E04 | Unknown | W+G | K-W | Low |
| Totals wind | 10–15 mph | 702;42.1;−2.6; −2.3(493); −2.2(399) | E04 | Unknown | W+G | K-W | Low |
| Totals wind | 15–20 mph | 182;41.1;−4.0; −2.6(101); −3.0(76) | E04 | Unknown | W+G | K-W | Low |
| Totals wind | 20+ mph | 40;36.2;−9.0; −9.3(19); −3.9(6) | E04 | Unknown; thin tail | W+G | K-W | Low |

**Medium-confidence conclusion:** weather warrants forecast capture and conditional modeling, not automatic under bets. **Low-confidence conclusion:** the vendor's large tail effect is ready for estimation. It is not. The same-QB baseline uses other games from the whole season, so it is retrospective and cannot itself be a live feature [E03].

## Pass rush, pressure location and quarterback stability

E07's descriptive pressure effects are from **2017**. EPA is offense EPA/dropback; positional pressure rates use player rushes, not team dropbacks. Concurrent pressures are separate groups. No causal attribution or betting-line study was reported [E07].

| Factor | Finest bucket | Quantified effect; n | Source | Priced? | Data/cost | Used | Confidence |
|---|---|---|---|---|---|---|---|
| Pressure | Pressured vs clean | −.32 vs +.21 EPA/play; 3.8 vs 7.2 yards/play; counts n.r. | E07 | Unknown | C/paid; A/free proxy | K-E; no split | Medium |
| Pressure production | Edge / interior / nose / off-ball LB-slot CB | 12.02%/8.22%/6.43%/16.85%; rush n=42,547/35,302/8,000/6,473 | E07 | Unknown | C | No | Medium |
| Pressure EPA | Edge only | −.303; n=3,489 | E07 | Unknown | C | No | Medium |
| Pressure EPA | Interior only | −.178; n=1,740 | E07 | Unknown | C | No | Medium |
| Pressure EPA | Nose only | −.213; n=298 | E07 | Unknown | C | No | Medium |
| Pressure EPA | Off-ball only | −.286; n=696 | E07 | Unknown | C | No | Medium |
| Pressure EPA | Edge+interior | −.632; n=802 | E07 | Unknown | C | No | Medium |
| Pressure EPA | Edge+nose | −.482; n=102 | E07 | Unknown | C | No | Medium |
| Pressure EPA | Interior+nose | −.275; n=58 | E07 | Unknown | C | No | Low |
| Pressure timing | ≤2.0 / 2.1–2.5 / 2.6–3.0 / ≥3.1 seconds | EPA −.273/−.384/−.271/−.323; n=1,930/3,158/1,720/892 | E07 | Unknown | C | No | Medium |
| Persistence | Edge / hybrid edge-interior / interior / nose; ≥150 rushes each consecutive season | r pressure=.49/.54/.60/.69; r sacks=.29/.23/.34/.07; pairs n=352/134/670/74; exact seasons n.r. | E07 | Unknown | C | No | Medium |
| QB completion stability | Clean / pressured, consecutive seasons | r=.52/.30; >150 clean and >75 pressured dropbacks; pair n and years n.r. | E08 | Unknown | C; A proxy | No split | Medium |
| QB YPA stability | Clean / pressured | r=.36/.26; same sample rule | E08 | Unknown | C | K-R overall YPA only | Medium |
| QB passer-rating stability | Clean / pressured | r=.35/.15; same sample rule | E08 | Unknown | C | No | Medium |
| Man-zone QB splits | ≥150 dropbacks against each coverage, data since 2014 | Effect size not quantified in accessible text; overall QB performance predicts coverage performance better than own split | E09 | Unknown | C; F historical incomplete | No coverage; K-E overall EPA | Medium conclusion |

**High-confidence correction to the lead:** do not write “pressure is unstable” without specifying the statistic. Pass-rusher pressure production has meaningful persistence in the source; QB performance **when pressured** is less persistent than clean-pocket performance [E07–E08]. **Medium confidence:** these are reasons to shrink components separately, not add a pressure penalty on top of already pressure-adjusted EPA.

## Player metric persistence: position-specific numeric register

The next tables report `r_self` (next season's same metric) and `r_FP` (next season's fantasy points/game). Both are correlations, not point/yards effects. Counts of player-season pairs and coefficient uncertainty are not supplied in these articles. Survivor/qualification selection excludes many injured, fringe and new-role players. **Unknown priced** for every row: the studies do not test sportsbook prop residuals. Draft ADP discussion is not a prop-market test [E10–E13].

Sample buckets: WR and TE require **at least 30 targets in consecutive seasons**, **2017–2023** [E10, E12]; RB requires **at least 100 carries in consecutive seasons**, **2018–2023** [E11]; QB requires **at least 8 starts in consecutive seasons**, **2018–2023** [E13]. These are the finest verified qualification buckets; there are no role-tier causal coefficients.

### WR: persistence versus fantasy prediction

| Factor | Exact bucket | r_self; r_FP | Source | Priced? | Exact data / cost key | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| Slot Rate | WR; sample above | 0.75; -0.12 | E10 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Targets Per Game | WR; sample above | 0.70; 0.62 | E10 | Unknown | S/free | K-S | Medium correlation; Low betting implication |
| Fantasy Points Per Game | WR; sample above | 0.68; 0.68 | E10 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Receptions Per Game | WR; sample above | 0.68; 0.61 | E10 | Unknown | S/free | K-S | Medium correlation; Low betting implication |
| Yards Per Game | WR; sample above | 0.67; 0.67 | E10 | Unknown | S/free | K-S | Medium correlation; Low betting implication |
| Average Depth of Target | WR; sample above | 0.65; 0.07 | E10 | Unknown | B+S/free | K-R; overall efficiency only | Medium correlation; Low betting implication |
| Targets Per Route Run | WR; sample above | 0.64; 0.53 | E10 | Unknown | C/paid, $/month unverified | K-R proxy only | Medium correlation; Low betting implication |
| Open Score | WR; sample above | 0.59; 0.44 | E10 | Unknown | R/public display; bulk cost unverified | No | Medium correlation; Low betting implication |
| First Downs Per Route Run | WR; sample above | 0.58; 0.57 | E10 | Unknown | C/paid, $/month unverified | No measured route denominator | Medium correlation; Low betting implication |
| Average Depth of Completion | WR; sample above | 0.57; 0.10 | E10 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Yards Per Route Run | WR; sample above | 0.56; 0.59 | E10 | Unknown | C/paid, $/month unverified | No measured route denominator | Medium correlation; Low betting implication |
| Yards After Catch Per Reception | WR; sample above | 0.48; 0.05 | E10 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Points Earned Per Route | WR; sample above | 0.43; 0.47 | E10 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| YAC Score | WR; sample above | 0.43; 0.17 | E10 | Unknown | R/public display; bulk cost unverified | No | Medium correlation; Low betting implication |
| Yards Per Reception | WR; sample above | 0.42; 0.15 | E10 | Unknown | B+S/free | K-R; overall efficiency only | Medium correlation; Low betting implication |
| Broken and Missed Tackles Per Reception | WR; sample above | 0.39; 0.10 | E10 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Catch Score | WR; sample above | 0.27; 0.31 | E10 | Unknown | R/public display; bulk cost unverified | No | Medium correlation; Low betting implication |
| On-Target Catch Percentage | WR; sample above | 0.22; 0.05 | E10 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| TD Rate | WR; sample above | 0.19; 0.13 | E10 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| EPA Per Target | WR; sample above | 0.18; 0.28 | E10 | Unknown | B/free | No player-specific rate feature | Medium correlation; Low betting implication |
| Drop Rate | WR; sample above | 0.14; -0.09 | E10 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Contested Catch Rate | WR; sample above | 0.02; 0.12 | E10 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Route Rate | WR; sample above | 0.01; -0.05 | E10 | Unknown | C/paid, $/month unverified | K-R proxy only | Medium correlation; Low betting implication |

### RB: persistence versus fantasy prediction

| Factor | Exact bucket | r_self; r_FP | Source | Priced? | Exact data / cost key | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| Receptions Per Game | RB; sample above | 0.70; 0.47 | E11 | Unknown | S/free | K-S | Medium correlation; Low betting implication |
| Receiving Yards Per Game | RB; sample above | 0.68; 0.50 | E11 | Unknown | S/free | K-S | Medium correlation; Low betting implication |
| Routes Per Game | RB; sample above | 0.64; 0.39 | E11 | Unknown | C/paid, $/month unverified | K-R proxy only | Medium correlation; Low betting implication |
| Rush Attempts Per Game | RB; sample above | 0.61; 0.35 | E11 | Unknown | S/free | K-S | Medium correlation; Low betting implication |
| Fantasy Points Per Game | RB; sample above | 0.57; 0.57 | E11 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Time Behind Line of Scrimmage | RB; sample above | 0.54; 0.16 | E11 | Unknown | N/free | No | Medium correlation; Low betting implication |
| Elusive Rating | RB; sample above | 0.51; 0.18 | E11 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Targets Per Route Run | RB; sample above | 0.50; 0.32 | E11 | Unknown | C/paid, $/month unverified | K-R proxy only | Medium correlation; Low betting implication |
| Yards After Contact Per Attempt | RB; sample above | 0.44; 0.18 | E11 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Avoided Tackles Per Attempt | RB; sample above | 0.43; 0.14 | E11 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| 8+ Defenders in the Box Rate | RB; sample above | 0.41; -0.07 | E11 | Unknown | N/free | No | Medium correlation; Low betting implication |
| Yards Per Route Run | RB; sample above | 0.39; 0.37 | E11 | Unknown | C/paid, $/month unverified | No measured route denominator | Medium correlation; Low betting implication |
| Yards Per Attempt | RB; sample above | 0.37; 0.20 | E11 | Unknown | B+S/free | K-R; overall efficiency only | Medium correlation; Low betting implication |
| Breakaway Rate | RB; sample above | 0.36; 0.15 | E11 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Explosive Runs Per Attempt | RB; sample above | 0.34; 0.22 | E11 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| RYOE Per Attempt | RB; sample above | 0.33; 0.18 | E11 | Unknown | N/free | No | Medium correlation; Low betting implication |
| Points Earned Per Play | RB; sample above | 0.29; 0.13 | E11 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| EPA Per Attempt | RB; sample above | 0.22; 0.15 | E11 | Unknown | B/free | No player-specific rate feature | Medium correlation; Low betting implication |
| First Downs Per Attempt | RB; sample above | 0.20; 0.11 | E11 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Success Rate | RB; sample above | 0.16; 0.01 | E11 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Receiving TD Rate | RB; sample above | 0.08; 0.10 | E11 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Fumbles Per Attempt | RB; sample above | 0.08; 0.15 | E11 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Rush TD Rate | RB; sample above | 0.05; 0.21 | E11 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |

### TE: persistence versus fantasy prediction

| Factor | Exact bucket | r_self; r_FP | Source | Priced? | Exact data / cost key | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| Yards Per Game | TE; sample above | 0.71; 0.68 | E12 | Unknown | S/free | K-S | Medium correlation; Low betting implication |
| Targets Per Game | TE; sample above | 0.68; 0.62 | E12 | Unknown | S/free | K-S | Medium correlation; Low betting implication |
| Receptions Per Game | TE; sample above | 0.67; 0.62 | E12 | Unknown | S/free | K-S | Medium correlation; Low betting implication |
| Fantasy Points Per Game | TE; sample above | 0.66; 0.66 | E12 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Route Rate | TE; sample above | 0.61; 0.07 | E12 | Unknown | C/paid, $/month unverified | K-R proxy only | Medium correlation; Low betting implication |
| Yards Per Route Run | TE; sample above | 0.60; 0.54 | E12 | Unknown | C/paid, $/month unverified | No measured route denominator | Medium correlation; Low betting implication |
| Open Score | TE; sample above | 0.60; 0.44 | E12 | Unknown | R/public display; bulk cost unverified | No | Medium correlation; Low betting implication |
| Average Depth of Target | TE; sample above | 0.59; 0.20 | E12 | Unknown | B+S/free | K-R; overall efficiency only | Medium correlation; Low betting implication |
| Average Depth of Completion | TE; sample above | 0.57; 0.23 | E12 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| YAC Score | TE; sample above | 0.56; 0.27 | E12 | Unknown | R/public display; bulk cost unverified | No | Medium correlation; Low betting implication |
| Slot Rate | TE; sample above | 0.56; 0.08 | E12 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| First Downs Per Route Run | TE; sample above | 0.54; 0.49 | E12 | Unknown | C/paid, $/month unverified | No measured route denominator | Medium correlation; Low betting implication |
| Broken and Missed Tackles Per Reception | TE; sample above | 0.53; 0.21 | E12 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Yards Per Reception | TE; sample above | 0.52; 0.35 | E12 | Unknown | B+S/free | K-R; overall efficiency only | Medium correlation; Low betting implication |
| Yards After Catch Per Reception | TE; sample above | 0.51; 0.19 | E12 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Targets Per Route Run | TE; sample above | 0.50; 0.45 | E12 | Unknown | C/paid, $/month unverified | K-R proxy only | Medium correlation; Low betting implication |
| Points Earned Per Route | TE; sample above | 0.40; 0.43 | E12 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| On-Target Catch Percentage | TE; sample above | 0.23; 0.04 | E12 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| EPA Per Target | TE; sample above | 0.20; 0.28 | E12 | Unknown | B/free | No player-specific rate feature | Medium correlation; Low betting implication |
| Catch Score | TE; sample above | 0.14; 0.16 | E12 | Unknown | R/public display; bulk cost unverified | No | Medium correlation; Low betting implication |
| TD Rate | TE; sample above | 0.11; 0.07 | E12 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Drop Rate | TE; sample above | 0.10; 0.04 | E12 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Contested Catch Rate | TE; sample above | 0.05; 0.13 | E12 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |

### QB: persistence versus fantasy prediction

| Factor | Exact bucket | r_self; r_FP | Source | Priced? | Exact data / cost key | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| Rush Attempts Per Game | QB; sample above | 0.89; 0.47 | E13 | Unknown | S/free | K-S | Medium correlation; Low betting implication |
| Rush Yards Per Game | QB; sample above | 0.86; 0.47 | E13 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Time to Throw | QB; sample above | 0.67; 0.24 | E13 | Unknown | N/free | No | Medium correlation; Low betting implication |
| Rush TDs Per Game | QB; sample above | 0.63; 0.40 | E13 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Pass Attempts Per Game | QB; sample above | 0.62; -0.07 | E13 | Unknown | S/free | K-S | Medium correlation; Low betting implication |
| Fantasy Points Per Dropback | QB; sample above | 0.6; 0.59 | E13 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Pass Yards Per Game | QB; sample above | 0.58; 0.10 | E13 | Unknown | S/free | K-S | Medium correlation; Low betting implication |
| Fantasy Points Per Game | QB; sample above | 0.54; 0.54 | E13 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| EPA Per Dropback | QB; sample above | 0.5; 0.33 | E13 | Unknown | B/free | No player-specific rate feature | Medium correlation; Low betting implication |
| Completion Percentage | QB; sample above | 0.48; 0.11 | E13 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| ADoT | QB; sample above | 0.44; 0.19 | E13 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Accuracy | QB; sample above | 0.43; 0.09 | E13 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| CPOE | QB; sample above | 0.42; 0.13 | E13 | Unknown | N/free | No | Medium correlation; Low betting implication |
| Points Earned Per Play | QB; sample above | 0.39; 0.31 | E13 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Pass TD Rate | QB; sample above | 0.37; 0.35 | E13 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Big-Time Throw Rate | QB; sample above | 0.34; 0.26 | E13 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Pressure to Sack Rate | QB; sample above | 0.33; -0.17 | E13 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Yards Per Attempt | QB; sample above | 0.32; 0.28 | E13 | Unknown | B+S/free | K-R; overall efficiency only | Medium correlation; Low betting implication |
| Interception Rate | QB; sample above | 0.26; -0.25 | E13 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |
| Turnover-Worthy Play Rate | QB; sample above | 0.2; -0.16 | E13 | Unknown | C/paid, $/month unverified | No | Medium correlation; Low betting implication |

### Target share and expected opportunity beyond the stability tables

| Factor | Exact bucket | Quantified result | Source | Priced? | Data/cost | Used | Confidence |
|---|---|---|---|---|---|---|---|
| Target share | Recurring WR/TE players, since 2021; active-game team-target denominator | Year-to-year r≈.70; exact qualification and pair n.r. | E05 | Unknown; no prop prices | S/free | K-S, shares | Medium |
| YPRR | Recurring receiving players, since 2021 | Year-to-year r>.60; exact pair n.r. | E05 | Unknown | C/paid | No true YPRR | Medium |
| Predicted target share | Next-week actual share | Actual-share baseline R²=.41; predicted-share improvement described as “additional 7%” variance explained; not converted here to an assumed additive R² | E06 | Unknown; no quote test | C/paid; model inputs include charted route context | K-R proxy, not this model | Medium |
| Predicted air yards | Targeted-route model validation on 2023 | Route-level R²=.23; player/week count n.r. | E06 | Unknown; model-validation result only | C/paid | K-S actual air yards, no expected model | Medium |
| xPass / PROE | Play state: down, distance, clock, score, field position | Effect size not quantified in source; `xpass` estimates dropback probability and `pass_oe` is percentage-point residual | E28 | Unknown | B/free; `nflfastR::add_xpass()` | No consumed PROE; K-E aggregates EPA/dropbacks, K-S raw pass rate | High definition; Low extra edge |
| WOPR | Receiver opportunity index | `1.5 × target share + .7 × air-yard share`; definition, not outcome effect | E29 | Unknown | S/free | K-S | High definition |

**Medium-confidence conclusion:** route measurement, receiving role and shrinkage have stronger support than treating recent touchdowns as persistent talent. The correlation tables do not supply per-player regression coefficients or justify replacing a sportsbook probability with a fantasy prediction.

## Historical prop market register: original PFF images transcribed

This is the major addition to the first pass. Ben Brown's article starts its sample in **2020**, published **2022-11-10**, and describes a midseason review [P00]. Every following count and P&L is read from a chart linked by that article [P01–P06]. The images say **2020–2022**, not a completed final-season sample. Counts differ among panels; keep each panel's denominator. There is no player-level archive, confidence interval, matched-close specification or subsequent independent replication in the article.

**Dollar convention:** the source reports normalized profit. To honor a dollar presentation without inventing its stake size, the tables rescale one source reporting increment to **$1**. These are **source-normalized dollar profits**, not actual money earned and not a claim that every wager risked $1. The source does not settle whether the convention is equal-risk or equal-win stakes; therefore risk-denominator ROI and hit rates are **not verified**, and neither is fabricated. Multiplying an entry by a chosen reporting increment merely changes the display scale. **Partly priced** applies to every row: actual historical line/price outcomes are being tested, but positive descriptive profit is not evidence of durable omission.

### Overall category results

| Factor | Bucket | n; over normalized $; under normalized $ | Source | Priced? | Exact data/cost | Used in code | Confidence |
|---|---|---|---|---|---|---|---|
| QB attempts | All listed | 1,205; −156.81; −44.08 | P01 | Partly | Q cost n.r.; S/free outcomes | K-S, no blind-under rule | Medium historical |
| QB completions | All listed | 1,256; −144.13; −67.03 | P01 | Partly | Q+S | No standalone completion model found | Medium |
| QB interceptions | All listed | 1,263; −94.04; −161.46 | P01 | Partly | Q+S | No | Medium |
| QB passing TD | All listed | 1,291; −187.66; −49.88 | P01 | Partly | Q+S | No | Medium |
| QB passing yards | All listed | 1,329; −237.02; +14.06 | P01 | Partly | Q+S | K-S, no rule | Medium |
| Receptions | All positions | 5,671; −839.22; −180.27 | P01 | Partly | Q+S | K-S | Medium |
| Receiving yards | All positions | 6,930; −1,150.87; −3.97 | P01 | Partly | Q+S | K-S | Medium |
| Carries | All positions | 965; −80.68; −70.83 | P01 | Partly | Q+S | K-S | Medium |
| Rush+receiving yards | All positions | 1,149; −135.11; −33.89 | P01 | Partly | Q+S | No distinct combined NFL distribution found | Medium |
| Rush yards | All positions | 3,000; −474.50; −20.66 | P01 | Partly | Q+S | K-S | Medium |

### Position splits

| Factor | Position bucket | n; over normalized $; under normalized $ | Source | Priced? | Data/cost | Used | Confidence |
|---|---|---|---|---|---|---|---|
| Rush attempts | QB | 100; −4.47; −11.81 | P02 | Partly | Q+S | No QB-rush-specific opportunity model found | Low thin |
| Rush yards | QB | 985; −156.22; −6.13 | P02 | Partly | Q+S | K-S, not this rule | Medium |
| Receptions | HB | 1,271; −266.34; +45.66 | P02 | Partly | Q+S | K-S | Medium |
| Receiving yards | HB | 1,625; −377.33; +108.09 | P02 | Partly | Q+S | K-S | Medium |
| Rush attempts | HB | 866; −76.21; −59.02 | P02 | Partly | Q+S | K-S | Medium |
| Rush+receiving yards | HB | 1,129; −136.89; −29.13 | P02 | Partly | Q+S | No combined distribution | Medium |
| Rush yards | HB | 1,952; −300.86; −23.16 | P02 | Partly | Q+S | K-S | Medium |
| Receptions | TE | 1,238; −130.51; −97.43 | P02 | Partly | Q+S | K-S | Medium |
| Receiving yards | TE | 1,570; −210.45; −50.18 | P02 | Partly | Q+S | K-S | Medium |
| Rush yards | TE | 5; +.81; −1.51 | P02 | Partly | Q+S | No TE rush model | Low |
| Receptions | WR | 3,192; −443.64; −125.19 | P02 | Partly | Q+S | K-S | Medium |
| Receiving yards | WR | 3,713; −562.22; −59.11 | P02 | Partly | Q+S | K-S | Medium |
| Rush+receiving yards | WR | 16; +1.08; −3.34 | P02 | Partly | Q+S | No combined distribution | Low |
| Rush yards | WR | 58; −17.08; +9.14 | P02 | Partly | Q+S | No WR rush-role model | Low |

QB passing rows in P02 repeat P01 profits but use different counts for some markets; P01 is retained above. Do not combine the panels into an invented pooled sample.

### Listed yardage threshold buckets

| Factor | Exact posted-yard bucket | n; over normalized $; under normalized $ | Source | Priced? | Data/cost | Used | Confidence |
|---|---|---|---|---|---|---|---|
| Receiving | 0–9 | 348; −34.94; −20.08 | P03 | Partly | Q+S | K-S, no bucket rule | Medium |
| Receiving | 10–19 | 1,331; −283.70; +70.49 | P03 | Partly | Q+S | K-S | Medium |
| Receiving | 20–29 | 1,310; −238.54; +22.74 | P03 | Partly | Q+S | K-S | Medium |
| Receiving | 30–39 | 1,159; −158.53; −39.73 | P03 | Partly | Q+S | K-S | Medium |
| Receiving | 40–49 | 939; −142.61; −15.11 | P03 | Partly | Q+S | K-S | Medium |
| Receiving | 50–59 | 691; −125.29; +8.12 | P03 | Partly | Q+S | K-S | Medium |
| Receiving | 60–69 | 518; −62.34; −26.04 | P03 | Partly | Q+S | K-S | Medium |
| Receiving | 70–79 | 298; −46.56; −2.97 | P03 | Partly | Q+S | K-S | Medium |
| Receiving | 80+ | 176; −35.54; +7.65 | P03 | Partly | Q+S | K-S | Low |
| Rushing | 0–9 | 330; −79.56; +29.91 | P03 | Partly | Q+S | K-S | Medium |
| Rushing | 10–19 | 548; −97.60; +9.34 | P03 | Partly | Q+S | K-S | Medium |
| Rushing | 20–29 | 336; −78.96; +22.95 | P03 | Partly | Q+S | K-S | Medium |
| Rushing | 30–39 | 333; −51.84; −5.55 | P03 | Partly | Q+S | K-S | Medium |
| Rushing | 40–49 | 380; −13.00; −50.25 | P03 | Partly | Q+S | K-S | Medium |
| Rushing | 50–59 | 404; −62.83; −4.90 | P03 | Partly | Q+S | K-S | Medium |
| Rushing | 60–69 | 316; −45.61; −5.93 | P03 | Partly | Q+S | K-S | Medium |
| Rushing | 70–79 | 165; −19.18; −9.05 | P03 | Partly | Q+S | K-S | Low |
| Rushing | 80+ | 135; −12.57; −9.88 | P03 | Partly | Q+S | K-S | Low |

### Usage rank: actual route participation versus carry share

WR rank uses prior **three-week route/dropback percentage**, not target rank [P04]. HB rank uses prior **three-week team carry share** [P05]. The app's WR role grouping uses target history and is not the same definition. P&L is descriptive, not a marginal effect after conditioning on price, player and threshold.

| Factor | Exact role rank | n; over normalized $; under normalized $ | Source | Priced? | Data/cost | Used | Confidence |
|---|---|---|---|---|---|---|---|
| WR receptions | WR1 | 1,185; −94.83; −114.60 | P04 | Partly | C paid routes +Q | K-R uses different target rank | Medium |
| WR receiving | WR1 | 1,267; −131.92; −80.28 | P04 | Partly | C+Q | K-R different rank | Medium |
| WR rush+receive | WR1 | 11; +.36; −2.00 | P04 | Partly | C+Q | No | Low |
| WR rush | WR1 | 29; −6.14; +2.02 | P04 | Partly | C+Q | No | Low |
| WR receptions | WR2 | 1,037; −134.63; −47.21 | P04 | Partly | C+Q | K-R different rank | Medium |
| WR receiving | WR2 | 1,150; −185.27; −7.71 | P04 | Partly | C+Q | K-R different rank | Medium |
| WR rush+receive | WR2 | 3; −1.28; +.95 | P04 | Partly | C+Q | No | Low |
| WR rush | WR2 | 19; −4.09; +1.27 | P04 | Partly | C+Q | No | Low |
| WR receptions | WR3 | 695; −152.10; +25.32 | P04 | Partly | C+Q | No measured rank | Medium |
| WR receiving | WR3 | 871; −163.50; +18.16 | P04 | Partly | C+Q | No measured rank | Medium |
| WR rush+receive | WR3 | 2; +2.00; −2.29 | P04 | Partly | C+Q | No | Low |
| WR rush | WR3 | 7; −5.67; +4.90 | P04 | Partly | C+Q | No | Low |
| WR receptions | WR4 | 180; −39.86; +8.23 | P04 | Partly | C+Q | No measured rank | Low |
| WR receiving | WR4 | 297; −63.02; +15.90 | P04 | Partly | C+Q | No measured rank | Low |
| WR rush | WR4 | 1; −1.18; +1.00 | P04 | Partly | C+Q | No | Low |
| HB receptions | HB1 | 863; −178.46; +28.51 | P05 | Partly | S/free carry share +Q | K-S, no exact rank rule | Medium |
| HB receiving | HB1 | 1,060; −280.47; +106.77 | P05 | Partly | S+Q | K-S | Medium |
| HB carries | HB1 | 661; −48.65; −51.33 | P05 | Partly | S+Q | K-S | Medium |
| HB rush+receive | HB1 | 730; −80.36; −26.21 | P05 | Partly | S+Q | No combined model | Medium |
| HB rushing | HB1 | 1,215; −161.83; −38.95 | P05 | Partly | S+Q | K-S | Medium |
| HB receptions | HB2 | 307; −43.38; −8.88 | P05 | Partly | S+Q | K-S | Medium |
| HB receiving | HB2 | 428; −43.95; −26.93 | P05 | Partly | S+Q | K-S | Medium |
| HB carries | HB2 | 186; −13.31; −18.17 | P05 | Partly | S+Q | K-S | Low |
| HB rush+receive | HB2 | 329; −21.33; −27.77 | P05 | Partly | S+Q | No combined model | Medium |
| HB rushing | HB2 | 590; −84.55; −15.01 | P05 | Partly | S+Q | K-S | Medium |

### Pregame spread state: favorite versus underdog

| Factor | Exact bucket | n; over normalized $; under normalized $ | Source | Priced? | Data/cost | Used | Confidence |
|---|---|---|---|---|---|---|---|
| Pass attempts | Favorite | 605; −46.72; −56.13 | P06 | Partly | G+S/free; Q cost n.r. | K-S/K-G | Medium |
| Completions | Favorite | 625; −70.22; −38.23 | P06 | Partly | G+S+Q | No completion model | Medium |
| Interceptions | Favorite | 629; −9.36; −119.02 | P06 | Partly | G+S+Q | No | Medium |
| Pass TD | Favorite | 647; −104.26; −14.88 | P06 | Partly | G+S+Q | No | Medium |
| Pass yards | Favorite | 660; −102.05; −9.44 | P06 | Partly | G+S+Q | K-S/K-G | Medium |
| Receptions | Favorite | 2,812; −382.27; −117.64 | P06 | Partly | G+S+Q | K-S/K-G | Medium |
| Receiving | Favorite | 3,419; −513.72; −53.78 | P06 | Partly | G+S+Q | K-S/K-G | Medium |
| Carries | Favorite | 502; −92.92; +15.72 | P06 | Partly | G+S+Q | K-S/K-G | Medium |
| Rush+receive | Favorite | 575; −76.92; −7.91 | P06 | Partly | G+S+Q | No combined model | Medium |
| Rush yards | Favorite | 1,529; −271.78; +18.78 | P06 | Partly | G+S+Q | K-S/K-G | Medium |
| Pass attempts | Underdog | 580; −106.24; +12.80 | P06 | Partly | G+S+Q | K-S/K-G | Medium |
| Completions | Underdog | 609; −71.61; −26.75 | P06 | Partly | G+S+Q | No completion model | Medium |
| Interceptions | Underdog | 616; −81.68; −38.99 | P06 | Partly | G+S+Q | No | Medium |
| Pass TD | Underdog | 631; −76.65; −37.95 | P06 | Partly | G+S+Q | No | Medium |
| Pass yards | Underdog | 646; −127.97; +21.05 | P06 | Partly | G+S+Q | K-S/K-G | Medium |
| Receptions | Underdog | 2,768; −433.87; −54.62 | P06 | Partly | G+S+Q | K-S/K-G | Medium |
| Receiving | Underdog | 3,351; −614.33; +58.85 | P06 | Partly | G+S+Q | K-S/K-G | Medium |
| Carries | Underdog | 464; +12.24; −86.55 | P06 | Partly | G+S+Q | K-S/K-G | Medium |
| Rush+receive | Underdog | 570; −58.89; −24.56 | P06 | Partly | G+S+Q | No combined model | Medium |
| Rush yards | Underdog | 1,418; −189.37; −42.14 | P06 | Partly | G+S+Q | K-S/K-G | Medium |

**Medium-confidence conclusion:** these splits directly challenge simplistic script rules. The favorite-rush and underdog-pass narratives can already be over-adjusted in prices. **Low confidence:** deploy any chart-selected profitable cell without fresh same-strike, executable-price testing. These cells overlap heavily and were not multiplicity-controlled.

## Key numbers, teaser legs and public shading

Full-game margin frequencies are unconditional. They are **not** the chance that a bet pushes conditional on its spread. The source says games since **1989** but does not identify a reproducible terminal season. Its second-half table has inconsistent denominators; it is excluded rather than normalized silently [E26].

| Factor | Exact margin | n; frequency full game / first half | Source | Priced? | Data/cost | Used | Confidence |
|---|---|---|---|---|---|---|---|
| Margin mass | 0 | 17;.20% / 730;8.39% | E26 | Yes, contractual push; not an edge test | B+G/free | K-L; not a learned mass function | Medium |
| Margin mass | 1 | 354;4.07% / 344;3.95% | E26 | Yes | B+G | K-L | Medium |
| Margin mass | 2 | 333;3.83% / 167;1.92% | E26 | Yes | B+G | K-L | Medium |
| Margin mass | 3 | 1,339;15.39% / 1,038;11.93% | E26 | Yes | B+G | K-L | Medium |
| Margin mass | 4 | 451;5.18% / 815;9.36% | E26 | Yes | B+G | K-L | Medium |
| Margin mass | 5 | 293;3.37% / 118;1.36% | E26 | Yes | B+G | K-L | Medium |
| Margin mass | 6 | 508;5.84% / 440;5.06% | E26 | Yes | B+G | K-L | Medium |
| Margin mass | 7 | 761;8.74% / 1,093;12.56% | E26 | Yes | B+G | K-L | Medium |
| Margin mass | 8 | 291;3.34% / 213;2.45% | E26 | Yes | B+G | K-L | Medium |
| Margin mass | 10 | 506;5.81% / 781;8.97% | E26 | Yes | B+G | K-L | Medium |
| Margin mass | 14 | 428;4.92% / 576;6.62% | E26 | Yes | B+G | K-L | Medium |
| Margin mass | 17 | 310;3.56% / 361;4.15% | E26 | Yes | B+G | K-L | Medium |

Boyd's teaser table reports leg hit rates but not cell counts, sample years, uncertainty or a sufficient push protocol to reproduce portfolio ROI. These are **reported historical rates**, not Wong's original book results. Its dog columns use the magnitude of the displayed line. No claim is made about a current book offer [E27].

| Factor | Exact six-point teaser bucket | Home / away leg hit rate; n and years n.r. | Source | Priced? | Data/cost | Used | Confidence |
|---|---|---|---|---|---|---|---|
| Teaser favorite | −7.5 to −1.5 | 74.68% / 65.38% | E27 | Partly: historical line-conditioned test | G/free + actual teaser payouts Q | No teaser engine | Low |
| Teaser favorite | −8 to −2 | 79.45% / 66.67% | E27 | Partly | G+Q | No | Low |
| Teaser favorite | −8.5 to −2.5 | 77.27% / 74.19% | E27 | Partly | G+Q | No | Low |
| Teaser dog | +1.5 to +7.5 | 77.57% / 71.77% | E27 | Partly | G+Q | No | Low |
| Teaser dog | +2 to +8 | 72.00% / 72.25% | E27 | Partly | G+Q | No | Low |
| Teaser dog | +2.5 to +8.5 | 77.25% / 72.84% | E27 | Partly | G+Q | No | Low |
| Teaser price | Two independent identical legs, −120; pushes absent | Break-even per leg 73.86%; arithmetic from payout | E27 | Yes, payout determines hurdle | Q; cost n.r. | No | High arithmetic; Low independence |

Levitt Table 3 uses historical outcomes **1980–2001**, not the contest wager count. The contest itself is **2001–2002**, **285 bettors**, **19,201 wagers** [E24]. Repeated bets on the same game are not independent game observations.

| Factor | Exact bucket | Favorite ATS cover rate; game n | Source | Priced? | Data/cost | Used | Confidence |
|---|---|---|---|---|---|---|---|
| Shading | All favorites | 48.2%;4,793 | E24 | Partly; historical line test | G/free; original bookmaker archive n.r. | K-L, not a validated tilt | Medium historical |
| Shading | Home favorites | 48.8%;3,310 | E24 | Partly | G | K-L | Medium |
| Shading | Road favorites | 46.7%;1,483 | E24 | Partly | G | K-L | Medium |
| Spread size | Favorite ≤3 points | 47.8%;1,559 | E24 | Partly | G | K-L | Medium |
| Spread size | Favorite 3.5–6 | 48.1%;1,475 | E24 | Partly | G | K-L | Medium |
| Spread size | Favorite >6 | 48.5%;1,759 | E24 | Partly | G | K-L | Medium |
| Season timing | First / second half | 47.7%/48.5%;2,209/2,584 | E24 | Partly; timing difference not significant | G | No corresponding deployed rule | Medium |

**High-confidence conclusion:** exact strike and payout matter. **Low confidence:** indiscriminately fading favorites or pairing teaser legs from unconditional historical averages will earn a current edge.

## Market-pricing tests

This table covers the verified factor-specific tests located in this pass, not every paper ever published. P01–P06 above are also market-pricing tests; all their buckets remain part of this register. Published historical win rates are retained without inventing ROI where push/stake information is missing. Where pricing was not explicitly closing, the study is not upgraded to a closing-line test.

| Study / factor | Market and exact rule | Sample / era | Hit rate, ROI or direct pricing result | Later result / persistence verdict | Confidence |
|---|---|---|---|---|---|
| E02 weather quartiles | Under in hottest / windiest / rainiest quartile | 1984–2004; n=506/1,234/256; quartile boundaries not published in retrieved table; mean temp 78.76°F, mean wind 12.869 mph, mean rain .9094 inch | Under 56.13%/53.32%/59.37%; ROI not verified | Historical; cannot substitute daily accumulated realized weather for an issued forecast. No contemporary replication verified | Medium historical |
| E02 continuous model | Under if fitted P(over)<.44/.46/.48/.50 | Train 3,713 games 1984–1999; test 1,295 games 2000–2004; selected n=190/337/552/764 | 57.37%/56.08%/53.80%/53.67%; printed profitability p=.0843/.0867/.2514/.2385 | Prose's significance claim exceeds table evidence. No modern profitability established | Medium |
| E02 continuous model | Over if P(over)>.50/.52/.54/.56 | Same holdout; n=531/335/201/110 | 52.35%/53.13%/51.24%/55.46%; profitability p=.5048/.3911/.6265/.2594 | No compelling after-vig result | Medium |
| E02 quartile-dummy model | Under if P(over)<.44/.46/.48/.50 | Same holdout; n=188/310/495/711 | 56.92%/57.10%/54.34%/51.34%; profitability p=.1066/.0482/.1909/.7113 | Selected cutoffs overlap; no multiple-testing correction reported | Medium |
| E02 quartile-dummy model | Over if P(over)>.50/.52/.54 | Same holdout; n=584/349/121 | 48.97%/51.29%/58.68%; profitability p=.9504/.6583/.0827 | Same limitations | Medium |
| E21 acclimatization | Home team in extreme temperatures; spread residual | 5,463 games, 1981–2004 | Mispricing reported; bucket-specific cover rate, ROI and residual effect size not quantified in retrieved abstract/preview | Do not invent cold thresholds or bet returns | Low numeric adjustment |
| E22 high totals | Under when total exceeds sample mean by 5/6/7 points | 1979–2000; group n.r. in abstract | Fair-bet rejection reported; highest-total group rejects no-profitability; hit rate/ROI effect size not quantified in abstract | This is not a wind paper; no current replication verified | Medium finding; Low deployability |
| E23 humidity/wind | Weather-conditioned NFL totals | Era and subgroup n.r. in abstract | Market efficiency rejected for some humidity/wind strategies; effect size not quantified in sources accessed | No fabricated threshold, ROI or sample | Low numeric adjustment |
| E01 bye | Back bye-disadvantaged team ATS | Since 2011 through study endpoint 2023; selected n.r. in text | 52% wins; author finds insufficient after-vig profit | Earlier bye advantage largely disappears after practice-rule change | High |
| E01 bye by venue | Back home / away bye-advantaged team | 2002–2010 vs 2011–2023 | Home cover 55.8%→44.6%; away 56.9%→52.7%; subgroup counts not reproduced here | Direct evidence old bye rule does not transport unchanged | High |
| E01 postseason bye | Back rested team ATS | 2011–2023;44 games | 21–22–1 ATS; cover .489 excluding push as source reports | Not a regular-season bye coefficient; strong raw wins do not imply ATS edge | Medium |
| E16 circadian | Pacific team vs Eastern team, after 8 p.m. Eastern | 1970–1994 n=64; validation 1995–2011 n=42 | Positive ATS residual replicated; validation p=.006; pooled +5.26 points | Later modern after-vig replication not verified. Paper says pushes removed yet pooled counts sum to full sample: do not manufacture precise ROI from those counts | Medium historical |
| E24 public shading | Fade road favorites | 1980–2001;1,483 games | Favorites 46.7% ATS, hence home-dog counterpart 53.3% by complement; ROI unverified | Later local home-dog test fails [L02]; populations differ | Medium |
| E25 home dogs | Back home underdog | 2002–2011 overall panel 2,560 games; dog n.r. in abstract | 53.5% ATS; aggregate home teams 47% | Not evidence of current edge; local study rejects generic rule [L02] | Low/Medium |
| P01 all categories | Blind over/under by stat type | Chart counts above, 2020–midseason 2022 | Only all-QB passing-yard under aggregate shows positive normalized profit; verified ROI/hit rate unavailable | Existing app review already says mixed evidence; local blind-under work does not validate deployment [L01–L03] | Medium descriptive |
| P02–P06 roles/thresholds/script | All original cells above | 2020–midseason 2022; per-cell n above | Positive cells coexist with negative neighboring cells; no corrected inference or true ROI denominator | No independent modern matched-price replication verified | Medium transcription; Low edge |
| E26 buy points | −3.5→−3 / +2.5→+3, extra 10 cents | Since 1989;708/564 bets | Source calls incremental comparison “ROI” +8.05%/+5.21%; normalization is not independently audited risk ROI | Incremental buying benefit is not total wager profitability; current buy prices need separate test | Low/Medium |
| E27 teasers | Selected original spreads, six-point legs | Per-cell n/years n.r. | Rates above; no reproducible portfolio ROI | Original Wong book not inspected; no current offer endorsed | Low |
| L02 local home dogs | G140; home underdog, actual prices | 1,886 games, archive regular-season eligible era; exact per-season details retained in local JSON | ROI −2.61%, CI [−7.00%,1.75%]; global q=1 | Rejected; not a modern replication of every historical weather subgroup | High local finding |
| L02 division rematch | G149; second scheduled divisional meeting, under | 953 games | ROI −2.27%, CI [−8.28%,3.79%]; global q=1 | Rejected; **not** a direct divisional-underdog test | High |
| L02 rest | G026; one team ≥12 rest, opponent ≤8; under | 514 games | ROI +1.40%, CI [−6.88%,9.76%]; global q=1; no surviving hypothesis | Do not rebrand selected best raw return as evidence | High |
| L02 weather/crews | Weather and referee rules | No eligible historical timestamp-safe panel | Untestable, not a zero effect | Needs archived pregame measurements/assignments | High |

**High-confidence conclusion:** no factor in this table establishes a presently executable NFL edge for our app. Some establish historical mispricing; several establish that simplistic narratives fail once prices are included.

## Unverified leads (excluded) and unsupported granularity

“Excluded” means excluded as a numerical adjustment, not evidence the effect is absent. Where a work was verified but its requested numerical claim was not, the citation is retained with the limitation. The register deliberately avoids invented coefficients for every requested split.

| Lead / proposed factor | What was established or failed | Finest unsupported bucket / next required evidence | Data and cost; current code | Confidence |
|---|---|---|---|---|
| Borghesi home-weather lead | Paper/abstract verified [E21]; full numeric tables not retrieved | Exact temperature/acclimatization × home-dog buckets: no quantified evidence found here | W+G; K-W/K-G | Low numerical |
| Paul & Weinbach wind lead | High-total paper is real [E22]; it is a different claim from wind. Actual additional weather papers found [E02,E23] | Do not attach a wind ROI to E22 | W+G; K-W | High identity correction |
| Warren Sharp / Kevin Cole wind thresholds | No attributable, opened numerical primary estimate from these named authors verified in this pass | Player-specific deep/short target, gust, crosswind, orientation, stadium shielding, roof-state interaction: no quantified evidence found | W+B+licensed C; K-W weak proxy | Low |
| Ben Baldwin QB EPA stability | xPass definition verified [E28]; position-specific EPA correlation supplied by Hoopes [E13] | No verified Baldwin-authored universal coefficient or betting ROI for PROE | B/free; raw pass rate is present, PROE absent | Medium definition |
| Hermsmeyer air yards / RACR | WOPR definition rechecked [E29]; no verified RACR bucket coefficient or market test | Role × depth × QB × next-week prop-line residual: no quantified evidence found | S+B/free; actual air-yard share yes, RACR no | Low adjustment |
| FTN / Football Outsiders game-script DVOA | No opened quantified DVOA-to-individual-prop coefficient | Score state × quarter × down × role: no quantified evidence found beyond market script splits P06 | B/free or FTN licensed quote; K-E EPA is not DVOA | Low |
| FiveThirtyEight rest/travel/QB Elo | Original methodology now redirects to unrelated news. Public older code resolves [E30] but is plain Elo, not evidence for the requested enhanced coefficients | Remembered rest/travel/playoff constants and backup-QB spread adjustments excluded; no universal starter-backup number | G/free; `models/v2/games/train_eval.py::features` team Elo, no starter identity | High exclusion |
| Nichols short-rest/injury lead | Retrieved Nichols paper is about travel, not a verified TNF injury estimate; use Perez [E18] instead | Specific TNF QB/TE/LB injury change not quantified in accessible abstract; no injury-to-yard mapping | I+G; rest only | Medium correction |
| Early Pacific kickoff | Smith evening-versus-day design verified [E16], Roy/Forest abstract [E17] | Do not recast nighttime evidence as an early-kickoff penalty | G/free; no NFL circadian feature | High distinction |
| Wong original book | Secondary table verified [E27]; book itself not inspected | Original sample, price, push protocol and historical cover claim excluded | Q+G; no teaser model | High limitation |
| PFF man-zone WR stability / Riske | QB split conclusion verified [E09]; it does not quantify WR coverage coefficients | WR/TE/RB × man/zone × alignment × route × shell: no quantified evidence found in this pass | C paid; F historical; no coverage consumption | Medium |
| PFF YPRR/TPRR / Scott Barrett | Hoopes position estimates verified [E10–E13] | No Barrett-specific unpublished coefficient or weekly betting adjustment adopted | C paid, K-R proxy | Medium |
| ESPN rush/block win rates | Method concept located; no verified persistence coefficient or price-residual test adopted | Edge/interior × double-team × time-to-win × protection: no quantified evidence found for prop lift | ESPN tracking product, bulk endpoint/cost unverified; No | Low |
| Referee penalties / totals | Public site resolves [D13]; crew table is not a causal scoring or betting-return study | Specific crew × penalty type × home/away × year × totals residual: no quantified evidence found | O/free public display; K-L untestable | Low effect |
| Late-season home dogs / Humphreys-Paul | Levitt season-half/favorite result and generic home-dog paper verified [E24–E25] | Week × home-dog × spread threshold × market era: no verified extra effect | G/free; K-L | Low |
| Anytime TD | No verified primary price-calibration/ROI estimate retained | Player role × red-zone depth × rushing/receiving TD × price bucket: no quantified evidence found | B+S/free outcomes, Q prices; no dedicated NFL TD model found | Low |
| Mike Clay projections | No verified matched-close projection accuracy estimate | Player/stat/role/horizon error versus sportsbook: no quantified evidence found | ESPN projections, historical export price unverified; No | Low |
| Snap share stability | No universal snap-to-yard coefficient verified; measured-route differences matter | WR outside/slot, blocking/receiving TE, early/pass-down/goal-line RB: no quantified snap coefficient | `load_snap_counts()` via PFR/nflverse; public download; K-S snaps, K-R proxy | High measurement caveat |
| Rest-day micro-buckets | Published estimates group calendar/practice categories rather than every duration [E01,E18] | Separate 0/1/2/3+ off-day player-prop coefficients: no quantified evidence found; days between games and off-days must not be mixed | G/free; K-G generic rest | High distinction |
| International games | No verified independent effect on props or ATS returns | Country/venue, departure/arrival, consecutive overseas games, bye after travel: no quantified evidence found | G/free; neutral venue only in game model | Low |
| Divisional underdogs | Local rematch-total test is a different hypothesis [L02] | Dog × home/road × first/rematch × spread/total bucket: no verified primary incremental coefficient adopted | G/free; K-L rematch only | Low |
| Altitude | Punt effect verified [E20] | Denver field-goal success by distance/wind, conditioning and pass/rush effects: no quantified evidence found here | B+W+G; No | Medium punt; Low other |
| Blowout / personnel / absences | Historical script pricing table verified [P06]; no causal substitution coefficient | Quarter × actual margin × expected spread; personnel formation; vacated routes; named backup: no quantified evidence found | B+F+I+Q; K-R/K-Q proxy only | Low coefficient |

## Implications for our app

**High confidence — preserve the rejection history.** `research/PAPERS_REVIEW.md` and `research/STRATEGY_CONCLUSIONS.md` support the opportunity-chain and matched-line comparison framing [L01]. `research/NEGATIVE_RESULTS.md`, the edge-lab hypothesis/result files, and `research/projection/RESULTS.md` reject or leave untestable many attractive variants [L02–L04]. A new literature citation does not make an old rejected local model a fresh experiment. No code promotion follows from this register.

**Medium confidence — the effects large enough to investigate are conditional opportunity shocks and outdoor wind, not generic rest bonuses.** The study's post-change bye estimate **+.31 points** is much smaller than its old **+2.21-point** effect, and the market already gives **+.97** [E01]. The wind vendor reports totals changes **−2.6 / −4.0 points** in its moderate/strong bands and QB changes **−6.4 / −6.3 yards**, with a much larger but thin and internally problematic tail [E03–E04]. Those are candidates for forecast-time sensitivity analysis, not additional deductions from a market total that may already include weather.

**High confidence — no universal “typical line SD” was verified.** A sportsbook line is a threshold, not a random variable with a supplied standard deviation. Relevant comparisons are (a) outcome/residual SD at that stat, role and line, (b) uncertainty in the feature's estimated effect, and (c) the residual after market repricing. Our local projection table reports primary MSE **3.75368 receptions²**, **719.81678 receiving yards²**, **842.55767 rushing yards²** [L04]. Arithmetic square roots give residual RMSE about **1.94 receptions / 26.83 receiving yards / 29.03 rushing yards** [L04, derived]; RMSE is not automatically SD and these are model errors on selected populations, not universal sportsbook noise. There is no comparable validated passing-yard or totals residual scale in that local table. Do not compare QB wind yardage to WR receiving RMSE.

**Medium confidence — opportunity error can be material.** The local oracle-opportunity experiment reduces receptions MSE **3.75368→.98433**, receiving yards **719.81678→390.16874**, and rushing yards **842.55767→409.14349** [L04]. These are hindsight upper-bound diagnostics, not attainable gains or betting returns. They support measuring routes and role changes; they do not support predicting actual current targets from future boxes.

**Low confidence — plausibly incompletely priced candidates:** late role/news redistribution, quote latency after a roof/forecast revision, and low-threshold or secondary-route props motivated by P03–P05. The old charts offer a reason to test these cells; no cited modern test establishes their residual value. **High confidence:** use archived news/forecasts/routes and same-strike paired odds to compare a market-only forecast with a predeclared market-plus-factor forecast. Check proper scores, executable return, uncertainty and independent future games before taking money risk. Referee narratives, generic international adjustments and blind divisional-dog rules remain unsupported.

## Sources

All listed external URLs were fetched/opened during this pass. “Opened” verifies access and observed contents, not study correctness. Search snippets alone were not used to invent effects. Documentation with no reliable publication date is labeled n.d.; access date is the research date. Original chart images count as separately verified source artifacts; they are not independent studies.

| ID | Author(s), year, title, venue, URL | Verification note |
|---|---|---|
| E01 | Lopez, Michael J.; Bliss, Thompson (2024). *Bye-bye, bye advantage: estimating the competitive impact of rest differential in the National Football League*. Frontiers in Behavioral Economics. https://www.frontiersin.org/journals/behavioral-economics/articles/10.3389/frbhe.2024.1479832/full | Opened full text/tables via web and Firecrawl; numeric estimates read. |
| E02 | Borghesi, Richard (2008). *Weather biases in the NFL totals market*. Applied Financial Economics. https://www.researchgate.net/publication/24071150_Weather_biases_in_the_NFL_totals_market | Opened author-uploaded full text, including tables; source's significance discrepancies noted. |
| E03 | OverUnderWeather Research Desk (2026). *NFL QB Passing Yards in Wind: 20 Seasons of Starts*. OverUnderWeather. https://overunderweather.com/research/nfl-qb-passing-wind-study | Opened full article/table via Firecrawl and web. Reviewer named on page is not treated as study author. Internal sample defects noted. |
| E04 | OverUnderWeather Research Desk (2026). *NFL Wind and Totals Study: How Much Wind Cuts Scoring*. OverUnderWeather. https://overunderweather.com/research/nfl-wind-totals-study | Opened full table and methods via web; underlying private archive not audited. |
| E05 | Bruchhaus, Sam (2025). *Sticky Football Stats: Predictive NFL Metrics*. SumerSports. https://sumersports.com/the-zone/sticky-football-stats-predictive-nfl-metrics/ | HTTP 200; article text read, reused first-pass citation rechecked. |
| E06 | Bryan, Joseph (2024). *Refining “Coach, I was open,” a model comparing actual vs. predicted target shares*. PFF. https://www.pff.com/news/nfl-refining-coach-i-was-open-a-model-comparing-actual-vs-predicted-target-shares | HTTP 200; numerical article text read; proprietary model not independently reproduced. |
| E07 | Eager, Eric; Chahrouri, George (2018). *Edge vs Interior: Which pass-rusher reigns supreme*. PFF. https://www.pff.com/news/pro-edge-vs-interior-which-pass-rusher-reigns-supreme | Opened full numerical text/tables via web. |
| E08 | Eager, Eric; Chahrouri, George (2018). *The stability of play from a clean pocket by NFL QBs*. PFF. https://www.pff.com/news/pro-pff-forecast-the-stability-of-play-from-a-clean-pocket-by-nfl-qbs | Opened full accessible text via web. |
| E09 | Riske, Timo (2019). *PFF Data Study: Passing performance against man and zone coverage*. PFF. https://www.pff.com/news/nfl-pff-data-study-passing-performance-against-man-and-zone-coverage | Opened text and methods via web; correlation graphic not numerically transcribed. |
| E10 | Hoopes, Stephen (2024). *The Most Predictable Wide Receiver Stats*. 4for4. https://www.4for4.com/2024/preseason/most-predictable-wide-receiver-stats | Opened full text/tables via web, Firecrawl and HTTP 200. |
| E11 | Hoopes, Stephen (2024). *The Most Predictable Running Back Stats*. 4for4. https://www.4for4.com/2024/preseason/most-predictable-running-back-stats | HTTP 200; full tables and qualification read; author byline verified. |
| E12 | Hoopes, Stephen (2024). *The Most Predictable Tight End Stats*. 4for4. https://www.4for4.com/2024/preseason/most-predictable-tight-end-stats | HTTP 200; full tables and qualification read; author byline verified. |
| E13 | Hoopes, Stephen (2024). *The Most Predictable Quarterback Stats*. 4for4. https://www.4for4.com/2024/preseason/most-predictable-quarterback-stats | HTTP 200; full tables and qualification read; author byline verified. |
| E14 | Benz, Luke S.; Bliss, Thompson J.; Lopez, Michael J. (2024). *A comprehensive survey of the home advantage in American football*. arXiv. https://arxiv.org/abs/2401.16392 | Abstract opened; linked PDF fetched HTTP 200 and read in-memory with pdftotext; not abstract-only for cited estimate. |
| E15 | Szabó, Dávid Zoltán; Pérez Ruiz, Diego Andrés (2021). *Does home advantage without crowd exist in American football?* arXiv. https://arxiv.org/html/2104.11595v1 | Full HTML retrieved via Firecrawl; table contains other historical inconsistencies, so only selected reported rows retained. Observational, not causal. |
| E16 | Smith, Roger S.; Efron, Bradley; Mah, Cheri D.; Malhotra, Atul (2013). *The impact of circadian misalignment on athletic performance in professional football players*. Sleep. https://escholarship.org/content/qt94b368vf/qt94b368vf_noSplash_aff73e5cd484698d11305e76215b680b.pdf | Opened full author manuscript PDF via web; publication metadata independently located in PubMed. Push-count inconsistency disclosed. |
| E17 | Roy, Jonathan; Forest, Geneviève (2018; online 2017). *Greater circadian disadvantage during evening games for the National Basketball Association (NBA), National Hockey League (NHL) and National Football League (NFL) teams travelling westward*. Journal of Sleep Research. https://pubmed.ncbi.nlm.nih.gov/28568314/ | Opened PubMed; **abstract only**. |
| E18 | Perez, Jose R.; Burke, Jonathan; Zalikha, Leo; Damodar, Dhanur; Geller, Joseph S.; Buskard, Andrew N. L.; Kaplan, Lee D.; Baraga, Michael G. (2020). *The Effect of Thursday Night Games on In-Game Injury Rates in the National Football League*. American Journal of Sports Medicine. https://pubmed.ncbi.nlm.nih.gov/32412782/ | Firecrawl retrieved PubMed abstract despite intermittent web failures; **abstract only**. |
| E19 | Mack, Christina D.; Hershman, Elliott B.; Anderson, Robert B.; Coughlin, Michael J.; McNitt, Andrew S.; Sendor, Rachel R.; Kent, Richard W. (2019; online 2018). *Higher Rates of Lower Extremity Injury on Synthetic Turf Compared With Natural Turf Among National Football League Athletes: Epidemiologic Confirmation of a Biomechanical Hypothesis*. American Journal of Sports Medicine. https://pubmed.ncbi.nlm.nih.gov/30452873/ | Opened PubMed; **abstract only**; no invented injury-subtype coefficients. |
| E20 | Pasteur, R. Drew; Howerton, Emily; Pozderac, Preston; Young, Stuart; Moore, Jonathan (2018). *A flight-based metric for evaluating NFL punters*. Journal of Sports Analytics. https://journals.sagepub.com/doi/10.3233/JSA-180164 | Opened numerical full-text excerpt including altitude section via web; no betting test. |
| E21 | Borghesi, Richard (2007). *The home team weather advantage and biases in the NFL betting market*. Journal of Economics and Business. https://www.sciencedirect.com/science/article/pii/S0148619506001019 | Opened abstract/preview; **abstract/summary only** for requested bucket effects. SSRN full PDF blocked; no coefficients copied from memory. |
| E22 | Paul, Rodney J.; Weinbach, Andrew P. (2002). *Market Efficiency and a Profitable Betting Rule: Evidence From Totals on Professional Football*. Journal of Sports Economics. https://www.researchgate.net/publication/227358040_Market_Efficiency_and_a_Profitable_Betting_Rule_Evidence_From_Totals_on_Professional_Football | Opened landing page; **abstract only**; full tables not retrieved. |
| E23 | Paul, Rodney J. (2017). *The Impact of Atmospheric Conditions on Actual and Expected Scoring in the NFL*. International Journal of Sport Finance. https://journals.sagepub.com/doi/10.1177/155862351701200102 | Opened publisher abstract; **abstract only**. |
| E24 | Levitt, Steven D. (2004). *Why are gambling markets organised so differently from financial markets?* Economic Journal. https://pricetheory.uchicago.edu/levitt/Papers/LevittWhyAreGamblingMarkets2004.pdf | Opened full PDF via web and HTTP 200; Table 3 read, contest bets distinguished from independent games. |
| E25 | Szalkowski, Greg; Nelson, Michael L. (2012). *The Performance of Betting Lines for Predicting the Outcome of NFL Games*. arXiv. https://arxiv.org/abs/1211.4000 | Opened arXiv abstract; **abstract only**; selected dog count not available there. |
| E26 | Boyd, Jimmy (2023). *NFL Key Numbers for the Season: Most Common in Football Betting*. Boyd's Bets. https://www.boydsbets.com/nfl-key-numbers/ | Opened full frequency/buy tables; historical endpoints incompletely specified; second-half denominator defect excluded. |
| E27 | Boyd, Jimmy (2025). *Strategy to Gambling on NFL Football Teaser Cards & Winning Payouts*. Boyd's Bets. https://www.boydsbets.com/nfl-teasers/ | Opened full tables via web/HTTP; secondary Wong discussion, original book not read. |
| E28 | nflfastR contributors / Baldwin, Ben (n.d.). *Add expected pass columns — add_xpass*. nflfastR documentation. https://nflfastr.com/reference/add_xpass.html | Official reference opened via web; effect size not supplied by documentation. |
| E29 | Hermsmeyer, Josh (2018 as displayed). *Why Receiver Air Yards Matter*. NBC Sports / Rotoworld. https://www.nbcsports.com/fantasy/football/news/article-numbers-why-receiver-air-yards-matter | Reopened via web; WOPR definition only reused; older examples predate displayed metadata. |
| E30 | FiveThirtyEight contributors (n.d.). *nfl-elo-game, forecast.py*. GitHub source. https://raw.githubusercontent.com/fivethirtyeight/nfl-elo-game/master/forecast.py | HTTP 200; source read. This older plain-Elo implementation does not verify enhanced methodology constants. |
| P00 | Brown, Ben (2022). *NFL Betting 2022: Midseason player prop performance review*. PFF. https://www.pff.com/news/nfl-betting-2022-midseason-player-prop-performance-review | Full article opened via Firecrawl; original linked image charts separately fetched and visually inspected below. |
| P01 | Brown, Ben / PFF (2022). *Prop results by category*, chart in P00. PFF. https://media.pff.com/2022/11/unnamed-16.png | HTTP 200; image visually read. |
| P02 | Brown, Ben / PFF (2022). *Prop results by category and position*, chart in P00. PFF. https://media.pff.com/2022/11/unnamed-18-1.png | HTTP 200; image visually read. |
| P03 | Brown, Ben / PFF (2022). *Prop results by yardage bucket*, chart in P00. PFF. https://media.pff.com/2022/11/unnamed-25-1.png | HTTP 200; image visually read. |
| P04 | Brown, Ben / PFF (2022). *Prop results by category and WR position rank*, chart in P00. PFF. https://media.pff.com/2022/11/unnamed-19-1.png | HTTP 200; image visually read including rank definition. |
| P05 | Brown, Ben / PFF (2022). *Prop results by category and HB position rank*, chart in P00. PFF. https://media.pff.com/2022/11/unnamed-20-1.png | HTTP 200; image visually read including rank definition. |
| P06 | Brown, Ben / PFF (2022). *Prop results by category and pregame spread*, chart in P00. PFF. https://media.pff.com/2022/11/unnamed-21-1.png | HTTP 200; image visually read. |
| D01 | nflverse contributors (n.d.). *Load Play By Play*. nflreadr. https://nflreadr.nflverse.com/reference/load_pbp.html | HTTP 200; official loader reference fetched. |
| D02 | nflverse contributors (n.d.). *Load Player Level Stats*. nflreadr. https://nflreadr.nflverse.com/reference/load_player_stats.html | HTTP 200; official loader reference fetched. |
| D03 | nflverse contributors (n.d.). *Load Game/Schedule Data*. nflreadr. https://nflreadr.nflverse.com/reference/load_schedules.html | HTTP 200; official loader reference fetched. |
| D04 | nflverse contributors / FTN / NFL Next Gen Stats (n.d.). *Load Participation Data*. nflreadr. https://nflreadr.nflverse.com/reference/load_participation.html | HTTP 200; reference fetched; historical availability is not in-season route coverage. |
| D05 | nflverse contributors / FTN (n.d.). *Load FTN Charting Data*. nflreadr. https://nflreadr.nflverse.com/reference/load_ftn_charting.html | HTTP 200; official reference fetched. |
| D06 | nflverse contributors / Pro Football Reference (n.d.). *Load Advanced Stats from PFR*. nflreadr. https://nflreadr.nflverse.com/reference/load_pfr_advstats.html | HTTP 200; official reference fetched. |
| D07 | nflverse contributors (n.d.). *Load Officials*. nflreadr. https://nflreadr.nflverse.com/reference/load_officials.html | HTTP 200; official reference fetched. |
| D08 | nflverse contributors (n.d.). *Load Injury Reports*. nflreadr. https://nflreadr.nflverse.com/reference/load_injuries.html | HTTP 200; official reference fetched; archive coverage not independently certified. |
| D09 | nflverse contributors / NFL Next Gen Stats (n.d.). *Load Player Level Weekly NFL Next Gen Stats*. nflreadr. https://nflreadr.nflverse.com/reference/load_nextgen_stats.html | HTTP 200; official reference fetched. |
| D10 | National Weather Service (n.d.). *API Web Service*. NOAA/NWS. https://www.weather.gov/documentation/services-web-api | HTTP 200; official service documentation fetched. |
| D11 | Open-Meteo (n.d.). *Historical Weather API*. Open-Meteo. https://open-meteo.com/en/docs/historical-weather-api | HTTP 200; documented historical endpoint fetched. |
| D12 | Open-Meteo (n.d.). *Pricing*. Open-Meteo. https://open-meteo.com/en/pricing | HTTP 200; noncommercial/commercial distinction; no monthly feed price asserted. |
| D13 | NFLPenalties.com (n.d.). *NFL Penalties*. NFLPenalties.com. https://www.nflpenalties.com/ | HTTP 200; public site fetched; no verified bulk API or causal betting-return estimate. |
| L01 | Repository research authors (2026). *Papers Review*; *Strategy Conclusions*. Local research. `research/PAPERS_REVIEW.md`; `research/STRATEGY_CONCLUSIONS.md` | Read/search on disk; external links actually reused are reverified above. |
| L02 | Repository edge-lab authors (2026). *Game-market hypotheses and results*. Local research. `research/edge_lab/HYPOTHESES_GAMES.md`; `research/edge_lab/RESULTS_GAMES.md` | Read/search on disk; rule identities checked against `edge_lab/games_rules.py::trigger`. Local results have provenance/era limitations stated in the report. |
| L03 | Repository research authors (2026). *Negative Results*; *Edge Lab hypotheses/results* and round-two files. Local research. `research/NEGATIVE_RESULTS.md`; `research/edge_lab/HYPOTHESES.md`; `research/edge_lab/HYPOTHESES_R2.md`; `research/edge_lab/RESULTS.md`; `research/edge_lab/RESULTS_R2.md` | Read/search on disk; rejection/untestable status preserved, no model rerun. |
| L04 | Repository projection authors (2026). *Projection v4 — preregistered local study*. Local research. `research/projection/RESULTS.md` | Read on disk; numeric MSEs transcribed; RMSE is explicitly derived arithmetic, not new empirical study. |

**Verified external source artifacts: 50 (including 6 original chart images; these are not 50 independent studies). Local source groups: 4.**
