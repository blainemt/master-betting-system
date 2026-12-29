# CLA-438 scripts: failure-mode post-mortem, foul drawing vs opponent foul rate

Built 2026-12-27, 22:16–22:50 PT, by Claude Architect worker 5. Report: `../cla-438_failure_mode_and_post_mortem_review_foul_drawing_vs_opponent.md`.

- `python3` was refused in this runner. Every number came from the inline one-line `jq` programs below, pasted between single quotes.
- No SQLite file was opened, no production file was edited and no network call was made.
- The newest outcome read is slate 2026-12-26. Nothing from the sealed Dec 27+ holdout was opened, and `data/cbb/summaries` was not read.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = this folder. The real commands used absolute paths.

## Files

| File | Rows | Content |
|---|---:|---|
| `snap438.jsonl` | 24,519 | As-of NBA snapshots, one set per calendar date from Oct 24 to Dec 27, built from games strictly before that date. `kind:"team"` rows (1,950) hold `cpf`, `cfa`, `cdr`, `cfd` (shrunk K = 5, centred) plus `Lpf` and `Lfta`. `kind:"pl"` rows (22,569) hold `g`, `mpg`, `fta36`, `pf36`, `ftapg`, `ptspg`, `tok` and `t` |
| `nba_legs438.jsonl` | 10,206 | Every NBA ticket-leg of `R/CLA-427_scripts/tl427.jsonl`, joined on date + Kalshi team + name token to player and opponent features and the realised box (`rfta`, `rpf`, `rmin`, `rpts`) |
| `cbb_legs438.jsonl` | 1,323 | Every NCAAB ticket-leg, joined to `R/CLA-344_scripts/g344.jsonl` through the ticker (or event ticker) in `kal_ncaab_src.jsonl`. Fields `w`, `gtap`, `side`, `rfta`, `rpf`, `ot`, `tres` |
| `flags438.jsonl` | 11,529 | Per ticket-leg rule flags F1–F8 and P2 |
| `shadow_pm438_legs_through_20261226.jsonl` | 6,480 | Shadow post-mortem rows, schema `cla438.foul_matchup.pm_leg.v1` |
| `out_p1` … `out_p9` | 1 each | Saved pass outputs (see the report section named in each pass below) |

## Golden values

| Check | Value |
|---|---|
| NBA props with player features / opponent features / realised box | 7,899 / 9,536 / 5,057 of 10,206 |
| NBA unique priced prop legs with features | 3,987 |
| PTS YES unique legs: all / STINGY opp | −4.5 ± 2.3 (390) / −8.7 ± 4.3 (123) |
| Matchup FTA vs realised surprise | r 0.056, slope 0.47, n 1,130 |
| F2 unique: all / Oct–Nov / Dec | −10.0 ± 4.3 (152) / +2.2 ± 5.5 / −15.3 ± 5.0 |
| Rescues: F1, F2, F3, P2 | 1, 1, 1, 5 |
| Walk-forward pooled gain, `sg × mg` | −0.00035 ± 0.00026 (779 legs, 104 games) |
| Shadow rows: NBA misses / NCAAB misses | 836 / 122 |

## Programs (bodies as run)

