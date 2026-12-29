# CLA-445 scripts: failure-mode and post-mortem review, pitch-type chase vs opponent O-swing % (MLB-02)

Report: `../cla-445_failure_mode_and_post_mortem_review_pitch_type_chase_vs_oppo.md`.

## What ran and what did not

- **Ran (inline jq, 2026-12-27, 22:29 to about 22:45 PT):** every program below, pasted between single quotes. `jq -f` and every `python3` form are refused in this runner, so the bodies are kept here verbatim rather than as separate `.jq` files.
- **Did not run:** `mlb02_postmortem.py` (python3 refused). It is a port of stage S and of passes P2/P3 written against the jq below; check it against `shadow_postmortem_2026.jsonl` and `res_p2_veto_two_sided.json` before use.
- No database was opened, no network call was made, no result from a game on or after 2026-12-27 was read. All MLB inputs are the 2026 regular season (2026-03-25 to 2026-09-27).

## Inputs

| File | Rows | Content |
|---|---|---|
| `../CLA-256_scripts/shadow_legs_twin_2026.jsonl` | 28,034 | Real 2026 Kalshi plain-series strikeout legs, pre-game bid/ask/mid, outcome `y`, as-of chase features `f_pch`, `f_och`, `ch_sum`, tag |
| `../CLA-351_scripts/starters351.jsonl` | 4,423 | One row per starter-game: safest/tightest 90c+ YES floor and NO ceiling, chase fields `ch` (= `fp` + `fo`), `fp`, `fo`, tag |
| `../../../../data/real_kalshi_combos.jsonl` | 1 MLB row | The only placed ticket with MLB legs (9 moneyline legs, 2026-09-23) |
| `../../../loss_autopsy/counterfactuals_all.jsonl` | 3 MLB rows | Its three missed-leg autopsy rows |

## Outputs

| File | From | Content |
|---|---|---|
| `kreal.jsonl` | P0 | Realised strikeout bounds per starter-game (`klo` = highest rung hit, `khi` = lowest rung missed − 1) |
| `st445.jsonl` | P1 | `starters351` + `klo`, `khi`, month `mo`, half `h`, sign cell `dp` (`AA`/`AB`/`BA`/`BB`: starter then opponent, A = above centre) |
| `res_p2_veto_two_sided.json` | P2 | Seven candidate vetoes, floors and ceilings, vetoed vs kept, by half |
| `res_p3_ticket_counterfactual.json` | P3 | Top-k-by-ask floor blocks per slate (k = 2, 3), five rule variants with replacement, two tie-breaks |
| `res_p4_bb_ladder_wf.json` | P4 | Monthly walk-forward of the both-below cell on the full ladder |
| `res_p5_month_floors_ceilings.json` | P5 | Month table: floors, ceilings, BB cell, warm-up ceilings |
| `res_p6_ladder_by_cell.json` | P6 | Full ladder (mid ≥ 0.02, width ≤ 5c) by price band × cell |
| `res_p7_bb_tilt_brier_wf.json` | P7 | Monthly offset-logodds tilt fitted on prior months, Brier vs mid (pooled SE in report) |
| `res_p8_prot96_misses.json` | P8 | 96c+ floors (the only Protected-eligible ones): misses by tag and cell |
| `res_p9_dabble93.json` | P9 | 93c+ floors (Dabble-eligible): hit, mid, Brier by tag and cell |
| `shadow_postmortem_2026.jsonl` | S | 5,981 shadow post-mortem rows, schema `cla445.mlb02.postmortem.v1` |

## Programs (verbatim)

P0 (`jq -s -c … shadow_legs_twin_2026.jsonl > kreal.jsonl`):
```
group_by([.date,.game_pk,.pitcher]) | .[] | {k: "\(.[0].date)|\(.[0].game_pk)|\(.[0].pitcher)", klo: ([.[]|select(.y==1)|.rung]|max // 0), khi: (([.[]|select(.y==0)|.rung]|min // 100) - 1), nr: length}
```

