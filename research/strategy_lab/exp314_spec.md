# Exp 314 — Pre-Registered Specification (Hash-Locked)

- **Experiment:** Exp 314
- **Owner:** routine-2026-12-23-1356
- **Date:** 2026-12-23 (paper-only offline backtest; no live orders/RFQs)
- **Title:** NFL Primetime (SNF/MNF) High-Total (>=44) Game-Total & Team-Total Under Walk-Forward OOS + Kalshi Maker/Taker Execution (Scout #386/#387/#384)

## 1. Hypothesis & Strongest Counterargument
- **Hypothesis (Scout #386, #387, #384):** Since 2016, NFL Sunday Night (SNF) and Monday Night (MNF) games with closing total >= 44 have scored materially under the closing total, with both teams falling short of their implied team totals. If this persists out-of-sample, it creates (a) a positive-EV main-line / alt-total Under construction and a veto on 80%-band alt-total Overs in SNF/MNF >= 44 games, and (b) a zero-maker-fee Kalshi `KXNFLTEAMTOTAL` Under / both-team-under construction.
- **Strongest Counterargument:** Scout #386 itself noted that 2006–2015 showed no effect (+0.41 pts). Splitting by post-2016 era AND by `total_line >= 44` AND by SNF/MNF (excluding TNF) has high researcher degrees of freedom; the effect could be a regime-mined artifact of 2016–2025 that vanishes in strict expanding-window walk-forward OOS (2021–2026) and/or fails to clear closing vig and Kalshi maker/taker execution costs (bid-ask spread + fees + adverse selection).

## 2. Data & Strict Chronological Splits (Zero Leakage)
- **Primary dataset:** `data/raw/nfl_games.csv` (completed games with non-null `total_line`, `spread_line`, `home_score`, `away_score`, seasons 1999–2026).
- **Kalshi quote calibration:** `data/snapshots.db` (`kalshi_ladder_snapshot`, `KXNFLTOTAL%`) for empirical pre-tip bid-ask half-spreads; exact Kalshi quadratic fee formulas per Scout #384 (`KXNFLTOTAL` maker `0.0175*p*(1-p)`, taker `0.07*p*(1-p)`; `KXNFLTEAMTOTAL` maker `0.00`, taker `0.07*p*(1-p)`, centicent rounded).
- **Splits:**
  - **Pre-era falsification:** 1999–2015
  - **IS calibration:** 2016–2020
  - **Primary Walk-Forward OOS:** 2021–2026 (6 seasons). For each OOS season `S in 2021..2026`, empirical non-primetime total-residual and team-total-residual PMFs are fit strictly on seasons `2016..(S-1)` (expanding window).
  - **Strictly held-out 2026 sub-OOS:** 2026 season only (reported separately as prospective check).

## 3. Exact Definitions
- `is_night = (gametime >= "19:30")` (ET)
- `SNF/MNF = (weekday in {"Sunday", "Monday"}) & is_night`
- `TNF = (weekday == "Thursday") & is_night` (negative control)
- `Day = ~is_night` (baseline control)
- `total_resid = (home_score + away_score) - total_line`
- `home_implied = (total_line + spread_line) / 2`, `away_implied = (total_line - spread_line) / 2` (verified `corr(spread_line, home_score - away_score) = +0.4274`).
- `fav_implied = (total_line + abs(spread_line)) / 2`, `dog_implied = (total_line - abs(spread_line)) / 2`.
- `outdoor = roof in {"outdoors", "open"}`; `indoor = roof in {"dome", "closed"}`.
- Closing Under ROI uses exact `under_odds` (push = 0 profit, stake returned; fallback -110 only if missing).
- YES and NO sides are never pooled; every cell is strictly single-side.

## 4. Formal OOS Test Family (m = 20 cells, BH + Holm corrected)
1. `C01_MAIN_UNDER_SNF_MNF_ALL` — 2021–2026 OOS closing Under ROI (exact `under_odds`), all SNF/MNF.
2. `C02_MAIN_UNDER_SNF_MNF_GE44` — 2021–2026 OOS closing Under ROI, SNF/MNF `total_line >= 44`.
3. `C03_MAIN_UNDER_SNF_MNF_LT44` — 2021–2026 OOS closing Under ROI, SNF/MNF `total_line < 44` (contrast).
4. `C04_RESID_DIFF_GE44_VS_DAY` — 2021–2026 OOS `mean(total_resid | SNF/MNF >=44) - mean(total_resid | Day >=44)` (pts).
5. `C05_MAIN_UNDER_TNF_GE44_CTRL` — 2021–2026 OOS closing Under ROI, TNF `total_line >= 44` (negative control).
6. `C06_MAIN_UNDER_GE44_OUTDOOR` — 2021–2026 OOS closing Under ROI, SNF/MNF `>=44` outdoor.
7. `C07_MAIN_UNDER_GE44_INDOOR` — 2021–2026 OOS closing Under ROI, SNF/MNF `>=44` indoor.
8. `C08_ALT_OVER_M105_VETO_DIFF` — 2021–2026 OOS 80%-band Alt-Over (`total > line - 10.5`) hit-rate diff `SNF/MNF >=44 minus Day >=44`.
9. `C09_ALT_OVER_M75_VETO_DIFF` — 2021–2026 OOS Alt-Over (`total > line - 7.5`) hit-rate diff `SNF/MNF >=44 minus Day >=44`.
10. `C10_ALT_UNDER_P75_MAKER_ROI` — 2021–2026 OOS SNF/MNF `>=44` Alt-Under (`total < line + 7.5`) ROI at expanding-window empirical fair-mid + Kalshi maker fee (`0.0175*p*(1-p)`).
11. `C11_ALT_UNDER_P105_MAKER_ROI` — 2021–2026 OOS SNF/MNF `>=44` Alt-Under (`total < line + 10.5`, ~80% band) ROI at expanding-window fair-mid + Kalshi maker fee.
12. `C12_ALT_UNDER_P75_TAKER_ROI` — 2021–2026 OOS SNF/MNF `>=44` Alt-Under (`total < line + 7.5`) ROI at Kalshi taker (fair-mid + empirical `snapshots.db` half-spread + `0.07*p*(1-p)`).
13. `C13_ALT_UNDER_P105_TAKER_ROI` — 2021–2026 OOS SNF/MNF `>=44` Alt-Under (`total < line + 10.5`) ROI at Kalshi taker.
14. `C14_TT_FAV_UNDER_MAKER_ROI` — 2021–2026 OOS SNF/MNF `>=44` Favorite Implied Team-Total Under (`fav_score < fav_implied`) ROI at expanding-window fair-mid, 0% Kalshi `KXNFLTEAMTOTAL` maker fee.
15. `C15_TT_DOG_UNDER_MAKER_ROI` — 2021–2026 OOS SNF/MNF `>=44` Underdog Implied Team-Total Under (`dog_score < dog_implied`) ROI at expanding-window fair-mid, 0% maker fee.
16. `C16_TT_BOTH_UNDER_PARLAY_MAKER_ROI` — 2021–2026 OOS SNF/MNF `>=44` Both-Teams Under implied team total (`fav < fav_imp & dog < dog_imp`) ROI at independent-product fair-mid, 0% maker fee.
17. `C17_TT_ALT_UNDER_P65_MAKER_ROI` — 2021–2026 OOS SNF/MNF `>=44` 80%-band Team-Total Alt-Under (`team_score < team_implied + 6.5`, game-clustered across both teams) ROI at expanding-window fair-mid, 0% maker fee.
18. `C18_TT_ALT_UNDER_P65_TAKER_ROI` — 2021–2026 OOS SNF/MNF `>=44` 80%-band Team-Total Alt-Under ROI at Kalshi taker (fair-mid + 1.55c half-spread per Scout #383 + `0.07*p*(1-p)`).
19. `C19_MAIN_UNDER_2026_HELD_OUT` — Strictly held-out 2026 SNF/MNF `>=44` closing Under ROI (prospective check).
20. `C20_PRE_ERA_1999_2015_FALSIFICATION` — Pre-2016 (1999–2015) `mean(total_resid | SNF/MNF >=44) - mean(total_resid | Day >=44)` (pts; structural-break falsification).

## 5. Statistical Inference & Kill/Keep Rules
- **Confidence intervals:** Game-clustered 95% bootstrap CIs (`B=2000`, `seed=314`) as primary, plus season-clustered sensitivity across the 6 OOS seasons (2021–2026).
- **Multiple testing:** Benjamini-Hochberg (BH) `q` and Holm-Bonferroni adjusted `p` across all 20 formal cells.
- **PROMOTE / KEEP (bet construction):** Requires OOS ROI > 0 with game-clustered 95% CI lower bound > 0%, `BH q < 0.05`, positive sign in >= 4 of 6 OOS seasons, AND realistic Kalshi execution survival (positive at taker ask, OR positive at maker mid with >= 2pp adverse-selection margin).
- **VETO KEEP (C08/C09):** Requires negative hit-rate gap with 95% CI upper bound < 0 and `BH q < 0.05`.
- **Otherwise:** NO EDGE / FAIL (or INCONCLUSIVE if directionally positive but fails CI/BH).
