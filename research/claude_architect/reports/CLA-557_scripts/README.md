# CLA-557 scripts: cross-sport transfer of "Not found"

Support files for `../cla-557_cross_sport_transfer_not_found.md`. Claude Architect worker 2, 2026-12-28, 02:11 to about 02:45 AM PT.

- Every program ran as a single-line inline `jq` with absolute paths. `python3 -c` needed approval, so **no Python ran**; the Python in report section 9 is an unexecuted port.
- No SQLite database was opened. Inputs are the CLA-465 extracts (`../CLA-465_scripts/legs465b.jsonl`, `fillmeta465.jsonl`, `tickets465.jsonl`), which hold Dec 3–26 placed legs only (a ticker date-token check in CLA-465 found 0 sealed Dec 27+ legs), and `data/raw/nfl_games.csv` (kickoff times only).
- `S` below = `/workspace/master-betting/research/claude_architect/reports/CLA-557_scripts`, `R` = `/workspace/master-betting/research/claude_architect/reports`. The commands that ran used full absolute paths.

## Stage 1: `rows557.jsonl` (10,953 placed legs, flags, as-of class baseline)

Protected Picks comes from the CLA-465 fill metadata with an explicit `has()` check, not jq `//`, so `false` is kept (the `//` form folds `false` into "absent"; the first build here made exactly that mistake and was rebuilt).

```
cat R/CLA-465_scripts/fillmeta465.jsonl R/CLA-465_scripts/tickets465.jsonl R/CLA-465_scripts/legs465b.jsonl | jq -c -n 'reduce inputs as $r ({P:{},U:{},L:[]}; if ($r|has("ev")) then (if $r.id!=null then .P[$r.id]=$r.pp else . end) elif ($r|has("untracked")) then .U[$r.ticket]=$r.untracked else .L += [$r] end) | .P as $P | .U as $U | .L as $A | ($A | group_by(.sport+"|"+.cls) | map(group_by(.d) | reduce .[] as $g ({h:0,n:0,o:[]}; .o += [{k:($g[0].sport+"|"+$g[0].cls+"|"+$g[0].d), h:.h, n:.n}] | .h += ($g|map(.y)|add) | .n += ($g|length)) | .o) | flatten | reduce .[] as $r ({}; .[$r.k]=$r)) as $B | $A[] | $B[.sport+"|"+.cls+"|"+.d] as $b | (if .mid!=null then .mid elif .a!=null then .a else .a_aud end) as $pr | (.ticket // "") as $t | {ticket, tag, d, ts, tk, sd, sport, cls, game, pl, stat, y, pr:$pr, a, a_aud, b, mid, qc, tpre, fold:(if .d<"2026-12-16" then "A" else "B" end), np:$b.n, base:(($b.h+17)/($b.n+20)), pp:(if ($P|has($t)) then $P[$t] else "absent" end), unt:(if ($U|has($t)) then $U[$t] else false end), fA:(.a==null), fB:(.a!=null and (.b==null or .b==0)), fF:(.qc=="NO_FILL_ROW"), fT:(.tpre==0), fM:(.cp==null and .mp==null and .tl_cp==null), fI:(.sport=="nba" and .tl_inj==null), prot:(.tk|test("PROT-"))}' > S/rows557.jsonl
```
Checks: 10,953 rows; ticket null 0; Protected Picks false on 26 NBA tickets (696 legs), 8 NFL tickets (86), 12 NHL tickets (21), matching CLA-465's 26 all-sport false tickets when deduplicated by ticket (tickets are multi-sport); `np` = 0 on 1,124 legs (first date of a sport × class; baseline = 0.85 prior).

`base` = (prior hits + 17) / (prior legs + 20): an as-of, strictly earlier-date hit rate for the same sport × class, shrunk toward 0.85 with 20 pseudo-legs.

## Stage 2: `rows557b.jsonl` (adds last pre-placement tracker quote and fallback price `p2`)

