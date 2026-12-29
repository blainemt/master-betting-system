# Round 27764 — QB passing-attempt dispersion

## Coach review

R27763's gamma rushing-yard result beat a weak normal comparator on exposed history but showed overconfidence and had neither independent prices nor valid evidence of a betting edge. Earlier rounds repeatedly recycled samples or treated gate checks as progress. This round registered one fixed equation before scoring and reports the weaknesses alongside any apparent improvement.

The prereg lists six ideas, including QB attempt dispersion, possession-clock effects, NHL special teams, coach fatigue, scoring-run decay and rushing/receiving dependence. Only the first was tested. R27760 completed the NHL grade and v3 workload study; R27761 completed the college clock comparison; alt-line lane round 74 published the player-line market/side reliability curve and froze a paper-only haircut. The as-of coefficient prereg requires 30 distinct captured slates before fitting. No forward gate or sealed outcomes were checked.

## Preregistered historical comparison

Registration and the planned look were committed as `08ec502f9` before scoring. For QBs with a prior-only eight-recorded-game mean of at least 15 attempts, the two fixed distributions use the same mean and standard deviation, 0.25 times that mean. A gamma candidate is compared with a normal baseline at thresholds of 20+, 30+ and 40+ attempts, both with a half-attempt continuity boundary. No coefficient or calibrator was fitted. The shape comparison does not test whether the chosen 0.25 scale is correct.

There were **1,114 player-games in 541 games**, including 559 observations in 2024 and 555 in 2025. Six earlier-to-current season files provide prior history. No duplicate player/game or player/week rows required exclusion. These seasons were held out from the fixed formula and each player's history is earlier only; however, the archives are previously exposed, not independently blinded. The three thresholds reuse the same player-games.

| Attempts | Metric | Normal | Gamma | Gamma − normal | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 20+ | Brier | 0.127684 | 0.128573 | +0.000890 | [+0.000138, +0.001629] | 0.0392 |
| 20+ | Log loss | 0.415571 | 0.428264 | +0.012693 | [+0.006536, +0.019318] | 0.0024 |
| 30+ | Brier | 0.255370 | 0.255653 | +0.000282 | [−0.001120, +0.001631] | 0.6775 |
| 30+ | Log loss | 0.769993 | 0.755322 | −0.014671 | [−0.022560, −0.007559] | 0.0024 |
| 40+ | Brier | 0.125452 | 0.122969 | −0.002483 | [−0.003117, −0.001844] | 0.0024 |
| 40+ | Log loss | 0.468313 | 0.447782 | −0.020531 | [−0.028007, −0.013618] | 0.0024 |

Lower is better. Holm covers all six preregistered comparisons; it identifies deterioration at 20+ as well as improvement in the listed 30+ and 40+ metrics. The 5,000-draw percentile intervals are unadjusted and resample whole games, without separately addressing shared players or weeks. Bootstrap-sign p-values have finite-draw resolution. This does not justify choosing thresholds after seeing results.

Descriptive candidate calibration for probabilities **70% through 90%, inclusive**: at 20+, 234 observations averaged **83.48%** predicted versus **78.63%** hits; at 30+, 204 averaged **76.63%** versus **64.22%**; at 40+, there were no observations. Rows share games and players. These figures show substantial observed overconfidence in those selected groups, not an independently validated adjustment.

The weekly archive conditions on recorded appearances, not a prospectively frozen starter or contract universe. It does not establish inactives, injury timing, DNP/void treatment, source receipt times, or exact market terms. There are no timestamped Kalshi asks, fees, or fill records in this comparison. **No promotion or live wiring.** A stronger independent, priced forward evaluation would be needed before any economic inference.

## Scoreboard and parlay readiness

Historical NFL QB attempt thresholds 20+/30+/40+: gamma log loss **0.428264 / 0.755322 / 0.447782**, with calibration as above; ask log loss and paper ROI unavailable. No priced 750x+ paper tickets or paper hits were created. Model joint probabilities and actual fill economics are unavailable; gross fair break-even at 750x and 1000x is 0.1333% and 0.1000%, respectively, before fees. This experiment establishes neither EV nor a market edge. The shared scoreboard has unrelated working-tree changes; the scoped entry is recorded separately without staging others' edits.

## Reproduction and custody

`OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27764/study.py` reproduces the scores from the hashed local CSVs; exact outputs and exclusions are in `results.json`. Two synthetic tests passed, checking earlier-only history, duplicate exclusion, gamma and normal boundaries and Holm adjustment. No live databases, sealed outcomes, protected processes, real-bet files, betting or placement code were accessed or modified. Disk fell from approximately 18 GB to 4.3 GB free, below the 25 GB threshold; this round created no bulky derived files to compress, and no files were deleted or other processes' artifacts archived.
