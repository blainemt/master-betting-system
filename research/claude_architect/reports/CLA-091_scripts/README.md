# CLA-091 reproduction notes

Run from the repo root. Read-only on `data/` and on other reports' extracts; writes only into this folder. No SQLite, no network.
Each command was run by hand on 2026-12-26; nothing here was executed as a script. Python and DuckDB are refused in this runner, so everything is `jq`.
The runner accepts only single-line `jq` programs with no apostrophes and no `#`.

`OUT=research/claude_architect/reports/CLA-091_scripts` (write the literal path; shell variables are refused).

## 1. Status rows: `inj_a.jsonl` (12,680), `inj_b.jsonl` (3,957), `inj_c.jsonl` (9,931)

One program, three inputs:

- a: `cat data/raw/nba_v2/injuries/2026-11-*.json data/raw/nba_v2/injuries/2026-12-0*.json data/raw/nba_v2/injuries/2026-12-1*.json`
- b: `cat data/raw/nba_v2/injuries/2026-12-20_T1556.json` plus the `2026-12-21*`, `22*`, `23*`, `25*`, `26*` globs (this skips `2026-12-20.json`, 290,816 bytes, presumed truncated)
- c: `cat research/availability/snapshots/*/nba_inj_*PT.json`

```
jq -c '(.timestamp | fromdateiso8601) as $ts | .injuries[] | .injuries[] | {ts: $ts, t: .athlete.team.abbreviation, nm: .athlete.displayName, id: ((.athlete.links[0].href // "") | capture("/id/(?<i>[0-9]+)/") | .i), s: .status, d: .date, f: (.details.fantasyStatus.abbreviation // null), ty: (.details.type // null), rd: (.details.returnDate // null)}'
```

Fields: `ts` snapshot epoch, `t` team, `nm`, `id` ESPN athlete id, `s` status (Out / Day-To-Day), `d` item date, `f` fantasy tag, `ty` injury type, `rd` return date.
a + b: 142 distinct snapshots, 2026-11-25 to 2026-12-27 UTC, 293 players. c: 88 snapshots, Dec 21 to Dec 26.

## 2. `casc.jsonl` (6,667 rows): point-in-time cascade features per player-game

Input: the three files above plus `../CLA-058_scripts/pg2.jsonl` (rows with `b10`).

```
cat $OUT/inj_a.jsonl $OUT/inj_b.jsonl $OUT/inj_c.jsonl research/claude_architect/reports/CLA-058_scripts/pg2.jsonl | jq -s -c '(map(select(.s != null))) as $I | (map(select(.b10 != null))) as $P | ($I | map(.ts) | unique) as $S | ($I | reduce .[] as $r ({}; .[($r.ts | tostring) + "|" + $r.t] += [{id: $r.id, s: $r.s}])) as $IDX | def snap($x): ($S | map(select(. <= $x)) | max); def oset($sn; $t): if $sn == null then [] else ($IDX[($sn | tostring) + "|" + $t] // []) end; ($P | group_by(.g + "|" + .t) | map(. as $grp | $grp[0] as $h | [1800, 5400, 21600] as $H | ($H | map(. as $hh | snap($h.ts - $hh))) as $sn | ($sn | map(. as $q | oset($q; $h.t))) as $os | {k: ($h.g + "|" + $h.t), g: $h.g, t: $h.t, ts: $h.ts, lag: [range(0; 3) as $j | if $sn[$j] == null then null else ($h.ts - $H[$j] - $sn[$j]) end], out: ($os | map(map(select(.s == "Out") | .id))), dtd: ($os | map(map(select(.s != "Out") | .id))), rows: $grp})) as $TG | ($TG | reduce .[] as $x ({}; .[$x.g] += [$x.t])) as $GT | ($TG | reduce .[] as $x ({}; .[$x.k] = $x)) as $TK | def vnew($x; $j; $self): ($x.rows | map(select(.id != $self and .b10 >= 15 and .gap == 0 and (.id as $i | $x.out[$j] | index($i)) != null) | .b10) | add // 0); def vout($x; $j; $self): ($x.rows | map(select(.id != $self and .b10 >= 15 and (.id as $i | $x.out[$j] | index($i)) != null) | .b10) | add // 0); def smax($x; $j; $self): ($x.rows | map(select(.id != $self and .gap == 0 and (.id as $i | $x.out[$j] | index($i)) != null) | .b10) | max // 0); $TG[] | . as $tg | ($GT[$tg.g] | map(select(. != $tg.t)) | .[0]) as $opp | ($TK[$tg.g + "|" + ($opp // "")]) as $og | $tg.rows[] | . as $r | {g, t, opp: $opp, id, nm, pos, sd, ts, st, min, pts, reb, ast, b10, n, n20, gap, sr10, kp10, kr10, ka10, kp25, kr25, ka25, mp, mr, ma, mar, ot, vout, vnew, vret, lag30: $tg.lag[0], lag90: $tg.lag[1], lag360: $tg.lag[2], own30: (($tg.out[0] | index($r.id)) != null), own90: (($tg.out[1] | index($r.id)) != null), own360: (($tg.out[2] | index($r.id)) != null), dtd30: (($tg.dtd[0] | index($r.id)) != null), dtd90: (($tg.dtd[1] | index($r.id)) != null), pv30: vnew($tg; 0; $r.id), pv90: vnew($tg; 1; $r.id), pv360: vnew($tg; 2; $r.id), po30: vout($tg; 0; $r.id), sm30: smax($tg; 0; $r.id), opv30: (if $og == null then null else vnew($og; 0; "") end), opo30: (if $og == null then null else vout($og; 0; "") end)}' > $OUT/casc.jsonl
```

