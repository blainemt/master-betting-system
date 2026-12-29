# FBQ-606 — Post-Fill Markout Toxicity Classifier ('Quiet-Book' Gate) for Passive Kalshi Maker Quotes

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Generated 2026-12-25T15:32:10.

Research only. Read-only quote_time_log/results.jsonl/parquet inputs, `data/odds_hist.db` URI `?mode=ro` only, `maker_fill_simulator.py` on the frozen `fbq404_work/shadow_sim.parquet` cache. Zero live wiring, zero DB writes, zero secrets, zero bets, no git commit/push. All new files under `research/freebuff_runs/`.

## 1. Bottom line

- **F3 coverage gate:** `True` — 20 settled ET dates (2026-12-03..2026-12-25), 28,822 settled tickers, 921,521 filtered real-Kalshi ticker-side quote rows, 932 games; Nov 28-29 excluded=0; DNP dropped=696; translated_main_fair used=0; spread<=0.05.
- **Post-fill markout coverage:** bid fills=17,632 (rate 0.1150) with later-snapshot markout avail 0.529; bid1c fills=32,491 (rate 0.2120) avail 0.570. Mean post-fill markout bid=-0.0089 next / -0.0090 close; bid1c=-0.0076 / -0.0074.
- **Quiet-Book adverse-selection reduction:** formal cells=72, passing >=50% reduction + both CIs>0 + BH q<=0.05=0; markout-reduction cells=36, passing=0.
- **Net-of-fee ROI:** taker formal cells=6 (passing=0); maker formal cells=89 (passing=0). Best ROI (n_fill>=20)=F3_MAKER_ROI|T-60|bid|ALL35-95|quiet_primary +11.23% n_fill=54 dates=15 ci_gid=[-0.04693827677698645, 0.2578662353577619] q_bh=0.5947.
- **F1/F2 OOS vs B1 + real-vig consensus mid:** matched both-baseline models passing BH q<=0.05 and clustered CIs=[] (strict Kalshi-mid certification=False: historical Kalshi mid unavailable). Best hist closest: HIST|F2|M_QUIET_FULL|mid_hist_consensus dBrier=-0.000280 p=0.0220, HIST|F2|M_QUIET_FULL|B1_market_close dBrier=-0.000280 p=0.0270, HIST|F2|M_QUIET_ONLY|mid_hist_consensus dBrier=-0.000276 p=0.0300.
- **Shadow 60s cache:** rows=9989, ET dates=10 (<15 diagnostic only), velocity join coverage=0.996.
- **Multiplicity:** formal tests=211 (with p=211), BH<=0.05=5, Holm<=0.05=0.

## 2. Guardrails and data audits

- **G1_no_synthetic_ask:** F3 real Kalshi bids/asks; F1/F2 real-vig consensus_main (translated_main_fair rows banned/unused)
- **G2_ET_slate_date_full_F3:** slate_date from game_start_utc -> America/New_York; >=15 ET dates; >=23k tickers; Nov 28-29 excluded; DNP excluded via ET box joins
- **G3_maker_adverse_selection_sim:** maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c); raw shadow_quotes.db absent/not opened
- **fees:** exact Kalshi ceil fee: taker 0.07, maker 0.0175
- **readonly_sqlite:** data/odds_hist.db opened URI mode=ro only; no DB writes; master.db/pm.db/snapshots.db untouched
- **Historical real-vig audit:** panel rows=73,146 (by season {'2023-24': 24582, '2024-25': 25016, '2025-26': 23548}); consensus_main NBA YES=73,943; banned translated_main_fair rows=631,421 used=0; fair==ask rate=0.0; odds_hist rows=475,249, mid coverage=1.000, books>=2=0.913, mid-vs-B1 mean abs diff=0.00004; historical Kalshi mid available=False.
- **Quiet-Book component/rate audit (F3):** {"low_vel": 0.9988, "tighten": 0.8322, "neutral_obi": 0.1423, "nonmarq_A": 0.0289, "nonmarq_B": 0.2645, "quiet_primary": 0.0351, "quiet_wide_obi": 0.0711, "quiet_strict_nm": 0.0049, "quiet_dspread_neg": 0.0083}.

## 3. Post-fill markout standardization (`mid(t_fill+delta) - L`)

