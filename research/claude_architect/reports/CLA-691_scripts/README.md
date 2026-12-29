# CLA-691 scripts

This folder backs `../cla-691_walk_forward_validation_follow_through_on_report_cla_647_liv.md`. It is research only and was run on December 28, 2026 from about 07:19 PT.

- `python3 -c` needed approval in this runner and did not get it, so every number came from the one-line `jq` programs below, run inline.
- `cla691_tail_shape_gate.py` is a prototype. It was **not executed**.
- No SQLite database, parquet file or `-wal`/`-shm` file was opened.
- Every graded row has `d < "2026-12-27"`.

In the programs below, `R` stands for `/workspace/master-betting/research/claude_architect/reports`. Type the path out in full, because the runner refuses shell variables.

## Inputs

| File | Rows used | Content |
|---|---|---|
| `R/CLA-643_scripts/nc643.jsonl` | 7,246 | Kalshi NCAAB total legs with F/H/L side mids and widths, DraftKings open/close (`to`, `tc`) and final `tot`; the rung is `total >= k` |
| `R/CLA-113_scripts/games_ncaab.jsonl` | 2,233 | NCAAB DraftKings close and final, used as the training residuals |
| `data/raw/nfl_games.csv` | 7,506 games, 1999 to Dec 26, 2026 | nflverse finals, `spread_line` (positive means the home side is favoured), `total_line` |
| `R/CLA-594_scripts/nfl_lines_v2.jsonl` | 823 (800 joined) | Odds API open/close spread and total, plus the snapshot path `[hours_before, home_spread, total]` |
| `R/CLA-177_scripts/tl.jsonl` | placed legs | Ticket legs with market, side, ask and outcome |

## T3 build (Kalshi NCAAB legs with walk-forward N/E/EL; counts are tie-safe)

```
cat R/CLA-113_scripts/games_ncaab.jsonl R/CLA-643_scripts/nc643.jsonl | jq -c -s 'def Phi(x): 0.5*(1+((x/1.4142135623730951)|erf)); def clt(a; t): (a|bsearch(t)) as $i | if $i < 0 then (-1 - $i) else $i end; (map(select(has("l")|not) | select(.tc!=null and .ft!=null and .d < "2026-12-27") | . + {r:(.ft-.tc)})) as $G | (map(select(has("l") and .d < "2026-12-27" and .tc != null and .tot != null))|group_by(.d))[] as $LD | $LD[0].d as $D | ($G|map(select(.d < $D))) as $tr | ($tr|length) as $n | select($n >= 200) | (($tr|map(.r*.r)|add/$n)|sqrt) as $sig | ($tr|map(.tc)|add/$n) as $mt | ($tr|map(.r)|sort) as $rs | ($tr|map(.r/((.tc/$mt)|sqrt))|sort) as $rl | $LD[] | (.line - .tc) as $t | ($t/((.tc/$mt)|sqrt)) as $tl | (if .sd=="yes" then {pN:(1-Phi($t/$sig)), pE:((($n - clt($rs;$t+0.000001))+0.5)/($n+1)), pEL:((($n - clt($rl;$tl+0.000001))+0.5)/($n+1)), yc:(if .tot >= .k then 1 else 0 end)} else {pN:Phi($t/$sig), pE:((clt($rs;$t-0.000001)+0.5)/($n+1)), pEL:((clt($rl;$tl-0.000001)+0.5)/($n+1)), yc:(if .tot < .k then 1 else 0 end)} end) as $p | {l, g, d, sd, y, k, line, tc, to, tot, hm, lm, hw, lw, fm, fw, lmin, n:$n, sig:$sig, mt:$mt} + $p' > R/CLA-691_scripts/t3_ncaab_kalshi.jsonl
```

Check: `y == yc` on 7,246 of 7,246 rows, across 697 games and 19 dates (Dec 3–23). The minimum training n is 1,417.

## T3 cells (`res_t3_cells.jsonl`)

