# CLA-102 helper outputs and programs

Read-only against repo data; writes only into this folder. Every program is a single-line `jq` call with no apostrophes, because Python, DuckDB and `jq -f` were refused in the parallel runner. `R` below stands for `research/claude_architect/reports`. Port to pandas where Python is available; the logic is the specification.

## Files

| File | Rows | Content |
|---|---|---|
| `nba_floor_rows.jsonl` | 14,094 | one row per NBA player-game x stat x rung with rung <= prior median |
| `nba_floor_oof.jsonl` | 4 + 12,155 | fold weight rows (`has("w")`), then out-of-fold rows (`has("p")`) |
| `cla102_nba_floor_lookup.json` | cells | key `stat|ratio_bucket|role_tier` |
| `nfl_floor_rows.jsonl` | 155,446 | NFL floor rows 2020-2026 regular season |
| `cla102_nfl_floor_lookup.json` | cells | key `market/position|ratio_bucket|usage_tier` |
| `std_yes_joined.jsonl` | 3,646 | real standard Kalshi YES pts/reb/ast legs joined to median and out-of-fold p |
| `prot_yes_joined.jsonl` | 376 | unique placed *PROT pts/reb/ast YES legs joined the same way |

## Field notes

`nba_floor_rows.jsonl`: `sd` slate date, `g` game id, `id`/`nm` player, `st` stat, `k` rung, `md` median of the prior window, `mu` mean, `lo` window minimum, `sdw` population SD, `fr` window games at or above `k`, `nw` window length, `pmin` prior mean minutes, `sr` start share in the window, `sl` started last game, `s` started tonight (realized, never a feature), `gap` consecutive team games missed just before this one, `min`/`v` realized minutes and stat, `y` hit, `tsp` closing spread (negative = favoured), `mar` realized margin, `l3m` last-3 mean minutes.

Buckets: ratio `k/md` at 0.35, 0.50, 0.65, 0.80 (NFL adds 0.25). Role tier: `starter28` = `sr >= 0.8 and pmin >= 28`; `starter_lt28`; `mixed` = `0.2 <= sr < 0.8`; `bench`. Insurable miss = `y == 0 and min < 0.5 * pmin and min <= 16`. Short-minutes miss = `y == 0 and 0.5 * pmin <= min < 0.8 * pmin`.

`nfl_floor_rows.jsonl`: `m` market (`py` pass yards, `ry` rush yards, `recy` receiving yards, `rec` receptions), `use` window mean of attempts (QB), carries (RB rush) or targets, `cu` the same in the scored game, `gapw` = season*100+week minus the previous played game (1 or 2 = consecutive or bye, 3+ = back from absence, 50+ = first game of a season). Usage tiers: attempts 30/20, carries 15/10, targets 7.5/5. Usage-collapse miss = `y == 0 and cu < 0.4 * use`.

Join keys: tracker legs join on game id + letters-only lower-case player name + stat + rung. Placed legs join on slate date parsed from the ticker (`26DEC23...`) + first initial and surname in upper case (ticker token minus the three-letter team prefix and trailing digits) + stat + rung.

## P1. NBA floor rows

```
jq -c 'def med: sort | if length % 2 == 1 then .[(length - 1) / 2] else (.[length / 2 - 1] + .[length / 2]) / 2 end; def sdv: (add / length) as $m | (map((. - $m) * (. - $m)) | add / length | sqrt); . as $r | select((.wp | length) >= 10) | ({pts: [5,10,15,20,25,30,35], reb: [2,4,6,8,10,12,14], ast: [2,4,6,8,10,12]} | to_entries[]) as $e | ($e.key) as $st | (if $st == "pts" then $r.wp elif $st == "reb" then $r.wr else $r.wa end) as $w | ($w | med) as $md | $e.value[] | select(. <= $md) | . as $k | {sd: $r.sd, g: $r.g, id: $r.id, nm: $r.nm, st: $st, k: $k, md: $md, mu: ($w | add / length), lo: ($w | min), sdw: ($w | sdv), fr: ($w | map(select(. >= $k)) | length), nw: ($w | length), pmin: $r.pmin, sr: $r.sr, sl: $r.sl, s: $r.s, gap: $r.x.gap, min: $r.min, v: $r[$st], y: (if $r[$st] >= $k then 1 else 0 end), tsp: $r.tsp, tot: $r.tot, mar: $r.x.mar, vret: $r.x.vret, pos: $r.pos, l3m: $r.x.l3}' R/CLA-082_scripts/pg82.jsonl > R/CLA-102_scripts/nba_floor_rows.jsonl
```

