# Round 27810 — missed threes and opposing center rebounds

## Head-coach review

R27809's fixed positive MLB dependence worsened both scores, and its marginal errors and absent prices made the cause uncertain. Repeated exposed replays, window hopping, weak baselines, and status-only reports have not established a betting edge. This round fixes one joint equation and reports its limitations. The [preregistration](PREREG.md) considers six hypotheses and selects the idea bank's missed-three/opposing-rebound relationship. Substantive individual critiques of every prior round remain unfinished.

## Registered historical comparison

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/NBA_R27810_MISSED_THREES_REBOUND_LOOK.jsonl) were committed as `fa894ee78` before scoring. For each game, the event is the lexically first team missing at least 25 three-point attempts and the opposing selected center recording at least five defensive rebounds. The center is selected from recorded participants by the largest earlier-only 10-appearance mean minutes; each marginal is an earlier-only 10-game event frequency with Beta(1,1) smoothing. Independence is the product of these marginals. The candidate applies a fixed FGM positive-dependence coefficient of +0.5; it is an assumption, not a fitted estimate of true dependence.

| Metric | Independence | Candidate | Candidate − baseline | 95% game-bootstrap CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.186028 | 0.185373 | −0.000655 | [−0.001413, +0.000113] | 0.08998 |
| Log loss | 0.558034 | 0.554466 | −0.003568 | [−0.006040, −0.001194] | 0.00960 |

Lower scores are better. **Log loss meets the registered Holm-adjusted improvement rule; Brier does not.** Mean missed-three probability was 45.21% versus 45.39% observed; mean center-rebound probability was 57.17% versus 58.89% observed. The independent joint averaged 25.94%, candidate 27.89%, and actual joint frequency was 28.60%. The candidate's 70–90% band contained only 23 games, mean prediction 76.22% versus 73.91% observed; this is descriptive, not evidence of calibration.

The 2,245 evaluation games are 1,145 in encoded 2024 and 1,100 in encoded 2025. The source contains 79,146 rows; within the 2023–25 scope, identity and duplicate checks found no invalid rows, and the specified participation/shot, mapping and team-date rules excluded no games. The result contains 3,693 valid historical games. These counts do not establish that every official participant is present or that retrospective box corrections were available at prediction time. Earlier evaluation games update later forecasts. The game bootstrap uses 5,000 resamples; its unadjusted percentile intervals and Holm p-values do not account for shared dates, repeated players or teams, parameter selection, or the wider adaptive research program.

This archive and these seasons were previously exposed. Furthermore, selecting a center from players who actually appeared uses information unavailable when a pregame ticket is chosen. The comparison therefore does not establish an independently blinded or deployable result, or isolate causal dependence from marginal error. There were no authenticated contemporaneous Kalshi asks, market terms, depth, fills or fees; market log loss and ask-based paper ROI are unavailable. No promotion or live wiring.

## Custody, tests and scoreboard

The [scored look](../../codex_manager/look_ledger/NBA_R27810_MISSED_THREES_REBOUND_SCORED.jsonl) is a first look for this distinct family and conservatively the second on the overlapping R27781 opposing-center sample; at most one sample look remains, subject to all other closure rules. [Results](results.json) record hashes and counts; [study.py](study.py) checks committed protocol and prior look, and refuses a second scoring run. Three synthetic tests passed, covering prior-only feature construction, exclusions, joint arithmetic and Holm output. Source files can change; do not rerun this scored look.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the result. No priced 750x+ paper ticket or paper hit was produced; actual joint price, fill-adjusted EV and ticket ROI are unknown. Gross break-even probabilities are 0.1333% at 750x and 0.1000% at 1000x, before costs. The pre-existing shared scoreboard had unrelated working-tree changes, which are not included in this round's commit.

The as-of A1/A3/A4 coefficient preregistration remains formally unscored under its existing 30-slate and coverage gates. No fwd_dec3 gate check, sealed outcome, live database, real-bet data, protected process or placement code was accessed. Disk free was below the 25 GB trigger; this round generated no bulky derived files to compress and did not delete or archive others' files.
