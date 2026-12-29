# FBQ-621 — Dabble Fixed-Multiplier / Kalshi Combo EV & Compounding Frontier

**Verdict: NO EDGE. DEPLOYABLE FIX: NO.** The dual-baseline requirements are not met; architecture summaries below are research diagnostics, not a deployment/ROI claim.

## Coverage and audit
- Settled quote panel: 29,792 valid quote sides across 18 ET dates (2026-12-03 to 2026-12-25); 15-date and 23k-leg gate: **True**.
- Player-prop pool match: 11,827 sides / 16 ET dates / 188 games; settlement mismatches dropped: 0.
- F1/F2 baseline: only `consensus_main` real-vig closes. F3 executable cost: real Kalshi quote-time-log ask plus exact cent-ceil taker fee; F3 market comparator: side-specific Kalshi midpoint.
- `translated_main_fair` rows used for ROI/EDGE: **0**. All raw box/quote timestamps are converted to `America/New_York` ET slate dates before joins; Nov 28–29 excluded.
- No SQLite, maker pricing, order/RFQ API, betting, or live process access. Maker ROI is not claimed.

## F1/F2 probability benchmark
Positive Brier/log-loss gain means `p_cal` beats real-vig `B1_market_close`; inference is clustered by gid and ET date with BH and Holm adjustment. Both F1 and F2 must pass for any EDGE claim.

| Fold | n | ET dates | Model / B1 Brier | Model / B1 log-loss | Brier gain CI date / gid | BH q / Holm p |
|---|---:|---:|---|---|---|---|
| F1 | 50,032 | 161 | 0.24463830330202077 / 0.24476541795753662 | 0.6821993118786848 / 0.6824450639220274 | date [-0.00014277533818273037, 0.0002667048514324712]; gid [-0.00010808669542036438, 0.000347965588181221] | 0.6179944900159363 / 1.0 |
- F1 log-loss gain CI: date [-0.000304842910408992, 0.0005281225596621907]; gid [-0.0002388925514281021, 0.0006904756100292797]; date BH q / Holm p 0.6179944900159363 / 1.0.
| F2 | 47,096 | 159 | 0.2453104250658678 / 0.24538144281668203 | 0.6836692896003155 / 0.68380680786657 | date [-0.00015673155382057194, 0.00027915004658193604]; gid [-0.00011872594255306741, 0.0002917960186320906] | 0.6179944900159363 / 1.0 |
- F2 log-loss gain CI: date [-0.000323945266619645, 0.0005565665465023284]; gid [-0.00024806888137919207, 0.0005981147427302228]; date BH q / Holm p 0.6179944900159363 / 1.0.

## F3 matched model vs Kalshi mid

Positive Brier gain means model beats Kalshi mid. These comparisons do not substitute for F1/F2 B1 evidence.

- n=11,827; dates=16; model/mid Brier=0.136766543848694/0.1358228735097658; model/mid log-loss=0.4427836285136045/0.4363308588885479; calibrated model p=0.5167061399554553; hit rate=0.4979284687579268.
- F3_brier_gain_vs_Kalshi_mid_by_gid: gain=-0.0011260545371564598, CI95=[-0.0019228000957951154, -0.00037234532601355524], BH q=0.00558873172997372, Holm p=0.006983573152356381.
- F3_brier_gain_vs_Kalshi_mid_by_date: gain=-0.0009416159653435133, CI95=[-0.001396185163996441, -0.0003930438615943676], BH q=0.0039637194429917215, Holm p=0.006983573152356381.
- F3_logloss_gain_vs_Kalshi_mid_by_gid: gain=-0.007296166184035018, CI95=[-0.011914530753418619, -0.0031316902224549506], BH q=0.0039637194429917215, Holm p=0.005913952068487877.
- F3_logloss_gain_vs_Kalshi_mid_by_date: gain=-0.005784804300477206, CI95=[-0.00860892577425985, -0.0026888748699722526], BH q=0.0039637194429917215, Holm p=0.006983573152356381.

## Architecture diagnostics

Dabble uses the local published payout schedule (2-leg 3x, 3-leg 6x, 5-leg 25x, 6-leg 40x, and 16-leg hedge schedule). Kalshi singles use real asks and exact taker fees. Fixed-ticket expected returns use independent leg probabilities and are compared with realized joint results. Because the model fails the F3 Kalshi-mid baseline (and F1/F2 do not significantly beat B1), all model-expectation numbers here are diagnostics and must not be interpreted as ROI claims.

