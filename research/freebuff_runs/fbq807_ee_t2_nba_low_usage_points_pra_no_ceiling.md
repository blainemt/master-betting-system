# FBQ-807: low-usage, role-locked NBA points/PRA NO ceilings (85-98c) with blowout and injury-promotion vetoes

**Date:** 2026-12-27 | **Study:** FBQ-807 | **Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False)

**Strongest counterargument first:** The market already prices the role: in F3 85-98c NO legs for role-locked low-usage players hit 0.9136 vs mean ask 0.9235 (fee-adjusted ROI -2.13%), and the price-matched placebo hit 0.8993 vs ask 0.9097 (ROI -2.22%); the <=18-minute cell also loses after fees; the only BH-passing cell is a 6-leg role_locked_core cell (6/6 hits) that fails the n>=50 floor; historical real-vig NO points quotes never reach 85-98c (max 0.735), so F1/F2 cannot confirm the booster band and PRA prices are absent. 

## 1. Verdict and gate results
- **Overall verdict: INCONCLUSIVE.** F1/F2 formal booster band = INCONCLUSIVE (required real-vig 85-98c NO field absent); F3 independently evaluated = NO EDGE; PRA = INCONCLUSIVE (no PRA prices). EDGE gate requires beating BOTH B1_market_close (F1/F2) and Kalshi mid (F3) OOS on Brier/log-loss, fee-adjusted taker ROI>0, game- and date-clustered 95% CI lower bounds >0, BH q<=0.05 across every cell tested and n>=50 bets.
- **F3 coverage gate:** band legs=1271, games=109, ET dates=17 (15+ gate=True), global quote/results matched yes/no tickers=30964 (23k+ gate=True), global pregame-valid quote ET dates=26 (15+ gate=True).
- **Why not EDGE:** F3 role_locked_low_usage n=81, hit=0.9136, ask=0.9235, hit-ask=-0.0099, ROI=-2.13%, ROI CI gid=[-9.93%, 4.62%], ROI CI date=[-12.20%, 4.47%], d_brier_vs_mid=0.0001, d_logloss_vs_mid=0.0034; n>=50 ROI-pass cells=[], score-pass cells=[], veto-risk-pass=[]; only BH-passing cell is role_locked_core n=6 (6/6 hits, fails n>=50 floor).

## 2. Mechanism, parent study and counterargument
- Hypothesis: low-usage, role-stable starters/rotation players have structurally capped scoring, so NO on high points/PRA rungs should hit more often than the 85-98c ask when blowout benching risk is low and no teammate injury promotes them.
- Parent/counterargument: MR-80 loss autopsy flagged NBA_PROP_YES and low-minutes spots as miss-surplus traps; FBQ-629 killed the flat `nba|STD|no|0.85-0.90` bucket. This study does not re-report the flat bucket: it tests a role-conditioned NO ceiling (prior-usage + role-stability thresholds fit on training seasons) against the price-matched all-points NO placebo in the same band. The <=18-minute cell is reported separately (not treated as a YES candidate).
- Result: the role condition did not create a profitable after-fee NO ceiling in F3; role_locked_low_usage ROI -2.13% vs placebo -2.22%; low-usage <=18 minutes ROI -1.65% (n=83).

