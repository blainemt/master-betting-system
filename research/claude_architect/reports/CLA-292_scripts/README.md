# CLA-292 helper files: thread-rules prototype

Report: `../cla-292_implementation_prototype_top_120_scored_threads.md`. Written 2026-12-27 (PT), research and shadow only.

Every measured number came from the inline `jq` programs below. Python and DuckDB are refused in the Claude Architect parallel runner. **`cla292_thread_rules.py` and `test_cla292_thread_rules.py` have never been executed.** They were desk-checked line by line against the jq. No SQLite database was opened, and nothing here places, sizes or blocks a bet.

`S` = `/workspace/master-betting/research/claude_architect/reports/CLA-292_scripts`, `R` = `/workspace/master-betting/research/claude_architect/reports`. Each `.jq` file holds one single-line program. The runner refuses `jq -f`, so paste the file body inline between single quotes, using absolute paths.

## Files

| File | Rows | Content |
|---|---|---|
| `catalog_top120_snapshot.md` | 122 | `research/discovery/reddit_alpha/catalog.md` lines 505–626 (Top 120 table) as read on Dec 27 |
| `fl_d26_raw.jsonl` | 1,200 | Dec 26 tracker legs: first and last tight pre-game quote (`fa`, `fm`, `la`, `lm`, `ft`, `lt`, `c1`), from `research/forward_tracker/log.jsonl` (`26DEC26` tickers only, spread ≤ 5c, logged before tip, 2+ quotes) |
| `fl_all.jsonl` | 26,899 | `R/CLA-090_scripts/legs_fl.jsonl` (Dec 3–25, `win:"dev"`, 25,712) plus Dec 26 rows joined to results in `R/CLA-274_scripts/panel_trk26.jsonl` (`win:"fwd26"`, 1,187 of 1,200) |
| `thread_ledger.jsonl` | 120 | Stage 1 output, schema `cla292.thread_rule.v1` |
| `stage2_panel_out.jsonl` | 26,899 | Stage 2 output on `fl_all` (panel adapter), schema `cla292.thread_leg.v1` |
| `stage3_clv_legs.jsonl` | 26,899 | Stage 3 output, schema `cla292.clv_leg.v1` |
| `gate_input.jsonl` | 26,086 | Claim rows for stage 4 (C1, C1b, C2, C2b, C5 from stage 2; C4 from `R/CLA-103_scripts/panel_plc.jsonl`) |
| `gate_out.jsonl` | 11 | Stage 4 output, schema `cla292.evidence_gate.v1` |
| `stage1_thread_ledger.jq` … `stage4_evidence_gate.jq`, `gate_input_build.jq` | 1 each | Programs (see below) |
| `cla292_thread_rules.py` | 594 | Stdlib Python port: `thread_ledger`, `annotate_leg`, `panel_adapter`, `clv_record`, `walkforward_flags`, `gate_inputs`, `evidence_gate`; CLI `ledger`, `annotate [--panel-adapter]`, `clv`, `walkforward`, `gate`, `gate-input`. **Not executed** |
| `test_cla292_thread_rules.py` | 171 | unittest: golden parity plus hand examples. **Not executed** |
| `tests/fx_fl_rows.jsonl` | 11 | Fixture rows from `fl_all` (dev and fwd26, both, model_only, stale close, NCAAB moneyline/total/spread, NHL dev and fwd26, a 90c+ miss, a moving moneyline). The tracker panel has no quote wider than 5c, so the wide quote is synthetic |
| `tests/stage2_input.jsonl` / `stage2_golden.jsonl` | 16 / 16 | 11 adapted fixture rows plus 5 synthetic (`*PROT` YES at 0.92/0.90; non-PROT YES rebound prop; NHL total with no bid and ticker only; `KXNFLRECPROT` YES with an 8c-wide quote; soccer moneyline, out of scope) |
| `tests/stage3_golden.jsonl` | 11 | Stage 3 on `stage2_golden` (synthetic rows have no `fa`/`fm` and drop out) |
| `tests/stage4_input.jsonl` / `stage4_golden.jsonl` | 49 / 2 | 25 C2 dev rows (one duplicate key, 23 games, 6 dates) + 24 C4 rows (12 games, 2 dates) |
| `tests/stage4_edge_input.jsonl` | 48 | Synthetic: 30 all-hit legs on 15 games (binomial floor) and 18 legs on 9 games (NOT_ESTIMABLE); expected values in the test file come from the jq run |
| `tests/stage1_golden_head.jsonl` | 10 | First 10 lines of `thread_ledger.jsonl` |
| `stage2_err.txt`, `stage3_err.txt` | 0 | stderr of the panel runs (empty) |

## Commands (program body = the single line in the named `.jq` file)

