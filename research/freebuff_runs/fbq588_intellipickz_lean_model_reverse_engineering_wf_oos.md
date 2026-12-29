# FBQ-588: Reverse-Engineering Public Simulator & 'Lean' Prop Inputs (Venue, Primetime, Opp-Rank-vs-Stat, Pace/Script, Rolling 5g/10g Hit-Rate Streaks) — Multi-Season WF OOS

Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | seed=5882026 | B=2000 gid/ET-date clustered bootstrap | runtime=217.5s

## 1. Hypothesis & design
- Systematically WF-test every public feature family exposed by external pre-game prop simulators / 'Lean' models, strictly as residuals over logit(real-vig closing probability):
  - **VENUE**: home/away flag, causal prior home-vs-away stat mean + hit-rate split (EB shrunk) over current line.
  - **PRIMETIME**: national-TV/late-tip flag, causal prior national-vs-day stat mean + hit-rate split.
  - **OPPRANK**: causal opponent positional-rank allowed vs player's stat (rolling prior 10, dense cross-sectional percentile rank) plus overall positional pts rank.
  - **PACE_SCRIPT**: causal team/opp pace, expected game pace, expected margin/blowout script, player blowout-minute sensitivity and pace x script/minutes interactions.
  - **STREAK**: causal prior 5g/10g hit-rate over the current line, hit streak length, 5g-vs-10g momentum, line-vs-prior-10 z.
  - **FULL_PUBLIC**: all five public blocks.
  - **CREATIVE (t2735u)**: invented cross-family interactions (hot x soft opponent, home x hot, prime x hot, pace x soft opp, blowout x home, streak x venue split, etc.).
- Expanding WF: NBA F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26); NFL F1 (2023 -> 2024), F2 (2023-24 -> 2025); F3 = full Dec-2026 NBA real Kalshi player-prop quotes (KXNBAPTS/KXNBAREB/KXNBAAST/KXNBA3PT, ET slate_date, spread<=0.05, exact ceil taker fees, DNP excluded).
- NFL also carries an extended 2020-2025 chronological outcome-only diagnostic (no pre-2023 NFL prop odds exist locally) clearly separated from gate-eligible market folds.
- Benchmark strictly: historical F1/F2 vs B1_market_close (real-vig consensus_main NBA fair != ask; NFL book_contract); F3 vs Kalshi mid for calibration and real Kalshi ask for taker ROI.

## 2. Data & guardrail audit
| Audit | Value |
|---|---|
| NBA historical consensus_main YES legs | 73,943 |
| NBA translated_main_fair rows available (BANNED, unused) | 631,421 |
| NBA consensus_main fair==ask rate after filter | 0.000000 |
| NFL historical book_contract YES legs | 41,038 |
| NFL book_contract fair==ask rate | 0.000000 |
| F3 quote_time_log unique legs / ET dates | 65,568 / 24 |
| F3 NBA featured tickers / ET dates / games | 13,398 / 16 / 104 |
| F3 NBA main-line YES / main-line YES 35-70 | 5,062 / 881 |
| F3 unmatched box / DNP excluded | 2 / 0 |
| F3 coverage gate (15+ ET dates, 23k+ legs) | True |
| translated_main_fair rows used | 0 |
| Nov 28-29 excluded | Yes |

## 3. Formal multiplicity & gates
- Formal tests=301, with p=301, BH q<=0.05=0, Holm q<=0.05=0.
- Hist F1 pass=False, F2 pass=False, matched F1&F2 specs=0.
- F3 Kalshi-mid score pass=False (0 cells); F3 real-ask taker ROI pass=False (0 arms).
- Maker shadow dates=10 (<15 => diagnostic only); maker |Delta_AS| pass=False.
- Gate definition: EDGE = matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close (real-vig consensus_main NBA / book_contract NFL; clustered gid+date 95% CI <0; BH q<=0.05) AND F3 NBA model beats Kalshi mid on Brier+LogLoss (clustered CI<0, BH q<=0.05) AND positive net-of-fee real-ask taker ROI on 15+ ET slate_date Dec-2026 F3 (both gid+date 95% CI>0, BH q<=0.05). DEPLOYABLE_FIX = matched F1&F2 B1 pass AND (F3 Kalshi-mid score pass OR maker |Delta_AS| reduction with BH q<=0.05). Maker shadow cache covers 10 ET dates (<15) so maker is diagnostic only.

