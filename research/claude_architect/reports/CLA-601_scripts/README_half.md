# CLA-601 halftime receiving extract (fork)

Written 2026-12-28 by the CLA-601 fork. jq only (Python refused in this runner). No SQLite file was opened. Every program below was run exactly as shown, one line each, from the repo root with absolute paths (`R` below stands for `/workspace/master-betting/research/claude_architect/reports`; write it out in full when running). Parse and id-join method reused from `CLA-134_scripts/README.md` (P1 receiver regex, P3 `w|tm|sn` key with first-initial fallback).

## Coverage

- Sources: `data/raw/grading/espn_nfl_*.json` (89 files) + `data/_guardian_backfill/2026-12-15/finals/nfl_summary/*.json` (14 files). ESPN `drives.previous[].plays[]`.
- Sealed holdout: games are kept only if the competition date minus 8 h (Pacific) is before 2026-12-27. The cat stream contains several Dec 27 files; the `select($d < "2026-12-27")` drops them.
- Result: 95 games, 190 team-games, dates 2026-10-22 to 2026-12-26 (ESPN weeks 7-16, regular season only). No duplicate events.

## Files

| File | Rows | Content |
|---|---:|---|
| `half_raw.jsonl` | 190 | per event-team: `ev, d, yr, w, st, tm, ht_wall, sc1_tm, sc1_opp, scf_tm, scf_opp, nopass` and `pls[]` per parsed receiver short name: `t1 r1 y1` (periods 1-2), `q1t q1r q1y` (period 1), `te re ye` (all periods incl. OT) |
| `half_all.jsonl` | 1,507 | flattened, joined to `CLA-134_scripts/pgt.jsonl` (nflverse weekly) on `w|tm|sn`; `t r y` = nflverse box when matched, else play text |
| `half.jsonl` | 1,487 | final: WR 717, TE 401, RB 369 with GSIS `pid`; fields `ev, d, w, g, tm, pid, nm, sn, pos, t1, r1, y1, q1t, q1r, q1y, t, r, y, te, re, ye, ht_wall, sc1_tm, sc1_opp, scf_tm, scf_opp, idsrc, src` |
| `half_legs.jsonl` | 7,645 | every 2026 row of `CLA-227_scripts/wf_legs.jsonl` plus `hf` (half fields, null when not covered); 3,073 legs joined in 93 games |
| `half_tables.jsonl` | 6 | halftime-state tables (below) |

## Validation (play text vs nflverse box, 1,464 matched player-games)

- Name match: 1,464 of 1,507 parsed receivers (97.1%) matched on `w|tm|sn`; 34 more (all ESPN week 16 Dec 25-26: CIN, IND, MIN, WAS) matched by a `tm|sn` fallback (`idsrc: "tm_sn"`) because the weekly file lacks those games; those 34 keep play-text totals (`src: "play_text"`) and `g: null` (no nflverse id derivable here, and no wf_legs rows exist for them). Remaining unmatched: mostly `T.Hunter` (JAX, ESPN name differs) and a few linemen/defenders.
- Exact equality: targets 1,406 / 1,464 (96.0%), receptions 1,421 (97.1%), yards 1,397 (95.4%). Totals: targets 5,602 play text vs 5,645 box, receptions 3,705 vs 3,742, yards 42,676 vs 43,337 (play text runs about 1% low: unnamed or penalty-typed plays).
- Leg join: 3,073 of 3,101 legs in covered games (99.1%); all 3,073 have `act.rec == hf.r`. Rung mapping checked: every joined leg's `y` equals the outcome recomputed from `hf` at `K[i]` (rec `[2,3,4,5,6,8,10]`, recy `[15,25,40,50,75,100,125]`), 3,073 of 3,073.

## Programs

