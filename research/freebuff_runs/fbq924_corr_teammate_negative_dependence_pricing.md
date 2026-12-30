# FBQ-924: Teammate negative dependence (PTS-PTS, REB-REB, AST-AST) pricing

## Verdict

**NO EDGE.** EDGE=False; DEPLOYABLE_FIX=False; calibration_win=False. Confidence: moderate.

**Strongest counterargument first:** Books/Kalshi may already discount teammate pairs, and there is no logged standalone 2-leg NBA teammate same-stat joint ask in the local RFQ/combo stores, so there is no executable joint ask to price or realize a fee-adjusted ROI; teammate same-stat outcomes also share game pace/minutes (positive common shock) that can offset usage-share cannibalization, so negative dependence is not guaranteed.

## What was tested
- Teammate same-stat pairs (two different players, same team/game, same PTS/REB/AST stat) using main-line props; primary cell both overs (YES+YES), plus NO+NO and mixed-side diagnostics.
- Historical: NBA box 2023-24..2025-26 joined to real-vig consensus_main from `data/odds_hist.db` (>=2 books, latest per-book snapshot, proportional devig, median across books, non-integer lines); expanding walk-forward F1 train 2023-24 -> test 2024-25, F2 train 2023-24+2024-25 -> test 2025-26; zero game overlap.
- Dec-2026 Kalshi F3: full `quote_time_log` NBA KXNBAPTS/KXNBAREB/KXNBAAST + `results.jsonl` settled outcomes, nearest pregame T-60 snapshot, spread<=0.05, main line per player-stat; train 2026-12-03..12-10, test 2026-12-11..latest settled ET date (zero game overlap); auxiliary real-vig B1 close from `sharp_event_odds.parquet`.
- Dependence model: Gaussian copula with rho fitted by Bernoulli 2x2 joint MLE on train pairs given market marginals (per stat), applied OOS to market marginals; compared to independent marginal product (dependence null/B1 close), never used as an SGP baseline; price-matched cross-team placebo per cell; BH/Holm over all tests.
- Feature discovery: 8 new strictly-prior candidate variables from local box/schedule/athletes tables, WF OOS.

## Data coverage and guardrails
- Box history rows=89,048; seasons={'2023-24': 26309, '2024-25': 26231, '2025-26': 26565, '2026-27': 9943}.
- odds_hist.db read-only: latest book rows=350,635; 2+ book consensus rows=68,148; matched box rows=65,756; main-line legs=50,784; pair rows=153,554 (games=1279, ET dates=466); by stat={'ast': 37546, 'pts': 58880, 'reb': 57128}; by season={'2023-24': 48768, '2024-25': 54392, '2025-26': 50394}.
- F3 full coverage: quote_time_log pregame distinct tickers=77,338 over 28 ET dates; matched settled tickers=33,724 over 22 ET dates; full F3 coverage gate=True. NBA prop valid main-line legs=4,702 across 19 ET dates; pairs=12,524; train=3,529 rows/7 dates, test=8,995 rows/12 dates (game overlap=0). F3 test dates=['2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26', '2026-12-27']; test date gate (>=15)=False.
- Guardrails: translated_main_fair rows=0; no synthetic-ask ROI claim; no maker ROI claim; no bets/RFQs/APIs; no secrets; odds_hist opened `?mode=ro`; all UTC timestamps converted to America/New_York ET slate dates; Nov 28-29 excluded; no naive-product SGP baseline; no nth-root smear; no DB writes.

