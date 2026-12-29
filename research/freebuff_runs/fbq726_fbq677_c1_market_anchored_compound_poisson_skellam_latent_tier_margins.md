# FBQ-726 — Market-Anchored Compound-Poisson-Skellam Latent Team-Tier Margin Study

**Verdict:** **NO EDGE** — hist_matched=[]; F3 score vs Kalshi mid pass models=[]; F3 real-ask ROI pass models=[]; B1 realvig pass models=[]; maker AS cut=False.

## Data, coverage, and guardrails
- Read-only study; no live wiring, no SQLite writes, no parquet mutations.
- Quote panel: 525 parquet files (144.72 MB), 28722 raw snapshots -> 27261 filtered tickers; ET dates 19; rows by sport/market: [{'sport': 'NBA', 'market': 'spread', 'n': 3716}, {'sport': 'NBA', 'market': 'total', 'n': 3271}, {'sport': 'NCAAB', 'market': 'spread', 'n': 8041}, {'sport': 'NCAAB', 'market': 'total', 'n': 10705}, {'sport': 'NHL', 'market': 'spread', 'n': 476}, {'sport': 'NHL', 'market': 'total', 'n': 1052}].
- F3 coverage: quote legs=27261 (>=23000 gate=True), ET dates=19 (>=15 gate=True); NCAAB results dates=20; settled F3 dates=19; full coverage gate=True.
- F3 mapping: 1751/1801 events mapped; match methods {'direct_game_id': 1448, 'body_title': 178, 'title': 125, 'unmatched': 50}; settled rows 26485; NCAAB result agreement 11749/11749 (disagree 0).
- Historical rows: NBA=3692, NCAAB=16907, NHL=3932. NCAAB oos alt rows: 377760.
- Maker audit: shadow dates=10 (<15); maker_claim_allowed=False; maker claims made=0.
- Taker fee: `fee_ceil(p)=ceil(7*p*(1-p))/100`; F3 ROI uses Kalshi yes/no asks, `EDGE_MIN=0.01`, global BH/Holm, and cluster bootstrap by event + slate date. NCAAB historical B1 uses de-vig main-line closing odds only; NBA/NHL have no real-vig odds and no maker claims are made.

## Model specification
- Gaussian alt-line baseline: fitted residual bias and sigma on exact training game totals/margins, anchored at closing main total or `-home_spread` (NHL expected margin uses fixed `norm.ppf(close_p_ml)*1.8`; NCAAB F3/alt anchors are the quote-panel main total and favorite spread).
- CPS totals: integer total `T=sum_j j*N_j`, compound-Poisson jump shapes `low=(1:1)`, `mid=(1:2/3,2:1/3)`, `high=(1:2/3,3:1/3)`, FFT characteristic function; tail `P(T>line)=P(T>=floor(line)+1)`.
- CPS-Skellam margins: compound-Poisson positive/negative jumps around expected home margin; activity `a` moment-matched to training margin variance on the mid shape; FFT PMF cached; three mixture components combine shape PMFs through `pi_g`.
- Tier features use prior rolling 10-game total volatility, pace volatility, and foul volatility only (shift before current game), match-quantile thresholds from training, and Dirichlet(1,1,1) EM for `pi_g` (three groups).

