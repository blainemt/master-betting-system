# CLA-923 scripts: offensive-zone start % (NHL-09), walk-forward pass 4

Built 2026-12-30 PT by Claude Architect worker 3. Inline `jq` only (`python3 -c` is refused in this runner). No SQLite opened, no parquet read, no network call, no paid compute. Report: `../cla-923_walk_forward_validation_offensive_zone_start.md`. `R` = `/workspace/master-betting/research/claude_architect/reports` (type absolute paths out on both sides of a redirect).

No outcome dated 2026-12-27 or later was read. Legs and ESPN games end Dec 26. The Dabble ledger file contains later rows; they are filtered by `event_date < "2026-12-27"` inside jq before anything is kept or printed.

## Files

| File | Rows | Content |
|---|---:|---|
| `legs923.jsonl` | 2,400 | `CLA-916_scripts/nhl916.jsonl` legs + `tok`, `p` (NHL id), `zi` (as-of index `i30`), `zg`, `zrt`, `zd` (index stamp), `zst` (`SAME`/`STALE`/`NO_IDX`/`NO_TOKEN`), `tsh`/`osh` (team and opponent as-of zone share), `tn`, `te` |
| `legs923b.jsonl` | 2,400 | `legs923` + `pn` (prior scored games), `ppg` (as-of points per game, 10 pseudo-games at 0.5), `pm` (same-day production mean) |
| `wf923.jsonl` | 11 + 1,164 | `k:"w"` fold rows (`w1`..`w5`, cuts `c1`/`c2`) and `k:"p"` out-of-fold NO forward legs with `e`, `p1`..`p5`, `tz` |
| `wfs923.jsonl` | 11 + 1,154 | Control arms: `p6` (+ppg), `p7` (+ppg +index), `p8` (+rung dummies), `p9` (+rung dummies +index) |
| `ctr_legs923.jsonl` | 2,400 | `legs923` + `cpid` (ESPN id), `cgm`, `co`, `cd`, `csh` (centre share) |
| `wfc923.jsonl` | 11 + 544 | Centre-share walk-forward (`p1`, `p2`, `tz`) |
| `games923.jsonl` | 317 | ESPN games: goals, shootout flag `so`, OT flag, regulation margin `rm` (home minus away), DK total `ou`, close `pw`, as-of shares `hsh`/`ash`, prior games `hn`/`an`, end-zone pace `hez`/`aez` |
| `dab923.jsonl` | 562 | Unique graded Dabble NHL legs before Dec 27 with `p`, `zi`, `zd`, `mp` (`model_p`, 27-column rows only) |
| `res_A_wf_gains.json` | | Report 4.1, 4.2 |
| `res_B_tier_tables.json` | | Report 4.3, 4.5 |
| `res_C_selection_cal.json` | | Report 4.7 |
| `res_D_game_tails.json` | | Report 5 (its `favw` field is wrong for shootout games and is not used) |
| `res_E_robustness.json` | | Report 4.4, 4.5, 4.8 |
| `res_F_centre_wf.json` | | Report 6 |
| `res_G_star_control.json` | | Report 4.6 |
| `res_H_dabble.json` | | Report 7 |
| `multiple_testing_ledger.jsonl` | 8 | One row per test family |

## Golden values

- `legs923`: SAME 1,553, STALE 190 (all Dec 26, stamps Dec 19–22), NO_IDX 577, NO_TOKEN 80; `te` on all 2,400; NO legs with index 1,689 (frozen tiers 275 / 604 / 810).
- `wf923`: 11 test slates Dec 7–26; index coefficient 0.156–0.235; all-scope gain of `p2` over `p1` −4.3e-4 (t −0.39); mid ≥ 0.90: 230 legs, 212 hits.
- `wfc923`: 544 out-of-fold legs; gain −13.7e-4 (t −1.49); corr(`csh`, `zi`) 0.827 on 523 legs.
- `games923`: 317 games, 26 shootouts, 62 OT; 179 eligible (both teams 8+ prior games); 136 test games; 14 with 10+ goals.
- `dab923`: 562 legs, 434 with index, 11 unmatched, 1 ambiguous; "less" 430 legs at 68.1%.

