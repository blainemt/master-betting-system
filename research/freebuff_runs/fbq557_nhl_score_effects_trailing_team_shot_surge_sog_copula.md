# FBQ-557 — NHL Score-Effects Trailing-Team Shot Surge: Underdog ML/Spread Loss x Top-Line Skater SOG YES Negative-Correlation Stack

- Study: **FBQ-557**; generated: 2026-12-25 11:59:22.166710-05:00; seed: 5572026; bootstrap B: 2000.
- Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## 1. Data & coverage

- `fs_nhl_base.parquet` is absent in this workspace and raw `data/raw/nhl_pbp` is archived/offloaded. Canonical panel: `fs_nhl_dataset.parquet` (161,297 rows; derived PBP Corsi/Fenwick/on-ice/PP/TOI) + `fs_nhl_contracts_features.parquet` (real-vig player closes) + `data/raw/nhl_box/*.json` (482 files) + `team_games.pkl` + `games_analysis.pkl`.
- `data/odds_hist.db` opened strictly read-only (`?mode=ro`) for auditing only: `{"path": "data/odds_hist.db", "opened_mode": "ro", "writes": 0, "available": true, "nhl_prop_rows": 64828, "nhl_books": 12, "nhl_min_commence_utc": "2023-10-10T21:38:00Z", "nhl_max_commence_utc": "2026-10-21T01:10:00Z", "nhl_markets": {"player_shots_on_goal": 41796, "player_points": 23032}}`.
- Historical real-vig consensus YES contracts (2023-24..2026-27): **12,961** rows after filters; bands: {'35_65': 11092, 'other': 1869}; by season/stat/band: `{"2023-24|points": {"n": 2184, "35_65": 1404, "other": 780}, "2023-24|sog": {"n": 1644, "35_65": 1520, "other": 124}, "2024-25|points": {"n": 1416, "35_65": 1239, "other": 177}, "2024-25|sog": {"n": 1329, "35_65": 1257, "other": 72}, "2025-26|points": {"n": 1470, "35_65": 1262, "other": 208}, "2025-26|sog": {"n": 1401, "35_65": 1289, "other": 112}, "2026-27|points": {"n": 1887, "35_65": 1531, "other": 356}, "2026-27|sog": {"n": 1630, "35_65": 1590, "other": 40}}`.
- Historical filters: Nov 28-29 excluded=100, books<2 excluded=1227, ask/vig/fair excluded=5; `translated_main_fair` rows used = **0**; ask is real-vig book decimal odds (1/over_decimal), fair is de-vigged `market_p`.
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): global joined Dec rows=1,303,903, ticker-sides=60,459, ET dates=19 (2026-12-03..2026-12-23); results Dec rows=30,434, Dec tickers=30,434, Dec ET dates=22. **Global F3 coverage gate (15+ dates, 23k+ ticker-sides) = True**.
- **KXNHLSOG has zero quote/results in the Dec-2026 F3 store** (series audit `{"KXNHLPTS": {"rows": 65236, "tickers": 2123, "ticker_sides": 4246, "et_dates": 14}}`); F3 SOG real-ask pricing is structurally unavailable. F3 real-ask player test is **KXNHLPTS-only (proxy)**.
- F3 KXNHLPTS YES legs: paired tickers=2120, box-matched=2060, DNP/unmatched excluded=60, box-vs-result agreement=0.9995, legs after ask/spread=2,060 over **14 ET dates**; bands={'other': 1921, '35_65': 139}; underdog top-line legs=530.
- F3 KXNHLGAME pre-tip real quotes: rows=472, tickers=236, ET dates=16, box-matched games=118, unmatched=0; KXNHLSPREAD yes/no quotes are also present (audited); used to define pre-tip favorite/underdog and ML/spread outcomes.
- F3 DNP/unmatched excluded: 60; spread<=0.05 both sides; exact ceil taker fee applied to ROI. `fbq404_work/shadow_sim.parquet` used for maker sim (raw `shadow_quotes.db` offloaded/not opened).

## 2. Pre-tip causal custom features (t2735u creative candidates)

