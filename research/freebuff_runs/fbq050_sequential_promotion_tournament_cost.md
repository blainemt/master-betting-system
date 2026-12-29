# FBQ-050: Dollar cost of promotion rules: naive '16-slate winner' vs FBQ-038 sealed O'Brien-Fleming protocol

Pillar: betting_strategies | Parents: FBQ-038, FBQ-024, ESS-003 | Generated: 2026-12-17 03:10:54 PT | Runtime: 0.8 min

## Hypothesis
Best-of-K selection after 16 slates manufactures spurious edges, while the FBQ-038 sealed protocol (train-derived S_min>=32 dates, 4-look OBF boundaries [4.34, 2.96, 2.36, 2.02], futility/drift kills) should cut realized next-season losses per promoted filter while keeping power for a true +2pp effect.

## Data
- `fs_parlay_legs.parquet`: 949971 rows (excluded Nov 28-29: 0). Seasons 2023-24..2025-26, proxy/book prices (`translated_main_fair`, `book_contract`, `book_game_contract`, `consensus_main`).
- `fs_parlay_forward_legs.parquet`: 59095 rows (excluded Nov 28-29: 184); 2026-27 YTD pre-Dec rows 35130, Dec 1-16 rows 23965, price_source `kalshi_ask`.
- Filter family: cells (sport x market x side x price band x alt_dist bin x rest/blowout context), selected top-K by TRAIN mean edge; context blowout thresholds and S_min from TRAIN only. K in {10,50,200}.
- Leakage guards: `actual`/`hit` are targets; `f_p_model`/`f_p_market` not used; zero gid overlap train/test each fold.

## Folds
| Fold | Train seasons | Test season | Train max date | Test min date | gid overlap | train n | test n | candidates |
|---|---|---|---|---|---|---|---|---|
| WF1 | 2023-24 | 2024-25 | 2024-04-18 | 2024-09-05 | 0 | 282345 | 338106 | 200 |
| WF2 | 2023-24,2024-25 | 2025-26 | 2025-04-17 | 2025-09-04 | 0 | 620451 | 329520 | 200 |
| WF3 | 2023-24,2024-25,2025-26 | 2026-27 YTD (Oct13-Nov27) | 2026-04-16 | 2026-10-28 | 0 | 949971 | 35130 | 200 |

## Results: promotions and realized next-season post-fee P&L
All prices in WF1 next-season and remaining-season are proxy/book prices; WF2 next-season is kalshi_ask YTD (forward-matchable filters only). Fee = ceil(7a(1-a))/100 per $1-face contract; dates/games clustered bootstrap B=1000.

| Fold | K | Rule | Promoted | Promo rate | False-promo next (eval filters) | Next-season n | Next-season P&L $ | P&L CI date | P&L CI game | Next-season ROI | ROI CI date | ROI CI game | Next mean $/promoted | mean slates to decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| WF1 | 10 | A | 1 | 10.0% | 0/1 (0.0%) | 307 | 3.89231 | [-9.231576, 16.809834] | [-9.682451, 16.771218] | 0.014464 | [-0.036049, 0.059799] | [-0.035755, 0.060416] | 3.89231 | 16.0 |
| WF1 | 10 | B | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | None | None | None | 76.1 |
| WF1 | 10 | C | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | None | None | None | 76.1 |
| WF1 | 50 | A | 6 | 12.0% | 2/6 (33.3%) | 1741 | 8.45131 | [-31.572536, 43.80442] | [-27.844471, 43.477825] | 0.005569 | [-0.020328, 0.029445] | [-0.018325, 0.02779] | 1.408552 | 16.0 |
| WF1 | 50 | B | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | None | None | None | 92.4 |
| WF1 | 50 | C | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | None | None | None | 92.4 |
| WF1 | 200 | A | 22 | 11.0% | 11/22 (50.0%) | 26847 | 98.893273 | [-59.668817, 269.629809] | [-70.670642, 267.355152] | 0.004565 | [-0.002794, 0.01202] | [-0.003229, 0.012231] | 4.495149 | 16.0 |
| WF1 | 200 | B | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | None | None | None | 102.365 |
| WF1 | 200 | C | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | None | None | None | 106.845 |
| WF2 | 10 | A | 2 | 20.0% | n/a | 0 | 0.0 | None | None | None | None | None | None | 16.0 |
| WF2 | 10 | B | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | None | None | None | 46.4 |
| WF2 | 10 | C | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | None | None | None | 46.4 |
| WF2 | 50 | A | 6 | 12.0% | n/a | 0 | 0.0 | None | None | None | None | None | None | 16.0 |
| WF2 | 50 | B | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | None | None | None | 72.1 |
| WF2 | 50 | C | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | None | None | None | 72.1 |
| WF2 | 200 | A | 21 | 10.5% | n/a | 0 | 0.0 | None | None | None | None | None | None | 15.97 |
| WF2 | 200 | B | 6 | 3.0% | n/a | 0 | 0.0 | None | None | None | None | None | None | 93.68 |
| WF2 | 200 | C | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | None | None | None | 98.63 |
| WF3 | 10 | A | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 0.0 |
| WF3 | 10 | B | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 0.0 |
| WF3 | 10 | C | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 0.0 |
| WF3 | 50 | A | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 0.2 |
| WF3 | 50 | B | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 0.2 |
| WF3 | 50 | C | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 0.2 |
| WF3 | 200 | A | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 0.67 |
| WF3 | 200 | B | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 0.815 |
| WF3 | 200 | C | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 0.815 |

