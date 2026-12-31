# CLA-899 scripts: walk-forward validation, first-read target share (NFL-07), pass 4

Run on 2026-12-30 (03:27 to about 04:00 PT) as a Claude Architect parallel worker.

- **Every number was produced by inline `jq`.** `python3 -c` was refused ("requires approval"), so `first_read_pair_flags.py` and `test_first_read_pair_flags.py` are **unexecuted**. Run the tests before trusting the port.
- Paths: `R=/workspace/master-betting/research/claude_architect/reports`, `S=$R/CLA-899_scripts`. Programs below show `$S/` for brevity; when run, every path was written in full (the runner refuses `$VAR` in redirect targets and `cd` plus a redirect).
- Program bodies (the text between the single quotes) are copied as run.

## Seal rule (Dec 27+ holdout)

- ESPN grading files: only games with `.header.competitions[0].date < "2026-12-27T08:00Z"` are read (81 games; latest play wallclock 2026-12-27T04:04Z, which is Dec 26 PT).
- `data/raw/nfl_games.csv` (file modified 2026-12-30, so it holds later results): filtered on `gameday < "2026-12-27"` before anything is written.
- Weekly player rows for 2026 come only from `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` (written Dec 26 10:28). `data/raw/nfl_week_2026.csv` was not opened.
- `in_tg597.jsonl` carries 84 team-game rows dated Dec 27 or later (schedule rows). No program reads them: A1 only looks at team-games *before* a panel game, and the panel ends with four week-16 games played Dec 24–25.
- `f0_placed_rec.jsonl` drops any ticker matching `26DEC2[789]|26DEC3|27JAN`.

## Files

| File | Rows | What it is |
|---|---:|---|
| `in_jn597.jsonl` | 9,363 | Copy of `CLA-597_scripts/jn.jsonl`: WR/TE player-games 2022–26 with the CLA-081 walk-forward rung probabilities (floors `f80/f85/f90`, breakouts `b75/b100`, `c6`), `rk8`, `ts`, `itt`, `qbchg`, `qs8` |
| `in_tg597.jsonl` | 3,392 | Copy of `CLA-597_scripts/tg.jsonl`: team-games 2021–26 with starter `qb`, `itt`, `qbchg` (includes 130 postseason rows and the full 2026 schedule) |
| `in_plays593.jsonl` | 5,077 | Copy of `CLA-593_scripts/plays_pre27.jsonl`: classified ESPN pass plays, 81 pre-seal games |
| `wk.jsonl` | 28,274 | Slim weekly rows 2021–26, regular season: every row with a target, plus zero-target WR/TE rows |
| `snaps.jsonl` | 10,006 | ESPN scrimmage snaps (81 games) with down, distance and team snap index `si` |
| `g.jsonl` | 1,845 | nflverse games 2020 to 2026-12-26 with closing spread/total, scores, starter ids |
| `a1_pair.jsonl` | 9,363 | A1: the panel plus QB-specific pair fields |
| `a4_cells.jsonl` | 49 | A4: leg class × `grp` cells |
| `b0_targets.jsonl` | 4,886 | B0: ESPN targets joined to snap index and down (all matched) |
| `b1_espn.jsonl` | 567 | B1: 2026 panel rows with as-of ESPN situational shares (2+ prior ESPN team-games) |
| `c1_decomp.jsonl` | 50 | C1: new-QB × starter-change decomposition, by-season cells, mid-band NO cells |
| `c2_wf.jsonl` | 7 | C2: walk-forward offsets for `grp` NEWQB and FAV |
| `c4_riser.jsonl` | 28 | C4: cells by 8-game minus 16-game share |
| `d1_groups.jsonl` | 65 | D1: `g5` cells, period split, team-total bands, week-1 split, position/rank split |
| `e1_tails.json` | 1 | E1: tail-total and spread-tail rates, new-starter and QB-change games vs the rest |
| `f0_placed_rec.jsonl` | 347 | F0: pre-seal placed NFL receiving ticket-legs from `research/loss_autopsy/legs_all.jsonl` |
| `f1_placed_tagged.jsonl` | 173 | F1: unique placed legs tagged with `g5` and tilt |
| `g1_dose.jsonl` | 32 | G1: cells by games together, `c6y` by `g5`, 75+ probability bands |
| `g2_wf_newpair.jsonl` | 2 | G2: walk-forward offsets for `g5` NEWPAIR |
| `chk_a1_regonly.jsonl` | 9,363 | Packaging check: A1 re-run with postseason rows removed from the schedule window (see Desk check) |
| `tests/fixture_pair_rows.jsonl` | 19 | Two rows per (`grp`, `g5`) combination plus the 5 rows whose tilt is within 0.0001 of the 0.03 threshold, with expected labels |
| `first_read_pair_flags.py` | — | Unexecuted stdlib-only port of A1, the group labels and the shadow row |
| `test_first_read_pair_flags.py` | — | Unexecuted unittest file for the port |

## Glossary

**`a1_pair.jsonl` fields added by A1**

| Field | Meaning |
|---|---|
| `q` | Today's starting QB id for the player's team (`tg.qb`, the realised starter) |
| `nq` | Number of the team's previous 16 team-games in which the player has a weekly row for this team **and** the starter was `q` |
| `no` | Same, with a different starter |
| `ps` | Pair share: player targets ÷ team targets over the `nq` games (null if `nq` = 0) |
| `po` | Other-QB share over the `no` games (null if `no` = 0) |
| `t16` | Share over all `nq + no` games (null when the player has no row for this team in the window) |
| `tq`, `ttq` | The player's targets and the team's targets in the game being scored (outcome fields; never used as features) |

Inherited from `jn`: `g` (nflverse game id), `s`, `wk` (season × 100 + week), `tm`, `pid`, `nm`, `k` (WR/TE), `rk8` (strict tree rank), `ts` (8-game share, follows the player across teams), `f80/f85/f90` (`{mk, r, p, y}`: tightest rung rated at or above the floor), `b75`, `b100`, `c6` (`{p, y}`), `itt`, `qbchg`, `qs8`, `hasf`, `fvmax`, `npv`.

**Group `grp`** (threshold 0.03 on `ps − po`, strict inequality)

| Label | Rule |
|---|---|
| FAV | `nq ≥ 2` and `no ≥ 2` and `ps − po > 0.03` |
| UNF | `nq ≥ 2` and `no ≥ 2` and `po − ps > 0.03` |
| NEU | `nq ≥ 2` and `no ≥ 2`, otherwise |
| NEWQB | `nq = 0` (includes NEWTEAM rows) |
| SAME | `no < 2` and `nq ≥ 4` |
| THIN | everything else (`nq = 1`: 680 rows; `nq` 2–3 with `no < 2`: 318 rows) |

**Group `g5`**: NEWTEAM = `t16` null; NEWPAIR = `nq = 0` with `t16` present; KNOWN otherwise. Counts: KNOWN 8,531, NEWPAIR 654, NEWTEAM 178.

**Leg classes**: `f80/f85/f90` floors as carried; `b75` = YES 75+ yards with `p ≥ 0.30`; `b100` = YES 100+ yards with `p ≥ 0.15`; `n75` / `n100` = NO side of 75+ / 100+ with YES `p ≤ 0.10`; `m75` = NO side of 75+ with YES `p` in (0.10, 0.30); `c6y` = YES 6+ receptions with `p ≥ 0.30`. The programs write the bounds as `> 0.2999`, `> 0.1499`, `< 0.1001`; `p` has four decimals, so these equal the stated bounds.

