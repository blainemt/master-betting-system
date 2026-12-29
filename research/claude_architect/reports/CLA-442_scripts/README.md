# CLA-442 scripts: possession length and transition frequency, failure-mode and post-mortem review

Built 2026-12-27, 22:25 to about 23:05 PT by Claude Architect Worker 6. Run every command from the repo root (`/workspace/master-betting`). Inputs are other reports' extracts (read-only). No SQLite, parquet or network source was opened. No result for a December 27+ game was read.

`python3 -c` was refused in this session. Every number in the report comes from the single-line `jq` programs below, run exactly as listed (copied from the commands that ran). `cla442_poss_pm.py` is an **unexecuted** Python port of the shadow flags and the miss tagger.

Shorthand below: `R = research/claude_architect/reports`, `O = $R/CLA-442_scripts`. Type the full paths when running; the runner refuses shell variables.

## Run order

| Step | Output | Program |
|---|---|---|
| 0 | `sb_nba.jsonl` | `grep '"sport":"nba"' $R/CLA-254_scripts/stage_b_asof.jsonl > $O/sb_nba.jsonl` |
| 1 | `nba442.jsonl` (6,903) | S1 below |
| 2 | `nba442b.jsonl` (6,903) | S2 |
| 3 | `ncaab442.jsonl` (1,162) | S3 |
| 4 | `tk442.jsonl` (277) | S4 |
| cuts | printed | C1 (NBA), C2 (NCAAB) |
| passes | `p1` … `p12` json; P8, P9, P13, P14 printed only | below |

## Golden values

- NBA ticket-legs: 6,903. With game features: 6,698. Props: 6,361. Player matched: 5,870. Player features: 5,846. With realised possession data: 3,848.
- NCAAB ticket-legs: 1,162. Mapped and featured: 1,159.
- Tickets: 277, 4 won, 16 one-miss, $661.14 staked, 21 slates.
- NBA cuts (pre-Dec 3, 167 games):
  - TRG: 0.14941 / 0.15543 / 0.16153
  - HLG: 0.29166 / 0.30460 / 0.31286
  - TRP (1,726 player rows): 0.15169 / 0.16847 / 0.18861, p90 0.23852
  - corr(TRG, HLG) = −0.320
- NCAAB cuts (558 games):
  - APL: 15.7552 / 15.9213 / 16.1131
  - TR: 0.24181 / 0.24759 / 0.25276
  - corr(APL, ou) = −0.761; corr(TR, ou) = +0.474
- Leak check: 0 team and 0 player feature dates on or after the slate, across 568 featured history rows.

## Stage programs

### S1 `nba442.jsonl`

```
cat research/claude_architect/reports/CLA-442_scripts/sb_nba.jsonl research/claude_architect/reports/CLA-269_scripts/audit_legs_replay.jsonl | jq -c -n 'def em: {"GSW":"GS","NOP":"NO","NYK":"NY","SAS":"SA","UTA":"UTAH","WAS":"WSH"}; def ab($x): (em[$x] // $x); def cl: split(" ") | map(select(. as $w | (["Jr.","Jr","Sr.","Sr","II","III","IV"] | index($w)) == null)); def nk: cl as $w | (($w[0][0:1]) + ($w[1:]|join(""))) | ascii_upcase | gsub("[^A-Z]";""); def nk2: cl as $w | (($w[0][0:1]) + ($w|last)) | ascii_upcase | gsub("[^A-Z]";""); def gm($A; $H; f): if $A.m != null and $H.m != null then ((($A.m|f) + ($H.m|f))/2) else null end; reduce inputs as $r ({b:{},l:[]}; if ($r|has("pl")) then .b[$r.slate + "|" + $r.k] = $r elif $r.sport == "nba" then .l += [$r] else . end) | . as $S | $S.l[] | . as $L | (.tk|split("-")) as $p | $p[1] as $gc | ("2026-12-" + $gc[5:7]) as $gd | ab($gc[7:10]) as $aw | ab($gc[10:13]) as $hm | ($S.b[$gd + "|" + $aw]) as $A | ($S.b[$gd + "|" + $hm]) as $H | ($p[0]|sub("^KXNBA";"")) as $ser | ($ser|sub("PROT";"")) as $mk | (["PTS","3PT","AST","REB","PRA","STL","BLK"]|index($mk) != null) as $isp | (if $isp then ab($p[2][0:3]) else null end) as $tm | (if $isp then ($p[2][3:]|gsub("[0-9]";"")) else null end) as $tok | (if $tm == null then null elif $tm == $hm then $H elif $tm == $aw then $A else null end) as $T | (if $tm == null then null elif $tm == $hm then $A else $H end) as $O | (if $T == null then null else ($T.pl | map(select((.nm|nk) == $tok or (.nm|nk2) == $tok)) | first) end) as $P | (if $A.act != null and $H.act != null then ($A.act.n + $H.act.n) else null end) as $rn | {ticket, d, tag, stake, cls, sd, tk, a, y, ser:$ser, mk:$mk, prot:($ser|test("PROT")), gc:$gc, gd:$gd, k:(($p[3] // ($p[2]|gsub("[^0-9.]";"")))|tonumber? // null), gok:($A != null and $H != null), tgt:($H.tg // null), trg:gm($A;$H;.tr), hlg:gm($A;$H;.hl), tsg:gm($A;$H;.ts), P:($H.m.P // null), Ltr:$H.L.tr, Lhl:$H.L.hl, rn:$rn, rtr:(if $rn then (($A.act.nt + $H.act.nt)/$rn) else null end), rhl:(if $rn then (($A.act.nl + $H.act.nl)/$rn) else null end), rpts:(if $rn then ($H.act.sc + $H.act.osc) else null end), tm:$tm, tok:$tok, ttr:($T.m.tr // null), thl:($T.m.hl // null), otr_d:($O.f.tr_d // null), pm:($P != null), nm:$P.nm, g20:$P.a.g, trp:$P.a.trp, lcp:$P.a.lcp, trf:$P.a.trf, ppg:$P.a.ppg, ppts:$P.act.pts, ptp:$P.act.tp, plp:$P.act.lp, pfga:$P.act.fga, ttr_r:(if $T.act != null then ($T.act.nt/$T.act.n) else null end)}' > research/claude_architect/reports/CLA-442_scripts/nba442.jsonl
```

