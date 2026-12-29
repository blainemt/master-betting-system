# CLA-063 reproduction notes

All passes are single-line `jq` programs run from the repo root. Python and DuckDB were blocked in the runner, and `jq -f` is blocked too, so each program has to be pasted inline. `R=research/claude_architect/reports` below is shorthand; type the path in full where the runner rejects shell variables.

Inputs (all read-only):

- `research/mlb_specialist/samples/sc.csv` — one day of pitch-level Statcast (2025-07-04, 4,424 rows, 119 columns).
- `$R/CLA-070_scripts/sc_slim.jsonl` — 47-field extract of the same file (strings; `pt` pitch type, `z` zone, `d` description, `ev` events, `ty` type, `st` stand, `pth` pitcher hand, `tb` half-inning, `ab`/`pn` at-bat and pitch number, `ls` launch speed, `lsa` launch_speed_angle, `rs` release speed, `ppa` prior plate appearances by the batter in the game).
- `research/freebuff_runs/fbq530_work/raw/sched_2023.json`, `sched_2024.json`, `sched_2025.json` — cached Stats API schedules.
- `$R/CLA-070_scripts/wf_buckets.jsonl` — the specialist's strikeout and outs calibration buckets, flattened (`v` feature set, `stat`, `yr`, `k` rung, `side`, `band`, `n`, `pred`, `hit`). Buckets are folded onto the favoured side.
- `research/mlb_specialist/backtests/batter_results_proj.json`, `kalshi_edge2_batter_proj.json`, `kalshi_edge2_raw_v2nolu.json`.

## 1. Column fill counts (report 3.2) -> `sc_fill.json`

A leading comma is added to each line so that an empty first field is not dropped (the trap noted in CLA-070).

```sh
jq -R -s -c 'split("\n") | map(select(length>0)) | (.[0] | gsub("[^A-Za-z0-9_,]";"") | split(",")) as $h | .[1:] | map("," + . | [match(",(\"(?:[^\"]|\"\")*\"|[^,]*)"; "g").captures[0].string]) | {rows:length, hdr:($h|length), bad:(map(select(length != ($h|length)))|length), fill:([range(0; $h|length) as $i | {c:$h[$i], i:$i, n:(map(select(.[$i] != null and .[$i] != "" and .[$i] != "\"\"")) | length)}])}' research/mlb_specialist/samples/sc.csv > $R/CLA-063_scripts/sc_fill.json
```

Check: `rows` 4424, `hdr` 119, `bad` 0; eight columns with `n` = 0.

## 2. Raw byte share per column (report 3.2, 8) -> `sc_bytes.json`

```sh
jq -R -s -c 'split("\n") | map(select(length>0)) | (.[0] | gsub("[^A-Za-z0-9_,]";"") | split(",")) as $h | .[1:] | map("," + . | [match(",(\"(?:[^\"]|\"\")*\"|[^,]*)"; "g").captures[0].string | length]) | . as $r | ([$r[]|add]|add) as $tot | {tot:$tot, cols:([range(0; $h|length) as $i | {c:$h[$i], b:([$r[]|.[$i]]|add)}] | sort_by(0 - .b) | map({c, b, pct:((.b*1000/$tot|round)/10)}))}' research/mlb_specialist/samples/sc.csv > $R/CLA-063_scripts/sc_bytes.json
```

Tier shares are sums of `pct` over the column lists in report section 3.2: A 14.2, B 22.6, C 6.4, D 8.5 (total 51.7); trajectory group 20.4.

## 3. Games with probable pitchers 2023-2025 (report 3.3, 4.7) -> `games_pp.jsonl`

```sh
cat research/freebuff_runs/fbq530_work/raw/sched_2023.json research/freebuff_runs/fbq530_work/raw/sched_2024.json research/freebuff_runs/fbq530_work/raw/sched_2025.json | jq -c '.dates[].games[] | select(.gameType=="R" and (.status.detailedState=="Final" or .status.detailedState=="Completed Early")) | {pk:.gamePk, y:(.season|tonumber), d:.officialDate, t:.gameDate, gn:.gameNumber, dh:.doubleHeader, sgn:.seriesGameNumber, gis:.gamesInSeries, v:.venue.id, hid:.teams.home.team.id, aid:.teams.away.team.id, hp:(.teams.home.probablePitcher.id // null), ap:(.teams.away.probablePitcher.id // null), hs:.teams.home.score, as:.teams.away.score, inn:(.linescore.innings|length), cond:(.weather.condition // null), temp:(.weather.temp // null), wind:(.weather.wind // null)}' > $R/CLA-063_scripts/games_pp.jsonl
```

