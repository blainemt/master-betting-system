# CLA-719 scripts: leg-selection rules, follow-through on CLA-691 (pass 2)

This folder backs `../cla-719_leg_selection_rules_follow_through_on_report_cla_691_walk_fo.md`. Research only. It was run on December 28, 2026, from 08:12 PT, as a Claude Architect run.

- No SQLite, parquet, `-wal` or `-shm` file was opened. No network was used, no orders or RFQs were sent, and no production file was edited.
- Every graded row is on a game dated before 2026-12-27.
- One Dec 28 file was read: `data/prewarm_pool/latest_pool.json`, generated 08:10 PT. It holds **quotes only**. No outcome for any game on or after Dec 27 was opened.
- `cla719_leg_rules_shadow.py` is a desk-checked prototype. It was **not executed**, because `python3 script.py` is refused in this runner.

All passes are inline jq, run from absolute paths (`R` = `/workspace/master-betting/research/claude_architect/reports`).

## Inputs reused

| File | From | Used for |
|---|---|---|
| `R/CLA-635_scripts/st635.jsonl` | CLA-635 | Kalshi NCAAB total and spread legs, with First / H / Last side mids, widths and outcomes `y` (forward tracker, Dec 3–23) |
| `R/CLA-044_scripts/analysis_2027.jsonl` | CLA-044 | ESPN DraftKings close (`ou`, `sp_fav`, `fav`), final scores per NCAAB game |
| `R/CLA-691_scripts/nflg.jsonl` | CLA-691 | nflverse finals and closes, 1999 to Dec 26, 2026 |
| `R/CLA-691_scripts/t4_nfl_events.jsonl` | CLA-691 | 16,000 walk-forward NFL total and spread events with N/E |
| `R/CLA-084_scripts/g_hist.jsonl`, `g_2026.jsonl` | CLA-084 | Exact NHL finals, 2023-24 to Dec 26, 2026 |
| `data/prewarm_pool/latest_pool.json` | prewarm pool, 08:10 PT Dec 28 | Shadow verdicts (quotes only) |

## Outputs

| File | What |
|---|---|
| `t6_ncaab_team_legs.jsonl` | 13,507 NCAAB Kalshi legs (7,246 totals and 6,261 spreads) joined to the DK close and final. Fields: `ta` (h/a/t), `tfav`, `spf` (favourite spread), `mt` (team margin or game total), `ok` (rung parse reproduces `y`: 7,246 of 7,246 totals and 6,186 of 6,261 spreads) |
| `res_t6_spread_cells.jsonl` | T6: spread booster band (L mid ≥ 0.85, L width ≤ 5c) by leg type × favourite size |
| `res_t7_samegame_coupling.jsonl` | T7: same-game total × spread residual coupling on real Kalshi mids |
| `res_t8_rung_rank.jsonl` | T8: hit − mid by rung rank inside each (game, market, side, team) ladder |
| `t9_nfl_team_total_events.jsonl`, `res_t9_cells.jsonl` | T9: walk-forward NFL implied team-total floors and ceilings (12,800 events, 800 games, 2024–26) |
| `res_t10_nfl_samegame_coupling.jsonl`, `res_t10b_nfl_coupling_ml.jsonl` | T10: NFL same-game coupling (team, total, spread, favourite ML) |
| `shadow_cla719_pool_20261228_0810.jsonl` | `cla719.legrules.v1` shadow verdicts for all 235 legs in the Dec 28 08:10 pool |
| `cla719_leg_rules_shadow.py` | Python port of the rules (unexecuted) |

## Programs (bodies as run)

**T6 join** (`t6_ncaab_team_legs.jsonl`):

```
cat R/CLA-044_scripts/analysis_2027.jsonl R/CLA-635_scripts/st635.jsonl | jq -c -n 'reduce inputs as $r ({G:{},o:[]}; if ($r|has("dayn")) then .G[$r.id] = {sh:$r.sh, sa:$r.sa, fav:$r.fav, spf:$r.sp_fav, tc:$r.ou, tot:$r.tot} elif ($r.s == "ncaab" and ($r.m == "spread" or $r.m == "total")) then .o += [$r] else . end) | .G as $G | .o[] | . as $x | ($G[$x.g] // null) as $b | select($b != null and $b.spf != null and $b.sh != null) | ($x.l|split(":")[0]|split("-")) as $P | ($P[1][7:]) as $ev | (if $x.m == "spread" then ($P[2]|sub("[0-9]+$";"")) else "" end) as $tm | ($P[2]|capture("(?<n>[0-9]+)$").n|tonumber) as $k | (if $x.m == "total" then "t" elif ($ev|startswith($tm)) then "a" elif ($ev|endswith($tm)) then "h" else "?" end) as $ta | select($ta != "?") | (if $ta == "h" then $b.sh - $b.sa elif $ta == "a" then $b.sa - $b.sh else $b.tot end) as $mt | {l:$x.l, m:$x.m, g:$x.g, d:$x.d, tip:$x.tip, sd:$x.sd, y:$x.y, lm:$x.lm, lw:$x.lw, hm:$x.hm, hw:$x.hw, lmin:$x.lmin, k:$k, ta:$ta, tfav:($ta == $b.fav), spf:$b.spf, mt:$mt, tc:$b.tc, ok:((if $x.sd == "yes" then ($mt >= $k) else ($mt < $k) end) == ($x.y == 1))}' > R/CLA-719_scripts/t6_ncaab_team_legs.jsonl
```

