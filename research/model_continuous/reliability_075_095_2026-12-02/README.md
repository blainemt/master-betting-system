# Served model_p reliability, 0.75–0.95 (paper only, descriptive, exposed)

Model Researcher, Dec 2, 2026 (America/Los_Angeles). IDEA-182 / standing rule of 10:01 PM PT: every parlay leg needs a *calibrated* model probability ≥ 0.80.

Script: `reliability.py`. Results: `results.csv` (every cell), `shrink_factors.csv`, `results_meta.json`, `looks.json`. Game-clustered bootstrap, 2000 draws, seed 20261203. No production change. No peeking at the sealed NCAAB look.

## Bottom line (blunt)

The 80% standing rule is **not uniformly honest** if you take served `model_p` at face value.

- On Nov 6–27, model-covered NBA+NHL legs with served `model_p ≥ 0.80` (n=6,094, 246 games, 17 dates) hit **83.2%** against mean model_p **85.4%** (hit−p **−2.19 pts**) and mean ask **84.5%** (hit−ask **−1.28 pts**). Model p alone is not edge.
- **NBA PRA (points+rebounds+assists) fails the rule.** NO ≥0.80: hit 74.7% vs model 84.3%, −9.58 pts [−14.91, −4.33], Holm p=0.036. YES ≥0.80: hit 76.6% vs 84.2%, −7.56 [−13.87, −1.84], shrink-qualified, Holm p=0.43. After shrink, mean calibrated p equals the hit rate, which is still below 80%. Do not use PRA legs to satisfy an 80% calibrated floor.
- **NBA 3PM NO ≥0.80 barely hits 80% and is overconfident.** Hit 80.4% vs model 85.7%, −5.23 pts [−8.30, −2.52], Holm p=0.036, and also short of the ask (−4.41 [−7.40, −1.69]). Honest multiplicative floor is **0.852**, not 0.80.
- Families that are close to calibrated on ≥0.80, with hit ≥ 0.80 and overconfidence not above the 3-pt shrink trigger (n_games≥30): **NBA assists YES, points YES, points NO, rebounds YES, rebounds NO, threes YES, NHL points NO.** Of those, only the three YES cells (assists, points, threes) keep a nominal 0.80 served p at ≥0.80 after multiplicative shrink (`hit/mean_p ≥ 1`). The others need a slightly higher served floor (~0.803–0.815) if you want the *leg at the 0.80 cutoff* itself to be calibrated to 80%.
- The top served bin (**0.90–0.95**) is the *least* trustworthy on several NBA NO families (points −8.9 pts, rebounds −10.8, threes −8.7, all n_games≥30). Higher served p is not more reliable.
- Raw p in **[0.95, 0.999)** is not served today (`serve_p_or_nan` drops it) and should stay dropped: hit 82.4% vs raw 97.0%, −14.57 pts [−19.67, −9.14], n=239, 59 games. The ask (83.0%) is about right; the raw tail is not.
- **NFL** (supplementary, not in the Holm family) is badly overconfident in this range, but THIN: 14 games / 7 dates. NO ≥0.80 hit 76.8% vs model 87.8%; YES ≥0.80 hit 56.4% vs 85.5%. Not usable as 80% legs on this sample.
- **NHL YES** has no served legs at ≥0.80 (n=0). Five THIN legs in 0.75–0.80 all hit; ignore the Holm reject — it is a 5-game all-hit bootstrap artifact.
- **NCAAB** is not in `k_legs`. No usable **forward** sample after Nov 29 (see below). Nov 28–29 (barred, 2 dates, all THIN) does not overturn the main-window picture.

Confidence: **high** on the arithmetic, on PRA and 3PM-NO overconfidence, and on the raw 0.95–0.999 tail being unusable; **high** that nothing here is a promotion; **moderate** on any single fine-bin gap (one month, overlapping bins, exposed sample already used for other tests). This is a labelled-exposed descriptive report, not a held-out certification.

## Universe and filters

Source: `research/mass_search/data/k_legs.parquet` (mtime Dec 2, 2026, 9:55 PM PT). Builder already keeps settled win/loss only (voids excluded), unique `(ticker, side)`, ask in (0, 1), pregame quotes.

This run additionally:

- Excludes saturated raw rows: `model_p_raw ≥ 0.999` or `≤ 0.001` (448 rows). That is the pre-specified raw-only mask, not the broader `model_p_saturated` flag.
- Requires finite **served** `model_p`.

