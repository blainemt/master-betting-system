# CLA-116 scripts and reproduction

Every number in the CLA-116 report came from single-line `jq` programs pasted inline. The research runner refused `python3` and DuckDB. No SQLite database and no parquet file was opened. Run from the repo root. `S` stands for `research/claude_architect/reports/CLA-116_scripts` and must be typed in full where shell variables are refused.

## Files

| File | Rows | What it is |
|---|---:|---|
| `panel_trk.jsonl` | 25,712 | Tracked Kalshi legs, Dec 3-25, from `CLA-090_scripts/legs_fl.jsonl`. `sp` sport, `ty` market, `sd` side, `d` slate date, `dn` day number, `g` game id, `a` last pregame ask, `m` last mid, `c` production `cal_p` at that quote, `c0`/`fa`/`fm` model, ask and mid at the first quote, `y` result, `lead` minutes from last quote to the first-recorded tip, `post` = 1 when the last quote is at or after that tip (32 rows) |
| `wf_cells_trk_L2.jsonl` | 8,646 | Walk-forward cell-days, finest cells (sport, market, side, band), sources `ask`, `mid`, `mod`, windows 7, 14, 999 days |
| `wf_cells_trk_L1.jsonl` | 1,953 | Same for `L1` (sport, market, side; p >= 0.70) and `L0` (sport; p >= 0.70) |
| `wf_cells_plc.jsonl` | 2,943 | Same on placed legs (`CLA-103_scripts/panel_plc.jsonl`); `ty` is `PROT` or `STD`; sources `ask`, `mod` (= `p_cal`); windows 14, 28, 999 |
| `wf_cells_dab.jsonl` | 2,085 | Same on Dabble graded unique legs (`CLA-088_scripts/legs_u.jsonl`); sources `pm` model, `q` Dabble no-vig, `pe` slip estimate; `L2` = league, stat, side; `L1` = league, side; `L0` = league |
| `cla116_calibration_tracker_proto.py` | | Prototype tracker. **Not executed.** First test: `--selftest` must print `selftest ok`; then `--replay S/panel_trk.jsonl` must print the golden block below |

Cell-day row: `S` source, `L` level, `W` window days, `k` cell, `D` test date, `wn`/`wK` training legs and dates, `wgap` trailing mean of (result - p), `wz` date-clustered z, `dl` shrunk logit shift, `n` test legs, `sy` test hits, `sx` sum of test p, `b0` sum of squared error raw, `b1` after the shift, `sp1` sum of shifted p.

## P1. Panel

```
jq -c 'def ts: .[0:19] + "Z" | fromdateiso8601; {sp:.s, ty:.m, sd, d:.tip[0:10], dn:((.tip[0:10] + "T00:00:00Z" | fromdateiso8601) / 86400), g:.gid, a:.la, m:.lm, c:.c1, c0, fa, fm, y:.hit, lead:(((.tip|ts) - (.lt|ts))/60|round), post:(if (.lt|ts) >= (.tip|ts) then 1 else 0 end), off_lt:.lt[19:], off_tip:.tip[19:]}' research/claude_architect/reports/CLA-090_scripts/legs_fl.jsonl > S/panel_trk.jsonl
```

All 25,712 rows carry the same UTC offset on both stamps, so dropping the offset before the comparison is safe on this file.

## P2. Walk-forward cell-days (writes `wf_cells_trk_L2.jsonl`)

```
jq -s -c 'def clip: if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end; def lg: (clip | (. / (1 - .)) | log); def sg: 1 / (1 + ((0 - .) | exp)); def band: if . < 0.70 then "b0_lt70" elif . < 0.80 then "b1_70_80" elif . < 0.85 then "b2_80_85" elif . < 0.90 then "b3_85_90" elif . < 0.95 then "b4_90_95" else "b5_95p" end; def nshift($rows): ($rows|map(.y)|add) as $sy | reduce range(0;6) as $i (0; . as $d | ($rows | map((.lx + $d) | sg)) as $p | $d + (($sy - ($p|add)) / (($p | map(. * (1 - .)) | add) + 0.000001))) | if . > 1.5 then 1.5 elif . < (0 - 1.5) then (0 - 1.5) else . end; def wstat($rows): ($rows|length) as $n | if $n == 0 then {n:0,K:0,gap:0,z:0} else (($rows|map(.y - .x)|add)/$n) as $r | ($rows | group_by(.d) | map(map(.y - .x - $r)|add)) as $c | ($c|length) as $K | (if $K > 1 then (((($K/($K-1)) * ($c|map(.*.)|add))|sqrt)/$n) else null end) as $se | {n:$n, K:$K, gap:$r, z:(if $se != null and $se > 0 then $r/$se else 0 end)} end; map(select(.post == 0)) as $R | ($R|map(.d)|unique) as $dates | ("ask","mid","mod") as $S | ($R | map(. + {x: (if $S=="ask" then .a elif $S=="mid" then .m else .c end)}) | map(select(.x != null and .x > 0 and .x < 1)) | map(. + {lx: (.x|lg), k: (.sp + "|" + .ty + "|" + .sd + "|" + (.x|band))})) | group_by(.k)[] | . as $cell | $dates[5:][] as $D | ($cell|map(select(.d == $D))) as $te | select(($te|length) > 0) | $te[0].dn as $Dn | (7,14,999) as $W | ($cell | map(select(.dn < $Dn and .dn >= ($Dn - $W)))) as $tr | wstat($tr) as $w | (if $w.n >= 30 then (nshift($tr) * ($w.n / ($w.n + 200))) else 0 end) as $dl | {S:$S, L:"L2", W:$W, k:$cell[0].k, D:$D, wn:$w.n, wK:$w.K, wgap:$w.gap, wz:$w.z, dl:$dl, n:($te|length), sy:($te|map(.y)|add), sx:($te|map(.x)|add), b0:($te|map((.y - .x)*(.y - .x))|add), b1:($te|map(((.lx + $dl)|sg) as $p | (.y - $p)*(.y - $p))|add), sp1:($te|map((.lx + $dl)|sg)|add)}' S/panel_trk.jsonl > S/wf_cells_trk_L2.jsonl
```

