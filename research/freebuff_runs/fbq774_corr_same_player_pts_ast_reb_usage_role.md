# FBQ-774: Same-player cross-stat dependence by usage role (PTS, AST, REB)

- Generated: 2026-12-27T01:55:43.748522+00:00
- Verdict: **NO EDGE**; EDGE=False; DEPLOYABLE_FIX=False
- Strongest counterargument first: once prior minutes are controlled, role-conditional residual dependence is small and may be noise; role splits could overfit and lose to the pooled copula and to real-vig consensus/Kalshi mid baselines, and no real same-player combo asks exist locally.
- Scope: research only; read-only derived inputs and read-only SQLite `odds_hist.db?mode=ro`; no bets/APIs/live wiring/DB writes; no tracked report overwritten.

## Guardrails and coverage audit
- `translated_main_fair` rows audited=550890, used=0; real-vig `consensus_main` YES rows=56073 (all sides=112146), fair==ask rate=0.000; seasons={'2024-25': 38290, '2023-24': 37728, '2025-26': 36128}.
- Box panel: played rows=87804 by season={'2025-26': 26173, '2024-25': 26026, '2023-24': 25975, '2026-27': 9630}; rows with prior_n>=3=85243; role shares prior>=3={'other': 0.619, 'big': 0.1657, 'creator': 0.1379, 'scorer': 0.0773}.
- Historical same-player cross-stat pairs: rows=53765, games=1264, dates=465, by_pair={'pts_reb': 18524, 'pts_ast': 17651, 'ast_reb': 17590}.
- F3 coverage: quote_files=538, quote_total_rows=3106890, settled ET dates Dec-2026=20, valid settled ticker-sides=28931, multi-date gate (>=15 dates & >=23k sides)=True.
- F3 matched main panel: marg rows=3888, games=104, dates=16, by_stat={'pts': 1372, 'reb': 1333, 'ast': 1183}; pairs=3693 by_pair={'pts_reb': 1333, 'pts_ast': 1183, 'ast_reb': 1177}; result agreement rate=0.9997; ET slate_date from game_start_utc->America/New_York; Nov28-29/DNP/push excluded.
- Odds inputs audit: `{"odds_api_nba_files": 3195, "odds_api_nba_market_rows": {"alternate_spreads": 1294603, "alternate_totals": 1520181, "nan": 15, "player_assists": 22801, "player_assists_alternate": 44879, "player_points": 46711, "player_points_alternate": 117976, "player_rebounds": 30724, "player_rebounds_alternate": 72273, "player_threes": 22282, "player_threes_alternate": 39574}, "odds_hist_books_nba": 13, "odds_hist_events_nba": 3632, "odds_hist_markets_nba": 4, "odds_hist_mode": "ro", "odds_hist_prop_lines_nba": 480392}`.

## Role definition and dependence estimates
- Strictly prior role label from box scores with rolling last-10 mean shifted before target game:
  - `creator`: prior10 assist share >= 0.18.
  - `big`: not creator and (prior position C or prior10 rebound share >= 0.17).
  - `scorer` (off-ball scorer): not creator/big and prior10 usage share >= 0.14.
  - `other`: remainder.
- Marginals: NB2 regression on strictly prior box features (full: minutes, usage/assist/rebound shares, rates, starter, position, role dummies; minutes-only comparator: log prior minutes only). Dependence: Gaussian copula on NB2 PIT normal scores; rho pooled vs role-conditional fitted on training seasons only (zero refit for F3).
- F1 (`['2023-24']` -> `2024-25`): NB2 dispersion r={"pts": 2.91, "reb": 7.33, "ast": 6.97}; raw pair corr={"pts_ast": 0.499, "pts_reb": 0.455, "ast_reb": 0.28}; full pooled pair rho={"pts_ast": 0.414, "pts_reb": 0.263, "ast_reb": 0.269}; role pair rho={"creator": {"pts_ast": 0.183, "pts_reb": 0.25, "ast_reb": 0.203}, "big": {"pts_ast": 0.212, "pts_reb": 0.49, "ast_reb": 0.251}, "scorer": {"pts_ast": 0.177, "pts_reb": 0.282, "ast_reb": 0.149}, "other": {"pts_ast": 0.29, "pts_reb": 0.428, "ast_reb": 0.297}}.
- F2 (`['2023-24', '2024-25']` -> `2025-26`): NB2 dispersion r={"pts": 2.82, "reb": 7.04, "ast": 6.95}; raw pair corr={"pts_ast": 0.495, "pts_reb": 0.442, "ast_reb": 0.28}; full pooled pair rho={"pts_ast": 0.41, "pts_reb": 0.271, "ast_reb": 0.277}; role pair rho={"creator": {"pts_ast": 0.178, "pts_reb": 0.234, "ast_reb": 0.209}, "big": {"pts_ast": 0.219, "pts_reb": 0.476, "ast_reb": 0.259}, "scorer": {"pts_ast": 0.153, "pts_reb": 0.262, "ast_reb": 0.144}, "other": {"pts_ast": 0.303, "pts_reb": 0.43, "ast_reb": 0.307}}.
- F3 (`['2023-24', '2024-25', '2025-26']` -> `2026-27`): NB2 dispersion r={"pts": 2.81, "reb": 6.98, "ast": 6.79}; raw pair corr={"pts_ast": 0.487, "pts_reb": 0.436, "ast_reb": 0.279}; full pooled pair rho={"pts_ast": 0.407, "pts_reb": 0.277, "ast_reb": 0.281}; role pair rho={"creator": {"pts_ast": 0.176, "pts_reb": 0.233, "ast_reb": 0.213}, "big": {"pts_ast": 0.228, "pts_reb": 0.477, "ast_reb": 0.262}, "scorer": {"pts_ast": 0.15, "pts_reb": 0.25, "ast_reb": 0.152}, "other": {"pts_ast": 0.31, "pts_reb": 0.426, "ast_reb": 0.31}}.

