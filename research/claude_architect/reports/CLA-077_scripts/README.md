# CLA-077 helper notes

All work was read-only and ran from the repo root on 2026-12-26 PT (17:23–17:45). Python, DuckDB and awk are refused in this runner, so every pass was an inline single-line `jq` program. No SQLite file or parquet file was opened. The programs were not saved as `.jq` files because `jq -f` is refused; each pass is described below by input, grouping and formula.

## Extracts

| File | Rows | Built from | Fields |
|---|---|---|---|
| `nba_games.jsonl` | 344 | `cat data/raw/nba_v2/summary/*.json \| jq -c` | `g` game id, `date`, `h`/`a` team codes, `hs`/`as` final scores, `hq`/`aq` period scores (more than 4 entries = overtime), `hsp`/`hspo` DraftKings closing and opening home spread (negative = home favored, from `pickcenter[0].pointSpread.home`), `tot`/`toto` closing and opening total, `hml`/`aml` moneylines |
| `nba_pl.jsonl` | 3,965 | `nba_games.jsonl` + `../CLA-058_scripts/pg2.jsonl`, played rows with `n20 >= 8` | `g`, `sd`, `t`, `nm`, `min`, `pts`, `mp` (mean points of the previous 20 played games; checked against the full box table), `b10`, `line` (team's closing line), `mar` (team margin), `tot`, `pt` (game points), `tpts` |
| `nba_2x2.jsonl` | 350 | `nba_pl.jsonl` | For each subset (`all20`, `fav20`, `dog20`, `fav20b`, `dog20b`, `fav14`, `all14`), script event `a` and player rung `b`: `n`, `g` games, `nA`, `nB`, `nAB` |
| `nba_legs.jsonl` | 11,638 | `nba_games.jsonl` + `../CLA-053_scripts/nba_panel.jsonl` | Real Kalshi NBA prop legs: `gid`, `d`, `mk`, `sd`, `thr`, `pl`, `tm`, `ask`, `cp`, `hit`, team `line`, `mar`, `tot`, `pt` |
| `nhl_legs.jsonl` | 2,461 | `../CLA-060_scripts/games.jsonl` + `ft_results.jsonl` + `ft_legs.jsonl` | Real `KXNHLPTS` legs: `id` game, `d`, `sd`, `th`, `pl`, `tm`, last pre-tip `ask`, `hit`, `T` game goals, `tg` own goals, `og` opponent goals. 299 rows with no box score or no result carry `miss: 1` |

Kalshi NHL team codes `LA`, `SJ`, `TB`, `NJ` map to `LAK`, `SJS`, `TBL`, `NJD`. Team-level derived values in the NBA files: favorite margin `fm` = `mar` if `line < 0` else `-mar`; own team points = `(pt + mar)/2`; implied team total = `(tot - line)/2`.

## Passes

| Pass | Input | Method | Report section |
|---|---|---|---|
| RFQ credit | `research/discovery/gb145_rfq_experiments/rfq_analysis.json` | Variants whose name contains `samegame` or `band_85_89` are same-game; mean, median, range of `credit_vs_naive`, count of `marginal_mult_ratio < 1`, best-maker credit | 2 |
| Break-even grid | none | `kstar = (1 - a/c)/(1 - a)`; `G = 1 + (1 - k)(1 - p)/p` | 3, 5 |
| Copula grid and solver | none | Bivariate normal, Abramowitz-Stegun Phi, bisection inverse, Simpson integration; bisection on rho to match a measured miss ratio | 3, 4.7 |
| Box 2x2 | `nba_pl.jsonl` | Rung = smallest multiple of 5 at or above `mp + d`; counts by subset and event | 4.1, 4.2 |
| Box correlations | `nba_pl.jsonl` | Pearson r of (`pts - mp`) with (`mar + line`) and with (`pt - tot`); SE = sqrt(sum over games of (sum of (z_x z_y - r))^2) / n | 4.1, 4.2 |
| Box margin bins | `nba_pl.jsonl` | Stars by team side and margin-vs-spread bin: mean `pts - mp`, mean `min - b10`, busts | 4.2 |
| Real NBA legs | `nba_legs.jsonl` | Leg groups by market, side, ask band 0.85-0.98, team side; miss rate with and without each event; difference of mean (`hit - ask`) with game-clustered SE | 4.1-4.3 |
| NHL model sample | `../CLA-060_scripts/games.jsonl` + `../CLA-068_scripts/joined.jsonl` | Groups by production points mean; residual = hit minus pmf probability | 4.4 |
| Real NHL legs | `nhl_legs.jsonl` | Same as real NBA legs, events on `T`, `tg`, `og` | 4.4 |
| Pair correlation | `nba_legs.jsonl`, `nhl_legs.jsonl` | All pairs of NO-points legs on different players in a game; sum of e_i e_j over sum of sqrt(a_i(1-a_i) a_j(1-a_j)) | 4.5 |
| Stacks | `nba_legs.jsonl`, `nhl_legs.jsonl`, `nba_pl.jsonl` | Per game or team-game, two highest-ask NO legs on different players plus a script event; joint hit rate over product of the three hit rates | 4.6 |
| Split-half | `nba_legs.jsonl`, `nhl_legs.jsonl` | Miss ratio before and from the median date | 4.8 |

## Pitfalls met

- `data/nba_factors/summary_slim/*.json` (2025-26) has no odds and no box score, so the NBA sample is 2026-27 only.
- `pg2.jsonl` starts Nov 4; recomputing a prior-20 mean from it alone is truncated. Use `../CLA-053_scripts/box_rows.jsonl` to check as-of fields.
- For the favorite and underdog subsets of the real-leg sample, the events "favorite wins by less than line + 10" and "+ 15" select the same rows (43 games), so only one is reported.
- The tracker has no game-level Kalshi legs (spreads, totals); script legs are defined on DraftKings closes and fixed NHL rungs.
