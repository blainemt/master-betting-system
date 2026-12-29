# CLA-507 scripts (yards before contact, cross-sport transfer)

All programs were run as inline single-line `jq` in the Claude Architect parallel runner (Dec 28, 2026, 12:01–12:40 AM PT). `python3` is refused there. Report: `../cla-507_cross_sport_transfer_yards_before_contact.md`.

Paths below are relative to `/workspace/master-betting/research/claude_architect/reports/`; the runner needs absolute paths on both sides of a redirect.

## 1. Production NHL SOG claims (`nhl_prod_rows.jsonl`)

```
cat /workspace/master-betting/data/predictions/nhl_2026-*.json | jq -c '.generated as $gen | .players[] | select(.markets.player_shots_on_goal.pmf != null) | {g:(.event_id|tonumber), p:(.athlete_id|tonumber), gen:$gen, p1:(1-.markets.player_shots_on_goal.pmf[0]), p2:(1-.markets.player_shots_on_goal.pmf[0]-.markets.player_shots_on_goal.pmf[1])}' > CLA-507_scripts/nhl_prod_rows.jsonl
```
(5 files without `players` print "Cannot iterate over null" and are skipped.)

## 2. Pregame join (`nhl_prod_join.jsonl`, 8,113 rows)

```
cat CLA-507_scripts/nhl_prod_rows.jsonl CLA-499_scripts/nhl_pred.jsonl CLA-499_scripts/nhl_skater_games.jsonl | jq -n -c 'def ts: .[0:19] + "Z" | fromdateiso8601; reduce inputs as $r ({s:{}, pr:{}, pd:[]}; if $r.gen then .pr["\($r.g)_\($r.p)"] += [$r] elif $r.pb then .pd += [$r] else .s[$r.g|tostring] = $r.d end) | . as $D | $D.pd[] | . as $x | ($D.s[$x.g|tostring]) as $st | select($st != null) | ($st|ts) as $t0 | ([($D.pr["\($x.g)_\($x.p)"] // [])[] | select((.gen|ts) < $t0)] | max_by(.gen|ts)) as $m | select($m != null) | {pd:$x.pd, g:$x.g, p:$x.p, grp:$x.grp, mt:$x.mt, f_blk:$x.f_blk, y:$x.y, pb:$x.pb, q:[$m.p1,$m.p2], gen:$m.gen, st:$st}'
```

## 3. Tercile test vs production (`nhl_blk_vs_prod.jsonl`)

Folds `[test_start, test_end)`; train = rows with `pd < test_start`; residual `y[k] − q[k]`; `cl(k)` = player-clustered mean and variance.

```
jq -s -c 'def q(a;p): (a|sort) as $s | $s[(($s|length)*p|floor)]; def tb(x;c): if x < c[0] then 0 elif x < c[1] then 1 else 2 end; def cl(k): (group_by(.p) | map(map(.y[k]-.q[k])|add)) as $r | (length) as $n | {m:(($r|add)/$n), v:(($r|map(.*.)|add)/($n*$n))}; [ (["2026-11-15","2026-12-01"], ["2026-12-01","2026-12-23"], ["2026-11-15","2026-12-23"]) as $f | (map(select(.mt and .pd < $f[0]))) as $tr | (map(select(.mt and .pd >= $f[0] and .pd < $f[1]))) as $te | ("F","D") as $g | ($tr|map(select(.grp==$g))) as $trg | ($te|map(select(.grp==$g))) as $teg | [q($trg|map(.f_blk);0.333), q($trg|map(.f_blk);0.667)] as $c | (0,1) as $k | ([range(3)] | map(. as $b | $trg | map(select(tb(.f_blk;$c)==$b)) | (map(.y[$k]-.q[$k])|add/length))) as $sh | ([range(3)] | map(. as $b | $teg | map(select(tb(.f_blk;$c)==$b)))) as $T | ($T|map({n:length, hit:(map(.y[$k])|add/length*1000|round/1000), p:(map(.q[$k])|add/length*1000|round/1000)})) as $tt | ($T|map(cl($k))) as $C | (($C[2].m-$C[0].m)) as $d | (($C[2].v+$C[0].v)|sqrt) as $se | ($teg|map((.q[$k]-.y[$k])|.*.)|add/length) as $b0 | ($teg|map(((.q[$k]+$sh[tb(.f_blk;$c)])|if .>0.999 then 0.999 elif .<0.001 then 0.001 else . end) as $p | ($p-.y[$k])|.*.)|add/length) as $b1 | {base:"prod", fold:$f, g:$g, k:($k+1), n_tr:($trg|length), tr_shift:($sh|map(.*1000|round/1000)), te:$tt, d31:($d*1000|round/1000), t31_cl:($d/$se*100|round/100), b0:($b0*100000|round/100000), dB:(($b1-$b0)*100000|round/100000)} ] | .[]' CLA-507_scripts/nhl_prod_join.jsonl
```

The `pb`/`pa` versions (`nhl_blk_walkforward*.jsonl`) are the same program on `CLA-499_scripts/nhl_pred.jsonl` with `.q[k]` replaced by `.pb[k]` or `.pa[k]`, folds Nov 1 and Dec 1, and an unclustered binomial SE.

## 4. Expanding linear tilt (`nhl_blk_slope_walkforward.jsonl`)

