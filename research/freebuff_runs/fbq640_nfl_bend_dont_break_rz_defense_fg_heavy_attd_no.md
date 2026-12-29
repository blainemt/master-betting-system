# FBQ-640: NFL Bend-Don't-Break Red-Zone Defenses (High Midfield Yards, Low RZ TD%) -> Yards YES + ATTD NO Divergence

Research only. Zero live wiring. Read-only inputs. Local Python/NumPy/SciPy/DuckDB compute.
Generated: 2026-12-26T04:12:50.664772+00:00

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 1. Pass/Fail Gate

| Gate | Result | Evidence |
|---|---|---|
| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (clustered CI, BH q<=0.05) | **False** | strict variant pass={'M_PLATT': False, 'M_CLEAN': False, 'M_BD': False, 'M_BD_CREATIVE': False}; Kalshi mid unavailable for F1/F2 |
| Beats Kalshi mid F1/F2 & F3 | **False** | historical NFL prop Kalshi mid absent; quote_time_log NFL props rows=0; F3 yardage gate=False; ATTD gate=False |
| Positive net-of-fee real-ask ROI on 15+ ET-date Dec-2026 F3 | **False** | global Dec-2026 ET dates=24; NFL prop rows=0; NFL ATTD=0; supplementary real asks matched n=87 over 3 ET dates (Nov 2026, <15, non-certifying) |
| Fill-conditional maker AS / ROI | **Not eligible** | shadow_sim rows=9989, NFL rows=0 |
| **Final verdict** | **NO EDGE** | formal cells=124, BH q<=0.05=62, Holm<=0.05=0 |

## 2. Coverage & CoS-064 Guardrails

- Yardage real-vig panel rows=31219 by season={'2023': 9474, '2024': 10167, '2025': 11578}, markets={'player_reception_yds': 21114, 'player_rush_yds': 10105}; ask=1/over_decimal; B1_market_close=real-vig consensus_main `market_p`; translated_main_fair rows used=0; gameday match=1.0000; book overround p95=0.0776; Nov 28-29 excluded rows=0.
- ATTD outcome-only panel rows=45272 by season={2020: 5909, 2021: 6771, 2022: 6776, 2023: 6788, 2024: 6770, 2025: 6835, 2026: 5423}; ATTD rate by season={'2020': 0.18463360974784226, '2021': 0.1643774922463447, '2022': 0.15304014167650531, '2023': 0.15321154979375368, '2024': 0.16322008862629248, '2025': 0.1606437454279444, '2026': 0.1637470035035958}; Nov 28-29 excluded rows=0.
- PBP 2023-2026 coverage={'2023': {'rows': 47399, 'games': 272}, '2024': {'rows': 47274, 'games': 272}, '2025': {'rows': 46452, 'games': 272}, '2026': {'rows': 38996, 'games': 224}}; def game rows=2080; weekly full-field defense proxy rows=3660 (2020-2026; no 2020-2022 PBP locally).
- F3 global Dec-2026 coverage: quote_time_log pregame leg-sides=132588 over 24 ET dates (2026-12-03 00:00:00..2026-12-26 00:00:00); results.jsonl rows=30802; global gate(15+ dates, 23k+ legs)=True; ET conversion America/New_York from game_start_utc.
- NFL F3: quote_time_log NFL rows=124462 series={'KXNFLSPREAD': 68518, 'KXNFLTOTAL': 50616, 'KXNFLGAME': 5328}; NFL prop rows=0; KXNFLTD rows=0; results.jsonl NFL rows=0 / prop rows=0 / KXNFLTD=0; clean kalshi_2026={'n_rows': 3725, 'n_dates': 5, 'dates': ['2026-12-24', '2026-12-25', '2026-12-26', '2026-12-27', '2026-12-28'], 'markets': {'player_reception_yds': 1723, 'player_receptions': 989, 'player_rush_yds': 726, 'player_pass_yds': 287}, 'outcomes_nonnull': 0, 'gate_15_dates': False, 'has_outcomes': False}.
- Historical odds_hist NFL markets={'player_reception_yds': 63984, 'player_receptions': 57351, 'player_rush_yds': 23357}; touchdown/ATTD rows=0; B1_market_close yardage available=True.
- Supplementary real Kalshi NFL props from data/real_bets: raw rows=654, after spread<=0.05/dedupe=88, matched outcomes=87, ET dates=3 ['2026-11-22', '2026-11-25', '2026-11-27'], hit=0.9540, mean ask=0.9257, post-fee ROI=0.0189, KXNFLTD rows=55; **non-certifying (Nov, <15 dates; Nov 28-29 excluded)**.

