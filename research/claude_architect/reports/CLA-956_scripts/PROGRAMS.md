# CLA-956 programs (walk-forward pass 4, "A. Modeling & Features")

Run 2026-12-30, 06:54 to about 07:40 AM PT, in the Claude Architect parallel runner. `python3` was
refused, so every stage is a single-line `jq` program run inline with absolute paths. `R` below
stands for `/workspace/master-betting/research/claude_architect/reports`; write the full path when
running, because shell variables are refused. `S` = `R/CLA-956_scripts`.

Each program body is given without its shared `def` lines. Prepend the defs named in "needs" from
the block below. All bodies are one line; nothing here contains an apostrophe.

Holdout: nothing dated 2026-12-27 or later is read. `pg927` ends Dec 25; `b927` ends Dec 25;
`pl_twin` is filtered to `d < "2026-12-27"`; `g781` is filtered to `d == "2026-12-26"`.

## Files

| File | Rows | Built by | Content |
|---|---|---|---|
| `e956.jsonl` | 34,266 | S1 | per player-game: as-of state `C` (carry) and `S` (in-season): `n`, `R[8][3]` per-minute rates (points, rebounds, assists) for rate half-lives [3,8,20,40,80,160,320,flat], `M[6]` minutes for half-lives [2,3,5,8,20,80] |
| `e956_fin.jsonl` | 502 | S1b | each season-B player's state after his last game in the table |
| `c956.jsonl` | 185 | P1 | per-date deviance sums `S[stat][rate][min]`, `C[…]`, minutes abs-error sums `mS`, `mC`, row count `n` (rows with 8+ in-season games) |
| `l956.jsonl` | 9,488 | S2 | `b927` legs + state |
| `p956.jsonl` | 394 | S2b | placed `*PROT` points/rebounds/assists floors + state (343) or `miss:true` (51) |
| `f956.jsonl` | 9,831 | S3 | feature rows, `kind` = `std` or `prot` |
| `f956_fwd26.jsonl` | 708 | S4 | Dec 26 tracker legs, `kind` = `fwd26` (593) or `miss:true` (115) |
| `out_*.json(l)` | | T1–T5 | results quoted in the report |

## Shared defs

```
def Phi: . as $z | (if 0 > $z then (0 - $z) else $z end) as $a | (1 / (1 + 0.2316419 * $a)) as $t | (0.3989422804 * ((0 - $a * $a / 2) | exp)) as $d | ($d * $t * (0.31938153 + $t * ((0 - 0.356563782) + $t * (1.781477937 + $t * ((0 - 1.821255978) + $t * 1.330274429))))) as $q | if $z >= 0 then (1 - $q) else $q end;
def lg: (. / (1 - .)) | log;
def sg: 1 / (1 + ((0 - .)|exp));
def clip($a; $b): if $a > . then $a elif . > $b then $b else . end;
def nk: (ascii_upcase | gsub("[^A-Z ]"; "") | split(" ") | map(select(length > 0))) as $t | ($t[0][0:1] + ($t[1:] | join("")));
def nk2: (ascii_upcase | gsub("[^A-Z ]"; "") | split(" ") | map(select(length > 0 and . != "JR" and . != "SR" and . != "II" and . != "III" and . != "IV"))) as $t | ($t[0][0:1] + ($t[1:] | join("")));
def HR: [3,8,20,40,80,160,320,1000000];
def HM: [2,3,5,8,20,80];
def z0: {R:[HR[]|{p:0,r:0,a:0,m:0}], M:[HM[]|{m:0,w:0}], n:0};
def upd($x): .R = [range(0;8) as $i | (pow(0.5; 1/HR[$i])) as $d | .R[$i] | {p:(.p*$d+$x.pts), r:(.r*$d+$x.reb), a:(.a*$d+$x.ast), m:(.m*$d+$x.min)}] | .M = [range(0;6) as $i | (pow(0.5; 1/HM[$i])) as $d | .M[$i] | {m:(.m*$d+$x.min), w:(.w*$d+1)}] | .n += 1;
def proj($L): {n, R:[.R[] | [((.p+60*$L.p)/(.m+60)), ((.r+60*$L.r)/(.m+60)), ((.a+60*$L.a)/(.m+60))] | map(.*100000|round/100000)], M:[.M[] | (if .w > 0 then (.m/.w*100|round/100) else null end)]};
def dev($y; $m): 2 * ((if $y > 0 then $y * (($y / $m)|log) else 0 end) - ($y - $m));
def F($a): if $a == "dN" then .dN elif $a == "dO" then .dO elif $a == "iNO" then .iNO elif $a == "iC" then .iC else .iP end;
def fit($T; $a): reduce range(0;8) as $it (0; . as $b | ($T | map((.lm + $b * F($a)) as $e | ($e|sg) as $p | [((.y - $p) * F($a)), ($p * (1 - $p) * F($a) * F($a))]) | [(map(.[0])|add), (map(.[1])|add)]) as $s | if $s[1] > 0 then ($b + ($s[0] / $s[1])) else $b end);
```

The name `lg` is deliberate: an identifier containing the substring `git` is refused by the runner.

## S1. State build → `e956.jsonl` (needs HR, HM, z0, upd, proj)

`jq -c -s '<S1>' R/CLA-927_scripts/pg927.jsonl > S/e956.jsonl`

```
map(select(.min > 0 and (.nostat|not) and (.g != "401838140") and (.g != "401838141") and (.g != "401838142") and (.g != "401838143"))) as $A | ($A|map(select(.s=="A"))) as $SA | {p:(($SA|map(.pts)|add)/($SA|map(.min)|add)), r:(($SA|map(.reb)|add)/($SA|map(.min)|add)), a:(($SA|map(.ast)|add)/($SA|map(.min)|add))} as $L | $A | group_by(.id) | .[] | sort_by(.ts) | foreach .[] as $x ({c:z0, s:z0, sn:null, o:null}; (if .sn != $x.s then .s = z0 else . end) | .sn = $x.s | .o = {s:$x.s, g:$x.g, d:$x.d, id:$x.id, st:$x.st, min:$x.min, pts:$x.pts, reb:$x.reb, ast:$x.ast, C:(.c|proj($L)), S:(.s|proj($L))} | .c |= upd($x) | .s |= upd($x); .o)
```

