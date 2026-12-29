# FBQ-782: Sharp-Book Alternate-Ladder Shape versus Kalshi Alt Rungs

**Verdict: NO EDGE** (fixed chronological split; EDGE=False, DEPLOYABLE_FIX=False; F3 coverage gate=True; dual-baseline pass cells=0; ROI pass cells=0).

## Strongest counterargument first
- Timing mismatch and vig allocation can create fake ladder gaps: the sharp multi-book close is a pre-tip snapshot about 4.4 minutes before tip (NBA), while Kalshi game spread/total quotes used here are the latest valid pre-game snapshot (median 21.9 minutes to tip) and event clock alignment has a median difference of 10.0 minutes. A devigged book ladder also allocates vig across rungs in ways a smooth quadratic logit curve does not capture. The observed F3 gap has mean 0.0024 and SD 0.0287, so most of the 'cheap-side' gap is noise; the historical rule diagnostic had negative pre-fee ROI.

## Objective, hypothesis and gap definition
- Hypothesis: when the sharp-book alternate ladder's implied slope or curvature across strikes differs from Kalshi rung prices at the same strikes, the Kalshi rung on the cheap side of the gap is underpriced in the 35-70c band.
- Gap sign: `gap = p_model - p_market` where `p_model` is the sharp devigged smooth-ladder probability (LOO smooth fit in F1/F2; fit coefficients evaluated at the Kalshi strike in F3) and `p_market` is the real-vig sharp close consensus (F1/F2) or Kalshi mid (F3). A positive gap means the Kalshi rung is cheaper than the sharp ladder, so the cheap-side rule buys YES at the real Kalshi ask.
- Ladder fit: weighted quadratic logit `logit(p) = a + b*k + c*k^2` per event/book/market/team consensus, weighting by number of books; `slope_full=b`, `curv_full=c`, and leave-one-out smooth probability is used for historical OOS evaluation.

## Data, fixed split and guardrails
- Sharp alt ladders: Odds API close_alts + close alternate_spreads/alternate_totals, devigged per book and requiring >=3 books: 520132 consensus rungs, 21615 fitted ladders across NBA/NFL/NHL/NCAAB.
- F3 Dec-2026 Kalshi coverage gate: 20 ET dates (2026-12-03 to 2026-12-25), 964880 quote rows joined to the forward-tracker results file, 29469 tickers; gate=True. ET slate dates convert UTC timestamps to America/New_York.
- F3 matched Kalshi game spread/total rungs in the 35-70c real-ask band: 5140 (all matched rungs 11176); settlement source counts by sport are in the JSON (`outcome_source` = forward-tracker results or box-score fallback).
- CoS-064 Guardrail 1: real multi-book devigged American odds and real Kalshi asks only; `translated_main_fair` (fair==ask synthetic) rows used = 0; exact ceil fee `ceil(7*p*(1-p))/100`, ask spread <= 0.05, Nov 28-29 excluded, DNP/unsettled excluded.
- CoS-064 Guardrail 3: no maker-ROI claim is made; maker adverse-selection simulation is not required.
- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 2026-27 YTD zero-refit with frozen prior ladder fit. Odds API close_alts begins 2024-10 (no 2023-24 season), so the strictly 2023-24-trained fold is INCONCLUSIVE; the per-event within-ladder LOO evaluation on 2024-25 and 2025-26 is a zero-outcome-refit mechanism test, and feature discovery uses a 2024-25 -> 2025-26 chronological walk-forward.
- INCONCLUSIVE note: F1 (2024-25) has no 2023-24 Odds API close_alts training season (data starts 2024-10); within-ladder fit uses no outcome training.
- INCONCLUSIVE note: NBA historical game totals outcomes unavailable (fs_nba_base player-point sums undercount bench: mean 200.7 vs ~220); NBA total cells excluded rather than substituted.
- INCONCLUSIVE note: NHL historical F1/F2 game outcomes unavailable (no consolidated local NHL score table for 2024-25/2025-26); excluded rather than substituted.
- INCONCLUSIVE note: NCAAB F2 close_alts absent (close_alts only 2024-11/12); NCAAB F2 INCONCLUSIVE.

