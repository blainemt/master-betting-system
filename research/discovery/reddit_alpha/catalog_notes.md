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
