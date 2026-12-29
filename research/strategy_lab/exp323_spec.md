# Exp 323 Pre-Registered Spec: NCAAB Post-OT & Back-to-Back (1-Day Rest) Fatigue — Multi-Season Walk-Forward OOS Spread/Total Residuals, H2 Collapse-Tail Asymmetry & Real Kalshi KXNCAAMBSPREAD/KXNCAAMBTOTAL Ladder Calibration

- **Locked at:** 6:42 PM PST on 2026-12-23
- **Owner:** routine-2026-12-23-1800
- **Paper-only:** Read-only analysis on local historical parquets and Kalshi recorder logs. Zero live orders, zero DB writes.

## 1. First-Principles Hypothesis (Cross-Sport Extrapolation + Structural Ladder Asymmetry)
Following Scout #397 / Exp 319 (NBA post-OT fatigue), we test the cross-sport extrapolation to **NCAA Men's Basketball (NCAAB)** across 4 closing-line seasons (2024-2027, with 2023 schedule/box scores available for non-line mechanism checks). Unlike the NBA, NCAAB features 360+ teams, shallower 6-8 man rotations, thinner betting limits, and multi-team events (MTEs) / conference tournaments that force true **back-to-back (1-day rest)** games and **short-rest post-OT (<=3 days rest)** turnarounds.

We test two structural hypotheses:
1. **Unilateral Fatigue Spread Drag (`OT_UNILAT`, `B2B_UNILAT`):** A team playing on 1-day rest (against an opponent with >=2 days rest) or coming off an OT game (`periods > 2`) on <=3 days rest (against a non-OT opponent) underperforms the closing spread and exhibits a **2nd-half (H2) collapse tail**, making opponent alt-spread YES / fatigued-team alt-spread NO rungs underpriced.
2. **Bilateral/Unilateral Fatigue Total Drag (`BOTH_B2B`, `ANY_OT_SHORT_TOTAL`):** When BOTH teams play on 1-day rest (MTE/tournament Day 2-3, where spread fatigue cancels) or at least one team is on short-rest post-OT, tired legs and slower tempo drag actual game totals below the closing total, making main-line UNDER and Kalshi `KXNCAAMBTOTAL` NO (alt-UNDER) rungs underpriced.

## 2. Data Sources & Leakage Guards
- `data/cbb/games.parquet`: completed games (`final == True`, non-null `home_score`/`away_score`, `periods >= 2`). Chronological per-team schedule features (`rest_days`, `prev_ot`, `prev_won`, `prev_margin`, `prev_close_reg`) computed strictly from prior games within the same season before merging closing lines.
- `data/cbb/closing_lines.parquet`: seasons 2024-2027 (`home_spread`, `away_spread`, `home_spread_odds`, `away_spread_odds`, `total`, `over_odds`, `under_odds`). Exact closing American odds used for main-line ROI (fallback `-110` only if null, count explicitly reported).
- Real Kalshi CBB recorder (`exp265_cbb_ml_resid.REC`): `KXNCAAMBSPREAD` and `KXNCAAMBTOTAL` pre-tip quotes (`0 < lead <= 3h`, `0 < yb < ya < 1`), joined to `games.parquet` by `game_id`. Settled strictly from finalized box scores (never `leg_grades`). Exact Kalshi taker fee: `ceil(0.07 * p * (1 - p) * 100) / 100`.
- Side-specific cells: YES and NO legs are NEVER pooled.

