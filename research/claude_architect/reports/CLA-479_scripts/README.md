# CLA-479 scripts: failure-mode and post-mortem review, "2. Top actionable discoveries across the harvest"

Written Dec 27, 2026, 11:20 PM to about 11:55 PM PT, by Claude Architect worker 6.

- Every number in the report came from a single-line inline `jq` program. Each ran from the repo root, with absolute paths on both sides of every redirect.
- The runner refused `python3 -c`. So `cla479_harvest_flags_shadow.py` was **not executed**. Its first run should be `python3 cla479_harvest_flags_shadow.py --selftest`, which must print `selftest ok`.
- No SQLite database, network call, RFQ or order was used. Every input row is dated Dec 26, 2026 or earlier, and no Dec 27+ result was opened.

`R` = `/workspace/master-betting/research/claude_architect/reports` and `O` = `R/CLA-479_scripts`. The runner refuses shell variables, so write both out in full when pasting.

## Inputs (re-used, not copied)

| File | Rows | What |
|---|---:|---|
| `R/CLA-473_scripts/pl473.jsonl` | 9,481 | Placed ticket-legs, Dec 3–26: ask `a`, bid `b`, `mid`, `cp`, `cpt`, `kap`, post-placement move `mv`, result `y` |
| `R/CLA-466_scripts/plc_late.jsonl` | 7,363 | Hours from placement to start (`hrs`; negative = in play), keyed ticket + market + side |
| `R/CLA-465_scripts/legs465b.jsonl` | 10,953 | Last tracker quote before placement (`tl_t`, `tl_a`, `tl_b`), keyed ticket + market + side |
| `R/CLA-286_scripts/s4_trk_flags.jsonl` | 26,977 | Tracked universe legs: first and last ask/mid (`fa`, `fm`, `la`, `lm`), `tight`, `y`, `g` |
| `R/CLA-088_scripts/legs_u.jsonl` | 902 in-16 graded | Dabble slip legs: model or blended probability `pf`, `hit`, `slip`, `date` |

## Build: `p479.jsonl` (9,481 rows), then `p479i.jsonl` (same rows plus `iso`)

```
cat R/CLA-466_scripts/plc_late.jsonl R/CLA-465_scripts/legs465b.jsonl R/CLA-473_scripts/pl473.jsonl | jq -c -n 'reduce inputs as $r ({H:{}, Q:{}, A:[]}; if ($r|has("hrs")) then .H[$r.tk+"|"+$r.m+"|"+$r.s] = $r.hrs elif ($r|has("tl_t")) then .Q[$r.ticket+"|"+$r.tk+"|"+$r.sd] = {tlt:$r.tl_t, tla:$r.tl_a, tlb:$r.tl_b, tpre:$r.tpre, stat:$r.stat, pl:$r.pl} else .A += [$r] end) | .H as $H | .Q as $Q | .A[] | ($Q[.ticket+"|"+.tk+"|"+.sd] // {}) as $q | . + {hrs:$H[.ticket+"|"+.tk+"|"+.sd], tlt:$q.tlt, tla:$q.tla, tlb:$q.tlb, tpre:$q.tpre, stat:$q.stat, pmv:(if ($q.tla != null and $q.tlb != null and $q.tlb > 0 and .mid != null) then (((.mid - ($q.tla + $q.tlb)/2)*100)|round) else null end)}' > O/p479.jsonl
```

Check values: 9,481 rows, 232 tickets, `hrs` on 7,363 and `pmv` on 4,617.

- `pmv` is the pre-placement move: placement mid minus the last tracker mid before placement, in cents, on the bet side.
- On NO legs the median is 0, and only 36 of 3,357 move by more than 10c, so the tracker quote is on the same side.

```
cat O/iso_rows.jsonl O/p479.jsonl | jq -c -n 'reduce inputs as $r ({I:{}, A:[]}; if ($r|has("src")) then (if $r.src == "P" then .I[$r.tk+"|"+$r.sd+"|"+$r.d] = $r.iso else . end) else .A += [$r] end) | .I as $I | .A[] | . + {iso:$I[.tk+"|"+.sd+"|"+.d]}' > O/p479i.jsonl
```

