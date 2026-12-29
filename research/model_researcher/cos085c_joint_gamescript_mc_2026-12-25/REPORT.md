# CoS-085C Deliverable (3) — Joint NBA Game-Script Monte Carlo Simulator OOS Report

- **Date:** 2026-12-25 (America/Los_Angeles)
- **Preregistration:** `PREREG.md` (commit `9becf09e3`, SHA-256: `6a7746bb22d9861d4c2520cf304af5ed3fe0b1ac40a47b8d4c316ffadb926166`)
- **Code & Artifacts:** `joint_gamescript_mc.py`, `eval_oos.py`, `results.json`
- **Scope:** Paper-only, strictly out-of-sample evaluation. **0 live wiring.**

---

## Executive Verdict & Counterarguments First

### Counterarguments & Limitations (Lead)
1. **ZERO Standalone Taker Edge on Kalshi F3 (`KILL` for standalone betting — Confidence: `HIGH`):**
   - `MC_JOINT_STANDALONE` loses to `B1_MARKET_CLOSE` (Kalshi mid) on F3 overall single-leg Brier (`0.140351` vs `0.134856`, `delta = +0.005495`, 95% date-clustered CI `[+0.004270, +0.006701]`) and Log-Loss (`0.448250` vs `0.431869`, `delta = +0.016381`, CI `[+0.012206, +0.020695]`).
   - It also trails `B1_CURRENT_MODEL` (`0.138885` Brier / `0.443597` LL) on overall F3 single-leg scoring because standalone MC uses only raw lag-1 2026-27 per-minute rates + `proj_minutes` (no opponent defense, injury usage redistribution, or market anchoring).
   - Net taker ROI after Kalshi ceil fee `ceil(7 * ask * (1 - ask)) / 100` is negative across all tested thresholds: **`-10.79%`** at `>=2pp` (`n=2,838`, date-clustered PnL CI `[-0.0467, -0.0169]`), **`-13.22%`** at `>=5pp` (`n=1,290`), and **`-5.21%`** at `>=8pp` (`n=570`).
2. **Pure Joint-Correlation Delta on Average SGPs is Small (~0.0001-0.0003 Brier) and Underpowered on 16-Date F3 (Confidence: `HIGH`):**
   - When anchored to Kalshi mid via Sklar's theorem (`MC_JOINT_ANCHORED_MARKET` vs `B1_MARKET_CLOSE_INDEP`), the 95% date-clustered and game-clustered bootstrap CIs on F3 (`16-17` ET dates, `104-105` games) cross zero at 2-leg (`delta Brier = -0.000028`, date CI `[-0.000156, +0.000105]`), 3-leg (`-0.000039`, CI `[-0.000269, +0.000249]`), and 4-leg (`-0.000305`, date CI `[-0.000645, +0.000100]`, game CI `[-0.000641, +0.000028]`).
   - Mechanistically, in non-blowout games, positive shared game-script correlation (pace, team efficiency, blowout pulls) is partially offset by within-team shot/rebound cannibalization (`pts_pts = -0.1041`, `reb_reb = -0.0395`, `ast_ast = -0.0410`) and opponent missed-shot rebound coupling (`beta_reb_eopp = -0.6329`).
3. **2026-27 Box History Coverage:** `data/raw/nba_v2/box` + `data/raw/nba_box` span `2026-10-20` to `2026-12-23` ET (shrunk toward role priors when a player has `<6` prior games).

