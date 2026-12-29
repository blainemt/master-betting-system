# CLA-689 scripts and extracts

Every number in the report comes from the inline `jq` programs below, run as single lines from the shell with absolute paths. `python3` needed approval in this runner and was not used, so `cla689_news_steam_gate_v2.py` is a port that has **never been executed**. No SQLite database, `-wal` or `-shm` file, or parquet file was opened.

**Holdout.** Injury snapshots are filtered to capture times before 2026-12-27 00:00 PT (`ts < 1798358400`). Forecast files are read for Dec 1–26 only. Graded legs come from `CLA-645_scripts/e645.jsonl`, which ends on Dec 26. No Dec 27+ result was read. The schedule file holds Dec 27–28 *fixtures* (ids and tip times, no scores) because the scoreboard glob includes them; they are used only to find a team's next game.

Below, `R` = `/workspace/master-betting/research/claude_architect/reports` and `D` = `/workspace/master-betting/data`. The commands that actually ran had the full paths typed in, because the runner refuses `$VAR`.

## Files

| File | Rows | What it is |
|---|---:|---|
| `st689.jsonl` | 16,637 | Slim ESPN NBA status rows from 142 distinct snapshots (Nov 25 – Dec 26, 18:15 PT): `ts` capture, `tm` ESPN team, `id` athlete id, `nm`, `st` status, `d` ESPN item stamp |
| `ev689_raw.jsonl` | 325 | Out transitions (status Out, absent or not Out in the previous global snapshot) |
| `pm689.jsonl` | large | Forecast projected minutes by athlete and fetch time (`data/predictions/nba_2026-12-*.json`, Dec 1–26) |
| `ev689b.jsonl` | 325 | Events + `fpm` (max forecast minutes in the 7 days before the event, non-Out rows only) |
| `sched689.jsonl` | — | ESPN NBA schedule (event id, tip, team abbreviations) from `data/raw/nba_v2/scoreboard` |
| `ev689c.jsonl` | 325 | Events + next scheduled game `g`, `tip`, `opp`, and tracker `pmn` |
| `n689.jsonl` | 15,312 | NBA e645 legs with news counts (stamp clock `nw`/`nws`, seen clock `nwL`/`nwsL`, 30-minute players `nw30`/`nws30`), coverage `cov4h`, `snap_age_min` |
| `q1_forward_news_cells.json` | — | Steam × news cells, IS (Dec 3–21) and OOS (Dec 22–26) |
| `q2_walkforward_brier.json`, `q2b_walkforward_flagged_days.json` | — | Expanding-window offsets, Brier vs mid |
| `q3_news_age_forward.json` | — | Minutes since latest Out event at the placement quote |
| `q4_buckets_all_sports.json` | — | Calibration by sport × band, side × market, steam (all three tracker sports) |
| `q5_nhl_goalie_window_forward.json` | — | CLA-653 P4 replicated on Dec 22–26 |
| `q6_pooled_concentration_replace.json` | — | Pooled cells, per-game concentration, replace-leg simulation, flag shares |
| `q7_floor90_interaction.json` | — | S653 cells split at a 90c placement mid; 90c screen × steam |
| `q8_upsteam90_decomp.json` | — | S689-1 decomposition |
| `multiple_testing_ledger.jsonl` | 10 | 181 cells, 0 promoted |
| `cla689_news_steam_gate_v2.py` | — | Unexecuted shadow-gate port |

## Programs

### A. `st689.jsonl`

```
grep -h "" D/raw/nba_v2/injuries/2026-11-*.json D/raw/nba_v2/injuries/2026-12-0*.json D/raw/nba_v2/injuries/2026-12-1*.json D/raw/nba_v2/injuries/2026-12-2[0-6]*.json | jq -c -R 'fromjson? | select(.timestamp != null) | (.timestamp[0:19] + "Z" | fromdateiso8601) as $ts | select($ts < 1798358400) | .injuries[]? | .injuries[]? | {ts: $ts, tm: (.athlete.team.abbreviation // null), id: ((.athlete.links[0].href // "") | capture("/id/(?<i>[0-9]+)").i // null), nm: .athlete.displayName, st: .status, d: (if .date then (.date[0:16] + ":00Z" | fromdateiso8601) else null end)}' > R/CLA-689_scripts/st689.jsonl
```

