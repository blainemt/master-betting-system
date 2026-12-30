# FBQ-940 — Frozen replication audit of NBA three- and four-stat all-under stacks
**Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False; research only). No EDGE on the diagnostic product-of-asks benchmark; executable combo ROI is INCONCLUSIVE because required real combo prices and >=15 OOS dates are missing. Confidence: moderate-high for NO EDGE on the diagnostic product-of-asks benchmark; INCONCLUSIVE on executable real-combo ROI because no real combo quote panel exists and canonical Design B OOS has 14 ET dates (<15).
Generated: 2026-12-29T16:47:22.516747+00:00. Study `FBQ-940`. Preregistered primary tests: `Q12_PRT3_UUU` (pts+reb+tpm under) and `Q18_PRAT4_UUUU` (pts+reb+ast+tpm under), one stack per player-game.
## 1. Strongest counterargument first
- **Product-of-asks is not a combo price.** A same-game all-under stack is one correlated bet; its executable price is a real combo/RFQ ask that already prices shared minutes, usage and role shocks. Multiplying single-leg asks is a dependence diagnostic only. Local logged combo records `data/real_kalshi_combos.jsonl` contain 2492 records, 1270 with a legs list and 857 same-player multi-leg NBA prop groups, but none is a synchronized quote panel for these frozen 3/4-stat under stacks. So no real-price fee-adjusted ROI can pass the EDGE gate.
- **The market may already price the correlation, and real combo pricing is unavailable.** On F3 the frozen historical log-lift model beats the product-of-leg-mid baseline on Brier/log-loss, but it does not beat the B1 real-vig consensus close on the small matched subset, the canonical Design B test window has only 14 ET dates (<15 gate), and no real all-under combo quote exists. A residual dependence signal on single-leg mid products is therefore not evidence of executable edge.
- **F3 is short and F3-only for real asks.** Historical folds use real-vig consensus quotes and confirm dependence, not execution. F3 covers Dec-2026 only and the canonical Design B folds are few dates.
- **Q12 diagnostic:** n=668, dates=14, games=103; joint=0.226 vs mean product-mid 0.1383, mean product-ask 0.1455; lift=1.635 (date CI [1.513,1.780], game CI [1.433,1.840]); product-of-asks diagnostic ROI h=1 +42.99%, h=.834 +69.38%; break-even h=1.554 (fee 1.451); Brier mid 0.1657 vs model 0.1591.
- **Q18 diagnostic:** n=387, dates=14, games=102; joint=0.168 vs mean product-mid 0.0802, mean product-ask 0.0854; lift=2.093 (date CI [1.652,2.452], game CI [1.605,2.615]); product-of-asks diagnostic ROI h=1 +73.60%, h=.834 +104.15%; break-even h=1.968 (fee 1.809); Brier mid 0.1365 vs model 0.1281.

## 2. Data, coverage and guardrails
- **F3 Dec-2026 (real Kalshi asks):** quote_time_log files=602, pregame rows=3,452,204, unique legs=79,316, ET dates=28; results.jsonl finalized keys=33,913 (rows=34,399). F3 NBA prop leg snapshots=42,918, tickers=6,287, dates=18 (2026-12-03..2026-12-26); Nov 28-29 rows=0; coverage gate 15+ dates and 23k+ legs=True.
- **Synchronized quotes & dedupe:** every stack requires all legs from the same pregame snapshot with spread <= 0.05 and chosen-side ask in [0.20, 0.80]; one stack per player-game. Dup rows removed Q12=0, Q18=0; box date == ET slate date Q12=1.0000, Q18=1.0000; DNP excluded Q12=2, Q18=2.
- **Historical NBA panel:** `fbq795_work/hist_panel.parquet` real-vig consensus_main only (translated_main_fair=0); seasons ['2023-24', '2024-25', '2025-26']; no SQLite opened. Split is chronological season-by-season with zero game overlap; F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26.
- **F3 folds:** canonical FBQ-911 Design B rolling-origin folds; each ET date is OOS once; c refit only on each fold's earlier training dates, plus a frozen historical-c model for model comparison. Holdout Dec 27+ never read; Nov 28-29 excluded.
- **Guardrails:** no bets/orders/APIs; no SQLite opened; exact ceil taker fee ceil(0.07*p*(1-p)*100)/100; no maker-priced ROI/EDGE claim; product-of-asks results explicitly diagnostic.

