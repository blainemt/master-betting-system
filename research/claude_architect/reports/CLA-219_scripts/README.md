# CLA-219 scripts: NFL-03 catchable target rate (shadow prototype)

Written 2026-12-27 (PT). Research only. Report: `../cla-219_implementation_prototype_catchable_target_rate.md`.

## What ran and what did not

- **Ran here:** the `jq` programs below (P0–P9), one line each, from the repository root. Every number in the report comes from them.
- **Did not run here:** `catchable_target_rate.py` and `test_catchable_target_rate.py`. The runner refused `python3` in this session. The Python restates the `jq` programs and its tests assert the `jq` run's values. Run the tests before using it:

```
python3 -m pytest -q research/claude_architect/reports/CLA-219_scripts/test_catchable_target_rate.py
python3 research/claude_architect/reports/CLA-219_scripts/test_catchable_target_rate.py     # same tests, no pytest
```

## Files

| File | Rows | What it is | Built by |
|---|---:|---|---|
| `catchable_target_rate.py` | | Prototype module and CLI (`text`, `build`, `shadow`). Standard library only. `PROMOTED = False`. Not executed. | hand |
| `test_catchable_target_rate.py` | 20 tests | Unit tests with golden values from the `jq` run. Not executed. | hand |
| `tests_text_fixtures.jsonl` | 13 | Play-text fixtures (`case`, `text`, `want`). The `jq` classifier passes 13 of 13. | earlier attempt, kept |
| `gm_v2.jsonl` | 1,631 | Regular-season games 2021–2026: date, Eastern kickoff, scores, closing spread and total, starter ids | P0 |
| `tx_plays_v2.jsonl` | 13 + 5,077 | Fixture results (`kind: fx`) and classified passes (`kind: pl`) from 81 ESPN summaries, weeks 7–16 of 2026 | P1 |
| `tx_rg_v2.jsonl` | 1,282 | Text targets per receiver-game with box-score targets and receptions beside them | P5 |
| `tx_twin_tests.json` | 1 | Text-twin league shares, persistence, 2026 leg cells | P6 |
| `feat_v2.jsonl` | 2,741 | As-of box twin for every WR/TE player-game of 2026 (through week 16 where the weekly file has it) | P8 |
| `wf_legs_v2.jsonl` | 30,564 | Walk-forward legs 2023–2026 with the flags (walk-forward cuts `h3`, `prof`; fixed cuts `h3f`, `proff`; `qc`) | P2 |
| `wf_flag_cells.jsonl` | 24 | Hit rate, calibration, Brier and contrasts per flag | P3 |
| `real_legs_flags.json` | 1 | Flags joined to 137 placed Kalshi NFL receiving legs | P9 |
| `shadow_nfl03_week16.jsonl` | 146 | Shadow rows, schema `cla219.nfl03.v1`, for the 10 week-16 games not kicked off at 13:36 UTC Dec 27 | P7 |
| `pg219.jsonl` | 9,678 | Weekly player rows 2025–2026 (QB, WR, TE, RB). **Earlier attempt, no program on file.** Used as input to P5, P7, P8; checked indirectly (below). | earlier attempt |
| `gm219.jsonl`, `gm_all.jsonl`, `feat219.jsonl`, `wf_legs219.jsonl`, `tx_plays.jsonl`, `tx_games.jsonl`, `tx_asof.jsonl` | | **Earlier attempt, no program on file.** Not used for any reported number. Reproduced as noted below; safe to delete. | earlier attempt |

## Reproduction checks against the earlier attempt and against CLA-129

An earlier run of this brief stopped after writing extracts, with no report and no programs. I rebuilt each one from a recorded program and compared.

| Check | Result |
|---|---|
| `gm_v2.jsonl` vs `gm_all.jsonl` | 1,631 of 1,631 games, 0 starter-id mismatches |
| `wf_legs_v2.jsonl` vs `wf_legs219.jsonl` | 30,564 legs both; region counts identical; fixed-cut note counts identical (2,979 / 1,538 / 4,512 / 314) |
| `feat_v2.jsonl` vs `feat219.jsonl` (`hist` rows) | 2,741 of 2,741 matched; largest catch-heat difference 0; 0 third, eligibility or QB-change mismatches |
| `feat_v2.jsonl` vs CLA-129 `j3.jsonl` (an independent extract of the weekly file) | 1,634 of 1,634 player-games; largest catch-heat difference 7e-18; 0 third or QB-change mismatches; 17 `j3` rows are not eligible under this build's rule |
| `shadow_nfl03_week16.jsonl` vs `feat219.jsonl` (`slate` rows) | 146 of 146 matched (the earlier file has 8 more players); largest difference 5e-6 (rounding); 0 third mismatches |
| `tx_plays_v2.jsonl` vs `tx_plays.jsonl` | 5,077 vs 5,087 plays; the earlier file has a 19-play `AMB` class this classifier does not use. Not identical; only the v2 file is used. |

