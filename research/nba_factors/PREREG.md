# NBA situational factors: frozen pre-registration (round NS1)

Registered 2026-10-21 (PT) and committed to git **before any NS1 outcome, hit rate, ROI or model fit against outcomes was computed.** Only feature construction and feature-only distributions (the 2023-24 cutoffs below) were looked at. Feature definitions: [FEATURES.md](FEATURES.md). Code: `models/nba_situ/` (`features.py`, `panel.py`, `analyze.py` written after this commit).

## 0. What is new vs. dead tests (do not re-run dead tests)
- Dead (NEGATIVE_RESULTS.md / edge_lab R1–R2): D1 b2b/three4/travel unders at team level; R-DVP/R-PACE offset models; C1 and R-BLOW star unders on strength proxies; F1/F3 hot/cold stat z-score reversals; R-ROLE; the pseudo-line rest/travel/pace/DVP covariance tests.
- **Reframings stated:**
  - S01 adds *player minutes load* to schedule density.
  - S11/S13 use *player-specific* blowout minute sensitivity, *play-by-play* garbage propensity and coach pull tendency rather than a star flag.
  - S09/S10/S22 condition opponent allowances on *player archetype* (not listed position) with fixed rule cutoffs.
  - S15/S16 regress *3P% luck with stable volume* (a makes-vs-attempts decomposition), unlike the F1/F3 stat z-scores.
  - S14 conditions vacated minutes on *bench quality*.
  - Every other S-test is new for real-line NBA props.
- Not duplicated (R3 owns these): scorekeeper assists, referee crew FT, OREB/DREB channel, bench overs in blowouts.

## 1. Common protocol
- **Population:** edge-lab R2 modal NBA contracts (`edge_lab.r2.panel`; latest valid two-sided quote ≥ 5 min pre-tip per book/strike, one modal strike per player/event/market, played and joined, graded only), copied read-only into `data/nba_factors/contracts.pkl`. Markets: player_points, player_rebounds, player_assists, player_threes. Seasons 2023-24 (labelled 2023), 2024-25 (2024), 2025-26 (2025).
- **Price:** primary = lower-median book decimal at the identical modal strike, vig retained. Best price is secondary. Pushes refund and count in N.
- **Benchmark:** p0 = R2 `market_p` (mean multiplicative no-vig across books).
- **Inference:** `edge_lab.stats.clustered`, 9,999 whole-game bootstrap draws, seed 21021, percentile 95% CI, centered one-sided p for ROI > 0; p = 1 if < 30 games.
- **Multiplicity:** **one BH pass at q = .10 over all 35 NS1 tests in §2–§4.** Unavailable tests enter at p = 1.
- **SURVIVOR iff** q ≤ .10 AND N ≥ 300 AND ≥ 30 games AND 2025+ median ROI > 0 (≥ 1 settled 2025+ bet). Survivors only become forward paper angle `paper:nba_situ` (pregame-only via `edge_log.log_legs`), and enter the Top 50 ranking only if the out-of-sample improvement holds. Nothing goes live.
- **Report** for every test: N/games, hit − implied, median ROI [CI], best ROI, p, q, and the 2025+ split. Failures are appended to `research/NEGATIVE_RESULTS.md`. No post-hoc variants: any change needs a new ID, registered first.
- **Data completeness:** the 2025-26 play-by-play and athlete heights are being fetched now (polite, ESPN). Rows missing a required feature abstain. Analysis runs once the fetch finishes or stops. Achieved coverage will be reported.

## 2. Single-factor rule tests (24), evaluated on all three seasons
Fixed cutoffs from the 2023-24 feature distribution (team-game level, no outcomes): blk_rate p80 = .0643; opp3pa_rate p80 = 36.63; bench_pm48 p20 = −4.13; fta_drawn p80 = 23.42; opp_ast_per_fgm p80 = .6499; garbage_game p80 = .2745; comeback p80 = .2882; pull_when_trailing p80 = 20.16. "Underdog" = t_net_rtg − ot_net_rtg ≤ −5 (as-of).

