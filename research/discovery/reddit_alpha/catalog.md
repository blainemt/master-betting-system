# Reddit Sports Analytics Alpha Catalog

Generated 2026-12-28T10:59:09-08:00 by harvest_reddit_alpha.py. Threads scored: 6350. Subreddits: 400.

## 1. BUM (Baseball Umpire Metric) — r/Sabermetrics thread 1yja7zz (posted Dec 12 2026, u/Medium-Green-7282)

Source thread: https://www.reddit.com/r/Sabermetrics/comments/1yja7zz/built_a_new_umpire_skill_stat_bum_baseball_umpire/
Full post + comments saved: raw/bum_thread.txt (read via ScrapeCreators/Alexandria because reddit.com returns 403 to direct Python and Firecrawl refuses reddit.com).
Site (no GitHub repo linked): https://umpiremetrics.com/methodology/ , https://umpiremetrics.com/leaderboard/ , https://umpiremetrics.com/metric-stability-r-values/ (saved in raw/um_*.md).

**What it measures.** Home-plate umpire skill on taken pitches, separated from pitch difficulty. Built on 2022–2026 MLB data, 12,130 regular-season games, 1.85M called pitches (439k close edge pitches).

**Geometry / data.** Pitches evaluated at MLB's 8.5-inch mid-plate ABS zone, batter-height-specific top/bottom (27.0%–53.5% of height). Signed edge distance d is measured from the outer ball-touch boundary (rulebook box + 1.45 in ball radius, rounded corners): d > 0 true strike, d < 0 true ball. Grades use the umpire's ORIGINAL call before any 2026 ABS challenge overturn (recovered from MLB challenge logs).

**League difficulty curve g.** League-average umpire accuracy at each quarter-inch of edge distance, fit separately per season, per batter-relative edge (top/bottom/inside/outside) and per ball vs strike side. At the edge g ≈ 50%; ~1.5–2 in away g > 90%. "Close" = g < 90%; ~75% of takes are routine.

**Formulas.**
- CALL (Calls Above League Line), linear: pitch CALL = (1 if correct else 0) − g. Zero = league average.
- SELL (Strikes Exceeding League Line, framing susceptibility), on close balls off the plate only: pitch SELL = (1 if called strike else 0) − league strike rate at that spot. Positive = buys framing / expands zone.
- BUM Raw ("proper surprisal skill"): each miss is weighted by −ln(1 − g), i.e. log-loss style. BUM Raw (%) = 100 × (1 − actual weighted misses / expected MLB weighted misses). 0% = MLB average; +100% = perfect ABS zone. Missing a 99% routine pitch costs ~6.6× missing a 50/50 edge pitch.
- BUM grade: BUM Raw mapped to a 50–99 school grade (75 = C = MLB average; A ≥ +14% season BUM Raw; F < −14%). Anchored at 50 by fictional replacement umpire "Randy Guesserman" (~90.1% raw accuracy while coin-flipping edges).
- Sub-pieces: Zone & Routine Skill (BUM on true strikes + obvious balls, g ≥ 0.90) vs SELL (close balls off the plate). Also 4-edge bias, extra vs squeezed strikes, WPA / expected-runs impact ("Went Their Way").

**Stability (why it beats raw accuracy / UmpScorecards-style grades).** 326 back-to-back umpire-seasons:
| metric | within-season odd/even r | year-over-year r |
|---|---|---|
| BUM | 0.748 | 0.709 (site update: BUM Raw YoY 0.726) |
| CALL | 0.725 | 0.647 |
| Zone & Routine | 0.687 | 0.639 |
| Raw accuracy | 0.661 | 0.551 |
| SELL | 0.751 | 0.550 |
BUM predicts next year's CALL (r = 0.676) better than CALL predicts itself (0.647). Criticisms of incumbents: raw accuracy compresses all umps into a ~2.5% band; single-game "consistency" grades reward an umpire against his own biased zone.

**Comment findings worth keeping.**
- SELL drifts within a season (1H vs 2H ceiling 0.671 vs odd/even 0.765) and drops again over the winter; BUM shows no drift. Catcher-pool turnover, league-line centering and ABS did not explain it; true SELL spread across umpires compressed 28% since 2023 (4.71 → 3.40 SD).
- 2026 ABS: umpires opened 2026 calling their 2025 edge (r = 0.608) then reshuffled after the All-Star break (r = 0.393); 2026→2027 is the real test.
- Pitch physics difficulty model: low curveballs just below the zone get +8.2 extra misses/100 close pitches; sweepers +4.5 and cutters +3.3 just off the outside corner; sinkers +6.0 just off the inside edge. Day games 0.7–1.0 misses/100 sharper than night games. Adding batter height improves call prediction but lowers YoY stability (excuses fixed-box umpires).
- Umpires have no separate fastball vs breaking-ball skill (true r = 0.92); what repeats is WHERE their zone sits (edge tilt, r = 0.65–0.90).
- Pitcher called-strike deception is repeatable (r = 0.65 odd/even): Quantrill +8.9, Webb +8.6, Singer +8.4, Hendricks +7.7, Cease +7.1, Tyler Rogers +6.9 extra called strikes per 100 close pitches.

**How to use for MLB 2027 (season starts ~late March 2027).**
1. Pregame umpire assignment is published ~1–2 days ahead; join plate umpire → prior-season BUM Raw, SELL/100 and 4-edge tilt (outside vs top/bottom), all available before first pitch.
2. Strikeout props / pitcher K floors: a low-BUM or high-SELL umpire with an expanded edge raises called strikes → more Ks, fewer walks. Walk props and pitcher BB move the opposite way. Test as a small adjustment on K and BB distributions, especially for pitchers whose arsenal matches the deception list (sinker/slider heavy).
3. Totals / F5 totals: expanded zones → fewer walks, more called strikes → slightly lower run expectancy; tight/low-SELL umpires → more walks → higher totals. Effect is small per game; useful as a tiebreaker on extreme tail totals (e.g. NO on very high alt totals) rather than a standalone edge.
4. Hits props: called-strike inflation lowers BABIP-driven hits slightly; low priority.
5. Because ABS challenges exist in 2026+, grade and model the ORIGINAL call, and treat second-half 2026 umpire behavior as the prior for 2027.
6. Rebuild locally from Statcast (pitch location, plate_x/plate_z, sz_top/sz_bot, description, umpire if available) so the feature is strictly pregame; do not scrape the site as a live dependency without checking terms.

**Cross-sport official-skill analogues (same recipe: difficulty-adjusted, severity-weighted accuracy + tendency components, checked for YoY stability).**
- NBA: crew foul-rate and total tendency. r/SportsAnalytics 1ruguog mapped every 2025-26 crew chief: Ed Malloy games averaged +10.9 points vs the posted total, Mark Lindsay −10.0 (min 10 games). r/sportsbook u8t9fp points to official.nba.com/referee-assignments and swishanalytics referee pages; r/NBAanalytics 1q52cdh "NBA Referee Analytics" (The Donaghy Effect). Build: crew fouls/48, FTA/48, home/away foul differential, O/U record vs closing total, shrunk to crew mean; use for totals tails and foul-driven scoring floors. NBA Last-Two-Minute reports give correctness labels (like ABS) for a BUM-style accuracy grade.
- NFL: referee crew penalty rate, penalty yards/game, offensive vs defensive holding/DPI lean, home bias; feeds totals (penalty yardage extends drives) and can move alt totals. Threads found are mostly fan complaints, so build from play-by-play penalty flags + crew assignments.
- NHL: referee crew minor-penalty rate (power plays per game) and penalty differential; PP rate drives goals, so high-penalty crews raise P(Over) and hurt "NO Over 9.5" tail boosters. Use crew penalty rate as a veto/confirm filter on NHL tail-total legs.
- Soccer: referee cards/fouls per match and penalty award rate; affects card markets and totals modestly.
- Common validation: YoY correlation ≥ 0.5 after shrinkage, chronological split, and benchmark vs closing totals before using as a leg filter.

## 2. Top actionable discoveries across the harvest

| # | Sport | Discovery | Thread | Integration note |
|---|---|---|---|---|
| 1 | MLB | BUM / CALL / SELL umpire skill | r/Sabermetrics 1yja7zz | See section 1; umpire K/BB/total adjustment |
| 2 | MLB | ABS challenge EV model (WE × overturn prob by location + umpire tendency × conservation cost), Bayesian version | r/Sabermetrics 1so3tp9, preprint https://zenodo.org/records/19614458 | Umpire miss-zone maps by location = per-umpire edge tilt |
| 3 | NBA | Crew chief O/U tendencies (+10.9 / −10.0 pts vs total) | r/SportsAnalytics 1ruguog | NBA totals tail filter |
| 4 | NFL | 50-model walk-forward XGBoost O/U ensemble, bet only on top-3 consensus; commenter found ranking leakage + hindsight bin selection | r/algobetting 1r21vru, github.com/thadhutch/sports-quant | Leakage audit checklist: trace every feature to availability time; shuffled-feature sanity test |
| 5 | Soccer | Zero-leakage market-residual framework, 17,676 matches, 11 seasons, Pinnacle opening lines; ML failed to beat 1X2 | r/algobetting 1yeruvy, github.com/enzo111-qcoder/football-market-residual-quant | Market-implied baseline + residual model pattern |
| 6 | Soccer | 85,018 matches / 1,047 leagues: do dropping odds predict outcomes (CLV sample) | r/algobetting 1yu2o2d, github.com/celal-ay/oddsquant-football-clv-sample | Steam / line-move signal test |
| 7 | Soccer | Live-logged Poisson/xG model, 554+ live picks; author later corrected hidden league exclusions | r/algobetting 1s66qzz | Grade only pre-kickoff logged picks; audit filters |
| 8 | Soccer | Calibration-first XGBoost 1X2 with isotonic calibration, Brier published | r/Footballanalytics 1tldcqg | Isotonic calibration on leg probabilities |
| 9 | NBA | Deterministic props model: 10–20 game rolling windows, guard/forward × starter/bench defensive splits, drop days-rest, scrub NBA Cup games | r/algobetting 1rsftm6 | Feature pruning ideas; claimed 65% props needs verification |
| 10 | NBA/NFL | Prop-model lessons: optimize log-loss not backtest ROI, leakage guard by date-cut replay | r/algobetting 1hw38vo | Already aligned with our walk-forward rules |
| 11 | Multi | ~1,000 NN configs across 34 markets: almost everything failed OOS | r/algobetting 1upss5h | Negative result; supports market baseline |
| 12 | Multi | 15M historical odds comparisons, no validated edge | r/algobetting 1yf7jy5 | Negative result |
| 13 | PredMkt | Ten ways to beat Polymarket, all failed (paper) | r/PredictionMarkets 1ubletl, research.marvoproduction-apps.de/can-you-beat-polymarket/ | Calibration reference |
| 14 | PredMkt | 12 LLMs on historical prediction markets, none beat market | r/dataisbeautiful 1xngnab, arxiv.org/abs/2609.28876 | — |
| 15 | Kalshi | Selling 1–10¢ longshots: takers ~breakeven after fees, makers +1.9%/$ on Kalshi | r/PredictionsMarkets 1xk9jdd | Tail pricing; relevant to extreme-leg pricing |
| 16 | Kalshi/PM | 13,540 live NFL/NBA/CFB lines across Kalshi, Polymarket US, Novig, ProphetX vs FD/DK/Pinnacle fair | r/kalshi 1yoy7r6 | Cross-venue price comparison |
| 17 | Kalshi | Kalshi 15-min BTC priced as short-dated option | r/PredictionMarkets 1webj51 | Options-implied probability method |
| 18 | MLB | Pitcher suppression ranking with combinatorial entropy uncertainty | r/Sabermetrics 1sf6qac, github.com/Murray2061/Bernoullis-on-the-Mound | Pitcher K / hits-allowed floors |
| 19 | MLB | Player ELO from Statcast | r/Sabermetrics 1qq15wf, github.com/jacobrichey/playerElo_2019 | Form rating |
| 20 | MLB | Next-pitch type prediction scored live on 50,760 pitches | r/Sabermetrics 1vor5l5 | Pitch-mix priors |
| 21 | MLB | Pitcher deception score from Statcast delivery | r/Sabermetrics 1jkdlwp, github.com/pancaketoes/Pitcher-Deception-Score | Pairs with BUM called-strike deception |
| 22 | MLB | Pitcher Degradation Index (fatigue) | r/Sabermetrics 1vmszp5, github.com/isaac-ciravolo/fatigueDetector | Pitcher pull / bullpen transition |
| 23 | MLB | Bullpen innings model: books weakest when bullpen enters | r/Sabermetrics 1w0d9kh | Bullpen fatigue for totals |
| 24 | MLB | NineLens open-source Statcast analytics | r/Sabermetrics 1xd3wpm, github.com/timothyf/ninelens | Data tooling |
| 25 | MLB | Pitch-level sim calibrated to league rates | r/Sabermetrics 1y3luqm | Simulation calibration |
| 26 | NBA | TRV+ per-touch offensive engine metric | r/NBAanalytics 1p1igj2, github.com/idontcare189/TVRPlus | Usage / creation |
| 27 | NBA | PRISM impact model (blends RAPM) | r/NBAanalytics 1u9hq8b | Player impact |
| 28 | NCAAB | C-ARC college adjusted regularized contribution | r/NBAanalytics 1ukyjqa | Research-only (NCAAB excluded from Kalshi parlays) |
| 29 | NFL | How much one NFL game tells us; momentum/slumps studies | r/NFLstatheads 1m8z91, 12t6lj | Shrink early-season ratings |
| 30 | NFL | Monte Carlo NFL OT strategy under new rules | r/SportsAnalytics 1qj8l2c | OT total tails |
| 31 | NFL | nflfastpy / nfl-data-pipeline | github.com/fantasydatapros/nflfastpy, github.com/thadhutch/nfl-data-pipeline | Data tooling |
| 32 | Tennis | Tennis analysis series; backtest-vs-live leak on ATP/Challenger Elo model | r/algobetting ujmpv7, 11v0289, 1yjxg2q | Surface Elo + serve/return |
| 33 | Multi | +EV system with Pinnacle power de-vig + Kalshi/Polymarket US | r/algobetting 1ymk169 | Devig method |
| 34 | Multi | CLV discussions: missing Pinnacle closes, props closes | r/algobetting 1yio09t, 1yrg6bw, 1r2hqhh | CLV grading |
| 35 | NBA | nba_api, nba-sql, NBAdbToolbox, NBAScrapR | github.com/swar/nba_api, github.com/mpope9/nba-sql, github.com/jakesjordan00/NBAdbToolbox | Data tooling |

