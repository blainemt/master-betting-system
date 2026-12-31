# CLA-914 scripts: referee crew whistle rate (NBA-11), walk-forward validation pass 4

Claude Architect worker 3, 2026-12-30, 04:30 to about 05:00 AM PT. Research only. Report:
`../cla-914_walk_forward_validation_referee_crew_whistle_rate.md`.

## What ran and what did not

- **Every number came from inline single-line `jq` programs.** `python3 -c "print(1)"` was refused in this runner
  (needs approval), so no Python and no DuckDB ran.
- `cla914_whistle_monitor.py` is a port of the rater plus the monitors. It has **never been executed**.
- No SQLite database, `-wal`/`-shm` file, parquet file or protected app was opened. No network call, order or RFQ.
  No production file was edited, no daemon touched, no git command run.
- **Holdout.** Stage A (P2) and the team-box extract (P15) drop every game whose Pacific date is 2026-12-27 or later
  *before anything is stored*. Context snapshots are read for Dec 8 to Dec 26 only (the globs stop at `2026-12-2[0-6]`).
  Legs come from `CLA-781_scripts/g781.jsonl`, which already stops at ticker date token Dec 26. No Dec 27+ outcome
  was read.

Paths: `R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-914_scripts`,
`D` = `/workspace/master-betting/data/raw`, `C` = `/workspace/master-betting/research/context`. Type them in full
when pasting (shell variables and `cd` plus a redirect are refused in this runner). The jq bodies below are verbatim.

## Files

| File | Rows | Built by | Fields and notes |
|---|---:|---|---|
| `nba_hist.jsonl` | 3,662 | P1 | `gid`, `d`, `s` (season start year), `h`, `a`, `refs` (lowercase letters only), `mins`, `pf`, `fta`, `pts`. Seasons 2023: 1,210; 2024: 1,225; 2025: 1,225; 2026: 2 |
| `ga_nba_raw.jsonl` | 643 (447 unique games) | P2 | summary and grading copies of a game are both kept; `d` is the Pacific date; `hs`/`as` final scores; `ouc` DraftKings closing total (`pickcenter[0].overUnder`), `ouo` opening total, `ouc2` close parsed from the line text, `spc` spread; 2026-10-20 to 2026-12-26 |
| `crew_nba.jsonl` | game rows + snapshots | P3 | one row per game of four seasons with as-of `cw`/`cf`/`ct`, centred `zw`/`zf`/`zt`, `nmin`, realised `w`/`f`/`t`, residuals `ew`/`ef`/`et`; then one `kind: "snap"` row per 2026-27 game date (`asof`, `zs` moments, referee sums `R`) |
| `pregame_nba.jsonl` | 89 | P4 | pregame crews from `C/2026-12-DD.json`, Dec 8 to Dec 26: `k`, `slate`, `ev`, `home`, `away`, `tip`, `fa` (fetch time), `refs`, `prodz` |
| `gz914.jsonl` | 450 | P5 | 447 post-game rows + 3 Dec 22 context-only rows, keyed by Kalshi event token `key`; `zw` post-game-crew as-of z, `pz` pregame z, `same` (crews equal), `ouc`, `ouo`, scores, residuals |
| `legs914.jsonl` | 15,095 | P6 | every NBA leg of `g781` with `z` (pregame z when a pregame crew exists, else `zw`), `nmin`, `pre`, mid `m`, width `w` in cents, outcome `y`, `pl` player code |
| `wf914.jsonl` | 13 folds + 9,261 rows | P11 | `kind: "fold"` (`d`, `ntr`, `nte`, `c2`, `c3`) and `kind: "row"` (`m`, `y`, `p1`, `p2`, `p3`) |
| `box_team_raw.jsonl` | 643 (447 unique games) | P15 | `gid`, `d`, `tm[2]` with `ab`, `ast`, `reb`, `orb`, `tpm`, `tpa`, `fgm`, `fga`, `ftm`, `fta`, `tov`, `fbp`, `pip` |
| `prod_idx_nba.jsonl` | 89 | P20a | production crew indices stored in the context snapshots: `ev`, `slate`, `pace_z`, `whistle_z`, `fta_z` |
| `multiple_testing_ledger.jsonl` | 13 | hand | cells tested in this pass, by family |
| `cla914_whistle_monitor.py` | | hand | unexecuted port: rater, monitors, promotion check, shadow rows |

## Golden values

| Check | Value |
|---|---|
| P2 | 643 rows, 447 unique games, all with officials and a closing total; dates Oct 20 to Dec 26 |
| P5 | 450 keys; 86 games with both a pregame and a post-game crew, 85 identical, largest z gap 2.2e-16; 405 rated (`nmin >= 10`); 65 HIGH, 73 LOW |
| P6 | 15,095 legs, all joined; 14,556 rated on 113 of 117 games; 11,069 with a pregame crew; 3,504 rated legs at mid 0.90+ and width 5c or less (875 YES, 2,629 NO) |
| P11 | 13 test dates (Dec 8 to Dec 26), 9,261 test rows on 96 games |
| P15 | 447 unique games, no null assists |
| P20 | 89 production rows, 86 joined to a finished game with a close; 6 with `pace_z >= 1` |

## Programs

### P1 prior-season game rows from the referee history CSV
```
jq -R -c 'def nz: ascii_downcase | gsub("[^a-z]"; ""); select(startswith("gid,") | not) | split(",") | select(length >= 30 and .[29] != "" and .[23] != "") | {gid: .[0], d: .[1], s: (.[2]|tonumber), h: .[3], a: .[11], refs: (.[29] | split("|") | map(nz)), mins: (.[22]|tonumber), pf: (.[23]|tonumber), fta: (.[24]|tonumber), pts: (.[25]|tonumber)}' /workspace/master-betting/research/context/ref_history/nba_games_refs.csv > S/nba_hist.jsonl
```

### P2 stage A: finished 2026-27 games before the sealed dates
```
cat D/nba_v2/summary/*.json D/grading/espn_nba_*.json | jq -c 'def nz: ascii_downcase | gsub("[^a-z]"; ""); def tstat($n): [.boxscore.teams[]? | (.statistics // [])[] | select(.name == $n) | .displayValue]; def ln: if . == null then null else (ltrimstr("o") | ltrimstr("u") | tonumber?) end; (.header.competitions[0]) as $c | select($c.status.type.name == "STATUS_FINAL") | select((.header.league.abbreviation // "") == "NBA") | ($c.date | strptime("%Y-%m-%dT%H:%MZ") | mktime - 28800 | strftime("%Y-%m-%d")) as $d | select("2026-12-27" > $d) | ($c.competitors | map(select(.homeAway == "home"))[0]) as $H | ($c.competitors | map(select(.homeAway == "away"))[0]) as $A | (($H.linescores // []) | length) as $ls | (48 + 5 * ([0, ($ls - 4)] | max)) as $mins | (tstat("fouls") | if length == 2 then (map(tonumber) | add) else null end) as $pf | (tstat("freeThrowsMade-freeThrowsAttempted") | if length == 2 then (map(split("-")[1] | tonumber) | add) else null end) as $fta | (($H.score | tonumber) + ($A.score | tonumber)) as $pts | [(.gameInfo.officials // [])[] | .fullName | nz] as $refs | select($pf != null and $fta != null) | (.pickcenter // [] | first) as $pc | {sp: "nba", gid: .header.id, d: $d, ts: $c.date, s: (.header.season.year - 1), stype: .header.season.type, h: $H.team.abbreviation, a: $A.team.abbreviation, hs: ($H.score|tonumber), as: ($A.score|tonumber), refs: $refs, mins: $mins, pf: $pf, fta: $fta, pts: $pts, ouc: ($pc.overUnder // null), ouo: ($pc.total.over.open.line | ln), ouc2: ($pc.total.over.close.line | ln), spc: ($pc.spread // null)}' > S/ga_nba_raw.jsonl
```