Field notes:
- `trg`, `hlg`, `tsg`: game means of the matchup-expected transition share, late-clock share and steal-start share.
- `trp`, `lcp`, `trf`, `ppg`, `g20`: the player's as-of transition points share, late-clock points share, transition FGA share, ppg and games.
- `ppts`, `ptp`: realised points and transition points.
- `ttr_r`, `rtr`, `rhl`: realised team transition share, game transition share and game late-clock share.
- Game date is the ticker date token. Rows with `tg` = 1 are CLA-254 target rows (Dec 22, 23 and 26), which carry no realised data.

### S2 `nba442b.jsonl` (adds cushion, last-20 points and minutes, tier and star from CLA-424)

```
cat research/claude_architect/reports/CLA-424_scripts/legs424c.jsonl research/claude_architect/reports/CLA-442_scripts/nba442.jsonl | jq -c -n 'reduce inputs as $r ({c:{},l:[]}; if ($r|has("src")) then .c[$r.tk + "|" + $r.sd] = {cz:$r.cz, m20:$r.m20, min20:$r.min20, tier:$r.tier, star:$r.star} else .l += [$r] end) | . as $S | $S.l[] | . + ($S.c[.tk + "|" + .sd] // {})' > research/claude_architect/reports/CLA-442_scripts/nba442b.jsonl
```

### S3 `ncaab442.jsonl`

```
cat research/claude_architect/reports/CLA-441_scripts/gmap.jsonl research/claude_architect/reports/CLA-069_scripts/game_feats_2027.jsonl research/claude_architect/reports/CLA-269_scripts/audit_legs_replay.jsonl | jq -c -n 'def mx($A; $B; f; g): (((($A|f) + ($B|g))/2) + ((($B|f) + ($A|g))/2))/2; reduce inputs as $r ({m:{},f:{},l:[]}; if ($r|has("sp")) and ($r|has("k")) then .m[$r.k] = $r.g elif ($r|has("pace40")) then (if $r.h.f != null and $r.a.f != null and $r.h.f.g >= 5 and $r.a.f.g >= 5 then .f[$r.id] = {day:$r.day, ou:$r.ou, spread:$r.spread, ot:$r.ot, sh:$r.sh, sa:$r.sa, apl_e:mx($r.h.f; $r.a.f; .apl_o; .apl_d), tr_e:mx($r.h.f; $r.a.f; .tr_o; .tr_d), apl_gap:((($r.h.f.apl_o + $r.a.f.apl_d)/2) - (($r.a.f.apl_o + $r.h.f.apl_d)/2) | fabs), apl_r:(($r.h.act.ls + $r.h.act.ols)/($r.h.act.ln + $r.h.act.oln)), tr_r:(($r.h.act.tr + $r.h.act.otr)/($r.h.act.n + $r.h.act.on)), poss_r:(($r.h.act.n + $r.h.act.on)/2)} else . end) elif $r.sport == "ncaab" then .l += [$r] else . end) | . as $S | $S.l[] | (.tk|split("-")) as $p | $p[1] as $gc | ($S.m[$gc]) as $g | ($S.f[$g // ""]) as $F | {ticket, d, tag, stake, cls, sd, tk, a, y, ser:$p[0], gc:$gc, gd:("2026-12-" + $gc[5:7]), gid:$g, k:($p[2]|tonumber? // null), fok:($F != null)} + ($F // {})' > research/claude_architect/reports/CLA-442_scripts/ncaab442.jsonl
```

`k` is null for spread tickers (team code plus number); the spread rung was not used in any table.

### S4 `tk442.jsonl` (ticket table with rule flags)

```
cat research/claude_architect/reports/CLA-442_scripts/nba442b.jsonl research/claude_architect/reports/CLA-442_scripts/ncaab442.jsonl research/claude_architect/reports/CLA-269_scripts/audit_legs_replay.jsonl | jq -c -n 'def fl: if .src442 == "nba" then [ (if .cls == "PROT_FLOOR_YES" and .trp != null and .trp >= 0.18861 then "R1_prot_trdep" else empty end), (if .cls == "PROT_FLOOR_YES" and .trp != null and .trp >= 0.18861 and .a < 0.96 then "R1b_prot_trdep_lt96" else empty end), (if .cls == "PROT_FLOOR_YES" and .trp != null and .trp >= 0.18861 and (.mk == "PTS" or .mk == "AST" or .mk == "PRA") then "R1c_prot_trdep_scoring" else empty end), (if .cls == "PROT_FLOOR_YES" and .trp != null and .trp >= 0.23852 then "R1d_prot_trdep_top10" else empty end), (if .cls == "PROT_FLOOR_YES" and .a < 0.96 then "C1_prot_lt96" else empty end), (if .cls == "STD_PROP_YES" and .hlg != null and .hlg >= 0.31286 then "R3_std_yes_long" else empty end) ] else [ (if .cls == "ALT_SPREAD_NO" and .apl_e != null and .apl_e >= 16.1131 then "R2_ncaab_altno_long" else empty end), (if .cls == "TOTAL_FLOOR_YES" and .tr_e != null and .tr_e >= 0.25276 then "R4_ncaab_totyes_trhi" else empty end) ] end; reduce inputs as $r ({f:{},t:{}}; if ($r|has("trg")) then .f[$r.ticket + "|" + $r.tk + "|" + $r.sd] = ($r + {src442:"nba"} | fl) elif ($r|has("fok")) then .f[$r.ticket + "|" + $r.tk + "|" + $r.sd] = ($r + {src442:"cbb"} | fl) else .t[$r.ticket] += [{tk:$r.tk, sd:$r.sd, y:$r.y, a:$r.a, sport:$r.sport, stake:$r.stake, d:$r.d, tag:$r.tag, cls:$r.cls}] end) | . as $S | $S.t | to_entries | map(.key as $id | .value as $L | {ticket:$id, d:$L[0].d, tag:$L[0].tag, stake:$L[0].stake, n:($L|length), miss:($L|map(select(.y == 0))|length), sports:($L|map(.sport)|unique), legs:($L|map(. + {f:($S.f[$id + "|" + .tk + "|" + .sd] // [])}))}) | .[]' > research/claude_architect/reports/CLA-442_scripts/tk442.jsonl
```

