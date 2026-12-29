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


## v3 upgrade and frozen evaluation

Run `PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=2 python3 models/v2/nba/v3_train.py`. A persisted holdout guard refuses a second scoring run. Original v2 artifacts remain unchanged; `results_v2.json` and `README_v2.md` retain the original reports. Selection in `artifacts/v3/selection.json` is frozen before holdout scoring. `results.json` chooses among old and new families by CV with the existing simplicity tolerance; daily inference reads that choice.

The v2 holdout was already examined. This is a frozen new-model evaluation on the same seasons, not a fresh blind holdout. All model inputs use dates strictly before the game; NBA inferred absences and NHL starter identity are explicitly permitted exceptions with availability caveats. Half-life candidates 3/7/14 appearances are compared by CV only. GLM and LightGBM learn multiplicative corrections to the EB opportunity chain. NB excess variance is exp(b0) × mean^b1, fitted by training likelihood. Yards use a training-fitted heteroscedastic Gaussian; negative-yard support is retained. Selection uses binary loss at the original scoring lines; CRPS is reported as an independent distribution diagnostic rather than tuned on holdout.

| Market | Daily chosen | v3 challenger | CV v1 / v2 / v3 | Holdout v1 / v2 / v3 | v3 CV Brier / CRPS | v3 holdout Brier / CRPS |
|---|---|---|---|---|---|---|
| player_points | v3_glm_availability | v3_glm_availability | 0.37979 / 0.36681 / 0.35339 | 0.37922 / 0.36555 / 0.35334 | 0.11547 / 3.215 | 0.11534 / 3.200 |
| player_rebounds | v3_lightgbm_availability | v3_lightgbm_availability | 0.44065 / 0.42606 / 0.41872 | 0.43617 / 0.42385 / 0.41761 | 0.13829 / 1.327 | 0.13776 / 1.307 |
| player_assists | v3_glm_availability | v3_glm_availability | 0.35550 / 0.34338 / 0.33648 | 0.35811 / 0.34605 / 0.34082 | 0.11019 / 0.910 | 0.11186 / 0.917 |
| player_threes | v3_lightgbm_availability | v3_lightgbm_availability | 0.45553 / 0.45080 / 0.44087 | 0.45553 / 0.45157 / 0.44284 | 0.14632 / 0.595 | 0.14697 / 0.589 |

Calibration tables, date-clustered 1,000-replicate CIs, per-line metrics, feature ablations and shuffled-label results are in results.json. Positive improvement CI means baseline minus candidate loss. Holdout absolute-loss CIs are labelled separately. NHL v2 count logscore has the opposite sign from v3. NFL retains pseudo-line-only selection; fixed-line scores are separate. WR6 selection and CI comparisons should use clean 2024 only: the saved Blaine baseline trained on 2021–23.

