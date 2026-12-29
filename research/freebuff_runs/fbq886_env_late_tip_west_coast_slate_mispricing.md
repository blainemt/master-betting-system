# FBQ-886: Late-tip (>=10pm ET) West-coast games vs early-slate games — Kalshi ask accuracy, spread and drift

**Status:** COMPLETE. Research only. Read-only derived inputs; no SQLite opened (historical analog uses derived `research/feature_mart/prop_lines` built from `odds_hist.db` real-vig consensus). No bets, RFQs, trading API calls, recorder/daemon/live-model changes, or git commit/push. All new files are inside `research/freebuff_runs/`. Script ran locally in lightweight Python + NumPy/SciPy + DuckDB (runtime 196.1 s, peak RSS ~0.74 GB).

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 0. Verdict and strongest counterargument first

- **Strongest counterargument first:** late-tip games may have more injury news resolved and sharper late money, which would make them **better** priced, not worse. The late-tip sample is also small (5,773 settled legs / 64 games / 14 ET dates all; 3,106 legs / 33 games / 8 ET dates in test), and `kalshi_pregame_snapshots` rarely has quotes inside the last 15 minutes (median entry/close minutes-to-tip ~21), so the last-hour drift measurement is truncated and the null is underpowered for small Brier differences.
- **Main calibration result (late >=22 ET vs early-slate 19-21 ET):** late-tip ask Brier is slightly **worse** than early-slate, but not significantly after cluster-robust inference and BH/Holm. Primary test Brier(ask): late 0.140747 vs early_slate 0.129233, delta +0.011514, date-clustered 95% CI [-0.01635, +0.01960], p_used=0.339, q_BH=0.679, Holm=1.0; price-matched sport x ask-bin delta +0.014404, stratified permutation p=0.0066 (permutation ignores game/date clustering; cluster p_used is the gate). All-dates delta +0.008574, p_used=0.254. Log-loss test delta +0.027888 (p_used=0.381). Spread test delta -0.052c (p_used=0.801) and |drift| test delta -0.023c (p_used=0.750): no larger spread or larger drift for late games.
- **Real-ask ROI (taker fee, spread<=0.05):** every test-window ROI cell is negative. Late all-legs: n=3,030 bets, 8 ET dates, 33 games, dollar ROI -4.79% post-fee, date-clustered CI [-5.04%, -4.44%], game-clustered CI [-4.95%, -4.59%], p_used=0.074, q_BH=0.265, Holm=1.0; price-matched placebo ROI -6.93% (real minus placebo +2.14pp). Late underdog -8.20% (CI crosses 0), late favorite -4.05%. Early-slate cells are also negative. No positive OOS ROI cell survives.
- **Gate structure:** fixed test window 2026-12-11..2026-12-26 has **11 primary settled ET dates** and **12 F3 settled ET dates**, below the required >=15 ET dates, so the EDGE gate cannot be met. No late-vs-early calibration/process cell passes BH q<=0.05 **and** Holm<=0.05, so there is no DEPLOYABLE FIX.
- **F3 continuous model:** the logged F3 model is significantly **worse** than Kalshi ask in early-slate (Brier delta model-minus-ask +0.004892 all-dates / +0.005332 test, p<0.001, BH q<=0.00014, Holm<=0.00027) and is not better in late-tip (+0.002350 all, p=0.236; +0.001578 test, p=0.589). No model beats Kalshi ask or mid.
- **Historical analog (odds_hist via derived prop_lines):** **INCONCLUSIVE** — real-vig open(>=6h pre-tip)-to-close(<=2h pre-tip) pairs exist for 249 events (2024-25: 62 with 2 late-tip; 2025-26: 187 with 0 late-tip; 2023-24: 0 paired events). An expanding season walk-forward late-vs-early test is not identified with only 2 late-tip paired events.
- **Confidence:** high for NO EDGE on OOS fee-adjusted taker ROI and on the late-vs-early ask calibration/spread/drift null in Dec-2026; moderate for the late-tip calibration null itself because late-tip covers only 64 games / 14 ET dates total and 8 test ET dates; low / INCONCLUSIVE for the historical real-vig analog.

## 1. Data audit and guardrails

