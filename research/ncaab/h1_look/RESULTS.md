# 1H Markets & Alt Lines vs Real Kalshi Asks — Results (Dec 22, 2026)

Preregistration: `research/ncaab/PREREG_1H_ALTS_VS_KALSHI_ASK.md` (committed `68bec70c6` **prior** to writing or running `score_h1.py`).
Output JSON: `research/ncaab/h1_look/results_20261222.json`. Paper only. Sign convention: candidate minus benchmark (**negative = better**). 95% game-clustered bootstrap (2,000 draws, seed `20261222`).

## Headline (medium confidence on H0 parity; low confidence on H1/H2 factors)

- **1H spread and 1H total are at statistical parity with the real Kalshi yes ask (`OPEN`)** — markedly closer than full-game (`SPREAD +0.0142`, `TOTAL +0.0058`, both `FAIL`).
- **`KXNCAAMB1H` (3-way winner + TIE) fails vs ask** (`+0.00499 [+0.00030, +0.00948]`), though ~2.6× closer than full-game winner (`+0.0131`).
- **No factor passes vs ask.** All five preregistered 1H factor looks are `OPEN` with CIs spanning zero.

Sanity check: `KXNCAAMB1H` 3-way probabilities sum to `1.0000` (`[0.9999999999999999, 1.0]`) across 428 games.

## H0 — Official pre-tip 1H model vs real Kalshi yes ask (`lag_min <= 60`)

| Series | n / games / days | mean ask / p / hit | dBrier vs ask [95% CI] | dLL vs ask [95% CI] | Verdict |
|---|---:|---:|---:|---:|---|
| `KXNCAAMB1H` | 1,086 / 362 / 18 | 0.339 / 0.333 / 0.333 | +0.00499 [+0.00030, +0.00948] | +0.01079 [-0.00160, +0.02211] | **FAIL** |
| `KXNCAAMB1HSPREAD` | 2,470 / 190 / 17 | 0.251 / 0.235 / 0.228 | +0.00009 [-0.00577, +0.00533] | -0.00485 [-0.02030, +0.00932] | **OPEN** |
| `KXNCAAMB1HTOTAL` | 2,470 / 190 / 17 | 0.538 / 0.537 / 0.499 | -0.00009 [-0.00756, +0.00588] | -0.00762 [-0.03546, +0.01324] | **OPEN** |
| `1HSPREAD` alt ≥ 2 pts | 2,183 / 190 / 17 | — | -0.00016 [-0.00611, +0.00520] | -0.00631 [-0.02256, +0.00861] | **OPEN** |
| `1HTOTAL` alt ≥ 2 pts | 2,280 / 190 / 17 | — | -0.00025 [-0.00740, +0.00550] | -0.00779 [-0.03511, +0.01280] | **OPEN** |

Sensitivity (`0.01 < ya < 0.99`): unchanged — `1H` FAIL (`+0.00533 [+0.00070, +0.00999]`), `1HSPREAD` OPEN (`+0.00008`), `1HTOTAL` OPEN (`-0.00011`).

## H1 / H2 — Isolated 2024–2026 OLS factors (`lag_min <= 60`)

| Factor / series | n / g / d | c (2024–26) | dBrier vs ask [95% CI] | dBrier vs off [95% CI] | vs-actuals slope [95% CI] | Verdict |
|---|---:|---:|---:|---:|---:|---|
| `coaching_pace` / `1HTOTAL` | 2,470 / 190 / 17 | +0.2457 | -0.00052 [-0.00692, +0.00478] | -0.00042 [-0.00301, +0.00210] | +0.106 [-0.271, +0.451] | OPEN |
| `coaching_foul_tendency` / `1HTOTAL` | 2,470 / 190 / 17 | -5.2469 | -0.00186 [-0.00909, +0.00411] | -0.00177 [-0.00346, +0.00005] | -9.75 [-28.36, +7.02] | OPEN |
| `form_l3` / `1HTOTAL` | 2,470 / 190 / 17 | +0.0482 | -0.00044 [-0.00752, +0.00533] | -0.00034 [-0.00193, +0.00127] | +0.024 [-0.105, +0.162] | OPEN |
| `fatigue_rest` / `1HSPREAD` | 2,470 / 190 / 17 | -0.1407 | +0.00054 [-0.00495, +0.00572] | +0.00045 [-0.00066, +0.00162] | +0.088 [-0.291, +0.464] | OPEN |
| `form_l3` / `1HSPREAD` | 2,470 / 190 / 17 | +0.0355 | +0.00046 [-0.00531, +0.00598] | +0.00037 [-0.00087, +0.00166] | -0.028 [-0.140, +0.085] | OPEN |

**Post-hoc diagnostic on `coaching_foul_tendency` (do NOT treat as a signal):**
- `c = -5.2469` is **opposite** the declared `+` sign, and its 2027 residual slope includes zero (`-9.75 [-28.36, +7.02]`).
- In the 190 Kalshi `1HTOTAL` games, mean `actual - pred = -1.11` pts (SE=0.78, empirical SD `10.79` vs predicted SD `10.07`). Across **all 2,688** 2027 finals, mean `actual - pred = +0.75` pts (SE=0.21). Thus the negative foul-tendency adjustment likely rode a short-sample dip rather than a real foul-rate effect.

## H3 — Descriptive fee-adjusted contract returns (`cents / $1 contract`, `0.01 <= ask <= 0.99`)

| Series | Side | n / g / d | mean ask | hit | r [95% CI] |
|---|---|---:|---:|---:|---:|
| `KXNCAAMB1H` | YES | 1,101 / 368 / 18 | 0.338 | 0.332 | -1.38 [-1.45, -1.31] |
| `KXNCAAMB1H` | NO | 1,006 / 368 / 18 | 0.647 | 0.634 | -2.11 [-2.27, -1.98] |
| `KXNCAAMB1HSPREAD` | YES | 2,548 / 196 / 17 | 0.253 | 0.232 | -2.99 [-5.43, -0.60] |
| `KXNCAAMB1HSPREAD` | NO | 2,213 / 196 / 17 | 0.755 | 0.739 | -2.48 [-5.01, +0.11] |
| `KXNCAAMB1HTOTAL` | YES | 2,532 / 196 / 17 | 0.537 | 0.493 | -5.49 [-9.36, -1.40] |
| `KXNCAAMB1HTOTAL` | NO | 2,489 / 195 / 17 | 0.489 | 0.495 | -0.52 [-4.33, +3.34] |

Note: `1HTOTAL` NO is near break-even (`-0.52`) while YES loses `-5.49`, consistent with the `-1.11` pt sample dip in these 190 games — not yet evidence of an exploitable NO edge.

## Next

- Re-score `1HSPREAD`/`1HTOTAL` once sample reaches >= 350 games; consider preregistering a 1H residual-SD calibration check (`10.79` observed vs `10.07` predicted in the 190-game Kalshi slice) and `KXNCAAMBTEAMTOTAL` once it hits 14 PT days (currently 13).
