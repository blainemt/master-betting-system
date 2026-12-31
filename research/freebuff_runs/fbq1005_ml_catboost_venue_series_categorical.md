# FBQ-1005 — CatBoost ordered-target models of market-series and side effects

**Verdict: NO EDGE.**

**Strongest counterargument first:** Kalshi and de-vigged book midpoints are already well calibrated across submarkets; with only market family, side and coarse price band as categorical inputs and the market logit as baseline, any learned submarket bias should be small and likely erased by exact taker fees, spread and multiple-testing correction. B1_market_close is unavailable in the local panels, so EDGE cannot be fully certified even if every available check passed.

**Confidence:** moderate-high for NO EDGE on the evaluated panels; B1_market_close is unavailable locally, so EDGE could not be certified even if every available check passed.

## Data audit and guardrails

- **Historical real-vig panels** (`fs_parlay_legs.parquet`, real-vig sources only; `translated_main_fair` used=0): rows by sport={'NBA': 147179, 'NCAAB': 68260, 'NFL': 78717, 'NHL': 19826}; filter ask>fair, ask-fair<=0.05; seasons 2023-24..2025-26 (NCAAB 2024-25..2025-26); excludes 2026-11-28/29.
- **F3 Dec-2026 real Kalshi panel** (`research/model_continuous/quote_time_log/log/*.parquet` joined to `research/forward_tracker/results.jsonl`): raw rows=37485, raw dates=20; analysis rows=37437, ET dates=20, tickers=19053, games=700, range 2026-12-03..2026-12-27; sports={'NBA': 20217, 'NCAAB': 13368, 'NHL': 3852, 'NFL': 0}; coverage gate (15+ dates, 23k+ legs)=True; spread max=0.05; ET dates via America/New_York (CoS-064 G2). NFL absent from results.jsonl (no F3 NFL join).
- **Kalshi 2025-26/2026-27 real asks** (`kalshi_legs_85_95.csv.gz`, bid/ask real; spread 0<ask-bid<=0.05): analysis rows=43866; by period|sport={'2025-26|NCAAB': 1709, '2026-27|NBA': 13101, '2026-27|NCAAB': 13197, '2026-27|NCAAF': 8071, '2026-27|NFL': 5637, '2026-27|NHL': 2151}; 2026-27 NCAAF excluded (no historical training panel)=8071.
- **Real selected legs diagnostic** (`real_distinct_legs.parquet`, is_holdout=0 only): holdout rows excluded=663, analysis rows=7082, by sport={'NBA': 5229, 'NCAAB': 461, 'NFL': 185, 'NHL': 1207}; ET dates via America/New_York; no bid/ask spread recorded; selection bias -> diagnostic only, never EDGE-eligible.
- **Odds microstructure feature coverage** (prop_lines feature_mart copy): {'NBA': {'rows': 147179, 'odds_nonnull': 147179}, 'NCAAB': {'rows': 68260, 'odds_nonnull': 0}, 'NFL': {'rows': 78717, 'odds_nonnull': 75023}, 'NHL': {'rows': 19826, 'odds_nonnull': 19522}}.
- **Costs / rules:** real Kalshi asks (F3, kalshi_legs) and real-vig consensus/book asks (historical); exact taker fee `ceil(0.07*p*(1-p)*100 - 1e-12)/100` per contract; no synthetic `translated_main_fair`; no maker ROI claim; no SGP product claim; SQLite writes=0; holdout never touched; no fit on 2026-11-28/29.
- **B1_market_close:** unavailable locally (parent FBQ-977/FBQ-984 audit); Kalshi mid available on F3 and kalshi_legs.

## Preregistered design

- **Primary model:** CatBoost Ordered (ordered-target categorical encoding) with features `mkt_logit`, categorical `market_cat`, `side_cat`, `price_band`; `mkt_logit` also passed as Pool baseline. Hyperparameters: iterations=200, lr=0.06, depth=5, l2=4.0, seed=1005.
- **Comparators:** raw market (`fair` historical / `mid` Kalshi) and plain LightGBM on the same features; price-matched placebo (500 draws within selected price band).
- **Fixed walk-forward:** F1 train 2023-24 -> test 2024-25 (NBA/NFL/NHL; NCAAB unavailable); F2 train prior seasons -> test 2025-26 (all); F2k NCAAB train 2024-25 -> test real-Kalshi 2025-26; F3a train all prior -> test F3 Dec-2026 real Kalshi; F3b train all prior -> test kalshi 2026-27 real asks.
- **H1:** ordered CatBoost vs plain LightGBM vs raw market. **H2:** recency weighting (half-life and linear). **H3:** drop-one category ablations (side, market, price band) and market-logit-only tree.
- **Feature discovery (15 candidates, all logged and included in BH/Holm):** 4 prop_lines odds features (NBA/NFL/NHL F1/F2), 2 quote_time_log volume/OI and model logit gap (within-F3 expanding date folds), 6 NBA PBP prior features (local PBP covers Dec 20-26 only -> Dec 21-23 train -> Dec 25-26 test diagnostic), plus ask*(1-ask) and side_no*mkt_logit (all folds).
- **Multiple testing:** global ledger over every tested cell; primary ROI p = max(date-cluster, game-cluster one-sided bootstrap p); cells with n<50, <15 dates or no bets get p=1; BH and Holm applied across all cells separately for ROI, ΔBrier and Δlog-loss.

## Primary results by sport and fold

