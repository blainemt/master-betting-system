# CLA-154 helper files

Built 2026-12-27 PT (session started 11:59 PM PT Dec 26) with single-line inline `jq`. Python and DuckDB are refused in the research runner, so no parquet file was read and `cla154_penalty_draw_shadow.py` was **not executed**. No database was opened, no production file was edited, no network call was made.

`R/` = `research/claude_architect/reports/`, `S/` = `R/CLA-154_scripts/`, `PBP/` = `research/nhl/cos050_cos051_2026-12-22/phys/pbp/`, `BOX/` = `research/nhl/cos050_cos051_2026-12-22/phys/box/`.

## Files

| File | Rows | Built from | Content |
|---|---:|---|---|
| `pen.jsonl` | 600 | `PBP/*.json` | One row per 2026-27 game (Sep 29 to Dec 22): `gid, d, h, a, hg, ag, np` (periods played), `pp_h/pp_a` (power-play seconds from `situationCode`), `ppo_h/ppo_a` (net power-play chances for each side), `raw_h/raw_a` (all penalties of 2+ minutes committed by each side), `R` (roster: id, side, position, `F. Surname`), `P` (every penalty: `t` seconds from puck drop, `sd` committing side, `ty` type code, `k` description key, `dur`, `cb` committed-by id, `db` drawn-by id, `u` chance units, `c` coincidental flag) |
| `box.jsonl` | 600 | `BOX/*.json` | Per game, skater rows: id, side, `toi` seconds, goals, assists, shots, PIM, power-play goals, position |
| `feat.jsonl` | 600 + 21,599 | `pen.jsonl`, `box.jsonl` | One chronological pass. Game rows (`k: "g"`) and skater-game rows (`k: "p"`), every feature from games before the row (fields below) |
| `legs154.jsonl` | 118,500 | `feat.jsonl`, `R/CLA-083_scripts/nhl_legs.jsonl` | The CLA-083 skater ladder legs (shots 1+ to 7+, points 1+ to 3+, goals 1+ and 2+; 9,875 skater-games, Nov 12 to Dec 22, blocks `b` 1 to 4) with the baseline `p0`, outcome `y`, `pp1` flag and the features `n, dr60, tk60, xo, xk, tn, on`, plus realised `rdr, rtk, rppo, rpko, pim` |
| `kl154.jsonl` | 2,136 | `R/CLA-060_scripts/ft_legs.jsonl`, `ft_results.jsonl`, `feat.jsonl`, `pts1.jsonl` | Graded real Kalshi NHL points legs (Dec 3 to Dec 21, 14 dates; 2,135 joined) with last pre-game ask, bid, production `cp`, win flag `w`, player id, game id, the features, realised penalty fields, `pp1` and the 1+ points baseline `p1` |
| `legs_prod154.jsonl` | 101,187 | `feat.jsonl`, `R/CLA-150_scripts/legs150.jsonl` | Production v3 rungs (`py` = production probability; shots 1+ to 6+, points 1+ to 3+; Oct 21 to Dec 21) for skaters with 10 earlier games and teams with 8, with `xo, xk, dr60, tk60`, realised `rppo` and block `b` (0 before Nov 5, 1 before Nov 20, 2 before Dec 5, 3 after). Joined on game id and player id (`id` and `p` in the source) |
| `res_prod.jsonl` | 20 | `legs_prod154.jsonl` | Walk-forward tercile results against production probabilities (report section 6.4): blocks 1 to 3, cuts and offsets (n + 200) from earlier blocks, plus the in-sample slope and realised-chance slope |
| `res_ladder.jsonl` | 36 | `legs154.jsonl` | Walk-forward tercile results, one line per ladder cell and feature (report section 6) |
| `res_kalshi.jsonl` | 26 | `kl154.jsonl` | Same for real legs (report section 7); the first two lines are the leg and date counts |
| `pts1.jsonl`, `legs_pts2.jsonl`, `sk_pts2.jsonl`, `g_rows.jsonl` | | `grep` subsets | Points 1+ rows and points 2+ rows of `legs154.jsonl`, points 2+ rows of `R/CLA-120_scripts/sk.jsonl` (carries `oxa`), game rows of `feat.jsonl`. Join helpers only |
| `cla154_penalty_draw_shadow.py` | | report section 12 | Prototype feature builder and shadow logger. **Not executed.** Run `--selftest` first |

