# CLA-417 scripts: rebound-chance conversion failure-mode review

Run from the repo root. Read-only: inputs are JSONL extracts under `research/loss_autopsy/`, `data/real_kalshi_combos.jsonl` (Dec 26 slate only, filtered by ticker date token) and sibling `CLA-138/228` extracts. No SQLite, parquet, network or Dec 27+ results were opened. `python3` was refused in this runner, so every executed step is an inline single-line `jq` program. `cla417_reb_postmortem.py` is a port that was **never executed**.

`S=research/claude_architect/reports/CLA-417_scripts`, `R=research/claude_architect/reports` (the real commands used absolute paths on the right of `>`).

## Files

| File | Rows | Content |
|---|---|---|
| `t_la.jsonl` | 8,440 | Every placed ticket-leg Dec 1–25 from `research/loss_autopsy/legs_all.jsonl`: `dt, tag, tkr, side, ask, res, act, thr, min, nl, nmiss, won, rb` (rebound leg), `prot`, `nm, pid, gid` |
| `t_d26.jsonl` | 1,727 | Every graded ticket-leg of the 38 Dec 26 tickets (last `leg_grades` row per tag; tickets with any Dec 27+ leg excluded) |
| `p417.jsonl` | 916 | Unique placed rebound legs Dec 1–26 (`dt + tkr + side`), `y`, `ntk` (tickets carrying it), `sole` (tickets where it was the only miss), joined as-of conversion features: `c20s` (shrunk 20-game conversion), `cvp` = ln(c20s / position conversion), `hot` = ln(c5s / c20s), `pbs` (binomial ladder, leg side), `mu0` (20-game mean rebounds), `pmin`, `disp`, `opp`; `j` = joined (648 of 916) |
| `p417_box.jsonl` | 582 | `p417` Dec 1–25 legs joined to the realised game in `CLA-228_scripts/hist228.jsonl`: `s` seconds, `ch` on-floor chances, `rb`, `ch36`, `conv`, exact three-way decomposition `dmin, dch, dcv` (rebounds), `mratio` = seconds / expected seconds |

## Programs (as run)

E1 placed ticket-legs Dec 1–25:
```
jq -c '{src:"la", dt:.date, tag, combo, tkr:.ticker, side, ask, res:.result, act:.actual, thr, min:.minutes, nl:.ticket_n_legs, nmiss:.ticket_n_missed, won:.ticket_won, pnl:.ticket_pnl, rb:(.ticker|test("REB")), prot:(.ticker|test("PROT")), nm:.player, pid:.player_id, gid:.event_id, starter, l5:.l5_min, cal:.cal_use}' research/loss_autopsy/legs_all.jsonl > S/t_la.jsonl
```

E2 Dec 26 ticket-legs (date-token filter keeps sealed Dec 27+ legs out):
```
grep '"leg_grades"' data/real_kalshi_combos.jsonl | jq -c 'select((.legs|type)=="array") | select([.legs[]? | (.market_ticker // "") | test("26DEC26")] | any) | select([.legs[]? | (.market_ticker // "") | test("26DEC2[7-9]|26DEC3|27JAN")] | any | not) | {tag, ga:.graded_at, gc:.graded_complete, legs:[.legs[] | {tkr:.market_ticker, side, ask:.side_ask, cal:.p_cal, res:.outcome, act:.expiration_value}]}' | jq -s -c 'group_by(.tag) | map(max_by(.ga)) | .[] | . as $t | ($t.legs|map(select(.res=="miss"))|length) as $nm | $t.legs[] | {src:"d26", dt:"2026-12-26", tag:$t.tag, gc:$t.gc, tkr, side, ask, cal, res, act:(.act|tonumber? // null), nl:($t.legs|length), nmiss:$nm, rb:(.tkr|test("REB")), prot:(.tkr|test("PROT"))}' > S/t_d26.jsonl
```

