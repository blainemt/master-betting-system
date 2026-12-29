# FBQ-196 — Live In-Game Survival/Hazard Pricing: Blowout & Empty-Net Regimes as Empirical Locks

**Verdict: DEPLOYABLE FIX** — DEPLOYABLE FIX for the live fair-probability/hazard engine (pooled lock-state Brier improvement, BH q<=0.05); NO live-ask EDGE (state-aware live-ask panel 214 unique games, no positive post-fee lock edge).

## 1. Data audit (exact read-only sample sizes)

| Source | Usable live/game states | Date range / coverage | Notes |
|---|---:|---|---|
| NHL PBP cache (team-level goals) | 4380 games, 20400 checkpoint states | seasons {'2023-24': 1312, '2024-25': 1312, '2025-26': 1312, '2026-27': 444} | 4080 games matched to closing line file; PBP through 2026-12-03; plays contain regulation periods only, final score includes OT/SO |
| NBA PBP (summary_slim + raw_v2) | 1567 games, 7835 checkpoint states | seasons {'2026-27': 332, '2025-26': 1235}; 2025-10-21..2026-12-20 | 2025-26 and 2026-27 only; 332 raw_v2 games have DraftKings pickcenter spread/total |
| NCAAB halftime box (games.parquet + closing lines) | 18883 games, 18883 halftime states | seasons {'2023-24': 5443, '2024-25': 5761, '2025-26': 5703, '2026-27': 1976}; 2023-11-06..2026-12-21 | multi-season period box-score only (halftime checkpoint); no multi-season late-game PBP |
| NCAAB PBP (ESPN clean parquet) | 1498 games, 1180 with lines, 5900 states | 2026-11-01..2026-11-29 | one-month 2026-27 window only; diagnostic, not primary multi-season fold |
| Live-ask union across derived panels | **306 unique games**; state-aware score+ask panel **214 unique games** {'ncaab': 131, 'nba': 80, 'nhl': 3} | per source: {'paper_log_historical_nba': 79, 'v1_forward_dec2_9': 34, 'dec16_rows_ml.jsonl.gz': 13, 'candle_grid_rows.jsonl.gz': 28, 'ncaab_forward_rows': 145, 'exp303_baseline': 7} | state-aware panel >=200; no lock-state edge observed |
| `paper_log_historical_nba_gamelines` (live ML/SPREAD/TOTAL asks + game state) | 325 ML rows / 77 games; lock ML rows 5 / 4 games | 2026-10-21..2026-12 | only 5 lock-state ML rows, 4 games; leader-side lock rows 1 |
| `ncaab_forward` live ML panel (state + ask) | 11486 ML rows / 128 games; lock rows 24 / 4 games | Dec 11-15 2026 | used for state-aware forward ask sanity check; lock cell only 4 games |
| Exp 303 live-player-prop baseline (Dec 16) | 80 unique legs / 7 games | date ['2026-12-16'] | states: {'nhl|None|non_empty_net': 39, 'ncaab|None|None': 11, 'nba|other_state|None': 21, 'nba|None|None': 5, 'nba|close_crunch|None': 4} |
| `periods_dataset.parquet` | 63807 rows, 7505 events | after-tip rows: 0 | pregame quote only |
| `leg_prob_sidecar.jsonl` | 174015 rows | computed after tip: 22537 | not a live-ask panel |
| `ess001_trades.parquet` (trade tape proxy) | 733561 rows, 596 gids | trade prices, not executable asks | proxy only; not used as EDGE |

No live table was fabricated. `odds_hist.db` was inspected read-only with `mode=ro` during audit only; it contains pregame player-prop lines only (events 7,275; prop_lines 689,912; no period/quarter/full-game live markets) and was not used for modeling. No database was modified, and the modeling script opened no database.

### Fixed walk-forward folds

