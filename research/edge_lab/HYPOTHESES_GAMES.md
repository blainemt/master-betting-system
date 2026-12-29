# Game lines round 1: frozen preregistration

Status: PHASE 1, awaiting orchestrator commit. No outcome-versus-line calculation may run until this file AND game_tests.json are committed. The orchestrator records the commit ID; this worker cannot write .git. No testing runner is supplied or executed. Data ingestion may store scores; it must not calculate covers, hits, profit, ROI, model metrics, or any result versus a line before that commit.

## Scope, prior exposure, and timing

173 fixed tests, G001–G173, exhaustively listed below and in game_tests.json/CSV. No extra thresholds, arena-specific tests, seasons, feature variants, or discretionary subgroups may be added to this round. Missing/ineligible tests remain in the family with p=1; never silently shrink the denominator. NBA/NHL seasons use starting year; NFL uses nflverse season. Regular season only, using independently verified game type; unknown type is excluded. Use all available verified earlier seasons, with at least three earlier seasons before the first test season. Latest source season is partial where the coverage report says so. NFL/NBA/NHL in-season games after the acquisition cutoff are excluded.

Read research/bench_side/PROTOCOL.md and RESULTS.md as required background. Those earlier scoring analyses and their 2022–23/2023–24 results are already exposed; they are not fresh evidence for this round. No old p-values enter this family. Bench-profile variants are exploratory extensions with explicit prior exposure; bench proxy rows are never eligible survivors. Physical left/right is not a verified bench label. Exposed seasons must be disclosed in future reports, and a survivor must independently satisfy the 2025+ condition. No current outcome-based statistics were computed in Phase 1.

All fits, ranks, roster/goalie primary classifications, imputations, standardization, encodings, calibration and hyperparameter choices use seasons STRICTLY before test season, expanding walk-forward. No within-test-season outcome updates, no random train/test split. Same-season schedule facts (rest, scheduled game count, travel, start time, rematch) may be used only if known before the decision. Injury, starting goalie, referee and weather features need historical pregame timestamps. Retrospective actual starters/final weather can be analyzed only as labeled report-only diagnostics, never survivors. A field found retrospectively does not establish pregame availability.

Primary inference pools all eligible walk-forward test seasons. Report season-by-season and the entirely separate start-season >=2025 subset (NBA/NHL 2025–26 onward, NFL 2025 onward), with N and data cutoff. Also show calendar-date >=2025 descriptively to remove ambiguity, without extra hypothesis tests. Do not tune on either subset. If no 2025+ bets, survival condition fails; no substitution of 2024–25 season. Report partial 2026 seasons separately.

## Quotes, prices, bets and settlement

Primary metric: flat one-unit-risk net ROI at the source's actual closing price, profit / all units staked, including pushed stakes in denominator. American price a returns a/100 net on a win if positive, otherwise 100/abs(a); loss -1, push 0. Use actual source settlement: full-game markets include OT/shootout only where the source's convention is documented; ambiguous convention is excluded from primary. NFL tie moneylines void only if documented, otherwise exclude ties. Half markets must document OT inclusion for 2H; do not infer from regulation scoring. Never substitute final score for missing half score.

Only explicit source close labels or independently validated last pre-start quote qualify as close. nflfastR NEWS explicitly defines the Lee Sharpe/nflverse spread_line and total_line as closing (source cited there as Pro-Football-Reference); completed-game spread/total rows therefore have is_close=1, documented_close. Quote timestamps and book identity are not supplied; disclose this limitation. Scheduled/unplayed rows are not close. nflverse moneyline closing timing remains unspecified, has is_close=0, and is excluded from primary until documented. Mirrors explicitly labeled close can be used with their provenance caveat, provided sign, event identity, regular-season type and settlement are validated independently of betting outcomes. Lines with is_open=1 are for movement features, not assumed to be close. A late/future event's API close object is not accepted as close before game completion. Do not promote current odds, postgame refreshes, 2H snapshots, stale lines, or synthetic team totals into full-game closes.

No odds shopping. For each game/market take the median observed closing line among eligible nonduplicate books; if the median is not offered, choose the closest actually posted line, tie by smaller absolute line then source/book lexical order. At that line choose the median actual offered side price (lower median if even), retaining the real quote pair and source. A sole source is its own consensus. Mirror/rehost copies of the same feed are one source; prefer original nflverse over mirror ONLY when closing status is independently validated, otherwise verified explicit-close mirror, then cache. Price selection never uses outcomes. Need both sides at the same quote for market no-vig probabilities. Record prices independently per side; partial-price rows can support a side only if its own actual price exists, but cannot supply no-vig anchors without both. No-vig = implied side probability / sum of two implied probabilities.

Missing spread/total/half prices are labeled **price_assumed -110** only in report-only analyses. Do not overwrite NULL prices or call assumed prices actual. These tests get p=1 for this round and cannot survive. Mixed actual/assumed rows are never pooled into a primary actual-price test. NHL single totals juice of unknown side stays quarantined. Full-game-total/2 half proxies stay proxy/non-survivable even if a price is printed nearby.