## Historical teammate same-stat dependence by season (real-vig consensus)
| Season | Stat | Pairs | Games | Dates | Obs joint | Product | Ratio of sums | 95% CI ratio (game) | 95% CI ratio (date) | p (conservative) | Mean lift pp |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| 2023-24 | pts | 18,809 | 400 | 144 | 0.2272 | 0.2494 | 0.9110 | [0.8663, 0.9563] | [0.8662, 0.9597] | 0.0060 | -2.220 |
| 2023-24 | reb | 19,425 | 400 | 144 | 0.2122 | 0.2483 | 0.8545 | [0.8045, 0.8985] | [0.8090, 0.9008] | 0.0020 | -3.613 |
| 2023-24 | ast | 10,534 | 400 | 144 | 0.2314 | 0.2435 | 0.9504 | [0.8907, 1.0158] | [0.8943, 1.0153] | 0.1457 | -1.208 |
| 2024-25 | pts | 20,313 | 441 | 162 | 0.2245 | 0.2494 | 0.9002 | [0.8596, 0.9412] | [0.8570, 0.9439] | 0.0020 | -2.488 |
| 2024-25 | reb | 19,534 | 441 | 161 | 0.2274 | 0.2453 | 0.9271 | [0.8860, 0.9774] | [0.8777, 0.9689] | 0.0020 | -1.787 |
| 2024-25 | ast | 14,545 | 439 | 161 | 0.2182 | 0.2442 | 0.8936 | [0.8448, 0.9417] | [0.8507, 0.9406] | 0.0020 | -2.599 |
| 2025-26 | pts | 19,758 | 435 | 160 | 0.2257 | 0.2494 | 0.9051 | [0.8644, 0.9492] | [0.8606, 0.9510] | 0.0020 | -2.367 |
| 2025-26 | reb | 18,169 | 436 | 160 | 0.2249 | 0.2438 | 0.9225 | [0.8727, 0.9757] | [0.8754, 0.9628] | 0.0060 | -1.890 |
| 2025-26 | ast | 12,467 | 436 | 160 | 0.2248 | 0.2448 | 0.9183 | [0.8645, 0.9774] | [0.8605, 0.9773] | 0.0180 | -2.000 |

## Historical walk-forward OOS (F1/F2)
| Fold | Cell | n | Games | Dates | Obs joint | Product | Ratio | 95% CI (game) | p_game | Placebo ratio | Placebo p | Brier ind | Brier dep | LL ind | LL dep | dLL dep-ind CI | dLL p |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| F1 | pts | 20,313 | 441 | 162 | 0.2245 | 0.2494 | 0.9002 | [0.8609, 0.9413] | 0.0020 | 0.9275 | 0.0100 | 0.17439 | 0.17404 | 0.53335 | 0.53239 | [-0.00145, -0.00047] | 0.0020 |
| F1 | reb | 19,534 | 441 | 161 | 0.2274 | 0.2453 | 0.9271 | [0.8850, 0.9765] | 0.0020 | 0.9577 | 0.0100 | 0.17445 | 0.17431 | 0.53264 | 0.53226 | [-0.00063, -0.00008] | 0.0100 |
| F1 | ast | 14,545 | 439 | 161 | 0.2182 | 0.2442 | 0.8936 | [0.8447, 0.9397] | 0.0020 | 0.9415 | 0.0033 | 0.16960 | 0.16936 | 0.52166 | 0.52101 | [-0.00101, -0.00032] | 0.0020 |
| F1 | OVERALL | 54,392 | 442 | 162 | 0.2239 | 0.2465 | 0.9081 | [0.8805, 0.9346] | 0.0020 | 0.9426 | 0.0033 | 0.17313 | 0.17289 | 0.52997 | 0.52930 | [-0.00091, -0.00043] | 0.0020 |
| F2 | pts | 19,758 | 435 | 160 | 0.2257 | 0.2494 | 0.9051 | [0.8584, 0.9512] | 0.0020 | 0.9576 | 0.0033 | 0.17537 | 0.17502 | 0.53566 | 0.53474 | [-0.00139, -0.00035] | 0.0020 |
| F2 | reb | 18,169 | 436 | 160 | 0.2249 | 0.2438 | 0.9225 | [0.8732, 0.9699] | 0.0060 | 0.9396 | 0.1429 | 0.17340 | 0.17321 | 0.53038 | 0.52986 | [-0.00095, -0.00013] | 0.0100 |
| F2 | ast | 12,467 | 436 | 160 | 0.2248 | 0.2448 | 0.9183 | [0.8640, 0.9805] | 0.0100 | 0.9472 | 0.0631 | 0.17288 | 0.17263 | 0.52889 | 0.52821 | [-0.00129, -0.00003] | 0.0220 |
| F2 | OVERALL | 50,394 | 437 | 160 | 0.2252 | 0.2462 | 0.9145 | [0.8864, 0.9450] | 0.0020 | 0.9488 | 0.0033 | 0.17404 | 0.17378 | 0.53208 | 0.53137 | [-0.00102, -0.00038] | 0.0020 |