The snapshot files are single-line JSON with no trailing newline; `grep -h ""` emits one line per file, and `fromjson?` skips the corrupt Dec 19/20 files.

### B. `ev689_raw.jsonl`

```
jq -s -c '(map(.ts)|unique) as $S | ($S | to_entries | reduce .[] as $e ({}; .[($e.value|tostring)] = $e.key)) as $IX | map(select(.id != null)) | group_by(.id)[] | (sort_by(.ts) | unique_by(.ts)) as $r | range(0; $r|length) as $k | $r[$k] as $c | ($IX[($c.ts|tostring)]) as $i | select($i > 0) | $S[$i-1] as $tprev | (if $k > 0 and $r[$k-1].ts == $tprev then $r[$k-1].st else "NL" end) as $fr | select($c.st == "Out" and $fr != "Out") | {id: $c.id, nm: $c.nm, t: $c.tm, fr: $fr, to: $c.st, d: $c.d, tprev: $tprev, tseen: $c.ts}' R/CLA-689_scripts/st689.jsonl > R/CLA-689_scripts/ev689_raw.jsonl
```

### C. Tracker minutes (`ev689.jsonl`, intermediate; its schedule join was wrong and is replaced in E)

```
cat R/CLA-689_scripts/ev689_raw.jsonl R/CLA-114_scripts/ft.jsonl | jq -c -n 'def nrm: ascii_downcase | gsub("[^a-z]"; ""); def tm: {"UTAH":"UTA","GS":"GSW","NY":"NYK","SA":"SAS","NO":"NOP","WSH":"WAS"}[.] // .; reduce inputs as $r ({E:[], P:{}, G:{}}; if ($r|has("tseen")) then .E += [$r] elif $r.s == "nba" then (if $r.pmn != null then .P[($r.pl|nrm) + "|" + $r.tm] += [[$r.t, $r.pmn]] else . end) | .G[$r.g] = {gm: $r.gm, tip: $r.tip} else . end) | .P |= map_values(sort_by(.[0])) | . as $D | ($D.G | to_entries | map(.value + {g: .key} | . + {tms: (.gm|split("@"))})) as $GL | $D.E[] | . as $e | ($e.t|tm) as $T | ($e.d // $e.tseen) as $ref | ([$GL[] | select((.tms|index($T)) != null and .tip > $ref)] | sort_by(.tip) | .[0]) as $ng | (($D.P[($e.nm|nrm) + "|" + $T] // []) | map(select(.[0] < $ref and .[0] > ($ref - 1209600))) | last) as $pm | $e + {T: $T, g: ($ng.g // null), tip: ($ng.tip // null), pmn: ($pm[1] // null), pmn_age_h: (if $pm then (($ref - $pm[0])/3600|floor) else null end)}' > R/CLA-689_scripts/ev689.jsonl
```

### D. Forecast minutes (`pm689.jsonl`, `ev689b.jsonl`)

```
cat D/predictions/nba_2026-12-0*.json D/predictions/nba_2026-12-1*.json D/predictions/nba_2026-12-2[0-6]*.json | jq -c 'select(.players != null and .fetched_at != null) | (.fetched_at[0:19] + "Z" | fromdateiso8601) as $fa | .players | to_entries[] | .value | select(.athlete_id != null and .projected_minutes != null) | {fa: $fa, id: (.athlete_id|tostring), pm: ((.projected_minutes*10|round)/10), st: .injury_status}' > R/CLA-689_scripts/pm689.jsonl

cat R/CLA-689_scripts/ev689.jsonl R/CLA-689_scripts/pm689.jsonl | jq -c -n 'reduce inputs as $r ({E:[], P:{}}; if ($r|has("tseen")) then .E += [$r] elif ($r.st // "") != "Out" then .P[$r.id] += [[$r.fa, $r.pm]] else . end) | .P as $P | .E[] | . as $e | ($e.d // $e.tseen) as $ref | (($P[$e.id] // []) | map(select(.[0] < $ref and .[0] > ($ref - 604800))) | map(.[1]) | max) as $fm | $e + {fpm: $fm}' > R/CLA-689_scripts/ev689b.jsonl
```

### E. Schedule and next-game join (`sched689.jsonl`, `ev689c.jsonl`)