## 3. Data audit, fixed split and guardrails
- **Historical real-vig points (odds_hist.db read-only):** latest pregame book rows=138329, event/player/line groups=45029, nbooks>=2=28860, nbooks>=2 & spread<=0.06=23463; real-vig rows=23463, real-vig NO ask min=0.3226, max=0.7354; real-vig 85-98c rows=0. All-group band rows=2 (single-book=2, spreads=[0.1212030525213228, 0.12012987012987009]); excluded (spread>0.06).
- **fs_parlay_legs.parquet NBA points:** consensus_main NO rows=19,347, max NO ask=0.759036, rows in 85-98c=0; translated_main_fair rows=260,047 (NO 150,145 + YES 109,902; band rows NO 41,555 + YES 12,064) are banned from all ROI/EDGE claims and used=0. fs_nba_base player_points rows=19347, seasons={'2024-25': 6560, '2025-26': 6397, '2023-24': 6390}; fs_nba_base alt `p_implied_no_*` 85-98c cells=41555 are synthetic implied values, not real asks; excluded.
- **Odds API close player_points_alternate:** rows=128239, events=85, books=9, outcomes={'Over': 128239}, ET dates 2026-12-15..2026-12-26; one-way Over only, cannot form a two-way real NO ask; audit-only.
- **F3 Kalshi KXNBAPTS:** quote_time_log pregame rows=239504 / tickers=6231 / ET dates=20 (2026-12-03..2026-12-27); results KXNBAPTS yes/no/scalar={'yes': 1471, 'no': 2276, 'scalar': 91}; clean NO quotes=5920 over 18 ET dates (2026-12-03..2026-12-26); settled yes/no=3694, excluded scalar/void/unmatched=2226; band 85-98c settled n=1271, games=109, dates=17, players=263, hit=0.8993, ask=0.9097, mid=0.8997, feature coverage={'f_usage10': 1.0, 'f_min10': 1.0, 'f_promoter_out_prev': 1.0, 'f_blowout_min_drop': 1.0}.
- **PRA:** prices absent in fs_parlay_legs NBA markets=['ast', 'pts', 'reb', 'tpm'], odds_hist markets=['player_assists', 'player_points', 'player_rebounds', 'player_threes'], Odds API PRA-like markets=[], and quote_time_log KXNBA series=['KXNBA3PT', 'KXNBAAST', 'KXNBAGAME', 'KXNBAPTS', 'KXNBAREB', 'KXNBASPREAD', 'KXNBATOTAL']; PRA verdict = INCONCLUSIVE. Box PRA outcomes are derivable from box scores (rows=91288) but no PRA prices exist.
- **Paid feeds:** not used (Dec 26 2026 09:25 PT snapshots; lookahead ban). **Shadow cache:** shadow_sim rows=9989, dates=10 (2026-12-08..2026-12-21), KXNBAPTS rows=1480; no maker-ROI claim.
- **Fixed split:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen 2023-24..2025-26 fit -> Dec-2026 Kalshi; Nov 28-29 excluded from fitting and scoring; zero gid overlap; all box features shifted pre-game; ET slate dates converted from UTC timestamps; exact ceil taker fee `ceil(7*p*(1-p))/100`, spread<=0.05 (F3) / <=0.06 (historical), DNP scalar/void excluded.
- **Role thresholds (fit on training-season box rows only, n_prior>=8, Nov 28-29 excluded):** F3 tau_usage10=0.0833, tau_usage10_core=0.0611, tau_min_cv10=0.2376, tau_abs_margin_hi=12.8000, tau_abs_margin_lo=3.4000, tau_blow_rate_hi=0.5500, tau_blow_drop_lo=-4.7143; n_train_rows=72134. F1/F2 thresholds and n_train_rows: F1 tau_usage=0.0830 n=21678; F2 tau_usage=0.0833 n=46788. role_locked = low usage (<=q50) & n_prior>=8 & starter_rate10>=0.5 & min10>=18 & min_cv10<=q50; role_locked_core additionally requires usage<=q33; low_usage_le18_minutes = low usage & n_prior>=8 & min10<=18.

## 4. F1/F2 formal booster band and available-band secondary diagnostic
| Fold | Test season | 85-98c real-vig NO legs | Max real-vig NO ask | Formal band status |
|---|---|---:|---:|---|
| F1 | 2024-25 | 0 | 0.7354 | INCONCLUSIVE (no real-vig NO quotes in 85-98c band (required field absent)) |
| F2 | 2025-26 | 0 | 0.7354 | INCONCLUSIVE (no real-vig NO quotes in 85-98c band (required field absent)) |