### Historical side structures (OO primary; NN / mixed secondary)
| Fold | Side | n | Obs joint | Product | Ratio | 95% CI (game) | p_game |
|---|---|---:|---:|---:|---:|---|---:|
| F1 | OO | 54,392 | 0.2239 | 0.2465 | 0.9081 | [0.8813, 0.9339] | 0.0020 |
| F1 | NN | 54,392 | 0.2595 | 0.2535 | 1.0236 | [0.9954, 1.0511] | 0.1417 |
| F1 | ON | 54,392 | 0.2572 | 0.2496 | 1.0304 | [1.0062, 1.0526] | 0.0140 |
| F1 | NO | 54,392 | 0.2595 | 0.2504 | 1.0363 | [1.0129, 1.0581] | 0.0020 |
| F2 | OO | 50,394 | 0.2252 | 0.2462 | 0.9145 | [0.8857, 0.9436] | 0.0020 |
| F2 | NN | 50,394 | 0.2623 | 0.2538 | 1.0334 | [1.0028, 1.0649] | 0.0339 |
| F2 | ON | 50,394 | 0.2573 | 0.2499 | 1.0294 | [1.0043, 1.0519] | 0.0299 |
| F2 | NO | 50,394 | 0.2552 | 0.2500 | 1.0209 | [0.9969, 1.0439] | 0.0898 |

## Dec-2026 Kalshi F3
- Fitted dependence rho (train Dec 3-10): {"pts": -0.0416, "reb": -0.0226, "ast": -0.0229, "pooled": -0.03}
- Train overall ratio=1.0474324105312252; test overall ratio=0.9385771292780141 (game CI [0.8799575005726977, 0.9943934488254809], p=0.033932135728542916); test Brier ind=0.11040209763048917 dep=0.1103271888834615, LL ind=0.3612205751360233 dep=0.3609034677761067.

| Cell | n | Games | Dates | Obs joint | Mid product | Ratio | 95% CI (game) | p_game | Placebo ratio | Placebo p | Brier ind | Brier dep | LL ind | LL dep |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| F3 test pts | 3,403 | 96 | 12 | 0.1690 | 0.1856 | 0.9104 | [0.8366, 1.0034] | 0.0659 | 0.9280 | 0.6213 | 0.11282 | 0.11268 | 0.37182 | 0.37124 |
| F3 test reb | 3,186 | 96 | 12 | 0.1896 | 0.1985 | 0.9550 | [0.8388, 1.0675] | 0.4571 | 0.9213 | 0.2492 | 0.13178 | 0.13174 | 0.41590 | 0.41575 |
| F3 test ast | 2,406 | 96 | 12 | 0.1172 | 0.1216 | 0.9638 | [0.8277, 1.1075] | 0.5649 | 1.0154 | 0.3023 | 0.07867 | 0.07865 | 0.27383 | 0.27366 |
| F3 test OVERALL | 8,995 | 96 | 12 | 0.1624 | 0.1731 | 0.9386 | [0.8800, 0.9944] | 0.0339 | 0.9424 | 0.8472 | 0.11040 | 0.11033 | 0.36122 | 0.36090 |

### F3 side structures
| Side | n | Obs joint | Product | Ratio | 95% CI (game) | p_game | Brier ind | Brier dep |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| OO | 8,995 | 0.1624 | 0.1731 | 0.9386 | [0.8800, 0.9970] | 0.0379 | 0.11040 | 0.11033 |
| NN | 8,995 | 0.3584 | 0.3452 | 1.0384 | [0.9898, 1.0848] | 0.1457 | 0.17579 | 0.17587 |
| ON | 8,995 | 0.2394 | 0.2438 | 0.9817 | [0.9412, 1.0286] | 0.4212 | 0.14451 | 0.14454 |
| NO | 8,995 | 0.2398 | 0.2379 | 1.0078 | [0.9546, 1.0611] | 0.7764 | 0.14617 | 0.14614 |

