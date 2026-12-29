# CLA-321 real-leg panel: graded Kalshi rushing legs (report section 3.9)

Written 2026-12-27 by the main thread after the packaging README. These programs ran as shown (single-line `jq`, full paths typed out). `D` stands for `research/claude_architect/reports/CLA-321_scripts`.

**Holdout guard.** Results for games from 2026-12-27 onward are sealed. K1 keeps a leg only if its ticker date token is in 2026 and is SEP, OCT, NOV, or DEC with day 26 or lower. The filter runs before any outcome field is emitted. Do not remove it. For January games the year token changes to 27 and the filter drops them.

## K1. Extract (`kx_rush_graded_rows.jsonl`, 391 rows)

```
grep "leg_grades" data/real_kalshi_combos.jsonl | jq -c '. as $r | select(.row_type=="leg_grades") | .legs[] | select((.market_ticker // "") | test("^KXNFLRSHYDS")) | (.market_ticker | capture("^(?<series>KXNFLRSHYDS(PROT)?)-(?<yy>[0-9]{2})(?<mon>[A-Z]{3})(?<dd>[0-9]{2})(?<teams>[A-Z]+)-(?<code>[A-Z0-9]+)-(?<thr>[0-9]+)")) as $c | select($c.yy=="26" and (($c.mon=="SEP") or ($c.mon=="OCT") or ($c.mon=="NOV") or ($c.mon=="DEC" and ($c.dd|tonumber) <= 26))) | {tk:.market_ticker, series:$c.series, mon:$c.mon, dd:$c.dd, teams:$c.teams, code:$c.code, thr:($c.thr|tonumber), side, outcome, ask:.side_ask, ga:$r.graded_at}' > D/kx_rush_graded_rows.jsonl
```

## K2. Join to the panel (`kx_rush_graded_legs.jsonl`, 174 unique leg-sides, 151 matched)

A back is matched on the ticker's team string (away + home, Kalshi codes `JAC` for `JAX` and `LAR` for `LA`) and on a player-code prefix built from the panel name: team code + first initial + surname letters, followed by digits. Name suffixes (Jr., Sr., II, III, IV) are dropped.

```
cat D/rpg.jsonl D/kx_rush_graded_rows.jsonl | jq -s -c 'def kteam: if . == "JAX" then "JAC" elif . == "LA" then "LAR" else . end; (map(select(.ks != null and .s == 2026) | . as $r | ($r.g | split("_")) as $gp | ($r.nm | split(" ") | map(select(. != "Jr." and . != "Sr." and . != "II" and . != "III" and . != "IV"))) as $w | {g:$r.g, w:$r.w, tm:$r.tm, nm:$r.nm, teams:(($gp[2]|kteam) + ($gp[3]|kteam)), pfx:(($r.tm|kteam) + ($w[0][0:1]|ascii_upcase) + ($w[1:]|join("")|ascii_upcase|gsub("[^A-Z]"; ""))), nx:$r.nx, fav:$r.fav, st:$r.st, ks:$r.ks, p:$r.p, x:$r.x, sc:$r.sc, osc:$r.osc})) as $B | map(select(.tk != null)) | unique_by(.tk+"|"+.side) | .[] | . as $l | ($B | map(select(.teams == $l.teams and (. as $b | $l.code | startswith($b.pfx)) and (. as $b | $l.code[($b.pfx|length):] | test("^[0-9]+"))))) as $m | ($m|first) as $b | (if $b == null then null else ($b.ks | index($l.thr)) end) as $i | {tk:$l.tk, series:$l.series, prot:($l.series=="KXNFLRSHYDSPROT"), side:$l.side, thr:$l.thr, outcome:$l.outcome, ask:$l.ask, d:($l.mon+$l.dd), teams:$l.teams, code:$l.code, nmatch:($m|length), g:$b.g, w:$b.w, nm:$b.nm, tm:$b.tm, fav:$b.fav, nx:$b.nx, st:$b.st, eff:(if $b == null then null elif $b.nx == null then "thin" elif $b.nx < 3.31 then "low" elif $b.nx < 3.83 then "mid" else "high" end), pm:(if $i == null then null else $b.p[$i] end), x:$b.x, won:(if $b == null then null elif $b.sc > $b.osc then 1 else 0 end)} | . + {cell:(if .eff == null or .fav == null then null else ((if .eff=="low" then "L" else "N" end) + (if .fav < 0 then "D" else "N" end)) end)}' > D/kx_rush_graded_legs.jsonl
```

Fields: `pm` is the CLA-081 model probability of YES at the rung when the rung is one of 25, 40, 50, 60, 75, 100, 125 (null otherwise). `won` is the back's team result. `nmatch` above 1 marks an ambiguous name match (2 rows).

## K3. Summaries

- Hit rate and mean ask by side, series, cell, efficiency bucket, underdog flag, team result, ask of 85c or more, and NO rung band: `group_by` over `kx_rush_graded_legs.jsonl`, graded rows only (`outcome` is `hit` or `miss`; 7 rows are `unfinalized`).
- Hit minus ask with game-clustered error: per leg `d = (1 if hit else 0) − ask`, cluster key `teams + d`, error `sqrt(sum over games of (sum d − mean·n)^2) / N`.

## Golden values

- 391 rows, 174 unique leg-sides: standard NO 72 (56 hit, 16 miss, all with an ask, mean 85.8c), standard YES 83 (57 hit, 26 miss, 34 with an ask), Protected YES 19 (11 hit, 1 miss, 7 unfinalized, 9 with an ask).
- 151 matched to a panel back; unmatched codes are quarterbacks and the Dec 26 games.
- YES with an ask: 39 legs, 79.5% against 79.2c, gap +0.3 ± 6.7 (21 games). YES at 85c+: 13 legs, 12 hit.
- NO: gap −8.1 ± 5.3 (28 games); at 85c+: 38 legs, −5.6 ± 4.6.

## Traps

- Most of these legs have no placement time, so pre-game and in-play legs are mixed.
- The same leg appears on many tickets; always `unique_by(tk + side)` before counting.
- The YES legs are mid-ladder rungs (mean model probability 65% on 46 legs), not floors.
