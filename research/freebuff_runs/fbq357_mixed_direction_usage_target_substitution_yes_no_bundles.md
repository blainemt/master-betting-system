# FBQ-357 — Mixed-Direction (YES + NO) Teammate Usage & Target-Share Substitution Bundles

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

Research only. Read-only derived parquet inputs; no SQLite opened, no bets/RFQs/APIs/live processes/secrets touched, no raw prediction dumps written, no git push.

## Hypothesis and pre-registered design
- Zero-sum teammate usage competition implies mixed-direction bundle A=YES + B=NO should have lift `L = P(A=YES,B=NO)/(P(A=YES)P(B=NO)) > 1` if players compete for finite rebounds/assists/points/targets.
- Families: `NBA_REB_TOP2` (F/C top-2 trailing mean REB), `NBA_AST_COPRIMARY` (G top-2 trailing mean AST), `NBA_PTS_TOP2_TIGHT` (top-2 trailing mean PTS, |spread_proxy_home|<=4.0), `NFL_WR1_WR2_YD`, `NFL_WR1_TE_YD`, `NFL_WR1_WR2_REC`, `NFL_WR1_TE_REC` (WR/TE ranked by causal trailing target_share).
- Ranking is strictly pre-game: expanding mean of prior actuals, shifted 1 game (NBA min 5 prior games, NFL min 3); no current-game information.
- Pricing: combo price proxy `clip(ask_YES_A * ask_NO_B / H, 0.01, 0.98)` for H in [0.618, 0.7705, 0.9, 0.966]; exact fees taker `ceil(0.07*p*(1-p)*100)/100` and maker stress `ceil(0.0175*p*(1-p)*100)/100`. H=0.618 is the strict gate haircut.
- Walk-forward folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 Dec-2026 zero-refit NBA forward. Nov 28-29 excluded; zero gid/date overlap asserted.
- Bootstrap: B=1000 paired date-clustered and gid-clustered 95% CIs.
- Train-shrunk lift: `L_shrunk = 1 + w*(L_train-1)`, `w = n_train/(n_train+100)`, clipped [0.25,4]; applied zero-refit to test.

## Data census
- `nba_main_leg_rows_wide`: 56073
- `nfl_main_leg_rows_wide`: 13098
- `bundles_by_family`: {"NBA_REB_TOP2": 2289, "NBA_AST_COPRIMARY": 2211, "NBA_PTS_TOP2_TIGHT": 741, "NFL_WR1_WR2_YD": 1092, "NFL_WR1_TE_YD": 1056, "NFL_WR1_WR2_REC": 1081, "NFL_WR1_TE_REC": 1038}
- `bundles_seasons_by_family`: {"NBA_REB_TOP2": {"2024-25": 836, "2025-26": 820, "2023-24": 633}, "NBA_AST_COPRIMARY": {"2024-25": 832, "2025-26": 800, "2023-24": 579}, "NBA_PTS_TOP2_TIGHT": {"2025-26": 286, "2024-25": 261, "2023-24": 194}, "NFL_WR1_WR2_YD": {"2025-26": 383, "2024-25": 370, "2023-24": 339}, "NFL_WR1_TE_YD": {"2025-26": 372, "2024-25": 359, "2023-24": 325}, "NFL_WR1_WR2_REC": {"2025-26": 380, "2024-25": 369, "2023-24": 332}, "NFL_WR1_TE_REC": {"2025-26": 370, "2024-25": 348, "2023-24": 320}}
- `detail`: {"ranking_min_prior_nba": 5, "ranking_min_prior_nfl": 3, "tight_spread_cut": 4.0, "nov28_29_excluded": true}

