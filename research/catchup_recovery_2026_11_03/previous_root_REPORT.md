# NHL / NFL / CFB model audit — November 2, 2026

Generated 2026-11-02T21:13:24.536717-08:00.

**Decision: no new model is certified for betting.** The new hierarchical player models improve a documented recent-average baseline, but lose to the current saved v2 models on matched 2025 fixed-line tests. Exact-line graded replay improves NHL and does not improve NFL. No evaluated market establishes a dependable positive return after costs. Zero candidate flags is the correct result of these checks. There is no reliable-win guarantee.

Implemented an independent research package at `models/sport_priors/`, a read-only `scripts/sport_candidates.py`, frozen 2023-train / 2024-calibration artifacts, all requested available player markets, team-score models, and dated slate exports. Existing production distributions were retained. NBA model code was outside this run’s changes.

**What the current code actually does.**

- NHL v1 (`models/nhl.py`) resets to current-season last-10 SOG and a fixed 1.5576 prior with weight 10. Newer `models/v2/nhl/core.py` and `v3_features.py` retain cross-season windows, TOI, PP/ES/SH exposure and position rate shrinkage. They are not all using only six games. However, the daily writer emits only shots and points, assumes positive TOI, uses roster membership rather than a confirmed lineup, and defaults an unknown opposing goalie to a pooled save prior. Training’s explicit starter marker is not itself a timestamped pregame confirmation. Missing split-TOI handling already has a separate repair policy; this run did not change it.
- NFL v1 retains up to 365 days; v2/v3 use prior same-team history, prior snaps, route proxies and opportunity chains. Both the feature builder and daily writer exclude players with fewer than three same-team games, and QBs with prior attempts below the gate. Transfers and rookies can therefore disappear. Current injury/weather context is often explanatory, not in the selected predictor columns. Prior weather or observed final weather is not a forecast known before kickoff. No independent anytime-TD market is in the saved five-market NFL daily model.
- CFB already has a research-only model with role pseudo-games, lagged form, opportunity proxies and a three-appearance eligibility gate. It lacks true snaps, reliable transfer/active/QB-announcement coverage and timestamp-certified historical prop prices. Receiving categories sometimes lack targets and positions are category proxies. Existing CFB game archives explicitly mark historical quote issue time uncertified. The original usable player panel stopped October 24; this run captured 34 completed public ESPN summaries and extends it through October 31. This is captured FBS scoreboard coverage, not a claim of every college game.
- NHL/NFL shared game-model runtime retires the old SBR-trained NHL game artifacts. They were not loaded or re-enabled. New team-score research uses official cached boxscores and nflverse/ESPN histories.

**Data coverage. Counts below are player-games, including low-volume participants.**

| Sport | Player-games | Games in source panel | Latest played date | Missing measured exposure |
|---|---|---|---|---|
| NHL | 158322 | 4167 | 2026-11-01 | 0 |
| NFL | 39906 | 1965 | 2026-11-01 | 977 |
| CFB | 77589 | 3521 | 2026-10-31 | 0 |

Game counts include future schedule entries for football; latest played date comes from usable player outcomes. NFL has 977 historical records without matched snaps; these are marked missing rather than silently treated as zero. CFB exposure is explicitly a team-play proxy, not measured player snaps.

**New hierarchy and settlement.** For each player, career history before last season shrinks toward a position archetype; last season shrinks toward that career estimate; current-season per-exposure rate shrinks toward last season. Fixed equivalent-game strengths (career, last-season, current-rate prior) are NHL (12,10,6), NFL (6,6,4), CFB (4,4,3). Recent five-game exposure shrinks toward prior-season/career/role exposure. NFL separately projects snap share and team plays. A mover retains individual rate history. A player with no history gets an explicit role prior and is withheld from flags. These are position archetypes, not individually scouted draft/college talent priors.