Caveat: the R1b and C1 flags test `.a < 0.96`, so a Protected leg with a null ask is flagged (jq treats null as less than any number). That affects 69 TRDEP ticket-legs (27 unique) and 430 Protected ticket-legs across all sports. C1 here is computed on NBA legs only, because only `nba442b` rows get rule flags. The recount below fixes both.

### Null-ask recount (printed)

```
jq -s -c 'def f1: (.cls == "PROT_FLOOR_YES" and .a != null and .a < 0.96); . as $T | {prot_null_a_ticket_legs:([$T[].legs[] | select(.cls == "PROT_FLOOR_YES" and .a == null)]|length), c1_strict:($T | map(. as $t | ($t.legs|map(select(f1))) as $F | {t:$t, fm:($F|map(select(.y == 0))|length), nf:($F|length)}) | {flagged:(map(select(.nf > 0))|length), rescued:(map(select(.t.miss > 0 and .t.miss == .fm))|length), le1:(map(select(.t.miss > 1 and (.t.miss - .fm) <= 1))|length)}), r1b_strict:($T | map(. as $t | ($t.legs|map(select(.f|index("R1b_prot_trdep_lt96") != null)|select(.a != null))) as $F | {t:$t, fm:($F|map(select(.y == 0))|length), nf:($F|length)}) | {flagged:(map(select(.nf > 0))|length), legs:(map(.nf)|add), miss:(map(.fm)|add), rescued:(map(select(.t.miss > 0 and .t.miss == .fm))|length), le1:(map(select(.t.miss > 1 and (.t.miss - .fm) <= 1))|length)})}' research/claude_architect/reports/CLA-442_scripts/tk442.jsonl
```

Output:
- `prot_null_a_ticket_legs`: 430.
- `c1_strict` (all sports, priced legs only): flagged 85 tickets, rescued 26, brought to one miss 26.
- `r1b_strict`: flagged 73 tickets and 397 legs, 83 misses removed, 0 rescued, 0 brought to one miss.

## Cut programs

C1 (NBA, printed):

```
jq -s -c 'def q($a;$p): ($a|sort) as $s | $s[(($s|length - 1) * $p)|floor]; map(select(.tg == 0 and .m != null and .slate < "2026-12-03")) as $R | ($R | group_by(.g) | map(select(length == 2)) | map({trg:((.[0].m.tr + .[1].m.tr)/2), hlg:((.[0].m.hl + .[1].m.hl)/2), tsg:((.[0].m.ts + .[1].m.ts)/2)})) as $G | ($R | map(.pl[] | select(.a != null and .a.ppg >= 8) | .a)) as $Pl | {games:($G|length), trg:[q($G|map(.trg);0.333), q($G|map(.trg);0.5), q($G|map(.trg);0.667)], hlg:[q($G|map(.hlg);0.333), q($G|map(.hlg);0.5), q($G|map(.hlg);0.667)], tsg:[q($G|map(.tsg);0.333), q($G|map(.tsg);0.667)], pl_rows:($Pl|length), trp:[q($Pl|map(.trp);0.333), q($Pl|map(.trp);0.5), q($Pl|map(.trp);0.667), q($Pl|map(.trp);0.9)], lcp:[q($Pl|map(.lcp);0.333), q($Pl|map(.lcp);0.667)], cor_trg_hlg:(($G|map(.trg)|add/length) as $mx | ($G|map(.hlg)|add/length) as $my | ($G|map((.trg-$mx)*(.hlg-$my))|add) / ((($G|map((.trg-$mx)*(.trg-$mx))|add) * ($G|map((.hlg-$my)*(.hlg-$my))|add))|sqrt))}' research/claude_architect/reports/CLA-442_scripts/sb_nba.jsonl
```

C2 (NCAAB, printed):

```
jq -s -c 'def q($a;$p): ($a|sort) as $s | $s[(($s|length - 1) * $p)|floor]; def mx($A; $B; f; g): (((($A|f) + ($B|g))/2) + ((($B|f) + ($A|g))/2))/2; map(select(.h.f != null and .a.f != null and .h.f.g >= 5 and .a.f.g >= 5 and .day < "2026-12-03" and .ou != null)) | map({apl:mx(.h.f; .a.f; .apl_o; .apl_d), tr:mx(.h.f; .a.f; .tr_o; .tr_d), ou}) as $G | {n:($G|length), apl:[q($G|map(.apl);0.333), q($G|map(.apl);0.5), q($G|map(.apl);0.667)], tr:[q($G|map(.tr);0.333), q($G|map(.tr);0.5), q($G|map(.tr);0.667)], cor_apl_ou:(($G|map(.apl)|add/length) as $mx | ($G|map(.ou)|add/length) as $my | ($G|map((.apl-$mx)*(.ou-$my))|add) / ((($G|map((.apl-$mx)*(.apl-$mx))|add) * ($G|map((.ou-$my)*(.ou-$my))|add))|sqrt)), cor_tr_ou:(($G|map(.tr)|add/length) as $mx | ($G|map(.ou)|add/length) as $my | ($G|map((.tr-$mx)*(.ou-$my))|add) / ((($G|map((.tr-$mx)*(.tr-$mx))|add) * ($G|map((.ou-$my)*(.ou-$my))|add))|sqrt))}' research/claude_architect/reports/CLA-069_scripts/game_feats_2027.jsonl
```

Leak check (printed):

```
jq -s -c 'map(select(.tg == 0 and .f != null)) | {leak_team:(map(select(.f.ldt >= .slate))|length), leak_pl:(map(.slate as $s | .pl[] | select(.a != null and .a.ldt >= $s))|length), rows:length}' research/claude_architect/reports/CLA-442_scripts/sb_nba.jsonl
```

## Analysis passes

Shared helper definitions used in the passes:
- `cell`: hit, ask, pp and a game-clustered z. The cluster key is `gc`, the Kalshi game code; it is `g`, the ESPN id, for tracked legs.
- `con`: the TRDEP-minus-rest contrast with a joint game-clustered SE.