## 1. Sharp ladder shape (slope and curvature)
| sport_market | n_rungs | n_ladders | slope_med | slope_q10 | slope_q90 | curv_med | p_std_med | vig_half_med | book_lead_min | n_books_mean |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA_spread | 180890 | 6050 | -0.1165 | -0.1339 | -0.1107 | 0.000000 | 0.0130 | 0.0295 | 4.38 | 5.02 |
| NBA_total | 110351 | 3025 | -0.0912 | -0.1369 | 0.0861 | 0.000025 | 0.0105 | 0.0283 | 4.38 | 4.88 |
| NCAAB_spread | 42304 | 3638 | -0.1315 | -0.1818 | -0.1011 | -0.000000 | 0.0105 | 0.0313 | 4.40 | 3.43 |
| NCAAB_total | 24795 | 1932 | 0.0968 | -0.1455 | 0.1023 | -0.000649 | 0.0098 | 0.0319 | 4.40 | 3.40 |
| NFL_spread | 78110 | 1570 | -0.1347 | -0.1413 | -0.1294 | -0.000000 | 0.0116 | 0.0303 | 4.40 | 4.43 |
| NFL_total | 40640 | 785 | -0.1509 | -0.1657 | -0.1354 | 0.000383 | 0.0120 | 0.0303 | 4.38 | 4.58 |
| NHL_spread | 12168 | 2656 | -0.5586 | -0.5879 | -0.5317 | -0.000000 | 0.0124 | 0.0267 | 4.37 | 4.01 |
| NHL_total | 15654 | 1959 | -0.7524 | -0.8400 | -0.6813 | 0.008656 | 0.0093 | 0.0271 | 4.37 | 3.87 |

## 2. Historical 35-70c evaluation vs sharp real-vig close (B1 analogue)
`p_model` is the leave-one-out smooth ladder probability; `p_market` is the real-vig multi-book sharp close consensus. Negative dBrier / dLogLoss means the smooth ladder improves on the baseline.
| fold | sport | market | n | n_games | dBrier | CI_gid | p_Brier | q_BH_Brier | dLogLoss | p_LL |
|---|---|---|---|---|---|---|---|---|---|---|
| 2024-25 | nba | spread | 10974 | 433 | 0.00031 | [-0.00015,0.00073] | 0.9221 | 1.0000 | 0.00065 | 0.9301 |
| 2024-25 | ncaab | spread | 25748 | 1228 | 0.00008 | [0.00001,0.00015] | 0.9830 | 1.0000 | 0.00017 | 0.9830 |
| 2024-25 | ncaab | total | 16273 | 1310 | 0.00001 | [-0.00003,0.00004] | 0.6434 | 0.9091 | 0.00001 | 0.6414 |
| 2024-25 | nfl | spread | 10972 | 281 | 0.00100 | [0.00051,0.00153] | 1.0000 | 1.0000 | 0.00200 | 1.0000 |
| 2024-25 | nfl | total | 6790 | 281 | -0.00008 | [-0.00017,0.00001] | 0.0579 | 0.6180 | -0.00016 | 0.0639 |
| 2024-25 | ALL | ALL | 70757 | 2096 | 0.00023 | [0.00012,0.00033] | 1.0000 | 1.0000 | 0.00046 | 1.0000 |
| 2025-26 | nba | spread | 10694 | 422 | 0.00045 | [-0.00017,0.00109] | 0.9201 | 1.0000 | 0.00093 | 0.9241 |
| 2025-26 | nfl | spread | 11080 | 284 | -0.00003 | [-0.00066,0.00058] | 0.4525 | 0.9051 | -0.00008 | 0.4406 |
| 2025-26 | nfl | total | 7218 | 284 | 0.00002 | [-0.00008,0.00013] | 0.6503 | 0.9091 | 0.00004 | 0.6314 |
| 2025-26 | ALL | ALL | 28992 | 706 | 0.00016 | [-0.00018,0.00048] | 0.8142 | 1.0000 | 0.00032 | 0.8202 |

## 3. Threshold selection and historical rule ROI diagnostic
| gap_threshold | n | ROI_diag_pre_fee | hit_rate | mean_entry_implied |
|---|---|---|---|---|
| 0.02 | 1883 | -16.05% | 0.4280 | 0.4998 |
| 0.04 | 161 | -31.49% | 0.3665 | 0.5175 |
| 0.06 | 15 | -10.52% | 0.6000 | 0.6486 |
| 0.08 | 2 | -100.00% | 0.0000 | 0.5947 |
| 0.1 | 1 | -100.00% | 0.0000 | 0.6000 |
- Selected threshold from F1 diagnostic grid: 0.02 (F1 pre-fee diagnostic ROI -16.05%). This is a sharp-book raw-implied diagnostic, not an EDGE claim.
- F2 diagnostic rule gap_ge_0.02: n=2191, pre-fee ROI -5.79%, CI_gid [-0.1214,0.0087], p=0.9650, profit $-126.77 on stake $2,191.00.

