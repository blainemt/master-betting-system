# CLA-130 helper files and programs

Read-only against repo data; writes only into this folder. Run from the repo root. Every `jq` program is a single line with no apostrophes, because the parallel runner refuses Python, DuckDB, `jq -f` and multi-line programs. Where Python is available, port these (a port of the feature step is in `cla130_ttt_pressure_shadow.py`, not executed in this runner); the `jq` logic is the specification.

## Inputs

- `data/raw/nfl_week_2020..2025.csv`, `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` — nflverse weekly player rows (2026 through week 15).
- `research/claude_architect/reports/CLA-086_scripts/nfl_feat.jsonl` — game table: closing spread `sp` (positive = home favoured), total `tl`, starting-QB ids `hq` / `aq`, date `d`.
- `research/claude_architect/reports/CLA-086_scripts/nfl_wf_legs.jsonl` — walk-forward tail-total and alt-spread legs with pooled as-of probability `p0`.
- `research/claude_architect/reports/CLA-118_scripts/j.jsonl` — WR/TE player-games with CLA-081 walk-forward rung probabilities `p2`.
- `research/claude_architect/reports/CLA-088_scripts/legs_u.jsonl` — Dabble unique-leg table.
- `data/_guardian_paid_feeds/pff/2026-12-26/passing_summary.csv` and `CLA-118_scripts/pff_team.jsonl` — PFF snapshot (validation only, never a walk-forward input).

## Outputs