```
cat D/raw/nba_v2/scoreboard/2026-11-2*.json D/raw/nba_v2/scoreboard/2026-11-30.json D/raw/nba_v2/scoreboard/2026-12-*.json | jq -c '.events[]? | {g: .id, tip: (.date[0:16] + ":00Z" | fromdateiso8601), tms: [.competitions[0].competitors[] | .team.abbreviation]}' | jq -s -c 'unique_by(.g) | .[]' > R/CLA-689_scripts/sched689.jsonl

cat R/CLA-689_scripts/sched689.jsonl R/CLA-689_scripts/ev689b.jsonl | jq -c -n 'reduce inputs as $r ({S:[], E:[]}; if ($r|has("tms")) then .S += [$r] else .E += [$r] end) | .S as $S | .E[] | . as $e | ($e.d // $e.tseen) as $ref | ([$S[] | select((.tms|index($e.t)) != null and .tip > $ref)] | sort_by(.tip) | .[0]) as $ng | $e + {g: ($ng.g // null), tip: ($ng.tip // null), opp: (($ng.tms // []) - [$e.t] | .[0])}' > R/CLA-689_scripts/ev689c.jsonl
```

### F. Event parity with CLA-114 `ev.jsonl`

```
cat R/CLA-114_scripts/ev.jsonl R/CLA-689_scripts/ev689c.jsonl | jq -c -n 'reduce inputs as $r ({A:{}, B:{}, Bp:{}, Bb:{}, BB:{}}; if ($r|has("ty")) then (if (($r.to // "")|test("Out")) and ((($r.fr // "")|test("Out"))|not) and $r.d != null and $r.g != null then .BB[$r.id + "|" + $r.g] = ($r.b10 // 0) | (if ($r.b10 // 0) >= 20 then .A[$r.id + "|" + $r.g] = 1 else . end) else . end) elif $r.g != null and $r.d != null then .Bb[$r.id + "|" + $r.g] = 1 | (if (($r.fpm // 0) >= 20 or ($r.pmn // 0) >= 20) then .B[$r.id + "|" + $r.g] = 1 else . end) else . end) | . as $D | {A:(.A|length), B_allOut:(.Bb|length), B20:(.B|length), A_in_Ball:([.A|keys[] as $k | select($D.Bb[$k] != null)] | length), A_in_B20:([.A|keys[] as $k | select($D.B[$k] != null)] | length), B20_notA_b10:([.B|keys[] as $k | select($D.A[$k] == null) | $D.BB[$k]]|group_by(. == null)|map(length))}'
```

Output: `{"A":148,"B_allOut":315,"B20":154,"A_in_Ball":120,"A_in_B20":109,"B20_notA_b10":[8,37]}`.

### G. Leg panel `n689.jsonl`

```
cat R/CLA-689_scripts/ev689c.jsonl R/CLA-689_scripts/st689.jsonl R/CLA-645_scripts/e645.jsonl | jq -c -n 'def tm: {"UTAH":"UTA","GS":"GSW","NY":"NYK","SA":"SAS","NO":"NOP","WSH":"WAS"}[.] // .; reduce inputs as $r ({E:{}, S:{}, L:[]}; if ($r|has("tseen")) then (if $r.g != null and $r.d != null and ((($r.fpm // 0) >= 20) or (($r.pmn // 0) >= 20)) then .E[$r.g] += [{d: $r.d, ts: $r.tseen, t: ($r.t|tm), m: ([($r.fpm // 0), ($r.pmn // 0)]|max)}] else . end) elif ($r|has("st")) then .S[($r.ts|tostring)] = 1 elif $r.s == "nba" then .L += [$r] else . end) | (.S|keys|map(tonumber)|sort) as $SN | .E as $E | .L[] | . as $x | (.l|split(":")[0]|split("-")) as $p | ($p[2][0:3]) as $pt | ($x.t0 + 28800) as $u0 | ($x.t1 + 28800) as $u1 | ($E[$x.g] // []) as $ev | ($SN | map(select(. <= $u1 and . >= ($u1 - 14400))) | length) as $cov | ($SN | map(select(. <= $u1)) | last) as $lastsnap | {l, d, g, mk, sd:(.l|split(":")[1]), y, a0, b0, a1, b1, m0:((.a0+.b0)/2), m1:((.a1+.b1)/2), lead1:(((.tip - .t1)/60)|floor), pt:$pt, cov4h:$cov, snap_age_min:(if $lastsnap then (($u1 - $lastsnap)/60|floor) else null end), nw:([$ev[]|select(.d > $u0 and .d <= $u1)]|length), nws:([$ev[]|select(.d > $u0 and .d <= $u1 and .t == $pt)]|length), nwL:([$ev[]|select(.d > $u0 and .d <= $u1 and .ts <= $u1)]|length), nwsL:([$ev[]|select(.d > $u0 and .d <= $u1 and .ts <= $u1 and .t == $pt)]|length), nw30:([$ev[]|select(.d > $u0 and .d <= $u1 and .m >= 30)]|length), nws30:([$ev[]|select(.d > $u0 and .d <= $u1 and .m >= 30 and .t == $pt)]|length), gev:($ev|length)}' > R/CLA-689_scripts/n689.jsonl
```