## 3. Features & Strict Causal Construction

- Yardage clean features (41): prior-only EWM usage/yardage/share/snap/route/team/opponent EPA + game context + position dummies.
- PBP bend-don't-break features (8): opponent pregame EWM priors of RZ TD rate, RZ FG rate, RZ drive rate, between-20s yards/play, total yards/play, EPA/play, explosive rate, plus fold-train-weighted RZ-TD-suppression residual `opp_bd_resid_P` = prior RZ TD rate - E[prior RZ TD rate | bend basis], fit only on train seasons.
- Creative t2735u yardage interactions (10): t2735u_opp_bd_x_yardrole, t2735u_opp_bd_x_rzusage, t2735u_opp_rzfg_x_rzusage, t2735u_opp_midyds_x_adot, t2735u_opp_bd_x_isRB, t2735u_opp_bd_x_isWR, t2735u_opp_bd_x_isTE, t2735u_opp_bd_x_implied, t2735u_opp_bd_x_script, t2735u_opp_midyds_x_teampass.
- Weekly 2020-2026 proxy priors (8): opponent prior yards/TDs/pass/rush/plays/ypp/TD-per-play and fold-train TD-suppression residual.
- ATTD base (25) and creative t2735u (9): attd_t2735u_bd_x_touches, attd_t2735u_bd_x_yards, attd_t2735u_bd_x_carries, attd_t2735u_bd_x_targets, attd_t2735u_bd_x_isRB, attd_t2735u_bd_x_isWR, attd_t2735u_bd_x_isTE, attd_t2735u_rzfg_x_touches, attd_t2735u_midyds_x_rec.
- All rolling features use strictly prior games (shift(1) EWM or pregame decayed state); residuals refit on train fold only; zero gid overlap between train/test.

## 4. Yardage F1/F2 Walk-Forward OOS vs B1_market_close

`delta = B1_market_close - model`; positive is better. B=2000 gid/date clustered bootstrap; Kalshi mid F1/F2 unavailable.

