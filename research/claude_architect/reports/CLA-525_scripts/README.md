# CLA-525 scripts: cross-sport transfer of penalty-drawing rate

Built 2026-12-28, 00:40 to 01:10 PT, by Claude Architect worker 7. Research only. `python3` needed approval in this runner, so every program ran as a single-line inline `jq` program. Report: `../cla-525_cross_sport_transfer_team_and_player_penalty_drawing_rate.md`.

Nothing here opened a SQLite file, a `-wal`/`-shm` file, a production file or a network source.

**Holdout.** NFL games are filtered to `competitions[0].date < "2026-12-27T08:00Z"` (before Dec 27 PT) inside the extraction program. MLB inputs are the 2023 to 2025 regular seasons. An earlier count-only raw dump of pass-interference text (`nfl_pi_raw.jsonl`) included Dec 27 files. Only its total count was printed, and it was deleted.

`S` = `/workspace/master-betting/research/claude_architect/reports`. Type it in full; the runner rejects shell variables.

## Files

| File | Rows | Content |
|---|---:|---|
| `mlb_sp_games.jsonl` | 14,568 | The probable starter's line per game side: `pk`, `d`, `y`, `pid`, `bat` (batting team id), `fld`, `pa`, `bb`, `k`, `pi` |
| `mlb_wd.jsonl` | 12,446 | Starts joined to `CLA-517_scripts/mlb_asof.jsonl`, plus the opponent's as-of walk drawing `wd`/`wdr` and K drawing `kd`/`kdr` (150 pseudo-PA, current season, strictly earlier dates), `npa`, `lb` |
| `out_mlb_wd.json` | 1 | Mechanism and K-floor contrasts (report §4.2–4.3) |
| `out_mlb_wf.json` | 1 | Walk-forward Brier folds for 2024 and 2025 |
| `nfl_dpi.jsonl` | 81 | Per game: teams, receiving box (`T`, `f` first name, `s` surname key, `tg`, `yd`, `rc`) and DPI events (`dec` declined, `pen` penalised team, `tf` target, `y` yards) |
| `out_nfl_dpi.json` | 1 | DPI rates, dispersion and the top drawers |
| `out_nfl_dpi_cost.json` | 1 | Yard cost with SE and the half-mean floor |

## Programs as run

### M1: starter lines tagged with the batting team

```
cat S/CLA-063_scripts/games_pp.jsonl S/CLA-255_scripts/pg_2023.jsonl S/CLA-255_scripts/pg_2024.jsonl S/CLA-255_scripts/pg_2025.jsonl | jq -c -n 'reduce inputs as $r ({G: {}, out: []}; if ($r | has("hid")) then .G[($r.pk | tostring)] = $r else (.G[($r.game_pk | tostring)]) as $g | if $g == null then . elif $r.pitcher == $g.hp then .out += [{pk: $g.pk, d: $g.d, y: $g.y, pid: $r.pitcher, bat: $g.aid, fld: $g.hid, pa: $r.pa, bb: $r.bb, k: $r.k, pi: $r.pitches}] elif $r.pitcher == $g.ap then .out += [{pk: $g.pk, d: $g.d, y: $g.y, pid: $r.pitcher, bat: $g.hid, fld: $g.aid, pa: $r.pa, bb: $r.bb, k: $r.k, pi: $r.pitches}] else . end end) | .out[]' > S/CLA-525_scripts/mlb_sp_games.jsonl
```

### M2: as-of opponent walk and K drawing, joined to starts