- Strictly prior rolling player/team windows (shifted before current game, zero same-game leakage): SOG/CF/FF/on-ice per-60 `sog60_5/10/20`, `icf60_10`, `iff60_10`, `oncf60_10`, `onca60_10`, `cf_share_10`, `iff_share_10`, usage `toi_r10`, `pp_share_r10`, `pp_toi_r10`; team prior shots/Corsi and schedule rest.
- **Score-effect sensitivities (player-level)**: prior SOG in team losses vs wins `sog_loss_surge_prior10`, prior SOG in trail2 games vs not `sog_trail_surge_prior10`, prior SOG in blowout-loss games vs not `sog_blowout_surge_prior10`; EB-shrunk conditional means `sog_loss_mean_prior10`, `sog_win_mean_prior10`.
- **Team trailing shot-surge priors**: `team_sog_trail_surge_prior10`, `team_sog_blowout_surge_prior10`, `trail2_rate_prior20`, `blowout_loss_rate_prior20`, `team_sog_f_prior10`, `team_sog_a_prior10`, opponent `opp_sog_a_prior10`, `opp_cf_share_prior10`, `opp_trail2_rate_prior20`.
- **Top-line proxy** (strictly pre-tip): forward rank within team by prior expected SOG (`sog_rate60_prior * toi_prior / 60`); `top_line_skater` = top-6 forwards (top two lines), `top_line_skater3` = top-3 forward sensitivity; `pp_top_prior` = PP share >= 0.40.
- **Underdog/ML-spread context**: closing team ML probability `team_p_ml` (home/away properly oriented), `is_dog`, `is_heavy_dog`, `dog_strength`, `is_home_dog`, closing total `close_tot`.
- 26 t2735u creative candidate variables: `dog_x_sog60_10, dog_x_toi_prior, dog_x_pp_share_prior, dog_x_team_sog_f10, dog_x_opp_sog_a10, dog_x_close_tot, dog_x_loss_surge, dog_x_trail_surge, dog_x_blowout_surge, topline_dog, topline_dog_x_sog, topline_dog_x_team_sog, topline_dog_x_loss_surge, topline_dog_x_blowout_surge, topline_dog_x_opp_sog_a10, topline_dog_x_close_tot, underdog_score_effect_index, topline_dog_score_index, dog_trail2_rate_x_sog, dog_x_pp_share_x_sog, fav_topline_x_team_sog, heavy_dog_x_loss_surge, dog_x_opp_cf_share, topline_dog_x_pp, exp_sog_prior, exp_sog_dog`.
- Feature finite coverage — hist: `{"sog_trail_surge_prior10": 1.0, "sog_blowout_surge_prior10": 1.0, "sog_loss_surge_prior10": 1.0, "team_p_ml": 1.0, "top_line_skater": 1.0, "topline_dog_score_index": 1.0, "sog60_10": 1.0, "pp_share_prior": 1.0}`; F3: `{"sog_trail_surge_prior10": 1.0, "sog_blowout_surge_prior10": 1.0, "sog_loss_surge_prior10": 1.0, "team_p_ml": 1.0, "top_line_skater": 1.0, "topline_dog_score_index": 1.0, "sog60_10": 1.0, "pp_share_prior": 1.0}`.
- Note: raw PBP event files are archived, so in-game P2/P3 trailing splits are proxied by game-level `trail2`/`lead2`/blowout-loss flags from `team_games.pkl` and by strictly prior rolling player/team SOG rates. This limitation is disclosed.

## 3. Empirical negative correlation & score-effects mechanism

- Trailing-team shot surge check (`trail2` vs not, 2023-26): `{"n_trail2": 3098, "n_nontrail": 4774, "mean_trail2": 28.933183, "mean_nontrail": 28.709677, "diff": 0.223505, "pct_surge": 0.007785, "ci_gid": [-0.084607, 0.531539], "ci_date": [-0.082513, 0.53185]}`.
- Trailing-team Corsi surge check: `{"mean_trail2": 61.867334, "mean_nontrail": 58.406787, "diff": 3.460547, "ci_gid": [2.884428, 4.077825], "ci_date": [2.886972, 4.049198]}`.
- Top-line underdog player raw SOG trailing vs not: `{"n_trail2": 10746, "n_nontrail": 12324, "mean_trail2": 2.104876, "mean_nontrail": 2.10792, "diff": -0.003043, "pct_surge": -0.001444, "ci_gid": [-0.047178, 0.040008], "ci_date": [-0.048456, 0.040984]}`.
- Top-line underdog player raw SOG blowout-loss vs not: `{"n_blowout": 8628, "n_nonblowout": 14442, "mean_blowout": 2.013792, "mean_nonblowout": 2.161889, "diff": -0.148097, "pct_surge": -0.068503, "ci_gid": [-0.189783, -0.103157], "ci_date": [-0.196355, -0.101041]}`.
- Historical underdog top-line legs: 2926; empirical correlation between favorite ML/spread win and underdog top-line SOG/points YES (B=2000 gid/date clustered):

| Fold | Stat | Band | n | P(YES|fav win) | P(YES|fav loss) | diff | diff CI(gid) | corr | joint resid | joint CI(gid) |
|---|---|---|---:|---:|---:|---:|---|---:|---:|---|
| F1 | points | 35_65 | 396 | 0.3957 | 0.6687 | -0.27302 | [-0.38120, -0.16100] | -0.2695 | -0.05720 | [-0.11564, 0.00575] |
| F1 | points | ALL | 439 | 0.3834 | 0.6720 | -0.28864 | [-0.38672, -0.18204] | -0.2853 | -0.07228 | [-0.13073, -0.01026] |
| F1 | sog | 35_65 | 428 | 0.5101 | 0.4641 | 0.04603 | [-0.06003, 0.15224] | 0.0455 | -0.00045 | [-0.06662, 0.06945] |
| F1 | sog | ALL | 455 | 0.5209 | 0.4844 | 0.03654 | [-0.06078, 0.13353] | 0.0361 | 0.00231 | [-0.06906, 0.06931] |
| F2 | points | 35_65 | 377 | 0.3060 | 0.5793 | -0.27328 | [-0.38123, -0.16029] | -0.2702 | -0.08357 | [-0.13386, -0.03156] |
| F2 | points | ALL | 427 | 0.3065 | 0.6084 | -0.30192 | [-0.41024, -0.19231] | -0.2978 | -0.09516 | [-0.14281, -0.04641] |
| F2 | sog | 35_65 | 419 | 0.4016 | 0.5273 | -0.12570 | [-0.23153, -0.02444] | -0.1234 | -0.03971 | [-0.09559, 0.02385] |
| F2 | sog | ALL | 457 | 0.4101 | 0.5419 | -0.13183 | [-0.23425, -0.02793] | -0.1291 | -0.03873 | [-0.09745, 0.02065] |
| POOL | points | 35_65 | 1187 | 0.3750 | 0.6066 | -0.23162 | [-0.29387, -0.16716] | -0.2280 | -0.06190 | [-0.09403, -0.02969] |
| POOL | points | ALL | 1493 | 0.3360 | 0.5825 | -0.24654 | [-0.30179, -0.18781] | -0.2441 | -0.07345 | [-0.10266, -0.04418] |
| POOL | sog | 35_65 | 1332 | 0.4830 | 0.4655 | 0.01747 | [-0.04175, 0.07981] | 0.0172 | -0.00533 | [-0.04347, 0.03080] |
| POOL | sog | ALL | 1433 | 0.4947 | 0.4811 | 0.01361 | [-0.04500, 0.07298] | 0.0134 | -0.00441 | [-0.04029, 0.03202] |

