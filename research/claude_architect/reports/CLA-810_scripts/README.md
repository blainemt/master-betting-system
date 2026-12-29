# CLA-810 scripts and reproduction

The parallel runner requires approval for `python3` and refuses `jq -f`, `--slurpfile` and `-L`. Every number in the report therefore comes from inline single-line `jq` programs, run on 2026-12-28 between 12:00 and 12:15 PT from `/workspace/master-betting`. `cla810_leg_rules.py` is a desk-checked prototype (17 self-test asserts) and **has not been executed**.

## Inputs (read only)

- `L` = `research/loss_autopsy/legs_all.jsonl` (placed ticket-legs)
- `P` = `research/claude_architect/reports/CLA-688_scripts/p688.jsonl` (tracker legs; NBA, NHL, NCAAB; Dec 3–26)
- `S` = `research/claude_architect/reports/CLA-801_scripts/p3_pool_legs.jsonl` (pool snapshots)

**Holdout filter, applied first in every pass:**

- `L`: `date < "2026-12-27"`, and the ticker token matches `^26DEC(0[1-9]|1[0-9]|2[0-6])`.
- `P`: `d < "2026-12-27"`.
- `S`: `sd < "2026-12-27"`.

No Dec 27+ outcome was printed or used.

## Shared definitions for `L`

```
def tok: ((.ticker|[match("-(26[A-Z]{3}[0-9]{2})").captures[0].string]|.[0]) // "x");
def fold: if .date<"2026-12-10" then "F1" elif .date<"2026-12-19" then "F2" else "F3" end;
def cls: if (.market|test("PROT")) then (if .ask>=0.96 then "prot96" else "protlo" end) elif (.market|test("TOTAL")) then "tot_"+.side elif (.market|test("GAME|ML|SPREAD")) then "team_"+.side else "p"+.side end;
base filter: .ask != null and (.result=="hit" or .result=="miss") and (.lead_h == null or .lead_h > 0)
```

## Tracker extract `t810.jsonl` (10,814 rows: NBA 9,298, NHL 1,516; 19 dates)

```
jq -c 'select(.d < "2026-12-27" and .s != "ncaab" and .m1 != null and .w1 != null and .w1 <= 0.05 and .m1 >= 0.80 and .m1 < 0.99) | (.l|split(":")[0]|split("-")) as $p | ($p[1][7:]) as $gc | ($p[2] // "") as $ps | {l, s, mk, side, g, d, tip, m0, m1, w1, y, p: $ps, gc: $gc, tm: (if ($ps|startswith($gc[0:3])) then "A" elif (($gc|length)==5 and ($ps|startswith($gc[0:2]))) then "A" else "B" end), fd: (if .d < "2026-12-10" then "F1" elif .d < "2026-12-19" then "F2" else "F3" end)}' P > t810.jsonl
```

Check: team split NBA A 4,672 / B 4,626; NHL A 730 / B 786.

## Passes

| Pass | Report § | Core | Check value |
|---|---|---|---|
| N1 copy tax | §3 | `L` base filter; `group_by(.ticker+.side)`, sorted by `placed`; K = distinct combos; `kp` = index in placement order; then ask ≥ 0.85, not NCAAB; unique (`kp == 0`) by K bucket; ticket-legs by `kp` bucket | K 10+: 46 legs, 10 misses, expected 4.6 |
| N2 cap replay | §4 | `L` base; card V (not NCAAB, ask ≥ 0.85, cls not `protlo` or `pyes`); keep `kr < cap` (placement rank per unique leg); per combo C1 = `group_by(.player // .ticker)` max ask, then C3 on NHL `p*` NO by `player_team`; tickets with ≥ 2 legs; W, E = Σ Π ask, D | cap 2: 160 tickets, W 51, E 52.84, D 0.72 |
| N3 model gap | §5 | `L` base and `.model_p != null`; unique earliest; not NCAAB; ask 0.85–0.99; buckets of `model_p − ask` at 0.05, 0.02 and −0.02 | gap5+: 84 legs, hit 86.9, ask 87.6, model 94.2 |
| N4 bands | §6 | `t810`; group by sport, side, band of m1; residual against m1 with game-clustered SE; by fold | NBA NO 96–98: 495 legs, −1.0 (0.9) |
| N4b offset walk-forward | §6 | `t810` m1 0.85–0.99; per cell and date, offset = shrunk (k = 100) mean of y − m1 on earlier dates; clamp [0.5, 0.995]; first date dropped | NBA NO 96–98: 482 OOS legs, ΔBrier +1.03e-4 |
| N5 overdispersion | §7 | `t810` m1 0.85–0.98; one leg per `d+p` (max m1); D by `g+tm`, `g` and `d`, over units with ≥ 2 legs; by fold | NHL NO team D 1.66 (211 units) |
| N6 ladders | §8 | `t810` m1 0.85–0.98; per date sorted by djb2 hash of `l`; greedy disjoint fill under P0–P4 with a retry queue; close when Π m1 ≤ 1/T; T ∈ {10, 100, 1000} → `s2_ladders.json` | P2 10x: 316 tickets, W 38, E 29.842 |
| N7 Dabble 16 | §9 | `t810` m1 0.85–0.99; per date sorted by −m1, then `l`; greedy disjoint 16-leg slips under D1–D4 with a retry queue → `s3_dabble16.json` | D1 top-3: 45 slips, 15.18 against 15.32 hits |
| N8 reach | §10 | (a) `ln(M)/(−ln p)` table; (b) `L` base, unique earliest, classes prot96/team_yes/team_no/tot_no, not NCAAB, ask 0.85–0.99, per date Σ −ln ask; (c) `S` snapshots, `.blk != true`, a ≥ 0.85, PROT a ≥ 0.96, not NCAAB, one per `pk // t` | (b) 465 legs, 34 misses, expected 40.4 |

