# FBQ-844 — Injury-news latency residual-over-market model (Dec-2026 Kalshi NBA props)

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

- **Confidence level:** High confidence that the residual-over-ask model has no exploitable edge in this Dec-2026 latency sample: expanding-WF F3 Brier/log-loss are worse than Kalshi ask and mid with clustered CI excluding 0 on the worse side, fee-adjusted ROI at real asks is strongly negative (primary thr0.02 ALL ROI -20.37%, game/date clustered CI < 0), and no cell passes BH or Holm. Low confidence for any broad claim about the latency window because only 8 settled ET test dates (<15 gate), 57 games, and 177 close-matched rows are available in the fixed Dec 13-26 window.

## Strongest counterargument first

nba_injury_snapshots has a median cadence of ~1.5h and Kalshi pregame quotes are ~30-40 min apart, so every observed ask may already be post-news; with only 8 settled ET test dates in the fixed Dec 13-26 window (results.jsonl has no NBA prop finals for Dec 14/26), the >=15-date EDGE gate cannot pass.

## Data, fixed split and guardrails

- Verified inputs: kalshi_pregame_snapshots=3,028,906; book_game_snapshots_dec=1,515,041; sharp_event_odds=5,442,994; nba_injury_snapshots=14,430; results.jsonl=31,540 lines.

- F3 quote_time_log+results coverage audit: legs=1,351,021, tickers=30,952, games=938, ET dates=20 (2026-12-03..2026-12-25), gate(15+ dates, 23k+ legs)=True.

- Injury snapshots: 144 snapshot times over 293 players; 1093 status transitions (Dec 3-26: 827); absent from report = Available. Latency window W=120 min after snap_ts to first Kalshi pregame snapshot of the team's next game.

- F3 latency entries: 29,181 unique ticker-snapshot entries; usable (results finalized, box present, non-DNP, spread<=0.05): 18,557; by cell={'TEAMMATE': 11474, 'OPPONENT': 6949, 'SELF': 111, 'OTHER': 23}; train ET dates=['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-10', '2026-12-12']; test ET dates=['2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25'].

- Historical F1/F2 real-vig consensus_main panel: 72,465 rows, seasons={'2023-24': 24378, '2024-25': 24801, '2025-26': 23286}, dates=472, fresh teammate out rows=20741, fresh return rows=20406; translated_main_fair used=0.

- ET slate dates (America/New_York), Nov 28-29 excluded, DNP excluded, exact taker fee ceil(7*p*(1-p)*100)/100, spread<=0.05, no maker-ROI claim, no SQLite opened, no bets/APIs/secrets.

## Event study: ask/mid drift from last pre-event snapshot to first post-event snapshot

| cell | mode | n pairs | games | dates | mean delta (pp) | placebo (pp) | excess (pp) | gid 95% CI (pp) | date 95% CI (pp) | p(excess>=0) |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|
| TEAMMATE | out_return | 15,405 | 80 | 15 | 0.015 | -0.026 | 0.041 | [-0.0241996268675693, 0.11414039054760128] | [-0.03763024489390075, 0.1105990768264703] | 0.87712 |
| TEAMMATE | all | 18,516 | 86 | 15 | 0.009 | 0.083 | -0.075 | [-0.15236764397611585, -0.0068073597033868425] | [-0.1735011036118804, -0.006571793315843599] | 0.01199 |
| OPPONENT | out_return | 16,568 | 81 | 16 | -0.013 | 0.064 | -0.077 | [-0.1671208827392759, -0.0015750688352042335] | [-0.17239343181466998, -0.0019264938393815144] | 0.02398 |
| OPPONENT | all | 20,081 | 87 | 16 | 0.016 | -0.039 | 0.056 | [-9.921403627840468e-05, 0.1171749050622159] | [-0.0002857729021465851, 0.11306366694930017] | 0.97403 |

## F3 OOS residual model vs baselines (expanding WF by ET date)

- OOS rows=11,336; dates=8; games=57.

- Brier: M_ASK=0.13077, M_MID=0.13075, MLP_ASK=0.13605, ASK=0.12987, MID=0.12974, B1_CLOSE(subset)=0.23829.

- log-loss: M_ASK=0.42202, M_MID=0.42197, MID=0.41876.

