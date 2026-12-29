# Round 27804 — historical team-fumble count distribution

## Head-coach review

R27803's teammate tackle-under dependence result was inconclusive and lacked prices. The sequence of exposed-data tests has produced some predictive differences but has not demonstrated an executable edge. Reusing the same observations and weak benchmarks can make small improvements look more consequential than they are. An individual substantive critique of every previous round remains unfinished. This round records six ideas in the [preregistration](PREREG.md) and tests one fixed count equation.

## Result

On **1,088 team-games from 544 NFL games**, the fixed negative-binomial distribution improved both scores for 2+ recorded fumbles against a Poisson with the same prior-only mean. For 3+ fumbles, its Brier score was worse and the log-loss comparison was inconclusive. The preregistered Holm correction covers all four comparisons.

| Fumbles | Metric | Poisson | Negative binomial | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 2+ | Brier | 0.213745 | 0.209873 | −0.003872 | [−0.005484, −0.002243] | 0.00080 |
| 2+ | Log loss | 0.620531 | 0.611981 | −0.008549 | [−0.012032, −0.005059] | 0.00080 |
| 3+ | Brier | 0.086125 | 0.087563 | +0.001437 | [+0.000463, +0.002358] | 0.00560 |
| 3+ | Log loss | 0.318478 | 0.321920 | +0.003442 | [−0.002196, +0.008736] | 0.21256 |

Lower is better; difference means negative binomial minus Poisson. The two 2+ improvements satisfy the fixed criterion. The 3+ Brier comparison survives Holm in the **wrong direction**; the 3+ log-loss difference does not survive. Candidate mean probabilities were **29.13%** for 2+ and **13.79%** for 3+, compared with observed **28.95%** and **9.10%**; the corresponding Poisson means were **30.88%** and **11.11%**. No candidate probability fell in the 70–90% band. Aggregate calibration does not establish calibration by team or price.

Team fumble counts sum valid recorded player fumbles, not fumbles lost, and are not independently certified official totals. Each team-game needed at least 10 valid recorded players. There were 544 team-games in each of the 2024 and 2025 regular seasons and 32 teams. The fixed mean uses up to 16 previous recorded team-games, minimum eight, with no target week in its own history. Earlier weeks of each test season can inform later forecasts. The archive and its seasons have been previously exposed; this is chronological, out-of-fit evaluation of a fixed equation, not a globally blind holdout. Source fields, completeness, statistical corrections and timing were not independently authenticated. The initial filter excluded 5,198 invalid or nonregular-season player rows; no team-game failed the completeness or metadata checks. Exact source hashes and other counts are in [results.json](results.json).

The negative binomial uses fixed size 2; the hypothesis does not measure the idea bank's suggested turnover-volatility mechanism or assess scoring-total tails. The simple Poisson comparator and assumed dispersion limit the practical conclusion. The 5,000-draw bootstrap resamples entire games, preserving both teams; the percentile intervals are unadjusted and do not separately capture repeated teams, shared week shocks, input errors or the wider adaptive research program. There are no matched timestamped Kalshi asks, contract terms, fees, depth or fills, so market log loss, paper ROI and executable value are unavailable. No model is promoted or wired live.

## Custody and checks

The [protocol](PREREG.md) and [planned ledger entry](../../codex_manager/look_ledger/NFL_R27804_TEAM_FUMBLES_LOOK.jsonl) were committed as `18314dca1` before reading the selected outcomes. The [study](study.py) checks committed custody, the family and sample records, and prevents a repeat score; the [scored entry](../../codex_manager/look_ledger/NFL_R27804_TEAM_FUMBLES_SCORED.jsonl) records the result. Three synthetic tests passed for prior-only history, missing and duplicate records, and probability bounds. This team-game set overlaps R27774's team-game season sample and is conservatively recorded as its second look; unindexed earlier work may exist.

The existing A1/A3/A4 as-of coefficient preregistration remains unfit and unscored under its original 30-slate and coverage gates. The fwd_dec3 gate was not checked; no sealed outcomes, live database, real-bet data, placement code or protected process was accessed. The broad regrade was not performed in this single-item round. The shared scoreboard has unrelated existing edits, so a [scoped scoreboard entry](SCOREBOARD_ENTRY.md) records this round without incorporating them into the commit. No priced 750x+ ticket or paper hit was produced; at fair gross odds the pre-cost break-even probabilities are 0.1333% at 750x and 0.1000% at 1000x. Joint probability, fill-adjusted EV and paper ROI remain unavailable. Free disk was approximately 4.7 GiB, below the requested 25 GiB threshold; this round made no bulky derived files to compress and deleted nothing.
