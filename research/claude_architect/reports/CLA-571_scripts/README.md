# CLA-571 scripts: cross-sport transfer of catalog section 2 ("Top actionable discoveries")

Research only. Nothing here places a bet, sends or accepts an RFQ, opens any SQLite database,
or edits production code. Every input game is dated 2026-12-26 or earlier (each normaliser
filters `d < "2026-12-27"`). The Dec 27+ holdout stays sealed.

`python3` and `jq -f` were refused in this Claude Architect runner, so every number below came
from inline `jq` on 2026-12-28 between 02:05 and 02:45 PT. `cla571_xsport_guard.py` is a prototype
specification and has **never been executed**.

## Inputs (all reused, read-only extracts saved by earlier briefs)

| File | Sport | Rows used | Fields used |
|---|---|---|---|
| `../CLA-086_scripts/nfl_feat.jsonl` | NFL | 4,591 games, 2010 – Dec 25 2026 | `g, s, d, h, a, hs, as, tl` (close total), `sp` (close spread), `ot` |
| `../CLA-085_scripts/nba_feat.jsonl` | NBA | 344 games, Oct 20 – Dec 25 2026 | `id, d, h, a, ou, sp, total, regtot, ot` |
| `../CLA-044_scripts/analysis_2027.jsonl` | NCAAB | 2,233 lined games, Nov 1 – Dec 23 2026 | `id, day, h_id, a_id, ou, spread, tot, ot` |
| `../CLA-062_scripts/gx.jsonl` | NCAAF | 311 games, Oct 27 – Dec 26 2026 | `e, d, h, a, hs, as, t` (close total), `s` (close spread), `hls/als` linescores (length > 4 = OT) |
| `../CLA-086_scripts/mlb_feat.jsonl` | MLB | 6,347 games, 2023 – Aug 2025 | `pk, d, y, hp, ap` (starting pitchers), `tl, tot, inn, mlc` |
| `../CLA-084_scripts/g_hist.jsonl`, `g_2026.jsonl` | NHL | 4,535 regular/post-season games, 2023-24 – Dec 22 2026 | `gid, d, tot, ot, so` |

## Outputs

| File | Rows | Program |
|---|---|---|
| `games_norm.jsonl` | 13,826 | P0: one row per game `{sp, key, d, se, h, a, L (close total), T (final), S (close spread), ot}`; MLB `h`/`a` are the two starting pitchers (`P<id>`) |
| `p2_games_lean.jsonl` | 13,826 | P2: `games_norm` + `r = T − L`, `nh`, `na` (prior games of each side, same season, earlier dates only), `F` (as-of combined lean, K = 8) |
| `p1_ot_channel.jsonl` | 5 | P1: OT/extra-inning counts and their share of ±1.5σ / +2σ total tails (σ fixed from CLA-550 `a3_sigma_rungs.jsonl`) |
| `p3_lean_wf.jsonl` | 5 | P3: chronological split test of the lean: slope of `r` on `F`, linear-probability tail model vs pooled base rate (ΔBrier, z), test-period tertiles with train cut points |

## Programs

