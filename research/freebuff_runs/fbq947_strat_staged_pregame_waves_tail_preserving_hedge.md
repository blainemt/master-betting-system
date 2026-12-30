# FBQ-947 - Staged pregame ticket waves versus tail-preserving late hedges after early legs settle

**Verdict: DEPLOYABLE FIX** | EDGE=False | DEPLOYABLE_FIX=True | confidence: high against any positive fee-adjusted ROI on the evaluated Dec-2026 F3 window; high on K2 staged-wave dominance over tail-preserving late hedges (both clusters, all 3 folds); moderate overall because K3 CIs include 0, 14 OOS dates < 15 gate, historical ticket-wave replay is not estimable

- **Generated:** 2026-12-29T18:40:54Z (research only; no bets, no API calls, no SQLite, no DB writes, no git push).
- **Strongest counterargument first:** A hedge must pay for its insurance and opposite-side prices move in lockstep (FBQ-926); at real asks plus exact fees every policy has negative fee-adjusted ROI, so the staged-wave dominance is a relative process result, not a tradable edge.

## 1. Preregistered primary test and data
- Preregistered before scoring in `research/freebuff_runs/fbq947_preregistration.json`: primary contrast is paired per-ticket E[log wealth] difference **WAVES minus HEDGE_80** on Dec-2026 F3 K=2 cross-game staggered tickets over canonical FBQ-911 Design B OOS folds (12-07..13, 12-14..19, 12-21..27), wealth w0=1, Kalshi real asks + exact fee `ceil(0.07*p*(1-p)*100)/100`, spread <= 0.05, ask band [0.05, 0.90], full-ticket cost <= 0.60.
- F3 coverage audit: quote_time_log files=606, pregame ask_valid rows=3,451,234, tickers=79,641, ET dates=28 (2026-12-03..2026-12-30); results.jsonl rows=35,508, finalized yes/no=35,005 over 24 ET dates (Dec 3-27); joined tickers=34,816; gate (>=15 dates, >=23k legs) = **True**.
- Study data: kalshi_pregame_snapshots rows=3,028,906, tickers=68,103, ET dates=24 (2026-12-03..2026-12-26); kalshi_combo_legs rows=17,881 legs / 555 tickets; real_kalshi_combos lines=2,510. translated_main_fair rows used = **0**.
- Ticket pricing: no executable combo RFQ ask is archived; cross-game ticket cost is the sequential real single-leg ask + exact taker fee rollover replication. Same-game products of single-leg asks are never used for ROI; tickets are distinct-game by construction. Missing decision quotes are labelled and excluded (counts below).