F3 real Kalshi quotes are ~30-min snapshots. A passive limit L fills at the first strictly later pre-tip snapshot with ask<=L; `mark_next` is mid at the next snapshot after fill, `mark_close` is the last pregame mid after fill, and settlement markout is `hit-L`. Fills at the last pregame snapshot have no later quote (settlement only).

| Variant | n | fills | fill rate | next avail | close avail | mark_next mean | mark_close mean | E[y|fill] | E[y|all] | adverse |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bid | 153280 | 17632 | 0.1150 | 0.529 | 0.529 | -0.0089 | -0.0090 | 0.464 | 0.497 | -3.38% |
| bid1c_passive | 153280 | 32491 | 0.2120 | 0.570 | 0.570 | -0.0076 | -0.0074 | 0.467 | 0.497 | -3.01% |

## 4. Quiet-Book gate adverse-selection reduction (F3)

Gate definitions: {"quiet_primary": "(|v5|<=0.01) & (dspread<=0) & (|imb|<=0.2) & (marqueeB==0)", "quiet_wide_obi": "(|v5|<=0.01) & (dspread<=0) & (|imb|<=0.5) & (marqueeB==0)", "quiet_strict_nm": "(|v5|<=0.01) & (dspread<=0) & (|imb|<=0.2) & (marqueeA==0)", "marqueeA": "weekend any hour OR weekday ET>=18 OR Dec 24-26 holiday", "marqueeB": "weekend ET 11-18 OR weekday ET 19-21 OR Dec 24-26 holiday", "v5": "(mid - prev_mid)/dt_min * 5 (5-minute mid velocity proxy)", "dspread": "spread - prev_spread (<=0 = tightening/non-widening)", "imb": "side-signed (yes_bid_size - yes_ask_size)/(sum sizes)"}

### 4.1 Top settlement adverse-selection reductions

| Cell | n | n_fill_u | n_fill_g | dates_g | AS ungated | AS gated | reduction | CI gid | CI date | p | q BH |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F3_AS\|T-90\|bid1c_passive\|65-80\|quiet_strict_nm | 7435 | 1732 | 5 | 3 | -1.81% | +0.00% | 1.000 | [-81.33156965117121, 1.0] | [-124.17739411354303, 1.0] | 0.9075 | 1.0000 |
| F3_AS\|T-60\|bid\|ALL35-95\|quiet_primary | 24512 | 1826 | 54 | 17 | -8.99% | -0.08% | 0.991 | [-0.5477500450613767, 0.9793778789411741] | [-0.5180218556690211, 0.9808720328740176] | 0.1329 | 0.7381 |
| F3_AS\|T-60\|bid1c_passive\|ALL35-95\|quiet_primary | 24512 | 3346 | 90 | 17 | -5.59% | -0.82% | 0.853 | [-0.802744709813335, 0.9764200039524809] | [-0.658089864524779, 0.9769467514298675] | 0.2014 | 0.9042 |
| F3_AS\|T-90\|bid1c_passive\|ALL35-95\|quiet_strict_nm | 24820 | 5212 | 33 | 7 | -4.55% | -0.68% | 0.851 | [-2.426137051390141, 0.9557199240869925] | [-2.6854437256219277, 0.9731119268695153] | 0.4773 | 1.0000 |
| F3_AS\|T-90\|bid\|65-80\|quiet_wide_obi | 7435 | 1056 | 66 | 17 | -3.14% | -0.47% | 0.851 | [-12.499552190538235, 0.9380200438506908] | [-11.603650110772794, 0.927194877003786] | 0.6507 | 1.0000 |

### 4.2 Top post-fill markout reductions (ALL35-95)