E3 unique placed rebound legs + features (`p417.jsonl`). Rung = last ticker segment (the `thr` field is null on *PROT rows; a regex on the player segment returns the jersey number — first-draft bug, fixed):
```
cat R/CLA-138_scripts/legs138x.jsonl R/CLA-228_scripts/fwd_dec26.jsonl S/t_la.jsonl S/t_d26.jsonl | jq -s -c 'def nk: (. // "") | ascii_downcase | gsub("[^a-z]";""); (map(select(has("f1") and .m == true)) | reduce .[] as $r ({}; .[$r.dt + "|" + ($r.nm|nk) + "|" + ($r.k|tostring) + "|" + $r.side + "|" + $r.src] = $r | if $r.tkr != null then .[$r.tkr + "|" + $r.side] = $r else . end)) as $X | (map(select(has("hot") and has("tkr") and .m == true)) | reduce .[] as $r ({}; .[$r.tkr + "|" + $r.side] = $r)) as $F | map(select(has("src") and (.src=="la" or .src=="d26") and .rb and (.res=="hit" or .res=="miss") and .ask != null)) | group_by(.dt + .tkr + .side) | map(.[0] + {ntk:length, sole:(map(select(.nmiss==1 and .res=="miss"))|length)}) | map(. as $l | ($l.tkr|split("-")|last|tonumber) as $kk | (if $l.src=="la" then ($X[$l.tkr + "|" + $l.side] // $X[$l.dt + "|" + ($l.nm|nk) + "|" + ($kk|tostring) + "|" + $l.side + "|std"]) else null end) as $a | (if $l.src=="d26" then $F[$l.tkr + "|" + $l.side] else null end) as $b | {src, dt, tkr, side, prot, ask, y:(if .res=="hit" then 1 else 0 end), act, k:$kk, ntk, sole, g:(.tkr|split("-")[1]), j:(($a != null) or ($b != null)), id:($a.id // $b.id // .pid), nm:($a.nm // $b.nm // .nm), c20s:($a.c20s // $b.c20s), cvp:(if $a != null then $a.f1 elif $b != null then $b.cvp else null end), hot:(if $a != null then $a.f2 elif $b != null then $b.hot else null end), pbs:(if $a != null then (if $l.side=="yes" then $a.pb else 1 - $a.pb end) elif $b != null then $b.pbs else null end), mu0:($a.mu0 // $b.mu0), pmin:($a.pmin // null), pos:($a.pos // $b.pos), disp:($a.f4 // null), opp:($a.f6 // null)}) | .[]' > S/p417.jsonl
```

E4 realised-game decomposition (`p417_box.jsonl`); identity from CLA-138 with expected seconds `se = pmin*60`, expected chance rate `re = 65/2160` per second, expected conversion `ce = c20s`:
```
cat R/CLA-228_scripts/hist228.jsonl S/p417.jsonl | jq -s -c '(map(select(has("sec") and has("d"))) | reduce .[] as $r ({}; .[$r.id + "|" + $r.d] = $r)) as $H | map(select(has("j") and .src=="la")) | map(. as $l | $H[($l.id // "") + "|" + $l.dt] as $o | select($o != null) | ($o.sec) as $s | ($o.dc + $o.oc) as $ch | ($o.dr + $o.orb) as $rb | ((.pmin // 0) * 60) as $se | (65/2160) as $re | (.c20s) as $ce | (if $s > 0 then $ch / $s else 0 end) as $ra | (if $ch > 0 then $rb / $ch else 0 end) as $ca | . + {s:$s, bmin:$o.min, ch:$ch, rb:$rb, se:$se, ch36:(if $s>0 then $ch/$s*2160 else null end), conv:$ca, dmin:(if $ce != null and $se > 0 then ($s - $se) * $re * $ce else null end), dch:(if $ce != null then $s * ($ra - $re) * $ce else null end), dcv:(if $ce != null then $s * $ra * ($ca - $ce) else null end), mratio:(if $se > 0 then $s/$se else null end)}) | .[]' > S/p417_box.jsonl
```
Summary: `jq -s -c 'group_by([.prot,.side,.y]) | map({k:[.[0].prot,.[0].side,.[0].y], n:length, cls:(map(if .mratio != null and .mratio < 0.75 then "minutes" elif .ch36 != null and .ch36 < 55 then "chances" else "conversion" end) | group_by(.) | map({(.[0]):length}) | add), dmin:(map(.dmin // empty)|add), dch:(map(.dch // empty)|add), dcv:(map(.dcv // empty)|add)})' S/p417_box.jsonl`

