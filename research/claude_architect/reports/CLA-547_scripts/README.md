# CLA-547 scripts: cross-sport transfer of "marginal effect of adding one leg"

Run 2026-12-28, 01:47–02:15 PT, Claude Architect worker 3. Every number in the report comes from the
single-line jq programs below, run from `research/claude_architect/reports/`. In this runner Python is
refused, so the programs are jq only. No database was opened. No Dec 27+ outcome was read: inputs end Dec 26.

## Inputs (sibling extracts, read-only)

| File | Rows | Use |
|---|---|---|
| `CLA-487_scripts/legs_a.jsonl` | 13,076 | placed ticket-legs Sep 23 – Dec 25 (sp, cls, ask `a`, outcome `y`, game `g`, player `pl`) |
| `CLA-487_scripts/legs_b.jsonl` | 1,449 | Dec 26 placed ticket-legs, same layout |
| `CLA-487_scripts/pairs.jsonl` | 106,942 | same-game leg pairs with residual product `r=(y1-a1)(y2-a2)` |
| `CLA-455_scripts/loo_legs.jsonl` | 13,076 | leave-one-out rows with marginal `credit` = A/(A+f) |
| `CLA-079_scripts/obs.jsonl` | 672 | settled fills with `A` (ask product), `P` (paid price), `sport_ln` |
| `CLA-055_scripts/legs_graded.jsonl` | 704 | graded Dabble legs (league, side, model `pm`, hit) |

Sport labels: `cbb`/`nca` = NCAAB, `cfb` = NCAAF. MLB has 9 unpriced legs (Sep 23) in `CLA-176_scripts/tl.jsonl` and none in the inputs above.

## Output

`ul.jsonl` — 8,014 unique priced placed legs (6,568 of them at 80–99.5c) (one row per ticker:side), with `kgmin`/`kgmax` (legs from the same game on the tickets that carried it; `kgmax == 1` means the leg was the only leg from its game on every ticket = "independent add"), `nt` tickets, first slate `d`.

## Programs

P0 build `ul.jsonl`:
```
cat CLA-487_scripts/legs_a.jsonl CLA-487_scripts/legs_b.jsonl | jq -s -c 'map(select(.a != null)) | group_by(.tk) | map(group_by(.g) | map(length as $m | map(. + {kg:$m})) | add) | add | group_by(.k) | map({k:.[0].k, sp:(.[0].sp | if . == "cbb" or . == "nca" then "ncaab" elif . == "cfb" then "ncaaf" else . end), cls:.[0].cls, g:.[0].g, d:(map(.sl)|min), a:(map(.a)|add/length), y:.[0].y, kgmin:(map(.kg)|min), kgmax:(map(.kg)|max), nt:length}) | .[]' > CLA-547_scripts/ul.jsonl
```

P1 per-sport accuracy, solo vs stacked (80–99.5c, game-clustered z):
```
jq -s -c 'def cs: (group_by(.g) | map(map(.y - .a)|add)) as $q | ($q|add) / ((($q|map(. * .))|add)|sqrt + 1e-12); def cell: {n:length, games:(map(.g)|unique|length), ask:((map(.a)|add/length)*1000|round/10), hit:((map(.y)|add/length)*1000|round/10), d_pp:(((map(.y - .a)|add)/length)*1000|round/10), z:(cs*100|round/100), brier:((map((.y - .a)*(.y - .a))|add/length)*10000|round/10000)}; map(select(.a >= 0.80 and .a < 0.995)) | [group_by(.sp)[] | {sp:.[0].sp} + cell], [group_by([.sp, (if .kgmax == 1 then "solo" else "stacked" end)])[] | {sp:.[0].sp, st:(if .[0].kgmax == 1 then "solo" else "stacked" end)} + cell]' CLA-547_scripts/ul.jsonl
```
P1b same by sport × class × solo (cells n ≥ 15); P1c era split and the NHL player-NO detail; P1d live-eligible classes only (`PROT_YES` ≥ 96c, `TAIL_NO`, `TOTAL_YES`, `TEAM_YES`). Same `cs`/`cell` defs; filters as described in the report §4.

