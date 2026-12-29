# CLA-034 reproduction notes

Run from the repo root. Paste each program inline into `jq` (the runner denies `jq -f` and Python).

## 1. Panel

```
jq -c 'select(.row_type=="leg_grades") | .legs[] | select(.outcome=="hit" or .outcome=="miss") | {k:(.market_ticker+"|"+.side), t:.market_ticker, s:.side, y:(if .outcome=="hit" then 1 else 0 end), m:.model_p, c:.p_cal, a:.side_ask, sp:.sport_from_series, se:.series}' data/real_kalshi_combos.jsonl > legs_raw.jsonl

jq -s -c 'def mon: {"JAN":"01","FEB":"02","MAR":"03","APR":"04","MAY":"05","JUN":"06","JUL":"07","AUG":"08","SEP":"09","OCT":"10","NOV":"11","DEC":"12"}; group_by(.k) | map((map(select(.c!=null))[0] // .[0]) as $r | (($r.t|capture("-(?<yy>[0-9]{2})(?<mm>JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)(?<dd>[0-9]{2})(?<rest>[^-]*)")) // null) as $d | select($d!=null) | {d:("20"+$d.yy+"-"+mon[$d.mm]+"-"+$d.dd), g:($d.yy+$d.mm+$d.dd+$d.rest), t:$r.t, s:$r.s, sp:$r.sp, se:$r.se, y:$r.y, m:$r.m, c:$r.c, a:$r.a}) | sort_by(.d) | .[]' legs_raw.jsonl > legs.jsonl
```

The ledger is append-only and growing, so counts will move on a re-run.

## 2. E-values with game blocks (report 2.5)

```
jq -s -c 'def band(p): if p<0.8 then "lt80" elif p<0.85 then "80-85" elif p<0.9 then "85-90" elif p<0.95 then "90-95" else "95+" end; def ev(d): group_by([.d,.g]) | map({z:((map(.y-.a)|add)/length), p:((map(.a)|add)/length), w:([1,(length/3)]|min)}) as $B | [0.1,0.25,0.5,0.75,1] | map(. as $l | reduce $B[] as $b (0; . + ((1 + $l*$b.w*($b.z+d)/($b.p-d))|log))) | (map(exp)|add/length*10|round/10); map(select(.a!=null and .a>=0.8)) | . as $all | ($all|group_by([.sp,band(.a)])|map(select(length>=150))|map({k:(.[0].sp+":"+band(.[0].a)), e2:ev(0.02), e3:ev(0.03), e5:ev(0.05)})[]), ($all|group_by(.sp)|map(select(length>=150))|map({k:(.[0].sp+":all80+"), e2:ev(0.02), e3:ev(0.03), e5:ev(0.05)})[])' legs.jsonl
```

## 3. Detector replay (report 3.5, day blocks, SR form)

```
jq -s -c 'def det(f; d0): group_by(.d) | map({d:.[0].d, z:((map(.y - f)|add)/length), p:((map(f)|add)/length)}) as $B | reduce $B[] as $b ({M:[0,0,0,0,0], max:0}; .M = ([.M, [0.25,0.5,1,2,4]] | transpose | map(.[0] as $m | ([.[1], 0.9/(1-$b.p+d0)]|min) as $l | ($m+1)*(1-$l*($b.z+d0)))) | ((.M|add)/5) as $v | .max=([.max,$v]|max)) | {blocks:($B|length), final:((.M|add)/5), max}; map(select(.a!=null)) | group_by(.sp) | map({sp:.[0].sp} + det(.a; 0.01))[]' legs.jsonl
```

## 4. Peeking dynamic program (report 2.3)

```
jq -c 'def lb(k;n): 1.959964 as $z | (k/n) as $h | (1+$z*$z/n) as $d | (($h+$z*$z/(2*n))/$d) - ($z*((($h*(1-$h)/n)+$z*$z/(4*n*n))|sqrt)/$d); def pmf(n;q): (reduce range(1;n+1) as $i ([0]; . + [.[-1]+($i|log)])) as $L | [range(0;n+1) as $j | (($L[n]-$L[$j]-$L[n-$j] + $j*(q|log) + (n-$j)*((1-q)|log))|exp)]; . as $p | 80 as $w | (0.86,0.88,0.90,0.92) as $q | pmf($w;$q) as $f | reduce range(1;27) as $t ({s:[[1,0,0]], ever:0, rev:0, look:[]}; ($t*$w) as $n | (first(range(($n*0.85)|floor; $n+1) | select(lb(.;$n) >= $p-0.02)) // ($n+1)) as $k | .s as $s | ($s|length) as $len | [range(0; $n+1) as $j | reduce range(([0,$j-$len+1]|max); ([$w,$j]|min)+1) as $a ([0,0,0]; $s[$j-$a] as $c | $f[$a] as $m | [.[0]+$c[0]*$m, .[1]+$c[1]*$m, .[2]+$c[2]*$m])] as $N | .ever += ([$N[$k:][] | .[0]-.[2]] | add // 0) | .rev += ([$N[:$k][] | .[1]] | add // 0) | .s = [range(0;$n+1) as $j | $N[$j] as $c | if $j>=$k then [$c[0],$c[0],$c[0]] else [$c[0],0,$c[2]] end] | .look += [([.s[][1]]|add)]) | {true_q:$q, ever:.ever, wk13:.look[12], wk26:.look[25], revocations:.rev}' <<< '0.9'
```

State per success count: [total mass, mass currently certified, mass ever certified].

## 5. Other tables

The clustered-gap, weekly certification, recalibration (2-parameter ridge Newton), sample-size and detection-delay tables were computed with inline `jq` programs over `legs.jsonl`; their definitions are stated in full in the report (sections 2.2-2.4, 3.3-3.5).
