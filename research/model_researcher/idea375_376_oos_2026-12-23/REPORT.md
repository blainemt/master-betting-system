# IDEA-375 (Skew-t / Asymmetric Alt-Spread Tails) & IDEA-376 (Signed Model-vs-Ask Shrinkage) — Out-of-Sample Walk-Forward Report

- **Date:** 2026-12-23 (PT)
- **Script:** `research/model_researcher/idea375_376_oos_2026-12-23/run_idea375_376.py`
- **Artifacts:** `results.json`, `REPORT.md`
- **Determinism & Inference:** `SEED = 20261223`, `B = 2000` game-clustered AND date-clustered 95% bootstrap CIs (ratio-estimator cluster bootstrap). Exact Kalshi taker ceil fee `ceil(7 * ask * (1 - ask)) / 100` alongside continuous `0.07 * ask * (1 - ask)`. Zero live wiring; all DBs opened strictly read-only (`?mode=ro`). Strictly zero `event_id` / `gid` overlap between train and test folds.

---

## Executive Verdicts & Counterarguments

| Idea / Variant | Verdict | Confidence | Key Bottom Line |
|---|---|---|---|
| **IDEA-375** (NBA Alt-Spread Skew-t / Fav-Dog Tail Model) | **KILL** | **High** | Directionally positive but statistically indistinguishable from noise. All 3 success gates fail in both full-season folds (`F1`, `F2`) and `2026-27 YTD`. Mild kurtosis (`3.37–3.40`, `df ≈ 15–16`) and `1.22–1.35 pp` fav-dog gap are too small to clear game/date CIs. |
| **V-375a** (NBA Alt-Totals & NHL Alt-Pucklines) | **KILL** | **High** (NBA totals) / **Moderate** (NHL +1.5) | NBA alt-totals are near-Gaussian (`kurt = 3.01–3.08`, `df → ∞`); `ST` hurts `2026-27 YTD`. NHL `+1.5` (`n=270` OOS games w/ real Kalshi asks) fails to beat `G0` or Kalshi `ask`, yielding **`-4.16%`** exact ceil-fee ROI. |
| **IDEA-376** (Signed Model-vs-Ask Shrinkage Calibrator) | **DEFENSIVE_CAL_WIN_NO_ROI_EDGE** | **High** | `beta_pos < beta_neg` holds overwhelmingly in every multi-season fold AND on Dec 3–22 real Kalshi asks (`beta_pos = -0.207` vs `beta_neg = +0.660`): model pessimism is informative while model optimism is anti-predictive. On Dec 8–22 rolling OOS asks (`n=21,102`), cuts Arm-A overconfidence (`p - hit`) by **`87.4%`** (`+7.31 pp → +0.92 pp`) and beats Raw, SymShrink, and Ask on LL/Brier. **However: ZERO executable ROI edge** (`+EV` ceil-fee ROI = **`-3.78%`**, `ask >= 0.80` = **`-5.65%`**), and on multi-season sharp book `fair` it loses to pure `fair` and `SymShrink` on Brier. |
| **V-376a** (Sport × YES/NO × Prop-vs-Game Interaction) | **KILL** | **High** | Slightly worse than pooled `SignedShrink` on Dec 8–22 real Kalshi rolling OOS (`dBrier = +0.00011 [-0.00018, +0.00043]`), weakens Arm-A calibration (`+1.73 pp` vs `+0.92 pp`), suffers small-cell separation (`NHL_YES` has only `n=2` rows with `p > ask`), and yields **`-3.40%`** ceil-fee ROI. |

### Lead Counterarguments (Why We Do Not Promote Either as an Edge)
1. **IDEA-375:** Even across `9,673–9,681` alt-spread rows per full season (`1,230–1,231` games), shifting from Gaussian `G0` to Student-t (`T0/T1`) or Fernandez-Steel Skew-t (`ST`) moves tail Brier by only `-0.00009` to `-0.00016` — less than half a standard error. Moreover, `ST`'s fitted skewness (`gamma = 1.02–1.06`, positive sample skew `+0.09–0.15`) partially fights its negative location (`mu = -0.55 to -1.20`), so `ST` cuts the fav-dog calibration gap by only `2.5%–37.5%` (missing the `>= 50%` gate in every fold). Real Kalshi NBA alt-spread asks are also absent from `forward_tracker` and graded `real_kalshi_combos.jsonl` (`n=0`), so no live pricing edge can be established.
2. **IDEA-376:** The calibration win on Dec 2026 Kalshi asks is **purely defensive** (removing Kalshi ask vig and penalizing overconfident `p_raw > ask` predictions while trusting `p_raw < ask` warnings). Against vig-free book `fair` across 943k multi-season legs, `SignedShrink` is **worse** than both pure `fair` (`+0.000101` F1, `+0.000075` F2) and symmetric shrinkage (`+0.000036` F1, `+0.000040` F2) on Brier. On real Kalshi asks, betting every leg where `p_signed > ask + ceil_fee` loses **`-3.78%`** (`95% CI [-6.74%, -0.73%]`). Do **not** confuse a defensive probability calibrator / bad-leg filter with an executable positive-EV betting signal.