### Final Verdict
- **Standalone Probability / Taker Betting:** **`KILL`** (Confidence: `HIGH`). Kalshi mid dominates overall single-leg Brier/LL and taker ROI is `-5.2%` to `-13.2%`.
- **Joint-Pricing / Blowout-Risk Engine (Anchored to Kalshi Mid / Calibrated Marginals):** **`HOLD — SHADOW-READY FOR SGP PRICING & BLOWOUT STRESS-TESTING`** (Confidence: `MODERATE`).
  - Strictly out-of-sample on the **1,225-game 2025-26 full-season walk-forward**, Joint Game-Script MC beats BOTH `B0_INDEP_NB` AND repo `engine/sim.py` static pairwise Gaussian copula (`B0_PAIRWISE_COPULA`) on 2-leg, 3-leg, AND 4-leg SGPs with **100% of 95% CIs (date- and game-clustered) strictly `< 0`**.
  - On **real Kalshi F3**, `MC_JOINT_STANDALONE` achieves the **lowest upper-tail `0.80-0.95` ECE of all 4 models (`0.00474` = 0.47 pp)** vs Kalshi mid (`0.01125`) and current model (`0.01768`), and `MC_JOINT_ANCHORED_MARKET` is directionally #1 on 2/3/4-leg real Kalshi SGP Brier & Log-Loss (awaiting `>=300` F3 games to clear 95% CI).
  - **Direct Operational Answer to Dec 25 `MIA@BOS` (11/12 Tickets Busted):** Blowouts (`|margin| >= 20`) cut 4-leg starter SGP joint-hit rates by **`-8.23 pp`** (`68.89% -> 60.66%`) and multiply `2+` simultaneous misses by **`1.61x`** (`3.93% -> 6.33%`). The immediate live risk control for Bet Placer (`CoS-085B`) is **hard per-game leg-concentration caps across tickets** + **Kalshi-mid anchoring**, with `MC_JOINT_ANCHORED_MARKET` as a shadow SGP blowout-tail pricer replacing static pairwise copulas.

---

## 1. Structural Parameters Fitted Strictly on TRAIN (2023-24 & 2024-25)

Fitted on `2,453` games (`48,980` player-games, `season in {2023, 2024}`), then frozen for all OOS tests:

| Mechanism | Empirical TRAIN Fit | Interpretation (Links to `MIA@BOS` Autopsy `d687aa248`) |
|---|---|---|
| **Game Margin Residual `M_g`** | Student-t `df = 16.08`, `scale = 13.34`, `HCA = +1.92` | Heavy-tailed blowout frequency around pregame spread |
| **Shared Game Pace `P_g`** | `sigma_pace = 0.0435` (4.35% possession SD) | Shared game possession multiplier across all players |
| **Team Efficiency `E_{t,g}`** | `corr(e_diff, eps_M) = 0.9536`, `sigma_esum = 0.1519` | Margin-coupled team shooting efficiency shock |
| **Team-Shooting-to-Assist Coupling** | `beta_pts = +1.0147`, `beta_tpm = +1.2797`, **`beta_ast = +1.0080`** | **1-to-1 coupling**: cold team FG% (MIA 34% FG) collapses scorers & playmaker assists together |
| **Missed-Shot Rebound Coupling** | `beta_reb_eteam = +0.0875`, **`beta_reb_eopp = -0.6329`** | Opponent cold shooting generates extra defensive rebounds |
| **Symmetric Blowout Starter-Pull** | Trailing starter `30+`: **`0.874x`**; Leading starter `30+`: **`0.815x`** | **Both** teams pull starters in Q4 blowouts (leading starters pulled even harder: `-18.5%`, matching PG 2.0 Q4 min on +46 BOS) |
| **2-Component Minutes Mixture** | Starter `p_short = 2.62%` (`mean = 0.467x`); Bench `p_short = 23.32%` (`0.393x`) | Captures foul-trouble / early-exit / sudden benching downside tail |
| **NB2 Overdispersion (`alpha`)** | Uncond `PTS 0.1655 / REB 0.1002 / AST 0.0985 / 3PM 0.1428` -> Cond `0.0751 / 0.0130 / 0.0214 / 0.0105` | Game-script layers explain >50% of unconditional PTS overdispersion and >78% of REB/AST/3PM overdispersion |
| **Within-Team Residual Copula** | Same-player `pts_tpm = +0.606`; Teammates `pts_pts = -0.104`, `reb_reb = -0.040`, `pts_ast = +0.034` | Captures residual shot/rebound cannibalization & teammate assist linkage |

---

## 2. OOS Test Panel A — Full-Season 2025-26 Walk-Forward (1,225 Games, 163 Dates)

### 2A. Single-Leg Calibration (`n = 209,608` prop evaluations; `n = 30,678` at `p_nb >= 0.80`)

