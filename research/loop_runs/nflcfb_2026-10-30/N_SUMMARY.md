# Wave N — NFL v4, 2026-10-30

**NO PROMOTION. NFL does not have a certified pass for weekend picks under the requested standard.** Current selected models/artifacts are retained. New daily forecasts are paper/research with cached current context. Shared serving files were not changed; see N_SHARED_HOOK.diff for proposed admission enforcement. CFB belongs to the separate CFB wave; Wave N makes no CFB promotion.

The selected-recipe weekly replay is now reproducible from source, rather than comparing candidates to retained raw OOF probabilities. It refits the actual CURRENT selected family/columns, its distribution and the existing receiving-yards signal recipe on strictly earlier PT dates. It scores exported serving probabilities (99-quantile discretization or exact PMF), not the smoother research CDF. No old Wave D diagnostics were repeated. All interval gains below are incumbent minus candidate: positive improves. 5,000 paired game-clustered draws. More/Less reliability deciles and ECE before/after are in N_RELIABILITY.csv and N_RESULTS.json. Fixed-contract outcomes are unchanged; no ranking/selection improvement is claimed.

## Operational parity and certification

Parity tolerance 1e-8: 852/1344 row/distribution checks pass. Two checks per forecast: loaded operational artifact and refit of the identical recipe at the original 2026-10-19 cutoff.

| Saved forecast | Mode | Passed / checked | Max export error |
|---|---|---:|---:|
| nfl_2026-10-22.json | loaded_artifact | 45 / 45 | 2.84217094304e-14 |
| nfl_2026-10-22.json | refit_original_cutoff | 45 / 45 | 2.84217094304e-14 |
| nfl_2026-10-25.json | loaded_artifact | 328 / 574 | 13.1231823173 |
| nfl_2026-10-25.json | refit_original_cutoff | 328 / 574 | 13.1231823173 |
| nfl_2026-10-29.json | loaded_artifact | 53 / 53 | 5.68434188608e-14 |
| nfl_2026-10-29.json | refit_original_cutoff | 53 / 53 | 5.68434188608e-14 |

October22 and29 exports match. October25, issued earlier on October21, does not fully match the current reconstructed path; that failed snapshot is retained, not dropped or relabelled a pass. Current raw-source revisions and the earlier signal/deployment state are not fully archived. Exact historical issued-before-quote publication receipts also remain incomplete. Consequently this is an auditable **selected-recipe counterfactual**, not a fully certified historical current-served replay; N_PREREG blocks promotion on parity failure even for a positive diagnostic CI.

The original saved feature panel stopped October19/week6. A free additive NFLverse stats endpoint now supplies October22–29 (completed week7 plus Thursday of week8); the old URL404 is cached. No Sunday/Monday week8 outcome is knowable on Friday. No missing future results were fabricated. `load_current` preserves the original observations and appends only newer, strictly prior PT dates. Source hashes and cutoffs are in N_REPLAY_MANIFEST.json.

## Available full bundle — primary real posted strikes

| Market / test season | affected n / games / dates | Brier gain [95% CI] | LL gain [95% CI] | ECE More before → after | Decision |
|---|---:|---|---|---|---|
| player_pass_yds / 2025 | 0 / 0 / 0 | unavailable | unavailable | unavailable | NO PROMOTION |
| player_pass_yds / 2026 | 6 / 2 / 2 | +0.002500 [+0.001650, +0.004200] | +0.007350 [+0.006781, +0.008489] | 25.833% → 24.333% | NO PROMOTION |
| player_pass_yds / pooled2025_2026 | 6 / 2 / 2 | +0.002500 [+0.001650, +0.004200] | +0.007350 [+0.006781, +0.008489] | 25.833% → 24.333% | NO PROMOTION |
| player_reception_yds / 2025 | 4642 / 195 / 48 | -0.000801 [-0.002732, +0.001161] | -0.002208 [-0.006479, +0.002050] | 6.909% → 7.097% | NO PROMOTION |
| player_reception_yds / 2026 | 37 / 2 / 2 | +0.013178 [+0.006709, +0.015915] | +0.030804 [+0.014112, +0.037866] | 21.797% → 19.419% | NO PROMOTION |
| player_reception_yds / pooled2025_2026 | 4679 / 197 / 50 | -0.000690 [-0.002599, +0.001236] | -0.001947 [-0.006087, +0.002280] | 6.825% → 7.049% | NO PROMOTION |
| player_receptions / 2025 | 2049 / 195 / 48 | -0.000245 [-0.000832, +0.000339] | -0.000614 [-0.001955, +0.000706] | 7.330% → 7.179% | NO PROMOTION |
| player_receptions / 2026 | 27 / 2 / 2 | +0.004628 [-0.002544, +0.008847] | +0.011910 [-0.005537, +0.022173] | 17.582% → 19.546% | NO PROMOTION |
| player_receptions / pooled2025_2026 | 2076 / 197 / 50 | -0.000182 [-0.000787, +0.000404] | -0.000451 [-0.001839, +0.000883] | 7.190% → 6.983% | NO PROMOTION |
| player_rush_yds / 2025 | 1792 / 193 / 48 | +0.000820 [-0.001205, +0.002827] | +0.002174 [-0.002414, +0.006708] | 10.419% → 10.437% | NO PROMOTION |
| player_rush_yds / 2026 | 7 / 2 / 2 | -0.009886 [-0.022133, -0.000700] | -0.022625 [-0.048147, -0.003483] | 32.500% → 53.071% | NO PROMOTION |
| player_rush_yds / pooled2025_2026 | 1799 / 195 / 50 | +0.000779 [-0.001215, +0.002770] | +0.002078 [-0.002407, +0.006651] | 10.392% → 10.468% | NO PROMOTION |
| targets6 / 2025 | 0 / 0 / 0 | unavailable | unavailable | unavailable | NO PROMOTION |
| targets6 / 2026 | 14 / 2 / 2 | +0.000659 [-0.002251, +0.002842] | +0.001317 [-0.004624, +0.005772] | 14.182% → 13.798% | NO PROMOTION |
| targets6 / pooled2025_2026 | 14 / 2 / 2 | +0.000659 [-0.002251, +0.002842] | +0.001317 [-0.004624, +0.005772] | 14.182% → 13.798% | NO PROMOTION |