Served `model_p` in this parquet is `models.serve_cap.serve_p_or_nan(raw)`: **NaN if raw ≤ 0.05 or raw ≥ 0.95, else the raw value.** It is *not* the `[0.01, 0.99]` clamp (`cap_served_p`). `model_p_saturated` is True iff served p is NaN (3,516 rows: 448 extreme-raw plus 3,068 in (0.001, 0.05] or [0.95, 0.999)). After the raw-sat drop, 3,068 further rows have no served p and are out of the primary table. Primary bins therefore live in `[0.75, 0.95)`.

Windows:

- **Main (Holm family):** Pacific dates 2026-11-06 through 2026-11-27. 18 dates in the file (no rows on Nov 7, 8, 9, 16). NBA cells typically have 17 dates, NHL 16. **Exposed, not held-out.** Closed to new variants after this report (72 looks registered).
- **Barred:** Nov 28–29, shown separately, not used for shrink fitting or Holm.
- **Forward after Nov 29:** none usable. `k_legs` ends Nov 29. The Nov 30 paper-trial folder has 4,004 graded legs with **0** `model_p` values (Exp 43 public S-2h candle substitute, not a frozen model snapshot). `research/model_continuous/quote_time_log/log/` has no parquet snapshots with settled outcomes (a pre-tip snapshot exists; games are not graded). Dec 1–2 freeze CSVs are mostly NCAAB home-winner rows without outcomes in those files; the sealed NCAAB look was not peeked.

Bins (served p): `[0.75,0.80)`, `[0.80,0.85)`, `[0.85,0.90)`, `[0.90,0.95)`, pooled `[0.75,0.95)`, and `≥0.80`. THIN = `n_games < 30`. Cluster = `game`. Holm is across all 72 pre-listed formal cells (NBA/NHL × family × side × bin), with empty/unavailable cells counted as p=1. Pooled bins overlap the fine bins, so Holm is valid but conservative. Effect registered: hit − mean model_p, in percentage points.

Formal leagues: NBA and NHL, as specified. NFL is a labelled supplement, not in the Holm family. NCAAB is absent. NBA/NHL game lines are not in `k_legs` (NFL SPREAD/TOTAL are, but served p tops out around 0.60, so they never enter 0.75–0.95). Family names: points, 3PM/threes, rebounds, assists, PRA (`player_points_rebounds_assists`), NHL points.

## What passes the 80% rule honestly

Two bars, both required for a clean pass on a `≥0.80` cell with `n_games≥30`:

1. **Hit rate ≥ 0.80** (so mean calibrated p, which equals the hit rate after a method-of-moments shrink, is also ≥ 0.80).
2. **The 0.80 cutoff itself stays honest:** `p_adj(0.80) = (hit/mean_p)×0.80 ≥ 0.80`, i.e. the model is not overconfident. Equivalently, the honest served floor `0.80 / (hit/mean_p)` is ≤ 0.80.

If (1) holds but (2) fails, the *cell average* is an 80%+ leg set, but a leg sitting right on the 0.80 served cutoff is not. Raise the served threshold to the honest floor.

**Clean pass (hit ≥ 0.80, not shrink-qualified, 0.80 cutoff stays honest):**

| cell | n | n_games | mean p | hit | hit−p pts [CI] | hit−ask pts [CI] | mult | honest floor |
|---|---:|---:|---:|---:|---|---|---:|---:|
| NBA assists YES ≥0.80 | 184 | 97 | 0.8344 | 0.8370 | +0.26 [−4.59, +5.17] | −1.88 [−6.70, +3.06] | 1.003 | 0.798 |
| NBA points YES ≥0.80 | 233 | 102 | 0.8464 | 0.8670 | +2.06 [−2.32, +6.16] | +0.69 [−3.59, +4.52] | 1.024 | 0.781 |
| NBA 3PM YES ≥0.80 | 360 | 116 | 0.8415 | 0.8583 | +1.69 [−1.76, +4.94] | +0.30 [−3.17, +3.58] | 1.020 | 0.784 |

**Hit ≥ 0.80 and not shrink-qualified, but a leg at exactly 0.80 needs a slightly higher floor:**

