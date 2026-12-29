# CLA-173 scripts and reproduction

Every number marked [M] in the CLA-173 report came from single-line `jq` programs pasted inline on 2026-12-27 PT. The runner refused `python3` and DuckDB. No database was opened and no parquet was read. Run from the repo root. `S` stands for `research/claude_architect/reports/CLA-173_scripts` and must be typed in full (with an absolute path on both sides of a `>` redirect) where shell variables are refused.

## Files

| File | Rows | What it is |
|---|---:|---|
| `wf_trk.jsonl` | 12,678 | Tracked test legs (ask 0.80–0.98, width ≤ 5¢, test dates Dec 8–25). `sp, ty, sd, d, g, a, m, c, y, bd` plus `pa_pool`, `pa_sp`, `pa_sps`, `pa_spb` (pooled, sport, shrunken sport, sport × band shift on the ask), `pm_pool`, `pm_sp` (on the mid), the shifts `dpa, dsa, dpm, dsm`, `fb` fallback flag, `ntr` sport training legs |
| `wf_trk_platt.jsonl` | 12,678 | Same legs: `pl_pool`, `pl_sp` (Platt on the mid, pooled and by sport) and the weights used |
| `wf_plc.jsonl` | 5,955 | Placed test legs (ask 0.80–0.98): `sp, fam, prot, sd, d, g, a, c, y, bd, pa_pool, pa_sp, pa_sps` |
| `wf_gate_trk.jsonl` | 8,673 | Tracked legs at ask 0.85–0.99, width ≤ 4¢, test dates from the 8th panel date. `t` tier, `ws` / `wb` decision of the rebuilt sport cell / sport-blind cell (`pass`, `block_perf`, `block_sparse`), `ps`, `pb` booleans, trailing cell stats `cs_n, cs_D, cs_hit, cs_errp` |
| `wf_gate_plc.jsonl` | 4,698 | Same for placed legs; cells trained on standard-series legs only, `*PROT` legs judged on the standard cell; `ps`, `pb`, `cs_n`, `cs_D`, `cs_hit` |
| `dec26.jsonl` | 1,265 | `research/model_continuous/round_549/legs_dec26.csv` as JSONL: `t` ticker, `sd, sp, mk, g, d, a, b, mp, c, lt` (logged_at), `tip, y` |
| `cla173_by_sport_shadow_proto.py` | | Prototype of report §9. **Not executed.** First test: `--selftest` must print `selftest ok` |

Inputs reused unchanged: `CLA-116_scripts/panel_trk.jsonl` (tracked panel, has `post` and the game id), `CLA-103_scripts/panel_plc.jsonl` (placed panel), `CLA-084/085/086_scripts` tail-leg files, `CLA-111_scripts/wf_legs.jsonl` (Dabble), `research/discovery/gb145_rfq_experiments/series_table.json`, `research/model_researcher/cos085c_downside_cal_gate_2026-12-25/empirical_oos_gate_table.json`, `research/loss_autopsy/legs_all.jsonl`.

## P0. Shared definitions

```
def r4: (.*10000|round/10000);
def lg: (. / (1 - .)) | log;  def sg: 1 / (1 + ((0 - .) | exp));
def clip: if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end;
def band: if . < 0.85 then "a80_85" elif . < 0.90 then "b85_90" elif . < 0.95 then "c90_95" else "d95_98" end;
def nshift($rows; f): ($rows|map(.y)|add) as $sy | reduce range(0;8) as $i (0; . as $d | ($rows | map((f + $d) | sg)) as $p | $d + (($sy - ($p|add)) / (($p | map(. * (1 - .)) | add) + 0.000001)));
def st(f): length as $n | (map(.y - f)|add/$n) as $r | (group_by(.d) | map(map(.y - f - $r)|add)) as $c | ($c|length) as $D | {n:$n, D:$D, hit:(map(.y)|add/$n|r4), p:(map(f)|add/$n|r4), gap:($r|r4), se:(if $D>1 then (((($D/($D-1)) * ($c|map(.*.)|add))|sqrt)/$n|r4) else null end)};
def cdiff(f; g): (group_by(.d) | map({n: length, s: (map(((f - .y)*(f - .y)) - ((g - .y)*(g - .y))) | add)})) as $c | ($c|map(.n)|add) as $N | (($c|map(.s)|add)/$N) as $m | ($c|length) as $D | {diff: $m, dse: (if $D > 1 then ((($D/($D-1)) * ($c|map((.s - $m*.n) * (.s - $m*.n))|add) | sqrt) / $N) else null end)};
```

