# BUG-022: exp221 settle_public 400-GET cap and scalar re-fetch (Bugs, Dec 9 2026 ~3:05 PM PT)

Frozen files NOT edited (hash locks verified unchanged): exp221_forward.py bcd4b651..., exp223_twins.py, exp223_idea292b.py,
exp224_tworegime.py, exp224_v293c.py, exp225_drift_dose.py, exp237_backfill.py.

## Root cause
`exp221_forward.settle_public(tickers, res, cp, max_get=400)` (line 88):
- `if n >= max_get: break` stops after 400 successful public GETs; the return value is the GET count, so the caller cannot tell
  whether anything was skipped.
- It caches only `status in (finalized, settled) and result in (yes, no)`. A finalized `scalar` (Kalshi void) is never cached,
  so every run re-GETs it.
- `except Exception: continue` swallows fetch errors.
So a ticker missing from `res` can be: scalar void, not finalized, fetch error, or never fetched (cap). Callers that map
`y is None` to one label mix these: `exp237_backfill.py:120` -> `drop['void_scalar_or_unfinalized']`.

Default-cap callers: exp221_forward.py:119 (idea290), :169 (idea292); exp223_idea292b.py:47; exp223_twins.py:174;
exp224_tworegime.py:193; exp224_v293c.py:79 (not in the original list); exp225_drift_dose.py:139 (settle()), used by
exp237_backfill.py and exp233_placed_veto.py.

## Reproduction (offline, shared caches; public GETs only to classify the leftovers: 63 GETs total)
`python3 research/bugs/settle_status.py audit` rebuilds each default-cap caller's need list from local files (3:01 PM PT):

| caller | need now | over 400 |
|---|---|---|
| exp221 idea290 | 86 | 0 |
| exp221 idea292 | 41 | 0 |
| exp223 idea292b | 41 | 0 |
| exp223 twins | 0 (frozen file empty) | 0 |
| exp224 tworegime | 146 | 0 |
| exp224 v293c | 0 (no frozen file) | 0 |
| exp225 forward score | 1 | 0 |

None of the default-cap callers is over the cap right now. Forward risk: the exp221 pool has 792 distinct Dec 9 tickers (38 settled)
plus 848 Dec 10 tickers; exp224 has 636 Dec 9 tickers incl. twins (29 settled) plus 275 Dec 10. The need list counts every
past-tip ticker without a result, including games still in progress, so from this evening the default-cap callers can exceed 400
in one call and silently skip the tail. exp224 puts its own legs first ("so the GET cap never starves them"), so its twins get skipped first.

## Were scored results affected?
- Exp 237 backfill: first score run settled 394 of 3,611 priced legs (cap). Strategy Lab prewarmed and re-ran unchanged:
  3,578 settled, 33 dropped as "void_scalar_or_unfinalized". Bugs checked those 33 with public GETs: **33/33 finalized scalar**.
  The published Exp 237 result is not affected.
- Exp 225 retro (4:08 AM PT): 2,139 window legs, 2,109 settled, public_GET_needed 30. The 30 are all in Forward Tracker
  results as void/scalar, and public GETs confirm **30/30 finalized scalar**. Not affected.
- Forward default-cap callers: all logged NO LOOK / NOT SCOREABLE so far; their need lists are under 400. Not affected yet.

## Scalar re-fetch
Known scalars: 92 in Forward Tracker results.jsonl + 63 verified by Bugs (exp237's 33 and exp225's 30, disjoint, none in FT).
Each default-cap run re-GETs every scalar in its need list, and those GETs count toward the 400. Wasteful, not wrong, as long as
scalars are not written into `res`: callers compute `y = 1.0 if res[tk] == side else 0.0`, so a scalar in `res` would be scored as a miss.

## Fix (new files only)
- `research/bugs/settle_status.py`: `settle_status(tickers, ...)` classifies each ticker as settled_yes / settled_no /
  void_scalar / unfinalized / fetch_error / not_checked_budget. It uses one public GET per unknown ticker (no bulk double-GET),
  has no 400 default, and prints `WARNING: SETTLE CAP HIT ...` if a caller passes the frozen bulk function with a cap.
  yes/no results are appended to the shared pools/results_public_cache.jsonl in the same format. Scalars go to the new
  `research/bugs/settle_status_cache.jsonl` (63 seeded), never into `res` or the shared cache. Known scalars cost no GET.
  CLI: `audit` (offline), `prewarm`, `check TICKER...`.
- Test: tests/test_settle_status_bug022.py (4 pass).