## Marginal bias vs dependence decomposition (important interpretation)
| Sample | n | Obs single A | Market pA | Obs single B | Market pB | Obs joint | Market product | Ratio vs market product | Obs marginal product | Ratio vs obs marginal product |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Hist F1 test | 54,392 | 0.4810 | 0.4961 | 0.4833 | 0.4969 | 0.2239 | 0.2465 | 0.9081 | 0.2325 | 0.9629 |
| Hist F2 test | 50,394 | 0.4825 | 0.4962 | 0.4804 | 0.4962 | 0.2252 | 0.2462 | 0.9145 | 0.2318 | 0.9715 |
| F3 train | 3,529 | 0.4474 | 0.4322 | 0.4157 | 0.4148 | 0.1887 | 0.1802 | 1.0474 | 0.1860 | 1.0146 |
| F3 test | 8,995 | 0.4018 | 0.4169 | 0.4022 | 0.4110 | 0.1624 | 0.1731 | 0.9386 | 0.1616 | 1.0051 |

- Interpretation: the ratio-vs-market-product deficit is a mix of (a) slight book/Kalshi over-prediction of the two single overs (market pA/pB above realized single rates) and (b) weak residual teammate dependence; the ratio vs the product of observed single rates isolates (b). Fitted copula rho is negative but modest, and the copula model still over-predicts the joint relative to observed joint in these test samples; F3 train-to-test rho is unstable.

## Logged RFQ / combo joint-ask audit
- `data/real_kalshi_combos.jsonl`: rows=2492, sources={'legs_file': 94, 'legs': 1270}, unique legs_file lists=91 (checked=94, missing=0); records with >=1 target NBA PTS/REB/AST prop leg=689, >=2 target prop legs=652, >=2 same-stat target prop legs=596.
- `real_kalshi_combos` 2-leg combos total=6; 2-leg target NBA prop combos=0; 2-leg same-stat=0; 2-leg same-team same-stat=0. Multi-leg records can contain teammate same-stat leg pairs (4,819 pairs across 525 records) but carry no ticket-level 2-leg joint ask.
- `kalshi_combo_legs.parquet`: total combos=555, exact 2-total-leg combos=3 ({"('NHL',)": 2, "('NCAAB',)": 1}), NBA combos=418, NBA combos with >=2 target prop legs=300, teammate same-stat leg pairs=2,296 across 240 NBA combos; joint ask column=False (ask-like columns=['side_ask']).
- `kalshi_pregame_snapshots.parquet` NBA series=['KXNBA3PT', 'KXNBAAST', 'KXNBAGAME', 'KXNBAPTS', 'KXNBAREB', 'KXNBASPREAD', 'KXNBATOTAL']; combo/parlay/SGP series count=0.
- No logged standalone 2-leg NBA teammate same-stat joint ask exists; no nth-root smear; RFQ joint-ask pricing comparison is INCONCLUSIVE.

## Overpricing and fee-adjusted EV diagnostics (F3 test, hypothetical independent leg-ask product)
- Pairs=8,995 / 96 games / 12 ET dates; mean overpricing (ask1*ask2 - dep fair)=0.95 cents (median 0.86c); dependence component (mid product - dep fair)=0.28c; leg-vig component (ask product - mid product)=0.67c.
- Hypothetical fee-adjusted EV in dollars per $1 contract: YES at ask_prod mean=-0.0233 (median=-0.0198); fade/NO at 1-ask_prod mean=-0.0042 (median=-0.0042); two YES singles mean=-0.0523; two NO singles mean=-0.0519.
- Dep fair below mid product on 100.0% of pairs; hypothetical fade EV>0 on 14.9%.
- Cluster tests (descriptive only): fade mean=-0.004231541829165004, CI=[-0.004693935896086458, -0.003833086563392401], p=0.001996007984031936; YES mean=-0.02325706295126857, CI=[-0.023864356137417622, -0.022432574936560576], p=0.001996007984031936.
- hypothetical independent leg-ask product is NOT a real combo quote and not an SGP baseline; diagnostic shape only, no ROI/EDGE claim.

## Auxiliary B1 close real-vig baseline (sharp_event_odds.parquet)
- B1 close consensus rows=4543, main legs=3259, ET dates=['2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-19', '2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26'], players=271.
- F3 test pairs matched on both legs to B1 close: 5932 pairs / 69 games / 8 ET dates.

