# CLA-498 helper files

Brief: cross-sport transfer of "QB off-target / inaccurate throw %" (catalog NFL-01). Written 2026-12-27 by Claude Architect Worker 8. The report is `../cla-498_cross_sport_transfer_qb_off_target_inaccurate_throw.md`.

Every number in the report was computed with the single-line `jq` programs below, run from this runner. `python3` was refused ("requires approval"), so no Python ran, no parquet was decoded, and no SQLite database was opened. Inputs are earlier research extracts (JSONL) and ESPN summary JSON files under `data/raw/`. Nothing here reads production state.

**Holdout:** NHL rows end 2026-12-22, NBA rows end 2026-12-25 and NFL rows end at 2026 week 16. The NCAAF extract `cfb_pass.jsonl` also contains rows dated 2026-12-27 because the summary folder holds them. The coverage pass (P9) counted them in aggregate (row count, date range and a pooled completion rate). Every analysis pass (P10) drops `d >= "2026-12-27"` first. No Dec 27+ result was looked at per game, team or player.

## Files

| File | Rows | Built by | Content |
|---|---:|---|---|
| `nhl_rows.jsonl` | 11,373 | P1 | Production v3 SOG pmf rows (CLA-149 `tb.jsonl`, 43 slates, Nov 1–Dec 22) joined to as-of shot counts from CLA-149 `wf.jsonl`. Fields: `ot` shrunk off-target share, `m0` prior-season share, `cs/cm/cb` as-of SOG/missed/blocked, `n` as-of games, `s` realised SOG, `sm` production mean, `fk/fp` tightest 90% YES floor rung and production probability, `ck/cp` tightest 90% NO ceiling rung and probability, `f` fold |
| `nba_to.jsonl` | 5,036 | P4 | Per game and player: all turnovers `to` and bad-pass turnovers `bp` from ESPN play-by-play (344 games, 2026-27) |
| `nba_rows.jsonl` | 2,927 | P5 | CLA-067 `feat.jsonl` rows (strictly prior features, as-of means `am` assists, `pm` points, realised `ay`, `py`) plus as-of bad-pass share `bpr`, bad passes per 36 `bp36`, team bad passes per game before the date `tbp` |
| `nba_legs.jsonl` | 8,780 | P7 | Unique Kalshi NBA player legs with ask 0.80–0.99 (CLA-053 `nba_panel_box.jsonl`, Dec 3–25) joined to `tbp` (team) and `bpr` (player, as `[bpr, games, date]`) |
| `cfb_pass.jsonl` | 628 | P9 | NCAAF team-games: primary passer (most attempts) completions `c` and attempts `a` from ESPN summaries |

## Programs as run

All paths absolute in the original calls; shortened here to `S = /workspace/master-betting/research/claude_architect/reports`.

**Shared helper** (date- or game-clustered mean and SE):
```
def cs(f): length as $n | ((map(f) | add) / $n) as $m | (group_by(.d) | map((map(f) | add) - length * $m)) as $D | ($D | length) as $C | [($m*10000|round/10000), (((($D | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n)*10000|round/10000), $n];
```

**P1 — NHL join (writes `nhl_rows.jsonl`)**
```
cat S/CLA-149_scripts/wf.jsonl S/CLA-149_scripts/tb.jsonl | jq -c -n 'reduce inputs as $r ({w: {}, o: []}; if ($r | has("sp")) then .o += [$r] else .w[($r.id|tostring) + "|" + ($r.p|tostring)] = $r end) | .w as $W | .o[] | . as $t | $W[($t.g|tostring) + "|" + ($t.p|tostring)] as $w | select($w != null) | (if $w.pos == "D" then 0.356 else 0.345 end) as $pp | ($w.mp // [0,0,0,0,0]) as $mp | ((($mp[2] // 0) + 100 * $pp) / (($mp[1] // 0) + ($mp[2] // 0) + 100)) as $m0 | (($w.c[2] + 100 * $m0) / ($w.c[1] + $w.c[2] + 100)) as $ot | ($t.sp | reduce .[] as $x ([]; . + [((if length == 0 then 0 else last end) + $x)])) as $cdf | ([range(1; ($cdf|length))] | map(select((1 - $cdf[. - 1]) >= 0.9)) | max) as $fk | ([range(1; ($cdf|length))] | map(select($cdf[. - 1] >= 0.9)) | min) as $ck | {d: $t.d, f: $t.f, g: $t.g, p: $t.p, pos: $w.pos, ot: $ot, m0: $m0, cs: $w.c[1], cm: $w.c[2], cb: $w.c[3], n: $w.c[0], s: $t.s, sm: $t.sm, gm: $w.y[1], gb: $w.y[2], fk: $fk, fp: (if $fk == null then null else (1 - $cdf[$fk - 1]) end), ck: $ck, cp: (if $ck == null then null else $cdf[$ck - 1] end)}' > S/CLA-498_scripts/nhl_rows.jsonl
```
Position priors for missed ÷ unblocked attempts (0.345 F, 0.356 D) are CLA-149's 2025-26 missed and blocked shares of all attempts: 0.2690 / (1 − 0.2205) and 0.2261 / (1 − 0.365).