Each pass works on unique legs: `group_by(.tk + .sd) | map(.[0] + {a: mean ask})`.

### P1 `p1_nba_cells_unique.json`

```
jq -s -c 'def tr3: if .trg == null then "NA" elif .trg < 0.14941 then "LO" elif .trg >= 0.16153 then "HI" else "MID" end; def hl3: if .hlg == null then "NA" elif .hlg < 0.29166 then "SHORT" elif .hlg >= 0.31286 then "LONG" else "MID" end; def pt3: if .trp == null then "NA" elif .trp >= 0.18861 then "TRDEP" elif .trp < 0.15169 then "HALFCT" else "MID" end; def cell: (length) as $n | (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.gc) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end), g:(map(.gc)|unique|length)}; map(select(.a != null and .trg != null)) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length), copies:length}) | [group_by(.cls)[] | . as $c | {cls:$c[0].cls, all:($c|cell), tr:($c|group_by(tr3)|map({t:(.[0]|tr3)} + cell)), hl:($c|group_by(hl3)|map({t:(.[0]|hl3)} + cell)), pt:(if ($c[0].cls|test("PROP|FLOOR_YES")) and ($c[0].cls != "TOTAL_FLOOR_YES") then ($c|group_by(pt3)|map({t:(.[0]|pt3)} + cell)) else null end)}]' research/claude_architect/reports/CLA-442_scripts/nba442.jsonl > research/claude_architect/reports/CLA-442_scripts/p1_nba_cells_unique.json
```

### P2 `p2_prot_trdep.json`

```
jq -s -c 'def pt3: if .trp == null then "NA" elif .trp >= 0.18861 then "TRDEP" elif .trp < 0.15169 then "HALFCT" else "MID" end; def tr3: if .trg == null then "NA" elif .trg < 0.14941 then "LO" elif .trg >= 0.16153 then "HI" else "MID" end; def cell: (length) as $n | (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.gc) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end), g:(map(.gc)|unique|length), pl:(map(.tok)|unique|length)}; def con($A; $B): (($A|map(.y - .a)|add)/($A|length)) as $ea | (($B|map(.y - .a)|add)/($B|length)) as $eb | ([$A[], $B[]] | group_by(.gc) | map((map(select(pt3 == "TRDEP") | (.y - .a - $ea))|add // 0) / ($A|length) - (map(select(pt3 != "TRDEP") | (.y - .a - $eb))|add // 0) / ($B|length)) | map(. * .) | add | sqrt) as $se | {d:((($ea - $eb)*1000)|round/10), se:(($se*1000)|round/10), z:((($ea - $eb)/$se)*100|round/100), nA:($A|length), nB:($B|length)}; map(select(.a != null and .trp != null and .sd == "yes" and .cls == "PROT_FLOOR_YES")) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length), copies:length}) | . as $U | ($U|map(select(pt3 == "TRDEP"))) as $T | ($U|map(select(pt3 != "TRDEP"))) as $R | {contrast:con($T;$R), T_by_date:($T|group_by(.gd)|map({d:.[0].gd} + cell)), R_by_date:($R|group_by(.gd)|map({d:.[0].gd} + cell)), T_by_mk:($T|group_by(.mk)|map({m:.[0].mk} + cell)), R_by_mk:($R|group_by(.mk)|map({m:.[0].mk} + cell)), T_ask:($T|group_by(.a >= 0.96)|map({ge96:(.[0].a >= 0.96)} + cell)), R_ask:($R|group_by(.a >= 0.96)|map({ge96:(.[0].a >= 0.96)} + cell)), T_top10:($T|map(select(.trp >= 0.23852))|cell), T_tr:($T|group_by(tr3)|map({t:(.[0]|tr3)} + cell)), T_star:($T|group_by(.star)|map({star:.[0].star} + cell)), T_ppg:($T|map(.ppg)|add/length), R_ppg:($R|map(.ppg)|add/length), lt96_contrast:con($T|map(select(.a < 0.96)); $R|map(select(.a < 0.96))), excl_d21_d26:con($T|map(select(.gd != "2026-12-21" and .gd != "2026-12-26")); $R|map(select(.gd != "2026-12-21" and .gd != "2026-12-26")))}' research/claude_architect/reports/CLA-442_scripts/nba442b.jsonl > research/claude_architect/reports/CLA-442_scripts/p2_prot_trdep.json
```

### P3 `p3_hindsight.json`

```
jq -s -c 'def pt3: if .trp == null then "NA" elif .trp >= 0.18861 then "TRDEP" elif .trp < 0.15169 then "HALFCT" else "MID" end; def avg(f): (map(f)|add/length*1000|round/1000); def tert(f; $c1; $c2): if f < $c1 then "lo" elif f >= $c2 then "hi" else "mid" end; def cell: (length) as $n | (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.gc) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end), g:(map(.gc)|unique|length)}; map(select(.a != null and .sd == "yes" and .trp != null and .ppts != null and .rn != null and (.cls == "PROT_FLOOR_YES" or .cls == "STD_PROP_YES"))) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length)}) | map(. + {psh:(if .ppts > 0 then (.ptp/.ppts) else 0 end), gsh:(.rtr - .trg), tsh:(.ttr_r - .ttr), hsh:(.rhl - .hlg), ptpx:(.ptp - .trp * .ppg)}) | . as $U | {n:length, by_miss:(group_by(.y)|map({y:.[0].y, n:length, trp:avg(.trp), real_share:avg(.psh), ptp:avg(.ptp), ptp_exp:avg(.trp * .ppg), pts:avg(.ppts), ppg:avg(.ppg), game_tr_shock:avg(.gsh), team_tr_shock:avg(.tsh), late_shock:avg(.hsh)})), trdep_by_miss:(map(select(pt3 == "TRDEP"))|group_by(.y)|map({y:.[0].y, n:length, ptp:avg(.ptp), ptp_exp:avg(.trp * .ppg), nontr:avg(.ppts - .ptp), nontr_exp:avg((1 - .trp) * .ppg), team_tr_shock:avg(.tsh), game_tr_shock:avg(.gsh)})), hindsight_team_shock:(group_by(tert(.tsh; -0.025; 0.025))|map({b:(.[0]|tert(.tsh; -0.025; 0.025))} + cell)), hindsight_game_shock:(group_by(tert(.gsh; -0.02; 0.02))|map({b:(.[0]|tert(.gsh; -0.02; 0.02))} + cell)), hindsight_late_shock:(group_by(tert(.hsh; -0.03; 0.03))|map({b:(.[0]|tert(.hsh; -0.03; 0.03))} + cell)), trdep_team_shock:(map(select(pt3 == "TRDEP"))|group_by(tert(.tsh; -0.025; 0.025))|map({b:(.[0]|tert(.tsh; -0.025; 0.025))} + cell))}' research/claude_architect/reports/CLA-442_scripts/nba442b.jsonl > research/claude_architect/reports/CLA-442_scripts/p3_hindsight.json
```

