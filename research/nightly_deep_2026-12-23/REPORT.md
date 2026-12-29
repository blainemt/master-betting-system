# Nightly Deep Model Improvement Report — 2026-12-23 PT

**Promotions:** 0 | **Rollbacks:** 0 | **Flags:** NFL 80–90%+ severe raw overconfidence; NCAAB game-line calibration degradation vs Kalshi ask/mid; `cal_blend_v1.json` remains `live: false` (3/43 evaluable slates fail strict every-night gate); Codex CLI (`/home/box/.local/bin/codex exec`) usage-limit exhausted until Jan 9, 2027 5:40 PM (experiment executed directly in Python with full walk-forward + leakage verification).

---

## Step 1: Yesterday's (Dec 22, 2026) Graded Results & Promoted Model Performance vs Kalshi Prices

### 1A. Real Kalshi Tickets (Dec 22, 2026)
- **Tracked fills (`research/execution_audit/2026-12-22.json`):** 4 fills (`D22_TODAY_100/250/500/1000`), staked **$3.97**, settled 4, won **0**, P&L **-$3.97** (-100% ROI). Median `fill/fair(a)` = **0.362** (range 0.182–0.613, **0/4 >= 0.85** requote rule; $2.46 EV given up vs posted price). All 4 fills had **0% model coverage** (ask-only pre-injury fills: 242 leg occurrences / 82 unique markets, hit 86.78% / 89.02% vs ask 90.60% / 90.44%; 7–9 misses per ticket).
- **Reconstructed fills (`data/real_kalshi_combos.jsonl`):** 5 additional fills without placer receipts — 4 settled losses (`U_VEUZUILJT` -$3.2099, `U_FISOFCWG2` -$0.8560, `U_FSDGARKGS` -$1.4901, `U_S7SVMUUQQ` -$2.6750 = **-$8.2310**), 1 unsettled (`U_DTJKYJI5D`, $0.9511).
- **Total settled Dec 22 real-ticket P&L:** **-$12.2010** (0/8 won).

### 1B. Promoted Model Performance vs Real Kalshi Prices (`forward_tracker/log.jsonl` + `results.jsonl`)
Deduped to last pre-tip snapshot per `(ticker, side)`, skipping 3 corrupt log lines and 1 corrupt result line; negative ΔBrier / ΔLL means model beats price; ROI uses exact Kalshi ceil fee `ceil(0.07*ask*(1-ask)*100)/100`.

| Window / Sport | n | Games | Hit | Mean cal_p | Mean Ask | Mean Mid | ΔBrier vs Ask [game 95% CI] | ΔLL vs Ask [game 95% CI] | ΔBrier vs Mid | Exec ROI (ceil) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Dec 22 ALL** | 1,846 | 80 | 86.13% | 85.70% | 85.36% | 84.31% | **+0.00553** [+0.00034, +0.01175] | **+0.02603** [+0.00707, +0.04939] | +0.00504 | **-0.64%** |
| Dec 22 NBA | 285 | 3 | 85.26% | 83.06% | 83.36% | 82.58% | +0.00062 (n/a, <5g) | +0.00209 (n/a, <5g) | +0.00054 | +0.58% |
| Dec 22 NCAAB | 1,561 | 77 | 86.29% | 86.19% | 85.72% | 84.63% | **+0.00642** [+0.00013, +0.01296] | **+0.03041** [+0.00781, +0.05530] | +0.00586 | **-0.85%** |
| Dec 22 NHL | 0 | 0 | — | — | — | — | — | — | — | — |
| **Dec 3–22 NBA** | 11,639 | 89 | 82.59% | 83.00% | 83.40% | — | **-0.00080** [-0.00139, -0.00030] | **-0.00491** [-0.00945, -0.00156] | +0.00159 | **-2.64%** |
| **Dec 2–22 NCAAB** | 14,342 | 722 | 84.34% | 85.66% | 85.33% | — | **+0.00970** [+0.00693, +0.01265] | **+0.03422** [+0.02389, +0.04523] | +0.00962 | **-2.67%** |
| **Dec 3–21 NHL** | 2,136 | 99 | 82.40% | 83.77% | 83.08% | — | **-0.00182** [-0.00353, -0.00027] | **-0.01596** [-0.02758, -0.00579] | +0.00153 | **-2.47%** |

---

## Step 2: Walk-Forward OOS Evaluation & Calibration Checks (NBA, NHL, NFL, CFB, CBB)

1. **Canonical `cal_blend_v1.json` walk-forward gate (`data/master.db` props):**
   - Saved artifact (`fitted_at=2026-12-17`, `n=51,112`, 46 slates `2026-10-21..2026-12-10`): `live=False`. Pooled WF (`n=49,076`) improves Brier `0.24053 -> 0.23569` (`Δ=-0.00484`) and LL `0.67389 -> 0.66274` (`Δ=-0.01115`), but **3/43 evaluable slates fail** the strict every-night pass gate (`ΔB=+0.00044, +0.00025, +0.00251`).
   - `master.db` now has `n=52,760` rows (+1,648 NBA/NHL rows through Dec 16; NFL unchanged through Dec 10); prior failed slates remain in the every-night gate, so **no refit/promotion**.
