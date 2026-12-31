# CLA-916 scripts: opponent shot-blocking rate (NHL-02), walk-forward pass 4

Built 2026-12-30 PT by Claude Architect worker 2. Inline `jq` only (`python3 <script>` and DuckDB are refused in this runner). `cla916_block_tag.py` was **never executed**. No SQLite opened, no parquet read, no network call, no paid compute. Report: `../cla-916_walk_forward_validation_opponent_shot_blocking_rate.md`. `R` = `/workspace/master-betting/research/claude_architect/reports` (type absolute paths out on both sides of a redirect; shell variables are refused).

## Files

| File | Rows | Content |
|---|---:|---|
| `nhl916.jsonl` | 2,400 | NHL `KXNHLPTS` tracker legs Dec 3–26 (from `CLA-781_scripts/g781.jsonl`) with team/opponent (from `CLA-614_scripts/nhl_mv614.jsonl`) and the opponent defence's as-of features from `CLA-614_scripts/nhl_blkout614.jsonl`: `idx` (block index, K 600), `sfa` (shots-allowed index, K 10), `raw` (block share), `n` games. `y` = leg won, `m` = mid at tip − 30 min, `a`/`b` ask/bid, `w` width in cents, `qa` quote age in minutes |
| `wf916.jsonl` | 11 + 1,617 | `k:"w"` fold rows (`w1`..`w4` weights, `c1`/`c2` block cuts, `s2` shots cut) and `k:"p"` out-of-fold NO legs with `e` (clipped mid), `p1` recalibrated mid, `p2` + block index, `p3` + shots allowed, `p4` S1 flag, `tb` walk-forward block tercile, `s1` flag |
| `nba916.jsonl` | 15,094 | NBA prop legs in `g781` (points, rebounds, assists, threes; both sides) with `op`, `on` (opponent games before tip), `odbr` (as-of opponent block rate, 300 pseudo-2PA to 0.0993) built from `CLA-521_scripts/nba_def521.jsonl` |
| `multiple_testing_ledger.jsonl` | 8 | One row per test family |
| `cla916_block_tag.py` | | Unexecuted Python port of the tag-only shadow builder with `--selftest` |

## Golden values

- `nhl916.jsonl`: 2,400 rows, 0 unjoined, 32 opponents, min `n` 25; NO legs 2,339 with hit 0.8303, mean mid 0.8197; block index terciles 0.978 / 1.024; 540 NO legs at mid ≥ 0.90.
- `wf916.jsonl`: 11 test dates (Dec 7 – Dec 26), 1,617 out-of-fold legs; last-fold block coefficient 0.156, S1 coefficient −0.470; mid ≥ 0.90 high tercile 123 of 125.
- `nba916.jsonl`: assists NO 1,915 legs, hit 0.8402, mid 0.8359; min `on` 13. F521-1 universe (assists NO, mid ≥ 0.90, width ≤ 5, `on` ≥ 8): 597 legs, 104 on Dec 22/23/26.
- Tail totals: 595 games, 431 eligible, 324 test games on 43 dates; 10+ goals 29.

## Build programs (as run)

