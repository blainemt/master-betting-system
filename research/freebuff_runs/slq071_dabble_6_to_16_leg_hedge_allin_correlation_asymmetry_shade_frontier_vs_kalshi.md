# SLQ-071: Dabble 6-to-16 leg Hedge & All-In structural audit - empirical intra-slip correlation & line shading break-even frontier vs Kalshi sub-25x combos/rollovers

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; confidence=high).

## Strongest counterargument (tested head-on)

Hypothesis: Dabble line shading plus (N-1)/N and (N-2)/N Hedge near-miss erosion under positive correlation overwhelm unpriced correlation, leaving 12-16 leg Dabble Hedge dominated by 6-leg slips and Kalshi singles/rollovers

- Tested head-on: **confirmed=True**. Strongest counterargument CONFIRMED=True: realized same-game pace/total aligned D2 rho_mean=-0.00232197 across F1/F2/F3 vs minimum critical rho*=0.0 for All-In to beat Hedge; BH+Holm positive verified Dabble ROI arms (shade>=5%)=0; strict EDGE-qualifying arms=0; XRES-033 passes=14. Best verified analytic no-shade p* at 7.5% additive drag: N=16 hedge rho=0.4 p*=0.15903339.

- Realized D2 same-game pace/total aligned rho_mean=-0.00232197 over 18 fold/topology/N cells; minimum critical rho* for All-In to beat Hedge=0.0.
- Best verified analytic cell under 7.5% additive implied-prob drag: N=16 hedge rho=0.4 p*=0.15903339 (table-documented; ledger-checked where slip return_x saved).

## Payout-table audit

- Ledger: 98 slips; modes={'hedge': 80, 'unknown': 12, 'speculative': 6}; leg counts={'16': 85, '20': 2, '14': 1, '18': 1, '15': 4, '5': 1, '11': 1, '8': 1, '12': 1, '6': 1}.
- Hedge return_x check: 74/74 match published table.
- Ledger hit recompute: 87/87 match.
- All-In N<=12 table-documented (help-center JSON), ledger-unverified (no all-in slips); All-In N=14/16 has NO documented multiplier and is UNVERIFIED 1500x sensitivity only.

## Analytical break-even frontier (verified multipliers, additive shade)