## Final fitted parameters
- NBA spread: n_train_games=3692 gids=3692, Gauss bias=-0.1025 sigma=13.6893, CPS bias=-0.1025 a=44.2759, pi=[[0.394435, 0.398976, 0.206588], [0.365167, 0.389168, 0.245664], [0.327968, 0.376763, 0.295269]], tier_counts=[1231, 1230, 1231], thresholds={'median': 0.21192319037251148, 'q1': 0.20061720999922697, 'q2': 0.22382579348947276}, n_f3=3585.
- NBA total: n_train_games=3692 gids=3692, Gauss bias=0.4809 sigma=17.8821, CPS bias=0.4809 a=NA, pi=[[0.378431, 0.36028, 0.26129], [0.46334, 0.359494, 0.177166], [0.455845, 0.376388, 0.167768]], tier_counts=[1231, 1230, 1231], thresholds={'median': 0.21192319037251148, 'q1': 0.20061720999922697, 'q2': 0.22382579348947276}, n_f3=3155.
- NHL spread: n_train_games=3932 gids=3932, Gauss bias=0.0636 sigma=2.5344, CPS bias=0.0636 a=1.4328, pi=[[0.146864, 0.683335, 0.169801], [0.147926, 0.679771, 0.172303], [0.1202, 0.692912, 0.186888]], tier_counts=[1311, 1310, 1311], thresholds={'median': 0.6956085018323879, 'q1': 0.6613126078686709, 'q2': 0.7315582191869062}, n_f3=470.
- NHL total: n_train_games=3932 gids=3932, Gauss bias=0.1161 sigma=2.3293, CPS bias=0.1161 a=NA, pi=[[0.902377, 0.08594, 0.011683], [0.9245, 0.066081, 0.009419], [0.901313, 0.088166, 0.010521]], tier_counts=[1311, 1310, 1311], thresholds={'median': 0.6956085018323879, 'q1': 0.6613126078686709, 'q2': 0.7315582191869062}, n_f3=1052.
- NCAAB spread: n_train_games=16907 gids=16907, Gauss bias=-0.0123 sigma=11.2043, CPS bias=-0.0123 a=28.3053, pi=[[0.328, 0.438605, 0.233395], [0.30809, 0.457251, 0.23466], [0.326681, 0.457016, 0.216302]], tier_counts=[5636, 5635, 5636], thresholds={'median': 0.2756924303491008, 'q1': 0.2577312162284009, 'q2': 0.29392280234089596}, n_f3=7770.
- NCAAB total: n_train_games=16907 gids=16907, Gauss bias=0.7237 sigma=16.5288, CPS bias=0.7237 a=NA, pi=[[0.16614, 0.276698, 0.557163], [0.18453, 0.288808, 0.526662], [0.181726, 0.276279, 0.541995]], tier_counts=[5636, 5635, 5636], thresholds={'median': 0.2756924303491008, 'q1': 0.2577312162284009, 'q2': 0.29392280234089596}, n_f3=10453.

## Historical folds (F1/F2)
| fold | sport | market | model | baseline | n | d_brier | d_ll | q_BH_global | pass |
|---|---|---|---|---|---:|---:|---:|---:|---|
| F1 | NBA | spread | CPS | GAUSS | 24600 | 0.00005 | 0.00030 | 0.4095 | False |
| F1 | NBA | spread | CPS_MIX | GAUSS | 24600 | 0.00012 | 0.00077 | 1.0000 | False |
| F1 | NBA | total | CPS | GAUSS | 20910 | 0.00013 | 0.00032 | 0.8953 | False |
| F1 | NBA | total | CPS_MIX | GAUSS | 20910 | 0.00018 | 0.00044 | 0.4926 | False |
| F1 | NHL | spread | CPS | GAUSS | 10496 | 0.00109 | 0.00284 | 0.0000 | False |
| F1 | NHL | spread | CPS_MIX | GAUSS | 10496 | 0.00116 | 0.00296 | 0.0000 | False |
| F1 | NHL | total | CPS | GAUSS | 6560 | 0.00205 | 0.00550 | 0.0320 | False |
| F1 | NHL | total | CPS_MIX | GAUSS | 6560 | 0.00008 | 0.00041 | 1.0000 | False |
| F1 | NCAAB | spread | CPS | GAUSS | 103698 | -0.00000 | 0.00008 | 1.0000 | False |
| F1 | NCAAB | spread | CPS | B1_REALVIG | 960 | 0.00014 | 0.00027 | 1.0000 | False |
| F1 | NCAAB | spread | CPS_MIX | GAUSS | 103698 | -0.00001 | 0.00008 | 1.0000 | False |
| F1 | NCAAB | spread | CPS_MIX | B1_REALVIG | 960 | 0.00014 | 0.00027 | 1.0000 | False |
| F1 | NCAAB | total | CPS | GAUSS | 69132 | -0.00002 | 0.00091 | 1.0000 | False |
| F1 | NCAAB | total | CPS | B1_REALVIG | 585 | 0.00014 | 0.00029 | 1.0000 | False |
| F1 | NCAAB | total | CPS_MIX | GAUSS | 69132 | -0.00009 | -0.00072 | 0.0000 | True |
| F1 | NCAAB | total | CPS_MIX | B1_REALVIG | 585 | 0.00016 | 0.00031 | 1.0000 | False |
| F2 | NBA | spread | CPS | GAUSS | 24620 | 0.00012 | 0.00045 | 0.0665 | False |
| F2 | NBA | spread | CPS_MIX | GAUSS | 24620 | 0.00007 | 0.00043 | 1.0000 | False |
| F2 | NBA | total | CPS | GAUSS | 20927 | -0.00014 | -0.00034 | 1.0000 | False |
| F2 | NBA | total | CPS_MIX | GAUSS | 20927 | -0.00008 | -0.00017 | 1.0000 | False |
| F2 | NHL | spread | CPS | GAUSS | 10496 | 0.00094 | 0.00263 | 0.0000 | False |
| F2 | NHL | spread | CPS_MIX | GAUSS | 10496 | 0.00097 | 0.00257 | 0.0000 | False |
| F2 | NHL | total | CPS | GAUSS | 6560 | 0.00370 | 0.00936 | 0.0000 | False |
| F2 | NHL | total | CPS_MIX | GAUSS | 6560 | 0.00085 | 0.00222 | 0.1920 | False |
| F2 | NCAAB | spread | CPS | GAUSS | 102654 | -0.00002 | -0.00001 | 1.0000 | False |
| F2 | NCAAB | spread | CPS | B1_REALVIG | 864 | -0.00048 | -0.00097 | 0.4926 | False |
| F2 | NCAAB | spread | CPS_MIX | GAUSS | 102654 | 0.00001 | 0.00004 | 1.0000 | False |
| F2 | NCAAB | spread | CPS_MIX | B1_REALVIG | 864 | -0.00048 | -0.00097 | 0.4926 | False |
| F2 | NCAAB | total | CPS | GAUSS | 68436 | 0.00018 | 0.00174 | 0.0000 | False |
| F2 | NCAAB | total | CPS | B1_REALVIG | 604 | 0.00023 | 0.00046 | 1.0000 | False |
| F2 | NCAAB | total | CPS_MIX | GAUSS | 68436 | -0.00002 | -0.00050 | 1.0000 | False |
| F2 | NCAAB | total | CPS_MIX | B1_REALVIG | 604 | 0.00013 | 0.00026 | 1.0000 | False |

