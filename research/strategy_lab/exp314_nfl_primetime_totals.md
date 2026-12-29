# Exp 314 — NFL Primetime (SNF/MNF) High-Total (>=44) Game-Total & Team-Total Under Walk-Forward OOS + Kalshi Maker/Taker Execution (Scout #386/#387/#384)

- **Spec:** `research/strategy_lab/exp314_spec.md` (SHA-256 `2813dadefd20ac3e8ed1ae637b04c0925a5fe009dd16cb7cece24653c54cadc3`)
- **Script / Data:** `exp314_nfl_primetime_totals.py` / `exp314_nfl_primetime_totals.json` (paper-only offline backtest on `data/raw/nfl_games.csv` 1999–2026 + `data/snapshots.db` `KXNFLTOTAL` spread calibration; `seed=314`, `B=2,000` cluster bootstrap).
- **Verdict:** **MIXED — VETO KEEP (C08/C09) / BET-CONSTRUCTION LEAD ONLY (DO NOT PROMOTE C15/C16; TAKER & MAIN-LINE CLOSING UNDER FAIL).**

## Strongest Counterargument (Lead)
1. **No pre-2016 effect (structural break / regime-mining risk):** In 1999–2015 (`C20`, `n=222` SNF/MNF `>=44` vs `1,498` Day `>=44`), the total residual difference was **`+0.32 pts [-1.50, +2.16]`** (`p=0.742`). The post-2016 `>=44` SNF/MNF split is therefore regime-dependent rather than a timeless football law.
2. **Strictly held-out 2026 was negative on Under bets:** In 2026 (`C19`, `n=18`), SNF/MNF `>=44` closing Under went **`-35.30% [-78.45%, +7.93%]`** (`33.3%` hit, `mean_resid = +2.00 pts`), and `C15`/`C16` were `-5.39%` / `-4.75%` (though Day `>=44` ran `+3.11 pts` over in 2026, so SNF/MNF `>=44` still stayed `-1.11 pts` below Day `>=44` and `C08` alt-over `-10.5` still lagged `72.2% vs 77.5%`).
3. **Zero real historical `KXNFLTEAMTOTAL` Kalshi quotes on disk:** `C15` (`+26.28%`, `BH q=0.005`) and `C16` (`+56.57%`, `BH q=0.000`) were evaluated against expanding-window Day-game empirical fair-mid (0% maker fee), NOT real Kalshi asks or maker fills (which suffer adverse selection). Moreover, `C16` priced `both_under` as `p_fav * p_dog` (ignoring baseline `corr=+0.058` in Day games and Kalshi's correlated combo pricer).
4. **Main-line closing Under and all Kalshi taker cells FAIL BH:** Exact closing-odds `C02` (`+13.31%`, `95% CI [-1.62%, +28.26%]`, `BH q=0.220`) and taker alt-unders `C12`/`C13`/`C18` (`+0.90%..+3.26%`, `BH q >= 0.585`) do not clear statistical gates.

## Kalshi Spread Calibration (`data/snapshots.db`)
- `KXNFLTOTAL` (`n=606` active snapshots, `KXNFLTOTAL-26DEC24HOUPHI`): mean NO bid-ask spread `1.28c` all rungs (`0.64c` half-spread), `1.69c` in the `0.70–0.90` 80%-band (`0.85c` half-spread), `1.00c` in `0.40–0.60`.
- `KXNFLTEAMTOTAL`: `0` rows in `snapshots.db` / `shadow_quotes.db`; taker proxy used Scout #383's `1.55c` half-spread + `0.07*p*(1-p)` taker fee.

## Formal OOS Results (Primary Walk-Forward 2021–2026, `m = 20` cells)

| Cell | n | Est | Game 95% CI | p (game) | BH q | Holm p | Pos Seasons | Status |
|---|---:|---:|---|---:|---:|---:|---:|---|
| `C01_MAIN_UNDER_SNF_MNF_ALL` | 218 | +6.99% | [-5.61%, +19.07%] | 0.273 | 0.420 | 1.000 | 2/6 | FAIL |
| `C02_MAIN_UNDER_SNF_MNF_GE44` | 149 | +13.31% | [-1.62%, +28.26%] | 0.076 | 0.220 | 1.000 | 4/6 | FAIL |
| `C03_MAIN_UNDER_SNF_MNF_LT44` | 69 | -6.67% | [-30.19%, +14.55%] | 0.559 | 0.658 | 1.000 | 2/6 | Contrast |
| `C04_RESID_DIFF_GE44_VS_DAY` | 149/707 | -3.04 pts | [-5.27, -0.50] | 0.017 | 0.068 | 0.272 | — | Directional |
| `C05_MAIN_UNDER_TNF_GE44_CTRL` | 54 | -0.27% | [-25.93%, +24.95%] | 0.963 | 0.963 | 1.000 | 2/6 | Neg Ctrl (null) |
| `C06_MAIN_UNDER_GE44_OUTDOOR` | 92 | +9.02% | [-11.03%, +28.14%] | 0.377 | 0.539 | 1.000 | 3/6 | FAIL |
| `C07_MAIN_UNDER_GE44_INDOOR` | 57 | +20.24% | [-4.85%, +43.51%] | 0.092 | 0.230 | 1.000 | 3/6 | FAIL |
| `C08_ALT_OVER_M105_VETO_DIFF` | 149/707 | **-12.55pp** | **[-20.30, -4.82]** | **0.000** | **0.000** | **0.000** | **6/6** | **VETO KEEP** |
| `C09_ALT_OVER_M75_VETO_DIFF` | 149/707 | **-14.03pp** | **[-22.55, -6.04]** | **0.001** | **0.005** | **0.018** | — | **VETO KEEP** |
| `C10_ALT_UNDER_P75_MAKER_ROI` | 149 | +6.04% | [-3.46%, +16.38%] | 0.217 | 0.362 | 1.000 | 4/6 | FAIL |
| `C11_ALT_UNDER_P105_MAKER_ROI` | 149 | +5.51% | [-2.39%, +13.37%] | 0.176 | 0.351 | 1.000 | 4/6 | FAIL |
| `C12_ALT_UNDER_P75_TAKER_ROI` | 149 | +3.26% | [-5.99%, +12.51%] | 0.494 | 0.618 | 1.000 | 2/6 | FAIL |
| `C13_ALT_UNDER_P105_TAKER_ROI` | 149 | +3.16% | [-4.54%, +10.85%] | 0.439 | 0.585 | 1.000 | 3/6 | FAIL |
| `C14_TT_FAV_UNDER_MAKER_ROI` | 149 | +11.81% | [-4.23%, +26.98%] | 0.161 | 0.351 | 1.000 | 4/6 | FAIL |
| `C15_TT_DOG_UNDER_MAKER_ROI` | 149 | +26.28% | [+9.39%, +41.91%] | 0.001 | 0.005 | 0.018 | 5/6 | **LEAD (unverified Kalshi ask)** |
| `C16_TT_BOTH_UNDER_PARLAY_MAKER_ROI` | 149 | +56.57% | [+22.49%, +91.37%] | 0.000 | 0.000 | 0.000 | 5/6 | **LEAD (indep-price artifact)** |
| `C17_TT_ALT_UNDER_P65_MAKER_ROI` | 298 | +4.72% | [-2.46%, +11.45%] | 0.193 | 0.351 | 1.000 | 4/6 | FAIL |
| `C18_TT_ALT_UNDER_P65_TAKER_ROI` | 298 | +0.90% | [-6.02%, +7.40%] | 0.730 | 0.781 | 1.000 | 3/6 | FAIL |
| `C19_MAIN_UNDER_2026_HELD_OUT` | 18 | -35.30% | [-78.45%, +7.93%] | 0.077 | 0.220 | 1.000 | 0/1 | 2026 check (FAIL) |
| `C20_PRE_ERA_1999_2015_FALSIFICATION` | 222/1498 | +0.32 pts | [-1.50, +2.16] | 0.742 | 0.781 | 1.000 | — | Pre-era NULL |

## Confidence Levels & Next Step
- **Alt-Over Veto (`C08`/`C09`)**: **Moderate-High confidence** (survives BH/Holm `q<=0.005`, season-clustered 95% CI `[-18.97pp, -7.16pp]`, holds in 6/6 OOS seasons including 2026). Actionable as a defensive filter: avoid 80%-band `KXNFLTOTAL` alt-OVER legs in SNF/MNF `>=44` games.
- **Underdog Team-Total Under (`C15`)**: **Low-Moderate confidence** (strong 2021–2025 signal, `-1.755 pts` dog residual, `59.73% vs 47.38%` Day baseline, `BH q=0.005`, but negative in 2026 `n=18` and untested on real Kalshi `KXNFLTEAMTOTAL` asks/maker fills). Do **not** promote; add `KXNFLTEAMTOTAL` pre-tip quote capture to verify whether Kalshi already prices the primetime dog shortfall.
- **Main-Line Under & Taker Alt-Unders (`C02`/`C12`/`C13`/`C18`)**: **High confidence NO EDGE at taker prices**.