P2 walk-forward sport offsets (date-blocked, shrink k = 200, test Dec 1–26):
```
jq -s -c 'def cl: if . < 0.01 then 0.01 elif . > 0.995 then 0.995 else . end; map(select(.a >= 0.80 and .a < 0.995)) | map(. + {k1:.sp, k2:(.sp + "|" + .cls), k3:(.sp + "|" + (if .kgmax == 1 then "solo" else "stk" end)), k4:(.sp + "|" + .cls + "|" + (if .kgmax == 1 then "solo" else "stk" end))}) | group_by(.d) | reduce .[] as $G ({S:{}, out:[]}; .S as $S | .out += [$G[] | . as $x | {d, sp, cls, a, y, kgmax, p1:((.a + (($S[$x.k1].s // 0) / (($S[$x.k1].n // 0) + 200)))|cl), p2:((.a + (($S[$x.k2].s // 0) / (($S[$x.k2].n // 0) + 200)))|cl), p3:((.a + (($S[$x.k3].s // 0) / (($S[$x.k3].n // 0) + 200)))|cl), p4:((.a + (($S[$x.k4].s // 0) / (($S[$x.k4].n // 0) + 200)))|cl)}] | reduce $G[] as $x (.; .S[$x.k1].s += ($x.y - $x.a) | .S[$x.k1].n += 1 | .S[$x.k2].s += ($x.y - $x.a) | .S[$x.k2].n += 1 | .S[$x.k3].s += ($x.y - $x.a) | .S[$x.k3].n += 1 | .S[$x.k4].s += ($x.y - $x.a) | .S[$x.k4].n += 1)) | .out | map(select(.d >= "2026-12-01")) | def br(f): (map((.y - f) * (.y - f))|add/length*100000|round/100000); [{all:1, n:length, ask:br(.a), sp:br(.p1), sp_cls:br(.p2), sp_solo:br(.p3), sp_cls_solo:br(.p4)}] + [group_by(.sp)[] | {sp:.[0].sp, n:length, ask:br(.a), sp_off:br(.p1), sp_cls:br(.p2), sp_solo:br(.p3), sp_cls_solo:br(.p4)}] | .[]' CLA-547_scripts/ul.jsonl
```
Golden: all n 4,477, Brier ask 0.10234, sport 0.10228, sport×class 0.10226, sport×solo 0.10225, sport×class×solo 0.10223.

P3 same-game pair covariance by sport (join g → sport):
```
cat CLA-487_scripts/legs_a.jsonl CLA-487_scripts/legs_b.jsonl CLA-487_scripts/pairs.jsonl | jq -n -c 'reduce inputs as $x ({m:{}, p:[]}; if ($x|has("r")) then .p += [{g:$x.g, sl:$x.sl, typ:$x.typ, cx:$x.cx, r:$x.r, b:$x.b, pp:$x.pp}] else .m[$x.g] = ($x.sp | if . == "cbb" or . == "nca" then "ncaab" elif . == "cfb" then "ncaaf" else . end) end) | .m as $M | .p | map(. + {sp:($M[.g] // "na")}) | def z: (group_by([.sl,.g]) | map(map(.r)|add)) as $q | (($q|add) / ((($q|map(. * .))|add)|sqrt + 1e-12)); [group_by([.sp, .typ])[] | {sp:.[0].sp, typ:.[0].typ, pairs:length, games:(map([.sl,.g])|unique|length), cov_x1000:((map(.r)|add/length*100000|round)/100), both_vs_prod:(((map(.b)|add)/(map(.pp)|add))*1000|round/1000), z:(z*100|round/100)}], [map(select(.cx == "CC")) | group_by([.sp, .typ])[] | {cc:1, sp:.[0].sp, typ:.[0].typ, pairs:length, games:(map([.sl,.g])|unique|length), cov_x1000:((map(.r)|add/length*100000|round)/100), z:(z*100|round/100)}] | .[]'
```

