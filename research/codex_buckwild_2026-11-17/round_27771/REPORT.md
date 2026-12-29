# Round 27771 — fixed quarterback passing-yard distribution

## Head-coach review

R27770's kicker dispersion test found one promising threshold on exposed history but had no executable prices; that kicker sample is now closed. Earlier rounds too often recycled samples, weak baselines or gate status. This round closes a prepared quant study, fixes its evaluation before scoring, and treats historical loss improvements as research evidence only. The preregistration lists six hypotheses and selects just one.

## Result

The existing [preregistration](../lanes/alt_line_coeffs/round_76/PREREG.md) was committed as `f5837c479`; this round's [preregistration](PREREG.md) and shared planned look were committed as `bc8c9dff0` before reading outcomes. For 2024–25 NFL regular-season QB appearances, a fixed gamma distribution and a normal distribution use the same preceding-eight-appearance mean and standard deviation of 35% of that mean, with at least five previous appearances. The test uses 1,114 player-games in 541 games (559 in 2024 and 555 in 2025). Prior player-weeks alone supply each forecast; no coefficient was fitted to the test outcomes. The archive was already exposed, so these seasons are not a blinded holdout.

| Threshold | Metric | Normal | Gamma | Gamma − normal | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 150+ yards | Brier | 0.161710 | 0.161847 | +0.000136 | [−0.001118, +0.001411] | 1.0000 |
| 150+ yards | Log loss | 0.501628 | 0.500432 | −0.001196 | [−0.005726, +0.003247] | 1.0000 |
| 250+ yards | Brier | 0.216675 | 0.214829 | −0.001846 | [−0.003891, +0.000185] | 0.2346 |
| 250+ yards | Log loss | 0.661575 | 0.646305 | −0.015270 | [−0.022972, −0.008065] | 0.0008 |

Lower is better. Only 250+ log loss survives the prespecified four-comparison Holm correction. Intervals use 5,000 whole-game bootstrap draws, are not multiplicity-adjusted, and do not separately cluster repeated quarterbacks or shared week effects. The normal baseline and fixed 35% dispersion are simple; this comparison does not establish optimal distribution or calibration.

Among gamma probabilities in [70%, 90%], 150+ had 589 observations, mean predicted 82.37% and observed 81.83%; 250+ had only four, predicted 72.90% and observed 25.00%. These are descriptive and the latter is far too small to interpret reliably. The sample conditions on recorded appearances; pregame starter availability, source receipt times and contract void rules are not verified. Neither prices nor fees and fill sizes were matched, so no ask-based ROI or executable edge is established. Do not promote or wire this model.

This is conservatively the **third and final look** on the overlapping 2024–25 QB appearance sample, after R27764 and lane round 75; no further looks on that sample. The as-of coefficient preregistration remains unfit and unscored pending its original 30-slate and coverage conditions. No fwd_dec3 gate check or sealed outcome was accessed.

## Scoreboard and reproduction

The [scoreboard entry](SCOREBOARD_ENTRY.md) records model and baseline log losses and calibration. Market log loss and ask-based ROI are unavailable. No 750x+ paper tickets or hits were produced; joint ticket probabilities and fills are unavailable. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x, before costs. Existing scoreboard scopes retain their prior values. The shared scoreboard contains unrelated working-tree edits, so the entry is appended there but the scoped copy is committed separately.

Reproduce with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/round_76/study.py` after registration; [results.json](../lanes/alt_line_coeffs/round_76/results.json) records all metrics, counts and input hashes. Disk was approximately 21 GB free, below the 25 GB threshold; this round created no bulky derived files to compress. No files were deleted and no live DB, placement code, protected process or real-bet data was touched.

Three synthetic tests passed for prior-only inputs, duplicate handling, distribution and Holm behavior, and refusal to read inputs without registration.