## F1 / F2 results (H=0.618 taker primary; H grid diagnostics in JSON)
| fold | family | n | n_train | L_train | L_shrunk | OOS L | L CI date | L CI gid | ROI H=.618 taker | ROI CI date | ROI CI gid | dBrier | qBH(ROI) | qBH(L) | qBH(dBrier) |
|---|---|---:|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---:|
| F1 | NBA_REB_TOP2 | 836 | 633 | 0.983 | 0.985 | 1.138 | [1.009, 1.260] | [1.020, 1.260] | -0.4084 | [-0.4750, -0.3446] | [-0.4696, -0.3447] | +0.00027 | 1.0 | 0.46153846153846156 | 1.0 |
| F1 | NBA_AST_COPRIMARY | 832 | 579 | 1.204 | 1.174 | 1.044 | [0.922, 1.159] | [0.931, 1.162] | -0.4578 | [-0.5212, -0.3979] | [-0.5163, -0.3964] | +0.00076 | 1.0 | 1.0 | 1.0 |
| F1 | NBA_PTS_TOP2_TIGHT | 261 | 194 | 0.844 | 0.897 | 0.893 | [0.719, 1.081] | [0.704, 1.073] | -0.5356 | [-0.6263, -0.4380] | [-0.6339, -0.4425] | -0.00071 | 1.0 | 1.0 | 1.0 |
| F1 | NFL_WR1_WR2_YD | 370 | 339 | 1.164 | 1.127 | 1.131 | [0.940, 1.345] | [0.967, 1.311] | -0.4120 | [-0.5109, -0.2999] | [-0.4969, -0.3185] | -0.00108 | 1.0 | 0.6503496503496503 | 1.0 |
| F1 | NFL_WR1_TE_YD | 359 | 325 | 0.968 | 0.976 | 1.165 | [0.991, 1.330] | [0.989, 1.362] | -0.3939 | [-0.4842, -0.3076] | [-0.4854, -0.2915] | +0.00056 | 1.0 | 0.48951048951048953 | 1.0 |
| F1 | NFL_WR1_WR2_REC | 369 | 332 | 0.999 | 0.999 | 1.172 | [1.007, 1.353] | [1.005, 1.358] | -0.3907 | [-0.4766, -0.2959] | [-0.4776, -0.2934] | +0.00002 | 1.0 | 0.46153846153846156 | 1.0 |
| F1 | NFL_WR1_TE_REC | 348 | 320 | 0.807 | 0.853 | 1.132 | [0.933, 1.341] | [0.973, 1.325] | -0.4111 | [-0.5151, -0.3026] | [-0.4939, -0.3111] | +0.00440 | 1.0 | 0.6503496503496503 | 1.0 |
| F2 | NBA_REB_TOP2 | 820 | 1469 | 1.071 | 1.066 | 1.075 | [0.948, 1.205] | [0.957, 1.189] | -0.4421 | [-0.5078, -0.3744] | [-0.5034, -0.3827] | -0.00035 | 1.0 | 0.6833166833166834 | 1.0 |
| F2 | NBA_AST_COPRIMARY | 800 | 1411 | 1.110 | 1.103 | 1.001 | [0.889, 1.107] | [0.884, 1.118] | -0.4806 | [-0.5385, -0.4255] | [-0.5413, -0.4194] | +0.00062 | 1.0 | 1.0 | 1.0 |
| F2 | NBA_PTS_TOP2_TIGHT | 286 | 455 | 0.872 | 0.895 | 1.187 | [0.971, 1.399] | [0.978, 1.406] | -0.3816 | [-0.4944, -0.2716] | [-0.4908, -0.2676] | +0.00315 | 1.0 | 0.513986013986014 | 1.0 |
| F2 | NFL_WR1_WR2_YD | 383 | 709 | 1.146 | 1.128 | 1.014 | [0.851, 1.180] | [0.844, 1.196] | -0.4705 | [-0.5558, -0.3835] | [-0.5590, -0.3753] | +0.00078 | 1.0 | 1.0 | 1.0 |
| F2 | NFL_WR1_TE_YD | 372 | 684 | 1.071 | 1.062 | 0.902 | [0.741, 1.054] | [0.745, 1.071] | -0.5288 | [-0.6131, -0.4494] | [-0.6110, -0.4407] | +0.00100 | 1.0 | 1.0 | 1.0 |
| F2 | NFL_WR1_WR2_REC | 380 | 701 | 1.089 | 1.078 | 1.021 | [0.915, 1.120] | [0.853, 1.195] | -0.4679 | [-0.5231, -0.4171] | [-0.5555, -0.3769] | +0.00023 | 1.0 | 1.0 | 1.0 |
| F2 | NFL_WR1_TE_REC | 370 | 668 | 0.977 | 0.980 | 0.946 | [0.828, 1.056] | [0.797, 1.109] | -0.5077 | [-0.5691, -0.4497] | [-0.5852, -0.4227] | -0.00011 | 1.0 | 1.0 | 1.0 |

