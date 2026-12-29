# FBQ-300: Extreme-Rung Alt-Line Teammate Pairs Away from the 50/50 Max-Fee Zone

- Generated: 2026-12-23T04:45:31-0800 | seed=3002026 | B=1000
- Read-only sources: `fs_nba_base.parquet`, `fs_parlay_legs.parquet`, `corr_legs.parquet`, `rfq_fills.csv`, `data/real_kalshi_combos.jsonl`.
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 Dec-2026 real-ask zero-refit sanity. Nov 28-29 excluded.
- Observed Kalshi RFQ haircut h_emp (n_legs<=10) = 0.9660 (tax multiplier 1.0351x); combo price = clip(ask_prod / h, 0.01, 0.99).
- Roles from strictly lagged t<game_date rolling stats (W=10, min=3 apps): playmaker=max lag AST, scorer=max lag PTS (distinct), big1/big2=top-2 lag REB.
- Alt-rung panel: 656992 NBA pts/reb/ast rows; side-prob minimum 0.2883; rungs with p<=0.30 = 4, 0.40<=p<=0.60 = 151614, p>=0.75 = 344243.
- **Data-coverage finding:** the role-player alt ladders do not extend down to p_leg<=0.30, so the `extreme_low` regime has no eligible pairs. It is reported as not evaluable and an exploratory `lowest_avail` regime is added.

## Primary F1/F2 results by family and regime

