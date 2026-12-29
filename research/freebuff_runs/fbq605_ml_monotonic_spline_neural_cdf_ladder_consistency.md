# FBQ-605: Monotonic Rational-Quadratic Spline CDF Network for Cross-Rung Kalshi Ladder Consistency

- **Study:** FBQ-605 — research only, zero live wiring, read-only inputs, no bets/APIs/secrets, no git commit/push.
- **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; B1-only proxy EDGE=False, proxy DEPLOYABLE=False).
- **Hypothesis:** a monotone rational-quadratic spline CDF anchored to market-implied location/scale, conditioned on causal pre-tip ladder/PBP features, predicts all rungs of a ladder jointly without quantile crossing and beats B1_market_close and Kalshi mid on F1/F2/F3.
- **Seed/Bootstrap:** seed=6052026, B=2000 game- and ET-date-clustered bootstrap; BH/Holm multiplicity across all formal cells.

## 1. Data & Guardrails
- **F3 coverage audit (quote_time_log + results.jsonl, ET slate_date):** legs=57,456, tickers=28,844, games=933, ET dates=20, window 2026-12-03 00:00:00..2026-12-25 00:00:00, gate=True (require >=15 dates and >=23k legs).
- **Featured F3 ladder panel:** yes-tickers=27,265, games=923, ET dates=20, ladders=8,712, median rungs=3.00.
- **Historical real-vig panels (zero translated_main_fair used):** NBA rows=73,146 ladders=73,146 multi_rung=0; NHL rows=10,051 ladders=8,932 multi_rung=1,114; NFL rows=40,781 ladders=16,299 multi_rung=11,833; NCAAB rows=33,666 ladders=33,666 multi_rung=0
- **Nov 28-29 excluded:** yes; **ET slate_date joins:** yes (UTC -> America/New_York); **real Kalshi asks (spread<=0.05, exact ceil taker fee, DNP/scalar excluded):** yes.

## 2. Ladder Shape & Cross-Rung Monotonicity Audit
- Market quotes contain non-monotone rungs (especially stale NFL alt-line book fair):
  - NBA hist: non-monotone rung rate=0.0000, outlier |resid|>=0.20 rate=0.0000
  - NHL hist: non-monotone rung rate=0.0000, outlier |resid|>=0.20 rate=0.0001
  - NFL hist: non-monotone rung rate=0.1277, outlier |resid|>=0.20 rate=0.1286
  - NCAAB hist: non-monotone rung rate=0.0000, outlier |resid|>=0.20 rate=0.0000
  - F3: non-monotone rung rate=0.0034, outlier rung rate=0.0300
- **Model monotonicity guarantee:** every rung of a ladder shares the same monotone RQS map; observed cross-rung model violation rate on F3 = 0.000000 (n_ladders=8,712).

## 3. Historical F1/F2 OOS vs B1_market_close (clustered gid+ET-date, B=2000)
- Best cell per sport/fold (all_yes population, real-vig fair baseline):

| Sport | Fold | Market/Model | n | dBrier | dLogLoss | BH q |
|---|---|---|---:|---:|---:|---:|
| NBA | F1 | ast/RQS_CDF_FEAT | 6241 | -0.0005 | -0.0010 | 0.2640 |
| NBA | F2 | tpm/LOCSCALE_FEAT | 5484 | -0.0007 | -0.0015 | 0.2084 |
| NHL | F1 | player_shots_on_goal/RQS_CDF_FEAT | 1511 | -0.0008 | -0.0017 | 1.0000 |
| NHL | F2 | player_points/RQS_CDF_FEAT | 1552 | -0.0021 | -0.0045 | 0.2084 |
| NFL | F1 | player_rush_yds/LOCSCALE_FEAT | 3262 | -0.0003 | -0.0007 | 1.0000 |
| NFL | F2 | player_reception_yds/RQS_CDF_CREATIVE | 7824 | -0.0007 | -0.0013 | 0.3242 |
| NCAAB | F2 | spread/RQS_CDF_CREATIVE | 5622 | -0.0002 | -0.0004 | 1.0000 |

