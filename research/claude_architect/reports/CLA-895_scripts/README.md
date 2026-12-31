# CLA-895 scripts: catchable target rate, walk-forward pass 4

Written 2026-12-30 (03:14–03:50 PST) by Claude Architect worker 6. Python was refused in this runner (`python3 -c "print(1)"` needed approval), so every number in the report came from the single-line `jq` programs below, run with absolute paths. No SQLite file was opened. No game from 2026 week 17 or later is in any file here: the weekly extract drops 2026 rows with `week >= 17`, and the game table uses the Dec 26 guardian snapshot with the same week cap.

`R/` = `/workspace/master-betting/research/claude_architect/reports/`, `S/` = `R/CLA-895_scripts/`, `D/` = `/workspace/master-betting/data/`.

## Inputs (read-only)

- `D/raw/nfl_week_2021.csv` … `nfl_week_2025.csv`, `D/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv`: nflverse weekly player stats.
- `D/_guardian_backfill/2026-12-26/nfl/nfl_games.csv`: nflverse game table (scores, closing spread and total).
- `R/CLA-601_scripts/legs601.jsonl`: 34,428 walk-forward WR/TE legs, 2023–2026 week 16, ten classes; `p` is the CLA-081 M2 rung probability of the leg's own side, `y` is 1 when the leg won.
- `R/CLA-601_scripts/legs_mv2426.jsonl`: 2024–26 team-game implied-team-total move `mv = itt_c − itt_e` and `qchg` (listed starter differs from the previous game's main passer; CLA-594 `s2_analysis.py:209`).
- Cited, not re-run: `R/CLA-408_scripts/placed_contrasts.jsonl`, `feat_cells.json`.

Gone from disk when this pass started (so not used): `CLA-066_scripts/pg.jsonl`, `CLA-118_scripts/j2.jsonl`, `CLA-129_scripts/j3.jsonl`, `CLA-081_scripts/feat.jsonl` and `preds.jsonl`. Removed by something else between 03:17 and 03:23 during this run, after I had read their first rows: `CLA-416_scripts/dec26_universe_sides.jsonl`, `CLA-416_scripts/rp_rb_2026.jsonl`, `CLA-408_scripts/nx_asof_dec26.jsonl`, `settle_rows.jsonl`, `_s1_recheck.jsonl`, `shadow_prebet_lint_dec27*.jsonl`. Both folders are untracked in git, so those files cannot be restored from history.

## Outputs

| File | Rows | Content |
|---|---:|---|
| `pg895.jsonl` | 21,668 | WR/TE regular-season player-games 2021–2026 week 16: `pid, pos, s, w, g, tm, rec, tgt, yds, air` |
| `feat895.jsonl` | 17,978 | As-of features for every WR/TE player-game 2022–2026: `n` prior games, `T8, T16, G8, G16, croe8, croe16, hot, yh, th, yoe`, actuals `a` |
| `legs895.jsonl` | 1 + 34,428 | Row 1 `{kind:"cuts", C}` (tercile cuts, mean, SD per test season and position). Then each leg with `hot, hq, hz, yq, yz, tq, tz, oq, oz` (tercile 0/1/2 and z-score), `mv`, `qc` |
| `n1_cells.jsonl` | 10 | Per class: catch-heat tercile cells, high − low residual contrast (week clusters), by season; same contrast for `yh`, `th`, `yoe` |
| `n2_ols.jsonl` | 10 | Per class: OLS of `y − p` on z-scores (winsorized ±3), week-cluster sandwich. `b` in points per SD |
| `n3_forward.jsonl` | 24 | Expanding-season one-coefficient offset fits, scored on the next season: Brier, improvement ×10⁻⁴ (positive = better), week-cluster SE, calibration bands |
| `n5_qc_st3.jsonl` | 10 | Per class: starter-change cells (all, by season), team-total drop ≥ 1.5 cells for 2023 and 2024–26 |
| `n5b_qc_pooled.json` | 1 | **Superseded.** Starter change pooled over the four YES classes. Every `YES_star` row is the same leg as a `YES_floor` row, so this file counts 1,602 legs twice; not used in the report |
| `n5c_qc_forward.jsonl` | 4 | Forward intercept-offset test for starter-change legs. Rows 1, 2 and 4 are single classes and stand; row 3 pools the four YES classes and is superseded by `n5f` |
| `n5d_yes_unique.json` | 1 | Duplicate check (4,893 YES rows, 3,291 unique legs, star minimum p 0.9502) and unique-leg starter-change and team-total-drop cells with hit counts |
| `n5e_qc_unique_splits.json` | 1 | Starter change on `YES_floor` rows only (unique legs): by position, market, probability band, and the 0.95+ subset. Cells are `[n, team-games, hit, rated, gap, SE]` |
| `n5f_qc_forward_unique.json` | 1 | Forward intercept test on unique `YES_floor` starter-change legs |
| `tg895.jsonl` | 1,315 | Games 2022–2026 week 16 with team catch heat: `r` = total − closing total, `cr` = home margin − closing spread, `hs` heat sum, `hd` home − away heat, `ls` level sum |
| `n6_totals.json` | 1 | Tail-total and cover cells by tercile (cuts from earlier seasons), 1,044 games 2023–2026 |
| `reg895.jsonl` | 5,161 | Model-free panel: receivers with 10+ prior games and 5+ targets per game over the last 16 |
| `n4_modelfree.json` | 1 | OLS of six outcomes on long-run level, form heat and catch heat; split 2022–23 vs 2024–26 |

## Feature definitions

History window for a player-game at time `t = season·100 + week`: that player's rows with time `< t` and season `>= s − 1`. `W8`, `W16` = the last 8 and last 16 rows of that window.

- `x(aDOT)`: WR `0.8374 − 0.01799·aDOT`, TE `0.7624 − 0.01149·aDOT` (CLA-129 constants, fitted on 2020–2021).
- `croeN = (Σrec − Σtgt · x(Σair/Σtgt)) / (Σtgt + k)`, `k` = 47 (WR), 195 (TE); 0 when the window has no target.
- `hot` (catch heat) `= croe8 − croe16`. Zero when the player has 8 or fewer prior games.
- `yh` (yards heat) = yards per game over `W8` − yards per game over `W16`. `th` (target heat) = same for targets.
- `yoe` (yards-per-target heat) `= (Y8 − T8 · Y16/T16) / (T8 + 47)`.
- Tercile cuts and z-score moments for test season S: all `feat895` rows with `T16 >= 20` in seasons 2022..S−1, within position.
- `qc`: 2023 `mvx.ok == 0` (CLA-312 context: expected starter is not the listed starter); 2024–26 `qchg`. `mv`: 2023 `mvx.mv` (CLA-591 consensus open-to-close implied team total), 2024–26 `itt_c − itt_e` (CLA-594 early snapshot to close). The two `mv` definitions differ.
- Team heat (game table): team WR/TE targets pooled per game; `win = (R − T·(0.80 − 0.0165·A/T)) / (T + 150)`; `heat = win(last 4 team games) − win(last 12)`; `lvl = win(last 12)`; needs 4+ prior team games.

## Programs (as run, one line each)

**B1 weekly extract**
```
cat D/raw/nfl_week_2021.csv D/raw/nfl_week_2022.csv D/raw/nfl_week_2023.csv D/raw/nfl_week_2024.csv D/raw/nfl_week_2025.csv D/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv | jq -R -n -c 'foreach inputs as $l ({h: null, o: null}; ($l | gsub("\"[^\"]*\""; "") | split(",")) as $f | if $f[0] == "player_id" then {h: ($f | to_entries | map({key: .value, value: .key}) | from_entries), o: null} else .o = $f end; select(.o != null) | .h as $h | .o as $f | select($f[$h.season_type] == "REG" and ($f[$h.position] == "WR" or $f[$h.position] == "TE")) | {pid: $f[0], pos: $f[$h.position], s: ($f[$h.season] | tonumber), w: ($f[$h.week] | tonumber), g: $f[$h.game_id], tm: $f[$h.team], rec: ($f[$h.receptions] | tonumber? // 0), tgt: ($f[$h.targets] | tonumber? // 0), yds: ($f[$h.receiving_yards] | tonumber? // 0), air: ($f[$h.receiving_air_yards] | tonumber? // 0)} | select(.s < 2026 or .w < 17))' > S/pg895.jsonl
```
Check: 21,668 rows; row `2023_07_MIA_PHI / 00-0027944` has 1 target, 1 catch, matching `legs601.act`.

**B2 features**
```
jq -s -c 'def xr($pos; $ad): if $pos == "WR" then 0.8374 - 0.01799 * $ad else 0.7624 - 0.01149 * $ad end; def kk($pos): if $pos == "WR" then 47 else 195 end; def win($pos): (map(.tgt) | add // 0) as $T | (map(.rec) | add // 0) as $R | (map(.yds) | add // 0) as $Y | (map(.air) | add // 0) as $A | length as $G | {G: $G, T: $T, R: $R, Y: $Y, croe: (if $T > 0 then (($R - $T * xr($pos; $A / $T)) / ($T + kk($pos))) else 0 end)}; group_by(.pid) | map(sort_by(.s * 100 + .w) | . as $a | range(0; length) as $i | $a[$i] as $r | select($r.s >= 2022) | ($a[0:$i] | map(select(.s >= $r.s - 1))) as $h | ($h | length) as $n | ($h[([$n - 8, 0] | max):]) as $h8 | ($h[([$n - 16, 0] | max):]) as $h16 | ($h8 | win($r.pos)) as $w8 | ($h16 | win($r.pos)) as $w16 | {g: $r.g, pid: $r.pid, pos: $r.pos, s: $r.s, w: $r.w, n: $n, T8: $w8.T, T16: $w16.T, G8: $w8.G, G16: $w16.G, croe8: $w8.croe, croe16: $w16.croe, hot: ($w8.croe - $w16.croe), yh: (if $w8.G > 0 and $w16.G > 0 then ($w8.Y / $w8.G - $w16.Y / $w16.G) else 0 end), th: (if $w8.G > 0 and $w16.G > 0 then ($w8.T / $w8.G - $w16.T / $w16.G) else 0 end), yoe: (if $w8.T > 0 and $w16.T > 0 then (($w8.Y - $w8.T * $w16.Y / $w16.T) / ($w8.T + 47)) else 0 end), a: {tgt: $r.tgt, rec: $r.rec, yds: $r.yds}}) | .[]' S/pg895.jsonl > S/feat895.jsonl
```

**B3 join onto legs**
```
cat S/feat895.jsonl R/CLA-601_scripts/legs_mv2426.jsonl R/CLA-601_scripts/legs601.jsonl | jq -c -n 'reduce inputs as $r ({F: {}, M: {}, L: []}; if ($r | has("hot")) then .F[$r.g + "|" + $r.pid] = $r elif ($r | has("qchg")) then .M[$r.g + "|" + $r.tm] = {mv: $r.mv, mvl: $r.mvl, q: $r.qchg} else .L += [$r] end) | . as $D | ([$D.F[]] | map(select(.T16 >= 20))) as $E | def cuts($S; $pos; f): ($E | map(select(.s < $S and .pos == $pos) | f) | sort) as $v | ($v | length) as $n | (($v | add) / $n) as $m | {lo: $v[($n / 3 | floor)], hi: $v[(2 * $n / 3 | floor)], m: $m, sd: ((($v | map((. - $m) * (. - $m)) | add) / $n) | sqrt)}; (reduce (2023, 2024, 2025, 2026) as $S ({}; reduce ("WR", "TE") as $k (.; .[($S | tostring)][$k] = {hot: cuts($S; $k; .hot), yh: cuts($S; $k; .yh), th: cuts($S; $k; .th), yoe: cuts($S; $k; .yoe)}))) as $C | def ter($v; $cc): if $v < $cc.lo then 0 elif $v > $cc.hi then 2 else 1 end; def zz($v; $cc): (($v - $cc.m) / $cc.sd); ({kind: "cuts", C: $C}), ($D.L[] | . as $l | ($D.F[$l.g + "|" + $l.pid]) as $f | select($f != null) | ($C[($l.s | tostring)][$l.k]) as $c | {c: $l.c, i: $l.i, p: $l.p, y: $l.y, mk: $l.mk, s: $l.s, w: $l.w, g: $l.g, pid: $l.pid, k: $l.k, tm: $l.tm, vacf: $l.vacf, vol4: $l.vol4, n: $f.n, T16: $f.T16, hot: $f.hot, hq: ter($f.hot; $c.hot), hz: zz($f.hot; $c.hot), yq: ter($f.yh; $c.yh), yz: zz($f.yh; $c.yh), tq: ter($f.th; $c.th), tz: zz($f.th; $c.th), oq: ter($f.yoe; $c.yoe), oz: zz($f.yoe; $c.yoe), mv: (if $l.s == 2023 then ($l.mvx.mv // null) else (($D.M[$l.g + "|" + $l.tm].mv) // null) end), qc: (if $l.s == 2023 then (if $l.mvx == null then null else ($l.mvx.ok == 0) end) else ($D.M[$l.g + "|" + $l.tm].q) end)})' > S/legs895.jsonl
```
Check: all 34,428 legs matched a feature row (7,381 player-games); 2,299 legs have 8 or fewer prior games (`hot` = 0, middle third); `qc` is null on 53 legs, true on 4,247. Catch-heat cuts, WR: 2023 −0.0055 / 0.0110, 2026 −0.0070 / 0.0096 (SD 0.024); TE: −0.0039 / 0.0029 to −0.0056 / 0.0017 (SD 0.009).

**N1 tercile contrasts** (`n1_cells.jsonl`). Clusters are season-weeks. The contrast SE is `sqrt(K/(K−1) · Σ_c u_c²)` with `u_c = (aH_c − mH·nH_c)/NH − (aL_c − mL·nL_c)/NL`.
```
jq -s -c 'def r1: . * 1000 | round / 10; def cell: {n: length, p: ((map(.p) | add) / length | r1), hit: ((map(.y) | add) / length | r1)}; def hl(f): (map(select(f != 1)) | group_by(.s * 100 + .w) | map({aH: (map(select(f == 2) | .y - .p) | add // 0), nH: (map(select(f == 2)) | length), aL: (map(select(f == 0) | .y - .p) | add // 0), nL: (map(select(f == 0)) | length)})) as $C | ($C | map(.nH) | add) as $NH | ($C | map(.nL) | add) as $NL | (($C | map(.aH) | add) / $NH) as $mH | (($C | map(.aL) | add) / $NL) as $mL | ($C | length) as $K | (($K / ($K - 1) * ($C | map(((.aH - $mH * .nH) / $NH - (.aL - $mL * .nL) / $NL) | . * .) | add)) | sqrt) as $se | {d: (($mH - $mL) | r1), se: ($se | r1), t: (($mH - $mL) / $se * 100 | round / 100)}; map(select(.kind == null)) | group_by(.c) | map({c: .[0].c, hot: {cells: [range(0; 3) as $q | map(select(.hq == $q)) | cell], hl: hl(.hq), by_s: (group_by(.s) | map([.[0].s, (hl(.hq) | .d, .t)]))}, yh: hl(.yq), th: hl(.tq), yoe: hl(.oq)}) | .[]' S/legs895.jsonl > S/n1_cells.jsonl
```

**N2 joint residual regression** (`n2_ols.jsonl`). Shared helpers `w3`, `inv` (Gauss-Jordan), `mm`, `ols`:
```
def w3: if . > 3 then 3 elif . < (0 - 3) then (0 - 3) else . end; def inv: . as $A | ($A | length) as $n | (reduce range(0; $n) as $i ($A | to_entries | map(.value + [range(0; $n) as $j | if $j == .key then 1 else 0 end]); . as $M | ($M[$i][$i]) as $pv | (.[$i] |= map(. / $pv)) | . as $M2 | reduce range(0; $n) as $r (.; if $r == $i then . else ($M2[$r][$i]) as $f | .[$r] = [range(0; 2 * $n) as $c | $M2[$r][$c] - $f * $M2[$i][$c]] end))) | map(.[$n:]); def mm($A; $B): $A | map(. as $row | [range(0; $B[0] | length) as $j | ([range(0; $B | length) as $k | $row[$k] * $B[$k][$j]] | add)]); def ols: . as $R | ($R[0].x | length) as $k | (reduce $R[] as $r ([range(0; $k) | [range(0; $k) | 0]]; reduce range(0; $k) as $i (.; reduce range(0; $k) as $j (.; .[$i][$j] += $r.x[$i] * $r.x[$j])))) as $XX | (reduce $R[] as $r ([range(0; $k) | 0]; reduce range(0; $k) as $i (.; .[$i] += $r.x[$i] * $r.e))) as $Xe | ($XX | inv) as $I | ($I | map(. as $row | [range(0; $k) as $j | $row[$j] * $Xe[$j]] | add)) as $b | ($R | group_by(.c) | map(reduce .[] as $r ([range(0; $k) | 0]; ($r.e - ([range(0; $k) as $j | $r.x[$j] * $b[$j]] | add)) as $u | reduce range(0; $k) as $i (.; .[$i] += $r.x[$i] * $u)))) as $S | ($S | length) as $K | (reduce $S[] as $s ([range(0; $k) | [range(0; $k) | 0]]; reduce range(0; $k) as $i (.; reduce range(0; $k) as $j (.; .[$i][$j] += $s[$i] * $s[$j])))) as $Mt | (mm(mm($I; $Mt); $I)) as $V | {n: ($R | length), K: $K, b: ($b | map(. * 10000 | round / 100)), t: [range(0; $k) as $j | ($b[$j] / (($V[$j][$j] * $K / ($K - 1)) | sqrt) * 100 | round / 100)]};
```
Body:
```
map(select(.kind == null)) | group_by(.c) | map({c: .[0].c, m_hot_tgt: (map({x: [1, (.hz | w3), (.tz | w3)], e: (.y - .p), c: (.s * 100 + .w)}) | ols), m_hot_yds: (map({x: [1, (.hz | w3), (.yz | w3)], e: (.y - .p), c: (.s * 100 + .w)}) | ols), m_all: (map({x: [1, (.hz | w3), (.tz | w3), (.oz | w3)], e: (.y - .p), c: (.s * 100 + .w)}) | ols), m_hot: (map({x: [1, (.hz | w3)], e: (.y - .p), c: (.s * 100 + .w)}) | ols)}) | .[]
```

**N3 forward offset test** (`n3_forward.jsonl`). For test season T in 2024, 2025, 2026: fit `b` on seasons before T by Newton steps on `q = sg(lg(p) + b·z)`, score season T. `imp1e4` = (Brier(p) − Brier(q)) × 10⁴ pooled over the three test seasons; clusters are season-weeks (52).
```
jq -s -c 'def w3: if . > 3 then 3 elif . < (0 - 3) then (0 - 3) else . end; def sq: . * .; def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def cp: if . > 0.998 then 0.998 elif . < 0.002 then 0.002 else . end; def r1: . * 1000 | round / 10; def fitb(f): . as $r | reduce range(0; 12) as $it (0; . as $b | ($r | map((f | w3) as $z | {z: $z, y, q: ((($z * $b) + (.p | cp | lg)) | sg)})) as $q | ($q | map((.y - .q) * .z) | add) as $gr | ($q | map((1 - .q) * .q * .z * .z) | add) as $h | $b + $gr / $h); map(select(.kind == null)) as $A | ("NO_tight_recy", "NO_tight_rec", "NO_r5_recy", "NO_r5_rec", "YES_floor_recy", "YES_floor_rec", "YES_star_recy", "YES_star_rec") as $c | ($A | map(select(.c == $c))) as $S | ("hz", "tz", "yz") as $fn | def f: if $fn == "hz" then .hz elif $fn == "tz" then .tz else .yz end; ([2024, 2025, 2026] | map(. as $T | ($S | map(select(.s < $T)) | fitb(f)) as $b | {T: $T, b: $b, rows: ($S | map(select(.s == $T)) | map(. + {q: ((((f | w3) * $b) + (.p | cp | lg)) | sg)}))})) as $F | ($F | map(.rows) | add) as $te | ($te | group_by(.s * 100 + .w) | map({dd: (map(((.p - .y) | sq) - ((.q - .y) | sq)) | add), n: length})) as $C | ($C | map(.n) | add) as $N | (($C | map(.dd) | add) / $N) as $m | ($C | length) as $K | ((($K / ($K - 1) * ($C | map((.dd - $m * .n) | sq) | add)) | sqrt) / $N) as $se | {c: $c, f: $fn, bs: ($F | map(.b * 1000 | round / 1000)), n: $N, K: $K, bp: (($te | map((.p - .y) | sq) | add) / $N * 100000 | round / 10), bq: (($te | map((.q - .y) | sq) | add) / $N * 100000 | round / 10), imp1e4: ($m * 100000 | round / 10), se1e4: ($se * 100000 | round / 10), t: ($m / $se * 100 | round / 100), by_s: ($te | group_by(.s) | map([.[0].s, ((map(((.p - .y) | sq) - ((.q - .y) | sq)) | add) / length * 100000 | round / 10)])), bands: [([0.9, 0.93], [0.93, 0.96], [0.96, 1.01]) as $bd | ($te | map(select((.p < $bd[0] | not) and .p < $bd[1]))) as $B | if ($B | length) == 0 then null else [$bd[0], ($B | length), (($B | map(.p) | add) / ($B | length) | r1), (($B | map(.q) | add) / ($B | length) | r1), (($B | map(.y) | add) / ($B | length) | r1)] end]}' S/legs895.jsonl > S/n3_forward.jsonl
```

**N5 starter change and team-total drop** (`n5_qc_st3.jsonl`). Team-game clusters (`g|tm`).
```
jq -s -c 'def r1: . * 1000 | round / 10; def cl: (group_by(.g + "|" + .tm) | map({a: (map(.y - .p) | add), n: length})) as $C | ($C | map(.n) | add) as $N | (($C | map(.a) | add) / $N) as $m | {n: $N, tg: ($C | length), hit: ((map(.y) | add) / $N | r1), p: ((map(.p) | add) / $N | r1), d: ($m | r1), se: ((($C | map((.a - $m * .n) | . * .) | add) | sqrt) / $N | r1)}; def ce: if length == 0 then null else cl end; map(select(.kind == null and .qc != null)) | group_by(.c) | map({c: .[0].c, qc_true: (map(select(.qc == true)) | ce), qc_false: (map(select(.qc == false)) | ce), qc_by_s: (group_by(.s) | map([.[0].s, (map(select(.qc == true)) | ce | [.n, .hit, .p, .d, .se]), (map(select(.qc == false)) | ce | [.n, .hit, .p, .d, .se])])), st3_2023: [(map(select(.s == 2023 and .mv != null and .mv < (0 - 1.49))) | ce), (map(select(.s == 2023 and .mv != null and .mv > (0 - 1.49))) | ce)], st3_2426: [(map(select(.s > 2023 and .mv != null and .mv < (0 - 1.49))) | ce), (map(select(.s > 2023 and .mv != null and .mv > (0 - 1.49))) | ce)], st3_2426_by_s: (map(select(.s > 2023 and .mv != null and .mv < (0 - 1.49))) | group_by(.s) | map([.[0].s, (ce | [.n, .hit, .p, .d, .se])]))}) | .[]' S/legs895.jsonl > S/n5_qc_st3.jsonl
```
`n5b_qc_pooled.json` uses the same `cl` over `select(.c | startswith("YES"))`, split by `qc`, season, `k`, `mk` and probability band (< 0.93, 0.93–0.96, ≥ 0.96).

**N5c forward intercept test** (`n5c_qc_forward.jsonl`): `fit0` is `fitb` with `z = 1`, fitted on `qc == true` legs of earlier seasons and scored on the next; team-game clusters.
```
jq -s -c 'def sq: . * .; def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def cp: if . > 0.998 then 0.998 elif . < 0.002 then 0.002 else . end; def fit0: . as $r | reduce range(0; 15) as $it (0; . as $b | ($r | map({y, q: (($b + (.p | cp | lg)) | sg)})) as $q | ($q | map(.y - .q) | add) as $gr | ($q | map((1 - .q) * .q) | add) as $h | $b + $gr / $h); map(select(.kind == null and .qc == true)) as $A | (["YES_floor_recy"], ["YES_floor_rec"], ["YES_floor_recy", "YES_floor_rec", "YES_star_recy", "YES_star_rec"], ["NO_tight_recy", "NO_tight_rec"]) as $cs | ($A | map(select(.c as $c | any($cs[]; . == $c)))) as $S | ([2024, 2025, 2026] | map(. as $T | ($S | map(select(.s < $T)) | fit0) as $b | {T: $T, b: $b, rows: ($S | map(select(.s == $T)) | map(. + {q: (($b + (.p | cp | lg)) | sg)}))})) as $F | ($F | map(.rows) | add) as $te | ($te | group_by(.g + "|" + .tm) | map({dd: (map(((.p - .y) | sq) - ((.q - .y) | sq)) | add), n: length})) as $C | ($C | map(.n) | add) as $N | (($C | map(.dd) | add) / $N) as $m | ($C | length) as $K | ((($K / ($K - 1) * ($C | map((.dd - $m * .n) | sq) | add)) | sqrt) / $N) as $se | {cs: $cs, bs: ($F | map(.b * 1000 | round / 1000)), n: $N, K: $K, hit: (($te | map(.y) | add) / $N * 1000 | round / 10), p: (($te | map(.p) | add) / $N * 1000 | round / 10), q: (($te | map(.q) | add) / $N * 1000 | round / 10), imp1e4: ($m * 100000 | round / 10), se1e4: ($se * 100000 | round / 10), t: ($m / $se * 100 | round / 100)}' S/legs895.jsonl > S/n5c_qc_forward.jsonl
```

**B4 game table** (`tg895.jsonl`)
```
jq -R -n -c 'def win: (map(.T) | add // 0) as $T | (map(.R) | add // 0) as $R | (map(.A) | add // 0) as $A | if $T > 0 then (($R - $T * (0.80 - 0.0165 * $A / $T)) / ($T + 150)) else 0 end; (reduce inputs as $l ({h: null, G: [], P: []}; if ($l | startswith("{")) then .P += [($l | fromjson)] else ($l | split(",")) as $f | if $f[0] == "game_id" then .h = ($f | to_entries | map({key: .value, value: .key}) | from_entries) else .G += [$f] end end)) as $D | $D.h as $h | ($D.P | group_by(.g + "|" + .tm) | map({g: .[0].g, tm: .[0].tm, s: .[0].s, t: (.[0].s * 100 + .[0].w), T: (map(.tgt) | add), R: (map(.rec) | add), A: (map(.air) | add)}) | group_by(.tm) | map(sort_by(.t) | . as $a | range(0; length) as $i | $a[$i] as $r | select($r.s >= 2022) | ($a[0:$i] | map(select(.s >= $r.s - 1))) as $hh | ($hh | length) as $n | select($n >= 4) | {key: ($r.g + "|" + $r.tm), value: {heat: (($hh[([$n - 4, 0] | max):] | win) - ($hh[([$n - 12, 0] | max):] | win)), lvl: ($hh[([$n - 12, 0] | max):] | win)}}) | from_entries) as $TF | [$D.G[] | select(.[$h.game_type] == "REG" and .[$h.home_score] != "" and .[$h.home_score] != "NA" and .[$h.total_line] != "" and .[$h.total_line] != "NA") | {g: .[0], s: (.[$h.season] | tonumber), w: (.[$h.week] | tonumber), at: .[$h.away_team], ht: .[$h.home_team], tot: ((.[$h.home_score] | tonumber) + (.[$h.away_score] | tonumber)), res: (.[$h.result] | tonumber), sp: (.[$h.spread_line] | tonumber), tl: (.[$h.total_line] | tonumber)} | select(.s >= 2022 and (.s < 2026 or .w < 17)) | . + {fh: $TF[.g + "|" + .ht], fa: $TF[.g + "|" + .at]} | select(.fh != null and .fa != null) | {g, s, w, r: (.tot - .tl), cr: (.res - .sp), hs: (.fh.heat + .fa.heat), hd: (.fh.heat - .fa.heat), ls: (.fh.lvl + .fa.lvl)}] | .[]' D/_guardian_backfill/2026-12-26/nfl/nfl_games.csv S/pg895.jsonl > S/tg895.jsonl
```

**N6 tail totals** (`n6_totals.json`): tercile labels from games of earlier seasons (2022 is cut-only); per tercile `n`, mean residual, SE, share more than 10 points above and below the closing number.
```
jq -s -c 'def r2: . * 100 | round / 100; def ms: (length) as $n | ((add) / $n) as $m | [$n, $m, ((((map((. - $m) | . * .) | add) / ($n - 1)) | sqrt) / ($n | sqrt))]; . as $A | def cuts(f; $S): ($A | map(select(.s < $S) | f) | sort) as $v | [$v[(($v | length) / 3 | floor)], $v[((2 * ($v | length)) / 3 | floor)]]; def lab(f): . as $r | cuts(f; $r.s) as $c | ($r | f) as $v | if $v < $c[0] then 0 elif $v > $c[1] then 2 else 1 end; map(select(.s > 2022)) | map(. + {qs: lab(.hs), qd: lab(.hd), ql: lab(.ls)}) | . as $T | def cells(q; v): [range(0; 3) as $k | ($T | map(select(q == $k))) as $B | ($B | map(v) | ms) as $m | {n: $m[0], mean: ($m[1] | r2), se: ($m[2] | r2), hi10: (($B | map(select(v > 10)) | length) / $m[0] * 1000 | round / 10), lo10: (($B | map(select(v < (0 - 10))) | length) / $m[0] * 1000 | round / 10)}]; {n: length, n2022: ($A | map(select(.s == 2022)) | length), by_s: (group_by(.s) | map([.[0].s, length])), tot_by_heat_sum: cells(.qs; .r), tot_by_level_sum: cells(.ql; .r), cover_by_heat_diff: cells(.qd; .cr), heat_sum_by_s: (group_by(.s) | map([.[0].s, (map(select(.qs == 0) | .r) | ms | .[1] | r2), (map(select(.qs == 2) | .r) | ms | .[1] | r2)]))}' S/tg895.jsonl > S/n6_totals.json
```

**B5 model-free panel** (`reg895.jsonl`): B2 with `select($n >= 10)` and `select($w16.T / $w16.G >= 5)`, emitting `{pos, s, w, hz: (croe8 − croe16) / (0.0244 for WR, 0.0091 for TE), y16: Y16/G16, t16: T16/G16, yh, th, yds, rec}`.

**N4 model-free regression** (`n4_modelfree.json`): the N2 helpers plus
```
def xx: [1, (.y16 / 10), .t16, (.yh / 10), .th, (.hz | w3)]; def run(o): {all: (map({x: xx, e: o, c: (.s * 100 + .w)}) | ols), s2223: (map(select(.s < 2024) | {x: xx, e: o, c: (.s * 100 + .w)}) | ols | {b: .b[5], t: .t[5]}), s2426: (map(select(.s > 2023) | {x: xx, e: o, c: (.s * 100 + .w)}) | ols | {b: .b[5], t: .t[5]})}; {n: length, b100: run(if .yds > 99 then 1 else 0 end), b75: run(if .yds > 74 then 1 else 0 end), b8: run(if .rec > 7 then 1 else 0 end), f25: run(if .yds > 24 then 1 else 0 end), f3: run(if .rec > 2 then 1 else 0 end), c60no: run(if .yds < 60 then 1 else 0 end)}
```
with `ols` also returning `rate`. Coefficient order: constant, last-16 yards per game ÷ 10, last-16 targets per game, yards heat ÷ 10, target heat, catch-heat z.

**N5d, N5e, N5f (unique legs).** `n5d` dedupes YES rows with `group_by(.g + "|" + .pid + "|" + .mk + "|" + (.i | tostring)) | map(.[0])` and applies the N5 `cl` helper (with a `hits` count) to `qc == true / false`, by season, and to `mv < −1.49` for 2023 and 2024–26. `n5e` is the N5 helper over `select(.c | startswith("YES_floor"))`. `n5f` is the N5c program with the class filter replaced by `select(.kind == null and .qc == true and (.c | startswith("YES_floor")))`.

## Traps met

- `YES_star_*` in `legs601.jsonl` is not a separate set of legs: it is the `YES_floor_*` legs with p of 0.95 or more. Pooling the four YES classes double-counts them. I did this in the first draft and caught it on a check of the class definition; pool `YES_floor_*` only.

- The nflverse weekly CSV has commas inside the quoted `headshot_url`; strip quoted strings before `split(",")` and take column positions from each file's own header row.
- `data/raw/nfl_week_2026.csv` is larger than the Dec 26 guardian copy and may hold sealed week-17 games; use the guardian copy and cap the week.
- A `grep -E` pattern holding backticks was refused; the rest ran as written.
- Sibling extracts can vanish mid-run. Copy any sibling input into the own folder before building on it (I had not copied the Dec 26 quote ladder and lost that test).