### kalshi_35_65_singles
- Dates/tickets: 16/293; realized net: {'mean': 0.018342661718495287, 'ci95': [-0.07603362586686606, 0.1155981013204234], 'p_two_sided': 0.7252917362717113, 'clusters': 16}; model expectation: {'mean': 0.025931344388145552, 'ci95': [0.012169399143815493, 0.04225607887423796], 'p_two_sided': 0.0051535041143728425, 'clusters': 16}; Kalshi-mid expectation: {'mean': -0.05141341153284082, 'ci95': [-0.05438183682640227, -0.04819493247470922], 'p_two_sided': 3.2567919033187152e-15, 'clusters': 16}.
### fixed_2
- Dates/tickets: 15/15; realized net: {'mean': 0.2, 'ci95': [-0.6, 1.0], 'p_two_sided': 0.6185599512335765, 'clusters': 15}; model expectation: {'mean': 0.5392195972095829, 'ci95': [0.42684147338776446, 0.6103399021411966], 'p_two_sided': 7.7651107121528e-08, 'clusters': 15}; Kalshi-mid expectation: {'mean': 0.18853000000000003, 'ci95': [0.108499875, 0.23332000000000003], 'p_two_sided': 0.00020503871066520686, 'clusters': 15}.
- expected ticket payout uses Poisson-binomial independence; realized outcomes preserve observed slate dependence.
### fixed_3
- Dates/tickets: 14/14; realized net: {'mean': 0.2857142857142857, 'ci95': [-1.0, 1.5714285714285714], 'p_two_sided': 0.6824622344107663, 'clusters': 14}; model expectation: {'mean': 1.1152879837963001, 'ci95': [0.8358395865905863, 1.302417311992109], 'p_two_sided': 9.592899188264396e-07, 'clusters': 14}; Kalshi-mid expectation: {'mean': 0.46737414285714296, 'ci95': [0.3036086897321429, 0.5641823374999999], 'p_two_sided': 5.316070431645744e-05, 'clusters': 14}.
- expected ticket payout uses Poisson-binomial independence; realized outcomes preserve observed slate dependence.
### fixed_5
- Dates/tickets: 12/12; realized net: {'mean': 3.1666666666666665, 'ci95': [-1.0, 9.416666666666666], 'p_two_sided': 0.28362084334242754, 'clusters': 12}; model expectation: {'mean': 3.097280206270843, 'ci95': [2.4782971065742005, 3.6088910268412495], 'p_two_sided': 7.525360907704455e-07, 'clusters': 12}; Kalshi-mid expectation: {'mean': 1.326981026985677, 'ci95': [1.0069770870227868, 1.5724689255664064], 'p_two_sided': 2.8227675472365107e-06, 'clusters': 12}.
- expected ticket payout uses Poisson-binomial independence; realized outcomes preserve observed slate dependence.
### fixed_6
- Dates/tickets: 10/10; realized net: {'mean': 3.0, 'ci95': [-1.0, 11.0], 'p_two_sided': 0.4724044424553535, 'clusters': 10}; model expectation: {'mean': 3.3168749929538413, 'ci95': [2.454573159554734, 4.1144991496991326], 'p_two_sided': 4.5846972848250154e-05, 'clusters': 10}; Kalshi-mid expectation: {'mean': 1.2559074532182501, 'ci95': [0.8532834734663515, 1.6070703302783378], 'p_two_sided': 0.0001535504377355155, 'clusters': 10}.
- expected ticket payout uses Poisson-binomial independence; realized outcomes preserve observed slate dependence.
### hedge_16
- Not estimable: Fewer than 15 eligible 16-leg slates after the one-leg-per-game correlation cap; no ROI inference or compounding estimate reported.
### kalshi_same_pts_tpm_oo_containment
- Not estimable: No full quote-opportunity/RFQ sample keyed to all F3 player-prop pairs; completed real_kalshi_combos records are selected trades, not an unbiased quote panel.
- Architecture-level clustered tests (positive realized return, positive model expectation, and model-minus-mid) are in the metrics JSON with BH/Holm correction; they do not override the failed F1/F2 B1 or F3 mid gates.

## Creative ticket screens

Three tested, walk-forward screens: model edge over real ask+fee; model probability at least 1pp above the relevant real-vig close / Kalshi mid in 35–65c asks; and conservative `p_low` edge excluding hazard-flagged legs. Results by fold are in the metrics JSON. No screen is designated as deployable without dual-baseline significance.

- **F1:** model_edge: n=168, ROI=-0.006655163543306064, dates=101; market_value: n=16071, ROI=-0.0727370826645318, dates=161; conservative_edge: n=95, ROI=-0.00301638288891498, dates=70
- **F2:** model_edge: n=77, ROI=-0.22721248219351164, dates=54; market_value: n=12214, ROI=-0.07032802769716638, dates=159; conservative_edge: n=34, ROI=-0.16420519421026364, dates=25
- **F3:** model_edge: n=5090, ROI=-0.02461377323906783, dates=16; market_value: n=311, ROI=-0.07169546940681926, dates=16; conservative_edge: n=2427, ROI=-0.013513362966924024, dates=16

## Compounding and verdict

A bankroll frontier is intentionally withheld: no architecture passed both required baseline gates, and no market-depth/capacity evidence supports realistic bankroll-tier compounding estimates. Prior published Dabble/Kalshi scenario results are not imported as FBQ-621 evidence.

- EDGE: **False** (no strategy clears positive OOS post-fee ROI with dual-baseline clustered CI and multiplicity correction).
- DEPLOYABLE FIX: **False** (no statistically significant F1/F2/F3 EV/variance improvement demonstrated).
- Maker adverse-selection simulation: not triggered; no maker-priced claim is made.

## Reproduction

Run `python3 research/freebuff_runs/fbq621_dabble_vs_kalshi_combo_ev.py`. All outputs are written inside `research/freebuff_runs/`; `MASTER_FINDINGS.md` is preserved, with this study's five-line verified summary in `fbq621_master_findings_5line.md`.