## OOS pair probability evaluation (F1/F2 baseline B1_market_close=real-vig consensus_main product; F3 baseline=Kalshi mid product)
Candidate is `M_MKT_ROLE` (market marginals + role-conditional residual copula); `M_FULL_ROLE` uses fitted NB2 margins; deltas are base minus model (positive = model better).
| fold | pair | model | n | hit_YY | Brier YY base | Brier YY model | dBrier | CI_gid dBrier | CI_date dBrier | joint LL base | joint LL model | dLL |
|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| F1 | pts_ast | M_MKT_POOL | 6220 | 0.249 | 0.18575 | 0.19005 | -0.00429 | [-0.00574, -0.00296] | [-0.00569, -0.00298] | 1.37394 | 1.39350 | -0.01956 |
| F1 | pts_ast | M_MKT_ROLE | 6220 | 0.249 | 0.18575 | 0.18713 | -0.00138 | [-0.00218, -0.00061] | [-0.00214, -0.00056] | 1.37394 | 1.37547 | -0.00152 |
| F1 | pts_ast | M_FULL_POOL | 6220 | 0.249 | 0.18575 | 0.19451 | -0.00876 | [-0.01071, -0.00673] | [-0.01098, -0.00675] | 1.37394 | 1.46376 | -0.08982 |
| F1 | pts_ast | M_FULL_ROLE | 6220 | 0.249 | 0.18575 | 0.19398 | -0.00823 | [-0.01046, -0.00635] | [-0.01021, -0.00609] | 1.37394 | 1.44615 | -0.07221 |
| F1 | pts_ast | M_MIN_POOL | 6220 | 0.249 | 0.18575 | 0.20583 | -0.02008 | [-0.02371, -0.01698] | [-0.02317, -0.01652] | 1.37394 | 1.54415 | -0.17021 |
| F1 | pts_ast | M_MIN_ROLE | 6220 | 0.249 | 0.18575 | 0.20547 | -0.01972 | [-0.02306, -0.01648] | [-0.02306, -0.01630] | 1.37394 | 1.53386 | -0.15992 |
| F1 | pts_reb | M_MKT_POOL | 6370 | 0.271 | 0.19723 | 0.19703 | 0.00021 | [-0.00062, 0.00106] | [-0.00061, 0.00107] | 1.37704 | 1.36580 | 0.01123 |
| F1 | pts_reb | M_MKT_ROLE | 6370 | 0.271 | 0.19723 | 0.19835 | -0.00112 | [-0.00241, 0.00019] | [-0.00246, 0.00025] | 1.37704 | 1.37130 | 0.00574 |
| F1 | pts_reb | M_FULL_POOL | 6370 | 0.271 | 0.19723 | 0.20799 | -0.01076 | [-0.01261, -0.00870] | [-0.01264, -0.00898] | 1.37704 | 1.43765 | -0.06061 |
| F1 | pts_reb | M_FULL_ROLE | 6370 | 0.271 | 0.19723 | 0.20690 | -0.00967 | [-0.01165, -0.00765] | [-0.01160, -0.00781] | 1.37704 | 1.44040 | -0.06336 |
| F1 | pts_reb | M_MIN_POOL | 6370 | 0.271 | 0.19723 | 0.22111 | -0.02388 | [-0.02700, -0.02077] | [-0.02674, -0.02120] | 1.37704 | 1.56380 | -0.18677 |
| F1 | pts_reb | M_MIN_ROLE | 6370 | 0.271 | 0.19723 | 0.22123 | -0.02399 | [-0.02698, -0.02092] | [-0.02674, -0.02128] | 1.37704 | 1.56960 | -0.19256 |
| F1 | ast_reb | M_MKT_POOL | 6187 | 0.259 | 0.19057 | 0.19124 | -0.00067 | [-0.00151, 0.00011] | [-0.00152, 0.00022] | 1.36804 | 1.36449 | 0.00355 |
| F1 | ast_reb | M_MKT_ROLE | 6187 | 0.259 | 0.19057 | 0.19125 | -0.00068 | [-0.00151, 0.00010] | [-0.00158, 0.00017] | 1.36804 | 1.36447 | 0.00357 |
| F1 | ast_reb | M_FULL_POOL | 6187 | 0.259 | 0.19057 | 0.19937 | -0.00880 | [-0.01100, -0.00667] | [-0.01071, -0.00682] | 1.36804 | 1.43477 | -0.06673 |
| F1 | ast_reb | M_FULL_ROLE | 6187 | 0.259 | 0.19057 | 0.19939 | -0.00882 | [-0.01083, -0.00683] | [-0.01072, -0.00684] | 1.36804 | 1.43504 | -0.06700 |
| F1 | ast_reb | M_MIN_POOL | 6187 | 0.259 | 0.19057 | 0.21419 | -0.02362 | [-0.02688, -0.02026] | [-0.02679, -0.02028] | 1.36804 | 1.59743 | -0.22940 |
| F1 | ast_reb | M_MIN_ROLE | 6187 | 0.259 | 0.19057 | 0.21450 | -0.02392 | [-0.02728, -0.02042] | [-0.02716, -0.02066] | 1.36804 | 1.60040 | -0.23236 |
| F2 | pts_ast | M_MKT_POOL | 5622 | 0.254 | 0.18835 | 0.19183 | -0.00348 | [-0.00487, -0.00189] | [-0.00506, -0.00185] | 1.37451 | 1.38848 | -0.01398 |
| F2 | pts_ast | M_MKT_ROLE | 5622 | 0.254 | 0.18835 | 0.18955 | -0.00120 | [-0.00208, -0.00029] | [-0.00212, -0.00026] | 1.37451 | 1.37373 | 0.00078 |
| F2 | pts_ast | M_FULL_POOL | 5622 | 0.254 | 0.18835 | 0.19644 | -0.00809 | [-0.01040, -0.00590] | [-0.01032, -0.00603] | 1.37451 | 1.45637 | -0.08187 |
| F2 | pts_ast | M_FULL_ROLE | 5622 | 0.254 | 0.18835 | 0.19695 | -0.00860 | [-0.01089, -0.00643] | [-0.01085, -0.00633] | 1.37451 | 1.44078 | -0.06628 |
| F2 | pts_ast | M_MIN_POOL | 5622 | 0.254 | 0.18835 | 0.20907 | -0.02072 | [-0.02394, -0.01743] | [-0.02399, -0.01763] | 1.37451 | 1.56014 | -0.18563 |
| F2 | pts_ast | M_MIN_ROLE | 5622 | 0.254 | 0.18835 | 0.20997 | -0.02162 | [-0.02498, -0.01840] | [-0.02507, -0.01822] | 1.37451 | 1.55186 | -0.17735 |
| F2 | pts_reb | M_MKT_POOL | 6105 | 0.271 | 0.19732 | 0.19711 | 0.00021 | [-0.00065, 0.00108] | [-0.00067, 0.00110] | 1.37861 | 1.36728 | 0.01133 |
| F2 | pts_reb | M_MKT_ROLE | 6105 | 0.271 | 0.19732 | 0.19841 | -0.00109 | [-0.00244, 0.00017] | [-0.00242, 0.00023] | 1.37861 | 1.37215 | 0.00646 |
| F2 | pts_reb | M_FULL_POOL | 6105 | 0.271 | 0.19732 | 0.20577 | -0.00846 | [-0.01071, -0.00630] | [-0.01041, -0.00652] | 1.37861 | 1.43202 | -0.05341 |
| F2 | pts_reb | M_FULL_ROLE | 6105 | 0.271 | 0.19732 | 0.20499 | -0.00768 | [-0.00990, -0.00556] | [-0.00952, -0.00580] | 1.37861 | 1.43588 | -0.05727 |
| F2 | pts_reb | M_MIN_POOL | 6105 | 0.271 | 0.19732 | 0.21686 | -0.01954 | [-0.02235, -0.01640] | [-0.02214, -0.01675] | 1.37861 | 1.55142 | -0.17281 |
| F2 | pts_reb | M_MIN_ROLE | 6105 | 0.271 | 0.19732 | 0.21710 | -0.01979 | [-0.02261, -0.01698] | [-0.02310, -0.01702] | 1.37861 | 1.55484 | -0.17623 |
| F2 | ast_reb | M_MKT_POOL | 5586 | 0.258 | 0.18937 | 0.19016 | -0.00079 | [-0.00163, 0.00013] | [-0.00178, 0.00016] | 1.36874 | 1.36448 | 0.00425 |
| F2 | ast_reb | M_MKT_ROLE | 5586 | 0.258 | 0.18937 | 0.19017 | -0.00080 | [-0.00160, 0.00001] | [-0.00163, 0.00005] | 1.36874 | 1.36463 | 0.00410 |
| F2 | ast_reb | M_FULL_POOL | 5586 | 0.258 | 0.18937 | 0.19745 | -0.00807 | [-0.01022, -0.00580] | [-0.01042, -0.00568] | 1.36874 | 1.43066 | -0.06193 |
| F2 | ast_reb | M_FULL_ROLE | 5586 | 0.258 | 0.18937 | 0.19755 | -0.00817 | [-0.01040, -0.00591] | [-0.01072, -0.00598] | 1.36874 | 1.43068 | -0.06194 |
| F2 | ast_reb | M_MIN_POOL | 5586 | 0.258 | 0.18937 | 0.20941 | -0.02004 | [-0.02331, -0.01694] | [-0.02365, -0.01635] | 1.36874 | 1.59181 | -0.22308 |
| F2 | ast_reb | M_MIN_ROLE | 5586 | 0.258 | 0.18937 | 0.20973 | -0.02036 | [-0.02373, -0.01732] | [-0.02390, -0.01677] | 1.36874 | 1.59503 | -0.22630 |
| F3 | pts_ast | M_MKT_POOL | 1183 | 0.169 | 0.11092 | 0.11146 | -0.00054 | [-0.00203, 0.00110] | [-0.00158, 0.00080] | 1.05061 | 1.06294 | -0.01232 |
| F3 | pts_ast | M_MKT_ROLE | 1183 | 0.169 | 0.11092 | 0.11073 | 0.00019 | [-0.00073, 0.00111] | [-0.00055, 0.00104] | 1.05061 | 1.05235 | -0.00173 |
| F3 | pts_ast | M_FULL_POOL | 1183 | 0.169 | 0.11092 | 0.11787 | -0.00696 | [-0.00974, -0.00400] | [-0.01008, -0.00420] | 1.05061 | 1.11795 | -0.06733 |
| F3 | pts_ast | M_FULL_ROLE | 1183 | 0.169 | 0.11092 | 0.11755 | -0.00664 | [-0.00971, -0.00360] | [-0.01003, -0.00343] | 1.05061 | 1.10743 | -0.05681 |
| F3 | pts_ast | M_MIN_POOL | 1183 | 0.169 | 0.11092 | 0.13460 | -0.02368 | [-0.02986, -0.01681] | [-0.02850, -0.01921] | 1.05061 | 1.25289 | -0.20228 |
| F3 | pts_ast | M_MIN_ROLE | 1183 | 0.169 | 0.11092 | 0.13477 | -0.02385 | [-0.03091, -0.01652] | [-0.02905, -0.01963] | 1.05061 | 1.24473 | -0.19411 |
| F3 | pts_reb | M_MKT_POOL | 1333 | 0.217 | 0.14431 | 0.14408 | 0.00023 | [-0.00096, 0.00141] | [-0.00100, 0.00187] | 1.11468 | 1.10278 | 0.01190 |
| F3 | pts_reb | M_MKT_ROLE | 1333 | 0.217 | 0.14431 | 0.14405 | 0.00026 | [-0.00140, 0.00202] | [-0.00153, 0.00244] | 1.11468 | 1.10268 | 0.01200 |
| F3 | pts_reb | M_FULL_POOL | 1333 | 0.217 | 0.14431 | 0.14860 | -0.00429 | [-0.00721, -0.00129] | [-0.00792, -0.00136] | 1.11468 | 1.15639 | -0.04171 |
| F3 | pts_reb | M_FULL_ROLE | 1333 | 0.217 | 0.14431 | 0.14808 | -0.00377 | [-0.00669, -0.00067] | [-0.00727, -0.00089] | 1.11468 | 1.15687 | -0.04219 |
| F3 | pts_reb | M_MIN_POOL | 1333 | 0.217 | 0.14431 | 0.16060 | -0.01629 | [-0.02144, -0.01083] | [-0.02226, -0.01231] | 1.11468 | 1.30098 | -0.18630 |
| F3 | pts_reb | M_MIN_ROLE | 1333 | 0.217 | 0.14431 | 0.16047 | -0.01616 | [-0.02154, -0.01076] | [-0.02210, -0.01229] | 1.11468 | 1.30320 | -0.18852 |
| F3 | ast_reb | M_MKT_POOL | 1177 | 0.167 | 0.11408 | 0.11460 | -0.00052 | [-0.00170, 0.00063] | [-0.00122, 0.00032] | 1.05849 | 1.06263 | -0.00415 |
| F3 | ast_reb | M_MKT_ROLE | 1177 | 0.167 | 0.11408 | 0.11433 | -0.00025 | [-0.00119, 0.00075] | [-0.00088, 0.00044] | 1.05849 | 1.06125 | -0.00276 |
| F3 | ast_reb | M_FULL_POOL | 1177 | 0.167 | 0.11408 | 0.12056 | -0.00649 | [-0.00939, -0.00365] | [-0.00924, -0.00421] | 1.05849 | 1.11633 | -0.05785 |
| F3 | ast_reb | M_FULL_ROLE | 1177 | 0.167 | 0.11408 | 0.12028 | -0.00620 | [-0.00909, -0.00349] | [-0.00898, -0.00397] | 1.05849 | 1.11484 | -0.05636 |
| F3 | ast_reb | M_MIN_POOL | 1177 | 0.167 | 0.11408 | 0.13458 | -0.02051 | [-0.02706, -0.01442] | [-0.02546, -0.01431] | 1.05849 | 1.30902 | -0.25053 |
| F3 | ast_reb | M_MIN_ROLE | 1177 | 0.167 | 0.11408 | 0.13480 | -0.02073 | [-0.02722, -0.01426] | [-0.02572, -0.01479] | 1.05849 | 1.31082 | -0.25234 |

