# FBQ-385: NHL PP1 Bivariate Poisson & Zero-Inflated Shared-PP-Event Copula

Generated: 2026-12-23T16:23:56. Study: FBQ-385. Verdict: **NO EDGE**

## 1. Hypothesis and pre-registered design
Same-team NHL PP1 linemates share the same power-play scoring events. We model their joint point/SOG outcomes with a shared-event bivariate count model X1=Z1+Zpp, X2=Z2+Zpp (Zpp~Poisson(lambda_pp)) with a zero-inflated shutout/shared-event mixture pi_shutout conditioned on an opposing-goalie GSAx proxy, anchored exactly to closing market marginals. Benchmarks: Independence, Gaussian copula, Clayton copula. Families A (Points-YES+YES), B (Points-NO+NO), C (Points-NO + SOG-NO). Folds F1 2023-24->2024-25, F2 2023-24..2024-25->2025-26, plus zero-refit Dec-2026 real Kalshi combos. Nov 28-29 excluded; zero gid/date overlap; B=1000 game- and date-clustered bootstrap; BH and Holm over the pre-registered primary family.

## 2. Data audit and definitions
- Dataset rows=160757, seasons={'2023-24': 47221, '2024-25': 47225, '2025-26': 47231, '2026-27': 19080}, team-games=8932, team shutout rate=0.0517.
- PP1 proxy: top-5 team-game by strictly-prior `pp_unit_prior` (exact `pp_unit_prior==1` does not exist; max ~0.133). Pair counts AB by season={'2023-24': 1601, '2024-25': 1582, '2025-26': 1517, '2026-27': 1682}; C by season={'2023-24': 831, '2024-25': 1162, '2025-26': 1419, '2026-27': 1675}.
- Dec-2026 unique non-live spread<=0.05 box-matched NHL points legs=58; same-team PP1 pairs=30. Family C unavailable (no SOG legs).
- Opponent environment covariates: `opp_pens_drawn` (penalty-rate proxy), `opp_ppg_against` (PK-GA proxy), `pp_toi_prior` geometric mean (`shared_TOI_prior`), `home`. GSAx not locally available: `opp_save_pct_proxy = 1 - opp_team_ga10/opp_team_sog_a10` with backup/goalie-b2b/workload.

## 3. Folds
| Fold | Train | Test | AB train/test | C train/test | gid overlap | test games | test dates |
|---|---|---|---:|---:|---:|---:|---|
| F1 | 2023-24 | 2024-25 | 1601/1582 | 831/1162 | 0 | 96 | 2024-10-04..2025-04-17 |
| F2 | 2023-24,2024-25 | 2025-26 | 3183/1517 | 1993/1419 | 0 | 92 | 2025-10-07..2026-04-16 |

## 4. OOS joint Brier / log-loss (negative delta = better than baseline)
| Fold | Fam | n | Model Brier | Ind Brier | Gau Brier | Cla Brier | Model LL | Ind LL | dBrier vs Ind (gid / date CI) | dBrier vs Gau (gid / date CI) | dLL vs Ind (gid / date CI) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| F1 | A | 1582 | 0.22340 | 0.21953 | 0.21759 | 0.21762 | 0.63874 | 0.63101 | 0.00386634 (-0.00462404,0.0117274 / -0.00419521,0.0114127) | 0.00581178 (-0.000786621,0.0124263 / -0.000785177,0.0119612) | 0.00773673 (-0.0116143,0.025191 / -0.0126474,0.0260919) |
| F1 | B | 1582 | 0.19546 | 0.19433 | 0.19314 | 0.19282 | 0.58178 | 0.57926 | 0.00113216 (-0.000895126,0.00305483 / -0.000763387,0.00310117) | 0.00232521 (-0.00214837,0.00684548 / -0.00180011,0.0071779) | 0.00251082 (-0.00309256,0.00778922 / -0.00275301,0.00755132) |
| F1 | C | 1162 | 0.16746 | 0.16743 | 0.16735 | 0.16731 | 0.51817 | 0.51821 | 3.46561e-05 (-0.00050815,0.000547254 / -0.000507253,0.000545977) | 0.000111277 (-0.000187849,0.000419265 / -0.000182302,0.000414638) | -3.89026e-05 (-0.00175631,0.00144891 / -0.00175869,0.00153653) |
| F2 | A | 1517 | 0.19875 | 0.19454 | 0.19755 | 0.19730 | 0.58698 | 0.57677 | 0.00421182 (-0.000382381,0.00859451 / -0.000516542,0.00874391) | 0.00120242 (-0.00192241,0.00432681 / -0.00203074,0.00456835) | 0.0102104 (-3.76503e-06,0.021275 / -0.000590839,0.0212012) |
| F2 | B | 1517 | 0.22257 | 0.22532 | 0.21814 | 0.21772 | 0.64315 | 0.65240 | -0.00274867 (-0.00579184,7.29083e-05 / -0.00604115,0.000273182) | 0.00443433 (0.000939729,0.0082626 / 0.000822965,0.00825822) | -0.00925637 (-0.019904,-0.000924392 / -0.0189283,-0.000707764) |
| F2 | C | 1419 | 0.18628 | 0.18666 | 0.18596 | 0.18586 | 0.56162 | 0.56329 | -0.000377237 (-0.00160405,0.000723867 / -0.00170124,0.000729177) | 0.000324036 (-0.000769929,0.00128892 / -0.000769147,0.00138382) | -0.0016666 (-0.00562271,0.00202454 / -0.00576668,0.00200699) |