Check: 8,025 rows have `iso`, and 147 placements have `iso <= mid − 0.02`.

## Stage: walk-forward isotonic (`iso_rows.jsonl`, 30,307 rows)

- PAV runs on 1c bins of the tracked universe (`tight`, `0.5 <= lm < 1`), using only dates strictly before the test date. A date is used only when it has at least 2,000 training legs.
- Both universe (`src U`) and placed (`src P`, `b >= 0.30`) legs on the test date are mapped through the step function.
- `isb` is the isotonic value shrunk toward the mid with weight 100.

```
cat R/CLA-286_scripts/s4_trk_flags.jsonl O/p479.jsonl | jq -c -n 'def fix: if (length >= 2 and ((.[length-1].s/.[length-1].w) < (.[length-2].s/.[length-2].w))) then (.[0:length-2] + [{lo:.[length-2].lo, hi:.[length-1].hi, w:(.[length-2].w + .[length-1].w), s:(.[length-2].s + .[length-1].s)}]) | fix else . end; def pav: reduce .[] as $b ([]; (. + [$b]) | fix); def look($B; $c): ([$B[] | select(.lo <= $c and .hi >= $c)] | first) // (if $c < $B[0].lo then $B[0] else $B[$B|length-1] end); reduce inputs as $r ({U:[], P:[]}; if ($r|has("ticket")) then (if ($r.mid != null and $r.b != null and $r.b >= 0.30) then .P += [{d:$r.d, c:(($r.mid*100)|round), mid:$r.mid, y:$r.y, k:($r.tk+"|"+$r.sd), ticket:$r.ticket, tk:$r.tk, sd:$r.sd, ts:$r.ts}] else . end) else (if ($r.tight == true and $r.lm != null and $r.y != null and $r.lm >= 0.5 and $r.lm < 1 and $r.d <= "2026-12-26") then .U += [{d:$r.d, c:(($r.lm*100)|round), mid:$r.lm, y:$r.y, sp:$r.sp}] else . end) end) | .U as $U | .P as $P | ($U|map(.d)|unique) as $D | [$D[] as $d | ($U|map(select(.d < $d))) as $tr | select(($tr|length) >= 2000) | ($tr|group_by(.c)|map({lo:.[0].c, hi:.[0].c, w:length, s:(map(.y)|add)})|pav) as $B | (($U|map(select(.d == $d))|map(. + {src:"U"})) + ($P|map(select(.d == $d))|map(. + {src:"P"})))[] | look($B; .c) as $b | ($b.s/$b.w) as $iso | (($b.w * $iso + 100 * .mid)/($b.w + 100)) as $isb | . + {iso:$iso, isb:$isb, bw:$b.w}] | .[]' > O/iso_rows.jsonl
```

## Passes

**p1 (`p1_flag_calibration.jsonl`, report §3).** Flag calibration on unique placed legs (`b >= 0.30`, earliest placement), against the mid, with game-clustered SE.

