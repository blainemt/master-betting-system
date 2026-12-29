# CLA-058 reproduction notes

Run from the repo root. Read-only on `data/` and on other reports' extracts. Writes only into this folder. No SQLite, no network.
Each command was run by hand on 2026-12-26; this file was not executed as a script. Python and DuckDB were not available, so everything is `jq`.
The runner accepts only single-line `jq` programs with no apostrophes and no `#`. Write negative constants as `(0 - x)`.

`OUT=research/claude_architect/reports/CLA-058_scripts`

## 1. `box_full.jsonl` (344 games; every box line including dressed DNPs)

```
cat data/raw/nba_v2/summary/*.json | jq -c '{id: .header.id, date: .header.competitions[0].date, teams: [.header.competitions[0].competitors[] | {a: .team.abbreviation, s: ((.score // "0") | tonumber), ha: .homeAway, ls: [.linescores[]?.displayValue | tonumber]}], players: [.boxscore.players[]? | .team.abbreviation as $t | .statistics[0] as $s | ($s.names | index("MIN")) as $im | ($s.names | index("PTS")) as $ip | ($s.names | index("REB")) as $ir | ($s.names | index("AST")) as $ia | ($s.names | index("PF")) as $if | $s.athletes[]? | {t: $t, id: .athlete.id, n: .athlete.displayName, pos: .athlete.position.abbreviation, s: .starter, dnp: .didNotPlay, act: .active, ej: .ejected, rs: .reason, min: ((.stats[$im] // "0") | tonumber? // 0), pts: ((.stats[$ip] // "0") | tonumber? // 0), reb: ((.stats[$ir] // "0") | tonumber? // 0), ast: ((.stats[$ia] // "0") | tonumber? // 0), pf: ((.stats[$if] // "0") | tonumber? // 0)}]}' > $OUT/box_full.jsonl
```

Notes: the box lists about 13.1 players per team-game (those who dressed). `rs` (reason) is "COACH'S DECISION" on almost every row, including players who played, so it is not usable. `ej` is false on every row.

## 2. `pg1.jsonl` (6,667 rows; schedule-based absences and as-of features)

Inputs: `box_full.jsonl` and `../CLA-033_scripts/pq_2026_27.jsonl` (fouls by quarter `pf`, last event time `la`).