A1 ticket inventory:
```
cat S/t_la.jsonl S/t_d26.jsonl | jq -s -c 'map(select(.res=="hit" or .res=="miss" or .res=="void")) | group_by(.dt+.tag) | map({src:.[0].src, nl:length, nm:(map(select(.res=="miss"))|length), rbl:(map(select(.rb))|length), rbm:(map(select(.rb and .res=="miss"))|length)}) | group_by(.src) | map({src:.[0].src, tickets:length, with_reb:(map(select(.rbl>0))|length), won:(map(select(.nm==0))|length), lost_with_reb_miss:(map(select(.rbm>0))|length), all_misses_reb:(map(select(.rbm>0 and .rbm==.nm))|length), single_miss_reb:(map(select(.nm==1 and .rbm==1))|length), miss_total:(map(.nm)|add), reb_miss_total:(map(.rbm)|add), leg_total:(map(.nl)|add), reb_leg_total:(map(.rbl)|add)})'
```

A2 calibration by class and band (game-clustered SE) — see report section 3; program body identical to the `gap` helper below grouped by `[cls, band]` over unique legs from `t_la + t_d26`.

A3 leg-level two-sided counterfactual. `fl($r)` dispatches on a rule-name string (a filter stored inside an array is evaluated at construction):
```
jq -s -c 'def r(x): (x*1000|round)/1000; def gap: (length) as $n | if $n == 0 then {n:0} else ((map(.y - .ask)|add)/$n) as $m | (group_by(.g) | map((map(.y - .ask)|add) - length*$m)) as $d | {n:$n, miss:(map(select(.y==0))|length), hit:r(map(.y)|add/$n), ask:r(map(.ask)|add/$n), gap_pp:((($m*1000)|round)/10), se_pp:(((($d|map(.*.)|add)|sqrt)/$n*1000|round)/10), tk_miss:(map(select(.y==0)|.ntk)|add // 0), tk_hit:(map(select(.y==1)|.ntk)|add // 0), sole_saved:(map(.sole)|add)} end; def sd($r): if ($r|test("YES")) then "yes" elif ($r|test("NO")) then "no" else "any" end; def fl($r): if $r=="THIN" then (.ask >= 0.90 and .pbs != null and .pbs < 0.90) elif $r=="LOWCONV_YES" then (.cvp != null and .cvp < -0.2) elif $r=="HICONV_NO" then (.cvp != null and .cvp > 0.2) elif $r=="COLD_YES" then (.hot != null and .hot < -0.061) elif $r=="HOT_YES" then (.hot != null and .hot >= 0.061) elif $r=="HOT_NO" then (.hot != null and .hot >= 0.061) elif $r=="CUSH2_YES" then (.mu0 != null and .mu0/.k < 2) elif $r=="CUSH3_YES" then (.mu0 != null and .mu0/.k < 3) elif $r=="TIGHT_NO" then (.mu0 != null and .mu0 > 0 and .k/.mu0 < 1.5) elif $r=="PRICE_PROT_YES" then (.prot and .ask >= 0.90 and .ask < 0.96) else false end; map(select(.j)) as $J | ["THIN","LOWCONV_YES","HICONV_NO","COLD_YES","HOT_YES","HOT_NO","CUSH2_YES","CUSH3_YES","TIGHT_NO","PRICE_PROT_YES"][] as $q | ($J | map(select(sd($q) == "any" or .side == sd($q)))) as $P | {rule:$q, flagged:($P|map(select(fl($q)))|gap), rest:($P|map(select(fl($q)|not))|gap)}' S/p417.jsonl
```