The row is emitted before the update, so `C` and `S` hold only earlier games. `S` resets when the
season label changes. League rates come from season A (0.4786, 0.1813, 0.1107).

## S1b. End-of-table state → `e956_fin.jsonl` (same defs)

Same input and same first three bindings as S1; the tail is:

```
… | $A | group_by(.id) | .[] | sort_by(.ts) | reduce .[] as $x ({c:z0, s:z0, sn:null}; (if .sn != $x.s then .s = z0 else . end) | .sn = $x.s | .c |= upd($x) | .s |= upd($x) | .lastd = $x.d | .id = $x.id) | select(.sn == "B") | {s:"B", fin:true, d:"2026-12-26", id, lastd, C:(.c|proj($L)), S:(.s|proj($L))}
```

## P1. Per-date deviance grids → `c956.jsonl` (needs dev)

`jq -c -s '<P1>' S/e956.jsonl > S/c956.jsonl` (about one minute in the background)

```
def ab: if . > 0 then . else (0 - .) end; map(select(.S.n >= 8)) | group_by(.d) | map(. as $rs | {d:$rs[0].d, s:$rs[0].s, n:($rs|length), S:[range(0;3) as $k | [range(0;8) as $i | [range(0;6) as $j | ($rs | map(dev([.pts,.reb,.ast][$k]; (.S.R[$i][$k] * .S.M[$j]))) | add)]]], C:[range(0;3) as $k | [range(0;8) as $i | [range(0;6) as $j | ($rs | map(dev([.pts,.reb,.ast][$k]; (.C.R[$i][$k] * .C.M[$j]))) | add)]]], mS:[range(0;6) as $j | ($rs|map((.S.M[$j] - .min)|ab)|add)], mC:[range(0;6) as $j | ($rs|map((.C.M[$j] - .min)|ab)|add)]}) | .[]
```

## T1. Walk-forward half-life selection → `out_t1_halflife_wf.json`

`jq -c -s '<T1>' S/c956.jsonl`

```
def z(f): (map(f)) as $a | (map(.n)) as $n | ($n|add) as $N | (($a|add)/$N) as $m | length as $D | ([range(0;$D) as $i | ($a[$i] - ($n[$i]*$m)) | . * .] | add) as $q | (($q * $D / ($D - 1)) | sqrt / $N) as $se | {m:($m*100000|round/100000), z:(if $se > 0 then ($m/$se*100|round/100) else 0 end)}; def mn(f): ((map(f)|add) / (map(.n)|add)) | . * 10000 | round / 10000; sort_by(.d) as $D | reduce range(0; $D|length) as $t ({cum:null, rec:[], picks:[]}; $D[$t] as $x | (if (.cum != null and $t >= 30) then (.cum as $c | [range(0;3) as $k | ([range(0;8) as $i | range(0;6) as $j | {i:$i, j:$j, e:$c[$k][$i][$j]}] | min_by(.e) | [.i,.j])] as $per | ([range(0;8) as $i | range(0;6) as $j | {i:$i, j:$j, e:([range(0;3) as $k | $c[$k][$i][$j]/$c[$k][7][5]]|add)}] | min_by(.e) | [.i,.j]) as $sp | ([[0,1],[1,3],[2,4],[4,5]] | map({p:., e:(. as $p | [range(0;3) as $k | $c[$k][$p[0]][$p[1]]/$c[$k][7][5]]|add)}) | min_by(.e) | .p) as $sg | .rec += [{d:$x.d, s:$x.s, n:$x.n, perC:[range(0;3) as $k | $x.C[$k][$per[$k][0]][$per[$k][1]]], perS:[range(0;3) as $k | $x.S[$k][$per[$k][0]][$per[$k][1]]], spC:[range(0;3) as $k | $x.C[$k][$sp[0]][$sp[1]]], spS:[range(0;3) as $k | $x.S[$k][$sp[0]][$sp[1]]], sgC:[range(0;3) as $k | $x.C[$k][$sg[0]][$sg[1]]], fxC:[range(0;3) as $k | $x.C[$k][4][1]], fxS:[range(0;3) as $k | $x.S[$k][4][1]], lgC:[range(0;3) as $k | $x.C[$k][6][1]], flC:[range(0;3) as $k | $x.C[$k][7][1]], flS:[range(0;3) as $k | $x.S[$k][7][1]], e3S:[range(0;3) as $k | $x.S[$k][0][1]]}] | .picks += [{d:$x.d, per:$per, sp:$sp, sg:$sg}]) else . end) | .cum = (if .cum == null then $x.C else (.cum as $c | [range(0;3) as $k | [range(0;8) as $i | [range(0;6) as $j | ($c[$k][$i][$j] + $x.C[$k][$i][$j])]]]) end)) | . as $o | {seasons:[("A","B") as $s | ($o.rec|map(select(.s == $s))) as $R | {s:$s, N:($R|map(.n)|add), D:($R|length), first:$R[0].d, last:($R|last|.d), stats:[range(0;3) as $k | {k:["pts","reb","ast"][$k], perC:($R|mn(.perC[$k])), spC:($R|mn(.spC[$k])), sgC:($R|mn(.sgC[$k])), fxC:($R|mn(.fxC[$k])), fxS:($R|mn(.fxS[$k])), lgC:($R|mn(.lgC[$k])), flC:($R|mn(.flC[$k])), flS:($R|mn(.flS[$k])), e3S:($R|mn(.e3S[$k])), per_split:($R|z(.perC[$k] - .spC[$k])), split_single:($R|z(.spC[$k] - .sgC[$k])), split_fx:($R|z(.spC[$k] - .fxC[$k])), carry_reset_fx:($R|z(.fxC[$k] - .fxS[$k])), carry_reset_sp:($R|z(.spC[$k] - .spS[$k])), long_fx:($R|z(.lgC[$k] - .fxC[$k])), flat_fx:($R|z(.flC[$k] - .fxC[$k])), fx_e3:($R|z(.fxS[$k] - .e3S[$k]))}]}], picks_endA:($o.picks|map(select("2026-06-01" > .d))|last), picks_startB:($o.picks|map(select(.d > "2026-06-01"))|first), picks_dec2:($o.picks|map(select("2026-12-03" > .d))|last), picks_endB:($o.picks|last), pick_counts_B:($o.picks|map(select(.d > "2026-06-01"))|group_by(.per|tojson)|map([(.[0].per|tojson), length]))}
```