2026 real strikes come from Wave D’s saved pregame posted-contract inventory, joined uniquely by normalized identity/date/market and checked against nflverse actuals. Their archived probabilities are NOT used. Coverage is only two games/two dates; it cannot stand in for a complete W1–8 quote panel. Historical real contracts are the existing odds-history exact-strike mapping. All contracts/game IDs are retained in the replay pickle files. Pseudo lines below test substantially more player-games but are not observed book strikes.

## Available full bundle — pseudo lines

| Market / test season | affected n / games / dates | Brier gain [95% CI] | LL gain [95% CI] | ECE More before → after | Decision |
|---|---:|---|---|---|---|
| player_pass_yds / 2025 | 445 / 269 / 62 | -0.001342 [-0.004568, +0.001753] | -0.002755 [-0.009619, +0.003899] | 6.520% → 4.900% | NO PROMOTION |
| player_pass_yds / 2026 | 166 / 101 / 22 | -0.000964 [-0.004320, +0.002332] | -0.002061 [-0.009326, +0.005024] | 8.542% → 11.946% | NO PROMOTION |
| player_pass_yds / pooled2025_2026 | 611 / 370 / 84 | -0.001240 [-0.003638, +0.001165] | -0.002567 [-0.007761, +0.002523] | 6.597% → 5.845% | NO PROMOTION |
| player_reception_yds / 2025 | 2772 / 285 / 64 | -0.000141 [-0.001509, +0.001253] | -0.000099 [-0.003066, +0.002904] | 4.538% → 4.336% | NO PROMOTION |
| player_reception_yds / 2026 | 915 / 108 / 23 | +0.000943 [-0.000820, +0.002635] | +0.002145 [-0.001559, +0.005794] | 5.181% → 5.084% | NO PROMOTION |
| player_reception_yds / pooled2025_2026 | 3687 / 393 / 87 | +0.000128 [-0.001007, +0.001276] | +0.000458 [-0.002025, +0.002953] | 4.330% → 4.297% | NO PROMOTION |
| player_receptions / 2025 | 3437 / 285 / 64 | -0.000024 [-0.000389, +0.000354] | -0.000074 [-0.000891, +0.000766] | 3.451% → 3.718% | NO PROMOTION |
| player_receptions / 2026 | 1199 / 108 / 23 | +0.000012 [-0.000545, +0.000608] | +0.000080 [-0.001161, +0.001431] | 2.231% → 2.564% | NO PROMOTION |
| player_receptions / pooled2025_2026 | 4636 / 393 / 87 | -0.000014 [-0.000311, +0.000306] | -0.000034 [-0.000702, +0.000675] | 2.056% → 2.259% | NO PROMOTION |
| player_rush_yds / 2025 | 1107 / 283 / 64 | -0.001141 [-0.002421, +0.000175] | -0.002173 [-0.004847, +0.000572] | 4.638% → 5.220% | NO PROMOTION |
| player_rush_yds / 2026 | 331 / 105 / 22 | +0.001270 [-0.000518, +0.003153] | +0.002794 [-0.000972, +0.006801] | 9.047% → 4.736% | NO PROMOTION |
| player_rush_yds / pooled2025_2026 | 1438 / 388 / 86 | -0.000586 [-0.001679, +0.000492] | -0.001030 [-0.003309, +0.001234] | 4.631% → 4.921% | NO PROMOTION |
| targets6 / 2025 | 2254 / 285 / 64 | +0.000071 [-0.000145, +0.000291] | +0.000166 [-0.000378, +0.000717] | 2.202% → 1.741% | NO PROMOTION |
| targets6 / 2026 | 772 / 108 / 23 | +0.000210 [-0.000092, +0.000514] | +0.000339 [-0.000399, +0.001079] | 5.824% → 5.781% | NO PROMOTION |
| targets6 / pooled2025_2026 | 3026 / 393 / 87 | +0.000106 [-0.000080, +0.000295] | +0.000210 [-0.000246, +0.000671] | 2.549% → 2.183% | NO PROMOTION |

