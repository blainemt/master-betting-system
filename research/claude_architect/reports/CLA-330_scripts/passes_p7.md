# CLA-330: pass bodies written after `passes.md` was packaged

Both ran as inline single-line `jq` on 2026-12-27. `R` is `research/claude_architect/reports`.

## P7a: star creators' floors by stat (report §4.6)

Inputs: `R/CLA-330_scripts/rows330.jsonl`, `R/CLA-145_scripts/legs145.jsonl`.
Output: `R/CLA-330_scripts/p7_star_floor_stat_choice.jsonl`.

```
cat R/CLA-330_scripts/rows330.jsonl R/CLA-145_scripts/legs145.jsonl | jq -n -c 'def cl(f; c): (map(f)|add/length) as $m | length as $n | (group_by(c)|map((map(f)|add) - (length*$m))) as $s | ($s|length) as $C | {n:$n, m:($m*1000|round/10), se:(((($s|map(.*.)|add)|sqrt)/$n * (($C/(if $C>1 then $C-1 else 1 end))|sqrt))*1000|round/10), c:$C}; def hr: {pl:(map(.id)|unique|length), hits:(map(.hit)|add), hit:(map(.hit)|add/length*1000|round/10), ask:(map(.ask)|add/length*1000|round/10)}; reduce inputs as $r ({R:{},L:[]}; if ($r|has("f85")) then .R[$r.g+"|"+$r.id] = {tier:$r.tier, star:($r.tier=="high" and $r.m20>=20), m20:$r.m20, pcself:($r.pc.id==$r.id)} else .L += [$r] end) | . as $S | [$S.L[] | select(.bid != null and .bid > 0 and (.ask - .bid) < 0.05 and .ask >= 0.85 and .side=="yes") | . + {x:$S.R[.gid+"|"+.id], mid:((.ask+.bid)/2)} | select(.x != null) | . + {cls:(if .x.star then "star_creator" elif .x.tier=="high" then "high_under20" elif .x.m20>=20 then "star_other" else "rest" end)}] | group_by([.d,.id,.mk]) | map(max_by(.k)) | . as $one | ( ($one | group_by([.mk,.cls])[] | {k:(.[0].mk+"|"+.[0].cls)} + hr + {vs_ask:cl(.hit - .ask; .d), vs_mid:(cl(.hit - .mid; .d)|[.m,.se]), vs_cp:(cl(.hit - .cp; .d)|[.m,.se])}), ($one | map(select(.cls=="star_creator" and .mk=="player_assists")) | {k:"star_ast_yes_halves", first:(map(select(.d <= "2026-12-12"))|hr), second:(map(select(.d > "2026-12-12"))|hr), by_player:(group_by(.id)|map([.[0].pl,length,(map(.hit)|add)])|sort_by(0 - .[1])|.[0:10]), rungs:(group_by(.k)|map([.[0].k,length,(map(.hit)|add)])), player_cl:cl(.hit - .ask; .id)}), ($one | map(select(.cls=="star_creator")) | {k:"star_ast_minus_pts", ast:(map(select(.mk=="player_assists"))|cl(.hit - .ask; .d)), pts:(map(select(.mk=="player_points"))|cl(.hit - .ask; .d))}) )'
```

## P7b: assist floors by ask band and by date (report §4.6 checks)

Same inputs. Printed only; no output file.

```
cat R/CLA-330_scripts/rows330.jsonl R/CLA-145_scripts/legs145.jsonl | jq -n -c 'reduce inputs as $r ({R:{},L:[]}; if ($r|has("f85")) then .R[$r.g+"|"+$r.id] = {star:($r.tier=="high" and $r.m20>=20), tier:$r.tier, fold:$r.b} else .L += [$r] end) | . as $S | [$S.L[] | select(.bid != null and .bid > 0 and (.ask - .bid) < 0.05 and .ask >= 0.85 and .side=="yes" and .mk=="player_assists") | . + {x:$S.R[.gid+"|"+.id]} | select(.x != null)] | group_by([.d,.id]) | map(max_by(.k)) | map(. + {band:(if .ask < 0.90 then "85-90" elif .ask < 0.95 then "90-95" else "95+" end)}) | ( (group_by([.x.star,.band])[] | {k:("ast_yes|star="+(.[0].x.star|tostring)+"|"+.[0].band), n:length, hits:(map(.hit)|add), ask:(map(.ask)|add/length*1000|round/10), hit:(map(.hit)|add/length*1000|round/10)}), (map(select(.x.star)) | {k:"star_ast_misses", v:(map(select(.hit==0))|map([.pl,.d,.k,.ask]))}), (map(select(.x.star)) | {k:"star_ast_dates", v:(group_by(.d)|map([.[0].d,length,(map(.hit)|add)]))}) )'
```

Printed result of P7b:

| Class | Band | Legs | Hits | Mean ask |
|---|---|---|---|---|
| Star creator | 85–90c | 37 | 36 | 87.4% |
| Star creator | 90–95c | 33 | 31 | 92.2% |
| Star creator | 95c+ | 31 | 31 | 96.3% |
| Everyone else | 85–90c | 87 | 75 | 87.3% |
| Everyone else | 90–95c | 103 | 90 | 91.7% |
| Everyone else | 95c+ | 44 | 42 | 95.8% |

Star-creator misses: three, on Dec 8, Dec 16 and Dec 21, three different players.
