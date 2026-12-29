# FBQ-468: Opponent 3PA-Rate x Long-Rebound Guard/Wing Coupling & Center Rebound Cannibalization Copula
Generated: 2026-12-24T22:02:47.792848-05:00 | Seed: 4682026 | B=2000 | Verdict: **NO EDGE**

## Objective & Hypothesis
- High-3PA opponents generate long rebounds that shift rebound share from centers to guards/wings and couple opponent 3PM-NO with wing REB-YES; test whether Kalshi RFQ misprices guard-REB + opp-3PM-NO same-game pairs.
- Counter-hypothesis: any coupling is small relative to vig/RFQ haircut and market fair product B1 is already well calibrated.

## Data & Fixed Split
- Historical F1/F2 (real-vig `consensus_main` ONLY): rows=147,886; banned `translated_main_fair` rows=631,421; fair==ask rate=0.0000; featured reb=18,724, tpm=16,876.
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files=486, quote rows=2,934,108, settled ticker-sides Dec-2026 ET dates=19, valid settled ticker-sides=57,444; NBA prop tickers=7,378 across 16 ET dates; T-60m entry ticker-sides=14,605; main-line tickers=2,504; box-match=100% for matched lines, DNP excluded=0, unmatched=0.
- Forward-leg coverage audit: Dec-2026 `fs_parlay_forward_legs.parquet` all-sport legs=24,064 over 16 ET dates; NBA legs=7,280 over 15 dates; Gate(15+ ET dates & 23k+ legs)=True; NBA prop dates=16.
- Fixed WF: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 (16 ET dates, 104 games). Zero gid/date overlap asserted; Nov 28-29 excluded.
- ET slate_date joins everywhere: UTC `game_start_utc`/box timestamps converted to America/New_York before joins; never sliced raw UTC dates.

## Empirical Shot-Diet / Box-Score Coupling
- Team-game regressions (cluster bootstrap by game, B=2000): realized opponent 3PA rate and strictly prior causal opponent 3PA rate vs wing/center rebound share.
- **historical_2023_24_to_2025_26** (team-games=7,386, games=3693, dates=490):
  - wing_share_vs_opp_real_tpa_rate: n=7386, r=-0.0142 CI=[-0.0373, 0.0098], slope/1SD=-0.0021 CI=[-0.0056, 0.0015], high-low=-0.0019 CI=[-0.0100, 0.0064]
  - center_share_vs_opp_real_tpa_rate: n=7386, r=0.0142 CI=[-0.0079, 0.0383], slope/1SD=0.0021 CI=[-0.0012, 0.0057], high-low=0.0019 CI=[-0.0063, 0.0105]
  - wing_share_vs_opp_real_miss3: n=7386, r=-0.0232 CI=[-0.0461, 0.0000], slope/1SD=-0.0035 CI=[-0.0069, 0.0000], high-low=-0.0092 CI=[-0.0180, -0.0006]
  - center_share_vs_opp_real_miss3: n=7386, r=0.0232 CI=[-0.0002, 0.0469], slope/1SD=0.0035 CI=[-0.0000, 0.0070], high-low=0.0092 CI=[0.0006, 0.0179]
  - wing_share_vs_opp_prior_tpa_rate: n=7326, r=0.0196 CI=[-0.0053, 0.0424], slope/1SD=0.0029 CI=[-0.0008, 0.0063], high-low=0.0045 CI=[-0.0044, 0.0132]
  - center_share_vs_opp_prior_tpa_rate: n=7326, r=-0.0196 CI=[-0.0422, 0.0026], slope/1SD=-0.0029 CI=[-0.0063, 0.0004], high-low=-0.0045 CI=[-0.0126, 0.0037]