### P3 as-of crew rater
This is `R/CLA-238_scripts/stage_b_rater.jq` with the sport fixed to `nba`, the extra game fields carried through,
and **every** current-season snapshot emitted (the original kept the last 30).
```
cat S/nba_hist.jsonl S/ga_nba_raw.jsonl | jq -s -c 'def z: {n:0,w:0,f:0,t:0}; def m0: {n:0,w:0,f:0,t:0,ww:0,ff:0,tt:0}; def upd($k; $e): .[$k] = ((.[$k] // z) | .n += 1 | .w += $e.w | .f += $e.f | .t += $e.t); def shr($o; $k; $K): ($o[$k] // z) | {n: .n, w: (.w/(.n+$K)), f: (.f/(.n+$K)), t: (.t/(.n+$K))}; def mean3: {w: (.w/.n), f: (.f/.n), t: (.t/.n)}; def mst: {n: .n, mu: {w: (.w/.n), f: (.f/.n), t: (.t/.n)}, sd: {w: (((.ww/.n) - ((.w/.n)*(.w/.n))) | sqrt), f: (((.ff/.n) - ((.f/.n)*(.f/.n))) | sqrt), t: (((.tt/.n) - ((.t/.n)*(.t/.n))) | sqrt)}}; def zsel: (if .M.n >= 100 then ((.M|mst) + {src: "season"}) elif .MP != null then (.MP + {src: "prior"}) else null end); {K:100, Kt:8, m0:30, dec:0.6, reg:48, fl:10} as $p | "nba" as $sp | unique_by(.gid | tostring) | map(select((.refs|length) >= 2) | .gid |= tostring | (if .w == null and .pf != null and (.mins // 0) > 0 then (.w = (.pf*$p.reg/.mins) | .f = (.fta*$p.reg/.mins) | .t = (.pts*$p.reg/.mins)) else . end) | select(.w != null)) | sort_by([.d, .gid]) | (map(.s) | max) as $smax | group_by(.d) | reduce .[] as $G ({L:z, T:{}, R:{}, P:null, M:m0, MP:null, cs:null, asof:null, out:[], snaps:[]}; ($G[0].s) as $s | (if .cs != null and .cs != $s then (.P = (.L|mean3) | .L = z | .T = {} | .MP = (if .M.n >= 100 then (.M|mst) else .MP end) | .M = m0 | .R |= map_values({n:(.n*$p.dec), w:(.w*$p.dec), f:(.f*$p.dec), t:(.t*$p.dec)})) else . end) | .cs = $s | . as $st | ($st|zsel) as $ms | (if $st.P == null then (if $st.L.n > 0 then ($st.L|mean3) else {w:([$G[].w]|add/length), f:([$G[].f]|add/length), t:([$G[].t]|add/length)} end) else {w:(($st.L.w + $p.m0*$st.P.w)/($st.L.n+$p.m0)), f:(($st.L.f + $p.m0*$st.P.f)/($st.L.n+$p.m0)), t:(($st.L.t + $p.m0*$st.P.t)/($st.L.n+$p.m0))} end) as $lg | [$G[] | . as $g | shr($st.T; $g.h; $p.Kt) as $th | shr($st.T; $g.a; $p.Kt) as $ta | [$g.refs[] | shr($st.R; .; $p.K)] as $rr | ($rr|map(.w)|add) as $cw | ($rr|map(.f)|add) as $cf | ($rr|map(.t)|add) as $ct | {g: $g, dl: {w: ($g.w - $lg.w), f: ($g.f - $lg.f), t: ($g.t - $lg.t)}, e: {w: ($g.w - $lg.w - $th.w - $ta.w), f: ($g.f - $lg.f - $th.f - $ta.f), t: ($g.t - $lg.t - $th.t - $ta.t)}, row: {sp: $sp, gid: $g.gid, d: $g.d, s: $s, h: $g.h, a: $g.a, hs: $g.hs, as: $g.as, refs: $g.refs, ouc: $g.ouc, ouo: $g.ouo, spc: $g.spc, pts: $g.pts, mins: $g.mins, cw: $cw, cf: $cf, ct: $ct, zw: (if $ms == null then null else (($cw - $ms.mu.w)/$ms.sd.w) end), zf: (if $ms == null then null else (($cf - $ms.mu.f)/$ms.sd.f) end), zt: (if $ms == null then null else (($ct - $ms.mu.t)/$ms.sd.t) end), zsrc: $ms.src, nmin: ($rr|map(.n)|min), nav: ($rr|map(.n)|add/length), w: $g.w, f: $g.f, t: $g.t, lgw: $lg.w, lgf: $lg.f, lgt: $lg.t}}] as $rows | (reduce $rows[] as $r (.; .L.n += 1 | .L.w += $r.g.w | .L.f += $r.g.f | .L.t += $r.g.t | .T |= upd($r.g.h; $r.dl) | .T |= upd($r.g.a; $r.dl) | (reduce $r.g.refs[] as $ref (.; .R |= upd($ref; $r.e))) | (if $r.row.nmin >= $p.fl then (.M.n += 1 | .M.w += $r.row.cw | .M.f += $r.row.cf | .M.t += $r.row.ct | .M.ww += ($r.row.cw * $r.row.cw) | .M.ff += ($r.row.cf * $r.row.cf) | .M.tt += ($r.row.ct * $r.row.ct)) else . end) | .out += [$r.row + {ew: $r.e.w, ef: $r.e.f, et: $r.e.t}])) | .asof = $G[0].d | (if $s == $smax then .snaps += [{kind: "snap", sp: $sp, asof: $G[0].d, season: $s, K: $p.K, fl: $p.fl, zs: zsel, R: .R}] else . end)) | (.out + .snaps) | .[]' > S/crew_nba.jsonl
```

### P4 pregame crews from context snapshots (Dec 8 to Dec 26 only)
```
cat C/2026-12-0*.json C/2026-12-1*.json C/2026-12-2[0-6].json | jq -c 'def nz: ascii_downcase | gsub("[^a-z]"; ""); .date as $d | .games | to_entries[] | .key as $k | .value as $g | select($g.league == "NBA") | ($g.officials // {}) as $o | ([$o.crew_chief, $o.referee, $o.umpire] | map(select(. != null and . != ""))) as $raw | {src: "ctx", k: $k, slate: $d, ev: ($g.espn_event_id | tostring), home: $g.home, away: $g.away, tip: $g.tip_pt, fa: $o.fetched_at, st: $g.officials_status, refs: ($raw | map(nz)), prodz: ($o.crew_index_asof_through_2025_26.whistle_z // null)}' > S/pregame_nba.jsonl
```