## H-grid ROI by family (taker; F1 / F2)
| family | H | maker/taker | F1 ROI | F2 ROI | F1 q_grid | F2 q_grid |
|---|---:|---|---:|---:|---:|---:|
| NBA_REB_TOP2 | 0.618 | taker | -0.4084 | -0.4421 | 1.0 | 1.0 |
| NBA_REB_TOP2 | 0.618 | maker | -0.3958 | -0.4303 | 1.0 | 1.0 |
| NBA_REB_TOP2 | 0.7705 | taker | -0.2699 | -0.3115 | 1.0 | 1.0 |
| NBA_REB_TOP2 | 0.7705 | maker | -0.2506 | -0.2934 | 1.0 | 1.0 |
| NBA_REB_TOP2 | 0.9 | taker | -0.1544 | -0.2026 | 1.0 | 1.0 |
| NBA_REB_TOP2 | 0.9 | maker | -0.1285 | -0.1783 | 1.0 | 1.0 |
| NBA_REB_TOP2 | 0.966 | taker | -0.0964 | -0.1478 | 1.0 | 1.0 |
| NBA_REB_TOP2 | 0.966 | maker | -0.0667 | -0.1200 | 1.0 | 1.0 |
| NBA_AST_COPRIMARY | 0.618 | taker | -0.4578 | -0.4806 | 1.0 | 1.0 |
| NBA_AST_COPRIMARY | 0.618 | maker | -0.4462 | -0.4696 | 1.0 | 1.0 |
| NBA_AST_COPRIMARY | 0.7705 | taker | -0.3308 | -0.3589 | 1.0 | 1.0 |
| NBA_AST_COPRIMARY | 0.7705 | maker | -0.3131 | -0.3421 | 1.0 | 1.0 |
| NBA_AST_COPRIMARY | 0.9 | taker | -0.2251 | -0.2575 | 1.0 | 1.0 |
| NBA_AST_COPRIMARY | 0.9 | maker | -0.2012 | -0.2349 | 1.0 | 1.0 |
| NBA_AST_COPRIMARY | 0.966 | taker | -0.1719 | -0.2065 | 1.0 | 1.0 |
| NBA_AST_COPRIMARY | 0.966 | maker | -0.1446 | -0.1807 | 1.0 | 1.0 |
| NBA_PTS_TOP2_TIGHT | 0.618 | taker | -0.5356 | -0.3816 | 1.0 | 1.0 |
| NBA_PTS_TOP2_TIGHT | 0.618 | maker | -0.5257 | -0.3685 | 1.0 | 1.0 |
| NBA_PTS_TOP2_TIGHT | 0.7705 | taker | -0.4269 | -0.2369 | 1.0 | 1.0 |
| NBA_PTS_TOP2_TIGHT | 0.7705 | maker | -0.4118 | -0.2168 | 1.0 | 1.0 |
| NBA_PTS_TOP2_TIGHT | 0.9 | taker | -0.3364 | -0.1163 | 1.0 | 1.0 |
| NBA_PTS_TOP2_TIGHT | 0.9 | maker | -0.3160 | -0.0892 | 1.0 | 1.0 |
| NBA_PTS_TOP2_TIGHT | 0.966 | taker | -0.2908 | -0.0556 | 1.0 | 1.0 |
| NBA_PTS_TOP2_TIGHT | 0.966 | maker | -0.2675 | -0.0246 | 1.0 | 1.0 |
| NFL_WR1_WR2_YD | 0.618 | taker | -0.4120 | -0.4705 | 1.0 | 1.0 |
| NFL_WR1_WR2_YD | 0.618 | maker | -0.3995 | -0.4592 | 1.0 | 1.0 |
| NFL_WR1_WR2_YD | 0.7705 | taker | -0.2743 | -0.3466 | 1.0 | 1.0 |
| NFL_WR1_WR2_YD | 0.7705 | maker | -0.2552 | -0.3293 | 1.0 | 1.0 |
| NFL_WR1_WR2_YD | 0.9 | taker | -0.1595 | -0.2433 | 1.0 | 1.0 |
| NFL_WR1_WR2_YD | 0.9 | maker | -0.1339 | -0.2200 | 1.0 | 1.0 |
| NFL_WR1_WR2_YD | 0.966 | taker | -0.1018 | -0.1914 | 1.0 | 1.0 |
| NFL_WR1_WR2_YD | 0.966 | maker | -0.0724 | -0.1647 | 1.0 | 1.0 |
| NFL_WR1_TE_YD | 0.618 | taker | -0.3939 | -0.5288 | 1.0 | 1.0 |
| NFL_WR1_TE_YD | 0.618 | maker | -0.3811 | -0.5187 | 1.0 | 1.0 |
| NFL_WR1_TE_YD | 0.7705 | taker | -0.2520 | -0.4185 | 1.0 | 1.0 |
| NFL_WR1_TE_YD | 0.7705 | maker | -0.2324 | -0.4031 | 1.0 | 1.0 |
| NFL_WR1_TE_YD | 0.9 | taker | -0.1338 | -0.3266 | 1.0 | 1.0 |
| NFL_WR1_TE_YD | 0.9 | maker | -0.1073 | -0.3059 | 1.0 | 1.0 |
| NFL_WR1_TE_YD | 0.966 | taker | -0.0743 | -0.2804 | 1.0 | 1.0 |
| NFL_WR1_TE_YD | 0.966 | maker | -0.0440 | -0.2567 | 1.0 | 1.0 |
| NFL_WR1_WR2_REC | 0.618 | taker | -0.3907 | -0.4679 | 1.0 | 1.0 |
| NFL_WR1_WR2_REC | 0.618 | maker | -0.3781 | -0.4568 | 1.0 | 1.0 |
| NFL_WR1_WR2_REC | 0.7705 | taker | -0.2478 | -0.3432 | 1.0 | 1.0 |
| NFL_WR1_WR2_REC | 0.7705 | maker | -0.2285 | -0.3262 | 1.0 | 1.0 |
| NFL_WR1_WR2_REC | 0.9 | taker | -0.1287 | -0.2392 | 1.0 | 1.0 |
| NFL_WR1_WR2_REC | 0.9 | maker | -0.1027 | -0.2164 | 1.0 | 1.0 |
| NFL_WR1_WR2_REC | 0.966 | taker | -0.0688 | -0.1869 | 1.0 | 1.0 |
| NFL_WR1_WR2_REC | 0.966 | maker | -0.0391 | -0.1607 | 1.0 | 1.0 |
| NFL_WR1_TE_REC | 0.618 | taker | -0.4111 | -0.5077 | 1.0 | 1.0 |
| NFL_WR1_TE_REC | 0.618 | maker | -0.3989 | -0.4973 | 1.0 | 1.0 |
| NFL_WR1_TE_REC | 0.7705 | taker | -0.2731 | -0.3924 | 1.0 | 1.0 |
| NFL_WR1_TE_REC | 0.7705 | maker | -0.2544 | -0.3764 | 1.0 | 1.0 |
| NFL_WR1_TE_REC | 0.9 | taker | -0.1580 | -0.2963 | 1.0 | 1.0 |
| NFL_WR1_TE_REC | 0.9 | maker | -0.1328 | -0.2748 | 1.0 | 1.0 |
| NFL_WR1_TE_REC | 0.966 | taker | -0.1001 | -0.2480 | 1.0 | 1.0 |
| NFL_WR1_TE_REC | 0.966 | maker | -0.0713 | -0.2234 | 1.0 | 1.0 |

