# CLA-175 scripts and extracts

Everything here was produced on 2026-12-27 with read-only, single-line inline `jq` (the runner refuses `python3`, `duckdb` and `jq -f`). No database, RFQ, order or network endpoint was touched. Paths are relative to the repo root.

## Files

| File | Rows | Content |
|---|---|---|
| `lg.jsonl` | 737 | One row per `leg_grades` row of `data/real_kalshi_combos.jsonl` (combo tickets): ticket ticker, tag, grading time, counts, legs `{m, s, a side_ask, p, o outcome, sp, ser}` |
| `meta.jsonl` | 1,429 | One row per non-grading ledger row: ticket ticker, tag, stake (all-in dollars), contracts, timestamps, posted multiple |
| `tl.jsonl` | 18,202 | **Ticket-leg table.** One row per graded leg (hit or miss) of the 561 fully graded tickets, Sep 23 – Dec 26. Ticket fields: `tk`, `tag`, `ts` (earliest placement stamp), `stake`, `contracts`, `ld` (slate), `n` (legs), `ng` (games). Leg fields: `m`, `s`, `a` (ask at placement), `y` (1 hit), `sp`, `ser`, `g` (game key), `d` (game date), `k` (legs from the same game on this ticket), `cls` |

`cls`: `PROT_YES` (series contains PROT, side yes), `TAIL` (series contains TOTAL, SPREAD or WINMARGIN), `ML` (other game-level series), `NO_CEIL` (player series, side no), `YES_PROP` (player series, side yes, not protected).

Independent leg = `k == 1` (the only leg from its game on that ticket). Same-game leg = `k >= 2`.

Standard filter: `select(.sp != "cwbb" and .a != null and .a >= 0.85 and .a < 0.995)`, then one row per `[m, s, independent flag]`.

## Build

```
grep '"row_type"' data/real_kalshi_combos.jsonl | jq -c 'select(.ticket_type == "combo") | {tk: .ticker, tag, ga: .graded_at, gc: .graded_complete, nl: .n_legs, nh: .n_hit, nm: .n_miss, nv: .n_void, nu: .n_unfinalized, legs: (.legs | map({m: .market_ticker, s: .side, a: .side_ask, p: (.p_cal // .cal_use // .model_p), o: .outcome, sp: .sport_from_series, ser: .series}))}' > lg.jsonl

grep -v '"row_type"' data/real_kalshi_combos.jsonl | jq -c '{tk: (.ticker // .market_ticker), mtag: .tag, stake: (.stake // .stake_allin // .allin // .all_in), contracts, tm: (.target_multiple // .multiplier), pm: .posted_mult, fm: .filled_allin_mult, ts: (.ts_pt // .placed_at // .created_time), sd: .slate_date, won, pnl, price: (.price // .yes_price // .fill_price // null), coll: (.collection // .collection_ticker // null)} | select(.tk != null)' > meta.jsonl

cat lg.jsonl meta.jsonl | jq -s -c '{"JAN":"01","FEB":"02","MAR":"03","APR":"04","MAY":"05","JUN":"06","JUL":"07","AUG":"08","SEP":"09","OCT":"10","NOV":"11","DEC":"12"} as $mm | group_by(.tk) | map(([.[]|select(.legs != null and .ga != null)] | sort_by([(.gc == true), .ga]) | last) as $g | select($g != null and $g.gc == true) | ([.[]|select(has("mtag"))]) as $m | ($g.legs | map(. + {g: (.m|split("-")|.[1])} | . + {d: ("20" + .g[0:2] + "-" + ($mm[.g[2:5]] // "00") + "-" + .g[5:7])})) as $L | ($L | group_by(.g) | map({key: .[0].g, value: length}) | from_entries) as $K | ($L | group_by(.d) | max_by(length) | .[0].d) as $ld | {tk: ($g.tk|split("-")|.[1]), tag: ($g.tag // ($m|map(.mtag)|map(select(. != null))|first)), ts: ($m|map(.ts)|map(select(. != null))|map(tostring)|min), price: ($m|map(.price)|map(select(. != null))|first), pm: ($m|map(.pm)|map(select(. != null))|first), stake: ($m|map(.stake)|map(select(. != null and . > 0))|first), contracts: ($m|map(.contracts)|map(select(. != null and . > 0))|first), ld: $ld, n: ($L|length), ng: ($K|length)} as $T | $L[] | select(.o == "hit" or .o == "miss") | (.ser|test("PROT")) as $prot | (.ser|test("TOTAL|SPREAD|WINMARGIN")) as $tail | (.ser|test("GAME|TOTAL|SPREAD|WINMARGIN|1H|1Q|1P")) as $gl | $T + {m, s, a, y: (if .o == "hit" then 1 else 0 end), sp, ser, g, d, k: $K[.g], cls: (if $prot and .s == "yes" then "PROT_YES" elif $prot then "PROT_NO" elif $tail then "TAIL" elif $gl then "ML" elif .s == "no" then "NO_CEIL" else "YES_PROP" end)})  | .[]' > tl.jsonl
```

