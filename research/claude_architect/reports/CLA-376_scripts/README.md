# CLA-376 scripts

Research only. Nothing here places bets, sends RFQs, opens a database or edits production code. `python3` was refused in this runner; every number in the report came from the inline `jq` programs below, run from `research/claude_architect/reports/`. `cla376_leg_rules.py` is a prototype port and has **not been executed**.

## Files

| File | What it is |
|---|---|
| `shadow_leg_rule_pool_dec27_28.jsonl` | 46 shadow rows (`cla376.leg_rule.v1`) for the CLA-374 pre-game pool snapshot (`CLA-374_scripts/d_pool_dec28.jsonl`, games of Dec 27–28). Quotes only; no results read. `stake_usd` is null. The jq pass applied only the sport, width, `*PROT` 96c and mid checks; it did not set `booster_ok` (two NHL team-total NO legs at mids 0.92 and 0.925 would get `booster_ok: false` under B3), and the pool holds no game-total YES or standard-series YES props. |
| `cla376_leg_rules.py` | Prototype: leg probability, admission, entity key, ticket builder with the switch-player rule, Dabble 16 builder, ticket lint. Not executed. |

## Inputs (all JSONL written by earlier briefs)

- `CLA-361_scripts/tickets.jsonl` — 162 placed Kalshi tickets, Nov 30–Dec 25, every leg with class, ask, result, game.
- `CLA-274_scripts/panel_trk26.jsonl` — 26,977 graded tracked legs, Dec 3–26 (NBA, NCAAB, NHL), last pre-game bid/ask, `cal_p`, result.
- `CLA-374_scripts/d_pool_dec28.jsonl` — 46-leg pool snapshot (quotes only).

## Programs and check values

Entity key used throughout: `g + "|" + (third ticker segment with trailing digits removed)`. So `KXNBA3PT-26DEC22DALGSW-DALCFLAGG32-4` → `26DEC22DALGSW|DALCFLAGG`; `KXNBASPREAD-26DEC28NOPTOR-TOR31` and `KXNBATEAMTOTAL-26DEC28NOPTOR-TOR133` → `26DEC28NOPTOR|TOR`; a game total → `game|` (empty team code).

P1. Placed-leg class gaps by ask band (unique legs). Check: PROT_YES 90–95c n=113 hit 85.0 ask 92.2; 96c+ 7 of 7.

```
jq -s -c '[.[].legs[]] | unique_by(.k) | map(select(.a!=null)) | map(. + {band:(if .a<0.90 then "<90" elif .a<0.96 then "90-95" else "96+" end)}) | group_by([.cls,.band]) | map({cls:.[0].cls,band:.[0].band,n:length,hit:((map(.y)|add)/length*1000|round/10),ask:((map(.a)|add)/length*1000|round/10), gap:(((map(.y)|add)-(map(.a)|add))/length*1000|round/10)})[]' CLA-361_scripts/tickets.jsonl
```

P2. Miss over-dispersion D by game and by entity (unique placed legs). Check: by_game D 1.88 (329 groups), by_entity D 1.67 (827 groups).

```
jq -s -c '[.[].legs[]] | unique_by(.k) | map(select(.a!=null and .a>0 and .a<1)) | map(. + {ent: (.g + "|" + ((.k|split(":")[0]|split("-"))[2] // "" | gsub("[0-9]+$";"")))}) as $L | def disp(f): ($L|group_by(f)|map(select(length>=2))|map({M:(map(1-.y)|add),E:(map(1-.a)|add),V:(map(.a*(1-.a))|add),n:length})) as $G | {groups:($G|length), legs:($G|map(.n)|add), M:($G|map(.M)|add), E:($G|map(.E)|add|.*10|round/10), D:((($G|map((.M-.E)*(.M-.E))|add) / ($G|map(.V)|add))*100|round/100)}; {unique_legs:($L|length), by_game:disp(.g), by_entity:disp(.ent)}' CLA-361_scripts/tickets.jsonl
```