| Family | Regime | Fold | n | games | obs q | exp prod | lift | lift 95% CI (gid / date) | taker ROI | taker CI (gid / date) | maker ROI | h_crit |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---:|---:|
| pg_ast_yes_scorer_pts_yes | extreme_low | F1 | 0 | - | - | - | - | - | - | - | - | - |
| pg_ast_yes_scorer_pts_yes | extreme_low | F2 | 0 | - | - | - | - | - | - | - | - | - |
| pg_ast_yes_scorer_pts_yes | mid_50 | F1 | 861 | 432 | 0.2404 | 0.2510 | 0.9580 | [0.8492,1.0854] / [0.8426,1.0791] | -0.2349 | [-0.3226,-0.1336] / [-0.3269,-0.1386] | -0.2098 | 1.2896 |
| pg_ast_yes_scorer_pts_yes | mid_50 | F2 | 846 | 427 | 0.2435 | 0.2502 | 0.9731 | [0.8567,1.0891] / [0.8532,1.0895] | -0.2252 | [-0.3174,-0.1331] / [-0.3205,-0.1321] | -0.1997 | 1.2719 |
| pg_ast_yes_scorer_pts_yes | cushion_high | F1 | 738 | 427 | 0.6829 | 0.7221 | 0.9457 | [0.9005,0.9938] / [0.9034,0.9870] | -0.0702 | [-0.1146,-0.0229] / [-0.1119,-0.0296] | -0.0573 | 1.0412 |
| pg_ast_yes_scorer_pts_yes | cushion_high | F2 | 739 | 422 | 0.7185 | 0.7211 | 0.9964 | [0.9539,1.0435] / [0.9509,1.0388] | -0.0156 | [-0.0577,0.0308] / [-0.0605,0.0263] | -0.0020 | 0.9818 |
| pg_ast_yes_scorer_pts_yes | lowest_avail | F1 | 864 | 433 | 0.2350 | 0.2473 | 0.9501 | [0.8343,1.0596] / [0.8284,1.0741] | -0.2466 | [-0.3383,-0.1599] / [-0.3432,-0.1483] | -0.2216 | 1.3111 |
| pg_ast_yes_scorer_pts_yes | lowest_avail | F2 | 847 | 427 | 0.2432 | 0.2480 | 0.9807 | [0.8624,1.1009] / [0.8690,1.0978] | -0.2223 | [-0.3161,-0.1270] / [-0.3111,-0.1294] | -0.1966 | 1.2668 |
| pg_ast_no_scorer_pts_no | extreme_low | F1 | 0 | - | - | - | - | - | - | - | - | - |
| pg_ast_no_scorer_pts_no | extreme_low | F2 | 0 | - | - | - | - | - | - | - | - | - |
| pg_ast_no_scorer_pts_no | mid_50 | F1 | 860 | 432 | 0.3035 | 0.2563 | 1.1839 | [1.0544,1.3000] / [1.0556,1.3179] | -0.0509 | [-0.1549,0.0411] / [-0.1533,0.0571] | -0.0203 | 1.0215 |
| pg_ast_no_scorer_pts_no | mid_50 | F2 | 844 | 427 | 0.2737 | 0.2534 | 1.0801 | [0.9601,1.1896] / [0.9553,1.2003] | -0.1383 | [-0.2343,-0.0503] / [-0.2371,-0.0423] | -0.1103 | 1.1334 |
| pg_ast_no_scorer_pts_no | cushion_high | F1 | 854 | 433 | 0.7166 | 0.7477 | 0.9585 | [0.9200,0.9991] / [0.9179,0.9987] | -0.0575 | [-0.0954,-0.0177] / [-0.0974,-0.0180] | -0.0450 | 1.0267 |
| pg_ast_no_scorer_pts_no | cushion_high | F2 | 836 | 425 | 0.7177 | 0.7550 | 0.9506 | [0.9111,0.9924] / [0.9074,0.9926] | -0.0610 | [-0.1000,-0.0198] / [-0.1038,-0.0196] | -0.0485 | 1.0306 |
| pg_ast_no_scorer_pts_no | lowest_avail | F1 | 864 | 433 | 0.3009 | 0.2524 | 1.1921 | [1.0687,1.3248] / [1.0561,1.3211] | -0.0519 | [-0.1505,0.0536] / [-0.1601,0.0503] | -0.0210 | 1.0227 |
| pg_ast_no_scorer_pts_no | lowest_avail | F2 | 847 | 427 | 0.2739 | 0.2518 | 1.0878 | [0.9640,1.2162] / [0.9694,1.2152] | -0.1354 | [-0.2336,-0.0332] / [-0.2292,-0.0343] | -0.1072 | 1.1292 |
| big1_reb_yes_teammate_big2_reb_no | extreme_low | F1 | 0 | - | - | - | - | - | - | - | - | - |
| big1_reb_yes_teammate_big2_reb_no | extreme_low | F2 | 0 | - | - | - | - | - | - | - | - | - |
| big1_reb_yes_teammate_big2_reb_no | mid_50 | F1 | 856 | 432 | 0.3084 | 0.2524 | 1.2221 | [1.1046,1.3376] / [1.0893,1.3607] | -0.0237 | [-0.1180,0.0684] / [-0.1294,0.0865] | 0.0083 | 0.9911 |
| big1_reb_yes_teammate_big2_reb_no | mid_50 | F2 | 836 | 427 | 0.2560 | 0.2541 | 1.0074 | [0.8800,1.1287] / [0.8952,1.1225] | -0.1963 | [-0.2981,-0.0991] / [-0.2856,-0.1042] | -0.1702 | 1.2220 |
| big1_reb_yes_teammate_big2_reb_no | cushion_high | F1 | 855 | 432 | 0.7205 | 0.7587 | 0.9496 | [0.9121,0.9885] / [0.9087,0.9917] | -0.0665 | [-0.1034,-0.0282] / [-0.1067,-0.0250] | -0.0542 | 1.0368 |
| big1_reb_yes_teammate_big2_reb_no | cushion_high | F2 | 841 | 427 | 0.7146 | 0.7640 | 0.9353 | [0.8945,0.9771] / [0.8947,0.9748] | -0.0763 | [-0.1167,-0.0351] / [-0.1165,-0.0374] | -0.0642 | 1.0482 |
| big1_reb_yes_teammate_big2_reb_no | lowest_avail | F1 | 857 | 432 | 0.3022 | 0.2484 | 1.2167 | [1.0973,1.3324] / [1.0808,1.3450] | -0.0343 | [-0.1288,0.0574] / [-0.1421,0.0671] | -0.0025 | 1.0028 |
| big1_reb_yes_teammate_big2_reb_no | lowest_avail | F2 | 841 | 427 | 0.2533 | 0.2509 | 1.0095 | [0.8955,1.1364] / [0.8891,1.1239] | -0.1993 | [-0.2898,-0.0984] / [-0.2944,-0.1089] | -0.1731 | 1.2269 |

