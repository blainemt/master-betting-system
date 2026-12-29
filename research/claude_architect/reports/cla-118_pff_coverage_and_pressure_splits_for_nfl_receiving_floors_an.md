# CLA-118 — PFF coverage, route and pressure splits for NFL receiving floors and breakouts

- **Author:** Claude Architect (Worker 4), Sat 2026-12-26 PT. Research, specification and prototype only.
- **Guardrails kept:** no SQLite database opened, no production code edited, no daemon touched, no bet placed, no RFQ created or accepted, nothing committed or pushed, no secrets read. Writes are this report and files under `research/claude_architect/reports/CLA-118_scripts/`.
- **Compute constraint:** Python and DuckDB were not available in this runner. Every measured number comes from inline `jq` over CSV/JSONL files (programs in `CLA-118_scripts/README.md`). **The Python in §8 was written and not executed.**
- **Evidence labels:** **[M]** measured in this session · **[R]** reported by a repo document · **[C]** my arithmetic on stated inputs · **[H]** design proposal · **[P]** assumed parameter.
- **Scope:** NFL only (one of the six core sports). WR and TE receiving yards and receptions. No price data was read, so nothing here is an edge claim; the brief ranks hit probability and calibration above quote EV.

## 1. Summary

**Question.** Do PFF coverage, route and pressure splits predict receiving-yard and reception floors and breakouts better than season averages do?

**Answer.** Not in any form that can be tested today, with one partial exception that does not need PFF.

1. **PFF itself still cannot be backtested.** The feed is one season-to-date snapshot (2026-12-26) [R: CLA-050 §2]. Any join of that snapshot to 2026 games contains the games' own outcomes. I measured how much that inflates results: a coverage metric built snapshot-style shows **+3.3 to +4.9 receiving yards per standard deviation** (t = 7 to 10), while the same metric built strictly from earlier games shows **+0.1 to +1.3** [M, §5.5]. A PFF backtest on this snapshot would overstate coverage effects about four-fold or more.
2. **Pressure splits: no signal anywhere.** Free "twins" (defence sack rate, offence sack rate allowed, their product, and the product with receiver depth of target) add nothing out of sample at any of 12 rungs. The real PFF pass-rush and pass-block fields show nothing on 2026 games even with the leak in their favour (all |t| < 1.7) [M, §5.2, §5.6].
3. **Coverage splits: small effect at upper rungs, none at safe floors, no Brier gain.** The leak-free twin (schedule-adjusted yards allowed to the position) moves realised breakout rates by 3 to 8 points between the toughest and softest thirds of defences. It does not separate safe floors at 15+ yards or 2+ receptions (0.1 point per SD). Added to the baseline as a model term it never improves Brier out of sample. The real PFF coverage fields add nothing once an equally leaky free twin is in the regression (0.4 ± 0.9 yards per SD) [M, §5.2–5.6].
4. **Route and alignment style: no signal.** PFF slot rate, depth of target, contested-target share, yards-after-catch share and route rate are all null once the player's season average is controlled (all |t| < 1.3), even with the leak [M, §5.6].
5. **Per-route efficiency is the one live idea, and a free twin captures it.** PFF yards per route run looks strong on the snapshot (+8.4 yards per SD), but a free and equally leaky yards-per-snap figure gives +8.7. The leak-free version (yards per offensive snap over the last eight games, shrunk) is worth +2.3 yards per SD and **improves walk-forward Brier at 3+, 4+ and 5+ receptions** (t = 2.1, 3.2, 2.0) and marginally at 25+ yards (t = 1.7) [M, §5.7]. PFF's yards per route correlates 0.87 with that twin, so the possible gain from paying attention to PFF here is bounded.
6. **Safe floors are already calibrated without any of this.** Walk-forward legs rated 0.95 or higher hit 95.4% at 15+ yards (591 legs) and 96.5% at 2+ receptions (798 legs) over 2023–2026 [M, §5.1]. No tested split raised those rates.

**Recommendation.** Do not put PFF coverage or pressure fields into any live probability. Log one new shadow feature (`ypsn8`) and one descriptive tier (`cov_tier`) as specified in §7–§9, at $0 stake. Keep the weekly PFF capture that CLA-050 requested; the only PFF comparison worth running later is "yards per route from weekly deltas against `ypsn8`" (§9, gate G2). NFL player props remain excluded from live placement [R: CLA-050 §1; not re-verified here].

## 2. What could be tested, and how

### 2.1 The constraint

| Item | State |
|---|---|
| PFF snapshots on disk | One: `data/_guardian_paid_feeds/pff/2026-12-26/` (five files, 3,224 rows) [M] |
| Information inside it | Season to date; 8 teams through week 16, 24 through week 15 [R: CLA-050 §2.2] |
| Split columns present | None for man/zone, pressured/clean, play-action or route type. Coverage and pass-rush files are per defender, season totals [R: CLA-050 §2.3; header check M] |
| Consequence | "PFF splits" in the strict sense (a receiver's line against man or zone, a quarterback's target mix under pressure) do not exist in the feed. What exists are unit-level coverage and pressure rates and receiver route/alignment profiles |

### 2.2 Three-part design

| Part | Purpose | Data | Leak status |
|---|---|---|---|
| A. Twin walk-forward | Test each PFF concept through a free proxy built only from earlier games | nflverse weekly stats and snap counts, 2020–2026 | Leak-free |
| B. Twin validity | Show how closely each proxy tracks the PFF field | PFF snapshot against 2026 proxies | Descriptive |
| C. Leak-favoured PFF test | Give the real PFF fields their best case on 2026 games, next to an equally leaky free control | PFF snapshot, 2026 games | Leaks in PFF's favour; a null here is strong, a positive is an upper bound |

### 2.3 Baseline ("season averages")

The baseline is the CLA-081 walk-forward ladder model M2 [R: `CLA-081_scripts/README.md` P5]. For each test season it is fitted on all earlier seasons from 2020. Inputs: mean, median and maximum of the last eight games, targets over the last four, target share, snap share and trend, closing spread and total, opponent receiving yards allowed over its last six games, wind, roof, yards per target, depth of target, tight-end flag and vacated-target terms. Rung probabilities come from the empirical ratio distribution by mean bucket.

This is a demanding baseline: it already contains an opponent pass-defence term and the receiver's depth of target. "Beyond season averages" therefore means "beyond a usage-and-context model", which is the comparison that matters for a production feature.

### 2.4 Sample

| Quantity | Value [M] |
|---|---|
| Eligibility | WR or TE, at least four earlier games in the current or previous season, trailing four-game target mean ≥ 3 (inherited from CLA-081) |
| Player-games with walk-forward probabilities | 9,366 per market: 1,936 (2022), 1,951 (2023), 1,939 (2024), 1,906 (2025), 1,634 (2026 through week 16) |
| With ≥ 3 earlier same-season games for both defence and offence | 7,704 |
| Add-on test set (2023–2026) | 7,430 per market: 5,331 WR rows and 2,099 TE rows, 345 players, 1,044 games, 70 season-weeks |
| Team-games used for defence and offence histories | 3,686 (2020–2026) |
| Rungs | Receiving yards 15, 25, 40, 50, 75, 100; receptions 2, 3, 4, 5, 6, 8 |
| Floors | 15+, 25+, 40+ yards; 2+, 3+, 4+ receptions |
| Breakouts | 75+, 100+ yards; 6+, 8+ receptions |

### 2.5 Test procedure

For each rung and each candidate feature `z` (standardised within position on the training fold):

1. Folds: train on test seasons before `S`, score season `S`, for `S` = 2023, 2024, 2025, 2026.
2. Fit the recalibrated baseline `logit p_b = a + b·logit(p2)` on the training fold.
3. Fit one coefficient `c` in `logit p = a + b·logit(p2) + c·z` with `a`, `b` held fixed.
4. Score both on season `S`. Report `ΔBrier = Brier(p_b) − Brier(p)` pooled over the four seasons. Positive means the feature helped. The standard error clusters on season-week (70 clusters).

