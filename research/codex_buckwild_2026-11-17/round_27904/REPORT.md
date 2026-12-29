# Round 27904 — no-huddle and play-volume variation

## Head-coach review

R27903 tested an endpoint that happened almost every time, leaving little room to find a useful signal. The bigger problem persists: unpriced historical predictions and repeated gate checks have not shown an edge at an executable ask. This round chose the idea-bank hypothesis that an offense's prior no-huddle tendency changes the variability of the opponent's defensive workload. The [preregistration](PREREG.md) records five candidate drills and the fixed comparison. Individual substantive critiques of every earlier round remain incomplete.

## Result

**No-huddle rate did not improve the fixed play-volume deviation forecast.** On 896 team-games from 448 historical games in 2024–25, adding the rate to a model of both teams' recent play counts slightly worsened both scores. Lower is better; differences are candidate minus baseline.

| Metric | Baseline | With no-huddle | Difference | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---:|---:|
| Brier | 0.190027 | 0.190246 | +0.000219 | [−0.000263, +0.000760] | 0.756 |
| Log loss | 0.568408 | 0.569091 | +0.000683 | [−0.000724, +0.002307] | 0.756 |

Each season contributed 448 team-games in 224 games. The event rate was 27.01% in 2024 and 23.66% in 2025; candidate forecasts averaged 23.29% and 23.92%. Across weekly fits, the no-huddle logit coefficient ranged from −0.773 to +0.322. That range is not a coefficient confidence interval or evidence of a causal effect. Both score intervals include zero and neither comparison passes the two-metric Holm gate. This is not proof that no-huddle has no effect on any other workload or betting outcome.

The endpoint is whether a team's run/pass count differs by at least ten from the mean of its prior offensive volume and its opponent's prior defensive volume, using the previous three to five same-season games. The candidate adds that offense's smoothed prior no-huddle share; both models also include home status and the two prior-volume inputs. Weekly fits use earlier weeks only, with 2022–23 as initial training and earlier evaluation weeks available for later fits. Source records contain 271 eligible 2022 games and 272 in each later season; no game failed the fixed validity checks. Both teams in each game were kept together in the 5,000-draw bootstrap.

The sample was previously exposed, source revisions and no-huddle receipt times were not authenticated, and run/pass plays with a down are a proxy for defensive snap workload, not official snap counts. The bootstrap does not account for recurring teams, week dependence, fitted-model uncertainty or the wider adaptive search. The dataset and scores are retrospective; the seasons are held out from their own weekly fits, not an untouched prospective test.

There are **no matched native Kalshi asks, fees, depth or fills**. Market log loss, ROI and executable edge are unavailable; no model or ticket rule is promoted. The as-of A1/A3/A4 coefficient protocol remains formally reported unfit and unscored under its unchanged 30-slate, input-coverage and 150-observation gates. Its outcomes were not inspected.

## Custody and verification

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/NFL_R27904_NO_HUDDLE_LOOK.jsonl) were committed as `7b557ce6f` before historical outcome access. The [scorer](study.py) and [synthetic tests](test_study.py) were committed as `6980e5e98` before the one run. Five tests passed for prior-week isolation, season reset, malformed no-huddle labels, Holm adjustment and clustered-score arithmetic. The [result](results.json) gives hashes, sample counts and metrics; the [scored ledger record](../../codex_manager/look_ledger/NFL_R27904_NO_HUDDLE_SCORED.jsonl) records the first identified look for this family and sample. Prior unindexed research cannot be excluded. Do not rerun or tune this look. Test command:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/round_27904 -p test_study.py -v
```

The shared scoreboard has unrelated working-tree edits, so the [round scoreboard entry](SCOREBOARD_ENTRY.md) records this result separately. No 750x+ paper ticket, fill-adjusted joint probability, verified fill or ticket hit was produced. At gross 750x and 1000x, fair break-even is 0.1333% and 0.1000% before costs. No fwd_dec3 gate, sealed forward outcome, live database, real-bet data, placement code or protected process was accessed; no bet, order or RFQ was placed. Disk was below 25 GB free; this round created no bulky derived file to compress and deleted nothing.