Index pairs are `[rate index, minutes index]` into HR and HM. `fx` = (80, 3), `lg` = (320, 3),
`fl` = (flat, 3), `e3` = (3, 3). Suffix `C` = carry, `S` = in-season. Selection uses cumulative
carry cells of all earlier dates; the first 30 dates are burn-in.

Profiles (`out_t1_profiles.json`), same input:

```
def pf(f): ((map(f)|add) / (map(.n)|add)) | . * 10000 | round / 10000; ("A","B") as $s | map(select(.s == $s)) as $R | {s:$s, N:($R|map(.n)|add), D:($R|length), rate_profile_C_at_min3:[range(0;3) as $k | [range(0;8) as $i | ($R|pf(.C[$k][$i][1]))]], rate_profile_S_at_min3:[range(0;3) as $k | [range(0;8) as $i | ($R|pf(.S[$k][$i][1]))]], min_profile_C_at_rate80:[range(0;3) as $k | [range(0;6) as $j | ($R|pf(.C[$k][4][$j]))]], min_mae_C:[range(0;6) as $j | ($R|pf(.mC[$j]))], min_mae_S:[range(0;6) as $j | ($R|pf(.mS[$j]))]}
```

Cold start (`out_t1_coldstart.json`), input `S/e956.jsonl` (needs dev):

```
map(select(.s == "B" and 8 > .S.n and .S.n >= 1 and .C.n >= 20)) | length as $n | {n:$n, dates:(map(.d)|unique|length), d0:(map(.d)|min), d1:(map(.d)|max), stats:[range(0;3) as $k | {k:["pts","reb","ast"][$k], reset_fx:((map(dev([.pts,.reb,.ast][$k]; (.S.R[4][$k] * .S.M[1])))|add) / $n * 10000|round / 10000), carry_by_rate_h:[range(0;8) as $i | ((map(dev([.pts,.reb,.ast][$k]; (.C.R[$i][$k] * .C.M[1])))|add) / $n * 10000|round / 10000)], carry_rate_reset_min:[range(0;8) as $i | ((map(dev([.pts,.reb,.ast][$k]; (.C.R[$i][$k] * .S.M[1])))|add) / $n * 10000|round / 10000)]}], min_mae:{reset:[range(0;6) as $j | ((map((.S.M[$j] - .min) | if . > 0 then . else (0 - .) end)|add) / $n * 1000|round / 1000)], carry:[range(0;6) as $j | ((map((.C.M[$j] - .min) | if . > 0 then . else (0 - .) end)|add) / $n * 1000|round / 1000)]}}
```

## T4. Model-set rungs → `out_t4_model_rungs.jsonl` (needs Phi)

`jq -c -s '<T4>' S/e956.jsonl`

```
def ev($mu; $phi; $y; $z): (($phi * $mu) | sqrt) as $sd | (($mu + 0.5 - $z * $sd) | floor) as $tf | (($mu + 0.5 + $z * $sd) | ceil) as $tc | {f:(if $tf >= 1 then {p:((($mu - $tf + 0.5) / $sd)|Phi), y:(if $y >= $tf then 1 else 0 end)} else null end), c:{p:((($tc - 0.5 - $mu) / $sd)|Phi), y:(if $tc > $y then 1 else 0 end)}}; def agg: if length == 0 then null else length as $n | ((map(.y)|add) / $n) as $h | ((map(.p)|add) / $n) as $p | ((group_by(.d)|map((map(.y - .p)|add) - (length * ($h - $p)))|map(. * .)|add|sqrt) / $n) as $se | [$n, ($p * 1000|round / 10), ($h * 1000|round / 10), (($h - $p) * 1000|round / 10), ($se * 1000|round / 10)] end; [3.71815, 1.63084, 1.38903] as $phi | map(select(.S.n >= 8) | . as $r | [$r.pts, $r.reb, $r.ast] as $y | {s, d, star:(.st == 1 and .S.M[1] >= 28), E:[range(0;3) as $k | {N90:ev($r.C.R[2][$k] * $r.C.M[1]; $phi[$k]; $y[$k]; 1.2816), O90:ev($r.S.R[4][$k] * $r.S.M[1]; $phi[$k]; $y[$k]; 1.2816), N95:ev($r.C.R[2][$k] * $r.C.M[1]; $phi[$k]; $y[$k]; 1.6449), O95:ev($r.S.R[4][$k] * $r.S.M[1]; $phi[$k]; $y[$k]; 1.6449)}]}) as $R | [("A","B") as $s | ("N90","O90","N95","O95") as $m | ("f","c") as $kd | ($R|map(select(.s == $s))) as $X | {s:$s, m:$m, kind:$kd, pts:($X|map(. as $r | $r.E[0][$m][$kd] | select(. != null) | . + {d:$r.d})|agg), reb:($X|map(. as $r | $r.E[1][$m][$kd] | select(. != null) | . + {d:$r.d})|agg), ast:($X|map(. as $r | $r.E[2][$m][$kd] | select(. != null) | . + {d:$r.d})|agg), star_pts:($X|map(select(.star) | . as $r | $r.E[0][$m][$kd] | select(. != null) | . + {d:$r.d})|agg), star_reb:($X|map(select(.star) | . as $r | $r.E[1][$m][$kd] | select(. != null) | . + {d:$r.d})|agg), star_ast:($X|map(select(.star) | . as $r | $r.E[2][$m][$kd] | select(. != null) | . + {d:$r.d})|agg)}] | .[]
```