---

## Part 1: IDEA-375 — NBA Alt-Spread Skew-t / Fav-Dog Asymmetric Tail Model

### 1.1 Data & Exact IDEA-370 Folds
- **Sources:** `research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv` (`2023-24`: 1,231; `2024-25`: 1,230; `2025-26`: 1,231) + read-only `data/game_lines.db` (`2026-27 YTD`: 414 games). Pick'em games (`abs_spread == 0`) excluded from fav/dog split (1 game in 2023-24). Zero `event_id` overlap asserted on every fold.
- **Residual & Rungs:** `r = fav_margin - abs_spread`. Favorite covers `+k` cushion iff `r > -k`; Dog covers `+k` cushion iff `r < +k`. Primary `p >= 0.80` rungs: `k in {11.5, 12.5, 13.5, 14.5}`.
- **Models (all fit strictly on train fold by exact MLE):** `G0` (symmetric Gaussian, `mu=0`), `G1` (Gaussian with fitted `mu`), `T0` (symmetric Student-t, `mu=0`), `T1` (location-scale Student-t), `ST` (Fernandez-Steel Skew-t `mu, sigma, df, gamma`, CDF derivative verified against analytic PDF to `< 1e-6`).

### 1.2 Fitted Parameters & OOS Performance (`p >= 0.80` Rungs `11.5–14.5`)

| Fold (Train → Test) | Model | Train Params | Pooled `delta_Brier` vs G0 [Game 95% CI] | Date 95% CI | Pooled `delta_LL` vs G0 [Game 95% CI] | Fav / Dog Err (pp) | Gap Cut vs G0 |
|---|---|---|---|---|---|---|---|
| **F1** (`23-24 → 24-25`, 1,230g, 9,673 rows) | `G0` | `s=13.579` | BASE (`B=0.132703`, `LL=0.435185`) | — | BASE | `+0.60 / +1.82` (`1.22`) | — |
| | `G1` | `mu=-0.035, s=13.579` | `-0.000006 [-0.000021, +0.000009]` | `[-0.000019, +0.000008]` | `-0.000020 [-0.000075, +0.000035]` | `+0.65 / +1.77` | `+7.9%` |
| | `T0` | `s=12.681, df=15.47` | `-0.000135 [-0.000342, +0.000081]` | `[-0.000345, +0.000080]` | `-0.000486 [-0.001276, +0.000244]` | `-0.25 / +0.97` | `0.0%` |
| | `T1` | `mu=-0.124, s=12.671, df=15.30` | `-0.000159 [-0.000377, +0.000068]` | `[-0.000367, +0.000061]` | `-0.000571 [-0.001422, +0.000241]` | `-0.04 / +0.73` | `+36.8%` |
| | **`ST`** | `mu=-1.195, s=12.689, df=16.17, g=1.056` | `-0.000137 [-0.000343, +0.000070]` | `[-0.000344, +0.000081]` | `-0.000487 [-0.001238, +0.000235]` | `-0.21 / +0.98` | `+2.5%` |
| **F2** (`23-25 → 25-26`, 1,231g, 9,681 rows) | `G0` | `s=13.573` | BASE (`B=0.135092`, `LL=0.440973`) | — | BASE | `+0.21 / +1.47` (`1.27`) | — |
| | `T0` | `s=12.651, df=15.07` | `-0.000072 [-0.000296, +0.000136]` | `[-0.000299, +0.000162]` | `-0.000253 [-0.001057, +0.000559]` | `-0.67 / +0.59` | `0.0%` |
| | `T1` | `mu=-0.149, s=12.644, df=14.97` | `-0.000100 [-0.000324, +0.000135]` | `[-0.000358, +0.000150]` | `-0.000352 [-0.001219, +0.000505]` | `-0.41 / +0.32` | `+42.3%` |
| | **`ST`** | `mu=-0.602, s=12.660, df=15.34, g=1.023` | `-0.000093 [-0.000312, +0.000133]` | `[-0.000344, +0.000153]` | `-0.000326 [-0.001122, +0.000478]` | `-0.48 / +0.44` | `+27.5%` |
| **F3** (`23-26 → 26-27 YTD`, 414g, 3,265 rows) | `G0` | `s=13.690` | BASE (`B=0.131633`, `LL=0.432848`) | — | BASE | `+0.93 / +2.28` (`1.35`) | — |
| | `T1` | `mu=-0.180, s=12.763, df=15.15` | `-0.000249 [-0.000644, +0.000169]` | `[-0.000664, +0.000208]` | `-0.000854 [-0.002269, +0.000702]` | `+0.37 / +1.07` | `+47.9%` |
| | **`ST`** | `mu=-0.545, s=12.775, df=15.43, g=1.019` | `-0.000244 [-0.000635, +0.000143]` | `[-0.000638, +0.000193]` | `-0.000837 [-0.002277, +0.000697]` | `+0.31 / +1.16` | `+37.5%` |