| model vs baseline | cell | metric | delta (model-base; <0 better) | n | gid 95% CI | date 95% CI | p_raw |
|---|---|---|---:|---:|---|---|---:|
| M_ASK_vs_ASK | ALL | brier | 0.000893 | 11,336 | [0.00034, 0.00149] | [0.00002, 0.00181] | 1.00000 |
| M_ASK_vs_ASK | ALL | logloss | 0.002710 | 11,336 | [0.00106, 0.00447] | [0.00004, 0.00561] | 1.00000 |
| M_ASK_vs_ASK | TEAMMATE | brier | 0.001073 | 7,567 | [0.00028, 0.00189] | [-0.00018, 0.00248] | 0.99700 |
| M_ASK_vs_ASK | TEAMMATE | logloss | 0.003273 | 7,567 | [0.00100, 0.00579] | [-0.00058, 0.00753] | 0.99800 |
| M_ASK_vs_ASK | OPPONENT | brier | 0.000490 | 3,719 | [-0.00014, 0.00111] | [0.00017, 0.00075] | 0.91908 |
| M_ASK_vs_ASK | OPPONENT | logloss | 0.001487 | 3,719 | [-0.00056, 0.00334] | [0.00074, 0.00243] | 0.92408 |
| M_ASK_vs_ASK | SELF | brier | 0.004511 | 40 | [-0.00046, 0.01140] | [0.00132, 0.01196] | 0.96304 |
| M_ASK_vs_ASK | SELF | logloss | 0.010805 | 40 | [-0.00169, 0.02631] | [0.00205, 0.03123] | 0.94306 |
| M_ASK_vs_MID | ALL | brier | 0.001022 | 11,336 | [0.00049, 0.00165] | [0.00024, 0.00185] | 1.00000 |
| M_ASK_vs_MID | ALL | logloss | 0.003259 | 11,336 | [0.00165, 0.00509] | [0.00070, 0.00586] | 1.00000 |
| M_ASK_vs_MID | TEAMMATE | brier | 0.001247 | 7,567 | [0.00052, 0.00211] | [0.00014, 0.00245] | 1.00000 |
| M_ASK_vs_MID | TEAMMATE | logloss | 0.003821 | 7,567 | [0.00169, 0.00633] | [0.00025, 0.00758] | 1.00000 |
| M_ASK_vs_MID | OPPONENT | brier | 0.000536 | 3,719 | [-0.00008, 0.00119] | [0.00028, 0.00086] | 0.94905 |
| M_ASK_vs_MID | OPPONENT | logloss | 0.002029 | 3,719 | [0.00011, 0.00427] | [0.00129, 0.00353] | 0.98002 |
| M_ASK_vs_MID | SELF | brier | 0.004067 | 40 | [-0.00010, 0.01003] | [0.00003, 0.01350] | 0.96304 |
| M_ASK_vs_MID | SELF | logloss | 0.011893 | 40 | [-0.00018, 0.02992] | [0.00030, 0.03894] | 0.97403 |
| M_MID_vs_ASK | ALL | brier | 0.000874 | 11,336 | [0.00032, 0.00148] | [0.00003, 0.00176] | 1.00000 |
| M_MID_vs_ASK | ALL | logloss | 0.002657 | 11,336 | [0.00090, 0.00446] | [0.00006, 0.00541] | 1.00000 |
| M_MID_vs_ASK | TEAMMATE | brier | 0.001093 | 7,567 | [0.00030, 0.00193] | [-0.00013, 0.00245] | 0.99800 |
| M_MID_vs_ASK | TEAMMATE | logloss | 0.003396 | 7,567 | [0.00089, 0.00601] | [-0.00031, 0.00742] | 0.99800 |
| M_MID_vs_ASK | OPPONENT | brier | 0.000403 | 3,719 | [-0.00021, 0.00102] | [0.00008, 0.00071] | 0.88511 |
| M_MID_vs_ASK | OPPONENT | logloss | 0.001112 | 3,719 | [-0.00091, 0.00293] | [0.00037, 0.00203] | 0.85614 |
| M_MID_vs_ASK | SELF | brier | 0.003459 | 40 | [-0.00058, 0.00856] | [0.00014, 0.01121] | 0.95305 |
| M_MID_vs_ASK | SELF | logloss | 0.008007 | 40 | [-0.00343, 0.02224] | [-0.00100, 0.02901] | 0.90809 |
| M_MID_vs_MID | ALL | brier | 0.001003 | 11,336 | [0.00046, 0.00163] | [0.00025, 0.00180] | 1.00000 |
| M_MID_vs_MID | ALL | logloss | 0.003206 | 11,336 | [0.00162, 0.00502] | [0.00093, 0.00565] | 1.00000 |
| M_MID_vs_MID | TEAMMATE | brier | 0.001267 | 7,567 | [0.00051, 0.00215] | [0.00022, 0.00243] | 1.00000 |
| M_MID_vs_MID | TEAMMATE | logloss | 0.003944 | 7,567 | [0.00176, 0.00639] | [0.00072, 0.00751] | 1.00000 |
| M_MID_vs_MID | OPPONENT | brier | 0.000449 | 3,719 | [-0.00016, 0.00112] | [0.00015, 0.00084] | 0.91209 |
| M_MID_vs_MID | OPPONENT | logloss | 0.001653 | 3,719 | [-0.00027, 0.00374] | [0.00094, 0.00309] | 0.94705 |
| M_MID_vs_MID | SELF | brier | 0.003016 | 40 | [-0.00193, 0.00947] | [-0.00211, 0.01274] | 0.87712 |
| M_MID_vs_MID | SELF | logloss | 0.009095 | 40 | [-0.00446, 0.02887] | [-0.00460, 0.03673] | 0.87313 |
| MLP_ASK_vs_ASK | ALL | brier | 0.006178 | 11,336 | [0.00394, 0.00846] | [0.00350, 0.00896] | 1.00000 |
| MLP_ASK_vs_ASK | ALL | logloss | 0.018512 | 11,336 | [0.01163, 0.02525] | [0.01076, 0.02610] | 1.00000 |
| MLP_ASK_vs_ASK | TEAMMATE | brier | 0.005887 | 7,567 | [0.00302, 0.00868] | [0.00263, 0.00948] | 1.00000 |
| MLP_ASK_vs_ASK | TEAMMATE | logloss | 0.017969 | 7,567 | [0.00978, 0.02648] | [0.00760, 0.02865] | 1.00000 |
| MLP_ASK_vs_ASK | OPPONENT | brier | 0.006842 | 3,719 | [0.00412, 0.00994] | [0.00394, 0.00840] | 1.00000 |
| MLP_ASK_vs_ASK | OPPONENT | logloss | 0.019913 | 3,719 | [0.01095, 0.02952] | [0.01253, 0.02476] | 1.00000 |
| MLP_ASK_vs_ASK | SELF | brier | -0.004625 | 40 | [-0.02099, 0.00625] | [-0.01949, 0.00529] | 0.20979 |
| MLP_ASK_vs_ASK | SELF | logloss | -0.015040 | 40 | [-0.05361, 0.01168] | [-0.05205, 0.00963] | 0.15485 |
| MLP_ASK_vs_MID | ALL | brier | 0.006307 | 11,336 | [0.00414, 0.00859] | [0.00379, 0.00895] | 1.00000 |
| MLP_ASK_vs_MID | ALL | logloss | 0.019061 | 11,336 | [0.01234, 0.02586] | [0.01189, 0.02631] | 1.00000 |
| MLP_ASK_vs_MID | TEAMMATE | brier | 0.006061 | 7,567 | [0.00324, 0.00884] | [0.00285, 0.00952] | 1.00000 |
| MLP_ASK_vs_MID | TEAMMATE | logloss | 0.018516 | 7,567 | [0.01043, 0.02697] | [0.00835, 0.02890] | 1.00000 |
| MLP_ASK_vs_MID | OPPONENT | brier | 0.006888 | 3,719 | [0.00406, 0.00997] | [0.00415, 0.00831] | 1.00000 |
| MLP_ASK_vs_MID | OPPONENT | logloss | 0.020455 | 3,719 | [0.01147, 0.03008] | [0.01391, 0.02457] | 1.00000 |
| MLP_ASK_vs_MID | SELF | brier | -0.005069 | 40 | [-0.02415, 0.00629] | [-0.01913, 0.00416] | 0.23377 |
| MLP_ASK_vs_MID | SELF | logloss | -0.013952 | 40 | [-0.05967, 0.01307] | [-0.04811, 0.00882] | 0.18482 |
| M_ASK_vs_B1_CLOSE | ALL_CLOSE_MATCHED | brier | 0.006214 | 177 | [-0.00105, 0.01507] | [0.00071, 0.01380] | 0.95005 |
| M_ASK_vs_B1_CLOSE | ALL_CLOSE_MATCHED | logloss | 0.013778 | 177 | [-0.00251, 0.03353] | [0.00200, 0.03022] | 0.94805 |
| M_MID_vs_B1_CLOSE | ALL_CLOSE_MATCHED | brier | 0.006360 | 177 | [-0.00079, 0.01512] | [0.00162, 0.01354] | 0.96004 |
| M_MID_vs_B1_CLOSE | ALL_CLOSE_MATCHED | logloss | 0.014084 | 177 | [-0.00179, 0.03294] | [0.00370, 0.02975] | 0.96004 |
| MLP_ASK_vs_B1_CLOSE | ALL_CLOSE_MATCHED | brier | 0.009526 | 177 | [-0.00583, 0.02547] | [-0.00059, 0.02258] | 0.86713 |
| MLP_ASK_vs_B1_CLOSE | ALL_CLOSE_MATCHED | logloss | 0.023563 | 177 | [-0.01022, 0.05871] | [0.00208, 0.05014] | 0.90210 |