## 5. Primary-H ROI (taker fee, post-fee EV>0 selection) and Dec-2026
| Fold | Fam | n_sel | sum_cost | ROI | gid CI | date CI |
|---|---|---:|---:|---:|---|---|
| F1 | A | 41 | 15.938000130117091 | -0.18433932150404034 | [-0.6851015471720275,0.3284296248243516] | [-0.7173061054254272,0.3233000519186119] |
| F1 | B | 1 | 0.23028238821913946 | -1.0 | [None,None] | [None,None] |
| F1 | C | 0 | 0.0 | None | [None,None] | [None,None] |
| F2 | A | 34 | 12.368583790424076 | -0.5148999997360021 | [-0.8225354300237147,-0.17003121670938764] | [-0.7960998612544349,-0.17104633041275968] |
| F2 | B | 0 | 0.0 | None | [None,None] | [None,None] |
| F2 | C | 0 | 0.0 | None | [None,None] | [None,None] |

### Dec-2026 zero-refit real Kalshi combos
- Family A: n_pairs=30, event_rate=0.0333, Brier=0.03341, LL=0.16415, mean_p=0.0291, ROI taker H=0.618: selected n=3, ROI=-1.0, all-rows ROI=-0.22942643391521195.
- Family B: n_pairs=30, event_rate=0.9667, Brier=0.07689, LL=0.30852, mean_p=0.7756, ROI taker H=0.618: selected n=0, ROI=None, all-rows ROI=-0.031314454721166445.
- Family C: real_kalshi_combos Dec-2026 has no NHL SOG series legs.

## 6. Multiplicity and gates
- Primary family: 60 planned / 52 finite; BH q<=0.05=0, Holm p<=0.05=0, min BH q=0.4545454545454546, min Holm p=0.6233766233766234.
- Deployable candidates: []; Edge candidates: [].
- Family A: deployable=False, edge=False, dec_roi_taker_Hprimary=-1.0; deploy_reasons=['F1:A:independence:brier:gid:delta=0.003866336891634607,hi=0.011727442921332707,q=0.999000999000999', 'F1:A:independence:brier:date:delta=0.003866336891634607,hi=0.011412673808648013,q=0.999000999000999', 'F1:A:independence:log_loss:gid:delta=0.007736734973845222,hi=0.025190955628984674,q=0.999000999000999', 'F1:A:independence:log_loss:date:delta=0.007736734973845222,hi=0.026091909200554816,q=0.999000999000999']; roi_reasons=[]
- Family B: deployable=False, edge=False, dec_roi_taker_Hprimary=None; deploy_reasons=['F1:B:independence:brier:gid:delta=0.0011321625560792498,hi=0.003054828212503731,q=0.999000999000999', 'F1:B:independence:brier:date:delta=0.0011321625560792498,hi=0.003101167959713473,q=0.999000999000999', 'F1:B:independence:log_loss:gid:delta=0.002510816389102484,hi=0.007789222102090132,q=0.999000999000999', 'F1:B:independence:log_loss:date:delta=0.002510816389102484,hi=0.007551319357063289,q=0.999000999000999']; roi_reasons=[]
- Family C: deployable=False, edge=False, dec_roi_taker_Hprimary=None; deploy_reasons=['F1:C:independence:brier:gid:delta=3.465614093618406e-05,hi=0.0005472535700812877,q=0.999000999000999', 'F1:C:independence:brier:date:delta=3.465614093618406e-05,hi=0.0005459767355160618,q=0.999000999000999', 'F1:C:independence:log_loss:gid:delta=-3.8902643757827917e-05,hi=0.0014489077514390591,q=0.999000999000999', 'F1:C:independence:log_loss:date:delta=-3.8902643757827917e-05,hi=0.001536525383280717,q=0.999000999000999']; roi_reasons=[]

