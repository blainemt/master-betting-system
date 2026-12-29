# CLA-085 extracts and programs

Built 2026-12-26 with single-line `jq` only (Python and DuckDB were refused in the runner). Read-only on `data/` and on other reports' extracts. Nothing here reads a database or the network.

## Files

| File | Rows | Built from | Content |
|---|---:|---|---|
| `nba_teambox_raw.jsonl` | 344 | `data/raw/nba_v2/summary/4019*.json` | Per game: both teams' ESPN team box as name → display value (`fieldGoalsMade-fieldGoalsAttempted`, `offensiveRebounds`, `totalTurnovers`, `freeThrowsMade-freeThrowsAttempted`, `fouls`, …) |
| `nba_feat.jsonl` | 344 | `CLA-077_scripts/nba_games.jsonl`, `nba_teambox_raw.jsonl`, `CLA-048_scripts/garbage_scoreclock_2026_27.jsonl`, `CLA-058_scripts/pg2.jsonl` | One row per NBA game with closing and opening line, residuals and strictly as-of team features (fields below) |
| `nba_wf_legs.jsonl` | 2,352 | `nba_feat.jsonl` | Walk-forward leg predictions: 147 test games × 16 legs |
| `ncaab_wf_legs.jsonl` | 26,080 | `CLA-061_scripts/feat.jsonl` | Walk-forward leg predictions: 1,630 test games × 16 legs |
| `ctg_team_2026-12-26.jsonl` | 30 | Cleaning the Glass `league_summary_12_26_2026.csv` | `ctg` team name, `off`, `def`, `off2w`, `def2w` |
| `cla085_tail_boosters_proto.py` | | report §10 | Prototype candidate evaluator. **Not executed** (Python refused in the runner) |

## `nba_feat.jsonl` fields

- Game: `id`, `ts` (tip, epoch), `d` (slate date, tip − 10 h), `h`, `a`, `hs`, `as`, `ou` closing total, `ouo` opening total, `sp` HOME closing spread (negative = home favoured), `spo` opening, `fs` = |sp|, `fm` favourite margin (home counts as favourite on a pick), `total`, `tres` = total − ou, `mres` = fm − fs, `ot`, `regtot`, `q3fm` favourite margin after three quarters, `q4fm`, `q4tot`, `q13tot`, `ge` garbage seconds (CLA-048 score rule).
- League as-of (games tipping at least 12 h earlier): `lgp` pace, `lgr` points per 100 possessions. Fewer than 20 earlier team-games: 100 and 114.
- `xt` expected total, `xm` expected HOME margin (formulae in the report, §3.3).
- `H`, `A` (home, away), from that team's earlier games only: `g` games, `pace` (possessions per 48, shrunk with 5 games of league mean), `ortg`, `drtg`, `amar` mean |margin|, `bsh` share decided by 20+, `gt` mean garbage seconds, `ptot` mean game total, `rest` days since last game, `g4` games in the previous 4.5 days; from `pg2.jsonl` (null before the team's sixth game): `vout`, `pout`, `vnew`, `pnew`, `star`, `starnew`, `nrow`.
- Possessions = mean over both teams of FGA − OREB + TOV + 0.44·FTA. The level is about 3% below Cleaning the Glass; team ordering matches at r = 0.87 (offence), 0.94 (defence), 0.96 (net).
- The absence fields use who actually played. They are not an injury-report reading.

## Walk-forward leg files

Fields: `id`, `fold` (test-block start date), `ntr` training games, `b` spread band index, `fam` (`no_over`, `yes_over`, `no_fav`, `no_dog`), `k` offset (for `no_dog`: hit ⇔ favourite margin ≥ −k, i.e. the Kalshi rung k + 0.5), `y` hit, `p0` pooled line-relative prediction, `p1` spread-banded prediction shrunk to `p0` with 50 pseudo-games, `pc` constant baseline (equals `p0` except for `no_dog`, where it is the absolute-rung table).

- NBA blocks: Nov 16–Dec 5, Dec 6–15, Dec 16–25; bands at spread 4.5 and 9; `no_dog` k = 10, 15, 20, 25.
- NCAAB blocks: weekly from Nov 15; bands at 3.5, 7, 12, 18, 25; `no_dog` k = 5, 10, 15, 20.
- Totals k = 20, 25, 30, 35; `no_fav` k = 15, 20, 25, 30.

## Helper definitions (paste inline; one line each, no apostrophes)

```
def wl($h; $n): ($h / $n) as $p | 1.96 as $z | ((($p + $z * $z / (2 * $n) - $z * (($p * (1 - $p) / $n + $z * $z / (4 * $n * $n)) | sqrt)) / (1 + $z * $z / $n)) * 10000 | round / 100);
def rep(f; y): map(select((f) != null)) | (map(f) | mean) as $mx | (map(f) | sd) as $sx | (map(y) | mean) as $my | (map(y) | sd) as $sy | length as $n | {n: $n, slope: ((map(((f) - $mx) / $sx * ((y) - $my)) | add) / ($n - 1)), slope_se: ($sy / ($n | sqrt)), disp: ((map(((f) - $mx) / $sx * ((((y) - $my) / $sy) * (((y) - $my) / $sy) - 1)) | add) / $n / 2), disp_se: ((2 / $n | sqrt) / 2)};
def bins(f): . as $L | [[0, 0.85], [0.85, 0.9], [0.9, 0.95], [0.95, 0.98], [0.98, 1.01]] | map(. as $b | ($L | map(select((f) >= $b[0] and (f) < $b[1]))) as $s | select(($s | length) > 0) | {lo: $b[0], legs: ($s | length), pred: ($s | map(f) | add / length), real: ($s | map(.y) | add / length), se: (($s | group_by(.id) | map(map(.y - (f)) | add) | map(. * .) | add | sqrt) / ($s | length))});
```

`rep` needs `def mean: add / length; def sd: (mean) as $m | (map((. - $m) * (. - $m)) | add / (length - 1) | sqrt);` first.

## Traps met

- A cell result can pass a split-half check and still be a threshold artefact. Two NBA cells did (underdog minutes out ≥ 60; favourite spread ≥ 10.5). Print busts by finer band on both sides of the cut before reporting a cell.
- The KenPom and Cleaning the Glass folders hold one snapshot each (Dec 26). Joining them to earlier games leaks each game's own result: the KenPom-implied total minus the close correlates 0.49 with the total residual from the leak alone.
- `CLA-057_scripts/dataset_a_dedup.jsonl` holds 1,341 settled game-level NBA and NCAAB contracts (91 without an ask). It has no quote time and no parsed rung.
- The NBA summary folder has only 13 games between Nov 16 and Nov 30.
- BP-88's `pace_z` is a referee-crew number; team pace in `nba_feat.jsonl` is a different quantity.
