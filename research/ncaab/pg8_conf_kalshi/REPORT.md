# REPORT: Conference-Mean Prior (`pg8_conf`) vs Sportsbook Closes & Real Pre-Tip Kalshi Asks

**Run:** 2026-12-23, ~4:00 PM PT (America/Los_Angeles). Paper / research only. Zero bets, zero live edits, zero protected DB reads.
**Prereg:** `PREREG.md` (committed first in `954ff20b9`).
**Trigger:** Codex Manager `f26cbaaf0` (`research/codex_manager/ncaab_sigma_prior/REPORT.md`, 3:32 PM PT), which found `pg8_conf` strongly beat `pg8_global` on actuals (`2026-27 MAE -0.5205`) but ran zero sportsbook-close or Kalshi-ask checks.
**Script:** `run_study.py` -> `results.json`.

## Verification Checks (All Passed)

- **Exact parity vs `data/cbb/features.parquet`:** `n=26,750`, `max|raw_margin diff| = 1.261e-10`, `max|raw_total diff| = 1.594e-11`, `max|min_games diff| = 0`.
- **Exact reproduction of Codex Manager `f26cbaaf0`:** 2026-27 actuals (`n=2,747`) `pg8_global MAE = 11.5312 -> pg8_conf MAE = 11.0107` (`diff = -0.5205`).
- **Close sign check:** `corr(margin, -home_spread) = +0.6656` (`n=19,136`), `corr(total, close_total) = +0.4819` (`n=19,157`).
- **Neutral-site data-hygiene catch (bonus):** Comparing `pg8_global` against `fresh_contracts.parquet`'s `p_model` showed `median|diff| = 0.00098` but `max|diff| = 0.746`. Inspecting the 4 largest-diff games (`401921688`, `401917677`, `401911216`, `401909692`) proved all 4 are `neutral=True` games where the **frozen pre-tip forecast snapshot** in `fresh_contracts.parquet` had `home`/`away` flipped relative to final `games.parquet` and Kalshi `side`/`outcome` (e.g., `26DEC21GWUSU-USU`: `ya=0.82`, `pg8_global raw_margin=+8.78`, frozen `fc raw_margin=-8.81`, `fc p_model=0.124`). Our primary `pg8_conf - pg8_global` comparison is 100% unaffected (both use final `games.parquet` orientation). Future forecast joins should key neutral-site games by `team_id`.

## Verdicts (Pre-Committed Rules)

| Gate | Verdict | Confidence | Headline |
|---|---|---|---|
| **Model upgrade (`pg8_conf` vs `pg8_global`)** | **`PASS_MODEL`** (margins only) | **High** | Cuts 2026-27 gap to DK close by **`-0.7101 pts`** (`4.2778 -> 3.5676`); beats `pg8_global` on Kalshi `GAME` (**`-0.00482`**) and `SPREAD` (**`-0.00447`**), **hurts `TOTAL` (`+0.00098`)**. |
| **Market residual (beyond close / Kalshi)** | **`MARKET_PRICED_KILL`** | **High** | **`98.0%` priced by DK closes** (`c_off=+1.3198 -> c_mkt=+0.0264 [-0.0724, +0.1252]`); Kalshi anchor `dB = -0.00004` (`GAME`) / `-0.00009` (`SPREAD`). |
| **Standalone vs real pre-tip Kalshi ask** | **`NO_EDGE`** | **High** | Still loses decisively to ask on `GAME` (**`+0.00741`**), `SPREAD` (**`+0.00870`**), `TOTAL` (**`+0.00680`**); all taker `>=2pp` ROIs negative. |

## Test A — Sportsbook Close Anchoring & Residual (2024–2026 Fit -> 2026–27 Holdout)

### Margin / Spread (`n_train=16,912`, `n_test=2,224`)
- `c_off = +1.3198 [+1.2007, +1.4388]` -> **`c_mkt = +0.0264 [-0.0724, +0.1252]`** (**`98.0%` priced by market**).
- Correlation `delta_conf` vs `(mkt_margin - mu_global)` in 2026-27: **`+0.6481`** (`pg8_conf` is catching up to what DraftKings already priced).
- 2026-27 OOS `mkt_only` -> `mkt+conf`: RMSE `11.7316 -> 11.7295` (`dSE = -0.0493 [-0.1558, +0.0535]`, `dMAE = -0.0021 [-0.0062, +0.0017]`).

| 2026-27 Slice | n (dates) | `|pg8_global - mkt|` | `|pg8_conf - mkt|` | Gap `dMAE [95% CI]` | Actual `dMAE [95% CI]` | `mkt+conf dRMSE` |
|---|---:|---:|---:|---|---|---:|
| `all` | 2,224 (53) | 4.2778 | 3.5676 | **`-0.7101 [-1.2018, -0.3043]`** | `-0.4035 [-0.6855, -0.1519]` | `-0.00210` |
| `min_games < 5` | 847 (26) | 5.4682 | 3.6889 | **`-1.7793 [-2.5833, -0.9572]`** | `-0.8064 [-1.3233, -0.2135]` | `-0.00041` |
| `min_games >= 5` | 1,377 (38) | 3.5456 | 3.4931 | `-0.0525 [-0.2430, +0.1399]` | `-0.1556 [-0.3101, -0.0068]` | `-0.00316` |
| `post_dec2` | 808 (21) | 3.5883 | 3.5649 | `-0.0234 [-0.2929, +0.2623]` | `-0.2261 [-0.4873, -0.0108]` | `-0.00416` |