- F1 B1 pass=True, F2 B1 pass=True, matched F1&F2 specs=2; historical Kalshi mid available=False (local inputs lack it) => strict both-baseline hist pass=False.
- Top formal historical score cells:
  - HIST_SCORE|NHL|player_points|F2|GLOBAL_RQS: n=1552 dBrier=-0.0006 dLL=-0.0013 CI_gid_br=[-0.0009, -0.0003] CI_date_br=[-0.0009, -0.0003] q=0.0417
  - HIST_SCORE|NFL|player_reception_yds|F2|ANCHOR: n=7824 dBrier=-0.0002 dLL=-0.0003 CI_gid_br=[-0.0002, -0.0001] CI_date_br=[-0.0002, -0.0001] q=0.0417
  - HIST_SCORE|NFL|player_reception_yds|F1|ANCHOR: n=6703 dBrier=-0.0001 dLL=-0.0003 CI_gid_br=[-0.0002, -0.0001] CI_date_br=[-0.0002, -0.0001] q=0.0417
  - HIST_SCORE|NFL|POOLED|F1|ANCHOR: n=13568 dBrier=-0.0001 dLL=-0.0002 CI_gid_br=[-0.0001, -0.0001] CI_date_br=[-0.0001, -0.0001] q=0.0417
  - HIST_SCORE|NFL|POOLED|F2|ANCHOR: n=14584 dBrier=-0.0001 dLL=-0.0002 CI_gid_br=[-0.0001, -0.0001] CI_date_br=[-0.0001, -0.0001] q=0.0417
  - HIST_SCORE|NHL|POOLED|F2|LOCSCALE_FEAT: n=3062 dBrier=-0.0005 dLL=-0.0011 CI_gid_br=[-0.0009, -0.0002] CI_date_br=[-0.0009, -0.0002] q=0.1489
  - HIST_SCORE|NHL|POOLED|F2|GLOBAL_RQS: n=3062 dBrier=-0.0005 dLL=-0.0011 CI_gid_br=[-0.0009, -0.0002] CI_date_br=[-0.0008, -0.0002] q=0.1489
  - HIST_SCORE|NFL|player_rush_yds|F1|ANCHOR: n=3262 dBrier=-0.0001 dLL=-0.0003 CI_gid_br=[-0.0002, -0.0000] CI_date_br=[-0.0002, -0.0000] q=0.1563
  - HIST_SCORE|NFL|POOLED|F1|GLOBAL_RQS: n=13568 dBrier=-0.0002 dLL=-0.0003 CI_gid_br=[-0.0003, -0.0000] CI_date_br=[-0.0002, -0.0001] q=0.2084
  - HIST_SCORE|NBA|tpm|F2|LOCSCALE_FEAT: n=5484 dBrier=-0.0007 dLL=-0.0015 CI_gid_br=[-0.0012, -0.0002] CI_date_br=[-0.0012, -0.0002] q=0.2084