```
jq -s -c 'def st: (length) as $n | if $n==0 then {n:0} else ((map(.y - .mid)|add)/$n) as $g | ((group_by(.game)|map(map(.y - .mid - $g)|add)|map(.*.)|add|sqrt)/$n) as $se | {n:$n, g:(map(.game)|unique|length), hit:((map(.y)|add/$n)*1000|round/10), mid:((map(.mid)|add/$n)*1000|round/10), ask:((map(.a)|add/$n)*1000|round/10), gap:($g*1000|round/10), gapa:(((map(.y - .a)|add)/$n)*1000|round/10), se:($se*1000|round/10), z:(if $se>0 then ($g/$se*100|round/100) else null end), br:((map(pow(.y - .mid;2))|add/$n)*100000|round/100000)} end; def s3: ((.cls=="PROT_FLOOR_YES" and .a < 0.96) or .cls=="STD_PROP_YES" or .sport=="ncaab"); def fl($f): if $f=="ALL" then true elif $f=="B_LT85" then .a < 0.85 elif $f=="B85_90" then (.a >= 0.85 and .a < 0.90) elif $f=="B90_94" then (.a >= 0.90 and .a < 0.94) elif $f=="B94_96" then (.a >= 0.94 and .a < 0.96) elif $f=="B96_98" then (.a >= 0.96 and .a < 0.98) elif $f=="B98" then .a >= 0.98 elif $f=="STEAM_FOR2" then (.pmv != null and .pmv >= 2) elif $f=="STEAM_AG2" then (.pmv != null and .pmv <= -2) elif $f=="PMV0" then (.pmv != null and .pmv == 0) elif $f=="CLV_UP2" then (.mv != null and .mv >= 2) elif $f=="CLV_DN2" then (.mv != null and .mv <= -2) elif $f=="INPLAY" then (.hrs != null and .hrs < 0) elif $f=="H12" then (.hrs != null and .hrs >= 12) elif $f=="PRE0_12" then (.hrs != null and .hrs >= 0 and .hrs < 12) else false end; map(select(.mid != null and .b != null and .b >= 0.30)) | sort_by(.ts) | unique_by(.tk+"|"+.sd) as $U | ["ALL","B_LT85","B85_90","B90_94","B94_96","B96_98","B98","STEAM_FOR2","STEAM_AG2","PMV0","CLV_UP2","CLV_DN2","INPLAY","H12","PRE0_12"] | map(. as $f | {f:$f, all:($U|map(select(fl($f)))|st), comp:($U|map(select((s3|not) and fl($f)))|st), s3:($U|map(select(s3 and fl($f)))|st), early:($U|map(select(.d <= "2026-12-15" and (s3|not) and fl($f)))|st), late:($U|map(select(.d > "2026-12-15" and (s3|not) and fl($f)))|st)}) | .[]' O/p479.jsonl > O/p1_flag_calibration.jsonl
```

- Check: ALL gives 4,545 legs, hit 86.0, mid 86.1. Compliant gives 2,763 legs at +1.6 pp (z 2.21).
- B98 compliant shows z 23.7 only because every leg hit, which makes the clustered SE tiny. It is not evidence.
- INPLAY and H12 have no early-fold rows. Dec 3–15 has 92 in-play placements, but every one has a bid under 30c, so the two-sided filter removes it. That fold has no 12 h+ placement at all. Fold splits for those two flags are therefore late-only.

**p2 (`p2_isotonic_walkforward.json`, §4.1).** Paired Brier of iso and isb against the mid on universe and placed legs, clustered by date.

- The SE is the root of the sum of squared daily totals of ΔBrier, divided by n. That is uncentred, which is the H0-mean-zero form.
- Check: universe 22,466 legs, Brier 0.12624 at the mid against 0.12648 isotonic (ΔBrier +0.00024, z 2.51 worse).

```
jq -s -c 'def pb($x): (length) as $n | (map(pow(.y - .mid;2) )|add/$n) as $bm | (map(pow(.y - ([[.[$x], 0.995]|min, 0.005]|max);2))|add/$n) as $bx | (group_by(.d)|map((map(pow(.y - ([[.[$x], 0.995]|min, 0.005]|max);2) - pow(.y - .mid;2))|add)))  as $dd | (($dd|add)/$n) as $m | ((($dd|map(. - $m * 0)|map(.*.)|add)|sqrt)/$n) as $se | {n:$n, days:($dd|length), br_mid:($bm*100000|round/100000), br_x:($bx*100000|round/100000), dB:($m*100000|round/100000), z:(if $se > 0 then ($m/$se*100|round/100) else null end)}; def gp: (length) as $n | if $n==0 then {n:0} else {n:$n, hit:((map(.y)|add/$n)*1000|round/10), mid:((map(.mid)|add/$n)*1000|round/10), iso:((map(.iso)|add/$n)*1000|round/10)} end; (map(select(.src=="U"))) as $U | (map(select(.src=="P"))|sort_by(.ts)|unique_by(.k)) as $P | {U_iso:($U|pb("iso")), U_isb:($U|pb("isb")), P_iso:($P|pb("iso")), P_isb:($P|pb("isb")), U_down:($U|map(select(.iso <= .mid - 0.02))|gp), U_up:($U|map(select(.iso >= .mid + 0.02))|gp), P_down:($P|map(select(.iso <= .mid - 0.02))|gp), P_up:($P|map(select(.iso >= .mid + 0.02))|gp), P_flat:($P|map(select(.iso > .mid - 0.02 and .iso < .mid + 0.02))|gp)}' O/iso_rows.jsonl > O/p2_isotonic_walkforward.json
```

