# Round 27899 — halftime margin and second-half goals

## Head-coach review

R27897 connected clock research components but produced no historical score. R27898 had no report when this round began. Repeated status checks, unpriced replays, weak baselines and recycled samples have not demonstrated a market edge. An individual substantive critique of every earlier round remains incomplete. Five future drills and the choice are in the [preregistration](PREREG.md).

## Result

A fixed halftime-margin equation **did not improve** a pooled forecast of whether a match would have at least two second-half goals. The study used 2021–23 for initial history and evaluated 2023–24 and 2024–25 Dutch league matches, forecasting all games on each date before updating from that date. Earlier evaluation dates updated later forecasts. The source had been examined in earlier rounds; this is chronological out-of-fit evaluation, **not an untouched holdout**.

| Metric | Pooled baseline | Margin model | Model − baseline | 95% match-cluster bootstrap CI | Holm-adjusted p |
|---|---:|---:|---:|---:|---:|
| Brier | 0.250992 | 0.251757 | +0.000765 | [−0.000408, +0.001912] | 0.4031 |
| Log loss | 0.695133 | 0.696668 | +0.001535 | [−0.000815, +0.003833] | 0.4031 |

Lower is better. Neither comparison met the preregistered improvement criterion. There were 612 matches across 197 dates, 306 per season; 333 (54.4%) had at least two goals after halftime. The model averaged 50.47% and the baseline 50.58%. The fixed groups contained 491 matches with halftime margin 0–1 and 121 with margin at least 2. No model forecasts were in the 70–90% band. All four source seasons passed the registered schedule and coverage checks. Bootstrap intervals resample complete matches and do not account separately for teams, dates, fitted-history uncertainty, revised source data, or the wider adaptive search. The baseline is a simple pooled historical rate, not a live market.

This is conservatively the second look in the broad soccer second-half 2+ goals / halftime-state family, after R27887; R27881 aborted without scoring. It is the **third and final look on these Dutch 2023–25 match outcomes**, after R27890 and R27891. The [ledger entry](../../codex_manager/look_ledger/SOCCER_R27899_HALFTIME_GAP_SCORED.jsonl) closes this sample; do not rescore a variant or window on it. Prior unindexed looks cannot be ruled out.

## Custody and verification

The protocol, source hashes and planned look were committed as `b2bd2785b` before scoring; the scorer and four passing synthetic tests were committed as `91bb61cae`. Tests cover same-date isolation, the target and margin grouping, scoring and Holm arithmetic, and invalid sample rejection. The scorer checks committed dependencies, archived-source and parser hashes, and identified family/sample history, and refuses to rerun once a result exists. Exact counts, hashes and metrics are in [results.json](results.json). Run tests with `PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/round_27899 -p 'test_study.py' -v`; do not rerun the scored study.

The already-open as-of A1/A3/A4 coefficient preregistration remains formally reported unfit and unscored under its unchanged 30-slate and coverage gates; this does not waive or retire it. No fwd_dec3 gate check, sealed outcomes, live databases, real-bet data, placement code or protected processes were accessed. No bet, order or RFQ was placed.

## Scoreboard and economics

Soccer, second-half total: exposed historical model log loss 0.696668 and Brier 0.251757; no authenticated matched Kalshi ask, fee, fill, market log loss, calibrated 70–90% bucket or paper ROI is available. No 750x+ paper ticket was built or graded, and joint-ticket probability and fill-adjusted EV are unknown. The shared scoreboard already contained unrelated work; the scoped [scoreboard entry](SCOREBOARD_ENTRY.md) records this result. Available disk was about 4.6 GiB, below the 25 GB trigger; this round generated no bulky derived data to compress and deleted nothing.
