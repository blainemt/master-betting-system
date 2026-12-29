# CLA-355 scripts (MLB-06 leg rules, umpire called-strike tendency)

All passes are inline single-line `jq` run from the repo root. No SQLite was opened, and no Python was run (the runner refuses `python3`). Paths are relative to `research/claude_architect/reports/`.

## Inputs

- `CLA-351_scripts/starters351.jsonl`: 2026 starter rows with the safest and tightest floor and ceiling quotes and results.
- `CLA-289_scripts/replay2026_games.jsonl`: per-game plate umpire (`hp_id`) and `csae_z`, frozen at the 2025-12-31 seed.
- `st355.jsonl` / `q50_355.jsonl`: the join of the two, built by the earlier attempt of this brief.
  - Verified: `z == csae_z` on 4,020 of 4,020 rated rows, and `hp == hp_id` on 4,423 of 4,423.
  - Tiers: P (z ≥ 0.4307), H (z ≤ −0.4307), N (in between), U0 (no assignment), U1 (unqualified), X (no game row).

## Verification of the join (section 2)

```
cat CLA-289_scripts/replay2026_games.jsonl CLA-355_scripts/st355.jsonl | jq -s -c '(map(select(.kind == "shadow_game")) | reduce .[] as $g ({}; .[($g.pk|tostring)] = $g)) as $G | map(select(.kind == null)) | map(. as $s | $G[($s.gp|tostring)] as $g | {tier, z, gz: $g.csae_z, hp, ghp: $g.hp_id}) | {n: length, zmatch: (map(select(.z != null and .z == .gz)) | length), hpmatch: (map(select(.hp == .ghp))|length)}'
```

## Pass v1: tier, extreme, half-season and calibration cells, plus the month-ahead walk-forward (sections 4.1–4.3)

The full one-line program is the command that produced `res_v1_cells_wf.jsonl`.

- The leg constructor is `legs($k; $ak; $mk; $thr)`, with these classes:
  - safe floor at ask ≥ 0.90, 0.93 and 0.96;
  - tight floor at ask ≥ 0.90;
  - safe and tight NO ceiling at NO ask ≥ 0.90.
- `cse` is the date-clustered SE of the mean of `e = y − mid`.
- `wf`: for month M, `b = Σ e·z / Σ z²` over rated legs before M, then `p2 = clip(mid + b·z, 0.01, 0.995)`. The output `dd = (y − p2)² − e²` is averaged and clustered by date.

## Other passes

- **Unrated breakdown (section 4.8):** U0, U1 and X cells; U by month; U0 ceilings; U0 floors by half-season; floors with `gpr < 40` (this set includes U1).
- **Side pick (section 4.4):** over `q50_355.jsonl`. Take YES if z > 0, else NO; compare with the higher-mid side.
- **Pair check (section 4.5):** 523 opposing-starter floor pairs; 163 in |z| ≥ 1 games, 179 in P, 156 in H. These match `res_c_dependence.jsonl`.
- **Worked example (section 6.1):** `fixture_legs_20260925.jsonl` → stage U → `shadow_tags_20260925.jsonl`, then neutral, H-veto and umpire-first top-4 blocks.

## Stage programs

- `stage_u_ump_tag.jq`: per-leg shadow tag, schema `cla355.mlb06.ump_tag.v1`. Run it by pasting the body inline: `jq -c '<body>' legs.jsonl`.
- `stage_l_lint355.jq`: ticket lint, schema `cla355.mlb06.lint.v1`. `fixture_tickets.jsonl` produces `golden_lint355.jsonl` (7 tickets: 5 BLOCK, 1 WARN, 1 PASS).

`jq -f` is refused in the runner, so the `.jq` files were checked by running their bodies inline.