### Stage 1: snapshot (`snap438.jsonl`)
```
jq -s -c 'def k: {"GS":"GSW","NY":"NYK","SA":"SAS","NO":"NOP","UTAH":"UTA","WSH":"WAS"}[.] // .; def nmtok: ascii_upcase | gsub("[^A-Z ]";"") | split(" ") | map(select(length>0)) | if length>1 then (.[0][0:1] + (.[1:]|join(""))) else .[0] end; (map(. as $g | {d:$g.date, id:$g.id, tm:[$g.teams[] | . as $t | ($g.teams|map(select(.a != $t.a))|.[0].a) as $o | {a:($t.a|k), o:($o|k), pf:([$g.players[]|select(.t==$t.a)|(.pf//0)]|add), fta:([$g.players[]|select(.t==$t.a)|(.fta//0)]|add), ofta:([$g.players[]|select(.t==$o)|(.fta//0)]|add), opf:([$g.players[]|select(.t==$o)|(.pf//0)]|add)}], pl:[$g.players[] | {id, n, t:(.t|k), min:(.min//0), fta:(.fta//0), pf:(.pf//0), pts:(.pts//0)}]})) as $G | [range(0;68)] | map(("2026-10-21T12:00:00Z"|fromdateiso8601) + 86400*. | todate | .[0:10]) as $D | $D[] as $d | ($G|map(select(.d < $d))) as $H | select(($H|length) > 20) | ([$H[].tm[]]) as $TM | ($TM|length) as $nt | ($TM|map(.pf)|add/$nt) as $Lpf | ($TM|map(.fta)|add/$nt) as $Lfta | (($TM|group_by(.a)|map({kind:"team", d:$d, a:.[0].a, g:length, cpf:(((map(.pf)|add)+5*$Lpf)/(length+5) - $Lpf), cfa:(((map(.ofta)|add)+5*$Lfta)/(length+5) - $Lfta), cdr:(((map(.opf)|add)+5*$Lpf)/(length+5) - $Lpf), cfd:(((map(.fta)|add)+5*$Lfta)/(length+5) - $Lfta), Lpf:$Lpf, Lfta:$Lfta}))[]), (([$H[].pl[]]|group_by(.id)|map(select((map(.min)|add) >= 60) | {kind:"pl", d:$d, id:.[0].id, nm:.[0].n, tok:(.[0].n|nmtok), t:(last.t), g:length, mpg:((map(.min)|add)/length), fta36:((map(.fta)|add)*36/(map(.min)|add)), pf36:((map(.pf)|add)*36/(map(.min)|add)), ftapg:((map(.fta)|add)/length), ptspg:((map(.pts)|add)/length)}))[])' R/CLA-067_scripts/pg.jsonl > S/snap438.jsonl
```

### Stage 2: NBA leg join (`nba_legs438.jsonl`, corrected version keyed on team + token)
```
cat S/snap438.jsonl R/CLA-067_scripts/pg.jsonl R/CLA-427_scripts/tl427.jsonl | jq -n -c 'def k: {"GS":"GSW","NY":"NYK","SA":"SAS","NO":"NOP","UTAH":"UTA","WSH":"WAS"}[.] // .; def nmtok: ascii_upcase | gsub("[^A-Z ]";"") | split(" ") | map(select(length>0)) | if length>1 then (.[0][0:1] + (.[1:]|join(""))) else .[0] end; reduce inputs as $r ({P:{}, T:{}, R:{}, L:[], codes:{}}; if $r.kind == "pl" then (($r.d + "|" + $r.t + "|" + $r.tok) as $kk | if .P[$kk] != null and .P[$kk].id != $r.id then .P[$kk] = {amb:true} else .P[$kk] = $r end) elif $r.kind == "team" then (.T[$r.d + "|" + $r.a] = $r | .codes[$r.a] = 1) elif ($r|has("players")) then reduce $r.players[] as $p (.; ($r.date + "|" + ($p.t|k) + "|" + ($p.n|nmtok)) as $kk | if .R[$kk] != null then .R[$kk] = {amb:true} else .R[$kk] = {rfta:($p.fta//0), rpf:($p.pf//0), rmin:($p.min//0), rpts:($p.pts//0), gid:$r.id} end) elif $r.sp == "nba" then .L += [$r] else . end) | . as $S | $S.L[] | . as $l | ($l.m|split("-")) as $p | ($l.gseg[7:]) as $gt | ([$S.codes|keys[] | select(($gt|startswith(.)) or ($gt|endswith(.)))]) as $cand | ($cand | map(select(. as $c | ($gt|startswith($c) and ($cand|map(select(. != $c and ($gt|endswith(.))))|length)>0) or ($gt|endswith($c) and ($cand|map(select(. != $c and ($gt|startswith(.))))|length)>0)))) as $two | (if ($p|length) >= 3 then ($p[2]|sub("[0-9]+$";"")) else "" end) as $s3 | ([$two[] | select(. as $c | $s3|startswith($c))] | max_by(length)) as $tm | (if $tm == null then null else ($two|map(select(. != $tm))|.[0]) end) as $op | (if $tm == null then null else $s3[($tm|length):] end) as $tok | ($S.P[($l.gd // "") + "|" + ($tm // "") + "|" + ($tok // "")]) as $pl0 | (if ($pl0.amb // false) then null else $pl0 end) as $pl | ($S.T[($l.gd // "") + "|" + ($op // "")]) as $ot | ($S.T[($l.gd // "") + "|" + ($tm // "")]) as $tt | ($S.R[($l.gd // "") + "|" + ($tm // "") + "|" + ($tok // "")]) as $rz0 | (if ($rz0.amb // false) then null else $rz0 end) as $rz | $l + {team:$tm, opp:$op, ptok:$tok, amb:(($pl0.amb // false) or ($rz0.amb // false)), pfound:($pl != null), pnm:$pl.nm, pg_n:$pl.g, mpg:$pl.mpg, ftapg:$pl.ftapg, fta36:$pl.fta36, pf36:$pl.pf36, ptspg:$pl.ptspg, o_cfa:$ot.cfa, o_cpf:$ot.cpf, o_cfd:$ot.cfd, o_cdr:$ot.cdr, o_g:$ot.g, t_cfd:$tt.cfd, t_cfa:$tt.cfa, Lfta:$ot.Lfta, rfta:$rz.rfta, rpf:$rz.rpf, rmin:$rz.rmin, rpts:$rz.rpts}' > S/nba_legs438.jsonl
```
**Trap:** the first version keyed `P` and `R` on date + token only. Thirteen same-date pairs collide, for example Amen and Ausar Thompson, Donovan and Davion Mitchell, and Jalen and Jaylin Williams (same team, so unresolvable).

