# FBQ-884: NHL same-team skater point co-occurrence by TOI rank (TOI-only; PP-TOI unavailable)

**Verdict: NO EDGE (not deployable, not a deployable fix).** Confidence: moderate.
**Run date:** 2026-12-28. Research only: no bets, no RFQs/trading APIs, no DB writes, no live edits, no git push.

## 0. Bottom line (strongest counterargument first)

1. **Strongest counterargument:** the hypothesis is plausible — same-team NHL point pairs do co-occur more than the independent product (OOS pair lift 1.07–1.19 across rank cells), and the base joint model beats the independent product on Brier/log-loss in every historical walk-forward fold — **but** (a) **PP-TOI is absent** from every allowed box input, so this is a TOI-rank-only proxy and cannot identify true PP1 linemates; (b) the Dec-2026 Kalshi test window has only **8 ET dates** and **229 finalized 1+ point legs** for real asks, below the 15-ET-date EDGE gate; (c) the taker model does **not** beat the Kalshi close on Brier/log-loss across all test legs; and (d) the only positive-point-estimate ROI cell (YES edge≥5c: n=78, +14.4%) has a game-clustered 95% CI `[-12.1%, +47.5%]` that includes 0, BH q=0.75, and loses to a price-matched placebo (p=0.972). No cell survives BH/Holm or the placebo.
2. **Why it missed:** the market already prices the TOI-rank signal for the liquid 1+ point legs; our marginal model is overconfident at the low/medium ask bands (model mean 0.406 vs hit 0.345), and the pair joint model overpredicts on the thin Dec test sample (mean 0.181 vs observed joint 0.101). Real RFQ/combo joint prices for arbitrary same-team NHL point pairs are not available, so there is no pair-level ROI test at real combo asks.
3. **Pair pricing status:** **INCONCLUSIVE** (thin/unavailable joint quotes). Single-leg taker strategy status: **NO EDGE**.
4. **Two next branches:** (i) obtain actual PP-TOI and line-combination data plus real RFQ combo quotes for same-team point pairs and rerun on a ≥15 ET-date forward panel; (ii) test co-occurrence inside real two-leg RFQ/combo surfaces where genuine combo asks exist (e.g. cross-category combos) instead of proxy pairs.

## 1. Data verification and guardrails

| Input | Verified content / use |
|---|---|
| `research/agent37_fleet/jobs/afl5_inputs/nhl_box_history.parquet` | 161,297 skater-game rows, 2023-10-10..2026-12-15; columns `pid,date,team,cur_toi,name,y_goals,y_assists,y_points,y_sog`. **No PP-TOI column.** |
| `research/runpod_gpu/batch19_build/data/nhl_box_player_games.parquet` | 17,712 rows, 2026-10-16..2026-12-26; used after 2026-12-15 (2,340 rows). **No PP-TOI column.** |
| `research/runpod_gpu/batch19_build/data/nhl_games.parquet` | 4,547 games, 2023-10-10..2026-12-26; opponent and rest/b2b context. |
| Combined box | 163,637 skater-games, 9,092 team-games; seasons 2023-24, 2024-25, 2025-26, 2026-27. |
| `research/model_continuous/quote_time_log/log/snap_*.parquet` | 576 snapshot files; 189,410 NHL `KXNHLPTS` rows / 6,549 tickers / 19 ET slate dates. Real pregame `yes_bid/yes_ask/no_bid/no_ask`. |
| `research/forward_tracker/results.jsonl` | Global F3 audit: 74,742 distinct quoted tickers over 24 ET-date proxies joined to 33,724 finalized yes/no tickers over 22 ET dates (2026-12-03..2026-12-27). NHL `KXNHLPTS`: 2,579 finalized + 32 void (void/DNP excluded). |
| Dec-2026 KXL `KXNHLPTS` 1+ point panel | 446 finalized tickers after results join, 16 ET dates; train 2026-12-03..2026-12-10 (8 dates, 203 legs); **test 2026-12-11..2026-12-27 = 229 legs, 52 games, 8 ET dates**. |
| `research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet` | 151 combos with `KXNHLPTS` legs; 103 with ≥2 same-team-prefix NHL point legs (audit only; no joint combo ask). |
| `data/real_kalshi_combos.jsonl` | 36 real RFQ fill rows whose leg files mention ≥2 `KXNHLPTS` legs; no joint price for arbitrary same-team pairs. |

**Guardrails:** PP-TOI verified absent -> TOI rank used only. No `translated_main_fair` rows; only real Kalshi pregame asks/mids. Timestamps converted to `America/New_York` ET slate dates before box/quote joins (never raw UTC `[:10]`). Exact taker fee `ceil(0.07*p*(1-p)*100)/100`, spread ≤ 0.05, void/DNP excluded. No maker ROI claim made; `maker_fill_simulator.py`/`shadow_sim.parquet` exist but no maker claim is asserted. Nov 28–29 not used in fitting.