**Cell statistics**: `gap` = hit rate − mean model probability, in points. `z` = Σ(y − p) ÷ √(Σ over season-weeks of (Σ(y − p))²), that is, clustered on `wk`.

## Programs

### Extract: `wk.jsonl` (second version, keeps zero-target WR/TE rows)
```
cat /workspace/master-betting/data/raw/nfl_week_2021.csv /workspace/master-betting/data/raw/nfl_week_2022.csv /workspace/master-betting/data/raw/nfl_week_2023.csv /workspace/master-betting/data/raw/nfl_week_2024.csv /workspace/master-betting/data/raw/nfl_week_2025.csv /workspace/master-betting/data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv | jq -R -c 'gsub("\"[^\"]*\"";"") | split(",") | select(.[8]=="REG" and .[45] != "targets") | {pid:.[0], nm:.[2], s:(.[6]|tonumber), w:(.[7]|tonumber), g:.[9], tm:.[10], k:.[3], t:(if .[45] == "" then 0 else (.[45]|tonumber) end), c:(if .[44] == "" then 0 else (.[44]|tonumber) end), y:(if .[46] == "" then 0 else (.[46]|tonumber) end)} | select(.t > 0 or .k == "WR" or .k == "TE")' > $S/wk.jsonl
```

### Extract: `snaps.jsonl`
```
cat /workspace/master-betting/data/raw/grading/espn_nfl_*.json | jq -c 'def fix: if . == "WSH" then "WAS" elif . == "LAR" then "LA" else . end; select(.header.competitions[0].date < "2026-12-27T08:00Z") | (.header.id) as $id | (.header.week) as $wk | [.drives.previous[]? | (.team.abbreviation | fix) as $tm | .plays[]? | select(.start.down != null and .start.down > 0 and ((.type.text // "") | test("Pass|Rush|Sack|Intercept|Fumble"))) | {tm: $tm, per: .period.number, clk: .clock.displayValue, wc: .wallclock, dn: .start.down, dist: .start.distance, yte: .start.yardsToEndzone, ty: .type.text}] | group_by(.tm) | .[] | to_entries | .[] | (.value + {id: $id, wk: $wk, si: .key})' > $S/snaps.jsonl
```
Check: 81 games, 10,006 snaps, latest wallclock 2026-12-27T04:04:03Z.

### Extract: `g.jsonl`
```
jq -R -c 'split(",") | select(.[2] == "REG" and .[4] < "2026-12-27" and .[0] != "game_id" and .[10] != "" and .[10] != "NA" and .[8] != "" and .[8] != "NA" and .[29] != "" and .[29] != "NA" and .[26] != "" and .[26] != "NA") | {g: .[0], s: (.[1]|tonumber), w: (.[3]|tonumber), d: .[4], at: .[7], asc: (.[8]|tonumber), ht: .[9], hsc: (.[10]|tonumber), sp: (.[26]|tonumber), tl: (.[29]|tonumber), aq: .[37], hq: .[38]} | select(.s > 2019)' /workspace/master-betting/data/raw/nfl_games.csv > $S/g.jsonl
```
Check: 1,845 games, latest `d` 2026-12-26, no blank starter ids.

### A1. Pair join (`a1_pair.jsonl`)
```
jq -n -c '[inputs] as $A | ($A | map(select(has("qb")))) as $TG | ($A | map(select(has("c")))) as $WK | ($A | map(select(has("rk8")))) as $JN | (reduce $WK[] as $r ({}; .[$r.g + "|" + $r.tm] += $r.t)) as $TT | (reduce $WK[] as $r ({}; .[$r.pid + "|" + $r.g + "|" + $r.tm] = $r.t)) as $PT | ($TG | group_by(.tm) | map({key: .[0].tm, value: sort_by(.d)}) | from_entries) as $TS | $JN[] | . as $j | ($TS[$j.tm] // []) as $sch | ($sch | map(.g) | index($j.g)) as $ix | select($ix != null) | ($sch[$ix].qb) as $q | ($sch[([0, ($ix - 16)] | max):$ix]) as $prev | ($prev | map(. as $h | ($PT[$j.pid + "|" + $h.g + "|" + $j.tm]) as $t | select($t != null) | {same: ($h.qb == $q), t: $t, tt: $TT[$h.g + "|" + $j.tm]})) as $H | ($H | map(select(.same))) as $S | ($H | map(select(.same | not))) as $O | $j + {q: $q, nq: ($S | length), no: ($O | length), ps: (if ($S | length) > 0 then (($S | map(.t) | add) / ($S | map(.tt) | add)) else null end), po: (if ($O | length) > 0 then (($O | map(.t) | add) / ($O | map(.tt) | add)) else null end), t16: (if ($H | length) > 0 then (($H | map(.t) | add) / ($H | map(.tt) | add)) else null end), tq: $PT[$j.pid + "|" + $j.g + "|" + $j.tm], ttq: $TT[$j.g + "|" + $j.tm]}' $S/in_tg597.jsonl $S/wk.jsonl $S/in_jn597.jsonl > $S/a1_pair.jsonl
```
The three inputs are told apart by a field only one has: `qb` (team-games), `c` (weekly rows), `rk8` (panel).

Diagnostics run on the output:
```
jq -s -c 'def corr(f; g): (map(select((f) != null and (g) != null))) as $R | ($R | length) as $n | (($R | map(f) | add) / $n) as $mx | (($R | map(g) | add) / $n) as $my | (($R | map(((f) - $mx) * ((g) - $my)) | add) / ((($R | map(((f) - $mx) * ((f) - $mx)) | add) * ($R | map(((g) - $my) * ((g) - $my)) | add)) | sqrt)) as $r | {n: $n, r: (($r * 1000 | round) / 1000)}; {n: length, tq_null: (map(select(.tq == null)) | length), by_s: (group_by(.s) | map([.[0].s, length])), cls: (map(if .nq == 0 then "NEWQB" elif (.nq > 1 and .no > 1) then "MIXED" elif (.no < 2 and .nq > 3) then "SAME" else "THIN" end) | group_by(.) | map([.[0], length])), r_ts_t16: corr(.ts; .t16), r_ts_ps: corr(.ts; .ps), qs8: (group_by(.qs8) | map([.[0].qs8, length])), maxwk: (map(.wk) | max)}' $S/a1_pair.jsonl
```
Result: 9,363 rows, 0 null `tq`; MIXED 3,432, NEWQB 832, SAME 4,101, THIN 998.

### B0. Target-to-snap join (`b0_targets.jsonl`)
```
jq -n -c '[inputs] as $A | ($A | map(select(has("si")))) as $SN | ($A | map(select(has("cls") and .r != null))) as $PL | (reduce $SN[] as $s ({}; .[$s.id + "|" + $s.tm + "|" + ($s.wc // "") + "|" + $s.clk] = $s)) as $SX | $PL[] | . as $p | ($SX[$p.id + "|" + $p.tm + "|" + ($p.wc // "") + "|" + $p.clk]) as $s | {id: $p.id, wk: $p.wk, tm: $p.tm, r: $p.r, per: $p.per, dep: $p.dep, m: ($s != null), si: ($s.si // null), dn: ($s.dn // null), dist: ($s.dist // null)}' $S/snaps.jsonl $S/in_plays593.jsonl > $S/b0_targets.jsonl
```
Check: 4,886 targets, all matched; 1,153 on the first 15 team snaps; 1,083 in the first quarter.