| Model | Overall Brier | Overall LL | `[0.80,0.85)` Bias | `[0.85,0.90)` Bias | `[0.90,0.95)` Bias | Upper-Tail ECE (`0.80-0.95`) |
|---|---:|---:|---:|---:|---:|---:|
| **`MC_JOINT_STANDALONE`** | **`0.193575`** | **`0.568741`** | `-1.52 pp` | `-1.63 pp` | `-1.29 pp` | **`0.01472`** |
| `B0_INDEP_NB` | `0.194275` | `0.570686` | `-2.19 pp` | `-2.98 pp` | `-2.15 pp` | `0.02442` |
| `B0_INDEP_GAUSS` | `0.194371` | `0.571311` | `-2.58 pp` | `-4.69 pp` | `-4.73 pp` | `0.03776` |

- **Clustered Bootstrap (`B = 2,000`):**
  - `MC - B0_INDEP_NB` overall: Brier **`-0.000700`** (date CI `[-0.000847, -0.000558]`, game CI `[-0.000846, -0.000550]`); Log-Loss **`-0.001945`** (date CI `[-0.002369, -0.001515]`).
  - `MC - B0_INDEP_NB` upper-tail (`p_nb >= 0.80`, `n = 30,678`): Brier **`-0.001553`** (`[-0.001848, -0.001258]`); Log-Loss **`-0.007179`** (`[-0.008563, -0.005783]`). Cuts upper-tail ECE by **40% vs NB** and **61% vs Gaussian**.

### 2B. Multi-Leg Starter SGP Joint Hit & Joint Bust (`B0_INDEP_NB in [0.80, 0.95]`, Distinct Starters)

| Combo | Model | `n` | Emp Hit | Mean `P_hit` | Brier | Log-Loss | Emp `2+ Miss` | Pred `2+ Miss` | `Delta Brier vs Indep` (Date 95% CI) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| **2-Leg SGP** | `B0_INDEP_NB` | 7,231 | 82.95% | 76.43% | 0.143724 | 0.463327 | 0.68% | 1.58% | — |
| | `B0_PAIRWISE_COPULA` | 7,231 | 82.95% | 76.41% | 0.143869 | 0.463659 | 0.68% | 1.59% | `+0.000145` |
| | `MC_JOINT_ANCHORED_NB` | 7,231 | 82.95% | 76.47% | 0.143641 | 0.463087 | 0.68% | 1.62% | **`-0.000083`** `[-0.000131, -0.000037]` |
| | **`MC_JOINT_STANDALONE`** | 7,231 | 82.95% | 79.91% | **0.140403** | **0.453284** | 0.68% | 1.15% | **`-0.003321`** `[-0.004240, -0.002387]` |
| **3-Leg SGP** | `B0_INDEP_NB` | 7,095 | 74.36% | 66.82% | 0.194005 | 0.576865 | 1.97% | 4.34% | — |
| | `B0_PAIRWISE_COPULA` | 7,095 | 74.36% | 66.84% | 0.194207 | 0.577277 | 1.97% | 4.35% | `+0.000202` |
| | `MC_JOINT_ANCHORED_NB` | 7,095 | 74.36% | 66.94% | 0.193813 | 0.576429 | 1.97% | 4.44% | **`-0.000192`** `[-0.000294, -0.000084]` |
| | **`MC_JOINT_STANDALONE`** | 7,095 | 74.36% | 71.51% | **0.189276** | **0.565558** | 1.97% | 3.20% | **`-0.004728`** `[-0.006425, -0.003026]` |
| **4-Leg SGP** | `B0_INDEP_NB` | 6,825 | 68.89% | 58.46% | 0.222028 | 0.636265 | 3.93% | 7.95% | — |
| | `B0_PAIRWISE_COPULA` | 6,825 | 68.89% | 58.46% | 0.222291 | 0.636777 | 3.93% | 7.97% | `+0.000263` |
| | `MC_JOINT_ANCHORED_NB` | 6,825 | 68.89% | 58.65% | 0.221683 | 0.635542 | 3.93% | 8.07% | **`-0.000345`** `[-0.000519, -0.000176]` |
| | **`MC_JOINT_STANDALONE`** | 6,825 | 68.89% | 64.00% | **0.213704** | **0.618433** | 3.93% | 5.88% | **`-0.008324`** (LL `-0.017832`) |

