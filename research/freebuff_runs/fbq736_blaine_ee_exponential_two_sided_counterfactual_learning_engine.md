# FBQ-736: Exponential Two-Sided Counterfactual Learning Engine & Odds API CLV Forensics

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Fail-closed gate: hist arbitration beats B1_market_close=False, F3 arbitration beats Kalshi mid=False, hist taker ROI pass=False, F3 taker ROI pass=False, coverage gate=True, FDP<=5%=False.

## Data, guardrails, and coverage
- Historical F1/F2 real-vig YES panel rows=156,597 (paired NO rate=1.000), translated_main_fair available=631,421 used=0; spread proxy<=0.05; gid overlap F1=0 F2=0; margin/hit consistency on props=1.0000; odds_hist join rate=0.772 (multi-snap rows=8755).
- F3 real Kalshi panel: 20 ET dates 2026-12-03..2026-12-25, 28,299 YES legs (all-sides rows=56,928, 20 dates), ET/slate agreement=1.0000, results rows=31,540 scalar=387, Nov28-29 rows=0, sports={'NBA': 13387, 'NCAAB': 12818, 'NHL': 2094}, model_p available=26,552, NBA box actuals=13,368 (hit/margin consistency=0.9998). Coverage gate 15+ dates & 23k+ legs=True.
- Maker diagnostic only: shadow_sim ET dates=10 (<15), maker_claim_allowed=False; no maker ROI/EDGE claim. Combos read-only summary: rows=1919, legs_files=65, legs=2046; no ROI claim (0 settlement joins).
- F3 prior-mapped filters: fragile-risk mapped rows=4110/28299 (thr q75=0.6909), prior lucky-rate mapped rows=13611 (thr=0.2500); unmapped legs pass by default. Ladder oracle rows are theoretical hindsight winners (unbounded longshot payout); model rows are causal top-N edge selections.

## Counterfactual decomposition by failure mode
- **Missed legs (opposite-side counterfactual)**: hist selected misses=3368, opposite-side realized post-fee ROI on misses=0.5957, ex-ante opposite mean edge=-0.1321; F3 eval misses=18, opposite realized ROI=0.4551, ex-ante edge=-0.0476.
- **Passed board winners**: hist passed favorite winners=50818 (share of favorite winners=0.9279, cf ROI=0.6303); F3 YES winners never logged in forward tracker=266 of 10911 (share=0.0244, cf ROI=0.5845).
- **Structural whiffs vs 1-unit bad beats (props)**: hist selected prop losses=3366, bad-beat share=0.1604, structural share=0.8396, loss dollars bad-beat=235.98 vs structural=1379.88; F3 NBA props losses=8059, bad-beat share=0.1817, structural share=0.8183.
- **Lucky hits hiding poison legs**: hist prop wins=39066, lucky (cleared by <=1) share=0.2824, selected-win lucky share=0.1333; F3 NBA prop wins=5309, lucky share=0.2366.
- **Wrong-side vs wrong-rung**: binary opposite side always wins a miss; hist book_contract lost rungs=17840, with easier winning rung=1194 (share=0.0669, cf ROI=0.6793); F3 prop lost rungs=9762, easier winning rung share=0.4885.
- **Ladder hindsight replay (hist F1/F2)**: N=10: model win=0.052 roi=1.60 exp_p=0.049 | oracle_max_payout med_log10_mult=3.51 | oracle_top_edge med_mult=384.34; N=15: model win=0.021 roi=-0.81 exp_p=0.016 | oracle_max_payout med_log10_mult=5.07 | oracle_top_edge med_mult=7089.97; N=20: model win=0.003 roi=-0.89 exp_p=0.005 | oracle_max_payout med_log10_mult=6.55 | oracle_top_edge med_mult=134907.49; N=25: model win=0.000 roi=-1.00 exp_p=0.002 | oracle_max_payout med_log10_mult=7.95 | oracle_top_edge med_mult=2501293.34.
- **Ladder hindsight replay (F3 full board)**: N=10: model win=0.050 roi=45.62 exp_p=0.059 | oracle_max_payout med_log10_mult=11.33 | oracle_top_edge med_mult=680.15; N=15: model win=0.000 roi=-1.00 exp_p=0.015 | oracle_max_payout med_log10_mult=16.42 | oracle_top_edge med_mult=11307.32; N=20: model win=0.000 roi=-1.00 exp_p=0.003 | oracle_max_payout med_log10_mult=21.05 | oracle_top_edge med_mult=125651.73; N=25: model win=0.000 roi=-1.00 exp_p=0.001 | oracle_max_payout med_log10_mult=25.35 | oracle_top_edge med_mult=3468676.95.
- **Ladder hindsight replay (F3 eval model)**: N=10: model win=0.000 roi=-1.00 exp_p=0.034 | oracle_max_payout med_log10_mult=10.97 | oracle_top_edge med_mult=228.22; N=15: model win=0.000 roi=-1.00 exp_p=0.019 | oracle_max_payout med_log10_mult=16.01 | oracle_top_edge med_mult=1628.38; N=20: model win=0.000 roi=-1.00 exp_p=0.005 | oracle_max_payout med_log10_mult=20.66 | oracle_top_edge med_mult=10870.92; N=25: model win=0.000 roi=-1.00 exp_p=0.001 | oracle_max_payout med_log10_mult=25.26 | oracle_top_edge med_mult=52008.22.