- **box_2026_27_Nov18_Dec23** (team-games=486, games=243, dates=34):
  - wing_share_vs_opp_real_tpa_rate: n=486, r=-0.1390 CI=[-0.2359, -0.0440], slope/1SD=-0.0201 CI=[-0.0340, -0.0063], high-low=-0.0290 CI=[-0.0629, 0.0038]
  - center_share_vs_opp_real_tpa_rate: n=486, r=0.1390 CI=[0.0433, 0.2302], slope/1SD=0.0201 CI=[0.0063, 0.0332], high-low=0.0290 CI=[-0.0037, 0.0625]
  - wing_share_vs_opp_real_miss3: n=486, r=-0.1077 CI=[-0.1979, -0.0104], slope/1SD=-0.0155 CI=[-0.0285, -0.0015], high-low=-0.0261 CI=[-0.0569, 0.0061]
  - center_share_vs_opp_real_miss3: n=486, r=0.1077 CI=[0.0112, 0.2014], slope/1SD=0.0155 CI=[0.0015, 0.0291], high-low=0.0261 CI=[-0.0056, 0.0590]
  - wing_share_vs_opp_prior_tpa_rate: n=486, r=0.0171 CI=[-0.0734, 0.1040], slope/1SD=0.0025 CI=[-0.0105, 0.0150], high-low=-0.0050 CI=[-0.0367, 0.0259]
  - center_share_vs_opp_prior_tpa_rate: n=486, r=-0.0171 CI=[-0.1043, 0.0719], slope/1SD=-0.0025 CI=[-0.0149, 0.0105], high-low=0.0050 CI=[-0.0242, 0.0359]
- Canonical pair joint-hit lift vs B1 product (lift = joint hit / mean B1; empirical terciles of prior opp 3PA; cluster bootstrap):
  - Historical WING ALL: n=2525, joint=0.2483, mean_B1=0.2508, lift=0.990 CI_gid=[0.927, 1.059] CI_date=[0.925, 1.063] hitA=0.491 hitB=0.502
  - Historical WING HIGH_OPP3PA: n=842, joint=0.2696, mean_B1=0.2510, lift=1.074 CI_gid=[0.958, 1.195] CI_date=[0.960, 1.193] hitA=0.494 hitB=0.511
  - Historical WING LOW_OPP3PA: n=842, joint=0.2470, mean_B1=0.2503, lift=0.987 CI_gid=[0.872, 1.097] CI_date=[0.875, 1.097] hitA=0.489 hitB=0.506
  - Historical CENTER ALL: n=2123, joint=0.2520, mean_B1=0.2502, lift=1.007 CI_gid=[0.936, 1.081] CI_date=[0.929, 1.085] hitA=0.492 hitB=0.503
  - Historical CENTER HIGH_OPP3PA: n=704, joint=0.2628, mean_B1=0.2515, lift=1.045 CI_gid=[0.919, 1.177] CI_date=[0.915, 1.175] hitA=0.497 hitB=0.511
  - Historical CENTER LOW_OPP3PA: n=709, joint=0.2652, mean_B1=0.2496, lift=1.062 CI_gid=[0.930, 1.186] CI_date=[0.936, 1.191] hitA=0.487 hitB=0.512
  - F3 WING ALL: n=208, joint=0.2452, mean_B1=0.2581, lift=0.950 CI_gid=[0.733, 1.186] CI_date=[0.771, 1.148] hitA=0.452 hitB=0.529
  - F3 WING HIGH_OPP3PA: n=102, joint=0.2451, mean_B1=0.2576, lift=0.952 CI_gid=[0.629, 1.271] CI_date=[0.674, 1.255] hitA=0.441 hitB=0.549
  - F3 WING LOW_OPP3PA: n=57, joint=0.2807, mean_B1=0.2790, lift=1.006 CI_gid=[0.610, 1.458] CI_date=[0.655, 1.323] hitA=0.474 hitB=0.544
  - F3 CENTER ALL: n=168, joint=0.2143, mean_B1=0.2526, lift=0.848 CI_gid=[0.634, 1.073] CI_date=[0.631, 1.059] hitA=0.452 hitB=0.554
  - F3 CENTER HIGH_OPP3PA: n=81, joint=0.1852, mean_B1=0.2414, lift=0.767 CI_gid=[0.446, 1.116] CI_date=[0.461, 1.160] hitA=0.444 hitB=0.605
  - F3 CENTER LOW_OPP3PA: n=46, joint=0.2391, mean_B1=0.2519, lift=0.949 CI_gid=[0.531, 1.368] CI_date=[0.474, 1.506] hitA=0.435 hitB=0.522