| N | mode | rho | p* shade0 | p* shade5% | p* shade7.5% | near-miss share (m=1,2) |
|---|---|---|---|---|---|---|
| 6 | all_in | 0.00 | 0.5407 | 0.5907 | 0.6157 | 0.0000 |
| 6 | all_in | 0.20 | 0.4039 | 0.4539 | 0.4789 | 0.0000 |
| 6 | all_in | 0.40 | 0.2845 | 0.3345 | 0.3595 | 0.0000 |
| 6 | hedge | 0.00 | 0.5492 | 0.5992 | 0.6242 | 0.3137 |
| 6 | hedge | 0.20 | 0.4314 | 0.4814 | 0.5064 | 0.2046 |
| 6 | hedge | 0.40 | 0.3223 | 0.3723 | 0.3973 | 0.1406 |
| 8 | all_in | 0.00 | 0.5346 | 0.5846 | 0.6096 | 0.0000 |
| 8 | all_in | 0.20 | 0.3509 | 0.4009 | 0.4259 | 0.0000 |
| 8 | all_in | 0.40 | 0.2106 | 0.2606 | 0.2856 | 0.0000 |
| 8 | hedge | 0.00 | 0.5566 | 0.6066 | 0.6316 | 0.5392 |
| 8 | hedge | 0.20 | 0.4121 | 0.4621 | 0.4871 | 0.3417 |
| 8 | hedge | 0.40 | 0.2847 | 0.3347 | 0.3597 | 0.2339 |
| 10 | all_in | 0.00 | 0.5372 | 0.5872 | 0.6122 | 0.0000 |
| 10 | all_in | 0.20 | 0.3134 | 0.3634 | 0.3884 | 0.0000 |
| 10 | all_in | 0.40 | 0.1620 | 0.2120 | 0.2370 | 0.0000 |
| 10 | hedge | 0.00 | 0.5606 | 0.6106 | 0.6356 | 0.6993 |
| 10 | hedge | 0.20 | 0.3992 | 0.4492 | 0.4742 | 0.5052 |
| 10 | hedge | 0.40 | 0.2628 | 0.3128 | 0.3378 | 0.3725 |
| 12 | all_in | 0.00 | 0.5437 | 0.5937 | 0.6187 | 0.0000 |
| 12 | all_in | 0.20 | 0.2852 | 0.3352 | 0.3602 | 0.0000 |
| 12 | all_in | 0.40 | 0.1283 | 0.1783 | 0.2033 | 0.0000 |
| 12 | hedge | 0.00 | 0.5607 | 0.6107 | 0.6357 | 0.6565 |
| 12 | hedge | 0.20 | 0.3565 | 0.4065 | 0.4315 | 0.4571 |
| 12 | hedge | 0.40 | 0.2028 | 0.2528 | 0.2778 | 0.3289 |
| 14* | all_in | 0.00 | 0.5931 | 0.6431 | 0.6681 | 0.0000 |
| 14* | all_in | 0.20 | 0.3186 | 0.3686 | 0.3936 | 0.0000 |
| 14* | all_in | 0.40 | 0.1449 | 0.1949 | 0.2199 | 0.0000 |
| 14 | hedge | 0.00 | 0.5338 | 0.5838 | 0.6088 | 0.4515 |
| 14 | hedge | 0.20 | 0.3029 | 0.3529 | 0.3779 | 0.3750 |
| 14 | hedge | 0.40 | 0.1463 | 0.1963 | 0.2213 | 0.2661 |
| 16* | all_in | 0.00 | 0.6331 | 0.6831 | 0.7081 | 0.0000 |
| 16* | all_in | 0.20 | 0.3474 | 0.3974 | 0.4224 | 0.0000 |
| 16* | all_in | 0.40 | 0.1598 | 0.2098 | 0.2348 | 0.0000 |
| 16 | hedge | 0.00 | 0.5292 | 0.5792 | 0.6042 | 0.2063 |
| 16 | hedge | 0.20 | 0.2372 | 0.2872 | 0.3122 | 0.1281 |
| 16 | hedge | 0.40 | 0.0840 | 0.1340 | 0.1590 | 0.0802 |

Critical rho* where All-In p* < Hedge p* (verified N<=12; 14/16 sensitivity): N6=0.0, N8=0.0, N10=0.0, N12=0.0, N14=0.38, N16=None.
- At realized-like rho=0, best verified break-even is N=16 Hedge: p*=0.5292 at 0% shade, 0.5792 at 5% drag, 0.6042 at 7.5% drag; N=14 Hedge is 0.5338/0.5838/0.6088 and N=8 All-In is 0.5346/0.5846/0.6096. All-In has slightly lower p* than Hedge at rho=0 for N<=12, so positive correlation is NOT required for All-In to win on break-even p*; for N=14 Hedge wins until rho~0.38, and N=16 Hedge stays lower than the unverified 1500x All-In through rho=0.4.
- Hedge near-miss tier contributions at break-even (N=12, rho=0: m0=0.2414, m1=0.3631, m2=0.2934; rho=0.30: m0=0.5889, m1=0.2812, m2=0.1060; N=16 rho=0: m0=0.3779, m1=0.1345, m2=0.0718; rho=0.30: m0=0.8673, m1=0.0837, m2=0.0167). Near-miss shares compress as rho rises, but the all-hit tier dominates the lower p*, so realized rho~0 leaves no correlation benefit.

## Empirical replay (F1 F2 F3; real-vig F1/F2, real Kalshi asks F3; universe fair 0.25-0.75, ask 0.05-0.95)

