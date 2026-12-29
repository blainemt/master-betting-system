# FBQ-824: Reddit alpha repo audit - leakage-checked re-tests

**Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False). Strongest counterargument first: the Reddit ideas are either unbuildable on local data (soccer market-residual/CLV have zero local legs, markets or outcomes; MLB F1/F2 has no real-vig consensus_main baseline; true BUM/Deception/Fatigue need pitch-level biomechanics absent locally), or their leakage-checked re-tests do not beat the real market. No self-reported Reddit ROI is treated as edge evidence.

## 0. Repo leakage audit (6 repos cloned read-only to `research/discovery/reddit_alpha/repos/`)

### github.com/thadhutch/sports-quant - 50-model walk-forward NFL O/U ensemble, top-3 consensus filter

- rolling_averages.py computes per-team cumulative averages BEFORE adding the current game's stats (causal for features); season reset only triggers when a team appears, so stale prior-season values can persist into a team's first game of the next season (staleness, not lookahead).
- rankings.py assigns ranks from feature_values before updating with the date's values (causal as written when each team plays once per date). The collector's 'same-day leakage' claim applies only if the pipeline is re-ordered to update before ranking; the published code does not update before ranking, but feature_values is never season-reset, so ranks can use prior-season averages.
- _features.py includes `ou_line` (the closing total) as a model feature; it is known at kickoff but embeds the closing market line inside the model input.
- _training.py trains 50 seeds per game-day on data strictly before current_date (walk-forward OK), but splits training randomly (train_test_split) and retains a seed if random-val accuracy > 0.50; selecting top-3 seeds by season-weighted validation accuracy is a noisy seed lottery rather than temporal validation.
- _scoring.py looks up confidence-bin accuracy for `current_season` = test season S, which is absent from the validation seasons (< S), so it returns 0 and biases the early-season algorithm score toward last season.
- analysis.py (the simulation that produces the published +ROI charts) selects `high_acc_bins = bins with Actual_Accuracy > 0.525` on the FULL backtest sample, then simulates betting only on those bins: explicit hindsight bin selection.
- Simulation assumes a flat -110/1:1 payout (1 win / -1.1 loss) with 1% Kelly, ignoring real two-way vig differences and line-shopping.
- **Retest:** Portable idea (leakage-free ensemble + top-3 consensus + market-residual) re-tested below on NFL game totals; hindsight bin selection excluded.

### github.com/enzo111-qcoder/football-market-residual-quant - Soccer 1X2 market-residual model on Pinnacle opening lines

- engineering.py processes matches grouped by date and applies day_updates after each date group, so same-day matches do not leak; league/team rolling features use prior matches only (strict chronological state trackers).
- residual_model.py fits L2 multinomial logistic with log(Pinnacle Shin) as offset; devig model selected on Era A (19/20-21/22) and frozen before Era B (22/23-25/26) - nested chronological, no leakage.
- Author explicitly labels Football-Data Max* quotes as a frictionless multi-book upper bound (no millisecond timestamps, no bookmaker attribution) and reports single-book benchmarks as not statistically significant; single-book ROI CIs are wide.
- one_bet_per_match enforced; BH-FDR and matchday-clustered SEs reported; no confirmed profitable single-book edge.
- **Retest:** Methodologically clean; zero local soccer legs/markets/outcomes in our fixed split -> INCONCLUSIVE (no substitution).

### github.com/celal-ay/oddsquant-football-clv-sample - Soccer dropping-odds / CLV 5,000-match sample + notebook

- Notebook evaluates cohort 'Close_ROI%' settled at closing odds and 'MidMove_ROI%' at the midpoint of open/close: neither price is executable at the decision time when the signal uses the move itself (hindsight price mismatch).
- README's 85,018-match headline yields use closing odds as the execution price and report +28% mid-move yield; closing price is not a tradable entry after the move is observed.
- Sample CSV is a 2026-12-22 snapshot spanning 2023-2026 including matches after our fixed-split test dates; precomputed dp_* columns embed closing information.
- **Retest:** No local soccer data for fixed-split retest -> INCONCLUSIVE; no open-to-close line-movement series exists locally in the fixed split, so the CLV/dropping-odds signal itself is not re-testable (only a closing-line anchor C4 and the market-residual model are tested on NFL totals below).

