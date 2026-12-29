# Shared backtest harness

This harness evaluates forecasts and historical research models offline. **No
model from the round-1/2 matrix is approved for real-money use.** A better score
than a simple baseline does not establish a profitable selected edge. Read the
[round-3 report](../overnight_nov3/backtest_round_3/REPORT.md), the
[calibration board](../calibration_board.md) and the latest
[Blaine rules](../self_loop/BLAINE.md) before consuming results.

The earlier rounds left these Python modules untracked. Round 3 preserves the
exact inherited sources in
[`inherited_harness.zip`](../overnight_nov3/backtest_round_3/inherited_harness.zip)
and their SHA-256 hashes in `initial_state.json`, without staging other runs'
files. In a **clean checkout where those modules are absent**, restore the
archive with `python -m zipfile -e <archive-path> .` from the repository root.
Do not overwrite a colleague's working files. The large historical input panels
and earlier run outputs remain local evidence; their hashes are in the round-3
manifest. The archive does not supply missing source panels or fitted models.

## Running an audit

Run from the repository root. The existing environment is
`/tmp/master-betting-backtest-round1-venv/bin/python`; the package versions used
for each inherited fit are recorded in round-3 `matrix_lineage.json`. Set
`OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1`
and use a new output directory for every run. Outputs refuse to overwrite.

```bash
# Unit checks: no training and no venue/network access.
/tmp/master-betting-backtest-round1-venv/bin/python -m unittest \
  research.harness.test_harness research.harness.test_decision

# One historical dataset; diagnostic fixed rungs, not actual venue offers.
# Run through a bounded supervisor on the shared box.
/tmp/master-betting-backtest-round1-venv/bin/python -m research.harness.run_round \
  --python /tmp/master-betting-backtest-round1-venv/bin/python \
  --jobs nba/prop_points --out /tmp/new-bounded-harness-run

# Complete the old selection replay: paths MUST be absolute in this inherited
# version (relative paths trigger its manifest relative_to() exception).
/tmp/master-betting-backtest-round1-venv/bin/python -m research.harness.decision \
  --root /workspace/master-betting/research/overnight_nov3/backtest_round_1/evaluation_v1 \
  --root /workspace/master-betting/research/overnight_nov3/backtest_round_2/completion_v2 \
  --root /workspace/master-betting/research/overnight_nov3/backtest_round_2/props_completion_v3 \
  --forecasts /workspace/master-betting/research/overnight_nov3/backtest_round_1/evaluation_v1/production_production/production_forecasts.parquet \
  --out /tmp/new-historical-selection-audit

# Preferred retained-forecast selection audit: includes void/pending forecasts.
# Snapshot is historical; rerunning later can change grades and source hashes.
/tmp/master-betting-backtest-round1-venv/bin/python \
  -m research.overnight_nov3.backtest_round_3.bounded_job \
  --log /tmp/new-cohort.log --record /tmp/new-cohort-resource.json \
  /tmp/master-betting-backtest-round1-venv/bin/python \
  -m research.overnight_nov3.backtest_round_3.cohort_audit \
  --out /tmp/new-retained-forecast-audit
```

To reproduce the authoritative round-3 population without rereading either
database, add `--snapshot
research/overnight_nov3/backtest_round_3/cohort_v3/forecast_snapshot.parquet` and
`--quote-snapshot
research/overnight_nov3/backtest_round_3/cohort_v3/quote_snapshot` to the cohort
command, with a new output directory. Each frozen event query is hashed before
use. Endpoints 0 and 1 stay in the census; they do not become certified
certainties. The preliminary `cohort_v1` excluded zeros, `cohort_v2` corrected
that, and `cohort_v3` additionally freezes source quotes. The protocol records
this amendment; v3 is the primary result.

Check `free -m` first. Start only with at least 2 GiB available. One substantial
child and one numerical thread; stop at 1,200 MiB RSS. `run_round.py` supervises
training; round-3 `bounded_job.py` supervises another offline command. Do not
rerun the whole matrix just to generate a summary. Round 3 reused all 39 completed
datasets. Some old NCAAB jobs approached 1.5 GiB; do not repeat those old wide
adapters without the newer compact representation and watchdog.

