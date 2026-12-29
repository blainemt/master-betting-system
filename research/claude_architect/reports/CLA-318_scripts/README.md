# CLA-318 scripts: first-read target share, leg-selection rules

Written 2026-12-27. Every number in the report marked [M] came from the single-line `jq` programs below. Python and DuckDB were refused in this runner; the Python in report §6.2 was not executed.

Paths are shortened here. `R/` stands for `/workspace/master-betting/research/claude_architect/reports/` and `S/` for `R/CLA-318_scripts/`. Shell variables are refused in the runner, so each program was run with full paths.

## Inputs (read-only)

- `R/CLA-066_scripts/pg.jsonl`: nflverse weekly player-game rows 2020–2026 (`pid, nm, pos, s, w, st, g, tm, tgt, …`). A row exists only when the player had a pass attempt, target or carry.
- `R/CLA-133_scripts/fr.jsonl`: 18,732 WR/TE player-game × market rows, 2022–2026, with the CLA-081 walk-forward rung probabilities `p2`, outcomes `y`, as-of twins `tw` and same-game shares `act`. Rungs by index: `recy` 15, 25, 40, 50, 75, 100, 125 yards; `rec` 2, 3, 4, 5, 6, 8, 10 receptions.
- `R/CLA-133_scripts/tc.jsonl`: team-game target concentration (`fr1`, `fr2`, `hhi`) over the last 8 team games.
- `R/CLA-133_scripts/real_legs.jsonl`: 137 placed Kalshi NFL receiving legs (Dec 14–25), 97 matched to a twin row.
- `R/CLA-312_scripts/ctx.json`: `game|team` → listed starter's yards `py`, `miss`.
- `R/CLA-312_scripts/led_nfl.jsonl`, `R/CLA-217_scripts/shadow_rows_placed_nfl.jsonl`: placed NFL ticket-leg ledger and its parsed legs.
- `R/CLA-223_scripts/shadow_nfl07_upcoming.jsonl`: pre-game twin feed for games not yet kicked off at 5:36 AM PT on Dec 27 (no outcomes).
- `R/CLA-313_scripts/shadow_legs_2026-12-27.jsonl`, `shadow_tickets_2026-12-27.jsonl`: the 20 tickets placed for Dec 27, parsed by the sibling brief (legs, asks, stakes; no outcomes).

## Outputs

| File | Rows | Content |
|---|---:|---|
| `tgflag.jsonl` | 3,014 | Team-games from a team's 4th game of a season: `rts` returning share, `retp[]` returning players (`pid, sh`), `fvs`/`fvmax` fresh vacancy, `svs`/`svmax` standing vacancy |
| `pp.jsonl` | 9,363 | One row per WR/TE player-game: twins, same-day rank `rk`, floors `f80/f85/f90` (`mk, r, p, y`), breakout cells `b75, b100, c6`, concentration, return and vacancy flags |
| `r8.jsonl` | 3,558 | Team-game → `r8`: WR/TE ids ordered by targets over the team's previous 8 games |
| `pp2.jsonl` | 9,363 | `pp.jsonl` plus `rk8`, the strictly as-of rank (9 = not in the top 8) |
| `a1_cells.jsonl` | 102 | Inclusion and veto cells. Array: floor, cell, n, hit, mean p, gap, week-clustered SE, z, Brier |
| `a2_rank_splits.jsonl` | 142 | Same-day rank by season, share band, rung, position, tree size |
| `a3_wf_rank_fit.jsonl` | 3 | Walk-forward offset fit of the same-day rank code, alone and after share |
| `a4_pairs.jsonl` | 27 | Pair dependence. Array: cell, pairs, correlation, SE, z, joint count observed, expected |
| `a5_posthoc_splits.jsonl` | 40 | Lead tight end and third-option wide receiver by season, self-return by period, share-residual correlation |
| `a6_mechanism.jsonl` | 45 | Floors by same-day rank and the starter's realised yards (descriptive) |
| `a7_same_player_pair.jsonl` | 3 | A player's own yards floor × receptions floor |
| `a8_breakouts.jsonl` | 18 | Breakout candidates by same-day rank |
| `a9_strict_asof_rank.jsonl` | 25 | The rank cells again with `rk8` |
| `a10_wf_strict_fit.jsonl` | 9 | Walk-forward one-flag fits with `rk8`: three-level code, third-option wide receiver, tight end |
| `d27_prebet_audit.json` | 1 | Dec 27 receiving legs joined to the twin feed: per player, per tree, per ticket |
| `d27_shadow_all.json`, `shadow_legs_2026-12-27.jsonl` (92), `shadow_tickets_2026-12-27.jsonl` (20), `shadow_slate_2026-12-27.jsonl` (22) | | Shadow rows in the report §7 schemas |

Symbols: `z = (y − p)/sqrt(p(1 − p))`. Gap = hit rate − mean probability. Standard errors cluster on season-week: `SE = sqrt(C/(C−1) · Σ_c (S_c − n_c·m)²) / N`.

## Programs

**P1. Returning and vacated share per team-game (`tgflag.jsonl`)**