```
cat R/CLA-465_scripts/legs465b.jsonl S/rows557.jsonl | jq -c -n 'reduce inputs as $r ({T:{},L:[]}; if ($r|has("tl_a")) then .T[($r.ticket // "")+"|"+$r.tk+"|"+$r.sd] = {ta:$r.tl_a, tb:$r.tl_b, tcp:$r.tl_cp} else .L += [$r] end) | .T as $T | .L[] | . + ($T[.ticket+"|"+.tk+"|"+.sd] // {}) | . + {p2:(if .pr!=null then .pr elif .ta!=null and .tb!=null then ((.ta+.tb)/2) elif .ta!=null then .ta else null end)}' > S/rows557b.jsonl
```
Side check (legs with both a placer price and a tracker ask): mean placer − tracker gap −0.005 to −0.042 by sport × side; |gap| > 30c on 25 NBA NO and 42 NCAAB NO legs, 0 elsewhere. So the tracker ask is on the leg's own side.

## Stage 3: `ulegs557b.jsonl` (unique contracts; a flag is 1 only if every placement had it, 0 if none, null if mixed)

```
jq -s -c 'group_by(.tk+"|"+.sd) | map(. as $g | {k:($g[0].tk+"|"+$g[0].sd), sport:$g[0].sport, cls:$g[0].cls, d:($g|map(.d)|min), game:$g[0].game, y:$g[0].y, nt:length, p2:([$g[].p2|select(.!=null)]|first), base:$g[0].base, np:$g[0].np, per:(($g|map(.d)|min) as $d | if $d<"2026-12-16" then "A" elif $d<"2026-12-22" then "B1" else "B2" end)} + ([["fA","fB","fF","fT","fM","fI","unt"][] as $f | {key:$f, value:(($g|map(.[$f])) as $v | if ($v|all) then 1 elif ($v|any) then null else 0 end)}] | from_entries) + {ppnt:(($g|map(.pp!=true)) as $v | if ($v|all) then 1 elif ($v|any) then null else 0 end), ppf:(($g|map(.pp==false)) as $v | if ($v|all) then 1 elif ($v|any) then null else 0 end), anyf:(($g|map(.fA or .fF or .fM or .unt or (.pp!=true))) as $v | if ($v|all) then 1 elif ($v|any) then null else 0 end)}) | .[]' S/rows557b.jsonl > S/ulegs557b.jsonl
```
(`ulegs557.jsonl` is the same collapse of stage 1, without `p2`; it feeds p2.)

## Passes

- `p1_sport_flag.json`: placement-level residual y − base per sport × flag, game-clustered SE, legs with ≥ 30 prior class legs. Program: `def cell` (mean residual, centred game-cluster SE) and `def cmp(f)` over `map(select(.np>29)) | group_by(.sport)`.
- `p2_strat.json`: unique contracts, flagged minus unflagged inside each class × date stratum, weights n1·n0/(n1+n0), binomial pooled-stratum variance; by fold A / B; plus price residuals for flagged and unflagged.
- `p3_price.json`: unique contracts with `p2`: [n, hit %, mean p2 %, mean(y − p2) pp, SE pp, Brier] for flagged and unflagged, dz, and per-period (A ≤ Dec 15, B1 Dec 16–21, B2 Dec 22–26) splits.
- `p4_book.json`: unique contracts grouped by quote state across placements (NOBOOK = any EMPTY_BOOK/NO_BID; TIGHT = all TIGHT; NOFILL = only NO_FILL_ROW; OTHER) vs as-of base; and the no-model flag inside TIGHT quotes vs `p2`.
- `p5_wf_brier.json`: additive offset δ = (flagged − unflagged mean y − p2) fit on d < Dec 22, applied to flagged legs on Dec 22–26; [flag, n train flagged, n test flagged, δ pp, test Brier at p2, test Brier at p2 + δ]; "thin" if any cell < 10.
- `p6_nfl_inactives.json`: NFL unique contracts by earliest placement hours before kickoff (kickoff from `data/raw/nfl_games.csv`, ET = UTC−5, placement PT = UTC−8), split at 1.5 h (inactives list): [after?, n, hit %, [n priced, mean y − p2, SE], min h, max h, games].
- `p7_ticket_cf.json`: per sport × flag, tickets with ≥ 1 miss where every miss is a flagged leg of that sport (rescued) vs the expected count if the same number of legs were dropped at random (product over misses of (k − i)/(n − i)).

