# CLA-514 scripts: cross-sport transfer of drives and paint touches

Built December 28, 2026, 00:15 to 00:45 PT, by Claude Architect Worker 3. Only inline single-line `jq` was used. The runner refuses `python3`, `duckdb` and `jq -f`, so each program below is the exact text that was pasted between single quotes.

Every input is either an on-disk JSON source or an earlier brief's extract. No SQLite database was opened. Nothing dated December 27, 2026 or later is used: the NHL play-by-play ends on Dec 22, the NHL odds join is filtered to `d < 2026-12-27`, and the NCAAF games are filtered to `dt < 2026-12-27T08:00Z`.

Run everything from `/workspace/master-betting`. Write paths with `R=research/claude_architect/reports` spelled out in full, because the runner refuses redirect targets built from shell variables.

## Files

| File | Rows | Content |
|---|---:|---|
| `nhl_slot_games.jsonl` | 600 | One row per NHL game (Sep 29 – Dec 22, 2026). `P[]` lists every dressed skater: `f` unblocked attempts, `s` shots on goal including goals, `g` goals, `sl` inner-slot unblocked attempts, `sls` slot SOG, `slg` slot goals |
| `nhl_asof.jsonl` | 17,646 | Strictly-prior player features. Requires at least 5 earlier games. `f10`, `s10`, `sl10` per game over the last 10; `slf10` = slot share over the last 10; `slfa` = season-to-date slot share; `conv` = slot goals / slot SOG; `y` = realized values |
| `nhl_panel.jsonl` | 12,383 | `nhl_asof` joined to the CLA-068 production v3 pmfs (`joined.jsonl`). Fields: floor rung `kf`/`pF`/`yF`, right-tail rung `kt`/`pT`/`yT`, and points 1+ (`pP1`/`yP1`) and 2+ (`pP2`/`yP2`) |
| `wf_F.jsonl`, `wf_T.jsonl`, `wf_P1.jsonl`, `wf_P2.jsonl` | 30 test dates each | Walk-forward outputs: per-date fitted coefficients and per-row `y`, `p` (raw production), `pb` (recalibrated baseline), `pf[3]` (baseline plus one feature: slf10, sl10, slfa) and `z[3]` (standardized features) |
| `res_nhl_totals.json` | — | Game-level as-of slot volume vs DraftKings total (141 games, Nov 27 – Dec 21) |
| `res_nhl_kalshi_pts.json` | — | Tracked Kalshi NHL points legs (CLA-152 `legs_trk.jsonl`) vs mid, by slot-share tercile |
| `nfl_dir_games.jsonl` | 103 | NFL 2026 games (weeks 7–16) from ESPN play text. Per rusher: `car` directed carries, `ins` (up the middle or guard), `ext` (tackle or end), `yd`, `insyd`, `big` (10+ yards), `neg` (0 or fewer) |
| `nfl_join_in.jsonl` | — | Concatenated input for the join (direction games plus CLA-081 2026 `ry` prediction rows) |
| `nfl_panel.jsonl` | 216 | CLA-081 2026 rush-yard rung predictions joined to strictly-prior inside share (at least 2 earlier games, at least 15 directed carries) |
| `cfb_dir_games.jsonl` | 314 | NCAAF ESPN summaries: per team rush plays, middle vs side runs, yards, score and DraftKings close |
| `res_cfb_totals.json` | — | NCAAF as-of middle-run share vs total residual (161 games) |

## Golden values

- NHL extraction: 600 games; 21,600 skater rows; 50,360 unblocked attempts; 33,203 SOG; 3,849 goals; 13,692 slot attempts; 9,096 slot SOG; 1,860 slot goals.
- NHL panel: 12,383 rows. 4,016 rows have a floor rung with production P ≥ 0.80 (3,499 hits vs 3,461.8 expected). Every row has a tail rung (1,536 hits vs 1,401.4 expected).
- NHL slot-share persistence: r = 0.459 between `slf10` and the next game's slot share (games with 2+ attempts). The correlation with `f10` is 0.136.
- NFL: 103 games; 4,917 directed carries (2,758 inside); 3.77 vs 4.00 yards per carry inside vs outside.
- NCAAF: 314 games; 19,965 rush plays; 11,655 middle runs and 7,890 side runs.

## Programs