e645 times are PT clock strings parsed as Z, so `+ 28800` gives true UTC (CLA-653 README). The ESPN stamps and snapshot times are true UTC.

### H. Leg-level parity with `n653.jsonl` and coverage by date

```
cat R/CLA-653_scripts/n653.jsonl R/CLA-689_scripts/n689.jsonl | jq -c -n 'def nc(a;b): if a > 0 then "same" elif b > 0 then "opp" else "none" end; reduce inputs as $r ({A:{}, R:[]}; if ($r|has("age_news")) then .A[$r.l + "|" + $r.d] = nc($r.nws; $r.nw) else .R += [$r] end) | .A as $A | .R | {n:length, bydate_cov:(group_by(.d)|map({d:.[0].d, n:length, cov:(map(select(.cov4h>0))|length), gev:(map(select(.gev>0))|length)})), parity:(map(select(.d <= "2026-12-21") | {p: $A[.l + "|" + .d], q: nc(.nws; .nw)}) | group_by([.p,.q]) | map({k:(.[0].p + ">" + .[0].q), n:length}))}'
```

Parity output (CLA-653 class > CLA-689 class): none>none 8,606; opp>opp 1,283; same>same 1,355; none>opp 67; none>same 43. No leg lost a news class.

### Shared helpers (prefixed to Q1, Q4, Q6–Q8)

```
def cse(f): (map(f)|add/length) as $mu | (group_by(.g) | map((map(f)|add) - (length*$mu))) as $s | ($s|length) as $G | (if $G > 1 then ((($s|map(.*.)|add) * $G/($G-1)) | sqrt) / (.|length) else null end); def r1: . * 1000 | round / 10; def st: if (.m1-.m0) <= -0.02 then "against" elif (.m1-.m0) >= 0.02 then "with" else "flat" end; def nc: if .nws > 0 then "same" elif .nw > 0 then "opp" else "none" end; def ncL: if .nwsL > 0 then "same" elif .nwL > 0 then "opp" else "none" end;
```

`cell` = `{n, g, hit, sa (screen ask), pm (placement mid), r = mean(y − m1), se = game-clustered SE of r, bm = Brier of m1}`. Screen set (unchanged from CLA-653) plus coverage: `(.a0-.b0) <= 0.0501 and .b0 >= 0.30 and .m0 >= 0.85 and .a0 <= 0.99 and (.a1-.b1) <= 0.0501 and .b1 >= 0.30 and .cov4h > 0`. Window `w` = IS if `d <= "2026-12-21"`, else OOS.

### Q1 forward news cells

```
jq -s -c '<helpers> def cell: if length == 0 then {n:0} else {n:length, g:(map(.g)|unique|length), hit:(map(.y)|add/length|r1), sa:(map(.a0)|add/length|r1), pm:(map(.m1)|add/length|r1), r:(map(.y-.m1)|add/length|r1), se:((cse(.y-.m1) // 0)|r1), bm:(map((.m1-.y)*(.m1-.y))|add/length*100000|round/100000)} end; map(select(<screen set>) | . + {st: st, nc: nc, ncL: ncL, w: (if .d <= "2026-12-21" then "IS" else "OOS" end)}) | {panel: (group_by(.w) | map({w: .[0].w, n: length, g: (map(.g)|unique|length), dates: (map(.d)|unique|length)})), cells: [group_by([.w, .st, .nc])[] | {w: .[0].w, st: .[0].st, nc: .[0].nc} + cell], cells_live: [map(select(.st == "against")) | group_by([.w, .ncL])[] | {w: .[0].w, ncL: .[0].ncL} + cell], oos_against_side: [map(select(.w == "OOS" and .st == "against")) | group_by([.nc, .sd])[] | {nc: .[0].nc, sd: .[0].sd} + cell], oos_against3c: [map(select(.w == "OOS" and (.m1-.m0) <= -0.0299)) | group_by(.nc)[] | {nc: .[0].nc} + cell]}' R/CLA-689_scripts/n689.jsonl > R/CLA-689_scripts/q1_forward_news_cells.json
```

