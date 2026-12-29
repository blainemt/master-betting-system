# CLA-501 scripts — cross-sport transfer of time to throw vs opponent pressure

Everything here was produced by inline `jq`, run from `/workspace/master-betting`. `python3` and `jq -f` are refused in the parallel runner, so each program has to be pasted inline; none of them contains an apostrophe. No SQLite database was opened. Every game is dated 2026-12-26 or earlier.

## Files

| File | Rows | What |
|---|---:|---|
| `nba_box501.jsonl` | 344 | One row per NBA 2026-27 game. `t[]` is the team box (fga, fta, orb, tov = totalTurnovers, stl, ast). `p[]` is the player box (min, pts, ast, to, stl, fga, fta) |
| `nba_feat501.jsonl` | 8,294 | `k = "T"`: team-game rows with the opponent's as-of forced-turnover rate `odtor`, `ostl`, own as-of `own_tor` and realised values. `k = "P"`: player-game rows with as-of `tovr`, `lpm`, `mpg` and realised values |
| `nba_legs501.jsonl` | 13,216 | First line holds the frozen z scale. Then one row per CLA-053 real graded Kalshi leg with `zh` (opponent heat z), `zs` (handler z) and `zd` (own-defence z). `{"miss":1}` rows are legs whose game has no summary |
| `nba_cells501.jsonl`, `nba_wf501.json` | | Report section 3.3 |
| `ncaab_ols501.json`, `ncaab_ctrl501.json`, `ncaab_wf501.json`, `ncaab_tails501.json` | | Report section 3.4 (input `CLA-061_scripts/feat.jsonl`) |
| `nhl_gt501.jsonl` | 600 | NHL games to Dec 22: per team giveaways (`gv`), D-zone giveaways (`gvd`), takeaways (`tk`), O-zone takeaways (`tko`), hits, goals (excluding shootout) |
| `nhl_tf501.jsonl` | 1,200 | Team-game rows: `pa` (forecheck applied), `ls` (looseness suffered), as-of `own_ls`, `own_pa`, `opp_pa`, `opp_ls`, `ng`, `ngo` |
| `nhl_legs501.jsonl` | 113,535 | CLA-150 production rung legs with `zl`, `zp`, `zq` (own `pa`) and `zo` (opp `ls`) |
| `nhl_cells501.jsonl`, `nhl_wf_sog501.json`, `nhl_wf_pts501.json`, `nhl_real501.json` | | Report section 3.5 |

## Programs (verbatim)

### NBA extract

```
cat data/raw/nba_v2/summary/*.json | jq -c '{g: .header.id, ts: .header.competitions[0].date, t: [.boxscore.teams[] | (.statistics | map({key: .name, value: .displayValue}) | from_entries) as $s | {a: .team.abbreviation, fga: ($s["fieldGoalsMade-fieldGoalsAttempted"] | split("-") | .[1] | tonumber), fta: ($s["freeThrowsMade-freeThrowsAttempted"] | split("-") | .[1] | tonumber), orb: ($s.offensiveRebounds | tonumber), tov: ($s.totalTurnovers | tonumber), stl: ($s.steals | tonumber), ast: ($s.assists | tonumber)}], p: [.boxscore.players[] | .team.abbreviation as $a | .statistics[0].athletes[] | select((.stats | length) > 10) | {t: $a, n: .athlete.displayName, min: ((.stats[0] | tonumber?) // 0), pts: (.stats[1] | tonumber), ast: (.stats[6] | tonumber), to: (.stats[7] | tonumber), stl: (.stats[8] | tonumber), fga: (.stats[2] | split("-") | .[1] | tonumber), fta: (.stats[4] | split("-") | .[1] | tonumber)}]}' > research/claude_architect/reports/CLA-501_scripts/nba_box501.jsonl
```

### NBA as-of features