| Input (read-only derived) | Verified shape / note |
|---|---|
| `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet` | 3,028,906 rows (same audited file as FBQ-848); paired yes/no pregame entry panel 120,108 legs; settled outcomes 59,079 legs / 29,654 tickers / 862 games / 19 ET dates (2026-12-03..2026-12-26) |
| `research/forward_tracker/results.jsonl` | 34,399 lines; 33,913 finalized yes/no tickers mapped (side-adjusted yes/no outcomes) |
| `research/model_continuous/quote_time_log/log/snap_*.parquet` | 580 snapshot files; F3 panel 134,660 legs / 67,330 tickers; settled 64,468 legs / 32,234 tickers / 20 ET dates (2026-12-03..2026-12-27); valid ask 64,118; model_p 58,825 |
| `research/feature_mart/prop_lines/sport=*` (derived from `odds_hist.db`, real-vig consensus) | NBA 480,392 rows / 1,298 events / 13 books; NFL 144,692 / 561 / 11; NHL 64,828 / 389 / 12; mean vig 0.067-0.069; seasons 2023-24..2025-26 only |
| `nba_games` / `nhl_games` / `nfl_games` / `nba_injury_snapshots` | feature discovery only; UTC timestamps converted to America/New_York ET dates before joins |

- **Guardrails:** `translated_main_fair` used = 0; real Kalshi asks only; exact taker fee `ceil(0.07*p*(1-p)*100)/100`; `spread <= 0.05` applied to all fee-adjusted ROI cells (3.27% of settled rows excluded); DNP excluded by finalized game/player outcomes; no naive independent product or nth-root smear; ET slate dates only; no Nov 28-29 fitting; no maker-ROI claim (no maker sim needed); no SQLite opened; single-date `real_kalshi_combos.jsonl` not used.
- **F3 guardrail:** full multi-date `quote_time_log` + `results.jsonl` Dec-2026 coverage: 64,468 settled legs across 20 ET dates (>=15 dates, >=23k legs) = **PASS**.
- **Fixed split:** train 2026-12-03..2026-12-10, test 2026-12-11..latest settled ET date (2026-12-26 primary, 2026-12-27 F3), zero game overlap. Primary test: 11 ET dates (12-11,12-12,12-13,12-16,12-17,12-18,12-21,12-22,12-23,12-25,12-26); F3 test: 12 ET dates.
- **Quote timing note:** `kalshi_pregame_snapshots` entry and close snapshots are often the same last recorded quote (median minutes-to-tip: entry 21.05, close 21.05, prev 52.25). So `drift` measures ~60m -> ~21m, not true last-minute close; `close_ask == entry_ask` for the median ticker.

## 2. Primary Dec-2026 Kalshi panel (ask calibration, spread, drift)

**Bucket summary (all settled legs, 19 ET dates):**

| bucket | legs | games | dates | Brier(ask) | logloss(ask) | spread mean | abs drift mean | drift >=1c share | ROI all legs post-fee |
|---|---|---|---|---|---|---|---|---|---|
| early (<19 ET) | 16,943 | 341 | 19 | 0.121442 | 0.393348 | 2.545c | 0.6015c | 21.53% | -5.22% |
| early_slate (19-21 ET) | 36,363 | 457 | 18 | 0.128968 | 0.416193 | 2.232c | 0.6038c | 23.98% | -4.99% |
| late (>=22 ET) | 5,773 | 64 | 14 | 0.137542 | 0.438738 | 2.136c | 0.5836c | 23.44% | -4.91% |

**Late vs early_slate calibration cells (delta = late minus early_slate; positive Brier/spread/drift = late worse/larger):**

