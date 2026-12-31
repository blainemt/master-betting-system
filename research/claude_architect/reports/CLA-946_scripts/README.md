# CLA-946 scripts: walk-forward validation of "5. Status at 5:23 PM PT", pass 4

Claude Architect Worker 4, 2026-12-30, 06:28–06:58 AM PT. Research only.

- Every number came from the inline one-line `jq` programs below (`python3` needs approval in this runner). `cla946_status_stamp_v2.py` is **unexecuted**.
- No SQLite database, `-wal`/`-shm` file, parquet or protected app was opened. No network call, order, RFQ, production edit, daemon action or git state change.
- **Holdout:** outcomes only for games dated Dec 26 or earlier. `fx.jsonl` attaches a result only to ticker tokens through `26DEC26`; the forward rows (token after `26DEC26`) have a null result and are used for quotes, clocks and classes only.

Paths (type them in full when pasting; the runner refuses shell variables):
- `GJ` = `research/claude_architect/reports/CLA-837_scripts/gj.jsonl`
- `G781` = `research/claude_architect/reports/CLA-781_scripts/g781.jsonl`
- `FX` = `research/claude_architect/reports/CLA-884_scripts/fx.jsonl`
- `S` = `research/claude_architect/reports/CLA-946_scripts`

Sibling extracts get deleted between sessions. If `GJ`, `G781` or `FX` is gone, rebuild from the sibling README named in the path, or start from `u946.jsonl`, `gm946.jsonl` and `fxu946.jsonl`, which are self-contained.

## Files

| File | Rows | What |
|---|---:|---|
| `u946.jsonl` | 15,994 | Grid units: first observation per rung, side and status bucket at ask 0.80+. `d` slate, `e` game id, `tk`, `side`, `cls`, `st` (`L0_15`, `L15_60`, `L60p`), `m` grid minute, `a` ask, `mid`, `w` width, `y` |
| `t1_cells.jsonl` | 43 | Band × class × status cells (A2) |
| `wf946.jsonl` | 5,797 | Walk-forward test units (A3): `sp` pooled shift, `sa` ask status shift, `sm` mid status shift, `pp`, `ps`, `pms` probabilities, `ntr` training units |
| `t3_quarter.jsonl` | 20 | Quarter cells (A6) |
| `gm946.jsonl` | 940 | Tracker games: `n`, `sr` (legs and residual sum at tight mid 0.85+), `n90`, `sr90`; `eg`, `en`, `es` = games, legs, residual sum of same-slate games that tipped 12,600 s or more earlier; `sg`, `sn`, `ss` = same for the same sport |
| `fxu946.jsonl` | 3,257 | Placed units: `fwd` (ticker token after `26DEC26`), `sd`, `t`, `s`, `g`, `st`, `cls`, `sp`, `a` mean ask, `nt` ticket slots, `y` (pre-holdout only) |
| `fwd_flagged_units.jsonl` | 104 | Forward flagged units, quotes only. sha256 `3ec02f1a68fae1e321b1eee6dc4ddfe9ef6c165cce4b9dc293bb8aa3da4ab1c1` |
| `multiple_testing_ledger.jsonl` | 13 | 12 primary looks plus a summary row |
| `cla946_status_stamp_v2.py` | | Unexecuted prototype |

## Shared definitions

```
def lgt: (. / (1 - .)) | log;
def sg: 1 / (1 + ((0 - .) | exp));
def cl(f): . as $R | ($R | length) as $n | (($R | map(f) | add) / $n) as $m | ($R | group_by(.e) | map((map(f) | add) - (length * $m)) | map(. * .) | add) as $v | ($R | group_by(.e) | length) as $G | [$m, ((($v * $G / ([$G - 1, 1] | max)) | sqrt) / $n)];
```

`cl(f)` returns the mean of `f` and its game-clustered SE. The date-clustered version groups by `.d`. Do not name a jq function `logit`: the runner refuses any program containing the substring `git`.

## Programs

### A1 grid units
```
jq -c -s 'map(select(.ask >= 0.80) | . + {st: (if .m < 15 then "L0_15" elif .m < 60 then "L15_60" else "L60p" end)}) | group_by([.tk, .side, .st]) | map(min_by(.m)) | .[] | {d, e, tk, side, cls, st, m, a: .ask, mid, w, y}' GJ > S/u946.jsonl
```