## F3 scoring vs Kalshi mid (real ask/settlement)
| sport | market | subset | model | n | Brier_model | Brier_mid | d_brier | d_ll | q_BH_global | pass |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---|
| NBA | spread | all | CPS | 3585 | 0.16203 | 0.16088 | 0.00114 | 0.00391 | 0.1986 | False |
| NBA | spread | main | CPS | 109 | 0.24941 | 0.25035 | -0.00094 | -0.00187 | 1.0000 | False |
| NBA | total | all | CPS | 3155 | 0.15627 | 0.15534 | 0.00093 | 0.00320 | 0.2112 | False |
| NBA | total | main | CPS | 109 | 0.24973 | 0.24803 | 0.00170 | 0.00341 | 0.5022 | False |
| NHL | spread | all | CPS | 470 | 0.17235 | 0.16788 | 0.00447 | 0.01031 | 1.0000 | False |
| NHL | spread | main | CPS | 119 | 0.24889 | 0.23669 | 0.01220 | 0.02541 | 0.8953 | False |
| NHL | total | all | CPS | 1052 | 0.14602 | 0.14046 | 0.00555 | 0.01625 | 0.1555 | False |
| NHL | total | main | CPS | 119 | 0.25368 | 0.24492 | 0.00876 | 0.01754 | 0.0665 | False |
| NCAAB | spread | all | CPS | 7770 | 0.13587 | 0.13473 | 0.00114 | 0.00307 | 0.0672 | False |
| NCAAB | spread | main | CPS | 650 | 0.25002 | 0.24609 | 0.00392 | 0.00845 | 0.1920 | False |
| NCAAB | total | all | CPS | 10453 | 0.16574 | 0.16461 | 0.00113 | 0.00418 | 0.0851 | False |
| NCAAB | total | main | CPS | 645 | 0.25009 | 0.24736 | 0.00273 | 0.00546 | 0.0823 | False |
| NBA | spread | all | CPS_MIX | 3585 | 0.16216 | 0.16088 | 0.00128 | 0.00397 | 0.0678 | False |
| NBA | spread | main | CPS_MIX | 109 | 0.24936 | 0.25035 | -0.00099 | -0.00198 | 1.0000 | False |
| NBA | total | all | CPS_MIX | 3155 | 0.15633 | 0.15534 | 0.00098 | 0.00294 | 0.0823 | False |
| NBA | total | main | CPS_MIX | 109 | 0.24975 | 0.24803 | 0.00173 | 0.00345 | 0.5112 | False |
| NHL | spread | all | CPS_MIX | 470 | 0.17216 | 0.16788 | 0.00427 | 0.00923 | 1.0000 | False |
| NHL | spread | main | CPS_MIX | 119 | 0.24874 | 0.23669 | 0.01205 | 0.02511 | 0.8841 | False |
| NHL | total | all | CPS_MIX | 1052 | 0.14382 | 0.14046 | 0.00336 | 0.00878 | 0.3298 | False |
| NHL | total | main | CPS_MIX | 119 | 0.25157 | 0.24492 | 0.00665 | 0.01330 | 0.0678 | False |
| NCAAB | spread | all | CPS_MIX | 7770 | 0.13585 | 0.13473 | 0.00112 | 0.00320 | 0.0576 | False |
| NCAAB | spread | main | CPS_MIX | 650 | 0.25002 | 0.24609 | 0.00392 | 0.00845 | 0.1555 | False |
| NCAAB | total | all | CPS_MIX | 10453 | 0.16547 | 0.16461 | 0.00086 | 0.00233 | 0.1986 | False |
| NCAAB | total | main | CPS_MIX | 645 | 0.25006 | 0.24736 | 0.00270 | 0.00540 | 0.0823 | False |

