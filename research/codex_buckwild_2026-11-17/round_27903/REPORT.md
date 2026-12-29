# Round 27903 — previous overtime and fourth-quarter drives

## Head-coach review

R27902 stopped because its source labels did not satisfy the preregistration; it produced no score. The earlier NFL clock test had no matched price. Repeated gate checks and retrospective scores do not establish an edge. This round's drill was the idea-bank hypothesis that previous overtime changes next-game fourth-quarter drive rate. The model and target were fixed before scoring. I have not completed individual substantive critiques of all prior rounds; the [preregistration](PREREG.md) records five candidate drills and the selection.

## Result

Adding the previous-game overtime indicator did **not** improve prediction of whether a team has at least two fourth-quarter drives. The 2024–25 walk-forward test had **1,024 team-games, 512 games and 56 team-games after overtime**. Both teams' observations were kept together in the bootstrap. Lower scores are better; differences are candidate minus baseline.

| Score | Baseline | With overtime | Difference | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---:|---:|
| Brier | 0.008715 | 0.008721 | +0.000005 | [−0.000004, +0.000020] | 0.916 |
| Log loss | 0.050590 | 0.050937 | +0.000346 | [−0.000256, +0.001335] | 0.916 |

Neither comparison survives Holm correction across the two preregistered scores. The endpoint was nearly saturated: the observed event rate was **99.02% in 2024** and **99.22% in 2025**. Mean candidate predictions were 99.23% and 99.20%, respectively. Thus this threshold leaves little variation to explain, and these results do not rule out an effect on the number, timing or quality of drives. A fourth-quarter drive here is a distinct source `drive` ID with at least one valid down in Q4; it may have begun in Q3. Overtime is any recorded play after Q4 in the previous same-season game, including across a bye. This is not a direct measure of fatigue.

The historical models were refit before each evaluation week on earlier records, with same-week outcomes withheld and team history reset each season. The baseline used home status, days since the preceding game and a smoothed five-game team history. The candidate added prior overtime. The source supplied 271 usable regular-season games in 2022 and 272 in each of 2023–25, with no games excluded by the stated fourth-quarter rule; first-week team-games lack same-season history and do not enter the forecasts. [Results](results.json) contain the source hashes, coverage and season summaries. Historical records are exposed and may have been revised; the bootstrap does not account for team, week, training or wider search uncertainty. This is a predictive comparison, not a causal result.

There were no authenticated native Kalshi asks, sizes, fees or fills for this target. **Market log loss and paper ROI are unavailable.** No result supports promotion, live wiring, or a 750x+ ticket edge. The as-of coefficient study remains formally reported unfit and unscored under its unchanged gates; its outcomes were not inspected.

## Custody and checks

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/NFL_R27903_Q4_PREVIOUS_OT_LOOK.jsonl) were committed as `832ff85dc` before source outcomes were loaded. The code and synthetic checks were committed as `6da415e92` before the one scoring run. Five tests passed, covering previous-overtime propagation, same-week isolation, season reset, Holm arithmetic and the coverage guard. The [scored record](../../codex_manager/look_ledger/NFL_R27903_Q4_PREVIOUS_OT_SCORED.jsonl) records the first identified look for this family and sample; unindexed prior research cannot be ruled out. Do not rerun or tune this scored look. Test command: `PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/round_27903 -p 'test_study.py' -v`.

The [scoreboard entry](SCOREBOARD_ENTRY.md) preserves this result separately because the shared scoreboard already has unrelated working-tree changes. No fwd_dec3 gate was checked, no sealed forward outcomes or live database were accessed, and no bet, order, RFQ, protected process, frozen list or placement code was touched. Disk was below 25 GB free; the downloaded historical files were held in memory and no bulky derived files were created or deleted.
