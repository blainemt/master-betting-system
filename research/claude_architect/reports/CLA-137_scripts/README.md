# CLA-137 helper files and programs

Read-only against repo data; writes only into this folder. Run from the repo root. Every `jq` program is one line with no apostrophes, because the parallel runner refuses Python, DuckDB, `jq -f` and multi-line programs. Where Python is available, port these; the logic is the specification. Paths are relative to `research/claude_architect/reports/` unless they start with `research/` or `data/`.

## Inputs

- `data/raw/nfl_week_2020..2025.csv`, `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv`: nflverse weekly player rows.
- `CLA-081_scripts/sn.jsonl`: offensive snap share (`op`) keyed by game id and letters-only name key.
- `CLA-118_scripts/j2.jsonl`: 9,366 eligible WR/TE player-games per market with walk-forward rung probabilities `p2`, outcomes `y`, model mean `mu`, per-snap twins `e`.
- `data/_guardian_paid_feeds/pff/2026-12-26/receiving_summary.csv`: the single PFF snapshot.
- `CLA-105_scripts/nfl_legs105.jsonl`, `g105.jsonl`: tail-total and alternate-spread legs, closing total and spread.
- `CLA-133_scripts/real_legs.jsonl`: placed Kalshi NFL receiving legs.

## Outputs

| File | Rows | Fields |
|---|---:|---|
| `rp.jsonl` | 35,593 | `pid, nm, pos (WR/TE/RB), s, w, g, tm, opp, rec, tgt, recy, ray, yac, rfd, repa`; regular season only |
| `pff11.jsonl` | 496 | `nm, nk, pos, tm, gp, adot, caught, ccr, crec, ctgt, droprate, drops, g_drop, inline_rate, rec, route_rate, routes, slot_rate, tgt, wide_rate, yds, yac, yprr` |
| `jr.jsonl` | 18,733 | Row 1: `{kind:"e137", E:{WR,TE,RB: [7 bins of {cr, yr, n}]}, MS:{WR,TE: {adot, yacoe, croe: [mean, sd]}}}`. Then each `j2.jsonl` row plus `tw` = `{n, T, croe, qcroe, crel, yacoe, adot, cr, snsh, snmin, f_croe, ctw}` (null when the window has under 4 games or 15 targets) and `act` = `{tgt, rec, ex, yac, ey}` for the game predicted (outcome only; null when the player had no target) |
| `e1_recy.jsonl`, `e1_rec.jsonl` | 72 each | `[rung, feature, [N, hit%, gain×1e-4, t] all rows, same for floor region (recalibrated p ≥ 0.90), same for ceiling region (p ≤ 0.10; hit is the NO rate), baseline Brier, fold coefficients]` |
| `e2_recy.jsonl`, `e2_rec.jsonl` | 42 each | `[rung, feature, N, [single gain, t], [gain after ypsn, t], YES≥0.90 before [n, hits], after, NO before, NO after, YES entering, YES leaving, NO entering, NO leaving, fold coefficients]` |
| `cells.jsonl` | 426 | `[feature, cell, bucket (0/1/2 third, T top tenth, D bottom tenth, A all), n, hit, mean p, gap, week-clustered SE, Brier, per-season "hit%:n"]` |
| `cla137_receiver_role_shadow.py` | – | Unexecuted Python port of the feature builder |

Rungs by index: `recy` = 15, 25, 40, 50, 75, 100, 125 yards; `rec` = 2, 3, 4, 5, 6, 8, 10 receptions.

## B0. Receiver table (`rp.jsonl`)

```
cat data/raw/nfl_week_2020.csv data/raw/nfl_week_2021.csv data/raw/nfl_week_2022.csv data/raw/nfl_week_2023.csv data/raw/nfl_week_2024.csv data/raw/nfl_week_2025.csv data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv | jq -R -c 'def n(i): (.[i] | if . == "" or . == "NA" or . == null then 0 else (tonumber? // 0) end); gsub("\"[^\"]*\"";"") | split(",") | select(.[0] != "player_id") | select(.[3]=="WR" or .[3]=="TE" or .[3]=="RB") | select(.[8]=="REG") | {pid:.[0], nm:.[2], pos:.[3], s:n(6), w:n(7), g:.[9], tm:.[10], opp:.[11], rec:n(44), tgt:n(45), recy:n(46), ray:n(50), yac:n(51), rfd:n(52), repa:n(53)}' > research/claude_architect/reports/CLA-137_scripts/rp.jsonl
```

Column 51 is `receiving_yards_after_catch`. The `yac` field in `CLA-128_scripts/pg.jsonl` is column 22 (passing yards after catch) and is zero for receivers; do not reuse it for this purpose.

## B1. Twin table (`jr.jsonl`)