## 4. Historical F1/F2 OOS vs B1_market_close (clustered gid+ET-date, B=2000)
| Sport | Fold | Best model/market | n | dBrier | dLogLoss | q_BH |
|---|---|---|---|---|---|---|
| NBA | F1 | OPPRANK/ast | 6302 | -0.0007 | -0.0015 | 1.0000 |
| NBA | F2 | OPPRANK/tpm | 5581 | -0.0001 | -0.0003 | 1.0000 |
| NFL | F1 | STREAK/POOLED | 13825 | 0.0001 | 0.0003 | 1.0000 |
| NFL | F2 | PACE_SCRIPT/player_reception_yds | 7824 | -0.0013 | -0.0026 | 1.0000 |

Top formal hist score cells (by BH q then p):
| id | n | dBrier | dLL | CI_gid_B | CI_date_B | q_BH |
|---|---|---|---|---|---|---|
| HIST_SCORE|NBA|ast|F1|OPPRANK | 6302 | -0.0007 | -0.0015 | [-0.0013, -0.0001] | [-0.0013, -0.0001] | 1.0000 |
| HIST_SCORE|NBA|ast|F1|PACE_SCRIPT | 6302 | -0.0005 | -0.0010 | [-0.0012, 0.0001] | [-0.0012, 0.0002] | 1.0000 |
| HIST_SCORE|NFL|player_reception_yds|F2|PACE_SCRIPT | 7824 | -0.0013 | -0.0026 | [-0.0032, 0.0006] | [-0.0033, 0.0007] | 1.0000 |
| HIST_SCORE|NFL|player_reception_yds|F2|STREAK | 7824 | -0.0009 | -0.0018 | [-0.0025, 0.0006] | [-0.0022, 0.0007] | 1.0000 |
| HIST_SCORE|NBA|tpm|F2|OPPRANK | 5581 | -0.0001 | -0.0003 | [-0.0005, 0.0002] | [-0.0005, 0.0002] | 1.0000 |
| HIST_SCORE|NFL|player_reception_yds|F2|FULL_PUBLIC | 7824 | -0.0005 | -0.0010 | [-0.0029, 0.0019] | [-0.0027, 0.0017] | 1.0000 |
| HIST_SCORE|NBA|ast|F1|STREAK | 6302 | -0.0001 | -0.0002 | [-0.0007, 0.0006] | [-0.0007, 0.0005] | 1.0000 |
| HIST_SCORE|NFL|player_receptions|F2|VENUE | 2976 | -0.0001 | -0.0001 | [-0.0007, 0.0006] | [-0.0007, 0.0006] | 1.0000 |
| HIST_SCORE|NBA|POOLED|F2|PRIMETIME | 23975 | -0.0000 | -0.0000 | [-0.0001, 0.0001] | [-0.0001, 0.0001] | 1.0000 |
| HIST_SCORE|NBA|ast|F1|VENUE | 6302 | -0.0001 | -0.0001 | [-0.0006, 0.0006] | [-0.0006, 0.0005] | 1.0000 |

