# FBQ-778: Model-optimism ratio guard — does posted_mult / fair_mult_model flag model error?

**Verdict: NO EDGE**  |  IDEA-2026-12-26-410  |  Research only; no bets placed.

## Strongest counterargument first

21 tickets have almost no ticket-level power; ticket ratio mixes leg count, haircut and model error. Primary test is leg-level on the full quote log; tickets descriptive only.

## Coverage (CoS-064 guardrail 2: ET slate dates)

- Quote files: 542; raw pregame model rows: 1,861,026; dedup last pregame per (ticker,side): 95,938; settled legs (yes/no only): 54,118.
- ET dates (game_start_utc -> America/New_York): **20 dates**, 2026-12-03 … 2026-12-25 (>=15 required: PASS). Sports: {'NBA': 28496, 'NCAAB': 21412, 'NHL': 4210}.
- F3 split: caps selected on first 10 ET dates (2026-12-03…2026-12-12, n=28,972), scored on later ET dates (2026-12-13…2026-12-25, n=25,146). Zero refit.

## Leg-level optimism buckets (full Dec-2026 settled sample, descriptive)

`opt_ask = model_p / ask`. Calibration slope = OLS hit ~ model_p, clustered by ET-date×game. Hypothesis predicts high-opt buckets: hit_rate ≈ ask/mid (not model_p) and slope < 1.

| opt_ask bucket | n | hit | mean model_p | mean mid | mean ask | slope(model_p) | slope 95% CI | Brier model/mid/ask |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| <=0.5 | 2,983 | 0.179 | 0.076 | 0.193 | 0.215 | 2.105 | [1.82, 2.39] | 0.1411/0.1201/0.1272 |
| 0.5-0.8 | 7,042 | 0.240 | 0.179 | 0.251 | 0.264 | 1.298 | [1.23, 1.37] | 0.1532/0.1469/0.1473 |
| 0.8-1.0 | 21,617 | 0.691 | 0.658 | 0.688 | 0.700 | 1.040 | [1.02, 1.06] | 0.1179/0.1156/0.1157 |
| 1.0-1.25 | 15,282 | 0.562 | 0.607 | 0.560 | 0.570 | 0.979 | [0.96, 1.00] | 0.1437/0.1406/0.1408 |
| 1.25-1.5 | 3,737 | 0.221 | 0.325 | 0.231 | 0.241 | 0.765 | [0.69, 0.84] | 0.1482/0.1334/0.1338 |
| 1.5-2 | 2,387 | 0.156 | 0.259 | 0.145 | 0.155 | 0.644 | [0.53, 0.75] | 0.1309/0.1153/0.1152 |
| >2 | 1,070 | 0.092 | 0.214 | 0.077 | 0.086 | 0.489 | [0.28, 0.70] | 0.0987/0.0774/0.0769 |

`opt_mid = model_p / mid` buckets (same pattern; full detail in JSON): <=0.8: n=8,305, hit=0.231, model_p=0.148, mid=0.245; 0.8-1.0: n=18,754, hit=0.687, model_p=0.644, mid=0.683; 1.0-1.25: n=17,645, hit=0.604, model_p=0.639, mid=0.601; 1.25-1.5: n=4,323, hit=0.225, model_p=0.316, mid=0.234; >1.5: n=5,091, hit=0.125, model_p=0.218, mid=0.116

Price bands:

| band | n | hit | model_p | mid | ask | mean opt_ask |
|---|---:|---:|---:|---:|---:|---:|
| <=15c | 11,839 | 0.076 | 0.099 | 0.079 | 0.091 | 1.141 |
| 15-35c | 13,021 | 0.209 | 0.217 | 0.218 | 0.229 | 0.957 |
| 35-70c | 4,919 | 0.520 | 0.526 | 0.520 | 0.531 | 0.956 |
| >70c | 24,339 | 0.858 | 0.841 | 0.851 | 0.865 | 0.974 |

35–70c cross:

- 35-70c & opt<=1.25: n=4,373, hit=0.529, model_p=0.488, mid=0.532, ask=0.544
- 35-70c & opt 1.25-1.5: n=712, hit=0.579, model_p=0.784, mid=0.574, ask=0.582
- 35-70c & opt>1.5: n=260, hit=0.481, model_p=0.777, mid=0.455, ask=0.461

## OOS ratio-cap paper test (F3, Dec-2026 real Kalshi asks)

