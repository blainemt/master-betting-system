# CLA-127 helper files and programs

Read-only against repo data; writes only into this folder. Run from the repo root. Every `jq` program is one line with no apostrophes, because the parallel runner refuses Python, DuckDB, `jq -f` and multi-line programs. Where Python is available, port these; the logic is the specification. `D` below stands for `research/claude_architect/reports`.

## Inputs

- `data/raw/nfl_week_2020..2025.csv`, `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` (nflverse weekly player rows).
- `D/CLA-086_scripts/nfl_feat.jsonl` (game table: closing spread `sp` positive = home favoured, total `tl`, starter ids `hq`/`aq`, scores) and `nfl_wf_legs.jsonl` (tail-leg classes and outcomes).
- `D/CLA-118_scripts/j.jsonl` (WR/TE rung outcomes `y[0..6]` and walk-forward probabilities `p2[0..6]`; rungs 15/25/40/50/75/100/125 yards and 2/3/4/5/6/8/10 receptions).
- `data/_guardian_paid_feeds/pff/2026-12-26/passing_summary.csv` (definition and leak check only).
- `research/loss_autopsy/legs_all.jsonl` (placed Kalshi ticket-legs), `D/CLA-088_scripts/legs_u.jsonl` (Dabble legs).

## Outputs

| File | Rows | Fields |
|---|---:|---|
| `qb.jsonl` | 4,392 | QB game rows: `pid, nm, s, w, st, g, tm, opp, cmp, att, py, td, it, sk, pay` (air yards), `epa, cpoe`. Written by an earlier attempt; checksums match `qbr.jsonl` filtered to `pos == "QB"` |
| `qbr.jsonl` | 4,678 | Same fields plus `pos`, every passer with an attempt (program A) |
| `tg.jsonl` | 3,834 | Row 1 `{kind:"lg", lg:{inc, intr, ypa}}` (2020–2021 league rates). Then one row per team-game: `g, s, w, gt, t` (season×100+week), `tm, opp, home, sp, tl, itt` (implied team total), `roof, wind, sc, osc, qs` (listed starter id), `eqb` (previous game primary passer), `qb` (this game primary passer), `ok` (`eqb == qs`), `x` (starter line: `cmp, att, py, td, it, cpoe, miss`), `tt` (team passing totals), `a` / `e` (as-of window for actual / expected starter: `ha` attempts, `ng`, `inacc`, `incomp`, `rawinc`, `adot`, `intr`, `ypa`, `mpy`, `matt`, `mcmp`, `mtd`, `mit`; null under 80 attempts), `f` (leaky full-season `inacc`, `incomp`) |
| `q1_qb_legs.jsonl` | 17 | Per rung: `n, C, hit, pb, br`, `ft[5]` = features `[a.inacc, a.incomp, e.inacc, f.inacc (leaky), worst-decile flag]` each `{d1e4, t, cs}`, `s90` (legs with baseline p at 0.90+: `n, hit, pb`, `bk` by accuracy third, `fl` flagged), `allb`, `allfl` |
| `r1_recv_legs.jsonl` | 14 | Per market and rung `j`: `ft[6]` = `[e.inacc, a.inacc, a.incomp, a.inacc × receiver depth, f.inacc (leaky), flag]`; `yes90` / `no90` with `bk` = accurate, middle, inaccurate, no-history |
| `g1_game_tail_legs.jsonl` | 23 | Game tails against the pooled CLA-086 probability (superseded) |
| `g1b_game_tail_legs_controlled.jsonl` | 11 | Game tails with total and spread controls: `ft[5]` = `[g_inacc, g_worse, d_inacc (favourite − underdog), g_incomp, g_nohist]`, `bk`, `h1` (2022–2023), `h2` (2024–2026), `btl` / `bsp` baseline slopes by fold |
| `g2_team_total_legs.jsonl` | 5 | Team-total tails: `ft[6]` = `[a.inacc, a.incomp, e.inacc, f.inacc, flag, nohist]` |
| `tgq.jsonl`, `e1_recv_addon.jsonl` | — | From the earlier attempt, undocumented, not used |

`d1e4` = (Brier baseline − Brier with feature) × 10⁴; positive is better. `t` is week-clustered: `SE = sqrt(C/(C−1) · Σ_c (S_c − n_c·m)²) / N`. Bucket arrays are `[n, hit rate, mean baseline probability]`.

## A. Passer rows (`qbr.jsonl`)

