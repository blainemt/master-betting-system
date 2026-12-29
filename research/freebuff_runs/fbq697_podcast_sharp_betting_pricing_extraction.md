# FBQ-697 — Podcast Alpha Batch 1/6: Sharp Betting & Sportsbook Pricing Episodes

Generated: 2026-12-26T13:07:09Z | Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | B=500 clustered bootstrap

Research only. Zero live wiring, zero bets/API/secrets; no SQLite opened. Guardrails: historical alt-ladder baselines are zero-vig market-implied probability only (no ROI claim); F3 uses real Kalshi YES asks/mid, ET `slate_date` from `game_start_utc` -> America/New_York, spread <= 0.05, exact ceil taker fees, Nov 28-29 excluded; maker sim run for diagnostic only.

## 1. Corpus mining & idea ledger
- Assigned batch `category == sharp_betting`: **86 episodes / 602,311 words** across **19 shows**. Top shows: Circles Off (14), Unabated (10), Bet The Process (8), Captain Jack Andrews (7), Pinnacle (7), Warren Sharp / Sharp Angles (6), Business of Betting Podcast (6), Unabated Live (5), The Risk Takers Podcast (5), Forward Progress (4).
- Theme occurrences: fees=865, maker=623, public_sharp=417, prop_dist=405, correlation=318, ladder_alt=303, limits=259, line_move=201, vig_hold=191, clv_devig=122, motivation=85, price_only=79, keynum=39.
- Idea ledger: `research/discovery/podcast_alpha/freebuff_extracts/fbq697_podcast_sharp_betting_pricing_extraction.jsonl` — **24 ideas**; status counts: TESTED-NO-EDGE=18, NOT-TESTABLE-YET=6.
- Every ledger row has episode_id, URL, show, claim paraphrase, quote passage, feature definition, test status, metrics or missing-data reason.

## 2. Tested rules (definitions)
- **R1_MOTIVATION_REST:** Late-season motivation/rest shading: late-season (season progress>=0.85), fatigue (B2B/<=1 rest day/3-in-4/travel/tz), B2B, three-in-four, rest days, opponent B2B, rest advantage.
- **R2_CLV_PRICE_STEAM:** CLV price-not-number / steam fade: probability-scale open->close move dp_move = p_alt(close)-p_alt(open) and |dp_move|.
- **R3_HEAVY_JUICE_SHADE:** Heavy-juice / high-prob alt-rung shading: centered price level b1-0.87, squared term, alt cushion k (rungs below main), stat dummies.
- **R4_CORRELATION_COMBO:** Correlated same-player cross-stat combo legs: Bernoulli correlation rho = corr(residuals) fitted on train folds; joint p = p1*p2 + rho*sqrt(p1(1-p1)p2(1-p2)); baseline = independent B1 product / Kalshi mid product.
- **R5_ADVERSE_SELECTION_LIQUIDITY:** Maker/liquidity adverse-selection filter: trade 80-95c YES alt rungs only when spread<=1c and pre-tip mid drift >= -1c; compare net-fee real-ask ROI to all-legs baseline; maker diagnostic on shadow_sim via FBQ-400 simulator.

## 3. Historical OOS F1/F2 (NBA alt-ladder YES 80-95c, vs B1_market_close)
- Universe: `fs_nba_base.parquet` alt rungs k=1..6, p_implied 0.80-0.95, n=83,314, seasons={'2023-24': 26449, '2024-25': 29034, '2025-26': 27831}, games=1272, dates=467; `translated_main_fair` rows used=0; historical ROI claim NONE (zero-vig translated main-line baseline).
- Baseline by season: 2023-24: n=26449, hit=0.8685, B1=0.8716, Brier=0.11250; 2024-25: n=29034, hit=0.8772, B1=0.8704, Brier=0.10587; 2025-26: n=27831, hit=0.8822, B1=0.8708, Brier=0.10219.

