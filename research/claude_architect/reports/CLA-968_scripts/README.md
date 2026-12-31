# CLA-968 scripts: walk-forward validation, "Top 120 scored threads" (pass 4)

Chief Quant runner, 2026-12-30, 07:36 to about 08:00 AM PT. Research and shadow prototype only.

- Every script here was **executed** with `python3 <absolute path>` (standard library plus numpy). No SQLite database, `-wal`/`-shm` file or parquet file was opened. No network call, order, RFQ, daemon action or git command.
- **Holdout.** Each script drops any row dated 2026-12-27 or later; `cla968_record_gate_shadow.py` raises on a sealed history row. Inputs are sibling extracts whose latest game date is 2026-12-26 (MLB 2026-09-27, NHL play-by-play 2026-12-22).

`R` = `/workspace/master-betting/research/claude_architect/reports`.

## Inputs (read only)

| File | Used for |
|---|---|
| `research/discovery/reddit_alpha/catalog.md` (lines 692-816 at 07:41 AM PT), `posts.jsonl` | Table diff, harvest path |
| `R/CLA-292_scripts/catalog_top120_snapshot.md`, `thread_ledger.jsonl` | Dec 27 snapshot and labels |
| `R/CLA-952_scripts/u_all.jsonl` (64,282 legs: `src` trk/per/mlb/plc, `d`, `g`, `cls`, `cat`, `m`, `a`, `y`) | Record gate walk-forward |
| `R/CLA-957_scripts/lf957.jsonl`, `lk957.jsonl` | Ladder estimator for the agreement gate |
| `R/CLA-781_scripts/g781.jsonl` (`cp1` = production calibrated p, `m` = tight mid) | Claimed-edge test |
| `R/CLA-573_scripts/tg_nba.jsonl`, `tg_nfl.jsonl`, `clv_book_rows.jsonl` | Main-line accuracy benchmark |
| `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` (600 games) | Goalie-pull bound |

## Run order and check values

| Step | Command | Check |
|---|---|---|
| 1 | `python3 R/CLA-968_scripts/s1_catalog_drift.py` | `current rows 120 snapshot rows 120`, `new entrants 42 dropped 42` |
| 2 | `python3 R/CLA-968_scripts/s2_confidence_gate_wf.py > R/CLA-968_scripts/o2_stdout.txt` | writes `wf968_flags.jsonl`, md5 `16a46d9e0fca39b5b6b7ad51d301b4e4` on two consecutive runs |
| 3 | `python3 R/CLA-968_scripts/s2b_gate_detail.py` | pooled 0.88 bar, 90c+: GOOD +0.15 +/- 0.38, BAD -0.64 +/- 0.46; `D sign agreement cells n>=30: 28 of 61` |
| 4 | `python3 R/CLA-968_scripts/s3_agreement_and_edge.py` (needs step 1) | `g781 usable 29708 dates 22`; slope_all -0.017 +/- 0.061 |
| 5 | `python3 R/CLA-968_scripts/s4_extras.py` (needs steps 2, 4) | placed `rule96` 15.357 hits; `rule96_notbad` identical |
| 6 | `python3 R/CLA-968_scripts/s5_nhl_pull_and_mainline.py` | `games 600`, `sd_team_trait_true 3.5` |
| 7 | `python3 R/CLA-968_scripts/s6_top16_shortfall.py` | tracker -0.138 +/- 0.166 hits |
| 8 | `python3 R/CLA-968_scripts/cla968_record_gate_shadow.py` (needs step 2 for the pooled lines) | `self-test ok (9 assertions)`, `frozen cells 133`; pooled block flag 90c+: GOOD +0.02 +/- 0.36, BAD -0.80 +/- 0.44 |
| 9 | `python3 R/CLA-968_scripts/s7_final_checks.py` | family rows sum to the ledger TOTAL row (319 looks, 0 promoted); flag md5 as in step 2; `sealed tests 4`; `frozen cells 133` |

Two quoted figures are derived from saved values and are not stored as single fields: the agreement-gate largest |z| of 2.59 is 8.17 / 3.15 from `o3_agreement_edge.json` (`A_agreement/tracker_q2_second_half/dbrier_min_vs_mid_e4`), and the pooled top-of-board shortfall of -0.098 +/- 0.052 hits is the inverse-variance pool of the four `*_any` rows of `o6_top16_shortfall.json`.

## Outputs

| File | Content |
|---|---|
| `wf968_flags.jsonl` | 64,282 legs with `cell`, date index `i`, leg-level flag `fr`, date-block flag `fb`, `Ntr`, `Dtr`, confidences `cr` / `cb`, prior gap `pre`, shrunk adjustment `adj` |
| `o1_...` to `o6_...json`, `o2_stdout.txt` | Tables behind the report sections 2 to 8 |
| `frozen_cell_flags_dec26.json` | 133 cells as of Dec 26 for sealed tests RT-968-1 and RT-968-2 |
| `sealed_forward_tests_dec27_on.json` | Four registered forward tests with forecasts |
| `multiple_testing_ledger.jsonl` | 319 looks, 0 promoted |
| `s0_peek.py` | Field and date-range listing of the candidate panels |

## Traps met in this run

- Iterating a Python `set` of cell names while drawing from one random stream made bootstrap flags near the threshold differ between runs (string hashing is randomised per process). `s2` now iterates `sorted(cells_today)`.
- Catalog rows found by web search have an empty date column; a row parser that requires a date drops 31 of the 120 rows.
- A date-block bootstrap with fewer than 30 dates flags more cells than a leg-level one. Quote the larger of the two errors.
- A band where every leg hit shows a positive gap with near-zero clustered error (z in the tens). It is a price-ceiling artefact.
- `u_plc` carries the ask in `m`; gaps on placed legs are against the ask.
- Shell: a `cd` combined with a write, a heredoc followed by chained commands, and `grep` patterns containing `#` were refused; absolute paths and one step per call worked.