| Cell | n_fill_u | n_fill_g | markout_u | markout_g | reduction | CI gid | CI date | p | q BH |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F3_MARKOUT\|T-90\|bid1c_passive\|mark_next\|quiet_strict_nm | 2958 | 20 | -0.00835 | -0.00175 | 0.790 | [-0.3473893566970868, 0.9783768731609714] | [-3.2612818661289125, 0.9014148415970872] | 0.1406 | 0.7605 |
| F3_MARKOUT\|T-90\|bid1c_passive\|mark_close\|quiet_strict_nm | 2958 | 20 | -0.00828 | -0.00175 | 0.789 | [-0.38354351038172574, 0.9764032474781675] | [-2.9185291168570533, 0.9113068027826384] | 0.1626 | 0.8576 |
| F3_MARKOUT\|T-90\|bid\|mark_next\|quiet_strict_nm | 1425 | 7 | -0.00998 | -0.00429 | 0.571 | [-0.19700659111410293, 1.0] | [0.3894623876882322, 0.6460106858786828] | 0.0778 | 0.6026 |
| F3_MARKOUT\|T-90\|bid\|mark_close\|quiet_strict_nm | 1425 | 7 | -0.00993 | -0.00429 | 0.568 | [-0.1861096516526719, 0.9999999999999978] | [0.3809034147501741, 0.6452864325497136] | 0.0705 | 0.5947 |
| F3_MARKOUT\|T-180\|bid1c_passive\|mark_close\|quiet_strict_nm | 6242 | 21 | -0.00724 | -0.00333 | 0.540 | [-0.2822211152460381, 0.9721388540411613] | [-1.3225907776665324, 0.9120223308466375] | 0.1213 | 0.7351 |

## 5. Net-of-fee maker / taker ROI (F3 real Kalshi quotes, ceil fees)

| Cell | n | n_fill | dates | ROI | CI gid | CI date | q BH |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F3_MAKER_ROI\|T-60\|bid\|ALL35-95\|quiet_primary | 828 | 54 | 15 | +11.23% | [-0.04693827677698645, 0.2578662353577619] | [-0.012527438355162058, 0.23278077623750515] | 0.5947 |
| F3_MAKER_ROI\|T-60\|bid\|80-95\|quiet_wide_obi | 941 | 36 | 11 | +8.77% | [-0.008849557522123914, 0.15373239238966932] | [0.00472488607553448, 0.1474870396087262] | 0.5206 |
| F3_MAKER_ROI\|T-90\|bid\|65-80\|quiet_primary | 246 | 29 | 14 | +8.18% | [-0.13650119953173642, 0.28136679124399355] | [-0.14926609696619203, 0.30298473359512385] | 1.0000 |
| F3_MAKER_ROI\|T-60\|bid\|65-80\|quiet_primary | 242 | 25 | 13 | +6.92% | [-0.15684997250310995, 0.2883478544792149] | [-0.10448178803798579, 0.2834089907140248] | 1.0000 |
| F3_MAKER_ROI\|T-60\|bid1c_passive\|35-65\|quiet_wide_obi | 282 | 51 | 15 | +5.82% | [-0.22581302148347673, 0.340061582008955] | [-0.2430310981109266, 0.31062212535771966] | 1.0000 |

## 6. F3 OOS Brier/log-loss vs Kalshi mid and B1 close

| Cell | n | n_dates | dBrier | dLogLoss | p | q BH |
| --- | --- | --- | --- | --- | --- | --- |
| F3_SCORE\|ALL35-95\|Kalshi_mid | 20650 | 15 | 0.000010 | 0.000023 | 0.0800 | 0.6026 |
| F3_SCORE\|ALL35-95\|B1_market_close | 20650 | 15 | 0.000259 | 0.000604 | 0.0490 | 0.5439 |
| F3_SCORE\|35-65\|Kalshi_mid | 3159 | 14 | 0.000014 | 0.000031 | 0.1819 | 0.8723 |
| F3_SCORE\|35-65\|B1_market_close | 3159 | 14 | 0.000823 | 0.001798 | 0.0800 | 0.6026 |
| F3_SCORE\|65-80\|Kalshi_mid | 6145 | 15 | 0.000017 | 0.000043 | 0.1749 | 0.8723 |
| F3_SCORE\|65-80\|B1_market_close | 6145 | 15 | 0.000389 | 0.000958 | 0.0200 | 0.4820 |
| F3_SCORE\|80-95\|Kalshi_mid | 12075 | 15 | 0.000007 | 0.000015 | 0.3708 | 1.0000 |
| F3_SCORE\|80-95\|B1_market_close | 12075 | 15 | 0.000049 | 0.000118 | 0.6667 | 1.0000 |

## 7. Historical F1/F2 expanding-WF OOS (real-vig consensus_main NBA props)