## 3. Historical NBA walk-forward dependence (real-vig consensus; no real asks)
| variant | fold | n | dates | games | train/test gid overlap | joint | mean p_ind | lift | lift CI (date) | p_lift | Brier ind | Brier dep | delta Brier | c |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| Q12_PRT3_UUU | test_2024-25 | 5777 | 160 | 433 | 0 | 0.235 | 0.1314 | 1.790 | [1.713,1.865] | 0.0005 | 0.1895 | 0.1792 | +0.0103 | 0.820 |
| Q12_PRT3_UUU | test_2025-26 | 5393 | 159 | 425 | 0 | 0.243 | 0.1307 | 1.857 | [1.776,1.940] | 0.0005 | 0.1950 | 0.1823 | +0.0127 | 0.767 |
| Q18_PRAT4_UUUU | test_2024-25 | 5655 | 160 | 433 | 0 | 0.143 | 0.0663 | 2.149 | [2.022,2.275] | 0.0005 | 0.1275 | 0.1220 | +0.0056 | 0.933 |
| Q18_PRAT4_UUUU | test_2025-26 | 5083 | 159 | 425 | 0 | 0.152 | 0.0658 | 2.311 | [2.170,2.457] | 0.0005 | 0.1356 | 0.1280 | +0.0076 | 0.893 |
| Q11_PRT3_OOO | test_2024-25 | 5777 | 160 | 433 | 0 | 0.188 | 0.1187 | 1.583 | [1.500,1.667] | 0.0005 | 0.1561 | 0.1512 | +0.0049 | 0.552 |
| Q11_PRT3_OOO | test_2025-26 | 5393 | 159 | 425 | 0 | 0.190 | 0.1195 | 1.591 | [1.510,1.671] | 0.0005 | 0.1578 | 0.1527 | +0.0051 | 0.549 |
| Q17_PRAT4_OOOO | test_2024-25 | 5655 | 160 | 433 | 0 | 0.100 | 0.0588 | 1.704 | [1.572,1.838] | 0.0005 | 0.0915 | 0.0898 | +0.0017 | 0.646 |
| Q17_PRAT4_OOOO | test_2025-26 | 5083 | 159 | 425 | 0 | 0.103 | 0.0593 | 1.730 | [1.586,1.878] | 0.0005 | 0.0937 | 0.0918 | +0.0019 | 0.613 |

## 4. F3 Dec-2026 synchronized OOS results (real Kalshi asks; product-of-asks diagnostic only)
| variant | n | dates | games | joint | mean p_ind | mean prod ask | lift | lift CI date | lift CI game | p_lift | ROI h=1 diag | ROI h=.834 diag | break-even h (fee) | Brier mid | Brier model | logloss mid | logloss model | Brier close mid | Brier B1 |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Q12_PRT3_UUU | 668 | 14 | 103 | 0.226 | 0.1383 | 0.1455 | 1.635 | [1.513,1.780] | [1.433,1.840] | 0.0005 | +42.99% | +69.38% | 1.451 | 0.1657 | 0.1591 | 0.5242 | 0.4928 | 0.1653 | 0.1533 |
| Q18_PRAT4_UUUU | 387 | 14 | 102 | 0.168 | 0.0802 | 0.0854 | 2.093 | [1.652,2.452] | [1.605,2.615] | 0.0005 | +73.60% | +104.15% | 1.809 | 0.1365 | 0.1281 | 0.4621 | 0.4172 | 0.1365 | nan |
| Q11_PRT3_OOO | 689 | 14 | 103 | 0.142 | 0.0976 | 0.1034 | 1.457 | [1.181,1.755] | [1.192,1.746] | 0.0010 | +23.89% | +46.45% | 1.255 | 0.1140 | 0.1130 | 0.3922 | 0.3811 | 0.1540 | 0.0701 |
| Q17_PRAT4_OOOO | 417 | 14 | 103 | 0.072 | 0.0398 | 0.0431 | 1.806 | [1.231,2.438] | [1.211,2.454] | 0.0020 | +34.93% | +55.91% | 1.422 | 0.0655 | 0.0653 | 0.2660 | 0.2543 | 0.0788 | nan |

- `ROI h=1` and `h=.834` are dependence diagnostics on the product of single-leg asks with exact ceil taker fee (h=1 independence product, h=.834 conservative RFQ retention stress). They are not executable combo ROI.
- Close-mid and B1 consensus close coverage is partial; n_close / n_b1 per variant: Q12_PRT3_UUU: 668/24, Q18_PRAT4_UUUU: 387/6, Q11_PRT3_OOO: 689/24, Q17_PRAT4_OOOO: 417/6. B1 requires all legs matched to a real-vig book consensus close (sharp books cover only Dec 16-27), so B1 is partial and the model does not beat B1 on the small matched subset. Box actuals matched official settlement for 774/774 pts, 773/774 reb (1 discrepancy), 774/774 tpm on Q12 and similarly ~99.6% on Q18; outcomes use official results.jsonl settlement.