- player_points: CV gain vs v2 `{'diff': 0.013418476184737882, 'lo': 0.011168548365647988, 'hi': 0.016375467974905085, 'clusters': 164}`; holdout loss CI `{'diff': 0.35334449311249916, 'lo': 0.3499556154708644, 'hi': 0.3570161027481014, 'clusters': 166}`.
  Teammate-out sensitivity: `{"cv_without_feature": {"logloss": 0.3575316052168724, "brier": 0.11697921294380269, "count_logscore": 3.031890575860104, "mae": 4.626991480444739, "crps": 3.250044719710025, "n": 25845, "by_line": {"0": {"logloss": 0.6792964913000824, "brier": 0.24301418531735883}, "1": {"logloss": 0.485884858317245, "brier": 0.16055728444621803}, "2": {"logloss": 0.40366934522965314, "brier": 0.12757356986972762}, "3": {"logloss": 0.2858469629779711, "brier": 0.08713692378657113}, "4": {"logloss": 0.18426746347765577, "brier": 0.05408852308191024}, "5": {"logloss": 0.10622450999862654, "brier": 0.029504791161030258}}}, "ci_full_vs_removed": {"diff": 0.004140732870183707, "lo": 0.002849027894640859, "hi": 0.005548300056556824, "clusters": 164}, "holdout_without_feature": {"logloss": 0.35801006108319305, "brier": 0.1169272180220768, "count_logscore": 3.044572953260856, "mae": 4.619006984392654, "crps": 3.23958417624135, "n": 26224, "by_line": {"0": {"logloss": 0.6779135152583466, "brier": 0.24239016858447707}, "1": {"logloss": 0.4888424595716445, "brier": 0.16095942476164704}, "2": {"logloss": 0.4118613636319536, "brier": 0.13109876811129823}, "3": {"logloss": 0.28923059189056605, "brier": 0.08801878134941381}, "4": {"logloss": 0.1793000164399464, "brier": 0.051723932496375837}, "5": {"logloss": 0.10091241970670088, "brier": 0.02737223282924877}}}, "note": "Retrospective appearance-derived proxy; late scratches/DNP-CD and stale roster membership introduce leakage. Clean candidate never reads current participation.", "holdout_ci_full_vs_removed": {"diff": 0.004665567970693874, "lo": 0.0033764980740072963, "hi": 0.0060348666825847976, "clusters": 166}}`.
- player_rebounds: CV gain vs v2 `{'diff': 0.007339318259650718, 'lo': 0.005489415370924188, 'hi': 0.009554178513906738, 'clusters': 164}`; holdout loss CI `{'diff': 0.41761413641859496, 'lo': 0.4139926003355482, 'hi': 0.42158260901513717, 'clusters': 166}`.
  Teammate-out sensitivity: `{"cv_without_feature": {"logloss": 0.4234631381098083, "brier": 0.13967671047076832, "count_logscore": 2.1848898761687083, "mae": 1.9266187275103615, "crps": 1.3391998948936565, "n": 25845, "by_line": {"0": {"logloss": 0.6673464467450242, "brier": 0.2373391418534412}, "1": {"logloss": 0.5365299277555711, "brier": 0.18097567709947085}, "2": {"logloss": 0.4346807463863207, "brier": 0.13920480268563604}, "3": {"logloss": 0.2932426965678528, "brier": 0.08772934617757061}, "4": {"logloss": 0.18551587309427256, "brier": 0.05313458453772292}}}, "ci_full_vs_removed": {"diff": 0.0047411777049978995, "lo": 0.0027705777764310056, "hi": 0.007368501605810983, "clusters": 164}, "holdout_without_feature": {"logloss": 0.4215381958642954, "brier": 0.13893841892721945, "count_logscore": 2.176097352550386, "mae": 1.9009925845287816, "crps": 1.3190825521296428, "n": 26224, "by_line": {"0": {"logloss": 0.6656507189179297, "brier": 0.23654605553322294}, "1": {"logloss": 0.5285640836262118, "brier": 0.17700677714666208}, "2": {"logloss": 0.44006178949463637, "brier": 0.14180377657819135}, "3": {"logloss": 0.294205274993961, "brier": 0.08878084729633388}, "4": {"logloss": 0.17920911228873834, "brier": 0.05055463808168698}}}, "note": "Retrospective appearance-derived proxy; late scratches/DNP-CD and stale roster membership introduce leakage. Clean candidate never reads current participation.", "holdout_ci_full_vs_removed": {"diff": 0.003924059445700445, "lo": 0.002463984957727365, "hi": 0.005558192587930752, "clusters": 166}}`.
