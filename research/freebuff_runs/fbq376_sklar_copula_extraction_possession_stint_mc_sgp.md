# FBQ-376 — Sklar-Theorem Empirical Copula Extraction from Possession/Stint MC (NBA & NHL)

- Verdict: **NO EDGE**
- Generated: 2026-12-23T14:15:06-0800
- N_SIM=300 smoke=True seed=3762026
- Hypothesis: Sklar/IPF rank-copula extraction from FBQ-367 possession/stint MC decouples structural dependence from marginal miscalibration

## Method
- Reused FBQ-367 possession/stint MC (NBA 12x4-min stints, NHL 6x10-min stints+EN/OT) to generate N trajectories per game.
- Extracted empirical copula dependence by rank-quantile matching: for each pair, set simulated count threshold T so P(sim >= T)=B1 market marginal, then P_sklar(A,B)=mean(1[simA>=TA]*1[simB>=TB]).
- This anchors marginals to B1 exactly (zero marginal Brier penalty) and isolates structural joint dependence.
- Baselines: independence B1(A)*B1(B), Gaussian copula (rho from Kendall tau on train sim), Student-t (train rho, nu profiled), Clayton/Gumbel (tau-mapped).
- Folds: F1 train 2023-24->test 2024-25; F2 train 2023-24..2024-25->test 2025-26. Nov28-29 excluded. Game/date-cluster bootstrap B=1000. BH+Holm.

## Pair-type summary (OOS)
### NBA F1 teammate_pairs
- n_pairs=500 games=20 dates=20 mean_y_joint=0.2300 mean_p_ind=0.2471 mean_p_sklar=0.3782 mean_lift=1.5253 pct_lift>1.05=0.966 tau=0.0121 lambda_L=0.0584 lambda_U=0.1006
- sklar: dBrier=+0.037330 gidCI=[-0.00240, +0.08367] dateCI=[-0.00019, +0.08401] dLL=+0.169023 gidCI=[-0.00814, +0.46557] dateCI=[-0.00923, +0.44575]
- gauss: dBrier=+0.000132 gidCI=[-0.00063, +0.00082] dateCI=[-0.00061, +0.00093] dLL=+0.000165 gidCI=[-0.00197, +0.00223] dateCI=[-0.00228, +0.00234]
- t: dBrier=+0.000545 gidCI=[-0.00052, +0.00169] dateCI=[-0.00050, +0.00169] dLL=+0.001272 gidCI=[-0.00188, +0.00399] dateCI=[-0.00132, +0.00404]
- clayton: dBrier=+0.000080 gidCI=[-0.00065, +0.00081] dateCI=[-0.00074, +0.00080] dLL=+0.000037 gidCI=[-0.00217, +0.00211] dateCI=[-0.00224, +0.00216]
- gumbel: dBrier=+0.000158 gidCI=[-0.00059, +0.00090] dateCI=[-0.00061, +0.00090] dLL=+0.000237 gidCI=[-0.00177, +0.00231] dateCI=[-0.00197, +0.00231]
- haircut_0.618: n=97 pct=0.194 ROI=-0.2094 pnl/trade=-0.05733 gidCI=[-0.22245, +0.13337] dateCI=[-0.21811, +0.13181]
- haircut_0.75: n=275 pct=0.550 ROI=-0.1649 pnl/trade=-0.04451 gidCI=[-0.16480, +0.08144] dateCI=[-0.16143, +0.09168]
- haircut_0.85: n=408 pct=0.816 ROI=-0.1093 pnl/trade=-0.02946 gidCI=[-0.14510, +0.09839] dateCI=[-0.14868, +0.09750]
- haircut_1.0: n=478 pct=0.956 ROI=-0.1076 pnl/trade=-0.02876 gidCI=[-0.14107, +0.08727] dateCI=[-0.13916, +0.08483]

