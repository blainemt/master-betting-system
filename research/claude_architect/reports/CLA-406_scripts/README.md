# CLA-406 scripts: QB off-target failure-mode and post-mortem review

Written 2026-12-27 (about 21:20–21:50 PT). Every number in the report came from single-line `jq` programs run in this folder. Python was refused in this runner; `qb_offtarget_postmortem_shadow.py` was **not executed**. Run `python3 qb_offtarget_postmortem_shadow.py --selftest` before trusting it.

`R/` = `/workspace/master-betting/research/claude_architect/reports/`, `D/` = `/workspace/master-betting/data/`.

## Holdout handling

The first raw extract from `D/real_kalshi_combos.jsonl` included legs on games dated 2026-12-27. Before this was caught, one summary printed **aggregate per-date hit/miss counts for Dec 27 NFL legs**, with no tickers, players or prices. Those rows were then removed, the two raw files deleted, and every saved file was checked by grep for tickers dated `26DEC27` or later (none remain). No analysis below uses Dec 27+ results. Count this exposure in the holdout ledger.

## Inputs (read-only)

- `D/real_kalshi_combos.jsonl`: `row_type == "leg_grades"` rows (per-ticket grading with per-leg `outcome` relative to our side) and combo fill rows (`placed_at`, `stake`, `max_payout`).
- `research/loss_autopsy/legs_all.jsonl`: `combo` → `placed` (fallback placement time).
- `R/CLA-127_scripts/qb.jsonl`: per-QB game lines 2020–2026 (through 2026 week 15 plus part of week 16).
- `D/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv`: 2026 weekly lines. The headshot URL contains a comma, so fields shift by one: week `.[8]`, game `.[10]`, team `.[11]`, cmp `.[13]`, att `.[14]`, yds `.[15]`, int `.[17]`, cpoe `.[26]`.
- `R/CLA-217_scripts/tgp.jsonl`: team-games with expected starter, as-of last-8 inaccuracy (`inacc`), bucket (`bk`), worst tenth (`w10`), no-history (`nh`), implied team total (`itt`), kickoff (`d`, `kt` Eastern).
- `R/CLA-312_scripts/ctx.json`, `ql.jsonl`, `fl_all.jsonl`: context lookup and walk-forward candidate floor panels.
- `R/CLA-217_scripts/shadow_rows_dabble_nfl.jsonl`: Dabble NFL legs.

## Outputs

| File | Rows | Content |
|---|---:|---|
| `kc_nfl_legs_pre27.jsonl` | 3,294 | Every NFL leg on every graded ticket row (duplicates across regrades), dates up to Dec 26 |
| `kc_nfl_tix_pre27_all.jsonl` | 277 | Ticket rows (all regrades) whose legs all date up to Dec 26 |
| `tix_pre27.jsonl` | 208 | One row per ticket (latest `graded_at`), all legs up to Dec 26: `tr` result, `miss_all` (all sports), `nfl[]` |
| `legs_u.jsonl` | 1,468 | Unique NFL legs (`m`+`sd`) with family, game id, team, QB context `cx` (own), `ocx` (opponent), ticket counts |
| `fills_mve.jsonl` | 433 | Combo fills: ticker, `pa` placed time, stake, payout, label |
| `placed_legsall.jsonl` | 224 | Loss-autopsy placement times by combo |
| `tix_e.jsonl` | 208 | Tickets with placement time `pt` (UTC epoch; 122 known) and `nflx[]` legs with kickoff and `ingame` |
| `tix_c.jsonl` | 208 | Tickets with `ql` (QB-linked YES), `pot`, realized `rcp`, and attribution class `cls` |
| `legs2.jsonl` | 1,468 | Unique legs from `tix_e` with `ingame` (1 if any carrying ticket was placed after kickoff) |
| `rz.json`, `rz2026.json`, `rz_all.json` | 3,833 keys | Realized primary passer by `game|team`: cmp, att, py, it, cpoe |
| `pop.jsonl` | 3,392 | Team-games 2021–2026 with as-of features, opponent as-of CPOE allowed `dz`, realized `rz`, label `ot` |
| `pot_wf.txt` | 548 | Four walk-forward fold summaries, then 2026 per-team-game predictions |
| `potp2026.json` | 544 keys | 2026 `game|team` → P(off-target game) |
| `pot_all.json` | 2,254 keys | 2023–2026 walk-forward P(off-target game) |
| `qb_offtarget_postmortem_shadow.py` | — | Shadow lint prototype (not executed) |