## Multiplicity
- Primary pre-registered family: 7 families x 2 folds x 3 endpoints (taker ROI at H=0.618, OOS lift>1, Brier delta<0).
- Primary tests=42, min p=0.017982017982017984, min BH q=0.46153846153846156, min Holm q=0.7552447552447553, BH<=0.05=0, Holm<=0.05=0.
- Secondary H-grid stress cells=112, min BH q=1.0, BH<=0.05=0, Holm<=0.05=0 (diagnostic only).

## F3 Dec-2026 zero-refit NBA forward sanity
- Forward NBA rows prepared=2232, gids=85; NFL unavailable (no NFL rows in forward file); tight-spread family skipped (no spread field in forward file).
- `NBA_REB_TOP2`: n=78, OOS L=1.110 CI date=[0.9606815670224423, 1.2623377991137932], CI gid=[0.967434215382496, 1.2561730432482534], ROI H=.618 taker=-0.2713, CI date=[-0.3721539496192248, -0.1708861290628666], CI gid=[-0.36767332836467753, -0.17634622191214888].
- `NBA_AST_COPRIMARY`: n=68, OOS L=0.949 CI date=[0.7352726212068592, 1.1415257410367758], CI gid=[0.7740575509567754, 1.115425601013635], ROI H=.618 taker=-0.3511, CI date=[-0.4976638418487126, -0.2277265460127908], CI gid=[-0.4729355914016859, -0.23484435118123448].
- `NBA_PTS_TOP2_TIGHT`: n=0 (insufficient, no claim).