- **nhl**: train 2023-24 -> test 2024-25; train 2023-24..2024-25 -> test 2025-26; train 2023-24..2025-26 -> test 2026-27 YTD (PBP through 2026-12-03); zero gid overlap
- **ncaab_halftime**: train 2023-24 -> test 2024-25; train 2023-24..2024-25 -> test 2025-26; train 2023-24..2025-26 -> test 2026-27 YTD (through 2026-12-21); zero gid overlap
- **nba**: train 2025-26 -> test 2026-27 YTD (PBP through 2026-12-21); required 2023-24 -> 2024-25 and 2023-24..2024-25 -> 2025-26 folds UNAVAILABLE because NBA PBP starts 2025-10-21; zero gid overlap
- **ncaab_pbp_diagnostic**: single-month chronological diagnostic train 2026-11-01..14 -> test 2026-11-15..27, excluded Nov28-29; not a primary multi-season fold

2026-11-28 and 2026-11-29 are excluded from all fitting and OOS rows. Each fold has zero `gid` overlap (asserted in code).

## 2. Models

- **Remaining-scoring hazard λ(t | margin, period, preg_spread, preg_total):** Poisson GLM on remaining regulation score/goals with offset log(R): features margin_abs, blowout, close, pregame_spread_abs, pregame_total, period; L2 alpha=1.0; baseline = current scoring pace * R.
- **Lead-retention survival:** Logistic lead-retention model P(leader wins): features margin_abs, R, margin_abs/sqrt(R), margin_abs/R, blowout, close, leader_fav_margin, pregame_total, period; L2 C=1.0; baseline = normal diffusion Phi(margin/(c*sqrt(R))) with c fit on train Brier.
- **Baseline:** current scoring pace * R for scoring; normal diffusion Phi(margin/(c*sqrt(R))) with c fit on train Brier.
- **Inference:** game- and date-clustered percentile bootstrap B=1000, seed=196196; Benjamini-Hochberg and Holm across all finite-p tests (including all checkpoints/folds/regimes); fee: taker ceil(0.07*p*(1-p)*100)/100 per contract; live panel ROI uses ask+fee cost; maker stress uses 0 fee and ceil(0.0175*p*(1-p)*100)/100 per contract, reported in live_panel_eval.

Primary checkpoints / regimes:

| Sport | Checkpoint | Lock (structural) regime | Close comparison |
|---|---|---|---|
| NBA | 10.0 min left | Q4, 10 min left, |margin|>=15 | Q4, 10 min left, 1<=|margin|<=5 |
| NHL | 3.0 min left | 3rd period, 3 min left, |margin|>=2 (empty-net/late 2+ goal lead) | 3rd period, 3 min left, |margin|=1 |
| NCAAB | 20 min (halftime) | halftime, |margin|>=15 | halftime, 1<=|margin|<=5 |
| NCAAB PBP diagnostic | 10 min (2nd half) | 2nd half, 10 min left, |margin|>=15 | 2nd half, 10 min left, 1<=|margin|<=5 |

## 3. OOS results: empirical hit rates vs model vs linear-pace baseline

Lock-state rows at the primary checkpoint (one row per game-state; pooled across available OOS folds):

| Sport | n rows / games / dates | Empirical hit [game 95% CI] | Model mean P | Baseline mean P | Brier model / baseline | Brier improvement vs baseline (game 95% CI) | Date 95% CI |
|---|---:|---|---:|---:|---:|---|---|
| NHL | 1357 / 1357 / 352 | 0.9727 [0.9646, 0.9816] | 0.9755 | 0.9822 | 0.0260 / 0.0262 | +0.0002 [-0.0001, +0.0006] | [-0.0001, +0.0005] |
| NCAAB | 2540 / 2540 / 317 | 0.9776 [0.9720, 0.9831] | 0.9773 | 0.9707 | 0.0206 / 0.0218 | +0.0012 [+0.0004, +0.0021] | [+0.0004, +0.0022] |
| NBA | 109 / 109 / 36 | 0.9908 [0.9725, 1.0000] | 0.9919 | 0.9860 | 0.0087 / 0.0090 | +0.0002 [+0.0001, +0.0004] | [+0.0002, +0.0004] |