### Stage 3: NCAAB leg join (`cbb_legs438.jsonl`)
```
cat R/CLA-344_scripts/kal_ncaab_src.jsonl R/CLA-164_scripts/game_ptype_feats.jsonl R/CLA-344_scripts/g344.jsonl R/CLA-427_scripts/tl_all.jsonl | jq -n -c 'reduce inputs as $r ({K:{}, E:{}, N:{}, G:{}, L:[]}; if $r.s == "ncaab" then (.K[$r.tk] = $r | .E[$r.e] = $r.gid) elif ($r|has("hn")) then .N[$r.id] = {hn:$r.hn, an:$r.an} elif ($r|has("xh")) then .G[$r.id] = $r elif $r.sp == "cbb" then .L += [$r] else . end) | . as $S | $S.L[] | . as $l | ($l.m|split("-")) as $p | ($S.K[$l.m]) as $k | ($k.gid // $S.E[$p[0] + "-" + $p[1]]) as $gid | ($S.G[$gid // ""]) as $g | ($S.N[$gid // ""]) as $nm | (if $k == null or $k.team == null or $nm == null then null elif $k.team == $nm.hn then "h" elif $k.team == $nm.an then "a" else null end) as $side | ($p[0]|sub("KXNCAAMB";"")) as $c | $l + {cls:$c, gid:$gid, kfound:($k != null), gfound:($g != null), side:$side, w:(if $g then ($g.xh+$g.xa-2*$g.Lp) else null end), gtap:(if $g == null or $side == null then null elif $side == "h" then ($g.xh-$g.xa) else ($g.xa-$g.xh) end), tfav:(if $g == null or $side == null then null else ($g.fav == $side) end), ftpF:$g.ftpF, ftpD:$g.ftpD, p_fav:$g.p, ou:$g.ou, gsp:$g.sp, thr_k:$k.thr, ot:$g.ot, tot:$g.tot, tres:$g.tres, rfta:(if $g then ($g.rh.fta + $g.ra.fta) else null end), rpf:(if $g then ($g.rh.pf + $g.ra.pf) else null end), fm:$g.fm, ftp_side:(if $g == null or $side == null then null elif ($g.fav == $side) then $g.ftpF else $g.ftpD end), mid_k:$k.lm}' > S/cbb_legs438.jsonl
```