NHL exposure is TOI, including an explicitly marked starter population for saves. NFL exposure is offensive snaps; receiving/rushing/TD support includes eligible RB/WR/TE/QB/FB populations as available. Anytime TD is the binary scoring event from rushing, receiving, special-teams, defensive or recovery TD fields, excluding passing TD credit to the quarterback. College exposure uses team plays; boxscore inclusion still creates a conditional-on-participation population. Opponent-position outcome rates receive strong shrinkage. Injury and lineup evidence gates participation; teammate injury effects and weather effects have not been causally validated and do not receive invented probability adjustments.

Counts use a training-only dispersion model. Yard distributions use signed empirical residuals, retaining negative rushing yards. A positive-slope market CDF transform is fitted only on 2024; it preserves monotonicity across thresholds and over/under/push mass. Kalshi N+ maps to N−0.5, so 2+ means X≥2. Dabble integer lines expose an explicit push/void mass and require entry repricing.

**Historical evaluation.** Hyperparameters are fixed in source. Distribution estimation uses seasons through 2023; CDF calibration uses 2024; 2025 is held out and 2026 is a subsequent test. Every player/team feature uses strictly earlier dates, with whole-date updates. Thresholds are the documented fixed lines in `data.py`, including NHL SOG 1+ through 4+. No price features enter these independent player models. Baseline below means the explicit recent-average baseline in `core.py`, with its own training residuals/dispersion and no CDF calibration; it is not the current v2 model.

| Sport | Market | 2025 threshold rows | 2025 baseline LL | 2025 new LL | 2026 baseline LL | 2026 new LL | 2026 new Brier | 2026 ECE |
|---|---|---|---|---|---|---|---|---|
| NHL | player_shots_on_goal | 188920 | 0.4901 | 0.4733 | 0.4987 | 0.4715 | 0.1546 | 0.6% |
| NHL | player_points | 94460 | 0.4463 | 0.4351 | 0.4588 | 0.4404 | 0.1427 | 0.7% |
| NHL | player_goals | 94460 | 0.2463 | 0.2419 | 0.2555 | 0.2475 | 0.0714 | 0.5% |
| NHL | player_assists | 94460 | 0.3489 | 0.3433 | 0.3557 | 0.3455 | 0.1067 | 0.8% |
| NHL | player_saves | 7872 | 0.5932 | 0.5809 | 0.5963 | 0.5875 | 0.2001 | 3.7% |
| NFL | player_rush_yds | 7251 | 0.3617 | 0.3448 | 0.3566 | 0.3373 | 0.1062 | 2.6% |
| NFL | player_reception_yds | 17112 | 0.3364 | 0.3277 | 0.3517 | 0.3380 | 0.1051 | 1.7% |
| NFL | player_pass_yds | 2076 | 0.5727 | 0.5625 | 0.5661 | 0.5711 | 0.1948 | 2.6% |
| NFL | player_receptions | 17112 | 0.3578 | 0.3428 | 0.3664 | 0.3518 | 0.1115 | 1.4% |
| NFL | player_anytime_td | 6396 | 0.4453 | 0.4410 | 0.4479 | 0.4385 | 0.1377 | 1.4% |
| CFB | player_rush_yds | 33180 | 0.4213 | 0.4045 | 0.4172 | 0.3993 | 0.1258 | 1.2% |
| CFB | player_reception_yds | 42708 | 0.4414 | 0.4341 | 0.4399 | 0.4294 | 0.1374 | 2.2% |
| CFB | player_pass_yds | 9369 | 0.4993 | 0.4410 | 0.5015 | 0.4374 | 0.1390 | 3.5% |
| CFB | player_receptions | 42708 | 0.4554 | 0.4318 | 0.4532 | 0.4217 | 0.1345 | 2.1% |
| CFB | player_pass_tds | 9369 | 0.5333 | 0.4813 | 0.5439 | 0.4942 | 0.1620 | 3.1% |
| CFB | player_pass_completions | 9369 | 0.4722 | 0.4205 | 0.4689 | 0.4174 | 0.1296 | 3.4% |

