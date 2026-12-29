# CLA-512 helper files: cross-sport transfer of wide-open 3PA frequency

All numbers in `../cla-512_cross_sport_transfer_wide_open_3pa_frequency_6_ft.md` came from inline `jq` 1.x run from the repo root. `python3` needed approval in this runner and was not used. No SQLite database, `-wal`/`-shm` file, parquet or protected service was opened. No result for a game dated 2026-12-27 or later was read: every input ends on or before Dec 25, 2026. (NHL ends Dec 21–22, NBA Dec 25, NCAAB Dec 23, NFL legs Dec 25, NCAAF pre-27 extract.)

## Files

| File | Rows | What it is | Built from |
|---|---|---|---|
| `ncaab_g.jsonl` | 1,232 | NCAAB lined games where both teams have 5+ prior games. As-of 3PA rate own/allowed (`fr3`, `fd3`, `dr3`, `dd3`), 3P% allowed (`fdp3`, `ddp3`), combined 3PA intensity `x3`, realised rates, total residual `tres` | `CLA-061_scripts/feat.jsonl` (two rows with null box fields error out and are dropped) |
| `res_ncaab_var.json` | — | Total-residual dispersion and tail rates by `x3` tercile, overall and by month | `ncaab_g.jsonl` |
| `nhl_tg.jsonl` | 600 + 1 | NHL games with per-side attempts (SOG + missed + blocked), blocked and SOG. Each defence also has an as-of shrunk block rate `br` (prior 200 attempts at 0.245), shots allowed per game `sa`, prior games `n` and the realised block rate `rbr`. The last row (`kind: teams`) holds each team's per-game defensive block rates in date order | `CLA-068_scripts/games_sorted.jsonl` |
| `nhl_j.jsonl` | 12,861 | Production v3 SOG pmf rows (mean `mu`, P(1+..4+)) joined to the opposing defence's as-of block rate `obr`, `on`, `osa` | `nhl_tg.jsonl` + `CLA-068_scripts/joined.jsonl` |
| `res_nhl_block.json` | — | Residual slope, tercile calibration at 2+/3+, prop-eligible (`mu >= 2`) cells | `nhl_j.jsonl` |
| `res_nhl_control.json` | — | Two-regressor slope with shots-allowed control, double sort, 90%+ 1+ floors | `nhl_j.jsonl` |
| `res_nhl_wf.json`, `res_nhl_wf_se.json` | — | Walk-forward logit offset (train Oct 21–Nov 19, test Nov 20–Dec 21), test Brier and log loss, date-clustered SE of the paired Brier delta | `nhl_j.jsonl` |
| `res_nhl_teamgoals.json` | — | Team scores 2+ / 4+ by opponent block tercile, by month, double sort on shots allowed | `nhl_tg.jsonl` + `CLA-068_scripts/games.jsonl` |
| `nfl_def.jsonl` | 3,842 | NFL defence-games 2020–2026: targets and receptions allowed to non-QBs, as-of same-season catch rate allowed `cra` (prior 60 targets at 0.65), realised `rcr` | `CLA-066_scripts/pg.jsonl` |
| `res_nfl_cra.json` | — | CLA-081 M2 walk-forward receptions model (test seasons 2022–2026) calibration by `cra` tercile | `nfl_def.jsonl` + `CLA-081_scripts/preds.jsonl` |
| `nfl_rec_legs.jsonl` | 479 | Real graded Kalshi receiving legs (Oct 4–Dec 25, 2026) with opponent `cra` | `nfl_def.jsonl` + `CLA-408_scripts/rec_legs_feat2.jsonl` |
| `res_nfl_legs.json` | — | Real receiving legs vs ask by `cra` tercile, game-clustered | `nfl_rec_legs.jsonl` |

## Conventions