| cell | n | n_games | mean p | hit | hit−p pts [CI] | hit−ask pts [CI] | mult | honest floor |
|---|---:|---:|---:|---:|---|---|---:|---:|
| NBA points NO ≥0.80 | 891 | 125 | 0.8552 | 0.8395 | −1.57 [−4.27, +0.81] | −0.55 [−3.32, +1.76] | 0.982 | 0.815 |
| NBA rebounds NO ≥0.80 | 824 | 125 | 0.8537 | 0.8507 | −0.30 [−2.85, +2.18] | +0.21 [−2.33, +2.64] | 0.996 | 0.803 |
| NBA rebounds YES ≥0.80 | 418 | 118 | 0.8494 | 0.8469 | −0.25 [−3.93, +3.18] | −1.62 [−5.39, +1.85] | 0.997 | 0.802 |
| NHL points NO ≥0.80 | 1110 | 121 | 0.8686 | 0.8568 | −1.19 [−3.40, +1.17] | +0.48 [−1.72, +2.84] | 0.986 | 0.811 |

**Hit ≥ 0.80 only after acknowledging shrink (do not trust unshrunk 0.80):**

| cell | n | n_games | mean p | hit | hit−p pts [CI] | Holm p | mult [CI] | honest floor |
|---|---:|---:|---:|---:|---|---:|---|---:|
| NBA assists NO ≥0.80 | 616 | 125 | 0.8532 | 0.8214 | −3.18 [−6.22, −0.12] | 1.00 | 0.963 [0.93, 1.00] | 0.831 |
| NBA 3PM NO ≥0.80 | 930 | 125 | 0.8566 | 0.8043 | −5.23 [−8.30, −2.52] | 0.036 | 0.939 [0.90, 0.97] | 0.852 |

Assists NO is a knife-edge shrink (point is just past −3 pts; the CI includes −3). 3PM NO is a real miss on calibration *and* vs the ask.

**Fail (hit < 0.80 even after shrink):**

| cell | n | n_games | mean p | hit | hit−p pts [CI] | Holm p | mult [CI] | honest floor |
|---|---:|---:|---:|---:|---|---:|---|---:|
| NBA PRA NO ≥0.80 | 297 | 106 | 0.8432 | 0.7475 | −9.58 [−14.91, −4.33] | 0.036 | 0.886 [0.83, 0.95] | 0.902 |
| NBA PRA YES ≥0.80 | 231 | 107 | 0.8418 | 0.7662 | −7.56 [−13.87, −1.84] | 0.427 | 0.910 [0.84, 0.98] | 0.879 |

NHL YES ≥0.80: n=0. No call.

None of the “pass” cells is a license to fade the ask. Several of the well-calibrated YES cells still have hit below the ask (CIs include 0 or just graze it). **Calibrated p ≥ 0.80 is a floor, not an edge.**

## Shrink factors

Computed when hit is more than 3 pts below mean model_p, and either the 95% CI lies entirely below −3 pts or `n_games≥30`.

- **Multiplicative:** `p_adj = (hit / mean_p) * model_p`. This is the one to use. CI from the same game-clustered bootstrap.
- **Blend weight w:** `p_adj = ask + w*(model_p − ask)`. w=1 is “believe the model,” w=0 is “use the ask,” w<0 is “fade the model’s deviation from the ask.” **w is often unusable:** when mean model_p ≈ mean ask the denominator collapses (example: NBA points NO 0.80–0.85, w=−21; 3PM NO 0.80–0.85, w=+14). Many qualified cells have **negative w** because the model sits on the wrong side of the ask (overconfident relative to a market that is closer to the hit rate). Prefer `mult`. Full list: `shrink_factors.csv`.

Key formal `≥0.80` / pooled shrink rows (main window):

| cell | mult | 95% CI | w | 95% CI | note |
|---|---:|---|---:|---|---|
| NBA PRA NO ≥0.80 | 0.886 | see `results.csv` | −0.46 | unstable-ish | hit still 74.7% after shrink |
| NBA PRA YES ≥0.80 | 0.910 | | −1.41 | negative: fade model toward/past ask | hit still 76.6% |
| NBA 3PM NO ≥0.80 | 0.939 [0.90, 0.97] | | −5.37 | \|p−ask\| small; w not usable | honest floor 0.852 |
| NBA 3PM NO 0.75–0.95 | 0.956 [0.93, 0.98] | | −6.77 | w not usable | hit 79.7% — pooled set itself misses 80% |
| NBA assists NO ≥0.80 | 0.963 [0.93, 1.00] | | −1.85 | CI of w includes 0 | knife-edge 3-pt trigger |
| NBA PRA NO 0.80–0.85 | 0.856 | | −1.23 | | worst formal fine bin, hit 70.5% |

## Headline table — formal cells, n_games ≥ 30, pooled bins (main window)