```
jq -s -c 'def dz(f): (map(f)|add/length) as $m | ((group_by(.g)|map((map(f)|add) - (length*$m))|map(.*.)|add|sqrt)/length) as $se | {m:(($m*100000|round)/100000), z:((if $se>0 then $m/$se else 0 end)*100|round/100)}; def r3: (.*1000|round)/1000; map(select(.lm >= 0.85 and .lw <= 0.0501) | . + {bd:(if .lm >= 0.95 then "c95+" elif .lm >= 0.90 then "b90-95" else "a85-90" end)}) | (group_by([.sd,.bd]) + group_by(.sd)) | map({sd:.[0].sd, bd:(if (map(.bd)|unique|length)==1 then .[0].bd else "all" end), n:length, games:(map(.g)|unique|length), dates:(map(.d)|unique|length), hit:(map(.y)|add/length|r3), mid:(map(.lm)|add/length|r3), pN:(map(.pN)|add/length|r3), pE:(map(.pE)|add/length|r3), pEL:(map(.pEL)|add/length|r3), hit_mid:dz(.y - .lm), dB_EL_mid:dz((.pEL-.y)*(.pEL-.y) - (.lm-.y)*(.lm-.y)), dB_N_mid:dz((.pN-.y)*(.pN-.y) - (.lm-.y)*(.lm-.y)), dB_EL_N:dz((.pEL-.y)*(.pEL-.y) - (.pN-.y)*(.pN-.y)), flagS6471:(map(select(.pN - .pEL >= 0.02))|length)})[]' R/CLA-691_scripts/t3_ncaab_kalshi.jsonl
```

## T3 flags (`res_t3_flags.jsonl`)

This uses the same `dz`/`r3` definitions and the booster-band filter. It covers five flags × two sides:
- F1: `pN − pEL ≥ 0.02` (S647-1)
- F2: `lm − pEL ≥ 0.02`
- F3: `pEL − lm ≥ 0.02`
- F4: `lm − pN ≥ 0.02`
- F5: `pN − lm ≥ 0.02`

For each flag it reports flagged and unflagged counts, games, dates, hits, hit rate, mean mid, mean pEL, a game-clustered `hit − mid`, and the share of the top date. The exact body as run:

```
jq -s -c 'def dz(f): (map(f)|add/length) as $m | ((group_by(.g)|map((map(f)|add) - (length*$m))|map(.*.)|add|sqrt)/length) as $se | {m:(($m*10000|round)/10000), z:((if $se>0 then $m/$se else 0 end)*100|round/100)}; def r3: (.*1000|round)/1000; map(select(.lm >= 0.85 and .lw <= 0.0501)) as $A | [ ("F1_N_minus_EL_ge2", "F2_mid_minus_EL_ge2", "F3_EL_minus_mid_ge2", "F4_mid_minus_N_ge2", "F5_N_minus_mid_ge2") as $f | ("yes","no") as $s | ($A|map(select(.sd==$s))|map(. + {fl:(if $f=="F1_N_minus_EL_ge2" then (.pN - .pEL >= 0.02) elif $f=="F2_mid_minus_EL_ge2" then (.lm - .pEL >= 0.02) elif $f=="F3_EL_minus_mid_ge2" then (.pEL - .lm >= 0.02) elif $f=="F4_mid_minus_N_ge2" then (.lm - .pN >= 0.02) else (.pN - .lm >= 0.02) end)})) as $S | ($S|map(select(.fl))) as $F | ($S|map(select(.fl|not))) as $U | {flag:$f, sd:$s, nf:($F|length), gf:($F|map(.g)|unique|length), df:($F|map(.d)|unique|length), hits_f:($F|map(.y)|add), hit_f:(if ($F|length)>0 then ($F|map(.y)|add/length|r3) else null end), mid_f:(if ($F|length)>0 then ($F|map(.lm)|add/length|r3) else null end), pEL_f:(if ($F|length)>0 then ($F|map(.pEL)|add/length|r3) else null end), gap_f:(if ($F|length)>1 then ($F|dz(.y - .lm)) else null end), top_date_share:(if ($F|length)>0 then (($F|group_by(.d)|map(length)|max)/($F|length)|r3) else null end), nu:($U|length), gap_u:(if ($U|length)>1 then ($U|dz(.y - .lm)) else null end)} ][]' R/CLA-691_scripts/t3_ncaab_kalshi.jsonl
```