| Model/baseline | Brier | Log loss |
|---|---:|---:|
| Copula dep (Kalshi mid marginals) | 0.11346 | 0.37055 |
| Kalshi mid independent product | 0.11355 | 0.37089 |
| B1 close independent product | 0.14692 | 0.47298 |
| B1 close with fitted rho | 0.14620 | 0.47107 |

## Feature discovery (8 strictly-prior candidates, WF OOS)
| Feature | F1 coef | F1 delta Brier | F1 p | F1 BH q | F2 coef | F2 delta Brier | F2 p | F2 BH q |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| pair_min_sum | -0.0256 | -0.000046 | 0.0978 | 0.1372 | -0.0022 | -0.000004 | 0.0579 | 0.0951 |
| pair_usage_conc | -0.0317 | -0.000057 | 0.0978 | 0.1372 | -0.0071 | -0.000016 | 0.0379 | 0.0661 |
| pair_min_vol_sum | -0.0061 | 0.000012 | 0.0619 | 0.1002 | -0.0214 | 0.000055 | 0.0259 | 0.0553 |
| pair_pts_luck_sum | 0.0354 | -0.000025 | 0.5170 | 0.5772 | 0.0186 | -0.000025 | 0.2655 | 0.3318 |
| pair_tpm_share_sum | -0.0211 | 0.000009 | 0.7525 | 0.7867 | -0.0189 | 0.000041 | 0.0459 | 0.0776 |
| pair_rest_b2b | -0.0190 | 0.000005 | 0.8403 | 0.8472 | -0.0176 | 0.000009 | 0.6367 | 0.6908 |
| pair_same_pos | 0.0002 | -0.000000 | 0.0259 | 0.0553 | -0.0118 | 0.000014 | 0.0659 | 0.1024 |
| pair_line_sum | -0.1082 | -0.000020 | 0.7804 | 0.8013 | -0.0759 | -0.000092 | 0.0259 | 0.0553 |

Candidate definitions: `pair_min_sum`: prior-10-game mean minutes of both teammates summed (rotation/role workload); `pair_usage_conc`: (pts_m10_a + pts_m10_b) / team_total_prior10 (combined teammate scoring share); `pair_min_vol_sum`: prior-10-game minutes CV of both teammates summed (rotation volatility); `pair_pts_luck_sum`: last-game-minus-prior-10-mean points for both teammates summed (hidden luck / mean reversion); `pair_tpm_share_sum`: prior-10 mean share of points from threes (3*tpm_m10/pts_m10) summed (shot-diet geometry); `pair_rest_b2b`: team is on a back-to-back (schedule/fatigue); `pair_same_pos`: both teammates share primary position group (physicality/role); `pair_line_sum`: sum of the two pregame market prop thresholds (market microstructure).

## Multiplicity and gates
- Total ledger tests=115, with clustering p=115; BH q<=0.05=51; Holm p<=0.05=0; min BH q=0.007404553225806452; min Holm p=0.22954115.

| Family | n | with p | BH sig | Holm sig | min BH q | min Holm p |
|---|---:|---:|---:|---:|---:|---:|
| dual_baseline | 4 | 4 | 2 | 0 | 0.0074 | 0.2295 |
| f3_ratio | 4 | 4 | 0 | 0 | 0.0619 | 1.0000 |
| f3_ratio_model_brier | 4 | 4 | 0 | 0 | 0.0619 | 1.0000 |
| f3_ratio_model_ll | 4 | 4 | 0 | 0 | 0.0661 | 1.0000 |
| f3_side_ratio | 4 | 4 | 0 | 0 | 0.0661 | 1.0000 |
| f3_side_ratio_model_brier | 4 | 4 | 1 | 0 | 0.0172 | 0.4790 |
| f3_side_ratio_model_ll | 4 | 4 | 0 | 0 | 0.0619 | 1.0000 |
| feature_discovery | 16 | 16 | 0 | 0 | 0.0553 | 1.0000 |
| price_matched_placebo | 12 | 12 | 6 | 0 | 0.0109 | 0.2791 |
| pricing_diagnostic | 2 | 2 | 2 | 0 | 0.0074 | 0.2295 |
| season_ratio | 9 | 9 | 8 | 0 | 0.0074 | 0.2295 |
| side_ratio | 8 | 8 | 4 | 0 | 0.0074 | 0.2295 |
| side_ratio_model_brier | 8 | 8 | 3 | 0 | 0.0074 | 0.2295 |
| side_ratio_model_ll | 8 | 8 | 3 | 0 | 0.0074 | 0.2295 |
| wf_ratio | 8 | 8 | 8 | 0 | 0.0074 | 0.2295 |
| wf_ratio_model_brier | 8 | 8 | 6 | 0 | 0.0074 | 0.2295 |
| wf_ratio_model_ll | 8 | 8 | 8 | 0 | 0.0074 | 0.2295 |