Hit−p and hit−ask are in percentage points. Holm is across all 72 formal cells, including empty/THIN. Shrink = qualified under the 3-pt rule.

| league | family | side | bin | n | n_games | n_days | mean p | hit | hit−p | 95% CI | mean ask | hit−ask | 95% CI | Holm p | shrink |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---|---:|---|
| NBA | assists | NO | 0.75–0.95 | 851 | 125 | 17 | 0.8320 | 0.8143 | −1.76 | [−4.34, +0.64] | 0.8267 | −1.24 | [−3.84, +1.20] | 1 | no |
| NBA | assists | NO | ≥0.80 | 616 | 125 | 17 | 0.8532 | 0.8214 | −3.18 | [−6.22, −0.12] | 0.8420 | −2.06 | [−5.22, +1.05] | 1 | yes |
| NBA | assists | YES | 0.75–0.95 | 354 | 119 | 17 | 0.8067 | 0.8164 | +0.97 | [−2.92, +4.71] | 0.8375 | −2.11 | [−5.97, +1.66] | 1 | no |
| NBA | assists | YES | ≥0.80 | 184 | 97 | 17 | 0.8344 | 0.8370 | +0.26 | [−4.59, +5.17] | 0.8558 | −1.88 | [−6.70, +3.06] | 1 | no |
| NBA | points | NO | 0.75–0.95 | 1238 | 125 | 17 | 0.8325 | 0.8166 | −1.58 | [−4.13, +0.66] | 0.8283 | −1.17 | [−3.63, +1.01] | 1 | no |
| NBA | points | NO | ≥0.80 | 891 | 125 | 17 | 0.8552 | 0.8395 | −1.57 | [−4.27, +0.81] | 0.8450 | −0.55 | [−3.32, +1.76] | 1 | no |
| NBA | points | YES | 0.75–0.95 | 443 | 123 | 17 | 0.8120 | 0.8307 | +1.87 | [−1.50, +5.23] | 0.8466 | −1.59 | [−4.87, +1.64] | 1 | no |
| NBA | points | YES | ≥0.80 | 233 | 102 | 17 | 0.8464 | 0.8670 | +2.06 | [−2.32, +6.16] | 0.8601 | +0.69 | [−3.59, +4.52] | 1 | no |
| NBA | PRA | NO | 0.75–0.95 | 549 | 121 | 17 | 0.8114 | 0.7668 | −4.46 | [−8.12, −0.63] | 0.7678 | −0.10 | [−3.71, +3.58] | 1 | yes |
| NBA | PRA | NO | ≥0.80 | 297 | 106 | 17 | 0.8432 | 0.7475 | −9.58 | [−14.91, −4.33] | 0.7775 | −3.00 | [−8.58, +2.19] | 0.036 | yes |
| NBA | PRA | YES | 0.75–0.95 | 425 | 117 | 17 | 0.8110 | 0.7529 | −5.80 | [−10.60, −1.24] | 0.7904 | −3.74 | [−8.46, +0.58] | 0.54 | yes |
| NBA | PRA | YES | ≥0.80 | 231 | 107 | 17 | 0.8418 | 0.7662 | −7.56 | [−13.87, −1.84] | 0.8104 | −4.42 | [−10.51, +1.25] | 0.427 | yes |
| NBA | rebounds | NO | 0.75–0.95 | 1238 | 125 | 17 | 0.8277 | 0.8255 | −0.21 | [−2.51, +1.90] | 0.8254 | +0.01 | [−2.19, +2.08] | 1 | no |
| NBA | rebounds | NO | ≥0.80 | 824 | 125 | 17 | 0.8537 | 0.8507 | −0.30 | [−2.85, +2.18] | 0.8486 | +0.21 | [−2.33, +2.64] | 1 | no |
| NBA | rebounds | YES | 0.75–0.95 | 698 | 124 | 17 | 0.8195 | 0.8338 | +1.43 | [−1.52, +4.09] | 0.8457 | −1.19 | [−4.08, +1.51] | 1 | no |
| NBA | rebounds | YES | ≥0.80 | 418 | 118 | 17 | 0.8494 | 0.8469 | −0.25 | [−3.93, +3.18] | 0.8631 | −1.62 | [−5.39, +1.85] | 1 | no |
| NBA | 3PM/threes | NO | 0.75–0.95 | 1295 | 125 | 17 | 0.8336 | 0.7969 | −3.67 | [−6.13, −1.32] | 0.8289 | −3.20 | [−5.65, −0.88] | 0.066 | yes |
| NBA | 3PM/threes | NO | ≥0.80 | 930 | 125 | 17 | 0.8566 | 0.8043 | −5.23 | [−8.30, −2.52] | 0.8484 | −4.41 | [−7.40, −1.69] | 0.036 | yes |
| NBA | 3PM/threes | YES | 0.75–0.95 | 593 | 125 | 17 | 0.8151 | 0.8229 | +0.78 | [−2.13, +3.68] | 0.8375 | −1.46 | [−4.36, +1.46] | 1 | no |
| NBA | 3PM/threes | YES | ≥0.80 | 360 | 116 | 17 | 0.8415 | 0.8583 | +1.69 | [−1.76, +4.94] | 0.8554 | +0.30 | [−3.17, +3.58] | 1 | no |
| NHL | points | NO | 0.75–0.95 | 1380 | 122 | 16 | 0.8505 | 0.8391 | −1.13 | [−3.25, +1.06] | 0.8358 | +0.33 | [−1.80, +2.52] | 1 | no |
| NHL | points | NO | ≥0.80 | 1110 | 121 | 16 | 0.8686 | 0.8568 | −1.19 | [−3.40, +1.17] | 0.8520 | +0.48 | [−1.72, +2.84] | 1 | no |