| Rule | Fold | n | dBrier vs B1 | CI_gid | p_gid | q_BH(hist) | CI_date | p_date | dLogLoss | q_BH(hist) |
|---|---|---:|---:|---|---:|---:|---|---:|---:|---:|
| R1_MOTIVATION_REST | F1 | 29034 | +0.00000 | [-0.00011, +0.00012] | 0.523 | 0.727 | [-0.00012, +0.00010] | 0.527 | -0.00004 | 0.727 |
| R1_MOTIVATION_REST | F2 | 27831 | -0.00002 | [-0.00011, +0.00006] | 0.667 | 0.762 | [-0.00011, +0.00007] | 0.665 | -0.00005 | 0.727 |
| R2_CLV_PRICE_STEAM | F1 | 29034 | -0.00009 | [-0.00027, +0.00006] | 0.866 | 0.866 | [-0.00026, +0.00010] | 0.852 | -0.00025 | 0.866 |
| R2_CLV_PRICE_STEAM | F2 | 27831 | -0.00001 | [-0.00017, +0.00015] | 0.515 | 0.727 | [-0.00015, +0.00014] | 0.569 | +0.00014 | 0.564 |
| R3_HEAVY_JUICE_SHADE | F1 | 29034 | +0.00043 | [+0.00016, +0.00066] | 0.002 | 0.005 | [+0.00017, +0.00068] | 0.002 | +0.00209 | 0.005 |
| R3_HEAVY_JUICE_SHADE | F2 | 27831 | +0.00034 | [+0.00010, +0.00056] | 0.002 | 0.005 | [+0.00011, +0.00055] | 0.004 | +0.00203 | 0.005 |

- Hist B1-pass rules (Brier & log-loss positive both folds, gid q<=0.05): **['R3_HEAVY_JUICE_SHADE']**.

### R4 correlation combo pairs — historical
- Coverage: pairs=51749, player-games=17598, dates=466, by season={'2023-24': 16306, '2024-25': 18049, '2025-26': 17394}.
- F1: n_train=16306, n_test=18049, rho=+0.120, y11=0.7907 indep=0.7711 rule=0.7835, dBrier_joint11=+0.00037 CI_gid=[0.0001336101678704893, 0.0006082945525915308] q=0.005, dLogLoss_4cell=+0.00697 q=0.005.
- F2: n_train=34355, n_test=17394, rho=+0.130, y11=0.7980 indep=0.7713 rule=0.7847, dBrier_joint11=+0.00060 CI_gid=[0.00035621792524886877, 0.0008830182378089106] q=0.005, dLogLoss_4cell=+0.00580 q=0.005.

## 4. F3 Dec-2026 real Kalshi evaluation
- F3 panel: quote_time_log files=520, global pregame legs=66491, ET dates=24; results.jsonl rows=31540, settled dates=24; full F3 coverage gate=True.
- YES 80-95c alt asks: all n=2946 (17 dates); primary credible-main k>=1 n=843 (17 dates), by sport={'NBA': 842, 'NHL': 1}; excluded main_mid outside 0.30-0.70=2103.

| Rule | n | dates | mean mid | mean rule | hit | dBrier vs mid | CI_gid | p_gid | q_BH | dLogLoss | ROI edge>fee+1c (n) |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| R1_MOTIVATION_REST | 843 | 17 | 0.8734 | 0.8770 | 0.9039 | +0.00026 | [+0.00002, +0.00045] | 0.020 | 0.044 | +0.00105 | nan (0) |
| R2_CLV_PRICE_STEAM | 843 | 17 | 0.8734 | 0.8701 | 0.9039 | -0.00113 | [-0.00244, +0.00006] | 0.966 | 0.988 | -0.00346 | nan (1) |
| R3_HEAVY_JUICE_SHADE | 843 | 17 | 0.8734 | 0.8971 | 0.9039 | -0.00016 | [-0.00202, +0.00159] | 0.581 | 0.764 | -0.00040 | 0.0258 (307) |

