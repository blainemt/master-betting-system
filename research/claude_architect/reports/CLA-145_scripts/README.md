# CLA-145 extracts and programs

Built 2026-12-26 with single-line `jq` only (Python and DuckDB are refused in the parallel runner). Read-only on `data/` and on other reports' extracts. No SQLite, no parquet, no network. Each command was run by hand from the repo root. `OUT` = `research/claude_architect/reports/CLA-145_scripts` (the real commands used absolute paths).

## Files

| File | Rows | Content |
|---|---:|---|
| `sh145.jsonl` | 344 | Per game: `g`, `dt` (ESPN tip time, UTC), `teams`, `sh` = one array per field-goal attempt: `[shooter_id, team_id, ESPN type text, points attempted, made, assisted, blocked, period]` |
| `u145.json` | 1 object | As-of league table: Pacific date -> ESPN shot type -> unassisted share of makes in all games on earlier dates (null until the type has 30 makes; tips, putbacks, heaves excluded) |
| `pg145.jsonl` | 7,578 | Per player-game: box line from `CLA-140_scripts/pg140.jsonl` plus `fa` attempts, `fm` makes, `am` assisted makes, `ta`/`tm` tip and putback attempts/makes, `um` unassisted non-tip makes, `a3`/`m3`/`um3` threes, `mx` misses by type, `kx` makes by type, `mx3` missed threes by type |
| `feat145.jsonl` | 2,862 | Strictly-prior features per player-game (8+ earlier games, 15+ mean minutes and 60+ attempts in the last 20 games) |
| `oof_floor.jsonl` | 4 + 3,555 | Fold-weight rows (`has("fold")`), then out-of-fold points rung rows with `z <= -0.7` |
| `oof_ceil.jsonl` | 4 + 8,445 | Same for `0.7 <= z <= 4` |
| `legs145.jsonl` | 9,892 | Real Kalshi NBA legs from `CLA-053_scripts/nba_panel_box.jsonl` (`j == "ok"`) joined to `feat145` on game id + name key |
| `cla145_self_created_twin.py` | | Python port of the twin, features and shadow row. **Not executed** (Python is refused in this runner) |

`feat145` fields: `np` earlier games, `n20` games in window, `m20` mean points, `sdp` SD of points, `min20`, `l3` mean minutes last 3, `str` start share last 5, `fga20`, `fta20`, `tp20`, `a3sh` threes share of attempts, `scs` the twin, `um` unassisted share of non-tip makes (the free proxy), `scd` descriptor-only twin, `scm` self-created share of non-tip misses, `tipsh`, `sc36` self-created attempts per 36, `sc3s` self-created share of threes (null under 20 threes), `scsS` season-to-date twin, `fa20` window attempts. Tonight (never features): `min`, `pts`, `tpm`, `fga`, `t_fa`, `t_sc`, `t_um`, `t_nm`.

## 1. `sh145.jsonl`

```
cat data/raw/nba_v2/summary/*.json | jq -c 'def tx: (.text // ""); def pa: (.pointsAttempted // (if (tx | test("free throw")) then 1 elif (tx | test("three point")) then 3 else 2 end)); {g: .header.id, dt: .header.competitions[0].date, teams: [.header.competitions[0].competitors[] | {tid: .team.id, a: .team.abbreviation, ha: .homeAway, s: ((.score // "0") | tonumber)}], sh: [.plays[] | select(.shootingPlay == true and pa >= 2) | [(.participants[0].athlete.id // null), (.team.id // null), .type.text, pa, (if .scoringPlay == true then 1 else 0 end), (if (.scoringPlay == true and (tx | test(" assists"))) then 1 else 0 end), (if (tx | test("blocks")) then 1 else 0 end), .period.number]]}' > OUT/sh145.jsonl
```

## 2. `pg145.jsonl` and `u145.json`