| Cell | n | train->test | dBrier | dLogLoss | p | q BH |
| --- | --- | --- | --- | --- | --- | --- |
| HIST\|F1\|M_QUIET_FULL\|B1_market_close | 25016 | 435 games | -0.000198 | -0.000412 | 0.1289 | 0.7353 |
| HIST\|F1\|M_QUIET_FULL\|mid_hist_consensus | 25016 | 435 games | -0.000200 | -0.000415 | 0.1219 | 0.7351 |
| HIST\|F1\|M_QUIET_ONLY\|B1_market_close | 25016 | 435 games | -0.000214 | -0.000443 | 0.1029 | 0.6986 |
| HIST\|F1\|M_QUIET_ONLY\|mid_hist_consensus | 25016 | 435 games | -0.000215 | -0.000445 | 0.0940 | 0.6608 |
| HIST\|F1\|M_RECAL_ONLY\|B1_market_close | 25016 | 435 games | -0.000212 | -0.000439 | 0.0940 | 0.6608 |
| HIST\|F1\|M_RECAL_ONLY\|mid_hist_consensus | 25016 | 435 games | -0.000213 | -0.000441 | 0.1059 | 0.6986 |
| HIST\|F2\|M_QUIET_FULL\|B1_market_close | 23548 | 428 games | -0.000280 | -0.000574 | 0.0270 | 0.4820 |
| HIST\|F2\|M_QUIET_FULL\|mid_hist_consensus | 23548 | 428 games | -0.000280 | -0.000575 | 0.0220 | 0.4820 |
| HIST\|F2\|M_QUIET_ONLY\|B1_market_close | 23548 | 428 games | -0.000276 | -0.000566 | 0.0310 | 0.4820 |
| HIST\|F2\|M_QUIET_ONLY\|mid_hist_consensus | 23548 | 428 games | -0.000276 | -0.000567 | 0.0300 | 0.4820 |
| HIST\|F2\|M_RECAL_ONLY\|B1_market_close | 23548 | 428 games | -0.000268 | -0.000551 | 0.0320 | 0.4820 |
| HIST\|F2\|M_RECAL_ONLY\|mid_hist_consensus | 23548 | 428 games | -0.000269 | -0.000551 | 0.0390 | 0.5206 |

Mechanism: the small F2 gain is essentially the intercept recalibration (M_RECAL_ONLY); quiet-book features alone add ~0. F1 is not significant (p>0.05).

## 8. Shadow 60s fill-conditional benchmark (CoS-064 G3, diagnostic)

Shadow cache rows=9989, ET dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21'] (<15 diagnostic only). Cell count=36.

| Cell | n | n_fill | fill rate | adverse | ROI fill ceil | roi fee0 |
| --- | --- | --- | --- | --- | --- | --- |
| SHADOW\|at_bid\|35-70\|ungated | 2246 | 435 | 0.1937 | -1.07% | -1.06% | +0.87% |
| SHADOW\|at_bid\|35-70\|quiet_primary | 34 | 8 | 0.2353 | +22.06% | +47.06% | +50.00% |
| SHADOW\|at_bid\|35-70\|quiet_wide_obi | 80 | 19 | 0.2375 | +15.92% | +31.98% | +34.58% |
| SHADOW\|at_bid\|35-70\|quiet_strict_nm | 14 | 4 | 0.2857 | +25.00% | +60.43% | +63.93% |
| SHADOW\|at_bid\|70-88\|ungated | 2273 | 347 | 0.1527 | -2.15% | -0.72% | +0.56% |
| SHADOW\|at_bid\|70-88\|quiet_primary | 26 | 3 | 0.1154 | -21.79% | -13.42% | -12.28% |
| SHADOW\|at_bid\|70-88\|quiet_wide_obi | 76 | 10 | 0.1316 | +7.11% | +16.43% | +17.96% |
| SHADOW\|at_bid\|70-88\|quiet_strict_nm | 1 | 0 | 0.0000 | n/a | n/a | n/a |
| SHADOW\|at_bid\|ALL15-95\|ungated | 7946 | 1147 | 0.1443 | -1.34% | -0.96% | +0.82% |
| SHADOW\|at_bid\|ALL15-95\|quiet_primary | 103 | 19 | 0.1845 | +10.58% | +26.47% | +28.68% |
| SHADOW\|at_bid\|ALL15-95\|quiet_wide_obi | 255 | 46 | 0.1804 | +10.17% | +30.28% | +32.69% |
| SHADOW\|at_bid\|ALL15-95\|quiet_strict_nm | 18 | 6 | 0.3333 | +33.33% | +99.20% | +104.08% |