**P2 — NHL tercile calibration** (cuts = terciles of `ot` on fold-1 rows): `jq -s -c 'cs-helper; (map(select(.f == 1)) | map(.ot) | sort) as $o1 | ($o1[($o1|length/3|floor)]) as $c1 | ($o1[($o1|length*2/3|floor)]) as $c2 | map(. + {tc: (if .ot >= $c2 then "hi" elif .ot >= $c1 then "mid" else "lo" end)}) as $R | {cuts: [$c1, $c2], corr_ot_sm: (Pearson of .ot and .sm), by_t: ($R | group_by(.tc) | map({t, n, real_share: ((map(.gm)|add) / (map(.gm + .s)|add)), resid_all: cs(.s - .sm), resid_f234, floor_gap: (fk rows) cs((s >= fk) - fp), floor_hit, floor_gap_f234, ceil_gap: (ck rows with cp <= 0.995) cs((ck > s) - cp), ceil_hit, ceil_gap_f234}))}' nhl_rows.jsonl` (the call used the literal expressions shown; field list abbreviated here).

**P2b — NHL reliability** (CLA-149 `wf.jsonl`, all skater-games): per player sort by date, split alternate games, keep players with 40+ unblocked attempts in each half; Pearson r of missed ÷ (SOG + missed) between halves, same for SOG per game; prior-season (MoneyPuck `mp`) share vs current-season share for players with 150+ prior-season unblocked attempts.

**P3 — NHL controls**: P2 cells by production-mean tercile (`sm` cuts 1.111 / 1.680) × off-target tercile, by position × tercile, and by attempt-ratio tercile (`ar = ((cs + cm + cb) / n) / sm`, rows with `n >= 3`, cuts 1.913 / 2.273) × tercile; hi-tercile ceiling gap by fold.

**P3b — NHL walk-forward Brier**: shift = (fold-1 hi-tercile mean of `y − cp`) − (fold-1 rest); apply `cp + shift` to hi-tercile ceiling legs in folds 2–4; compare Brier.

**P4 — NBA turnovers (writes `nba_to.jsonl`)**
```
cat /workspace/master-betting/data/raw/nba_v2/summary/*.json | jq -c '(.header.id) as $g | [.plays[]? | select((.type.text // "") | test("Turnover")) | {a: (.participants[0].athlete.id // "x"), bp: (.type.text | test("Bad Pass"))}] | group_by(.a) | map({g: $g, a: .[0].a, to: length, bp: (map(select(.bp)) | length)}) | .[]' > S/CLA-498_scripts/nba_to.jsonl
```
Team turnovers without a player (`a = "x"`) form one row per game and are never joined to a player.

**P5 — NBA as-of rows (writes `nba_rows.jsonl`)**
```
cat S/CLA-067_scripts/pg.jsonl S/CLA-498_scripts/nba_to.jsonl S/CLA-067_scripts/feat.jsonl | jq -c -n 'reduce inputs as $r ({b: {}, G: [], F: []}; if ($r | has("players")) then .G += [$r] elif ($r | has("bp")) then .b[$r.g + "|" + $r.a] = $r else .F += [$r] end) | .b as $B | ([.G[] | . as $g | .players[] | {d: $g.date, gid: $g.id, id: .id, t: .t, min: .min, ast: .ast, bp: ($B[$g.id + "|" + .id].bp // 0), to: ($B[$g.id + "|" + .id].to // 0)}]) as $P | ($P | map(.bp) | add) as $tb | ($P | map(.ast) | add) as $ta | ($tb / ($tb + $ta)) as $L | ($P | group_by(.id) | map(sort_by(.d) | reduce .[] as $x ({c: [0,0,0,0,0], o: []}; .o += [{k: ($x.gid + "|" + $x.id), c: .c}] | .c = [.c[0] + 1, .c[1] + $x.bp, .c[2] + $x.ast, .c[3] + $x.min, .c[4] + $x.to]) | .o[]) | reduce .[] as $e ({}; .[$e.k] = $e.c)) as $A | ($P | group_by(.t) | map(group_by(.d) | map({d: .[0].d, gid: .[0].gid, t: .[0].t, bp: (map(.bp) | add)}) | sort_by(.d) | reduce .[] as $x ({c: [0,0], o: []}; .o += [{k: ($x.gid + "|" + $x.t), c: .c}] | .c = [.c[0] + 1, .c[1] + $x.bp]) | .o[]) | reduce .[] as $e ({}; .[$e.k] = $e.c)) as $T | .F[] | . as $f | ($A[$f.gid + "|" + $f.id] // null) as $a | select($a != null) | ($T[$f.gid + "|" + $f.t] // [0,0]) as $tt | {d: $f.date, gid: $f.gid, id: $f.id, t: $f.t, pos: $f.pos, st: $f.st, amin: $f.amin, L: $L, n: $a[0], cbp: $a[1], cast: $a[2], cto: $a[4], bpr: (($a[1] + 20 * $L) / ($a[1] + $a[2] + 20)), bp36: (if $a[3] > 0 then 36 * $a[1] / $a[3] else null end), tbp: (if $tt[0] > 0 then $tt[1] / $tt[0] else null end), ay: $f.y.ast, am: $f.mu.ast, py: $f.y.pts, pm: $f.mu.pts}' > S/CLA-498_scripts/nba_rows.jsonl
```
`$L` (league bad-pass share, 0.2096) is computed over the whole season, a mild look-ahead in the shrinkage prior only. With 20 pseudo-opportunities it moves `bpr` by under 0.01 for any player with 50+ prior opportunities.

