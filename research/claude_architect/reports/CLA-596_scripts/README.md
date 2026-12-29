# CLA-596 scripts: QB scramble × man coverage, live and sharp-market integration

Written 2026-12-28 by Claude Architect worker 4. `python3` was refused in this runner, so every number tagged [M] in the report came from the single-line `jq` programs below, run with absolute paths. `cla596_scramble_live_gate.py` is a prototype that has **not been executed**.

`R/` = `/workspace/master-betting/research/claude_architect/reports/`. No SQLite file was opened. No game kicking off on or after 2026-12-27 08:00 UTC (midnight PT) is in any output; the latest kickoff in the panel is 2026-12-27T01:00Z (Dec 26, 5:00 PM PT).

## Inputs (read-only)

- `data/raw/grading/espn_nfl_*.json`: 89 ESPN NFL summaries, 2026 Weeks 7–16 (drives, play text, period, clock, wallclock, box score). 81 games remain after the holdout filter.
- `data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv`: 2026 nflverse game file (ESPN id → `game_id`, closing spread and total).
- `R/CLA-317_scripts/qr_legs.jsonl`: CLA-132 walk-forward QB rushing ladder rows (rungs 10–60, floors `fl`, NO ceilings `ce`; `y` is the NO hit for `ce`, the over for `rung`).
- `R/CLA-317_scripts/sctx.json`: expected starter, `sr8`, scramble bucket, realised twin scrambles `a_scr`, `ok` (expected = actual).
- `R/CLA-317_scripts/mctx.json`: defence man-rate z from decoded participation labels (`prev` = prior season, `asof` = season-to-date).
- `R/CLA-591_scripts/glx.jsonl`: Odds API sharp open/close per team-game 2021–2023 (ITT move `mv`, total move `tlmv`, Pinnacle move `mvp`, `ok`).

## Outputs

| File | Rows | Content |
|---|---:|---|
| `qb_live_2026.jsonl` | 199 | Per passer per game: box carries/yards, play-parsed carries/yards, scrambles (text "scrambles"), dropbacks, per-quarter yards/scrambles/dropbacks, rush timestamps, halftime and final margin, first-play and Q3 wallclocks |
| `g2026.jsonl` | 272 | 2026 nflverse games with ESPN id |
| `rung2026.jsonl` | 3,280 | 2026 QB rushing ladder rows (from `qr_legs`) |
| `qb_live_join.jsonl` | 199 | `qb_live_2026` + `game_id`, ladder (`lad` keyed by rung), `sr8`, `sbk`, prior-season man z `mz`, `ok_box` (play parse within 3 yd and 1 carry of box), `same_qb` (ladder QB = passer) |
| `live_states_h2.jsonl` | 570 | Halftime states: one per usable QB-game × rung still alive (1H yards < k); `pre` (pregame ladder), `sc` (scale 2), `sc15` (scale 1.5), `y` |
| `live_states_q3.jsonl` | 540 | End-of-Q3 states; `sc` = scale 4 |
| `mkt2023.jsonl` | 403 | 2023 team-games: sharp moves + scramble context + season-to-date man z of the opponent |
| `qr_mv.jsonl` | 10,834 | 2022–2023 QB rushing ladder rows joined to sharp moves |
| `cla596_scramble_live_gate.py` | — | Gate prototype (not run) |

## Programs (as run)

**P1 per-passer play extract** (second version; the first used ESPN `statYardage` and matched 109 vs 101 exact but the same 139 within 3 yards; the text parse is kept because it is reproducible from the play text)
```
cat /workspace/master-betting/data/raw/grading/espn_nfl_*.json | jq -c 'def sh: (split(" ") | map(select(. != "Jr." and . != "II" and . != "III" and . != "Sr." and . != "IV"))) as $t | ($t[0][0:1] + "." + ($t[1:]|join(" "))); def secs: (split(":") | (.[0]|tonumber)*60 + (.[1]|tonumber)); def yds: (if test("for no gain") then 0 else ((capture("for (?<y>-?[0-9]+) yard") // {y: null}).y | if . == null then null else tonumber end) end); .header.competitions[0] as $c | $c.date as $d | select($d < "2026-12-27T08:00Z") | ... (see session; fields listed above) ...' > R/CLA-596_scripts/qb_live_2026.jsonl
```
Rush plays: passer's short name (`F.Last`, suffixes dropped) at the start of the play text after any leading parenthesised tags, excluding `NO PLAY`, two-point tries, timeouts, and text containing ` pass `, ` sacked `, ` spiked `, punts, kicks, field goals and aborted snaps. Yards: first `for N yard(s)` in the text, `for no gain` = 0, else `statYardage`. Scramble: text contains `scrambles`. Dropbacks: text contains ` pass `, ` sacked `, `scrambles` or ` spiked`.