## 4. Feature discovery (walk-forward, 3 new candidates)
| candidate | n_train | n_test | n_games | coef | dBrier | CI_gid | p | dLogLoss | p_LL |
|---|---|---|---|---|---|---|---|---|---|
| cand_book_disp | 70757 | 28992 | 706 | -0.0211 | -0.000015 | [-0.000074,0.000047] | 0.3397 | -0.000033 | 0.3287 |
| cand_vig_alloc | 70757 | 28992 | 706 | 0.0356 | 0.000034 | [-0.000117,0.000180] | 0.6543 | 0.000069 | 0.6474 |
| cand_rest_diff | 21946 | 21774 | 706 | -0.0852 | -0.000222 | [-0.001429,0.000984] | 0.3417 | -0.000472 | 0.3367 |
- New candidates: `cand_book_disp` (cross-book dispersion of the sharp rung), `cand_vig_alloc` (rung vig relative to ladder median), `cand_rest_diff` (team rest-day difference for spreads).

## 5. F3 Dec-2026 Kalshi matched rungs (35-70c real ask)
- Matched rungs in band: 5140; overall gap mean 0.0024, median 0.0041, SD 0.0287, fraction positive 0.5655; event match time diff median 10.0 min.
| sport | market | n | n_games | n_dates | Brier_mid | Brier_model | dBrier | CI_gid | p_Brier | dLogLoss | p_LL |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | spread | 1220 | 120 | 19 | 0.24323 | 0.24340 | 0.00017 | [-0.00287,0.00311] | 0.5355 | 0.00032 | 0.5285 |
| NBA | total | 966 | 120 | 19 | 0.24332 | 0.24296 | -0.00036 | [-0.00309,0.00196] | 0.4256 | -0.00078 | 0.4226 |
| NCAAB | spread | 796 | 255 | 7 | 0.24288 | 0.24270 | -0.00018 | [-0.00258,0.00225] | 0.4336 | -0.00041 | 0.4306 |
| NCAAB | total | 1217 | 258 | 7 | 0.23976 | 0.23796 | -0.00180 | [-0.00448,0.00125] | 0.1259 | -0.00370 | 0.1279 |
| NFL | spread | 286 | 37 | 11 | 0.22610 | 0.22830 | 0.00220 | [-0.00037,0.00469] | 0.9580 | 0.00481 | 0.9640 |
| NFL | total | 276 | 37 | 11 | 0.23675 | 0.23693 | 0.00018 | [-0.00256,0.00258] | 0.5544 | 0.00044 | 0.5624 |
| NHL | spread | 107 | 92 | 18 | 0.23573 | 0.23353 | -0.00220 | [-0.00918,0.00486] | 0.2817 | -0.00444 | 0.2877 |
| NHL | total | 272 | 132 | 18 | 0.23691 | 0.23555 | -0.00136 | [-0.00388,0.00119] | 0.1439 | -0.00279 | 0.1409 |
| ALL | ALL | 5140 | 558 | 21 | 0.24058 | 0.24011 | -0.00047 | [-0.00168,0.00074] | 0.2517 | -0.00096 | 0.2537 |
### Gap buckets by price band and sport
| ask_band | gap_bucket | n | mean_gap | hit_rate | mean_mid | mean_ask | Brier_mid | Brier_model |
|---|---|---|---|---|---|---|---|---|
| 0.35-0.45 | gap_-0.02_0.02 | 1369 | 0.0035 | 0.4010 | 0.3883 | 0.3957 | 0.23899 | 0.23993 |
| 0.35-0.45 | gap_-0.05_-0.02 | 63 | -0.0294 | 0.3333 | 0.3950 | 0.4048 | 0.22551 | 0.22238 |
| 0.35-0.45 | gap_0.02_0.05 | 287 | 0.0298 | 0.3833 | 0.3832 | 0.3914 | 0.23360 | 0.23472 |
| 0.35-0.45 | gap_ge_0.05 | 52 | 0.0843 | 0.5769 | 0.3812 | 0.3937 | 0.28309 | 0.24507 |
| 0.35-0.45 | gap_lt_-0.05 | 16 | -0.0811 | 0.3125 | 0.3959 | 0.4094 | 0.21943 | 0.20808 |
| 0.45-0.55 | gap_-0.02_0.02 | 1133 | -0.0005 | 0.4951 | 0.4856 | 0.4918 | 0.24974 | 0.24985 |
| 0.45-0.55 | gap_-0.05_-0.02 | 178 | -0.0296 | 0.5169 | 0.4977 | 0.5039 | 0.24758 | 0.24931 |
| 0.45-0.55 | gap_0.02_0.05 | 140 | 0.0315 | 0.5500 | 0.4803 | 0.4872 | 0.25140 | 0.24663 |
| 0.45-0.55 | gap_ge_0.05 | 29 | 0.0797 | 0.6207 | 0.4867 | 0.4948 | 0.25254 | 0.22957 |
| 0.45-0.55 | gap_lt_-0.05 | 26 | -0.0796 | 0.4231 | 0.4933 | 0.5046 | 0.25093 | 0.25095 |
| 0.55-0.70 | gap_-0.02_0.02 | 1192 | -0.0063 | 0.6124 | 0.6098 | 0.6168 | 0.23629 | 0.23629 |
| 0.55-0.70 | gap_-0.05_-0.02 | 477 | -0.0298 | 0.5996 | 0.6186 | 0.6257 | 0.23961 | 0.23887 |
| 0.55-0.70 | gap_0.02_0.05 | 116 | 0.0301 | 0.7069 | 0.5881 | 0.5965 | 0.21588 | 0.20868 |
| 0.55-0.70 | gap_ge_0.05 | 19 | 0.0780 | 0.7895 | 0.5842 | 0.5958 | 0.20898 | 0.18042 |
| 0.55-0.70 | gap_lt_-0.05 | 43 | -0.0802 | 0.6744 | 0.6060 | 0.6147 | 0.20695 | 0.22967 |
Full sport x band x gap-bucket table is in the JSON (`gap_buckets`).
### Fee-adjusted taker ROI at the real Kalshi ask
Flat $1 stake per bet, exact fee ceil(7*p*(1-p))/100, game- and date-clustered bootstrap 95% CI.
| rule | sport | market | n_bets | n_games | n_dates | hit_rate | mean_ask | ROI_post_fee | CI_gid_low | CI_gid_high | CI_date_low | CI_date_high | profit_usd | stake_usd | fees_usd |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gap_ge_0.02 | ALL | ALL | 643 | 302 | 21 | 0.5163 | 0.4602 | 6.20% | -6.38% | 19.09% | -6.82% | 13.45% | $41.61 | $670.72 | $27.72 |
| gap_ge_0.04 | ALL | ALL | 195 | 106 | 19 | 0.5590 | 0.4581 | 15.10% | -8.59% | 39.20% | -4.82% | 35.78% | $30.72 | $203.50 | $8.50 |
| gap_ge_0.06 | ALL | ALL | 58 | 23 | 6 | 0.6034 | 0.4548 | 29.52% | -24.28% | 79.33% | -5.12% | 112.24% | $17.87 | $60.53 | $2.53 |
| gap_ge_0.08 | ALL | ALL | 32 | 10 | 3 | 0.8125 | 0.4594 | 76.38% | 11.03% | 123.02% | 46.68% | 128.71% | $25.49 | $33.37 | $1.37 |
| gap_ge_0.1 | ALL | ALL | 20 | 6 | 3 | 0.9500 | 0.4425 | 111.53% | 71.21% | 136.19% | 104.97% | 128.71% | $23.29 | $20.88 | $0.88 |
| gap_ge_0.02 | NBA | spread | 78 | 34 | 15 | 0.3846 | 0.4060 | -9.74% | -49.22% | 36.08% | -42.10% | 27.30% | $-7.96 | $81.68 | $3.68 |
| gap_ge_0.02 | NBA | total | 67 | 25 | 9 | 0.4776 | 0.4501 | -0.20% | -55.11% | 48.16% | -69.95% | 46.74% | $-0.14 | $69.93 | $2.93 |
| gap_ge_0.02 | NCAAB | spread | 106 | 74 | 7 | 0.4434 | 0.4250 | 0.28% | -26.72% | 28.61% | -33.05% | 22.11% | $0.31 | $110.81 | $4.81 |
| gap_ge_0.02 | NCAAB | total | 162 | 59 | 6 | 0.6235 | 0.4867 | 22.87% | -3.58% | 47.04% | 3.89% | 53.54% | $38.57 | $168.66 | $6.66 |
| gap_ge_0.02 | NFL | spread | 47 | 31 | 10 | 0.4043 | 0.4379 | -10.44% | -50.16% | 28.76% | -51.27% | 4.88% | $-5.12 | $49.05 | $2.05 |
| gap_ge_0.02 | NFL | total | 9 | 2 | 2 | 0.7778 | 0.4789 | 50.65% | 42.79% | 113.68% | 42.79% | 113.68% | $4.75 | $9.38 | $0.38 |
| gap_ge_0.02 | NHL | spread | 76 | 76 | 17 | 0.4474 | 0.4121 | 4.02% | -22.24% | 31.21% | -21.63% | 25.68% | $3.20 | $79.54 | $3.54 |
| gap_ge_0.02 | NHL | total | 98 | 95 | 18 | 0.6327 | 0.5504 | 7.87% | -9.15% | 23.98% | -5.44% | 24.06% | $8.00 | $101.67 | $3.67 |