### Cut points (pre-December only)
```
jq -s -c 'def q($a; $f): ($a|sort) as $s | $s[(($s|length)*$f|floor)]; (map(select(.kind=="team" and .d < "2026-12-01" and .g >= 5))) as $T | (map(select(.kind=="pl" and .d < "2026-12-01" and .mpg >= 20 and .g >= 5))) as $P | {cfa33:q($T|map(.cfa);0.333), cfa67:q($T|map(.cfa);0.667), cfd67:q($T|map(.cfd);0.667), fta33:q($P|map(.ftapg);0.333), fta67:q($P|map(.ftapg);0.667), pf67:q($P|map(.pf36);0.667)}' S/snap438.jsonl
jq -s -c 'map(select(.day < "2026-12-01") | (.xh+.xa-2*.Lp)) | sort | {q33:.[(length/3|floor)], q67:.[(2*length/3|floor)]}' R/CLA-344_scripts/g344.jsonl
jq -s -c 'map(select(.day < "2026-12-01") | (.rh.fta+.ra.fta)) | sort | {q33:.[(length/3|floor)], q67:.[(2*length/3|floor)]}' R/CLA-344_scripts/g344.jsonl
```
These give `cfa` −1.12 / +0.75, `cfd` +0.73, `ftapg` 1.90 / 3.64, `pf36` 3.52, `w` −0.0094 / 0.038 and game FTA 35 / 47.

### Clustered calibration helper (used in p1, p6, p7, p9)
```
def cse(rows): (rows|length) as $n | if $n==0 then {n:0} else (rows|map(.y - .a)|add/$n) as $d | (rows|group_by(.gseg)|map((map(.y - .a)|add) - (length*$d))|map(.*.)|add) as $v | {n:$n, g:(rows|map(.gseg)|unique|length), hit:((rows|map(.y)|add/$n*1000|round)/10), ask:((rows|map(.a)|add/$n*1000|round)/10), diff:(($d*1000|round)/10), se:((($v|sqrt)/$n*1000|round)/10)} end;
```
- Unique legs: `group_by(.m + .s) | map(.[0])`.
- Classes: `oc` is FOULY if `o_cfa` ≥ 0.75, STINGY if ≤ −1.12. `dc` is HI if `ftapg` ≥ 3.64, LO if < 1.9.
- p1 (`out_p1_nba_cells.json`): cells per `cls|side` with ≥ 150 unique legs × {all, HI_FOULY, HI_STINGY, LO_FOULY, LO_STINGY, FOULY, STINGY, HI, LO}.
- NCAAB cells (report 3.2): the same helper keyed on `gid`, with `wc` HIGH if `w` ≥ 0.038 and LOW if < −0.0094.

### p2 attribution (`out_p2_nba_attrib.json`)
- Input: unique legs with box and features. `xf = ftapg × (1 + o_cfa/Lfta)` and `sh = rfta − xf`.
- PTS/PRA YES misses and hits are counted with `sh ≤ −3`; NO legs with `sh ≥ 3`.
- YES props are counted with `rpf ≥ 5` and `rpf ≥ 6`.
- Trouble flag: `pf36 ≥ 3.52` and `o_cfd ≥ 0.73`.
- `fta_pred`: one row per player-game (`group_by(.ptok + .gseg)`), regressing `rfta − ftapg` on `ftapg × o_cfa / Lfta` (slope and correlation).

### p3 NCAAB attribution (`out_p3_cbb_attrib.json`)
Unique legs with box. Misses and hits are counted by `rfta` ≥ 47 or ≤ 35, overtime, `w` HIGH, and the consistent combinations. Side legs are counted by the backed-team gap `gtap × (yes ? 1 : −1) ≤ −0.03`.