### Leave-one-ET-date-out (F3 primary variants)
| variant | dates | min lift | max lift | min ROI h=1 diag | max ROI h=1 diag | dates with positive ROI |
|---|---:|---:|---:|---:|---:|---:|
| Q12_PRT3_UUU | 14 | 1.587 | 1.654 | +38.75% | +44.58% | 14/14 |
| Q18_PRAT4_UUUU | 14 | 1.997 | 2.190 | +65.62% | +81.56% | 14/14 |

### Price-matched placebo (same prices; outcomes redrawn as Bernoulli(p_ind); 1000 draws, diagnostic)
| variant | observed ROI h=1 diag | placebo mean | placebo p95 | p(placebo >= observed) |
|---|---:|---:|---:|---:|
| Q12_PRT3_UUU | +42.99% | -12.81% | +0.37% | 0.0010 |
| Q18_PRAT4_UUUU | +73.60% | -17.49% | +6.83% | 0.0010 |

## 5. Model vs market baseline (EDGE gate requires beating B1_market_close and Kalshi mid)
| variant | Brier mid | Brier model frozen | Brier model fold-refit | logloss mid | logloss model frozen | delta Brier (mid-model) | delta logloss (mid-model) | beats mid Brier? | beats mid logloss? | B1 coverage | beats B1? |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|
| Q12_PRT3_UUU | 0.1657 | 0.1591 | 0.1595 | 0.5242 | 0.4928 | +0.0065 | +0.0314 | True | True | 24/668 | False/False |
| Q18_PRAT4_UUUU | 0.1365 | 0.1281 | 0.1312 | 0.4621 | 0.4172 | +0.0084 | +0.0449 | True | True | 6/387 | False/False |
| Q11_PRT3_OOO | 0.1140 | 0.1130 | 0.1167 | 0.3922 | 0.3811 | +0.0010 | +0.0111 | None | None | 24/689 | None/None |
| Q17_PRAT4_OOOO | 0.0655 | 0.0653 | 0.0682 | 0.2660 | 0.2543 | +0.0003 | +0.0117 | None | None | 6/417 | None/None |

## 6. NFL frozen transfer (same-player reception + receiving-yard UNDER; real-vig consensus only)
No Dec-2026 real Kalshi NFL reception/receiving-yard quote series or settlements exist in `quote_time_log` or `results.jsonl` (only KXNFLSPREAD/TOTAL/GAME), so F3 NFL execution is INCONCLUSIVE. Historical transfer uses modal consensus lines and chronological seasons:
| variant | fold | n train | n test | dates | games | joint | mean p_ind | lift | lift CI date | p_lift | Brier ind | Brier dep | delta Brier | c |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| NFL_RECYDS_REC_UU | test_2024-25 | 1883 | 2116 | 49 | 190 | 0.405 | 0.2523 | 1.605 | [1.511,1.698] | 0.0005 | 0.2626 | 0.2396 | +0.0230 | 0.625 |
| NFL_RECYDS_REC_UU | test_2025-26 | 3999 | 2355 | 48 | 195 | 0.431 | 0.2545 | 1.695 | [1.602,1.775] | 0.0005 | 0.2747 | 0.2443 | +0.0304 | 0.669 |

- Frozen NBA c (0.708) applied without retune to NFL 2025-26: n=2355, joint=0.431 vs mean p_ind 0.2545, lift=1.695 (game CI [1.609,1.778]); Brier ind 0.2747 vs dep 0.2437.

## 7. Feature discovery (local PBP candidates, strict WF OOS, included in BH/Holm)
| candidate | n | dates | games | Brier base | Brier new | delta Brier | CI date | p_delta |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| prior_minutes_box | 110 | 2 | 13 | 0.1281 | 0.1290 | -0.0009 | [-0.0056,+0.0037] | 0.7641 |
| prior_usage_proxy_per_min | 110 | 2 | 13 | 0.1281 | 0.1314 | -0.0033 | [-0.0057,-0.0009] | 1.0000 |
| prior_q1_share | 110 | 2 | 13 | 0.1281 | 0.1291 | -0.0010 | [-0.0098,+0.0079] | 0.7426 |

- Candidates come from `research/feature_mart/pbp/nba_player_box.parquet` (prior-game rolling minutes, usage proxy and Q1 minute share, strictly earlier dates only). PBP coverage is Dec 20-26 2026 only, so training rows before each test date are small; these tests are underpowered and no feature is promoted.