Candidate: p = model_p if opt_ask <= cap else mid. Cap chosen on early ET dates only. ROI = taker at real ask, exact fee ceil(7·p·(1−p))/100, spread ≤ 0.06, $1 total stake/bet.

| variant | cap | n | Brier cand | mid | model | ask | ΔBrier vs mid [cluster CI] | BH q | Holm q | ROI $1/bet (n bets) |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| plain | 1.00 | 25,146 | 0.1311 | 0.1281 | 0.1341 | 0.1284 | 0.0030 [0.0018, 0.0042] | 1.0000 | 1.0000 | - (n=0, P=$0.00) |
| NV1_stale_model_age | 1.00 | 25,146 | 0.1307 | 0.1281 | 0.1341 | 0.1284 | 0.0026 [0.0015, 0.0037] | 1.0000 | 1.0000 | - (n=0, P=$0.00) |
| NV2_wide_spread | 1.00 | 25,146 | 0.1306 | 0.1281 | 0.1341 | 0.1284 | 0.0025 [0.0014, 0.0036] | 1.0000 | 1.0000 | - (n=0, P=$0.00) |

Feature-discovery variants: NV1 = stricter cap (×0.85) when model_age_min > selection median (stale model); NV2 = stricter cap when spread > selection median (wide-spread microstructure).

### Removal paper test (legs above cap removed, taker dollars)

Bet set: model_p > ask+fee, spread ≤ 0.06; legs with opt_ask > cap removed. Cap chosen on selection ET dates by ROI (n≥50): 1.1 (None = pure model/inf fallback).

| cap | test n bets | hit (survival) | mean model_p | mean ask | profit $1/bet | ROI |
|---:|---:|---:|---:|---:|---:|---:|
| 1.10 | 2,348 | 0.778 | 0.816 | 0.778 | -90.3 | -0.038 |
| 1.25 | 4,581 | 0.591 | 0.644 | 0.594 | -279.2 | -0.061 |
| 1.50 | 6,464 | 0.485 | 0.553 | 0.492 | -722.5 | -0.112 |
| 2.00 | 7,706 | 0.433 | 0.505 | 0.438 | -904.6 | -0.117 |
| 3.00 | 8,148 | 0.415 | 0.490 | 0.419 | -853.3 | -0.105 |
| - | 8,247 | 0.411 | 0.486 | 0.415 | -925.5 | -0.112 |

Every cap (and pure model) is ROI-negative OOS: removing high-optimism legs improves ROI vs pure model (least-negative at the tightest caps) but never crosses zero — the remaining low-optimism model bets are still adverse (hit < model_p ≈ ask + fee hurdle).

### Feature discovery: local NBA box-score candidates (strictly prior, ET dates)

Parsed 246 local `data/raw/nba_box/*.json` files (246 games, UTC date converted to America/New_York ET: 2026-11-18…2026-12-25); matched 28,016/28,496 NBA legs to prior box history (selection n=11,232, test n=16,784). NV3 = stricter cap when prior-10-game minutes CV > selection median (rotation/role volatility); NV4 = stricter cap on team back-to-back (box rest days ≤ 1; fatigue/physicality).

| box variant | cap | n test | Brier cand | mid | ΔBrier vs mid [cluster CI] | BH q | Holm q | ROI $1/bet (n bets) |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| NV3_box_min_vol | 1.00 | 16,784 | 0.1339 | 0.1317 | 0.0022 [0.0014, 0.0031] | 1.0000 | 1.0000 | - (n=0, P=$0.00) |
| NV4_box_team_b2b | 1.10 | 16,784 | 0.1347 | 0.1317 | 0.0030 [0.0022, 0.0040] | 1.0000 | 1.0000 | -0.058 (n=1156, P=$-67.40) |

Both box/PBP-derived candidates also fail to beat Kalshi mid OOS (positive ΔBrier, clustered CI > 0, one-sided p≈1, BH/Holm q=1).

## Historical analogue (fs_parlay_legs; guardrail 1)