- **Pure Correlation vs Repo Static Pairwise Copula (`MC_JOINT_ANCHORED_NB - B0_PAIRWISE_COPULA`):**
  - 2-leg: Brier **`-0.000228`** (date CI `[-0.000407, -0.000057]`).
  - 3-leg: Brier **`-0.000394`** (date CI `[-0.000645, -0.000156]`), LL **`-0.000848`** (`[-0.001413, -0.000307]`).
  - 4-leg: Brier **`-0.000608`** (date CI `[-0.000919, -0.000317]`), LL **`-0.001235`** (`[-0.001877, -0.000636]`).
- **Blowout Regime Collapse (4-Leg Starter SGPs, Panel A):**
  - All games (`n = 6,825`): Emp Joint Hit = **`68.89%`**, Emp `2+ Miss` = **`3.93%`**.
  - `|margin| >= 15` (`n = 2,528`): Emp Joint Hit = **`62.82%`** (`-6.07 pp`), Emp `2+ Miss` = **`5.02%`**.
  - `|margin| >= 20` (`n = 1,548`): Emp Joint Hit = **`60.66%`** (`-8.23 pp`), Emp `2+ Miss` = **`6.33%`** (**`1.61x`** all-game rate).
- **Cross-Game Sanity Check (Different Games, Same Slate Date):**
  - 2-leg (`n=1,224`): MC Brier `0.151964` vs NB `0.154090`; 3-leg (`n=1,214`): `0.181683` vs `0.187620`; 4-leg (`n=1,190`): `0.217079` vs `0.224188`.

---

## 3. OOS Test Panel B — Real Kalshi F3 NBA Prop Panel (Dec 3 - Dec 25, 2026 ET)

- **Panel:** `13,527` finalized pregame YES prop legs across `105` games and `17` ET slate dates (`KXNBAPTS`, `KXNBAREB`, `KXNBAAST`, `KXNBA3PT`), joined from `quote_time_log` + `results.jsonl` with `UTC -> America/New_York` ET conversion. Zero `fs_parlay_legs` rows.

### 3A. Single-Leg Calibration (`n = 13,527`)

| Model | Overall Brier | Overall LL | `[0.80,0.85)` Emp / Bias | `[0.85,0.90)` Emp / Bias | `[0.90,0.95)` Emp / Bias | Upper-Tail ECE (`0.80-0.95`) |
|---|---:|---:|---:|---:|---:|---:|
| **`B1_MARKET_CLOSE` (Kalshi mid)** | **`0.134856`** | **`0.431869`** | 82.25% / `+0.07 pp` | 89.83% / `-2.39 pp` | 91.30% / `+0.62 pp` | `0.01125` |
| `B1_CURRENT_MODEL` (`model_p`) | `0.138885` | `0.443597` | 86.10% / `-3.64 pp` | 88.07% / `-0.69 pp` | 91.81% / `+0.48 pp` | `0.01768` |
| `B0_INDEP_NB` | `0.140662` | `0.449144` | 83.84% / `-1.28 pp` | 88.19% / `-0.80 pp` | 92.95% / `-1.08 pp` | `0.01042` |
| `MC_JOINT_STANDALONE` | `0.140351` | `0.448250` | 83.11% / `-0.64 pp` | 87.28% / `+0.20 pp` | 92.79% / `-0.64 pp` | **`0.00474`** |

- `MC_JOINT_STANDALONE` vs `B0_INDEP_NB`: Brier **`-0.000311`** (date CI `[-0.000644, -0.000013]`, game CI `[-0.000611, -0.000003]`) — statistically significant improvement over independent NB2 on real Kalshi props, with **best-in-class 0.47 pp upper-tail ECE**.
- `MC_JOINT_STANDALONE` vs `B1_MARKET_CLOSE`: Brier `+0.005495` (`[+0.004270, +0.006701]`) — Kalshi mid remains substantially sharper overall.

### 3B. Real Kalshi Multi-Leg SGP Evaluation (`mid in [0.80, 0.96]`, Distinct Players per Game)

