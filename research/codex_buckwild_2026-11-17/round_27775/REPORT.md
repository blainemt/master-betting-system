# Round 27775 — same-team receiver under joint

## Head-coach review and decision

R27774's team-defense joint was inconclusive, with imperfect marginals and no actual market prices. Prior rounds too often confused repeated gate reports, exposed replays, or weak baselines with independent evidence. Here the selected test is a fixed dependence equation; the result is a reason to reject this candidate for promotion, not evidence of a profitable alternative. Six ideas were considered in the [preregistration](PREREG.md), and only the same-team receiver-under equation was tested. A substantive individual critique of every prior round remains unfinished.

## Registered result

The [preregistration](PREREG.md) and shared planned look were committed as `d80f6ce4d` before historical outcomes were read. The idea bank suggests same-team receiver unders and target concentration; this test adapts it to a **fixed −0.15 Gaussian copula**, versus independence, using the same Poisson marginal probabilities. It does not estimate target concentration as a coefficient. For each team-game the two recorded WR/TE players with the highest prior eight-appearance target means were selected; the event is both recording at most two receptions. Each player's Poisson mean uses their prior eight recorded appearances, at least five. Every test prediction uses earlier weeks only; neither the copula nor its marginals were fit to the test outcomes.

The test has **1,088 team-game pairs in 544 games**, evenly split between 2024 and 2025. These seasons are chronological evaluations of a fixed formula on an already exposed archive; they are not a globally blinded holdout. The source hashes and counts are in [results.json](results.json).

| Metric | Independent baseline | Negative copula | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.059520 | 0.059736 | +0.000216 | [−0.000215, +0.000650] | 0.3319 |
| Log loss | 0.235735 | 0.243792 | +0.008056 | [+0.003663, +0.012758] | 0.0016 |

Lower is better. Log loss worsened after the prespecified two-test Holm correction; the Brier comparison did not survive it. The 5,000-draw percentile intervals resample whole games and are unadjusted; they do not separately address repeated players or shared week-level effects. The joint event occurred **72/1,088 times (6.62%)**, versus **5.51%** predicted by independence and **4.59%** by the candidate. Marginal under probabilities were **14.85% / 29.98%** predicted versus **18.11% / 32.54%** observed for the first and second players. The already-low marginals make the lower joint forecast a poor test of true dependence, so this result does not establish that the real correlation is positive or that all negative dependence models fail.

The sample is conditional on a recorded appearance and retrospective roster; it does not establish who was available before kickoff, the actual listed line, settlement or void terms, or source receipt timing. No synchronized Kalshi asks, displayed size, fees, fill or combo quotes were joined. Market log loss, paper ROI, executable edge and parlay EV are therefore unavailable. **No promotion or live wiring.**

## Custody and scoreboard

[Study code](study.py), [results](results.json), and the planned and scored ledger entries preserve the fixed comparison. The [scoped scoreboard entry](SCOREBOARD_ENTRY.md) is also appended to the shared scoreboard; unrelated existing working-tree edits there are not staged. The candidate has no observations in the 70–90% band. No priced 750x+ paper ticket or hit was produced; the gross fair chances before costs are 0.1333% at 750x and 0.1000% at 1000x.

The already-open as-of A1/A3/A4 coefficient preregistration is formally reported: no fit or score was performed, and its original 30-distinct-slate and coverage requirements remain intact. The fwd_dec3 gate was not checked and no sealed outcome was opened. The earlier NHL v3, college clock, and player-line reliability requests have completed reports in R27760, R27761 and alt-line lane R74 respectively; this round did not repeat them.

`OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27775/study.py` reproduces the registered analysis against the current hash-recorded files. Two synthetic tests passed for the copula formula, probability bounds, prior-only player selection and duplicate exclusion. No live database, real-bet data, placement code or protected process was touched. Free disk was approximately **4 GiB**, below the 25 GB trigger; this round created no bulky derived files to compress and did not delete or alter others' files. This is an operational constraint, not a claim to have freed space.
