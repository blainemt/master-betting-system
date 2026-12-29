# CLA-600 scripts: yards before contact (NFL-10) × live sharp steam × injury news × live state

Run 2026-12-28 (about 04:40–05:00 PT) by Claude Architect worker 2. `python3` needed approval in this runner and was not used. Every number in the report came from the single-line `jq` programs below, run with absolute paths (`R=/workspace/master-betting/research/claude_architect/reports`). `ybc_live_gate.py` is a standard-library prototype that has **never been executed**. Run `python3 ybc_live_gate.py --selftest` first.

No SQLite file was opened. No outcome for a game on or after 2026-12-27 is in any output:
- 2026 rows from `rpg.jsonl` pass a kickoff-day guard (`CLA-415_scripts/kickoffs_2026.jsonl`). An unmatched game defaults to 2026-12-31 and is dropped.
- ESPN play rows pass a first-wallclock guard (`wc0 < 2026-12-27T08:00:00Z`). 81 of 89 summaries pass.

## Inputs (read-only, all earlier extracts)

| File | Rows | Used for |
|---|---:|---|
| `R/CLA-321_scripts/rpg.jsonl` | 5,182 | RB games 2022–2026: CLA-081 M2 walk-forward rung probabilities `p` for rungs 25/40/50/60/75/100/125, outcomes `y`, `nx` (YBC stand-in), `fav`, `vol4`, `sh4`, final score |
| `R/CLA-591_scripts/glx.jsonl` | 1,678 | 2021–23 sharp open (Tuesday, 2–8 days out) → close (≤ 30 min before kickoff) per team-game: ITT open `oi`, close `ci`, move `mv`, total move `tlmv`, Pinnacle move `mvp`, starter flag `ok`, close age `cage`, Pinnacle last-update age `plu` |
| `R/CLA-597_scripts/tg.jsonl` | 3,392 | nflverse closing ITT `itt` and `qbchg` (starter differs from the previous game) for 2021–26 |
| `R/CLA-415_scripts/kickoffs_2026.jsonl` | 272 | Holdout guard |
| `R/CLA-415_scripts/rush_ticket_legs.jsonl` | 3,608 | Placed ticket legs with PRE/LIVE timing (UUIDv7 order time vs kickoff) and the YBC join |
| `R/CLA-321_scripts/kx_rush_graded_legs.jsonl` | 174 | Graded Kalshi rushing leg-sides with ask, `g`, `tm`, `eff` |
| `data/raw/grading/espn_nfl_*.json` | 89 | 2026 ESPN summaries (weeks 7–16) for halftime state |

## Outputs