## Every independent feature group, pooled 2025+2026

| Market / group / strike source | affected n / games / dates | Brier gain [95% CI] | LL gain [95% CI] | ECE More before → after | Decision |
|---|---:|---|---|---|---|
| player_pass_yds / form / real | 6 / 2 / 2 | -0.007433 [-0.020000, -0.001150] | -0.012615 [-0.040041, +0.001099] | 25.833% → 25.333% | NO PROMOTION |
| player_pass_yds / form / pseudo | 553 / 350 / 84 | -0.000676 [-0.002695, +0.001455] | -0.001448 [-0.005888, +0.003143] | 5.386% → 5.232% | NO PROMOTION |
| player_pass_yds / role / real | 3 / 1 / 1 | -0.002667 [unavailable] | -0.006442 [unavailable] | 12.833% → 13.833% | NO PROMOTION |
| player_pass_yds / role / pseudo | 80 / 75 / 34 | -0.000292 [-0.002668, +0.002116] | -0.000355 [-0.005825, +0.005181] | 13.200% → 13.600% | NO PROMOTION |
| player_pass_yds / shares / real | 0 / 0 / 0 | unavailable | unavailable | unavailable | NO PROMOTION |
| player_pass_yds / shares / pseudo | 140 / 121 / 53 | -0.003999 [-0.007673, -0.000546] | -0.008788 [-0.017532, -0.000832] | 6.150% → 6.657% | NO PROMOTION |
| player_pass_yds / defense / real | 4 / 2 / 2 | +0.005250 [+0.001800, +0.008700] | +0.009911 [+0.002242, +0.017580] | 19.750% → 19.750% | NO PROMOTION |
| player_pass_yds / defense / pseudo | 487 / 325 / 81 | +0.000729 [-0.000685, +0.002130] | +0.001666 [-0.001389, +0.004799] | 7.362% → 7.155% | NO PROMOTION |
| player_pass_yds / pace / real | 0 / 0 / 0 | unavailable | unavailable | unavailable | NO PROMOTION |
| player_pass_yds / pace / pseudo | 50 / 48 / 30 | +0.000488 [-0.002020, +0.003081] | +0.000641 [-0.004643, +0.006119] | 6.460% → 6.580% | NO PROMOTION |
| player_pass_yds / rest_home / real | 6 / 2 / 2 | +0.006933 [+0.005550, +0.009700] | +0.015341 [+0.013294, +0.019435] | 25.833% → 24.667% | NO PROMOTION |
| player_pass_yds / rest_home / pseudo | 257 / 203 / 69 | -0.002363 [-0.003962, -0.000798] | -0.004921 [-0.008368, -0.001493] | 4.932% → 5.111% | NO PROMOTION |
| player_pass_yds / injury_report / real | 4 / 2 / 2 | -0.004950 [-0.020600, +0.000267] | -0.010678 [-0.041243, -0.000490] | 22.250% → 23.750% | NO PROMOTION |
| player_pass_yds / injury_report / pseudo | 526 / 330 / 80 | +0.000183 [-0.002317, +0.002511] | +0.000207 [-0.005267, +0.005347] | 7.949% → 6.002% | NO PROMOTION |
| player_pass_yds / full_with_report / real | 4 / 2 / 2 | -0.008350 [-0.010900, -0.005800] | -0.014199 [-0.021826, -0.006572] | 17.750% → 17.250% | NO PROMOTION |
| player_pass_yds / full_with_report / pseudo | 638 / 371 / 86 | -0.001051 [-0.004117, +0.002019] | -0.002521 [-0.009193, +0.004237] | 6.014% → 4.561% | NO PROMOTION |
| player_reception_yds / form / real | 4311 / 197 / 50 | -0.000568 [-0.002220, +0.001054] | -0.001414 [-0.005093, +0.002199] | 6.979% → 7.847% | NO PROMOTION |
| player_reception_yds / form / pseudo | 3302 / 393 / 87 | -0.000249 [-0.001215, +0.000734] | -0.000466 [-0.002561, +0.001633] | 3.893% → 4.469% | NO PROMOTION |
| player_reception_yds / role / real | 1072 / 190 / 50 | -0.000427 [-0.001381, +0.000599] | -0.000928 [-0.002960, +0.001288] | 9.150% → 8.942% | NO PROMOTION |
| player_reception_yds / role / pseudo | 1113 / 365 / 82 | +0.000012 [-0.000705, +0.000746] | -0.000040 [-0.001603, +0.001580] | 5.362% → 5.441% | NO PROMOTION |
| player_reception_yds / shares / real | 3983 / 197 / 50 | -0.000255 [-0.001652, +0.001143] | -0.000934 [-0.003945, +0.002102] | 5.978% → 6.271% | NO PROMOTION |
| player_reception_yds / shares / pseudo | 3050 / 393 / 87 | +0.000984 [+0.000212, +0.001761] | +0.002092 [+0.000399, +0.003811] | 3.610% → 3.838% | NO PROMOTION |
| player_reception_yds / defense / real | 1323 / 194 / 50 | -0.000127 [-0.000883, +0.000636] | -0.000359 [-0.002050, +0.001309] | 7.687% → 7.047% | NO PROMOTION |
| player_reception_yds / defense / pseudo | 1454 / 377 / 84 | +0.000056 [-0.000573, +0.000660] | +0.000122 [-0.001223, +0.001421] | 6.183% → 6.006% | NO PROMOTION |
| player_reception_yds / pace / real | 747 / 180 / 49 | +0.000330 [-0.000634, +0.001283] | +0.000641 [-0.001409, +0.002686] | 6.259% → 5.896% | NO PROMOTION |
| player_reception_yds / pace / pseudo | 816 / 321 / 79 | -0.000056 [-0.000774, +0.000667] | -0.000180 [-0.001823, +0.001432] | 6.599% → 6.377% | NO PROMOTION |
| player_reception_yds / rest_home / real | 1921 / 191 / 48 | +0.000432 [-0.000646, +0.001557] | +0.000792 [-0.001547, +0.003225] | 7.964% → 7.375% | NO PROMOTION |
| player_reception_yds / rest_home / pseudo | 1855 / 380 / 86 | -0.000226 [-0.001061, +0.000679] | -0.000086 [-0.001937, +0.001965] | 4.991% → 4.825% | NO PROMOTION |
| player_reception_yds / injury_report / real | 5070 / 197 / 50 | +0.000124 [-0.001672, +0.001920] | +0.000553 [-0.003416, +0.004497] | 6.920% → 7.424% | NO PROMOTION |
| player_reception_yds / injury_report / pseudo | 4077 / 393 / 87 | +0.000666 [-0.000713, +0.002091] | +0.001465 [-0.001528, +0.004519] | 3.847% → 4.449% | NO PROMOTION |
| player_reception_yds / full_with_report / real | 4965 / 197 / 50 | -0.000506 [-0.003036, +0.002092] | -0.001296 [-0.006828, +0.004307] | 7.014% → 7.484% | NO PROMOTION |
| player_reception_yds / full_with_report / pseudo | 4041 / 393 / 87 | +0.000645 [-0.001122, +0.002530] | +0.001356 [-0.002419, +0.005433] | 3.756% → 3.959% | NO PROMOTION |
| player_receptions / form / real | 2076 / 197 / 50 | -0.000223 [-0.000539, +0.000101] | -0.000622 [-0.001331, +0.000098] | 7.190% → 7.038% | NO PROMOTION |
| player_receptions / form / pseudo | 4636 / 393 / 87 | -0.000059 [-0.000241, +0.000126] | -0.000184 [-0.000591, +0.000225] | 2.056% → 2.150% | NO PROMOTION |
| player_receptions / role / real | 2076 / 197 / 50 | +0.000025 [-0.000471, +0.000528] | +0.000118 [-0.001000, +0.001241] | 7.190% → 7.086% | NO PROMOTION |
| player_receptions / role / pseudo | 4636 / 393 / 87 | -0.000046 [-0.000309, +0.000222] | -0.000085 [-0.000668, +0.000515] | 2.056% → 2.222% | NO PROMOTION |
| player_receptions / shares / real | 2076 / 197 / 50 | -0.000087 [-0.000400, +0.000216] | -0.000293 [-0.000967, +0.000362] | 7.190% → 7.252% | NO PROMOTION |
| player_receptions / shares / pseudo | 4636 / 393 / 87 | +0.000067 [-0.000095, +0.000229] | +0.000127 [-0.000217, +0.000478] | 2.056% → 2.116% | NO PROMOTION |
| player_receptions / defense / real | 2076 / 197 / 50 | -0.000055 [-0.000194, +0.000080] | -0.000118 [-0.000433, +0.000194] | 7.190% → 7.075% | NO PROMOTION |
| player_receptions / defense / pseudo | 4636 / 393 / 87 | -0.000047 [-0.000122, +0.000025] | -0.000098 [-0.000267, +0.000062] | 2.056% → 2.082% | NO PROMOTION |
| player_receptions / pace / real | 2076 / 197 / 50 | -0.000045 [-0.000162, +0.000071] | -0.000082 [-0.000348, +0.000183] | 7.190% → 7.056% | NO PROMOTION |
| player_receptions / pace / pseudo | 4636 / 393 / 87 | +0.000030 [-0.000056, +0.000117] | +0.000074 [-0.000126, +0.000278] | 2.056% → 2.044% | NO PROMOTION |
| player_receptions / rest_home / real | 0 / 0 / 0 | unavailable | unavailable | unavailable | NO PROMOTION |
| player_receptions / rest_home / pseudo | 0 / 0 / 0 | unavailable | unavailable | unavailable | NO PROMOTION |
| player_receptions / injury_report / real | 2076 / 197 / 50 | +0.000277 [-0.000819, +0.001316] | +0.000964 [-0.001535, +0.003472] | 7.190% → 7.562% | NO PROMOTION |
| player_receptions / injury_report / pseudo | 4636 / 393 / 87 | +0.000188 [-0.000482, +0.000865] | +0.000360 [-0.001052, +0.001790] | 2.056% → 2.391% | NO PROMOTION |
| player_receptions / full_with_report / real | 2076 / 197 / 50 | +0.000162 [-0.001001, +0.001349] | +0.000735 [-0.001967, +0.003528] | 7.190% → 6.831% | NO PROMOTION |
| player_receptions / full_with_report / pseudo | 4636 / 393 / 87 | +0.000199 [-0.000485, +0.000865] | +0.000429 [-0.001038, +0.001846] | 2.056% → 2.535% | NO PROMOTION |
| player_rush_yds / form / real | 1265 / 189 / 48 | +0.000554 [-0.000814, +0.001911] | +0.001856 [-0.001229, +0.004902] | 12.215% → 12.806% | NO PROMOTION |
| player_rush_yds / form / pseudo | 1026 / 365 / 81 | +0.000157 [-0.000711, +0.001032] | +0.000379 [-0.001472, +0.002234] | 4.105% → 4.150% | NO PROMOTION |
| player_rush_yds / role / real | 840 / 186 / 49 | +0.000184 [-0.001142, +0.001520] | +0.000353 [-0.002774, +0.003443] | 6.875% → 7.193% | NO PROMOTION |
| player_rush_yds / role / pseudo | 694 / 329 / 79 | +0.000586 [-0.000263, +0.001428] | +0.001229 [-0.000600, +0.003030] | 4.127% → 4.713% | NO PROMOTION |
| player_rush_yds / shares / real | 778 / 181 / 45 | +0.001378 [-0.000028, +0.002798] | +0.003543 [+0.000421, +0.006730] | 11.076% → 11.949% | NO PROMOTION |
| player_rush_yds / shares / pseudo | 661 / 327 / 76 | +0.000421 [-0.000379, +0.001252] | +0.000788 [-0.000941, +0.002579] | 5.244% → 5.495% | NO PROMOTION |
| player_rush_yds / defense / real | 1514 / 193 / 50 | -0.000408 [-0.001851, +0.001062] | -0.000962 [-0.004259, +0.002434] | 10.468% → 10.779% | NO PROMOTION |
| player_rush_yds / defense / pseudo | 1174 / 385 / 87 | -0.000091 [-0.000923, +0.000719] | -0.000074 [-0.001827, +0.001677] | 6.224% → 5.222% | NO PROMOTION |
| player_rush_yds / pace / real | 1405 / 189 / 48 | +0.000038 [-0.001360, +0.001458] | +0.000929 [-0.002271, +0.004189] | 8.588% → 8.760% | NO PROMOTION |
| player_rush_yds / pace / pseudo | 1190 / 382 / 86 | -0.000776 [-0.001605, +0.000028] | -0.001519 [-0.003275, +0.000170] | 5.539% → 6.216% | NO PROMOTION |
| player_rush_yds / rest_home / real | 381 / 159 / 47 | -0.000301 [-0.001690, +0.001079] | -0.000500 [-0.003694, +0.002632] | 9.188% → 9.306% | NO PROMOTION |
| player_rush_yds / rest_home / pseudo | 345 / 237 / 74 | +0.000656 [-0.000406, +0.001669] | +0.001389 [-0.000936, +0.003589] | 8.372% → 7.735% | NO PROMOTION |
| player_rush_yds / injury_report / real | 1645 / 195 / 50 | +0.002902 [-0.000447, +0.006401] | +0.010227 [+0.001620, +0.019312] | 9.653% → 9.271% | NO PROMOTION |
| player_rush_yds / injury_report / pseudo | 1411 / 385 / 85 | +0.003635 [+0.001821, +0.005538] | +0.007471 [+0.003442, +0.011659] | 5.479% → 5.168% | NO PROMOTION |
| player_rush_yds / full_with_report / real | 1869 / 195 / 50 | +0.002902 [-0.000475, +0.006278] | +0.009722 [+0.001442, +0.018450] | 10.787% → 10.584% | NO PROMOTION |
| player_rush_yds / full_with_report / pseudo | 1503 / 387 / 86 | +0.002982 [+0.001040, +0.004899] | +0.006302 [+0.001995, +0.010501] | 4.720% → 4.575% | NO PROMOTION |
| targets6 / form / real | 14 / 2 / 2 | +0.000709 [+0.000493, +0.000871] | +0.001523 [+0.001057, +0.001873] | 14.182% → 13.424% | NO PROMOTION |
| targets6 / form / pseudo | 3026 / 393 / 87 | +0.000088 [-0.000052, +0.000232] | +0.000220 [-0.000114, +0.000569] | 2.549% → 2.394% | NO PROMOTION |
| targets6 / role / real | 14 / 2 / 2 | +0.001412 [+0.000757, +0.001902] | +0.002860 [+0.001539, +0.003851] | 14.182% → 14.001% | NO PROMOTION |
| targets6 / role / pseudo | 3026 / 393 / 87 | -0.000022 [-0.000076, +0.000029] | -0.000033 [-0.000179, +0.000111] | 2.549% → 2.479% | NO PROMOTION |
| targets6 / shares / real | 14 / 2 / 2 | +0.000453 [-0.001442, +0.001875] | +0.000920 [-0.002899, +0.003784] | 14.182% → 13.675% | NO PROMOTION |
| targets6 / shares / pseudo | 3026 / 393 / 87 | +0.000039 [-0.000090, +0.000168] | +0.000106 [-0.000209, +0.000422] | 2.549% → 2.230% | NO PROMOTION |
| targets6 / defense / real | 14 / 2 / 2 | -0.000008 [-0.000936, +0.000689] | -0.000017 [-0.001888, +0.001386] | 14.182% → 14.177% | NO PROMOTION |
| targets6 / defense / pseudo | 3026 / 393 / 87 | +0.000007 [-0.000045, +0.000062] | -0.000029 [-0.000179, +0.000122] | 2.549% → 2.464% | NO PROMOTION |
| targets6 / pace / real | 14 / 2 / 2 | +0.000119 [-0.000264, +0.000406] | +0.000233 [-0.000542, +0.000814] | 14.182% → 14.179% | NO PROMOTION |
| targets6 / pace / pseudo | 3026 / 393 / 87 | -0.000018 [-0.000055, +0.000017] | -0.000032 [-0.000130, +0.000063] | 2.549% → 2.419% | NO PROMOTION |
| targets6 / rest_home / real | 14 / 2 / 2 | -0.000098 [-0.002058, +0.001372] | -0.000282 [-0.004239, +0.002685] | 14.182% → 14.098% | NO PROMOTION |
| targets6 / rest_home / pseudo | 3026 / 393 / 87 | -0.000008 [-0.000059, +0.000040] | +0.000029 [-0.000108, +0.000159] | 2.549% → 2.442% | NO PROMOTION |
| targets6 / injury_report / real | 14 / 2 / 2 | +0.000895 [-0.002735, +0.005734] | +0.002205 [-0.005097, +0.011940] | 14.182% → 14.466% | NO PROMOTION |
| targets6 / injury_report / pseudo | 3026 / 393 / 87 | +0.000399 [-0.000030, +0.000863] | +0.001592 [+0.000223, +0.003107] | 2.549% → 2.350% | NO PROMOTION |
| targets6 / full_with_report / real | 14 / 2 / 2 | +0.001795 [+0.000540, +0.003468] | +0.004035 [+0.001647, +0.007219] | 14.182% → 14.194% | NO PROMOTION |
| targets6 / full_with_report / pseudo | 3026 / 393 / 87 | +0.000535 [+0.000075, +0.001038] | +0.001911 [+0.000452, +0.003561] | 2.549% → 2.201% | NO PROMOTION |