- **Gate Check (IDEA-375):**
  1. OOS `delta_Brier` 95% CI `< 0` in both `F1` and `F2`: **FAIL** (every model crosses 0 on both game and date CIs).
  2. Positive OOS LL gain (`delta_LL` 95% CI `< 0`) in both `F1` and `F2`: **FAIL** (point estimates slightly favorable, all CIs cross 0; continuous density LL gain also crosses 0 in all 3 folds: `ST` F1 `+0.00223 [-0.00228, +0.00730]`, F2 `+0.00314 [-0.00179, +0.00875]`).
  3. `>= 50%` reduction in fav-vs-dog calibration gap: **FAIL** (`ST` achieves `2.5% / 27.5% / 37.5%`; `T1` achieves `36.8% / 42.3% / 47.9%`).
- **Real Kalshi NBA Alt-Spread Audit:** `forward_tracker/log.jsonl` contains only NBA player props (`points`, `rebounds`, `assists`, `threes`); `data/real_kalshi_combos.jsonl` contains **0** unique graded `KXNBASPREAD` legs with settled outcomes.

### 1.3 V-375a — NBA Alt-Totals & NHL Alt-Pucklines
- **NBA Alt-Totals (`p >= 0.80` rungs `16.5–24.5`):** Train kurtosis is `3.080` (F1), `3.016` (F2), `3.012` (F3) — virtually Gaussian (`df → ∞`).
  - `ST` vs `G0`: F1 `dBrier = -0.000018 [-0.000226, +0.000193]`, F2 `+0.000010 [-0.000040, +0.000058]`, F3 `+0.000221 [-0.000280, +0.000717]` (and over/under gap worsens by `-269%` in F3). **KILL.**
- **NHL Alt-Pucklines (`+1.5` fav & dog, 2026-27 rolling OOS):** Using `kalshi_nhl_spread_2026_study.csv` (Nov 28–29 excluded; multi-season 2023–25 NHL game lines not on disk): Train first 150 games (`Oct 23–Nov 14`) → Test 270 games (`Nov 14–Dec 22`, 540 fav+dog legs) with real Kalshi asks (`ask Brier = 0.19545`).
  - `G0`: `B = 0.19683` (`dB vs ask = +0.00137 [-0.00337, +0.00637]`), `+EV` ceil-fee ROI = `-0.32%` (`n=289`).
  - `ST`: `B = 0.19604` (`dB vs G0 = -0.00079 [-0.00362, +0.00192]`; `dB vs ask = +0.00059 [-0.00232, +0.00357]`), `+EV` ceil-fee ROI = **`-4.16%`** (`n=241`). **KILL.**

---

## Part 2: IDEA-376 — Signed (Asymmetric) Model-vs-Ask Shrinkage Calibrator (+ V-376a)

### 2.1 Multi-Season Walk-Forward (Book No-Vig `fair` Anchor, `n = 943,816` legs)
- **Dataset:** `fs_parlay_legs.parquet` (NBA 2023–26, `n=773,152`, exact `p_prior` verified `corr=0.999916`) + `fs_parlay_scored_{nfl,nhl,ncaab}.parquet` (`n=170,664`). Zero `gid` overlap asserted.
- **Model:** `logit(p_cal) = a + logit(mkt) + beta_pos * max(0, d) + beta_neg * min(0, d)`, where `d = logit(p_raw) - logit(mkt)`.

