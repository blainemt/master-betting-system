# Exp 324 — Preregistered Specification (Hash-Locked Before Running)

- **Experiment:** Exp 324 (claimed via `claim_exp.py`)
- **Date:** 2026-12-23
- **Topic:** NFL Outdoor High-Wind (`>= 15 mph`) & Freezing-Cold (`<= 32°F`) Right-Tail Truncation, Variance Compression & Dome-Visitor Asymmetry: Multi-Season Walk-Forward OOS (1999–2026) & Real Kalshi `KXNFLTOTAL` / `KXNFLSPREAD` Calibration
- **Paper-Only:** Strictly offline analysis. Zero live bets, zero Kalshi orders/RFQs, zero DB writes.

## 1. Hypothesis (First-Principles Physics + Alt-Line Ladder Structure)
In outdoor NFL games with high wind (`>= 15 mph`) or freezing cold (`<= 32°F`), downfield passing efficiency and long field-goal conversion rates degrade non-linearly. Even if the closing main-line total (`total_line`) adjusts partially for weather, two structural effects may remain:
1. **Mean under-adjustment:** Closing totals may still be too high in high-wind / freezing-cold games (`total_resid = total - total_line < 0`).
2. **Right-tail truncation & variance compression (ladder quirk):** High wind suppresses explosive plays and 50+ yard field goals, compressing scoring variance and truncating the upper tail of total points. A smooth alt-line ladder (`KXNFLTOTAL`) calibrated to normal outdoor variance will systematically underprice 80%–85% alt-UNDER (`NO`) rungs and overprice 80% alt-OVER (`YES`) rungs.
3. **Dome-visitor asymmetry:** Teams whose home stadium is indoor (`dome`/`closed`) traveling outdoors into harsh weather (`temp <= 35°F` or `wind >= 15 mph`) may underperform the closing spread against outdoor home teams.

