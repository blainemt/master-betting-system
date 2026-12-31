# CLA-903 scripts: NFL-11 walk-forward validation, pass 4

Claude Architect worker 4, 2026-12-30. Research only.

- Every number in the report came from inline single-line `jq` programs. `python3` and DuckDB needed approval in this runner and did not run; the Python in report §8.2 is **unexecuted**.
- No SQLite database, `-wal`/`-shm` file, parquet file or protected app was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command.
- **Holdout.** No result of a game on or after 2026-12-27 was read. `legs903.jsonl` ends with Dec 25 games. Schedule rows are filtered to `gameday < "2026-12-27"` inside the program before any score field is used. The PFF `2026-12-28` and `2026-12-29` snapshot folders were **not opened**.

`R` = `research/claude_architect/reports`, `S` = `R/CLA-903_scripts`. Run from the repo root.

## Files

| File | Rows | What |
|---|---:|---|
| `legs903.jsonl` | 34,428 | `R/CLA-601_scripts/legs601.jsonl` slimmed to `c, i, p, y, mk, s, w, g, pid, k, tm, f, tw, act, vacf, sh4, sn1, vol4, fav, tot` + `roof, temp, wind, gd` + `wx` (`indoor`, `unk`, `wind15`, `cold`, `calm`) |
| `pffd.jsonl` | 498 | Per PFF player: `a{}` = season-to-date totals in the Dec 26 09:18 PT snapshot; `d*` = Dec 27 06:47 PT snapshot minus Dec 26 (the two Dec 26 games) |
| `dec26_ladder.jsonl` | 448 | Kalshi `KXNFLREC`/`KXNFLRECYDS` quotes for CIN-IND and WAS-MIN (capture 2026-12-26 18:25 UTC) + ESPN box outcome `y` + `pf{}` charted game line and as-of traits + `played` |
| `games903.jsonl` | 977 | Game table 2023 to Dec 26, 2026: closing total `tl`, spread `sp`, `tot`, `mar`, each team's target-share-weighted as-of depth (`aA`, `aH`), `ad` = their mean, `dt = tot − tl`, `ds = mar − sp` |
| `t1_weather_role.json` | 4 | Class × weather bucket × (all, deep, lowrel, shallow), game-clustered |
| `t2_dec26_cells.json` | 1 | Dec 26 ladder: YES mid ≥ 0.85, NO (YES mid ≤ 0.15), miss lists with charted drops, as-of trait splits |
| `t4_dose_response.json` | 4 | Depth, snap-share, relative-catch and role-change bins; three flags by season |
| `t6_union_wf.json` | 2 | Walk-forward logit offsets for flagged / unflagged legs (fit on seasons < T) |
| `t6b_union_cells.json` | 2 | Union flag by season, flag-count gradient, same-size top-rating comparison, position, early/late weeks |
| `t7_contrast.json` | 2 | Week-clustered flagged − unflagged contrast; by rung; five single flags by season |
| `t8_selection_honest.json` | 2 | Contrast with the flag set chosen from earlier seasons (cut −1.0); part-time or low-catch; deep vs shallow by period |
| `t8b_selection_sensitivity.json` | 1 | Same at cuts −0.9 and −1.75 |
| `t9_tail_totals.json` | 1 | Tail-total and tail-spread rates by combined-depth tercile, pooled and with prior-season cuts |

Cell arrays written by `cl` are `[legs, clusters, hit %, rated %, gap pts, clustered SE pts]`.

## Helpers

