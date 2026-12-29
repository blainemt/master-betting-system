# CLA-146 extracts and programs

Built 2026-12-26 with single-line `jq` only (Python and DuckDB are refused in the parallel runner). Read-only on `data/` and on other reports' extracts. No SQLite, no network, no production code touched. Each command was run by hand from the repo root; this file was never executed as a script. `R` stands for `research/claude_architect/reports`.

## Files

| File | Rows | Content |
|---|---:|---|
| `fg.jsonl` | 6,667 | One row per `CLA-058_scripts/pg2.jsonl` row (player-team-game, 2026-27, slate dates 2026-10-29 to 2026-12-25). Realised foul states `ev`, strictly-earlier player features `a`, team and opponent whistle features `T`, `O`, stint seconds `x` |
| `legs146.jsonl` | 13,215 | Every `CLA-053_scripts/nba_panel_box.jsonl` leg (real Kalshi NBA player legs, Dec 3 to Dec 25) with the `fg.jsonl` features of that player-game where matched (`m` true on 10,532) |
| `wf_pg_logit.jsonl` | 5 | Walk-forward logistic ablation on player-games, one line per target: Brier for the constant, the base model and base + foul features, paired differences with slate-date-clustered SE, last-fold foul weights |
| `cla146_foul_trouble_shadow.py` | | Python port of the feature builder and the post-mortem tag. Never executed (Python is refused in this runner). Run its `--selftest` against `fg.jsonl` before any use |

## `fg.jsonl` field guide

Carried from `pg2.jsonl` (see `CLA-058_scripts/README.md`): `g`, `sd` (slate date = tip minus 10 h, UTC), `ts`, `id`, `nm`, `t`, `pos`, `st`, `listed`, `min`, `pts`, `reb`, `ast`, `pf`, `n` (earlier games played), `b10`, `sd10`, `l3`, `last`, `sr10`, `sl`, `gap`, `newteam`, `trest`, `mp`/`mr`/`ma` (earlier means), `kp10`..`ka25` (rolling 10th and 25th percentile rungs from the previous 20 played), `mar`, `q3m`, `ot`.

Realised, never a feature:

- `q`: personal fouls by period `[Q1, Q2, Q3, Q4, OT]` from play-by-play (`CLA-033_scripts/pq_2026_27.jsonl`; technicals and the duplicate offensive-foul turnover play excluded). Sums to the box `pf` on 5,083 of 5,221 played rows (97.4%).
- `ev.q1`: 2 or more fouls in Q1. `ev.h1`: 3 or more by halftime. `ev.f` = `q1 or h1` (the catalog NBA-09 event). `ev.q3`: 4 or more through Q3. `ev.p5`, `ev.fo`: 5+ and 6 box fouls.
- `ev.tb`: elapsed second of the trigger foul (second foul if it came in Q1, else the third foul if before the half). `ev.sot`: first substitution out at or after `tb` and before the half. `ev.o120`: out within 120 s of the trigger. `ev.bsec`: first-half seconds on the bench after that substitution (capped at the half; ESPN does not log every period-start return, so this is an upper bound for Q1 triggers).
- `x`: `sec`, `q4`, `gt0` from `CLA-117_scripts/stints.jsonl`.

Strictly earlier (games with `ts` below this game's, same season, history taken from the complete box file `CLA-058_scripts/box_full.jsonl`, not from `pg2.jsonl`, which starts at each player's sixth game):

- `a.n`: earlier games played. Equals `n` on all 6,667 rows (the check that the history is complete).
- `a.pf36`: `36 * (sum pf + 100 * L) / (sum min + 100)`, `L` = league fouls per minute over all earlier slate dates.
- `a.ftr`: `(count of earlier ev.f games + 10 * p0) / (a.n + 10)`, `p0` = `(prior-season events + 20 * L25) / (prior-season games + 20)`, `L25` = 2025-26 league event rate (0.0910, from `CLA-033_scripts/pq_2025_26.jsonl`).
- `a.ftrl`: same with the as-of current-season league rate `a.las` in place of `p0`.
- `a.ftraw`, `a.nft`, `a.f10` (events in the last 10 played), `a.ftrpv` (prior-season raw rate, 20+ games), `a.npv`.
- `a.bc`: benching cost = (mean of `min - b10` in earlier event games) minus (the same in earlier non-event games), times `k / (k + 4)` with `k` = `a.nbc` earlier event games that had a baseline.
- `a.p5r`: shrunk share of earlier games with 5+ fouls (10 pseudo-games at the 2025-26 rate).
- `T`, `O` (player's team, opponent): `n` earlier games, `pf` fouls committed per game, `fd` fouls drawn per game (the other side's fouls), `fta` free-throw attempts per game, from `CLA-085_scripts/nba_teambox_raw.jsonl`.