- player_assists: CV gain vs v2 `{'diff': 0.006894786029587634, 'lo': 0.0055070610709349, 'hi': 0.008181856478575056, 'clusters': 164}`; holdout loss CI `{'diff': 0.3408201744215056, 'lo': 0.33706812006830844, 'hi': 0.3446522188857742, 'clusters': 166}`.
  Teammate-out sensitivity: `{"cv_without_feature": {"logloss": 0.3404756141629884, "brier": 0.11138123538941244, "count_logscore": 1.7651524513599293, "mae": 1.3423529250910764, "crps": 0.9181207863863209, "n": 25845, "by_line": {"0": {"logloss": 0.6558567557899185, "brier": 0.231942259623637}, "1": {"logloss": 0.4639049255167753, "brier": 0.15023075107648878}, "2": {"logloss": 0.3099286447875463, "brier": 0.09527106710722395}, "3": {"logloss": 0.17577641131572097, "brier": 0.05239108504838112}, "4": {"logloss": 0.09691133340498091, "brier": 0.0270710140913313}}}, "ci_full_vs_removed": {"diff": 0.003994215765477324, "lo": 0.002769234907312411, "hi": 0.005247897331811779, "clusters": 164}, "holdout_without_feature": {"logloss": 0.3426277888671004, "brier": 0.11215468755961888, "count_logscore": 1.7703250836105597, "mae": 1.3507030172346242, "crps": 0.9197261420914146, "n": 26224, "by_line": {"0": {"logloss": 0.6595314355107416, "brier": 0.2336163088738754}, "1": {"logloss": 0.47500316415912486, "brier": 0.15473106511476553}, "2": {"logloss": 0.3095690956142045, "brier": 0.09499297121919825}, "3": {"logloss": 0.17613156862680387, "brier": 0.05205509819283294}, "4": {"logloss": 0.09290368042462767, "brier": 0.025377994397422308}}}, "note": "Retrospective appearance-derived proxy; late scratches/DNP-CD and stale roster membership introduce leakage. Clean candidate never reads current participation.", "holdout_ci_full_vs_removed": {"diff": 0.0018076144455948676, "lo": 0.000875366096057608, "hi": 0.002891365009832827, "clusters": 166}}`.
- player_threes: CV gain vs v2 `{'diff': 0.009930279497276253, 'lo': 0.008360091128883564, 'hi': 0.011473648133246172, 'clusters': 164}`; holdout loss CI `{'diff': 0.4428376879488489, 'lo': 0.4396640524919016, 'hi': 0.44661845527830596, 'clusters': 166}`.
  Teammate-out sensitivity: `{"cv_without_feature": {"logloss": 0.4435310029616989, "brier": 0.1471625449099737, "count_logscore": 1.322004767724894, "mae": 0.9070224006169351, "crps": 0.5976888704390905, "n": 25845, "by_line": {"0": {"logloss": 0.5915229961722606, "brier": 0.20614097225079703}, "1": {"logloss": 0.4970316778346585, "brier": 0.16482281892560602}, "2": {"logloss": 0.49422338706314356, "brier": 0.16702321780103221}, "3": {"logloss": 0.38402198928887826, "brier": 0.12388426775105993}, "4": {"logloss": 0.25085496444955363, "brier": 0.07394144782137348}}}, "ci_full_vs_removed": {"diff": 0.0026633233475415524, "lo": 0.0014795404945507178, "hi": 0.0040863984766222475, "clusters": 164}, "holdout_without_feature": {"logloss": 0.444621750331665, "brier": 0.14740814938405805, "count_logscore": 1.3154319710862103, "mae": 0.9041982271331648, "crps": 0.5901893668148764, "n": 26224, "by_line": {"0": {"logloss": 0.5949429876082749, "brier": 0.2073175371507416}, "1": {"logloss": 0.5127820151183101, "brier": 0.17141787229898323}, "2": {"logloss": 0.5020722318595717, "brier": 0.1695622892302621}, "3": {"logloss": 0.37442566175342684, "brier": 0.11940374872817346}, "4": {"logloss": 0.23888585531874146, "brier": 0.06933929951212989}}}, "note": "Retrospective appearance-derived proxy; late scratches/DNP-CD and stale roster membership introduce leakage. Clean candidate never reads current participation.", "holdout_ci_full_vs_removed": {"diff": 0.001784062382816082, "lo": 0.0004425499003627339, "hi": 0.0031892612791960427, "clusters": 166}}`.