Variants:
- `L1`/`L0`: add `("L1","L0") as $L`, require `.x >= 0.70`, and set `k` to `.sp + "|" + .ty + "|" + .sd` or `.sp`.
- Placed legs: first `map({sp, ty:(if .prot then "PROT" else "STD" end), sd, d, dn:((.d + "T00:00:00Z"|fromdateiso8601)/86400), a, c, y})`; sources `("ask","mod")`; windows `(14,28,999)`; no `post` filter.
- Dabble: first `map(select(.hit != null and (.lg == "nba" or .lg == "nhl" or .lg == "nfl"))) | map({sp:.lg, ty:.stat, sd:.side, d:.date, dn:..., pm, q, pe, y:.hit})`; sources `("pm","q","pe")`; keys without a band.

Design: test dates start at the sixth slate date; training is every earlier date inside the window for the same cell; the shift is fit on the training legs only, clamped to 1.5 logits and multiplied by n/(n+200); no shift below 30 training legs.

## P3. Alert states and refit policies (report 5.1 to 5.4)

`jq -s -r` over the cell-day files:

```
def ab: if . < 0 then (0 - .) else . end; def r4: if . == null then null else (.*10000|round/10000) end; def r6: if . == null then null else (.*1000000|round/1000000) end; def cse(f; $m): (group_by(.D) | map((map(f)|add) - $m * (map(.n)|add))) as $c | ($c|length) as $K | (map(.n)|add) as $N | if $K > 1 then ((($K/($K-1)) * ($c|map(.*.)|add))|sqrt)/$N else null end; map(. + {al: (if .wn >= 100 and .wK >= 4 and (.wgap|ab) >= 0.02 and (.wz|ab) >= 2 then (if .wgap < 0 then "OVER" else "UNDER" end) else "none" end)}) | group_by(.S + .L + (.W|tostring)) | .[] | . as $G | ($G[0] | [.S, .L, .W]) as $id | (($G | group_by(.al) | .[] | (map(.n)|add) as $N | ((map(.sy - .sx)|add)/$N) as $fg | ($id + ["STATE", .[0].al, length, $N, ((map(.wgap * .n)|add)/$N|r4), ($fg|r4), (cse(.sy - .sx; $fg)|r4), ((map(.b0)|add)/$N|r4), ((map(.b1)|add)/$N|r4), ((map(.sy - .sp1)|add)/$N|r4)]) | @tsv), ($G | (map(.n)|add) as $N | ((map(.b0)|add)/$N) as $B0 | ((map(if .al != "none" then (.b1 - .b0) else 0 end)|add)/$N) as $dg | ((map(.b1 - .b0)|add)/$N) as $da | ($id + ["POLICY", "all", length, $N, ($B0|r6), ($dg|r6), (cse((if .al != "none" then (.b1 - .b0) else 0 end); $dg)|r6), ($da|r6), (cse(.b1 - .b0; $da)|r6), ((map(.sy - .sx)|add)/$N|r4), ((map(.sy - (if .al != "none" then .sp1 else .sx end))|add)/$N|r4), ((map(.sy - .sp1)|add)/$N|r4)]) | @tsv))
```

STATE columns: source, level, window, tag, state, cell-days, test legs, trailing gap, forward gap, date-clustered SE, Brier raw, Brier shifted, gap after shift. POLICY columns: ..., Brier raw, refit-when-alerted minus raw, SE, refit-always minus raw, SE, gap raw, gap gated, gap always. Dabble used `.wn >= 60` and `(.wgap|ab) >= 0.03`.

