# FBQ-805 — EE all-sport boosters T2: role-locked NBA rebounds NO ceilings for perimeter guards and wings, with rebound-chance, opponent pace and missed-shot blowup vetoes

- As of: 2026-12-27T06:04:19.800793-05:00
- Verdict: **INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False; F1/F2=INCONCLUSIVE/INCONCLUSIVE, F3 secondary=NO EDGE)

## Strongest counterargument first
A high-ask NO booster on a low-rebound perimeter guard is a favorite-longshot bet: the market already prices the ceiling tail, and every cell must clear both the real ask plus the exact ceil taker fee and a dual baseline. The historical real-vig 85-98c NO rebound frontier does not exist locally for 2023-24..2025-26 (main consensus lines sit at 33-74c side ask; odds_hist multi-book rebound quotes are main lines with max real NO ask 0.71; the only 85-98c alternate NO quotes come from banned translated_main_fair rows or synthetic main-fair alt-implied fields). On the only real-ask 85-98c frontier (Dec-2026 KXNBAREB), the primary perimeter cell hits 90.91% at mean ask 0.9224 (hit-ask -1.33%; post-fee ROI -2.50%); no cell clears the dual-baseline + ROI + multiplicity gate.
- **Verdict: INCONCLUSIVE.** The full fixed-split gate cannot be certified because F1/F2 lack a real-vig 85-98c NO rebound ask frontier (required field absent -> INCONCLUSIVE for F1/F2). The F3 Dec-2026 real-ask secondary check is sufficient (17 ET dates, 3,992 paired KXNBAREB legs) and shows NO EDGE: no cell beats Kalshi mid on Brier/log-loss with clustered CIs and BH q<=0.05, and no cell has positive fee-adjusted taker ROI with both gid- and date-clustered 95% CI lower bounds >0 at >=50 bets.

## Hypothesis & design
- **Hypothesis:** NO on high rebound rungs for low-rebound-rate perimeter guards and wings hits more than the 85-98c ask implies, except when opponent pace is high, the missed-shot pool is large, or a frontcourt teammate is absent.
- **Role lock (strictly prior):** prior modal box position in {G,F} and prior 10-game mean rebounds <= 5.0; high rung = line >= prior mean + 1.0.
- **Booster band:** side ask 85-98c, spread <= 0.05, exact ceil taker fee ceil(7*p*(1-p))/100, DNP scalar settlements excluded.
- **Fixed split:** F1 2023-24 -> 2024-25; F2 2023-24+2024-25 -> 2025-26; F3 Dec-2026 KXNBAREB with frozen prior-season fit (no refit on F3). Nov 28-29 excluded.
- **Vetoes:** high opponent pace (prior opponent pace >= training P75 = 114.65), large missed-shot pool (prior opponent missed shots >= training P75 = 49.10), frontcourt teammate absence (prior-game roster transition: frontcourt teammate gone).

## Data, fixed split and guardrails
| Audit | Value |
|---|---|
| translated_main_fair rows available (BANNED, unused) | 631,421 |
| translated_main_fair rows used | 0 |
| fs_parlay_legs NBA reb consensus_main rows | 38,292 |
| consensus_main NO 85-98c rows | 0 |
| consensus_main NO ask range | 0.340..0.737 |
| odds_hist.db NBA reb raw rows / real-vig collapsed rows | 124,261 / 23,136 |
| odds_hist real NO ask range / 85-98c rows | 0.357..0.710 / 0 |
| Odds API close player_rebounds_alternate events / date range | 85 / ['2026-12-16', '2026-12-27'] |
| Odds API close alternate outcomes (one-way only) | {"Over": 78658} |
| Odds API close_alts markets / 2023-24..2025-26 player alt rows | {"alternate_totals": 1446048, "alternate_spreads": 1233814} / 0 |
| fs_nba_base synthetic alt NO 85-98c rows (BANNED) | 30,530 |
| usable real-vig historical 85-98c NO rows | 0 |
| quote_time_log quote rows / unique legs / ET dates | 3,125,146 / 69,693 / 26 |
| KXNBAREB quote rows / unique tickers | 261,476 / 6,806 |
| F3 resolved entry rows / paired NO+YES tickers / ET dates | 7,989 / 3,995 / 17 |
| results.jsonl finalized binary / KXNBAREB finalized / scalar excluded | 31,141 / 4,066 / 387 |
| F3 coverage gate (15+ ET dates, 23k+ legs) | True |
| F3 primary perimeter high-rung NO legs / games / dates | 803 / 109 / 17 |
| maker shadow dates (no maker claim) | 10 |
- **Fold status:**
  - **F1: INCONCLUSIVE** — historical real-vig 85-98c NO rebound ask frontier absent (usable rows=0); no substitution with banned translated_main_fair or 35-70c main lines
  - **F2: INCONCLUSIVE** — historical real-vig 85-98c NO rebound ask frontier absent (usable rows=0); no substitution with banned translated_main_fair or 35-70c main lines
  - **F3: NO EDGE** — Dec-2026 KXNBAREB real NO ask panel: quote_et_dates=26, quote_unique_legs=69,693, paired_tickers=3,995, primary perimeter high-rung n=803, dates=17