### Q2 walk-forward Brier (`q2_walkforward_brier.json`)

```
jq -s -c 'def st: …; def cls($L): if st != "against" then "other" elif ((if $L then .nwL else .nw end) > 0) then "news_against" else "none_against" end; def cl: [([.,0.995]|min),0.005]|max; def score($L; $k; $start): (map(. + {c: cls($L)})) as $A | ($A|map(.d)|unique|sort) as $D | [ $D[] as $t | select($t >= $start) | ($A|map(select(.d < $t))) as $tr | ($A|map(select(.d == $t))) as $te | (["none_against","news_against"] | map(. as $c | ($tr|map(select(.c == $c))) as $x | {key:$c, value:(if ($x|length) > 0 then (($x|map(.y-.m1)|add/length) * (($x|length)/(($x|length)+$k))) else 0 end)}) | from_entries) as $del | $te[] | . as $r | {d: $t, c: .c, bm: ((.m1-.y)*(.m1-.y)), bo: (((.m1 + ($del[.c] // 0))|cl) - .y | . * .)} ] | {n: length, brier_mid: …, brier_s653: …, flagged: (map(select(.c != "other")) | {n, bm, bo}), by_date: …}; map(select(<screen set>)) | {wf_stamp_k100_all: score(false; 100; "2026-12-10"), wf_stamp_k100_oos: score(false; 100; "2026-12-22"), wf_stamp_k0_oos: score(false; 0; "2026-12-22"), wf_live_k100_all: score(true; 100; "2026-12-10"), wf_live_k100_oos: score(true; 100; "2026-12-22"), wf_live_k0_oos: score(true; 0; "2026-12-22")}' R/CLA-689_scripts/n689.jsonl
```

Q2b (`q2b_walkforward_flagged_days.json`) is the same `score` restricted to flagged legs, with per-date sums `$dd` and day counts `better` (< −1e-7), `worse` (> 1e-7), `tie`, and the offsets in force on Dec 22. The `by_date` counts in `q2_walkforward_brier.json` count days with no flagged legs as "worse"; use Q2b.

### Q3 news age at the placement quote

```
cat R/CLA-689_scripts/ev689c.jsonl R/CLA-689_scripts/st689.jsonl R/CLA-645_scripts/e645.jsonl | jq -c -n '<tm, cse, r1, cell> def bk: if . == null then "a_none" elif . < 20 then "b_0-20" elif . < 60 then "c_20-60" elif . < 180 then "d_60-180" else "e_180+" end; reduce inputs as $r ({E:{}, S:{}, L:[]}; if ($r|has("tseen")) then (<qualifying event, as G>) elif ($r|has("st")) then .S[($r.ts|tostring)] = 1 elif $r.s == "nba" and <clean last book, m1 >= 0.85, a1 <= 0.99> then .L += [$r] else . end) | (.S|keys|map(tonumber)|sort) as $SN | .E as $E | [.L[] | . as $x | (.l|split(":")[0]|split("-")[2][0:3]) as $pt | ($x.t1 + 28800) as $u1 | select(($SN | map(select(. <= $u1 and . >= ($u1 - 14400))) | length) > 0) | ($E[$x.g] // []) as $ev | ([$ev[] | select(.d <= $u1) | ($u1 - .d)/60] | min) as $age | ([$ev[] | select(.d <= $u1 and .t == $pt) | ($u1 - .d)/60] | min) as $ages | ([$ev[] | select(.d <= $u1 and .ts <= $u1) | ($u1 - .ts)/60] | min) as $ageL | {g, y, m1: ((.a1+.b1)/2), w: …, b: ($age|bk), bs: ($ages|bk), bL: ($ageL|bk)}] | {any_stamp: [group_by([.w, .b])[] | …], same_stamp: [map(select(.bs == "b_0-20" or .bs == "c_20-60")) | group_by([.w, .bs])[] | …], any_seen: [group_by([.w, .bL])[] | …]}' > R/CLA-689_scripts/q3_news_age_forward.json
```

