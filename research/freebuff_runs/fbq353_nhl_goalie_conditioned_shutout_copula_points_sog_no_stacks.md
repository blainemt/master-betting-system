# FBQ-353 — NHL Goalie/Shot-Suppression Conditioned Low-Event NO-Stack Copula

**Verdict:** NO_EDGE | **Deployable-fix gate:** NOT_DEPLOYABLE_FIX

## Hypothesis
NHL same-team low-event NO bundles (Points-NO + Points-NO and Points-NO + SOG-NO) conditioned on goalie/shot-suppression and low-total regimes show positive dependence/lift and post-fee ROI after copula-vs-independence haircut; conditioning expands OOS sample enough to pass strict gates.

## Data / Design
- Inputs (read-only): `fs_nhl_contracts_features.parquet`, `fs_nhl_dataset.parquet`, `rfq_fills.csv` (derived from `data/real_kalshi_combos.jsonl`). No DB writes.
- Rows used: 13596 (points+sog contracts), games=389, players=649, date range 2023-10-10..2026-10-20. Nov 28-29 excluded.
- Folds (strict chronological, zero gid/date overlap asserted): F1 train 2023-24->test 2024-25; F2 train 2023-24+2024-25->test 2025-26. F3 zero-refit sanity omitted in this run due runtime bound (F1/F2 are primary gates).
- Bundles: PP=Points-NO+Points-NO (top-3/top-6 by prior TOI), PS=Points-NO+SOG-NO mixed (top-6 forwards for K=2; top-3 for K=3 due runtime bound). Lines: points 0.5, SOG 1.5.
- Pregame conditioning (train-only thresholds): road underdog (away & home close_p_ml>0.5), low total (close_tot<=5.5), goalie/shot suppression (opp_save_pct_proxy >= train median AND opp_team_sog_a10 <= train median), combinations.
- Copulas (train-only): Clayton (theta from Kendall tau) and Student-t (rho + df grid-MLE) fit on train stack pseudo-observations; joint prob compared vs independence.
- Pricing/ROI: combo ask = prod(leg under/NO asks); combo_p = clip(prod_ask/H,0.01,0.99); Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`. H grid [0.85, 0.9, 0.966, 0.9825]; primary H K2=0.9825, K3=0.966. Observed RFQ medians: H2=0.982554128699368 (n=1), H3(nearest 2-4)=0.9679919268889534 (n=2).
- Stats: B=400 paired cluster bootstrap by date and by gid (95% CI). Full-family BH+Holm over 256 tests. min BH q=0.06384039900249376, min Holm p=0.6384039900249376.

## Fold integrity
- F1 train=['2023-24'] test=['2024-25']: train_rows=3718 test_rows=2892 gid_overlap=0 date_overlap=0 test_range=2024-10-04..2025-04-17
- F2 train=['2023-24', '2024-25'] test=['2025-26']: train_rows=6610 test_rows=2971 gid_overlap=0 date_overlap=0 test_range=2025-10-07..2026-04-16
- F3 train=['2023-24', '2024-25', '2025-26'] test=['2026-27']: train_rows=9581 test_rows=4015 gid_overlap=0 date_overlap=0 test_range=2026-10-07..2026-10-20

## Top cells by min(F1,F2) taker ROI (primary H, n>=50 both folds)
| cell | F1 n | F1 lift | F1 ROI | F1 CI(date) | F1 q_roi(date) | F2 n | F2 lift | F2 ROI | F2 CI(date) | F2 q_roi(date) |
|---|---:|---:|---:|---|---:|---:|---:|---:|---|---:|
| PS|K3|pts0.5|sog1.5|top3|low_total_tight | 165 | 1.575 | 0.144 | [-0.38457913743349126, 0.7792686031353057] | 0.4711216610879219 | 86 | 2.478 | 0.791 | [-0.26733651391077023, 1.9814282902308347] | 0.1920402246416479 |
| PP|K2|pts0.5|sog1.5|top3|all | 92 | 1.408 | 0.126 | [-0.2823092749388579, 0.5307650615005163] | 0.4711216610879219 | 61 | 2.103 | 0.687 | [0.009829445645694941, 1.3302524852753668] | 0.10465639180736683 |
| PP|K2|pts0.5|sog1.5|top6|all | 92 | 1.408 | 0.126 | [-0.28713043533127136, 0.5257717418041659] | 0.4553948462177888 | 61 | 2.103 | 0.687 | [0.028820826977347936, 1.260188147292233] | 0.10214463840399002 |
| PS|K3|pts0.5|sog1.5|top3|road_underdog | 101 | 1.430 | 0.041 | [-0.5172985580965143, 0.8394680293654504] | 0.5854631713399429 | 67 | 2.182 | 0.585 | [-0.2653829293794563, 1.654846124173597] | 0.22269906628776895 |
| PS|K3|pts0.5|sog1.5|top3|goalie_suppress_or_low_total | 208 | 1.333 | -0.033 | [-0.45756927205450054, 0.4544546943453857] | 0.6768264523875496 | 106 | 2.188 | 0.584 | [-0.32472843526072165, 1.7226055386671573] | 0.22589679647036257 |
| PS|K3|pts0.5|sog1.5|top3|all | 323 | 1.287 | -0.067 | [-0.46060648901094015, 0.3421277111218507] | 0.745771933801859 | 216 | 1.869 | 0.353 | [-0.22421324462541253, 1.0945158397252555] | 0.2807166480960719 |
| PS|K2|pts0.5|sog1.5|top6|all | 1879 | 1.016 | -0.186 | [-0.3072199838201022, -0.06079467581541921] | 1.0 | 2056 | 1.195 | -0.042 | [-0.1798287836835201, 0.10953314237190483] | 0.8379052369077307 |
| PS|K2|pts0.5|sog1.5|top6|low_total_tight | 1036 | 1.002 | -0.196 | [-0.34965445240305904, -0.02675324235604417] | 1.0 | 880 | 1.312 | 0.051 | [-0.19215578579251782, 0.30021652997144205] | 0.4711216610879219 |
| PS|K2|pts0.5|sog1.5|top6|goalie_suppress_or_low_total | 1265 | 0.984 | -0.212 | [-0.35504965026121504, -0.023939648335280513] | 1.0 | 1092 | 1.250 | 0.002 | [-0.22786092273996195, 0.24198448163087485] | 0.5892959907922501 |
| PS|K2|pts0.5|sog1.5|top6|goalie_suppress | 563 | 1.002 | -0.195 | [-0.3776244021601127, 0.009469679422622066] | 1.0 | 293 | 0.925 | -0.257 | [-0.6026636328050552, 0.10969852721758411] | 1.0 |
| PS|K2|pts0.5|sog1.5|top6|road_underdog | 625 | 0.913 | -0.266 | [-0.42372833724737957, -0.07242914629632476] | 1.0 | 702 | 1.238 | -0.006 | [-0.2540428510702102, 0.2510617835815883] | 0.6263586317225803 |
| PS|K2|pts0.5|sog1.5|top6|goalie_suppress_road_dog | 238 | 0.802 | -0.354 | [-0.5663588506913134, -0.12713167548096602] | 1.0 | 91 | 0.613 | -0.506 | [-0.8137046695076613, -0.1836655746574027] | 1.0 |

## Copula vs independence (selected cells)
| cell | fold | n | actual joint | indep | clayton | student_t | lift |
|---|---|---:|---:|---:|---:|---:|---:|
| PP|K2|pts0.5|sog1.5|top3|all | F1 | 92 | 0.2608695652173913 | 0.18522189270255926 | 0.2127413014547927 | 0.23111527970005516 | 1.408416475023888 |
| PP|K2|pts0.5|sog1.5|top3|all | F2 | 61 | 0.39344262295081966 | 0.18708196044592726 | 0.21299784602268837 | 0.25048659808217716 | 2.103049497733574 |
| PP|K2|pts0.5|sog1.5|top3|goalie_suppress_or_low_total | F1 | 71 | 0.30985915492957744 | 0.18365692714069776 | 0.19706605340698605 | 0.2026982807907367 | 1.687162906151628 |
| PP|K2|pts0.5|sog1.5|top3|low_total_tight | F1 | 60 | 0.31666666666666665 | 0.1836371993959861 | 0.18363732843324126 | 0.204355242404764 | 1.7244145941467035 |
| PP|K2|pts0.5|sog1.5|top6|all | F1 | 92 | 0.2608695652173913 | 0.18522189270255926 | 0.2127413014547927 | 0.23111527970005516 | 1.408416475023888 |
| PP|K2|pts0.5|sog1.5|top6|all | F2 | 61 | 0.39344262295081966 | 0.18708196044592726 | 0.21299784602268837 | 0.25048659808217716 | 2.103049497733574 |
| PP|K2|pts0.5|sog1.5|top6|goalie_suppress_or_low_total | F1 | 71 | 0.30985915492957744 | 0.18365692714069776 | 0.19706605340698605 | 0.2026982807907367 | 1.687162906151628 |
| PP|K2|pts0.5|sog1.5|top6|low_total_tight | F1 | 60 | 0.31666666666666665 | 0.1836371993959861 | 0.18363732843324126 | 0.204355242404764 | 1.7244145941467035 |
| PS|K2|pts0.5|sog1.5|top6|all | F1 | 1879 | 0.21447578499201703 | 0.21115749023234992 | 0.21115761411310272 | 0.20702635228897126 | 1.0157147859449163 |
| PS|K2|pts0.5|sog1.5|top6|all | F2 | 2056 | 0.25583657587548636 | 0.21405506722790688 | 0.2140551903901172 | 0.21099888276767492 | 1.1951904675215852 |
| PS|K2|pts0.5|sog1.5|top6|goalie_suppress | F1 | 563 | 0.21847246891651864 | 0.2179916510176042 | 0.21809065016810109 | 0.2044909409188822 | 1.0022056711652485 |
| PS|K2|pts0.5|sog1.5|top6|goalie_suppress | F2 | 293 | 0.20136518771331058 | 0.2175761578994976 | 0.21757627996872977 | 0.2021500379826282 | 0.9254928924993925 |
| PS|K2|pts0.5|sog1.5|top6|goalie_suppress_or_low_total | F1 | 1265 | 0.20869565217391303 | 0.21219684697698737 | 0.21219697054039358 | 0.20545643122988141 | 0.9835002505788691 |
| PS|K2|pts0.5|sog1.5|top6|goalie_suppress_or_low_total | F2 | 1092 | 0.27106227106227104 | 0.2167798337888378 | 0.21677995649319742 | 0.2133113564482164 | 1.2504035376570544 |
| PS|K2|pts0.5|sog1.5|top6|goalie_suppress_road_dog | F1 | 238 | 0.18487394957983194 | 0.230518403870586 | 0.23051852388161348 | 0.22600848417117594 | 0.801992146725174 |
| PS|K2|pts0.5|sog1.5|top6|goalie_suppress_road_dog | F2 | 91 | 0.14285714285714285 | 0.23288474092741157 | 0.23288486070266462 | 0.22955971463644462 | 0.6134242298926332 |
| PS|K2|pts0.5|sog1.5|top6|low_total_tight | F1 | 1036 | 0.2133204633204633 | 0.21279815432319898 | 0.21526118817055429 | 0.21701892143634172 | 1.0024544808620428 |
| PS|K2|pts0.5|sog1.5|top6|low_total_tight | F2 | 880 | 0.28295454545454546 | 0.215697386466635 | 0.21569750959805906 | 0.21829433507810012 | 1.3118125819216362 |
| PS|K3|pts0.5|sog1.5|top3|all | F1 | 323 | 0.1021671826625387 | 0.07941444191260905 | 0.07613121625308727 | 0.07613121625308727 | 1.2865063356482151 |
| PS|K3|pts0.5|sog1.5|top3|all | F2 | 216 | 0.1527777777777778 | 0.08174193334128749 | 0.08394522706363058 | 0.08394522706363058 | 1.8690257439826226 |
| PS|K3|pts0.5|sog1.5|top3|goalie_suppress | F1 | 94 | 0.0851063829787234 | 0.08031325362333085 | 0.073217657149367 | 0.073217657149367 | 1.0596804280632477 |
| PS|K3|pts0.5|sog1.5|top3|goalie_suppress_or_low_total | F1 | 208 | 0.10576923076923077 | 0.07932607315490259 | 0.07154474975363066 | 0.07154474975363066 | 1.3333476190443938 |
| PS|K3|pts0.5|sog1.5|top3|goalie_suppress_or_low_total | F2 | 106 | 0.1792452830188679 | 0.0819095267843971 | 0.08495909766700624 | 0.08495909766700624 | 2.1883325426928515 |
| PS|K3|pts0.5|sog1.5|top3|low_total_tight | F1 | 165 | 0.12727272727272726 | 0.08079258252424207 | 0.0729362908144984 | 0.0729362908144984 | 1.575302129184182 |
| PS|K3|pts0.5|sog1.5|top3|low_total_tight | F2 | 86 | 0.19767441860465115 | 0.07975800871126003 | 0.08132051206837189 | 0.08132051206837189 | 2.4784272049753917 |

## Gate result
- EDGE (both F1+F2 pass: n>=50, ROI_taker>0, date+gid 95% CI>0, BH q<=0.05 full-family, primary H): **False**. Cells: none
- DEPLOYABLE_FIX (EDGE + n>=100 both folds): **False**. Cells: none

## Interpretation / limitations
- No cell passed the strict EDGE gate. The best min(F1,F2) ROI cells (PP K2 top-3/top-6 all, PS K3 low_total_tight) show positive lift in both folds but fail full-family BH q<=0.05 and/or have unstable/negative F1 ROI CIs under date/gid cluster bootstrap.
- Goalie/shot-suppression conditioning (opp_save_pct_proxy >= train median AND opp_team_sog_a10 <= train median) and road-underdog conditioning did not produce a robust F1+F2 positive-ROI cell after multiplicity; it reduced sample size without stabilizing post-fee ROI.
- Copula dependence (Clayton/Student-t fit on train pseudo-observations) generally tracks above-independence joint probability directionally, but the executable edge is dominated by haircut/fee/pricing uncertainty, not lack of dependence signal.
- Historical asks are sportsbook-implied under-decimal reciprocals (proxy), not executable Kalshi combo asks; RFQ haircut grid is the execution proxy.
- F3 omitted due runtime bound in this run; primary F1/F2 gates were completed. PS K=3 used top-3 (not top-6) for runtime bound.
- No true GSAx/starting-goalie identity field was present; opp_save_pct_proxy and opp_team_sog_a10 are team-level rolling proxies.