LL and Brier are lower-is-better. Threshold rows multiply player-games by the fixed line count; they are not independent bets. Many football rows are backups or low-volume players. These favorable population scores cannot establish an edge on the actively quoted player subset. Date/game-cluster comparisons, early-season (<7 appearances), separate sides, raw-before-CDF scores and every bucket are in the per-sport results JSON.

**The stronger comparison: current v2 versus new model, identical 2025 players/outcomes/fixed lines.**

| Sport | Market | Matched threshold rows | Current v2 LL | New LL | Current Brier | New Brier | Current−new LL 95% game-cluster interval |
|---|---|---|---|---|---|---|---|
| NHL | player_shots_on_goal | 141690 | 0.4463 | 0.4506 | 0.1454 | 0.1468 | [-0.0050, -0.0034] |
| NHL | player_points | 94460 | 0.4281 | 0.4351 | 0.1386 | 0.1408 | [-0.0080, -0.0058] |
| NFL | player_receptions | 3437 | 0.4280 | 0.4305 | 0.1398 | 0.1410 | [-0.0093, 0.0037] |
| NFL | player_reception_yds | 3437 | 0.4029 | 0.4179 | 0.1301 | 0.1341 | [-0.0232, -0.0080] |
| NFL | player_pass_yds | 532 | 0.6609 | 0.6728 | 0.2342 | 0.2388 | [-0.0312, 0.0092] |
| NFL | player_rush_yds | 1447 | 0.4392 | 0.4528 | 0.1435 | 0.1479 | [-0.0261, -0.0014] |

The new model loses every available matched current-model comparison. The hierarchy is useful for filling coverage gaps and studying small samples, but is not a justified production replacement. Existing saved v2 holdout probabilities were read, not refitted. CFB saved research predictions use different pseudo-lines; no apples-to-apples CFB v2 superiority is claimed.

**All graded stores were inventoried, with provenance exclusions.**

Inventoried graded/non-null-result entries: `{"nfl:forecasts": 635, "nfl:lists": 185, "nfl:pick_log": 3827, "nhl:forecasts": 2010, "nhl:lists": 690, "nhl:pick_log": 17196}`. Retained 5344 unique model-probability contracts across picks, locked forecasts and lists. Exclusions: `{"duplicates_across_versions_sources": 3108, "missing_or_non_model_probability": 15072, "missing_time_or_not_pregame": 369, "push_void_ungraded": 650}`. Missing/non-model probabilities, copied market probabilities, known blends, post-start/missing timing, pushes and duplicate list versions do not become validation observations. Older records without provenance metadata are classified from their explicit model_prob field; provenance cannot be reconstructed beyond that. Dedupe includes venue; uncertainty must cluster by event because outcomes remain shared.

A separate prequential correction of actually issued raw model probabilities uses only grades timestamped before each UTC issue day. It includes burn-in rows with identity correction. These numbers describe issued probabilities, not an issuance of the new model:

| Sport | N | Issued LL | Prequential LL | Issued Brier | Prequential Brier | Issued ECE | Prequential ECE |
|---|---|---|---|---|---|---|---|
| NHL | 4168 | 0.6716 | 0.6648 | 0.2385 | 0.2362 | 6.5% | 4.0% |
| NFL | 1176 | 0.6271 | 0.6275 | 0.2210 | 0.2210 | 6.7% | 6.5% |
| CFB | 0 | — | — | — | — | — | — |

The frozen hierarchical policy can replay 4595 of these exact historical prop contracts by player/date/line. Exclusions: `{"no_exact_named_player_date_match": 347, "push_or_grade_disagreement": 6, "unsupported_market_or_side": 396}`. This replay was not issued live; it is an out-of-sample retrospective comparison. It conditions on a matching played boxscore and excludes grade/outcome disagreement.