### A2 frozen status shift cells
Frozen shifts from CLA-180 section 8.3: `L0_15` −0.381, `L15_60` −0.249, `L60p` −0.142.
```
jq -c -s 'def lgt: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def r5: ((. * 100000) | round) / 100000; def cl(f): . as $R | ($R | length) as $n | (($R | map(f) | add) / $n) as $m | ($R | group_by(.e) | map((map(f) | add) - (length * $m)) | map(. * .) | add) as $v | ($R | group_by(.e) | length) as $G | [($m | r5), (((($v * $G / ([$G - 1, 1] | max)) | sqrt) / $n) | r5)]; {"L0_15": (0 - 0.381), "L15_60": (0 - 0.249), "L60p": (0 - 0.142)} as $F | map(. + {pf: (((.a | lgt) + $F[.st]) | sg), bands: (if .a >= 0.96 then ["90+", "96+"] elif .a >= 0.90 then ["90+"] else ["80-90"] end)}) | [.[] | . as $r | $r.bands[] | . as $b | ($r + {band: $b}), ($r + {band: $b, cls: "ALL"})] | group_by([.band, .cls, .st]) | map({band: .[0].band, cls: .[0].cls, st: .[0].st, n: length, games: (map(.e) | unique | length), hit: (((map(.y) | add) / length) | r5), ask: (((map(.a) | add) / length) | r5), mid: (((map(.mid) | add) / length) | r5), gap_ask: cl(.y - .a), gap_mid: cl(.y - .mid), gap_frozen: cl(.y - .pf), b_ask: (((map((.y - .a) * (.y - .a)) | add) / length) | r5), dB_frozen: cl(((.y - .pf) * (.y - .pf)) - ((.y - .a) * (.y - .a))), dB_mid: cl(((.y - .mid) * (.y - .mid)) - ((.y - .a) * (.y - .a)))}) | .[]' S/u946.jsonl > S/t1_cells.jsonl
```
Check: band 90+, class ALL, `L0_15`: n 2,184, hit 0.93452, ask 0.94372, gap_ask [−0.0092, 0.01044], dB_frozen [0.00027, 0.00053].

### A3 expanding-window walk-forward (ask 0.90+, test from the sixth slate, 200 pseudo-legs)
```
jq -c -s 'def lgt: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); map(select(.a >= 0.90)) as $U | ($U | map(.d) | unique) as $D | [range(5; $D | length) as $i | $D[$i] as $dt | ($U | map(select(.d < $dt))) as $T | (($T | map(.y) | add) / ($T | length)) as $ph | (($T | map(.a) | add) / ($T | length)) as $pa | (($T | map(.mid) | add) / ($T | length)) as $pm | (($ph | lgt) - ($pa | lgt)) as $sp | ($T | group_by(.st) | map({key: .[0].st, value: {sa: (((((map(.y) | add) + 200 * $ph) / (length + 200)) | lgt) - ((((map(.a) | add) + 200 * $pa) / (length + 200)) | lgt)), sm: (((((map(.y) | add) + 200 * $ph) / (length + 200)) | lgt) - ((((map(.mid) | add) + 200 * $pm) / (length + 200)) | lgt))}}) | from_entries) as $S | $U[] | select(.d == $dt) | . + {ntr: ($T | length), sp: $sp, sa: $S[.st].sa, sm: $S[.st].sm, pp: (((.a | lgt) + $sp) | sg), ps: (((.a | lgt) + $S[.st].sa) | sg), pms: (((.mid | lgt) + $S[.st].sm) | sg)}] | .[]' S/u946.jsonl > S/wf946.jsonl
```
Summary pass: Brier of `a`, `mid`, `pp`, `ps`, `pms`; paired differences through `cl(...)`. Check: n 5,797, 83 games, 10 slates; Brier ask 0.04937, status 0.04960; status − ask [0.00023, 0.00014].

### A4 top-16 selection per test slate
```
jq -c -s 'def r4: ((. * 10000) | round) / 10000; def top(f): group_by(.d) | map(sort_by([(0 - f), .tk, .side]) | .[0:16]) | {dates: length, legs: (map(length) | add), hits: (map(map(.y) | add) | add), first_hour: (map(map(select(.st != "L60p")) | length) | add), ask_sum: ((map(map(.a) | add) | add) | r4)}; {by_ask: top(.a), by_status_p: top(.ps), by_mid: top(.mid), by_mid_status: top(.pms)}' S/wf946.jsonl
```
Check: hits 158, 158, 159, 160; first-hour picks 74, 1, 65, 2.

