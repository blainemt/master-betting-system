# REPORT — NCAAB Leg Gate (scout-2026-12-02-161 Rules A–D) vs Real Pre-Tip Kalshi Asks & Fees

- **Date:** 2026-12-23 PT
- **Prereg commit (before outcomes/ROI):** `49b97d9bf` (`PREREG.md`)
- **Paper only:** Zero bets, zero Kalshi API calls, zero live DB/process/config/model changes. Read-only on `data/cbb/`, `data/raw/gap_capture/cbb_game_lines.sqlite3`, and `research/ncaab/capture/`.
- **Seals respected:** `KXNCAAMBTEAMTOTAL` (13 settled PT dates), `2026-12-04_ncaab_wf/forecasts_frozen.jsonl`, and `2026-12-08_ncaab_forward/daily_forward_forecasts.jsonl` were **NOT** read.
- **Sample-overlap note:** Game outcomes (Dec 1–22) overlap `scout-2026-12-02-161` (`c7bab0c95`). The new evidence here is **timestamped pre-tip Kalshi asks + exact taker fees (`0.07*a*(1-a)`) + real-time Kalshi ladder-implied anchor + strict pre-tip frozen forecasts (`forecast_created_at <= observed_at < start_utc`) + `KXNCAAMBSPREAD` alts**.

## Verdicts

- **Calibration gate (`PASS_CAL`): PASS — stronger than DK-close study.**
  - On `KXNCAAMBGAME` (`min_games >= 5`, observable `mu_kalshi` anchor, `n=745` games, 20 PT dates): Rule C − Rule A hit lift is **+6.45 pp `[+4.58, +8.26]`** (`p_ge_2pp = 1.000`, **74.7%** volume). Post-Dec-2: **+6.61 pp `[+4.80, +8.22]`** (73.7% vol).
  - The 82 dropped `A_only` legs hit **65.85%** vs **85.96%** predicted (**−20.11 pp**!), losing **−8.60%** ROI `[-22.47, +1.47]`.
- **Executable edge gate (`PASS_EDGE`): FAIL (`NO_EDGE`) on every rule, every anchor, and both markets.**
  - Rule B hits **91.27%** vs **91.21%** predicted (+0.06 pp — dead-even with mid!), leaving **−1.07 pp** (**−1.16% ROI `[-4.98, +2.17]`**) after `ask 0.9185 + fee 0.0050`.
  - On `KXNCAAMBSPREAD` alts (`n=5,461..5,630` strikes, 20 PT dates), **every rule loses −1.66% to −1.98% ROI with every 95% CI strictly below zero**.