Each program must be pasted on one line. Guard every `$D/($D-1)` with `if $D > 1`. For the Dec 26 file cluster on `.g` (one date).

## P1. Reference table from the series table (report §2)

```
jq -c 'map(select(.sport != "Non-sports")) | group_by(.sport) | map({sport: .[0].sport, d80: (map(.d80)|add), d85: (map(.d85)|add), d90: (map(.d90)|add), d95: (map(.d95)|add), dyes: (map(.dyes)|add), dno: (map(.dno)|add), dprotyes: (map(.dprotyes)|add), dprotyes90: (map(.dprotyes90)|add), a80: (map(.a80)|add), a90: (map(.a90)|add)}) | .[]' research/discovery/gb145_rfq_experiments/series_table.json
```

Class split: group on `.sport + "|" + cls` with `def cls: if (.series|test("PROT")) then "prot_floor" elif (.series|test("TOTAL|SPREAD|WINMARGIN|GAME|1H|1Q|1P|RACE|FIRSTGOAL|2H|OT")) then "game_line" else "player_prop" end;`.

## P2. Tracked walk-forward (report §5.1; writes `wf_trk.jsonl`)

```
jq -s -c '<P0 defs> (map(select(.post==0 and .a >= 0.80 and .a <= 0.98 and .m != null and ((.a - .m)*2) <= 0.0501)) | map(. + {la: (.a|clip|lg), lm: (.m|clip|lg), bd: (.a|band)})) as $R | ($R | map(.d) | unique) as $dates | 400 as $K | $dates[5:][] as $d | ($R | map(select(.d < $d))) as $tr | nshift($tr; .la) as $dpa | nshift($tr; .lm) as $dpm | ($tr | group_by(.sp) | map({key: .[0].sp, value: (. as $s | {n: length, D: (map(.d)|unique|length), da: nshift($s; .la), dm: nshift($s; .lm), ys: ((map(.y)|add)/length), xs: ((map(.a)|add)/length), cells: (group_by(.bd) | map({key: .[0].bd, value: {n: length, sy: (map(.y)|add), sx: (map(.a)|add)}}) | from_entries)})}) | from_entries) as $S | $R[] | select(.d == $d) | ($S[.sp] // null) as $s | (if $s != null and $s.n >= 300 and $s.D >= 4 then $s else null end) as $ok | (if $ok != null then $ok.da else $dpa end) as $da | (if $ok != null then $ok.dm else $dpm end) as $dm | (if $ok != null then ($ok.cells[.bd] // {n:0,sy:0,sx:0}) else null end) as $c | {sp, ty, sd, d, g, a, m, c, y, bd, pa_pool: ((.la + $dpa)|sg), pa_sp: ((.la + $da)|sg), pa_sps: ((.la + $dpa + (if $ok != null then ($ok.n/($ok.n + 2000)) * ($ok.da - $dpa) else 0 end))|sg), pa_spb: (if $ok != null then ((.la + ((($c.sy + $K*$ok.ys)/($c.n + $K))|clip|lg) - ((($c.sx + $K*$ok.xs)/($c.n + $K))|clip|lg))|sg) else ((.la + $dpa)|sg) end), pm_pool: ((.lm + $dpm)|sg), pm_sp: ((.lm + $dm)|sg), dpa: $dpa, dsa: $da, dpm: $dpm, dsm: $dm, fb: ($ok == null), ntr: ($s.n // 0)}' CLA-116_scripts/panel_trk.jsonl > S/wf_trk.jsonl
```

Placed legs (`wf_plc.jsonl`): same program on `CLA-103_scripts/panel_plc.jsonl` with the row filter `select(.a >= 0.80 and .a <= 0.98)`, the ask only, and `fam`, `prot` carried through.

Platt (`wf_trk_platt.jsonl`): replace `nshift` by CLA-103's `platt` (12 Newton steps on `{a:0,b:1}`, ridge 0.001) on `lx = logit(mid)`, pooled and per sport with the same 300-leg, 4-date fallback.

Scoring: `map(. + {P: {ask: .a, mid: .m, pa_pool, pa_sp, pa_sps, pa_spb, pm_pool, pm_sp, model: (.c // .m)}})`, then per sport, all, and `sp != "ncaab"`: `st(.P[$p])` extended with Brier, log loss and band ECE `(group_by(.bd) | map((map(.y - f)|add) | if . < 0 then (0 - .) else . end) | add / $n)`, and `cdiff(.P[$p]; .a)`, `cdiff(.P[$p]; .m)`, `cdiff(.pa_sp; .pa_pool)`.