The `j3` agreement is the check on `pg219.jsonl`: two separate pulls of the weekly file give the same features on every overlapping player-game.

## Golden values (2026-12-27 run)

- Classifier: 13 of 13 fixtures. 81 games: CMP 3,213; PD 594; CLEAN 787; HIT 152; INT 141; NOTGT 190.
- Text vs box: 1,226 receiver-games matched; target count equal in 1,218; completions equal in 1,217; 4,744 text targets vs 4,744 box targets.
- Text league uncatchable-like share (CLEAN + HIT over targeted): 939 of 4,886 = 19.2%; deep 317 of 941, short 622 of 3,945.
- Text persistence (team as-of rate vs next game, 83 team-games): r = −0.02.
- Walk-forward legs: F90 3,293; C90 13,880; B4 8,284; B5 5,107; 70 season-weeks.
- Week-16 rows: 146 (OK 81, LOW_VOLUME 58, NO_HISTORY 7); cold 28, mid 29, hot 24; profile flag 31; `feature_max_week` ≤ 202615 on every row.
- Row used in the unit tests: Chris Godwin Jr., week 16: tgt8 34, rec8 22, air8 185, tgt16 70, rec16 54, air16 337 → croe8 −0.01173, croe16 0.00474, heat −0.01648, cr8 0.64437, cold.
- Real legs: 137 unique, 111 joined, regrade equals ledger result on 111 of 111.

## Programs

All paths are from the repository root. `R=research/claude_architect/reports` and `D=$R/CLA-219_scripts` are shorthand for reading; the runner refuses shell variables, so the paths were typed in full. Each program is one line with no apostrophes.

### P0. Game table

```
jq -R -s -c 'split("\n") | map(select(length > 0)) | (.[0] | split(",")) as $h | (reduce range(0; $h | length) as $i ({}; .[$h[$i]] = $i)) as $ix | .[1:][] | split(",") | . as $r | select(($r[$ix.season] | tonumber) >= 2021 and $r[$ix.game_type] == "REG") | {kind: "gm", g: $r[$ix.game_id], s: ($r[$ix.season] | tonumber), w: ($r[$ix.week] | tonumber), day: $r[$ix.gameday], time: $r[$ix.gametime], away: $r[$ix.away_team], home: $r[$ix.home_team], as: ($r[$ix.away_score] | tonumber? // null), hs: ($r[$ix.home_score] | tonumber? // null), sp: ($r[$ix.spread_line] | tonumber? // null), tot: ($r[$ix.total_line] | tonumber? // null), aqb: $r[$ix.away_qb_id], hqb: $r[$ix.home_qb_id]}' data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv > $D/gm_v2.jsonl
```

### P1. Play-text classifier (fixtures and 81 games in one pass)

```
cat $D/tests_text_fixtures.jsonl data/raw/grading/espn_nfl_*.json | jq -c 'def nm: "[A-Z][a-z]{0,2}\\.(?:St\\. )?[A-Z][A-Za-z\\x27\\-]+"; def cls($text): ($text | split("TWO-POINT CONVERSION")[0]) as $t | if ($t | test("No Play|spiked")) then null elif ($t | test(" pass ") | not) then null else (($t | capture("(?<q>[A-Z][a-z]{0,2}\\.[A-Za-z\\x27\\-]+) pass ")? | .q) // null) as $q | (($t | capture(" pass (?:incomplete )?(?<d>short|deep)")? | .d) // null) as $dep | (if ($t | test("INTERCEPTED")) then {cls: "INT", r: (($t | capture("intended for (?<r>" + nm + ")")? | .r) // null)} elif ($t | test(" pass incomplete")) then (($t | capture(" pass incomplete(?: short| deep)?(?: left| middle| right)? to (?<r>" + nm + ")(?<rest>.*)")?) // null) as $m | if $m == null then {cls: "NOTGT", r: null} elif ($m.rest | test("^ \\(")) then {cls: "PD", r: $m.r} elif ($m.rest | test("^ \\[")) then {cls: "HIT", r: $m.r} else {cls: "CLEAN", r: $m.r} end else (($t | capture(" pass(?: short| deep)?(?: left| middle| right)? to (?<r>" + nm + ")")?) // null) as $m | if $m == null then null else {cls: "CMP", r: $m.r} end end) as $c | if $c == null then null else $c + {q: $q, dep: $dep, r: (if $c.r == null then null else ($c.r | gsub(" "; "")) end)} end end; if has("case") then {kind: "fx", case, got: (cls(.text) | if . == null then null else {cls, r} end), want} else (.header.id) as $id | (.header.week) as $wk | .drives.previous[]? | ((.team.abbreviation) | if . == "WSH" then "WAS" elif . == "LAR" then "LA" else . end) as $tm | .plays[]? | select(.text != null) | cls(.text) | select(. != null) | {kind: "pl", id: $id, wk: $wk, tm: $tm, q, r, dep, cls} end' > $D/tx_plays_v2.jsonl
```