### P5 game table keyed by Kalshi event token, with the pregame crew scored on the latest earlier snapshot
```
cat S/crew_nba.jsonl S/pregame_nba.jsonl | jq -n -c 'def kc: {"GS":"GSW","NY":"NYK","SA":"SAS","NO":"NOP","UTAH":"UTA","WSH":"WAS"}[.] // .; def tok($d; $a; $h): "26" + ({"10":"OCT","11":"NOV","12":"DEC"}[$d[5:7]]) + $d[8:10] + ($a|kc) + ($h|kc); reduce inputs as $r ({G:{}, S:[], C:[]}; if $r.kind == "snap" then .S += [$r] elif $r.src == "ctx" then .C += [$r] elif $r.s == 2026 then .G[tok($r.d; $r.a; $r.h)] = $r else . end) | . as $A | ($A.C | map(. as $c | tok($c.slate; $c.away; $c.home) as $key | ($A.S | map(select(.asof < $c.slate)) | last) as $sn | (if $sn == null or ($c.refs|length) < 2 then null else ([$c.refs[] | ($sn.R[.] // {n:0,w:0}) | {n: .n, w: (.w/(.n + 100))}]) end) as $rr | {key: $key, slate: $c.slate, ev: $c.ev, prefs: $c.refs, fa: $c.fa, tip: $c.tip, prodz: $c.prodz, snap: ($sn.asof // null), pcw: (if $rr == null then null else ($rr|map(.w)|add) end), pnmin: (if $rr == null then null else ($rr|map(.n)|min) end), pz: (if $rr == null or $sn.zs == null then null else ((($rr|map(.w)|add) - $sn.zs.mu.w)/$sn.zs.sd.w) end)}) | map({key: .key, value: .}) | from_entries) as $P | (($A.G | keys) + ($P | keys) | unique) | map(. as $k | ($A.G[$k]) as $g | ($P[$k]) as $p | {key: $k, d: ($g.d // $p.slate), gid: ($g.gid // $p.ev), has_post: ($g != null), has_pre: ($p != null and $p.pz != null), same: (if $g != null and $p != null and ($p.prefs|length) >= 2 then (($g.refs|sort) == ($p.prefs|sort)) else null end), zw: ($g.zw // null), zf: ($g.zf // null), zt: ($g.zt // null), nmin: ($g.nmin // null), pz: ($p.pz // null), pnmin: ($p.pnmin // null), prodz: ($p.prodz // null), fa: ($p.fa // null), tip: ($p.tip // null), w: ($g.w // null), f: ($g.f // null), ew: ($g.ew // null), ef: ($g.ef // null), et: ($g.et // null), lgw: ($g.lgw // null), lgf: ($g.lgf // null), pts: ($g.pts // null), mins: ($g.mins // null), hs: ($g.hs // null), as: ($g.as // null), ouc: ($g.ouc // null), ouo: ($g.ouo // null), spc: ($g.spc // null)}) | .[]' > S/gz914.jsonl
```

### P6 leg join
```
cat S/gz914.jsonl R/CLA-781_scripts/g781.jsonl | jq -n -c 'reduce inputs as $r ({G:{}, out:[]}; if ($r|has("key")) then .G[$r.key] = $r elif $r.s == "nba" then (.G[$r.g]) as $g | .out += [{l: $r.l, mk: ($r.mk|ltrimstr("player_")), side: $r.side, thr: $r.thr, g: $r.g, d: $r.d, pl: ($r.l|split("-")[2]), y: $r.y, m: $r.m, w: $r.w, a: $r.a1, b: $r.b1, cp: $r.cp1, mp: $r.mp1, V: $r.V, cls: $r.cls, j: ($g != null), z: (if $g == null then null elif $g.has_pre then $g.pz else $g.zw end), nmin: (if $g == null then null elif $g.has_pre then $g.pnmin else $g.nmin end), pre: (if $g == null then null else $g.has_pre end), zf: ($g.zf // null), ef: ($g.ef // null), ew: ($g.ew // null)}] else . end) | .out[]' > S/legs914.jsonl
```

### P7 persistence of the whistle index (2026-27, rated games)
```
jq -s -c 'def co(x; y): (map(x)|add/length) as $mx | (map(y)|add/length) as $my | (map((x-$mx)*(x-$mx))|add) as $sxx | (map((y-$my)*(y-$my))|add) as $syy | (map((x-$mx)*(y-$my))|add) as $sxy | {n: length, r: ($sxy/(($sxx*$syy)|sqrt)), b: ($sxy/$sxx), se: (((($syy - $sxy*$sxy/$sxx)/(length-2))/$sxx)|sqrt)} | . + {t: (.b/.se)}; map(select(.has_post and .nmin >= 10 and .zw != null)) | {all_w: co(.zw; .ew), all_f: co(.zf; .ef), all_wf: co(.zw; .ef), all_t: co(.zt; .et), old_block: (map(select((.d < "2026-11-18") or (.d > "2026-11-30" and .d < "2026-12-22"))) | co(.zw; .ew)), new_block: (map(select((.d >= "2026-11-18" and "2026-11-30" >= .d) or .d >= "2026-12-22")) | {w: co(.zw; .ew), f: co(.zw; .ef)}), octnov: (map(select(.d < "2026-12-01")) | co(.zw; .ew)), dec: (map(select(.d >= "2026-12-01")) | co(.zw; .ew)), raw_w_per_z: co(.zw; .w), raw_fta_per_z: co(.zw; .f), pts_per_z: co(.zw; (.pts*48/.mins))}' S/gz914.jsonl
```

### P8 game total against the DraftKings close, by crew bucket
```
jq -s -c 'def co(x; y): (map(x)|add/length) as $mx | (map(y)|add/length) as $my | (map((x-$mx)*(x-$mx))|add) as $sxx | (map((y-$my)*(y-$my))|add) as $syy | (map((x-$mx)*(y-$my))|add) as $sxy | {n: length, b: ($sxy/$sxx), se: (((($syy - $sxy*$sxy/$sxx)/(length-2))/$sxx)|sqrt)} | . + {t: (.b/.se)}; def rt(c): ((map(select(c))|length) as $k | {k: $k, p: ($k/length)}); map(select(.has_post and .nmin >= 10 and .zw != null and .ouc != null) | . + {tot: (.hs + .as), ot: (.mins > 48)} | . + {rs: (.tot - .ouc), mv: (.ouc - .ouo), bk: (if .zw >= 1 then "3_HIGH" elif -1 >= .zw then "1_LOW" else "2_MID" end)}) | {n: length, close_resid_on_z: co(.zw; .rs), move_on_z: co(.zw; .mv), close_on_z: co(.zw; .ouc), open_resid_on_z: co(.zw; (.tot - .ouo)), absresid_on_z: co(.zw; (.rs | if . < 0 then 0 - . else . end)), sd_rs: ((map(.rs*.rs)|add/length)|sqrt), buckets: (group_by(.bk) | map({bk: .[0].bk, n: length, mean_rs: (map(.rs)|add/length), ot: rt(.ot).p, over10: rt(.rs > 10), over15: rt(.rs > 15), over20: rt(.rs > 20), over25: rt(.rs > 25), under10: rt(-10 > .rs), under15: rt(-15 > .rs), under20: rt(-20 > .rs)}))}' S/gz914.jsonl
```