| Panel | Fold | Sport | n | n_sel | ET dates | Hit | Mean ask | ROI $/contract | Date 95% CI | Game 95% CI | p | BH q | Holm | Placebo p | Brier model/market | ΔBrier | Logloss model/market | ΔLogloss |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---|---:|---|---:|
| f3 | F3a | NBA | 20217 | 2486 | 19 | 0.8950 | +90.11c | -0.0161 | [-0.0266, -0.0084] | [-0.0285, -0.0046] | 1.000 | 1.000 | 1.000 | 0.437 | 0.1365/0.1363 | 0.0001 | 0.4367/0.4360 | 0.0008 |
| f3 | F3a | NCAAB | 13368 | 118 | 16 | 0.9661 | +96.47c | -0.0086 | [-0.0576, 0.0187] | [-0.0430, 0.0172] | 0.685 | 1.000 | 1.000 | 0.259 | 0.1352/0.1351 | 0.0001 | 0.4302/0.4298 | 0.0004 |
| f3 | F3a | NHL | 3852 | 1003 | 16 | 0.8106 | +81.56c | -0.0197 | [-0.0548, 0.0086] | [-0.0494, 0.0106] | 0.920 | 1.000 | 1.000 | 0.733 | 0.1356/0.1352 | 0.0004 | 0.4346/0.4328 | 0.0018 |
| kalshi_2026_27 | F3b | NBA | 13101 | 9719 | 53 | 0.8911 | +90.77c | -0.0266 | [-0.0381, -0.0159] | [-0.0363, -0.0167] | 1.000 | 1.000 | 1.000 | 0.906 | 0.0991/0.0956 | 0.0035 | 0.3722/0.3387 | 0.0335 |
| kalshi_2026_27 | F3b | NCAAB | 13197 | 0 | 0 | — | — | — | [—, —] | [—, —] | 1.000 | 1.000 | 1.000 | 1.000 | 0.0968/0.0968 | 0.0000 | 0.3411/0.3410 | 0.0001 |
| kalshi_2026_27 | F3b | NFL | 5637 | 3516 | 40 | 0.9221 | +92.74c | -0.0153 | [-0.0269, -0.0027] | [-0.0290, -0.0017] | 0.993 | 1.000 | 1.000 | 0.529 | 0.0990/0.0867 | 0.0122 | 0.4044/0.3138 | 0.0907 |
| kalshi_2026_27 | F3b | NHL | 2151 | 755 | 47 | 0.8808 | +86.82c | 0.0026 | [-0.0293, 0.0340] | [-0.0250, 0.0296] | 0.448 | 1.000 | 1.000 | 0.303 | 0.0957/0.0957 | 0.0001 | 0.3407/0.3401 | 0.0006 |
| hist | F1 | NBA | 50293 | 6 | 6 | 0.0000 | +6.85c | -0.0785 | [-0.0903, -0.0668] | [-0.0916, -0.0668] | 1.000 | 1.000 | 1.000 | 0.575 | 0.2448/0.2450 | -0.0002 | 0.6826/0.6830 | -0.0004 |
| hist | F1 | NFL | 26215 | 0 | 0 | — | — | — | [—, —] | [—, —] | 1.000 | 1.000 | 1.000 | 1.000 | 0.2437/0.2436 | 0.0001 | 0.6801/0.6799 | 0.0002 |
| hist | F1 | NHL | 6057 | 0 | 0 | — | — | — | [—, —] | [—, —] | 1.000 | 1.000 | 1.000 | 1.000 | 0.2444/0.2444 | -0.0000 | 0.6818/0.6818 | -0.0000 |
| hist | F2 | NBA | 47668 | 0 | 0 | — | — | — | [—, —] | [—, —] | 1.000 | 1.000 | 1.000 | 1.000 | 0.2453/0.2456 | -0.0002 | 0.6837/0.6842 | -0.0005 |
| hist | F2 | NCAAB | 33944 | 0 | 0 | — | — | — | [—, —] | [—, —] | 1.000 | 1.000 | 1.000 | 1.000 | 0.2267/0.2267 | -0.0000 | 0.6394/0.6396 | -0.0001 |
| hist | F2 | NFL | 29029 | 6 | 6 | 0.3333 | +47.64c | -0.1631 | [-0.4780, 0.1166] | [-0.4889, 0.1396] | 1.000 | 1.000 | 1.000 | 0.750 | 0.2479/0.2479 | 0.0000 | 0.6889/0.6888 | 0.0000 |
| hist | F2 | NHL | 6182 | 43 | 36 | 0.4419 | +38.43c | 0.0375 | [-0.1128, 0.1883] | [-0.1211, 0.1901] | 1.000 | 1.000 | 1.000 | 0.036 | 0.2401/0.2410 | -0.0010 | 0.6729/0.6749 | -0.0020 |
| kalshi_pre | F2k | NCAAB | 1709 | 126 | 66 | 0.9524 | +95.00c | -0.0076 | [-0.0552, 0.0312] | [-0.0502, 0.0259] | 0.635 | 1.000 | 1.000 | 0.709 | 0.0915/0.0915 | -0.0000 | 0.3231/0.3233 | -0.0002 |

ROI is mean net dollars per $1-payout contract after exact taker fee; negative = loss. ΔBrier/ΔLogloss = model minus market (negative is better).

## H1: ordered CatBoost vs plain LightGBM vs raw market

| Panel | Fold | Sport | CatBoost ROI | LightGBM ROI | Δ ROI (CB-LGBM) | CatBoost ΔBrier | LightGBM ΔBrier |
|---|---|---|---:|---:|---:|---:|---:|
| f3 | F3a | NBA | -0.0161 | -0.0235 | 0.0074 | 0.0001 | 0.0142 |
| f3 | F3a | NCAAB | -0.0086 | -0.0241 | 0.0155 | 0.0001 | 0.0017 |
| f3 | F3a | NHL | -0.0197 | -0.0339 | 0.0143 | 0.0004 | 0.0041 |
| kalshi_2026_27 | F3b | NBA | -0.0266 | — | — | 0.0035 | 0.0255 |
| kalshi_2026_27 | F3b | NCAAB | — | -0.0258 | — | 0.0000 | 0.0015 |
| kalshi_2026_27 | F3b | NFL | -0.0153 | — | — | 0.0122 | 0.0204 |
| kalshi_2026_27 | F3b | NHL | 0.0026 | — | — | 0.0001 | 0.0083 |
| hist | F1 | NBA | -0.0785 | -0.0522 | -0.0263 | -0.0002 | 0.0011 |
| hist | F1 | NFL | — | -0.0471 | — | 0.0001 | 0.0024 |
| hist | F1 | NHL | — | -0.0411 | — | -0.0000 | 0.0056 |
| hist | F2 | NBA | — | -0.0373 | — | -0.0002 | 0.0001 |
| hist | F2 | NCAAB | — | -0.0440 | — | -0.0000 | 0.0009 |
| hist | F2 | NFL | -0.1631 | -0.0380 | -0.1250 | 0.0000 | 0.0010 |
| hist | F2 | NHL | 0.0375 | -0.0390 | 0.0765 | -0.0010 | 0.0025 |
| kalshi_pre | F2k | NCAAB | -0.0076 | 0.0094 | -0.0170 | -0.0000 | -0.0003 |

## H2 recency weighting and H3 category ablations