```
cat S/CLA-525_scripts/mlb_sp_games.jsonl S/CLA-517_scripts/mlb_asof.jsonl | jq -c -n 'reduce inputs as $r ({S: [], A: {}}; if ($r | has("bat")) then .S += [$r] else .A["\($r.gp)|\($r.pid)"] = $r end) | .A as $A | .S | sort_by(.d) | group_by(.y) | map(group_by(.d) | reduce .[] as $D ({T: {}, L: {pa: 0, bb: 0, k: 0}, out: []}; .T as $T | .L as $L | (if $L.pa > 2000 then $L.bb / $L.pa else 0.085 end) as $lb | (if $L.pa > 2000 then $L.k / $L.pa else 0.225 end) as $lk | .out += [$D[] | . as $x | ($T[($x.bat | tostring)] // {pa: 0, bb: 0, k: 0}) as $h | ($A["\($x.pk)|\($x.pid)"]) as $a | select($a != null) | {gp: $x.pk, pid: $x.pid, d: $x.d, y: $x.y, bat: $x.bat, npa: $h.pa, wd: (($h.bb + 150 * $lb) / ($h.pa + 150)), wdr: ((($h.bb + 150 * $lb) / ($h.pa + 150)) / $lb), kd: (($h.k + 150 * $lk) / ($h.pa + 150)), kdr: ((($h.k + 150 * $lk) / ($h.pa + 150)) / $lk), lb: $lb, n: $a.n, bf_exp: $a.bf_exp, k_s: $a.k_s, ppa: $a.ppa, shr: $a.shr, apa: $a.apa, ak: $a.ak, api: $a.api, abb: $x.bb}] | reduce $D[] as $x (.; ($x.bat | tostring) as $t | .T[$t] = ((.T[$t] // {pa: 0, bb: 0, k: 0}) | .pa += $x.pa | .bb += $x.bb | .k += $x.k) | .L.pa += $x.pa | .L.bb += $x.bb | .L.k += $x.k)) | .out[]) | .[]' > S/CLA-525_scripts/mlb_wd.jsonl
```

### M3: mechanism and K-floor contrasts → `out_mlb_wd.json`

Shared helpers: `fact`, Poisson tail `pge`, rung `r85`, date-clustered `dck`, `corr`. Note that jq's `exp` takes no argument: write `((0 - $mu) | exp)`.

```
jq -s -c 'def q($p): sort | .[((length - 1) * $p | floor)]; def b(c): if c then 1 else 0 end; def fact($n): reduce range(1; $n + 1) as $i (1; . * $i); def pge($mu; $k): (1 - (([range(0; $k)] | map(((0 - $mu) | exp) * pow($mu; .) / fact(.)) | add) // 0)); def r85($mu): ([range(1; 15)] | map(select(pge($mu; .) >= 0.85)) | max // 0); def dck(fl; v): (map(select(fl)) | length) as $n1 | (map(select(fl | not)) | length) as $n0 | ((map(select(fl)) | map(v) | add) / $n1) as $m1 | ((map(select(fl | not)) | map(v) | add) / $n0) as $m0 | (group_by(.d) | map(map(if fl then ((v - $m1) / $n1) else (0 - ((v - $m0) / $n0)) end) | add)) as $dd | ($dd | length) as $C | {n1: $n1, n0: $n0, m1: ($m1 * 1000 | round / 1000), m0: ($m0 * 1000 | round / 1000), diff: (($m1 - $m0) * 1000 | round / 1000), se: (($dd | map(. * .) | add) * $C / ($C - 1) | sqrt * 1000 | round / 1000)}; def corr(a; c): (map(a) | add / length) as $ma | (map(c) | add / length) as $mc | (map((a - $ma) * (c - $mc)) | add) / ((map((a - $ma) | . * .) | add) * (map((c - $mc) | . * .) | add) | sqrt); map(select(.npa >= 300 and .n >= 3 and .apa > 0 and .bf_exp != null and .k_s != null)) | map(. + {fl: (.wdr >= 1.10), mu: (.bf_exp * .k_s), mu2: (.bf_exp * .k_s * .kdr)} | . + {r: r85(.mu2)} | . + {p: pge(.mu2; .r), hit: b(.ak >= .r)}) as $R | {n: ($R | length), seasons: ($R | group_by(.y) | map({y: .[0].y, n: length})), wdr_q: ($R | map(.wdr) | [q(0.1), q(0.2), q(0.5), q(0.8), q(0.9)]), flag_share: ($R | map(b(.fl)) | add / length), corr_wd_kd: ($R | corr(.wdr; .kdr)), corr_wd_realbb: ($R | corr(.wd; (.abb / .apa))), slope_bb: ($R | (map(.wd) | add / length) as $mx | (map(.abb / .apa) | add / length) as $my | (map((.wd - $mx) * (.abb / .apa - $my)) | add) / (map((.wd - $mx) | . * .) | add)), real_bb: ($R | dck(.fl; .abb)), bf_resid: ($R | dck(.fl; (.apa - .bf_exp))), k_resid: ($R | dck(.fl; (.ak - .mu2))), short18: ($R | dck(.fl; b(.apa <= 18))), pitches: ($R | dck(.fl; .api)), floor_all: {hit: ($R | map(.hit) | add / length), p: ($R | map(.p) | add / length)}, floor_resid: ($R | dck(.fl; (.hit - .p))), by_season: ($R | group_by(.y) | map({y: .[0].y, k_resid: dck(.fl; (.ak - .mu2)), floor_resid: dck(.fl; (.hit - .p)), bf: dck(.fl; (.apa - .bf_exp))})), low_flag: ($R | dck((.wdr <= 0.90); (.hit - .p))), kd_tercile_ctrl: ($R | map(. + {kt: (if .kdr < 0.95 then 0 elif .kdr < 1.05 then 1 else 2 end)}) | group_by(.kt) | map({kt: .[0].kt, n: length, floor_resid: dck(.fl; (.hit - .p)), k_resid: dck(.fl; (.ak - .mu2))}))}' S/CLA-525_scripts/mlb_wd.jsonl > S/CLA-525_scripts/out_mlb_wd.json
```