## 8. Real logged combo prices, break-even markup and multiple testing
- Logged combo scan: 2492 records, 1270 with leg lists, 857 same-player multi-leg NBA prop groups (by leg count {'2': 629, '3': 174, '4': 54}; Q12-market superset 23, Q18-market superset 3). Ticket-level logged combo price / product of all leg yes asks: n=281, median 2.1297835426080898 (longshot-ticket tail makes mean/p90 unstable; same-player-only full tickets n=0). All logged combo legs are YES/over legs, and no synchronized 3/4-stat all-under Q12/Q18 quote panel matches these frozen stacks.
- Break-even retention h* (combo price / product-of-leg-asks; no fee / with fee) for primary F3 stacks: Q12 h*=1.554 / 1.451 (break-even premium over product 55.4% / 45.1%); Q18 h*=1.968 / 1.809 (break-even premium over product 96.8% / 80.9%). An h* above 1 means the diagnostic product benchmark is already below break-even, i.e. the market could charge up to that multiple of the independence product and the stack would still break even on average. This is not evidence that any real combo quote offers such a price.
- Multiple testing ledger: 43 rows (43 formal/calibration/feature rows); global BH q<=0.05: 34; Holm<=0.05: 30; lift tests 14 (BH sig 14); ROI diagnostic tests 8 (BH sig 7); feature rows 3 (BH sig 0). Lift significance does not imply executable combo ROI.
- Frozen evaluator logging: 2 rows; details `research/freebuff_runs/fbq940_work/evals/`.

## 9. Gate, verdict and next branches
- **Verdict: INCONCLUSIVE.** Executable combo ROI cannot be tested: no real same-game all-under 3/4-stat combo/RFQ quote panel exists (all 23 Q12-market and 3 Q18-market logged same-player groups use YES/over legs), and the canonical Design B OOS window has only 14 ET dates (<15 gate). Product-of-asks is a diagnostic benchmark, not an executable price: on that diagnostic the frozen stacks show lift and positive fee-adjusted ROI, but this is NOT an executable edge claim. The model beats Kalshi product-of-mid on Brier/log-loss but does not beat B1_market_close on the partial matched subset, and Dec-2026 NFL real asks do not exist. Diagnostic verdict on the single-leg product benchmark: NO EDGE.
- Gate checks Q12: n_ge_50=True, dates_ge_15=False, roi_h1_diag_gt0=True, roi_h1_ci_game_lower_gt0=True, roi_h1_ci_date_lower_gt0=True, bh_q_le_005_lift=True, holm_le_005_lift=True, bh_q_le_005_roi_diag=True, holm_le_005_roi_diag=True, model_beats_kalshi_mid_brier=True, model_beats_kalshi_mid_logloss=True, model_beats_fold_refit_brier=True, b1_coverage_ge_50=False, model_beats_b1_brier=False, model_beats_b1_logloss=False, real_combo_quote_panel_available=False, consistent_direction_hist_folds=True.
- Gate checks Q18: n_ge_50=True, dates_ge_15=False, roi_h1_diag_gt0=True, roi_h1_ci_game_lower_gt0=True, roi_h1_ci_date_lower_gt0=True, bh_q_le_005_lift=True, holm_le_005_lift=True, bh_q_le_005_roi_diag=True, holm_le_005_roi_diag=True, model_beats_kalshi_mid_brier=True, model_beats_kalshi_mid_logloss=True, model_beats_fold_refit_brier=True, b1_coverage_ge_50=False, model_beats_b1_brier=False, model_beats_b1_logloss=False, real_combo_quote_panel_available=False, consistent_direction_hist_folds=True.
- **Named next branches:**
  1. Collect >=15 ET dates of real same-game combo/RFQ quotes for Q12/Q18 under stacks and test break-even markup directly against the correlated setting.
  2. Test whether the all-over counterparts or mixed-side stacks have a larger executable margin once real combo quotes are available; also check whether a market-anchored copula beats product-of-mid on Brier/log-loss.

## 10. Files
- Report: `research/freebuff_runs/fbq940_corr_same_player_under_stacks_latent_minutes_audit.md`
- Metrics: `research/freebuff_runs/fbq940_corr_same_player_under_stacks_latent_minutes_audit.json`
- Script: `research/freebuff_runs/fbq940_corr_same_player_under_stacks_latent_minutes_audit.py`
- Work artifacts: `research/freebuff_runs/fbq940_work/results.json`, `multiple_testing_ledger.csv`, `evals/`
- OOS predictions CSV: not retained (verdict is not EDGE or DEPLOYABLE FIX; raw prediction dumps deleted).