- F3 Dec-2026 box outcome correlation (SOG market absent): box underdog top-line rows=702, games=117, ET dates=16; F3 KXNHLPTS underdog top-line legs=530.

| F3 Surface | P(YES|fav win) | P(YES|fav loss) | diff | diff CI(gid) | corr | joint resid | joint CI(gid) |
|---|---:|---:|---:|---|---:|---:|---|
| sog_ge2_favmlwin | 0.5467 | 0.5833 | -0.03667 | [-0.11683, 0.04564] | -0.0354 | - | - |
| sog_ge3_favmlwin | 0.2800 | 0.3333 | -0.05333 | [-0.12809, 0.02257] | -0.0559 | - | - |
| points_ge1_favmlwin | 0.3711 | 0.5754 | -0.20429 | [-0.28738, -0.11306] | -0.1972 | - | - |
| sog_ge2_favcover1p5 | 0.5458 | 0.5707 | -0.02496 | [-0.11878, 0.06692] | -0.0249 | - | - |
| sog_ge3_favcover1p5 | 0.2745 | 0.3182 | -0.04367 | [-0.11580, 0.03066] | -0.0473 | - | - |
| points_ge1_favcover1p5 | 0.3333 | 0.5303 | -0.19697 | [-0.28563, -0.09995] | -0.1966 | - | - |
| f3_pts_favmlwin | 0.0673 | 0.2287 | -0.16147 | [-0.24337, -0.08470] | -0.2340 | -0.06231 | [-0.08322, -0.03854] |
| f3_pts_favcover1p5 | 0.0383 | 0.1932 | -0.15492 | [-0.21256, -0.09599] | -0.2331 | - | - |

## 4. F1/F2 OOS probability results vs B1_market_close (real-vig consensus)

dBrier / dLogLoss > 0 means model beats B1_market_close (de-vigged closing fair `market_p`). All formal cells n>=20; B=2000 gid/ET-date clustered.

