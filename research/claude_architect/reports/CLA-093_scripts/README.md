# CLA-093 reproduction notes

Run from the repo root. Read-only on `data/` and on other reports' extracts; writes only into this folder. No SQLite, parquet or network source was opened.

Python and DuckDB were refused in the worker session, so every executed program is an inline single-line `jq` call (no apostrophes, no comment lines, negative constants written `(0 - x)`). Each was run by hand on 2026-12-26 PT. `cla093_feed_features.py` was written but **not executed**; run its `--selftest` first.

`R=research/claude_architect/reports`, `OUT=$R/CLA-093_scripts`, `BBI=data/_guardian_paid_feeds/bball_index/2026-12-26`, `CTG=data/_guardian_paid_feeds/cleaning_the_glass/2026-12-26`, `XW=research/matchup_features/cos100_paid_feeds/normalized/2026-12-26/crosswalk_players_2026-12-26.csv`

## Files

| File | Rows | Content |
|---|---:|---|
| `feed_players.jsonl` | 894 | One row per vendor row with ESPN `id`. `src: "bbi"` (505): `vid, team, arch, orole, drole, age, min, lebron, ol, dl, sc, rsc, rsm, pcv, grav, scsme, play_pct, fin_pct, rimprot_pct, rimdet, md, help_pct, piso_pct, dplay, post, gol`. `src: "ctg"` (389): `team, pos, age, min, mpg, usg, psa, astp, astusg, tovp, diff, o_pts, o_efg, o_orb, o_ftr, d_pts, d_efg, d_orb, d_ftr` (the `o_`/`d_` fields are on-minus-off differences) |
| `reb_oof.jsonl` | 4 + 11,683 | Weight rows (`fold`, `w0, w1, w2, w2e, w3`) then out-of-fold rows: `g, id, nm, t, sd, b` (block 1-4), `k, mu, r36, pmin, l3, gl, bv` (BBI big role, leak-suspect), `be` (ESPN centre), `drole, envx, vac, min, reb, y, p0, p1, p2, p2e, p3` |
| `reb_oof_minutes.jsonl` | 5 + 11,683 | Weight rows for folds 1-5 (`w0, ws, wb, wm`; fold 5 is trained on all rows and has no test rows) then rows with `p0, ps, pb, pm` |
| `ptsfloor_oof.jsonl` | 4 + 2,556 | Weight rows (`w1, w2, w3, wl`) then rows: `k, mu, pmin, l3, gl, msd, fts, uz, tpd, opp, bl, usgv, odl, u36, hasf, star, pts, min, y, p0, p1, p2, p3, pl` |
| `cla093_feed_features.py` | — | Prototype extraction, ladder, flags, shadow-row writer. Not executed |

All `p*` values are P(stat >= rung `k`). For a NO leg use `1 - p`.

## 1. Vendor join (`feed_players.jsonl`)

```
grep -H "" $XW $BBI/lebron_2026-12-26.csv $BBI/offensive_grades_2026-12-26.csv $BBI/defensive_grades_2026-12-26.csv $CTG/players_offensive_overview_12_26_2026.csv $CTG/players_onoff_efficiency_12_26_2026.csv | jq -R -s -c 'def csv: ("," + .) | [match(",(\"[^\"]*\"|[^,]*)"; "g").captures[0].string | gsub("^\"|\"$"; "")]; def num: if . == null or . == "" or . == "-" then null else (gsub("[%+,]"; "") | tonumber) end; def tab($f): map(select(.f | endswith($f))) | (.[0].l | csv) as $h | .[1:] | map(.l | csv | . as $r | reduce range(0; $h | length) as $i ({}; .[$h[$i]] = $r[$i])); (split("\n") | map(select(length > 0) | gsub("\r"; "") | capture("^(?<f>[^:]+):(?<l>.*)$"))) as $L | ($L | tab("crosswalk_players_2026-12-26.csv") | map(select(.league == "NBA" and .mapping_status == "mapped"))) as $xw | ($xw | map(select(.source == "bball_index")) | reduce .[] as $r ({}; .[$r.vendor_entity_id] = $r)) as $XB | ($xw | map(select(.source == "cleaning_the_glass")) | reduce .[] as $r ({}; .[$r.vendor_name + "|" + $r.vendor_team] = $r)) as $XC | ... ' > $OUT/feed_players.jsonl
```