P3. Null D: pseudo-random groups of 11 and 3 within date. Check: 1.02 and 1.03.

```
jq -s -c '[.[].legs[]] | unique_by(.k) | map(select(.a!=null and .a>0 and .a<1)) | map(. + {d:(.g|.[0:7]), h:((.k|explode|to_entries|map(.value*(.key+7))|add) % 10007)}) as $L | def D($G): {groups:($G|length), D:((($G|map((.M-.E)*(.M-.E))|add) / ($G|map(.V)|add))*100|round/100)}; def st: {M:(map(1-.y)|add),E:(map(1-.a)|add),V:(map(.a*(1-.a))|add)}; [11,3] | map(. as $s | {size:$s, null_D: D([$L|group_by(.d)[]|sort_by(.h)|[_nwise($s)]|.[]|select(length>=2)|st])})' CLA-361_scripts/tickets.jsonl
```

P4. Cross-entity same-game D (one leg per entity, highest ask), pooled and by sport. Check: pooled 1.11 (307 games); NHL 1.36 (58), NBA 0.95 (97), CBB 1.02 (142), NFL 1.02 (10).

```
jq -s -c '[.[].legs[]] | unique_by(.k) | map(select(.a!=null and .a>0 and .a<1)) | map(. + {ent: (.g + "|" + ((.k|split(":")[0]|split("-"))[2] // "" | gsub("[0-9]+$";"")))}) | group_by(.ent)|map(max_by(.a)) as $one | def st: {M:(map(1-.y)|add),E:(map(1-.a)|add),V:(map(.a*(1-.a))|add),n:length}; def D($G): {groups:($G|length), legs:($G|map(.n)|add), D:((($G|map((.M-.E)*(.M-.E))|add) / ($G|map(.V)|add))*100|round/100)}; $one|group_by(.sp)|map(.[0].sp as $s|{sp:$s}+D([group_by(.g)[]|select(length>=2)|st]))' CLA-361_scripts/tickets.jsonl
```

P5. Ticket compliance audit. Check: 162 tickets, mean excess +0.61 misses; compliant 9 at −0.39; non-compliant 153 at +0.67; 30 tickets with PROT YES under 96c carry 20.5 such legs and +1.42 misses from them.

```
jq -s -c 'map(. as $t | ($t.legs|map(. + {ent:(.g+"|"+((.k|split(":")[0]|split("-"))[2] // ""|gsub("[0-9]+$";""))), p96:(.cls=="PROT_YES" and .a<0.96)})) as $L | {pd:$t.pd, n:($L|length), ex:($L|map(.a-.y)|add), exp:($L|map(1-.a)|add), vp:($L|map(select(.p96))|length), exp96:($L|map(select(.p96)|.a-.y)|add // 0), vs:($L|map(select(.cls=="PLAYER_YES_STD"))|length), vc:($L|map(select(.sp=="cbb"))|length), vt:($L|map(select(.cls=="TOTAL_YES"))|length), st:($L|group_by(.ent)|map(length-1)|add)}) | {compliant:(map(select(.vp==0 and .vs==0 and .vc==0 and .vt==0 and .st==0))|{n:length,ex:((map(.ex)|add)/length*100|round/100),exp:((map(.exp)|add)/length*100|round/100), dates:(map(.pd)|unique)}), noncompliant:(map(select(.vp>0 or .vs>0 or .vc>0 or .vt>0 or .st>0))|{n:length,ex:((map(.ex)|add)/length*100|round/100),exp:((map(.exp)|add)/length*100|round/100)}), prot96_tickets:(map(select(.vp>0))|{n:length, legs:((map(.vp)|add)/length*10|round/10), ex_from_prot:((map(.exp96)|add)/length*100|round/100), ex_total:((map(.ex)|add)/length*100|round/100)})}' CLA-361_scripts/tickets.jsonl
```

