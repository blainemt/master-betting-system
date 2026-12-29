# CLA-235 small scoring passes (as run, single-line jq)

`OUT` = `research/claude_architect/reports/CLA-235_scripts`. Each block is the program body; inputs are named above it.

## Miss tags on walk-forward floor misses

Inputs: `cat OUT/feat235.jsonl OUT/wf235.jsonl | jq -s -c '<body>'`

```
(map(select(has("fa5"))) | reduce .[] as $r ({}; .[$r.g + "|" + $r.id] = $r)) as $F | map(select(has("p0") and .rg == "floor" and .p0 >= 0.90 and .k5)) | group_by(.g + "|" + .id) | map(max_by(.k)) | map(. as $r | $F[$r.g + "|" + $r.id] as $f | {tier: $r.tier, tag: (if $r.y == 1 then "hit" elif $f.min < 0.75 * $f.min20 then "minutes" elif ($f.t_fa / $f.min) < 0.75 * ($f.fga20 / $f.min20) then "volume" elif ($f.t_fa >= 8 and ($f.t_sc / $f.t_fa) <= $f.scs - 0.10) then "role" else "efficiency" end)}) | {n: length, misses: (map(select(.tag != "hit")) | length), by_tag: (map(select(.tag != "hit")) | group_by(.tag) | map({tag: .[0].tag, n: length})), by_tier: (group_by(.tier) | map({tier: .[0].tier, n: length, hit: (map(select(.tag == "hit")) | length), minutes: (map(select(.tag == "minutes")) | length), volume: (map(select(.tag == "volume")) | length), role: (map(select(.tag == "role")) | length), efficiency: (map(select(.tag == "efficiency")) | length)}))}
```

## Role drift on real legs (`drift_real_legs.json`)

Inputs: `cat OUT/feat235.jsonl research/claude_architect/reports/CLA-145_scripts/legs145.jsonl | jq -s -c '<body>'`

```
def cs(f; g): length as $n | ((map(f) | add) / $n) as $m | (group_by(g) | map((map(f) | add) - length * $m)) as $dd | ($dd | length) as $C | [$m, (if $C < 2 then null else ((($dd | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n) end)]; def r4: if . == null then null else (. * 10000 | round) / 10000 end; def dg: if .dr >= 0.05 then "c up" elif .dr <= (0 - 0.05) then "a down" else "b flat" end; def st: {n: length, np: (map(.id) | unique | length), nd: (map(.d) | unique | length), ask: (map(.ask) | add / length | r4), hit: (map(.hit) | add / length | r4), d_date: (cs(.hit - .ask; .d) | map(r4)), d_player: (cs(.hit - .ask; .id) | map(r4)), b_ask: (map((.ask - .hit) * (.ask - .hit)) | add / length | r4)}; (map(select(has("fa5"))) | reduce .[] as $r ({}; .[$r.g + "|" + $r.id] = $r)) as $F | map(select(has("gid") and .bid != null and (.ask - .bid) < 0.05 and .um != null and .ask >= 0.90)) | map(. as $l | $F[$l.gid + "|" + $l.id] as $f | select($f != null and $f.scs5 != null) | $l + {dr: ($f.scs5 - $f.scs)}) | {n: length, by: (group_by([.mk, .side, dg]) | map({mk: .[0].mk, side: .[0].side, g: (.[0] | dg)} + st))}
```

## Creation tiers on one rung per player-game (`tier_one_row.json`)

Input: `jq -s -c '<body>' OUT/wf235.jsonl`

```
def cs(f; g): (as above); def r4: (as above); def st: {n: length, np: (map(.id) | unique | length), hit: (map(.ys) | add / length | r4), mp0: (map(.ps0) | add / length | r4), mp2: (map(.ps2) | add / length | r4), d_date: (cs(.ys - .ps0; .d) | map(r4)), d_player: (cs(.ys - .ps0; .id) | map(r4)), b0: (map((.ps0 - .ys) * (.ps0 - .ys)) | add / length | r4), b2: (map((.ps2 - .ys) * (.ps2 - .ys)) | add / length | r4)}; map(. + {ps0: (if .rg == "floor" then .p0 else 1 - .p0 end), ps2: (if .rg == "floor" then .p2 else 1 - .p2 end), ys: (if .rg == "floor" then .y else 1 - .y end)}) | map(select(.ps0 >= 0.90)) | {floor_any: (map(select(.rg == "floor")) | group_by(.g + "|" + .id) | map(max_by(.k)) | group_by(.tier) | map({tier: .[0].tier} + st)), floor_k5: (map(select(.rg == "floor" and .k5)) | group_by(.g + "|" + .id) | map(max_by(.k)) | group_by(.tier) | map({tier: .[0].tier} + st)), ceil_any: (map(select(.rg == "ceil")) | group_by(.g + "|" + .id) | map(min_by(.k)) | group_by(.tier) | map({tier: .[0].tier} + st)), ceil_k5: (map(select(.rg == "ceil" and .k5)) | group_by(.g + "|" + .id) | map(min_by(.k)) | group_by(.tier) | map({tier: .[0].tier} + st)), floor_k5_all: (map(select(.rg == "floor" and .k5)) | group_by(.g + "|" + .id) | map(max_by(.k)) | st), ceil_k5_all: (map(select(.rg == "ceil" and .k5)) | group_by(.g + "|" + .id) | map(min_by(.k)) | st)}
```