### NBA F1 spread_x_prop
- n_pairs=500 games=20 dates=20 mean_y_joint=0.2560 mean_p_ind=0.2459 mean_p_sklar=0.2992 mean_lift=1.2210 pct_lift>1.05=0.744 tau=0.0327 lambda_L=0.0779 lambda_U=0.0995
- sklar: dBrier=-0.003575 gidCI=[-0.01309, +0.00612] dateCI=[-0.01266, +0.00701] dLL=-0.010410 gidCI=[-0.03173, +0.01375] dateCI=[-0.03301, +0.01295]
- gauss: dBrier=-0.000055 gidCI=[-0.00025, +0.00014] dateCI=[-0.00025, +0.00015] dLL=-0.000187 gidCI=[-0.00075, +0.00035] dateCI=[-0.00070, +0.00038]
- t: dBrier=-0.000096 gidCI=[-0.00034, +0.00014] dateCI=[-0.00034, +0.00014] dLL=-0.000354 gidCI=[-0.00104, +0.00042] dateCI=[-0.00107, +0.00038]
- clayton: dBrier=-0.000060 gidCI=[-0.00026, +0.00013] dateCI=[-0.00025, +0.00014] dLL=-0.000203 gidCI=[-0.00071, +0.00033] dateCI=[-0.00069, +0.00034]
- gumbel: dBrier=-0.000050 gidCI=[-0.00023, +0.00016] dateCI=[-0.00024, +0.00015] dLL=-0.000168 gidCI=[-0.00066, +0.00035] dateCI=[-0.00065, +0.00040]
- haircut_0.618: n=11 pct=0.022 ROI=+0.8416 pnl/trade=+0.20772 gidCI=[-0.00854, +0.46169] dateCI=[-0.01812, +0.46191]
- haircut_0.75: n=94 pct=0.188 ROI=+0.2650 pnl/trade=+0.06909 gidCI=[-0.04406, +0.17148] dateCI=[-0.04259, +0.17145]
- haircut_0.85: n=191 pct=0.382 ROI=+0.1522 pnl/trade=+0.04011 gidCI=[-0.04964, +0.12787] dateCI=[-0.05438, +0.12709]
- haircut_1.0: n=348 pct=0.696 ROI=+0.1456 pnl/trade=+0.03871 gidCI=[-0.01407, +0.09313] dateCI=[-0.01713, +0.09474]

### NBA F2 teammate_pairs
- n_pairs=500 games=20 dates=19 mean_y_joint=0.2640 mean_p_ind=0.2548 mean_p_sklar=0.3902 mean_lift=1.5467 pct_lift>1.05=0.976 tau=0.0121 lambda_L=0.0701 lambda_U=0.1027
- sklar: dBrier=+0.018572 gidCI=[-0.01124, +0.05011] dateCI=[-0.01075, +0.05352] dLL=+0.037402 gidCI=[-0.02967, +0.11054] dateCI=[-0.03172, +0.11250]
- gauss: dBrier=-0.000059 gidCI=[-0.00099, +0.00089] dateCI=[-0.00098, +0.00087] dLL=-0.000333 gidCI=[-0.00267, +0.00225] dateCI=[-0.00288, +0.00237]
- t: dBrier=-0.000021 gidCI=[-0.00141, +0.00143] dateCI=[-0.00129, +0.00155] dLL=-0.000383 gidCI=[-0.00373, +0.00325] dateCI=[-0.00387, +0.00340]
- clayton: dBrier=-0.000093 gidCI=[-0.00096, +0.00083] dateCI=[-0.00098, +0.00084] dLL=-0.000434 gidCI=[-0.00301, +0.00214] dateCI=[-0.00288, +0.00191]
- gumbel: dBrier=-0.000036 gidCI=[-0.00095, +0.00076] dateCI=[-0.00101, +0.00099] dLL=-0.000257 gidCI=[-0.00264, +0.00207] dateCI=[-0.00275, +0.00201]
- haircut_0.618: n=104 pct=0.208 ROI=+0.2489 pnl/trade=+0.06515 gidCI=[-0.10976, +0.21524] dateCI=[-0.12695, +0.22301]
- haircut_0.75: n=271 pct=0.542 ROI=+0.0615 pnl/trade=+0.01667 gidCI=[-0.09781, +0.12889] dateCI=[-0.11581, +0.13355]
- haircut_0.85: n=379 pct=0.758 ROI=+0.0314 pnl/trade=+0.00859 gidCI=[-0.10373, +0.11873] dateCI=[-0.10413, +0.11850]
- haircut_1.0: n=482 pct=0.964 ROI=-0.0181 pnl/trade=-0.00497 gidCI=[-0.10599, +0.09972] dateCI=[-0.11207, +0.09842]