Team-game clustered cell:
```
def cl: if length==0 then null else (group_by(.g+"|"+.tm) | map({a:(map(.y - .p)|add), n:length})) as $C | ($C|map(.n)|add) as $N | (($C|map(.a)|add)/$N) as $m | [$N, ($C|length), ((map(.y)|add)/$N*1000|round/10), ((map(.p)|add)/$N*1000|round/10), ($m*1000|round/10), ((($C|map((.a - $m*.n)*(.a - $m*.n))|add)|sqrt)/$N*1000|round/10)] end;
```
Week-clustered contrast of a flag `fx` (flagged gap − unflagged gap, linearised SE):
```
def ctx(fx): (group_by(.s*100 + .w) | map({af:((map(select(fx)|(.y - .p))|add) // 0), nf:(map(select(fx))|length), au:((map(select(fx|not)|(.y - .p))|add) // 0), nu:(map(select(fx|not))|length)})) as $C | ($C|map(.nf)|add) as $NF | ($C|map(.nu)|add) as $NU | (($C|map(.af)|add)/$NF) as $mf | (($C|map(.au)|add)/$NU) as $mu | {nf:$NF, nu:$NU, gf:($mf*1000|round/10), gu:($mu*1000|round/10), d:(($mf - $mu)*1000|round/10), se:(($C|map(((.af - $mf*.nf)/$NF - (.au - $mu*.nu)/$NU) | . * .)|add|sqrt)*1000|round/10)};
```
Union flag: `def fl: (.f.deep or .f.part or .f.lowrel);`

## Build programs (as run)

**legs903.jsonl**
```
grep -E '^202[3-6]_' data/raw/nfl_games.csv | cat - R/CLA-601_scripts/legs601.jsonl | jq -R -c -n 'reduce inputs as $l ({G:{}, L:[]}; if ($l|startswith("{")) then .L += [($l|fromjson)] else (($l|gsub("\"[^\"]*\"";"")|split(",")) as $a | if ($a[2]=="REG" and $a[4] < "2026-12-27") then .G[$a[0]] = {roof:$a[33], temp:(if $a[35]=="" then null else ($a[35]|tonumber) end), wind:(if $a[36]=="" then null else ($a[36]|tonumber) end), gd:$a[4]} else . end) end) | .G as $G | .L[] | . as $x | ($G[$x.g]) as $w | select($w != null) | {c, i, p, y, mk, s, w, g, pid, k, tm, f, tw, act, vacf, sh4, sn1, vol4, fav, tot} + $w + {wx: (if ($w.roof=="dome" or $w.roof=="closed") then "indoor" elif $w.wind == null then "unk" elif $w.wind >= 15 then "wind15" elif $w.temp <= 32 then "cold" else "calm" end)}' > S/legs903.jsonl
```

