# NBA player props v2

Run `python3 models/v2/nba/train_eval.py` and `python3 models/v2/nba/predict_daily.py --date 2026-10-21` from the repository root. Dependencies: numpy, pandas, scipy, scikit-learn, XGBoost, LightGBM. No v1 or application files are modified.

## Data and strict timing

ESPN scoreboard per date, followed by completed-game summaries, cached under `data/raw/nba_v2/`; original 2025-26 player summaries remain in `data/raw/nba_box/`. Every full season has 1,230 regular games after excluding All-Star exhibitions and the NBA Cup championship (`CC`), which ESPN otherwise labels regular season. Full original summaries and compact v1-format boxes are both cached. Existing-cache team statistics are reconstructed from player totals when published team totals are absent. Possessions = FGA + .44 FTA - OREB + TO, averaged between teams and normalized to 48 minutes for pace.

Features are built in UTC-date batches; ALL results on the same UTC date are withheld until every feature on that date is built. This is conservative for games crossing US midnight. Previous minutes means and EWMAs over 3/5/10/25 appearances, minutes variability, previous starter rates (the outer ESPN athlete entry's starter flag), capped rest, back-to-back, home, season appearances, prior usage share (FGA+.44 FTA+TO over corresponding team totals), team/opponent last-10 pace, player last-5/25 per-36 rates shrunk with 100/150 prior minutes to the running league rate, and opponent prior-25 position-group counts per possession. G/F/C comes from the player's previous appearance, not the target box. Opponent-position totals have a 500-possession prior. No current game minutes, starter status, inactive list, teammates appearing, results, or historical injury inference enter features.

## Families and selection

The exact v1 mean is prior-10 minutes times prior-25 per-minute rate with 150-minute league shrinkage. Its NB dispersion is fit to training pseudo-line loss over the v1 grid. GLM Poisson (standardized, alpha .12), XGBoost count:poisson, and LightGBM poisson are each fit as direct count models and two-stage minutes times per-36 models (rate fitting weighted by minutes/36). Boosters use 100 trees, depth 3, learning rate .04 with regularization. The ensemble averages the six candidate means. Non-v1 dispersion is chosen on training count likelihood from a fixed NB grid plus Poisson; it uses in-sample training predictions and may underestimate predictive dispersion. No isotonic calibration is fitted. All hyperparameters are fixed in code.

Train 2023-24; score each 2024-25 month using only earlier dates, refitting monthly. Choose minimum CV binary logloss, preferring a GLM within .001. Freeze all four choices in artifacts/selection.json before any holdout scoring. Evaluate ONLY chosen and v1 in 2025-26 with expanding monthly refits. No choices are revised based on holdout. Operational artifacts then fit through 2025-26; 2026-27 results are separate live monitoring, never model selection. Pickles include feature schema, training cutoff, count dispersion and chosen model(s).

Scores average the prior-10 pseudo line and all fixed lines equally per player-game. Fixed points lines: 9.5/14.5/19.5/24.5/29.5; rebounds 3.5/5.5/7.5/9.5; assists 2.5/4.5/6.5/8.5; threes .5/1.5/2.5/3.5. `n` means player-game rows; `line_observations` counts all binary outcomes. MAE and count logscore count each player-game once. CIs resample dates in 1,000 paired bootstrap replicates; positive difference means improvement. Ten-bin calibration and per-line scores are in results.json; NPZ files retain predictions for audit.

## Results

| Market | Chosen | CV v1 | CV chosen | Holdout v1 | Holdout chosen | Holdout gain 95% date CI |
|---|---|---:|---:|---:|---:|---|
| player_points | ensemble | 0.37979 | 0.36681 | 0.37922 | 0.36555 | 0.01367 [0.01225, 0.01540] |
| player_rebounds | ensemble | 0.44065 | 0.42606 | 0.43617 | 0.42385 | 0.01232 [0.01058, 0.01425] |
| player_assists | ensemble | 0.35550 | 0.34338 | 0.35811 | 0.34605 | 0.01206 [0.01106, 0.01314] |
| player_threes | lightgbm_two_stage | 0.45553 | 0.45080 | 0.45553 | 0.45157 | 0.00396 [0.00264, 0.00530] |

Fancy models are retained only where validation justifies them; holdout improvements or regressions are reported without changing selection.

## Checks actually run

**player_points**

- feature_dates_strictly_prior: PASS — 1000 sampled and every state.make assertion passed; same UTC date excluded
- same_game_outcome_mutation: PASS — Changed minutes, starters and all four counts on 2023-11-07; 182 feature rows unchanged
- shuffled_label_sanity: PASS — {'logloss': 0.4630124244054601, 'empirical_marginal_null_logloss': 0.4588843501561155, 'gain_vs_null': -0.004128074249344582, 'tolerance': 0.015, 'train_n': 24597, 'test_n': 6042}
- no_historical_injury_or_participation_features: PASS — Only previous game starters and prior appearances; current injuries not accessed in training
- drop_most_important_feature: PASS — Not triggered: no candidate gained >0.03 logloss vs v1

**player_rebounds**

- feature_dates_strictly_prior: PASS — 1000 sampled and every state.make assertion passed; same UTC date excluded
- same_game_outcome_mutation: PASS — Changed minutes, starters and all four counts on 2023-11-07; 182 feature rows unchanged
- shuffled_label_sanity: PASS — {'logloss': 0.514809412776948, 'empirical_marginal_null_logloss': 0.5145302784943754, 'gain_vs_null': -0.00027913428257264616, 'tolerance': 0.015, 'train_n': 24597, 'test_n': 6042}
- no_historical_injury_or_participation_features: PASS — Only previous game starters and prior appearances; current injuries not accessed in training
- drop_most_important_feature: PASS — Not triggered: no candidate gained >0.03 logloss vs v1

**player_assists**

- feature_dates_strictly_prior: PASS — 1000 sampled and every state.make assertion passed; same UTC date excluded
- same_game_outcome_mutation: PASS — Changed minutes, starters and all four counts on 2023-11-07; 182 feature rows unchanged
- shuffled_label_sanity: PASS — {'logloss': 0.42817460635510535, 'empirical_marginal_null_logloss': 0.42693680140244245, 'gain_vs_null': -0.001237804952662902, 'tolerance': 0.015, 'train_n': 24597, 'test_n': 6042}
- no_historical_injury_or_participation_features: PASS — Only previous game starters and prior appearances; current injuries not accessed in training
- drop_most_important_feature: PASS — Not triggered: no candidate gained >0.03 logloss vs v1

**player_threes**

- feature_dates_strictly_prior: PASS — 1000 sampled and every state.make assertion passed; same UTC date excluded
- same_game_outcome_mutation: PASS — Changed minutes, starters and all four counts on 2023-11-07; 182 feature rows unchanged
- shuffled_label_sanity: PASS — {'logloss': 0.5457134851558896, 'empirical_marginal_null_logloss': 0.5447195355957382, 'gain_vs_null': -0.0009939495601514192, 'tolerance': 0.015, 'train_n': 24597, 'test_n': 6042}
- no_historical_injury_or_participation_features: PASS — Only previous game starters and prior appearances; current injuries not accessed in training
- drop_most_important_feature: PASS — Not triggered: no candidate gained >0.03 logloss vs v1

## Daily prediction and limitations

The daily command refreshes missing completed regular-season games through yesterday (the current season window, rechecking incomplete cached scoreboards), rebuilds features from cache, and selects scheduled teams from the requested day's scoreboard. It fetches current team rosters to include traded players and rookies; player history follows ESPN athlete ID across teams. Every roster player is included, even without three prior appearances (cold-start league defaults). OUT players receive mean 0 and PMF [1]. Current injuries are fetched only at prediction time, timestamped and cached by retrieval date. No teammate redistribution is applied: an unvalidated heuristic would give false confidence. Other statuses retain the historical expectation and are annotated. PMFs cover >=99.9% probability mass; they retain the original probabilities without renormalizing the negligible omitted tail.

Backtests are conditional on positive-minute appearances with at least three prior games, matching the v1 population; they do not measure the ability to predict DNPs or rookies. Current rosters/injuries are inappropriate for historical prediction; the daily CLI rejects historical dates before the current UTC date. Requested future dates use current roster/injury information and must be refreshed closer to tipoff. A full roster includes unlikely bench players, and their distributions are conditional-on-playing defaults, not guaranteed appearances. Team defense by position is coarse, affected by ESPN positional assignments and lineup mix. Offseason roster/role changes and missing historical injuries remain substantial uncertainty. No historical odds, wagering return, or claim of profitable betting. Modest logloss differences should be assessed using CIs. No holdout tuning or probability calibration on future folds.

Coverage: `{"2023-24": {"games": 1230, "player_rows": 24597, "first_date": "2023-10-24", "last_date": "2024-04-14"}, "2024-25": {"games": 1230, "player_rows": 25845, "first_date": "2024-10-22", "last_date": "2025-04-13"}, "2025-26": {"games": 1230, "player_rows": 26224, "first_date": "2025-10-21", "last_date": "2026-04-13"}, "2026-27": {"games": 2, "player_rows": 41, "first_date": "2026-10-20", "last_date": "2026-10-20"}}`.

Live monitoring (2026-27, separate from holdout):

- player_points: `{"v1_baseline": {"n": 41, "line_observations": 246, "logloss": 0.38387337269722654, "brier": 0.1229619017207306, "count_logscore": 3.229866009132477, "mae": 5.487606099961494, "by_line": {"pseudo": {"logloss": 0.6340215012772175, "brier": 0.2208961492068991}, "1": {"logloss": 0.5222160844209436, "brier": 0.1716647612623532}, "2": {"logloss": 0.4579010742290684, "brier": 0.14769138332335446}, "3": {"logloss": 0.3330431286822722, "brier": 0.1040105622120707}, "4": {"logloss": 0.20533329747310491, "brier": 0.05593520898515669}, "5": {"logloss": 0.1507251501007528, "brier": 0.03757334533454946}}}, "ensemble": {"n": 41, "line_observations": 246, "logloss": 0.3661423509658739, "brier": 0.1186887334586436, "count_logscore": 3.2406879388759786, "mae": 5.195580105243365, "by_line": {"pseudo": {"logloss": 0.6374643549176123, "brier": 0.22172314836093668}, "1": {"logloss": 0.5025858810966233, "brier": 0.1653575552762235}, "2": {"logloss": 0.45254025956542016, "brier": 0.1427746850615143}, "3": {"logloss": 0.31707448266439037, "brier": 0.1041693060552253}, "4": {"logloss": 0.16505208496908003, "brier": 0.04819466611137699}, "5": {"logloss": 0.1221370425821171, "brier": 0.02991303988658481}}}}`
- player_rebounds: `{"v1_baseline": {"n": 41, "line_observations": 205, "logloss": 0.427082122495295, "brier": 0.14048425248576984, "count_logscore": 2.1823667792680945, "mae": 1.7263291861618237, "by_line": {"pseudo": {"logloss": 0.6693505157893201, "brier": 0.2385563446535106}, "1": {"logloss": 0.4906156551507791, "brier": 0.15833373072084825}, "2": {"logloss": 0.4226526959893638, "brier": 0.13454025099919564}, "3": {"logloss": 0.306024531896855, "brier": 0.09514945095128675}, "4": {"logloss": 0.24676721365015666, "brier": 0.0758414851040079}}}, "ensemble": {"n": 41, "line_observations": 205, "logloss": 0.4137179860593407, "brier": 0.13765577896176007, "count_logscore": 2.1135406416822815, "mae": 1.6584492178649592, "by_line": {"pseudo": {"logloss": 0.6629057313538419, "brier": 0.23443385409735407}, "1": {"logloss": 0.5132310502395764, "brier": 0.1689726280090529}, "2": {"logloss": 0.3880744795646788, "brier": 0.12532109974356642}, "3": {"logloss": 0.28399914030961704, "brier": 0.09205124071227805}, "4": {"logloss": 0.22037952882898926, "brier": 0.06750007224654903}}}}`
- player_assists: `{"v1_baseline": {"n": 41, "line_observations": 205, "logloss": 0.3322983709409948, "brier": 0.10439825541201309, "count_logscore": 1.854538171980347, "mae": 1.4277830077987848, "by_line": {"pseudo": {"logloss": 0.5862684312312849, "brier": 0.19846471240774646}, "1": {"logloss": 0.4382271333344891, "brier": 0.13713157171573903}, "2": {"logloss": 0.30992353203022965, "brier": 0.09492335836404468}, "3": {"logloss": 0.20808462409958114, "brier": 0.061522898332723806}, "4": {"logloss": 0.11898813400938921, "brier": 0.029948736239811466}}}, "ensemble": {"n": 41, "line_observations": 205, "logloss": 0.30948508444826134, "brier": 0.09992833044472045, "count_logscore": 1.7780065610577145, "mae": 1.3753020651943217, "by_line": {"pseudo": {"logloss": 0.5719038279318137, "brier": 0.19266069219220144}, "1": {"logloss": 0.41106094668832177, "brier": 0.12803467292227452}, "2": {"logloss": 0.29033494635173746, "brier": 0.09485111044366608}, "3": {"logloss": 0.18536460971860205, "brier": 0.05886572905735789}, "4": {"logloss": 0.08876109155083195, "brier": 0.02522944760810225}}}}`
- player_threes: `{"v1_baseline": {"n": 41, "line_observations": 205, "logloss": 0.4322043743908167, "brier": 0.1404859767950818, "count_logscore": 1.3458045757674324, "mae": 0.970508197779155, "by_line": {"pseudo": {"logloss": 0.5624774948051855, "brier": 0.18921385681343056}, "1": {"logloss": 0.4757708293431232, "brier": 0.14987124509395544}, "2": {"logloss": 0.5188646082440306, "brier": 0.17888979746358744}, "3": {"logloss": 0.36776897550364396, "brier": 0.1181651345101549}, "4": {"logloss": 0.2361399640581003, "brier": 0.06628985009428055}}}, "lightgbm_two_stage": {"n": 41, "line_observations": 205, "logloss": 0.4346979657806182, "brier": 0.14198696046205972, "count_logscore": 1.3536562582792089, "mae": 0.9621541237432983, "by_line": {"pseudo": {"logloss": 0.5703176658226419, "brier": 0.1944568210596607}, "1": {"logloss": 0.4817574096608618, "brier": 0.15463300868442514}, "2": {"logloss": 0.5128678648315989, "brier": 0.17656938141674447}, "3": {"logloss": 0.37327210702076385, "brier": 0.1200451279709351}, "4": {"logloss": 0.23527478156722484, "brier": 0.0642304631785332}}}}`

End-to-end training runtime: 194.2 seconds.

## Independent verification

Run `python3 models/v2/nba/verify.py` after the daily command. It checks frozen selections, holdout eligibility and fold dates, calibration counts, probability mass and means, OUT zeroing, and reproduces v1 means against `models.nba.walk` for every eligible player-game. Results are saved to `verification.json`. The daily CLI also rejects historical dates to prevent use of current roster/injury information in a retrospective prediction.