```
jq -s -c 'sort_by(.ts) as $G | ($G | map(. as $x | [0,1] | map(. as $i | $x.t[$i] as $m | $x.t[1 - $i] as $o | {g: $x.g, ts: $x.ts, a: $m.a, opp: $o.a, poss: ($m.fga + 0.44 * $m.fta - $m.orb + $m.tov), tov: $m.tov, stl: $m.stl, oposs: ($o.fga + 0.44 * $o.fta - $o.orb + $o.tov), otov: $o.tov})) | add) as $T | ($T | group_by(.a) | map({key: .[0].a, value: .}) | from_entries) as $BT | ($G | map(. as $x | $x.p | map(. + {g: $x.g, ts: $x.ts, nk: (.n | ascii_downcase | gsub("[^a-z]"; "")), load: (.fga + 0.44 * .fta + .ast + .to)})) | add) as $P | ($P | group_by(.nk + "|" + .t) | map({key: (.[0].nk + "|" + .[0].t), value: .}) | from_entries) as $BP | ($T | map(. as $r | ($BT[$r.opp] | map(select(.ts < $r.ts))) as $q | ($BT[$r.a] | map(select(.ts < $r.ts))) as $s | {k: "T", g: $r.g, ts: $r.ts, a: $r.a, opp: $r.opp, ng_opp: ($q | length), odtor: (if ($q | length) > 0 then ($q | map(.otov) | add) / ($q | map(.oposs) | add) else null end), ostl: (if ($q | length) > 0 then ($q | map(.stl) | add) / ($q | map(.oposs) | add) else null end), own_tor: (if ($s | length) > 0 then ($s | map(.tov) | add) / ($s | map(.poss) | add) else null end), r_otov: $r.tov, r_poss: $r.poss})) as $TF | ($P | map(. as $r | ($BP[$r.nk + "|" + $r.t] | map(select(.ts < $r.ts and .min > 0))) as $q | {k: "P", g: $r.g, ts: $r.ts, nk: $r.nk, t: $r.t, ng: ($q | length), tovr: (if ($q | length) > 0 and (($q | map(.load) | add) > 0) then ($q | map(.to) | add) / ($q | map(.load) | add) else null end), lpm: (if ($q | length) > 0 then ($q | map(.load) | add) / ($q | map(.min) | add) else null end), mpg: (if ($q | length) > 0 then ($q | map(.min) | add) / ($q | length) else null end), r_to: $r.to, r_ast: $r.ast, r_pts: $r.pts, r_min: $r.min})) as $PF | ($TF + $PF)[]' research/claude_architect/reports/CLA-501_scripts/nba_box501.jsonl > research/claude_architect/reports/CLA-501_scripts/nba_feat501.jsonl
```

Note: `odtor` on a team row is the rate forced by that row's **opponent** (`opp`), measured over the opponent's earlier games. Own-defence z for a player = the `odtor` of the row keyed by game + the player's opponent.

### NBA leg join

```
cat research/claude_architect/reports/CLA-501_scripts/nba_feat501.jsonl research/claude_architect/reports/CLA-053_scripts/nba_panel_box.jsonl | jq -n -c '[inputs] as $all | ($all | map(select(.k == "T"))) as $T | ($all | map(select(.k == "P"))) as $P | ($all | map(select(.k == null))) as $L | ($T | map(select(.ts < "2026-12-03" and .ng_opp >= 5 and .odtor != null)) | map(.odtor)) as $a | (($a | add) / ($a | length)) as $ma | (($a | map((. - $ma) * (. - $ma)) | add) / ($a | length) | sqrt) as $sa | ($P | map(select(.ts < "2026-12-03" and .ng >= 5 and .mpg != null and .mpg >= 20 and .tovr != null)) | map(.tovr)) as $b | (($b | add) / ($b | length)) as $mb | (($b | map((. - $mb) * (. - $mb)) | add) / ($b | length) | sqrt) as $sb | (reduce $T[] as $r ({}; .[$r.g + "|" + $r.a] = $r)) as $TB | (reduce $P[] as $r ({}; .[$r.g + "|" + $r.nk] = $r)) as $PB | {scale: {ma: $ma, sa: $sa, na: ($a | length), mb: $mb, sb: $sb, nb: ($b | length)}}, ($L[] | . as $l | ($PB[$l.gid + "|" + ($l.player | ascii_downcase | gsub("[^a-z]"; ""))]) as $p | if $p == null then {miss: 1} else ($TB[$l.gid + "|" + $p.t]) as $t | ($TB[$l.gid + "|" + ($t.opp // "")]) as $u | {dt: $l.dt, g: $l.gid, mk: ($l.market | sub("player_"; "")), sd: $l.side, thr: $l.thr, ask: $l.ask, bid: $l.bid, cp: $l.cp, hit: $l.hit, tk: $l.ticker, t: $p.t, ng: $p.ng, mpg: $p.mpg, zh: (if $t.odtor != null and $t.ng_opp >= 5 then (($t.odtor - $ma) / $sa) else null end), zs: (if $p.tovr != null and $p.ng >= 5 then (($p.tovr - $mb) / $sb) else null end), zd: (if $u != null and $u.odtor != null and $u.ng_opp >= 5 then (($u.odtor - $ma) / $sa) else null end), r_to: $p.r_to, r_min: $p.r_min} end)' > research/claude_architect/reports/CLA-501_scripts/nba_legs501.jsonl
```

### NBA cells and walk-forward

