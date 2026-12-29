# CLA-205 scripts and reproduction

Every number marked [M] in the CLA-205 report came from single-line `jq` programs pasted inline on 2026-12-27 PT. `python3 <file>` and DuckDB were refused. No database was opened and no parquet was read. Run from the repo root. `S` stands for `research/claude_architect/reports/CLA-205_scripts`, `S173` for `research/claude_architect/reports/CLA-173_scripts`; type both in full (absolute path on both sides of a `>` redirect). Each program must be pasted on one line.

## Files

| File | Rows | What it is |
|---|---:|---|
| `dec26_resid_legs.jsonl` | 1,774 | Round-550 Dec 26 residual slice, two priced sides per contract: `t` ticker, `sp`, `mk`, `g` game id, `d`, `sd`, `a` ask, `b` bid, `y`, `mp` model p, `m` mid, `w` width. NO side: `a = 1 - yes bid`, `b = 1 - yes ask`, `y = 1 - y` |
| `dec26_resid.jsonl` | 791 | First, faulty conversion (all 96 NFL rows dropped, see trap below). Do not use |
| `plc_dec26.jsonl` | 465 | Dec 26 placed unique graded legs from the ledger: `t`, `sd`, `ser` series, `sp` (`cfb` = NCAAF), `y`, `a` side ask (null on 70), `k` tickets carrying the leg, `ys` distinct outcomes (always 1) |
| `gate_table_frozen_2026-12-25.json` | | Copy of `research/model_researcher/cos085c_downside_cal_gate_2026-12-25/empirical_oos_gate_table.json`, the table production read on Dec 26–27 |

Inputs reused unchanged: `S173/wf_trk.jsonl`, `wf_gate_trk.jsonl`, `wf_plc.jsonl`, `dec26.jsonl`; `CLA-116_scripts/panel_trk.jsonl`; `CLA-086_scripts/nfl_wf_legs.jsonl`; `CLA-084_scripts/wf_lr.jsonl`; `research/model_continuous/round_550/legs_dec26_qtl_residual.csv`; `data/real_kalshi_combos.jsonl`.

## P0. Shared definitions

```
def r4: (.*10000|round/10000);  def r5: (.*100000|round/100000);
def lg: (. / (1 - .)) | log;  def sg: 1 / (1 + ((0 - .) | exp));
def clip: if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end;
def nshift($rows; f): ($rows|map(.y)|add) as $sy | reduce range(0;8) as $i (0; . as $d | ($rows | map((f + $d) | sg)) as $p | $d + (($sy - ($p|add)) / (($p | map(. * (1 - .)) | add) + 0.000001)));
def st(f; c): length as $n | (map(.y - f)|add/$n) as $r | (group_by(c) | map(map(.y - f - $r)|add)) as $c | ($c|length) as $D | {n:$n, D:$D, hit:(map(.y)|add/$n|r4), p:(map(f)|add/$n|r4), gap:($r|r4), se:(if $D>1 then (((($D/($D-1)) * ($c|map(.*.)|add))|sqrt)/$n|r4) else null end)};
def cdiff(f; g; c): (group_by(c) | map({n: length, s: (map(((f - .y)*(f - .y)) - ((g - .y)*(g - .y))) | add)})) as $c | ($c|map(.n)|add) as $N | (($c|map(.s)|add)/$N) as $m | ($c|length) as $D | {diff: ($m|r5), dse: (if $D > 1 then ((($D/($D-1)) * ($c|map((.s - $m*.n) * (.s - $m*.n))|add) | sqrt) / $N | r5) else null end)};
```

`c` is the cluster key: `.d` for date clusters, `.g` for game clusters (all Dec 26 work), `(.t|split("-")|.[1])` for placed legs. In the session the cluster key was written into each function body; the two-argument form above is the same arithmetic.

## P1. Round-550 slice to two-sided legs