- F3 combo pairs (same player cross-stat, chronological cut 2026-12-13): n_train=1087 n_test=1416 test_dates=7, rho=+0.110, y11=0.7811 indep=0.7533 rule=0.7655, dBrier_joint11=+0.00058 CI_gid=[-0.00020020953754496277, 0.0014876247754652024] p_gid=0.080 p_date=0.054, dLogLoss_4cell=+0.01068 p_gid=0.002.
- R5 liquidity/adverse-selection filter on all F3 YES 80-95c asks: all n=2946 (17 dates) ROI net ceil=-0.01875347908708756; filtered n=972 (17 dates) ROI=-0.005322804197677547 CI_date=[-0.023638207928421716, 0.019769815997421277] p=0.6726546906187625.
- Maker diagnostic (FBQ-400 `maker_fill_simulator` on `fbq404_work/shadow_sim.parquet` YES 80-95c): n=1261 dates=10 games=222 maker_claim_allowed=False; post_bid={'n_fill': 176, 'fill_rate': 0.13957176843774782, 'y_fill': 0.8579545454545454, 'y_all': 0.8636003172085647, 'adverse_vs_all': -0.005645771754019258, 'roi_fill_ceil': -0.008991271247620935, 'roi_fill_ceil_07': -0.011586044380441196, 'ci_gid_roi_fill_ceil': [-0.08078107481472692, 0.050006375444742436], 'ci_date_roi_fill_ceil': [-0.05991713830616465, 0.01981136583232031]}; post_bid_plus_1c={'n_fill': 358, 'fill_rate': 0.2839016653449643, 'y_fill': 0.8603351955307262, 'y_all': 0.8636003172085647, 'adverse_vs_all': -0.003265121677838434, 'roi_fill_ceil': -0.00853050056333495, 'roi_fill_ceil_07': -0.011013710946280068, 'ci_gid_roi_fill_ceil': [-0.0526305437487837, 0.03568435328661665], 'ci_date_roi_fill_ceil': [-0.05612557032213229, 0.028405182525457477]}.

## 5. Pass/fail gates
- **EDGE:** False — requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 plus positive net-fee ROI on 15+ ET dates F3. Historical Kalshi mid does not exist locally (quote_time_log starts 2026-12-03); F1/F2 evaluates B1_market_close only; strict dual-baseline EDGE/DEPLOYABLE gate is not certifiable.
- **DEPLOYABLE FIX:** False — strict dual-baseline gate not certifiable (no historical Kalshi mid). Hist B1-pass rules=['R3_HEAVY_JUICE_SHADE']; F3 ROI-pass rules=[]; F3 15-ET-date gate=True.
- **NO EDGE** otherwise (this verdict is reported conservatively under the strict dual-baseline guardrail).

## 6. Verification & artifacts
- frozen_evaluator: ran=True variant=R3_HEAVY_JUICE_SHADE n=56865 brier_model=0.10368201980474376 brier_market=0.10406988147437776 BSS=0.003726934864718756 log_loss=0.35669424755428947; blind_recompute={'rc': 0, 'stdout_head': 'PROMOTE_OK  preds=/workspace/master-betting/research/freebuff_runs/_fbq697_work/fbq697_primary_oos_preds.csv  claimed=/workspace/master-betting/research/freebuff_runs/_fbq697_work/claims.json'}.
- Script: `research/freebuff_runs/fbq697_podcast_sharp_betting_pricing_extraction.py`
- Metrics: `research/freebuff_runs/fbq697_podcast_sharp_betting_pricing_extraction.json`
- Report: `research/freebuff_runs/fbq697_podcast_sharp_betting_pricing_extraction.md`
- Ledger: `research/discovery/podcast_alpha/freebuff_extracts/fbq697_podcast_sharp_betting_pricing_extraction.jsonl`
- Temp prediction dumps deleted; no SQLite opened; no live wiring/API/secrets/bets; no git push.
