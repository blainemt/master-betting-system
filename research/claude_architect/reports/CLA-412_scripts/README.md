# CLA-412 scripts: first-read target share, failure-mode and post-mortem review

Written 2026-12-27 by Claude Architect worker 6. Python and DuckDB were refused in this runner. Every number in the report comes from single-line `jq` programs run over the files below. The Python in report §10.3 was **not executed**.

Paths: `R/` = `/workspace/master-betting/research/claude_architect/reports/`, `S/` = `R/CLA-412_scripts/`.

## Inputs (read-only; no SQLite opened)

- `R/CLA-410_scripts/tl_nfl.jsonl`: 2,422 placed NFL ticket-legs (sibling brief CLA-410, written earlier on Dec 27). Fields: `tk` ticket, `res` ticket result, `nl`/`nm` ticket legs/misses across all sports, `t` leg ticker, `sd` side, `cls` leg class, `st` stat, `gk` game key, `pk` Kalshi player key, `rung`, `a` = price paid (identical to `m` on every row), `o` leg outcome, `d` game date, `sealed` (false on every row). Latest game date is Dec 26, so the Dec 27+ holdout is untouched.
- `R/CLA-066_scripts/pg.jsonl`: nflverse weekly player-game rows 2020–2026. The 2026 data runs through week 15 plus four week-16 games (BUF@DEN, GB@CHI, HOU@PHI, LA@SEA). Dec 26 (WAS@MIN, CIN@IND) has no box score on disk.
- `R/CLA-133_scripts/fr.jsonl`: CLA-081 walk-forward rung probabilities `p2` (research model).
- `R/CLA-318_scripts/pp2.jsonl`: 9,363 WR/TE player-games 2022–2026 with twins, strict tree rank `rk8` and model floors `f80/f85/f90`.
- `R/CLA-088_scripts/legs_u.jsonl`: graded Dabble legs (NFL receiving subset).

## Outputs

| File | Rows | Content |
|---|---:|---|
| `legs_u.jsonl` | 570 | Unique placed NFL receiving contracts (ticker × side), price averaged over tickets, ticket list |
| `legs_tw.jsonl` | 570 | Plus strict as-of twins (team's previous 8 regular-season games): `ts`, `tsa`, `ts3`, `tsmin`, `tssd`, `ays`, `lead`, `rkA`, `rkWT`, `np`, `lastpl`, and realised game values `cur` when a box exists |
| `legs_tw2.jsonl` | 570 | Plus `pm`, the CLA-081 research-model probability for the leg's side (196 legs; Kalshi rungs off the model ladder are null) |
| `legs_mech.jsonl` | 570 | Plus `tt8` (team's 8-game mean targets), `mech` (`etg` expected targets, `vol` team-volume ratio, `dsh` realised − as-of share, `ypt`, `cpt`) and `why` (miss-mechanism label) |
| `c1_cells.jsonl` | 46 | Cells: [side, cell, n graded, games, hit, misses, n priced, mean price, gap vs price, game-clustered z] |
| `c2_rules_cf.jsonl` | 8 | Two-sided counterfactual per rule: caught misses, passed winners, ticket rescues |
| `c3_near_miss.json` | 1 | Ticket miss histogram, ticket size quartiles, receiving share of misses, the 12 losing tickets with ≤ 2 misses |
| `c4_hist_wf.jsonl` | 66 | Historical panel: flag vs rest gaps (week-clustered) and walk-forward offset Brier gains, 2023–2026 folds |
| `dab_rec_raw.jsonl`, `dab_rec.jsonl`, `dab_rec_graded.jsonl` | 34 | Dabble NFL receiving legs, twins, box-graded outcome `y2` |

## Definitions used by every program

- Week: `floor((date − 2026-09-10)/7 days) + 1` (weeks start Thursday; checked against CLA-133: Dec 17 and Dec 21 are week 15).
- Player match: the Kalshi key with digits removed must start with one of the game's team codes (`JAC→JAX`, `LAR→LA`, `WSH→WAS`). The remainder must equal first initial + last token, or first initial + all later tokens (`ASTBROWN`), optionally + `JR`, with Jr./Sr./II/III/IV dropped. 570 of 570 matched exactly one player id.
- `ts` = Σ player targets ÷ Σ team targets over the team's last 8 games **in which the player had a row**. `tsa` uses all 8 team games. `rkWT` = 1 + number of team WR/TE with more targets over those 8 games (QBs excluded). `rkA` counts RBs too. `lastpl` = player had a row in the team's previous game.
- Miss mechanism (`why`), YES legs: `zero_tgt` if 0 targets; else `share_drop` if `dsh ≤ −0.06`; else `team_vol_drop` if team targets ≤ 0.80 × `tt8`; else `efficiency`. NO legs: `share_spike` if `dsh ≥ +0.06`; else `team_vol_spike` if team targets ≥ 1.20 × `tt8`; else `efficiency`. These labels use realised (outcome) data. They are diagnostics, never features.
- R7 "role-insecure" flag (YES): `ts < 0.13` or (WR and `rkWT ≥ 3`) or `np < 6` or `lastpl == false`. On `pp2.jsonl` the same flag is `ts < 0.13 or (k == "WR" and rk8 >= 3) or n < 6 or (hasf and sret == 1)`.
- Clustered SE: `sqrt(C/(C−1) · Σ_c (S_c − n_c·m)²) / N`, clusters = Kalshi game key (placed legs) or season-week (history).

## Trap found in this run

- A stray `(…) as $x |` binding before an array constructor in jq repeats the whole output once per binding (the stack-size query printed 62 identical lines). The values were right; drop the binding.