### B1. ESPN as-of situational twins (`b1_espn.jsonl`)
```
jq -n -c '[inputs] as $A | ($A | map(select(has("m")))) as $T | ($A | map(select(has("rk8") and .s == 2026))) as $JN | def sn: (split(" ")) as $p | ($p[0][0:1] + "." + ($p[1:] | map(select(. != "Jr." and . != "Jr" and . != "Sr." and . != "Sr" and . != "II" and . != "III" and . != "IV" and . != "V")) | join(""))); ($T | group_by(.tm) | map({key: .[0].tm, value: .}) | from_entries) as $BT | $JN[] | . as $j | ($j.wk % 100) as $w | ($j.nm | sn) as $r | (($BT[$j.tm] // []) | map(select(.wk < $w))) as $P | ($P | map(.id) | unique | length) as $ng | select($ng > 1) | def sh(c): ($P | map(select(c)) | length) as $d | if $d > 0 then (($P | map(select(c and .r == $r)) | length) / $d) else null end; $j + {ng: $ng, etn: ($P | length), e_all: sh(true), e_scr: sh(.si < 15), e_ed: sh(.dn < 3), e_3d: sh(.dn > 2), e_q1: sh(.per == 1), e_deep: sh(.dep == "deep"), nscr: ($P | map(select(.si < 15)) | length)}' $S/b0_targets.jsonl $S/a1_pair.jsonl > $S/b1_espn.jsonl
```
Fields: `ng` prior ESPN team-games, `etn` prior team targets, `e_all` all-target share, `e_scr` share of targets on the first 15 team snaps, `e_ed` first/second down, `e_3d` third/fourth down, `e_q1` first quarter, `e_deep` deep targets, `nscr` scripted-window team targets. Denominators are team totals over all prior ESPN games, including any the player missed.

### A3. Fidelity: pair share beyond 8-game share
```
jq -s -c 'def mean: add / length; def r4: (. * 10000 | round) / 10000; def cr($a; $b): ($a | mean) as $ma | ($b | mean) as $mb | ([range(0; ($a | length))] | map(($a[.] - $ma) * ($b[.] - $mb)) | add) as $sab | ([range(0; ($a | length))] | map(($a[.] - $ma) * ($a[.] - $ma)) | add) as $saa | ([range(0; ($b | length))] | map(($b[.] - $mb) * ($b[.] - $mb)) | add) as $sbb | ($sab / (($saa * $sbb) | sqrt)); def fid(x2): (map(select(.ts != null and (x2) != null and .ttq > 0))) as $R | ($R | length) as $n | ($R | map(.tq / .ttq)) as $y | ($R | map(.ts)) as $x1 | ($R | map(x2)) as $x2 | cr($y; $x1) as $r1 | cr($y; $x2) as $r2 | cr($x1; $x2) as $r12 | (($r2 - $r1 * $r12) / (((1 - $r1 * $r1) * (1 - $r12 * $r12)) | sqrt)) as $pr | {n: $n, r_y_ts: ($r1 | r4), r_y_x: ($r2 | r4), r_ts_x: ($r12 | r4), R2_ts: ($r1 * $r1 | r4), dR2: (((($r1 * $r1 + $r2 * $r2 - 2 * $r1 * $r2 * $r12) / (1 - $r12 * $r12)) - $r1 * $r1) | r4), t_x: (($pr * ((($n - 3) / (1 - $pr * $pr)) | sqrt)) | r4)}; (map(select(.nq > 1 and .no > 1))) as $M | {mixed_ps: ($M | fid(.ps)), mixed_d: ($M | fid(.ps - .po)), mixed_po: ($M | fid(.po)), mixed_t16: ($M | fid(.t16)), all_nq2_ps: (map(select(.nq > 1)) | fid(.ps)), recent_qs8_1to4: (map(select(.nq > 1 and .qs8 > 0 and .qs8 < 5)) | fid(.ps)), returning_qbchg: (map(select(.nq > 1 and .qbchg == 1)) | fid(.ps)), mixed_by_s: ($M | group_by(.s) | map({s: .[0].s} + fid(.ps - .po)))}' $S/a1_pair.jsonl
```
Outcome is today's realised share `tq / ttq`. `dR2` is the gain in R² from adding the twin to `ts`; `t_x` is the ordinary (unclustered) t on the twin.

### A4. Leg cells by `grp` (`a4_cells.jsonl`)
```
jq -s -c 'def r3: (. * 1000 | round) / 1000; def grp: if (.nq > 1 and .no > 1) then (if (.ps - .po) > 0.03 then "FAV" elif (.po - .ps) > 0.03 then "UNF" else "NEU" end) elif .nq == 0 then "NEWQB" elif (.no < 2 and .nq > 3) then "SAME" else "THIN" end; def cell: (length) as $n | (map(.y) | add) as $h | (map(.p) | add) as $sp | (group_by(.wk) | map(map(.y - .p) | add) | map(. * .) | add | sqrt) as $se | {n: $n, hit: ((100 * $h / $n) | r3), p: ((100 * $sp / $n) | r3), gap: ((100 * ($h - $sp) / $n) | r3), z: ((($h - $sp) / $se) | r3), brier: (((map((.p - .y) * (.p - .y)) | add) / $n) | r3)}; def legs($c): if $c == "f80" then (.f80 | select(. != null) | {p: .p, y: .y}) elif $c == "f85" then (.f85 | select(. != null) | {p: .p, y: .y}) elif $c == "f90" then (.f90 | select(. != null) | {p: .p, y: .y}) elif $c == "b75" then (.b75 | select(. != null and .p > 0.2999) | {p: .p, y: .y}) elif $c == "b100" then (.b100 | select(. != null and .p > 0.1499) | {p: .p, y: .y}) elif $c == "n75" then (.b75 | select(. != null and .p < 0.1001) | {p: (1 - .p), y: (1 - .y)}) else (.b100 | select(. != null and .p < 0.1001) | {p: (1 - .p), y: (1 - .y)}) end; . as $R | ("f80","f85","f90","b75","b100","n75","n100") as $c | ($R | map(. as $r | ($r | legs($c)) as $l | $l + {wk: $r.wk, g: ($r | grp)})) as $L | ($L | group_by(.g) | map({c: $c, g: .[0].g} + cell)) + [({c: $c, g: "ALL"} + ($L | cell))] | .[]' $S/a1_pair.jsonl > $S/a4_cells.jsonl
```

### C1. Decomposition (`c1_decomp.jsonl`)
```
jq -s -c 'def r3: (. * 1000 | round) / 1000; def grp: if (.nq > 1 and .no > 1) then (if (.ps - .po) > 0.03 then "FAV" elif (.po - .ps) > 0.03 then "UNF" else "NEU" end) elif .nq == 0 then "NEWQB" elif (.no < 2 and .nq > 3) then "SAME" else "THIN" end; def g2: if .nq == 0 then (if .qbchg == 1 then "NEW_CHG" else "NEW_NOCHG" end) elif .qbchg == 1 then "CHG_KNOWN" else "REST" end; def cell: (length) as $n | (map(.y) | add) as $h | (map(.p) | add) as $sp | (group_by(.wk) | map(map(.y - .p) | add) | map(. * .) | add | sqrt) as $se | {n: $n, hit: ((100 * $h / $n) | r3), p: ((100 * $sp / $n) | r3), gap: ((100 * ($h - $sp) / $n) | r3), z: ((($h - $sp) / $se) | r3)}; def legs($c): if $c == "f80" then (.f80 | select(. != null) | {p: .p, y: .y}) elif $c == "f85" then (.f85 | select(. != null) | {p: .p, y: .y}) elif $c == "f90" then (.f90 | select(. != null) | {p: .p, y: .y}) elif $c == "b75" then (.b75 | select(. != null and .p > 0.2999) | {p: .p, y: .y}) elif $c == "b100" then (.b100 | select(. != null and .p > 0.1499) | {p: .p, y: .y}) else (.b75 | select(. != null and .p > 0.1001 and .p < 0.2999) | {p: (1 - .p), y: (1 - .y)}) end; . as $R | {decomp: [("f80","f85","f90","b75","b100","m75") as $c | ($R | map(. as $r | ($r | legs($c)) as $l | $l + {wk: $r.wk, g: ($r | g2)}) | group_by(.g) | map({c: $c, g: .[0].g} + cell)) | .[]], by_season: [("b75","b100") as $c | ("NEWQB","FAV") as $G | ($R | map(select(grp == $G)) | map(. as $r | ($r | legs($c)) as $l | $l + {wk: $r.wk, s: $r.s}) | group_by(.s) | map({c: $c, g: $G, s: .[0].s} + cell)) | .[]], m75: [($R | map(. as $r | ($r | legs("m75")) as $l | $l + {wk: $r.wk, g: ($r | grp)}) | group_by(.g) | map({c: "m75", g: .[0].g} + cell)) | .[]]} | (.decomp[], .by_season[], .m75[])' $S/a1_pair.jsonl > $S/c1_decomp.jsonl
```
Note: `g2` uses `nq == 0`, so NEW_CHG and NEW_NOCHG include NEWTEAM rows. The `g5` split in D1 separates them.