```
cat data/raw/nfl_week_2020.csv data/raw/nfl_week_2021.csv data/raw/nfl_week_2022.csv data/raw/nfl_week_2023.csv data/raw/nfl_week_2024.csv data/raw/nfl_week_2025.csv data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv | jq -R -c 'def n(i): (.[i] | if . == "" or . == "NA" or . == null then 0 else tonumber end); gsub("\"[^\"]*\"";"") | split(",") | select(.[0] != "player_id") | select((.[13] | if . == "" or . == "NA" then 0 else tonumber end) > 0) | {pid: .[0], nm: .[2], pos: .[3], s: n(6), w: n(7), st: .[8], g: .[9], tm: .[10], opp: .[11], cmp: n(12), att: n(13), py: n(14), td: n(15), it: n(16), sk: n(17), pay: n(21), epa: n(24), cpoe: (.[25] | if . == "" or . == "NA" or . == null then null else tonumber end)}' > D/CLA-127_scripts/qbr.jsonl
```

## B. Team-game table (`tg.jsonl`)

```
cat D/CLA-127_scripts/qb.jsonl D/CLA-086_scripts/nfl_feat.jsonl | jq -s -c 'def sm(f): map(f) | add // 0; (map(select(.pid != null and .att > 0) | . + {t: (.s * 100 + .w)})) as $Q | (map(select(.hq != null and .s >= 2020))) as $G | ($Q | map(select(.s <= 2021)) | {inc: (1 - (sm(.cmp) / sm(.att))), intr: (sm(.it) / sm(.att)), ypa: (sm(.py) / sm(.att))}) as $LG | ($Q | group_by(.pid) | map({key: .[0].pid, value: sort_by(.t)}) | from_entries) as $QH | (reduce $Q[] as $r ({}; .[$r.g + "|" + $r.pid] = $r)) as $QG | ($Q | group_by(.g + "|" + .tm) | map({key: (.[0].g + "|" + .[0].tm), value: {t: .[0].t, tm: .[0].tm, st: .[0].st, qb: (max_by(.att).pid), tatt: sm(.att), tcmp: sm(.cmp), tpy: sm(.py), ttd: sm(.td), tint: sm(.it), tsk: sm(.sk)}}) | from_entries) as $TG | ($TG | to_entries | map(.value + {k: .key}) | group_by(.tm) | map(sort_by(.t) | . as $a | range(1; length) as $i | {key: $a[$i].k, value: $a[$i - 1].qb}) | from_entries) as $PREV | def win($pid; $t; $s): ($QH[$pid // "none"] // [] | map(select(.t < $t and .s >= $s - 1 and .att >= 10)) | .[-8:]) as $h | ($h | sm(.att)) as $ha | if $ha >= 80 then {ha: $ha, ng: ($h | length), inacc: (0 - (($h | sm((.cpoe // 0) * .att)) / ($ha + 150))), incomp: ((($ha - ($h | sm(.cmp))) + 150 * $LG.inc) / ($ha + 150)), rawinc: (1 - (($h | sm(.cmp)) / $ha)), adot: (($h | sm(.pay)) / $ha), intr: ((($h | sm(.it)) + 300 * $LG.intr) / ($ha + 300)), ypa: (($h | sm(.py)) / $ha), mpy: (($h | sm(.py)) / ($h | length)), matt: ($ha / ($h | length)), mcmp: (($h | sm(.cmp)) / ($h | length)), mtd: (($h | sm(.td)) / ($h | length)), mit: (($h | sm(.it)) / ($h | length))} else null end; def leak($pid; $s): ($QH[$pid // "none"] // [] | map(select(.s == $s))) as $h | ($h | sm(.att)) as $ha | if $ha >= 80 then {inacc: (0 - (($h | sm((.cpoe // 0) * .att)) / ($ha + 150))), incomp: ((($ha - ($h | sm(.cmp))) + 150 * $LG.inc) / ($ha + 150)), ha: $ha} else null end; ({kind: "lg", lg: $LG}), ($G[] | . as $r | ({tm: .h, opp: .a, qs: .hq, home: 1, itt: ((.tl + .sp) / 2), sc: .hs, osc: .as}, {tm: .a, opp: .h, qs: .aq, home: 0, itt: ((.tl - .sp) / 2), sc: .as, osc: .hs}) | . as $x | ($r.g + "|" + $x.tm) as $k | $TG[$k] as $tg | select($tg != null) | $PREV[$k] as $eqb | ($QG[$r.g + "|" + ($x.qs // "none")] // {cmp: 0, att: 0, py: 0, td: 0, it: 0, cpoe: null, miss: 1}) as $ln | {g: $r.g, s: $r.s, w: $r.w, gt: $r.gt, t: $tg.t, tm: $x.tm, opp: $x.opp, home: $x.home, sp: $r.sp, tl: $r.tl, itt: $x.itt, roof: $r.roof, wind: $r.wind, sc: $x.sc, osc: $x.osc, qs: $x.qs, eqb: $eqb, qb: $tg.qb, ok: (if $eqb == $x.qs then 1 else 0 end), x: {cmp: $ln.cmp, att: $ln.att, py: $ln.py, td: $ln.td, it: $ln.it, cpoe: $ln.cpoe, miss: ($ln.miss // 0)}, tt: {att: $tg.tatt, cmp: $tg.tcmp, py: $tg.tpy, td: $tg.ttd, it: $tg.tint}, a: win($x.qs; $tg.t; $r.s), e: win($eqb; $tg.t; $r.s), f: leak($x.qs; $r.s)})' > D/CLA-127_scripts/tg.jsonl
```