## Models
- Pre-registered canonical pair per game-direction: A = highest causal prior-REB wing/guard (G/F, or C for center diagnostic) on team T with REB-YES main line; B = opponent O player with highest causal prior-3PA volume on TPM-NO main line. Strictly prior rolling player (20 games) and team (8 games) features from box/team histories.
- Primary PROPOSED: marginal-calibrated logistic models per leg role + Gaussian copula with regime-dependent residual correlation rho(z) on causal opponent 3PA rate and wing/center reb share, fitted by Bernoulli-copula MLE on train only. Comparators: B1 market product (independence of real-vig/real-mid fair), IND_CAL, constant Gaussian, Student-t, Clayton, Gumbel, and creative T2735U direct logistic pair model.
- F3 execution arms: W2 real-ask uncoupled taker singles (real asks + exact ceil taker fee, payoff hitA+hitB); W1 RFQ combo proxy grid H in {0.618,0.7705,0.90,1.00} (price=clip(askA*askB/H,0.01,0.98), explicitly proxy); shadow maker fill-conditional via maker_fill_simulator.py.

## F1/F2 OOS Results (Probability Only, Real-Vig B1)
| Fold | Cell | n | B1 Brier | PROPOSED Brier | dBrier vs B1 | dBrier CI(gid) | dBrier CI(date) | dLogLoss vs B1 | dLL CI(gid) | dLL CI(date) | q_BH(Brier,gid) |
|---|---|---:|---:|---:|---:|---|---|---:|---|---|---:|
| F1 | WING_ALL | 865 | 0.1929 | 0.1940 | 0.0012 | [-0.0004, 0.0027] | [-0.0003, 0.0026] | 0.0034 | [-0.0008, 0.0079] | [-0.0007, 0.0074] | 1.0000 |
| F1 | WING_HIGH_OPP3PA | 491 | 0.1902 | 0.1904 | 0.0002 | [-0.0014, 0.0020] | [-0.0014, 0.0020] | 0.0011 | [-0.0036, 0.0060] | [-0.0033, 0.0060] | 1.0000 |
| F1 | WING_LOW_OPP3PA | 136 | 0.2010 | 0.2036 | 0.0026 | [-0.0020, 0.0074] | [-0.0017, 0.0077] | 0.0077 | [-0.0061, 0.0216] | [-0.0050, 0.0226] | 1.0000 |
| F1 | CENTER_ALL | 741 | 0.1967 | 0.1973 | 0.0007 | [-0.0015, 0.0029] | [-0.0015, 0.0028] | 0.0022 | [-0.0040, 0.0084] | [-0.0037, 0.0081] | 1.0000 |
| F1 | CENTER_HIGH_OPP3PA | 417 | 0.2002 | 0.2011 | 0.0009 | [-0.0018, 0.0035] | [-0.0019, 0.0038] | 0.0029 | [-0.0048, 0.0102] | [-0.0049, 0.0107] | 1.0000 |
| F2 | WING_ALL | 846 | 0.1899 | 0.1904 | 0.0005 | [-0.0007, 0.0018] | [-0.0008, 0.0018] | 0.0016 | [-0.0017, 0.0051] | [-0.0019, 0.0051] | 1.0000 |
| F2 | WING_HIGH_OPP3PA | 360 | 0.2074 | 0.2074 | 0.0001 | [-0.0020, 0.0020] | [-0.0019, 0.0020] | 0.0004 | [-0.0048, 0.0053] | [-0.0045, 0.0053] | 1.0000 |
| F2 | WING_LOW_OPP3PA | 213 | 0.1751 | 0.1767 | 0.0015 | [-0.0013, 0.0047] | [-0.0013, 0.0045] | 0.0044 | [-0.0036, 0.0131] | [-0.0039, 0.0130] | 1.0000 |
| F2 | CENTER_ALL | 717 | 0.1846 | 0.1855 | 0.0008 | [-0.0013, 0.0029] | [-0.0012, 0.0028] | 0.0021 | [-0.0032, 0.0072] | [-0.0030, 0.0070] | 1.0000 |
| F2 | CENTER_HIGH_OPP3PA | 305 | 0.1888 | 0.1904 | 0.0016 | [-0.0018, 0.0051] | [-0.0018, 0.0048] | 0.0038 | [-0.0047, 0.0124] | [-0.0044, 0.0117] | 1.0000 |

