# CLA-590 scripts and extracts

Supports `../cla-590_cross_sport_transfer_follow_through_on_report_cla_540_cross.md`. Built Dec 28, 2026 in the Claude Architect parallel runner. `python3` was refused there, so every program is one line of `jq`. Paths below are relative to `/workspace/master-betting`, and `R=research/claude_architect/reports`. No game dated Dec 27, 2026 or later was used. The nhl_box glob also matched ids 612–619 (Dec 27); a `select(.gameDate < "2026-12-27" and .id <= 2026020611)` dropped them before any output.

## Extracts

| File | Built from | Key program step |
|---|---|---|
| `nhl_feat590.jsonl` | `cat R/CLA-068_scripts/joined.jsonl R/CLA-060_scripts/sg.jsonl \| jq -c -n` | reduce inputs into production map J (key `id\|p` from joined) and game list G. Then `group_by(.id) \| map(sort_by(.date))`; for each game with `m > 0`, take prior games with `m > 0` reversed (need ≥ 8): `R = pr[0:3]`, `B = pr[3:13]`; `rR = ΣR.s/ΣR.m*60`, `rB` likewise; `tR = ΣR.m/3`, `tB = ΣB.m/|B|`; join production `sm, pm, sp, pp` by `gid\|id` |
| `nhl_box_sg590.jsonl` | `cat data/raw/nhl_box/2026020[1-5]*.json data/raw/nhl_box/20260206[0-1]*.json \| jq -c` | `select(.gameDate < "2026-12-27" and .id <= 2026020611)`; forwards and defence of both teams; `m = toi "MM:SS" → minutes`, `s = sog`, `p = points`, `dm = 1` for defence |
| `nhl_legs590.jsonl` | `cat nhl_feat590.jsonl R/CLA-511_scripts/nhl_legs511.jsonl \| jq -c -n` | key `gid\|p`; `mid = (ask+bid)/2`; `y = w`; `tz = (tR−tB)/1.773`, `rz = (rR−rB)/3.102`; `xt = ±tz` (+ YES, − NO) |
| `nhl_legs590b.jsonl` | `cat nhl_box_sg590.jsonl R/CLA-511_scripts/nhl_legs511.jsonl \| jq -c -n` | same windows from box TOI; covers Dec 26 |
| `nba_feat590.jsonl` | `jq -c -n '[inputs …]' R/CLA-067_scripts/pg.jsonl` | players with `min`; `rf = rim + fta`; windows as NHL; `rR = ΣR.rf/ΣR.min*36`; `tR`, `tB` mean minutes; `pL10` |
| `nba_legs590.jsonl` | `cat nba_feat590.jsonl R/CLA-053_scripts/nba_panel_box.jsonl \| jq -c -n` | eligibility `tR ≥ 15 and tB ≥ 15`; key `player\|dt`; `rz = (rR−rB)/2.80`, `mz = (tR−tB)/4.01` |
| `mlb_exp590.json` | `jq -s -c R/CLA-259_scripts/ev.jsonl` | `select(.pit != null and .opener == 0)`; same-season prior starts reversed (≥ 8); `R = pr[0:3]`, `B = pr[3:11]`; `cR`, `cB` mean pitches; `bR`, `bB` mean BF; keeps `pbf, ppit, pkbf, z3` |

## Shared jq definitions (pasted inline in each run)

- `ols2`: two-regressor OLS on `[x1, x2, y]` rows by centred normal equations. iid SE `sqrt(s² · s22/det)`; share = `b1/(b1+b2)`.
- `ols1`: one-regressor OLS on `[x, y]`.
- `lg(p)`: logit with p clipped to [0.01, 0.99]. `sg(p)`: logistic.
- `fit(f)`: one-parameter offset-logit Newton (30 iterations) for `y ~ logit(mid) + b·x`. Date-clustered z = `b / (sqrt(Σ_dates (Σ score)²) / Σ h)`.
- `cell(f)`: n, hit %, mean mid %, gap.
- `rotk($j)`: within each date, sort by ticker and reassign the feature from position `(i + floor(n·j/21)) mod n`, for j = 1..20 (placebo). An earlier `+7` shift is invalid, because neighbouring tickers are the same player or game.
- Walk-forward: fit b on Dec 3–12 (NHL) and score Brier on Dec 13–22. Dec 26: fit on Dec 3–22 and score Dec 26.

## Outputs

| File | Report section |
|---|---|
| `out_nhl_persist_mech.json` | §4.1, §4.2 |
| `out_nhl_legs.json` | §5.1, §5.2 (sg-based, +7 placebo superseded) |
| `out_nhl_placebo.json` | §5.1 and §5.2 placebo distributions |
| `out_nhl_tr_overlap_wf.json` | §5.1 CLA-560 `tr` comparison, §5.3 split-half |
| `out_nhl_dec26_oos.json` | §5.2 box-based cells, §5.3 Dec 26 |
| `out_nba_legs.json` | §7.1, §7.2 (the +7 placebo in it is superseded) |
| `out_nba_s540_placebo.json` | §7.2 placebo distribution |
| `out_nba_reb_min.json` | §7.1 rebounds checks |
| `out_mlb_exposure.json` | §6 |
| `out_ncaab_exposure.json` | §8 |