| ID | Population filter | Market | Side |
|---|---|---|---|
| S01 LOAD-DENSE | four_in_six = 1 AND min_last7 ≥ 100 AND min_ewm10 ≥ 30 | points | under |
| S02 ALT-2ND-NIGHT | altitude_second_night = 1 AND min_ewm10 ≥ 24 | points | under |
| S03 TRIP-DEEP | trip_game_no ≥ 4 AND min_ewm10 ≥ 24 | points | under |
| S04 OT-B2B | day_after_ot = 1 AND min_ewm10 ≥ 28 | points | under |
| S05 OPP-TIRED | opp_b2b = 1 AND rest_days ≥ 1 AND min_ewm10 ≥ 24 | points | over |
| S06 RETURN-GAME | first_back = 1 AND min_ewm10 ≥ 20 | points | under |
| S07 HEIGHT-ADV | posg ∈ {F, C} AND height_delta_pos ≥ +2.0 in | rebounds | over |
| S08 HEIGHT-DISADV | posg ∈ {F, C} AND height_delta_pos ≤ −2.0 in | rebounds | under |
| S09 RIM-PROTECT | arch = big AND ot_blk_rate ≥ .0643 | points | under |
| S10 3PA-FUNNEL | arch = shooter AND ot_opp3pa_rate ≥ 36.63 | threes | over |
| S11 BLOWOUT-SENS | blowout_sens ≤ −8 AND \|t_net_rtg − ot_net_rtg\| ≥ 8 AND mean(t_garbage_game, ot_garbage_game) ≥ .2745 | points | under |
| S12 RESILIENT-DOG | underdog AND t_comeback ≥ .2882 AND min_ewm10 ≥ 28 | points | over |
| S13 FOLD-DOG | underdog AND t_pull_when_trailing ≥ 20.16 AND min_ewm10 ≥ 28 | points | under |
| S14 THIN-BENCH-VACATED (CLOSE_KNOWN) | vacated_min ≥ 20 AND t_bench_pm48 ≤ −4.13 AND min_ewm10 ≥ 28 | points | over |
| S15 3P-LUCKY | three_luck ≥ +.08 AND .85 ≤ three_vol_ratio ≤ 1.15 | threes | under |
| S16 3P-UNLUCKY | three_luck ≤ −.08 AND .85 ≤ three_vol_ratio ≤ 1.15 | threes | over |
| S17 NATIONAL-STAR | national = 1 AND min_ewm10 ≥ 32 | points | over |
| S18 REVENGE | revenge = 1 AND min_ewm10 ≥ 20 | points | over |
| S19 FOUL-PRONE | p_pf36 ≥ 4.0 AND ot_fta_drawn ≥ 23.42 | rebounds | under |
| S20 HOME-AFTER-TRIP | home_after_trip_len ≥ 4 AND min_ewm10 ≥ 24 | points | under |
| S21 WEST-EARLY-TIP | early_tip = 1 AND home = 0 AND previous venue UTC offset ≤ −7 AND min_ewm10 ≥ 24 | points | under |
| S22 AST-FUNNEL | arch = creator AND ot_opp_ast_per_fgm ≥ .6499 | assists | over |
| S23 HOME-SPLIT | over if (home AND split_home_pts ≥ .08) or (away AND split_home_pts ≤ −.08); under if (away AND ≥ .08) or (home AND ≤ −.08) | points | as stated |
| S24 B2B-SPLIT | b2b = 1 AND split_b2b_pts ≤ −.08 | points | under |

## 3. Combined market-residual model (10 tests: 8 gated + 2 top-decile)
- **Target:** y = 1{actual > line} on non-push contracts, with offset logit(p0). Fit **per market**, walk-forward by season: train {2023} → predict 2024; train {2023, 2024} → predict 2025. Never fit on the predicted season.
- **Baseline features:** z_v4 = clip(logit(p_v4) − logit(p0), ±3), where p_v4 = P(X > line | NB(mu, alpha)) from the projection v4 out-of-fold mean/dispersion (`data/projection_cache/nba_*_scored.pkl`).
- **Situational features (numeric, train-median imputed with missing indicators, train-standardized):** rest_days(≤3), b2b, three_in_four, four_in_six, games_last7, travel_miles/1000, tz_shift, altitude_visitor, altitude_second_night, day_after_ot, trip_game_no(≤6), home_after_trip_len(≤6), home, early_tip, national, opp_rest_days(≤3), opp_b2b, rest_adv, min_last7, prev_min, first_back, missed_before(≤10), blowout_sens, revenge, age, height_delta_pos, team_height_delta, dvp_posg_<stat>, dvp_arch_<stat>, ot_pace, ot_def_rtg, ot_opp3pa_rate, ot_blk_rate, ot_dreb_pct, ot_opp_ast_per_fgm, ot_tov_forced, ot_fta_allowed, t_bench_share, t_bench_pm48, t_rot10, t_top8share, t_comeback, t_blown_lead, t_pull_when_trailing, t_pull_when_leading, mean garbage rate, signed and absolute net-rating gap, three_luck, three_vol_ratio, p_pf36, split_home_<stat>×(2·home−1), split_b2b_<stat>×b2b, line, log line. Plus CLOSE_KNOWN vacated_min, opp_vacated_min, starter_now.
- **Models:**
  - (B0) market p0.
  - (B1) v4-calibrated: offset logistic on z_v4 only.
  - (R) ridge offset logistic on all features, L2 penalty 20 on standardized coefficients (R2 convention).
  - (G) XGBoost binary:logistic with base_margin = logit(p0). Fixed hyperparameters, no tuning: depth 3, eta .03, 300 rounds, subsample .8, colsample .8, min_child_weight 50, lambda 10, seed 21021.