```
jq -s -c '(map(select(.st=="REG"))) as $PG | ($PG | group_by(.g+"|"+.tm) | map({key:(.[0].g+"|"+.[0].tm), value:(map(.tgt)|add)}) | from_entries) as $TT | $PG | group_by(.tm+"|"+(.s|tostring)) | .[] | (group_by(.g) | map({g:.[0].g, tm:.[0].tm, s:.[0].s, t:(.[0].s*100+.[0].w), pl:(map(select(.pos=="WR" or .pos=="TE") | {pid, tgt}))}) | sort_by(.t)) as $gs | range(3; $gs|length) as $i | $gs[$i] as $cur | $gs[0:$i] as $prev | ($prev | map(. as $pg | $TT[$pg.g+"|"+$pg.tm] as $tt | $pg.pl[] | {pid, tgt, tt:$tt}) | group_by(.pid) | map({pid:.[0].pid, gp:length, sh:((map(.tgt)|add)/((map(.tt)|add) | if . > 0 then . else 1 end))})) as $H | ($cur.pl | map(.pid)) as $today | ($prev | last | .pl | map(.pid)) as $last | ($H | map(select(.gp >= 3))) as $E | ($E | map(select((.pid as $p | $today | index($p)) != null and (.pid as $p | $last | index($p)) == null))) as $ret | ($E | map(select((.pid as $p | $today | index($p)) == null and (.pid as $p | $last | index($p)) != null))) as $fv | ($E | map(select((.pid as $p | $today | index($p)) == null and (.pid as $p | $last | index($p)) == null))) as $sv | {g:$cur.g, tm:$cur.tm, s:$cur.s, t:$cur.t, npg:$i, rts:(($ret|map(.sh)|add) // 0), retp:($ret|map({pid, sh})), fvs:(($fv|map(.sh)|add) // 0), fvmax:(($fv|map(.sh)|max) // 0), svs:(($sv|map(.sh)|add) // 0), svmax:(($sv|map(.sh)|max) // 0)}' R/CLA-066_scripts/pg.jsonl > S/tgflag.jsonl
```

Share `sh` = the player's targets ÷ team targets over the same-season games he played before this one (3+ games). Returning = has a row today, none in the team's previous game. Fresh vacancy = row in the previous game, none today. Standing vacancy = none in either.

**P2. Player-game panel (`pp.jsonl`)**

```
cat S/tgflag.jsonl R/CLA-133_scripts/tc.jsonl R/CLA-133_scripts/fr.jsonl | jq -c -n 'reduce inputs as $r ({F:{}, C:{}, P:{}}; if ($r|has("rts")) then .F[$r.g+"|"+$r.tm] = $r elif ($r|has("hhi")) then .C[$r.g+"|"+$r.tm] = {fr1:$r.fr1, fr2:$r.fr2, hhi:$r.hhi} else .P[$r.g+"|"+$r.tm+"|"+$r.pid][$r.mk] = $r end) | . as $D | [$D.P | to_entries[] | .value as $v | ($v.recy // $v.rec) as $b | select($b.tw != null) | {g:$b.g, s:$b.s, wk:($b.s*100+$b.w), tm:$b.tm, pid:$b.pid, nm:$b.nm, k:$b.k, tw:$b.tw, act:$b.act, ry:$v.recy, rc:$v.rec}] | group_by(.g+"|"+.tm) | .[] | (sort_by(0 - .tw.ts)) as $o | range(0; $o|length) as $i | $o[$i] as $r | $D.F[$r.g+"|"+$r.tm] as $f | $D.C[$r.g+"|"+$r.tm] as $c | def fl($T): (if $r.ry then ([range(0;4)|select($r.ry.p2[.] >= $T)]|max) else null end) as $a | (if $r.rc then ([range(0;4)|select($r.rc.p2[.] >= $T)]|max) else null end) as $b | if $a != null then {mk:"recy", r:([15,25,40,50][$a]), p:$r.ry.p2[$a], y:$r.ry.y[$a]} elif $b != null then {mk:"rec", r:([2,3,4,5][$b]), p:$r.rc.p2[$b], y:$r.rc.y[$b]} else null end; {g:$r.g, s:$r.s, wk:$r.wk, tm:$r.tm, pid:$r.pid, nm:$r.nm, k:$r.k, rk:($i+1), nel:($o|length), n:$r.tw.n, ts:$r.tw.ts, tsmin:$r.tw.tsmin, tssd:$r.tw.tssd, lead:$r.tw.lead, tr:($r.tw.ts3 - $r.tw.ts), ays:$r.tw.ays, ats:$r.act.ts, f80:fl(0.8), f85:fl(0.85), f90:fl(0.9), b75:(if $r.ry then {p:$r.ry.p2[4], y:$r.ry.y[4]} else null end), b100:(if $r.ry then {p:$r.ry.p2[5], y:$r.ry.y[5]} else null end), c6:(if $r.rc then {p:$r.rc.p2[4], y:$r.rc.y[4]} else null end), fr1:$c.fr1, fr2:$c.fr2, hhi:$c.hhi, hasf:($f != null), sret:(if $f then (if ($f.retp | map(.pid) | index($r.pid)) != null then 1 else 0 end) else null end), oret:(if $f then ($f.retp | map(select(.pid != $r.pid) | .sh) | max // 0) else null end), fvmax:$f.fvmax, fvs:$f.fvs, svmax:$f.svmax}' > S/pp.jsonl
```

