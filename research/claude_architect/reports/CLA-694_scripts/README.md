# CLA-694 scripts: walk-forward follow-through on CLA-652 (pass 2)

Every number comes from one-line `jq` programs over files already on disk, run from `/workspace/master-betting` with absolute paths. `python3 -c` needed approval in this runner, so `cla694_covered_stack_v2.py` is an **unexecuted** port. No SQLite, no network, no orders, no RFQs.

Holdout: graded rows are on games dated Dec 25 or earlier (tracker panel) and Dec 26 or earlier (placed panel). The Dec 27 and Dec 28 pool snapshots are read for **quotes only**; no results.

## Inputs (reused, not modified)

| File | Rows | From |
|---|---|---|
| `reports/CLA-635_scripts/st635.jsonl` | 29,674 graded tracker legs, Dec 3–25 (NBA, NCAAB, NHL), F/H/L quotes | CLA-635 |
| `reports/CLA-644_scripts/j644.jsonl` | 7,272 placed legs, with tracker F/H/L mids and the CLA-182 placement stamp (`hz` minutes to tip) | CLA-644 |
| `data/prewarm_pool/pool_20261227T*.json`, `pool_20261228T0431.json` | 66 snapshots, quotes only | prewarm pool |

## Outputs

| File | What |
|---|---|
| `wf694.jsonl` | Tracker panel plus walk-forward haircuts: `pLa = la − mean(la − y)` and `pLm = lm − mean(lm − y)` per sport × width bucket, fitted on strictly earlier dates (asks 0.75–0.99), shrunk with 50 pseudo-rows at zero; same for the H quote (`pHa`, `pHm`) |
| `w1_arms.jsonl` | Six arms × three floors × two decision quotes (L, H) × two groups (NBA+NHL, NCAAB), test dates Dec 8–25 |
| `w2_decomp.jsonl` | The X set (admitted by the placer, rejected by the v1 covered stack) split into tight/mid-low, wide/mid-ok, wide/mid-low; count of bid < 0.30 legs |
| `w3_family_week.jsonl` | P0 / P2 / X by leg family and by week (L quote, floors 0.85 and 0.90) |
| `w4_placed_preplacement_mid.json` | Placed pregame legs: floor checked on the last tracker quote at or before placement |
| `w5_placed_diff.json` | Placed legs: game-clustered fail-minus-pass difference, vs floor and vs ask |
| `w6_pool_snapshots.jsonl` | Shadow v1 verdicts on 66 pool snapshots, plus placer-admissible counts |
| `w7_ticket_math.json` | Hit/ask ratio, 8-leg and 16-leg all-hit (independence) for P0 / P2 / X |
| `w8_estimator_brier.json` | Common-universe Brier of ask, mid, walk-forward ask, walk-forward mid; 90%+ calibration buckets |
| `cla694_covered_stack_v2.py` | Unexecuted port of the v2 gate (`--self-test`, 8 cases) |

## Arms (W1)

`a`, `m`, `w` are the ask, mid and width at the decision quote (L = last pre-tip, H = CLA-635 H quote). Every arm also requires `a ≤ 0.99`.

| Arm | Admit if | p claimed |
|---|---|---|
| P0 placer today | `a ≥ F` and `w ≤ 0.08` | ask |
| P1 | P0 and `m ≥ F` | mid |
| P2 covered stack v1 | P1 and `w ≤ 0.05` and bid ≥ 0.30 | mid |
| P3 learned ask | `w ≤ 0.08` and `pa ≥ F` | pa |
| P4 learned mid | `w ≤ 0.08` and `pm ≥ F` | pm |
| X | P0 and not P2 | ask |

## Programs (as run)

Panel build (`wf694.jsonl`):

```
jq -s -c 'def wb(w): if 0.0201 > w then "a" elif 0.0401 > w then "b" elif 0.0501 > w then "c" elif 0.0801 > w then "d" else "e" end; map(. + {kL: ("L|" + .s + "|" + wb(.lw)), kH: ("H|" + .s + "|" + wb(.hw))}) | group_by(.d) | reduce .[] as $D ({S: {}, out: []}; .S as $S | .out += [$D[] | . as $r | ($S[$r.kL] // {n: 0, ea: 0, em: 0}) as $cL | ($S[$r.kH] // {n: 0, ea: 0, em: 0}) as $cH | {l, g, d, s, m, sd, y, la, lm, lw, ha, hm, hw, lmin, hh, li, hi, pLa: ($r.la - $cL.ea/($cL.n + 50)), pLm: ($r.lm - $cL.em/($cL.n + 50)), pHa: ($r.ha - $cH.ea/($cH.n + 50)), pHm: ($r.hm - $cH.em/($cH.n + 50)), nL: $cL.n, nH: $cH.n}] | reduce ($D[] | select(.la > 0.7499 and 0.9901 > .la)) as $r (.; .S[$r.kL].n += 1 | .S[$r.kL].ea += ($r.la - $r.y) | .S[$r.kL].em += ($r.lm - $r.y)) | reduce ($D[] | select(.ha > 0.7499 and 0.9901 > .ha)) as $r (.; .S[$r.kH].n += 1 | .S[$r.kH].ea += ($r.ha - $r.y) | .S[$r.kH].em += ($r.hm - $r.y))) | .out[]' reports/CLA-635_scripts/st635.jsonl > reports/CLA-694_scripts/wf694.jsonl
```