```
jq -s -c 'def tip: (.[2] | test("Tip|Putback")); def ok: map(select(.[0] != null and (.[2] | test("Heave|No Shot") | not))); def cnt: (group_by(.[2]) | map({key: .[0][2], value: length}) | from_entries); (map(select(has("sh")))) as $G | (map(select(has("sh") | not))) as $P | (reduce $G[] as $g ({}; .[$g.g] = ($g.sh | ok | group_by(.[0]) | map({key: .[0][0], value: {fa: length, fm: (map(.[4]) | add), am: (map(.[5]) | add), ta: (map(select(tip)) | length), tm: ((map(select(tip) | .[4]) | add) // 0), um: (map(select((tip | not) and .[4] == 1 and .[5] == 0)) | length), a3: (map(select(.[3] == 3)) | length), m3: (map(select(.[3] == 3 and .[4] == 1)) | length), um3: (map(select(.[3] == 3 and .[4] == 1 and .[5] == 0)) | length), mx: (map(select((tip | not) and .[4] == 0)) | cnt), kx: (map(select((tip | not) and .[4] == 1)) | cnt), mx3: (map(select(.[3] == 3 and .[4] == 0)) | cnt)}}) | from_entries))) as $L | $P[] | del(.c) + ($L[.g][.id] // {fa: 0, fm: 0, am: 0, ta: 0, tm: 0, um: 0, a3: 0, m3: 0, um3: 0, mx: {}, kx: {}, mx3: {}})' OUT/sh145.jsonl CLA-140_scripts/pg140.jsonl > OUT/pg145.jsonl

jq -s -c 'def pd: ((.dt[0:16] + ":00Z") | fromdateiso8601 - 28800 | todate | .[0:10]); map({d: pd, sh: (.sh | map(select(.[0] != null and (.[2] | test("Heave|No Shot|Tip|Putback") | not))))}) | group_by(.d) | reduce .[] as $grp ({acc: {}, u: {}}; .acc as $acc | .u[$grp[0].d] = ($acc | map_values(if .m >= 30 then ((.m - .a) / .m * 10000 | round) / 10000 else null end)) | reduce ($grp[].sh[]) as $s (.; .acc[$s[2]].m += $s[4] | .acc[$s[2]].a += $s[5])) | .u' OUT/sh145.jsonl > OUT/u145.json
```

Checks: 7,578 player-games; play-by-play attempts equal box FGA on 7,548 rows and are within one on 7,577 (60,260 vs 60,263 in total); makes equal on 7,576. 26,129 non-tip makes, 8,047 unassisted; 2,782 tip and putback attempts. End-of-period heaves (329) are team attempts under the current scoring rule and are not in the player box.

## 3. `feat145.jsonl`

```
jq -s -c 'def mean: if length == 0 then null else add / length end; def sm(f): (map(f // 0) | add) // 0; def sd: if length < 2 then 0 else (mean) as $m | ((map((. - $m) * (. - $m)) | add) / (length - 1) | sqrt) end; (map(select(has("g") | not))[0]) as $U | map(select(has("g"))) | group_by(.id) | map(sort_by(.dt) | . as $a | range(0; length) as $i | $a[$i] as $c | ($a[0:$i]) as $h | select(($h | length) >= 8) | ($U[$c.d] // {}) as $u | def wt: (to_entries | map(.value * ($u[.key] // 0.3)) | add) // 0; ($h[-20:]) as $w | ($w | length) as $n | ($w | sm(.min)) as $M | ($w | sm(.fa)) as $FA | select($M / $n >= 15 and $FA >= 60) | ($w | sm(.um)) as $UM | ($w | sm(.mx | wt)) as $SX | ($w | sm(.kx | wt)) as $KX | ($w | sm(.fm - .tm)) as $NM | ($w | sm(.ta)) as $TA | ($w | sm(.a3)) as $A3 | ($h | sm(.fa)) as $FAS | {g: $c.g, d: $c.d, id: $c.id, nm: $c.n, t: $c.t, opp: $c.opp, pos: $c.pos, st: $c.st, min: $c.min, pts: $c.pts, tpm: $c.tpm, fga: $c.fga, np: ($h | length), n20: $n, m20: (($w | sm(.pts)) / $n), sdp: ($w | map(.pts) | sd), min20: ($M / $n), l3: ($h[-3:] | map(.min) | mean), str: ($h[-5:] | map(if .st then 1 else 0 end) | mean), fga20: ($FA / $n), fta20: (($w | sm(.fta)) / $n), tp20: (($w | sm(.tpm)) / $n), a3sh: ($A3 / $FA), scs: (($UM + $SX) / $FA), um: (if $NM > 0 then $UM / $NM else null end), scd: (($SX + $KX) / $FA), scm: (if ($FA - $TA - $NM) > 0 then $SX / ($FA - $TA - $NM) else null end), tipsh: ($TA / $FA), sc36: (36 * ($UM + $SX) / $M), sc3s: (if $A3 >= 20 then (($w | sm(.um3)) + ($w | sm(.mx3 | wt))) / $A3 else null end), scsS: (if $FAS > 0 then (($h | sm(.um)) + ($h | sm(.mx | wt))) / $FAS else null end), fa20: $FA, t_fa: $c.fa, t_sc: ($c.um + ($c.mx | wt)), t_um: $c.um, t_nm: ($c.fm - $c.tm)}) | .[]' OUT/u145.json OUT/pg145.jsonl > OUT/feat145.jsonl
```

