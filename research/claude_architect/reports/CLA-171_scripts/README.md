# CLA-171 scripts and reproduction

Every number in the CLA-171 report came from single-line `jq` programs pasted inline on 2026-12-27 (00:53–01:10 PT). The runner refuses `python3`, DuckDB and `jq -f`. No database was opened and no parquet was read. Run from the repo root. `S` stands for `research/claude_architect/reports/CLA-171_scripts` and must be typed in full where shell variables are refused.

## Files

| File | Rows | What it is |
|---|---:|---|
| `plc_cls.jsonl` | 9,751 | Unique settled placed Kalshi contracts, Sep 23 – Dec 25 (from `CLA-057_scripts/dataset_a_dedup.jsonl`). `sp` sport, `ser` series, `fam` series without sport prefix and `PROT`, `kind` prop/total/spread/ml, `prot`, `sd` side, `d` game date, `a` logged ask at placement (null on 2,075 rows), `c` logged calibrated p, `y` result, `cl` eligibility class, `g` game key, `t` ticker |
| `wf_plc_cls.jsonl` | 2,776 | Walk-forward test legs at ask 0.90+ (Nov 8 – Dec 25). `pg` global shift, `pspt` sport shift, `pc` class shift, `psc` sport-by-class shift, `ntr` training legs, `nc` training legs in the class |
| `wf_trk_cls.jsonl` | 7,120 | Same on the tracked candidate panel (`CLA-103_scripts/panel_trk.jsonl`), Dec 8 – 25. `pa_*` shifts on the ask, `pm_*` shifts on the mid (`_g` global, `_c` class, `_sc` sport-by-class) |
| `dec26_legs.jsonl` | 465 | Dec 26 holdout: unique graded legs of the 40 Dec 26 tickets, latest grading row per ticket (`data/real_kalshi_combos.jsonl`, last grade 22:25 PT). `hold: true` |
| `dec26_holdout.json` | 1 | Dec 26 summary by sport and class |
| `trk_dec26_yes.jsonl` | 349 | First and last pregame YES quote (spread at most 5c) per standard NBA ticker on Dec 26, from `research/forward_tracker/log.jsonl` |
| `cla171_combo_eligibility.py` | | Prototype of report sections 8 and 9. **Not executed.** First test: `python3 cla171_combo_eligibility.py --selftest` must print `selftest ok` |

## Eligibility class (`cl`)

`fam` = series minus `KX`, minus the sport prefix (`NCAAMB`, `NCAAWB`, `NCAAF`, `NBA`, `NFL`, `NHL`, `MLB`), minus `PROT`. `kind` = `total` if `fam` contains `TOTAL`; `spread` if it contains `SPREAD` or `WINMARGIN`; `ml` if `fam` is `GAME`, `1H`, `1Q` or `1P`; else `prop`.

| Class | Rule |
|---|---|
| `A_PROT_YES` | prop, YES, series ends in `PROT` |
| `B_STD_YES` | prop, YES, standard series |
| `C_NO_CEIL` | prop, NO |
| `D_TOT_YES` / `E_TOT_NO` | total, YES / NO |
| `F_SPR_YES` / `G_SPR_NO` | spread, YES / NO |
| `H_ML_YES` / `I_ML_NO` | moneyline, YES / NO |

## P1. Panel