### Flags (`flags438.jsonl`)
```
cat R/CLA-344_scripts/nba344.jsonl S/nba_legs438.jsonl S/cbb_legs438.jsonl | jq -n -c 'def oc: if .o_cfa == null then "UNK" elif .o_cfa >= 0.75 then "FOULY" elif .o_cfa <= -1.12 then "STINGY" else "MID" end; def dc: if .ftapg == null then "UNK" elif .ftapg >= 3.64 then "HI" elif .ftapg < 1.9 then "LO" else "MD" end; reduce inputs as $r ({W:{}, out:[]}; if ($r|has("Lpf")) and ($r|has("tk")|not) then .W[$r.id] = $r.w else . as $S | ($r.cls) as $c | ($r.s) as $s | (if $r.sp == "nba" then ($S.W[$r.gid // ""]) else null end) as $w | ([ (if $r.sp=="nba" and ($c=="PTS" or $c=="PRA") and $s=="yes" and ($r|dc)=="HI" and ($r|oc)=="STINGY" then "F1" else empty end), (if $r.sp=="nba" and ($c=="PTS" or $c=="PRA") and $s=="yes" and ($r|oc)=="STINGY" then "F2" else empty end), (if $r.sp=="nba" and $s=="yes" and ($c=="PTS" or $c=="PRA" or $c=="REB" or $c=="AST" or $c=="3PT") and ($r.pf36 // 0) >= 3.52 and ($r.o_cfd // -9) >= 0.73 then "F3" else empty end), (if $r.sp=="cbb" and $c=="TOTAL" and $s=="no" and ($r.w // -9) >= 0.038 then "F4" else empty end), (if $r.sp=="cbb" and $c=="TOTAL" and $s=="yes" and $r.w != null and $r.w < -0.0094 then "F5" else empty end), (if $r.sp=="cbb" and ($c=="SPREAD" or $c=="GAME") and $r.gtap != null and ($r.gtap * (if $s=="yes" then 1 else -1 end)) <= -0.03 then "F6" else empty end), (if $r.sp=="nba" and ($c=="PTS" or $c=="PRA") and $s=="no" and ($r|dc)=="HI" and ($r|oc)=="FOULY" then "F7" else empty end), (if $r.sp=="nba" and ($c=="TOTAL" or $c=="TEAMTOTAL") and $s=="no" and $w != null and $w >= 2 then "F8" else empty end), (if $r.sp=="nba" and ($c=="TOTAL" or $c=="TEAMTOTAL") and $s=="yes" and $w != null and $w <= -2 then "F8" else empty end), (if $r.sp=="nba" and $s=="yes" and ($c=="REB" or $c=="AST" or $c=="3PT") and ($r|oc)=="STINGY" then "P2" else empty end) ]) as $f | .out += [{tk:$r.tk, m:$r.m, s:$r.s, f:$f, nw:$w}] end) | .out[]' > S/flags438.jsonl
```
Rule bodies, applied to each leg (`$c` = class, `$s` = side, `$w` = `nba344.w` via `gid`):
- **F1:** nba, PTS|PRA, yes, `dc` HI, `oc` STINGY.
- **F2:** nba, PTS|PRA, yes, `oc` STINGY.
- **F3:** nba, yes, PTS|PRA|REB|AST|3PT, `pf36 ≥ 3.52`, `o_cfd ≥ 0.73`.
- **F4:** cbb, TOTAL, no, `w ≥ 0.038`.
- **F5:** cbb, TOTAL, yes, `w < −0.0094`.
- **F6:** cbb, SPREAD|GAME, `gtap × (yes ? 1 : −1) ≤ −0.03`.
- **F7:** nba, PTS|PRA, no, HI, FOULY.
- **F8:** nba, TOTAL|TEAMTOTAL, either NO with `$w ≥ 2` or YES with `$w ≤ −2`.
- **P2:** nba, yes, REB|AST|3PT, STINGY.