- Clustered SE of a mean `m` of `f` with clusters `c` (date for NHL/NCAAB/NFL model rows, game for NFL real legs, week `t` for CLA-081 rows): `se = sqrt(G/(G-1) * sum_c (sum_{i in c} (f_i - m))^2) / N`.
- Terciles are cut on the feature only (no outcome is used to place a cut).
- "Over-side" for a real leg: `o = y` for YES and `1 - y` for NO; `oa = ask` for YES and `1 - ask` for NO.

## Programs (exact bodies, one line each, run from the repo root)

The five builds are listed below in the order they were run. The analysis bodies appear in full in the report appendix, §A.

1. NCAAB extract:
```
jq -c 'select(.F.g >= 5 and .D.g >= 5) | {id, day, sp, ou, tres, tot, x3: ((.F.r3 + .D.d3 + .D.r3 + .F.d3) / 2), xp3: ((.F.p3 + .D.dp3 + .D.p3 + .F.dp3)/2), fr3: .F.r3, dd3: .D.d3, ddp3: .D.dp3, fdp3: .F.dp3, dr3: .D.r3, fd3: .F.d3, rf3: (.FB.tpa / .FB.fga), rd3: (.DB.tpa / .DB.fga), pf3: (if .FB.tpa > 0 then .FB.tpm / .FB.tpa else null end), pd3: (if .DB.tpa > 0 then .DB.tpm/.DB.tpa else null end), tpa: (.FB.tpa + .DB.tpa)}' research/claude_architect/reports/CLA-061_scripts/feat.jsonl > research/claude_architect/reports/CLA-512_scripts/ncaab_g.jsonl
```
2. NHL team-game table:
```
jq -n -c 'reduce inputs as $g ({T: {}, P: {}, out: []}; ($g.P | map(select(.t == "h"))) as $hp | ($g.P | map(select(.t == "a"))) as $ap | {att: ($hp | map(.s + .m + .b) | add), b: ($hp | map(.b) | add), sog: ($hp | map(.s) | add)} as $H | {att: ($ap | map(.s + .m + .b) | add), b: ($ap | map(.b) | add), sog: ($ap | map(.s) | add)} as $A | (.T[$g.h] // {n: 0, oatt: 0, ob: 0, osog: 0, rs: []}) as $th | (.T[$g.a] // {n: 0, oatt: 0, ob: 0, osog: 0, rs: []}) as $ta | .out += [{id: $g.id, d: $g.d, h: $g.h, a: $g.a, H: $H, A: $A, dh: {n: $th.n, br: (($th.ob + 0.245 * 200) / ($th.oatt + 200)), sa: (if $th.n > 0 then $th.osog / $th.n else null end), rbr: ($A.b / $A.att)}, da: {n: $ta.n, br: (($ta.ob + 0.245 * 200) / ($ta.oatt + 200)), sa: (if $ta.n > 0 then $ta.osog / $ta.n else null end), rbr: ($H.b / $H.att)}, pl: ($g.P | map(. as $q | (.T as $x | $x) | {p: $q.p, t: $q.t}))}] | .T[$g.h] = {n: ($th.n + 1), oatt: ($th.oatt + $A.att), ob: ($th.ob + $A.b), osog: ($th.osog + $A.sog), rs: ($th.rs + [$A.b / $A.att])} | .T[$g.a] = {n: ($ta.n + 1), oatt: ($ta.oatt + $H.att), ob: ($ta.ob + $H.b), osog: ($ta.osog + $H.sog), rs: ($ta.rs + [$H.b / $H.att])}) | (.out[] | {kind: "g"} + .), {kind: "teams", T: (.T | map_values(.rs))}' research/claude_architect/reports/CLA-068_scripts/games_sorted.jsonl > research/claude_architect/reports/CLA-512_scripts/nhl_tg.jsonl
```
Point-in-time guard: the reduce reads games in (date, id) order. Each defence's `br`/`sa` is read *before* that game's counts are added. A team plays at most once per date, so every as-of value uses strictly earlier dates.

