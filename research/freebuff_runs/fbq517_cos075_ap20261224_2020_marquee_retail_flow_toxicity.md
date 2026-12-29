# FBQ-517 (CoS-075 / AP-2026-12-24-2020): Marquee/Primetime & High-Retail-Velocity Flow-Toxicity Classifier

- **Verdict: DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=True)
- Formal tests=80; BH q<=0.05 gid/date=26/28; Holm gid/date=0/0.
- Research only; read-only inputs; no live wiring, bets, APIs, secrets, or SQLite writes; zero translated_main_fair rows; ET slate_date joins; Nov 28-29 excluded; exact ceil taker fees.

## 1. Data & guardrail coverage
- F1/F2 historical NBA real-vig `consensus_main` rows: **146,292** (raw=147,886, excluded Nov28-29=1,594); seasons={'2023-24': 49164, '2024-25': 50032, '2025-26': 47096}; games=1284; dates=472; `translated_main_fair` used=**0**.
- F3 Dec-2026 full coverage gate=True: quote_time_log legs=**65,198** over **23** ET dates (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl settled tickers=**30,423**; matched=30,239 legs / 19 ET dates; Nov28-29 rows=0; F3 gate=True.
- F3 T-60 entry panel: n=**26,514** tickers over **17** ET dates (2026-12-03..2026-12-23); sports={'NBA': 12990, 'NCAAB': 11467, 'NHL': 2057}; NO-drift>=+3c n=433; high-attention n=12147; primary flow-tox arm n=232; star usage coverage=0.50; actual NO row matched=1.000.
- Historical 60m Kalshi drift series does not exist before 2026-12-03 and `odds_hist.db` NBA events hold ~1.0-1.4 pre-tip snapshots each, so F1/F2 use a strictly pre-tip causal divergence proxy: consensus close `fair` minus prior normal base-rate `P(actual>line)` from `f_mean/f_sd`. F3 uses actual Kalshi 60-minute YES bid/ask mid drift from `quote_time_log`.

## 2. F1/F2 OOS probability results vs B1_market_close
dBrier / dLogLoss > 0 means model beats B1_market_close (real-vig de-vig consensus close). Models are residual logits offset by logit(B1), fit only on train seasons.

| model | fold | group | n | dBrier | CI_gid | CI_date | q_BH_gid | dLogLoss | q_BH_gid |
|---|---|---|---:|---:|---|---|---:|---:|---:|
| M_SIDE | F1 | ALL | 50,032 | +0.000231 | [+0.000043, +0.000411] | [+0.000053, +0.000411] | +0.0240 | +0.000474 | +0.0313 |
| M_SIDE | F1 | PRIMETIME | 11,994 | +0.000190 | [-0.000232, +0.000585] | [-0.000114, +0.000482] | +0.3143 | +0.000386 | +0.3037 |
| M_SIDE | F1 | STAR | 28,110 | -0.000032 | [-0.000314, +0.000227] | [-0.000317, +0.000257] | +0.7551 | -0.000065 | +0.7551 |
| M_SIDE | F1 | ATT_HIGH | 21,058 | -0.000011 | [-0.000313, +0.000283] | [-0.000282, +0.000234] | +0.7551 | -0.000024 | +0.7551 |
| M_SIDE | F1 | FLOW_TOX | 5,392 | -0.000082 | [-0.000661, +0.000463] | [-0.000632, +0.000432] | +0.7551 | -0.000164 | +0.7551 |
| M_SIDE_RICH | F1 | ALL | 50,032 | +0.000244 | [+0.000062, +0.000423] | [+0.000076, +0.000427] | +0.0225 | +0.000502 | +0.0254 |
| M_SIDE_RICH | F1 | PRIMETIME | 11,994 | +0.000222 | [-0.000181, +0.000617] | [-0.000090, +0.000509] | +0.2669 | +0.000451 | +0.2630 |
| M_SIDE_RICH | F1 | STAR | 28,110 | -0.000033 | [-0.000313, +0.000223] | [-0.000310, +0.000245] | +0.7551 | -0.000065 | +0.7551 |
| M_SIDE_RICH | F1 | ATT_HIGH | 21,058 | -0.000011 | [-0.000308, +0.000275] | [-0.000280, +0.000230] | +0.7551 | -0.000024 | +0.7551 |
| M_SIDE_RICH | F1 | FLOW_TOX | 5,392 | -0.000104 | [-0.000746, +0.000499] | [-0.000712, +0.000454] | +0.7551 | -0.000210 | +0.7551 |
| M_FLOW | F1 | ALL | 50,032 | +0.000244 | [+0.000060, +0.000423] | [+0.000077, +0.000426] | +0.0231 | +0.000501 | +0.0254 |
| M_FLOW | F1 | PRIMETIME | 11,994 | +0.000224 | [-0.000176, +0.000617] | [-0.000090, +0.000513] | +0.2665 | +0.000456 | +0.2630 |
| M_FLOW | F1 | STAR | 28,110 | -0.000034 | [-0.000314, +0.000223] | [-0.000310, +0.000244] | +0.7551 | -0.000067 | +0.7551 |
| M_FLOW | F1 | ATT_HIGH | 21,058 | -0.000012 | [-0.000308, +0.000274] | [-0.000279, +0.000229] | +0.7551 | -0.000025 | +0.7551 |
| M_FLOW | F1 | FLOW_TOX | 5,392 | -0.000109 | [-0.000763, +0.000507] | [-0.000727, +0.000459] | +0.7551 | -0.000219 | +0.7551 |
| M_SIDE | F2 | ALL | 47,096 | +0.000259 | [+0.000077, +0.000447] | [+0.000071, +0.000438] | +0.0200 | +0.000529 | +0.0213 |
| M_SIDE | F2 | PRIMETIME | 11,202 | +0.000337 | [-0.000030, +0.000678] | [-0.000019, +0.000674] | +0.0986 | +0.000683 | +0.0986 |
| M_SIDE | F2 | STAR | 26,862 | +0.000201 | [-0.000064, +0.000484] | [-0.000090, +0.000485] | +0.1416 | +0.000412 | +0.1466 |
| M_SIDE | F2 | ATT_HIGH | 20,634 | +0.000348 | [+0.000053, +0.000637] | [+0.000067, +0.000655] | +0.0433 | +0.000711 | +0.0200 |
| M_SIDE | F2 | FLOW_TOX | 5,026 | +0.000855 | [+0.000290, +0.001405] | [+0.000327, +0.001362] | +0.0200 | +0.001738 | +0.0200 |
| M_SIDE_RICH | F2 | ALL | 47,096 | +0.000270 | [+0.000087, +0.000453] | [+0.000082, +0.000454] | +0.0200 | +0.000552 | +0.0200 |
| M_SIDE_RICH | F2 | PRIMETIME | 11,202 | +0.000399 | [+0.000036, +0.000744] | [+0.000044, +0.000726] | +0.0492 | +0.000810 | +0.0528 |
| M_SIDE_RICH | F2 | STAR | 26,862 | +0.000215 | [-0.000037, +0.000487] | [-0.000066, +0.000488] | +0.1152 | +0.000441 | +0.1152 |
| M_SIDE_RICH | F2 | ATT_HIGH | 20,634 | +0.000374 | [+0.000091, +0.000657] | [+0.000100, +0.000671] | +0.0231 | +0.000764 | +0.0200 |
| M_SIDE_RICH | F2 | FLOW_TOX | 5,026 | +0.000935 | [+0.000328, +0.001535] | [+0.000360, +0.001481] | +0.0200 | +0.001901 | +0.0200 |
| M_FLOW | F2 | ALL | 47,096 | +0.000271 | [+0.000089, +0.000453] | [+0.000083, +0.000455] | +0.0200 | +0.000554 | +0.0200 |
| M_FLOW | F2 | PRIMETIME | 11,202 | +0.000404 | [+0.000041, +0.000748] | [+0.000050, +0.000731] | +0.0492 | +0.000820 | +0.0518 |
| M_FLOW | F2 | STAR | 26,862 | +0.000216 | [-0.000036, +0.000486] | [-0.000065, +0.000489] | +0.1152 | +0.000442 | +0.1152 |
| M_FLOW | F2 | ATT_HIGH | 20,634 | +0.000377 | [+0.000095, +0.000659] | [+0.000102, +0.000671] | +0.0231 | +0.000769 | +0.0200 |
| M_FLOW | F2 | FLOW_TOX | 5,026 | +0.000943 | [+0.000333, +0.001547] | [+0.000363, +0.001492] | +0.0200 | +0.001916 | +0.0200 |

Flow-toxicity descriptive realized `hit - fair` (probability only, NO ROI claim):

| fold | side | n | hit - fair | CI_gid | CI_date |
|---|---|---:|---:|---|---|
| F1 | NO | 2,696 | +0.0046 | [-0.0150, +0.0237] | [-0.0125, +0.0220] |
| F1 | YES | 2,696 | -0.0046 | [-0.0237, +0.0150] | [-0.0220, +0.0125] |
| F1 | ALL | 5,392 | 0.0000 | [-0.0000, +0.0000] | [-0.0000, +0.0000] |
| F2 | NO | 2,513 | +0.0392 | [+0.0175, +0.0590] | [+0.0201, +0.0592] |
| F2 | YES | 2,513 | -0.0392 | [-0.0590, -0.0175] | [-0.0592, -0.0201] |
| F2 | ALL | 5,026 | 0.0000 | [-0.0000, +0.0000] | [-0.0000, +0.0000] |

## 3. F3 Dec-2026 real-Kalshi taker arms (exact ceil fee 0.07)
| arm | n | dates | NO ask mean | realized NO hit | hit-ask | taker ROI | CI_gid | CI_date | q_BH_gid |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|
| DRIFT3_FLAT | 374 | 17 | +0.5229 | +0.5267 | +0.0039 | -2.52% | [-15.10%, +9.49%] | [-15.53%, +9.83%] | +0.7551 |
| ATT_DRIFT3_FLAT | 232 | 15 | +0.5143 | +0.5345 | +0.0202 | +0.53% | [-17.25%, +17.09%] | [-16.27%, +17.63%] | +0.7551 |
| PT_DRIFT3_FLAT | 165 | 15 | +0.5111 | +0.5576 | +0.0465 | +5.44% | [-18.56%, +25.35%] | [-15.37%, +24.27%] | +0.5368 |
| STAR_DRIFT3_FLAT | 121 | 9 | +0.5063 | +0.4959 | -0.0104 | -5.27% | [-22.32%, +11.03%] | [-18.25%, +9.26%] | +0.8199 |
| STAR_UNDER_ATT | 118 | 8 | +0.5069 | +0.4915 | -0.0153 | -6.21% | [-23.40%, +10.37%] | [-20.33%, +8.11%] | +0.8326 |
| VEL_DRIFT3_FLAT | 64 | 13 | +0.5505 | +0.4844 | -0.0661 | -14.72% | [-34.88%, +9.80%] | [-36.57%, +12.18%] | +0.9216 |
| MARQUEE_DRIFT3_FLAT | 338 | 16 | +0.5250 | +0.5266 | +0.0017 | -2.92% | [-16.80%, +10.21%] | [-16.38%, +9.70%] | +0.7551 |
| ATT_DRIFT3 | 259 | 15 | +0.5203 | +0.5367 | +0.0163 | -0.22% | [-16.51%, +15.73%] | [-15.41%, +17.20%] | +0.7551 |
| ATT_FLAT_NODRIFT | 11,208 | 17 | +0.6189 | +0.6106 | -0.0083 | -3.58% | [-5.18%, -1.97%] | [-5.06%, -2.52%] | +1.0000 |
| DRIFT3_NOBAND | 129 | 14 | +0.5946 | +0.6279 | +0.0333 | +2.17% | [-16.85%, +19.10%] | [-15.01%, +20.75%] | +0.6555 |
| UNDERDOG_CUSHION | 6 | 3 | +0.5550 | +0.8333 | +0.2783 | +44.93% | [-100.00%, +93.55%] | [-100.00%, +93.55%] | +0.3037 |
| FOLLOWER_YES_ATT | 232 | 15 | +0.5020 | +0.4655 | -0.0365 | -10.36% | [-25.08%, +8.80%] | [-25.29%, +7.66%] | +0.9122 |

## 4. Fill-conditional maker simulation (shadow_sim.parquet)
- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: rows=9,989, tickers=5,053, ET dates=10 (['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']); date_gate_15=False -> diagnostic only.

| arm | post | n | n_fill | fill_rate | y_fill | AS vs all | maker ROI | CI_gid | dates |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| ATT_DRIFT3_FLAT | bid1c | 31 | 12 | +0.3871 | +0.3333 | -0.0538 | -18.20% | [-100.00%, +31.80%] | 8 |
| ATT_DRIFT3_FLAT | bid | 31 | 6 | +0.1935 | +0.3333 | -0.0538 | -27.54% | [-100.00%, +62.68%] | 8 |
| PT_DRIFT3_FLAT | bid1c | 15 | 6 | +0.4000 | +0.6667 | 0.0000 | +25.00% | [-51.92%, +91.39%] | 6 |
| PT_DRIFT3_FLAT | bid | 15 | 3 | +0.2000 | +0.6667 | 0.0000 | +16.96% | [-20.00%, +117.39%] | 6 |
| STAR_DRIFT3_FLAT | bid1c | 18 | 6 | +0.3333 | 0.0000 | -0.1667 | -100.00% | [-100.00%, -100.00%] | 2 |
| STAR_DRIFT3_FLAT | bid | 18 | 3 | +0.1667 | 0.0000 | -0.1667 | -100.00% | [-100.00%, -100.00%] | 2 |
| DRIFT3_FLAT | bid1c | 52 | 20 | +0.3846 | +0.4000 | +0.0346 | -6.43% | [-65.10%, +36.43%] | 10 |
| DRIFT3_FLAT | bid | 52 | 10 | +0.1923 | +0.6000 | +0.2346 | +24.48% | [-47.92%, +98.86%] | 10 |

## 5. Gates, frozen evaluator, and artifacts
- Historical both-fold both-metric hits (vs B1_market_close, q_BH<=0.05, both cluster CIs>0): **3** M_SIDE|ALL; M_SIDE_RICH|ALL; M_FLOW|ALL.
- F3 taker ROI pass (15+ ET dates, both cluster CIs>0, q_BH<=0.05): **0** none.
- Maker ROI pass with 15+ dates: **0**; shadow dates=10<15 -> maker arms are diagnostic only.
- Verdict: **DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=True).
- Frozen evaluator `FBQ517_PRIMARY_ATT_DRIFT3_FLAT_TAKER_NO`: rows=232, metrics={"n": 232.0, "hit_rate": 0.53448276, "roi_post_fee": 0.08261277, "brier_model": 0.19051078, "brier_market": 0.19051078, "log_loss": 0.5654351}; blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 232, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-05 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 232.0, "claimed": 232.0, "units": "count", "rec.
- Frozen evaluator `FBQ517_HIST_F2_M_SIDE_RICH_B1CLOSE`: rows=47096, metrics={"n": 47096.0, "hit_rate": 0.5, "brier_model": 0.24511147, "brier_market": 0.24538144, "log_loss": 0.68325462}; blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 47096, "split": {"status": "CLEAN", "checks": ["dates parseable (2025-10-21 .. 2026-04-12)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 47096.0, "claimed": 47096.0, "units": "count".
- Artifacts: `research/freebuff_runs/fbq517_cos075_ap20261224_2020_marquee_retail_flow_toxicity.py`, `research/freebuff_runs/fbq517_cos075_ap20261224_2020_marquee_retail_flow_toxicity.json`, `research/freebuff_runs/fbq517_cos075_ap20261224_2020_marquee_retail_flow_toxicity.md`; temp prediction CSVs deleted after evaluation.

### Interpretation
The F1/F2 OOS probability recalibration beats `B1_market_close` on both Brier and log-loss with positive game- and date-clustered CIs and BH q<=0.05. The driver is the static retail YES-side bias (NO/under side realized above de-vig fair), with a small additional divergence term; the attention x flow interaction does not add robust OOS probability lift. F3 real-ask taker ROI for the drift/attention fade arms is not significantly positive across both clusters on 15+ ET dates, so EDGE=False. Maker evidence is diagnostic only because shadow dates <15.
