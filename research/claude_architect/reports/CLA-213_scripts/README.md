# CLA-213 scripts and reproduction

Follow-through on CLA-174 ("By series, Dec 26 (tight liquidity)"). Every number in the report came from single-line `jq` programs pasted inline. The runner refused `python3` and DuckDB. No database was opened and no parquet was read. Run from the repo root.

Path shorthands (write them out in full when pasting): `R` = `research/claude_architect/reports`, `S` = `R/CLA-213_scripts`, `S174` = `R/CLA-174_scripts`, `S187` = `R/CLA-187_scripts`, `S185` = `R/CLA-185_scripts`, `S182` = `R/CLA-182_scripts`, `S206` = `R/CLA-206_scripts`, `S205` = `R/CLA-205_scripts`.

## Files

| File | What it is |
|---|---|
| `plc_q.jsonl` | 10,772 placed ticket legs (Dec 3–26, 273 tickets) joined to the latest tracker quote at or before placement. `tk` ticket, `ts` placement time, `pt` the same as epoch seconds, `m` contract, `s` side, `a` ask, `y` hit, `sp`, `ser`, `d`, `n` ticket legs, `stake`, `tag`, `prot`, `qa`/`qb`/`qt` quote ask, bid, time (the standard twin for a `*PROT` leg), `qmp` raw model at that quote, `la`/`lb` last pre-start quote, `tip` start (epoch, null when the tracker never quoted the contract), `nq` quotes on file |
| `shadow_dec26.jsonl` | 1,265 Dec 26 tracker legs as shadow rows in the report's section 7.4 layout, plus `y` |
| `cla213_quote_class_v2.py` | Python port of the classifier, ranking rule and monitor guard. **Not executed.** First test: `--selftest` must print `selftest ok` |

Shared helper (date-clustered gap of outcome minus a price `f`, with Brier):

```
def r4: (.*10000|round/10000); def st(f): length as $n | (map(.y - f)|add/$n) as $r | (group_by(.d) | map(map(.y - f - $r)|add)) as $c | ($c|length) as $D | {n: $n, D: $D, hit: (map(.y)|add/$n|r4), p: (map(f)|add/$n|r4), gap: ($r|r4), se: (if $D > 1 then (((($D/($D-1)) * ($c|map(.*.)|add))|sqrt)/$n|r4) else null end), brier: (map((.y - f)*(.y - f))|add/$n|r4)};
```

Paired Brier difference `cdiff(f; g)` is the CLA-174 README helper, unchanged.

## P1. Width class at each checkpoint (report 3.2)

```
jq -s -c '<helper> def wc: if . <= 4 then "w1_4" elif . == 5 then "w5" elif . <= 7 then "w6_7" else "w8p" end; map(select(.a >= 0.80 and .a <= 0.98 and .b != null and .hk <= 3)) | map(. + {w: (((.a - .b)*100)|round), mid: ((.a + .b)/2), grp: (if .sp == "ncaab" then "ncaab" else "nbanhl" end)}) | group_by([.grp, .hk, (.w|wc)]) | map({grp: .[0].grp, hk: .[0].hk, wc: (.[0].w|wc), ask: st(.a), mid: (st(.mid)|{gap, se})}) | .[]' S187/asof.jsonl
```

`hk` 0 = 10 min, 1 = 1 h, 2 = 3 h, 3 = 6 h before the start.

## P2. Wide legs by width, bid, side, lead (report 3.3)

Input `S174/panel_ft.jsonl S174/panel_dec26.jsonl`; filter `.a >= 0.80 and .a <= 0.98 and .sp != "ncaab" and .b != null`, add `w` and `mid`, keep `.w >= 8`; then `st(.a)`, `st(.mid)`, `st(.b)` overall and grouped by width (8–11, 12–19, 20–34, 35+), side, series and `lead`.

Two-sided markets: `map(. + {mk: (.l|split(":")[0])}) | group_by(.mk)` and count groups of length 2.

## P3. Wide legs by history, bid level and model (report 3.3)

Input `S185/featx.jsonl`; filter `.s != "ncaab" and .a >= 0.80 and .a <= 0.98 and .b != null and .y != null`; `wi = (.w*100)|round`; first-quote width `fw = ((.fa - .fmid)*200)|round`.

- Born wide, one quote: `.wi >= 8 and .nq == 1`. Widened: `.wi >= 8 and .nq > 1 and .fw < 8`.
- Bid bins: under 0.30, 0.30–0.60, 0.60–0.80, 0.80+; `st(.a)`, `st(.mid)`, `st(.cp)`, `st(.mp)`, and `st(if .mid < .mp then .mid else .mp end)`.
- Quiet time: `.quiet` under 2, 2–6, 6+ hours. Injury label: `group_by(.inj)`.
- Blocks: `.d < "2026-12-11"`, `< "2026-12-19"`, else.