### C2. Walk-forward offsets, `grp` groups (`c2_wf.jsonl`)
```
jq -s -c 'def r4: (. * 10000 | round) / 10000; def grp: if (.nq > 1 and .no > 1) then (if (.ps - .po) > 0.03 then "FAV" elif (.po - .ps) > 0.03 then "UNF" else "NEU" end) elif .nq == 0 then "NEWQB" elif (.no < 2 and .nq > 3) then "SAME" else "THIN" end; def legs($c): if $c == "f80" then (.f80 | select(. != null) | {p: .p, y: .y}) elif $c == "f85" then (.f85 | select(. != null) | {p: .p, y: .y}) elif $c == "f90" then (.f90 | select(. != null) | {p: .p, y: .y}) elif $c == "b75" then (.b75 | select(. != null and .p > 0.2999) | {p: .p, y: .y}) else (.b100 | select(. != null and .p > 0.1499) | {p: .p, y: .y}) end; def wf($c; gsel; $G): . as $R | ($R | map(select(gsel) | . as $r | ($r | legs($c)) as $l | $l + {wk: $r.wk, s: $r.s})) as $L | [(2023, 2024, 2025, 2026) as $S | ($L | map(select(.s < $S))) as $tr | ($tr | length) as $n | (if $n > 0 then ((($tr | map(.y - .p) | add) / $n) * ($n / ($n + 50))) else 0 end) as $off | $L | map(select(.s == $S)) | .[] | . as $l | ([([($l.p + $off), 0.01] | max), 0.99] | min) as $p2 | {s: $S, wk: $l.wk, y: $l.y, p: $l.p, p2: $p2, off: $off, d: ((($l.p - $l.y) * ($l.p - $l.y)) - (($p2 - $l.y) * ($p2 - $l.y)))}] | {c: $c, g: $G, n: length, hit: ((map(.y) | add / length) | r4), p: ((map(.p) | add / length) | r4), p2: ((map(.p2) | add / length) | r4), dB: ((map(.d) | add / length) | r4), t: (((map(.d) | add) / (group_by(.wk) | map(map(.d) | add) | map(. * .) | add | sqrt)) | r4), by_s: (group_by(.s) | map({s: .[0].s, n: length, off: (.[0].off | r4), hit: ((map(.y) | add / length) | r4), p: ((map(.p) | add / length) | r4), dB: ((map(.d) | add / length) | r4)}))}; (wf("b75"; grp == "NEWQB"; "NEWQB"), wf("b100"; grp == "NEWQB"; "NEWQB"), wf("f80"; grp == "NEWQB"; "NEWQB"), wf("f85"; grp == "NEWQB"; "NEWQB"), wf("f90"; grp == "NEWQB"; "NEWQB"), wf("b75"; grp == "FAV"; "FAV"), wf("b100"; grp == "FAV"; "FAV"))' $S/a1_pair.jsonl > $S/c2_wf.jsonl
```
For each test season S in 2023–2026: offset = mean(y − p) of the group's legs in seasons before S, shrunk by n ÷ (n + 50); adjusted probability clipped to [0.01, 0.99]; `dB` = Brier(model) − Brier(adjusted) per flagged leg (positive is better); `t` clustered on season-week.

### C3. ESPN twin fidelity and floor cells
```
jq -s -c 'def mean: add / length; def r4: (. * 10000 | round) / 10000; def r3: (. * 1000 | round) / 1000; def cr($a; $b): ($a | mean) as $ma | ($b | mean) as $mb | ([range(0; ($a | length))] | map(($a[.] - $ma) * ($b[.] - $mb)) | add) as $sab | ([range(0; ($a | length))] | map(($a[.] - $ma) * ($a[.] - $ma)) | add) as $saa | ([range(0; ($b | length))] | map(($b[.] - $mb) * ($b[.] - $mb)) | add) as $sbb | ($sab / (($saa * $sbb) | sqrt)); def fid(c1; x2): (map(select((c1) != null and (x2) != null and .ttq > 0))) as $R | ($R | length) as $n | ($R | map(.tq / .ttq)) as $y | ($R | map(c1)) as $x1 | ($R | map(x2)) as $x2 | cr($y; $x1) as $r1 | cr($y; $x2) as $r2 | cr($x1; $x2) as $r12 | (($r2 - $r1 * $r12) / (((1 - $r1 * $r1) * (1 - $r12 * $r12)) | sqrt)) as $pr | {n: $n, r_y_c: ($r1 | r4), r_y_x: ($r2 | r4), r_c_x: ($r12 | r4), dR2: (((($r1 * $r1 + $r2 * $r2 - 2 * $r1 * $r2 * $r12) / (1 - $r12 * $r12)) - $r1 * $r1) | r4), t_x: (($pr * ((($n - 3) / (1 - $pr * $pr)) | sqrt)) | r3)}; def cell: (length) as $n | (map(.y) | add) as $h | (map(.p) | add) as $sp | (group_by(.wk) | map(map(.y - .p) | add) | map(. * .) | add | sqrt) as $se | {n: $n, hit: ((100 * $h / $n) | r3), p: ((100 * $sp / $n) | r3), gap: ((100 * ($h - $sp) / $n) | r3), z: ((($h - $sp) / $se) | r3)}; def tilt: if (.e_scr - .e_all) > 0.05 then "SCR_UP" elif (.e_all - .e_scr) > 0.05 then "SCR_DN" else "SCR_FLAT" end; . as $R | {n: length, wks: (group_by(.wk) | map([.[0].wk, length])), zero_all_with_ts10: (map(select(.e_all == 0 and .ts > 0.1)) | length), mean_nscr: (map(.nscr) | mean | r3), mean_etn: (map(.etn) | mean | r3), ctl_ts: {e_all: fid(.ts; .e_all), e_scr: fid(.ts; .e_scr), e_ed: fid(.ts; .e_ed), e_3d: fid(.ts; .e_3d), e_q1: fid(.ts; .e_q1), e_deep: fid(.ts; .e_deep)}, ctl_eall: {e_scr: fid(.e_all; .e_scr), e_ed: fid(.e_all; .e_ed), e_3d: fid(.e_all; .e_3d), e_q1: fid(.e_all; .e_q1), ts: fid(.e_all; .ts)}, cells: [("f80","f85","f90") as $c | ($R | map(select(.e_scr != null) | . as $r | ($r[$c] | select(. != null)) as $l | {p: $l.p, y: $l.y, wk: $r.wk, g: ($r | tilt)}) | group_by(.g) | map({c: $c, g: .[0].g} + cell)) | .[]]}' $S/b1_espn.jsonl
```
Output was printed, not saved.

