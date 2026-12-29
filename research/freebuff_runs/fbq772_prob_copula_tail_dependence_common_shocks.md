# FBQ-772: Conditional copulas for shared pace and shooting shocks

Generated: 2026-12-27T01:48:04Z | Verdict: **INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False) | B=2000 game/ET-date clustered bootstrap

Research only. Zero live wiring, zero bets/orders/APIs/secrets; zero SQLite writes; derived parquet/pickle/jsonl read-only. CoS-064: translated_main_fair used=0; real-vig consensus main NBA historical; F3 real Kalshi asks/mids; ET slate dates; Nov 28-29 excluded; exact ceil taker fee; taker-only (no maker claim); no synthetic combo ROI baseline.

## 1. Objective & Hypotheses
- H1: conditional copula switching Gaussian/Clayton/Gumbel with pregame pace+spread improves OOS joint log-loss vs parent unconditional copula and market independence.
- H2: lower/upper tail-specific dependence reduces overstatement of joint overs among teammates.
- FBQ-727 H1: pair-specific dependence shrunk toward role-pair priors beats unshrunk player-pair correlations.
- FBQ-727 H2: cross-game shared-slate dependence is small but detectable; Student-t factor copula tests multi-leg tail risk.
- Strongest counterargument tested head-on: market already prices shared pace/shooting shocks and teammate allocation; require joint improvement vs both baselines with clustered CIs and BH/Holm.

## 2. Data & Fixed Split
- Historical real-vig NBA legs (consensus_main, spread=po-nv_over<=0.05): **72,946**; by season {'2023-24': 24521, '2024-25': 24979, '2025-26': 23446}.
- Same-game pair panels: F1 train 2023-24 -> test 2024-25 (n_test=719,693); F2 train 2023-24+2024-25 -> test 2025-26 (n_test=647,341); strict chronological, zero game overlap, Nov 28-29 excluded.
- PBP summary_slim parsed games=2474 (2025-26 only); PBP candidates tested in strict 2025-26 chronological folds and frozen prior-season F3.
- F3 Dec-2026 real Kalshi: quote ET dates=19, settled main-line legs=5319, settled tickers=14121, ET dates=17, gate=False.
- F3 pair panel n=129019; DNP/void excluded; ET date from America/New_York conversion.

## 3. Marginal Models (parent marginals)
- F1: n_test=24,979, dLL(model-market)=+0.000041, dBrier=+0.000025 (market-anchored L2 logistic, lam=300.0).
- F2: n_test=23,446, dLL(model-market)=-0.000701, dBrier=-0.000342 (market-anchored L2 logistic, lam=300.0).

## 4. H1/H2: Conditional and Tail Copulas (F1/F2 OOS)
| fold | model | base | n | dLogLoss | CI date | dBrier | CI date | qBH | qHolm |
|---|---|---|---:|---:|---|---:|---|---:|---:|
| F1 | parent_vs_market | - | 719,693 | -0.005475 | [-0.006327230124324031, -0.004806889668361449] | -0.000109 | [-0.00036368789808732165, 0.00016227126196516703] | | |
| F1 | mixture_vs_parent | - | 719,693 | +0.000213 | [0.00013754528814247823, 0.00029116387625267653] | +0.000020 | [-3.9321784084327805e-05, 7.679185656037447e-05] | | |
| F1 | mixture_vs_market | - | 719,693 | -0.005263 | [-0.006141918476388479, -0.004589458454163891] | -0.000090 | [-0.00033888828194542276, 0.0001843179536546214] | | |
| F1 | cond_vs_parent | - | 719,693 | -0.000005 | [-2.740476896805312e-05, 1.86534912360894e-05] | -0.000023 | [-4.023474513043047e-05, -6.705853211915842e-06] | | |
| F1 | cond_vs_market | - | 719,693 | -0.005480 | [-0.0063316274731625875, -0.004818812135913693] | -0.000132 | [-0.0003776378749188958, 0.0001291792432741037] | | |
| F1 | tail_vs_parent | - | 719,693 | -0.000007 | [-4.0603657072356923e-05, 2.4604710709174123e-05] | -0.000009 | [-2.0432958711104855e-05, 2.488948356236846e-06] | | |
| F1 | tail_vs_market | - | 719,693 | -0.005482 | [-0.006333922240909517, -0.004815044184074469] | -0.000118 | [-0.00036797327081898427, 0.00015323859245137302] | | |
| F2 | parent_vs_market | - | 647,341 | -0.003266 | [-0.0036852071670356954, -0.00286797033516994] | -0.000334 | [-0.0005725980737462872, -0.00010276917155188482] | | |
| F2 | mixture_vs_parent | - | 647,341 | +0.000359 | [0.00027302089430380604, 0.00045074113651014325] | +0.000050 | [1.1385922210643449e-05, 9.040798668942716e-05] | | |
| F2 | mixture_vs_market | - | 647,341 | -0.002907 | [-0.0033128727034608886, -0.0025132977505463415] | -0.000284 | [-0.0004857123244331828, -8.790842451069495e-05] | | |
| F2 | cond_vs_parent | - | 647,341 | +0.000077 | [2.1839067161286497e-05, 0.00013035749354196687] | +0.000003 | [-4.6533473113083456e-05, 5.5196507998160374e-05] | | |
| F2 | cond_vs_market | - | 647,341 | -0.003189 | [-0.0035846139693838995, -0.0028096758100023965] | -0.000331 | [-0.0005502432886981795, -0.00011724103595441575] | | |
| F2 | tail_vs_parent | - | 647,341 | -0.000020 | [-3.1869604414864826e-05, -6.808366812231047e-06] | -0.000006 | [-1.073862185489441e-05, 1.5912541769130167e-07] | | |
| F2 | tail_vs_market | - | 647,341 | -0.003286 | [-0.003703480033744118, -0.0028954225859099117] | -0.000340 | [-0.0005795130152296304, -0.00010792485563779521] | | |

