# CLA-197 scripts and extracts

Everything here was produced with inline `jq` (Python and DuckDB are refused in the parallel runner). Paths are relative to the repo root; `S/` means this folder and `R/` means `research/claude_architect/reports/`. Programs are single-line and contain no apostrophes, so they can be pasted between single quotes.

## Files

| File | Rows | Content |
|---|---|---|
| `posts.jsonl` | 2,038 | `research/discovery/x_research/seen_posts.json` flattened to one post per line. The source file stops `jq` with "Invalid surrogate pair escape at line 10597", so it is parsed line by line. Three row shapes: `user/first_seen/text`, `author/seen_date/query`, `handle/added_pt/source`. |
| `mp_feat.jsonl` | 3,546 | MoneyPuck skaters, seasons 2025 (finished 2025-26) and 2026 (Dec 24 snapshot), situations `all` and `5on5`: `yr nm tm pos sit gp toi gs oxgp ixg pts g sog a1 hd oixgf`. `nm` is letters-only lowercase. |
| `nhl_legs.jsonl` | 2,136 | `CLA-120_scripts/kl.jsonl` and `CLA-157_scripts/kl157.jsonl` joined row by row (all 2,136 rows agree on date, side, threshold, ask, bid, `cp`, result) plus MoneyPuck features. `y` result, `mid`, `wd` width, `s` side sign. Features are signed toward the leg hitting: `oxa og pp_pts pp_ixg60 pp_fin pp_gs pp_oxg` (leak-free) and `cs_pts cs_ixg60 cs_fin cs_oxg` (Dec 24 snapshot, leaky). |
| `nhl_wf.jsonl` | 11 | Walk-forward result per NHL feature: `all`, `a90`, `a90_h1`, `a90_h2`; `dA` intercept vs mid, `dF` feature vs intercept, `dQ` feature model vs mid. |
| `nhl_dec26_log.jsonl` | 1,337 | Raw `research/forward_tracker/log.jsonl` rows for `KXNHLPTS-26DEC26`. |
| `nhl_dec26.jsonl` | 299 | Last quote before puck drop per leg, graded from `data/raw/nhl_box/20260206[01][0-9].json` (sweater number + surname from the ticker). `nmatch` 0 on 14 legs, above 1 on 5; `ixg60` unsigned prior-season value; `oxgp` prior-season 5-on-5 on-ice xG share. |
| `nba_wf.jsonl` | 2 | Walk-forward result for `ftl` (last-10 share minus mid) and `x5` (last-5 share minus mid) on `CLA-189_scripts/legs_feat.jsonl`. The run then stopped on `x20`, which has fewer than six dates. |
| `nba_wf_fr.jsonl` | 1 | Same for `fr` (team-total anchor tilt, points legs). |
| `cla197_handle_shadow_proto.py` | — | Unexecuted prototype with `--selftest`. |

## Check values

- `posts.jsonl`: by scan date 671 / 104 / 232 / 436 / 303 / 292; 1,107 distinct authors; 73 posts of interest, all present.
- `nhl_legs.jsonl`: prior-season join 1,999; snapshot join 2,121; ask at 0.90+ 634 (597 with width under 0.05).
- NHL 90c+ tight test legs (Dec 7–21): n 374, hit 92.8, ask 92.5, mid 91.5.
- `pp_ixg60` at `a90`: `dF` +0.00012 ± 0.00006 (n 342). `cs_ixg60`: −0.00018 ± 0.00008 (n 372).
- Flag `ixg60 < 0.591`, NO legs at 90c+ tight, Dec 7–26: 142 legs, 4 misses, ask 93.3; other legs 288, 25 misses, ask 92.3.
- NBA `ftl`: YES floors n 412 `dF` −0.00005 ± 0.00010; NO ceilings n 1,041 0.00000 ± 0.00005; all n 5,626 +0.00006 ± 0.00018 (matches the CLA-189 check value).

## P1. Flatten `seen_posts.json`