### C4. Riser / faller cells (`c4_riser.jsonl`)
```
jq -s -c 'def r3: (. * 1000 | round) / 1000; def g3: if .t16 == null then "NA" elif (.ts - .t16) > 0.03 then "RISER" elif (.t16 - .ts) > 0.03 then "FALLER" else "FLAT" end; def cell: (length) as $n | (map(.y) | add) as $h | (map(.p) | add) as $sp | (group_by(.wk) | map(map(.y - .p) | add) | map(. * .) | add | sqrt) as $se | {n: $n, hit: ((100 * $h / $n) | r3), p: ((100 * $sp / $n) | r3), gap: ((100 * ($h - $sp) / $n) | r3), z: ((($h - $sp) / $se) | r3)}; def legs($c): if $c == "f80" then (.f80 | select(. != null) | {p: .p, y: .y}) elif $c == "f85" then (.f85 | select(. != null) | {p: .p, y: .y}) elif $c == "f90" then (.f90 | select(. != null) | {p: .p, y: .y}) elif $c == "b75" then (.b75 | select(. != null and .p > 0.2999) | {p: .p, y: .y}) elif $c == "b100" then (.b100 | select(. != null and .p > 0.1499) | {p: .p, y: .y}) elif $c == "n75" then (.b75 | select(. != null and .p < 0.1001) | {p: (1 - .p), y: (1 - .y)}) else (.b100 | select(. != null and .p < 0.1001) | {p: (1 - .p), y: (1 - .y)}) end; . as $R | ("f80","f85","f90","b75","b100","n75","n100") as $c | ($R | map(. as $r | ($r | legs($c)) as $l | $l + {wk: $r.wk, g: ($r | g3)}) | group_by(.g) | map({c: $c, g: .[0].g} + cell)) | .[]' $S/a1_pair.jsonl > $S/c4_riser.jsonl
```

### D1. `g5` groups (`d1_groups.jsonl`)
```
jq -s -c 'def r3: (. * 1000 | round) / 1000; def g5: if .t16 == null then "NEWTEAM" elif .nq == 0 then "NEWPAIR" else "KNOWN" end; def cell: (length) as $n | (map(.y) | add) as $h | (map(.p) | add) as $sp | (group_by(.wk) | map(map(.y - .p) | add) | map(. * .) | add | sqrt) as $se | {n: $n, hit: ((100 * $h / $n) | r3), p: ((100 * $sp / $n) | r3), gap: ((100 * ($h - $sp) / $n) | r3), z: ((($h - $sp) / $se) | r3)}; def legs($c): if $c == "f80" then (.f80 | select(. != null) | {p: .p, y: .y}) elif $c == "f85" then (.f85 | select(. != null) | {p: .p, y: .y}) elif $c == "f90" then (.f90 | select(. != null) | {p: .p, y: .y}) elif $c == "b75" then (.b75 | select(. != null and .p > 0.2999) | {p: .p, y: .y}) elif $c == "b100" then (.b100 | select(. != null and .p > 0.1499) | {p: .p, y: .y}) elif $c == "n75" then (.b75 | select(. != null and .p < 0.1001) | {p: (1 - .p), y: (1 - .y)}) else (.b100 | select(. != null and .p < 0.1001) | {p: (1 - .p), y: (1 - .y)}) end; def tab($sec; $c; gf): map(. as $r | ($r | legs($c)) as $l | $l + {wk: $r.wk, g: ($r | gf)}) | group_by(.g) | map({sec: $sec, c: $c, g: .[0].g} + cell); . as $R | [("f80","f85","f90","b75","b100","n75","n100") as $c | ($R | tab("g5"; $c; g5))] + [("f80","f85","f90","b75","b100") as $c | ($R | map(select(g5 != "KNOWN")) | tab("period"; $c; (g5 + (if .s < 2024 then "_pre" else "_oos" end))))] + [("b75","b100") as $c | ($R | map(select(g5 != "NEWTEAM")) | tab("itt"; $c; (g5 + (if .itt == null then "_NA" elif .itt < 19.01 then "_LOW" elif .itt < 23.01 then "_MID" else "_HIGH" end))))] + [("f80","f85") as $c | ($R | map(select(g5 == "NEWTEAM")) | tab("wk1"; $c; (if (.wk % 100) == 1 then "NEWTEAM_W1" else "NEWTEAM_LATER" end)))] + [("b75","b100") as $c | ($R | map(select(g5 == "NEWPAIR")) | tab("pos"; $c; ("NEWPAIR_" + .k + (if .rk8 == 1 then "_R1" else "_R2+" end))))] | flatten | .[]' $S/a1_pair.jsonl > $S/d1_groups.jsonl
```

### D2. Fidelity after both share windows
```
jq -s -c 'def mean: add / length; def r4: (. * 10000 | round) / 10000; def cr($a; $b): ($a | mean) as $ma | ($b | mean) as $mb | ([range(0; ($a | length))] | map(($a[.] - $ma) * ($b[.] - $mb)) | add) as $sab | ([range(0; ($a | length))] | map(($a[.] - $ma) * ($a[.] - $ma)) | add) as $saa | ([range(0; ($b | length))] | map(($b[.] - $mb) * ($b[.] - $mb)) | add) as $sbb | ($sab / (($saa * $sbb) | sqrt)); def p1($xy; $xz; $yz): (($xy - $xz * $yz) / (((1 - $xz * $xz) * (1 - $yz * $yz)) | sqrt)); def fid3(x): (map(select(.ts != null and .t16 != null and (x) != null and .ttq > 0))) as $R | ($R | length) as $n | ($R | map(.tq / .ttq)) as $y | ($R | map(.ts)) as $a | ($R | map(.t16)) as $b | ($R | map(x)) as $d | cr($y; $a) as $ya | cr($y; $b) as $yb | cr($y; $d) as $yd | cr($a; $b) as $ab | cr($a; $d) as $ad | cr($b; $d) as $bd | p1($yd; $ya; $ad) as $yd_a | p1($yb; $ya; $ab) as $yb_a | p1($bd; $ab; $ad) as $db_a | p1($yd_a; $yb_a; $db_a) as $pr | (($ya * $ya + $yb * $yb - 2 * $ya * $yb * $ab) / (1 - $ab * $ab)) as $R2ab | {n: $n, R2_ts: ($ya * $ya | r4), R2_ts_t16: ($R2ab | r4), dR2_x_given_both: (($pr * $pr * (1 - $R2ab)) | r4), t_x: (($pr * ((($n - 4) / (1 - $pr * $pr)) | sqrt)) | r4)}; (map(select(.nq > 1 and .no > 1))) as $M | {mixed_d_given_ts_t16: ($M | fid3(.ps - .po)), mixed_ps_given_ts_t16: ($M | fid3(.ps)), recent_ps_given_ts_t16: (map(select(.nq > 1 and .no > 1 and .qs8 > 0 and .qs8 < 5)) | fid3(.ps)), all_n: length, all_t16_R2: (. as $A | ($A | map(select(.t16 != null and .ttq > 0))) as $R | ($R | map(.tq / .ttq)) as $y | {n: ($R | length), r_ts: (cr($y; ($R | map(.ts))) | r4), r_t16: (cr($y; ($R | map(.t16))) | r4), r_ts_t16: (cr(($R | map(.ts)); ($R | map(.t16))) | r4)})}' $S/a1_pair.jsonl
```
Second-order partial correlation of the twin with realised share, given `ts` and `t16`. Output was printed, not saved.