Secondary diagnostic on the available real-vig NO band (all spread<=0.06, nbooks>=2 real-vig legs; baseline B1_market_close = de-vig median):
| Fold | Cell | Bets | Games | ET dates | Hit | Ask | Hit-ask | Fee-adj ROI | ROI CI gid | ROI CI date | Blowup | d Brier vs B1 | d LL vs B1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| F1 | placebo_all_nba_points_no | 7766 | 434 | 161 | 0.5140 | 0.5181 | -0.0041 | -4.47% | [-6.42%, -2.30%] | [-6.69%, -2.48%] | 0.4860 | 0.0006 | 0.0012 |
| F1 | low_usage_all | 2096 | 427 | 160 | 0.5052 | 0.5182 | -0.0129 | -6.12% | [-10.58%, -1.81%] | [-10.44%, -2.15%] | 0.4948 | 0.0011 | 0.0023 |
| F1 | role_locked_core | 36 | 30 | 29 | 0.5000 | 0.5224 | -0.0224 | -7.81% | [-39.26%, 25.30%] | [-40.55%, 20.84%] | 0.5000 | 0.0040 | 0.0079 |
| F1 | role_locked_low_usage | 392 | 229 | 132 | 0.4898 | 0.5180 | -0.0282 | -8.95% | [-21.08%, 1.98%] | [-19.39%, 2.79%] | 0.5102 | 0.0008 | 0.0015 |
| F1 | role_locked_loose | 730 | 339 | 153 | 0.4808 | 0.5177 | -0.0369 | -10.58% | [-18.57%, -2.32%] | [-18.27%, -3.23%] | 0.5192 | 0.0011 | 0.0021 |
| F1 | low_usage_le18_minutes | 574 | 276 | 140 | 0.5401 | 0.5183 | 0.0218 | 0.34% | [-8.37%, 10.04%] | [-9.00%, 9.10%] | 0.4599 | 0.0051 | 0.0103 |
| F2 | placebo_all_nba_points_no | 7490 | 422 | 158 | 0.5120 | 0.5204 | -0.0084 | -5.26% | [-7.48%, -3.10%] | [-7.38%, -2.92%] | 0.4880 | 0.0000 | 0.0001 |
| F2 | low_usage_all | 2244 | 414 | 157 | 0.5107 | 0.5202 | -0.0095 | -5.46% | [-10.05%, -0.91%] | [-10.03%, -1.01%] | 0.4893 | -0.0004 | -0.0007 |
| F2 | role_locked_core | 61 | 42 | 39 | 0.3770 | 0.5230 | -0.1459 | -30.56% | [-54.62%, -7.02%] | [-57.52%, -4.82%] | 0.6230 | -0.0016 | -0.0033 |
| F2 | role_locked_low_usage | 427 | 234 | 130 | 0.4707 | 0.5188 | -0.0480 | -12.63% | [-23.65%, -1.73%] | [-22.74%, -1.90%] | 0.5293 | -0.0005 | -0.0011 |
| F2 | role_locked_loose | 717 | 321 | 149 | 0.5035 | 0.5190 | -0.0155 | -6.59% | [-14.67%, 1.62%] | [-13.79%, 1.12%] | 0.4965 | -0.0007 | -0.0015 |
| F2 | low_usage_le18_minutes | 624 | 293 | 144 | 0.5160 | 0.5205 | -0.0045 | -4.53% | [-12.97%, 3.52%] | [-12.83%, 3.98%] | 0.4840 | 0.0001 | 0.0002 |

## 5. F3 Dec-2026 KXNBAPTS NO 85-98c booster cells (real Kalshi asks, exact taker fee)
| Cell | Bets | Games | ET dates | Hit | Ask | Hit-ask | Fee | Fee-adj ROI | ROI CI gid | ROI CI date | Blowup | Brier model | Brier mid | d Brier | d LL | Stake $ | P&L $ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| placebo_all_nba_points_no | 1271 | 109 | 17 | 0.8993 | 0.9097 | -0.0104 | 0.0100 | -2.22% | [-3.74%, -0.57%] | [-3.37%, -1.04%] | 0.1007 | 0.0896 | 0.0894 | 0.0002 | 0.0013 | 1168.93 | -25.93 |
| low_usage_all | 379 | 107 | 17 | 0.8997 | 0.9169 | -0.0172 | 0.0100 | -2.93% | [-6.24%, 0.30%] | [-5.30%, -0.94%] | 0.1003 | 0.0894 | 0.0890 | 0.0003 | 0.0021 | 351.31 | -10.31 |
| role_locked_core | 6 | 5 | 5 | 1.0000 | 0.9400 | 0.0600 | 0.0100 | 5.26% | [2.04%, 8.89%] | [1.83%, 8.70%] | 0.0000 | 0.0066 | 0.0068 | -0.0003 | -0.0025 | 5.70 | +0.30 |
| role_locked_low_usage | 81 | 53 | 16 | 0.9136 | 0.9235 | -0.0099 | 0.0100 | -2.13% | [-9.93%, 4.62%] | [-12.20%, 4.47%] | 0.0864 | 0.0809 | 0.0808 | 0.0001 | 0.0034 | 75.61 | -1.61 |
| role_locked_loose | 143 | 76 | 17 | 0.8811 | 0.9239 | -0.0428 | 0.0100 | -5.65% | [-11.74%, -0.30%] | [-12.17%, -0.75%] | 0.1189 | 0.1051 | 0.1046 | 0.0005 | 0.0046 | 133.55 | -7.55 |
| low_usage_le18_minutes | 83 | 49 | 17 | 0.9036 | 0.9088 | -0.0052 | 0.0100 | -1.65% | [-8.70%, 5.06%] | [-8.25%, 4.03%] | 0.0964 | 0.0855 | 0.0852 | 0.0002 | 0.0014 | 76.26 | -1.26 |

