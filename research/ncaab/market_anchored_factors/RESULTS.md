# RESULTS: Market-Anchored Domain Factors (2024–2027 Closes + Dec 2026 Kalshi Asks)

Run: 2026-12-23, ~9:50 AM PT. Paper / research only. No live model changes, no bets.
Prereg: `PREREG.md`, committed **before** writing or running `run_test.py` (`e1b70c286`).
Script: `run_test.py` -> `results.json`.

## Verification Checks

- `fatigue_rest` reproduction vs frozen Nov 30 `factor_frame.parquet`: **`0 / 20,480` mismatches**.
- Sportsbook close sign check (`n = 19,136`): `corr(margin, -home_spread) = +0.6656`, `corr(total, close_total) = +0.4819`.
- `gt_probability` reproduction vs `ask_gap_diagnosis/fresh_contracts.parquet`:
  - `KXNCAAMBSPREAD` (`n = 9,279`, `no_ties=False`): max diff `0.00e+00`
  - `KXNCAAMBTOTAL` (`n = 12,523`, `no_ties=False`): max diff `0.00e+00`
  - `KXNCAAMBGAME` (`n = 1,330`, `no_ties=True`): max diff `1.53e-16`

## Bottom line

**KILL all 9 preregistered domain factor-market tests as standalone market-residual features (0 / 9 pass; high confidence on `coaching_pace`, `fatigue_rest`, `form_l3`, `coaching_blowout_rest_total`; medium confidence on noisier slopes).**

- **The market already prices `coaching_pace`, `coaching_blowout_rest_total`, and `fatigue_rest`.**
  - `coaching_pace` (total): `+0.2129` pts/unit vs official model collapses to `-0.0342 [-0.0824, +0.0140]` vs 2024–2026 sportsbook closes (**`116%` priced**; BH `q = 0.492`, OOS `0/3` same-sign-improving folds).
  - `coaching_blowout_rest_total` (total): `+0.9138` vs official collapses to `-0.0509 [-0.5535, +0.4517]` vs close (**`106%` priced**; BH `q = 0.843`).
  - `fatigue_rest` (margin): the negative slope seen on Dec 2026 vs official (`-0.320`) **does not exist on 2024–2026 closes** (`c_off = +0.0904 [+0.0013, +0.1795]`, `c_mkt = +0.0219 [-0.0554, +0.0992]`, BH `q = 0.651`, OOS `0/3`, Kalshi `cand-mkt dB = +0.00002 [-0.00006, +0.00011]`).
- **Joint explanatory power vs market close is effectively zero:** standardized joint OLS `R²_tr = 0.00020` on totals (2027 `dRMSE = +0.02122`, worse) and `R²_tr = 0.00054` on margins (2027 `dRMSE = -0.00634`).
- **Exploratory noise note (DO NOT promote or treat as a signal):** `coaching_blowout_rest_margin` had nominal `p = 0.038` (`CR1 p = 0.036`, `c_mkt = -0.3917 [-0.7624, -0.0209]`, `c_te = -0.107 / -0.610 / -1.129` across 2025/2026/2027, `2/3` OOS folds), **opposite** its `+0.567` slope vs official model. It fails BH FDR (`q = 0.346` / `0.325`) and Kalshi anchor lift (`dB = -0.00004 [-0.00026, +0.00017]`), so it stays **KILL**; noted only in case a future untouched holdout ever checks whether books slightly over-price prior blowout rest on margins.

## Part A — 2024–2026 Sportsbook Close Fits vs Official Model + Expanding OOS (Proxy Only)

| Factor | Target | n (24–26) | `c_off` [95% CI] | `c_mkt` [95% CI] | `p_mkt` (HC3 / cl) | BH `q` (HC3 / cl) | % priced | Folds ok | OOS `dRMSE` | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `coaching_pace` | total | 16,636 | `+0.2129 [+0.1635, +0.2624]` | `-0.0342 [-0.0824, +0.0140]` | 0.164 / 0.174 | 0.492 / 0.509 | 116% | 0/3 | -0.00853 | KILL |
| `coaching_blowout_rest_total` | total | 16,794 | `+0.9138 [+0.3972, +1.4304]` | `-0.0509 [-0.5535, +0.4517]` | 0.843 / 0.844 | 0.843 / 0.844 | 106% | 1/3 | -0.00771 | KILL |
| `coaching_foul_tendency` | total | 16,636 | `+0.8132 [-2.3019, +3.9283]` | `-1.4510 [-4.4879, +1.5859]` | 0.349 / 0.294 | 0.510 / 0.509 | 278% | 1/3 | -0.00244 | KILL |
| `matchup_three` | total | 16,636 | `+1.9544 [-3.9948, +7.9035]` | `+2.7531 [-3.0587, +8.5648]` | 0.353 / 0.340 | 0.510 / 0.509 | -41% | 1/3 | -0.00688 | KILL |
| `form_l3` | total | 16,470 | `+0.0240 [-0.0012, +0.0493]` | `+0.0106 [-0.0140, +0.0352]` | 0.397 / 0.403 | 0.510 / 0.519 | 56% | 2/3 | -0.00916 | KILL |
| `fatigue_rest` | margin | 16,774 | `+0.0904 [+0.0013, +0.1795]` | `+0.0219 [-0.0554, +0.0992]` | 0.579 / 0.580 | 0.651 / 0.653 | 76% | 0/3 | +0.00338 | KILL |
| `fatigue_travel` | margin | 14,604 | `+0.0004 [+0.0002, +0.0007]` | `+0.0002 [-0.0000, +0.0004]` | 0.104 / 0.108 | 0.470 / 0.485 | 57% | 1/3 | +0.00140 | KILL |
| `form_l3` | margin | 16,450 | `-0.0211 [-0.0389, -0.0033]` | `+0.0089 [-0.0078, +0.0255]` | 0.297 / 0.307 | 0.510 / 0.509 | 142% | 1/3 | +0.00039 | KILL |
| `coaching_blowout_rest_margin` | margin | 16,773 | `+0.5668 [+0.1689, +0.9647]` | `-0.3917 [-0.7624, -0.0209]` | 0.038 / 0.036 | 0.346 / 0.325 | 169% | 2/3 | -0.00112 | KILL |

