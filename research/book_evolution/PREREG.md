# book_evolution / book_blindspots — PREREGISTRATION v1 (written Nov 25 2026 ~12:55 AM PT, BEFORE any outcome below was computed)

Blaine (Nov 25 12:32–12:34 AM PT): "dig deep and see what books might be missing and run experiments… also see what the books have taken into account and changed in the past 10 years… or just over time", plus (via head coach) EXTRAPOLATE the timeline into forward predictions, and explain WHY Pinnacle is the sharpest book and whether its no-vig price should be a model input/benchmark for Kalshi.
Paper research only. No orders.

## Windows (Blaine rule, standing orders)
- Game lines (historical_trends/data/games_*.parquet; season = start year): CONTEXT 2007–2014 (MLB 2010–14; NFL 1999–2014), MIDDLE 2015–2020 (context for timelines), **PRIMARY 2021–2024**, **OOS 2025** (2025-26; MLB 2025), **HOLDOUT 2026** (2026-27 YTD; no MLB).
- NBA player props across books (data/odds_hist.db prop_lines, last snapshot before tip; outcomes from data/nba_factors/player_features.pkl): **PRIMARY 2023-24 + 2024-25**, **OOS 2025-26**. HOLDOUT 2026-27 = master.db quotes + Kalshi settlement (below).
- Pinnacle/Kalshi current season (master.db quotes, grok_work/nba_edge_2026-11-24 ladder_nba + settle_nba): DISCOVERY games Oct 21–Nov 10 2026, **OOS games Nov 11–Nov 23 2026**.
- Verdicts come from PRIMARY; a lead must keep its sign in OOS and HOLDOUT. Older seasons only describe evolution/decay.

## Statistics
- One bet per game per test (game-level clustering by construction for game lines). Props: game-cluster bootstrap (B=2000) for CIs; prop tests' p-values from cluster bootstrap or cluster-robust z.
- BH across the whole Part B + Part E family below (all PRIMARY p-values together, ~40 tests). BY reported too. Cumulative test count reported (registry total + this family).
- Both directions: every bet test reports the stated side and the opposite side; a significant opposite result counts as a finding (REVERSED), not hidden.
- Grading at closing prices (game lines: real over/under odds when present, else −110; ML at real closing ML). Props: at each book's posted price for the bet side.
- No retuning of thresholds after seeing outcomes; any new idea goes to PREREG v2.