The elided tail builds the two row shapes listed above: BBI rows keyed by the `P.....` token in `player_url` through `$XB`, CtG rows keyed by `Player|Team` through `$XC`, each field through `num`. Parsing notes: lines are tagged with `grep -H` and split on the first colon; a comma is prepended before matching fields so an empty first column is not dropped; `\r` is stripped (the vendor files use CRLF); `min` values of 1,000+ are quoted with a comma.

Checks run: 505 + 389 rows; 0 rows without `id`; 384 distinct CtG ids, all present in BBI; 1 BBI row without a defensive role; Vucevic row = `On-Ball Big`, `Versatile Big`, `Anchor Big`, 389 minutes (BBI) and `Big`, 379 minutes, 14.6 per game, usage 16.0 (CtG).

## 2. Rebound ladder, arms A0-A3 (`reb_oof.jsonl`)

Input `cat $OUT/feed_players.jsonl $R/CLA-082_scripts/pg82.jsonl | jq -s -c`. The `clip`, `sig`, `mean`, `dot`, `solve` and `fit($rows; $K; $lam)` definitions are copied unchanged from `CLA-082_scripts/README.md` section 2 (7 Newton steps, ridge on all weights except the intercept). Row construction and arms:

```
(map(select(.src == "bbi")) | reduce .[] as $r ({}; .[$r.id] = $r)) as $BB | map(select(has("wr") and .pmin >= 5)) | (map(.sd) | unique) as $dates | ($dates | length) as $nd | (reduce range(0; $nd) as $i ({}; .[$dates[$i]] = (($i * 5 / $nd) | floor))) as $blk | [.[] | . as $r | ($r.wr | mean) as $mu | (($r.wr | add) / ($r.wm | add) * 36) as $r36 | ($r.wm[-3:] | mean) as $l3 | ((($l3 / $r.pmin) | clip(0.5; 3)) | log) as $g | (if ($BB[$r.id].drole == "Anchor Big" or $BB[$r.id].drole == "Mobile Big") then 1 else 0 end) as $bv | (if $r.pos == "C" then 1 else 0 end) as $be | (if $r.of == null or $r.tf == null then 0 else (($r.of.miss + $r.tf.miss - 95) / 5) end) as $envx | (((($r.v.frb) // 0) / 6) | clip(0; 3)) as $vac | (4, 6, 8, 10, 12, 14, 16) as $k | select($k >= $mu + 2 and $k <= $mu + 9) | (($k - 0.5 - $mu) / (($mu + 1) | sqrt)) as $z | {..., y: (if $r.reb >= $k then 1 else 0 end), x0: [1, $z, ($z * $z), ((($mu + 1) | log) - 1.8)], xg: [$g, ($g * $z)], xv: [$bv, ($bv * $g)], xe: [$be, ($be * $g)], xc: [$envx, $vac]}] as $legs | [range(1; 5) as $F | ($legs | map(select(.b < $F))) as $tr | ($legs | map(select(.b == $F))) as $te | fit($tr | map({x: .x0, y}); 4; 0.5) as $w0 | fit($tr | map({x: (.x0 + .xg), y}); 6; 1) as $w1 | fit($tr | map({x: (.x0 + .xg + .xv), y}); 8; 1) as $w2 | fit($tr | map({x: (.x0 + .xg + .xe), y}); 8; 1) as $w2e | fit($tr | map({x: (.x0 + .xg + .xe + .xc), y}); 10; 1) as $w3 | ...]
```

Arms: `p0` = x0; `p1` = x0 + xg; `p2` = x0 + xg + xv (vendor role, leak-suspect); `p2e` = x0 + xg + xe; `p3` = x0 + xg + xe + xc.

## 3. Rebound ladder, minutes arms (`reb_oof_minutes.jsonl`)

Input `$R/CLA-082_scripts/pg82.jsonl` alone. Same folds, plus fold 5 (train on everything). Feature vectors:

```
def shp($k; $m): (($k - 0.5 - $m) / (($m + 1) | sqrt)) as $z | [1, $z, ($z * $z), ((($m + 1) | log) - 1.8)];
x0: shp($k; $mu)
xs: (shp($k; ($r36 * $l3 / 36)) + [$be])
xb: (shp($k; ($r36 * (0.5 * $l3 + 0.5 * $r.pmin) / 36)) + [$be])
xm: (shp($k; ($r36 * ([$l3, $r.pmin] | max) / 36)) + [$be])
fit(...; 4; 0.5) for x0 and fit(...; 5; 0.5) for the other three
```

Fold-5 weights (used in the report and the Python file): `w0 = [-0.315, -1.312, -0.007, -0.414]`, `ws = [-0.762, -1.099, -0.058, -0.682, 0.555]`, `wb = [-0.47, -1.325, -0.018, -0.607, 0.542]`, `wm = [-0.736, -1.168, -0.065, -0.602, 0.485]`.

## 4. Points floor ladder (`ptsfloor_oof.jsonl`)

Input `cat $OUT/feed_players.jsonl $R/CLA-082_scripts/pg82.jsonl $R/CLA-067_scripts/feat.jsonl | jq -s -c`. Population `pmin >= 24` and last-20 mean points `>= 12`; rungs 5 to 35 with `mu - 20 <= k <= mu - 4`; `star = (mu >= 20 and pmin >= 28)`.

```
x0: [1, z, z*z, ln(mu + 1) - 3]
xm: [ln(clip(l3 / pmin; 0.5; 1.5)), ((x.sd10 // 3) - 3) / 2]
xs: [((0.44 * ft36 / u36) - 0.11) / 0.04, ((f.uast // 0.45) - 0.45) / 0.15, ((3 * mu.tpm / mu.pts) - 0.3) / 0.12]      (f, mu from CLA-067 feat; 0 when the row is missing)
xo: [((of.pa // 113.4) - 113.4) / 5, max(abs(tsp) - 6, 0) / 5]
xl: [((ctg.usg // 22) - 22) / 5, (team minutes-weighted D-LEBRON x 5 of the opponent // 0) / 2]      (vendor, leak-suspect)
```

Arms: `p0` = x0; `p1` = + xm; `p2` = + xs; `p3` = + xo; `pl` = x0 + xm + xl. Opponent team codes are mapped ESPN to BBI with `{GS: GSW, NY: NYK, SA: SAS, NO: NOP, UTAH: UTA, WSH: WAS}`.

## 5. Scoring passes

- Paired Brier and log-loss differences use the date-clustered function `cs(f)` from `CLA-082_scripts/README.md` section 4.
- Real legs: `cat <oof file> $R/CLA-053_scripts/nba_panel_box.jsonl | jq -s`, join key `gid | letters-only lowercase player name | rung`, filter `j == "ok" and ask != null`, market `player_rebounds` side `no` (1,339 joined) or `player_points` side `yes` (462 joined).
- Coverage of legs by vendor rows used a transliterating name key (diacritics folded, suffixes `jr, sr, ii, iii, iv` removed); coverage of player-games used the ESPN id directly.
- Twin fidelity: `cat $OUT/feed_players.jsonl $R/CLA-067_scripts/pg.jsonl | jq -s`, season totals per player from the 344 local box scores, players with 200+ local minutes (316), Pearson r against each vendor field.
- Dec 26 case: `grep` the ticker `KXNBAREB-26DEC26TORORL-ORLNVUCEVIC9-12` in `data/real_kalshi_combos.jsonl`; production fields from `data/predictions/nba_2026-12-26_1345.json` at `.players["nikola vucevic"]`.

## Traps met

- The Dec 26 vendor snapshot must not be joined to earlier games as a model input. Arms `p2` and `pl` do so on purpose and are labelled leak-suspect; neither beat its leak-free twin.
- `jq` key lookups on a null object return null, so `($r.v.frb) // 0` is safe, but `keys` on a missing player object aborts the whole program.
- The real-leg panel has standard tickers only (no `*PROT`).