P1 parse (writes `half_raw.jsonl`):
```
cat /workspace/master-betting/data/raw/grading/espn_nfl_*.json /workspace/master-betting/data/_guardian_backfill/2026-12-15/finals/nfl_summary/*.json | jq -c 'def fx: if . == "WSH" then "WAS" elif . == "LAR" then "LA" else . end; def c($a; f): ($a | map(select(f)) | length); (.header.competitions[0]) as $C | ($C.competitors | map({key: .team.id, value: {ab: (.team.abbreviation | fx), ha: .homeAway}}) | from_entries) as $T | (($C.date | sub("Z$"; ":00Z") | fromdateiso8601) - 28800 | strftime("%Y-%m-%d")) as $d | select($d < "2026-12-27") | .header.id as $ev | .header.week as $w | .header.season.type as $st | .header.season.year as $yr | [.drives.previous[]?.plays[]?] as $AP | ($AP | map(select(.period.number <= 2)) | last) as $hl | ($AP | map(select(.period.number <= 2)) | {h: (map(.homeScore // 0) | max), a: (map(.awayScore // 0) | max)}) as $s1 | ($AP | {h: (map(.homeScore // 0) | max), a: (map(.awayScore // 0) | max)}) as $sf | [$AP[] | select(.type.text == "Pass Reception" or .type.text == "Pass Incompletion" or .type.text == "Passing Touchdown" or .type.text == "Pass Interception Return") | select(.start.team.id != null) | ((.text // "") | gsub("^\\s+"; "")) as $x | {tm: $T[.start.team.id].ab, ha: $T[.start.team.id].ha, q: .period.number, cr: (if .type.text == "Pass Reception" or .type.text == "Passing Touchdown" then 1 else 0 end), yd: (.statYardage // 0), n: ($x | [capture("pass (incomplete )?(short |deep )?(left |middle |right )?(to|intended for) (?<n>[A-Z][A-Za-z]*\\.(St\\. )?[A-Za-z\\x27\\-]+)")?] | .[0].n)}] | group_by(.tm)[] | .[0].ha as $ha | {ev: $ev, d: $d, yr: $yr, w: $w, st: $st, tm: .[0].tm, ht_wall: $hl.wallclock, sc1_tm: (if $ha == "home" then $s1.h else $s1.a end), sc1_opp: (if $ha == "home" then $s1.a else $s1.h end), scf_tm: (if $ha == "home" then $sf.h else $sf.a end), scf_opp: (if $ha == "home" then $sf.a else $sf.h end), nopass: c(.; .n == null), pls: (map(select(.n != null)) | group_by(.n) | map({n: .[0].n, t1: c(.; .q <= 2), r1: c(.; .q <= 2 and .cr == 1), y1: (map(select(.q <= 2 and .cr == 1) | .yd) | add // 0), q1t: c(.; .q == 1), q1r: c(.; .q == 1 and .cr == 1), q1y: (map(select(.q == 1 and .cr == 1) | .yd) | add // 0), te: length, re: c(.; .cr == 1), ye: (map(select(.cr == 1) | .yd) | add // 0)}))}' > R/CLA-601_scripts/half_raw.jsonl
```

P2 id join (writes `half_all.jsonl`):
```
cat R/CLA-601_scripts/half_raw.jsonl R/CLA-134_scripts/pgt.jsonl | jq -c -s 'def nrm: (.[0:1] + "." + (split(".") | .[1:] | join("."))); (map(select(.pid != null and .s == 2026))) as $P | (reduce $P[] as $r ({}; .["\($r.w)|\($r.tm)|\($r.sn)"] = $r)) as $PX | (reduce $P[] as $r ({}; .["\($r.w)|\($r.tm)|\($r.sn | nrm)"] = $r)) as $PN | (reduce $P[] as $r ({}; .["\($r.w)|\($r.tm)"] = $r.g)) as $GW | map(select(.ev != null)) | .[] | . as $e | .pls[] | . as $p | ($PX["\($e.w)|\($e.tm)|\($p.n)"] // $PN["\($e.w)|\($e.tm)|\($p.n | nrm)"]) as $m | {ev: $e.ev, d: $e.d, w: $e.w, g: ($GW["\($e.w)|\($e.tm)"] // null), tm: $e.tm, pid: ($m.pid // null), nm: ($m.nm // $p.n), sn: $p.n, pos: ($m.pos // null), t1: $p.t1, r1: $p.r1, y1: $p.y1, q1t: $p.q1t, q1r: $p.q1r, q1y: $p.q1y, t: ($m.tgt // $p.te), r: ($m.rec // $p.re), y: ($m.recy // $p.ye), te: $p.te, re: $p.re, ye: $p.ye, box: ($m != null), ht_wall: $e.ht_wall, sc1_tm: $e.sc1_tm, sc1_opp: $e.sc1_opp, scf_tm: $e.scf_tm, scf_opp: $e.scf_opp}' > R/CLA-601_scripts/half_all.jsonl
```

