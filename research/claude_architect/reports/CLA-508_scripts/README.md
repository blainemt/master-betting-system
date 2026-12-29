# CLA-508 scripts (cross-sport transfer: receiver drops, contested targets and route role)

Every number in the report came from inline one-line `jq`, run on 2026-12-28 between 00:09 and 00:17 PT. The working directory was `research/claude_architect/reports`; the redirects use absolute paths. `python3` is refused in this runner, so `cla508_rolecv_shadow.py` is **unexecuted**. Run `python3 cla508_rolecv_shadow.py --selftest` first, then check that a full run writes 9,567 NBA rows.

No database was opened. Every input is a sibling extract:
- `CLA-501_scripts/nba_box501.jsonl`
- `CLA-504_scripts/nba_legs_rank504.jsonl`
- `CLA-068_scripts/games.jsonl`
- `CLA-340_scripts/legs340.jsonl`
- `CLA-500_scripts/cfb_rg.jsonl`
- `CLA-137_scripts/rp.jsonl`
- `CLA-061_scripts/feat.jsonl`

No row dated 2026-12-27 or later was used.

## Files

| File | Rows | What |
|---|---|---|
| `nba_feat508.jsonl` | 2,791 | NBA as-of features per player-game. Needs 11+ prior games. L8 window: `luck`, `tmluck`, `mcv`, `m8`, `tsa8`, `eff8`, `effS`, `tm8`, `tmS`, `ast8`. Outcome only in `y`. |
| `nba_legs508.jsonl` | 9,567 | Priced Kalshi NBA legs (Dec 3–25) with features `x` and box outcome `yb` |
| `nhl_feat508.jsonl` | 12,045 | NHL as-of features per skater-game. Regular season, 13+ prior games, L10 window: `s10`, `pt10`, `a10`, `fluck`, `bsh`, `tsh10`, `tshS`, `tmluck` |
| `nhl_legs508.jsonl` | 2,069 | Priced `KXNHLPTS` legs (Dec 3–21; 2,015 NO) with features |
| `res_nba_cells.jsonl` | 144 | Tercile cells: feature × market × side × tercile × band (all / cp ≥ 0.80). Each cell holds `[n, gap_pp, se_pp]` for all legs, window A (< Dec 14) and window B. |
| `res_nba_wf.jsonl` | 24 | Walk-forward logistic offset on the price: b fitted on A, Brier gain on B (`gainB_x1e4` is actually the raw per-leg gain, rounded to 4 dp), game-clustered t |
| `res_nba_panel.jsonl` | 24 | Calibration by market × side × band |
| `res_nhl_cells.jsonl`, `res_nhl_wf.jsonl` | 24, 4 | The same for NHL (window A < Dec 13) |
| `cla508_rolecv_shadow.py` | – | Unexecuted prototype, schema `cla508.rolecv.v1` |

## Programs (as run)

The full one-line programs are not copied into this README. Rebuild them from the definitions in report §2.2 and the key elements below. The Python port follows the same steps and is checked against the golden values below.

1. **NBA features.** Slurp the box rows. Per game, build the team TSA map from `t` and the team points map from player rows with minutes > 0. Emit player rows `{ts, g, t, n, min, pts, ast, tsa, tmp, tmt}`. Then `group_by([.t, .n])`, `sort_by(.ts)`, and for `i ≥ 11` take `L = a[i-8:i]` and `E = a[0:i-8]`. Shrinks: `effS` with 1.13 and k = 150; `tmS` with 1.13 and k = 600.
2. **NBA join.** `cat nba_feat508.jsonl nba_legs_rank504.jsonl | jq -n -c 'foreach inputs as $x ({}; if ($x|has("tk")) then . else .[$x.g + "|" + $x.n] = $x end; if ($x|has("tk")) and ($x.nm != null) then (.[$x.g + "|" + $x.nm]) as $f | select($f != null) | $x + {x: ($f|del(.y)), yb: $f.y} else empty end)'`
3. **NHL features.** Keep regular-season games (`((.id/10000)|floor) % 100 == 2`). Team goals and SOG come from the player rows, so shootout goals are excluded. `group_by(.p)`, and for `i ≥ 13` take L10 and E. Shrinks: `shS` with 0.10 and k = 60; `tshS` with 0.10 and k = 400.
4. **NHL join.** The same `foreach` as step 2, keyed by `gid|p`.
5. **Cells.** `def cl` sums `hit − cp` per game (`.g`, or `.gid` for NHL). Mean m = Σs/N; SE = sqrt(Σ(s_g − m·n_g)²)/N. Tercile cuts are the 1/3 and 2/3 order statistics of the feature over window-A legs.
6. **Walk-forward.** Offset o = log-odds of cp clipped to [0.01, 0.99], and z is standardised on A. 30 Newton steps fit b on A. On B, the per-game sum of (cp Brier − adjusted Brier) gives a paired t.
7. **Reliability.** Split into odd and even game indices per player and correlate the half-rates. Minimums: NBA 8 games and 60 TSA per half; NHL 12 games and 25 SOG; NCAAF 12 targets; NFL 2025 WR/TE 20 targets.
8. **NCAAB.** `lk = (F.p3 + D.p3 + F.dp3 + D.dp3)/4 − L.p3`, with `F.g ≥ 5`, `D.g ≥ 5`, no OT and `day < 2026-12-27`. Cuts come from November; residual `tres` = final − close.
9. **NBA 90c+ follow-up.** Pool YES legs with cp ≥ 0.90 over markets, using frozen `tmluck` cuts (−0.006, 0.034), then split by window and by market.

## Golden values (for checking the Python port)

- NBA tercile cuts (window A legs): `luck` −0.193 / 0.991, `tmluck` −0.006 / 0.034, `mcv` 0.132 / 0.196.
- NHL cuts: `tmluck` −0.001 / 0.019, `fluck` −0.035 / 0.108, `bsh` 0.192 / 0.273, `s10` 1.7 / 2.3.
- Split-half r:
  - NBA (197 players): minutes 0.925, TSA/min 0.907, points per TSA 0.406, ast/min 0.858, teammate points per TSA 0.220.
  - NHL (226 skaters): SOG/game 0.703, shooting % 0.319, blocked share 0.660, assists/game 0.571, teammate shooting % 0.149, points/game 0.667.
  - NCAAF (143 receivers): targets/game 0.425, catch rate 0.308, defended share 0.051.
  - NFL 2025 (119 WR/TE): targets/game 0.777, catch rate 0.486, aDOT 0.783.
- NBA YES cp ≥ 0.90 by `tmluck` tercile `[n, hit %, gap pp, se pp]`: T1 [224, 96.4, 3.7, 1.2], T2 [208, 93.8, 1.0, 1.6], T3 [186, 88.7, −4.1, 2.6].