## 2. Historical walk-forward pair lift and joint calibration (2023-24..2026-27)

Expanding season WF: train seasons < test season; burn-in 2023-24 (no OOS test), OOS folds 2024-25, 2025-26, 2026-27. Top-12 prior-TOI skaters per team-game, prior games ≥ 5; 589,512 pair rows; OOS 524,568 pairs.

| Fold | Train pairs | Test pairs | Obs joint | Indep product | Joint base | Joint full | Brier base | Brier full | Brier indep |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| train<2024 test 2024 | 64,944 | 176,880 | 0.1762 | 0.1545 | 0.1797 | 0.1796 | 0.13628 | 0.13627 | 0.13692 |
| train<2025 test 2025 | 241,824 | 177,276 | 0.1757 | 0.1496 | 0.1716 | 0.1726 | 0.13601 | 0.13584 | 0.13672 |
| train<2026 test 2026 | 419,100 | 170,412 | 0.1789 | 0.1530 | 0.1768 | 0.1769 | 0.13726 | 0.13726 | 0.13783 |

**OOS pair lift by TOI-rank cell** (lift = observed joint / model independent product; game-clustered 95% CI, test H0 lift=1; BH/Holm across 7 cells):

| TOI-rank cell | Pairs | Games | Obs joint | Indep product | Lift | 95% CI (game) | p | BH q | Holm p |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| 1-2 | 7,918 | 7,918 | 0.2048 | 0.1887 | 1.072 | [1.021, 1.123] | 0.0025 | 0.0035 | 0.017 |
| 1-3 | 7,932 | 7,932 | 0.2282 | 0.2065 | 1.068 | [1.020, 1.117] | 0.010 | 0.0117 | 0.020 |
| 2-3 | 7,913 | 7,913 | 0.1827 | 0.1757 | 1.014 | [0.959, 1.069] | 0.655 | 0.655 | 0.655 |
| top2-top6 | 47,462 | 7,948 | 0.2150 | 0.1889 | 1.099 | [1.065, 1.130] | 0.0025 | 0.0035 | 0.017 |
| top6-top6 | 47,448 | 7,948 | 0.2137 | 0.1873 | 1.084 | [1.051, 1.112] | 0.0025 | 0.0035 | 0.017 |
| top6-deep | 286,001 | 7,948 | 0.1744 | 0.1504 | 1.126 | [1.101, 1.151] | 0.0025 | 0.0035 | 0.017 |
| deep-deep | 119,894 | 7,948 | 0.1477 | 0.1211 | 1.187 | [1.154, 1.220] | 0.0025 | 0.0035 | 0.017 |

Positive co-occurrence lift is real and statistically robust, but **largest in deep-depth pairs**, not specifically top-2 PP teammates (which weakens the PP-stack mechanism).

**Feature discovery — ≥2 new candidate variables WF-tested (dBrier vs base joint model; positive = improvement; game-clustered CI; BH/Holm across 8 tests):**

| Added feature | OOS dBrier improvement | 95% CI (game) | p | BH q | Holm p |
|---|---:|---|---:|---:|---:|
| `trend_sum` (recent 5-game TOI hot-hand) | -1.2e-6 | [-1.0e-5, 6.8e-6] | 0.732 | 0.837 | 1.0 |
| `scoring_env` (team prior GF × opp prior GA) | +1.0e-5 | [-1.1e-5, 2.9e-5] | 0.316 | 0.837 | 1.0 |
| `b2b` (team back-to-back fatigue) | -2.4e-7 | [-5.2e-6, 4.5e-6] | 0.940 | 0.940 | 1.0 |
| `opp_b2b` | +2.1e-5 | [-3.2e-5, 6.8e-5] | 0.440 | 0.837 | 1.0 |
| `rest_capped` | -2.5e-6 | [-1.6e-5, 1.3e-5] | 0.704 | 0.837 | 1.0 |
| `coscore_x_top2` (pair co-scoring persistence × top-2) | -1.7e-6 | [-7.4e-6, 3.9e-6] | 0.580 | 0.837 | 1.0 |
| `toi_concentration` (\|TOI_a − TOI_b\|) | **+4.2e-5** | [2.1e-5, 6.5e-5] | 0.0020 | **0.016** | **0.016** |
| full model (all extras) | +5.8e-5 | [-8.3e-6, 1.3e-4] | 0.108 | 0.432 | 0.756 |

`toi_concentration` is statistically significant but tiny in economic terms (~4e-5 Brier), so it is not promoted.

## 3. Dec-2026 Kalshi real-ask evaluation (fixed split)

Marginal model trained on seasons ≤ 2025-26; Platt recalibrated on Dec 3–10 train; evaluated on Dec 11–27 test (229 legs, 52 games, 8 ET dates).