## 9. Frozen evaluator / blind recompute

- frozen_evaluator preds_rows=20650; metrics={"n": 20650, "brier": 0.14999774768139107, "brier_model": 0.14999774768139107, "brier_market": 0.15001172881355931, "brier_skill_vs_market": 9.320026026515826e-05, "log_loss": 0.46883698092297255, "ece_10bin": 0.00577786818725597, "roi_pre_fee": -0.0075764673541500165, "roi_post_fee": -0.026942895412950574, "hit_rate": 0.7789830508474577, "p_value_roi_post_fee_le0": 1.0}
- blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 20650, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-06 .. 2026-12-25)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 20650, "claimed": 20650.0, "units": "count", "recomputed": 20650, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.14999774768139107, "claimed": 0.14999774768139107, "units": "fraction", "recomputed": 0.14999774768139107, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.46883698092297255, "claimed": 0.46883698092297255, "units": "fraction", "recomputed": 0.46883698092297255, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.026942895412950574, "claimed": -0.026942895412950574, "units": "fraction", "recomputed": -0.026942895412950574, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3_oos)"], "recomputed": {"harness_version": "frozen_evaluator/1.0.0", "n": 20650, "columns_used": {"date": "date", "outcome": "outcome", "p_market": "p_market", "p_model": "p_model", "p_close": "p_close", "fee_type": "fee_type", "fee_series": "fee_series", "split": "split", "group": "gid"}, "hit_rate": 0.7789830508474577, "hit_rate_wilson95": [0.7732721226363959, 0.7845902015696065], "prob_source": "p_model", "n_prob": 20650, "brier": 0.14999774768139107, "log_loss": 0.46883698092297255, "ece_10bin": 0.00577786818725597, "brier_model": 0.14999774768139107, "brier_market": 0.15001172881355931, "brier_skill_vs_market": 9.320026026515826e-05, "log_loss_market": 0.4690556520351485, "stake": "flat_$1", "liquidity_default": "taker", "fee_series_default": "standard", "n_priced": 20650, "fees_total_usd": 410.99, "capital_pre_fee_usd": 20650.0, "pnl_pre_fee_usd": -156.45405086319784, "pnl_post_fee_usd": -567.4440508631978, "roi_pre_fee": -0.0075764673541500165, "roi_post_fee": -0.026942895412950574, "roi_one_contract_pre_fee": -0.006293597432152943, "roi_one_contract_post_fee": -0.024937262841417434, "roi_post_fee_boot95_row": [-0.03462390551654457, -0.01932775352453839], "p_value_roi_post_fee_le0_row": 1.0, "roi_post_fee_boot95_cluster": [-0.033538451748895595, -0.019950674170047217], "cluster_col": "gid", "n_clusters": 632, "n_effective_cluster": 280.6888493944181, "p_value_roi_post_fee_le0": 1.0, "n_clv": 20650, "avg_clv": -0.0076794188861985455, "avg_clv_pct_of_price": -0.010156581783123482, "clv_positive_frac": 0.11617433414043583, "dates_unparseable": 0, "date_min": "2026-12-06 00:00:00+00:00", "date_max": "2026-12-25 00:00:00+00:00", "dropped_rows": {"outcome_missing": 0, "price_invalid": 0}}, "harness_version": "frozen_evaluator/1.0.0"}

## 10. Why it missed / limitations

