# CLA-264 Python port: desk-check against the jq reference

Written Dec 27 2026, 2:29–2:42 PM PT, as part of CLA-303.

**Nothing in Python was executed.** The research runner refuses `python3`, so the port was checked by reading it line by line against the executed jq definitions (`CLA-264_scripts/cla264_stages.jq`, plus the stage commands in its README). Where a question could be settled by running the jq side, it was run, and those runs are listed in section 3. The corrected copy (`cla264_series_tight_v1_1.py`) and its test file are therefore also unexecuted.

Files checked, as read at 2:29 PM PT: `CLA-264_scripts/cla264_series_tight.py` (385 lines), `test_cla264_series_tight.py` (149 lines), `tests/vectors.json` (40 vectors). Nothing under `CLA-264_scripts/` was changed.

## 1. Result

The classifier and the picker are right. All 40 vectors trace to their expected fields through the Python, and the nine picker cases trace to their expected legs and skip reasons. The defects are around the edges: time arithmetic, the by-series table, summation order, missing functions and the way the test file finds its module.

| Severity | Count | Items |
|---|---|---|
| Crash | 1 (conditional) | T1 |
| Wrong value | 4 | D1, D3, D4, D7 |
| Missing function | 2 | D2, D10 |
| Cosmetic or hardening | 6 | D5, D6, D8, D9, D11/T2, T3 |

Only D3 shows on the Dec 27 files, and v1 had no table test that would have caught it. D1 is silent until a clock change. D7 depends on the Python version.

## 2. Defects

| Id | Where (v1) | Python does | jq does | Consequence | Fix in v1.1 |
|---|---|---|---|---|---|
| D1 | `cla264_series_tight.py:272–273` (`_epoch`) | `datetime.strptime(...).timestamp()`, which reads the wall-clock string in the machine's local zone | Appends `Z` and uses plain UTC arithmetic (`fromdateiso8601`) | **Wrong value, latent.** On a box that observes daylight saving, `lead_min` and `quote_age_min` move by 60 minutes when the quote and the start straddle a clock change (next: March 14, 2027). That can flip the under-5-minutes class. No effect on Dec 27 | `calendar.timegm(time.strptime(...))` |
| D2 | absent (after `postmortem`, line 337) | No port of `cdiff` | `cdiff(f; g)`: paired Brier difference with a clustered SE; used for the top-rung and Protected-offset tests | **Missing.** The report's Brier-difference numbers cannot be reproduced from the port | Added `cdiff(rows, f, g, cluster)` |
| D3 | `:295–320` (`series_table`) | Emits 19 fields | The stored `series_table_2026-12-27.json` has 24: also `asof_ts`, `yes_needing_prot_twin`, `median_quote_age_min`, `monitor_no`, `monitor_yes` | **Wrong value (schema).** A consumer of the companion file gets five fields fewer from the port. The 17 shared count fields are right (section 3, check 1) | Five fields added. The twin count is on `TIGHT` rows only, as in the jq file (65, 62, 60, 94, 0; counting every row would give 108, 93, 101, 140, 0) |
| D4 | `:89` and `:160` | `game_key` is `""` for a ticker with no second part; `ladder_key` ends in the text `None` when `side` is missing | `game_key` is null; string + null leaves the string, so `ladder_key` ends in `:` | **Wrong value on malformed input only.** A parity check on such a row would fail | `game_key` None; `(side or "")`. Expected values taken from a jq run (check 5) |
| D5 | `:30–37`, used at `:108, 112, 130, 132, 147, 307–311` | Compares against `0.80 - 1e-4`, `0.98 + 1e-4`, `0.30 - 1e-4`, `0.90 - 1e-4`, `0.96 - 1e-4` | Compares against the literals 0.7999, 0.9801, 0.2999, 0.8999, 0.9599 | **Cosmetic.** The two can differ in the last bit; whole-cent prices never land there | Constants are now the jq literals |
| D6 | `:49–51` (`jq_round`) | `floor(abs(x) + 0.5)` | C `round` | **Cosmetic.** Wrong for 0.49999999999999994 (Python gives 1, jq gives 0; check 6) and for odd integers above 2^52. Prices never reach either | Fraction taken first: `a - floor(a) >= 0.5` |
| D7 | `:217, 222, 231–232, 318, 329, 334–337` | Built-in `sum()`; squares of the date sums added in first-seen date order | `add` is plain left-to-right addition; `group_by(.d)` adds in date order | **Wrong value, version-dependent.** From Python 3.12 `sum()` of floats is compensated, so a mean can differ from jq in the last bits and a 4-decimal rounding on a boundary can go the other way. Example from check 4: a mean of 0.83625 that jq prints as 0.8363 with a gap of −0.0862 | `_add()` (left to right) everywhere a jq `add` is ported; clusters in sorted order |
| D8 | `:335` (`postmortem`) | Returns the cluster count as `clusters` | `st` returns it as `D` | **Cosmetic.** Field name differs from the README tables | Returns both `D` and `clusters` |
| D9 | `:179` (`kalshi_market_to_sides`) | Any status other than `active` becomes `final` | No jq definition of this adapter was saved; the README describes it in prose | **Hardening, no reference.** A feed that says `open` would fail every side. The Dec 26 snapshot holds `active` (2,115) and `finalized` (1) | `open` treated like `active`; everything else still fails closed |
| D10 | `:359–381` (CLI) and absent functions | Only `build` exists. No writer for the monitor file, the picks file or `panel_cls.jsonl`; no CLI for the table | README stages B (panel pass), C (monitor file), D (picks file) | **Missing.** The port can write one of the four shadow artefacts | Added `classify_panel_row`, `monitor_file`, `picks_shadow`, and commands `monitor`, `table`, `picks` |
| D11 | `:346–347` (`selftest`) | Looks for `tests/vectors.json` beside the module | — | **Not a defect in place.** Needed only because v1.1 lives in another folder | Looks beside the file, then in `../CLA-264_scripts` |
| T1 | `test_cla264_series_tight.py:13` | `import cla264_series_tight` with no path set-up | — | **Crash, conditional.** Works only when run from its own folder. Fails with `python3 -I <path>` (the form the sibling READMEs use) and with `python3 -m unittest <path>` from the repository root | Test file adds its own folder to `sys.path` |
| T2 | `:38, 130–132` | Paths relative to the test's folder | — | Relocation only | Paths point at `../CLA-264_scripts` |
| T3 | `:103–112` and whole file | Monitor test never reaches a `WATCH` status; no test for `postmortem`, the table, the picks file or the monitor file | — | **Coverage gap.** D3 and D7 would not have been caught | Added tests with jq-executed expectations (section 3) and four more parity tests |