| split | metric | n late | n early_slate | delta | date-clustered 95% CI | p_used | q_BH | Holm | price-matched delta | perm p |
|---|---|---|---|---|---|---|---|---|---|---|
| test | Brier ask | 3,106 | 22,399 | +0.011514 | [-0.01635, +0.01960] | 0.339 | 0.679 | 1.0 | +0.014404 | 0.0066 |
| test | Brier close ask | 3,106 | 22,399 | +0.011514 | [-0.01635, +0.01960] | 0.339 | 0.679 | 1.0 | +0.014404 | 0.0066 |
| test | Brier mid | 3,106 | 22,399 | +0.011552 | [-0.01628, +0.01949] | 0.337 | 0.679 | 1.0 | +0.014521 | 0.0066 |
| test | logloss ask | 3,106 | 22,399 | +0.027888 | [-0.03991, +0.05056] | 0.381 | 0.692 | 1.0 | +0.035408 | 0.0066 |
| test | spread | 3,106 | 22,399 | -0.000522 | [-0.00323, +0.00450] | 0.801 | 0.865 | 1.0 | -0.000562 | 0.153 |
| test | abs drift | 3,106 | 22,399 | -0.000229 | [-0.00124, +0.00138] | 0.750 | 0.823 | 1.0 | -0.000322 | 0.0033 |
| test | drift >=1c share | 3,106 | 22,399 | +0.005552 | [-0.08694, +0.07748] | 0.900 | 0.930 | 1.0 | n/a | n/a |
| all | Brier ask | 5,773 | 36,363 | +0.008574 | [-0.01164, +0.01234] | 0.254 | 0.566 | 1.0 | +0.008533 | 0.0133 |
| all | logloss ask | 5,773 | 36,363 | +0.022546 | [-0.03227, +0.03223] | 0.258 | 0.566 | 1.0 | +0.022370 | 0.0100 |
| all | spread | 5,773 | 36,363 | -0.000963 | [-0.00291, +0.00325] | 0.560 | 0.730 | 1.0 | -0.000852 | 0.0266 |
| all | abs drift | 5,773 | 36,363 | -0.000202 | [-0.00111, +0.00124] | 0.732 | 0.823 | 1.0 | -0.000208 | 0.0033 |
| all | drift >=1c share | 5,773 | 36,363 | -0.005410 | [-0.04966, +0.04740] | 0.841 | 0.893 | 1.0 | n/a | n/a |

- Note: stratified permutation p is small for Brier/spread/abs-drift because it permutes labels within sport x ask-bin strata and ignores cluster dependence; the cluster-robust p_used and BH/Holm are the gate, and none passes.
- Sport-specific test Brier cells are also null: NBA delta +0.020239 (p=0.186), NCAAB -0.002882 (p=0.902), NHL -0.018048 (p=0.507); all q_BH >0.55, Holm=1.0.

**Real-ask fee-adjusted taker ROI cells (spread<=0.05, exact fee, test window):**

| cell | n bets | games | ET dates | ROI post-fee | date CI | game CI | p_used | q_BH | Holm | placebo ROI | ROI - placebo |
|---|---|---|---|---|---|---|---|---|---|---|---|
| late all legs | 3,030 | 33 | 8 | -4.79% | [-5.04%, -4.44%] | [-4.95%, -4.59%] | 0.074 | 0.265 | 1.0 | -6.93% | +2.14pp |
| early_slate all legs | 21,589 | 244 | 10 | -4.73% | [-4.86%, -4.55%] | [-4.80%, -4.65%] | <0.001 | 0.00017 | 0.0005 | -10.19% | +5.46pp |
| late underdog (ask<=0.5) | 1,515 | 33 | 8 | -8.20% | [-23.97%, +10.09%] | [-24.88%, +9.65%] | 0.240 | 0.566 | 1.0 | -28.98% | +20.78pp |
| late favorite (ask>0.5) | 1,515 | 33 | 8 | -4.05% | [-8.10%, -0.49%] | [-7.95%, -0.32%] | 0.116 | 0.374 | 1.0 | -2.16% | -1.89pp |
| early_slate underdog | 10,805 | 244 | 10 | -15.17% | [-18.58%, -9.98%] | [-20.33%, -9.94%] | <0.001 | 0.00082 | 0.0045 | -40.28% | +25.11pp |
| early_slate favorite | 10,784 | 244 | 10 | -2.48% | [-3.47%, -1.81%] | [-3.58%, -1.37%] | <0.001 | 0.0033 | 0.021 | -3.71% | +1.23pp |

The BH/Holm-significant ROI cells are all **negative** ROI (unprofitable); none is a positive edge. The primary late-tip cell fails n>=50? (n=3,030 passes), >=15 ET dates (8 fails), CI>0 (fails), BH and Holm (fails).

## 3. F3 panel (quote_time_log + results.jsonl, 2026-12-03..2026-12-27)