- **Guardrails:** zero translated_main_fair rows used; zero synthetic alt-implied rows used; sqlite odds_hist.db opened read-only via ?mode=ro; no paid-feed snapshot used; no maker-ROI claim (shadow_sim covers 10 dates < 15); ET slate dates; Nov 28-29 excluded; no bets/RFQs/live APIs/recorders/secrets; no git commit or push.

## Count models and feature discovery
- **Out-of-sample (walk-forward OOS) protocol:** F1/F2 are chronological OOS folds (train 2023-24 -> test 2024-25; train 2023-24+2024-25 -> test 2025-26; zero gid overlap) and F3 is a zero-refit out-of-sample forward check on Dec-2026 KXNBAREB real quotes with the prior-season frozen fit. New candidate variables are tested strictly out-of-sample.
- Frozen F3 model: NB2 count model with offset log(prior 10-game mean rebounds) trained on 2023-24..2025-26 perimeter low-rebound box player-games (n=35,854, dispersion r=7.56).
- New candidate variables tested (strictly prior box/team): cand_fc_tout_prev, cand_fc_reb_cannibal, cand_opp_miss3_vol, cand_prior_breach10, cand_pri_sd10.
| Fold | Candidate | n | dBrier | dLogLoss | p_Brier | p_LL | CI_gid_Brier |
|---|---|---|---|---|---|---|---|
| F1 | cand_fc_tout_prev | 12322 | 0.00024 | 0.00125 | 0.0530 | 0.0055 | [-0.00004,0.00053] |
| F1 | cand_fc_reb_cannibal | 12322 | 0.00020 | 0.00110 | 0.0870 | 0.0075 | [-0.00006,0.00046] |
| F1 | cand_opp_miss3_vol | 12322 | 0.00021 | 0.00121 | 0.1374 | 0.0250 | [-0.00013,0.00059] |
| F1 | cand_prior_breach10 | 12322 | 0.00012 | 0.00095 | 0.1959 | 0.0270 | [-0.00016,0.00042] |
| F1 | cand_pri_sd10 | 12322 | 0.00057 | 0.00235 | 0.0035 | 0.0010 | [0.00016,0.00098] |
| F2 | cand_fc_tout_prev | 12427 | -0.00003 | 0.00041 | 0.5867 | 0.2109 | [-0.00029,0.00025] |
| F2 | cand_fc_reb_cannibal | 12427 | 0.00003 | 0.00061 | 0.4133 | 0.0930 | [-0.00022,0.00030] |
| F2 | cand_opp_miss3_vol | 12427 | 0.00001 | 0.00059 | 0.4753 | 0.1244 | [-0.00030,0.00032] |
| F2 | cand_prior_breach10 | 12427 | 0.00004 | 0.00069 | 0.3883 | 0.0740 | [-0.00025,0.00031] |
| F2 | cand_pri_sd10 | 12427 | 0.00014 | 0.00117 | 0.2534 | 0.0340 | [-0.00025,0.00052] |
| F3 | cand_fc_tout_prev | 803 | -0.00296 | -0.01035 | 0.9925 | 0.9705 | [-0.00533,-0.00055] |
| F3 | cand_fc_reb_cannibal | 803 | -0.00303 | -0.01061 | 0.9940 | 0.9705 | [-0.00527,-0.00056] |
| F3 | cand_opp_miss3_vol | 803 | -0.00314 | -0.01083 | 0.9945 | 0.9730 | [-0.00547,-0.00081] |
| F3 | cand_prior_breach10 | 803 | -0.00302 | -0.01091 | 0.9930 | 0.9720 | [-0.00530,-0.00061] |
| F3 | cand_pri_sd10 | 803 | -0.00306 | -0.01182 | 0.9965 | 0.9845 | [-0.00529,-0.00079] |
- Formal tests across all families: 103 total, 103 with p, pass_local=6, BH q<=0.05=0, Holm q<=0.05=0.

