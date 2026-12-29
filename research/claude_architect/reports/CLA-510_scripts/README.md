# CLA-510 scripts — NCAAB opponent offensive-rebound pressure replication

All numbers in report §4 come from inline `jq` programs run on 2026-12-28. `python3`, shell globs over
`data/`, `find -exec`, process substitution and `jq --slurpfile` were refused in this runner, so the
ESPN summaries were **not** re-read here. The player-game input is CLA-509's already-extracted table
(read-only): `../CLA-509_scripts/ncaab_pg.jsonl` (61,123 player-games, 2,755 games, 2026-11-01 to
2026-12-24, fields `g d t o p s min reb oreb dreb`). Game lines come from `../CLA-044_scripts/analysis_2027.jsonl`;
tracked Kalshi NCAAB total legs from `../CLA-119_scripts/kal_tot2.jsonl`. No SQLite file was opened.
No result dated 2026-12-27 or later exists in any input.

`cla510_opp_crash_shadow.py` is a Python port of the feature and shadow-row logic. **It has never been run.**

## Files

| File | Rows | Content |
|---|---:|---|
| `tg510.jsonl` | 5,510 | One row per team-game: player-credited `OR`, `DR`, opponent `oOR`, `oDR`, and strictly-prior-date as-of `own_orb`, `own_drb`, `opp_orb`, `opp_drb`, `own_n`, `opp_n` |
| `pg510.jsonl` | 26,772 | Player-games with ≥ 5 prior games and ≥ 60 prior minutes: as-of `pmin`, `r_or`, `r_dr` (per minute) joined to the team-game opponent features |
| `legs510.jsonl` | 37,256 | Synthetic box legs (F90, F80 floors; C10 NO ceilings) with base Poisson `p0` and opponent-adjusted `p1` |

## Programs (verbatim)

### 1. Team-game as-of features (`tg510.jsonl`)

```
jq -s -c 'group_by([.g,.t]) | map({g:.[0].g, d:.[0].d, t:.[0].t, o:.[0].o, OR:(map(.oreb)|add), DR:(map(.dreb)|add)}) | (map({key:(.g+"|"+.t), value:.})|from_entries) as $tg | map(. + {oOR: $tg[.g+"|"+.o].OR, oDR: $tg[.g+"|"+.o].DR}) | map(select(.oOR != null)) | sort_by(.d) | group_by(.d) | reduce .[] as $day ({st:{}, out:[]}; .st as $s | .out += [$day[] | . as $r | ($s[$r.t] // {n:0,OR:0,oDR:0,DR:0,oOR:0}) as $a | ($s[$r.o] // {n:0,OR:0,oDR:0,DR:0,oOR:0}) as $b | $r + {own_n:$a.n, own_orb:(if $a.n>0 then $a.OR/($a.OR+$a.oDR) else null end), own_drb:(if $a.n>0 then $a.DR/($a.DR+$a.oOR) else null end), opp_n:$b.n, opp_orb:(if $b.n>0 then $b.OR/($b.OR+$b.oDR) else null end), opp_drb:(if $b.n>0 then $b.DR/($b.DR+$b.oOR) else null end)}] | reduce $day[] as $r (.; .st[$r.t] = ((.st[$r.t] // {n:0,OR:0,oDR:0,DR:0,oOR:0}) | .n += 1 | .OR += $r.OR | .oDR += $r.oDR | .DR += $r.DR | .oOR += $r.oOR))) | .out[]' ../CLA-509_scripts/ncaab_pg.jsonl > tg510.jsonl
```

State is emitted for a whole date before that date's games update it, so every feature uses earlier dates only.

### 2. Player as-of panel (`pg510.jsonl`)

```
jq -s -c '(map(select(has("OR"))) | map({key:(.g+"|"+.t), value:{opp_orb, opp_drb, own_orb, own_drb, opp_n, own_n}}) | from_entries) as $F | map(select(has("p"))) | sort_by(.d) | group_by(.d) | reduce .[] as $day ({st:{}, out:[]}; .st as $s | .out += [$day[] | . as $r | ($s[$r.p] // {n:0,min:0,or:0,dr:0}) as $a | select($a.n >= 5 and $a.min >= 60) | ($F[$r.g+"|"+$r.t] // {}) as $f | {g:$r.g, d:$r.d, t:$r.t, o:$r.o, p:$r.p, s:$r.s, min:$r.min, or:$r.oreb, dr:$r.dreb, pn:$a.n, pmin:($a.min/$a.n), r_or:($a.or/$a.min), r_dr:($a.dr/$a.min), opp_orb:$f.opp_orb, opp_drb:$f.opp_drb, own_drb:$f.own_drb, own_orb:$f.own_orb, opp_n:$f.opp_n, own_n:$f.own_n}] | reduce $day[] as $r (.; .st[$r.p] = ((.st[$r.p] // {n:0,min:0,or:0,dr:0}) | .n += 1 | .min += $r.min | .or += $r.oreb | .dr += $r.dreb))) | .out[]' tg510.jsonl ../CLA-509_scripts/ncaab_pg.jsonl > pg510.jsonl
```

### 3. Synthetic legs (`legs510.jsonl`)

Base mean `m = (r_dr + r_or) × pmin`; `m0 = 0.9465 m` (November global ratio); `m1 = m × {T0 0.9868, T1 0.9377, T2 0.9147}` (November tercile ratios).
F90 / F80 = highest rung k with Poisson P(X ≥ k | m0) ≥ 0.90 / 0.80; C10 = lowest k with P(X ≥ k | m0) ≤ 0.10 (NO leg wins if X < k).