### E1. Tail totals and spread tails (`e1_tails.json`)
```
jq -s -c 'def r3: (. * 1000 | round) / 1000; def sd(f): (map(f) | add / length) as $m | ((map(((f) - $m) * ((f) - $m)) | add) / (length - 1) | sqrt); def cmp(f): . as $X | ($X | map(select(.flag))) as $T | ($X | map(select(.flag | not))) as $B | ($T | length) as $nt | ($B | length) as $nb | ($T | map(select(f)) | length) as $ht | ($B | map(select(f)) | length) as $hb | (($ht + $hb) / ($nt + $nb)) as $pp | {flag: ((100 * $ht / $nt) | r3), base: ((100 * $hb / $nb) | r3), z: (((($ht / $nt) - ($hb / $nb)) / (($pp * (1 - $pp) * ((1 / $nt) + (1 / $nb))) | sqrt)) | r3)}; def rep: {n_flag: (map(select(.flag)) | length), n_base: (map(select(.flag | not)) | length), sd_res_flag: (map(select(.flag)) | sd(.res) | r3), sd_res_base: (map(select(.flag | not)) | sd(.res) | r3), mean_res_flag: (map(select(.flag)) | map(.res) | add / length | r3), mean_res_base: (map(select(.flag | not)) | map(.res) | add / length | r3), sd_fres_flag: (map(select(.flag)) | sd(.fres) | r3), sd_fres_base: (map(select(.flag | not)) | sd(.fres) | r3), no_over_7: cmp(.res < 7.5), no_over_10: cmp(.res < 10.5), no_over_14: cmp(.res < 14.5), no_over_17: cmp(.res < 17.5), no_under_7: cmp(.res > -7.5), no_under_10: cmp(.res > -10.5), no_under_14: cmp(.res > -14.5), no_under_17: cmp(.res > -17.5), fav_cap_10: cmp(.fres < 10.5), fav_cap_14: cmp(.fres < 14.5), fav_cap_17: cmp(.fres < 17.5), dog_cap_10: cmp(.fres > -10.5), dog_cap_14: cmp(.fres > -14.5), dog_cap_17: cmp(.fres > -17.5)}; . as $G | ($G | map([{tm: .ht, q: .hq, d: .d, g: .g}, {tm: .at, q: .aq, d: .d, g: .g}]) | flatten | group_by(.tm) | map(sort_by(.d) | . as $S | [range(0; length)] | map(. as $i | $S[$i] as $r | ($S[([0, ($i - 16)] | max):$i]) as $prev | {key: ($r.g + "|" + $r.tm), value: {n16: ($prev | length), qs16: ($prev | map(select(.q == $r.q)) | length), chg: (if ($prev | length) > 0 then (($prev | last).q != $r.q) else false end)}})) | flatten | from_entries) as $F | $G | map(select(.s > 2020)) | map(. + {h: $F[.g + "|" + .ht], a: $F[.g + "|" + .at]}) | map(. + {res: ((.hsc + .asc) - .tl), new: ((.h.n16 > 7 and .h.qs16 == 0) or (.a.n16 > 7 and .a.qs16 == 0)), chg: (.h.chg or .a.chg), fres: (if .sp < 0 then (0 - ((.hsc - .asc) - .sp)) else ((.hsc - .asc) - .sp) end)}) | {n: length, NEW_STARTER: (map(. + {flag: .new}) | rep), QB_CHANGE: (map(. + {flag: .chg}) | rep)}' $S/g.jsonl > $S/e1_tails.json
```
`res` = final total − closing total. `fres` = favourite's margin − favourite's closing spread. NEW_STARTER = either team's starter has no start in that team's previous 16 regular-season games (needs 8+ games of history); QB_CHANGE = either team's starter differs from its previous game. `z` is a two-proportion test, flagged vs base. 1,589 games, 2021 to 2026-12-26.

### F0. Placed receiving legs (`f0_placed_rec.jsonl`)
```
jq -c 'select((.sport // "" | ascii_downcase) == "nfl" and (.ticker // "" | test("26DEC2[789]|26DEC3|27JAN") | not)) | select((.stat // "" | ascii_downcase | test("rec")) or (.ticker // "" | test("NFLREC")))' /workspace/master-betting/research/loss_autopsy/legs_all.jsonl > $S/f0_placed_rec.jsonl
```

### F1. Tag placed legs (`f1_placed_tagged.jsonl`) and summary
```
jq -n -c '[inputs] as $A | ($A | map(select(has("tl") and .s == 2026))) as $G | ($A | map(select(has("rk8") and .s == 2026))) as $P | ($A | map(select(has("ticker")))) as $L | (reduce $G[] as $g ({}; .[$g.d] = $g.w)) as $DW | def nk: (ascii_upcase | split(" ")) as $p | (($p[0][0:1] + ($p[1:] | map(select(. != "JR." and . != "JR" and . != "SR." and . != "SR" and . != "II" and . != "III" and . != "IV" and . != "V")) | join(""))) | gsub("[^A-Z]"; "")); def grp: if (.nq > 1 and .no > 1) then (if (.ps - .po) > 0.03 then "FAV" elif (.po - .ps) > 0.03 then "UNF" else "NEU" end) else "NA" end; def g5: if .t16 == null then "NEWTEAM" elif .nq == 0 then "NEWPAIR" else "KNOWN" end; ($P | map(. + {nk: (.nm | nk)})) as $PK | ($L | unique_by(.ticker + "|" + .side)) | map(. as $l | ($l.ticker | split("-")) as $t | ($t[1][0:7]) as $tok | ("2026-12-" + $tok[5:7]) as $d | ($DW[$d] // $DW[(($d + "T00:00:00Z") | fromdateiso8601 - 86400 | todate | .[0:10])]) as $w | ($t[2] | gsub("[0-9]+"; "")) as $unit | ($PK | map(select((.wk % 100) == $w and (.nk | length) > 3 and (. as $r | $unit | endswith($r.nk)))) | first) as $m | {ticker: $l.ticker, side: $l.side, series: $t[0], thr: ($t[3] | tonumber? // null), res: $l.result, ask: $l.ask, w: $w, tag: (if $m == null then "UNMATCHED" else ($m | g5) end), tilt: (if $m == null then null else ($m | grp) end), rk8: ($m.rk8 // null), b75p: ($m.b75.p // null)}) | .[]' $S/g.jsonl $S/a1_pair.jsonl $S/f0_placed_rec.jsonl > $S/f1_placed_tagged.jsonl
```
```
jq -s -c '{n: length, res_vals: (group_by(.res) | map([.[0].res, length])), by_tag_side: (group_by([.tag, .side]) | map({tag: .[0].tag, side: .[0].side, n: length, hit: (map(select(.res == "hit")) | length), miss: (map(select(.res == "miss")) | length), priced: (map(select(.ask != null)) | length), mean_ask: ((map(select(.ask != null) | .ask) | if length > 0 then (add / length) else null end))})), by_tilt_side: (map(select(.tag == "KNOWN")) | group_by([.tilt, .side]) | map({tilt: .[0].tilt, side: .[0].side, n: length, hit: (map(select(.res == "hit")) | length), miss: (map(select(.res == "miss")) | length)})), yes_recyds_75plus: (map(select(.side == "yes" and (.series | test("RECYDS")) and .thr != null and .thr > 74)) | map({ticker, res, tag, tilt, ask})), unmatched_weeks: (map(select(.tag == "UNMATCHED")) | group_by(.w) | map([.[0].w, length])), newpair_legs: (map(select(.tag == "NEWPAIR" or .tag == "NEWTEAM")) | map({ticker, side, res, tag, ask}))}' $S/f1_placed_tagged.jsonl
```
Notes: the tilt label here is "NA" for every non-mixed row (SAME, THIN and NEWQB are not separated). The date token is assumed to be a December date. The name match ignores the team prefix (`endswith` on first initial + surname) and takes the first match in that week.