Trap found while building: a first version accumulated history over `pg2.jsonl` and silently lost every player's first five games (`a.n` never matched `n`). Always check `a.n == n`.

## Programs

All programs are single-line `jq`. The helper block (`clip`, `sig`, `dot`, `solve`, `fit`, `cse`) is line 47 and section 5 of `CLA-117_scripts/README.md`; `cse` here clusters on `.sd` for player-games and `.dt` for legs.

1. `fg.jsonl`: `cat R/CLA-058_scripts/pg2.jsonl R/CLA-058_scripts/box_full.jsonl R/CLA-033_scripts/pq_2026_27.jsonl R/CLA-033_scripts/pq_2025_26.jsonl R/CLA-117_scripts/stints.jsonl R/CLA-085_scripts/nba_teambox_raw.jsonl | jq -s -c '<program>'`. Row types are told apart by `has("listed")` (pg2), `has("players")` (box), `has("ft")` (2026-27 quarter rows), an array `pf` without `ft` (2025-26 quarter rows), `has("sec")` (stints) and an array `t` (team box). The feature definitions above are the whole program.
2. Mechanism table (report section 4): filter `min > 0 and b10 >= 24 and gap == 0 and newteam == false and st == true`; group by the first true of `ev.fo`, `ev.q1`, `ev.h1`, `ev.q3`, `ev.p5`.
3. Persistence (section 5): filter `min > 0 and b10 >= 20 and gap == 0 and newteam == false`; `y = ev.f`; Brier of `a.las`, `a.ftr`, `a.ftrl`; buckets at `a.ftr` cuts 0.05, 0.08, 0.11, 0.15, 0.20 and `a.pf36` cuts 2.0, 2.5, 3.0, 3.5, 4.2.
4. Star-floor buckets (section 6): filter `min > 0 and gap == 0 and newteam == false and sr10 >= 0.7`, then `b10 >= 28` or `b10 >= 20`; terciles at `a.ftr` 0.08 and 0.15; flag `a.ftr >= 0.15`; outcome contrasts with the slate-date-clustered `dz` of `CLA-117_scripts/README.md` section 5 applied to a 0/1 outcome.
5. Walk-forward on player-games. Five chronological blocks of slate dates (index `floor(i * 5 / number of dates)`), block 0 train-only.
   - Section 6.3 (tercile rates, runs in seconds): for each test block, `pc` = mean outcome over earlier blocks; challenger = `(sum of outcome in the tercile + 50 * pc) / (n in the tercile + 50)` over earlier blocks, terciles at `a.ftr` 0.08 / 0.15 and `a.pf36` 2.7 / 3.5; paired Brier difference with `cse`.
   - Section 6.4 (`wf_pg_logit.jsonl`, about 2 minutes in the background): rows also need `O.n >= 3`; base `x0 = [1, (b10-30)/5, clip(sd10/4;0;3), clip((b10-l3)/4;-2;2), sr10>=0.7, pos==C]`; foul block `xf = [clip((ftr-0.11)/0.06;-2;3), clip((pf36-3.1)/0.7;-3;3), clip((O.fd-20.5)/2;-3;3)]`; `fit(rows; K; 1)` with the Newton loop cut to 5 steps; targets `ftg`, `s80`, `rm10`, `any25`, `brk`.
   - A first version with 14 weights (adding `b10-last`, rest, guard, benching cost and an `ftr x O.fd` product), 8 targets and 7 Newton steps was stopped at the 10-minute background cap with no output. Do not relaunch it in that form.
6. `legs146.jsonl`: `cat fg.jsonl R/CLA-053_scripts/nba_panel_box.jsonl | jq -s -c`, key `gid + "|" + letters-only lowercase player name`.
7. Real-leg tables (section 7): filter `m and (ask - bid) < 0.05 and ask >= 0.9 and gap == 0 and b10 != null`; classes by `side`; `dz` on `hit - ask` clustered on `dt`.
8. Real-leg walk-forward (section 7.3): four chronological blocks of leg dates, block 0 train-only; base `[1, logit(clip(ask; 0.02; 0.985))]`; foul block = the first four entries of `xf`; `fit(rows; K; 1)`.
9. Protected legs (section 8): `cat fg.jsonl R/CLA-102_scripts/prot_yes_joined.jsonl`, key `sd + "|" + first initial + surname` in capitals.
10. Tail totals (section 9): game whistle index `W = (T.pf + T.fd + O.pf + O.fd) / 2`, `FT = T.fta + O.fta` (both sides with 5+ earlier games), joined to `R/CLA-085_scripts/nba_wf_legs.jsonl` on game id; `dz` on `y - p1`.
11. Dabble (section 10): `cat fg.jsonl R/CLA-088_scripts/legs_u.jsonl`, `lg == "nba"`, graded, key event id + letters-only name.
