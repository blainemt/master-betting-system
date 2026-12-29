# TRACE: where p comes from on NFL ticket legs, and where NFL_FLOOR_HAIRCUT is read

Codex Manager, Fri Dec 4 2026 (PT). Read-only trace; sources: Blindspots pass 75 (`research/blindspots/2026-12-04_nfl-served-path-zero-edge-vs-ask.md`, ee12cfdf1), IDEA-250 audit (`research/model_continuous/nfl_served_p_audit_2026-12-04/REPORT.md`, 0790e98ab), and my own `git grep` of tracked code (no scan of `data/` or `*.db*`).

## 1. Where NFL_FLOOR_HAIRCUT is read (before this patch)

`git grep NFL_FLOOR_HAIRCUT -- '*.py' '*.sh'` -> only `scripts/daily_plan.py` (+ `tests/test_daily_plan.py`).

- `nfl_floor_haircut()` (env `NFL_FLOOR_HAIRCUT`, default 0.02, 0 disables, invalid/negative -> 0.02) and `nfl_haircut_flag()` are defined in daily_plan.py.
- It is applied in exactly one place: `daily_plan.list_a`, inside `if r['league']=='nfl'`, after `book_floor.blended`: `p_live = max(0, p_live - h)`; the uncut value is kept in `model_pre_nfl_haircut`; flag `nfl haircut -2pp` is informational (`blocking_flags` ignores it).
- `list_a` only maps `PROP:player_receptions` for NFL. `floor_cal_v1.json` has `nfl:reception_yds / rush_yds / pass_yds` with `live=False` and empty floors, so a one-line market add would not price yardage either.
- Nothing in Bet Placer reads it: `research/live_snipe/dec03_hp/{pool,build5,place2,guards}.py` and `scripts/place_combo.py` contain no `KXNFL`/NFL reference at all (git grep), so `dec03_hp` is NBA+NHL only and has no NFL builder.

Result: only the 14 of 558 NFL ticket-leg rows (2.5%, Oct 29 KXNFLREC, via daily_plan) could ever have been touched. Zero yards / TD / passing / spread / ML legs.

## 2. What actually produces p on real NFL tickets (Nov 21 onward)

There is no single NFL builder. Every weekend's NFL legs were priced by a one-off script under `research/live_snipe/<slate>/` (all Bet Placer / slate territory). All of them read the same forecast artifact `data/predictions/nfl_<date>[_v4].json` (`players[...]['markets'][market]` with `pmf` for counts, 99 `quantiles` for yards) and `games_<date>.json` for moneylines, then turn it into P(YES) differently:

| path (IDEA-250 `path_id`) | legs of 558 | code | p formula |
|---|---:|---|---|
| forecast_quantiles_uncalibrated | 171 | `nov28_scan/nfl1000x/cands.py`, `nov29_live500x/build.py` | share of 99 quantiles `>` line (build.py) or `>=` line (cands.py); no calibration; **this is the Sunday-shaped path** (yards, passing, TDs) |
| pmf_cal_blend | 125 | `nov22_nfl/score.py`, `nov22_big` | `1 - sum(pmf[:floor(line)+1])` then `engine/cal_blend.cal_prob` (Platt, no price) |
| pmf_tail_or_raw_slimmed + pmf_tail_runtime | 113 | `nov28_big/score.py`, `nov28_altparlay/score.py` | PMF/quantile sum, `engine/tail_runtime.adjust` or raw |
| pmf_raw_uncalibrated | 22 | Nov 25/27 altparlay | `1 - sum(pmf[:floor(line)+1])`, raw |
| no_model_p | 100 | manual / stripped receipts | none |
| b29_gameline | 9 | `live_snipe/b29/score.py` | NormalDist around book main |
| daily_plan_receptions | 14 | `daily_plan.list_a` | floor_cal / reception_mean (+ haircut) |