```
jq -R -c -n 'foreach inputs as $l ({cur:null, out:null}; .out = null | if ($l|test("^  \"[0-9]+\": \\{")) then .cur = {id: ($l|capture("^  \"(?<i>[0-9]+)\"").i)} elif (.cur != null and ($l|test("^   \"[a-z_]+\": "))) then ($l|capture("^   \"(?<k>[a-z_]+)\": (?<v>.*?),?$")) as $m | .cur[$m.k] = ($m.v | if test("^\"") then .[1:-1] elif . == "true" then true elif . == "false" then false elif test("^-?[0-9.]+$") then tonumber else . end) elif (.cur != null and ($l|test("^  \\},?$"))) then .out = .cur | .cur = null else . end; .out | select(. != null))' research/discovery/x_research/seen_posts.json > S/posts.jsonl
```

Handle and date for any row shape: `(.user // .handle // .author)` and `(.first_seen // .seen_date // (.added_pt|tostring|.[0:10]))`.

## P2. MoneyPuck features

```
grep -H -E "^playerId|,(all|5on5)," research/freebuff_runs/ext007_work/cache/moneypuck_skaters_2025.csv research/freebuff_runs/ext007_work/cache/moneypuck_skaters_2026.csv | jq -R -c -n 'reduce inputs as $l ({H:null, out:[]}; ($l | capture("moneypuck_skaters_(?<yr>[0-9]+)\\.csv:(?<r>.*)$")) as $m | ($m.r | split(",")) as $c | if $c[0] == "playerId" then .H = ($c | to_entries | map({key:.value, value:.key}) | from_entries) else .H as $H | .out += [{yr:($m.yr|tonumber), nm:($c[$H.name] | ascii_downcase | gsub("[^a-z]"; "")), tm:$c[$H.team], pos:$c[$H.position], sit:$c[$H.situation], gp:($c[$H.games_played]|tonumber), toi:($c[$H.icetime]|tonumber), gs:($c[$H.gameScore]|tonumber), oxgp:($c[$H.onIce_xGoalsPercentage]|tonumber), ixg:($c[$H.I_F_xGoals]|tonumber), pts:($c[$H.I_F_points]|tonumber), g:($c[$H.I_F_goals]|tonumber), sog:($c[$H.I_F_shotsOnGoal]|tonumber), a1:($c[$H.I_F_primaryAssists]|tonumber), hd:($c[$H.I_F_highDangerShots]|tonumber), oixgf:($c[$H.OnIce_F_xGoals]|tonumber)}] end) | .out[]' > S/mp_feat.jsonl
```

## P3. Join to the NHL legs

Key is name plus `F` or `D`. Prior-season rows need 20 games, snapshot rows 10. `s` is +1 for YES and −1 for NO. `og` is multiplied by `−s` (a better opposing goalie helps a NO leg); every other feature by `s`.

```
cat S/mp_feat.jsonl R/CLA-120_scripts/kl.jsonl R/CLA-157_scripts/kl157.jsonl | jq -c -n '[inputs] as $all | ($all | map(select(has("sit"))) | reduce .[] as $r ({}; .[($r.nm + "|" + (if $r.pos == "D" then "D" else "F" end) + "|" + ($r.yr|tostring) + "|" + $r.sit)] = $r)) as $M | ($all | map(select(has("side")))) as $A | ($all | map(select(has("sd")))) as $B | range(0; ($A|length)) as $i | $A[$i] as $a | $B[$i] as $b | ($b.pl | ascii_downcase | gsub("\\(.*\\)"; "") | gsub("[^a-z]"; "")) as $nm | ($nm + "|" + ($b.pos // "F")) as $k | $M[$k + "|2025|all"] as $p | $M[$k + "|2025|5on5"] as $p5 | $M[$k + "|2026|all"] as $c | $M[$k + "|2026|5on5"] as $c5 | (if $a.side == "yes" then 1 else (0 - 1) end) as $s | {d:$a.d, k:$b.k, nm:$nm, tm:$b.tm, sd:$a.side, th:$a.th, ask:$a.ask, bid:$a.bid, mid:(($a.ask + $a.bid) / 2), wd:($a.ask - $a.bid), y:$a.w, cp:$a.cp, s:$s, oxa:(if $a.oxa != null then $s * $a.oxa else null end), og:(if $a.og != null then (0 - $s) * $a.og else null end), pp_pts:(if $p != null and $p.gp >= 20 then $s * $p.pts / $p.gp else null end), pp_ixg60:(if $p != null and $p.gp >= 20 then $s * $p.ixg / $p.toi * 3600 else null end), pp_fin:(if $p != null and $p.gp >= 20 then $s * ($p.g - $p.ixg) / $p.gp else null end), pp_gs:(if $p != null and $p.gp >= 20 then $s * $p.gs / $p.gp else null end), pp_oxg:(if $p5 != null and $p5.gp >= 20 then $s * $p5.oxgp else null end), cs_pts:(if $c != null and $c.gp >= 10 then $s * $c.pts / $c.gp else null end), cs_ixg60:(if $c != null and $c.gp >= 10 then $s * $c.ixg / $c.toi * 3600 else null end), cs_fin:(if $c != null and $c.gp >= 10 then $s * ($c.g - $c.ixg) / $c.gp else null end), cs_oxg:(if $c5 != null and $c5.gp >= 10 then $s * $c5.oxgp else null end)}' > S/nhl_legs.jsonl
```