### Hypothesis H1: role-conditional vs role-pooled copula (base=M_MKT_POOL, positive delta = role better)
| fold | pair | metric | n | delta | CI_gid | CI_date | p | q_bh |
|---|---|---|---:|---:|---|---|---:|---:|
| F1 | pts_ast | brier_yy | 6220 | 0.00292 | [0.00232, 0.00350] | [0.00232, 0.00349] | 0.0010 | 0.0040 |
| F1 | pts_ast | logloss_cell | 6220 | 0.01804 | [0.01479, 0.02116] | [0.01474, 0.02110] | 0.0010 | 0.0040 |
| F1 | pts_reb | brier_yy | 6370 | -0.00132 | [-0.00187, -0.00077] | [-0.00184, -0.00078] | 1.0000 | 1.0000 |
| F1 | pts_reb | logloss_cell | 6370 | -0.00549 | [-0.00821, -0.00281] | [-0.00829, -0.00253] | 1.0000 | 1.0000 |
| F1 | ast_reb | brier_yy | 6187 | -0.00001 | [-0.00020, 0.00018] | [-0.00022, 0.00020] | 0.5584 | 1.0000 |
| F1 | ast_reb | logloss_cell | 6187 | 0.00002 | [-0.00082, 0.00085] | [-0.00087, 0.00085] | 0.5105 | 0.9596 |
| F2 | pts_ast | brier_yy | 5622 | 0.00228 | [0.00158, 0.00296] | [0.00154, 0.00303] | 0.0010 | 0.0040 |
| F2 | pts_ast | logloss_cell | 5622 | 0.01476 | [0.01152, 0.01795] | [0.01165, 0.01801] | 0.0010 | 0.0040 |
| F2 | pts_reb | brier_yy | 6105 | -0.00130 | [-0.00182, -0.00078] | [-0.00190, -0.00076] | 1.0000 | 1.0000 |
| F2 | pts_reb | logloss_cell | 6105 | -0.00487 | [-0.00747, -0.00229] | [-0.00733, -0.00227] | 1.0000 | 1.0000 |
| F2 | ast_reb | brier_yy | 5586 | -0.00001 | [-0.00024, 0.00021] | [-0.00024, 0.00021] | 0.5544 | 1.0000 |
| F2 | ast_reb | logloss_cell | 5586 | -0.00015 | [-0.00121, 0.00098] | [-0.00122, 0.00091] | 0.6074 | 1.0000 |
| F3 | pts_ast | brier_yy | 1183 | 0.00073 | [0.00007, 0.00143] | [0.00018, 0.00117] | 0.0170 | 0.0463 |
| F3 | pts_ast | logloss_cell | 1183 | 0.01059 | [0.00470, 0.01625] | [0.00513, 0.01600] | 0.0010 | 0.0040 |
| F3 | pts_reb | brier_yy | 1333 | 0.00003 | [-0.00061, 0.00069] | [-0.00057, 0.00077] | 0.4975 | 0.9472 |
| F3 | pts_reb | logloss_cell | 1333 | 0.00010 | [-0.00406, 0.00424] | [-0.00391, 0.00358] | 0.4895 | 0.9380 |
| F3 | ast_reb | brier_yy | 1177 | 0.00027 | [0.00004, 0.00051] | [-0.00000, 0.00056] | 0.0270 | 0.0673 |
| F3 | ast_reb | logloss_cell | 1177 | 0.00138 | [-0.00092, 0.00355] | [-0.00167, 0.00418] | 0.1858 | 0.4245 |
- H1 conclusion: role-conditional residual rho has patterned structure (bigs ~0.48 PTS-REB vs scorers ~0.25-0.28; creators ~0.18 and scorers ~0.15-0.18 PTS-AST vs other ~0.29-0.31), and role splits beat pooled significantly for PTS-AST in all three folds (passing both CI lower>0 and BH q<=0.05 = 6/18 cells, all PTS-AST: dBrier +0.00073 to +0.00292, dLL +0.0106 to +0.0180), but role loses to pooled for PTS-REB (delta negative, q=1) and is neutral for AST-REB; thus H1 is only partial and role-conditional dependence does not uniformly beat pooled. Counterargument (minutes explain role effect) is only partly supported: NB2 margins control prior minutes and residual dependence remains, yet role splits help only PTS-AST and fail the dual-baseline market gate.

## Combo-stat PMF rung calibration (PR=PTS+REB, PA=PTS+AST, RA=REB+AST, PRA=PTS+REB+AST)
- Real-vig combo (PRA/PR/PA/RA) quoted lines: 0 rows in local `fs_parlay_legs`/`odds_hist.db`/Kalshi single-series quote archive (Kalshi has single-stat prop series only). Combo rung calibration is therefore evaluated on held-out box-score outcomes; no real-vig combo-line calibration is available and no combo-line ROI is claimed.
- `M_FULL_ROLE` is the candidate; `M_FULL_POOL`, `M_MIN_POOL` (minutes-only margins) and `M_INDEP` (naive pA*pB independent comparator, not a pricing baseline) are comparators. Rung grids are training-season combo quantiles (50/75/90/95%).
- Combo calibration conclusion: role-conditional joint model beats the minutes-only joint model in 24 cells (BH<=0.05), beats pooled in 19 cells (mostly logloss), and beats naive independence on logloss in 3 cells while independence is marginally better on Brier for some rungs (calibration-shape tradeoff). Dependence clearly matters for PRA/PR/PA/RA PMFs (minutes-only is much worse), but no real-vig combo quotes exist to validate against market and the dual-baseline gate cannot pass.
| fold | combo | model | n | n_rungs | Brier | logloss | mean_pred | mean_obs |
|---|---|---|---:|---:|---:|---:|---:|---:|
| F1 | PR | M_FULL_ROLE | 2500 | 4 | 0.09553 | 0.30792 | 0.2126 | 0.2234 |
| F1 | PR | M_FULL_POOL | 2500 | 4 | 0.09568 | 0.30929 | 0.2120 | 0.2234 |
| F1 | PR | M_MIN_POOL | 2500 | 4 | 0.10915 | 0.35182 | 0.2235 | 0.2234 |
| F1 | PR | M_INDEP | 2500 | 4 | 0.09501 | 0.31260 | 0.2085 | 0.2234 |
| F1 | PA | M_FULL_ROLE | 2500 | 4 | 0.08994 | 0.29201 | 0.2145 | 0.2246 |
| F1 | PA | M_FULL_POOL | 2500 | 4 | 0.09002 | 0.29241 | 0.2141 | 0.2246 |
| F1 | PA | M_MIN_POOL | 2500 | 4 | 0.10701 | 0.34813 | 0.2256 | 0.2246 |
| F1 | PA | M_INDEP | 2500 | 4 | 0.08953 | 0.29350 | 0.2127 | 0.2246 |
| F1 | RA | M_FULL_ROLE | 2500 | 4 | 0.10537 | 0.35037 | 0.2277 | 0.2397 |
| F1 | RA | M_FULL_POOL | 2500 | 4 | 0.10544 | 0.35064 | 0.2271 | 0.2397 |
| F1 | RA | M_MIN_POOL | 2500 | 4 | 0.12858 | 0.40742 | 0.2336 | 0.2397 |
| F1 | RA | M_INDEP | 2500 | 4 | 0.10516 | 0.35802 | 0.2237 | 0.2397 |
| F1 | PRA | M_FULL_ROLE | 2500 | 4 | 0.09349 | 0.30946 | 0.2114 | 0.2249 |
| F1 | PRA | M_FULL_POOL | 2500 | 4 | 0.09369 | 0.31010 | 0.2103 | 0.2249 |
| F1 | PRA | M_MIN_POOL | 2500 | 4 | 0.11042 | 0.35636 | 0.2213 | 0.2249 |
| F1 | PRA | M_INDEP | 2500 | 4 | 0.09302 | 0.32008 | 0.2052 | 0.2249 |
| F2 | PR | M_FULL_ROLE | 2500 | 4 | 0.10226 | 0.33022 | 0.2156 | 0.2364 |
| F2 | PR | M_FULL_POOL | 2500 | 4 | 0.10240 | 0.33155 | 0.2151 | 0.2364 |
| F2 | PR | M_MIN_POOL | 2500 | 4 | 0.11577 | 0.36868 | 0.2226 | 0.2364 |
| F2 | PR | M_INDEP | 2500 | 4 | 0.10191 | 0.33541 | 0.2109 | 0.2364 |
| F2 | PA | M_FULL_ROLE | 2500 | 4 | 0.09721 | 0.31857 | 0.2210 | 0.2433 |
| F2 | PA | M_FULL_POOL | 2500 | 4 | 0.09736 | 0.31913 | 0.2205 | 0.2433 |
| F2 | PA | M_MIN_POOL | 2500 | 4 | 0.11433 | 0.36341 | 0.2278 | 0.2433 |
| F2 | PA | M_INDEP | 2500 | 4 | 0.09674 | 0.31982 | 0.2189 | 0.2433 |
| F2 | RA | M_FULL_ROLE | 2500 | 4 | 0.11197 | 0.36587 | 0.2382 | 0.2535 |
| F2 | RA | M_FULL_POOL | 2500 | 4 | 0.11219 | 0.36670 | 0.2373 | 0.2535 |
| F2 | RA | M_MIN_POOL | 2500 | 4 | 0.13062 | 0.40799 | 0.2458 | 0.2535 |
| F2 | RA | M_INDEP | 2500 | 4 | 0.11164 | 0.37491 | 0.2340 | 0.2535 |
| F2 | PRA | M_FULL_ROLE | 2500 | 4 | 0.09781 | 0.31929 | 0.2096 | 0.2326 |
| F2 | PRA | M_FULL_POOL | 2500 | 4 | 0.09809 | 0.32026 | 0.2086 | 0.2326 |
| F2 | PRA | M_MIN_POOL | 2500 | 4 | 0.11305 | 0.35931 | 0.2154 | 0.2326 |
| F2 | PRA | M_INDEP | 2500 | 4 | 0.09730 | 0.33049 | 0.2026 | 0.2326 |