| Panel | Fold | Sport | Variant | n_sel | ROI $/contract | Date 95% CI | BH q | ΔBrier | ΔLogloss |
|---|---|---|---|---:|---:|---|---:|---:|---:|
| hist | F1 | NBA | H2_recency_half | 6 | -0.0785 | [-0.0903, -0.0668] | 1.000 | -0.0002 | -0.0004 |
| hist | F1 | NBA | H2_recency_linear | 6 | -0.0785 | [-0.0903, -0.0668] | 1.000 | -0.0002 | -0.0004 |
| hist | F1 | NBA | H3_abl_no_side | 7 | -0.0595 | [-0.0873, -0.0163] | 1.000 | 0.0000 | 0.0000 |
| hist | F1 | NBA | H3_abl_no_market | 7 | -0.0595 | [-0.0873, -0.0163] | 1.000 | -0.0002 | -0.0004 |
| hist | F1 | NBA | H3_abl_no_band | 0 | — | [—, —] | 1.000 | -0.0002 | -0.0005 |
| hist | F1 | NBA | H3_abl_market_only | 0 | — | [—, —] | 1.000 | 0.0000 | -0.0000 |
| hist | F2 | NBA | H2_recency_half | 0 | — | [—, —] | 1.000 | -0.0003 | -0.0005 |
| hist | F2 | NBA | H2_recency_linear | 0 | — | [—, —] | 1.000 | -0.0003 | -0.0005 |
| hist | F2 | NBA | H3_abl_no_side | 0 | — | [—, —] | 1.000 | -0.0000 | -0.0000 |
| hist | F2 | NBA | H3_abl_no_market | 0 | — | [—, —] | 1.000 | -0.0002 | -0.0004 |
| hist | F2 | NBA | H3_abl_no_band | 0 | — | [—, —] | 1.000 | -0.0002 | -0.0005 |
| hist | F2 | NBA | H3_abl_market_only | 0 | — | [—, —] | 1.000 | -0.0000 | -0.0001 |
| f3 | F3a | NBA | H2_recency_half | 526 | -0.0131 | [-0.0391, 0.0116] | 1.000 | 0.0001 | 0.0007 |
| f3 | F3a | NBA | H2_recency_linear | 2867 | -0.0199 | [-0.0337, -0.0086] | 1.000 | 0.0002 | 0.0011 |
| f3 | F3a | NBA | H3_abl_no_side | 884 | -0.0083 | [-0.0294, 0.0096] | 1.000 | 0.0001 | 0.0005 |
| f3 | F3a | NBA | H3_abl_no_market | 3113 | -0.0124 | [-0.0175, -0.0066] | 1.000 | 0.0003 | 0.0016 |
| f3 | F3a | NBA | H3_abl_no_band | 0 | — | [—, —] | 1.000 | 0.0000 | 0.0001 |
| f3 | F3a | NBA | H3_abl_market_only | 5900 | -0.0190 | [-0.0289, -0.0115] | 1.000 | 0.0004 | 0.0015 |
| kalshi_2026_27 | F3b | NBA | H2_recency_half | 7676 | -0.0261 | [-0.0403, -0.0127] | 1.000 | 0.0042 | 0.0482 |
| kalshi_2026_27 | F3b | NBA | H2_recency_linear | 9384 | -0.0249 | [-0.0377, -0.0133] | 1.000 | 0.0046 | 0.0547 |
| kalshi_2026_27 | F3b | NBA | H3_abl_no_side | 8099 | -0.0259 | [-0.0399, -0.0127] | 1.000 | 0.0039 | 0.0422 |
| kalshi_2026_27 | F3b | NBA | H3_abl_no_market | 7269 | -0.0243 | [-0.0350, -0.0150] | 1.000 | 0.0009 | 0.0069 |
| kalshi_2026_27 | F3b | NBA | H3_abl_no_band | 7229 | -0.0270 | [-0.0412, -0.0131] | 1.000 | 0.0054 | 0.0795 |
| kalshi_2026_27 | F3b | NBA | H3_abl_market_only | 3867 | -0.0149 | [-0.0281, -0.0033] | 1.000 | 0.0003 | 0.0019 |
| hist | F1 | NFL | H2_recency_half | 0 | — | [—, —] | 1.000 | 0.0001 | 0.0002 |
| hist | F1 | NFL | H2_recency_linear | 0 | — | [—, —] | 1.000 | 0.0001 | 0.0002 |
| hist | F1 | NFL | H3_abl_no_side | 261 | 0.0317 | [-0.0235, 0.0946] | 1.000 | -0.0000 | -0.0001 |
| hist | F1 | NFL | H3_abl_no_market | 23 | -0.1323 | [-0.1862, 0.0188] | 1.000 | 0.0000 | 0.0001 |
| hist | F1 | NFL | H3_abl_no_band | 574 | 0.0136 | [-0.0290, 0.0577] | 1.000 | 0.0003 | 0.0006 |
| hist | F1 | NFL | H3_abl_market_only | 153 | -0.0134 | [-0.0832, 0.0594] | 1.000 | -0.0002 | -0.0003 |
| hist | F2 | NFL | H2_recency_half | 4 | -0.2411 | [-0.2743, -0.2105] | 1.000 | -0.0001 | -0.0001 |
| hist | F2 | NFL | H2_recency_linear | 4 | -0.2411 | [-0.2743, -0.2105] | 1.000 | -0.0001 | -0.0002 |
| hist | F2 | NFL | H3_abl_no_side | 5 | -0.1525 | [-0.5203, 0.2444] | 1.000 | 0.0000 | 0.0000 |
| hist | F2 | NFL | H3_abl_no_market | 6 | -0.0254 | [-0.2566, 0.4481] | 1.000 | -0.0001 | -0.0002 |
| hist | F2 | NFL | H3_abl_no_band | 32 | -0.2198 | [-0.3767, -0.0297] | 1.000 | 0.0002 | 0.0004 |
| hist | F2 | NFL | H3_abl_market_only | 2 | -0.2451 | [-0.2797, -0.2105] | 1.000 | -0.0000 | -0.0000 |
| kalshi_2026_27 | F3b | NFL | H2_recency_half | 3516 | -0.0153 | [-0.0267, -0.0025] | 1.000 | 0.0141 | 0.0565 |
| kalshi_2026_27 | F3b | NFL | H2_recency_linear | 3516 | -0.0153 | [-0.0267, -0.0025] | 1.000 | 0.0250 | 0.0854 |
| kalshi_2026_27 | F3b | NFL | H3_abl_no_side | 3516 | -0.0153 | [-0.0267, -0.0025] | 1.000 | 0.0039 | 0.0612 |
| kalshi_2026_27 | F3b | NFL | H3_abl_no_market | 3516 | -0.0153 | [-0.0267, -0.0025] | 1.000 | 0.0213 | 0.0908 |
| kalshi_2026_27 | F3b | NFL | H3_abl_no_band | 1054 | -0.0030 | [-0.0236, 0.0166] | 1.000 | 0.0006 | 0.0045 |
| kalshi_2026_27 | F3b | NFL | H3_abl_market_only | 0 | — | [—, —] | 1.000 | -0.0000 | -0.0001 |
| hist | F2 | NCAAB | H2_recency_half | 0 | — | [—, —] | 1.000 | -0.0000 | -0.0001 |
| hist | F2 | NCAAB | H2_recency_linear | 0 | — | [—, —] | 1.000 | -0.0000 | -0.0001 |
| hist | F2 | NCAAB | H3_abl_no_side | 0 | — | [—, —] | 1.000 | -0.0000 | -0.0001 |
| hist | F2 | NCAAB | H3_abl_no_market | 0 | — | [—, —] | 1.000 | -0.0000 | -0.0002 |
| hist | F2 | NCAAB | H3_abl_no_band | 0 | — | [—, —] | 1.000 | -0.0000 | -0.0002 |
| hist | F2 | NCAAB | H3_abl_market_only | 110 | -0.0041 | [-0.0424, 0.0305] | 1.000 | -0.0000 | -0.0000 |
| kalshi_pre | F2k | NCAAB | H2_recency_half | 126 | -0.0076 | [-0.0540, 0.0312] | 1.000 | -0.0000 | -0.0002 |
| kalshi_pre | F2k | NCAAB | H2_recency_linear | 126 | -0.0076 | [-0.0540, 0.0312] | 1.000 | -0.0000 | -0.0002 |
| kalshi_pre | F2k | NCAAB | H3_abl_no_side | 257 | 0.0062 | [-0.0253, 0.0328] | 1.000 | -0.0001 | -0.0005 |
| kalshi_pre | F2k | NCAAB | H3_abl_no_market | 257 | 0.0062 | [-0.0253, 0.0328] | 1.000 | -0.0001 | -0.0007 |
| kalshi_pre | F2k | NCAAB | H3_abl_no_band | 257 | 0.0062 | [-0.0253, 0.0328] | 1.000 | -0.0001 | -0.0007 |
| kalshi_pre | F2k | NCAAB | H3_abl_market_only | 1660 | -0.0154 | [-0.0388, 0.0063] | 1.000 | 0.0006 | 0.0046 |
| f3 | F3a | NCAAB | H2_recency_half | 218 | -0.0093 | [-0.0332, 0.0069] | 1.000 | 0.0000 | 0.0008 |
| f3 | F3a | NCAAB | H2_recency_linear | 118 | -0.0086 | [-0.0549, 0.0184] | 1.000 | 0.0001 | 0.0007 |
| f3 | F3a | NCAAB | H3_abl_no_side | 316 | -0.0192 | [-0.0525, -0.0006] | 1.000 | 0.0001 | 0.0009 |
| f3 | F3a | NCAAB | H3_abl_no_market | 316 | -0.0192 | [-0.0525, -0.0006] | 1.000 | 0.0001 | 0.0016 |
| f3 | F3a | NCAAB | H3_abl_no_band | 316 | -0.0192 | [-0.0525, -0.0006] | 1.000 | 0.0001 | 0.0017 |
| f3 | F3a | NCAAB | H3_abl_market_only | 1309 | -0.0211 | [-0.0373, -0.0072] | 1.000 | 0.0004 | 0.0060 |
| kalshi_2026_27 | F3b | NCAAB | H2_recency_half | 0 | — | [—, —] | 1.000 | 0.0000 | 0.0000 |
| kalshi_2026_27 | F3b | NCAAB | H2_recency_linear | 0 | — | [—, —] | 1.000 | 0.0000 | 0.0002 |
| kalshi_2026_27 | F3b | NCAAB | H3_abl_no_side | 0 | — | [—, —] | 1.000 | 0.0000 | 0.0000 |
| kalshi_2026_27 | F3b | NCAAB | H3_abl_no_market | 0 | — | [—, —] | 1.000 | 0.0000 | 0.0001 |
| kalshi_2026_27 | F3b | NCAAB | H3_abl_no_band | 0 | — | [—, —] | 1.000 | 0.0000 | 0.0001 |
| kalshi_2026_27 | F3b | NCAAB | H3_abl_market_only | 3390 | -0.0185 | [-0.0307, -0.0068] | 1.000 | 0.0004 | 0.0029 |
| hist | F1 | NHL | H2_recency_half | 0 | — | [—, —] | 1.000 | -0.0000 | -0.0000 |
| hist | F1 | NHL | H2_recency_linear | 0 | — | [—, —] | 1.000 | -0.0000 | -0.0000 |
| hist | F1 | NHL | H3_abl_no_side | 7 | -0.2824 | [-0.7044, 0.2767] | 1.000 | 0.0002 | 0.0005 |
| hist | F1 | NHL | H3_abl_no_market | 114 | -0.0019 | [-0.0993, 0.0921] | 1.000 | -0.0002 | -0.0004 |
| hist | F1 | NHL | H3_abl_no_band | 30 | -0.0714 | [-0.2388, 0.0945] | 1.000 | 0.0002 | 0.0004 |
| hist | F1 | NHL | H3_abl_market_only | 16 | 0.0621 | [-0.1879, 0.2465] | 1.000 | 0.0002 | 0.0003 |
| hist | F2 | NHL | H2_recency_half | 1 | -0.2374 | [-0.2374, -0.2374] | 1.000 | -0.0010 | -0.0021 |
| hist | F2 | NHL | H2_recency_linear | 1 | -0.2374 | [-0.2374, -0.2374] | 1.000 | -0.0009 | -0.0020 |
| hist | F2 | NHL | H3_abl_no_side | 1 | -0.2374 | [-0.2374, -0.2374] | 1.000 | -0.0000 | -0.0001 |
| hist | F2 | NHL | H3_abl_no_market | 62 | 0.0382 | [-0.0830, 0.1371] | 1.000 | -0.0012 | -0.0024 |
| hist | F2 | NHL | H3_abl_no_band | 6 | 0.1361 | [-0.1957, 0.3082] | 1.000 | -0.0009 | -0.0020 |
| hist | F2 | NHL | H3_abl_market_only | 0 | — | [—, —] | 1.000 | -0.0001 | -0.0002 |
| f3 | F3a | NHL | H2_recency_half | 1136 | -0.0253 | [-0.0594, -0.0003] | 1.000 | 0.0014 | 0.0048 |
| f3 | F3a | NHL | H2_recency_linear | 977 | -0.0240 | [-0.0604, 0.0050] | 1.000 | 0.0011 | 0.0038 |
| f3 | F3a | NHL | H3_abl_no_side | 943 | -0.0118 | [-0.0406, 0.0135] | 1.000 | 0.0002 | 0.0009 |
| f3 | F3a | NHL | H3_abl_no_market | 1113 | -0.0146 | [-0.0466, 0.0085] | 1.000 | 0.0008 | 0.0027 |
| f3 | F3a | NHL | H3_abl_no_band | 360 | -0.0533 | [-0.0881, -0.0251] | 1.000 | 0.0005 | 0.0016 |
| f3 | F3a | NHL | H3_abl_market_only | 112 | -0.0673 | [-0.1488, 0.0027] | 1.000 | 0.0002 | 0.0011 |
| kalshi_2026_27 | F3b | NHL | H2_recency_half | 721 | 0.0015 | [-0.0299, 0.0325] | 1.000 | 0.0011 | 0.0046 |
| kalshi_2026_27 | F3b | NHL | H2_recency_linear | 662 | 0.0055 | [-0.0260, 0.0362] | 1.000 | 0.0011 | 0.0042 |
| kalshi_2026_27 | F3b | NHL | H3_abl_no_side | 1024 | -0.0039 | [-0.0282, 0.0191] | 1.000 | 0.0001 | 0.0008 |
| kalshi_2026_27 | F3b | NHL | H3_abl_no_market | 937 | 0.0025 | [-0.0274, 0.0297] | 1.000 | 0.0003 | 0.0018 |
| kalshi_2026_27 | F3b | NHL | H3_abl_no_band | 129 | 0.0082 | [-0.0691, 0.0753] | 1.000 | 0.0004 | 0.0020 |
| kalshi_2026_27 | F3b | NHL | H3_abl_market_only | 0 | — | [—, —] | 1.000 | -0.0000 | -0.0001 |