### P9a leg bucket tables, mid 0.90+ (and 0.85 to 0.90), width 5c or less
```
jq -s -c 'def cz: (map(.y - .m)|add/length) as $mu | (group_by(.g) | map((map(.y - .m - $mu)|add) | . * .) | add | sqrt) as $s | {n: length, g: (map(.g)|unique|length), hit: ((map(.y)|add/length)*1000|round/10), mid: ((map(.m)|add/length)*1000|round/10), d: ($mu*1000|round/10), se: ($s/length*1000|round/10), br_m: ((map((.y - .m)*(.y - .m))|add/length)*100000|round/100000)}; def bk: if .z >= 1 then "3_HIGH" elif -1 >= .z then "1_LOW" else "2_MID" end; map(select(.z != null and .nmin >= 10 and .m != null and .w != null and 5 >= .w)) | {all90: (map(select(.m >= 0.9)) | group_by(bk) | map({b: .[0]|bk} + cz)), yes90: (map(select(.m >= 0.9 and .side == "yes")) | group_by(bk) | map({b: .[0]|bk} + cz)), no90: (map(select(.m >= 0.9 and .side == "no")) | group_by(bk) | map({b: .[0]|bk} + cz)), yes96: (map(select(.m >= 0.96 and .side == "yes")) | group_by(bk) | map({b: .[0]|bk} + cz)), yes90_96: (map(select(.m >= 0.9 and 0.96 > .m and .side == "yes")) | group_by(bk) | map({b: .[0]|bk} + cz)), all85_90: (map(select(.m >= 0.85 and 0.9 > .m)) | group_by(bk) | map({b: .[0]|bk} + cz)), tot: (map(select(.m >= 0.9)) | cz)}' S/legs914.jsonl
```

### P9b the same by market and side
```
jq -s -c 'def cz: (map(.y - .m)|add/length) as $mu | (group_by(.g) | map((map(.y - .m - $mu)|add) | . * .) | add | sqrt) as $s | {n: length, g: (map(.g)|unique|length), hit: ((map(.y)|add/length)*1000|round/10), mid: ((map(.m)|add/length)*1000|round/10), d: ($mu*1000|round/10), se: ($s/length*1000|round/10)}; def bk: if .z >= 1 then "3_HIGH" elif -1 >= .z then "1_LOW" else "2_MID" end; map(select(.z != null and .nmin >= 10 and .m != null and .w != null and 5 >= .w and .m >= 0.9)) | group_by(.mk + "_" + .side) | map({k: (.[0].mk + "_" + .[0].side), cells: (group_by(bk) | map({b: .[0]|bk} + cz))})' S/legs914.jsonl
```

### P10 slopes of (outcome minus mid) on crew z, game-clustered; `b` and `se` in points of hit rate per z
```
jq -s -c 'def sl(x; r): (map(x)|add/length) as $mx | (map(r)|add/length) as $mr | (map((x-$mx)*(x-$mx))|add) as $sxx | ((map((x-$mx)*(r-$mr))|add)/$sxx) as $b | (group_by(.g) | map((map((x-$mx)*((r-$mr) - $b*(x-$mx)))|add) | . * .) | add) as $v | {n: length, g: (map(.g)|unique|length), b: ($b*10000|round/100), se: ((($v|sqrt)/$sxx)*10000|round/100)} | . + {t: (.b/.se*100|round/100)}; map(select(.z != null and .nmin >= 10 and .m != null and .w != null and 5 >= .w) | . + {sg: (if .side == "yes" then 1 else -1 end)} | . + {xs: (.z * .sg), xp: (if .mk == "points" then (.z * .sg) else 0 end)}) | {m90: (map(select(.m >= 0.9)) | {by_mk_side: (group_by(.mk + "_" + .side) | map({k: (.[0].mk + "_" + .[0].side)} + sl(.z; (.y - .m)))), by_mk_signed: (group_by(.mk) | map({k: .[0].mk} + sl(.xs; (.y - .m)))), pooled_all_signed: sl(.xs; (.y - .m)), pts_signed: (map(select(.mk == "points")) | sl(.xs; (.y - .m))), yes_all: (map(select(.side == "yes")) | sl(.z; (.y - .m))), no_all: (map(select(.side == "no")) | sl(.z; (.y - .m)))}), m75: (map(select(.m >= 0.75)) | {by_mk_signed: (group_by(.mk) | map({k: .[0].mk} + sl(.xs; (.y - .m)))), pooled_all_signed: sl(.xs; (.y - .m)), yes_all: (map(select(.side == "yes")) | sl(.z; (.y - .m))), no_all: (map(select(.side == "no")) | sl(.z; (.y - .m)))}), all_tight: {by_mk_signed: (group_by(.mk) | map({k: .[0].mk} + sl(.xs; (.y - .m)))), pooled_all_signed: sl(.xs; (.y - .m))}}' S/legs914.jsonl
```

### P11 walk-forward build (expanding window, 5 burn-in dates, ridge 20, 12 Newton steps)
`p1` = points-only signed offset (the CLA-238 convention), `p2` = one pooled signed coefficient, `p3` = one coefficient per market.
```
jq -s -c 'def sig: 1/(1+((0 - .)|exp)); def lg: (. / (1 - .)) | log; def fitc($rows; $lam): reduce range(0;12) as $i (0; . as $c | ($rows | map(((.l + $c*.x)|sig) as $p | {g: (.x*(.y - $p)), h: (.x*.x*$p*(1-$p))})) as $gh | $c + ((($gh|map(.g)|add) - $lam*$c) / (($gh|map(.h)|add) + $lam))); map(select(.z != null and .nmin >= 10 and .m != null and .w != null and 5 >= .w and .m >= 0.75) | (if .m > 0.995 then 0.995 else .m end) as $mm | {d, g, mk, side, y, m: $mm, l: ($mm|lg), x: (.z * (if .side == "yes" then 1 else -1 end))}) as $R | ($R | map(.d) | unique) as $D | [range(5; $D|length) as $i | $D[$i] as $td | ($R | map(select(.d < $td))) as $tr | ($R | map(select(.d == $td))) as $te | fitc($tr | map(select(.mk == "points")); 20) as $cp | fitc($tr | map(select(.mk == "assists")); 20) as $ca | fitc($tr | map(select(.mk == "rebounds")); 20) as $cr | fitc($tr | map(select(.mk == "threes")); 20) as $ct | fitc($tr; 20) as $c2 | {points: $cp, assists: $ca, rebounds: $cr, threes: $ct} as $c3 | {kind: "fold", d: $td, ntr: ($tr|length), nte: ($te|length), c2: $c2, c3: $c3}, ($te[] | {kind: "row", d, g, mk, side, y, m, p1: (if .mk == "points" then ((.l + $cp*.x)|sig) else .m end), p2: ((.l + $c2*.x)|sig), p3: ((.l + $c3[.mk]*.x)|sig)})] | .[]' S/legs914.jsonl > S/wf914.jsonl
```