| Fold | Stat | Band | Model | n | hit | mean B1 | mean model | dBrier | dBrier CI(gid) | dLogLoss | dLL CI(gid) | q_bh dBrier |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---:|
| F1 | sog | 35_65 | M_CORE | 1257 | 0.4765 | 0.5000 | 0.5224 | -0.00504 | [-0.00790, -0.00228] | -0.01030 | [-0.01598, -0.00448] | 1.000 |
| F1 | sog | 35_65 | M_DOG | 1257 | 0.4765 | 0.5000 | 0.5288 | -0.00652 | [-0.01004, -0.00315] | -0.01339 | [-0.02068, -0.00623] | 1.000 |
| F1 | sog | 35_65 | M_TOPLINE | 1257 | 0.4765 | 0.5000 | 0.5199 | -0.00426 | [-0.00704, -0.00135] | -0.00873 | [-0.01419, -0.00297] | 1.000 |
| F1 | sog | 35_65 | M_SCORE | 1257 | 0.4765 | 0.5000 | 0.5232 | -0.00749 | [-0.01080, -0.00417] | -0.01537 | [-0.02179, -0.00852] | 1.000 |
| F1 | sog | 35_65 | M_FULL | 1257 | 0.4765 | 0.5000 | 0.5177 | -0.00675 | [-0.01033, -0.00328] | -0.01396 | [-0.02170, -0.00641] | 1.000 |
| F1 | sog | 35_65 | M_CREATIVE | 1257 | 0.4765 | 0.5000 | 0.5211 | -0.00482 | [-0.00808, -0.00150] | -0.00980 | [-0.01642, -0.00316] | 1.000 |
| F1 | sog | ALL | M_CORE | 1329 | 0.4823 | 0.5063 | 0.5285 | -0.00513 | [-0.00798, -0.00236] | -0.01052 | [-0.01613, -0.00467] | 1.000 |
| F1 | sog | ALL | M_DOG | 1329 | 0.4823 | 0.5063 | 0.5347 | -0.00657 | [-0.00992, -0.00320] | -0.01353 | [-0.02037, -0.00631] | 1.000 |
| F1 | sog | ALL | M_TOPLINE | 1329 | 0.4823 | 0.5063 | 0.5263 | -0.00419 | [-0.00690, -0.00134] | -0.00860 | [-0.01420, -0.00334] | 1.000 |
| F1 | sog | ALL | M_SCORE | 1329 | 0.4823 | 0.5063 | 0.5294 | -0.00733 | [-0.01085, -0.00407] | -0.01511 | [-0.02212, -0.00809] | 1.000 |
| F1 | sog | ALL | M_FULL | 1329 | 0.4823 | 0.5063 | 0.5237 | -0.00622 | [-0.00988, -0.00248] | -0.01286 | [-0.02066, -0.00498] | 1.000 |
| F1 | sog | ALL | M_CREATIVE | 1329 | 0.4823 | 0.5063 | 0.5272 | -0.00504 | [-0.00842, -0.00189] | -0.01033 | [-0.01723, -0.00381] | 1.000 |
| F1 | points | 35_65 | M_CORE | 1239 | 0.4738 | 0.4664 | 0.5440 | -0.00975 | [-0.01696, -0.00325] | -0.02074 | [-0.03521, -0.00736] | 1.000 |
| F1 | points | 35_65 | M_DOG | 1239 | 0.4738 | 0.4664 | 0.5427 | -0.01021 | [-0.01713, -0.00362] | -0.02193 | [-0.03683, -0.00832] | 1.000 |
| F1 | points | 35_65 | M_TOPLINE | 1239 | 0.4738 | 0.4664 | 0.5418 | -0.00996 | [-0.01686, -0.00363] | -0.02121 | [-0.03601, -0.00833] | 1.000 |
| F1 | points | 35_65 | M_SCORE | 1239 | 0.4738 | 0.4664 | 0.5431 | -0.01135 | [-0.01924, -0.00404] | -0.02447 | [-0.04139, -0.00984] | 1.000 |
| F1 | points | 35_65 | M_FULL | 1239 | 0.4738 | 0.4664 | 0.5238 | -0.01071 | [-0.01769, -0.00390] | -0.02291 | [-0.03737, -0.00842] | 1.000 |
| F1 | points | 35_65 | M_CREATIVE | 1239 | 0.4738 | 0.4664 | 0.5447 | -0.01199 | [-0.01992, -0.00490] | -0.02564 | [-0.04135, -0.01102] | 1.000 |
| F1 | points | ALL | M_CORE | 1416 | 0.4831 | 0.4800 | 0.5570 | -0.00973 | [-0.01621, -0.00363] | -0.02113 | [-0.03460, -0.00807] | 1.000 |
| F1 | points | ALL | M_DOG | 1416 | 0.4831 | 0.4800 | 0.5558 | -0.01001 | [-0.01650, -0.00369] | -0.02188 | [-0.03664, -0.00891] | 1.000 |
| F1 | points | ALL | M_TOPLINE | 1416 | 0.4831 | 0.4800 | 0.5549 | -0.00977 | [-0.01634, -0.00384] | -0.02119 | [-0.03463, -0.00835] | 1.000 |
| F1 | points | ALL | M_SCORE | 1416 | 0.4831 | 0.4800 | 0.5564 | -0.01164 | [-0.01906, -0.00477] | -0.02556 | [-0.04142, -0.01064] | 1.000 |
| F1 | points | ALL | M_FULL | 1416 | 0.4831 | 0.4800 | 0.5370 | -0.01077 | [-0.01719, -0.00481] | -0.02334 | [-0.03803, -0.01005] | 1.000 |
| F1 | points | ALL | M_CREATIVE | 1416 | 0.4831 | 0.4800 | 0.5577 | -0.01155 | [-0.01855, -0.00494] | -0.02533 | [-0.03991, -0.01181] | 1.000 |
| F2 | sog | 35_65 | M_CORE | 1289 | 0.4779 | 0.4962 | 0.4701 | -0.00075 | [-0.00291, 0.00136] | -0.00156 | [-0.00631, 0.00265] | 1.000 |
| F2 | sog | 35_65 | M_DOG | 1289 | 0.4779 | 0.4962 | 0.4677 | -0.00165 | [-0.00437, 0.00111] | -0.00345 | [-0.00913, 0.00192] | 1.000 |
| F2 | sog | 35_65 | M_TOPLINE | 1289 | 0.4779 | 0.4962 | 0.4684 | -0.00138 | [-0.00394, 0.00121] | -0.00282 | [-0.00842, 0.00270] | 1.000 |
| F2 | sog | 35_65 | M_SCORE | 1289 | 0.4779 | 0.4962 | 0.4689 | -0.00019 | [-0.00247, 0.00219] | -0.00039 | [-0.00513, 0.00449] | 1.000 |
| F2 | sog | 35_65 | M_FULL | 1289 | 0.4779 | 0.4962 | 0.4507 | -0.00242 | [-0.00604, 0.00111] | -0.00507 | [-0.01248, 0.00201] | 1.000 |
| F2 | sog | 35_65 | M_CREATIVE | 1289 | 0.4779 | 0.4962 | 0.4640 | -0.00341 | [-0.00648, -0.00029] | -0.00702 | [-0.01305, -0.00073] | 1.000 |
| F2 | sog | ALL | M_CORE | 1401 | 0.4875 | 0.5060 | 0.4803 | -0.00071 | [-0.00279, 0.00149] | -0.00146 | [-0.00599, 0.00307] | 1.000 |
| F2 | sog | ALL | M_DOG | 1401 | 0.4875 | 0.5060 | 0.4777 | -0.00170 | [-0.00461, 0.00091] | -0.00354 | [-0.00919, 0.00201] | 1.000 |
| F2 | sog | ALL | M_TOPLINE | 1401 | 0.4875 | 0.5060 | 0.4783 | -0.00130 | [-0.00395, 0.00130] | -0.00267 | [-0.00815, 0.00281] | 1.000 |
| F2 | sog | ALL | M_SCORE | 1401 | 0.4875 | 0.5060 | 0.4790 | -0.00013 | [-0.00229, 0.00219] | -0.00026 | [-0.00511, 0.00449] | 1.000 |
| F2 | sog | ALL | M_FULL | 1401 | 0.4875 | 0.5060 | 0.4604 | -0.00223 | [-0.00585, 0.00116] | -0.00468 | [-0.01198, 0.00199] | 1.000 |
| F2 | sog | ALL | M_CREATIVE | 1401 | 0.4875 | 0.5060 | 0.4742 | -0.00362 | [-0.00686, -0.00056] | -0.00745 | [-0.01369, -0.00109] | 1.000 |
| F2 | points | 35_65 | M_CORE | 1262 | 0.4128 | 0.4617 | 0.4779 | -0.00377 | [-0.00656, -0.00112] | -0.00766 | [-0.01332, -0.00198] | 1.000 |
| F2 | points | 35_65 | M_DOG | 1262 | 0.4128 | 0.4617 | 0.4765 | -0.00554 | [-0.00875, -0.00244] | -0.01139 | [-0.01744, -0.00515] | 1.000 |
| F2 | points | 35_65 | M_TOPLINE | 1262 | 0.4128 | 0.4617 | 0.4717 | -0.00314 | [-0.00601, -0.00031] | -0.00629 | [-0.01221, -0.00010] | 1.000 |
| F2 | points | 35_65 | M_SCORE | 1262 | 0.4128 | 0.4617 | 0.4980 | -0.00728 | [-0.01168, -0.00309] | -0.01490 | [-0.02364, -0.00604] | 1.000 |
| F2 | points | 35_65 | M_FULL | 1262 | 0.4128 | 0.4617 | 0.4916 | -0.00697 | [-0.01165, -0.00210] | -0.01433 | [-0.02417, -0.00463] | 1.000 |
| F2 | points | 35_65 | M_CREATIVE | 1262 | 0.4128 | 0.4617 | 0.4749 | -0.00454 | [-0.00796, -0.00112] | -0.00933 | [-0.01623, -0.00236] | 1.000 |
| F2 | points | ALL | M_CORE | 1470 | 0.4293 | 0.4767 | 0.4915 | -0.00428 | [-0.00678, -0.00175] | -0.00887 | [-0.01392, -0.00338] | 1.000 |
| F2 | points | ALL | M_DOG | 1470 | 0.4293 | 0.4767 | 0.4905 | -0.00626 | [-0.00911, -0.00350] | -0.01309 | [-0.01911, -0.00739] | 1.000 |
| F2 | points | ALL | M_TOPLINE | 1470 | 0.4293 | 0.4767 | 0.4862 | -0.00371 | [-0.00630, -0.00100] | -0.00762 | [-0.01310, -0.00224] | 1.000 |
| F2 | points | ALL | M_SCORE | 1470 | 0.4293 | 0.4767 | 0.5124 | -0.00759 | [-0.01164, -0.00384] | -0.01592 | [-0.02455, -0.00789] | 1.000 |
| F2 | points | ALL | M_FULL | 1470 | 0.4293 | 0.4767 | 0.5068 | -0.00785 | [-0.01250, -0.00332] | -0.01663 | [-0.02690, -0.00717] | 1.000 |
| F2 | points | ALL | M_CREATIVE | 1470 | 0.4293 | 0.4767 | 0.4884 | -0.00465 | [-0.00765, -0.00178] | -0.00972 | [-0.01607, -0.00321] | 1.000 |