## P2. Walk-forward logistic (four expanding date blocks)

Feature vector `[1, z, z*z, ln(md+1)-2, (pmin-28)/6, sr, gap>=1, lf, reb, ast]` with `z = (md - k + 0.5)/(sdw + 1)` and `lf = clip(ln((fr+0.5)/(nw-fr+0.5)), -1, 4)`. Newton, 7 steps, ridge 1 off the intercept. The `fit` and `solve` helpers are the ones in `R/CLA-082_scripts/README.md` (step 26), called as `fit($tr | map({x, y}); 10; 1)`; dates are cut into five equal blocks with `(($i * 5 / $nd) | floor)` and fold B trains on blocks below B. Runs in under two minutes as a background command. Run one fit at a time.

Fold-4 weights (trained through Dec 16 2026, tested Dec 17-25): `[-0.200, 1.297, 0.021, -0.324, -0.084, 0.450, -0.356, 0.418, -0.322, -0.277]`.

## P3. NFL floor rows

```
jq -s -c 'def med: sort | if length % 2 == 1 then .[(length - 1) / 2] else (.[length / 2 - 1] + .[length / 2]) / 2 end; map(select(.st == "REG" and (.pos == "QB" or .pos == "RB" or .pos == "WR" or .pos == "TE"))) | group_by(.pid) | map(sort_by(.s * 100 + .w) | . as $a | range(4; length) as $i | $a[$i] as $c | ($a[0:$i] | .[-8:] | map(select(.s >= $c.s - 1))) as $w | select(($w | length) >= 4) | (if $c.pos == "QB" then [{m: "py", f: "py", ks: [125,150,175,200,225,250,275], u: "att"}] elif $c.pos == "RB" then [{m: "ry", f: "ry", ks: [20,30,40,50,60,70,80,90,100], u: "car"}, {m: "rec", f: "rec", ks: [2,3,4,5,6], u: "tgt"}, {m: "recy", f: "recy", ks: [10,15,20,25,30,40,50], u: "tgt"}] else [{m: "recy", f: "recy", ks: [10,15,20,25,30,40,50,60,70,80,90,100], u: "tgt"}, {m: "rec", f: "rec", ks: [2,3,4,5,6,7,8], u: "tgt"}] end | .[]) as $q | ($w | map(.[$q.f])) as $v | ($v | med) as $md | ($w | map(.[$q.u]) | add / length) as $use | $q.ks[] | select(. <= $md) | . as $k | {s: $c.s, w: $c.w, g: $c.g, pid: $c.pid, nm: $c.nm, pos: $c.pos, m: $q.m, k: $k, md: $md, mu: ($v | add / length), lo: ($v | min), fr: ($v | map(select(. >= $k)) | length), nw: ($v | length), use: $use, v: $c[$q.f], y: (if $c[$q.f] >= $k then 1 else 0 end), cu: $c[$q.u], gapw: (($c.s * 100 + $c.w) - ($a[$i - 1].s * 100 + $a[$i - 1].w))}) | .[]' R/CLA-066_scripts/pg.jsonl > R/CLA-102_scripts/nfl_floor_rows.jsonl
```

## P4. NFL walk-forward lookup

Slurping the 155,446-row file and grouping it four times was killed by the runner (exit 137). The working form streams it: `jq -n -c 'reduce inputs as $r ({}; ...)'` accumulates `{n, h, bpe}` per `season;week;market/position|ratio;usage` key, then predicts each test season S in 2023..2026 from seasons before S as `(h_cell + 30 * p_parent) / (n_cell + 30)` with `p_parent = (h + 1)/(n + 2)` of the market/position x ratio cell. Brier per cell is `n*p*p - 2*p*h + h`; standard errors cluster on season-week.

## P5. Aggregations

All tables in the report are `group_by` passes over the files above (seconds each). Date-clustered mean and standard error: group by `sd`, take `m = sum(s_g)/N`, `se = sqrt(G/(G-1) * sum((s_g - n_g*m)^2)) / N`.

## Reading the placed-leg voids

In `research/loss_autopsy/legs_all.jsonl`, `result == "void"` rows carry `kalshi_value`: the text `Cancelled` marks a player who never took the court, and `... protected pre-tipoff fair price` marks a protection-clause payment. Unique tickers, not ticket-leg rows, are the unit.