## NFL extract (`nflg.jsonl`)

```
grep -v '^game_id' /workspace/master-betting/data/raw/nfl_games.csv | jq -R -c 'gsub("\"[^\"]*\"";"") | split(",") | select(.[8] != "" and .[10] != "" and .[29] != "" and .[26] != "") | {sp:"nfl", gid:.[0], season:(.[1]|tonumber), gt:.[2], wk:(.[3]|tonumber), d:.[4], a:.[7], h:.[9], hs:(.[10]|tonumber), as:(.[8]|tonumber), res:(.[12]|tonumber), ft:(.[13]|tonumber), ot:.[14], sc:(.[26]|tonumber), tc:(.[29]|tonumber), roof:.[33]} | select(.d < "2026-12-27")' > R/CLA-691_scripts/nflg.jsonl
```

Checks: `ft == hs + as` and `res == hs − as` on every row (0 mismatches). The team codes match the Odds API file exactly (32 of 32).

## T4 build (`t4_nfl_events.jsonl`, 16,000 events, 800 games)

```
cat R/CLA-691_scripts/nflg.jsonl R/CLA-594_scripts/nfl_lines_v2.jsonl | jq -c -s 'def Phi(x): 0.5*(1+((x/1.4142135623730951)|erf)); def clt(a; t): (a|bsearch(t)) as $i | if $i < 0 then (-1 - $i) else $i end; def dday(s): (s+"T00:00:00Z")|fromdateiso8601/86400|floor; (map(select(has("ev"))) | map({key:(.home+"|"+.away), v:{dd:dday(.gday), to:.tl_o, tcl:.tl_c, so:.sp_o, scl:.sp_c, t24:(([.path[]|select(.[0] >= 24)]|last|.[2]?) // .tl_o)}}) | group_by(.key) | map({key:.[0].key, value:map(.v)}) | from_entries) as $LN | (map(select(has("gid"))) | map(dday(.d) as $dd | ((($LN[.h+"|"+.a] // []) | map(select(((.dd - $dd)|fabs) <= 1)) | first)) as $m | . + {r:(.ft - .tc), rm:(.res - .sc), s:(if $m != null and $m.to != null and $m.tcl != null then ($m.tcl - $m.to) else null end), s24:(if $m != null and $m.t24 != null and $m.tcl != null then ($m.tcl - $m.t24) else null end), hs:(if $m != null and $m.so != null and $m.scl != null then -($m.scl - $m.so) else null end), tcl:($m.tcl?)})) as $G | ($G|map(select(.season >= 2024 and .s != null and .hs != null))|group_by([.season,.wk])|sort_by(.[0].d))[] as $W | ($W|map(.d)|min) as $D | ($G|map(select(.d < $D))) as $tr | ($tr|length) as $n | (($tr|map(.r*.r)|add/$n)|sqrt) as $sig | (($tr|map(.rm*.rm)|add/$n)|sqrt) as $sgm | ($tr|map(.tc)|add/$n) as $mt | ($tr|map(.r)|sort) as $rs | ($tr|map(.r/((.tc/$mt)|sqrt))|sort) as $rl | ($tr|map(.rm)|sort) as $rms | ($tr|map(select(.s != null and .hs != null))) as $tj | ($tj|length) as $nj | (if $nj > 0 then (($tj|map(.s*.s)|add/$nj)|sqrt) else 1 end) as $ss | (if $nj > 0 then (($tj|map(.hs*.hs)|add/$nj)|sqrt) else 1 end) as $sh | $W[] as $g | (1.25,1.5,1.75,2,2.5) as $k | ( (((($g.tc + $k*$sig)|floor) + 0.5) as $X | ($X - $g.tc) as $t | ($t/(($g.tc/$mt)|sqrt)) as $tl | {mk:"tot", side:"no_over", X:$X, y:(if $g.ft < $X then 1 else 0 end), N:Phi($t/$sig), E:((clt($rs;$t-0.000001)+0.5)/($n+1)), EL:((clt($rl;$tl-0.000001)+0.5)/($n+1)), al:(if $g.s > 0.75*$ss then "against" elif $g.s < -0.75*$ss then "with" else "flat" end), key:false}), (((($g.tc - $k*$sig)|ceil) - 0.5) as $X | ($g.tc - $X) as $t | ($t/(($g.tc/$mt)|sqrt)) as $tl | {mk:"tot", side:"yes_over", X:$X, y:(if $g.ft > $X then 1 else 0 end), N:Phi($t/$sig), E:((($n - clt($rs;-$t+0.000001))+0.5)/($n+1)), EL:((($n - clt($rl;-$tl+0.000001))+0.5)/($n+1)), al:(if $g.s > 0.75*$ss then "with" elif $g.s < -0.75*$ss then "against" else "flat" end), key:false}), (((($g.sc - $k*$sgm)|ceil) - 0.5) as $X | ($g.sc - $X) as $t | {mk:"spr", side:"home_floor", X:$X, y:(if $g.res > $X then 1 else 0 end), N:Phi($t/$sgm), E:((($n - clt($rms;-$t+0.000001))+0.5)/($n+1)), EL:null, al:(if $g.hs > 0.75*$sh then "with" elif $g.hs < -0.75*$sh then "against" else "flat" end), key:((($X|fabs) == 2.5) or (($X|fabs) == 3.5) or (($X|fabs) == 6.5) or (($X|fabs) == 7.5))}), (((($g.sc + $k*$sgm)|floor) + 0.5) as $X | ($X - $g.sc) as $t | {mk:"spr", side:"away_floor", X:$X, y:(if $g.res < $X then 1 else 0 end), N:Phi($t/$sgm), E:((clt($rms;$t-0.000001)+0.5)/($n+1)), EL:null, al:(if $g.hs < -0.75*$sh then "with" elif $g.hs > 0.75*$sh then "against" else "flat" end), key:((($X|fabs) == 2.5) or (($X|fabs) == 3.5) or (($X|fabs) == 6.5) or (($X|fabs) == 7.5))}) ) | . + {g:$g.gid, d:$g.d, season:$g.season, wk:$g.wk, k:$k, tc:$g.tc, sc:$g.sc, s:$g.s, s24:$g.s24, hs:$g.hs, n:$n, nj:$nj, sig:$sig, sgm:$sgm}' > R/CLA-691_scripts/t4_nfl_events.jsonl
```