### G1. Dose-response, receptions cell, probability bands (`g1_dose.jsonl`)
```
jq -s -c 'def r3: (. * 1000 | round) / 1000; def g5: if .t16 == null then "NEWTEAM" elif .nq == 0 then "NEWPAIR" else "KNOWN" end; def nb: if .t16 == null then "T_NEWTEAM" elif .nq == 0 then "n0" elif .nq == 1 then "n1" elif .nq == 2 then "n2" elif .nq < 5 then "n3-4" elif .nq < 9 then "n5-8" else "n9+" end; def cell: (length) as $n | (map(.y) | add) as $h | (map(.p) | add) as $sp | (group_by(.wk) | map(map(.y - .p) | add) | map(. * .) | add | sqrt) as $se | {n: $n, hit: ((100 * $h / $n) | r3), p: ((100 * $sp / $n) | r3), gap: ((100 * ($h - $sp) / $n) | r3), z: ((($h - $sp) / $se) | r3)}; def legs($c): if $c == "b75" then (.b75 | select(. != null and .p > 0.2999) | {p: .p, y: .y}) elif $c == "b100" then (.b100 | select(. != null and .p > 0.1499) | {p: .p, y: .y}) elif $c == "c6y" then (.c6 | select(. != null and .p > 0.2999) | {p: .p, y: .y}) else (.b75 | select(. != null and .p > 0.0999) | {p: .p, y: .y}) end; def tab($sec; $c; gf): map(. as $r | ($r | legs($c)) as $l | $l + {wk: $r.wk, g: ($r | gf)}) | group_by(.g) | map({sec: $sec, c: $c, g: .[0].g} + cell); . as $R | [("b75","b100","c6y") as $c | ($R | tab("dose"; $c; nb))] + [($R | tab("c6_g5"; "c6y"; g5))] + [($R | map(select(g5 != "NEWTEAM")) | tab("band"; "b75all"; (g5 + (if .b75.p < 0.2 then "_p10-20" elif .b75.p < 0.3 then "_p20-30" elif .b75.p < 0.4 then "_p30-40" else "_p40+" end))))] | flatten | .[]' $S/a1_pair.jsonl > $S/g1_dose.jsonl
```

### G2. Walk-forward offsets, NEWPAIR (`g2_wf_newpair.jsonl`)
```
jq -s -c 'def r4: (. * 10000 | round) / 10000; def g5: if .t16 == null then "NEWTEAM" elif .nq == 0 then "NEWPAIR" else "KNOWN" end; def legs($c): if $c == "b75" then (.b75 | select(. != null and .p > 0.2999) | {p: .p, y: .y}) else (.b100 | select(. != null and .p > 0.1499) | {p: .p, y: .y}) end; def wf($c; gsel; $G): . as $R | ($R | map(select(gsel) | . as $r | ($r | legs($c)) as $l | $l + {wk: $r.wk, s: $r.s})) as $L | [(2023, 2024, 2025, 2026) as $S | ($L | map(select(.s < $S))) as $tr | ($tr | length) as $n | (if $n > 0 then ((($tr | map(.y - .p) | add) / $n) * ($n / ($n + 50))) else 0 end) as $off | $L | map(select(.s == $S)) | .[] | . as $l | ([([($l.p + $off), 0.01] | max), 0.99] | min) as $p2 | {s: $S, wk: $l.wk, y: $l.y, p: $l.p, p2: $p2, off: $off, d: ((($l.p - $l.y) * ($l.p - $l.y)) - (($p2 - $l.y) * ($p2 - $l.y)))}] | {c: $c, g: $G, n: length, hit: ((map(.y) | add / length) | r4), p: ((map(.p) | add / length) | r4), p2: ((map(.p2) | add / length) | r4), brier0: ((map((.p - .y) * (.p - .y)) | add / length) | r4), brier1: ((map((.p2 - .y) * (.p2 - .y)) | add / length) | r4), dB: ((map(.d) | add / length) | r4), t: (((map(.d) | add) / (group_by(.wk) | map(map(.d) | add) | map(. * .) | add | sqrt)) | r4), by_s: (group_by(.s) | map({s: .[0].s, n: length, off: (.[0].off | r4), hit: ((map(.y) | add / length) | r4), p: ((map(.p) | add / length) | r4), dB: ((map(.d) | add / length) | r4)}))}; (wf("b75"; g5 == "NEWPAIR"; "NEWPAIR"), wf("b100"; g5 == "NEWPAIR"; "NEWPAIR"))' $S/a1_pair.jsonl > $S/g2_wf_newpair.jsonl
```

### G3. Mechanism for breakout candidates
```
jq -n -c 'def r3: (. * 1000 | round) / 1000; def g5: if .t16 == null then "NEWTEAM" elif .nq == 0 then "NEWPAIR" else "KNOWN" end; [inputs] as $A | (reduce ($A[] | select(has("c") and .s > 2021)) as $r ({}; .[$r.pid + "|" + $r.g] = [$r.y, $r.c])) as $Y | $A | map(select(has("rk8") and .b75 != null and .b75.p > 0.2999 and .t16 != null)) | group_by(g5) | map({g: (.[0] | g5), n: length, mean_p75: ((map(.b75.p) | add / length) | r3), hit75: ((map(.b75.y) | add / length) | r3), ts8: ((map(.ts) | add / length) | r3), real_share: (((map(.tq) | add) / (map(.ttq) | add)) | r3), team_tgt: ((map(.ttq) | add / length) | r3), tgt: ((map(.tq) | add / length) | r3), yds: ((map($Y[.pid + "|" + .g][0]) | add / length) | r3), ypt: (((map($Y[.pid + "|" + .g][0]) | add) / (map(.tq) | add)) | r3), catch: (((map($Y[.pid + "|" + .g][1]) | add) / (map(.tq) | add)) | r3), itt: ((map(.itt) | add / length) | r3)})' $S/wk.jsonl $S/a1_pair.jsonl
```
Output was printed, not saved: KNOWN n 1,686 (share 0.257 vs 8-game 0.267, team targets 32.7, 72.4 yards, 8.63 yards per target, catch 0.662); NEWPAIR n 85 (share 0.254 vs 0.280, team targets 30.5, 53.6 yards, 6.93 yards per target, catch 0.653).

