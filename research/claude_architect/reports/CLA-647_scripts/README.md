# CLA-647 scripts

Report: `../cla-647_live_and_sharp_market_integration_not_done.md`. Research only. Run on December 28, 2026, 06:16–06:50 PT.

- In this runner, `python3` required approval, which I did not get. So every number came from the inline one-line `jq` passes below. `cla647_steam_tail_gate.py` is a prototype and was **not executed**.
- No SQLite database, no parquet file and no `-wal`/`-shm` file was opened. Every input row was filtered to `d < "2026-12-27"`, so the holdout stays sealed.
- `R` below means `/workspace/master-betting/research/claude_architect/reports`. Type the path out, because the runner refuses shell variables.

## Inputs (all existing sibling extracts)

| File | Rows used | Content |
|---|---|---|
| `R/CLA-113_scripts/games_{mlb,nba,ncaab,ncaaf,nhl}.jsonl` | 10,112 MLB, 222 NBA, 1,766 NCAAB, 165 NCAAF, 40 NHL test games | Open total `to`, close total `tc`, final total `ft` (DraftKings for basketball and football; consensus expected total for MLB; ESPN implied for NHL) |
| `R/CLA-627_scripts/ht627.jsonl` | 1,114 NCAAB and 173 NBA test games | `tc`, `to`, `ft`, first-half points `s1`, OT flag |

The CLA-113 NFL table has only 35 games with an open total, so the NFL is excluded from T1. See the report, section 6.

## Files

- `t1_events.jsonl` (123,050 rows). T1 event rows `{sp,g,d,b,nb,k,side,y,N,E,EC,NB,s,r,sig,ss}`: N is the fixed-SD Normal, E the unconditional empirical CDF, EC the empirical CDF conditional on the steam bucket, and NB a Normal with the bucket's mean and SD.
- `res_t1_cells.jsonl`: T1 cells by sport × side × steam bucket.
- `t1b_events.jsonl` (61,525 game × k rows). T1b event rows `{sp,g,d,b,k,rho,lv,N,yu,yd,Eu,Ed,ESu,ESd,ELu,ELd}`: ES is E rescaled by the bucket dispersion ratio rho, and EL is E on level-scaled residuals `r/sqrt(tc/mean_tc)`.
- `res_t1b_arms.jsonl`: T1b arm comparisons by sport.
- `t2_halftime_events.jsonl` (14,419 rows): halftime events with arms N (fitted projection plus Normal), N0 (naive `tc/2` plus Normal), E (fitted projection plus empirical CDF) and B (0.65 E + 0.35 N).
- `res_t2_cells.jsonl`: T2 cells by sport × side × band.
- `cla647_steam_tail_gate.py`: prototype shadow gate (not executed).

## T1 build (steam-conditioned tail map, walk-forward)

Folds are calendar months for MLB (`fk`) and ISO-week bins for the other sports. Each fold trains only on strictly earlier folds. Burn-in is 200 training games (MLB, NCAAB) or 80 (others). The steam bucket is `u` if `s > 0.75·RMS(s)` on the training data, `d` if `s < −0.75·RMS(s)`, and `f` otherwise.

```
cat R/CLA-113_scripts/games_mlb.jsonl R/CLA-113_scripts/games_nba.jsonl R/CLA-113_scripts/games_ncaab.jsonl R/CLA-113_scripts/games_ncaaf.jsonl R/CLA-113_scripts/games_nhl.jsonl | jq -c -n 'def Phi(x): 0.5*(1+((x/1.4142135623730951)|erf)); [inputs | select(.to != null and .tc != null and .ft != null and .d < "2026-12-27") | . + {s: (.tc - .to), r: (.ft - .tc), w: (if .sp == "mlb" then .fk else ((.d + "T00:00:00Z")|fromdateiso8601/604800|floor|tostring) end)}] | group_by(.sp)[] | (if .[0].sp == "mlb" or .[0].sp == "ncaab" then 200 else 80 end) as $B | (group_by(.w) | sort_by(.[0].d)) as $F | range(1; $F|length) as $i | ([$F[0:$i][][]]) as $tr | select(($tr|length) >= $B) | ($tr|length) as $n | (($tr|map(.r*.r)|add/$n)|sqrt) as $sig | (($tr|map(.s*.s)|add/$n)|sqrt) as $ss | def bk(s): if s > 0.75*$ss then "u" elif s < -0.75*$ss then "d" else "f" end; ($tr|map(.b2 = bk(.s))) as $trb | ([ (1.25,1.5,1.75,2,2.5) as $k | ($k*$sig) as $t | ("u","f","d") as $b | ($trb|map(select(.b2 == $b))) as $tb | ($tb|length) as $nb | (if $nb>0 then ($tb|map(.r)|add/$nb) else 0 end) as $mb | (if $nb>1 then ((($tb|map((.r-$mb)*(.r-$mb))|add)/($nb-1))|sqrt) else $sig end) as $sb | {key: ($b + ($k|tostring)), value: {t:$t, nb:$nb, Eu: ((($trb|map(select(.r < $t))|length)+0.5)/($n+1)), Ed: ((($trb|map(select(.r > -$t))|length)+0.5)/($n+1)), ECu: ((($tb|map(select(.r < $t))|length)+0.5)/($nb+1)), ECd: ((($tb|map(select(.r > -$t))|length)+0.5)/($nb+1)), NBu: Phi(($t-$mb)/$sb), NBd: (1-Phi((-$t-$mb)/$sb))}} ] | from_entries) as $P | $F[$i][] as $g | bk($g.s) as $b | (1.25,1.5,1.75,2,2.5) as $k | $P[$b + ($k|tostring)] as $p | ({side:"up", y: (if $g.r < $p.t then 1 else 0 end), E:$p.Eu, EC:$p.ECu, NB:$p.NBu}, {side:"dn", y: (if $g.r > -$p.t then 1 else 0 end), E:$p.Ed, EC:$p.ECd, NB:$p.NBd}) | . + {sp:$g.sp, g:$g.g, d:$g.d, b:$b, nb:$p.nb, k:$k, N: Phi($k), s:$g.s, r:$g.r, sig:$sig, ss:$ss}' > R/CLA-647_scripts/t1_events.jsonl
```

