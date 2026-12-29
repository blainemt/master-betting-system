# CLA-223 scripts: NFL-07 first-read target share (shadow prototype)

Written 2026-12-27 (PT). Research only. Report: `../cla-223_implementation_prototype_first_read_target_share.md`.

## What ran and what did not

- **Executed in this session:** the jq programs below (the runner refused `python3`, `duckdb` and every gzip reader). They are the working prototype. Each is one line with no apostrophes because the runner also refuses `jq -f` and multi-line programs; paste the body inline.
- **Not executed:** `first_read_target_share.py` and `test_first_read_target_share.py`. They are a line-for-line Python port of programs S1, B1 and C1; the tests assert the numbers the jq programs printed on the same fixtures. Run the tests before using the port.

```
python3 -m pytest -q -p no:cacheprovider research/claude_architect/reports/CLA-223_scripts/test_first_read_target_share.py
```

## Files

| File | Rows | What it is |
|---|---:|---|
| `first_read_target_share.py` | | Python reference port: twins, band lookup, charted first-read shares, shadow rows, validator, CLI (`band-table`, `shadow`). `PROMOTED = False`. Not executed here. |
| `test_first_read_target_share.py` | | 19 test functions (27 cases with parameters). Not executed here. |
| `band_table.json` | 32 cells | Rung hit rates by market, position and target-share band (28 band cells plus 4 position rows), shrunk with 30 pseudo-rows; trained on all 18,726 panel rows through week code 202616 |
| `shadow_nfl07_upcoming.jsonl` | 139 | Shadow rows for the 10 week-16 games that had not kicked off at 2026-12-27 13:36 UTC |
| `roster_latest.jsonl` | 515 | Line 1 is a summary; then week-16 WR/TE roster rows (`pid`, `tm`, `status`, `espn`) |
| `wf_band.jsonl` | 14,854 | Walk-forward rows for test seasons 2023-2026: twins, `y`, control `p2`, band probability `pb` (table fitted on earlier seasons only) |
| `wf_band_summary.jsonl` | 14 | Per market and rung: n, hit rate, mean `pb`, mean `p2`, Brier `pb`, Brier `p2`, difference, week-clustered SE, clusters, then the 0.90+ sets (`Yb`/`Y2` = YES under band / control, `Nb`/`N2` = NO) as [label, n, hit, mean probability] |
| `wf_flags.jsonl` | 64 | Flags as written. [cell, flag, flagged n, hit, rated, gap, unflagged n, hit, rated, gap, gap difference, SE, t] |
| `wf_disagree.jsonl` | 12 | Control rates a leg 0.90+ and the band rates it under 0.85 / 0.90. Same columns plus Brier of min(control, band) and of control |
| `tests/fixture_pg.jsonl`, `fixture_sched.jsonl`, `fixture_roster.jsonl` | 49, 3, 4 | Synthetic team AAA, weeks 1-9, with a planted week-9 leak, a final game and a past kickoff |
| `tests/fixture_ftn_targets.jsonl` | 70 | Synthetic charted targets (4 games) in the section 6 contract |
| `tests/expected_shadow_fixture.jsonl` | 5 | Output of S1 on the fixture (golden values) |
| `tests/expected_charted_fixture.jsonl` | 4 | Output of C1 on the fixture (golden values) |

Inputs reused: `../CLA-133_scripts/fr.jsonl` (panel with twins and the CLA-081 walk-forward `p2`), `../CLA-066_scripts/pg.jsonl` (player-games through four week-16 games), `../CLA-221_scripts/sched_2026w16.jsonl`, `../CLA-218_scripts/shadow_nfl02_upcoming.jsonl` (ESPN event ids), `data/_guardian_backfill/2026-12-26/nfl/roster_weekly_2026.csv`.

## Golden values (2026-12-27 run)