| bucket | legs valid ask | legs model_p | games | dates | Brier ask | logloss ask | Brier model | logloss model | Brier mid |
|---|---|---|---|---|---|---|---|---|---|
| early | 18,881 | 16,733 | 353 | 20 | 0.121742 | 0.394584 | 0.131354 | 0.427865 | 0.123952 |
| early_slate | 39,039 | 36,259 | 477 | 20 | 0.129716 | 0.418240 | 0.134527 | 0.432692 | 0.129495 |
| late | 6,198 | 5,833 | 68 | 15 | 0.136166 | 0.435253 | 0.140767 | 0.445447 | 0.138518 |

- **F3 late vs early_slate ask calibration:** test Brier delta +0.007625 (late 0.137791 vs early 0.130165), CI [-0.01416, +0.02038], p_used=0.484, q_BH=0.730, Holm=1.0, price-matched delta +0.010977; all-dates delta +0.006450, p_used=0.365, q=0.692. Log-loss test delta +0.01803, p=0.530. Same null as primary.
- **F3 model-minus-ask (positive = model worse):** late-tip not better: Brier +0.002350 all (p=0.236, q=0.566), +0.001578 test (p=0.589, q=0.730); log-loss +0.00449 all / +0.00469 test. Early-slate model is **significantly worse** than ask: Brier +0.004892 all / +0.005332 test (p<0.001, q<=0.00014, Holm<=0.00027); log-loss +0.01439 / +0.01647 (Holm<=0.0019). The model does not beat Kalshi ask or mid in either bucket.

## 4. Historical analog (odds_hist real-vig consensus via derived feature_mart, 2023-24..2025-26)

**Coverage (events with any prop lines / events with paired open-close real-vig lines):**

| sport | season | events | late events | early_slate events | paired events | paired late |
|---|---|---|---|---|---|---|
| NBA | 2023-24 | 423 | 2 | 327 | 0 | 0 |
| NBA | 2024-25 | 439 | 4 | 334 | 36 | 2 |
| NBA | 2025-26 | 436 | 7 | 317 | 59 | 0 |
| NFL | 2023-24 | 173 | 0 | 25 | 0 | 0 |
| NFL | 2024-25 | 193 | 0 | 31 | 4 | 0 |
| NFL | 2025-26 | 195 | 0 | 30 | 90 | 0 |
| NHL | 2023-24 | 105 | 0 | 64 | 0 | 0 |
| NHL | 2024-25 | 96 | 0 | 60 | 22 | 0 |
| NHL | 2025-26 | 92 | 0 | 60 | 38 | 0 |

**Paired open-to-close drift by bucket:**

| bucket | paired events | pairs | mean abs drift | mean drift |
|---|---|---|---|---|
| early | 118 | 2,218 | 0.010347 | +0.000111 |
| early_slate | 129 | 2,295 | 0.012791 | +0.001360 |
| late | 2 | 60 | 0.011740 | -0.002486 |

**Closing real-vig vig/dispersion by bucket:** early 886 events mean vig 0.06779, dispersion 0.01042; early_slate 1,245 events vig 0.06817, dispersion 0.01124; late 13 events vig 0.06831, dispersion 0.01277.

**Verdict for historical analog: INCONCLUSIVE.** Paired events exist only in 2024-25 (62: 2 late-tip) and 2025-26 (187: 0 late-tip); 2023-24 has zero paired events and 2025-26 has zero late-tip paired events. With only 2 late-tip paired events across all required seasons, a season walk-forward late-vs-early test is not identified. Also `odds_hist.db` here contains player-prop lines only (no game moneyline/spread/total), and median snapshot timing is ~9 min pre-tip with mostly a single snapshot per event, so true open->close coverage is sparse.

## 5. Feature discovery (4 new candidate variables; fixed split + daily expanding WF)

| feature | label | coverage | n (test avail) | best fixed delta (Brier/logloss) | best q_BH | Holm | WF result |
|---|---|---|---|---|---|---|---|
| `b2b_any` | team_back_to_back | 56.1% | 21,323 | +2.7e-09 / +8.5e-09 (Brier/logloss better) | 0.565 | 1.0 | null |
| `rest_diff` | rest_days_differential | 56.1% | 21,323 | -2.8e-08 / -8.9e-08 (worse) | 0.085 | 0.74 | null |
| `injury_churn_6h` | nba_injury_status_churn_6h | 48.9% | 19,731 | -2.1e-07 / -6.7e-07 (worse) | 0.018 | 0.13 | null |
| `slate_hour_games` | same_hour_slate_game_count | 100% | 35,832 | -4.6e-08 / -1.2e-07 (worse) | 0.151 | 1.0 | null |

