# CLA-936 scripts: MLB-06 umpire called-strike tendency, walk-forward pass 4

Run 2026-12-30, 05:57 to about 06:25 AM PT, Claude Architect worker 7. Tools: inline `jq` only (`python3 -c` needed approval in this runner). Report: `../cla-936_walk_forward_validation_umpire_called_strike_tendency.md`.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-936_scripts`. Use absolute paths and no `cd`. Every program below ran as one line.

## Files

| File | What |
|---|---|
| `l634_copy.jsonl` | Copy of `R/CLA-634_scripts/l634.jsonl`: 28,034 Kalshi KXMLBKS 2026 YES rungs. Fields `d, m, gp, pid, r, y, bp, ap, a60, a6, b6, mins, nc, z, tier, hp, mp, wp, m6, w6`. Copied because sibling extracts are leaving the box (`st355.jsonl`, `starters351.jsonl`, `replay2026_games.jsonl`, `out_mlb_ump.json` and the FBQ-822 CSV are no longer local; CLA-933/935 report a Dec 29–30 offload archived them, not verified here) |
| `s936.jsonl` | 4,423 rows, one per starter-start: `d, m, gp, pid, hp, z, tier, nr, rmin, rmax, hits, EK, R, Rhi, Rlo, Rmid, V, un, uR`. `un`/`uR` = count and sum of `R` over the same umpire's starts on strictly earlier dates (null when `hp` is null) |
| `l936.jsonl` | 28,034 rungs: `d, m, gp, pid, r, y, bp, ap, mp, z, tier, hp, un, uR` |
| `res_p1_ladder_sum_z.json` | P1: ladder-sum residual on frozen rating |
| `res_p3_p4_asof_index_variance.json` | P3 in-season index; P4 same-game covariance and split-half between-umpire variance |
| `res_p2_wf_z.json`, `res_p2_wf_u18.json` | P2: monthly expanding mid-offset logistic walk-forward, two features |
| `res_p5_bucket_tables.json` | P5: class × tier / extreme / index cells |
| `res_p6_extreme_cells_bands.json` | P6: P1/H1 cells by ask band, half, month |
| `res_p6b_dispersion.json` | P6b: `D = Rhi − Rlo` and `R²` on rating |
| `res_p6c_bucket_vs_rest.json` | P6c: extreme bucket against the rest of its class |
| `res_p7_selection_replay.json` | P7: slate replays |
| `res_p8_adjacent_mass.json` | P8: probability mass just below each rung |
| `res_p9_interaction_chase.json` | P9: rating × chase terms (needs `R/CLA-932_scripts/s932.jsonl`) |
| `cla936_ump_ladder_wf.py` | Reference port, **not executed** |

## Conventions

- `z` = CLA-289 `csae_z`, frozen at the 2025-12-31 seed; positive = pitcher-friendly. P1 `z >= 1`, H1 `z <= -1`.
- `idx18 = uR/(un+18)`; SD 0.175 (used to standardise in P2 arm B and P5).
- Classes: F90 `ap >= 0.90`; F96 `ap >= 0.96`; N90 `(1-bp) >= 0.90` with `p = 1-mp`, `h = 1-y`; N95; RT `mp <= 0.25`; ALL.
- All SEs cluster by date `d`. Halves split at 2026-07-01. Test months 2026-05 to 2026-09.
- Constant 3.455 in P4 is `sdR²` (1.8587²) from P1.

## Shared helpers (paste at the head of a program as needed)

```
def r4: (.*10000|round)/10000;
def r6: (.*1000000|round)/1000000;
def ols(x; y): (map(x)|add/length) as $mx | (map(y)|add/length) as $my | (map((x-$mx)|.*.)|add) as $sxx | ((map((x-$mx)*(y-$my))|add)/$sxx) as $b | (group_by(.d)|map(map((x-$mx)*((y-$my)-$b*(x-$mx)))|add|.*.)|add) as $v | {b:($b|r4), se:((($v|sqrt)/$sxx)|r4), t:(($b/(($v|sqrt)/$sxx))|r4), n:length};
def cm(f): length as $n | (map(f)|add/$n) as $mu | (group_by(.d)|map(map(f-$mu)|add|.*.)|add|sqrt/$n) as $se | {n:$n, m:($mu|r4), se:($se|r4), t:(($mu/$se)|r4)};
def sd(f): (map(f)|add/length) as $mu | (map((f-$mu)|.*.)|add/length|sqrt);
```

P5, P6 and P9 use `ols` with a guard `if length<3 then null else … end`. P2 uses `cm` with `r6` and without `n`.

## Extracts

`s936.jsonl` (`jq -s -c '…' R/CLA-634_scripts/l634.jsonl > S/s936.jsonl`):
```
group_by("\(.gp)_\(.pid)") | map({d:.[0].d, m:.[0].m, gp:.[0].gp, pid:.[0].pid, hp:.[0].hp, z:.[0].z, tier:.[0].tier, nr:length, rmin:(map(.r)|min), rmax:(map(.r)|max), hits:(map(.y)|add), EK:(map(.mp)|add), R:(map(.y-.mp)|add), Rhi:((map(select(.mp<=0.25)|(.y-.mp))|add) // 0), Rlo:((map(select(.mp>=0.75)|(.y-.mp))|add) // 0), Rmid:((map(select(.mp>0.25 and .mp<0.75)|(.y-.mp))|add) // 0), V:(map(.mp*(1-.mp))|add)}) | . as $A | (($A|map(select(.hp==null) | . + {un:null,uR:null})) + ($A|map(select(.hp!=null))|group_by(.hp)|map(group_by(.d) | reduce .[] as $day ({s:0,n:0,out:[]}; .s as $s | .n as $n | .out += ($day|map(. + {un:$n,uR:$s})) | .s += ($day|map(.R)|add) | .n += ($day|length)) | .out)|add)) | sort_by(.d) | .[]
```
Check: `{n:length, sumR:(map(.R)|add)}` gives 4423 and 75.11 on both `s936.jsonl` and `R/CLA-932_scripts/s932.jsonl`.

`l936.jsonl` (`cat S/s936.jsonl S/l634_copy.jsonl | jq -n -c '…' > S/l936.jsonl`):
```
reduce inputs as $r ({u:{}, l:[]}; if ($r|has("R")) then .u["\($r.gp)_\($r.pid)"] = {un:$r.un, uR:$r.uR} else .l += [$r] end) | .u as $U | .l[] | . + $U["\(.gp)_\(.pid)"] | {d, m, gp, pid, r, y, bp, ap, mp, z, tier, hp, un, uR}
```

## Passes

**P1** (`jq -s -c '<r4, ols, cm> …' S/s936.jsonl`):
```
. as $A | ($A|map(select(.z!=null))) as $Z | {n:($A|length), rated:($Z|length), sdR:($A|(map(.R)|add/length) as $mu|(map((.R-$mu)|.*.)|add/length|sqrt)|r4), meanV:($A|map(.V)|add/length|r4), meannr:($A|map(.nr)|add/length|r4), sdz:($Z|(map(.z)|add/length) as $mu|(map((.z-$mu)|.*.)|add/length|sqrt)|r4), meanz:($Z|map(.z)|add/length|r4), all:($A|cm(.R)), R_on_z:($Z|ols(.z;.R)), R_on_z_H1:($Z|map(select(.d<"2026-07-01"))|ols(.z;.R)), R_on_z_H2:($Z|map(select(.d>="2026-07-01"))|ols(.z;.R)), Rhi_on_z:($Z|ols(.z;.Rhi)), Rlo_on_z:($Z|ols(.z;.Rlo)), Rmid_on_z:($Z|ols(.z;.Rmid)), hits_on_z:($Z|ols(.z;.hits)), EK_on_z:($Z|ols(.z;.EK)), by_tier:($A|group_by(.tier)|map({tier:.[0].tier} + cm(.R))), ext:{p1:($Z|map(select(.z>=1))|cm(.R)), h1:($Z|map(select(.z<=-1))|cm(.R))}, by_month:($Z|group_by(.m)|map({m:.[0].m} + ols(.z;.R)))}
```

**P3 + P4** (`jq -s -c '<r4, ols, cm, sd> …' S/s936.jsonl`):
```
. as $A | ($A|map(.R)|add/length) as $mu | ($A|map(select(.hp!=null))|map(. + {u18:(.uR/(.un+18)), u60:(.uR/(.un+60)), ur:(if .un>0 then .uR/.un else 0 end)})) as $W | {n:($W|length), sd_u18:($W|sd(.u18)|r4), sd_u18_n20:($W|map(select(.un>=20))|sd(.u18)|r4), R_on_u18:($W|ols(.u18;.R)), R_on_u60:($W|ols(.u60;.R)), R_on_u18_n20:($W|map(select(.un>=20))|ols(.u18;.R)), R_on_raw_n20:($W|map(select(.un>=20))|ols(.ur;.R)), R_on_u18_H1:($W|map(select(.d<"2026-07-01"))|ols(.u18;.R)), R_on_u18_H2:($W|map(select(.d>="2026-07-01"))|ols(.u18;.R)), Rlo_on_u18:($W|ols(.u18;.Rlo)), Rhi_on_u18:($W|ols(.u18;.Rhi)), Rmid_on_u18:($W|ols(.u18;.Rmid)), sign_cells:{pos:($W|map(select(.un>=20 and .u18>0.05))|cm(.R)), neg:($W|map(select(.un>=20 and .u18<-0.05))|cm(.R)), flat:($W|map(select(.un>=20 and .u18<=0.05 and .u18>=-0.05))|cm(.R))}, u18_on_z:($W|map(select(.z!=null and .un>=20))|ols(.z;.u18)), same_game:($A|group_by(.gp)|map(select(length==2))|map({d:.[0].d, z:.[0].z, e:((.[0].R-$mu)*(.[1].R-$mu))}) | {all:cm(.e), ext:(map(select(.z!=null and (.z>=1 or .z<=-1)))|cm(.e)), nonext:(map(select(.z!=null and .z<1 and .z>-1))|cm(.e))}), split_half:($W|group_by(.hp)|map(select(length>=20))|map((group_by(.gp)|sort_by(.[0].d)|to_entries) as $G | {hp:.[0].hp, n:length, A:($G|map(select(.key%2==0)|.value[])|map(.R)|add/length), B:($G|map(select(.key%2==1)|.value[])|map(.R)|add/length), mean:(map(.R)|add/length)}) | (map(.mean)|add/length) as $gm | (map((.A-$gm)*(.B-$gm))) as $P | ($P|add/length) as $t2 | ($P|(map((.-$t2)|.*.)|add/length|sqrt)/(length|sqrt)) as $se | {umps:length, mean_n:(map(.n)|add/length|r4), tau2:($t2|r4), se:($se|r4), var_means:((map((.mean-$gm)|.*.)|add/length)|r4), noise_exp:((map(3.455/.n)|add/length)|r4), sdA:(sd(.A)|r4), sdB:(sd(.B)|r4)})}
```
Expected slope of `R` on `idx18` under a persistent effect of variance τ², with n earlier starts and within-start variance σ²: `τ²(n+18)/(nτ²+σ²)`; at τ 0.094, n 30, σ² 3.455 that is 0.114.

**P2** (`jq -s -c '<r4, r6, cm without n> …' S/l936.jsonl`; arm A shown, arm B replaces the last line):
```
def lg(p): (p/(1-p))|log; def sg(x): 1/(1+((0-x)|exp)); def clip(p): if p<0.005 then 0.005 elif p>0.995 then 0.995 else p end;
def fit($rows; $usex): reduce range(0;12) as $i ([0,0]; . as $ab | ($rows | map(sg(.o + $ab[0] + $ab[1]*.x) as $q | {g0:(.h-$q), g1:((.h-$q)*.x), w:($q*(1-$q)), x:.x})) as $t | (($t|map(.g0)|add) - $ab[0]) as $g0 | (($t|map(.g1)|add) - $ab[1]) as $g1 | (($t|map(.w)|add)+1) as $h00 | ($t|map(.w*.x)|add) as $h01 | (($t|map(.w*.x*.x)|add)+1) as $h11 | if $usex then ($h00*$h11 - $h01*$h01) as $det | [ $ab[0] + ($h11*$g0 - $h01*$g1)/$det, $ab[1] + ($h00*$g1 - $h01*$g0)/$det ] else [ $ab[0] + $g0/$h00, 0 ] end);
def prep(sel; pf; hf; xf): map(select(sel) | {d, m, p:(pf), o:lg(clip(pf)), h:(hf), x:(xf)});
def wf: . as $all | ["2026-05","2026-06","2026-07","2026-08","2026-09"] | map(. as $mo | ($all|map(select(.m < $mo))) as $tr | ($all|map(select(.m == $mo))) as $te | fit($tr; false) as $c0 | fit($tr; true) as $c1 | $te | map(. + {q0:sg(.o+$c0[0]), q1:sg(.o+$c1[0]+$c1[1]*.x), b:$c1[1], mo:$mo})) | add | {n:length, hit:(map(.h)|add/length|r4), p:(map(.p)|add/length|r4), q1:(map(.q1)|add/length|r4), brier_p:(map((.h-.p)|.*.)|add/length|r6), brier_q0:(map((.h-.q0)|.*.)|add/length|r6), brier_q1:(map((.h-.q1)|.*.)|add/length|r6), gain_q1_vs_p:cm(((.h-.p)|.*.) - ((.h-.q1)|.*.)), gain_q1_vs_q0:cm(((.h-.q0)|.*.) - ((.h-.q1)|.*.)), slopes:(group_by(.mo)|map(.[0].b|r4))};
map(select(.z!=null)) as $Z | {F90:($Z|prep(.ap>=0.90; .mp; .y; .z)|wf), F96:($Z|prep(.ap>=0.96; .mp; .y; .z)|wf), N90:($Z|prep((1-.bp)>=0.90; 1-.mp; 1-.y; .z)|wf), N95:($Z|prep((1-.bp)>=0.95; 1-.mp; 1-.y; .z)|wf), RT:($Z|prep(.mp<=0.25; .mp; .y; .z)|wf), ALL:($Z|prep(true; .mp; .y; .z)|wf)}
```
Arm B: `map(select(.un!=null) | . + {u:((.uR/(.un+18))/0.175)}) as $Z | {…}` with `.u` in place of `.z`. Each arm took under a minute.

**P5** (`jq -s -c '<r4, guarded ols> …' S/l936.jsonl`):
```
def cmr: if length==0 then null else length as $n | (map(.h)|add/$n) as $hit | (map(.p)|add/$n) as $p | (group_by(.d)|map(map(.h-.p)|add|.*.)|add|sqrt/$n) as $se | {n:$n, st:(map(.k)|unique|length), hit:($hit|r4), p:($p|r4), ask:(map(.a)|add/$n|r4), res:(($hit-$p)|r4), se:($se|r4), brier:(map((.h-.p)|.*.)|add/$n|r4)} end;
def tg: if .tier=="P" or .tier=="N" or .tier=="H" then .tier else "U" end;
def prep(sel; pf; hf; af): map(select(sel) | {d, m, k:"\(.gp)_\(.pid)", p:(pf), h:(hf), a:(af), z, tier, un, u:(if .un != null then .uR/(.un+18) else null end)});
def cells: {all:cmr, tier:(group_by(tg)|map({t:(.[0]|tg)} + cmr)), p1:(map(select(.z!=null and .z>=1))|cmr), h1:(map(select(.z!=null and .z<=(0-1)))|cmr), idx_pos:(map(select(.un!=null and .un>=20 and .u>0.05))|cmr), idx_neg:(map(select(.un!=null and .un>=20 and .u<(0-0.05)))|cmr), idx_flat:(map(select(.un!=null and .un>=20 and .u<=0.05 and .u>=(0-0.05)))|cmr), slope_z:(map(select(.z!=null))|ols(.z; .h-.p)), slope_z_H1:(map(select(.z!=null and .d<"2026-07-01"))|ols(.z; .h-.p)), slope_z_H2:(map(select(.z!=null and .d>="2026-07-01"))|ols(.z; .h-.p)), slope_u:(map(select(.un!=null))|ols(.u/0.175; .h-.p))};
{F90:(prep(.ap>=0.90; .mp; .y; .ap)|cells), F96:(prep(.ap>=0.96; .mp; .y; .ap)|cells), F9096:(prep(.ap>=0.90 and .ap<0.96; .mp; .y; .ap)|cells), N90:(prep((1-.bp)>=0.90; 1-.mp; 1-.y; 1-.bp)|cells), N95:(prep((1-.bp)>=0.95; 1-.mp; 1-.y; 1-.bp)|cells), RT:(prep(.mp<=0.25; .mp; .y; .ap)|cells)}
```

**P6** (`jq -s -c '<r4, guarded ols> …' S/l936.jsonl`; `cmr` here without `st`, `ask`, `brier`):
```
def band: if .a>=0.96 then "d_96+" elif .a>=0.90 then "c_90-96" elif .a>=0.85 then "b_85-90" elif .a>=0.75 then "a_75-85" else "z" end;
def prep(pf; hf; af): map({d, m, p:(pf), h:(hf), a:(af), z, e:(if .z==null then "U" elif .z>=1 then "P1" elif .z<=(0-1) then "H1" else "mid" end)});
def tab: map(select(.a>=0.75)) | group_by(band) | map({band:(.[0]|band), P1:(map(select(.e=="P1"))|cmr), H1:(map(select(.e=="H1"))|cmr), mid:(map(select(.e=="mid"))|cmr), P1_H1a:(map(select(.e=="P1" and .d<"2026-07-01"))|cmr), P1_H2a:(map(select(.e=="P1" and .d>="2026-07-01"))|cmr), H1_H1a:(map(select(.e=="H1" and .d<"2026-07-01"))|cmr), H1_H2a:(map(select(.e=="H1" and .d>="2026-07-01"))|cmr), ext_dummy:(map(select(.e!="U") | . + {x:(if .e=="P1" then 1 elif .e=="H1" then (0-1) else 0 end)})|ols(.x; .h-.p))});
{floors:(prep(.mp; .y; .ap)|tab), ceilings:(prep(1-.mp; 1-.y; 1-.bp)|tab), f90_p1_by_month:(prep(.mp; .y; .ap)|map(select(.a>=0.90 and .e=="P1"))|group_by(.m)|map({m:.[0].m} + cmr)), f90_h1_by_month:(prep(.mp; .y; .ap)|map(select(.a>=0.90 and .e=="H1"))|group_by(.m)|map({m:.[0].m} + cmr))}
```

**P6b** (`jq -s -c '<r4, ols> …' S/s936.jsonl`):
```
map(select(.z!=null) | . + {D:(.Rhi-.Rlo), az:(.z|fabs), R2:(.R*.R)}) as $Z | {disp_on_z:($Z|ols(.z;.D)), disp_on_z_H1:($Z|map(select(.d<"2026-07-01"))|ols(.z;.D)), disp_on_z_H2:($Z|map(select(.d>="2026-07-01"))|ols(.z;.D)), R2_on_z:($Z|ols(.z;.R2)), R2_on_z_H1:($Z|map(select(.d<"2026-07-01"))|ols(.z;.R2)), R2_on_z_H2:($Z|map(select(.d>="2026-07-01"))|ols(.z;.R2)), R2_on_absz:($Z|ols(.az;.R2)), V_on_z:($Z|ols(.z;.V))}
```

**P6c** (`jq -s -c '<r4> …' S/l936.jsonl`): `dif(sel)` is a date-clustered OLS of `h − p` on a 0/1 dummy among rated legs.
```
def dif(sel): (map(select(.z!=null)) | map(. + {x:(if sel then 1 else 0 end), e:(.h-.p)})) | (map(.x)|add/length) as $mx | (map(.e)|add/length) as $me | (map((.x-$mx)|.*.)|add) as $sxx | ((map((.x-$mx)*(.e-$me))|add)/$sxx) as $b | (group_by(.d)|map(map((.x-$mx)*((.e-$me)-$b*(.x-$mx)))|add|.*.)|add|sqrt/$sxx) as $se | {b:($b|r4), se:($se|r4), t:(($b/$se)|r4)};
def prep(sel; pf; hf): map(select(sel) | {d, p:(pf), h:(hf), z});
```
applied as `prep(.ap>=0.90; .mp; .y)|dif(.z>=1)`, `…|dif(.z<=(0-1))`, and likewise for `.ap>=0.75`, `(1-.bp)>=0.90`, `(1-.bp)>=0.75`, `.mp<=0.25`. `F90_U_vs_rated` uses the same regression with `x = 1` when `z == null`, over all F90 legs.

**P7** (`jq -s -c '<r4> …' S/l936.jsonl`):
```
def rep($k; bkey; pre; key): group_by(.d) | map(select((pre|length)>=$k) | {b:(sort_by(bkey)|.[0:$k]), t:(pre|sort_by(key)|.[0:$k])}) | {dates:length, base_hit:(map(.b|map(.y)|add)|add/(length*$k)|r4), alt_hit:(map(.t|map(.y)|add)|add/(length*$k)|r4), base_allhit:(map(select((.b|map(.y)|add)==$k))|length), alt_allhit:(map(select((.t|map(.y)|add)==$k))|length), base_p:(map(.b|map(.mp)|add)|add/(length*$k)|r4), alt_p:(map(.t|map(.mp)|add)|add/(length*$k)|r4), dropped:(map(. as $x | $x.b|map(select(.k as $kk | ($x.t|all(.k != $kk)))))|add | {n:length, hit:(if length>0 then (map(.y)|add/length|r4) else null end), p:(if length>0 then (map(.mp)|add/length|r4) else null end)}), added:(map(. as $x | $x.t|map(select(.k as $kk | ($x.b|all(.k != $kk)))))|add | {n:length, hit:(if length>0 then (map(.y)|add/length|r4) else null end), p:(if length>0 then (map(.mp)|add/length|r4) else null end)})};
group_by("\(.gp)_\(.pid)") as $S | ($S | map(map(select(.ap>=0.90)) | select(length>0) | min_by(.r) | {d, k:"\(.gp)_\(.pid)", ap, mp, y, z0:(.z // 0)})) as $F | ($S | map(max_by(.mp) | {d, k:"\(.gp)_\(.pid)", ap, mp, y, z0:(.z // 0)})) as $D | {floors:($F|length), K4_vetoH1:($F|rep(4; [0-.ap,.k]; map(select(.z0>(0-1))); [0-.ap,.k])), K4_vetoH:($F|rep(4; [0-.ap,.k]; map(select(.z0>(0-0.4307))); [0-.ap,.k])), K4_tilt:($F|rep(4; [0-.ap,.k]; .; [0-(.mp+0.0087*.z0),.k])), K4_p1first:($F|rep(4; [0-.ap,.k]; .; [(if .z0>=1 then 0 else 1 end),0-.ap,.k])), K8_vetoH1:($F|rep(8; [0-.ap,.k]; map(select(.z0>(0-1))); [0-.ap,.k])), K8_tilt:($F|rep(8; [0-.ap,.k]; .; [0-(.mp+0.0087*.z0),.k])), K8_p1first:($F|rep(8; [0-.ap,.k]; .; [(if .z0>=1 then 0 else 1 end),0-.ap,.k])), D16_tilt:($D|rep(16; [0-.mp,.k]; .; [0-(.mp+0.0087*.z0),.k])), D16_vetoH1:($D|rep(16; [0-.mp,.k]; map(select(.z0>(0-1))); [0-.mp,.k])), D16_p1first:($D|rep(16; [0-.mp,.k]; .; [(if .z0>=1 then 0 else 1 end),0-.mp,.k]))}
```
Unrated umpires get `z0 = 0` (never vetoed, never tilted). The veto replays keep only dates where the vetoed pool still has `k` legs, so their base rows differ slightly from the tilt rows.

**P8** (`jq -s -c '<r4> …' S/l936.jsonl`):
```
group_by("\(.gp)_\(.pid)") | map(sort_by(.r) | . as $L | [range(0; length)] | map(. as $i | $L[$i] + {pm:(if $i>0 and ($L[$i-1].r == $L[$i].r - 1) then ($L[$i-1].mp - $L[$i].mp) else null end), lowlisted:($i>0)})) | add | {F90:(map(select(.ap>=0.90)) | {n:length, listed:(map(select(.pm!=null))|length), pm_listed:(map(select(.pm!=null)|.pm)|add/length|r4), one_minus_mp_unlisted:(map(select(.pm==null)|(1-.mp))|if length>0 then add/length|r4 else null end), bound_mean:(map(if .pm!=null then .pm else (1-.mp) end)|add/length|r4)}), F96:(map(select(.ap>=0.96)) | {n:length, listed:(map(select(.pm!=null))|length), bound_mean:(map(if .pm!=null then .pm else (1-.mp) end)|add/length|r4)}), N90:(map(select((1-.bp)>=0.90)) | {n:length, listed:(map(select(.pm!=null))|length), pm_listed:(map(select(.pm!=null)|.pm)|add/length|r4)}), N95:(…same with 0.95…), RT:(map(select(.mp<=0.25)) | {…}), MID:(map(select(.mp>0.35 and .mp<0.65)) | {…})}
```
Ladder coverage (printed only): `group_by("\(.gp)_\(.pid)") | map({hi:(map(.mp)|max), lo:(map(.mp)|min), n:length}) | {starts:length, mean_top_mid:(map(.hi)|add/length|r4), mean_bottom_mid:(map(.lo)|add/length|r4), mean_inside_share:(map(.hi-.lo)|add/length|r4)}` gives 0.8269, 0.0795, 0.7473.

**P9** (`cat R/CLA-932_scripts/s932.jsonl S/s936.jsonl | jq -n -c '<r4, ols> …'`):
```
reduce inputs as $r ({c:{}, s:[]}; if ($r|has("fp")) then .c["\($r.gp)_\($r.pid)"] = {fp:$r.fp, fo:$r.fo, ch:$r.ch} else .s += [$r] end) | .c as $C | [.s[] | select(.z != null) | . + ($C["\(.gp)_\(.pid)"] // {}) | select(.fp != null) | . + {zfp:(.z*.fp/0.09), zfo:(.z*.fo/0.069), zch:(.z*.ch/0.115)}] | {n:length, R_on_zfp:ols(.zfp;.R), R_on_zfo:ols(.zfo;.R), R_on_zch:ols(.zch;.R), Rlo_on_zfp:ols(.zfp;.Rlo), z_slope_lowfp:(map(select(.fp<0))|ols(.z;.R)), z_slope_highfp:(map(select(.fp>=0))|ols(.z;.R)), z_slope_lowfo:(map(select(.fo<0))|ols(.z;.R)), z_slope_highfo:(map(select(.fo>=0))|ols(.z;.R))}
```

## Traps

- All-hit cells make the date-clustered SE degenerate (June P1 floors: 56 of 56, printed t 3.9). Use the exact probability: `0.9163^56 = 0.0075`.
- A bucket's residual against the mid inherits its class deficit (NO ceilings run −1.0 point as a class). Compare a bucket with the rest of its class (P6c).
- `R` is in listed-rung units. A shift of δ strikeouts moves it by 0.75 δ to δ, so divide a slope bound by 0.75 to get a conservative strikeout bound.
- The lower adjacent rung is listed for only 35 of 2,072 F90 floors; use `1 − mid` as the mass bound there.
- Under a small persistent effect the expected slope of `R` on a shrunk prior mean is far below 1 (0.11 at τ 0.094), so "slope is not 1" is not a test; "slope is not positive" is.
- Shell: `python3 -c`, compound `;` chains and `cd` plus redirect were refused; inline one-line jq with absolute paths ran every time.