**pffd.jsonl** (PFF column positions, 0-based: 4 games, 5 depth, 9 contested receptions, 10 contested targets, 12 drop rate, 13 drops, 24 inline snaps, 29 pass plays, 32 receptions, 33 route rate, 34 routes, 35 slot rate, 36 slot snaps, 38 targets, 41 wide snaps, 42 yards, 43 YAC, 46 YPRR; every row has 47 fields)
```
grep -H "" data/_guardian_paid_feeds/pff/2026-12-26/receiving_summary.csv data/_guardian_paid_feeds/pff/2026-12-27/receiving_summary.csv | jq -R -s -c 'def n: (tonumber? // 0); def nk: ascii_downcase | gsub("[^a-z]"; "") | sub("(jr|sr|iii|ii|iv)$"; ""); split("\n") | map(select(length>0) | capture("^(?<f>[^:]+):(?<l>.*)$")) | map(select(.l|startswith("player,")|not)) | map((.l|split(",")) as $a | {d:(if (.f|test("12-27")) then 1 else 0 end), nm:$a[0], id:$a[1], pos:$a[2], tm:$a[3], gp:($a[4]|n), adot:($a[5]|n), crec:($a[9]|n), ctgt:($a[10]|n), droprate:($a[12]|n), drops:($a[13]|n), inl:($a[24]|n), pp:($a[29]|n), rec:($a[32]|n), route_rate:($a[33]|n), routes:($a[34]|n), slot_rate:($a[35]|n), slot:($a[36]|n), tgt:($a[38]|n), wide:($a[41]|n), yds:($a[42]|n), yac:($a[43]|n), yprr:($a[46]|n)}) | group_by(.id) | map((map(select(.d==0))[0]) as $a | (map(select(.d==1))[0]) as $b | select($b != null) | ($a // {gp:0,crec:0,ctgt:0,drops:0,inl:0,pp:0,rec:0,routes:0,slot:0,tgt:0,wide:0,yds:0,yac:0,adot:null,droprate:null,route_rate:null,slot_rate:null,yprr:null}) as $a | {src:"pff", nk:($b.nm|nk), nm:$b.nm, id:$b.id, pos:$b.pos, tm:$b.tm, dgp:($b.gp-$a.gp), dtgt:($b.tgt-$a.tgt), drec:($b.rec-$a.rec), ddrops:($b.drops-$a.drops), dctgt:($b.ctgt-$a.ctgt), dcrec:($b.crec-$a.crec), droutes:($b.routes-$a.routes), dpp:($b.pp-$a.pp), dslot:($b.slot-$a.slot), dwide:($b.wide-$a.wide), dinl:($b.inl-$a.inl), dyds:($b.yds-$a.yds), dyac:($b.yac-$a.yac), a:{gp:$a.gp, tgt:$a.tgt, rec:$a.rec, drops:$a.drops, ctgt:$a.ctgt, crec:$a.crec, routes:$a.routes, pp:$a.pp, slot:$a.slot, wide:$a.wide, inl:$a.inl, yds:$a.yds, adot:$a.adot, droprate:$a.droprate, route_rate:$a.route_rate, slot_rate:$a.slot_rate, yprr:$a.yprr}}) | .[]' > S/pffd.jsonl
```
Cleanliness check: `jq -s 'map(select(.dgp != 0 or .droutes != 0 or .dtgt != 0)) | group_by(.tm) | map({tm:.[0].tm, n:length})' S/pffd.jsonl` must return only teams that played between the two captures (here CIN, IND, MIN, WAS, plus one CHI row with `dtgt` −1).

**dec26_ladder.jsonl**
```
cat data/raw/weekend_football/20261226T1820/52020c49cb9e8c0e015a2f799c247b159f5263d2a9f5bc9f09cb77ca5fb65f66.json data/raw/weekend_football/20261226T1820/a91fc4f1eb82e8b1a7f020c39614731d3ca319acb571c4357de6d4e755359568.json R/CLA-416_scripts/espn_rec_box_dec25_26.jsonl S/pffd.jsonl | jq -c -n 'def nk: ascii_downcase | gsub("[^a-z]"; "") | sub("(jr|sr|iii|ii|iv)$"; ""); reduce inputs as $r ({Q:[], B:{}, P:{}}; if ($r|type)=="object" and ($r|has("data")) then .Q += [$r | .. | objects | select(has("ticker") and (.ticker|test("KXNFLREC(YDS)?-26DEC26(CININD|WASMIN)"))) | {t:.ticker, mk:(if (.ticker|test("RECYDS")) then "recy" else "rec" end), nm:(.yes_sub_title|split(":")[0]), k:(.floor_strike|ceil), yb:(.yes_bid_dollars|tonumber), ya:(.yes_ask_dollars|tonumber), st:.status, tm:(.ticker|split("-")[2][0:3])}] elif ($r|has("st")) then (if ($r.d|test("2026-12-26T21|2026-12-27T01")) then .B[($r.nm|nk)] = {rec:($r.st.receptions|tonumber), yds:($r.st.receivingYards|tonumber), tgt:($r.st.receivingTargets|tonumber), btm:$r.tm} else . end) elif ($r.src=="pff") then (if ($r.tm|test("CIN|IND|MIN|WAS")) then .P[$r.nk] = $r else . end) else . end) | .B as $B | .P as $P | .Q[] | . as $q | ($q.nm|nk) as $n | ($B[$n]) as $b | ($P[$n]) as $p | $q + {nk:$n, mid:(($q.yb+$q.ya)/2), w:($q.ya-$q.yb), box:($b != null), rec:($b.rec // 0), yds:($b.yds // 0), tgt:($b.tgt // 0), pf:(if $p == null then null else {pos:$p.pos, dtgt:$p.dtgt, drec:$p.drec, ddrops:$p.ddrops, dctgt:$p.dctgt, dcrec:$p.dcrec, droutes:$p.droutes, dpp:$p.dpp, dslot:$p.dslot, dwide:$p.dwide, dyds:$p.dyds, a:$p.a} end)} | . + {y:(if .mk=="rec" then (if .rec >= .k then 1 else 0 end) else (if .yds >= .k then 1 else 0 end) end), played:((.box) or ((.pf.droutes // 0) > 0))}' > S/dec26_ladder.jsonl
```
The two capture files are the only ones in that folder holding Dec 26 receiving tickers (`grep -l` on the ticker pattern). The box rows dated `2026-12-26T21:30Z` and `2026-12-27T01:00Z` are the two Dec 26 PT games; the `2026-12-26T01:15Z` rows are the Dec 25 night game and are excluded.
Graded set = `played and yb > 0 and ya < 1` (415 quotes). `played` = has a box row or ran at least one charted route.