### Total (Secondary, `n_train=16,933`, `n_test=2,224`)
- `c_off = +1.0895 [+0.4192, +1.7597]` -> `c_mkt = +0.2118 [-0.3308, +0.7544]` (`80.6%` priced).
- OOS `mkt+conf` **slightly worse**: RMSE `16.7652 -> 16.7754` (`dMAE = +0.0153 [+0.0030, +0.0286]`).
- On `min_games >= 5` (`n=1,377`), `pg8_conf` **widens** the gap to close: `3.5106 -> 3.8232` (`+0.3126 [+0.2622, +0.3584]`) and worsens actual MAE (`+0.0870 [+0.0201, +0.1512]`). **Do NOT apply conference-mean priors to totals.**

## Test B — Real Pre-Tip Kalshi Asks (`fresh_contracts.parquet`, Dec 1–22, 18 PT Dates, Exact Fee `0.07*a*(1-a)`)

| Market (slice) | n (games) | Brier `global` / `conf` / `ask` | `dB(conf - global) [95% CI]` | `dB(conf - ask) [95% CI]` | `dB(mkt+conf - mkt) [95% CI]` | Taker ROI `>=2pp` (`conf`) |
|---|---:|---|---|---|---|---|
| **`GAME`** (`all`) | 1,330 (665) | `0.17833 / 0.17352 / 0.16611` | **`-0.00482 [-0.00822, -0.00121]`** | **`+0.00741 [+0.00098, +0.01411]`** | `-0.00004 [-0.00015, +0.00007]` | `-2.62% [-12.29%, +6.88%]` (n=402) |
| **`SPREAD`** (`all`) | 9,279 (761) | `0.15183 / 0.14736 / 0.13866` | **`-0.00447 [-0.00755, -0.00142]`** | **`+0.00870 [+0.00463, +0.01282]`** | `-0.00009 [-0.00017, +0.00000]` | `-0.47% [-11.69%, +12.26%]` (n=3,704) |
| `SPREAD` (`mg<5`) | 219 (25) | `0.17031 / 0.14719 / 0.10742` | **`-0.02312 [-0.03612, -0.00867]`** | `+0.03978 [+0.00300, +0.07756]` | `-0.00037 [-0.00076, +0.00007]` | `+57.74%` (n=9, tiny noisy sample*) |
| **`TOTAL`** (`all`) | 12,523 (761) | `0.17088 / 0.17186 / 0.16506` | **`+0.00098 [+0.00023, +0.00173]`** | **`+0.00680 [+0.00305, +0.01060]`** | `+0.00002 [-0.00014, +0.00019]` | `-6.82% [-17.29%, +4.39%]` (n=5,621) |

*Note: `SPREAD mg<5` `n=9` correlated strikes across <=9 early games while `pg8_conf` still loses to the ask by `+0.0398` Brier — pure small-n noise, not an edge.

### Calibration Bins & Leg-Gate Interaction (`p_conf >= 0.80`)
Confirms Codex Manager's `[0.80, 0.85)` caveat directly on real Kalshi quotes:
- **`KXNCAAMBGAME`:** `[0.80,0.85)` hit **`76.19%`** vs `82.43%` pred (`n=63`); `[0.85,0.90)` hit **`76.19%`** vs `87.62%` pred (`n=63`); `[0.90,0.95)` hit `90.38%` (`n=52`); `[0.95,1.00)` hit `95.49%` (`n=133`). Dropped `A_only_conf` (`n=53`) hit **`64.15%`** (ROI `-11.93%`). Pairing with `Rule C` lifts `floor80` hit `86.82% -> 91.47%` (ROI `-2.70% -> -0.80% [-4.57%, +2.72%]`).
- **`KXNCAAMBSPREAD`:** `[0.80,0.85)` hit **`75.12%`** vs `82.42%` pred (`n=205`); `[0.85,0.90)` hit **`81.03%`** vs `87.51%` pred (`n=195`). `Rule C` lifts `floor80` hit `87.47% -> 92.86%` (ROI `+1.19% [-2.08%, +4.09%]`, indistinguishable from zero).
- **`KXNCAAMBTOTAL`:** `floor80_C` hits `88.48%`, ROI **`-2.98% [-5.19%, -0.85%]`** (strictly negative).

## Practical Takeaway
1. **Recommendation for Model Researcher (shadow/next model version, NOT a live edge):** `pg8_conf` is a genuine internal-model upgrade **for margins/spreads** (closing `-1.78` pts of early-season error vs DraftKings and `-0.0045` to `-0.0048` Brier on real Kalshi `GAME`/`SPREAD`), **not for totals** (keep global prior on totals). Still **must** be paired with a market-normal leg gate (`Rule B`/`C`) or C1 defensive calibration — standalone `pg8_conf` loses to the Kalshi ask everywhere.
2. **Do not build a betting strategy on `pg8_conf`:** `98.0%` of its shift relative to `pg8_global` is already priced by DraftKings closes (`c_mkt = +0.026`) and Kalshi ladders (`dB <= -0.00009`).