## F3 Dec-2026 Real Kalshi Results (15+ ET Dates, Real Asks, Exact Ceil Fees)
| Cell | n | B1 Brier | PROPOSED Brier | dBrier | W2 Taker ROI all | CI_gid | CI_date | W2 Edge n | W2 Edge ROI | W2 Edge CI_gid | W1 H0.618 ROI (proxy) | W1 H0.90 ROI (proxy) |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---|---:|---:|
| WING_ALL | 208 | 0.1679 | 0.1713 | 0.0035 | -8.78% | [-16.3%, -1.0%] | [-15.3%, -2.1%] | 10 | +6.95% | [-12.3%, +26.1%] | -44.90% | -21.47% |
| WING_HIGH_OPP3PA | 102 | 0.1622 | 0.1643 | 0.0021 | -7.71% | [-18.4%, +4.0%] | [-20.4%, +3.9%] | 8 | - | - | -44.67% | -21.19% |
| WING_LOW_OPP3PA | 57 | 0.1997 | 0.2075 | 0.0078 | -8.46% | [-24.4%, +8.1%] | [-27.3%, +6.4%] | 1 | - | - | -41.63% | -16.79% |
| CENTER_ALL | 168 | 0.1445 | 0.1464 | 0.0019 | -6.85% | [-15.9%, +2.0%] | [-16.0%, +2.4%] | 13 | -13.79% | [-39.0%, +9.6%] | -51.00% | -30.12% |
| CENTER_HIGH_OPP3PA | 81 | 0.1420 | 0.1447 | 0.0027 | -2.13% | [-13.2%, +9.3%] | [-11.2%, +8.6%] | 6 | - | - | -55.79% | -36.92% |