## Evidence contract and leakage boundary

`core.audit(frame, features)` requires these fields for **binary scoring**:

| Field | Meaning |
|---|---|
| `row_id` | Unique issuance/contract identity; duplicates fail |
| `sport`, `event_id`, `market`, `side`, `line` | Exact event and contract semantics |
| `captured_at`, `start_at` | Forecast issuance strictly before event start |
| `label_end`, `label_known_at` | Event end and outcome publication time |
| `y` | Verified binary settlement; pushes/voids/unknowns handled separately |
| `evidence` | `observed_audited` only after independent lineage verification |
| Predictor values and availability fields | Point-in-time, separately declared |

Declare each predictor as `Feature(name, source, available_at, transform,
market_input=False)`. Its availability must strictly precede capture, except
contract strike metadata can be known at capture. A shared availability field
must be the maximum availability of **all** underlying inputs. Postgame
minutes, realized scores, later injury reports, closing odds and finalized
ratings cannot enter predictors. Historical outcomes must be explicitly lagged.
Pure models reject market predictors; mark and evaluate blended models
separately.

Passing timestamp arithmetic does not establish that the source was actually
ingested at that time. The historical adapters use two-day publication proxies,
synthetic capture/start times and fixed diagnostic strikes. Props condition on
players present in retained box scores. They are not candidate availability
panels. `require_live=True` rejects reconstructed evidence, but merely changing
an evidence string cannot supply the missing audit.

**Retain the full decision denominator before binary scoring.** The legacy
`production.frozen_forecasts()` query selects only `y IN (0,1)`. It supplies a
scoring cohort, not the full pre-decision candidate universe. Do not use that
query to decide which legs would have been selected. The round-3 audit snapshots
all retained forecasts first, selects from pre-decision fields only, then joins
labels. Void/pending choices are never replaced with another player or a later
issuance. A void is not proof of a DNP. Even this snapshot cannot recover
candidates the original application never logged.

## Splitting, fitting and model comparisons

`core.date_splits` expands historical training and keeps whole physical events
in one partition. Earlier observed dates split 60% train, 15% calibration,
12.5% conformal, 12.5% model selection, followed by the outer annual test. Every
boundary purges unpublished labels and uses a two-day embargo for NBA/NHL/CBB
or seven days for NFL/CFB. A small partition fails; no random-split fallback.
The folds begin July 2024, July 2025 and July 2026, ending November 5, 2026.
NBA game lines lack enough earlier dates for the first fold; this is disclosed.

`train.py` uses a constant, a lagged normal-distribution baseline, logistic
regression, XGBoost, LightGBM and CatBoost, plus isotonic, Platt and beta wrappers.
Fit only on the training window (maximum 80,000 deterministically sampled rows),
fit calibration only on the next window, choose the family on the selection
window, and keep that family frozen during the outer test. `p_selected` is the
pre-test choice. Never substitute the family with the best outer-test score.
SHAP values use the fitted tree libraries' native TreeSHAP implementations on
at most 256 selection-window rows. Logistic coefficients are separate. See
round-3 `matrix_importance.json` for the inherited explanations.

The simple `prior_normal` comparator is **not the current production model**.
The inherited runs lack serialized estimator hashes and an audited current
serving fit/candidate replay. `incumbents.py` audits retained production artifact
metadata and archives, and marks missing lineage; it does not establish a valid
matched challenger-versus-current comparison. Old outer tests are now development
evidence, even if the original training split respected time.

## Scores and calibration

Use Brier, log loss and reliability by sport × market × side × probability
bucket. `core.reliability` counts at most one contract per physical game inside
each bucket and supplies Wilson lower bounds and a date-block calibration-gap
interval. `decision.tail_summary` instead evaluates the fixed rule's chosen leg
per game, with simultaneous Wilson screening across reported historical
strategies/thresholds. Rungs, repeated issuances and overlapping tickets are
dependent observations; do not sum them into a certification N.