- Panel: 18,726 rows with twins (9,363 per market); test seasons 2023-2026 hold 7,427 player-games per market in 70 season-weeks.
- Brier at 2+ receptions: band 0.1492, control 0.1446, position base rate 0.1663, pool-share band 0.1494.
- Brier at 15+ yards: band 0.1569, control 0.1524, position base rate 0.1718, pool-share band 0.1569.
- Band-rated 0.90+ YES legs: 2+ receptions 1,870 legs hit 92.67% (rated 92.55%); 15+ yards 1,581 legs hit 91.90% (rated 91.67%).
- Deep-role flag on NO 100+ yards: 413 flagged legs hit 90.07% (rated 94.25%), 4,618 unflagged hit 97.14% (rated 96.83%), difference -4.48 points, SE 1.53.
- Shadow file: 139 rows, 10 games, 79 `OK_TWIN_ONLY`, 54 `OUT_OF_PANEL`, 6 `NO_HISTORY`, 37 keys per row, 0 rows breaking an inert-field rule.
- Fixture: W1 `ts` 0.4188, `fra_twin` 0.4571, `ays` 0.5079, trend -0.0485, band 6, flags ALPHA + FADING + DEEP_ROLE; charted W1 `fr_share` 0.6667, team first reads 36.

## Programs

Paths are relative to the repository root. `R` stands for `research/claude_architect/reports`.

### R1. Roster extract

```
grep -E "^2026,[A-Z]+,(WR|TE)," data/_guardian_backfill/2026-12-26/nfl/roster_weekly_2026.csv | jq -R -c 'gsub("\"[^\"]*\""; "") | split(",") | select(.[26] == "REG") | {src: "ro", pid: .[13], tm: .[1], pos: .[2], status: .[5], nm: .[6], espn: .[14], wk: (.[25] | tonumber)}' | jq -s -c '(map(.wk) | max) as $mx | {mx: $mx, byweek: (group_by(.wk) | map([.[0].wk, length]) | .[-3:]), status: (map(select(.wk == $mx)) | group_by(.status) | map([.[0].status, length]))}, (map(select(.wk == $mx))[])' > R/CLA-223_scripts/roster_latest.jsonl
```

### B1. Band table (all panel rows)

```
jq -s -c 'def band: if . < 0.10 then 0 elif . < 0.13 then 1 elif . < 0.16 then 2 elif . < 0.19 then 3 elif . < 0.22 then 4 elif . < 0.26 then 5 else 6 end; (map(select(.tw != null))) as $D | (reduce $D[] as $r ({}; ($r.mk + "|" + $r.k + "|" + ($r.tw.ts | band | tostring)) as $c | ($r.mk + "|" + $r.k) as $c2 | reduce ($c, $c2) as $key (.; .[$key] = ((.[$key] // [0,0,0,0,0,0,0,0]) | [.[0] + 1] + [range(0; 7) as $j | .[$j + 1] + $r.y[$j]])))) as $T | {schema: "cla223.band_table.v1", cuts: [0.10,0.13,0.16,0.19,0.22,0.26], k_shrink: 30, rungs: {recy: [15,25,40,50,75,100,125], rec: [2,3,4,5,6,8,10]}, trained_through: ($D | map(.s * 100 + .w) | max), n_rows: ($D | length), cells: ($T | to_entries | map(.key as $k | .value as $v | ($k | split("|")) as $parts | (if ($parts | length) == 3 then $T[$parts[0] + "|" + $parts[1]] else $v end) as $p | {key: $k, value: {n: $v[0], p: [range(0; 7) as $j | (($v[$j + 1] + 30 * ($p[$j + 1] / $p[0])) / ($v[0] + 30)) | . * 10000 | round / 10000]}}) | from_entries)}' R/CLA-133_scripts/fr.jsonl > R/CLA-223_scripts/band_table.json
```

### W1. Walk-forward band probabilities (`wf_band.jsonl`)

For each test season the table is rebuilt from earlier seasons only.

