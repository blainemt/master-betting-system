# CLA-732 scripts and extracts

Support files for `../cla-732_failure_mode_and_post_mortem_review_findings.md`. Computed on Dec 28, 2026, between 8:35 and 8:45 AM PT with single-line inline `jq` (the runner refuses `python3`). No database, parquet file, network call, RFQ or order. Only slate dates ≤ 2026-12-26 were read from `legs_all.jsonl`. Cash-out rows were read for 5 named tickets only.

## Build order

1. **`pl732.jsonl`**: `cat CLA-206_scripts/tl2.jsonl CLA-715_scripts/placed_paths.jsonl research/loss_autopsy/legs_all.jsonl | jq -n -c 'reduce inputs …'`. This dispatches on `has("tag") and has("tk")` (tl2 timestamp), `has("mg")` (tracker path) and `has("combo")` (graded leg, `slate_date <= "2026-12-26"`, result hit/miss). Placement time comes from the leg's `placed` field when it has a `-08:00` time, otherwise from the tl2 ticket `ts`. The as-of quote is the last path row with `t <= pt`. The `-08:00` offset is rewritten to `-0800` before `strptime("%Y-%m-%dT%H:%M:%S%z")|mktime`, as in CLA-715.
2. **`wf732.jsonl`**: dedupe with `group_by(.l) | map(sort_by(.pt // 0) | .[0])`. Class `k = sport|type|band`. For each date index i ≥ 1, the training set is legs with `d < D[i]`. `fit` is a 4-step Newton logit shift; it is shrunk to the pooled shift with m = 50. The LTT z is `(H − Σa + 0.5)/sqrt(Σa(1−a))`, with `pl = 0.5*erfc(−z/√2)`, and `blk = ntr ≥ 20 and pl ≤ 0.10/K`.
3. **`tix732.jsonl`**: `cat wf732 pl732 tl2 | jq -n` joins leg features by `l` and stake by `tk`. `win` = all graded legs hit (held outcome).
4. **`q2_rules.jsonl`**: the `drop($r)` dispatcher over 10 rules. `rescued_exp = Σ(A_keep − A)` on fully priced tickets. The kill test runs on tickets with kept legs all hit and dropped legs all priced, with `p = 1 − Π a_drop`.
5. **`q3_kill_placebo.jsonl`**: the same kill test, plus `_inc` variants applied to non-hand legs, plus an ask-matched placebo. For each dropped leg it greedily picks the kept leg with the nearest ask, without replacement; the placebo set needs `|P| = |D|`. Trap fixed during the run: a `kt()` that returns `empty` inside an object constructor silently deletes the row, so return `null` and filter afterwards.
6. **`q4`, `q5`, `q6`**: weighting gaps (`wg(w) = Σ(y−a)w/Σw` by count on unique legs, by copy, and by stake), within-ticket AUC over (miss, hit) pairs on losing tickets, favourite slices, near-miss attribution, and the Dec 25–26 forward split.

## Check values

- `pl732`: 10,202 rows; 265 ticket ids (`tk`); 3,873 + 231 legs with an as-of quote.
- `wf732`: 5,019 rows, 16 test dates. All: hit 0.8623, ask 0.8704; Brier ask 0.1130, shift 0.1134.
- `q2` hand rule: 160 tickets affected, 2,804 legs, kill 27 vs 22.871 (z 2.774).
- `q6`: `*PROT` < 96c on Dec 25–26: 259 unique legs, hit 0.834, ask 0.884.
