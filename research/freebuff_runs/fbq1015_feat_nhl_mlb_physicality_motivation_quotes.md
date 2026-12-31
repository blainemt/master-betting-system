# FBQ-1015: Physical workload, late-season incentives and quote-ladder pressure

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: low.

**Strongest counterargument first:** The market already prices public standings and prior physical load; across all tested feature cells the walk-forward OOS delta-Brier is at the noise floor (all |delta| < 1e-18, bootstrap CIs include zero, BH q > 0.05, Holm q > 0.05), so no fee-adjusted ROI positive, no clustered CI lower bound > 0, and no model that beats the market baseline on Brier/log-loss. MLB ROI is INCONCLUSIVE because no MLB prop legs exist in the verified pricing inputs.

Research only. The study pipeline opens no database (parquet only), no bets/Trading API/RFQ, no live model changes, no synthetic-ask rows used (translated_main_fair excluded), ET slate dates used where quoted (F3 audit), no maker-ROI claim (shadow quotes DB offloaded; no maker sim run).

## 0. Preregistration
- Primary test: team-specific physical-load features (lagged hits, blocked shots, shifts, pim over prior 5/10 games) and team-incentive features (games, wins, clinch flag) jointly improve OOS calibration relative to the market-anchored base model (offset logit(fair)); direction two-sided; generic season phase not computable from available fs legs (game-level phase absent) so it is not tested.
- Method: for each candidate, offset-logistic fit on strictly-prior train rows (L2=5), predict on OOS test rows; delta Brier (base - model) per fold; date-clustered bootstrap 95% CI (500 reps); BH/Holm across all candidate cells.
- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; 2026-27 unavailable.

## 1. Data, fixed splits, and guardrails

- Real-vig historical panel: `fs_parlay_legs.parquet`, `sport='NHL'`, `price_source='book_contract'` only (synthetic `translated_main_fair` rows banned: 631,421). All book_contract rows have `ask > fair` (min ask-fair = 0.00358), i.e., real vig.
- NHL physical load from `data/lake/sport=nhl/table=player_box` (hits, blocked_shots, shifts, pim), lagged means over the last 5 and last 10 strictly-prior games per player; player join via normalized last-token name match (2 leg players unmapped: jonathan lekkerimaki, isak rosén).
- Team incentive from `data/lake/sport=nhl/table=schedule`: games played, wins, clinch flag as of each leg date.
- Microstructure candidates from `research/freebuff_runs/fbq943_work/cand_prop_nhl.parquet` (cross-book depth, fair dispersion) joined on (date, player, market, line).
- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26. 2026-27 test unavailable (no fs legs for 2026-27). No fitting on Nov 28-29, 2026.
- F3 coverage audit: quote_time_log joined to `results.jsonl`: 38,052 joined tickers over 22 ET dates (2026-12-03..2026-12-26) -> passes the 15+ date / 23k+ legs gate.
- MLB: `fs_parlay_legs` has 0 MLB rows; `prop_lines`/odds_hist.db have no MLB -> MLB ROI INCONCLUSIVE.
- No maker-ROI claim: the specified shadow sim input `research/freebuff_runs/fbq404_work/shadow_sim.parquet` is absent and `research/strategy_lab/shadow_quotes.db` was offloaded per the brief; no maker sim run, no maker-priced ROI/EDGE claim.

## 2. Candidate inventory (all candidates WF-tested, BH/Holm across all)
- base: market-anchored model (p0 = fair); no feature.
- phys5_hits, phys5_blocks, phys5_shifts, phys5_pim: lagged mean of hits, blocked_shots, shifts, pim over the last 5 strictly-prior player games (player_box).
- phys10_hits, phys10_blocks, phys10_shifts, phys10_pim: same over the last 10 strictly-prior games.
- micro_book_depth, micro_fair_disp: cross-book depth and fair dispersion from cand_prop_nhl (fbq943 derived), joined on (date, player, market, line).
- team_games, team_wins, team_clinch: standings pressure from NHL schedule as of each leg date (games played, wins, clinch flag).
- n_prior: count of the player's strictly-prior games.
All are non-null in both train and test folds required for a candidate to be tested; micro_* and phys10_* fold F1 is skipped where no coverage (micro only available from 2024-10-04). Candidates with no coverage are logged as skipped, not discarded silently.

## 2b. Panel coverage

- NHL leg rows (book_contract): 102378
- Legs with player match: 20,298 / 20,302; micro joins: 12,116; phys5 rows: 19,562; phys10 rows: 19,482

## 3. Walk-forward candidate tests (delta Brier = Brier_base - Brier_model; positive means model better)