Field guide (new fields; the rest are CLA-058's):

- `lag30`, `lag90`, `lag360`: seconds between the horizon (tip minus 30 min, 90 min, 6 h) and the newest snapshot at or before it; null when no snapshot exists. Analyses require `lag <= 21600`.
- `own30/90/360`: the player is listed Out in that snapshot. `dtd30/90`: listed with any other status.
- `pv30/90/360`: sum of `b10` over teammates listed Out with `gap == 0` and `b10 >= 15` (newly vacated minutes), excluding the player himself.
- `po30`: the same without the `gap` condition. `sm30`: largest `b10` among newly-out teammates.
- `opv30`, `opo30`: the two sums for the opponent.
- `vnew`, `vout`, `vret`: CLA-058's realized versions (who actually played). Not available before tip.

Caveat: when a horizon has no snapshot the Out set is empty, so `pv360 == 0` can mean "no coverage". Always filter on the matching `lag` field.

## 3. Analysis passes (all on `casc.jsonl`; report section in brackets)

| Section | Rows | What the pass does |
|---|---|---|
| 3.2 | `lag30 <= 21600`, `b10 >= 24`, `gap == 0` | Absent (`min == 0`) by status label at T-30 and T-90. Second pass at `b10 >= 15`, split by `gap == 0` / `gap >= 1`, counting listed-Out players who played |
| 3.3 | same, `min == 0` | Share listed Out / other / not listed at each horizon with coverage |
| 3.4 | `lag30 <= 21600`, `min > 0`, `gap == 0`, `b10 >= 18`, `n20 >= 10` | Group by `pv30` (0, 1-24, 24-48, 48+): mean `min - b10`, `pts - mp`, `reb - mr`, `ast - ma`; floor hits `pts >= kp10` (rung >= 4), `kp25`, `kr25`, `ka25` (rung >= 2); ceiling breaks `pts >= ceil(1.4*mp)` (`mp >= 8`), `reb >= ceil(1.5*mr)` (`mr >= 3`), `ast >= ceil(1.6*ma)` (`ma >= 2`). Returning-teammate table groups on realized `vret` without the lag filter |
| 3.6 | `min > 0`, `gap == 0`, `b10 >= 18`, `n20 >= 10` | Per target: Newton fit of `logit = a + b*x` (ridge 0.5 on `b`, 20 steps) with `x = clip(vnew/30, 0, 2)` on rows before the fold cut; test rows in the fold window with `lag30 <= 21600` scored with `x = clip(pv30/30, 0, 2)` (model) and with realized `vnew` (oracle). Folds: cut 2026-12-01 → test to 12-12; cut 2026-12-13 → test to 12-25. Paired Brier difference vs the training base rate, `se = sqrt(G/(G-1) * sum((D_g - n_g*dbar)^2)) / N` over games |
| 3.5, 3.7, 3.8 | `casc.jsonl` + `../CLA-053_scripts/nba_panel_box.jsonl` | Join on game id + lower-cased letters of the player name; keep covered rows. Hit, mean `cp`, mean ask and `hit - cp` with the same game-clustered error, by side and class (`pv30` 0, under 24, 24+), by market, for `opv30 >= 24`, and mean `am - pm` per player-game by class |
| 3.9 NFL | `cat data/raw/nfl_v4/injuries_current_2026*Z.json` | Same extraction with `.athlete.position.abbreviation`; per player sort by snapshot and count status changes |
| 3.9 NHL | `cat research/nhl/near_tip/nhl_near_tip_2026-12-1*.json research/nhl/near_tip/nhl_near_tip_2026-12-2*.json` | Games where both goalie records are objects: status pairs, `goalie_flips`, `late_goalie_flip`, `minutes_to_puck_drop` |