## Autonomous feature-discovery candidates (all in global BH/Holm ledger)

| Candidate | Sport | Panel | Fold | Status | n_test | n_sel | ROI $/contract | ΔBrier vs market | p_primary_roi | BH q | Holm |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| log_oi | NBA | f3 | F3in_1 | ok | 6821 | 1275 | -0.0150 | 0.0014 | 1.000 | 1.000 | 1.000 |
| log_oi | NBA | f3 | F3in_2 | ok | 9962 | 290 | 0.0125 | -0.0000 | 1.000 | 1.000 | 1.000 |
| log_oi | NCAAB | f3 | F3in_1 | ok | 5316 | 624 | 0.0094 | 0.0005 | 1.000 | 1.000 | 1.000 |
| log_oi | NCAAB | f3 | F3in_2 | ok | 4207 | 166 | -0.0852 | 0.0004 | 1.000 | 1.000 | 1.000 |
| log_oi | NHL | f3 | F3in_1 | ok | 1316 | 645 | -0.0191 | 0.0041 | 1.000 | 1.000 | 1.000 |
| log_oi | NHL | f3 | F3in_2 | ok | 1430 | 393 | -0.0419 | 0.0033 | 1.000 | 1.000 | 1.000 |
| log_volume | NBA | f3 | F3in_1 | ok | 6821 | 1449 | -0.0154 | 0.0019 | 1.000 | 1.000 | 1.000 |
| log_volume | NBA | f3 | F3in_2 | ok | 9962 | 187 | -0.0239 | 0.0000 | 1.000 | 1.000 | 1.000 |
| log_volume | NCAAB | f3 | F3in_1 | ok | 5316 | 673 | -0.0125 | 0.0005 | 1.000 | 1.000 | 1.000 |
| log_volume | NCAAB | f3 | F3in_2 | ok | 4207 | 93 | -0.0597 | 0.0001 | 1.000 | 1.000 | 1.000 |
| log_volume | NHL | f3 | F3in_1 | ok | 1316 | 649 | -0.0280 | 0.0043 | 1.000 | 1.000 | 1.000 |
| log_volume | NHL | f3 | F3in_2 | ok | 1430 | 334 | -0.0527 | 0.0040 | 1.000 | 1.000 | 1.000 |
| model_logit_gap | NBA | f3 | F3in_1 | ok | 6821 | 1813 | -0.0179 | 0.0015 | 1.000 | 1.000 | 1.000 |
| model_logit_gap | NBA | f3 | F3in_2 | ok | 9962 | 382 | -0.0320 | 0.0001 | 1.000 | 1.000 | 1.000 |
| model_logit_gap | NCAAB | f3 | F3in_1 | ok | 5316 | 1202 | -0.0145 | 0.0023 | 1.000 | 1.000 | 1.000 |
| model_logit_gap | NCAAB | f3 | F3in_2 | ok | 4207 | 824 | -0.0026 | 0.0019 | 1.000 | 1.000 | 1.000 |
| model_logit_gap | NHL | f3 | F3in_1 | ok | 1316 | 487 | -0.0357 | 0.0062 | 1.000 | 1.000 | 1.000 |
| model_logit_gap | NHL | f3 | F3in_2 | ok | 1430 | 220 | -0.0406 | 0.0047 | 1.000 | 1.000 | 1.000 |
| odds_line_sd | NBA | hist | F1 | ok | 50293 | 6 | -0.0785 | -0.0002 | 1.000 | 1.000 | 1.000 |
| odds_line_sd | NBA | hist | F2 | ok | 47668 | 0 | — | -0.0002 | 1.000 | 1.000 | 1.000 |
| odds_line_sd | NFL | hist | F1 | ok | 26215 | 430 | 0.0153 | 0.0003 | 0.341 | 1.000 | 1.000 |
| odds_line_sd | NFL | hist | F2 | ok | 29029 | 2 | -0.2479 | 0.0000 | 1.000 | 1.000 | 1.000 |
| odds_line_sd | NHL | hist | F1 | ok | 6057 | 7 | -0.1438 | 0.0000 | 1.000 | 1.000 | 1.000 |
| odds_line_sd | NHL | hist | F2 | ok | 6182 | 3 | 0.3153 | -0.0011 | 1.000 | 1.000 | 1.000 |
| odds_n_books | NBA | hist | F1 | ok | 50293 | 0 | — | -0.0002 | 1.000 | 1.000 | 1.000 |
| odds_n_books | NBA | hist | F2 | ok | 47668 | 0 | — | -0.0002 | 1.000 | 1.000 | 1.000 |
| odds_n_books | NFL | hist | F1 | ok | 26215 | 474 | 0.0285 | 0.0001 | 0.152 | 1.000 | 1.000 |
| odds_n_books | NFL | hist | F2 | ok | 29029 | 6 | -0.2472 | 0.0001 | 1.000 | 1.000 | 1.000 |
| odds_n_books | NHL | hist | F1 | ok | 6057 | 31 | -0.1403 | -0.0001 | 1.000 | 1.000 | 1.000 |
| odds_n_books | NHL | hist | F2 | ok | 6182 | 7 | 0.1837 | -0.0009 | 1.000 | 1.000 | 1.000 |
| odds_snapshot_hrs | NBA | hist | F1 | ok | 50293 | 6 | -0.0785 | -0.0002 | 1.000 | 1.000 | 1.000 |
| odds_snapshot_hrs | NBA | hist | F2 | ok | 47668 | 23 | 0.0701 | -0.0002 | 1.000 | 1.000 | 1.000 |
| odds_snapshot_hrs | NFL | hist | F1 | ok | 26215 | 199 | 0.0640 | 0.0002 | 0.030 | 1.000 | 1.000 |
| odds_snapshot_hrs | NFL | hist | F2 | ok | 29029 | 293 | -0.0581 | 0.0000 | 0.978 | 1.000 | 1.000 |
| odds_snapshot_hrs | NHL | hist | F1 | ok | 6057 | 12 | -0.1437 | -0.0000 | 1.000 | 1.000 | 1.000 |
| odds_snapshot_hrs | NHL | hist | F2 | ok | 6182 | 22 | -0.0680 | -0.0011 | 1.000 | 1.000 | 1.000 |
| odds_vig_mean | NBA | hist | F1 | ok | 50293 | 0 | — | -0.0002 | 1.000 | 1.000 | 1.000 |
| odds_vig_mean | NBA | hist | F2 | ok | 47668 | 0 | — | -0.0002 | 1.000 | 1.000 | 1.000 |
| odds_vig_mean | NFL | hist | F1 | ok | 26215 | 160 | 0.0342 | 0.0000 | 0.222 | 1.000 | 1.000 |
| odds_vig_mean | NFL | hist | F2 | ok | 29029 | 5 | -0.1172 | 0.0000 | 1.000 | 1.000 | 1.000 |
| odds_vig_mean | NHL | hist | F1 | ok | 6057 | 92 | -0.0524 | 0.0002 | 0.835 | 1.000 | 1.000 |
| odds_vig_mean | NHL | hist | F2 | ok | 6182 | 16 | -0.0098 | -0.0010 | 1.000 | 1.000 | 1.000 |
| pbp_ast_per_fgm | NBA | f3 | F3pbp | ok | 1643 | 293 | -0.0658 | 0.0036 | 1.000 | 1.000 | 1.000 |
| pbp_fg_pct | NBA | f3 | F3pbp | ok | 1643 | 111 | -0.0634 | 0.0010 | 1.000 | 1.000 | 1.000 |
| pbp_games_last7 | NBA | f3 | F3pbp | ok | 1643 | 131 | -0.0150 | 0.0009 | 1.000 | 1.000 | 1.000 |
| pbp_q4_starter_share | NBA | f3 | F3pbp | ok | 1643 | 181 | -0.0457 | 0.0013 | 1.000 | 1.000 | 1.000 |
| pbp_three_rate | NBA | f3 | F3pbp | ok | 1643 | 377 | -0.0173 | 0.0015 | 1.000 | 1.000 | 1.000 |
| pbp_turnover_rate | NBA | f3 | F3pbp | ok | 1643 | 229 | -0.0344 | 0.0010 | 1.000 | 1.000 | 1.000 |
| price_variance | NBA | hist | F1 | ok | 50293 | 0 | — | -0.0002 | 1.000 | 1.000 | 1.000 |
| price_variance | NBA | hist | F2 | ok | 47668 | 0 | — | -0.0002 | 1.000 | 1.000 | 1.000 |
| price_variance | NBA | f3 | F3a | ok | 20217 | 5045 | -0.0180 | 0.0002 | 1.000 | 1.000 | 1.000 |
| price_variance | NBA | kalshi_2026_27 | F3b | ok | 13101 | 11474 | -0.0224 | 0.0037 | 1.000 | 1.000 | 1.000 |
| price_variance | NFL | hist | F1 | ok | 26215 | 59 | 0.0376 | 0.0001 | 0.303 | 1.000 | 1.000 |
| price_variance | NFL | hist | F2 | ok | 29029 | 4 | -0.2411 | -0.0000 | 1.000 | 1.000 | 1.000 |
| price_variance | NFL | kalshi_2026_27 | F3b | ok | 5637 | 3516 | -0.0153 | 0.0106 | 0.991 | 1.000 | 1.000 |
| price_variance | NCAAB | hist | F2 | ok | 33944 | 0 | — | 0.0000 | 1.000 | 1.000 | 1.000 |
| price_variance | NCAAB | kalshi_pre | F2k | ok | 1709 | 126 | -0.0076 | 0.0000 | 0.632 | 1.000 | 1.000 |
| price_variance | NCAAB | f3 | F3a | ok | 13368 | 14 | 0.0257 | 0.0001 | 1.000 | 1.000 | 1.000 |
| price_variance | NCAAB | kalshi_2026_27 | F3b | ok | 13197 | 0 | — | 0.0001 | 1.000 | 1.000 | 1.000 |
| price_variance | NHL | hist | F1 | ok | 6057 | 36 | -0.0143 | 0.0000 | 1.000 | 1.000 | 1.000 |
| price_variance | NHL | hist | F2 | ok | 6182 | 77 | -0.0960 | -0.0009 | 0.935 | 1.000 | 1.000 |
| price_variance | NHL | f3 | F3a | ok | 3852 | 715 | -0.0213 | 0.0004 | 0.874 | 1.000 | 1.000 |
| price_variance | NHL | kalshi_2026_27 | F3b | ok | 2151 | 428 | 0.0087 | 0.0002 | 0.334 | 1.000 | 1.000 |
| side_x_logit | NBA | hist | F1 | ok | 50293 | 6 | -0.0785 | -0.0002 | 1.000 | 1.000 | 1.000 |
| side_x_logit | NBA | hist | F2 | ok | 47668 | 0 | — | -0.0002 | 1.000 | 1.000 | 1.000 |
| side_x_logit | NBA | f3 | F3a | ok | 20217 | 2531 | -0.0240 | 0.0009 | 1.000 | 1.000 | 1.000 |
| side_x_logit | NBA | kalshi_2026_27 | F3b | ok | 13101 | 8131 | -0.0263 | 0.0037 | 1.000 | 1.000 | 1.000 |
| side_x_logit | NFL | hist | F1 | ok | 26215 | 488 | 0.0094 | 0.0002 | 0.329 | 1.000 | 1.000 |
| side_x_logit | NFL | hist | F2 | ok | 29029 | 6 | -0.2472 | 0.0000 | 1.000 | 1.000 | 1.000 |
| side_x_logit | NFL | kalshi_2026_27 | F3b | ok | 5637 | 3516 | -0.0153 | 0.0135 | 0.991 | 1.000 | 1.000 |
| side_x_logit | NCAAB | hist | F2 | ok | 33944 | 0 | — | 0.0000 | 1.000 | 1.000 | 1.000 |
| side_x_logit | NCAAB | kalshi_pre | F2k | ok | 1709 | 0 | — | 0.0005 | 1.000 | 1.000 | 1.000 |
| side_x_logit | NCAAB | f3 | F3a | ok | 13368 | 39 | 0.0256 | 0.0001 | 1.000 | 1.000 | 1.000 |
| side_x_logit | NCAAB | kalshi_2026_27 | F3b | ok | 13197 | 0 | — | 0.0001 | 1.000 | 1.000 | 1.000 |
| side_x_logit | NHL | hist | F1 | ok | 6057 | 76 | 0.0614 | -0.0002 | 0.166 | 1.000 | 1.000 |
| side_x_logit | NHL | hist | F2 | ok | 6182 | 84 | 0.0530 | -0.0012 | 0.166 | 1.000 | 1.000 |
| side_x_logit | NHL | f3 | F3a | ok | 3852 | 1120 | -0.0215 | 0.0011 | 0.942 | 1.000 | 1.000 |
| side_x_logit | NHL | kalshi_2026_27 | F3b | ok | 2151 | 758 | 0.0030 | 0.0005 | 0.421 | 1.000 | 1.000 |

