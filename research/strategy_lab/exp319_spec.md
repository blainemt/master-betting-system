# Exp 319 — NBA Post-OT & Won-OT Fatigue: Multi-Season Walk-Forward OOS Alt-Spread Ladder, 80%-Band Veto, Close-Win Control & Kalshi KXNBASPREAD Calibration (Scout #397)

- **Claimed:** Exp 319 (via `claim_exp.py`, owner `routine-2026-12-23-1600`)
- **Paper-only offline test:** Zero live bets, zero Kalshi orders/RFQs, read-only data inputs.
- **Inputs (read-only):**
  - `data/nba_factors/team_games.pkl` (2023-24, 2024-25, 2025-26 NBA team-games: dates, periods, rest_days, prev_ot, margins)
  - `research/web_scout/scout396_espn_nba_hist_odds.json` (ESPN core API closing spreads, DraftKings else ESPN BET)
  - `data/raw/nba_v2/summary/*.json` (2026-27 completed games Oct 20 – Dec 22, 2026, ESPN pickcenter DK spread/total)
  - `data/snapshots.db` (`kalshi_ladder_snapshot`, `series='KXNBASPREAD'` empirical bid-ask spread calibration)

## Motivation & Strongest Counterarguments
Scout #397 (`scout-2026-12-23-397`) reported a pooled 2023–26 NBA post-OT ATS residual of `-1.58 pts` (`n=337`), concentrated in teams that **won** their previous game in OT (`-3.47 pts`, `se=1.05`, `n=169`) vs lost in OT (`+0.33 pts`, `n=168`).
Strongest counterarguments tested here:
1. `won_prev_ot` was a post-hoc split in Scout #397 — it may fail season-by-season walk-forward stability.
2. It may simply be generic close-win regression / letdown rather than OT-specific fatigue — tested via the `won_non_ot_close` (previous game non-OT win by 1–5 pts) falsification control.
3. Even a real 2–3 pt ATS drag may not clear Kalshi's empirical `KXNBASPREAD` half-spread + quadratic taker fee (`0.07 * p * (1 - p)`), and 2023–26 + Oct–Dec 22 2026-27 were already inspected by Scout #397, so no cell can be promoted live without a post-Dec-23 prospective holdout.

## Walk-Forward Protocol & Pricing
- **Exposures:** Single-sided post-OT team-games where `team` had `prev_ot == 1` and `opponent` had `prev_ot == 0` (excludes both-OT games to prevent symmetric double-counting).
- **Expanding-Window Walk-Forward OOS Seasons:** `2024-25`, `2025-26`, `2026-27` (using `2023-24` as the initial calibration window for baseline non-OT ATS-residual SD `sigma_S`). All 4 seasons (`2023-24..2026-27`) are also printed per-season as stability diagnostics.
- **Alt-Spread Fair-Mid & Kalshi Taker Calibration:**
  - Baseline fair-mid `p_mid` for alt-spread rung `delta` (points relative to closing spread) is `Phi(delta / sigma_{<S})`, where `sigma_{<S}` is fit strictly on non-OT games in seasons `< S`.
  - **Maker (0% fee):** synthetic entry at `p_mid` (upper bound; not real Kalshi fills).
  - **Taker:** entry at `min(0.99, p_mid + half_spread_band)` plus Kalshi quadratic fee `0.07 * p_ask * (1 - p_ask)`, where `half_spread_band` is measured empirically from `data/snapshots.db` `KXNBASPREAD` snapshots in the corresponding price band.
- **Inference:** Game-clustered bootstrap (`B=2,000`, seed `319`) for 95% CIs and two-sided bootstrap p-values; Benjamini-Hochberg FDR (`q`) and Holm-Bonferroni (`p_holm`) across all **18 formal cells**. YES and NO legs are never pooled.

## 18 Formal Cells
1. `C01`: Walk-forward OOS (`2024-25..2026-27`) `any_prev_ot` vs non-OT mean ATS residual (pts).
2. `C02`: Walk-forward OOS `won_prev_ot` vs non-OT mean ATS residual (pts).
3. `C03`: Walk-forward OOS `lost_prev_ot` vs non-OT mean ATS residual (pts) [control].
4. `C04`: Walk-forward OOS `won_prev_ot` minus `won_non_ot_close` (non-OT win by 1–5 pts) ATS residual (pts) [falsification control].
5. `C05`: Walk-forward OOS Fade `won_prev_ot` at `-110` main-line ATS ROI (%).
6. `C06`: Walk-forward OOS Fade `any_prev_ot` at `-110` main-line ATS ROI (%).
7. `C07`: **VETO** — Walk-forward OOS `won_prev_ot` 80%-band alt-spread YES (`ats_resid > -10.5`) hit-rate delta (pp) vs non-OT baseline.
8. `C08`: **VETO** — Walk-forward OOS `won_prev_ot` ~70%-band alt-spread YES (`ats_resid > -6.5`) hit-rate delta (pp) vs non-OT baseline.
9. `C09`: Walk-forward OOS Fade `won_prev_ot` 80%-band opponent alt-spread YES (`opp_ats_resid > -10.5`) — synthetic fair-mid 0% maker ROI (%).
10. `C10`: Walk-forward OOS Fade `won_prev_ot` 80%-band opponent alt-spread YES (`opp_ats_resid > -10.5`) — Kalshi taker ROI (%).
11. `C11`: Walk-forward OOS Fade `won_prev_ot` main-line opponent YES (`opp_ats_resid > 0`) — synthetic fair-mid 0% maker ROI (%).
12. `C12`: Walk-forward OOS Fade `won_prev_ot` main-line opponent YES (`opp_ats_resid > 0`) — Kalshi taker ROI (%).
13. `C13`: Walk-forward OOS Fade `won_prev_ot` aggressive alt-spread opponent YES (`opp_ats_resid > 3.5`) — synthetic fair-mid 0% maker ROI (%).
14. `C14`: Walk-forward OOS Fade `won_prev_ot` aggressive alt-spread opponent YES (`opp_ats_resid > 3.5`) — Kalshi taker ROI (%).
15. `C15`: Walk-forward OOS Fade `won_prev_ot` with `rest <= 1` (B2B or 1-day rest) — main-line Kalshi taker ROI (%).
16. `C16`: Walk-forward OOS Fade `won_prev_ot` when **favorite** (`team_spread < 0`) — main-line Kalshi taker ROI (%).
17. `C17`: 2026-27 slice (Oct 20 – Dec 22) `won_prev_ot` vs non-OT mean ATS residual (pts).
18. `C18`: 2026-27 slice (Oct 20 – Dec 22) `won_prev_ot` 80%-band alt-spread YES (`ats_resid > -10.5`) hit-rate delta (pp) vs non-OT baseline.

## Decision & Promotion Gates
- **No live promotion today** (Scout #397 already inspected 2023–26 & Oct–Dec 22 2026-27).
- **VETO CANDIDATE (prospective holdout):** `C07` or `C08` has clustered 95% CI strictly `< 0`, BH `q < 0.05`, negative sign in `>= 3/4` seasons, AND `C04` (vs close-win control) CI `< 0`.
- **BET-CONSTRUCTION LEAD (prospective real-ask holdout):** any taker cell (`C10, C12, C14, C15, C16`) has clustered 95% CI strictly `> 0`, BH `q < 0.05`, and positive ROI in `>= 2/3` OOS seasons.
- **NO EDGE / KILL:** otherwise.