### Combo calibration formal deltas (positive = M_FULL_ROLE better)
| fold | combo | vs | metric | n | delta | CI_gid | CI_date | p | q_bh |
|---|---|---|---|---:|---:|---|---|---:|---:|
| F1 | PR | M_FULL_POOL | brier | 2500 | 0.00015 | [0.00007, 0.00025] | [0.00006, 0.00024] | 0.0020 | 0.0065 |
| F1 | PR | M_FULL_POOL | logloss | 2500 | 0.00137 | [0.00025, 0.00345] | [0.00025, 0.00349] | 0.0010 | 0.0040 |
| F1 | PR | M_MIN_POOL | brier | 2500 | 0.01362 | [0.01129, 0.01582] | [0.01131, 0.01601] | 0.0010 | 0.0040 |
| F1 | PR | M_MIN_POOL | logloss | 2500 | 0.04391 | [0.03560, 0.05188] | [0.03671, 0.05246] | 0.0010 | 0.0040 |
| F1 | PR | M_INDEP | brier | 2500 | -0.00052 | [-0.00077, -0.00026] | [-0.00084, -0.00022] | 1.0000 | 1.0000 |
| F1 | PR | M_INDEP | logloss | 2500 | 0.00468 | [0.00015, 0.01001] | [0.00005, 0.01034] | 0.0250 | 0.0634 |
| F1 | PA | M_FULL_POOL | brier | 2500 | 0.00007 | [0.00001, 0.00013] | [0.00001, 0.00013] | 0.0100 | 0.0283 |
| F1 | PA | M_FULL_POOL | logloss | 2500 | 0.00040 | [0.00021, 0.00059] | [0.00021, 0.00059] | 0.0010 | 0.0040 |
| F1 | PA | M_MIN_POOL | brier | 2500 | 0.01707 | [0.01472, 0.01958] | [0.01454, 0.01959] | 0.0010 | 0.0040 |
| F1 | PA | M_MIN_POOL | logloss | 2500 | 0.05611 | [0.04775, 0.06433] | [0.04729, 0.06589] | 0.0010 | 0.0040 |
| F1 | PA | M_INDEP | brier | 2500 | -0.00041 | [-0.00059, -0.00023] | [-0.00057, -0.00024] | 1.0000 | 1.0000 |
| F1 | PA | M_INDEP | logloss | 2500 | 0.00149 | [-0.00135, 0.00492] | [-0.00118, 0.00483] | 0.1968 | 0.4395 |
| F1 | RA | M_FULL_POOL | brier | 2500 | 0.00007 | [-0.00011, 0.00024] | [-0.00010, 0.00024] | 0.2587 | 0.5650 |
| F1 | RA | M_FULL_POOL | logloss | 2500 | 0.00028 | [-0.00232, 0.00277] | [-0.00249, 0.00287] | 0.4146 | 0.8320 |
| F1 | RA | M_MIN_POOL | brier | 2500 | 0.02321 | [0.01997, 0.02660] | [0.01972, 0.02659] | 0.0010 | 0.0040 |
| F1 | RA | M_MIN_POOL | logloss | 2500 | 0.05706 | [0.04483, 0.06979] | [0.04457, 0.06894] | 0.0010 | 0.0040 |
| F1 | RA | M_INDEP | brier | 2500 | -0.00021 | [-0.00063, 0.00021] | [-0.00066, 0.00022] | 0.8541 | 1.0000 |
| F1 | RA | M_INDEP | logloss | 2500 | 0.00766 | [0.00123, 0.01466] | [0.00008, 0.01627] | 0.0250 | 0.0634 |
| F1 | PRA | M_FULL_POOL | brier | 2500 | 0.00021 | [0.00010, 0.00032] | [0.00010, 0.00033] | 0.0010 | 0.0040 |
| F1 | PRA | M_FULL_POOL | logloss | 2500 | 0.00065 | [0.00021, 0.00103] | [0.00023, 0.00107] | 0.0020 | 0.0065 |
| F1 | PRA | M_MIN_POOL | brier | 2500 | 0.01693 | [0.01425, 0.01954] | [0.01422, 0.01963] | 0.0010 | 0.0040 |
| F1 | PRA | M_MIN_POOL | logloss | 2500 | 0.04690 | [0.03867, 0.05506] | [0.03797, 0.05606] | 0.0010 | 0.0040 |
| F1 | PRA | M_INDEP | brier | 2500 | -0.00047 | [-0.00079, -0.00015] | [-0.00087, -0.00009] | 0.9980 | 1.0000 |
| F1 | PRA | M_INDEP | logloss | 2500 | 0.01062 | [0.00445, 0.01788] | [0.00378, 0.01764] | 0.0010 | 0.0040 |
| F2 | PR | M_FULL_POOL | brier | 2500 | 0.00014 | [0.00006, 0.00022] | [0.00006, 0.00022] | 0.0020 | 0.0065 |
| F2 | PR | M_FULL_POOL | logloss | 2500 | 0.00133 | [0.00021, 0.00332] | [0.00019, 0.00353] | 0.0020 | 0.0065 |
| F2 | PR | M_MIN_POOL | brier | 2500 | 0.01351 | [0.01107, 0.01574] | [0.01145, 0.01568] | 0.0010 | 0.0040 |
| F2 | PR | M_MIN_POOL | logloss | 2500 | 0.03846 | [0.03031, 0.04610] | [0.03112, 0.04525] | 0.0010 | 0.0040 |
| F2 | PR | M_INDEP | brier | 2500 | -0.00035 | [-0.00065, -0.00005] | [-0.00067, -0.00004] | 0.9840 | 1.0000 |
| F2 | PR | M_INDEP | logloss | 2500 | 0.00519 | [0.00029, 0.01112] | [-0.00027, 0.01194] | 0.0370 | 0.0907 |
| F2 | PA | M_FULL_POOL | brier | 2500 | 0.00015 | [0.00009, 0.00022] | [0.00010, 0.00021] | 0.0010 | 0.0040 |
| F2 | PA | M_FULL_POOL | logloss | 2500 | 0.00056 | [0.00029, 0.00085] | [0.00031, 0.00082] | 0.0010 | 0.0040 |
| F2 | PA | M_MIN_POOL | brier | 2500 | 0.01712 | [0.01475, 0.01980] | [0.01473, 0.01964] | 0.0010 | 0.0040 |
| F2 | PA | M_MIN_POOL | logloss | 2500 | 0.04484 | [0.03596, 0.05276] | [0.03595, 0.05336] | 0.0010 | 0.0040 |
| F2 | PA | M_INDEP | brier | 2500 | -0.00047 | [-0.00063, -0.00031] | [-0.00064, -0.00029] | 1.0000 | 1.0000 |
| F2 | PA | M_INDEP | logloss | 2500 | 0.00126 | [-0.00172, 0.00498] | [-0.00158, 0.00477] | 0.2478 | 0.5451 |
| F2 | RA | M_FULL_POOL | brier | 2500 | 0.00022 | [0.00004, 0.00040] | [0.00001, 0.00042] | 0.0190 | 0.0512 |
| F2 | RA | M_FULL_POOL | logloss | 2500 | 0.00083 | [0.00019, 0.00146] | [0.00013, 0.00143] | 0.0090 | 0.0259 |
| F2 | RA | M_MIN_POOL | brier | 2500 | 0.01865 | [0.01554, 0.02152] | [0.01586, 0.02174] | 0.0010 | 0.0040 |
| F2 | RA | M_MIN_POOL | logloss | 2500 | 0.04212 | [0.03195, 0.05228] | [0.02997, 0.05328] | 0.0010 | 0.0040 |
| F2 | RA | M_INDEP | brier | 2500 | -0.00033 | [-0.00082, 0.00010] | [-0.00075, 0.00011] | 0.9321 | 1.0000 |
| F2 | RA | M_INDEP | logloss | 2500 | 0.00904 | [0.00299, 0.01539] | [0.00413, 0.01588] | 0.0020 | 0.0065 |
| F2 | PRA | M_FULL_POOL | brier | 2500 | 0.00028 | [0.00019, 0.00039] | [0.00018, 0.00039] | 0.0010 | 0.0040 |
| F2 | PRA | M_FULL_POOL | logloss | 2500 | 0.00098 | [0.00064, 0.00134] | [0.00061, 0.00134] | 0.0010 | 0.0040 |
| F2 | PRA | M_MIN_POOL | brier | 2500 | 0.01523 | [0.01286, 0.01765] | [0.01271, 0.01786] | 0.0010 | 0.0040 |
| F2 | PRA | M_MIN_POOL | logloss | 2500 | 0.04002 | [0.03147, 0.04875] | [0.03123, 0.04780] | 0.0010 | 0.0040 |
| F2 | PRA | M_INDEP | brier | 2500 | -0.00051 | [-0.00091, -0.00009] | [-0.00094, -0.00007] | 0.9900 | 1.0000 |
| F2 | PRA | M_INDEP | logloss | 2500 | 0.01120 | [0.00364, 0.02025] | [0.00346, 0.01998] | 0.0040 | 0.0126 |
| F3 | PR | M_FULL_POOL | brier | 2500 | 0.00019 | [0.00010, 0.00028] | [0.00010, 0.00028] | 0.0010 | 0.0040 |
| F3 | PR | M_FULL_POOL | logloss | 2500 | 0.00156 | [0.00044, 0.00354] | [0.00044, 0.00364] | 0.0010 | 0.0040 |
| F3 | PR | M_MIN_POOL | brier | 2500 | 0.01552 | [0.01335, 0.01796] | [0.01306, 0.01788] | 0.0010 | 0.0040 |
| F3 | PR | M_MIN_POOL | logloss | 2500 | 0.04172 | [0.03425, 0.04921] | [0.03233, 0.05003] | 0.0010 | 0.0040 |
| F3 | PR | M_INDEP | brier | 2500 | -0.00077 | [-0.00105, -0.00047] | [-0.00106, -0.00046] | 1.0000 | 1.0000 |
| F3 | PR | M_INDEP | logloss | 2500 | 0.00243 | [-0.00199, 0.00761] | [-0.00237, 0.00847] | 0.1898 | 0.4303 |
| F3 | PA | M_FULL_POOL | brier | 2500 | 0.00012 | [0.00004, 0.00019] | [0.00003, 0.00020] | 0.0040 | 0.0126 |
| F3 | PA | M_FULL_POOL | logloss | 2500 | 0.00042 | [0.00018, 0.00067] | [0.00016, 0.00073] | 0.0020 | 0.0065 |
| F3 | PA | M_MIN_POOL | brier | 2500 | 0.01724 | [0.01480, 0.01946] | [0.01501, 0.01935] | 0.0010 | 0.0040 |
| F3 | PA | M_MIN_POOL | logloss | 2500 | 0.04793 | [0.03923, 0.05547] | [0.04134, 0.05432] | 0.0010 | 0.0040 |
| F3 | PA | M_INDEP | brier | 2500 | -0.00035 | [-0.00054, -0.00017] | [-0.00051, -0.00021] | 1.0000 | 1.0000 |
| F3 | PA | M_INDEP | logloss | 2500 | 0.00261 | [-0.00061, 0.00642] | [-0.00052, 0.00620] | 0.0669 | 0.1553 |
| F3 | RA | M_FULL_POOL | brier | 2500 | 0.00001 | [-0.00017, 0.00019] | [-0.00014, 0.00016] | 0.4326 | 0.8565 |
| F3 | RA | M_FULL_POOL | logloss | 2500 | -0.00045 | [-0.00290, 0.00095] | [-0.00291, 0.00096] | 0.6244 | 1.0000 |
| F3 | RA | M_MIN_POOL | brier | 2500 | 0.02546 | [0.02245, 0.02882] | [0.02280, 0.02806] | 0.0010 | 0.0040 |
| F3 | RA | M_MIN_POOL | logloss | 2500 | 0.06822 | [0.05740, 0.07829] | [0.05825, 0.07690] | 0.0010 | 0.0040 |
| F3 | RA | M_INDEP | brier | 2500 | -0.00037 | [-0.00082, 0.00011] | [-0.00079, 0.00006] | 0.9570 | 1.0000 |
| F3 | RA | M_INDEP | logloss | 2500 | 0.00284 | [-0.00328, 0.00911] | [-0.00293, 0.00961] | 0.1958 | 0.4395 |
| F3 | PRA | M_FULL_POOL | brier | 2500 | 0.00023 | [0.00011, 0.00035] | [0.00008, 0.00037] | 0.0020 | 0.0065 |
| F3 | PRA | M_FULL_POOL | logloss | 2500 | 0.00064 | [0.00027, 0.00100] | [0.00027, 0.00104] | 0.0020 | 0.0065 |
| F3 | PRA | M_MIN_POOL | brier | 2500 | 0.01727 | [0.01488, 0.01981] | [0.01488, 0.01979] | 0.0010 | 0.0040 |
| F3 | PRA | M_MIN_POOL | logloss | 2500 | 0.04740 | [0.03964, 0.05540] | [0.03876, 0.05469] | 0.0010 | 0.0040 |
| F3 | PRA | M_INDEP | brier | 2500 | -0.00090 | [-0.00125, -0.00054] | [-0.00126, -0.00053] | 1.0000 | 1.0000 |
| F3 | PRA | M_INDEP | logloss | 2500 | 0.00352 | [-0.00195, 0.00979] | [-0.00129, 0.00922] | 0.1209 | 0.2783 |

