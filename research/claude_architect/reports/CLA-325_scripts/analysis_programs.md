# CLA-325 analysis programs

Saved by the main thread on 2026-12-27. Each body is a single-line jq program that ran inline in this session (`jq -s -c '<body>' <input>` unless noted). `R` below is `research/claude_architect/reports`. Saved jq files cannot be executed in this runner (`jq -f` is refused), so paste a body inline to rerun it.

Known defect carried by P1, P3 and P4: the tight-quote test is the raw `(.ask - .bid) < 0.05`, which admits 25 quotes exactly 5 cents wide. Round the width first (`((.ask - .bid) * 10000 | round) < 500`) for a clean rerun. Effect on the report: YES at 0.90+ unchanged, NO at 0.90+ 590 legs becomes 579.

Not saved here (run inline, bodies not kept): the first-pass gate contrasts by rung, ratio, minutes and model; the real-leg and panel dependence passes; the game-state cells; the right-tail and breakout cells; the twins-inside-class terciles; the pooled placed-leg table; the Dabble summary. Their inputs and outputs are described in the report sections 3.1 and 3.3 to 3.8.

## P1. Real quotes by side, price band and rung (report 3.3)

Input: `R/CLA-140_scripts/legs140.jsonl`

```
def cse: (length) as $n | (map(.hit - .ask) | add / $n) as $g | (group_by(.sd) | map((map(.hit - .ask - $g) | add) | . * .) | add) as $ss | (group_by(.sd) | length) as $D | {n: $n, D: $D, pl: (map(.player) | unique | length), hit: ((map(.hit) | add / $n) * 1000 | round / 10), ask: ((map(.ask) | add / $n) * 1000 | round / 10), mid: ((map((.ask + .bid) / 2) | add / $n) * 1000 | round / 10), gap: ($g * 1000 | round / 10), se: (if $D > 1 then ((($ss | sqrt) / $n * (($D / ($D - 1)) | sqrt)) * 1000 | round / 10) else null end)}; [.[] | select(.ask != null and .bid != null and (.ask - .bid) < 0.05)] as $L | ([{s:"yes",lo:0.90,hi:1.01},{s:"yes",lo:0.85,hi:0.90},{s:"yes",lo:0.50,hi:0.85},{s:"no",lo:0.90,hi:1.01},{s:"no",lo:0.85,hi:0.90}][] as $b | ([2,4,6,8,10,12][] as $k | ($L | map(select(.side == $b.s and .ask >= $b.lo and .ask < $b.hi and .k == $k))) | select(length > 0) | {b: $b, k: $k} + cse), ($L | map(select(.side == $b.s and .ask >= $b.lo and .ask < $b.hi)) | {b: $b, k: "all"} + cse))
```

## P2. Panel floor table by m20 band (report 3.2)

Input: `R/CLA-140_scripts/feat140.jsonl`

```
. as $R | [{a:2.5,b:3.5},{a:3.5,b:4},{a:4,b:5},{a:5,b:6},{a:6,b:7.5},{a:7.5,b:9},{a:9,b:99}][] as $c | ($R | map(select(.m20 >= $c.a and .m20 < $c.b))) as $S | ($S | map(select(.d <= "2026-12-02"))) as $E | ($S | map(select(.d > "2026-12-02"))) as $Lt | def fr($k): if length == 0 then null else ((map(select(.ast >= $k)) | length) / length * 1000 | round / 10) end; {band: $c, n: ($S | length), pl: ($S | map(.id) | unique | length), mmin: (($S | map(.min20) | add / length) * 10 | round / 10), p2: ($S | fr(2)), p4: ($S | fr(4)), p6: ($S | fr(6)), nE: ($E | length), p2E: ($E | fr(2)), p4E: ($E | fr(4)), p6E: ($E | fr(6)), nL: ($Lt | length), p2L: ($Lt | fr(2)), p4L: ($Lt | fr(4)), p6L: ($Lt | fr(6)), lowmin_n: ($S | map(select(.min20 < 26)) | length), lowmin_p2: ($S | map(select(.min20 < 26)) | fr(2)), himin_p2: ($S | map(select(.min20 >= 26)) | fr(2)), lowmin_p4: ($S | map(select(.min20 < 26)) | fr(4)), himin_p4: ($S | map(select(.min20 >= 26)) | fr(4))}
```

## P3. Real YES quotes by price band and cushion class (report 3.3)

Input: `R/CLA-140_scripts/legs140.jsonl`