- **Probabilistic score (descriptive, not in BH):** log loss and Brier vs B0 and B1 on 2024 and 2025 separately, with a game-clustered bootstrap CI of the paired difference.
- **Bet tests M-R-<market>, M-G-<market> (8):** side = sign(p − p0); bet iff |p − p0| ≥ .03 AND p_side × median decimal − 1 > 0.
- **Top-confidence decile tests TOP-R, TOP-G (2):** within each test season, pool markets and rank contracts by calibrated gap = p_side − implied_side (the model's preferred side). Bet the top 10% at median price. This answers "does the top-confidence decile beat implied?"

## 4. Alt-strike test (1)
ALT1: non-modal strikes (other books' lines, `projection_cache` contract rows with modal = False) for the same player/event/market as a modal row.
- Anchor the v4 NB shape to the market: solve for the mean mu* such that P_NB(mu*, alpha)(X > modal line) = modal p0. Then p_alt = P_NB(mu*, alpha)(X > alt line).
- Bet the side with p_alt_side − alt no-vig implied_side ≥ .05 and EV > 0 at that strike's median price. Clustered by game, all three seasons.

## 5. Descriptive reports (not in BH; cannot create survivors)
- **D1 Calibrated-gap buckets:** for each of v4-raw, B1, R and G (test seasons), buckets 0–5, 5–10, 10–20, ≥ 20 points of gap = p_side − implied_side. Report N, mean model p, mean implied, realized hit (game-clustered CI), median-price ROI. The question is whether big gaps are real or model error.
- **D2 High-probability calibration (alt-ladder relevance):**
  - (a) Contract level: reliability of R/G/B1 for p_side ≥ .60, .70, .80.
  - (b) Box-outcome pseudo-ladder over all joined player-games: for integer strikes with predicted P(X ≥ k) in [.70, .95], reliability in .05 bins for the raw v4 NB and the market-anchored NB (from (4)). No prices are needed.
  - This answers "does a predicted 80% hit 80%?" for alt-line strikes.
- **D3 Feature importance:** ridge coefficients and XGBoost gain. Used only to explain picks (reasons for and against).

## Addendum A (registered 2026-10-21 ~12:55 PT, before any NS1 outcome computation; the analysis code does not exist yet)
Requested after R3 (cf2e791): the R3 ref-crew test lacked power because officials only covered 2023-24 and 2024-25. The 2025-26 ESPN summaries are being fetched by `models/nba_situ/fetch.py` (`summary_slim` keeps `officials`). These are **our own** tests with a different construction, not reruns of R3 cells.
- **Crew index (as-of):**
  - Game whistle rate w = (both teams' PF) / (both teams' possessions) × 100.
  - Official index = (Σ w over that official's games *strictly before the target date* + 30·L)/(n + 30) − L, where L = league mean w over all strictly-earlier games.
  - Crew index = mean over the game's listed officials (needs ≥ 2 with ≥ 1 prior game, else missing).
  - SD = SD of crew index across 2023-24 games (feature-only).
  - Label: close-time-known, since assignments are public about 9 h pre-tip.
- **Player FT propensity:** prior expanding FTA/FGA (≥ 200 prior minutes).
- **X1 REF-FT-OVER:** points over when FTA/FGA ≥ .35 AND crew index ≥ +1 SD.
- **X2 REF-FT-UNDER:** points under, same players, crew index ≤ −1 SD.
- **X3 REF-FOUL-BIG:** rebounds under when p_pf36 ≥ 4.0 AND crew index ≥ +1 SD (minutes risk for foul-prone players).
- These 3 tests join the single BH family, **now 38 tests** at q = .10. Same survivor gate.
- **Combined-model feature additions (§3), identical for R and G:**
  - crew_index, and crew_index × FTA/FGA.
  - arena_ast_index (as-of): home-arena residual of team AST/FGM vs each team's own strictly-earlier mean, averaged over both teams' games at that arena, with pseudo-count 40 team-games toward 0.
  - reb_channel_ratio (as-of): (min_ewm10/48)·(opp missed-FG EWMA·player DREB rate + own missed-FG EWMA·player OREB rate) ÷ (min_ewm10 × player REB-per-minute EWMA). DREB rate = DREB per on-court opponent miss, OREB rate = OREB per on-court own miss, both EWMA with half-life 10 games.
- If the 2025-26 summary fetch stops early (403/429), games without officials abstain. Coverage will be reported.