## Sharp-book CLV forensics (Odds API read-only + Kalshi quote path)
- odds_hist matched rows=80805/98963, corr(odds_close,fair)=0.9989, mean |diff|=0.0016; odds-close vs B1 paired bootstrap d_brier=0.00001 CI_gid=[-0.0000,0.0000] p_cons=0.8443.
- Steam bands (hist odds matched): adverse_-2c_-0.5c: n=1314 hit=0.451 steam=-0.0107 roi=-0.172; adverse_lt_-2c: n=836 hit=0.455 steam=-0.0378 roi=-0.132; flat: n=76363 hit=0.475 steam=0.0000 roi=-0.126; missing: n=18158 hit=0.557 steam=None roi=-0.080; with_us_gt_0.5c: n=2292 hit=0.485 steam=0.0223 roi=-0.132.
- Arbitrated selections: adverse-steam n=189 ROI=-0.2543 vs non-adverse n=7266 ROI=-0.2143.
- F3 quote-path drift: adverse share of board losses=0.4256 vs wins=0.2376; eval misses adverse share=0.3333 vs eval wins=0.0909; adverse_-2c_-0.5c: n=5365 hit=0.317 roi=-0.070; adverse_lt_-2c: n=6855 hit=0.231 roi=-0.109; flat: n=3918 hit=0.324 roi=-0.075; with_us_gt_0.5c: n=12161 hit=0.523 roi=-0.040.

## Model-disagreement arbitration & dual baselines
- F1_ALL_35-70: n=39139 Brier model=0.24810 arb=0.24540 B1=0.24641; dBr(arb-B1)=-0.00101 CI_gid=[-0.0014,-0.0006] q_BH=0.0017 q_Holm=0.0017.
- F2_ALL_35-70: n=54297 Brier model=0.25120 arb=0.24565 B1=0.24689; dBr(arb-B1)=-0.00124 CI_gid=[-0.0017,-0.0008] q_BH=0.0000 q_Holm=0.0000.
- F2_ALL_80-95: n=1414 Brier model=0.09737 arb=0.09059 B1=0.09096; dBr(arb-B1)=-0.00037 CI_gid=[-0.0012,0.0005] q_BH=1.0000 q_Holm=1.0000.
- F3_ALL_35-70: n=2235 Brier model=0.26388 arb=0.23186 Kalshi_mid=0.23176; dBr(arb-mid)=0.00010 CI_gid=[-0.0003,0.0005] q_BH=1.0000.
- F3_ALL_80-95: n=4430 Brier model=0.10978 arb=0.10591 Kalshi_mid=0.10586; dBr(arb-mid)=0.00005 CI_gid=[0.0000,0.0001] q_BH=1.0000.
- **Passed board winners (forward candidate panel)**: graded=24614, passed legs=18883, passed winners=16145 (share of winners=0.7863, cf ROI=0.1327).
- Forward candidate panel (n=29,035, stack eval n=24,614, 18 dates): Brier model=0.13306 cal=0.13102 ask=0.12637 stack=0.12640; stack vs ask dBr=0.00003 CI_gid=[-0.0001,0.0002] p_cons=0.6815; cal vs model dBr=-0.00204 p_cons=0.0000.