| Combo | Model | `n` | Emp Hit | Mean `P_hit` | Brier | Log-Loss | Emp `2+ Miss` | Pred `2+ Miss` | `Delta Brier vs Mkt Indep` (Date 95% CI) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| **2-Leg SGP** | `B1_MARKET_CLOSE_INDEP` | 1,249 | 79.34% | 76.17% | 0.163510 | 0.508183 | 1.36% | 1.62% | — |
| | `B0_PAIRWISE_COPULA_MKT` | 1,249 | 79.34% | 76.16% | 0.163542 | 0.508239 | 1.36% | 1.63% | `+0.000032` |
| | **`MC_JOINT_ANCHORED_MARKET`** | 1,249 | 79.34% | 76.14% | **0.163482** | **0.508118** | 1.36% | 1.59% | `-0.000028` `[-0.000156, +0.000105]` |
| | `B1_CURRENT_MODEL_INDEP` | 1,249 | 79.34% | 71.48% | 0.173607 | 0.532217 | 1.36% | 2.41% | `+0.010097` |
| **3-Leg SGP** | `B1_MARKET_CLOSE_INDEP` | 1,248 | 69.39% | 66.45% | 0.211485 | 0.613959 | 4.01% | 4.46% | — |
| | `B0_PAIRWISE_COPULA_MKT` | 1,248 | 69.39% | 66.45% | 0.211549 | 0.614045 | 4.01% | 4.46% | `+0.000064` |
| | **`MC_JOINT_ANCHORED_MARKET`** | 1,248 | 69.39% | 66.39% | **0.211446** | **0.613862** | 4.01% | 4.41% | `-0.000039` `[-0.000269, +0.000249]` |
| | `B1_CURRENT_MODEL_INDEP` | 1,248 | 69.39% | 60.60% | 0.226050 | 0.644594 | 4.01% | 6.45% | `+0.014565` |
| **4-Leg SGP** | `B1_MARKET_CLOSE_INDEP` | 1,248 | 60.42% | 57.92% | 0.235685 | 0.664185 | 7.69% | 8.20% | — |
| | `B0_PAIRWISE_COPULA_MKT` | 1,248 | 60.42% | 57.92% | 0.235600 | 0.664005 | 7.69% | 8.24% | `-0.000085` |
| | **`MC_JOINT_ANCHORED_MARKET`** | 1,248 | 60.42% | 57.77% | **0.235381** | **0.663549** | 7.69% | 8.09% | `-0.000305` `[-0.000645, +0.000100]` |
| | `B1_CURRENT_MODEL_INDEP` | 1,248 | 60.42% | 51.29% | 0.248246 | 0.689700 | 7.69% | 11.53% | `+0.012561` |

### 3C. Economic Taker Check on F3 (Kalshi Ceil Fee `ceil(7 * ask * (1 - ask)) / 100`)

| Threshold (`p_mc - ask - fee`) | `n` | Emp Hit | Mean Ask | Mean Ceil Fee | Net ROI (Ceil) | Net ROI (Cont) | Net PnL / Contract (Date 95% CI) |
|---|---:|---:|---:|---:|---:|---:|---|
| `>= 2 pp` | 2,838 | 27.77% | 0.2967 | 0.0145 | **`-10.79%`** | `-9.41%` | `-0.0336` `[-0.0467, -0.0169]` |
| `>= 5 pp` | 1,290 | 26.67% | 0.2920 | 0.0153 | **`-13.22%`** | `-11.84%` | `-0.0406` `[-0.0617, -0.0152]` |
| `>= 8 pp` | 570 | 30.70% | 0.3079 | 0.0160 | **`-5.21%`** | `-3.78%` | `-0.0169` `[-0.0561, +0.0201]` |

---

## 4. Recommended Next Steps (Paper / Shadow Only — 0 Live Wiring)

1. **Do NOT wire `MC_JOINT_STANDALONE` as a standalone probability or taker model** (loses to Kalshi mid; negative taker ROI).
2. **Integrate `MC_JOINT_ANCHORED_MARKET` in shadow mode for SGP / parlay blowout-tail stress testing** (anchoring single-leg marginals to Kalshi mid or calibrated `p_cal`, replacing static pairwise copulas) and accumulate `>= 300` F3 NBA games to test whether the 4-leg SGP Brier gain (`-0.000305`, currently game CI `[-0.000641, +0.000028]`) clears the 95% threshold on real Kalshi SGPs.
3. **For Bet Placer (`CoS-085B`) immediate risk control:** Enforce **hard per-game leg-concentration caps across automated tickets** (e.g., max 1-2 tickets exposed to the same NBA game's starter YES props) so a single `20+` blowout (`-8.23 pp` 4-leg joint hit, `1.61x` multi-miss jump) can never bust 11 of 12 tickets simultaneously.