### Remaining test-season post-promotion P&L (same window after promotion date; descriptive)
| Fold | K | Rule | Promoted | Remaining n | Remaining P&L $ | Remaining ROI | ROI CI date |
|---|---|---|---|---|---|---|---|
| WF1 | 10 | A | 1 | 233 | 9.571807 | 0.046822 | [0.004912, 0.088056] |
| WF1 | 10 | B | 0 | 0 | 0.0 | None | None |
| WF1 | 50 | A | 6 | 1580 | 23.031702 | 0.016751 | [-0.003974, 0.037325] |
| WF1 | 50 | B | 0 | 0 | 0.0 | None | None |
| WF1 | 200 | A | 22 | 23455 | 73.650983 | 0.003895 | [-0.005617, 0.012577] |
| WF1 | 200 | B | 0 | 0 | 0.0 | None | None |
| WF2 | 10 | A | 2 | 72 | 0.181013 | 0.003131 | [-0.154149, 0.14611] |
| WF2 | 10 | B | 0 | 0 | 0.0 | None | None |
| WF2 | 50 | A | 6 | 1582 | 28.062005 | 0.02041 | [-0.006705, 0.044236] |
| WF2 | 50 | B | 0 | 0 | 0.0 | None | None |
| WF2 | 200 | A | 21 | 23407 | 205.179871 | 0.010455 | [4.9e-05, 0.020104] |
| WF2 | 200 | B | 6 | 14572 | 40.545551 | 0.003163 | [-0.006286, 0.01215] |
| WF3 | 10 | A | 0 | 0 | 0.0 | None | None |
| WF3 | 10 | B | 0 | 0 | 0.0 | None | None |
| WF3 | 50 | A | 0 | 0 | 0.0 | None | None |
| WF3 | 50 | B | 0 | 0 | 0.0 | None | None |
| WF3 | 200 | A | 0 | 0 | 0.0 | None | None |
| WF3 | 200 | B | 0 | 0 | 0.0 | None | None |

Promotion counts across folds/K: Rule A 58, Rule B 6 (WF1: A 29, B 0; WF2: A 29, B 6).

### Price-source subset breakdown (proxy translated vs book/main-line price subset; both are non-executable proxies)
Headline WF1 K50 Rule A next-season bets split by price_source:
- proxy (`translated_main_fair`): {"n": 1741, "hit_rate": 0.876508, "mean_ask": 0.860034, "edge_pp": 1.647404, "pnl_usd": 8.45131, "roi_postfee": 0.005569}
- book-price subset (`book_contract`/`book_game_contract`/`consensus_main`): {"n": 0, "hit_rate": null, "mean_ask": null, "edge_pp": null, "pnl_usd": 0.0, "roi_postfee": null}
- by source: `{"translated_main_fair": {"n": 1741, "hit_rate": 0.876508, "mean_ask": 0.860034, "edge_pp": 1.647404, "pnl_usd": 8.45131, "roi_postfee": 0.005569}}`
- WF1 K200 Rule A next-season: proxy {"n": 26847, "hit_rate": 0.810668, "mean_ask": 0.791238, "edge_pp": 1.943023, "pnl_usd": 98.893273, "roi_postfee": 0.004565}; book-price {"n": 0, "hit_rate": null, "mean_ask": null, "edge_pp": null, "pnl_usd": 0.0, "roi_postfee": null}

