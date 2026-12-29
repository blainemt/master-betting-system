# 01_NFL-02: NFL props full-season walk-forward + discrete-boundary pricing + real-ask gate

Research only. Zero live wiring. Live DBs read-only (`file:...?mode=ro`). No bets, no orders, no external sends. Local `nice -n 15` run.

Generated: 2026-12-25T01:43:02.660259+00:00

**Verdict: NO EDGE**
- Model does not beat the real-vig market on F1 and F2 (game-clustered CI includes 0 or is worse)
- ECE > 0.03 on at least one fold/market
- F3 Dec-2026 Kalshi asks have 0 settled outcomes -> post-fee ROI gate not testable
- CERTIFICATION CANDIDATE requires graded F3 N-A floor post-fee ROI > 0; not available / not met

## 1. Data and leakage guard
- Feature table source: `ns9_cos028_clean_table`.
- Same-game leak columns absent from the clean table (verified): `wopr`, `target_share`, `air_yards_share`, `snap_pct`, `offense_snaps`, `receiving_air_yards`, `route_proxy`, `route_proxy_prior`.
- DNP excluded by construction on F1/F2 (contract rows exist only when the player recorded a weekly stat line); F3 rows have no settled outcome yet.
- No maker-ROI claim is made in this study (default evaluation is taker at the real ask; no maker fill simulation invoked).
- Features used: 93 (all strictly lagged `*_last/_ewm5/_ewm10/_ma3` plus pregame context). Rows loaded: 44763.
- Real-vig sportsbook lines 2023-2025 (`price_source == 'book_contract'`, no synthetic `translated_main_fair` rows). Exact Kalshi ceil fee `ceil(0.07*P*(1-P)*100)/100` applied on F3; book decimal odds include vig on F1/F2.

## 2. Walk-forward results (market-anchored `p = m + k*(p_raw - m)`, k fit on train seasons only)

### F1: train [2023] -> test 2024 (n_train=12629, n_test=13825)

| market | n_test | games | k | Brier mkt | Brier raw | Brier model | dBrier [95% CI] | Brier q(BH/Holm) | logloss mkt | logloss model | dLL [95% CI] | ECE mkt/raw/model |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|---|
| player_receptions | 3658 | 193 | 0.544 | 0.2319 | 0.2519 | 0.2381 | +0.0063 [+0.0033, +0.0093] | 0.006 / 0.012 | 0.6560 | 0.6698 | +0.0138 [+0.0072, +0.0204] | 0.015/0.078/0.030 |
| player_reception_yds | 6847 | 193 | 0.473 | 0.2460 | 0.2625 | 0.2489 | +0.0029 [+0.0002, +0.0058] | 0.054 / 0.210 | 0.6849 | 0.6911 | +0.0062 [+0.0006, +0.0120] | 0.011/0.089/0.032 |
| player_rush_yds | 3320 | 192 | 0.437 | 0.2422 | 0.2786 | 0.2480 | +0.0058 [+0.0005, +0.0109] | 0.054 / 0.210 | 0.6765 | 0.6888 | +0.0123 [+0.0015, +0.0231] | 0.019/0.145/0.048 |

| market | ROI thr 0.03 (n / ROI / CI) | ROI thr 0.05 (n / ROI / CI) | N-A book proxy (NO devig>=0.85: n / ROI / CI) |
|---|---|---|---|
| player_receptions | 2523 / -8.5% [-13.7%, -3.4%] | 1840 / -9.0% [-14.9%, -3.1%] | 0 / n/a |
| player_reception_yds | 4419 / -1.5% [-6.4%, +3.2%] | 3067 / -2.2% [-8.2%, +3.5%] | 0 / n/a |
| player_rush_yds | 2403 / -5.5% [-11.8%, +1.0%] | 1864 / -5.5% [-12.5%, +2.1%] | 13 / +6.5% [+5.0%, +7.8%] |

### F2: train [2023, 2024] -> test 2025 (n_train=26454, n_test=14584)

| market | n_test | games | k | Brier mkt | Brier raw | Brier model | dBrier [95% CI] | Brier q(BH/Holm) | logloss mkt | logloss model | dLL [95% CI] | ECE mkt/raw/model |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|---|
| player_receptions | 2976 | 195 | 0.216 | 0.2414 | 0.2585 | 0.2418 | +0.0004 [-0.0009, +0.0015] | 0.808 / 1.000 | 0.6758 | 0.6766 | +0.0008 [-0.0018, +0.0032] | 0.028/0.096/0.030 |
| player_reception_yds | 7824 | 195 | 0.307 | 0.2491 | 0.2610 | 0.2489 | -0.0002 [-0.0020, +0.0016] | 0.836 / 1.000 | 0.6914 | 0.6910 | -0.0004 [-0.0039, +0.0032] | 0.027/0.086/0.032 |
| player_rush_yds | 3784 | 194 | 0.239 | 0.2496 | 0.2723 | 0.2500 | +0.0004 [-0.0019, +0.0027] | 0.836 / 1.000 | 0.6924 | 0.6932 | +0.0008 [-0.0037, +0.0056] | 0.016/0.110/0.011 |

| market | ROI thr 0.03 (n / ROI / CI) | ROI thr 0.05 (n / ROI / CI) | N-A book proxy (NO devig>=0.85: n / ROI / CI) |
|---|---|---|---|
| player_receptions | 951 / -3.8% [-10.2%, +3.5%] | 286 / -9.8% [-22.4%, +2.9%] | 0 / n/a |
| player_reception_yds | 3609 / -2.0% [-8.0%, +3.9%] | 1756 / +4.0% [-4.3%, +12.1%] | 0 / n/a |
| player_rush_yds | 1691 / -4.3% [-12.6%, +3.7%] | 818 / -3.8% [-14.9%, +7.4%] | 3 / -30.0% [-100.0%, +5.0%] |

