# PREREG: Market-Anchored Domain Factors (Sportsbook Closes 2024–2027 + Kalshi Asks Dec 2026)

Committed **before** writing or running `run_test.py`. Paper/research only. No live model changes, no bets.

## Motivation

All 8 full-game NCAAB domain factors (`coaching_pace`, `fatigue_rest`, `fatigue_travel`, `form_l3`, `coaching_blowout_rest_margin`, `coaching_blowout_rest_total`, `coaching_foul_tendency`, `matchup_three`) **FAIL** vs real pre-tip Kalshi asks when added to the frozen official model (Dec 22 re-score, 18 PT dates). However, `ask_gap_diagnosis/` (Dec 23 morning, `b782e42ab`) showed the official model itself trails the Kalshi ask by +0.0131 (winner), +0.0142 (spread), and +0.0058 (total) Brier, and gets ~0 weight once the market-implied mean is included.

Therefore, adding a factor onto the raw official model cannot tell us whether the factor contains **information the market misses**. This prereg tests the exact queue factors as **residuals conditional on the market anchor** — specifically checking whether `fatigue_rest` (whose sign vs the official model was *opposite* the hypothesis: `-0.320 [-0.591, -0.029]`), `coaching_pace` (`+0.382 [+0.115, +0.645]` vs official), hot streaks (`form_l3`), travel, blowout-rest, foul tendency, and 3PT matchup survive once conditioned on the market.

Scope separation: structural flags (`MAJ`, `NEU`, `D1x`, `min_games < 5`) are covered by `ask_gap_diagnosis/FIX_SPEC_FOR_MODEL_RESEARCHER.md` (Model Researcher `cos059`) and are intentionally NOT duplicated here.

## Frozen Data & Definitions

1. **Factor frame:** `research/ncaab/coaching_pace_look/factor_frame_form_travel.parquet` (25,020 rows, seasons 2024–2027), augmented with `fatigue_rest` computed identically to `research/ncaab/coaching_pace_look/score_factor_looks.py` via `fit_eval.rest_flags`:
   - `fatigue_rest = clip(home_rest_days, upper=30) - clip(away_rest_days, upper=30)`.
   - Verify exact reproduction vs `research/cbb_alt_coeffs_2026-11-30/factor_frame.parquet` (`rest_reproduction_bad == 0`).
2. **Multi-season proxy market (sportsbook closes):** `data/cbb/closing_lines.parquet` (19,180 games: 2024 = 5,445; 2025 = 5,763; 2026 = 5,748; 2027 = 2,224).
   - Market anchors: `mkt_margin = -home_spread`, `mkt_total = total`.
   - Market residuals (final games, `margin != 0` for margin tests): `e_mkt_M = actual_margin - mkt_margin`, `e_mkt_T = actual_total - mkt_total`.
   - Official-model comparison residuals on the **exact same games**: `e_off_M = actual_margin - mean_margin`, `e_off_T = actual_total - mean_total` (from `test_alt_coeffs.load_calibrated()`).
   - Sportsbook closes are a **proxy only** and can **never** pass a betting candidate.
3. **Real pre-tip Kalshi asks (development fold, already inspected):**
   - Contracts: `research/ncaab/ask_gap_diagnosis/fresh_contracts.parquet` (fresh `lag_min <= 60`, two-sided, `0 < ya < 1`, `0 < yb <= ya`, Dec 1–22, 2026, 18 PT dates).
   - Market anchor: `research/ncaab/ask_gap_diagnosis/game_market_implied.parquet` (`mkt_margin`, `mkt_total`, median ladder-implied mean from mid over >= 3 strikes in `(0.03, 0.97)`).
   - **No outcome leakage:** Anchor means use only pre-tip Kalshi mids; adjustment coefficients `(a, c)` are fit **strictly on 2024–2026 sportsbook closing-line residuals**.

## Primary Factor-Market Tests (9 total)