### Pooled OOS next-season realized bets (WF1+WF2 pooled by variant rows; mixes proxy 2025-26 and kalshi_ask 2026-27 YTD)
| K | Rule | n | P&L $ | ROI post-fee | Edge pp | two-sided date p |
|---|---|---|---|---|---|---|
| 10 | A | 307 | 3.89231 | 0.014464 | 2.352544 | 0.560309 |
| 10 | B | 0 | 0.0 | None | None | 1.0 |
| 50 | A | 1741 | 8.45131 | 0.005569 | 1.647404 | 0.661871 |
| 50 | B | 0 | 0.0 | None | None | 1.0 |
| 200 | A | 26847 | 98.893273 | 0.004565 | 1.943023 | 0.250758 |
| 200 | B | 0 | 0.0 | None | None | 1.0 |

Note: WF2 next-season realized rows are zero because the forward pre-Dec 2026-27 YTD panel has no NBA rows (all promoted filters are NBA); therefore pooled OOS next-season rows equal WF1 rows. WF2 promotions are evaluated on remaining test-season P&L above and on the Dec 1-16 kalshi_ask sanity below.

## Power on injected synthetic effects (+1/+2/+4 pp; 0 = false-promotion check)
Target filters: top 2 by train leg count in each K family; per-date Binomial draws at clip(ask+delta); R=300; Rule B includes BH q<=0.05 across K.

| Fold | K | Rule | delta=0 | +1pp | +2pp | +4pp | delta_eff@2pp pp | n_targets |
|---|---|---|---|---|---|---|---|---|
| WF1 | 10 | A | 0.04 | 0.086667 | 0.103333 | 0.186667 | 2.0 | 2 |
| WF1 | 10 | B | 0.0 | 0.0 | 0.0 | 0.0 | 2.0 | 2 |
| WF1 | 50 | A | 0.05 | 0.09 | 0.13 | 0.24 | 2.0 | 2 |
| WF1 | 50 | B | 0.0 | 0.0 | 0.0 | 0.0 | 2.0 | 2 |
| WF1 | 200 | A | 0.071667 | 0.208333 | 0.506667 | 0.901667 | 1.953588 | 2 |
| WF1 | 200 | B | 0.0 | 0.021667 | 0.291667 | 0.985 | 1.953588 | 2 |
| WF2 | 10 | A | 0.05 | 0.08 | 0.081667 | 0.126667 | 2.0 | 2 |
| WF2 | 10 | B | 0.0 | 0.0 | 0.0 | 0.0 | 2.0 | 2 |
| WF2 | 50 | A | 0.058333 | 0.1 | 0.188333 | 0.383333 | 2.0 | 2 |
| WF2 | 50 | B | 0.0 | 0.0 | 0.0 | 0.0 | 2.0 | 2 |
| WF2 | 200 | A | 0.061667 | 0.203333 | 0.47 | 0.901667 | 1.954656 | 2 |
| WF2 | 200 | B | 0.0 | 0.026667 | 0.213333 | 0.98 | 1.954656 | 2 |

## Dec 1-16 2026 kalshi_ask forward sanity (zero-refit)
| Slice | n | hit rate | mean ask | edge pp | P&L $ | ROI post-fee | ROI CI date | ROI CI game | n promoted |
|---|---|---|---|---|---|---|---|---|---|
| topK_fulltrain_K10_dec | 38 | 0.842105 | 0.717895 | 12.421052 | 3.96 | 0.141227 | [0.066347, 0.232211] | [-1.5e-05, 0.275093] | 10 |
| topK_fulltrain_K50_dec | 1573 | 0.786395 | 0.799021 | -1.262556 | -44.74 | -0.034906 | [-0.055645, -0.020665] | [-0.055618, -0.011824] | 50 |
| topK_fulltrain_K200_dec | 5888 | 0.810122 | 0.824959 | -1.483696 | -171.520003 | -0.03471 | [-0.046616, -0.01862] | [-0.046413, -0.022701] | 200 |
| WF2_promoted_K50_A_dec | 9 | 1.0 | 0.778889 | 22.111111 | 1.81 | 0.251739 | [0.240695, 0.282051] | [0.238938, 0.27186] | 6 |
| WF2_promoted_K50_B_dec | 0 | None | None | None | 0.0 | None | None | None | 0 |
| WF2_promoted_K200_A_dec | 279 | 0.863799 | 0.856165 | 0.763442 | -1.179998 | -0.004872 | [-0.044274, 0.046329] | [-0.050834, 0.037029] | 21 |
| WF2_promoted_K200_B_dec | 68 | 0.794118 | 0.843971 | -4.985294 | -4.29 | -0.073598 | [-0.169183, 0.014624] | [-0.196438, 0.04245] | 6 |

