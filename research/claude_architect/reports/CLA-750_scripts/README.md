# CLA-750 scripts: cross-sport transfer of CLA-719 (pass 2)

This folder backs `../cla-750_cross_sport_transfer_follow_through_on_report_cla_719_leg_se.md`. Research only. It was run on December 28, 2026, from 09:08 PT, as Claude Architect Worker 5.

- No SQLite, parquet, `-wal` or `-shm` file was opened. No network was used, no orders or RFQs were sent, and no production file was edited.
- Every graded row is on a game dated before 2026-12-27. NBA dates are converted from UTC to PT (minus 8 h) before the filter.
- Two current files were read for **counts only**: `data/prewarm_pool/latest_pool.json` (series names) and `research/forward_tracker/log.jsonl` (series names via `grep -o`). No outcomes were read from either.
- `cla750_shape_transfer_shadow.py` is a desk-checked prototype. It was **not executed**, because `python3 script.py` is refused in this runner.

All passes are inline jq on absolute paths (`R` = `/workspace/master-betting/research/claude_architect/reports`). Runner quirks: `--arg` and `--argjson` triggered an approval prompt, so constants are inlined as jq `def`s; `.*.` was read as a glob, so squares use `pow(.;2)`.

## Inputs reused

| File | From | Used for |
|---|---|---|
| `R/CLA-635_scripts/st635.jsonl` | CLA-635 | 29,674 real Kalshi legs (NBA props, NHL player points, NCAAB team markets) with First/H/Last mids, widths and outcomes `y`, Dec 3–25 |
| `R/CLA-077_scripts/nba_games.jsonl` | CLA-077 | 344 NBA 2026-27 finals with DK close total `tot` and home spread `hsp` |
| `R/CLA-044_scripts/analysis_2027.jsonl` | CLA-044 | 2,233 lined NCAAB 2026-27 finals with DK close `ou`, `spread` |
| `R/CLA-062_scripts/gx.jsonl` | CLA-062 | 311 NCAAF 2026 finals with close total `t` and home spread `s` |
| `R/CLA-086_scripts/mlb_feat.jsonl` | CLA-086 | 6,352 MLB 2023–Aug 2025 finals with close total `tl` and home win probability `mlc` |
| `R/CLA-691_scripts/nflg.jsonl` | CLA-691 | 7,506 NFL finals and closes 1999 to Dec 26, 2026 |
| `R/CLA-084_scripts/g_hist.jsonl`, `g_2026.jsonl` | CLA-084 | 4,535 exact NHL finals, 2023-24 to Dec 22, 2026 |

## Outputs