## Creative candidate variables (walk-forward, global BH/Holm)
- cv_badbeat_expo: cells=8, BH q<=0.05=0; best F2_NCAAB_cv_badbeat_expo_35-70 dBr=-0.00051 p=0.00320 q=0.0560.
- cv_depth: cells=6, BH q<=0.05=0; best F3_NBA_cv_depth_35-70 dBr=-0.00007 p=0.27922 q=1.0000.
- cv_drift_yes: cells=6, BH q<=0.05=0; best F3_NBA_cv_drift_yes_35-70 dBr=-0.00015 p=0.15885 q=1.0000.
- cv_lucky_hist: cells=6, BH q<=0.05=0; best F1_NHL_cv_lucky_hist_35-70 dBr=-0.00016 p=0.20336 q=1.0000.
- cv_mtt: cells=6, BH q<=0.05=0; best F3_NBA_cv_mtt_35-70 dBr=-0.00005 p=0.18550 q=1.0000.
- cv_steam: cells=5, BH q<=0.05=0; best F2_NHL_cv_steam_35-70 dBr=0.00002 p=0.53937 q=1.0000.

## Post-fee taker ROI arms (exact ceil fees, clustered 95% bootstrap CI)
- F1 ALL_YES: n=41156 ask=0.521 hit=0.476 ROI=-0.1200 CI_gid=[-0.1324,-0.1086] p_cons=1.0000 q=1.0000 vs_favored diff=-0.0326 CI=[-0.0459,-0.0195].
- F1 FAVORED_ONE_SIDE: n=41156 ask=0.587 hit=0.553 ROI=-0.0874 CI_gid=[-0.0959,-0.0797] p_cons=1.0000 q=1.0000 vs_favored diff=0.0000 CI=[0.0000,0.0000].
- F1 MODEL_SELECT: n=18557 ask=0.465 hit=0.455 ROI=-0.0618 CI_gid=[-0.0809,-0.0442] p_cons=1.0000 q=1.0000 vs_favored diff=0.0330 CI=[0.0060,0.0600].
- F1 ARB_SELECT: n=3143 ask=0.437 hit=0.488 ROI=0.0678 CI_gid=[0.0110,0.1266] p_cons=0.0211 q=0.2582 vs_favored diff=0.1973 CI=[0.1201,0.2747].
- F1 ARB_POISON: n=2395 ask=0.437 hit=0.494 ROI=0.0797 CI_gid=[0.0169,0.1455] p_cons=0.0275 q=0.2915 vs_favored diff=0.2132 CI=[0.1231,0.3050].
- F1 ARB_LUCKY: n=2728 ask=0.446 hit=0.500 ROI=0.0715 CI_gid=[0.0096,0.1325] p_cons=0.0173 q=0.2564 vs_favored diff=0.2002 CI=[0.1175,0.2840].
- F1 ARB_POISON_LUCKY: n=2104 ask=0.448 hit=0.510 ROI=0.0897 CI_gid=[0.0205,0.1571] p_cons=0.0144 q=0.2326 vs_favored diff=0.2259 CI=[0.1336,0.3200].
- F1 ARB_CLV: n=3137 ask=0.437 hit=0.487 ROI=0.0664 CI_gid=[0.0093,0.1252] p_cons=0.0228 q=0.2582 vs_favored diff=0.1947 CI=[0.1167,0.2712].
- F1 ARB_ALL: n=2100 ask=0.447 hit=0.509 ROI=0.0889 CI_gid=[0.0204,0.1561] p_cons=0.0149 q=0.2326 vs_favored diff=0.2242 CI=[0.1325,0.3194].
- F2 ALL_YES: n=57807 ask=0.546 hit=0.500 ROI=-0.1161 CI_gid=[-0.1260,-0.1057] p_cons=1.0000 q=1.0000 vs_favored diff=-0.0327 CI=[-0.0433,-0.0228].
- F2 FAVORED_ONE_SIDE: n=57807 ask=0.584 hit=0.553 ROI=-0.0834 CI_gid=[-0.0899,-0.0768] p_cons=1.0000 q=1.0000 vs_favored diff=0.0000 CI=[0.0000,0.0000].
- F2 MODEL_SELECT: n=29274 ask=0.506 hit=0.495 ROI=-0.0579 CI_gid=[-0.0719,-0.0434] p_cons=1.0000 q=1.0000 vs_favored diff=0.0323 CI=[0.0129,0.0514].
- F2 ARB_SELECT: n=4312 ask=0.518 hit=0.592 ROI=0.1005 CI_gid=[0.0544,0.1452] p_cons=0.0000 q=0.0006 vs_favored diff=0.2388 CI=[0.1791,0.3027].
- F2 ARB_POISON: n=3147 ask=0.521 hit=0.586 ROI=0.0827 CI_gid=[0.0259,0.1382] p_cons=0.0015 q=0.0284 vs_favored diff=0.2251 CI=[0.1508,0.2955].
- F2 ARB_LUCKY: n=3939 ask=0.522 hit=0.596 ROI=0.0992 CI_gid=[0.0515,0.1457] p_cons=0.0000 q=0.0011 vs_favored diff=0.2431 CI=[0.1812,0.3082].
- F2 ARB_POISON_LUCKY: n=2918 ask=0.524 hit=0.593 ROI=0.0898 CI_gid=[0.0310,0.1465] p_cons=0.0009 q=0.0182 vs_favored diff=0.2430 CI=[0.1674,0.3152].
- F2 ARB_CLV: n=4127 ask=0.519 hit=0.595 ROI=0.1039 CI_gid=[0.0550,0.1490] p_cons=0.0000 q=0.0006 vs_favored diff=0.2446 CI=[0.1843,0.3075].
- F2 ARB_ALL: n=2822 ask=0.524 hit=0.596 ROI=0.0944 CI_gid=[0.0378,0.1510] p_cons=0.0006 q=0.0157 vs_favored diff=0.2508 CI=[0.1738,0.3240].
- F3 ALL_YES_SIDE: n=22356 dates=17 ask=0.416 hit=0.407 ROI=-0.0537 CI_gid=[-0.0718,-0.0364] p_cons=1.0000 q=1.0000 vs_favored diff=-0.0316 CI=[-0.0515,-0.0106].
- F3 FAVORED_ONE_SIDE: n=22356 dates=17 ask=0.836 hit=0.831 ROI=-0.0221 CI_gid=[-0.0295,-0.0152] p_cons=1.0000 q=1.0000 vs_favored diff=0.0000 CI=[0.0000,0.0000].
- F3 MODEL_EDGE_SELECT: n=15330 dates=17 ask=0.446 hit=0.441 ROI=-0.0417 CI_gid=[-0.0623,-0.0197] p_cons=1.0000 q=1.0000 vs_favored diff=-0.0199 CI=[-0.0407,-0.0008].
- F3 ARB_EDGE_SELECT: n=29 dates=3 ask=0.417 hit=0.379 ROI=-0.1270 CI_gid=[-0.8979,0.4820] p_cons=0.6420 q=1.0000 vs_favored diff=-0.1210 CI=[-0.9021,0.5803].
- F3 ARB_POISON: n=29 dates=3 ask=0.417 hit=0.379 ROI=-0.1270 CI_gid=[-0.8979,0.4820] p_cons=0.6420 q=1.0000 vs_favored diff=-0.1210 CI=[-0.9021,0.5803].
- F3 ARB_LUCKY: n=29 dates=3 ask=0.417 hit=0.379 ROI=-0.1270 CI_gid=[-0.8979,0.4820] p_cons=0.6420 q=1.0000 vs_favored diff=-0.1210 CI=[-0.9021,0.5803].
- F3 ARB_POISON_LUCKY: n=29 dates=3 ask=0.417 hit=0.379 ROI=-0.1270 CI_gid=[-0.8979,0.4820] p_cons=0.6420 q=1.0000 vs_favored diff=-0.1210 CI=[-0.9021,0.5803].
- F3 ARB_CLV: n=22 dates=3 ask=0.425 hit=0.455 ROI=0.0256 CI_gid=[-1.0000,0.5810] p_cons=0.4762 q=1.0000 vs_favored diff=0.0368 CI=[-1.0299,0.7044].
- F3 ARB_ALL: n=22 dates=3 ask=0.425 hit=0.455 ROI=0.0256 CI_gid=[-1.0000,0.5810] p_cons=0.4762 q=1.0000 vs_favored diff=0.0368 CI=[-1.0299,0.7044].
- FWD ALL_FWD: n=24614 ROI=-0.0224 CI_gid=[-0.0277,-0.0172] p_cons=1.0000 q=1.0000.
- FWD CAL_GE_80: n=16211 ROI=-0.0205 CI_gid=[-0.0257,-0.0152] p_cons=1.0000 q=1.0000.
- FWD CAL_GE_75: n=19634 ROI=-0.0222 CI_gid=[-0.0274,-0.0171] p_cons=1.0000 q=1.0000.
- FWD MODEL_GE_80: n=16023 ROI=-0.0192 CI_gid=[-0.0246,-0.0139] p_cons=1.0000 q=1.0000.
- FWD GAP8: n=3009 ROI=-0.0431 CI_gid=[-0.0667,-0.0196] p_cons=0.9997 q=1.0000.
- FWD EDGE_GT0: n=5731 ROI=-0.0223 CI_gid=[-0.0347,-0.0088] p_cons=0.9996 q=1.0000.
- FWD STACK_EDGE_GT0: n=303 ROI=-0.0250 CI_gid=[-0.0897,0.0389] p_cons=0.8550 q=1.0000.