```
grep -v "^ticker," research/model_continuous/round_550/legs_dec26_qtl_residual.csv | jq -R -c 'split(",") | {t: .[0], sp: .[2], mk: .[3], g: .[6], d: .[7], a: (.[10]|tonumber? // null), b: (.[11]|tonumber? // null), mp: (.[12]|tonumber? // null), y: (.[18]|tonumber? // null)} | select(.y != null and .a != null and .b != null) | ({t, sp, mk, g, d, sd: "yes", a, b, y, mp}, {t, sp, mk, g, d, sd: "no", a: (1 - .b), b: (1 - .a), y: (1 - .y), mp: (1 - .mp)}) | . + {a: (.a*100|round/100), b: (.b*100|round/100)} | . + {m: ((.a + .b)/2), w: ((.a - .b)*100|round/100)}' > S/dec26_resid_legs.jsonl
```

**Trap.** Columns are `ticker,side,sport,market,player,team,game_id,date,threshold,line,ask,bid,model_p,cal_p,model_source,matched,stat_value,settled_yes,y,exclude_reason` (round 549's file has no `line` column, so its ask is field 9, not 10). Writing `(.[8]|tonumber?)` with no `// null` inside the object drops the whole row when the field is blank: NFL game lines have a blank `threshold`, and the first conversion lost all 96 of them without an error.

## P2. Union of both Dec 26 slices

Input order `S173/dec26.jsonl S/dec26_resid_legs.jsonl` with `jq -s`. Normalise and band:

```
map(if has("w") then . + {src: "r550"} else (select(.y != null and .a != null and .b != null and .lt < .tip) | {t, sp, sd, g, a, b, y, m: ((.a + .b)/2), w: (.a - .b), src: "r549"}) end) | map(select(.a >= 0.80 and .a <= 0.98 and .w <= 0.0501))
```

Frozen shifts on the mid (CLA-173): `{nba: (0 - 0.0161), nhl: 0.2058}`, pooled `0.0046`; `pp = sg(lg(clip(m)) + pooled)`, `ps = sg(lg(clip(m)) + (sport shift // pooled))`. Then `st(.m; .g)`, Brier of `.a`, `.m`, `.pp`, `.ps`, `cdiff(.ps; .pp; .g)` by `sp|sd|src`, by sport, all, and `.a >= 0.90`. NHL rung: `(.t|split("-")|last)`. Registered NHL flag: add `.sp == "nhl" and .sd == "no" and .w <= 0.0401 and (.t|test("^KXNHLPTS-"))`.

## P3. Frozen production gate table on the union

`jq -s` with the gate table first, then the two leg files (`.[0]` is the table, `.[1:]` the legs):

```
def pc($c; $t): $c != null and (($c.n_unique_contracts // 0) >= 30) and (($c.n_dates // 0) >= 7) and (($c.empirical_hit_rate // 0) >= $t) and (($c.wilson_95_lo // 0) >= ($t - 0.05)) and (($c.cluster_boot_95_lo // 0) >= ($t - 0.05)) and (($c.mean_ask // 0) >= ($t - 0.05)) and (if $c.mean_p_cal != null and $c.cal_error_vs_pcal != null then $c.cal_error_vs_pcal >= -0.025 else true end) and ((if $t >= 0.90 then $c.gate_90_pass else $c.gate_85_pass end) != false);
def band: if . < 0.90 then "0.85-0.90" elif . < 0.95 then "0.90-0.95" else "0.95-0.99" end;
.[0] as $T | $T.dataset_a_live_combos.by_sport_prot_side_ask as $BP | $T.dataset_a_live_combos.by_series_side_ask as $BS | $T.dataset_b_forward_tracker.by_sport_side_ask as $FA | $T.dataset_b_forward_tracker.by_sport_side_pcal as $FP | (.[1:] | <P2 normalise, no band filter> | map(select(.a >= 0.85 and .a < 0.99 and .w <= 0.0401 and (.t|test("PROT")|not))) | map(. + {bd: (.a|band), tier: (if .a >= 0.90 then 0.90 else 0.85 end), ser: (.t|split("-")|.[0])}) | map(. + {kp: (.sp + "|STD|" + .sd + "|" + .bd), ks: (.sp + "|" + .ser + "|" + .sd + "|" + .bd), kf: (.sp + "|" + .sd + "|" + .bd)}) | map(. as $l | . + {f_mid: (.m + 0.000001 < (if .tier == 0.90 then 0.88 else 0.83 end)), f_sp94: (.kp == "nba|STD|no|0.95-0.99" and (.m + 0.000001 < 0.94)), f_prot: (pc($BP[.kp]; .tier)|not), f_ser: (($BS[.ks]) as $c | if ($c != null and (($c.n_unique_contracts // 0) >= 30)) then (pc($c; $l.tier)|not) else false end), f_ft: ((if .kp == "nba|STD|no|0.95-0.99" then $FP[.kf] else $FA[.kf] end) as $c | if $c != null then (pc($c; $l.tier)|not) else false end)}) | map(. + {pass: ((.f_mid or .f_sp94 or .f_prot or .f_ser or .f_ft)|not)})) as $R | ...
```

Outputs: `st(.m; .g)` by tier × slice × pass and by tier × pass; blocked composition by `src|kf` with counts of each failing flag; equal-volume rule `sort_by(0 - .m) | .[0:$np]` with `$np` the passed count. Mirrors `preplacement_gate.py` lines 1087–1133 and 1343–1391 as read at 2:50 AM PT on Dec 27 (4,060 lines, no uncommitted change).

## P4. Does a cold cell stay cold (`S173/wf_gate_trk.jsonl`)

```
def reg: (map(.x)|add/length) as $mx | (map(.r)|add/length) as $mr | (map((.x - $mx)*(.x - $mx))|add) as $sxx | ((map((.x - $mx)*(.r - $mr))|add)/$sxx) as $b | (group_by(.d) | map(map((.x - $mx)*((.r - $mr) - $b*(.x - $mx)))|add)) as $s | ($s|length) as $D | {n: length, D: $D, slope: ($b|r4), se: ((($D/($D-1))*($s|map(.*.)|add)|sqrt)/$sxx|r4), sdx: (($sxx/length)|sqrt|r4)};
(map(select(.ws != "block_sparse" and .cs_errp != null) | . + {x: .cs_errp, r: (.y - .m)})) as $R | ...
```

`reg` on all rows, on `.sp != "ncaab"`, on `.t == 0.90`, and on both. Buckets of `.x`: under −0.025, −0.025 to 0, 0 to 0.025, over 0.025, each with `st(.m; .d)`.

Blocked-cell composition: `map(select(.ws != "block_sparse")) | group_by((.t|tostring) + "|" + .sp + "|" + .sd + "|" + .bd + "|" + .ws)` with `st(.m; .d)`. Cell trace: `map(select(.sp=="nba" and .sd=="yes" and .bd=="0.90-0.95")) | group_by(.d)` printing `ws`, leg count, hit, mid, `cs_hit`, `cs_errp`, `cs_n`, `cs_D`.

## P5. Rule variants (same file)

```
(map(select(.ws != "block_sparse" and .cs_hit != null)) | map(. + {v0: (.ws == "block_perf"), v1: (.cs_hit < .t), v2: ((.cs_hit + 1.645 * ((1.5 * .cs_hit * (1 - .cs_hit) / .cs_n)|sqrt)) < .t), v3: (.cs_errp < -0.025), v4: (.cs_errp < -0.04)})) as $R | ("v0","v1","v2","v3","v4") as $v | ...
```

For each variant and each set (90% tier all; 90% tier NBA + NHL; both tiers NBA + NHL): `st(.m; .d)` of rows with `.[$v]` true and of the rest.

## P6. Dec 26 placed legs

```
grep -h "row_type" data/real_kalshi_combos.jsonl | grep "26DEC26" | jq -s -c 'map(select(.row_type == "leg_grades" and (.legs|type) == "array")) | group_by(.ticker) | map(last) | map(. as $tk | .legs[] | select((.market_ticker|test("26DEC26")) and (.outcome == "hit" or .outcome == "miss")) | {t: .market_ticker, sd: .side, ser: .series, sp: (.sport_from_series // .sport | ascii_downcase), y: (if .outcome == "hit" then 1 else 0 end), a: .side_ask, tk: $tk.ticker, won: $tk.ticket_won}) | group_by(.t + "|" + .sd) | map(.[0] + {k: length, ys: (map(.y)|unique|length)} | del(.tk)) | .[]' > S/plc_dec26.jsonl
```

Class: `def cls: if (.ser|test("PROT")) and .sd == "yes" then "prot_floor_yes" elif (.ser|test("TOTAL|SPREAD|WINMARGIN|GAME|1H|1Q|1P|2H|FIRSTGOAL")) then "game_line" elif .sd == "no" then "prop_no_ceiling" else "std_prop_yes" end;`. Band tables use `select(.a != null and .a >= 0.80 and .a <= 0.98)` and cluster on `(.t|split("-")|.[1])`. Ticket counts: the same `group_by(.ticker) | map(last)` then `length`, `ticket_won`, `n_legs`, `n_miss`.

## P7. Protected YES class haircut

`jq -s` on `S173/wf_plc.jsonl S/plc_dec26.jsonl`:

```
(map(if has("ser") then (select(.a != null and .a >= 0.80 and .a <= 0.98 and .sp == "nba" and .sd == "yes" and (.ser|test("PROT"))) | {d: "2026-12-26", a, y}) else (select(.sp == "nba" and .prot and .sd == "yes") | {d, a, y, pa_pool, pa_sp}) end) | map(. + {la: (.a|clip|lg)})) as $R | ($R|map(.d)|unique) as $dates | [ $dates[2:][] as $d | ($R|map(select(.d < $d))) as $tr | nshift($tr; .la) as $dl | $R[] | select(.d == $d) | . + {pc: ((.la + $dl)|sg), dl: $dl, ntr: ($tr|length)} ] as $T | ...
```

Score `$T` by date and on `.ntr >= 200`: hit, mean `.a`, mean `.pc`, Brier of each, `cdiff(.pc; .a; .d)`; on rows with `pa_pool` also Brier of `pa_pool` and `pa_sp`. Frozen shift: `nshift($R; .la)`. Per-date table of §8.1: `group_by(.d)` on `wf_plc.jsonl` NBA rows whose `fam` is not a game line, split into `prot and sd == "yes"`, `(prot|not) and sd == "yes"`, `sd == "no"`.

## P8. NHL NO lead (`CLA-116_scripts/panel_trk.jsonl`)

Filter `select(.sp=="nhl" and .post==0 and .a >= 0.80 and .a <= 0.98 and .m != null and ((.a - .m)*2) <= 0.0501)`. Per date: `{d, n, s: (map(.y - .m)|add)}`; leave-one-out gap `($S - .s)/($N - .n)`; unweighted date mean and SD of `.s/.n`. Lead buckets on `.lead` (minutes): under 60, 60–180, 180–480, 480+. First quote: `st(.fm; .d)`. NBA side check of §8.4: the same filter with `.sp=="nba"`, grouped by `.sd` and `.d >= "2026-12-21"`.

## P9. NFL tables by season (`CLA-086_scripts/nfl_wf_legs.jsonl`)

```
jq -n -c '[inputs | select(.p0 >= 0.90) | {k: (.c[0:2]), s, y, p0}] | group_by(.k) | map({k: .[0].k, n: length, hit: (map(.y)|add/length), p0: (map(.p0)|add/length), by_s: (group_by(.s) | map({s: .[0].s, n: length, gap: ((map(.y - .p0)|add/length)*1000|round/10)}))}) | .[]'
```

## P10. NHL NO Over by month and the season-to-date table (`CLA-084_scripts/wf_lr.jsonl`)

Month table: `map(select(.kind == "r" and (.k == 10 or .k == 11) and (1 - .base) >= 0.90)) | group_by((.k|tostring) + "|" + (.fold|tostring) + "|" + .d[0:7])`, NO hit `1 - .y`, table `1 - .base` (`k` 10 = Over 9.5, 11 = Over 10.5).

Season-to-date, as of each date, shrunk to the base with 300 games:

```
map(select(.kind == "r" and (.k == 10 or .k == 11))) | group_by((.k|tostring) + "|" + (.fold|tostring)) | map(sort_by(.d) as $g | 300 as $K | ($g|map(.d)|unique) as $ds | (reduce $ds[] as $d ({n: 0, s: 0, out: []}; . as $st | ($g|map(select(.d == $d))) as $today | .out += ($today | map(. + {pb: (($K * (1 - .base) + $st.s) / ($K + $st.n))})) | .n += ($today|length) | .s += ($today|map(1 - .y)|add))) | .out | ...)
```

Brier of `1 - .base`, `.pb` and `1 - .p` against `1 - .y`.

## P11. Small computations

`jq -n` with an Abramowitz–Stegun normal CDF (`def Phi`, formula 7.1.26): arm B power `1 - Phi((thr - mu)/se26)` with `se26 = 4.0/sqrt(26)`, `thr = max(1.5, 2.5*se26)`; stop chance `Phi((0 - mu)/(4.0/sqrt(15)))`; inverse-variance combination of `[gap, se]` pairs; flip risk `Phi(-|hit - tier| / sqrt(1.5*hit*(1-hit)/n))` over the gate table cells (guard `se > 0`: cells at 100% stop the program otherwise).

## Golden values

| Check | Value |
|---|---|
| `dec26_resid_legs.jsonl` rows; contracts; by sport | 1,774; 887; NBA 533, NFL 96, NHL 258 |
| Residual band legs (80–98¢, width ≤ 5¢) | 214: NBA NO 70, NBA YES 12, NHL NO 88, NFL NO 34, NFL YES 10 |
| Residual NHL NO | hit 0.9091; mid 0.9475; gap −0.0384 (SE 0.0330 by game) |
| Union band legs; hit; mid; gap | 1,043; 0.8945; 0.8912; +0.0034 (SE 0.0111) |
| Union Brier ask / mid / pooled / sport; sport − pooled | 0.09134 / 0.09142 / 0.09142 / 0.09149; +0.00007 (SE 0.00030) |
| Union NHL NO flag | n 267; hit 0.9101; mid 0.9046; gap +0.0055 (SE 0.0282) |
| Production table, tracker slice, 90% tier (CLA-173 golden) | pass 308 hit 0.9351; block 85 hit 0.9765 |
| Production table, union, 90% tier | pass 383 hit 0.9347; block 200 hit 0.9650 |
| Union top 383 by mid | hit 0.9530 |
| Persistence slope, all / NBA + NHL | −0.3318 (SE 0.2442) / −0.5439 (SE 0.3786) |
| Bucket "worse than −2.5 pp", all sports | n 448; hit 0.8884; mid 0.8659; gap +0.0224 (SE 0.0132) |
| Variant v1, 90% tier NBA + NHL | blocked 162; hit 0.9506; gap +0.0403 (SE 0.0051) |
| Variant v2 | blocks 0 legs |
| Variant v4 | blocked 24; hit 0.9167; gap −0.0252 (SE 0.0147) |
| `plc_dec26.jsonl` legs; ticket-leg rows; no ask | 465; 1,728; 70 |
| Dec 26 placed band legs, all | n 330; hit 0.8576; ask 0.8903; gap −0.0328 (SE 0.0192) |
| Dec 26 NBA `*PROT` YES in band | n 147; hit 0.8571; ask 0.9044 |
| NBA `*PROT` YES, 7 dates | n 639; hit 0.8482; ask 0.8932; gap −0.0450 (SE 0.0056); frozen shift −0.4155 |
| NBA `*PROT` YES 90–95¢ / 95–98¢ | 242, hit 0.8512 / 89, hit 0.9663 |
| Class haircut, Dec 22–26 | n 386; Brier ask 0.12375, haircut 0.12132; diff −0.00243 (SE 0.00092, 4 dates) |
| NHL tracked, leave-one-date-out range | +0.0140 (without Dec 17) to +0.0273 (without Dec 5) |
| NHL combined with Dec 26 union | +1.99 pp (SE 0.91), z 2.19 |
| NFL SF, 2010–2026, p0 ≥ 0.90 | n 13,773; hit 0.9636; table 0.9592 |
| NHL NO Over 10.5, Dec 2026 | n 165; hit 0.9273; table 0.9580 |
| NHL Over 10.5, 2026-27 Brier base / season-to-date | 0.05690 / 0.05677 |