## P3. Frozen shifts and the Dec 26 holdout (report §5.3)

Frozen shifts: `nshift` on all 17,064 band legs, pooled and by sport, ask and mid (values in the golden table).

CSV to JSONL:

```
grep -v "^ticker," research/model_continuous/round_549/legs_dec26.csv | jq -R -c 'split(",") | {nf: length, t: .[0], sd: .[1], sp: .[2], mk: .[3], g: .[6], d: .[7], a: (.[9]|tonumber?), b: (.[10]|tonumber?), mp: (.[11]|tonumber?), c: (.[12]|tonumber?), lt: .[13], tip: .[14], y: (.[18]|tonumber?), ex: .[19]}' > S/dec26.jsonl
```

Every row has 20 fields. Holdout filter: `select(.y != null and .a != null and .b != null and .a >= 0.80 and .a <= 0.98 and (.a - .b) <= 0.0501 and .lt < .tip)`, mid `(.a + .b)/2`, predictors `sg(lg(clip(x)) + shift)` with the frozen values, clusters on `.g`.

## P4. Rebuilt sport-cell gate (report §6.2 test 2; writes `wf_gate_trk.jsonl`)

```
jq -s -c 'def band: if . < 0.90 then "0.85-0.90" elif . < 0.95 then "0.90-0.95" else "0.95-0.99" end; def cell: length as $n | (map(.y)|add/$n) as $h | (map(.d)|unique|length) as $D | (group_by(.d)|map(map(.y - $h)|add)) as $c | {n: $n, D: $D, hit: $h, wlo: (($h + 3.8416/(2*$n) - 1.96*((($h*(1-$h)/$n) + 3.8416/(4*$n*$n))|sqrt))/(1 + 3.8416/$n)), clo: (if $D > 1 then ($h - 1.96*((($D/($D-1))*($c|map(.*.)|add))|sqrt)/$n) else 0 end), ask: (map(.a)|add/$n), errp: ($h - (map(.c // .a)|add/$n))}; def why($c; $t): if $c == null then "block_sparse" elif ($c.n < 30 or $c.D < 7) then "block_sparse" elif ($c.hit >= $t and $c.wlo >= ($t - 0.05) and $c.clo >= ($t - 0.05) and $c.ask >= ($t - 0.05) and $c.errp >= -0.025) then "pass" else "block_perf" end; (map(select(.post==0 and .a >= 0.85 and .a < 0.99 and .m != null and ((.a - .m)*2) <= 0.0401)) | map(. + {bd: (.a|band), t: (if .a >= 0.90 then 0.90 else 0.85 end)})) as $R | ($R|map(.d)|unique) as $dates | $dates[7:][] as $d | ($R|map(select(.d < $d))) as $tr | ($tr | group_by(.sp + "|" + .sd + "|" + .bd) | map({key: (.[0].sp + "|" + .[0].sd + "|" + .[0].bd), value: cell}) | from_entries) as $CS | ($tr | group_by(.sd + "|" + .bd) | map({key: (.[0].sd + "|" + .[0].bd), value: cell}) | from_entries) as $CB | $R[] | select(.d == $d) | ($CS[.sp + "|" + .sd + "|" + .bd]) as $cs | ($CB[.sd + "|" + .bd]) as $cb | {sp, sd, d, g, a, m, c, y, bd, t, ws: why($cs; .t), wb: why($cb; .t), cs_n: ($cs.n // 0), cs_D: ($cs.D // 0), cs_hit: ($cs.hit // null), cs_errp: ($cs.errp // null)} | . + {ps: (.ws == "pass"), pb: (.wb == "pass")}' CLA-116_scripts/panel_trk.jsonl > S/wf_gate_trk.jsonl
```

The cluster bound is a normal date-clustered bound, not the production bootstrap. Placed version: training rows `select(.d < $d and (.prot|not))`, gap against the ask, block reason from `cs_n < 30 or cs_D < 7`.

## P5. The frozen production table on Dec 26 (report §6.2 test 1)

`jq -s` with two file arguments, the gate table first (`.[0]`), then `dec26.jsonl` (`.[1:]`):

```
def pc($c; $t): $c != null and (($c.n_unique_contracts // 0) >= 30) and (($c.n_dates // 0) >= 7) and (($c.empirical_hit_rate // 0) >= $t) and (($c.wilson_95_lo // 0) >= ($t - 0.05)) and (($c.cluster_boot_95_lo // 0) >= ($t - 0.05)) and (($c.mean_ask // 0) >= ($t - 0.05)) and (if $c.mean_p_cal != null and $c.cal_error_vs_pcal != null then $c.cal_error_vs_pcal >= -0.025 else true end) and ((if $t >= 0.90 then $c.gate_90_pass else $c.gate_85_pass end) != false);
```

