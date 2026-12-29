# Round 2 — the evidence bridge failed its prospective timing test

**Decision: no promotion. Expected trading edge remains unidentified.** The registered capture-bridge experiment was executed through its future readout in this session. It acquired useful entry evidence, but failed inventory completeness, fee handling and repeatability. **Zero five-minute readouts qualify.** No model, builder, allocation, daemon or recorder change is enabled. Task spend: **$0**. This was a prospective acquisition experiment; it did not establish settlement ROI, a profitable betting system, or a 90%+ parlay hit rate.

**Blaine's critique.** I read [BLAINE.md](../BLAINE.md), the [new-player report](../../codex_fix_newplayers_2026-11-02/REPORT.md), the [Kalshi-system report](../../codex_kalshi_system_2026-11-02/REPORT.md), and every previous self-loop report: [round 1](../round_1/REPORT.md). The all-sports directory has no `REPORT.md`; its generator writes the repository-root [all-sports report](../../../REPORT.md), which I read along with its calibration material. [source_manifest.json](source_manifest.json) records those sources.

We still have an ambition, rather than a demonstrated income system. Forty independent 95% legs cash together only **12.85%** of the time; 90% ticket survival requires about **99.737% per leg** under independence. Without an independence assumption, a sufficient union-bound failure budget is a total marginal failure probability no greater than 10%—about 0.25% per leg for forty equal-risk legs. Neither calculation estimates our actual joint probability. A true 90%-likely 250× ticket would imply **22,400% expected ROI before costs**. We need direct joint-price and outcome evidence for such an extraordinary claim.

- The rookie repair improved some broad scores while regressing on Kalshi and assists. Six current-season games does not mean veterans lack prior seasons. Actual newcomer talent translation, role changes, participation and minutes uncertainty remain weak; we should retain the stronger incumbent until a relevant comparison passes.
- NHL/NFL challengers beat simple baselines but lost the stronger saved-model comparisons. CFB has weak timestamped price/participation evidence. Broad fixed-line calibration does not establish an edge on quoted, selected players or game-line tails.
- High hit rates, cheap model tails and near misses have not paid for prices and fees. The 5pp haircut is not a confidence bound. Round 1's selected totals and the prior cheap-tail selector warn that selecting apparent edge can select model error. We need original forecasts and rejected opportunities, not another winner-only audit.
- Game lines are still a priority, including team totals. They should enter a parlay only after price-specific calibration and execution evidence. Live blowout pace, starter minutes, teammate absences, confirmed goalies and early-clinch timing need separate chronological tests.
- Shared failure causes can defeat a wheel across many player names. Same-game joint tails, portfolio net profit and probability that any ticket cashes require different measurements. Product-of-ask multipliers and maker touches cannot replace exact RFQs, fees, fills and adverse-selection evidence.
- The most immediate weakness is evidence integrity. Round 1 lacked fresh quotes at its fixed decision. This round now shows that recording a forecast and launching a request does not ensure a timely usable response. Operational reliability must precede capital scaling.

**Unconventional hypotheses to pursue.** These are unproved; this round tested only acquisition feasibility.

1. **Capture-clock alpha:** apparent model/news edge may come from mismatched quote and forecast clocks. Preserve request start/end, cache headers and contemporaneous full books, then test whether the edge survives exact-time alignment.
2. **Missing liquidity as information:** apparently strongest model edges may disproportionately lack usable depth. Compare failures and unavailable books with retained contracts; never remove unavailable opportunities from the capacity denominator.
3. **Failure-cause portfolios:** spread exposure across minutes, pace, goalie and common-news shocks rather than names. Test joint failures under those shocks before optimizing a wheel.
4. **Early-clinch pricing:** early resolution may improve turnaround while adding no expected return because the line already costs too much. Measure timing and fee-inclusive value together.
5. **RFQ refusal signals:** rejection/markup may reveal common risk absent from constituent asks. Retain refused and unfilled requests when a separately authorized quoting study is run.