## P4. Unique legs at 5c, 6–7c and empty-book widths (report 3.4)

```
jq -s -c 'def r4: (.*10000|round/10000); map(select(.sp != "ncaab" and .hk <= 3 and .a >= 0.80 and .a <= 0.98 and .b != null)) | map(. + {w: (((.a - .b)*100)|round), mid: ((.a + .b)/2)}) | group_by(.l) | {ever5: (map(select(any(.[]; .w == 5)))|map(map(select(.w == 5))|min_by(.hk))|{n: length, D: (map(.d)|unique|length), hit: (map(.y)|add/length|r4), ask: (map(.a)|add/length|r4), mid: (map(.mid)|add/length|r4)})}' S187/asof.jsonl
```

Same shape for `.w == 6 or .w == 7`, `.w >= 5 and .w <= 7 and .a >= 0.90`, `.w >= 8 and .b >= 0.60`, `.b < 0.30`.

## P5. 90c+ legs by class, reliability, Brier (report 3.5)

Input `S187/asof.jsonl`, `.hk == 1 and .a >= 0.90 and .a <= 0.98 and .b != null`. Class: `if .b < 0.30 then "4_EMPTY" elif .w <= 4 then "1_TIGHT" elif .w <= 7 then "2_W5_7" else "3_W8P_BID" end`. Group by class, by class and side, by class and block.

All-width Brier and reliability: `.sp != "ncaab" and .hk == 1 and .a >= 0.80 and .a <= 0.98 and .b != null and .c != null`; Brier of `.a`, `.c`, `.mid`; `cdiff(.mid; .a)`, `cdiff(.mid; .c)`; buckets of `.mid` at 0.60, 0.80, 0.85, 0.90, 0.925, 0.95.

## P6. Daily replay (report 3.6)

```
jq -s -c 'def r4: (.*10000|round/10000); def pick(f; $k): sort_by(f) | reduce .[] as $x ({g: {}, out: []}; if (.g[$x.g] // false) or (.out|length) >= $k then . else .g[$x.g] = true | .out += [$x] end) | .out; def sim($hk; $k): map(select(.hk == $hk)) | group_by(.d) | map(select(length >= 30)) | map(. as $day | {d: $day[0].d, A: ($day | pick([(0 - .a), (0 - (.c // 0)), .l]; $k)), B: ($day | map(select(.w <= 4)) | pick([(0 - .mid), (0 - (.c // 0)), .l]; $k)), D: ($day | map(select(.b >= 0.60)) | pick([(0 - .mid), (0 - (.c // 0)), .l]; $k)), E: ($day | map(select(.w <= 7)) | pick([(0 - .mid), (0 - (.c // 0)), .l]; $k)), F: ($day | map(select(.w <= 4)) | pick([(0 - .a), (0 - (.c // 0)), .l]; $k))}) | {hk: $hk, k: $k, days: length} + ([["A", (map(.A))], ["B", (map(.B))], ["D", (map(.D))], ["E", (map(.E))], ["F", (map(.F))]] | map({key: .[0], value: (.[1] | {legs: (map(length)|add), hits: (map(map(.y)|add)|add), perfect: (map(select((map(.y)|add) == length))|length), wide: (map(map(select(.w >= 5))|length)|add), perday: (map(map(.y)|add))})}) | from_entries); map(select(.sp != "ncaab" and .a >= 0.90 and .a <= 0.98 and .b != null)) | map(. + {w: (((.a - .b)*100)|round), mid: ((.a + .b)/2)}) | (sim(1; 10), sim(2; 10), sim(1; 16), sim(2; 16))' S187/asof.jsonl
```

A = no gate, rank by ask. F = 4c gate, rank by ask. B = 4c gate, rank by mid. E = 7c gate, rank by mid. D = bid 60c+, rank by mid. Paired day statistics are computed from the `perday` arrays.

## P7. Placed legs joined to the quote at placement (writes `plc_q.jsonl`)