### github.com/Murray2061/Bernoullis-on-the-Mound - MLB Bernoulli suppression ranking + combinatorial entropy states

- Daily markdown tables carry season-to-date cumulative pitcher IP/DivR as of the report date (e.g., 2026-05-15 created on that date with season totals). They are retrospective rankings, not pregame forecasts; using same-day cumulative totals as a pregame feature would leak that day's outing.
- No train/test split, no market comparison, no timestamped prediction log; DivR split requires play-by-play base-out state that is absent from local box aggregates (local proxy uses starter runs allowed).
- Tier landmarks (S/A/B/C/D dummy lines) are fixed reference points, not fitted parameters; the suppression probability has no free parameters given league p_out.
- **Retest:** Ported as prior-season/rolling Bernoulli NB suppression feature; tested walk-forward on K/hits/outs/totals below.

### github.com/pancaketoes/Pitcher-Deception-Score - MLB pitcher deception: release-point variance, velo separation, spin-axis diff

- deception.py pulls Statcast 2023-01-01..2025-03-25 for a single Rays roster and computes a single cross-sectional score; min-max normalization is fitted on the same 15-pitcher sample it scores (in-sample scaling).
- No outcomes, no temporal holdout, no pregame timestamp; includes spring-2025 data in the 2025 sample. It cannot be used as a backtestable pregame feature without rebuilding from pitch-level data.
- Local Statcast aggregates lack release_pos_x/z, spin_axis and per-pitch-type splits; a proxy (prior-season whiff rate + outside-zone called-strike rate + called-strike share, equal weights) is tested below.
- **Retest:** Only proxy components testable locally; tested walk-forward below.

### github.com/isaac-ciravolo/fatigueDetector - MLB pitcher fatigue degradation index (Hawk-Eye biomechanics)

- Global fit: per-pitcher XGBoost contextual residual model and global IsolationForest are fitted on all 2023-2026 pitches, and MinMaxScaler scales degradation_index on the full dataset (transductive leakage for any holdout evaluation).
- Rolling 10-pitch within-game volatility is computed inside the same game (in-game tracking, not pregame); reported 14.0% false-alarm rate is evaluated on the same data used for fitting.
- Requires Hawk-Eye release extension / arm angle / 3D tracking absent locally; local box/PBP proxies (rest days, 7-day pitch load, last-3-start velo drop, workload ratio) are tested below.
- **Retest:** Only workload/rest/velo-drop proxies testable locally; tested walk-forward below.

## 1. Data inventory and F3 guardrail coverage

- `fs_parlay_legs.parquet` rows by sport: `{'NBA': 779307, 'NCAAB': 68286, 'NFL': 82076, 'NHL': 20302}` (NFL player props only; no game totals, no MLB, no soccer).
- `odds_hist.db` (read-only `?mode=ro`) events by sport: `{'americanfootball_nfl': 1010, 'basketball_nba': 3632, 'icehockey_nhl': 2633}`; NFL prop markets: `{'player_reception_yds': 63984, 'player_receptions': 57351, 'player_rush_yds': 23357}` (player props only).
- Odds API historical sport dirs: `['sport=nba', 'sport=ncaab', 'sport=ncaaf', 'sport=nfl', 'sport=nhl']` (no MLB, no soccer).
- Dec-2026 `quote_time_log` series counts: `{'NBA|KXNBAGAME': 20432, 'NHL|KXNHLGAME': 22172, 'NHL|KXNHLSPREAD': 44344, 'NBA|KXNBAAST': 204576, 'NHL|KXNHLTOTAL': 99774, 'NBA|KXNBAREB': 261476, 'NBA|KXNBASPREAD': 231528, 'NFL|KXNFLTOTAL': 60002, 'NCAAB|KXNCAAMBGAME': 103912, 'NBA|KXNBATOTAL': 203580, 'NFL|KXNFLSPREAD': 80944, 'NCAAB|KXNCAAMBSPREAD': 490432, 'NBA|KXNBAPTS': 239504, 'NBA|KXNBA3PT': 270312, 'NFL|KXNFLGAME': 6316, 'NCAAB|KXNCAAMBTOTAL': 606782, 'NHL|KXNHLPTS': 179060}`.
- Global Dec-2026 F3 quote_time_log + results.jsonl coverage (compact derived audit `research/freebuff_runs/fbq404_work/f3_audit.parquet`): rows=53206, ET dates=18, tickers=26678, gate 15+ dates & 23k+ legs = True.