```
jq -s -c 'def fit(R;k): (R|map(.f_blk)|add/length) as $m | (R|map(.f_blk-$m)) as $x | (R|map(.y[k]-.q[k])) as $e | {m:$m, a:($e|add/length), b:(([range($x|length)]|map($x[.]*$e[.])|add)/($x|map(.*.)|add))}; def clip: if . > 0.995 then 0.995 elif . < 0.005 then 0.005 else . end; [ (["2026-11-15","2026-12-01"], ["2026-12-01","2026-12-23"]) as $f | ("F","D") as $g | (map(select(.mt and .grp==$g and .pd < $f[0]))) as $tr | (map(select(.mt and .grp==$g and .pd >= $f[0] and .pd < $f[1]))) as $te | (0,1) as $k | fit($tr;$k) as $F | ($te|map((.q[$k]-.y[$k])|.*.)|add/length) as $b0 | ($te|map(((.q[$k] + $F.b*(.f_blk-$F.m))|clip) as $p | ($p-.y[$k])|.*.)|add/length) as $b1 | ($te|map(((.q[$k] + 0.5*$F.b*(.f_blk-$F.m))|clip) as $p | ($p-.y[$k])|.*.)|add/length) as $bh | ($te | group_by(.p) | map((map(((.q[$k] + $F.b*(.f_blk-$F.m))|clip) as $p | (($p-.y[$k])*($p-.y[$k])) - ((.q[$k]-.y[$k])*(.q[$k]-.y[$k])))|add))) as $cd | {fold:$f[0], g:$g, k:($k+1), n_tr:($tr|length), n_te:($te|length), slope:($F.b*1000|round/1000), b0:($b0*100000|round/100000), dB_full:(($b1-$b0)*100000|round/100000), dB_half:(($bh-$b0)*100000|round/100000), se_cl:((($cd|map(.*.)|add)|sqrt)/($te|length)*100000|round/100000)} ] | .[]' CLA-507_scripts/nhl_prod_join.jsonl
```

## 5. NBA blocked-against (`nba_blocked_against.jsonl`)

```
cat /workspace/master-betting/data/raw/nba_v2/summary/*.json | jq -c '{gid:(.header.id // .header.competitions[0].id), date:(.header.competitions[0].date), blk:([.plays[]? | select((.text // "") | test(" blocks ")) | (.participants[0].athlete.id // "x")] | group_by(.) | map({key:.[0], value:length}) | from_entries)}'
```
`participants[0]` is the shooter. As-of snapshots (`nba_asof_blk.jsonl`) join this with `CLA-067_scripts/pg.jsonl` (FGA, rim) in date order; the walk-forward joins `CLA-067_scripts/feat.jsonl` on `gid_id`.

## 6. NCAAB blocked-against (`ncaab_shooter_games_pre_dec27.jsonl`)

```
cat /workspace/master-betting/data/cbb/summaries/*.json | jq -c '(.header.competitions[0].date) as $d | (.header.id) as $gid | (.plays // []) as $P | ([range(1; $P|length) as $i | select($P[$i].type.text == "Block Shot") | ($P[$i-1].participants[0].athlete.id // "x")] | group_by(.) | map({key:.[0], value:length}) | from_entries) as $B | [$P[] | select((.type.text // "") | test("Shot|Layup|Dunk|Jumper|Tip")) | select((.type.text // "") | test("Free|Block") | not) | {p:(.participants[0].athlete.id // "x"), s:(if .scoringPlay then (.scoreValue // 0) else 0 end)}] | group_by(.p) | map({gid:$gid, d:$d, p:.[0].p, fga:length, fgpts:(map(.s)|add), b:($B[.[0].p] // 0)}) | .[]'
```
then `jq -c 'select(.d < "2026-12-27T08:00Z")'` (holdout guard). **Always keep that guard**: the raw summaries include Dec 27 games.

## 7. NCAAF rusher-games (`cfb_rusher_games.jsonl`)

```
cat /workspace/master-betting/data/raw/cfb/summary/4*[0-9].json | jq -c '(.header.competitions[0].date) as $d | (.header.id) as $gid | [.drives.previous[]?.plays[]? | select(.type.text=="Rush") | (.text | capture("(?<n>[A-Z][A-Za-z.-]+) rush[^0-9]*?(?<r>for (a )?(loss of )?-?[0-9]+ yards?( loss| gain)?|for no gain)") // null) as $c | select($c != null) | {n:$c.n, t:(.start.team.id // "x"), y:($c.r | if test("no gain") then 0 elif test("loss") then (capture("(?<v>[0-9]+)").v|tonumber|-.) else (capture("(?<v>-?[0-9]+)").v|tonumber) end)}] | group_by([.t,.n]) | map({gid:$gid, d:$d, t:.[0].t, n:.[0].n, c:length, yds:(map(.y)|add), st:(map(select(.y <= 0))|length), ex:(map(select(.y >= 10))|length)}) | .[]'
```
Trap: ESPN NCAAF writes "for 2 yards loss". Without the `( loss| gain)?` branch, losses parse as gains (stuff rate 8.2% instead of 16.7%).

## Golden values

- `nhl_prod_join.jsonl`: 8,113 rows. F 1+ pooled Nov 15–Dec 22: T1/T2/T3 n = 871/1,064/773, d31 = 0.061, t31_cl = 3.05.
- Slope F 1+ Nov 15 fold: slope 0.110, dB_full −0.00039, se_cl 0.00017.
- NCAAB pre-Dec 27 test: n_te 5,870, d31_L −0.006, z −0.40.
- NCAAF: 19,525 parsed carries, 3,252 stuffs.