7,303 rows; 14 game keys appear twice (suspended games), so every later pass starts with `unique_by(.pk)` (7,289 games).

## 4. Per-start prior sample and rest (report 3.3) -> `starts_2024_2025.json`

`nc` = the pitcher's earlier starts in the same season; `prev` = his starts in the previous season; `rest` = days since his previous start that season.

```sh
jq -s -c 'unique_by(.pk) | sort_by(.d, .t) | [.[] | {pk, y, d, m:(.d[5:7]), p:.hp, team:.hid}, {pk, y, d, m:(.d[5:7]), p:.ap, team:.aid}] | map(select(.p != null)) | . as $s | (reduce $s[] as $r ({}; .["\($r.y)|\($r.p)"] += 1)) as $tot | (reduce $s[] as $r ({cnt:{}, last:{}, out:[]}; "\($r.y)|\($r.p)" as $k | (.cnt[$k] // 0) as $c | (.last[$k] // null) as $l | .out += [$r + {nc:$c, prev:($tot["\($r.y - 1)|\($r.p)"] // 0), rest:(if $l == null then null else ((($r.d + "T00:00:00Z")|fromdate) - (($l + "T00:00:00Z")|fromdate))/86400 end)}] | .cnt[$k] = $c + 1 | .last[$k] = $r.d) | .out) | map(select(.y >= 2024))' $R/CLA-063_scripts/games_pp.jsonl > $R/CLA-063_scripts/starts_2024_2025.json
```

The month table is a `group_by(.m)` over this file with shares of `nc==0`, `nc<=1`, `nc<5`, `prev==0`, `prev<10`, `prev<10 and nc<5`. Rest buckets: `rest<=4`, `==5`, `==6`, `7..9`, `10..20`, `>20` over rows with a non-null `rest` (8,975).

## 5. Park run factor stability (report 4.7)

Per team-season: total runs per game at home divided by total runs per game on the road; pairs keep teams whose modal home venue is the same in both seasons; Pearson r of the log factors.

```sh
jq -s -c 'def corr(a): (a|length) as $n | ((a|map(.[0])|add)/$n) as $mx | ((a|map(.[1])|add)/$n) as $my | ((a|map((.[0]-$mx)*(.[1]-$my))|add)) as $sxy | ((a|map((.[0]-$mx)*(.[0]-$mx))|add)) as $sxx | ((a|map((.[1]-$my)*(.[1]-$my))|add)) as $syy | {n:$n, r:(($sxy/(($sxx*$syy)|sqrt))*1000|round/1000)}; unique_by(.pk) | map(select(.hs != null)) as $g | (reduce ($g | group_by([.y,.aid])[] | {k:"\(.[0].y)|\(.[0].aid)", n:length, r:(map(.hs+.as)|add)}) as $x ({}; .[$x.k] = $x)) as $road | [$g | group_by([.y,.hid])[] | {y:.[0].y, t:.[0].hid, hn:length, hr:(map(.hs+.as)|add), v:(group_by(.v)|max_by(length)|.[0].v)} | . as $h | $road["\($h.y)|\($h.t)"] as $r | $h + {lpf:((($h.hr/$h.hn)/($r.r/$r.n))|log)}] as $pf | (reduce $pf[] as $x ({}; .["\($x.y)|\($x.t)"] = $x)) as $d | {pairs_23_24:corr([$pf[] | select(.y==2023) | . as $a | $d["2024|\($a.t)"] as $b | select($b != null and $b.v == $a.v) | [$a.lpf, $b.lpf]]), pairs_24_25:corr([$pf[] | select(.y==2024) | . as $a | $d["2025|\($a.t)"] as $b | select($b != null and $b.v == $a.v) | [$a.lpf, $b.lpf]]), pairs_23_25:corr([$pf[] | select(.y==2023) | . as $a | $d["2025|\($a.t)"] as $b | select($b != null and $b.v == $a.v) | [$a.lpf, $b.lpf]])}' $R/CLA-063_scripts/games_pp.jsonl
```