## 3. F3 Dec-2026 real Kalshi asks (secondary forward check)
- Snapshot rows: 82542; unique tickers: 3725; snapshot ET dates: 2026-12-23, 2026-12-24 (2 dates).
- Events: 62 (mapped to game 16); pregame-wise excluded post-start rows: 0.
- Pre-start latest quotes per ticker: 3725 (matched to 2026 weekly players: 3725; unmapped players: 0).
- Priced rows with valid quotes: 3716 (spread <= 0.05: 2275); spread>0.05 excluded: 1442.
- N-A floor candidate quotes (real NO ask >= 0.85, spread <= 0.05): 739 {'player_receptions': 295, 'player_reception_yds': 252, 'player_rush_yds': 145, 'player_pass_yds': 47}.
- Passing yards (no historical real-vig market, unanchored): Platt ECE 0.063 -> 0.064 on 21736 calibration grid rows; 2025 at-line holdout: {'n': 656, 'brier': 0.25219733520806736, 'ece': 0.03581871938770378, 'mean_pred': 0.48550134554303664, 'hit_rate': 0.48323170731707316}.
- Settled outcomes in `results.jsonl` for `KXNFL*`: 0; F3 rows with settled outcome: 0; excluded unsettled: 3716.
- NO SETTLED OUTCOMES AVAILABLE: Dec-2026 Kalshi NFL prop games (Dec 24-28) are not final; results.jsonl has 0 KXNFL settled tickers. F3 post-fee ROI cannot be computed.

| market | n | mean model | mean mid | k | mean |model-mid| |
|---|---:|---:|---:|---:|---:|
| player_receptions | 989 | 0.279 | 0.291 | 0.164 | 0.015 |
| player_reception_yds | 1723 | 0.308 | 0.341 | 0.266 | 0.034 |
| player_rush_yds | 726 | 0.331 | 0.329 | 0.235 | 0.023 |
| player_pass_yds | 278 | 0.393 | 0.400 | n/a | 0.133 |

### Supplementary N-A floor on settled real-ask legs (`data/real_kalshi_combos.jsonl`)
- Settled NFL prop legs: 535; N-A floor legs (NO ask >= 0.85, ATD excluded): 193 across 29 ticker dates.
- Hit rate 0.938; mean ask 0.929; post-fee ROI -0.11% (95% CI -3.65% to +3.46%).
- This is a supplementary defensive-floor check only, NOT the primary F3 gate (single-source leg grades, not full multi-date ladder coverage).

## 4. Pass/fail gate
- `EDGE`: requires F1 AND F2 Brier/log-loss beat the real-vig market with game-clustered B=2000 CI excluding 0 (BH/Holm q<=0.05), ECE<=0.03, AND positive post-fee ROI on F3 with CI>0. Not met.
- `CERTIFICATION CANDIDATE`: not worse than market on F1/F2 within CI, ECE<=0.03, and graded N-A floor positive post-fee ROI. The F3 N-A floor has no settled outcomes, so it cannot be certified.
- `NO EDGE` is the outcome.

## 5. Why it missed
- The leak-free lagged-feature hurdle-NB model (93 strictly lagged features, n=44,763) is close to but not better than the real-vig market: F1 Brier delta +0.0029 to +0.0063 (game-clustered 95% CI excludes 0 for all three markets; BH q 0.006-0.054), F2 parity within CI (delta -0.0002 to +0.0004).
- Market anchoring `p = m + k*(p_raw - m)` infers k of 0.16-0.54, which shrinks most of the weak raw edge back to the market; the raw hurdle-NB brier (0.25-0.28) is worse than market (0.23-0.25).
- ECE on the anchored model is 0.030-0.048 on F1 (three fold/markets exceed 0.03) and 0.011-0.032 on F2.
- F3 (Dec-2026 Kalshi asks, 3,725 tickers across 16 games from 2 ET snapshot dates Dec 23-24) has 0 settled outcomes, so post-fee ROI cannot be evaluated yet.
- Passing yards have no historical real-vig book contract rows, so they cannot be gated on F1/F2; only unanchored F3 quotes exist (Platt-recalibrated empirical-ratio tails).

## 6. Next hypothesis
- Grade F3 when the Dec 24-28 games settle (results.jsonl KXNFL tickers) and run the N-A floor (NO ask >= 0.85, spread <= 0.05) with exact ceil fees and game-clustered CIs.
- This run already used the 25 extra lagged advanced features from 01_NFL-01; test distributional tail refinements (position-specific quantile regression / zero-inflated NB) instead of more linear features.
- Test a two-stage hurdle and a discrete-boundary margin/quantile model on the full lagged feature set with per-market hyperparameter selection inside the training folds only.

## 7. Artifacts
- Script: `research/freebuff_runs/nfl-02_props_walkforward_discrete_boundary_real_ask_gate.py`
- Metrics: `research/freebuff_runs/nfl-02_props_walkforward_discrete_boundary_real_ask_gate.json`
- Blind recompute: `PROMOTE_OK` (CLEAN); n=28409, brier_model=0.24681767734462254, brier_market=0.24458778847196055.
- OOS predictions parquet `research/freebuff_runs/nfl-02_oos_predictions.parquet`: produced, blind-recomputed, then deleted per disk hygiene (raw OOS prediction dump removed after blind recompute (verdict NO EDGE, not a certified EDGE winner)).
