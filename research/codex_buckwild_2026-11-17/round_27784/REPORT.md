# Round 27784 — recent minutes weighting

## Head-coach review

R27783's heavy-tailed minutes model worsened multiple scores and its exposed appearance-only sample had no prices. Earlier rounds too often recycled data and treated status checks as progress. This round tests one fixed recent-form equation, reports the mistakes and the evidence, and does not claim a betting edge. A substantive individual critique of every previous round remains unfinished. The [preregistration](PREREG.md) lists six candidate ideas and selects the four-appearance half-life in backlog B-FORM-01.

## Historical comparison

Preregistration and the planned look were committed as `aa65bb118` before loading or scoring this study's outcomes. Both models forecast whether a player records at least 20 or 30 minutes, conditional on a recorded appearance. The baseline averages that player's last ten prior appearances, minimum seven. The candidate exponentially weights the same appearances with a half-life of four appearances. Both use a normal distribution with the same prior sample standard deviation, floored at four minutes. No half-life or threshold was tuned in this study.

The chronological evaluation contains **51,244 appearances in 2,462 games**, with 25,418 in season 2024 and 25,826 in 2025; season 2023 supplies initial history, and previous dates in the evaluation seasons can inform later predictions. The source and seasons had been exposed to prior research, including R27783 on this exact sample. This is sample look **2 of 3**, and the first look for this recency feature family. Chronological inputs are not an independently blinded holdout. The source hash and exclusions are in [results.json](results.json).

| Minutes | Metric | Equal-weight baseline | Recency candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 20+ | Brier | 0.132356 | 0.127079 | −0.005278 | [−0.005694, −0.004860] | 0.0008 |
| 20+ | Log loss | 0.434231 | 0.420242 | −0.013988 | [−0.015228, −0.012734] | 0.0008 |
| 30+ | Brier | 0.129220 | 0.126109 | −0.003111 | [−0.003484, −0.002742] | 0.0008 |
| 30+ | Log loss | 0.419487 | 0.409336 | −0.010151 | [−0.011327, −0.009016] | 0.0008 |

All four comparisons favor recency and survive Holm adjustment across the four fixed comparisons. Lower scores are better. Intervals are unadjusted percentiles from 5,000 whole-game bootstrap samples; they do not separately address repeated players, teams or date-level shocks. The adjusted p-values have finite bootstrap resolution and do not account for the broader history of selecting research ideas.

The 20+ candidate averaged **62.12%**, versus **64.10%** observed; among 8,165 candidate predictions in the inclusive 70–90% band, mean p was **81.15%** and the hit rate **83.12%**. For 30+, overall mean p was **27.93%** versus **30.40%** observed; the 5,220 predictions in the 70–90% band averaged **80.20%** versus **79.87%** observed. These bands are descriptive, selected and correlated, not independent haircut tests.

The first execution inadvertently treated the leading missing value introduced by shifting as an appearance in early partial windows, excluding **615** otherwise eligible rows. The error was identified immediately, corrected to use only actual preceding appearances, and the *same preregistered comparison* rerun. The initially incomplete output is preserved as [initial_bugged_results.json](initial_bugged_results.json); it is not a separate hypothesis or the reported result. Synthetic tests explicitly verify seven-appearance histories, the half-life weighting and same-day exclusion.

This source is retrospective: roster selection, injury status, DNP/void terms and data receipt timestamps are not established. No timed Kalshi asks, fees, fills or player-prop settlement were joined. Market loss, paper ROI, actual execution value, and the effect on a player-stat model are unknown. **No promotion or live wiring.**

## Custody and scoreboard

[Study code](study.py), the preregistration, planned and scored ledger records, and [scoreboard entry](SCOREBOARD_ENTRY.md) preserve this comparison. Three synthetic tests passed with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m pytest -q research/codex_buckwild_2026-11-17/round_27784/test_study.py`. Reproduce the corrected study with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27784/study.py`, subject to the recorded source hash.

The existing as-of A1/A3/A4 coefficient preregistration is formally reported but remains unfit and unscored under its original 30-slate and coverage gates. The fwd_dec3 gate was not checked; no sealed outcome, live database, real-bet data, placement code or protected process was accessed. No 750x+ priced paper ticket or paper hit was produced; joint probability, fill and paper ROI remain unavailable. Fair gross break-even is 0.1333% at 750x and 0.1000% at 1000x before fees. The shared scoreboard contains unrelated changes and is not staged. Disk had about 20 GiB free, below the 25 GB trigger; this round produced no bulky derived files to compress and did not delete or alter others' files.