The realised transition counter averages about +0.035 above the as-of rate on every row, so the fixed ±0.025 shock buckets are off-centre. The report reads only the hit-versus-miss differences.

### P4 `p4_trdep_volume.json`

```
cat research/claude_architect/reports/CLA-424_scripts/legs424c.jsonl research/claude_architect/reports/CLA-442_scripts/nba442b.jsonl | jq -c -n 'def pt3: if .trp == null then "NA" elif .trp >= 0.18861 then "TRDEP" elif .trp < 0.15169 then "HALFCT" else "MID" end; def avg(f): (map(f)|add/length*100|round/100); def cell: (length) as $n | (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.gc) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end), g:(map(.gc)|unique|length)}; [inputs] | (map(select(has("src"))) | reduce .[] as $r ({}; .[$r.tk + "|" + $r.sd] = {min:$r.min, fga:$r.fga, fga20:$r.fga20, n20:$r.n20, sdp:$r.sdp})) as $M | map(select((has("src")|not) and .a != null and .sd == "yes" and .trp != null and .cls == "PROT_FLOOR_YES")) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length)} + ($M[.[0].tk + "|yes"] // {})) | {miss_min:(map(select(.min != null and .min20 != null))|group_by([pt3 == "TRDEP", .y])|map({trdep:(.[0]|pt3 == "TRDEP"), y:.[0].y, n:length, min:avg(.min), min20:avg(.min20), minratio:avg(.min/.min20), fga_ratio:avg((.fga // 0)/([.fga20 // 1, 1]|max)), share_minloss:((map(select(.min < 0.75 * .min20))|length)/length*100|round)})), pts_cz:(map(select(.mk == "PTS" and .cz != null))|group_by([pt3 == "TRDEP", (.cz >= 1.0)])|map({trdep:(.[0]|pt3 == "TRDEP"), cz_ge1:(.[0].cz >= 1.0)} + cell)), min20_by:(group_by(pt3 == "TRDEP")|map({trdep:(.[0]|pt3 == "TRDEP"), min20:avg(.min20 // 0), m20:avg(.m20 // 0), n20:avg(.n20 // 0)})), trdep_min20_split:(map(select(pt3 == "TRDEP" and .min20 != null))|group_by(.min20 >= 28)|map({min20_ge28:(.[0].min20 >= 28)} + cell)), rest_min20_split:(map(select(pt3 != "TRDEP" and .min20 != null))|group_by(.min20 >= 28)|map({min20_ge28:(.[0].min20 >= 28)} + cell))}' > research/claude_architect/reports/CLA-442_scripts/p4_trdep_volume.json
```

### P5 `p5_ncaab_cells.json`

```
jq -s -c 'def ap3: if .apl_e < 15.7552 then "SHORT" elif .apl_e >= 16.1131 then "LONG" else "MID" end; def tr3: if .tr_e < 0.24181 then "LO" elif .tr_e >= 0.25276 then "HI" else "MID" end; def avg(f): (map(f)|add/length*100|round/100); def cell: (length) as $n | (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.gc) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end), g:(map(.gc)|unique|length)}; map(select(.a != null and .fok)) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length), copies:length}) | [group_by(.cls)[] | . as $c | {cls:$c[0].cls, all:($c|cell), apl:($c|group_by(ap3)|map({t:(.[0]|ap3)} + cell)), tr:($c|group_by(tr3)|map({t:(.[0]|tr3)} + cell)), miss_vs_hit:($c|group_by(.y)|map({y:.[0].y, n:length, apl_shock:avg(.apl_r - .apl_e), tr_shock:avg((.tr_r - .tr_e)*100), ot:avg(if .ot then 1 else 0 end), apl_e:avg(.apl_e), tr_e:avg(.tr_e*100)}))}]' research/claude_architect/reports/CLA-442_scripts/ncaab442.jsonl > research/claude_architect/reports/CLA-442_scripts/p5_ncaab_cells.json
```

### P6 `p6_ncaab_altspread.json`

```
jq -s -c 'def ap3: if .apl_e < 15.7552 then "SHORT" elif .apl_e >= 16.1131 then "LONG" else "MID" end; def cell: (length) as $n | (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.gc) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end), g:(map(.gc)|unique|length)}; map(select(.a != null and .fok and .cls == "ALT_SPREAD_NO")) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length)}) | map((.tk|split("-")) as $p | ($p[2]|gsub("[0-9]";"")) as $tc | (.gc[7:]) as $gg | ($gg|endswith($tc)) as $home | (if .spread == null then null elif $home then (.spread < 0) else (.spread > 0) end) as $fav | (if $home then (.sh - .sa) else (.sa - .sh) end) as $marg | . + {tc:$tc, home:$home, fav:$fav, marg:$marg, absp:(if .spread == null then null else (.spread|fabs) end)}) | {sample:(.[0:3]|map({tk, gc, spread, home, fav, marg, k, y})), by_fav:(group_by(.fav)|map({fav:.[0].fav} + cell)), fav_apl:(map(select(.fav == true))|group_by(ap3)|map({t:(.[0]|ap3)} + cell)), halves_apl:(group_by(.gd >= "2026-12-16")|map({late:(.[0].gd >= "2026-12-16"), cells:(group_by(ap3)|map({t:(.[0]|ap3)} + cell))})), rung_gap:(map(select(.absp != null and .k != null))|group_by(ap3)|map({t:(.[0]|ap3), n:length, k_minus_spread:(map(.k - .absp)|add/length*10|round/10), absp:(map(.absp)|add/length*10|round/10)})), ot_apl:(group_by(ap3)|map({t:(.[0]|ap3), ot:(map(select(.ot))|length), n:length}))}' research/claude_architect/reports/CLA-442_scripts/ncaab442.jsonl > research/claude_architect/reports/CLA-442_scripts/p6_ncaab_altspread.json
```