2,862 rows, 280 players, 35 dates (2026-11-04 to 2026-12-25).

## 4. Walk-forward fits (`oof_floor.jsonl`, `oof_ceil.jsonl`)

Helpers `clip`, `sig`, `mean`, `dot`, `solve`, `fit($rows; $K; $lam)` are copied unchanged from `CLA-117_scripts/README.md` section 4 (7 Newton steps, ridge 0.5 on every weight except the intercept). Body, on `feat145.jsonl` with `jq -s -c`; the two files differ only in the region filter (`select($z <= (0 - 0.7))` for floors, `select($z >= 0.7 and $z <= 4)` for ceilings):

```
map(select(.um != null and .scm != null)) | (map(.d) | unique) as $dates | ($dates | length) as $nd | (reduce range(0; $nd) as $i ({}; .[$dates[$i]] = (($i * 5 / $nd) | floor))) as $blk | [.[] | . as $r | (5, 10, 15, 20, 25, 30, 35, 40) as $k | (1.6 * (($r.m20 + 1) | sqrt)) as $s | (($k - 0.5 - $r.m20) / $s) as $z | select(REGION) | {g: $r.g, id: $r.id, nm: $r.nm, d: $r.d, b: $blk[$r.d], k: $k, m20: $r.m20, z: $z, pts: $r.pts, min: $r.min, y: (if $r.pts >= $k then 1 else 0 end), scs: $r.scs, um: $r.um, scm: $r.scm, x: [1, $z, ($z * $z), ((($r.m20 + 1) | log) - 2.6), ((($r.l3 - $r.min20) / 5) | clip(0 - 2; 2)), (($r.min20 - 28) / 8), ($r.sdp / $s - 1), $r.str], f1: ((($r.um - 0.28) / 0.18) | clip(0 - 3; 3)), f2: ((($r.scs - 0.275) / 0.13) | clip(0 - 3; 3)), f3: ((($r.scm - $r.um - 0.014) / 0.11) | clip(0 - 3; 3))}] as $legs | (range(1; 5) as $F | ($legs | map(select(.b < $F))) as $tr | ($legs | map(select(.b == $F))) as $te | fit($tr | map({x: .x, y}); 8; 0.5) as $w0 | fit($tr | map({x: (.x + [.f1]), y}); 9; 0.5) as $w1 | fit($tr | map({x: (.x + [.f2]), y}); 9; 0.5) as $w2 | fit($tr | map({x: (.x + [.f1, .f3]), y}); 10; 0.5) as $w3 | fit($tr | map({x: (.x + [.f2, (.f2 * .z)]), y}); 10; 0.5) as $w4 | ({fold: $F, ntr: ($tr | length), nte: ($te | length), w0: $w0, w1: $w1, w2: $w2, w3: $w3, w4: $w4}), ($te[] | del(.x) + {p0: (dot($w0; .x) | sig), p1: (dot($w1; (.x + [.f1])) | sig), p2: (dot($w2; (.x + [.f2])) | sig), p3: (dot($w3; (.x + [.f1, .f3])) | sig), p4: (dot($w4; (.x + [.f2, (.f2 * .z)])) | sig)}))
```

Every probability is P(points >= k). Arms: `p0` base, `p1` + free proxy, `p2` + twin, `p3` + free proxy + miss-side gap, `p4` + twin + twin x z. Five date blocks of seven dates; block 0 is train-only, so there are 28 test dates. Both fits ran one after the other in the background in under three minutes.

## 5. Scoring helpers

