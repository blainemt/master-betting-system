# CLA-888 scripts

Support files for `../cla-888_live_and_sharp_market_integration_follow_through_on_report_c.md`. Written by Claude Architect worker 5 on 2026-12-30, about 2:48–3:35 AM PT.

`python3` needed approval in this runner and was not used. Every program was a single-line inline `jq` call with absolute paths. No SQLite, no network, no credentials. `R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-888_scripts`.

**Holdout.** No file here holds a result from a game on or after Dec 27, 2026. Pool files (`data/prewarm_pool/pool_2026122[6-9]T*.json`) and the NBA scoreboard snapshots were read for quotes and lines only. `shadow_g888_pool2353.json` holds quotes for Dec 30 games and no outcome.

## Inputs (read-only)

| File | Used for |
|---|---|
| `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | 600 NHL games of 2026-27 play-by-play (goals with period) |
| `R/CLA-878_scripts/nhl_g878.jsonl` | 139 NHL games with DraftKings moneyline, total and final score |
| `R/CLA-878_scripts/pool_sharp878.jsonl` | Sharp-priced pool rows from 215 builds (quotes, `s0` = production `sharp_p`, `imp` = recovered parameter) |
| `R/CLA-794_scripts/u794.jsonl` | Unique placed legs, Dec 1–26, with ask and outcome |
| `R/CLA-869_scripts/g869.jsonl` | DraftKings open and close per NBA game (UTC dates; rows dated Dec 28 are sealed and are filtered out) |
| `data/raw/nba_v2/scoreboard/2026-12-2[2-6].json` | DraftKings open and latest pre-game line for the Dec 22–26 NBA slates |
| `research/loss_autopsy/legs_all.jsonl` | `lead_h` (hours from placement to start; negative = placed in play) |
| `data/prewarm_pool/pool_20261229T2339.json`, `pool_20261229T2353.json` | The two builds the prototype stage ran on |

## Outputs

| File | Rows | What |
|---|---:|---|
| `nhl_pg888.jsonl` | 600 | Per game: `gid`, `d`, `h`, `a`, `hid`, `hs`, `as`, `lp` (last period type), `gl[]` = goals with period `p`, period type `pt`, time `t`, owner team id `o` |
| `nhl_tg888.jsonl` | 1,200 | Per team-game: goals through period 1/2/3 (`g1`, `g2`, `g3`), regulation + overtime goals `gx`, final `fin` (includes the shootout goal), opponent `o1`..`o3`, strictly prior form means `lam`, `opp` (null until both teams have 10 games), `np`, `lp` |
| `n1_state_table.json` | 1 | P(final 6+) by goals after period 1 and 2, by score state, third-period scoring by state, form-dog rows |
| `n2_live_poisson_wf.json` | 1 | Walk-forward live model: split date, scoring shares `r1`, `r2`, state multipliers, Brier and calibration on the test half |
| `n3_sharp_dog.json`, `n3b_sharp_dog_halves.json` | 1 each | 6+ rate by de-vigged DraftKings win probability, by total, date halves, win/loss |
| `n4_ml_logit_wf.json` | 1 | Two-parameter logistic prior on win probability: early-half fit, late-half Brier and log loss, full-sample table |
| `p1_pool_nhl_tt55.json` | 1 | Quotes only: mid vs `sharp_p` vs Poisson price on NHL team-total over 5.5 NO rows |
| `p2_pool_nhl_tt55_ml_prior.json` | 1 | Quotes only: moneyline prior vs mid by win-probability band. Ignore the `mar_check` key; it is a leftover with no meaning |
| `sb888.jsonl` | 30 | Scoreboard lines: `g`, `d` (UTC), `ha`, `aa`, `spc`/`spo` (home spread, latest and open), `toc`/`too` |
| `lead888.jsonl` | | Placement lead per NBA line ticket-leg, sealed tickers removed |
| `nbl888.jsonl` | 221 | Placed NBA line legs: `cls`, `gk`, `d`, ask `a`, outcome `y`, strike `L`, cushion at latest and open line (`cc`, `co`), translator p (`pc`, `po`), `lh`, line source `src`. 4 rows have `nog: true` (no line found) |
| `b1_nba_line_sharp_cells.json` | 1 | Group cells, sharp-below flag, steam, in-play |
| `b2_nba_steam_by_lead.json` | 1 | Steam by placement lead, by date, 2-point moves, by-date paired test |
| `stage_g888.jq` | | **The prototype stage.** Run as `cat previous_pool.json current_pool.json \| jq -c -s '<body>'` (the runner refuses `jq -f`, so paste the body inline) |
| `shadow_g888_pool2353.json` | 242 rows | Stage output on the Dec 29 11:39 PM and 11:53 PM builds: `rows[]`, `summary` |
| `fix_prev888.json`, `fix_cur888.json`, `fix_out888.json` | 19 legs | Constructed fixtures and the stage output on them |
| `multiple_testing_ledger.jsonl` | 11 | Looks counted in this pass (231 outcome cells, 6 families) |

## Definitions used by the programs

- **Team-game build** (`nhl_tg888.jsonl`): games sorted by date and id; a `reduce` keeps season-to-date goals for and against per team and emits both team rows before updating, so `lam` = (team GF/GP + opponent GA/GP)/2 uses earlier games only. Shootout goals (`pt == "SO"`) are left out of the period counts and are in `fin`.
- **Live model**: remaining goals ~ Poisson(`lam` × share), share fitted on the earlier half as Σ(final − goals so far) / Σ `lam` (league mean where `lam` is null). P(6+) = 1 − Σ_{i < 6 − g} Poisson pmf.
- **De-vigged win probability**: `mlh / (mlh + mla)`. Production-style team mean for the Poisson comparison: (T ± 3.6·(pw − 0.5))/2.
- **Moneyline prior**: logistic in (pw − 0.5), 25 Newton steps. Full-sample weights −2.3679303, 6.5526582; early-half weights −2.2939965, 6.4207417.
- **NBA leg parse**: ticker `SERIES-26DECddAWYHOM-[TEAM]N:side`; strike L = N − 0.5; home team = letters 4–6 of the team block. ESPN codes GS, NO, NY, SA, UTAH, WSH map to GSW, NOP, NYK, SAS, UTA, WAS. A Kalshi date token is matched to a line row dated the same day or the next (line dates are UTC).
- **Translator SDs**: total 17.4, margin 14.15, team total 11.2 (season residuals against the DraftKings close, 344 games; a small look-ahead in scale).
- **Steam bucket**: `cc − co` ≥ 1 toward, ≤ −1 against, else flat.
- **Cell**: n, games, hit, mean ask, 100·Σ(y − ask)/n, z = Σ(y − ask)/√Σ_games(Σ(y − ask))², Brier.
- **Stage win probability** (NHL team-total over 5.5 NO): mean over same-build, same-team spread NO rows of Φ(line/2.30 − Φ⁻¹(sharp_p)).

## Traps met

- `g869.jsonl` stops at about Dec 22 apart from the Christmas games; the scoreboard snapshots fill Dec 22–26. Scoreboard events are all `STATUS_SCHEDULED`, so their "close" is the last pre-game line in the snapshot.
- 54 of the 217 joined NBA line legs were placed in play (`lh` < 0). A pregame sharp probability means nothing for them; they are reported separately.
- A `map(a, b) | add / (2 * length)` divides by twice the doubled length: the first team-total SD printed 7.93 and the true value is 11.2.
- `sharp_age_min` is 0.0 on every line row of the build tested, so a staleness check on that field cannot fire.
- `tier` F is assigned before holds are looked at. Use `eligible_now` (no block and no hold) to decide whether a leg may be placed.
- `stage_g888.jq` is a saved copy of the program that ran inline. Before relying on it, re-run it on the two fixture files and compare with `fix_out888.json`.