## Dabble points legs (`dabble_points_check.json`)

Inputs: `cat OUT/pg235.jsonl OUT/u235.json OUT/ladder_weights.json research/claude_architect/reports/CLA-088_scripts/legs_u.jsonl | jq -s -c '<defs_features.jq> <defs_ladder.jq> <body>'`. The run used a `feats` trimmed to the fields below; the full definition gives the same values for them.

```
def nk: ascii_downcase | gsub("[^a-z]"; ""); def r4: if . == null then null else (. * 10000 | round) / 10000 end; (map(select(has("fa")))) as $H | (map(select(has("final_counts")))[0]) as $U | (map(select(has("folds")))[0]) as $W | (map(select(has("slip") and .lg == "nba" and .stat == "points" and .hit != null))) as $L | ($H | group_by(.n | nk) | reduce .[] as $a ({}; .[$a[0].n | nk] = ($a | sort_by(.dt)))) as $PN | [$L[] | . as $l | (($PN[$l.player | nk] // []) | map(select(.d < $l.date))) as $h | (($l.line + 0.5) | floor) as $k | (if $l.side == "more" then "yes" else "no" end) as $side | if ($h | length) < 8 then {m: false, d: $l.date, side: $side, hit: $l.hit} else ((([$U.dates | to_entries[] | select(.key >= $l.date)] | sort_by(.key) | .[0].value) // $U.final)) as $u | feats($h; $u) as $f | if ($f.min20 < 15 or $f.fa20 < 60) then {m: false, d: $l.date, side: $side, hit: $l.hit} else (if $l.date < "2026-11-11" then null elif $l.date <= "2026-11-17" then 1 elif $l.date <= "2026-12-07" then 2 elif $l.date <= "2026-12-15" then 3 else 4 end) as $b | region($f; $k) as $rg | (if ($rg == null or $b == null or $f.um == null or $f.scm == null) then null else (dot($W.folds[$rg + "|" + ($b | tostring)].w0; xvec($f; $k)) | sig) end) as $p0 | {m: true, d: $l.date, pl: $l.player, side: $side, line: $l.line, k: $k, hit: $l.hit, actual: $l.actual, pm: $l.pm, tier: tier($f), scs: $f.scs, z: zk($f; $k), rg: $rg, p0s: (if $p0 == null then null elif $side == "yes" then $p0 else 1 - $p0 end), in16: $l.in16} end end] | {n: length, matched: (map(select(.m)) | length), dates: (map(.d) | [min, max]), matched_dates: (map(select(.m) | .d) | unique | length), by_side: (map(select(.m)) | group_by(.side) | map({side: .[0].side, n: length, hit: (map(.hit) | add / length | r4)})), by_tier: (map(select(.m)) | group_by(.tier) | map({tier: .[0].tier, n: length, hit: (map(.hit) | add), rate: (map(.hit) | add / length | r4)})), z: (map(select(.m) | .z) | sort | {min: (.[0] | r4), med: (.[(length / 2 | floor)] | r4), max: (.[-1] | r4)}), in_region: (map(select(.m and .rg != null)) | length), with_p0: (map(select(.m and .p0s != null)) | {n: length, hit: (map(.hit) | add), mp0: (if length == 0 then null else (map(.p0s) | add / length | r4) end)}), pm: (map(select(.m and .pm != null)) | {n: length, hit: (map(.hit) | add / length | r4), mean_pm: (map(.pm) | add / length | r4), brier_pm: (map((.pm - .hit) * (.pm - .hit)) | add / length | r4)})}
```

## Dec 26 pooled table

Input: `jq -s -c '<body>' OUT/fwd_dec26.jsonl`

```
def r4: if . == null then null else (. * 10000 | round) / 10000 end; map(select(.m and .ask != null)) | {n: length, players: (map(.id) | unique | length), a90: (map(select(.ask >= 0.90)) | {n: length, ask: (map(.ask) | add / length | r4), hit: (map(.y) | add / length | r4), hits: (map(.y) | add)}), pts90_by_tier: (map(select(.ask >= 0.90 and .mkt == "pts")) | group_by(.tier) | map({tier: .[0].tier, n: length, hits: (map(.y) | add), ask: (map(.ask) | add / length | r4)})), all_tier: (group_by(.tier) | map({tier: .[0].tier, n: length, hits: (map(.y) | add), ask: (map(.ask) | add / length | r4), b_ask: (map((.ask - .y) * (.ask - .y)) | add / length | r4)})), lad_all: (map(select(.p0s != null)) | {n: length, hit: (map(.y) | add / length | r4), ask: (map(.ask) | add / length | r4), mp0: (map(.p0s) | add / length | r4), mp2: (map(.p2s) | add / length | r4), b_ask: (map((.ask - .y) * (.ask - .y)) | add / length | r4), b_p0: (map((.p0s - .y) * (.p0s - .y)) | add / length | r4), b_p2: (map((.p2s - .y) * (.p2s - .y)) | add / length | r4)})}
```
