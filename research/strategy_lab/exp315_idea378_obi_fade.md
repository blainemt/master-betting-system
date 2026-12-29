# Exp 315 — IDEA-378 + V-378a + V-378b: Fade the NBA/NHL YES High-OBI Retail Bid Wall
- **Spec SHA-256:** `373202c5d75229923918e46811eaf55384b16c8bc19ccb431901018bfa0fc370`
- **IS:** 2026-12-08..2026-12-13 (6 nights) | **OOS:** 2026-12-16..2026-12-21 (4 nights — **TOO SHORT (<14 OOS nights)**)
- **Settled binary tickers:** 28327 (excluded 316 scalar/void_scalar); matched records with non-zero L1 depth: 5176

## OOS Formal Family (16 cells, game-clustered 95% CI primary, BH + Holm)
| Cell | Label | n | Games | Days | Hit vs Ask | Spread | Ceil ROI / Diff | Game 95% CI | Date 95% CI | Exact | p_game | BH q | Holm p |
|---|---|---:|---:|---:|---|---:|---:|---|---|---:|---:|---:|---:|
| F01 | IDEA-378 NBA prop YES_OBI>=0.50 NO Taker (all) | 276 | 99 | 4 | 43.5% vs 40.2% | 1.8c | +4.85% | [-12.33%, +25.83%] | [-9.84%, +13.67%] | +6.95% | 0.583 | 0.68017 | 1.0 |
| F02 | IDEA-378 NBA prop YES_OBI>=0.50 NO Taker (no_ask>=0.70) | 74 | 51 | 4 | 90.5% vs 83.8% | 1.7c | +6.15% | [-2.71%, +14.06%] | [-2.52%, +19.66%] | +6.79% | 0.17 | 0.26444 | 1.0 |
| F03 | IDEA-378 NBA prop YES_OBI>=0.50 NO Taker (no_ask>=0.80) | 49 | 35 | 4 | 98.0% vs 89.5% | 1.8c | +8.35% | [+2.86%, +11.88%] | [+4.46%, +15.24%] | +8.90% | 0.001 | 0.0028 | 0.01 |
| F04 | IDEA-378 NBA prop YES_OBI>=0.50 NO Maker bid+1c (all) | 79 (66%) | 46 | 4 | 38.0% vs 34.5% | 2.4c | +15.53% | [-28.39%, +68.69%] | [-32.10%, +45.31%] | +21.79% | 0.572 | 0.68017 | 1.0 |
| F05 | IDEA-378 NBA prop YES_OBI>=0.50 NO Maker bid+1c (>=0.70) | 17 (63%) | 15 | 4 | 94.1% vs 83.1% | 2.5c | +11.87% | [-5.24%, +22.50%] | [-5.51%, +25.18%] | +12.89% | 0.139 | 0.24325 | 0.973 |
| F06 | IDEA-378 NBA prop YES_OBI>=0.50 NO Maker bid+1c (>=0.80) | 11 (58%) | 10 | 4 | 100.0% vs 88.0% | 2.5c | +12.56% | [+9.66%, +15.28%] | [+9.61%, +16.92%] | +13.60% | 0.0 | 0.0 | 0.0 |
| F07 | Cross-mkt NBA game/line YES_OBI>=0.50 NO Taker | 0 | 0 | 0 | n/a | - | n/a | n/a | n/a | n/a | None | None | None |
| F08 | Cross-mkt NBA game/line YES_OBI>=0.50 NO Maker bid+1c | 0 | 0 | 0 | n/a | - | n/a | n/a | n/a | n/a | None | None | None |
| F09 | Cross-mkt NCAAB game/line YES_OBI>=0.50 NO Taker | 207 | 144 | 4 | 42.5% vs 52.7% | 2.7c | -27.83% | [-42.02%, -12.34%] | [-37.69%, -21.87%] | -27.22% | 0.0 | 0.0 | 0.0 |
| F10 | Cross-mkt NCAAB game/line YES_OBI>=0.50 NO Maker bid+1c | 68 (61%) | 58 | 4 | 39.7% vs 47.5% | 4.1c | +17.09% | [-49.18%, +132.59%] | [-48.50%, +115.05%] | +41.20% | 0.82 | 0.82 | 1.0 |
| F11 | V-378a NHL prop YES_OBI>=0.50 NO Taker (all) | 36 | 14 | 3 | 80.6% vs 80.6% | 1.4c | -2.44% | [-22.36%, +13.01%] | [-11.42%, +9.22%] | -1.86% | 0.766 | 0.82 | 1.0 |
| F12 | V-378a NHL prop YES_OBI>=0.50 NO Maker bid+1c (all) | 4 (57%) | 2 | 1 | 100.0% vs 90.8% | 2.5c | +9.01% | [+8.71%, +9.32%] | n/a | +10.04% | 0.0 | 0.0 | 0.0 |
| F13 | V-378b NBA prop YES Taker diff (OBI>=0.50 vs <0.50, all) | 276/1113 | 139 | 4 | -0.221 vs -0.111 | - | -10.97% | [-23.91%, +2.33%] | [-21.04%, -4.52%] | -11.40% | 0.108 | 0.216 | 0.882 |
| F14 | V-378b NBA prop YES Taker diff (OBI>=0.50 vs <0.50, yes_ask>=0.80) | 113/394 | 99 | 4 | -0.068 vs -0.010 | - | -5.79% | [-15.24%, +3.15%] | [-11.68%, +3.38%] | -5.77% | 0.227 | 0.3178 | 1.0 |
| F15 | V-378b NBA prop YES Taker vetoed pool (OBI>=0.50, all) | 276 | 99 | 4 | 56.5% vs 61.6% | 1.8c | -22.12% | [-32.67%, -11.14%] | [-31.77%, -17.76%] | -21.44% | 0.0 | 0.0 | 0.0 |
| F16 | V-378b NBA prop YES Taker vetoed pool (OBI>=0.50, yes_ask>=0.80) | 113 | 60 | 4 | 82.3% vs 86.9% | 2.2c | -6.78% | [-15.71%, +1.23%] | [-10.86%, -1.92%] | -6.27% | 0.098 | 0.216 | 0.882 |

