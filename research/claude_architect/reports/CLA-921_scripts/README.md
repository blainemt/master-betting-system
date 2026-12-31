# CLA-921 scripts: NHL-07 walk-forward pass 4

Everything here was produced with inline `jq` on 2026-12-30 (Python and DuckDB are refused in the parallel runner). `R` = `research/claude_architect/reports`. No Dec 27+ outcome was read. Programs are single-line `jq`; the shared definitions are given once and referred to by name.

## Inputs

- `R/CLA-916_scripts/nhl916.jsonl`: 2,400 graded `KXNHLPTS` legs with mid 30 min before start (`m`), `a`, `b`, `w`, `cp`, `y`.
- `R/CLA-619_scripts/n619.jsonl`: 14,215 skater-games with CLA-340 as-of features and realized `pts`, `ppp`.
- `R/CLA-619_scripts/esp619.jsonl`: ESPN games with DraftKings close, penalties and goals. Filter `utc < "2026-12-27T08:00Z"`.
- `data/_guardian_paid_feeds/evolving_hockey/2026-12-26|27/EH_gar_sk_stats_regular_*.csv`. Do not read the Dec 28 and Dec 29 folders while the holdout stands.
- `data/iteration/dabble_2026-12-29/dabble_ledger.csv`: filter column 11 (`event_date`) `< "2026-12-27"` before printing anything.

## Shared definitions

```
def lo: (. / (1 - .)) | log;
def sg: 1 / (1 + ((0 - .) | exp));
def cl: if . < 0.01 then 0.01 elif . > 0.99 then 0.99 else . end;
```

`wf($f)`, one-step mid-offset walk-forward (rows need `d`, `y`, `m` and the feature):

```
def wf($f): . as $R | ($R | map(.d) | unique) as $D | [range(4; $D|length) as $i | ($R | map(select(.d < $D[$i]))) as $P | ($R | map(select(.d == $D[$i]))) as $T | (($P | map(.[$f]) | add) / ($P|length)) as $mu | ((($P | map((.[$f] - $mu) * (.[$f] - $mu)) | add) / ($P|length)) | sqrt) as $sd | (if $sd > 0 then $sd else 1 end) as $s | ($P | map(((.[$f] - $mu) / $s) as $z | [($z * (.y - .m)), ($z * $z * .m * (1 - .m))])) as $ZZ | (($ZZ | map(.[0]) | add) / (($ZZ | map(.[1]) | add) + 1)) as $b | {d: $D[$i], n: ($T|length), b: $b, D: ($T | map(((.[$f] - $mu) / $s) as $z | (((.m | cl | lo) + $b * $z) | sg) as $q | (($q - .y) * ($q - .y) - (.m - .y) * (.m - .y))) | add)}] | . as $F | ($F | map(.n) | add) as $N | (($F | map(.D) | add) / $N) as $mn | ($F | length) as $G | (((($F | map((.D - .n * $mn) * (.D - .n * $mn)) | add) * $G / ($G - 1)) | sqrt) / $N) as $se | {f: $f, N: $N, G: $G, dB4: (($mn * 100000 | round) / 10), t: ((($mn / $se) * 100 | round) / 100), bpos: ($F | map(select(.b > 0)) | length), blast: ((($F | last | .b) * 1000 | round) / 1000)};
```

The intercept-only control is the same with `z = 1` (no standardizing). `wf2($f)` (section 6) adds a fitted intercept: gradients `g0 = Σ(y − m)`, `g1 = Σ z(y − m)`; Hessian `h00 = Σ v + 1`, `h01 = Σ z v`, `h11 = Σ z² v + 1` with `v = m(1 − m)`; `b0 = (h11 g0 − h01 g1)/det`, `b1 = (h00 g1 − h01 g0)/det`, intercept-only `c0 = g0/h00`; score = Brier(lo(m) + b0 + b1 z) − Brier(lo(m) + c0); folds start at `range(12; …)`.

`con` (date-clustered contrast of `v` between rows with `s` true and false):

