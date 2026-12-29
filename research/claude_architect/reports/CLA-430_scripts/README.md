# CLA-430 scripts — arena official-scorer SOG bias, failure-mode and post-mortem review

Built 2026-12-27 22:00–22:10 PT by Claude Architect worker 2. Research only. No SQLite database was opened.
Python was not run (the parallel runner refuses `python3`); every number in the report comes from the inline jq passes below.

## Inputs (read-only)

| File | Use |
|---|---|
| `research/loss_autopsy/legs_all.jsonl` (8,440 rows, 1,829 NHL, Dec 1–22 NHL) | placed Kalshi ticket legs with result, ask, cal_p, ticket outcome |
| `research/claude_architect/reports/CLA-151_scripts/wf_feat.jsonl` | per game, walk-forward as-of rink SOG effects (`e82H` host rink, `e82A` visitor's own rink, K=82 shrinkage) |
| `research/claude_architect/reports/CLA-336_scripts/legs336.jsonl` | 12,861 production SOG skater-games, `pre` flag, rung probabilities, own-form rink term `v82` |
| `research/claude_architect/reports/CLA-151_scripts/dab.jsonl` | 149 graded Dabble SOG legs with rink terms |
| `research/claude_architect/reports/CLA-241_scripts/res_fwd_dec26.json` | Dec 26 forward day (last pre-holdout NHL slate) |

## Outputs

- `kalshi_nhl_legs_arena.jsonl` — 1,829 NHL ticket legs joined to the as-of rink factor of the game's host rink. Added fields: `eH`, `eA`, `mx = 0.5*(eH − eA)`, `bk` (high > +0.008, low < −0.008, else mid), `pre` (not placed in game and `lead_h` null or > 0), `home`.
- `cla430_rink_postmortem.py` — **unexecuted** Python port of pass P1 + the shadow post-mortem row writer (schema `cla430.rinkpm.v1`). `--selftest` contains a hand-computed fixture.

## Build command (ran)

```
grep '"sport": "nhl"' research/loss_autopsy/legs_all.jsonl | cat research/claude_architect/reports/CLA-151_scripts/wf_feat.jsonl - | jq -n -c 'reduce inputs as $r ({f:{},o:[]}; if ($r|has("e82H")) then .f[($r.g|tostring)] = $r else .o += [$r] end) | .f as $f | .o[] | ($f[(.event_id|tostring)]) as $g | {tag, combo, sd:.slate_date, placed, lead_h, tw:.ticket_won, tl:.ticket_n_legs, tm:.ticket_n_missed, pnl:.ticket_pnl, m:.market, s:.side, line, thr, ask, cal_p, model_p, res:.result, pt:.player_team, player, g:.event_id, ig:(.placed_in_game // false), psrc:.p_source, actual, margin, H:$g.H, A:$g.A, home:(if .player_team==null then null else (.player_team==$g.H) end), eH:$g.e82H, eA:$g.e82A, eH200:$g.e200H, nH:$g.nH, nA:$g.nA, ph:$g.ph, pa:$g.pa, sh:$g.sh, sa:$g.sa, tot:$g.tot, neu:$g.neu, found:($g!=null)} | . + {pre:((.ig|not) and ((.lead_h==null) or (.lead_h > 0))), bk:(if .eH > 0.008 then "high" elif .eH < -0.008 then "low" else "mid" end), mx:(0.5*(.eH - .eA))}' > research/claude_architect/reports/CLA-430_scripts/kalshi_nhl_legs_arena.jsonl
```

Note: the extract does not carry `ticker`; unique-leg passes key on `g + player + line`.

## Analysis passes (one line each, all ran)

- **P1 game-clustered NO-ceiling bucket gaps** — filter `pre`, non-void, ask present, side `no`, market in PTS/GOAL/AST; per bucket, cluster residual `y − ask` by game; `se_cl = sqrt(Σ_g (r_g − gap·n_g)²)/N`. Variants: all rows, drop game 2026020454, by market, by home/road.
- **P1u unique-leg version** — group by `g+player+line` first (one row per distinct leg, mean ask), then the same clustered estimate and an OLS slope of `y − ask` on `eH`.
- **P2 ticket counterfactual** — group by `combo`; for veto sets (high, low, matchup `mx > 0.008`) count flagged legs, misses removed, winners removed, lost tickets whose every miss is flagged.
- **P3 same-game concentration** — group by `[combo, g]`, sort by ask descending, cap at 2 / 3 legs per ticket-game; leg and group miss rates by group size.
- **P4 SOG floors/ceilings on legs336** (`pre` and not neutral) — 1+ floors with `pk[0] ≥ 0.90`, ceilings with `0.90 ≤ cp < 0.95`, bucket by own-form `v82`; tilt counterfactual `p0t = 1 − (1 − pk[0])^(1+v82)` (Poisson zero-term scaling); legs added and removed from the 90% set; Brier over the union.
- **P5 Dabble SOG legs by host-rink bucket** — `dab.jsonl`, drop null `hit` / `eH`.
- **P6 Dec 26 forward** — correlation and slope of game shot deviation on CLA-241 `exp_shift` over 11 games.

Exact jq bodies are reproduced in the report appendix.