## Key programs (as run; long ones abbreviated only where noted)

**Ticket extract** (then dedupe and seal):
```
grep leg_grades D/real_kalshi_combos.jsonl | grep KXNFL | jq -c 'def d8: capture("-(?<y>[0-9]{2})(?<mo>[A-Z]{3})(?<d>[0-9]{2})") | ("20" + .y + ({"SEP":"09","OCT":"10","NOV":"11","DEC":"12","JAN":"01"}[.mo]) + .d); select(.legs != null) | {tk: .ticker, ga: .graded_at, tr: .ticket_result, nl: .n_legs, nm: .n_miss, nv: .n_void, nu: .n_unfinalized, stake, pnl, src: .legs_from, maxd: ([.legs[].market_ticker | try d8 catch "00000000"] | max), mind: ([.legs[].market_ticker | try d8 catch "99999999"] | min), sports: ([.legs[] | .sport_from_series // .sport] | unique), nfl: [.legs[] | select((.market_ticker // "") | startswith("KXNFL")) | {m: .market_ticker, sd: .side, se: .series, o: .outcome, ev: .expiration_value, ask: .side_ask, pc: .p_cal, pm: (.model_p // .placement_p_alt.model), d: (.market_ticker | try d8 catch null)}], miss_all: [.legs[] | select(.outcome=="miss") | .market_ticker]}' > raw
jq -s -c 'group_by(.tk) | map(sort_by(.ga) | last) | map(select(.maxd <= "20261226")) | .[]' raw > tix_pre27.jsonl
```

**Game join**: Kalshi game segment `YYMMMDD + away + home` matched to `tgp` away rows with codes mapped `JAX→JAC`, `LA→LAR` (162 of 162 segments matched). Leg team = whichever game code prefixes the player segment (longer code wins if both).

**Realized off-target label**: primary passer (max attempts) of the team-game; `ot = 1` if CPOE ≤ −6.46 (20th percentile of 3,790 starts with ≥ 15 attempts, 2020–2026), null if under 15 attempts.

**Opponent as-of CPOE allowed** (`dz`): rows grouped by `opp`, sorted by `t`, mean of the passer CPOE over the previous up-to-8 games strictly before the row.

**Walk-forward fit** (`pot_wf.txt`): logistic regression on `[1, inacc (0 if null), dz.m/5 (0 if null), (itt−22)/4, nh, home]`, 250 full-batch gradient steps at rate 0.8, trained on seasons 2021…s−1, scored on season s for s = 2023…2026. Program:
```
jq -s -c 'def sg: 1/(1 + ((0 - .)|exp)); def fx: [1, (if .inacc==null then 0 else .inacc end), (if .dz==null then 0 else .dz.m/5 end), (((.itt // 22) - 22)/4), (if .nh==1 then 1 else 0 end), (.home // 0)]; def fit($X; $y): reduce range(0;250) as $it ([0,0,0,0,0,0]; . as $w | ([range(0; $X|length) | . as $i | $X[$i] as $x | ((([range(0;6)] | map($w[.]*$x[.]) | add) | sg) - $y[$i]) as $e | $x | map(. * $e)] | transpose | map(add / ($X|length))) as $g | [range(0;6)] | map($w[.] - 0.8*$g[.])); ...' pop.jsonl
```
(the rest computes Brier, log loss, rank AUC and quintiles per fold; full text in the session log). The ablation reran the same fit with a 0/1 feature mask.

**Ticket counterfactuals**: for each lost parlay (`tk` starts `KXMVE`, `tr == "no"`), a rule selects NFL legs to drop; the ticket "flips" if every leg in `miss_all` is dropped. Dropped hits are passed winners, dropped misses are saved legs. For `cap1_per_passer`, `max2`, `one_leg_per_player`, kept legs are the highest asks (null ask treated as 0.80). Gotcha: inside `to_entries | map(.value + {...})` the object constructor sees the entry, not the value; compute derived fields in a second `map`.

**Residual correlations**: for unique pre-game YES legs with an ask, r = (y − ask)/sqrt(ask(1 − ask)); pair sums via (S² − Q)/2 per cluster; ratio estimator with cluster SE sqrt(Σ(ps_c − ρ·np_c)²)/Σnp_c.

## Runner notes

`python3 -c` needs approval (treated as refused). `cd … && … >` is refused; use absolute paths. jq `exp`/`log` are filters (`x | exp`), not functions. `length/length` after a `select` divides the filtered length by itself; parenthesise `(map(select(...))|length) / length`.