| fold | topology | N | tickets | dates | realized hit | rho_mean | P(N/N) | P((N-1)/N) | P((N-2)/N) |
|---|---|---|---|---|---|---|---|---|---|
| F1 | D1_independent_cross_game | 6 | 2000 | 80 | 0.4944 | 0.00624524 | 0.0190 | 0.0825 | 0.2435 |
| F1 | D1_independent_cross_game | 12 | 2000 | 40 | 0.4998 | -0.00124217 | 0.0005 | 0.0020 | 0.0155 |
| F1 | D1_independent_cross_game | 16 | 1980 | 30 | 0.4979 | 0.00114866 | 0.0000 | 0.0000 | 0.0040 |
| F1 | D2_same_game_pace_total_stack | 6 | 2262 | 174 | 0.4791 | -0.01182272 | 0.0080 | 0.0738 | 0.2219 |
| F1 | D2_same_game_pace_total_stack | 12 | 2262 | 174 | 0.4757 | -0.00823731 | 0.0000 | 0.0009 | 0.0084 |
| F1 | D2_same_game_pace_total_stack | 16 | 2132 | 164 | 0.4806 | -0.00472 | 0.0000 | 0.0000 | 0.0005 |
| F2 | D1_independent_cross_game | 6 | 1925 | 77 | 0.5046 | -0.00279183 | 0.0140 | 0.0997 | 0.2348 |
| F2 | D1_independent_cross_game | 12 | 2000 | 40 | 0.5005 | 0.00154631 | 0.0010 | 0.0035 | 0.0170 |
| F2 | D1_independent_cross_game | 16 | 1980 | 30 | 0.4989 | 0.00288239 | 0.0000 | 0.0015 | 0.0020 |
| F2 | D2_same_game_pace_total_stack | 6 | 2223 | 171 | 0.4845 | 0.00495906 | 0.0157 | 0.0895 | 0.2056 |
| F2 | D2_same_game_pace_total_stack | 12 | 2223 | 171 | 0.4804 | -0.00205572 | 0.0000 | 0.0027 | 0.0094 |
| F2 | D2_same_game_pace_total_stack | 16 | 2080 | 160 | 0.4840 | -0.00503348 | 0.0000 | 0.0000 | 0.0010 |
| F3 | D1_independent_cross_game | 6 | 994 | 14 | 0.5020 | -0.01087756 | 0.0141 | 0.0875 | 0.2455 |
| F3 | D1_independent_cross_game | 12 | 1000 | 10 | 0.5007 | 0.00327317 | 0.0010 | 0.0040 | 0.0120 |
| F3 | D1_independent_cross_game | 16 | 999 | 9 | 0.5008 | 0.00318093 | 0.0000 | 0.0000 | 0.0010 |
| F3 | D2_same_game_pace_total_stack | 6 | 357 | 17 | 0.4706 | 0.00584197 | 0.0196 | 0.0756 | 0.1681 |
| F3 | D2_same_game_pace_total_stack | 12 | 357 | 17 | 0.4806 | -0.00428975 | 0.0000 | 0.0000 | 0.0112 |
| F3 | D2_same_game_pace_total_stack | 16 | 336 | 16 | 0.4976 | 0.00597941 | 0.0000 | 0.0030 | 0.0000 |

- F3 D1 cross-game arms flagged TOO SHORT (n_days<14): 5 cells; F3 D1 N=6 has 14 dates, N>=8 has 9-12 dates (flagged, not used for EDGE). F3 D2 has 16-17 dates.
- Empirical Dabble ROI point estimates are negative across F1/F2/F3 for verified Hedge tiers; the highest verified point estimate is a single rare All-In jackpot cell (see below) with BH q=1.0 and CI spanning zero.

## Best empirical verified Dabble cells (shade=0..7.5% stated)

- F2|D1_independent_cross_game|N12|all_in|shade0: ROI=0.5000 dateCI=[-1.0, 2.75] gidCI=[-1.0, 2.80923397] BH=1.0 Holm=1.0 too_short=False verified=True
- F2|D1_independent_cross_game|N12|all_in|shade25: ROI=0.4625 dateCI=[-1.0, 2.65625] gidCI=[-1.0, 2.71400312] BH=1.0 Holm=1.0 too_short=False verified=True
- F2|D1_independent_cross_game|N12|all_in|shade50: ROI=0.4250 dateCI=[-1.0, 2.5625] gidCI=[-1.0, 2.61877227] BH=1.0 Holm=1.0 too_short=False verified=True
- F3|D2_same_game_pace_total_stack|N10|all_in|shade0: ROI=0.4006 dateCI=[-1.0, 3.20168067] gidCI=[-1.0, 3.32916072] BH=1.0 Holm=1.0 too_short=False verified=True
- F2|D1_independent_cross_game|N12|all_in|shade75: ROI=0.3875 dateCI=[-1.0, 2.46875] gidCI=[-1.0, 2.52354142] BH=1.0 Holm=1.0 too_short=False verified=True
- F3|D2_same_game_pace_total_stack|N10|all_in|shade25: ROI=0.3655 dateCI=[-1.0, 3.09663866] gidCI=[-1.0, 3.22093171] BH=1.0 Holm=1.0 too_short=False verified=True
- F3|D2_same_game_pace_total_stack|N10|all_in|shade50: ROI=0.3305 dateCI=[-1.0, 2.99159664] gidCI=[-1.0, 3.11270269] BH=1.0 Holm=1.0 too_short=False verified=True
- F3|D2_same_game_pace_total_stack|N10|all_in|shade75: ROI=0.2955 dateCI=[-1.0, 2.88655462] gidCI=[-1.0, 3.00447367] BH=1.0 Holm=1.0 too_short=False verified=True