Floor leg at threshold T: the tightest receiving-yards rung (15, 25, 40, 50) with `p2` ≥ T; if none, the tightest receptions rung (2, 3, 4, 5). `rk` is the same-day rank: position by 8-game target share among the team's WR/TE that have a row in `fr.jsonl` for this game.

**P3. Inclusion and veto cells (`a1_cells.jsonl`)**

```
jq -s -c 'def r3: (.*1000|round/1000); def st: length as $n | if $n == 0 then [0] else ((map(.y - .p)|add)/$n) as $m | (group_by(.wk)|map([length, (map(.y - .p)|add)])) as $W | ($W|length) as $C | (if $C > 1 then ((($C/($C - 1)) * ($W|map((.[1] - .[0]*$m)|.*.)|add)|sqrt)/$n) else null end) as $se | [$n, ((map(.y)|add)/$n|r3), ((map(.p)|add)/$n|r3), ($m|r3), ($se|if . then r3 else null end), (if $se and $se > 0 then ($m/$se*100|round/100) else null end), ((map((.y - .p)|.*.)|add)/$n*10000|round/10000)] end; . as $D | ("f80","f85","f90") as $T | ($D | map(select(.[$T] != null) | . + {y:.[$T].y, p:.[$T].p, mk:.[$T].mk, r:.[$T].r})) as $L | [["all", $L], ["ts_lt13", ($L|map(select(.ts < 0.13)))], ["ts_13_19", ($L|map(select(.ts >= 0.13 and .ts < 0.19)))], ["ts_19_26", ($L|map(select(.ts >= 0.19 and .ts < 0.26)))], ["ts_ge26", ($L|map(select(.ts >= 0.26)))], ["rk1", ($L|map(select(.rk == 1)))], ["rk2", ($L|map(select(.rk == 2)))], ["rk3p", ($L|map(select(.rk >= 3)))], ["lead_ge50", ($L|map(select(.lead >= 0.5)))], ["lead_0", ($L|map(select(.lead == 0)))], ["RL", ($L|map(select(.n == 8 and .ts >= 0.19 and .tsmin >= 0.10)))], ["notRL", ($L|map(select((.n == 8 and .ts >= 0.19 and .tsmin >= 0.10)|not)))], ["tsmin_lt05", ($L|map(select(.tsmin < 0.05)))], ["tr_dn", ($L|map(select(.tr <= (0 - 0.04))))], ["tr_up", ($L|map(select(.tr >= 0.04)))], ["tr_flat", ($L|map(select(.tr > (0 - 0.04) and .tr < 0.04)))], ["sd_hi", ($L|map(select(.tssd >= 0.08)))], ["sd_lo", ($L|map(select(.tssd < 0.05)))], ["n_lt8", ($L|map(select(.n < 8)))], ["WR", ($L|map(select(.k == "WR")))], ["TE", ($L|map(select(.k == "TE")))], ["mk_recy", ($L|map(select(.mk == "recy")))], ["mk_rec", ($L|map(select(.mk == "rec")))], ["sret", ($L|map(select(.hasf and .sret == 1)))], ["oret15", ($L|map(select(.hasf and .sret == 0 and .oret >= 0.15)))], ["oret10", ($L|map(select(.hasf and .sret == 0 and .oret >= 0.10)))], ["fv15", ($L|map(select(.hasf and .fvmax >= 0.15)))], ["fv10", ($L|map(select(.hasf and .fvmax >= 0.10)))], ["sv15", ($L|map(select(.hasf and .svmax >= 0.15)))], ["stable_tree", ($L|map(select(.hasf and .sret == 0 and .oret < 0.10 and .fvmax < 0.10)))], ["hhi_hi", ($L|map(select(.hhi != null and .hhi >= 0.153)))], ["hhi_lo", ($L|map(select(.hhi != null and .hhi < 0.130)))], ["fr1_hi", ($L|map(select(.fr1 != null and .fr1 >= 0.32)))], ["fr1_lo", ($L|map(select(.fr1 != null and .fr1 < 0.265)))]] | .[] | [$T, .[0]] + (.[1]|st)' S/pp.jsonl > S/a1_cells.jsonl
```

The share cuts 0.13, 0.19, 0.26 are the CLA-223 band cuts. The role-lock composite, trend ±0.04 and volatility 0.08 / 0.05 were fixed before the cells were read. The concentration cuts (0.130, 0.153; 0.265, 0.32) are pooled terciles, so those cells are descriptive.

**P4. Same-day rank splits (`a2_rank_splits.jsonl`)**

Same `st` (without the Brier column) and leg construction as P3, then:

```
def rkc: if .rk == 1 then "rk1" elif .rk == 2 then "rk2" else "rk3p" end; def tsb: if .ts < 0.19 then "ts_lt19" elif .ts < 0.26 then "ts_19_26" else "ts_ge26" end; … (($L | group_by([rkc, .s]) | map([$T, "season", (.[0]|rkc), .[0].s] + st)), ($L | group_by([rkc, tsb]) | map([$T, "tsband", (.[0]|rkc), (.[0]|tsb)] + st)), ($L | group_by([rkc, .mk, .r]) | map([$T, "rung", (.[0]|rkc), (.[0].mk + (.[0].r|tostring))] + st)), ($L | group_by([rkc, .k]) | map([$T, "pos", (.[0]|rkc), .[0].k] + st)), ($L | group_by([rkc, (.nel >= 3)]) | map([$T, "nel3p", (.[0]|rkc), (.[0].nel >= 3)] + st))) | .[]
```

**P5. Walk-forward fit of the same-day rank code (`a3_wf_rank_fit.jsonl`)**

```
jq -s -c 'def sg: 1/(1+((0 - .)|exp)); def lo: (./(1 - .))|log; def sq: .*.; def fit1($R): reduce range(0;8) as $it (0; . as $a | ($R | reduce .[] as $r ([0,0]; (($r.o + $a)|sg) as $p | [.[0] + ($r.y - $p), .[1] + $p*(1 - $p)])) as $g | $a + ($g[0]/$g[1])); def fit2($R): reduce range(0;8) as $it ([0,0]; . as $ab | ($R | reduce .[] as $r ([0,0,0,0,0]; (($r.o + $ab[0] + $ab[1]*$r.x)|sg) as $p | ($p*(1 - $p)) as $q | ($r.y - $p) as $e | [.[0]+$e, .[1]+$e*$r.x, .[2]+$q, .[3]+$q*$r.x, .[4]+$q*$r.x*$r.x])) as $g | (($g[2]*$g[4]) - ($g[3]*$g[3])) as $det | [$ab[0] + (($g[4]*$g[0] - $g[3]*$g[1])/$det), $ab[1] + (($g[2]*$g[1] - $g[3]*$g[0])/$det)]); . as $D | (["f80",0.8],["f85",0.85],["f90",0.9]) as $TT | $TT[0] as $T | $TT[1] as $thr | ($D | map(select(.[$T] != null) | {s, wk, y:.[$T].y, o:(.[$T].p|lo), p:.[$T].p, ts, xr:(if .rk == 1 then 1 elif .rk == 2 then 0 else (0 - 1) end)})) as $L | [(2023,2024,2025,2026) as $S | ($L|map(select(.s < $S))) as $tr | ($L|map(select(.s == $S))) as $te | (($tr|map(.ts)|add)/($tr|length)) as $mt | ((($tr|map((.ts - $mt)|sq)|add)/($tr|length))|sqrt) as $sdt | fit1($tr) as $a0 | fit2($tr|map(. + {x:.xr})) as $R | fit2($tr|map(. + {x:((.ts - $mt)/$sdt)})) as $TS | fit2($tr|map(. + {o:(.o + $TS[0] + $TS[1]*((.ts - $mt)/$sdt)), x:.xr})) as $TR | {S:$S, a0:$a0, R:$R, TS:$TS, TR:$TR, rows:($te|map(((.ts - $mt)/$sdt) as $zt | ((.o + $a0)|sg) as $pb | ((.o + $R[0] + $R[1]*.xr)|sg) as $pr | ((.o + $TS[0] + $TS[1]*$zt)|sg) as $pt | ((.o + $TS[0] + $TS[1]*$zt + $TR[0] + $TR[1]*.xr)|sg) as $ptr | {wk:.wk, y:.y, p:.p, pr:$pr, xr:.xr, d_raw:(((.p - .y)|sq) - (($pb - .y)|sq)), d_r:((($pb - .y)|sq) - (($pr - .y)|sq)), d_t:((($pb - .y)|sq) - (($pt - .y)|sq)), d_tr:((($pt - .y)|sq) - (($ptr - .y)|sq))}))}] | . as $F | ($F|map(.rows[])) as $W | ($W|length) as $N | def cl(f): (($W|map(f)|add)/$N) as $m | ($W|group_by(.wk)|map([length, (map(f)|add)])) as $G | ($G|length) as $C | ((($C/($C - 1)) * ($G|map((.[1] - .[0]*$m)|sq)|add)|sqrt)/$N) as $se | [($m*1000000|round/100), ($se*1000000|round/100), ($m/$se*100|round/100)]; def hr: if length > 0 then [length, ((map(.y)|add)/length*1000|round/1000), ((map(.pr)|add)/length*1000|round/1000)] else [0] end; {T:$T, N:$N, brier_raw:(($W|map((.p - .y)|sq)|add)/$N*10000|round/10000), recal_gain_e4:cl(.d_raw), rank_gain_e4:cl(.d_r), ts_gain_e4:cl(.d_t), rank_after_ts_gain_e4:cl(.d_tr), coef_R:($F|map([.S, (.R[1]*1000|round/1000)])), coef_TS:($F|map([.S, (.TS[1]*1000|round/1000)])), coef_TR:($F|map([.S, (.TR[1]*1000|round/1000)])), adj_ge:($W|map(select(.pr >= $thr))|hr), adj_lt:($W|map(select(.pr < $thr))|hr), adj_by_rank:($W|group_by(.xr)|map([.[0].xr] + hr))}' S/pp.jsonl > S/a3_wf_rank_fit.jsonl
```