| Sport | Market | Side | N | Issued LL | New LL | Issued mean p | New mean p | Hit rate |
|---|---|---|---|---|---|---|---|---|
| NFL | player_pass_yds | over | 45 | 0.5885 | 0.6124 | 60.5% | 61.1% | 66.7% |
| NFL | player_pass_yds | under | 35 | 0.6384 | 0.6758 | 58.8% | 49.8% | 60.0% |
| NFL | player_reception_yds | over | 165 | 0.6400 | 0.6660 | 57.2% | 59.0% | 67.9% |
| NFL | player_reception_yds | under | 156 | 0.7486 | 0.7267 | 62.2% | 61.5% | 50.6% |
| NFL | player_receptions | over | 115 | 0.7065 | 0.6202 | 51.2% | 58.9% | 67.8% |
| NFL | player_receptions | under | 112 | 0.7678 | 0.7337 | 68.5% | 58.6% | 56.2% |
| NFL | player_rush_yds | over | 73 | 0.6807 | 0.7732 | 59.7% | 57.5% | 56.2% |
| NFL | player_rush_yds | under | 60 | 0.7471 | 0.8201 | 62.8% | 64.0% | 51.7% |
| NHL | player_assists | under | 6 | 0.4808 | 0.5260 | 72.1% | 73.8% | 83.3% |
| NHL | player_goals | under | 50 | 0.4997 | 0.4998 | 78.0% | 80.1% | 82.0% |
| NHL | player_points | over | 450 | 0.6850 | 0.6764 | 52.4% | 55.0% | 60.4% |
| NHL | player_points | under | 868 | 0.6417 | 0.6167 | 73.8% | 68.2% | 63.8% |
| NHL | player_shots_on_goal | over | 946 | 0.6868 | 0.6810 | 51.4% | 57.2% | 58.7% |
| NHL | player_shots_on_goal | under | 1514 | 0.6875 | 0.6650 | 66.0% | 59.9% | 59.1% |

NFL Under overconfidence remains visible: receptions Unders were about 68.5% predicted versus 56.2% realized on the matched set; the new replay reduces the mean toward 58.6%, but rush-yard and pass-yard comparisons deteriorate. NHL SOG Unders similarly had about 66.0% issued mean probability versus 59.1% realized; the new estimate is about 59.9%. These are sample averages, not proven edges. Complete market × side × probability-bucket tables are in [CALIBRATION.md](research/codex_allsports_2026-11-02/CALIBRATION.md).

**Recorded prices and costs. These are hypothetical equal-unit paper returns, not fills.** Kalshi uses the recorded ask (or explicitly stored venue-implied ask when old venue_price is American), plus the general taker formula 0.07×C×P×(1−P), conservatively rounded up to a cent for one contract. Series multipliers, fill-level fee receipts and order-book depth are unavailable, so this is an assumption rather than an execution certificate. The July 7 schedule permits centicent rounding; smaller rounding alone cannot certify edge. No settlement fee is added. [Official Kalshi schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf).

DraftKings uses recorded American odds with vig already in break-even, with no invented extra commission. Forecast best-book prices retain an unknown-book label. Dabble is an entry product: a standard independent two-pick 3× entry has symmetric reference break-even 57.735%; shields, boosts, same-game adjustments and integer voids require the actual entry payout. A Dabble leg does not have a standalone realized ROI.

| Sport | Market | Side | N / games | Hit rate | Mean cost | Mean net $ / $1 contract | 95% game-cluster interval | p>cost N | p>cost net $ |
|---|---|---|---|---|---|---|---|---|---|
| NFL | player_pass_yds | over | 20 / 12 | 85.0% | 0.9005 | -0.0505 | [-0.2909, 0.1079] | 0 | — |
| NFL | player_reception_yds | over | 56 / 13 | 82.1% | 0.8598 | -0.0384 | [-0.1298, 0.0640] | 29 | -0.0831 |
| NFL | player_receptions | over | 26 / 11 | 76.9% | 0.9092 | -0.1400 | [-0.3451, 0.0067] | 1 | 0.1700 |
| NFL | player_receptions | under | 3 / 1 | 0.0% | 0.6900 | -0.6900 | — | 3 | -0.6900 |
| NFL | player_rush_yds | over | 24 / 11 | 79.2% | 0.8483 | -0.0567 | [-0.1878, 0.0795] | 10 | -0.0300 |
| NHL | player_goals | under | 28 / 9 | 85.7% | 0.8307 | 0.0264 | [-0.1111, 0.1691] | 10 | 0.1610 |
| NHL | player_points | over | 184 / 27 | 57.6% | 0.6008 | -0.0247 | [-0.0951, 0.0453] | 34 | 0.0374 |
| NHL | player_points | under | 19 / 2 | 94.7% | 0.9526 | -0.0053 | [-0.0520, 0.0467] | 6 | 0.0567 |