## Kalshi comparator cells (D2 same-game stacks, representative)

- F1 N=6 KALSHI_SINGLES: ROI=-0.1268 dateCI=[-0.14873415801463144, -0.10348942961525531] gidCI=[-0.14947133140085736, -0.10473782685371541] p_raw=0.0009995002498750624 n_eligible=2262 dates=174 too_short=False
- F1 N=6 KALSHI_ROLLOVER2: ROI=-0.2031 dateCI=[-0.2639476568570101, -0.13904231350373658] gidCI=[-0.26850931744768053, -0.13934898088971198] p_raw=0.0009995002498750624 n_eligible=2262 dates=174 too_short=False
- F1 N=6 KALSHI_COMBO_SUB25: ROI=-0.4554 dateCI=[-1.0, 0.7920664010572588] gidCI=[-1.0, 0.9164973878578272] p_raw=0.4867566216891554 n_eligible=34 dates=25 too_short=False
- F1 N=6 KALSHI_COMBO_ALLCUT: ROI=-0.8083 dateCI=[-0.893243872195134, -0.7107916669089592] gidCI=[-0.8998568957967081, -0.7043931098888992] p_raw=0.0009995002498750624 n_eligible=2262 dates=174 too_short=False
- F1 N=16 KALSHI_SINGLES: ROI=-0.1245 dateCI=[-0.14323352441645482, -0.1049870126711508] gidCI=[-0.14259497810267255, -0.1055956929873899] p_raw=0.0009995002498750624 n_eligible=2132 dates=164 too_short=False
- F1 N=16 KALSHI_ROLLOVER2: ROI=-0.2742 dateCI=[-0.34116288733779054, -0.20392989800706945] gidCI=[-0.34095475805975745, -0.20776420573482243] p_raw=0.0009995002498750624 n_eligible=2132 dates=164 too_short=False
- F1 N=16 KALSHI_COMBO_ALLCUT: ROI=-1.0000 dateCI=[-1.0, -1.0] gidCI=[-1.0, -1.0] p_raw=0.0009995002498750624 n_eligible=2132 dates=164 too_short=False
- F2 N=6 KALSHI_SINGLES: ROI=-0.1145 dateCI=[-0.13898464524694876, -0.08973032561713117] gidCI=[-0.13709784103325062, -0.09130955802762859] p_raw=0.0009995002498750624 n_eligible=2223 dates=171 too_short=False
- F2 N=6 KALSHI_ROLLOVER2: ROI=-0.2368 dateCI=[-0.30026620539605664, -0.17404325353861116] gidCI=[-0.3035547523340909, -0.17483303142266604] p_raw=0.0009995002498750624 n_eligible=2223 dates=171 too_short=False
- F2 N=6 KALSHI_COMBO_SUB25: ROI=-1.0000 dateCI=[-1.0, -1.0] gidCI=[-1.0, -1.0] p_raw=0.0009995002498750624 n_eligible=18 dates=18 too_short=False
- F2 N=6 KALSHI_COMBO_ALLCUT: ROI=-0.6367 dateCI=[-0.7628219157584, -0.49738817380721995] gidCI=[-0.7599345244998169, -0.5036447382922813] p_raw=0.0009995002498750624 n_eligible=2223 dates=171 too_short=False
- F2 N=16 KALSHI_SINGLES: ROI=-0.1191 dateCI=[-0.13867673731381258, -0.0998578787909171] gidCI=[-0.1372492621881942, -0.10090934996371023] p_raw=0.0009995002498750624 n_eligible=2080 dates=160 too_short=False
- F2 N=16 KALSHI_ROLLOVER2: ROI=-0.2659 dateCI=[-0.3333876306519484, -0.1968746611671403] gidCI=[-0.3341336897043758, -0.19537321136676655] p_raw=0.0009995002498750624 n_eligible=2080 dates=160 too_short=False
- F2 N=16 KALSHI_COMBO_ALLCUT: ROI=-1.0000 dateCI=[-1.0, -1.0] gidCI=[-1.0, -1.0] p_raw=0.0009995002498750624 n_eligible=2080 dates=160 too_short=False
- F3 N=6 KALSHI_SINGLES: ROI=-0.0203 dateCI=[-0.11018339249896747, 0.07715504246732213] gidCI=[-0.11808396242452518, 0.07105027246753413] p_raw=0.6736631684157921 n_eligible=357 dates=17 too_short=False
- F3 N=6 KALSHI_ROLLOVER2: ROI=0.0879 dateCI=[-0.2010521407760847, 0.38886401497526285] gidCI=[-0.26785801102067913, 0.4726706057824405] p_raw=0.6376811594202898 n_eligible=357 dates=17 too_short=False
- F3 N=6 KALSHI_COMBO_SUB25: ROI=0.1826 dateCI=[-1.0, 2.3112239694015955] gidCI=[-1.0, 2.3112239694015955] p_raw=0.703648175912044 n_eligible=14 dates=11 too_short=True
- F3 N=6 KALSHI_COMBO_ALLCUT: ROI=-0.3946 dateCI=[-1.0, 0.3955323364244036] gidCI=[-1.0, 0.355701675633903] p_raw=0.2798600699650175 n_eligible=357 dates=17 too_short=False
- F3 N=16 KALSHI_SINGLES: ROI=0.0247 dateCI=[-0.04839623136930179, 0.11029750453515075] gidCI=[-0.046265512198995815, 0.09037619956113135] p_raw=0.5297351324337831 n_eligible=336 dates=16 too_short=False
- F3 N=16 KALSHI_ROLLOVER2: ROI=0.0978 dateCI=[-0.14133142310704574, 0.3804025161964743] gidCI=[-0.18506173256458444, 0.3993384782007519] p_raw=0.5727136431784108 n_eligible=336 dates=16 too_short=False
- F3 N=16 KALSHI_COMBO_ALLCUT: ROI=-1.0000 dateCI=[-1.0, -1.0] gidCI=[-1.0, -1.0] p_raw=0.0009995002498750624 n_eligible=336 dates=16 too_short=False

