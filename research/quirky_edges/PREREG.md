# Quirky edges — preregistration v1 (written Nov 25 2026 ~12:15 AM PT, BEFORE any outcome below was computed)

Blaine (Nov 24, 11:53-11:58 PM PT): bench-side/basket-choice video (Haralabos Voulgaris, My First Million #674, YouTube eQF1oLwdWcM, uploaded 2025-02-07) — "what do you think… can you use firecrawl to find other things like this"; "get creative and think of quirky things like that then test them"; "tests must be applicable to this season"; find recent structural CHANGES the market may underprice.
Paper research only. No Kalshi orders.

Disclosure: the earlier bench_side study (research/bench_side, Oct 28; 2022-23 train / 2023-24 test) is already known to me: physical-end shooting effects were rejected; an arena x orientation half-profile association (pooled -5.35 pts in D) was kept as observational. Nothing else below has been looked at. The NBA PBP table (data/nba_games_pbp.parquet) was built but no outcome column was summarized before this file was committed.

## Windows (Blaine rule Nov 24 11:56 PM: must apply to THIS season)
- PRIMARY (verdicts): seasons starting 2021, 2022, 2023, 2024 (2021-22 .. 2024-25). MLB: 2021-2024. PBP-based NBA tests: 2022-23 .. 2024-25 (mirror has no 2021-22 court-side data).
- RECENT OOS: 2025-26 season (MLB 2025). Must keep the PRIMARY sign.
- FINAL HOLDOUT: 2026-27 YTD (NBA/NHL/CBB through Nov 23; NFL/CFB 2026 season YTD). Reported once; same sign required to call anything an edge. Where no 2026-27 data exist for a test (court-side PBP, MLB), the holdout is "N/A — forward only".
- CONTEXT ONLY: seasons <= 2014 for pre/post-publication comparison of found-online quirks.
- An item is an EDGE only if: PRIMARY effect q_BH < 0.10 (BH across ALL tests in this file, one family) in a direction, RECENT OOS same sign, and for bet-type tests PRIMARY ROI > 0 at closing prices. Otherwise PERSIST-NOT-SIG / NULL / REVERSED (significant against the claim).
- All tests two-sided; the claimed/hypothesized direction is written down here and sets the sign.

## Grading conventions (same as historical_trends/PREREG.md)
Totals/spreads graded vs CLOSING line; pushes excluded from rates, 0 profit; ROI at actual close prices if present else -110. ML = win rate minus no-vig implied probability. One side per game. Situational inputs only from earlier games (no lookahead). Data: historical_trends/data/games_*.parquet (+ raw nflverse for referee/surface), ESPN csv (tip time + venue, 2023-24 onward), NBA PBP mirror (data/nba_games_pbp.parquet).

## A. The video claim (Voulgaris basket choice)
- QV1 NBA "flip" games: at each arena the NORMAL visitor first-half end = modal end visitors attacked in 1H in earlier games at that arena (current + previous season, leave-current-out, >= 10 prior games). Flip = visitor attacks the other end. Claim: flip -> 2H relatively higher. Metric D = (2H total - 1H total); test mean D(flip) - D(normal), Welch t.
- QV2 Pregame-predictable version: visitor's prior road flip rate (>= 8 prior road games, current + previous season) >= 0.5 -> predicted flip. Test D(pred flip) - D(not). Also report the number of teams/seasons with flip rate >= 0.5 (is anyone still doing it?).
- QV3 Flip games full-game total vs close: over rate (claim: overs via late fouls/OT).
- QV4 Arena backdrop/end effect persistence: per arena-season, home team points-per-half when attacking 'right' minus 'left' (regulation halves). Test: correlation of arena effects season t vs t+1 (pooled over consecutive season pairs). Claim: positive (stable end effect).
- No half-total odds are archived, so QV1-2 are measured in points, not ROI. Kalshi/other half lines would be needed for a bet test.

## B. ORIGINAL hypotheses (mine; marked ORIGINAL in QUIRKS_CATALOG.csv)
- QO1 NBA Eastern-time visitor at a Pacific arena (LAL, LAC, GS, SAC, POR) — visitor body clock ~10 PM+ ET at tip: visitor ATS. Hypothesis: visitor fails to cover.
- QO2 Same games: total. Hypothesis: under.
- QO3 NBA referee crew whistle: crew mean of each official's prior FTA-per-game (official appears via foul calls in PBP; prior games only, >= 15 prior games each) in top tercile of the season-to-date distribution -> over. (Assignments are published ~9 AM ET game day, so knowable pregame.)
- QO4 NBA games within 7 days after a DST change (first Sun Nov; second Sun Mar) -> under.
- QO5 NBA first home game after a road trip of >= 5 games -> home ATS. Hypothesis: home fails to cover (letdown/"home rust"); two-sided.
- QO6 NBA final game of a road trip of >= 5 games (next game is at home) -> visitor ATS. Hypothesis: visitor covers ("getaway" motivation).
- QO7 NBA visitor at DEN or UTA on 0 days rest -> home ATS. Hypothesis: home covers (altitude x fatigue).
- QO8 NBA Cup group-stage games (point-differential tiebreaker) -> favorite ATS. Hypothesis: favorite covers (run up the score). Cup flag from ESPN event notes; if unobtainable, UNTESTED.
- QO9 NBA Cup group-stage games -> over.
- QO10 NBA |close spread| >= 13 -> over (garbage time / bench minutes).
- QO11 NBA local tip before 4 PM (matinee) -> under.
- QO12 NBA marquee days (Christmas Day, MLK Day, league opening night) -> over.
- QO13 NBA each team's first game after the All-Star break -> under (rust).
- QO14 NFL Thanksgiving + Christmas Day games -> under.
- QO15 NFL grass vs artificial surface: grass games -> under (two-sided).
- QO16 NFL referee (crew chief) prior total residual: chief's mean (actual total - close total) over his prior games (>= 16, current + previous 2 seasons) top tercile -> over.
- QO17 NHL warm-climate arenas (TB, FLA, DAL, VGK, ANA, LA, SJ, ARI/UTA) in October or April (soft ice) -> under (two-sided).
- QO18 NHL local start before 2 PM -> under (two-sided).
- QO19 MLB day game (local start before 5 PM) where both teams played a night game the previous day -> under.
- QO20 MLB Coors Field over rate (market over-adjusts? two-sided; hypothesis under).
- QO21 CFB kickoff at or after 10 PM ET -> over.
- QO22 CBB neutral-site games in November (early-season events) -> under (unfamiliar shooting backdrop).
- QO23 NBA Pacific-arena home team in afternoon local tip hosting East team (body clock favors visitor) -> visitor ATS. (Covered by QO11 data; separate test.)
- QO24 NFL dome team playing outdoors with temp <= 40F -> dome team ATS fails (found-online folklore, retested).
- QO25 NFL night game (kickoff >= 8 PM ET) with Pacific visitor vs Eastern home -> visitor ATS covers (circadian literature, Smith et al. 1997; found-online).
- QO26 NBA second half after a high-foul first half: games where 1H FTA total is top tercile -> D (2H-1H) lower (regression to mean of whistle). Descriptive points (no half lines).

## C. Regime changes (recent structural changes; did the market lag?)
- R1 NBA 2023-24 post-All-Star (from Feb 22 2024) vs pre: over rate. Hypothesis: unders after the mid-season officiating shift.
- R2 NFL 2024 dynamic kickoff: weeks 1-6 2024 over rate (two-sided; market may not have priced longer drives/field position).
- R3 NFL 2025 touchback-to-35: weeks 1-6 2025 over rate (two-sided).
- R4 CFB 2023 clock rule (clock runs after first downs): weeks 1-5 2023 over rate. Hypothesis: under.
- R5 MLB 2023 pitch clock / shift ban / bigger bases: games through May 31 2023 over rate. Hypothesis: over.
- R6 Cross-sport early-season lag (predictive): for each sport-season in the window, signal = mean actual total in the season's first 14 days minus previous season's mean actual total; bet over (signal > 0) or under (signal < 0) for days 15-45. Pooled across NBA/NFL(weeks 3-6)/NHL/CFB/CBB/MLB. Hypothesis: positive ROI (books lag regime shifts).
- Untestable now (documented): 65-game rule (needs player-games/props), coach challenge, hip-drop ban, NHL goalie gear, MLB ABS 2026 (no 2026 MLB odds yet), CFB 2-min warning (can be folded into R4-style test for 2024 later), portal/NIL churn (needs roster continuity data).

## v2 addendum (Nov 25 2026 ~12:50 AM PT, before computing; prompted by Firecrawl find: van Bommel/arXiv 1602.08754 NBA scorekeeper bias)
- QS1 NBA arena scorekeeper assist generosity: per arena-season, share of made FGs credited with an assist (both teams) minus that season's league share. Test: correlation season t vs t+1 across arenas (pairs 22->23, 23->24, 24->25 PRIMARY; 25 as part of the 24->25 pair is excluded from PRIMARY: PRIMARY = pairs 22->23 and 23->24; OOS = pair 24->25 -> 25-26). Claim: positive (persistent arena factor -> assist props at generous arenas).
- QS2 Same for blocks per opponent FGA.
- QS3 Visiting-team assist share at an arena minus visitors' league share: persistence (is the bias against/for visitors stable?).
- Edge rule: persistence r>0 with q_BH<0.10 (BH over QS1-QS3 together with v1 family is not possible post hoc; QS family gets its own BH, reported as such) AND OOS pair r>0. Prop-level ROI needs historical assist prop lines (not archived) -> forward test on Kalshi/Dabble assist props.