```
jq -s -c 'def band: if . < 0.10 then 0 elif . < 0.13 then 1 elif . < 0.16 then 2 elif . < 0.19 then 3 elif . < 0.22 then 4 elif . < 0.26 then 5 else 6 end; (map(select(.tw != null))) as $D | (2023, 2024, 2025, 2026) as $S | ("recy", "rec") as $MK | ($D | map(select(.mk == $MK and .s < $S))) as $tr | (reduce $tr[] as $r ({}; ($r.k + "|" + ($r.tw.ts | band | tostring)) as $c | .[$c] = ((.[$c] // [0,0,0,0,0,0,0,0]) | [.[0] + 1] + [range(0; 7) as $j | .[$j + 1] + $r.y[$j]]) | ($r.k) as $c2 | .[$c2] = ((.[$c2] // [0,0,0,0,0,0,0,0]) | [.[0] + 1] + [range(0; 7) as $j | .[$j + 1] + $r.y[$j]]))) as $T | $D[] | select(.mk == $MK and .s == $S) | . as $r | ($T[$r.k + "|" + ($r.tw.ts | band | tostring)] // [0,0,0,0,0,0,0,0]) as $c | $T[$r.k] as $p | {mk: $MK, s: $S, w: ($r.s * 100 + $r.w), g: $r.g, pid: $r.pid, k: $r.k, b: ($r.tw.ts | band), ts: $r.tw.ts, fra: $r.tw.fra, ays: $r.tw.ays, lead: $r.tw.lead, tssd: $r.tw.tssd, ts3: $r.tw.ts3, n: $r.tw.n, y: $r.y, p2: $r.p2, pb: [range(0; 7) as $j | (($c[$j + 1] + 30 * ($p[$j + 1] / $p[0])) / ($c[0] + 30))]}' R/CLA-133_scripts/fr.jsonl > R/CLA-223_scripts/wf_band.jsonl
```

### W3. Flags as written (`wf_flags.jsonl`)

Cells are legs the control rates 0.90+ (floors F2, F3, F15, F25; NO ceilings C6, C8, C75, C100) and breakout candidates rated 0.15+ (B8, B100). The standard error of the gap difference clusters on season-week.

```
jq -s -c 'def sq: . * .; def r4: (. * 10000 | round / 10000); def fl: [(.fra >= 0.274 and .lead >= 0.5), (.ts < 0.10), ((.tssd / (.ts + 0.0001)) >= 0.484), ((.ts3 - .ts) <= (0 - 0.043)), ((.ts3 - .ts) >= 0.05), (.k == "WR" and (.ays // 0) >= 0.30), (.n < 8)]; ["ALPHA","THIN","VOLATILE","FADING","RISING","DEEP_ROLE","SHORT_WINDOW"] as $FN | [["F2","rec",0,1,0.9],["F3","rec",1,1,0.9],["F15","recy",0,1,0.9],["F25","recy",1,1,0.9],["C6","rec",4,0,0.9],["C8","rec",5,0,0.9],["C75","recy",4,0,0.9],["C100","recy",5,0,0.9],["B8","rec",5,1,0.15],["B100","recy",5,1,0.15]] as $CELLS | . as $D | $CELLS[] as $c | ($D | map(select(.mk == $c[1]) | . as $r | (if $c[3] == 1 then {p: $r.p2[$c[2]], y: $r.y[$c[2]]} else {p: (1 - $r.p2[$c[2]]), y: (1 - $r.y[$c[2]])} end) as $q | select($q.p >= $c[4]) | {w: $r.w, e: ($q.y - $q.p), y: $q.y, p: $q.p, f: ($r | fl)})) as $L | range(0; 7) as $i | ($L | map(select(.f[$i]))) as $F | ($L | map(select(.f[$i] | not))) as $U | ($F | length) as $nf | ($U | length) as $nu | select($nf > 0 and $nu > 0) | (($F | map(.e) | add) / $nf) as $mf | (($U | map(.e) | add) / $nu) as $mu | ($L | group_by(.w) | map((map(select(.f[$i]) | .e - $mf) | add // 0) as $a | (map(select(.f[$i] | not) | .e - $mu) | add // 0) as $b | (($a / $nf) - ($b / $nu)) | sq)) as $V | ($V | length) as $C | ((($C / ($C - 1)) * ($V | add)) | sqrt) as $se | [$c[0], $FN[$i], $nf, (($F | map(.y) | add) / $nf | r4), (($F | map(.p) | add) / $nf | r4), ($mf | r4), $nu, (($U | map(.y) | add) / $nu | r4), (($U | map(.p) | add) / $nu | r4), ($mu | r4), (($mf - $mu) | r4), ($se | r4), ((($mf - $mu) / $se) | . * 100 | round / 100)]' R/CLA-223_scripts/wf_band.jsonl > R/CLA-223_scripts/wf_flags.jsonl
```