## Kalshi head-to-head / paired deltas (top 8)

- F3|D1_independent_cross_game|N12|all_in|shade0|paired_vs_rollover2: delta_ROI=0.68197134 dateCI=[-0.86980597, 3.70905239] gidCI=[-0.89067079, 3.98313443] BH=1.0 Holm=1.0 XRES=False too_short=True
- F3|D1_independent_cross_game|N12|all_in|shade25|paired_vs_rollover2: delta_ROI=0.64447134 dateCI=[-0.86980597, 3.59655239] gidCI=[-0.89067079, 3.86149961] BH=1.0 Holm=1.0 XRES=False too_short=True
- F2|D1_independent_cross_game|N12|all_in|shade0|paired_vs_rollover2: delta_ROI=0.6105912 dateCI=[-0.91986335, 2.87748589] gidCI=[-0.91724844, 2.92556911] BH=1.0 Holm=1.0 XRES=False too_short=False
- F3|D1_independent_cross_game|N12|all_in|shade50|paired_vs_rollover2: delta_ROI=0.60697134 dateCI=[-0.86980597, 3.48405239] gidCI=[-0.89067079, 3.73986478] BH=1.0 Holm=1.0 XRES=False too_short=True
- F2|D1_independent_cross_game|N12|all_in|shade0|paired_vs_singles: delta_ROI=0.59814557 dateCI=[-0.9062247, 2.84658171] gidCI=[-0.90431974, 2.91512762] BH=1.0 Holm=1.0 XRES=True too_short=False
- F2|D1_independent_cross_game|N12|all_in|shade25|paired_vs_rollover2: delta_ROI=0.5730912 dateCI=[-0.91986335, 2.78373589] gidCI=[-0.91724844, 2.83060869] BH=1.0 Holm=1.0 XRES=False too_short=False
- F3|D1_independent_cross_game|N12|all_in|shade75|paired_vs_rollover2: delta_ROI=0.56947134 dateCI=[-0.86980597, 3.37155239] gidCI=[-0.89067079, 3.61822995] BH=1.0 Holm=1.0 XRES=False too_short=True
- F3|D1_independent_cross_game|N12|all_in|shade0|paired_vs_singles: delta_ROI=0.5616237 dateCI=[-0.96288395, 3.58045364] gidCI=[-0.95172576, 3.80282218] BH=1.0 Holm=1.0 XRES=False too_short=True