### p4 ticket counterfactuals (`out_p4_ticket_cf.json`)
```
cat S/flags438.jsonl R/CLA-427_scripts/tl_all.jsonl | jq -n -c 'reduce inputs as $r ({F:{}, T:{}}; if ($r|has("f")) then .F[$r.tk + "|" + $r.m + "|" + $r.s] = $r.f else .T[$r.tk] += [$r] end) | . as $S | ["F1","F2","F3","F4","F5","F6","F7","F8","P2"] | map(. as $k | [$S.T | to_entries[] | .value as $L | ($L|map(. + {fl: (($S.F[.tk + "|" + .m + "|" + .s] // []) | index($k) != null)})) as $M | ($M|map(select(.fl))|length) as $nf | select($nf > 0) | ($M|all(.y==1)) as $won | ($M|map(select(.fl|not))) as $rest | ($M|map(select(.y==0))) as $mi | {won:$won, nf:$nf, mfl:($M|map(select(.fl and .y==0))|length), wfl:($M|map(select(.fl and .y==1))|length), rescued:(($won|not) and ($mi|all(.fl)) and ($rest|length) >= 2), emptied:(($rest|length) < 2), stake:$L[0].stake, payall:($L[0].stake / ($M|map(.a // 1)|reduce .[] as $x (1; . * $x))), payrest:($L[0].stake / ($rest|map(.a // 1)|reduce .[] as $x (1; . * $x))), ld:$L[0].ld, tk:$L[0].tk}] as $X | {rule:$k, tickets_touched:($X|length), won_touched:($X|map(select(.won))|length), legs_flagged:($X|map(.nf)|add), misses_removed:($X|map(.mfl)|add), winners_removed:($X|map(.wfl)|add), rescued:($X|map(select(.rescued))|length), rescued_list:($X|map(select(.rescued)|{ld, tk, stake:(.stake*100|round/100), net:((.payrest - .stake)*100|round/100)})), emptied:($X|map(select(.emptied))|length), won_pay_drop:(($X|map(select(.won)|(.payall - .payrest))|add // 0)*100|round/100)})' > S/out_p4_ticket_cf.json
```
**Trap:** the saved file also has `flagged_ask`, which counts a null ask as 0 and so reads low. Use the unique-leg asks in `out_p6_rule_calib.json` instead.

### p5 walk-forward (`out_p5_walkforward.json`)
```
def lg(p): (p/(1-p))|log; def sig(x): 1/(1+((0-x)|exp));
def fit(rows): reduce range(25) as $i (0; . as $b | (rows|map(sig(lg(.a) + $b*.x))) as $p | ([rows, $p] | transpose | map(.[0].x * (.[0].y - .[1])) | add) as $g | ([rows, $p] | transpose | map(.[0].x * .[0].x * .[1] * (1 - .[1])) | add) as $h | if $h > 0 then $b + $g/$h else $b end);
def blk: if .gd <= "2026-11-30" then 1 elif .gd <= "2026-12-10" then 2 elif .gd <= "2026-12-18" then 3 else 4 end;
```
- Fit on blocks < k and score block k, for k = 2, 3, 4. Gain = (y − a)² − (y − p)². The SE is clustered on `gseg`.
- Asks are clipped to [0.01, 0.99]. Input is unique legs with `pfound` and `o_cfa`.
- Terms: `sgn × ftapg × o_cfa / Lfta`; `sgn × o_cfa / 2.16`; `−sgn × trouble`; and the placebo on REB/AST/3PT.

### p6–p9
- **p6** (`out_p6_rule_calib.json`): flags joined to unique priced legs of `tl_all` by `m|s`; `cse` per rule, overall and split at Nov 30.
- **p7** (`out_p7_f2_robust.json`): PTS/PRA YES STINGY vs not by half, top opponents, top miss games, FTA surprise of misses, and the cell without the two worst games.
- **p8** (`out_p8_cause_2x2.json`): pre-game direction vs realised direction on shadow rows.
- **p9** (`out_p9_prot_band.json`): the STINGY cell split by Protected flag, the 96c floor and ask band.