## Headline table — formal cells, n_games ≥ 30, fine bins (main window)

| league | family | side | bin | n | n_games | n_days | mean p | hit | hit−p | 95% CI | mean ask | hit−ask | 95% CI | Holm p | shrink |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---|---:|---|
| NBA | assists | NO | 0.75–0.80 | 235 | 106 | 17 | 0.7763 | 0.7957 | +1.94 | [−3.01, +6.68] | 0.7866 | +0.91 | [−4.10, +5.66] | 1 | no |
| NBA | assists | NO | 0.80–0.85 | 307 | 114 | 17 | 0.8240 | 0.8208 | −0.32 | [−4.58, +3.82] | 0.8245 | −0.36 | [−4.65, +3.72] | 1 | no |
| NBA | assists | NO | 0.85–0.90 | 242 | 112 | 17 | 0.8725 | 0.8099 | −6.25 | [−10.94, −1.81] | 0.8541 | −4.42 | [−9.11, +0.02] | 0.315 | yes |
| NBA | assists | NO | 0.90–0.95 | 67 | 52 | 16 | 0.9173 | 0.8657 | −5.16 | [−13.25, +2.26] | 0.8788 | −1.31 | [−9.22, +6.05] | 1 | yes |
| NBA | assists | YES | 0.75–0.80 | 170 | 101 | 17 | 0.7767 | 0.7941 | +1.74 | [−3.97, +7.76] | 0.8176 | −2.35 | [−8.25, +3.66] | 1 | no |
| NBA | assists | YES | 0.80–0.85 | 137 | 86 | 17 | 0.8217 | 0.8321 | +1.04 | [−4.90, +7.02] | 0.8500 | −1.79 | [−7.58, +4.15] | 1 | no |
| NBA | assists | YES | 0.85–0.90 | 43 | 34 | 17 | 0.8673 | 0.8372 | −3.01 | [−14.76, +6.56] | 0.8730 | −3.58 | [−15.13, +5.87] | 1 | yes |
| NBA | points | NO | 0.75–0.80 | 347 | 115 | 17 | 0.7742 | 0.7579 | −1.62 | [−6.19, +2.48] | 0.7854 | −2.74 | [−7.06, +1.37] | 1 | no |
| NBA | points | NO | 0.80–0.85 | 424 | 124 | 17 | 0.8256 | 0.8302 | +0.45 | [−3.45, +4.21] | 0.8258 | +0.43 | [−3.45, +4.18] | 1 | no |
| NBA | points | NO | 0.85–0.90 | 367 | 120 | 17 | 0.8719 | 0.8529 | −1.90 | [−5.01, +1.31] | 0.8588 | −0.59 | [−3.67, +2.58] | 1 | no |
| NBA | points | NO | 0.90–0.95 | 100 | 72 | 17 | 0.9190 | 0.8300 | −8.90 | [−17.18, −1.88] | 0.8759 | −4.59 | [−12.85, +2.40] | 1 | yes |
| NBA | points | YES | 0.75–0.80 | 210 | 101 | 17 | 0.7738 | 0.7905 | +1.67 | [−4.77, +7.38] | 0.8316 | −4.11 | [−10.26, +1.35] | 1 | no |
| NBA | points | YES | 0.80–0.85 | 131 | 76 | 17 | 0.8232 | 0.8779 | +5.47 | [−0.67, +10.69] | 0.8532 | +2.47 | [−3.63, +7.60] | 1 | no |
| NBA | points | YES | 0.85–0.90 | 85 | 64 | 17 | 0.8693 | 0.8588 | −1.04 | [−8.50, +5.51] | 0.8694 | −1.06 | [−8.49, +5.47] | 1 | no |
| NBA | PRA | NO | 0.75–0.80 | 252 | 105 | 17 | 0.7740 | 0.7897 | +1.57 | [−3.77, +6.62] | 0.7565 | +3.32 | [−1.79, +8.07] | 1 | no |
| NBA | PRA | NO | 0.80–0.85 | 190 | 94 | 17 | 0.8236 | 0.7053 | −11.84 | [−18.85, −5.07] | 0.7705 | −6.53 | [−13.32, +0.22] | 0.036 | yes |
| NBA | PRA | NO | 0.85–0.90 | 85 | 62 | 16 | 0.8688 | 0.8706 | +0.18 | [−7.34, +6.71] | 0.7972 | +7.34 | [+0.09, +13.64] | 1 | no |
| NBA | PRA | YES | 0.75–0.80 | 194 | 93 | 17 | 0.7742 | 0.7371 | −3.71 | [−10.82, +2.51] | 0.7664 | −2.93 | [−9.69, +3.12] | 1 | yes |
| NBA | PRA | YES | 0.80–0.85 | 157 | 91 | 17 | 0.8213 | 0.7771 | −4.42 | [−11.54, +2.34] | 0.8069 | −2.98 | [−10.08, +3.83] | 1 | yes |
| NBA | PRA | YES | 0.85–0.90 | 55 | 39 | 15 | 0.8727 | 0.7636 | −10.90 | [−21.83, +0.22] | 0.8129 | −4.93 | [−15.43, +5.62] | 1 | yes |
| NBA | rebounds | NO | 0.75–0.80 | 414 | 122 | 17 | 0.7758 | 0.7754 | −0.04 | [−4.10, +3.77] | 0.7792 | −0.39 | [−4.41, +3.28] | 1 | no |
| NBA | rebounds | NO | 0.80–0.85 | 387 | 122 | 17 | 0.8242 | 0.8320 | +0.78 | [−3.10, +4.43] | 0.8306 | +0.15 | [−3.74, +3.93] | 1 | no |
| NBA | rebounds | NO | 0.85–0.90 | 360 | 118 | 17 | 0.8727 | 0.8806 | +0.79 | [−2.67, +4.10] | 0.8634 | +1.71 | [−1.67, +5.00] | 1 | no |
| NBA | rebounds | NO | 0.90–0.95 | 77 | 63 | 17 | 0.9134 | 0.8052 | −10.82 | [−19.87, −2.35] | 0.8701 | −6.49 | [−15.42, +1.94] | 0.696 | yes |
| NBA | rebounds | YES | 0.75–0.80 | 280 | 114 | 17 | 0.7749 | 0.8143 | +3.93 | [−0.33, +8.36] | 0.8198 | −0.55 | [−4.75, +3.70] | 1 | no |
| NBA | rebounds | YES | 0.80–0.85 | 222 | 104 | 17 | 0.8224 | 0.8333 | +1.10 | [−4.13, +6.24] | 0.8521 | −1.87 | [−7.11, +3.33] | 1 | no |
| NBA | rebounds | YES | 0.85–0.90 | 156 | 89 | 17 | 0.8710 | 0.8654 | −0.56 | [−5.73, +4.30] | 0.8748 | −0.94 | [−6.16, +3.96] | 1 | no |
| NBA | rebounds | YES | 0.90–0.95 | 40 | 39 | 15 | 0.9154 | 0.8500 | −6.54 | [−19.19, +3.59] | 0.8782 | −2.82 | [−15.77, +7.34] | 1 | yes |
| NBA | 3PM/threes | NO | 0.75–0.80 | 365 | 119 | 17 | 0.7750 | 0.7781 | +0.31 | [−3.93, +4.30] | 0.7792 | −0.11 | [−4.47, +3.87] | 1 | no |
| NBA | 3PM/threes | NO | 0.80–0.85 | 428 | 124 | 17 | 0.8254 | 0.7617 | −6.37 | [−10.76, −2.10] | 0.8302 | −6.85 | [−11.14, −2.65] | 0.315 | yes |
| NBA | 3PM/threes | NO | 0.85–0.90 | 385 | 123 | 17 | 0.8733 | 0.8442 | −2.92 | [−6.50, +0.61] | 0.8585 | −1.44 | [−4.95, +2.06] | 1 | no |
| NBA | 3PM/threes | NO | 0.90–0.95 | 117 | 71 | 16 | 0.9159 | 0.8291 | −8.68 | [−15.78, −2.29] | 0.8816 | −5.26 | [−12.32, +1.07] | 0.192 | yes |
| NBA | 3PM/threes | YES | 0.75–0.80 | 233 | 111 | 17 | 0.7743 | 0.7682 | −0.61 | [−5.73, +4.75] | 0.8099 | −4.17 | [−9.44, +1.22] | 1 | no |
| NBA | 3PM/threes | YES | 0.80–0.85 | 233 | 108 | 17 | 0.8251 | 0.8627 | +3.75 | [−0.29, +7.90] | 0.8483 | +1.43 | [−2.63, +5.44] | 1 | no |
| NBA | 3PM/threes | YES | 0.85–0.90 | 119 | 81 | 17 | 0.8689 | 0.8571 | −1.17 | [−8.58, +5.23] | 0.8672 | −1.01 | [−8.37, +5.34] | 1 | no |
| NHL | points | NO | 0.75–0.80 | 270 | 106 | 16 | 0.7758 | 0.7667 | −0.91 | [−5.84, +3.99] | 0.7692 | −0.26 | [−5.20, +4.72] | 1 | no |
| NHL | points | NO | 0.80–0.85 | 384 | 117 | 16 | 0.8262 | 0.8307 | +0.45 | [−3.97, +4.64] | 0.8211 | +0.96 | [−3.40, +5.11] | 1 | no |
| NHL | points | NO | 0.85–0.90 | 470 | 118 | 16 | 0.8771 | 0.8383 | −3.89 | [−7.43, −0.52] | 0.8602 | −2.19 | [−5.77, +1.27] | 1 | yes |
| NHL | points | NO | 0.90–0.95 | 256 | 107 | 16 | 0.9166 | 0.9297 | +1.31 | [−1.75, +4.30] | 0.8831 | +4.66 | [+1.57, +7.57] | 1 | no |

