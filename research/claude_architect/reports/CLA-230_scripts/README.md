# CLA-230 prototype: NBA-03 potential assists and assist-to-pass %

Built 2026-12-27. Shadow and post-mortem only: nothing here places, sizes, vetoes or re-prices a leg. Files in, JSONL out; no SQLite, no parquet, no network, no production import.

## What ran and what did not

- **Ran:** the five jq stage programs (`stage1..stage5 *.jq`), on the real 2026-27 extracts and on the fixtures in `tests/`. Every number in the report comes from them. The runner refuses `jq -f`, so each program was executed by pasting its one-line body inline; the `.jq` files are those bodies, saved verbatim.
- **Did not run:** `potential_assists.py` and `test_potential_assists.py`. Every `python3` form is refused in this runner. The Python port mirrors the jq stages one for one and its tests assert equality with the jq outputs in `tests/expected_*.jsonl`. Run the tests before any other use:

```
cd research/claude_architect/reports/CLA-230_scripts
python3 -m unittest test_potential_assists -v      # 28 test cases, 4 of them on the real extracts
```

## Pipeline

| Stage | Program | Input | Output |
|---|---|---|---|
| A, B | `../CLA-140_scripts/README.md` sections 1–2 (reused, not re-run) | `data/raw/nba_v2/summary/*.json` | `../CLA-140_scripts/ev140.jsonl`, `pg140.jsonl` |
| 1 | `stage1_assist_network.jq` (`jq -c`, per line) | `ev140.jsonl` | `an230.jsonl`: passer, game, `tg` = shooter → `{a3, a2}` |
| 2 | `stage2_walkforward_targets.jq` (`jq -s -c`) | `pg140.jsonl` + `an230.jsonl` | `tgt230.jsonl`: strictly prior lost-target features per player-game (backtest table) |
| 3 | `stage3_state.jq` (`jq -s -c`) | `pg140.jsonl` + `an230.jsonl` + a slate file whose `.date` is the cutoff | `state230_<slate>.jsonl`: one `league` row, one `team` row per team, one `player` row per player with 8+ games |
| 4 | `stage4_shadow.jq` (`jq -s -c`) | state + `ref_weights.json` + `data/predictions/nba_<slate>.json` + scoreboard files | `shadow_nba03_<slate>.jsonl`, schema `cla230.nba03.v1` |
| 5 | `stage5_postmortem.jq` (`jq -s -c`) | state whose cutoff is the settled date + `pg140.jsonl` | `postmortem_nba03_<date>.jsonl`, schema `cla230.nba03.pm.v1` |

Commands as run (repo root; `S` = this folder, `C` = `research/claude_architect/reports/CLA-140_scripts`; `<stageN>` = the body of the matching `.jq` file in single quotes):

```
jq -c '<stage1>' C/ev140.jsonl > S/an230.jsonl
cat C/pg140.jsonl S/an230.jsonl | jq -s -c '<stage2>' > S/tgt230.jsonl
cat C/pg140.jsonl S/an230.jsonl data/predictions/nba_2026-12-27.json | jq -s -c '<stage3>' > S/state230_20261227.jsonl
cat S/state230_20261227.jsonl S/ref_weights.json data/predictions/nba_2026-12-27.json data/raw/nba_v2/scoreboard/2026-12-*.json | jq -s -c '<stage4>' > S/shadow_nba03_20261227.jsonl
cat C/pg140.jsonl S/an230.jsonl S/tests/cutoff_20261225.json | jq -s -c '<stage3>' > S/tests/state_parity_20261225.jsonl
cat S/tests/state_parity_20261225.jsonl C/pg140.jsonl | jq -s -c '<stage5>' > S/postmortem_nba03_20261225.jsonl
```

Python equivalents (unexecuted):

```
python3 potential_assists.py network C/ev140.jsonl > an.jsonl
python3 potential_assists.py targets --pg C/pg140.jsonl --an an.jsonl > tgt.jsonl
python3 potential_assists.py state --pg C/pg140.jsonl --an an.jsonl --cutoff 2026-12-27 > state.jsonl
python3 potential_assists.py shadow --state state.jsonl --weights ref_weights.json --pred data/predictions/nba_2026-12-27.json --scoreboard data/raw/nba_v2/scoreboard/2026-12-*.json > shadow.jsonl
python3 potential_assists.py postmortem --state state_20261225.jsonl --pg C/pg140.jsonl > pm.jsonl
```