P3 fallbacks and filter (writes `half.jsonl`):
```
cat R/CLA-601_scripts/half_all.jsonl R/CLA-134_scripts/pgt.jsonl R/CLA-227_scripts/stage_b_asof.jsonl | jq -c -s '(map(select(.kind != null and .s == 2026 and .g != null and .tm != null))) as $SB | (reduce $SB[] as $r ({}; .["\($r.w)|\($r.tm)"] = $r.g)) as $GS | (map(select(.sn != null and .pid != null and .s == 2026)) | sort_by(.w)) as $P | (reduce $P[] as $r ({}; .["\($r.tm)|\($r.sn)"] = {pid: $r.pid, nm: $r.nm, pos: $r.pos})) as $TS | map(select(.ev != null)) | .[] | (if .pid == null then ($TS["\(.tm)|\(.sn)"] // null) else null end) as $fb | (if .pid == null and $fb != null then . + {pid: $fb.pid, nm: $fb.nm, pos: $fb.pos, idsrc: "tm_sn"} else . + {idsrc: (if .box then "w_tm_sn" else null end)} end) | (if .g == null then . + {g: ($GS["\(.w)|\(.tm)"] // null)} else . end) | select(.pid != null and (.pos == "WR" or .pos == "TE" or .pos == "RB")) | . + {src: (if .box then "nflverse_box" else "play_text" end)} | del(.box)' > R/CLA-601_scripts/half.jsonl
```

P4 leg join (writes `half_legs.jsonl`):
```
cat R/CLA-601_scripts/half.jsonl R/CLA-227_scripts/wf_legs.jsonl | jq -c -n 'reduce inputs as $r ({H: {}, L: []}; if ($r | has("ev")) then (if $r.g != null then .H[$r.g + "|" + $r.pid] = $r else . end) elif ($r.s == 2026) then .L += [$r] else . end) | .H as $H | .L[] | . as $l | $H[$l.g + "|" + $l.pid] as $h | . + {hf: (if $h == null then null else ($h | {ev, d, tm, t1, r1, y1, q1t, q1r, q1y, t, r, y, src, ht_wall, sc1_tm, sc1_opp, scf_tm, scf_opp}) end)}' > R/CLA-601_scripts/half_legs.jsonl
```

P5 tables (writes `half_tables.jsonl`). YES state: `done` = first-half value already at or above the rung `K[i]`, `zero` = 0, `mid` = between. NO state: `hot` = first-half value at least half the rung, `cold` otherwise.
```
jq -s -c 'def K: if .mk == "rec" then [2,3,4,5,6,8,10] else [15,25,40,50,75,100,125] end; def r3: (. * 1000 | round / 1000); def st: {n: length, p: ((map(.p) | add) / length | r3), hit: ((map(.y) | add) / length | r3)}; map(select(.hf != null and (.c == "YES_floor_rec" or .c == "YES_floor_recy" or .c == "YES_star_rec" or .c == "YES_star_recy" or .c == "NO_tight_rec" or .c == "NO_tight_recy"))) | map(. as $l | (K)[.i] as $k | (if .mk == "rec" then .hf.r1 else .hf.y1 end) as $h | . + {k: $k, hs: (if (.c | startswith("NO")) then (if $h >= 0.5 * $k then "hot" else "cold" end) else (if $h >= $k then "done" elif $h == 0 then "zero" else "mid" end) end)}) | group_by(.c) | map(. as $G | {c: $G[0].c, all: ($G | st), hs: ($G | group_by(.hs) | map({(.[0].hs): st}) | add), deep: ($G | group_by(.f.deep) | map({("deep_" + (.[0].f.deep | tostring)): (st + {hs: (group_by(.hs) | map({(.[0].hs): st}) | add)})}) | add), part: ($G | group_by(.f.part) | map({("part_" + (.[0].f.part | tostring)): (st + {hs: (group_by(.hs) | map({(.[0].hs): st}) | add)})}) | add)}) | .[]' R/CLA-601_scripts/half_legs.jsonl > R/CLA-601_scripts/half_tables.jsonl
```

## Traps

- ESPN `competitions[0].date` is `YYYY-MM-DDTHH:MMZ` (no seconds); `fromdateiso8601` needs `sub("Z$"; ":00Z")` first.
- The grading folder already holds Dec 27 games (sealed); filter by date inside the program, never by file list.
- ESPN week numbers for Dec 25-26 games (CIN-IND, WAS-MIN) are week 16 while nflverse week-16 legs in `wf_legs` are BUF-DEN, GB-CHI, HOU-PHI, LA-SEA; the weekly file has no rows for the ESPN-only games, so they get `g: null`.
- The CLA-227 leg universe only contains player-games with at least one target (outcome-side selection inherited from `stage_b_asof`). A receiver blanked for the full game is missing, so `zero`-at-half YES hit rates here are biased upward and `cold` NO hit rates slightly downward. Treat the zero cells as upper bounds.
- `done` cells are 100% by construction (counts cannot fall); they measure how often a pregame leg is already cashed at the half, not a model property.
- `part` (bottom-tenth snap share) never co-occurs with YES floor/star legs in 2026 (0 legs).