### M4: walk-forward Brier → `out_mlb_wf.json`

The same population and helpers as M3 (plus the clamp `cl`). For test season t: `c` = mean(hit − p) over seasons before t (intercept recalibration); `c1` and `c0` = the same means for flagged and unflagged training rows. `brier_recal` uses p + c, and `brier_flag` uses p + c1 or p + c0.

```
jq -s -c '<M3 helpers>; def cl: if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end; <M3 population> as $R | [2024, 2025] | map(. as $ty | ($R | map(select(.y < $ty))) as $tr | ($R | map(select(.y == $ty))) as $te | ($tr | map(.hit - .p) | add / length) as $c | ($tr | map(select(.fl)) | map(.hit - .p) | add / length) as $c1 | ($tr | map(select(.fl | not)) | map(.hit - .p) | add / length) as $c0 | {test: $ty, n: ($te | length), n_fl: ($te | map(select(.fl)) | length), hit: ($te | map(.hit) | add / length), p_raw: ($te | map(.p) | add / length), brier_raw: ($te | map((.p - .hit) | . * .) | add / length), brier_recal: ($te | map(((.p + $c) | cl) as $q | ($q - .hit) | . * .) | add / length), brier_flag: ($te | map(((.p + (if .fl then $c1 else $c0 end)) | cl) as $q | ($q - .hit) | . * .) | add / length), shift_fl: ($c1 - $c0)}) | map(. + {d_brier_e3: ((.brier_flag - .brier_recal) * 1000)})' S/CLA-525_scripts/mlb_wd.jsonl > S/CLA-525_scripts/out_mlb_wf.json
```

### N1: NFL receiving box and DPI events → `nfl_dpi.jsonl`

```
cat /workspace/master-betting/data/raw/grading/espn_nfl_4018*.json | jq -c 'def nk: ascii_downcase | gsub("[^a-z]"; ""); (.header.id) as $g | (.header.competitions[0].date) as $d | select($d < "2026-12-27T08:00Z") | [.boxscore.players[] | .team.abbreviation] as $TT | {g: $g, d: $d, teams: $TT, rcv: [.boxscore.players[] | .team.abbreviation as $T | (.statistics[] | select(.name == "receiving") | .athletes[] | (.athlete.displayName | split(" ")) as $nm | {T: $T, f: ($nm[0] | nk), s: ($nm[1:] | join("") | nk | sub("jr|sr|ii|iii|iv"; "")), tg: (.stats[5] | tonumber? // 0), yd: (.stats[1] | tonumber? // 0), rc: (.stats[0] | tonumber? // 0)})], dpi: [.drives.previous[]?.plays[]? | (.text // "") as $t | select($t | test("Defensive Pass Interference"; "i")) | {dec: ($t | test("Defensive Pass Interference, declined"; "i")), pen: (($t | capture("(?i)penalty on (?<p>[A-Z]+)-") // {p: null}).p), tf: (($t | capture("(?i)pass (?:incomplete )?(?:short|deep)? ?(?:left|right|middle)? ?to (?<f>[A-Z][a-z]?)\\.(?<s>[A-Za-z-]+)") // {f: null, s: null})), y: (($t | capture("(?i)Defensive Pass Interference, (?<y>[0-9]+) yard") // {y: null}).y | if . == null then null else tonumber end)}]}' > S/CLA-525_scripts/nfl_dpi.jsonl
```