## 5. F3 Dec-2026 real Kalshi asks (KXNHLPTS proxy; SOG asks absent)

- KXNHLPTS thresholds: `{"topline_dog_score_index_p70": -0.049081, "topline_dog_score_index_med": -0.434089}`; band counts: `{"ALL": {"n_all_yes": 2060, "n_dates": 14}, "35_65": {"n_all_yes": 139, "n_dates": 14}}`.
- KXNHLSOG is absent from the F3 store; no SOG taker/maker EDGE claim is possible. KXNHLPTS results below are a real-ask proxy only.

| Band | Model | Arm | n | dates | hit | mean ask | mean fair | taker ROI ceil | ROI CI(gid) | dBrier | dBrier CI(gid) |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|
| 35_65 | M_CORE | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3751 | 0.0361 | [-0.1665, 0.2376] | -0.00488 | [-0.01462, 0.00404] |
| 35_65 | M_CORE | POS_EDGE | 1 | 1 | 1.0000 | 0.3700 | 0.3650 | 1.5641 | - | 0.04213 | - |
| 35_65 | M_CORE | TOP_EDGE_20 | 28 | 12 | 0.4286 | 0.3814 | 0.3746 | 0.0676 | [-0.4186, 0.6000] | -0.00113 | [-0.00535, 0.00405] |
| 35_65 | M_CORE | RULE_UND_DOG_TOPLINE | 20 | 11 | 0.3000 | 0.3860 | 0.3787 | -0.2611 | [-0.7382, 0.2942] | 0.01904 | [-0.01275, 0.04600] |
| 35_65 | M_CORE | RULE_SCORE_SURGE | 5 | 5 | 0.4000 | 0.3740 | 0.3680 | 0.0152 | [-1.0000, 0.9900] | 0.00655 | [-0.05056, 0.04365] |
| 35_65 | M_DOG | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3751 | 0.0361 | [-0.1613, 0.2469] | -0.00565 | [-0.01619, 0.00352] |
| 35_65 | M_DOG | POS_EDGE | 1 | 1 | 1.0000 | 0.3700 | 0.3650 | 1.5641 | - | 0.03625 | - |
| 35_65 | M_DOG | TOP_EDGE_20 | 28 | 11 | 0.3929 | 0.3814 | 0.3743 | -0.0214 | [-0.4980, 0.5459] | -0.00389 | [-0.00777, 0.00085] |
| 35_65 | M_DOG | RULE_UND_DOG_TOPLINE | 20 | 11 | 0.3000 | 0.3860 | 0.3787 | -0.2611 | [-0.7644, 0.3158] | 0.01496 | [-0.01719, 0.04274] |
| 35_65 | M_DOG | RULE_SCORE_SURGE | 5 | 5 | 0.4000 | 0.3740 | 0.3680 | 0.0152 | [-1.0000, 1.0202] | 0.00632 | [-0.05489, 0.04818] |
| 35_65 | M_TOPLINE | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3751 | 0.0361 | [-0.1565, 0.2268] | -0.00445 | [-0.01632, 0.00557] |
| 35_65 | M_TOPLINE | POS_EDGE | 2 | 2 | 0.5000 | 0.3600 | 0.3550 | 0.3158 | [-1.0000, 1.5641] | 0.01722 | [-0.01792, 0.05235] |
| 35_65 | M_TOPLINE | TOP_EDGE_20 | 28 | 10 | 0.5357 | 0.3825 | 0.3764 | 0.3310 | [-0.0777, 0.7559] | 0.00297 | [-0.00108, 0.00775] |
| 35_65 | M_TOPLINE | RULE_UND_DOG_TOPLINE | 20 | 11 | 0.3000 | 0.3860 | 0.3787 | -0.2611 | [-0.7506, 0.3022] | 0.01829 | [-0.02080, 0.05074] |
| 35_65 | M_TOPLINE | RULE_SCORE_SURGE | 5 | 5 | 0.4000 | 0.3740 | 0.3680 | 0.0152 | [-1.0000, 1.0202] | 0.00911 | [-0.06810, 0.05810] |
| 35_65 | M_SCORE | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3751 | 0.0361 | [-0.1459, 0.2401] | -0.00038 | [-0.00800, 0.00705] |
| 35_65 | M_SCORE | POS_EDGE | 28 | 11 | 0.4286 | 0.3832 | 0.3752 | 0.0629 | [-0.3935, 0.5540] | 0.00267 | [-0.01671, 0.02341] |
| 35_65 | M_SCORE | TOP_EDGE_20 | 28 | 11 | 0.4286 | 0.3832 | 0.3752 | 0.0629 | [-0.3926, 0.5717] | 0.00267 | [-0.01657, 0.02255] |
| 35_65 | M_SCORE | RULE_UND_DOG_TOPLINE | 20 | 11 | 0.3000 | 0.3860 | 0.3787 | -0.2611 | [-0.7344, 0.2971] | 0.01927 | [-0.00617, 0.04252] |
| 35_65 | M_SCORE | RULE_SCORE_SURGE | 5 | 5 | 0.4000 | 0.3740 | 0.3680 | 0.0152 | [-1.0000, 1.0202] | 0.01148 | [-0.02539, 0.04845] |
| 35_65 | M_FULL | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3751 | 0.0361 | [-0.1617, 0.2337] | -0.01879 | [-0.03862, -0.00072] |
| 35_65 | M_FULL | TOP_EDGE_20 | 28 | 11 | 0.3571 | 0.3761 | 0.3679 | -0.0983 | [-0.5540, 0.3876] | -0.00117 | [-0.01397, 0.01137] |
| 35_65 | M_FULL | RULE_UND_DOG_TOPLINE | 20 | 11 | 0.3000 | 0.3860 | 0.3787 | -0.2611 | [-0.7411, 0.3055] | 0.01375 | [-0.03457, 0.05803] |
| 35_65 | M_FULL | RULE_SCORE_SURGE | 5 | 5 | 0.4000 | 0.3740 | 0.3680 | 0.0152 | [-1.0000, 1.0202] | 0.00083 | [-0.09436, 0.07134] |
| 35_65 | M_CREATIVE | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3751 | 0.0361 | [-0.1626, 0.2320] | -0.00309 | [-0.01294, 0.00630] |
| 35_65 | M_CREATIVE | POS_EDGE | 2 | 2 | 0.5000 | 0.4250 | 0.4200 | 0.1236 | [-1.0000, 0.9608] | 0.00877 | [-0.02033, 0.03788] |
| 35_65 | M_CREATIVE | TOP_EDGE_20 | 28 | 10 | 0.3929 | 0.3843 | 0.3771 | -0.0283 | [-0.5050, 0.4841] | -0.00196 | [-0.00754, 0.00380] |
| 35_65 | M_CREATIVE | RULE_UND_DOG_TOPLINE | 20 | 11 | 0.3000 | 0.3860 | 0.3787 | -0.2611 | [-0.7516, 0.3072] | 0.01645 | [-0.02632, 0.05266] |
| 35_65 | M_CREATIVE | RULE_SCORE_SURGE | 5 | 5 | 0.4000 | 0.3740 | 0.3680 | 0.0152 | [-1.0000, 1.0202] | -0.01297 | [-0.07691, 0.04085] |
| ALL | M_CORE | ALL_YES | 2060 | 14 | 0.1864 | 0.2006 | 0.1922 | -0.1346 | [-0.2407, -0.0153] | -0.00156 | [-0.00382, 0.00066] |
| ALL | M_CORE | POS_EDGE | 13 | 7 | 0.3846 | 0.3608 | 0.3546 | 0.0142 | [-0.7717, 0.7804] | 0.00220 | [-0.02409, 0.02243] |
| ALL | M_CORE | TOP_EDGE_20 | 412 | 14 | 0.1699 | 0.1863 | 0.1794 | -0.1496 | [-0.3202, 0.0330] | -0.00038 | [-0.00163, 0.00078] |
| ALL | M_CORE | RULE_UND_DOG_TOPLINE | 530 | 14 | 0.1245 | 0.1848 | 0.1762 | -0.3752 | [-0.5516, -0.1868] | 0.00229 | [-0.00174, 0.00585] |
| ALL | M_CORE | RULE_SCORE_SURGE | 133 | 14 | 0.1278 | 0.1708 | 0.1627 | -0.3087 | [-0.6930, 0.1088] | 0.00231 | [-0.00417, 0.00787] |
| ALL | M_DOG | ALL_YES | 2060 | 14 | 0.1864 | 0.2006 | 0.1922 | -0.1346 | [-0.2426, -0.0183] | -0.00164 | [-0.00402, 0.00064] |
| ALL | M_DOG | POS_EDGE | 11 | 7 | 0.4545 | 0.3345 | 0.3282 | 0.2887 | [-0.5381, 1.2654] | 0.00700 | [-0.02041, 0.02854] |
| ALL | M_DOG | TOP_EDGE_20 | 412 | 14 | 0.1626 | 0.1754 | 0.1684 | -0.1368 | [-0.3326, 0.0566] | -0.00062 | [-0.00198, 0.00064] |
| ALL | M_DOG | RULE_UND_DOG_TOPLINE | 530 | 14 | 0.1245 | 0.1848 | 0.1762 | -0.3752 | [-0.5404, -0.1885] | 0.00243 | [-0.00188, 0.00651] |
| ALL | M_DOG | RULE_SCORE_SURGE | 133 | 14 | 0.1278 | 0.1708 | 0.1627 | -0.3087 | [-0.7025, 0.1201] | 0.00260 | [-0.00488, 0.00887] |
| ALL | M_TOPLINE | ALL_YES | 2060 | 14 | 0.1864 | 0.2006 | 0.1922 | -0.1346 | [-0.2434, -0.0176] | -0.00171 | [-0.00425, 0.00077] |
| ALL | M_TOPLINE | POS_EDGE | 9 | 7 | 0.3333 | 0.3111 | 0.3050 | 0.0135 | [-1.0000, 0.9110] | 0.00493 | [-0.02259, 0.03200] |
| ALL | M_TOPLINE | TOP_EDGE_20 | 412 | 14 | 0.1650 | 0.1789 | 0.1717 | -0.1417 | [-0.3034, 0.0305] | 0.00012 | [-0.00109, 0.00136] |
| ALL | M_TOPLINE | RULE_UND_DOG_TOPLINE | 530 | 14 | 0.1245 | 0.1848 | 0.1762 | -0.3752 | [-0.5474, -0.1916] | 0.00235 | [-0.00205, 0.00677] |
| ALL | M_TOPLINE | RULE_SCORE_SURGE | 133 | 14 | 0.1278 | 0.1708 | 0.1627 | -0.3087 | [-0.7065, 0.1445] | 0.00234 | [-0.00542, 0.00940] |
| ALL | M_SCORE | ALL_YES | 2060 | 14 | 0.1864 | 0.2006 | 0.1922 | -0.1346 | [-0.2472, -0.0190] | -0.00074 | [-0.00231, 0.00074] |
| ALL | M_SCORE | POS_EDGE | 95 | 13 | 0.3789 | 0.3533 | 0.3460 | 0.0164 | [-0.2530, 0.3119] | 0.00003 | [-0.00961, 0.00931] |
| ALL | M_SCORE | TOP_EDGE_20 | 412 | 14 | 0.2573 | 0.2555 | 0.2484 | -0.0526 | [-0.2230, 0.1386] | -0.00014 | [-0.00252, 0.00214] |
| ALL | M_SCORE | RULE_UND_DOG_TOPLINE | 530 | 14 | 0.1245 | 0.1848 | 0.1762 | -0.3752 | [-0.5419, -0.2025] | 0.00125 | [-0.00184, 0.00407] |
| ALL | M_SCORE | RULE_SCORE_SURGE | 133 | 14 | 0.1278 | 0.1708 | 0.1627 | -0.3087 | [-0.7202, 0.1314] | 0.00213 | [-0.00281, 0.00620] |
| ALL | M_FULL | ALL_YES | 2060 | 14 | 0.1864 | 0.2006 | 0.1922 | -0.1346 | [-0.2491, -0.0176] | -0.00477 | [-0.00890, -0.00110] |
| ALL | M_FULL | POS_EDGE | 1 | 1 | 0.0000 | 0.1100 | 0.1050 | -1.0000 | - | -0.01336 | - |
| ALL | M_FULL | TOP_EDGE_20 | 412 | 14 | 0.1189 | 0.1211 | 0.1129 | -0.1011 | [-0.3610, 0.2145] | -0.00144 | [-0.00344, 0.00044] |
| ALL | M_FULL | RULE_UND_DOG_TOPLINE | 530 | 14 | 0.1245 | 0.1848 | 0.1762 | -0.3752 | [-0.5536, -0.1921] | 0.00273 | [-0.00326, 0.00856] |
| ALL | M_FULL | RULE_SCORE_SURGE | 133 | 14 | 0.1278 | 0.1708 | 0.1627 | -0.3087 | [-0.7087, 0.1419] | 0.00227 | [-0.00839, 0.01206] |
| ALL | M_CREATIVE | ALL_YES | 2060 | 14 | 0.1864 | 0.2006 | 0.1922 | -0.1346 | [-0.2450, -0.0147] | -0.00128 | [-0.00357, 0.00097] |
| ALL | M_CREATIVE | POS_EDGE | 18 | 7 | 0.3333 | 0.3717 | 0.3653 | -0.1453 | [-0.6273, 0.4867] | -0.00180 | [-0.01995, 0.01758] |
| ALL | M_CREATIVE | TOP_EDGE_20 | 412 | 14 | 0.1869 | 0.1923 | 0.1854 | -0.0923 | [-0.2757, 0.1203] | -0.00067 | [-0.00200, 0.00073] |
| ALL | M_CREATIVE | RULE_UND_DOG_TOPLINE | 530 | 14 | 0.1245 | 0.1848 | 0.1762 | -0.3752 | [-0.5410, -0.1910] | 0.00269 | [-0.00231, 0.00729] |
| ALL | M_CREATIVE | RULE_SCORE_SURGE | 133 | 14 | 0.1278 | 0.1708 | 0.1627 | -0.3087 | [-0.7053, 0.1325] | 0.00252 | [-0.00513, 0.00937] |