### P12 walk-forward summary (`diff` = Brier of variant minus Brier of mid; `t` is date-clustered; positive = worse)
```
jq -s -c 'def br(f): (map((.y - f)*(.y - f))|add/length); def cmp(f): (length) as $n | (map(((.y - f)*(.y - f)) - ((.y - .m)*(.y - .m)))|add/$n) as $mu | (group_by(.d) | map((map(((.y - f)*(.y - f)) - ((.y - .m)*(.y - .m)) - $mu)|add) | . * .) | add | sqrt) as $s | {diff: ($mu*100000|round/100000), se: ($s/$n*100000|round/100000), t: (if $s > 0 then ($mu/($s/$n)*100|round/100) else null end), dates_better: (group_by(.d) | map(select((map(((.y - f)*(.y - f)) - ((.y - .m)*(.y - .m)))|add) < 0)) | length)}; def cell: {n: length, dates: (map(.d)|unique|length), games: (map(.g)|unique|length), hit: ((map(.y)|add/length)*1000|round/10), br_mid: (br(.m)*100000|round/100000), br_p1: (br(.p1)*100000|round/100000), br_p2: (br(.p2)*100000|round/100000), br_p3: (br(.p3)*100000|round/100000), v1: cmp(.p1), v2: cmp(.p2), v3: cmp(.p3)}; (map(select(.kind == "fold")) | map({d: .d[8:10], ntr, nte, c2: (.c2*1000|round/1000), cp: (.c3.points*1000|round/1000), ca: (.c3.assists*1000|round/1000), cr: (.c3.rebounds*1000|round/1000), ct: (.c3.threes*1000|round/1000)})) as $F | map(select(.kind == "row")) | {folds: $F, all75: cell, hi90: (map(select(.m >= 0.9)) | cell), yes90: (map(select(.m >= 0.9 and .side == "yes")) | cell), no90: (map(select(.m >= 0.9 and .side == "no")) | cell), yes96: (map(select(.m >= 0.96 and .side == "yes")) | cell), ast75: (map(select(.mk == "assists")) | cell), ast90: (map(select(.mk == "assists" and .m >= 0.9)) | cell), pts90: (map(select(.mk == "points" and .m >= 0.9)) | cell), d26_all: (map(select(.d == "2026-12-26")) | cell), d26_hi: (map(select(.d == "2026-12-26" and .m >= 0.9)) | cell), new_hi: (map(select((.d == "2026-12-22" or .d == "2026-12-23" or .d == "2026-12-26") and .m >= 0.9)) | cell)}' S/wf914.jsonl
```

### P13 block split (dates no earlier pass had crews for: Dec 22, 23, 26) and realised-whistle mediation
```
jq -s -c 'def sl(x; r): (map(x)|add/length) as $mx | (map(r)|add/length) as $mr | (map((x-$mx)*(x-$mx))|add) as $sxx | ((map((x-$mx)*(r-$mr))|add)/$sxx) as $b | (group_by(.g) | map((map((x-$mx)*((r-$mr) - $b*(x-$mx)))|add) | . * .) | add) as $v | {n: length, g: (map(.g)|unique|length), b: ($b*10000|round/100), se: ((($v|sqrt)/$sxx)*10000|round/100)} | . + {t: (.b/.se*100|round/100)}; map(select(.z != null and .nmin >= 10 and .m != null and .w != null and 5 >= .w and .m >= 0.75) | . + {xs: (.z * (if .side == "yes" then 1 else -1 end)), blk: (if (.d == "2026-12-22" or .d == "2026-12-23" or .d == "2026-12-26") then "new" else "old" end), half: (if "2026-12-13" >= .d then "h1" else "h2" end)}) | {by_block: (group_by(.blk) | map({blk: .[0].blk, n: length, g: (map(.g)|unique|length), mk: (group_by(.mk) | map({k: .[0].mk} + sl(.xs; (.y - .m)))), pooled: sl(.xs; (.y - .m)), pooled90: (map(select(.m >= 0.9)) | sl(.xs; (.y - .m))), pts90: (map(select(.m >= 0.9 and .mk == "points")) | sl(.xs; (.y - .m))), ast90: (map(select(.m >= 0.9 and .mk == "assists")) | sl(.xs; (.y - .m)))})), by_half_ast: (group_by(.half) | map({h: .[0].half} + (map(select(.mk == "assists")) | sl(.xs; (.y - .m))))), ast_by_side: (map(select(.mk == "assists")) | group_by(.side) | map({s: .[0].side} + sl(.z; (.y - .m)))), ast_pre_only: (map(select(.mk == "assists" and .pre == true)) | sl(.xs; (.y - .m))), ast_realised_ew: (map(select(.mk == "assists" and .ew != null)) | sl((.ew * (if .side == "yes" then 1 else -1 end)); (.y - .m))), ast_realised_ef: (map(select(.mk == "assists" and .ef != null)) | sl((.ef * (if .side == "yes" then 1 else -1 end)); (.y - .m))), pts_realised_ef: (map(select(.mk == "points" and .ef != null)) | sl((.ef * (if .side == "yes" then 1 else -1 end)); (.y - .m)))}' S/legs914.jsonl
```

### P14 cyclic-shift placebo on the leg slopes (all 112 shifts of the 113 date-sorted games)
```
jq -s -c 'map(select(.z != null and .nmin >= 10 and .m != null and .w != null and 5 >= .w and .m >= 0.75)) as $R | ($R | group_by(.g) | map({g: .[0].g, d: .[0].d, z: .[0].z}) | sort_by([.d, .g])) as $G | ($G | length) as $ng | def slope($rows; $zmap; f): ($rows | map(select(f) | {x: ($zmap[.g] * (if .side == "yes" then 1 else -1 end)), r: (.y - .m)})) as $A | ($A|map(.x)|add/length) as $mx | ($A|map(.r)|add/length) as $mr | (($A|map((.x-$mx)*(.r-$mr))|add) / ($A|map((.x-$mx)*(.x-$mx))|add)); [range(0; $ng) as $k | (reduce range(0; $ng) as $i ({}; .[$G[$i].g] = $G[(($i + $k) % $ng)].z)) as $zm | {k: $k, ast: slope($R; $zm; .mk == "assists"), pool: slope($R; $zm; true), pts: slope($R; $zm; .mk == "points"), pool90: slope($R; $zm; .m >= 0.9)}] as $S | $S[0] as $o | ($S[1:]) as $P | {obs: $o, n_shift: ($P|length), ast_sd: (($P|map(.ast*.ast)|add/length)|sqrt), ast_exceed: ($P | map(select((.ast|fabs) >= ($o.ast|fabs))) | length), pool_sd: (($P|map(.pool*.pool)|add/length)|sqrt), pool_exceed: ($P | map(select((.pool|fabs) >= ($o.pool|fabs))) | length), pts_sd: (($P|map(.pts*.pts)|add/length)|sqrt), pts_exceed: ($P | map(select((.pts|fabs) >= ($o.pts|fabs))) | length), pool90_sd: (($P|map(.pool90*.pool90)|add/length)|sqrt), pool90_exceed: ($P | map(select((.pool90|fabs) >= ($o.pool90|fabs))) | length)}' S/legs914.jsonl
```

### P15 team box totals, finished games before the sealed dates
```
cat D/nba_v2/summary/*.json D/grading/espn_nba_*.json | jq -c 'def ts($t; $n): ($t.statistics // []) | map(select(.name == $n) | .displayValue) | first; def num: if . == null then null else (tonumber? // null) end; def frac($i): if . == null then null else (split("-")[$i] | tonumber? // null) end; (.header.competitions[0]) as $c | select($c.status.type.name == "STATUS_FINAL") | select((.header.league.abbreviation // "") == "NBA") | ($c.date | strptime("%Y-%m-%dT%H:%MZ") | mktime - 28800 | strftime("%Y-%m-%d")) as $d | select("2026-12-27" > $d) | select((.boxscore.teams // []) | length == 2) | {gid: .header.id, d: $d, tm: [.boxscore.teams[] | . as $t | {ab: $t.team.abbreviation, ast: (ts($t; "assists")|num), reb: (ts($t; "totalRebounds")|num), orb: (ts($t; "offensiveRebounds")|num), tpm: (ts($t; "threePointFieldGoalsMade-threePointFieldGoalsAttempted")|frac(0)), tpa: (ts($t; "threePointFieldGoalsMade-threePointFieldGoalsAttempted")|frac(1)), fgm: (ts($t; "fieldGoalsMade-fieldGoalsAttempted")|frac(0)), fga: (ts($t; "fieldGoalsMade-fieldGoalsAttempted")|frac(1)), ftm: (ts($t; "freeThrowsMade-freeThrowsAttempted")|frac(0)), fta: (ts($t; "freeThrowsMade-freeThrowsAttempted")|frac(1)), tov: (ts($t; "totalTurnovers")|num), fbp: (ts($t; "fastBreakPoints")|num), pip: (ts($t; "pointsInPaint")|num)}]}' > S/box_team_raw.jsonl
```