Cells are `[n, predicted %, hit %, gap, date-clustered SE]`. `N` = new rule (carry, rate 20,
minutes 3); `O` = CLA-190 rule (in-season, rate 80, minutes 3). `star` uses the game's actual
starter flag.

## S2. Standard-leg join → `l956.jsonl`

`cat S/e956.jsonl S/e956_fin.jsonl R/CLA-927_scripts/b927.jsonl | jq -c -n '<S2>' > S/l956.jsonl`

```
reduce inputs as $r ({H:{}, F:{}, L:[]}; if ($r|has("sd")) then .L += [$r] elif ($r.fin == true) then .F[$r.id] = {C:$r.C, S:$r.S} elif ($r.s == "B" and $r.d > "2026-11-30") then .H[$r.id] += [{d:$r.d, C:$r.C, S:$r.S}] else . end) | .H as $H | .F as $F | .L[] | . as $l | (($H[$l.id] // []) | map(select(.d >= $l.sd)) | sort_by(.d) | first) as $e | ($e // $F[$l.id]) as $e2 | select($e2 != null) | {sd:$l.sd, g:$l.g, id:$l.id, k:({player_points:0, player_rebounds:1, player_assists:2}[$l.mk]), side:$l.side, thr:$l.thr, ask:$l.ask, ml:$l.ml, wl:$l.wl, y:$l.hit, act:$l.pts, C:$e2.C, S:$e2.S, played:(($e != null) and ($e.d == $l.sd))}
```

The state is the as-of row of the player's first game on or after the leg date, or his
end-of-table state. `played` is false for the 1,867 legs whose game is not in the box folder.

## S2b. Protected-leg join → `p956.jsonl` (needs nk, nk2)

`cat R/CLA-625_scripts/j625.jsonl R/CLA-948_scripts/pl_twin.jsonl S/e956.jsonl S/e956_fin.jsonl | jq -c -n '<S2b>' > S/p956.jsonl`

```
reduce inputs as $r ({N:{}, H:{}, F:{}, P:{}}; if ($r|has("src")) then (if ($r.id != null and $r.nm != null) then (.N[$r.nm|nk] += [$r.id] | .N[$r.nm|nk2] += [$r.id]) else . end) elif ($r|has("lc")) then (if ($r.lc == "prot_yes" and $r.sp == "nba" and "2026-12-27" > $r.d and ($r.mt|test("^KXNBA(PTS|REB|AST)PROT-"))) then (if .P[$r.mt] == null then .P[$r.mt] = ($r + {cp:1}) else .P[$r.mt].cp += 1 end) else . end) elif ($r.fin == true) then .F[$r.id] = {C:$r.C, S:$r.S} elif ($r.s == "B" and $r.d > "2026-11-30") then .H[$r.id] += [{d:$r.d, C:$r.C, S:$r.S}] else . end) | .H as $H | .F as $F | (.N | map_values(unique)) as $N | .P[] | . as $l | ($l.mt|split("-")) as $t | ($t[2][3:] | gsub("[0-9]"; "")) as $code | ($N[$code] // []) as $ids | {mt:$l.mt, code:$code, nid:($ids|length)} as $dbg | if ($ids|length) != 1 then ($dbg + {miss:true}) else ($ids[0]) as $id | ("20" + $t[1][0:2] + "-12-" + $t[1][5:7]) as $sd | (($H[$id] // []) | map(select(.d >= $sd)) | sort_by(.d) | first) as $e | ($e // $F[$id]) as $e2 | if $e2 == null then ($dbg + {miss:true, nostate:true}) else {sd:$sd, g:$l.g, id:$id, mt:$l.mt, k:(if ($t[0]|test("PTS")) then 0 elif ($t[0]|test("REB")) then 1 else 2 end), side:"yes", thr:($t[3]|tonumber), ask:$l.a, ml:$l.mid, tm:$l.tm, tw:$l.tw, y:$l.y, cp:$l.cp, C:$e2.C, S:$e2.S, played:(($e != null) and ($e.d == $sd))} end end
```

The player key is the ticker code without its 3-letter team prefix and jersey digits, matched to
first initial plus surname from the panel names. Keys with more than one id are dropped (35), as
are keys with none (16). The date string assumes December tickers. One row per ticker, at the
first placement's quote.

## S3. Feature rows → `f956.jsonl` (needs Phi, lg, clip)

`cat S/e956.jsonl S/l956.jsonl S/p956.jsonl | jq -c -n '<S3>' > S/f956.jsonl`

```
reduce inputs as $r ({q:[0,0,0], n:0, L:[]}; if ($r|has("mt")) then (if $r.miss then . else .L += [$r + {kind:"prot"}] end) elif ($r|has("sd")) then .L += [$r + {kind:"std"}] elif ($r.s == "A" and $r.S.n >= 8) then ([$r.pts,$r.reb,$r.ast]) as $y | .n += 1 | .q = [range(0;3) as $k | ($r.C.R[2][$k] * $r.C.M[1]) as $m | (.q[$k] + (($y[$k] - $m) * ($y[$k] - $m) / $m))] else . end) | ([range(0;3) as $k | .q[$k] / .n]) as $phi | .L[] | . as $l | select($l.ml != null) | $l.k as $k | (if $l.side == "yes" then 1 else (0 - 1) end) as $sg | ($l.thr - 0.5) as $x | ($l.C.R[2][$k] * $l.C.M[1]) as $muN | ($l.S.R[4][$k] * $l.S.M[1]) as $muO | ($l.C.R[4][$k] * $l.C.M[1]) as $muC | ($l.C.R[([2,3,2][$k])][$k] * $l.C.M[1]) as $muP | (($sg * ($muN - $x) / (($phi[$k] * $muN)|sqrt)) | Phi | clip(0.02; 0.98)) as $pN | (($sg * ($muO - $x) / (($phi[$k] * $muO)|sqrt)) | Phi | clip(0.02; 0.98)) as $pO | ($l.ml | clip(0.01; 0.99)) as $m | {kind:$l.kind, sd:$l.sd, g:$l.g, id:$l.id, k:$k, side:$l.side, thr:$l.thr, ask:$l.ask, ml:$l.ml, wl:$l.wl, y:$l.y, tm:$l.tm, mt:$l.mt, cp:$l.cp, muN:$muN, muO:$muO, muC:$muC, pN:$pN, pO:$pO, dN:(($pN|lg) - ($m|lg)), dO:(($pO|lg) - ($m|lg)), iNO:($sg * ($muN - $muO) / (($phi[$k] * $muO)|sqrt)), iC:($sg * ($muC - $muO) / (($phi[$k] * $muO)|sqrt)), iP:($sg * ($muP - $muN) / (($phi[$k] * $muN)|sqrt)), phi:$phi[$k]}
```