Stage 1, thread ledger:
```
cat S/catalog_top120_snapshot.md R/CLA-202_scripts/labels.jsonl /workspace/master-betting/research/discovery/reddit_alpha/posts.jsonl | jq -R -s -c '<stage1_thread_ledger.jq>' > S/thread_ledger.jsonl
```
Stage 2, leg annotation. The panel adapter re-keys tracker rows so the annotation uses the last pre-game quote:
```
cat S/fl_all.jsonl | jq -c '{l, sp, d, g, fam, sd, a:.la, m:.lm, c, y, win, fa, fm, lm, lt, tip}' | jq -c '<stage2_leg_annotate.jq>' > S/stage2_panel_out.jsonl 2> S/stage2_err.txt
```
Builder input contract (no adapter): one leg per line with `l` (ticker:side) or `tk`, `sp`, `d`, `g`, `fam`, `sd`, `a` (ask), `b` (bid) or `m` (mid), `c` (cal_p), optional `prot`. `*PROT` is detected from a series name ending in `PROT` or from `prot:true`.

Stage 3, CLV-first post-mortem:
```
cat S/stage2_panel_out.jsonl | jq -c '<stage3_clv_postmortem.jq>' > S/stage3_clv_legs.jsonl
```
Stage 3b, walk-forward cell flags (trailing 14 dates, cells of 100+ legs, bar −2.5 pp; test dates Dec 17–26):
```
cat S/stage3_clv_legs.jsonl | jq -s -c '<stage3b_walkforward_flags.jq>'
```
Gate input, then stage 4:
```
cat S/stage2_panel_out.jsonl R/CLA-103_scripts/panel_plc.jsonl | jq -c '<gate_input_build.jq>' > S/gate_input.jsonl
cat S/gate_input.jsonl | jq -s -c '<stage4_evidence_gate.jq>' > S/gate_out.jsonl
```
`input_line_number` is the 1-based line in the concatenated stream (the first C4 key is `plc_row_26926` = 26,899 + line 27 of `panel_plc.jsonl`). The Python `gate-input` subcommand counts lines across its path arguments in the same way.

## Check values

- Stage 1: n 120; all 120 thread ids equal CLA-202's labels; 14 ranks moved, by at most 1; hard filter flags 13 (12 labelled EXCL, 1 false positive at rank 119, a NOLEG row whose text mentions soccer and tennis), missing 7 EXCL rows; 24 `triage_send`.
- Stage 2: 26,899 rows, 0 errors; dev/T90 n 8,214, hit 0.9375, mid 0.9373; fwd26/T90 n 315, hit 0.9429, mid 0.9311.
- Stage 3: 9,574 stale closes (last quote more than 60 minutes before start); dev/nba 90c+ n 2,540, rec −1.66 pp, clv −1.45 pp.
- Stage 3b: CLV_NEG 74 legs in 2 cells; REC_NEG 930 legs, rec −2.17 pp against REC_OK −0.63.
- Stage 4: C2b (model-only legs scored against the model) dev gap −8.63 pp, z −6.58, verdict DEV_ONLY_NEEDS_FORWARD; C4 (`*PROT` YES 90–95c against the ask) dev 215 legs, 84.65% hit against 92.32%, z −2.64, SUGGESTIVE.
- Fixture goldens: `stage4_golden` C2 n_unique 24 (duplicate removed), gap −0.40, NULL; C4 gap −9.69, halves_agree null (median date equals the first date), NULL.

## Defect found while building fixtures (fixed)

The as-run stage 2 program tested prop series with `(((.l // "") | split("-")[0]) | test(...))`. A row that has `tk` but no `l`, and a family not starting with `player_`, splits `""` into `[]`, gets `null` and fails ("null cannot be matched"). The saved `stage2_leg_annotate.jq` uses `(((.l // .tk // "") | split("-")[0] // "") | test(...))`. Every panel row has `l`, so `stage2_panel_out.jsonl` is identical under both versions. The fixture golden was produced with the fixed version.

## Port divergences (desk check; Python never run)

- `cse` with one cluster: jq returns null and stage 3b's `r2(null)` would raise in jq. The Python returns None. This never occurred in the runs.
- Variance below zero from rounding (every leg has the same `y − p`): jq gives NaN, so `n_required_t3` prints null. The port mirrors this explicitly.
- `\b` in stage 1 regexes: Oniguruma (jq) and Python `re` both treat Unicode letters as word characters. Not verified on non-ASCII titles. `ascii_downcase` is mirrored as A–Z only.
- Stage 1 `alpha_score` and `rank`: the Python returns int or float as parsed. Tests compare numerically.
- Float summation order follows jq (`group_by` stable sort, then left-to-right `add`). Differences of 1e-15 are possible but do not change any rounded output.