- **Why:** No matched F1&F2 OOS Quiet-Book residual model beat B1_market_close and consensus mid with BH q<=0.05 (F1 clustered p>0.05; tiny F2 gain comes from intercept recalibration not quiet features), historical Kalshi mid is unavailable, and no F3 Quiet-Book gate delivered >=50% adverse-selection reduction or positive net-of-fee maker/taker ROI with both gid and ET-date CIs >0 and BH q<=0.05. Nearest AS reductions=[{"cell": "F3_AS|T-90|bid1c_passive|65-80|quiet_strict_nm", "n_fill_g": 5, "reduction": 1.0, "q_bh": 1.0}, {"cell": "F3_AS|T-60|bid|ALL35-95|quiet_primary", "n_fill_g": 54, "reduction": 0.9910485091178326, "q_bh": 0.7381309345327336}, {"cell": "F3_AS|T-60|bid1c_passive|ALL35-95|quiet_primary", "n_fill_g": 90, "reduction": 0.853166301268333, "q_bh": 0.9041543058258106}, {"cell": "F3_AS|T-90|bid1c_passive|ALL35-95|quiet_strict_nm", "n_fill_g": 33, "reduction": 0.8513316677244718, "q_bh": 1.0}, {"cell": "F3_AS|T-90|bid|65-80|quiet_wide_obi", "n_fill_g": 66, "reduction": 0.8513103600883376, "q_bh": 1.0}]; nearest ROI=[{"cell": "F3_MAKER_ROI|T-60|bid|ALL35-95|quiet_primary", "n_fill": 54, "roi": 0.11226073460941541, "ci_gid": [-0.04693827677698645, 0.2578662353577619], "ci_date": [-0.012527438355162058, 0.23278077623750515], "q_bh": 0.5946653246099648}, {"cell": "F3_MAKER_ROI|T-60|bid|80-95|quiet_wide_obi", "n_fill": 36, "roi": 0.08765195137555978, "ci_gid": [-0.008849557522123914, 0.15373239238966932], "ci_date": [0.00472488607553448, 0.1474870396087262], "q_bh": 0.5206459270364817}, {"cell": "F3_MAKER_ROI|T-90|bid|65-80|quiet_primary", "n_fill": 29, "roi": 0.08184383819379112, "ci_gid": [-0.13650119953173642, 0.28136679124399355], "ci_date": [-0.14926609696619203, 0.30298473359512385], "q_bh": 1.0}, {"cell": "F3_MAKER_ROI|T-60|bid|65-80|quiet_primary", "n_fill": 25, "roi": 0.0692177827799662, "ci_gid": [-0.15684997250310995, 0.2883478544792149], "ci_date": [-0.10448178803798579, 0.2834089907140248], "q_bh": 1.0}, {"cell": "F3_MAKER_ROI|T-60|bid1c_passive|35-65|quiet_wide_obi", "n_fill": 51, "roi": 0.058201058201058246, "ci_gid": [-0.22581302148347673, 0.340061582008955], "ci_date": [-0.2430310981109266, 0.31062212535771966], "q_bh": 1.0}]
- **Next hypothesis:** Test post-fill markout toxicity with true 1s L2 depth/OFI (shadow_quotes raw polling) and a per-sport marquee classifier; current 30-min quote_time_log cadence only supports a coarse 5m-velocity proxy and the gate's markout toxicity is unchanged (-0.7c to -1.0c) across quiet subsets.
- quote_time_log cadence is ~30 min, so 5m mid velocity is approximated by vpm*5 from prior snapshot; no 1s/5m intraday quote tape locally.
- shadow_sim.parquet covers 10 ET dates (<15) and has no post-fill mid quotes; its markout is settlement-based (y - L) and is diagnostic only.
- Historical multi-season Kalshi mid is unavailable; F1/F2 use real-vig consensus_main NBA props and odds_hist multi-book consensus mid (near-identical to B1), so strict both-baseline Kalshi-mid certification is not possible in F1/F2.
- Historical order-book depth/OBI is unavailable; balanced odds / no line movement are structural proxies.
- Post-fill markout mid(t_fill+delta)-L is observed for fills with a later pregame snapshot (~53-57% of fills); fills at the last snapshot use settlement markout only.
- NFL/NHL/NCAAB historical F1/F2 real-vig consensus_main closing main-line props are unavailable; F1/F2 uses NBA only (per real-vig requirement).

## 11. Artifacts

- Script: `fbq606_exec_quiet_book_post_fill_markout_maker_gate.py`
- Metrics JSON: `fbq606_exec_quiet_book_post_fill_markout_maker_gate.json`
- Report: `fbq606_exec_quiet_book_post_fill_markout_maker_gate.md`
- Runtime: 34.2 s. Temp prediction files deleted; shared input parquets untouched.