**p3 (`p3_universe_move_band.json`, §3.2, §3.3).** On the tracked universe (`tight`), calibration of the last mid `lm`:

- by first-to-last move `lm − fm` (85–99c only);
- by last-ask band.

Game-clustered on `g`. These are the passed-winner side of the band and steam rules.

```
jq -s -c 'def st: (length) as $n | if $n==0 then {n:0} else ((map(.y - .lm)|add)/$n) as $g | ((group_by(.g)|map(map(.y - .lm - $g)|add)|map(.*.)|add|sqrt)/$n) as $se | {n:$n, hit:((map(.y)|add/$n)*1000|round/10), mid:((map(.lm)|add/$n)*1000|round/10), gap:($g*1000|round/10), gapa:(((map(.y - .la)|add)/$n)*1000|round/10), se:($se*1000|round/10), z:(if $se>0 then ($g/$se*100|round/100) else null end)} end; map(select(.tight == true and .lm != null and .fm != null and .y != null and .la != null and .d <= "2026-12-26")) | map(. + {mv:(((.lm - .fm)*100)|round)}) as $U | {mv_bins:($U|map(select(.lm >= 0.85 and .lm < 0.99))|group_by(if .mv <= -5 then 0 elif .mv <= -2 then 1 elif .mv < 2 then 2 elif .mv < 5 then 3 else 4 end)|map({b:(.[0].mv|if . <= -5 then "le-5" elif . <= -2 then "-4..-2" elif . < 2 then "-1..1" elif . < 5 then "2..4" else "ge5" end), s:st, xncaab:(map(select(.sp != "ncaab"))|st)})), bands:($U|group_by(if .la < 0.85 then 0 elif .la < 0.90 then 1 elif .la < 0.94 then 2 elif .la < 0.96 then 3 elif .la < 0.98 then 4 else 5 end)|map({b:(.[0].la|if . < 0.85 then "lt85" elif . < 0.90 then "85-90" elif . < 0.94 then "90-94" elif . < 0.96 then "94-96" elif . < 0.98 then "96-98" else "98+" end), s:st, xncaab:(map(select(.sp != "ncaab"))|st)}))}' R/CLA-286_scripts/s4_trk_flags.jsonl > O/p3_universe_move_band.json
```

**p4 (`p4_ticket_counterfactuals.jsonl`, §5).** Two-sided ticket counterfactuals with the exact random-drop null `Π_{i<M} (k−i)/(n−i)` from CLA-473.

- `raw` applies the rule alone. `inc` first removes the standing S3 legs (sub-96c `*PROT` YES, standard unprotected YES props, NCAAB), drops tickets that become empty, and then applies the rule.

