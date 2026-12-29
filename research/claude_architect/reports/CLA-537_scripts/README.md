# CLA-537 scripts: cross-sport transfer of pitch-type chase vs opponent O-swing %

Built 2026-12-28 (about 01:18 to 01:45 PT) by Claude Architect worker 2. Research only. `python3` needed approval in this runner, so every measured number came from a single-line inline `jq` program, run from `/workspace/master-betting`. `cla537_matchup_interaction.py` is a **prototype that was never executed** (see the report, section 7).

Nothing here opened a SQLite file, a `-wal`/`-shm` file, a production file or a network source. Nothing was committed.

**Holdout.** NFL 2026 rows are cut at week 15 (`select(.y < 2026 or .w <= 15)`). NBA games are filtered to `ts < "2026-12-27T08:00Z"` (before Dec 27 PT). The NCAAB inputs (`CLA-520_scripts/ncaab_tg.jsonl`, `CLA-044_scripts/analysis_2027.jsonl`) end on 2026-12-24. The MLB inputs are the 2023 to 2025 regular seasons. The NBA leg panel (`CLA-501_scripts/nba_legs501.jsonl`, built from CLA-053) covers Dec 3 to Dec 25.

`R` = `/workspace/master-betting/research/claude_architect/reports`. Type it in full; the runner rejects shell variables.

## Files

| File | Rows | Content |
|---|---:|---|
| `out_mlb.json` | 1 | First MLB pass. **Its clustered SEs from `cm()` are wrong** (the helper divided by `length` of a number). The OLS t-stats are correct. Superseded by `out_mlb2.json` |
| `out_mlb2.json` | 1 | MLB K interaction vs log5, same-sign/opposite-sign contrast, 3×3 cells, walk-forward K-floor Brier (report §3.1) |
| `nfl_qb.jsonl` | 2,522 | nflverse weekly QB rows, REG season 2023 to 2026 week 15: `y w g T O nm att py int sk` |
| `nfl_asof537.jsonl` | 1,418 | QB starts (15+ attempts, 3+ earlier starts, defence 3+ earlier games) with as-of shrunk QB and defence sack rates (`sq`, `sd`, k = 100 dropbacks) and INT rates (`iq`, `id`, k = 150 attempts), `qpy` (as-of mean passing yards) |
| `out_nfl.json` | 1 | NFL sack and INT interaction, passing-yard residuals, cells (report §3.2) |
| `ncaab_3pa537.jsonl` | 1,581 | NCAAB games with both sides having 4+ as-of games: per side `zo` (offence 3PA/FGA logit vs league), `zd` (opponent 3PA/FGA allowed), realised share; `c` = DraftKings close (`ou`, `tot`, `ot`) |
| `out_ncaab.json` | 1 | NCAAB interaction and closing-total tests (report §3.3) |
| `nba_tg537.jsonl` | 344 | NBA 2026-27 team FGA and 3PA per game, before Dec 27 PT |
| `out_nba.json` | 1 | NBA 3PA-share interaction (report §3.4) |
| `out_nba_legs.json`, `out_nba_legs2.json` | 1 each | NBA tags joined to 11,685 graded Kalshi legs; threes and points tests and robustness splits (report §3.4) |
| `cla537_matchup_interaction.py` | | Prototype shadow writer (never run) |

## Programs as run

Common helpers. `ols(x; y)` is a one-variable OLS slope with an SE clustered by `.d` (date, or season-week for the NFL). `cm(v)` is a mean with a date-clustered SE. `l5` is the log5 odds composition.

### MLB (input `CLA-525_scripts/mlb_wd.jsonl`)