Trap: inside `$G.teams | map(select(. != .pen))` the input is a string. Bind `.pen as $p` first and use `$G.teams - [$p]`. A `'` escape in the program made the harness refuse the call.

### N2: rates, dispersion and the yard cost → `out_nfl_dpi.json`

DPI events (accepted, exactly one box match) are keyed `game|team|first|surname`. Then:
- `dpi_per100tg` = matched / ESPN targets.
- `disp_chi2` = Σ (dp − tg·rate)² / (tg·rate) over receivers with 30+ targets.
- `dpi_game_yd_diff` = yards in a DPI game minus the same player's mean over his other games.

The full program is the one-line body shown in the session log. It follows the same match rule as N3.

### N3: yard cost with SE → `out_nfl_dpi_cost.json`

```
jq -s -c 'def nk: ascii_downcase | gsub("[^a-z]"; ""); (map(.dpi[] as $e | select($e.dec | not) | . as $G | ($G.teams - [$e.pen] | .[0]) as $T2 | ($G.rcv | map(select(.T == $T2 and $e.tf.s != null and .s == ($e.tf.s | nk | sub("jr|sr|ii|iii|iv"; "")) and (.f | startswith($e.tf.f | ascii_downcase))))) as $m | if ($m | length) == 1 then {k: "\($G.g)|\($T2)|\($m[0].f)|\($m[0].s)", y: $e.y} else empty end) | reduce .[] as $x ({}; .[$x.k] = ((.[$x.k] // 0) + 1))) as $D | [.[] | . as $G | .rcv[] | . + {g: $G.g, d: $G.d, pk: "\(.T)|\(.f)|\(.s)", dp: ($D["\($G.g)|\(.T)|\(.f)|\(.s)"] // 0)}] | group_by(.pk) | map(select(length >= 3)) | map((map(.yd) | add) as $sy | length as $n | .[] | . + {oth: (($sy - .yd) / ($n - 1)), dyd: (.yd - (($sy - .yd) / ($n - 1)))}) | map(select(.tg >= 4)) as $X | ($X | map(select(.dp > 0))) as $A | ($X | map(select(.dp == 0))) as $B | {n_dpi_games: ($A | length), n_other: ($B | length), dyd_dpi: ($A | map(.dyd) | add / length), dyd_other: ($B | map(.dyd) | add / length), diff: (($A | map(.dyd) | add / length) - ($B | map(.dyd) | add / length)), se: (($A | (map(.dyd) | add / length) as $m | map((.dyd - $m) | . * .) | add / (length - 1) / length) + ($B | (map(.dyd) | add / length) as $m | map((.dyd - $m) | . * .) | add / (length - 1) / length) | sqrt), floor_hit_dpi: ($A | map(select(.oth >= 40)) | {n: length, h: (map(select(.yd >= (.oth * 0.5))) | length)}), floor_hit_other: ($B | map(select(.oth >= 40)) | {n: length, h: (map(select(.yd >= (.oth * 0.5))) | length)})}' S/CLA-525_scripts/nfl_dpi.jsonl > S/CLA-525_scripts/out_nfl_dpi_cost.json
```

`dyd_other` is +9.9 because the `tg ≥ 4` filter selects busier games. Compare the two arms with each other, not with zero.