## PART A — evolution metrics (descriptive, per sport × season; no BH, these are measurements)
A1 Spread MAE |margin + home_spread| and total MAE |points − total| by season (lower = sharper; normalised by the season's outcome SD as "efficiency ratio" MAE/SD).
A2 Open→close information: MAE(open) − MAE(close) by season, and mean |close − open| (how much the market moves = price discovery / automation).
A3 Moneyline calibration: logistic slope of outcome on logit(no-vig home p) by era (slope<1 = favourites under-, longshots over-priced); dog (+200 or longer) ROI by era (favourite–longshot bias).
A4 Home advantage: actual mean home margin vs priced (−spread) mean, by season (did books track the HFA decline?).
A5 Totals bias: over rate and mean (points − total) by season.
A6 Book margin: ML overround (sum of implied probs − 1) by season where both sides exist.
A7 NFL key numbers: share of closing spreads at |3| and |7| by era.
A8 Props maturity (odds_hist 2023-24→2025-26): per-season median overround by book, cross-book line dispersion (SD of line across books for same player/market/game), and calibration (over hit rate − no-vig p_over) by book.

## PART B — blind-spot bet tests (preregistered direction; both directions reported)
Game-line tests (PRIMARY 2021–24 / OOS 2025 / HOLDOUT 2026). "res" = home margin + home spread (ATS residual).
- B01 ATS residual autocorrelation (all sports exc. MLB): bet team whose previous-game ATS residual was ≤ −1 SD (market overreacts to bad game ⇒ bounce). Opposite = momentum.
- B02 Same as B01 restricted to first 30 days of a season (priors stale; market under-updates early ⇒ prediction: MOMENTUM early). Bet momentum side.
- B03 Steam overshoot: spread moved ≥ 2 pts (NFL/NBA/CFB/CBB, NHL/MLB skip) open→close: bet AGAINST the move at close. Opposite = follow.
- B04 Total moved ≥ 2 pts (NFL/NBA/CFB/CBB) or ≥0.5 (NHL/MLB): bet AGAINST the move.
- B05 Public-team shading: bet AGAINST popular teams ATS (NFL DAL, GB, KC, PIT, SF, PHI; NBA LAL, GSW, BOS, NYK) — ML for MLB (NYY, LAD, BOS, CHC) and NHL (TOR, MTL, CHI, BOS, NYR).
- B06 CBB November (portal/NIL roster churn): bet the UNDERDOG ATS in games dated Nov (season-start priors over-trust last year's favourites).
- B07 CFB weeks 1–3 (dates before Sep 22): bet UNDERDOG ATS (same churn logic).
- B08 CFB weeks 1–3 UNDERS (new rosters ⇒ offence lags).
- B09 CBB tail totals: UNDER when total ≥ 160; B10 OVER when total ≤ 125 (models regress tails too much ⇒ prediction UNDER-high / OVER-low; both reported).
- B11 NBA tail totals: UNDER when total ≥ season's 95th pct of totals (computed from prior season); B12 OVER when ≤ prior-season 5th pct.
- B13 Moneyline FLB modern: bet longshot dogs +250 or longer in NHL; B14 same in MLB; B15 same in CFB/CBB pooled (thin, recreational) — prediction: longshots OVERpriced ⇒ bet favourite side is the "stated" side (opposite reported).
- B16 Late-season NBA (after Mar 1) team with season win% < .35 as ATS underdog: bet them (tank pricing over-adjusts). Opposite reported.
- B17 NFL totals in games with a team on short rest (Thursday, rest ≤ 4) UNDER.
- B18 NHL away team on the 2nd night of a back-to-back (rest=1 from schedule) ML: bet AGAINST (fade tired road team).
NBA props, odds_hist books (PRIMARY 2023-24+2024-25 / OOS 2025-26):
- B19 Outlier-book line: when a book's line differs from the cross-book median line (≥3 books) by ≥ 1.0 (pts) / 0.5 (reb, ast, threes), bet the side that the outlier line makes cheaper vs consensus (e.g. outlier line lower than median ⇒ bet OVER at that book). Prediction: + (books copy late; outliers are stale).
- B20 Retail overs shading: bet UNDER at DraftKings/FanDuel/BetMGM/Caesars (williamhill_us) main lines (all players). Prediction: + vs −vig, i.e. under hit rate > break-even.
- B21 Bench players (median line in bottom quartile of the player's market) UNDER vs star (top quartile) — test is UNDER on bench players at best available price.
- B22 Recency overreaction: player's last-3-game average − line ≥ +25% of line (hot) ⇒ bet UNDER at consensus best price; B23 cold (≤ −25%) ⇒ bet OVER.
- B24 Teammate-out usage: a teammate with season minutes ≥ 28 DNP'd this game (box-score DNP; caveat late scratches) ⇒ bet OVER points for the player's team starters. Prediction: priced (null).
- B25 Best-price shopping: bet the side whose best available price across books exceeds the consensus no-vig fair price by ≥ 3 pp; prediction +ROI (stale-line value). This is the "line shopping" edge.
Kalshi / Pinnacle current season (master.db quotes + nba_edge ladder/settle; DISCOVERY ≤ Nov 10, OOS Nov 11–23):
- P1 Accuracy: on the common set (same player/market/line, last pregame quote of each source), compare Brier and log loss of Pinnacle no-vig p_over, DraftKings no-vig, FanDuel no-vig, Bovada no-vig, cross-book consensus no-vig, Kalshi mid. Prediction: Pinnacle ≤ retail books; Kalshi mid ≈ Pinnacle. Paired game-cluster bootstrap.
- P2 Information: logistic blend y ~ logit(Kalshi mid) + (logit(Pinnacle nv) − logit(Kalshi mid)) fit on DISCOVERY, scored on OOS vs Kalshi mid alone. Prediction: weight on the Pinnacle gap > 0 and OOS log loss improves.
- P3 Bet test: buy the Kalshi side (YES or NO) where Pinnacle no-vig − (Kalshi ask + fee) ≥ 0.03; ROI per contract on OOS (and DISCOVERY reported). Same for consensus-retail no-vig (P3b) as control.
- P4 Same P1 for NHL props/game lines if Pinnacle has them with outcomes (descriptive only if n<500).

## PART E — extrapolation hypotheses (see EXTRAPOLATION.md; registered here before outcomes)
- E1 Diffusion lag: prop efficiency improves season over season (2023-24 → 2025-26): median overround falls, cross-book line dispersion falls, |calibration error| falls. Test: trend sign per metric (cluster bootstrap of 2025-26 minus 2023-24).
- E2 Homogeneity: the cross-book consensus no-vig is at least as accurate as every single book (log loss) in 2023-24..2025-26; no single retail book beats consensus.
- E3 Kalshi is a follower market: Kalshi mid is NOT more accurate than Pinnacle no-vig (P1), and Pinnacle adds information (P2).
- E4 Incentive-locked shading persists: retail-book OVER prices on stars (top-quartile lines) are more expensive vs consensus than UNDER prices, in every season (shading doesn't shrink). Test: mean (implied over − implied under) asymmetry by season and book tier.
- E5 Churn shock: early-season spread MAE / late-season spread MAE in CBB and CFB is higher in 2021–2025 (portal/NIL) than 2015–2019. Test: ratio difference, game bootstrap.
- E6 Secular scoring drift lags: over rate in a season correlates positively with that season's change in mean scoring vs the prior season (books anchor on last year). Test: pooled across 6 sports, 2008–2025 (seasons), Spearman; PRIMARY-only subset also reported.
- E7 Thin markets remain less efficient: CBB/CFB spread efficiency ratio (MAE/SD of margin) stays worse than NBA/NFL, and the gap has not closed since 2015. (Descriptive trend; test = slope of the gap 2015–2025.)
- E8 Market-move information share rises over time (automation + sharp market-making): fraction of open-line error removed by the close (A2 / MAE(open)) increases from CONTEXT to PRIMARY in every sport with opens. Test: era difference per sport.

## Kill / promotion
- A bet test is an EDGE candidate only if PRIMARY q_BH < 0.10, ROI > 0 after the real price, same sign in OOS and HOLDOUT (when n ≥ 30). Candidates go to forward paper tracking only; nothing is bet from this file.

---
# PREREG v2 (Nov 25 2026 ~2:05 AM PT) — written AFTER v1 outcomes, BEFORE the outcomes below
Deviations from v1 (recorded honestly): B01–B03 run on NFL/NBA/CFB/CBB only (NHL puck lines have no reliable prices → grading at −110 is invalid); B03/E8 opening lines are reliable only in SBR seasons (≤2021/22), ESPN 2023+ "opens" are early-week lines and were excluded; B24 untestable (player_features stores no DNP rows); E7 cross-sport MAE/SD is not comparable across sports (mismatch-heavy CBB/CFB margins inflate SD) → reported as descriptive only.

**K1 (post-hoc idea from P1 output, so EXPLORATORY even though preregistered here):** On Kalshi NBA prop rungs that coincide with a sportsbook main line (Bovada-matched set, superset of the Pinnacle set), YES (over) is overpriced at the mid; buying NO at no_ask + fee has positive EV. Split DISC ≤ Nov 10 / OOS Nov 11–23, game-clustered. Both sides reported. Promotion only after a forward window (games Nov 25 → Dec 21) with ≥ 40 games and 90% LCB > 0.
**K2 forward (lane):** same as K1 from Nov 25 on, frozen now.
**E9 (exploratory, already partly seen):** NFL priced home-field fell faster than actual HFA after 2020 (books over-learned the COVID-season shock) → home ATS > 50% in 2021–2025; HOLDOUT 2026 is the check.