Independent groups: form=L3/L5 shrunk contrasts for seven production/volume stats; role=L3–L8 snaps and explicitly labelled routes proxy; shares=target/air-yards-share contrasts; defense=prior position allowed rate shrunk with50 exposures; pace=prior plays/pass fraction; rest_home=rest/short/bye/home. “full” means this available bundle only, not every requested feature. Injury-report/full-with-report are separate designation sensitivities: pregame status fields exist but historical publication timestamps do not. The archive’s final actual starter and box-derived inactive membership never enter.

Missing certified groups: kickoff forecast history issued before the prop capture; historical current/open game-line capture times for prop game script/movement; announced starting-QB changes; true measured routes/neutral-situation pass rate; verified itineraries; new-team paired incumbent forecasts. These have eligible certified n/games/dates=0/0/0 and unavailable CIs/ECE. Movers retain explanatory prior-team form but remain incumbent abstentions until a separately validated admission model exists. None are claimed implemented in the predictive mean. Current venue-city forecast, current lines and movement are cached and disclosed live as context.

## Current model vs observed no-vig prop market

| Market | n / games / dates | incumbent minus-market LL advantage [95% CI] | full minus-market LL advantage [95% CI] |
|---|---:|---|---|
| player_pass_yds | 0 / 0 / 0 | unavailable | unavailable |
| player_reception_yds | 5658 / 195 / 48 | -0.018142 [-0.032131, -0.004356] | -0.019954 [-0.034261, -0.005990] |
| player_receptions | 2049 / 195 / 48 | -0.017534 [-0.031323, -0.004201] | -0.018148 [-0.032090, -0.004792] |
| player_rush_yds | 2366 / 193 / 48 | -0.033092 [-0.060683, -0.005569] | -0.031446 [-0.058725, -0.004067] |
| targets6 | 0 / 0 / 0 | unavailable | unavailable |