- Teammate overstatement calibration:
  - F1: n=321,377 empirical_joint_over=0.22522, parent_q11=0.22360 (overstatement=-0.00162), tail_q11=0.22167 (overstatement=-0.00355), mixture_q11=0.21989; reduction(parent-tail)=+0.00193.
  - F2: n=288,188 empirical_joint_over=0.22548, parent_q11=0.22611 (overstatement=+0.00063), tail_q11=0.22578 (overstatement=+0.00029), mixture_q11=0.22429; reduction(parent-tail)=+0.00034.
- H1 mixture pass=False details={'F1': False, 'F2': False}; H1 cond pass=False {'F1': False, 'F2': False}; H2 tail pass=False {'F1': False, 'F2': False}.

## 5. FBQ-727 H1: Hierarchical Shrunken Pair Dependence
- F1: selected_k=None, cells=38,423, test_pairs=321,377; shrunk dLL_vs_prior=+0.000000, dLL_vs_unshrunk=-0.018848 CI_date=[-0.02043609591272283, -0.017184326031211995]; unshrunk LL=1.383256, prior LL=1.364408.
- F2: selected_k=None, cells=63,623, test_pairs=288,188; shrunk dLL_vs_prior=+0.000000, dLL_vs_unshrunk=-0.023697 CI_date=[-0.025761018818405822, -0.02162997920155152]; unshrunk LL=1.391844, prior LL=1.368147.
- FBQ-727 H1 pass=False {'F1': False, 'F2': False}.

## 6. FBQ-727 H2: Shared-Slate Cross-Game Dependence & Student-t Factor Tail Risk
- F1: same-date n=93,800 mean_resid_prod=+0.000346; diff-date n=80,500 mean=+0.000508; diff=-0.000162 CI_date=[-0.0023936017911954464, 0.0019328767331136037] p=0.5567.
  - t-factor fit: rho_gauss=0.0000, best_nu=20.0, rho_t=0.0000, t_vs_gauss pairs dLL=+0.000003.
  - triples all-3-over: n=19800, empirical=0.10697, pred ind/gauss/t=0.10443/0.10443/0.10446; Brier ind/gauss/t=0.094810/0.094810/0.094809; t_vs_gauss dBrier mean=-6.858358909528823e-07 CI_date=[-1.7218179420937596e-06, 2.98619453291943e-07] p=0.08945527236381809.
- F2: same-date n=97,300 mean_resid_prod=-0.000887; diff-date n=79,500 mean=+0.000142; diff=-0.001029 CI_date=[-0.003598285543523792, 0.0013797637897977608] p=0.7986.
  - t-factor fit: rho_gauss=0.0017, best_nu=4.0, rho_t=0.0014, t_vs_gauss pairs dLL=-0.000002.
  - triples all-3-over: n=19580, empirical=0.10444, pred ind/gauss/t=0.10814/0.10846/0.10856; Brier ind/gauss/t=0.092809/0.092811/0.092812; t_vs_gauss dBrier mean=1.3719000648076929e-06 CI_date=[-2.862453622233403e-06, 5.517524609666661e-06] p=0.7406296851574213.