## 3. Arm Definitions
- `OT_UNILAT`: Exactly one team has `prev_ot == True` (`prev_periods > 2`) and `rest_days <= 3`; opponent does not. Target: rested opponent.
- `OT_UNILAT_WON`: Subset of `OT_UNILAT` where the fatigued team WON its previous OT game (direct port of Scout #397).
- `B2B_UNILAT`: Exactly one team has `rest_days == 1`; opponent has `rest_days >= 2`. Target: rested opponent.
- `BOTH_B2B`: Both teams have `rest_days == 1`. Target: Game Total UNDER.
- `ANY_OT_SHORT_TOTAL`: At least one team has `prev_ot == True` and `rest_days <= 3`. Target: Game Total UNDER.
- `CLOSE_REG_CTRL` (Falsification): Exactly one team had `prev_periods == 2` (regulation), `abs(prev_margin) <= 3`, and `rest_days <= 3`; opponent did not (and neither is `OT_UNILAT`). Target: opponent.

## 4. Formal Pre-Registered Cell Grid (18 Cells)
All CIs are **game-day clustered** 95% bootstrap CIs (`B = 4,000`, `seed = 20261223`). Multiplicity controlled via **BH FDR (`q`)** and **Holm-Bonferroni (`p_holm`)** across all 18 cells.
- `C01`: `OT_UNILAT` Opponent ATS residual (pts), 2024-2027.
- `C02`: `OT_UNILAT` Opponent main-line ATS ROI (exact closing vig), 2024-2027.
- `C03`: `OT_UNILAT_WON` Opponent ATS residual (pts), 2024-2027.
- `C04`: `B2B_UNILAT` Opponent ATS residual (pts), 2024-2027.
- `C05`: `B2B_UNILAT` Opponent main-line ATS ROI (exact closing vig), 2024-2027.
- `C06`: `BOTH_B2B` Total residual (`actual - close`, pts; H1: `< 0`), 2024-2027.
- `C07`: `BOTH_B2B` Total UNDER main-line ROI (exact closing vig), 2024-2027.
- `C08`: `ANY_OT_SHORT_TOTAL` Total residual (pts; H1: `< 0`), 2024-2027.
- `C09`: `ANY_OT_SHORT_TOTAL` Total UNDER main-line ROI (exact closing vig), 2024-2027.
- `C10`: `CLOSE_REG_CTRL` (Falsification) Opponent ATS residual (pts), 2024-2027.
- `C11`: `B2B_UNILAT` H2-minus-H1 opponent margin differential vs non-B2B baseline (pts; mechanism check).
- `C12`: `B2B_UNILAT` Walk-forward OOS (2025-2027) synthetic alt-spread cushion at expanding-window `p_base = 0.85` (hit rate minus `0.85`, pp; SYNTHETIC PROXY).
- `C13`: `BOTH_B2B` Walk-forward OOS (2025-2027) synthetic alt-total UNDER at expanding-window `p_base = 0.85` (hit rate minus `0.85`, pp; SYNTHETIC PROXY).
- `C14`: Strictly held-out 2026-27 (`season == 2027`) `B2B_UNILAT` Opponent ATS residual (pts).
- `C15`: Strictly held-out 2026-27 (`season == 2027`) `BOTH_B2B` Total residual (pts; H1: `< 0`).
- `C16`: Real Kalshi `KXNCAAMBSPREAD` **YES** legs backing rested opponent in `B2B_UNILAT` or `OT_UNILAT` games (exact taker ROI).
- `C17`: Real Kalshi `KXNCAAMBSPREAD` **NO** legs fading fatigued team in `B2B_UNILAT` or `OT_UNILAT` games (exact taker ROI).
- `C18`: Real Kalshi `KXNCAAMBTOTAL` **NO** (Alt-UNDER) legs in `BOTH_B2B` or `ANY_OT_SHORT_TOTAL` games (exact taker ROI).

## 5. Promotion & Spec-Curve Rules
- **Promote** only if an exact-vig or real-Kalshi walk-forward OOS ROI cell clears `BH q < 0.05`, game-day-clustered 95% CI `> 0`, holds sign in strictly held-out 2027, passes falsification, and passes the V-308a locked spec curve (`>=75%` share sign and `>=25%` clear 0 across rest/line/season perturbations).
- If a primary residual clears 0 in-sample, automatically run a 16-spec V-308a sensitivity curve (varying rest thresholds, neutral-site vs home/away, conference vs non-conf, and season splits).