```
cat $OUT/box_full.jsonl research/claude_architect/reports/CLA-033_scripts/pq_2026_27.jsonl | jq -s -c 'def mean: if length == 0 then null else (add / length) end; def sdv: if length < 2 then null else (mean as $m | (map((. - $m) * (. - $m)) | add) / (length - 1) | sqrt) end; def kq($q): sort | .[((length * $q) | floor)]; (map(select(.players != null))) as $G | (map(select(.players == null)) | reduce .[] as $r ({}; .[$r.g + "|" + $r.id] = {pf: $r.pf, la: $r.la})) as $PQ | ($G | map(. as $g | (.date | strptime("%Y-%m-%dT%H:%MZ") | mktime) as $ts | $g.teams[] | . as $me | ($g.teams[] | select(.a != $me.a)) as $op | {g: $g.id, ts: $ts, t: $me.a, opp: $op.a, ha: $me.ha, mar: ($me.s - $op.s), q3m: (($me.ls[0:3] | add) - ($op.ls[0:3] | add)), ot: (($me.ls | length) > 4)})) as $TG | ($TG | group_by(.t) | map(sort_by(.ts) | . as $a | [range(0; length) as $i | $a[$i] + {tn: $i, tpm: (if $i == 0 then 0 else ($a[0:$i] | map(.mar) | add / $i) end), trest: (if $i == 0 then 9 else (($a[$i].ts - $a[$i - 1].ts) / 86400) end)}])) as $TS | ($TS | reduce .[] as $a ({}; .[$a[0].t] = $a)) as $TGT | ($TS | reduce (.[] | .[]) as $r ({}; .[$r.g + "|" + $r.t] = $r)) as $TL | [$G[] | . as $g | .players[] | . + {g: $g.id, ts: $TL[$g.id + "|" + .t].ts}] | group_by(.id) | map(. as $rows | ($rows | map(select(.min > 0)) | sort_by(.ts)) as $P | select(($P | length) >= 6) | ($rows | reduce .[] as $x ({}; .[$x.g] = $x)) as $RG | ([$P[] | .t] | unique) as $tms | $P[-1].t as $lt | ([$tms[] | . as $t | ($P | map(select(.t == $t) | .ts)) as $tt | ($tt | min) as $f | ($tt | max) as $l | $TGT[$t][] | select(.ts >= $f and ($t == $lt or .ts <= $l))] | sort_by(.ts)) as $a | range(0; ($a | length)) as $i | $a[$i] as $tg | ($RG[$tg.g]) as $r | ($a[0:$i] | map($RG[.g] // {min: 0})) as $h | ($h | map(select(.min > 0))) as $hp | ($hp | length) as $n | select($n >= 5) | ($hp[-10:]) as $l10 | ($l10 | map(.min)) as $m10 | ($m10 | mean) as $b10 | ($hp[-20:]) as $l20 | $TL[$tg.g + "|" + $tg.opp] as $og | {g: $tg.g, ts: $tg.ts, sd: (($tg.ts - 36000) | strftime("%Y-%m-%d")), t: $tg.t, id: $P[0].id, nm: $P[0].n, pos: $P[0].pos, st: ($r.s // false), listed: ($r != null), rs: ($r.rs // null), min: ($r.min // 0), pts: ($r.pts // 0), reb: ($r.reb // 0), ast: ($r.ast // 0), pf: ($r.pf // 0), n: $n, b10: $b10, sd10: ($m10 | sdv), l3: ($hp[-3:] | map(.min) | mean), last: $hp[-1].min, mn10: ($m10 | min), ns10: ($m10 | map(select(. <= $b10 - 6)) | length), sr10: ($l10 | map(if .s then 1 else 0 end) | mean), sl: $hp[-1].s, gap: (reduce ($h | reverse | .[]) as $x ({c: 0, done: false}; if .done then . elif $x.min == 0 then .c += 1 else .done = true end) | .c), dsl: (($tg.ts - $hp[-1].ts) / 86400), newteam: ($hp[-1].t != $tg.t), pf36: (($l20 | map(.pf) | add) / ($l20 | map(.min) | add) * 36), kp10: ($l20 | map(.pts) | kq(0.1)), kr10: ($l20 | map(.reb) | kq(0.1)), ka10: ($l20 | map(.ast) | kq(0.1)), kp25: ($l20 | map(.pts) | kq(0.25)), kr25: ($l20 | map(.reb) | kq(0.25)), ka25: ($l20 | map(.ast) | kq(0.25)), mp: ($l20 | map(.pts) | mean), mr: ($l20 | map(.reb) | mean), ma: ($l20 | map(.ast) | mean), n20: ($l20 | length), tn: $tg.tn, trest: $tg.trest, ha: $tg.ha, mar: $tg.mar, q3m: $tg.q3m, ot: $tg.ot, em: ($tg.tpm - $og.tpm + (if $tg.ha == "home" then 2.5 else (0 - 2.5) end)), pq: ($PQ[$tg.g + "|" + $P[0].id] // null)}) | .[]' > $OUT/pg1.jsonl
```

Field guide: `sd` slate date (tip minus 10 h, UTC); `st` started tonight; `listed` has a box line; `n` earlier games played; `b10`/`sd10` mean/SD of minutes over the previous 10 played; `l3`, `last`; `ns10` earlier games in that window at or below `b10 - 6`; `sr10` share started; `sl` started last game; `gap` consecutive team games missed just before this one; `newteam`; `pf36`; `k?10`/`k?25` rolling rungs from the previous 20 played; `tn` team game index; `trest` days since the team's previous game; `mar` final margin; `q3m` margin after three quarters; `em` prior-margin proxy for the expected margin; `pq` per-quarter fouls and last event second.

## 3. `pg2.jsonl` (adds teammate context)

```
jq -s -c 'group_by(.g + "|" + .t) | map(. as $grp | $grp[] | . as $r | ($grp | map(select(.id != $r.id))) as $o | $r + {vout: ($o | map(select(.min == 0 and .b10 >= 15) | .b10) | add // 0), vprev: ($o | map(select(.gap >= 1 and .b10 >= 15) | .b10) | add // 0), nret: ($o | map(select(.gap >= 1 and .min > 0 and .b10 >= 18)) | length), vret: ($o | map(select(.gap >= 1 and .min > 0 and .b10 >= 15) | .b10) | add // 0), nnew: ($o | map(select(.gap == 0 and .min == 0 and .b10 >= 18)) | length), vnew: ($o | map(select(.gap == 0 and .min == 0 and .b10 >= 15) | .b10) | add // 0)}) | .[]' $OUT/pg1.jsonl > $OUT/pg2.jsonl
```

`vret` = baseline minutes of teammates back tonight after missing at least one game; `vnew` = baseline minutes of teammates newly out tonight; `vout` / `vprev` = vacated baseline minutes tonight / in the previous game. These use who actually played.