- **Operational takeaway (high confidence):** **Do not treat Rule B/C as a positive-EV betting edge.** It IS a **major defensive calibration / floor-test protection filter** (cuts `miss/20` from **3.02 → 1.74** on `KXNCAAMBGAME` and stops **−8.6% ROI** winner's-curse blowups).

## 1. Primary: `KXNCAAMBGAME` (`min_games >= 5`, Real-Time `mu_kalshi` Anchor, `n=745`, 20 PT Dates)

Overall un-thresholded Brier / Log-Loss (`n=745`):
- Model: Brier `0.18194`, LL `0.54228`
- Kalshi ladder normal (`sd=11.130222`): Brier `0.16907`, LL `0.49746`
- 0.15 Blend (`sd=11.141520`): Brier `0.16951`, LL `0.49923` (worse than pure Kalshi ladder)
- Kalshi ask directly: **Brier `0.16889`, LL `0.49699`** (best)

| Rule | n | Hit | Pred | Obs−Pred | Miss/20 (exp/obs) | Mean ask | Fee | Hit−Cost | Taker ROI [95% cl CI] | Ceil ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **A** (model ≥ 0.80) | 324 | 84.88% | 91.04% | −6.17 pp | 1.79 / 3.02 | 0.8698 | 0.0069 | −2.79 pp | −3.19% [−6.69, +0.39] | −3.84% |
| **B** (Kalshi-norm ≥ 0.80) | 275 | 91.27% | 91.21% | **+0.06 pp** | 1.76 / 1.75 | 0.9185 | 0.0050 | −1.07 pp | −1.16% [−4.98, +2.17] | −1.76% |
| **C** (both ≥ 0.80, vs mkt) | 242 | 91.32% | 91.91% | −0.59 pp | 1.62 / 1.74 | 0.9250 | 0.0046 | −1.64 pp | −1.76% [−5.64, +1.68] | −2.38% |
| **C** (best mirrored ask) | 242 | 91.32% | 91.91% | −0.59 pp | 1.62 / 1.74 | 0.9242 | 0.0047 | −1.56 pp | −1.68% [−5.57, +1.76] | −2.30% |
| **D** (0.15 blend ≥ 0.80) | 280 | 90.71% | 91.22% | −0.50 pp | 1.76 / 1.86 | 0.9161 | 0.0051 | −1.41 pp | −1.53% [−5.50, +1.91] | −2.13% |
| *A_only (dropped by C)* | 82 | **65.85%** | 85.96% | **−20.11 pp** | — | 0.7068 | 0.0137 | −6.20 pp | **−8.60%** [−22.47, +1.47] | −9.40% |
| *B_only (missed by A)* | 32 | 93.75% | 86.24% | +7.51 pp | — | 0.8722 | 0.0077 | +5.76 pp | +6.55% [−2.67, +14.43] | +6.12% |

Paired diffs: `C − A = +6.45 pp [+4.58, +8.26]` (`p_ge_2pp = 1.000`). Post-Dec-2 (`n=642`, 18 dates): `C − A = +6.61 pp [+4.80, +8.22]`, B ROI `−1.35% [−5.84, +2.71]`, C ROI `−1.79% [−6.43, +2.44]`. All `min_games` (`n=747`, only 2 early games `< 5`) is virtually identical.

### Edge-threshold diagnostic (proves winner's curse of raw model)
| Rule | `p − cost >= 0.00` | `p − cost >= 0.02` | `p − cost >= 0.04` |
|---|---|---|---|
| **A** (model) | n=203, hit 79.8%, ask 0.8267, **ROI −4.50%** | n=142, hit 73.2%, ask 0.7844, **ROI −7.90%** | n=105, hit 67.6%, ask 0.7468, **ROI −10.91%** |
| **B** (Kalshi-norm) | n=45, hit 100%, ask 0.9691, ROI +2.98%* | **n=0** | **n=0** |
| **C** (both vs mkt) | n=44, hit 100%, ask 0.9695, ROI +2.93%* | **n=0** | **n=0** |
| **D** (blend) | n=60, hit 90.0%, ask 0.9295, ROI −3.62% | **n=0** | **n=0** |

*All 44–45 `ge_0.00` legs for B/C are ~97¢ extreme favorites (zero margin for error; 2 misses erase 45 wins — not an actionable edge).

## 2. Parity & Early-Entry Checks (`KXNCAAMBGAME`, `min_games >= 5`, `n=810`, 22 PT Dates)

- **DK close parity (`closing_lines.parquet`, retrospective):** `PASS_CAL` (`C − A = +6.30 pp [+4.04, +8.29]`, 76.6% vol), `NO_EDGE`: A `−3.39%`, B `−1.09% [−4.87, +2.09]`, C `−2.06% [−6.33, +1.47]`, D `−1.47% [−5.37, +1.83]`, `A_only` `−9.15%` (n=83, 63.86% hit), `B_only` `+7.23% [−0.65, +14.96]` (n=42, 92.86% hit). Overall Brier: model `0.18450`, DK close `0.16832`, blend `0.16894`, Kalshi ask `0.16821`.
- **DK open diagnostic (`cbb_game_lines.sqlite3`, `is_open=1`, 727/819 strict pre-tip, 92 retrospective; `corr vs dk_close = 0.9675`):** `PASS_CAL` (`C − A = +5.38 pp [+3.26, +7.19]`, 78.0% vol), `NO_EDGE`: B `−0.08% [−3.36, +2.86]`, C `−2.04% [−6.17, +1.41]`, D `−0.97% [−4.39, +2.09]`.
  - **Note on `B_only` (small-n watch item, NOT a claim):** `B_only` hit 93.75% (n=32, `mu_kalshi`, +6.55% `[-2.67, +14.43]`), 92.86% (n=42, DK close, +7.23% `[-0.65, +14.96]`), and 95.83% (n=48, DK open, +12.07% `[+6.98, +17.34]`). Because **`B_only` on `KXNCAAMBSPREAD` alts (`n=743`) loses −1.75% `[-4.86, +1.52]`** and the game-winner slice mixes small `n` + retrospective DK opens, treat `B_only` strictly as a **low-confidence watch item for untouched K3** (Dec 23+ forward holdout), NOT a proved edge.

## 3. Secondary: `KXNCAAMBSPREAD` Alt Ladder (`min_games >= 5`, 20 PT Dates)

| Anchor / Rule | n | Hit | Pred | Ask | Fee | Hit−Cost | Taker ROI [95% cl CI] | Ceil ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **LOO** A | 5,474 | 89.66% | 92.02% | 0.9096 | 0.0051 | −1.81 pp | **−1.98%** [−3.24, −0.90] | −2.66% |
| **LOO** B | 5,630 | 91.26% | 92.45% | 0.9256 | 0.0046 | −1.75 pp | **−1.89%** [−3.29, −0.72] | −2.53% |
| **LOO** C | 4,881 | 92.19% | 93.36% | 0.9355 | 0.0040 | −1.76 pp | **−1.87%** [−3.20, −0.68] | −2.54% |
| **LOO** D | 5,626 | 91.31% | 92.44% | 0.9252 | 0.0046 | −1.67 pp | **−1.80%** [−3.06, −0.71] | −2.45% |
| **LOO** `A_only` | 593 | 68.80% | 85.89% | 0.6966 | 0.0140 | −2.25 pp | −3.17% [−10.09, +2.05] | −3.97% |
| **LOO** `B_only` | 743 | 85.33% | 86.45% | 0.8602 | 0.0083 | −1.52 pp | −1.75% [−4.86, +1.52] | −2.23% |
| **DK close** B | 5,554 | 91.50% | 92.55% | 0.9268 | 0.0045 | −1.63 pp | **−1.75%** [−3.14, −0.60] | −2.39% |
| **DK close** C | 4,837 | 92.41% | 93.41% | 0.9364 | 0.0040 | −1.62 pp | **−1.73%** [−3.02, −0.65] | −2.40% |

Calibration lift holds on alt spreads (`C − A = +2.53 pp [+1.97, +3.25]`, 89.2% vol), **but every taker rule loses ~1.7–2.0% ROI (significantly negative)**.

## 4. Confidence & Next Step
- **High confidence:** Market-normal gating (`Rule B`/`C`) replicates strongly on real pre-tip Kalshi asks (+6.45 pp hit lift on `KXNCAAMBGAME`, cutting `miss/20` from 3.02 to 1.74), and **still yields no taker edge** after ask + fee (−1.16% to −1.89%). Raw model's claimed edge over Kalshi ask is **negatively predictive** (−10.91% ROI when claiming +4 pp edge).
- **Low confidence (watch item only):** `KXNCAAMBGAME` `B_only` (small `n=32..48`, does not replicate on `KXNCAAMBSPREAD` `n=743`). Do not act on it; check prospectively on **K3** (Dec 23+ forward holdout).
- **Pending tonight (post-9:00 PM PT):** Daily `ncaab_leg_grid.py --refresh` + settle Dec 23 `KXNCAAMBTEAMTOTAL` **14th PT date** (first sealed look).