```
jq -s -c 'def prod: reduce .[] as $x (1; . * $x); def nullp($n;$m;$k): if $m==0 or $k < $m or $k >= $n then 0 else (reduce range(0;$m) as $i (1; . * ($k - $i)/($n - $i))) end; def s3: ((.cls=="PROT_FLOOR_YES" and .a < 0.96) or .cls=="STD_PROP_YES" or .sport=="ncaab"); def r1($r): if $r=="S3" then s3 elif $r=="B85" then (.a < 0.85) elif $r=="STEAM_AG2" then (.pmv != null and .pmv <= -2) elif $r=="INPLAY" then (.hrs != null and .hrs < 0) elif $r=="H12" then (.hrs != null and .hrs >= 12) elif $r=="ISO_DOWN" then (.iso != null and .iso <= .mid - 0.02) elif $r=="CLV_DN2_lookahead" then (.mv != null and .mv <= -2) elif $r=="WIDE5" then (.w != null and .w >= 5) else false end; def drop($r; $mode): if $mode=="raw" then r1($r) else (s3 or r1($r)) end; def run($r; $mode; $T): ($T|map(. as $L | (if $mode=="inc" then ($L|map(select(s3|not))) else $L end) as $L2 | select(($L2|length) > 0) | ($L2|map(select(r1($r)))) as $D | ($L2|map(select(r1($r)|not))) as $K | ($L2|length) as $n | ($L2|map(1 - .y)|add) as $M | {nd:($D|length), dm:($D|map(1 - .y)|add // 0), dh:($D|map(.y)|add // 0), dE:($D|map(1 - .mid)|add // 0), aff:(($D|length) > 0), win0:($M == 0), resc:(($D|length)>0 and ($K|length)>0 and ($K|all(.y==1)) and ($D|any(.y==0))), nul:(if ($K|length)>0 then nullp($n;$M;($D|length)) else 0 end), emp:(($K|length)==0), pw:(($M == 0) and ($D|length) > 0), mk:(if ($K|length)>0 then ($K|map(1/.a)|prod) else null end), ma:($L2|map(1/.a)|prod)})) as $X | {rule:$r, mode:$mode, tickets:($X|length), base_wins:($X|map(select(.win0))|length), affected:($X|map(select(.aff))|length), emptied:($X|map(select(.emp))|length), legs_dropped:($X|map(.nd)|add), dropped_misses:($X|map(.dm)|add), dropped_hits:($X|map(.dh)|add), exp_miss_mid:($X|map(.dE)|add*10|round/10), rescued:($X|map(select(.resc))|length), random_null:($X|map(.nul)|add*100|round/100), winners_shortened:($X|map(select(.pw))|length), med_mult_all:($X|map(.ma)|sort|.[length/2|floor]*10|round/10), med_mult_keep:($X|map(select(.mk != null))|map(.mk)|sort|.[length/2|floor]*10|round/10)}; group_by(.ticket) | map(select(all(.mid != null))) as $T | [(["S3","B85","STEAM_AG2","INPLAY","H12","ISO_DOWN","WIDE5","CLV_DN2_lookahead"][] as $r | run($r;"raw";$T)), (["B85","STEAM_AG2","INPLAY","H12","ISO_DOWN","WIDE5","CLV_DN2_lookahead"][] as $r | run($r;"inc";$T))] | .[]' O/p479i.jsonl > O/p4_ticket_counterfactuals.jsonl
```

- Check: S3 raw rescues 31 tickets against a null of 12.1, which matches CLA-473's standing-cut result.
- `base_wins` in `inc` mode (32) counts tickets whose S3-trimmed remainder had no miss.
- `winners_shortened` counts those tickets that the extra rule would also have shortened: the passed-winner cost.
- Trap: `base_wins` in `raw` mode is 1 (the only real winner). Do not read it as a hit rate.

**p5 (`p5_dabble_isotonic.json`, §6).** Dabble in-16 legs with `0 < pf < 1`.

- PAV runs on 2c bins of `pf`, using dates strictly before the test date, with at least 150 training legs.
- It reports paired Brier against `pf` and slip-level expected hits for complete 16-leg slips. The program is in the report, §6.

**p6 (`p6_reuse_inplay_nfl.json`, §5.4).** Reuse bins: unique legs placed on 1, 2–4 or 5 or more tickets, with ticket kills. It also counts tickets holding an in-play leg and lists the placed NFL game and team totals.

**p7 (`p7_band_wf_b98_taker.json`, §3.1, §5.5).**

- Walk-forward shrunk band offset (weight 200) on compliant unique legs.
- Probability that all 121 placed 98c+ legs hit, at the mid and at the ask.
- Mean taker cost (log mid over ask) on compliant legs.

## Traps met

- `iso_rows.jsonl` has one `P` row per placement. Unique legs come from `unique_by(.k)` after `sort_by(.ts)`. The 147 ISO_DOWN placements are only 15 unique legs, so the 32-of-106 miss count in `p4` inc mode is reuse, not signal.
- `mv` (from CLA-473) is measured after placement. Every CLV row in this folder is a look-ahead audit diagnostic and must never feed a pre-bet rule.
- A NO leg's tracker quote in `legs465b` is the NO-side quote. The NO-side median `pmv` is 0, as a sanity check.