## Guardrail-3 Shadow Maker Simulation (shadow_sim.parquet, B=2000)
- Shadow cache rows=9,989; NBA KXNBAREB/KXNBA3PT rows=3,076; dates=9 (2026-12-08..2026-12-21).
| Cell | fill type | n | n_fill | fill_rate | y_fill | adverse_vs_all | ROI_fill_ceil | CI_gid | CI_date | p_ROI<=0 |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|
| ALL_NBA_PROP | bid | 3076 | 318 | 0.103 | 0.531 | 0.0311 | -3.98% | [-12.4%, +3.5%] | [-10.5%, +4.6%] | 0.8371 |
| ALL_NBA_PROP | bid1c | 3076 | 764 | 0.248 | 0.510 | 0.0101 | -3.36% | [-9.2%, +2.8%] | [-8.0%, +2.0%] | 0.8596 |
| WING_REB_YES | bid | 687 | 107 | 0.156 | 0.626 | 0.0556 | -0.33% | [-18.1%, +14.2%] | [-17.3%, +20.0%] | 0.5297 |
| WING_REB_YES | bid1c | 687 | 205 | 0.298 | 0.605 | 0.0343 | -3.16% | [-14.6%, +7.4%] | [-15.1%, +10.4%] | 0.7271 |
| CENTER_REB_YES | bid | 159 | 33 | 0.208 | 0.667 | 0.0189 | +6.49% | [-15.4%, +32.5%] | [-20.8%, +35.5%] | 0.2789 |
| CENTER_REB_YES | bid1c | 159 | 54 | 0.340 | 0.630 | -0.0182 | +5.79% | [-13.1%, +25.4%] | [-14.0%, +29.3%] | 0.2644 |
| OPP_TPM_NO | bid | 692 | 36 | 0.052 | 0.417 | -0.0385 | -9.20% | [-27.8%, +7.9%] | [-27.0%, +6.6%] | 0.8791 |
| OPP_TPM_NO | bid1c | 692 | 150 | 0.217 | 0.427 | -0.0285 | -5.65% | [-17.3%, +6.8%] | [-22.6%, +4.6%] | 0.8211 |
- Matched canonicals: WING pairs matched=26 (both-fill bid=2, 1c=5, AS_bid=-0.3846, ROI_bid=-); CENTER pairs matched=13 (both-fill bid=0, AS_bid=-).

## Multiplicity & Pass/Fail Gate
- Formal tests=700; BH q<=0.05: 0; Holm q<=0.05: 0; B=2000 game- and ET-date-clustered bootstrap CIs.
- Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
  - PROPOSED_GAUSSIAN_REGIME_COPULA: hist_brier_ll_cell=None, hist_tail_cell=None, F3_taker_pass=False (None), F3_maker_pass=False (None).
  - T2735U_LOGIT_PAIR: hist_brier_ll_cell=None, hist_tail_cell=None, F3_taker_pass=False (None), F3_maker_pass=False (None).

## Harness & Guardrails
- frozen_evaluator: {"metrics": {"brier": 0.17134711772307284, "brier_market": 0.16785977079326922, "brier_model": 0.17134711772307284, "brier_skill_vs_market": -0.02077535858248325, "hit_rate": 0.24519230769230768, "log_loss": 0.5118889461704619, "n": 208}, "preds_rows": 208, "variant": "FBQ468_PRIMARY_OOS"}
- blind_recompute: {"blocks": [], "comparisons": [{"claim_path": "n", "claimed": 208.0, "claimed_raw": 208, "diff": 0.0, "metric": "n", "recomputed": 208, "status": "MATCH", "units": "count"}, {"claim_path": "hit_rate", "claimed": 0.24519230769230768, "claimed_raw": 0.24519230769230768, "diff": 0.0, "metric": "hit_rate", "recomputed": 0.24519230769230768, "status": "MATCH", "units": "fraction"}, {"claim_path": "brier_model", "claimed": 0.17134711772307284, "claimed_raw": 0.17134711772307284, "diff": 0.0, "metric": "brier_model", "recomputed": 0.17134711772307284, "status": "MATCH", "units": "fraction"}, {"claim_path": "brier_market", "claimed": 0.16785977079326922, "claimed_raw": 0.16785977079326922, "diff": 0.0, "metric": "brier_market", "recomputed": 0.16785977079326922, "status": "MATCH", "units": "fraction"}, {"claim_path": "log_loss", "claimed": 0.5118889461704619, "claimed_raw": 0.5118889461704619, "
- Read-only derived inputs; no SQLite writes; no live wiring/API/secrets/bets/git commit/push; temp prediction files deleted after harness; only outputs inside research/freebuff_runs/.
- Artifacts: script `fbq468_corr_opponent_3pa_missed_shot_rebound_coupling.py`, metrics `fbq468_corr_opponent_3pa_missed_shot_rebound_coupling.json`, report `fbq468_corr_opponent_3pa_missed_shot_rebound_coupling.md`, and 5-line verified summary appended to `MASTER_FINDINGS.md`.
