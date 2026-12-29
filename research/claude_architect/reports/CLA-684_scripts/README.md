# CLA-684 scripts: walk-forward validation of CLA-659 (pass 2)

Research only. No database, network, production edit, bet, RFQ or git change. `python3` needed approval in this runner, so every step is an inline `jq` program. Run them from any directory with the absolute paths shown. No input contains a result for a game on or after Dec 27, 2026.

Let `R=/workspace/master-betting/research/claude_architect/reports`. The programs below spell the paths out because the runner refuses shell variables.

## Run order

### 1. NB rung probabilities over the dispersion grid -> `w1_pr.jsonl` (about 3 min, run it in the background)

```
jq -s -c 'def nbsf($n; $mu; $r): if $n <= 0 then 1 else ($r/($r+$mu)) as $p | (reduce range(0; $n) as $k ({pm:pow($p;$r), c:0}; .c += .pm | .pm = .pm * ($k+$r)/($k+1) * (1-$p)) | 1 - .c) end; def solve($n0; $p0; $r): (reduce range(0;44) as $i ({lo:0.001, hi:(3*$n0+30)}; ((.lo+.hi)/2) as $m | if nbsf($n0;$m;$r) < $p0 then .lo = $m else .hi = $m end) | (.lo+.hi)/2); [2,4,8,16,32,48,64,128,256,512] as $G | group_by([.fam,.on0,.op0]) | map(.[0] as $h | ($G | map(. as $r | {r:$r, mu:solve($h.on0; $h.op0; $r)})) as $M | .[] | . as $L | {t,sd,src,d,fam,cls,a,b,mid,y,n,on0,op0,mu0:.mu,pinv0:.pinv,g:(.t|split("-")[1]), pr:($M | map((nbsf($L.n; .mu; .r)) as $q | {key:(.r|tostring), value:(if $L.sd == "yes" then $q else 1-$q end)}) | from_entries)}) | .[]' /workspace/master-betting/research/claude_architect/reports/CLA-659_scripts/e1_legs_asof.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-684_scripts/w1_pr.jsonl
```

Check: 8,307 rows. With the frozen r and shifts, the result equals CLA-659 `pinv` to within 1.2e-5 (max abs difference).

### 2. Expanding-window parameters -> `w1_params.json`

```
jq -s -c 'def lg: (./(1-.))|log; def sg: 1/(1+(-.|exp)); def clip: [[., 0.000001]|max, 0.999999]|min; . as $A | ["2","4","8","16","32","48","64","128","256","512"] as $G | ["2026-12-21","2026-12-22","2026-12-23","2026-12-25","2026-12-26","2026-12-27"] | map(. as $D | ($A|map(select((.src=="trk" or .src=="d26") and .b != null and (.a - .b) <= 0.0501 and .d < $D))) as $T | (["points","rebounds","assists","threes"] | map(. as $f | ($T|map(select(.fam==$f))) as $F | {key:$f, value:($G | min_by(. as $r | $F|map(pow(.y - .pr[$r];2))|add/length))}) | from_entries) as $R | (["yes","no"] | map(. as $s | ($T|map(select(.sd==$s)) | map(. as $x | {y:$x.y, z:($x.pr[$R[$x.fam]]|clip|lg)})) as $S | {key:$s, value:(reduce range(0;12) as $i (0; . as $c | ($S|map((.z+$c)|sg)) as $q | (reduce range(0;$S|length) as $j ({g:0,h:0}; .g += ($q[$j]-$S[$j].y) | .h += ($q[$j]*(1-$q[$j])))) as $gh | $c - $gh.g/$gh.h)|.*10000|round/10000)}) | from_entries) as $SH | {D:$D, ntrain:($T|length), nfam:(["points","rebounds","assists","threes"]|map(. as $f | $T|map(select(.fam==$f))|length)), r:$R, sh:$SH})' /workspace/master-betting/research/claude_architect/reports/CLA-684_scripts/w1_pr.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-684_scripts/w1_params.json
```

Check: the Dec 21 row has ntrain 1,972, families 529/572/378/493, r {8, 48, 256, 512}, and shifts −0.2472/+0.2737. The Dec 27 row (forward v2 parameters) has r {8, 32, 512, 512} and shifts −0.1755/+0.1240.

### 3. Apply the per-date parameters -> `w1_wf.jsonl`

```
jq -n -c 'def lg: (./(1-.))|log; def sg: 1/(1+(-.|exp)); def clip: [[., 0.000001]|max, 0.999999]|min; input as $P | ($P|map({key:.D, value:.})|from_entries) as $M | inputs | select(.d >= "2026-12-21") | $M[.d] as $p | . + {pwf:((.pr[$p.r[.fam]]|clip|lg) + $p.sh[.sd] | sg)} | del(.pr)' /workspace/master-betting/research/claude_architect/reports/CLA-684_scripts/w1_params.json /workspace/master-betting/research/claude_architect/reports/CLA-684_scripts/w1_pr.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-684_scripts/w1_wf.jsonl
```

### 4. Analyses on `w1_wf.jsonl`