## Gate verdicts
- **EDGE: False** — family passes if taker ROI at H=0.618 > 0 with both date & gid 95% CI > 0 AND BH q<=0.05 in BOTH F1 and F2.
- **DEPLOYABLE_FIX: False** — family passes if train-shrunk lift model beats independence on Brier AND log-loss with both date & gid 95% CI upper < 0 AND BH q<=0.05 in BOTH F1 and F2.
- `NBA_REB_TOP2`: EDGE=False, DEPLOYABLE_FIX=False.
- `NBA_AST_COPRIMARY`: EDGE=False, DEPLOYABLE_FIX=False.
- `NBA_PTS_TOP2_TIGHT`: EDGE=False, DEPLOYABLE_FIX=False.
- `NFL_WR1_WR2_YD`: EDGE=False, DEPLOYABLE_FIX=False.
- `NFL_WR1_TE_YD`: EDGE=False, DEPLOYABLE_FIX=False.
- `NFL_WR1_WR2_REC`: EDGE=False, DEPLOYABLE_FIX=False.
- `NFL_WR1_TE_REC`: EDGE=False, DEPLOYABLE_FIX=False.

## Limitations
- Historical combo ask is a proxy (product of single-leg ask proxies) with no observed multi-leg Kalshi quote; ROI is a translated-price calculation under the RFQ haircut H grid.
- NBA/NFL historical asks are sportsbook-consensus/translated proxies, not executable Kalshi order-book quotes.
- Forward F3 NBA file has sparse YES coverage and no team/spread fields; team and trailing stats are frozen from history, so F3 is sanity-only.
- Nov 28-29 dates excluded throughout.

## Artifacts
- `fbq357_mixed_direction_usage_target_substitution_yes_no_bundles.py`
- `fbq357_mixed_direction_usage_target_substitution_yes_no_bundles.json`
- `fbq357_mixed_direction_usage_target_substitution_yes_no_bundles.md`