DraftKings exact-player/side/line quotes captured no more than 15 minutes before original issue: 412 matches; exclusions `{"no exact quote before issue": 2296, "quote stale or not pregame": 1015}`. Price pairing is specific to DraftKings rather than inferred from a best-book field.

| Sport | Market | Side | N / games | Mean quoted BE | Realized unit return | 95% interval | p>cost N | p>cost return |
|---|---|---|---|---|---|---|---|---|
| NFL | player_receptions | over | 2 / 2 | 53.7% | 0.8654 | [0.7874, 0.9434] | 1 | 0.9434 |
| NFL | player_receptions | under | 3 / 3 | 55.4% | 0.1795 | [-1.0000, 0.7752] | 2 | -0.1124 |
| NFL | player_rush_yds | over | 2 / 2 | 52.7% | -1.0000 | [-1.0000, -1.0000] | 2 | -1.0000 |
| NFL | player_rush_yds | under | 1 / 1 | 53.7% | 0.8621 | — | 1 | 0.8621 |
| NHL | player_points | over | 90 / 15 | 57.5% | 0.0748 | [-0.0391, 0.1943] | 12 | -0.1060 |
| NHL | player_points | under | 100 / 13 | 58.2% | -0.2783 | [-0.4542, -0.1152] | 34 | -0.4708 |
| NHL | player_shots_on_goal | over | 85 / 15 | 57.9% | -0.0508 | [-0.2191, 0.1388] | 11 | -0.0824 |
| NHL | player_shots_on_goal | under | 129 / 17 | 56.8% | 0.0092 | [-0.1555, 0.2002] | 65 | -0.0106 |

Dabble recorded-line replay (standard-entry reference only):

| Sport | Market | Side | N | New mean p | Hit rate | Hit − 57.735% reference |
|---|---|---|---|---|---|---|
| NFL | player_pass_yds | over | 22 | 49.1% | 54.5% | -3.2% |
| NFL | player_pass_yds | under | 18 | 48.3% | 55.6% | -2.2% |
| NFL | player_reception_yds | over | 93 | 43.9% | 58.1% | 0.3% |
| NFL | player_reception_yds | under | 74 | 60.6% | 45.9% | -11.8% |
| NFL | player_receptions | over | 68 | 50.5% | 64.7% | 7.0% |
| NFL | player_receptions | under | 73 | 56.2% | 58.9% | 1.2% |
| NFL | player_rush_yds | over | 38 | 43.3% | 44.7% | -13.0% |
| NFL | player_rush_yds | under | 34 | 58.7% | 50.0% | -7.7% |
| NHL | player_assists | under | 6 | 73.8% | 83.3% | 25.6% |
| NHL | player_goals | under | 22 | 78.9% | 77.3% | 19.5% |
| NHL | player_points | over | 184 | 54.1% | 60.3% | 2.6% |
| NHL | player_points | under | 101 | 59.5% | 57.4% | -0.3% |
| NHL | player_shots_on_goal | over | 707 | 56.5% | 57.3% | -0.5% |
| NHL | player_shots_on_goal | under | 898 | 60.0% | 59.6% | 1.8% |

Tiny positive samples are not certification. No venue/market/line/bucket combination satisfies a predeclared independent priced-edge certificate with adequate sample size. No synthetic probabilities or missing prices are substituted for recorded asks. NFL anytime TD and NHL saves have no matched own-model issued-price validation here. No model-source graded CFB contracts were available.

