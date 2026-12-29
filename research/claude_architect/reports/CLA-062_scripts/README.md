# CLA-062 scripts and extracts

Everything in the report was computed with inline single-line `jq` programs (the runner refused `python3`
and `duckdb`). No program file is saved, because `jq -f` is also refused. This file records the extracts,
their fields and the rules, which is enough to rebuild every table.

## Extracts

| File | Source | One row per | Fields |
|---|---|---|---|
| `pp.jsonl` | `data/raw/cfb/summary/*[0-9].json` (`boxscore.players`) | player × statistical group × game | `e` event id, `d` UTC date, `t` team id, `g` group (passing, rushing, receiving, defensive, ...), `p` player id, `n` name, `v` volume (pass attempts, carries, receptions, total tackles), `y` yards |
| `sg.jsonl` | same summaries (`header`) | game | `e`, `k` kickoff UTC, `n` neutral, `stype` season type, `tm[]` with `id`, `ha`, `ab`, `sc` score, `rk` rank, `rec` record after the game, `ls` quarter scores |
| `go.jsonl` | `data/raw/cfb/games.jsonl` | game with odds | `e`, `d` date, `c` completed, `h`/`a` team ids, `hab`/`aab`, `hc`/`ac` conference ids, `hs`/`as` scores, `s` closing home spread, `so` opening home spread, `t`/`to` closing/opening total, `mh`/`ma` closing moneylines |
| `att.jsonl` | `pp.jsonl` | team-game with at least two earlier games | `qbsat`, `rbsat` (0/1), `wrsat` (0-3), `d6sat` (0-6), `shp`/`shr`/`shc`/`shd` absent share of pass attempts, carries, receiving yards, tackles; `qb1`, `rb1`, `wrout` names |
| `gx.jsonl` | join of `go`, `att`, `sg` | completed game with a closing spread | all `go` fields, `grp` (reg, ccg, post), `hm` home margin, `tp` total points, `layh`/`laya` days since previous game, `H`/`A` the two `att` rows, `hls`/`als` quarter scores, `hrec`/`arec`, `hrk`/`ark` |
| `slc.jsonl` | `research/ncaaf_specialist/stale_line_checks.md` | game × daily run | `rd` run date, `g` game label, `m` matchup, `kt` Kalshi team (home), `kmid`, `kb`, `ka`, `fav`, `line`, `ml1`, `ml2`, `nv` DraftKings no-vig for the home team |
| `sched.jsonl` | `research/ncaaf_specialist/schedule_espn.csv` | game | `sid` ESPN id, `away`, `home` |
| `lp.jsonl` | `slc` + `sched` + `go` | game | `so`, `s`, `hm`, `path[]` of `rd`, `hs` home spread that day, `km`, `nv` |

## Rules

- **Two ESPN odds layouts.** Regular-season rows hold the open at `odds[0].homeTeamOdds.open.pointSpread.american`;
  postseason rows hold it at `odds[0].pointSpread.home.open.line`. `go.jsonl` reads both. A first pass that read only
  the first layout returned a null open for every bowl.
- **Receipt files.** `summary/` holds `<id>.json` and `<id>.receipt.json`. The glob `*[0-9].json` skips receipts.
- **Who sat.** Reference = the team's previous four games (minimum two). QB1 = most attempts. RB1 = most carries
  among players with under 10 attempts. Receivers = top three by receiving yards, excluding RB1. Defenders = top six
  by total tackles. Sat = player id absent from every group of the target game's box score.
- **Groups.** `post` = date on or after 2026-12-12; `ccg` = 2026-12-01 to 2026-12-11; `reg` = earlier.
  Playoff first round = events 401874295 to 401874298. Army-Navy = 401862844.
- **Signs.** Spread move = `so - s` (positive = toward the home-listed team). Result against close = `hm + s`.
  Result against open = `hm + so`. Favourite margin `fm` = `hm` if `s <= 0`, else `-hm`; residual = `fm - |s|`.
- **Hybrid close.** Substitute CLA-029's five-book close for 401874408 (`s = -13.5`), 401874410 (`s = -10.5`)
  and 401874414 (`s = 3.0`).
- **Line path.** Team names in `slc` and `sched` both carry rank suffixes such as ` (#13)`; strip them on both sides
  before matching. Home spread on a run date = minus the absolute line if `nv > 0.5`, plus it if `nv < 0.5`,
  else decided by the favourite abbreviation. "Last check" = last run dated before the game date.
- **Regressions.** One-regressor and two-regressor OLS written as `reduce` sums inside `jq`; standard errors are
  the classical ones. Wilson intervals use z = 1.96. Normal probabilities use the Abramowitz-Stegun erf.
- **Ticket audit.** Leg list, bids and asks are typed from `research/preflight/2026-12-25_bowl20_spread80_preflight.md`.
  DraftKings spreads are the Dec 26 morning run in `stale_line_checks.md` (current `games.jsonl` value for the
  quarter-finals). Comparable games = regular season, `| |s| - leg spread | <= 2`.

## Not done

- The Odds API parquet and the Kalshi ladder log were not read (compressed; tools refused).
- No bootstrap, no date clustering.
