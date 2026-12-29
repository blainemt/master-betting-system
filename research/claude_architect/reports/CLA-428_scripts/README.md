# CLA-428 scripts: failure-mode and post-mortem review, NHL shot-attempt-to-SOG conversion (catalog NHL-01)

Built 2026-12-27 (21:59–22:30 PT) by Claude Architect Worker 8. Read-only on `data/`, `research/loss_autopsy/` and
earlier `CLA-xxx_scripts/` folders. Report: `../cla-428_failure_mode_and_post_mortem_review_shot_attempt_to_sog_conv.md`.

**What ran.** `python3 -c` was refused in this runner, so every number came from a single-line jq program pasted inline.
The programs below are the ones that ran, re-typed with `R=research/claude_architect/reports` and `O=$R/CLA-428_scripts`
written out in full on the command line (shell variables are refused). No Python was written or executed.

**Holdout.** Outcomes come from games through 2026-12-26. `legs_all.jsonl` NHL rows end 2026-12-22; Dec 26 points legs
come from `CLA-340_scripts/legs340.jsonl`. No 2026-12-27 or later result was opened.

## Files

| File | Rows | What it is |
|---|---:|---|
| `pl_nhl.jsonl` | 1,829 | every placed NHL ticket-leg in `research/loss_autopsy/legs_all.jsonl` (Dec 1–22), slim fields |
| `pl_nhl_j.jsonl` | 1,829 | the same, joined on `event_id|player_id` to realized play-by-play shot events (`CLA-239_scripts/stage_a_games.jsonl`: `rs` SOG incl. goals, `rm` missed, `rbk` opponent-blocked, `rtb` teammate-blocked, `rg` goals, team and opponent SOG/goals) and to the as-of features `f` of `CLA-239_scripts/stage_b_asof.jsonl` (`ah`, `ld`, `cr`, `bh`, `mh`, `rb`); 1,633 player legs joined |
| `u_pts.jsonl` | 2,427 | two-sided points universe: every graded real `KXNHLPTS` leg of `CLA-340_scripts/legs340.jsonl` (15 dates, Dec 3–21 and Dec 26) with bid/ask/mid, result, `placed`/`copies`, realized shots and the as-of shot features |
| `r_pts_terc.json` | 1 | walk-forward tercile screen (cuts on Dec 3–10, test Dec 11–21, forward Dec 26) of `ld`, `cr`, `ah`, `rbi`, `bh` on points NO legs at mid ≥ 0.80, width < 5c |
| `dab_sog_j.jsonl` | 148 | `CLA-239_scripts/dabble_sog_replay.jsonl` (graded Dabble SOG legs, Oct 28–Dec 17) joined on `date|name` to realized shot events and as-of features; 148 of 148 joined, box SOG agrees on 148 |
| `pop_goal.jsonl` | 14,072 | skater-games (≥ 10 prior games) with as-of shrunk goals per game `gpg`, as-of shot features and realized goal flag; the price-free population check for goal legs |

## Programs