**Game lines.** New ridge score models use lagged hierarchical team scoring/allowance history; residual CDF calibration also ends in 2024. NFL/CFB archived spreads/totals are descriptive closing-line benchmarks with uncertified capture time. NHL uses fixed margin 0 / total 6 in the historical research test, not a posted-market edge test.

| Sport | Score target | Season | N (pushes excluded) | Raw LL | Calibrated LL | Brier |
|---|---|---|---|---|---|---|
| NHL | margin | 2025 | 1312 | 0.6899 | 0.6929 | 0.2499 |
| NHL | margin | 2026 | 231 | 0.6783 | 0.6753 | 0.2412 |
| NHL | total | 2025 | 1175 | 0.6937 | 0.7110 | 0.2588 |
| NHL | total | 2026 | 207 | 0.6954 | 0.7170 | 0.2618 |
| NFL | margin | 2025 | 284 | 0.7340 | 0.6985 | 0.2527 |
| NFL | margin | 2026 | 114 | 0.7286 | 0.7002 | 0.2535 |
| NFL | total | 2025 | 285 | 0.7059 | 0.6926 | 0.2497 |
| NFL | total | 2026 | 120 | 0.7651 | 0.7038 | 0.2553 |
| CFB | margin | 2025 | 955 | 0.7386 | 0.6919 | 0.2494 |
| CFB | margin | 2026 | 592 | 0.8175 | 0.6952 | 0.2510 |
| CFB | total | 2025 | 958 | 0.7105 | 0.6950 | 0.2509 |
| CFB | total | 2026 | 600 | 0.7359 | 0.7010 | 0.2539 |

These results do not beat a certified market benchmark. NFL/CFB losses around or above 0.693 are not a reason to claim spread/total edge. Uncertified historical line timing and missing forecast-weather archives prevent admission.

**Readiness and trust.**

| Sport / markets | What the evidence supports | Betting admission |
|---|---|---|
| NHL shots, points | Substantial conditional-on-playing calibration evidence; new model weaker than current v2; exact-line NHL replay improves old issued probabilities | Withhold new flags; retain current v2 |
| NHL goals, assists | New explicit distributions and historical calibration; very small exact-price/issued evidence | Research only |
| NHL saves | Starter-conditional history and projected TOI; only hundreds of live starter games; requires confirmed goalie | Research only |
| NFL rush/rec/pass yards, receptions | Hierarchical/snap projections exist; no aggregate exact-line improvement; new model weaker than current v2 | Research only |
| NFL anytime TD | Explicit scoring-event prior and calibration; returns/recoveries included; no independent quoted validation | Research only |
| CFB player props | Independent holdout improvement versus simple role baseline; snap, current active/QB and price-history gaps | Research only |
| NHL/NFL/CFB spreads/totals | Daily research score distributions; no certified advantage after costs | Research only |

The generator tests exact offered line and probability bucket separately in 2025 and 2026: ≥200 observations, ≥30 games, and a game-cluster calibration-error interval wholly inside ±5 percentage points. A separate certificate needs positive net-return lower confidence bound, adequate independent priced evidence, matching policy and timestamp certification. Fresh quotes, known injury status, affirmative participation, confirmed goalies for saves and the opposing goalie for skater scoring, and forecast context for football are additional gates. A nominally calibrated probability alone cannot create a flag.