Per leg (ask 0.85–0.99, width ≤ 4¢): `kp = sp|STD|sd|band` in `dataset_a_live_combos.by_sport_prot_side_ask`; `ks = sp|series|sd|band` in `by_series_side_ask`, applied only at 30+ contracts; `kf = sp|sd|band` in `dataset_b_forward_tracker.by_sport_side_ask` (for `nba|STD|no|0.95-0.99` the `by_sport_side_pcal` cell and mid ≥ 0.94); mid floor 0.88 at the 90% tier and 0.83 at the 85% tier. A leg passes when all four hold. This mirrors `preplacement_gate.py` lines 1087–1133 and 1343–1391 as read at 1:09 AM PT on Dec 27 (4,060 lines, no uncommitted change); other gate checks (edge, exposure, ticket-level) are not emulated.

## P6. Other passes

- Heterogeneity (§4.3): DerSimonian–Laird on the sport gaps and SEs in pp, typed as literals into `jq -n`.
- Inflation factors (§3): `(group_by(.g)|map(map(.y - .m)|add)|map(.*.)|add) / (map(.m*(1 - .m))|add)`, and the same on `.d`.
- Top 16 (§6.1): `map(select(.m >= 0.90)) | group_by(.d) | map(group_by(.g) | map(sort_by(0 - .P[$k]) | .[0:2]) | flatten | sort_by(0 - .P[$k]) | .[0:16]) | map(select(length == 16))`.
- Tail tables (§7.3): streaming `jq -n 'reduce (inputs | select(.p0 >= 0.90)) as $r ({}; ...)'` with per-game residual sums for the clustered SE. NHL uses `wf_lr.jsonl` rows `kind == "r"`, `k` 10 and 11, NO side = `1 - y` against `1 - base`. Run the NBA and NCAAB files separately: their ids do not split by a numeric threshold.
- Dabble (§7.4): `nshift` on `logit(p)` clipped to 0.02–0.98, test from the 9th date, league fit at 80+ earlier legs, shrink constant 300.
- Post-mortem (§7.6): `legs_all.jsonl`, `result` in hit or miss, unique legs by `ticker|side`.

## Golden values

| Check | Value |
|---|---|
| Series table, NBA D26 80 / 85 / 90 / 95 | 1,127 / 892 / 634 / 324 |
| Tracked band legs, all sports | 17,064; hit 0.8850; ask 0.8945; mid 0.8846 |
| Tracked NHL 80–85¢ | n 329; hit 0.8784; mid 0.8140; gap +0.0644 (SE 0.0209) |
| `wf_trk.jsonl` rows; test dates | 12,678; 15 |
| WF tracked, all: Brier ask / mid / pooled-ask / sport-ask | 0.09921 / 0.09908 / 0.09912 / 0.09912 |
| WF tracked, sport − pooled (ask), all | −0.00000 (SE 0.00004) |
| WF tracked NHL, sport − pooled | −0.00072 (SE 0.00048) |
| Frozen shifts on the ask: pooled / NBA / NCAAB / NHL | −0.0997 / −0.1023 / −0.1393 / +0.1269 |
| Frozen shifts on the mid: pooled / NBA / NCAAB / NHL | +0.0046 / −0.0161 / −0.0076 / +0.2058 |
| `wf_plc.jsonl` rows; Brier ask / pooled / sport | 5,955; 0.09980 / 0.09984 / 0.09991 |
| Dec 26 band legs (tight): NBA / NHL | 650 (8 games) / 179 (11 games) |
| Dec 26 NHL at ask 0.90+ | n 98; hit 0.9694; mid 0.9205 |
| Rebuilt gate, tracked NBA + NHL, 90% tier: pass / block_perf / block_sparse | 2,313 hit 0.9248 / 198 hit 0.9495 / 472 hit 0.9195 |
| Production table on Dec 26, 90% tier: pass / block | 308 hit 0.9351 / 85 hit 0.9765 |
| Top 2,313 by mid, tracked NBA + NHL | hit 0.9343 |
| Dabble WF: engine / pooled / league Brier | 0.2048 / 0.2052 / 0.2064 |
| Heterogeneity: tracked Q, tau; placed Q, tau | 3.89, 0.58 pp; 7.48, 1.01 pp |
| NHL prop NO, three samples combined | +2.22 pp (SE 0.90), z 2.46 |