## Real selected-legs diagnostic (non-holdout; not EDGE eligible)

| Sport | n | n_sel | ET dates | ROI $/contract | Date 95% CI | Brier model/ask-proxy |
|---|---:|---:|---:|---:|---|---|
| NBA | 5229 | 3323 | 35 | -0.0131 | [-0.0261, 0.0004] | 0.1086/0.1066 |
| NFL | 185 | 102 | 4 | 0.0048 | [-0.0544, 0.0309] | 0.0967/0.0872 |
| NCAAB | 461 | 3 | 2 | 0.0267 | [0.0200, 0.0300] | 0.1440/0.1446 |
| NHL | 1207 | 588 | 22 | -0.0319 | [-0.0742, 0.0005] | 0.1254/0.1236 |

These rows are selected real tickets with no recorded bid/ask spread and strong selection bias; they are reported for diagnosis only and are excluded from every EDGE test.

## Gate status on primary cells

| Panel | Fold | Sport | n_sel | ET dates | ROI | Date CI lo | Game CI lo | BH q | Holm | Placebo p | Failed checks |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| f3 | F3a | NBA | 2486 | 19 | -0.0161 | -0.0266 | -0.0285 | 1.000 | 1.000 | 0.437 | roi_positive, date_ci_lo_gt_0, game_ci_lo_gt_0, bh_q_le_0.05, holm_le_0.05, placebo_le_0.05, fold_consistency_positive, beats_kalshi_mid_brier, beats_kalshi_mid_logloss, beats_B1_market_close_brier, beats_B1_market_close_logloss, beats_market_brier, beats_market_logloss |
| f3 | F3a | NCAAB | 118 | 16 | -0.0086 | -0.0576 | -0.0430 | 1.000 | 1.000 | 0.259 | roi_positive, date_ci_lo_gt_0, game_ci_lo_gt_0, bh_q_le_0.05, holm_le_0.05, placebo_le_0.05, fold_consistency_positive, beats_kalshi_mid_brier, beats_kalshi_mid_logloss, beats_B1_market_close_brier, beats_B1_market_close_logloss, beats_market_brier, beats_market_logloss |
| f3 | F3a | NHL | 1003 | 16 | -0.0197 | -0.0548 | -0.0494 | 1.000 | 1.000 | 0.733 | roi_positive, date_ci_lo_gt_0, game_ci_lo_gt_0, bh_q_le_0.05, holm_le_0.05, placebo_le_0.05, fold_consistency_positive, beats_kalshi_mid_brier, beats_kalshi_mid_logloss, beats_B1_market_close_brier, beats_B1_market_close_logloss, beats_market_brier, beats_market_logloss |
| kalshi_2026_27 | F3b | NBA | 9719 | 53 | -0.0266 | -0.0381 | -0.0363 | 1.000 | 1.000 | 0.906 | roi_positive, date_ci_lo_gt_0, game_ci_lo_gt_0, bh_q_le_0.05, holm_le_0.05, placebo_le_0.05, fold_consistency_positive, beats_kalshi_mid_brier, beats_kalshi_mid_logloss, beats_B1_market_close_brier, beats_B1_market_close_logloss, beats_market_brier, beats_market_logloss |
| kalshi_2026_27 | F3b | NCAAB | 0 | 0 | — | — | — | 1.000 | 1.000 | 1.000 | roi_positive, n_sel_ge_50, n_dates_ge_15, date_ci_lo_gt_0, game_ci_lo_gt_0, bh_q_le_0.05, holm_le_0.05, placebo_le_0.05, fold_consistency_positive, beats_kalshi_mid_brier, beats_kalshi_mid_logloss, beats_B1_market_close_brier, beats_B1_market_close_logloss, beats_market_brier, beats_market_logloss |
| kalshi_2026_27 | F3b | NFL | 3516 | 40 | -0.0153 | -0.0269 | -0.0290 | 1.000 | 1.000 | 0.529 | roi_positive, date_ci_lo_gt_0, game_ci_lo_gt_0, bh_q_le_0.05, holm_le_0.05, placebo_le_0.05, fold_consistency_positive, beats_kalshi_mid_brier, beats_kalshi_mid_logloss, beats_B1_market_close_brier, beats_B1_market_close_logloss, beats_market_brier, beats_market_logloss |
| kalshi_2026_27 | F3b | NHL | 755 | 47 | 0.0026 | -0.0293 | -0.0250 | 1.000 | 1.000 | 0.303 | date_ci_lo_gt_0, game_ci_lo_gt_0, bh_q_le_0.05, holm_le_0.05, placebo_le_0.05, fold_consistency_positive, beats_kalshi_mid_brier, beats_kalshi_mid_logloss, beats_B1_market_close_brier, beats_B1_market_close_logloss, beats_market_brier, beats_market_logloss |
| hist | F1 | NBA | 6 | 6 | -0.0785 | -0.0903 | -0.0916 | 1.000 | 1.000 | 0.575 | roi_positive, n_sel_ge_50, n_dates_ge_15, date_ci_lo_gt_0, game_ci_lo_gt_0, bh_q_le_0.05, holm_le_0.05, placebo_le_0.05, fold_consistency_positive, beats_kalshi_mid_brier, beats_kalshi_mid_logloss, beats_B1_market_close_brier, beats_B1_market_close_logloss |
| hist | F1 | NFL | 0 | 0 | — | — | — | 1.000 | 1.000 | 1.000 | roi_positive, n_sel_ge_50, n_dates_ge_15, date_ci_lo_gt_0, game_ci_lo_gt_0, bh_q_le_0.05, holm_le_0.05, placebo_le_0.05, fold_consistency_positive, beats_market_brier, beats_market_logloss, beats_kalshi_mid_brier, beats_kalshi_mid_logloss, beats_B1_market_close_brier, beats_B1_market_close_logloss |
| hist | F1 | NHL | 0 | 0 | — | — | — | 1.000 | 1.000 | 1.000 | roi_positive, n_sel_ge_50, n_dates_ge_15, date_ci_lo_gt_0, game_ci_lo_gt_0, bh_q_le_0.05, holm_le_0.05, placebo_le_0.05, fold_consistency_positive, beats_market_brier, beats_market_logloss, beats_kalshi_mid_brier, beats_kalshi_mid_logloss, beats_B1_market_close_brier, beats_B1_market_close_logloss |
| hist | F2 | NBA | 0 | 0 | — | — | — | 1.000 | 1.000 | 1.000 | roi_positive, n_sel_ge_50, n_dates_ge_15, date_ci_lo_gt_0, game_ci_lo_gt_0, bh_q_le_0.05, holm_le_0.05, placebo_le_0.05, fold_consistency_positive, beats_kalshi_mid_brier, beats_kalshi_mid_logloss, beats_B1_market_close_brier, beats_B1_market_close_logloss |
| hist | F2 | NCAAB | 0 | 0 | — | — | — | 1.000 | 1.000 | 1.000 | roi_positive, n_sel_ge_50, n_dates_ge_15, date_ci_lo_gt_0, game_ci_lo_gt_0, bh_q_le_0.05, holm_le_0.05, placebo_le_0.05, fold_consistency_positive, beats_market_brier, beats_market_logloss, beats_kalshi_mid_brier, beats_kalshi_mid_logloss, beats_B1_market_close_brier, beats_B1_market_close_logloss |
| hist | F2 | NFL | 6 | 6 | -0.1631 | -0.4780 | -0.4889 | 1.000 | 1.000 | 0.750 | roi_positive, n_sel_ge_50, n_dates_ge_15, date_ci_lo_gt_0, game_ci_lo_gt_0, bh_q_le_0.05, holm_le_0.05, placebo_le_0.05, fold_consistency_positive, beats_market_brier, beats_market_logloss, beats_kalshi_mid_brier, beats_kalshi_mid_logloss, beats_B1_market_close_brier, beats_B1_market_close_logloss |
| hist | F2 | NHL | 43 | 36 | 0.0375 | -0.1128 | -0.1211 | 1.000 | 1.000 | 0.036 | n_sel_ge_50, date_ci_lo_gt_0, game_ci_lo_gt_0, bh_q_le_0.05, holm_le_0.05, fold_consistency_positive, beats_kalshi_mid_brier, beats_kalshi_mid_logloss, beats_B1_market_close_brier, beats_B1_market_close_logloss |
| kalshi_pre | F2k | NCAAB | 126 | 66 | -0.0076 | -0.0552 | -0.0502 | 1.000 | 1.000 | 0.709 | roi_positive, date_ci_lo_gt_0, game_ci_lo_gt_0, bh_q_le_0.05, holm_le_0.05, placebo_le_0.05, fold_consistency_positive, beats_kalshi_mid_brier, beats_kalshi_mid_logloss, beats_B1_market_close_brier, beats_B1_market_close_logloss, beats_market_brier, beats_market_logloss |