`rung_gap` came back empty because `k` is null for spread tickers.

### P7 `p7_ticket_cf.json`

```
jq -s -c '. as $T | ["R1_prot_trdep","R1b_prot_trdep_lt96","R1c_prot_trdep_scoring","R1d_prot_trdep_top10","C1_prot_lt96","R3_std_yes_long","R2_ncaab_altno_long","R4_ncaab_totyes_trhi"] | map(. as $R | ($T | map(. as $t | ($t.legs | map(select(.f | index($R) != null))) as $F | {t:$t, F:$F, fm:($F|map(select(.y == 0))|length), fh:($F|map(select(.y == 1))|length), keep:($t.legs | map(select(.f | index($R) == null)))})) as $X | ($X | map(.F[]) | map(select(.a != null))) as $FL | {rule:$R, tickets_flagged:($X|map(select((.F|length) > 0))|length), legs:($X|map(.F|length)|add), uniq:($X|map(.F[]|.tk + .sd)|unique|length), miss_removed:($X|map(.fm)|add), hits_removed:($X|map(.fh)|add), hit_rate:(if ($FL|length) > 0 then (($FL|map(.y)|add)/($FL|length)*1000|round/10) else null end), ask:(if ($FL|length) > 0 then (($FL|map(.a)|add)/($FL|length)*1000|round/10) else null end), excess_miss:((($FL|map(1 - .y)|add) - ($FL|map(1 - .a)|add)) * 10 | round / 10), rescued_clean:($X|map(select(.t.miss > 0 and .t.miss == .fm))|map({ticket:.t.ticket, d:.t.d, stake:.t.stake, n:.t.n, miss:.t.miss, keep_mult:(.keep|map(select(.a != null and .a > 0))|map(1/.a)|reduce .[] as $m (1; . * $m)|.*10|round/10)})), rescued_to_le1:($X|map(select(.t.miss > 1 and (.t.miss - .fm) <= 1))|length), near_miss_tickets_hit:($X|map(select(.t.miss == 1 and .fm == 0 and (.F|length) > 0))|length), winners_touched:($X|map(select(.t.miss == 0 and (.F|length) > 0))|map({ticket:.t.ticket, stake:.t.stake, legs_removed:(.F|length), mult_given_up:(.F|map(select(.a != null and .a > 0))|map(1/.a)|reduce .[] as $m (1; . * $m)|.*100|round/100)})), dollars_on_flagged:($X|map(select((.F|length) > 0))|map(.t.stake)|add|.*100|round/100)})' research/claude_architect/reports/CLA-442_scripts/tk442.jsonl > research/claude_architect/reports/CLA-442_scripts/p7_ticket_cf.json
```

`keep_mult` is the ask product of the legs that remain (1 means the ticket would be empty). It is listed only so empty tickets can be spotted, and is not used as a payout.

### P8a (printed): tracked Protected legs by TRDEP

```
cat research/claude_architect/reports/CLA-442_scripts/nba442b.jsonl research/claude_architect/reports/CLA-254_scripts/prot254.jsonl | jq -c -n 'def cell: (length) as $n | (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.g) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end), g:(map(.g)|unique|length)}; reduce inputs as $r ({p:{},t:[]}; if ($r|has("trg")) then (if $r.cls == "PROT_FLOOR_YES" then .p[$r.gd + "|" + ($r.tok // "") + "|" + $r.mk] = true else . end) else .t += [$r] end) | . as $S | $S.t | map(select(.mt and .x != null and .ask != null)) | map({d, g:.gid, y:(if .res == "hit" then 1 else 0 end), a:.ask, trdep:(.x.trp >= 0.0144), placed:($S.p[.d + "|" + .pk + "|" + (.st|ascii_upcase|sub("THREES";"3PT"))] // false), st}) | {all:(group_by(.trdep)|map({trdep:.[0].trdep} + cell)), unplaced:(map(select(.placed|not))|group_by(.trdep)|map({trdep:.[0].trdep} + cell)), unplaced_lt96:(map(select((.placed|not) and .a < 0.96))|group_by(.trdep)|map({trdep:.[0].trdep} + cell)), placed_share:(map(select(.placed))|length), dates:(map(.d)|unique), st:(map(.st)|unique)}'
```

Output:
- All: TRDEP 105 legs, 81.0% vs 87.6c; rest 244 legs, 84.8% vs 89.3c.
- 346 of 349 rows were placed player-market-days.
- Unplaced: 3 rows.

### P8b (printed): tracked plain YES legs by TRDEP

```
jq -s -c 'def cell: (length) as $n | (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.g) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end), g:(map(.g)|unique|length)}; map(select(.mt and .x != null and .ask != null and .bid != null and (.ask - .bid) < 0.05 and .side == "yes")) | map({d, g:.gid, y:.hit, a:((.ask + .bid)/2), aa:.ask, trdep:(.x.trp >= 0.0144), mk}) | map(select(.a >= 0.85 and .a < 0.99)) | {mid_cells:(group_by(.trdep)|map({trdep:.[0].trdep} + cell)), scoring_mid:(map(select(.mk == "player_points" or .mk == "player_assists" or .mk == "player_pra" or .mk == "player_points_rebounds_assists"))|group_by(.trdep)|map({trdep:.[0].trdep} + cell)), late_dec:(map(select(.d >= "2026-12-16"))|group_by(.trdep)|map({trdep:.[0].trdep} + cell)), mks:(map(.mk)|unique)}' research/claude_architect/reports/CLA-254_scripts/legs254.jsonl
```

`x.trp` is centred on the league player share (about 0.174), so `x.trp >= 0.0144` approximates the 0.18861 raw cut.

### P8c (printed): Dabble