| Fold (Train → Test) | `a` | `beta_pos` (SE) | `beta_neg` (SE) | `b_pos < b_neg`? | Brier: Raw / Mkt / Sym / Signed | Signed vs Raw `dBrier` [Game CI] | Signed vs Sym `dBrier` [Game CI] | Signed vs Mkt `dBrier` [Game CI] |
|---|---|---|---|---|---|---|---|---|
| **F1** (`23-24 → 24-25`, 337,887 legs, 6,491g) | `+0.0059` | **`-0.0316`** (0.0080) | **`+0.1323`** (0.0099) | **YES** (>12 SE) | `0.187377 / 0.174974 / 0.175039 / 0.175075` | `-0.012302 [-0.013441, -0.011232]` | `+0.000036 [+0.000006, +0.000068]` | `+0.000101 [+0.000031, +0.000175]` |
| **F2** (`23-25 → 25-26`, 329,227 legs, 6,470g) | `+0.0102` | **`-0.0381`** (0.0055) | **`+0.0919`** (0.0066) | **YES** (>15 SE) | `0.188696 / 0.176119 / 0.176154 / 0.176194` | `-0.012502 [-0.013590, -0.011360]` | `+0.000040 [+0.000017, +0.000064]` | `+0.000075 [+0.000032, +0.000117]` |

- **Date-clustered CIs (Multi-Season):** Identical conclusions — Signed vs Raw F1 `[-0.013922, -0.011001]`, F2 `[-0.013948, -0.011245]`; Signed vs Mkt F1 `[+0.000030, +0.000173]`, F2 `[+0.000024, +0.000129]`. Log-loss vs Raw is huge (`-0.04159` F1, `-0.04143` F2), flat vs Sym (`-0.000056` F1, `+0.000004` F2), and flat vs Mkt (`+0.000061` F1, `+0.000052` F2).
- **Methodological note on per-sport symmetry:** In `fs_parlay_scored_{nfl,nhl,ncaab}`, every contract appears as an exact YES/NO complementary pair with `fair_YES + fair_NO = 1`, which mathematically forces `d_NO = -d_YES` and therefore `beta_pos == beta_neg` when pooled across both sides. Asymmetry emerges strongly in **NBA** (`beta_pos = -0.0792 / -0.0881` vs `beta_neg = +0.2286 / +0.1769`) and on **real Kalshi asks** (where `ask_YES + ask_NO > 1` and legs are filtered to candidate high-probability contracts).

### 2.2 Dec 3–22, 2026 Real Kalshi Asks (`forward_tracker`, `n = 28,229` unique settled legs)
- **Universe:** `14,357` NCAAB game lines (`spread`, `total`, `moneyline`), `11,736` NBA player props (`pts`, `reb`, `ast`, `3pt`), `2,136` NHL player props (`pts`) across 19 dates (`2026-12-03` to `2026-12-22`). Latest pre-tip quote per `(ticker, side)`.
- **Zero-Refit Transfer from Multi-Season F2 (`n = 28,229`):**
  - Brier: Raw `0.13247` | Live `cal_p` `0.13159` | Pure Ask `0.12713` | `Sym_ZR` `0.12709` | **`Signed_ZR` `0.12697`**.
  - `Signed_ZR` beats Raw (`-0.00550 [-0.00743, -0.00366]`), beats `Sym_ZR` (`-0.00013 [-0.00020, -0.00005]`), AND beats Pure Ask (`-0.00016 [-0.00025, -0.00008]`, `dLL = -0.00130 [-0.00192, -0.00079]`).
- **Strictly Rolling-Date OOS (`2026-12-08` to `2026-12-22`, burn-in Dec 3–7; `n = 21,102` legs, 656 games, 14 dates):**
  - Last expanding-window fit (`n_train = 26,174`): `a = +0.1455`, **`beta_pos = -0.2363`**, **`beta_neg = +0.6881`** (full-Dec descriptive fit: `beta_pos = -0.2072 ± 0.0394` vs `beta_neg = +0.6603 ± 0.0359`).