## Build programs (as run, one line each)

`legs923.jsonl` (inputs in this order: `CLA-436_scripts/boxtok.json`, `CLA-621_scripts/news621.jsonl`, `CLA-621_scripts/tg621.jsonl`, `CLA-916_scripts/nhl916.jsonl`):
```
jq -n -c 'def mp: {"LAK":"LA","NJD":"NJ","SJS":"SJ","TBL":"TB"} as $M | ($M[.] // .); input as $B | ($B | to_entries | map(.key |= (sub("^LAK";"LA") | sub("^NJD";"NJ") | sub("^SJS";"SJ") | sub("^TBL";"TB") | sub("^UTA";"UTAH"))) | from_entries) as $B2 | ($B + $B2) as $TOK | reduce inputs as $r ({ix:{}, tg:[], L:[]}; if $r.l != null then .L += [$r] elif $r.k == "T" then .tg += [$r] elif $r.p != null then .ix[($r.p|tostring)] += [[$r.d, $r.i30, $r.g, $r.rt]] else . end) | . as $S | ($S.L | map(.d) | unique) as $dates | ($dates | map(. as $d | {key:$d, value: ($S.tg | map(select(.d < $d)) | group_by(.t) | map({key:.[0].t, value:{n:length, oz:(map(.oz[0:3]|add)|add), dz:(map(.dz[0:3]|add)|add)}}) | from_entries)}) | from_entries) as $F | $S.L[] | . as $L | ($L.l | split("-")[2]) as $tok | $TOK[$tok] as $p | (if $p == null then null else ($S.ix[($p|tostring)] // null) end) as $rows | (if $rows == null then null else ($rows | map(select(.[0] == $L.d)) | first) end) as $same | (if $rows == null then null else ($rows | map(select(.[0] < $L.d)) | sort_by(.[0]) | last) end) as $prev | ($same // $prev) as $use | $F[$L.d][($L.tm|mp)] as $ft | $F[$L.d][($L.op|mp)] as $fo | (if $ft == null then null else (($ft.oz + 150) / ($ft.oz + $ft.dz + 300)) end) as $tsh | (if $fo == null then null else (($fo.oz + 150) / ($fo.oz + $fo.dz + 300)) end) as $osh | $L + {tok:$tok, p:$p, zi:(if $use == null then null else $use[1] end), zg:(if $use == null then null else $use[2] end), zrt:(if $use == null then null else $use[3] end), zd:(if $use == null then null else $use[0] end), zst:(if $p == null then "NO_TOKEN" elif $rows == null then "NO_IDX" elif $use == null then "NO_PRIOR" elif $same != null then "SAME" else "STALE" end), tsh:$tsh, osh:$osh, tn:(if $ft == null then null else $ft.n end), te:(if $tsh == null or $osh == null then null else ($tsh - $osh) end)}'
```