## 4. F3 Dec-2026 Real Kalshi Asks: Kalshi-Mid Score & Taker ROI
- F3 score pass vs Kalshi mid=False (0 passing tests); real-ask taker ROI pass=False (0 passing cells).
- Best F3 score cells vs Kalshi mid:
  - F3_SCORE|NCAAB|total|ANCHOR|all_yes: n=6355 dBrier=-0.0002 dLL=-0.0005 CI_gid_br=[-0.0004, 0.0001] q=1.0000
  - F3_SCORE|NCAAB|total|ANCHOR|yes_35_70: n=820 dBrier=-0.0006 dLL=-0.0014 CI_gid_br=[-0.0018, 0.0005] q=1.0000
  - F3_SCORE|NBA|reb|RQS_CDF_FEAT|yes_35_70: n=253 dBrier=-0.0011 dLL=-0.0026 CI_gid_br=[-0.0030, 0.0009] q=1.0000
  - F3_SCORE|NCAAB|total|ANCHOR|outlier_rungs: n=260 dBrier=-0.0006 dLL=-0.0050 CI_gid_br=[-0.0021, 0.0009] q=1.0000
  - F3_SCORE|NCAAB|total|GLOBAL_RQS|all_yes: n=6355 dBrier=-0.0002 dLL=-0.0006 CI_gid_br=[-0.0004, 0.0001] q=1.0000
  - F3_SCORE|NCAAB|total|GLOBAL_RQS|outlier_rungs: n=260 dBrier=-0.0005 dLL=-0.0044 CI_gid_br=[-0.0019, 0.0009] q=1.0000
  - F3_SCORE|NBA|tpm|ANCHOR|yes_35_70: n=178 dBrier=-0.0009 dLL=-0.0021 CI_gid_br=[-0.0039, 0.0019] q=1.0000
  - F3_SCORE|NCAAB|total|LOCSCALE_FEAT|outlier_rungs: n=260 dBrier=-0.0006 dLL=-0.0077 CI_gid_br=[-0.0026, 0.0012] q=1.0000
  - F3_SCORE|NBA|reb|GLOBAL_RQS|yes_35_70: n=253 dBrier=-0.0008 dLL=-0.0020 CI_gid_br=[-0.0038, 0.0021] q=1.0000
  - F3_SCORE|NCAAB|total|GLOBAL_RQS|yes_35_70: n=820 dBrier=-0.0003 dLL=-0.0007 CI_gid_br=[-0.0014, 0.0008] q=1.0000
- Best F3 taker ROI cells:
  - F3_ROI|NCAAB|spread|RQS_CDF_CREATIVE|outlier_rungs: n=54 roi=5.37% CI_gid=[-9.18%, 18.70%] CI_date=[-6.47%, 17.01%] q=1.0000
  - F3_ROI|NCAAB|spread|RQS_CDF_CREATIVE|all: n=74 roi=5.18% CI_gid=[-9.38%, 20.07%] CI_date=[-8.38%, 20.93%] q=1.0000
  - F3_ROI|NBA|ast|LOCSCALE_FEAT|ask_35_70: n=45 roi=4.41% CI_gid=[-12.92%, 21.44%] CI_date=[-8.87%, 25.87%] q=1.0000
  - F3_ROI|NCAAB|spread|ANCHOR|all: n=111 roi=4.28% CI_gid=[-8.47%, 17.59%] CI_date=[-13.87%, 19.72%] q=1.0000
  - F3_ROI|NCAAB|spread|LOCSCALE_FEAT|outlier_rungs: n=50 roi=4.11% CI_gid=[-11.73%, 20.27%] CI_date=[-10.90%, 17.75%] q=1.0000
  - F3_ROI|NBA|tpm|ANCHOR|all: n=41 roi=3.75% CI_gid=[-17.65%, 22.39%] CI_date=[-8.91%, 24.77%] q=1.0000
  - F3_ROI|NCAAB|spread|GLOBAL_RQS|all: n=90 roi=3.50% CI_gid=[-10.20%, 17.57%] CI_date=[-14.79%, 19.58%] q=1.0000
  - F3_ROI|NBA|ast|GLOBAL_RQS|outlier_rungs: n=55 roi=3.38% CI_gid=[-8.24%, 14.29%] CI_date=[-5.11%, 12.78%] q=1.0000
  - F3_ROI|NCAAB|spread|RQS_CDF_CREATIVE|ask_35_70: n=37 roi=3.09% CI_gid=[-28.48%, 35.33%] CI_date=[-18.00%, 31.25%] q=1.0000
  - F3_ROI|NCAAB|POOLED|RQS_CDF_CREATIVE|ask_35_70: n=117 roi=3.05% CI_gid=[-12.70%, 19.08%] CI_date=[-10.13%, 18.46%] q=1.0000