## Tail dependence H2: upper vs lower joint tails by role
- H2 conclusion: lower-tail co-exceedance excess is larger than upper-tail excess overall (upper_lower_gap negative for ALL slices: e.g., F2 pts_ast -0.034, pts_reb -0.046; F3 -0.034/-0.046/-0.043), so lower-tail dependence dominates in the full sample; creator/scorer slices show smaller/positive gaps while big/other show strongly negative gaps. Role-conditional copulas predict upper tails better than pooled in some slices but still under-predict the empirical lower tail, and no role slice survives every dual-baseline/multiplicity cell.
| fold | pair | slice | n | emp_upper | indep_upper | model_upper_role | emp_lower | indep_lower | model_lower_role | upper_excess | lower_excess | gap |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | pts_ast | ALL | 25667 | 0.0965 | 0.0432 | 0.0788 | 0.2128 | 0.1279 | 0.1879 | 0.0532 | 0.0849 | -0.0317 |
| F1 | pts_ast | creator | 3662 | 0.4263 | 0.3955 | 0.3404 | 0.0106 | 0.0023 | 0.0109 | 0.0308 | 0.0083 | 0.0225 |
| F1 | pts_ast | big | 4246 | 0.0488 | 0.0199 | 0.0354 | 0.2233 | 0.1447 | 0.2012 | 0.0288 | 0.0786 | -0.0498 |
| F1 | pts_ast | scorer | 1887 | 0.2024 | 0.1814 | 0.1786 | 0.0090 | 0.0041 | 0.0205 | 0.0210 | 0.0049 | 0.0161 |
| F1 | pts_ast | other | 15872 | 0.0205 | 0.0095 | 0.0182 | 0.2809 | 0.2055 | 0.2452 | 0.0111 | 0.0754 | -0.0643 |
| F1 | pts_reb | ALL | 25667 | 0.0888 | 0.0485 | 0.0809 | 0.1916 | 0.1062 | 0.1804 | 0.0403 | 0.0854 | -0.0451 |
| F1 | pts_reb | creator | 3662 | 0.2176 | 0.1821 | 0.1880 | 0.0292 | 0.0115 | 0.0341 | 0.0355 | 0.0177 | 0.0179 |
| F1 | pts_reb | big | 4246 | 0.1731 | 0.1090 | 0.1573 | 0.1262 | 0.0473 | 0.1127 | 0.0641 | 0.0789 | -0.0148 |
| F1 | pts_reb | scorer | 1887 | 0.1616 | 0.1344 | 0.1549 | 0.0143 | 0.0047 | 0.0282 | 0.0272 | 0.0096 | 0.0176 |
| F1 | pts_reb | other | 15872 | 0.0279 | 0.0114 | 0.0270 | 0.2676 | 0.1788 | 0.2503 | 0.0165 | 0.0889 | -0.0724 |
| F1 | ast_reb | ALL | 25667 | 0.0583 | 0.0381 | 0.0528 | 0.2372 | 0.1682 | 0.2129 | 0.0202 | 0.0690 | -0.0488 |
| F1 | ast_reb | creator | 3662 | 0.2201 | 0.1984 | 0.2020 | 0.0183 | 0.0091 | 0.0252 | 0.0217 | 0.0092 | 0.0124 |
| F1 | ast_reb | big | 4246 | 0.0732 | 0.0457 | 0.0546 | 0.1481 | 0.0888 | 0.1299 | 0.0276 | 0.0593 | -0.0318 |
| F1 | ast_reb | scorer | 1887 | 0.0710 | 0.0643 | 0.0825 | 0.0525 | 0.0448 | 0.0631 | 0.0067 | 0.0076 | -0.0010 |
| F1 | ast_reb | other | 15872 | 0.0154 | 0.0091 | 0.0143 | 0.3335 | 0.2681 | 0.2963 | 0.0063 | 0.0654 | -0.0591 |
| F2 | pts_ast | ALL | 25850 | 0.0887 | 0.0412 | 0.0724 | 0.2058 | 0.1239 | 0.1841 | 0.0475 | 0.0819 | -0.0344 |
| F2 | pts_ast | creator | 3308 | 0.4093 | 0.3741 | 0.3178 | 0.0082 | 0.0025 | 0.0127 | 0.0352 | 0.0057 | 0.0295 |
| F2 | pts_ast | big | 4262 | 0.0422 | 0.0172 | 0.0332 | 0.2133 | 0.1430 | 0.1978 | 0.0250 | 0.0703 | -0.0453 |
| F2 | pts_ast | scorer | 2068 | 0.1828 | 0.1688 | 0.1615 | 0.0111 | 0.0041 | 0.0213 | 0.0140 | 0.0071 | 0.0069 |
| F2 | pts_ast | other | 16212 | 0.0236 | 0.0110 | 0.0212 | 0.2690 | 0.1925 | 0.2362 | 0.0126 | 0.0765 | -0.0639 |
| F2 | pts_reb | ALL | 25850 | 0.0827 | 0.0459 | 0.0769 | 0.1885 | 0.1055 | 0.1749 | 0.0368 | 0.0830 | -0.0463 |
| F2 | pts_reb | creator | 3308 | 0.2059 | 0.1628 | 0.1713 | 0.0287 | 0.0125 | 0.0394 | 0.0431 | 0.0163 | 0.0268 |
| F2 | pts_reb | big | 4262 | 0.1598 | 0.0990 | 0.1435 | 0.1119 | 0.0427 | 0.1040 | 0.0608 | 0.0692 | -0.0084 |
| F2 | pts_reb | scorer | 2068 | 0.1630 | 0.1395 | 0.1586 | 0.0145 | 0.0046 | 0.0279 | 0.0234 | 0.0099 | 0.0135 |
| F2 | pts_reb | other | 16212 | 0.0271 | 0.0123 | 0.0297 | 0.2634 | 0.1765 | 0.2399 | 0.0147 | 0.0870 | -0.0722 |
| F2 | ast_reb | ALL | 25850 | 0.0544 | 0.0355 | 0.0496 | 0.2338 | 0.1692 | 0.2099 | 0.0189 | 0.0646 | -0.0457 |
| F2 | ast_reb | creator | 3308 | 0.2143 | 0.1904 | 0.1929 | 0.0184 | 0.0104 | 0.0281 | 0.0240 | 0.0081 | 0.0159 |
| F2 | ast_reb | big | 4262 | 0.0601 | 0.0390 | 0.0508 | 0.1436 | 0.0903 | 0.1252 | 0.0210 | 0.0533 | -0.0322 |
| F2 | ast_reb | scorer | 2068 | 0.0696 | 0.0578 | 0.0810 | 0.0474 | 0.0376 | 0.0637 | 0.0118 | 0.0098 | 0.0020 |
| F2 | ast_reb | other | 16212 | 0.0183 | 0.0100 | 0.0160 | 0.3253 | 0.2611 | 0.2878 | 0.0083 | 0.0642 | -0.0559 |
| F3 | pts_ast | ALL | 9438 | 0.0856 | 0.0373 | 0.0731 | 0.2184 | 0.1360 | 0.1802 | 0.0483 | 0.0823 | -0.0340 |
| F3 | pts_ast | creator | 1254 | 0.3876 | 0.3585 | 0.3109 | 0.0096 | 0.0032 | 0.0124 | 0.0291 | 0.0063 | 0.0227 |
| F3 | pts_ast | big | 1615 | 0.0328 | 0.0144 | 0.0349 | 0.2582 | 0.1812 | 0.2095 | 0.0185 | 0.0770 | -0.0585 |
| F3 | pts_ast | scorer | 729 | 0.1879 | 0.1645 | 0.1554 | 0.0165 | 0.0049 | 0.0220 | 0.0234 | 0.0115 | 0.0119 |
| F3 | pts_ast | other | 5840 | 0.0226 | 0.0087 | 0.0223 | 0.2774 | 0.2055 | 0.2279 | 0.0139 | 0.0719 | -0.0579 |
| F3 | pts_reb | ALL | 9438 | 0.0745 | 0.0415 | 0.0766 | 0.1967 | 0.1175 | 0.1669 | 0.0330 | 0.0791 | -0.0461 |
| F3 | pts_reb | creator | 1254 | 0.1762 | 0.1555 | 0.1677 | 0.0279 | 0.0146 | 0.0363 | 0.0207 | 0.0133 | 0.0075 |
| F3 | pts_reb | big | 1615 | 0.1368 | 0.0775 | 0.1403 | 0.1536 | 0.0651 | 0.1075 | 0.0593 | 0.0885 | -0.0292 |
| F3 | pts_reb | scorer | 729 | 0.1591 | 0.1326 | 0.1516 | 0.0192 | 0.0063 | 0.0281 | 0.0265 | 0.0129 | 0.0137 |
| F3 | pts_reb | other | 5840 | 0.0248 | 0.0108 | 0.0300 | 0.2670 | 0.1870 | 0.2287 | 0.0140 | 0.0799 | -0.0659 |
| F3 | ast_reb | ALL | 9438 | 0.0520 | 0.0319 | 0.0509 | 0.2433 | 0.1797 | 0.2055 | 0.0201 | 0.0635 | -0.0434 |
| F3 | ast_reb | creator | 1254 | 0.2097 | 0.1868 | 0.1938 | 0.0199 | 0.0129 | 0.0270 | 0.0229 | 0.0070 | 0.0159 |
| F3 | ast_reb | big | 1615 | 0.0570 | 0.0350 | 0.0538 | 0.1721 | 0.1107 | 0.1262 | 0.0220 | 0.0614 | -0.0394 |
| F3 | ast_reb | scorer | 729 | 0.0727 | 0.0583 | 0.0782 | 0.0672 | 0.0514 | 0.0664 | 0.0144 | 0.0158 | -0.0014 |
| F3 | ast_reb | other | 5840 | 0.0142 | 0.0074 | 0.0161 | 0.3329 | 0.2723 | 0.2832 | 0.0068 | 0.0606 | -0.0537 |