### N1. NHL slot extraction → `nhl_slot_games.jsonl`
```
cat research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json | jq -c '. as $g | ($g.plays | map(select(.typeCode >= 505 and .typeCode <= 507) | .typeCode as $k | .details | (.zoneCode == "O") as $o | ((.xCoord // 0) | fabs) as $x | ((.yCoord // 99) | fabs) as $y | ($o and $x >= 69 and $x <= 90 and $y <= 10) as $sl | {p:(.shootingPlayerId // .scoringPlayerId), k:$k, sl:$sl}) | group_by(.p) | map([(.[0].p|tostring), {f:length, s:(map(select(.k <= 506))|length), g:(map(select(.k == 505))|length), sl:(map(select(.sl))|length), sls:(map(select(.sl and .k <= 506))|length), slg:(map(select(.sl and .k == 505))|length)}]) | map({key:.[0], value:.[1]}) | from_entries) as $S | {id:$g.id, d:$g.gameDate, hid:$g.homeTeam.id, hg:$g.homeTeam.score, ag:$g.awayTeam.score, P:[$g.rosterSpots[] | select(.positionCode != "G") | {p:.playerId, tm:.teamId, pos:.positionCode} + ($S[(.playerId|tostring)] // {f:0, s:0, g:0, sl:0, sls:0, slg:0})]}' > …/nhl_slot_games.jsonl
```
Type codes: 505 is a goal, 506 a shot on goal and 507 a missed shot. Blocked shots (508) are excluded. The inner slot is the offensive zone with |x| between 69 and 90 and |y| ≤ 10 ft, which is roughly the area from the goal line out 20 ft, within the posts-plus-margin width.

### N2. As-of features → `nhl_asof.jsonl`
```
jq -c '. as $g | .P[] | {id:$g.id, d:$g.d, p:.p, tm:.tm, h:(.tm == $g.hid), pos:.pos, f:.f, s:.s, g:.g, sl:.sl, sls:.sls, slg:.slg}' …/nhl_slot_games.jsonl | jq -s -c 'group_by(.p) | map(sort_by(.d) | . as $a | range(0; length) as $i | ($a[([0, $i - 10]|max):$i]) as $w | ($a[0:$i]) as $all | select(($w|length) >= 5) | ($w|map(.f)|add) as $F | ($w|map(.sl)|add) as $SL | ($all|map(.f)|add) as $FA | ($all|map(.sl)|add) as $SLA | {id:$a[$i].id, d:$a[$i].d, p:$a[$i].p, pos:$a[$i].pos, nw:($w|length), na:($all|length), f10:($F/($w|length)), s10:(($w|map(.s)|add)/($w|length)), sl10:($SL/($w|length)), slf10:(if $F > 0 then $SL/$F else null end), slfa:(if $FA > 0 then $SLA/$FA else null end), conv:(if ($all|map(.sls)|add) > 0 then ($all|map(.slg)|add)/($all|map(.sls)|add) else null end), y:{s:$a[$i].s, g:$a[$i].g, sl:$a[$i].sl, f:$a[$i].f}}) | .[]' > …/nhl_asof.jsonl
```
A skater plays at most one game per date, so "earlier index" means "earlier date".

### N3. Join to production pmfs → `nhl_panel.jsonl`
```
cat …/CLA-514_scripts/nhl_asof.jsonl …/CLA-068_scripts/joined.jsonl | jq -n -c 'reduce inputs as $r ({A:{}, out:[]}; ((($r.id % 1000000) * 10000000 + $r.p) | tostring) as $k | if ($r|has("sp")) then (if .A[$k] then .out += [$r + {a:.A[$k]}] else . end) else .A[$k] = $r end) | .out[] | . as $r | def tl($k): ($r.sp[$k:]|add); ([range(1;5) | select(tl(.) >= 0.80)] | last) as $kf | ([range(3;9) | select(tl(.) <= 0.20)] | first) as $kt | {d:.d, id:.id, p:.p, nm:.nm, pos:.pos, sm:.sm, pm:.pm, s:.s, pts:.pts, kf:$kf, pF:(if $kf then tl($kf) else null end), yF:(if $kf then (if .s >= $kf then 1 else 0 end) else null end), kt:$kt, pT:(if $kt then tl($kt) else null end), yT:(if $kt then (if .s >= $kt then 1 else 0 end) else null end), pP1:(1 - .pp[0]), yP1:(if .pts >= 1 then 1 else 0 end), pP2:(1 - .pp[0] - .pp[1]), yP2:(if .pts >= 2 then 1 else 0 end), g:.a.y.g, slf10:.a.slf10, sl10:.a.sl10, slfa:.a.slfa, conv:.a.conv, f10:.a.f10, s10:.a.s10, na:.a.na}' > …/nhl_panel.jsonl
```
- Floor rung: the largest k in 1..4 with production P(SOG ≥ k) ≥ 0.80.
- Tail rung: the smallest k in 3..8 with P(SOG ≥ k) ≤ 0.20.