## 6. Multiplicity and gate evaluation
- Tests: 58 (formal n>=50: 54); BH q<=0.05: 2; Holm q<=0.05: 0. The only BH-significant tests are ROI cells with n<50, so they cannot certify EDGE.
- Historical pass cells (Brier or log-loss, CI_gid entirely negative, BH q<=0.05): F1=0, F2=0, both folds=0.
- F3 pass cells vs Kalshi mid: 0; dual-baseline pass cells: 0; ROI pass cells (n>=50, ROI>0, both CI lower bounds >0, BH q<=0.05): 0.
- Gate: coverage_ok=True, required_fields_ok=True, EDGE=False, DEPLOYABLE_FIX=False, verdict=NO EDGE.

## 7. Frozen evaluator and blind recomputation
- frozen_evaluator `F3_band_mid` (dual-baseline probability vs Kalshi mid) rows=5140: n=5140, Brier(model)=0.24011, Brier(market baseline)=0.24058, Brier skill vs market baseline=0.00194, log_loss=0.67309, ROI pre-fee=2.65%, ROI post-fee=-1.35%, fees=$208.02, PnL post-fee=$-71.97, date-cluster p(ROI<=0)=0.6813, n_clusters=571, label_sanity=OK.
- frozen_evaluator `F3_band_ask_ROI` (real-ask taker ROI for full 35-70c matched band) rows=5140: n=5140, Brier(model)=0.24011, Brier(market baseline)=0.24043, Brier skill vs market baseline=0.00129, log_loss=0.67309, ROI pre-fee=1.10%, ROI post-fee=-2.78%, fees=$205.62, PnL post-fee=$-148.85, date-cluster p(ROI<=0)=0.8242, n_clusters=571, label_sanity=OK.
- frozen_evaluator `F3_sel_gap_ge_0.02_ask_ROI` (cheap-side rule real-ask taker ROI) rows=643: n=643, Brier(model)=0.23162, Brier(market baseline)=0.23696, Brier skill vs market baseline=0.02256, log_loss=0.65556, ROI pre-fee=10.78%, ROI post-fee=6.20%, fees=$27.72, PnL post-fee=$41.61, date-cluster p(ROI<=0)=0.1528, n_clusters=302, label_sanity=OK.
- blind_recompute `F3_band_mid`: result=PROMOTE_OK, reproduction_ok=True, promotion_edge=PASS, brier_skill_vs_market=0.00194.
- blind_recompute `F3_sel_gap_ge_0.02_ask_ROI`: result=PROMOTE_OK, reproduction_ok=True, promotion_edge=PASS, brier_skill_vs_market=0.02256.