3. NHL player join:
```
cat research/claude_architect/reports/CLA-512_scripts/nhl_tg.jsonl research/claude_architect/reports/CLA-068_scripts/joined.jsonl | jq -n -c 'reduce inputs as $r ({M: {}, out: []}; if $r.kind == "g" then reduce $r.pl[] as $q (.; .M[($r.id|tostring) + "|" + ($q.p|tostring)] = (if $q.t == "h" then {obr: $r.da.br, on: $r.da.n, osa: $r.da.sa, orbr: $r.da.rbr, opp: $r.a} else {obr: $r.dh.br, on: $r.dh.n, osa: $r.dh.sa, orbr: $r.dh.rbr, opp: $r.h} end)) elif $r.kind == "teams" then . else (.M[($r.id|tostring) + "|" + ($r.p|tostring)]) as $m | if $m == null then . else .out += [{d: $r.d, id: $r.id, p: $r.p, pos: $r.pos, s: $r.s, mu: ($r.sp | to_entries | map(.key * .value) | add), p1: (1 - $r.sp[0]), p2: (1 - $r.sp[0] - $r.sp[1]), p3: (1 - $r.sp[0] - $r.sp[1] - $r.sp[2]), p4: (1 - $r.sp[0] - $r.sp[1] - $r.sp[2] - $r.sp[3])} + $m] end end) | .out[]' > research/claude_architect/reports/CLA-512_scripts/nhl_j.jsonl
```
`orbr` (the realised block rate of this game) is carried for diagnostics only and is never used as a feature.

4. NFL defence table:
```
jq -s -c 'map(select(.pos != "QB" and .tgt > 0)) | group_by(.g + "|" + .opp) | map({s: .[0].s, w: .[0].w, t: (.[0].s*100 + .[0].w), dfn: .[0].opp, tgt: (map(.tgt)|add), rec: (map(.rec)|add)}) | group_by(.dfn + "|" + (.s|tostring)) | map(sort_by(.t) | . as $a | range(0; length) as $i | ($a[0:$i]) as $h | {s: $a[$i].s, w: $a[$i].w, dfn: $a[$i].dfn, n: ($h|length), cra: (if ($h|length) == 0 then null else ((($h|map(.rec)|add) + 0.65*60) / (($h|map(.tgt)|add) + 60)) end), rcr: ($a[$i].rec / $a[$i].tgt), half: ($i % 2), tgt: $a[$i].tgt, rec: $a[$i].rec}) | .[]' research/claude_architect/reports/CLA-066_scripts/pg.jsonl > research/claude_architect/reports/CLA-512_scripts/nfl_def.jsonl
```
5. NFL real-leg join:
```
cat research/claude_architect/reports/CLA-512_scripts/nfl_def.jsonl research/claude_architect/reports/CLA-408_scripts/rec_legs_feat2.jsonl | jq -n -c 'reduce inputs as $r ({M: {}, R: []}; if $r.dfn != null then .M[$r.dfn + "|" + ($r.s|tostring) + "|" + ($r.w|tostring)] = $r elif $r.tk != null then .R += [$r] else . end) | .M as $M | .R[] | select(.gid != null) | . as $r | ($r.gid | split("_")) as $p | (if $p[2] == $r.tm then $p[3] else $p[2] end) as $opp | $M[$opp + "|" + $p[0] + "|" + ($p[1]|tonumber|tostring)] as $d | {tk, side, y, ask: (.ask // .ask1), q, rung, mk, prot, d, gid, opp: $opp, cra: ($d.cra // null), dn: ($d.n // null)}' > research/claude_architect/reports/CLA-512_scripts/nfl_rec_legs.jsonl
```
Trap avoided: 91 of 570 rows have a null `gid`. A `split` on them stops the whole stream, so they are dropped first. The team code is taken from the `gid` parts, not from the ticker prefix (see the CLA-408 ticker team-split trap).

6+. Analysis passes: these are reproduced verbatim in the report appendix §A, A1 to A13.
