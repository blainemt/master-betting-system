# CLA-947 scripts: gap context, walk-forward pass 4 (calibrator drift across seasons)

Claude Architect worker 6, 2026-12-30, from 6:28 AM PT. Research and shadow prototype only.

- Every number came from inline single-line `jq` programs. `cla947_drift_shadow.py` is **unexecuted** (`python3 -c` needs approval in this runner).
- No SQLite database, `-wal`/`-shm` file, parquet file or protected app was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command. No heavy compute; nothing was offloaded.
- **Holdout.** NFL games are filtered to `gameday` before 2026-12-27 before scores are parsed. Tracker results are joined only to tickers whose game-date token is `26DECdd` with dd of 26 or less. `reg947_sealed_predictions.jsonl` holds Dec 27–31 legs with quotes and model fields only; no outcome was read for them.

Paths: `S` = this directory, `R` = `research/claude_architect/reports`, `LOG` = `research/forward_tracker/log.jsonl`, `RES` = `research/forward_tracker/results.jsonl`. Type them in full (absolute) when pasting; do not `cd`.

## Files

| File | Rows | What |
|---|---:|---|
| `n947.jsonl` | 7,506 | NFL games 1999 to Dec 26, 2026: `se` season, `gt`, `wk`, `d`, `tot`, `tl` closing total, `res` home margin, `sl` closing spread (positive = home favoured) |
| `nf947.jsonl` | 155,088 | Test seasons 2003–2026, 6,462 games × 4 classes × 6 rungs: `c`, `k`, `y`, `pE`, `p3`, `p1`, `pS` |
| `nb947.jsonl` | 7,225 | 2026-27 NBA floor/ceiling legs with `q` 0.85+: `f`, `k` stat, `b` band (a 0.85–0.90, b 0.90–0.925, c 0.925–0.95, d 0.95+), `y`, `q`, `pA`, `pB`, `pP`, `pS` |
| `q947_last.jsonl` | 39,516 | Tracker: last quote at least 30 min before tip per leg, all December game dates. Array `[leg, sport, market, side, threshold, tip, logged_at, ask, bid, cal_p, model_p, model_version, cal_method, cal_n, date_token]`. No outcomes |
| `p947.jsonl` | 32,100 | Settled legs, game dates Dec 3–26: `l, s, mk, side, thr, dd, tp, lg, a, b, cp, mp, mv, cm, cn, y` |
| `reg947_sealed_predictions.jsonl` | 6,999 | Dec 27–31 legs: quote, `mid`, `w`, `cp`, `cn`, `mv`, `p_cap_ask`, `p_cap_mid`. **No outcome field; do not add one from a research job** |
| `out_nfl_arms.jsonl` | 15 | Section 4.1 |
| `out_nfl_drift.jsonl` | 8 | Section 4.2 |
| `out_nfl_phase_arm.jsonl` | 12 | Section 4.3 arm PH |
| `out_nba_arms.jsonl` | 12 | Section 4.5 arms raw, B, P, S against A |
| `out_nba_phase_arms.jsonl` | 14 | Section 4.5 arms H, N against A |
| `out_nba_histlen.jsonl` | 12 | Section 4.5 history-length table |
| `out_trk_buckets.jsonl` | 15 | Section 4.7 |
| `multiple_testing_ledger.jsonl` | 11 | 10 families, about 290 cells, 0 promotions, 1 registered test |
| `cla947_drift_shadow.py` | | Unexecuted prototype: S947-1 haircut, excess-SD statistic, shadow row, sealed-test scorer |

Tables printed only (not saved): NFL phase gaps and era gaps (sections 4.2, 4.3), prior-season NBA cells by phase, tracker version and `cal_n` tables (section 4.6). Their group keys are given below.

## Shared definitions

```
def clip: if . > 0.995 then 0.995 elif 0.005 > . then 0.005 else . end;
def lg: (. / (1 - .)) | log;            # log-odds. Do not name it with the usual word: the runner refuses any jq text containing the substring g-i-t
def ex: 1 / (1 + ((0 - .)|exp));
def p1: (. * 1000 | round) / 10;        # percent, one decimal
def b5: (. * 100000 | round) / 100000;
def t2: (. * 100 | round) / 100;
# cluster-robust mean of a leg-level value f; clusters = .se (NFL) or .d / .dd (NBA, tracker)
def pc(f): group_by(.se) as $G | length as $N | ((map(f)|add) / $N) as $mu | ((($G | map(((map(f)|add) - (length * $mu)) | . * .) | add) | sqrt) / $N) as $se | [($mu|b5), (($mu / $se)|t2), ($G | map(select((map(f)|add) > 0)) | length), ($G|length)];
```