```
cat research/claude_architect/reports/CLA-137_scripts/rp.jsonl research/claude_architect/reports/CLA-081_scripts/sn.jsonl research/claude_architect/reports/CLA-118_scripts/j2.jsonl | jq -s -c 'def nk: ascii_downcase | gsub("[^a-z]"; "") | sub("(jr|sr|iii|ii|iv)$"; ""); def sm(f): map(f) | add // 0; def bn: if . < 2 then 0 elif . < 5 then 1 elif . < 8 then 2 elif . < 11 then 3 elif . < 14 then 4 elif . < 18 then 5 else 6 end; def msd: (add / length) as $m | [$m, ((map((. - $m) * (. - $m)) | add / length) | sqrt)]; (reduce (.[] | select(.src == "sn")) as $x ({}; .[$x.g + "|" + $x.nk] = $x.op)) as $SN | (map(select(.yac != null and .tgt > 0) | . + {t: (.s * 100 + .w), b: ((.ray / .tgt) | bn)})) as $P | ($P | map(select(.s <= 2021))) as $L | (reduce ("WR", "TE", "RB") as $k ({}; ($L | map(select(.pos == $k))) as $lk | (($lk | sm(.rec)) / ($lk | sm(.tgt))) as $c0 | (($lk | sm(.yac)) / ($lk | sm(.rec))) as $y0 | .[$k] = [range(0; 7) as $b | ($lk | map(select(.b == $b))) as $l | {cr: ((($l | sm(.rec)) + 20 * $c0) / (($l | sm(.tgt)) + 20)), yr: ((($l | sm(.yac)) + 10 * $y0) / (($l | sm(.rec)) + 10)), n: ($l | sm(.tgt))}])) as $E | ($P | map(. + {ex: (.tgt * $E[.pos][.b].cr), ey: (.rec * $E[.pos][.b].yr)})) as $P2 | ($P2 | group_by(.g + "|" + .tm) | map({key: (.[0].g + "|" + .[0].tm), value: {rec: sm(.rec), tgt: sm(.tgt), ex: sm(.ex)}}) | from_entries) as $TG | ($P2 | map(select(.pos != "RB")) | group_by(.pid) | map({key: .[0].pid, value: sort_by(.t)}) | from_entries) as $H | [.[] | select(.mk != null) | . as $r | ($r.s * 100 + $r.w) as $t | ($H[$r.pid] // []) as $all | ($all | map(select(.t < $t and .s >= $r.s - 1)) | .[-8:]) as $h | ($all | map(select(.s == $r.s))) as $fs | ($all | map(select(.t == $t)) | .[0]) as $c | ($h | sm(.tgt)) as $T | ($h | sm(.rec)) as $R | ($h | map($TG[.g + "|" + .tm] as $tg | {rec: ($tg.rec - .rec), tgt: ($tg.tgt - .tgt), ex: ($tg.ex - .ex)})) as $m | ($h | map($SN[.g + "|" + (.nm | nk)]) | map(select(. != null and . > 0))) as $sn | $r + {tw: (if ($h | length) >= 4 and $T >= 15 then {n: ($h | length), T: $T, croe: (($R - ($h | sm(.ex))) / ($T + 30)), qcroe: ((($m | sm(.rec)) - ($m | sm(.ex))) / (($m | sm(.tgt)) + 30)), yacoe: ((($h | sm(.yac)) - ($h | sm(.ey))) / ($R + 15)), adot: (($h | sm(.ray)) / $T), cr: ($R / $T), snsh: (if ($sn | length) >= 3 then (($sn | add) / ($sn | length)) else null end), snmin: (if ($sn | length) >= 3 then ($sn | .[-4:] | min) else null end), f_croe: ((($fs | sm(.rec)) - ($fs | sm(.ex))) / (($fs | sm(.tgt)) + 30))} else null end), act: (if $c != null then {tgt: $c.tgt, rec: $c.rec, ex: $c.ex, yac: $c.yac, ey: $c.ey} else null end)}] as $J | ($J | map(select(.tw != null and .s == 2022 and .mk == "recy"))) as $B | (reduce ("WR", "TE") as $k ({}; ($B | map(select(.k == $k))) as $b | .[$k] = {adot: ($b | map(.tw.adot) | msd), yacoe: ($b | map(.tw.yacoe) | msd), croe: ($b | map(.tw.croe) | msd)})) as $MS | ({kind: "e137", E: $E, MS: $MS}), ($J[] | if .tw != null then (. as $r | $MS[$r.k] as $ms | .tw += {crel: ($r.tw.croe - $r.tw.qcroe), ctw: ((($r.tw.adot - $ms.adot[0]) / $ms.adot[1]) - 0.5 * (($r.tw.yacoe - $ms.yacoe[0]) / $ms.yacoe[1]) - 0.5 * (($r.tw.croe - $ms.croe[0]) / $ms.croe[1]))}) else . end)' > research/claude_architect/reports/CLA-137_scripts/jr.jsonl
```

