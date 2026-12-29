# Multi-night LIVE SNIPE calibration

Status: **NOT-READY**. The new nightly archive currently contains **0 nights**.
The legacy `data/live_snipe/scans_2026-10-21.jsonl` contains one historical
night, not imported here: missing quote/model timestamps cannot be reconstructed.
No synthetic test observations count as collected nights.

## Append a night

First produce the existing read-only shadow board (see [SHADOW.md](SHADOW.md)).
Append it offline using the board's original `generated_at` as `--observed-at`;
never use the import time to rejuvenate archived evidence:

```bash
python3 -m research.live_snipe.calibration append \
  --night 2026-10-28 --input /tmp/shadow_2026-10-28.json \
  --observed-at ORIGINAL_GENERATED_AT_UNIX_SECONDS \
  --source /tmp/shadow_2026-10-28.json
python3 -m research.live_snipe.calibration report
```

Replace the timestamp placeholder with the actual numeric value. `--night` is
an explicit local calendar date; all timestamps are Unix seconds UTC. Raw lists
and `{"cands": [...]}` also work. Each scan becomes a content-addressed immutable
JSON snapshot in `research/live_snipe/shadow_nights/YYYY-MM-DD/`. Different scans
on the same night accumulate; identical imports are idempotent. To use another
archive, put `--root /path/to/archive` before the subcommand.

Each observation has a stable ID, original scan/quote/model times (including
missing nulls), admission decision, rejection reasons, and the original candidate
fields. Admission is recomputed at the supplied original observation time. It
means an individual leg passed the shadow gates at that time, not that it is
fresh now or that a combo is approved. Both admitted and rejected rows remain.
`accepted` and `order_ready` are forced false on snapshots and observations.

## Attach later grades

Use the observation ID from the archived snapshot and verify the exact market,
strike, side, and final settlement. Supply a traceable source (settlement URL or
retained final-result file), not a provisional score. `win`/`loss` refer to the
observed side; `void` is excluded from scoring.

```bash
python3 -m research.live_snipe.calibration grade \
  --observation-id 'SNAPSHOT_HASH:ROW_INDEX' --outcome win \
  --source 'FINAL_SETTLEMENT_SOURCE' --graded-at SETTLEMENT_UNIX_SECONDS
```

Grades are separate immutable records, never edits to scan evidence. Unknown IDs
and conflicting regrades fail; adjudicate corrections separately rather than
silently rewriting a result. Missing grades stay pending. Existing `grade.py`
remains the legacy NBA analysis tool; this archive does not call its network code
or infer settlement from its historical hardcoded event map.

The report splits admitted/rejected observations, graded/pending counts and Brier
scores for non-void rows with an explicit live-model `p_model`. Other estimates
are retained but not silently treated as calibrated probabilities. Repeated scans
of one market are correlated, so counts/Brier are descriptive, not independent
sample evidence. Unique market counts are reported; further analysis must group
by event/night and assess both selection bias and rejection behavior.

## Evidence and activation checklist

- Collect genuinely fresh observations over multiple distinct nights, including
  admissions, rejections, feed failures, and late-game regimes. Retain source
  latency limits: fresh request times cannot prove fresh upstream publications.
- Complete traceable grades and review calibration by probability band, market
  type, event/night, observed side and admission group. Compare against market
  baselines; quantify uncertainty and correlated/repeated observations.
- Agree on minimum nights, independent settled markets, coverage, calibration
  tolerance, and out-of-sample validation **before** declaring evidence adequate.
  No numerical thresholds or approval currently exist. Supply a reviewed policy
  as described below; no nightly count alone promotes readiness.
- Recheck the exact ticket's joint probability, correlation, price, EV, stake and
  maximum loss. Obtain **Blaine's explicit yes on exact legs/price/amount**.
- Any separately authorized execution needs an independent fresh-state and exact
  quote review plus separate execution controls. Analytical readiness never
  implies permission. This module has no RFQ, accept, order or activation path;
  `accepted` and `order_ready` always remain false.

## Reviewed readiness policy and nights remaining

`report --policy /path/to/reviewed_policy.json` evaluates a policy containing
`min_nights` (positive integer), `min_settled_markets` (positive integer),
`max_brier` (finite 0–1), and `review_source` (traceable review record).
Agree and retain this policy before collecting evaluation evidence. There is no
approved default policy; without one the report remains NOT-READY and
`nights_remaining` / `markets_remaining` are null (unknown), not zero.

READY means analytical shadow evidence meets that supplied policy only. It is
never execution readiness. The report prints the policy and review source for
verification; the software cannot authenticate a review or its timing. Reviewers
must assess regime coverage, event correlation, market baselines, uncertainty,
and out-of-sample validity in that review record.

For readiness, only the earliest admitted observation per exact ticker counts.
It must have an explicit live-model probability and a non-void grade. Repeated
scans, rejected rows, pending results and voids cannot inflate settled market or
qualifying night counts. `nights_remaining` is the remaining distinct qualifying
nights; raw archive nights can include empty or rejected-only nights. Brier is
computed on these fixed market units. Distinct tickers can still be correlated.

## Offline final-settlement hook

Save authoritative settlement records as a JSON list, each with exact `ticker`,
`status: "final"`, `yes_outcome: "win" | "loss" | "void"`, `source`, and numeric
`graded_at` Unix seconds. Then run:

```bash
python3 -m research.live_snipe.calibration grade-finals --input /path/to/finals.json
```

The hook grades both admitted and rejected observations. It reverses win/loss
for explicit NO observations, preserves voids, skips missing/unknown sides and
nonfinal markets, and leaves absent finals pending. Exact ticker settlement is
required; a final game score alone does not establish contract settlement rules.
Identical retries are safe; conflicting settlements fail against immutable grades.
No network request, historical ESPN mapping, scheduling or execution is invoked.

Current archive: 0 collected nights, no approved policy, so nights remaining is
unknown until thresholds are reviewed. Blaine's explicit yes on the exact legs,
price and amount remains required even after analytical READY. All snapshots,
grades and reports keep `accepted=false` and `order_ready=false`.