| File | Rows | Content |
|---|---:|---|
| `j0.jsonl` | 5,182 | `rpg` + sharp move fields (`mv, mvp, tlmv, oi, ci, smv = mv − tlmv/2, ok, cage, plu`) + `itt, qbchg, won, eff` |
| `j.jsonl` | 5,182 | `j0` + `vac` (max `vol4` of team backs who had a row in the team's previous game and have none today), `pw`, `lead` |
| `a1_cells.jsonl` | 5 | Leg cells by class (f80/f85/f90/b75/b100) × flag, 2022–23 (`pre`) and 2024–26 (`oos`) |
| `a2_oos_brier.jsonl` | 5 | Shrunk cell shifts fitted on 2022–23, Brier gain on 2024–26, game-clustered t, by season |
| `a3_sharp_by_season.jsonl` | 5 | Sharp-move cells by season and splits (starter unchanged, ITT band, efficiency) |
| `a4_sharp_walkforward.jsonl` | 5 | Two-fold walk-forward (fit 2022 → score 2023 and reverse) of the total-drop haircut |
| `a5_real_legs.json` | 1 | Placed rushing legs by timing × side × efficiency (116 unique priced leg-sides) |
| `a7_priced_cells.json` | 1 | Graded Kalshi rushing legs with ask (99) × closing ITT band × efficiency × QB change |
| `rush_plays_raw.jsonl` | 4,418 | ESPN rush plays with period and halftime score (89 games; holdout filter applied downstream) |
| `ht_rush.jsonl` | 292 | Rusher-games of 79 pre-holdout 2026 games: H1 carries/yards, full-game text yards, H1 lead, pregame rungs |
| `a6_halftime.json` | 1 | Walk-forward halftime model (fit weeks 7–11, score weeks 12–16) |
| `ybc_live_gate.py` | — | Prototype gate and shadow writer (not executed) |

## Programs (as run; one line each)

Leg definition used everywhere (`legs`): for each back-game, f80/f85/f90 = the tightest rung with `p ≥ T`; b75 = rung 75 YES when `p[4] ≥ 0.25`; b100 = rung 100 YES when `p[5] ≥ 0.15`. Clustered SE by game `g`.

**J0 join**
```
cat R/CLA-591_scripts/glx.jsonl R/CLA-597_scripts/tg.jsonl R/CLA-415_scripts/kickoffs_2026.jsonl R/CLA-321_scripts/rpg.jsonl | jq -c -n 'reduce inputs as $r ({X:{},T:{},D:{},R:[]}; if ($r|has("oi")) then .X[$r.g+"|"+$r.tm]=$r elif ($r|has("qbchg")) then .T[$r.g+"|"+$r.tm]=$r elif ($r|has("ko_utc")) then .D[$r.g]=$r.day else .R += [$r] end) | . as $S | .R[] | select(.s < 2026 or (($S.D[.g] // "2026-12-31") < "2026-12-27")) | . as $r | ($S.X[.g+"|"+.tm]) as $x | ($S.T[.g+"|"+.tm]) as $t | . + {mv: $x.mv, mvp: $x.mvp, tlmv: $x.tlmv, oi: $x.oi, ci: $x.ci, smv: (if $x == null then null else ($x.mv - $x.tlmv/2) end), ok: $x.ok, cage: $x.cage, plu: $x.plu, itt: $t.itt, qbchg: $t.qbchg, won: (if .sc > .osc then 1 else 0 end), eff: (if .nx == null then "thin" elif .nx < 3.31 then "low" elif .nx < 3.83 then "mid" else "high" end)}' > R/CLA-600_scripts/j0.jsonl
```

**J1 vacancy**
```
jq -s -c 'group_by(.tm + "|" + (.s|tostring)) | map(sort_by(.w) | . as $a | (group_by(.w) | map({w: .[0].w, rows: .})) as $G | [range(0; $G|length) as $i | $G[$i].rows[] | . as $r | (if $i == 0 then null else $G[$i-1] end) as $pv | (if $pv == null then null else ($pv.rows | map(select(.pid as $p | ($G[$i].rows | map(.pid) | index($p)) == null)) | map(.vol4 // 0) | max // 0) end) as $vac | (if $pv == null then null else ($pv.w) end) as $pw | $r + {vac: $vac, pw: $pw, lead: (($G[$i].rows | map(.vol4 // 0) | max) == ($r.vol4 // 0))}]) | .[][]' R/CLA-600_scripts/j0.jsonl > R/CLA-600_scripts/j.jsonl
```
Coverage check: sharp move on 1,071 / 1,073 rows in 2022 / 2023, none later; `itt` on every row; `qbchg = 1` on 119 / 136 / 106 / 110 / 83 rows for 2022–26; `vac ≥ 10` on 63 / 64 / 47 / 43 / 55 rows.

**A1 cells**: the `legs` + `cl` helpers with 18 cells (`all, mv_dn15, mv_up15, smv_dn1, smv_up1, tl_dn15, tl_up15, ok0, low_mvdn1, low_smvdn1, low_flat, high_mvup1, vac10, qbchg, itt19, itt26, low, low_itt19`), grouped by `L`, split into `.s <= 2023` and `.s >= 2024`. Exact text is in the session transcript; the helper is
`def cl: (length) as $N | if $N < 5 then {n: $N} else (map(.h - .q) | add / $N) as $m | (group_by(.g) | map([length, (map(.h - .q) | add)])) as $G | ($G|length) as $C | ((($G | map((.[1] - .[0]*$m) | . * .) | add) * $C / ($C - 1) | sqrt) / $N) as $se | {n: $N, hit, q, d: $m, z: $m/$se} end`.
Trap: an all-hit cell has a near-zero cluster SE, so its z is meaningless (for example `vac10` f85 OOS 23/23 shows z 19.55). The report gives such cells as "all hit".

**A2 OOS Brier**: `fit($rule)` = per-cell mean (h − q) on 2022–23, shrunk by n/(n+100). `score` clamps q + shift to [0.01, 0.99] on 2024–26 and reports the mean Brier gain (×1e4), a game-clustered t, and the gain by season. Rules: `itt_hi` (ITT ≥ 26), `itt_lo` (≤ 19), `low`, `low_itt_lo`, `qbchg`, `vac10`, `grid6` = {L, N} × {lo, m, hi}.

**A3/A4 sharp**: as A1, restricted to 2022–23 rows with `mv`. A4 fits the shrunk shift on the flagged legs of one season and scores the other. Flags: `tl` = `tlmv ≤ −1.5`, `any` = `tlmv ≤ −1.5 or mv ≤ −1.5`, `pin` = `mvp ≤ −1`.

**A5 real placed legs**
```
grep '"isr":true' R/CLA-415_scripts/rush_ticket_legs.jsonl | jq -s -c '... map(select(.d < 261227 and (.o == "hit" or .o == "miss") and .ask != null)) | unique_by(.t + "|" + .s + "|" + .timing) ... group_by([.timing, .side]) ...'
```
Clustered by Kalshi event (`.t | split("-")[1]`).

**A7 priced cells**: `kx_rush_graded_legs.jsonl` rows with ask, `g`, and a hit/miss outcome (99), joined to `tg` on `g|tm` (99 of 99).

**H1 plays**: the CLA-226 P1 rusher/yards parser, plus `per`, the halftime home/away score (max over plays with period ≤ 2) and `wc0` (first play wallclock). Kneels and scrambles are dropped.
**H2 halftime table**: join on `week|team|abbreviated name` (`sn` = first initial + "." + surname with suffixes removed, from CLA-593 R2). 292 rows; text yards equal box yards on 255, within 3 yards on 273.
**A6 halftime model**: `mu` = the pregame median from the rung ladder, interpolated where `p` crosses 0.5. Ratio `r = (yds − yds1 + 5) / (mu/2 + 5)`, pooled by H1 state (L = lead ≥ 7, T = trail ≥ 7, C otherwise) over weeks < 12. P(hit) = share of fit ratios that would clear the remaining need, smoothed as (k + 0.5) / (n + 1). It is scored on every not-yet-cleared rung in weeks ≥ 12. Quantiles of `r` by state are frozen in `ybc_live_gate.py` (`HT_Q`).

## Golden values (for the prototype tests)

- A1 `f85` pre `tl_dn15`: n 100, hit 81.0, q 89.8, d −8.8, z −2.21. A1 `b100` oos `low`: n 185, hit 13.5, q 20.3, d −6.8, z −2.74.
- A2 `b100 grid6`: gain +9.51e-4, t 3.46, by season +9.3 / +7.5 / +12.6. A2 `f85 low`: gain −6.06e-4, t −4.01.
- A6: open legs 784, Brier pregame 0.1485 vs halftime 0.1132; 95+ band 8 of 8, 90–95 band 9 of 9.
