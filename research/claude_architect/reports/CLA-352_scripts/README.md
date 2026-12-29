# CLA-352 scripts and extracts

Run on 2026-12-27 from the repo root. `python3 <script>` and `jq -f <file>` are both refused in this runner, so each `.jq` file here was pasted as an inline single-quoted `jq` program (comments removed). The files are the record of what ran. No SQLite database was opened.

`D` = `research/claude_architect/reports/CLA-352_scripts`, `C121` = `research/claude_architect/reports/CLA-121_scripts`. Type paths in full; shell variables and `cd … && … > file` are refused.

| Stage | Command shape | Output |
|---|---|---|
| 1 | `cat C121/wf_ceiling.json C121/wf_floor.json C121/feat.jsonl \| jq -c -n '<stage1_games.jq>' > D/g352.jsonl` | 6,352 games |
| A | `jq -c -s '<stage_a_rule_replay.jq>' D/g352.jsonl` | `res_a_rule_replay.jsonl` |
| B | `jq -c -s '<stage_b_dependence.jq>' D/g352.jsonl` | `res_b_dependence.json` |
| C | `jq -c -s '<stage_c_capacity.jq>' D/g352.jsonl` | `res_c_capacity.json` |
| D | `jq -c -s '<stage_d_rungs.jq>' D/g352.jsonl` | `res_d_rungs.jsonl` |
| E | `jq -c -s '<stage_e_park_split.jq>' D/g352.jsonl` | `res_e_park_split.json` |
| F | `jq -c -s '<stage_f_absolute_strikes.jq>' D/g352.jsonl` | `res_f_absolute_strikes.jsonl` |
| R | `jq -c -s '<stage_r_shadow_rows.jq>' D/g352.jsonl` | `shadow_rules_2025.jsonl` (1,649 rows) |

## `g352.jsonl` fields

`pk`, `y` season, `d` date, `v`/`vn` venue, `roof` (closed or dome), `T` °F, `ws` mph, `wo` signed wind out (+ out, − in, 0 otherwise), `dh`, `tl` closing total, `tp` closing over probability, `tot` final total, `rh`/`ra` home and away runs, `half` (close ends in .5), `wc` wind class (`roof`, `out10`, `in10`, `out_lt10`, `in_lt10`, `calm_cross`), `pc[k-6]` = M0 P(total > floor(close + k)) for k = 6..9, `pf[k-5]` = M0 P(total <= floor(close - k)) for k = 5..7. `pc` and `pf` are null for 2023 (no earlier season to fit on).

## Checks

- Mean of `pc` by season equals the stored CLA-121 fold means: 0.06652084 (2024), 0.06605842 (2025). Mean of `pf` 2024: 0.06076423.
- `shadow_rules_2025.jsonl` regrouped by leg class, tier and flag reproduces stage D's 2025 test column (for example NO Over k = 7: 92.60% on 1,649 games, 90.96% on the 188 flagged).

## Definitions

- Ceiling leg at k: NO Over floor(close + k) + 0.5; bust when total > floor(close + k). Floor leg at k: YES Over floor(close - k) + 0.5; miss when total <= floor(close - k).
- Date-clustered z of an excess: sum(h - q) / sqrt(sum over dates of (sum within date of (h - q))^2).
- Same-date pair correlation: sum over dates of ((sum z)^2 - sum z^2) / 2, divided by the number of pairs; SE = sqrt(sum over dates of that date's pair sum squared) / pairs.
- The wind label is the first-pitch observation, not a forecast.

## Traps met

- Inside an object literal, `X as $v | f` must be wrapped in parentheses, or jq reports "unexpected as".
- `feat.jsonl` field `as` (away score) is a jq keyword: read it as `.["as"]`.
- A fixed rung k is 0.5 run farther from an integer close than from a half-run close, and M0's half-run term is worth about one full rung. Compare tiers from the k table and from M0 before trusting either on integer closes.