The fit for date D uses only rows with `d < D` (the accumulator is updated after the day's rows are scored). A first build fitted on all prices; it was replaced by this one (asks 0.75–0.99) before any arm was scored.

W1 (`w1_arms.jsonl`):

```
jq -s -c 'def zc(R; f): (R|length) as $n | (R|map(f)|add/$n) as $mu | (R|group_by(.g)|map(map(f - $mu)|add|. * .)|add) as $v | (if $v > 0 then ($mu/(($v|sqrt)/$n)*100|round/100) else null end); def r3: . * 1000 | round / 1000; def cell(R; $F): if (R|length) == 0 then {n: 0} else {n: (R|length), g: (R|map(.g)|unique|length), hit: (R|map(.y)|add/length|r3), p: (R|map(.p)|add/length|r3), hmf: (((R|map(.y)|add/length) - $F)*1000|round/10), zf: zc(R; .y - $F), cal: (R|map(.y - .p)|add/length*1000|round/10), zc: zc(R; .y - .p), br: (R|map(pow(.y - .p; 2))|add/length*10000|round/10000)} end; def sel($k; $F): if $k == "P0" then select(.a > $F - 0.0001 and 0.9901 > .a and 0.0801 > .w) | . + {p: .a} elif $k == "P1" then select(.a > $F - 0.0001 and 0.9901 > .a and 0.0801 > .w and .m > $F - 0.0001) | . + {p: .m} elif $k == "P2" then select(.a > $F - 0.0001 and 0.9901 > .a and 0.0501 > .w and .m > $F - 0.0001 and (.m - .w/2) > 0.2999) | . + {p: .m} elif $k == "P3" then select(0.9901 > .a and 0.0801 > .w and .pa > $F - 0.0001) | . + {p: .pa} elif $k == "P4" then select(0.9901 > .a and 0.0801 > .w and .pm > $F - 0.0001) | . + {p: .pm} else select(.a > $F - 0.0001 and 0.9901 > .a and 0.0801 > .w and ((.m > $F - 0.0001 and 0.0501 > .w and (.m - .w/2) > 0.2999)|not)) | . + {p: .a} end; map(select(.d > "2026-12-07")) | (map({g, d, s, y, q: "L", a: .la, m: .lm, w: .lw, pa: .pLa, pm: .pLm}) + map({g, d, s, y, q: "H", a: .ha, m: .hm, w: .hw, pa: .pHa, pm: .pHm})) as $A | [ ["L","H"][] as $q | ["live", "ncaab"][] as $grp | [0.85, 0.90, 0.95][] as $F | ($A | map(select(.q == $q and (if $grp == "ncaab" then .s == "ncaab" else .s != "ncaab" end)))) as $B | {q: $q, grp: $grp, F: $F} + (["P0","P1","P2","P3","P4","X"] | map(. as $k | {key: $k, value: cell([$B[] | sel($k; $F)]; $F)}) | from_entries) ] | .[]' reports/CLA-694_scripts/wf694.jsonl > reports/CLA-694_scripts/w1_arms.jsonl
```

`zf` is the game-clustered z of `y − F`; `zc` of `y − p`.

W2 (`w2_decomp.jsonl`):

```
jq -s -c 'def zc(R; f): ...same...; def r3: . * 1000 | round / 1000; def cell(R; $F): if (R|length) == 0 then {n: 0} else {n: (R|length), g: (R|map(.g)|unique|length), hit: (R|map(.y)|add/length|r3), mid: (R|map(.lm)|add/length|r3), ask: (R|map(.la)|add/length|r3), hmf: (((R|map(.y)|add/length) - $F)*1000|round/10), zf: zc(R; .y - $F), zmid: zc(R; .y - .lm), zask: zc(R; .y - .la)} end; map(select(.d > "2026-12-07" and 0.9901 > .la and 0.0801 > .lw)) as $A | [ ["live","ncaab"][] as $grp | [0.85, 0.90, 0.95][] as $F | ($A | map(select((if $grp == "ncaab" then .s == "ncaab" else .s != "ncaab" end) and .la > $F - 0.0001))) as $B | {grp: $grp, F: $F, X1_tight_midlow: cell($B|map(select(0.0501 > .lw and $F - 0.0001 > .lm)); $F), X2_wide_midok: cell($B|map(select(.lw > 0.0501 and .lm > $F - 0.0001)); $F), X3_wide_midlow: cell($B|map(select(.lw > 0.0501 and $F - 0.0001 > .lm)); $F), bid_lt30: ($B|map(select(0.30 > (.lm - .lw/2)))|length)} ] | .[]' reports/CLA-694_scripts/wf694.jsonl > reports/CLA-694_scripts/w2_decomp.jsonl
```

W3 (`w3_family_week.jsonl`): families are `nba_player_yes_floor` (s nba, sd yes), `nba_player_no_ceiling`, `nhl_player_no`, `ncaab_total_no_tail`, `ncaab_spread_no`, `ncaab_total_yes`, `ncaab_spread_yes`, `ncaab_ml_yes`; weeks Dec 8–14, 15–21, 22–25. Cells use the same `cell` with the claimed p (ask for P0 and X, mid for P2).

```
jq -s -c '<zc, r3>; def cell(R; $F; pf): ... br: (R|map(pow(.y - pf; 2))|add/length*10000|round/10000) ...; def fam: if .s == "nba" and .sd == "yes" then "nba_player_yes_floor" elif .s == "nba" then "nba_player_no_ceiling" elif .s == "nhl" then "nhl_player_" + .sd elif .m == "total" and .sd == "no" then "ncaab_total_no_tail" elif .m == "spread" and .sd == "no" then "ncaab_spread_no" elif .m == "total" then "ncaab_total_yes" elif .m == "spread" then "ncaab_spread_yes" else "ncaab_ml_yes" end; def wk: if "2026-12-15" > .d then "w1_dec08_14" elif "2026-12-22" > .d then "w2_dec15_21" else "w3_dec22_25" end; map(select(.d > "2026-12-07" and 0.9901 > .la and 0.0801 > .lw) | . + {fam: fam, wk: wk}) as $A | [0.85, 0.90] | map(. as $F | ($A|map(select(.la > $F - 0.0001))) as $B | {F: $F, by_family: ($B|group_by(.fam)|map(. as $R | {fam: .[0].fam, P0: cell($R; $F; .la), P2: cell($R|map(select(.lm > $F - 0.0001 and 0.0501 > .lw)); $F; .lm), X: cell($R|map(select((.lm > $F - 0.0001 and 0.0501 > .lw)|not)); $F; .la)})), by_week_live: (...same on s != ncaab grouped by wk...)})|.[]'
```

W4 / W5 (placed legs). Decision quote = the latest tracker quote whose time-to-tip is at least the placement's `hz`: L if `lmin ≥ hz`, else H if `hh·60 ≥ hz`, else F if `fh·60 ≥ hz`. Pregame placements only (`hz > 0`), ask ≤ 0.99. Pass = quote mid ≥ F and quote width ≤ 5¢.

```
jq -s -c 'def dz(R; f): (R|map(select(.fl == 1))) as $Fa | (R|map(select(.fl == 0))) as $Pa | ($Fa|length) as $nf | ($Pa|length) as $np | ($Fa|map(f)|add/$nf) as $mf | ($Pa|map(f)|add/$np) as $mp | (R|group_by(.gk)|map(map(if .fl == 1 then (f - $mf)/$nf else (0 - (f - $mp))/$np end)|add|. * .)|add|sqrt) as $se | {nf: $nf, np: $np, fail_minus_pass_pp: (($mf - $mp)*1000|round/10), z: ((($mf - $mp)/$se)*100|round/100)}; map(select(.ins and .inp and .hz != null and .hz > 0 and .a != null and 0.9901 > .a) | (if .lmin > .hz - 0.001 then {qm: .lm, qw: .lw} elif (.hh*60) > .hz - 0.001 then {qm: .hm, qw: .hw} elif (.fh*60) > .hz - 0.001 then {qm: .fm, qw: .fw} else {qm: null, qw: null} end) as $q | . + $q | select(.qm != null) | . + {per: (if .d > "2026-12-14" then "late" else "early" end)}) as $A | [0.85, 0.90] | map(. as $F | ($A|map(select(.a > $F - 0.0001) | . + {fl: (if (.qm > $F - 0.0001 and 0.0501 > .qw) then 0 else 1 end)})) as $B | {F: $F, all_vs_floor: dz($B; .y), all_vs_ask: dz($B; .y - .a), live_vs_ask: dz($B|map(select(.sp != "ncaab")); .y - .a), early_vs_ask: dz($B|map(select(.per == "early")); .y - .a), late_vs_ask: dz($B|map(select(.per == "late")); .y - .a), nba_no_vs_ask: dz($B|map(select(.sp == "nba" and .cls == "prop_no_ceiling")); .y - .a), nba_yes_vs_ask: dz($B|map(select(.sp == "nba" and .cls == "std_prop_yes")); .y - .a), nhl_vs_ask: dz($B|map(select(.sp == "nhl")); .y - .a), ncaab_vs_ask: dz($B|map(select(.sp == "ncaab")); .y - .a)})' reports/CLA-644_scripts/j644.jsonl > reports/CLA-694_scripts/w5_placed_diff.json
```

`dz` is a game-clustered two-sample difference: each row's influence is `(r − m_fail)/n_fail` or `−(r − m_pass)/n_pass`; the influences are summed by game and squared.

W6 (`w6_pool_snapshots.jsonl`, quotes only):

```
cat data/prewarm_pool/pool_20261227T*.json data/prewarm_pool/pool_20261228T0431.json | jq -c 'def fl: 0.90; .generated_pt as $gen | [.legs[] | (.side_ask // 0) as $a | (.side_bid // 0) as $b | (($a + $b)/2) as $m | ($a - $b) as $w | [ (if .phase != "pregame" then "B_INGAME" else empty end), (if $w > 0.0501 then "B_WIDE_GT5C" else empty end), (if 0.30 > $b then "B_ONE_SIDED_BID_LT30" else empty end), (if .kind == "prot_prop" and .side == "yes" and (0.9599 > $a or $w > 0.0401) then "B_PROT_YES_LT96_OR_GT4C" else empty end), (if fl - 0.0001 > $m then "B_MID_BELOW_FLOOR" else empty end) ] as $blk | {t: (.ticker + ":" + .side), kind, sport, ph: .phase, a: $a, m: $m, w: $w, v: (if ($blk|length) > 0 then "BLOCK" elif (.sport == "NHL" or ((.injury_status // "Not listed") != "Not listed")) then "HOLD" else "ELIG" end), blk: $blk, placer_ok90: ($a > 0.8999 and 0.0801 > $w and .phase == "pregame")}] as $L | {gen: $gen, n: ($L|length), live: ($L|map(select(.ph != "pregame"))|length), v: ($L|group_by(.v)|map([.[0].v, length])), prot_ok: ($L|map(select(.kind == "prot_prop" and (.blk|index("B_PROT_YES_LT96_OR_GT4C")|not)))|length), placer_ok90: ($L|map(select(.placer_ok90))|length), placer_ok90_but_block: ($L|map(select(.placer_ok90 and .v == "BLOCK"))|length), elig_tix: ($L|map(select(.v == "ELIG"))|map(.t))}' > reports/CLA-694_scripts/w6_pool_snapshots.jsonl
```

Churn between consecutive snapshots:

```
jq -s -c '[range(1; length) as $i | (.[$i-1].elig_tix) as $p | (.[$i].elig_tix) as $c | {gen: .[$i].gen, stay: ([$c[] | select(. as $x | $p | index([$x]))]|length), new: ([$c[] | select(. as $x | ($p | index([$x])) | not)]|length), gone: ([$p[] | select(. as $x | ($c | index([$x])) | not)]|length)}] | {pairs: length, sum_stay: (map(.stay)|add), sum_new: (map(.new)|add), sum_gone: (map(.gone)|add), daytime: (map(select(.gen > "2026-12-27T08" and "2026-12-27T15" > .gen))|{pairs: length, stay: (map(.stay)|add), new: (map(.new)|add), gone: (map(.gone)|add)})}' reports/CLA-694_scripts/w6_pool_snapshots.jsonl
```

Block reasons among placer-admissible legs (four snapshots; `pool_20261227T1205.json` does not exist, so three printed):

```
cat data/prewarm_pool/pool_20261227T0805.json data/prewarm_pool/pool_20261227T1451.json data/prewarm_pool/pool_20261228T0431.json | jq -c '.generated_pt as $gen | [.legs[] | (.side_ask // 0) as $a | (.side_bid // 0) as $b | (($a + $b)/2) as $m | ($a - $b) as $w | select($a > 0.8999 and 0.0801 > $w and .phase == "pregame") | {kind, sp: .sport, why: ([ (if $w > 0.0501 then "W5to8" else empty end), (if .kind == "prot_prop" and .side == "yes" and (0.9599 > $a or $w > 0.0401) then "PROT" else empty end), (if 0.8999 > $m then "MID" else empty end) ]|join("+"))}] | {gen: $gen, n: length, by_kind_reason: (group_by([.kind, .why])|map([.[0].kind, .[0].why, length]))}'
```

W7 (`w7_ticket_math.json`):

```
jq -s -c 'map(select(.d > "2026-12-07" and .s != "ncaab" and 0.9901 > .la and 0.0801 > .lw)) as $A | [0.85, 0.90, 0.95] | map(. as $F | ($A|map(select(.la > $F - 0.0001))) as $P0 | ($P0|map(select(.lm > $F - 0.0001 and 0.0501 > .lw))) as $P2 | ($P0|map(select((.lm > $F - 0.0001 and 0.0501 > .lw)|not))) as $X | [$P0, $P2, $X] | map((map(.y)|add/length) as $h | (map(.la)|add/length) as $a | {n: length, hit: ($h*1000|round/1000), ask: ($a*1000|round/1000), ev_ratio: ($h/$a*1000|round/1000), t8: (pow($h; 8)*1000|round/1000), t8_ask: (pow($a; 8)*1000|round/1000), d16: (pow($h; 16)*1000|round/1000)}) | {F: $F, P0: .[0], P2: .[1], X: .[2]})' reports/CLA-694_scripts/wf694.jsonl > reports/CLA-694_scripts/w7_ticket_math.json
```

W8 (`w8_estimator_brier.json`):

```
jq -s -c 'def r4: . * 10000 | round / 10000; def pb(R; f; g): (R|length) as $n | (R|map(pow(.y - f; 2) - pow(.y - g; 2))|add/$n) as $mu | (R|group_by(.g)|map(map(pow(.y - f; 2) - pow(.y - g; 2) - $mu)|add|. * .)|add|sqrt/$n) as $se | {d: ($mu*100000|round/100000), z: (($mu/$se)*100|round/100)}; def bk(R; f): R|map(. + {pp: f})|map(select(.pp > 0.8999))|group_by(if .pp > 0.9599 then "c_96_99" elif .pp > 0.9299 then "b_93_96" else "a_90_93" end)|map({b: (if .[0].pp > 0.9599 then "96-99" elif .[0].pp > 0.9299 then "93-96" else "90-93" end), n: length, hit: (map(.y)|add/length*1000|round/1000), p: (map(.pp)|add/length*1000|round/1000)}); map(select(.d > "2026-12-07" and .la > 0.7999 and 0.9901 > .la and 0.0801 > .lw)) as $A | ["live","ncaab"] | map(. as $grp | ($A|map(select(if $grp == "ncaab" then .s == "ncaab" else .s != "ncaab" end))) as $B | {grp: $grp, n: ($B|length), g: ($B|map(.g)|unique|length), brier: {ask: ($B|map(pow(.y - .la; 2))|add/length|r4), mid: ($B|map(pow(.y - .lm; 2))|add/length|r4), wf_ask: ($B|map(pow(.y - .pLa; 2))|add/length|r4), wf_mid: ($B|map(pow(.y - .pLm; 2))|add/length|r4)}, mid_minus_ask: pb($B; .lm; .la), wfask_minus_mid: pb($B; .pLa; .lm), wfmid_minus_mid: pb($B; .pLm; .lm), cal90_ask: bk($B; .la), cal90_mid: bk($B; .lm), cal90_wfask: bk($B; .pLa)})' reports/CLA-694_scripts/wf694.jsonl > reports/CLA-694_scripts/w8_estimator_brier.json
```

The test window Dec 8–25 holds 13 NBA+NHL tracker days.

## Check values

- `wf694.jsonl`: 29,674 rows; NBA Dec 25 tight legs `la − pLa` mean 0.004; wide (> 5¢) 0.149 under the first (all-price) fit, replaced.
- W1 L/live/0.90: P0 n 3,639 hit 0.927; P2 n 2,940 hit 0.934; X n 699 hit 0.897.
- W5 F 0.90 all vs ask: fail − pass −5.9 pp, z −3.02.
- W6: 66 snapshots; 04:31 Dec 28 BLOCK 140 / ELIG 23 / HOLD 8 (matches CLA-652).