- FBQ-727 H2 pass=False detect={'F1': False, 'F2': False} triple_risk={'F1': False, 'F2': False}.

## 7. Feature Discovery (strict WF OOS, BH/Holm)
- Feature tests count=20; passing (qBH<=0.05, qHolm<=0.05, d<0)= [].
  - F1 c_box3: coef=+0.0011, dLL=+0.000021 CI_date=[-2.582435763365983e-05, 6.504685625959345e-05], dBrier=+0.000008.
  - F1 c_box_fga_pm: coef=+0.0004, dLL=+0.000019 CI_date=[-1.5916161045518743e-05, 5.2993544002743344e-05], dBrier=-0.000012.
  - F1 c_mkt_span: coef=+0.0012, dLL=-0.000012 CI_date=[-4.249080951524048e-05, 1.8802393324165905e-05], dBrier=-0.000004.
  - F1 c_mkt_books: coef=+0.0098, dLL=+0.000016 CI_date=[-2.1229244474456073e-05, 5.271253244062e-05], dBrier=-0.000014.
  - F2 c_box3: coef=+0.0226, dLL=+0.000105 CI_date=[5.20150151266376e-05, 0.0001559467271981434], dBrier=+0.000008.
  - F2 c_box_fga_pm: coef=-0.0007, dLL=-0.000021 CI_date=[-7.290897718437052e-05, 3.38302418994041e-05], dBrier=-0.000005.
  - F2 c_mkt_span: coef=-0.0012, dLL=-0.000058 CI_date=[-0.00011059945295055204, -5.075794921203854e-06], dBrier=+0.000009.
  - F2 c_mkt_books: coef=+0.0015, dLL=-0.000042 CI_date=[-0.00010071291172067688, 1.522204054154747e-05], dBrier=+0.000004.
  - PBP P1_c_pbp_team3pa (2026-01-01->2026-01-01..2026-02-01): coef=+0.0018, dLL=-0.000076 CI_date=[-0.00018029022771251773, 3.9066744943474286e-05], dBrier=-0.000042.
  - PBP P1_c_pbp_pace_sd (2026-01-01->2026-01-01..2026-02-01): coef=+0.0115, dLL=-0.000064 CI_date=[-0.0001787851135443651, 5.9284276147302125e-05], dBrier=-0.000026.
  - PBP P1_c_pbp_pace (2026-01-01->2026-01-01..2026-02-01): coef=-0.0059, dLL=-0.000096 CI_date=[-0.00019986551513072716, 2.1115520083777745e-05], dBrier=-0.000031.
  - PBP P2_c_pbp_team3pa (2026-02-01->2026-02-01..2026-03-01): coef=-0.0011, dLL=+0.000007 CI_date=[-0.00013559520882948332, 0.00013079859845644367], dBrier=-0.000043.
  - PBP P2_c_pbp_pace_sd (2026-02-01->2026-02-01..2026-03-01): coef=+0.0083, dLL=+0.000018 CI_date=[-0.00012067380263613719, 0.00014560468105029764], dBrier=-0.000020.
  - PBP P2_c_pbp_pace (2026-02-01->2026-02-01..2026-03-01): coef=-0.0097, dLL=+0.000026 CI_date=[-0.00013135747630791398, 0.0001460737992269434], dBrier=-0.000049.
  - PBP P3_c_pbp_team3pa (2026-03-01->2026-03-01..2026-05-01): coef=-0.0055, dLL=+0.000012 CI_date=[-6.936710053551718e-05, 0.00010893186960622408], dBrier=+0.000085.
  - PBP P3_c_pbp_pace_sd (2026-03-01->2026-03-01..2026-05-01): coef=-0.0166, dLL=+0.000076 CI_date=[-1.9875510074393498e-05, 0.00018800054683923924], dBrier=+0.000064.
  - PBP P3_c_pbp_pace (2026-03-01->2026-03-01..2026-05-01): coef=-0.0120, dLL=+0.000004 CI_date=[-8.134674660270199e-05, 0.0001090382670779675], dBrier=+0.000067.
  - F3WF c_quote_spread: coef=-0.0070, dLL=-0.000031 CI_date=[-0.0001315074158130169, 6.653505760273841e-05].
  - F3WF c_quote_minutes: coef=+0.0038, dLL=-0.000032 CI_date=[-6.79921787734021e-05, 4.621160709338537e-05].
  - F3WF c_quote_volume: coef=+0.0074, dLL=-0.000031 CI_date=[-0.00010858026359404464, 4.4761254019997115e-05].