## OOS Diagnostics
```json
{
  "nba_prop_no_maker_strict_all": {
    "cell_id": "D01",
    "label": "NBA prop NO Maker strict fill (all)",
    "n": 75,
    "n_eligible": 119,
    "fill_rate": 0.6303,
    "n_games": 43,
    "n_days": 4,
    "too_short": true,
    "date_min": "2026-12-16",
    "date_max": "2026-12-21",
    "hit_rate": 0.38667,
    "mean_price": 0.34787,
    "hit_minus_price": 0.0388,
    "mean_spread": 0.024,
    "roi_ceil": 0.201577,
    "roi_ceil_game_ci95": [
      -0.286141,
      0.77668
    ],
    "roi_ceil_game_p": 0.475,
    "roi_ceil_date_ci95": [
      -0.343411,
      0.549866
    ],
    "roi_ceil_date_p": 0.349,
    "roi_exact": 0.267351,
    "roi_exact_game_ci95": [
      -0.259482,
      0.9121
    ]
  },
  "veto_lift_all": {
    "n_all": 1389,
    "n_vetoed": 276,
    "n_kept": 1113,
    "veto_share": 0.1987,
    "roi_all_ceil": -0.13329,
    "roi_kept_ceil": -0.11149,
    "lift_ceil": 0.0218
  },
  "veto_lift_ask80": {
    "n_all": 507,
    "n_vetoed": 113,
    "n_kept": 394,
    "veto_share": 0.2229,
    "roi_all_ceil": -0.02273,
    "roi_kept_ceil": -0.00981,
    "lift_ceil": 0.01291
  },
  "nba_prop_hi_spread_quantiles": {
    "p25": 0.01,
    "p50": 0.01,
    "p75": 0.02,
    "mean": 0.0182
  }
}
```
