# XRES-036: NBA Halftime Live-Total Middle Corridor & Asymmetric 2H Under Weighting (Walk-Forward)

**Study ID:** XRES-036 | **Authored by:** X Alpha Scanner | **Timestamp:** 2026-12-25T19:59:52Z
**Final promotion verdict: FAIL** (EDGE=False, DEPLOYABLE_FIX=False, promoted=False). The strategy is **not promoted**: the ex-ante tradable program (pregame Over in all games + live Under on triggered cost-capped games) has negative OOS ROI at 2c slippage in both arms, the observed-live real-ask arm never reaches 100 qualifying games, and the positive pair-conditional ROI in the modeled-live arm is a selection on the fast-1H trigger that is unknown pregame.

Artifacts: `research/freebuff_runs/xres036_nba_halftime_live_total_middle_corridor.py`, `research/freebuff_runs/xres036_nba_halftime_live_total_middle_corridor.json`, this report, and `research/freebuff_runs/xres036_frozen_eval_summary.json`.

## 0. Headline findings
- **Observed-live real Kalshi asks (Arm A, n=91, 16 ET dates):** delta>=8 & C_max<=1.07 has n=23 qualifying games, middle hit rate 30.435% vs 0c break-even 4.391%, pair-conditional ROI at 2c=20.337% (95% CI gid [4.207%, 37.263%]). Sample is <100 so the gate fails.
- **Modeled-live walk-forward (Arm B, 2025-26 train n=1231 -> 2026-27 OOS n=430, 60 ET dates):** delta>=8 & C_max<=1.07 has n=106 qualifying games, middle hit rate 37.736% vs 0c break-even 5.574%, pair-conditional ROI at 2c=25.702%; this is the only cell meeting n>=100 and positive conditional-pair ROI with positive CI lower bound under the base modeled price proxy.
- **Ex-ante program Arm A (pregame Over in all 91 games + Under on 23 triggered/capped games):** OOS ROI at 2c=-7.990% (pregame Over alone -2.795%; live Under leg alone -28.401%).
- **Ex-ante program Arm B (pregame Over in all 430 games + Under on 106 triggered/capped games):** OOS ROI at 2c=-10.405% (pregame Over alone -11.587%; live Under leg alone -5.660%). The positive conditional-pair ROI is offset by the pregame Over carried in untriggered games.
- **2H regression & calibration:** 2H total = -11.542 + (-0.002)*S_1H + 0.549*L_pre (train R2=0.086); OOS 2026-27 2H RMSE=13.28, R2=0.052. OOS Brier of model P(Under at L_ht_model)=0.2493 (ECE=0.0299), P(middle) Brier=0.0775.
- **Asymmetric Under overweighting:** no 2H 3P%/pace regression mechanism found in 2025-26 train (H2 total on 1H 3P% coef -3.52 pts per 1.0 3P%, SE 4.77; H2 3P% on 1H 3P% coef 0.021, SE 0.029); overweighting the Under leg does not improve Sharpe or tail drawdown.