## F3 fee-adjusted ROI (real Kalshi asks, flat $1, exact taker fee) vs price-matched placebo

| cell (edge threshold) | n bets | games | dates | ROI post-fee | gid 95% CI | date 95% CI | p(ROI<=0) | placebo ROI | diff vs placebo | placebo CI(gid) |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|
| thr0.02|ALL | 1,392 | 39 | 8 | -20.37% | -27.37%, -13.36% | -23.89%, -5.61% | 1.00000 | -10.76% | -9.37% | -16.09%, -3.04% |
| thr0.02|TEAMMATE | 1,102 | 30 | 8 | -21.30% | -29.33%, -13.38% | -25.15%, 7.42% | 1.00000 | -10.95% | -10.11% | -17.26%, -3.51% |
| thr0.02|OPPONENT | 289 | 28 | 8 | -16.57% | -27.91%, -2.55% | -19.56%, -10.42% | 0.98901 | -10.06% | -6.30% | -17.73%, 7.15% |
| thr0.02|SELF | 1 | 1 | 1 | -100.00% | -100.00%, -100.00% | -100.00%, -100.00% | 1.00000 | -9.11% | -90.89% | -90.89%, -90.89% |
| thr0.01|ALL | 2,623 | 49 | 8 | -14.68% | -21.28%, -6.58% | -17.36%, -4.21% | 0.99900 | -10.80% | -3.69% | -10.24%, 3.88% |
| thr0.03|ALL | 838 | 30 | 8 | -19.74% | -28.98%, -10.59% | -25.22%, 10.52% | 1.00000 | -10.91% | -8.58% | -19.07%, 0.66% |