Combined all-sports pooled primary-checkpoint evaluation (game/date clusters prefixed by sport):

| Regime | n rows / games | Empirical hit | Model P | Baseline P | Brier model / base | ΔBrier [game CI] | ΔBrier [date CI] |
|---|---:|---:|---:|---:|---|---|---|
| lock | 4006 / 4006 | 0.9763 | 0.9771 | 0.9750 | 0.0221 / 0.0229 | +0.0008 [+0.0003, +0.0014] | [+0.0003, +0.0015] |
| close | 5773 / 5773 | 0.6529 | 0.6481 | 0.6506 | 0.1857 / 0.2207 | +0.0351 [+0.0313, +0.0391] | [+0.0309, +0.0389] |
| all | 15546 / 15546 | 0.8025 | 0.7983 | 0.7991 | 0.1187 / 0.1384 | +0.0197 [+0.0180, +0.0216] | [+0.0179, +0.0216] |

Full fold-by-fold and close-regime table (primary checkpoint only):

| Sport | Fold | Regime | n / games | Empirical hit | Model P | Baseline P | Brier model / base | ΔBrier (base−model) [game CI] | ΔBrier [date CI] | ECE model |
|---|---|---|---:|---:|---:|---:|---|---|---|---:|
| NHL | 2024-25 | lock | 657 / 657 | 0.9772 | 0.9751 | 0.9795 | 0.0218 / 0.0219 | +0.0001 [-0.0003, +0.0006] | [-0.0003, +0.0005] | 0.0021 |
| NHL | 2024-25 | close | 428 / 428 | 0.8084 | 0.7781 | 0.8109 | 0.1537 / 0.1549 | +0.0012 [-0.0048, +0.0079] | [-0.0047, +0.0072] | 0.0336 |
| NHL | 2025-26 | lock | 628 / 628 | 0.9650 | 0.9757 | 0.9847 | 0.0333 / 0.0336 | +0.0004 [-0.0001, +0.0009] | [-0.0001, +0.0010] | 0.0108 |
| NHL | 2025-26 | close | 459 / 459 | 0.7996 | 0.7940 | 0.8267 | 0.1589 / 0.1610 | +0.0021 [-0.0019, +0.0066] | [-0.0019, +0.0057] | 0.0085 |
| NHL | 2026-27 | lock | 72 / 72 | 1.0000 | 0.9763 | 0.9857 | 0.0011 / 0.0004 | -0.0007 [-0.0009, -0.0004] | [-0.0009, -0.0005] | 0.0237 |
| NHL | 2026-27 | close | 52 / 52 | 0.8269 | 0.8059 | 0.8267 | 0.1362 / 0.1431 | +0.0069 [-0.0043, +0.0197] | [-0.0033, +0.0210] | 0.0487 |
| NHL | pooled | lock | 1357 / 1357 | 0.9727 | 0.9755 | 0.9822 | 0.0260 / 0.0262 | +0.0002 [-0.0001, +0.0006] | [-0.0001, +0.0005] | 0.0032 |
| NHL | pooled | close | 939 / 939 | 0.8051 | 0.7874 | 0.8195 | 0.1553 / 0.1572 | +0.0020 [-0.0016, +0.0055] | [-0.0014, +0.0052] | 0.0183 |
| NCAAB | 2024-25 | lock | 1023 / 1023 | 0.9717 | 0.9767 | 0.9683 | 0.0252 / 0.0271 | +0.0019 [+0.0006, +0.0037] | [+0.0006, +0.0038] | 0.0051 |
| NCAAB | 2024-25 | close | 2107 / 2107 | 0.6194 | 0.6184 | 0.6161 | 0.1871 / 0.2334 | +0.0463 [+0.0399, +0.0528] | [+0.0392, +0.0537] | 0.0226 |
| NCAAB | 2025-26 | lock | 1022 / 1022 | 0.9736 | 0.9745 | 0.9708 | 0.0247 / 0.0257 | +0.0010 [-0.0002, +0.0024] | [-0.0003, +0.0026] | 0.0070 |
| NCAAB | 2025-26 | close | 2041 / 2041 | 0.6296 | 0.6209 | 0.6180 | 0.1945 / 0.2323 | +0.0377 [+0.0309, +0.0451] | [+0.0311, +0.0449] | 0.0350 |
| NCAAB | 2026-27 | lock | 495 / 495 | 0.9980 | 0.9845 | 0.9756 | 0.0026 / 0.0028 | +0.0001 [-0.0009, +0.0014] | [-0.0009, +0.0012] | 0.0137 |
| NCAAB | 2026-27 | close | 592 / 592 | 0.6199 | 0.6373 | 0.6211 | 0.1914 / 0.2344 | +0.0430 [+0.0291, +0.0576] | [+0.0274, +0.0576] | 0.0705 |
| NCAAB | pooled | lock | 2540 / 2540 | 0.9776 | 0.9773 | 0.9707 | 0.0206 / 0.0218 | +0.0012 [+0.0004, +0.0021] | [+0.0004, +0.0022] | 0.0020 |
| NCAAB | pooled | close | 4740 / 4740 | 0.6238 | 0.6218 | 0.6175 | 0.1908 / 0.2330 | +0.0422 [+0.0374, +0.0468] | [+0.0376, +0.0468] | 0.0137 |
| NBA | 2026-27 | lock | 109 / 109 | 0.9908 | 0.9919 | 0.9860 | 0.0087 / 0.0090 | +0.0002 [+0.0001, +0.0004] | [+0.0002, +0.0004] | 0.0010 |
| NBA | 2026-27 | close | 94 / 94 | 0.5957 | 0.5823 | 0.6324 | 0.2279 / 0.2348 | +0.0069 [-0.0161, +0.0291] | [-0.0128, +0.0285] | 0.1283 |
| NBA | pooled | lock | 109 / 109 | 0.9908 | 0.9919 | 0.9860 | 0.0087 / 0.0090 | +0.0002 [+0.0001, +0.0004] | [+0.0002, +0.0004] | 0.0010 |
| NBA | pooled | close | 94 / 94 | 0.5957 | 0.5823 | 0.6324 | 0.2279 / 0.2348 | +0.0069 [-0.0161, +0.0291] | [-0.0128, +0.0285] | 0.1283 |