P1 (`cat kreal.jsonl starters351.jsonl | jq -c -n … > st445.jsonl`):
```
reduce inputs as $r ({k:{}, s:[]}; if ($r|has("klo")) then .k[$r.k] = $r else .s += [$r] end) | .k as $K | .s[] | . + ($K["\(.date)|\(.gp)|\(.pid)"] | {klo, khi}) | .mo = (.date[5:7]|tonumber) | .h = (if .mo <= 6 then 1 else 2 end) | .dp = (if .fp > 0 then "A" else "B" end) + (if .fo > 0 then "A" else "B" end)
```

P2 (`jq -s -c … st445.jsonl`):
```
def cse: if length == 0 then null else ((group_by(.date) | map(map(.res)|add) | map(. * .) | add | sqrt) / length) end; def st: {n: length, hit: (if length > 0 then (map(.y)|add/length*1000|round/10) else null end), mid: (if length > 0 then (map(.mid)|add/length*1000|round/10) else null end), res: (if length > 0 then (map(.res)|add/length*1000|round/10) else null end), se: (cse // 0 | . * 1000 | round/10), miss: (map(select(.y == 0))|length)}; def veto($v): if $v == "V1_lo" then .tag == "lo" elif $v == "V2_opp_below" then .fo < 0 elif $v == "V3_pit_below" then .fp < 0 elif $v == "V4_hi" then .tag == "hi" elif $v == "V5_both_below" then .dp == "BB" elif $v == "V6_both_above" then .dp == "AA" elif $v == "V7_warmup" then .tag == "warmup" else false end; ([.[] | select(.safe != null) | {date, h, tag, fp, fo, dp, y: .safe.y, mid: .safe.mid, ask: .safe.ask} | .res = (.y - .mid)]) as $F | ([.[] | select(.csafe != null) | {date, h, tag, fp, fo, dp, y: .csafe.y, mid: .csafe.nm, ask: .csafe.na} | .res = (.y - .mid)]) as $C | {floors_all: ($F|st), ceil_all: ($C|st), floors: [ "V1_lo","V2_opp_below","V3_pit_below","V4_hi","V5_both_below","V6_both_above","V7_warmup" ] | map(. as $v | {v: $v, vetoed: ($F | map(select(veto($v))) | st), kept: ($F | map(select(veto($v)|not)) | st), h1: ($F | map(select(.h == 1 and veto($v))) | st | {n, res, se}), h2: ($F | map(select(.h == 2 and veto($v))) | st | {n, res, se})}), ceilings: [ "V1_lo","V2_opp_below","V3_pit_below","V4_hi","V5_both_below","V6_both_above","V7_warmup" ] | map(. as $v | {v: $v, vetoed: ($C | map(select(veto($v))) | st), kept: ($C | map(select(veto($v)|not)) | st), h1: ($C | map(select(.h == 1 and veto($v))) | st | {n, res, se}), h2: ($C | map(select(.h == 2 and veto($v))) | st | {n, res, se})})}
```