P6. Walk-forward drift veto (trailing 5 slate dates, sport × family cell, n ≥ 100, flag at trailing mid gap ≤ −2 pp; tight legs, mid ≥ 0.85). Check: flagged 8 cell-dates, 1,141 legs, next-date gap +1.0 pp; unflagged 81, 8,774 legs, +0.2 pp.

```
jq -s -c 'map(select(.m>=0.85 and (.a-.b)<=0.05 and .b>0) | . + {cell:(.sp+"/"+.fam)}) as $L | ($L|map(.d)|unique) as $D | [$L|group_by([.cell,.d])[]|{cell:.[0].cell,d:.[0].d,n:length,h:(map(.y)|add),m:(map(.m)|add)}] as $S | [range(5;$D|length) as $i | $D[$i] as $d | ($D[$i-5:$i]) as $tr | ($S|map(.cell)|unique|.[]) as $c | ($S|map(select(.cell==$c and (.d as $x|$tr|index($x))!=null))) as $T | ($S|map(select(.cell==$c and .d==$d))|first) as $N | select($N!=null) | ($T|map(.n)|add // 0) as $tn | select($tn>=100) | ((($T|map(.h)|add) - ($T|map(.m)|add))/$tn) as $tg | {d:$d,cell:$c,tn:$tn,tg:$tg,flag:($tg<=-0.02),nn:$N.n,nh:$N.h,nm:$N.m}] | group_by(.flag) | map({flag:.[0].flag, cells:length, legs:(map(.nn)|add), next_gap_pp:(((map(.nh)|add)-(map(.nm)|add))/(map(.nn)|add)*1000|round/10), trail_gap_pp:((map(.tg*.nn)|add)/(map(.nn)|add)*1000|round/10), dates:(map(.d)|unique|length)})' CLA-274_scripts/panel_trk26.jsonl
```

P7. Side × band calibration by window (train Dec 3–16, test Dec 17–25, holdout Dec 26). P8. Width buckets by window. P9. Model-vs-mid disagreement buckets, Dec 17–26. See the report, section 4, for outputs; the programs are the same shape as P7:

```
jq -s -c 'map(select(.m>=0.85 and (.a-.b)<=0.05 and .b>0) | . + {win:(if .d<="2026-12-16" then "train" elif .d<="2026-12-25" then "test" else "hold" end), band:(if .m<0.90 then "85-90" elif .m<0.95 then "90-95" else "95+" end)}) | group_by([.win,.sd,.band]) | map({w:.[0].win,sd:.[0].sd,band:.[0].band,n:length,gap_mid:(((map(.y)|add)-(map(.m)|add))/length*1000|round/10), brier_mid:((map((.y-.m)*(.y-.m))|add)/length*100000|round/100000), brier_ask:((map((.y-.a)*(.y-.a))|add)/length*100000|round/100000)})[]' CLA-274_scripts/panel_trk26.jsonl
jq -s -c 'map(select(.m>=0.85 and .b>0 and (.a-.b)<=0.05 and .c!=null and .d>="2026-12-17") | . + {db:(if (.c-.m)>=0.05 then "model>=mid+5" elif (.c-.m)<=-0.05 then "model<=mid-5" else "within5" end)}) | group_by(.db) | map({db:.[0].db,n:length,hit:((map(.y)|add)/length*1000|round/10),mid:((map(.m)|add)/length*1000|round/10),model:((map(.c)|add)/length*1000|round/10),brier_mid:((map((.y-.m)*(.y-.m))|add)/length*10000|round/10000),brier_model:((map((.y-.c)*(.y-.c))|add)/length*10000|round/10000)})[]' CLA-274_scripts/panel_trk26.jsonl
```

P10. Worked-example pool verdicts and capacity. Check: ADMIT 31, VETO_MID_LT85 8, VETO_WIDTH 7; after one leg per entity 24 legs over 14 games, fair multiple 3.2x at the ask and 4.5x at the mid.
