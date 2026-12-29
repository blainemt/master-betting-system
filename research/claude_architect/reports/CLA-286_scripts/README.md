# CLA-286 scripts: niche open models / repos shadow prototype

This folder is research and shadow only. Nothing here places orders, sends or accepts RFQs, loads credentials, opens a database, or edits production code.

**What was run.** Only `jq` ran in this session; every `python3` form was refused. The Python port and its unittest file were written by desk-check against the `.jq` files and have **not been executed**. The fixture expected outputs are real `jq` outputs.

## Stage order

Run every stage from the repo root as a single-quoted one-line `jq` call. A saved `.jq` file cannot be run with `jq -f` in this runner, so paste its body inline.

| Stage | Program | Command shape | Inputs | Output |
|---|---|---|---|---|
| s1 | `s1_cell_state.jq` | `jq -s -c '<prog>' ledger` | `CLA-276_scripts/ledger.jsonl` (placed rows, `src=="plc"`, 46 dates through Dec 26) | `s1_cell_state.jsonl` (688 rows) |
| s2 | `s2_wf_placed.jq` | `cat s1 ledger \| jq -c -n '<prog>'` | `s1_cell_state.jsonl`, `CLA-276_scripts/ledger.jsonl` | `s2_wf_placed.jsonl` (8,021 rows) |
| s3a | `s3a_trk26.jq` | `cat raw26 asof26 \| jq -c -n '<prog>'` | `CLA-277_scripts/raw26.jsonl`, `CLA-277_scripts/asof26.jsonl` | `s3_trk26.jsonl` (1,265 legs) |
| s3b | `s3b_trk_dec03_25.jq` | `jq -c '<prog>' legs_fl` | `CLA-090_scripts/legs_fl.jsonl` | `s3_trk_dec03_25.jsonl` (25,712 legs) |
| s4 | `s4_trk_flags.jq` | `cat s3b s3a \| jq -c '<prog>'` | both s3 files | `s4_trk_flags.jsonl` (26,977 rows) |
| s5 | `s5_ticket_replay.jq` | `cat s1 tickets \| jq -c -n '<prog>'` | `s1_cell_state.jsonl`, `CLA-277_scripts/ticket_inputs_replay.jsonl` | `s5_ticket_replay.jsonl` (339 tickets) |
| s6 | `s6_forward_seed.jq` | `cat s1 cands \| jq -c -n '<prog>'` | `s1_cell_state.jsonl`, `CLA-276_scripts/shadow_legs_2026-12-27.jsonl` | `shadow_legs_2026-12-27.jsonl` (1,310 ungraded rows) |

Notes on the stages:

- **s6.** The saved program has the `NEEDS_PROT_TWIN` rename folded in. The output file was produced by the earlier version plus a rename pass. Re-running the saved program reproduces all 1,310 rows exactly, comparing objects with keys sorted.
- **s1.** The as-of dates are every placed date plus the literal `"2026-12-27"`. A cell's count at date D uses only legs dated strictly before D.
- **Summaries.** The programs, and the headline numbers each printed, are in `summaries.md`.

## Fields

| Field | Definition |
|---|---|
| `cell` (`cs`) | Sport, then `\|`, then class5. class5 is one of `PROT_YES`, `YES_PROP`, `NO_PROP`, `LINE_yes`, `LINE_no`. Ticket legs map `NO_CEIL` to `NO_PROP`, and `ML`/`TAIL` to `LINE_` plus the side suffix of the leg id. |
| `cell_prior_n` | Graded placed legs in the cell dated before the slate. |
| `NEW_CATEGORY` | `cell_prior_n < 30` and class ≠ `PROT_YES`. Shadow only, never a veto. |
| `PROT_FLOOR_OK` | For `PROT_YES` only: ask ≥ 0.96. `null` otherwise. |
| `PROT_SUB96` (tickets) | A `PROT_YES` leg with ask < 0.96. |
| `tight` / `tight_quote` | s4: `2*(ask-mid) <= 0.0501`. s6: `width_c <= 5`, where a missing width counts as 99 (wide). |
| `p_leg` | The mid on a tight quote, else `null`. |
| `model_gap` | `round4(cal_p − ask)`. `null` if `cal_p` is null. |
| `MODEL_GAP_WARN` | `model_gap ≥ 0.02` and ask ≥ 0.80. Logged only. |
| `MODEL_GAP_WARN5` | `model_gap ≥ 0.05` and ask ≥ 0.80. Logged only. |
| `clv_c` | `round2(100 * (last pre-game mid − entry ask))`, in cents. |
| `clv_b` | `neg` if `clv_c` ≤ −2, `pos` if ≥ 2, else `flat`. |
| `CLV_NEG` | `clv_c` ≤ −2. |
| `NEEDS_PROT_TWIN` | A standard YES player prop. It must be swapped for its `*PROT` twin before it goes on any Kalshi ticket. |
| `LIVE_EXCLUDED_SPORT` | NCAAB, or anything outside nba/nfl/nhl/ncaaf/mlb. NCAAB stays a research sport only. |

