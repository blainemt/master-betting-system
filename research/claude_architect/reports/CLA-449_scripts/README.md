# CLA-449 scripts (post-mortem: MLB umpire called-strike tendency)

Every pass is an inline single-line `jq` program run from the repo root on 2026-12-27 between 22:32 and 22:50 PST. No SQLite database was opened, no Python was run, and no file outside this folder and the report was written. All inputs are 2026 MLB regular-season games (2026-03-25 to 2026-09-27), well before the sealed Dec 27+ holdout.

## Inputs (read-only)

- `research/claude_architect/reports/CLA-355_scripts/st355.jsonl`: 4,423 starter rows, each with the safest and tightest 2026 Kalshi strikeout floor and NO-ceiling quotes, the result, the plate umpire (`hp`), `z` = `csae_z` (shrunk called strikes above expected per game, frozen at the 2025-12-31 seed and so leak-free for 2026), and the tier. Tiers are P (z ≥ 0.4307), H (z ≤ −0.4307), N (between), U0 (no assignment), U1 (unqualified) and X (no game row). Join verified by CLA-355: 4,020 of 4,020 z values and 4,423 of 4,423 umpire ids match.
- `research/claude_architect/reports/CLA-289_scripts/replay2026_games.jsonl`: per-game umpire rating rows (2,375 games).
- `research/claude_architect/reports/CLA-260_scripts/shadow_ump_legs_replay2026.jsonl`: maps ticker game codes to `game_pk`.
- `data/real_kalshi_combos.jsonl` and `research/loss_autopsy/counterfactuals_all.jsonl`: placed-ticket ledgers.

## Outputs

| File | Content |
|---|---|
| `legs449.jsonl` | 11,962 leg rows, one per class per starter. Classes: F = safe YES floor, T = tight YES floor, C = safe NO ceiling, D = tight NO ceiling. For NO ceilings, `ask` and `mid` are the NO-side prices and `y = 1` means NO won. |
| `res_a_inventory.jsonl` | Hit rate, mid, hit − mid (`e`, in points), date-clustered SE and misses, by class, ask threshold and tier. |
| `res_b_veto_cf.jsonl` | Two-sided leg counterfactuals for rules R1–R6 on train (Mar–Jun) and test (Jul–Sep) halves. |
| `res_c_tickets.jsonl` | Simulated daily 3- and 5-leg tickets: the top legs by mid, one per game, with and without each veto. |
| `res_d_brier_wf.jsonl` | Slope `b` fitted on the train half and applied to the test half: Brier of the mid against the mid plus `b·z`. |

## Programs

Build the leg extract:

```
jq -c '. as $s | [ (if .safe then {cls:"F", leg:.safe} else empty end), (if .tight then {cls:"T", leg:.tight} else empty end), (if .csafe then {cls:"C", leg:{r:.csafe.r, ask:.csafe.na, mid:.csafe.nm, y:.csafe.y}} else empty end), (if .ctight then {cls:"D", leg:{r:.ctight.r, ask:.ctight.na, mid:.ctight.nm, y:.ctight.y}} else empty end) ] | .[] | {d:$s.date, m:$s.date[0:7], gp:$s.gp, pid:$s.pid, cls, r:.leg.r, ask:.leg.ask, mid:.leg.mid, y:.leg.y, z:$s.z, tier:$s.tier, hp:$s.hp, gpr:$s.gpr}' research/claude_architect/reports/CLA-355_scripts/st355.jsonl > research/claude_architect/reports/CLA-449_scripts/legs449.jsonl
```

The inventory (`res_a`), veto counterfactual (`res_b`), ticket simulator (`res_c`) and Brier pass (`res_d`) are the exact one-line commands shown in report sections 4–7, in Appendix A. Shared helpers:

- `cl`: n, misses, hit %, `e` = mean(y − mid) in points, and the date-clustered SE `sqrt(G/(G−1) · Σ_g (Σ_i∈g (e_i − ē))²) / n`.
- `isv($id)`: veto predicates. R1 = floor in H; R2 = floor with z ≤ −1; R3 = NO ceiling in P; R4 = NO ceiling with z ≥ 1; R5 = NO ceiling with an unqualified umpire (U1); R6 = floor with an unrated umpire (U0/U1/X).
- `pick($k)`: per date, keep the highest-mid leg per game, then take the top `k` by mid (ties broken by lower ask, then game_pk).

Placed-ticket umpire join (report section 2):

```
cat research/claude_architect/reports/CLA-289_scripts/replay2026_games.jsonl research/claude_architect/reports/CLA-260_scripts/shadow_ump_legs_replay2026.jsonl | jq -c -n 'reduce inputs as $r ({g:{},m:{}}; if $r.kind == "shadow_game" then (if $r.slate_date == "2026-09-23" then .g[($r.pk|tostring)] = {hp: $r.hp, z: $r.csae_z, q: $r.qualified, src: $r.assign_src, gp: $r.games_prior} else . end) elif ($r.slate_date == "2026-09-23") then .m[($r.ticker | split("-")[1] | .[7:])] = ($r.game_pk|tostring) else . end) | . as $s | $s.m | to_entries | map({code: .key, pk: .value, u: $s.g[.value]}) | .[]'
```