One wager maximum per game WITHIN each test. When two sides qualify choose largest probability edge for models, otherwise home; for equally eligible totals choose the registered direction. Do not combine all 173 strategies into an unregistered portfolio. Across tests shared games remain clustered for resampling. N is number of distinct games/bets, not quotes. Missing predictors/lines/results are exclusions with counts and reasons reported before results; no outcome-driven cleaning. Duplicate identity ambiguities and team-name/date mismatches are quarantined. Mirrored half fields currently show parsing failures; no historical half-line claim until independently decoded from raw originals without reference to results.

## Inference and survivor rule

Cluster = game, one retained wager per game per test. Use 9,999 bootstrap draws; seed **20261021**, numpy Generator(PCG64). Sort eligible games by event_key and tests by ID; use SeedSequence(20261021).spawn(173) streams, one per registered ID so exclusions do not shift streams. Resample game clusters with replacement, preserving all rows belonging to each selected game, recompute profit/units-staked. Primary one-sided H0 ROI<=0 versus ROI>0 uses a null-centered bootstrap: center game net returns by their observed mean; p=(1 + count(null bootstrap mean >= observed ROI))/10000. Record percentile 95% CI from uncentered draws. No normal approximation replaces bootstrap. Outcomes and uncertainty only after commit.

Exactly ONE Benjamini–Hochberg pass at q=0.10 on the 173 one-sided actual-closing-price ROI tests; unavailable, proxy, assumed-price, in-sample-only and fewer than 30 bets get p=1. Sort tied p-values by ID; adjusted q is monotone reverse cumulative minimum of 173*p/rank, capped at 1. No per-sport/per-season/per-model/2025-only FDR pass. Predictive log loss/Brier differences and all contextual splits are descriptive; no extra significance tests. A **survivor** requires q<=0.10 AND separately reported 2025+ actual-price ROI>0 AND total OOS N>=300 AND genuine actual closing prices and pregame features, no proxies. Also report 2025+ N explicitly; missing 2025+ fails. Survival is statistical screening, not a causal claim or an authorization to wager. No results-dependent changes to this protocol.

## Frozen feature definitions

Rest is elapsed calendar dates since each team's immediately preceding scheduled regular-season game, checked against a complete schedule; b2b =1 day. NFL short week <=5, ordinary >=6; bye >=12. Do not turn incomplete-cache gaps into byes. Timezone travel uses previous venue to current venue, IANA timezone offsets on game date (DST-aware), east positive; exclude neutral/missing venue cases for travel tests. No distance imputation. Start time is actual scheduled venue-local time known before start. Altitude set is DEN/UTA; no expanding city search. Divisional rematch means second scheduled same-division meeting, no use of first meeting's result.

Backup = starter not equal to team's most-started goalie in the preceding full season (ties smaller player ID), minimum 20 prior starts and starter on current roster before game. Both actual starts and timestamped pregame confirmation required for primary. NHL total 5.5/6.5 rules are threshold hypotheses motivated by empty-net scoring; no use of realized empty-net goals as a pregame predictor.

Referee crew score residual is prior-season game total minus source closing total; shrink mean residual toward 0 with 20-game weight (n/(n+20)), require >=10 prior games. Use chief/head referee only to avoid overlapping multiple-crew tests. Quartiles across prior-season eligible chiefs; deterministic ID tie breaks. Need prior actual crew assignment and verified prior market line; currently NBA historical crews unavailable. Prior residual calculations start only after commit.

Pace: NBA possessions/48 estimated as FGA+0.44*FTA-ORB+TOV, average both teams; NFL offensive snaps/60 regulation minutes; NHL shots on goal/60 regulation minutes. Overtime excluded where possible, otherwise no pace feature. Prior-season means standardized within sport-season across teams; mismatch absolute z difference >=0.75 or >=1.5. NHL shots are explicitly a pace proxy, not possessions. Prior pace requires >=20 NBA/NHL games or >=8 NFL games; new franchises absent => missing, not league-average fill for rule tests.

Early-season ratings use prior-season regular-season per-game margin and combined game total, shrunk to league mean with 20 NBA/NHL or 8 NFL games. Predicted home margin = home prior margin - away prior margin + fixed HFA (NBA 2, NFL 2, NHL 0.15); predicted total = average of teams' prior mean game totals. Gap thresholds: spread NBA 3, NFL 2, NHL 0.5; total NBA 5, NFL 4, NHL 0.5. For side use team whose predicted margin advantage exceeds market implied margin; total follow sign of prediction minus line. Both teams must satisfy first-N count. All ratings computed solely from earlier seasons.