## 5. F3 Dec-2026 NBA real Kalshi (Kalshi mid score / real ask taker ROI)
Top F3 Kalshi-mid score cells:
| id | n | dBrier | dLL | CI_gid_B | CI_date_B | q_BH |
|---|---|---|---|---|---|---|
| F3_SCORE|NBA|tpm|PRIMETIME|all_yes | 3509 | -0.0003 | -0.0011 | [-0.0007, 0.0000] | [-0.0007, 0.0001] | 1.0000 |
| F3_SCORE|NBA|POOLED|PRIMETIME|all_yes | 13398 | -0.0001 | -0.0003 | [-0.0002, 0.0000] | [-0.0002, 0.0001] | 1.0000 |
| F3_SCORE|NBA|POOLED|OPPRANK|all_yes | 13398 | -0.0001 | -0.0003 | [-0.0002, 0.0001] | [-0.0002, 0.0001] | 1.0000 |
| F3_SCORE|NBA|tpm|PRIMETIME|main_yes | 1173 | -0.0004 | -0.0008 | [-0.0011, 0.0002] | [-0.0014, 0.0004] | 1.0000 |
| F3_SCORE|NBA|POOLED|OPPRANK|main_yes | 5062 | -0.0001 | -0.0003 | [-0.0004, 0.0001] | [-0.0004, 0.0001] | 1.0000 |
| F3_SCORE|NBA|tpm|CREATIVE|all_yes | 3509 | -0.0002 | -0.0005 | [-0.0007, 0.0004] | [-0.0007, 0.0004] | 1.0000 |
| F3_SCORE|NBA|POOLED|PACE_SCRIPT|all_yes | 13398 | -0.0000 | -0.0001 | [-0.0001, 0.0001] | [-0.0001, 0.0001] | 1.0000 |
| F3_SCORE|NBA|POOLED|PRIMETIME|main_yes | 5062 | -0.0001 | -0.0002 | [-0.0003, 0.0001] | [-0.0003, 0.0001] | 1.0000 |

Top F3 real-ask taker ROI arms:
| id | n | dates | hit | ROI | CI_gid | CI_date | q_BH |
|---|---|---|---|---|---|---|---|
| F3_ROI|NBA|tpm|CREATIVE|main_35_70 | 34 | 12 | 0.7353 | 30.68% | [6.38%, 54.02%] | [-12.23%, 54.57%] | 1.0000 |
| F3_ROI|NBA|POOLED|CREATIVE|main_35_70 | 37 | 11 | 0.7297 | 12.92% | [-8.93%, 33.39%] | [-5.82%, 30.85%] | 1.0000 |
| F3_ROI|NBA|pts|CREATIVE|main_35_70 | 37 | 13 | 0.6757 | 10.67% | [-15.22%, 34.26%] | [-10.48%, 37.16%] | 1.0000 |
| F3_ROI|NBA|pts|FULL_PUBLIC|main_35_70 | 35 | 12 | 0.6286 | 5.67% | [-22.66%, 32.86%] | [-20.43%, 38.89%] | 1.0000 |
| F3_ROI|NBA|reb|FULL_PUBLIC|main_35_70 | 84 | 15 | 0.6548 | 3.60% | [-12.15%, 19.31%] | [-9.08%, 19.14%] | 1.0000 |
| F3_ROI|NBA|POOLED|STREAK|all | 35 | 14 | 0.7714 | 2.82% | [-11.29%, 16.77%] | [-14.26%, 18.26%] | 1.0000 |
| F3_ROI|NBA|tpm|FULL_PUBLIC|all | 244 | 14 | 0.7664 | 1.25% | [-5.53%, 7.82%] | [-5.89%, 7.27%] | 1.0000 |
| F3_ROI|NBA|pts|STREAK|main | 53 | 13 | 0.7925 | 1.23% | [-11.98%, 12.96%] | [-9.33%, 14.16%] | 1.0000 |

## 6. Maker fill-conditional diagnostic (shadow_sim + maker_fill_simulator)
- shadow_cache_rows=9,989, shadow_nba_rows=5,536, shadow_dates=10 (<15 diagnostic only).
| arm | matched | n_fill_bid | y_fill_bid | adverse_bid | roi_fill_bid |
|---|---|---|---|---|---|
| F3_ROI|NBA|POOLED|FULL_PUBLIC|main | 34 | 6 | 1.0000 | 0.2353 | 37.30% |
| F3_ROI|NBA|POOLED|CREATIVE|main | 39 | 6 | 1.0000 | 0.2564 | 27.93% |
| F3_ROI|NBA|reb|FULL_PUBLIC|all | 174 | 18 | 0.8889 | 0.0958 | 12.28% |
| F3_ROI|NBA|POOLED|CREATIVE|all | 101 | 22 | 0.9091 | 0.0774 | 10.68% |
| F3_ROI|NBA|POOLED|FULL_PUBLIC|all | 85 | 17 | 0.8235 | 0.0000 | 3.93% |

