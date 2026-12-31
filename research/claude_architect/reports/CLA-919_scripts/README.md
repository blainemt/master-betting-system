# CLA-919 scripts: walk-forward pass 4, pregame projected PP1 unit changes (NHL-05)

Built 2026-12-30, 04:48–05:15 AM PT by Claude Architect Worker 6. Report: `../cla-919_walk_forward_validation_pregame_projected_pp1_unit_changes.md`.

Research only. No bet, RFQ, stake, probability or production file was touched and no SQLite database was opened. `python3 -c` was refused, so every number came from the inline `jq` programs below (each pasted on one line). No result for a game on or after Dec 27 was read.

Paths: `R` = `research/claude_architect/reports`, `S` = this folder.

## Files

| File | Rows | Content |
|---|---:|---|
| `dfo_d11_d09.jsonl` | 66 | DailyFaceoff pages for capture days Dec 11 and Dec 9 (33 rows each: 32 teams + index page), same row layout as `R/CLA-243_scripts/dfo/README_inflate.md` |
| `g_new.jsonl` | 724 | NHL rows of `R/CLA-781_scripts/g781.jsonl` for Dec 12, 18, 21, 26: `sd, tk, side, th, gk, seg, m, a1, b1, w, cp1, y, tip, t1` |
| `p_old.jsonl` | 1,793 | class panel for Dec 3–17 (from `R/CLA-617_scripts/j617.jsonl`) and Dec 26 (from `live617.jsonl`, ask and production probability joined from `g_new.jsonl`) |
| `p_d12.jsonl` | 280 | Dec 12 legs with `proj`, `il`, `il_from`, `il_sd`, `p09`, `pp2`, `inj`, `gtd`, `psrc`, `upd`, `chg`, `lead` |
| `wf919.jsonl` | 1,501 | 10 fold rows (`fold, ntr, wa, wc, wu, wp, wi`) + 1,491 out-of-fold NO legs (`p_a, p_c, p_u, p_p, p_i`) |

Common leg fields: `sd` slate date, `tk` ticker, `seg` third ticker segment, `gk` game token, `th` points rung, `m` last pregame mid, `a` ask, `c` production probability, `y` result (1 = leg hit), `chg` class, `proj` on page PP1, `il` in last realised unit, `inow` in tonight's realised unit (null on Dec 12).

## Traps found

- `g781.jsonl` `tip` is Pacific wall-clock time stored as UTC. Do not subtract 8 hours again.
- `j617.jsonl` / `live617.jsonl` `inow` is false for a whole team when the team's unit was undefined that game, and the box top-five can leave out a standing first unit (Pittsburgh, Dec 10). A last-unit lookup must skip team-games with no `inow == true` row, and even then a whole-unit flip is an artifact.
- The CLA-338 source files (`pt338.jsonl`, `panel338.jsonl`, `legs338.jsonl`) and all but one of the CLA-243 parsed page files are gone. `j617.jsonl` and `live617.jsonl` are the only carriers of the CLA-338 class.
- The inflater needs a lot of memory. One call on two folders was fine. Three calls side by side (11 folders) took the box from 3.8 GiB to 0.75 GiB available; two were killed. Run one folder per call, one call at a time.
- Kalshi truncates long surnames in tickers (`DETMBRANDSEGGNYGRD28`, `MTLJSLAFKOVSK20`, `VANJLEKKERIMKI88`), so a name-key match misses about 2% of legs.

## Programs

### P1 `g_new.jsonl`
```
grep -h '"s":"nhl"' R/CLA-781_scripts/g781.jsonl | jq -c 'select(.d == "2026-12-12" or .d == "2026-12-26" or .d == "2026-12-18" or .d == "2026-12-21") | {sd: .d, tk: (.l | split(":")[0]), side, th: .thr, gk: .g, seg: (.l | split(":")[0] | split("-")[2]), m, a1, b1, w, cp1, y, tip, t1}' > S/g_new.jsonl
```

### P2 `p_old.jsonl`
```
cat S/g_new.jsonl R/CLA-617_scripts/live617.jsonl R/CLA-617_scripts/j617.jsonl | jq -n -c 'reduce inputs as $r ({G: {}, out: []}; if ($r | has("seg")) then .G[$r.tk + "|" + $r.side] = $r elif ($r | has("src")) then (if $r.src == "d26" then .out += [$r] else . end) elif ($r | has("fm")) then .out += [$r] else . end) | .G as $G | .out[] | if has("fm") then {sd, tk, side, th, gk, seg: (.tk | split("-")[2]), t, k, chg, proj, il, inow, m: .lm, a: .la, c: .c1, y: .hit, lead, src: "trk"} else ($G[.tk + "|no"]) as $q | {sd, tk, side: "no", th, gk: (.tk | split("-")[1]), seg: (.tk | split("-")[2]), t, k, chg, proj, il: (.chg == "STAY" or .chg == "DEMOTED"), inow, m: .mid, a: ($q.a1 // null), c: ($q.cp1 // null), y: .hit, lead: null, src: "d26"} end' > S/p_old.jsonl
```