T1b is the same skeleton. It replaces the per-bucket table with sorted training residual arrays `$rs` (raw) and `$rl` (`r/sqrt(tc/mean_tc)`), and counts them with `def clt(a; t): (a|bsearch(t)) as $i | if $i < 0 then (-1 - $i) else $i end;`. Then `ESu = (clt($rs; t/rho_b)+0.5)/(n+1)` and `ELu = (clt($rl; t/sqrt(tc_g/mean_tc))+0.5)/(n+1)`; the down side uses `n − clt(…; −t…)`. The full body is in the report, section 3.2. A first version that ran `map(select())` per test game timed out after more than 10 minutes, so use `bsearch`.

## T2 build (halftime projection plus shape, walk-forward by week)

```
jq -c -s 'def Phi(x): 0.5*(1+((x/1.4142135623730951)|erf)); def clt(a; t): (a|bsearch(t)) as $i | if $i < 0 then (-1 - $i) else $i end; def det3(m): m[0][0]*(m[1][1]*m[2][2]-m[1][2]*m[2][1]) - m[0][1]*(m[1][0]*m[2][2]-m[1][2]*m[2][0]) + m[0][2]*(m[1][0]*m[2][1]-m[1][1]*m[2][0]); def repl(m; v; i): [range(3) as $r | m[$r] | .[i] = v[$r]]; map(select(.d < "2026-12-27" and .s1 != null and .ft != null and .tc != null and .to != null) | . + {rem: (.ft - .s1), w: ((.d + "T00:00:00Z")|fromdateiso8601/604800|floor)}) | group_by(.sp)[] | (if .[0].sp == "ncaab" then 200 else 60 end) as $B | (group_by(.w)|sort_by(.[0].w)) as $F | range(1; $F|length) as $i | ([$F[0:$i][][]]) as $tr | select(($tr|length) >= $B) | ($tr|length) as $n | ($tr|map([1, .tc, .s1])) as $X | [range(3) as $a | [range(3) as $b | ($X|map(.[$a]*.[$b])|add)]] as $M | [range(3) as $a | ([$X, ($tr|map(.rem))] | transpose | map(.[0][$a]*.[1]) | add)] as $v | det3($M) as $D | [range(3) as $c | det3(repl($M; $v; $c))/$D] as $beta | ($tr|map(.rem - ($beta[0] + $beta[1]*.tc + $beta[2]*.s1))|sort) as $es | (($es|map(.*.)|add/($n-3))|sqrt) as $se | ($tr|map(.rem - .tc/2)) as $e0 | ($e0|add/$n) as $m0 | (($e0|map(.*.)|add/$n)|sqrt) as $s0 | $F[$i][] as $g | ($beta[0] + $beta[1]*$g.tc + $beta[2]*$g.s1) as $pr | range(-30; 46; 3) as $j | (($g.tc|floor) + 0.5 + $j) as $X | ($X - $g.s1 - $pr) as $z | ($X - $g.s1 - $g.tc/2) as $z0 | ({side:"no_over", y:(if $g.ft < $X then 1 else 0 end), N:Phi($z/$se), N0:Phi($z0/$s0), E:((clt($es;$z)+0.5)/($n+1))}, {side:"yes_over", y:(if $g.ft > $X then 1 else 0 end), N:(1-Phi($z/$se)), N0:(1-Phi($z0/$s0)), E:(($n - clt($es;$z)+0.5)/($n+1))}) | select(.N >= 0.85 and .N <= 0.995) | . + {sp:$g.sp, g:$g.g, d:$g.d, j:$j, st:($g.tc - $g.to), ot:$g.ot, e:($g.rem - $pr), se:$se, b0:$beta[0], b1:$beta[1], b2:$beta[2], B:(0.65*.E + 0.35*.N)}' R/CLA-627_scripts/ht627.jsonl > R/CLA-647_scripts/t2_halftime_events.jsonl
```

## Scorer (shared)

The date-clustered mean and z of a per-event difference:
`def dz(f): (map(f)|add/length) as $m | ((group_by(.d)|map((map(f)|add) - (length*$m))|map(.*.)|add|sqrt)/length) as $se | {m: $m, z: ($m/$se)};`
Brier differences are `dz(bs(arm;y) - bs(N;y))` with `def bs(p; y): (p-y)*(p-y);`.