The sign here is market loss minus model loss (positive favors model); same exact contracts. Missing 2026 paired no-vig prices are excluded, not imputed .5. A candidate gain vs incumbent does not establish superiority to market.

## NFL game lines vs observed paired no-vig market

| Market / season | n / games / dates | Brier gain [95% CI] | LL gain [95% CI] | ECE before → after | Decision |
|---|---:|---|---|---|---|
| h2h / 2025 | 284 / 284 / 64 | -0.016202 [-0.026254, -0.006453] | -0.038727 [-0.061368, -0.016857] | 4.651% → 4.919% | NO GO |
| h2h / 2026 | 107 / 107 / 23 | +0.004292 [-0.013763, +0.021659] | +0.013816 [-0.025464, +0.051415] | 6.102% → 7.898% | NO GO |
| h2h / pooled | 391 / 391 / 87 | -0.010593 [-0.019521, -0.001679] | -0.024349 [-0.044500, -0.004729] | 3.317% → 5.572% | NO GO |
| spreads / 2025 | 284 / 284 / 64 | -0.001558 [-0.003902, +0.000858] | -0.003121 [-0.007816, +0.001714] | 0.613% → 1.605% | NO GO |
| spreads / 2026 | 102 / 102 / 22 | +0.001395 [-0.002385, +0.005118] | +0.002792 [-0.004773, +0.010244] | 7.784% → 7.141% | NO GO |
| spreads / pooled | 386 / 386 / 86 | -0.000778 [-0.002771, +0.001248] | -0.001559 [-0.005547, +0.002496] | 1.606% → 2.959% | NO GO |
| totals / 2025 | 285 / 285 / 64 | -0.000820 [-0.003356, +0.001684] | -0.001643 [-0.006720, +0.003373] | 1.908% → 3.494% | NO GO |
| totals / 2026 | 108 / 108 / 23 | -0.004221 [-0.008161, -0.000292] | -0.008455 [-0.016339, -0.000588] | 5.471% → 13.572% | NO GO |
| totals / pooled | 393 / 393 / 87 | -0.001754 [-0.003948, +0.000478] | -0.003515 [-0.007909, +0.000955] | 1.921% → 6.264% | NO GO |