Price-band decomposition (F3 settled band):
| Sub-band | Bets | Hit | Ask | Hit-ask | Fee-adj ROI | ROI CI gid | ROI CI date | Blowup |
|---|---:|---:|---:|---:|---:|---|---|---:|
| 0.85-0.90 | 494 | 0.8603 | 0.8705 | -0.0102 | -2.29% | [-5.57%, 0.78%] | [-5.11%, 0.15%] | 0.1397 |
| 0.90-0.95 | 510 | 0.9118 | 0.9197 | -0.0080 | -1.93% | [-4.22%, 0.32%] | [-3.45%, -0.59%] | 0.0882 |
| 0.95-0.98 | 267 | 0.9476 | 0.9630 | -0.0154 | -2.61% | [-5.25%, -0.07%] | [-5.12%, 0.11%] | 0.0524 |

Low-minutes reporting (players averaging <=18 minutes, separately): low_usage_le18_minutes n=83, games=49, dates=17, hit=0.9036, ask=0.9088, ROI=-1.65%, blowup=0.0964. This cell is reported separately and is not a YES trap candidate.

## 6. Veto diagnostics (unvetoed vs vetoed; F3 primary)
| Base cell | Veto | Unv n | Unv hit | Unv ROI | Unv blowup | Vet n | Vet hit | Vet ask | Vet ROI | Vet blowup | Legs removed | Blowup rel removed | Avoided loss $/$ | Foregone profit $/$ | Net delta $/$ | p blowup |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| placebo_all_nba_points_no | high_blowout_game | 1271 | 0.8993 | -2.22% | 0.1007 | 1064 | 0.9051 | 0.9101 | -1.63% | 0.0949 | 16.29% | 0.0574 | 0.0208 | 0.0123 | 0.0085 | 0.3196 |
| placebo_all_nba_points_no | low_blowout_game_opposite_direction | 1271 | 0.8993 | -2.22% | 0.1007 | 897 | 0.8919 | 0.9084 | -2.89% | 0.1081 | 29.43% | -0.0738 | 0.0240 | 0.0222 | 0.0018 | 0.7107 |
| placebo_all_nba_points_no | teammate_out_promotion | 1271 | 0.8993 | -2.22% | 0.1007 | 1089 | 0.8981 | 0.9089 | -2.27% | 0.1019 | 14.32% | -0.0121 | 0.0130 | 0.0103 | 0.0028 | 0.5390 |
| placebo_all_nba_points_no | high_blowout_rate_team | 1271 | 0.8993 | -2.22% | 0.1007 | 1061 | 0.9076 | 0.9099 | -1.34% | 0.0924 | 16.52% | 0.0828 | 0.0232 | 0.0122 | 0.0110 | 0.2482 |
| placebo_all_nba_points_no | player_blowout_minutes_drop | 1271 | 0.8993 | -2.22% | 0.1007 | 961 | 0.8980 | 0.9114 | -2.54% | 0.1020 | 24.39% | -0.0126 | 0.0232 | 0.0203 | 0.0030 | 0.5391 |
| placebo_all_nba_points_no | all_vetoes_high_blowout_or_promo | 1271 | 0.8993 | -2.22% | 0.1007 | 911 | 0.9045 | 0.9095 | -1.63% | 0.0955 | 28.32% | 0.0517 | 0.0316 | 0.0211 | 0.0105 | 0.3431 |
| low_usage_all | high_blowout_game | 379 | 0.8997 | -2.93% | 0.1003 | 310 | 0.9065 | 0.9184 | -2.36% | 0.0935 | 18.21% | 0.0670 | 0.0234 | 0.0134 | 0.0100 | 0.3835 |
| low_usage_all | low_blowout_game_opposite_direction | 379 | 0.8997 | -2.93% | 0.1003 | 264 | 0.8864 | 0.9160 | -4.28% | 0.1136 | 30.34% | -0.1334 | 0.0208 | 0.0212 | -0.0005 | 0.7040 |
| low_usage_all | teammate_out_promotion | 379 | 0.8997 | -2.93% | 0.1003 | 333 | 0.8949 | 0.9168 | -3.44% | 0.1051 | 12.14% | -0.0483 | 0.0077 | 0.0086 | -0.0009 | 0.5839 |
| low_usage_all | high_blowout_rate_team | 379 | 0.8997 | -2.93% | 0.1003 | 333 | 0.9069 | 0.9174 | -2.21% | 0.0931 | 12.14% | 0.0715 | 0.0184 | 0.0086 | 0.0099 | 0.3734 |
| low_usage_all | player_blowout_minutes_drop | 379 | 0.8997 | -2.93% | 0.1003 | 332 | 0.8976 | 0.9171 | -3.18% | 0.1024 | 12.40% | -0.0214 | 0.0103 | 0.0088 | 0.0015 | 0.5376 |
| low_usage_all | all_vetoes_high_blowout_or_promo | 379 | 0.8997 | -2.93% | 0.1003 | 270 | 0.9037 | 0.9184 | -2.66% | 0.0963 | 28.76% | 0.0396 | 0.0311 | 0.0207 | 0.0104 | 0.4336 |
| role_locked_low_usage | high_blowout_game | 81 | 0.9136 | -2.13% | 0.0864 | 75 | 0.9333 | 0.9243 | -0.10% | 0.0667 | 7.41% | 0.2286 | 0.0247 | 0.0044 | 0.0204 | 0.3224 |
| role_locked_low_usage | low_blowout_game_opposite_direction | 81 | 0.9136 | -2.13% | 0.0864 | 49 | 0.8980 | 0.9227 | -3.72% | 0.1020 | 39.51% | -0.1808 | 0.0247 | 0.0259 | -0.0012 | 0.6139 |
| role_locked_low_usage | teammate_out_promotion | 81 | 0.9136 | -2.13% | 0.0864 | 73 | 0.9041 | 0.9233 | -3.13% | 0.0959 | 9.88% | -0.1096 | -0.0000 | 0.0069 | -0.0069 | 0.5800 |
| role_locked_low_usage | high_blowout_rate_team | 81 | 0.9136 | -2.13% | 0.0864 | 75 | 0.9200 | 0.9240 | -1.50% | 0.0800 | 7.41% | 0.0743 | 0.0128 | 0.0054 | 0.0074 | 0.4428 |
| role_locked_low_usage | player_blowout_minutes_drop | 81 | 0.9136 | -2.13% | 0.0864 | 58 | 0.8966 | 0.9259 | -4.20% | 0.1034 | 28.40% | -0.1970 | 0.0119 | 0.0208 | -0.0089 | 0.6302 |
| role_locked_low_usage | all_vetoes_high_blowout_or_promo | 81 | 0.9136 | -2.13% | 0.0864 | 67 | 0.9254 | 0.9242 | -0.94% | 0.0746 | 17.28% | 0.1365 | 0.0247 | 0.0112 | 0.0135 | 0.3970 |
| low_usage_le18_minutes | high_blowout_game | 83 | 0.9036 | -1.65% | 0.0964 | 69 | 0.9130 | 0.9084 | -0.58% | 0.0870 | 16.87% | 0.0978 | 0.0244 | 0.0127 | 0.0117 | 0.4210 |
| low_usage_le18_minutes | low_blowout_game_opposite_direction | 83 | 0.9036 | -1.65% | 0.0964 | 58 | 0.8793 | 0.9105 | -4.48% | 0.1207 | 30.12% | -0.2522 | 0.0123 | 0.0271 | -0.0148 | 0.6730 |
| low_usage_le18_minutes | teammate_out_promotion | 83 | 0.9036 | -1.65% | 0.0964 | 72 | 0.9028 | 0.9101 | -1.89% | 0.0972 | 13.25% | -0.0087 | 0.0117 | 0.0115 | 0.0001 | 0.5070 |
| low_usage_le18_minutes | high_blowout_rate_team | 83 | 0.9036 | -1.65% | 0.0964 | 70 | 0.9000 | 0.9100 | -2.17% | 0.1000 | 15.66% | -0.0375 | 0.0118 | 0.0136 | -0.0018 | 0.5296 |
| low_usage_le18_minutes | player_blowout_minutes_drop | 83 | 0.9036 | -1.65% | 0.0964 | 80 | 0.9125 | 0.9094 | -0.75% | 0.0875 | 3.61% | 0.0922 | 0.0123 | 0.0030 | 0.0093 | 0.4228 |
| low_usage_le18_minutes | all_vetoes_high_blowout_or_promo | 83 | 0.9036 | -1.65% | 0.0964 | 59 | 0.9153 | 0.9110 | -0.63% | 0.0847 | 28.92% | 0.1208 | 0.0361 | 0.0240 | 0.0121 | 0.4063 |