### P3 page decode
```
od -An -v -tu1 data/raw/lineups/dailyfaceoff/2026-12-11/*.html.gz data/raw/lineups/dailyfaceoff/2026-12-09/*.html.gz | jq -s -c '<one-line body of R/CLA-243_scripts/inflate_gz.jq>' > S/dfo_d11_d09.jsonl
```
Check: 66 rows, `isize_ok` true on all, 32 team rows per day, 5 `pp1` listings on every team row.

### P4 `p_d12.jsonl`
`$M` is the code-point map used to fold diacritics (233 → e, 229 → a, 246 → o, 252 → u, 269 → c, 353 → s, 382 → z and so on; 51 entries, full list in the command as run).
```
cat S/dfo_d11_d09.jsonl S/p_old.jsonl S/g_new.jsonl | jq -n -c '{...} as $M | def tr: explode | map(. as $c | ($M[($c | tostring)] // ([$c] | implode))) | join(""); def nkey: tr | ascii_upcase | split(" ") | ((.[0][0:1]) + (.[1:] | join(""))) | gsub("[^A-Z]"; ""); def sg: gsub("[0-9]"; ""); ("2026-12-11T19:43:09Z" | fromdateiso8601) as $cap | reduce inputs as $r ({D: {}, P: [], legs: []}; if ($r | has("cap_day")) then (if $r.team == null then . else reduce $r.players[] as $p (.; ($p.name | nkey) as $K | reduce ($r.team[0:2], $r.team[0:3]) as $pre (.; .D[$r.cap_day][$pre + $K] |= ((. // {pp1: false, pp2: false, inj: null, gtd: false, psrc: $r.source_name, upd: $r.updated_at}) | .pp1 = (.pp1 or $p.grp == "pp1") | .pp2 = (.pp2 or $p.grp == "pp2") | .inj = (.inj // $p.inj) | .gtd = (.gtd or ($p.gtd == true))))) end) elif ($r | has("src")) then (if "2026-12-12" > $r.sd then .P += [$r] else . end) elif ($r | has("a1")) then (if $r.sd == "2026-12-12" then .legs += [$r] else . end) else . end) | .D as $D | (.P | reduce .[] as $r ({}; if $r.inow == true then .[$r.sd + "|" + $r.t] = true else . end)) as $T | (.P | reduce .[] as $r ({}; if $T[$r.sd + "|" + $r.t] == true then (($r.seg | sg) as $s | .[$s] as $cur | (if $cur == null or $r.sd >= $cur.sd then .[$s] = {sd: $r.sd, inow: $r.inow} else . end)) else . end)) as $L | .legs[] | (.seg | sg) as $s | ($D["2026-12-11"][$s]) as $p11 | ($D["2026-12-09"][$s]) as $p09 | ($L[$s]) as $last | (if $p11 == null then null else $p11.pp1 end) as $proj | (if $last != null then $last.inow elif $p09 != null then $p09.pp1 else null end) as $il | {sd, tk, side, th, gk, seg, k: $s, chg: (if $proj == null or $il == null then "UNK" elif $proj and $il then "STAY" elif $proj then "PROMOTED" elif $il then "DEMOTED" else "OFF" end), proj: $proj, il: $il, il_from: (if $last != null then "trk" elif $p09 != null then "page09" else null end), il_sd: ($last.sd // null), p09: (if $p09 == null then null else $p09.pp1 end), pp2: ($p11.pp2 // null), inj: ($p11.inj // null), gtd: ($p11.gtd // null), psrc: ($p11.psrc // null), upd: ($p11.upd // null), inow: null, m, a: .a1, c: .cp1, y, lead: (((.tip - $cap) / 3600) * 10 | round / 10), src: "d12"}' > S/p_d12.jsonl
```
Golden counts: 280 rows; `proj` true 155, false 119, null 6; class STAY 143, OFF 110, PROMOTED 12, DEMOTED 7, UNK 8; lead 14.3 to 23.3 h; page-to-page (`p09` vs `proj`) changed 7 of 272.

A first version took `il` from the last tracked row without the team-defined-unit filter (`$T`). It labelled 36 legs PROMOTED, including whole first units. It was replaced by the version above before any scoring.