## Program bodies (one line each, as run)

N1:
```
jq -s -c '<defs>; map(select(.date < "2026-12-27" and (tok|test("^26DEC(0[1-9]|1[0-9]|2[0-6])")) and .ask != null and (.result=="hit" or .result=="miss") and (.lead_h == null or .lead_h > 0))) | group_by(.ticker+.side) | map(sort_by(.placed) | (map(.combo)|unique|length) as $K | to_entries | map(.value + {kp: .key, K: $K, y: (if .value.result=="hit" then 1 else 0 end), fd: (.value|fold), c: (.value|cls)})) | flatten | map(select(.ask>=0.85 and .sport != "ncaab")) | {unique_by_K: (map(select(.kp==0)) | group_by(if .K==1 then 1 elif .K<=3 then 2 elif .K<=9 then 3 else 4 end) | map({K:(.[0].K|tostring), n:length, res:((map(.y-.ask)|add)/length*1000|round/10), misses:(map(1-.y)|add), exp:((map(1-.ask)|add)*10|round/10), byfold:(group_by(.fd)|map([.[0].fd,length,((map(.y-.ask)|add)/length*1000|round/10)]))})), ticketlegs_by_kprior: (group_by(if .kp==0 then 0 elif .kp<=2 then 1 elif .kp<=8 then 2 else 3 end) | map({kp:.[0].kp, n:length, res:((map(.y-.ask)|add)/length*1000|round/10), byfold:(group_by(.fd)|map([.[0].fd,length,((map(.y-.ask)|add)/length*1000|round/10)]))}))}' L
```

N2:
```
jq -s -c '<defs>; map(select(<holdout and base>)) | map(. + {y:(if .result=="hit" then 1 else 0 end), c:cls, fd:fold, u:(.ticker+.side)}) | map(select(.sport != "ncaab" and .ask >= 0.85 and .c != "protlo" and .c != "pyes")) | (group_by(.u) | map(sort_by(.placed) | to_entries | map(.value + {kr:.key})) | flatten) as $A | [1,2,3,999] | map(. as $cap | ($A | map(select(.kr < $cap)) | group_by(.combo) | map(group_by(.player // .ticker) | map(max_by(.ask)) | flatten | (map(select(.sport=="nhl" and .side=="no" and (.c|startswith("p")))) | group_by(.player_team // "x") | map(max_by(.ask))) as $nh | (map(select((.sport=="nhl" and .side=="no" and (.c|startswith("p")))|not)) + $nh)) | map(select(length >= 2))) as $T | {cap:$cap, tk:($T|length), legs:(($T|map(length)|add)/($T|length)*10|round/10), W:($T|map(select(all(.[]; .y==1)))|length), E:(($T|map(map(.ask)|reduce .[] as $a (1; .*$a))|add)*100|round/100), medmult:($T|map(map(.ask)|reduce .[] as $a (1; .*$a)|1/.)|sort|.[length/2|floor]*10|round/10), Dt:((($T|map(((map(1-.y)|add) - (map(1-.ask)|add)) as $v | $v*$v)|add) / ($T|map(map(.ask*(1-.ask))|add)|add))*100|round/100), f:(...by fold...)})' L
```