### Shadow rows (`shadow_pm438_legs_through_20261226.jsonl`)
```
cat S/nba_legs438.jsonl S/cbb_legs438.jsonl | jq -s -c 'map(select(.cls != null)) | group_by(.m + "|" + .s) | map(. as $g | $g[0] as $l | (if $l.s=="yes" then 1 else -1 end) as $sg | ($l.sp=="nba" and ($l.cls=="PTS" or $l.cls=="PRA")) as $pts | ($l.sp=="nba" and $l.ptok != null and $l.ptok != "" and ($l.cls=="PTS" or $l.cls=="PRA" or $l.cls=="REB" or $l.cls=="AST" or $l.cls=="3PT" or $l.cls=="BLK" or $l.cls=="STL")) as $prop | ($l.sp=="cbb" and $l.cls=="TOTAL") as $ctot | (if $l.ftapg != null and $l.o_cfa != null then $l.ftapg * $l.o_cfa / $l.Lfta else null end) as $mg | (if $l.ftapg != null and $l.o_cfa != null then $l.ftapg * (1 + $l.o_cfa/$l.Lfta) else null end) as $xf | (if $pts then (if $l.o_cfa == null or $l.ftapg == null then "UNK" elif ($sg * $l.o_cfa) <= -1.12 then "HEAD" elif ($sg * $l.o_cfa) >= 0.75 then "TAIL" else "NEUT" end) elif $ctot then (if $l.w == null then "UNK" elif ($l.s=="no" and $l.w >= 0.038) or ($l.s=="yes" and $l.w < -0.0094) then "HEAD" elif ($l.s=="yes" and $l.w >= 0.038) or ($l.s=="no" and $l.w < -0.0094) then "TAIL" else "NEUT" end) else "NOSIGN" end) as $pre | ($prop and $l.s=="yes" and ($l.pf36 // 0) >= 3.52 and ($l.o_cfd // -9) >= 0.73) as $tr | (if $pts and $l.rfta != null and $xf != null then (if ($sg * ($l.rfta - $xf)) <= -3 then "WRONG" elif ($sg * ($l.rfta - $xf)) >= 3 then "RIGHT" else "NORMAL" end) elif $ctot and $l.rfta != null then (if ($l.s=="no" and $l.rfta >= 47) or ($l.s=="yes" and $l.rfta <= 35) then "WRONG" elif ($l.s=="no" and $l.rfta <= 35) or ($l.s=="yes" and $l.rfta >= 47) then "RIGHT" else "NORMAL" end) else null end) as $rd | ($prop and $l.s=="yes" and ($l.rpf // 0) >= 5) as $rtr | {schema:"cla438.foul_matchup.pm_leg.v1", sport:$l.sp, leg_key:($l.m + "|" + $l.s), market:$l.m, side:$l.s, cls:$l.cls, slate_date:($l.gd // $l.ld), game:($l.gseg // ($l.m|split("-")|.[1])), ask:$l.a, y:$l.y, n_ticketlegs:($g|length), stake_on_leg:(($g|map(.stake)|add)*100|round/100), feat:{ftapg:$l.ftapg, pf36:$l.pf36, o_cfa:$l.o_cfa, o_cfd:$l.o_cfd, mg:$mg, w:$l.w, gtap:$l.gtap}, pre:{dir:$pre, trouble:$tr}, real:{fta:$l.rfta, xfta:$xf, dir:$rd, pf:$l.rpf, min:$l.rmin, ot:$l.ot}, cause:(if $l.y == 1 then "HIT" elif $rtr then "FOUL_TROUBLE" elif $pre == "NOSIGN" then (if $prop and $l.rpf == null then "NOSIGN_NO_BOX" else "NOSIGN" end) elif $rd == null then "NO_REALISED" elif $pre == "HEAD" and $rd == "WRONG" then "FOUL_CONSISTENT" elif $rd == "WRONG" then "FOUL_UNPREDICTED" elif $pre == "HEAD" then "PREDICTED_NOT_REALISED" else "NOT_FOUL" end)})[]' > S/shadow_pm438_legs_through_20261226.jsonl
```
The Python functions `pre_direction`, `trouble_flag`, `realised_direction` and `cause` in the report section 9 mirror this program. The port was not executed.

## Runner notes
- `tee` inside a pipeline is refused, so write to a file and `cat` it in the next call.
- `jq -s` summaries that divide by an empty cell's length abort; guard with `[x,1]|max`.