```
cat S206/tl2.jsonl S182/q.jsonl | jq -c -n 'reduce inputs as $r ({q: {}, p: []}; if ($r|has("mg")) then .q[$r.l] += [[$r.t, $r.a, $r.b, $r.tip, $r.mp]] else .p += [$r] end) | .q as $Q | .p[] | select(.d != null and .d >= "2026-12-03" and .ts != null) | ((.ts[0:10] + "T" + .ts[11:19] + "Z") | fromdateiso8601 + 28800) as $pt | (.m | sub("PROT-"; "-")) as $tw | ($Q[$tw + ":" + .s] // []) as $qs | ($qs | map(select(.[0] <= $pt)) | max_by(.[0])) as $q0 | ($qs | map(select(.[0] < .[3])) | max_by(.[0])) as $ql | {tk, ts, pt: $pt, m, s, a, y, sp, ser, d, n, stake, price, tag, prot: (.ser|endswith("PROT")), qa: $q0[1], qb: $q0[2], qt: $q0[0], qmp: $q0[4], la: $ql[1], lb: $ql[2], tip: ($qs[0][3] // null), nq: ($qs|length)}' > S/plc_q.jsonl
```

Class at placement:

```
def qc: if (.tip != null and .pt >= .tip) then "AFTER_TIP" elif .qa == null then "NOQ" elif (.qb == null or .qb <= 0) then "NO_BID" elif .qb < 0.30 then "EMPTY" elif (((.qa - .qb)*100)|round) <= 4 then "TIGHT" elif (((.qa - .qb)*100)|round) <= 7 then "W5_7" else "W8P_BID" end;
```

- Report 4.1: `.sp == "nba" or .sp == "nhl"`, then `group_by(.m + "|" + .s) | map(min_by(.pt))`, then the band filter `.a >= 0.80 and .a <= 0.98`, split on `.prot`.
- Report 4.2: `.sp == "nba" and .prot and .s == "yes"` and the band filter first, then the same de-duplication, then `.tip != null and .pt < .tip and .qb > 0`.
- Report 4.3: no de-duplication; `group_by(.tk)`; a ticket wins when every `.y == 1`.

## P8. Series monitor, NHL NO, 95–98c (report 3.8)

Monitor: tight legs (`.b >= 0.30` and width 4c or less) from `S174/panel_ft.jsonl S174/panel_dec26.jsonl`, cell `se|sd`, halves split at the median date. NHL NO bands and rungs: `.se == "KXNHLPTS" and .sd == "no"`, grouped by ask band and by the ticker suffix. Walk-forward on `S174/wf_rows.jsonl`: `cdiff(.p_s2m; .mid)` for `.a < 0.85` and for `.a >= 0.90`. Ask cents: `.a >= 0.95 and .sp != "ncaab"` grouped by `.a`.

## P9. Classifier (executed) and Dec 26 shadow file

```
def mn(a; b): if a < b then a else b end; def classify: (if .bid == null or .bid <= 0 then null else ((.ask - .bid)*100|round) end) as $w | (if .bid == null or .bid <= 0 then null else ((.ask + .bid)/2*10000|round/10000) end) as $mid | (if .bid == null or .bid <= 0 then "NO_BID" elif (.game_state == "live" or .game_state == "final" or (.lead_min != null and .lead_min < 5)) then "IN_PLAY_OR_AT_START" elif (.ask < 0.7999 or .ask > 0.9801) then "OUT_OF_BAND" elif (.ask_size != null and .ask_size < 5) then "THIN" elif .bid < 0.2999 then "EMPTY_BOOK" elif $w >= 8 then "WIDE_BID_BACKED" elif $w >= 5 then "WIDE_5_7C" else "TIGHT" end) as $qc | {id, quote_class: $qc, width_c: $w, mid: $mid, p_use: (if $qc == "NO_BID" then null elif $qc == "EMPTY_BOOK" then (if .model_p != null then mn($mid; .model_p) else $mid end) else $mid end), eligible: ($qc == "TIGHT"), rule_version: "cla213-v2"};
```

The 18 test vectors are the `v` list in `cla213_quote_class_v2.py` (`_selftest`). All 18 returned the expected class under `jq`.

`shadow_dec26.jsonl` is the same rule over `S174/panel_dec26.jsonl` with `lead_min = (tip − lt)` in minutes.

## P10. Football ladder supply (report 5)