### Areas with no defect found

- **Rounding (`r4`) and width in cents:** same operations in the same order; the floating-point traps (0.9 − 0.86, 0.92 − 0.84, 0.94 − 0.068) round the same way.
- **Class order:** the ten classes are tested in the jq order.
- **`p_use` and `p_source`:** the two-step comparison (`p != p0`, then `p != mid`) matches, including a Protected YES leg on an empty book.
- **`blocks`, `shadow_flags`, `audit`:** same conditions, same order of entries.
- **`family_of`, `sport_of`:** same test order; `KXNBA1HSPREAD` is a period line, `KXNCAAWB…` is out of scope.
- **Keys and twin tickers on well-formed tickers:** `ticker[len(se):]` and `se[:-4]` equal `ltrimstr` and `rtrimstr` there.
- **`ask_size // null`, `lead_min // null`:** `row.get()` gives the same values; a zero is kept in both.
- **Stage A selection:** a tie on the timestamp goes to the later row in both (jq `max_by` keeps the last maximum).
- **Monitor:** SE formula and status order match (apart from D7).
- **Picker:** sort key, the order of the five branches, exact-k behaviour and skip reasons match. A null `p_use` on an eligible row raises an error in both.
- **`st`:** formula matches (apart from D7 and D8).

## 3. Checks that were run (jq, not Python)

1. **By-series table.** The port's table logic, re-expressed in jq and run on the 1,295 Dec 27 shadow rows, reproduces all 17 shared fields of the stored table for all five series. The five missing fields were then pinned down on the same rows. The median is 1.8 minutes in every series under any convention for an even count, so the jq convention could not be told apart.
2. **Picks file.** The README recipe (`dabble_ref_ok`, 16, four per game, exact; `kalshi_parlay_ok`, 8, one per game) reproduces the stored file: the same 16 and 8 tickers in order, skipped 0 and 6, and products equal to the last digit (0.5893602504348396, 0.7796827282554203, 0.8507630225817854). The new `picks_shadow` follows that recipe.
3. **Monitor statuses.** Six dates of 100 legs: 84 and 86 hits at a 0.90 mid gives `WATCH_LOW` (gap −0.05, SE 0.0045, z −11.18); 91 and 93 at 0.85 gives `WATCH_HIGH` (gap 0.07, z 15.65); 89 and 91 at 0.90 gives `OK`; 87 and 89 at 0.90 gives `OK` at z −4.47, because the gap is only −2 points.
4. **`st` and `cdiff`.** Eight rows in three clusters: `st(.m)` gives hit 0.75, p 0.8363, gap −0.0862, SE 0.0914, Brier 0.149; `st(.a)` gives p 0.8988, gap −0.1488, SE 0.0993, Brier 0.2303; `cdiff(.a; .m)` gives 0.08125000000000002 with SE 0.06205836561002472; one cluster gives a null SE.
5. **Degenerate tickers.** `KXNBAGAME` with no side: `game_key` null, `entity_key` `|MONEYLINE`, `ladder_key` `KXNBAGAME:`. `KXNBAPTS-26DEC26PHXDAL`: `entity_key` `26DEC26PHXDAL|`.
6. **Rounding edges.** jq `round` gives 0, 3, −3, −862, 1, 2 for 0.49999999999999994, 2.5, −2.5, −862.4999999999999, 0.5, 1.5.
7. **Inputs of the parity test.** The Dec 27 stage A file has 1,295 rows, no null bid or side, 19-character times, and `leg` equal to ticker plus side on every row. The football snapshot has all six price and size fields on all 2,116 markets, as strings.

