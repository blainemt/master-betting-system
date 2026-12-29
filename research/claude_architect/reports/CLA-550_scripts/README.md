# CLA-550 scripts: cross-sport transfer of the all-sport booster engine blueprint

Research only. Nothing here places a bet, sends an RFQ, opens a database or touches production
code. No result for a game dated 2026-12-27 or later is read: every input below ends at game
date 2026-12-26 or earlier, and `a2` / `a3` also filter `d < "2026-12-27"`.

`python3` is refused in the Claude Architect runner, so every number came from inline `jq`
(December 28, 2026, 01:52–02:10 PT). The Python prototype in the report (section 8) has never
been executed.

## Inputs (all reused, read-only)

| File | What it is |
|---|---|
| `../CLA-295_scripts/wf_plc.jsonl` | 7,272 placed unique Kalshi legs (Nov 8 – Dec 26), sport `sp`, class `cls`, side `sd`, ask `a`, outcome `y`, game key `gk` |
| `../CLA-086_scripts/nfl_feat.jsonl` | NFL games 1999–2026 (REG season 2010+ used: 4,403) with closing total `tl` |
| `../CLA-086_scripts/mlb_feat.jsonl` | MLB games 2023 – Aug 2025 (6,352) with closing total `tl` and final `tot` |
| `../CLA-085_scripts/nba_feat.jsonl` | NBA 2026-27 games (344, to Dec 25) with close `ou` and `total` |
| `../CLA-044_scripts/analysis_2027.jsonl` | NCAAB 2026-27 (2,233 lined games) with DraftKings close `ou` and `tot` |
| `../CLA-062_scripts/gx.jsonl` | NCAAF 2026 (311 games, Oct 27 – Dec 26) with close total `t` and points `tp` |
| `../CLA-084_scripts/g_hist.jsonl`, `g_2026.jsonl` | NHL 2023-24 to 2026-27 finals (4,535 games); no closing total in these files |
| `../CLA-269_scripts/shadow_dabble16_replay.jsonl` | CLA-269 Dabble 16-leg selector replay (graded legs, structural-under flag `su`) |

## Outputs

| File | Rows | Program |
|---|---|---|
| `a1_sport_component_cells.jsonl` | 64 | P1: sport × blueprint component × band (82–97c, 90–97c) calibration against ask, game-clustered SE |
| `a2_wf_transfer_legs.jsonl` | 5,552 | P2: per leg, walk-forward offsets from own sport (`p_own`), other sports (`p_oth`), pooled (`p_pool`); shrinkage 50 legs |
| `a2_wf_transfer_scores.jsonl` | 29 | P2b: Brier(offset) − Brier(ask), game-clustered z |
| `a3_games_unified.jsonl` | 18,178 | P3: one row per game `{sp, d, L (close total), T (final), r = T − L}` |
| `a3_sigma_rungs.jsonl` | 6 | P3b: walk-forward σ-standardised rungs (k = 1.5, 2, 2.5) per sport, both sides, chronological halves |
| `a4_efficiency_cells.jsonl` | 15 | P4: payout per unit of miss risk, `ln(1/ask) / (1 − hit)` |
| `a5_total_no_halves.jsonl` | 5 | P5: tail-total NO misses vs expected at ask, by sport, chronological halves, by series |

## Programs (one line each; paste between single quotes)

Component classifier used by P1, P2 and P5:

```
def comp: (.t|split("-")[0]) as $s | if .cls=="prot_floor_yes" then "B4_prot_yes" elif .cls=="prop_no_ceiling" then "B3_prop_no" elif .cls=="std_prop_yes" then "B5_unprot_yes" elif ($s|test("TOTAL")) then (if .sd=="no" then "B1_total_no" else "B1y_total_yes" end) elif ($s|test("SPREAD")) then (if .sd=="no" then "B2_spread_no" else "B2y_spread_yes" end) else "B0_ml_"+.sd end;
```

P1 cell summary (append to the classifier; run with `jq -s -c`):