| Fold | Subset | Variant | n | games | Brier mkt | Brier model | dBrier [gid CI] | p_gid | q_BH | dLogLoss [gid CI] | p_gid | ECE |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | all_35_65 | M_PLATT | 9313 | 193 | 0.2491 | 0.2491 | -0.0000 [-0.0001, 0.0000] | 0.86507 | 0.9780 | -0.0001 [-0.0002, 0.0001] | 0.83658 | 0.0089 |
| F1 | all_35_65 | M_CLEAN | 9313 | 193 | 0.2491 | 0.2512 | -0.0021 [-0.0045, 0.0002] | 0.96202 | 0.9780 | -0.0043 [-0.0093, 0.0005] | 0.95752 | 0.0300 |
| F1 | all_35_65 | M_BD | 9313 | 193 | 0.2491 | 0.2515 | -0.0025 [-0.0050, -0.0001] | 0.98201 | 0.9780 | -0.0051 [-0.0105, -0.0001] | 0.97801 | 0.0358 |
| F1 | all_35_65 | M_BD_CREATIVE | 9313 | 193 | 0.2491 | 0.2515 | -0.0024 [-0.0049, -0.0001] | 0.98001 | 0.9780 | -0.0050 [-0.0105, 0.0001] | 0.97301 | 0.0379 |
| F1 | modal_35_65 | M_PLATT | 3407 | 193 | 0.2498 | 0.2498 | -0.0000 [-0.0001, 0.0000] | 0.67166 | 0.8611 | -0.0000 [-0.0001, 0.0001] | 0.64618 | 0.0099 |
| F1 | modal_35_65 | M_CLEAN | 3407 | 193 | 0.2498 | 0.2512 | -0.0014 [-0.0037, 0.0007] | 0.91304 | 0.9780 | -0.0030 [-0.0076, 0.0016] | 0.90005 | 0.0267 |
| F1 | modal_35_65 | M_BD | 3407 | 193 | 0.2498 | 0.2516 | -0.0018 [-0.0043, 0.0004] | 0.94803 | 0.9780 | -0.0038 [-0.0088, 0.0011] | 0.93103 | 0.0307 |
| F1 | modal_35_65 | M_BD_CREATIVE | 3407 | 193 | 0.2498 | 0.2516 | -0.0018 [-0.0042, 0.0005] | 0.94003 | 0.9780 | -0.0037 [-0.0085, 0.0013] | 0.92704 | 0.0369 |
| F2 | all_35_65 | M_PLATT | 11546 | 195 | 0.2495 | 0.2495 | 0.0001 [0.0000, 0.0002] | 0.02349 | 0.0600 | 0.0002 [-0.0000, 0.0003] | 0.02599 | 0.0201 |
| F2 | all_35_65 | M_CLEAN | 11546 | 195 | 0.2495 | 0.2497 | -0.0002 [-0.0021, 0.0018] | 0.57971 | 0.8098 | -0.0004 [-0.0043, 0.0031] | 0.59020 | 0.0281 |
| F2 | all_35_65 | M_BD | 11546 | 195 | 0.2495 | 0.2494 | 0.0001 [-0.0019, 0.0022] | 0.45027 | 0.7899 | 0.0002 [-0.0038, 0.0041] | 0.47826 | 0.0225 |
| F2 | all_35_65 | M_BD_CREATIVE | 11546 | 195 | 0.2495 | 0.2496 | -0.0000 [-0.0021, 0.0021] | 0.52224 | 0.8098 | -0.0002 [-0.0043, 0.0038] | 0.53723 | 0.0258 |
| F2 | modal_35_65 | M_PLATT | 3600 | 195 | 0.2496 | 0.2496 | 0.0000 [-0.0000, 0.0001] | 0.07746 | 0.1413 | 0.0001 [-0.0000, 0.0002] | 0.08046 | 0.0292 |
| F2 | modal_35_65 | M_CLEAN | 3600 | 195 | 0.2496 | 0.2497 | -0.0001 [-0.0018, 0.0017] | 0.56522 | 0.8098 | -0.0003 [-0.0038, 0.0029] | 0.57621 | 0.0251 |
| F2 | modal_35_65 | M_BD | 3600 | 195 | 0.2496 | 0.2496 | 0.0000 [-0.0019, 0.0019] | 0.49925 | 0.7929 | 0.0000 [-0.0037, 0.0035] | 0.51524 | 0.0200 |
| F2 | modal_35_65 | M_BD_CREATIVE | 3600 | 195 | 0.2496 | 0.2498 | -0.0002 [-0.0021, 0.0018] | 0.58171 | 0.8098 | -0.0004 [-0.0041, 0.0033] | 0.58821 | 0.0255 |

## 5. ATTD Outcome-Only Mechanism Walk-Forward (No Market Baseline)

No historical real-vig or Kalshi ATTD market exists; deltas are vs fold-train position-shrunk base rate (non-certifying calibration/mechanism evidence).