All ΔBrier values below are in units of 10⁻⁴. Rows where the defence has fewer than three earlier games that season carry `z = 0`.

## 3. Feature definitions

All windows use games strictly before the game being predicted. "Same season" means the defence or offence history resets each September. League priors are fixed from 2020–2021, before the first test season [M].

| Name | Definition | Shrinkage [P] | League prior [M] |
|---|---|---|---|
| `ypt` | Yards per target allowed by the opponent to the player's position (WR or TE), season to date | 200 targets (WR), 100 (TE) | WR 8.06, TE 7.27 |
| `ypg` | Yards per game allowed to the position | 4 games | WR 160.2, TE 51.6 |
| `adj` | Schedule-adjusted yards allowed: Σ yards allowed to the position ÷ Σ of what each of those offences averaged to that position in its other games before this date | 4 games of league-average yards in both numerator and denominator | 1.00 |
| `tsh` | Share of opponent-allowed targets that went to the position (funnel) | 150 targets | WR 0.598, TE 0.214 |
| `cr` | Catch rate allowed to the position | 200 / 100 targets | WR 0.642, TE 0.680 |
| `dadot` | Air yards per target allowed to WR and TE combined | 200 targets | 9.63 |
| `dsk` | Opponent defence sacks ÷ (attempts + sacks) | 300 dropbacks | 0.0607 |
| `osk` | Own offence sacks suffered ÷ (attempts + sacks) | 300 dropbacks | 0.0607 |
| `pidx` | `logit(dsk) + logit(osk) − 2·logit(0.0607)` | — | 0 |
| `adot` | Receiver air yards per target, last eight games (already in M2) | — | — |
| `pidx×adot`, `dadot×adot` | Products of the standardised values | — | — |
| `ypsn8` | Receiver yards ÷ offensive snaps over the last eight snap-matched games (current and previous season) | 150 snaps | WR 0.993, TE 0.695 yards per snap |
| `tpsn8` | Receiver targets ÷ offensive snaps, same window | 150 snaps | WR 0.1232, TE 0.0957 |
| `cov_tier` | `tough` if `adj ≤ 0.93`, `soft` if `adj ≥ 1.07`, else `mid`; null if the defence has fewer than three games | — | cuts fixed before looking at outcomes, about ±0.55 SD |

`ypsn8` requires at least 100 snaps in the window, else `z = 0`. Standardising constants for live use (all 2022–2026 rows): WR mean 1.0171, SD 0.2666; TE mean 0.7913, SD 0.1913 [M].

## 4. How well the twins track PFF [M]

Thirty-two teams, 2026. PFF values are snapshot totals aggregated by `team_name`; twins are the as-of values before each team's most recent game. Traded defenders stay on their new team in PFF (CLA-050 hazard H1) and were not corrected.

| PFF field | Twin | Correlation |
|---|---|---:|
| Cornerback yards per target allowed | `ypt` to WR | 0.69 |
| Cornerback yards per coverage snap | `ypg` to WR | 0.68 |
| Unit (CB+S+LB) yards per coverage snap | `ypg` to WR | 0.55 |
| Unit yards per coverage snap | `adj` to WR | 0.51 |
| Snap-weighted coverage grade | PFF unit yards per coverage snap | −0.75 |
| Snap-weighted coverage grade | `adj` to WR | −0.36 |
| Team pressures per rush opportunity | `dsk` | 0.53 |
| Team pass-rush win rate | `dsk` | 0.19 |
| Snap-weighted pass-rush grade | `dsk` | 0.28 |
| Offensive-line pressures allowed per pass-block snap | `osk` | 0.25 |
| Offensive-line pass-block grade | `osk` | 0.14 |
| Receiver depth of target (139 players, ≥ 30 targets) | `adot` | 0.96 |
| Receiver yards per route run (173 players) | `ypsn8` as-of / full-season yards per snap | 0.87 / 0.94 |
| Receiver targets per route run | `tpsn8` as-of / full-season targets per snap | 0.79 / 0.87 |

Reading: coverage twins are moderate proxies; receiver twins are close; **pressure twins are weak** (sacks are a noisy record of pressure). The pressure conclusion therefore leans on Part C, where the real PFF pressure fields are tested directly.

## 5. Results

### 5.1 Baseline hit rate, Brier and calibration [M]

Walk-forward, 2023–2026, 7,430 player-games per market. `p2` is the raw M2 probability; `p_b` is the fold-recalibrated one.

| Rung | Hit rate | Brier `p2` | Brier `p_b` |
|---|---:|---:|---:|
| 15+ yards | 78.0% | 0.15237 | 0.15240 |
| 25+ | 64.5% | 0.19604 | 0.19622 |
| 40+ | 46.4% | 0.21044 | 0.21063 |
| 50+ | 36.3% | 0.19500 | 0.19515 |
| 75+ | 18.1% | 0.12984 | 0.12993 |
| 100+ | 8.2% | 0.06846 | 0.06857 |
| 2+ receptions | 79.0% | 0.14455 | 0.14470 |
| 3+ | 62.3% | 0.19662 | 0.19663 |
| 4+ | 45.7% | 0.20381 | 0.20400 |
| 5+ | 31.7% | 0.17763 | 0.17796 |
| 6+ | 20.9% | 0.13935 | 0.13949 |
| 8+ | 7.7% | 0.06379 | 0.06381 |

Recalibration changes nothing material: M2 is already calibrated out of sample.

Floor calibration by band of `p_b` (legs, mean probability, hit rate):

| Rung | 0.80–0.85 | 0.85–0.90 | 0.90–0.95 | 0.95+ |
|---|---|---|---|---|
| 15+ yards | 1,299 · 0.826 · 83.0% | 908 · 0.875 · 89.5% | 944 · 0.929 · 93.2% | 591 · 0.955 · **95.4%** |
| 25+ yards | 573 · 0.831 · 86.4% | 572 · 0.875 · 87.6% | 381 · 0.916 · 92.4% | 0 |
| 40+ yards | 230 · 0.822 · 83.9% | 31 · 0.856 · 77.4% | 0 | 0 |
| 2+ receptions | 438 · 0.810 · 80.6% | 2,365 · 0.878 · 88.6% | 416 · 0.916 · 91.1% | 798 · 0.965 · **96.5%** |
| 3+ receptions | 639 · 0.812 · 81.4% | 234 · 0.894 · 91.0% | 543 · 0.914 · 91.9% | 21 · 0.955 · 95.2% |
| 4+ receptions | 299 · 0.819 · 81.6% | 161 · 0.872 · 90.7% | 4 | 0 |

Breakout calibration by band of `p_b`:

| Rung | 0.15–0.25 | 0.25–0.40 | 0.40+ |
|---|---|---|---|
| 75+ yards | 1,470 · 0.185 · 17.8% | 1,637 · 0.313 · 30.2% | 654 · 0.475 · 47.9% |
| 100+ yards | 1,075 · 0.191 · 19.0% | 344 · 0.307 · 32.0% | 35 · 0.426 · 25.7% |
| 6+ receptions | 1,353 · 0.203 · 18.0% | 1,713 · 0.320 · 32.2% | 925 · 0.538 · 53.0% |
| 8+ receptions | 936 · 0.191 · 19.3% | 375 · 0.307 · 32.3% | 53 · 0.435 · 35.8% |

The top band is overconfident at 100+ yards and 8+ receptions on small counts, which matches CLA-108's finding for 100+ rushing [R].

### 5.2 Walk-forward add-on tests: coverage, pressure, depth of target [M]

ΔBrier in 10⁻⁴ with the week-clustered t statistic in brackets. Positive means the feature improved on the recalibrated baseline.