## 8. F3 Dec-2026 Secondary Execution Check (real Kalshi mid/ask)
- Coverage: quote ET dates=19, settled tickers=14121, settled ET dates=17, gate=False.
- parent_vs_market: n=129,019, dLL=+0.000979 CI_date=[8.602405125415926e-05, 0.002046368947216808], dBrier=+0.000028 CI_date=[-2.426662847829613e-05, 7.9014688442e-05].
- cond_vs_parent: n=129,019, dLL=-0.000115 CI_date=[-0.00037237512082498336, 5.7452916154925705e-05], dBrier=-0.000011 CI_date=[-6.132538571497588e-05, 3.147684383895893e-05].
- cond_vs_market: n=129,019, dLL=+0.000864 CI_date=[5.5796907582252786e-05, 0.0017579438664152263], dBrier=+0.000017 CI_date=[-2.5986333723544125e-05, 6.267206085301028e-05].
- tail_vs_parent: n=129,019, dLL=-0.000286 CI_date=[-0.0009345161185944751, 5.153366314280212e-05], dBrier=-0.000004 CI_date=[-2.5604558763303446e-05, 2.1154441621139026e-05].
- F3 cross-game triples: n=2080, emp=0.07837, pred ind/t=0.07240/0.07314, Brier t=0.063539, t_vs_ind dBrier=-9.188218459961957e-05 CI=[-0.00022685531932270403, 5.052702772886901e-05].

## 9. ROI Diagnostic & Guardrails
- F1 YES: n=2, ROI_net_fee=0.07655502392344504, CI_gid=[-1.0, 1.15311004784689], CI_date=[-1.0, 1.15311004784689], qBH=0.5847076461769115.
- F1 NO: n=2112, ROI_net_fee=-0.06314367725562545, CI_gid=[-0.10813982013194105, -0.020771632295656844], CI_date=[-0.10365902676521838, -0.01528115288338121], qBH=0.9945027486256871.
- F2 YES: n=6, ROI_net_fee=0.17483422816336927, CI_gid=[-0.49151174231785166, 0.8735974389724872], CI_date=[-0.49151174231785166, 0.8254710752115834], qBH=0.5847076461769115.
- F2 NO: n=538, ROI_net_fee=-0.07278229250330621, CI_gid=[-0.16088959345858692, 0.017350558252314928], CI_date=[-0.16143975624580503, 0.011855903234587599], qBH=0.9945027486256871.
- No combo-ROI claim: archived same-game combo prices scarce (FBQ-741); independent-product same-player SGP baseline prohibited; real-vig consensus main single-leg diagnostic only.
- No maker-ROI claim: shadow_sim.parquet diagnostic only (<15 dates); maker_fill_simulator not invoked; no SQLite writes; no live/API/bets/secrets; no git commit/push.
- Multiplicity: tests=41, BH<=0.05=9, Holm<=0.05=8.
- Frozen evaluator on teammate pair predictions: n/a brier_skill_vs_market; n=None, rc=0.

## 10. Verdict
- **INCONCLUSIVE** (predictive_pass=False, roi_pass=False, coverage_pass=False).
- Gate: EDGE requires OOS Brier/log-loss improvement over parent and market baselines in F1 and F2 plus fee-adjusted ROI>0 (game+date CI lower>0, q<=0.05, n>=50); DEPLOYABLE FIX requires significant predictive/risk improvement without profitable ROI; otherwise NO EDGE; INCONCLUSIVE if coverage insufficient.

## 11. Artifacts
- Script: `research/freebuff_runs/fbq772_prob_copula_tail_dependence_common_shocks.py`; metrics JSON: `research/freebuff_runs/fbq772_prob_copula_tail_dependence_common_shocks.json`; report: `research/freebuff_runs/fbq772_prob_copula_tail_dependence_common_shocks.md`; predictions CSV: `research/freebuff_runs/fbq772_prob_copula_tail_dependence_common_shocks_preds.csv` (deleted if verdict != EDGE per non-winner disk hygiene).