Team totals: no native classifier; n0, no metrics, NO GO. Game comparisons exclude pushes/ties and require actual paired prices; synthesized -110 prices do not count as observed. Weekly refits reuse the frozen selected recipe, not final fitted artifacts. Historical closing capture times remain unverified. No NFL game model is authorized into picks by this wave.

## Same calibration standard as NBA/NHL

| Sport / current reference | n / games | Brier | Log loss | ECE | Market LL |
|---|---:|---:|---:|---:|---:|
| NBA scorecard model | 21105 / 54 | 0.246513 | 0.697191 | 7.570% | 0.666675 |
| NHL scorecard model | 3377 / 42 | 0.255200 | 0.709048 | 6.561% | 0.659902 |
| NFL scorecard model | 238 / 2 | 0.247438 | 0.688689 | 17.682% | 0.642219 |
| NBA B current-recipe affected reference | 3298 / 28 | 0.241018 | 0.677819 | 3.134% | unavailable on that cohort |
| NHL E repaired live affected reference | 1720 / 18 | 0.227950 | 0.646574 | 3.701% | unavailable on that cohort |

Scorecard values are a descriptive captured snapshot, not paired equal-cohort comparisons: model/market counts differ, repeated snapshots and model versions mix, and sports cover different games. Do not subtract these LL columns as a validated market gain. B/E current-recipe references have different cohorts too. NHL E cleared its stated paired current-incumbent gate; NBA B combined did not. NFL has NOT met the requested standard just because it computes similar input names. list_model_calibration.json was observed containing a transient `nba-test` single-row artifact during concurrent testing; N_CALIBRATION_REFERENCE.json preserves exactly what was read, and it is not used as authoritative sport calibration.