## Regime gradients (paired cluster bootstrap, vs mid_50)

| Family | Gradient | Fold | metric | point | 95% CI gid | 95% CI date |
|---|---|---|---|---:|---|---|
| pg_ast_yes_scorer_pts_yes | cushion_high-mid_50 | F1 | lift | -0.0123 | [-0.1144,0.1042] | [-0.1183,0.1011] |
| pg_ast_yes_scorer_pts_yes | cushion_high-mid_50 | F1 | roi_taker | 0.1647 | [0.0733,0.2543] | [0.0753,0.2518] |
| pg_ast_yes_scorer_pts_yes | lowest_avail-mid_50 | F1 | lift | -0.0079 | [-0.0291,0.0115] | [-0.0295,0.0103] |
| pg_ast_yes_scorer_pts_yes | lowest_avail-mid_50 | F1 | roi_taker | -0.0117 | [-0.0305,0.0037] | [-0.0295,0.0028] |
| pg_ast_yes_scorer_pts_yes | cushion_high-mid_50 | F2 | lift | 0.0233 | [-0.0858,0.1378] | [-0.0927,0.1345] |
| pg_ast_yes_scorer_pts_yes | cushion_high-mid_50 | F2 | roi_taker | 0.2095 | [0.1236,0.2971] | [0.1179,0.2945] |
| pg_ast_yes_scorer_pts_yes | lowest_avail-mid_50 | F2 | lift | 0.0076 | [0.0042,0.0111] | [0.0041,0.0114] |
| pg_ast_yes_scorer_pts_yes | lowest_avail-mid_50 | F2 | roi_taker | 0.0028 | [0.0008,0.0048] | [0.0007,0.0047] |
| pg_ast_no_scorer_pts_no | cushion_high-mid_50 | F1 | lift | -0.2254 | [-0.3378,-0.1086] | [-0.3372,-0.1127] |
| pg_ast_no_scorer_pts_no | cushion_high-mid_50 | F1 | roi_taker | -0.0066 | [-0.1048,0.0790] | [-0.0960,0.0855] |
| pg_ast_no_scorer_pts_no | lowest_avail-mid_50 | F1 | lift | 0.0082 | [-0.0095,0.0254] | [-0.0094,0.0257] |
| pg_ast_no_scorer_pts_no | lowest_avail-mid_50 | F1 | roi_taker | -0.0010 | [-0.0150,0.0125] | [-0.0166,0.0129] |
| pg_ast_no_scorer_pts_no | cushion_high-mid_50 | F2 | lift | -0.1295 | [-0.2342,-0.0165] | [-0.2427,-0.0253] |
| pg_ast_no_scorer_pts_no | cushion_high-mid_50 | F2 | roi_taker | 0.0774 | [-0.0153,0.1553] | [-0.0117,0.1643] |
| pg_ast_no_scorer_pts_no | lowest_avail-mid_50 | F2 | lift | 0.0077 | [-0.0115,0.0254] | [-0.0116,0.0259] |
| pg_ast_no_scorer_pts_no | lowest_avail-mid_50 | F2 | roi_taker | 0.0030 | [-0.0109,0.0177] | [-0.0120,0.0185] |
| big1_reb_yes_teammate_big2_reb_no | cushion_high-mid_50 | F1 | lift | -0.2726 | [-0.3861,-0.1706] | [-0.4084,-0.1567] |
| big1_reb_yes_teammate_big2_reb_no | cushion_high-mid_50 | F1 | roi_taker | -0.0428 | [-0.1338,0.0489] | [-0.1364,0.0516] |
| big1_reb_yes_teammate_big2_reb_no | lowest_avail-mid_50 | F1 | lift | -0.0054 | [-0.0240,0.0117] | [-0.0262,0.0111] |
| big1_reb_yes_teammate_big2_reb_no | lowest_avail-mid_50 | F1 | roi_taker | -0.0107 | [-0.0275,0.0038] | [-0.0274,0.0022] |
| big1_reb_yes_teammate_big2_reb_no | cushion_high-mid_50 | F2 | lift | -0.0720 | [-0.1825,0.0366] | [-0.1934,0.0369] |
| big1_reb_yes_teammate_big2_reb_no | cushion_high-mid_50 | F2 | roi_taker | 0.1200 | [0.0199,0.2101] | [0.0230,0.2111] |
| big1_reb_yes_teammate_big2_reb_no | lowest_avail-mid_50 | F2 | lift | 0.0021 | [-0.0161,0.0183] | [-0.0155,0.0203] |
| big1_reb_yes_teammate_big2_reb_no | lowest_avail-mid_50 | F2 | roi_taker | -0.0030 | [-0.0184,0.0113] | [-0.0192,0.0103] |

