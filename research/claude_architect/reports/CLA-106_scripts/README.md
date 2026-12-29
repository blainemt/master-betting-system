# CLA-106 scripts

Read-only `jq` programs behind the tables in section 2 of the CLA-106 report. Each is one line and takes the named file as its argument (`jq -s -c '<program>' <file>`). Paths are relative to the repo root. `python3` and `duckdb` are refused in this runner, so nothing here is Python.

Files in this folder:

- `backlog.json`: the ranked backlog in machine-readable form (ids, phases, target files, starting mode).
- `README.md`: this file.

## 1. Ticket ledger (report 2.1)

File: `research/loss_autopsy/legs_all.jsonl`

```
def mean: if length==0 then null else add/length end; def band: if .ask==null then "na" elif .ask<0.80 then "lt80" elif .ask<0.88 then "80-87" elif .ask<0.92 then "88-91" elif .ask<0.95 then "92-94" elif .ask<0.97 then "95-96" else "97-99" end; def cat: (.side + "|" + (if (.ticker|test("PROT")) then "prot" else "std" end) + "|" + band); def misses: map(select(.result=="miss")); (group_by(.combo)) as $G | ($G|map(select(all(.[]; .ask!=null and (.result=="hit" or .result=="miss"))))) as $T | {tickets_all:($G|length), tickets_priced:($T|length), dates:($T|map(.[0].slate_date)|unique|length), legs_mean:($T|map(length)|mean), n97_mean:($T|map(map(select(.ask>=0.97))|length)|mean), tickets_with_97:($T|map(select(any(.[]; .ask>=0.97)))|length), miss_dist:($T|map(misses|length)|group_by(.)|map({k:.[0],n:length})), one_miss_cat:($T|map(select((misses|length)==1)|(misses[0]|cat))|group_by(.)|map({c:.[0],n:length})), cf_all_miss_ge97:($T|map(select((misses|length)>0 and all(misses[]; .ask>=0.97)))|length), cf_all_miss_no:($T|map(select((misses|length)>0 and all(misses[]; .side=="no")))|length), cf_all_miss_yes:($T|map(select((misses|length)>0 and all(misses[]; .side=="yes")))|length)}
```

Missed-leg reuse and game concentration:

```
def misses: map(select(.result=="miss")); (group_by(.combo)|map(select(all(.[]; .ask!=null and (.result=="hit" or .result=="miss"))))) as $T | {same_game_share:($T|map((map(.event_id // (.ticker|split("-")[1]))) as $g | (($g|length) - ($g|unique|length))/($g|length))|add/length), games_mean:($T|map(map(.event_id // (.ticker|split("-")[1]))|unique|length)|add/length), miss_leg_reuse:($T|map(misses[]|(.ticker+"|"+.side+"|"+.slate_date))|group_by(.)|map(length)|group_by(.)|map({tickets_sharing_miss:.[0], legs:length}))}
```

Traps: `ticket_won` and `ticket_pnl` count cash-outs as wins, so the programs use leg `result`. Tickets with an unpriced or voided leg are dropped (47 of 224).

## 2. Placed legs by side, protection and band (report 2.2)

File: `research/loss_autopsy/legs_all.jsonl`

```
def mean: if length==0 then null else add/length end; def band: if .ask<0.80 then "lt80" elif .ask<0.88 then "80-87" elif .ask<0.92 then "88-91" elif .ask<0.95 then "92-94" elif .ask<0.97 then "95-96" else "97-99" end; map(select(.ask!=null and (.result=="hit" or .result=="miss"))) | unique_by([.ticker,.side,.slate_date]) | group_by([.side, (if (.ticker|test("PROT")) then "prot" else "std" end), band]) | map(. as $c | ($c|group_by(.slate_date)) as $gs | ($c|map((if .result=="hit" then 1 else 0 end)-.ask)|mean) as $m | {side:$c[0].side, prot:(if ($c[0].ticker|test("PROT")) then "prot" else "std" end), band:($c[0]|band), n:($c|length), dates:($gs|length), hit:($c|map(if .result=="hit" then 1 else 0 end)|mean), ask:($c|map(.ask)|mean), diff:$m, cse:((($gs|map((map((if .result=="hit" then 1 else 0 end)-.ask-$m)|add) as $r | $r*$r)|add)|sqrt)/($c|length))}) | .[]
```

`cse` is the slate-clustered standard error of hit minus ask.

## 3. Settled contracts with a walk-forward band-bias test (report 2.3)

File: `research/claude_architect/reports/CLA-057_scripts/dataset_a_dedup.jsonl`