`wf923.jsonl`: the shared helpers `lg`, `sig`, `clip`, `dot`, `solve`, `fit` are the ones printed in `CLA-916_scripts/README.md` ("Shared fitting helpers"), followed by:
```
[inputs | select(.side=="no" and .zi != null) | . + {dt:.d, e:(.m|clip(0.02;0.98))}] as $R | ($R|map(.d)|unique) as $D | range(4; $D|length) as $i | $D[$i] as $t | ($R|map(select(.d < $t))) as $tr | ($R|map(select(.d == $t))) as $te | ($tr|map(.zi)|sort) as $qi | ($qi|length) as $n | $qi[($n/3|floor)] as $c1 | $qi[(2*$n/3|floor)] as $c2 | def xv: [1, (.e|lg), ((.zi - 0.05)/0.08), (.te/0.02), (if .zi < $c1 then 1 else 0 end), (if .zi < $c2 then 0 else 1 end)]; ($tr | map(. + {xv: xv})) as $trx | fit($trx; 2; 1) as $w1 | fit($trx; 3; 1) as $w2 | fit($trx; 4; 1) as $w3 | fit(($trx|map(.xv = [.xv[0], .xv[1], .xv[3]])); 3; 1) as $w4 | fit(($trx|map(.xv = [.xv[0], .xv[1], .xv[4], .xv[5]])); 4; 1) as $w5 | ({d:$t, k:"w", n:($tr|length), w1:$w1, w2:$w2, w3:$w3, w4:$w4, w5:$w5, c1:$c1, c2:$c2}), ($te[] | . + {xv: xv} | . + {k:"p", p1:(dot($w1; .xv[0:2])|sig), p2:(dot($w2; .xv[0:3])|sig), p3:(dot($w3; .xv[0:4])|sig), p4:(dot($w4; [.xv[0],.xv[1],.xv[3]])|sig), p5:(dot($w5; [.xv[0],.xv[1],.xv[4],.xv[5]])|sig), tz:(if .zi < $c1 then 0 elif .zi < $c2 then 1 else 2 end)} | del(.xv))
```
run as `jq -n -c '<helpers> <program>' R/CLA-923_scripts/legs923.jsonl`.

`wfs923.jsonl`: same shape on `legs923b.jsonl`, rows `side=="no" and .zi != null and .ppg != null and .pn > 4`, with `xv = [1, logit(e), (ppg − 0.65)/0.22, (zi − 0.05)/0.08, thr==1, thr>2]`; `p6` = columns 0–2, `p7` = 0–3, `p8` = [0,1,4,5], `p9` = [0,1,4,5,3]. This five-fit program took about 18 minutes of wall clock.

`wfc923.jsonl`: same shape on `ctr_legs923.jsonl`, rows `side=="no" and .cpid != null and .cgm > 4`, `xv = [1, logit(e), (csh − 0.54)/0.05]`, terciles of `csh`.

`legs923b.jsonl` (inputs: `news621.jsonl`, `legs923.jsonl`):
```
jq -n -c 'reduce inputs as $r ({ix:{}, L:[]}; if $r.l != null then .L += [$r] elif $r.p != null then .ix[($r.p|tostring)] += [[$r.d, $r.pts, $r.pm]] else . end) | . as $S | $S.L[] | . as $L | (if $L.p == null then [] else ($S.ix[($L.p|tostring)] // []) end) as $rows | ($rows | map(select(.[0] < $L.d and .[1] != null))) as $h | ($rows | map(select(.[0] == $L.d)) | first) as $same | $L + {pn:($h|length), ppg:(if ($h|length) == 0 then null else ((($h|map(.[1])|add) + 5) / (($h|length) + 10)) end), pm:(if $same == null then null else $same[2] end)}'
```

`ctr_legs923.jsonl` (inputs: `ctr621.jsonl`, `fo621.jsonl`, `legs923.jsonl`):
```
jq -n -c 'reduce inputs as $r ({nm:{}, C:{}, L:[]}; if $r.l != null then .L += [$r] elif $r.nm != null then .nm[$r.pid] = ($r.nm | ascii_upcase | split(" ") | (.[0][0:1] + (.[1:] | join(""))) | gsub("[^A-Z]"; "")) elif $r.k == "C" then .C[$r.pid] += [[$r.d, ($r.o|add), ($r.dd|add)]] else . end) | . as $S | ($S.nm | to_entries | map({pid:.key, key:.value})) as $K | $S.L[] | . as $L | ($L.tok | gsub("[0-9]"; "")) as $tk | ($K | map(select(.key as $k | ($tk | endswith($k)) and ((($tk|length) - ($k|length)) > 1) and ((($tk|length) - ($k|length)) < 5))) | sort_by(.key|length) | last) as $m | (if $m == null then null else (($S.C[$m.pid] // []) | map(select(.[0] < $L.d))) end) as $h | $L + {cpid:(if $m == null then null else $m.pid end), cgm:(if $h == null then null else ($h|length) end), co:(if $h == null then null else (($h|map(.[1])|add) // 0) end), cd:(if $h == null then null else (($h|map(.[2])|add) // 0) end)} | . + {csh:(if .cpid == null then null else ((.co + 30)/(.co + .cd + 60)) end)}'
```