### NBA F2 spread_x_prop
- n_pairs=500 games=20 dates=19 mean_y_joint=0.2560 mean_p_ind=0.2502 mean_p_sklar=0.3000 mean_lift=1.2022 pct_lift>1.05=0.654 tau=0.0283 lambda_L=0.0835 lambda_U=0.0993
- sklar: dBrier=+0.001515 gidCI=[-0.01738, +0.02048] dateCI=[-0.01560, +0.02020] dLL=+0.000761 gidCI=[-0.04483, +0.04567] dateCI=[-0.04209, +0.04789]
- gauss: dBrier=-0.000034 gidCI=[-0.00031, +0.00023] dateCI=[-0.00030, +0.00024] dLL=-0.000165 gidCI=[-0.00084, +0.00053] dateCI=[-0.00096, +0.00056]
- t: dBrier=-0.000083 gidCI=[-0.00043, +0.00030] dateCI=[-0.00048, +0.00027] dLL=-0.000319 gidCI=[-0.00134, +0.00068] dateCI=[-0.00131, +0.00069]
- clayton: dBrier=-0.000052 gidCI=[-0.00032, +0.00020] dateCI=[-0.00032, +0.00020] dLL=-0.000208 gidCI=[-0.00089, +0.00051] dateCI=[-0.00094, +0.00050]
- gumbel: dBrier=-0.000023 gidCI=[-0.00028, +0.00026] dateCI=[-0.00030, +0.00024] dLL=-0.000131 gidCI=[-0.00085, +0.00058] dateCI=[-0.00087, +0.00061]
- haircut_0.618: n=31 pct=0.062 ROI=+0.0639 pnl/trade=+0.01744 gidCI=[-0.17281, +0.21543] dateCI=[-0.17748, +0.21322]
- haircut_0.75: n=110 pct=0.220 ROI=+0.4012 pnl/trade=+0.10672 gidCI=[-0.06323, +0.25720] dateCI=[-0.07063, +0.25584]
- haircut_0.85: n=178 pct=0.356 ROI=+0.1969 pnl/trade=+0.05267 gidCI=[-0.06965, +0.17472] dateCI=[-0.07938, +0.17035]
- haircut_1.0: n=312 pct=0.624 ROI=+0.0127 pnl/trade=+0.00342 gidCI=[-0.06750, +0.07850] dateCI=[-0.07285, +0.08099]

### NHL F1 teammate_pairs
- n_pairs=500 games=20 dates=20 mean_y_joint=0.2360 mean_p_ind=0.2509 mean_p_sklar=0.4937 mean_lift=2.0014 pct_lift>1.05=0.998 tau=0.0170 lambda_L=0.0000 lambda_U=0.1069
- sklar: dBrier=+0.086814 gidCI=[+0.02868, +0.15174] dateCI=[+0.02871, +0.14624] dLL=+0.575166 gidCI=[+0.11908, +1.18801] dateCI=[+0.12646, +1.14728]
- gauss: dBrier=+0.000595 gidCI=[-0.00258, +0.00345] dateCI=[-0.00254, +0.00353] dLL=+0.001475 gidCI=[-0.00695, +0.00886] dateCI=[-0.00749, +0.00923]
- t: dBrier=+0.000656 gidCI=[-0.00273, +0.00397] dateCI=[-0.00289, +0.00386] dLL=+0.001525 gidCI=[-0.00715, +0.01030] dateCI=[-0.00802, +0.00992]
- clayton: dBrier=+0.000528 gidCI=[-0.00259, +0.00333] dateCI=[-0.00280, +0.00323] dLL=+0.001344 gidCI=[-0.00670, +0.00932] dateCI=[-0.00639, +0.00889]
- gumbel: dBrier=+0.000604 gidCI=[-0.00230, +0.00310] dateCI=[-0.00264, +0.00321] dLL=+0.001471 gidCI=[-0.00610, +0.00923] dateCI=[-0.00698, +0.00856]
- haircut_0.618: n=271 pct=0.542 ROI=+0.0272 pnl/trade=+0.00733 gidCI=[-0.11237, +0.12179] dateCI=[-0.11713, +0.13049]
- haircut_0.75: n=373 pct=0.746 ROI=-0.0555 pnl/trade=-0.01514 gidCI=[-0.12532, +0.09482] dateCI=[-0.12457, +0.09997]
- haircut_0.85: n=441 pct=0.882 ROI=-0.0848 pnl/trade=-0.02311 gidCI=[-0.12904, +0.08299] dateCI=[-0.12020, +0.08714]
- haircut_1.0: n=494 pct=0.988 ROI=-0.1478 pnl/trade=-0.04002 gidCI=[-0.14194, +0.06842] dateCI=[-0.13898, +0.07103]