## P4. Walk-forward harness (about 3.5 minutes for 11 features; run in the background)

Model A is `logit(mid) + a`; model F adds `b·z` with `z` standardized on the training rows. Both are refit by Newton steps before each test date on all earlier dates. `cse` gives a date-clustered standard error.

```
jq -s -c 'def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def cl: if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end; def fit($R; $useb): reduce range(0; 12) as $it ([0, 0]; . as $w | ($R | reduce .[] as $r ({g0:0, g1:0, h00:0, h01:0, h11:0}; (($r.o + $w[0] + $w[1] * $r.z) | sg) as $p | ($p * (1 - $p)) as $v | .g0 += ($r.y - $p) | .g1 += (($r.y - $p) * $r.z) | .h00 += $v | .h01 += ($v * $r.z) | .h11 += ($v * $r.z * $r.z))) as $s | if $useb then ((($s.h00 + 1) * ($s.h11 + 1)) - ($s.h01 * $s.h01)) as $det | [($w[0] + ((($s.h11 + 1) * $s.g0) - ($s.h01 * $s.g1)) / $det), ($w[1] + ((($s.h00 + 1) * $s.g1) - ($s.h01 * $s.g0)) / $det)] else [($w[0] + ($s.g0 / ($s.h00 + 1))), 0] end); def cse(f): (group_by(.d) | map({n:length, s:(map(f)|add)})) as $c | ($c|map(.n)|add) as $N | (($c|map(.s)|add) / $N) as $m | ($c|length) as $G | {m:($m * 100000 | round / 100000), se:(((($c | map((.s - (.n * $m)) | . * .) | add) * $G / ($G - 1)) | sqrt) / $N * 100000 | round / 100000)}; def summ: {n:length, hit:((map(.y)|add) / length * 1000 | round / 1000), q:((map(.q)|add) / length * 1000 | round / 1000), b0:((map((.q - .y) | . * .)|add) / length * 100000 | round / 100000), dA:cse(((.p1 - .y) | . * .) - ((.q - .y) | . * .)), dF:cse(((.p2 - .y) | . * .) - ((.p1 - .y) | . * .)), dQ:cse(((.p2 - .y) | . * .) - ((.q - .y) | . * .))}; map(select(.wd < 0.05)) as $A | ($A | map(.d) | unique) as $D | ["oxa","og","pp_pts","pp_ixg60","pp_fin","pp_gs","pp_oxg","cs_pts","cs_ixg60","cs_fin","cs_oxg"][] as $f | ($A | map(select(.[$f] != null) | {d, y, q:.mid, x:.[$f], ask, sd})) as $F | [range(4; $D|length) as $t | $D[$t] as $d | ($F | map(select(.d < $d))) as $tr | (($tr | map(.x) | add) / ($tr|length)) as $m | ((($tr | map((.x - $m) | . * .) | add) / ($tr|length)) | sqrt) as $s | ($tr | map({y, o:(.q|cl|lg), z:((.x - $m) / $s)})) as $R | fit($R; false) as $w1 | fit($R; true) as $w2 | $F[] | select(.d == $d) | (.q|cl|lg) as $o | ((.x - $m) / $s) as $z | {d, y, q, ask, sd, z, p1:(($o + $w1[0]) | sg), p2:(($o + $w2[0] + ($w2[1] * $z)) | sg), b:$w2[1]}] as $P | {f:$f, b_last:($P[-1].b * 1000 | round / 1000), all:($P|summ), a90:($P|map(select(.ask >= 0.9))|summ), a90_h1:($P|map(select(.ask >= 0.9 and .d <= "2026-12-12"))|summ|{n, dF}), a90_h2:($P|map(select(.ask >= 0.9 and .d > "2026-12-12"))|summ|{n, dF})}' S/nhl_legs.jsonl > S/nhl_wf.jsonl
```

