# CLA-564 scripts: cross-sport transfer of "D. Picks-site features"

Research only. No database was opened, no production file was edited, no order or RFQ was sent, nothing was committed. Every input ends at game date 2026-12-26 or earlier (NFL game rows stop at 2026-12-23 to stay clear of the week-16 Dec 24–28 holdout trap). `python3` needed approval in this runner, so every number came from inline `jq` (Dec 28, 2026, 02:24–02:37 PT).

`P` below is `/workspace/master-betting/research/claude_architect/reports`.

## Inputs (read-only, all sibling extracts)

| File | Used for |
|---|---|
| `P/CLA-085_scripts/nba_feat.jsonl` | NBA 2026-27 games with close `ou`, final `total` (344) |
| `P/CLA-044_scripts/analysis_2027.jsonl` | NCAAB 2026-27 lined games, DraftKings close `ou`, `tot` (2,233) |
| `P/CLA-086_scripts/nfl_feat.jsonl` | NFL REG games 2010–2026 with close `tl` (4,399 to Dec 23) and the game-id → date map |
| `P/CLA-062_scripts/gx.jsonl` | NCAAF 2026 games with close `t`, points `tp` (311) |
| `P/CLA-086_scripts/mlb_feat.jsonl` + `P/CLA-063_scripts/games_pp.jsonl` | MLB 2023–Aug 2025 close `tl`, final `tot`, team ids by `pk` (6,352) |
| `P/CLA-084_scripts/g_hist.jsonl`, `g_2026.jsonl` | NHL finals 2023-24 to 2026-27 (4,535; no closing total) |
| `P/CLA-264_scripts/panel_cls.jsonl` + `P/CLA-068_scripts/feat.jsonl` | NHL tracked KXNHLPTS legs (mid, ask, bid, model) + skater-game points |
| `P/CLA-295_scripts/wf_plc.jsonl` + `P/CLA-081_scripts/feat.jsonl` | NFL placed prop legs (ask, outcome) + RB/WR/TE player-games 2020–2026 |
| `P/CLA-525_scripts/mlb_sp_games.jsonl` | MLB starter games 2023–2025 (K, PA) |
| `P/CLA-088_scripts/legs_u.jsonl` | Graded Dabble legs (builder probability `pf`) |

## Outputs

| File | Rows | What |
|---|---:|---|
| `g_<sport>.jsonl` | 344 / 2,233 / 4,399 / 311 / 6,352 / 4,535 | Unified game rows `{sp,d,h,a,L,T}` |
| `lights_total_6sp.jsonl` | 64,948 | Per game × k ∈ {1.5, 2} × side (O = NO Over, U = NO Under): outcome `y`, walk-forward base rate `b`, site-style light `la` (share of the two teams' last 10 games whose total would have won the leg), residual light `lr` (same on total − close), pool size `np`, line `L`, σ `sg` |
| `l_<sport>.jsonl` | | First pass of the same (no `L`); superseded by `lights_total_6sp.jsonl` |
| `t1_total_light_cells.jsonl` | 20 | Colour cells (G = 100%, Y = 85–99%, R < 85%) by sport × k × side, gap vs `b`, date-clustered SE |
| `t2_total_light_wf.jsonl` | 20 | Walk-forward linear test: M0 = base + intercept + line level; M1 adds `la − b`; M2 adds `lr − b`; Brier differences with date-clustered z |
| `nhl_pts_lights.jsonl` | 2,136 | NHL points legs with L5/L10/L20 hits at rung and side |
| `nfl_prop_lights.jsonl` | 467 | NFL placed rec/rec-yds/rush-yds legs with lights (424 matched to a player) |
| `mlb_k_lights.jsonl` | 30,514 | MLB starter K rungs 3–9, both sides, baseline Poisson p in 0.80–0.97, lights |
| `props_xs.jsonl` | 32,228 | Unified prop rows (NHL tight-quote, NFL, MLB; n ≥ 10 prior games), colour by the CLA-193 rule |
| `t3_prop_light_cells.jsonl` | 5 | Raw-light calibration, colour cells at anchor ≥ 0.80 / 0.90, halves |
| `t4_prop_light_wf.jsonl` | 4 | Walk-forward linear test (anchor ≥ 0.80): M0 = anchor + intercept + slope; add L20 rate, green, red |
| `dabble_nhl_lights.jsonl` | 245 | NHL Dabble SOG and points legs with L5/L10 at the Dabble line |
| `stage_xsport_card.jq` | | Shadow card stage (schema `cla564.xsport_card.v1`); body pasted inline to run |
| `shadow_xsport_card_demo.jsonl` | 282 | Stage run on NHL Dec 21 tracked rows and NFL Dec 21–26 placed rows, with `result` appended |

## Key programs (one line each in the shell; shown wrapped here)

Tail-total light builder: see the report appendix A; it is the long `jq -s -c 'def sig($s): …'` program run on `cat g_*.jsonl`. State is updated only after a whole date is scored, so no same-day leakage. σ is the SD of `T − L` over strictly earlier games (burn-in 200 games, 80 for NBA and NCAAF). NHL has no close, so `L` is the expanding mean of `T`. Each team keeps its last 10 games `{T, r}`; a game is scored when both teams have 5+ (NCAAF 3+).

Walk-forward test (both T2 and T4): a ridge-stabilised (λ = 5 or 2 on non-intercept terms) linear model of `y − anchor`, refit from running sums before each date, Gauss-Jordan solve. Helper:

```
def gj: (.A|length) as $n | reduce range(0;$n) as $i (.; (.A[$i][$i]) as $p | .A[$i] |= map(. / $p) | .v[$i] /= $p | . as $T | reduce range(0;$n) as $j (.; if $j == $i then . else ($T.A[$j][$i]) as $f | .A[$j] = [range(0;$n) as $c | .A[$j][$c] - $f * $T.A[$i][$c]] | .v[$j] = .v[$j] - $f * $T.v[$i] end)) | .v;
```

Check: `{"A":[[4,1,0],[1,3,0],[0,0,2]],"v":[1,2,3]} | gj` = `[0.0909, 0.6364, 1.5]`.

## Golden values

- `t1`: NCAAB k 1.5 O, site-style green n 255, hit 96.5, base 93.2, gap +3.3 (SE 1.1). NHL k 1.5 O green n 993, +1.4 (SE 0.7).
- `t2`: NCAAB k 2 U, site-style light vs M0 ΔBrier z −1.75 (best of 20); MLB k 1.5 O z +2.15 (worse).
- `t3`: NHL NO at mid ≥ 0.90: red n 91, hit 97.8, mid 92.0; green n 165, hit 88.5, mid 92.1.
- `t4`: MLB YES L20 vs M0 z −3.5 (fitted weight 0.29); NHL NO red vs M0 z +0.88.
- Dabble NHL: green n 53, raw 84.2, hit 50.9, builder 66.7.
- Demo shadow: 282 rows, 21 `qualifies_90` (20 hit), 12 NHL inversion warnings, 20 rows `offer_allowed` false (NFL standard-contract YES).

## Traps met

- `CLA-068_scripts/feat.jsonl` keys the player id as `p`, not `pid`; a `has("pid")` dispatch silently matched nothing.
- A walk-forward group with no scored rows makes `add/$n` divide null by zero; filter empty groups first.
- NHL tail-total "base" is not a market price (no close on disk), so NHL total-light cells measure team scoring level, not edge over a line.