## Historical F1/F2 walk-forward vs B1_market_close (real-vig consensus_main)

| fold | train seasons | test season | n test | Brier model | Brier B1 | dBrier | gid 95% CI | p_raw | logloss model | logloss B1 | dLogLoss | gid 95% CI | p_raw |
|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---|---:|
| F1 | 2023-24 | 2024-25 | 24,801 | 0.24513 | 0.24530 | -0.000164 | [-0.00047, 0.00014] | 0.13686 | 0.68327 | 0.68361 | -0.000339 | [-0.00096, 0.00027] | 0.13686 |
| F2 | 2023-24,2024-25 | 2025-26 | 23,286 | 0.24542 | 0.24573 | -0.000310 | [-0.00062, -0.00001] | 0.02498 | 0.68390 | 0.68453 | -0.000636 | [-0.00128, -0.00002] | 0.02498 |

Historical ROI (edge>=2c, real consensus asks, flat $1, exact fee):

| fold | cell | n | dates | ROI post-fee | gid 95% CI | date 95% CI | p(ROI<=0) | placebo ROI | diff vs placebo |
|---|---|---:|---:|---:|---|---|---:|---:|---:|
| F1 | ALL | 25 | 4 | 28.71% | -3.70%, 79.90% | -3.70%, 79.90% | 0.03996 | -4.63% | 33.36% |
| F1 | TEAMMATE | 1 | 1 | 123.38% | 123.38%, 123.38% | 123.38%, 123.38% | 0.00100 | 10.04% | 113.34% |
| F1 | OPPONENT | 24 | 3 | 24.78% | -100.00%, 69.05% | -100.00%, 69.05% | 0.03996 | -5.25% | 30.03% |
| F2 | ALL | 1 | 1 | -100.00% | -100.00%, -100.00% | -100.00%, -100.00% | 1.00000 | 6.96% | -106.96% |
| F2 | TEAMMATE | 1 | 1 | -100.00% | -100.00%, -100.00% | -100.00%, -100.00% | 1.00000 | 6.96% | -106.96% |
| F2 | OPPONENT | 0 | 0 | n/a | n/a, n/a | n/a, n/a | n/a | n/a | n/a |