### P16 game-level box slopes on crew z (per 48 minutes), split by whether the game carried tracker legs
Team adjustment uses full-window team means (not as-of): a variance reduction only, since z is fixed before the game.
```
cat S/gz914.jsonl S/box_team_raw.jsonl S/legs914.jsonl | jq -n -c 'def co(x; y): (map(x)|add/length) as $mx | (map(y)|add/length) as $my | (map((x-$mx)*(x-$mx))|add) as $sxx | (map((y-$my)*(y-$my))|add) as $syy | (map((x-$mx)*(y-$my))|add) as $sxy | {n: length, b: ($sxy/$sxx*1000|round/1000), se: ((((($syy - $sxy*$sxy/$sxx)/(length-2))/$sxx)|sqrt)*1000|round/1000)} | . + {t: (.b/.se*100|round/100)}; reduce inputs as $r ({G:{}, B:{}, LG:{}}; if ($r|has("key")) then (if $r.has_post then .G[$r.gid] = $r else . end) elif ($r|has("tm")) then .B[$r.gid] = $r elif ($r|has("pl")) then .LG[$r.g] = 1 else . end) | . as $A | [$A.G | to_entries[] | .value as $g | ($A.B[$g.gid]) as $b | select($b != null and $g.nmin >= 10 and $g.zw != null) | ($b.tm | map(.ast) | add) as $ast | select($ast != null) | {gid: $g.gid, d: $g.d, z: $g.zw, legs: ($A.LG[$g.key] != null), sc: (48 / $g.mins), ast: $ast, reb: ($b.tm|map(.reb)|add), tpm: ($b.tm|map(.tpm)|add), fgm: ($b.tm|map(.fgm)|add), fga: ($b.tm|map(.fga)|add), ftm: ($b.tm|map(.ftm)|add), fta: ($b.tm|map(.fta)|add), tov: ($b.tm|map(.tov)|add), orb: ($b.tm|map(.orb)|add), fbp: ($b.tm|map(.fbp)|add), pip: ($b.tm|map(.pip)|add), ouc: $g.ouc, pts: $g.pts, tms: ($b.tm|map(.ab)), ta: ($b.tm|map(.ast))}] | (map(.tms[0] as $t0 | .tms[1] as $t1 | [{t: $t0, a: (.ta[0]*.sc)}, {t: $t1, a: (.ta[1]*.sc)}]) | add | group_by(.t) | map({key: .[0].t, value: (map(.a)|add/length)}) | from_entries) as $TM | map(. + {a48: (.ast*.sc), r48: (.reb*.sc), t48: (.tpm*.sc), fgm48: (.fgm*.sc), ftm48: (.ftm*.sc), poss: ((.fga + 0.44*.fta + .tov - .orb)/2*.sc), ares: ((.ast*.sc) - $TM[.tms[0]] - $TM[.tms[1]]), afg: (.ast/.fgm)}) | {n: length, ast: co(.z; .a48), ast_teamadj: co(.z; .ares), ast_per_fgm: co(.z; .afg), reb: co(.z; .r48), tpm: co(.z; .t48), fgm: co(.z; .fgm48), ftm: co(.z; .ftm48), poss: co(.z; .poss), pip: co(.z; (.pip*.sc)), fbp: co(.z; (.fbp*.sc)), ast_teamadj_leggames: (map(select(.legs)) | co(.z; .ares)), ast_teamadj_nonleg: (map(select(.legs|not)) | co(.z; .ares)), ast_teamadj_dec: (map(select(.d >= "2026-12-01")) | co(.z; .ares)), ast_teamadj_octnov: (map(select(.d < "2026-12-01")) | co(.z; .ares)), sd_ares: ((map(.ares*.ares)|add/length)|sqrt), mean_ast: (map(.a48)|add/length)}'
```

### P17 total-tail walk-forward (expanding base rate vs base plus a crew term; 150-game burn-in, ridge 5)
```
jq -s -c 'def sig: 1/(1+((0 - .)|exp)); def lg: (. / (1 - .)) | log; def fitc($rows; $lam): reduce range(0;12) as $i (0; . as $c | ($rows | map(((.l + $c*.x)|sig) as $p | {g: (.x*(.y - $p)), h: (.x*.x*$p*(1-$p))})) as $gh | $c + ((($gh|map(.g)|add) - $lam*$c) / (($gh|map(.h)|add) + $lam))); [{e: "o10", k: 10, dir: 1}, {e: "o15", k: 15, dir: 1}, {e: "o20", k: 20, dir: 1}, {e: "u10", k: 10, dir: -1}, {e: "u15", k: 15, dir: -1}, {e: "u20", k: 20, dir: -1}] as $E | map(select(.has_post and .nmin >= 10 and .zw != null and .ouc != null) | {d, z: .zw, rs: (.hs + .as - .ouc)}) | sort_by(.d) as $G | ($G | map(.d) | unique) as $D | ($D | map(. as $d | select(($G | map(select(.d < $d)) | length) >= 150))) as $TD | [$TD[] as $td | ($G | map(select(.d < $td))) as $tr | ($G | map(select(.d == $td))) as $te | $E[] as $ev | ($tr | map(if $ev.dir == 1 then (if .rs > $ev.k then 1 else 0 end) else (if (0 - $ev.k) > .rs then 1 else 0 end) end)) as $ytr | ((($ytr|add) + 1)/(($ytr|length) + 2)) as $p0 | ($p0|lg) as $l0 | fitc([range(0; $tr|length) as $i | {l: $l0, x: ($tr[$i].z * $ev.dir), y: $ytr[$i]}]; 5) as $c | $te[] | (if $ev.dir == 1 then (if .rs > $ev.k then 1 else 0 end) else (if (0 - $ev.k) > .rs then 1 else 0 end) end) as $y | (($l0 + $c * .z * $ev.dir)|sig) as $p1 | {e: $ev.e, d: .d, y: $y, p0: $p0, p1: $p1, c: $c, hi: (.z >= 1), lo: (-1 >= .z)}] | group_by(.e) | map((length) as $n | (map(((.y - .p1)*(.y - .p1)) - ((.y - .p0)*(.y - .p0)))|add/$n) as $mu | (group_by(.d) | map((map(((.y - .p1)*(.y - .p1)) - ((.y - .p0)*(.y - .p0)) - $mu)|add) | . * .) | add | sqrt) as $s | {e: .[0].e, n: $n, dates: (map(.d)|unique|length), rate: ((map(.y)|add/$n)*1000|round/10), br_base: ((map((.y - .p0)*(.y - .p0))|add/$n)*100000|round/100000), br_crew: ((map((.y - .p1)*(.y - .p1))|add/$n)*100000|round/100000), diff: ($mu*100000|round/100000), t: ($mu/($s/$n)*100|round/100), c_last: (last.c*1000|round/1000), hi_n: (map(select(.hi))|length), hi_rate: ((map(select(.hi)|.y)|add/length)*1000|round/10), lo_n: (map(select(.lo))|length), lo_rate: ((map(select(.lo)|.y)|add/length)*1000|round/10)})' S/gz914.jsonl
```