```
jq -c 'select(.y != null) | (.series | sub("^KX";"")) as $s | ($s | test("PROT")) as $prot | ($s | sub("PROT";"") | sub("^NCAAMB";"") | sub("^NCAAWB";"") | sub("^NCAAF";"") | sub("^NBA";"") | sub("^NFL";"") | sub("^NHL";"") | sub("^MLB";"")) as $fam | (if ($fam | test("TOTAL")) then "total" elif ($fam | test("SPREAD|WINMARGIN")) then "spread" elif ($fam == "GAME" or $fam == "1H" or $fam == "1Q" or $fam == "1P") then "ml" else "prop" end) as $kind | (if $kind == "prop" then (if .side == "yes" then (if $prot then "A_PROT_YES" else "B_STD_YES" end) else "C_NO_CEIL" end) elif $kind == "total" then (if .side == "yes" then "D_TOT_YES" else "E_TOT_NO" end) elif $kind == "spread" then (if .side == "yes" then "F_SPR_YES" else "G_SPR_NO" end) else (if .side == "yes" then "H_ML_YES" else "I_ML_NO" end) end) as $cl | {sp: (if .sport == "cbb" then "ncaab" elif .sport == "cfb" then "ncaaf" else .sport end), ser: .series, fam: $fam, kind: $kind, prot: $prot, sd: .side, d: .date, a: .ask, c: .pcal, y: .y, cl: $cl, g: (.t|split("-")[1]), t: .t}' research/claude_architect/reports/CLA-057_scripts/dataset_a_dedup.jsonl > S/plc_cls.jsonl
```

## P2. Reliability with a date-clustered SE (report section 4)

Shared definitions (`jq -s -c`), filter `select(.a != null and .a >= 0.90 and .a < 1 and .sp != "cwbb")`:

```
def r4: (.*10000|round/10000);
def st(f): length as $n | (map(.y - f)|add/$n) as $r | (group_by(.d) | map(map(.y - f - $r)|add)) as $c | ($c|length) as $D | {n:$n, D:$D, hit:(map(.y)|add/$n|r4), p:(map(f)|add/$n|r4), gap:($r|r4), se:(if $D>1 then (((($D/($D-1)) * ($c|map(.*.)|add))|sqrt)/$n|r4) else null end), brier:(map((.y - f)*(.y - f))|add/$n|r4)};
def band: if . < 0.93 then "90_93" elif . < 0.96 then "93_96" else "96p" end;
```

Group on `.cl`, `.cl + "|" + (.a|band)`, `.sp + "|" + .cl` and apply `st(.a)`.

## P3. Rule replay (report section 5)

`elig` = `.cl != "B_STD_YES"`; `elig2` adds `.sp != "ncaab"`. Kept-minus-dropped gap with a paired date-clustered SE:

```
def dd(f): (map(select(f))) as $e | (map(select(f|not))) as $x | ($e|length) as $ne | ($x|length) as $nx | (($e|map(.y - .a)|add)/$ne) as $me | (($x|map(.y - .a)|add)/$nx) as $mx | (group_by(.d) | map(((map(select(f) | (.y - .a - $me))|add) // 0)/$ne - ((map(select(f|not) | (.y - .a - $mx))|add) // 0)/$nx)) as $u | ($u|length) as $D | {d_gap: ($me - $mx), se: ((($D/($D-1)) * ($u|map(.*.)|add))|sqrt), d_hit: ((($e|map(.y)|add)/$ne) - (($x|map(.y)|add)/$nx))};
```

Folds: `< 2026-11-01`, `< 2026-12-01`, `< 2026-12-15`, rest.

Top 16 per slate (paired on slates where the rule set still has 16 legs): per date `sort_by(0 - .a) | .[0:16]` on all legs and on the rule set, test window from 2026-11-08.

## P4. Walk-forward class prior (report section 6; writes `wf_plc_cls.jsonl`)