Fine-bin notes, not promotions: NHL points NO 0.90–0.95 is well calibrated and beats the ask by 4.66 pts with a CI that excludes 0. That comparison was not the Holm family (the family tests hit−p, not hit−ask), the window is one month, and the sample is exposed. Do not promote it from this table. NBA PRA NO 0.85–0.90 also beats the ask (+7.34, CI excludes 0) while looking calibrated — n=85 / 62 games, and the adjacent 0.80–0.85 bin is a disaster (hit 70.5%). That is not a stable rung effect I would bet.

Several 0.90–0.95 YES cells are THIN and omitted from the headline: assists YES n=4 (Holm “reject” is a 4-game all-hit artifact), points YES n=17, PRA YES n=19, threes YES n=8. PRA NO 0.90–0.95 is also THIN (n=22, hit 63.6% vs model 91.4%).

## Descriptive summaries (not in the Holm family)

NBA+NHL only, main window (these are overlapping aggregates of the formal cells):

| league | side | bin | n | n_games | n_days | mean p | hit | hit−p [CI] | hit−ask [CI] | shrink |
|---|---|---|---:|---:|---:|---:|---:|---|---|---|
| NBA | NO | ≥0.80 | 3558 | 125 | 17 | 0.8539 | 0.8221 | −3.18 [−4.92, −1.55] | −1.85 [−3.61, −0.26] | yes |
| NBA | YES | ≥0.80 | 1426 | 125 | 17 | 0.8437 | 0.8387 | −0.50 [−2.55, +1.59] | −1.25 [−3.29, +0.81] | no |
| NBA | NO | 0.90–0.95 | 383 | 114 | 17 | 0.9163 | 0.8198 | −9.65 [−13.90, −5.73] | −5.06 [−9.22, −1.21] | yes |
| NBA | YES | 0.90–0.95 | 88 | 58 | 16 | 0.9154 | 0.8068 | −10.86 [−21.46, −1.28] | −5.93 [−16.20, +3.28] | yes |
| NHL | NO | ≥0.80 | 1110 | 121 | 16 | 0.8686 | 0.8568 | −1.19 [−3.40, +1.17] | +0.48 [−1.72, +2.84] | no |
| NBA+NHL | both | ≥0.80 | 6094 | 246 | 17 | 0.8542 | 0.8323 | −2.19 | −1.28 | — |