Veto interpretation: both directions are tested (`high_blowout_game` veto vs `low_blowout_game_opposite_direction` veto) plus teammate-out promotion, team blowout rate and player blowout minutes drop. In F3 the high-blowout veto removes few role-locked legs and raises hit/ROI slightly (role_locked_low_usage unvetoed ROI -2.13% -> vetoed -0.10%), but it remains negative after fee and is not multiplicity-significant; the opposite-direction and promo vetoes do not create a robust edge. No veto lowers blowup rate significantly with non-lower ROI and n>=50 under BH/Holm.

## 7. Feature discovery: new strictly-prior candidate variables (walk-forward OOS, BH/Holm)
New variables are built only from prior box rows (shifted pre-game) and tested by adding each to BASE_FEATS in a market-offset logistic model (offset = logit of B1/Kalshi mid) and scoring OOS on F3 band and F1/F2 available real-vig band. Negative d_brier/d_logloss = improvement.
| Fold | New variable | Description | Test n | Coverage | d Brier | d LL | p Brier | q BH | q Holm |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| F3 | short_roll_pts_surge | pts/36 last 3 games minus last 15 games (short-roll scoring surge) | 1271 | 1.0000 | 0.0000 | 0.0000 | 0.6780 | 1.0000 | 1.0000 |
| F3 | teammate_usage_concentration | sum of two highest prior-10-game teammate usage shares | 1271 | 1.0000 | -0.0000 | -0.0000 | 0.1650 | 1.0000 | 1.0000 |
| F3 | primary_scorer_out_prev | indicator a top-2 prior-usage teammate missed the prior team game | 1271 | 1.0000 | 0.0000 | 0.0000 | 0.7530 | 1.0000 | 1.0000 |
| F3 | rim_shot_diet | prior-10-game share of FGA inside the arc (shot-diet geometry) | 1271 | 1.0000 | -0.0000 | -0.0000 | 0.0580 | 1.0000 | 1.0000 |
| F3 | blowout_minutes_drop | prior-20-game minutes drop in |margin|>=12 vs |margin|<8 games | 1271 | 1.0000 | 0.0000 | 0.0001 | 0.9750 | 1.0000 | 1.0000 |
| F1 | short_roll_pts_surge | pts/36 last 3 games minus last 15 games (short-roll scoring surge) | 7766 | 0.9990 | 0.0002 | 0.0003 | 0.8970 | 1.0000 | 1.0000 |
| F1 | teammate_usage_concentration | sum of two highest prior-10-game teammate usage shares | 7766 | 1.0000 | 0.0002 | 0.0004 | 0.9610 | 1.0000 | 1.0000 |
| F1 | primary_scorer_out_prev | indicator a top-2 prior-usage teammate missed the prior team game | 7766 | 1.0000 | 0.0000 | 0.0000 | 0.6420 | 1.0000 | 1.0000 |
| F1 | rim_shot_diet | prior-10-game share of FGA inside the arc (shot-diet geometry) | 7766 | 0.9990 | 0.0001 | 0.0003 | 0.8850 | 1.0000 | 1.0000 |
| F1 | blowout_minutes_drop | prior-20-game minutes drop in |margin|>=12 vs |margin|<8 games | 7766 | 0.9842 | -0.0000 | -0.0000 | 0.4200 | 1.0000 | 1.0000 |
| F2 | short_roll_pts_surge | pts/36 last 3 games minus last 15 games (short-roll scoring surge) | 7490 | 0.9983 | -0.0000 | -0.0000 | 0.4520 | 1.0000 | 1.0000 |
| F2 | teammate_usage_concentration | sum of two highest prior-10-game teammate usage shares | 7490 | 1.0000 | 0.0000 | 0.0000 | 0.5910 | 1.0000 | 1.0000 |
| F2 | primary_scorer_out_prev | indicator a top-2 prior-usage teammate missed the prior team game | 7490 | 1.0000 | -0.0000 | 0.0000 | 0.5110 | 1.0000 | 1.0000 |
| F2 | rim_shot_diet | prior-10-game share of FGA inside the arc (shot-diet geometry) | 7490 | 0.9980 | 0.0001 | 0.0001 | 0.8640 | 1.0000 | 1.0000 |
| F2 | blowout_minutes_drop | prior-20-game minutes drop in |margin|>=12 vs |margin|<8 games | 7490 | 0.9844 | 0.0001 | 0.0002 | 0.9030 | 1.0000 | 1.0000 |