The bodies of p3–p7 and the NBA injury-status pass are in the report appendix (section 12). p1 and p2, as run:

```
jq -s -c 'def cell: (length) as $n | if $n==0 then {n:0, r:0, se:0} else (map(.y-.base)|add/$n) as $m | (group_by(.game)|map((map(.y-.base)|add) - (length*$m))|map(.*.)|add|sqrt/$n) as $se | {n:$n, h:((map(.y)|add/$n)*1000|round/10), r:($m*1000|round/10), se:($se*1000|round/10)} end; def cmp(f): (map(select(f))|cell) as $x | (map(select(f|not))|cell) as $z | {x:$x, o:$z, dz:(if $x.n>0 and $z.n>0 and ($x.se+$z.se)>0 then (($x.r-$z.r)/(($x.se*$x.se+$z.se*$z.se)|sqrt)*100|round/100) else null end)}; map(select(.np>29)) | group_by(.sport) | map(. as $S | {s:$S[0].sport, N:length, fA:($S|cmp(.fA)), fB:($S|cmp(.fB)), fF:($S|cmp(.fF)), fT:($S|cmp(.fT)), fM:($S|cmp(.fM)), fI:($S|cmp(.fI)), unt:($S|cmp(.unt)), ppnt:($S|cmp(.pp!=true))})' S/rows557.jsonl > S/p1_sport_flag.json

jq -s -c 'def strat(f): map(select(f!=null)) | group_by(.cls+"|"+.d) | map(select((map(select(f==1))|length)>0 and (map(select(f==0))|length)>0)) | map((map(select(f==1))) as $x | (map(select(f==0))) as $o | ($x|length) as $n1 | ($o|length) as $n0 | (($x|map(.y)|add)/$n1) as $m1 | (($o|map(.y)|add)/$n0) as $m0 | ((map(.y)|add)/length) as $p | ($n1*$n0/($n1+$n0)) as $w | {w:$w, d:($m1-$m0), v:($w*$w*$p*(1-$p)*(1/$n1+1/$n0)), n1:$n1, n0:$n0}) | (map(.w)|add) as $W | if $W==null or $W==0 then {n1:0} else {n1:(map(.n1)|add), n0:(map(.n0)|add), st:length, est:((map(.w*.d)|add/$W)*1000|round/10), se:(((map(.v)|add)|sqrt)/$W*1000|round/10)} end; def prc(f): map(select(f==1 and .pr!=null)) | if length==0 then {n:0} else {n:length, h:((map(.y)|add/length)*1000|round/10), r:((map(.y-.pr)|add/length)*1000|round/10), se:(((map(.pr*(1-.pr))|add)|sqrt)/length*1000|round/10)} end; group_by(.sport) | map(. as $S | {s:$S[0].sport, U:length} + ([["fA","fB","fF","fT","fM","fI","unt","ppnt","ppf"][] as $f | {key:$f, value:{all:($S|strat(.[$f])), A:($S|map(select(.fold=="A"))|strat(.[$f])), B:($S|map(select(.fold=="B"))|strat(.[$f])), p1:($S|prc(.[$f])), p0:($S|map(.[$f] = (if .[$f]==0 then 1 elif .[$f]==1 then 0 else null end))|prc(.[$f]))}}] | from_entries))' S/ulegs557.jsonl > S/p2_strat.json
```

Build order: (1) a first stage-1 build with the `//` Protected Picks bug, discarded; (2) a fixed build without `ts`/`tk`/`sd`/`a_aud`, on which p1 ran; (3) the final `rows557.jsonl` above, which adds only those four pass-through fields, so p1's flags, baseline and Protected Picks values are identical to it. `ulegs557.jsonl` (input to p2) was collapsed from build 3 with the stage-3 program minus `p2`.