## Multiplicity, FDP, strongest counterargument
- Global tests=297, BH q<=0.05=16, Holm<=0.05=11; FDP null (n_perm=60, cells=6): mean FDP=1.0000, P(any promotion)=1.0000, uncorrected p<=0.05 rate=0.2556, crossfold hist promoted=2 confirmed=0 fdp=1.0000.
- Strongest counterargument: apparent counterfactual EV leakage (especially opposite-side ROI on misses and lucky-hit share) is pure hindsight conditional on losing and cannot be traded ex ante at real asks; tested head-on by causal online arbitration weights (prior folds/dates only), paired clustered bootstrap vs B1_market_close and Kalshi mid/ask, exact ceil fees, poison/lucky/CLV filters fitted only on strictly prior data, global BH/Holm q<=0.05 and permutation FDP gate. Fail-closed result above is the answer.

## Verdict detail & artifacts
- {"verdict": "NO EDGE", "edge": false, "deployable_fix": false, "hist_arb_beats_b1_market_close": false, "f3_arb_beats_kalshi_mid": false, "hist_taker_roi_pass": false, "f3_taker_roi_pass": false, "f3_coverage_gate": true, "fdp_pass_le_5pct": false, "fail_closed_note": "DEPLOYABLE FIX only if chronological OOS arbitration beats B1_market_close (F1/F2) AND Kalshi mid (F3) with game/ET-date clustered 95% CI>0, combined poison/lucky/CLV filter ROI CI>0 & beats favored baseline, BH/Holm q<=0.05, and FDP<=5%; else NO EDGE."}
- Frozen evaluator (F3 arbitration vs Kalshi mid): n=22356, brier_model=0.12958, brier_market=0.12953, log_loss=0.41545, roi_post_fee=-0.04957; blind_recompute result=REPRO_OK_NO_EDGE reproduction_ok=True promotion_edge=FAIL.
- Artifacts: `research/freebuff_runs/fbq736_blaine_ee_exponential_two_sided_counterfactual_learning_engine.py`, `.json`, `.md`, `_preds.csv` (121,319 OOS rows). Read-only parquet/jsonl/quote logs + read-only sqlite URI only; zero SQLite writes; temp verification files deleted; no intermediate dumps retained; no live wiring/API/secrets/bets/git push.