- No claim of sportsbook superiority without eligible closing odds.
- NHL actual starter marker is assumed to represent pregame confirmation; announcement timestamps unavailable. Daily fallback uses .900 prior until confirmed.
- NHL cached summary provides SOG, not all shot attempts. Attempts/60 unavailable; SOG/60 used explicitly.
- NFL FTN availability and PBP coverage recorded in raw source manifest. No invented FTN routes. Lagged weather remains a weak proxy, not a forecast.
- NBA absence proxy can leak late DNP information; clean models and paired sensitivity reported.
- NHL/NFL old holdout per-row forecasts missing: old holdout CRPS and paired improvement CIs unavailable.

Rotation absence = same latest-known team, >=20 mean minutes over prior 10 appearances, not present in target box; last appearance within 180 days prevents permanently stale members. Prior usage is FGA+.44 FTA+TO share. Conditional teammate-out rates shrink toward position/role rates with 150 minutes. Starter change is an absence-derived projection, never current starter status. Late scratches and DNP-CD leak slightly; the feature-removal comparison also removes conditional rates/chains. Position is from prior appearance; rates pool prior games by G/F/C and prior starting role. Travel uses previous venue to current city, standard time zones (DST/international venues approximate). No archived spread feature was added.

Training runtime: 162.9 seconds. No wager profitability established.

## Final audit of retained forecasts

All three requested daily files are validated separately after generation. These checks do not change model choices. Target-game outcome mutation checks: [{"name": "v3_same_date_outcome_mutation", "passed": true, "result": "All numeric predictors unchanged on 2023-11-02 after changing current box minutes, starter, usage inputs and outcomes; participation held fixed."}, {"name": "v3_clean_features_independent_of_current_participation", "passed": true, "result": "Changed inferred missing-player set; every feature retained by clean candidates unchanged."}]

| Market/version | CV log loss | CV Brier | CV CRPS | Holdout log loss | Holdout Brier | Holdout CRPS |
|---|---:|---:|---:|---:|---:|---:|
| player_points v1 | 0.37979 | 0.12339 | 3.49209 | 0.37922 | 0.12361 | 3.48844 |
| player_points v2 | 0.36681 | 0.11988 | 3.34431 | 0.36555 | 0.11983 | 3.33770 |
| player_points v3 | 0.35339 | 0.11547 | 3.21464 | 0.35334 | 0.11534 | 3.19999 |
| player_rebounds v1 | 0.44065 | 0.14415 | 1.38619 | 0.43617 | 0.14300 | 1.36094 |
| player_rebounds v2 | 0.42606 | 0.14073 | 1.35154 | 0.42385 | 0.14002 | 1.33049 |
| player_rebounds v3 | 0.41872 | 0.13829 | 1.32709 | 0.41761 | 0.13776 | 1.30724 |
| player_assists v1 | 0.35550 | 0.11600 | 0.96907 | 0.35811 | 0.11705 | 0.97216 |
| player_assists v2 | 0.34338 | 0.11268 | 0.92750 | 0.34605 | 0.11376 | 0.93152 |
| player_assists v3 | 0.33648 | 0.11019 | 0.90977 | 0.34082 | 0.11186 | 0.91683 |
| player_threes v1 | 0.45553 | 0.15026 | 0.60786 | 0.45553 | 0.15033 | 0.59969 |
| player_threes v2 | 0.45080 | 0.14934 | 0.60414 | 0.45157 | 0.14959 | 0.59643 |
| player_threes v3 | 0.44087 | 0.14632 | 0.59467 | 0.44284 | 0.14697 | 0.58897 |

Unavailable NHL/NFL v1/v2 holdout CRPS and paired holdout improvement intervals are intentionally not fabricated. Old reports did not save per-row holdout predictions; original aggregate metrics are retained. Absolute v3 holdout loss CIs are available. No original family was reselected from holdout.

Runtime excludes already cached source/feature preparation.
