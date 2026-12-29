# CLA-282 Stage D scoring programs (run inline by the main thread, 2026-12-27 ~13:47-13:52 PT)

All run from any directory with absolute paths. Inputs: `c_blocks_full.jsonl` then `c_blocks_sp.jsonl` (same 4,273 rows in the same order; the program zips them by index).
Every program filters `.d >= "2026-11-15"` (walk-forward test window: loadings fitted on pairs strictly before each date) and drops the 13 Dec 26 blocks whose `ps` is null (a leg asked at 1.00; Stage C did not clamp p, the Python port does).

## D1 block scores -> d_block_scores.json

```
jq -s -c '(.[0:4273]) as $F | (.[4273:]) as $S | [range(0;4273) | $F[.] + {pp:$S[.].ps}] | map(select(.d >= "2026-11-15" and .na >= 2 and .ps != null and .pp != null)) | def sc(f): (map(((f) - .y) as $e | $e*$e)|add/length) as $b | (map((f|if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end) as $p | if .y==1 then ($p|log) else ((1-$p)|log) end)|add/length*-1) as $ll | {brier:($b*100000|round/100000), ll:($ll*10000|round/10000), sum_p:(map(f)|add*10|round/10)}; def dse(f;g): (group_by(.d)|map(map(((f)-.y)*((f)-.y) - ((g)-.y)*((g)-.y))|add)) as $s | (length) as $n | ($s|length) as $D | {diff:(($s|add)/$n*100000|round/100000), se:((($s|map(.*.)|add) - (($s|add)*($s|add))/$D)*$D/($D-1)|sqrt/$n*100000|round/100000)}; def rep: {n:length, games:(map(.g)|unique|length), dates:(map(.d)|unique|length), hits:(map(.y)|add), ask:sc(.pa), coll:sc(.pc), sp:sc(.pp), full:sc(.ps), full_minus_ask:dse(.ps;.pa), sp_minus_ask:dse(.pp;.pa), full_minus_sp:dse(.ps;.pp)}; {all:rep, by_sport:(group_by(.sport)|map(select((map(.d)|unique|length) > 1))|map({(.[0].sport):rep})|add), by_size:(group_by(if .na<=3 then "2-3" elif .na<=6 then "4-6" else "7+" end)|map({(if .[0].na<=3 then "2-3" elif .[0].na<=6 then "4-6" else "7+" end):rep})|add)}' c_blocks_full.jsonl c_blocks_sp.jsonl > d_block_scores.json
```

## D2 ranking test (slope of y - pa on ps - pa, date-clustered SE; lift buckets)

```
jq -s -c '(.[0:4273]) as $F | (.[4273:]) as $S | [range(0;4273) | $F[.] + {pp:$S[.].ps}] | map(select(.d >= "2026-11-15" and .na >= 2 and .ps != null and .pp != null)) | def slope(f): (map(((f)-.pa) * (.y-.pa))|add) as $num | (map(((f)-.pa)*((f)-.pa))|add) as $den | ($num/$den) as $b | (group_by(.d)|map(map(((f)-.pa)*((.y-.pa) - $b*((f)-.pa)))|add)) as $s | ($s|length) as $D | {b:($b*1000|round/1000), se:(((($s|map(.*.)|add))*$D/($D-1)|sqrt)/$den*1000|round/1000)}; {slope_full:slope(.ps), slope_sp:slope(.pp), lift_buckets:(map(. + {lb:(.ps/.pa | if . < 0.98 then "a<0.98" elif . < 1.02 then "b0.98-1.02" elif . < 1.10 then "c1.02-1.10" else "d>=1.10" end)}) | group_by(.lb) | map({lb:.[0].lb, n:length, games:(map(.g)|unique|length), hits:(map(.y)|add), hit:((map(.y)|add)/length*1000|round/1000), pa:((map(.pa)|add)/length*1000|round/1000), ps:((map(.ps)|add)/length*1000|round/1000)}))}' c_blocks_full.jsonl c_blocks_sp.jsonl
```

## D3 ticket scores (product of blocks; tickets with any null block dropped)

```
jq -s -c '(.[0:4273]) as $F | (.[4273:]) as $S | [range(0;4273) | $F[.] + {pp:$S[.].ps}] | map(select(.d >= "2026-11-15")) | group_by(.tk) | map(select(all(.[]; .ps != null and .pp != null)) | {tk:.[0].tk, d:.[0].d, y:(map(.y)|min), pa:(reduce .[] as $b (1; . * $b.pa)), ps:(reduce .[] as $b (1; . * $b.ps)), pp:(reduce .[] as $b (1; . * $b.pp)), ng:length, nl:(map(.nl)|add)}) as $T | $T | {n:length, dates:(map(.d)|unique|length), wins:(map(.y)|add), sum_pa:(map(.pa)|add), sum_ps:(map(.ps)|add), sum_pp:(map(.pp)|add), brier_pa:(map((.pa-.y)*(.pa-.y))|add/length), brier_ps:(map((.ps-.y)*(.ps-.y))|add/length)}' c_blocks_full.jsonl c_blocks_sp.jsonl
```

## D4 stacked versus solo legs (a_blocks.jsonl, test window)

```
jq -s -c 'map(select(.d >= "2026-11-15")) | [.[] | . as $b | (.atoms|map(select(.gf=="P"))|group_by(.unit)|map({key:.[0].unit, value:length})|from_entries) as $c | .atoms[] | . + {stk:(if .gf != "P" then "game" elif $c[.unit] >= 2 then "same_player_stack" else "solo_player" end), g:$b.g, d:$b.d}] | unique_by(.lk+":"+(.dir|tostring)+":"+.g) as $U | ($U | group_by(.stk) | map({stk:.[0].stk, n:length, games:(map(.g)|unique|length), hit:((map(.y)|add)/length), ask:((map(.p)|add)/length), resid:((map(.y-.p)|add)/length), se:((group_by(.g)|map(map(.y-.p)|add)) as $s | ($s|length) as $G | (($s|map(.*.)|add)*$G/($G-1)|sqrt)/length)}))' a_blocks.jsonl
```

Note on D4: `unique_by` keeps the first ticket's label for a leg that sits in a stack on one ticket and alone on another, so the stack/solo split is approximate.

## Golden values

| Quantity | Value |
|---|---|
| Multi-atom test blocks, games, dates, hits | 2,222; 432; 30; 1,198 |
| Sum of ask product / sp / full | 1,241.7 / 1,244.8 / 1,253.5 |
| Block Brier ask / collapsed / sp / full | 0.19765 / 0.19765 / 0.19789 / 0.19819 |
| full - ask Brier (date-clustered SE) | +0.00054 (0.00028) |
| 7+ atom blocks full - ask | +0.00229 (0.00094) |
| Slope full / sp | -0.857 (0.628) / -4.156 (1.389) |
| Lift >= 1.10 blocks: n, games, hit, ask, sim | 133, 49, 0.158, 0.207, 0.247 |
| Tickets, wins, sum ask, sum sim | 323, 4, 10.759, 11.009 |
| Ticket Brier ask / sim | 0.014863 / 0.014944 |
| Stacked legs: n, games, hit, ask, resid (SE) | 855, 85, 0.851, 0.889, -0.038 (0.016) |
| Solo player legs | 4,296, 331, 0.864, 0.863, +0.001 (0.005) |
| Game legs | 876, 363, 0.838, 0.843, -0.005 (0.013) |