### `feat.jsonl` fields

Game row: `gid, d, h, a, hg, ag, np, nh, na` (team games before this one), `lo` (running league chances per team-game; 3.0 until 40 team-games), `ldr, ltk` (running league penalties drawn and taken per 60 skater-minutes), `H`/`A` = `{dr, tk}` (chances drawn and conceded per game, each shrunk with 10 pseudo-games at `lo`), `xo_h = H.dr * A.tk / lo`, `xo_a = A.dr * H.tk / lo`, `xo = xo_h + xo_a`, and `R` (realised: `ppo_h, ppo_a, pp_h, pp_a`; never a feature).

Skater row: `gid, d, id, nm, pos, t, o` (team, opponent), `hm`, `n` (games before), `ptoi, pdr, ptk` (prior ice seconds, penalties drawn, penalties taken), `dr60 = (pdr + 12000 * ldr) / (ptoi + 12000) * 3600`, `tk60` likewise, `xo` (own team expected chances), `xk` (expected times short-handed = the opponent side's `xo`), `tn, on` (team and opponent games before), and `y` (realised: `dr, tk, toi, g, a, sog, pim, ppg, ppo, pko`).

### Chance units and the coincidental rule

`u` = 0 for fighting majors, misconducts, game misconducts and penalty shots; `duration / 2` for minors (a double minor is 2); 1 for bench minors, other majors and match penalties. Penalties are grouped by their second of game time. A group gives the home side `max(0, units by away - units by home)` chances and the away side the mirror. A penalty is flagged coincidental (`c = 1`) when both sides have units in its group; flagged penalties are left out of player draw and take counts.

Checks: 4,543 penalty events, 4,111 units, 604 coincidental units, 3,559 net chances (2.966 per team-game). Against the official `pp_opp_h` / `pp_opp_a` columns of `research/context/ref_history/nhl_games_refs_asof.csv` (419 games of 2026-27): exact on 806 of 838 team-games, within one on 835, mean difference +0.011. Correlation with power-play seconds 0.859 (raw penalty count: 0.681).

## Programs

### P1. `pen.jsonl` and `box.jsonl`

```
cat PBP/*.json | jq -c '.homeTeam.id as $hid | [.plays[] | select(.periodDescriptor.periodType != "SO")] as $pl | def tm: ((.periodDescriptor.number - 1) * 1200) + (.timeInPeriod | split(":") | (.[0]|tonumber) * 60 + (.[1]|tonumber)); (reduce range(0; ($pl|length) - 1) as $i ({pp_h:0, pp_a:0}; ($pl[$i].situationCode // "1551") as $c | (($pl[$i+1]|tm) - ($pl[$i]|tm)) as $dt | if $dt > 0 and $c[0:1] == "1" and $c[3:4] == "1" then (if ($c[2:3]|tonumber) > ($c[1:2]|tonumber) then .pp_h += $dt elif ($c[1:2]|tonumber) > ($c[2:3]|tonumber) then .pp_a += $dt else . end) else . end)) as $T | [$pl[] | select(.typeDescKey == "penalty") | . as $e | .details as $d | {t: ($e|tm), sd: (if $d.eventOwnerTeamId == $hid then "h" else "a" end), ty: $d.typeCode, k: $d.descKey, dur: ($d.duration // 0), cb: ($d.committedByPlayerId // null), db: ($d.drawnByPlayerId // null)} | .u = (if .k == "fighting" then 0 elif .ty == "MIN" then (.dur / 2) elif .ty == "BEN" then 1 elif .ty == "MAJ" or .ty == "MAT" then 1 else 0 end)] as $P | ($P | group_by(.t) | map((map(select(.sd == "h") | .u) | add // 0) as $uh | (map(select(.sd == "a") | .u) | add // 0) as $ua | {t: .[0].t, uh: $uh, ua: $ua, c: (if $uh > 0 and $ua > 0 then 1 else 0 end)})) as $G | ($G | reduce .[] as $g ({}; .[($g.t|tostring)] = $g)) as $GM | {gid: .id, d: .gameDate, h: .homeTeam.abbrev, a: .awayTeam.abbrev, hg: .homeTeam.score, ag: .awayTeam.score, np: ([$pl[].periodDescriptor.number] | max), pp_h: $T.pp_h, pp_a: $T.pp_a, ppo_h: ($G | map(if .ua > .uh then (.ua - .uh) else 0 end) | add // 0), ppo_a: ($G | map(if .uh > .ua then (.uh - .ua) else 0 end) | add // 0), raw_h: ($P | map(select(.sd == "h" and .dur >= 2)) | length), raw_a: ($P | map(select(.sd == "a" and .dur >= 2)) | length), R: (.rosterSpots | map({id: .playerId, s: (if .teamId == $hid then "h" else "a" end), pos: .positionCode, n: (.firstName.default[0:1] + ". " + .lastName.default)})), P: ($P | map(. + {c: ($GM[(.t|tostring)].c)}))}' > S/pen.jsonl

cat BOX/*.json | jq -c 'def ts: (split(":") | (.[0]|tonumber) * 60 + (.[1]|tonumber)); def rows($s): map({id: .playerId, s: $s, toi: (.toi | ts), g: .goals, a: .assists, sog: .sog, pim: .pim, ppg: .powerPlayGoals, pos: .position}); {gid: .id, src: "box", B: (((.playerByGameStats.homeTeam.forwards + .playerByGameStats.homeTeam.defense) | rows("h")) + ((.playerByGameStats.awayTeam.forwards + .playerByGameStats.awayTeam.defense) | rows("a")))}' > S/box.jsonl
```

### P2. `feat.jsonl` (one chronological pass; state is updated after the rows are emitted)

```
cat S/pen.jsonl S/box.jsonl | jq -s -c '(map(select(.src == "box")) | reduce .[] as $b ({}; .[($b.gid|tostring)] = $b.B)) as $BX | map(select(has("P"))) | sort_by([.d, .gid]) | foreach .[] as $g ({T: {}, PL: {}, LG: {tg: 0, ppo: 0, toi: 0, dr: 0, tk: 0}, emit: []}; . as $st | ($st.LG) as $L | (if $L.tg >= 40 then ($L.ppo / $L.tg) else 3.0 end) as $lo | (if $L.toi >= 2000000 then ($L.dr / $L.toi) else 0.000147 end) as $ldr | (if $L.toi >= 2000000 then ($L.tk / $L.toi) else 0.000155 end) as $ltk | def tf($t): ($st.T[$t] // {n: 0, dr: 0, tk: 0}) as $x | {n: $x.n, dr: (($x.dr + 10 * $lo) / ($x.n + 10)), tk: (($x.tk + 10 * $lo) / ($x.n + 10)), raw: $x}; tf($g.h) as $H | tf($g.a) as $A | ($H.dr * $A.tk / $lo) as $xoh | ($A.dr * $H.tk / $lo) as $xoa | ($g.R | reduce .[] as $r ({}; .[($r.id|tostring)] = $r)) as $RM | ($g.P | map(select(.u > 0 and .c == 0))) as $E | ($E | reduce .[] as $e ({}; if $e.db != null then .[($e.db|tostring)] = ((.[($e.db|tostring)] // 0) + 1) else . end)) as $DR | ($E | reduce .[] as $e ({}; if $e.cb != null then .[($e.cb|tostring)] = ((.[($e.cb|tostring)] // 0) + 1) else . end)) as $TK | (($BX[($g.gid|tostring)] // []) | map(select(.toi > 0))) as $B | ($B | map(. as $b | ($b.id|tostring) as $k | ($st.PL[$k] // {n: 0, toi: 0, dr: 0, tk: 0}) as $p | {k: "p", gid: $g.gid, d: $g.d, id: $b.id, nm: ($RM[$k].n // null), pos: $b.pos, t: (if $b.s == "h" then $g.h else $g.a end), o: (if $b.s == "h" then $g.a else $g.h end), hm: (if $b.s == "h" then 1 else 0 end), n: $p.n, ptoi: $p.toi, pdr: $p.dr, ptk: $p.tk, dr60: (($p.dr + 12000 * $ldr) / ($p.toi + 12000) * 3600), tk60: (($p.tk + 12000 * $ltk) / ($p.toi + 12000) * 3600), xo: (if $b.s == "h" then $xoh else $xoa end), xk: (if $b.s == "h" then $xoa else $xoh end), tn: (if $b.s == "h" then $H.n else $A.n end), on: (if $b.s == "h" then $A.n else $H.n end), y: {dr: ($DR[$k] // 0), tk: ($TK[$k] // 0), toi: $b.toi, g: $b.g, a: $b.a, sog: $b.sog, pim: $b.pim, ppg: $b.ppg, ppo: (if $b.s == "h" then $g.ppo_h else $g.ppo_a end), pko: (if $b.s == "h" then $g.ppo_a else $g.ppo_h end)}})) as $rows | .emit = ([{k: "g", gid: $g.gid, d: $g.d, h: $g.h, a: $g.a, hg: $g.hg, ag: $g.ag, np: $g.np, nh: $H.n, na: $A.n, lo: $lo, ldr: ($ldr * 3600), ltk: ($ltk * 3600), H: {dr: $H.dr, tk: $H.tk}, A: {dr: $A.dr, tk: $A.tk}, xo_h: $xoh, xo_a: $xoa, xo: ($xoh + $xoa), R: {ppo_h: $g.ppo_h, ppo_a: $g.ppo_a, pp_h: $g.pp_h, pp_a: $g.pp_a}}] + $rows) | .T[$g.h] = {n: ($H.raw.n + 1), dr: ($H.raw.dr + $g.ppo_h), tk: ($H.raw.tk + $g.ppo_a)} | .T[$g.a] = {n: ($A.raw.n + 1), dr: ($A.raw.dr + $g.ppo_a), tk: ($A.raw.tk + $g.ppo_h)} | .LG = {tg: ($L.tg + 2), ppo: ($L.ppo + $g.ppo_h + $g.ppo_a), toi: ($L.toi + ($B | map(.toi) | add // 0)), dr: ($L.dr + ($B | map($DR[(.id|tostring)] // 0) | add // 0)), tk: ($L.tk + ($B | map($TK[(.id|tostring)] // 0) | add // 0))} | .PL = (reduce $B[] as $b (.PL; ($b.id|tostring) as $k | (.[$k] // {n: 0, toi: 0, dr: 0, tk: 0}) as $p | .[$k] = {n: ($p.n + 1), toi: ($p.toi + $b.toi), dr: ($p.dr + ($DR[$k] // 0)), tk: ($p.tk + ($TK[$k] // 0))})); .emit[])' > S/feat.jsonl
```

### P3. `legs154.jsonl`

```
cat S/feat.jsonl R/CLA-083_scripts/nhl_legs.jsonl | jq -c -n 'def r4: (. * 10000 | round / 10000); [limit(22199; inputs)] as $F | ($F | map(select(.k == "p")) | reduce .[] as $p ({}; .[(($p.gid|tostring) + "|" + ($p.id|tostring))] = $p)) as $M | inputs | select(has("p0")) | $M[((.g|tostring) + "|" + (.id|tostring))] as $p | select($p != null) | {st, k, d: .sd, b, g, id, t, y, p0: (.p0 | r4), rg, pp1: .f.pp1, toi: (.toi | r4), n: $p.n, pos: $p.pos, dr60: ($p.dr60 | r4), tk60: ($p.tk60 | r4), xo: ($p.xo | r4), xk: ($p.xk | r4), tn: $p.tn, on: $p.on, rdr: $p.y.dr, rtk: $p.y.tk, rppo: $p.y.ppo, rpko: $p.y.pko, pim: $p.y.pim}' > S/legs154.jsonl
```

`22199` is the line count of `feat.jsonl`; change it if the file is rebuilt on more games.

### P4. `kl154.jsonl`

Key: team, tip date (first 10 characters of `tip`), lower-cased `initial. surname`. A leg wins when the settled result equals its side. Kept: last pre-game ask above zero and a result of yes or no.

```
grep "\"st\":\"pts\",\"k\":1," S/legs154.jsonl > S/pts1.jsonl
cat R/CLA-060_scripts/ft_results.jsonl R/CLA-060_scripts/ft_legs.jsonl S/feat.jsonl S/pts1.jsonl | jq -s -c 'def r4: (. * 10000 | round / 10000); (map(select(has("res"))) | reduce .[] as $r ({}; .[$r.k] = $r.res)) as $R | (map(select(has("ptoi") and .nm != null)) | reduce .[] as $p ({}; .[($p.t + "|" + $p.d + "|" + ($p.nm | ascii_downcase))] = $p)) as $P | (map(select(has("p0"))) | reduce .[] as $p ({}; .[(($p.g|tostring) + "|" + ($p.id|tostring))] = {pp1: $p.pp1, p1: $p.p0, toi: $p.toi})) as $L | .[] | select(has("lastpre") and .lastpre != null and ((.lastpre.ask // 0) > 0)) | . as $l | $R[$l.k] as $res | select($res == "yes" or $res == "no") | ($l.pl | split(" ")) as $w | (($w[0][0:1] + ". " + ($w[1:] | join(" "))) | ascii_downcase) as $nm | $P[($l.tm + "|" + $l.tip[0:10] + "|" + $nm)] as $p | {d: $l.tip[0:10], side: $l.sd, th: $l.th, pl: $l.pl, tm: $l.tm, ask: $l.lastpre.ask, bid: $l.lastpre.bid, cp: $l.lastpre.cp, w: (if $res == $l.sd then 1 else 0 end), j: ($p != null)} + (if $p == null then {} else ({g: $p.gid, id: $p.id, pos: $p.pos, n: $p.n, tn: $p.tn, on: $p.on, dr60: ($p.dr60 | r4), tk60: ($p.tk60 | r4), xo: ($p.xo | r4), xk: ($p.xk | r4), rdr: $p.y.dr, rtk: $p.y.tk, rppo: $p.y.ppo, rpko: $p.y.pko, pts: ($p.y.g + $p.y.a), rtoi: $p.y.toi} + ($L[(($p.gid|tostring) + "|" + ($p.id|tostring))] // {})) end)' > S/kl154.jsonl
```

Check: on the 2,080 joined NO legs the win flag agrees with box points below the rung on all 2,080.

## Shared helpers used by the test passes

```
def cs(f): length as $n | ((map(f) | add) / $n) as $m | (group_by(.d) | map((map(f) | add) - length * $m)) as $dd | ($dd | length) as $C | [$m, ((($dd | map(. * .) | add) * $C / ($C - 1)) | sqrt) / $n];
def dif($a; $b): (($a | map(.r) | add) / ($a | length)) as $ma | (($b | map(.r) | add) / ($b | length)) as $mb | ((($a | map({d, v: ((.r - $ma) / ($a | length))})) + ($b | map({d, v: (0 - ((.r - $mb) / ($b | length)))}))) | group_by(.d) | map(map(.v) | add)) as $S | ($S | length) as $C | [($ma - $mb), ((($S | map(. * .) | add) * $C / ($C - 1)) | sqrt)];
def slope(f; g): length as $n | ((map(f) | add) / $n) as $mx | ((map(g) | add) / $n) as $my | (map((f - $mx) * (f - $mx)) | add) as $sxx | ((map((f - $mx) * (g - $my)) | add) / $sxx) as $b | (group_by(.d) | map(map((f - $mx) * ((g - $my) - $b * (f - $mx))) | add)) as $S | ($S | length) as $C | [$b, ((($S | map(. * .) | add) * $C / ($C - 1)) | sqrt) / $sxx, $n];
```

`cs` = mean with a date-clustered standard error; `dif` = difference of two group means with a date-clustered error; `slope` = least-squares slope with a date-clustered sandwich error. The control for opponent defence residualises both sides on `oxa` first and then calls `slope`.

## Test passes (report section, input, method)

| Section | Input | Method |
|---|---|---|
| 4.1 | `feat.jsonl` game rows | Two rows per game, both teams with 8 earlier games (926 team-games). Correlation and slope of realised chances on `xo`; terciles and deciles of `xo` (in-sample cuts, descriptive); squared-error difference against the running league mean with `cs` |
| 4.2 | `feat.jsonl` skater rows | Skaters with 10 earlier games (14,072 rows). Quintiles of `dr60` and `tk60`; event probability `1 - exp(-rate * prior mean ice time)`; Brier against the same formula at the league rate, `cs` |
| 4.3 | `pen.jsonl`, `box.jsonl` | Odd and even games per team (32) and per skater with 300+ minutes (549); first half against second half of each schedule |
| 5.1 | `R/CLA-120_scripts/st3.jsonl` (`ppo_x`), `gf26.jsonl` (exact totals), `feat.jsonl` (`xo`) | Both teams with 10 earlier games. Design A: tercile cuts from earlier months of the same season (at least 150 games). Design B: cuts from the 150 most recent earlier games of the same season; tercile rates learned on earlier seasons, tested on 2024-25 to 2026-27 |
| 5.2 | `feat.jsonl` game rows | 463 games with 8 earlier games per team; margin = `hg - ag`; in-sample terciles (descriptive) |
| 6.1 | `legs154.jsonl` | Skater 10 earlier games, both teams 8. For blocks 2 to 4: tercile cuts and offsets from earlier blocks; offset = sum of `y - p0` over the training cell / (n + 200); Brier of `p0 + tercile offset` against `p0 + global offset` with `cs`; `dif` for top minus bottom |
| 6.2, 6.3 | `legs154.jsonl`, `legs_pts2.jsonl`, `sk_pts2.jsonl`, `g_rows.jsonl` | `slope` of `y - p0` on each feature; with and without the `oxa` control; by block |
| 7.1 | `kl154.jsonl` | Joined, bid above zero, ask minus bid under 5 cents, skater 10 games, teams 8. For each date with 150 earlier legs in the cell: cuts and offsets (n + 100) from earlier dates; residual `w - ask` |
| 7.2, 7.3 | `kl154.jsonl` | NO legs; flag = feature at or above the two-thirds cut of earlier dates; ask bands under 80, 80 to 90, 90 to 95, 95 and above; `dif` for the flag gap |
| 8 | `feat.jsonl`, `R/CLA-089_scripts/dabble_nhl_states.jsonl` | Joined on game id and letters-only lower-case `initial + surname` (437 of 445); anchored legs only for the walk-forward (80 earlier legs, offsets with n + 50) |
| 9 | `kl154.jsonl`, `legs154.jsonl` | Outcomes grouped by realised own-team chances, penalties drawn or taken by the player, and PIM. Realised fields are never used as features |
| 10 | `kl154.jsonl` | NO 2+ legs with width under 5 cents; all pairs inside a game, split by same team or opposing team; pair correlation = mean product of residuals / residual variance; repeated after removing the mean residual of each realised-chance bucket (0-1, 2-3, 4-5, 6+) |

## Traps met

- The running league mean of chances overstates the current rate because chances fall through the season (3.18 per team-game in October, 2.72 in December). Mean `xo` is 3.12 against 2.87 realised. Use ranks, rolling cuts or the index `xo / lo`, never a fixed cut carried across months.
- Tercile cuts taken from earlier months of a season put 64% of later games in the bottom bin for the same reason (design A). Design B fixes it.
- Inside `$K | map(...)` the input is the key string, so a cell must be bound to a variable (`... as $c`) before the map; the first design-B run stopped with "Cannot iterate over string".
- `drawnByPlayerId` is absent on bench minors and on 194 of 3,874 ordinary minors; committed-by is absent on bench minors. Team chances do not depend on either id.
- The tracker panel holds Kalshi NHL points markets only (NO 1+, 2+, 3+ and 62 YES 1+). There are no shots, goals or assists legs and no protected NHL tickers in it.
