# CLA-505 scripts — cross-sport zone-share transfer (NFL-08 analogs)

Run from `/workspace/master-betting/research/claude_architect/reports/`. Each program is one line of jq with no apostrophes, because that is what the parallel runner accepts. Every input is an extract from an earlier brief; no database is touched.

## 1. NBA flat player-games  → `CLA-505_scripts/nba_pgr.jsonl`
```
jq -c '. as $g | ($g.teams | map({key:.a, value:.}) | from_entries) as $T | $g.players[] | select(.min > 0) | {d:$g.date, g:$g.id, t:.t, id:.id, n:.n, min:.min, pts:.pts, fga:.fga, fta:.fta, tpm:.tpm, ra:.ra, pfa:.pfa, tra:$T[.t].ra, tfga:$T[.t].pfga, tpfa:$T[.t].pfa}' CLA-143_scripts/pg143.jsonl
```
Golden values: 7,578 rows, 344 games, ra 19,215, fga 60,263.

## 2. NBA as-of features (last 15 strictly-prior games, at least 8)  → `nba_asof.jsonl`
```
jq -s -c 'group_by(.id) | map(sort_by(.d) | . as $a | range(0; length) as $i | ($a[([0, $i - 15]|max):$i]) as $p | select(($p|length) >= 8) | ($p|map(.pts)) as $P | ($P|add/length) as $m | ($p|map(.fga)|add) as $F | {d:$a[$i].d, g:$a[$i].g, id:$a[$i].id, n:$a[$i].n, t:$a[$i].t, np:($p|length), m:$m, sd:((($P|map((. - $m)*(. - $m))|add)/(($P|length) - 1))|sqrt), mmin:($p|map(.min)|add/length), rimf:(if $F > 0 then ($p|map(.ra)|add)/$F else null end), rims:(($p|map(.ra)|add)/($p|map(.tra)|add)), fgas:($F/($p|map(.tfga)|add)), tp3:(if ($P|add) > 0 then ($p|map(.tpm)|add)*3/($P|add) else null end), ftr:(if $F > 0 then ($p|map(.fta)|add)/$F else null end), y:$a[$i].pts, ymin:$a[$i].min}) | .[]' CLA-505_scripts/nba_pgr.jsonl
```
Golden values: 3,965 rows; 1,893 with m ≥ 10.

## 3. Walk-forward cell test (NBA)  → `nba_wf.jsonl`
Floor `T = 5*floor(0.6 m/5)`, ceiling `T2 = 5*ceil(1.5 m/5)`; bins `T/m` width 0.05 and `T2/m` width 0.1; baseline shrink k=20 toward the prior overall rate; feature shrink k=30 toward the baseline; tercile cuts from strictly earlier dates; warm-up of 300 prior rows. The program text is in the session record. Its structure: `map(select(.m >= 10 and .rimf != null) | add T,T2,f,c,b,b2) | group_by(.d) | reduce .[] as $day ({prior:[], out:[]}; cuts from .prior; score $day; .prior += $day) | .out[]`. The same program with NHL field mapping is in step 4.

Precedence trap: in jq, `A / B as $x | ...` parses as `A / (B as $x | ...)`, so wrap the whole expression in parentheses before `as`.

## 4. NHL mapping (input `CLA-152_scripts/feat.jsonl`)  → `nhl_wf.jsonl`
```
map(select(.s10 != null and .sh10 != null and .toi10 != null and .na >= 5 and .s10 >= 2) | {d:.d, id:.id, n:.nm, t:.t, s10:.s10, rimf:.sh10, tilt:(.sh10 - .toi10/3600), k:(if .s10 >= 3 then 2 else 1 end), K2:((.s10|ceil) + 2), y:.y.s} | . + {f:(if .y >= .k then 1 else 0 end), c:(if .y >= .K2 then 1 else 0 end), b:(((.s10/0.25)|floor) + 100*.k), b2:(.K2 * 10 + ((.s10 - (.s10|floor))/0.5|floor))})
```
then the same reduce as in step 3. Here the field `rimf` holds the PP share.

## 5. Summaries  → `res_nba_wf.json`, `res_nhl_wf.json`
Brier for B / Bq / Bt (and C / Cq / Ct); per-tercile n, hit, expected and z = (Σy − Σp)/sqrt(Σp(1−p)); date-half splits (NBA split 2026-12-08, NHL split 2026-12-01).

Golden values:
- NBA floor: n 1,523; Brier 0.07377 / 0.07413 / 0.07414
- NBA ceiling: Brier 0.08243 / 0.08297 / 0.08283
- NHL floor: n 1,898; Brier 0.13274 / 0.13347 / 0.13340
- NHL ceiling: Brier 0.08212 / 0.08249 / 0.08250; top PP tercile 10.0% vs 7.6%, z +2.24 (h1 +0.60, h2 +2.62)