| Slice | n | Dates | Hit rate | Mean model | Mean Brier (close) | Brier model | Brier close (B1) | Brier Kalshi mid | Logloss model | Logloss close |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All test legs | 229 | 8 | 0.345 | 0.406 | 0.348 | 0.2020 | 0.1989 | 0.1998 | 0.5919 | 0.5860 |
| Top-20% prior TOI ("top-2") | 46 | 7 | 0.500 | 0.494 | 0.379 | 0.2026 | 0.2275 | 0.2296 | 0.5829 | 0.6488 |
| Ask 0.15–0.65 | 207 | 8 | 0.295 | 0.360 | 0.307 | 0.2082 | 0.2040 | 0.2048 | 0.6060 | 0.5973 |

- All test legs: model **loses** to B1 close on Brier (dBrier −0.0031, game CI `[-0.0130, +0.0070]`, p=0.464) and log-loss. It does **not** beat the market baseline, so the EDGE gate fails even before ROI.
- Top-20% TOI slice: model beats close on point estimate (dBrier +0.025) but game-clustered CI includes 0 (`[-0.010, +0.058]`, p=0.172); n=46, 7 dates, not significant.

**Taker ROI cells at real asks (spread ≤ 0.05, fee-adjusted, n≥?; BH across 6 primary cells):**

| Cell | n bets | ET dates | Games | Mean ask | Hit | Mean edge | Fee-adj ROI % | 95% CI (game) | 95% CI (ET date) | p (game) | BH q | Holm p |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| YES edge≥0 | 161 | 8 | 49 | 0.362 | 0.342 | 0.077 | -10.6% | [-32.3, +4.7] | [-36.6, -1.0] | 0.190 | 0.750 | 1.0 |
| YES edge≥0.02 | 128 | 8 | 45 | 0.371 | 0.391 | 0.090 | -0.04% | [-25.3, +24.4] | [-30.4, +18.6] | 0.970 | 0.970 | 1.0 |
| YES edge≥0.05 | 78 | 8 | 38 | 0.406 | 0.487 | 0.111 | +14.4% | [-12.1, +47.5] | [-22.3, +36.9] | 0.250 | 0.750 | 1.0 |
| NO edge≥0 | 17 | 7 | 15 | 0.627 | 0.706 | 0.049 | +9.1% | [-32.5, +39.5] | [-31.1, +33.3] | 0.760 | 0.936 | 1.0 |
| NO edge≥0.02 | 9 | 4 | 8 | 0.621 | 0.778 | 0.069 | +21.3% | [-29.4, +56.6] | [-14.3, +54.0] | 0.480 | 0.936 | 1.0 |
| NO edge≥0.05 | 5 | 3 | 5 | 0.606 | 0.600 | 0.083 | -4.2% | [-70.6, +64.3] | [-26.5, +58.7] | 0.780 | 0.936 | 1.0 |

Sensitivity at spread ≤ 0.10: YES edge≥0 n=162, ROI −11.0%, CI game `[-33.2, +5.1]`; NO edge≥0 n=17, ROI +9.1%, CI `[-33.1, +34.8]`.

**Price-matched placebo (ask ±0.02, same side, 500 permutations):** YES edge≥0 selected ROI −10.6% (n=161); YES edge≥0.05 selected ROI +14.4%, placebo mean +6.8%, p_perm=0.972 — **no ROI proof**.

## 4. Dec-2026 same-team pair diagnostic (no joint rent price -> no pair ROI claim)

297 same-team same-game pairs among test legs over 40 games / 8 ET dates. Observed both-score 0.101 (30/297) vs model joint base mean 0.181 and independent diagnostic product 0.160. Brier: model base 0.0941, model full 0.0985, independent reference 0.0865. The pair model overpredicts on this thin sample and is not calibrated; with no real RFQ combo joint ask for arbitrary pairs, pair pricing is **INCONCLUSIVE**.

## 5. Guardrail / pass-fail checklist

- EDGE gate: **FAIL** — test window 8 ET dates (<15), n<50 for NO cells, ROI CIs include 0, BH/Holm not significant, model does not beat B1_market_close/Kalshi mid on Brier/log-loss for all test legs, placebo not passed.
- DEPLOYABLE FIX: not claimed (no calibration/process win that beats market baseline robustly).
- RFQ/combo audit: 103 combos with ≥2 same-team-prefix NHLPTS legs; 36 real RFQ fills mention ≥2 NHLPTS legs, but no joint ask for arbitrary same-team pairs -> pair pricing INCONCLUSIVE.
- Maker claim: none; no maker ROI claim is made.
- Synthetic asks / `translated_main_fair`: not used.
- Files: `fbq884_corr_nhl_same_team_skater_point_stacks.{py,json,md}`; no raw prediction dumps retained (verdict not EDGE/DEPLOYABLE FIX); no existing tracked report overwritten; shared inputs untouched.