### NHL F1 team_x_prop
- n_pairs=500 games=20 dates=20 mean_y_joint=0.2600 mean_p_ind=0.2512 mean_p_sklar=0.3877 mean_lift=1.5669 pct_lift>1.05=0.916 tau=0.0722 lambda_L=0.0069 lambda_U=0.1129
- sklar: dBrier=+0.022609 gidCI=[+0.00801, +0.03639] dateCI=[+0.00909, +0.03532] dLL=+0.043420 gidCI=[+0.01557, +0.07039] dateCI=[+0.01747, +0.07173]
- gauss: dBrier=-0.000029 gidCI=[-0.00104, +0.00091] dateCI=[-0.00101, +0.00102] dLL=-0.000916 gidCI=[-0.00405, +0.00214] dateCI=[-0.00402, +0.00221]
- t: dBrier=+0.000140 gidCI=[-0.00112, +0.00132] dateCI=[-0.00105, +0.00139] dLL=-0.000517 gidCI=[-0.00374, +0.00286] dateCI=[-0.00365, +0.00261]
- clayton: dBrier=-0.000191 gidCI=[-0.00127, +0.00082] dateCI=[-0.00120, +0.00084] dLL=-0.001430 gidCI=[-0.00518, +0.00204] dateCI=[-0.00496, +0.00183]
- gumbel: dBrier=+0.000055 gidCI=[-0.00095, +0.00096] dateCI=[-0.00092, +0.00107] dLL=-0.000617 gidCI=[-0.00341, +0.00220] dateCI=[-0.00333, +0.00204]
- haircut_0.618: n=168 pct=0.336 ROI=+0.0999 pnl/trade=+0.02541 gidCI=[-0.04589, +0.10473] dateCI=[-0.05806, +0.10600]
- haircut_0.75: n=244 pct=0.488 ROI=+0.1404 pnl/trade=+0.03783 gidCI=[-0.01454, +0.08791] dateCI=[-0.01007, +0.08527]
- haircut_0.85: n=309 pct=0.618 ROI=+0.0299 pnl/trade=+0.00809 gidCI=[-0.03763, +0.05222] dateCI=[-0.03475, +0.05111]
- haircut_1.0: n=445 pct=0.890 ROI=-0.0348 pnl/trade=-0.00948 gidCI=[-0.04760, +0.02909] dateCI=[-0.04678, +0.02613]