## 4. Shock model fit (report section 3.6)

Population: `gap == 0`, same team, `b10 >= 24`, played. Train `sd < 2026-12-01`, test after. 400 full-batch gradient steps, step 1.0, ridge 0.002 (not on the intercept), intercept started at -1.87.

```
jq -s -c 'def clip($a; $b): if . < $a then $a elif . > $b then $b else . end; def sig: 1 / (1 + ((0 - .) | exp)); def dot($w; $x): reduce range(0; ($w | length)) as $j (0; . + $w[$j] * $x[$j]); def bool: if . then 1 else 0 end; def r4: . * 10000 | round / 10000; def mean: add / length; map(select(.gap == 0 and (.newteam | not) and .b10 >= 24 and .min > 0)) | map({g, id, sd, y: ((.min <= .b10 - 6) | bool), x: [1, (((.b10 - .l3) / 4) | clip(0 - 2; 2)), (((.b10 - .last) / 6) | clip(0 - 2; 2)), ((.sd10 / 4) | clip(0; 3)), ((.sr10 >= 0.7 and (.sl | not)) | bool), ((.sr10 < 0.3) | bool), ((.sr10 >= 0.3 and .sr10 < 0.7) | bool), ((.vret / 30) | clip(0; 2)), ((.vnew / 30) | clip(0; 2)), ((.trest < 1.5) | bool), ((.n < 10) | bool), ((.b10 - 30) / 5), (((.b10 - 30) / 5) * ((.b10 - 30) / 5))]}) | (map(select(.sd < "2026-12-01"))) as $tr | (map(select(.sd >= "2026-12-01"))) as $te | ($tr | length) as $N | ($tr[0].x | length) as $K | (reduce range(0; 400) as $it (([range(0; $K) | 0] | .[0] = (0 - 1.87)); . as $w | ($tr | reduce .[] as $r ([range(0; $K) | 0]; ((dot($w; $r.x) | sig) - $r.y) as $e | . as $acc | [range(0; $K) as $j | $acc[$j] + $e * $r.x[$j]])) as $g | [range(0; $K) as $j | $w[$j] - 1.0 * ($g[$j] / $N + 0.002 * (if $j == 0 then 0 else $w[$j] end))])) as $w | ($tr | map(.y) | mean) as $p0 | def ll($p): if .y == 1 then (0 - ($p | log)) else (0 - ((1 - $p) | log)) end; def ev($rows): ($rows | map(. + {p: (dot($w; .x) | sig)})) as $R | {n: ($R | length), rate: ($R | map(.y) | mean | r4), ll_model: ($R | map(ll(.p)) | mean | r4), ll_base: ($R | map(ll($p0)) | mean | r4), brier_model: ($R | map((.p - .y) * (.p - .y)) | mean | r4), brier_base: ($R | map(($p0 - .y) * ($p0 - .y)) | mean | r4), auc: (($R | map(select(.y == 1) | .p)) as $pos | ($R | map(select(.y == 0) | .p)) as $neg | ([$pos[] as $a | $neg[] as $b | if $a > $b then 1 elif $a == $b then 0.5 else 0 end] | mean | r4)), quint: ($R | sort_by(.p) | . as $s | [range(0; 5) as $q | $s[(($q * length / 5) | floor):((($q + 1) * length / 5) | floor)] | {n: length, p: (map(.p) | mean | r4), rate: (map(.y) | mean | r4)}]), top10: ($R | sort_by(0 - .p) | .[0:((length / 10) | floor)] | {n: length, p: (map(.p) | mean | r4), rate: (map(.y) | mean | r4)})}; {w: ($w | map(r4)), p0: ($p0 | r4), train: ev($tr), test: ev($te)}' $OUT/pg2.jsonl
```

Fitted weights: `[-2.4584, 0.35, -0.1195, 0.2872, 0.0998, 0.5314, -0.0312, 0.1693, -0.0972, 0.0794, 0.3538, 0.1497, 0.1158]`.
The no-lineup variant drops features 7 and 8 (`vret`, `vnew`): weights `[-2.4479, 0.3403, -0.1245, 0.2901, 0.0937, 0.5378, -0.0417, 0.0655, 0.3484, 0.1466, 0.1222]`.

## 5. `pred.jsonl` (3,242 rows)

Same feature vector with the weights above hard-coded, applied to every played row with `b10 >= 20` on the same team. Adds `y` (shock), `sev`, `p`, and rung hits `hp10`, `hr10`, `ha10`, `hp25`, `hr25`, `ha25` (null when the rung is below 4 points / 2 rebounds / 2 assists or the player has fewer than 10 earlier games).