### P18 placebo and block split for the open-to-close total move
```
jq -s -c 'map(select(.has_post and .nmin >= 10 and .zw != null and .ouc != null and .ouo != null) | {d, gid, z: .zw, rs: (.hs + .as - .ouc), mv: (.ouc - .ouo)}) | sort_by([.d, .gid]) as $G | ($G|length) as $n | def slope($k; f): ([range(0; $n) as $i | {x: $G[(($i + $k) % $n)].z, r: ($G[$i] | f)}]) as $A | ($A|map(.x)|add/$n) as $mx | ($A|map(.r)|add/$n) as $mr | (($A|map((.x-$mx)*(.r-$mr))|add) / ($A|map((.x-$mx)*(.x-$mx))|add)); [range(0; $n) as $k | {k: $k, mv: slope($k; .mv), rs: slope($k; .rs)}] as $S | $S[0] as $o | $S[1:] as $P | {n: $n, obs: $o, mv_sd: (($P|map(.mv*.mv)|add/length)|sqrt), mv_exceed: ($P|map(select((.mv|fabs) >= ($o.mv|fabs)))|length), rs_sd: (($P|map(.rs*.rs)|add/length)|sqrt), rs_exceed: ($P|map(select((.rs|fabs) >= ($o.rs|fabs)))|length), n_shift: ($P|length), mv_by_block: ([["a_oct20_nov17", "2026-10-01", "2026-11-18"], ["b_nov18_nov30", "2026-11-18", "2026-12-01"], ["c_dec01_dec26", "2026-12-01", "2026-12-27"]] | map(. as $b | ($G | map(select(.d >= $b[1] and .d < $b[2]))) as $H | ($H|map(.z)|add/length) as $mx | ($H|map(.mv)|add/length) as $mr | {blk: $b[0], n: ($H|length), b: ((($H|map((.z-$mx)*(.mv-$mr))|add) / ($H|map((.z-$mx)*(.z-$mx))|add))*1000|round/1000), mean_abs_mv: (($H|map(.mv|fabs)|add/length)*100|round/100)})), big_moves: ($G | map(select((.mv|fabs) >= 8)) | length)}' S/gz914.jsonl
```

### P19 forward check of the CLA-333 `W1` cell (points YES under LOW crews)
```
jq -s -c 'def cz: (map(.y - .m)|add/length) as $mu | (group_by(.g) | map((map(.y - .m - $mu)|add) | . * .) | add | sqrt) as $s | {n: length, g: (map(.g)|unique|length), hit: ((map(.y)|add/length)*1000|round/10), mid: ((map(.m)|add/length)*1000|round/10), d: ($mu*1000|round/10), se: ($s/length*1000|round/10)}; def bk: if .z >= 1 then "3_HIGH" elif -1 >= .z then "1_LOW" else "2_MID" end; map(select(.z != null and .nmin >= 10 and .m != null and .w != null and 5 >= .w and .mk == "points" and .side == "yes" and .m >= 0.75) | . + {blk: (if (.d == "2026-12-22" or .d == "2026-12-23" or .d == "2026-12-26") then "new" else "old" end)}) | {w1_75_90: (map(select(0.9 > .m)) | group_by(.blk) | map({blk: .[0].blk, cells: (group_by(bk) | map({b: .[0]|bk} + cz))})), w1_all75: (group_by(bk) | map({b: .[0]|bk} + cz)), d26: (map(select(.d == "2026-12-26")) | group_by(bk) | map({b: .[0]|bk} + cz))}' S/legs914.jsonl
```

### P20a production crew indices from the context snapshots
```
cat C/2026-12-0*.json C/2026-12-1*.json C/2026-12-2[0-6].json | jq -c '.date as $d | .games | to_entries[] | .value as $g | select($g.league == "NBA") | ($g.officials // {}) as $o | select($o.crew_index_asof_through_2025_26 != null) | {src: "prod", ev: ($g.espn_event_id | tostring), slate: $d, pace_z: $o.crew_index_asof_through_2025_26.pace_z, whistle_z: $o.crew_index_asof_through_2025_26.whistle_z, fta_z: $o.crew_index_asof_through_2025_26.fta_z}' > S/prod_idx_nba.jsonl
```

### P20b replay of the deployed NBA crew pace veto (`pace_z >= 1`) on December pregame crews
```
cat S/gz914.jsonl S/box_team_raw.jsonl S/prod_idx_nba.jsonl | jq -n -c 'def cell: {n: length, mean_rs: (if length > 0 then (map(.rs)|add/length*10|round/10) else null end), over10: (map(select(.rs > 10))|length), over15: (map(select(.rs > 15))|length), over20: (map(select(.rs > 20))|length), under15: (map(select(-15 > .rs))|length), poss: (if length > 0 then (map(.poss)|add/length*10|round/10) else null end)}; def cor(x; y): (map(x)|add/length) as $mx | (map(y)|add/length) as $my | ((map((x-$mx)*(y-$my))|add) / (((map((x-$mx)*(x-$mx))|add) * (map((y-$my)*(y-$my))|add))|sqrt)*1000|round/1000); reduce inputs as $r ({G:{}, B:{}, C:[]}; if ($r|has("key")) then (if $r.has_post then .G[$r.gid] = $r else . end) elif ($r|has("tm")) then .B[$r.gid] = $r elif $r.src == "prod" then .C += [$r] else . end) | . as $A | [$A.C[] | . as $c | ($A.G[$c.ev]) as $g | ($A.B[$c.ev]) as $b | select($g != null and $b != null and $c.pace_z != null and $g.ouc != null) | {ev: $c.ev, d: $g.d, pz: $c.pace_z, wz: $c.whistle_z, myz: $g.zw, rs: ($g.hs + $g.as - $g.ouc), w: $g.w, poss: ((($b.tm|map(.fga)|add) + 0.44*($b.tm|map(.fta)|add) + ($b.tm|map(.tov)|add) - ($b.tm|map(.orb)|add))/2*48/$g.mins)}] | {n: length, prod_rows: ($A.C|length), dmin: (map(.d)|min), dmax: (map(.d)|max), veto: (map(select(.pz >= 1)) | cell), kept: (map(select(1 > .pz)) | cell), r_pacez_poss: cor(.pz; .poss), r_pacez_rs: cor(.pz; .rs), r_prodwz_fouls: cor(.wz; .w), r_myz_fouls: (map(select(.myz != null)) | cor(.myz; .w)), r_prodwz_myz: (map(select(.myz != null)) | cor(.wz; .myz))}'
```

### P21 same-game clustering of leg misses by crew bucket (design effect = sum over games of squared residual sums over sum of m(1-m))
```
jq -s -c 'def bk: if .z >= 1 then "3_HIGH" elif -1 >= .z then "1_LOW" else "2_MID" end; map(select(.z != null and .nmin >= 10 and .m != null and .w != null and 5 >= .w and .m >= 0.85)) | {by_bucket: (group_by(bk) | map({b: .[0]|bk, n: length, g: (map(.g)|unique|length), deff: (((group_by(.g) | map((map(.y - .m)|add) | . * .) | add) / (map(.m * (1 - .m))|add))*100|round/100), deff_player: (((group_by(.g + .pl) | map((map(.y - .m)|add) | . * .) | add) / (map(.m * (1 - .m))|add))*100|round/100), legs_per_game: ((length / (map(.g)|unique|length))*10|round/10), game_all_hit_3plus_miss: (group_by(.g) | map(select((map(1 - .y)|add) >= 3)) | length)})), all: {n: length, deff: (((group_by(.g) | map((map(.y - .m)|add) | . * .) | add) / (map(.m * (1 - .m))|add))*100|round/100)}, abs_z_slope_gameresid: (group_by(.g) | map({az: (.[0].z|fabs), r2n: ((map(.y - .m)|add) | . * .), v: (map(.m*(1-.m))|add)}) | {ext: (map(select(.az >= 1)) | ((map(.r2n)|add)/(map(.v)|add)*100|round/100)), mid: (map(select(1 > .az)) | ((map(.r2n)|add)/(map(.v)|add)*100|round/100))})}' S/legs914.jsonl
```
`game_all_hit_3plus_miss` is misnamed: it counts games with three or more missed legs.