## 7. Creative t2735u & NFL extended 2020-2025 diagnostic
- NFL extended outcome-only diagnostic: diagnostic_only (rows=61,496); note=No real NFL prop odds exist before 2023-09; pseudo-line = causal prior-5 mean rounded to market tick + 0.5, baseline p0 = causal normal(sf) from prior-10 mean/sd. Outcome-only calibration diagnostic, never gate-eligible.
| fold | model | n | dBrier | dLL |
|---|---|---|---|---|
| T2021 | FULL_PUBLIC | 10710 | -0.0075 | -0.0184 |
| T2022 | FULL_PUBLIC | 11092 | -0.0106 | -0.0236 |
| T2023 | FULL_PUBLIC | 10965 | -0.0118 | -0.0276 |
| T2024 | FULL_PUBLIC | 11119 | -0.0122 | -0.0292 |
| T2025 | FULL_PUBLIC | 11401 | -0.0114 | -0.0254 |

## 8. Frozen evaluator + blind recompute (primary F3 FULL_PUBLIC pooled YES panel)
- preds_rows=13,398; metrics={"n": 13398, "brier": 0.1351948059624064, "brier_model": 0.1351948059624064, "brier_market": 0.13516693909538735, "brier_skill_vs_market": -0.00020616629484671023, "log_loss": 0.4327898006428016, "ece_10bin": 0.007744713073659858, "roi_pre_fee": -0.0015837194132145075, "roi_post_fee": -0.04645132329216323, "hit_rate": 0.39834303627407075, "p_value_roi_post_fee_le0": 0.9725137431284357}
- blind_recompute result=PROMOTE_OK

## 9. Why it missed / next hypothesis
- No matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close at clustered CI<0 & BH q<=0.05 (matched specs=0) and/or no F3 NBA model beat Kalshi mid on both Brier+LogLoss with BH q<=0.05 and/or no real-ask taker arm had positive post-fee ROI with both gid+date 95% CI>0 at BH q<=0.05.
- Next: Public venue/primetime/opp-rank/pace-script/streak families are largely already priced in real-vig closing and Kalshi mid; if revisited, focus on truly private pre-tip information (injury/lineup news, PBP role-change timing, order-flow) and test only sparse high-edge subsets with pre-registered thresholds.

## 10. Limitations & artifacts
- Historical Kalshi mid does not exist in local allowed inputs; F1/F2 calibration gates use real-vig closing B1_market_close (NBA consensus_main fair != ask; NFL book_contract), while F3 uses Kalshi mid for calibration and real Kalshi asks for taker ROI.
- NFL local prop odds exist only for 2023-2025 seasons; the extended 2020-2025 chronological WF is outcome-only with a causal pseudo-line and causal normal baseline, never gate-eligible.
- Maker shadow cache covers 10 ET dates (<15) so maker fill-conditional results are diagnostic only and cannot qualify EDGE/DEPLOYABLE_FIX.
- Cube/box features for NBA 2026-27 F3 come from cached box JSONs through 2026-12-23; ticker sides whose game/player is not in box are unmatched and excluded (count reported).
- Script: `fbq588_intellipickz_lean_model_reverse_engineering_wf_oos.py`; JSON: `fbq588_intellipickz_lean_model_reverse_engineering_wf_oos.json`; Report: `fbq588_intellipickz_lean_model_reverse_engineering_wf_oos.md`; 5-line summary appended to `MASTER_FINDINGS.md`.
- Zero live wiring, zero bets/API/secrets; zero SQLite opened; all new files inside research/freebuff_runs/.