Line-move magnitude moderate/large thresholds: NBA spread 1/2 points, total 2/4; NFL spread 1/2, total 2/4; NHL puck line 0.5/1, total 0.5/1. Moderate means >=first threshold AND <second; large >=second. For home handicap s, follow if s_close<s_open by backing home, otherwise away; fade opposite. For total follow upward=over/downward=under, fade opposite. Need matching source/book open and close at same full-game market with valid chronology; no comparing unrelated consensus sources. 3/7 key tests use exactly the registered handicap magnitude; 41/44/47 use exact total. Teaser-adjacent is motivation only; no unobserved teaser prices or assumed teaser payouts.

Bench: fit arena x first-half orientation total allocation with 20-game shrinkage on earlier seasons, preserving full-game expected total, from the earlier bench study's exploratory definition. Require at least 10 games per orientation per arena in earlier seasons. Trigger only if predicted half expectation is <=half line-2 points for 1H under, >=half line+2 for 2H over. 1H requires independently recorded pregame orientation; 2H requires observed halftime orientation and contemporaneous half line. Current archive half fields are quarantined; proxy line = full-game total/2 (regulation/OT mismatch disclosed), fixed -110 assumed, report only. Bench labels/arena coordinate stability remain unverified; proxy results cannot establish the bench mechanism or betting profitability. No arena-specific tests beyond the four pooled IDs.

## Frozen market-anchored model experiment

Outcome: home full-game moneyline win, ties excluded; use matching actual two-sided closing quote and documented settlement. Features identical for all three models: no-vig home-market logit; absolute/signed home handicap and total if available; home/away schedule rest and b2b; days since previous cached game only after schedule completeness validated; signed travel timezone; pregame wind/temp/roof; division flag; month; early-season schedule count; prior-season margin/pace/total ratings; prior-season referee residual; prior primary-goalie/confirmed backup flags. No scores, winners, current-season team form, realized OT, closing-result residuals, or postgame goalie/weather information. Prior-season feature construction is re-fit per fold. Encode sport separately by fitting separate models. Numeric missing values: earlier-season median plus missingness flag; categorical missing UNKNOWN; one-hot using earlier-season categories only. Standardize numeric predictors from earlier-season training moments. Sport-inapplicable features held at missing. Unavailable pregame provenance is missing for EVERY model, never backfilled postgame. Minimal market-only p_market baseline has no fitted parameters.

Market anchored XGBoost: p=sigmoid(logit(p_market)+f(X)); binary logistic loss with base_margin=market logit at train/validation/test, no duplicate intercept from base_score. max_depth=2, eta=0.03, n_estimators cap 500, min_child_weight=20, subsample=1, colsample_bytree=1, reg_lambda=10, reg_alpha=0, gamma=0, objective=binary:logistic, eval_metric=logloss, tree_method=hist, n_jobs=1, seed=20261021. Latest strictly-earlier season is inner validation, all older seasons train; early stopping patience=30. At least two fit seasons plus one validation season, >=300 training and >=100 validation games, otherwise untestable. Select best_iteration+1 exclusively by inner validation, then refit all earlier seasons with that fixed tree count. No grid search or changing features.

Offset logistic baseline: identical features, market logit fixed coefficient 1 offset, optimize binary log loss plus L2 penalty 0.5*sum(beta^2) with unpenalized intercept, deterministic LBFGS max_iter=2000 tol=1e-8. Residual ridge baseline: identical features regress (y-p_market) with ridge alpha=10, intercept unpenalized, p=clip(p_market+prediction,0.001,0.999). No tuning. Both fit all strictly-earlier seasons. Market baseline = p_market directly. Each model freezes for entire test season.

Report out-of-season mean log loss (probabilities clipped [1e-6,1-1e-6]) and Brier versus market-only, plus per-season and 2025+ descriptive differences. ROI rules use fixed |p_model-p_market| thresholds 0.03 and 0.05, bet side with positive edge; if no edge skip. Three models x two thresholds x three sports =18 registered ROI tests INCLUDED in the single BH family. No ROI test for a market-only model without a betting rule. No threshold chosen by observed profitability. Same events/features for predictive comparison; show coverage lost to absent actual prices. Model/implementation/library versions must be recorded when executed after commit.

## Registry

Eligibility in the table is additional to all general gates above. No table row grants permission to bypass missing-price, pregame availability or close verification requirements.