## Files

| File | What it is |
|---|---|
| `s1_cell_state.jq` to `s6_forward_seed.jq` | Stage programs, each exactly as run |
| `summaries.md` | Summary programs and their headline outputs |
| `s1_cell_state.jsonl`, `s2_wf_placed.jsonl`, `s3_trk26.jsonl`, `s3_trk_dec03_25.jsonl`, `s4_trk_flags.jsonl`, `s5_ticket_replay.jsonl`, `shadow_legs_2026-12-27.jsonl` | Stage outputs |
| `cla286_niche_repo_shadow.py` | Stdlib-only port of s1, s2, s4, s5 and s6, plus `postmortem_fill` and `gap_summary` (CR1). CLI subcommands: `cell-state`, `wf-placed`, `trk-flags`, `tickets`, `seed`, `summary` |
| `test_cla286_niche_repo_shadow.py` | unittest: fixture parity with jq, threshold edge cases, jq-semantics helpers, a safety check on imports |
| `tests/fx_s1_in.jsonl` | 36 rows: 35 placed and 1 tracked. Exercises the 29 versus 30 crossing, `PROT_YES` at 0.95 and 0.96, and a tracked row that must be ignored |
| `tests/fx_s1_expected.jsonl` | 6 rows: jq s1 output, which is also the state input for s2, s5 and s6 |
| `tests/fx_s2_expected.jsonl` | 35 rows: jq s2 output from `cat fx_s1_expected fx_s1_in` |
| `tests/fx_s4_in.jsonl`, `tests/fx_s4_expected.jsonl` | 12 rows in, 10 out (2 are dropped for a null ask or first ask). Widths 5c and 6c, CLV −2.00, +2.00 and −1.99, null `cal_p`, gaps 0.02 and 0.05, asks 0.79 and 0.80 |
| `tests/fx_s5_in.jsonl`, `tests/fx_s5_expected.jsonl` | 4 tickets: one with NEW_CATEGORY plus ML and TAIL legs, one with a `PROT` 0.95 leg, one clean, one on a slate with no state |
| `tests/fx_s6_in.jsonl`, `tests/fx_s6_expected.jsonl` | 8 candidates: NCAAB, `PROT_YES` 0.95 and 0.96, wide (6c), null width, a YES_PROP needing a twin, NO_PROP gaps of 0.05 and 0.02 (the 0.02 one at width exactly 5) |
| `tests/fx_summary_in.json`, `tests/fx_summary_expected.json` | A 3-row hand example for `gap_summary`: CR1 SE 26.67, CR0 SE 18.86, and a single-cluster case |

## How to run

```bash
# jq stages: paste each .jq body inline (see the table above).
# When Python is allowed:
python3 -I -m unittest /workspace/master-betting/research/claude_architect/reports/CLA-286_scripts/test_cla286_niche_repo_shadow.py
python3 -I /workspace/master-betting/research/claude_architect/reports/CLA-286_scripts/cla286_niche_repo_shadow.py seed \
  research/claude_architect/reports/CLA-286_scripts/s1_cell_state.jsonl \
  research/claude_architect/reports/CLA-276_scripts/shadow_legs_2026-12-27.jsonl > /tmp/seed.jsonl
python3 -I .../cla286_niche_repo_shadow.py summary research/claude_architect/reports/CLA-286_scripts/s2_wf_placed.jsonl \
  --price a --cluster d --flag NEW_CATEGORY --cr0
```

The `summary` subcommand covers all rows, optionally filtered to rows where a flag is true. The date window filters used in `summaries.md`, such as `di >= 10` and the Dec 26 split, must be applied before calling it.

## jq-semantics points the port mirrors

These came out of the desk-check.

- **Rounding.** `round` is half away from zero, done through a helper; Python's banker's `round` is not used. `(0.85−0.80)*10000` gives 499.99999999999943, which rounds to 500. `100*(0.88−0.90)*100` rounds to −200.
- **Null ordering.** null < false < true < numbers < strings, so `null < 30` is true and `null >= 0.96` is false. Missing state gives n = 0 by `//`. A missing `n` inside a state row would compare as null and set NEW_CATEGORY true.
- **`//`.** Treats both null and false as missing. `width_c: 0` stays 0.
- **`+` with null.** `null + "|"` is `"|"`. `add` on an empty list is null, and `exp_misses_ask` on a zero-leg ticket raises an error in both.
- **`inside`.** On strings it tests for a substring, so `["nf"] | inside(["nfl"])` is true. The port does the same. It is harmless for real sport codes.
- **`group_by` and `unique`.** Both sort in jq order and keep the original order within a group. Float sums are folded in that order.
- **Null legs.** `.legs[]` on a null `legs` errors in jq, so the port raises `TypeError`. An earlier draft silently used `[]`; that was fixed.

Cosmetic difference only: the port's rounding returns floats, so it prints `1.0` where jq prints `1`. The tests compare parsed values with a tolerance of 1e-9.