```
def cse: (length) as $n | if $n == 0 then null else ((map(.hit - .ask) | add / $n) as $g | (group_by(.sd) | map((map(.hit - .ask - $g) | add) | . * .) | add) as $ss | (group_by(.sd) | length) as $D | {n: $n, D: $D, pl: (map(.player) | unique | length), hit: ((map(.hit) | add / $n) * 1000 | round / 10), ask: ((map(.ask) | add / $n) * 1000 | round / 10), mid: ((map((.ask + .bid) / 2) | add / $n) * 1000 | round / 10), gap: ($g * 1000 | round / 10), se: (if $D > 1 then ((($ss | sqrt) / $n * (($D / ($D - 1)) | sqrt)) * 1000 | round / 10) else null end)}) end; def cls: (if .m != true or .m20 == null then "UNVERIFIED" elif (.k == 2 and .m20 >= 5) or (.k == 4 and .m20 >= 7.5) then "CORE" elif (.k == 2 and .m20 >= 4) or (.k == 4 and .m20 >= 6) or (.k == 6 and .m20 >= 9) then "THIN" else "BARE" end); [.[] | select(.ask != null and .bid != null and .hit != null and (.ask - .bid) < 0.05 and .side == "yes")] as $L | ([{nm: "0.95+", a: 0.95, b: 1.01}, {nm: "0.90-0.95", a: 0.90, b: 0.95}, {nm: "0.85-0.90", a: 0.85, b: 0.90}, {nm: "0.90+", a: 0.90, b: 1.01}, {nm: "0.85+", a: 0.85, b: 1.01}, {nm: "all", a: 0, b: 1.01}][] as $b | ["CORE", "THIN", "BARE", "UNVERIFIED"][] as $c | {band: $b.nm, cls: $c, r: ($L | map(select(.ask >= $b.a and .ask < $b.b and cls == $c)) | cse)})
```

## P4. Weak class against CORE + THIN, and the walk-forward class haircut (report 3.3)

Input: `R/CLA-140_scripts/legs140.jsonl`

```
def cls: (if .m != true or .m20 == null then "UNVERIFIED" elif (.k == 2 and .m20 >= 5) or (.k == 4 and .m20 >= 7.5) then "CORE" elif (.k == 2 and .m20 >= 4) or (.k == 4 and .m20 >= 6) or (.k == 6 and .m20 >= 9) then "THIN" else "BARE" end); def contrast(f; key): (map(select(f))) as $A | (map(select(f | not))) as $B | ($A | length) as $na | ($B | length) as $nb | if ($na < 5 or $nb < 5) then {na: $na, nb: $nb} else (($A | map(.hit - .ask) | add / $na) as $ga | ($B | map(.hit - .ask) | add / $nb) as $gb | (map({c: key, v: (if f then ((.hit - .ask - $ga) / $na) else ((0 - (.hit - .ask - $gb)) / $nb) end)}) | group_by(.c) | map((map(.v) | add) | . * .)) as $sq | ($sq | length) as $D | {na: $na, ha: (($A | map(.hit) | add / $na) * 1000 | round / 10), aa: (($A | map(.ask) | add / $na) * 1000 | round / 10), nb: $nb, hb: (($B | map(.hit) | add / $nb) * 1000 | round / 10), ab: (($B | map(.ask) | add / $nb) * 1000 | round / 10), diff: (($ga - $gb) * 1000 | round / 10), se: ((($sq | add | sqrt) * (($D / ($D - 1)) | sqrt)) * 1000 | round / 10), D: $D}) end; [.[] | select(.ask != null and .bid != null and .hit != null and (.ask - .bid) < 0.05 and .side == "yes" and .ask >= 0.90) | . + {c: cls, mid: ((.ask + .bid) / 2)} | . + {weak: (.c == "BARE" or .c == "UNVERIFIED")}] as $Y | ({t: "weak vs ok date", r: ($Y | contrast(.weak; .sd))}, {t: "weak vs ok player", r: ($Y | contrast(.weak; .player))}, {t: "weak H1", r: ($Y | map(select(.sd <= "2026-12-11")) | contrast(.weak; .sd))}, {t: "weak H2", r: ($Y | map(select(.sd > "2026-12-11")) | contrast(.weak; .sd))}, {t: "weak exDec21", r: ($Y | map(select(.sd != "2026-12-21")) | contrast(.weak; .sd))}, {t: "bare vs core+thin date", r: ($Y | map(select(.c != "UNVERIFIED")) | contrast(.c == "BARE"; .sd))}, {t: "bare vs core+thin player", r: ($Y | map(select(.c != "UNVERIFIED")) | contrast(.c == "BARE"; .player))}, ($Y | map(. as $l | ($Y | map(select(.sd < $l.sd and .weak == $l.weak))) as $P | $l + {np: ($P | length), adj: (if ($P | length) >= 20 then ($P | map(.hit - .mid) | add / length) else null end)}) | map(select(.adj != null)) | map(. + {pa: ([[(.mid + .adj), 0.5] | max, 0.995] | min)}) | (map(((.hit - .pa) * (.hit - .pa)) - ((.hit - .mid) * (.hit - .mid))) | add / length) as $d | (group_by(.sd) | map((map(((.hit - .pa) * (.hit - .pa)) - ((.hit - .mid) * (.hit - .mid)) - $d) | add) | . * .)) as $sq | {t: "walk-forward class haircut", n: length, dates: ($sq | length), first: (map(.sd) | min), brier_mid: (map((.hit - .mid) * (.hit - .mid)) | add / length * 10000 | round / 10000), brier_adj: (map((.hit - .pa) * (.hit - .pa)) | add / length * 10000 | round / 10000), diff: ($d * 10000 | round / 10000), se: ((($sq | add | sqrt) / length * ((($sq | length) / (($sq | length) - 1)) | sqrt)) * 10000 | round / 10000)}))
```