## 6. Fill-conditional maker simulation (`shadow_sim.parquet` — diagnostic)

- Source `fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` offloaded/not opened): NHL KXNHLPTS YES rows=282, tickers=282, gids=33, ET dates=6; too_short_15d=**True**. Panel overlap rows=282.
- Fill rule: strict `min_side_ask_pretip <= L`; maker fee `ceil(0.0175*p*(1-p)*100)/100`; `E[y | fill]` and adverse selection priced.

| Band | Posting | Arm | n | n_fill | fill rate | y_all | y_fill | AS vs all | AS CI(gid) | maker ROI fill ceil | ROI CI(gid) |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|
| 35_65 | bid | ALL_YES | 33 | 4 | 0.121 | 0.4545 | 0.0000 | -0.4545 | [-0.6129, -0.3007] | - | - |
| 35_65 | bid | RULE_UND_DOG_TOPLINE | 8 | 3 | 0.375 | 0.2500 | 0.0000 | -0.2500 | [-0.5714, 0.0000] | - | - |
| 35_65 | bid | RULE_SCORE_SURGE | 3 | 1 | 0.333 | 0.6667 | 0.0000 | -0.6667 | [-0.6667, 0.0000] | - | - |
| 35_65 | bid1c | ALL_YES | 33 | 11 | 0.333 | 0.4545 | 0.2727 | -0.1818 | [-0.4135, 0.0606] | -0.3007 | [-1.0000, 0.5039] |
| 35_65 | bid1c | RULE_UND_DOG_TOPLINE | 8 | 4 | 0.500 | 0.2500 | 0.0000 | -0.2500 | [-0.5714, 0.0000] | - | - |
| 35_65 | bid1c | RULE_SCORE_SURGE | 3 | 1 | 0.333 | 0.6667 | 0.0000 | -0.6667 | [-0.6667, 0.0000] | - | - |
| ALL | bid | ALL_YES | 282 | 59 | 0.209 | 0.2305 | 0.1017 | -0.1288 | [-0.2145, -0.0328] | -0.5448 | [-0.8234, -0.1314] |
| ALL | bid | RULE_UND_DOG_TOPLINE | 71 | 14 | 0.197 | 0.2535 | 0.0714 | -0.1821 | [-0.3391, -0.0150] | -0.6743 | [-1.0000, 0.0528] |
| ALL | bid | RULE_SCORE_SURGE | 12 | 3 | 0.250 | 0.4167 | 0.3333 | -0.0833 | [-0.5833, 0.5833] | - | - |
| ALL | bid1c | ALL_YES | 282 | 105 | 0.372 | 0.2305 | 0.1714 | -0.0591 | [-0.1253, 0.0106] | -0.2376 | [-0.5692, 0.1196] |
| ALL | bid1c | RULE_UND_DOG_TOPLINE | 71 | 25 | 0.352 | 0.2535 | 0.1600 | -0.0935 | [-0.2299, 0.0525] | -0.2933 | [-0.8189, 0.3769] |
| ALL | bid1c | RULE_SCORE_SURGE | 12 | 3 | 0.250 | 0.4167 | 0.3333 | -0.0833 | [-0.5833, 0.5833] | - | - |