Point-in-time guards: `win` keeps only `.t < $t`; `leak` is deliberately not point-in-time and exists only as the canary.

## C. Quarterback legs (`q1_qb_legs.jsonl`, report §6.1)

```
jq -s -c 'def sg: 1 / (1 + ((0 - .) | exp)); def sm(f): map(f) | add // 0; def r3: if . == null then null else (. * 1000 | round / 1000) end; def msd: if length < 2 then [0, 1] else (add / length) as $m | [$m, ((map((. - $m) * (. - $m)) | add / length) | sqrt)] end; def solve($H; $g): ($g | length) as $d | (reduce range(0; $d) as $i ([range(0; $d) as $r | $H[$r] + [$g[$r]]]; . as $M | $M[$i][$i] as $pv | [range(0; $d) as $r | if $r == $i then ($M[$i] | map(. / $pv)) else ($M[$r][$i] / $pv) as $f | [range(0; $d + 1) as $c | $M[$r][$c] - $f * $M[$i][$c]] end])) | map(.[$d]); def fit3($T): reduce range(0; 7) as $it ([0, 0, 0]; . as $b | ($T | reduce .[] as $r ({g: [0, 0, 0], H: [[0.01, 0, 0], [0, 0.01, 0], [0, 0, 0.01]]}; . as $st | $r.x as $x | (($b[0] * $x[0] + $b[1] * $x[1] + $b[2] * $x[2]) | sg) as $p | ($p * (1 - $p)) as $q | ($r.y - $p) as $e | {g: [range(0; 3) as $i | $st.g[$i] + $e * $x[$i]], H: [range(0; 3) as $i | [range(0; 3) as $j | $st.H[$i][$j] + $q * $x[$i] * $x[$j]]]})) as $s | solve($s.H; $s.g) as $dl | [range(0; 3) as $i | $b[$i] + $dl[$i]]); [{m:"py",ty:"F",k:150},{m:"py",ty:"F",k:175},{m:"py",ty:"F",k:200},{m:"py",ty:"C",k:275},{m:"py",ty:"C",k:300},{m:"py",ty:"C",k:325},{m:"cmp",ty:"F",k:14},{m:"cmp",ty:"F",k:16},{m:"cmp",ty:"F",k:18},{m:"cmp",ty:"C",k:26},{m:"cmp",ty:"C",k:28},{m:"cmp",ty:"C",k:30},{m:"td",ty:"F",k:1},{m:"td",ty:"C",k:3},{m:"td",ty:"C",k:4},{m:"it",ty:"C",k:2},{m:"it",ty:"C",k:3}] as $LEGS | {py: "mpy", cmp: "mcmp", td: "mtd", it: "mit"} as $MK | (map(select(.kind == null and .gt == "REG" and .a != null and .itt != null))) as $D | [ (2022, 2023, 2024, 2025, 2026) as $S | ($D | map(select(.s < $S))) as $tr0 | ($D | map(select(.s == $S))) as $te0 | ($tr0 | map(.a.inacc) | sort) as $sv | $sv[(($sv | length) / 3 | floor)] as $c1 | $sv[(2 * ($sv | length) / 3 | floor)] as $c2 | $sv[(($sv | length) * 0.9 | floor)] as $c9 | [($tr0 | map(.a.inacc) | msd), ($tr0 | map(.a.incomp) | msd), ($tr0 | map(select(.e != null) | .e.inacc) | msd), ($tr0 | map(select(.f != null) | .f.inacc) | msd)] as $FS | ($tr0 | map(.itt) | msd) as $IS | def fv: [((.a.inacc - $FS[0][0]) / $FS[0][1]), ((.a.incomp - $FS[1][0]) / $FS[1][1]), (if .e != null then ((.e.inacc - $FS[2][0]) / $FS[2][1]) else 0 end), (if .f != null then ((.f.inacc - $FS[3][0]) / $FS[3][1]) else 0 end), (if .a.inacc >= $c9 then 1 else 0 end)]; def bk: if .a.inacc < $c1 then 0 elif .a.inacc < $c2 then 1 else 2 end; range(0; $LEGS | length) as $li | $LEGS[$li] as $L | $MK[$L.m] as $mk | ($tr0 | map(.a[$mk]) | msd) as $MS | def xr: [1, ((.a[$mk] - $MS[0]) / $MS[1]), ((.itt - $IS[0]) / $IS[1])]; def yy: (if $L.ty == "F" then (if .x[$L.m] >= $L.k then 1 else 0 end) else (if .x[$L.m] < $L.k then 1 else 0 end) end); ($tr0 | map({x: xr, y: yy, v: fv})) as $T | fit3($T) as $b | ($T | map(. + {o: ($b[0] + $b[1] * .x[1] + $b[2] * .x[2])})) as $TO | [range(0; 5) as $fi | reduce range(0; 6) as $it (0; . as $c | ($TO | reduce .[] as $r ([0, 0]; $r.v[$fi] as $x | (($r.o + $c * $x) | sg) as $p | [.[0] + ($r.y - $p) * $x, .[1] + $p * (1 - $p) * $x * $x])) as $g | $c + ($g[0] / ($g[1] + 0.000001)))] as $cs | {S: $S, li: $li, cs: $cs, rows: ($te0 | map(. as $r | xr as $x | ($b[0] + $b[1] * $x[1] + $b[2] * $x[2]) as $o | ($o | sg) as $pb | yy as $y | fv as $v | {w: $r.t, y: $y, pb: $pb, bk: ($r | bk), fl: $v[4], d: [range(0; 5) as $fi | (($o + $cs[$fi] * $v[$fi]) | sg) as $pf | (($pb - $y) * ($pb - $y) - ($pf - $y) * ($pf - $y))]}))} ] as $F | $F | group_by(.li) | map(. as $G | $LEGS[$G[0].li] as $L | ($G | map(.rows[])) as $R | ($R | length) as $N | ($R | group_by(.w)) as $W | ($W | length) as $C | {leg: ($L.m + "_" + $L.ty + ($L.k | tostring)), n: $N, C: $C, hit: (($R | sm(.y)) / $N | r3), pb: (($R | sm(.pb)) / $N | r3), br: (($R | sm((.pb - .y) * (.pb - .y))) / $N * 100000 | round / 100000), ft: [range(0; 5) as $fi | (($R | sm(.d[$fi])) / $N) as $m | ((($C / ($C - 1)) * ($W | map((sm(.d[$fi]) - length * $m) | . * .) | add) | sqrt) / $N) as $se | {d1e4: ($m * 1000000 | round / 100), t: (if $se > 0 then ($m / $se * 100 | round / 100) else null end), cs: ($G | sort_by(.S) | map(.cs[$fi] * 100 | round / 100))}], s90: ($R | map(select(.pb >= 0.9)) | {n: length, hit: (if length > 0 then (sm(.y) / length | r3) else null end), pb: (if length > 0 then (sm(.pb) / length | r3) else null end), bk: [range(0; 3) as $b | map(select(.bk == $b)) | [length, (if length > 0 then (sm(.y) / length | r3) else null end), (if length > 0 then (sm(.pb) / length | r3) else null end)]], fl: (map(select(.fl == 1)) | [length, (if length > 0 then (sm(.y) / length | r3) else null end), (if length > 0 then (sm(.pb) / length | r3) else null end)])}), allb: [range(0; 3) as $b | ($R | map(select(.bk == $b))) | [length, (sm(.y) / length | r3), (sm(.pb) / length | r3)]], allfl: ($R | map(select(.fl == 1)) | [length, (sm(.y) / length | r3), (sm(.pb) / length | r3)])}) | .[]' D/CLA-127_scripts/tg.jsonl > D/CLA-127_scripts/q1_qb_legs.jsonl
```