### A5 width split (ask 0.90+)
```
jq -c -s 'def r4: ((. * 10000) | round) / 10000; def cl(f): . as $R | ($R | length) as $n | (($R | map(f) | add) / $n) as $m | ($R | group_by(.e) | map((map(f) | add) - (length * $m)) | map(. * .) | add) as $v | ($R | group_by(.e) | length) as $G | [($m | r4), (((($v * $G / ([$G - 1, 1] | max)) | sqrt) / $n) | r4)]; map(select(.a >= 0.90) | . + {wd: (if .w < 0.015 then "w1" elif .w < 0.045 then "w2_4" else "w5p" end), fh: (if .st == "L60p" then "later" else "first_hour" end)}) | group_by([.fh, .wd]) | map({fh: .[0].fh, wd: .[0].wd, n: length, games: (map(.e) | unique | length), hit: (((map(.y) | add) / length) | r4), ask: (((map(.a) | add) / length) | r4), mid: (((map(.mid) | add) / length) | r4), gap_ask: cl(.y - .a), gap_mid: cl(.y - .mid)}) | .[]' S/u946.jsonl
```
Check: later, `w5p`: n 109, 48 games, hit 0.8349, ask 0.945, gap_ask [−0.1102, 0.0349].

### A6 actual quarter (game clock `el` seconds; first observation per rung, side and quarter, ask 0.90+)
```
jq -c -s 'def r4: ((. * 10000) | round) / 10000; def cl(f): . as $R | ($R | length) as $n | (($R | map(f) | add) / $n) as $m | ($R | group_by(.e) | map((map(f) | add) - (length * $m)) | map(. * .) | add) as $v | ($R | group_by(.e) | length) as $G | [($m | r4), (((($v * $G / ([$G - 1, 1] | max)) | sqrt) / $n) | r4)]; map(select(.ask >= 0.90 and .el != null) | . + {q: (if .el < 720 then "Q1" elif .el < 1440 then "Q2" elif .el < 2160 then "Q3" else "Q4" end), grp: (if .side == "NO" then "LINE_NO" else "LINE_YES" end), half: (if .d < "2026-12-19" then "H1" else "H2" end)}) | group_by([.tk, .side, .q]) | map(min_by(.m)) | [.[] | ., (. + {grp: "ALL"}), (. + {grp: ("ALL_" + .half)})] | group_by([.grp, .q]) | map({grp: .[0].grp, q: .[0].q, n: length, games: (map(.e) | unique | length), hit: (((map(.y) | add) / length) | r4), ask: (((map(.ask) | add) / length) | r4), mid: (((map(.mid) | add) / length) | r4), gap_ask: cl(.y - .ask), gap_mid: cl(.y - .mid)}) | .[]' GJ > S/t3_quarter.jsonl
```
Clock check used in the report: at grid minute 0 the game clock is 0 on 2,742 of 3,484 rows; at minute 5 the median is 172 s.

### A7 by slate, date-clustered intervals, leave-one-slate-out
```
jq -c -s 'def r4: ((. * 10000) | round) / 10000; def dc(sel; f): map(select(sel)) as $R | ($R | length) as $n | (($R | map(f) | add) / $n) as $m | ($R | group_by(.d) | map({s: (map(f) | add), k: length})) as $C | ($C | length) as $G | ($C | map((.s - (.k * $m)) | . * .) | add) as $v | ((($v * $G / ($G - 1)) | sqrt) / $n) as $se | {n: $n, gap: ($m | r4), se_date: ($se | r4), lo: (($m - (1.96 * $se)) | r4), hi: (($m + (1.96 * $se)) | r4), neg_dates: ($C | map(select(.s < 0)) | length), lodo: ($C | map((((($m * $n) - .s) / ($n - .k)) | r4)) | [min, max])}; {fh90_ask: dc(.a >= 0.90 and .st != "L60p"; .y - .a), fh90_mid: dc(.a >= 0.90 and .st != "L60p"; .y - .mid), fh90_ex23: dc(.a >= 0.90 and .st != "L60p" and .d != "2026-12-23"; .y - .a), live96_ask: dc(.a >= 0.96; .y - .a), live96_mid: dc(.a >= 0.96; .y - .mid), wide90_ask: dc(.a >= 0.90 and .w > 0.045; .y - .a), wide90_mid: dc(.a >= 0.90 and .w > 0.045; .y - .mid)}' S/u946.jsonl
```
A cell that holds one slate divides by zero (`$G - 1`); do not pass a single-date selector. Check: `fh90_ask` n 4,560, gap −0.0065, se_date 0.0125, 6 negative slates, range [−0.011, 0.0048]; `wide90_ask` n 126, gap −0.1019, se_date 0.029.