## Weekend outputs and go/no-go

| Market | Nov1 / Nov2 picks | Why |
|---|---|---|
| player_pass_yds | NO GO under Wave N gate | No certified joint pass; retain incumbent as research reference |
| player_reception_yds | NO GO under Wave N gate | No certified joint pass; retain incumbent as research reference |
| player_receptions | NO GO under Wave N gate | No certified joint pass; retain incumbent as research reference |
| player_rush_yds | NO GO under Wave N gate | No certified joint pass; retain incumbent as research reference |
| targets6 | NO GO under Wave N gate | No certified joint pass; retain incumbent as research reference |
| moneyline | NO GO under Wave N gate | No certified joint pass; retain incumbent as research reference |
| spread | NO GO under Wave N gate | No certified joint pass; retain incumbent as research reference |
| total | NO GO under Wave N gate | No certified joint pass; retain incumbent as research reference |
| team_total | NO GO under Wave N gate | No certified joint pass; retain incumbent as research reference |

Current public schedule/lines and venue-city weather forecasts are cached, with receipt times. Weather is the forecast fetched before kickoff, not observed outcome weather; coordinates are city-center approximations where ESPN omits stadium coordinates. Indoor forecasts are excluded and roof uncertainty remains explicit. Each player and each market has `inputs`: L3/L5/season form, snap%, target/air-yards share, routes proxy, prior opponent rank, current implied total/spread/movement, wind/temp/precip, rest/bye/home, adjustment flags and unknown QB/travel context. `selected_model_columns` states what actually affects the mean; extra context has no unvalidated bump. Existing files are never overwritten; output helper uses exclusive creation and a timestamped suffix when both base and _v4 already exist.