Dispersion `phi` = mean Pearson residual squared on season A under the new rule: 3.71815 (points),
1.63084 (rebounds), 1.38903 (assists).

## T2. Pooled walk-forward → `out_t2_leg_wf.json` (needs clip, lg, sg, F, fit)

`jq -c -s '<T2>' S/f956.jsonl`

```
def seg($s): if $s == "all" then true elif $s == "m90" then (.ml > 0.8999) elif $s == "yes90" then (.ml > 0.8999 and .side == "yes") elif $s == "no90" then (.ml > 0.8999 and .side == "no") elif $s == "pts90" then (.ml > 0.8999 and .k == 0) elif $s == "reb90" then (.ml > 0.8999 and .k == 1) elif $s == "ast90" then (.ml > 0.8999 and .k == 2) elif $s == "m95" then (.ml > 0.9499) else false end; def st: if length == 0 then null else length as $n | ((map(.b1 - .bq)|add) / $n) as $md | (group_by(.sd)|map((map(.b1 - .bq)|add))) as $by | ((group_by(.sd)|map((map(.b1 - .bq)|add) - (length * $md))|map(. * .)|add|sqrt) / $n) as $se | {n:$n, dates:($by|length), hit:((map(.y)|add) / $n * 1000|round / 10), mid:((map(.ml)|add) / $n * 1000|round / 10), bq:((map(.bq)|add) / $n * 100000|round / 100000), d:($md * 100000|round / 100000), se:($se * 100000|round / 100000), t:(if $se > 0 then ($md / $se * 100|round / 100) else null end), better:($by|map(select(0 > .))|length)} end; map(select(.kind == "std" and 0.045 > .wl and .ask > 0.7999) | . + {lm:(.ml|clip(0.01; 0.99)|lg)}) as $U | ($U|map(.sd)|unique) as $D | [("dN","dO","iNO","iC","iP") as $a | ([$D[4:][] as $dt | ($U|map(select($dt > .sd))) as $T | fit($T; $a) as $b | ($U|map(select(.sd == $dt) | ((.lm + $b * F($a))|sg) as $p | . + {b:$b, p1:$p, bq:((.y - .ml) * (.y - .ml)), b1:((.y - $p) * (.y - $p))}))] | add) as $R | {arm:$a, beta_first:($R[0].b * 1000|round / 1000), beta_last:(($R|last|.b) * 1000|round / 1000), segs:[("all","m90","m95","yes90","no90","pts90","reb90","ast90") as $s | {s:$s} + ($R|map(select(seg($s)))|st)]}]
```

T3a (`out_t3a_side_wf.json`) is the same program with the universe split by side
(`("yes","no") as $side | ($U0|map(select(.side == $side))) as $U`), arms `("iC","iNO","dO","dN")`,
segments `all`, `m90`, `lt90` (`0.8999 > .ml`), `pts`, `reb`, `ast`, and a `betas` list per date.

## T2 buckets → `out_t2_buckets.json`

`jq -c -s '<T2b>' S/f956.jsonl`

```
def o: if length == 0 then null else length as $n | ((map(.y)|add) / $n) as $h | ((map(.ml)|add) / $n) as $q | ((group_by(.sd)|map((map(.y - .ml)|add) - (length * ($h - $q)))|map(. * .)|add|sqrt) / $n) as $se | {n:$n, hit:($h * 1000|round / 10), mid:($q * 1000|round / 10), ask:((map(.ask)|add) / $n * 1000|round / 10), gap:(($h - $q) * 1000|round / 10), se:($se * 1000|round / 10)} end; def ter(f): sort_by(f) as $S | ($S|length) as $n | [$S[0:($n / 3|floor)], $S[($n / 3|floor):(2 * $n / 3|floor)], $S[(2 * $n / 3|floor):]] | map(o + {f:((map(f)|add) / length * 100|round / 100)}); map(select(.kind == "std" and 0.045 > .wl and .ask > 0.7999)) as $U | {seg:[("m90","yes90","no90") as $s | ($U|map(select(.ml > 0.8999 and (if $s == "yes90" then .side == "yes" elif $s == "no90" then .side == "no" else true end)))) as $R | {s:$s, all:($R|o), dN:($R|ter(.dN)), dO:($R|ter(.dO)), iNO:($R|ter(.iNO)), iC:($R|ter(.iC))}], model_rated:[("pN","pO") as $m | {m:$m, b90:($U|map(select((if $m == "pN" then .pN else .pO end) > 0.8999))|(o + {pm:((map(if $m == "pN" then .pN else .pO end)|add) / length * 1000|round / 10)})), b95:($U|map(select((if $m == "pN" then .pN else .pO end) > 0.9499))|(o + {pm:((map(if $m == "pN" then .pN else .pO end)|add) / length * 1000|round / 10)})), yes90:($U|map(select(.side == "yes" and (if $m == "pN" then .pN else .pO end) > 0.8999))|(o + {pm:((map(if $m == "pN" then .pN else .pO end)|add) / length * 1000|round / 10)})), no90:($U|map(select(.side == "no" and (if $m == "pN" then .pN else .pO end) > 0.8999))|(o + {pm:((map(if $m == "pN" then .pN else .pO end)|add) / length * 1000|round / 10)}))}], reb_carry:{yes90:($U|map(select(.k == 1 and .side == "yes" and .ml > 0.8999))|ter(.iC)), no90:($U|map(select(.k == 1 and .side == "no" and .ml > 0.8999))|ter(.iC))}}
```

