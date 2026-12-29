# Addendum: skip pre-window non-dict leg entries when invoking frozen score.py

Date: 2026-12-22 21:20 PT (after 2026-12-18 07:00 PT unseal).
Frozen files untouched (`PREREG.md`, `score.py`, `test_score.py`, `repro_dec1_3.json`, `SHA256.txt`).

## Reason
Running `python3 score.py --official` raised `AttributeError: 'list' object has no attribute 'get'` at `score.py:215` inside `load_slots` before any settlement fetch or look-ledger registration occurred.

Inspection of `data/real_kalshi_combos.jsonl` (1,543 rows, schema only, zero outcomes read) found 6 rows whose `legs` array contains non-dict entries (`list` or `str`), ALL from Nov 29–30, 2026 (outside the [2026-12-04, 2026-12-17] window):
- Lines 164, 165 (2026-11-29): `list` entries
- Lines 181, 182 (2026-11-29): `str` entries
- Lines 189, 190 (2026-11-30): `str` entries

## Fix (zero change to decision rule or population)
`run_official_addendum.py` imports the unmodified frozen `score.py`, wraps `load_slots` solely to skip non-dict elements inside `rec['legs']`, asserts that every skipped non-dict entry belongs to a ticker/ticket dated before 2026-12-04, and then invokes `score.official()` directly. No outcomes, decision rules, or Dec 4–17 tickers are changed.