### P5 walk-forward → `wf919.jsonl`
```
cat S/p_old.jsonl S/p_d12.jsonl | jq -s -c 'def sig: 1 / (1 + ((0 - .) | exp)); def dot($a; $b): reduce range(0; ($a | length)) as $i (0; . + $a[$i] * $b[$i]); def solve($A; $b): ($b | length) as $n | reduce range(0; $n) as $i ({A: $A, b: $b}; (.A[$i][$i]) as $p | .A[$i] = (.A[$i] | map(. / $p)) | .b[$i] = (.b[$i] / $p) | reduce (range(0; $n) | select(. != $i)) as $r (.; (.A[$r][$i]) as $f | .A[$r] = ([range(0; $n) as $c | .A[$r][$c] - $f * .A[$i][$c]]) | .b[$r] = (.b[$r] - $f * .b[$i]))) | .b; def fit($rows; $K; $lam): reduce range(0; 8) as $it ([range(0; $K) | if . == 1 then 1 else 0 end]; . as $w | (reduce $rows[] as $r ({g: [range(0; $K) | 0], H: [range(0; $K) | [range(0; $K) | 0]]}; (dot($w; $r.xv[0:$K]) | sig) as $p | ($p * (1 - $p)) as $v | reduce range(0; $K) as $a (.; .g[$a] += ($r.y - $p) * $r.xv[$a] | reduce range(0; $K) as $b (.; .H[$a][$b] += $v * $r.xv[$a] * $r.xv[$b])))) as $s | (reduce range(2; $K) as $a ($s; .g[$a] -= $lam * $w[$a] | .H[$a][$a] += $lam)) as $s2 | solve($s2.H; $s2.g) as $d | [range(0; $K) as $j | $w[$j] + $d[$j]]); def lo: (if . > 0.99 then 0.99 elif 0.01 > . then 0.01 else . end) | (. / (1 - .)) | log; (map(select(.side == "no" and .chg != "UNK" and .m != null) | . + {dt: .sd, lm: (.m | lo)}) | map(. + {xa: [1, .lm], xc: [1, .lm, (if .chg == "PROMOTED" then 1 else 0 end), (if .chg == "DEMOTED" then 1 else 0 end), (if .chg == "STAY" then 1 else 0 end)], xp: [1, .lm, (if .proj then 1 else 0 end)], xi: [1, .lm, (if .il then 1 else 0 end)]})) as $R | ($R | map(.dt) | unique) as $D | range(3; ($D | length)) as $j | $D[$j] as $d | ($R | map(select($d > .dt))) as $tr | (fit($tr | map(. + {xv: .xa}); 2; 0)) as $wa | (fit($tr | map(. + {xv: .xc}); 5; 5)) as $wc | (fit($tr | map(. + {xv: .xc}); 5; 0.01)) as $wu | (fit($tr | map(. + {xv: .xp}); 3; 5)) as $wp | (fit($tr | map(. + {xv: .xi}); 3; 5)) as $wi | ({fold: $d, ntr: ($tr | length), wa: $wa, wc: $wc, wu: $wu, wp: $wp, wi: $wi}), ($R[] | select(.dt == $d) | {dt, tk, seg, gk, th, chg, proj, il, m, a, c, y, src, p_a: (dot($wa; .xa) | sig), p_c: (dot($wc; .xc) | sig), p_u: (dot($wu; .xc) | sig), p_p: (dot($wp; .xp) | sig), p_i: (dot($wi; .xi) | sig)})' > S/wf919.jsonl
```
`solve` and `fit` are the CLA-904 helpers (Gauss-Jordan; 8 Newton steps from intercept 0, slope 1; ridge on weights from index 2 on).

### P6 scoring
```
jq -s -c 'def r5: . * 100000 | round / 100000; def r2: . * 100 | round / 100; def br(f): (map(pow(.y - (f); 2)) | add / length) | r5; def tt(f): (group_by(.dt) | map(map(f) | add)) as $c | ($c | length) as $C | (($c | add) / $C) as $m | (($c | map((. - $m) * (. - $m)) | add) / ($C - 1) | sqrt) as $sd | ($m / ($sd / ($C | sqrt))) | r2; def cb: {n: length, dates: (map(.dt) | unique | length), hit: ((map(.y) | add / length) * 1000 | round / 10), mid: ((map(.m) | add / length) * 1000 | round / 10), b_m: br(.m), b_ask: br(.a), b_a: br(.p_a), b_c: br(.p_c), b_u: br(.p_u), b_p: br(.p_p), b_i: br(.p_i), b_mod: (map(select(.c != null)) | [length, br(.c), br(.m)])}; def ct: cb + {t_a_m: tt(pow(.y - .p_a; 2) - pow(.y - .m; 2)), t_c_m: tt(pow(.y - .p_c; 2) - pow(.y - .m; 2)), t_c_a: tt(pow(.y - .p_c; 2) - pow(.y - .p_a; 2)), t_u_m: tt(pow(.y - .p_u; 2) - pow(.y - .m; 2)), t_p_m: tt(pow(.y - .p_p; 2) - pow(.y - .m; 2)), t_i_m: tt(pow(.y - .p_i; 2) - pow(.y - .m; 2)), t_ask_m: tt(pow(.y - .a; 2) - pow(.y - .m; 2))}; map(select(has("tk"))) | {all: ct, hi90: (map(select(.m >= 0.9)) | ct), mid8590: (map(select(.m >= 0.85 and 0.9 > .m)) | ct), lo85: (map(select(0.85 > .m)) | ct), d12: (map(select(.dt == "2026-12-12")) | cb), d26: (map(select(.dt == "2026-12-26")) | cb), by_date: (group_by(.dt) | map({dt: .[0].dt, n: length, b_m: br(.m), b_c: br(.p_c), b_a: br(.p_a)}))}' S/wf919.jsonl
```
Golden: all n 1,491, `b_m` 0.12675, `b_c` 0.12738, `t_c_m` 1.41, `t_c_a` 2.5; hi90 n 340, `b_m` 0.06342, `b_c` 0.06347; d12 n 262, `b_m` 0.12195, `b_c` 0.12302.

