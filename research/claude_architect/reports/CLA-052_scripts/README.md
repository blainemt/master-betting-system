# CLA-052 reproducibility: jq programs behind the report's measured numbers

All read-only. Run from the repo root. The parallel runner refuses `jq -f`, `--slurpfile`, comment lines inside a quoted program and `sort -k`, so each program is pasted inline and inputs are concatenated with `cat`. No program opens a database.

## A. Feed age by book (report §1.4)

```
jq -r '.timestamp as $ts | ($ts|fromdateiso8601) as $t | [.data[] | select(.commence_time > $ts) | .bookmakers[] | {b:.key, a:($t - (.last_update|fromdateiso8601))}] | group_by(.b) | map({b:.[0].b, n:length, min:(map(.a)|min), med:(map(.a)|sort|.[(length/2|floor)]), max:(map(.a)|max)}) | sort_by(.med) | .[] | [.b,.n,.min,.med,.max] | @tsv' data/odds_api_historical/_probes/probe_nba_game.json
```

Output columns: book, pregame events, min / median / max age in seconds. Min = max for every book, which is how §1.4 concludes the stamp is a per-book sweep time.

## B. Kalshi pregame move vs outcome (report §1.1, §1.2)

Output rows: `label, bucket, n, clusters, first_mid, last_mid, hit, hit-first, se, hit-last, se, mean_hours_first_to_last, mean_hours_last_to_tip`. SE is cluster-robust on the Kalshi event field.

```
cat research/forward_tracker/results.jsonl research/forward_tracker/log.jsonl | jq -n -r '
def ep: (.[0:19] + "Z") | fromdateiso8601;
def r4: (. * 10000 | round) / 10000;
def bk: (. * 1000 | round) as $m | if $m <= -50 then "1_drop>=5c" elif $m <= -20 then "2_drop2-5c" elif $m < 20 then "3_flat" elif $m < 50 then "4_rise2-5c" else "5_rise>=5c" end;
def stats:
  length as $n
  | (map(.hit)|add/$n) as $h | (map(.fm)|add/$n) as $fm | (map(.lm)|add/$n) as $lm
  | (map(.hit - .lm)|add/$n) as $rl | (map(.hit - .fm)|add/$n) as $rf
  | (group_by(.e) | map({sl:(map(.hit - .lm - $rl)|add), sf:(map(.hit - .fm - $rf)|add)})) as $c
  | [$n, ($c|length), ($fm|r4), ($lm|r4), ($h|r4), ($rf|r4), ((($c|map(.sf*.sf)|add)|sqrt)/$n|r4), ($rl|r4), ((($c|map(.sl*.sl)|add)|sqrt)/$n|r4), (map(.hrs)|add/$n|r4), (map(.lead)|add/$n|r4)];
reduce inputs as $r ({legs:{}, R:{}};
    if $r.leg == null then (if $r.result != null then .R[$r.ticker] = $r.result else . end)
    elif ($r.ask != null and $r.bid != null and ($r.logged_at < $r.tip) and (($r.ask - $r.bid) <= 0.0501)) then
      (($r.ask + $r.bid)/2) as $mid
      | (.legs[$r.leg]) as $L
      | if $L == null then
          .legs[$r.leg] = {s:$r.sport, m:$r.market, e:$r.event, tk:$r.ticker, sd:$r.side, fm:$mid, ft:$r.logged_at, lm:$mid, lt:$r.logged_at, tip:$r.tip, n:1}
        else
          .legs[$r.leg] = ($L + {lm:$mid, lt:$r.logged_at, n:($L.n + 1)})
        end
    else . end)
| . as $S
| ( [ $S.legs[] | select(.n >= 2) | . + {res: $S.R[.tk]} | select(.res == "yes" or .res == "no")
      | . + {hit: (if .res == .sd then 1 else 0 end), d: (.lm - .fm), hrs: (((.lt|ep) - (.ft|ep))/3600), lead: (((.tip|ep) - (.lt|ep))/3600)} ] as $A
    | (["LEGS_total", ($S.legs|length), "results", ($S.R|length), "graded_n>=2", ($A|length)] | @tsv),
      ( $A | group_by(.d|bk) | .[] | (["ALL", (.[0].d|bk)] + stats) | @tsv ),
      ( $A | group_by(.s) | .[] | group_by(.d|bk) | .[] | ([.[0].s, (.[0].d|bk)] + stats) | @tsv ),
      ( $A | map(select(.fm >= 0.80 and .fm < 0.95)) | group_by(.d|bk) | .[] | (["FM80-95", (.[0].d|bk)] + stats) | @tsv )
  )
'
```

Assumptions: the log is in time order (append-only), all timestamps carry the same UTC offset (string comparison of `logged_at` and `tip`), and `ask`/`bid` are quoted on the leg's own side.