## Same-player multi-rung tickets / co-settlement (never priced with pA*pB)
- F3 same-stat nested alt-line pairs: `{"emp_both_hit": 0.2236842105263158, "emp_both_miss": 0.40206528980679546, "indep_bias": -0.049759968354430334, "indep_both_miss": 0.34598037141905397, "mean_abs_err_indep": 0.2454395403064624, "mean_abs_err_nested": 0.2743845769487009, "mean_indep_product": 0.17392424217188546, "mean_model_nested": 0.22899816788807462, "model_bias": 0.005313957361758825, "model_both_miss": 0.40105429713524315, "n_lines": 9895, "n_pairs": 6004, "n_player_stats": 3424}`.
- Archived real_kalshi_combos Dec-2026 receipt audit: `{"dec_archive_nba_legs_in_results": 74, "dec_archive_nba_tickets": 33, "emp_both_hit": 1.0, "mean_ask_product": 0.8384666666666667, "same_player_cross_stat_incidences": 46, "same_player_cross_stat_settled_pairs": 9}`.
- Nested multi-rung conclusion: on 6004 adjacent F3 alt-line same-player same-stat rung pairs, observed both-hit rate=0.2237, naive pA*pB product mean=0.1739 (bias=-0.0498, underpredicts co-settlement), while the nested dependence model mean=0.2290 (bias=0.0053); pA*pB must not price nested/same-player multi-rung tickets. Archived Dec-2026 receipts contain 46 same-player cross-stat incidences but only 9 settled leg-pairs available locally (<50), so archived-receipt ROI is INCONCLUSIVE/not claimable.
- Cross-stat same-player pair co-settlement is the pair panel above: empirical both-hit vs independence product vs role-conditional copula; candidate pricing uses the fitted dependence model, not pA*pB.

