# CLA-725 scripts

All analysis was run as inline `jq` (python needed approval in this runner). Paths are absolute in the runs; shortened here.
`R = research/claude_architect/reports`.

## Files

| File | Rows | What |
|---|---:|---|
| `legs725.jsonl` | 12,928 | One graded tracker leg (Dec 3–26): first quote (`mF`,`aF`,`bF`,`wF`,`ldF`), early (`mE`,`wE`), last pre-tip quote (`mL`,`aL`,`bL`,`wL`,`ldL` ≥ 0), outcome `y`. Kept if either mid ≥ 0.85. Built from `R/CLA-648_scripts/hz648.jsonl` |
| `pool_funnel.jsonl` | 237 | Per-leg gate funnel on `data/prewarm_pool/latest_pool.json` generated 08:26:23 PT Dec 28 (placement-time fields only) |
| `multiple_testing_ledger.jsonl` | 7 | Families tested here |
| `lsr725_selector.py` | — | Prototype (unexecuted) |

## Programs

### P0 build legs725.jsonl
```
jq -s -c 'group_by(.l)[] | (map(select(.h=="F"))[0]) as $f | (map(select(.h=="L"))[0]) as $L | (map(select(.h=="E"))[0]) as $e | select($f!=null and $L!=null and $L.ld>=0 and ($f.mid>=0.85 or $L.mid>=0.85)) | {l:$f.l,d:$f.d,sp:$f.sp,sd:$f.sd,se:$f.se,g:$f.g,y:$f.y,mF:$f.mid,aF:$f.a,bF:$f.b,wF:$f.w,ldF:$f.ld,mE:($e.mid//null),wE:($e.w//null),mL:$L.mid,aL:$L.a,bL:$L.b,wL:$L.w,ldL:$L.ld}' R/CLA-648_scripts/hz648.jsonl > legs725.jsonl
```
Check: 12,928 legs, 893 games; NBA 5,497, NHL 881, NCAAB 6,550.

Shared helpers used below:
```
def cse(f): (map(f)|add/length) as $m | (group_by(.g)|map(map(f - $m)|add|.*.)|add|sqrt)/length;   # game-clustered SE of mean
def r(x;k): (x*pow(10;k)|round)/pow(10;k);
def grp: if .sp=="ncaab" then "ncaab" else "nba_nhl" end;
```

### P1 (T1) move buckets
```
def bk: ((.mL-.mF)*100|round) as $c | if $c<=-5 then "a_dn5+" elif $c<=-2 then "b_dn2-4" elif $c<2 then "c_flat" elif $c<5 then "d_up2-4" else "e_up5+" end;
map(select(.mF>=0.85)) | group_by([grp,bk])[] | {grp:(.[0]|grp),bk:(.[0]|bk),n:length,games:(map(.g)|unique|length),hit:r(map(.y)|add/length;3),mF:r(map(.mF)|add/length;3),mL:r(map(.mL)|add/length;3),hit_mF_pp:r(100*(map(.y-.mF)|add/length);1),hit_mL_pp:r(100*(map(.y-.mL)|add/length);1),se_pp:r(100*cse(.y-.mL);1),brF:r(map(pow(.y-.mF;2))|add/length;4),brL:r(map(pow(.y-.mL;2))|add/length;4)}
```
Check: nba_nhl a_dn5+ n 212, hit 0.854, hit−mF −4.0, hit−mL +2.5 (SE 2.7).

### P2 (T1b) floor class
```
def half: if .d < "2026-12-14" then "H1" else "H2" end;
def cls: if .mF>=0.90 and .mL>=0.90 then "stay90" elif .mF>=0.90 then "fell_below90" elif .mL>=0.90 then "rose_into90" else "never90" end;
group_by([grp,cls])[] | ... same stats ...
```
Check: nba_nhl stay90 n 2,757 hit 0.933; fell_below90 n 395 hit 0.889.