## 2. Data Sources (Read-Only)
- `data/raw/nfl_games.csv`: Completed NFL games (1999–2026) with non-null `home_score`, `away_score`, `total_line`, `spread_line`, `roof`.
- `data/snapshots.db` (`kalshi_ladder_snapshot`): Real Kalshi `KXNFLTOTAL` (703 rows) and `KXNFLSPREAD` (999 rows) quotes to measure empirical bid-ask half-spreads by probability band, combined with exact Kalshi quadratic fees (taker `0.07 * P * (1 - P)`, maker `0.0175 * P * (1 - P)`, rounded up to the centicent per Scout #384).

## 3. Regimes & Controls (Zero Leakage)
Outdoor games are defined as `roof in {'outdoors', 'open'}`.
- `HIGH_WIND`: Outdoor, `wind >= 15` mph.
- `EXTREME_WIND`: Outdoor, `wind >= 18` mph.
- `FREEZING_COLD`: Outdoor, `temp <= 32°F`.
- `WIND_OR_COLD`: Outdoor, `wind >= 15` mph OR `temp <= 32°F`.
- `DOME_VISITOR_HARSH`: Outdoor game (`temp <= 35°F` or `wind >= 15` mph) where the away team's home roof in prior/same-season home games (`<= season`) is `dome` or `closed`, and the home team is outdoor.
- Controls:
  - `MILD_WIND_CTRL`: Outdoor, `10 <= wind < 15` mph (dose-response / threshold check).
  - `CALM_OUTDOOR_CTRL`: Outdoor, `wind <= 5` mph AND `temp >= 55°F`.
  - `INDOOR_CTRL`: `roof in {'dome', 'closed'}`.

## 4. Walk-Forward OOS Protocol
- **OOS Window:** `2016–2026` (11 seasons). For each OOS season `s`, empirical baseline quantiles (`q20`, `q80`, `q85`) and baseline SD of `total_resid = total - total_line` are fit strictly on prior seasons `< s` (`1999..s-1`, all completed games with closing totals).
- Alt-line strikes are placed at `K_80U = total_line + q80_train` (80% alt-UNDER `NO` rung), `K_85U = total_line + q85_train` (85% alt-UNDER `NO` rung), and `K_80O = total_line + q20_train` (80% alt-OVER `YES` rung). Ties (pushes) are excluded from binary hit/ROI calculations (matching half-point Kalshi strikes).
- Exact closing-vig main-line ROI uses `under_odds` / `home_spread_odds` when present (fallback `-110` only if missing, flagged in output).
- **Inference:** `(season, week)`-clustered bootstrap (`B = 4,000`, fixed seed `324`), two-sided p-values, Benjamini-Hochberg FDR (`q < 0.05`), and Holm-Bonferroni (`p_holm < 0.05`) across all 18 formal cells. YES and NO legs are NEVER pooled.

## 5. 18 Pre-Registered Formal Cells (`N_cells = 18`)
- `C01`: `HIGH_WIND` (2016–2026) mean `total_resid` (`H1: < 0`)
- `C02`: `HIGH_WIND` (2016–2026) exact-vig main-line UNDER ROI (`H1: > 0`)
- `C03`: `EXTREME_WIND` (`>=18 mph`, 2016–2026) mean `total_resid` (`H1: < 0`)
- `C04`: `EXTREME_WIND` (2016–2026) exact-vig main-line UNDER ROI (`H1: > 0`)
- `C05`: `FREEZING_COLD` (`<=32°F`, 2016–2026) mean `total_resid` (`H1: < 0`)
- `C06`: `FREEZING_COLD` (2016–2026) exact-vig main-line UNDER ROI (`H1: > 0`)
- `C07`: `HIGH_WIND` vs `CALM_OUTDOOR_CTRL` SD difference `sd(HIGH_WIND) - sd(CALM)` (`H1: < 0`)
- `C08`: `HIGH_WIND` 80%-band alt-UNDER (`NO`) hit excess `hit - p_fair` (`H1: > 0`)
- `C09`: `HIGH_WIND` 80%-band alt-UNDER (`NO`) Kalshi taker ROI (`H1: > 0`)
- `C10`: `HIGH_WIND` 80%-band alt-UNDER (`NO`) Kalshi maker ROI at fair-mid (`H1: > 0`, adverse-selection caveat)
- `C11`: `HIGH_WIND` 85%-band alt-UNDER (`NO`) hit excess `hit - p_fair` (`H1: > 0`)
- `C12`: `HIGH_WIND` 80%-band alt-OVER (`YES`) veto check `hit - p_fair` (`H1: < 0`)
- `C13`: `EXTREME_WIND` 80%-band alt-UNDER (`NO`) Kalshi taker ROI (`H1: > 0`)
- `C14`: `FREEZING_COLD` 80%-band alt-UNDER (`NO`) hit excess `hit - p_fair` (`H1: > 0`)
- `C15`: `DOME_VISITOR_HARSH` home ATS residual `(home_score - away_score) - spread_line` (`H1: > 0`)
- `C16`: `DOME_VISITOR_HARSH` exact-vig fade-dome (home ATS) ROI (`H1: > 0`)
- `C17`: `MILD_WIND_CTRL` (`10–14 mph`, 2016–2026) mean `total_resid` (falsification, `H0: = 0`)
- `C18`: Strictly held-out 2026 `WIND_OR_COLD` 80%-band alt-UNDER (`NO`) hit excess (`H1: > 0`)

## 6. Pass / Kill Rules
- **Taker Edge Pass:** At least one executable taker ROI cell (`C02/C04/C06/C09/C13/C16`) clears `BH q < 0.05`, `Holm p < 0.05`, clustered 95% CI `> 0`, and stays positive in 2021–2026.
- **Veto Pass:** `C12` clears `BH q < 0.05` with clustered 95% CI `< 0`.
- **Otherwise:** `NO_EDGE` (or descriptive lead only; 0 live wiring).