## Feature discovery: new strictly prior role/opportunity variables (walk-forward OOS)
- Candidates: [{"mechanism": "opportunity_potential_assist_proxy", "name": "cand_tm_ast_share", "source": "prior10_tm_ast_share"}, {"mechanism": "opportunity_rebound_chance_share", "name": "cand_reb_chance_share", "source": "prior10_reb_chance"}, {"mechanism": "coach_rotation_microstructure", "name": "cand_min_vol", "source": "prior10_min_sd"}].
- Walk-forward feature conclusion: 30/54 candidate cells pass clustered CI lower>0 and BH q<=0.05, concentrated in folds=['F1', 'F2']; `cand_tm_ast_share` (teammate assisted-shot share potential-assist proxy), `cand_reb_chance_share` (rebound-chance share) and `cand_min_vol` (rotation-minute volatility) improve F1/F2 pair Brier/log-loss modestly (delta ~0.001 Brier), but ALL F3 cells have clustered CI spanning zero (all q>=0.52; point estimates mixed around zero, several slightly negative), so the dual-baseline gate fails. This is hypothesis-generating, not a DEPLOYABLE FIX.
| fold | pair | candidate | metric | n | delta (base-model) | CI_gid | CI_date | p | q_bh |
|---|---|---|---|---:|---:|---|---|---:|---:|
| F1 | pts_ast | cand_tm_ast_share | brier_yy | 6220 | 0.00133 | [0.00082, 0.00193] | [0.00077, 0.00190] | 0.0010 | 0.0040 |
| F1 | pts_ast | cand_tm_ast_share | logloss_yy | 6220 | 0.00330 | [0.00190, 0.00472] | [0.00193, 0.00469] | 0.0010 | 0.0040 |
| F1 | pts_reb | cand_tm_ast_share | brier_yy | 6370 | 0.00167 | [0.00088, 0.00246] | [0.00081, 0.00246] | 0.0010 | 0.0040 |
| F1 | pts_reb | cand_tm_ast_share | logloss_yy | 6370 | 0.00404 | [0.00207, 0.00611] | [0.00207, 0.00595] | 0.0020 | 0.0065 |
| F1 | ast_reb | cand_tm_ast_share | brier_yy | 6187 | 0.00075 | [0.00002, 0.00146] | [0.00002, 0.00142] | 0.0250 | 0.0634 |
| F1 | ast_reb | cand_tm_ast_share | logloss_yy | 6187 | 0.00184 | [0.00023, 0.00349] | [0.00014, 0.00352] | 0.0220 | 0.0583 |
| F1 | pts_ast | cand_reb_chance_share | brier_yy | 6220 | 0.00126 | [0.00072, 0.00183] | [0.00069, 0.00185] | 0.0010 | 0.0040 |
| F1 | pts_ast | cand_reb_chance_share | logloss_yy | 6220 | 0.00314 | [0.00170, 0.00456] | [0.00171, 0.00449] | 0.0010 | 0.0040 |
| F1 | pts_reb | cand_reb_chance_share | brier_yy | 6370 | 0.00164 | [0.00091, 0.00239] | [0.00084, 0.00240] | 0.0010 | 0.0040 |
| F1 | pts_reb | cand_reb_chance_share | logloss_yy | 6370 | 0.00397 | [0.00223, 0.00602] | [0.00200, 0.00596] | 0.0010 | 0.0040 |
| F1 | ast_reb | cand_reb_chance_share | brier_yy | 6187 | 0.00092 | [0.00022, 0.00160] | [0.00016, 0.00162] | 0.0120 | 0.0330 |
| F1 | ast_reb | cand_reb_chance_share | logloss_yy | 6187 | 0.00226 | [0.00057, 0.00392] | [0.00039, 0.00388] | 0.0090 | 0.0259 |
| F1 | pts_ast | cand_min_vol | brier_yy | 6220 | 0.00132 | [0.00078, 0.00195] | [0.00083, 0.00190] | 0.0010 | 0.0040 |
| F1 | pts_ast | cand_min_vol | logloss_yy | 6220 | 0.00327 | [0.00188, 0.00484] | [0.00188, 0.00471] | 0.0010 | 0.0040 |
| F1 | pts_reb | cand_min_vol | brier_yy | 6370 | 0.00167 | [0.00080, 0.00249] | [0.00087, 0.00245] | 0.0010 | 0.0040 |
| F1 | pts_reb | cand_min_vol | logloss_yy | 6370 | 0.00404 | [0.00204, 0.00595] | [0.00178, 0.00604] | 0.0020 | 0.0065 |
| F1 | ast_reb | cand_min_vol | brier_yy | 6187 | 0.00081 | [0.00015, 0.00150] | [0.00013, 0.00156] | 0.0100 | 0.0283 |
| F1 | ast_reb | cand_min_vol | logloss_yy | 6187 | 0.00200 | [0.00028, 0.00369] | [0.00036, 0.00376] | 0.0090 | 0.0259 |
| F2 | pts_ast | cand_tm_ast_share | brier_yy | 5622 | 0.00101 | [0.00017, 0.00174] | [0.00020, 0.00180] | 0.0090 | 0.0259 |
| F2 | pts_ast | cand_tm_ast_share | logloss_yy | 5622 | 0.00253 | [0.00056, 0.00444] | [0.00040, 0.00460] | 0.0110 | 0.0308 |
| F2 | pts_reb | cand_tm_ast_share | brier_yy | 6105 | 0.00147 | [0.00064, 0.00233] | [0.00061, 0.00227] | 0.0020 | 0.0065 |
| F2 | pts_reb | cand_tm_ast_share | logloss_yy | 6105 | 0.00346 | [0.00141, 0.00541] | [0.00150, 0.00551] | 0.0020 | 0.0065 |
| F2 | ast_reb | cand_tm_ast_share | brier_yy | 5586 | 0.00065 | [-0.00006, 0.00133] | [-0.00004, 0.00128] | 0.0380 | 0.0924 |
| F2 | ast_reb | cand_tm_ast_share | logloss_yy | 5586 | 0.00167 | [0.00007, 0.00329] | [-0.00001, 0.00338] | 0.0270 | 0.0673 |
| F2 | pts_ast | cand_reb_chance_share | brier_yy | 5622 | 0.00104 | [0.00025, 0.00178] | [0.00022, 0.00186] | 0.0050 | 0.0156 |
| F2 | pts_ast | cand_reb_chance_share | logloss_yy | 5622 | 0.00259 | [0.00070, 0.00453] | [0.00052, 0.00471] | 0.0080 | 0.0240 |
| F2 | pts_reb | cand_reb_chance_share | brier_yy | 6105 | 0.00151 | [0.00065, 0.00236] | [0.00069, 0.00234] | 0.0020 | 0.0065 |
| F2 | pts_reb | cand_reb_chance_share | logloss_yy | 6105 | 0.00356 | [0.00158, 0.00560] | [0.00160, 0.00559] | 0.0010 | 0.0040 |
| F2 | ast_reb | cand_reb_chance_share | brier_yy | 5586 | 0.00067 | [-0.00005, 0.00136] | [0.00001, 0.00141] | 0.0360 | 0.0890 |
| F2 | ast_reb | cand_reb_chance_share | logloss_yy | 5586 | 0.00180 | [0.00006, 0.00363] | [0.00005, 0.00345] | 0.0230 | 0.0599 |
| F2 | pts_ast | cand_min_vol | brier_yy | 5622 | 0.00106 | [0.00032, 0.00184] | [0.00025, 0.00192] | 0.0070 | 0.0212 |
| F2 | pts_ast | cand_min_vol | logloss_yy | 5622 | 0.00264 | [0.00063, 0.00468] | [0.00040, 0.00477] | 0.0120 | 0.0330 |
| F2 | pts_reb | cand_min_vol | brier_yy | 6105 | 0.00150 | [0.00060, 0.00237] | [0.00059, 0.00231] | 0.0020 | 0.0065 |
| F2 | pts_reb | cand_min_vol | logloss_yy | 6105 | 0.00354 | [0.00147, 0.00559] | [0.00145, 0.00552] | 0.0020 | 0.0065 |
| F2 | ast_reb | cand_min_vol | brier_yy | 5586 | 0.00085 | [0.00014, 0.00153] | [0.00016, 0.00158] | 0.0070 | 0.0212 |
| F2 | ast_reb | cand_min_vol | logloss_yy | 5586 | 0.00221 | [0.00047, 0.00379] | [0.00052, 0.00405] | 0.0060 | 0.0185 |
| F3 | pts_ast | cand_tm_ast_share | brier_yy | 1183 | -0.00021 | [-0.00123, 0.00082] | [-0.00102, 0.00052] | 0.7253 | 1.0000 |
| F3 | pts_ast | cand_tm_ast_share | logloss_yy | 1183 | 0.00074 | [-0.00243, 0.00402] | [-0.00205, 0.00280] | 0.3337 | 0.7121 |
| F3 | pts_reb | cand_tm_ast_share | brier_yy | 1333 | 0.00016 | [-0.00122, 0.00153] | [-0.00150, 0.00157] | 0.4376 | 0.8606 |
| F3 | pts_reb | cand_tm_ast_share | logloss_yy | 1333 | 0.00085 | [-0.00303, 0.00471] | [-0.00334, 0.00415] | 0.3516 | 0.7355 |
| F3 | ast_reb | cand_tm_ast_share | brier_yy | 1177 | -0.00003 | [-0.00150, 0.00130] | [-0.00121, 0.00109] | 0.5075 | 0.9596 |
| F3 | ast_reb | cand_tm_ast_share | logloss_yy | 1177 | -0.00012 | [-0.00344, 0.00282] | [-0.00250, 0.00251] | 0.5584 | 1.0000 |
| F3 | pts_ast | cand_reb_chance_share | brier_yy | 1183 | -0.00011 | [-0.00113, 0.00093] | [-0.00095, 0.00068] | 0.6743 | 1.0000 |
| F3 | pts_ast | cand_reb_chance_share | logloss_yy | 1183 | 0.00102 | [-0.00236, 0.00436] | [-0.00157, 0.00327] | 0.2657 | 0.5761 |
| F3 | pts_reb | cand_reb_chance_share | brier_yy | 1333 | 0.00016 | [-0.00132, 0.00158] | [-0.00153, 0.00158] | 0.4206 | 0.8383 |
| F3 | pts_reb | cand_reb_chance_share | logloss_yy | 1333 | 0.00075 | [-0.00296, 0.00424] | [-0.00309, 0.00384] | 0.3636 | 0.7489 |
| F3 | ast_reb | cand_reb_chance_share | brier_yy | 1177 | -0.00004 | [-0.00123, 0.00119] | [-0.00122, 0.00117] | 0.5145 | 0.9610 |
| F3 | ast_reb | cand_reb_chance_share | logloss_yy | 1177 | 0.00012 | [-0.00281, 0.00308] | [-0.00267, 0.00264] | 0.4745 | 0.9211 |
| F3 | pts_ast | cand_min_vol | brier_yy | 1183 | 0.00003 | [-0.00093, 0.00099] | [-0.00076, 0.00077] | 0.4805 | 0.9267 |
| F3 | pts_ast | cand_min_vol | logloss_yy | 1183 | 0.00127 | [-0.00216, 0.00443] | [-0.00132, 0.00363] | 0.2368 | 0.5248 |
| F3 | pts_reb | cand_min_vol | brier_yy | 1333 | 0.00010 | [-0.00124, 0.00143] | [-0.00142, 0.00127] | 0.4446 | 0.8686 |
| F3 | pts_reb | cand_min_vol | logloss_yy | 1333 | 0.00062 | [-0.00319, 0.00438] | [-0.00345, 0.00376] | 0.3916 | 0.7966 |
| F3 | ast_reb | cand_min_vol | brier_yy | 1177 | -0.00010 | [-0.00127, 0.00113] | [-0.00101, 0.00087] | 0.5674 | 1.0000 |
| F3 | ast_reb | cand_min_vol | logloss_yy | 1177 | -0.00038 | [-0.00283, 0.00226] | [-0.00262, 0.00177] | 0.6104 | 1.0000 |