### P7 bucket tables (input `cat S/p_old.jsonl S/p_d12.jsonl | jq -s`)
Cell: `((map(.y - .m) | add) / $n) as $g`, game-clustered SE `(group_by(.gk) | map((map(.y - .m - $g) | add)) | map(. * .) | add | sqrt) / $n`. Filter `.side == "no" and .chg != "UNK"`. Groupings: `.chg`; `[.chg, band]` with bands at mid 0.85, 0.90, 0.96; `.m >= 0.9` by `.chg`, by `.proj`, by `[.th, .proj]`, by `.inow` within `proj`, by `.sd`; Dec 12 alone by `.chg` and by `.proj`; `[.th, changed]`; `[("2026-12-10" > .sd), .chg]`; YES legs by `.proj` and `.chg`; Dec 12 by `[(.psrc | .[0:9] == "Last Game"), .proj]`.
Golden: PROMOTED n 93 hit 86.0 mid 81.7 SE 3.7; DEMOTED n 79 gap 0.0 SE 4.1; 90%+ n 460 hit 93.0 mid 92.2.

### P8 selection
```
jq -s -c 'def pick(f; $n): group_by(.dt) | map(sort_by(0 - (f)) | reduce .[] as $r ({ids: {}, out: []}; if $n > (.out | length) and (.ids[$r.seg] == null) then .ids[$r.seg] = 1 | .out += [$r] else . end) | .out); def summ: (map(length) | add) as $n | {dates: length, n: $n, hits: (map(map(.y) | add) | add), ask: (((map(map(.a) | add) | add) / $n) * 1000 | round / 10), allhit: (map(select((map(.y) | add) == length)) | length), perdate: (map(map(.y) | add))}; map(select(has("tk"))) as $R | [4, 8, 16] | map(. as $n | {n: $n, by_mid: ($R | pick(.m; $n) | summ), by_class_model: ($R | pick(.p_c; $n) | summ), veto_changes: ($R | map(select(.chg == "OFF" or .chg == "STAY")) | pick(.m; $n) | summ), nonmember_only: ($R | map(select(.proj == false)) | pick(.m; $n) | summ), member_only: ($R | map(select(.proj == true)) | pick(.m; $n) | summ)})' S/wf919.jsonl
```
Golden (top 16): by mid 149, class model 148, veto 150, non-member 151, member 141 of 160.

### P9 totals
```
cat S/p_old.jsonl R/CLA-617_scripts/g617.jsonl | jq -n -c 'reduce inputs as $r ({C: {}, G: []}; if ($r | has("goals")) then (if "2026-12-27" > $r.sd then .G += [$r] else . end) else (.C[$r.sd + "|" + $r.t] |= ((. // {pl: {}, ch: {}}) | .pl[$r.seg] = 1 | (if $r.chg == "PROMOTED" or $r.chg == "DEMOTED" then .ch[$r.seg] = $r.chg else . end))) end) | .C as $C | [.G[] | . as $g | ($g.teams | map($C[$g.sd + "|" + .])) as $cs | select(($cs | map(select(. != null)) | length) == 2) | {sd: $g.sd, tot: ($g.goals | length), nch: ($cs | map(.ch | length) | add), teams: [range(0; 2) as $i | {nch: ($cs[$i].ch | length), gf: ($g.goals | map(select(.tm == $g.teams[$i])) | length), ppg: ($g.goals | map(select(.tm == $g.teams[$i] and .st == "power-play")) | length)}]}]'
```
then group by `.nch >= 1`. Golden: 66 games; changed 29 games mean 6.55, unchanged 37 games mean 6.14. The Dec 27 filter on `g617.jsonl` is required.