## F3 Dec-2026 real-ask sanity check (zero-refit, secondary)

| Family | Regime | n | games | lift | taker ROI | h_crit |
|---|---|---:|---:|---:|---:|---:|
| pg_ast_yes_scorer_pts_yes | extreme_low | 0 | - | - | - | - |
| pg_ast_yes_scorer_pts_yes | mid_50 | 0 | - | - | - | - |
| pg_ast_yes_scorer_pts_yes | cushion_high | 83 | 49 | 1.0934 | 0.0592 | 0.9077 |
| pg_ast_yes_scorer_pts_yes | lowest_avail | 90 | 52 | 1.0835 | 0.0424 | 0.9248 |
| pg_ast_no_scorer_pts_no | extreme_low | 0 | - | - | - | - |
| pg_ast_no_scorer_pts_no | mid_50 | 1 | - | - | - | - |
| pg_ast_no_scorer_pts_no | cushion_high | 96 | 54 | 0.8742 | -0.1391 | 1.1283 |
| pg_ast_no_scorer_pts_no | lowest_avail | 103 | 54 | 0.9633 | -0.0460 | 1.0144 |
| big1_reb_yes_teammate_big2_reb_no | extreme_low | 0 | - | - | - | - |
| big1_reb_yes_teammate_big2_reb_no | mid_50 | 0 | - | - | - | - |
| big1_reb_yes_teammate_big2_reb_no | cushion_high | 90 | 51 | 0.9362 | -0.0820 | 1.0576 |
| big1_reb_yes_teammate_big2_reb_no | lowest_avail | 99 | 52 | 0.9275 | -0.0941 | 1.0705 |

## Multiplicity and gates

- Tests: 156; BH q<=0.05: 16; Holm p<=0.05: 0; min BH q=0.017316017316017316; min Holm p=0.15584415584415584.
- EDGE cells: none.
- DEPLOYABLE FIX gradients: ['pg_ast_yes_scorer_pts_yes|cushion_high_minus_mid_50|metric=roi_taker'].
- Verdict: **DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=True).

## Notes
- `extreme_low` (p_leg<=0.30) is infeasible on the role-player alt ladders in `fs_parlay_legs.parquet`; `lowest_avail` is an exploratory proxy using each role leg's lowest-available fair rung and is included in the full multiplicity family.
- Historical `fs_parlay_legs` asks are proxy/book prices (never an executable EDGE price); F3 Dec-2026 real-ask is a secondary sanity check only.
- DEPLOYABLE FIX (if any) means significantly improved post-fee ROI or lift vs the mid_50 baseline on the full regime universe; it does not by itself imply positive ROI.
- No raw prediction dumps were written; only this JSON/MD report and script.
- No SQLite opened, no live endpoints, no bets, no credentials, no git push.