Date-clustered mean and standard error, clustered simple slope, and clustered multiple regression (inputs `{x: [...], y, c}`):

```
def cs(f): length as $n | ((map(f) | add) / $n) as $m | (group_by(.d) | map((map(f) | add) - length * $m)) as $dd | ($dd | length) as $C | [$m, ((($dd | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n)];
def slope(f; h): (map(f) | mean) as $mx | (map(h) | mean) as $my | (map((f - $mx) * (f - $mx)) | add) as $sxx | ((map((f - $mx) * (h - $my)) | add) / $sxx) as $b | (group_by(.d) | map(map((f - $mx) * ((h - $my) - $b * (f - $mx))) | add)) as $u | ($u | length) as $C | [$b, ((($u | map(. * .) | add) * $C / ($C - 1) | sqrt) / $sxx)];
def ols: (.[0].x | length) as $K | . as $R | ([range(0; $K) as $a | [range(0; $K) as $b | ($R | map(.x[$a] * .x[$b]) | add)]]) as $XX | ([range(0; $K) as $a | ($R | map(.x[$a] * .y) | add)]) as $Xy | solve($XX; $Xy) as $beta | ($R | group_by(.c) | map(. as $grp | [range(0; $K) as $a | ($grp | map(.x[$a] * (.y - dot($beta; .x))) | add)])) as $U | ($U | length) as $C | ([range(0; $K) as $a | [range(0; $K) as $b | ($U | map(.[$a] * .[$b]) | add)]]) as $M | ([range(0; $K) as $j | solve($XX; [range(0; $K) | if . == $j then 1 else 0 end])]) as $inv | [range(0; $K) as $j | [$beta[$j], (((dot($inv[$j]; [range(0; $K) as $a | dot($M[$a]; $inv[$j])]) * $C / ($C - 1)) | sqrt))]];
```

Real-leg filter used everywhere: `.bid != null and (.ask - .bid) < 0.05 and .um != null`. Fixed twin cuts: 0.19 and 0.34 (the one-third and two-thirds points of `scs` in `feat145`). Standardising constants: `um` 0.28 / 0.18, `scs` 0.275 / 0.13, miss-side gap `scm - um` 0.014 / 0.11.

Name key for the real-leg join (same as `CLA-109_scripts/README.md`): lowercase, fold diacritics, drop non-letters and a trailing `jr|sr|ii|iii|iv`, remove spaces. The *PROT key is the first initial plus the remaining name tokens, upper case, joined to `CLA-102_scripts/prot_yes_joined.jsonl` on slate date.

## 6. Other passes (one `jq -s` call each)

- Type table: `[.[].sh[]] | group_by(.[2])` on `sh145.jsonl` (attempts, makes, assisted makes, threes).
- Twin validity: `u145.json` + `pg145.jsonl` + `CLA-093_scripts/feed_players.jsonl`; player season totals for 150+ attempts, halves split at 2026-11-23 with 75+ attempts each, vendor rows `src == "bbi"` joined on ESPN id. The sensitivity twin replaces each type rate `q` by `1.25 q / (1.25 q + 1 - q)` on misses.
- Team totals: team-game sums from `pg145.jsonl`, team twin over the previous 10 team games, game value = mean of the two teams, joined to `CLA-085_scripts/nba_feat.jsonl` on game id (`tres` = total minus closing total) and to `nba_wf_legs.jsonl` for the walk-forward tail legs.
- Post-mortem: top 90%+ rung per player-game from `oof_floor.jsonl` joined to `feat145.jsonl`; a miss is tagged `minutes` if minutes < 0.75 x `min20`, else `volume` if attempts per minute < 0.75 x prior, else `efficiency`.

## Traps met

- ESPN credits an assist on roughly half of made pull-up and driving shots, so "unassisted" is the scorer's convention and not a dribble or touch-time definition.
- The standardising constants and tercile cuts come from the whole feature sample (scaling only, no outcomes).
- A tercile contrast on real points NO legs (z = 2.4 with date clusters) fell to z = 0.8 once the prior points mean, the ask and the rung were controlled, and sat entirely in 20 legs at the 35+ rung.
- A top-tercile game contrast on totals (z = 2.5 with date clusters) is t = 1.1 across the 30 teams; six teams fill half of the top tercile.
- `python3` remains refused, so the Python port is unverified.