For each test season 2023–2026 the fit uses earlier seasons only. Offset = log-odds of the model probability; `fit1` is an intercept; `fit2` adds one coefficient. Gains are Brier differences × 10⁻⁴ against the intercept-only fit, with season-week clusters.

**P6. Pair dependence (`a4_pairs.jsonl`)**

```
jq -s -c 'def z($y;$p): (($y - $p)/(($p*(1 - $p))|sqrt)); def cs: length as $n | ((map(.v)|add)/$n) as $r | ((group_by(.wk)|map((map(.v)|add) - $r*length)|map(.*.)|add|sqrt)/$n) as $se | [$n, ($r*1000|round/1000), ($se*1000|round/1000), ($r/$se*100|round/100), ((map(.bm // 0)|add)), ((map(.em // 0)|add)*100|round/100)]; [group_by(.g+"|"+.tm) | .[] | . as $tg | range(0; $tg|length) as $i | range(0; $tg|length) as $j | select($i != $j) | (if $tg[$i].rk < $tg[$j].rk then [$tg[$i], $tg[$j]] else [$tg[$j], $tg[$i]] end) as $ab | $tg[$i] as $a | $tg[$j] as $b | (("f80","f85","f90") as $T | select($i < $j and $a[$T] != null and $b[$T] != null) | (z($a[$T].y;$a[$T].p) * z($b[$T].y;$b[$T].p)) as $v | ((1 - $a[$T].y)*(1 - $b[$T].y)) as $bm | ((1 - $a[$T].p)*(1 - $b[$T].p)) as $em | ({cat:($T+"_ff_all")}, {cat:($T+"_ff_"+(if $ab[0].rk == 1 and $ab[1].rk == 2 then "r1r2" elif $ab[0].rk == 1 then "r1r3p" else "r2pr3p" end))}, (if $a.hhi != null and $a.hhi >= 0.153 then {cat:($T+"_ff_hhiHi")} elif $a.hhi != null and $a.hhi < 0.130 then {cat:($T+"_ff_hhiLo")} else empty end), (if $a.fr2 != null and $a.fr2 >= 0.55 then {cat:($T+"_ff_fr2ge55")} else empty end)) + {wk:$a.wk, v:$v, bm:$bm, em:$em}), (select($a.f80 != null and $b.b100 != null and $b.b100.p >= 0.15) | {cat:"f80_x_mate_b100", wk:$a.wk, v:(z($a.f80.y;$a.f80.p) * z($b.b100.y;$b.b100.p))}), (select($a.f80 != null and $b.b75 != null and $b.b75.p >= 0.30) | {cat:"f80_x_mate_b75", wk:$a.wk, v:(z($a.f80.y;$a.f80.p) * z($b.b75.y;$b.b75.p))}), (select($a.f90 != null and $b.b75 != null and $b.b75.p >= 0.30) | {cat:"f90_x_mate_b75", wk:$a.wk, v:(z($a.f90.y;$a.f90.p) * z($b.b75.y;$b.b75.p))}), (select($i < $j and $a.b75 != null and $b.b75 != null and $a.b75.p >= 0.30 and $b.b75.p >= 0.30) | {cat:"b75_x_b75", wk:$a.wk, v:(z($a.b75.y;$a.b75.p) * z($b.b75.y;$b.b75.p)), bm:($a.b75.y*$b.b75.y), em:($a.b75.p*$b.b75.p)}), (select($i < $j and $a.b100 != null and $b.b100 != null and $a.b100.p >= 0.15 and $b.b100.p >= 0.15) | {cat:"b100_x_b100", wk:$a.wk, v:(z($a.b100.y;$a.b100.p) * z($b.b100.y;$b.b100.p)), bm:($a.b100.y*$b.b100.y), em:($a.b100.p*$b.b100.p)}), (select($i < $j and $a.ats != null and $b.ats != null and $ab[0].rk == 1 and $ab[1].rk == 2) | {cat:"share_resid_r1r2", wk:$a.wk, v:((($a.ats - $a.ts)/0.07) * (($b.ats - $b.ts)/0.07))})] | group_by(.cat) | map([.[0].cat] + cs) | .[]' S/pp.jsonl > S/a4_pairs.jsonl
```

For floor pairs the last two columns are double misses observed and expected. For breakout pairs they are double hits observed and expected. `share_resid_r1r2` divides each residual by a fixed 0.07, so it is a scaled covariance; the Pearson figure in the report comes from P7.

**P7. Post-hoc splits and the share-residual correlation (`a5_posthoc_splits.jsonl`)**