## Real-ask ROI, stakes and P&L in dollars (flat $1 stake per bet, exact ceil 7% taker fee)
- Same-player combo real asks are unavailable locally (Kalshi archive series single-stat only; no PRA/PR/PA/RA quotes). ROI below is single-leg real-ask diagnostic arms, not a combo-ROI claim; no maker-ROI claim is made.
- ROI conclusion: profitable-ROI arms passing clustered CI lower>0 + BH q<=0.05 + n>=50/15+ dates = 0/9; all arms lose money after exact ceil taker fees (positive edge only for the book/vig), consistent with market efficiency and no EDGE claim.
| fold | arm | n | dates | hit | mean_ask | total staked $ | net profit $ | ROI | CI_gid | CI_date | p | q_bh |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| F1 | F1_ALL_PREF | 19124 | 161 | 0.5093 | 0.5329 | 10573.40 | -833.40 | -0.0788 | [-0.0910, -0.0669] | [-0.0921, -0.0666] | 1.0000 | 1.0000 |
| F1 | F1_EDGE_ONLY | 13224 | 161 | 0.5088 | 0.5326 | 7307.05 | -578.05 | -0.0791 | [-0.0936, -0.0644] | [-0.0939, -0.0637] | 1.0000 | 1.0000 |
| F1 | F1_YES_BENCH | 19124 | 161 | 0.4836 | 0.5308 | 10533.24 | -1285.24 | -0.1220 | [-0.1330, -0.1090] | [-0.1338, -0.1109] | 1.0000 | 1.0000 |
| F2 | F2_ALL_PREF | 18028 | 159 | 0.5058 | 0.5338 | 9984.36 | -865.36 | -0.0867 | [-0.0992, -0.0728] | [-0.0997, -0.0738] | 1.0000 | 1.0000 |
| F2 | F2_EDGE_ONLY | 12522 | 159 | 0.5117 | 0.5334 | 6929.48 | -521.48 | -0.0753 | [-0.0927, -0.0590] | [-0.0918, -0.0589] | 1.0000 | 1.0000 |
| F2 | F2_YES_BENCH | 18028 | 159 | 0.4823 | 0.5299 | 9913.25 | -1218.25 | -0.1229 | [-0.1357, -0.1100] | [-0.1365, -0.1093] | 1.0000 | 1.0000 |
| F3 | F3_ALL_PREF | 3888 | 16 | 0.4277 | 0.4398 | 1781.41 | -118.41 | -0.0665 | [-0.0956, -0.0376] | [-0.0832, -0.0487] | 1.0000 | 1.0000 |
| F3 | F3_EDGE_ONLY | 3022 | 16 | 0.4113 | 0.4243 | 1337.52 | -94.52 | -0.0707 | [-0.1073, -0.0335] | [-0.0931, -0.0484] | 1.0000 | 1.0000 |
| F3 | F3_YES_BENCH | 3888 | 16 | 0.4151 | 0.4270 | 1731.35 | -117.35 | -0.0678 | [-0.0996, -0.0385] | [-0.0907, -0.0422] | 1.0000 | 1.0000 |

## Pass/fail gate and verdict
- Coverage gate: F3 full coverage=True; historical real-vig pairs=53765; F3 pairs=3693.
- Dual-baseline probability gate: hist cells pass=False (12 cells need clustered CI lower>0 and BH q<=0.05); F3 cells pass=False (6 cells).
- ROI gate: hist pass=False; F3 pass=False; formal tests=297, BH<=0.05=109, Holm<=0.05=0, CI both pos=117.
- Frozen evaluator: variant=FBQ774_F3_SINGLE_LEG_REAL_ASK, rows=3888, metrics={"brier": 0.18809566884399054, "brier_market": 0.17784565329218105, "brier_model": 0.18809566884399054, "brier_skill_vs_market": -0.05763433270404317, "hit_rate": 0.42772633744855965, "log_loss": 0.564702687695813, "n": 3888, "p_value_roi_post_fee_le0": 1.0, "roi_post_fee": -0.06646981885135934}, blind_recompute={"blocks": [], "brier_skill_vs_market": -0.05763433270404317, "comparisons": [{"claim_path": "n", "claimed": 3888.0, "claimed_raw": 3888, "diff": 0.0, "metric": "n", "recomputed": 3888, "status": "MATCH", "units": "count"}, {"claim_path": "hit_rate", "claimed": 0.42772633744855965, "claimed_raw": 0.42772633744855965, "diff": 0.0, "metric": "hit_rate", "recomputed": 0.42772633744855965, "status": "MATCH", "units": "fraction"}, {"claim_path": "brier_model", "claimed": 0.18809566884399054, "claimed_raw": 0.18809566884399054, "diff": 0.0, "metric": "brier_model", "recomputed": 0.18809566884399054, "status": "MATCH", "units": "fraction"}, {"claim_path": "roi_post_fee", "claimed": -0.06646981885135934, "claimed_raw": -0.06646981885135934, "diff": 0.0, "metric": "roi_post_fee", "recomputed": -0.06646981885135934, "status": "MATCH", "units": "fraction"}, {"claim_path": "log_loss", "claimed": 0.564702687695813, "claimed_raw": 0.564702687695813, "diff": 0.0, "metric": "log_loss", "recomputed": 0.564702687695813, "status": "MATCH", "units": "fraction"}], "n_recomputed": 3888, "notes": [], "promotion_edge": "FAIL", "reproduction_ok": true, "result": "REPRO_OK_NO_EDGE", "split": {"checks": ["dates parseable (2026-12-03 .. 2026-12-23)"], "status": "CLEAN"}, "tol": 0.01}.
- Verdict: **NO EDGE**; EDGE=False; DEPLOYABLE_FIX=False. Explanation: Candidate did not clear every required dual-baseline probability cell with clustered CI lower bounds >0 and family-wide BH q<=0.05 AND/OR no real-ask combo ROI arm cleared clustered CI/BH/n>=50; therefore no EDGE or DEPLOYABLE FIX is claimed.

## Artifacts & disk hygiene
- Script: `research/freebuff_runs/fbq774_corr_same_player_pts_ast_reb_usage_role.py`
- Metrics JSON: `research/freebuff_runs/fbq774_corr_same_player_pts_ast_reb_usage_role.json`
- Report: `research/freebuff_runs/fbq774_corr_same_player_pts_ast_reb_usage_role.md`
- OOS predictions CSV target: `research/freebuff_runs/fbq774_corr_same_player_pts_ast_reb_usage_role_preds.csv`; status: `deleted_per_nonwinner_disk_hygiene_regenerable_by_script` (rows regenerable=39783); non-winner raw prediction CSV was deleted after frozen evaluation per disk hygiene.
- Temp prediction/eval files deleted after frozen_evaluator/blind_recompute; only compact JSON, markdown, script and appended summary remain.
