# CLA-961 scripts: walk-forward validation, reverse-engineered top traders (pass 4)

Report: `research/claude_architect/reports/cla-961_walk_forward_validation_reverse_engineered_top_traders.md`

Claude Architect Worker 8, 2026-12-30, from 07:12 AM PT. Research and shadow only.

- Every number came from inline single-line `jq` programs run with absolute paths (`python3 -c` needs approval in this runner). `cla961_top_trader_audit_shadow.py` is **unexecuted**.
- No SQLite database, `-wal`/`-shm` file, parquet or protected app was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command.
- **Holdout.** The graded panels end 2026-12-26 (period markets) and 2026-09-27 (MLB); their builders (CLA-939, CLA-934) filtered on the ticker date before joining results. Forward rows (`rq942.jsonl`, `placed_fwd*.jsonl`) carry prices, sides and stakes only.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-961_scripts`. Type paths in full when re-running.

## Files

| File | Rows | What |
|---|---:|---|
| `m961_per.jsonl` | 66,975 | Tight two-sided period markets: `src, d, g, sp, mt, per, m, b, a, y` (YES mid, bid, ask, result) |
| `m961_mlb.jsonl` | 25,995 | Tight two-sided MLB strikeout rungs: `src, d, g, sp, mt, rung, m, b, a, y` |
| `wf961_per.jsonl` | 66,975 | Adds date index `i`, band `k`, band shift `dk`, cell shift `dc` (cell = sport/market type/band) |
| `wf961_mlb.jsonl` | 25,995 | Same; cell = rung group (lo under 5, mid 5–7, hi 8+) / band; `mt` holds the rung group |
| `sealed_forecast_dec27_31.json` | | Registered forward tests RT-961-1..4 and shadow lead S961-1 |
| `multiple_testing_ledger.jsonl` | 10 | Families and look counts |
| `cla961_top_trader_audit_shadow.py` | | Shadow tagger `cla961.top_trader_audit.v1`, unexecuted |

## Shared definitions

```
def bnd: if . < 0.1 then "00-10" elif . < 0.2 then "10-20" elif . < 0.3 then "20-30" elif . < 0.5 then "30-50" elif . < 0.6 then "50-60" elif . < 0.7 then "60-70" elif . < 0.85 then "70-85" elif . < 0.9 then "85-90" elif . < 0.95 then "90-95" else "95+" end;
def tb: if . < 0.3 then "a<30" elif . < 0.5 then "b30-50" elif . < 0.6 then "c50-60" elif . < 0.7 then "d60-70" elif . < 0.85 then "e70-85" elif . < 0.9 then "f85-90" elif . < 0.95 then "g90-95" else "h95+" end;
def fee: 0.07 * . * (1 - .);
def r2: (. * 10000 | round) / 100;   def r4: (. * 10000 | round) / 10000;
def cs(f): length as $n | ((map(f) | add) / $n) as $mu | (group_by(.d) | map((map(f) | add) - $mu * length)) as $r | ($r | length) as $D | {mu: ($mu | r4), se: (((($D / ($D - 1)) * ($r | map(. * .) | add)) | sqrt) / $n | r4)};
def clip: if . > 0.995 then 0.995 elif . < 0.005 then 0.005 else . end;
def bd(f): ((.m + f) | clip) as $p | ((.y - $p) * (.y - $p)) - ((.y - .m) * (.y - .m));
def arm(f): length as $N | (group_by(.d) | map(map(bd(f)) | add)) as $s | (($s | add) / $N) as $mu | ((($s | map(. * .) | add) | sqrt) / $N) as $se | [$N, ($mu * 1000000 | round / 10), (if $se > 0 then ($mu / $se * 100 | round / 100) else null end)];
def gp: length as $n | (if $n == 0 then null else ((map(.y - .m) | add) / $n) as $mu | (group_by(.d) | map(map(.y - .m) | add)) as $s | [$n, ($mu * 10000 | round / 100), (((($s | map(. * .) | add) | sqrt) / $n) * 10000 | round / 100)] end);
def lg: (. / (1 - .)) | log;   def sg: 1 / (1 + ((0 - .) | exp));
```

- `cs` is a mean with a date-clustered (centred) standard error. `arm` is the paired Brier difference against the raw mid ×10⁻⁵ with a date-clustered z; positive means worse than the mid. `gp` is the forward YES gap against the mid in pp with an uncentred date-clustered SE.
- Name the log-odds helper `lg`: a jq identifier holding the substring `git` is refused by this runner.

## Programs

### P1 builders
```
jq -c 'select(.b > 0.001 and .a < 0.999 and (.a - .b) < 0.0501) | {src: "per", d: ("2026-" + .d), g: .ev, sp, mt, per, m: ((.a + .b) / 2), b, a, y: .r}' R/CLA-939_scripts/per939_raw.jsonl > S/m961_per.jsonl
jq -c 'select(.bid > 0.001 and .ask < 0.999 and (.ask - .bid) < 0.0501) | {src: "mlb", d: .date, g: ((.gp | tostring) + "_" + (.pid | tostring)), sp: "MLB", mt: "K", rung: .r, m: ((.ask + .bid) / 2), b: .bid, a: .ask, y}' R/CLA-934_scripts/p934_legs.jsonl > S/m961_mlb.jsonl
```
Check: 66,975 rows, 49 dates, 693 games; 25,995 rows, 184 dates, 4,075 starts.

### P2 band calibration (report 4.1), `jq -s -c` on each panel
```
group_by(.m | bnd) | map(cs(.y - .m) as $c | {band: (.[0].m | bnd), n: length, hit: ((map(.y) | add) / length | r4), mid: ((map(.m) | add) / length | r4), gap: $c.mu, se: $c.se, z: (($c.mu / $c.se) * 100 | round / 100), roi_yes: (((map(.y - .a - (.a | fee)) | add) / (map(.a + (.a | fee)) | add)) | r4), roi_no: (((map((1 - .y) - (1 - .b) - ((1 - .b) | fee)) | add) / (map((1 - .b) + ((1 - .b) | fee)) | add)) | r4)})[]
```
Golden: period 50-60 n 5,494 gap −0.0110 se 0.0092; MLB 00-10 n 4,358 gap +0.0089 se 0.0043 z 2.07.

### P3 taker cells with folds (report 4.2), `jq -s -c` on each panel
```
(map(.d) | unique) as $D | ($D[(($D | length) / 2 | floor)]) as $cut | map((. as $r | {d: $r.d, sd: "Y", q: $r.a, om: $r.m, w: $r.y, late: ($r.d >= $cut)}), (. as $r | {d: $r.d, sd: "N", q: (1 - $r.b), om: (1 - $r.m), w: (1 - $r.y), late: ($r.d >= $cut)})) | {cut: $cut, cells: (group_by(.sd + (.q | tb)) | map({c: (.[0].sd + " " + (.[0].q | tb)), n: length, hit: ((map(.w) | add) / length | r2), ask: ((map(.q) | add) / length | r2), vs_ask: cs(.w - .q), vs_mid: cs(.w - .om), roi: (((map(.w - .q - (.q | fee)) | add) / (map(.q + (.q | fee)) | add)) | r2), roi_early: ((map(select(.late | not)) | (map(.w - .q - (.q | fee)) | add) / (map(.q + (.q | fee)) | add)) | r2), roi_late: ((map(select(.late)) | (map(.w - .q - (.q | fee)) | add) / (map(.q + (.q | fee)) | add)) | r2)}))}
```
(In this program `cs` printed `[mu, se]` in pp.) Golden: cut 2026-12-01 and 2026-06-25; period "Y c50-60" n 5,687 roi −6.81; MLB "N g90-95" n 2,708 vs_ask −1.84 roi −2.52. All 32 `roi` values and all 64 fold values are negative.

### P4 date-level return of the 50–70c band (`jq -s -c` on both panels in one call)
```
group_by(.src)[] | {src: .[0].src, r: (map((. as $r | {d: $r.d, q: $r.a, w: $r.y}), (. as $r | {d: $r.d, q: (1 - $r.b), w: (1 - $r.y)})) | map(select(.q >= 0.5 and .q < 0.7)) | group_by(.d) | map((map(.w - .q - (.q | fee)) | add) / (map(.q + (.q | fee)) | add)) | length as $n | (add / $n) as $mu | ((map(($mu - .) * ($mu - .)) | add) / ($n - 1) | sqrt) as $sd | {dates: $n, mean_roi: $mu, sd: $sd, t: ($mu / ($sd / ($n | sqrt))), pos: (map(select(. > 0)) | length), best: max, n_ge15: (map(select(. >= 0.15)) | length)})}
```
Golden: mlb 184 dates, −4.34%, t −8.45, 48 positive, best +13.13%; per 49 dates, −4.93%, t −8.78, 2 positive.

### P5 walk-forward shifts -> `wf961_*.jsonl` (`jq -s -c`)
```
def z0: {S: 0, N: 0}; (group_by(.d)) as $G | reduce range(0; ($G | length)) as $i ({C: {}, K: {}, out: []}; . as $st | $G[$i] as $g | .out += ($g | map(. as $l | ($l.m | bnd) as $k | ($l.sp + "/" + $l.mt + "/" + $k) as $k2 | ($st.C[$k] // z0) as $c | ($st.K[$k2] // z0) as $c2 | {d: $l.d, i: $i, g: $l.g, sp: $l.sp, mt: $l.mt, m: $l.m, a: $l.a, b: $l.b, y: $l.y, k: $k, dk: ($c.S / ($c.N + 200)), dc: ($c2.S / ($c2.N + 200))})) | .C = (reduce ($g | group_by(.m | bnd))[] as $cg ($st.C; ($cg[0].m | bnd) as $kk | (.[$kk] // z0) as $c | .[$kk] = {S: ($c.S + ($cg | map(.y - .m) | add)), N: ($c.N + ($cg | length))})) | .K = (reduce ($g | group_by(.sp + "/" + .mt + "/" + (.m | bnd)))[] as $cg ($st.K; ($cg[0] | (.sp + "/" + .mt + "/" + (.m | bnd))) as $kk | (.[$kk] // z0) as $c | .[$kk] = {S: ($c.S + ($cg | map(.y - .m) | add)), N: ($c.N + ($cg | length))}))) | .out[]
```
The state is updated only after a date's rows have been emitted, so every shift uses strictly earlier dates. The MLB version replaces `.sp + "/" + .mt` with the rung group `def rg: if . < 5 then "lo" elif . < 8 then "mid" else "hi" end;` and writes it to `mt`.

### P6 score the shifts (report 4.3), `jq -s -c` on `wf961_*.jsonl`
```
def sub: {all: ., f90: map(select(.m >= 0.9 or .m < 0.1)), yfav90: map(select(.m >= 0.9)), nfav90: map(select(.m < 0.1)), b5070: map(select(.m >= 0.3 and .m < 0.7)), y5070: map(select(.m >= 0.5 and .m < 0.7)), long30: map(select(.m < 0.3))}; map(select(.i >= 10)) | {n: length, dates: (map(.d) | unique | length), first: (map(.d) | min), dk: (sub | map_values(arm(.dk))), dc: (sub | map_values(arm(.dc))), boost_dk: (map(select(.dk >= 0.01)) | gp), veto_dk: (map(select(.dk < -0.01)) | gp), boost_dc: (map(select(.dc >= 0.015)) | gp), veto_dc: (map(select(.dc < -0.015)) | gp)}
```
Use `.i >= 20` for MLB. Golden: period n 55,959, 39 dates, first 2026-11-16, `dk.all` [55959, 12, 1.73], `dc.all` [55959, 18.3, 2.12]; MLB n 24,442, 164 dates, first 2026-04-14, `dk.all` [24442, 11.6, 1.79], `dc.all` [24442, 17.5, 2.88], `boost_dk` [1392, −1.83, 1.06].

### P7 slope (report 4.4), `jq -s -c` on each panel
```
def fitab($T): reduce range(0; 8) as $it ([0, 1]; . as $ab | ($T | reduce .[] as $r ([0, 0, 0, 0, 0]; (($ab[0] + $ab[1] * $r.x) | sg) as $p | ($p * (1 - $p)) as $v | [.[0] + ($r.y - $p), .[1] + ($r.y - $p) * $r.x, .[2] + $v, .[3] + $v * $r.x, .[4] + $v * $r.x * $r.x])) as $s | ($s[2] * $s[4] - $s[3] * $s[3]) as $det | [$ab[0] + ($s[4] * $s[0] - $s[3] * $s[1]) / $det, $ab[1] + ($s[2] * $s[1] - $s[3] * $s[0]) / $det]);
def seb($T; $ab): ($T | reduce .[] as $r ([0, 0, 0]; (($ab[0] + $ab[1] * $r.x) | sg) as $p | ($p * (1 - $p)) as $v | [.[0] + $v, .[1] + $v * $r.x, .[2] + $v * $r.x * $r.x])) as $h | ($h[0] * $h[2] - $h[1] * $h[1]) as $det | ($T | group_by(.d) | map(reduce .[] as $r ([0, 0]; (($ab[0] + $ab[1] * $r.x) | sg) as $p | [.[0] + ($r.y - $p), .[1] + ($r.y - $p) * $r.x]))) as $G | ($G | map(.[0] * .[0]) | add) as $m00 | ($G | map(.[0] * .[1]) | add) as $m01 | ($G | map(.[1] * .[1]) | add) as $m11 | ((($h[1] * $h[1] * $m00 - 2 * $h[0] * $h[1] * $m01 + $h[0] * $h[0] * $m11) | sqrt) / $det);
```
Rows get `x = (.m | lg)`; train = dates before the median date, test = the rest; the test arm scores `sg(a + b x)` against `m` with the same date-clustered paired Brier as `arm`. `seb` is the date-cluster sandwich SE of the slope. Golden: period cut 2026-12-01, train [−0.0495, 0.969] se 0.0318, full [−0.0054, 1.0003] se 0.0216, test_all [37240, 14.5, 1.28]; MLB cut 2026-06-25, train [0.0327, 0.9958], full [0.0166, 0.9791] se 0.0146, test_f90 [3133, −5.4, −1.97].

### P8 5c cell and wide books (report 4.5), `jq -s -c` on the raw sibling files
Rows `{d, y, a, b, m, w}` from all two-sided quotes; `wide` = width over 5c up to 20c grouped by `0-10, 10-30, 30-70, 70-90, 90+`; `yes_ask_le5c` = `.a < 0.0501`; `yes_bid_ge95c` = `.b > 0.9499`. Golden: period two-sided 83,363, 5c cell n 1,118 win 4.56 ask 4.74 bid 2.82; MLB two-sided 25,995, no wide rows, 5c cell n 731 win 4.65 ask 4.55.

### P9 90c+ favoured legs (report 4.6)
Leg = `if .m >= 0.9 then YES side (q = a, om = m, w = y) elif .m < 0.1001 then NO side (q = 1 − b, om = 1 − m, w = 1 − y)`; `cs(.w - .om)` by side, by `sp/mt/side`, by own-mid cents (`90-93, 93-95, 95-97, 97+`), and for MLB by half-season (split 2026-07-01), month and rung group (5–7, 8–9, 10+). Haircut check: mean of `w − om` over NO ceilings before 2026-06-25, added to `om` on later dates, paired Brier by date.
Golden: period N 9,746 gap −0.55 se 0.36, Y 2,799 gap −0.03 se 0.77; MLB N_ceiling 4,502 gap −0.89 se 0.44, Y_floor 1,543 gap +0.89 se 0.61; haircut −0.63 pp, second-half n 2,287, Brier −10.5 (z −1.34); 171 dates with 10+ ceilings, 81 negative.
Note: this cell uses `m < 0.1001` (includes a mid of exactly 10c), so it has 4,502 ceilings where the P2 band `00-10` has 4,358.

### P10 sixteen-leg selection (report 4.7), `jq -s -c` on `wf961_*.jsonl`
```
def pick(f): sort_by([(0 - f), .g, .m]) | reduce .[] as $l ({s: {}, o: []}; if (.o | length) < 16 and (.s[$l.g] | not) then (.s[$l.g] = true | .o += [$l]) else . end) | .o;
map(select(.i >= 10) | if .m >= 0.9 and .m < 0.9701 then {d, g, p: .m, y: .y, t: (.m + .dc)} elif .m < 0.1001 and .m > 0.0299 then {d, g, p: (1 - .m), y: (1 - .y), t: (1 - .m - .dc)} else empty end) | group_by(.d) | map(select(length >= 16) | {d: .[0].d, a: pick(.p), b: pick(.t)})
```
MLB uses `.i >= 20` and requires 16 distinct starts (`(map(.g) | unique | length) >= 16`). Golden: period 38 slates, 496 legs, 460 by mid, 464 tilted; MLB 133 slates, 2,128 legs, 2,003 by mid, 2,000 tilted, clean 47 and 44.

### P11 RFQ rounds and stakes (report 4.8)
```
jq -s -c 'group_by(.tag) | map({tag: .[0].tag, sd: .[0].sd, tgt: .[0].tgt, stop: .[0].stop, imp: .[0].imp, r: map([.round, .qc, .best, .fair, .fof, .n, .nsw, .el])})[]' R/CLA-942_scripts/rq942.jsonl
jq -s -c 'map(select(.stake != null and .stake > 0)) | sort_by(0 - .stake) | length as $n | (map(.stake) | add) as $tot | {n: $n, total: $tot, top5pct_n: (($n * 0.05) | ceil), top5pct_share: ((.[0:(($n * 0.05) | ceil)] | map(.stake) | add) / $tot), max: .[0].stake, median: .[($n / 2 | floor)].stake}' R/CLA-937_scripts/placed_fwd_meta.jsonl
```
Golden: 114 tickets, $382.54, top 6 tickets 8.5%, median $3.3704, largest $7.4214.

### P12 forward tag counts (report 4.9), `jq -s -c` on `R/CLA-937_scripts/placed_fwd.jsonl`
Keep legs whose ticker matches `-26DEC(27|28|29|30|31)`; series = ticker up to the first dash; `prot` = series ends with `PROT` (use `endswith`, not a substring test: the player name Protas matches `PROT`); unique by `ticker|side`, first ask; tags as in `sealed_forecast_dec27_31.json`. Golden: 6,416 slots, 0 outside the six sports, 1,583 unique; E_PROT_YES_85_96 n 424 slots 2,306 Σask 384.16.

## Traps met in this run

- A favoured-side table that filters on `m < 0.1` and one that filters on `m < 0.1001` differ by the 144 rows whose mid is exactly 10c. State the cut.
- The early/late split is the median date of each panel (Dec 1, Jun 25); the MLB half-season table uses Jul 1. Counts differ (2,287 against 2,112 second-half ceilings).
- `requote_improved` in the fill rows means fill ÷ fair rose, not that the multiple rose. Rounds with no swap log zero quotes and are not re-asks.
- Wall clock: all analysis (about 30 jq calls) took roughly 10 minutes although it felt like 40. Check `date`.