**P6 — NBA baseline residuals**: rows with `n >= 5`; cuts = terciles of `bpr` and `tbp` on dates before 2026-11-16 (the first third); `pge(m; k)` = Poisson P(X ≥ k); tightest 90% assist floor `fk` = highest k in 1..14 with `pge(am; k) >= 0.9`; residual and floor-gap tables by tercile, all rows and rows from 2026-11-16 on.

**P6b — NBA reliability**: per player alternate games; players with 40+ (bad passes + assists) in each half; r of `bp / (bp + ast)`, assists per 36, bad passes per 36. Team version: per team alternate games, bad passes per game and assists per game.

**P7 — NBA Kalshi legs (writes `nba_legs.jsonl`)**
```
cat S/CLA-067_scripts/pg.jsonl S/CLA-498_scripts/nba_rows.jsonl S/CLA-053_scripts/nba_panel_box.jsonl | jq -c -n 'reduce inputs as $r ({nm: {}, br: {}, tb: {}, L: []}; if ($r | has("players")) then reduce $r.players[] as $p (.; .nm[$r.id + "|" + ($p.n | ascii_downcase | gsub("[^a-z]"; ""))] = $p.id) elif ($r | has("bpr")) then .br[$r.gid + "|" + $r.id] = [$r.bpr, $r.n, $r.d] | .tb[$r.gid + "|" + $r.t] = $r.tbp else .L += [$r] end) | . as $S | .L[] | select(.ask != null and .ask >= 0.8 and .ask <= 0.99 and .hit != null) | ($S.nm[.gid + "|" + (.player | ascii_downcase | gsub("[^a-z]"; ""))] // null) as $id | {dt, gid, team, market, thr, side, ask, mp, cp, hit, ticker, pid: $id, bpr: (if $id == null then null else ($S.br[.gid + "|" + $id] // null) end), tbp: ($S.tb[.gid + "|" + .team] // null)}' > S/CLA-498_scripts/nba_legs.jsonl
```

**P8 — NBA leg tables**: `hit − ask` by market × side × `tbp` tercile (cuts 6.636 / 7.5) and by `bpr` tercile (cuts 0.1876 / 0.2284, player with 5+ prior games); pooled by side with date and game clusters, early (before Dec 14) and late halves; YES legs within closing-total terciles (CLA-078 `nba_2027_ou.jsonl`, cuts 220.5 / 226.5) and spread class (|spread| ≥ 7 = big). Walk-forward Brier: shift = early hi-tercile mean of `hit − ask` minus early rest (−3.87 pp), applied to late hi-tercile YES legs.

**P9 — NCAAF extract (writes `cfb_pass.jsonl`)**
```
cat /workspace/master-betting/data/raw/cfb/summary/*[0-9].json | jq -c '(.header.competitions[0].date // "") as $d | (.header.id) as $g | .boxscore.players[]? | .team.abbreviation as $t | .statistics[]? | select(.name == "passing") | (.athletes // []) | map(.stats[0] | split("/") | map(tonumber? // 0)) | select(length > 0) | max_by(.[1]) | {g: $g, d: $d[0:10], t: $t, c: .[0], a: .[1]}' > S/CLA-498_scripts/cfb_pass.jsonl
```

**P10 — NCAAF and NFL reliability**: NCAAF drops `d >= "2026-12-27"`, splits each team's games alternately, keeps teams with 50+ attempts per half; r of completion % and of attempts. NFL uses CLA-127 `qb.jsonl` (regular season, 15+ attempts): QB-seasons with 4+ starts, first four starts split 1+3 vs 2+4 (about 65 attempts per half); and QB-seasons with 10+ starts split alternately (about 250 per half); r of completion % and attempt-weighted CPOE.

**P11 — Dabble SOG check**: CLA-149 `dab_sog.jsonl` joined to `wf.jsonl` by date + letters-only name, then to `nhl_rows.jsonl` by date + player id; hit vs model by side × (`ot >= 0.36017`).

## Count of looks (for the multiple-testing ledger)

About 185 cells were examined: NHL about 85, NBA about 95, NFL/NCAAF reliability 6. The largest |z| values belong to the already-known attempt-volume channel (NHL residual z 4.8). No cell built on an accuracy measure reaches |z| 3 after a volume control or in a walk-forward Brier test.