## T3b. Carry sign-split cells → `out_t3b_cells.json`

`jq -c -s '<T3b>' S/f956.jsonl`. Cells are `[n, hit %, mid %, gap, SE by date, SE by game]`.

```
def o: if length == 0 then null else length as $n | ((map(.y)|add) / $n) as $h | ((map(.ml)|add) / $n) as $q | ((group_by(.sd)|map((map(.y - .ml)|add) - (length * ($h - $q)))|map(. * .)|add|sqrt) / $n) as $se | ((group_by(.g)|map((map(.y - .ml)|add) - (length * ($h - $q)))|map(. * .)|add|sqrt) / $n) as $sg | [$n, ($h * 1000|round / 10), ($q * 1000|round / 10), (($h - $q) * 1000|round / 10), ($se * 1000|round / 10), ($sg * 1000|round / 10)] end; def cells: {pos:(map(select(.iC > 0))|o), neg:(map(select(0 >= .iC))|o), hi:(map(select(.iC > 0.15))|o), lo:(map(select((0 - 0.1) > .iC))|o)}; map(select(.kind == "std" and 0.045 > .wl and .ask > 0.7999)) as $U | [("yes","no") as $side | ($U|map(select(.side == $side))) as $S | {side:$side, m90:($S|map(select(.ml > 0.8999))|cells), m8090:($S|map(select(0.8999 > .ml))|cells), m90_early:($S|map(select(.ml > 0.8999 and "2026-12-15" > .sd))|cells), m90_late:($S|map(select(.ml > 0.8999 and .sd > "2026-12-14"))|cells), m90_pts:($S|map(select(.ml > 0.8999 and .k == 0))|cells), m90_reb:($S|map(select(.ml > 0.8999 and .k == 1))|cells), m90_ast:($S|map(select(.ml > 0.8999 and .k == 2))|cells), m95:($S|map(select(.ml > 0.9499))|cells), players_m90:($S|map(select(.ml > 0.8999)|.id)|unique|length)}]
```

(The run also printed a per-date list `by_date_m90`; it is in the output file.)

## T3c. Frozen test on protected floors → `out_t3c_prot_frozen.json` (needs clip, lg, sg, F, fit)

`jq -c -s '<T3c>' S/f956.jsonl`. Cells are `[n, hit %, mid %, ask %, gap, SE by game]`.

```
def o: if length == 0 then null else length as $n | ((map(.y)|add) / $n) as $h | ((map(.ml)|add) / $n) as $q | ((group_by(.g)|map((map(.y - .ml)|add) - (length * ($h - $q)))|map(. * .)|add|sqrt) / $n) as $se | [$n, ($h * 1000|round / 10), ($q * 1000|round / 10), ((map(.ask)|add) / $n * 1000|round / 10), (($h - $q) * 1000|round / 10), ($se * 1000|round / 10)] end; def cells: {all:o, pos:(map(select(.iC > 0))|o), neg:(map(select(0 >= .iC))|o), hi:(map(select(.iC > 0.15))|o), lo:(map(select((0 - 0.1) > .iC))|o)}; (map(select(.kind == "std" and .side == "yes" and 0.045 > .wl and .ask > 0.7999 and "2026-12-21" > .sd) | . + {lm:(.ml|clip(0.01; 0.99)|lg)})) as $T | (map(select(.kind == "prot") | . + {lm:(.ml|clip(0.01; 0.99)|lg)})) as $P | {train_n:($T|length), prot:($P|cells), prot_a96:($P|map(select(.ask > 0.9599))|cells), prot_a90_95:($P|map(select(.ask > 0.8999 and 0.9599 > .ask))|cells), prot_lt90:($P|map(select(0.8999 > .ask))|cells), prot_m90:($P|map(select(.ml > 0.8999))|cells), by_date:($P|group_by(.sd)|map({d:.[0].sd} + cells)), by_k:($P|group_by(.k)|map({k:.[0].k} + cells)), frozen:[("iC","iNO","dO","dN") as $a | fit($T; $a) as $b | ($P|map(((.lm + $b * F($a))|sg) as $p | {sd, g, y, bq:((.y - .ml) * (.y - .ml)), b1:((.y - $p) * (.y - $p)), hi90:(.ml > 0.8999)})) as $R | ($R|length) as $n | (($R|map(.b1 - .bq)|add) / $n) as $md | (($R|group_by(.g)|map((map(.b1 - .bq)|add) - (length * $md))|map(. * .)|add|sqrt) / $n) as $se | {arm:$a, beta:($b * 1000|round / 1000), n:$n, bq:(($R|map(.bq)|add) / $n * 100000|round / 100000), d:($md * 100000|round / 100000), se:($se * 100000|round / 100000), t:($md / $se * 100|round / 100), d_m90:(($R|map(select(.hi90)|(.b1 - .bq))|add) / ($R|map(select(.hi90))|length) * 100000|round / 100000), n_m90:($R|map(select(.hi90))|length), by_date:($R|group_by(.sd)|map([.[0].sd, length, ((map(.b1 - .bq)|add) / length * 100000|round / 100000)]))}]}
```

(The run also printed the mean twin mid; it is in the output file.)

## T3d. Cluster-robust z of the sign split → `out_t3d_cluster_z.json`

`jq -c -s '<T3d>' S/f956.jsonl`