Other readers of the same artifact: `models/v2/runtime.py:p_over` and `probabilities` (PMF `1 - sum(pmf[:floor(line)+1])`, wrapped by `serve_p_or_none`, which drops p<=.05 or >=.95; quantile branch uses `(below+0.5)/(n+1)` smoothing, which differs from build.py's plain count) feed the paper trial (`_build_day_v15.py`) and `research/mass_search/build_data.py` -> `k_legs.parquet`, the data Blindspots scored (`model_p`, `model_p_raw`, `ask`, `y`).

So the "served p" in Blindspots' 728-leg table is path 1/3/4 (forecast PMF/quantiles). The haircut shipped in c451d9eaf never reaches it, and nothing forces a Sunday builder to import any shared pricing function. The nine formulas above differ in tie handling (`>` vs `>=` vs smoothed), calibration (none, Platt, tail) and saturation drop, so even the "same" p is not reproducible across builders.

## 3. Can one builder path reach Sunday's legs? Yes, as a shared module plus a pool script

Practical to unify at the p-to-ticket seam, without touching the placers:

1. `models/nfl_served_p.py` (new): single home of `nfl_floor_haircut()` (env `NFL_FLOOR_HAIRCUT`, same semantics), `nfl_haircut_flag`, `apply_nfl_haircut`, the two raw-p rules (quantile `>` line = nov29 build.py; PMF `P(X>=floor(line)+1)` = runtime.probabilities/nov22), and `serve_nfl_leg()` returning `model_p`, `model_pre_nfl_haircut`, `nfl_haircut`, `p_source='nfl_served_p_v1:<src>'`, `flags` and an informational `p_ev_ask_capped = min(p, ask)`. `nfl_leg_problems(leg)` flags any `KXNFL*` leg whose p did not come through it (hook for a placer guard).
2. `scripts/nfl_pool.py` (new): one NFL pool builder replacing the per-slate cands.py/build.py copies; every NFL leg (yards, passing, receptions via PMF, ML via games file) goes through `serve_nfl_leg`; YES by default, `--sides yes,no` optional; event codes derived from the forecast `event_id` (no hardcoded game map; `WSH`/`WAS` handled).
3. `scripts/daily_plan.py`: drops its private copy and imports from the module; `list_a` now calls `apply_nfl_haircut`. Same numbers (`max(0,p-h)`, None passes through, same flag), so `test_nfl_floor_haircut` and `test_nfl_haircut_flag_does_not_veto_eligibility` still pass unchanged.

What this does NOT do (cannot without editing Bet Placer): force a hand-written Sunday script to use `nfl_pool.py`. The enforcement hook is `nfl_leg_problems`; wiring it into `place2.py`/`guards.py` or the NFL ticket receipt writer is Bet Placer's call (snippet in README.md). Until that is wired the honest label is: **NFL is fixed only for legs built through `scripts/nfl_pool.py`.** If Bet Placer will not adopt the pool script before Sunday, fall back to the rename (see README "Fallback").

## 4. Is -2pp mis-sized? Not changed, but flag it

- The -2pp is Exp 191 / MR-29 evidence on the reception-floor path (-1.45pp [-2.64,-0.26] on 2025, -1.1pp synthetic 2026 holdout). It was sized for that path.
- On the forecast PMF/quantile path the 2026 gap is `hit - p` about -12.4pp [-16.4,-8.6] at p>=.80 (728 legs/18 games, Blindspots; IDEA-250 reproduces -13.47pp on Nov 15-27), but `hit - ask` is -0.4pp [-5.1,+4.3]: the p>=.80 legs are priced at the ask with no edge. A flat 2pp cut leaves ~10pp of that gap in place (dry run: legs with p above ask 168 -> 153 of 490; mean claimed edge on them +0.113 -> +0.104).
- The 12pp YES-side shortfall vs ask (116 legs, CI [-24.4,+0.5]) is in-sample on Nov 15-29 and underpowered; I did not size anything from it. The right size for this path is not 2pp and not 12pp until the pre-registered forward look (PREREG_LOOK.md) is read. I kept the default at 2pp so the builder is one switch with the existing semantics; `NFL_FLOOR_HAIRCUT` can be raised for Sunday without code changes, and `p_ev_ask_capped` is emitted for any gate Bet Placer chooses to apply (Blindspots' min(p, ask)).
- Calibration difference: the unified pool uses the raw quantile/PMF p of nov29_live500x (uncalibrated), not the Platt path of nov22. Matching what the most recent real NFL ticket used was the regression target.
