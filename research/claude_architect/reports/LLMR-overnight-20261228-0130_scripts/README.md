# Scripts for llmr-overnight_improvement-20261228-0130

Run from `/workspace/master-betting`. These programs only read files. None of them opens a database, and every outcome they use is from a game dated Dec 26 or earlier.

## A2. Hit minus ask for placed YES legs, by *PROT flag, ask band and half, clustered by game

```bash
jq -n -r '
def stats: (length) as $n | (add/$n) as $m | (if $n>1 then ([.[]|(.-$m)*(.-$m)]|add/($n-1)) else 0 end) as $v | {G:$n, mean:$m, t:(if $v>0 then $m/(($v/$n)|sqrt) else null end)};
[inputs | select(.row_type=="leg_grades") | .legs[] | select(.outcome=="hit" or .outcome=="miss") | select(.side_ask!=null)
 | (.market_ticker|split("-")) as $p | ($p[1][0:7]) as $d
 | select($d|test("^26(NOV|DEC)")) | select(($d|test("^26DEC")|not) or (($d[5:7]|tonumber) <= 26))
 | select(.side=="yes") | select($p[0]|test("^KX(NBA|NFL|NHL)"))
 | {m:.market_ticker, prot:($p[0]|test("PROT$")), g:$p[1], d:$d, o:.outcome, a:.side_ask}]
| group_by(.m) | map({prot:.[0].prot,g:.[0].g,d:.[0].d,r:((if .[0].o=="hit" then 1 else 0 end) - ([.[]|.a]|add/length)), a:([.[]|.a]|add/length)})
| map(. + {b:(if .a<0.90 then "A<90" elif .a<0.96 then "B90-96" else "C96+" end), h:(if (.d|test("^26NOV")) or ((.d[5:7]|tonumber)<=13) then "H1" else "H2" end)})
| (group_by([.prot,.b,.h]) | map({k:"prot=\(.[0].prot) \(.[0].b) \(.[0].h)", legs:length, s:(group_by(.g)|map([.[]|.r]|add/length)|stats)}))[]
| [.k,.legs,.s.G,(.s.mean*1000|round/10),(if .s.t then (.s.t*100|round/100) else "na" end)]|@tsv' data/real_kalshi_combos.jsonl
```

## A5. Forward-tracker universe: hit minus ask and hit minus mid, by ask band and quote width (last pre-tip snapshot)

Run this from `research/forward_tracker/`.

```bash
jq -n -r '
def stats: (length) as $n | (add/$n) as $m | (if $n>1 then ([.[]|(.-$m)*(.-$m)]|add/($n-1)) else 0 end) as $v | {G:$n, mean:$m, t:(if $v>0 then $m/(($v/$n)|sqrt) else null end)};
(reduce inputs as $x ({res:{}, legs:{}};
  if $x.result != null and $x.v == null then .res[$x.ticker] = $x.result
  elif ($x.leg != null and $x.ask != null and $x.bid != null and ($x.tip|.[0:10]) <= "2026-12-26" and $x.logged_at < $x.tip) then
     (if (.legs[$x.leg] == null) or (.legs[$x.leg].logged_at < $x.logged_at) then .legs[$x.leg] = {logged_at:$x.logged_at, ticker:$x.ticker, side:$x.side, ask:$x.ask, bid:$x.bid, g:$x.game_id} else . end)
  else . end)) as $S
| [$S.legs[] | . as $l | ($S.res[$l.ticker]) as $r | select($r=="yes" or $r=="no")
   | {g:$l.g, w:($l.ask-$l.bid), y:(if $r==$l.side then 1 else 0 end), ask:$l.ask, mid:(($l.ask+$l.bid)/2), ab:(if $l.ask>=0.95 then "95+" elif $l.ask>=0.90 then "90-95" elif $l.ask>=0.85 then "85-90" elif $l.ask>=0.80 then "80-85" else "lt80" end)}]
| map(select(.ab!="lt80")) | map(. + {wb:(if .w<=0.021 then "w<=2c" elif .w<=0.041 then "w3-4c" else "w5c+" end)})
| group_by([.ab,.wb]) | map({k:"\(.[0].ab) \(.[0].wb)", n:length, hit:([.[]|.y]|add/length), ask:([.[]|.ask]|add/length), mid:([.[]|.mid]|add/length),
     ta:(group_by(.g)|map([.[]|(.y-.ask)]|add/length)|stats), tm:(group_by(.g)|map([.[]|(.y-.mid)]|add/length)|stats)})[]
| [.k,.n,.tm.G,(.hit*1000|round/1000),(.ask*1000|round/1000),(.mid*1000|round/1000),((.hit-.ask)*1000|round/10),(if .ta.t then (.ta.t*100|round/100) else "na" end),((.hit-.mid)*1000|round/10),(if .tm.t then (.tm.t*100|round/100) else "na" end)]|@tsv' results.jsonl log.jsonl
```

Output columns: cell, legs, games, hit, mean ask, mean mid, hit−ask (pp), t(hit−ask), hit−mid (pp), t(hit−mid).

## A1, A3 and A4

These use the same input filter as A2:
- **A1** groups by (series without `PROT`, side, protected flag).
- **A3** computes z from the line in the last ticker segment and the final in `expiration_value`.
- **A4** counts unique tickets per missed (market, side) for Dec 20–26.