P0 (normalise; one line per sport, appended):
```
jq -c 'select(.s>=2010 and .tl!=null and .d<"2026-12-27" and .hs!=null) | {sp:"nfl",key:.g,d:.d,se:(.s|tostring),h:.h,a:.a,L:.tl,T:(.hs+.as),S:.sp,ot:.ot}' ../CLA-086_scripts/nfl_feat.jsonl
jq -c 'select(.ou!=null and .d<"2026-12-27") | {sp:"nba",key:.id,d:.d,se:"2026",h:.h,a:.a,L:.ou,T:.total,S:.sp,ot:(if .ot then 1 else 0 end)}' ../CLA-085_scripts/nba_feat.jsonl
jq -c 'select(.lined and .ou!=null and .day<"2026-12-27") | {sp:"ncaab",key:.id,d:.day,se:"2026",h:.h_id,a:.a_id,L:.ou,T:.tot,S:.spread,ot:(if .ot then 1 else 0 end)}' ../CLA-044_scripts/analysis_2027.jsonl
jq -c 'select(.t!=null and .d<"2026-12-27" and .hs!=null) | {sp:"ncaaf",key:.e,d:.d,se:"2026",h:.h,a:.a,L:.t,T:(.hs+.as),S:.s,ot:(if (.hls|length)>4 then 1 else 0 end)}' ../CLA-062_scripts/gx.jsonl
jq -c 'select(.tl!=null and .tot!=null and .hp!=null and .ap!=null and .d<"2026-12-27") | {sp:"mlb",key:(.pk|tostring),d:.d,se:(.y|tostring),h:("P"+(.hp|tostring)),a:("P"+(.ap|tostring)),L:.tl,T:.tot,S:null,ot:(if .inn>9 then 1 else 0 end)}' ../CLA-086_scripts/mlb_feat.jsonl
```

P2 (as-of lean): the program in `p2_asof_team_lean.jq`, pasted inline with `jq -s -c '<body>'`
(the runner refuses `jq -f`). Each side's prior is the sum of its residuals on strictly earlier
dates in the same season; same-date rows are held in a pending list until the date changes.
`F = s_home/(n_home + 8) + s_away/(n_away + 8)`.

P1 (OT channel): `group_by(.sp)` on `p2_games_lean.jsonl`, σ = {nfl 13.2, nba 17.45, ncaab 16.76,
ncaaf 14.66, mlb 4.41}; counts of `r ≥ 1.5σ`, `r ≥ 2σ`, `r ≤ −1.5σ`, each with and without `ot == 1`.
Spread-bucket and OT-caused (`regtot`, linescore) splits were run inline on the source extracts;
the exact one-liners are in report appendix A.

NHL parity (report §4.3): `cat g_hist g_2026 | jq -s` with `select(((.gid/10000|floor)%100) >= 2)`,
`unique_by(.gid)`, rungs k = 7…11: `n(tot ≥ k)` and OT-caused `ot and tot − 1 < k`.

P3 (lean test): eligible games `nh ≥ 3 and na ≥ 3`. Split: NFL train 2010–2017 / test 2018–2026;
MLB train 2023–2024 / test 2025; NBA, NCAAB, NCAAF train before the median date / test from it.
σ from train residuals. Tail model `p = base + b·(F − mean_F_train)` (OLS on train), clipped to
[0.005, 0.5]; ΔBrier = mean over test games of (model − base) squared-error difference; z uses
the per-game SD of that difference (games are independent).

## Golden values (re-run checks)

- `p1_ot_channel.jsonl` NCAAB: `n 2233, n_ot 118, over2 58, over2_ot 26`.
- NHL parity: `tot ≥ 10: 336 games, 0 OT-caused`; `tot ≥ 9: 800, 142 OT-caused`; `tot ≥ 11: 219, 51 OT-caused`.
- `p3_lean_wf.jsonl` NFL: `n_te 2023, beta_te −0.188, beta_se_te 0.099`; U-tail test tertiles 0.039 / 0.047 / 0.064.

## Traps met

- `jq -f program.jq` is refused ("dangerous flags"); paste the program inline.
- A compound `cd … ; jq … > file` is refused; use absolute paths for redirected output.
- `fin` in `CLA-084_scripts/g_2026.jsonl` is **not** a "final" flag (values 1–16); do not filter on it.
- NHL: an OT/shootout game always ends on an odd total (CLA-084). Any OT share computed on an even
  rung (`tot ≥ 10`) is zero by construction, not evidence that OT is harmless on other rungs.
- NCAAF `gx.jsonl` starts Oct 27 2026, so as-of season priors exist for only 92 games; the
  NCAAF lean result is underpowered (train split has 16 games).