## 7. Verdict: **NO EDGE**
- The shared-event bivariate Poisson model is anchored exactly to closing marginals; if it does not beat Independence and Gaussian on both joint Brier and joint log-loss in both F1/F2 with clustered CIs below zero and BH q<=0.05, it is not a deployable fix. Positive post-fee ROI also requires F1/F2 clustered CIs above zero with BH q<=0.05 and non-negative Dec-2026 ROI. Historical asks are sportsbook reciprocal-decimal proxies, not executable Kalshi combo quotes; RFQ haircuts H grid is an execution proxy.

## 8. Five-line verified summary
1. **Verdict:** **NO EDGE** (DEPLOYABLE_FIX=False, EDGE=False); Bivariate Poisson + zero-inflated shared-PP-event model anchored to closing marginals, PP1 top-5 team-game proxy, families A/B/C, F1/F2 strict walk-forward + Dec-2026 zero-refit, Nov 28-29 excluded, B=1000 gid/date clustered bootstrap.
2. **OOS joint deltas vs closing marginals (gidCI/dateCI):** F1 A: dBrier ind=0.00386634 [-0.00462404,0.0117274]/[-0.00419521,0.0114127] gau=0.00581178 [-0.000786621,0.0124263]/[-0.000785177,0.0119612]; dLL ind=0.00773673 [-0.0116143,0.025191]/[-0.0126474,0.0260919] gau=0.01253 [-0.00233355,0.0261692]/[-0.00278478,0.0269483]; F1 B: dBrier ind=0.00113216 [-0.000895126,0.00305483]/[-0.000763387,0.00310117] gau=0.00232521 [-0.00214837,0.00684548]/[-0.00180011,0.0071779]; dLL ind=0.00251082 [-0.00309256,0.00778922]/[-0.00275301,0.00755132] gau=0.00736316 [-0.00562558,0.0211006]/[-0.00433394,0.0207097]; F1 C: dBrier ind=3.46561e-05 [-0.00050815,0.000547254]/[-0.000507253,0.000545977] gau=0.000111277 [-0.000187849,0.000419265]/[-0.000182302,0.000414638]; dLL ind=-3.89026e-05 [-0.00175631,0.00144891]/[-0.00175869,0.00153653] gau=0.0003994 [-0.000480631,0.00137244]/[-0.000507162,0.00129738]; F2 A: dBrier ind=0.00421182 [-0.000382381,0.00859451]/[-0.000516542,0.00874391] gau=0.00120242 [-0.00192241,0.00432681]/[-0.00203074,0.00456835]; dLL ind=0.0102104 [-3.76503e-06,0.021275]/[-0.000590839,0.0212012] gau=0.00325974 [-0.00403209,0.0105028]/[-0.00397063,0.010408]; F2 B: dBrier ind=-0.00274867 [-0.00579184,7.29083e-05]/[-0.00604115,0.000273182] gau=0.00443433 [0.000939729,0.0082626]/[0.000822965,0.00825822]; dLL ind=-0.00925637 [-0.019904,-0.000924392]/[-0.0189283,-0.000707764] gau=0.0129294 [0.0028574,0.0235297]/[0.00362069,0.0233477]; F2 C: dBrier ind=-0.000377237 [-0.00160405,0.000723867]/[-0.00170124,0.000729177] gau=0.000324036 [-0.000769929,0.00128892]/[-0.000769147,0.00138382]; dLL ind=-0.0016666 [-0.00562271,0.00202454]/[-0.00576668,0.00200699] gau=0.000808007 [-0.00223413,0.00366287]/[-0.00226613,0.00364543].
3. **Multiplicity:** primary m=52 tests, BH q<=0.05 count=0, Holm p<=0.05 count=0, min BH q=0.4545454545454546, min Holm p=0.6233766233766234.
4. **Dec-2026 zero-refit real Kalshi:** A: n=30 event=0.0333 ROI_taker_H0.618=-1.0 (n_sel=3, all_rows=-0.22942643391521195); B: n=30 event=0.9667 ROI_taker_H0.618=None (n_sel=0, all_rows=-0.031314454721166445); family C unavailable (no SOG legs).
5. **Artifacts:** `fbq385_nhl_pp1_bivariate_poisson_zero_inflated_shared_event_copula.py/.json/.md`; read-only derived parquets and read-only `data/real_kalshi_combos.jsonl` (no SQLite opened), no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git push.