### P5. Receiver-game text counts joined to the box

```
cat $D/tx_plays_v2.jsonl $D/pg219.jsonl | jq -s -c 'def k1: (.[0:1] + "." + (split(".")[1:] | join("."))); def sn: (split(" ")) as $p | ($p[0][0:1] + "." + ($p[1:] | map(select(test("^(Jr\\.?|Sr\\.?|II|III|IV|V)$") | not)) | join(""))); (map(select(.kind == "pl" and .r != null))) as $P | (reduce (.[] | select(.pid != null and .s == 2026 and .tgt > 0)) as $b ({}; .[($b.w | tostring) + "|" + $b.tm + "|" + ($b.nm | sn)] = {pid: $b.pid, pos: $b.pos, tgt: $b.tgt, rec: $b.rec, recy: $b.recy})) as $BX | $P | group_by([.wk, .tm, (.r | k1)]) | .[] | (.[0].wk | tostring) as $w | (.[0].r | k1) as $r | $BX[$w + "|" + .[0].tm + "|" + $r] as $b | {kind: "rg", id: .[0].id, wk: .[0].wk, tm: .[0].tm, r: $r, pid: ($b.pid // null), pos: ($b.pos // null), n: length, cmp: (map(select(.cls == "CMP")) | length), pd: (map(select(.cls == "PD")) | length), clean: (map(select(.cls == "CLEAN")) | length), hit: (map(select(.cls == "HIT")) | length), itc: (map(select(.cls == "INT")) | length), deep: (map(select(.dep == "deep")) | length), tgt_box: ($b.tgt // null), rec_box: ($b.rec // null)}' > $D/tx_rg_v2.jsonl
```

Unmatched rows (56, 142 targets) are mostly week-16 games played after the weekly file was pulled (35 rows, 108 targets) and name-key misses.

### P2. Walk-forward legs with flags