```
jq -s -c 'def b(c): if c then 1 else 0 end; def fact($n): reduce range(1; $n + 1) as $i (1; . * $i); def pge($mu; $k): (1 - (([range(0; $k)] | map(((0 - $mu) | exp) * pow($mu; .) / fact(.)) | add) // 0)); def r85($mu): ([range(1; 15)] | map(select(pge($mu; .) >= 0.85)) | max // 0); def ols(x; y): (map(x) | add / length) as $mx | (map(y) | add / length) as $my | (map((x - $mx) | . * .) | add) as $sxx | ((map((x - $mx) * (y - $my)) | add) / $sxx) as $b | (group_by(.d) | map(map((x - $mx) * ((y - $my) - $b * (x - $mx))) | add | . * .) | add) as $v | {b: ($b * 10000 | round / 10000), se: ($v | sqrt / $sxx * 10000 | round / 10000), t: ($b / ($v | sqrt / $sxx) * 100 | round / 100), n: length}; def cm(v): length as $n | (map(v) | add / $n) as $m | (group_by(.d) | map(map(v - $m) | add | . * .) | add | sqrt / $n) as $se | {m: ($m * 10000 | round / 10000), se: ($se * 10000 | round / 10000), n: $n}; def l5($a; $c; $l): (($a / (1 - $a)) * ($c / (1 - $c)) / ($l / (1 - $l))) as $o | $o / (1 + $o); map(select(.npa >= 300 and .n >= 3 and .apa > 0 and .bf_exp != null and .k_s != null)) | map((.kd / .kdr) as $lk | . + {zp: ((.k_s / $lk) | log), zo: (.kdr | log), p0: (.k_s * .kdr), p5: l5(.k_s; .kd; $lk)} | . + {x: (.zp * .zo), kr: (.ak / .apa - .p0), k5: (.ak / .apa - .p5), mu: (.bf_exp * .p0), pt: (if .zp < (0 - 0.10536) then 0 elif .zp < 0.09531 then 1 else 2 end), ot: (if .zo < (0 - 0.05129) then 0 elif .zo < 0.04879 then 1 else 2 end)} | . + {r: r85(.mu), cs: (if (.pt == 2 and .ot == 2) or (.pt == 0 and .ot == 0) then 1 elif (.pt == 2 and .ot == 0) or (.pt == 0 and .ot == 2) then (0 - 1) else 0 end)} | . + {pf: pge(.mu; .r), hit: b(.ak >= .r)}) as $R | ($R | map(.hit - .pf) | add / length) as $sh | {k5_int: ($R | ols(.x; .k5)), k5_main_p: ($R | ols(.zp; .k5)), k5_main_o: ($R | ols(.zo; .k5)), ..., wf: ([2024, 2025] | map(... train y < test, beta = ols(.x; .kr), p2 = pge(bf_exp * (p0 + beta * x); r) + shift ...))}' R/CLA-525_scripts/mlb_wd.jsonl > R/CLA-537_scripts/out_mlb2.json
```

The `...` parts are the cell, contrast and walk-forward blocks; the full single line is in this session's transcript. The first pass, which also produced the BB (walk) interaction, rebuilt the pitcher's as-of BB rate from the same rows (`pbb`, k = 100 PA, current season, strictly earlier dates).

### NFL

```
cat data/raw/nfl_week_2023.csv data/raw/nfl_week_2024.csv data/raw/nfl_week_2025.csv data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv | jq -R -c 'gsub("\"[^\"]*\"";"") | split(",") | select(.[0] != "player_id" and .[8] == "REG" and .[3] == "QB") | {y: (.[6] | tonumber), w: (.[7] | tonumber), g: .[9], T: .[10], O: .[11], nm: .[1], att: (.[13] | tonumber? // 0), py: (.[14] | tonumber? // 0), int: (.[16] | tonumber? // 0), sk: (.[17] | tonumber? // 0)} | select(.y < 2026 or .w <= 15)' > R/CLA-537_scripts/nfl_qb.jsonl
```

The as-of pass groups by `[y, w]` and emits a start before it updates the accumulators. QB accumulators count 15+ attempt games only. Defence accumulators count every QB row the defence faced. The league rate is current season to date, with fallbacks of 0.068 sacks per dropback and 0.023 INT per attempt until 1,500 dropbacks or attempts exist.

### NCAAB and NBA

The 3PA-share table is built by day: emit each side's as-of `zo` (offence, k = 200 FGA) and `zd` (opponent allowed, k = 200 FGA), then update. Expected share = `sigmoid(logit(league) + zo + zd)`. NCAAB joins the close by ESPN id. The NBA leg join keys `"\(game)|\(team)"` to `nba_legs501.jsonl` and uses mid = (bid + ask) / 2 as the leg probability.