Dec 2026 read: top-K K=50 and K=200 pre-registered filters lose on real kalshi_ask (ROI -3.5%, n=1573/5888; K200 BH q=0.0058, negative direction). K=10 has n=38 < 50 (BH q=0.125). WF2 promoted K50 Rule A matches only 9 legs (BH q=0.00036) and fails n>=50; WF2 promoted K200 Rule B n=68 ROI -7.36% (CI spans 0). No executable EDGE.

## Headline slice and blind recompute
- Headline variant: `WF1_K50_A` (train 2023-24 -> test 2024-25, Rule A K=50; next-season 2025-26 realized bets of promoted filters, proxy/book prices).
- Headline predictions: `fbq050_sequential_promotion_tournament_cost_preds.csv` (n=1741, hit_rate=0.8765077541642734, brier=0.10632682804737856, brier_market=0.10632682804737856, brier_skill_vs_market=0.0, roi_pre_fee=0.01915511394537562, roi_post_fee=0.005569053680839497).
- `blind_recompute.py --preds fbq050_sequential_promotion_tournament_cost_preds.csv --claimed fbq050_sequential_promotion_tournament_cost_headline_claim.json --stake contract`: **PROMOTE_OK**.

## Multiplicity
- All tests registered (40): 27 frozen-evaluator variants, 7 Dec-2026 sanity slices, 6 pooled OOS slices. BH and Holm applied over all; see JSON `multiplicity.tests`.
- Frozen evaluator was run on all 27 variant CSVs with `--study-id FBQ-050 --stake contract --bootstrap 1000`; empty/no-promotion variants returned n=0/null metrics (logged, no hand edits to the log).
| Test type | Test id | n | p two-sided | q BH | p Holm | ROI post-fee |
|---|---|---|---|---|---|---|
| frozen_variant | WF1_K10_A | 307 | 0.5603090423717672 | 1.0 | 1.0 | 0.014463765156549388 |
| frozen_variant | WF1_K10_B | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF1_K10_C | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF1_K50_A | 1741 | 0.6618712827499904 | 1.0 | 1.0 | 0.005569053680839497 |
| frozen_variant | WF1_K50_B | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF1_K50_C | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF1_K200_A | 26847 | 0.25075762130907986 | 1.0 | 1.0 | 0.004564633551172943 |
| frozen_variant | WF1_K200_B | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF1_K200_C | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K10_A | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K10_B | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K10_C | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K50_A | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K50_B | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K50_C | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K200_A | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K200_B | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K200_C | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K10_A | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K10_B | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K10_C | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K50_A | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K50_B | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K50_C | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K200_A | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K200_B | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K200_C | 0 | 1.0 | 1.0 | 1.0 | None |
| dec2026_sanity | topK_fulltrain_K10_dec | 38 | 0.012513 | 0.12513 | 0.462981 | 0.141227 |
| dec2026_sanity | topK_fulltrain_K50_dec | 1573 | 0.004907 | 0.065427 | 0.186466 | -0.034906 |
| dec2026_sanity | topK_fulltrain_K200_dec | 5888 | 0.000292 | 0.00584 | 0.011388 | -0.03471 |
| dec2026_sanity | WF2_promoted_K50_A_dec | 9 | 9e-06 | 0.00036 | 0.00036 | 0.251739 |
| dec2026_sanity | WF2_promoted_K50_B_dec | 0 | 1.0 | 1.0 | 1.0 | None |
| dec2026_sanity | WF2_promoted_K200_A_dec | 279 | 0.861568 | 1.0 | 1.0 | -0.004872 |
| dec2026_sanity | WF2_promoted_K200_B_dec | 68 | 0.148144 | 1.0 | 1.0 | -0.073598 |
| pooled_oos | K10_A | 307 | 0.560309 | 1.0 | 1.0 | 0.014464 |
| pooled_oos | K10_B | 0 | 1.0 | 1.0 | 1.0 | None |
| pooled_oos | K50_A | 1741 | 0.661871 | 1.0 | 1.0 | 0.005569 |
| pooled_oos | K50_B | 0 | 1.0 | 1.0 | 1.0 | None |
| pooled_oos | K200_A | 26847 | 0.250758 | 1.0 | 1.0 | 0.004565 |
| pooled_oos | K200_B | 0 | 1.0 | 1.0 | 1.0 | None |