## C. Multi-book prop moves, one NBA game, four snapshots (report §1.3)

Slopes are assumed values (probability per unit of line): points 0.053, rebounds 0.125, assists 0.16, threes 0.30.

```
cat data/odds_api_historical/_probes/probes/open_*.json data/odds_api_historical/_probes/probe_nba_event.json | jq -s -r '
def imp: if . < 0 then (-.)/((-.)+100) else 100/(.+100) end;
def r4: (. * 10000 | round) / 10000;
def ab: if . < 0 then -. else . end;
def q(f): (sort) as $s | ($s|length) as $n | if $n == 0 then null else $s[(($n - 1) * f | floor)] end;
def slope: {"player_points":0.053,"player_rebounds":0.125,"player_assists":0.16,"player_threes":0.30};
def quotes: [ .data.bookmakers[] | .key as $b | .markets[] | select(.key|startswith("player_")) | select(.key|endswith("_alternate")|not) | .key as $m
   | (.outcomes | group_by(.description)[] | select(length==2)
      | (map(select(.name=="Over"))[0]) as $o | (map(select(.name=="Under"))[0]) as $u
      | select($o != null and $u != null and $o.point == $u.point)
      | {k: ($b+"|"+$m+"|"+$o.description), b:$b, m:$m, pl:$o.description, line:$o.point, p: (($o.price|imp)/(($o.price|imp)+($u.price|imp))), hold: (($o.price|imp)+($u.price|imp)-1)}) ];
(map(.timestamp)) as $T
| map(quotes) as $Q
| (["SNAP_TS"] + $T | @tsv),
  (["N_QUOTES"] + ($Q|map(length)) | @tsv),
  ( $Q[3] | group_by(.b) | .[] | ["HOLD_T-10m", .[0].b, length, (map(.hold)|add/length|r4)] | @tsv ),
  ( range(0;3) as $i
    | ($Q[$i] | map({key:.k, value:.}) | from_entries) as $A
    | [ $Q[$i+1][] | . as $n | $A[.k] as $o | select($o != null) | {b:$n.b, m:$n.m, pl:$n.pl, dl: ($n.line - $o.line), dp: ($n.p - $o.p), dq: (($n.p - $o.p) + (slope[$n.m]) * ($n.line - $o.line))} ] as $P
    | (["PAIR", $i, "n", ($P|length), "line_changed", ($P|map(select(.dl != 0))|length), "med_absdq", ($P|map(.dq|ab)|q(0.5)|r4), "p90_absdq", ($P|map(.dq|ab)|q(0.9)|r4), "ge3pp", ($P|map(select((.dq|ab) >= 0.03))|length), "ge5pp", ($P|map(select((.dq|ab) >= 0.05))|length)] | @tsv),
      ( [ $P | group_by(.m + "|" + .pl) | .[] | {key:(.[0].m + "|" + .[0].pl), nb:length, up:(map(select(.dq >= 0.015))|length), dn:(map(select(.dq <= -0.015))|length), med:(map(.dq)|q(0.5))} ] as $G
        | (["PM", $i, "player_markets", ($G|length), "nb>=4", ($G|map(select(.nb >= 4))|length),
            "coord_k3", ($G|map(select(.nb >= 4 and (([.up,.dn]|max) >= 3) and (([.up,.dn]|min) <= 1)))|length),
            "coord_k3_med3pp", ($G|map(select(.nb >= 4 and (([.up,.dn]|max) >= 3) and (([.up,.dn]|min) <= 1) and ((.med|ab) >= 0.03)))|length),
            "coord_k4", ($G|map(select(.nb >= 5 and (([.up,.dn]|max) >= 4) and (([.up,.dn]|min) <= 1)))|length)] | @tsv),
          ( $G | map(select(.nb >= 4 and (([.up,.dn]|max) >= 3) and (([.up,.dn]|min) <= 1) and ((.med|ab) >= 0.03))) | sort_by(-(.med|ab)) | .[0:8][] | ["TOP", $i, .key, .nb, .up, .dn, (.med|r4)] | @tsv ) )
  )
'
```

## D. De-vig sensitivity, rung transfer, worked examples, chance-alarm rates (report §5.2, §6.2, §7.3)