| Fold | Variant | n | games | Hit | Brier base | Brier model | dBrier [gid CI] | p_gid | dLogLoss | p_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | M_ATTD_WEEKLY | 6770 | 272 | 0.1632 | 0.1342 | 0.1189 | 0.0153 [0.0126, 0.0182] | 0.00050 | 0.0534 | 0.00050 |
| F1 | M_ATTD_PBP | 6770 | 272 | 0.1632 | 0.1342 | 0.1191 | 0.0151 [0.0123, 0.0180] | 0.00050 | 0.0529 | 0.00050 |
| F1 | M_ATTD_CREATIVE | 6770 | 272 | 0.1632 | 0.1342 | 0.1196 | 0.0147 [0.0118, 0.0175] | 0.00050 | 0.0513 | 0.00050 |
| F2 | M_ATTD_WEEKLY | 6835 | 272 | 0.1606 | 0.1333 | 0.1200 | 0.0133 [0.0105, 0.0161] | 0.00050 | 0.0478 | 0.00050 |
| F2 | M_ATTD_PBP | 6835 | 272 | 0.1606 | 0.1333 | 0.1199 | 0.0134 [0.0106, 0.0161] | 0.00050 | 0.0481 | 0.00050 |
| F2 | M_ATTD_CREATIVE | 6835 | 272 | 0.1606 | 0.1333 | 0.1200 | 0.0133 [0.0106, 0.0161] | 0.00050 | 0.0482 | 0.00050 |
| WF2021 | M_ATTD_WEEKLY | 6771 | 272 | 0.1644 | 0.1355 | 0.1237 | 0.0118 [0.0092, 0.0143] | 0.00050 | 0.0417 | 0.00050 |
| WF2022 | M_ATTD_WEEKLY | 6776 | 271 | 0.1530 | 0.1283 | 0.1161 | 0.0122 [0.0099, 0.0146] | 0.00050 | 0.0430 | 0.00050 |
| WF2023 | M_ATTD_WEEKLY | 6788 | 272 | 0.1532 | 0.1278 | 0.1130 | 0.0149 [0.0129, 0.0169] | 0.00050 | 0.0517 | 0.00050 |
| WF2024 | M_ATTD_WEEKLY | 6770 | 272 | 0.1632 | 0.1342 | 0.1185 | 0.0157 [0.0134, 0.0181] | 0.00050 | 0.0542 | 0.00050 |
| WF2025 | M_ATTD_WEEKLY | 6835 | 272 | 0.1606 | 0.1332 | 0.1194 | 0.0138 [0.0114, 0.0163] | 0.00050 | 0.0490 | 0.00050 |

## 6. Divergence / Independent Product & Gaussian Copula Combo

