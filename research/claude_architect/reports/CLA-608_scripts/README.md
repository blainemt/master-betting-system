# CLA-608 scripts: self-created shot creation (NBA-07) x live news, steam, in-game state

Research only. All passes were inline `jq` run from `research/claude_architect/reports/`. `cla608_selfcreation_live_gate.py` was **never executed** (python3 needs approval in this runner). No SQLite database was opened. No result for a game on or after 2026-12-27 was read; the newest graded game is 2026-12-25.

## Extracts

| File | Rows | What it is |
|---|---:|---|
| `mvp.jsonl` | 6,568 | One row per Kalshi NBA points contract-side from CLA-114 `ft.jsonl` (quotes stamped before tip): last mid `ml`, ask `al`, width `wl`, minutes from last quote to tip `tl`, last quote time `tlast`, first quote inside T-6h `me`/`te` |
| `j1.jsonl` | 2,563 | `mvp` joined to CLA-145 `legs145.jsonl` points legs (gid + letters-only name + rung + side). `ask145 == al` on 2,563 of 2,563, so the graded ask is the last tracker quote. Adds `sc36`, `scs`, `um`, `m20`, `lsd`, `hit`. 88 games, Dec 3–25 |
| `j2.jsonl` | 2,563 | `j1` + CLA-113 DraftKings open/close total (`to`, `tc`), team spread (`tsp`, `tspo`, negative = favoured), orientation from CLA-602 `gm.jsonl` |
| `j3.jsonl` | 2,563 | `j2` + teammate Outs from CLA-114 `ev.jsonl` (stamped before tip, realised minutes 0, prior-10 minutes ≥ 20); `outmaxsc` = largest absent teammate's as-of self-created attempts per game (`sc36 × min20 / 36`, last `feat145` row strictly before the slate), `outsc_pre` / `outsc_post` split at the last quote time |
| `j4_half.jsonl` | 2,563 | `j1` + halftime state from CLA-033 `pq_2026_27.jsonl` (`h1` points, `f1` fouls, `mar1` team margin via CLA-234 `pg234` team abbreviations), `need = k − h1` |

## Pass outputs

`pA_steam_tier.json` (Kalshi 2c moves × tier), `pB_dk_lines_tier.json` (DK total/spread × tier), `pC_creator_out.json` (creator Out, before/after quote), `pD_staleness_width_price.json` (quote age, width, price band × tier), `pE_halftime.json` (normal re-price calibration, blowout × tier), `pW_walkforward_pregame.jsonl`, `pW_walkforward_half.jsonl` (train Dec 3–14, test Dec 15–25, shift shrunk n/(n+100), t over per-game summed Brier gains, all test games).

Tier: `H` if `sc36 >= 5.2`, `L` if `sc36 < 2.6`, else `M`; cut points are the 33rd/67th percentiles of `feat145` rows dated before 2026-12-03 (no look-ahead into the graded window).

Shared helpers are the CLA-602 `cse`/`st`/`wf` definitions (README of `CLA-602_scripts/`), with `.ph` replacing `.ml` for the halftime passes. Halftime model: `mu = 0.5 × m20 × (0.85 if f1 >= 3)`, `sd = max(2, lsd/√2)`, `p_yes = 1 − Φ((need − 0.5 − mu)/sd)`; jq has `erf`.