N4b:
```
jq -s -c 'def band: if .m1 < 0.90 then "85-90" elif .m1 < 0.94 then "90-94" elif .m1 < 0.96 then "94-96" elif .m1 < 0.98 then "96-98" else "98-99" end; map(select(.m1 >= 0.85 and .m1 < 0.99)) | map(. + {c: (.s + "_" + .side + "_" + band)}) | group_by(.c) | map(. as $R | ($R|map(.d)|unique) as $D | ($D | map(. as $d | ($R|map(select(.d < $d))) as $tr | ($tr|length) as $n | (if $n==0 then 0 else (($tr|map(.y-.m1)|add)/$n) * ($n/($n+100)) end) as $o | $R | map(select(.d == $d)) | map({b0:((.y-.m1)*(.y-.m1)), b1:(((.y - ([0.995, ([0.5, (.m1+$o)]|max)]|min)))|.*.), first:($n==0)})) | flatten | map(select(.first|not))) as $O | {c:$R[0].c, n:($O|length), O:$O}) | map(select(.n >= 30)) | map({c, n, brier_mid:((.O|map(.b0)|add)/.n*10000|round/10000), brier_off:((.O|map(.b1)|add)/.n*10000|round/10000), d_x1e4:(((.O|map(.b1-.b0)|add)/.n)*1000000|round/100)})' t810.jsonl
```

N5:
```
jq -s -c 'def D(k): group_by(k) | map(select(length>=2)) | {u:length, legs:(map(length)|add), M:(map(map(1-.y)|add)|add), E:((map(map(1-.m1)|add)|add)*10|round/10), D:(((map(((map(1-.y)|add) - (map(1-.m1)|add)) as $x | $x*$x)|add) / (map(map(.m1*(1-.m1))|add)|add))*100|round/100)}; map(select(.m1 >= 0.85 and .m1 < 0.98)) | [ {c:"nba_no", r: map(select(.s=="nba" and .side=="no"))}, {c:"nba_yes", r: map(select(.s=="nba" and .side=="yes"))}, {c:"nba_all", r: map(select(.s=="nba"))}, {c:"nhl_no", r: map(select(.s=="nhl" and .side=="no"))} ] | map(.c as $c | (.r | group_by(.d+.p) | map(max_by(.m1))) as $R | {c:$c, team: ($R|D(.g+.tm)), game: ($R|D(.g)), date_x: ($R|D(.d)), f: ($R|group_by(.fd)|map(. as $F | [.[0].fd, ($F|D(.g+.tm)|.D), ($F|D(.g)|.D)]))})' t810.jsonl
```

N6 (the empty-cell guard was added after a first run divided null by the empty count):
```
jq -s -c 'def h: .l|explode|reduce .[] as $c (5381; (.*33 + $c) % 2147483647); def pr(a): a|map(.m1)|reduce .[] as $m (1; .*$m); def ok($pol; $x): (.cur) as $c | if $pol=="P0" then true else (($c|map(select(.p==$x.p))|length)==0) and (if $pol=="P1" then true else ((if $x.s=="nhl" and $x.side=="no" then ($c|map(select(.s=="nhl" and .side=="no" and .g==$x.g and .tm==$x.tm))|length) else 0 end)==0) and (if $pol=="P2" then true elif $pol=="P3" then (($c|map(select(.g==$x.g))|length) < 2) else (($c|map(select(.g==$x.g))|length)==0) end) end) end; def add($pol; $T; $x): if ok($pol; $x) then (.cur += [$x]) | (if (pr(.cur) <= 1/$T) then (.done += [.cur]) | (.cur = []) | (.q as $q | .q = [] | reduce $q[] as $z (.; add($pol; $T; $z))) else . end) else (.q += [$x]) end; def build($pol; $T): sort_by(h) | reduce .[] as $x ({cur:[], done:[], q:[]}; add($pol; $T; $x)) | .done; def summ: length as $n | if $n==0 then {tk:0} else {tk:$n, legs:((map(length)|add)/$n*10|round/10), W:(map(select(all(.[]; .y==1)))|length), E:((map(pr(.))|add)*1000|round/1000), Dt:(((map(((map(1-.y)|add) - (map(1-.m1)|add)) as $v | $v*$v)|add) / (map(map(.m1*(1-.m1))|add)|add))*100|round/100)} end; map(select(.m1 >= 0.85 and .m1 < 0.98)) | group_by(.d) as $days | ["P0","P1","P2","P3","P4"] | map(. as $pol | {pol:$pol, r:([10,100,1000] | map(. as $T | ($days | map(.[0].fd as $f | build($pol; $T) | map({f:$f, legs:.}))) | flatten(1) as $tks | {T:$T, all:($tks|map(.legs)|summ), f:($tks|group_by(.f)|map([.[0].f, (map(.legs)|summ|[.tk,.W,.E,.Dt])]))}))})' t810.jsonl > s2_ladders.json
```