```
cat data/raw/weekend_football/20261226T1820/*.json | jq -c '.. | objects | select(has("ticker") and has("yes_bid_dollars") and has("yes_ask_dollars")) | select(.ticker | test("^KX(NFL|NCAAF)(TOTAL|SPREAD|TEAMTOTAL)-")) | {t: .ticker, se: (.ticker|split("-")[0]), e: .event_ticker, x: .floor_strike, yb: (.yes_bid_dollars|tonumber), ya: (.yes_ask_dollars|tonumber)}' | jq -s -c 'unique_by(.t) | map({t, se, e, side: "yes", a: .ya, b: .yb}, {t, se, e, side: "no", a: (1 - .yb), b: (1 - .ya)}) | map(. + {w: (((.a - .b)*100)|round)}) | group_by(.se) | map({se: .[0].se, markets: (length/2), events: (map(.e)|unique|length), in_band: (map(select(.a >= 0.80 and .a <= 0.98))|length), tight4: (map(select(.a >= 0.80 and .a <= 0.98 and .w <= 4 and .b > 0))|length)})'
```

## Golden values

| Check | Value |
|---|---|
| CLA-174 reproduction: NBA + NHL 80–98c, width 5c or less / over 5c / 8c+ | 11,347 legs hit 0.8792; 373 hit 0.7265; 237 hit 0.6371 |
| P1, NBA + NHL, 1 h, width 4c or less | n 9,820; hit 0.8795; ask 0.8843; gap to mid +0.0030 (SE 0.0049) |
| P1, NBA + NHL, 8c+ at 10 min / 1 h / 3 h / 6 h | hit 0.6293 / 0.5959 / 0.5847 / 0.6210 |
| P2, width 35c+ | n 118; hit 0.4322; ask 0.9237; mid 0.5322 |
| P2, two-sided markets among the 237 wide legs | 24 markets, 48 legs, 24 hits |
| P3, bid under 0.30 | n 96; hit 0.3854; ask 0.9302; mid 0.5048; `cp` 0.8362; `mp` 0.3552 |
| P3, 8c+ with bid 0.60+ | n 115; hit 0.8435; mid 0.8304; ask 0.8962 |
| P3, one-quote wide legs | n 187; hit 0.5989 |
| P4, unique legs at exactly 5c / 6–7c | 384, hit 0.8776, mid 0.8747 / 234, hit 0.8846, mid 0.8669 |
| P5, 90–98c at 1 h, all widths | n 4,441; Brier ask 0.07714, `cal_p` 0.07541, mid 0.07301; mid − ask −0.00412 (SE 0.00180) |
| P5, empty book at 90c+, 1 h | n 54; hit 0.3889; ask 0.9596; mid 0.5167 |
| P6, 1 h top 10, 17 days | A 128, F 130, B 135, E 135, D 135 of 141 |
| P7, `plc_q.jsonl` | 10,772 rows; 273 tickets; 6,297 rows with a quote at placement; 573 placed after the start |
| P7, placed standard tight legs | n 1,750; hit 0.8966; ask 0.8867; mid 0.8780 |
| P7, protected legs with a twin quote, pre-game | n 238; 205 hits; ask 0.9021; twin mid 0.8795; Brier 0.1174 / 0.1164 |
| P7, protected legs with a twin quote, by ask band and twin mid | 96–98c: 23 of 23; 90–95c with twin 0.90+: 58 of 66; 90–95c with twin under 0.90: 49 of 56; under 90c: 75 of 93 |
| P7, all unique placed protected YES legs (band filter before de-duplication, 630 legs) | 96–98c: 60 of 60; 90–95c: 233 of 271; 80–89c: 247 of 299 |
| P7, tickets | 4 wins of 273; $645.27 staked; 66 with a wide leg, 1 lost only on it |
| P8, KXNHLPTS NO at 80–85c | n 386; hit 0.8731; mid 0.8135; gap +0.0595 (SE 0.0169) |
| P8, 98c asks | n 218; hit 0.9450; mid 0.9683 |
| P10, tight sides in band | NFL total 94 of 103; NFL spread 137 of 150; NCAAF total 50 of 171; NCAAF spread 106 of 290 |

## Traps met

- `tl2.jsonl` has three time formats in December (`…-08:00`, `….123456-08:00`, and `YYYY-MM-DD HH:MM:SS PT` on two Dec 25 tags) and 181 rows with no time. Build the epoch from characters 0–9 and 11–18.
- Filtering to the ask band before or after `unique` changes the protected-leg count by one (237 against 238).
- The start time in `plc_q.jsonl` exists only for contracts the tracker quoted, so the after-start class is undercounted. CLA-185 has the wider join.
- Inside `X | add/(map(select(.c != null))|length)` the inner `map` sees the numbers, not the rows; filter rows first.
- The files in `data/raw/weekend_football/20261226T1820/` are named by hash, not by series; read them all and filter on the ticker.
- A summary that rounds a null sum (`null * 10000`) stops the program on tickets with no legs of a class; default with `// 0`.
- The 30c bid threshold in the report was chosen on the full sample.