| Feature | 15+ yd | 25+ | 40+ | 75+ | 100+ | 2+ rec | 3+ | 4+ | 6+ | 8+ |
|---|---|---|---|---|---|---|---|---|---|---|
| `ypt` | −2.0 (−2.5) | −0.8 (−1.9) | −1.4 (−1.2) | −1.6 (−1.3) | −0.1 (−0.4) | −1.4 (−1.6) | −0.4 (−0.8) | −0.6 (−1.8) | +0.4 (1.1) | −0.2 (−0.9) |
| `ypg` | −3.0 (−2.9) | −0.5 (−0.9) | −0.9 (−0.7) | −1.9 (−1.1) | +0.1 (0.5) | −2.1 (−2.5) | −0.3 (−0.5) | +0.5 (0.3) | −1.0 (−1.0) | −0.3 (−0.6) |
| `adj` | −2.7 (−2.5) | −0.4 (−0.3) | −1.0 (−0.5) | −1.3 (−0.6) | +0.4 (0.7) | −1.5 (−2.0) | −0.4 (−0.5) | +0.6 (0.2) | −0.6 (−0.4) | −0.6 (−0.7) |
| `tsh` | −3.6 (−3.3) | 0.0 (0.0) | −0.4 (−0.9) | −1.3 (−1.6) | −0.7 (−1.3) | −2.5 (−2.8) | +0.1 (0.1) | −0.8 (−0.4) | −0.3 (−0.6) | −0.1 (−0.2) |
| `cr` | −2.3 (−2.6) | −1.5 (−2.1) | −2.1 (−2.6) | −4.0 (−2.1) | −0.1 (−0.4) | −1.2 (−1.1) | −0.7 (−0.8) | −0.7 (−1.5) | −0.3 (−1.2) | −1.7 (−2.8) |
| `dadot` | −0.3 (−0.6) | −0.8 (−1.1) | −1.2 (−2.0) | −0.7 (−1.9) | −0.4 (−1.7) | +0.3 (0.6) | −1.9 (−1.9) | −2.2 (−1.4) | −0.1 (−0.3) | −0.2 (−0.4) |
| `dsk` | −0.4 (−0.4) | −0.7 (−1.8) | −1.2 (−3.0) | −0.7 (−1.1) | −0.1 (−0.5) | −0.2 (−0.2) | −0.1 (−0.6) | −1.2 (−1.1) | −0.3 (−0.4) | −0.1 (−0.3) |
| `osk` | +0.8 (1.4) | +2.0 (1.8) | +0.3 (0.3) | +0.2 (0.9) | −0.3 (−0.5) | +0.5 (0.3) | +0.9 (0.7) | 0.0 (0.0) | −0.1 (−0.6) | −0.3 (−0.9) |
| `pidx` | +1.4 (1.3) | +0.4 (0.4) | −0.6 (−1.0) | +0.1 (0.1) | −0.2 (−0.8) | +0.2 (0.1) | +0.6 (0.5) | −0.9 (−2.0) | +0.1 (0.2) | −0.5 (−0.9) |
| `adot` | −0.4 (−1.0) | −0.9 (−2.2) | −1.1 (−0.9) | −0.2 (−0.4) | −0.2 (−0.9) | −1.3 (−0.7) | −2.0 (−1.0) | −0.5 (−0.8) | −2.1 (−1.9) | −0.8 (−1.4) |
| `pidx×adot` | −2.3 (−2.4) | +0.5 (1.3) | −0.6 (−0.7) | −0.5 (−1.2) | −0.4 (−2.5) | +0.2 (0.2) | −0.1 (−0.1) | −1.1 (−1.2) | −0.1 (−0.1) | −0.3 (−0.7) |
| `dadot×adot` | +0.4 (1.1) | −0.2 (−1.2) | −0.3 (−0.4) | −0.4 (−1.2) | −0.6 (−0.9) | +0.5 (0.9) | −0.2 (−1.4) | +0.1 (0.1) | −0.2 (−0.7) | +0.1 (0.5) |

Across all 144 tests (the table plus the 50+ yard and 5+ reception rungs): 27 are positive, **none reaches t = 2**, the largest is +2.0 (t = 1.75, `osk` at 25+ yards), and 21 are negative with t ≤ −2. The negatives are estimation cost: a coefficient fitted on one or two seasons and applied to the next does harm when the true effect is near zero. For scale, the baseline Brier at these rungs is 0.064 to 0.210, so the largest gain is about 0.1% of the score.

### 5.3 Effect sizes: pooled coefficients [M]

One coefficient per feature fitted on all 7,704 rows with defence and offence history, in logit units per standard deviation, with week-clustered standard errors. This is in-sample for the coefficient and answers "is there any association at all".

| Feature | 15+ yd | 25+ | 40+ | 75+ | 100+ | 2+ rec | 3+ | 4+ | 6+ | 8+ |
|---|---|---|---|---|---|---|---|---|---|---|
| `adj` | 0.006 ± 0.033 | 0.041 ± 0.029 | **0.055 ± 0.028** | 0.058 ± 0.035 | 0.063 ± 0.045 | −0.009 ± 0.030 | 0.029 ± 0.026 | **0.076 ± 0.029** | 0.050 ± 0.033 | 0.052 ± 0.042 |
| `ypg` | −0.012 ± 0.031 | 0.016 ± 0.028 | 0.036 ± 0.027 | 0.039 ± 0.035 | 0.036 ± 0.042 | −0.014 ± 0.030 | 0.020 ± 0.025 | **0.058 ± 0.026** | 0.028 ± 0.031 | 0.039 ± 0.042 |
| `ypt` | 0.008 ± 0.029 | 0.003 ± 0.025 | 0.028 ± 0.029 | −0.010 ± 0.033 | −0.030 ± 0.041 | −0.006 ± 0.029 | −0.007 ± 0.024 | −0.002 ± 0.024 | −0.034 ± 0.029 | −0.003 ± 0.038 |
| `dsk` | 0.027 ± 0.026 | −0.015 ± 0.023 | −0.007 ± 0.021 | −0.019 ± 0.028 | 0.007 ± 0.041 | 0.006 ± 0.032 | −0.001 ± 0.026 | −0.030 ± 0.025 | −0.030 ± 0.026 | −0.029 ± 0.038 |
| `osk` | 0.060 ± 0.031 | **0.069 ± 0.026** | 0.032 ± 0.024 | −0.029 ± 0.036 | −0.034 ± 0.049 | 0.064 ± 0.033 | **0.054 ± 0.027** | 0.025 ± 0.027 | 0.003 ± 0.032 | 0.029 ± 0.052 |
| `pidx` | **0.063 ± 0.029** | 0.044 ± 0.025 | 0.022 ± 0.023 | −0.035 ± 0.032 | −0.017 ± 0.041 | 0.049 ± 0.030 | 0.043 ± 0.026 | −0.005 ± 0.023 | −0.019 ± 0.029 | 0.001 ± 0.047 |

`tsh`, `cr` and `dadot` have no cell beyond 1.8 standard errors and are omitted. Bold marks |t| ≥ 1.96: six of 90 cells, against 4.5 expected by chance.

Translated to probability [C]:

- `adj` at 4+ receptions (base 46%): 0.076 × 0.248 ≈ **1.9 points per SD**. At 40+ yards: 1.4 points. At 75+ yards (base 18%): 0.9 points.
- `adj` at the two safest floors: 0.1 point per SD at 15+ yards and −0.1 at 2+ receptions. **Coverage softness does not move safe floors.**
- `osk` at 25+ yards (base 64%): 1.6 points per SD, in the direction "offences that take more sacks have receivers who clear low floors slightly more often than the model says". That is not a pressure-hurts effect. With six significant cells where 4.5 are expected by chance, I do not treat it as real.
- `dsk` (the defence's pass rush): no cell beyond 1.2 standard errors.

In continuous form (residual receiving yards over the M2 mean, per SD, all seasons): `adj` +1.01 ± 0.37, `ypg` +0.62 ± 0.36, `osk` +0.33 ± 0.41, every other twin within ±0.25.

### 5.4 Coverage and pressure tiers inside the operating cells [M]

Raw walk-forward `p2`, 2022–2026, rows with defence and offence history. Each cell is legs · hit rate; the mean probability is the same across tiers within a row to within 0.5 point.

Safe floors (`p2 ≥ 0.85`):

| Rung | All (legs · mean p · hit) | Tough coverage | Mid | Soft | High pressure (`pidx ≥ 0.34`) | Low (`pidx ≤ −0.13`) |
|---|---|---|---|---|---|---|
| 15+ yards | 2,707 · 0.916 · 92.4% | 720 · 93.2% | 1,267 · 92.2% | 720 · 92.1% | 334 · 93.4% | 417 · 92.8% |
| 25+ yards | 953 · 0.898 · 89.5% | 246 · 87.8% | 467 · 90.4% | 240 · 89.6% | 95 · 90.5% | 176 · 90.3% |
| 40+ yards | 68 · 0.858 · 83.8% | 20 · 80.0% | 28 · 82.1% | 20 · 90.0% | 5 · 40.0% | 14 · 92.9% |
| 2+ receptions | 3,742 · 0.908 · 90.8% | 1,064 · 90.3% | 1,660 · 91.0% | 1,018 · 91.1% | 521 · 89.8% | 550 · 93.1% |
| 3+ receptions | 855 · 0.915 · 91.1% | 235 · 87.2% | 394 · 92.4% | 226 · 92.9% | 85 · 85.9% | 160 · 91.9% |
| 4+ receptions | 213 · 0.879 · 87.3% | 63 · 84.1% | 82 · 91.5% | 68 · 85.3% | 16 · 75.0% | 39 · 84.6% |

Breakout candidates:

| Rung (filter) | All (legs · mean p · hit) | Tough | Mid | Soft | Soft − tough |
|---|---|---|---|---|---|
| 75+ yards (`p2 ≥ 0.25`) | 2,345 · 0.357 · 35.9% | 612 · 33.5% | 1,111 · 35.7% | 622 · 38.6% | +5.1 (SE 2.7) |
| 100+ yards (`p2 ≥ 0.15`) | 1,586 · 0.219 · 22.0% | 422 · 20.4% | 760 · 22.1% | 404 · 23.5% | +3.1 (SE 2.9) |
| 6+ receptions (`p2 ≥ 0.30`) | 1,938 · 0.445 · 44.5% | 542 · 41.1% | 883 · 43.9% | 513 · 49.1% | +8.0 (SE 2.8) |
| 8+ receptions (`p2 ≥ 0.15`) | 1,452 · 0.250 · 22.9% | 412 · 20.9% | 668 · 22.5% | 372 · 25.8% | +4.9 (SE 2.8) |

Soft minus tough by season, in points:

| Cell | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---:|---:|---:|---:|---:|
| 75+ yards | +13.5 | +8.4 | +2.7 | −3.2 | +1.6 |
| 100+ yards | +1.2 | +5.5 | −3.4 | +3.3 | +11.4 |
| 6+ receptions | +19.6 | +3.4 | +7.4 | +0.6 | +13.7 |
| 8+ receptions | +6.2 | −1.5 | +1.0 | +10.0 | +16.4 |
| 3+ receptions floor | +12.1 | +3.1 | +4.7 | −1.2 | +11.8 |
| 25+ yards floor | −1.0 | +0.8 | −0.9 | +1.2 | +9.8 |

Reading:

- **Safe floors at 15+ yards and 2+ receptions do not depend on the coverage tier** (tough is 1.1 points *higher* at 15+ yards; 0.8 lower at 2+ receptions).
- At 3+ receptions the tough tier runs 5 to 6 points under the others (87.2% on 235 legs against 92.4% and 92.9%). That is one cell out of six with a standard error of 2.3 points. It is worth logging, not acting on.
- Among breakout candidates, soft defences run 3 to 8 points above tough ones at the same model probability, positive in 17 of 20 season-cells. The four cells share player-games, so they are not four independent confirmations.
- Pressure tiers show no pattern beyond the mean probability at 15+, 25+, 75+ or 6+. The small high-pressure cells at 3+ and 4+ receptions (85.9% on 85 legs, 75.0% on 16) are not supported by the coefficient table in §5.3.

Why a 3-to-8-point tier spread gives no Brier gain: the continuous term's coefficient is unstable across folds (0.17 on the first fold falling to 0.09 at 75+ yards), and an expected gain of roughly `(c·p·(1−p))²` ≈ 0.5 to 5 × 10⁻⁴ [C] is the same size as its standard error.

### 5.5 How much a single snapshot inflates results [M]

For each defence-season I built two versions of every twin: **as-of** (games strictly earlier) and **snapshot-style** (the value before the defence's final game, applied to every game that season, which is what joining one late-season file to the whole season does). Slopes are residual receiving yards over the M2 mean per SD of the feature, with week-clustered errors.

| Feature | As-of, 2022–2025 (n = 6,399) | Snapshot-style, 2022–2025 | As-of, 2026 (n = 1,305) | Snapshot-style, 2026 |
|---|---:|---:|---:|---:|
| `ypt` | +0.12 ± 0.43 | **+3.30 ± 0.47** | +0.29 ± 1.07 | +2.86 ± 1.00 |
| `ypg` | +0.79 ± 0.39 | **+4.62 ± 0.45** | −0.25 ± 0.96 | +4.18 ± 0.93 |
| `adj` | +1.27 ± 0.41 | **+4.87 ± 0.46** | −0.30 ± 0.78 | +4.27 ± 0.93 |
| `tsh` | +0.14 ± 0.33 | +1.80 ± 0.36 | −0.37 ± 1.09 | +1.71 ± 0.96 |
| `cr` | −0.23 ± 0.40 | +1.26 ± 0.42 | +0.77 ± 0.89 | +1.82 ± 0.88 |
| `dadot` | +0.16 ± 0.41 | +0.95 ± 0.45 | −1.04 ± 0.76 | +0.27 ± 0.61 |
| `dsk` | +0.08 ± 0.32 | −0.75 ± 0.34 | −0.94 ± 0.63 | −1.86 ± 0.67 |
| `osk` | +0.36 ± 0.44 | −0.45 ± 0.41 | +0.09 ± 1.04 | −0.41 ± 1.09 |
| `pidx` | +0.37 ± 0.40 | −0.66 ± 0.41 | −0.47 ± 0.80 | −1.28 ± 1.04 |

Receptions show the same pattern (`adj`: +0.060 ± 0.030 as-of, +0.250 ± 0.031 snapshot-style).

Three consequences:

- For the three yardage-allowed twins the snapshot-style slope is 3.8 (`adj`), 5.8 (`ypg`) and 28 (`ypt`) times the as-of slope [C]. The inflation comes from the game's own result sitting inside the defence's season total, plus knowledge of how the defence played later.
- For pressure the leak **flips the sign**: as-of `osk` is +0.36, snapshot-style −0.45. A sack in the game being predicted removes a pass attempt from that same game, so the snapshot "discovers" that sacks hurt receivers.
- Canary for any future PFF backtest: an opponent-coverage effect above about 2.5 yards per SD, or a negative pressure effect of 0.5 or more, should be treated as a leak until proven otherwise (§7 test T3).

### 5.6 The real PFF fields on 2026 games (leak in PFF's favour) [M]

1,554 player-games (174 players with ≥ 100 routes and ≥ 15 PFF targets, 228 games, 95% of the 1,634 eligible 2026 rows). Every PFF value is the snapshot's season figure, so it contains the game and later games. Errors cluster on game.

Residual receiving yards per SD:

| Family | PFF field | Slope | With an equally leaky free control |
|---|---|---:|---|
| Coverage | Position-group yards per coverage snap (CB for WR; LB+S for TE) | +2.48 ± 0.82 | +0.44 ± 0.93 (control `adj` snapshot-style: +3.98 ± 0.91) |
| | Cornerback coverage grade | −2.39 ± 0.80 | −0.41 ± 0.90 (control +4.00 ± 0.88) |
| | Unit yards per coverage snap | +1.65 ± 0.77 | +0.08 ± 0.82 (control +4.17 ± 0.87) |
| | Unit coverage grade | −0.79 ± 0.75 | — |
| Pressure | Team pressures per rush opportunity | −0.76 ± 0.85 | −0.21 ± 0.92 (control `dsk` snapshot-style: −1.02 ± 0.93) |
| | Pass-rush win rate | −0.45 ± 0.75 | — |
| | Pass-rush grade | −0.84 ± 0.75 | — |
| | Own line pressures allowed per pass-block snap | +1.32 ± 0.80 | — |
| | Own line pass-block grade | −1.02 ± 0.82 | — |
| Style | Slot rate | −0.50 ± 0.77 | −0.03 ± 0.74 (control: season yards per game) |
| | Depth of target | +1.97 ± 0.73 | +0.91 ± 0.71 |
| | Contested-target share | +0.92 ± 0.75 | −0.57 ± 0.76 |
| | Yards-after-catch share | −0.60 ± 0.71 | −0.11 ± 0.69 |
| | Route rate | +0.79 ± 0.67 | −0.51 ± 0.68 |
| Efficiency | Yards per route run | +8.36 ± 0.92 | +7.33 ± 1.55 (season yards per game falls to +1.16 ± 1.65) |
| | Route grade | +7.83 ± 0.91 | +4.76 ± 1.42 |
| | Targets per route run | +5.94 ± 0.94 | −0.82 ± 1.44 |
| Interactions | Pressure × depth of target | +0.57 ± 0.81 | — |
| | CB grade × slot rate | −0.33 ± 0.83 | — |
| | Coverage softness × depth of target | +0.22 ± 0.72 | — |

On binary rungs (logit per SD): cornerback grade −0.187 ± 0.059 at 25+ yards and −0.202 ± 0.067 at 6+ receptions; position-group yards per coverage snap +0.213 ± 0.074 at 75+ yards; every pressure field within 1.7 standard errors of zero at 25+, 40+, 75+ yards and 3+, 4+, 6+ receptions.

Reading:

- **Coverage.** PFF coverage fields look significant alone and vanish next to a free statistic carrying the same leak. PFF coverage charting holds no information about receiver outcomes beyond "how many yards has this defence given up to the position", and §5.5 shows most of that is leak.
- **Pressure.** Null with the leak helping. Combined with §5.2–§5.3 there is no evidence from any angle that pass-rush or protection quality shifts WR/TE floors or breakouts beyond the baseline.
- **Style.** Slot rate, depth, contested share and yards-after-catch share say nothing about the residual once the player's own average is known. Depth of target is already in M2.
- **Efficiency.** The only family that survives a control, examined next.

### 5.7 Per-route efficiency: PFF against a free twin [M]

Same 2026 rows (1,551 after requiring snap data). Residual receiving yards per SD:

| Predictor | Slope | Leak |
|---|---:|---|
| PFF yards per route run | +8.37 ± 0.92 | Full season, includes the game |
| Full-season yards per offensive snap (free) | +8.67 ± 0.90 | Same leak |
| `ypsn8`: yards per snap, last eight games, as-of (free) | **+2.28 ± 0.95** | None |
| PFF targets per route run | +5.94 ± 0.94 | Full season |
| Full-season targets per snap (free) | +6.37 ± 0.88 | Same leak |
| `tpsn8` as-of (free) | +2.43 ± 0.88 | None |

A free statistic with the same leak reproduces PFF's number (8.67 against 8.37). About 73% of the apparent effect is leak [C: 1 − 2.28/8.37]. The honest effect is a little over 2 yards per SD.

Walk-forward add-on test of the leak-free twins, 2023–2026, 7,430 rows per market (ΔBrier × 10⁻⁴ ± SE, t; fold coefficients in order 2023 to 2026):

| Rung | `ypsn8` | Fold coefficients | `tpsn8` |
|---|---|---|---|
| 15+ yards | +0.92 ± 1.62 (0.6) | 0.142, 0.137, 0.084, 0.066 | +0.18 ± 0.69 (0.3) |
| 25+ | +2.87 ± 1.69 (1.7) | 0.046, 0.095, 0.072, 0.079 | +0.67 ± 0.88 (0.8) |
| 40+ | +0.11 ± 0.42 (0.3) | −0.009, 0.034, 0.021, 0.018 | −1.20 ± 0.56 (−2.1) |
| 50+ | −0.32 ± 0.49 (−0.7) | −0.017, 0.025, 0.033, 0.019 | −1.23 ± 0.41 (−3.0) |
| 75+ | +0.51 ± 0.67 (0.8) | 0.036, 0.033, 0.036, 0.039 | −0.19 ± 0.18 (−1.1) |
| 100+ | −0.46 ± 0.99 (−0.5) | 0.079, 0.049, 0.047, 0.041 | −0.18 ± 0.67 (−0.3) |
| 2+ receptions | +1.93 ± 2.16 (0.9) | 0.171, 0.165, 0.129, 0.094 | +0.50 ± 0.61 (0.8) |
| 3+ | **+5.29 ± 2.49 (2.1)** | 0.096, 0.144, 0.124, 0.112 | **+2.01 ± 0.96 (2.1)** |
| 4+ | **+3.48 ± 1.07 (3.2)** | 0.016, 0.070, 0.071, 0.081 | **+2.19 ± 0.97 (2.3)** |
| 5+ | +1.38 ± 0.69 (2.0) | −0.012, 0.041, 0.035, 0.050 | −0.59 ± 0.62 (−1.0) |
| 6+ | −0.03 ± 0.46 (−0.1) | −0.008, 0.028, 0.019, 0.031 | −0.56 ± 0.36 (−1.5) |
| 8+ | +0.29 ± 0.51 (0.6) | 0.016, 0.026, 0.047, 0.050 | −0.19 ± 0.23 (−0.9) |

- `ypsn8` is positive at 9 of 12 rungs, with stable positive coefficients at every floor rung. The 4+ receptions result (t = 3.2) clears a Bonferroni bar for the 24 tests in this family (z = 3.1) but not for all 168 tests in this report (z = 3.6). I rate it "supported, needs forward confirmation".
- Size [C]: at 3+ receptions (base 62%) the coefficient 0.112 is about 2.6 points per SD; at 25+ yards 2.1 points; at a leg already rated 0.92 it is 0.6 to 0.8 point. **It re-ranks marginal floors; it barely moves the safest ones.**
- `tpsn8` helps at 3+ and 4+ receptions and hurts at 40+ and 50+ yards. It is not carried forward.
- This is a breakout null: nothing at 75+, 100+, 6+ or 8+.

### 5.8 Candidate shadow model [M]

`p_a = σ(a + b·logit(p2) + c_y·z_ypsn)`, and `p_c` adds a second sequential term `c_a·z_adj`. Walk-forward, 2023–2026.

| Rung | Brier `p_b` | Brier `p_a` | Brier `p_c` | `p_b − p_a` | `p_a − p_c` (effect of adding `adj`) | `p_b − p_c` by season 2023, 2024, 2025, 2026 |
|---|---:|---:|---:|---|---|---|
| 15+ yards | 0.15240 | 0.15231 | 0.15257 | +0.92 ± 1.62 | **−2.59 ± 1.03** | −7.1, −2.9, +1.7, +2.3 |
| 25+ | 0.19622 | 0.19594 | 0.19598 | +2.87 ± 1.69 | −0.48 ± 1.29 | +2.9, −4.3, +5.3, +6.2 |
| 40+ | 0.21063 | 0.21062 | 0.21072 | +0.11 ± 0.42 | −1.02 ± 2.05 | −3.8, −3.6, +4.0, 0.0 |
| 75+ | 0.12993 | 0.12988 | 0.13001 | +0.51 ± 0.67 | −1.32 ± 2.20 | +1.6, −0.8, −1.3, −3.2 |
| 100+ | 0.06857 | 0.06861 | 0.06858 | −0.46 ± 0.99 | +0.37 ± 0.51 | +2.5, −3.0, −1.5, +1.9 |
| 2+ receptions | 0.14470 | 0.14450 | 0.14464 | +1.93 ± 2.16 | −1.34 ± 0.69 | −2.1, −0.3, +2.8, +2.2 |
| 3+ | 0.19663 | 0.19610 | 0.19614 | +5.29 ± 2.49 | −0.40 ± 0.81 | +12.2, −2.9, +4.1, +6.4 |
| 4+ | 0.20400 | 0.20365 | 0.20357 | +3.48 ± 1.07 | +0.77 ± 2.63 | +2.5, +3.4, +6.5, +4.8 |
| 5+ | 0.17796 | 0.17782 | 0.17766 | +1.38 ± 0.69 | +1.64 ± 1.76 | +1.2, +3.5, +1.7, +6.1 |
| 6+ | 0.13949 | 0.13949 | 0.13956 | −0.03 ± 0.46 | −0.63 ± 1.54 | −2.0, −0.7, −1.9, +2.3 |
| 8+ | 0.06381 | 0.06378 | 0.06384 | +0.29 ± 0.51 | −0.60 ± 0.83 | −2.6, −0.3, +0.1, +1.8 |

**The coverage term never earns its place** (best +1.64 ± 1.76) and costs accuracy at the safest floors (−2.59 ± 1.03 at 15+ yards). The shadow model is therefore `p_a`: the efficiency term only.

Does the candidate change which legs qualify as safe? Sets at 0.85, `p_b` against `p_c` (the pass measured both added terms together; `p_a` sets were not tabulated separately):

| Rung | Baseline set (legs · mean p · hit) | Candidate set | Legs only the candidate admits | Legs only the baseline admits |
|---|---|---|---|---|
| 15+ yards | 2,443 · 0.915 · 92.4% | 2,543 · 0.918 · 91.7% | 141 · 0.860 · 83.0% | 41 · 0.856 · 100% |
| 25+ yards | 953 · 0.892 · 89.5% | 1,100 · 0.895 · 89.6% | 154 · 0.858 · 90.3% | 7 · 85.7% |
| 2+ receptions | 3,579 · 0.902 · 90.6% | 3,327 · 0.911 · 91.0% | 8 · 75.0% | 260 · 0.859 · 85.0% |
| 3+ receptions | 798 · 0.909 · 91.7% | 840 · 0.918 · 91.4% | 42 · 0.858 · 85.7% | 0 |
| 4+ receptions | 165 · 0.872 · 90.3% | 225 · 0.879 · 88.9% | 68 · 0.863 · 86.8% | 8 · 100% |

Safe-set hit rates are unchanged to within a point. The candidate's visible effect is on **supply at equal hit rate**: 15% more qualifying 25+ yard legs (new entrants hit 90.3%) and 36% more at 4+ receptions (86.8% against a claimed 86.3%). It does not make safe legs safer.

Candidate calibration by band of `p_c` stays within 2.5 points of claimed in every floor band with 100 or more legs (for example 15+ yards: 0.875 → 88.2% on 954; 0.928 → 92.6% on 815; 0.960 → 95.2% on 774. 2+ receptions: 0.876 → 88.2% on 1,467; 0.915 → 90.9% on 1,061; 0.971 → 96.5% on 799).

## 6. What this means under the standing rules

| Rule | Application |
|---|---|
| Six core sports only | NFL only in this brief. Nothing here touches other sports |
| Protected Picks on every Kalshi parlay; *PROT mandatory on every YES player prop | Every floor leg discussed is a YES player prop, so it would carry *PROT. Nothing here proposes an unprotected YES |
| Dabble slips exactly 16 legs | Unchanged. These features only rank candidates inside the existing NFL leg pool |
| Ceiling rung at its exposure cap → switch player, not rung | The selector in §8 iterates over players in probability order and never substitutes a tighter rung for the same player |
| Hit probability and calibration over quote EV | All gates in §9 are on hit rate, calibration and Brier. A price check is the last gate, not the first |
| Stakes in dollars | Shadow stake is **$0**. No stake change is proposed at any gate; promotion would let `p_a` re-rank floor candidates at the existing dollar size per ticket |

Practical guidance from the measurements:

- **Safest receiving floors** are the legs the baseline rates 0.95 or higher at the lowest rungs: 95.4% realised at 15+ yards and 96.5% at 2+ receptions, about 150 and 200 legs a season [C: 591/4, 798/4]. A player's 15+ yard leg and 2+ reception leg are close to the same event; count them as one exposure per player-game.
- **Do not veto or upgrade a safe floor on opponent coverage or pass rush.** The data show no difference at 15+ yards or 2+ receptions.
- **Breakout rungs:** a soft-coverage tier is worth logging as context for 75+ yards and 6+ receptions (+5 and +8 points over tough at the same model probability). Earlier briefs found such flags work as vetoes on NO ceilings rather than as reasons to buy YES tails [R: CLA-083, CLA-108]; the same reading applies here, and it stays a shadow flag until gate G4.
- **Hit rates here are upper bounds for one reason:** the weekly file has a row only when a player recorded a statistic (§10). A dressed receiver with no target is a floor miss the sample does not contain.

## 7. Shadow specification

### 7.1 Scoring rule

```
z      = (ypsn8 − MU[pos]) / SD[pos]          if window_snaps ≥ 100 else 0
p_shadow(rung) = sigmoid( A[rung] + B[rung]·logit(clip(p2(rung), 0.002, 0.998)) + C[rung]·z )
```

Constants fitted on all 2022–2026 rows (9,366 per market) for use from week 17 of 2026 until the next refit [M]. `MU`/`SD`: WR 1.0171 / 0.2666, TE 0.7913 / 0.1913.

| Rung | A | B | C |
|---|---:|---:|---:|
| 15+ yards | 0.1199 | 0.9475 | 0.0710 |
| 25+ | 0.0527 | 0.9771 | 0.0900 |
| 40+ | 0.0229 | 0.9838 | 0.0354 |
| 50+ | 0.0424 | 1.0154 | 0.0307 |
| 75+ | 0.0124 | 0.9900 | 0.0494 |
| 100+ | −0.0171 | 0.9883 | 0.0500 |
| 2+ receptions | 0.0894 | 0.9614 | 0.0931 |
| 3+ | 0.0790 | 0.9537 | 0.1124 |
| 4+ | 0.0149 | 0.9507 | 0.0918 |
| 5+ | −0.0065 | 0.9559 | 0.0725 |
| 6+ | −0.0133 | 0.9612 | 0.0397 |
| 8+ | −0.1711 | 0.9347 | 0.0485 |

Only the 25+ yard and 3+, 4+, 5+ reception rows have walk-forward support (§5.7). The others are logged for completeness and must not be read as validated. Rungs between the fitted ones (for example a 20+ or 30+ line) use the nearest fitted rung's `C` and the production model's own probability for that rung [H].

### 7.2 Bands and thresholds

| Name | Rule | Realised in walk-forward (§5.1) |
|---|---|---|
| `SAFE_A` | `p ≥ 0.95` | 95.4% (15+ yards), 96.5% (2+ receptions) |
| `SAFE_B` | `0.90 ≤ p < 0.95` | 91.1% to 93.2% across 15+, 25+, 2+, 3+ |
| `MARGINAL` | `0.85 ≤ p < 0.90` | 87.6% to 91.0% at 15+, 25+ yards and 2+, 3+, 4+ receptions. At 40+ yards this band hit 77.4% on 31 legs, so 40+ is not a floor rung |
| `cov_tier` | `adj ≤ 0.93` tough · `adj ≥ 1.07` soft · else mid · null under three defence games | §5.4 |
| `breakout_ctx` | `soft` and (`p2(75+) ≥ 0.25` or `p2(6+ rec) ≥ 0.30`) | 38.6% and 49.1% against 35.9% and 44.5% for all candidates |
| Pressure | Computed for audit only (`dsk`, `osk`, `pidx`); no band, no use | Null |

### 7.3 Shadow output schema

One row per game × player × market × rung, append-only, written before kickoff.

| Column | Type | Note |
|---|---|---|
| `run_ts_utc`, `decision_ts_utc` | timestamp | Decision time is kickoff − 60 minutes unless given |
| `season`, `week`, `game_id`, `kickoff_utc` | | nflverse game id |
| `gsis_id`, `player_name`, `pos`, `team`, `opp` | | Team from the weekly roster, never from PFF `team_name` |
| `market`, `rung` | text, number | `rec_yds` or `receptions` |
| `p_base` | float | Production or M2 probability for the rung |
| `p_shadow` | float | §7.1 |
| `band` | text | `SAFE_A`, `SAFE_B`, `MARGINAL` or null |
| `ypsn8`, `ypsn8_z`, `window_snaps`, `window_games` | float, float, int, int | |
| `cov_adj`, `cov_tier`, `def_games` | float, text, int | |
| `dsk`, `osk`, `pidx` | float | Audit only |
| `breakout_ctx` | bool | §7.2 |
| `prot_required` | bool | True for every YES player prop row |
| `max_feature_game_kickoff_utc` | timestamp | Latest game feeding any feature; must be earlier than `kickoff_utc` |
| `pff_snapshot_date`, `pff_yprr`, `pff_through_week_team` | date, float, int | Null until gate G2 work starts; never used in `p_shadow` |
| `coef_version`, `lineage_sha` | text | Hash of input file hashes and the constants table |
| `stake_usd` | number | Always 0 in shadow |
| `shadow` | bool | Always true |
| `result_value`, `hit`, `graded_ts_utc` | number, bool, timestamp | Filled by the grader from official stats |

### 7.4 Tests

| # | Test | Assertion |
|---|---|---|
| T1 | As-of guard | `max_feature_game_kickoff_utc < kickoff_utc` on every row; a row that fails is dropped and counted |
| T2 | No equality join | Features join on "game strictly earlier", never on equal season-week (CLA-050 rule A3) |
| T3 | Leak canary | On any backtest, an opponent-coverage slope above 2.5 yards per SD or a pressure slope below −0.5 fails the run pending review (§5.5) |
| T4 | Priors | League priors reproduce §3 from 2020–2021 rows (WR 8.06 yards per target, sack rate 0.0607, WR 0.993 yards per snap) |
| T5 | Golden rows | Rebuild `CLA-118_scripts/j2.jsonl` and match `ypsn8` and `adj` on 50 sampled rows to 1e-6 |
| T6 | Monotone | `p_shadow` is non-decreasing in `ypsn8_z` at fixed `p_base` |
| T7 | Neutral fallback | `window_snaps < 100` gives `z = 0`; `def_games < 3` gives null tier |
| T8 | Identity join | Snap rows join on GSIS id, not on name (§10 records a 5 to 6% name-key miss rate) |
| T9 | Path guard | Any input ending `.db`, `-wal` or `-shm` raises before open |
| T10 | Protection flag | Every YES player prop row has `prot_required = true` |

## 8. Prototype (Python, not executed)

```python
# research/pff_features/recv_shadow.py  (proposed location; research only, writes only its own store/)
from __future__ import annotations
import math
from dataclasses import dataclass

PRIOR_YPSN = {"WR": 0.9934, "TE": 0.6947}          # 2020-2021 yards per offensive snap
MU_SD      = {"WR": (1.0171, 0.2666), "TE": (0.7913, 0.1913)}
K_SNAPS, MIN_SNAPS, WINDOW = 150.0, 100, 8
PRIOR_YPG  = {"WR": 160.2027, "TE": 51.6070}        # yards allowed per game to the position
TOUGH, SOFT, MIN_DEF_GAMES = 0.93, 1.07, 3
COEF = {  # (market, rung): (A, B, C)   -- section 7.1
    ("rec_yds", 15): (0.1199, 0.9475, 0.0710), ("rec_yds", 25): (0.0527, 0.9771, 0.0900),
    ("rec_yds", 40): (0.0229, 0.9838, 0.0354), ("rec_yds", 50): (0.0424, 1.0154, 0.0307),
    ("rec_yds", 75): (0.0124, 0.9900, 0.0494), ("rec_yds", 100): (-0.0171, 0.9883, 0.0500),
    ("receptions", 2): (0.0894, 0.9614, 0.0931), ("receptions", 3): (0.0790, 0.9537, 0.1124),
    ("receptions", 4): (0.0149, 0.9507, 0.0918), ("receptions", 5): (-0.0065, 0.9559, 0.0725),
    ("receptions", 6): (-0.0133, 0.9612, 0.0397), ("receptions", 8): (-0.1711, 0.9347, 0.0485),
}
FORBIDDEN_SUFFIX = (".db", "-wal", "-shm")

def _logit(p: float) -> float:
    p = min(max(p, 0.002), 0.998)
    return math.log(p / (1.0 - p))

def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))

@dataclass(frozen=True)
class PriorGame:            # one earlier game of the player; kickoff strictly before the target game
    season: int; kickoff_utc: float; rec_yards: float; off_snaps: int | None

def ypsn8(prior: list[PriorGame], pos: str, season: int) -> tuple[float, int, int]:
    """Shrunk yards per offensive snap over the last 8 snap-matched games of this or last season."""
    win = [g for g in sorted(prior, key=lambda g: g.kickoff_utc) if g.season >= season - 1][-WINDOW:]
    win = [g for g in win if g.off_snaps]
    snaps = sum(g.off_snaps for g in win)
    yards = sum(g.rec_yards for g in win)
    return (yards + K_SNAPS * PRIOR_YPSN[pos]) / (snaps + K_SNAPS), snaps, len(win)

def cov_adj(def_prior: list[dict], off_hist: dict[str, list[dict]], pos: str, kickoff_utc: float):
    """Schedule-adjusted yards allowed to `pos`.
    def_prior: this defence's earlier same-season games, each {game_id, offence, yards_to_pos, kickoff_utc}.
    off_hist[team]: that offence's same-season games, each {game_id, yards_by_pos, kickoff_utc}."""
    n = len(def_prior)
    if n < MIN_DEF_GAMES:
        return None, None, n
    allowed = sum(g["yards_to_pos"] for g in def_prior)
    expected = 0.0
    for g in def_prior:
        others = [h for h in off_hist[g["offence"]]
                  if h["kickoff_utc"] < kickoff_utc and h["game_id"] != g["game_id"]]
        expected += (sum(h["yards_by_pos"] for h in others) / len(others)) if len(others) >= 2 \
                    else PRIOR_YPG[pos]
    k = 4 * PRIOR_YPG[pos]
    adj = (allowed + k) / (expected + k)
    tier = "tough" if adj <= TOUGH else "soft" if adj >= SOFT else "mid"
    return adj, tier, n

def p_shadow(p_base: float, market: str, rung: float, ypsn: float, snaps: int, pos: str) -> float:
    a, b, c = COEF[(market, rung)]
    mu, sd = MU_SD[pos]
    z = (ypsn - mu) / sd if snaps >= MIN_SNAPS else 0.0
    return _sigmoid(a + b * _logit(p_base) + c * z)

def band(p: float) -> str | None:
    return "SAFE_A" if p >= 0.95 else "SAFE_B" if p >= 0.90 else "MARGINAL" if p >= 0.85 else None

def select_floors(rows: list[dict], cap_ok) -> list[dict]:
    """One leg per player-game, highest probability first. If a player's leg is blocked by an
    exposure cap, move to the next PLAYER; never substitute a tighter rung for the same player."""
    out, seen = [], set()
    for r in sorted(rows, key=lambda r: -r["p_shadow"]):
        key = (r["game_id"], r["gsis_id"])
        if key in seen or r["band"] is None:
            continue
        seen.add(key)                      # the player is consumed whether or not the cap allows the leg
        if cap_ok(r):
            out.append({**r, "prot_required": True, "stake_usd": 0, "shadow": True})
    return out
```

Notes for the port: `off_snaps` must come from snap counts joined on GSIS id; `p_base` should be the production NFL receiving probability if one exists, otherwise M2 rebuilt per the CLA-081 README; the as-of guard T1 belongs in the loader, not the scorer.

## 9. Promotion criteria

| Gate | Condition | If it fails |
|---|---|---|
| G0 Port check | A Python port reproduces §5.7 (`ypsn8` at 3+, 4+, 5+ receptions and 25+ yards) to within rounding, using GSIS-id joins | Stop; the jq result does not stand on its own |
| G1 Forward shadow | Weeks 17–18 of 2026 plus the 2027 regular season, at least 1,800 eligible player-games: paired ΔBrier (`p_base` against `p_shadow`) positive at each of 3+, 4+ and 5+ receptions, and pooled t ≥ 1.5 across those three rungs with week clustering | Keep logging; no use |
| G1b Calibration | `p_shadow ≥ 0.90` realises within ±2 points of claimed on at least 400 legs; `SAFE_A` realises ≥ 93% on at least 150 legs | Refit `A`, `B`; if it fails twice, retire |
| G2 PFF upgrade | At least 8 reconciled weekly PFF captures (CLA-050 P50-01). Build yards per route from weekly deltas, strictly earlier games only. It must beat `ypsn8` in paired Brier at 3+ and 4+ receptions on at least 1,000 legs with t ≥ 2 | Keep the free twin; stop spending effort on PFF route metrics for floors |
| G3 Price | On at least 300 real *PROT receiving floor legs with recorded asks: realised hit rate minus ask ≥ 0 after fees, and `p_shadow` Brier ≤ ask-implied Brier + 0.002 | Use for ranking among already-approved legs only |
| G4 Breakout flag | `breakout_ctx` legs realise at least 3 points above same-probability non-flagged legs on 400 or more forward legs, positive in both halves | Drop the flag |
| G5 Owner | Sign-off, and the separate decision to lift the NFL props exclusion | — |

Kill rule: two consecutive four-week windows in which `p_shadow ≥ 0.90` legs realise below 85%.

Power [C]. The 4+ receptions gain of 3.5 × 10⁻⁴ had a standard error of 1.07 × 10⁻⁴ on 7,430 rows. A single forward season of about 1,900 rows has a standard error near 2.1 × 10⁻⁴, so it cannot confirm that rung alone at t = 2. That is why G1 asks for sign agreement across three rungs and a pooled t of 1.5, and why the four-season history in §5.7 remains the main evidence. Coverage and pressure features have no promotion path: they failed here and there is no forward test defined for them.

## 10. Limits

- **No PFF feature was tested without leak.** Part C is a best case for PFF; nulls there are informative, positives are not. PFF man/zone and pressured/clean splits are not in the feed and remain untested.
- **Twins are proxies.** Coverage twins correlate 0.5 to 0.7 with PFF coverage fields and pressure twins 0.2 to 0.5. A true pressure effect smaller than the twins can detect is possible; the direct PFF pressure test is leak-favoured and null, with standard errors near 0.8 yards per SD, so an effect under about 1.5 yards per SD cannot be excluded.
- **PFF team totals use `team_name`.** Traded defenders and linemen sit on their latest team (CLA-050 H1–H2). I did not correct this; it adds noise to Part B and Part C.
- **Stat-row selection.** The weekly file has a row only when a player recorded a statistic, so dressed receivers with no target are missing and floor hit rates are upper bounds. I could not size this cleanly: under the name-key join, 6.1% of WR games at ≥ 50% snap share have no stat row, 5.0% at ≥ 70% and 5.2% at ≥ 85% (TE: 11.7%, 7.6%, 6.8%) [M]. A rate that flat across snap shares points mostly to name mismatches rather than zero-catch games, but the true share is unmeasured.
- **Name-key joins.** Snap counts were joined on a letters-only name key. Unmatched games drop out of the `ypsn8` window.
- **Pass-specific snaps are not separated.** `ypsn8` uses all offensive snaps; PFF routes exclude run-blocking snaps. This matters most for tight ends and is the reason gate G2 exists.
- **Multiple comparisons.** 168 add-on tests were run. Only the `ypsn8` results at reception floors stand out, and only within their own family.
- **Add-on fitting.** The feature coefficient was fitted with the baseline recalibration held fixed, which is slightly conservative for the feature. The first fold trains on one season.
- **`p_a` selection sets were not tabulated.** §5.8's set comparison is for the two-term candidate.
- **2026 is incomplete** (through week 16 for eight teams, week 15 for the rest) and nflverse 2026 rows were not checked against an outside source.
- **No prices.** Kalshi receiving ladders were not read; which receiving rungs Kalshi lists, and at what ask, is unverified here.
- **The NFL props exclusion** is quoted from CLA-050 and was not re-read from configuration.
- All computation was inline `jq`; the Python in §8 is unexecuted.

## 11. Tickets

| ID | Owner | Size | Deliverable | Acceptance |
|---|---|---|---|---|
| P118-01 | Freebuff | S | Port `CLA-118_scripts` builds to Python with GSIS-id joins; re-run §5.2, §5.5, §5.7 | Gate G0; differences listed |
| P118-02 | NFL Specialist | S | `recv_shadow.py` per §7–§8 with tests T1–T10; weekly shadow rows from week 17 | Rows written before kickoff; T1 violations zero |
| P118-03 | Data Guardian | S | Keep the four-times-weekly PFF capture (CLA-050 P50-01) with `through_week_by_team` in the manifest | Eight reconciled Tuesday snapshots by mid-2027 season |
| P118-04 | NFL Specialist | M | After P118-03: yards per route from weekly deltas against `ypsn8` | Gate G2 result on one page |
| P118-05 | Freebuff | S | Add leak canary T3 to any backtest harness that reads a paid-feed snapshot | A snapshot-style join of the 2026-12-26 file to 2026 games fails the canary |
| P118-06 | Data Guardian | S | Read-only export of Kalshi NFL receiving ladders (rungs, asks, settlement) | File available for gate G3 |

Decisions for the owner:

1. Confirm that PFF coverage and pressure fields stay out of receiving-prop probabilities (this report's finding).
2. Approve `ypsn8` as a $0 shadow feature under gates G0–G1.
3. Confirm that the PFF subscription's value for receiving floors now rests on one test (gate G2), with CLA-050's other uses (sacks, quarterback props, role shifts) judged separately.

## Appendix. Files

`research/claude_architect/reports/CLA-118_scripts/`:

| File | Rows | Content |
|---|---:|---|
| `j.jsonl` | 18,733 | League-prior row plus one row per eligible WR/TE player-game and market (2022–2026): M0 and M2 walk-forward rung probabilities, outcomes, and the as-of coverage and pressure twins |
| `j2.jsonl` | 18,733 | `j.jsonl` plus `ypsn8`, `tpsn8` and their full-season (leaky) counterparts |
| `pff_rec.jsonl`, `pff_cov.jsonl`, `pff_rush.jsonl`, `pff_blk.jsonl` | 496, 809, 835, 988 | Flat extracts of the PFF snapshot with nflverse team codes |
| `pff_team.jsonl` | 32 | Team-level PFF coverage, pass-rush and pass-block aggregates |
| `README.md` | | Build and test programs, field guide |
