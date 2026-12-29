# CLA-307: desk check of the CLA-259 Python port

Written 2026-12-27, 2:42–2:53 PM PT, by a fork of the CLA-307 worker.

**Nothing was executed.** This runner refuses `python3`. Every statement below comes from reading the Python against the `jq` programs that did run, and from tracing fixture rows by hand against the `jq` golden files. `jq` was used only to print fixture and golden rows.

Files compared (all in `../CLA-259_scripts/`, none modified):

- Port: `velo_spin_decline.py` (423 lines), `test_velo_spin_decline.py` (305 lines)
- Programs that ran: `stage_a_pitch_to_pv.jq`, `stage_b_asof.jq`, `stage_c_shadow.jq`, and sections A2 and D of `eval_programs.md`
- Fixtures: `tests/fixture_starts.jsonl` (116 rows), `tests/fixture_targets.jsonl` (9), `tests/golden_stage_b.jsonl` (116), `tests/golden_stage_c_shadow.jsonl` (9)

## Result

- **CONFIRMED defects: 0.** No fixture row was found where the Python gives a different value from the `jq`, and no test was found that would crash or assert the wrong thing.
- **SUSPECTED: 5.** All are hardening items: inputs or interpreter versions outside the fixture where the Python would raise, or could differ from `jq` in the last bit. None changes a number in the CLA-259 report.
- **Notes, not defects: 4** (listed after the table).

Because of the five suspected items, corrected copies were saved beside this file: `velo_spin_decline_v2.py` and `test_velo_spin_decline_v2.py`. They were made by copying the originals and editing only the lines listed here, so the stage logic is byte-for-byte the CLA-259 port. They are also unexecuted.

## Defect table

Line numbers refer to `../CLA-259_scripts/velo_spin_decline.py` as it stood at 2:42 PM PT on 2026-12-27.

| # | Status | Line | What the Python does | What the `jq` does | Fix in v2 |
|---|---|---|---|---|---|
| 1 | SUSPECTED | 42, 87–91, 145–146, 240–242 | Adds floats with the built-in `sum()`. On Python 3.12 and later that function uses compensated summation | `add` is plain left-to-right addition | New helper `_nsum` (plain loop) used for every float sum: `_mean`, stage A sums, `own_sd`, league drift. Integer counts keep `sum()` |
| 2 | SUSPECTED | 146 | Squares with `(x - m) ** 2` | `(. - $m) * (. - $m)` | Multiplication |
| 3 | SUSPECTED | 81 | `sorted(types)` raises `TypeError` when one pitch has a `None` pitch type and others have strings | `group_by(.pt)` puts null first | Sort key `(z is not None, z or "")` |
| 4 | SUSPECTED | 184 | `v.get("n")` raises `AttributeError` when a pitch-type entry is null, for example `{"FF": {...}, "SI": null}` | `.value.n // 0` reads a null entry as 0 | Skip entries that are `None` |
| 5 | SUSPECTED | 122 | `x["pitches"] >= min_pitches` raises `TypeError` when the pitch count is null | `$v.pitches < 30` is true for null, so the velocity becomes null | Null count is treated as under the minimum |

Why each is only suspected:

- **1 and 2.** The difference is at most the last bit of a mean, a variance or a drift sum. It reaches an output only when a value sits on a fourth-decimal rounding boundary. The numeric tests allow 1.01e-4, which covers one unit in the fourth decimal. The one place it could show is `test_stage_c_audit_text`, which compares the note string exactly. I could not find a fixture value on such a boundary, and without running Python on 3.12+ I cannot show a difference.
- **3.** The one pitch-level file on disk (`CLA-070_scripts/sc_slim.jsonl`) stores a missing pitch type as an empty string (23 of 4,424 rows), which sorts without error. The crash needs a JSON null, which a different extract could produce.
- **4.** No fixture row and no row of the pooled adapter's output has a null entry (checked on all 116 fixture rows).
- **5.** Not seen in the decoded `pg_velo_*.jsonl` rows that CLA-259 describes; not checked on all 82,990 rows.

## Notes that are not defects

- **Only stages B and C have command-line entry points** (`features`, `shadow`). Stages A, A2, the pooled adapter and D (`grade`) are functions. The module docstring calls it a port of A, A2, B, C and D, which is true of the functions. A caller that wants graded rows has to build the `box` dictionary from `ev.jsonl`-style rows itself. Left unchanged in v2.
- **`leg_hit` on an ungraded start.** With `k` null the Python returns `None`; the `jq` in section D would return `false` for YES and `true` for NO, because null sorts below every number. The Python behaviour is the safer one. The `jq` only grades rows that have a box line, so the case does not arise in the replay.
- **`player_norm`.** Python uses `str.lower()`, `jq` uses `ascii_downcase`. Both then drop every character outside a–z, so accented names give the same result. They could differ only for a capital letter whose lower-case form expands to an ASCII letter plus a mark (the Turkish dotted İ).
- **Timestamps.** Python treats an empty-string timestamp as missing; the `jq` would stop with an error. Python also accepts offsets that `fromdateiso8601` rejects.