- `translated_main_fair` rows (631,421, fair==ask zero-vig synthetic) are **banned and excluded** from all ROI/EDGE claims.
- NBA `consensus_main` rows (147,886) carry `f_p_model` non-null = 0 → no NBA f_p_model analogue exists; **F1 INCONCLUSIVE** (also zero 2023-24 analogue rows). No substitute invented.
- Analogue used: NCAAB `book_game_contract` with f_p_model (n=68,286; fair==f_p_market de-vigged book price, mean ask−fair vig = 0.0256; max |fair−f_p_market| = 0.0000). This is an analogue vs B1-style de-vigged market fair, **not** consensus_main.
- F2 walk-forward: train 2024-25 (n=33,900, cap selection) → test 2025-26 (n=33,432). NV1 = stricter cap when f_min_games < train median (thin prior); NV2 = stricter cap when tempo_gap (f_tempo−f_pred_tempo) > train median.

| F2 variant | cap | Brier cand | fair (B1 analog) | model | Δ vs fair [CI] | BH q | Holm q |
|---|---:|---:|---:|---:|---|---:|---:|
| plain | 1.00 | 0.2342 | 0.2268 | 0.2416 | 0.0074 [0.0063, 0.0083] | 1.0000 | 1.0000 |
| NV1_thin_prior_f_min_games | 1.00 | 0.2340 | 0.2268 | 0.2416 | 0.0072 [0.0061, 0.0080] | 1.0000 | 1.0000 |
| NV2_tempo_gap | 1.00 | 0.2341 | 0.2268 | 0.2416 | 0.0073 [0.0062, 0.0081] | 1.0000 | 1.0000 |

F2 analogue removal paper test (legs above cap removed, hypothetical Kalshi fee on book asks, $1 total stake/bet):

| cap | test n bets (stake $) | hit | mean model_p | mean ask | profit $ | ROI |
|---:|---:|---:|---:|---:|---:|---:|
| 1.10 | 3,602 ($3,602) | 0.589 | 0.656 | 0.619 | -303.9 | -0.084 |
| 1.25 | 8,670 ($8,670) | 0.542 | 0.639 | 0.572 | -783.5 | -0.090 |
| 1.50 | 11,074 ($11,074) | 0.526 | 0.646 | 0.557 | -1073.9 | -0.097 |
| 2.00 | 11,467 ($11,467) | 0.519 | 0.645 | 0.551 | -1149.9 | -0.100 |
| 3.00 | 11,584 ($11,584) | 0.515 | 0.642 | 0.547 | -1204.8 | -0.104 |
| - | 11,636 ($11,636) | 0.513 | 0.640 | 0.545 | -1248.6 | -0.107 |

F2 ROI at book ask uses the Kalshi fee formula hypothetically on book asks (fs legs have no bid/spread); it is descriptive only and never grounds an EDGE claim (guardrail 1).

## Ticket receipts (descriptive attribution only; n=21)

- Buckets by posted/fair_model ratio: {'<=1.5': 11, '1.5-3': 7, '>3': 3} (task source: ≤1.5: 11, 1.5–3: 7, >3: 3).
- Haircut posted / Π(1/ask) median = 1.0000 (max |deviation from 1| = 0.0000): stored posted_mult equals the ask-product multiple — no separate RFQ haircut is embedded in the stored ratio.
- log(ratio) vs n_legs correlation = -0.116 (full-coverage receipts); identity check max |log ratio − n·mean(log cal_opt)| = 0.0609 (small residual = stored fair_mult_model rounding/calibration-source differences; ratio ≈ Π(cal_p/ask)). Per-leg geometric-mean cal optimism range = [1.002071198540299, 1.0776881673232341].
- Examples: D26_80_500X ratio 5.85 over 24 legs and D26_80_1000X ratio 7.54 over 27 legs imply only ~1.08× per-leg geometric-mean calibrated optimism — leg count compounding, not a single extreme leg (max per-leg cal opt ≈1.2). See JSON `tickets_summary.rows` for all 21 with Π1/ask, Π1/model, Π1/cal decompositions and settled-leg coverage.

## What the buckets say (mechanism vs tradability)

- Mechanism direction holds descriptively: for opt_ask > 1.25 the realized hit rate tracks ask/mid, not model_p (e.g. opt>2: hit 9.2% vs model_p 21.4%, mid 7.7%, ask 8.6%; calibration slope 0.49 [0.28, 0.70]); 1.25–1.5 slope 0.77, 1.5–2 slope 0.64. In the 35–70c band with opt>1.5, hit 48.1% vs model_p 77.7% (ask 46.1%). Low-optimism buckets show the mirror image (slope >1: model_p is over-dispersed around the market in both directions).
- Tradability fails: model_p Brier is worse than mid in every optimism bucket (including opt≤1), so any cap that retains model_p on low-opt legs still loses to mid OOS, and the optimal selected cap (1.0) retains no fee-clearing bets at all. The removal test confirms this in dollars: all caps ROI-negative OOS. High ticket ratio therefore flags model over-dispersion (leg-count-compounded), but capping/reverting does not create a beatable-vs-mid probability or a positive-ROI bet set.