```
jq -n -r '
def r4: (. * 10000 | round) / 10000;
def pdf: (-(. * .)/2 | exp) / 2.5066282746;
def Phi: . as $x | (if $x < 0 then -$x else $x end) as $a | (1/(1+0.2316419*$a)) as $t
  | (1 - ($a|pdf) * ($t*(0.319381530 + $t*(-0.356563782 + $t*(1.781477937 + $t*(-1.821255978 + $t*1.330274429)))))) as $c
  | if $x < 0 then 1 - $c else $c end;
def bis(f; $lo; $hi; $target): reduce range(0;60) as $i ([$lo,$hi]; ((.[0]+.[1])/2) as $m | if (($m|f) < $target) then [$m, .[1]] else [.[0], $m] end) | (.[0]+.[1])/2;
def pois_ge($k): . as $mu | 1 - ((-$mu|exp) * (reduce range(0;$k) as $j ({s:0,t:1}; .s += .t | .t = .t * $mu / ($j+1)) | .s));
def choose($n;$k): reduce range(0;$k) as $i (1; . * ($n-$i)/($i+1));
def bintail($n;$k;$p): [range($k;$n+1) | . as $j | choose($n;$j) * pow($p;$j) * pow(1-$p;$n-$j)] | add;
( (0.55,0.70,0.85,0.92,0.95) as $qf | (0.025,0.045,0.065) as $h | (1 + $h - $qf) as $qd
    | ($qf/($qf+$qd)) as $prop
    | (bis( . as $k | pow($qf;$k) + pow($qd;$k) | -. ; 1; 3; -1)) as $k
    | (bis( . as $c | (1/(1+((1-$qf)/$qf)*($c|exp))) + (1/(1+((1-$qd)/$qd)*($c|exp))) | -. ; 0; 3; -1)) as $c
    | ["DEVIG", $qf, $h, ($prop|r4), (pow($qf;$k)|r4), ($qf - $h/2|r4), (1/(1+((1-$qf)/$qf)*($c|exp))|r4)] | @tsv ),
( (0.60,0.70,0.75,0.80,0.85,0.90,0.93,0.95,0.97) as $p | (bis(Phi; 0; 4; $p)) as $z | ["TRANSFER", $p, ($z|r4), (($z|pdf)/(0|pdf)|r4)] | @tsv ),
( [24.5, 23.5] | map(. as $mu | [((($mu-9.5)/7.5)|Phi|r4), ((($mu-14.5)/7.5)|Phi|r4), ((($mu-19.5)/7.5)|Phi|r4)]) | ["POINTS_10_15_20", .[0][], .[1][]] | @tsv ),
( [0.50, 0.42] | map(. as $t | bis(pois_ge(3); 0.1; 10; $t)) | ["THREES_mu", (.[0]|r4), (.[1]|r4), "P1+", (.[0]|pois_ge(1)|r4), (.[1]|pois_ge(1)|r4), "P2+", (.[0]|pois_ge(2)|r4), (.[1]|pois_ge(2)|r4)] | @tsv ),
( (0.02,0.05,0.10) as $p | ["BINOM_n7", $p, "k>=3", bintail(7;3;$p), "k>=4", bintail(7;4;$p)] | @tsv )
'
```

DEVIG columns: raw favourite implied, hold, proportional, power, additive, logit shift. BINOM is the one-direction probability; the report doubles it for two directions.

## E. Credit budget (report §4.3)

```
jq -n -r '
{feat_day: ((720+480+120)*3), feat_idle_day: (288*3)} as $F
| {nba: (36*12 + 54*5 + 18*7 + 90*5 + 18*7), nhl: (36*7 + 54*3 + 18*4 + 90*3 + 18*4), nfl: (48*14 + 36*14 + 54*7 + 18*7 + 90*7 + 18*7), ncaab: (18*2 + 30*2 + 30*2), ncaaf: (48*5 + 36*5 + 54*3 + 18*2 + 90*3 + 18*2)} as $E
| {nba: (78/12*30), nhl: (65/12*30), nfl: 69, ncaab: (373/12*30), ncaaf: 40} as $N
| {nba: (75*7*120), nhl: (75*4*90), nfl: (96*7*40), ncaab: (60*2*150), ncaaf: (105*2*20)} as $L
| ($F.feat_day * 122 + $F.feat_idle_day * 28) as $feat
| ([$E.nba*$N.nba, $E.nhl*$N.nhl, $E.nfl*$N.nfl, $E.ncaab*$N.ncaab, $E.ncaaf*$N.ncaaf]) as $P
| ($L|[.[]]|add) as $live
| (15*12*40*30) as $burst
| (["feat_day", $F.feat_day, "feat_month", $feat] | @tsv),
  (["per_event", $E.nba, $E.nhl, $E.nfl, $E.ncaab, $E.ncaaf] | @tsv),
  (["props_month"] + ($P|map(round)) + [($P|add|round)] | @tsv),
  (["live_month", $live, "burst_cap", $burst, "TOTAL", ($feat + ($P|add) + $live + $burst | round)] | @tsv),
  (["pilot", (((840+120)*3) * 122 + $F.feat_idle_day * 28 + $P[0] + $P[1] | round)] | @tsv)
'
```