NCAAB late-game PBP diagnostic (single-month chronological split, standard error only; not primary fold):

| Regime | n / games | Empirical hit | Model P | Baseline P | ΔBrier [game CI] |
|---|---:|---:|---:|---:|---|
| lock | 185 / 185 | 1.0000 | 0.9748 | 0.9912 | -0.0012 [-0.0016, -0.0008] |
| close | 159 / 159 | 0.7170 | 0.5614 | 0.6356 | +0.0073 [-0.0122, +0.0265] |

### Hazard model: remaining scoring rate in blowout vs close states

| Sport | Fold | Empirical rate blowout / close (ratio [95% CI]) | Model rate blowout / close (ratio) | n lock / close |
|---|---|---|---|---:|
| NHL | 2024-25_train_2023-24 | 0.0162 / 0.0402 (0.404 [0.162, 0.784]) | 0.0194 / 0.0401 (0.483) | 657 / 655 |
| NHL | 2025-26_train_2023-24+2024-25 | 0.0159 / 0.0175 (0.908 [0.393, 1.917]) | 0.0172 / 0.0432 (0.399) | 628 / 684 |
| NHL | 2026-27_train_2023-24+2024-25+2025-26 | 0.0185 / 0.0088 (2.111 [0.000, 55555555555.556]) | 0.0184 / 0.0388 (0.474) | 72 / 76 |
| NHL | pooled | 0.0162 / 0.0276 (0.588 [0.334, 0.973]) | 0.0183 / 0.0415 (0.441) | 1357 / 1415 |
| NCAAB_halftime | 2024-25_train_2023-24 | 3.8551 / 3.8055 (1.013 [1.002, 1.024]) | 3.8864 / 3.8039 (1.022) | 1009 / 2127 |
| NCAAB_halftime | 2025-26_train_2023-24+2024-25 | 3.9856 / 3.8951 (1.023 [1.012, 1.035]) | 3.9599 / 3.8975 (1.016) | 1017 / 2084 |
| NCAAB_halftime | 2026-27_train_2023-24+2024-25+2025-26 | 3.9374 / 3.8446 (1.024 [1.006, 1.042]) | 3.9819 / 3.8913 (1.023) | 492 / 616 |
| NCAAB_halftime | pooled | 3.9239 / 3.8492 (1.019 [1.012, 1.027]) | 3.9347 / 3.8555 (1.021) | 2518 / 4827 |
| NBA | 2026-27_train_2025-26 | 4.6565 / 4.7295 (0.985 [0.939, 1.031]) | 4.6346 / 5.0500 (0.918) | 108 / 95 |
| NBA | pooled | 4.6565 / 4.7295 (0.985 [0.939, 1.031]) | 4.6346 / 5.0500 (0.918) | 108 / 95 |
## 4. Observed live Kalshi asks and post-fee edge