```
def r3: .*1000|round/1000; def cell: length as $n | (map(.y-.a)|add/$n) as $m | (group_by(.gk)|map((map(.y-.a-$m)|add)|.*.)|add|sqrt/$n) as $se | {n:$n,G:(map(.gk)|unique|length),D:(map(.d)|unique|length),hit:(map(.y)|add/$n|r3),ask:(map(.a)|add/$n|r3),gap_pp:($m*1000|round/10),se_pp:($se*1000|round/10),z:(if $se>0 then ($m/$se*100|round/100) else null end),brier:(map((.y-.a)*(.y-.a))|add/$n*10000|round/10000)}; map(select(.kind=="leg")) | map(. + {bc:comp}) | [ (map(select(.a>=0.82 and .a<=0.97)) | group_by([.sp,.bc]) | map({band:"82-97",sp:.[0].sp,bc:.[0].bc} + cell)), (map(select(.a>=0.90 and .a<=0.97)) | group_by([.sp,.bc]) | map({band:"90-97",sp:.[0].sp,bc:.[0].bc} + cell)) ] | flatten | .[]
```

P2 walk-forward transfer (state is updated only after a whole date is scored, so no same-day leakage):

```
def cl: if .<0.01 then 0.01 elif .>0.995 then 0.995 else . end; map(select(.kind=="leg" and .a>=0.82 and .a<=0.97)) | map(. + {bc:comp, k:(.sp+"|"+comp)}) | group_by(.d) | reduce .[] as $day ({st:{},al:{},out:[]}; . as $S | .out += ($day | map(. as $l | ($S.st[$l.k] // {n:0,s:0}) as $o | ($S.al[$l.bc] // {n:0,s:0}) as $p | {n:($p.n-$o.n), s:($p.s-$o.s)} as $x | {d:$l.d,sp:$l.sp,bc:$l.bc,gk:$l.gk,a:$l.a,y:$l.y,no:$o.n,nx:$x.n,p_own:($l.a + $o.s/($o.n+50)|cl),p_oth:($l.a + $x.s/($x.n+50)|cl),p_pool:($l.a + $p.s/($p.n+50)|cl)})) | reduce $day[] as $l (.; .st[$l.k] = {n:((.st[$l.k].n // 0)+1), s:((.st[$l.k].s // 0)+($l.y-$l.a))} | .al[$l.bc] = {n:((.al[$l.bc].n // 0)+1), s:((.al[$l.bc].s // 0)+($l.y-$l.a))})) | .out[]
```

P2b scoring (`jq -s -c` on `a2_wf_transfer_legs.jsonl`): Brier(p_x) − Brier(ask) per leg, mean, game-clustered SE; the `oth` arm is scored only where the other-sport pool has 30+ earlier legs. Full program in the report appendix.

P3b σ rungs: per sport, games grouped by date; σ is the SD of `r` over strictly earlier dates (burn-in 200 games, 80 for NBA and NCAAF). NHL has no closing total in the files, so `r = T − (expanding mean of T)`. NO Over hits when `r < kσ`; YES Over floor hits when `r > −kσ`.

## Golden values

- P1: NHL `B1_total_no` 82–97c n 43, hit 0.953, ask 0.883, gap +7.0 pp (SE 3.3). NBA `B4_prot_yes` n 587, gap −4.8 pp (SE 1.6).
- P2b: NBA `B1_total_no` other-sport arm ΔBrier −0.00196 (z −3.01, 67 scored legs).
- P3b: MLB k = 2 NO Over 0.958; NBA 0.981; NCAAB 0.974; NCAAF 0.987; NFL 0.966; NHL 0.952.
- P5: tail-total NO outside NCAAB 9 misses against 17.4 expected (144 legs); second halves 2 against 8.6.

## Traps met

- jq has no `exp/1` as a function call with an argument; write `((0 - $l)|exp)`.
- A chronological half split of a one-row group divides an empty slice; guard `add // 0`.
- Cells where every leg hit have a game-clustered SE of zero and print absurd z values (for example NCAAF total YES z 29). Ignore z in any cell with no misses.