## 1. Data, coverage and guardrails
- **F3 coverage gate (CoS-064):** quote_time_log unique legs=65,549, ET dates=24 (2026-12-03..2026-12-26); results.jsonl rows=30,802, settled binary=30,437, settled ET dates=22; gate=True.
- **Guardrail 1 (real-vig):** fs_parlay_legs NBA audit `{'nba_rows': 779307, 'price_source_counts': {'translated_main_fair': 631421, 'consensus_main': 147886}, 'translated_main_fair_used': 0}`; translated_main_fair rows used=0. Arm A uses real Kalshi asks; Arm B uses DraftKings real-vig no-vig fair + spread proxy and modeled live ask (clearly separated).
- **Guardrail 2 (ET joins):** all UTC timestamps converted to America/New_York ET `slate_date`; quote-log ET date vs game_events game_date mismatches = 0; no UTC[:10] slicing. Observed-live F3 panel has 16 ET dates; full quote/results F3 gate passed.
- **Historical game/1H coverage by season:** {'2023-24': {'n_games': 1231, 'with_total_line': 1231, 'with_1h_scores': 0, 'with_final_scores': 1231}, '2024-25': {'n_games': 1230, 'with_total_line': 1230, 'with_1h_scores': 0, 'with_final_scores': 1230}, '2025-26': {'n_games': 1231, 'with_total_line': 1231, 'with_1h_scores': 1231, 'with_final_scores': 1231}}. Local 1H team scores exist only for 2025-26 (n=1231) and 2026-27 partial (n=430); 2023-24 (n=1231) and 2024-25 (n=1230) have closing totals but no local 1H scores, so they are excluded from the corridor universe and documented.
- **1H 3P%/pace play-by-play coverage:** slim parsed 1237 files (matched 2025-26 1231/1231); v2 parsed 342 files (matched 2026-27 OOS 318/430 = 73.953%; observed F3 73/91 = 80.220%).
- **Observed-live F3 panel:** live main events=133 (new schema 106, v1 27); with pregame quote=103; with pregame+outcome=91; ET dates=16. Pregame Over ask mean 0.503 (median 0.500); live Under ask mean 0.508 (median 0.510); C0 taker mean 1.051 (min 0.990, max 1.280).
- **Modeled-live OOS panel:** DraftKings total selected last observed pregame row per event; events=463, with results=430, OOS universe=430 across 60 ET dates (2026-10-21..2026-12-25); selected closing statuses `{'observed_pregame': 263, 'retrospective_close_timing_unverified': 121, 'last_observed_pregame_within_15m': 71}`.
- **Guardrail 3 (maker sim):** `maker_fill_simulator.py` run on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`; shadow rows=9989, NBA rows=5536, NBA dates=9, has KXNBATOTAL=False. No maker-priced ROI or EDGE claim is made; maker fee-schedule columns are fee-sensitivity only, and the NBA prop fill-adverse-selection diagnostic is reported in Section 7.

## 2. Method
- **Universe:** games with pregame closing total L_pre, 1H score S_1H, and a live halftime total line L_ht (observed-live real Kalshi Q3-start line in Arm A; modeled-live out-of-sample line in Arm B), plus final total F. Middle corridor = L_pre < F < L_ht.
- **Modeled live line (strictly OOS):** OLS final_total ~ 1 + S_1H + L_pre fit on 2025-26; L_ht_model = floor(pred_final) + 0.5 (nearest half-point line, ties up). Student-t residuals (grid df fit on train residuals) give calibrated probabilities P(F>L_pre), P(F<L_ht), P(middle).
- **Triggers:** delta_L = L_ht - L_pre in {+8,+10,+12,+15,+18}, interpreted as delta_L >= threshold (entry when the fast-1H shift reaches the threshold); exact delta_L bucket counts are also reported.
- **Cost cap:** p_over + p_under + Kalshi fees <= C_max, C_max in {1.03,1.05,1.07}, evaluated on decision-time (0c) taker asks+fees.
- **Equal sizing (1.0x Over / 1.0x Under):** cost C_total = p_over + p_under + f(p_over) + f(p_under), f(p)=ceil(0.07*p*(1-p)*100)/100 per contract; middle payout 2.00 -> profit 2.00-C_total; outside payout 1.00 -> loss C_total-1.00; break-even middle hit rate = mean(C_total-1.00).
- **Asymmetric Under overweight:** 1.0x Over / w_u Under, w_u in {1.25,1.50}; evaluated unconditionally on all qualifiers, mixed (overweight only on conditioned games, equal otherwise), and on the conditioned subset. Conditioned = extreme 1H 3P% (>= 80th pct train) OR 1H pace anomaly (pace residual vs L_pre >= 80th pct train).
- **Slippage & fees:** 0c, 1c, 2c, 3c added to each leg's ask; taker rate 0.07; maker fee schedules 0.0 (standard) and 0.0175 (maker_fee) shown as hypothetical fee-schedule sensitivity only (no maker-fill claim).
- **Metrics:** sample counts per season and delta_L bucket, empirical middle hit rate vs break-even hit rate, net ROI% = sum(net)/sum(cost), Brier/ECE/calibration of the 2H regression and probability model, max drawdown of chronological cumulative P&L, Sharpe per bet, game-cluster and date-cluster bootstrap 95% CI on OOS ROI (B=2000), one-sided p (ROI<=0), Benjamini-Hochberg q across grid cells.
- **Walk-forward:** fit 2025-26 (n=1231) -> OOS test 2026-27 partial (n=430, 2026-10-21..2026-12-25), zero lookahead. Supplementary within-2025-26 chronological folds (N1 cutoff 2026-02-01; N2 cutoff 2026-03-01) are reported separately.
- **Two ROI views (kept separate):** (i) pair-conditional ROI on triggered/cost-capped games, which conditions on a fast 1H; (ii) ex-ante program ROI: buy pregame Over in every universe game, add live Under only on triggered/cost-capped games. Only (ii) is implementable without knowing the 1H trigger pregame.

## 3. 2H regression, validation and calibration
- **Train 2025-26 final-total regression:** n=1231, features ['intercept', 's1h', 'L_pre'], beta [-11.5423, 0.9978, 0.5492], SE [11.7674, 0.0325, 0.053], R2=0.519, RMSE=13.77, MAE=10.92; Student-t residual mu=-0.000, scale=13.774, df=25.
- **Train 2H total regression:** n=1231, features ['intercept', 's1h', 'L_pre'], beta [-11.5423, -0.0022, 0.5492], SE [11.7674, 0.0325, 0.053], R2=0.086, RMSE=13.77; H2 on L_pre only beta [-11.5707, 0.5482], R2=0.086.
- **OOS 2026-27 2H regression:** n=430, RMSE=13.28, MAE=10.56, R2=0.052, bias(pred-actual)=-0.073.
- **Observed-live line validation (Arm A n=91):** corr(model L_ht, observed L_ht)=0.953, MAE=3.38, bias(model-observed)=-0.59; corr(delta model, delta observed)=0.943; observed delta mean/sd=0.26/12.65, model delta mean/sd=-0.33/10.66.
- **OOS 2026-27 probability scores:** Under-leg model Brier=0.2493 (base-rate 0.2497, skill 0.002, ECE=0.0299, cal slope=5.384); Middle model Brier=0.0775 (ECE=0.0254); Over-leg model Brier=0.1700 (ECE=0.0552).
- **Observed-live model vs real Kalshi ask (n=91):** Under-leg model Brier=0.2716 (ECE=0.1413) vs market ask Brier=0.2484 (ECE=0.0129); Middle model Brier=0.1003.
- **Mechanism (train 2025-26):** H2 total on 1H 3P%/pace_resid/L_pre beta [-10.223, -3.522, 0.095, 0.548] SE [11.895, 4.772, 0.072, 0.051] R2=0.088; H2 3P% on 1H 3P% beta [0.321, 0.021, 0.0] SE [0.073, 0.029, 0.0]; H2 pace on 1H pace beta [15.393, 0.215, 0.233] SE [5.012, 0.03, 0.023].
- **Conditioning thresholds (train 2025-26 only):** 1H 3P% q80=0.4324, pace residual q80=4.551; conditioned rate train=36.637%; OOS 2026-27 stats available 318/430 (73.953%).

## 4. Arm A — Observed-live real Kalshi asks (F3 Dec-2026)
Real pregame Kalshi Over ask + real Q3-start Kalshi Under ask at the live main line; middle corridor payoff with taker fees. Pair-conditional view conditions on trigger.

| delta_L bucket | n | share | middle hit | mean delta | mean C0 takers |
|---|---:|---:|---:|---:|---:|
| < 0 | 41 | 45.055% | 0.000% | -10.73 | 1.044 |
| 0 to <4 | 10 | 10.989% | 0.000% | 0.80 | 1.063 |
| 4 to <8 | 12 | 13.187% | 25.000% | 4.83 | 1.063 |
| 8 to <10 | 7 | 7.692% | 14.286% | 8.00 | 1.051 |
| 10 to <12 | 6 | 6.593% | 50.000% | 10.00 | 1.057 |
| 12 to <15 | 6 | 6.593% | 33.333% | 13.33 | 1.032 |
| 15 to <18 | 0 | 0.000% | n/a | n/a | n/a |
| >= 18 | 9 | 9.890% | 44.444% | 22.44 | 1.062 |

Grid cells (taker fees, 2c slippage per leg; CI = 95% game-cluster bootstrap):
| delta>= | C_max | n | hit | break-even 0c | ROI 0c | ROI 1c | ROI 2c | ROI 3c | ROI 2c CI (gid) | Sharpe | max DD |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| 8 | 1.03 | 10 | 30.000% | 2.100% | 27.326% | 24.880% | 22.526% | 20.259% | [-5.571%, 50.943%] | 0.49 | 0.230 |
| 8 | 1.05 | 14 | 21.429% | 2.857% | 18.056% | 15.804% | 13.636% | 11.549% | [-6.231%, 34.228%] | 0.34 | 0.490 |
| 8 | 1.07 | 23 | 30.435% | 4.391% | 24.948% | 22.599% | 20.337% | 18.157% | [4.207%, 37.263%] | 0.47 | 0.420 |
| 10 | 1.03 | 8 | 25.000% | 2.000% | 22.549% | 20.192% | 17.925% | 15.741% | [-5.993%, 53.121%] | 0.41 | 0.370 |
| 10 | 1.05 | 9 | 22.222% | 2.333% | 19.435% | 17.146% | 14.943% | 12.821% | [-6.348%, 36.986%] | 0.36 | 0.460 |
| 10 | 1.07 | 17 | 35.294% | 4.412% | 29.577% | 27.142% | 24.797% | 22.536% | [3.880%, 45.712%] | 0.55 | 0.310 |
| 12 | 1.03 | 6 | 16.667% | 2.000% | 14.379% | 12.179% | 10.063% | 8.025% | [-5.956%, 41.509%] | 0.26 | 0.240 |
| 12 | 1.05 | 7 | 14.286% | 2.429% | 11.576% | 9.439% | 7.383% | 5.402% | [-6.791%, 34.771%] | 0.21 | 0.330 |
| 12 | 1.07 | 13 | 38.462% | 4.462% | 32.548% | 30.058% | 27.660% | 25.348% | [6.157%, 53.425%] | 0.60 | 0.130 |
| 15 | 1.03 | 2 | 0.000% | 2.500% | -2.439% | -4.306% | -6.103% | -7.834% | [-6.542%, -5.660%] | -9.79 | 0.060 |
| 15 | 1.05 | 2 | 0.000% | 2.500% | -2.439% | -4.306% | -6.103% | -7.834% | [-6.542%, -5.660%] | -9.79 | 0.060 |
| 15 | 1.07 | 7 | 42.857% | 5.571% | 35.318% | 32.802% | 30.378% | 28.041% | [4.031%, 67.526%] | 0.63 | 0.110 |
| 18 | 1.03 | 2 | 0.000% | 2.500% | -2.439% | -4.306% | -6.103% | -7.834% | [-6.542%, -5.660%] | -9.79 | 0.060 |
| 18 | 1.05 | 2 | 0.000% | 2.500% | -2.439% | -4.306% | -6.103% | -7.834% | [-6.542%, -5.660%] | -9.79 | 0.060 |
| 18 | 1.07 | 7 | 42.857% | 5.571% | 35.318% | 32.802% | 30.378% | 28.041% | [4.031%, 67.526%] | 0.63 | 0.110 |

Ex-ante program (pregame Over in all 91 games + Under only on triggered/capped games), 2c slippage cells:
| delta>= | C_max | n hedged | program ROI 2c | Over-only ROI | Under-leg standalone ROI | program CI (gid) |
|---:|---:|---:|---:|---:|---:|---|
| 8 | 1.03 | 10 | -4.849% | -2.795% | -24.099% | [-22.368%, 11.997%] |
| 8 | 1.05 | 14 | -6.756% | -2.795% | -32.976% | [-22.903%, 8.641%] |
| 8 | 1.07 | 23 | -7.990% | -2.795% | -28.401% | [-22.832%, 6.730%] |
| 10 | 1.03 | 8 | -6.682% | -2.795% | -52.381% | [-23.441%, 10.054%] |
| 10 | 1.05 | 9 | -7.664% | -2.795% | -58.071% | [-24.176%, 8.373%] |
| 10 | 1.07 | 17 | -7.975% | -2.795% | -35.484% | [-24.944%, 9.466%] |
| 12 | 1.03 | 6 | -6.702% | -2.795% | -68.153% | [-23.651%, 9.851%] |
| 12 | 1.05 | 7 | -7.704% | -2.795% | -73.046% | [-24.632%, 10.240%] |
| 12 | 1.07 | 13 | -6.195% | -2.795% | -29.775% | [-23.916%, 10.459%] |
| 15 | 1.03 | 2 | -4.762% | -2.795% | -100.000% | [-23.413%, 13.142%] |
| 15 | 1.05 | 2 | -4.762% | -2.795% | -100.000% | [-22.988%, 13.288%] |
| 15 | 1.07 | 7 | -4.189% | -2.795% | -22.078% | [-23.122%, 12.529%] |
| 18 | 1.03 | 2 | -4.762% | -2.795% | -100.000% | [-23.544%, 13.118%] |
| 18 | 1.05 | 2 | -4.762% | -2.795% | -100.000% | [-22.452%, 13.201%] |
| 18 | 1.07 | 7 | -4.189% | -2.795% | -22.078% | [-21.963%, 13.037%] |

Asymmetric Under sizing (Arm A, delta>=8, C_max<=1.07, taker 2c; w_u applied to all / mixed conditional / conditional subset):
| w_u | mode | n | hit | ROI 2c | CI (gid) | Sharpe | max DD | worst trade |
|---:|---|---:|---:|---:|---|---:|---:|---:|
| 1.25 | all | 23 | 30.435% | 14.412% | [-3.225%, 33.545%] | 0.31 | 1.138 | -0.263 |
| 1.25 | conditional_mixed | 23 | 30.435% | 18.969% | [2.080%, 37.117%] | 0.42 | 0.693 | -0.258 |
| 1.25 | conditional_subset | 11 | 36.364% | 23.065% | [-2.659%, 49.950%] | 0.47 | 0.403 | -0.258 |
| 1.50 | all | 23 | 30.435% | 10.524% | [-8.598%, 33.802%] | 0.21 | 1.805 | -0.405 |
| 1.50 | conditional_mixed | 23 | 30.435% | 18.216% | [0.555%, 39.528%] | 0.39 | 0.945 | -0.395 |
| 1.50 | conditional_subset | 11 | 36.364% | 21.253% | [-8.103%, 52.183%] | 0.41 | 0.655 | -0.395 |

## 5. Arm B — Modeled-live chronological walk-forward 2025-26 -> 2026-27 OOS
Prices are modeled proxies (DraftKings no-vig over prob + 0.5c half-spread; live Under ask = 0.51) and L_ht is the calibrated OOS model line: modeled-live/modeled-price, NOT real Kalshi asks.

| delta_L bucket | n | share | middle hit | mean delta | mean C0 takers |
|---|---:|---:|---:|---:|---:|
| < 0 | 225 | 52.326% | 0.000% | -10.00 | 1.054 |
| 0 to <4 | 51 | 11.860% | 1.961% | 1.43 | 1.054 |
| 4 to <8 | 48 | 11.163% | 20.833% | 5.40 | 1.056 |
| 8 to <10 | 22 | 5.116% | 36.364% | 8.45 | 1.058 |
| 10 to <12 | 20 | 4.651% | 25.000% | 10.15 | 1.057 |
| 12 to <15 | 27 | 6.279% | 37.037% | 13.00 | 1.055 |
| 15 to <18 | 16 | 3.721% | 25.000% | 16.19 | 1.053 |
| >= 18 | 21 | 4.884% | 61.905% | 23.52 | 1.055 |

Grid cells (taker fees, 2c slippage; CI = 95% game-cluster bootstrap; BH q on one-sided gid p):
| delta>= | C_max | n | hit | break-even 0c | ROI 0c | ROI 1c | ROI 2c | ROI 3c | ROI 2c CI (gid) | p one-sided | q BH | Sharpe | max DD |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| 8 | 1.05 | 21 | 47.619% | 4.640% | 41.074% | 38.428% | 35.880% | 33.423% | [14.028%, 53.479%] | 0.000 | 0.001 | 0.76 | 0.177 |
| 8 | 1.07 | 106 | 37.736% | 5.574% | 30.464% | 28.039% | 25.702% | 23.448% | [17.152%, 34.372%] | 0.000 | 0.001 | 0.58 | 0.850 |
| 10 | 1.05 | 17 | 52.941% | 4.654% | 46.140% | 43.400% | 40.760% | 38.216% | [19.105%, 62.398%] | 0.000 | 0.001 | 0.86 | 0.177 |
| 10 | 1.07 | 84 | 38.095% | 5.509% | 30.884% | 28.450% | 26.104% | 23.842% | [16.399%, 35.870%] | 0.000 | 0.001 | 0.59 | 0.850 |
| 12 | 1.05 | 16 | 56.250% | 4.669% | 49.281% | 46.482% | 43.786% | 41.187% | [20.781%, 66.782%] | 0.000 | 0.001 | 0.93 | 0.177 |
| 12 | 1.07 | 64 | 42.188% | 5.450% | 34.839% | 32.329% | 29.911% | 27.580% | [19.730%, 41.345%] | 0.000 | 0.001 | 0.66 | 0.953 |
| 15 | 1.05 | 10 | 50.000% | 4.667% | 43.312% | 40.625% | 38.037% | 35.542% | [10.462%, 65.596%] | 0.002 | 0.002 | 0.79 | 0.174 |
| 15 | 1.07 | 37 | 45.946% | 5.412% | 38.452% | 35.874% | 33.391% | 30.996% | [18.655%, 48.208%] | 0.000 | 0.001 | 0.72 | 0.761 |
| 18 | 1.05 | 6 | 66.667% | 4.742% | 59.121% | 56.140% | 53.268% | 50.500% | [22.533%, 83.983%] | 0.001 | n/a | 1.12 | 0.089 |
| 18 | 1.07 | 21 | 61.905% | 5.485% | 53.486% | 50.630% | 47.879% | 45.226% | [30.334%, 65.526%] | 0.000 | 0.001 | 1.05 | 0.306 |

Ex-ante program (pregame Over in all 430 OOS games + Under only on triggered/capped games), 2c slippage cells:
| delta>= | C_max | n hedged | program ROI 2c | Over-only ROI | Under-leg standalone ROI | program CI (gid) |
|---:|---:|---:|---:|---:|---:|---|
| 8 | 1.03 | 0 | -11.587% | -11.587% | n/a | [-20.622%, -3.028%] |
| 8 | 1.05 | 21 | -10.452% | -11.587% | 12.554% | [-18.765%, -1.622%] |
| 8 | 1.07 | 106 | -10.405% | -11.587% | -5.660% | [-17.384%, -3.125%] |
| 10 | 1.03 | 0 | -11.587% | -11.587% | n/a | [-20.099%, -2.669%] |
| 10 | 1.05 | 17 | -11.286% | -11.587% | -3.743% | [-19.608%, -2.912%] |
| 10 | 1.07 | 84 | -11.889% | -11.587% | -13.420% | [-19.561%, -4.101%] |
| 12 | 1.03 | 0 | -11.587% | -11.587% | n/a | [-20.135%, -3.454%] |
| 12 | 1.05 | 16 | -11.085% | -11.587% | 2.273% | [-19.687%, -2.661%] |
| 12 | 1.07 | 64 | -12.375% | -11.587% | -17.614% | [-19.939%, -4.784%] |
| 15 | 1.03 | 0 | -11.587% | -11.587% | n/a | [-20.115%, -2.101%] |
| 15 | 1.05 | 10 | -11.530% | -11.587% | -9.091% | [-19.597%, -3.054%] |
| 15 | 1.07 | 37 | -11.977% | -11.587% | -16.462% | [-20.499%, -3.912%] |
| 18 | 1.03 | 0 | -11.587% | -11.587% | n/a | [-20.126%, -3.013%] |
| 18 | 1.05 | 6 | -11.131% | -11.587% | 21.212% | [-19.986%, -2.972%] |
| 18 | 1.07 | 21 | -10.452% | -11.587% | 12.554% | [-18.182%, -2.282%] |

Asymmetric Under sizing (Arm B, delta>=8, C_max<=1.07, taker 2c):
| w_u | mode | n | hit | ROI 2c | CI (gid) | Sharpe | max DD | worst trade |
|---:|---|---:|---:|---:|---|---:|---:|---:|
| 1.25 | all | 106 | 37.736% | 21.711% | [13.283%, 30.824%] | 0.46 | 2.132 | -0.248 |
| 1.25 | conditional_mixed | 106 | 37.736% | 22.897% | [14.595%, 31.815%] | 0.50 | 1.847 | -0.248 |
| 1.25 | conditional_subset | 60 | 35.000% | 18.786% | [7.350%, 31.105%] | 0.40 | 2.860 | -0.248 |
| 1.50 | all | 106 | 37.736% | 19.410% | [10.145%, 28.733%] | 0.38 | 3.325 | -0.381 |
| 1.50 | conditional_mixed | 106 | 37.736% | 20.997% | [12.289%, 30.179%] | 0.45 | 2.775 | -0.381 |
| 1.50 | conditional_subset | 60 | 35.000% | 16.119% | [4.053%, 28.920%] | 0.32 | 4.450 | -0.381 |

Price sensitivity on Arm B main cell (delta>=8, C_max grid):
| price variant | p_over mean | p_under | n cap1.03 | ROI 2c cap1.03 | n cap1.05 | ROI 2c cap1.05 | n cap1.07 | ROI 2c cap1.07 | gate pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base_novig_plus_0.5c__under_0.51 | 0.504 | 0.510 | 0 | n/a | 21 | 35.880% | 106 | 25.702% | True |
| tight_novig__under_0.505 | 0.499 | 0.505 | 0 | n/a | 77 | 25.945% | 106 | 26.859% | True |
| wide_novig_plus_1c__under_0.52 | 0.509 | 0.520 | 0 | n/a | 0 | n/a | 62 | 22.481% | False |
| vig_inclusive_dk__under_0.51 | 0.523 | 0.510 | 0 | n/a | 0 | n/a | 33 | 23.250% | False |

Supplementary within-2025-26 chronological splits (modeled prices, no real 2026 odds):
| fold | n train | n test | test dates | OOS H2 RMSE | OOS H2 R2 | main cell n (delta>=8,cap1.07) | main hit | main ROI 2c taker | main CI gid |
|---|---:|---:|---|---:|---:|---:|---:|---:|---|
| N1_train_to_Jan31_test_Feb_on | 730 | 501 | 2026-02-01..2026-04-12 | 13.93 | 0.096 | 147 | 39.456% | 27.357% | [20.523%, 34.812%] |
| N2_train_to_Feb28_test_Mar_on | 896 | 335 | 2026-03-01..2026-04-12 | 13.86 | 0.118 | 99 | 37.374% | 25.455% | [17.153%, 33.758%] |

## 6. Promotion gate & verdict
- **Criteria:** Promote only if OOS ROI > 0 at 2c slippage per leg, >=100 qualifying games, and (bootstrap 95% CI lower bound > 0 or clear high-Sharpe sub-regime).
- **Arm A observed-live gate:** cells with n>=100 = 0; passing cells = 0; high-Sharpe sub-regime cells = 0; pass=False.
- **Arm B modeled-live gate:** cells with n>=100 = 1; cells with n>=100 and positive ROI = 1; passing cells = 1; high-Sharpe sub-regime cells = 4; pass=True; min BH q=0.001.
- **Tradable ex-ante program gate (n_universe>=100 and program ROI 2c>0 with CI lower>0):** Arm A pass=False, Arm B pass=False.
- **Conditional-pair numeric gate:** observed=False, modeled=True; **tradable program gate:** False.
- **Final verdict: FAIL** (EDGE=False, DEPLOYABLE_FIX=False, promoted=False).
  - Observed-live real Kalshi ask arm: maximum qualifying sample at delta>=8 and C_max<=1.07 is small (n < 100), so the >=100 qualifying-games gate fails; its ex-ante program ROI is negative at 2c slippage.
  - Modeled-live walk-forward arm: conditional-on-fast-1H pair ROI at 2c is positive with n>=100 only at delta>=8, C_max=1.07 under the base modeled price proxy; this is a conditional selection on the 1H outcome (pregame Over must be bought in all games) and depends on modeled prices/lines, not real Kalshi asks.
  - Ex-ante tradable program (pregame Over in all universe games + live Under on triggered cost-capped games) has negative OOS ROI at 2c slippage in both arms; therefore no promotion.
  - Asymmetric Under overweighting conditioned on extreme 1H 3P% or pace anomaly is not supported: 1H 3P% shows no 2H reversion in train regressions and the live Under leg is not +EV.

## 7. Guardrail 3 diagnostic: maker_fill_simulator on shadow_sim.parquet
- shadow cache rows=9989, dates=10; NBA rows=5536, NBA dates=9, series={'KXNBAREB': 1693, 'KXNBAPTS': 1480, 'KXNBA3PT': 1383, 'KXNBAAST': 980}, has KXNBATOTAL=False.
- NBA_ALL: n=5536, dates=9, fill_rate_bid=0.122, y_all=0.500, y_fill_bid=0.536, adverse_vs_all_bid=0.036, roi_fill_bid=-3.614%; ADVERSE-SELECTION at bid+1c: y_fill_1c=0.516, adverse_vs_all_1c=0.015.
- NBA_35_65_ALL: n=419, dates=9, fill_rate_bid=0.191, y_all=0.492, y_fill_bid=0.450, adverse_vs_all_bid=-0.042, roi_fill_bid=-4.938%; ADVERSE-SELECTION at bid+1c: y_fill_1c=0.462, adverse_vs_all_1c=-0.030.
- NBA_80_92_YES: n=881, dates=9, fill_rate_bid=0.162, y_all=0.856, y_fill_bid=0.846, adverse_vs_all_bid=-0.010, roi_fill_bid=-1.554%; ADVERSE-SELECTION at bid+1c: y_fill_1c=0.848, adverse_vs_all_1c=-0.008.
- No maker-priced ROI or EDGE claim is made (shadow_sim lacks KXNBATOTAL and has only 9-10 dates < 15 coverage gate); maker fee schedule numbers are hypothetical fee-only sensitivities.

## 8. Frozen evaluator & blind recompute (single-leg live Under)
- **Observed-live real-ask Under leg (n=91, 16 dates):** variant `xres036_f3_observed_live_under`, raw_rc=0, blind=PROMOTE_OK; n=91, hit=50.549%, Brier model=0.2716 vs market=0.2484 (skill=-0.093), ECE=0.1413, ROI pre-fee=-0.541%, ROI post-fee=-4.306%; compact details in `research/freebuff_runs/xres036_frozen_eval_summary.json`.
- **Modeled OOS Under leg (n=430, 60 dates):** variant `xres036_modeled_oos_live_under`, raw_rc=0, blind=PROMOTE_OK; n=430, hit=51.628%, Brier model=0.2493 vs market=0.2498 (skill=0.002), ECE=0.0299, ROI pre-fee=1.231%, ROI post-fee=-2.589%; compact details in `research/freebuff_runs/xres036_frozen_eval_summary.json`.

## 9. Limitations
- Local 1H team scores exist only for 2025-26 (n=1231) and 2026-27 partial (n=430); 2023-24 (n=1231) and 2024-25 (n=1230) have closing totals but zero 1H scores locally, so a 4-season walk-forward is not possible.
- 2026-27 is a partial OOS season (2026-10-21..2026-12-25, 430 games, 60 ET dates); the primary OOS split is a single chronological train->test fold (2025-26 -> 2026-27), with supplementary within-2025-26 chronological splits.
- Observed-live real-ask panel is small: 103 games with pregame + live Q3-start quotes, 91 with outcomes on 16 ET dates; the largest qualifying trigger+cap cell has 23 games, below the 100-game gate.
- The observed-live panel's live quote is the earliest period==3 snapshot (~Q3 start, median sec_rem ~1345/1440 of Q3), a practical proxy for the halftime line; the true halftime line may differ slightly.
- Arm B prices and live lines are model-derived/modeled proxies (DraftKings no-vig + half-spread for pregame Over; fixed 0.51 for live Under; model L_ht), not real historical Kalshi totality asks for 2026-27; results shift with the price sensitivity table.
- Pair-conditional ROI on triggered games conditions on a fast 1H that cannot be known pregame: the pregame Over must be carried in all games for the strategy to be ex-ante implementable, so the program ROI (pregame Over all games + live Under on triggers) is the tradable measure and is negative.
- 1H 3P%/pace play-by-play coverage is incomplete (slim 1231/1231 in 2025-26; v2 318/430 in 2026-27; 73/91 observed F3); missing stats are treated as not-conditioned.
- No live Kalshi total order-book history exists for 2026-27 pregame/live quotes; maker fill semantics cannot be certified for KXNBATOTAL (shadow_sim lacks KXNBATOTAL rows).

## 10. Reproduce
```bash
python3 research/freebuff_runs/xres036_nba_halftime_live_total_middle_corridor.py
python3 research/freebuff_runs/verify_study_evidence.py research/freebuff_runs/xres036_nba_halftime_live_total_middle_corridor.json --min-n 50
```