- Derived live-ask panel: **214 state-aware unique games** (all-derived union 306 games; 200-game panel gate PASS).
- `leader_side_all`: n=153 rows, 72 games, 12 dates; hit=0.6732, mean ask=0.7000, mean model P=0.6313, mean cost=0.7169, mean edge=-0.0856, post-fee ROI=-0.1200 [game CI [-0.2269, -0.0072], date CI [-0.213, -0.0244]], maker-stress ROI 0/1.75%=-0.0990/-0.1114; Brier model vs ask=0.1795 vs 0.1514, improvement=-0.0281 [game CI [-0.0515, -0.0066]].
- `leader_side_lock_blowout`: n=1 rows, 1 games, 1 dates; hit=1.0000, mean ask=0.9700, mean model P=0.9841, mean cost=0.9800, mean edge=+0.0041, post-fee ROI=+0.0204 [game CI [0.0204, 0.0204], date CI [0.0204, 0.0204]], maker-stress ROI 0/1.75%=+0.0309/+0.0204; Brier model vs ask=0.0003 vs 0.0009, improvement=+0.0006 [game CI [0.0006, 0.0006]].
- NCAAB forward `second_half_all`: n=1107 rows, 112 games, 5 dates; hit=0.8085, mean ask=0.8039, mean model P=0.7867, mean cost=0.8184, mean edge=-0.0318, post-fee ROI=-0.0136 [game CI [-0.0902, 0.0524], date CI [-0.0364, 0.1004]], maker-stress ROI 0/1.75%=+0.0062/-0.0067; Brier model vs ask=0.1342 vs 0.1317, improvement=-0.0025 [game CI [-0.0076, 0.0034]].
- NCAAB forward `lock_blowout`: n=6 rows, 4 games, 3 dates; hit=1.0000, mean ask=0.9883, mean model P=0.9536, mean cost=0.9983, mean edge=-0.0447, post-fee ROI=+0.0017 [game CI [0.0, 0.0043], date CI [0.0, 0.0051]], maker-stress ROI 0/1.75%=+0.0118/+0.0017; Brier model vs ask=0.0022 vs 0.0002, improvement=-0.0020 [game CI [-0.0026, -0.0016]].
- NCAAB forward `close`: n=279 rows, 65 games, 5 dates; hit=0.7384, mean ask=0.7359, mean model P=0.7342, mean cost=0.7529, mean edge=-0.0187, post-fee ROI=-0.0315 [game CI [-0.1469, 0.0799], date CI [-0.0923, 0.2658]], maker-stress ROI 0/1.75%=-0.0081/-0.0217; Brier model vs ask=0.1778 vs 0.1677, improvement=-0.0101 [game CI [-0.0192, -0.0018]].
- Exp 303 Dec 16 live-player-prop baseline: n=80 unique legs/7 games/1 date; hit=0.8000, mean ask=0.8227, mean hit−ask−fee=-0.0376 [game CI [-0.1315, 0.021], date CI [-0.0376, -0.0376]], ROI=-0.0459. Too small for an EDGE claim.
- Live-ask EDGE gate: **FAIL** (no lock-state cell with >=10 games and positive post-fee ROI CI; state-aware panel=214 unique games, all derived=306). No trading API was called and no bet was placed.