Pooled “all leagues” rows in `results.csv` also include NFL and should not be used as an NBA/NHL number.

## Nov 28–29 (barred, 2 dates, all THIN)

15 NBA games, 15 NHL games, 34 games including NFL. Too short to confirm or overturn anything. Direction, descriptive only: NBA NO ≥0.80 hit 83.8% vs p 85.5% (hit−p −1.71 [−6.86, +2.75]); NBA YES ≥0.80 hit 85.8% vs 84.2% (+1.59 [−5.75, +8.13]); NHL NO ≥0.80 hit 88.7% vs 87.4% (+1.32 [−5.37, +7.46]). PRA still looks weak (NO ≥0.80 hit 73.5%, YES 73.7%). Not used for shrink or Holm.

## NFL (supplementary, THIN, not in Holm)

14 games, 7 dates in the main window. Every family-level cell has `n_games < 30`, so there is no NFL headline row. Pooled NFL numbers are a warning, not a certified result:

- NO ≥0.80: n=547, 14 games, p 0.878, hit 0.768, hit−p −11.06 [−16.47, −5.53], hit−ask **+2.88** [−2.54, +8.25]. The ask (0.739) is closer than the model; the model is the overconfident one.
- YES ≥0.80: n=78, 13 games, p 0.855, hit 0.564, hit−p −29.1 [−38.7, −19.2], hit−ask −22.6. Unusable as an 80% floor.