Validation (starters with 15+ attempts, n = 161): 101 exact, 139 within 3 yards of the box; carries exact in 94. The 22 failures are missed carries (plays absent from `drives.previous` or name variants such as `J.J. McCarthy`).

**P2 games** `grep '^2026_' …/nfl_games.csv | jq -R -c 'split(",") | {g: .[0], wk: (.[3]|tonumber), day: .[4], away: .[7], home: .[9], espn: .[20], spread: .[26], tot: .[29]}'`

**P3 join** `cat g2026.jsonl rung2026.jsonl sctx.json mctx.json qb_live_2026.jsonl | jq -c -n 'reduce inputs as $r ({G:{}, L:{}, C:{}, M:{}, R:[]}; …dispatch on espn / ty / ctx / prev / ru_t…) | … | $q + {g, wk, ntm, nopp, spread, tot, lad_nm, lad, ry8, sbk, sr8, eqn, ok, mz: $S.M["2026|" + opp].z, ok_box, same_qb}'` (join on ESPN id and home/away side, not team abbreviation, because ESPN uses WSH/LAR).

**P4 halftime states and the scaled-ladder estimator** (exact helper definitions)
```
def cl: if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end; def lg: (cl) as $p | ($p/(1-$p)) | log; def il: 1/(1+((0 - .)|exp)); def lp($lad; $x): if $x <= 0 then 1 else ([[0, 0.995]] + ([10,15,20,25,30,40,50,60] | map([., $lad[tostring]]))) as $pts | if $x >= 60 then (($pts[-2][1]|lg) as $a | ($pts[-1][1]|lg) as $b | ($b + ($b-$a)/10*($x-60)) | il) else ([range(0; ($pts|length)-1) as $i | select($pts[$i][0] <= $x and $pts[$i+1][0] > $x) | $pts[$i] as $u | $pts[$i+1] as $v | (($u[1]|lg) + (($v[1]|lg) - ($u[1]|lg)) * ($x - $u[0]) / ($v[0]-$u[0])) | il][0]) end end; select(.att >= 15 and .same_qb and .ok_box and .lad != null) | . as $q | ($q.q_ry[0] + $q.q_ry[1]) as $h | … | (15,20,25,30,40,50) as $k | select($h < $k) | {…, pre: $q.lad[$k|tostring], sc: lp($q.lad; ($k - $h) * 2), sc15: lp($q.lad; ($k - $h) * 1.5), y: (if $q.box_ry >= $k then 1 else 0 end)}
```
**P5 end-of-Q3** same with `$h = q_ry[0]+q_ry[1]+q_ry[2]` and scale 4.

**P6 clustered residuals** (cluster = QB-game)
```
def cse(f): (group_by(.g+.nm) | map({a: (map(.y - f)|add), n: length})) as $C | (($C|map(.a)|add)/($C|map(.n)|add)) as $m | {n: ($C|map(.n)|add), qbg: ($C|length), d_pp: ($m*1000|round/10), se_pp: ((($C|map((.a - $m*.n)*(.a - $m*.n))|add)|sqrt)/($C|map(.n)|add)*1000|round/10)};
```
Brier gain `pre − sc` uses the same cluster form on per-row squared-error differences.

**P7 exact tails** hypergeometric via `lgamma`: `def lc($n; $k): ($n+1|lgamma) - ($k+1|lgamma) - ($n-$k+1|lgamma);` summed from x to min(K, n).

**P8 market** `mkt2023.jsonl`: `glx` (2023 only) + `sctx` + `mctx.asof["2023|week|OPP"]`; correlations with `t = r·sqrt(n−2)/sqrt(1−r²)`.

**P9 moved-line ladder check** `qr_mv.jsonl`: rung residuals `y − p` by `|mv| ≥ 1`, clustered by team-game; walk-forward one-parameter logit offset fitted by 40-step bisection on the moved rows of one season and scored on the other.

## Traps found

- ESPN `drives.previous` misses some plays: 22 of 161 starter games are more than 3 yards off the box, and the dropped games average 19.1 rushing yards against 12.1 kept. The usable panel under-represents running quarterbacks, so live over-rates in it are biased low.
- ESPN team abbreviations differ from nflverse (WSH, LAR); join on the ESPN event id and home/away side.
- Text "scrambles" counts 0.81 of the CLA-132 twin expectation in this panel (2H: 0.72 vs 0.88 a game), so ESPN text undercounts scrambles; use ratios within the panel only.
- `mkt2023.jsonl` has rows with null `a_scr` or `mv`; filter before arithmetic (jq errors on null − number).
- 7 of 137 2026 ladder rows (5.1%) priced a quarterback who did not take the team's snaps (Brissett/Minshew, Huntley/Fagnano, Maye/DeVito, Smith/Klubnik, Penix/Dalton, Daniels/Mariota, Johnson/Slovis).