2. **Overconfidence bucket audit:**
   - **NBA 95%+:** Raw `master.db` `model_prob` is overconfident (`n=244`, mean `0.9685` vs hit `0.9303`, **-3.82 pp**; `80–90%` is **-8.15 pp** on `n=975`). On Dec 3–22 real-Kalshi-ask `cal_p`, `95+` is well-calibrated (`n=818`, mean `0.9652` vs hit `0.9609`, **-0.43 pp**; `90–95%` `+0.02 pp` on `n=2,166`).
   - **NFL 80–90%+ (FLAGGED — SEVERE OVERCONFIDENCE):** Raw `master.db` (`n=2,965`, through Dec 10): `80–90%` mean `0.8414` vs hit `0.5978` (**-24.36 pp**, `n=184`); `90–95%` **-24.80 pp** (`n=43`); `95+` **-36.41 pp** (`n=20`). Raw Brier `0.26552` vs market `0.24880`. Zero NFL rows in `forward_tracker`; no new data to refit.
   - **NHL:** Raw `master.db` `80–90%` is **-21.42 pp** (`n=158`). Real-Kalshi-ask `cal_p` (`n=2,136`) is well-behaved at `80–90%` (`+0.24 pp`, `n=854`) and `95+` (`-0.43 pp`, `n=43`), slightly overconfident at `90–95%` (`-1.70 pp`, `n=588`).
   - **CBB / NCAAB Game Lines (FLAGGED — DEGRADED VS ASK & MID):** Across Dec 2–22 (`n=14,342`, 722 games), all 3 markets lose to Kalshi ask:
     - `spread` (`n=6,472`): `ΔB=+0.01297`, `ΔLL=+0.04568`, `95+` gap **-2.74 pp** (`n=2,116`)
     - `total` (`n=7,446`): `ΔB=+0.00645`, `ΔLL=+0.02269`, `95+` gap **-5.61 pp** (`0.9875` vs `0.9314`, `n=773`)
     - `moneyline` (`n=424`): `ΔB=+0.01702`, `ΔLL=+0.06159`, `90–95%` gap **-5.12 pp** (`n=60`)
   - **CFB (NCAAF):** **0 graded rows** in `master.db`, `forward_tracker`, and `game_lines.db` (no active CFB model/calibration dataset on disk).

---

## Step 3: Experiment P6 (`B-FORM-01 / B-FORM-02 / X-15`) — NBA Recent Form Decomposition

- **Hypothesis:** Decompose strictly prior-game NBA recent form (`prior_games >= 5`, automated leakage check **PASS** with `max_abs_diff = 0.0`) into **Confirmed Role/Minutes Slope** (`min_slope_3_15 = EWM3(min) - EWM15(min)`) vs **Same-Role Efficiency Hot-Streak Slope** (`eff_slope_3_15 = EWM3(stat/min) - EWM15(stat/min)`) and their interaction.
- **Primary Multi-Season Expanding Walk-Forward (`fs_nba_base.parquet`, valid `n=64,439`, 1,243 games; OOS test `n=46,709`, 874 games):**
  - **Fold 1 (`2023-24 -> 2024-25`, `n=23,825`, 439 games, 162 dates):** `ΔLL = -0.000039` (game 95% CI `[-0.000188, +0.000104]`, `p=0.597`, Holm `p=1.000`; date CI `[-0.000191, +0.000110]`, `p=0.631`); `ΔBrier = -0.000018` (`p=0.616`); best-book ceil ROI = `-7.26%` all / `-6.66%` (`n=1,874`, `|edge|>=1pp`).
  - **Fold 2 (`2023-24..2024-25 -> 2025-26`, `n=22,884`, 435 games, 161 dates):** **Worsens** calibrated market baseline: `ΔLL = +0.000292` (game CI `[+0.000013, +0.000568]`, `p=0.042`, Holm `p=0.462`; date CI `[+0.000017, +0.000566]`, `p=0.038`); `ΔBrier = +0.000145` (game CI `[+0.000008, +0.000282]`, `p=0.027`); best-book ceil ROI = `-8.08%` all / `-9.21%` (`n=4,271`, `|edge|>=1pp`).
  - All 4 individual markets (`pts, reb, ast, threes`) null after multiplicity control (min Holm `p=0.324`, min BH `q=0.252`).
- **Secondary Zero-Refit Dec 3–22, 2026 Real-Kalshi-Ask Transfer (`n=11,123` matched / `11,639` NBA legs, 89 games, 16 dates, frozen Fold 2 `stat_slope` coef `-0.01866`):**
  - `ΔLL vs cal_p = +0.000055` (game CI `[-0.000324, +0.000425]`, `p=0.721`, Holm `p=1.000`; date CI `[-0.000417, +0.000521]`, `p=0.841`)
  - `ΔBrier vs cal_p = +0.000012` (game CI `[-0.000111, +0.000132]`, `p=0.829`)
  - Executable Kalshi ceil-fee ROI: all `-2.62%`; slope-favored (`n=5,973`) `-2.53%` vs unfavored (`n=5,150`) `-2.73%`.
- **Verdict:** **REJECTED / NO EDGE** (**Confidence: HIGH**). Do not promote. Prop markets already price recent minutes and per-minute efficiency slopes.