### S1 tracker game table with the running residual of finished games
```
jq -c -s 'map(select(.m != null and .w != null and .w <= 5 and .m >= 0.85 and .m < 1)) | group_by([.s, .g]) | map({s: .[0].s, g: .[0].g, d: .[0].d, tip: .[0].tip, n: length, sr: (map(.y - .m) | add), n90: (map(select(.m >= 0.90)) | length), sr90: ((map(select(.m >= 0.90) | (.y - .m)) | add) // 0)}) | group_by(.d) | map(. as $G | $G[] | . as $t | ($G | map(select(.tip + 12600 <= $t.tip))) as $E | ($E | map(select(.s == $t.s))) as $ES | $t + {eg: ($E | length), en: (($E | map(.n) | add) // 0), es: (($E | map(.sr) | add) // 0), sg: ($ES | length), sn: (($ES | map(.n) | add) // 0), ss: (($ES | map(.sr) | add) // 0)}) | .[]' G781 > S/gm946.jsonl
```

### S2 regression of later-game residuals on the running residual (slate-clustered)
Rows `{d, s, n, sr, x}` with `x = es / en` (requires `en >= 50`) or `ss / sn` (requires `sn >= 30`); for the 0.90+ targets use `n90`, `sr90`.
```
def reg: . as $R | ($R | map(.n) | add) as $N | (($R | map(.sr) | add) / $N) as $yb | (($R | map(.n * .x) | add) / $N) as $xb | ($R | map(.n * ((.x - $xb) * (.x - $xb))) | add) as $sxx | ($R | map((.x - $xb) * (.sr - (.n * $yb))) | add) as $sxy | ($sxy / $sxx) as $b | ($R | group_by(.d) | map(map((.x - $xb) * ((.sr - (.n * $yb)) - ($b * .n * (.x - $xb)))) | add) | map(. * .) | add) as $v | ($R | map(.d) | unique | length) as $D | {games: ($R | length), dates: $D, legs: $N, b: $b, se: ((($v * $D / ($D - 1)) | sqrt) / $sxx)};
```
Check: any sport, 0.90+: 272 games, 14 slates, 3,243 legs, b −0.0963, se 0.1061.

### S3 walk-forward of `p = mid + k·x` (game-level sums are enough: ΔBrier per game = −2·k·x·sr + k²·x²·n)
```
def slope: . as $R | ($R | map(.n) | add) as $N | (($R | map(.sr) | add) / $N) as $yb | (($R | map(.n * .x) | add) / $N) as $xb | ($R | map(.n * ((.x - $xb) * (.x - $xb))) | add) as $sxx | ($R | map((.x - $xb) * (.sr - (.n * $yb))) | add) as $sxy | ($sxy / $sxx);
def wf: . as $V | ($V | map(.d) | unique) as $D | [range(5; $D | length) as $i | $D[$i] as $dt | ($V | map(select(.d < $dt)) | slope) as $k | ($V | map(select(.d == $dt))) as $T | {d: $dt, k: $k, n: ($T | map(.n) | add), c: ($T | map(((0 - 2) * $k * .x * .sr) + ($k * $k * .x * .x * .n)) | add)}] | . as $W | ($W | map(.n) | add) as $N | (($W | map(.c) | add) / $N) as $m | ($W | length) as $G | ($W | map((.c - (.n * $m)) | . * .) | add) as $v | {test_dates: $G, test_legs: $N, dBrier: $m, se_date: ((($v * $G / ($G - 1)) | sqrt) / $N), dates_better: ($W | map(select(.c < 0)) | length)};
```
Check: any sport, 0.90+: 9 slates, 2,431 legs, dBrier 0.0001, se 0.0001, 4 slates better. Clipping to [0, 1] is ignored; with `|k·x|` under 0.03 it never binds at these mids.