Inputs: `gm_v2.jsonl`, `$R/CLA-066_scripts/pg.jsonl` (previous game's main passer), `$R/CLA-129_scripts/j3.jsonl` (rung probabilities `p2`, outcomes `y`, `c.croe8`, `c.croe16`, `c.cr8`, built with shrinkage 47 / 195 and rescaled here to 234 / 92).

```
cat $D/gm_v2.jsonl $R/CLA-066_scripts/pg.jsonl $R/CLA-129_scripts/j3.jsonl | jq -s -c 'def terc: sort as $v | ($v | length) as $n | [$v[($n / 3 | floor)], $v[(2 * $n / 3 | floor)]]; (reduce (.[] | select(.kind == "gm")) as $g ({}; .[$g.g + "|" + $g.away] = $g.aqb | .[$g.g + "|" + $g.home] = $g.hqb)) as $ST | (map(select(.st == "REG" and .att != null and .att > 0)) | group_by(.g + "|" + .tm) | map({g: .[0].g, tm: .[0].tm, t: (.[0].s * 100 + .[0].w), qb: (max_by(.att) | .pid)})) as $TG | ($TG | group_by(.tm) | map(sort_by(.t) | . as $a | [range(1; length) | {key: ($a[.].g + "|" + $a[.].tm), value: $a[. - 1].qb}]) | add | from_entries) as $EQB | (map(select(.mk != null and .kind == null) | (if .k == "TE" then [195, 92] else [47, 234] end) as $kk | .heat = ((.c.croe8 * (.c.t8 + $kk[0]) / (.c.t8 + $kk[1])) - (.c.croe16 * (.c.t16 + $kk[0]) / (.c.t16 + $kk[1]))))) as $D | (reduce (2023, 2024, 2025, 2026) as $S ({}; reduce ("WR", "TE") as $k (.; ($D | map(select(.s < $S and .k == $k and .mk == "recy"))) as $tr | .[($S | tostring) + $k] = {h: ($tr | map(.heat) | terc), cr: ($tr | map(.c.cr8) | terc | .[0])}))) as $CUT | {WR: [(0 - 0.0025), 0.0035], TE: [(0 - 0.0084), 0.0027]} as $FH | {WR: 0.619, TE: 0.680} as $FC | $D[] | select(.s >= 2023) | . as $r | $CUT[($r.s | tostring) + $r.k] as $cut | (if $r.heat <= $cut.h[0] then "cold" elif $r.heat >= $cut.h[1] then "hot" else "mid" end) as $h3 | (if $r.heat <= $FH[$r.k][0] then "cold" elif $r.heat >= $FH[$r.k][1] then "hot" else "mid" end) as $h3f | ($ST[$r.g + "|" + $r.tm]) as $st | ($EQB[$r.g + "|" + $r.tm]) as $eq | (if $st == null or $st == "" or $eq == null then null elif $st != $eq then 1 else 0 end) as $qc | ([range(0; 6)] | map(select($r.p2[.] >= 0.9)) | max) as $jf | ([range(2; 7)] | map(select($r.p2[.] <= 0.1)) | min) as $jc | {mk: $r.mk, k: $r.k, s: $r.s, wk: ($r.s * 100 + $r.w), pid: $r.pid, h3: $h3, h3f: $h3f, heat: $r.heat, prof: (if $r.c.cr8 < $cut.cr then 1 else 0 end), proff: (if $r.c.cr8 < $FC[$r.k] then 1 else 0 end), qc: $qc, okqb: $r.c.okqb, adot: $r.z.adot} as $base | ((if $jf != null then {rg: "F90", j: $jf, p: $r.p2[$jf], y: $r.y[$jf]} else empty end), (if $jc != null then {rg: "C90", j: $jc, p: (1 - $r.p2[$jc]), y: (1 - $r.y[$jc])} else empty end), (if $r.p2[4] >= 0.1 and $r.p2[4] <= 0.45 then {rg: "B4", j: 4, p: $r.p2[4], y: $r.y[4]} else empty end), (if $r.p2[5] >= 0.08 and $r.p2[5] <= 0.45 then {rg: "B5", j: 5, p: $r.p2[5], y: $r.y[5]} else empty end)) | . + $base' > $D/wf_legs_v2.jsonl
```

Legs: `F90` YES at the highest rung rated 0.90+; `C90` NO at the lowest rung (index 2 or higher) rated 0.10 or lower, `p` = 1 − rated; `B4` / `B5` YES at 75+ yards or 6+ receptions / 100+ yards or 8+ receptions rated 0.10–0.45 / 0.08–0.45. `h3`, `prof`: cuts from the training seasons before the leg's season. `h3f`, `proff`: the fixed cuts the prototype ships with (fitted on 2022–2025, so in sample for 2023–2025). `qc`: games-file starter differs from the previous game's main passer.

### P3. Flag cells and contrasts

```
jq -s -c 'def r4: (. * 10000 | round / 10000); def cell: (length) as $n | if $n == 0 then null else ((map(.y) | add) / $n) as $h | ((map(.p) | add) / $n) as $p | (group_by(.wk) | map((map(.y - .p) | add) - length * ($h - $p))) as $cl | ($cl | length) as $C | {n: $n, C: $C, p: ($p | r4), hit: ($h | r4), gap: (($h - $p) | r4), se: (if $C > 1 then ((($cl | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n | r4) else null end), brier: ((map((.y - .p) * (.y - .p)) | add) / $n | r4)} end; def contrast(f): (map(select(f))) as $H | (map(select(f | not))) as $O | if (($H | length) < 5 or ($O | length) < 5) then null else (($H | map(.y - .p) | add) / ($H | length)) as $mh | (($O | map(.y - .p) | add) / ($O | length)) as $mo | (group_by(.wk) | map(map(if f then (.y - .p - $mh) / ($H | length) else (0 - (.y - .p - $mo) / ($O | length)) end) | add)) as $ci | ($ci | length) as $C | (($ci | map(. * .) | add) * $C / ($C - 1) | sqrt) as $se | {flag: ($H | cell), rest: ($O | cell), diff: (($mh - $mo) | r4), se: ($se | r4), t: (($mh - $mo) / $se * 100 | round / 100), by_s: (group_by(.s) | map((map(select(f))) as $h | (map(select(f | not))) as $o | [.[0].s, ($h | length), (if ($h | length) > 0 then (($h | map(.y) | add) / ($h | length) | r4) else null end), (if ($h | length) > 0 then (($h | map(.p) | add) / ($h | length) | r4) else null end), ($o | length), (($o | map(.y) | add) / ($o | length) | r4), (($o | map(.p) | add) / ($o | length) | r4)]))} end; . as $A | ({t: "base", v: [("F90", "C90", "B4", "B5") as $rg | ("recy", "rec") as $mk | {rg: $rg, mk: $mk, c: ($A | map(select(.rg == $rg and .mk == $mk)) | cell)}]}, {t: "c90_bands", v: [("recy", "rec") as $mk | {mk: $mk, b9095: ($A | map(select(.rg == "C90" and .mk == $mk and .p < 0.95)) | cell), b95: ($A | map(select(.rg == "C90" and .mk == $mk and .p >= 0.95)) | cell)}]}, (("recy", "rec") as $mk | ($A | map(select(.rg == "C90" and .mk == $mk and .p < 0.95))) as $L | {t: ("cold_wf_" + $mk), v: ($L | contrast(.h3 == "cold"))}, {t: ("cold_fx_" + $mk), v: ($L | contrast(.h3f == "cold"))}, {t: ("prof_wf_" + $mk), v: ($L | contrast(.prof == 1))}, {t: ("prof_fx_" + $mk), v: ($L | contrast(.proff == 1))}), (("recy", "rec") as $mk | ("B4", "B5") as $rg | ($A | map(select(.rg == $rg and .mk == $mk))) as $L | {t: ("hot_wf_" + $mk + "_" + $rg), v: ($L | contrast(.h3 == "hot"))}, {t: ("hot_fx_" + $mk + "_" + $rg), v: ($L | contrast(.h3f == "hot"))}), (("recy", "rec") as $mk | ($A | map(select(.rg == "F90" and .mk == $mk))) as $L | {t: ("qc_" + $mk), v: ($L | contrast(.qc == 1))}, {t: ("okqb0_" + $mk), v: ($L | contrast(.okqb == 0))}))' $D/wf_legs_v2.jsonl > $D/wf_flag_cells.jsonl
```

`by_s` rows: `[season, flagged n, flagged hit, flagged rated, rest n, rest hit, rest rated]`. Cluster = season-week (70). The same `cell` / `contrast` definitions with other selectors gave the floor-heat cells, the 0.95+ ceiling cells and the either-flag contrast in report §5.4 (printed to screen).

### P4. Flag applied as a walk-forward haircut

```
jq -s -c 'def r4: (. * 10000 | round / 10000); def wf(sel; f): (map(select(sel))) as $L | [(2024, 2025, 2026) as $S | ($L | map(select(.s < $S and f))) as $tr | (if ($tr | length) >= 30 then (($tr | map(.y - .p) | add) / ($tr | length)) else 0 end) as $d | {S: $S, d: $d, te: ($L | map(select(.s == $S and f) | ([([.p + $d, 0.999] | min), 0.001] | max) as $q | {wk, e: (((.p - .y) * (.p - .y)) - (($q - .y) * ($q - .y)))}))}] | . as $F | ($F | map(.te[])) as $T | ($T | length) as $N | (($T | map(.e) | add) / $N) as $m | ($T | group_by(.wk) | map((map(.e) | add) - length * $m)) as $cl | ($cl | length) as $C | ((($cl | map(. * .) | add) * $C / ($C - 1) | sqrt) / $N) as $se | {n: $N, C: $C, deltas: ($F | map(.d | r4)), d1e4: ($m * 1000000 | round / 100), se1e4: ($se * 1000000 | round / 100), t: ($m / $se * 100 | round / 100)}; {cold_recy: wf(.rg == "C90" and .mk == "recy" and .p < 0.95; .h3 == "cold"), cold_rec: wf(.rg == "C90" and .mk == "rec" and .p < 0.95; .h3 == "cold"), prof_recy: wf(.rg == "C90" and .mk == "recy" and .p < 0.95; .prof == 1), hot_b5_recy: wf(.rg == "B5" and .mk == "recy"; .h3 == "hot"), hot_b5_rec: wf(.rg == "B5" and .mk == "rec"; .h3 == "hot"), hot_b4_recy: wf(.rg == "B4" and .mk == "recy"; .h3 == "hot"), hot_b4_rec: wf(.rg == "B4" and .mk == "rec"; .h3 == "hot"), qc_recy: wf(.rg == "F90" and .mk == "recy"; .qc == 1), qc_rec: wf(.rg == "F90" and .mk == "rec"; .qc == 1)}' $D/wf_legs_v2.jsonl
```

This listing merges two calls that used the same `wf` definition (the first had the pooled B4 + B5 selector and the quarterback rows, the second the per-rung rows and a both-notes selector); printed to screen, not saved. For each test season 2024–2026 the shift is the mean residual of flagged legs in the earlier test seasons; `d1e4` is Brier(rated) − Brier(rated + shift) on flagged legs ×10⁻⁴ (positive = the haircut helps).

### P6. Text-twin tests

```
cat $D/tx_plays_v2.jsonl $D/tx_rg_v2.jsonl $R/CLA-129_scripts/j3.jsonl | jq -s -c 'def sm(f): map(f) | add // 0; def r4: (. * 10000 | round / 10000); def cell: (length) as $n | if $n == 0 then null else ((map(.y) | add) / $n) as $h | ((map(.p) | add) / $n) as $p | [$n, ($p | r4), ($h | r4), ((map((.y - .p) * (.y - .p)) | add) / $n | r4)] end; def contrast(f): (map(select(f))) as $H | (map(select(f | not))) as $O | if (($H | length) < 5 or ($O | length) < 5) then null else (($H | map(.y - .p) | add) / ($H | length)) as $mh | (($O | map(.y - .p) | add) / ($O | length)) as $mo | (group_by(.wk) | map(map(if f then (.y - .p - $mh) / ($H | length) else (0 - (.y - .p - $mo) / ($O | length)) end) | add)) as $ci | ($ci | length) as $C | (($ci | map(. * .) | add) * $C / ($C - 1) | sqrt) as $se | {hi: ($H | cell), lo: ($O | cell), diff: (($mh - $mo) | r4), se: ($se | r4), t: (($mh - $mo) / $se * 100 | round / 100)} end; (map(select(.kind == "pl" and .r != null))) as $P | ($P | group_by([.tm, .wk]) | map({tm: .[0].tm, wk: .[0].wk, n: length, u: (map(select(.cls == "CLEAN" or .cls == "HIT")) | length)})) as $TW | (map(select(.kind == "rg" and .pid != null))) as $RG | (reduce range(8; 18) as $w ({}; ($TW | map(select(.wk < $w))) as $h | .[$w | tostring] = (if ($h | sm(.n)) > 0 then (($h | sm(.u)) / ($h | sm(.n))) else null end))) as $LG | ($TW | map(. as $g | select($g.wk >= 8) | ($TW | map(select(.tm == $g.tm and .wk < $g.wk))) as $h | $LG[$g.wk | tostring] as $L | select(($h | sm(.n)) >= 60) | {x: ((($h | sm(.u)) + 100 * $L) / (($h | sm(.n)) + 100) - $L), y: ($g.u / $g.n - $L)})) as $PS | ($PS | length) as $pn | (($PS | sm(.x)) / $pn) as $mx | (($PS | sm(.y)) / $pn) as $my | (($PS | sm((.x - $mx) * (.y - $my))) / ((($PS | sm((.x - $mx) * (.x - $mx))) * ($PS | sm((.y - $my) * (.y - $my)))) | sqrt)) as $rr | (map(select(.mk != null and .s == 2026 and .w >= 9)) | map(. as $r | $LG[$r.w | tostring] as $L | ($TW | map(select(.tm == $r.tm and .wk < $r.w))) as $a | ($RG | map(select(.pid == $r.pid and .wk < $r.w))) as $b | ($a | sm(.n)) as $an | ($b | sm(.n)) as $bn | {mk: $r.mk, w: $r.w, p2: $r.p2, y: $r.y, tdev: (if $an >= 60 then ((($a | sm(.u)) + 100 * $L) / ($an + 100) - $L) else null end), rdev: (if $bn >= 15 then ((($b | sm(.clean + .hit)) + 40 * $L) / ($bn + 40) - $L) else null end)})) as $F | ($F | map(. as $r | ([range(0; 6)] | map(select($r.p2[.] >= 0.9)) | max) as $jf | ([range(2; 7)] | map(select($r.p2[.] <= 0.1)) | min) as $jc | ((if $jf != null then {rg: "F90", p: $r.p2[$jf], y: $r.y[$jf]} else empty end), (if $jc != null then {rg: "C90", p: (1 - $r.p2[$jc]), y: (1 - $r.y[$jc])} else empty end), (if $r.p2[5] >= 0.08 and $r.p2[5] <= 0.45 then {rg: "B5", p: $r.p2[5], y: $r.y[5]} else empty end)) | . + {mk: $r.mk, wk: $r.w, tdev: $r.tdev, rdev: $r.rdev})) as $LEGS | {league: {n: ($P | length), by_cls: ($P | group_by(.cls) | map([.[0].cls, length])), by_dep: ($P | group_by(.dep) | map([.[0].dep, length, (map(select(.cls == "CLEAN" or .cls == "HIT")) | length), (map(select(.cls == "CMP")) | length)]))}, persist: {n: $pn, r: ($rr | r4)}, rows: ($F | length), with_tdev: ($F | map(select(.tdev != null)) | length), with_rdev: ($F | map(select(.rdev != null)) | length), tests: [("F90", "C90", "B5") as $rg | ("recy", "rec") as $mk | {rg: $rg, mk: $mk, team: ($LEGS | map(select(.rg == $rg and .mk == $mk and .tdev != null)) | contrast(.tdev > 0)), recv: ($LEGS | map(select(.rg == $rg and .mk == $mk and .rdev != null)) | contrast(.rdev > 0))}]}' > $D/tx_twin_tests.json
```

### P8. As-of box twin for every 2026 WR/TE player-game

```
cat $D/gm_v2.jsonl $D/pg219.jsonl | jq -s -c 'def sm(f): map(f) | add // 0; {WR: {a: 0.8374219624811632, b: (0 - 0.01798687149401677), k: 234, kb: 47, pi: 0.6424282855236825, lo: (0 - 0.0025), hi: 0.0035, pc: 0.619}, TE: {a: 0.7623674849112099, b: (0 - 0.01148887449256867), k: 92, kb: 195, pi: 0.6798666666666666, lo: (0 - 0.0084), hi: 0.0027, pc: 0.680}} as $K | (reduce (.[] | select(.kind == "gm")) as $g ({}; .[$g.g + "|" + $g.away] = $g.aqb | .[$g.g + "|" + $g.home] = $g.hqb)) as $ST | (map(select(.kind == null and .pid != null))) as $PG | ($PG | map(select(.att > 0)) | group_by(.g + "|" + .tm) | map({g: .[0].g, tm: .[0].tm, t: (.[0].s * 100 + .[0].w), qb: (max_by(.att) | .pid)}) | group_by(.tm) | map(sort_by(.t) | . as $a | [range(1; length) | {key: ($a[.].g + "|" + $a[.].tm), value: $a[. - 1].qb}]) | add | from_entries) as $EQB | $PG | map(select(.pos == "WR" or .pos == "TE")) | group_by(.pid) | .[] | sort_by(.s * 100 + .w) | . as $h | $h[] | select(.s == 2026) | . as $r | ($r.s * 100 + $r.w) as $t | $K[$r.pos] as $c | ($h | map(select((.s * 100 + .w) < $t and .s >= $r.s - 1))) as $hp | ($hp | .[-8:]) as $h8 | ($hp | .[-16:]) as $h16 | ($hp | .[-4:]) as $h4 | ($h8 | sm(.tgt)) as $t8 | ($h8 | sm(.rec)) as $r8 | ($h8 | sm(.ray)) as $a8 | ($h16 | sm(.tgt)) as $t16 | ($h16 | sm(.rec)) as $r16 | ($h16 | sm(.ray)) as $a16 | ($c.a + $c.b * (if $t8 > 0 then ($a8 / $t8) else 9 end)) as $x8 | ($c.a + $c.b * (if $t16 > 0 then ($a16 / $t16) else 9 end)) as $x16 | (($r8 - $t8 * $x8) / ($t8 + $c.k)) as $c8 | (($r16 - $t16 * $x16) / ($t16 + $c.k)) as $c16 | ($c8 - $c16) as $heat | (($r8 + $c.kb * $c.pi) / ($t8 + $c.kb)) as $cr8 | ($hp | length) as $np | (if ($h4 | length) > 0 then (($h4 | sm(.tgt)) / ($h4 | length)) else 0 end) as $vol4 | ($np >= 4 and $vol4 >= 3) as $el | ($ST[$r.g + "|" + $r.tm]) as $st | ($EQB[$r.g + "|" + $r.tm]) as $eq | {kind: "f2", pid: $r.pid, nm: $r.nm, pos: $r.pos, s: $r.s, w: $r.w, g: $r.g, tm: $r.tm, np: $np, vol4: $vol4, elig: $el, t8: $t8, r8: $r8, a8: $a8, t16: $t16, r16: $r16, a16: $a16, croe8: $c8, croe16: $c16, heat: $heat, third: (if $heat <= $c.lo then "cold" elif $heat >= $c.hi then "hot" else "mid" end), cr8: $cr8, prof: ($cr8 < $c.pc), eqb: $eq, st: $st, qc: (if $st == null or $st == "" or $eq == null then null elif $st != $eq then 1 else 0 end), act: {tgt: $r.tgt, rec: $r.rec, recy: $r.recy}}' > $D/feat_v2.jsonl
```

### P7. Week-16 shadow rows

Same feature block as P8, run for each WR/TE whose latest row is on a team with a week-16 game that had not kicked off at `$NOW`, and whose latest game was week 13 or later. Inputs `gm_v2.jsonl`, `pg219.jsonl`, `tx_rg_v2.jsonl`, `tx_plays_v2.jsonl`. Differences from P8:

- `$NOW = "2026-12-27T13:36:00Z"`; games kept with `hs == null`, `w == 16` and kickoff (`day` + `time` + 5 h, Eastern standard time hard-coded) after `$NOW`.
- History rows `(s·100 + w) < 202616 and s ≥ 2025`.
- Text block from plays and receiver-games with `wk < 16`: league rate `L` = (CLEAN + HIT) / targeted; receiver `uncatch_dev = (clean + hit + 40·L)/(n + 40) − L` at 15+ targets; team `team_uncatch_dev = (u + 100·L)/(n + 100) − L` at 60+ targets; `catchable_twin = 1 − L − (uncatch_dev or 0)`; `exp_catchable_tgts = vol4 × catchable_twin`.
- Output keys as in report §4; decimals rounded to five places; `announced_qb_id` and `qb_change` are null (no announced-starter source on disk), so the floor key carries `FLOOR_QB_UNCONFIRMED`.

The Python `shadow` command with `--week 16` is the port. Two known differences: Python converts kickoff with the Eastern time zone database, and it maps text targets to a player by team and short name from the player's latest row, where the `jq` run used the per-week box join in `tx_rg_v2.jsonl`.

### P9. Flags on placed Kalshi NFL receiving legs

```
cat research/loss_autopsy/legs_all.jsonl $D/gm_v2.jsonl $D/feat_v2.jsonl | jq -s -c 'def up: ascii_upcase | gsub("[^A-Z]"; ""); def nk: (split(" ") | map(select(test("^(Jr\\.?|Sr\\.?|II|III|IV|V)$") | not))) as $p | (($p[0][0:1]) + ($p[1:] | join(""))) | up; def r3: (. * 1000 | round / 1000); def cell: {legs: length, pg: (map(.f.pid + .d) | unique | length), hits: (map(.y) | add // 0), hit: (if length > 0 then ((map(.y) | add) / length | r3) else null end), n_ask: (map(select(.ask != null)) | length), ask: ((map(select(.ask != null) | .ask)) | if length > 0 then (add / length | r3) else null end), hit_ask_known: ((map(select(.ask != null) | .y)) | if length > 0 then (add / length | r3) else null end)}; (reduce (.[] | select(.kind == "gm")) as $g ({}; .[$g.g] = $g.day)) as $DAY | (reduce (.[] | select(.kind == "f2")) as $f ({}; .[$DAY[$f.g] + "|" + ($f.nm | nk)] = $f)) as $F | {JAN: "01", FEB: "02", SEP: "09", OCT: "10", NOV: "11", DEC: "12"} as $MO | (map(select(.ticker != null and (.ticker | test("NFLREC")))) | group_by(.ticker + "|" + .side) | map(. as $rows | $rows[0] as $l | ($l.ticker | split("-")) as $sg | ($sg[1]) as $ev | ("20" + $ev[0:2] + "-" + $MO[$ev[2:5]] + "-" + $ev[5:7]) as $d | ($ev[7:]) as $gm | ($sg[2] | gsub("[0-9]"; "")) as $pn | (if ($gm | startswith($pn[0:3])) or ($gm | endswith($pn[0:3])) then $pn[3:] else $pn[2:] end) as $nk | ($sg[3] | tonumber) as $rung | (if ($sg[0] | test("YDS")) then "recy" else "rec" end) as $mk | $F[$d + "|" + $nk] as $f | {tk: $l.ticker, side: $l.side, mk: $mk, rung: $rung, d: $d, prot: ($sg[0] | test("PROT")), ask: ([$rows[] | .ask | select(. != null)] | .[0] // null), res: $l.result, f: (if $f == null then null else {pid: $f.pid, pos: $f.pos, elig: $f.elig, third: $f.third, prof: $f.prof, qc: $f.qc, x: (if $mk == "recy" then $f.act.recy else $f.act.rec end)} end)})) as $L | ($L | map(select(.f != null) | . + {y: (if .side == "yes" then (if .f.x >= .rung then 1 else 0 end) else (if .f.x < .rung then 1 else 0 end) end)})) as $J | {unique: ($L | length), joined: ($J | length), regrade_agree: ($J | map(select((.y == 1) == (.res == "hit"))) | length), no: {cold: ($J | map(select(.side == "no" and .f.elig and .f.third == "cold")) | cell), not_cold: ($J | map(select(.side == "no" and .f.elig and .f.third != "cold")) | cell)}}' 
```

The saved file has more cells (profile, either flag, YES by third, PROT split) built with the same `cell` definition. The outcome is regraded from the box (`x ≥ rung` for YES, `x < rung` for NO), which avoids the ledger's cash-out trap.

## Traps

- `python3` in any form was refused, although the CLA-218 worker ran it two hours earlier in the same runner. Do not plan on it; check with one call.
- A `cd … && cat … > file` chain was refused once and accepted once. Use absolute paths on both sides of a redirect.
- `date` showed 9 minutes elapsed where it felt like 40. The 75-turn cap binds, not the clock.
- The fixed cuts flag a majority of legs: in 2026, 608 of 1,007 receiving-yards NO legs rated 0.90–0.95 carry the cold-streak or profile note. Read the notes as a ranking (prefer the unflagged player), not as a rare veto.
- A flag cell can sit 2 points below the rest in all four seasons and still fail as a haircut, because the gap to the rating itself shrank from −3.4 to +0.3 points across seasons (P4). Report both tests.
- `feat219.jsonl` `slate` rows include players whose latest game was before week 13; P7 drops them.