```
def rate: if length == 0 then null else ((map(.v)|add) / length) end;
def con: . as $R | ($R|map(select(.s))) as $F | ($R|map(select(.s|not))) as $U | ($F|length) as $nf | ($U|length) as $nu | if ($nf == 0 or $nu == 0) then {nf:$nf, nu:$nu} else ($F|rate) as $hf | ($U|rate) as $hu | ($R | group_by(.d) | map(map(if .s then ((.v - $hf) / $nf) else (0 - ((.v - $hu) / $nu)) end) | add) | map(. * .) | add | sqrt) as $se | {nf:$nf, hf:$hf, nu:$nu, hu:$hu, diff:($hf - $hu), se:$se, z:(if $se > 0 then (($hf - $hu) / $se) else null end)} end;
```

`cell` (hit, mid, gap, z from mid-implied variance): `se = sqrt(Σ m(1 − m)) / n`.

## Builds

1. **`j921.jsonl`** — `cat n619.jsonl nhl916.jsonl | jq -c -n 'reduce inputs …'`. Feature key = `T + "|" + first initial + surname letters (A–Z only, upper case) + "|" + d`. Leg key: third ticker segment, strip the Kalshi team code (2 characters for LAK, NJD, SJS, TBL, else 3) and all digits. Kalshi codes LA, NJ, SJ, TB map to LAK, NJD, SJS, TBL. Renames: `a → ppr`. Check: 2,356 of 2,400 joined; 2,295 NO legs.
2. **`v26.jsonl`, `v27.jsonl`** — `jq -R -c` over the vendor CSV: drop the header, remove quotes, split on commas; columns 0 name, 2 team (split on `/`; `L.A`, `N.J`, `S.J`, `T.B` mapped), 4 `GP`, 5 `TOI_All`, 6 `EVO_GAR`, 8 `PPO_GAR`, 9 `SHD_GAR`, 10 `Take_GAR`, 11 `Draw_GAR`, 14 `Pens_GAR`, 15 `GAR`. 759 and 761 rows.
3. **`jv921.jsonl`** — `j921` plus vendor fields keyed on `team + "|" + initial + surname`; per-game fields `ppo_g`, `shd_g`, `pens_g`, `take_g`, `draw_g`, `st_g = (ppo + shd + pens)/gp`, `evo_g`. 2,322 NO legs carry a vendor row.
4. **`g921_raw.jsonl`** — `jq -s` over `esp619.jsonl`, final games before the cutoff sorted by `utc`, `reduce` carrying per-team `{gp, ppc, shc, pgf, pga}` and league `{ch, pg, tg}`; each game is emitted with the state before it. A power-play-creating penalty has `m` of 2, 4 or 5 and is not a fight; penalties at the same clock time cancel one for one; a double minor counts 2. Power-play goals are `gl[].str == "power-play"`. League check at the end: 1,784 chances and 404 power-play goals in 632 team-games (2.82 per team-game, 22.6%).
5. **`g921.jsonl`** — two rows per game. `am` converts American odds to implied probability; `pcdf($l; $k)` is the Poisson CDF by `reduce`; `solve` bisects the game mean on [2.5, 11] for 40 steps so that P(total over the line) equals the de-vigged over price (push-adjusted on whole-number lines). Team mean = `(mu ± sqrt(mu) × lo(p_home) / 1.65) / 2`. `p6 = 1 − pcdf(lam; 5)`, `m9 = 1 − pcdf(mu; 8)`, `m10 = 1 − pcdf(mu; 9)`. Features as in report section 6. Date = start time minus 8 hours. Check: 634 rows, 460 with both teams at 5+ earlier games, 50 six-goal team-games among them.
6. **`dab921_raw.jsonl`, `dab921.jsonl`** — NHL rows of the ledger with `event_date < 2026-12-27` and result win or loss, de-duplicated on player, date, market, line, side (562), joined to `n619` on full-name letters plus date (546).

## Result files and golden values

