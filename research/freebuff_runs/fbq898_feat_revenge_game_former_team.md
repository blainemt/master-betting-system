# FBQ-898 - Revenge game (player facing a former team) -> usage and PTS rungs

Research only. No SQLite opened, no db writes, no bets/APIs/secrets, no live wiring.

- Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- Guardrails: real-vig consensus (`nv_over`) only; `translated_main_fair` used=0; DNP excluded; exact taker fee `ceil(7*p*(1-p)*100)/100`.
- F3 coverage: quote ET dates=24, result ET dates=25, strict join set mismatch -> F3 INCONCLUSIVE (CoS-064 guardrail 2).

## Data census
- player-game rows (P): 79146
- market panel rows (M, after DNP/finite filters): 73943
- builder-flag revenge rows: 675; first2 (rev_flag & rev_meet_cnt<=1) rows: 351
- Task-literal prior-meeting revenge flag agrees with builder `revenge` flag on 18993/79146 rows (24%); definitions diverge, so flag semantics are ambiguous.

## Descriptive: first2 vs matched controls (same player, market, stat, line; control rev_flag==0)
- ('player_assists', 'ast'): target n=83, hit=0.5060240963855421, ctrl n=1838, hit=0.484766050054407
- ('player_points', 'pts'): target n=93, hit=0.3225806451612903, ctrl n=650, hit=0.4815384615384615
- ('player_rebounds', 'reb'): target n=90, hit=0.5111111111111111, ctrl n=1806, hit=0.4900332225913621
- ('player_threes', 'tpm'): target n=85, hit=0.35294117647058826, ctrl n=2836, hit=0.46227080394922426

## Walk-forward OOS cells (F1: train 2023-24 -> test 2024-25; F2: train 2023-24+2024-25 -> test 2025-26)
| fold | model | n | n_dates | dBrier_improve | dBrier CI date | dBrier p_date | roi | roi CI date | q_BH |
| F1 | base | 25256 | 162 | 0.01213734166514325 | [0.010710501964187479, 0.013577712851019856] | 0.0 | 0.1610276615962263 | [0.13446861515504765, 0.18829315740484276] | 0.0 |
| F2 | base | 23975 | 161 | 0.012887122404215141 | [0.011397997152434555, 0.014432256428511687] | 0.0 | 0.17592039775378798 | [0.14650764542278386, 0.20481456382690671] | 0.0 |
| F1 | cr_rev_x_star | 25256 | 162 | 0.011919177586645605 | [0.01051415176217631, 0.013406302343413234] | 0.0 | 0.1561186165671847 | [0.1297657874450795, 0.18211061775391318] | 0.0 |
| F2 | cr_rev_x_star | 23975 | 161 | 0.012884609920080921 | [0.011377085338228246, 0.014519408684296563] | 0.0 | 0.17592039775378798 | [0.1487890933066401, 0.20389105919316766] | 0.0 |
| F1 | cr_rev_x_b2b | 25256 | 162 | 0.011386111122370254 | [0.009957385333518252, 0.012864617561496315] | 0.0 | 0.1592587189178045 | [0.13273630794754204, 0.18501368057738496] | 0.0 |
| F2 | cr_rev_x_b2b | 23975 | 161 | 0.012828154181145838 | [0.011325998748314487, 0.014425849081760362] | 0.0 | 0.1755497874275916 | [0.14718318155687604, 0.20427754772310333] | 0.0 |
| F1 | cr_rev_x_rest_1 | 25256 | 162 | 0.012097004512817583 | [0.010632359407312485, 0.013554754773888504] | 0.0 | 0.1574335369629041 | [0.1306519161924158, 0.18179418831409183] | 0.0 |
| F2 | cr_rev_x_rest_1 | 23975 | 161 | 0.012882998790866077 | [0.01132714094733002, 0.01443012637849663] | 0.0 | 0.17541940029582487 | [0.14557942307535696, 0.20582473603156579] | 0.0 |
| F1 | cr_first2_x_star | 25256 | 162 | 0.0119848251628197 | [0.010536217791747703, 0.013389186863321849] | 0.0 | 0.15470028365313201 | [0.12922650907553943, 0.17925364698782584] | 0.0 |
| F2 | cr_first2_x_star | 23975 | 161 | 0.0128872546718731 | [0.011460120567279845, 0.014428048493879238] | 0.0 | 0.17592039775378798 | [0.14818307692687496, 0.20510212628060806] | 0.0 |
| F1 | cr_rev_x_min20 | 25256 | 162 | 0.012068552266061662 | [0.01072666638733382, 0.013607028580919427] | 0.0 | 0.157519307680047 | [0.13299897548505182, 0.1825184449021842] | 0.0 |
| F2 | cr_rev_x_min20 | 23975 | 161 | 0.012814547529913055 | [0.011326230122373864, 0.014389744183640668] | 0.0 | 0.17504837994661177 | [0.14712716530535774, 0.20292840938676468] | 0.0 |

## Feature discovery (dBrier_improve minus base, mean over folds)
- cr_first2_x_star: -7.619211733279636e-05
- cr_rev_x_b2b: -0.00040509938292115043
- cr_rev_x_min20: -7.06821366918374e-05
- cr_rev_x_rest_1: -2.2230382837365795e-05
- cr_rev_x_star: -0.00011033828131593298

## Why NO EDGE
- Hypothesis subgroup (first2 vs former team) is too small: n_target<=93 per stat; pts has no matched controls.
- Target hit rates do not exceed matched controls (pts: 0.32 vs 0.48; reb: 0.51 vs 0.49).
- Feature discovery: no creative interaction (rev x starter/b2b/rest/min20, first2 x starter) improves OOS dBrier over base.
- Generic market-calibration model shows positive ROI in test folds, but this is not the revenge-game hypothesis and does not survive as a hypothesis test.
- Preds csv not written (only if EDGE or DEPLOYABLE FIX).