P4 fill price residual vs walk-forward dollar floor, by dominant sport (median P − A over earlier days at 20x+ posted):
```
jq -s -c 'def med: sort | if length == 0 then null else .[(length/2|floor)] end; map(select(.A != null and .P != null and .day != null and .A > 0 and .P > 0 and .all_core == true)) | sort_by(.day) | . as $R | [ $R[] | . as $o | ([$R[] | select(.day < $o.day and (1/.A) >= 20) | (.P - .A)] | med) as $f | select($f != null) | ((.sport_ln // {}) | to_entries | max_by(.value) | .key) as $dom | ((.sport_ln // {}) | length) as $ns | {day, dom:$dom, ns:$ns, reg:(if (1/.A) < 20 then "a_lt20" elif (1/.A) < 300 then "b_20_300" else "c_300p" end), res:((.P|log) - ((.A + $f)|log)), res_full:((.P|log) - (.A|log))} ] | def z: (group_by(.day) | map(map(.res)|add)) as $q | (($q|add) / ((($q|map(. * .))|add)|sqrt + 1e-12)); [group_by(.dom)[] | {dom:.[0].dom, n:length, days:(map(.day)|unique|length), res:((map(.res)|add/length)*1000|round/1000), z:(z*100|round/100), res_fullcredit:((map(.res_full)|add/length)*1000|round/1000)}], [group_by([.dom, .reg])[] | select(length >= 5) | {dom:.[0].dom, reg:.[0].reg, n:length, res:((map(.res)|add/length)*1000|round/1000), z:(z*100|round/100)}], [group_by(.ns)[] | {ns:.[0].ns, n:length, res:((map(.res)|add/length)*1000|round/1000), z:(z*100|round/100)}]' CLA-079_scripts/obs.jsonl
```

P5 break-even need vs realized hit by sport and credit band (need = c·a + 1 − c, slate-clustered z):
```
jq -s -c 'map(select(.a >= 0.80 and .a < 0.995 and .credit != null)) | map(. + {need:(.credit * .a + 1 - .credit), band:(if .credit >= 0.9 then "c90" elif .credit >= 0.6 then "c60" else "clo" end)}) | def cs: (group_by(.d) | map(map(.y - .need)|add)) as $q | ($q|add) / ((($q|map(. * .))|add)|sqrt + 1e-12); [group_by([.band, .sp])[] | {band:.[0].band, sp:.[0].sp, n:length, days:(map(.d)|unique|length), need:((map(.need)|add/length)*1000|round/10), hit:((map(.y)|add/length)*1000|round/10), gap:(((map(.y - .need)|add)/length)*1000|round/10), z:(cs*100|round/100)}], [group_by(.band)[] | {band:.[0].band, n:length, need:((map(.need)|add/length)*1000|round/10), hit:((map(.y)|add/length)*1000|round/10), z:(cs*100|round/100)}] | .[]' CLA-455_scripts/loo_legs.jsonl
```

P6 Dabble by league and side (date-clustered z vs model `pm`):
```
jq -s -c 'def cs: (group_by(.date) | map(map(.hit - .pm)|add)) as $q | ($q|add) / ((($q|map(. * .))|add)|sqrt + 1e-12); map(select(.hit != null and .pm != null)) | [group_by([.league, .side])[] | {lg:.[0].league, side:.[0].side, n:length, hit:((map(.hit)|add/length)*1000|round/10), pm:((map(.pm)|add/length)*1000|round/10), d_pm:(((map(.hit - .pm)|add)/length)*1000|round/10), z:(cs*100|round/100)}]' CLA-055_scripts/legs_graded.jsonl
```

## Traps hit

- jq object value with a bare comparison (`{multi: .[0].ns > 1}`) fails to compile; wrap in parentheses.
- An `add/length` over an empty selection gives `null/0` and stops the stream; filter first.
- The leave-one-out `need` is `c·a + 1 − c`, not `a/c` (first pass used `a/c` and capped at 1; discarded).
