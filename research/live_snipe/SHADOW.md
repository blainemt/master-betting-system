# Read-only shadow board

Run one public-data scan (no RFQs, authentication, orders, or scheduling):

```
python3 -m research.live_snipe.shadow --input /tmp/scan3.json --espn /tmp/espn_ids.json --output /tmp/shadow_2026-10-28.json
```

Input is a candidate list or `{"cands": [...]}`; ESPN IDs map candidate game strings
to numeric event IDs. Combine props/game-line lists before running if both are needed.
Omit `--espn` to inspect archived observations offline. Use a distinct output filename
per scan/night to retain evidence; reusing a filename replaces that snapshot atomically.

Every observation retains `scan_ts` (state request start, preserved on cache hits),
`quote_ts` (market request start), `model_ts` (model rebuild time), `state`, and
`est_stale`, even when null. Times are Unix seconds UTC. `generated_at` is archive
creation time and never substitutes for source freshness. Source event publication
latency is unknown: request freshness alone cannot prove the upstream feed is current.

`candidates` contains individually admitted, fresh legs; `observations` also retains
rejections and their reasons. All three timestamps must be finite, at most 60 seconds
old, and no more than 5 seconds in the future. Missing evidence is never renewed in
offline mode. Market must explicitly be active/open and model must not be stale.
Candidates are not a jointly approved combo, executable quote, or permission to trade.
`order_ready` and `accepted` are always false. Dry-run fixtures require this evidence
on both scan and rescan rows; nulls are valid archive data but cannot pass dry-run.

## Activation checklist for Blaine

- Review retained shadow nights, rejected rows, source latency limits, and heuristic
  model/calibration limitations; a passing shadow board alone is insufficient.
- Build an exact ticket and rerun all ticket-level correlation, joint probability,
  price, and EV rules. Confirm the stake, maximum loss, and exact legs/sides.
- Obtain Blaine's explicit permission for those exact legs, price, and amount.
  Retain the permission with the ticket; this checklist grants no authorization.
- Before any separately authorized execution, independently rescan every leg and
  refetch the exact open RFQ quote. Recheck freshness, identity, price movement,
  model inputs, market status, and every combo gate; abort on missing evidence.
- Review execution controls separately. This scanner has no execution route and
  no activation flag; do not attach an accept callback or auto-betting loop here.

## Durable nightly history (Wave15 W4)

Replay all locally cached scan nights, without fetching anything:

```bash
python3 -m research.live_snipe.shadow_ledger \
  --replay-dir data/live_snipe \
  --ledger data/live_snipe/shadow/ledger.sqlite3 \
  --report research/live_snipe/shadow/replay.json
```

The SQLite `shadow_runs` table contains immutable JSON payloads keyed by a content
hash. Repeating identical evidence under identical code deduplicates; a changed
observation time, evidence, or rule/estimator fingerprint appends a new version.
`recorded_at` is archive time; `observed_at` is the source scan/rebuild time. Every
admitted leg retains model p, ask, model-minus-ask gap, confirmation flags and all
three source timestamp fields, including nulls. Tickets retain those legs, joint
p, estimated quote and grading when cached final boxes exist. Zero-admission scans
also leave a row with rejection counts. SQLite transactions serialize writers;
there is no trade interface or credentials dependency.

Replay evaluates each exact scan timestamp separately, deduplicating tickers inside
that batch. It never carries observations forward across scans. Stored explicit model probability (model_p, p_model, hit_prob), falling back
to the archived unblended model est, and current model-only and current `parlay_rules.admit`/`combo_reasons` govern admission. Shadow
requires independent explicit `starter is True` and `in_lineup is True`; it does
not copy starter into lineup or use final-box starters as historical confirmation.
The 89/90/15, NBA, blowout and correlation rules remain enforced. Mid is
optional audit data and never substitutes for model confidence or gates admission.

For each batch, propose the best joint-p ticket at each size 2, 3 and 4, exhaustively
inside the top 24 admitted legs (p descending, ask ascending). The payload reports
pool truncation. Joint p is an independent product, not calibrated joint accuracy.
Every proposal passes the full current combo gate, including estimated-price EV.
The shared quote estimate also displays its fee estimate; no executable quote is
requested. Proposal availability is separate from `live_evidence_ready`: archived
missing/stale evidence remains a failure. `order_ready` is always false.

The replay report compares ticker overlap and exact YES-ticket sets with eight
Oct 21 local real-bet journals. Placement timestamps come from entry journals or
`research/model_v2/bets_<night>.json`; final results are read only for reporting.
Older entry schemas are normalized using stored entry probabilities and asks;
missing bid, model, lineup or other entry evidence remains unknown and fails
current rules. This is not an estimator rerun at execution time. Any-scan overlap
cannot establish admission at the placement timestamp. Journals with no placement
evidence are excluded, and these sources need not represent all actual trades.
Repeated scan grades are correlated observations, not independent bets or nights.

Opt in to the small rebuild hook:

```bash
MB_LIVE_SHADOW_LEDGER=1 \
MB_LIVE_SHADOW_LEDGER_PATH=data/live_snipe/shadow/ledger.sqlite3 \
python3 scripts/confident_picks_rebuild.py --date 2026-10-28
```

The hook defaults off, runs only for non-dry rebuilds with admitted legs, and reads
already constructed cached evidence. It reevaluates legs and builds tickets rather
than trusting a reported ticket list. It writes its own SQLite file independently
of master/recorder databases. Its lock wait is bounded at 0.2 seconds; lock/I/O or
serialization failure is recorded by exception type in `shadow_ledger` in the
rebuild report without interrupting report generation. No scheduler is installed.
There is no automatic execution or activation behavior.

Offline checks:

```bash
python3 -m pytest -q tests/test_live_snipe_shadow_ledger.py \
  tests/test_live_snipe_shadow.py tests/test_live_snipe_dry_run.py \
  tests/test_confident_picks_rebuild.py tests/test_parlay_rules.py
```


## Wave16 W4 model probability audit

Schema 2 stores all converted observations, including rejected legs, with explicit
`model_p`, dollar `ask`, optional `mid`, `gap=model_p-ask`, `admitted` and
`admission_reasons`. Admitted legs and every ticket's nested legs carry these same
fields. Missing model probability fails closed. Market-backed v2 conversion is
not used by this ledger. Rebuild model fields are frozen rather than reestimated.
Ticket-level `model_p` is the independent product; ticket `ask` is explicitly an
estimated combo quote, with its own gap and null mid, never an executable price.
The per-leg 89/90/15 thresholds apply to legs, not to that joint estimate.

Wave16 replay report: `research/loop_runs/confident_picks_wave16_2026-10-28/W4_replay.json`.
Local append-only database: `data/live_snipe/shadow/wave16.sqlite3` (not committed).
Use those paths with the replay command above to reproduce. Historical schema 1
rows are retained as historical evidence; schema 2 appends new records.