- Cells: the `cell($nm; f)` helper in the report run. It computes hit minus mid with a game-clustered z, keeping rows with ask ≥ 0.80 and with both ask and bid present. The tags are:
  - `svh`: zh ≥ 0.5 and zs ≥ 0.5
  - `heat`: zh ≥ 1
  - `slop`: zs ≥ 1
  - `cool`: zh ≤ −1
  - `dpr`: zd ≥ 1
- Walk-forward: YES legs at 80c+ with both z present. The design is:
  - For each date with ≥ 200 earlier legs, shift = Σ(y − mid) / (n + 20) within the leg's cell on earlier dates.
  - p = clamp(mid + shift, 0.01, 0.99).
  - The paired Brier difference against the mid is clustered by `g`.

### NCAAB (one program each; all read `CLA-061_scripts/feat.jsonl`)

- Rows used: `day < 2026-12-27`, `F.g >= 5`, `D.g >= 5`.
- Features:
  - `tot2 = (F.tor - L.tor) + (D.dtor - L.tor) + (D.tor - L.tor) + (F.dtor - L.tor)`
  - `net = mD - mF`
  - `mres` and `tres` are the cover and total residuals against the DraftKings close.
- Slopes: a univariate OLS with a date-clustered sandwich. The controlled slopes use Frisch–Waugh (both sides residualised on the control).
- Walk-forward: the slope is refit on all games before each date (from the date with ≥ 150 earlier games), predicting `b * (x - mean_x)`; the MSE difference against a zero prediction is clustered by date.
- Tails: terciles of `tot2` frozen on November games, then scored on December.
- jq precedence trap met here: `(A | add) / (B | add) as $b | …` binds `as` first, so wrap the whole quotient in parentheses.

### NHL extract

```
cat research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json | jq -c '. as $g | {id: .id, d: .gameDate, ts: .startTimeUTC, h: .homeTeam.abbrev, a: .awayTeam.abbrev, hid: .homeTeam.id, aid: .awayTeam.id, tm: ([.homeTeam.id, .awayTeam.id] | map(. as $t | {t: $t, gv: ([$g.plays[] | select(.typeDescKey == "giveaway" and .details.eventOwnerTeamId == $t)] | length), gvd: ([$g.plays[] | select(.typeDescKey == "giveaway" and .details.eventOwnerTeamId == $t and .details.zoneCode == "D")] | length), tk: ([$g.plays[] | select(.typeDescKey == "takeaway" and .details.eventOwnerTeamId == $t)] | length), tko: ([$g.plays[] | select(.typeDescKey == "takeaway" and .details.eventOwnerTeamId == $t and .details.zoneCode == "O")] | length), hit: ([$g.plays[] | select(.typeDescKey == "hit" and .details.eventOwnerTeamId == $t)] | length), gl: ([$g.plays[] | select(.typeDescKey == "goal" and .details.eventOwnerTeamId == $t and .periodDescriptor.periodType != "SO")] | length)}))}' > research/claude_architect/reports/CLA-501_scripts/nhl_gt501.jsonl
```

### NHL as-of team features

```
jq -s -c 'sort_by(.d) | map(. as $g | [0, 1] | map(. as $i | $g.tm[$i] as $m | $g.tm[1 - $i] as $o | {id: $g.id, d: $g.d, hm: (if $i == 0 then 1 else 0 end), t: (if $i == 0 then $g.h else $g.a end), opp: (if $i == 0 then $g.a else $g.h end), pa: ($o.gvd + $m.tko), ls: ($m.gvd + $o.tko), gf: $m.gl, ga: $o.gl})) | add as $T | ($T | group_by(.t) | map({key: .[0].t, value: .}) | from_entries) as $B | $T | map(. as $r | ($B[$r.t] | map(select(.d < $r.d))) as $s | ($B[$r.opp] | map(select(.d < $r.d))) as $q | $r + {ng: ($s | length), ngo: ($q | length), own_ls: (if ($s | length) > 0 then ($s | map(.ls) | add / length) else null end), own_pa: (if ($s | length) > 0 then ($s | map(.pa) | add / length) else null end), opp_pa: (if ($q | length) > 0 then ($q | map(.pa) | add / length) else null end), opp_ls: (if ($q | length) > 0 then ($q | map(.ls) | add / length) else null end)}) | .[]' research/claude_architect/reports/CLA-501_scripts/nhl_gt501.jsonl > research/claude_architect/reports/CLA-501_scripts/nhl_tf501.jsonl
```

### NHL leg join (production rungs)