### Q4 calibration buckets, all tracker sports

```
jq -s -c '<cse, r1> def cell: … {n, g, hit, pm, pa (placement ask), r, ra (= y − a1), se, bm}; def band: if .m1 >= 0.95 then "95+" elif .m1 >= 0.90 then "90-95" else "85-90" end; def st: …; map(select(.a1 != null and .b1 != null and .a0 != null and .b0 != null and (.a1-.b1) <= 0.0501 and .b1 >= 0.30) | . + {m0: ((.a0+.b0)/2), m1: ((.a1+.b1)/2), sd: (.l|split(":")[1]), w: …, prot: (.l|test("PROT"))} | select(.m1 >= 0.85 and .a1 <= 0.99)) | {by_band: [group_by([.s, .w, band])[] | …], by_side: [group_by([.s, .mk, .sd, .w])[] | …], screen_steam: [map(select((.a0-.b0) <= 0.0501 and .b0 >= 0.30 and .m0 >= 0.85 and .a0 <= 0.99)) | group_by([.s, .w, st])[] | …], prot: (map(select(.prot)) | cell)}' R/CLA-645_scripts/e645.jsonl
```

### Q5 NHL goalie window, forward

```
jq -s -c '<cse, r1> def b5: . * 100000 | round / 100000; map(select(.s == "nhl" and (.tip % 86400) >= 55800 and (.a0-.b0) <= 0.0501 and .b0 >= 0.30 and (.a1-.b1) <= 0.0501 and .b1 >= 0.30) | (.tip - (.tip % 86400) + 52200) as $c | . + {m0: ((.a0+.b0)/2), m1: ((.a1+.b1)/2), pre0: (.t0 < $c), pre1: (.t1 < $c), w: …}) | [group_by([.w, .pre0, .pre1])[] | {w, first, last, n, g, hit, m0, m1, mv: (map(.m1-.m0|fabs)|add/length*100|round/100), r0: (map(.y-.m0)|add/length|r1), se0: ((cse(.y-.m0) // 0)|r1), b0: (map((.m0-.y)*(.m0-.y))|add/length|b5), b1: (map((.m1-.y)*(.m1-.y))|add/length|b5)}]' R/CLA-645_scripts/e645.jsonl
```

`mv` is the mean absolute move in dollars (0.01 = 1c).

### Q6 pooled cells, concentration, replace simulation

```
jq -s -c '<helpers> def cell: {n, g, r, se, z = r / se}; map(select(<screen set>) | . + {st, nc, ncL, w}) | . as $A | (map(select(.st == "flat" and .nc == "none"))) as $F | {pooled_stamp: [map(select(.st == "against")) | group_by(.nc)[] | …], pooled_live: [… group_by(.ncL) …], oos_against_all: …, is_against_all: …, oos_same_by_game: …, oos_none_by_game: …, replace_sim: [["stamp","live"][] as $def | ["IS","OOS"][] as $w | ($A | map(select(.w == $w and .st == "against" and ((if $def == "stamp" then .nc else .ncL end) == "none")))) as $Q | [$Q[] | . as $q | ($F | map(select(.d == $q.d and .g != $q.g and .m1 >= $q.m1))) as $C | select(($C|length) > 0) | {gain: (($C|map(.y)|add/length) - $q.y), dm: (($C|map(.m1)|add/length) - $q.m1)}] as $R | {def: $def, w: $w, flagged: ($Q|length), replaceable: ($R|length), gain_pp: …, mid_gap_pp: …}], share_flag: …}' R/CLA-689_scripts/n689.jsonl
```

### Q7 and Q8

Q7: screen set; `f90 = (.m1 >= 0.90)`; `after_floor90` groups AGAINST legs by `[w, f90, nc]`; `screen_ge90_against` keeps `m0 >= 0.90` and groups by `[w, st]`.
Q8: screen set with `m0 >= 0.90` instead of 0.85; WITH legs grouped by side, news class, `m1 >= 0.95`, market, and `d <= "2026-12-13"`; flat legs by band for comparison.
The full bodies are the Q1 helpers plus those `group_by` keys; they were run exactly as shown in the session log.