## T4 scorers

- **Cells** (`res_t4_cells.jsonl`) use a date-clustered `dz` and `bs(p) = (p − y)²`. They group by:
  - `[mk, side]` for the side cells;
  - `[mk, side, al]` with `nj ≥ 80` for the steam cells;
  - `key` for spreads;
  - `N ≥ 0.90` for the 90%+ cells.
- **S647-1 on the NFL:** group the totals by `[side, N − EL ≥ 0.02]` and report `gapN`, `gapEL`, `dB_EL_N` and the per-season `gapN`.
- **Key-number control:** add `fav = (home_floor and sc ≥ 0) or (away_floor and sc < 0)` and `big = |sc| ≥ 7`, then group by `[big, fav, key]`.
- **Steam timing:** rejoin `nflg` to the lines with `s168` (the path spread at the last point ≥ 168 h) and `s24` (the last point ≥ 24 h). Compute `hs = −(scl − so)`, `hE = −(s168 − so)`, `hM = −(s24 − s168)` and `hL = −(scl − s24)`. Then compute `corr(·, res − sc)` by season and overall, and a slope. A second pass compares against `res + scl` (the Odds API close) and the mean close differences.

## T5 (`res_t5_nfl_spreadsize.jsonl`)

```
cat R/CLA-691_scripts/nflg.jsonl R/CLA-691_scripts/t4_nfl_events.jsonl | jq -c -s 'def clt(a; t): (a|bsearch(t)) as $i | if $i < 0 then (-1 - $i) else $i end; def sb(x): (x|fabs) as $a | if $a < 3 then 0 elif $a < 7 then 1 elif $a < 10 then 2 else 3 end; def dz(f): (map(f)|add/length) as $m | ((group_by(.d)|map((map(f)|add) - (length*$m))|map(.*.)|add|sqrt)/length) as $se | {m:(($m*100000|round)/100000), z:((if $se>0 then $m/$se else 0 end)*100|round/100)}; def r3: (.*1000|round)/1000; def bs(p): (p-.y)*(p-.y); (map(select(has("gid") and (has("mk")|not))) | map(. + {rm:(.res - .sc), favm:(if .sc >= 0 then (.res - .sc) else (.sc - .res) end), b:sb(.sc)})) as $G | (map(select(has("mk") and .mk=="spr")) | group_by(.d)) as $T | [ $T[] as $TD | ($G|map(select(.d < $TD[0].d))) as $tr | [range(4) as $q | ($tr|map(select(.b == $q))|map(.favm)|sort)] as $FB | $TD[] | sb(.sc) as $b | ($FB[$b]|length) as $nb | (((.side=="home_floor") and (.sc >= 0)) or ((.side=="away_floor") and (.sc < 0))) as $fav | ((if .side=="home_floor" then (.sc - .X) else (.X - .sc) end)) as $t | (if $fav then (($nb - clt($FB[$b]; -$t+0.000001))+0.5)/($nb+1) else ((clt($FB[$b]; $t-0.000001))+0.5)/($nb+1) end) as $es | . + {ES:$es, fav:$fav, b:$b, nb:$nb} ] | (group_by([.b,.fav]) + [.]) | map({b:(if (map(.b)|unique|length)==1 then .[0].b else "all" end), fav:(if (map(.fav)|unique|length)==1 then .[0].fav else "all" end), n:length, games:(map(.g)|unique|length), nb_min:(map(.nb)|min), hit:(map(.y)|add/length|r3), N:(map(.N)|add/length|r3), E:(map(.E)|add/length|r3), ES:(map(.ES)|add/length|r3), gapES:dz(.y-.ES), dB_ES_E:dz(bs(.ES)-bs(.E)), dB_ES_N:dz(bs(.ES)-bs(.N))})[]' > R/CLA-691_scripts/res_t5_nfl_spreadsize.jsonl
```

For the underdog floor, the ES count `clt(FB; t)` treats `favm < t` as the underdog's cover of a cushion of `t`. That is correct because `favm = −(underdog-relative residual)`.

## Placed legs (section 3.6)

```
jq -s -c 'map(select((.ser=="KXNHLTOTAL" or .ser=="KXNBATOTAL" or .ser=="KXNFLTOTAL") and .d < "2026-12-27" and (.o=="hit" or .o=="miss") and .a != null)) | group_by(.m + .s) | map(min_by(.ts)) | group_by([.ser,.s]) | map({ser:.[0].ser, side:.[0].s, uniq_legs:length, games:(map(.g)|unique|length), hits:(map(select(.o=="hit"))|length), hit:((map(select(.o=="hit"))|length)/length*1000|round/1000), ask:(map(.a)|add/length*1000|round/1000)})[]' R/CLA-177_scripts/tl.jsonl
```

## Exact binomials

The exact binomials were computed with `jq -n` using log-factorials: `pmf(n;k;p)`, summed over the tail.