## Files

| File | Rows | Content |
|---|---:|---|
| `an230.jsonl` | 5,616 | Passer-game assist network, 344 games, 18,082 assists |
| `tgt230.jsonl` | 3,942 | Stage 2 rows: `Apbp` assists in the window, `ntg`, `top1`, `hhi`, `xc_all` expected conversion of the target mix, `prev` and `real` = `{tos, sha}` against the team's previous game on disk and against tonight's box, `tg3` top three targets |
| `state230_20261227.jsonl` | 437 | 1 league, 30 team, 406 player rows for the Dec 27 slate (games through Dec 25) |
| `shadow_nba03_20261227.jsonl` | 424 | Shadow feed for the Dec 27 slate (12 games) |
| `postmortem_nba03_20261225.jsonl` | 35 | Post-mortem rows for the Dec 25 games on disk |
| `ref_weights.json` | 1 | All-data base-ladder weights (`fl.w0` floors, 1,899 legs; `ce.w0` ceilings, 12,817 legs; trained through Dec 25) |
| `oof230_floor.jsonl`, `oof230_ceil.jsonl` | 5 + 1,593; 5 + 10,875 | Fold-weight rows (`has("fold")`; fold 5 = all data, no test rows), then out-of-fold rung rows with `p0` base, `p6` + `tos_prev`, `p7` + `tos_prev` + `sha_prev`, `p8` + `tos_real` (look-ahead reference). All are P(assists >= k) |
| `tests/fixture_*.json(l)` | | Synthetic team AAA: one passer, 11 games, a shooter who misses game 10; slate file; scoreboard with a game missing from the state |
| `tests/expected_*.jsonl` | | jq outputs on the fixtures (golden values for the Python tests) |
| `tests/state_parity_20261225.jsonl` | 437 | Stage 3 at a Dec 25 cutoff; reproduces `feat140.jsonl` (35 of 35 rows, max difference 0 on nine fields) and `tgt230.jsonl` (36 of 36, 1.1e-16) |

## Walk-forward fit (section 8 of the report)

Helpers `clip`, `sig`, `mean`, `dot`, `solve`, `fit($rows; $K; $lam)` are copied unchanged from `../CLA-117_scripts/README.md` section 4. Body, on `cat C/feat140.jsonl S/tgt230.jsonl | jq -s -c` (floors shown; ceilings replace the region filter with `select($k >= $r.m20 + 2 and $k <= $r.m20 + 9)`):

```
(map(select(has("hhi"))) | reduce .[] as $r ({}; .[$r.g + "|" + $r.id] = $r)) as $TG | map(select(has("conv20") and .conv20 != null) | . + {tg: $TG[.g + "|" + .id]} | select(.tg != null)) | (map(.d) | unique) as $dates | ($dates | length) as $nd | (reduce range(0; $nd) as $i ({}; .[$dates[$i]] = (($i * 5 / $nd) | floor))) as $blk | [.[] | . as $r | (2, 4, 6, 8, 10, 12, 14) as $k | select($k <= $r.m20 - 1) | (($r.m20 + 1) | sqrt) as $s | (($k - 0.5 - $r.m20) / $s) as $z | [((($r.l3 - $r.min20) / 5) | clip(0 - 2; 2)), (($r.min20 - 28) / 8), ($r.sdA / $s - 0.8), $r.str] as $ctl | {g: $r.g, id: $r.id, nm: $r.nm, d: $r.d, b: $blk[$r.d], k: $k, m20: $r.m20, ast: $r.ast, min: $r.min, min20: $r.min20, y: (if $r.ast >= $k then 1 else 0 end), tosp: $r.tg.prev.tos, tosr: $r.tg.real.tos, shap: $r.tg.prev.sha, top1: $r.tg.top1, x: ([1, $z, ($z * $z), ((($r.m20 + 1) | log) - 1.5)] + $ctl), g1: ((($r.tg.prev.tos - 0.17) / 0.15) | clip(0 - 2; 3)), g2: ((($r.tg.prev.sha // 0) / 0.015) | clip(0 - 3; 3)), g3: ((($r.tg.real.tos - 0.19) / 0.15) | clip(0 - 2; 3))}] as $legs | (range(1; 6) as $F | ($legs | map(select(.b < $F))) as $tr | ($legs | map(select(.b == $F))) as $te | fit($tr | map({x: .x, y}); 8; 0.5) as $w0 | fit($tr | map({x: (.x + [.g1]), y}); 9; 0.5) as $w6 | fit($tr | map({x: (.x + [.g1, .g2]), y}); 10; 0.5) as $w7 | fit($tr | map({x: (.x + [.g3]), y}); 9; 0.5) as $w8 | ({fold: $F, ntr: ($tr | length), nte: ($te | length), w0: $w0, w6: $w6, w7: $w7, w8: $w8}), ($te[] | del(.x) + {p0: (dot($w0; .x) | sig), p6: (dot($w6; (.x + [.g1])) | sig), p7: (dot($w7; (.x + [.g1, .g2])) | sig), p8: (dot($w8; (.x + [.g3])) | sig)}))
```