- `data/predictions/nfl_2026-11-01_v4.json`: 12 games, 286 players, 588 forecasts; generated 2026-10-30T23:57:30.640456+00:00.
- `data/predictions/nfl_2026-11-01_v4_20261031T000613764577Z.json`: 12 games, 286 players, 588 forecasts; generated 2026-10-31T00:06:13.760365+00:00.
- `data/predictions/nfl_2026-11-01_v4_20261031T002037435870Z.json`: 12 games, 286 players, 588 forecasts; generated 2026-10-31T00:20:37.432084+00:00.
- `data/predictions/nfl_2026-11-01_v4_20261031T002454334285Z.json`: 12 games, 286 players, 588 forecasts; generated 2026-10-31T00:24:54.331203+00:00.
- `data/predictions/nfl_2026-11-01_v4_20261031T002456113367Z.json`: 12 games, 286 players, 588 forecasts; generated 2026-10-31T00:24:56.110359+00:00.
- `data/predictions/nfl_2026-11-02_v4.json`: 1 games, 27 players, 50 forecasts; generated 2026-10-30T23:59:33.688683+00:00.
- `data/predictions/nfl_2026-11-02_v4_20261031T002144981295Z.json`: 1 games, 27 players, 50 forecasts; generated 2026-10-31T00:21:44.978433+00:00.

No predictive promotion means no NFL_V4 kill switch or PROMOTED changelog entry. No existing list, bet file, DB row, shared serving file, routine/cron or process was modified. Full start/end suite results are in N_PYTEST_initial.log / N_PYTEST_final.log; own checks N_PYTEST_own.log. N_FILES_CHANGED.txt is the exact wave-owned manifest.

Incomplete: a full archived-source-certified current-incumbent replay (October25 mismatch remains), future week8 outcomes, a full 2026 real quote panel, historical timed weather/line/QB/injury issuance, verified travel and validated mover admission. No CFB work is claimed by Wave N. Deadline respected; no betting or profitability claim.

## Final review and verification — 2026-10-30 PT

Start suite: **1663 passed, 1 skipped, 58 subtests passed** (91.85s). End suite: **1702 passed, 1 skipped, 58 subtests passed** (100.62s); concurrent workers added tests in the meantime. Own NFL tests: **9 passed**. Proposed shared diff passes `git apply --check`; it was **not applied**. No automatic shared admission block is claimed. Existing shared consumers can still serve their incumbent until the operator applies the proposed hook; new forecast `research-paper` metadata alone is not an enforced serving gate.

`N_WEEKEND_OUTPUTS.json` is the authoritative reviewed-output index, with SHA-256, source completeness, games/players/forecasts and explicit `picks_allowed=false`. It selects the latest timestamped sidecar because both unsuffixed forecasts existed from another worker and this wave preserved them. All prior wave-owned forecast versions are retained in the exact manifest.

A promising diagnostic is disclosed: receiving-yard share trends on pseudo lines improve pooled Brier by +0.000983803 [0.000212026,0.001760835] and LL by +0.002092442 [0.000399218,0.003810655], n3050/393games; 2026 point gains also improve. The actual posted-strike counterpart fails: n3983/197games, Brier −0.000255436 [−0.001651629,+0.001142674], LL −0.000933532 [−0.003944659,+0.002101641], ECE5.978%→6.271%. It is not promoted. Targets full-with-injury-report pseudo gains also clear both marginal CIs but lack a 2025 real-line target contract panel and certified report issuance. Tiny passing/target real cells with favorable CIs lack both required test seasons and cannot authorize promotion. Missing/unchanged cells are not successes.

Current uncalibrated incumbent **loses to the actual no-vig prop market** on common 2025 strikes: receptions LL0.692967 vs market0.675433 (market advantage0.017534); receiving yards0.710268 vs0.692126 (0.018142); rushing yards0.726431 vs0.693338 (0.033092). All three model-minus-market loss disadvantages have positive clustered intervals. These comparisons independently support the weekend NO GO, beyond the failed archived-parity certification.

Source/date audit: 7548 schedule rows, 259 missing clock strings, zero Eastern-game-date/PT-date disagreements where kickoff clock exists. `N_SOURCE_AUDIT.json` retains hashes of selected artifacts, source feature snapshot, exact-contract mapping and serving transforms. Current football PBP context remains the incumbent cache rather than a fully refreshed feed. Historical weather sample acquisition succeeded, but no historical issued-before-prop-capture forecast receipts were manufactured from it. Snap/target shares are fractions; wind mph, temperature Fahrenheit and hourly precipitation mm. Current injury evidence and prior share of reported-absent teammates are explanatory; `injuries_adjusted=false` states the actual predictive behavior.

No predictive model, selection rule, or NFL_V4 switch was promoted. Dated NO PROMOTION metrics were appended (not rewritten) to NEGATIVE_RESULTS and CHANGELOG. CFB remains outside Wave N ownership. Finished before the 23:30 PT hard stop.