**Why this experiment.** Round 1 explicitly identified fixture-based capture as the next bottleneck. Another backtest on its already-exposed outcomes would not create the missing observations. I therefore registered an engineering pilot with a genuinely future outcome, obtainable within this session. Its narrower claim was explicit before collection: exact contracts should be reacquired five minutes later with complete identity, rules, fee, original own forecast and displayed depth. Full-game outcomes, true prestart closes and ten future slates were never claimed as completed by this pilot.

[PROMPT.md](PROMPT.md) was committed as **db19305** at **23:08:24 UTC November 3**. The official schedule requests began at **23:59:47 UTC**. Entry fixtures, forecasts, exact probe tickers, code, inputs and raw responses were sealed in **2fec618**, committed **00:00:33 UTC November 4**. The earliest future target was **00:05:16 UTC**. These are all November 3 Pacific. [entry_lock.json](entry_lock.json), [follow_lock.json](follow_lock.json) and [verification.json](verification.json) preserve the separation. Follow-up observations were not available at registration or entry sealing. No target settlement outcomes were read or used.

**Entry result.** All four official schedule requests succeeded: NBA zero fixtures, NFL zero, NHL eleven and FBS CFB two. At cohort freeze, **23:59:48 UTC / 3:59:48 PM PT**, eight NHL games and one CFB game were less than thirty minutes from start and were excluded by the registered rule. The denominator is the remaining **four fixtures: three NHL and one CFB**, with all **16 fixture × market-family slots** retained. This is a late-day pilot, not full-slate coverage.

The bridge queried all sixteen documented game-line series, chose one verified central-price contract per available fixture/family without using model edge, and captured fifteen native contracts. It issued fifteen original, prior-only G01 research forecasts using the frozen round-1 coefficients and score history. No fitting or market blending occurred. Team-total projections use frozen individual-score residual variances and are explicitly an unvalidated extension. All forecasts remain unvalidated for betting.

| Entry evidence | Result |
|---|---:|
| Fixtures with at least one complete slot | **4/4, 100%** |
| Complete fixture/family slots | **10/16, 62.5%** |
| Exact contract orderbooks acquired | **15/15 probes** |
| Passive ladder source: fresh paired-quote fixtures | **3/4, 75%** |
| Passive ladder source: fresh paired-quote slots | **6/16, 37.5%** |
| Summary/book ask differences | **0/30 complementary side observations** |

The 4/4 descriptive Wilson interval is **51.0%–100%**; ten successful slots out of sixteen gives **38.6%–81.5%**. These small, correlated observations cannot establish durable 95% reliability. The passive comparison covers the registered ladder source only, not every recorder store or exchange-wide availability. Its missing original G01 issuance/full-book/series-fee evidence is partly a schema difference; calling that baseline zero evidence-complete coverage does not prove alpha or general recorder superiority.