### NHL F2 teammate_pairs
- n_pairs=500 games=20 dates=20 mean_y_joint=0.2540 mean_p_ind=0.2543 mean_p_sklar=0.5663 mean_lift=2.2530 pct_lift>1.05=0.998 tau=0.0401 lambda_L=0.0000 lambda_U=0.1019
- sklar: dBrier=+0.123982 gidCI=[+0.06743, +0.18409] dateCI=[+0.06951, +0.18474] dLL=+1.502524 gidCI=[+0.85566, +2.29483] dateCI=[+0.80723, +2.29538]
- gauss: dBrier=+0.000153 gidCI=[-0.00183, +0.00215] dateCI=[-0.00179, +0.00200] dLL=+0.000868 gidCI=[-0.00413, +0.00591] dateCI=[-0.00411, +0.00570]
- t: dBrier=+0.000120 gidCI=[-0.00220, +0.00230] dateCI=[-0.00217, +0.00243] dLL=+0.000796 gidCI=[-0.00518, +0.00643] dateCI=[-0.00495, +0.00643]
- clayton: dBrier=+0.000230 gidCI=[-0.00166, +0.00194] dateCI=[-0.00154, +0.00191] dLL=+0.001118 gidCI=[-0.00405, +0.00594] dateCI=[-0.00366, +0.00624]
- gumbel: dBrier=+0.000097 gidCI=[-0.00189, +0.00194] dateCI=[-0.00176, +0.00203] dLL=+0.000672 gidCI=[-0.00494, +0.00584] dateCI=[-0.00406, +0.00568]
- haircut_0.618: n=322 pct=0.644 ROI=-0.0316 pnl/trade=-0.00891 gidCI=[-0.09115, +0.07024] dateCI=[-0.09009, +0.07302]
- haircut_0.75: n=426 pct=0.852 ROI=-0.0054 pnl/trade=-0.00148 gidCI=[-0.08313, +0.07570] dateCI=[-0.08154, +0.07785]
- haircut_0.85: n=471 pct=0.942 ROI=-0.0393 pnl/trade=-0.01078 gidCI=[-0.08827, +0.07068] dateCI=[-0.08435, +0.06664]
- haircut_1.0: n=498 pct=0.996 ROI=-0.0662 pnl/trade=-0.01809 gidCI=[-0.08988, +0.05087] dateCI=[-0.09294, +0.05503]

### NHL F2 team_x_prop
- n_pairs=500 games=20 dates=20 mean_y_joint=0.2740 mean_p_ind=0.2533 mean_p_sklar=0.4107 mean_lift=1.6622 pct_lift>1.05=0.922 tau=0.0867 lambda_L=0.0061 lambda_U=0.1171
- sklar: dBrier=+0.036694 gidCI=[+0.01925, +0.05389] dateCI=[+0.01669, +0.05341] dLL=+0.074692 gidCI=[+0.04002, +0.10985] dateCI=[+0.03867, +0.10869]
- gauss: dBrier=-0.000409 gidCI=[-0.00117, +0.00039] dateCI=[-0.00123, +0.00042] dLL=-0.001875 gidCI=[-0.00423, +0.00036] dateCI=[-0.00429, +0.00033]
- t: dBrier=+0.000071 gidCI=[-0.00097, +0.00116] dateCI=[-0.00087, +0.00121] dLL=-0.000654 gidCI=[-0.00324, +0.00181] dateCI=[-0.00327, +0.00180]
- clayton: dBrier=-0.000583 gidCI=[-0.00143, +0.00020] dateCI=[-0.00135, +0.00020] dLL=-0.002347 gidCI=[-0.00534, +0.00027] dateCI=[-0.00503, +0.00036]
- gumbel: dBrier=-0.000290 gidCI=[-0.00108, +0.00049] dateCI=[-0.00108, +0.00053] dLL=-0.001528 gidCI=[-0.00362, +0.00069] dateCI=[-0.00380, +0.00069]
- haircut_0.618: n=205 pct=0.410 ROI=-0.0216 pnl/trade=-0.00550 gidCI=[-0.05933, +0.05714] dateCI=[-0.06345, +0.05594]
- haircut_0.75: n=285 pct=0.570 ROI=+0.0196 pnl/trade=+0.00533 gidCI=[-0.03372, +0.04389] dateCI=[-0.03402, +0.04381]
- haircut_0.85: n=358 pct=0.716 ROI=-0.0191 pnl/trade=-0.00517 gidCI=[-0.04581, +0.03893] dateCI=[-0.04280, +0.03663]
- haircut_1.0: n=452 pct=0.904 ROI=-0.0275 pnl/trade=-0.00752 gidCI=[-0.03886, +0.02418] dateCI=[-0.04016, +0.02755]