| ID | Family | Sport | Fixed trigger | Market | Wager | Extra eligibility |
|---|---|---|---|---|---|---|
| G001 | rest/travel | NBA | home b2b and away >=2 days rest | spread | better-rested team; eastward-travel rule pick home | actual closing prices + pregame features |
| G002 | rest/travel | NBA | home b2b and away >=2 days rest | total | under | actual closing prices + pregame features |
| G003 | rest/travel | NBA | home b2b and away >=2 days rest | total | over | actual closing prices + pregame features |
| G004 | rest/travel | NBA | away b2b and home >=2 days rest | spread | better-rested team; eastward-travel rule pick home | actual closing prices + pregame features |
| G005 | rest/travel | NBA | away b2b and home >=2 days rest | total | under | actual closing prices + pregame features |
| G006 | rest/travel | NBA | away b2b and home >=2 days rest | total | over | actual closing prices + pregame features |
| G007 | rest/travel | NBA | away crosses >=2 timezones eastward after <=2 days | spread | better-rested team; eastward-travel rule pick home | actual closing prices + pregame features |
| G008 | rest/travel | NBA | away crosses >=2 timezones eastward after <=2 days | total | under | actual closing prices + pregame features |
| G009 | rest/travel | NBA | away crosses >=2 timezones eastward after <=2 days | total | over | actual closing prices + pregame features |
| G010 | rest/travel | NHL | home b2b and away >=2 days rest | spread | better-rested team; eastward-travel rule pick home | actual closing prices + pregame features |
| G011 | rest/travel | NHL | home b2b and away >=2 days rest | total | under | actual closing prices + pregame features |
| G012 | rest/travel | NHL | home b2b and away >=2 days rest | total | over | actual closing prices + pregame features |
| G013 | rest/travel | NHL | away b2b and home >=2 days rest | spread | better-rested team; eastward-travel rule pick home | actual closing prices + pregame features |
| G014 | rest/travel | NHL | away b2b and home >=2 days rest | total | under | actual closing prices + pregame features |
| G015 | rest/travel | NHL | away b2b and home >=2 days rest | total | over | actual closing prices + pregame features |
| G016 | rest/travel | NHL | away crosses >=2 timezones eastward after <=2 days | spread | better-rested team; eastward-travel rule pick home | actual closing prices + pregame features |
| G017 | rest/travel | NHL | away crosses >=2 timezones eastward after <=2 days | total | under | actual closing prices + pregame features |
| G018 | rest/travel | NHL | away crosses >=2 timezones eastward after <=2 days | total | over | actual closing prices + pregame features |
| G019 | rest/travel | NFL | home <=5 days rest and away >=6 | spread | better-rested team; eastward-travel rule pick home | actual closing prices + pregame features |
| G020 | rest/travel | NFL | home <=5 days rest and away >=6 | total | under | actual closing prices + pregame features |
| G021 | rest/travel | NFL | home <=5 days rest and away >=6 | total | over | actual closing prices + pregame features |
| G022 | rest/travel | NFL | away <=5 days rest and home >=6 | spread | better-rested team; eastward-travel rule pick home | actual closing prices + pregame features |
| G023 | rest/travel | NFL | away <=5 days rest and home >=6 | total | under | actual closing prices + pregame features |
| G024 | rest/travel | NFL | away <=5 days rest and home >=6 | total | over | actual closing prices + pregame features |
| G025 | rest/travel | NFL | one team >=12 days rest and opponent <=8 | spread | better-rested team; eastward-travel rule pick home | actual closing prices + pregame features |
| G026 | rest/travel | NFL | one team >=12 days rest and opponent <=8 | total | under | actual closing prices + pregame features |
| G027 | rest/travel | NFL | one team >=12 days rest and opponent <=8 | total | over | actual closing prices + pregame features |
| G028 | backup goalies | NHL | home backup; away primary | spread | fade backup team | pregame verified starters + prior-season primary + actual close |
| G029 | backup goalies | NHL | home backup; away primary | total | over | pregame verified starters + prior-season primary + actual close |
| G030 | backup goalies | NHL | away backup; home primary | spread | fade backup team | pregame verified starters + prior-season primary + actual close |
| G031 | backup goalies | NHL | away backup; home primary | total | over | pregame verified starters + prior-season primary + actual close |
| G032 | backup goalies | NHL | both backups | total | over | pregame verified starters + prior-season primary + actual close |
| G033 | backup goalies | NHL | both backups | total | under | pregame verified starters + prior-season primary + actual close |
| G034 | referee | NFL | crew chief prior-season shrunk scoring residual top quartile | total | over | historical pregame crew assignment; earlier-season fit; actual prices |
| G035 | referee | NFL | crew chief prior-season shrunk scoring residual top quartile | total | under | historical pregame crew assignment; earlier-season fit; actual prices |
| G036 | referee | NFL | crew chief prior-season shrunk scoring residual bottom quartile | total | over | historical pregame crew assignment; earlier-season fit; actual prices |
| G037 | referee | NFL | crew chief prior-season shrunk scoring residual bottom quartile | total | under | historical pregame crew assignment; earlier-season fit; actual prices |
| G038 | referee | NBA | crew chief prior-season shrunk scoring residual top quartile | total | over | historical pregame crew assignment; earlier-season fit; actual prices |
| G039 | referee | NBA | crew chief prior-season shrunk scoring residual top quartile | total | under | historical pregame crew assignment; earlier-season fit; actual prices |
| G040 | referee | NBA | crew chief prior-season shrunk scoring residual bottom quartile | total | over | historical pregame crew assignment; earlier-season fit; actual prices |
| G041 | referee | NBA | crew chief prior-season shrunk scoring residual bottom quartile | total | under | historical pregame crew assignment; earlier-season fit; actual prices |
| G042 | pace mismatch | NBA | absolute prior-season standardized team pace difference >= 0.75 | total | over | actual closing prices + pregame features |
| G043 | pace mismatch | NBA | absolute prior-season standardized team pace difference >= 0.75 | total | under | actual closing prices + pregame features |
| G044 | pace mismatch | NBA | absolute prior-season standardized team pace difference >= 1.5 | total | over | actual closing prices + pregame features |
| G045 | pace mismatch | NBA | absolute prior-season standardized team pace difference >= 1.5 | total | under | actual closing prices + pregame features |
| G046 | pace mismatch | NFL | absolute prior-season standardized team pace difference >= 0.75 | total | over | actual closing prices + pregame features |
| G047 | pace mismatch | NFL | absolute prior-season standardized team pace difference >= 0.75 | total | under | actual closing prices + pregame features |
| G048 | pace mismatch | NFL | absolute prior-season standardized team pace difference >= 1.5 | total | over | actual closing prices + pregame features |
| G049 | pace mismatch | NFL | absolute prior-season standardized team pace difference >= 1.5 | total | under | actual closing prices + pregame features |
| G050 | pace mismatch | NHL | absolute prior-season standardized team pace difference >= 0.75 | total | over | actual closing prices + pregame features |
| G051 | pace mismatch | NHL | absolute prior-season standardized team pace difference >= 0.75 | total | under | actual closing prices + pregame features |
| G052 | pace mismatch | NHL | absolute prior-season standardized team pace difference >= 1.5 | total | over | actual closing prices + pregame features |
| G053 | pace mismatch | NHL | absolute prior-season standardized team pace difference >= 1.5 | total | under | actual closing prices + pregame features |
| G054 | early staleness | NBA | both teams within first 5 regular-season games; prior-rating spread gap >= sport threshold | spread | team favored more by frozen prior ratings | actual closing prices + pregame features |
| G055 | early staleness | NBA | both teams within first 5 regular-season games; prior-rating total gap >= sport threshold | total | over if prior-rating total higher, under otherwise | actual closing prices + pregame features |
| G056 | early staleness | NBA | both teams within first 10 regular-season games; prior-rating spread gap >= sport threshold | spread | team favored more by frozen prior ratings | actual closing prices + pregame features |
| G057 | early staleness | NBA | both teams within first 10 regular-season games; prior-rating total gap >= sport threshold | total | over if prior-rating total higher, under otherwise | actual closing prices + pregame features |
| G058 | early staleness | NFL | both teams within first 2 regular-season games; prior-rating spread gap >= sport threshold | spread | team favored more by frozen prior ratings | actual closing prices + pregame features |
| G059 | early staleness | NFL | both teams within first 2 regular-season games; prior-rating total gap >= sport threshold | total | over if prior-rating total higher, under otherwise | actual closing prices + pregame features |
| G060 | early staleness | NFL | both teams within first 4 regular-season games; prior-rating spread gap >= sport threshold | spread | team favored more by frozen prior ratings | actual closing prices + pregame features |
| G061 | early staleness | NFL | both teams within first 4 regular-season games; prior-rating total gap >= sport threshold | total | over if prior-rating total higher, under otherwise | actual closing prices + pregame features |
| G062 | early staleness | NHL | both teams within first 5 regular-season games; prior-rating spread gap >= sport threshold | spread | team favored more by frozen prior ratings | actual closing prices + pregame features |
| G063 | early staleness | NHL | both teams within first 5 regular-season games; prior-rating total gap >= sport threshold | total | over if prior-rating total higher, under otherwise | actual closing prices + pregame features |
| G064 | early staleness | NHL | both teams within first 10 regular-season games; prior-rating spread gap >= sport threshold | spread | team favored more by frozen prior ratings | actual closing prices + pregame features |
| G065 | early staleness | NHL | both teams within first 10 regular-season games; prior-rating total gap >= sport threshold | total | over if prior-rating total higher, under otherwise | actual closing prices + pregame features |
| G066 | NFL spread key | NFL | absolute home spread = 2.5 (key 3, offset -0.5) | spread | favorite | actual closing prices + pregame features |
| G067 | NFL spread key | NFL | absolute home spread = 2.5 (key 3, offset -0.5) | spread | underdog | actual closing prices + pregame features |
| G068 | NFL spread key | NFL | absolute home spread = 3 (key 3, offset +0) | spread | favorite | actual closing prices + pregame features |
| G069 | NFL spread key | NFL | absolute home spread = 3 (key 3, offset +0) | spread | underdog | actual closing prices + pregame features |
| G070 | NFL spread key | NFL | absolute home spread = 3.5 (key 3, offset +0.5) | spread | favorite | actual closing prices + pregame features |
| G071 | NFL spread key | NFL | absolute home spread = 3.5 (key 3, offset +0.5) | spread | underdog | actual closing prices + pregame features |
| G072 | NFL spread key | NFL | absolute home spread = 6.5 (key 7, offset -0.5) | spread | favorite | actual closing prices + pregame features |
| G073 | NFL spread key | NFL | absolute home spread = 6.5 (key 7, offset -0.5) | spread | underdog | actual closing prices + pregame features |
| G074 | NFL spread key | NFL | absolute home spread = 7 (key 7, offset +0) | spread | favorite | actual closing prices + pregame features |
| G075 | NFL spread key | NFL | absolute home spread = 7 (key 7, offset +0) | spread | underdog | actual closing prices + pregame features |
| G076 | NFL spread key | NFL | absolute home spread = 7.5 (key 7, offset +0.5) | spread | favorite | actual closing prices + pregame features |
| G077 | NFL spread key | NFL | absolute home spread = 7.5 (key 7, offset +0.5) | spread | underdog | actual closing prices + pregame features |
| G078 | NFL total key | NFL | total exactly 41 | total | over | actual closing prices + pregame features |
| G079 | NFL total key | NFL | total exactly 41 | total | under | actual closing prices + pregame features |
| G080 | NFL total key | NFL | total exactly 44 | total | over | actual closing prices + pregame features |
| G081 | NFL total key | NFL | total exactly 44 | total | under | actual closing prices + pregame features |
| G082 | NFL total key | NFL | total exactly 47 | total | over | actual closing prices + pregame features |
| G083 | NFL total key | NFL | total exactly 47 | total | under | actual closing prices + pregame features |
| G084 | weather | NFL | outdoors and wind >=15 mph | total | under | pregame weather observations/forecasts; actual close; final reported weather is retrospective diagnostic only |
| G085 | weather | NFL | outdoors and wind >=20 mph | total | under | pregame weather observations/forecasts; actual close; final reported weather is retrospective diagnostic only |
| G086 | weather | NFL | outdoors and temperature <=32 F | total | under | pregame weather observations/forecasts; actual close; final reported weather is retrospective diagnostic only |
| G087 | weather | NFL | outdoors and temperature <=20 F | total | under | pregame weather observations/forecasts; actual close; final reported weather is retrospective diagnostic only |
| G088 | weather | NFL | visiting dome-home team outdoors <=32 F | total | under | pregame weather observations/forecasts; actual close; final reported weather is retrospective diagnostic only |
| G089 | weather | NFL | outdoors and wind >=15 mph | total | over | pregame weather observations/forecasts; actual close; final reported weather is retrospective diagnostic only |
| G090 | line moves | NBA | moderate open-to-close spread move at same source | spread | follow move at closing quote | actual closing prices + pregame features |
| G091 | line moves | NBA | moderate open-to-close spread move at same source | spread | fade move at closing quote | actual closing prices + pregame features |
| G092 | line moves | NBA | large open-to-close spread move at same source | spread | follow move at closing quote | actual closing prices + pregame features |
| G093 | line moves | NBA | large open-to-close spread move at same source | spread | fade move at closing quote | actual closing prices + pregame features |
| G094 | line moves | NBA | moderate open-to-close total move at same source | total | follow move at closing quote | actual closing prices + pregame features |
| G095 | line moves | NBA | moderate open-to-close total move at same source | total | fade move at closing quote | actual closing prices + pregame features |
| G096 | line moves | NBA | large open-to-close total move at same source | total | follow move at closing quote | actual closing prices + pregame features |
| G097 | line moves | NBA | large open-to-close total move at same source | total | fade move at closing quote | actual closing prices + pregame features |
| G098 | line moves | NFL | moderate open-to-close spread move at same source | spread | follow move at closing quote | actual closing prices + pregame features |
| G099 | line moves | NFL | moderate open-to-close spread move at same source | spread | fade move at closing quote | actual closing prices + pregame features |
| G100 | line moves | NFL | large open-to-close spread move at same source | spread | follow move at closing quote | actual closing prices + pregame features |
| G101 | line moves | NFL | large open-to-close spread move at same source | spread | fade move at closing quote | actual closing prices + pregame features |
| G102 | line moves | NFL | moderate open-to-close total move at same source | total | follow move at closing quote | actual closing prices + pregame features |
| G103 | line moves | NFL | moderate open-to-close total move at same source | total | fade move at closing quote | actual closing prices + pregame features |
| G104 | line moves | NFL | large open-to-close total move at same source | total | follow move at closing quote | actual closing prices + pregame features |
| G105 | line moves | NFL | large open-to-close total move at same source | total | fade move at closing quote | actual closing prices + pregame features |
| G106 | line moves | NHL | moderate open-to-close spread move at same source | spread | follow move at closing quote | actual closing prices + pregame features |
| G107 | line moves | NHL | moderate open-to-close spread move at same source | spread | fade move at closing quote | actual closing prices + pregame features |
| G108 | line moves | NHL | large open-to-close spread move at same source | spread | follow move at closing quote | actual closing prices + pregame features |
| G109 | line moves | NHL | large open-to-close spread move at same source | spread | fade move at closing quote | actual closing prices + pregame features |
| G110 | line moves | NHL | moderate open-to-close total move at same source | total | follow move at closing quote | actual closing prices + pregame features |
| G111 | line moves | NHL | moderate open-to-close total move at same source | total | fade move at closing quote | actual closing prices + pregame features |
| G112 | line moves | NHL | large open-to-close total move at same source | total | follow move at closing quote | actual closing prices + pregame features |
| G113 | line moves | NHL | large open-to-close total move at same source | total | fade move at closing quote | actual closing prices + pregame features |
| G114 | favorite-longshot | NBA | home decimal moneyline in [1.01,1.50) | moneyline | home | actual closing prices + pregame features |
| G115 | favorite-longshot | NBA | away decimal moneyline in [1.01,1.50) | moneyline | away | actual closing prices + pregame features |
| G116 | favorite-longshot | NBA | home decimal moneyline in [1.50,2.00) | moneyline | home | actual closing prices + pregame features |
| G117 | favorite-longshot | NBA | away decimal moneyline in [1.50,2.00) | moneyline | away | actual closing prices + pregame features |
| G118 | favorite-longshot | NBA | home decimal moneyline in [2.00,3.00) | moneyline | home | actual closing prices + pregame features |
| G119 | favorite-longshot | NBA | away decimal moneyline in [2.00,3.00) | moneyline | away | actual closing prices + pregame features |
| G120 | favorite-longshot | NBA | home decimal moneyline in [3.00,10.00] | moneyline | home | actual closing prices + pregame features |
| G121 | favorite-longshot | NBA | away decimal moneyline in [3.00,10.00] | moneyline | away | actual closing prices + pregame features |
| G122 | favorite-longshot | NFL | home decimal moneyline in [1.01,1.50) | moneyline | home | actual closing prices + pregame features |
| G123 | favorite-longshot | NFL | away decimal moneyline in [1.01,1.50) | moneyline | away | actual closing prices + pregame features |
| G124 | favorite-longshot | NFL | home decimal moneyline in [1.50,2.00) | moneyline | home | actual closing prices + pregame features |
| G125 | favorite-longshot | NFL | away decimal moneyline in [1.50,2.00) | moneyline | away | actual closing prices + pregame features |
| G126 | favorite-longshot | NFL | home decimal moneyline in [2.00,3.00) | moneyline | home | actual closing prices + pregame features |
| G127 | favorite-longshot | NFL | away decimal moneyline in [2.00,3.00) | moneyline | away | actual closing prices + pregame features |
| G128 | favorite-longshot | NFL | home decimal moneyline in [3.00,10.00] | moneyline | home | actual closing prices + pregame features |
| G129 | favorite-longshot | NFL | away decimal moneyline in [3.00,10.00] | moneyline | away | actual closing prices + pregame features |
| G130 | favorite-longshot | NHL | home decimal moneyline in [1.01,1.50) | moneyline | home | actual closing prices + pregame features |
| G131 | favorite-longshot | NHL | away decimal moneyline in [1.01,1.50) | moneyline | away | actual closing prices + pregame features |
| G132 | favorite-longshot | NHL | home decimal moneyline in [1.50,2.00) | moneyline | home | actual closing prices + pregame features |
| G133 | favorite-longshot | NHL | away decimal moneyline in [1.50,2.00) | moneyline | away | actual closing prices + pregame features |
| G134 | favorite-longshot | NHL | home decimal moneyline in [2.00,3.00) | moneyline | home | actual closing prices + pregame features |
| G135 | favorite-longshot | NHL | away decimal moneyline in [2.00,3.00) | moneyline | away | actual closing prices + pregame features |
| G136 | favorite-longshot | NHL | home decimal moneyline in [3.00,10.00] | moneyline | home | actual closing prices + pregame features |
| G137 | favorite-longshot | NHL | away decimal moneyline in [3.00,10.00] | moneyline | away | actual closing prices + pregame features |
| G138 | home dog/road favorite | NBA | home underdog | spread | home | actual closing prices + pregame features |
| G139 | home dog/road favorite | NBA | road favorite | spread | away | actual closing prices + pregame features |
| G140 | home dog/road favorite | NFL | home underdog | spread | home | actual closing prices + pregame features |
| G141 | home dog/road favorite | NFL | road favorite | spread | away | actual closing prices + pregame features |
| G142 | home dog/road favorite | NHL | home underdog | spread | home | actual closing prices + pregame features |
| G143 | home dog/road favorite | NHL | road favorite | spread | away | actual closing prices + pregame features |
| G144 | empty net threshold | NHL | total exactly 5.5 | total | over | actual closing prices + pregame features |
| G145 | empty net threshold | NHL | total exactly 6.5 | total | under | actual closing prices + pregame features |
| G146 | altitude second night | NBA | away b2b at DEN or UTA | spread | home | actual closing prices + pregame features |
| G147 | altitude second night | NBA | away b2b at DEN or UTA | total | under | actual closing prices + pregame features |
| G148 | division rematch | NFL | same-division teams; second scheduled meeting this season | total | over | actual closing prices + pregame features |
| G149 | division rematch | NFL | same-division teams; second scheduled meeting this season | total | under | actual closing prices + pregame features |
| G150 | east early tip | NBA | away travels >=2 timezones east; venue-local tip before 15:00 | spread | home | actual closing prices + pregame features |
| G151 | east early tip | NBA | away travels >=2 timezones east; venue-local tip before 15:00 | total | under | actual closing prices + pregame features |
| G152 | bench side | NBA | 1H bench-side profile predicts requested direction | h1_total | under | verified bench mapping + orientation observed before decision + genuine historical half lines; currently untestable |
| G153 | bench proxy | NBA | 1H arena-orientation allocation; half proxy = full-game total / 2 | h1_total | under | proxy + assumed price; report only; never survivor; 1H pregame orientation unavailable |
| G154 | bench side | NBA | 2H bench-side profile predicts requested direction | h2_total | over | verified bench mapping + orientation observed before decision + genuine historical half lines; currently untestable |
| G155 | bench proxy | NBA | 2H arena-orientation allocation; half proxy = full-game total / 2 | h2_total | over | proxy + assumed price; report only; never survivor; 1H pregame orientation unavailable |
| G156 | market anchored model | NBA | offset XGBoost; abs(p_model-p_market) >= 0.03 | moneyline | side with largest positive probability edge; home tie-break | actual closing prices + pregame features |
| G157 | market anchored model | NBA | offset XGBoost; abs(p_model-p_market) >= 0.05 | moneyline | side with largest positive probability edge; home tie-break | actual closing prices + pregame features |
| G158 | market anchored model | NBA | offset logistic; abs(p_model-p_market) >= 0.03 | moneyline | side with largest positive probability edge; home tie-break | actual closing prices + pregame features |
| G159 | market anchored model | NBA | offset logistic; abs(p_model-p_market) >= 0.05 | moneyline | side with largest positive probability edge; home tie-break | actual closing prices + pregame features |
| G160 | market anchored model | NBA | residual ridge; abs(p_model-p_market) >= 0.03 | moneyline | side with largest positive probability edge; home tie-break | actual closing prices + pregame features |
| G161 | market anchored model | NBA | residual ridge; abs(p_model-p_market) >= 0.05 | moneyline | side with largest positive probability edge; home tie-break | actual closing prices + pregame features |
| G162 | market anchored model | NFL | offset XGBoost; abs(p_model-p_market) >= 0.03 | moneyline | side with largest positive probability edge; home tie-break | actual closing prices + pregame features |
| G163 | market anchored model | NFL | offset XGBoost; abs(p_model-p_market) >= 0.05 | moneyline | side with largest positive probability edge; home tie-break | actual closing prices + pregame features |
| G164 | market anchored model | NFL | offset logistic; abs(p_model-p_market) >= 0.03 | moneyline | side with largest positive probability edge; home tie-break | actual closing prices + pregame features |
| G165 | market anchored model | NFL | offset logistic; abs(p_model-p_market) >= 0.05 | moneyline | side with largest positive probability edge; home tie-break | actual closing prices + pregame features |
| G166 | market anchored model | NFL | residual ridge; abs(p_model-p_market) >= 0.03 | moneyline | side with largest positive probability edge; home tie-break | actual closing prices + pregame features |
| G167 | market anchored model | NFL | residual ridge; abs(p_model-p_market) >= 0.05 | moneyline | side with largest positive probability edge; home tie-break | actual closing prices + pregame features |
| G168 | market anchored model | NHL | offset XGBoost; abs(p_model-p_market) >= 0.03 | moneyline | side with largest positive probability edge; home tie-break | actual closing prices + pregame features |
| G169 | market anchored model | NHL | offset XGBoost; abs(p_model-p_market) >= 0.05 | moneyline | side with largest positive probability edge; home tie-break | actual closing prices + pregame features |
| G170 | market anchored model | NHL | offset logistic; abs(p_model-p_market) >= 0.03 | moneyline | side with largest positive probability edge; home tie-break | actual closing prices + pregame features |
| G171 | market anchored model | NHL | offset logistic; abs(p_model-p_market) >= 0.05 | moneyline | side with largest positive probability edge; home tie-break | actual closing prices + pregame features |
| G172 | market anchored model | NHL | residual ridge; abs(p_model-p_market) >= 0.03 | moneyline | side with largest positive probability edge; home tie-break | actual closing prices + pregame features |
| G173 | market anchored model | NHL | residual ridge; abs(p_model-p_market) >= 0.05 | moneyline | side with largest positive probability edge; home tie-break | actual closing prices + pregame features |

Registry SHA256 (game_tests.json): `d2e9131669f1797c371f8e3efa9213a8216264d9d143cf2a75addb12f2331d3e`. Freeze requires orchestrator commit; file hash alone is not a commit.