Method: `fit3` is a three-parameter logistic (intercept, own last-8 mean of the stat, implied team total) fitted by seven Newton steps with a 0.01 ridge on the Hessian. Each feature coefficient is then a one-dimensional Newton fit with the baseline score as offset. `F` rungs are YES at or above `k`; `C` rungs are NO (stat below `k`).

**Sensitivity run (report §6.1 bucket table).** Same program with `and .x.miss == 0` added to the `$D` filter, features reduced to `[a.inacc, a.incomp, flag]`, and the fold cuts printed first. It was printed to the screen, not saved. The 45 dropped rows are listed starters with no passing row.

## D. Receiver legs (`r1_recv_legs.jsonl`, report §6.2)

Same skeleton. Differences from C:

- Input `cat D/CLA-127_scripts/tg.jsonl D/CLA-118_scripts/j.jsonl | jq -s -c`; team-game rows are those with `.tt != null`, joined to receiver rows on `g + "|" + tm`.
- Folds 2023–2026; loop `("recy", "rec") as $MK` and `range(0; 7) as $j`.
- Baseline: two-parameter recalibration of the CLA-081 probability, `sg(a + b · L)` with `L = log(p2/(1 − p2))` after clipping `p2` to [0.002, 0.998], eight Newton steps from `[0, 1]`.
- Features: `[e.inacc, a.inacc, a.incomp, a.inacc × z(receiver depth of target .z.adot), f.inacc, flag]`; a null window contributes 0.
- Buckets: 0/1/2 by actual-starter `inacc` third, 3 when the starter has no window.
- `yes90` = rows with recalibrated p at 0.90 or above; `no90` = rows with p at 0.10 or below, reported on the NO side.