## 7. Multiplicity, gates & verdict

- Formal tests=328, BH q<=0.05 (gid)=39, BH q<=0.05 (date)=40, Holm<=0.05 (gid)=0, Holm<=0.05 (date)=0; B=2000 gid/ET-date clustered; families={"FBQ557_HIST_CORR": 72, "FBQ557_HIST_DBRIER": 48, "FBQ557_HIST_DLL": 48, "FBQ557_F3_TAKER_ROI": 44, "FBQ557_F3_DBRIER": 44, "FBQ557_F3_DLL": 44, "FBQ557_F3_CORR": 17, "FBQ557_F3_MAKER_ROI": 5, "FBQ557_HIST_MECH": 4, "FBQ557_F3_MAKER_AS": 2}.
- **EDGE gate -> FAIL**: requires F1 & F2 OOS beat B1_market_close (Brier+log-loss, clustered CI, BH q<=0.05) AND positive net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET dates Dec-2026 F3. F3 SOG real Kalshi asks are absent, so edge_hits=0; global F3 coverage gate=True.
- **DEPLOYABLE FIX gate -> FAIL**: strictly beats B1_market_close on F1 & F2 OOS Brier/log-loss or fill-conditional AS reduction with BH q<=0.05; deployable_hits=0, maker_as_hits=0.
- **Verdict: NO EDGE**.