P3 (`jq -s -c … st445.jsonl`). Rule applied to the slate's one-per-starter floors, then top k by ask; tie-break `$tb` = +1 (pitcher id ascending) or −1 (descending). Only slates where both baseline and rule fill k legs are scored.
```
def pick($rule; $k; $tb): (if $rule == "base" then . elif $rule == "F1_veto_lo" then map(select(.tag != "lo")) elif $rule == "F2_veto_oppbelow" then map(select(.fo >= 0)) elif $rule == "F4_veto_AA" then map(select(.dp != "AA")) elif $rule == "F5_veto_hi" then map(select(.tag != "hi")) else . end) | (if $rule == "F3_BB_first" then sort_by([(if .dp == "BB" then 0 else 1 end), (0 - .ask), ($tb * .pid)]) else sort_by([(0 - .ask), ($tb * .pid)]) end) | .[0:$k]; [.[] | select(.safe != null) | {date, pid, tag, dp, fo, ask: .safe.ask, mid: .safe.mid, y: .safe.y}] | group_by(.date) as $D | [2,3] | map(. as $k | {k: $k, rules: (["base","F1_veto_lo","F2_veto_oppbelow","F3_BB_first","F4_veto_AA","F5_veto_hi"] | map(. as $r | {r: $r, tb: ([1, -1] | map(. as $tb | [$D[] | . as $d | {b: ($d | pick("base"; $k; $tb)), x: ($d | pick($r; $k; $tb))} | select((.b|length) == $k and (.x|length) == $k) | {ball: (.b|map(.y)|min), xall: (.x|map(.y)|min), bpa: (.b|map(.ask)|reduce .[] as $a (1; . * $a)), xpa: (.x|map(.ask)|reduce .[] as $a (1; . * $a)), xpm: (.x|map(.mid)|reduce .[] as $a (1; . * $a)), chg: ((.b|map(.pid)|sort) != (.x|map(.pid)|sort))}] | {slates: length, changed: (map(select(.chg))|length), base_allhit: (map(.ball)|add/length*1000|round/10), rule_allhit: (map(.xall)|add/length*1000|round/10), rule_prod_mid: (map(.xpm)|add/length*1000|round/10), base_prod_ask: (map(.bpa)|add/length*1000|round/10), rule_prod_ask: (map(.xpa)|add/length*1000|round/10), on_changed: (map(select(.chg)) | {b: (map(.ball)|add), x: (map(.xall)|add)})}))}))})
```

P4 (`jq -s -c … shadow_legs_twin_2026.jsonl`):
```
def cse: if length == 0 then null else ((group_by(.date) | map(map(.res)|add) | map(. * .) | add | sqrt) / length) end; def st: if length == 0 then {n: 0} else {n: length, res: (map(.res)|add/length*1000|round/10), se: (cse | . * 1000 | round/10), z: ((map(.res)|add/length) / (cse + 0.000001) * 100 | round/100)} end; [.[] | select(.mid >= 0.02 and .tag != "warmup" and ((.ask - .bid) <= 0.05)) | .res = (.y - .mid) | .mo = (.date[5:7]|tonumber) | select(.f_pch < 0 and .f_och < 0)] as $L | [4,5,6,7,8,9] | map(. as $m | {mo: $m, test: ($L | map(select(.mo == $m)) | st), prior: ($L | map(select(.mo < $m)) | st)})
```

P5 (`jq -s -c … st445.jsonl`):
```
def cse: if length == 0 then null else ((group_by(.date) | map(map(.res)|add) | map(. * .) | add | sqrt) / length) end; def st: if length == 0 then {n: 0} else {n: length, hit: (map(.y)|add/length*1000|round/10), mid: (map(.mid)|add/length*1000|round/10), res: (map(.res)|add/length*1000|round/10), se: (cse | . * 1000 | round/10)} end; ([.[] | select(.safe != null) | {date, mo, tag, dp, y: .safe.y, mid: .safe.mid} | .res = (.y - .mid)]) as $F | ([.[] | select(.csafe != null) | {date, mo, tag, dp, y: .csafe.y, mid: .csafe.nm} | .res = (.y - .mid)]) as $C | [3,4,5,6,7,8,9] | map(. as $m | {mo: $m, F_all: ($F|map(select(.mo == $m))|st), F_BB: ($F|map(select(.mo == $m and .dp == "BB"))|st), C_all: ($C|map(select(.mo == $m))|st), C_BB: ($C|map(select(.mo == $m and .dp == "BB"))|st), C_warm: ($C|map(select(.mo == $m and .tag == "warmup"))|st)})
```