## F3 Dec-2026 booster accounting (real Kalshi NO ask, exact ceil taker fee)
Stake = ask + exact ceil fee; P&L = hit - stake; ROI = sum(P&L)/sum(stake). Blowup rate = share of losing legs. Cells use prior role G/F and prior mean rebounds <=5 unless labelled otherwise.
| Cell | n | Games | ET dates | Hit | Mean ask | Hit-ask | Mean fee | ROI/$1 | Stake$ | P&L$ | Blowup | ROI CI(gid) | ROI CI(date) | p(ROI<=0) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| PERIM_ALL | 803 | 109 | 17 | 0.9091 | 0.9224 | -0.0133 | 0.010 | -2.50% | 748.72 | -18.72 | 0.0909 | [-0.0455,-0.0056] | [-0.0385,-0.0119] | 1.0000 |
| G_GUARD | 555 | 109 | 17 | 0.9243 | 0.9267 | -0.0024 | 0.010 | -1.32% | 519.86 | -6.86 | 0.0757 | [-0.0374,0.0092] | [-0.0353,0.0097] | 0.8661 |
| F_WING | 248 | 97 | 17 | 0.8750 | 0.9128 | -0.0378 | 0.010 | -5.18% | 228.86 | -11.86 | 0.1250 | [-0.0936,-0.0102] | [-0.0953,-0.0109] | 0.9945 |
| LOW_REB_LE4 | 578 | 109 | 17 | 0.9221 | 0.9272 | -0.0051 | 0.010 | -1.61% | 541.71 | -8.71 | 0.0779 | [-0.0375,0.0051] | [-0.0347,0.0023] | 0.9580 |
| LOW_REB_LE6_WIDE | 892 | 109 | 17 | 0.9137 | 0.9193 | -0.0056 | 0.010 | -1.68% | 828.92 | -13.92 | 0.0863 | [-0.0339,-0.0008] | [-0.0294,-0.0053] | 0.9945 |
| BAND_85_90 | 219 | 93 | 17 | 0.8311 | 0.8709 | -0.0398 | 0.010 | -5.66% | 192.91 | -10.91 | 0.1689 | [-0.1047,-0.0076] | [-0.0864,-0.0256] | 1.0000 |
| BAND_90_95 | 303 | 106 | 17 | 0.9307 | 0.9212 | 0.0095 | 0.010 | -0.05% | 282.15 | -0.15 | 0.0693 | [-0.0330,0.0284] | [-0.0342,0.0270] | 0.5192 |
| BAND_95_98 | 281 | 104 | 17 | 0.9466 | 0.9639 | -0.0173 | 0.010 | -2.80% | 273.66 | -7.66 | 0.0534 | [-0.0531,-0.0037] | [-0.0423,-0.0104] | 0.9990 |
| RUNG_Z_1_1_5 | 230 | 100 | 17 | 0.8652 | 0.9107 | -0.0455 | 0.010 | -6.03% | 211.77 | -12.77 | 0.1348 | [-0.1009,-0.0205] | [-0.0831,-0.0319] | 1.0000 |
| RUNG_Z_GE1_5 | 467 | 109 | 17 | 0.9400 | 0.9349 | 0.0051 | 0.010 | -0.51% | 441.27 | -2.27 | 0.0600 | [-0.0300,0.0184] | [-0.0314,0.0167] | 0.6702 |
| UNVETOED | 803 | 109 | 17 | 0.9091 | 0.9224 | -0.0133 | 0.010 | -2.50% | 748.72 | -18.72 | 0.0909 | [-0.0440,-0.0065] | [-0.0390,-0.0125] | 1.0000 |
| VETO_HIGH_PACE_KEPT | 789 | 108 | 17 | 0.9087 | 0.9225 | -0.0137 | 0.010 | -2.54% | 735.71 | -18.71 | 0.0913 | [-0.0456,-0.0057] | [-0.0385,-0.0132] | 0.9995 |
| VETO_LARGE_MISS_KEPT | 668 | 103 | 17 | 0.9072 | 0.9231 | -0.0159 | 0.010 | -2.78% | 623.31 | -17.31 | 0.0928 | [-0.0506,-0.0060] | [-0.0449,-0.0136] | 1.0000 |
| VETO_FC_OUT_KEPT | 433 | 83 | 16 | 0.9307 | 0.9225 | 0.0082 | 0.010 | -0.19% | 403.78 | -0.78 | 0.0693 | [-0.0310,0.0238] | [-0.0306,0.0166] | 0.5627 |
| VETO_ALL_KEPT | 379 | 76 | 16 | 0.9314 | 0.9234 | 0.0080 | 0.010 | -0.21% | 353.74 | -0.74 | 0.0686 | [-0.0292,0.0230] | [-0.0268,0.0164] | 0.5672 |
| EXCLUDED_HIGH_PACE | 14 | 3 | 2 | 0.9286 | 0.9193 | 0.0093 | 0.010 | -0.08% | 13.01 | -0.01 | 0.0714 | [-0.0669,0.0949] | [-0.0185,0.0417] | 0.7631 |
| EXCLUDED_LARGE_MISS | 135 | 27 | 15 | 0.9185 | 0.9190 | -0.0004 | 0.010 | -1.12% | 125.41 | -1.41 | 0.0815 | [-0.0695,0.0406] | [-0.0572,0.0345] | 0.6572 |
| EXCLUDED_FC_OUT | 370 | 77 | 16 | 0.8838 | 0.9223 | -0.0385 | 0.010 | -5.20% | 344.94 | -17.94 | 0.1162 | [-0.0847,-0.0218] | [-0.0810,-0.0195] | 1.0000 |
| VETO_ALL_REMOVED | 424 | 85 | 16 | 0.8892 | 0.9216 | -0.0324 | 0.010 | -4.55% | 394.98 | -17.98 | 0.1108 | [-0.0767,-0.0140] | [-0.0690,-0.0212] | 0.9995 |
| MODEL_SEASON_AVG_NB2 | 803 | 109 | 17 | 0.9091 | 0.9224 | -0.0133 | 0.010 | -2.50% | 748.72 | -18.72 | 0.0909 | [-0.0455,-0.0065] | [-0.0383,-0.0118] | 1.0000 |
| MODEL_PERIM_FEAT_NEW_NB2 | 803 | 109 | 17 | 0.9091 | 0.9224 | -0.0133 | 0.010 | -2.50% | 748.72 | -18.72 | 0.0909 | [-0.0452,-0.0064] | [-0.0380,-0.0124] | 0.9995 |
| PLACEBO_NONPERIM | 343 | 108 | 17 | 0.9038 | 0.8875 | 0.0163 | 0.010 | 0.70% | 307.83 | 2.17 | 0.0962 | [-0.0295,0.0391] | [-0.0193,0.0309] | 0.3378 |
| PLACEBO_C_BIG | 133 | 81 | 16 | 0.8872 | 0.8812 | 0.0060 | 0.010 | -0.45% | 118.53 | -0.53 | 0.1128 | [-0.0719,0.0573] | [-0.0439,0.0364] | 0.5887 |
| ALL_POSITIONS_HIGH | 1146 | 109 | 17 | 0.9075 | 0.9119 | -0.0044 | 0.010 | -1.57% | 1056.55 | -16.55 | 0.0925 | [-0.0324,0.0005] | [-0.0261,-0.0056] | 0.9990 |