## Compounding & M1 controls (summary)

- 780 arm/B0 records computed ($1 discrete bankroll, B0 in [10, 25, 100], circular ET-date block bootstrap B=2000 block=5, M1 constant-dollar turnover-matched).
- F3|D1_independent_cross_game|N12|all_in|shade0 B0=25: E[logW]/slate=-0.00034554 CI=[-0.05090504, 0.0980406] det_ROI=-0.11764706 P(ruin)=0.0 delta_vs_M1=0.01012834 (p=0.77561219)
- F3|D1_independent_cross_game|N12|all_in|shade50 B0=25: E[logW]/slate=-0.00164275 CI=[-0.05090504, 0.08985865] det_ROI=-0.109375 P(ruin)=0.0 delta_vs_M1=0.010556 (p=0.76261869)
- F3|D1_independent_cross_game|N12|all_in|shade0 B0=100: E[logW]/slate=-0.00314895 CI=[-0.06506572, 0.10390347] det_ROI=-0.10714286 P(ruin)=0.0 delta_vs_M1=0.00751747 (p=0.84657671)
- F2|D1_independent_cross_game|N10|all_in|shade0 B0=100: E[logW]/slate=-0.00450468 CI=[-0.02095625, 0.01612658] det_ROI=-0.07258784 P(ruin)=0.0195 delta_vs_M1=0.05559135 (p=0.74162919)
- F3|D1_independent_cross_game|N12|all_in|shade50 B0=100: E[logW]/slate=-0.00478314 CI=[-0.06506572, 0.09839619] det_ROI=-0.13109756 P(ruin)=0.0 delta_vs_M1=0.00760815 (p=0.8195902)
- F2|D1_independent_cross_game|N16|hedge|shade0 B0=25: E[logW]/slate=-0.00496636 CI=[-0.01432377, 0.00148738] det_ROI=-0.35151515 P(ruin)=0.014 delta_vs_M1=-0.00185988 (p=0.06296852)

## Multiplicity & XRES-033

- Tests=1760; BH q<=0.05=746; Holm<=0.05=0; min raw p=0.0009995; min BH q=0.00277902; min Holm=1.0.
- XRES-033 noise-floor passes=14/288 (threshold 2*SD of matched Kalshi singles control).
- Maker diagnostic: no maker ROI/EDGE claim; {"source":"research/freebuff_runs/fbq404_work/shadow_sim.parquet via maker_fill_simulator.py","claim":false,"note":"No maker-priced ROI/EDGE claim is made in SLQ-071; diagnostic only.","rows_total":9989,"shadow_dates":10,"strict_fill_bid1c":{"n":2508,"fill_rate":0.25107618,"E_y_given_fill":0.51036683,"E_y_all":0.50565622,"adverse_selection_pp":0.4711}}

## Guardrails

- Read-only SQLite (`odds_hist.db` URI mode=ro audit only); no writes/bets/APIs/secrets/git commits.
- Real-vig consensus_main/book_contract only; translated_main_fair used=0; F3 real Kalshi asks joined to results.jsonl on ET slate dates.
- Nov 28-29 excluded (logged n_excl); exact ceil taker fee; B=2000 game- and ET-date cluster bootstrap; full-grid BH+Holm; XRES-033 noise floor.
- No raw prediction dumps created (compact JSON/MD/script only).

Reproduce with `python3 research/freebuff_runs/slq071_dabble_6_to_16_leg_hedge_allin_correlation_asymmetry_shade_frontier_vs_kalshi.py`.