Five blocks of seven dates; block 0 is train-only, so test rows start 2026-11-11. Floors ran in under a minute in the foreground; ceilings ran in the background and had finished within three minutes.

Scoring helpers (date-clustered mean and simple-regression slope; pass `.id` as the cluster for player clustering):

```
def cs(f): length as $n | ((map(f) | add) / $n) as $m | (group_by(.d) | map((map(f) | add) - length * $m)) as $dd | ($dd | length) as $C | [$m, ((($dd | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n)];
def slope(f; h; c): (map(f) | mean) as $mx | (map(h) | mean) as $my | (map((f - $mx) * (f - $mx)) | add) as $sxx | ((map((f - $mx) * (h - $my)) | add) / $sxx) as $b | (group_by(c) | map(map((f - $mx) * ((h - $my) - $b * (f - $mx))) | add)) as $u | ($u | length) as $C | [$b, ((($u | map(. * .) | add) * $C / ($C - 1) | sqrt) / $sxx), $C, length];
```

Real-leg filter (same as CLA-140): `legs140.jsonl` rows with `.m and .bid != null and (.ask - .bid) < 0.05`, joined to `tgt230.jsonl` on `gid + "|" + id` (1,928 legs). Flag: `.tg.prev.tos >= 0.2`.

## Traps met

- 114 of the 458 regular-season games through Dec 25 have no ESPN summary on disk: Nov 18–30 (93 games), Dec 22 (3), Dec 23 (15), Dec 25 (3). Dec 26 (8 games) is missing too. "Previous game" and "last 20 games" therefore mean games on disk. The feed reports the gap per team in `team_games_missing`.
- Pass every scoreboard file since the oldest `last_d` among the team rows to stage 4, not only yesterday's; with two files the Dec 27 feed counted 11 stale teams, with all December files 20 of 24.
- `status` gives `PLAYER_OUT` precedence over `NO_HISTORY`; the first draft had the order reversed and hid 33 Out players.
- A jq program containing `$w[0].ntr` inside an object constructor was refused by the harness; `map({ntr, w0}) | {fl: .[0], ce: .[1]}` passed.
- Two full stage programs chained with `&&` exceed the harness parser length; run each as its own call.
- The fixture slate date must leave a calendar day between the last game in the state and the slate, or `team_games_missing` cannot be exercised.
- `pm_class` ties resolve to the later of volume, conversion, share (jq `max_by`); the Python port copies that.
- Kalshi player tokens: three-letter Kalshi team code + initial + surname + jersey number. Three caveats from the CLA-228 worker's token list (`../CLA-228_scripts/kalshi_tokens_seen.json`): a few tokens end in `PG`/`SG`/`SF`/`PF` in place of the number (`LACMSTRUSSF`); multi-word surnames are spelled both ways (`ORLTDASILVA` keeps the particle, `LACYNIEDERHAUSER` drops the middle word); Kalshi team codes differ from ESPN's for WSH, UTAH, NO, NY, GS and SA, so join on the player key and date, not on the team code. `ticker_player_key()` in the port handles the first; the second needs a retry on the surname's last word. The jq real-leg join in this folder used CLA-140's name match, which missed the `MSTRUSSF` token.
- The rung grid 2, 4, …, 14 was checked against the 2,581 `KXNBAAST` rows in `legs140.jsonl`: those are the only rung values Kalshi lists for assists (631, 827, 576, 352, 123, 67 and 5 rows).