### G4. ESPN twins, split halves
```
jq -s -c 'def mean: add / length; def r4: (. * 10000 | round) / 10000; def r3: (. * 1000 | round) / 1000; def cr($a; $b): ($a | mean) as $ma | ($b | mean) as $mb | ([range(0; ($a | length))] | map(($a[.] - $ma) * ($b[.] - $mb)) | add) as $sab | ([range(0; ($a | length))] | map(($a[.] - $ma) * ($a[.] - $ma)) | add) as $saa | ([range(0; ($b | length))] | map(($b[.] - $mb) * ($b[.] - $mb)) | add) as $sbb | ($sab / (($saa * $sbb) | sqrt)); def fid(c1; x2): (map(select((c1) != null and (x2) != null and .ttq > 0))) as $R | ($R | length) as $n | ($R | map(.tq / .ttq)) as $y | ($R | map(c1)) as $x1 | ($R | map(x2)) as $x2 | cr($y; $x1) as $r1 | cr($y; $x2) as $r2 | cr($x1; $x2) as $r12 | (($r2 - $r1 * $r12) / (((1 - $r1 * $r1) * (1 - $r12 * $r12)) | sqrt)) as $pr | {n: $n, dR2: (((($r1 * $r1 + $r2 * $r2 - 2 * $r1 * $r2 * $r12) / (1 - $r12 * $r12)) - $r1 * $r1) | r4), t_x: (($pr * ((($n - 3) / (1 - $pr * $pr)) | sqrt)) | r3)}; def blk: {ts_scr: fid(.ts; .e_scr), ts_ed: fid(.ts; .e_ed), ts_3d: fid(.ts; .e_3d), ea_scr: fid(.e_all; .e_scr), ea_ed: fid(.e_all; .e_ed), ea_3d: fid(.e_all; .e_3d), ts_edminus3d: fid(.ts; (.e_ed - .e_3d))}; {mean_ng: (map(.ng) | mean | r3), ng_dist: (group_by(.ng) | map([.[0].ng, length])), all: blk, wk_le13: (map(select((.wk % 100) < 14)) | blk), wk_ge14: (map(select((.wk % 100) > 13)) | blk)}' $S/b1_espn.jsonl
```
Output was printed, not saved.

## Desk check of A1 and the group definitions (packaging pass)

Checked on `a1_pair.jsonl` with one-line jq counts.

1. **Postseason rows sit in the 16-game window.** `in_tg597.jsonl` holds 130 postseason team-games (26 per season, 2021–25). `wk.jsonl` is regular season only, so a playoff game takes a window slot but can never supply a player row. For a team coming off a playoff run the window reaches fewer regular-season games. Re-running A1 with `and .w < 19` added to the `$TG` select (`chk_a1_regonly.jsonl`) changes `g5` on **6 of 9,363 rows** (4 NEWPAIR → KNOWN, 2 NEWTEAM → KNOWN) and `grp` on **145 rows** (mostly SAME → FAV/NEU/UNF and swaps among FAV/NEU/UNF). The NEWPAIR breakout cells are identical under both versions (75+: 85 legs, 15 hits; 100+: 89 legs, 7 hits). FAV / NEU / UNF / SAME cell counts can move by about 1.5%. E1 uses `g.jsonl`, which is regular season only, so its 16-game window differs from A1's.
2. **NEWTEAM is "no row for this team in the window", not "new to the team".** Of 178 NEWTEAM rows, 166 are a first game for the team since 2021 and 12 are same-team players back after 16+ team-games out. Among the 51 `f80` NEWTEAM legs, 48 are true first games (37 hits) and 3 are returners (1 hit). 118 of the 178 rows are week 1.
3. **NEWQB (`grp`) is the union of NEWPAIR and NEWTEAM** (654 + 178 = 832). Any cell reported on NEWQB mixes the two; C1's `g2` labels do too.
4. **Threshold ties.** No row has a tilt of exactly 0.03; 5 rows are within 0.0001 of it. The inequality is strict, so a tilt of exactly 0.03 would be NEU. The 5 near rows are in the fixture.
5. **Thresholds.** MIXED needs `nq ≥ 2` and `no ≥ 2`. A row with `nq = 1` is THIN whatever `no` is, so a receiver with one game with today's starter and 15 with others is THIN, not NEWPAIR.
6. **Team changes.** Player rows are keyed by player, game and team, so games for a former team (including games against the current team) never count. `ts` follows the player across teams; `ps`, `po` and `t16` do not.
7. **Starter id is the realised starter** (same caveat as CLA-597). A relief QB who plays most of a game is not the starter of record.
8. **Zero team targets** would raise a jq division error; none occurred (`ttq` is never 0 or null, and every panel row kept its `tq`).
9. **No duplicate keys**: `pid|g` is unique across the 9,363 rows.

Programs for the check:
```
(A1 with `select(has("qb") and .w < 19)` and the reduced output object {pid, g, s, b75, b100, f80, nq, no, ps, po, t16, regonly: true}) > $S/chk_a1_regonly.jsonl
```
```
jq -n -c 'def grp: if (.nq > 1 and .no > 1) then (if (.ps - .po) > 0.03 then "FAV" elif (.po - .ps) > 0.03 then "UNF" else "NEU" end) elif .nq == 0 then "NEWQB" elif (.no < 2 and .nq > 3) then "SAME" else "THIN" end; def g5: if .t16 == null then "NEWTEAM" elif .nq == 0 then "NEWPAIR" else "KNOWN" end; [inputs] as $A | (reduce ($A[] | select(has("regonly"))) as $r ({}; .[$r.pid + "|" + $r.g] = $r)) as $V | $A | map(select(has("rk8"))) | map(. as $o | $V[$o.pid + "|" + $o.g] as $v | {o5: ($o | g5), v5: ($v | g5), og: ($o | grp), vg: ($v | grp), b75c: ($o.b75 != null and $o.b75.p > 0.2999), b100c: ($o.b100 != null and $o.b100.p > 0.1499), y75: ($o.b75.y // null), y100: ($o.b100.y // null), p75: ($o.b75.p // null), p100: ($o.b100.p // null), f80: ($o.f80 != null)}) | {n: length, g5_changed: (map(select(.o5 != .v5)) | length), g5_moves: (map(select(.o5 != .v5)) | group_by([.o5, .v5]) | map([.[0].o5, .[0].v5, length])), grp_changed: (map(select(.og != .vg)) | length), grp_moves: (map(select(.og != .vg)) | group_by([.og, .vg]) | map([.[0].og, .[0].vg, length])), regonly_counts_g5: (group_by(.v5) | map([.[0].v5, length])), regonly_newpair_b75: (map(select(.v5 == "NEWPAIR" and .b75c)) | {n: length, hits: (map(.y75) | add), mean_p: ((map(.p75) | add) / length)}), regonly_newpair_b100: (map(select(.v5 == "NEWPAIR" and .b100c)) | {n: length, hits: (map(.y100) | add), mean_p: ((map(.p100) | add) / length)}), orig_newpair_b75: (map(select(.o5 == "NEWPAIR" and .b75c)) | {n: length, hits: (map(.y75) | add)}), orig_newpair_b100: (map(select(.o5 == "NEWPAIR" and .b100c)) | {n: length, hits: (map(.y100) | add)})}' $S/chk_a1_regonly.jsonl $S/a1_pair.jsonl
```

## Fixture

```
jq -s -c 'def grp: if (.nq > 1 and .no > 1) then (if (.ps - .po) > 0.03 then "FAV" elif (.po - .ps) > 0.03 then "UNF" else "NEU" end) elif .nq == 0 then "NEWQB" elif (.no < 2 and .nq > 3) then "SAME" else "THIN" end; def g5: if .t16 == null then "NEWTEAM" elif .nq == 0 then "NEWPAIR" else "KNOWN" end; map(. + {grp: grp, g5: g5}) | group_by([.grp, .g5]) | map(.[0:2]) | flatten | map({g, tm, pid, nm, s, wk, nq, no, ps, po, t16, ts, b75, b100, grp, g5}) | .[]' $S/a1_pair.jsonl > $S/tests/fixture_pair_rows.jsonl
```
then the 5 near-threshold rows were appended (`>>`) with the same field list, selected by `|ps − po|` between 0.0299 and 0.0301 in mixed rows. 19 rows; 7 (`grp`, `g5`) combinations.