## 8. Frozen evaluator + blind recompute

- Primary row variant: `FBQ557_PRIMARY_F3_KXNHLPTS_35_65` (139 rows, 14 dates) — KXNHLPTS proxy.
- frozen_evaluator: `{"n": 139, "n_priced": 139, "hit_rate": 0.417266, "roi_pre_fee": 0.099717, "roi_post_fee": 0.048355, "p_value_roi_post_fee_le0": 0.317841, "brier_model": 0.265439, "brier_market": 0.24597, "brier_skill_vs_market": -0.079152, "log_loss": 0.734021}`
- blind_recompute: `{"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 139, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-21)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 139, "claimed": 139.0, "units": "count", "recomputed": 139, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.417266, "claimed": 0.417266, "units": "fraction", "recomputed": 0.417266, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": 0.048355, "claimed": 0.048355, "units": "fraction", "recomputed": 0.048355, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_model", "metric": "brier_model", "claimed_raw": 0.265439, "claimed": 0.265439, "units": "fraction", "recomputed": 0.265439, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recogni`
- Temp prediction CSV/JSON files were deleted after the checks; no intermediate prediction dumps remain.

## 9. Artifacts & guardrails

- Script: `research/freebuff_runs/fbq557_nhl_score_effects_trailing_team_shot_surge_sog_copula.py`; metrics JSON: `research/freebuff_runs/fbq557_nhl_score_effects_trailing_team_shot_surge_sog_copula.json`; report MD: `research/freebuff_runs/fbq557_nhl_score_effects_trailing_team_shot_surge_sog_copula.md`; 5-line summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.
- Guardrails: zero `translated_main_fair` rows; ET `slate_date` joins everywhere; Nov 28-29 excluded; full Dec-2026 F3 coverage audited from quote_time_log + results.jsonl; maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask<=L, 6 ET dates -> diagnostic only); `data/odds_hist.db` opened ?mode=ro audit only (zero writes); no master.db/pm.db/snapshots.db/-wal/-shm; no live wiring, bets, APIs, secrets, or git push.