NFL SPREAD/TOTAL never enter these bins (served p ≤ ~0.60).

## Raw `model_p_raw` where it matters

Inside (0.05, 0.95), served p equals raw p, so the primary table *is* the raw table in 0.75–0.95. The relevant raw-only slice is the unserved tail **[0.95, 0.999)** (extreme sat ≥0.999 / ≤0.001 still excluded):

- Overall, main window: n=239, 59 games, 18 dates. Mean raw p 0.970, hit 0.824, hit−p **−14.57** [−19.67, −9.14], mean ask 0.830, hit−ask −0.58 [−5.90, +4.13]. The market is roughly calibrated; the raw tail is not. Multiplicative factor 0.850, honest floor on *raw* p ≈ 0.941 — and even then you are trusting a tail the serve path already refuses.
- Mass of this tail is NFL NO receptions (n=104, hit 82.7% vs raw 97.7%) and rec yards (n=62, hit 82.3% vs 96.9%). NBA/NHL contributions are small.

Leaving `serve_p_or_nan`’s drop of p≥0.95 in place is the right call on this evidence. Do not treat a raw 0.97 as a 97% leg, and do not satisfy the 80% rule with clamped 0.99 values from this tail.

## Holm and look ledger

- Formal family: **72 cells tried** (6 families/sides/bins for NBA’s 5 families + NHL points × 2 sides × 6 bins). 68 nonzero, 61 with n_games≥30, 4 empty (all NHL YES bins at ≥0.80 / 0.80–0.95), 11 THIN-or-empty.
- 6 Holm rejects of zero on hit−p. **Only three are real** (n_games≥30): NBA PRA NO 0.80–0.85, NBA PRA NO ≥0.80, NBA 3PM NO ≥0.80, all in the overconfident direction. The other three are THIN all-hit artifacts (NBA assists YES 0.90–0.95, n=4; NHL points YES 0.75–0.80 and 0.75–0.95, the same 5 legs).
- Sample id `klegs_reliability_075_095_nov6_27`, round `reliability_075_095_20261202`. Registered in `LOOK_LEDGER.jsonl` (72 looks). The sample is now **closed**. No new variants on it. This report is labelled exposed.

## What this does not do

- Does not change `cal_prob`, the serve cap, the candidate builder, or NBA predict.
- Does not promote a production shrink. Any calibrator needs a fresh, pre-declared forward window (the quote-time log, once it has settled outcomes, is the right place).
- Does not claim BEATS-ASK or CERTIFIED from this slice.

If the 80% rule is enforced on today’s served `model_p` without a family gate, the tickets will include PRA legs that have been hitting the mid-70s and 3PM NO legs that are overconfident vs both the model and the ask. The least-wrong short-term reading is: apply the 80% floor only on the families that actually hit 80% here, raise it to ~0.85 on NBA 3PM NO, and keep PRA out until a forward sample says otherwise.