```
# 1. Placed NHL ticket-legs
grep '"nhl"' research/loss_autopsy/legs_all.jsonl | jq -c 'select(.sport == "nhl" and .date <= "2026-12-26") | {tag, tk: .combo, d: .date, sd: .slate_date, nl: .ticket_n_legs, nm: .ticket_n_missed, won: .ticket_won, pnl: .ticket_pnl, m: .ticker, ser: .market, s: .side, pl: .player, a: .ask, mp: .model_p, cu: .cal_use, r: .result, thr, act: .actual, toi: .minutes, gid: .event_id, pid: (.player_id | tostring), pt: .player_team, fin: .final, gma: .game_margin_abs, rc: .root_cause}' > O/pl_nhl.jsonl

# 2. Join to realized shot events and as-of features
cat R/CLA-239_scripts/stage_a_games.jsonl R/CLA-239_scripts/stage_b_asof.jsonl O/pl_nhl.jsonl | jq -n -c 'reduce inputs as $r ({A: {}, B: {}, L: []}; if ($r | has("P")) then reduce $r.P[] as $p (.; .A[$r.g + "|" + $p.id] = ($p + {tsog: ([$r.P[] | select(.t == $p.t) | .s] | add), tg: ([$r.P[] | select(.t == $p.t) | .g] | add), osog: ([$r.P[] | select(.t != $p.t) | .s] | add), og: ([$r.P[] | select(.t != $p.t) | .g] | add)})) elif ($r | has("f")) then .B[$r.g + "|" + $r.id] = {y: $r.y, c: $r.c, f: $r.f, pos: $r.pos, tg: $r.tg} elif ($r | has("tk")) then .L += [$r] else . end) | .A as $A | .B as $B | .L[] | (.gid + "|" + .pid) as $k | . + {ja: ($A[$k] != null), jb: ($B[$k] != null), rs: $A[$k].s, rm: $A[$k].m, rbk: $A[$k].b, rtb: $A[$k].tb, rg: $A[$k].g, tsog: $A[$k].tsog, tgl: $A[$k].tg, osog: $A[$k].osog, ogl: $A[$k].og, by: $B[$k].y, pos: $B[$k].pos, f: $B[$k].f}' > O/pl_nhl_j.jsonl

# 3. Two-sided points universe
cat R/CLA-239_scripts/stage_a_games.jsonl R/CLA-239_scripts/stage_b_asof.jsonl O/pl_nhl.jsonl R/CLA-340_scripts/legs340.jsonl | jq -n -c 'reduce inputs as $r ({A: {}, B: {}, P: {}, L: []}; if ($r | has("P")) then reduce $r.P[] as $p (.; .A[$r.g + "|" + $p.id] = $p) elif ($r | has("c")) then .B[$r.g + "|" + $r.id] = {f: $r.f, pos: $r.pos} elif ($r | has("tk")) then .P[$r.m + "|" + $r.s] = ((.P[$r.m + "|" + $r.s] // 0) + 1) elif ($r | has("ypts")) then .L += [$r] else . end) | .A as $A | .B as $B | .P as $P | .L[] | ((.gid|tostring) + "|" + (.p|tostring)) as $k | {d, k, gid: (.gid|tostring), pid: (.p|tostring), pl, sd, th, ask, bid, mid: (if .bid != null and .ask != null then (.ask + .bid)/2 else null end), cp, w, ypts, n, placed: ($P[.k + "|" + .sd] != null), copies: ($P[.k + "|" + .sd] // 0), ja: ($A[$k] != null), rs: $A[$k].s, ratt: (if $A[$k] then ($A[$k].s + $A[$k].m + $A[$k].b + $A[$k].tb) else null end), rg: $A[$k].g, pos: $B[$k].pos, ld: $B[$k].f.ld, ah: $B[$k].f.ah, cr: $B[$k].f.cr, rbi: $B[$k].f.rb, bh: $B[$k].f.bh, mh: $B[$k].f.mh}' > O/u_pts.jsonl

# 4. Dabble SOG legs joined to shot events (join on local game date + full name)
cat R/CLA-239_scripts/stage_a_games.jsonl R/CLA-239_scripts/stage_b_asof.jsonl R/CLA-239_scripts/dabble_sog_replay.jsonl | jq -n -c 'reduce inputs as $r ({A: {}, B: {}, L: []}; if ($r | has("P")) then reduce $r.P[] as $p (.; .A[$r.d + "|" + $p.nm] = ($p + {g0: $r.g})) elif ($r | has("c")) then .B[$r.g + "|" + $r.id] = $r.f else .L += [$r] end) | .A as $A | .B as $B | .L[] | $A[.d + "|" + .pl] as $a | (if $a then $B[$a.g0 + "|" + $a.id] else null end) as $f | . + {ja: ($a != null), rs: $a.s, rm: $a.m, rbk: $a.b, rtb: $a.tb, att: (if $a then $a.s + $a.m + $a.b + $a.tb else null end), pos: $a.pos, ah: $f.ah, ld: $f.ld, bh: $f.bh, mh: $f.mh, rbi: $f.rb}' > O/dab_sog_j.jsonl

# 5. Price-free goal population (as-of goals per game shrunk 10 games toward 0.10; rows need 10 prior games)
cat R/CLA-239_scripts/stage_a_games.jsonl R/CLA-239_scripts/stage_b_asof.jsonl | jq -n -c 'reduce inputs as $r ({G: [], B: {}}; if ($r | has("P")) then .G += [$r] else .B[$r.g + "|" + $r.id] = {f: $r.f, c: $r.c} end) | .B as $B | (.G | sort_by(.start, .g)) | reduce .[] as $gm ({S: {}, out: []}; reduce $gm.P[] as $p (.; ($B[$gm.g + "|" + $p.id]) as $b | (.S[$p.id] // {n: 0, gl: 0}) as $s | (if $b != null and $b.f != null and $s.n >= 10 then .out += [{d: $gm.d, g: $gm.g, id: $p.id, pos: $p.pos, n: $s.n, gpg: (($s.gl + 0.1 * 10) / ($s.n + 10)), ld: $b.f.ld, ah: $b.f.ah, cr: $b.f.cr, bh: $b.f.bh, rbi: $b.f.rb, y: (if $p.g >= 1 then 1 else 0 end), sog: $p.s}] else . end) | .S[$p.id] = {n: ($s.n + 1), gl: ($s.gl + $p.g)})) | .out[]' > O/pop_goal.jsonl
```

### Analysis passes (inputs in brackets)