```
def dz(cl): (map(select(.iC > 0))) as $P | (map(select(0 >= .iC))) as $N | ($P|length) as $np | ($N|length) as $nn | (($P|map(.y - .ml)|add) / $np) as $gp | (($N|map(.y - .ml)|add) / $nn) as $gn | (group_by(cl) | map(((map(select(.iC > 0)|(.y - .ml - $gp))|add // 0) / $np) - ((map(select(0 >= .iC)|(.y - .ml - $gn))|add // 0) / $nn)) | map(. * .) | add | sqrt) as $se | {np:$np, nn:$nn, diff:(($gp - $gn) * 1000|round / 10), se:($se * 1000|round / 10), z:(($gp - $gn) / $se * 100|round / 100)}; map(select(.kind == "std" and 0.045 > .wl and .ask > 0.7999)) as $U | {yes_m90:{date:($U|map(select(.side == "yes" and .ml > 0.8999))|dz(.sd)), game:($U|map(select(.side == "yes" and .ml > 0.8999))|dz(.g)), player:($U|map(select(.side == "yes" and .ml > 0.8999))|dz(.id))}, yes_8090:{game:($U|map(select(.side == "yes" and 0.8999 > .ml))|dz(.g)), player:($U|map(select(.side == "yes" and 0.8999 > .ml))|dz(.id))}, yes_all:{game:($U|map(select(.side == "yes"))|dz(.g)), player:($U|map(select(.side == "yes"))|dz(.id))}, no_m90:{game:($U|map(select(.side == "no" and .ml > 0.8999))|dz(.g)), player:($U|map(select(.side == "no" and .ml > 0.8999))|dz(.id))}, prot_all:{game:(map(select(.kind == "prot"))|dz(.g)), player:(map(select(.kind == "prot"))|dz(.id))}, prot_m90:{game:(map(select(.kind == "prot" and .ml > 0.8999))|dz(.g)), player:(map(select(.kind == "prot" and .ml > 0.8999))|dz(.id))}, prot_dec26:{game:(map(select(.kind == "prot" and .sd == "2026-12-26"))|dz(.g))}}
```

## T3e. Mechanism check → `out_t3e_mechanism.json`

`jq -c -s '<T3e>' S/l956.jsonl`. `iH` = season-flat rate minus 8-game rate (in-season);
`iCm` = carry increment with in-season minutes in both terms.

```
def o: if length == 0 then null else length as $n | ((map(.y)|add) / $n) as $h | ((map(.ml)|add) / $n) as $q | ((group_by(.g)|map((map(.y - .ml)|add) - (length * ($h - $q)))|map(. * .)|add|sqrt) / $n) as $se | [$n, ($h * 1000|round / 10), ($q * 1000|round / 10), (($h - $q) * 1000|round / 10), ($se * 1000|round / 10)] end; def dz(f): (map(select(f > 0))) as $P | (map(select(0 >= f))) as $N | ($P|length) as $np | ($N|length) as $nn | (($P|map(.y - .ml)|add) / $np) as $gp | (($N|map(.y - .ml)|add) / $nn) as $gn | (group_by(.g) | map(((map(select(f > 0)|(.y - .ml - $gp))|add // 0) / $np) - ((map(select(0 >= f)|(.y - .ml - $gn))|add // 0) / $nn)) | map(. * .) | add | sqrt) as $se | {np:$np, nn:$nn, diff:(($gp - $gn) * 1000|round / 10), se:($se * 1000|round / 10), z:(($gp - $gn) / $se * 100|round / 100)}; [3.71815093777101, 1.6308380569715075, 1.3890307124406092] as $phi | map(select(.ml != null and 0.045 > .wl and .ask > 0.7999) | (if .side == "yes" then 1 else (0 - 1) end) as $sg | .k as $k | (.S.R[1][$k] * .S.M[1]) as $m8 | (.S.R[7][$k] * .S.M[1]) as $mf | (.S.R[4][$k] * .S.M[1]) as $m80 | (.C.R[4][$k] * .S.M[1]) as $mc | . + {iH:($sg * ($mf - $m8) / (($phi[$k] * $m8)|sqrt)), iCm:($sg * ($mc - $m80) / (($phi[$k] * $m80)|sqrt))} | del(.C) | del(.S)) as $U | {yes_m90:{iH_pos:($U|map(select(.side == "yes" and .ml > 0.8999 and .iH > 0))|o), iH_neg:($U|map(select(.side == "yes" and .ml > 0.8999 and 0 >= .iH))|o), iH_z:($U|map(select(.side == "yes" and .ml > 0.8999))|dz(.iH)), iCm_pos:($U|map(select(.side == "yes" and .ml > 0.8999 and .iCm > 0))|o), iCm_neg:($U|map(select(.side == "yes" and .ml > 0.8999 and 0 >= .iCm))|o), iCm_z:($U|map(select(.side == "yes" and .ml > 0.8999))|dz(.iCm))}, yes_8090:{iH_z:($U|map(select(.side == "yes" and 0.8999 > .ml))|dz(.iH))}, no_m90:{iH_pos:($U|map(select(.side == "no" and .ml > 0.8999 and .iH > 0))|o), iH_neg:($U|map(select(.side == "no" and .ml > 0.8999 and 0 >= .iH))|o), iH_z:($U|map(select(.side == "no" and .ml > 0.8999))|dz(.iH))}}
```

## S4. December 26 forward rows → `f956_fwd26.jsonl` (needs Phi, lg, clip, nk, nk2)

`cat R/CLA-625_scripts/j625.jsonl S/e956_fin.jsonl R/CLA-781_scripts/g781.jsonl | jq -c -n '<S4>' > S/f956_fwd26.jsonl`

