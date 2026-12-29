# Exp 324 Results — NFL Outdoor High-Wind (>=15 mph) & Freezing-Cold (<=32°F) Right-Tail Truncation, Variance Compression & Dome-Visitor Asymmetry

- **Preregistered Spec:** `research/strategy_lab/exp324_spec.md` (SHA-256: `047096fe5d29d9bcb943d4ee95210ce3d923c7b13799aef46fe3fd316d92381f`)
- **Script:** `research/strategy_lab/exp324_nfl_weather_ladder.py`
- **Raw Output:** `research/strategy_lab/exp324_results.json`
- **Data:** `data/raw/nfl_games.csv` (7,500 completed games 1999–2026; 2,994 OOS games 2016–2026; note 2026 has 0 populated weather rows so weather OOS spans 10 full seasons 2016–2025) + `data/snapshots.db` `kalshi_ladder_snapshot` (`KXNFLTOTAL` 703 rows, 184 in 75–90% band, mean half-spread `0.70c`, median `0.50c`; `KXNFLSPREAD` 999 rows, mean half-spread `0.55c`).
- **Inference:** Expanding-window walk-forward OOS (`1999..s-1` -> `s`), `(season, week)`-clustered bootstrap (`B = 4,000`, seed `324`), BH FDR (`q < 0.05`) & Holm-Bonferroni (`p_holm < 0.05`) across `N_cells = 18`. YES and NO legs never pooled.