- F1: matched train=9386 test=9255, rho=-0.2826, joint hit=0.2993, Brier ind/cop/B1combo=0.20986/0.20708/0.22164, LogLoss imp/cop/B1combo=0.60962/0.60463/0.63568, corr(BD_resid,yards_over)=0.0081, corr(BD_resid,TD)=0.0320.
- F2: matched train=19491 test=11462, rho=-0.2997, joint hit=0.2978, Brier ind/cop/B1combo=0.20933/0.20619/0.22147, LogLoss imp/cop/B1combo=0.60757/0.60111/0.63543, corr(BD_resid,yards_over)=0.0145, corr(BD_resid,TD)=-0.0113.
- Formal cells total=124; BH q<=0.05=62; Holm<=0.05=0.
- Top 10 formal cells by point delta:
| Cell | Family | Fold | Variant | Subset | Metric | Cluster | n | point | 95% CI | p | q_BH | p_Holm |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ATTD_EXP/WF2024/M_ATTD_WEEKLY/all/logloss/date | attd_expanding | WF2024 | M_ATTD_WEEKLY | all | logloss | date | 6770 | 0.0542 | [0.0481, 0.0603] | 0.00050 | 0.0011 | 0.06197 |
| ATTD_EXP/WF2024/M_ATTD_WEEKLY/all/logloss/gid | attd_expanding | WF2024 | M_ATTD_WEEKLY | all | logloss | gid | 6770 | 0.0542 | [0.0474, 0.0608] | 0.00050 | 0.0011 | 0.06197 |
| ATTD/F1/M_ATTD_WEEKLY/all/logloss/gid | attd_mechanism | F1 | M_ATTD_WEEKLY | all | logloss | gid | 6770 | 0.0534 | [0.0458, 0.0612] | 0.00050 | 0.0011 | 0.06197 |
| ATTD/F1/M_ATTD_WEEKLY/all/logloss/date | attd_mechanism | F1 | M_ATTD_WEEKLY | all | logloss | date | 6770 | 0.0534 | [0.0460, 0.0605] | 0.00050 | 0.0011 | 0.06197 |
| ATTD/F1/M_ATTD_PBP/all/logloss/date | attd_mechanism | F1 | M_ATTD_PBP | all | logloss | date | 6770 | 0.0529 | [0.0459, 0.0599] | 0.00050 | 0.0011 | 0.06197 |
| ATTD/F1/M_ATTD_PBP/all/logloss/gid | attd_mechanism | F1 | M_ATTD_PBP | all | logloss | gid | 6770 | 0.0529 | [0.0449, 0.0610] | 0.00050 | 0.0011 | 0.06197 |
| ATTD_EXP/WF2023/M_ATTD_WEEKLY/all/logloss/gid | attd_expanding | WF2023 | M_ATTD_WEEKLY | all | logloss | gid | 6788 | 0.0517 | [0.0455, 0.0579] | 0.00050 | 0.0011 | 0.06197 |
| ATTD_EXP/WF2023/M_ATTD_WEEKLY/all/logloss/date | attd_expanding | WF2023 | M_ATTD_WEEKLY | all | logloss | date | 6788 | 0.0517 | [0.0450, 0.0586] | 0.00050 | 0.0011 | 0.06197 |
| ATTD/F1/M_ATTD_CREATIVE/all/logloss/gid | attd_mechanism | F1 | M_ATTD_CREATIVE | all | logloss | gid | 6770 | 0.0513 | [0.0429, 0.0592] | 0.00050 | 0.0011 | 0.06197 |
| ATTD/F1/M_ATTD_CREATIVE/all/logloss/date | attd_mechanism | F1 | M_ATTD_CREATIVE | all | logloss | date | 6770 | 0.0513 | [0.0432, 0.0588] | 0.00050 | 0.0011 | 0.06197 |

## 7. F3 Dec-2026 Real Kalshi Asks & Maker Simulation

- Full 15+ ET-date Dec-2026 real Kalshi NFL prop/ATTD ask panel **unavailable**: quote_time_log NFL props=0, NFL ATTD KXNFLTD=0; results.jsonl NFL props=0, KXNFLTD=0; clean kalshi_2026 dates=['2026-12-24', '2026-12-25', '2026-12-26', '2026-12-27', '2026-12-28'] no outcomes.
- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: rows=9989, dates=10, sports={'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, NFL rows=0; available=False. No maker ROI/|Delta_AS| claim is made.

## 8. Verification (frozen_evaluator + blind_recompute)

- p_market = B1_market_close (real-vig consensus_main fair probability); executable ask_over stored separately in JSON cells; frozen ROI fields are not claimable at fair price. Calibration/OOS comparison only.
- frozen_evaluator rows=20859 metrics={'n': 20859, 'n_priced': 20859, 'hit_rate': 0.4858334531856752, 'brier_model': 0.2503394114856937, 'brier_market': 0.24932795183508522, 'brier_skill_vs_market': -0.00405674391163946, 'log_loss': 0.693970165192253, 'ece_10bin': 0.0250456384143088}; blind_recompute=REPRO_OK_NO_EDGE; temporary prediction/eval dumps deleted.

## 9. Diagnosis

- Strict causal bend-don't-break residual was built from fold-train-only weighted residual fits, with zero gid overlap and chronological splits.
- Yardage F1/F2 is compared strictly to real-vig `B1_market_close` (`market_p`) with B=2000 gid/date clustered bootstrap and BH/Holm across all formal cells; historical Kalshi mid for NFL props is absent locally so the mandatory dual-baseline gate cannot pass.
- The 2020-2025 ATTD leg is outcome-only mechanism evidence because no historical real-vig/Kalshi ATTD market exists; ATTD F3 15+ ET-date asks are absent.
- No certifying positive real-ask F3 ROI or maker fill-conditional estimate is available; verdict is NO EDGE under the Pass/Fail gate.