The full programs are the ones run in the CLA-684 session. Their common pieces:
- **Placed set:** `src` is `plc` or `p26`, with `unique_by([.t,.sd])`.
- **Tracked set:** not placed, with `.b != null and (.a - .b) <= 0.0501`.
- **Veto:** `.pwf <= .a - 0.03` within `0.90 <= .a < 0.96`. The frozen version uses `.pinv0`.
- **Game-clustered SE of a mean:** `sqrt(sum over games of (sum of (y − mean))²) / n`. The difference SE is `sqrt(se_v² + se_k²)`.
- **Game-block bootstrap:** 2,000 draws of games with replacement. The generator is Park–Miller, `s = (s*16807) % 2147483647`, seed 12345, with index `floor(s/2147483647 * G)`.

Check values:
- Placed `*PROT` YES 90c+, frozen: vetoed 89/113, kept 184/196 (this replicates CLA-659).
- Walk-forward 90c+: 75/96 against 198/213.
- Walk-forward 90–96c: 59/80 against 145/160, −16.9 pp, z −2.78. The bootstrap CI is −27.4 to −6.3, and 17 legs flip to kept (14 of them hit).
- Placed NO ceilings 90–96c: 32/35 against 154/166 (z −0.29). Placed standard YES: 13/15 against 15/17.
- Tracked tight: NO ceilings 40/50 against 493/526 (z −2.40), standard YES 38/49 against 266/287 (z −2.07).
- Brier, placed `*PROT` 90c+ (309 legs): ask 0.10320, book 0.10509, min(ask, book) 0.10510.
- 96c+: the veto would fire on 25 placed and 10 tracked legs, and all of them hit.

### 5. Ticket replay (tl.jsonl, Dec 21–25)

```
cat /workspace/master-betting/research/claude_architect/reports/CLA-684_scripts/w1_wf.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-177_scripts/tl.jsonl | jq -n -c 'reduce inputs as $r ({v:{}, tk:{}}; if ($r|has("pwf")) then (if ($r.src=="plc" and $r.cls=="prot_yes" and $r.a >= 0.90 and $r.a < 0.96) then .v[$r.t+":"+$r.sd] = ($r.pwf <= $r.a - 0.03) else . end) elif (($r.d // "") >= "2026-12-21" and ($r.d // "") <= "2026-12-25") then .tk[$r.tk] += [{m:$r.m, s:$r.s, o:$r.o, st:$r.stake, a:$r.a}] else . end) | .v as $V | .tk | to_entries | map(.value) | map(select(all(.[]; .o=="hit" or .o=="miss"))) | map({won:all(.[]; .o=="hit"), nv:(map(select($V[.m+":"+.s]==true))|length), nvm:(map(select($V[.m+":"+.s]==true and .o=="miss"))|length), nm:(map(select(.o=="miss"))|length), st:.[0].st}) | {tickets:length, with_v:(map(select(.nv>0))|length), won_with_v:(map(select(.nv>0 and .won))|length), without_v:(map(select(.nv==0))|length), won_without:(map(select(.nv==0 and .won))|length), lost_only_by_v:(map(select(.nv>0 and .nm>0 and .nm==.nvm))|length)}'
```

Check: 72 tickets; 28 with a vetoed leg ($42.48), 0 won; 44 without, 4 won; 0 lost only by vetoed legs.

### 6. NCAAB tail totals -> `w5_ncaab_tail.jsonl`

```
jq -s -c '. as $A | ($A|group_by(.g)|map({g:.[0].g,d:.[0].d,r:(.[0].tot-.[0].to)})) as $GM | ($A|map(.d)|unique) as $D | ($D|map(. as $d | ($GM|map(select(.d < $d))|map(.r)) as $R | {key:$d, value:(if ($R|length) < 60 then null else {m:($R|add/length), s:((($R|map(.*.)|add/length) - pow($R|add/length;2))|sqrt), n:($R|length)} end)})|from_entries) as $P | $A | map(select($P[.d] != null)) | map(. as $L | $P[.d] as $p | ((($L.k-0.5) - ($L.to+$p.m))/$p.s) as $z | (1 - 0.5*(1+(($z/1.41421356)|erf))) as $py | {l,g,d,sd,y,hm,hw,hh,fm,lm,lw,k,to,tc,al,pm:$p.m,ps:$p.s,pn:$p.n,pbk:(if $L.sd == "yes" then $py else 1-$py end)}) | .[]' /workspace/master-betting/research/claude_architect/reports/CLA-643_scripts/nc643.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-684_scripts/w5_ncaab_tail.jsonl
```

Check: 5,675 legs over 16 dates, starting Dec 6. At 90–96c (tight, `hh ≥ 1`): vetoed 217 at a 93.1% hit, kept 1,179 at 92.2%, z +0.41.

### 7. NHL points (CLA-566 `nhl_book_legs.jsonl`)

The walk-forward logistic NO shift is +0.705 for Dec 21 and +0.561 for Dec 26. The veto fires on 0 of 54 legs at 90–96c.

## Traps

- `x | av(.a) // null | r3` fails on empty groups; define `r3` to pass null through.
- Calling `fit()` on an empty side (NHL YES has 1 leg) divides by zero; return 0 below 20 legs.
- Deduplicating after the 90c+ filter, rather than after the 90–96c filter, puts 2 placed legs with several asks in different bands (238 against 240 legs).
- `w1_pr.jsonl` drops `osnap` and `qt`. CLA-659's e1 file appears to have applied the as-of check for placed Dec 21–25 legs already: the frozen split reproduces CLA-659's 89/113 against 184/196 exactly without any extra filter.