| File | What |
|---|---|
| `res_x1_prop_rung_rank.json` | X1: rung rank inside real Kalshi NBA/NHL prop ladders (band L mid ≥ 0.85, L width ≤ 5c) |
| `rows_{nba,ncaab,ncaaf,mlb,nfl}.jsonl` | Game rows `{sp, g, d, T, mh, hs, as}`; `mh` = home expected margin |
| `x2_events.jsonl` | X2: 153,612 walk-forward events (MLB 78,660; NCAAB 46,392; NFL 18,898; NBA 5,688; NCAAF 3,974) (team-total floor and ceiling, favourite-margin floor and ceiling; k ∈ {1, 1.25, 1.5, 2}) with `N` (fixed-SD Normal) and `E` (the sport's own empirical map) |
| `res_x2_cells.jsonl` | X2 cells with Brier scores |
| `x2_nhl_events.jsonl` | X2-NHL: 38,676 team-goal events with `P` (Poisson at an as-of team rate) and `E` (empirical by rate bucket) |
| `res_x3_coupling.jsonl` | X3: same-game pair coupling by sport |
| `cla750_shape_transfer_shadow.py` | Python port of the shadow flags (unexecuted) |

## Programs (bodies as run)

**Rows.** NFL: `{T:.tc, mh:.sc}`. NBA: `{T:.tot, mh:(0 - .hsp)}`, date = UTC − 8 h. NCAAB: `select(.lined)`, `{T:.ou, mh:(0 - .spread)}`. NCAAF: `{T:.t, mh:(0 - .s)}`. MLB: `mh = a + b·logit(mlc)`, with (a, b) fit by OLS of home margin on logit(mlc) on **prior seasons only**: 2023 fit (−0.362, 2.675) for 2023–2024 rows and the 2023–24 fit (−0.359, 2.612) for 2025 rows. 2023 rows are training only.

**X1 rung rank** (`res_x1_prop_rung_rank.json`):

```
jq -s -c 'def zc: ...game-clustered z on e = y - lm...; map(select(.s=="nba" or .s=="nhl") | (.l|split(":")[0]|split("-")) as $P | select(($P|length)==4) | . + {pl:$P[2], k:($P[3]|tonumber)}) | map(select(.lm >= 0.85 and .lw < 0.0501 and .y != null)) | group_by([.g,.m,.sd,.pl]) | map(sort_by(-.lm) | to_entries | map(.value + {rk:(if .key==0 then "r1" elif .key==1 then "r2" else "r3+" end)})) | flatten | ...cells by [s,sd,rk] and [s,m,sd,rk]'
```

X1b ranks every ladder whose safest quote is in band (L mid ≥ 0.85) and compares r1 with the next rung at any mid ≥ 0.5 (width ≤ 5c), reporting the mean mid drop. X1c groups NBA/NHL prop legs with L mid ≥ 0.80 by mid band (80–90, 90–96, 96+) and by width (≤ 1c, 2–3c, 4–5c).

**X2 walk-forward** (`x2_events.jsonl`). Per sport, games are sorted by date. For each date D, training is every earlier row of that sport (minimum: NBA 100 games, NCAAB 300, NCAAF 100; NFL tests from 2024-08-01 and MLB from 2024-01-01 with all earlier rows as training).
- Team residual `r = score − imp`, `imp_home = (T + mh)/2`, `imp_away = (T − mh)/2`; `σt` = RMS of training `r`.
- Favourite-margin residual `rm = fav margin − |mh|`; `σm` = RMS of training `rm`.
- Team floor (YES "team scores S+"): `S = ceil(imp − kσt)`, dropped if S ≤ 0. `x = S − 0.5 − imp`. `N = 1 − Φ(x/σt)`. `E = (#{r > x} + 0.5)/(n + 1)` via `bsearch(x + 1e-7)` on the sorted training residuals (tie-safe).
- Team ceiling (NO "team scores U+1"): `U = floor(imp + kσt)`, `x = U + 0.5 − imp`, `N = Φ(x/σt)`, `E = (#{r < x} + 0.5)/(n + 1)` via `bsearch(x − 1e-7)`.
- Margin floor: `L = ceil(|mh| − kσm)`; hit iff fav margin ≥ L. If L ≤ 0 the Kalshi form is NO "underdog wins by 1 − L" (placeable); if L > 0 it is YES "favourite wins by L" (not placeable).
- Margin ceiling: `U = floor(|mh| + kσm)`; hit iff fav margin ≤ U. The Kalshi form is NO "favourite wins by U + 1" (placeable).

The full single-command program is in the command log; its core is

```
group_by(.sp)[] | PRM[.[0].sp] as $P | sort_by(.d) | group_by(.d) as $D | reduce range(0; $D|length) as $i ({RT:[], RM:[], ng:0, out:[]}; $D[$i] as $day | (if ($day[0].d >= $P[0] and .ng >= $P[1]) then ((.RT|sort) as $rt | (.RM|sort) as $rm | ... | .out += [ events for every game of $day and k in (1,1.25,1.5,2) ]) else . end) | .RT += ($day|map(tr)|add) | .RM += ($day|map(fmr)) | .ng += ($day|length)) | .out[]
```

**X2 scoring.** `dz(f)`: mean of f and a date-clustered z. Cells by [sport, market, side], by chronological half (median date per sport), by favourite or underdog, by k and by favourite size (`BIG`: NBA ≥ 9.5, NCAAB ≥ 14.5, NCAAF ≥ 14, NFL ≥ 7, MLB expected margin ≥ 1.0 run). ΔBrier is reported as `dB_E_N = mean(bs(E) − bs(N))` with a date-clustered z.

**X2b NFL shape transfer.** The NFL team and margin residuals from games before 2024-08-01 (6,706 games) are standardized by their RMS (9.45 and 13.26). For every non-NFL event, `X` = the share of NFL standardized residuals beyond `x/σ` of the target sport (σ = that sport's walk-forward σ). Scored as in X2.

**X2-NHL.** Days are processed in order. Each team's as-of rate is `λ = ((GF_A + 10L)/(gp_A + 10)) · ((GA_O + 10L)/(gp_O + 10)) / L · h`. Here L is the season-to-date league mean team goals (the prior season's until 100 rows exist), and h is the running home or away factor. `P` = Poisson; `E` = the empirical share in the same λ bucket (0.25 wide) over all earlier rows. Floors are t ∈ {1, 2, 3} goals and ceilings are "fewer than t" for t ∈ {4, 5, 6}. Tests run from 2024-10-01.

**X3 coupling.** X2 events are grouped by (game, k). For each pair: hit rates, joint miss against the product of misses, joint hit against the product of hits, φ, and `ticket_cost_pp = (pA·pB − joint hit)·100`. ML YES on the favourite is the realised win indicator, because no ML price is on disk.