| File | Rows | Content |
|---|---:|---|
| `tg.jsonl` | 3,842 | Team-game: `att, cmp, py, sk` (sacks taken), `pay` (air yards), `ptd, pint`, `qcar` (QB carries), `dsk`, `dqh` (sacks and QB hits made by this team's defenders), `qb` (primary passer id) |
| `qb.jsonl` | 4,392 | Quarterback game rows: `cmp, att, py, ptd, pint, sk, pay, car, ry` |
| `def.jsonl` | 71,405 | Defender game rows (DL, LB, DB): `sk`, `qh`, `tk` (solo + assisted tackles) |
| `pff_qb.jsonl` | 96 | PFF passing snapshot rows: `ttt` (average time to throw), `db`, `press`, `sacks`, `scr`, `adot` |
| `tf.jsonl` | 3,842 | Team-game feature table, strictly prior: `q` (listed starter, last 8 games with 15+ attempts in this and the previous season), `d` (opponent defence, last 8 games), `o` (own offence, last 8 games), `itt` (implied team total), `cur` (the listed starter's line in this game), `team` (team line) |
| `legs_qb.jsonl` | 42,769 | QB legs, test seasons 2022–2026: `mk` (`py`, `cmp`, `td`, `sk`), `k` rung, `ty` (`floor` = YES at or above k, `ceil` = NO at k, i.e. stays under, `mech` = sacks check), `y`, `pA`, `p0` (baseline), `F` (features), `p1` (baseline plus one feature), `pf` (hold, then pressure, then product), `b` (fitted slope) |
| `legs_rc.jsonl` | 61,000 | WR/TE legs, add-on test seasons 2023–2026: `mk`, `i` rung index (0, 1, 2, 4, 5), `p0` = CLA-081 `p2`, `F`, `p1`, `b` |
| `legs_tt.jsonl` | 13,980 | Tail-total and alt-spread legs 2022–2026: `c` class, `p0`, `G` (game features), `p1`, `b` |
| `legs_df.jsonl` | 27,939 | Defender under-0.5-sacks legs, pooled baseline |
| `legs_df2.jsonl` | 27,939 | Same legs, baseline fitted separately for DL, LB and DB; adds `zs`, `osk` features and `p1.full` (QB sack rate, then hold twin) |

Rung index for `legs_rc.jsonl`: receiving yards 15, 25, 40, 75, 100; receptions 2, 3, 4, 6, 8.

Disk: the folder is about 133 MB. The five `legs_*.jsonl` files (121 MB) and `def.jsonl` (11 MB) are regenerable from the programs below in roughly ten minutes and can be deleted; `tg.jsonl`, `qb.jsonl` and `tf.jsonl` (4 MB) are the ones worth keeping.

## Feature definitions (all strictly prior to the game)

League constants are 2020–2021 season totals; z-score means and SDs are from 2020–2021 eligible QB starts (747 rows). Nothing from 2022 onward enters a constant.

```
qsk  = (q.sk  + 9.12) / (q.att + q.sk + 150)                 z: (qsk  - 0.05895) / 0.01335
qscr = (q.car + 14.4) / (q.att + q.sk + q.car + 150)         z: (qscr - 0.09325) / 0.03903
adot = (q.pay + 1173) / (q.att + 150)                        z: (adot - 7.885)   / 0.6032
hraw = 0.5*z(qscr) + 0.3*z(qsk) + 0.2*z(adot)
hold = (hraw - 0.0000780) / 0.72381                          QB hold-time twin
dpr  = ((d.qha + 22.5) / (d.att + d.sk + 150) - 0.15009) / 0.01943    opponent defence QB-hit rate
dskz = ((d.sk  + 9.12) / (d.att + d.sk + 150) - 0.06024) / 0.01111    opponent defence sack rate
olp  = ((o.qha + 22.5) / (o.att + o.sk + 150) - 0.14815) / 0.02416    own offence QB hits allowed
osk  = ((o.sk  + 9.12) / (o.att + o.sk + 150) - 0.0589)  / 0.01243    own offence sack rate
hxd  = hold * dpr                     pure interaction
txp  = hold * dpr + olp               the CLA-066 section 6.4 form
mis  = (hold + dpr + olp) / 1.732     additive mismatch
itt  = tl/2 + sp/2 (home) or tl/2 - sp/2 (away)
```

Eligibility: listed starter has 6+ prior qualifying games (`q.n >= 6`), defence and offence have 4+ prior games, the starter has a stat row.

## Build programs

### B1. Team-game table

```
cat data/raw/nfl_week_2020.csv data/raw/nfl_week_2021.csv data/raw/nfl_week_2022.csv data/raw/nfl_week_2023.csv data/raw/nfl_week_2024.csv data/raw/nfl_week_2025.csv data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv | jq -R -n -c 'def n($r; $i): ($r[$i] | if . == "" or . == "NA" or . == null then 0 else (tonumber? // 0) end); reduce (inputs | gsub("\"[^\"]*\"";"") | split(",") | select(.[0] != "player_id" and (.[9] // "") != "")) as $r ({}; ($r[9] + "|" + $r[10]) as $k | n($r;13) as $att | .[$k] |= ((. // {g: $r[9], s: n($r;6), w: n($r;7), st: $r[8], tm: $r[10], opp: $r[11], att:0, cmp:0, py:0, sk:0, pay:0, ptd:0, pint:0, qcar:0, dsk:0, dqh:0, qb:null, qbn:null, qa:0}) | .att += $att | .cmp += n($r;12) | .py += n($r;14) | .ptd += n($r;15) | .pint += n($r;16) | .sk += n($r;17) | .pay += n($r;21) | .dsk += n($r;70) | .dqh += n($r;72) | (if $r[3] == "QB" then .qcar += n($r;32) else . end) | (if $att > .qa then (.qa = $att | .qb = $r[0] | .qbn = $r[2]) else . end))) | .[]' > research/claude_architect/reports/CLA-130_scripts/tg.jsonl
```

Column positions (0-based) were checked against the header of the 2020, 2022, 2024 and 2026 files: 70 `def_sacks`, 72 `def_qb_hits`. Season sack rates (0.059–0.070) and QB-hit rates (0.149–0.168) per dropback match league norms.

### B2. Quarterback and defender rows

`qb.jsonl`: `grep -h ",QB,QB,"` over the same seven files, then `jq -R -c` keeping columns 0, 2, 6–17, 21, 32, 33 for rows with attempts. `def.jsonl`: the same files filtered to position group DL, LB or DB, keeping columns 0, 2, 3, 4, 6–11, 70 (`sk`), 72 (`qh`) and 64 + 66 (`tk`).

### B3. Feature table

```
jq -s -c 'def sm(f): map(f) | add // 0; (map(select(.dqh != null)) | map(. + {t: (.s * 100 + .w)})) as $TG | (map(select(.pid != null)) | map(. + {t: (.s * 100 + .w)})) as $Q | (reduce (.[] | select(.tl != null)) as $x ({}; .[$x.g] = $x)) as $GM | (reduce $TG[] as $x ({}; .[$x.g + "|" + $x.tm] = $x)) as $K | ($TG | map(. + {qha: ($K[.g + "|" + .opp].dqh // 0)})) as $TG2 | ($TG2 | group_by(.tm) | map({key: .[0].tm, value: sort_by(.t)}) | from_entries) as $OH | ($TG2 | group_by(.opp) | map({key: .[0].opp, value: sort_by(.t)}) | from_entries) as $DH | ($Q | group_by(.pid) | map({key: .[0].pid, value: sort_by(.t)}) | from_entries) as $QH | $TG2[] | . as $x | ($OH[$x.tm] | map(select(.t < $x.t and .s >= $x.s - 1))) as $opall | ($opall | .[-8:]) as $op | ($DH[$x.opp] | map(select(.t < $x.t and .s >= $x.s - 1)) | .[-8:]) as $dp | ($opall | if length > 0 then .[-1].qb else null end) as $eqb | $GM[$x.g] as $gm | (if $gm == null then null elif $gm.h == $x.tm then $gm.hq else $gm.aq end) as $sq | ($QH[$sq // "none"] // []) as $qall | ($qall | map(select(.t < $x.t and .s >= $x.s - 1 and .att >= 15)) | .[-8:]) as $qh | ($qall | map(select(.t == $x.t)) | .[0]) as $cur | {g: $x.g, s: $x.s, w: $x.w, st: $x.st, t: $x.t, tm: $x.tm, opp: $x.opp, sq: $sq, eqb: $eqb, qb: $x.qb, qbn: $x.qbn, home: (if $gm != null and $gm.h == $x.tm then 1 else 0 end), sp: ($gm.sp // null), tl: ($gm.tl // null), itt: (if $gm == null then null elif $gm.h == $x.tm then ($gm.tl / 2 + $gm.sp / 2) else ($gm.tl / 2 - $gm.sp / 2) end), roof: ($gm.roof // null), o: {n: ($op | length), att: ($op | sm(.att)), sk: ($op | sm(.sk)), qha: ($op | sm(.qha))}, d: {n: ($dp | length), att: ($dp | sm(.att)), sk: ($dp | sm(.sk)), qha: ($dp | sm(.qha)), cmp: ($dp | sm(.cmp)), py: ($dp | sm(.py))}, q: {n: ($qh | length), att: ($qh | sm(.att)), sk: ($qh | sm(.sk)), car: ($qh | sm(.car)), pay: ($qh | sm(.pay)), pys: ($qh | map(.py)), cmps: ($qh | map(.cmp)), atts: ($qh | map(.att)), tds: ($qh | map(.ptd))}, team: {att: $x.att, cmp: $x.cmp, py: $x.py, sk: $x.sk, ptd: $x.ptd, pint: $x.pint, qha: $x.qha}, cur: (if $cur == null then null else {nm: $cur.nm, att: $cur.att, cmp: $cur.cmp, py: $cur.py, sk: $cur.sk, car: $cur.car, ptd: $cur.ptd, pint: $cur.pint} end)}' research/claude_architect/reports/CLA-130_scripts/tg.jsonl research/claude_architect/reports/CLA-130_scripts/qb.jsonl research/claude_architect/reports/CLA-086_scripts/nfl_feat.jsonl > research/claude_architect/reports/CLA-130_scripts/tf.jsonl
```

Point-in-time guards: every history lookup is `select(.t < $x.t and .s >= $x.s - 1)` with `t = season*100 + week`; the window is the last 8 such games.

## Walk-forward programs

Shared functions (used by every model pass):

```
def cl: if . < 0.000001 then 0.000001 elif . > 0.999999 then 0.999999 else . end;
def lg: cl | (. / (1 - .)) | log;
def sgm: 1 / (1 + ((0 - .) | exp));
def fit2: . as $R | reduce range(0; 10) as $i ([0, 0]; . as $c | (reduce $R[] as $r ([0,0,0,0,0]; (($r.o + $c[0] + $c[1] * $r.x) | sgm) as $p | ($p * (1 - $p)) as $w | [.[0] + ($r.y - $p), .[1] + ($r.y - $p) * $r.x, .[2] + $w, .[3] + $w * $r.x, .[4] + $w * $r.x * $r.x])) as $g | ($g[2] * ($g[4] + 0.01) - $g[3] * $g[3]) as $det | if ($det | fabs) < 0.000000000001 then $c else [$c[0] + (($g[4] + 0.01) * $g[0] - $g[3] * $g[1]) / $det, $c[1] + ($g[2] * $g[1] - $g[3] * $g[0]) / $det] end);
def ap($c; $o; $x): ($o + $c[0] + $c[1] * $x) | sgm;
```

`fit2` is a two-parameter logistic (intercept and slope) with an offset `o`, fitted by ten Newton steps. Models are built as chains of such fits, each using the previous stage as the offset.

| Pass | Rows | Baseline chain (fit on seasons before the test season) | Add-on features (each fitted alone on the baseline offset) | Test seasons |
|---|---|---|---|---|
| W1 `legs_qb.jsonl` | eligible QB starts x 19 rungs | A: `(mean of prior values - k) / scale` (75 yards, 6 completions, 1 TD; sack rungs use `z(qsk)`); B: `(itt - 22) / 5`; C: opponent prior-8 pass yards per attempt, `((d.py + 1050) / (d.att + 150) - 7) / 0.5` | `hold, dpr, dskz, olp, hxd, txp, mis`; `pf` = hold, then dpr, then hxd | 2022–2026 |
| W2 `legs_rc.jsonl` | `j.jsonl` rows with features (15,434 of 18,732) | CLA-081 `p2` (already walk-forward) | `hold, dpr, olp, hxd, txp, mis` | 2023–2026 |
| W3 `legs_tt.jsonl` | `nfl_wf_legs.jsonl` rows 2020+ with both sides eligible (18,525 of 28,815) | CLA-086 pooled `p0` | `gpress` = sum over sides of (dpr + olp) / 2; `ghold` = sum of hold / 1.414; `gtxp` = sum of txp / 1.414; `ghxd` | 2022–2026 |
| W4 `legs_df.jsonl` | defenders with 6+ prior games and 2+ prior tackles per game | A: prior sacks per game shrunk with 4 games at the position mean (DL 0.25, LB 0.12, DB 0.02); B: prior QB hits per game; C: `(tl - 2*itt_opp) / 7` | opponent offence `hold, zq, olp, dpr, hxd, mis` | 2022–2026 |
| W5 `legs_df2.jsonl` | same rows | same chain fitted separately per position group | `hold, zq, zs, osk, olp, dpr, mis`; `p1.full` = zq then hold | 2022–2026 |

Rungs in W1: pass yards YES 150, 175, 200, 225; pass yards NO 275, 300, 325, 350; completions YES 12, 15, 18, 20; completions NO 25, 28, 30; pass TDs YES 1+, NO 3+; sacks taken 3+, 4+ (mechanism check only). A defender leg hits when sacks < 0.5 (a half sack is a miss).

## Evaluation functions

- `stats($f)`: mean of `(y - p1[f])^2 - (y - p0)^2` over test legs (negative = the feature helps), a week-clustered standard error (`k = season*100 + week`; tail totals cluster on the first seven characters of the game id), mean fitted slope and the count of test seasons with a negative sum.
- `ctr`: difference in mean residual `y - p0` between flagged and unflagged legs with a week-clustered standard error.
- `wf`: for test seasons 2023–2026, refit an intercept and a flag shift on earlier out-of-sample legs inside the 90%+ zone, then score the next season.

## Traps met in this run

- A Dabble row has a numeric `q` field; filter table rows by a field the other file lacks (`.lg == null`, `.pg == null`) before touching `.q.n`.
- An empty calibration bucket makes `add / length` fail with "null and number cannot be divided"; guard on `length == 0`.
- The 0.975+ bucket of the defender baseline is empty by construction (two-parameter fits cap near 0.97).
- Dabble sack legs carry `result: "ungraded_nobox"`; they grade from `def.jsonl` by a letters-only name key and the team's first game on or after the slip date.