`nhl916.jsonl`:
```
jq -n -c 'def mp: {"LA":"LAK","NJ":"NJD","SJ":"SJS","TB":"TBL","UTAH":"UTA"} as $M | ($M[.] // .); reduce inputs as $r ({D:[], L:[], T:{}}; if $r.def != null then .D += [$r] elif $r.s == "nhl" then .L += [$r] elif $r.gm != null then .T[$r.l] = {tm:$r.tm, gm:$r.gm} else . end) | .T as $T | .L as $L | .D as $D | ($L | map(.d) | unique) as $dates | ($dates | map(. as $d | {key:$d, value: (($D | map(select(.d < $d))) as $h | ($h|map(.bm)|add) as $lb | ($h|map(.att)|add) as $la | ($h|map(.shs)|add) as $ls | ($h|length) as $ltg | ($lb/$la) as $bl | ($ls/$ltg) as $sl | ($h | group_by(.def) | map({key:.[0].def, value:{n:length, bk:(map(.bm)|add), af:(map(.att)|add), sf:(map(.shs)|add)}} | .value += {idx: (((.value.bk + 600*$bl)/(.value.af+600))/$bl), sfa: (((.value.sf + 10*$sl)/(.value.n+10))/$sl), raw:(.value.bk/.value.af)}) | from_entries))}) | from_entries) as $F | $L[] | . as $r | $T[$r.l] as $t | select($t != null) | ($t.gm | split("@") | map(mp)) as $g | ($t.tm|mp) as $tm | (if $g[0] == $tm then $g[1] else $g[0] end) as $op | $F[$r.d][$op] as $f | {l:$r.l, d:$r.d, g:$r.g, side:$r.side, thr:$r.thr, y:$r.y, m:$r.m, a:$r.a1, b:$r.b1, w:$r.w, qa:$r.qa, cp:$r.cp1, tm:$tm, op:$op, home:($g[1]==$tm), idx:$f.idx, sfa:$f.sfa, n:$f.n, raw:$f.raw}' R/CLA-614_scripts/nhl_blkout614.jsonl R/CLA-614_scripts/nhl_mv614.jsonl R/CLA-781_scripts/g781.jsonl > R/CLA-916_scripts/nhl916.jsonl
```

Shared fitting helpers (from `CLA-904_scripts/README.md`; `fit` = 8 Newton steps of a logistic regression on `xv[0:K]`, start slope 1 on column 1, ridge on columns 2+):
```
def lg: (. / (1 - .)) | log; def sig: 1 / (1 + ((0 - .) | exp)); def clip($a; $b): if . < $a then $a elif . > $b then $b else . end; def dot($w; $x): reduce range(0; ($w|length)) as $j (0; . + $w[$j] * $x[$j]); def solve($A; $b): ($b|length) as $n | reduce range(0; $n) as $i ({A: $A, b: $b}; (.A[$i][$i]) as $p | .A[$i] = (.A[$i] | map(. / $p)) | .b[$i] = (.b[$i] / $p) | reduce (range(0; $n) | select(. != $i)) as $r (.; (.A[$r][$i]) as $f | .A[$r] = ([range(0; $n) as $c | .A[$r][$c] - $f * .A[$i][$c]]) | .b[$r] = (.b[$r] - $f * .b[$i]))) | .b; def fit($rows; $K; $lam): reduce range(0; 8) as $it ([range(0; $K) | if . == 1 then 1 else 0 end]; . as $w | (reduce $rows[] as $r ({g: [range(0; $K) | 0], H: [range(0; $K) | [range(0; $K) | 0]]}; (dot($w; $r.xv[0:$K]) | sig) as $p | ($p * (1 - $p)) as $v | reduce range(0; $K) as $a (.; .g[$a] += ($r.y - $p) * $r.xv[$a] | reduce range(0; $K) as $b (.; .H[$a][$b] += $v * $r.xv[$a] * $r.xv[$b])))) as $s | (reduce range(2; $K) as $a ($s; .g[$a] -= $lam * $w[$a] | .H[$a][$a] += $lam)) as $s2 | solve($s2.H; $s2.g) as $d | [range(0; $K) as $j | $w[$j] + $d[$j]]);
```