Kalshi spread rung `TEAMk` means "TEAM wins by k or more" (more than k − 0.5). The event code is away then home. Leg types:
- `fav_floor`: YES on the favourite by k. The placer does not support YES spread legs.
- `dog_cover_no`: NO on the favourite by k, which loses only to a big favourite blowout.
- `fav_not_blown`: NO on the underdog by k.

**T6 cells:** game-clustered z on `y − lm`, plus an exact binomial tail, grouped by `[ft, sb]`, `ft` and all. See the command log; the program shape is the same as T8 below, with `bt()` added:

```
def bt($n; $h; $p): if $h >= ($n*$p) then ([range($h; $n+1) as $x | ((($n+1)|lgamma) - (($x+1)|lgamma) - (($n-$x+1)|lgamma) + $x*($p|log) + ($n-$x)*((1-$p)|log))|exp]|add) else ([range(0; $h+1) as $x | ( same )|exp]|add) end
```

**T6 split:** the same band, restricted to `spf ≥ 15`, grouped by date half (before or after Dec 13) and by L-mid band.

**T7 coupling:** inside each game, all (total leg, spread leg) pairs in the band. `rho = mean(e1·e2)/sqrt(mean(e1²)·mean(e2²))` with `e = y − lm`. `z_cov` is game-clustered.

**T8 rung rank:**

```
jq -s -c '... map(select(.ok and .lm >= 0.85 and .lw < 0.0501)) | map(. + {fam:(.m + "|" + .sd + "|" + .ta)}) | group_by([.g,.fam]) | map(sort_by(-.lm) | to_entries | map(.value + {rk:(if .key == 0 then "r1_safest" elif .key == 1 then "r2" else "r3plus" end)})) | flatten | (group_by([.m,.rk]) + group_by(.rk)) | map({... hit, mid, gap_pp, z:zc($R; .y - .lm), brier})'
```

For spreads, `ta` (h or a) is the team on the ticker, so each team's ladder is ranked separately.

**T9 NFL implied team totals:**
- The home implied total is `(tc + sc)/2` and the away implied total is `(tc − sc)/2`. `sc` is the home expected margin.
- The residual is `r = score − implied`.
- Folds are (season, week). Each fold trains on **all team rows before the week's first game**, from 1999 on.
- `σ` is the RMS of the training residuals, 9.41–9.44.
- k ∈ {1, 1.25, 1.5, 2}.
- YES floor at `ceil(imp − kσ) − 0.5`: `N = Φ(t/σ)`, `E = (n − #{r ≤ −t} + 0.5)/(n + 1)`.
- NO ceiling at `floor(imp + kσ) + 0.5`: `E = (#{r < t} + 0.5)/(n + 1)`.
- `EB` is the same count restricted to training rows of favourites of 7 or more.

The full body is in the command log of this run. Its structure is the CLA-691 T4 build with team rows in place of game rows.

**T10 coupling:**
- Events are keyed by `g|k`.
- `rho` is the correlation of `y − E` residuals.
- `phi` (T10b) is the correlation of hit indicators.
- `ML_fav` is the realised favourite win indicator, because no ML price is on disk.

**NHL triple (section 3.6):** from the exact finals, each game gives two team rows (A, O). The legs are `A < 6`, `A − O < 3` and `O ≥ 2`. Unconditional frequencies, pairwise phi, and the triple joint against the product.

**Shadow pool pass:**
- `mid = (side_ask + side_bid)/2` and `width = spread`.
- Negative pairs, on the same team in the same game: (spread NO on X) with (team-total YES on X, or ML YES on X).
- `neg_cost_max = max (1 − mid_a)(1 − mid_b)` over negative partners. This is an upper bound on the hit loss against independence, and exact when the two misses are mutually exclusive.
- Aligned stacks: (team-total NO on X) with (spread NO on X).
- Decision order: REQUOTE (width > 5c), VETO_PROT_LT96, VETO_NEG_PAIR (cost ≥ 0.003), INFO_BELOW_BAND (mid < 0.85), PASS_NEG_PAIR_CHEAP, PASS_STACK_UNIT, PASS.