- **Global ledger:** 209 cells (209 ok; 78 candidate cells); BH q<=0.05=0 / Holm<=0.05=0 for ROI; BH q<=0.05=0 / Holm<=0.05=0 for ΔBrier; BH q<=0.05=17 / Holm<=0.05=0 for ΔLogloss.
- **B1_market_close available:** False (required for EDGE certification).
- **Calibration-improved primary cells:** none.

## Verdict and why

- The ordered-target CatBoost model did not satisfy the preregistered EDGE gate. Across the 15 primary cells, fee-adjusted OOS ROI ranged from -0.1631 to 0.0375 $/contract; 5 primary cells selected no bets and 8 selected fewer than 50 bets. Model calibration was better than market on Brier in 6/15 cells and on log-loss in 6/15 cells, with global-ledger ΔBrier BH/Holm survivors 0/0 and ΔLogloss BH/Holm survivors 17/0. Global ledger ROI BH/Holm survivors: 0/0 of 209 cells. B1_market_close is unavailable, so EDGE is also not certifiable. Raw Kalshi and de-vigged book midpoints remain well calibrated across these submarkets, matching the strongest counterargument.

### Next branches if no edge
1. **Ordered-target interaction model with pregame covariates** (rest, pace, minutes/usage, opponent defense, line movement): test whether market/side/price-band effects become visible only after conditioning on pregame context, using the same frozen gate and real-vig/Kalshi asks.
2. **Cross-venue and timing microstructure** (Kalshi vs de-vigged book divergence, quote freshness, volume/OI and bid-ask width at entry): test whether executable edge sits in quote state/spread dynamics rather than static market-series categories, with maker adverse-selection simulation where maker prices are claimed.