## What was checked and found equal

Stage B (`asof_features` against `stage_b_asof.jq`):

- Grouping by pitcher, order by date then game, and "strictly earlier date" for prior starts (two starts on one date are not prior to each other)
- Primary type: count over the previous 11 starts, ties to FF, then SI, then FC; pooled `FB` counted as one per start; null when the count is zero
- Small-sample rule (`n` under 12 drops the start; a null `n` does not)
- Windows: previous three within 60 days (needs two), starts 4–11 within 400 days (needs three), one-start read against starts 2–9
- `own_sd`: sample variance over the usable history, shrunk to 0.65 with weight 8; 0.65 under three values
- League drift: previous 21 calendar days, sum divided by count + 60, separately for the three-start change, the one-start change and spin
- `z_l3`, `z_last`, `spin_d_l3`, `bu_d_l3` (not drift-adjusted in either), `fade_last`, `fb_share_shift`
- Flag precedence (MISSING, VELO_DOWN, VELO_UP, SPIN_DOWN, NONE) and `missing_reason` order
- Rounding: `_rnd` is half away from zero, as `jq` `round`; `res_v_actual` is left unrounded in both
- Output row order

Stage C (`shadow_rows` against `stage_c_shadow.jq`):

- Tilt 0.25 per mph, cap ±2.0, zero without a reading; plus for YES and minus for NO; strikeout legs only
- `leg_class` thresholds, `shadow_tag`, `would_veto_if_promoted`, `width`, `quote_ok`, `prot_ok`, `p_shadow`, `p_gate`
- `minutes_before_first_pitch`, `capture_ok`, order of the `flags` list, `missing_reason`, dropped feature keys
- Audit level and all three note texts, including how numbers print

Stages A, A2, pooled adapter, D: starter rule, per-type counts and sums, first-half and last-half windows, fastball-only start rows, 30-pitch minimum, grading and the post-mortem label.

Hand traces against the golden files (all agree to the printed four decimals):

| Row | Values traced |
|---|---|
| Pitcher 101, game 1013 | `v_l3` 93.3333, `v_base` 95.0125, `d_l3_raw` −1.6792, `d_last_raw` −1.4, `own_sd` 0.7336, `z_l3` −3.3797, `spin_l3` 2296.6667, `spin_base` 2300.625, `bu_d_l3` 0.3932, `fade_last` 0.6, flag `VELO_DOWN` |
| Pitcher 103, game 3013 | `v_l3` 93.3333, `v_base` 94, `d_l3_raw` −0.6667, `d_last_raw` −2.1, `d_last` −2.0799, `own_sd` 0.6496, `z_last` −3.0186, flag `VELO_DOWN` through the one-start arm |
| Pitcher 106, games 6000–6003 | `NO_PRIOR_START`, `FEW_RECENT`, `FEW_BASE`, `FEW_BASE`; window counts; `own_sd` 0.65, 0.65, 0.65, 0.5854 |
| Pitcher 107, games 7100–7102 | 199 days of rest gives zero recent starts and `FEW_RECENT`; second start has `d_last` −0.8 only; third has `v_l3` 92.85 and `d_l3` −0.65 |
| Stage C, pitcher 101 | `k_tilt_lo` −0.4197; five legs: `p_shadow` 0.9115, 0.9666, 0.92, 0.8554, 0.0334; `p_gate` 0.9115, 0.95, 0.92, 0.8554, 0.0334; classes, tags, `quote_ok`, `prot_ok`; flags `["VELO_DOWN", "THIN_DRIFT_WINDOW"]`; 190 minutes; audit note text |

Test file: every assertion in the 31 test methods was checked against the golden rows or by arithmetic (fixture paths, key names, leg order in the targets, tolerances, the exact-equality asserts, the grading example with three missed floors). None was found wrong.

## Changes in the v2 files

`velo_spin_decline_v2.py` (441 lines): the five fixes above and a header listing them. No other line differs from the original.

`test_velo_spin_decline_v2.py` (341 lines): imports `velo_spin_decline_v2`; reads fixtures from `../CLA-259_scripts/tests/` by a path relative to the test file; adds a `Hardening` class with four tests (plain summation, null pitch type order in stage A, null pitch-type entry in stage B, null pitch count in the pooled adapter), 35 tests in all. The 31 original tests are unchanged.

Run, once Python is available: `cd research/claude_architect/reports/CLA-307_scripts && python3 -m unittest test_velo_spin_decline_v2 -v`.