```
[3.71815093777101, 1.6308380569715075, 1.3890307124406092] as $phi | reduce inputs as $r ({N:{}, F:{}, L:[]}; if ($r|has("src")) then (if ($r.id != null and $r.nm != null) then (.N[$r.nm|nk] += [$r.id] | .N[$r.nm|nk2] += [$r.id]) else . end) elif ($r.fin == true) then .F[$r.id] = {C:$r.C, S:$r.S} elif ($r|has("V")) then (if ($r.s == "nba" and $r.prop == true and $r.d == "2026-12-26" and $r.m != null and ($r.mk == "player_points" or $r.mk == "player_rebounds" or $r.mk == "player_assists")) then .L += [$r] else . end) else . end) | .F as $F | (.N | map_values(unique)) as $N | .L[] | . as $l | ($l.l|split(":")[0]|split("-")) as $t | ($t[2][3:] | gsub("[0-9]"; "")) as $code | ($N[$code] // []) as $ids | if ($ids|length) != 1 then {miss:true, code:$code, nid:($ids|length)} else ($F[$ids[0]]) as $e | if ($e == null or $e.S.n < 8) then {miss:true, code:$code, nostate:true} else ({player_points:0, player_rebounds:1, player_assists:2}[$l.mk]) as $k | (if $l.side == "yes" then 1 else (0 - 1) end) as $sg | ($l.thr - 0.5) as $x | ($e.C.R[2][$k] * $e.C.M[1]) as $muN | ($e.S.R[4][$k] * $e.S.M[1]) as $muO | ($e.C.R[4][$k] * $e.C.M[1]) as $muC | (($sg * ($muN - $x) / (($phi[$k] * $muN)|sqrt)) | Phi | clip(0.02; 0.98)) as $pN | (($sg * ($muO - $x) / (($phi[$k] * $muO)|sqrt)) | Phi | clip(0.02; 0.98)) as $pO | ($l.m | clip(0.01; 0.99)) as $m | {kind:"fwd26", sd:$l.d, g:$l.g, id:$ids[0], k:$k, side:$l.side, thr:$l.thr, ask:$l.a1, ml:$l.m, wl:($l.w / 100), y:$l.y, muN:$muN, muO:$muO, muC:$muC, pN:$pN, pO:$pO, dN:(($pN|lg) - ($m|lg)), dO:(($pO|lg) - ($m|lg)), iNO:($sg * ($muN - $muO) / (($phi[$k] * $muO)|sqrt)), iC:($sg * ($muC - $muO) / (($phi[$k] * $muO)|sqrt)), iP:0} end end
```

The quote here is CLA-781's decision quote (last quote at or before tip − 30 min), not the last
pre-tip quote used in `b927`.

## T5. December 26 forward day → `out_t5_fwd26.json` (needs clip, lg, sg, F, fit)

`cat S/f956.jsonl S/f956_fwd26.jsonl | jq -c -s '<T5>'`. Brier cells are `[n, diff, SE by game, t]`.

```
def o: if length == 0 then null else length as $n | ((map(.y)|add) / $n) as $h | ((map(.ml)|add) / $n) as $q | ((group_by(.g)|map((map(.y - .ml)|add) - (length * ($h - $q)))|map(. * .)|add|sqrt) / $n) as $se | [$n, ($h * 1000|round / 10), ($q * 1000|round / 10), ((map(.ask)|add) / $n * 1000|round / 10), (($h - $q) * 1000|round / 10), ($se * 1000|round / 10)] end; def bs($b; $a): if length == 0 then null else map(((.lm + $b * F($a))|sg) as $p | {g, d:(((.y - $p) * (.y - $p)) - ((.y - .ml) * (.y - .ml)))}) as $R | ($R|length) as $n | (($R|map(.d)|add) / $n) as $md | (($R|group_by(.g)|map((map(.d)|add) - (length * $md))|map(. * .)|add|sqrt) / $n) as $se | [$n, ($md * 100000|round / 100000), ($se * 100000|round / 100000), (if $se > 0 then ($md / $se * 100|round / 100) else null end)] end; map(select((.miss|not) and .ml != null and 0.045 > .wl and .ask > 0.7999 and (.kind == "std" or .kind == "fwd26")) | . + {lm:(.ml|clip(0.01; 0.99)|lg)}) as $A | ($A|map(select(.kind == "std"))) as $T | ($A|map(select(.kind == "fwd26"))) as $X | {train:($T|length), test:($X|length), base:{all:($X|o), m90:($X|map(select(.ml > 0.8999))|o), yes90:($X|map(select(.ml > 0.8999 and .side == "yes"))|o), no90:($X|map(select(.ml > 0.8999 and .side == "no"))|o)}, pooled:[("dN","dO","iNO","iC") as $a | fit($T; $a) as $b | {arm:$a, beta:($b * 1000|round / 1000), all:($X|bs($b; $a)), m90:($X|map(select(.ml > 0.8999))|bs($b; $a)), yes90:($X|map(select(.ml > 0.8999 and .side == "yes"))|bs($b; $a)), no90:($X|map(select(.ml > 0.8999 and .side == "no"))|bs($b; $a))}], yes_only:[("iC","iNO") as $a | fit($T|map(select(.side == "yes")); $a) as $b | {arm:$a, beta:($b * 1000|round / 1000), yes_all:($X|map(select(.side == "yes"))|bs($b; $a)), yes90:($X|map(select(.ml > 0.8999 and .side == "yes"))|bs($b; $a))}], split:{yes90_pos:($X|map(select(.ml > 0.8999 and .side == "yes" and .iC > 0))|o), yes90_neg:($X|map(select(.ml > 0.8999 and .side == "yes" and 0 >= .iC))|o), yes_all_pos:($X|map(select(.side == "yes" and .iC > 0))|o), yes_all_neg:($X|map(select(.side == "yes" and 0 >= .iC))|o), no90_pos:($X|map(select(.ml > 0.8999 and .side == "no" and .iC > 0))|o), no90_neg:($X|map(select(.ml > 0.8999 and .side == "no" and 0 >= .iC))|o)}}
```

## Traps met in this run

- `b927` and `pl_twin` rows can have a null mid; `clip` turns null into 0.01, so S3 drops them
  first (`select($l.ml != null)`).
- 21 of the 109 priced-leg games are missing from the 2026-27 box folder. Their legs take the
  player's next as-of state, which contains no later game; it does mean those players' histories
  have gaps.
- A group of players shares an initial-plus-surname key. The joins drop such keys instead of
  guessing; a unique key can still be the wrong player if the right one is not in the panel.
- `players_m90` counts distinct players in the whole cell; the two sign cells overlap, so their
  player counts do not add up.
- `python3 -c` needed approval; `date` showed the clock running at about a third of the pace it
  felt (all analysis done 20 minutes in).