Feature-discovery tests: F3 10 tests (5 vars x Brier/log-loss) plus veto/cell families; F1/F2 20 new-var tests. No new variable passes BH or Holm at q<=0.05 in any fold.

## 8. Multiplicity, score and ROI test summary
| Family | Tests | BH<=0.05 | Holm<=0.05 | Min raw p | Min BH q | Min Holm p |
|---|---:|---:|---:|---:|---:|---:|
| F3 primary (cells+vetoes+newvars) | 100 | 1 | 1 | 0.0000 | 0.0000 | 0.0000 |
| F1/F2 secondary (cells+vetoes+newvars) | 200 | 0 | 0 | 0.0510 | 1.0000 | 1.0000 |

F3 family counts={'cell_roi': 6, 'cell_score': 12, 'veto_blowup_lift': 24, 'veto_roi': 24, 'veto_score': 24, 'newvar_modeladd': 10}; F1/F2 family counts={'hist_cell_roi': 12, 'hist_cell_score': 24, 'veto_blowup_lift': 48, 'veto_roi': 48, 'veto_score': 48, 'newvar_modeladd': 20}. Every cell tested is included in the BH/Holm correction; F3 has 1 BH/Holm-passing test (role_locked_core ROI, n=6, 6/6 hits, excluded by the n>=50 floor); F1/F2 has 0 BH/Holm-passing tests; no cell with n>=50 passes q<=0.05.