NHL public roster refresh attempts returned HTTP 403; cached 2026 season rosters are used with explicit unconfirmed-participation status. No access restriction was bypassed. NFL weekly roster ACT status is not game-day confirmation. A captured NWS Baltimore forecast for Thursday night indicates light rain likely, about 59°F and wind 1–6 mph; it is context, not a validated probability multiplier. Recheck near kickoff. [NWS forecast](https://forecast.weather.gov/MapClick.php?lat=39.278&lon=-76.622). JAC@BAL Thursday November 5 is confirmed by the [NFL schedule](https://www.nfl.com/schedules/2026/by-team/jacksonville-jaguars).

**Dated research exports.** Recorded offers are Dabble rows where available; most Kalshi N+ rows are hypothetical contracts with ask=null because no recorded player contract was found. An absent offer never gets a synthetic price. Counts below are probability rows, not independent recommendations. Full JSONs remain locally available; gzip versions are included in the commit.

| Sport | PT slate date | Scheduled games | Player probability rows | Recorded offer rows | Game probabilities | Flagged |
|---|---|---|---|---|---|---|
| NHL | 2026-11-03 | 11 | 6898 | 1274 | 22 | 0 |
| NFL | 2026-11-05 | 1 | 322 | 56 | 2 | 0 |
| CFB | 2026-11-03 | 2 | 468 | 0 | 4 | 0 |
| CFB | 2026-11-04 | 3 | 804 | 0 | 6 | 0 |
| CFB | 2026-11-05 | 2 | 525 | 0 | 4 | 0 |
| CFB | 2026-11-06 | 5 | 1323 | 0 | 10 | 0 |
| CFB | 2026-11-07 | 25 | 6474 | 0 | 50 | 0 |

Run from the repository root:

```bash
python3 scripts/sport_candidates.py --sport nhl --date 2026-11-03
python3 scripts/sport_candidates.py --sport nfl --date 2026-11-05
python3 scripts/sport_candidates.py --sport cfb --date 2026-11-07
```

The generator reads databases in mode=ro, writes only under research/, and has no order-placement or service-control path. Optional `--input offers.json` accepts an array with name, market, venue, side, line (Dabble) or threshold (Kalshi N+), start_utc, captured_at, ask and an exact pid/team/opp/pos for unmatched rookies. A missing proof still abstains. The existing app was not wired to a weaker policy.

**Validation and reproducibility.** The focused model/settlement tests and existing NHL split-TOI, NFL v4 and CFB regressions pass: 50 tests. Cases cover same-date contamination, carryover priors, snap projection, rookies, negative yards, monotone CDFs, integer pushes, N+ semantics, fees, name collisions and missing proof. See `tests/test_sport_priors.py` and the research results JSONs. Public source bodies have SHA256 receipts; `audit_manifest.json` records this run’s inputs/artifacts and shared-workspace protection audit.

Reproduce the analysis using `python3 research/codex_allsports_2026-11-02/run.py`. It uses already-captured public sources by default. Heavy feature/OOS intermediates are generated locally and intentionally not committed. Calibration artifacts, validation rows, exact-line graded replay, metric tables and compressed dated exports are committed. `run.py --refresh-public` performs only the explicit public GET capture steps, retaining cached successes and failures.

This run writes its new package, test, candidate entry point, report and research folder only. It does not push, place bets, restart :8787/recorder, alter NBA model code, or write real-bet or list files. The workspace is shared and operational sources continue to change. The protection audit records concurrent list-file differences without restoring or overwriting them; it is not a claim that the entire running workspace stayed byte-identical.

To reach betting readiness, the remaining evidence is forward calibration at actual offered lines, fresh lineup/goalie/roster and weather evidence, entry-specific Dabble payouts, and adequate timestamp-certified profitable price samples. Additional model complexity cannot replace that missing evidence.

**Per-player sample audit for the generated slates.** [SAMPLE_SIZES.csv](research/codex_allsports_2026-11-02/SAMPLE_SIZES.csv) exports each player/market identity, current-season count, last-season count, full retained history count, cold-start status and projected TOI/snaps or college exposure proxy. These are unique player-markets, so players with multiple markets appear more than once.

| Sport | Player-markets | Current season ≤6 games | Last-season history available | No individual history |
|---|---|---|---|---|
| NHL | 2200 | 543 | 2054 | 9 |
| NFL | 112 | 58 | 79 | 6 |
| CFB | 3198 | 2355 | 1990 | 0 |