Result: r = 0.195 (n 30), 0.295 (n 28), 0.131 (n 28).

## 6. One-day pitch measurements (report 4.1, 4.2, 4.5, 4.6, 5.2)

Definitions used on `sc_slim.jsonl`:

- tracked: `pt != ""` and `z != ""`.
- starter: the first pitcher (lowest at-bat and pitch number) in each half-inning side of each game, so two per game.
- swing: description matches `swinging_strike|foul|hit_into_play|missed_bunt`; strict whiff: `swinging_strike` or `swinging_strike_blocked`.
- batted ball with exit speed: `ty == "X"` and `ls != ""`; hard-hit: `ls >= 95`; barrel: `lsa == "6"`.
- same side: `st == pth`.
- plate-appearance event: `ev != ""`; trip number: `ppa + 1`.

Starter selection, as used in every pass:

```sh
jq -s -c '(group_by(.gp) | map(group_by(.tb) | map(sort_by((.ab|tonumber), (.pn|tonumber)) | .[0].pit)) | flatten) as $sp | map(. + {sp:(.pit as $p | ($sp | index($p)) != null)}) | map(select(.ev != "")) | group_by(.ppa) | map({trip:((.[0].ppa|tonumber)+1), n:length, vs_sp:(map(select(.sp))|length)})' $R/CLA-070_scripts/sc_slim.jsonl
```

Result: trips 1 to 5 have n = 307, 278, 266, 232, 68 and 273, 268, 148, 7, 0 against the starter.

## 7. Safe-leg tables (report 6.2, 6.3)

```sh
jq -s -c 'def wl($n; $p): (1.96) as $z | (($p + $z*$z/(2*$n) - $z * ((($p*(1-$p) + $z*$z/(4*$n))/$n)|sqrt)) / (1 + $z*$z/$n)); map(select((.band=="90-95" or .band=="95-100") and ((.stat=="k" and .v=="v2nolu") or (.stat=="outs" and (.v=="full" or .v=="v3"))))) | group_by([.stat, .v, .k, .side, .band]) | map({leg:"\(.[0].stat)|\(.[0].v)|\(.[0].k)|\(.[0].side)|\(.[0].band)", n:(map(.n)|add), pred:((map(.n*.pred)|add)/(map(.n)|add)), hit:((map(.n*.hit)|add)/(map(.n)|add)), ys:(sort_by(.yr)|map("\(.yr):\(.n):\(.pred):\(.hit)")|join(" "))} | . + {wl:wl(.n; .hit)}) | map(select(.n >= 600)) | .[]' $R/CLA-070_scripts/wf_buckets.jsonl
```

```sh
jq -c 'to_entries[] | .key as $mk | [.value | to_entries[] | select(.key|test("^20")) | .key as $y | .value.n as $N | .value.per_k[] | .k as $k | .model_buckets[] | select(.band=="0-10") | {mk:$mk, y:$y, k:$k, N:$N, n:.n, pno:(1 - .pred), hno:(1 - .hit)}] | group_by(.k)[] | {leg:"\(.[0].mk) NO \(.[0].k)+", n:(map(.n)|add), share:((map(.n)|add)/(map(.N)|add)), pred:((map(.n*.pno)|add)/(map(.n)|add)), hit:((map(.n*.hno)|add)/(map(.n)|add)), ys:(map("\(.y):\(.n):\(.pno):\(.hno)")|join(" "))}' research/mlb_specialist/backtests/batter_results_proj.json
```

Confirmed-lineup batter rows come from `$R/CLA-070_scripts/r_batter_no_legs.jsonl` (rows tagged `v1`).

## 8. Kalshi blind-trade results (report 6.4)

```sh
jq -c '.results | to_entries[] | select(.key|test("_pre")) | {s:.key, n:.value.n, base:.value.base_rate, all_yes:.value.trades.all_yes, all_no:.value.trades.all_no}' research/mlb_specialist/backtests/kalshi_edge2_batter_proj.json research/mlb_specialist/backtests/kalshi_edge2_raw_v2nolu.json
```

`avg_cost` includes the fee; NO hit rate is `1 - base_rate`; `pl` is the result per contract.