## 9. Maker adverse-selection diagnostic, frozen evaluator and blind recompute
- Maker diagnostic only (no maker-ROI claim): rows_shadow=9989, shadow_dates=10 (2026-12-08..2026-12-21), matched_rows=169, matched_dates=7, matched_gids=44, maker_claim=False; cells={"PLACEBO_ALL_MATCHED": {"n_matched": 169, "dates": 7, "games": 44, "mean_ask": 0.9042603550295858, "hit": 0.893491124260355, "L_bid": {"n_fill": 11, "fill_rate": 0.0650887573964497, "y_fill": 0.8181818181818182, "y_all": 0.893491124260355, "adverse_vs_all": -0.07530930607853681, "roi_fill_ceil": -0.10179640718562873, "roi_uncond_ceil": -0.0013887970372330038, "ci_date": [-0.28811936337053246, 0.09589041095890408], "ci_gid": [-0.3970146178274466, 0.09890109890109887]}, "L_1c": {"n_fill": 46, "fill_rate": 0.27218934911242604, "y_fill": 0.9130434782608695, "y_all": 0.893491124260355, "adverse_vs_all": 0.01955235400051447, "roi_fill_ceil": 0.003104848340100303, "roi_uncond_ceil": -0.00807987913026343, "ci_date": [-0.04072100356563864, 0.09744435180272365], "ci_gid": [-0.09302472262880417, 0.07893434176838104]}}, "ROLE_LOCKED_MATCHED": {"n_matched": 8, "note": "insufficient matched"}, "LOW_USAGE_LE18_MATCHED": {"n_matched": 10, "note": "insufficient matched"}}.
- Frozen evaluator: ran=True, returncode=0, summary={"n": 1271, "hit_rate": 0.8992918961447679, "brier": 0.08956785540566797, "log_loss": 0.3208090398702388, "brier_market": 0.08926467348544453, "brier_skill_vs_market": -0.0033964379007433987, "roi_post_fee": -0.02218267988673402, "roi_post_fee_boot95_cluster": [-0.03921924662794413, -0.006779292575290095], "p_value_roi_post_fee_le0": 0.999000999000999, "date_min": "2026-12-03 00:00:00+00:00", "date_max": "2026-12-25 00:00:00+00:00"}; blind recompute returncode=0, summary={"blocks": [], "notes": [], "edge_notes": ["brier_skill_vs_market -0.00339644 <= 0: claims reproduce but the model does not beat the market price on Brier; not promotable"], "recomputed": {"n": 1271, "hit_rate": 0.8992918961447679, "brier": 0.08956785540566797, "log_loss": 0.3208090398702388, "roi_post_fee": -0.02218267988673402, "roi_post_fee_boot95_cluster": [-0.03921924662794413, -0.006779292575290095], "p_value_roi_post_fee_le0": 0.999000999000999, "date_min": "2026-12-03 00:00:00+00:00", "date_max": "2026-12-25 00:00:00+00:00"}, "promotion_edge": "FAIL", "status": null}.