NBA variant (`R/CLA-189_scripts/legs_feat.jsonl`): the row filter is `.w < 0.055 and .mid >= 0.6 and .mid <= 0.985`, `y` is `.hit`, `q` is `.mid`, `sd` is `.side`, burn-in is five dates (`range(5; …)`), seven Newton steps, features `ftl`, `x5 = l5 − mid`, `fr`, and the classes are `q >= 0.9` by side. Guard `$P[-1].b` when a feature has fewer than six dates (`x20` stops the run otherwise).

## P5. Tercile buckets on 90c+ legs (cuts from Dec 3–6, rows Dec 7–21)

```
jq -s -c 'def cse(f): (group_by(.d) | map({n:length, s:(map(f)|add)})) as $c | ($c|map(.n)|add) as $N | (($c|map(.s)|add) / $N) as $m | ($c|length) as $G | {m:($m * 1000 | round / 10), se:(if $G < 2 then null else (((($c | map((.s - (.n * $m)) | . * .) | add) * $G / ($G - 1)) | sqrt) / $N * 1000 | round / 10) end)}; map(select(.wd < 0.05 and .ask >= 0.9)) as $A | ($A | map(select(.d <= "2026-12-06"))) as $TR | ($A | map(select(.d > "2026-12-06"))) as $TE | [["oxa","og","pp_pts","pp_ixg60","pp_oxg","cs_pts","cs_ixg60"][] as $f | ($TR | map(.[$f]) | map(select(. != null)) | sort) as $v | $v[(($v|length) / 3 | floor)] as $c1 | $v[(($v|length) * 2 / 3 | floor)] as $c2 | {f:$f, cuts:[$c1, $c2], b:($TE | map(select(.[$f] != null)) | group_by(if .[$f] <= $c1 then 0 elif .[$f] <= $c2 then 1 else 2 end) | map({n:length, hit:((map(.y)|add) / length), ask:((map(.ask)|add) / length), mid:((map(.mid)|add) / length), vs_mid:cse(.y - .mid)}))}]' S/nhl_legs.jsonl
```

The `pp_ixg60` upper cut is −0.591 (signed), which for NO legs is prior-season individual xG below 0.591 per 60.

## P6. Dec 26 holdout graded from box scores

```
grep -h -E "KXNHLPTS-26DEC26" research/forward_tracker/log.jsonl > S/nhl_dec26_log.jsonl
cat S/mp_feat.jsonl data/raw/nhl_box/20260206[01][0-9].json S/nhl_dec26_log.jsonl | jq -c -n 'reduce inputs as $r ({M:{}, M5:{}, amb:{}, B:[], L:[]}; if ($r|has("sit")) then (if $r.yr == 2025 and $r.sit == "all" then (if .M[$r.nm] != null then .amb[$r.nm] = 1 else . end) | .M[$r.nm] = $r elif $r.yr == 2025 then .M5[$r.nm] = $r else . end) elif ($r|has("playerByGameStats")) then (if $r.gameDate == "2026-12-26" then .B += [($r.playerByGameStats | (.awayTeam, .homeTeam) | (.forwards[], .defense[]) | {num:(.sweaterNumber|tostring), last:(.name.default | sub("^[^ ]+ "; "") | ascii_upcase | gsub("[^A-Z]"; "")), pts:.points})] else . end) else .L += [$r] end) | . as $S | ($S.L | map(select(.logged_at < .tip)) | group_by(.leg) | map(max_by(.logged_at))) as $legs | $legs[] | . as $l | ($l.ticker | split("-") | .[2]) as $tok | ($S.B | map(select(. as $b | $tok | endswith($b.last + $b.num)))) as $m | ($l.player | ascii_downcase | gsub("[^a-z]"; "")) as $nm | $S.M[$nm] as $p | $S.M5[$nm] as $p5 | {leg:$l.leg, nm:$nm, th:$l.threshold, sd:$l.side, ask:$l.ask, bid:$l.bid, wd:($l.ask - $l.bid), cp:$l.cal_p, logged:$l.logged_at, nmatch:($m|length), pts:(if ($m|length) == 1 then $m[0].pts else null end), amb:($S.amb[$nm] != null), gp:($p.gp // null), ixg60:(if $p != null and $p.gp >= 20 then $p.ixg / $p.toi * 3600 else null end), oxgp:(if $p5 != null and $p5.gp >= 20 then $p5.oxgp else null end)} | . + {y:(if .pts == null then null elif .sd == "no" then (if .pts < .th then 1 else 0 end) else (if .pts >= .th then 1 else 0 end) end)}' > S/nhl_dec26.jsonl
```