W2 (`wf_band_summary.jsonl`) and W4 (`wf_disagree.jsonl`) use the same input and the same clustered formula; W2 replaces the flag split with Brier differences `(pb - y)^2 - (p2 - y)^2` summed by week, W4 replaces the flag vector with `[band-side probability < 0.85, < 0.90]`.

### S1. Shadow rows (`shadow_nfl07_upcoming.jsonl`)

Input order does not matter; rows are routed by a field only one file has. For the fixture run, replace the first, second and fourth files with the three `tests/fixture_*.jsonl` files and drop the fifth.

```
cat R/CLA-066_scripts/pg.jsonl R/CLA-221_scripts/sched_2026w16.jsonl R/CLA-223_scripts/band_table.json R/CLA-223_scripts/roster_latest.jsonl R/CLA-218_scripts/shadow_nfl02_upcoming.jsonl | jq -c -n 'def sm(f): map(f) | add // 0; def sd: if length == 0 then null else (add / length) as $m | ((map((. - $m) * (. - $m)) | add) / length | sqrt) end; def bnd($c): . as $v | ($c | map(select(. <= $v)) | length); def kc: if . == "JAX" then "JAC" elif . == "LA" then "LAR" else . end; def r4: if . == null then null else (. * 10000 | round / 10000) end; (reduce inputs as $r ({pg: [], sc: [], bt: null, ro: {}, ev: {}}; if ($r | has("st")) then (if $r.st == "REG" and $r.s >= 2025 then .pg += [$r] else . end) elif ($r | has("schema_version")) then .ev[$r.game_id] = $r.espn_event_id elif ($r | has("gametime_et")) then .sc += [$r] elif ($r | has("cuts")) then .bt = $r elif ($r.src == "ro") then .ro[$r.pid] = $r else . end)) as $X | ($X.pg | group_by(.g + "|" + .tm) | map({key: (.[0].g + "|" + .[0].tm), value: {at: sm(.tgt), wt: (map(select(.pos == "WR" or .pos == "TE")) | sm(.tgt)), rb: (map(select(.pos == "RB")) | sm(.tgt)), ay: (map(select(.pos == "WR" or .pos == "TE")) | sm(.ray)), mx: (map(.tgt) | max)}}) | from_entries) as $TG | ($X.pg | map(select(.pos == "WR" or .pos == "TE")) | group_by(.pid) | map({key: .[0].pid, value: (map({t: (.s * 100 + .w), s, g, tm, tgt, ray, nm, pos}) | sort_by(.t))}) | from_entries) as $H | ($X.pg | group_by(.tm) | map({key: .[0].tm, value: (map({t: (.s * 100 + .w), g}) | unique_by(.t) | sort_by(.t))}) | from_entries) as $TL | (now | floor) as $now | $X.sc[] | select(.final == false) | . as $gm | ((($gm.gameday + "T" + $gm.gametime_et + ":00Z") | fromdateiso8601) + 18000) as $ko | select($ko > $now) | ($gm.s * 100 + $gm.w) as $t | ({tm: $gm.away, opp: $gm.home, ha: "away"}, {tm: $gm.home, opp: $gm.away, ha: "home"}) as $side | (($TL[$side.tm] // []) | map(select(.t < $t)) | .[-2:] | map(.g)) as $last2 | ($H | to_entries[]) as $e | ($e.value | map(select(.t < $t))) as $prior | select(($prior | length) > 0) | $prior[-1] as $lr | select($lr.tm == $side.tm and any($last2[]; . == $lr.g)) | ($prior | map(select(.s >= $gm.s - 1)) | .[-8:] | map(. + {tg: $TG[.g + "|" + .tm]}) | map(select(.tg.at > 0 and .tg.wt > 0))) as $h | ($h | length) as $n | ($h | sm(.tgt)) as $pt | ($h | sm(.tg.at)) as $T | ($h | sm(.tg.wt)) as $W | ($h | sm(.tg.ay)) as $A | ($h[-3:]) as $h3 | ($h[-4:]) as $h4 | (if $n >= 4 and $T > 0 and $W > 0 then {ts: ($pt / $T), fra: ($pt / $W), ays: (if $A > 0 then (($h | sm(.ray)) / $A) else null end), rbsh: (($h | sm(.tg.rb)) / $T), tsmin: ($h | map(.tgt / .tg.at) | min), tssd: ($h | map(.tgt / .tg.at) | sd), lead: (($h | map(select(.tgt == .tg.mx)) | length) / $n), ts3: (($h3 | sm(.tgt)) / ($h3 | sm(.tg.at))), l4: (($h4 | sm(.tgt)) / 4)} else null end) as $tw | $lr.pos as $pos | (if $tw != null and $tw.l4 >= 3 then true else false end) as $elig | (if $tw != null then ($tw.ts | bnd($X.bt.cuts)) else null end) as $b | (if $elig then $X.bt.cells["rec|" + $pos + "|" + ($b | tostring)] else null end) as $cr | (if $elig then $X.bt.cells["recy|" + $pos + "|" + ($b | tostring)] else null end) as $cy | $X.ro[$e.key] as $ro | {schema_version: "cla223.nfl07.v1", feature_set: "nfl07_first_read_target_share", mode: "shadow", generated_at_utc: ($now | todate), sport: "NFL", game_id: $gm.g, season: $gm.s, week: $gm.w, gameday: $gm.gameday, kickoff_et: $gm.gametime_et, kickoff_utc: ($ko | todate), espn_event_id: ($X.ev[$gm.g] // null), kalshi_teams: (($gm.away | kc) + ($gm.home | kc)), team: $side.tm, opponent: $side.opp, home_away: $side.ha, player_id: $e.key, player_name: $lr.nm, player_key: ($lr.nm | ascii_downcase | gsub("[^a-z]"; "")), position: $pos, roster_status: ($ro.status // null), status: (if $tw == null then "NO_HISTORY" elif $elig then "OK_TWIN_ONLY" else "OUT_OF_PANEL" end), first_read_tier: (if $tw == null then "none" else "twin_only" end), asof_through_week_code: ($prior[-1].t), window_games: $n, window_targets: $pt, window_team_targets: $T, features: {fr_share: null, fr_rate: null, fr_targets: null, team_fr_targets: null, read2_share: null, checkdown_share: null, designed_share: null, scramble_share: null, fr_per_route: null, charted_coverage: null, ts: ($tw.ts | r4), fra_twin: ($tw.fra | r4), ays: ($tw.ays | r4), lead: ($tw.lead | r4), ts3: ($tw.ts3 | r4), ts_trend: (if $tw != null then (($tw.ts3 - $tw.ts) | r4) else null end), ts_cv: (if $tw != null then (($tw.tssd / ($tw.ts + 0.0001)) | r4) else null end), ts_min: ($tw.tsmin | r4), team_rb_share: ($tw.rbsh | r4), last4_targets_avg: ($tw.l4 | r4), ts_band: $b}, p_twin: (if $elig then {rec2_yes: $cr.p[0], rec3_yes: $cr.p[1], rec4_yes: $cr.p[2], recy15_yes: $cy.p[0], recy25_yes: $cy.p[1], recy40_yes: $cy.p[2], rec6_no: ((1 - $cr.p[4]) | r4), rec8_no: ((1 - $cr.p[5]) | r4), recy75_no: ((1 - $cy.p[4]) | r4), recy100_no: ((1 - $cy.p[5]) | r4)} else null end), p_twin_cell_n: ($cr.n // null), flags: ((if $tw == null then [] else [(if $tw.fra >= 0.274 and $tw.lead >= 0.5 then "FR_TWIN_ALPHA" else empty end), (if $tw.ts < 0.10 then "FR_TWIN_THIN_SHARE" else empty end), (if ($tw.tssd / ($tw.ts + 0.0001)) >= 0.484 then "FR_TWIN_VOLATILE" else empty end), (if ($tw.ts3 - $tw.ts) <= (0 - 0.043) then "FR_TWIN_FADING" else empty end), (if ($tw.ts3 - $tw.ts) >= 0.05 then "FR_TWIN_RISING" else empty end), (if $pos == "WR" and ($tw.ays // 0) >= 0.30 then "FR_TWIN_DEEP_ROLE" else empty end), (if $n < 8 then "FR_TWIN_SHORT_WINDOW" else empty end)] end) + (if $ro == null or $ro.status != "ACT" or $ro.tm != $side.tm then ["ROSTER_NOT_ACTIVE"] else [] end)), applies_to: ["wr_te_receptions", "wr_te_receiving_yards"], promoted: false, action: "NONE", leg_adjust_pp: 0, max_stake_change_usd: 0, notes: "shadow only; twin is a box-score stand-in, not a charted first read"}' > R/CLA-223_scripts/shadow_nfl07_upcoming.jsonl
```