```
jq -s -c 'def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def clip: if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end; def nshift($rows): ($rows|map(.y)|add) as $sy | reduce range(0;8) as $i (0; . as $d | ($rows | map((.lx + $d) | sg)) as $p | $d + (($sy - ($p|add)) / (($p | map(. * (1 - .)) | add) + 0.000001))); def cells($rows; f): $rows | group_by(f) | map({k: (.[0]|f), n: length, sy: (map(.y)|add), sx: (map(.a)|add)}) | reduce .[] as $c ({}; .[$c.k] = $c); 200 as $K | (map(select(.a != null and .a >= 0.90 and .a < 1 and .sp != "cwbb")) | map(. + {lx: (.a|clip|lg)})) as $R | ($R | map(.d) | unique) as $dates | $dates[5:][] as $d | ($R | map(select(.d < $d))) as $tr | ($R | map(select(.d == $d))) as $te | select(($tr|length) >= 200) | nshift($tr) as $dl | (($tr|map(.y)|add)/($tr|length)) as $ys | (($tr|map(.a)|add)/($tr|length)) as $xs | cells($tr; .cl) as $cc | cells($tr; (.sp + "|" + .cl)) as $sc | cells($tr; .sp) as $ss | $te[] | ($cc[.cl] // {n:0, sy:0, sx:0}) as $c | ($sc[(.sp + "|" + .cl)] // {n:0, sy:0, sx:0}) as $s | ($ss[.sp] // {n:0,sy:0,sx:0}) as $q | {sp, cl, d, a, y, ntr: ($tr|length), nc: $c.n, pg: ((.lx + $dl)|sg), pc: ((.lx + ((($c.sy + $K*$ys)/($c.n + $K))|clip|lg) - ((($c.sx + $K*$xs)/($c.n + $K))|clip|lg))|sg), psc: ((.lx + ((($s.sy + $K*$ys)/($s.n + $K))|clip|lg) - ((($s.sx + $K*$xs)/($s.n + $K))|clip|lg))|sg), pspt: ((.lx + ((($q.sy + $K*$ys)/($q.n + $K))|clip|lg) - ((($q.sx + $K*$xs)/($q.n + $K))|clip|lg))|sg)}' S/plc_cls.jsonl > S/wf_plc_cls.jsonl
```

Design: test dates start at the sixth date with a 0.90+ leg and need 200 training legs; training is every strictly earlier date, all sports pooled; a cell's shift is `logit(shrunk hit) − logit(shrunk mean ask)` with 200 pseudo-legs at the pooled values, so an unseen class gets the global shift.

The tracked version adds `cl` from `fam` and `sd` (props: YES = `B_STD_YES`, NO = `C_NO_CEIL`; lines as above), requires a mid, and computes the same shifts on the ask (`pa_*`) and on the mid (`pm_*`).

## P5. Scoring

```
def sc(f): length as $n | {n: $n, hit: (map(.y)|add/$n), p: (map(f)|add/$n), gap: (map(.y - f)|add/$n), brier: (map((.y - f)*(.y - f))|add/$n), ll: (map(if .y == 1 then (0 - (f|log)) else (0 - ((1 - f)|log)) end)|add/$n)};
def cdiff(f; g): (group_by(.d) | map({n: length, s: (map(((f - .y)*(f - .y)) - ((g - .y)*(g - .y))) | add)})) as $c | ($c|map(.n)|add) as $N | (($c|map(.s)|add)/$N) as $m | ($c|length) as $D | {diff: $m, dse: (if $D > 1 then ((($D/($D-1)) * ($c|map((.s - $m*.n) * (.s - $m*.n))|add) | sqrt) / $N) else null end), D: $D};
```

## P6. Protected-leg twin join (report section 7)

Dec 21–25: `cat S/plc_cls.jsonl research/claude_architect/reports/CLA-090_scripts/legs_fl.jsonl | jq -s`; build a lookup of tracker YES rows by `tk` (`la` last ask, `lm` last mid, `fm` first mid), then for every placed `A_PROT_YES` row with an ask look up `.t | sub("PROT-"; "-")`.

Dec 26 quotes:

```
grep -h "26DEC26" research/forward_tracker/log.jsonl | jq -c 'select(.side == "yes" and .ask != null and .bid != null and (.logged_at < .tip) and ((.ask - .bid) <= 0.0501)) | {tk: .ticker, t: .logged_at, a: .ask, b: .bid, tip}' | jq -s -c 'group_by(.tk) | map({trk: true, tk: .[0].tk, tip: .[0].tip, n: length, ft: (min_by(.t)|.t), fm: (min_by(.t)|((.a + .b)/2)), lt: (max_by(.t)|.t), lm: (max_by(.t)|((.a + .b)/2)), la: (max_by(.t)|.a)}) | .[]' > S/trk_dec26_yes.jsonl
```