## Limitations

- B1_market_close is not available in the local panels, so no EDGE can be certified even if all other checks pass.
- Historical real-vig panels have no bid-ask spread; `ask-fair<=0.05` is a vig-proxy filter, not a true spread filter.
- kalshi_legs_85_95.csv.gz is a selected 85-95c ask sample; F3 Dec-2026 covers a wider ask range but only 20 ET dates and 3 sports (NFL results absent).
- Local PBP tables cover only a tiny set of dates (NBA Dec 20-26, NFL Sep-Dec, NHL Mar), so PBP candidates are limited to a short diagnostic window and cannot support a 15-date gate; all are still logged and corrected.
- NCAAB lacks 2023-24, so F1 and multi-full-season fold consistency cannot be checked for NCAAB.
- The real selected-legs panel is selected-ticket data without recorded spread; it is diagnostic only.

## 5-line verified summary for findings owner

1. OOS metric: primary CatBoost fee-adjusted ROI on 2026-27 real Kalshi cells (best point estimate across sports/folds) = 0.0026 $/contract; calibration ΔBrier/ΔLogloss reported per cell in metrics JSON.
2. 95% CI: date- and game-clustered CIs for each primary cell are in the table above; no primary cell met the required positive lower bounds with BH/Holm.
3. n: 272620 primary OOS rows across 15 primary cells; global ledger 209 cells.
4. Verdict: NO EDGE; B1_market_close unavailable, so EDGE cannot be certified.
5. Artifacts: fbq1005_ml_catboost_venue_series_categorical.md, fbq1005_ml_catboost_venue_series_categorical.json, fbq1005_ml_catboost_venue_series_categorical.py, fbq1005_preregistration.json; preds CSV written=False.