## 2. Ticket panel, labels and policy definitions
- **K=2:** sampled=3,083, present required quotes=2,445, valid spread<=5c=1,864, ask band=1,331, final hedge opposite quote valid=2,544, cost<=0.60=1,952, prior leg settled before wave decision=2,663, **accepted=970** (658 OOS over 14 ET dates; by fold {'0': 312, '1': 345, '2': 104, '3': 209}). Joint hit rate=+0.1227, leg hit rates={'1': 0.3474226804123711, '2': 0.3804123711340206}, mean full-ticket cost=+0.1434 (max +0.5984).
- **K=3:** sampled=1,314, present required quotes=1,022, valid spread<=5c=636, ask band=399, final hedge opposite quote valid=1,186, cost<=0.60=976, prior leg settled before wave decision=1,256, **accepted=273** (177 OOS over 9 ET dates; by fold {'0': 96, '1': 98, '2': 18, '3': 61}). Joint hit rate=+0.0769, leg hit rates={'1': 0.43223443223443225, '2': 0.3772893772893773, '3': 0.40293040293040294}, mean full-ticket cost=+0.0740 (max +0.5614).
- OOS ET dates K2: ['2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25']; K3: ['2026-12-09', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23']. Snapshot day-of coverage is missing on 2026-12-14, 2026-12-19 and 2026-12-26, which is why fewer than 15 OOS dates are available.
- **T0_FULL:** buy 1.0 face of full K-leg ticket at t0 (nearest pregame snapshot to start_A - 60 min, window [-40,+25] min, snapshot_ts < game start). **WAVES:** equal precommitted tranches of face 1/K; wave 1 at t0 always paid, wave j (j=2..K) buys 1/K face of remaining legs j..K at the nearest pregame quote to game j start - 30 min (window [-30,+10] min) only if all earlier legs hit and settled before that quote; no early cash-out. **HEDGE_80 / HEDGE_90:** buy full ticket at t0, never cash out early; only near the final leg, if all earlier legs hit, buy NO on the final leg at its logged opposite-side ask with premium 0.20 / 0.10 of face (upside retained 80% / 90%; exact-fee `n_no = premium / (no_ask + fee_no)`). **HEDGE_KELLY:** log-wealth-optimal final-leg NO hedge (FBQ-710 H_K1_ONLY formula) with decision-time mid.

## 3. Main policy results (OOS Design B folds, real asks + exact fees)
| K | policy | n | dates | mean cost | mean payout | ROI (capital-wtd) | ROI equal-wt | ROI 95% date CI | ROI 95% game CI | mean dlog | upside retained | fold ROI 1/2/3 |
|---:|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|
| 2 | t0 | 658 | 14 | +0.1521 | +0.1277 | -16.0463% | -23.1822% | [-29.220%, -6.927%] | [-31.066%, +0.136%] | -0.0663 | +1.000 | -0.213/-0.072/-0.128 |
| 2 | waves | 658 | 14 | +0.1398 | +0.1277 | -8.6833% | -57.6831% | [-20.489%, +1.029%] | [-22.398%, +6.236%] | -0.0389 | +1.000 | -0.086/-0.028/-0.117 |
| 2 | hedge80 | 658 | 14 | +0.2211 | +0.1620 | -26.7215% | -59.5402% | [-33.233%, -21.799%] | [-34.284%, -19.076%] | -0.0830 | +0.800 | -0.320/-0.214/-0.218 |
| 2 | hedge90 | 658 | 14 | +0.1866 | +0.1448 | -22.3709% | -52.0645% | [-31.550%, -16.021%] | [-32.625%, -11.464%] | -0.0728 | +0.900 | -0.276/-0.157/-0.181 |
| 2 | kelly | 658 | 14 | +0.3273 | +0.2886 | -11.8216% | -57.2049% | [-16.622%, -8.363%] | [-16.918%, -6.886%] | -0.0614 | +0.825 | -0.163/-0.074/-0.071 |
| 3 | t0 | 177 | 9 | +0.0689 | +0.0678 | -1.6177% | -30.8545% | [-58.399%, +41.892%] | [-51.215%, +63.458%] | -0.0192 | +1.000 | -0.027/+0.289/-0.130 |
| 3 | waves | 177 | 9 | +0.0685 | +0.0678 | -0.9605% | -76.6022% | [-52.228%, +29.502%] | [-45.116%, +41.079%] | -0.0136 | +1.000 | -0.024/+0.285/-0.114 |
| 3 | hedge80 | 177 | 9 | +0.1039 | +0.0848 | -18.4288% | -75.8931% | [-41.741%, -5.806%] | [-40.776%, +8.115%] | -0.0280 | +0.800 | -0.153/-0.130/-0.268 |
| 3 | hedge90 | 177 | 9 | +0.0864 | +0.0763 | -11.7266% | -68.5048% | [-47.147%, +12.775%] | [-43.154%, +27.983%] | -0.0225 | +0.900 | -0.102/+0.036/-0.214 |
| 3 | kelly | 177 | 9 | +0.1581 | +0.1490 | -5.7906% | -73.1489% | [-21.370%, +6.223%] | [-21.233%, +13.136%] | -0.0187 | +0.911 | -0.034/-0.073/-0.091 |

### Primary and secondary paired contrasts (positive favours first policy)
| K | contrast | dlog mean | 95% date CI | 95% game CI | p one-sided | ROI diff | ROI diff 95% date CI | fold dlog 1/2/3 | BH q | Holm p |
|---:|---|---:|---|---|---:|---:|---|---|---:|---:|
| 2 | waves - hedge80 | +0.0441 | [+0.0290, +0.0587] | [+0.0306, +0.0577] | 0.0005 | +18.0382% | [+8.841%, +26.039%] | +0.0539/+0.0347/+0.0326 | 0.0054 | 0.0770 |
| 2 | waves - t0 | +0.0274 | [+0.0192, +0.0371] | [+0.0170, +0.0382] | 0.0005 | +7.3630% | [+3.088%, +11.598%] | +0.0344/+0.0210/+0.0191 | 0.0054 | 0.0770 |
| 2 | hedge80 - t0 | -0.0167 | [-0.0250, -0.0076] | [-0.0257, -0.0083] | 0.9995 | -10.6752% | [-17.207%, -2.603%] | -0.0195/-0.0137/-0.0136 | 0.0081 | 0.1319 |
| 2 | waves - hedge90 | +0.0338 | [+0.0220, +0.0457] | [+0.0223, +0.0457] | 0.0005 | +13.6876% | [+7.187%, +19.614%] | +0.0429/+0.0253/+0.0232 | 0.0054 | 0.0770 |
| 2 | t0 - kelly | -0.0049 | [-0.0158, +0.0049] | [-0.0166, +0.0077] | 0.8281 | -4.2246% | [-13.760%, +3.547%] | +0.0033/-0.0146/-0.0136 | 0.4736 | 1.0000 |
| 2 | hedge80 - kelly | -0.0216 | [-0.0276, -0.0163] | [-0.0277, -0.0154] | 1.0000 | -14.8999% | [-17.374%, -12.736%] | -0.0162/-0.0282/-0.0271 | 0.0054 | 0.0770 |
| 3 | waves - hedge80 | +0.0143 | [-0.0023, +0.0313] | [-0.0057, +0.0297] | 0.0495 | +17.4683% | [-17.287%, +37.120%] | +0.0095/+0.0326/+0.0166 | 0.1908 | 1.0000 |
| 3 | waves - t0 | +0.0055 | [+0.0005, +0.0145] | [-0.0074, +0.0153] | 0.0130 | +0.6572% | [-13.009%, +8.344%] | +0.0046/+0.0039/+0.0075 | 0.0810 | 1.0000 |
| 3 | hedge80 - t0 | -0.0088 | [-0.0259, +0.0083] | [-0.0244, +0.0060] | 0.8266 | -16.8111% | [-49.059%, +23.818%] | -0.0050/-0.0287/-0.0091 | 0.4736 | 1.0000 |
| 3 | waves - hedge90 | +0.0088 | [-0.0007, +0.0196] | [-0.0073, +0.0202] | 0.0365 | +10.7662% | [-7.259%, +19.566%] | +0.0055/+0.0171/+0.0116 | 0.1498 | 1.0000 |
| 3 | t0 - kelly | -0.0005 | [-0.0130, +0.0116] | [-0.0151, +0.0151] | 0.5202 | +4.1729% | [-38.733%, +36.745%] | -0.0052/+0.0245/-0.0002 | 0.9848 | 1.0000 |
| 3 | hedge80 - kelly | -0.0093 | [-0.0191, -0.0013] | [-0.0153, -0.0029] | 0.9945 | -12.6382% | [-23.671%, -4.601%] | -0.0102/-0.0042/-0.0094 | 0.0405 | 0.6957 |

## 4. Price-matched placebo (same ET date, random among 5 nearest full-ticket cost peers)
- K2 matched tickets=657, unmatched=1. Primary contrast actual-minus-placebo dlog=+0.0018 (date CI [-0.0103, +0.0155], p=0.8236). No actual-minus-placebo difference is significant: ticket performance is not distinguishable from cost-matched same-date peers.
- waves: actual-minus-placebo dlog=+0.0059 CI [-0.0118, +0.0256] p=+0.5157; ROI diff=+5.0001% CI [-9.614%, +23.168%] p=+0.5247.
- hedge80: actual-minus-placebo dlog=+0.0041 CI [-0.0101, +0.0230] p=+0.6607; ROI diff=+1.6489% CI [-4.529%, +10.246%] p=+0.6817.
- t0: actual-minus-placebo dlog=+0.0084 CI [-0.0126, +0.0344] p=+0.5057; ROI diff=+6.6886% CI [-8.722%, +25.392%] p=+0.4518.

## 5. Feature discovery and model calibration (strict WF OOS, all cells in BH/Holm)
- **F3 Dec-2026 leg panel** (each ticket leg at its own wave-decision quote; features computed only from quotes at or before that decision): rows=2,735 (K2=1,919, K3=816), dates=18, fold rows={'0': 909, '1': 974, '2': 257, '3': 595}. Models: L2 logistic calibration on logit(Kalshi mid) plus candidate features, fit only on each Design B fold's earlier dates.
| variant | n OOS | dBrier vs mid | dBrier vs close | dLL vs mid | dLL vs close | p dBrier | p dLL |
|---|---:|---:|---:|---:|---:|---:|---:|
| base_calib | 1826 | +0.000139 | +0.000145 | +0.000694 | +0.000710 | 0.1606 | 0.0288 |
| plus_spread | 1826 | +0.000215 | +0.000221 | +0.000699 | +0.000714 | 0.5451 | 0.5392 |
| plus_drift | 1826 | -0.000167 | -0.000161 | +0.000073 | +0.000089 | 0.5539 | 0.9160 |
| plus_spread_chg | 1826 | +0.000177 | +0.000183 | +0.000866 | +0.000882 | 0.1145 | 0.0303 |
| plus_all | 1826 | -0.000001 | +0.000005 | +0.000227 | +0.000243 | 0.9970 | 0.8318 |
- F3 model beats both Brier and log-loss vs Kalshi mid and B1 close: **False**. No candidate improves both metrics; base calibration is worse than mid on Brier (dBrier +0.000139) and on log-loss (dLL +0.000694), and worse than B1 close on both (dBrier +0.000145, dLL +0.000710).
- **Historical WF (fs_parlay_legs real-vig consensus_main/book_contract/book_game_contract; translated_main_fair excluded):** joinable rows=245,896, seasons=['2023-24', '2024-25', '2025-26']. F1 train 2023-24 -> test 2024-25 (n=82,706, games=728); F2 train 2023-24..2024-25 -> test 2025-26 (n=81,890, games=722); 2026-27 fold not available (fs_parquet_legs real-vig seasons end 2025-26; no pre-tip Kalshi/multi-book quote path exists for 2026-27 or earlier ticket-wave replay).
| fold | variant | n | dBrier vs real-vig | dLL vs real-vig | p dBrier | p dLL |
|---|---|---:|---:|---:|---:|---:|
| F1 | base_calib | 82,706 | -0.000014 | -0.000031 | 0.3282 | 0.3505 |
| F1 | plus_H1_book_dispersion | 82,706 | -0.000014 | -0.000031 | 0.3282 | 0.3505 |
| F1 | plus_H2_line_move | 82,706 | +0.000212 | +0.000474 | 0.0003 | 0.0002 |
| F1 | plus_H3_vig_median | 82,706 | -0.000014 | -0.000031 | 0.3282 | 0.3505 |
| F1 | plus_H4_book_count | 82,706 | -0.000014 | -0.000031 | 0.3282 | 0.3505 |
| F1 | plus_all_H1_H4 | 82,706 | +0.000212 | +0.000474 | 0.0003 | 0.0002 |
| F2 | base_calib | 81,890 | -0.000025 | -0.000052 | 0.0605 | 0.0652 |
| F2 | plus_H1_book_dispersion | 81,890 | -0.000025 | -0.000052 | 0.0605 | 0.0652 |
| F2 | plus_H2_line_move | 81,890 | -0.000002 | -0.000005 | 0.9239 | 0.8746 |
| F2 | plus_H3_vig_median | 81,890 | -0.000025 | -0.000052 | 0.0605 | 0.0652 |
| F2 | plus_H4_book_count | 81,890 | -0.000025 | -0.000052 | 0.0605 | 0.0652 |
| F2 | plus_all_H1_H4 | 81,890 | -0.000002 | -0.000005 | 0.9239 | 0.8746 |
- Historical candidates H1 book dispersion, H2 line move, H3 median vig, H4 book count: any candidate beats market on both Brier and log-loss at p<0.05: **False**. H2 line move is significantly worse in F1 (dBrier +0.000212, p=0.0003; dLL +0.000474, p=0.0002) and indistinguishable from zero in F2 (dBrier -0.000002, p=0.9239); H1/H3/H4 match base (F1 dBrier -0.000014/-0.000014/-0.000014) so they add nothing. Base calibration alone is slightly better than real-vig fair but not significant in F1 (p=0.3282) or F2 (p=0.0605).
- **Historical ticket-wave replay:** NOT ESTIMABLE - no pre-tip multi-snapshot Kalshi bid/ask path and no combo quote archive exist for 2023-24..2025-26; marked INCONCLUSIVE, not substituted with synthetic prices.

## 6. Real combo-ticket cohort (kalshi_combo_legs, descriptive secondary only)
- 555 real KXMVECROSSCATEGORY tickets / 17,881 legs: 239 have any quoted leg, 106 have all legs quoted, 77 are fully quoted and settled (ET dates=13), mean legs=31.6 (median 32.0, mean events=14.0, legs/event=+2.76).
- All-hit tickets=0; tickets surviving all games before the final game=2. Real fill rows overlapping the 77-ticket cohort=7 (prices tiny longshots, median +0.0040). Cohort verdict: INCONCLUSIVE (too few tickets/dates, all lost at least one leg, not representative of staged waves).

## 7. Multiplicity, frozen evaluator, guardrails and verdict
- Multiple testing: tests=81, BH q<=0.05 count=25, Holm p<=0.05 count=4, min BH q=0.0054, min Holm p=0.0168. Top cells: HIST_F1_plus_all_H1_H4_dLL est=+0.0005 p=0.0002 q=0.0054; HIST_F1_plus_H2_line_move_dLL est=+0.0005 p=0.0002 q=0.0054; HIST_F1_plus_all_H1_H4_dBrier est=+0.0002 p=0.0003 q=0.0054; HIST_F1_plus_H2_line_move_dBrier est=+0.0002 p=0.0003 q=0.0054; K2_hedge80_ROI est=-0.2672 p=0.0010 q=0.0054; K2_hedge90_ROI est=-0.2237 p=0.0010 q=0.0054; K2_kelly_ROI est=-0.1182 p=0.0010 q=0.0054; K2_waves_minus_hedge80_dlog est=+0.0441 p=0.0010 q=0.0054. Note: the three HIST_F1_plus_H2/H_all cells in the top list are significantly WORSE than the market (positive dBrier/dLL), and the significant policy ROI cells are significantly NEGATIVE; the only significant positive policy cell is the K2 waves-minus-hedge80/hedge90/t0 relative contrast (not absolute ROI).
- Frozen evaluator (canonical K2 OOS leg predictions, p_market=entry ask, p_model=base L2 calibrated model, stake=contract): ran=True rc=0 blind_rc=0 temp_deleted=True; metrics={"brier": 0.14828838188346866, "brier_market": 0.14850916795069338, "brier_model": 0.14828838188346866, "brier_skill_vs_market": 0.0014866830800508435, "ece_10bin": 0.03282884015310704, "hit_rate": 0.3659476117103236, "log_loss": 0.464974339150999, "n": 1298, "p_value_roi_post_fee_le0": 1.0, "roi_post_fee": -0.10219819683595746, "roi_pre_fee": -0.06688930360475395}; blind result={"comparisons": [{"claim_path": "n", "claimed": 1298.0, "claimed_raw": 1298, "diff": 0.0, "metric": "n", "recomputed": 1298, "status": "MATCH", "units": "count"}, {"claim_path": "hit_rate", "claimed": 0.3659476117103236, "claimed_raw": 0.3659476117103236, "diff": 0.0, "metric": "hit_rate", "recomputed": 0.3659476117103236, "status": "MATCH", "units": "fraction"}, {"claim_path": "brier_model", "claimed": 0.14828838188346866, "claimed_raw": 0.14828838188346866, "diff": 0.0, "metric": "brier_model", "recomputed": 0.14828838188346866, "status": "MATCH", "units": "fraction"}, {"claim_path": "brier_market", "claimed": 0.14850916795069338, "claimed_raw": 0.14850916795069338, "diff": 0.0, "metric": "brier_market", "recomputed": 0.14850916795069338, "status": "MATCH", "units": "fraction"}, {"claim_path": "log_loss", "claimed": 0.464974339150999, "claimed_raw": 0.464974339150999, "diff": 0.0, "metric": "log_loss", "recomputed": 0.464974339150999, "status": "MATCH", "units": "fraction"}], "n_recomputed": 1298, "notes": ["split column 'split' has no recognizable train/test labels (labels seen: test)"], "result": "PROMOTE_OK"}.
- Guardrails: translated_main_fair rows used=0; spread<=0.05; exact ceil fee; ET slate dates from America/New_York; Nov 28-29 excluded; same-game products never used for ROI; no maker-ROI claim; no SQLite opened; no bets/API calls; no credentials read; no tracked report overwritten.
- **Verdict detail:** EDGE=False (policy ROI cells passing all EDGE gates: none). DEPLOYABLE_FIX=True: K2 WAVES beats HEDGE_80 on paired dlog(W) with ET-date and game-cluster 95% CI > 0, positive in all 3 OOS folds, and positive dollar-ROI difference; K3 direction agrees but CI includes 0. Every policy has negative fee-adjusted ROI on the evaluated OOS window (positive policy cells: none), so there is no betting edge; K2 OOS has 14 ET dates (<15 gate) because day-of pregame snapshots are missing on 2026-12-14/19/26; no policy has positive fee-adjusted ROI; F3 model fails log-loss/B1-close calibration checks; price-matched placebo shows no significant advantage. Precision of the process result: K2 primary waves-minus-hedge80 dlog=+0.0441 (date CI [+0.0290, +0.0587], p=0.0010, BH q=0.0054, Holm p=0.0770).
- **Limitations:** Historical ticket-wave replay is not estimable: no pre-tip multi-snapshot Kalshi bid/ask path or combo quote archive exists for 2023-24..2025-26; fs_parlay_legs real-vig seasons end 2025-26 (2026-27 unavailable). Dec-2026 snapshot day-of quote coverage is missing on 2026-12-14, 2026-12-19 and 2026-12-26, leaving 14 OOS ET dates for K2 and 9 for K3 (below the 15-date EDGE gate). No executable Kalshi combo RFQ ask is archived; cross-game ticket cost is the sequential real single-leg ask + exact taker fee rollover replication; same-game products are never used for ROI. Real combo-ticket cohort: 555 tickets, 106 with all legs quoted, only 77 fully quoted and settled, all lost at least one leg -> INCONCLUSIVE and descriptive only. K=3 panel has small OOS n=177 over 9 dates; its wave-vs-hedge CIs include 0. F3 leg-level models and all historical candidate features fail to beat Kalshi mid / real-vig consensus fair on both Brier and log-loss.
- **Next branches:** (1) Backfill day-of pregame quotes for 2026-12-14/19/26 and extend the Dec-2026 panel to >=15 OOS ET dates, then re-test the pre-registered K=2 WAVES-HEDGE_80 contrast on the full 15+ date panel. (2) Test a forward paper-tracked staged-wave ticket ladder with real logged quotes and no hedge leg on >=15 new settled ET dates, measuring realized dollar ROI and log-wealth vs T0 entry.
- Artifacts: script `research/freebuff_runs/fbq947_strat_staged_pregame_waves_tail_preserving_hedge.py`, prereg `research/freebuff_runs/fbq947_preregistration.json`, report `research/freebuff_runs/fbq947_strat_staged_pregame_waves_tail_preserving_hedge.md`, metrics `research/freebuff_runs/fbq947_strat_staged_pregame_waves_tail_preserving_hedge.json`, OOS preds kept=True (`research/freebuff_runs/fbq947_strat_staged_pregame_waves_tail_preserving_hedge_preds.csv`). Runtime 25.9 s. No git commit/push.