- blind_recompute note: promotion_edge only compares raw Brier_vs_market on the evaluated slice without multiplicity, dual-baseline or ROI gates. It is a numeric reproduction check, not an EDGE certification: the F3 vs Kalshi mid overall cell has p_Brier=0.2517 and p_LL=0.2537, dual-baseline pass cells=0, ROI pass cells=0.

## 8. Verdict
**NO EDGE**: the sharp-ladder smooth probability does not beat the real-vig sharp close (F1/F2) and Kalshi mid (F3) out of sample with BH q<=0.05, and the fee-adjusted taker ROI at the real Kalshi ask for the cheap-side rule is not positive with both game- and date-clustered 95% CI lower bounds > 0 (n>=50). Strongest counterargument: timing mismatch and vig allocation can manufacture apparent ladder gaps, and the observed gap dispersion is dominated by noise.

## Artifacts and hygiene
- Script: `research/freebuff_runs/fbq782_strat_sharp_book_alt_ladder_shape_vs_kalshi.py`; Agent37 compute worker: `research/freebuff_runs/fbq782_agent37_worker.py`.
- Report and metrics: `research/freebuff_runs/fbq782_strat_sharp_book_alt_ladder_shape_vs_kalshi.md`, `research/freebuff_runs/fbq782_strat_sharp_book_alt_ladder_shape_vs_kalshi.json`.
- Raw OOS prediction panel deleted after frozen evaluation per FBQ-667 disk hygiene because the verdict is not EDGE.
- No bets, no trading APIs, no credential access, no git push; data/odds_hist.db opened read-only via ?mode=ro only.
