# FBQ-351 — Multi-Stream Two-Phase $10->$1M Escape Engine Under Stochastic Empirical RFQ Haircuts & 4-Stream Addition of FBQ-320 NHL Points-NO Stacks

**Verdict: EDGE** — EDGE=True, DEPLOYABLE_FIX=False. Generated 2026-12-23T22:38:40Z. Smoke=True, N_paths=100, B_boot=1000.

## 1. Design
- Exact $1 minimum/integer-contract, cent-rounded Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`, maker stress `ceil(0.0175*p*(1-p)*100)/100`, per-ticket liquidity cap, dynamic bankroll ledger.
- Strict chronological OOS folds: F1 2023-24->2024-25, F2 2023-24+2024-25->2025-26; Nov 28-29 excluded; zero gid/date overlap asserted; strict date order.
- Streams:
  - **S1** FBQ-311/313 NFL <1h conformal-abstain, primary +3.95c gap.
  - **S2** FBQ-316 M2_monotonic_lgbm + Temperature/Beta NBA/NHL, primary +2c markup.
  - **S3** FBQ-308 verified-EDGE shooting-NO same-player clusters; H grid {0.55, 0.618, 0.70, 0.7705} plus empirical bootstrap from real_kalshi_combos.jsonl.
  - **S4** FBQ-320 NHL line0.5_K3_low_total_tight Points-NO stacks at observed H=0.966, train-only lift.
- Policy grid: caps {50,250,1000} x B0 {10,20,50,100,500} x B_switch {25,50,100,250} x Kelly {0.15,0.25,0.35,0.50} x governor {off,on}.
- Multi-stream weighting: equal 1/K per active stream vs dynamic edge-weighted Kelly `w_i*f_i`, `w_i=f_i/sum_j f_j`; plus drop-S3 S1+S2+S4 comparison.
- N=2000 paired date-block bootstrap paths (block=5) over 200/600 active days.

## 2. Stream reconstruction & empirical RFQ haircut
- Empirical RFQ cross-player fills: n=61, median H=0.6177, q25-q75=0.3146-0.8238, range 0.0005-1.4255; same-player fills=0.

| Stream | Fold | Audit |
|---|---|---|
| S1 | F1 | n_opp_1h=12150, n_traded_base=811, hit=0.6374845869297164, gid_overlap=0 |
| S2 | F1 | n_selected_base=16852, roi_base=0.028443805785620696 |
| S3 | F1 | tickets=18277, dates=160, gids=434 |
| S4 | F1 | base_n=106, base_roi_H0.966=0.2233, traded_score_pos=106, lift=1.4735 (all_games_k3_fallback) |
| S1 | F2 | n_opp_1h=13992, n_traded_base=838, hit=0.6467780429594272, gid_overlap=0 |
| S2 | F2 | n_selected_base=35542, roi_base=0.022049716192744755 |
| S3 | F2 | tickets=16290, dates=159, gids=427 |
| S4 | F2 | base_n=76, base_roi_H0.966=0.4467, traded_score_pos=76, lift=1.5548 (cell_train) |

## 3. Stream ROI tests (post-fee taker, B=1000 clustered bootstrap, full-family BH/Holm)
| Stream | Stress | Fold | n | ROI | date CI95 | date q_BH | gid CI95 | gid q_BH |
|---|---|---|---:|---:|---|---:|---|---:|
| S1 | baseline_markup | F1 | 811 | +10.79% | [+2.10%, +19.67%] | 0.02319 | [+2.24%, +18.72%] | 0.01748 |
| S1 | gap_q90_replace_3.95c | F1 | 751 | +9.44% | [+1.60%, +17.97%] | 0.03461 | [+1.57%, +17.23%] | 0.03747 |
| S2 | markup=0.00 | F1 | 16852 | +2.84% | [+1.33%, +4.34%] | 0.002983 | [+1.20%, +4.47%] | 0.005911 |
| S2 | markup=0.02 | F1 | 3797 | -1.15% | [-5.55%, +3.40%] | 1 | [-5.33%, +2.96%] | 1 |
| S2 | markup=0.03 | F1 | 1408 | -6.43% | [-13.61%, +0.99%] | 1 | [-13.87%, +0.52%] | 1 |
| S3 | H=0.5500 | F1 | 6221 | +0.87% | [-4.99%, +6.87%] | 1 | [-5.28%, +6.67%] | 1 |
| S3 | H=0.6180 | F1 | 10950 | +5.46% | [+0.52%, +11.06%] | 0.06493 | [+0.64%, +10.63%] | 0.03176 |
| S3 | H=0.7000 | F1 | 16261 | +12.62% | [+7.69%, +17.47%] | 0.002983 | [+8.23%, +17.20%] | 0.002983 |
| S3 | H=0.7705 | F1 | 18107 | +22.06% | [+17.29%, +27.17%] | 0.002983 | [+17.41%, +26.88%] | 0.002983 |
| S3 | empirical_bootstrap | F1 | 10933 | +5.60% | [-100.00%, +177.84%] | 0.3164 | [-100.00%, +163.10%] | 0.3799 |
| S4 | H=0.9660 | F1 | 106 | +22.33% | [-17.42%, +66.30%] | 0.4003 | [-18.11%, +66.56%] | 0.3765 |
| S1 | baseline_markup | F2 | 838 | +15.30% | [+6.29%, +23.52%] | 0.002983 | [+5.56%, +24.84%] | 0.008828 |
| S1 | gap_q90_replace_3.95c | F2 | 689 | +16.05% | [+6.41%, +24.63%] | 0.002983 | [+5.37%, +26.09%] | 0.01459 |
| S2 | markup=0.00 | F2 | 35542 | +2.20% | [+1.30%, +3.06%] | 0.002983 | [+1.35%, +3.09%] | 0.002983 |
| S2 | markup=0.02 | F2 | 3265 | +5.26% | [+2.23%, +8.23%] | 0.002983 | [+2.25%, +8.09%] | 0.005911 |
| S2 | markup=0.03 | F2 | 562 | +4.63% | [-3.70%, +13.19%] | 0.3818 | [-3.39%, +12.14%] | 0.3516 |
| S3 | H=0.5500 | F2 | 4130 | +10.94% | [+3.76%, +18.60%] | 0.002983 | [+3.36%, +18.58%] | 0.01459 |
| S3 | H=0.6180 | F2 | 8712 | +11.57% | [+6.07%, +17.14%] | 0.002983 | [+5.78%, +17.38%] | 0.002983 |
| S3 | H=0.7000 | F2 | 14767 | +15.43% | [+11.49%, +19.74%] | 0.002983 | [+11.08%, +20.68%] | 0.002983 |
| S3 | H=0.7705 | F2 | 16130 | +24.95% | [+20.52%, +29.44%] | 0.002983 | [+19.82%, +29.99%] | 0.002983 |
| S3 | empirical_bootstrap | F2 | 8686 | +11.52% | [-100.00%, +122.45%] | 0.3664 | [-100.00%, +114.88%] | 0.3572 |
| S4 | H=0.9660 | F2 | 76 | +44.67% | [-7.66%, +106.92%] | 0.149 | [-9.67%, +99.19%] | 0.1408 |

## 4. Headline simulation (default policy B0=$10, cap=$250, switch=$100, Kelly=0.25x, governor=off; 600d horizon)
| Fold | Streamset | Stress | P(survive) | P($1k) | P($10k) | P($100k) | P($1M) | median lnW | mean lnW |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | S1 | primary | 0.9200 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 3.6958 | 3.0327 |
| F1 | S2 | primary | 0.2200 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | -4.6052 | -2.8458 |
| F1 | S3_077 | primary | 0.3900 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | -4.6052 | -1.2665 |
| F1 | S4 | primary | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | -4.6052 | -4.6052 |
| F1 | C4_EQ_077 | primary | 0.1500 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | -4.6052 | -3.3218 |
| F1 | C4_EQ_EMP | primary | 0.3900 | 0.1200 | 0.0000 | 0.0000 | 0.0000 | -4.6052 | -0.4873 |
| F1 | C3_EQ_DROP | primary | 0.0700 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | -4.6052 | -4.0489 |
| F1 | C4_DYN_077 | primary | 0.1500 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | -4.6052 | -3.3197 |
| F1 | C4_DYN_EMP | primary | 0.3900 | 0.1900 | 0.1500 | 0.0000 | 0.0000 | -4.6052 | -0.0168 |
| F1 | C3_DYN_DROP | primary | 0.0700 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | -4.6052 | -4.0489 |
| F1 | S3 | H=0.5500 | 0.7900 | 0.3000 | 0.0000 | 0.0000 | 0.0000 | 6.3057 | 4.2463 |
| F1 | S3 | H=0.6180 | 0.6900 | 0.1000 | 0.0000 | 0.0000 | 0.0000 | 5.4001 | 2.6227 |
| F1 | S3 | H=0.7000 | 0.6900 | 0.0200 | 0.0000 | 0.0000 | 0.0000 | 4.5070 | 2.0491 |
| F1 | S3 | empirical_bootstrap | 0.7700 | 0.2100 | 0.1700 | 0.0000 | 0.0000 | 2.3026 | 2.9500 |
| F1 | C4_EQ | H=0.5500 | 0.5500 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 5.1039 | 1.0692 |
| F1 | C4_EQ | H=0.6180 | 0.4500 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | -4.6052 | -0.1599 |
| F1 | C4_EQ | H=0.7000 | 0.3600 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | -4.6052 | -1.1960 |
| F1 | C4_DYN | H=0.5500 | 0.5500 | 0.2000 | 0.0000 | 0.0000 | 0.0000 | 5.6405 | 1.5454 |
| F1 | C4_DYN | H=0.6180 | 0.4500 | 0.0500 | 0.0000 | 0.0000 | 0.0000 | -4.6052 | 0.0926 |
| F1 | C4_DYN | H=0.7000 | 0.3600 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | -4.6052 | -1.0638 |
| F2 | S1 | primary | 1.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 4.1489 | 4.1215 |
| F2 | S2 | primary | 1.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 4.5944 | 4.5974 |
| F2 | S3_077 | primary | 0.7800 | 0.4100 | 0.0600 | 0.0000 | 0.0000 | 6.1091 | 4.2408 |
| F2 | S4 | primary | 0.9500 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 4.5696 | 4.1263 |
| F2 | C4_EQ_077 | primary | 0.9600 | 0.7500 | 0.0000 | 0.0000 | 0.0000 | 7.2230 | 6.7953 |
| F2 | C4_EQ_EMP | primary | 0.9800 | 0.4200 | 0.1800 | 0.0100 | 0.0000 | 6.4832 | 7.0019 |
| F2 | C3_EQ_DROP | primary | 0.9900 | 0.0100 | 0.0000 | 0.0000 | 0.0000 | 6.2507 | 6.1491 |
| F2 | C4_DYN_077 | primary | 0.9600 | 0.9600 | 0.8900 | 0.0000 | 0.0000 | 10.0147 | 9.3517 |
| F2 | C4_DYN_EMP | primary | 0.9800 | 0.9800 | 0.4400 | 0.0100 | 0.0000 | 8.9041 | 9.0215 |
| F2 | C3_DYN_DROP | primary | 0.9900 | 0.9800 | 0.0100 | 0.0000 | 0.0000 | 8.3913 | 8.1657 |
| F2 | S3 | H=0.5500 | 0.6400 | 0.0900 | 0.0000 | 0.0000 | 0.0000 | 5.5091 | 2.2161 |
| F2 | S3 | H=0.6180 | 0.5600 | 0.0600 | 0.0000 | 0.0000 | 0.0000 | 4.5197 | 1.0449 |
| F2 | S3 | H=0.7000 | 0.6100 | 0.0300 | 0.0000 | 0.0000 | 0.0000 | 4.5009 | 1.3255 |
| F2 | S3 | empirical_bootstrap | 0.7900 | 0.3300 | 0.2500 | 0.0100 | 0.0000 | 4.2214 | 3.9347 |
| F2 | C4_EQ | H=0.5500 | 0.8500 | 0.5200 | 0.0000 | 0.0000 | 0.0000 | 6.9344 | 5.2553 |
| F2 | C4_EQ | H=0.6180 | 0.8700 | 0.3200 | 0.0000 | 0.0000 | 0.0000 | 6.7279 | 5.2870 |
| F2 | C4_EQ | H=0.7000 | 0.8800 | 0.2600 | 0.0000 | 0.0000 | 0.0000 | 6.6283 | 5.3288 |
| F2 | C4_DYN | H=0.5500 | 0.8500 | 0.8500 | 0.5500 | 0.0000 | 0.0000 | 9.2342 | 7.2347 |
| F2 | C4_DYN | H=0.6180 | 0.8700 | 0.8600 | 0.3300 | 0.0000 | 0.0000 | 8.9309 | 7.2028 |
| F2 | C4_DYN | H=0.7000 | 0.8800 | 0.8600 | 0.4100 | 0.0000 | 0.0000 | 8.9623 | 7.3806 |

## 5. Breakeven H_crit for S3 inside the multi-stream portfolio
- **F1:** portfolio H_crit (headline policy, 600d incremental mean log-wealth vs S1+S2+S4) = **0.32**; stream-level h_crit on raw S3 gate tickets = 0.6299578210017611.
  - H=0.7: dMeanLnW=+2.8529, dSurv=+0.2900, dP1M=+0.0000; H=0.9: dMeanLnW=+6.3552, dSurv=+0.5800, dP1M=+0.0000; H=1.0: dMeanLnW=+9.8653, dSurv=+0.7900, dP1M=+0.0000
- **F2:** portfolio H_crit (headline policy, 600d incremental mean log-wealth vs S1+S2+S4) = **0.74**; stream-level h_crit on raw S3 gate tickets = 0.6146539226026535.
  - H=0.7: dMeanLnW=-0.8203, dSurv=-0.1100, dP1M=+0.0000; H=0.9: dMeanLnW=+2.7021, dSurv=+0.0000, dP1M=+0.0000; H=1.0: dMeanLnW=+3.0506, dSurv=-0.0100, dP1M=+0.0000

## 6. Multiplicity, gates and verdict
- Full family: **53804** tests (44 stream-ROI + 53760 paired dominance); BH q<=0.05: **18750**; Holm<=0.05: **15635**; min BH q=4.656e-300, min raw p=1e-300.
- **EDGE gate:** **True** (2 passing primary stream cells: ['S1', 'S3']).
- S3 empirical-bootstrap edge check: False ({'F1_date': {'roi': 0.05599851918198779, 'ci95': [-1.0, 1.778384325699227], 'q_bh': 0.3163623620280495, 'n': 10933, 'ok': False}, 'F1_gid': {'roi': 0.05599851918198779, 'ci95': [-1.0, 1.630974896985307], 'q_bh': 0.3799384572839208, 'n': 10933, 'ok': False}, 'F2_date': {'roi': 0.11520707999943285, 'ci95': [-1.0, 1.2245099726119937], 'q_bh': 0.36642689911567194, 'n': 8686, 'ok': False}, 'F2_gid': {'roi': 0.11520707999943285, 'ci95': [-1.0, 1.148831482406517], 'q_bh': 0.35716297837766287, 'n': 8686, 'ok': False}}).
- **DEPLOYABLE_FIX gate:** **False** (0 policy cells: eq-077=0, dyn-077=0; empirical drop-S3 robustness cells eq=465, dyn=480).
- **Verdict: EDGE**.

## 7. F3 Dec-2026 zero-refit sanity check
- S1: FBQ-311/313: odds_hist.db has no NFL prop snapshots after 2026-01-04; fs_parlay_forward_legs.parquet has no NFL rows.
- S2: FBQ-316 F3 Dec-2026 zero-refit NBA/NHL forward real-ask sanity reported in parent JSON.
- S3: FBQ-308 F3 Dec-2026 NBA real-ask same-player NO cells: high-band ROI negative at H=0.7705; no EDGE claim.
- S4: S4 F3 zero-refit early 2026-27 proxy; Dec-2026 NHL forward rows in fs_parlay_forward_legs use Kalshi ticker codes without player/team/TOI mapping so full-feature S4 forward evaluation unavailable. | F3 metrics: {'n': 66, 'n_games': 33, 'date_min': '2026-10-08', 'date_max': '2026-10-20', 'lift_train': 1.7131163235307454, 'joint_hit_rate': 0.2727272727272727, 'mean_cost': 0.23994425759542748, 'roi_taker_H0966': 0.1366276295185236, 'note': 'zero-refit early 2026-27 proxy (2026-10-07..2026-10-20); no Dec-2026 NHL player-scale full-feature contracts in verified parquet'}
- S4 parent FBQ-320 F3 headline: {'n': 66, 'n_games': 33, 'n_dates': 10, 'k': 3, 'line': 0.5, 'joint_hit_rate': 0.2727272727272727, 'marginal_hit_rates': [0.5303030303030303, 0.6666666666666666, 0.5909090909090909], 'marginal_mean_probs': [0.5416223095803393, 0.5929888108923805, 0.542963729436919], 'independent_product': 0.1743869021025258, 'mean_row_prod_m': 0.1790047918625958, 'lift': 1.5639206238489773, 'phi': 0.1464469710102141, 'H_primary': 0.966, 'h_crit_pre_fee': 0.795142560403004, 'h_crit_taker_post_fee': 0.8468974016126669, 'h_crit_maker_post_fee': 0.825407502148447, 'roi_grid': {'0.85': {'taker': 0.003438838201839735, 'maker': 0.02867058984000903, 'pre_fee': 0.06899069717660741}, '0.9': {'taker': 0.05989269878647802, 'maker': 0.08676940786864946, 'pre_fee': 0.13187250289287858}, '0.966': {'taker': 0.1366276295185236, 'maker': 0.16306711385025488, 'pre_fee': 0.21487648643835627}, '0.9825': {'taker': 0.15477165226188142, 'maker': 0.1820721197584037, 'pre_fee': 0.23562748232472575}}, 'roi_primary_taker': 0.1366276295185236, 'roi_primary_maker': 0.16306711385025488, 'below_min_n_gate': False, 'lift_ci_gid': [1.0919405661881452, 2.054724282945988], 'n_clusters_gid': 33, 'roi_grid_ci': {'0.85': {'taker': {'ci_gid': [-0.29780524391879115, 0.3182795287253492], 'ci_date': [-0.18709572867517005, 0.246145588160638]}, 'maker': {'ci_gid': [-0.27977229574653356, 0.3543505197370006], 'ci_date': [-0.1667642234733823, 0.27797314274030804]}}, '0.9': {'taker': {'ci_gid': [-0.25855815293315126, 0.3930414377493054], 'ci_date': [-0.14142546420197127, 0.31748833799869514]}, 'maker': {'ci_gid': [-0.23904610280563351, 0.43075074431762583], 'ci_date': [-0.11962917233926228, 0.34992056361766694]}}, '0.966': {'taker': {'ci_gid': [-0.20495371422339112, 0.494620888090538], 'ci_date': [-0.08016773267042888, 0.4111271250688451]}, 'maker': {'ci_gid': [-0.1855550071215562, 0.5310675372161752], 'ci_date': [-0.057717439778206946, 0.44483076410391703]}}, '0.9825': {'taker': {'ci_gid': [-0.19226039898864586, 0.5184544228667648], 'ci_date': [-0.06547592387063875, 0.4335706218030698]}, 'maker': {'ci_gid': [-0.1722295212879553, 0.5560528016932764], 'ci_date': [-0.04229370257641619, 0.468538947767187]}}}, 'p_lift_gt1_gid': 0.007992007992007992, 'p_roi_taker_gt0_gid': 0.21678321678321677, 'p_roi_maker_gt0_gid': 0.18581418581418582, 'lift_ci_date': [1.2627661368280139, 1.9384552551954957], 'n_clusters_date': 10, 'p_lift_gt1_date': 0.000999000999000999, 'p_roi_taker_gt0_date': 0.11788211788211789, 'p_roi_maker_gt0_date': 0.07792207792207792, 'shutout_diagnostic': {'team_shutout_freq': 0.015151515151515152, 'n_shutout_stacks': 1, 'n_non_shutout_stacks': 65, 'hit_rate_shutout': 1.0, 'non_shutout_joint_hit_rate': 0.26153846153846155, 'non_shutout_independent_product': 0.17549630631450241, 'non_shutout_lift': 1.4902790094611178, 'non_shutout_roi_taker_primary': 0.08358556994905104, 'lift_if_shutout_only': 1.077998314410883, 'shutout_explained_excess_share': 0.13831434977233864, 'non_shutout_lift_ci_gid': [0.9944278277609463, 1.9799751377617605], 'non_shutout_lift_ci_date': [1.203590127979277, 1.8429838955515536]}, 'regime': 'low_total_tight', 'q_lift_gt1_gid': 0.03596403596403597, 'q_lift_gt1_date': 0.008462126109184934, 'q_roi_taker_gt0_gid': 0.34685314685314683, 'q_roi_taker_gt0_date': 0.253863783275548, 'q_roi_maker_gt0_gid': 0.3075545144510662, 'q_roi_maker_gt0_date': 0.19018269865727494}

## 8. Limitations
- Date-block bootstrap resamples each fold's active test-season dates in circular blocks of 5; 600-day paths are horizon stress paths repeating the same season distribution, not new seasons.
- 4-stream combined portfolio allocates equal 1/K sizing share per active stream per day (max K tickets/day) or dynamic edge-weighted Kelly w_i*f_i with w_i=f_i/sum_j f_j; top-1 highest-edge opportunity per stream/day.
- $1 minimum stake enforced by minimum contracts ceil(1/cost) when desired stake>0 (fractional Kelly overbet friction at small bankrolls).
- Historical asks are proxy/consensus plus recorded markup; real executable order-book quotes are not available historically. Stress grids cover ask-gap/markup/RFQ haircut risk.
- S3 empirical bootstrap draws H per path from the 61 cross-player fills in real_kalshi_combos.jsonl (median 0.6177, wide range 0.0005-1.4255; mostly cross-game long combos), an imperfect proxy for same-game same-player K=2-4 combos.
- S4 F1 causal train-only cell lift is unstable (n=32); pre-registered line0.5_K3 all-games train lift fallback is used for F1 positive-edge gating and documented in audit; S4 F1/F2 base ROI matches FBQ-320 exactly.
- F3 Dec-2026 zero-refit is descriptive only where data exists (S2/S3 parent artifacts; S4 early 2026-27 proxy; S1 unavailable).
- Read-only inputs only; no SQLite writes; no bets/RFQ/trading APIs; no secrets; no live processes touched; no raw prediction dumps retained.
- Read-only inputs only; no SQLite writes; no bets/RFQ/trading APIs; no secrets; no live processes touched; no raw prediction dumps retained.
- Artifacts: `fbq351_multi_stream_escape_engine_empirical_rfq_haircut_and_nhl_s4.py/.json/.md`.