## Programs

Date-clustered difference between hit rate and ask (used in every bucket table):

```
def cse: (group_by(.d) | map({s: (map(.y - .a)|add), n: length})) as $C | ($C|map(.n)|add) as $N | (($C|map(.s)|add)/$N) as $e | ($C|length) as $D | {n: $N, dates: $D, ask: ((map(.a)|add)/$N*1000|round/10), hit: ((map(.y)|add)/$N*1000|round/10), diff_pp: ($e*1000|round/10), se_pp: (if $D > 1 then (((($C|map((.s - $e*.n)*(.s - $e*.n))|add) * $D/($D - 1))|sqrt)/$N*1000|round/10) else null end)};
```

Bucket table by class and independence (report 4.1): standard filter, add `ind` and `band`, `group_by([.m, .s, .ind]) | map(.[0])`, then `group_by([.cls, .ind]) | map(cse)`.

Walk-forward calibration (report 4.3). Rows sorted by game date; for each date the offsets come only from earlier dates; test rows are dated Dec 1 or later; offset = sum(y - a) / (n + 200):

```
jq -s -c '[.[] | select(.sp != "cwbb" and .a != null and .a >= 0.85 and .a < 0.995) | . + {ind: (if .k == 1 then "I" else "S" end)}] | group_by([.m, .s, .ind]) | map(.[0]) | group_by(.d) | sort_by(.[0].d) | reduce .[] as $G ({cells: {}, acc: {}}; . as $st | ($G | map(. as $r | ($st.cells[$r.cls] // {s: 0, n: 0}) as $c1 | ($st.cells[$r.cls + "|" + $r.ind] // {s: 0, n: 0}) as $c2 | ($st.cells["ind|" + $r.ind] // {s: 0, n: 0}) as $c3 | def cl: if . > 0.995 then 0.995 elif . < 0.5 then 0.5 else . end; {seg: ([$r.cls, "ALL"] + (if $r.a >= 0.90 then ["A90"] else [] end) + (if ($r.cls == "TAIL" or $r.cls == "NO_CEIL") then ["BOOST_" + $r.ind] else [] end)), y: $r.y, p0: $r.a, p1: (($r.a + $c1.s/($c1.n + 200))|cl), p2: (($r.a + $c2.s/($c2.n + 200))|cl), p3: (($r.a + $c3.s/($c3.n + 200))|cl), test: ($r.d >= "2026-12-01")})) as $P | .acc = (reduce ($P[] | select(.test)) as $p (.acc; reduce $p.seg[] as $sg (.; .[$sg] = ((.[$sg] // {n: 0, y: 0, a: 0, b0: 0, b1: 0, b2: 0, b3: 0, q1: 0, q2: 0}) | .n += 1 | .y += $p.y | .a += $p.p0 | .q1 += $p.p1 | .q2 += $p.p2 | .b0 += (($p.y - $p.p0)*($p.y - $p.p0)) | .b1 += (($p.y - $p.p1)*($p.y - $p.p1)) | .b2 += (($p.y - $p.p2)*($p.y - $p.p2)) | .b3 += (($p.y - $p.p3)*($p.y - $p.p3)))))) | .cells = (reduce $G[] as $r (.cells; .[$r.cls] = ((.[$r.cls] // {s: 0, n: 0}) | .s += ($r.y - $r.a) | .n += 1) | .[$r.cls + "|" + $r.ind] = ((.[$r.cls + "|" + $r.ind] // {s: 0, n: 0}) | .s += ($r.y - $r.a) | .n += 1) | .["ind|" + $r.ind] = ((.["ind|" + $r.ind] // {s: 0, n: 0}) | .s += ($r.y - $r.a) | .n += 1)))) | .acc' tl.jsonl
```

Residual correlation by pair type (report 5). One row per `[m, s]` with ask 0.80–0.995; residual = y − ask − class mean within the chronological fold; pair sums come from group sums, `(S*S − Q)/2`; unit = player segment for four-segment tickers, series otherwise:

```
def ps: {s: (map(.r)|add), q: (map(.r*.r)|add), n: length} | {pp: ((.s*.s - .q)/2), np: (.n*(.n - 1)/2)};
```

Per date: `unit` = sum over `[g, u]` groups; `game` = sum over `g` groups minus `unit`; `cross` = whole date minus sum over `g` groups. Correlation = pair covariance ÷ mean squared residual, SE clustered by date.

Price test on real fills (report 3.2). Per ticket: `A` = product of leg asks (tickets with every leg priced and graded), `P` from the all-in cost per contract `c = stake / contracts` by inverting `c = P·(1 + 0.07·(1 − P))`: `P = (1.07 − sqrt(1.1449 − 0.28·c)) / 0.14`. Error = `ln(predicted / P)`. Models: product; product × 1.002; product × 1.002 × exp(0.0573 × (n − ng)); product × 1.002 × exp(0.0573 × games holding 2+ legs); product + median earlier gap at posted ≥ 100; `0.00057 + 1.129·A`; product × exp(median earlier ln ratio). Test tickets are dated Dec 11 or later; "post" = placed after 2026-12-26T17:19 PT.

Experiment legs graded (report 6). Outcome map used with `CLA-076_scripts/rfq_flat.jsonl` (soccer legs left out; scores from `research/live_game/capture/2026-12-26.jsonl`, rows with `is_final` true; player legs from graded Dec 26 tickets in `tl.jsonl`; Tre Jones 20+ points from `CLA-173_scripts/dec26.jsonl`):

```
{"KXNHLTOTAL-26DEC26PITCAR-10":0,"KXNHLTOTAL-26DEC26CBJWSH-10":0,"KXNHLTOTAL-26DEC26VGKSJ-10":1,"KXNHLTOTAL-26DEC26TBFLA-10":1,"KXNHLTOTAL-26DEC26NYIBOS-10":1,"KXNHLTOTAL-26DEC26UTALA-3":1,"KXNCAAFSPREAD-26DEC26MINNUCF-MINN18":1,"KXNBATOTAL-26DEC26NOPBKN-242":1,"KXNBATOTAL-26DEC26TORORL-236":1,"KXNBASPREAD-26DEC26NOPBKN-NOP12":1,"KXNBAREBPROT-26DEC26DETCHI-DETATHOMPSON9-4":0,"KXNBAREBPROT-26DEC26DETCHI-CHINCLAXTON9-2":1,"KXNBASPREAD-26DEC26DETCHI-CHI25":1,"KXNBATOTAL-26DEC26DETCHI-255":1,"KXNBAPTSPROT-26DEC26DETCHI-CHITJONES30-20":1,"KXNBA3PTPROT-26DEC26DETCHI-DETDJENKINS24-1":0}
```

Dec 26 finals used: NHL TB@FLA 1–4, NYI@BOS 2–5, CBJ@WSH 4–6, PIT@CAR 2–8, UTA@LA 0–4, VGK@SJ 3–4; NBA NO@BKN 110–113, TOR@ORL 84–94, DET@CHI 115–106; NFL WSH@MIN 17–10.

## Golden values

| Quantity | Value |
|---|---|
| Tickets / slates / graded ticket-leg rows in `tl.jsonl` | 561 / 67 / 18,202 |
| Rows after the standard filter / unique `[m, s, flag]` | 10,111 / 5,477 |
| Independent legs, hit minus ask | −0.1 pp (SE 1.5), n 532 |
| Same-game legs, hit minus ask | −0.0 pp (SE 0.5), n 4,945 |
| `PROT_YES` same-game | ask 91.2, hit 86.9, −4.3 pp (SE 0.8), n 589 |
| Walk-forward Brier, all test legs (n 3,834) | ask 0.08915; class offset 0.08910; class × flag 0.08914; flag only 0.08926 |
| Correlation: same unit / same game other unit / other game | 0.178 (0.025) / 0.007 (0.005) / −0.002 (0.001) |
| Price test before the experiment (n 122, 10 days), MAE | product 0.626; per same-game leg 1.233; earlier additive floor 0.261 |
| Price test under 25x posted (n 21) | product MAE 0.070, bias −0.009 |
| Experiment variants graded (soccer left out) | independent 12 of 18 won; same-game 8 of 12 won |
| NHL NO Over 9.5 exact rate by season | 92.38 / 92.61 / 92.91 / 92.33 (2026-27 to Dec 22) |