```
cat research/claude_architect/reports/CLA-501_scripts/nhl_tf501.jsonl research/claude_architect/reports/CLA-150_scripts/legs150.jsonl | jq -n -c '[inputs] as $all | ($all | map(select(.pa != null))) as $T | ($all | map(select(.st != null))) as $L | ($T | map(select(.d < "2026-12-03" and .ng >= 5 and .ngo >= 5))) as $S | def ms(f): ($S | map(f)) as $v | (($v | add) / ($v | length)) as $m | {m: $m, s: (($v | map((. - $m) * (. - $m)) | add) / ($v | length) | sqrt)}; ms(.own_ls) as $zl | ms(.opp_pa) as $zp | ms(.own_pa) as $zq | ms(.opp_ls) as $zo | (reduce $T[] as $r ({}; .[($r.id | tostring) + "|" + ($r.hm | tostring)] = $r)) as $TB | $L[] | . as $l | $TB[($l.id | tostring) + "|" + ($l.hm | tostring)] as $t | select($t != null and $t.ng >= 5 and $t.ngo >= 5) | {d: $l.d, g: $l.id, st: $l.st, k: $l.k, py: $l.py, y: $l.y, pos: $l.pos, t: $t.t, zl: (($t.own_ls - $zl.m) / $zl.s), zp: (($t.opp_pa - $zp.m) / $zp.s), zq: (($t.own_pa - $zq.m) / $zq.s), zo: (($t.opp_ls - $zo.m) / $zo.s)}' > research/claude_architect/reports/CLA-501_scripts/nhl_legs501.jsonl
```

### NHL walk-forward (fast form; the naive per-date rescan was stopped by its 400 s background time cap)

```
jq -s -c 'map(select(.k == 1 and .st != "sog" and .py >= 0.2 and .py < 0.99) | {g, d, y, py, a: true, e: (.zq >= 0.5 and .zo >= 0.5), l: (.zl >= 0.5 and .zp >= 0.5), v: ((.zl + .zp + .zq + .zo) >= 2)}) | group_by(.d) as $G | def cl(x): if x < 0.01 then 0.01 elif x > 0.99 then 0.99 else x end; def key($f; $b): $f + (if $b then "1" else "0" end); def sh($acc; $k): (($acc[$k] // [0, 0]) as $p | $p[0] / ($p[1] + 50)); (reduce $G[] as $day ({acc: {}, out: []}; .acc as $A | ($day[0].d) as $d | .out += (if $d >= "2026-11-15" then [$day[] | . as $x | {g, y, m0: .py, m1: cl(.py + sh($A; "a1")), m2: cl(.py + sh($A; key("e"; $x.e))), m3: cl(.py + sh($A; key("l"; $x.l))), m4: cl(.py + sh($A; key("v"; $x.v)))}] else [] end) | .acc = (reduce $day[] as $x (.acc; reduce ([key("a"; true), key("e"; $x.e), key("l"; $x.l), key("v"; $x.v)][]) as $k (.; .[$k] = [((.[$k] // [0, 0])[0] + $x.y - $x.py), ((.[$k] // [0, 0])[1] + 1)]))))) | .out as $R | ($R | length) as $n | def bri(f): ($R | map((.y - f) * (.y - f)) | add) / $n; def tt(f; g): ($R | group_by(.g) | map(map(((.y - f) * (.y - f)) - ((.y - g) * (.y - g))) | add)) as $gs | (($gs | add) / (($gs | map(. * .) | add) | sqrt)); {n: $n, games: ($R | map(.g) | unique | length), hit: (($R | map(.y) | add) / $n), pbar: (($R | map(.m0) | add) / $n), b0: bri(.m0), d1_vs_m0: (bri(.m1) - bri(.m0)), t1_vs_m0: tt(.m1; .m0), d2_edge_vs_m1: (bri(.m2) - bri(.m1)), t2: tt(.m2; .m1), d3_lvf_vs_m1: (bri(.m3) - bri(.m1)), t3: tt(.m3; .m1), d4_vol_vs_m1: (bri(.m4) - bri(.m1)), t4: tt(.m4; .m1)}' research/claude_architect/reports/CLA-501_scripts/nhl_legs501.jsonl
```

The shots-floor walk-forward (`nhl_wf_sog501.json`) used the slower per-date rescan form on k = 1–2, py 0.80–0.99 (2,754 legs). It finished in the foreground.

## Traps met

- NHL `legs150` rows carry the player's home flag `hm` but no team code. Join them on game id + `hm`.
- Real Kalshi NHL legs (`kl150`) already use league codes (LAK, NJD, SJS, TBL, UTA).
- NBA panel legs dated Dec 3–25 carry no `*PROT` tickers.
- NBA summaries cover 344 games, so 2,530 legs are unscored.