```
jq -s -c 'def cell: (length) as $n | (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.g) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, hit:(($h/$n)*1000|round/10), p:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end), g:(map(.g)|unique|length)}; map(select(.mt == true and .x != null and .pf != null)) | map({d, g:.ev, y, a:.pf, side, trdep:(.x.trp >= 0.0144), trhi:(.x.tr >= 0.021), trlo:(.x.tr <= -0.021), hllong:(.x.hl >= 0.045), in16}) | {all:cell, by_side_trdep:(group_by([.side, .trdep])|map({side:.[0].side, trdep:.[0].trdep} + cell)), by_side_trenv:(group_by([.side, (if .trhi then "HI" elif .trlo then "LO" else "MID" end)])|map({side:.[0].side, tr:(.[0]|if .trhi then "HI" elif .trlo then "LO" else "MID" end)} + cell)), by_side_long:(group_by([.side, .hllong])|map({side:.[0].side, long:.[0].hllong} + cell)), dates:[(map(.d)|min), (map(.d)|max)]}' research/claude_architect/reports/CLA-254_scripts/dabble254.jsonl
```

### P9 (printed): tracked NCAAB alt-spread NO legs by APL

```
cat research/claude_architect/reports/CLA-069_scripts/game_feats_2027.jsonl research/claude_architect/reports/CLA-442_scripts/ncaab442.jsonl research/claude_architect/reports/CLA-278_scripts/ncaab_line_legs.jsonl | jq -c -n 'def mx($A; $B; f; g): (((($A|f) + ($B|g))/2) + ((($B|f) + ($A|g))/2))/2; def ap3: if .apl_e < 15.7552 then "SHORT" elif .apl_e >= 16.1131 then "LONG" else "MID" end; def cell: (length) as $n | (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.g) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end), g:(map(.g)|unique|length)}; reduce inputs as $r ({f:{},p:{},l:[]}; if ($r|has("pace40")) then (if $r.h.f != null and $r.a.f != null and $r.h.f.g >= 5 and $r.a.f.g >= 5 then .f[$r.id] = mx($r.h.f; $r.a.f; .apl_o; .apl_d) else . end) elif ($r|has("fok")) then .p[$r.tk + "|" + $r.sd] = true elif ($r.m == "spread" and $r.sd == "no") then .l += [$r] else . end) | . as $S | $S.l | map(select(.a != null and .b != null and (.a - .b) < 0.05 and .a >= 0.80 and .a < 0.99 and ($S.f[.gid] != null))) | map({g:.gid, d, y, a:.mid, aa:.a, apl_e:$S.f[.gid], placed:($S.p[.tk + "|no"] // false)}) | {all_mid:(group_by(ap3)|map({t:(.[0]|ap3)} + cell)), unplaced_mid:(map(select(.placed|not))|group_by(ap3)|map({t:(.[0]|ap3)} + cell)), unplaced_ask:(map(select(.placed|not) | .a = .aa)|group_by(ap3)|map({t:(.[0]|ap3)} + cell)), late_unplaced_mid:(map(select((.placed|not) and .d >= "2026-12-16"))|group_by(ap3)|map({t:(.[0]|ap3)} + cell)), n_placed:(map(select(.placed))|length)}'
```

### P10 `p10_miss_mechanism.json`

```
cat research/claude_architect/reports/CLA-424_scripts/legs424c.jsonl research/claude_architect/reports/CLA-442_scripts/nba442b.jsonl | jq -c -n '[inputs] | (map(select(has("src"))) | reduce .[] as $r ({}; .[$r.tk + "|" + $r.sd] = {min:$r.min})) as $M | map(select((has("src")|not) and .a != null and .trp != null and .ppts != null and .ptp != null and (.mk == "PTS" or .mk == "PRA") and (.cls == "PROT_FLOOR_YES" or .cls == "STD_PROP_YES" or .cls == "PROP_CEILING_NO"))) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length), copies:length} + ($M[.[0].tk + "|" + .[0].sd] // {})) | map(select(.min != null and .min20 != null)) | map((.trp * .ppg) as $te | ((1 - .trp) * .ppg) as $he | . + {te:$te, he:$he, mode:(if .sd == "yes" then (if .y == 1 then "hit" elif .min < 0.75 * .min20 then "VOLUME_MIN" elif (.ptp < 0.5 * $te and (.ppts - .ptp) >= 0.9 * $he) then "TR_SHORTFALL" elif (.ptp >= 0.5 * $te and (.ppts - .ptp) < 0.9 * $he) then "HALFCOURT_SHORTFALL" else "BOTH_SHORTFALL" end) else (if .y == 1 then "hit" elif .min > 1.15 * .min20 then "MIN_SPIKE" elif ((.ptp - $te) >= 0.5 * (.ppts - .ppg)) then "TR_SPIKE" else "HALFCOURT_SPIKE" end) end)}) | {yes:(map(select(.sd == "yes" and .y == 0))|group_by(.mode)|map({mode:.[0].mode, n:length, trdep:(map(select(.trp >= 0.18861))|length), gc:(map(.gc)|unique|length)})), yes_n:(map(select(.sd == "yes"))|length), no:(map(select(.sd == "no" and .y == 0))|group_by(.mode)|map({mode:.[0].mode, n:length, trdep:(map(select(.trp >= 0.18861))|length)})), no_n:(map(select(.sd == "no"))|length), no_breakout_tr:(map(select(.sd == "no" and .y == 0))|{tr_excess:(map(.ptp - .te)|add/length*100|round/100), hc_excess:(map((.ppts - .ptp) - .he)|add/length*100|round/100), pts_excess:(map(.ppts - .ppg)|add/length*100|round/100)}), yes_miss_tr:(map(select(.sd == "yes" and .y == 0))|{tr_def:(map(.ptp - .te)|add/length*100|round/100), hc_def:(map((.ppts - .ptp) - .he)|add/length*100|round/100)})}' > research/claude_architect/reports/CLA-442_scripts/p10_miss_mechanism.json
```

For PRA legs the tag uses points only; rebounds and assists are not decomposed.

### P11 `p11_walkforward.json`