## P5. Panel class table, fit and test periods (report 3.2)

Input: `R/CLA-140_scripts/feat140.jsonl`. `st` clusters by player id. The label `core2_n10` in the session output filtered `n20 >= 15`; `bare4` covers m20 4.5 to 6 only.

```
def st(f): (length) as $n | if $n == 0 then null else ((map(f) | add / $n) as $p | (group_by(.id) | map((map(f - $p) | add) | . * .)) as $sq | {n: $n, pl: ($sq | length), hit: ($p * 1000 | round / 10), se: ((($sq | add | sqrt) / $n) * 1000 | round / 10)}) end; . as $R | ($R | map(select(.d > "2026-12-02"))) as $T | ($R | map(select(.d <= "2026-12-02"))) as $E | {test: {core2: ($T | map(select(.m20 >= 5)) | st(if .ast >= 2 then 1 else 0 end)), thin2: ($T | map(select(.m20 >= 4 and .m20 < 5)) | st(if .ast >= 2 then 1 else 0 end)), bare2: ($T | map(select(.m20 >= 2.5 and .m20 < 4)) | st(if .ast >= 2 then 1 else 0 end)), core4: ($T | map(select(.m20 >= 7.5)) | st(if .ast >= 4 then 1 else 0 end)), thin4: ($T | map(select(.m20 >= 6 and .m20 < 7.5)) | st(if .ast >= 4 then 1 else 0 end)), bare4: ($T | map(select(.m20 >= 4.5 and .m20 < 6)) | st(if .ast >= 4 then 1 else 0 end)), thin6: ($T | map(select(.m20 >= 9)) | st(if .ast >= 6 then 1 else 0 end))}, fit: {core2: ($E | map(select(.m20 >= 5)) | st(if .ast >= 2 then 1 else 0 end)), thin2: ($E | map(select(.m20 >= 4 and .m20 < 5)) | st(if .ast >= 2 then 1 else 0 end)), bare2: ($E | map(select(.m20 >= 2.5 and .m20 < 4)) | st(if .ast >= 2 then 1 else 0 end)), core4: ($E | map(select(.m20 >= 7.5)) | st(if .ast >= 4 then 1 else 0 end)), thin4: ($E | map(select(.m20 >= 6 and .m20 < 7.5)) | st(if .ast >= 4 then 1 else 0 end)), thin6: ($E | map(select(.m20 >= 9)) | st(if .ast >= 6 then 1 else 0 end))}}
```

## P6. Dec 26 ticket post-mortem, corrected for the in-game ticket layout (report 3.7)

Run as `cat R/CLA-325_scripts/d26_tagged.jsonl data/real_bets/2026-12-26_*.json | jq -c -n '<body>'`.

```
reduce inputs as $r ({m: {}, t: []}; if ($r | has("tkr")) then .m[($r.tkr + "|" + $r.side)] = {y: $r.y, cls: $r.cls, ask: $r.ask} elif ($r.legs != null) then .t += [{live: ($r.stake == null), stake: ($r.stake // $r.cost_dollars // 0), legs: [$r.legs[] | select((.ticker // "") | test("KXNBAAST")) | {k: (.ticker + "|" + .side)}]}] else . end) | .m as $m | def summ: (length) as $nt | (map(.stake) | add) as $tot | {nt: $nt, tot: ($tot * 100 | round / 100), with_ast: (map(select((.legs | length) > 0)) | {n: length, d: ((map(.stake) | add) * 100 | round / 100)}), slots: (map(.legs | length) | add), dead: (map(select(.legs | any($m[.k] != null and $m[.k].y == 0))) | {n: length, d: ((map(.stake) | add) * 100 | round / 100)}), misses: ([.[] | . as $t | .legs[] | {k, stake: $t.stake}] | group_by(.k) | map({leg: (.[0].k | split("-") | .[1:] | join("-")), tickets: length, share: (length / $nt * 100 | round), dollars: ((map(.stake) | add) * 100 | round / 100), dshare: ((map(.stake) | add) / $tot * 100 | round), y: ($m[.[0].k].y // null)}) | map(select(.y == 0)))}; {all: (.t | summ), pregame_format: (.t | map(select(.live | not)) | summ)}
```