## 4. Vectors hand-traced through the Python

All 40 were traced for class, flags and keys. These 17 were traced with the floating-point arithmetic written out, and each gives its expected fields:

| Vector | Boundary | Traced result |
|---|---|---|
| t18 | width exactly 4¢ (0.90 / 0.86) | width 4, `TIGHT`, mid 0.88 |
| t04 | width exactly 5¢ (0.90 / 0.85) | width 5, `WIDE_5_7C`, mid 0.875, `WARN` |
| t19 | width 7¢ | `WIDE_5_7C` |
| t20 | width 8¢ | `WIDE_BID_BACKED` |
| t10 | width 10¢ (0.90 − 0.80 = 9.999…) | rounds to 10, `WIDE_BID_BACKED` |
| t32 | bid exactly 30¢ | not empty; width 55, `WIDE_BID_BACKED`, mid 0.575 |
| t33 | bid 29¢ | `EMPTY_BOOK` |
| t16 | ask exactly 80¢ | in band, `TIGHT`, `p_use` 0.79 |
| t15 | ask exactly 98¢, spread | in band, `TIGHT`, `entity_key` `26DEC26DETCHI|SPREAD` |
| t22 | Protected YES at 94¢ | mid 0.93, `p_use` 0.872, `prot_band_offset`, shadow flag set |
| t23 | Protected YES at 88¢ | mid 0.865, `p_use` 0.834, `prot_band_offset` |
| t40 | Protected YES on an empty book | `p_use` 0.515 (mid below the offset), source `mid` |
| t05 | empty book, model below mid | `p_use` 0.36, `min_mid_model`, width 85 |
| t27 | NO side on `KXNBAGAME` | `MONEYLINE`, `yes_only_event` |
| t03 | NHL YES prop | `yes_prop_no_prot_series`, no twin ticker |
| t12 | 3 minutes to the start | `IN_PLAY_OR_AT_START`, `FAIL` |
| t01 | plain tight NO prop | all 17 expected fields |

Picker cases p1 to p9 and the three original monitor assertions were traced as well; all give the expected output.

## 5. What is still unverified

- **No Python has run.** v1.1 carries more unexecuted code than v1: `cdiff`, `classify_panel_row`, `monitor_file`, `picks_shadow`, `_add`, `_median` and three commands. The first thing to do with an interpreter is `python3 -I …/cla264_series_tight_v1_1.py --selftest`, then the test file.
- **Three jq conventions are unknown** because the Dec 27 files never exercised them: the median for an even count, `monitor_no` / `monitor_yes` for a series with no row on one side (v1.1 gives None), and the product for an empty pick list (v1.1 gives None).
- **The raw-market adapter has no jq definition on file**, so it was checked against the README prose and the snapshot's field names only.
- **Shared behaviour, left alone:** both the jq and the port stamp every timestamp `-08:00` and do arithmetic on wall-clock strings as if they were UTC. Both are off in the daylight-saving months and across a clock change. That is a rule-version question for CLA-264, not a port defect.
- The parity test on the monitor file reads the 7.9 MB `panel_cls.jsonl`; it has not been timed.

## 6. Files

| File | Contents |
|---|---|
| `port_deskcheck.md` | This note |
| `cla264_series_tight_v1_1.py` | Corrected port; every change marked `fix D<n>`. Not executed |
| `test_cla264_series_tight_v1_1.py` | Tests for it: 40 vectors, nine picker cases, monitor statuses, `st` / `cdiff`, degenerate keys, adapter, and five parity tests against the jq outputs in `../CLA-264_scripts`. Not executed |