## 5. Outlier-Rung / Monotonicity Diagnostics
- Historical outlier-rung subset score (primary model vs B1, descriptive) keys: [{"id": "HIST_SCORE|NHL|player_points|F2|RQS_CDF_CREATIVE", "n": 1552, "d_brier": -0.002050833521719583, "d_ll": -0.004367209836999986, "q_bh": 0.2083958020989505}, {"id": "HIST_SCORE|NFL|player_reception_yds|F2|RQS_CDF_CREATIVE", "n": 7824, "d_brier": -0.0006753567039324721, "d_ll": -0.001348769524408917, "q_bh": 0.32417124770947864}, {"id": "HIST_SCORE|NBA|tpm|F2|RQS_CDF_CREATIVE", "n": 5484, "d_brier": -0.0006395818501585914, "d_ll": -0.0013279725309711485, "q_bh": 0.5115169687883331}, {"id": "HIST_SCORE|NHL|POOLED|F2|RQS_CDF_CREATIVE", "n": 3062, "d_brier": -0.001034747920857359, "d_ll": -0.002195811082289793, "q_bh": 0.5480037758898328}, {"id": "HIST_SCORE|NBA|ast|F1|RQS_CDF_CREATIVE", "n": 6241, "d_brier": -0.0002641172260093451, "d_ll": -0.0005283034704741223, "q_bh": 0.7617225869823708}, {"id": "HIST_SCORE|NBA|pts|F1|RQS_CDF_CREATIVE", "n": 6499, "d_brier": 0.00022911322420063633, "d_ll": 0.0004661364422850458, "q_bh": 1.0}, {"id": "HIST_SCORE|NBA|reb|F1|RQS_CDF_CREATIVE", "n": 6405, "d_brier": 0.0006877718160387569, "d_ll": 0.0014185049074573073, "q_bh": 1.0}, {"id": "HIST_SCORE|NBA|tpm|F1|RQS_CDF_CREATIVE", "n": 5871, "d_brier": 0.00021174840255838652, "d_ll": 0.000346483
- F3 outlier-rung population score cells: []

## 6. Maker Fill-Conditional Simulation (diagnostic; shadow dates < 15)
- shadow_cache_rows=9989, shadow_dates=10, matched_arms=12; maker_as_pass=False.
  - F3_ROI|NBA|reb|RQS_CDF_FEAT|all: matched=42/154 n_fill_bid=8 adv_bid=0.1131 roi_fill_bid=12.54% | n_fill_1c=11 adv_1c=0.1472 roi_fill_1c=14.68%
  - F3_ROI|NBA|reb|RQS_CDF_FEAT|outlier_rungs: matched=24/54 n_fill_bid=None adv_bid=- roi_fill_bid=- | n_fill_1c=None adv_1c=- roi_fill_1c=-
  - F3_ROI|NBA|ast|RQS_CDF_FEAT|all: matched=46/196 n_fill_bid=10 adv_bid=-0.1087 roi_fill_bid=-11.82% | n_fill_1c=17 adv_1c=-0.0205 roi_fill_1c=2.56%
  - F3_ROI|NBA|ast|RQS_CDF_FEAT|outlier_rungs: matched=22/76 n_fill_bid=None adv_bid=- roi_fill_bid=- | n_fill_1c=None adv_1c=- roi_fill_1c=-
  - F3_ROI|NBA|tpm|RQS_CDF_FEAT|all: matched=10/53 n_fill_bid=None adv_bid=- roi_fill_bid=- | n_fill_1c=None adv_1c=- roi_fill_1c=-
  - F3_ROI|NBA|POOLED|RQS_CDF_FEAT|all: matched=191/855 n_fill_bid=25 adv_bid=-0.0706 roi_fill_bid=-3.74% | n_fill_1c=51 adv_1c=-0.0063 roi_fill_1c=0.58%
  - F3_ROI|NBA|POOLED|RQS_CDF_FEAT|ask_35_70: matched=28/82 n_fill_bid=None adv_bid=- roi_fill_bid=- | n_fill_1c=None adv_1c=- roi_fill_1c=-
  - F3_ROI|NBA|POOLED|RQS_CDF_FEAT|outlier_rungs: matched=57/161 n_fill_bid=13 adv_bid=-0.0027 roi_fill_bid=2.67% | n_fill_1c=23 adv_1c=0.0542 roi_fill_1c=8.39%

## 7. Gates, Why It Missed, Next Hypothesis
- Formal tests=417, BH<=0.05=5, Holm<=0.05=0.
- **Why it missed:** Strict EDGE/DEPLOYABLE gate requires beating BOTH B1_market_close and Kalshi mid on F1 and F2; local allowed inputs have no historical Kalshi mid (historical_kalshi_mid_available=False), so the strict historical both-baseline requirement cannot be satisfied. B1-only matched F1&F2 specs=2, F3 Kalshi-mid score pass=False (0 tests), F3 real-ask taker ROI pass=False (0 cells). Market ladders contain stale/non-monotone rungs (NFL hist non-monotone rate=0.128), but smoothing/recalibration did not clear BH-controlled clustered profit gates on F3 real asks.
- **Next hypothesis:** Build a matched historical Kalshi quote cache for 2023-25 (if legally available) so the strict both-baseline gate can be evaluated; in the meantime test the monotone RQS CDF as a pure outlier-rung veto on the stale NFL alt-line book panel and on F3 ladders with >=4 rungs, using player-level PBP context that transfers into Dec-2026 (serve-model disagreement, injury/projection features) trained on chronological Oct-Nov 2026 snapshots strictly before each Dec-2026 test date.
- **Limitations:**
  - Historical Kalshi mid does not exist in local allowed inputs; F1/F2 calibration gates test vs real-vig B1_market_close (NBA consensus_main fair!=ask; NHL/NFL book_contract; NCAAB book_game_contract). F3 tests vs real Kalshi mid and real asks.
  - NCAAB historical book_game_contract odds start in 2024-25, so NCAAB has F2 only (no F1); NBA/NCAAB historical ladders are single-line (over/under both sides) so multi-rung smoothing only applies to NFL/NHL historical and all F3 ladders.
  - F3 models train only on historical seasons; F3-only quote features (served model_p, proj_minutes, injury_status, volume/OI) are not used by the formal model to avoid training/prediction mismatch; NCAAB maps served model prob to historical f_p_model.
  - NFL F3 settled results are absent in local results.jsonl; NFL is evaluated on F1/F2 real-vig book_contract folds plus a 2020-2025 chronological pseudo-line outcome-only diagnostic (not gate-eligible).
  - Maker shadow cache covers 10 ET dates (<15), so maker fill-conditional results are diagnostic only and cannot qualify EDGE/DEPLOYABLE_FIX.
  - Outlier rungs use a fixed pre-specified |logit residual|>=0.20 threshold; no threshold tuning on F3 test outcomes.
  - F3 feature context for NBA/NHL player props relies on ladder-shape/quote features because 2026-27 player feature parquets are not joined; NCAAB joins pregame fs_ncaab_features where game_id is present.

## 8. Verification & Artifacts
- frozen_evaluator rows=27265 metrics={"n": 27265, "brier": 0.12877553205935738, "brier_model": 0.12877553205935738, "brier_market": 0.12832942692096094, "brier_skill_vs_market": -0.0034762497511282575, "log_loss": 0.4140292216381596, "ece_10bin": 0.005595720686085437, "roi_pre_fee": -0.016129254287914094, "roi_post_fee": -0.06129781978616252, "hit_rate": 0.38081789840454794, "p_value_roi_post_fee_le0": 0.9975012493753124}
- blind_recompute result=REPRO_OK_NO_EDGE
- Artifacts: `fbq605_ml_monotonic_spline_neural_cdf_ladder_consistency.py`, `fbq605_ml_monotonic_spline_neural_cdf_ladder_consistency.json`, `fbq605_ml_monotonic_spline_neural_cdf_ladder_consistency.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`; temporary prediction CSVs deleted; no raw prediction dumps retained.
- Runtime: 142.8s.