## Verdict
**NO EDGE**

- Rule A next-season evaluable total P&L: $111.236893 over 29 WF1-promoted filters (WF2 promotions have 0 forward pre-Dec next-season legs); totals across folds/K: Rule A 58 promotions, Rule B 6 promotions (Rule B WF1 evaluable next-season: $0.0 over 0).
- Mean Rule B power at +2pp: 0.084167 (per fold/K in table above). Headline blind gate: PROMOTE_OK.
- No EDGE can be claimed from proxy/book prices; Dec 2026 real-ask slices have only 16 dates (far below S_min=32) and are a sanity check only.
- Headline WF1 K50 Rule A next-season post-fee ROI is positive in point estimate (+0.56%, 95% CI spans 0) with 2/6 promoted filters negative; the naive rule did not produce a statistically negative pooled next-season dollar loss in WF1, so the hypothesis that the sealed protocol cuts realized next-season losses is not supported on dollar P&L even though it eliminates promoted filters and false promotions.

## Limitations
- Historical and next-season WF1 asks are proxy/book prices (translated_main_fair/book_contract/book_game_contract/consensus_main), not executable Kalshi asks; proxy ROI cannot earn EDGE.
- Forward panel (WF3 test and WF2 next-season) is kalshi_ask but has no rest/blowout context features; its pre-Dec 2026-27 YTD rows (Oct13-Nov27) contain only NCAAB (34,757) and NHL (807) rows, with zero NBA rows, and NCAAB forward alt_dist does not match historical NCAAB alt_dist=0. Thus all promoted NBA filters get zero WF2 next-season legs and WF3 produces zero promotions; Dec 1-16 (which has NBA rows) is reported separately as secondary sanity only. 543 forward rows with missing/non-finite ask/fair/hit were excluded from all forward evaluation.
- The candidate family is dominated by NBA cells (all WF1/WF2 promoted filters are NBA) because the NBA alt-rung panel is the largest and carries the highest train edges; this is the known proxy-price concentration risk.
- Train-derived S_min for these cell filters is large (median ~750-890 slates), above one season (~150-162 dates for NBA); Rule B therefore cannot complete its final look within a season for thin cells, and within-season Rule B power at +2pp is low by design of the sealed protocol rather than only by data.
- Power simulation injects delta into target filter legs as independent per-date Binomial hits at clip(ask+delta); it does not reproduce real within-date correlation.
- Rule B applies the sealed protocol's statistical boundary, futility, volume-drift and BH-q rules to proxy prices for the replay; the protocol's executable-price-only success rule cannot be satisfied historically and is evaluated separately on Dec 2026 kalshi_ask.
- The kalshi_ask price-source drift kill is not applied to historical proxy prices (it would kill all historical registrations).
- Bootstrap CIs use 1000 cluster resamples; power Monte Carlo uses 300 reps per target/delta.

## 5-line summary
1. OOS metric: headline WF1 K50 Rule A next-season n=1741, P&L $8.45131, ROI 0.005569; across folds/K Rule A promoted 58 vs Rule B 6 (WF1: A 29, B 0; WF2: A 29, B 6; WF2 next-season forward pre-Dec has 0 NBA rows; WF3 promoted 0).
2. 95% CI: headline WF1 K50 Rule A next-season ROI [-0.020328, 0.029445] (date-clustered) / [-0.018325, 0.02779] (game-clustered); blind_recompute PROMOTE_OK (n=1741).
3. Mechanism: best-of-K train-edge cells + 16-slate one-sided p<0.05 promotes 29 filters with high false-promotion rates (2/6 at K50, 11/22 at K200 next-season negative ROI) but pooled proxy ROI is slightly positive (CI spans 0); sealed OBF/BH protocol promotes 0 in WF1 and only 6 in WF2 K200, with low within-season +2pp power (mean 0.084167) because S_min exceeds season length for thin cells.
4. Verdict: **NO EDGE**.
5. Artifacts: `fbq050_sequential_promotion_tournament_cost.py/.json/.md/_preds.csv`, `fbq050_sequential_promotion_tournament_cost_headline_claim.json`, `fbq050_work/variant_preds/`.