- `EDGE`: False
- `DEPLOYABLE_FIX`: False
- `calibration_win`: False
- `f3_full_coverage_gate`: True
- `f3_test_et_dates`: 12
- `f3_test_date_gate_min15`: False
- `hist_brier_beats_ind_both_folds`: True
- `hist_ll_beats_ind_both_folds`: True
- `f3_brier_beats_kalshi_mid`: True
- `f3_ll_beats_kalshi_mid`: True
- `f3_model_beats_b1_close_brier_ll`: True
- `no_real_2leg_joint_ask`: True
- `n_tests`: 115
- `bh_sig`: 51
- `holm_sig`: 0
- `hist_holm_sig_model_vs_ind`: 0

## Verdict rationale and next branches
- Verdict=NO EDGE (EDGE=False; DEPLOYABLE_FIX=False; calibration_win=False).
- Why no EDGE: NO EDGE: no logged standalone 2-leg NBA teammate same-stat joint ask exists (0 two-leg same-stat NBA PTS/REB/AST combos in real_kalshi_combos; 3 exact 2-leg combos total in combo_legs, none NBA), so there is no executable combo ask for fee-adjusted ROI; F3 test has 12 ET dates (<15) and the dependence-model calibration gate is False (historical Brier/LL beats=True/True, F3 vs mid=True/True, vs B1=True, Holm-sig hist model-vs-ind=0).
- Dependence signal is weak after separating single-leg marginal bias: historical WF OOS ratio-vs-market-product F1=0.9080781709479055 and F2=0.9145389232205671, but ratio-vs-observed-marginal-product F1=0.962856265342084 and F2=0.9715494180597302; F3 test ratio-vs-market-product=0.9385771292780141 and ratio-vs-observed-marginal-product=1.0050662110954174 (rho train={'pts': -0.0416, 'reb': -0.0226, 'ast': -0.0229, 'pooled': -0.03}). The copula model improves Brier/LL nominally vs independent market product and vs Kalshi mid/B1, but the gains are small, fail global Holm across 115 tests, F3 fixed-test has only 12 ET dates (<15), and no executable 2-leg joint ask exists in local logs; calibration_win=False.
- Next branches (2):
  1. Capture/acquire genuine 2-leg teammate same-stat RFQ joint quotes (shadow-only, no bets) and compare actual joint asks vs copula dependence fair over a full >=15-date sample; do not infer combo asks from leg-ask products.
  2. Re-run the fade/NO-side singles structure under FBQ-911 canonical rolling-origin Design B (16 target-prop OOS ET dates, 3 folds, global BH/Holm) with exact fees and B1/Kalshi-mid dual baselines, keeping the dependence null explicit.

## Artifacts and runtime
- Script: `/workspace/master-betting/research/freebuff_runs/fbq924_corr_teammate_negative_dependence_pricing.py`
- Metrics: `/workspace/master-betting/research/freebuff_runs/fbq924_corr_teammate_negative_dependence_pricing.json`
- Report: `/workspace/master-betting/research/freebuff_runs/fbq924_corr_teammate_negative_dependence_pricing.md`
- OOS predictions CSV: not written (verdict is not EDGE or DEPLOYABLE FIX).
- Runtime: 69.0s; all new files written inside `research/freebuff_runs/`; no SQLite writes, no bets/RFQs/APIs, no git commit/push.