Point-in-time guards: the window is `select(.t < $t and .s >= $r.s - 1) | .[-8:]`; the expected-rate curves use seasons 2020–2021 only; the `ctw` scaling uses 2022 rows only (the add-on folds test 2023–2026). `f_croe` and `act` include the game predicted and exist only as a leak canary and an outcome.

## Tests (each is an earlier program with the changes listed)

- **E1 add-on test (report §7.2).** `CLA-118_scripts/README.md` program E1 with: input `jr.jsonl`; rows need non-null `tw`; feature vector `[.tw.croe, .tw.crel, .tw.qcroe, .tw.yacoe, .tw.adot, .tw.ctw, .tw.snsh, .tw.snmin, .tw.f_croe, .e.ypsn, same-game (rec − ex)/tgt]` plus the product of the standardised `croe` and `adot`; a null feature scores 0 after standardising; per-week sums are also kept for rows whose recalibrated baseline is ≥ 0.90 (floor region) or ≤ 0.10 (ceiling region).
- **E2 nested and selection test (§7.7).** `CLA-133_scripts/README.md` program E2 with the first feature `ypsn`, then `[yacoe, snmin, croe, crel, ctw, snsh, adot]`; both the single fit (offset = recalibrated baseline) and the nested fit (offset also holds `ypsn`) are scored; per-week counts and hits are kept for the 0.90 YES set and the 0.10 NO set before and after the single fit, and for legs entering and leaving each set.
- **C1 cells (§7.1, §7.3–7.5).** `CLA-133_scripts/README.md` program C1 with features `croe, crel, yacoe, ctw, snsh, adot`, an extra bottom-tenth bucket `D`, and per-season hit strings.
- **Star floors (§7.3).** C1 restricted to `p2[0] ≥ 0.95`.
- **Haircut test (§7.4).** Flagged legs only (`adot` at or above the training 67th percentile; `snsh`, `crel`, `croe` below the training 10th percentile). For test seasons 2024–2026 the cell gap over earlier test seasons, divided by (legs + 100), is added to the probability; Brier change clustered on season-week.
- **Persistence (§5.2).** Next-game: Pearson r between the twin and the same-game value from `act`. Blocks: each player's games in consecutive blocks of 8, both blocks with ≥ 25 targets.
- **PFF validity and leak (§5.1, §6).** `cat pff11.jsonl jr.jsonl | jq -s`; PFF rows with ≥ 100 routes and ≥ 15 targets, keyed on name key plus position (most routes wins a duplicate); validity uses each player's last 2026 row; the leak table regresses `x − mu` on each standardised field with game clusters.
- **Tail legs (§7.6).** `cat rp.jsonl nfl_legs105.jsonl | jq -s` (and `g105.jsonl` for the control). Team twin over the last 8 team games (≥ 4), WR+TE only. Legs with `s ≥ 2021`, `per != "P"`, non-null `p1`. Control version fits closing total, then absolute closing spread, then the twin, each as one coefficient with the previous fit as offset.
- **Miss attribution (§7.10).** Floors with `p2[0] ≥ 0.90`, seasons 2023–2026, classified from `act` and the window average `tw.T / tw.n`.

## Golden values

- `rp.jsonl`: 35,593 rows (16,707 WR, 8,410 TE). 2023 sums: 17,365 targets, 11,716 receptions, 61,262 yards after catch.
- Expected catch rate, WR bins: 0.816, 0.747, 0.702, 0.654, 0.613, 0.563, 0.479.
- `jr.jsonl`: 9,366 `recy` rows, 55 with null `tw`, 109 more with null `snsh`. WR `croe` mean −0.0028, SD 0.0462; WR `adot` mean 10.81.
- Next-game persistence of `croe`: 0.068 (WR, 6,704 rows), 0.051 (TE, 2,573); `f_croe` 0.271 / 0.269.
- E1, `yacoe` at 3+ receptions: gain 5.31 × 10⁻⁴, t 2.74, fold coefficients 0.077 / 0.108 / 0.113 / 0.107. `f_croe` at 25+ yards: 41.02, t 6.67.
- Cells: `all F15 A` = 1,626 legs, hit 0.940, mean p 0.942. `adot CT_recy 2` = 2,466 legs, 0.925 against 0.940.
- Favourite ceiling at spread + 21, bottom third of the two-team catch twin, one leg per game: 318 of 328.

## Runner notes

- Python and DuckDB were refused again. Six heavy `jq -s` passes in one batch each finished in under two minutes.
- A `def` placed after `as` bindings inside `map(...)` works, so per-group helper functions can close over the group's variables.
- The first tail-leg cell table gave a 5 SE gap because three nested rungs per game were counted as separate legs; one leg per game brought it to about 2.2 SE. Recount at game level before reporting any game-leg cell.