| File | Program | Golden values |
|---|---|---|
| `res_T1_wf_mid_offset.jsonl` | `wf` over NO legs of `j921` in bands all / 90c+ / 85–90c / under 85c; features `pp1 ppr sh r orel open opkc tppc xppg ptr pdr`, controls `w`, `cpm = lo(cp) − lo(m)`, `plc = ((p × 7919 + day × 104729) mod 1000)/1000`, intercept | all band N 1,589, G 11; `tppc` 85–90c −12.6 (t −1.31); `pp1` 90c+ −0.2 (t −0.09); `open` all +9.0, coefficient negative in 11 of 11 folds |
| `res_T1b_buckets.json` | `cell` by mid band; `pp1 > 0.2` and `> 0.1` by band and period (A before Dec 11); `open` thirds; 90c+ by date; YES legs | 80–85c 414 legs 87.9 vs 82.5; 90c+ period A exposed 75 legs −4.2, period B 57 legs +3.8; YES exposed 50 legs 82.0 vs 73.4 |
| `res_T1c_clustered_contrasts.json` | `con` on `v = y − m` with `s = open < 2.92` and `s = pp1 > 0.2` | S1 all +2.7 ± 2.9; exposed at 90c+ −2.5 ± 2.1 |
| `res_T2a_vendor_leak_arm.jsonl` | `wf` on `jv921` NO legs with vendor fields; columns are f, N, G, dB4, t, positive folds, last coefficient, last-fold legs, last-fold dB4 | 32 of 32 NHL-07 cells positive; `ppo_g` all +2.8, Dec 26 fold +4.2 on 281 legs |
| `res_T2b_vendor_dec26_cells.json` | Dec 26 NO legs, thirds by rank of each vendor field, `cell` | `ppo_g` high third 94 legs 89.4 vs 83.0; 90c+ 74 of 75 |
| `res_T3_vendor_delta.json` | `jq -n` with `input_filename` over `v26`, `v27`, `n619`; match on name plus team string | r 0.9948; played 390; change vs power-play points r 0.539; +0.194 on 36 skaters with one point |
| `res_T4_boosters.json` | `wf2` on `g921` rows with `gt > 4 and go > 4`; game rows built by `group_by(.eid)`; columns are f, N, G, dB4 vs intercept, t, intercept dB4 vs raw, positive folds, last coefficient | team 6+ `xppg` +11.2 (t 2.34); 9+ `xg` −0.7; thirds 11.1 / 6.5 / 14.9 % |
| `res_T5_dabble_s1.json` | `con` on Dabble Less legs (points, assists, shots on goal, goals), `s = open < 2.92`; adjusted = `y` minus the market-and-line mean; as-of version uses the lowest third of earlier legs and earlier market means from the 9th date on | raw +7.1 pp z 1.15 (157 / 258); as-of +12.1 pp z 2.25; Dec 26 14 flagged at 42.9% vs 5 at 60.0% |
| `res_T6_pairs.json` | pairs within `group_by(.g + "|" + .tm)` of NO `thr == 2` legs; `rho = Σ (y1 − m1)(y2 − m2) / Σ sqrt(v1 v2)` | both exposed 603 pairs rho 0.227, co-miss 48 vs 34.8; neither 3,017 pairs rho 0.105 |

## Traps met in this run

- `nhl916.tm` is already the three-letter NHL code while the ticker player token starts with the two-letter Kalshi code for LA, NJ, SJ and TB; stripping three characters drops the first initial and loses 331 joins (2,025 joined before the fix, 2,356 after).
- `con` on a single date has one cluster and returns a standard error of 0; report such a row without a z.
- A `z` from mid-implied variance ignores slate clustering. The 90c+ NO legs ran below the mid on Dec 6–9 and above it on every date from Dec 16; cluster by date.
- An expanding-fit coefficient keeps one sign across folds almost by construction (the placebo did so in 11 of 11), so count out-of-fold Brier, not fold signs.
- The Python block in report section 10.2 was not executed.