## Feature discovery: new candidate variables (strict WF OOS, BH/Holm across all tests)

Candidates: rotation-microstructure `c_rot_vacuum` (sum prior-5-game minutes share of freshly Out teammates), schedule/fatigue `c_rest_days` (team rest days before game), opportunity/box form `c_form_gap` (player prior-5-game stat mean minus line).

| fold | candidate | n | dBrier vs base/ask | gid 95% CI | date 95% CI | p_raw |
|---|---|---:|---:|---|---|---:|
| F1 | BASE+c_rot_vacuum | 24,801 | -0.000008 | [-0.00001, -0.00000] | [-0.00002, -0.00000] | 0.01698 |
| F1 | BASE+c_rest_days | 24,801 | 0.000019 | [-0.00002, 0.00006] | [-0.00001, 0.00005] | 0.81918 |
| F1 | BASE+c_form_gap | 24,801 | 0.000080 | [-0.00001, 0.00017] | [-0.00001, 0.00017] | 0.95604 |
| F2 | BASE+c_rot_vacuum | 23,286 | 0.000020 | [-0.00001, 0.00005] | [-0.00001, 0.00005] | 0.90010 |
| F2 | BASE+c_rest_days | 23,286 | 0.000002 | [-0.00000, 0.00001] | [-0.00000, 0.00001] | 0.72827 |
| F2 | BASE+c_form_gap | 23,286 | -0.000024 | [-0.00005, 0.00000] | [-0.00005, 0.00000] | 0.03497 |
| F3 | BASE+c_rot_vacuum | 11,336 | 0.000979 | [0.00034, 0.00165] | [-0.00002, 0.00202] | 0.99900 |
| F3 | BASE+c_rest_days | 11,336 | 0.001284 | [0.00040, 0.00245] | [0.00019, 0.00246] | 0.99700 |
| F3 | BASE+c_form_gap | 11,336 | 0.000839 | [0.00028, 0.00147] | [0.00001, 0.00166] | 0.99900 |

## Multiplicity, frozen evaluator, blind recompute

- Multiplicity ledger tests=89 (min p=0.00100); BH q<=0.05: 4; Holm q<=0.05: 0.

- frozen_evaluator all: n=11336, Brier=0.13077, Brier_market=0.12987, log_loss=0.42202, ROI_post_fee=-12.28%, cluster95=[-0.18149090411842236, -0.055520396917979].

- frozen_evaluator sel: n=1392, Brier=0.17067, Brier_market=0.16500, log_loss=0.52321, ROI_post_fee=-20.37%, cluster95=[-0.2749228613126468, -0.13466938303051518].

- blind_recompute: result=REPRO_OK_NO_EDGE, reproduction_ok=True, promotion_edge=FAIL, brier_skill_vs_market=-0.00688.


## Gate and decision

- F3 settled ET dates in fixed test window=8 (>=15 required for EDGE); F3 coverage audit gate=True.

- Score gate: F3 vs Kalshi mid=False; F3 vs B1 close subset=False; F1/F2 vs B1 close=False.

- ROI gate: n>=50=True; dates>=15=False; ROI>0+cluster CI>0=False; BH/Holm significant=False.

- **Decision: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Calibration/process wins without ROI proof cap at DEPLOYABLE FIX; EDGE requires all score, ROI, clustered-CI, multiplicity and coverage gates simultaneously.

## Artifacts and hygiene

- Script: `fbq844_ml_injury_news_latency_residual_over_market.py`; metrics: `fbq844_ml_injury_news_latency_residual_over_market.json`; report: `fbq844_ml_injury_news_latency_residual_over_market.md`.

- Compact eval JSONs kept in `fbq844_work/`; all intermediate raw parquet/CSV dumps deleted after evaluation.

- OOS prediction CSV not retained (NO EDGE/INCONCLUSIVE per artifact rule).

- No bets, RFQs, trading APIs, secrets, live wiring, SQLite writes or git push.