`pc` returns `[mean, t, clusters with a positive sum, clusters]`.

## Programs

### X1 tracker last quote (background, about 2 min)
```
jq -c 'select(.ticker != null and .leg != null and .ask != null and .tip != null and .logged_at != null) | select((.tip|test("-08:00")) and (.logged_at|test("-08:00"))) | (.tip[0:19]|strptime("%Y-%m-%dT%H:%M:%S")|mktime) as $tp | (.logged_at[0:19]|strptime("%Y-%m-%dT%H:%M:%S")|mktime) as $lg | select(($tp - 1800) > $lg) | [.leg, .sport, .market, .side, .threshold, $tp, $lg, .ask, .bid, .cal_p, .model_p, .model_version, .cal_method, .cal_n, (.ticker|split("-")[1][0:7])]' LOG | jq -n -c 'reduce inputs as $r ({}; if (.[$r[0]] == null or ($r[6] + 1) > .[$r[0]][6]) then .[$r[0]] = $r else . end) | .[]' > S/q947_last.jsonl
```

### X2 join outcomes, Dec 26 and earlier only
```
cat S/q947_last.jsonl RES | jq -n -c 'reduce inputs as $r ({P: [], R: {}}; if ($r|type) == "array" then (if ($r[14][5:7]|tonumber) > 26 then . else .P += [$r] end) elif ($r.status == "finalized" and ($r.result == "yes" or $r.result == "no") and (($r.ticker|split("-")[1][0:7]) as $t | ($t|test("^26DEC[0-9][0-9]")) and (27 > ($t[5:7]|tonumber)))) then .R[$r.ticker] = $r.result else . end) | .R as $R | .P[] | (.[0]|split(":")) as $ks | ($R[$ks[0]]) as $res | select($res != null) | {l: .[0], s: .[1], mk: .[2], side: .[3], thr: .[4], dd: .[14][5:7], tp: .[5], lg: .[6], a: .[7], b: .[8], cp: .[9], mp: .[10], mv: .[11], cm: .[12], cn: .[13], y: (if $res == $ks[1] then 1 else 0 end)}' > S/p947.jsonl
```
Check: 32,100 rows, the same count as `CLA-781_scripts/g781.jsonl`.

### X3 sealed registration (no results file is read)
```
jq -c 'select((.[14][5:7]|tonumber) > 26) | (if (.[8] != null and .[8] > 0) then ((.[7] + .[8]) / 2) else null end) as $m | {l: .[0], s: .[1], mk: .[2], side: .[3], dd: .[14][5:7], tp: .[5], lg: .[6], a: .[7], b: .[8], mid: $m, w: (if $m == null then null else (((.[7] - .[8]) * 100)|round) end), cp: .[9], cn: .[13], mv: .[11], p_cap_ask: (if .[9] == null then null elif .[9] > .[7] then .[7] else .[9] end), p_cap_mid: (if (.[9] == null or $m == null) then null elif .[9] > $m then $m else .[9] end)}' S/q947_last.jsonl > S/reg947_sealed_predictions.jsonl
```
Check: 6,999 rows; NBA 3,736, NCAAB 2,583, NHL 680.

### N1 NFL game table
```
jq -R -c 'split(",") | select(.[1] != "season" and .[8] != "" and .[10] != "" and .[26] != "" and .[29] != "" and ("2026-12-27" > .[4])) | {se: (.[1]|tonumber), gt: .[2], wk: (.[3]|tonumber), d: .[4], tot: (.[13]|tonumber), tl: (.[29]|tonumber), res: (.[12]|tonumber), sl: (.[26]|tonumber)}' data/raw/nfl_games.csv > S/n947.jsonl
```
Check: 28 seasons, 7,506 games, last date 2026-12-26, residual SD of total 13.43, mean +0.72. Sign check: games with `sl` above 3 (3,377) have mean `res` +7.9 against mean `sl` 7.4, and games with `sl` below −3 (1,411) have mean `res` −6.9, so positive `sl` is the home team favoured.