`games923.jsonl` (input: `tg621.jsonl`):
```
jq -s -c '. as $A | ($A | group_by(.gid) | map(select(length == 2))) as $G | $G[] | (map(select(.hm)) | first) as $h | (map(select(.hm | not)) | first) as $a | select($h != null and $a != null) | def st($t; $d): ($A | map(select(.t == $t and .d < $d))) as $x | {n:($x|length), oz:(($x|map(.oz[0:3]|add)|add) // 0), dz:(($x|map(.dz[0:3]|add)|add) // 0)}; st($h.t; $h.d) as $sh | st($a.t; $a.d) as $sa | {gid:$h.gid, d:$h.d, h:$h.t, a:$a.t, hg:($h.g|add), ag:($a.g|add), so:(if $h.sc[3] != null and $h.sc[3][0] == $h.sc[3][1] then 1 else 0 end), ot:($h.sc[3] != null), rm:(if $h.sc[2] == null then null else ($h.sc[2][0] - $h.sc[2][1]) end), ou:$h.ou, pw:$h.pw, hn:$sh.n, an:$sa.n, hsh:(($sh.oz + 150)/($sh.oz + $sh.dz + 300)), ash:(($sa.oz + 150)/($sa.oz + $sa.dz + 300)), hez:(if $sh.n > 0 then (($sh.oz + $sh.dz)/$sh.n) else null end), aez:(if $sa.n > 0 then (($sa.oz + $sa.dz)/$sa.n) else null end)}'
```
Game test set: both teams `n > 7`; a game is scored when 40+ eligible games have an earlier date; tercile cuts of absolute edge, pace and favourite edge come from those earlier games. Total goals = `hg + ag + so`. Favourite margin = regulation margin from the favourite's side, or ±1 in OT games.

`dab923.jsonl` (`jq -R -n -c`, inputs: `boxtok.json`, `news621.jsonl`, `data/iteration/dabble_2026-12-29/dabble_ledger.csv`): lines starting `{` are parsed as JSON (index rows have `i30`; the first other object is the token map); CSV lines are split on commas and kept when column 9 is `nhl`, column 11 `< "2026-12-27"` and column 17 is `win` or `loss`. Unique legs = `group_by([player, date, market, line, side])`, first row. Name key = first initial + remaining words, upper-case letters only; it must be the tail of exactly one token-map key (digits removed) with a 2–4 character team prefix. `model_p` = column 19 on 27-column rows, else null.

## Scoring helpers

`tt`, `br`, `cs`, `bz`, `pick` are those in `CLA-916_scripts/README.md`, with two changes: `tt` and `cs` return null on a single slate, and `pick` de-duplicates on `.tok`. Brier gains are printed in units of 1e-4. Frozen tier: `def fz: if .zi < -0.033 then 0 elif .zi < 0.057 then 1 else 2 end;`. Bands use `.m > 0.8999`, `.m > 0.8499 and .m < 0.8999`, `.m < 0.8499`.

## Traps met

- `news621.jsonl` field `rt` is a continuous relative share, not a tercile. Use `i30` with explicit cuts.
- `tg621` team codes are `LA`, `NJ`, `SJ`, `TB`, `UTA`; `news621`, `nhl916` and `boxtok` use `LAK`, `NJD`, `SJS`, `TBL`.
- ESPN period goal arrays exclude the shootout goal, and the extract does not carry the shootout winner. Add 1 to the total when the score is tied after OT; do not score moneyline from this file.
- Some Dabble ledger rows have 28 or 30 columns instead of 27 (extra commas), which can shift `model_p`; they were not counted. `model_p` is read on 27-column rows only.
- `date` chained with another command, and `python3 -c`, were refused.