Caveat: most "profitable model" posts are self-reported; several were challenged in comments for leakage or variance. Treat as idea sources, validate walk-forward against closing lines / Kalshi asks.

## Harvest coverage

| subreddit | threads | high-signal (>=12) | with comments |
|---|---|---|---|
| r/Sabermetrics | 1217 | 162 | 23 |
| r/NBAanalytics | 771 | 86 | 12 |
| r/fantasybaseball | 361 | 4 | 0 |
| r/NFLstatheads | 295 | 26 | 1 |
| r/algobetting | 277 | 76 | 18 |
| r/sportsbook | 268 | 9 | 0 |
| r/fantasybball | 257 | 3 | 0 |
| r/kalshi | 236 | 12 | 0 |
| r/Polymarket | 186 | 11 | 1 |
| r/nbadiscussion | 165 | 6 | 0 |
| r/fantasyfootball | 164 | 7 | 0 |
| r/SportsAnalytics | 143 | 20 | 2 |
| r/nba | 112 | 2 | 1 |
| r/CollegeBasketball | 107 | 2 | 0 |
| r/PredictionMarkets | 104 | 19 | 2 |
| r/sportsbetting | 87 | 4 | 0 |
| r/Tennis | 82 | 1 | 0 |
| r/fantasyhockey | 81 | 3 | 0 |
| r/CFB | 78 | 0 | 0 |
| r/hockey | 59 | 0 | 0 |
| r/MMA | 55 | 0 | 0 |
| r/statistics | 50 | 0 | 0 |
| r/Metaculus | 49 | 5 | 0 |
| r/footballtactics | 49 | 3 | 0 |
| r/algotrading | 42 | 1 | 0 |
| r/nfl | 42 | 1 | 0 |
| r/baseball | 40 | 2 | 0 |
| r/quant | 40 | 1 | 0 |
| r/MachineLearning | 38 | 0 | 0 |
| r/datascience | 38 | 0 | 0 |
| r/AskStatistics | 38 | 0 | 0 |
| r/MMAanalytics | 30 | 0 | 0 |
| r/physicaltherapy | 28 | 0 | 0 |
| r/soccer | 27 | 1 | 0 |
| r/HockeyAnalytics | 25 | 0 | 0 |
| r/SportsMedicine | 25 | 0 | 0 |
| r/BaseballAnalytics | 21 | 0 | 0 |
| r/NFLv2 | 19 | 1 | 0 |
| r/PredictionsMarkets | 18 | 2 | 0 |
| r/10s | 18 | 0 | 0 |
| r/NFLNoobs | 16 | 0 | 0 |
| r/NBATalk | 14 | 0 | 0 |
| r/analytics | 13 | 0 | 0 |
| r/meteorology | 10 | 0 | 0 |
| r/nhl | 9 | 0 | 0 |
| r/dataengineering | 8 | 0 | 0 |
| r/LocalLLaMA | 7 | 0 | 0 |
| r/Footballanalytics | 6 | 4 | 0 |
| r/EVbetting | 6 | 1 | 0 |
| r/rstats | 6 | 0 | 0 |
| r/weather | 6 | 0 | 0 |
| r/FantasyPL | 6 | 0 | 0 |
| r/learnmachinelearning | 6 | 0 | 0 |
| r/travel | 6 | 0 | 0 |
| r/computervision | 5 | 0 | 0 |
| r/slatestarcodex | 5 | 0 | 0 |
| r/ParlayAPI | 5 | 0 | 0 |
| r/wnba | 5 | 0 | 0 |
| r/explainlikeimfive | 5 | 0 | 0 |
| r/mlb | 5 | 0 | 0 |
| r/hockeygoalies | 4 | 1 | 0 |
| r/sports_jobs | 4 | 1 | 0 |
| r/dataanalysis | 4 | 1 | 0 |
| r/webdev | 4 | 0 | 0 |
| r/datasets | 4 | 0 | 0 |
| r/ClaudeAI | 4 | 0 | 0 |
| r/billsimmons | 4 | 0 | 0 |
| r/hockeyrefs | 4 | 0 | 0 |
| r/LocalLLM | 4 | 0 | 0 |
| r/singularity | 4 | 0 | 0 |
| r/dataisbeautiful | 3 | 1 | 1 |
| r/AI_Agents | 3 | 0 | 0 |
| r/coolgithubprojects | 3 | 0 | 0 |
| r/Patriots | 3 | 0 | 0 |
| r/GreenBayPackers | 3 | 0 | 0 |
| r/Referees | 3 | 0 | 0 |
| r/SideProject | 3 | 0 | 0 |
| r/KansasCityChiefs | 3 | 0 | 0 |
| r/quantfinance | 3 | 0 | 0 |
| r/warriors | 3 | 0 | 0 |
| r/sixers | 3 | 0 | 0 |
| r/xxfitness | 3 | 0 | 0 |
| r/options | 3 | 0 | 0 |
| r/AskEconomics | 3 | 0 | 0 |
| r/Bogleheads | 3 | 0 | 0 |
| r/Basketball | 3 | 0 | 0 |
| r/ContractTax | 2 | 1 | 0 |
| r/BetWatch | 2 | 1 | 0 |
| r/technology | 2 | 1 | 0 |
| r/DynastyFF | 2 | 1 | 0 |
| r/sportsbettingzone | 2 | 0 | 0 |
| r/mltraders | 2 | 0 | 0 |
| r/MLQuestions | 2 | 0 | 0 |
| r/fivethirtyeight | 2 | 0 | 0 |
| r/DetroitRedWings | 2 | 0 | 0 |
| r/iosapps | 2 | 0 | 0 |
| r/opensource | 2 | 0 | 0 |
| r/excel | 2 | 0 | 0 |
| r/NewYorkMets | 2 | 0 | 0 |
| r/athletictraining | 2 | 0 | 0 |
| r/Bayes | 2 | 0 | 0 |
| r/ollama | 2 | 0 | 0 |
| r/collegehockey | 2 | 0 | 0 |
| r/coys | 2 | 0 | 0 |
| r/LiverpoolFC | 2 | 0 | 0 |
| r/basketballcoach | 2 | 0 | 0 |
| r/NBAstatsmuse | 2 | 0 | 0 |
| r/mlbdata | 2 | 0 | 0 |
| r/hermesagent | 2 | 0 | 0 |
| r/computerscience | 2 | 0 | 0 |
| r/Hydrology | 2 | 0 | 0 |
| r/ElegooSaturn | 2 | 0 | 0 |
| r/RocketLeagueEsports | 2 | 0 | 0 |
| r/bet365 | 2 | 0 | 0 |
| r/3d6 | 2 | 0 | 0 |
| r/OpenAI | 2 | 0 | 0 |
| r/CFBAnalysis | 2 | 0 | 0 |
| r/TeslaModelY | 2 | 0 | 0 |
| r/penguins | 2 | 0 | 0 |
| r/GoogleAnalytics | 2 | 0 | 0 |
| r/redsox | 2 | 0 | 0 |
| r/SanJoseSharks | 2 | 0 | 0 |
| r/ManchesterUnited | 2 | 0 | 0 |
| r/MLS | 2 | 0 | 0 |
| r/EdmontonOilers | 2 | 0 | 0 |
| r/OOTP | 2 | 0 | 0 |
| r/lakers | 2 | 0 | 0 |
| r/cognitiveTesting | 2 | 0 | 0 |
| r/wow | 2 | 0 | 0 |
| r/buildapc | 2 | 0 | 0 |
| r/OttawaSenators | 2 | 0 | 0 |
| r/steelers | 2 | 0 | 0 |
| r/pittsburgh | 2 | 0 | 0 |
| r/SafetyProfessionals | 2 | 0 | 0 |
| r/AppleWatch | 2 | 0 | 0 |
| r/NintendoSwitch | 2 | 0 | 0 |
| r/Mavericks | 2 | 0 | 0 |
| r/cars | 2 | 0 | 0 |
| r/QuantifiedSelf | 2 | 0 | 0 |
| r/dataanalyst | 2 | 0 | 0 |
| r/DMAcademy | 2 | 0 | 0 |
| r/evcharging | 2 | 0 | 0 |
| r/solotravel | 2 | 0 | 0 |
| r/LimitlessMarkets | 1 | 0 | 0 |
| r/worldinsights | 1 | 0 | 0 |
| r/NBAGossips | 1 | 0 | 0 |
| r/PlayerPropsTonight | 1 | 0 | 0 |
| r/sideprojects | 1 | 0 | 0 |
| r/reactjs | 1 | 0 | 0 |
| r/algorithmictrading | 1 | 0 | 0 |
| r/Forex | 1 | 0 | 0 |
| r/BillBurr | 1 | 0 | 0 |
| r/buffalobills | 1 | 0 | 0 |
| r/aiwars | 1 | 0 | 0 |
| r/HockeyStats | 1 | 0 | 0 |
| r/hockeycoaches | 1 | 0 | 0 |
| r/sportsgossips | 1 | 0 | 0 |
| r/Tombofannihilation | 1 | 0 | 0 |
| r/fantasypremierleague | 1 | 0 | 0 |
| r/ViralApps | 1 | 0 | 0 |
| r/passive_income | 1 | 0 | 0 |
| r/nbastats | 1 | 0 | 0 |
| r/BettorEdgeInsights | 1 | 0 | 0 |
| r/Torontobluejays | 1 | 0 | 0 |
| r/NFLForum | 1 | 0 | 0 |
| r/hawks | 1 | 0 | 0 |
| r/Longreads | 1 | 0 | 0 |
| r/NFLBETS | 1 | 0 | 0 |
| r/SPFootballLife | 1 | 0 | 0 |
| r/degoogle | 1 | 0 | 0 |
| r/resinprinting | 1 | 0 | 0 |
| r/nbatopshot | 1 | 0 | 0 |
| r/IMadeThis | 1 | 0 | 0 |
| r/defi | 1 | 0 | 0 |
| r/TeslaModel3 | 1 | 0 | 0 |
| r/leagueoflegends | 1 | 0 | 0 |
| r/complexsystems | 1 | 0 | 0 |
| r/askanything | 1 | 0 | 0 |
| r/MLBTheShow | 1 | 0 | 0 |
| r/CurseofStrahd | 1 | 0 | 0 |
| r/Pathfinder2e | 1 | 0 | 0 |
| r/LeagueArena | 1 | 0 | 0 |
| r/ValetonGP100users | 1 | 0 | 0 |
| r/0xPolygon | 1 | 0 | 0 |
| r/Donghua | 1 | 0 | 0 |
| r/rprogramming | 1 | 0 | 0 |
| r/OnlineSportsgame | 1 | 0 | 0 |
| r/AskProgramming | 1 | 0 | 0 |
| r/LLMDevs | 1 | 0 | 0 |
| r/NBA_Bets | 1 | 0 | 0 |
| r/LETFs | 1 | 0 | 0 |
| r/scifiwriting | 1 | 0 | 0 |
| r/teslainvestorsclub | 1 | 0 | 0 |
| r/reinforcementlearning | 1 | 0 | 0 |
| r/sports | 1 | 0 | 0 |
| r/longform | 1 | 0 | 0 |
| r/RagnarokOnline | 1 | 0 | 0 |
| r/sailing | 1 | 0 | 0 |
| r/OpenSourceAI | 1 | 0 | 0 |
| r/LLM | 1 | 0 | 0 |
| r/NoStupidQuestions | 1 | 0 | 0 |
| r/SillyTavernAI | 1 | 0 | 0 |
| r/programming | 1 | 0 | 0 |
| r/FFCommish | 1 | 0 | 0 |
| r/PowerAutomate | 1 | 0 | 0 |
| r/crystalpalace | 1 | 0 | 0 |
| r/3Dprinting | 1 | 0 | 0 |
| r/FloridaPanthers | 1 | 0 | 0 |
| r/Gunners | 1 | 0 | 0 |
| r/coursera | 1 | 0 | 0 |
| r/VibeCodersNest | 1 | 0 | 0 |
| r/CryptoCurrency | 1 | 0 | 0 |
| r/ClaudeCode | 1 | 0 | 0 |
| r/teslamotors | 1 | 0 | 0 |
| r/SameGameParlays | 1 | 0 | 0 |
| r/torontoraptors | 1 | 0 | 0 |
| r/Bruins | 1 | 0 | 0 |
| r/AdvancedRunning | 1 | 0 | 0 |
| r/FootballDataAnalysis | 1 | 0 | 0 |
| r/SneerClub | 1 | 0 | 0 |
| r/PremierLeague | 1 | 0 | 0 |
| r/BasketballTips | 1 | 0 | 0 |
| r/MBA | 1 | 0 | 0 |
| r/AFL | 1 | 0 | 0 |
| r/realmadrid | 1 | 0 | 0 |
| r/fplAnalytics | 1 | 0 | 0 |
| r/spss | 1 | 0 | 0 |
| r/Endfield | 1 | 0 | 0 |
| r/Model3 | 1 | 0 | 0 |
| r/vfx | 1 | 0 | 0 |
| r/vuejs | 1 | 0 | 0 |
| r/nrl | 1 | 0 | 0 |
| r/Database | 1 | 0 | 0 |
| r/AnaheimDucks | 1 | 0 | 0 |
| r/onguardforthee | 1 | 0 | 0 |
| r/horseracing | 1 | 0 | 0 |
| r/thetagang | 1 | 0 | 0 |
| r/codex | 1 | 0 | 0 |
| r/PWHL | 1 | 0 | 0 |
| r/FTC | 1 | 0 | 0 |
| r/Saints | 1 | 0 | 0 |
| r/AskPhysics | 1 | 0 | 0 |
| r/ControlTheory | 1 | 0 | 0 |
| r/matlab | 1 | 0 | 0 |
| r/academiceconomics | 1 | 0 | 0 |
| r/engineering | 1 | 0 | 0 |
| r/hockeyplayers | 1 | 0 | 0 |
| r/androidapps | 1 | 0 | 0 |
| r/Utah_Hockey | 1 | 0 | 0 |
| r/Nationals | 1 | 0 | 0 |
| r/NYYankees | 1 | 0 | 0 |
| r/gambling | 1 | 0 | 0 |
| r/barstoolsports | 1 | 0 | 0 |
| r/brdev | 1 | 0 | 0 |
| r/sandiego | 1 | 0 | 0 |
| r/bostonceltics | 1 | 0 | 0 |
| r/ussoccer | 1 | 0 | 0 |
| r/CharlotteHornets | 1 | 0 | 0 |
| r/WorldofTanks | 1 | 0 | 0 |
| r/playrust | 1 | 0 | 0 |
| r/unsloth | 1 | 0 | 0 |
| r/Cricket | 1 | 0 | 0 |
| r/LittleLeague | 1 | 0 | 0 |
| r/ProductManagement | 1 | 0 | 0 |
| r/WGU | 1 | 0 | 0 |
| r/NUFC | 1 | 0 | 0 |
| r/googlesheets | 1 | 0 | 0 |
| r/footballmanagergames | 1 | 0 | 0 |
| r/ArsenalFC | 1 | 0 | 0 |
| r/usmnt | 1 | 0 | 0 |
| r/RugbyAustralia | 1 | 0 | 0 |
| r/GoalieParents | 1 | 0 | 0 |
| r/Commodities | 1 | 0 | 0 |
| r/UKWeather | 1 | 0 | 0 |
| r/over60 | 1 | 0 | 0 |
| r/RPGdesign | 1 | 0 | 0 |
| r/AITAH | 1 | 0 | 0 |
| r/CFD | 1 | 0 | 0 |
| r/PhilosophyofScience | 1 | 0 | 0 |
| r/fantasyfootball_DE | 1 | 0 | 0 |
| r/TrueUnpopularOpinion | 1 | 0 | 0 |
| r/vibecoding | 1 | 0 | 0 |
| r/projecteternity | 1 | 0 | 0 |
| r/volleyball | 1 | 0 | 0 |
| r/tampabayrays | 1 | 0 | 0 |
| r/Padres | 1 | 0 | 0 |
| r/JellesMarbleRuns | 1 | 0 | 0 |
| r/tensorflow | 1 | 0 | 0 |
| r/WNBA365 | 1 | 0 | 0 |
| r/valkyries | 1 | 0 | 0 |
| r/privacy | 1 | 0 | 0 |
| r/BambuLab | 1 | 0 | 0 |
| r/cscareerquestions | 1 | 0 | 0 |
| r/SpicyFootballTakes | 1 | 0 | 0 |
| r/EASportsFC | 1 | 0 | 0 |
| r/AtlantaHawks | 1 | 0 | 0 |
| r/BlueLock | 1 | 0 | 0 |
| r/cosplayprops | 1 | 0 | 0 |
| r/3Dmodeling | 1 | 0 | 0 |
| r/naturalbodybuilding | 1 | 0 | 0 |
| r/running | 1 | 0 | 0 |
| r/pathoftitans | 1 | 0 | 0 |
| r/EA_NHL | 1 | 0 | 0 |
| r/Kiteboarding | 1 | 0 | 0 |
| r/onebag | 1 | 0 | 0 |
| r/CarsIndia | 1 | 0 | 0 |
| r/Beretta | 1 | 0 | 0 |
| r/ChatGPT | 1 | 0 | 0 |
| r/msp | 1 | 0 | 0 |
| r/dune | 1 | 0 | 0 |
| r/phillies | 1 | 0 | 0 |
| r/MLB_9Innings | 1 | 0 | 0 |
| r/tirzepatidecompound | 1 | 0 | 0 |
| r/TeslaModelX | 1 | 0 | 0 |
| r/RealTesla | 1 | 0 | 0 |
| r/LonghornNation | 1 | 0 | 0 |
| r/unpopularopinion | 1 | 0 | 0 |
| r/discordapp | 1 | 0 | 0 |
| r/Hyundai | 1 | 0 | 0 |
| r/remoteviewing | 1 | 0 | 0 |
| r/math | 1 | 0 | 0 |
| r/COsnow | 1 | 0 | 0 |
| r/WoWs_Legends | 1 | 0 | 0 |
| r/LGOLED | 1 | 0 | 0 |
| r/GoogleAprrenticeships | 1 | 0 | 0 |
| r/learnjavascript | 1 | 0 | 0 |
| r/dotnet | 1 | 0 | 0 |
| r/Strava | 1 | 0 | 0 |
| r/GentlerStreakApp | 1 | 0 | 0 |
| r/bodybuilding | 1 | 0 | 0 |
| r/bodyweightfitness | 1 | 0 | 0 |
| r/workout | 1 | 0 | 0 |
| r/Exercise | 1 | 0 | 0 |
| r/raiders | 1 | 0 | 0 |
| r/fednews | 1 | 0 | 0 |
| r/JapanTravel | 1 | 0 | 0 |
| r/careerguidance | 1 | 0 | 0 |
| r/GEO_optimization | 1 | 0 | 0 |
| r/ValueInvesting | 1 | 0 | 0 |
| r/CFA | 1 | 0 | 0 |
| r/SoundersFC | 1 | 0 | 0 |
| r/homebrewery | 1 | 0 | 0 |
| r/pokemon | 1 | 0 | 0 |
| r/answers | 1 | 0 | 0 |
| r/personalfinance | 1 | 0 | 0 |
| r/HonkaiStarRail | 1 | 0 | 0 |
| r/DnD | 1 | 0 | 0 |
| r/Line6Helix | 1 | 0 | 0 |
| r/beaverton | 1 | 0 | 0 |
| r/tmobile | 1 | 0 | 0 |
| r/ATT | 1 | 0 | 0 |
| r/Daytrading | 1 | 0 | 0 |
| r/RealEstateAdvice | 1 | 0 | 0 |
| r/FirstTimeHomeBuyers | 1 | 0 | 0 |
| r/NBAConvo | 1 | 0 | 0 |
| r/DenverBroncos | 1 | 0 | 0 |
| r/maryland | 1 | 0 | 0 |
| r/bullcity | 1 | 0 | 0 |
| r/dndnext | 1 | 0 | 0 |
| r/unrealengine | 1 | 0 | 0 |
| r/mothershiprpg | 1 | 0 | 0 |
| r/CompTIA | 1 | 0 | 0 |
| r/Roms | 1 | 0 | 0 |
| r/RiversideFM | 1 | 0 | 0 |
| r/ASUS | 1 | 0 | 0 |
| r/BattleBrothers | 1 | 0 | 0 |
| r/macbookair | 1 | 0 | 0 |
| r/cloudygamer | 1 | 0 | 0 |
| r/canucks | 1 | 0 | 0 |
| r/pacers | 1 | 0 | 0 |
| r/consulting | 1 | 0 | 0 |
| r/dating | 1 | 0 | 0 |
| r/MelbourneVictory | 1 | 0 | 0 |
| r/arknights | 1 | 0 | 0 |
| r/StrongerByScience | 1 | 0 | 0 |
| r/MachE | 1 | 0 | 0 |
| r/BoltEV | 1 | 0 | 0 |
| r/football | 1 | 0 | 0 |
| r/BusinessIntelligence | 1 | 0 | 0 |
| r/workday | 1 | 0 | 0 |
| r/LostMinesOfPhandelver | 1 | 0 | 0 |
| r/OverSeventy | 1 | 0 | 0 |
| r/WindowsHelp | 1 | 0 | 0 |
| r/Honor8 | 1 | 0 | 0 |
| r/BaldursGate3 | 1 | 0 | 0 |
| r/ZephyrusG14 | 1 | 0 | 0 |
| r/sffpc | 1 | 0 | 0 |
| r/solar | 1 | 0 | 0 |
| r/PathOfExile2 | 1 | 0 | 0 |
| r/MkeBucks | 1 | 0 | 0 |
| r/PleX | 1 | 0 | 0 |
| r/workfromhome | 1 | 0 | 0 |
| r/BasketballGM | 1 | 0 | 0 |
| r/NBASpurs | 1 | 0 | 0 |
| r/urbanexploration | 1 | 0 | 0 |
| r/ClevelandGuardians | 1 | 0 | 0 |
| r/ChemicalEngineering | 1 | 0 | 0 |
| r/AppleWatchFitness | 1 | 0 | 0 |
| r/verizon | 1 | 0 | 0 |
| r/ColoradoRockies | 1 | 0 | 0 |