## 10. Pass/fail gate and final verdict
| Gate component | Result | Evidence |
|---|---|---|
| F1/F2 formal 85-98c real-vig coverage | INCONCLUSIVE | 0 real-vig NO legs in band; max real-vig NO ask 0.7354 |
| PRA prices | INCONCLUSIVE | no PRA market/series in fs_parlay_legs, odds_hist, Odds API close, quote_time_log |
| F3 coverage | PASS | n=1271, games=109, ET dates=17; global matched tickers=30964 |
| F3 fee-adjusted taker ROI > 0 with clustered CI lower >0 and BH q<=0.05 | FAIL | role_locked_low_usage ROI -2.13%, CI gid [-9.93%, 4.62%], CI date [-12.20%, 4.47%]; n>=50 ROI-pass cells=[]; role_locked_core n=6 passes ROI/BH but fails n>=50 floor |
| Beat Kalshi mid F3 on Brier/log-loss OOS | FAIL | role_locked_low_usage d_brier=0.0001, d_logloss=0.0034; score-pass cells=[] |
| Beat B1_market_close F1/F2 OOS | INCONCLUSIVE/FAIL | formal band absent; secondary available-band role cells ROI negative and no d_brier improvement |
| Veto risk improvement without lowering ROI (BH q<=0.05) | FAIL | veto-risk-pass=[]; no significant blowup lift with non-lower ROI and n>=50 |
| **EDGE** | **False** | Requires all components; F1/F2 formal and PRA absent plus F3 ROI/score fail |
| **DEPLOYABLE FIX** | **False** | Requires dual-baseline significant improvement under multiplicity; none |
| **VERDICT** | **INCONCLUSIVE** | F1/F2 formal + PRA required fields absent -> INCONCLUSIVE overall; F3 independently NO EDGE |

## 11. Artifacts, guardrails and hygiene
- Script: `research/freebuff_runs/fbq807_ee_t2_nba_low_usage_points_pra_no_ceiling.py`; report: `research/freebuff_runs/fbq807_ee_t2_nba_low_usage_points_pra_no_ceiling.md`; metrics: `research/freebuff_runs/fbq807_ee_t2_nba_low_usage_points_pra_no_ceiling.json`.
- OOS predictions (`research/freebuff_runs/fbq807_ee_t2_nba_low_usage_points_pra_no_ceiling_preds.csv`) were generated with date, gid, ask, p_model, p_market, p_b1, kalshi_mid, outcome, fold (F3 primary + F1/F2 secondary) and passed through frozen evaluator/blind recompute; because verdict is not EDGE/DEPLOYABLE FIX the raw prediction panel and work directory were deleted per FBQ-667/disk hygiene. Compact eval summaries are embedded in the JSON/MD.
- Guardrails: odds_hist.db opened read-only `?mode=ro`; no writes to any database; no master.db/pm.db/snapshots.db/-wal/-shm access; no recursive grep over data/; translated_main_fair rows used=0; exact ceil taker fee; real Kalshi asks and real-vig consensus main; DNP scalar settlements excluded; ET slate dates from UTC; spread<=0.05/0.06; no paid-feed data; no SGP/RFQ smear; no maker-ROI claim (diagnostic only); no bets/APIs/secrets/live wiring; no git commit/push; no git-tracked report overwritten.