```
# G1 goal NO legs by rung, band, position [pl_nhl_j]
jq -s -c 'map(select(.ser == "KXNHLGOAL" and .r != "void" and .a != null)) | group_by(.m + .s) | map(.[0] + {copies: length}) | {uniq: length, tl: (map(.copies)|add), thr: (group_by(.thr) | map({thr: .[0].thr, n: length, hit: (map(select(.r == "hit"))|length), ask: ((map(.a)|add)/length), brier_ask: ((map(pow((if .r == "hit" then 1 else 0 end) - .a; 2))|add)/length)})), pos: (map(select(.jb)) | group_by(.pos) | map({pos: .[0].pos, n: length, hr: ((map(select(.r == "hit"))|length)/length), ask: ((map(.a)|add)/length)}))}'

# G2 goal NO miss decomposition (unique legs, rung 1)
jq -s -c 'map(select(.ser == "KXNHLGOAL" and .r != "void" and .a != null and .thr == 1 and .ja and .f != null)) | group_by(.m + .s) | map(.[0] + {copies: length}) | map(. + {att: (.rs + .rm + .rbk + .rtb), ar: ((.rs + .rm + .rbk + .rtb) / .f.ah), sr: (.rs / .f.ld)}) | group_by(.r) | map({r: .[0].r, n: length, att: ((map(.att)|add)/length), ah: ((map(.f.ah)|add)/length), sog: ((map(.rs)|add)/length), ld: ((map(.f.ld)|add)/length), surge: (map(select(.ar >= 1.33))|length), sog0: (map(select(.rs == 0))|length)})'

# G3 SOG twin P(no goal) = exp(-ld * goals-per-SOG by position, games before Dec 8) against the ask; gap / ld / cr terciles
#    (program as run: see report appendix A, G3)

# P1 points NO universe walk-forward terciles [u_pts] -> r_pts_terc.json
jq -s -c 'map(select(.sd == "no" and .mid != null and .mid >= 0.8 and (.ask - .bid) < 0.05)) as $U | def st: {n: length, hr: ((map(.w)|add)/length), mid: ((map(.mid)|add)/length), gap: ((map(.w - .mid)|add)/length), se: ((map(.mid * (1 - .mid))|add|sqrt)/length), brier_mid: ((map(pow(.w - .mid;2))|add)/length)}; def terc($x): ($U | map(select(.d <= "2026-12-10")) | map(.[$x]) | sort) as $t | ($t | length) as $m | [$t[($m/3|floor)], $t[(2*$m/3|floor)]] as $c | {cuts: $c, test: [range(0;3) as $i | $U | map(select(.d >= "2026-12-11" and .d <= "2026-12-21")) | map(select((if $i == 0 then .[$x] < $c[0] elif $i == 1 then (.[$x] >= $c[0] and .[$x] < $c[1]) else .[$x] >= $c[1] end))) | st], fwd26: [range(0;3) as $i | $U | map(select(.d == "2026-12-26")) | map(select((if $i == 0 then .[$x] < $c[0] elif $i == 1 then (.[$x] >= $c[0] and .[$x] < $c[1]) else .[$x] >= $c[1] end))) | st]}; {all: ($U | st), placed: ($U | map(select(.placed)) | st), passed: ($U | map(select(.placed | not)) | st), ld: terc("ld"), cr: terc("cr"), ah: terc("ah"), rbi: terc("rbi"), bh: terc("bh")}'

# P2 points / assists NO miss decomposition (own goal, own SOG vs ld, team goals)
jq -s -c 'map(select((.ser == "KXNHLPTS" or .ser == "KXNHLAST") and .s == "no" and .r != "void" and .ja and .f != null)) | group_by(.m + .s) | map(.[0]) | map(. + {att: (.rs + .rm + .rbk + .rtb)}) | group_by(.ser + "|" + .r) | map({k: (.[0].ser + "|" + .[0].r), n: length, own_goal: (map(select(.rg >= 1))|length), sog: ((map(.rs)|add)/length), ld: ((map(.f.ld)|add)/length), att: ((map(.att)|add)/length), ah: ((map(.f.ah)|add)/length), surge: (map(select(.att / .f.ah >= 1.33))|length), tgl: ((map(.tgl)|add)/length), tsog: ((map(.tsog)|add)/length)})'

# T1 ticket attribution [pl_nhl_j]; T2 rule rescue (R1-R4); T3 clean-ticket expectation [legs_all]; D1-D3 Dabble; Q1 population
#    (programs as run: report appendix A)
```

## Check values

| Check | Value |
|---|---|
| `pl_nhl_j.jsonl` | 1,829 ticket-legs, 118 tickets, 1,633 joined to shot events and features |
| Goal NO, rung 1 | 172 unique legs (612 ticket-legs over all rungs), hit 90.7% vs ask 88.7% |
| Box/settlement check | play-by-play goals agree with the graded `result` on all goal NO rows but one leg (2 ticket-legs): Cole Reinhardt, Dec 21, settled "0" by Kalshi while play-by-play and `actual` show 1 goal |
| `u_pts.jsonl` | 2,427 legs, 349 placed, 1,510 NO legs at mid ≥ 0.80 and width < 5c |
| `dab_sog_j.jsonl` | 148 of 148 joined; box SOG = play-by-play SOG on all 148 |
| `pop_goal.jsonl` | 14,072 rows; train (before Dec 1) 8,485; test window (baseline P(no goal) 0.80–0.95) 3,239 |