All four candidates are built from strictly pre-tip local inputs: schedule back-to-back and rest differential (nba/nhl/nfl games converted to ET dates), NBA injury-report status churn in the 6 h before tip (nba_injury_snapshots), and same-hour slate game count (market microstructure). Each is tested with a fixed split and daily expanding-WF logistic incremental model vs logit(mid), fee-free calibration. None passes BH q<=0.05 **and** Holm<=0.05 (injury churn has q_BH 0.018 but Holm 0.13, and its coefficient sign is negative — feature worsens calibration). Daily-WF cells are all null (q_BH >= 0.19 for the best).

## 6. Multiplicity and BH/Holm

- 68 cells logged (primary calibration 34, ROI 6, F3 12, feature discovery 16), all 68 with p-values; 15 raw p<0.05; **9 cells BH q<=0.05; 7 cells Holm<=0.05**.
- The 7 Holm-significant cells are all **negative or model-worse**: `f3_model_minus_ask_brier_early_slate_all` (model worse, q=0.000025), `f3_model_minus_ask_brier_early_slate_test` (q=0.00014), `roi_early_slate_all_test` (ROI -4.73%, q=0.00017), `f3_model_minus_ask_logloss_early_slate_all` (q=0.00017), `f3_model_minus_ask_logloss_early_slate_test` (q=0.00040), `roi_early_slate_under_test` (ROI -15.17%, q=0.00082), `roi_early_slate_fav_test` (ROI -2.48%, q=0.0033). None is a late-tip late-vs-early calibration win and none is a positive-ROI cell.
- No late-vs-early calibration or process cell survives BH/Holm (primary Brier ask test q=0.679, Holm=1.0; F3 Brier test q=0.730, Holm=1.0).

## 7. Why it missed / next branches

- **Why NO EDGE:** late-tip ask calibration is not measurably worse than early-slate (Brier +0.0115 test, p=0.339; +0.0086 all, p=0.254; CI crosses zero), late spread is if anything slightly tighter and |drift| slightly lower, so the hypothesis direction fails. Every real-ask fee-adjusted taker ROI cell in the test window is negative (-2.5% to -15.2%), fees+spread dominate, and the fixed test window has only 11 primary / 12 F3 settled ET dates (<15 gate). The historical analog cannot test late-tip because only 2 late-tip real-vig open/close paired events exist. F3 model is worse than Kalshi ask in early-slate and not better in late-tip.
- **Next branch 1:** extend real-ask late-tip coverage to >=15 test ET dates with true near-tip (<5 min) Kalshi bid/ask quotes for West-coast games (current last recorded quote is ~21 min pre-tip), then rerun price-matched late vs early_slate Brier/log-loss and drift tests.
- **Next branch 2:** test the counterargument directly — measure injury-news resolution timing by joining `nba_injury_snapshots` status changes to Kalshi quote jumps around news timestamps, and compare late-tip vs early-slate accuracy against real-vig consensus closing lines.

## 8. Artifacts and hygiene

- Report: `research/freebuff_runs/fbq886_env_late_tip_west_coast_slate_mispricing.md`
- Metrics: `research/freebuff_runs/fbq886_env_late_tip_west_coast_slate_mispricing.json`
- Script: `research/freebuff_runs/fbq886_env_late_tip_west_coast_slate_mispricing.py`
- OOS predictions CSV: **not kept** (verdict NO EDGE; `preds_csv_kept=False`).
- Intermediates: `research/freebuff_runs/fbq886_work/` removed after the run; no raw prediction dumps kept; no shared input parquets touched.
- No existing git-tracked study report overwritten; no git commit/push; no SQLite opened; no `translated_main_fair`; no maker-ROI claim; no bets/RFQs/trading API calls/secrets.
- MASTER_FINDINGS: append-only 5-line verified summary added.