### P3 walk-forward (re-read rule paired by date; β momentum)
```
. as $all | ["nba_nhl","ncaab"] | map(. as $G | ($all|map(select(grp==$G))) as $A | ($A|map(.d)|unique) as $D
 | [ $D[] as $d | ($A|map(select(.d==$d))) as $T | ($T|map(select(.mF>=0.90))) as $sF | ($T|map(select(.mL>=0.90))) as $sL
     | select(($sF|length)>=20 and ($sL|length)>=20) | {d:$d,hF:($sF|map(.y)|add/length),hL:($sL|map(.y)|add/length)} ] as $per
 | [ $D[5:][] as $d | ($A|map(select(.d<$d))) as $tr | ($A|map(select(.d==$d))) as $te
     | ($tr|map((.y-.mL)*(.mF-.mL))|add) as $num | ($tr|map(pow(.mF-.mL;2))|add) as $den | (if $den>0 then $num/$den else 0 end) as $b
     | {b:$b,n:($te|length),bL:($te|map(pow(.y-.mL;2))|add),bB:($te|map(pow(.y-([([.mL+$b*(.mF-.mL),0.995]|min),0.5]|max);2))|add)} ] as $wf
 | {...mean, sd, t of hL-hF; Brier sums...})
```
Check: nba_nhl +0.44 pp, t 1.4, 12/18; β ∈ [−0.069, 0.047]; Brier 0.08392 vs 0.08393.

### P4 (T2) width
```
def wb(w): if w<=1 then "w0-1" elif w<=4 then "w2-4" else "w5+" end;
map(select(.mF>=0.85 and .bF>=0.30)) | group_by([grp,wb(.wF)])[] | {... hit_mF_pp, se_mF, hit_aF_pp, wide_at_L:(map(select(.wL>=5))|length) ...}
```
Check: nba_nhl w5+ n 1,594, hit−mF −0.3 (SE 0.8), hit−aF −4.6, still wide at L 57.

### P5 (T4) lead at build
```
def lb: if .ldF<=480 then "a_le8h" elif .ldF<=720 then "b_8-12h" else "c_gt12h" end;
map(select(.sp!="ncaab" and .mF>=0.90)) | group_by(lb)[] | {fell_below90_pct, dn2_pct (mL-mF <= -0.015), abs_move_c, hit_mF_pp, seF, hit_mL_pp, seL}
```
Check: 7.7 / 16.7 / 13.5% fall below 90.

### P6 (T3) Dabble 16 draft timing
```
def pl: (.l|split(":")[0]|split("-")) as $p | if ($p|length)>=3 then ($p[2]|sub("[0-9]+$";"")) else .l end;
def pick(f): sort_by(-(f)) | reduce .[] as $x ({s:[],g:{},p:{}}; if (.s|length)>=16 then . elif ((.g[$x.g]//0)>=2) or (.p[($x|pl)]//false) then . else .s+=[$x] | .g[$x.g]=((.g[$x.g]//0)+1) | .p[($x|pl)]=true end) | .s;
per date: F = pick(.mF) over mF>=0.85, wF<=5, bF>=0.30 ; L = pick(.mL) over mL>=0.85, wL<=5, bL>=0.30 ; both must reach 16
```
Note: the eligibility used `w <= 5` (5c allowed) in this proxy; the rule set uses `< 5`. Check: nba_nhl all sides 12 slates, F 9 misses / 7 perfect, L 11 / 3.

### P7 pool funnel (writes pool_funnel.jsonl)
Gate order: NCAAB → *PROT YES ask < 0.96 → start_source != odds_api_commence → lead > 720 → lead < 10 → bid missing/< 0.30 → width ≥ 5c → p_use < 0.90 → anchor hidden > 0.025 → non-anchor κ > 0.25 → PASS.
`p_use = min(mid, model_p)` when `prob_source == "model"`; `hidden = ln(ask/p_use)`; `κ = hidden / (−ln ask)`; lead from `generated_pt`.
Check (08:26:23 build): PASS 25 (22 standard + 3 anchors), G0c 132, R5 37, FLOOR 17, V1 9, >12 h 7, W 6, R6 4. Standard PASS product 3.13x, H 0.138.

Pool snapshot trap: the prewarm loop rewrote `latest_pool.json` at 08:26:23 mid-run (08:10 build had 235 legs / 36 untrusted). Always stamp `generated_pt` into every extract.
