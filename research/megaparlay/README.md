This is the megaparlay research workstream. It enumerates public Kalshi sports
markets, scores supported native strikes, audits calibration and constructs
paper drafts. The default certificate registry is empty. No current model is
approved for real tickets by this package.

Read [the round 4 report](../overnight_nov3/megaparlay_round_4/REPORT.md) for the
linked recipe receipt, pending paired evaluation and current limits. The
[round 3 report](../overnight_nov3/megaparlay_round_3/REPORT.md) covers the earlier
evidence and grading handoff. Round 3 recovered the explicit 185-file
round 2 manifest in local commit `f7fcdb6`; round 2 had stopped before its commit.

Every output directory must be new. Writes are restricted to this package,
the four megaparlay round folders and `research/live_snipe/nov5`. Source databases
are read only. Public API access is restricted to GETs; there is no order, RFQ,
account or service-control client. Do not run any placement script as a test.

Use `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1` for Python
commands. `measure.py SCRIPT.py ...` also sets thread limits and reports peak
RSS. The round 2 scoring run peaked at 998.5 MiB. Broad discovery can take hours;
reuse a completed capture when it answers the question.

The useful entry points are:

- `capture.py`: paginated series/events/native-market inventory, ESPN schedules
  and injuries; a timestamped snapshot with explicit unsupported/undated cases.
- `score.py`: native-strike probabilities from existing independent model
  adapters. Prices remain separate. Scored does not mean certified.
- `calibrate.py`, `pmf_audit.py`, `selected_tail.py`: chronological diagnostics;
  neither mixed historical versions nor synthetic rungs authorize deployment.
- `build.py`: registry-bound certificates, fresh quotes, exact model and selected
  policy scope, one physical game per ticket, overlapping CORE/BIG pairs and
  blocked outputs when infeasible. Targets are 100x, 100x, 250x and 500x under
  the 70% retention scenario. Stake caps are metadata only: $2/bet, $20/day,
  with zero proposed stakes. Raw products are never an honest hit-chance claim.
- `prepare.py`: refresh only scored contracts, retain rejected risk-classifier
  output as a prop-only diagnostic, then run the same builder.
- `replay.py`: separate historical decision packets and exact scalar settlements;
  `--settlement-cache` permits an offline replay.
- `offered_selection.py`: same-clock selection diagnostics on the props stream's
  earlier-date OOF forecasts and quoted Kalshi/Dabble captures. It rejects
  execution backfills and changed incumbent probabilities. Dabble receives no
  invented single-leg price. This experiment does not switch the active model.
- `forward.py`: seal two outcome-blind, zero-stake selection policies using a
  refreshed review. It produces a forecast ledger, not an execution document.
- `grade_forward.py`: lock a ledger before its first game, then append grading
  runs from exact native settlements. Pending, missing and fractional values
  remain separate; no PnL or CLV is inferred. See the round 3 reproduction file.
- `selection_stress.py`: 100,000 hypothetical parameter/outcome draws per cell,
  using the selected archive as a reference. Whole-date and Wilson sensitivities
  are retained. This does not estimate an actual offered ticket's probability.
- `forward_recipe.py`: recover exact recipe/artifact bindings for the unchanged
  Nov 5 panel in a later hash-linked receipt. CBB replays saved feature panels;
  NBA/NFL replay the original saved means through their residual CDF. Missing
  original input/publication timestamps remain missing. This is not a new seal,
  model promotion or complete raw-history replay.
- `compare_forward.py`: grade the predeclared same-contract raw versus calibrated
  comparison and the two overlapping selection policies. Recipe/ledger/evaluator
  hashes must match. Interim quote movement remains separate from CLV. CBB's
  already calibrated `raw_p` is excluded as an uncalibrated challenger. See the
  [round 4 commands](../overnight_nov3/megaparlay_round_4/REPRODUCE.md).

Certificate metadata must name `out_of_time_selected_legs`, the exact selection
and eligibility policy constants in `build.py`, Kalshi and its combo collection.
Both evaluation windows need at least 100 physical games and 20 dates, plus
Wilson and date-cluster lower bounds above the required floor. Twenty dates is
an administrative coverage minimum, not proof of calibration. Model versions
must be present. Moneylines require explicit `moneyline_no_numeric_strike`
scope; numeric markets retain their strike bounds. These checks validate
registry declarations; an independent evidence audit and promotion decision
remain necessary before adding anything to the empty registry.

Metrics keep raw-model and selected-test hit-rate products as separate
independence scenarios. `honest_hit_probability` is null until joint-ticket
calibration exists. Evidence counts by leg can overlap and must not be added.
The builder cannot change the fixed 85% admission floor through `--min-p`;
changing that selection rule requires separate evidence.

Run the offline checks with:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
  python3 -m unittest discover -s research/megaparlay -p 'test_*.py' -v
```

The retained team-score adapter enumerates historical residual pairs. It does
not provide the blueprint's 100,000-draw parameter-uncertainty joint simulation.
Repeating those residuals would not supply additional independent evidence.
The separate synthetic stress study uses 100,000 trials per scenario and is
never treated as observed calibration, CLV or betting ROI.