| # | Factor | Target / Market | Priors / Role |
|---|---|---|---|
| 1 | `coaching_pace` | total (`KXNCAAMBTOTAL`) | `+` (consistent positive vs official actuals) |
| 2 | `coaching_blowout_rest_total` | total (`KXNCAAMBTOTAL`) | exploratory (`+2.04` vs official Dec 22) |
| 3 | `coaching_foul_tendency` | total (`KXNCAAMBTOTAL`) | `+` |
| 4 | `matchup_three` | total (`KXNCAAMBTOTAL`) | exploratory |
| 5 | `form_l3` | total (`KXNCAAMBTOTAL`) | exploratory |
| 6 | `fatigue_rest` | margin (`KXNCAAMBSPREAD`) | sign-check (was `-0.320` vs official, opposite `+` hypothesis) |
| 7 | `fatigue_travel` | margin (`KXNCAAMBSPREAD`) | `-` (travel fatigue) |
| 8 | `form_l3` | margin (`KXNCAAMBSPREAD`) | `+` (hot streaks) |
| 9 | `coaching_blowout_rest_margin` | margin (`KXNCAAMBSPREAD`) | exploratory |

Secondary diagnostic: `fatigue_rest` on `KXNCAAMBGAME` (winner), plus one standardized joint OLS diagnostic (`e_mkt ~ 1 + all valid factors`) per target (margin, total) to check collinearity.

## Evaluation Protocol

### Part A — Expanding-season out-of-sample proxy folds (sportsbook closes)
- **F1:** fit `e_mkt = a + c * f` on 2024 -> evaluate on 2025.
- **F2:** fit on 2024–2025 -> evaluate on 2026.
- **F3:** fit on 2024–2026 -> evaluate on 2027 (final games with close).
- Report per-fold `c`, `dRMSE = RMSE(e_mkt - pred) - RMSE(e_mkt)`, pooled OOS `dRMSE`, pooled OOS residual slope, and **2024–2026 full fit** `c` with HC3 SE, 95% CI, `p`, and Benjamini-Hochberg FDR `q` across the 9 primary tests.
- Side-by-side comparison on the **same 2024–2026 games**: slope of `e_off` vs slope of `e_mkt` (and `e_mkt - e_off = official - market` slope) to measure **fraction of the factor already priced by the market**.

### Part B — Real pre-tip Kalshi asks (Dec 1–22, 2026; 18 PT dates)
- Baseline **`MKT`**: `gt_probability(mkt_mean, sd_official, strike, no_ties=is_spread)` (using exact Kalshi strike/side convention verified against `outcome`).
- Candidate **`MKT + f`**: `gt_probability(mkt_mean + a_24_26 + c_24_26 * f, sd_official, strike, no_ties=is_spread)`, where `(a_24_26, c_24_26)` come strictly from Part A's 2024–2026 sportsbook-close OLS.
- Also report **`MKT_RAW`** ablation (pure `c_24_26 * f` with `a = 0`, separating any 2024–2026 intercept shift from the factor slope itself).
- Metrics: `dBrier` and `dLL` for `(MKT + f) - MKT`, `(MKT + f) - ask`, and `MKT - ask`; plus descriptive executable fee-adjusted return `r = (y - a - 0.07 * a * (1 - a)) * 100` (cents per $1 contract) where `p_cand >= ask + fee`.
- Inference: game-clustered bootstrap (`B = 2,000`, seed `20261223`). Sign convention: **negative = candidate better**.

## Decision / Nomination Rule

Dec 1–22 is already inspected development data — **nothing here promotes a model or places a bet.** A factor is **NOMINATED** for Model Researcher's untouched forward holdout (`K3`, PT dates after prereg commit) only if:
1. **(Proxy consistency)** Pooled 2024–2026 `e_mkt` slope has BH `q < 0.10` **AND** same-sign OOS `dRMSE < 0` in at least 2 of 3 folds (F1, F2, F3) with pooled OOS `dRMSE < 0`; **OR**
2. **(Kalshi anchor lift)** On Dec 1–22 real Kalshi asks, `(MKT + f) - MKT` 95% CI is strictly `< 0` on both Brier and log-loss **AND** `(MKT + f) - ask` 95% CI upper bound is `< 0`.

Otherwise verdict is **KILL as standalone market-residual feature** (report confidence honestly: high if both proxy and Kalshi CIs tightly bracket 0, medium if noisy/wide).