## 6. `fcj.jsonl` (2,750 rows): last pre-tip production forecast joined to the box row

```
cat $OUT/pg2.jsonl research/claude_architect/reports/CLA-053_scripts/fc_rows.jsonl | jq -s -c 'def nrm: ascii_downcase | gsub("[^a-z]"; ""); def ep: (.[0:19] + "Z") | fromdateiso8601; (map(select(.b10 != null)) | reduce .[] as $r ({}; .[$r.g + "|" + ($r.nm | nrm)] = $r)) as $PG | [.[] | select(.pm != null and .b10 == null) | . as $f | ($PG[$f.e + "|" + ($f.k | nrm)]) as $r | select($r != null) | select(($f.f | ep) <= $r.ts) | {key: ($f.e + "|" + ($f.k | nrm)), f: ($f.f | ep), fst: $f.st, pm: $f.pm, bp: $f.bp, bs: $f.bs, cs: $f.cs, lead: (($r.ts - ($f.f | ep)) / 3600)} + ($r | {g, id, sd, nm, min, b10, l3, last, sd10, sr10, sl, gap, vret, vout, vprev, vnew, nret, trest, n, newteam, st, pf36})] | group_by(.key) | map(max_by(.f)) | .[]' > $OUT/fcj.jsonl
```

Forecast fetch times come in two formats (`...Z` and `...+00:00` with microseconds); `ep` handles both. `fst` is the forecast status, `pm` projected minutes, `bs` spread, `bp` blowout probability, `lead` hours before tip.

## 7. `notes.jsonl` (1,059 rows): distinct ESPN/RotoWire notes

```
cat data/raw/nba_v2/injuries/*.json | jq -c '.timestamp as $ts | .injuries[] | .displayName as $tm | .injuries[] | {ts: $ts, tm: $tm, nm: .athlete.displayName, status, d: .date, sc: .shortComment, fs: (.details.fantasyStatus.abbreviation // null), ty: (.details.type // null)}' | jq -s -c 'group_by(.nm + "|" + .d) | map(min_by(.ts)) | .[]' > $OUT/notes.jsonl
```

The stream stops with a parse error at a corrupt snapshot late on 2026-12-19, so the extract ends at snapshot time 2026-12-19T23:04:07Z. A second attempt on `2026-12-2*.json` fails at a corrupt file near the start of Dec 20. Both files need to be found and quarantined (ticket T8).

## 8. Analysis passes (all on the files above; same conventions)

| Report section | Input | What the pass does |
|---|---|---|
| 3.1 | `pg2` | `gap == 0`, same team, `b10 >= 10`; group by role (`sr10`) and `b10` tier; absence, shock, severe, +6, mean and SD of `min - b10` |
| 3.2 rungs | `pg2` | Core rows that played with `n20 >= 10`; hit of `stat >= k?10` by `min / b10` bin and by shock |
| 3.2 priced | `../CLA-053_scripts/nba_panel_box.jsonl` | `j == "ok"`, ask 0.80-0.97, `pm >= 20`, threes excluded; hit and mean ask by `am / pm` bin, side and market |
| 3.3 | `pg2` | Core shocks; first matching cause in the listed order; overlapping labels; rung hits by cause |
| 3.4 | `pg2` | One table per signal: played, shocks, mean `min - b10`, absences |
| 3.5 | `fcj` | `pm >= 24`; DNP by status; errors of `pm`, `b10`, `l3`; residual and shock vs `pm` by flag, spread, blowout probability |
| 3.5 stability | `pg2` | Four flags by period (`sd` before / from 2026-12-01) |
| 3.6 paired test | `pred` | Per-row Brier difference vs a constant, summed by game; `se = sqrt(G/(G-1) * sum((D_g - n_g*dbar)^2)) / N` |
| 3.7 | `pred` + panel | Join on game id and lower-cased name letters; hit minus ask by tier and by flag |
| 3.8 | `fcj`, `pg2` | DNP by forecast status; absence by rest and by last-game drop |
| 3.9 | `pg2` + `notes` | Each note joined to the player's next game within 30 h (latest note per game); keyword labels on the lower-cased text |
| 3.10 | `box_full` + `pg2` | Rotation size = players with 10+ minutes per team-game; previous game and tonight vs the mean of the five games before the previous one |
| 4.5 | `pg2` | Mean and SD of `min - b10` and `min / b10` in the normal, moderate and severe components |
| Intervals | any one-line JSON | Wilson 95% from `[k, n]` pairs |