Nine NHL spread/total/team-total slots and one CFB team-total slot were complete. All three NHL moneylines, the CFB moneyline and the CFB spread failed the registered fee parser. Their captured series explicitly return `quadratic_with_maker_fees`; the parser recognizes only `quadratic`. This is **our adapter limitation**, not unknown exchange fees or a lack of liquidity. The subsequently consulted [official schema](https://docs.kalshi.com/openapi.yaml) describes the former as using the general taker schedule plus maker fees; its captured body/hash are retained here. The [fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf) supports the coefficient and centicent debit rounding used for supported types. I did not broaden the parser and relabel those original failures as successes.

The CFB total slot has no probe because discovery's second page timed out, leaving that series inventory truncated. **This does not establish that a Buffalo/Miami total was unavailable.** No retry or alternate rung rescued the original trial. Also, the documentation's `external-api` host returned 403 during schema inspection; the repository's established public `api.elections` endpoint returned unauthenticated data. Both inspection receipts remain. An inspection JSON-decoding failure stopped that initial inspection script; the registered entry capture was a separate, sealed run.

**Prospective result: failed.** Each exact probe's target was its own entry orderbook receipt plus 300 seconds, with a maximum additional 120 seconds for the readout. The first four metadata requests started at the target and succeeded in about 0.4 seconds. Their following orderbook requests then occupied all four workers for approximately **234 seconds**, terminating with connection-aborted errors despite `requests.get(timeout=20)`. Remaining probes queued behind them and began late. The records establish transport stalls and worker contention; they do not identify an exchange-wide outage or explain why the runtime exceeded its requested timeout.

Every orderbook completion/failure receipt arrived **234.89–237.02 seconds after its target**, outside the registered window. Four have no orderbook response body. Thus:

| Registered repeatability outcome | Result |
|---|---:|
| Timely complete repeats among entry-complete slots | **0/10** |
| Timely complete repeats among all exact probes | **0/15** |
| Probes whose metadata request began within the window | **4/15** |
| Follow-up orderbook transport failures | **4/15** |
| Valid five-minute markout observations | **0** |

The other eleven later books are retained, but do not become five-minute observations. [markouts.json](markouts.json) is correctly empty. No delayed prices were substituted, averaged into the primary result or used to estimate settlement profit. The report does not claim that the collector missed every launch: the first four launched on time, then blocked.

Across the registered collection there were **84 public GET attempts: 79 HTTP 200 responses, one discovery timeout, four follow-up connection errors**. No orders, RFQs, accepts or account requests were made. The original model/code/entry and future-result locks match; verification reproduces all fifteen entry books and forecasts. Those integrity checks pass while the operational timing criterion fails. [metrics.json](metrics.json) records the failed inventory, family-coverage, repeatability and temporal gates separately.

**Honest edge estimate and promotion.** Expected settlement ROI is **not estimable from this experiment**. There are no settled policy decisions and no valid registered five-minute markouts. Actual task cashflow is zero because no money was staked; that is not an estimate of zero expected edge. No positive single-contract segment, maker strategy, game/prop mixture, portfolio or ≥250× combo is certified. [promotion.json](promotion.json) disables all promotion. The useful result is a retained research prototype and a concrete falsification of its readiness, not a production change.

**Next step.** Register a new capture trial after correcting the documented fee-type handling and making deadlines enforceable at the worker/process level. A stalled book request must expire within its wall-clock budget and must not delay unrelated fixture targets; `requests`' timeout parameter was not sufficient evidence of that here. Preserve timeouts/abstentions in the denominator and add bounded pagination recovery with explicit inventory completeness. Validate deadline isolation with injected stalled requests before taking a new prospective cohort. Do not rerun or overwrite this trial.

Then collect **ten consecutive slates** at the original T−45/T−30 entry checkpoints and exact same-contract T−15-to-start closes, targeting ≥95% fixture entry and ≥90% exact close coverage. Only then rerun the unchanged segment admission rule on new settlement outcomes. Financial admission still needs ≥500 settled decisions, ≥200 events, ≥60 dates, positive after-cost ROI/CLV confidence limits, selected-region calibration, original issuance and execution evidence. Combo admission additionally needs exact ≥250× joint pricing and separately validated joint failure probabilities. This session did not complete or claim that future ten-slate or financial study.

**Verification and preservation.** Thirteen focused tests pass, including identity/orientation, aliases, raw-book contra-side depth, fee rounding, prior-only forecasts, stale/started evidence, missing transport bodies, small-sample uncertainty and lock-tamper rejection. Reproduce the completed trial's assessment offline:

```bash
OPENBLAS_NUM_THREADS=1 python3 research/self_loop/round_2/bridge.py verify
OPENBLAS_NUM_THREADS=1 python3 research/self_loop/round_2/analyze.py
OPENBLAS_NUM_THREADS=1 python3 research/self_loop/round_2/verify.py
OPENBLAS_NUM_THREADS=1 python3 -m unittest discover -s research/self_loop/round_2 -p 'test_*.py' -v
```

Do not rerun `entry` or `follow` against this sealed trial: they deliberately refuse overwrites. The only analysis-stage repair handled absent response bodies in independent verification; it did not change sealed acquisition code, forecasts, outcomes or success criteria. Initial workspace/index and protected-file hashes are retained. Among 282 initially protected paths, no file disappeared and no initially present real-bet file changed. Fifteen list paths changed; five new real-bet and five new list files appeared concurrently. These differences were left untouched and excluded from task staging, as recorded in [protected_verification.json](protected_verification.json); the unrelated index was preserved. Task writes are confined to this research directory and local commits; no command controls :8787/recorder, writes real bets or frozen lists, deletes files or pushes.