| Model (Rolling OOS Dec 8–22) | Brier | Log-Loss | `dBrier` vs Ask [Game CI] | `dLL` vs Ask [Game / Date CI] | Arm A (`p >= ask`) `n` / `hit-ask` / `p-hit` | Arm B `hit-ask` | `+EV` Ceil-Fee ROI (All / `ask>=0.80`) |
|---|---|---|---|---|---|---|---|
| `Raw (model_p)` | `0.13254` | `0.42996` | `+0.00585` | `+0.01932` | `8,838 / -0.29pp / +7.31pp` | `-1.27pp` | `-1.86%` (`n=7,078`) / `-1.25%` (`n=3,450`) |
| `Live cal_p` | `0.13151` | `0.42684` | `+0.00482` | `+0.01620` | `8,309 / -0.28pp / +5.69pp` | `-1.24pp` | `-2.80%` (`n=4,618`) / `-2.19%` (`n=2,164`) |
| `Pure Ask` | `0.12669` | `0.41064` | BASE | BASE | — | — | — |
| `SymShrink OOS` | `0.12712` | `0.40991` | `+0.00043` | `-0.00073` | `5,192 / -0.44pp / +2.91pp` | `-1.00pp` | `-4.35%` (`n=2,566`) / `-3.71%` (`n=941`) |
| **`SignedShrink OOS`** | **`0.12577`** | **`0.40609`** | **`-0.00092 [-0.00174, -0.00014]`** | **`-0.00456 [-0.00793, -0.00144]`** / `[-0.01158, -0.00005]` | **`8,395 / +0.04pp / +0.92pp`** | `-1.46pp` | **`-3.78%`** (`n=1,712`, cont `-3.31%`) / **`-5.65%`** (`n=963`) |
| `V-376a (Sport×Side)` | `0.12588` | `0.40650` | `-0.00081 [-0.00167, -0.00003]` | `-0.00414 [-0.00752, -0.00118]` | `7,184 / -0.29pp / +1.73pp` | `-1.16pp` | **`-3.40%`** (`n=3,003`, cont `-2.85%`) / **`-3.90%`** (`n=1,504`) |

- **SignedShrink vs SymShrink (Rolling OOS Dec 8–22):** Significant win on BOTH game and date CIs — `dBrier = -0.00135` (game `[-0.00223, -0.00052]`, date `[-0.00225, -0.00045]`), `dLL = -0.00383` (game `[-0.00615, -0.00156]`, date `[-0.00662, -0.00135]`).
- **SignedShrink vs Ask (Date CI):** `dBrier` date CI is `[-0.00260, +0.00019]` (barely crosses 0 on 14 dates), while `dLL` date CI is strictly `< 0` (`[-0.01158, -0.00005]`).
- **Arm-A Overconfidence Cut:** **`87.4%`** reduction vs Raw (`+7.31 pp → +0.92 pp`) and **`83.8%`** reduction vs Live `cal_p` (`+5.69 pp → +0.92 pp`), easily passing the `>= 50%` gate.
- **Executable ROI Verdict:** Even after 87% overconfidence removal, equal-$1 game-clustered 95% CI on `SignedShrink` `+EV` legs (`p_signed > ask + ceil_fee`, `n=1,712`) is **`-3.62% [-6.74%, -0.73%]`** (per-contract-cost ceil-fee ROI **`-3.78%`**, continuous-fee **`-3.31%`**). Calibration improvement is **real and defensive**, NOT an executable betting edge.

### 2.3 V-376a — Sport × YES/NO × Prop-vs-Game Interaction
- **Per-Sport × Side Asymmetry (Dec 3–22 descriptive):** `beta_pos < beta_neg` holds in **5 of 5 populated cells**:
  - `NBA_NO` (`prop`, `n=7,593`): `b_pos=-0.0884`, `b_neg=+0.7704`
  - `NBA_YES` (`prop`, `n=4,143`): `b_pos=-0.4572`, `b_neg=+0.6169`
  - `NCAAB_NO` (`game`, `n=8,530`): `b_pos=-0.1489`, `b_neg=+0.4306`
  - `NCAAB_YES` (`game`, `n=5,860`): `b_pos=-0.1781`, `b_neg=+0.5480`
  - `NHL_NO` (`prop`, `n=2,082`): `b_pos=+0.0420`, `b_neg=+1.0455`
  - `NHL_YES` (`prop`, `n=54`): only `n=2` legs with `p > ask` (both hit → complete separation, `b_pos=+70.98`).
- **Rolling OOS vs Pooled `SignedShrink`:** `V-376a` is slightly worse overall (`dBrier = +0.00011 [-0.00018, +0.00043]`, `dLL = +0.00042 [-0.00065, +0.00156]`). By sport: NBA `0.13511 vs 0.13506`, NCAAB `0.11674 vs 0.11652`, NHL `0.13375 vs 0.13408` (tiny NHL gain does not offset NCAAB/NBA noise and small-cell separation). On multi-season F2, `V-376a` beats pooled `SignedShrink` (`-0.000083 [-0.000162, -0.000002]`) mainly by separating NBA alt-props from symmetric YES/NO sports, but still fails to beat book `fair` on Brier (`-0.000009 [-0.000099, +0.000080]`). **KILL V-376a** — if defensive signed shrinkage is ever wired in shadow/reporting, use the parsimonious pooled 3-parameter `SignedShrink` (or regularized `beta_pos <= 0.1`), never unregularized `sport × side` cells.