| candidate | fold deltas | delta | 95% CI (date bootstrap) | p | BH q | Holm q |
|---|---|---|---|---|---|---|
| base | F1:3.35e-19, F2:-5.93e-19 | -1.29e-19 | [-1.24e-18, 9.73e-19] | 0.496 | 1.000 | 0.546 |
| phys5_hits | F1:5.26e-19, F2:1.24e-18 | 8.85e-19 | [-1.23e-19, 1.91e-18] | 0.546 | 1.000 | 0.546 |
| phys5_blocks | F1:-4.65e-19, F2:-2.15e-19 | -3.40e-19 | [-1.39e-18, 8.07e-19] | 0.506 | 1.000 | 0.546 |
| phys5_shifts | F1:-7.63e-21, F2:1.52e-18 | 7.54e-19 | [-1.87e-19, 1.73e-18] | 0.512 | 1.000 | 0.546 |
| phys5_pim | F1:-8.26e-19, F2:-9.65e-19 | -8.96e-19 | [-2.08e-18, 2.81e-19] | 0.508 | 1.000 | 0.546 |
| phys10_hits | F1:4.77e-19, F2:1.36e-18 | 9.20e-19 | [-7.26e-20, 1.88e-18] | 0.496 | 1.000 | 0.546 |
| phys10_blocks | F1:1.80e-19, F2:4.91e-19 | 3.35e-19 | [-7.04e-19, 1.40e-18] | 0.514 | 1.000 | 0.546 |
| phys10_shifts | F1:-1.07e-18, F2:-1.69e-19 | -6.20e-19 | [-1.75e-18, 4.94e-19] | 0.530 | 0.960 | 0.546 |
| phys10_pim | F1:5.39e-19, F2:1.15e-18 | 8.47e-19 | [-1.68e-19, 1.90e-18] | 0.512 | 0.853 | 0.546 |
| micro_book_depth | F2:9.41e-19 | 9.41e-19 | [-2.14e-19, 2.24e-18] | 0.482 | 0.771 | 0.546 |
| micro_fair_disp | F2:1.12e-19 | 1.12e-19 | [-1.05e-18, 1.32e-18] | 0.508 | 0.706 | 0.546 |
| team_games | F1:3.62e-19, F2:3.29e-19 | 3.45e-19 | [-6.00e-19, 1.40e-18] | 0.532 | 0.663 | 0.546 |
| team_wins | F1:-9.89e-19, F2:-2.31e-19 | -6.10e-19 | [-1.65e-18, 5.04e-19] | 0.518 | 0.612 | 0.546 |
| team_clinch | F1:-1.19e-18, F2:-8.68e-19 | -1.03e-18 | [-2.02e-18, 6.53e-20] | 0.458 | 0.570 | 0.546 |
| n_prior | F1:1.10e-19, F2:1.21e-18 | 6.61e-19 | [-3.48e-19, 1.61e-18] | 0.530 | 0.546 | 0.546 |

All deltas are at the noise floor (|delta| < 1e-18; base delta ~ -1e-19). No candidate has p < 0.55.

## 4. Gate evaluation

- n = 12256 (>= 50: True)
- distinct ET dates in OOS predictions = 188 (>= 15: True)
- BH q <= 0.05: False; Holm q <= 0.05: False
- Fee-adjusted ROI gate: not evaluated as executable bets (historical real-vig rows only; no Kalshi executable asks for NHL in this dataset).
- Model beats B1_market_close / Kalshi mid on Brier/log-loss: not applicable (no fit beats base in OOS).

## 5. Artifacts

- Script: `research/freebuff_runs/fbq1015_feat_nhl_mlb_physicality_motivation_quotes.py`
- Metrics: `research/freebuff_runs/fbq1015_feat_nhl_mlb_physicality_motivation_quotes.json`
- Report: `research/freebuff_runs/fbq1015_feat_nhl_mlb_physicality_motivation_quotes.md`
- OOS predictions: `research/freebuff_runs/fbq1015_feat_nhl_mlb_physicality_motivation_quotes_preds.csv`
- Intermediate panel: `research/freebuff_runs/fbq1015_work/nhl_panel.parquet`

## 6. Next branches

1. Obtain a full executable Kalshi NHL prop ask/outcome panel (real Kalshi asks, spread <= 0.05) so the fee-adjusted ROI gate can be evaluated.
2. MLB prop legs (schedule + mlb_pitcher_game exist; pricing legs missing) to test pitcher fatigue / doubleheader second-game features.
3. Add generic season-phase bins as candidates (game-position based) to test the primary hypothesis against the generic alternative on the same folds.

OOS metric: walk-forward delta Brier ~1e-19 (all candidates at noise floor; no candidate improvement)
95% CI: base [-1.24e-18, 9.73e-19]
n: 12256
verdict: NO EDGE
artifact paths: research/freebuff_runs/fbq1015_feat_nhl_mlb_physicality_motivation_quotes.py, .json, .md, _preds.csv; work panel: research/freebuff_runs/fbq1015_work/nhl_panel.parquet
