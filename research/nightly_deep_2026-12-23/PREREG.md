# Preregistration — Nightly Deep Experiment (2026-12-23 PT)

## Backlog Item
- **ID:** P6 (`B-FORM-01`, `B-FORM-02`, `X-15`) from `research/codex_buckwild_2026-11-17/BLAINE_IDEA_BACKLOG.md`
- **Factor:** NBA Recent Form Decomposition — **Confirmed Role/Minutes Expansion Slope** vs **Same-Role Efficiency Hot-Streak Slope** (two-sided, multi-half-life EWMAs).

## Hypothesis (Two-Sided, Preregistered Before Scoring)
Naive "recent form" mixes two distinct mechanisms:
1. **Role / Minutes Slope (`min_slope`):** `EWM(min, halflife=3) - EWM(min, halflife=15)` computed strictly from a player's **prior** games (lag >= 1, zero same-game leakage). A sustained minutes/role jump reflects an opportunity shift that prop lines may lag in pricing.
2. **Same-Role Efficiency Slope (`eff_slope`):** `EWM(stat_per_min, halflife=3) - EWM(stat_per_min, halflife=15)` (for PTS, REB, AST, 3PM per minute, strictly lagged >= 1 game, minimum prior games >= 5). A per-minute scoring/shooting surge at constant minutes reflects variance/hot-hand noise that retail-influenced markets may overprice (mean reversion).
3. **Interaction (`min_slope x eff_slope` & pure-regime flags):** Testing whether (a) confirmed role expansion (`min_slope > 0`) outperforms and (b) pure efficiency hot streaks (`eff_slope > 0` with flat/falling minutes) mean-revert relative to market prices.

## Datasets & Strict Walk-Forward OOS Design
1. **Primary Multi-Season Walk-Forward Panel (Historical Bookmaker Consensus):**
   - Source: `research/freebuff_runs/fs_nba_base.parquet` (read-only; 73,943 player-prop rows across 2023-24, 2024-25, 2025-26; 4 markets: points, rebounds, assists, threes).
   - Strictly chronological expanding-window season folds:
     - **Fold 1:** Train `2023-24` -> Test `2024-25`
     - **Fold 2:** Train `2023-24 + 2024-25` -> Test `2025-26`
   - Baseline model: Market-calibrated logistic regression on `logit(nv_over)` (plus market fixed effects) fit ONLY on training fold.
   - Challenger model: Baseline + strictly lagged `min_slope` + `eff_slope` (+ preregistered interaction) fit ONLY on training fold (with L2 regularization).
   - All features computed strictly from games with `date_et < current_game_date` (verified by automated leakage assertion).

2. **Secondary Zero-Refit Real-Kalshi-Ask Forward Evaluation (Dec 2026):**
   - Source: `research/forward_tracker/log.jsonl` + `research/forward_tracker/results.jsonl` (read-only, deduped to last pre-tip snapshot per ticker-side, Dec 3–22, 2026 NBA props, `n=11,639`, 89 games), joined to strictly prior 2026-27 NBA player box scores on disk (if available on disk without network/Firecrawl; otherwise documented transparently).
   - Zero refit: apply frozen Fold 2 challenger coefficients directly to Dec 2026 real Kalshi asks & mids, scoring exact Kalshi ceil-fee ROI (`ceil(0.07*ask*(1-ask)*100)/100`).

## Metrics, Uncertainty, and Promotion Gate
- **Metrics:** Out-of-sample ΔLog-Loss and ΔBrier vs calibrated market baseline (and vs raw market/ask & mid), plus executable ROI (Kalshi ceil fee on real asks; best-book / consensus proxy on historical).
- **Inference:** 2,000-draw game-clustered AND date-clustered bootstrap 95% CIs + two-sided clustered permutation/bootstrap p-values + Benjamini-Hochberg / Holm multiplicity control across all tested markets/folds.
- **Promotion Gate:** Promote ONLY if:
  1. Both historical walk-forward folds show statistically significant OOS ΔLog-Loss < 0 and ΔBrier < 0 (95% game- & date-clustered CI strictly < 0, Holm p <= 0.05), AND
  2. Zero-refit Dec 2026 real-Kalshi-ask evaluation shows ΔLog-Loss < 0, ΔBrier < 0, and positive ROI at executable ask with 95% CI > 0.
  3. Otherwise: **NO PROMOTION** (verdict = `REJECTED / NO EDGE`, `INCONCLUSIVE`, or `PREREGISTERED_FORWARD_ONLY` if historical signal exists without real-ask proof).