## Top 120 scored threads

| # | score | sub | date | title | links |
|---|---|---|---|---|---|
| 1 | 57.38 | algobetting | 2026-02-11 | [50-model walk-forward NFL O/U ensemble, only betting when top 3 agree (+40u over 290 picks)](https://www.reddit.com/r/algobetting/comments/1r21vru/) | github, image |
| 2 | 56.06 | algobetting | 2026-03-28 | [554 live football picks: how I ditched AI and built my own Poisson model](https://www.reddit.com/r/algobetting/comments/1s66qzz/) |  |
| 3 | 56.04 | PredictionMarkets | 2026-06-21 | [I spent a few weeks trying to beat Polymarket ten different ways. Every single one failed. Here's the data.](https://www.reddit.com/r/PredictionMarkets/comments/1ubletl/) | blog |
| 4 | 53.87 | algobetting | 2026-12-07 | [I backtested 17,676 Top-5 European football matches over 11 seasons on Pinnacle opening lines — why ML failed to beat 1X2, and where a +2.1%](https://www.reddit.com/r/algobetting/comments/1yeruvy/) | github, image |
| 5 | 53.58 | Sabermetrics | 2026-05-13 | [Bootstrap on my first 421 picks: 88% confidence of long-run +ROI, but I'm 42.8% straight up. What am I missing?](https://www.reddit.com/r/Sabermetrics/comments/1tc3o7h/bootstrap_on_my_first_421_picks_88_confidence_of/) | blog |
| 6 | 51.33 | algobetting | 2026-03-13 | [Deterministic NBA Props, Spreads, Over-Under, Moneyline Model (2025-26 Season): 950+ Game Sample, 60-65% Win Rate, 10-25% ROI Depending on M](https://www.reddit.com/r/algobetting/comments/1rsftm6/) | blog, image |
| 7 | 51.04 | Sabermetrics | 2026-06-10 | [A combined-signal approach to nightly HR probability - does stacking weakly-correlated signals actually add information?](https://www.reddit.com/r/Sabermetrics/comments/1u2j070/a_combinedsignal_approach_to_nightly_hr/) | blog, image |
| 8 | 46.75 | algobetting | 2026-07-07 | [Brute-forced ~1,000 model configs across 34 betting markets last night. Almost everything failed out-of-sample. Sharing what didn't (with li](https://www.reddit.com/r/algobetting/comments/1upss5h/) | blog |
| 9 | 45.25 | Sabermetrics | 2026-04-07 | [MLB Pitcher Suppression Ranking (2026), with Combinatorial Entropy to Quantify Uncertainty (Zen / Drama / Meltdown)](https://www.reddit.com/r/Sabermetrics/comments/1sf6qac/) | blog, github, image |
| 10 | 44.93 | Sabermetrics | 2026-12-12 | [Built a new umpire skill stat — BUM (Baseball Umpire Metric, YoY r = 0.71) — and ran into a weird year-over-year drop on framing susceptibil](https://www.reddit.com/r/Sabermetrics/comments/1yja7zz/) | blog |
| 11 | 42.02 | dataisbeautiful | 2026-11-04 | [[OC] We tested 12 AI models on historical prediction markets. None beat the market](https://www.reddit.com/r/dataisbeautiful/comments/1xngnab/) | blog, image, paper |
| 12 | 41.23 | algobetting | 2026-12-07 | [15 million historical odds comparisons and no validated edge. What are we missing?](https://www.reddit.com/r/algobetting/comments/1yf7jy5/) |  |
| 13 | 41.02 | SportsAnalytics | 2026-06-07 | [I designed a World Cup 2026 Simulator in Python.](https://www.reddit.com/r/SportsAnalytics/comments/1tznbms/) | blog, image |
| 14 | 40.15 | algobetting | 2026-02-12 | [I’ve been betting as my only source of income for years and I’ve never tracked CLV once. AMA](https://www.reddit.com/r/algobetting/comments/1r2hqhh/) |  |
| 15 | 39.37 | algobetting | 2026-12-26 | [I analyzed 85,018 football matches (2023–2026) across 1,047 leagues to test if "dropping odds" actually beat the vig, here are the de-vigged](https://www.reddit.com/r/algobetting/comments/1yu2o2d/) | dataset, github |
| 16 | 39.03 | algobetting | 2022-05-06 | [Tennis Analysis](https://www.reddit.com/r/algobetting/comments/ujmpv7/) |  |
| 17 | 35.33 | Sabermetrics | 2026-06-12 | [Built an XGBoost win probability model on 9,715 MLB games - methodology breakdown + lessons learned](https://www.reddit.com/r/Sabermetrics/comments/1u45t5a/built_an_xgboost_win_probability_model_on_9715/) | blog |
| 18 | 34.92 | NBAanalytics | 2026-07-01 | [A New Way to Quantify Collegiate Player Impact? C- ARC](https://www.reddit.com/r/NBAanalytics/comments/1ukyjqa/a_new_way_to_quantify_collegiate_player_impact_c/) | blog |
| 19 | 34.52 | algobetting | 2026-07-29 | [Post-Mortem: Trading the World Cup on Polymarket (Custom API execution, Liquidity Farming, & Strategy Breakdown)](https://www.reddit.com/r/algobetting/comments/1v9t7od/) | blog, video |
| 20 | 34.48 | Sabermetrics | 2026-01-29 | [ELO rating DEMO for MLB players using 2025 Statcast data](https://www.reddit.com/r/Sabermetrics/comments/1qq15wf/) | blog, github |
| 21 | 34.27 | PredictionMarkets | 2026-09-12 | [I priced Kalshi's 15-min BTC market like an option, and it worked](https://www.reddit.com/r/PredictionMarkets/comments/1webj51/) | blog |
| 22 | 34.17 | algobetting | 2025-06-01 | [Culmination of 2 years of developing ML model + Website to Aid in Algo Betting](https://www.reddit.com/r/algobetting/comments/1l0r0vs/) |  |
| 23 | 33.95 | algobetting | 2025-01-21 | [a dumb manifesto - what i've learned so far modeling the nfl](https://www.reddit.com/r/algobetting/comments/1i65n8a/) | blog |
| 24 | 33.32 | algobetting | 2026-12-16 | [I got tired of odds screens, so I built a free one, plus an open-source extension that places the bets](https://www.reddit.com/r/algobetting/comments/1ym4apx/) | blog, github, image |
| 25 | 33.3 | Sabermetrics | 2026-07-16 | [Would love for you guys to check this out!](https://www.reddit.com/r/Sabermetrics/comments/1uy8zl6/would_love_for_you_guys_to_check_this_out/) | blog, social |
| 26 | 33.18 | NBAanalytics | 2024-09-24 | [Do NBA Draft Combine Metrics Predict NBA Success?](https://www.reddit.com/r/NBAanalytics/comments/1fohizf/) | blog, social |
| 27 | 32.52 | algobetting | 2026-12-16 | [I built a self-hosted +EV betting system (Pinnacle power de-vig + Kalshi/Polymarket US + 9 US books), ran it for 8 weeks, and shut it down](https://www.reddit.com/r/algobetting/comments/1ymk169/) | blog |
| 28 | 32.21 | algobetting | 2024-12-18 | [NBA Betting Prediction Model](https://www.reddit.com/r/algobetting/comments/1hhc0x2/) | github |
| 29 | 32.02 | Sabermetrics | 2025-03-26 | [Feedback on Stacast based metric](https://www.reddit.com/r/Sabermetrics/comments/1jkdlwp/) | blog, github |
| 30 | 31.96 | Sabermetrics | 2026-08-15 | [I built a next pitch prediction bot and scored it against real, live pitches for a month (50,760 pitches). Here is what it learned about pit](https://www.reddit.com/r/Sabermetrics/comments/1vor5l5/i_built_a_next_pitch_prediction_bot_and_scored_it/) |  |
| 31 | 31.33 | algobetting | 2026-12-20 | [Update: my Liga Pro model after 59 live signals, plus a second market](https://www.reddit.com/r/algobetting/comments/1ypdaqn/) |  |
| 32 | 31.05 | Sabermetrics | 2026-08-28 | [635-405-30 record, 61.6% win rate, 10.7% ROI and +114.3 units on bullpen innings](https://www.reddit.com/r/Sabermetrics/comments/1w0d9kh/63540530_record_616_win_rate_107_roi_and_1143/) | blog |
| 33 | 30.13 | Sabermetrics | 2026-03-24 | [An 82-Win Team? Modeling Atlanta’s 2026 Outlook](https://www.reddit.com/r/Sabermetrics/comments/1s2pqsb/an_82win_team_modeling_atlantas_2026_outlook/) |  |
| 34 | 30.07 | Sabermetrics | 2020-10-08 | [Learn Python with Baseball (Classifying Pitch Types using Machine Learning)](https://www.reddit.com/r/Sabermetrics/comments/j7fx23/) | blog, github |
| 35 | 30.05 | NBAanalytics | 2024-09-24 | [Do NBA Draft Combine Metrics Predict NBA Success?](https://www.reddit.com/r/NBAanalytics/comments/1fohhy8/do_nba_draft_combine_metrics_predict_nba_success/) | blog, social |
| 36 | 29.4 | Sabermetrics | 2026-08-12 | [I created a new stat RBI Opportunity Metric (ROM) to replace RBI entirely](https://www.reddit.com/r/Sabermetrics/comments/1vmsqdj/i_created_a_new_stat_rbi_opportunity_metric_rom/) | blog |
| 37 | 28.93 | NBAanalytics | 2024-03-16 | [basketball_reference_scraper 2.0! - A new version of scraping to bypass rate limiters and dynamic content](https://www.reddit.com/r/NBAanalytics/comments/1bfw1ep/) | blog, github |
| 38 | 28.55 | Sabermetrics | 2026-08-25 | [I built an app to simulate MLB games using Monte Carlo methods and sabermetrics—would love your feedback!](https://www.reddit.com/r/Sabermetrics/comments/1vy6agj/i_built_an_app_to_simulate_mlb_games_using_monte/) | blog |
| 39 | 28.35 | algobetting | 2025-01-07 | [Lessons From Building a Winning Prop Prediction System](https://www.reddit.com/r/algobetting/comments/1hw38vo/) |  |
| 40 | 28.28 | algobetting | 2026-12-11 | [Soft book vs Pinnacle close: how long do accounts last, and do you trust the Pinnacle close in smaller leagues?](https://www.reddit.com/r/algobetting/comments/1yil9sj/) |  |
| 41 | 28.05 | Footballanalytics | 2026-05-23 | [I tracked 36,000 Big 5 matches, trained an XGBoost model, and published the Brier score. End-of-season accuracy collapsed from 41% to 26% — ](https://www.reddit.com/r/Footballanalytics/comments/1tldcqg/) |  |
| 42 | 28.05 | Sabermetrics | 2026-08-24 | [I spent ~5 months building a KBO prediction model. The real test now is Pinnacle closing lines.](https://www.reddit.com/r/Sabermetrics/comments/1vwowdc/i_spent_5_months_building_a_kbo_prediction_model/) |  |
| 43 | 27.57 | algobetting | 2026-12-15 | [Law student building a Kalshi research setup (NBA + college basketball). Sharing what hasn't worked and looking for guidance / general comme](https://www.reddit.com/r/algobetting/comments/1ylswcs/) |  |
| 44 | 27.18 | Polymarket | 2026-09-15 | [Analyzing Polymarket order flow: 77.9% of wallets placing $25k+ orders are net profitable, 8.8:1 profit factor](https://www.reddit.com/r/Polymarket/comments/1wgx5w8/) | image |
| 45 | 27.05 | NBAanalytics | 2026-12-18 | [Evolution of Basketball Analytics: Seeking input](https://www.reddit.com/r/NBAanalytics/comments/1ynx07l/) |  |
| 46 | 26.96 | Sabermetrics | 2026-04-21 | [Github repo for exploring some advanced stats](https://www.reddit.com/r/Sabermetrics/comments/1srxmc2/) | blog, github |
| 47 | 26.86 | Sabermetrics | 2025-05-21 | [Pitch Speed Actually Matters More Than Spin Rate on a Four-Seam Fastball](https://www.reddit.com/r/Sabermetrics/comments/1ks99h4/pitch_speed_actually_matters_more_than_spin_rate/) | substack |
| 48 | 26.38 | Sabermetrics | 2025-05-21 | [Max Out or Spin Up? Unleashing the Four‑Seam Fastball’s True Run‑Suppressing Power](https://www.reddit.com/r/Sabermetrics/comments/1krvuvf/max_out_or_spin_up_unleashing_the_fourseam/) | substack |
| 49 | 26.22 | algobetting | 2026-01-04 | [Saw a post about an app to build sports models. Tried it. Its no good and makes so sense. Here is my take on a tool to help you no code pred](https://www.reddit.com/r/algobetting/comments/1q3z4am/) | blog, github |
| 50 | 26.16 | Sabermetrics | 2026-07-25 | [I built an iPhone app that treats MLB home runs like their own sport. I think the next step is “RedZone for HR bettors” — am I onto somethin](https://www.reddit.com/r/Sabermetrics/comments/1v6g6pn/i_built_an_iphone_app_that_treats_mlb_home_runs/) | blog |
| 51 | 25.94 | SportsAnalytics | 2026-01-21 | [Monte Carlo analysis of NFL overtime strategy under the new rules: Receiving dominates across the entire parameter space](https://www.reddit.com/r/SportsAnalytics/comments/1qj8l2c/) |  |
| 52 | 25.73 | nba | 2024-03-10 | [PSA: The NBA's referee QA team does monitor gambling lines.](https://www.reddit.com/r/nba/comments/1bbefyw/) | blog |
| 53 | 25.63 | NBAanalytics | 2023-01-18 | [An NBA Game Prediction Neural Network with ~77% accuracy.](https://www.reddit.com/r/NBAanalytics/comments/10ewy7l/an_nba_game_prediction_neural_network_with_77/) | blog, dataset |
| 54 | 25.2 | Sabermetrics | 2026-12-14 | [Testers Wanted: I built a free open-science sports stats site for prototyping and peer-reviewing your own  stats.](https://www.reddit.com/r/Sabermetrics/comments/1ykdq3i/) |  |
| 55 | 25.19 | NBAanalytics | 2024-12-25 | [nba-sql Database v0.1.0 Beta Release](https://www.reddit.com/r/NBAanalytics/comments/1hm97ws/) | github |
| 56 | 25.16 | Sabermetrics | 2026-03-27 | [Gameday Chrome Extension - What a Sabermetric Gameday](https://www.reddit.com/r/Sabermetrics/comments/1s50a50/gameday_chrome_extension_what_a_sabermetric/) | github |
| 57 | 25.05 | Sabermetrics | 2026-10-04 | [I built an AI model that scrapes live sports data to calculate "Fair Odds" and Point Differentials. Here is today's statistical projection f](https://www.reddit.com/r/Sabermetrics/comments/1wx3jt9/i_built_an_ai_model_that_scrapes_live_sports_data/) | blog |
| 58 | 25.05 | NBAanalytics | 2026-10-07 | [Does LaMelo Ball actually move Minnesota into contender territory?](https://www.reddit.com/r/NBAanalytics/comments/1wzzx7k/does_lamelo_ball_actually_move_minnesota_into/) | github, image, substack |
| 59 | 24.97 | Sabermetrics | 2026-08-02 | [python-mlb-statsapi v0.8.0 released](https://www.reddit.com/r/Sabermetrics/comments/1vd5d0s/pythonmlbstatsapi_v080_released/) | blog, github |
| 60 | 24.79 | Sabermetrics | 2026-05-21 | [Built a luck detection model for buy low/sell high - May 20 update with new signal layer added](https://www.reddit.com/r/Sabermetrics/comments/1tj8f7v/built_a_luck_detection_model_for_buy_lowsell_high/) | substack |
| 61 | 24.79 | kalshi | 2026-12-19 | [I compared 13,540 live NFL, NBA & CFB lines across Kalshi, Polymarket US, Novig, and ProphetX vs. FanDuel & DraftKings (after exact fees) — ](https://www.reddit.com/r/kalshi/comments/1yoy7r6/) |  |
| 62 | 24.71 | Sabermetrics | 2026-10-23 | [I built NineLens, an open-source MLB analytics project with Statcast, player profiles, and game analysis](https://www.reddit.com/r/Sabermetrics/comments/1xd3wpm/) | blog, github |
| 63 | 24.67 | NBAanalytics | 2023-04-09 | [NBA Data Cloud](https://www.reddit.com/r/NBAanalytics/comments/12glbdz/) | blog, github |
| 64 | 24.55 | NBAanalytics | 2026-10-10 | [I built a site where you can swap any NBA player into 66 classic playoff moments and simulate what happens](https://www.reddit.com/r/NBAanalytics/comments/1x28cfo/i_built_a_site_where_you_can_swap_any_nba_player/) | blog, github |
| 65 | 24.33 | NBAanalytics | 2023-03-24 | [ChatGPT misinterpreting RAPTOR WAR data in a strange way...](https://www.reddit.com/r/NBAanalytics/comments/120jon6/chatgpt_misinterpreting_raptor_war_data_in_a/) | blog |
| 66 | 24.01 | NFLstatheads | 2013-09-12 | [[original research] How much does one NFL game really tell us?](https://www.reddit.com/r/NFLstatheads/comments/1m8z91/) |  |
| 67 | 23.68 | Sabermetrics | 2026-02-11 | [Open-source Python package for NCAA Baseball & MLB Draft stats](https://www.reddit.com/r/Sabermetrics/comments/1r1r24t/) | blog, github |
| 68 | 23.63 | NBAanalytics | 2025-08-18 | [Very excited to release JJ's NBAdbToolbox, a program that can create, build and populate a SQL Server database with all NBA data since the 1](https://www.reddit.com/r/NBAanalytics/comments/1mt8xxs/) | github, video |
| 69 | 23.55 | NBAanalytics | 2023-12-12 | [LOWEST AVG. COST PER WIN SINCE 1990](https://www.reddit.com/r/NBAanalytics/comments/18gs34n/lowest_avg_cost_per_win_since_1990/) | blog, github |
| 70 | 23.43 | NBAanalytics | 2025-05-10 | [HotStreak – NBA Heat‑Check Side Project](https://www.reddit.com/r/NBAanalytics/comments/1kj678m/) | blog, github |
| 71 | 23.38 | NBAanalytics | 2025-12-27 | [NBA.com identifies Points created from assists/passes. This can not be replicated precisely in nba_api I believe, because it does not say ho](https://www.reddit.com/r/NBAanalytics/comments/1px1qnv/) | blog, github |
| 72 | 23.16 | algobetting | 2026-12-10 | [Built a calibrated football pricing engine (1X2, Goals, Corners & Cards) with a public graded ledger — opening 50 free Alpha Pro founder spo](https://www.reddit.com/r/algobetting/comments/1yhsym1/) | blog |
| 73 | 23.05 | fantasybaseball | 2026-08-29 | [668-422-31 record, 61.3% win rate, 11.3% ROI and +126.33 units on live totals during bullpen innings](https://www.reddit.com/r/fantasybaseball/comments/1w1u641/66842231_record_613_win_rate_113_roi_and_12633/) | blog |
| 74 | 22.5 | Sabermetrics | 2025-12-13 | [Juan Soto dressed as a hero in ALCS](https://www.reddit.com/r/Sabermetrics/comments/1pl903e/juan_soto_dressed_as_a_hero_in_alcs/) | blog, video |
| 75 | 22.38 | Sabermetrics | 2026-08-17 | [Built a Fantasy Baseball Sabermetrics-based site](https://www.reddit.com/r/Sabermetrics/comments/1vqf5we/built_a_fantasy_baseball_sabermetricsbased_site/) | blog, image |
| 76 | 22.16 | algobetting | 2026-12-11 | [How do you handle missing Pinnacle closing lines when calculating CLV?](https://www.reddit.com/r/algobetting/comments/1yio09t/) | image |
| 77 | 22.05 | Sabermetrics | 2026-03-24 | [Catcher framing impact on PA-level K probability: quantifying an underexplored feature for projection models](https://www.reddit.com/r/Sabermetrics/comments/1s26jte/catcher_framing_impact_on_palevel_k_probability/) |  |
| 78 | 22.05 | NFLstatheads | 2025-04-29 | [[Very Long] Modeling Draft Performance and Positional Value Curves. Would Love to Partner with Folks.](https://www.reddit.com/r/NFLstatheads/comments/1kaaihw/very_long_modeling_draft_performance_and/) |  |
| 79 | 22.0 | Sabermetrics | 2026-06-28 | [NBA Web App - Data eng/analysis/sci project](https://www.reddit.com/r/Sabermetrics/comments/1uhydm3/nba_web_app_data_enganalysissci_project/) | blog, github |
| 80 | 21.9 | Sabermetrics | 2026-11-20 | [WAR for TV](https://www.reddit.com/r/Sabermetrics/comments/1y0toll/) | blog |
| 81 | 21.89 | algobetting | 2026-12-16 | [Seeking early collaborators to stress-test TrueLine Engine — devigged sharp consensus, CLV grading & shadow calibration (free beta)](https://www.reddit.com/r/algobetting/comments/1ymd1sm/) |  |
| 82 | 21.86 | NBAanalytics | 2026-01-18 | [Built an NBA analytics tool focused on game environments, prop context, and variance — looking for feedback](https://www.reddit.com/r/NBAanalytics/comments/1qft4sg/built_an_nba_analytics_tool_focused_on_game/) | blog |
| 83 | 21.8 | NBAanalytics | 2020-07-16 | [Introducing NBAScrapR: How to scrape every play of the NBA since the 1996/97 season using R](https://www.reddit.com/r/NBAanalytics/comments/hrzdy6/) | github, video |
| 84 | 21.71 | NBAanalytics | 2025-11-19 | [[OC] Introducing TRV+: A Per Touch Offensive Engine Metric](https://www.reddit.com/r/NBAanalytics/comments/1p1igj2/oc_introducing_trv_a_per_touch_offensive_engine/) | github |
| 85 | 21.61 | Metaculus | 2025-09-16 | [Prediction Markets Engineer](https://www.reddit.com/r/Metaculus/comments/1niibe1/) |  |
| 86 | 21.6 | algobetting | 2026-05-13 | [Built a profitable live in-game probability engine for football across 25 european leagues](https://www.reddit.com/r/algobetting/comments/1tceiq3/) |  |
| 87 | 21.55 | Sabermetrics | 2025-02-03 | [Full Season Statcast Data](https://www.reddit.com/r/Sabermetrics/comments/1ih2r3o/full_season_statcast_data/) | github |
| 88 | 21.43 | Sabermetrics | 2026-04-17 | [Are MLB challenge decisions actually optimal? I built a model to find out](https://www.reddit.com/r/Sabermetrics/comments/1so3tp9/) | dataset |
| 89 | 21.25 | SportsAnalytics | 2020-07-16 | [Introducing NBAScrapR: Get Data on Every NBA Play since 1996](https://www.reddit.com/r/SportsAnalytics/comments/hrzuve/) | github, video |
| 90 | 21.13 | NBAanalytics | 2026-01-20 | [How I process data workflow](https://www.reddit.com/r/NBAanalytics/comments/1qibq6c/how_i_process_data_workflow/) | blog |
| 91 | 21.05 | Sabermetrics | 2026-07-22 | [The Angels Should Zig While the Rest of Baseball Zags](https://www.reddit.com/r/Sabermetrics/comments/1v37uqw/the_angels_should_zig_while_the_rest_of_baseball/) | blog |
| 92 | 21.05 | NBAanalytics | 2026-10-09 | [Every Player Graded through Skill Wheel [OC]](https://www.reddit.com/r/NBAanalytics/comments/1x1f0bt/every_player_graded_through_skill_wheel_oc/) |  |
| 93 | 21.03 | Sabermetrics | 2026-06-03 | [Grid WAR for starting pitchers](https://www.reddit.com/r/Sabermetrics/comments/1tvtrgs/) | blog |
| 94 | 20.97 | NFLstatheads | 2012-11-07 | [[original research] An analysis of team "momentum" and "slumps"](https://www.reddit.com/r/NFLstatheads/comments/12t6lj/) |  |
| 95 | 20.97 | Sabermetrics | 2026-08-12 | [Should Blake Snell have been pulled in the 2020 World Series? I created a Degradation Index for pitcher fatigue to determine whether this wa](https://www.reddit.com/r/Sabermetrics/comments/1vmszp5/should_blake_snell_have_been_pulled_in_the_2020/) | blog, github |
| 96 | 20.9 | Sabermetrics | 2026-06-18 | [BBI: An organizational construction metric for bullpens. Why it adds something SIERA doesn’t, twelve seasons of Friedman-era validation, and](https://www.reddit.com/r/Sabermetrics/comments/1u990dp/bbi_an_organizational_construction_metric_for/) | blog |
| 97 | 20.82 | Sabermetrics | 2026-12-24 | [Built a free, no-login MLB trade surplus & 3-year prospect WAR web app (MetalBall ML) — looking for community feedback](https://www.reddit.com/r/Sabermetrics/comments/1ysu9sr/) | blog |
| 98 | 20.7 | algobetting | 2026-03-09 | [Update#2: ML model trained on 48k Pinnacle odds movements. Early results on market direction prediction](https://www.reddit.com/r/algobetting/comments/1rp1g4t/) |  |
| 99 | 20.61 | PredictionMarkets | 2026-05-03 | [Mapped 5,000 Polymarket smart traders across confidence level and edge](https://www.reddit.com/r/PredictionMarkets/comments/1t2rlc9/) | blog, image |
| 100 | 20.52 | algobetting | 2023-03-18 | [Tennis Analysis #2: Upset Victories](https://www.reddit.com/r/algobetting/comments/11v0289/) |  |
| 101 | 20.47 | Sabermetrics | 2026-12-18 | [Abstract Help](https://www.reddit.com/r/Sabermetrics/comments/1yo7i4w/) |  |
| 102 | 20.46 | baseball | 2023-07-16 | [New Statcast Metrics Just Dropped (Holy Hell) - Here's What They Have To Say About Your Team](https://www.reddit.com/r/baseball/comments/151aj6e/) |  |
| 103 | 20.42 | NBAanalytics | 2026-08-15 | [[Showoff Saturday] I built an interactive site that tests whether you can tell real NBA shooting from randomness](https://www.reddit.com/r/NBAanalytics/comments/1vped59/showoff_saturday_i_built_an_interactive_site_that/) | blog, github |
| 104 | 20.41 | algobetting | 2026-12-23 | [Up ~31u on 458 picks but my CLV says I should be up ~9. How do you guys think about this](https://www.reddit.com/r/algobetting/comments/1yrg6bw/) |  |
| 105 | 20.39 | Footballanalytics | 2026-06-30 | [I built an open-methodology football prediction model (Sezi) — calibration-first, benchmarked against the market line, poke holes in it](https://www.reddit.com/r/Footballanalytics/comments/1ujqlkv/) | blog |
| 106 | 20.38 | algobetting | 2025-12-19 | [Calculating odds for single game parlay](https://www.reddit.com/r/algobetting/comments/1pqwuqj/) |  |
| 107 | 20.37 | footballtactics | 2026-09-20 | [How Goalkeepers Can Save More Penalties by Standing 15cm Off-Center](https://www.reddit.com/r/footballtactics/comments/1wlg7on/) |  |
| 108 | 20.25 | PredictionMarkets | 2026-01-12 | [Is anyone else farming these 4-5% arbitrage spreads between Polymarket and Kalshi? It feels like free money.](https://www.reddit.com/r/PredictionMarkets/comments/1qap6hw/) | github, image |
| 109 | 20.21 | Sabermetrics | 2026-12-13 | [Building a free markerless swing kinematics tool on a pitch-to-outcome data model. Looking for methodology feedback](https://www.reddit.com/r/Sabermetrics/comments/1yjwqjh/) | blog |
| 110 | 20.13 | Sabermetrics | 2026-08-16 | [I built a percentile-normalized performance score for MLB players (wOBA/ISO/FIP/K9/WHIP/BB% weighted composite) — feedback welcome](https://www.reddit.com/r/Sabermetrics/comments/1vpvn3m/i_built_a_percentilenormalized_performance_score/) | blog |
| 111 | 20.06 | Sabermetrics | 2026-09-11 | [I was curious how likely Yordan Alvarez is to win the Triple Crown. So I simulated the remainder of the season 100,000 times to estimate his](https://www.reddit.com/r/Sabermetrics/comments/1wdjspj/i_was_curious_how_likely_yordan_alvarez_is_to_win/) | blog |
| 112 | 20.05 | algobetting | 2026-12-23 | [Three questions from someone tracking CLV: props closes, segment noise, and exchanges](https://www.reddit.com/r/algobetting/comments/1yri958/) |  |
| 113 | 20.05 | Sabermetrics | 2025-02-27 | [baseballquery — An open source stat database](https://www.reddit.com/r/Sabermetrics/comments/1iz3cq8/baseballquery_an_open_source_stat_database/) | github |
| 114 | 20.05 | Sabermetrics | 2024-12-31 | [WAR for DIII questions](https://www.reddit.com/r/Sabermetrics/comments/1hqhs72/war_for_diii_questions/) |  |
| 115 | 20.02 | NBAanalytics | 2025-12-11 | [A Data-Driven Look at Shai Gilgeous-Alexander's Historic 25-26 Season](https://www.reddit.com/r/NBAanalytics/comments/1pjx3lx/a_datadriven_look_at_shai_gilgeousalexanders/) | substack |
| 116 | 19.9 | Sabermetrics | 2026-12-12 | [I'm a solo dev from Argentina who built a free browser pitching simulator modeled around IVB, HB, Stuff+, and pitch tunneling (Statcast Duel](https://www.reddit.com/r/Sabermetrics/comments/1yj0x22/) | blog |
| 117 | 19.79 | NBAanalytics | 2026-06-18 | [A New Way to Quantify NBA Player Impact? PRISM](https://www.reddit.com/r/NBAanalytics/comments/1u9hq8b/a_new_way_to_quantify_nba_player_impact_prism/) |  |
| 118 | 19.77 | NBAanalytics | 2025-10-21 | [Version 2.0 of NBAdbToolbox is out now! Free program for SQL server that allows you to own real time and historic NBA data spanning more tha](https://www.reddit.com/r/NBAanalytics/comments/1ocowt6/version_20_of_nbadbtoolbox_is_out_now_free/) | github |
| 119 | 19.76 | algobetting | 2026-12-17 | [Built a positive CLV model but idk what to do next](https://www.reddit.com/r/algobetting/comments/1yndpk0/) |  |
| 120 | 19.61 | NFLstatheads | 2025-08-28 | [Joe Burrow: The Smoking Gun Behind Bengal's Slow Starts?](https://www.reddit.com/r/NFLstatheads/comments/1n2cmvs/joe_burrow_the_smoking_gun_behind_bengals_slow/) | blog, image, substack |

## Linked GitHub repositories (ranked by best thread score)

- https://github.com/thadhutch/sports-quant (best thread score 57.38; r/algobetting; threads 1r21vru)
- https://github.com/enzo111-qcoder/football-market-residual-quant (best thread score 53.87; r/algobetting; threads 1yeruvy)
- https://github.com/Murray2061/Bernoullis-on-the-Mound (best thread score 45.25; r/Sabermetrics; threads 1sf6qac)
- https://github.com/celal-ay/oddsquant-football-clv-sample (best thread score 39.37; r/algobetting; threads 1yu2o2d)
- https://github.com/mingksong/mlb-elo-demo-2025 (best thread score 34.48; r/Sabermetrics; threads 1qq15wf)
- https://github.com/jacobrichey/playerElo_2019 (best thread score 34.48; r/Sabermetrics; threads 1qq15wf)
- https://github.com/jacobrichey/playerElo (best thread score 34.48; r/Sabermetrics; threads 1qq15wf)
- https://github.com/Manometer-bet/manometer-agent (best thread score 33.32; r/algobetting; threads 1ym4apx)
- https://github.com/parlayparlor/nba-prop-prediction-model (best thread score 32.21; r/algobetting; threads 1hhc0x2)
- https://github.com/pancaketoes/Pitcher-Deception-Score (best thread score 32.02; r/Sabermetrics; threads 1jkdlwp)
- https://gist.github.com/frankbruni/a10fc5c77146b32223b01e48b52804d4#file-pitch-classifying-ipynb (best thread score 30.07; r/Sabermetrics; threads j7fx23)
- https://github.com/vishaalagartha/basketball_reference_scraper (best thread score 28.93; r/NBAanalytics; threads 1bfw1ep)
- https://github.com/jmaslek/statcast-lab (best thread score 26.96; r/Sabermetrics; threads 1srxmc2)
- https://github.com/WalrusQuant/prediction-terminal (best thread score 26.22; r/algobetting; threads 1q3z4am)
- https://github.com/mpope9/nba-sql (best thread score 25.19; r/NBAanalytics; threads 1hm97ws, 1mt8xxs)
- https://github.com/mingksong/what-a-sabermetric-gameday (best thread score 25.16; r/Sabermetrics; threads 1s50a50)
- https://github.com/AbhinavBethi/Beyond-Anthony-Edwards (best thread score 25.05; r/NBAanalytics; threads 1wzzx7k)
- https://github.com/zero-sum-seattle/python-mlb-statsapi (best thread score 24.97; r/Sabermetrics; threads 1vd5d0s, 1vituyh, 1w0o9uf, 1vfg2nq)
- https://github.com/timothyf/ninelens (best thread score 24.71; r/Sabermetrics; threads 1xd3wpm, 1wnshj3)
- https://github.com/nealmick/bb (best thread score 24.67; r/NBAanalytics; threads 12glbdz)
- https://github.com/Aparajith24/nba-rewind (best thread score 24.55; r/NBAanalytics; threads 1x28cfo)
- https://github.com/CodeMateo15/CollegeBaseballStatsPackage (best thread score 23.68; r/Sabermetrics; threads 1r1r24t)
- https://github.com/jakesjordan00/NBAdbToolbox (best thread score 23.63; r/NBAanalytics; threads 1mt8xxs, 1ocowt6)
- https://github.com/jpooksy/NBA_Data_Modeling (best thread score 23.55; r/NBAanalytics; threads 18gs34n)
- https://github.com/jpooksy/NBA (best thread score 23.55; r/NBAanalytics; threads 18gs34n)
- https://github.com/JCL80/hotstreakfront (best thread score 23.43; r/NBAanalytics; threads 1kj678m)
- https://github.com/swar/nba_api (best thread score 23.38; r/NBAanalytics, r/SportsAnalytics, r/sportsbook; threads 1px1qnv, 1gto6rj, zzemzz, bbzooz)
- https://github.com/Akash-kalaranjan/NBA-Analytics-App (best thread score 22.0; r/Sabermetrics; threads 1uhydm3)
- https://github.com/Jeffery-777/NBA-PBP-Scrape (best thread score 21.8; r/NBAanalytics, r/SportsAnalytics; threads hrzdy6, hrzuve)
- https://github.com/idontcare189/TVRPlus (best thread score 21.71; r/NBAanalytics; threads 1p1igj2)
- https://github.com/jack-kelly-12/Stuff-Model (best thread score 21.55; r/Sabermetrics; threads 1ih2r3o)
- https://github.com/chasecoppersmith/Public-Pitch-Models (best thread score 21.55; r/Sabermetrics; threads 1ih2r3o)
- https://github.com/isaac-ciravolo/fatigueDetector (best thread score 20.97; r/Sabermetrics; threads 1vmszp5)
- https://github.com/chalmersx40983-crypto/nba-data-explorer (best thread score 20.42; r/NBAanalytics; threads 1vped59)
- https://github.com/qoery-com/pmxt (best thread score 20.25; r/PredictionMarkets; threads 1qap6hw)
- https://github.com/jso8910/baseballquery (best thread score 20.05; r/Sabermetrics; threads 1iz3cq8)
- https://github.com/chadwickbureau/chadwick (best thread score 20.05; r/Sabermetrics; threads 1iz3cq8)
- https://github.com/mitch11223 (best thread score 19.55; r/NBAanalytics; threads 1cs40lo)
- https://github.com/mattabets/NBA-Prop-Model (best thread score 19.55; r/NBAanalytics; threads 1b7e50u)
- https://github.com/kadoa-org/quant-job-market (best thread score 19.26; r/quant; threads 1v2m2rx)
- https://github.com/zzz165481243/polymarket-wallet-auditor (best thread score 18.79; r/Polymarket; threads 1yp0pbe)
- https://github.com/JoshuaSiraj/mcp_auto_register (best thread score 18.54; r/NBAanalytics; threads 1jpcet8)
- https://github.com/thadhutch/nfl-data-pipeline (best thread score 18.29; r/NFLstatheads, r/SportsAnalytics; threads 1qz04c7, 1iicy6m)
- https://github.com/isaiahsdp/checktheball (best thread score 18.21; r/Sabermetrics; threads 1vexfek)
- https://github.com/statsbomb/open-data (best thread score 18.0; r/SportsAnalytics; threads 1pedmpv)
- https://github.com/harperawl/ffdb (best thread score 18.0; r/Sabermetrics; threads 1tksnh3)
- https://github.com/devinpleuler/analytics-handbook (best thread score 18.0; r/SportsAnalytics; threads 1pedmpv)
- https://github.com/ant-vessicchio/learn_data_science_through_sports (best thread score 16.66; r/SportsAnalytics; threads 10x6h5u)
- https://github.com/autonomi-ai/vlm-cookbook (best thread score 16.55; r/NBAanalytics; threads 1bz8kor)
- https://github.com/juanitobanca/beisbol-analitica (best thread score 16.43; r/Sabermetrics; threads 1svvupa)
- https://github.com/WalrusQuant/oddscli (best thread score 16.13; r/algobetting; threads 1r9icox)
- https://github.com/KoNananachan/OpenPoly (best thread score 16.0; r/PredictionMarkets; threads 1twb1k7)
- https://github.com/oddssea/pinnacle-odds-benchmark (best thread score 15.97; r/algobetting; threads 1yq2lq0)
- https://github.com/swar/nba (best thread score 15.55; r/NBAanalytics; threads 1j0j0w7)
- https://github.com/MajorLeagueBaseball/google-cloud-mlb-hackathon (best thread score 15.3; r/Sabermetrics; threads 1ibec9w)
- https://github.com/csyork19/Postgame-Stats-Api (best thread score 15.27; r/NBAanalytics, r/NFLstatheads; threads 1n7wpwb, 1lwjgq4, 1kzgws6)
- https://github.com/georgedouzas/sports-betting (best thread score 15.25; r/algobetting; threads 1hzjrfp)
- https://github.com/Karsten-Larson/mlbrecaps (best thread score 15.06; r/Sabermetrics; threads 1nhcirb)
- https://github.com/LinkGoesBowling/MLB-Gwynn-Rule-Leaderboard (best thread score 14.97; r/Sabermetrics; threads 1uvggcc)
- https://github.com/fantasydatapros/nflfastpy (best thread score 14.58; r/NFLstatheads; threads kf0i1a)
- https://github.com/paradime-io/paradime-dbt-nba-data-challenge (best thread score 13.55; r/NBAanalytics; threads 1ava9dv)
- https://github.com/rockysnow7/wpybl (best thread score 13.53; r/Sabermetrics; threads 1vjqcyo)
- https://github.com/kaarme01/kaarme-bet-scraper (best thread score 13.41; r/algobetting; threads 1i5t0dz)
- https://github.com/blnkpagelabs/nflscraPy (best thread score 12.55; r/NFLstatheads; threads 1ivvejb)
- https://github.com/mcbarlowe/nba_scraper (best thread score 12.1; r/NBAanalytics; threads bp2wlh)
- https://github.com/UTXOnly (best thread score 12.0; r/kalshi; threads 1qm2kf6)
- https://github.com/ (best thread score 12.0; r/Polymarket, r/sportsbook; threads 1rtljxt, 8alurl)
- https://github.com/saberpowers/predictive-pitch-score (best thread score 11.55; r/Sabermetrics; threads 1fse24x)
- https://github.com/Kranthi98/NBA-Lineup-Optimizer-using-PuLP (best thread score 11.55; r/NBAanalytics; threads 1bmge25)
- https://github.com/PrestinCatron30/Baseball (best thread score 10.84; r/Sabermetrics; threads 1vrzluc, 1vs9r39)
- https://github.com/sharpchicity/SBRscraper (best thread score 10.0; r/sportsbook; threads 2we7qx)
- https://github.com/JeffSackmann/tennis_atp (best thread score 10.0; r/algobetting; threads 18wu64m)
- https://github.com/DeliciousPipe1326/arbitrage-scanner (best thread score 10.0; r/algobetting; threads 1pkfhvc)
- https://github.com/PrestinCatron30/Braves-Top-10-Prospects-2026 (best thread score 9.55; r/Sabermetrics; threads 1vu1cy3)
- https://github.com/PrestinCatron30/Baseball-Portfolio- (best thread score 9.55; r/Sabermetrics; threads 1vrgvl8)
- https://gist.github.com (best thread score 9.0; r/NFLstatheads; threads pkciyd)
- https://github.com/dylandru/BaseballCV (best thread score 8.55; r/Sabermetrics; threads 1iuhz1j)

## Linked blogs / Substack / papers / datasets

- [blog] https://research.marvoproduction-apps.de/can-you-beat-polymarket/ (best thread score 56.04; threads 1ubletl)
- [blog] https://www.lakeshore-edge.com (best thread score 53.58; threads 1tc3o7h)
- [blog] https://baseballpredictions.net (best thread score 53.58; threads 1tc3o7h)
- [blog] https://www.dicebreakerbooks.com/ballerwatch (best thread score 51.33; threads 1rsftm6)
- [blog] https://en.wikipedia.org/wiki/The_Keys_to_the_White_House (best thread score 51.04; threads 1u2j070)
- [blog] https://TheHomeRuns.org (best thread score 51.04; threads 1u2j070)
- [blog] http://thehomeruns.org (best thread score 51.04; threads 1u2j070)
- [blog] https://picks-chat.vercel.app (best thread score 46.75; threads 1upss5h)
- [blog] https://www.baseball-reference.com/ (best thread score 45.25; threads 1sf6qac)
- [blog] https://umpiremetrics.com/metric-stability-r-values/ (best thread score 44.93; threads 1yja7zz)
- [blog] https://umpiremetrics.com/methodology/ (best thread score 44.93; threads 1yja7zz)
- [blog] https://umpiremetrics.com/leaderboard/ (best thread score 44.93; threads 1yja7zz)
- [blog] https://www.bloomberg.com/graphics/2026-polymarket-traders-who-knew-the-future/?utm_source=chatgpt.com&leadSource=uverify%20wall (best thread score 42.02; threads 1xngnab)
- [paper] https://arxiv.org/abs/2609.28876 (best thread score 42.02; threads 1xngnab)
- [blog] https://www.bonbagayfootball.com (best thread score 41.02; threads 1tznbms)
- [blog] https://colab.research.google.com/drive/1GdXpbuYboTxk7goLebzQCCXw2GAOwTA8?usp=sharing (best thread score 41.02; threads 1tznbms)
- [dataset] https://www.kaggle.com/datasets/celalkadirayda/football-opening-to-closing-odds-clv-5k-matches (best thread score 39.37; threads 1yu2o2d)
- [blog] http://equity-nine.etlyx.com (best thread score 35.33; threads 1u45t5a)
- [blog] https://court-share.com/prism/papers/modeling-college-basketball (best thread score 34.92; threads 1ukyjqa)
- [blog] https://court-share.com/prism/carc-leaderboard (best thread score 34.92; threads 1ukyjqa)
- [blog] https://polymarket.com/profile/0x128b4b9cc9d521f10e5933528a2177b993febee9 (best thread score 34.52; threads 1v9t7od)
- [blog] https://polygonscan.com/address/0x128b4b9cc9d521f10e5933528a2177b993febee9 (best thread score 34.52; threads 1v9t7od)
- [blog] https://web.archive.org/web/20260202004617/https://fivethirtyeight.com/features/how-our-mlb-predictions-work/ (best thread score 34.48; threads 1qq15wf)
- [blog] https://mlb-elo-demo-2025.vercel.app/ (best thread score 34.48; threads 1qq15wf)
- [blog] https://fivethirtyeight.com/features/how-our-mlb-predictions-work/ (best thread score 34.48; threads 1qq15wf)
- [blog] https://hyhy.app (best thread score 34.27; threads 1webj51)
- [blog] http://out.Im (best thread score 34.27; threads 1webj51)
- [blog] https://www.statmuse.com/nfl/ask/titans-ats-2024 (best thread score 33.95; threads 1i65n8a)
- [blog] https://manometer.bet/agents.html (best thread score 33.32; threads 1ym4apx)
- [blog] https://www.feverbaseball.com/scorecard/all-star-2026 (best thread score 33.3; threads 1uy8zl6)
- [blog] https://www.feverbaseball.com/overnight/2026-07-12 (best thread score 33.3; threads 1uy8zl6)
- [blog] https://www.feverbaseball.com/ (best thread score 33.3; threads 1uy8zl6)
- [blog] https://v.redd.it/dxnvp3lxjmdh1 (best thread score 33.3; threads 1uy8zl6)
- [blog] https://www.formulabot.com/blog/do-nba-draft-combine-metrics-predict-nba-success (best thread score 33.18; threads 1fohizf, 1fohhy8)
- [blog] https://app.formulabot.com/share/athletic-performance-metrics-analysis-1724718923049x963007074437693400 (best thread score 33.18; threads 1fohizf, 1fohhy8)
- [blog] http://NBA.com (best thread score 33.18; threads 1fohizf, 1fohhy8)
- [blog] https://www.buildwithallen.com/posts/positive-ev-sports-betting-app/ (best thread score 32.52; threads 1ymk169)
- [blog] https://medium.com/@t.curry14/the-art-of-disguise-a-statcast-based-metric-to-measure-how-deceptive-your-favorite-pitcher-is-4ef330abfa72 (best thread score 32.02; threads 1jkdlwp)
- [blog] https://blogs.fangraphs.com/the-community-blog-is-back/ (best thread score 32.02; threads 1jkdlwp)
- [blog] http://app.thebettoredge.com/demo (best thread score 31.05; threads 1w0d9kh, 1w1u641)
- [blog] https://www.baseballdatapros.com/posts/2 (best thread score 30.07; threads j7fx23)
- [blog] https://docs.google.com/document/d/e/2PACX-1vRUpqp9wnzWTp0elP4zQ4-z3re7m5iM7PeFEu8dc-psQrx8zSs3klvDyvVBq8ggKE4ytMfsGiypqmTY/pub (best thread score 29.4; threads 1vmsqdj)
- [blog] https://www.basketball-reference.com/ (best thread score 28.93; threads 1bfw1ep, 1ibjdph)
- [blog] https://stats.nba.com (best thread score 28.93; threads 1bfw1ep, 10y4ucv)
- [blog] https://pypi.org/project/basketball-reference-scraper/ (best thread score 28.93; threads 1bfw1ep)
- [blog] https://play.google.com/store/apps/details?id=com.app.sabermetricsformlb&pcampaignid=web_share (best thread score 28.55; threads 1vy6agj)
- [blog] https://play.google.com/store/apps/details?id=com.app.sabermetricsformlb&pcampaignid=web\_share (best thread score 28.55; threads 1vy6agj)
- [blog] http://mlb.tv (best thread score 26.96; threads 1srxmc2)
- [substack] https://josephlasala.substack.com/p/max-out-or-spin-up-unleashing-the (best thread score 26.86; threads 1ks99h4)
- [substack] https://open.substack.com/pub/josephlasala/p/max-out-or-spin-up-unleashing-the?r=5jq2oz&utm_campaign=post&utm_medium=web&showWelcomeOnShare=true (best thread score 26.38; threads 1krvuvf)
- [substack] https://open.substack.com/pub/josephlasala/p/max-out-or-spin-up-unleashing-the?r=5jq2oz&utm\_campaign=post&utm\_medium=web&showWelcomeOnShare=true (best thread score 26.38; threads 1krvuvf)
- [blog] https://v.redd.it/kfy8ef8tvdbg1 (best thread score 26.22; threads 1q3z4am)
- [blog] https://v.redd.it/5y5cz8kw6ffh1 (best thread score 26.16; threads 1v6g6pn)
- [blog] https://www.nbcnews.com/business/business-news/temple-university-mens-basketball-gambling-match-fixing-rcna142532 (best thread score 25.73; threads 1bbefyw)
- [blog] https://fivethirtyeight.com/features/who-refs-the-nbas-referees/ (best thread score 25.73; threads 1bbefyw)
- [blog] https://fivethirtyeight.com/features/how-the-nba-uses-its-data-on-referees/ (best thread score 25.73; threads 1bbefyw)
- [dataset] https://www.kaggle.com/datasets/nathanlauga/nba-games (best thread score 25.63; threads 10ewy7l)
- [blog] https://machinelearningmastery.com/gentle-introduction-long-short-term-memory-networks-experts/ (best thread score 25.63; threads 10ewy7l)
- [blog] https://colab.research.google.com/drive/1VAG5EXLXq9To7wtZVOT3VoX3X2mvILya?usp=sharing (best thread score 25.63; threads 10ewy7l)
- [blog] https://blog.albertkuo.me/post/2022-01-21-how-good-is-fivethirtyeight-s-nba-prediction-model/ (best thread score 25.63; threads 10ewy7l)
- [blog] https://predictax.ai/ (best thread score 25.05; threads 1wx3jt9)
- [substack] https://abhinavbethi.substack.com/p/beyond-anthony-edwards?r=6xl3o7 (best thread score 25.05; threads 1wzzx7k)
- [blog] https://pypi.org/project/python-mlb-statsapi/0.8.0/\ (best thread score 24.97; threads 1vd5d0s)
- [blog] https://pypi.org/project/python-mlb-statsapi/0.8.0/ (best thread score 24.97; threads 1vd5d0s)
- [substack] https://substack.com/home/post/p-198601867 (best thread score 24.79; threads 1tj8f7v)
- [substack] https://substack.com/home/post/p-195196657?source=queue (best thread score 24.79; threads 1tj8f7v)
- [blog] https://www.ninelens.com (best thread score 24.71; threads 1xd3wpm)
- [blog] https://nbadata.cloud/home/ (best thread score 24.67; threads 12glbdz)
- [blog] https://rewind-moments.pages.dev/ (best thread score 24.55; threads 1x28cfo)
- [blog] https://rewind-moments.pages.dev (best thread score 24.55; threads 1x28cfo)
- [blog] http://stats.nba.com/ (best thread score 24.55; threads 1x28cfo)
- [blog] https://projects.fivethirtyeight.com/nba-player-ratings/?player=Stephen%20Curry&season=2023 (best thread score 24.33; threads 120jon6)
- [blog] https://projects.fivethirtyeight.com/nba-player-ratings/ (best thread score 24.33; threads 120jon6)
- [blog] https://projects.fivethirtyeight.com/nba-player-ratings (best thread score 24.33; threads 120jon6)
- [blog] https://projects.fivethirtyeight.com/nba-model/2023/latest\_RAPTOR\_by\_team.csv (best thread score 24.33; threads 120jon6)
- [blog] https://pypi.org/project/ncaa-bbStats/ (best thread score 23.68; threads 1r1r24t)
- [blog] https://collegebaseballstatspackage.readthedocs.io/ (best thread score 23.68; threads 1r1r24t)
- [blog] https://www.linkedin.com/company/paradimelabs/ (best thread score 23.55; threads 18gs34n)
- [blog] https://www.linkedin.com/company/lightdash/ (best thread score 23.55; threads 18gs34n)
- [blog] https://hotstreak.jcl80.com/ (best thread score 23.43; threads 1kj678m)
- [blog] https://www.nba.com/stats/players/passing?Season=2024-25 (best thread score 23.38; threads 1px1qnv)
- [blog] https://valueshark.app (best thread score 23.16; threads 1yhsym1)
- [blog] https://baseballsavant.mlb.com/sporty-videos?playId=e4cc9bd3-a50f-4b9d-be6c-b45ed1a8d6c6 (best thread score 22.5; threads 1pl903e)
- [blog] https://baseballsavant.mlb.com/sporty-videos?playId=ab3d3d08-9733-439c-b9b1-53ed7a54e4f7 (best thread score 22.5; threads 1pl903e)
- [blog] https://baseballsavant.mlb.com/sporty-videos?playId=8c12aa15-c705-48b1-8e80-b328d370e0b4 (best thread score 22.5; threads 1pl903e)
- [blog] https://baseballsavant.mlb.com/sporty-videos?playId=58d7801b-e6d0-42a0-9eb4-76ed553fcfb4 (best thread score 22.5; threads 1pl903e)
- [blog] https://baseballsavant.mlb.com/sporty-videos?playId=524f728c-c534-409a-a8e0-d8c60da85e0b (best thread score 22.5; threads 1pl903e)
- [blog] https://baseballsavant.mlb.com/sporty-videos?playId=49a3295c-78b4-427d-aab0-b651e1e2c8da (best thread score 22.5; threads 1pl903e)
- [blog] https://baseballsavant.mlb.com/sporty-videos?playId=24c19e53-98d5-469d-a247-3f2b18723fc5 (best thread score 22.5; threads 1pl903e)
- [blog] https://baseballsavant.mlb.com/sporty-videos?playId=1a148a1c-79b9-4168-8a77-5146aba10256 (best thread score 22.5; threads 1pl903e)
- [blog] https://kodoanalytics.com/yesterday-recap (best thread score 22.38; threads 1vqf5we)
- [blog] https://kodoanalytics.com/trends/rehab-tracker (best thread score 22.38; threads 1vqf5we)
- [blog] https://kodoanalytics.com/today (best thread score 22.38; threads 1vqf5we)
- [blog] https://kodoanalytics.com/stream-of-the-day (best thread score 22.38; threads 1vqf5we)
- [blog] https://kodoanalytics.com/prospects/stats (best thread score 22.38; threads 1vqf5we)
- [blog] https://kodoanalytics.com/players (best thread score 22.38; threads 1vqf5we)
- [blog] https://kodoanalytics.com/newsletter/sample (best thread score 22.38; threads 1vqf5we)
- [blog] https://kodoanalytics.com/news-feed (best thread score 22.38; threads 1vqf5we)
- [blog] https://kodoanalytics.com/live (best thread score 22.38; threads 1vqf5we)
- [blog] https://kodoanalytics.com/games (best thread score 22.38; threads 1vqf5we)