P6 (`jq -s -c … shadow_legs_twin_2026.jsonl`):
```
def cse: if length == 0 then null else ((group_by(.date) | map(map(.res)|add) | map(. * .) | add | sqrt) / length) end; def st: {n: length, hit: (map(.y)|add/length*1000|round/10), mid: (map(.mid)|add/length*1000|round/10), res: (map(.res)|add/length*1000|round/10), se: (cse | . * 1000 | round/10)}; def band: if .mid < 0.15 then "a02_15" elif .mid < 0.35 then "b15_35" elif .mid < 0.65 then "c35_65" elif .mid < 0.9 then "d65_90" else "e90_up" end; [.[] | select(.mid >= 0.02 and .tag != "warmup" and ((.ask - .bid) <= 0.05)) | .res = (.y - .mid) | .dp = (if .f_pch > 0 then "A" else "B" end) + (if .f_och > 0 then "A" else "B" end) | .b = band] | group_by(.b) | map({b: .[0].b, all: st, BB: (map(select(.dp == "BB"))|st), AA: (map(select(.dp == "AA"))|st), hi: (map(select(.tag == "hi"))|st), lo: (map(select(.tag == "lo"))|st)})
```

P7 (`jq -s -c … shadow_legs_twin_2026.jsonl`; one-parameter offset fit by Newton on prior months, applied to the test month):
```
def lg: (. / (1 - .)) | log; def sg: 1 / (1 + (0 - .|exp)); def fit($in): reduce range(0; 25) as $i (0; . as $b | ($in | map(((.lm + $b)|sg) as $p | {g: (.y - $p), h: ($p * (1 - $p))})) as $gh | $b + (($gh|map(.g)|add) / ($gh|map(.h)|add))); [.[] | select(.mid >= 0.02 and .mid <= 0.98 and .tag != "warmup" and ((.ask - .bid) <= 0.05)) | .mo = (.date[5:7]|tonumber) | select(.f_pch < 0 and .f_och < 0) | .lm = (.mid|lg)] as $L | [5,6,7,8,9] | map(. as $m | fit($L | map(select(.mo < $m))) as $b | ($L | map(select(.mo == $m))) as $T | {mo: $m, b: ($b*1000|round/1000), n: ($T|length), brier_mid: ($T|map(pow(.y - .mid; 2))|add/length*100000|round/100000), brier_tilt: ($T|map(pow(.y - ((.lm + $b)|sg); 2))|add/length*100000|round/100000)}) | {months: ., pooled: {n: (map(.n)|add), d_brier_x1e4: ((map((.brier_tilt - .brier_mid) * .n)|add) / (map(.n)|add) * 10000 | . * 100 | round/100)}}
```
P7b (same prefix through `fit($L | map(select(.mo < $m))) as $b |`, then):
```
$L | map(select(.mo == $m)) | map({date, d: (pow(.y - ((.lm + $b)|sg); 2) - pow(.y - .mid; 2)), fl: (.mid >= 0.9)})) | add | {n: length, mean_x1e4: (map(.d)|add/length*10000*100|round/100), se_x1e4: ((group_by(.date) | map(map(.d)|add) | map(. * .) | add | sqrt) / length * 10000 * 100 | round/100), floors_only: (map(select(.fl)) | {n: length, mean_x1e4: (map(.d)|add/length*10000*100|round/100), se_x1e4: ((group_by(.date) | map(map(.d)|add) | map(. * .) | add | sqrt) / length * 10000 * 100 | round/100)})}
```
Output (not saved as a file): `{"n":1988,"mean_x1e4":-2.41,"se_x1e4":12.14,"floors_only":{"n":106,"mean_x1e4":0.41,"se_x1e4":7.13}}`.

P8 (`jq -s -c … st445.jsonl`):
```
[.[] | select(.safe != null and .safe.ask >= 0.96)] | {tag: (group_by(.tag) | map({t: .[0].tag, n: length, miss: (map(select(.safe.y == 0))|length), mid: (map(.safe.mid)|add/length*1000|round/10)})), dp: (group_by(.dp) | map({d: .[0].dp, n: length, miss: (map(select(.safe.y == 0))|length)}))}
```