## 5. Multiplicity and gate outcome

- Total finite-p tests: 58; BH q<=0.05 tests: 23; Holm-significant tests: 0.
- DEPLOYABLE FIX gate (pooled OOS lock-state Brier improvement vs linear-pace baseline; game & date clustered 95% CIs > 0; BH q<=0.05; all-regime combined improvement CI > 0): **PASS** ({'passed': True, 'combined_lock_brier_ok': True, 'combined_all_brier_ok': True, 'lock_bh_ok': True, 'per_sport_pooled_lock': {'NHL': {'pass_game_date': False, 'improvement': 0.00018149298406162502, 'ci_game': [-0.0001334267585072972, 0.0005526135177114078], 'ci_date': [-0.00010837927497320328, 0.000548307701269978]}, 'NCAAB': {'pass_game_date': True, 'improvement': 0.0012044254789586456, 'ci_game': [0.0003782277247115722, 0.0020953327272638473], 'ci_date': [0.0004173236225184779, 0.00219435624165317]}, 'NBA': {'pass_game_date': True, 'improvement': 0.00024913900680668586, 'ci_game': [0.00014901273844333945, 0.0003503384325795281], 'ci_date': [0.00015936191809704824, 0.0003517572400924218]}}, 'lock_brier_tests': 22}).
- EDGE gate: **FAIL** — live-ask lock cells are small (NBA leader-side lock 1 row / 1 game; NCAAB lock 4 games) and no live-ask lock cell shows a positive post-fee ROI with clustered CI > 0 and BH q<=0.05; no multi-season live-ask panel exists. Final verdict: **DEPLOYABLE FIX**.

## 6. Mechanism and limitations

- Mechanism tested: in blowout/empty-net states the remaining scoring rate and lead-retention probability are state-dependent (starters sit, clock runs, empty net changes goal hazard), whereas a linear-pace/diffusion baseline ignores these regime switches.
- Limitations: NBA PBP starts 2025-10-21, so the required 2023-24→2024-25 and 2023-24..2024-25→2025-26 NBA folds cannot be built without fabricating data; only the 2025-26→2026-27 NBA fold is reported. NCAAB late-game PBP is a single month (2026-11) and is diagnostic only; the multi-season NCAAB result uses halftime box scores. NHL PBP plays contain regulation periods only (final score includes OT/SO). Derived live-ask panels are sparse and are not a systematic executable quote panel; `ess001_trades.parquet` is a trade-tape proxy, not asks. No player-prop live quote panel with blowout-state asks of sufficient size exists on disk.

## 7. Artifacts

- `research/freebuff_runs/fbq196_live_blowout_emptynet_locks.py`
- `research/freebuff_runs/fbq196_live_blowout_emptynet_locks.json`
- `research/freebuff_runs/fbq196_live_blowout_emptynet_locks.md`

## 8. Verification

- `frozen_evaluator.py eval` on the pooled lock-state prediction table (n=4,006; p_market = linear-pace/diffusion baseline; taker fee): Brier model 0.02210 vs baseline 0.02293 (skill +3.63%), log loss 0.09363, ECE 0.00238; post-fee ROI at baseline price -0.89%. Metrics saved in `fbq196_frozen_eval_lock.json`; the intermediate prediction CSV was deleted after evaluation.