```
def mean: if length==0 then null else add/length end; def band: if .ask<0.88 then "80-87" elif .ask<0.92 then "88-91" elif .ask<0.95 then "92-94" elif .ask<0.97 then "95-96" else "97-99" end; map(select(.ask!=null and .ask>=0.80 and .ask<1 and (.y==0 or .y==1) and (.sport|IN("nba","nfl","nhl","cbb","cfb")))) | group_by([.side, band]) | map(. as $cell | ($cell|group_by(.date)) as $gs | (reduce $gs[] as $g ({sn:0, sd:0, out:[]}; (if .sn>=50 then .sd/.sn else null end) as $b | .out += ($g|map({ask, y, b:$b})) | .sn += ($g|length) | .sd += ($g|map(.ask-.y)|add))) as $st | ($st.out|map(select(.b!=null))) as $wf | {side:$cell[0].side, band:($cell[0]|band), n:($cell|length), hit:($cell|map(.y)|mean), ask:($cell|map(.ask)|mean), brier_ask:($cell|map((.ask-.y)*(.ask-.y))|mean), wf_n:($wf|length), wf_brier_ask:($wf|map((.ask-.y)*(.ask-.y))|mean), wf_brier_corr:($wf|map((.ask-.b-.y)*(.ask-.b-.y))|mean)}) | .[]
```

The bias `b` for a slate uses only legs from earlier slates in the same side and band, once that cell holds 50 legs.

## 4. Tail rungs, walk-forward (report 2.4)

NFL, file `research/claude_architect/reports/CLA-073_scripts/nfl.jsonl` (`tl` closing total, `as`/`hs` scores, `s` season):

```
. as $all | def L($tl;$m;$fl): ([$fl, ((($tl+$m-0.5)|ceil)+0.5)]|max); [[12,58.5],[15,58.5],[19,58.5],[21,58.5],[24,58.5]] | map(. as $c | ($all | map(select(.tl!=null and .as!=null and .hs!=null) | {s, y:(if (.as+.hs) < L(.tl;$c[0];$c[1]) then 1 else 0 end)})) as $rows | [range(2020;2027) as $S | ($rows|map(select(.s<$S))) as $tr | (($tr|map(.y)|add)/($tr|length)) as $p | $rows[] | select(.s==$S) | {p:$p, y:.y}] | {margin:$c[0], n:length, hit:(map(.y)|add/length), pred:(map(.p)|add/length), brier:(map((.p-.y)*(.p-.y))|add/length)})
```

NBA, file `research/claude_architect/reports/CLA-078_scripts/nba_2027_ou.jsonl` (`ou` closing total, `sc` scores, `d` date):

```
. as $all | def L($ou;$m;$fl): ([$fl, ((($ou+$m-0.5)|ceil)+0.5)]|max); [[25,255.5],[25,0],[30,0],[35,0]] | map(. as $c | ($all | map(select(.ou!=null and .sc!=null) | {d, y:(if (.sc[0]+.sc[1]) < L(.ou;$c[0];$c[1]) then 1 else 0 end)})) as $rows | [ $rows[] | . as $r | ($rows|map(select(.d < $r.d))) as $tr | select(($tr|length) >= 100) | {p:(($tr|map(.y)|add)/($tr|length)), y:$r.y} ] | {margin:$c[0], line_floor:$c[1], n:length, hit:(map(.y)|add/length), pred:(map(.p)|add/length), brier:(map((.p-.y)*(.p-.y))|add/length)})
```

NHL, file `research/claude_architect/reports/CLA-073_scripts/nhl26_actual.jsonl` (`hg`, `ag` final goals):

```
. as $all | [2.5,9.5,10.5,11.5] | map(. as $L | ($all | map({d, y:(if $L < 5 then (if (.hg+.ag) > $L then 1 else 0 end) else (if (.hg+.ag) < $L then 1 else 0 end) end)})) as $rows | [ $rows[] | . as $r | ($rows|map(select(.d < $r.d))) as $tr | select(($tr|length) >= 150) | {p:(($tr|map(.y)|add)/($tr|length)), y:$r.y} ] | {line:$L, n:length, hit:(map(.y)|add/length), pred:(map(.p)|add/length), brier:(map((.p-.y)*(.p-.y))|add/length)})
```

NCAAB, file `research/claude_architect/reports/CLA-085_scripts/ncaab_wf_legs.jsonl` (built by CLA-085; re-aggregated only):

```
def mean: if length==0 then null else add/length end; group_by([.fam,.k]) | map({fam:.[0].fam, k:.[0].k, n:length, folds:(map(.fold)|unique|length), hit:(map(.y)|mean), p0:(map(.p0)|mean), brier_p0:(map((.p0-.y)*(.p0-.y))|mean)}) | .[]
```

## Notes

- A rung line is the lowest half-point line at or above `max(line floor, closing total + margin)`; a NO Over leg hits when the final total is below that line.
- Training sets hold only games dated strictly before the test game (NBA, NHL) or seasons before the test season (NFL).
- The NBA closing total is ESPN's stored DraftKings value and has not been audited against a book.