```
jq -s -c 'def br(f): (map((f - .y) * (f - .y))|add/length); def cl($x): [[$x, 0.995]|min, 0.005]|max; map(select(.a != null and .trp != null and .sd == "yes" and (.cls == "PROT_FLOOR_YES" or .cls == "STD_PROP_YES"))) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length)}) | map(. + {c:((if .prot then "P" else "S" end) + (if .trp >= 0.18861 then "T" else "R" end))}) | (map(.gd)|unique) as $D | [range(1; $D|length) as $i | $D[$i] as $td | (map(select(.gd < $td))) as $tr | (map(select(.gd == $td))) as $te | ($tr | group_by(.c) | map({key:.[0].c, value:((map(.y - .a)|add)/(length + 30))}) | from_entries) as $off | ($tr | group_by(.prot) | map({key:(.[0].prot|tostring), value:((map(.y - .a)|add)/(length + 30))}) | from_entries) as $poff | $te | map(. + {pc:cl(.a + ($off[.c] // 0)), pp:cl(.a + ($poff[.prot|tostring] // 0)), td:$td})] | flatten | . as $A | {test_legs:length, test_dates:(map(.td)|unique|length), brier_ask:(br(.a)*100000|round/100000), brier_series_shift:(br(.pp)*100000|round/100000), brier_trdep_shift:(br(.pc)*100000|round/100000), hit:(map(.y)|add/length*1000|round/10), ask:(map(.a)|add/length*1000|round/10), by_date:(group_by(.td)|map({d:.[0].td, n:length, b_ask:(br(.a)*10000|round/10000), b_ser:(br(.pp)*10000|round/10000), b_tr:(br(.pc)*10000|round/10000)})), dates_tr_better_than_ser:(group_by(.td)|map(select(br(.pc) < br(.pp)))|length), paired:(map(((.pc - .y)*(.pc - .y)) - ((.pp - .y)*(.pp - .y))) as $dd | ($dd|add/length) as $m | {mean_diff:($m*100000|round/100000), z:(($m / ((($dd|map((. - $m)*(. - $m))|add)/($dd|length - 1))|sqrt) * ($dd|length|sqrt))*100|round/100)}), trdep_prot_test:(map(select(.c == "PT"))|{n:length, hit:(map(.y)|add/length*1000|round/10), ask:(map(.a)|add/length*1000|round/10), adj:(map(.pc)|add/length*1000|round/10), b_ask:(br(.a)*10000|round/10000), b_tr:(br(.pc)*10000|round/10000)})}' research/claude_architect/reports/CLA-442_scripts/nba442b.jsonl > research/claude_architect/reports/CLA-442_scripts/p11_walkforward.json
```

The paired z treats legs as independent. With game clustering it would be smaller still.

### P12 `p12_calibration.json`

```
jq -s -c 'def band: if .a >= 0.96 then "96-99" elif .a >= 0.92 then "92-95" elif .a >= 0.88 then "88-91" elif .a >= 0.84 then "84-87" else "lt84" end; def cell: (length) as $n | (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.gc) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end), g:(map(.gc)|unique|length), brier:((map((.a - .y)*(.a - .y))|add)/$n*10000|round/10000)}; map(select(.a != null and .trp != null and .sd == "yes" and (.cls == "PROT_FLOOR_YES" or .cls == "STD_PROP_YES"))) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length)}) | {prot:(map(select(.prot))|group_by([band, (.trp >= 0.18861)])|map({band:(.[0]|band), trdep:(.[0].trp >= 0.18861)} + cell)), std:(map(select(.prot|not))|group_by([band, (.trp >= 0.18861)])|map({band:(.[0]|band), trdep:(.[0].trp >= 0.18861)} + cell))}' research/claude_architect/reports/CLA-442_scripts/nba442b.jsonl > research/claude_architect/reports/CLA-442_scripts/p12_calibration.json
```

### P13 (printed): players behind the TRDEP Protected misses

```
jq -s -c 'map(select(.a != null and .trp != null and .sd == "yes" and .cls == "PROT_FLOOR_YES" and .trp >= 0.18861)) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length), copies:length}) | group_by(.nm) | map({nm:.[0].nm, tm:.[0].tm, trp:(.[0].trp*1000|round/1000), ppg:(.[0].ppg*10|round/10), n:length, miss:(map(select(.y == 0))|length), copies:(map(.copies)|add), miss_copies:(map(select(.y == 0)|.copies)|add // 0), dates:(map(.gd)|unique), mks:(map(select(.y == 0)|.mk + ">" + (.k|tostring))|unique)}) | sort_by(-.miss_copies) | .[0:12]' research/claude_architect/reports/CLA-442_scripts/nba442b.jsonl
```

### P14 (printed): tracked plain YES legs by game late-clock share

```
cat research/claude_architect/reports/CLA-442_scripts/sb_nba.jsonl research/claude_architect/reports/CLA-254_scripts/legs254.jsonl | jq -c -n 'def hl3: if .hlg < 0.29166 then "SHORT" elif .hlg >= 0.31286 then "LONG" else "MID" end; def cell: (length) as $n | (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.g) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end), g:(map(.g)|unique|length)}; reduce inputs as $r ({h:{},l:[]}; if ($r|has("pl")) then (if $r.m != null then .h[$r.g] += [$r.m.hl] else . end) elif ($r.side == "yes" and $r.mt and $r.bid != null and $r.ask != null and ($r.ask - $r.bid) < 0.05) then .l += [$r] else . end) | . as $S | $S.l | map(select(($S.h[.gid] // [])|length == 2)) | map({g:.gid, d, y:.hit, a:((.ask + .bid)/2), hlg:($S.h[.gid]|add/2)}) | map(select(.a >= 0.85 and .a < 0.99)) | {all:(group_by(hl3)|map({t:(.[0]|hl3)} + cell)), late:(map(select(.d >= "2026-12-16"))|group_by(hl3)|map({t:(.[0]|hl3)} + cell))}'
```

## Traps met

- `{ge96: .[0].a >= 0.96}` fails to parse in jq ("unexpected >="). An object value holding a comparison needs its own parentheses.
- `jq -n -s` with `[inputs]` gives one array element (the slurped array), not the rows. Use `jq -n '[inputs]'` without `-s`.
- `python3 -c` is refused in the parallel runner, and so are commands chained with `;` (each part is checked separately).