## 2. NFL game totals: leakage-checked sports-quant ensemble + market-residual + new variables

- Coverage: REG games 2023-2026 = 1073 by season `{'2023': 272, '2024': 268, '2025': 271, '2026': 262}`; scored by season `{'2023': 272, '2024': 268, '2025': 271, '2026': 220}`; Nov 28-29 excluded; gid overlap reported per fold.
- Folds per fixed split: F1 train 2023 -> test 2024; F2 train 2023-24 -> test 2025; F3 train 2023-25 frozen -> test 2026 (YTD). Features strictly prior-game rolling PBP/box/weather; baseline F1/F2 = real-vig two-way closing total from `nfl_games.csv`; F3 = real Kalshi KXNFLTOTAL mid/ask.
- Variants: leakage-free bagged XGBoost ensemble (20 seeds), top-3 consensus filter selected on training-only validation, market-residual logistic (logit of real-vig market close offset, L2=10, ported from football-market-residual-quant), and 5 new candidates (C1 pace sum, C2 net EPA environment, C3 pass-rate x wind, C4 closing-line anchor, C5 rest x wind).

### NFL F1/F2/F3-close results vs B1 real-vig close

| fold | variant | n_rows | Brier model | Brier market | LL model | LL market | ECE model/market |
|---|---|---:|---:|---:|---:|---:|---|
| F1 | ensemble_avg | 530 | 0.27055 | 0.24968 | 0.74065 | 0.69250 | 0.1434/0.0418 |
| F1 | consensus_top3 | 378 | 0.27637 | 0.24977 | 0.75473 | 0.69269 | n/a |
| F1 | residual_mkt | 530 | 0.26948 | 0.24968 | 0.73546 | 0.69250 | 0.1045/0.0418 |
| F1 | C1_pace_sum | 530 | 0.27217 | 0.24968 | 0.74349 | 0.69250 | 0.1232/0.0418 |
| F1 | C2_net_epa_sum | 530 | 0.27198 | 0.24968 | 0.74316 | 0.69250 | 0.1462/0.0418 |
| F1 | C3_pass_x_wind | 530 | 0.26832 | 0.24968 | 0.73514 | 0.69250 | 0.1316/0.0418 |
| F1 | C4_ou_line | 530 | 0.26780 | 0.24968 | 0.73479 | 0.69250 | 0.1259/0.0418 |
| F1 | C5_rest_x_wind | 530 | 0.26969 | 0.24968 | 0.73873 | 0.69250 | 0.1418/0.0418 |
| F2 | ensemble_avg | 542 | 0.25883 | 0.25045 | 0.71190 | 0.69404 | 0.1005/0.0174 |
| F2 | consensus_top3 | 388 | 0.26352 | 0.25036 | 0.72175 | 0.69388 | n/a |
| F2 | residual_mkt | 542 | 0.25116 | 0.25045 | 0.69561 | 0.69404 | 0.0675/0.0174 |
| F2 | C1_pace_sum | 542 | 0.26272 | 0.25045 | 0.72109 | 0.69404 | 0.0949/0.0174 |
| F2 | C2_net_epa_sum | 542 | 0.26094 | 0.25045 | 0.71624 | 0.69404 | 0.1102/0.0174 |
| F2 | C3_pass_x_wind | 542 | 0.26060 | 0.25045 | 0.71590 | 0.69404 | 0.1064/0.0174 |
| F2 | C4_ou_line | 542 | 0.26117 | 0.25045 | 0.71710 | 0.69404 | 0.0945/0.0174 |
| F2 | C5_rest_x_wind | 542 | 0.25935 | 0.25045 | 0.71296 | 0.69404 | 0.1085/0.0174 |
| F3 | ensemble_avg | 436 | 0.25896 | 0.25017 | 0.71196 | 0.69348 | 0.0779/0.0044 |
| F3 | consensus_top3 | 258 | 0.26753 | 0.25043 | 0.72980 | 0.69400 | n/a |
| F3 | residual_mkt | 436 | 0.25381 | 0.25017 | 0.70083 | 0.69348 | 0.0833/0.0044 |
| F3 | C1_pace_sum | 436 | 0.26031 | 0.25017 | 0.71468 | 0.69348 | 0.0723/0.0044 |
| F3 | C2_net_epa_sum | 436 | 0.25782 | 0.25017 | 0.70971 | 0.69348 | 0.0585/0.0044 |
| F3 | C3_pass_x_wind | 436 | 0.26123 | 0.25017 | 0.71668 | 0.69348 | 0.0767/0.0044 |
| F3 | C4_ou_line | 436 | 0.26280 | 0.25017 | 0.71969 | 0.69348 | 0.0843/0.0044 |
| F3 | C5_rest_x_wind | 436 | 0.25888 | 0.25017 | 0.71187 | 0.69348 | 0.0760/0.0044 |