Same `st` as P4, then per floor: `select(.rk == 1 and .k == "TE") | group_by(.s)`; `select(.rk >= 3 and .k == "WR") | group_by(.s)`; `select(.hasf and .sret == 1) | group_by(.s <= 2024)`; absolute hit and mean p for `rk == 1` against the rest. Pearson: per team-game take the `rk == 1` and `rk == 2` rows, `x = ats − ts` for each, and compute the ordinary correlation.

**P8. Mechanism by the starter's yards (`a6_mechanism.jsonl`)**

```
cat R/CLA-312_scripts/ctx.json S/pp.jsonl | jq -c -n 'def r3: (.*1000|round/1000); input as $ctx | [inputs | . as $r | $ctx[$r.g+"|"+$r.tm] as $c | select($c != null and $c.py != null and $c.miss == 0) | $r + {py:$c.py}] | . as $D | ("f80","f85","f90") as $T | $D | map(select(.[$T] != null) | {y:.[$T].y, p:.[$T].p, rc:(if .rk == 1 then (if .k == "TE" then "1TE" else "1WR" end) elif .rk == 2 then "2" else (if .k == "WR" then "3pWR" else "3pTE" end) end), band:(if .py < 150 then "u150" elif .py < 250 then "150_249" else "250p" end)}) | group_by([.rc, .band]) | map([$T, .[0].rc, .[0].band, length, ((map(.y)|add)/length|r3), ((map(.p)|add)/length|r3)]) | .[]' > S/a6_mechanism.jsonl
```