**Legacy `certified=true` flags are not operational certificates.** Round 38
reproduces a failure in the archived `core.reliability`: 200 wins on only two
dates pass its Wilson and percentile-bootstrap gates. If games within each
date share one 90%-likely result, this falsely supports a 95% label with
probability 81%. A degenerate bootstrap of two winning dates does not measure
the uncertainty about unseen dates. An `observed_audited` string also cannot
authenticate provenance. The inherited core remains unchanged for replay.

Use [`finite_sample.tail_support`](finite_sample.py) as a conservative
**research companion**, supplying the full fixed selected cohort before any
binary filtering, one choice per physical game, and predeclared block IDs.
It retains nonbinary states and withholds the full-cohort bound until every
row is binary. Its row-weighted Hoeffding bound allows arbitrary dependence
within a block and accounts for unequal block sizes and the total predeclared
check family. Replicating games within a date cannot improve its precision.
Run `python3 -B -m unittest research.harness.test_finite_sample` for exact tests.

The bound requires an outcome-independent fixed design and independent
blocks; dates alone do not prove independence. It estimates support for the
fixed cohort's expected hit fraction, not each leg's probability. All outputs
keep `certified=false` and `statistical_validity_established=false`, including
numerical passes. The [round-38 protocol](../overnight_nov3/backtest_round_38/PROTOCOL.md)
states the assumptions and the [report](../overnight_nov3/backtest_round_38/REPORT.md)
records the synthetic comparison and unchanged selected-panel audit. This
companion grants no deployment permission and changes no serving gate.

The round-3 cohort audit reports full selections, binary resolutions,
void/pending/DNP/unknown/invalid-grade counts, and two explicitly labeled loss
sensitivities. Its intervals are descriptive because it reports many related
strategies; it grants no certificates. Selected edge cohorts need their own
calibration: a broad 90% bucket does not transfer automatically to legs selected
because their price looks too low.

`EventConformal` uses maximum nonconformity per event, evaluated on the next
window. It can produce prediction sets under an exchangeability assumption.
It does not certify a conditional 97% leg, and time drift can break its marginal
coverage. A near-empty set of singleton YES decisions is not a profitable model.

## Prices, settlement, CLV and joint tickets

`finance.py` is arithmetic only. No clients, orders, RFQs or writable databases.
Kalshi evaluation requires the identical recorded event/player/market/strike,
unambiguous ticker, correct N+ threshold semantics, fresh pre-issuance side ask
and recorded displayed size. For NO, an exact complementary YES-bid level can
supply its recorded liquidity; no inferred spread or fill. Missing quotes mean
abstention. The M=1 taker-fee scenario is inherited and **not verified historical
series-specific execution**. Displayed liquidity is not a fill. Do not interpret
scenario returns as realized or certified profit.

CLV is the final valid prestart midpoint within 30 minutes of start, for the
same ticker, minus the earlier side ask. Report its coverage and date-block
interval, including when a selected leg later voids. It is a diagnostic relative
to a market midpoint, not a venue settlement result.

Dabble needs the saved slip's gross payout table, stake, and a saved adjusted
table after voids. Never invent a 16-leg payout or infer a refund from a model
outcome. `production.paper_tickets` grades exact logged tickets where their joins
and settlement metadata suffice. Kalshi combo returns need real captured combo
prices and fees; multiplying marginal asks is insufficient. No independence
product supplies an honest ticket probability. Joint game simulation and newly
frozen selected-leg evidence remain required. Latest Blaine rules require
100x+ Kalshi tickets; the older blueprint's 30–50x examples are superseded.

## Promotion and handoff

`core.promotion_gate` requires point-in-time lineage, a prospectively frozen
decision rule, a paired out-of-sample log-loss improvement over the exact
incumbent, selected-tail certification, positive net-return and positive CLV
lower confidence bounds. Missing evidence fails closed. Do not relax these gates
to fill a ticket or a Dabble 16.

For another stream, emit a compact handoff containing candidate/selected source
hashes, exact model and fit hashes, calibration version, policy/checkpoint,
pre-decision availability, native venue contract and settlement rules, captured
quote/size/fees, label provenance, all nonbinary counts and an explicit admission
decision. Reconstructed fixed rungs, earlier sportsbook lines and actual venue
offers must remain distinct. The round-3 `HANDOFF.json` is an excluded research
handoff; it does not activate the shared registry or alter any builder.