## Frozen evaluator and blind recompute (F3 test panel)

- `frozen_evaluator.py` (taker, standard fee, p_market = real Kalshi ask, p_model = ratio-cap candidate, n = 25,146, 2026-12-13…2026-12-25): plain cap Brier 0.13110, log-loss 0.42311, Brier skill vs real ask -0.0207, all-panel post-fee ROI -0.1011. NV1 stale-age Brier 0.13067; NV2 wide-spread Brier 0.13058 (both still worse than mid OOS).
- `blind_recompute.py` on the plain candidate vs Kalshi mid: reproduction_ok = true, result = REPRO_OK_NO_EDGE, label_sanity OK, promotion_edge FAIL. Temporary panels deleted per FBQ-667 hygiene.

## Gate

- F3_plain_beats_mid_brier_clusterCI_and_BH: False
- F3_plain_beats_ask_brier_clusterCI: False
- F3_plain_takerROI_gt0_spreadle06_n_ge50: False
- F3_plain_roi: {'n_bets': 0, 'profit_dollars_1usd_stake': 0.0, 'roi': None, 'capital_dollars_1usd_stake': 0.0, 'hit_rate': None}
- F2analog_plain_beats_fair_clusterCI_and_BH: False
- F1_status: INCONCLUSIVE
- dual_baseline_consensusmain_F1F2_satisfied: False
- BH/Holm cells tested (8): {"F3_plain_vs_mid": {"p_one_sided": 0.9999996501584089, "q_bh": 1.0, "q_holm": 1.0}, "F3_NV1_stale_model_age_vs_mid": {"p_one_sided": 0.9999951761301925, "q_bh": 1.0, "q_holm": 1.0}, "F3_NV2_wide_spread_vs_mid": {"p_one_sided": 0.999988632298109, "q_bh": 1.0, "q_holm": 1.0}, "F3_box_NV3_box_min_vol_vs_mid": {"p_one_sided": 0.9999997888681469, "q_bh": 1.0, "q_holm": 1.0}, "F3_box_NV4_box_team_b2b_vs_mid": {"p_one_sided": 0.9999999998715655, "q_bh": 1.0, "q_holm": 1.0}, "F2analog_plain_vs_fair": {"p_one_sided": 1.0, "q_bh": 1.0, "q_holm": 1.0}, "F2analog_NV1_thin_prior_f_min_games_vs_fair": {"p_one_sided": 1.0, "q_bh": 1.0, "q_holm": 1.0}, "F2analog_NV2_tempo_gap_vs_fair": {"p_one_sided": 1.0, "q_bh": 1.0, "q_holm": 1.0}}

**Interpretation:** EDGE requires beating BOTH real-vig B1 (F1/F2) and Kalshi mid (F3) OOS with clustered CI>0, BH/Holm q≤0.05, and fee-adjusted taker ROI>0 at real asks (≥50 bets). F1 is INCONCLUSIVE and the F2 analogue is not consensus_main, so the dual-baseline consensus_main gate cannot be satisfied by construction; any F3-only improvement is reported as such and capped at NO EDGE / INCONCLUSIVE per the gate logic in the JSON. All six feature-discovery candidates across the three sweeps (F3 market-microstructure, F3 local box/PBP, F2 hidden-luck/scheme) fail OOS after BH/Holm correction.

## Artifacts

- Metrics: `fbq778_strat_model_optimism_ratio_guard.json`
- OOS predictions: `fbq778_strat_model_optimism_ratio_guard_preds.csv` (58,578 rows built: F3 test ET dates + F2 test season) was deleted after the frozen evaluator run per FBQ-667 disk hygiene (non-EDGE verdict); only compact eval JSONs, this report, and scripts remain.
- Script: `fbq778_strat_model_optimism_ratio_guard.py` (all heavy compute local; SQLite untouched, read-only parquet/jsonl inputs).
- No maker-ROI claim (guardrail 3): taker-only paper test on real asks; shadow_quotes.db not used.