### N4. Walk-forward offset logistic (floor version) → `wf_F.jsonl`
```
jq -s -c 'def lg(p): (if p < 0.001 then 0.001 elif p > 0.999 then 0.999 else p end) as $q | ($q/(1-$q)) | log; def sg(x): 1/(1+((0-x)|exp)); def fit1($R): reduce range(0;8) as $it (0; . as $a | (reduce $R[] as $r ([0,0]; sg($r.o+$a) as $p | [.[0]+$r.y-$p, .[1]+$p*(1-$p)])) as $gh | $a + $gh[0]/$gh[1]); def fit2($R): reduce range(0;8) as $it ([0,0]; . as $c | (reduce $R[] as $r ([0,0,0,0,0]; sg($r.o+$c[0]+$c[1]*$r.z) as $p | ($r.y - $p) as $e | ($p*(1-$p)) as $w | [.[0]+$e, .[1]+$e*$r.z, .[2]+$w, .[3]+$w*$r.z, .[4]+$w*$r.z*$r.z])) as $S | ($S[2]*$S[4] - $S[3]*$S[3]) as $det | [$c[0] + ($S[4]*$S[0] - $S[3]*$S[1])/$det, $c[1] + ($S[2]*$S[1] - $S[3]*$S[0])/$det]); map(select(.kf != null and .slf10 != null and .slfa != null)) | map({d:.d, pos:.pos, nm:.nm, y:.yF, p:.pF, x:[.slf10, .sl10, .slfa]}) | map(. + {o:lg(.p)}) as $A | ($A|map(.d)|unique|map(select(. >= "2026-11-15"))) as $D | $D[] as $dd | ($A|map(select(.d < $dd))) as $R | ($A|map(select(.d == $dd))) as $T | fit1($R) as $a0 | ([range(0;3)] | map(. as $k | ($R | group_by(.pos) | map({key:.[0].pos, value:(map(.x[$k]) | (add/length) as $m | {m:$m, s:((map((. - $m)*(. - $m))|add/length)|sqrt)})}) | from_entries) as $M | ($R|map(. + {z:((.x[$k] - $M[.pos].m)/$M[.pos].s)})) as $Rz | fit2($Rz) as $c | {c:$c, pz:($T|map(sg(.o + $c[0] + $c[1]*((.x[$k] - $M[.pos].m)/$M[.pos].s)))), zz:($T|map((.x[$k] - $M[.pos].m)/$M[.pos].s))})) as $F | {d:$dd, a0:$a0, c:($F|map(.c)), rows:[range(0;$T|length) as $i | {y:$T[$i].y, p:$T[$i].p, pos:$T[$i].pos, nm:$T[$i].nm, pb:sg($T[$i].o+$a0), pf:($F|map(.pz[$i])), z:($F|map(.zz[$i]))}]}' …/nhl_panel.jsonl > …/wf_F.jsonl
```
The other three runs change only the first `select`/`map`:
- `wf_T`: `select(.kt != null …)` with `y:.yT, p:.pT`.
- `wf_P1`: `select(… and .pos != "D")` with `y:.yP1, p:.pP1`.
- `wf_P2`: the same filter as `wf_P1`, with `y:.yP2, p:.pP2`.

Position codes are C/L/R/D, not F. A first P1 run filtered on `.pos == "F"` and produced no rows; it was replaced.

The method:
- Refit on every test date, using all rows on earlier dates.
- The baseline is the production log-odds plus a fitted intercept.
- The feature model adds one slope on a feature standardized within position, using the means and SDs of the earlier rows.

### N5. Walk-forward summary (used for all four files)
```
jq -s -c 'def sm(f): map(f)|add; def br(p): sm((p - .y)*(p - .y)); [.[].rows[]] as $R | {dates:length, last_c:(last|.c), n:($R|length), hit:($R|sm(.y)/length), raw:($R|sm(.p)/length), base:($R|sm(.pb)/length), Braw:($R|br(.p)/length), Bb:($R|br(.pb)/length), Bf:[range(0;3) as $k | ($R|br(.pf[$k])/length)], zc:[range(0;3) as $k | (map(.rows | {a:(sm(((.pf[$k]-.y)*(.pf[$k]-.y)) - ((.pb-.y)*(.pb-.y))))}) | (length) as $G | (sm(.a)) as $S | ($S / ((($G/($G-1)) * sm((.a - $S/$G)*(.a - $S/$G)))|sqrt)))], terc:[range(0;3) as $k | ($R | map(. + {t:(if .z[$k] < (0 - 0.43) then 0 elif .z[$k] > 0.43 then 2 else 1 end)}) | group_by(.t) | map({t:.[0].t, n:length, hit:(sm(.y)/length), pb:(sm(.pb)/length), z:((sm(.y) - sm(.pb)) / (sm(.pb*(1-.pb))|sqrt))}))]}' …/wf_F.jsonl
```
`zc` is the date-clustered z of the summed Brier difference (feature minus baseline). A negative value means the feature helps.