Conditioned on an outcome (the starter's yards); descriptive only.

**P9. Same-player yards floor × receptions floor (`a7_same_player_pair.jsonl`)**

```
jq -s -c 'def z($y;$p): (($y - $p)/(($p*(1 - $p))|sqrt)); def r3: (.*1000|round/1000); (map(select(.tw != null)) | group_by(.g+"|"+.pid) | map(select(length == 2) | (map(select(.mk == "recy"))|first) as $a | (map(select(.mk == "rec"))|first) as $b | select($a != null and $b != null) | {wk:($a.s*100+$a.w), a:$a, b:$b})) as $P | (0.8, 0.85, 0.9) as $T | [$P[] | ([range(0;4) as $i | select(.a.p2[$i] >= $T) | $i]|max) as $i | ([range(0;4) as $j | select(.b.p2[$j] >= $T) | $j]|max) as $j | select($i != null and $j != null) | {wk, v:(z(.a.y[$i];.a.p2[$i]) * z(.b.y[$j];.b.p2[$j])), both:(.a.y[$i]*.b.y[$j]), pr:(.a.p2[$i]*.b.p2[$j]), mn:([.a.p2[$i], .b.p2[$j]]|min), ya:.a.y[$i], yb:.b.y[$j]}] | length as $n | ((map(.v)|add)/$n) as $r | {T:$T, pairs:$n, r:($r|r3), se:(((group_by(.wk)|map((map(.v)|add) - $r*length)|map(.*.)|add|sqrt)/$n)|r3), both_hit:((map(.both)|add)/$n|r3), product:((map(.pr)|add)/$n|r3), min_p:((map(.mn)|add)/$n|r3), yards_hit:((map(.ya)|add)/$n|r3), rec_hit:((map(.yb)|add)/$n|r3)}' R/CLA-133_scripts/fr.jsonl > S/a7_same_player_pair.jsonl
```

**P10. Breakouts by same-day rank (`a8_breakouts.jsonl`)**

Same `st` as P4. Candidates: `b75.p ≥ 0.30`, `b100.p ≥ 0.15`, `c6.p ≥ 0.30`. Cells: all, by `rkc`, `ays ≥ 0.30`, `tr ≥ 0.04`.

**P11. Strictly as-of rank (`r8.jsonl`, `pp2.jsonl`, `a9_strict_asof_rank.jsonl`)**

```
jq -s -c '(map(select(.st == "REG" and .tgt > 0))) as $PG | ($PG | group_by(.tm) | map({key: .[0].tm, value: (group_by(.g) | map({g: .[0].g, t: (.[0].s * 100 + .[0].w), s: .[0].s, pl: map({pid, pos, tgt})}) | sort_by(.t))}) | from_entries) as $TH | $TH | to_entries[] | .key as $tm | .value as $gs | range(0; $gs | length) as $i | $gs[$i] as $cur | ($gs[0:$i] | map(select(.s >= $cur.s - 1)) | .[-8:]) as $h | select(($h | length) >= 4) | ($h | map(.pl[]) | map(select(.pos == "WR" or .pos == "TE")) | group_by(.pid) | map({pid: .[0].pid, tgt: (map(.tgt)|add)}) | sort_by(0 - .tgt)) as $ag | {g: $cur.g, tm: $tm, r8: ($ag | map(.pid) | .[0:8])}' R/CLA-066_scripts/pg.jsonl > S/r8.jsonl
```

```
cat S/r8.jsonl S/pp.jsonl | jq -c -n 'reduce inputs as $r ({R:{}, P:[]}; if ($r|has("r8")) then .R[$r.g+"|"+$r.tm] = $r.r8 else .P += [$r] end) | . as $D | $D.P[] | . as $r | $D.R[$r.g+"|"+$r.tm] as $l | $r + {rk8:(if $l == null then null else ((($l|index($r.pid)) // 8) + 1) end)}' > S/pp2.jsonl
```

Cells (same `st`): `rk8 == 1`, `rk8 == 2`, `rk8 >= 3`, `rk8 == 1 and TE`, `rk8 == 1 and WR`, `rk8 >= 3 and WR`, `rk8 >= 3 and TE`, and `rk == 1 and rk8 >= 2` ("promoted today"). `rk8` uses only the team's previous 8 games (current or previous season), so it needs no knowledge of who is active.

**P12. Walk-forward one-flag fits with the strict rank (`a10_wf_strict_fit.jsonl`)**

`fit1` and `fit2` as in P5. For each floor and each of three codes (`code3`: +1 / 0 / −1 for `rk8` 1 / 2 / 3+; `wr3`: 1 when `rk8 >= 3` and WR; `te`: 1 for a tight end), fit on earlier seasons, score 2023–2026, and print the Brier gain over the intercept-only fit, its clustered SE and t, the four fold coefficients, and hit / raw p / adjusted p for flagged legs and for legs whose adjusted probability is at or above, and below, the floor.

**P13. Placed legs and tickets (report §3.8)**

```
cat R/CLA-133_scripts/real_legs.jsonl S/pp.jsonl | jq -c -n 'reduce inputs as $r ({L:[], P:{}}; if ($r|has("ticker")) then .L += [$r] else (if $r.s == 2026 then .P[$r.nm+"|"+(($r.wk - 202600)|tostring)] = {rk:$r.rk, pos:$r.k, sret:$r.sret, oret:$r.oret} else . end) end) | . as $D | [$D.L[] | select(.m == 1) | . + ($D.P[.nm+"|"+(.wk|tostring)] // {rk:null})] | …'
```

then group YES and NO legs by rank class (legs, hits, mean ask where present, ticket count, `*PROT` count) and list the YES misses.

```
cat R/CLA-217_scripts/shadow_rows_placed_nfl.jsonl R/CLA-312_scripts/led_nfl.jsonl | jq -s -c '(map(select(.feature_set != null)) | reduce .[] as $r ({}; .[$r.ticker+"|"+$r.side] = {sg:$r.stat_group, gid:$r.game_id, tm:$r.team})) as $M | map(select(.combo != null) | . + ($M[.ticker+"|"+.side] // {})) | group_by(.date) | map(. as $day | ($day|group_by(.combo)) as $tix | ($day | map(select(.side=="yes" and .sg=="receiving"))) as $rec | {date:$day[0].date, tickets:($tix|length), with_recv:($tix|map(select(any(.[]; .side=="yes" and .sg=="receiving")))|length), tree_max:($tix|map([.[]|select(.side=="yes" and .sg=="receiving")] | group_by(.gid+"|"+.tm) | map(map(.ticker|split("-")[2])|unique|length) | max // 0) | group_by(.) | map([.[0], length])), same_player_multi:($tix|map([.[]|select(.side=="yes" and .sg=="receiving")] | group_by(.ticker|split("-")[2]) | map(select(length > 1)) | length) | map(select(. > 0)) | length), players:($rec|map(.ticker|split("-")[2])|unique|length), top:($rec | group_by(.ticker|split("-")[2]) | map({u:(.[0].ticker|split("-")[2]), t:(map(.combo)|unique|length), miss_t:(map(select(.result=="miss"))|map(.combo)|unique|length)}) | sort_by(0 - .t) | .[0:5])}) | .[]'
```

**P14. Dec 27 shadow tagger (`d27_shadow_all.json` and the three `shadow_*_2026-12-27.jsonl` files)**

```
cat R/CLA-223_scripts/shadow_nfl07_upcoming.jsonl R/CLA-313_scripts/shadow_legs_2026-12-27.jsonl | jq -s -c 'def key: (split(" ") | map(select(test("^(Jr\\.?|Sr\\.?|II|III|IV|V)$") | not))) as $p | (($p[0][0:1] + ($p|last)) | ascii_upcase | gsub("[^A-Z]"; "")); def tags($l): [(if $l.m != 1 then "NO_TWIN" elif $l.fr.rk == 1 then "TREE_LEAD" elif $l.fr.rk == 2 then "TREE_SECOND" elif $l.fr.pos == "WR" then "TREE_THIRD_PLUS_WR" else "TREE_THIRD_PLUS_TE" end), (if $l.is_prot and $l.ask != null and $l.ask < 0.96 then "PROT_BELOW_96C" else empty end), (if ($l.is_prot|not) and $l.side == "yes" then "YES_PROP_NOT_PROT" else empty end)]; (map(select(.schema_version == "cla223.nfl07.v1" and .features.ts != null)) | group_by(.game_id+"|"+.team) | map(sort_by(0 - .features.ts) | to_entries | map(.value + {rk:(.key+1)})) | add | map({kt:.kalshi_teams, nm:.player_name, key:(.player_name|key), pos:.position, rk, ts:.features.ts, lead:.features.lead, tsmin:.features.ts_min, tr:.features.ts_trend, wg:.window_games})) as $F | (map(select(.schema == "cla313.leg.v1"))) as $ALL | ($ALL|map(.ticket)|unique|length) as $NT | ($ALL | map(select(.series|test("REC"))) | map(. as $l | ($l.unit|gsub("[0-9]";"")) as $u | ($F | map(select(.kt == $l.game_key[7:] and (.key as $k | ($u|endswith($k)) and ((($u|length) - ($k|length)) | . == 2 or . == 3))))) as $c | $l + {m:($c|length), fr:$c[0]})) as $J | {legs:($J | map({schema:"cla318.leg.v1", slate_date:"2026-12-27", ticket, ticker, side, series, is_prot, unit, tree, ask, player_name:.fr.nm, position:.fr.pos, tree_rank_asof:.fr.rk, ts8:.fr.ts, lead8:.fr.lead, ts_min8:.fr.tsmin, ts_trend:.fr.tr, window_games:.fr.wg, rank_source:"cla223_feed_roster_asof", tags:tags(.), rule_hits:(if (.m == 1 and .fr.rk >= 3 and .fr.pos == "WR") then ["T2_WR3_LAST_RESORT"] else [] end), p_shift:0, action:"NONE", stake_change_usd:0, promoted:false})), tickets:($J | group_by(.ticket) | map(. as $t | ($t|group_by(.tree)|map({tree:.[0].tree, players:(map(.unit)|unique|length), legs:length})) as $tr | ($t|map(select(.m == 1 and .fr.rk >= 3 and .fr.pos == "WR")|.unit)|unique|length) as $w3 | ($t|group_by(.unit)|map(select((map(.series)|unique|length) > 1))|length) as $sp | ($t|group_by(.unit+"|"+.series)|map(select(length > 1))|length) as $ne | ([(if ($tr|map(.players)|max) > 2 then "E1_TREE_CAP" else empty end), (if $w3 > 1 then "E4_WR3_CAP" else empty end), (if $ne > 0 then "V5_NESTED_RUNG" else empty end)]) as $viol | {schema:"cla318.ticket.v1", slate_date:"2026-12-27", ticket:$t[0].ticket, recv_legs:($t|length), recv_players:($t|map(.unit)|unique|length), trees:$tr, tree_max:($tr|map(.players)|max), wr3_players:$w3, same_player_pairs:$sp, nested_rungs:$ne, violations:$viol, audit_status:(if ($viol|length) > 0 then "WARN" else "PASS" end), action:"NONE", stake_change_usd:0})), slate:(($J|group_by(.unit)|map(((map(.ticket)|unique|length)/$NT) as $sh | {schema:"cla318.slate.v1", slate_date:"2026-12-27", kind:"player", key:.[0].unit, tickets:(map(.ticket)|unique|length), share:$sh, cap:0.5, over_cap:($sh > 0.5)})) + ($J|group_by(.tree)|map(((map(.ticket)|unique|length)/$NT) as $sh | {schema:"cla318.slate.v1", slate_date:"2026-12-27", kind:"tree", key:.[0].tree, tickets:(map(.ticket)|unique|length), share:$sh, cap:0.5, over_cap:($sh > 0.5)})))}' > S/d27_shadow_all.json
```

Split with `jq -c '.legs[]'`, `'.tickets[]'`, `'.slate[]'`. Dollar shares: `cat R/CLA-313_scripts/shadow_tickets_2026-12-27.jsonl S/shadow_tickets_2026-12-27.jsonl | jq -s`, build a `ticket → stake_usd` lookup from the `cla313.ticket.v1` rows and sum it over each tree's tickets.

The rule IDs written into these files (`T2_WR3_LAST_RESORT`, `E1_TREE_CAP`, `E4_WR3_CAP`, `V5_NESTED_RUNG`) are the report's FR-T2, FR-E1, FR-E4 and FR-V3.

**P15. Arithmetic**

`jq -n -c` with `pow`: six-leg and sixteen-leg products at the measured hit rates, the two-leg tree loss chance, the same-player pair ratios, and `0.88 × 0.12 / (0.03 / 3)²` for the forward-test sample size.

## Traps met in this run

- The first rank I built (`rk`) is a same-day rank: it ranks only teammates that have a row for the game being scored. It needs the inactive list and gave an effect three times the size of the strictly as-of rank (`rk8`). Use `rk8` for anything a builder must know days ahead.
- In a jq object, `{wk, y, p, pr}` reads `.pr` from the input row, not the variable `$pr`. The first walk-forward run died on that with "null and number cannot be divided". Write `pr:$pr`.
- `null < 0.10` is true in jq, so every flag cell is guarded with `.hasf` or `!= null`.
- With no double misses in a small cell the pair correlation reads negative by construction (the two 90% cells with 84 and 61 pairs). They are counts, not effects.
- `date` inside a parallel batch prints the batch start. The whole brief took about 25 minutes of wall clock.
- The Dec 27 rank comes from the CLA-223 feed, which ranks every rostered WR/TE with a window by his own last-8-game share. That is strictly as-of but is not identical to `rk8` (team's last 8 games). Running backs with receiving legs have no row there (`NO_TWIN`).