`wf916.jsonl` (helpers above, then):
```
[inputs | select(.side=="no") | . + {dt:.d, e:(.m|clip(0.02;0.98))}] as $R | ($R|map(.d)|unique) as $D | range(4; $D|length) as $i | $D[$i] as $t | ($R|map(select(.d < $t))) as $tr | ($R|map(select(.d == $t))) as $te | ($tr|map(.idx)|sort) as $qi | ($tr|map(.sfa)|sort) as $qs | ($qi|length) as $n | $qi[($n/3|floor)] as $c1 | $qi[(2*$n/3|floor)] as $c2 | $qs[(2*$n/3|floor)] as $s2 | def xv: [1, (.e|lg), ((.idx-1)/0.05), ((.sfa-1)/0.06), (if .idx < $c1 and .sfa >= $s2 then 1 else 0 end)]; ($tr | map(. + {xv: xv})) as $trx | fit($trx; 2; 1) as $w1 | fit($trx; 3; 1) as $w2 | fit($trx; 4; 1) as $w3 | fit(($trx|map(.xv = [.xv[0], .xv[1], .xv[4]])); 3; 1) as $w4 | ({d:$t, k:"w", n:($tr|length), w1:$w1, w2:$w2, w3:$w3, w4:$w4, c1:$c1, c2:$c2, s2:$s2}), ($te[] | . + {xv: xv} | . + {k:"p", p1:(dot($w1; .xv[0:2])|sig), p2:(dot($w2; .xv[0:3])|sig), p3:(dot($w3; .xv[0:4])|sig), p4:(dot($w4; [.xv[0],.xv[1],.xv[4]])|sig), tb:(if .idx < $c1 then 0 elif .idx < $c2 then 1 else 2 end), s1:.xv[4]} | del(.xv))
```
run as `jq -n -c '<helpers> <program>' R/CLA-916_scripts/nhl916.jsonl > R/CLA-916_scripts/wf916.jsonl`.

`nba916.jsonl`:
```
jq -n -c 'def mp: {"GSW":"GS","NOP":"NO","NYK":"NY","SAS":"SA","UTA":"UTAH","WAS":"WSH"} as $M | ($M[.] // .); reduce inputs as $r ({D:{}, L:[]}; if $r.o2pa != null then .D[$r.t] += [{t: (($r.d[0:16] + ":00Z") | fromdateiso8601), blk: $r.blk, o2pa: $r.o2pa}] elif ($r.s == "nba" and $r.prop == true and $r.m != null and $r.y != null) then .L += [$r] else . end) | .D as $D | .L[] | . as $r | ($r.l|split("-")) as $p | ($p[2][0:3]|mp) as $tm | ($r.g[7:10]|mp) as $aw | ($r.g[10:13]|mp) as $hm | (if $aw == $tm then $hm else $aw end) as $op | (($D[$op] // []) | map(select(.t < ($r.tip - 1800)))) as $h | {l: $r.l, d: $r.d, g: $r.g, mk: $r.mk, side: $r.side, thr: $r.thr, y: $r.y, m: $r.m, a: $r.a1, b: $r.b1, w: $r.w, qa: $r.qa, tm: $tm, op: $op, id: $p[2], on: ($h|length), odbr: ((($h|map(.blk)|add // 0) + 0.0993*300) / (($h|map(.o2pa)|add // 0) + 300))}' R/CLA-521_scripts/nba_def521.jsonl R/CLA-781_scripts/g781.jsonl > R/CLA-916_scripts/nba916.jsonl
```

## Scoring helpers (used in every analysis pass)

```
def tt(f): (group_by(.dt) | map(map(f) | add)) as $c | ($c | length) as $C | (($c | add) / $C) as $m | (($c | map((. - $m) * (. - $m)) | add) / ($C - 1) | sqrt) as $sd | if $sd == 0 then null else ($m / ($sd / ($C | sqrt))) end;
def br(f): (map((f - .y) * (f - .y)) | add / length);
def cs(f): length as $n | ((map(f) | add) / $n) as $m | (group_by(.dt) | map((map(f) | add) - length * $m)) as $dd | ($dd | length) as $C | [$m, ((($dd | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n)];
def bz: {n: length, hit: (map(.y)|add), exp: (map(.m)|add), z: ((map(.y - .m)|add) / ((map(.m*(1-.m))|add)|sqrt))};
def sc(r; f): (map(f) | add / length) as $m | (map((f - $m) * (f - $m)) | add / length | sqrt) as $s | (map(r) | add / length) as $rm | (group_by(.dt) | map(map(((f - $m) / $s) * ((r) - $rm)) | add)) as $c | ($c | add) as $S | {pts: ($S / length * 100), z: ($S / ($c | map(. * .) | add | sqrt))};
def pick(f; $n): group_by(.dt) | map((sort_by(0 - f) | reduce .[] as $r ({ids: {}, out: []}; if (.out | length) < $n and (.ids[$r.id] == null) then .ids[$r.id] = 1 | .out += [$r] else . end) | .out));
```