### N6. NHL Kalshi points legs vs mid → `res_nhl_kalshi_pts.json`
The join is panel row and leg on date plus a name key (first initial + surname, upper case, letters only), forwards only. The program text is in the session record. Its core:
```
def nkey: ascii_upcase | gsub("[^A-Z ]"; "") | split(" ") | map(select(. != "")) | (.[0][0:1] + (.[1:]|join(""))); … $P[$l.d + "|" + $l.nk] …; clz = sum over game ids of (y - m), z = S / sqrt(G/(G-1) * sum e_g^2)
```

### F1. NFL run direction → `nfl_dir_games.jsonl`
```
cat data/raw/grading/espn_nfl_*.json data/_guardian_backfill/2026-12-15/finals/nfl_summary/*.json | jq -c '. as $g | {gid:($g.header.id), w:($g.header.week), dt:($g.header.competitions[0].date), R:[$g.drives.previous[]? | (.team.abbreviation) as $tm | .plays[]? | select(.type.text == "Rush") | (.text // "") as $t | ([$t | capture("(?<n>[A-Z][A-Za-z.]*[a-z]) (?<dir>up the middle|left guard|right guard|left tackle|right tackle|left end|right end)")] | first) as $c | select($c != null) | {tm:$tm, n:$c.n, dir:$c.dir, yd:(.statYardage // 0)}]} | . as $x | {gid:.gid, w:.w, dt:.dt, P:(.R | group_by([.tm, .n]) | map({tm:.[0].tm, n:.[0].n, car:length, ins:(map(select(.dir == "up the middle" or (.dir|test("guard"))))|length), ext:(map(select(.dir|test("tackle|end")))|length), yd:(map(.yd)|add), insyd:(map(select(.dir == "up the middle" or (.dir|test("guard"))) | .yd)|add // 0), big:(map(select(.yd >= 10))|length), neg:(map(select(.yd <= 0))|length)}))}' > …/nfl_dir_games.jsonl
```
The name is captured immediately before the direction phrase. This avoids the "X reported in as eligible" trap from CLA-134.

### F2. Join to CLA-081 rush-yard predictions → `nfl_panel.jsonl`
The input is `nfl_dir_games.jsonl` followed by the 2026 `"mk":"ry"` prediction rows. The join key is team (WSH → WAS, LAR → LA) plus a lower-case `f.surname` key. Features are built from games in earlier weeks only, with at least 2 games and at least 15 directed carries. The program text is in the session record. Its key clause is `select(($pr|length) >= 2 and $C >= 15) | {…, ins:(($pr|map(.ins)|add)/$C), big:…, cpg:…}`.

### F3. Cells and clustered slopes
- The baseline is CLA-081 `p2` (M2). Its Brier on these rows is 0.1442, against 0.1806 for `pc`.
- Rung regions use `p2`: floor at 0.6 or more, mid between 0.25 and 0.6, tail between 0.03 and 0.25.
- Tercile cuts on inside share are 0.485 and 0.647.
- The slope is Σz(y − q) / Σz², with a game-clustered sandwich SE.

### C1. NCAAF direction → `cfb_dir_games.jsonl`
```
cat data/raw/cfb/summary/*[0-9].json | jq -c '. as $g | ($g.header.competitions[0]) as $c | {gid:$g.header.id, dt:$c.date, ou:($g.pickcenter[0].overUnder // null), sp:($g.pickcenter[0].spread // null), T:[$c.competitors[] | {id:.team.id, ab:.team.abbreviation, ha:.homeAway, sc:(.score|tonumber? // null)}], R:([($g.drives.previous // [])[] | (.team.id // .team.abbreviation) as $tm | .plays[]? | select(.type.text == "Rush") | (.text // "") as $t | {tm:$tm, mid:($t|test(" rush middle")), side:($t|test(" rush (left|right)")), yd:(.statYardage // 0)}] | group_by(.tm) | map({tm:.[0].tm, n:length, mid:(map(select(.mid))|length), side:(map(select(.side))|length), yd:(map(.yd)|add)}))}' > …/cfb_dir_games.jsonl
```
ESPN's close can be contaminated in two bowls (CLA-062). Those games are not separated here, and the test is null either way.

## Traps met
- Position codes are C/L/R/D. A filter on `.pos == "F"` silently returns nothing.
- `{… GG:(a + b)/2 …}` fails to compile. Wrap the value as `GG:((a + b)/2)`.
- Process substitution `<(…)` and `cd … && … > file` are refused. Use absolute paths.
- Some NHL odds rows have a null `ou`. Guard against it before subtracting.