## F3 Dec-2026 real Kalshi combos (zero-refit)
- n_combos: 0
- note: no Dec-2026 2-leg real combos with outcomes found

## Gate details
- NBA|F1|teammate_pairs: {'sklar_beats_independence': False, 'sklar_beats_all_parametric': False}
- NBA|F1|spread_x_prop: {'sklar_beats_independence': False, 'sklar_beats_all_parametric': False}
- NBA|F2|teammate_pairs: {'sklar_beats_independence': False, 'sklar_beats_all_parametric': False}
- NBA|F2|spread_x_prop: {'sklar_beats_independence': False, 'sklar_beats_all_parametric': False}
- NHL|F1|teammate_pairs: {'sklar_beats_independence': False, 'sklar_beats_all_parametric': False}
- NHL|F1|team_x_prop: {'sklar_beats_independence': False, 'sklar_beats_all_parametric': False}
- NHL|F2|teammate_pairs: {'sklar_beats_independence': False, 'sklar_beats_all_parametric': False}
- NHL|F2|team_x_prop: {'sklar_beats_independence': False, 'sklar_beats_all_parametric': False}
- gate: {'deployable_any_pairtype': False, 'bh_any_significant': False, 'roi_positive_both_folds_haircut0_85': False, 'f3_nonneg': False}