### P22 power calculator (games needed for t = 3 at a mechanism-sized effect; 113 leg games today)
```
jq -n -c 'def need($se; $eff; $g): ($g * ($se / ($eff / 3)) * ($se / ($eff / 3)) | round); {pts90_bound04: need(0.97; 0.4; 113), pts75_bound05: need(0.59; 0.5; 113), pooled90_bound03: need(0.45; 0.3; 113), no90_bound03: need(0.50; 0.3; 113), yes90_bound04: need(0.79; 0.4; 113), mde_t3: {pooled90: (3*0.45), pts90: (3*0.97), yes90: (3*0.79), no90: (3*0.50), pts75: (3*0.59)}, star_dp_90: (0.14 * 0.1754 / 7 * 100), star_dp_80: (0.14 * 0.2800 / 7 * 100), star_dp_90_hi: (0.23 * 0.1754 / 7 * 100), slip16: {base: (pow(0.97; 16)), plus: (pow(0.97; 11) * pow(0.975; 5))}, ticket6: {base: pow(0.93; 6), plus: (pow(0.93; 4) * pow(0.935; 2))}}'
```

## Desk-check (packaging fork, 2026-12-30 about 04:50 AM PT)

One extra program was run to test what the read-through raised:
```
jq -s -c 'def co(x; y): (map(x)|add/length) as $mx | (map(y)|add/length) as $my | (map((x-$mx)*(x-$mx))|add) as $sxx | (map((y-$my)*(y-$my))|add) as $syy | (map((x-$mx)*(y-$my))|add) as $sxy | {n: length, b: ($sxy/$sxx*1000|round/1000), se: ((((($syy - $sxy*$sxy/$sxx)/(length-2))/$sxx)|sqrt)*1000|round/1000)} | . + {t: (.b/.se*100|round/100)}; . as $all | ($all | map(select(.has_post and .nmin >= 10 and .zw != null and .ouc != null and .ouo != null) | . + {mv: (.ouc - .ouo)})) as $M | {post_no_close: ($all | map(select(.has_post and .ouc == null) | [.key, .d, .nmin])), mv_all: ($M | co(.zw; .mv)), mv_trim8: ($M | map(select((.mv|fabs) < 8)) | co(.zw; .mv)), mv_wins8: ($M | co(.zw; (if .mv > 8 then 8 elif -8 > .mv then -8 else .mv end))), mv_trim5: ($M | map(select((.mv|fabs) < 5)) | co(.zw; .mv)), pre_rows: ($all | map(select(.has_pre and .fa != null and .tip != null)) | {n: length, late: (map(select(.fa[0:16] >= .tip[0:16])) | length), within30: (map(select(.fa[0:10] == .tip[0:10] and ((.tip[11:13]|tonumber)*60 + (.tip[14:16]|tonumber) - (.fa[11:13]|tonumber)*60 - (.fa[14:16]|tonumber)) < 30)) | length)}), pre_nofa: ($all | map(select(.has_pre and (.fa == null or .tip == null))) | length)}' S/gz914.jsonl
```

Defects and cautions found:

1. **The open-to-close move slope rests on outliers.** All 403 games: +0.445 points per z (t 2.66). Dropping the 14
   games whose total moved 8 points or more: +0.162 (t 1.22, 389 games). Winsorised at 8 points: +0.334 (t 2.34).
   Moves under 5 points only: +0.113 (t 1.00, 351 games). ESPN's "open" can be days old (one Dec 25 game shows an
   18-point move), so read the move result as suggestive only.
2. **Two games lost their closing total.** `nba_hist.jsonl` carries two 2026-27 rows (both Oct 20: BOS at DET, PHI at
   NYK). P3 de-duplicates by game id and the history row comes first in the stream, so it shadows the ESPN row, which
   is the one holding scores and totals. Result: P8, P17 and P18 run on 403 games, not 405. Fix: drop `s == 2026`
   rows in P1, or put `ga_nba_raw.jsonl` first in the `cat`. Impact is two early-season games.
3. **Single-cluster t values are not statistics.** In P12 the Dec 26 cells (`d26_all`, `d26_hi`) hold one date, so
   the date-clustered SE is zero up to rounding and the printed t (around 1e14) is meaningless. `new_hi` holds three
   dates; its v3 t of -3.03 is three clusters and must not be read as passing a gate. The same applies to the two
   one-game `d26` cells in P19 (SE prints 0).
4. **Clustered SE collapses in cells near 100% hit.** P9a `yes96` MID and HIGH (40 of 40, 9 of 9) and P9b
   `threes_yes` HIGH (18 of 18) print SE 0.1 to 0.2; `rebounds_yes` LOW (67 of 68) prints +6.0 with SE 1.4. An exact
   binomial for one miss or fewer in 68 at the mid's 7.5% miss rate is about 0.03 one-sided, not a t of 4.
5. **P7 `new_block` is not purely unseen games.** It takes Nov 18 to 30 and everything from Dec 22, which includes
   the five Dec 25 games earlier passes already had. P13 and P19 use the stricter Dec 22, 23, 26 block.
6. **`pre` is "a pregame crew row exists", not "usable at the decision time".** No crew was fetched after tip, but 1
   of 89 was fetched inside the last 30 minutes before tip, which is after the tracker's decision row.
7. Legs on Dec 3 to 7 and Dec 21 (no pregame snapshot on disk) are scored on the post-game crew identity with as-of
   ratings. Ratings do not leak; the identity is public by about 6 AM PT on game day but was not captured here.
8. P16 team means are full-window means. This cannot bias a slope on a pre-game z, but it is not an as-of feature.
9. `tonumber?` inside the P2 object would silently drop a game with an unparseable line. P15 has no such dependence
   and returns the same 447 games, so none was dropped.

Nothing found changes the sign or size of a leg-level number.

## Traps

- **Sibling extracts vanish.** `R/CLA-148_scripts/ctx_off.jsonl` and `nba_2026.jsonl` were present at 04:31 AM PT and
  gone by 04:43 AM PT on 2026-12-30, with no delete from this session (the folder now holds only its README and
  `.py`). Rebuild from raw with the programs above; never depend on a sibling `.jsonl`. The files in this folder
  may go the same way.
- `grep` with a caret-hash heading pattern and a `sed` substitution inside a pipe were both refused. `python3 -c`
  was refused.
- `g781` NBA rows carry no Protected-series tickers (standard series only), so "protected floors" here means YES
  floors on the standard series. Earlier work found the two series share a mid.
- A snapshot with `asof` D already includes the games of date D. Score a slate with the latest snapshot dated
  strictly before it.
- The as-of z of 86 pregame crews equals the post-game crew z in 85; in one game the crew changed.
- Season-to-date centring matters: the raw index has a seasonal offset, so use `zw`/`pz`, never `cw` over an SD.
- A jq program must stay on one line, with no apostrophe, no hash character and no bare word that the runner reads
  as a command name.