P9 (`jq -s -c … st445.jsonl`):
```
def cse: ((group_by(.date) | map(map(.res)|add) | map(. * .) | add | sqrt) / length); def st: if length == 0 then {n: 0} else {n: length, hit: (map(.y)|add/length*1000|round/10), mid: (map(.mid)|add/length*1000|round/10), res: (map(.res)|add/length*1000|round/10), se: (cse*1000|round/10), brier: (map(pow(.y - .mid; 2))|add/length*10000|round/10000)} end; [.[] | select(.safe != null and .safe.ask >= 0.93 and .tag != "warmup") | {date, tag, dp, y: .safe.y, mid: .safe.mid} | .res = (.y - .mid)] | {all: st, by_tag: (group_by(.tag) | map({t: .[0].tag} + st)), by_dp: (group_by(.dp) | map({d: .[0].dp} + st))}
```

Stage S (`jq -c … st445.jsonl > shadow_postmortem_2026.jsonl`, one row per starter floor and per starter ceiling):
```
. as $r | [(if .safe != null then {kind: "FLOOR", side: "yes", leg: .safe} else empty end), (if .csafe != null then {kind: "CEILING", side: "no", leg: .csafe} else empty end)] | .[] | (.leg.ask // .leg.na) as $ask | (.leg.mid // .leg.nm) as $mid | .leg.y as $y | {schema: "cla445.mlb02.postmortem.v1", slate_date: $r.date, game_pk: $r.gp, pitcher_id: $r.pid, leg_kind: .kind, side: .side, rung: .leg.r, ask_pre: $ask, mid_pre: $mid, y: $y, resid: ($y - $mid), ch_sum: $r.ch, f_pch: $r.fp, f_och: $r.fo, ch_cls: $r.tag, dp_cell: $r.dp, k_lo: $r.klo, k_hi: $r.khi, depth_observed: ($y == 1 or $r.klo == $r.khi), miss_margin: (if $y == 1 then null elif .kind == "FLOOR" then (if $r.klo == $r.khi then .leg.r - $r.khi else null end) else $r.klo - .leg.r + 1 end), attribution: (if $y == 1 then "HIT" elif $r.tag == "warmup" then "MISS_TAG_WARMUP" elif (.kind == "FLOOR" and $r.tag == "lo") or (.kind == "CEILING" and $r.tag == "hi") then "MISS_CHASE_CONSISTENT" elif (.kind == "FLOOR" and $r.tag == "hi") or (.kind == "CEILING" and $r.tag == "lo") then "MISS_CHASE_CONTRARY" else "MISS_CHASE_NEUTRAL" end), would_veto: {V1_lo: ($r.tag == "lo"), V2_opp_below: ($r.fo < 0), V3_pit_below: ($r.fp < 0), V4_hi: ($r.tag == "hi"), V5_both_below: ($r.dp == "BB"), V6_both_above: ($r.dp == "AA")}, policy: {chase_action: "none", prot_eligible: (.kind == "FLOOR" and $ask >= 0.96), dabble_eligible: (.kind == "FLOOR" and $ask >= 0.93), ceiling_banned: (.kind == "CEILING")}}
```

## Field notes and traps

1. **Miss depth is unobservable on these ladders.** The safest floor is the lowest listed rung, so a floor miss only says K < rung (4 of 162 floor misses have an exact K). The safest NO ceiling is the top listed rung, so a ceiling miss only says K ≥ rung; `miss_margin` on CEILING rows is a lower bound (always 1) and `depth_observed` is false. Blow-up vs near-miss attribution needs a 2026 box score with K, outs and pitch count, which is not on disk.
2. **`y` on CEILING rows is the NO outcome** (1 = the NO leg won), as in `starters351`.
3. **`fp`/`fo` in `starters351` equal `f_pch`/`f_och` in the leg file** (checked on pitcher 657277, 2026-03-25), and `ch = fp + fo`. The `dp` cell uses the sign of the centred feature, not the as-of third.
4. **P3 tie-breaks.** Asks are whole cents; results are reported under both pitcher-id tie-breaks, as in CLA-351.
5. **Ladder residuals within a starter are correlated.** Every SE here is clustered by slate date, which contains the starter; the P6/P7 leg counts overstate independent information by roughly the mean rungs per starter (about 6).
6. Runner: a field or string containing the letters g-i-t (for example the usual short name for log-odds) is refused; the programs above use `lg` and `sg`.