- NFL tests: 161; BH q<=0.05 improvements: 0; CI supporting improvement: 1.
### NFL F3 real Kalshi KXNFLTOTAL panel (Dec-2026)

- Coverage: raw KXNFLTOTAL rows=60002, events=48, tickers=912, ET dates=13; after pregame latest/spread<=0.05/ask_valid: rows=1824, graded rows=1482, graded games=39, graded ET dates=12 `['2026-12-03', '2026-12-06', '2026-12-07', '2026-12-10', '2026-12-13', '2026-12-14', '2026-12-17', '2026-12-19', '2026-12-21', '2026-12-24', '2026-12-25', '2026-12-26']`; ET slate mismatch=0. Note: results.jsonl has 0 NFL rows; outcomes graded from `nfl_games.csv` scores (same method as NFL-04). NFL-specific F3 Kalshi 15-ET-date gate FAILS (12 < 15) even though the global Dec-2026 quote_time_log+results gate passes across all sports (18 ET dates, 53,206 rows; no NFL rows in results.jsonl).

| variant | Brier model | Brier Kalshi mid | LL model | LL mid | ECE model/mid | buy-all ROI | selected EV>=2c n / ROI |
|---|---:|---:|---:|---:|---|---:|---|
| ensemble_avg | 0.17046 | 0.16278 | 0.51611 | 0.49208 | 0.0120/0.0199 | -4.17% | 402 / -0.0753949384477202 |
| residual_mkt | 0.16324 | 0.16278 | 0.49188 | 0.49208 | 0.0130/0.0199 | -4.17% | 415 / 0.022577705781107647 |
| C1_pace_sum | 0.17146 | 0.16278 | 0.51821 | 0.49208 | 0.0075/0.0199 | -4.17% | 374 / -0.08937605396290053 |
| C2_net_epa_sum | 0.16981 | 0.16278 | 0.51433 | 0.49208 | 0.0153/0.0199 | -4.17% | 375 / -0.050369300827456005 |
| C3_pass_x_wind | 0.17033 | 0.16278 | 0.51593 | 0.49208 | 0.0133/0.0199 | -4.17% | 351 / -0.10757356488181377 |
| C4_ou_line | 0.17302 | 0.16278 | 0.52145 | 0.49208 | 0.0136/0.0199 | -4.17% | 424 / -0.1260985484348771 |
| C5_rest_x_wind | 0.17000 | 0.16278 | 0.51470 | 0.49208 | 0.0081/0.0199 | -4.17% | 377 / -0.06630356249652648 |

Tail 85%+ (real asks): n=252, bust rate=7.94%; hidden 35-70c n=588.
- Hidden 35-70c residual-mkt fee-adjusted taker ROI: -5.73%.
- Tail 85%+ high-minus-low model-p success diff=0.0833, CI95=[0.000682773109243696, 0.16981813778198881], p_improve=0.026 (q_BH=0.313 across 253 tests; not significant; 12 ET dates < 15 coverage gate).