Check: 299 legs, 280 graded; NO legs at 90c+ tight 92 with 3 misses; flag 27 with 0 misses at 94.1c; other 61 with 3 misses at 92.5c.

## P7. Tracked-author cohorts

Add date is the explicit `added` / `added_pt` / `added_to_list_pt`, else Dec 16 for the first 14 entries of the file, else the first-seen date of the author's first post of interest. "Later" means a post first seen on a date after the add date.

```
cat research/discovery/x_research/tracked_authors.json S/posts.jsonl | jq -c -n 'reduce inputs as $r ({A:[], P:[]}; if ($r|has("authors")) then .A = ($r.authors | to_entries | map({i:.key, h:(.value.handle|ascii_downcase), tier:.value.tier, poi:(.value.posts_of_interest // []), add0:((.value.added // .value.added_pt // .value.added_to_list_pt // null) | if . == null then null else (tostring|.[0:10]) end)})) else .P += [{id:$r.id, h:(($r.user // $r.handle // $r.author // "")|ascii_downcase), dt:($r.first_seen // $r.seen_date // ($r.added_pt|tostring|.[0:10]))}] end) | . as $S | ($S.P | group_by(.h) | map({key:.[0].h, value:.}) | from_entries) as $BY | ($S.P | reduce .[] as $p ({}; .[$p.id] = $p.dt)) as $PD | [$S.A[] | . as $a | ([$a.poi[] | $PD[.]] | map(select(. != null)) | min) as $pmin | ($a.add0 // (if $a.i < 14 then "2026-12-16" else ($pmin // "2026-12-23") end)) as $add | ($BY[$a.h] // []) as $ps | {h:$a.h, tier:$a.tier, add:$add, poi_n:($a.poi|length), posts_after:($ps|map(select(.dt > $add))|length), poi_after:([$a.poi[] | $PD[.] | select(. != null and . > $add)] | length)}] | group_by(.add) | map({add:.[0].add, authors:length, poi_at_add:(map(.poi_n - .poi_after)|add), posts_after:(map(.posts_after)|add), poi_after:(map(.poi_after)|add), with_poi_after:(map(select(.poi_after > 0))|length)})'
```

## P8. Spec verdicts

First line under each `XRES-` or `EXT-` heading of `research/freebuff_runs/MASTER_FINDINGS.md` that contains a verdict word. The file repeats from line 6,230, so only earlier headings are kept. `\x23` stands for the hash sign, which the runner refuses inside a pattern.

```
jq -R -c -n '[inputs] as $L | reduce range(0; ($L|length)) as $i ({on:false, out:[]}; $L[$i] as $l | if ($l|test("^\\x23\\x23 (XRES|EXT)-[0-9A-Z-]+")) then .on = true | .out += [{i:$i, id:($l|capture("(?<x>(XRES|EXT)-(LIVE-)?[0-9]+)").x), v:null}] elif ($l|test("^\\x23\\x23 ")) then .on = false elif (.on and (.out[-1].v == null) and ($l|test("NO EDGE|NO_EDGE|INCONCLUSIVE|PROMOTE|EDGE=|erdict|REJECT|DEPLOY|ADOPT|SHADOW"))) then .out[-1].v = ($l|.[0:200]) else . end) | .out | map(select(.i < 6230)) | .[] | [.id, .v] | @tsv' research/freebuff_runs/MASTER_FINDINGS.md
```

## Traps met

- `seen_posts.json` cannot be read by `jq` as JSON (broken surrogate escape); use `posts.jsonl`.
- 20 of 47 tracked authors carry no add date.
- In the first version of P8 the section reset matched any line starting with two characters and a space, which includes "1. "; every verdict came back empty.
- The harness stops with "null and number cannot be multiplied" when a feature has too few dates to leave a test fold.
- `nhl_dec26.jsonl` keeps ungraded legs (`y` null); filter before averaging.