Note on totals `dRMSE_oos`: all 5 total models got `~ -0.007 to -0.009` on F1/F2 purely from the 2024–2026 sportsbook intercept shift (`~+0.7` pts higher scoring vs close in 2024–2026); on F3 (2027), **every** total model worsened RMSE (`+0.0033` to `+0.0102`).

## Part B — Real Pre-Tip Kalshi Asks (Dec 1–22, 2026; 18 PT dates; development fold)

Anchor = Kalshi ladder-implied mean from mid (`game_market_implied.parquet`). Parameters `(a, c)` fit strictly on 2024–2026 sportsbook closes. Sign: **negative = candidate better**. Game-clustered bootstrap (`B = 2,000`, seed `20261223`).

| Factor | Series | n / games | `cand - mkt` dBrier [95% CI] | `cand - mkt` dLL [95% CI] | `cand - ask` dBrier [95% CI] | `mkt - ask` dBrier | Verdict |
|---|---|---:|---:|---:|---:|---:|---|
| `coaching_pace` | TOTAL | 12,510 / 760 | `+0.00054 [+0.00001, +0.00108]` | `+0.00135 [-0.00004, +0.00275]` | `-0.00031 [-0.00209, +0.00117]` | -0.00085 | KILL |
| `coaching_blowout_rest_total` | TOTAL | 12,523 / 761 | `+0.00057 [+0.00002, +0.00110]` | `+0.00143 [+0.00000, +0.00278]` | `-0.00023 [-0.00200, +0.00127]` | -0.00080 | KILL |
| `coaching_foul_tendency` | TOTAL | 12,510 / 760 | `+0.00055 [+0.00005, +0.00107]` | `+0.00138 [+0.00004, +0.00272]` | `-0.00030 [-0.00202, +0.00116]` | -0.00085 | KILL |
| `matchup_three` | TOTAL | 12,510 / 760 | `+0.00057 [+0.00004, +0.00114]` | `+0.00145 [+0.00001, +0.00291]` | `-0.00028 [-0.00200, +0.00121]` | -0.00085 | KILL |
| `form_l3` | TOTAL | 12,484 / 758 | `+0.00061 [+0.00003, +0.00120]` | `+0.00152 [+0.00001, +0.00306]` | `+0.00024 [-0.00119, +0.00150]` | -0.00037 | KILL |
| `fatigue_rest` | SPREAD | 9,279 / 761 | `+0.00002 [-0.00006, +0.00011]` | `+0.00004 [-0.00022, +0.00028]` | `+0.00005 [-0.00059, +0.00070]` | +0.00002 | KILL |
| `fatigue_travel` | SPREAD | 7,944 / 637 | `+0.00001 [-0.00017, +0.00017]` | `-0.00006 [-0.00050, +0.00034]` | `-0.00016 [-0.00056, +0.00023]` | -0.00016 | KILL |
| `form_l3` | SPREAD | 9,250 / 758 | `-0.00002 [-0.00013, +0.00008]` | `-0.00007 [-0.00036, +0.00022]` | `-0.00002 [-0.00061, +0.00056]` | +0.00000 | KILL |
| `coaching_blowout_rest_margin` | SPREAD | 9,279 / 761 | `-0.00004 [-0.00026, +0.00017]` | `-0.00011 [-0.00070, +0.00048]` | `-0.00002 [-0.00065, +0.00061]` | +0.00002 | KILL |
| `fatigue_rest` | GAME (sec) | 1,330 / 665 | `+0.00010 [-0.00002, +0.00021]` | `+0.00019 [-0.00009, +0.00046]` | `+0.00017 [-0.00050, +0.00086]` | +0.00008 | KILL |

Notes:
- Every total candidate loses `~ +0.00055` Brier vs `MKT` because the 2024–2026 sportsbook intercept (`~ +0.7 pts`) pushes means up during Dec 1–22 when totals averaged `-0.56` pts below Kalshi's implied total.
- Executable fee-adjusted returns (descriptive only): all total candidates lose `-2.30¢ to -2.53¢` (YES) and `-2.75¢ to -3.35¢` (NO). On spread, all four share a mild `+0.75¢ to +1.46¢` YES / `-0.29¢ to -2.56¢` NO drift coming from the short-window Dec 1–22 `MKT` home-margin realization (`+0.52` pts above implied mean), not from factor alpha.
- **Implication for Model Researcher / Codex:** close the book on these 8 standalone full-game box-score/schedule factors as market-residual edge candidates; focus effort on the structural flags in `FIX_SPEC_FOR_MODEL_RESEARCHER.md` (`MAJ`, `NEU`, `D1x`, early-season), `TEAMTOTAL` once it hits 14 settled PT dates tonight, and continuing `1HSPREAD`/`1HTOTAL` accumulation toward >= 350 games.