## F3 real-ask taker ROI (fee included)
| subset | model | trades | dates | gids | ROI | CI_lo_gid | CI_hi_gid | CI_lo_date | CI_hi_date | q_BH_global | pass |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| all | CPS | 4420 | 19 | 746 | -0.05626 | -0.09691 | -0.01494 | -0.10177 | -0.01494 | 0.0589 | False |
| main | CPS | 534 | 19 | 426 | -0.12306 | -0.20753 | -0.03628 | -0.20178 | -0.05608 | 0.0320 | False |
| all | CPS_MIX | 3575 | 19 | 704 | -0.05746 | -0.10201 | -0.01033 | -0.09909 | -0.02262 | 0.0823 | False |
| main | CPS_MIX | 524 | 19 | 414 | -0.10654 | -0.19432 | -0.02009 | -0.18483 | -0.03204 | 0.0669 | False |

## Gates and interpretation
- Hist matched models (F1∩F2): []; F1 pass ['CPS_MIX']; F2 pass []; NCAAB B1 realvig pass [].
- F3 score pass models: [] (0 cells); F3 ROI pass models: [] (0 cells); edge models: []; deployable models: [].
- Final verdict **NO EDGE** — hist_matched=[]; F3 score vs Kalshi mid pass models=[]; F3 real-ask ROI pass models=[]; B1 realvig pass models=[]; maker AS cut=False. No maker claims; F3 trades are fee-inclusive asks, no `translated_main_fair` or `fs_parlay_legs` used for ROI/EDGE.

## Artifacts
- JSON: `research/freebuff_runs/fbq726_fbq677_c1_market_anchored_compound_poisson_skellam_latent_tier_margins.json`
- Predictions CSV (F3 OOS rows): `research/freebuff_runs/fbq726_fbq677_c1_market_anchored_compound_poisson_skellam_latent_tier_margins_preds.csv`
- Script: `research/freebuff_runs/fbq726_fbq677_c1_market_anchored_compound_poisson_skellam_latent_tier_margins.py`

## Verified 5-line MASTER summary
1. **Verdict:** NO EDGE — hist_matched=[]; F3 score vs Kalshi mid pass models=[]; F3 real-ask ROI pass models=[]; B1 realvig pass models=[]; maker AS cut=False.
2. **Coverage and mapping:** 27261 filtered real quote tickers; F3 settled 26485 rows over 19 ET dates; NCAAB result agreement 11749/11749; full coverage gate=True.
3. **Historical:** F1/F2 hist matched=[]; NCAAB B1 realvig pass=[]; Gaussian baseline fitted on exact integer outcomes.
4. **F3:** score vs Kalshi mid pass=[] (0 cells), fee-inclusive real-ask ROI pass=[] (0 cells); no maker claims (shadow 10 dates <15).
5. **Artifacts:** `fbq726_fbq677_c1_market_anchored_compound_poisson_skellam_latent_tier_margins.json`, `fbq726_fbq677_c1_market_anchored_compound_poisson_skellam_latent_tier_margins.md`, `fbq726_fbq677_c1_market_anchored_compound_poisson_skellam_latent_tier_margins_preds.csv`; exact-fee, multiplicities, and fail-closed gates applied.