### Veto comparison (same cell unvetoed vs vetoed; blowup = loss share)
| Veto | n unvetoed | n kept | n removed | Blowup unvetoed | Blowup kept | Blowup removed | Delta blowup | p(delta<=0) | ROI unvetoed | ROI kept | Delta ROI kept-unvetoed |
|---|---|---|---|---|---|---|---|---|---|---|---|
| HIGH_PACE | 803 | 789 | 14 | 0.0909 | 0.0913 | 0.0714 | -0.0198 | 0.7754 | -2.50% | -2.54% | -0.04% |
| LARGE_MISS | 803 | 668 | 135 | 0.0909 | 0.0928 | 0.0815 | -0.0113 | 0.6942 | -2.50% | -2.78% | -0.28% |
| FC_OUT | 803 | 433 | 370 | 0.0909 | 0.0693 | 0.1162 | 0.0469 | 0.0260 | -2.50% | -0.19% | 2.31% |
| ANY_VETO | 803 | 379 | 424 | 0.0909 | 0.0686 | 0.1108 | 0.0422 | 0.0265 | -2.50% | -0.21% | 2.29% |

### Price-matched placebo comparison
- Primary perimeter cell: n=803, hit=0.9091, ask=0.9224, ROI=-2.50%; placebo non-perimeter same sport/market/price band: n=343, hit=0.9038, ask=0.8875, ROI=0.70%.
- Difference in hit-minus-ask (perimeter - placebo) = -0.0296 CI(gid) [-0.0658,0.0099] CI(date) [-0.0588,-0.0018] p(delta<=0)=0.9780.

