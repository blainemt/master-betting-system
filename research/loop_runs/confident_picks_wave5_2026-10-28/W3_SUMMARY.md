# Worker 3 — Offline live-snipe pipeline

Implemented `research/live_snipe/dry_run.py`: load local fixture → scan observations → existing rule-based selection → mock rescan → `freshness.check` → local accept stub audit event. There is no network client or injectable accept callback. `accepted` is always false; only a passing fixture sets `would_accept=true`.

Selection must retain every exact planned ticker; rejected legs cannot silently produce a different ticket. Duplicate/missing planned scan legs and invalid amounts abort. Fixture timestamps are preserved, never refreshed on load. The stub records tickers, market, RFQ, checked price, and amount. Inputs are not mutated.

## Run

```sh
python3 -m research.live_snipe.dry_run --demo
python3 -m research.live_snipe.dry_run --fixture /path/to/fixture.json
```

Fixture fields: `plan` (`legs`, `market`, `rfq`, `yes_price`, `amount`), `scan_rows`, `fresh_rows`, `quote`, `quote_fetched_at`, `now`. Timestamps are Unix seconds. `demo_fixture()` supplies a complete synthetic example. CLI exit status is 0 for would-accept and 2 for rejected verdicts. Offline fixture `now` is the observation/replay clock, not evidence of current market freshness.

## Validation

`python3 -m pytest -q tests/test_live_snipe_dry_run.py tests/test_freshness.py tests/test_live_state.py tests/test_live_v2.py`

**45 passed.** New tests cover scan age 61 seconds, ask movement above tolerance, `est_stale`, rule rejection after rescan, happy-path exact stub record, selection rejection, missing rescan, fixture loading, and input immutability. Socket creation is forbidden in every new test. CLI demo also completed successfully. Existing v2 coverage includes the 2026-10-21 artifact selector replay; no new artifact files were modified.

No accept/order endpoints were called. No real orders. No push.

**not authorized to snipe without Blaine's explicit yes on exact legs/price/amount**