Other passes built from the same cell-day rows:
- Threshold grid: loop `([50,0.02,2],[100,0.01,2],[100,0.02,1.5],[100,0.02,2],[100,0.02,2.5],[100,0.02,3],[100,0.03,2],[200,0.02,2],[200,0.03,2.5]) as $T`; sign agreement is the leg-weighted share of alerted cell-days with `((.sy - .sx) * .wgap) > 0`.
- Repeat tiers: sort each cell by `D`, attach the previous one and two states, classify first day, second day, third day or later.
- Binomial rule: `(.wgap|ab) / ((($pb * (1 - $pb)) / .wn)|sqrt) >= 2` with `$pb = .sx / .n` (the test-day mean p stands in for the training mean, an approximation).

## P4. Model cells against the mid (report 5.4)

P2 restricted to the model source with `m` present, expanding window, emitting per cell-day the sums of squared-error differences against the raw model for the shifted model `p1`, the mid, `min(p1, mid)` and `min(model, mid)`; then `def pol($name; f): (map(.n)|add) as $N | ((map(f)|add)/$N) as $m | [$name, length, $N, $m, cse(f; $m)]` for each policy.

## P5. Leakage scans (report section 4)

Forecast files:

```
cat data/predictions/nba_2026-12-*.json | jq -c 'def t: if . == null then null elif (length == 17) then (.[0:16] + ":00Z" | fromdateiso8601) else (.[0:19] + "Z" | fromdateiso8601) end; select(.players != null) | .date as $d | [.players[] | {tip:(.game_tip_utc|t), built:(.forecast_built_at|t), inj:(.injury_fetched_at|t), blow:(.blowout_asof|t), hist:.history_asof}] | {d:$d, n:length, bat:(map(select(.tip != null and .built != null and .built >= .tip))|length), iab:(map(select(.inj != null and .built != null and .inj > .built))|length), bab:(map(select(.blow != null and .built != null and .blow > .built))|length), hge:(map(select(.hist != null and .hist >= $d))|length), hgt:(map(select(.hist != null and .hist > $d))|length), notip:(map(select(.tip == null))|length), inj_old:(map(select(.inj != null and .built != null and (.built - .inj) > 10800))|length)}' | jq -s -c '{files:length, rows:(map(.n)|add), built_after_tip:(map(.bat)|add), inj_after_built:(map(.iab)|add), blow_after_built:(map(.bab)|add), hist_eq_or_after_slate:(map(.hge)|add), hist_after_slate:(map(.hgt)|add), no_tip:(map(.notip)|add), inj_older_3h:(map(.inj_old)|add)}'
```

Two files in that glob have no `players` object and are skipped by the `select`.

Residual slope with a game-clustered error (`e` = result minus first mid; `f1` = last mid minus first mid, the known post-timestamp feature; `f2` = first model minus first mid):

```
def slope(f): (map(f * f)|add) as $sff | ((map(f * .e)|add) / $sff) as $b | (group_by(.g) | map(map(f * (.e - $b * f))|add)) as $c | {b: $b, se: ((($c|map(. * .)|add)|sqrt) / $sff)};
```

Label lag: `(graded_at - event date 00:00 UTC)` in hours on `CLA-057_scripts/dataset_a_dedup.jsonl` (field `g`).

## Golden values

`--replay S/panel_trk.jsonl` (cluster rule, expanding window, finest cells) must print:

| Source | State | Cell-days | Legs | Forward gap | Brier raw | Brier shifted |
|---|---|---:|---:|---:|---:|---:|
| ask | OVERCONFIDENT | 50 | 1,071 | -0.0164 | 0.1304 | 0.1302 |
| ask | UNDERCONFIDENT | 23 | 429 | -0.0068 | 0.1472 | 0.1482 |
| ask | none | 921 | 17,630 | -0.0036 | 0.1270 | 0.1271 |
| mid | OVERCONFIDENT | 13 | 289 | +0.0061 | 0.1341 | 0.1348 |
| mid | UNDERCONFIDENT | 37 | 689 | +0.0145 | 0.1203 | 0.1202 |
| mid | none | 927 | 18,152 | +0.0045 | 0.1278 | 0.1280 |
| mod | OVERCONFIDENT | 84 | 3,324 | -0.0383 | 0.1173 | 0.1158 |
| mod | UNDERCONFIDENT | 39 | 1,248 | +0.0377 | 0.1356 | 0.1340 |
| mod | none | 788 | 14,558 | -0.0068 | 0.1354 | 0.1353 |

Other checks: 32 rows with `post` = 1; forecast scan 125 files, 32,332 player rows, 0 built after tip; pooled residual slope on `f1` 0.9798 (SE 0.1617), on `f2` 0.0588 (SE 0.0754).

## Runner notes

Single-line programs only; no comment lines, no `jq -f`. An unbalanced parenthesis surfaces as "unexpected end of file (Unix shell quoting issues?)". The two heavy P2 passes ran side by side in under a minute each.