- Brier gain of arm B over A: `br(A) − br(B)`; t = `tt(((A − .y)^2) − ((B − .y)^2))` over date clusters. `tt` divides by zero on a single date (Dec 26 alone); use `bz` there.
- `cs` swaps `.dt` for `.g + .op` to cluster by opponent-game (NBA passes).
- NBA terciles: `def tb: if .odbr < 0.09567 then 0 elif .odbr < 0.10540 then 1 else 2 end;`
- Unseen NBA dates: `["2026-12-22","2026-12-23","2026-12-26"]`.

## Analysis passes (inputs → report section)

| Section | Input | Pass |
|---|---|---|
| 4.2 | `wf916.jsonl` `k=="w"` | print `w2[2]`, `w4[2]`, cuts |
| 4.3 | `wf916.jsonl` `k=="p"` | `br`/`tt` gains of `p1..p4` vs `e`, and `p2` vs `p1`, by mid band, width and quote age |
| 4.4 | same | `cs(.y − .m)`, `cs(.y − .a)`, `bz` by `tb` and `s1` inside each band; `sc(.y − .m; .idx)` |
| 4.5 | same | `bz` by `tb` for `d ≤ 12-12`, `12-12 < d < 12-26`, `d == 12-26`; group by `.op`, `.d`, `.thr` |
| 4.6 | same, `id = .l|split("-")[2]` | `pick(.e; 8)`, `pick(.p2; 8)`, `pick(.idx; 8)`, `pick(0 − .idx; 8)`, top 4 variants; veto counts; calibration bins on `.e` and `.p2` |
| 5.1 | `nba916.jsonl` assists NO, `m ≥ 0.90`, `w ≤ 5`, `on ≥ 8` | `bz` and opponent-game `cs` by `tb`, seen vs unseen; frozen shift Brier |
| 5.2 | `nba916.jsonl` assists NO, `w ≤ 5`, `on ≥ 8` | `fit` K = 2 and 3 on all prices and on `m ≥ 0.85`, `xv = [1, logit(e), (odbr − 0.0993)/0.008]`, per-date expanding, 14 test dates |
| 5.3, 6 | `nba916.jsonl` + `CLA-910_scripts/pl910.jsonl` (`d < 2026-12-27`) | map `g + "|" + op` → `odbr`; placed legs by `cls`, `ser`, ask band and `tb`, gap vs ask `a` |
| 6 (check) | `nba916.jsonl` YES, `0.80 ≤ m < 0.96` | points + threes by `tb`, `d ≤ 12-18` vs `d ≥ 12-21` |
| 7 | `CLA-614_scripts/nhl_blkout614.jsonl` | per date as-of `idx` (K 600) per defence, `G` = mean of the two, both `n ≥ 10`; per test game (from Nov 8) tercile cuts from earlier eligible games (≥ 60); rates of total ≥ 8, 9, 10 and ≤ 4 |

## Traps met

- `data/raw/nhl_box/` now contains 25 games dated Dec 27–29 (sealed). Filter `gameDate < "2026-12-27"` before reading any score. One sealed header was printed by accident here and not used.
- `data/raw/nhl_pbp` and `nhl_rightrail` hold only `ARCHIVED_TO_DRIVE.md`. The CLA-150 (`tg150`, `gf150`, `pl150`, `legs150`, `kl150`) and CLA-240 (`stage_a_games`, `stage_b_asof`, `kl240`, `placed240`) extracts are gone; `nhl_blkout614.jsonl` is the surviving team block table.
- Grouping NBA legs by game alone mixes two opponents in one cluster; group by `.g + .op`.
- A grep pattern containing a backtick, a `for` loop, `python3 -c` and `python3 <file>` are all refused.
- `g781` NHL legs cover Dec 3–21 and Dec 26 only (no Dec 22 or 23 tracker legs; the NHL had no games Dec 23–25).