## Strongest Counterarguments (Read First)
1. **Ex-Post Realized Wind vs Pre-Kickoff Forecast Wind (Critical Look-Ahead Risk):** `nfl_games.csv` records *game-time observed wind* from box scores, not pre-kickoff weather forecasts available when betting. Forecast error means part of the `HIGH_WIND` (`>=15 mph`) signal may reflect selection on games where realized wind blew harder than forecast rather than an ex-ante tradeable inefficiency.
2. **0 of 6 Executable Taker ROI Cells Clear BH/Holm:** Under the locked pass rule, **0/6** taker cells (`C02/C04/C06/C09/C13/C16`) clear `BH q < 0.05` & `Holm p < 0.05`. `C09` (`HIGH_WIND` 80%-band alt-UNDER taker ROI) is `+6.20% [+0.97%, +11.15%]` (`p = 0.0190`), which misses BH (`q = 0.0855`) and Holm (`p = 0.2850`). Only `C08` (fair-mid hit excess, `+6.89pp`, `BH q = 0.0225`, `Holm p = 0.0360`) and `C10` (synthetic maker ROI at mid, `+8.15%`, `BH q = 0.0225`, `Holm p = 0.0425`, ignoring maker adverse selection) pass BH/Holm.
3. **Non-Monotonic Extreme Wind (`>=18 mph`) & Zero Variance Compression:** `C03` (`EXTREME_WIND >= 18 mph`, `n=73`) is `+0.14 pts [-3.04, +3.53]` and `C13` taker ROI is `-2.38% [-13.99%, +8.09%]` (`p=0.6935`), failing the dose-response monotonicity test (though `1999–2015` was `-2.27 pts`, `n=219`, and `2021–2025` was `-2.34 pts`, `n=37`). Furthermore, `C07` shows **no variance compression** (`sd_diff = -0.25 pts [-1.86, +1.29]`, `p=0.751`), disproving the variance-truncation mechanism; the effect is purely a mean-residual shift relative to the baseline total distribution.
4. **Synthetic Kalshi Pricing & Missing 2026 Weather:** `snapshots.db` `KXNFLTOTAL` half-spread calibration comes from a single event (`KXNFLTOTAL-26DEC24HOUPHI`, mean 80%-band half-spread `0.70c`, tighter than Scout #384's ~`1.0–1.5c` cross-slate NFL averages), there are **0 real historical high-wind `KXNFLTOTAL` fills** on disk, and `nfl_games.csv` has **0 weather rows for 2026** (`C18 n=0`, untestable). Also `MILD_WIND_CTRL (10–14 mph)` (`C17`, `n=416`) ran `-1.19 pts [-2.30, -0.05]` (`p=0.0395`).
5. **Freezing Cold, Dome-Visitor ATS, and Alt-OVER Veto All Fail:** `FREEZING_COLD <= 32°F` (`C05/C06/C14`) is null (`-0.68 pts`, main UNDER `-1.18%`, alt-UNDER `+3.34pp`, `p=0.258`). `DOME_VISITOR_HARSH` (`C15/C16`) is completely null (`-0.25 pts` ATS, `+2.36%` ROI, `p=0.759`). `C12` (80% alt-OVER veto) is `-6.03pp [-12.31pp, +0.27pp]` (`p=0.061`, `BH q = 0.1569`, misses veto bar).

## Formal 18-Cell Results (2016–2025 OOS, `B = 4,000` Week-Clustered)

| Cell | Description | n | Point | 95% CI | p | BH q | Holm p |
|---|---|---:|---:|---:|---:|---:|---:|
| C01 | `HIGH_WIND` (`>=15 mph`) total_resid (pts) | 204 | -1.9338 | [-3.6624, -0.1308] | 0.0385 | 0.1185 | 0.5390 |
| C02 | `HIGH_WIND` exact-vig main UNDER ROI | 204 | +8.04% | [-5.49%, +21.07%] | 0.2325 | 0.5160 | 1.0000 |
| C03 | `EXTREME_WIND` (`>=18 mph`) total_resid (pts) | 73 | +0.1438 | [-3.0395, +3.5344] | 0.9405 | 0.9958 | 1.0000 |
| C04 | `EXTREME_WIND` exact-vig main UNDER ROI | 73 | +5.32% | [-19.19%, +29.20%] | 0.6465 | 0.9568 | 1.0000 |
| C05 | `FREEZING_COLD` (`<=32°F`) total_resid (pts) | 133 | -0.6805 | [-2.5903, +1.5086] | 0.5115 | 0.9207 | 1.0000 |
| C06 | `FREEZING_COLD` exact-vig main UNDER ROI | 133 | -1.18% | [-17.16%, +12.97%] | 0.8505 | 0.9568 | 1.0000 |
| C07 | `HIGH_WIND` vs `CALM` SD(total_resid) diff (pts) | 204/369 | -0.2511 | [-1.8631, +1.2863] | 0.7510 | 0.9568 | 1.0000 |
| **C08** | **`HIGH_WIND` 80%-band alt-UNDER (NO) hit-p_fair** | **202** | **+6.89pp** | **[+2.56pp, +10.92pp]** | **0.0020** | **0.0225** | **0.0360** |
| C09 | `HIGH_WIND` 80%-band alt-UNDER (NO) Kalshi Taker ROI | 202 | +6.20% | [+0.97%, +11.15%] | 0.0190 | 0.0855 | 0.2850 |
| **C10** | **`HIGH_WIND` 80%-band alt-UNDER (NO) Kalshi Maker ROI (mid)** | **202** | **+8.15%** | **[+2.74%, +13.10%]** | **0.0025** | **0.0225** | **0.0425** |
| C11 | `HIGH_WIND` 85%-band alt-UNDER (NO) hit-p_fair | 202 | +4.93pp | [+0.93pp, +8.82pp] | 0.0120 | 0.0720 | 0.1920 |
| C12 | `HIGH_WIND` 80%-band alt-OVER (YES) VETO hit-p_fair | 201 | -6.03pp | [-12.31pp, +0.27pp] | 0.0610 | 0.1569 | 0.7320 |
| C13 | `EXTREME_WIND` 80%-band alt-UNDER (NO) Kalshi Taker ROI | 72 | -2.38% | [-13.99%, +8.09%] | 0.6935 | 0.9568 | 1.0000 |
| C14 | `FREEZING_COLD` 80%-band alt-UNDER (NO) hit-p_fair | 132 | +3.34pp | [-2.53pp, +8.97pp] | 0.2580 | 0.5160 | 1.0000 |
| C15 | `DOME_VISITOR_HARSH` home ATS resid (pts) | 107 | -0.2523 | [-2.3739, +1.7611] | 0.8350 | 0.9568 | 1.0000 |
| C16 | `DOME_VISITOR_HARSH` exact-vig fade-dome ATS ROI | 107 | +2.36% | [-13.44%, +18.24%] | 0.7590 | 0.9568 | 1.0000 |
| C17 | `MILD_WIND_CTRL` (10–14 mph) total_resid (falsification) | 416 | -1.1863 | [-2.2987, -0.0454] | 0.0395 | 0.1185 | 0.5390 |
| C18 | Held-out 2026 `WIND_OR_COLD` 80%-band alt-UNDER | 0 | N/A | N/A | 1.0000 | 1.0000 | 1.0000 |

## Era & Season Stability Diagnostics (Descriptive)
- **Pre-2016 (1999–2015):** `HIGH_WIND` (`n=480`): mean `total_resid = -1.240 pts` (`sd = 13.772`); `EXTREME_WIND` (`n=219`): `-2.269 pts`; `CALM_OUTDOOR` (`n=610`): `+1.242 pts`; `FREEZING_COLD` (`n=251`): `+2.261 pts`.
- **OOS Controls (2016–2025):** `CALM_OUTDOOR` (`n=369`): `+0.921 pts` (`sd = 13.383`); `INDOOR` (`n=860`): `+1.449 pts` (`sd = 13.431`).
- **Modern Era (2021–2025) `HIGH_WIND` (`n=95`):** `mean_resid = -2.621 pts [-5.146, -0.204]` (`p=0.030`), `exc_80u = +9.65pp [+4.08pp, +14.71pp]` (`p=0.0010`), synthetic Kalshi taker ROI `+9.56% [+3.14%, +15.65%]` (`p=0.0040`). Positive in **8/10 OOS seasons (2016–2025)** and **5/5 modern seasons (2021–2025)**: 2021 `+15.9pp`, 2022 `+5.0pp`, 2023 `+11.9pp`, 2024 `+6.5pp`, 2025 `+4.7pp`.

## Verdict & Confidence
- **Verdict:** **NO STANDALONE TAKER EDGE VALIDATED** (`0/6` taker cells clear BH/Holm); **BET-CONSTRUCTION LEAD ONLY (DO NOT PROMOTE; 0 live wiring)** on `HIGH_WIND (>=15 mph)` 80%-band `KXNFLTOTAL` alt-UNDER (`NO`) rungs (`C08` `+6.89pp` `BH q=0.0225`, `Holm p=0.0360`; `C10` `+8.15%` `BH q=0.0225`).
- **Confidence:** **High** that freezing cold (`<=32°F`), dome-visitor ATS, and variance-compression mechanisms are NULL; **Moderate** that realized high wind (`>=15 mph`) produces a persistent multi-season alt-UNDER mean shift; **Low** that it survives pre-kickoff weather forecast error + real multi-game `KXNFLTOTAL` asks without prospective pre-game forecast logging.
- **Next Gate (If Pursued):** Log **pre-kickoff NWS/NOAA wind forecasts** (>=15 mph) alongside live `KXNFLTOTAL` 80%-band `NO` asks on upcoming NFL slates; kill if prospective forecast-wind `hit - ask - fee <= 0`.