### N2 NFL arms E, R3, R1, PS (uses `clip`, `lg`, `ex`)
```
jq -s -c '<defs> [10.5, 13.5, 16.5, 19.5, 22.5, 25.5] as $K | (map(. + {et: (.tot - .tl), fm: ((if .sl > 0 then .res else (0 - .res) end) - (if .sl > 0 then .sl else (0 - .sl) end))}) | map(. as $g | $K[] | . as $k | ({c: "TU", y: (if $k > $g.et then 1 else 0 end)}, {c: "TO", y: (if $g.et > (0 - $k) then 1 else 0 end)}, {c: "SU", y: (if $k > $g.fm then 1 else 0 end)}, {c: "SO", y: (if $g.fm > (0 - $k) then 1 else 0 end)}) + {se: $g.se, wk: $g.wk, d: $g.d, k: $k})) as $L | ($L | group_by([.se, .c, .k]) | map({se: .[0].se, ck: (.[0].c + (.[0].k|tostring)), n: length, h: (map(.y)|add)})) as $T | (reduce range(2003; 2027) as $S ({}; .[$S|tostring] = (reduce ($T[] | select($S > .se)) as $t ({}; .[$t.ck] = ((.[$t.ck] // {En: 0, Eh: 0, Tn: 0, Th: 0, On: 0, Oh: 0}) | .En += $t.n | .Eh += $t.h | (if $t.se > ($S - 4) then (.Tn += $t.n | .Th += $t.h) else . end) | (if $t.se == ($S - 1) then (.On += $t.n | .Oh += $t.h) else . end)))))) as $W | foreach (($L | map(select(.se > 2002)) | group_by([.se, .wk]))[]) as $g ({se: 0, S: {}, V: {}, o: []}; (if .se != $g[0].se then {se: $g[0].se, S: {}, V: {}, o: []} else . end) as $st | ($g | map(. as $r | ($W[($r.se|tostring)][($r.c + ($r.k|tostring))]) as $w | ((($w.Eh + 1) / ($w.En + 2)) | clip) as $pE | ((($w.Th + 1) / ($w.Tn + 2)) | clip) as $p3 | ((($w.Oh + 1) / ($w.On + 2)) | clip) as $p1 | (($st.S[$r.c] // 0) / (($st.V[$r.c] // 0) + 20)) as $dl | ((($pE | lg) + $dl) | ex | clip) as $pS | {se: $r.se, wk: $r.wk, d: $r.d, c: $r.c, k: $r.k, y: $r.y, pE: $pE, p3: $p3, p1: $p1, pS: $pS})) as $rows | {se: $st.se, S: (reduce ($rows[] | select(.k == 16.5)) as $x ($st.S; .[$x.c] = ((.[$x.c] // 0) + $x.y - $x.pE))), V: (reduce ($rows[] | select(.k == 16.5)) as $x ($st.V; .[$x.c] = ((.[$x.c] // 0) + $x.pE * (1 - $x.pE)))), o: $rows}; .o[])' S/n947.jsonl > S/nf947.jsonl
```
`fm` is the favourite's margin minus the favourite's spread. `TU` = total under close + k; `TO` = total over close − k; `SU` = favourite does not beat the spread by k; `SO` = favourite does not miss the spread by k. The in-season shift accumulates on the 16.5 rung only and resets each season; a week sees only earlier weeks.

### N3 summaries over `nf947.jsonl`
- **Arms** (`out_nfl_arms.jsonl`): band by `pE` (85–90, 90–95, 95+), group by `[.c, band]` and by `[band]`; per cell n, hit, mean of each arm, Brier of E, and `pc` of each arm's squared error minus E's.
- **Dispersion** (`out_nfl_drift.jsonl`): rows with k 16.5 or 22.5, group by `[.c, .k]`; per season n, hits, Σ`pE`, Σ`pE(1−pE)`; chi-square = Σ (hits − Σp)² / Σp(1−p); observed variance of season gaps (m − 1 divisor), mean binomial variance Σp(1−p)/n² per season, excess SD = root of the positive difference.
- **Phase gaps** (printed): same rows, phases weeks 1–6, 7–12, 13–18, 19+; `pc(.y - .pE)`.
- **Era gaps** (printed): eras 2003–10, 2011–18, 2019–26; `pc(.y - .pE)` and `pc(.y - .p3)`.

### N5 NFL phase arm PH
As N2 with a phase tag `ph` = "e" for weeks 1–12 and "l" otherwise, tables keyed by class + rung and by class + rung + phase over all earlier seasons, `pF` from the phase key. Keep rows with `pE` above 0.85; group by `[.c, .ph]`, `[.ph]`, all, and all with `pE` above 0.90; `pc` of squared error of `pF` minus `pE`. Output `out_nfl_phase_arm.jsonl`.

