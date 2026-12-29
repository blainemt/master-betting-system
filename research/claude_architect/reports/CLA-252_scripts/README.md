# CLA-252 prototype files (NCAAB-04, tempo suppression and pace control)

Built 2026-12-27, 07:37–08:25 PT. Research only: reads JSON files under `data/cbb/` and other reports' extracts, writes only into this folder. No database, no network, no production import.

**What ran and what did not.** `python3`, `duckdb` and `jq -f` are refused in this runner. Every output file here was produced by pasting the body of a `.jq` file inline (`jq '<body>'`). The `.jq` files are transcriptions of those bodies and could not be re-run from file. `tempo_suppression.py` and `test_tempo_suppression.py` are a port of the same logic and have **never been executed**; the tests assert equality with the `jq` outputs in `tests/`.

## Pipeline

`S` = `research/claude_architect/reports/CLA-252_scripts`. Type paths in full where shell variables are refused.

| Stage | Program | Command shape | Output | Rows |
|---|---|---|---|---:|
| A. Game rows | `stage_a_games.jq` | `cat data/cbb/summaries/*.json \| jq -c '<body>' > S/stage_a_games.jsonl` (about 2 minutes) | `stage_a_games.jsonl` | 2,757 |
| B. As-of features and team state | `stage_b_asof.jq` | `jq -s -c '<body>' S/stage_a_games.jsonl > S/stage_b_all.jsonl`, then `grep '"typ":"g"'` and `grep '"typ":"state"'` | `stage_b_asof.jsonl`, `state252_asof_2026-12-24.json` | 2,234 and 1 |
| B for an earlier date | same | `jq -c 'select(.dayn < 20809)' S/stage_a_games.jsonl \| jq -s -c '<body>' \| grep '"typ":"state"'` | `state252_asof_2026-12-22.json` | 1 |
| C0. Slate | inline, see below | `cat data/cbb/scoreboard_20261228.json \| jq -c '<slate body>'` | `slate_2026-12-28.jsonl` | 36 |
| C. Shadow rows | `stage_c_shadow.jq` | `cat <state> <slate> [<legs>] \| jq -c -n '<body>'` | `shadow_ncaab04_2026-12-28.jsonl`, `shadow_ncaab04_2026-12-22.jsonl` | 36, 75 |
| D. Post-mortem | `stage_d_postmortem.jq` | `cat <shadow> S/stage_a_games.jsonl \| jq -c -n '<body>'` | `postmortem_ncaab04_2026-12-22.jsonl` | 75 |

Slate body (C0): `def num: if . == null then null else (tostring | gsub("[+ou]"; "") | (tonumber? // null)) end; .events[] | (.competitions[0]) as $c | ($c.competitors | map(select(.homeAway == "home")) | .[0]) as $h | ($c.competitors | map(select(.homeAway == "away")) | .[0]) as $a | (($c.odds // []) | .[0]) as $p | ((.date[0:16] + ":00Z") | fromdateiso8601) as $ts | {typ: "slate", id, dt: .date, dayn: ((($ts - 18000) / 86400) | floor), hi: $h.team.id, ai: $a.team.id, hab: $h.team.abbreviation, aab: $a.team.abbreviation, neutral: ($c.neutralSite // false), ou: ($p.overUnder // null), ou_open: ($p.total.over.open.line | num), sp_home: ($p.spread // null), prov: ($p.provider.name // null), status: .status.type.name}`

Stage C input rows are dispatched on `typ`: `state` (one), `slate` (one per game), `leg` (optional: `event_id`, `ticker`, `side`, `thr`, `ask`, `bid`, `cal_p`, `quote_utc`, `placed`), `cfg` (optional overrides of `steal_cut`, `min_prior`, `dist_lo`, `dist_hi`, `haircut`, `max_state_age`).

## Other files

| File | Content |
|---|---|
| `slate_2026-12-22.jsonl`, `legs_2026-12-22.jsonl` | Replay-day inputs: 75 Division I games of Dec 22 from stage A (closing line), 867 Kalshi total legs of Dec 22–23 from `CLA-119_scripts/kal_tot2.jsonl` (751 attach to the slate). That table has no tickers, so `ticker` is a synthetic key `KXNCAAMBTOTAL|<ESPN id>|<side>|<threshold>`; `bid` is rebuilt as `2*mid - ask` |
| `res_walkforward_flag.json` | Walk-forward flag backtest on `stage_b_asof.jsonl` (report section 6) |
| `res_kalshi_legs.json` | Real Kalshi legs joined to the prototype flag (report section 7) |
| `tests/fixture_summary.json` → `tests/expected_stage_a.jsonl` | Hand-made 17-play ESPN summary and its stage A row |
| `tests/fixture_games.jsonl` → `tests/expected_stage_b.jsonl` | 20 synthetic games (6 teams, 6 dates, one non-Division I game, one game without play-by-play) and the 19 feature rows plus state |
| `tests/fixture_slate.jsonl` → `tests/expected_shadow.jsonl` | 5 slate games, 6 legs, a `cfg` row lowering the cut to 0.0975 so one game flags |
| `tests/fixture_finals.jsonl` → `tests/expected_postmortem.jsonl` | Finals for three fixture games and the graded rows |
| `tempo_suppression.py`, `test_tempo_suppression.py` | Python port and 26 unit tests. Not executed |

## Field notes

- `dayn` is the US Eastern (UTC−5) date as days since 1970-01-01. Dec 22, 2026 = 20809. The fixed five-hour offset is wrong by one hour during daylight time (before Nov 1, after Mar 14).
- `ah`, `aa` in stage A: per-team possessions `n`, timed possession seconds `ls` over `ln` possessions (only lengths 0–60 s are timed), `sL` possessions that began with the team's own steal. `bh`, `ba`: box-score `fga`, `fta`, `orb`, `tov`, `stl`.
- A game enters the state only if both teams are Division I (`team.groups.parent.id == "50"`) and both have play-by-play and box counts (`ok`). Features for a date are written before that date's games are appended.
- The possession-length and tempo effects are solved by Gauss-Seidel to a largest change below 1e-9 (warm-started; 21 sweeps on average, 36 at most), so the state for a date does not depend on how many earlier dates were processed in one run.
- `sx` (shadow field `exp_steal_rate`) is the only input to the flag. Tempo, suppression and pace-control fields are informational.

## Checks made (all with `jq`)

| Check | Result |
|---|---|
| Stage A against `CLA-162_scripts/ts_feat.jsonl` inputs, 2,224 shared games | possession length, steals, turnovers, pace, date: zero differences |
| Stage B against the same table | `sx`, `nx` identical; flag 516 = 516, no disagreements; `O`, `D` within 0.0014 s; tempo effect r = 0.9995 |
| State rebuilt from games before Dec 22, pushed through stage C, against the walk-forward rows for Dec 22 (75 games) | largest difference 5e-7 (rounding to six decimals); flags and prior-game counts identical |
| Stage D leg results against the source table's `hit`, 751 legs | 751 agree |
| Hand derivation of the 17-play fixture | home 4 possessions, 83 s over 3 timed; away 4 possessions, 92 s over 4, one begun by a steal: matches |

## Traps met

- A flag-conditional training rate can point the wrong way when early folds carry the opposite sign (YES Over − 10: flagged legs hit less in 4 of 4 folds, yet the walk-forward conditional probability is worse than the pooled rate).
- On the in-scope Kalshi legs, `min(cal_p, mid)` scores worse than the mid alone (0.1003 against 0.0990), so `p_shadow` is built on the mid.
- `jq -f` is refused with "dangerous flags"; so is `python3 -c "print(1)"`.
