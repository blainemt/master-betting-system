# CLA-630 scripts: MLB-02 chase x live/sharp steam

Run 2026-12-28, 05:47 to about 06:25 PT, Claude Architect worker 8. Tools: `od` + `jq` only (the runner refuses `python3 script.py`, DuckDB and `jq -f`). Report: `../cla-630_live_and_sharp_market_integration_pitch_type_chase_vs_oppone.md`.

## Files

| File | Rows | What |
|---|---|---|
| `kp.jsonl` | 28,034 | 2026 Kalshi strikeout rung quotes decoded from `../CLA-166_scripts/kalshi_k_legs_2026_c.parquet`: date, gp, pid, rung `r`, result `y`, final pre-game bid/ask `b`/`a`, `mina`/`minb` (lowest pre-game ask/bid), `a60` (ask 60 min pre-tip), `a6h`/`b6h` (ask/bid 6 h pre-tip), `nc` (pre-game candle count), chase twin `ch`/`fp`/`fo`, `m` final mid, `m6` 6 h mid |
| `k_ts_2026.jsonl` | 28,034 | parquet columns 13 `tip_ts` and 14 `quote_ts` (epoch seconds, stored as doubles) |
| `kp2.jsonl` | 28,034 | `kp` + `tip` + `age` (minutes from last quote to first pitch). **Main analysis panel.** Same row order as the parquet (newest first) |
| `g630.jsonl` | 3,993 | 2024-2025 MLB games: CLA-352 `g352` row + SBR opening total `tol`, total move `dl = tl - tol`, combined-starter CSW `c2` (CLA-444) |
| `res_a_steam_calibration.json` | | Pass A |
| `res_b_starter_passthrough.json` | | Pass B |
| `res_c_tail_steam_chase.json` | | Pass C |
| `res_d_wf_steam.json` | | Pass D |
| `res_e_rules_blocks.json` | | Pass E |
| `res_f_tail_total_steam.json` | | Pass F |
| `res_g_robustness.json` | | Pass G |
| `cla630_mlb02_steam_gate.py` | | Shadow gate reference implementation (**not executed**) |

## Decode

The decode program is the CLA-256 one (`../CLA-256_scripts/README_parquet_decode.md`) with the final column list changed to
`[col(26;"s"), col(12;"i"), col(25;"i"), col(24;"i"), col(35;"i"), col(15;"d"), col(16;"d"), col(17;"d"), col(18;"d"), col(19;"d"), col(20;"d"), col(22;"d"), col(21;"i"), ...chase cols 30, 27, 28 as "d"]`.
All decoded columns passed the dictionary and page checks. Nulls: `a60` 46, `a6h`/`b6h` 870, others 0. Columns 13 and 14 are float64 epoch seconds; decoding them as strings or int64 fails the checks, as doubles they pass (range 2026-03-25 to 2026-09-27). `n_pre_candles` (21) is int64.

Merge (both files in parquet order, alignment asserted):
`jq -s -c '.[0:28034] as $a | .[28034:] as $t | range(0;28034) as $i | if ($a[$i].gp == $t[$i].gp and $a[$i].pid == $t[$i].pid and $a[$i].r == $t[$i].r) then ($a[$i] + {tip: $t[$i].tip, age: (($t[$i].tip - $t[$i].qts)/60)}) else error("misalign") end' kp.jsonl k_ts_2026.jsonl > kp2.jsonl`

## Conventions in every pass

- Our-side probability `p`: YES floor = final mid; NO ceiling = 1 - final mid. Hit `h`: `y` for floors, `1 - y` for NO ceilings.
- Steam on our side: `s = p - p_6h` (positive = the leg became more likely). Early `sE = p_60m - p_6h`, late `sL = p - p_60m`; `p_60m` is `a60` minus the final half-spread.
- Population: floors `a >= 0.90` (2,072 legs), NO ceilings `1 - b >= 0.90` (5,552 legs). "tight1" = one leg per starter-start: the tightest qualifying rung (highest floor rung, lowest ceiling rung).
- SEs are clustered by slate date (sum of within-date residuals). `ols` slopes use the same date-clustered sandwich.
- Chase terciles: cuts from starter-level `ch` over Mar-Jun 2026 only: 0.0000226 / 0.0972614.

## Pass programs (inline, `jq -s -c '<prog>' kp2.jsonl > res_x.json`)

Shared helpers used verbatim in several passes:

```
def cm(f): length as $n | if $n == 0 then {n:0} else (map(f)|add/$n) as $mu | (group_by(.date)| map(map(f - $mu)|add|.*.)|add|sqrt/$n) as $se | {n:$n, m:($mu*1000|round/10), se:($se*1000|round/10)} end;
def ols(x; y): (map(x)|add/length) as $mx | (map(y)|add/length) as $my | (map((x-$mx)|.*.)|add) as $sxx | ((map((x-$mx)*(y-$my))|add)/$sxx) as $b | (group_by(.date)|map(map((x-$mx)*((y-$my)-$b*(x-$mx)))|add|.*.)|add) as $v | {b:($b*1000|round/1000), se:(($v|sqrt)/$sxx*1000|round/1000), t:(($b/(($v|sqrt)/$sxx))*100|round/100), n:length};
```

- **A** calibration by steam bin (`s` in cents: <=-3, (-3,-1], (-1,1), [1,3), >=3, na), by late move `a - a60`, by quote age (5 / 10-15 / 30-40 / 45+ min), by candle count, by price dip (`a - mina >= 1.5c`). Residuals against the final mid, the 6 h mid and the 60 min mid.
- **B** one row per starter-start at the rung whose 6 h mid is closest to 0.50 (kept if 0.2 < m6 < 0.8; 4,253 starts): `ols(st; y - m6)` (pass-through), `ols(st; y - m)`, by half, correlations of `ch`/`fp`/`fo` with `st` and `m6`, `ols(ch; y - m)`.
- **C** `ols(s; h - p)` on all legs and tight1, by half; tight1 residual for `s >= 2.5c`, `<= -2.5c`, flat; 3 x 3 chase tercile x steam direction (+-1.5c) table.
- **D** monthly walk-forward May-Sep: train on earlier months, fit `h - p = a + b*s`, test-month Brier for mid, recalibrated mid (`p + mean residual`), steam-tilted mid (`p + a + b*s`); date-clustered SE of the Brier difference. Also early vs late window slopes.
- **E** tight1 rule replay by half: veto NO ceilings with `s <= -2.5c`, with `sE <= -2.5c`, prefer `s >= 2.5c`, no-6h-history; floors with `s >= 2.5c` and `<= -2.5c`. Slate blocks: per date sort tight1 legs by our-side ask desc, rung asc, pid asc (stated tie-break), take top k (2, 4) with and without the veto (next-by-ask replacement), count all-hit slates.
- **F** `g630.jsonl` (built by `cat CLA-121 feat.jsonl CLA-352 g352.jsonl CLA-444 g444.jsonl | jq -c -n 'reduce inputs ...'`, see report Appendix A): bust residuals `1[tot > floor(tl+6)] - pc[0]`, `1[tot > floor(tl+7)] - pc[1]` by total move (>= +0.5, <= -0.5, flat), by season, and by `c2` tercile x move.
- **G** tight1 NO ceilings: early-steam-against residual within final NO-mid bands; placebo using the starter-level mid-ladder K-projection move (from pass B) instead of the leg's own move; own-move effect inside flat K-projection starts.

The exact one-line programs are in the session transcript and reproduced in report Appendix A.