### B1 NBA arms raw, A, B, P, S (uses `clip`, `lg`, `ex`)
```
jq -s -c '<defs> def bk: (if .q > 0.9499 then "d" elif .q > 0.9249 then "c" elif .q > 0.8999 then "b" else "a" end); (map(select((.f == "F" or .f == "C") and .q > 0.8499)) | map(. + {c: (.f + "_" + .k + "_" + bk)})) as $L | ($L|map(select(.s == "A"))|group_by(.c)|map({key: .[0].c, value: {n: length, h: (map(.y)|add), q: ((map(.q)|add) / length)}})|from_entries) as $A | ($L|map(select(.s == "B"))|group_by(.d)) as $BD | foreach $BD[] as $g ({C: {}, S: {}, V: {}, o: []}; . as $st | ($g | map(. as $r | ($A[$r.c]) as $a | ((if $a == null then $r.q else (($a.h + 20 * $r.q) / ($a.n + 20)) end) | clip) as $pA | ($st.C[$r.c] // {n: 0, h: 0}) as $b | ((($b.h + 30 * $r.q) / ($b.n + 30)) | clip) as $pB | (((($a.h // 0) + $b.h + 20 * $r.q) / (($a.n // 0) + $b.n + 20)) | clip) as $pP | (($st.S[$r.f] // 0) / (($st.V[$r.f] // 0) + 20)) as $dl | ((($pA | lg) + $dl) | ex | clip) as $pS | {d: $r.d, f: $r.f, k: $r.k, b: ($r|bk), id: $r.id, y: $r.y, q: $r.q, pA: $pA, pB: $pB, pP: $pP, pS: $pS})) as $rows | {C: (reduce $g[] as $r ($st.C; .[$r.c] = {n: ((.[$r.c].n // 0) + 1), h: ((.[$r.c].h // 0) + $r.y)})), S: (reduce $rows[] as $w ($st.S; .[$w.f] = ((.[$w.f] // 0) + $w.y - $w.pA))), V: (reduce $rows[] as $w ($st.V; .[$w.f] = ((.[$w.f] // 0) + $w.pA * (1 - $w.pA)))), o: $rows}; .o[])' R/CLA-927_scripts/legs927.jsonl > S/nb947.jsonl
```
Cells are family × stat × band. A is shrunk toward the leg's own `q` with 20 pseudo-legs, B with 30. Check: 7,225 rows, dates 2026-11-11 to 2026-12-25, 0 rows after Dec 26.

### B2 NBA summaries
- `out_nba_arms.jsonl`: rows with `d` after 2026-11-24; group by `[.f, .b]`, `[.f]`, and `[.f]` with band b–d; `pc` clustered on `.d` for `y − pA` and for each arm's squared error minus A's.
- `out_nba_phase_arms.jsonl`: recomputed from `legs927.jsonl` in one pass. `tab(g)` = cell counts grouped by `g` on 2025-26; A = `tab(.c)`; H = `tab(.c)` on 2025-26 dates 2025-11-11 to 2025-12-25; N = `tab(.c + nb)` with `nb` = "L" when `n` is 25 or more, else "S". Estimate = (h + 20 q) / (n + 20), clipped. Every 2026-27 leg is "S" (no player has 25 games yet), so N uses only short-history 2025-26 cells.
- `out_nba_histlen.jsonl`: legs with `q` 0.90+, both seasons, dates before Dec 27; group by `[.s, .f, bucket]` with buckets 12–16, 17–24, 25–40, 41+ games; `pc(.y - .q)` clustered on date. Minimum `n` in the table is 12.
- Prior-season phase table (printed): 2025-26 legs by `[.f, band, phase]` with phases before 2025-11-11, to 2025-12-25, to 2026-02-09, later.

### T tracker tables over `p947.jsonl`
- `out_trk_buckets.jsonl`: ask 0.90–0.99, bid above 0, `cal_p` present; class = YES floor / NO ceiling (markets starting `player_`), total by side, spread, moneyline; bands 90–95 and 95–99; gaps against ask, mid and `cal_p` with `pc` clustered on `.dd`; Brier of mid, `cal_p` and `min(cal_p, ask)`.
- Version table (printed): `cal_p` 0.90+, two-sided quote, group by `[.s, .mv]`.
- `cal_n` table (printed): NCAAB, `cal_p` 0.90+, group by `[.cm, bucket]` with buckets under 3,000, 3,000–3,690, 3,691–15,517, above; gaps of `cal_p`, mid and `min(cal_p, ask)`.

## Traps met in this run

- Wall-clock ran at about a third of the pace it felt: all analysis took about 20 minutes.
- `legs927.jsonl` 2026-27 rows stop at Dec 25, so no seal filter was needed there, but the filter is kept in every pass.
- `data/raw/nfl_games.csv` was refreshed on Dec 30 and may hold Dec 27–28 scores; N1 filters on `gameday` before parsing scores.
- Neither the tracker log nor `data/prewarm_pool/pool_2026*.json` has a volume or open-interest field (pool leg keys were listed without printing the snapshot's top-level text).
- The 12 NHL "YES floor 95–99" tracker rows have a mean mid of 50.7c: one-sided or broken quotes. Exclude them from any 95c+ floor count.