**games903.jsonl**: same raw-line trick as `legs903`; per `g|tm` keep `[sh4, tw.adot]` per `pid` (rows with non-null depth and `sh4 > 0`), team twin = Σ sh4·adot ÷ Σ sh4; schedule columns 8 away score, 10 home score, 26 spread (positive = home favoured), 29 total.

## Cell programs

- **T1:** `map(select(.c|test("YES_floor|NO_tight"))) | group_by(.c) | … group_by(.wx) | {all:cl, deep, lowrel, shallow}` with `cl` clustered on `.g`.
- **T4:** bins `adot` < 6, 6–8, 8–10, 10–12, 12–14, 14+; `snsh` < 0.35, 0.35–0.5, 0.5–0.65, 0.65–0.8, 0.8+; `crel` < −0.08, −0.08 to −0.03, ±0.03, 0.03–0.08, > 0.08; role change `sn1 − tw.snsh` ≤ −0.15, −0.15 to −0.05, ±0.05, 0.05–0.15, ≥ 0.15.
- **T6:** `fitb` (Newton, 12 steps, logit offset on `p`) on seasons < T separately for `fl` and `fl|not`; paired Brier difference clustered on season-week; T = 2024, 2025, 2026.
- **T7:** `ctx(fl)` over all seasons, `s >= 2024`, by season, by position, `p >= 0.95`; `group_by(.i)` for the rung check; single flags `deep, shallow, part, lowrel, hiyac` by season.
- **T8 / T8b:** season-specific flag sets. Cut −1.0: 2024 all five; 2025 shallow, part, lowrel, hiyac; 2026 part, lowrel. Cut −0.9: 2024 and 2025 all five; 2026 deep, part, lowrel. Cut −1.75: 2024 part, lowrel, hiyac; 2025 and 2026 part, lowrel. The earlier-season pooled gaps behind these sets were computed by hand from the per-season cells in `t7_contrast.json`.
- **T9:** `no_over14 = dt < 13.5`, `yes_over_m14 = dt > -13.5`, favourite-side ATS margin `(if .sp >= 0 then .ds else (0 - .ds) end)` `< 13.5`, `< 20.5`, `> -13.5`; terciles of `ad` pooled and from seasons < T.

## Traps found

- A jq object key shorthand such as `{T, b1, …}` inside a long one-line program raised a harness-side parse error; writing `{yr:.yr, …}` fixed it.
- `legs601.jsonl` classes nest (one player-game appears in `NO_tight`, `NO_r4`, `NO_r5`). Quote `NO_tight_*` only.
- Clustered SEs collapse in cells that hit near 100%; use an exact binomial tail there.
- The schedule file's temperature and wind are game-time readings and are missing for 105 of 150 outdoor 2026 games.
- Several extracts named in the CLA-137, 227 and 416 READMEs are no longer on disk; `legs601.jsonl` is the surviving panel.