```
jq -c 'def pge(m;k): 1 - (reduce range(0;k) as $j ({s:0,t:((-m)|exp)}; .s += .t | .t = .t*m/($j+1)) | .s); def ter: if .opp_orb < 0.2947 then "T0" elif .opp_orb < 0.3446 then "T1" else "T2" end; select(.opp_n>=5 and .own_n>=5 and .pmin>=20) | . + {tc:ter, m:((.r_dr+.r_or)*.pmin), y:(.dr+.or), per:(if .d < "2026-12-01" then "Nov" else "Dec" end)} | . + {m0:(.m*0.9465), m1:(.m*({"T0":0.9868,"T1":0.9377,"T2":0.9147}[.tc]))} | . as $r | ([range(1;40)] | map(select(pge($r.m0;.) >= 0.90)) | max) as $kf90 | ([range(1;40)] | map(select(pge($r.m0;.) >= 0.80)) | max) as $kf80 | ([range(1;40)] | map(select(pge($r.m0;.) <= 0.10)) | min) as $kc10 | [ (if $kf90 then {fam:"F90", k:$kf90} else empty end), (if $kf80 then {fam:"F80", k:$kf80} else empty end), {fam:"C10", k:$kc10} ][] | . as $l | {g:$r.g, t:$r.t, d:$r.d, per:$r.per, tc:$r.tc, s:$r.s, opp_orb:$r.opp_orb, fam:$l.fam, k:$l.k, y:$r.y, hit:(if $l.fam=="C10" then ($r.y < $l.k) else ($r.y >= $l.k) end), p0:(if $l.fam=="C10" then 1-pge($r.m0;$l.k) else pge($r.m0;$l.k) end), p1:(if $l.fam=="C10" then 1-pge($r.m1;$l.k) else pge($r.m1;$l.k) end)}' pg510.jsonl > legs510.jsonl
```

### 4. Walk-forward (November fit, December score)

Global logit shift vs per-tercile logit shift on `p0`, grid −2.00 … +2.00 step 0.05, fitted on November legs only:

```
jq -s -c 'def lg(p): (p/(1-p))|log; def sg(x): 1/(1+((-x)|exp)); def yy: (if .hit then 1 else 0 end); def bs($s): map((sg(lg(.p0)+$s) - yy) | .*.) | add/length; def best: . as $a | [range(-200;201;5) | ./100] | map(. as $s | {s:$s, b:($a|bs($s))}) | min_by(.b) | .s; def cl(f): (map(f)|add/length) as $m | (group_by(.g+.t) | map((map(f)|add) - (length*$m)) | map(.*.) | add | sqrt) / length; map(select(.p0 < 0.9999 and .p0 > 0.0001)) | group_by(.fam) | map(. as $F | ($F|map(select(.per=="Nov"))) as $N | ($F|map(select(.per=="Dec"))) as $D | ($N|best) as $sg | ($N|group_by(.tc)|map({key:.[0].tc, value:best})|from_entries) as $st | ($D|map(. + {pa:sg(lg(.p0)+$sg), pb:sg(lg(.p0)+$st[.tc])})) as $Ds | {fam:$F[0].fam, s_global:$sg, s_terc:$st, dec_n:($Ds|length), brierA:($Ds|map((.pa-yy)|.*.)|add/length), brierB:($Ds|map((.pb-yy)|.*.)|add/length), dB:($Ds|map(((.pb-yy)|.*.)-((.pa-yy)|.*.))|add/length), se:($Ds|cl(((.pb-yy)|.*.)-((.pa-yy)|.*.))), cal:($Ds|group_by(.tc)|map({tc:.[0].tc,n:length,hit:(map(yy)|add/length),pA:(map(.pa)|add/length),pB:(map(.pb)|add/length)}))}) | .[]' legs510.jsonl
```

Fitted shifts: C10 global −0.55 (T0 −0.65, T1 −0.50, T2 −0.45); F80 −0.40 (−0.25, −0.40, −0.55); F90 −0.70 (−0.50, −0.75, −0.80).

### 5. Other passes

Team-level residual table (report §4.2), player ratio table (§4.3), double sort (§4.4), residual contrasts with team-game and date clusters (§4.5), totals tables (§4.7) and the Kalshi totals join (§4.8) are single `jq -s` programs over the files above plus `analysis_2027.jsonl` / `kal_tot2.jsonl`; their bodies follow the same pattern (group, `cl()` cluster SE = sqrt(Σ_c (Σ e − n_c ē)²) / N).
Cuts used: `opp_orb` terciles 0.2947 / 0.3446 and `opp_drb` terciles 0.6993 / 0.7416 (November team-games with ≥ 5 prior games on both sides, n = 886); combined game ORB (`own_orb + opp_orb`) terciles 0.603 / 0.681 (November lined games).

## Golden values

- `tg510.jsonl`: 5,510 rows; 2,782 with `own_n ≥ 5` and `opp_n ≥ 5`; league player-credited ORB rate 0.2980.
- `pg510.jsonl`: 26,772 rows; 23,651 with both team histories ≥ 5; 8,482 in November.
- Player DREB ratio at actual minutes (min ≥ 10, pmin ≥ 15) by `opp_orb` tercile: 1.000 / 0.955 / 0.899.
- `legs510.jsonl`: F90 11,158, F80 12,782, C10 13,316 rows.
