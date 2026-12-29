# Frozen R7-05 forward capture

Run on **each edge-loop fire**, before analysis (no crontab changes):

```bash
OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/forward_capture.py
```

The command reads only existing `odds_hist.db`, `master.db` and `snapshots.db`
through SQLite `mode=ro`. It makes no network calls. It captures today's Pacific
slate and future events using already collected same-time Over/Under pairs, then
invokes the existing forward grader against the R7 ledger. Separate grading:

```bash
python3 research/edge_lab/r5_paper.py grade --family r7
```

## Exact family and separation from R5

The existing `r5_paper/PREREG.md` and model freeze **R5-03**, not R7-05.
They remain unchanged; their empty ledger cannot be silently repurposed.
`r7_forward/ledger.jsonl` is the append-only R7 input to the same `grade()`
implementation. No historical entries are imported. Frozen R7 coefficients are
loaded from results commit `cc4536b256ea8c5ff9b99a0d39aee79e3b96a812`,
protocol checked against `4c5d006`; no refit or tuning. R7 was frozen before
this capture. First prospective review: 200 settled selected bets / 100 games;
ROI and incremental LL/Brier lower 95% game-bootstrap CIs must all exceed zero.
Missing current-live forecasts and later closes still block promotion.

Rules: NHL regular games certified by saved official schedules; identity from
saved official skater rosters, never completed boxes. Latest valid quote per book
at capture, quote <= start minus 5 minutes, capture strictly before start.
Original modal strike by book count, distance of mean paired no-vig from .5,
then lower strike; half-integer targets only. Do not remodal after exclusions.
Per retained book and exact timestamp: exclude target name, choose other names'
strikes closest to .5 no-vig (tie lower), require >=4 other players. Require
>=2 retained books. Features: log(line+.5), median log(sum(other line+.5)),
median HHI, median log(other count). Exact frozen scaling/clipping/logit model.
Prices are lower observed median decimals per side (book alphabetical ties),
benchmark median paired multiplicative no-vig. Select only when Under wins the
max-EV comparison (Over wins ties), EV >=3%, absolute probability gap >=3pp.
All eligible forecasts are retained for proper scores, not only selected Unders.
R7 has no extra quote-freshness-to-capture restriction; stale retained quotes are
explicit in receipts. R5's separate five-minute freshness rule is not substituted.

Only research files are written. A short research-only flock serializes appends
and grading; existing JSONL bytes are never rewritten. First event/player capture
wins; reruns do not update price/forecast or duplicate it. Final wall-clock check
under lock rejects games that start while sources are read. Malformed existing
ledger fails closed. Grades/status/review are separate mutable research files.
Conflicting prices within one source/book/time/strike pair abstain. Unpaired,
non-American-price, fantasy/exchange/venue quotes never supply sportsbook prices.
Scheduled outputs, pick lists and real bets are not read as selections or edited.

Initial run 2026-11-01 00:03:49 UTC (Oct31 PT): **12 forecasts, 2 selected
Unders, 0 settled**, pending. No backfill. Oct31/Nov1 source coverage is limited;
missing identity, a second book or exact-time menus causes abstention. Run again
on subsequent fires as local feeds collect more snapshots.