## P7. Dec 26 holdout legs

```
grep '"row_type"' data/real_kalshi_combos.jsonl | grep "26DEC26" | jq -c 'select(.ticket_type == "combo") | {tk: .ticker, ga: .graded_at, legs: (.legs | map(select(.market_ticker|test("26DEC26")) | {m: .market_ticker, s: .side, a: .side_ask, o: .outcome, sp: .sport_from_series, ser: .series}))}' | jq -s -c '<cls as in P1 on .ser and .s> group_by(.tk) | map(sort_by(.ga) | .[-1]) | [.[].legs[]] | unique_by(.m + "|" + .s) | .[] | select(.o == "hit" or .o == "miss") | {hold: true, sp, ser, sd: .s, d: "2026-12-26", a, y: (if .o == "hit" then 1 else 0 end), cl: cls, g: (.m|split("-")[1]), t: .m}' > S/dec26_legs.jsonl
```

Holdout fold: `cat S/plc_cls.jsonl S/dec26_legs.jsonl | jq -s`, train on rows without `hold`, test on rows with it, same shift formula as P4.

## Golden values

| Check | Value |
|---|---|
| Placed, ask 0.90+ | n 2,998; 40 dates; hit 0.9233; ask 0.9297; gap −0.0064 (SE 0.0048) |
| `A_PROT_YES`, ask 0.90+ | n 264; 5 dates; hit 0.8750; ask 0.9325 |
| `C_NO_CEIL`, ask 0.90+ | n 1,607; 24 dates; hit 0.9328; ask 0.9310 |
| Rule replay at 0.90+ (drop `B_STD_YES`) | kept 2,342 at 0.9231; dropped 656 at 0.9238; gap difference −0.0022 (SE 0.0106) |
| Walk-forward placed, Brier | ask 0.07101; global 0.07102; sport 0.07108; class 0.07096; sport-by-class 0.07099 (n 2,776) |
| Walk-forward tracked, Brier | ask 0.06200; mid 0.06188; mid + class 0.06193 (n 7,120) |
| Dec 26 holdout at 0.90+ | n 181; hit 0.9392; ask Brier 0.05702; class Brier 0.05652 |
| Class shifts fitted through Dec 25 | A −0.455; B −0.074; C +0.014; D −0.277; E −0.119; G +0.066 (logit) |
| Twin join Dec 21–25, PROT ask 0.90+ | n 165; twin mid 0.90+ 82/88; twin mid below 0.90 61/77 |
| Twin join Dec 26, PROT ask 0.90+ and below 1.00 | n 76; twin mid 0.90+ 43/47; twin mid below 0.90 24/29 |
| Ledger twin pairs (same player, rung, date) | 123 pairs; outcomes agree in 123 |
| Ticket panel structural checks | 17,900 legs; NO on a YES-only series 0; NO on a `PROT` series 0; NHL `PROT` 0; non-core 4 |

## Traps

- `dataset_a_dedup.jsonl` labels college sports `cbb` and `cfb`; the panel here renames them.
- A date-clustered SE on five dates is not a usable interval; the `A_PROT_YES` rows have five.
- The twin quote in P6 is the last pregame tracker quote, which can be later than the ticket's placement time. The first-quote variant is in the report beside it.
- `series_table.json` leaves the sport blank on seven core-sport series (`KXNBARACE`, `KXNCAAF`, `KXNCAAFFINALIST`, `KXNCAAMB1H`, `KXNFLFIRSTTDTEAM`, `KXNHL1P`, `KXNHLF10G`); a filter on the sport label drops them.
- `mean` of an empty list divides null in jq; guard it.
- Three Dec 26 protected legs were logged at an ask of exactly 1.00. Filter `.a < 1` in every pass; without it the Dec 26 twin table reads 78 legs (26/31 below 0.90) instead of 76 (24/29).
- The class shift for `A_PROT_YES` is a price-definition effect (protection premium), not a class effect. Use the twin mid, not the fitted shift.