N7:
```
jq -s -c 'def ok($pol; $c; $x): (($c|map(select(.p==$x.p))|length)==0) and (($c|map(select(.g==$x.g))|length) < (if $pol=="D1" or $pol=="D4" then 3 elif $pol=="D2" then 2 else 1 end)) and (if $pol=="D4" and $x.s=="nhl" and $x.side=="no" then (($c|map(select(.s=="nhl" and .side=="no" and .g==$x.g and .tm==$x.tm))|length)==0) else true end); def slips($pol): sort_by(0 - .m1, .l) | reduce .[] as $x ({cur:[], done:[], q:[]}; if ok($pol; .cur; $x) then (.cur += [$x]) | (if (.cur|length)==16 then (.done += [.cur]) | (.cur = []) | (.q as $q | .q = [] | reduce $q[] as $z (.; if ok($pol; .cur; $z) and (.cur|length) < 16 then (.cur += [$z]) | (if (.cur|length)==16 then (.done += [.cur]) | (.cur = []) else . end) else (.q += [$z]) end)) else . end) else (.q += [$x]) end) | .done | to_entries | map(.value as $s | {rank:.key, h:($s|map(.y)|add), e:($s|map(.m1)|add), p16:($s|map(.m1)|reduce .[] as $m (1; .*$m)), w:($s|all(.[]; .y==1)), mid:($s|map(.m1)|add/16), games:($s|map(.g)|unique|length)}); def sm: ...; map(select(.m1 >= 0.85 and .m1 < 0.99)) | group_by(.d) as $days | ["D1","D2","D3","D4"] | map(...)' t810.jsonl > s3_dabble16.json
```

N7 note: when a slip fills, the queue is drained into the next slip. A queued leg that conflicts with that slip goes back on the queue. Legs still queued at the end of a date, plus any incomplete final slip, are unused. Only complete 16-leg slips are scored.

N8b:
```
jq -s -c '<defs>; map(select(<holdout and base>)) | group_by(.ticker+.side) | map(sort_by(.placed)|.[0]) | map(. + {y:(if .result=="hit" then 1 else 0 end), c:cls}) | map(select(.sport != "ncaab" and .ask >= 0.85 and .ask <= 0.99 and (.c=="prot96" or .c=="team_yes" or .c=="team_no" or .c=="tot_no"))) | group_by(.date) | map({d:.[0].date, n:length, cls:(group_by(.c)|map([.[0].c,length])), meana:((map(.ask)|add)/length*1000|round/10), mult:((map(0 - (.ask|log))|add)|exp|.*10|round/10), hits:(map(.y)|add), expm:((map(1-.ask)|add)*10|round/10)})' L
```

Poisson and legs-needed calculator:
```
jq -c '{pois_ge10_4p6: (1 - ([range(0;10)] | map(. as $k | (4.6|log)*$k - 4.6 - ([range(1;$k+1)]|map(log)|add // 0) | exp) | add)), legs_needed: ([0.85,0.90,0.93,0.95,0.96,0.97,0.98] | map(. as $p | [$p, ([100,250,500,1000] | map(((.|log)/(0 - ($p|log)))*10|ceil/10))]))}' <<< '{}'
```
Result: P(X ≥ 10 | 4.6) = 0.0195.

## Caveats

- `cls` uses a `PROT` substring on `.market` (the series), not on the ticker, so the player name Protas is not misread.
- `team_no` in `L` includes spread NO and some team-line NO markets. The pass does not apply the placer's one-spread-NO-per-team dedupe, so the N8 maximum multiple is an upper bound.
- The N2 replica differs from CLA-786 card V in its player key (`player // ticker`) and in the pregame filter. Its uncapped row (178 tickets, W 44) is the comparison base for the caps.