Validation one-liner (expects `bad` 0 and `keys` [37]):

```
jq -s -c '{rows: length, bad: (map(select(.promoted != false or .action != "NONE" or .leg_adjust_pp != 0 or .max_stake_change_usd != 0 or .sport != "NFL")) | length), keys: (map(keys | length) | unique)}' R/CLA-223_scripts/shadow_nfl07_upcoming.jsonl
```

### C1. Charted first-read shares (fixture only; no charted file is readable)

```
jq -s -c 'def cls: if .is_screen_pass == 1 then "des" elif .read_thrown == "1" then "fr" elif .read_thrown == "2" then "r2" elif .read_thrown == "CHK" then "chk" elif .read_thrown == "SD" then "sd" elif .read_thrown == "DES" then "des" else "unk" end; def r4: (. * 10000 | round / 10000); def shr($a; $b): if ($b // 0) > 0 then ((($a // 0) / $b) | r4) else null end; 202605 as $t | (map(select(.src == "ftn" and (.s * 100 + .w) < $t) | . + {c: cls})) as $P | ($P | group_by(.tm) | map({key: .[0].tm, value: (group_by(.c) | map({key: .[0].c, value: length}) | from_entries)}) | from_entries) as $TM | $P | group_by(.receiver_id)[] | . as $x | $TM[$x[0].tm] as $tm | ($x | group_by(.c) | map({key: .[0].c, value: length}) | from_entries) as $c | ($x | length) as $n | {receiver_id: $x[0].receiver_id, pos: $x[0].pos, targets: $n, fr_targets: ($c.fr // 0), team_fr_targets: ($tm.fr // 0), fr_share: shr($c.fr; $tm.fr), fr_rate: ((($c.fr // 0) / $n) | r4), read2_share: shr($c.r2; $tm.r2), checkdown_share: shr($c.chk; $tm.chk), designed_share: shr($c.des; $tm.des), scramble_share: shr($c.sd; $tm.sd), charted_coverage: ((($n - ($c.unk // 0)) / $n) | r4)}' R/CLA-223_scripts/tests/fixture_ftn_targets.jsonl
```

## Traps

- S1 converts Eastern kickoff to UTC with a fixed +5 hours. That is right from the first Sunday of November to the second Sunday of March and one hour late in September and October. The Python port uses the `America/New_York` zone.
- S1 keeps only 2025 and 2026 player rows (`.s >= 2025`); change the constant each season. The Python port uses "this or the previous season" from the schedule row.
- `pg.jsonl` has a row only when a player recorded a target, carry or pass attempt, so a dressed receiver with no target is missing. Window shares are therefore slightly high and hit rates are upper bounds.
- A roster row says `ACT` for a player who is on the 53 but may still be a game-day inactive. `ROSTER_NOT_ACTIVE` catches reserve, practice-squad and released players only.
- The band table has 95 tight-end rows in band 6; that cell is not monotone at 75+ yards (0.193 against 0.238 for band 5).
- `player_key` is letters only and keeps suffixes ("gammathreejr"). The Dabble builder should apply its own `norm()` to `player_name` instead.
- A jq field named with the bare word that the shell uses for its variable table is refused by the runner; none is used here.