### F3 score vs Kalshi mid (primary model)
| Cell | n | Brier mid | Brier model | dBrier | CI_gid dBrier | p dBrier | dLogLoss | p dLL |
|---|---|---|---|---|---|---|---|---|
| PERIM_ALL | 803 | 0.08011 | 0.08329 | -0.00319 | [-0.00556,-0.00076] | 0.9960 | -0.01202 | 0.9845 |
| G_GUARD | 555 | 0.06875 | 0.07220 | -0.00345 | [-0.00608,-0.00097] | 0.9950 | -0.01188 | 0.9765 |
| F_WING | 248 | 0.10552 | 0.10812 | -0.00260 | [-0.00809,0.00359] | 0.8641 | -0.01231 | 0.8981 |
| UNVETOED | 803 | 0.08011 | 0.08329 | -0.00319 | [-0.00559,-0.00062] | 0.9925 | -0.01202 | 0.9795 |
| VETO_ALL_KEPT | 379 | 0.06171 | 0.06656 | -0.00485 | [-0.00737,-0.00239] | 0.9995 | -0.01811 | 0.9985 |
| PLACEBO_NONPERIM | 343 | 0.08721 | 0.09857 | -0.01135 | [-0.01629,-0.00591] | 1.0000 | -0.03633 | 1.0000 |
| MODEL_SEASON_AVG_NB2 | 803 | 0.08011 | 0.08256 | -0.00245 | [-0.00456,-0.00029] | 0.9895 | -0.00889 | 0.9540 |
| MODEL_PERIM_FEAT_NEW_NB2 | 803 | 0.08011 | 0.08325 | -0.00314 | [-0.00550,-0.00060] | 0.9920 | -0.01220 | 0.9835 |

### Calibration (F3 primary cell, NO orientation)
| Model | n | Mean p | Hit | Brier | LogLoss | ECE |
|---|---|---|---|---|---|---|
| PERIM_FEAT_NB2 | 803 | 0.8893 | 0.9091 | 0.08329 | 0.30277 | 0.0198 |
| SEASON_AVG_NB2 | 803 | 0.8983 | 0.9091 | 0.08256 | 0.29964 | 0.0117 |
| PERIM_FEAT_NEW_NB2 | 803 | 0.8893 | 0.9091 | 0.08325 | 0.30296 | 0.0198 |

## Overlap with FBQ-792 and agreement
- FBQ-792 (rebound-chance opportunity model on all NBA rebound NO legs, main lines) finished with verdict **NO EDGE** and F3 all-legs real-ask ROI -6.29% (F3 high_rung ROI NA). Overlap: our F3 primary panel has 803 tickers in common with FBQ-792's 3,992 paired F3 legs; our result is negative too (-2.50% post-fee ROI), so the two studies agree: no EDGE on the NO side of NBA rebound ceilings.

## Verification & artifacts
- frozen_evaluator: rows=803, variant=PERIM_FEAT_NB2, metrics={"n": 803, "brier": 0.0832930226671463, "brier_model": 0.0832930226671463, "brier_market": 0.0802892901618929, "brier_skill_vs_market": -0.037411372042233326, "log_loss": 0.30276984119592165, "ece_10bin": 0.01976095399484332, "roi_pre_fee": -0.015119959691770147, "roi_post_fee": -0.02533993201115505, "roi_one_contract_post_fee": -0.025002671225558278, "hit_rate": 0.9090909090909091, "pnl_post_fee_usd": -20.561327632491427, "p_value_roi_post_fee_le0": 0.9945027486256871, "p_value_roi_post_fee_le0_row": 0.9895052473763118, "fees_total_usd": 8.42}
- blind_recompute: result=REPRO_OK_NO_EDGE
- Script: `fbq805_ee_t2_nba_perimeter_guard_rebounds_no_ceiling.py`; metrics: `fbq805_ee_t2_nba_perimeter_guard_rebounds_no_ceiling.json`; report: `fbq805_ee_t2_nba_perimeter_guard_rebounds_no_ceiling.md`.
- Raw F3 prediction panel was written for frozen evaluator/blind recompute and then deleted per disk hygiene (non-EDGE verdict); compact eval JSONs, report and scripts remain.