### NFL alternative-total panel (real-vig consensus from Odds API close_alts) and 85%+ tail bust rates

- Coverage: raw rows=458466, events pivoted=778, consensus event-points=37781, side rows=75562, games=737, seasons=[2024, 2025, 2026], unmapped team rows=0.
- F1: side rows=26518, games=268, tail>=0.85 n=1, bust rate=0.0000, hidden 0.35-0.70 n=13007.
- F2: side rows=28864, games=271, tail>=0.85 n=88, bust rate=0.1364, hidden 0.35-0.70 n=13855.
- F3: side rows=20180, games=198, tail>=0.85 n=2772, bust rate=0.0887, hidden 0.35-0.70 n=7367.
- Tail high-minus-low tercile tests: 9; BH significant improvements: 0; CI support: 1.

## 3. MLB pitcher suppression / deception / fatigue proxies

- Coverage: Final REG games `{'2023': 2388, '2024': 2391, '2025': 2395, '2026': 2399}`, starts `{'2023': 4776, '2024': 4781, '2025': 4789, '2026': 4797}`; ET/official date mismatch `{'2023': 0, '2024': 0, '2025': 0, '2026': 0}`; Nov 28-29 excluded.
- Features (strictly prior seasons/starts): Bernoullis NB suppression (`-log P(R<=runs|outs, league p_out)`), deception proxy (whiff rate, outside-zone called rate, called-strike share equal-weight z), fatigue proxy (7-day pitch load, rest, last-3-start velo drop vs prior-season mean, workload ratio), prior-season xwOBA allowed. No release-point/spin-axis/arm-angle data locally.
- Fixed multiplicative effects pre-declared (+/-2-5% per 1 SD); F1 priors 2023 -> test 2024, F2 priors 2023-24 -> test 2025, F3 priors 2023-25 -> test 2026. No real-vig MLB consensus_main baseline exists locally for F1/F2, so the dual-baseline gate cannot be met. F3 uses the existing real Kalshi K-rung side panel.

- MLB tests: 92; BH q<=0.05 improvements: 13; CI supporting improvement: 20.

| fold | test | n | mean_delta | CI95 | p_improve | q_BH |
|---|---|---:|---:|---|---:|---:|
| F1 | K_start|M4_velo_drop | 4781 | 0.00563 | [0.00377, 0.00746] | 0.001 | 0.023 |
| F1 | hits_allowed|M3_fatigue | 4781 | 0.01140 | [0.00787, 0.01505] | 0.001 | 0.023 |
| F1 | hits_allowed|M5_pitches_7d | 4781 | 0.00867 | [0.00417, 0.01292] | 0.001 | 0.023 |
| F2 | K_start|M4_velo_drop | 4789 | 0.00358 | [0.00183, 0.00512] | 0.001 | 0.023 |
| F2 | hits_allowed|M3_fatigue | 4789 | 0.01109 | [0.00804, 0.01408] | 0.001 | 0.023 |
| F2 | hits_allowed|M4_velo_drop | 4789 | 0.00413 | [0.00144, 0.00677] | 0.001 | 0.023 |
| F2 | hits_allowed|M5_pitches_7d | 4789 | 0.00994 | [0.00643, 0.01333] | 0.001 | 0.023 |
| F2 | game_total_runs|M1_suppression | 2395 | 0.02095 | [0.01092, 0.03119] | 0.001 | 0.023 |
| F3 | K_start|M4_velo_drop | 4797 | 0.00600 | [0.00440, 0.00766] | 0.001 | 0.023 |
| F3 | hits_allowed|M3_fatigue | 4797 | 0.01961 | [0.01630, 0.02313] | 0.001 | 0.023 |

### MLB F3 real Kalshi K-rung side panel (reused corrected both-sides panel from FBQ-822)

- Panel: rows=16868 (of 16868), games=2375, ET dates=184 (2026-03-25..2026-09-27), outcome mean=0.5150.