## E. Game tails with controls (`g1b_game_tail_legs_controlled.jsonl`, report §6.3)

Same skeleton. Differences from C:

- Input `cat D/CLA-127_scripts/tg.jsonl D/CLA-086_scripts/nfl_wf_legs.jsonl | jq -s -c`; a game map is built from the two team rows (`hin`, `ain` = home and away starter `inacc`; `hic`, `aic` = `incomp`; `sp`, `tl`, `t`).
- Rows: tail legs with `s >= 2020`, classes not starting with `SD`, joined on `g`.
- Game features: `gin = (hin + ain)/2`, `gmax = max`, `dq = favourite − underdog` (home is the favourite when `sp >= 0`), `ginc` likewise for `incomp`, `nh` = number of starters with no window. All but `nh` are null unless both starters have a window.
- Baseline `fit3` on `[1, z(tl), z(|sp|)]`, one model per class and fold.
- Output adds `h1` (test seasons through 2023) and `h2` (2024 onward) bucket tables.

`g1_game_tail_legs.jsonl` is the earlier version whose baseline was the pooled `p0` from CLA-086 plus a fitted intercept; it ignores the closing total and is kept only to show why the control matters.

## F. Team-total tails (`g2_team_total_legs.jsonl`)

Program C with: rows `gt == "REG"` and `sp`, `tl`, `sc` present (no window required); legs `C` at 10.5, 13.5, 17.5 (`sc < itt + k`) and `F` at 10.5, 13.5 (`sc > itt − k`); baseline `[1, z(itt), z(|sp|)]`; features `[a.inacc, a.incomp, e.inacc, f.inacc, flag, nohist]` with nulls as 0; four buckets.

## G. Small passes (printed, not saved)

- **Persistence and coverage (§4):** Pearson correlations over `tg.jsonl` rows with a window and 15+ attempts between `a.inacc` and `0 − x.cpoe`, `a.incomp` and `1 − x.cmp/x.att`, and the leaky `f.inacc`.
- **PFF comparison (§4):** `cat passing_summary.csv qb.jsonl tg.jsonl | jq -R -s`; PFF columns 0 (player), 5 (`accuracy_percent`), 6 (`aimed_passes`), 7 (`attempts`); joined on display name; 150+ PFF attempts.
- **No-history receivers (§6.4):** over `j.jsonl` rows whose team-game has `a == null`: mean of `p2[j] − y[j]` per rung with the week-clustered error.
- **Real legs (§6.5):** `grep -h -E "KXNFLPASSYDS|KXNFLPASSTDS" research/loss_autopsy/legs_all.jsonl | jq -s` grouped by ticker and side.

## Runner notes

- A pass that redirects to a file prints nothing; read it with `cat` in the next call or print to the screen instead.
- `jq` allows `def` after `as` bindings inside a pipeline, so fold-specific closures (`fv`, `bk`, `xr`, `yy`) can capture training constants.
- Five heavy passes in parallel each finished in under a minute.