## Multiplicity
- n_tests=288 BH_q<=0.05=0 Holm<=0.05=0
- NBA|F1|teammate_pairs|sklar|dBrier_gid: est=0.037330064834963754 ci=[-0.0024032232181341873, 0.08367380012460185] qBH=1.0 pHolm=1.0
- NBA|F1|teammate_pairs|sklar|dBrier_date: est=0.037330064834963754 ci=[-0.0001873647906398554, 0.08401213383773727] qBH=1.0 pHolm=1.0
- NBA|F1|teammate_pairs|sklar|dLogLoss_gid: est=0.16902340075163272 ci=[-0.008144495736094812, 0.4655697489836923] qBH=1.0 pHolm=1.0
- NBA|F1|teammate_pairs|sklar|dLogLoss_date: est=0.16902340075163272 ci=[-0.009230791317320767, 0.44574619257307463] qBH=1.0 pHolm=1.0
- NBA|F1|spread_x_prop|sklar|dBrier_gid: est=-0.003574707138799929 ci=[-0.013089143426034948, 0.006115486393975777] qBH=1.0 pHolm=1.0
- NBA|F1|spread_x_prop|sklar|dBrier_date: est=-0.003574707138799929 ci=[-0.012659103053345831, 0.007006901811865693] qBH=1.0 pHolm=1.0
- NBA|F1|spread_x_prop|sklar|dLogLoss_gid: est=-0.010410434965328381 ci=[-0.03173196508955382, 0.013749079564219347] qBH=1.0 pHolm=1.0
- NBA|F1|spread_x_prop|sklar|dLogLoss_date: est=-0.010410434965328381 ci=[-0.033014621175497715, 0.012951837944906647] qBH=1.0 pHolm=1.0
- NBA|F2|teammate_pairs|sklar|dBrier_gid: est=0.018572226501357758 ci=[-0.011236726122336118, 0.05010694006361561] qBH=1.0 pHolm=1.0
- NBA|F2|teammate_pairs|sklar|dBrier_date: est=0.018572226501357758 ci=[-0.01075391532804543, 0.053516487093536666] qBH=1.0 pHolm=1.0
- NBA|F2|teammate_pairs|sklar|dLogLoss_gid: est=0.03740179824746726 ci=[-0.02966696713928196, 0.11054244601864818] qBH=1.0 pHolm=1.0
- NBA|F2|teammate_pairs|sklar|dLogLoss_date: est=0.03740179824746726 ci=[-0.031723359943457034, 0.11249707601848774] qBH=1.0 pHolm=1.0
- NBA|F2|spread_x_prop|sklar|dBrier_gid: est=0.0015150069995983272 ci=[-0.017376677297102985, 0.020475486291095895] qBH=1.0 pHolm=1.0
- NBA|F2|spread_x_prop|sklar|dBrier_date: est=0.0015150069995983272 ci=[-0.015601794786142816, 0.020203649514771174] qBH=1.0 pHolm=1.0
- NBA|F2|spread_x_prop|sklar|dLogLoss_gid: est=0.0007606245923209834 ci=[-0.044827140826073274, 0.04567361310946966] qBH=1.0 pHolm=1.0
- NBA|F2|spread_x_prop|sklar|dLogLoss_date: est=0.0007606245923209834 ci=[-0.04208605007868167, 0.047893735036561434] qBH=1.0 pHolm=1.0
- NHL|F1|teammate_pairs|sklar|dBrier_gid: est=0.08681358143952664 ci=[0.02868230433383183, 0.15173627769020934] qBH=1.0 pHolm=1.0
- NHL|F1|teammate_pairs|sklar|dBrier_date: est=0.08681358143952664 ci=[0.02870650341927327, 0.14623812737398753] qBH=1.0 pHolm=1.0
- NHL|F1|teammate_pairs|sklar|dLogLoss_gid: est=0.575166409374657 ci=[0.11907836926044385, 1.1880133966531026] qBH=1.0 pHolm=1.0
- NHL|F1|teammate_pairs|sklar|dLogLoss_date: est=0.575166409374657 ci=[0.1264567227863827, 1.1472795481413143] qBH=1.0 pHolm=1.0
- NHL|F1|team_x_prop|sklar|dBrier_gid: est=0.022608975818604903 ci=[0.008010065643471771, 0.0363866600966307] qBH=1.0 pHolm=1.0
- NHL|F1|team_x_prop|sklar|dBrier_date: est=0.022608975818604903 ci=[0.009094765815899481, 0.03532282059893282] qBH=1.0 pHolm=1.0
- NHL|F1|team_x_prop|sklar|dLogLoss_gid: est=0.04341990909306806 ci=[0.01557092942183893, 0.07038597169837894] qBH=1.0 pHolm=1.0
- NHL|F1|team_x_prop|sklar|dLogLoss_date: est=0.04341990909306806 ci=[0.017467864830841544, 0.0717267213130313] qBH=1.0 pHolm=1.0
- NHL|F2|teammate_pairs|sklar|dBrier_gid: est=0.12398246951906354 ci=[0.06743113160507003, 0.1840921541030711] qBH=1.0 pHolm=1.0
- NHL|F2|teammate_pairs|sklar|dBrier_date: est=0.12398246951906354 ci=[0.06951334425954458, 0.18473822265947537] qBH=1.0 pHolm=1.0
- NHL|F2|teammate_pairs|sklar|dLogLoss_gid: est=1.5025243029813464 ci=[0.8556640902513417, 2.2948314537437313] qBH=1.0 pHolm=1.0
- NHL|F2|teammate_pairs|sklar|dLogLoss_date: est=1.5025243029813464 ci=[0.8072338590880338, 2.2953776162728876] qBH=1.0 pHolm=1.0
- NHL|F2|team_x_prop|sklar|dBrier_gid: est=0.03669380901368718 ci=[0.019249110101428234, 0.0538864249678245] qBH=1.0 pHolm=1.0
- NHL|F2|team_x_prop|sklar|dBrier_date: est=0.03669380901368718 ci=[0.016693276728314943, 0.05341224443745623] qBH=1.0 pHolm=1.0
- NHL|F2|team_x_prop|sklar|dLogLoss_gid: est=0.07469197447792614 ci=[0.04001918857741548, 0.10985438743288803] qBH=1.0 pHolm=1.0
- NHL|F2|team_x_prop|sklar|dLogLoss_date: est=0.07469197447792614 ci=[0.038673609518050246, 0.10868611246164628] qBH=1.0 pHolm=1.0

## Verdict
- **NO EDGE**
- Caveat: pair extraction uses FBQ-367 simulator structure; FBQ-367 marginal Brier was worse than B1, so Sklar anchoring is required. F3 real-combo ROI is descriptive only when no settled outcome field exists.