| variant | Brier model | Brier Kalshi mid | LL model | LL mid | buy-all ROI | selected EV>=2c n / ROI |
|---|---:|---:|---:|---:|---:|---|
| base | 0.26196 | 0.23957 | 0.72439 | 0.67203 | -5.16% | 6225 / -0.07774056923086142 |
| K_suppression | 0.26545 | 0.23957 | 0.73333 | 0.67203 | -5.16% | 6414 / -0.07733426297135554 |
| K_deception | 0.26397 | 0.23957 | 0.72942 | 0.67203 | -5.16% | 6314 / -0.08482762285451122 |
| K_fatigue | 0.26194 | 0.23957 | 0.72460 | 0.67203 | -5.16% | 6247 / -0.07364617279018253 |
| K_combo | 0.26796 | 0.23957 | 0.74013 | 0.67203 | -5.16% | 6526 / -0.07942392699272782 |

- Panel ask range: [0.35, 0.7]; tail 85%+ (real asks): n=0, bust rate=None; hidden 35-70c n=16868.
- Hidden 35-70c: hit rate=0.5150, mean ask=0.5230, fee-adjusted taker ROI=-5.16% CI95_gid=[-0.05493512788038847, -0.04829122927506628], Brier base/mid=0.26196/0.23957.
- MLB 85%+ K-rung tail panel is not in this 35-70c side panel; FBQ-822's broader real-ask tail check reported n=10,989, bust rate 10.00%, high-minus-low prior-ump r_oz success diffs +0.0065 to +0.0072 with all 95% CIs spanning 0 (p=0.189-0.304, q_BH=0.911).

## 4. Soccer market-residual and CLV/dropping-odds repos

- INCONCLUSIVE: no soccer rows in `fs_parlay_legs.parquet`, `odds_hist.db`, `odds_api_historical`, Dec-2026 `quote_time_log`, or forward results. No substitution is made. The portable market-residual pattern (logit market offset + L2 feature residual) is tested on NFL totals above (variant `residual_mkt`). The CLV/dropping-odds signal itself is not re-testable locally: our split has only single closing snapshots per event (`nfl_games.csv` closing total; `odds_api_historical/sport=nfl/kind=close`, `close_alts`), so no open-to-close movement series exists; only a closing-line anchor (C4 `ou_line`) is tested.

## 5. Multiplicity and gate summary

- Total tests: 253; BH q<=0.05 improvements: 13 (13 MLB Poisson-deviance gains vs prior-only baseline, 0 market/ROI improvements); CI supporting improvement: 21.
- Interpretation of the MLB deviance gains: they improve on a prior-season pitcher-rate baseline only, not on any market baseline (F1/F2 real-vig MLB baseline absent; F3 loses to Kalshi mid on Brier/logloss; fee-adjusted taker ROI is negative). They are not evidence of alpha or a deployable fix under the dual-baseline rule.
- Gates: EDGE=False; DEPLOYABLE_FIX=False; nfl_dual_baseline_F1_F2=False; nfl_beats_kalshi_F3=False; ROI CI positive tests=0; tail-filter significant=False.
- EDGE requires beating BOTH B1_market_close (F1/F2) and Kalshi mid (F3) OOS on Brier/logloss, fee-adjusted taker ROI > 0 with clustered CI > 0, BH q<=0.05 across every cell, >=50 bets. This fails on all testable cells. INCONCLUSIVE applies to soccer (zero local data) and MLB F1/F2 (no real-vig baseline).

## 6. Hard-rule compliance

- Read-only derived inputs; `data/odds_hist.db` opened only with `file:...?mode=ro` (counts only). No translated_main_fair rows; ET slate dates converted from UTC; exact ceil fee `ceil(7*p*(1-p))/100`; no maker-ROI claim; no bets/orders/APIs/recorders/live models; no git commit/push; no tracked report overwritten.
- Artifacts: `fbq824_reddit_repo_audit_retests.py`, `fbq824_reddit_repo_audit_retests.json`, `fbq824_reddit_repo_audit_retests.md`, `fbq824_reddit_repo_audit_retests_preds.csv` (104952 rows). No intermediate prediction dumps created.