### S4 literal 5:23 PM split
`tip` in `g781` is Pacific wall clock read as UTC, so `tip % 86400` is seconds after midnight PT. Early = tipped by 14:23 (`tod < 51781`); late = tipping after 17:53 (`tod > 64379`). Slates with 50+ legs on each side: 7; correlation −0.2685.

### F1 placed units with status (clock = pool start, which is tip + 10 min on NBA legs)
```
jq -c -s 'def st: if .lead == null then "UNKNOWN" elif .lead >= 360 then "PRE_6H_PLUS" elif .lead >= 15 then "PRE" elif .lead >= 0 then "PRE_LAST_15MIN" elif (.lead + 15) >= 0 then "LIVE_0_15MIN" elif (.lead + 60) >= 0 then "LIVE_15_60MIN" else "LIVE_60MIN_PLUS" end; map(select(.a != null) | . + {st: st, fwd: (.tok > "26DEC26"), spn: ((.sp // "unk") | ascii_downcase)}) | group_by([.fwd, .sd, .t, .s, .st]) | map({fwd: .[0].fwd, sd: .[0].sd, t: .[0].t, s: .[0].s, g: .[0].g, st: .[0].st, cls: .[0].cls, sp: .[0].spn, a: ((map(.a) | add) / length), nt: length, y: .[0].y}) | .[]' FX > S/fxu946.jsonl
```
The string comparison `.tok > "26DEC26"` is valid only inside December 2026; replace it with a parsed date before reusing it in January.

### F2 forward flagged list (quotes only)
```
jq -c -s 'def lgt: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def r4: ((. * 10000) | round) / 10000; {"LIVE_0_15MIN": 0.381, "LIVE_15_60MIN": 0.249, "LIVE_60MIN_PLUS": 0.142} as $F | map(select(.fwd and .a < 1 and (((.st == "LIVE_0_15MIN" or .st == "LIVE_15_60MIN") and .a >= 0.80) or (.st == "LIVE_60MIN_PLUS" and .a >= 0.96))) | {sd, t, s, st, cls, sp, a: (.a | r4), nt, p_frozen: ((((.a | lgt) - $F[.st]) | sg) | r4), flags: ([(if (.st != "LIVE_60MIN_PLUS" and .a >= 0.80) then "INPLAY_FIRST_HOUR" else empty end), (if .a >= 0.96 then "INPLAY_96_PLUS" else empty end)])}) | .[]' S/fxu946.jsonl > S/fwd_flagged_units.jsonl
```
Check: 104 units; 91 first-hour at 0.80+, 71 at 0.90+, 31 at 0.96+; expected hits at 0.90+ 66.66 (ask) and 65.54 (frozen).

### L1 ledger counts
```
cat research/claude_architect/reports/*/multiple_testing_ledger.jsonl | jq -c -s 'def mx: [.t, .z, .best_t, .best_z, .max_abs_t, .max_abs_z, .wf_t, .largest_abs_z, .best_abs_t, .best_abs_z, .t_date, .z_game] | map(select(type == "number")) | map(if . < 0 then 0 - . else . end) | max; map(. + {ax: mx, pr: ((.promoted == true) or (.promote == true) or (.promotable == true))}) | {rows: length, with_stat: (map(select(.ax != null)) | length), ge2: (map(select(.ax != null and .ax >= 2)) | length), ge3: (map(select(.ax != null and .ax >= 3)) | length), promoted_true: (map(select(.pr)) | length), promoted_false: (map(select(.promoted == false)) | length)}'
```
At 6:40 AM PT: 161 files, 2,111 rows, 846 with a statistic, 266 at 2+, 111 at 3+, 0 promoted. Other workers append to these ledgers, so the counts drift upward.

## Traps met

- A jq object value written as `(X / Y * 10000) | round) / 10000` inside `{...}` fails to compile ("unexpected /"); wrap the rounding in a `def`.
- `[0, 5, 10] | map(. as $m0 | {m: $m0}) as $M | . as $A` rebinds `.` to the list, not the data; bind the data first.
- The grid's minute 0 is about the actual tip, not the scheduled start (pass 1's convention). State which clock a "first hour" uses.
- `fx.jsonl` sport labels come in two cases (`NBA`, `nba`); lower-case them before grouping.
- My sense of elapsed time ran about three times too fast again: all analysis took 19 minutes of wall clock.