A4 ticket-level drop replay (multiplier = 1 / product of remaining asks; an approximation, not the Kalshi combo price):
```
cat S/p417.jsonl S/t_la.jsonl S/t_d26.jsonl | jq -s -c 'def fl($r): if $r=="THIN" then (.ask >= 0.90 and .pbs != null and .pbs < 0.90) elif $r=="LOWCONV_YES" then (.side=="yes" and .cvp != null and .cvp < -0.2) elif $r=="HICONV_NO" then (.side=="no" and .cvp != null and .cvp > 0.2) elif $r=="TIGHT_NO" then (.side=="no" and .mu0 != null and .mu0 > 0 and .k/.mu0 < 1.5) elif $r=="PRICE_PROT_YES" then (.prot and .ask >= 0.90 and .ask < 0.96) elif $r=="ALL_REB" then true elif $r=="ALL_REB_MISS_ORACLE" then (.y == 0) else false end; (map(select(has("j"))) | reduce .[] as $p ({}; .[$p.dt + "|" + $p.tkr + "|" + $p.side] = $p)) as $P | map(select(has("nmiss") and (.res=="hit" or .res=="miss" or .res=="void"))) | group_by(.dt + "|" + .tag) as $T | ["NONE","THIN","LOWCONV_YES","HICONV_NO","TIGHT_NO","PRICE_PROT_YES","ALL_REB","ALL_REB_MISS_ORACLE"][] as $q | [$T[] | . as $legs | ($legs | map(. as $l | ($P[$l.dt + "|" + $l.tkr + "|" + $l.side]) as $p | . + {drop:(if $p == null or $q == "NONE" then false else ($p | fl($q)) end)})) as $L | {src:$L[0].src, base_miss:($L|map(select(.res=="miss"))|length), new_miss:($L|map(select(.res=="miss" and (.drop|not)))|length), dropped:($L|map(select(.drop))|length), dropped_hits:($L|map(select(.drop and .res=="hit"))|length), mult:($L|map(select(.drop|not) | select(.res != "void") | select(.ask != null and .ask > 0) | .ask)|reduce .[] as $a (1; . / $a))}] as $R | {rule:$q, tickets:($R|length), wins:($R|map(select(.new_miss==0))|length), flips:($R|map(select(.base_miss>0 and .new_miss==0))|length), flip_payout_per_1usd:($R|map(select(.base_miss>0 and .new_miss==0)|.mult)|map(.*10|round/10)), dropped_legs:($R|map(.dropped)|add), dropped_hits:($R|map(.dropped_hits)|add)}'
```

A5 passed vs placed tracker legs by conversion class: `legs138x.jsonl` std rows (`m`, width < 5c, ask ≥ 0.85), placed flag = key `dt|id|k|side` present in `p417.jsonl`; `cls` from `f1` at ±0.2; date-clustered `gap`. A6 tracker legs by rung / mean ratio `k/mu0` (ask ≥ 0.80) with Dec 3–15 / Dec 16–25 halves. A7 binomial disagreement `pbs − ask` at ±0.05, placed and tracker sets, ask 0.80–0.96. A8 Dec 26 forensic (class/band, exposure, disagreement × staleness from `fwd_dec26.jsonl` `last`). Bodies follow A3's `gap` helper with `.hit` (tracker) or `.y` (placed) as the outcome; they are reproduced in the report's appendix A.

## Traps found

- `legs_all.jsonl` `thr` and `stat` are null on *PROT rebound rows (493 rows); match markets on the ticker, take the rung from the last ticker segment.
- Only 87 of 493 *PROT ticket-leg rows carry `event_id`/`player_id`; realised box joins must go through the feature row's player id plus slate date (`hist228.jsonl`), and Dec 22–23 have no box on disk.
- `real_kalshi_combos.jsonl` holds several `leg_grades` rows per tag (graded_complete false then true); take `max_by(.graded_at)` per tag.
- Ticker date-token filter, not `slate_date`, keeps sealed Dec 27+ legs out (CLA-396 trap).
