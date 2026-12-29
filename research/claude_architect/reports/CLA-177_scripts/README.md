# CLA-177 scripts and extracts

Support files for `../cla-177_walk_forward_validation_findings.md` (walk-forward validation of the six "Findings" in `research/discovery/all_sport_booster_universe.md`, section 3).

Everything was computed on 2026-12-27 with single-line inline `jq` (the runner refuses `python3`, `duckdb` and `jq -f`). No database, network call, RFQ or order. Paths below are relative to `research/claude_architect/reports/`.

## Files

| File | Content |
|---|---|
| `tl.jsonl` | 16,603 ticket-leg rows from the 528 fully graded tickets in `CLA-101_scripts/tickets.jsonl`. Fields: `tk, tag, ld` (slate), `ts, stake, contracts, nl, ng` (games on the ticket), `m, s, a` (side ask at placement), `p, o` (hit / miss / void), `sp, ser, d` (leg game date), `g` (game key), `u`, `kg` (legs from that game on this ticket), `rg` (rank within the game by ask, 1 = highest ask) |
| `cla177_addon_checks.py` | Prototype of report section 6.3. **Never executed.** |

Inputs reused: `CLA-079_scripts/obs.jsonl` (pricing panel, fills and quotes, Nov 29 probe ladder under tags `probe*`), `CLA-076_scripts/rfq_flat.jsonl` (GB-145), `CLA-101_scripts/tickets.jsonl`, `CLA-055_scripts/legs_graded.jsonl` (Dabble).

## Shared definitions

Standard leg filter: `select(.sp!="cwbb" and .a!=null and .a>0.03 and .a<0.995 and (.o=="hit" or .o=="miss"))` (13,138 rows, 386 tickets, 7,669 unique `[m, s]`).

```
def cls: if (.ser|test("PROT")) then "prot_yes" elif (.ser|test("TEAMTOTAL")) then "team_total" elif (.ser|test("TOTAL")) then "game_total" elif (.ser|test("SPREAD")) then "spread" elif (.ser|test("GAME|1H|RACE")) then "moneyline" elif .s=="yes" then "prop_yes" else "prop_no" end;
def cse: (group_by(.d) | map({s: (map(.y - .a)|add), n: length})) as $C | ($C|map(.n)|add) as $N | (($C|map(.s)|add)/$N) as $e | ($C|length) as $D | {n: $N, dates: $D, ask:((map(.a)|add/length)*1000|round/1000), hit:((map(.y)|add/length)*1000|round/1000), diff_pp: ($e*1000|round/10), se_pp: (if $D<2 then null else ((((($C|map((.s - $e*.n)*(.s - $e*.n))|add) * $D/($D - 1))|sqrt)/$N)*1000|round/10) end)};
def gj: reduce range(0; length) as $i (.; (.[$i][$i]) as $p | .[$i] |= map(. / $p) | . as $m | reduce (range(0; ($m|length)) | select(. != $i)) as $j (.; ($m[$j][$i]) as $f | .[$j] = [range(0; ($m[$j]|length)) as $k | ($m[$j][$k] - $f * $m[$i][$k])])) | map(.[-1]);
def ols($R; f): ($R|map(f)) as $X | ($R|map(.y)) as $Y | ($X[0]|length) as $k | [range(0;$k) as $i | ([range(0;$k) as $j | (([$X[]|(.[$i] * .[$j])]|add) + (if $i==$j then 0.000001 else 0 end))] + [([range(0;($X|length)) as $r | ($X[$r][$i] * $Y[$r])]|add)])] | gj;
def pr($b; f): ([f, $b] | transpose | map(.[0] * .[1]) | add);
```

`gj` is Gauss-Jordan on the augmented normal equations (ridge 1e-6, no pivoting); `ols($rows; [features])` returns the coefficients, no intercept.

## Builds and programs

**`tl.jsonl`:**

```
jq -c 'select(.gc==true) | . as $t | (.legs | group_by(.g) | map({key:.[0].g, value:length}) | from_entries) as $kg | (.legs | group_by(.g) | map(sort_by([(0 - (.a // 0)), .m]) | to_entries | map({key:(.value.m + ":" + .value.s), value:(.key+1)})) | add | from_entries) as $rk | .legs[] | {tk:$t.tk, tag:$t.tag, ld:$t.ld, ts:$t.ts, stake:$t.stake, contracts:$t.contracts, nl:$t.nl, ng:($kg|length), m, s, a, p, o, sp, ser, d, g, u, kg:$kg[.g], rg:$rk[.m + ":" + .s]}' CLA-101_scripts/tickets.jsonl > CLA-177_scripts/tl.jsonl
```

**Pricing panel filter (report 3.2–3.5):** `[.[]|select(.src!="gb145" and .all_core and .n!=null and .n_priced==.n and .A!=null and .day!=null and .P>0)]` on `CLA-079_scripts/obs.jsonl` gives 344 rows, 21 days. Then `u = ln(1/A)`, `y = ln(P/A)`, `h1 = max(u - ln 20, 0)`, `h2 = max(u - ln 300, 0)`, `h3 = max(u - ln 3000, 0)`, `x = n - n_games`, `ll = ln(n / n_games)`.

**Walk-forward model comparison (3.4):** test days are `$D[5:]`; for each, fit on `day < $d`:

```
[$D[5:][] as $d | ($R|map(select(.day<$d))) as $T | ols($T; [.h1,.h2,.h3]) as $b4 | ols($T; [.h1,.h2,.h3,.x]) as $b5 | ols($T; [.h1,.h2,.h3,.ll]) as $b6 | ols($T; [.h1,.h2,.h3,(.h1 * .ll)]) as $b7 | $R[] | select(.day==$d) | {day, u, x, ll, e0:.y, e1:(.y - (0.002 + 0.057 * .x)), e2:(.y - (0.002 + (if .x>0 then 0.057 else 0 end))), e4:(.y - pr($b4;[.h1,.h2,.h3])), e5:(.y - pr($b5;[.h1,.h2,.h3,.x])), e6:(.y - pr($b6;[.h1,.h2,.h3,.ll])), e7:(.y - pr($b7;[.h1,.h2,.h3,(.h1 * .ll)]))}]
```

Jackknife SE: refit leaving out each day, `sqrt((D-1)/D * sum((b_d - mean)^2))`.

**Stage table (4.1):** add `st = if .kg==1 then "solo" elif .rg==1 then "first" else "added" end`, `unique_by([.m,.s,.st])`, group, `cse`.

**Blocks and conditional rows (4.2):**

```
group_by([.tk,.g]) | map(select(length>=2 and length==.[0].kg) | {sig:(map(.m+":"+.s)|sort|join("|")), d:.[0].d, k:length, legs:sort_by(.rg)}) | unique_by(.sig) | . as $B | [$B[] | . as $b | range(1; $b.k) as $i | {d:$b.d, i:$i, a:$b.legs[$i].a, y:$b.legs[$i].y, cls:$b.legs[$i].cls, key:($b.legs[$i].m+":"+$b.legs[$i].s), cond:([$b.legs[0:$i][]|.y]|all(.==1)), req:([1, ($b.legs[$i].a * 1.057)]|min)}]
```

Walk-forward Brier: block ratio `(sum y + 50) / (sum product + 50)` on earlier dates; added-leg offset `sum(y - a) / (n + 200)` on earlier dates, overall and by class.

**Class by sport, and walk-forward class-sport offset (4.3, 4.5):** unique legs = `group_by([.m,.s]) | map(min_by(.ts))`; offset per `cls + "/" + sport` cell `sum(y - a) / (n + 200)` on `d < $d`, prediction clamped to [0.01, 0.995].

**Zone efficiency (4.8):** tickets with every leg passing the standard filter (319); `A` = product of the leg asks; zone slope 1 / 0.851 / 0.567 / 0.160 at `ln 20`, `ln 300`, `ln 3000`; `req = exp(slope * ln a)`.

**Tick grid and quote dispersion (3.6, 3.7):** fills `select(.src=="fill" and .P>0)`; on-grid test `(((.P*10000)|round) - (.P*10000)|fabs) < 0.000001` below 0.00995, same with 1000 at or above. Multi-quote rows `select(.src!="gb145" and (.quotes|length)>=2 and .P>0)`; gaps `ln(sorted[1]/sorted[0])`, `ln(median/sorted[0])`.

**GB-145 same-second ratio (3.1):** the "robust statistics" program in `CLA-076_scripts/README.md`, unchanged.

**Dabble pairs (4.9):** `unique_by(.key)`, keep rows with a decimal `d > 1`, `q0 = 1/d` in (0.02, 0.98), `z = (hit - q0)/sqrt(q0(1 - q0))`; per date, same-event pair sum `sum over events of ((sum z)^2 - sum z^2)/2`, same for players inside events and for the whole date; pooled ratio of sums.

## Check values

| Quantity | Value |
|---|---|
| Pricing panel | 344 rows (245 fills, 99 quotes), 21 days, 11 in-game; 219 test rows on 16 days |
| Walk-forward MAE, all test rows | M0 0.631, M1 1.103, M2 0.591, M4 0.306, M5 0.310, M6 0.300, M7 0.290 |
| MAE under 25x (n = 21) | M0 0.068, M1 0.711, M2 0.081, M4 0.068, M7 0.068 |
| Full-sample M4 | 0.149, 0.284, 0.407 |
| M5 per-same-game-leg coefficient | 0.0006 (jackknife SE 0.0024) |
| M7 stack coefficient | 0.058 (SE 0.015), leave-one-day-out range 0.047–0.067 |
| Short stacked tickets, up to 4 legs per game | n 24, 10 days, mean y −0.002 (SE 0.021) |
| GB-145 reference maker | independent n 20 median 0.0020; same-game n 8 median 0.0593, mean 0.0516 |
| Fills on grid | 323 of 328 below $0.01; 173 of 177 at or above |
| Multi-quote rows | 96; second-best gap median 0.175; median-quote gap 0.573; 21 of 22 fills at best |
| Stage table | solo 1,141 (−0.7, SE 1.7); first 1,766 (+0.7, 0.6); added 5,515 (−0.7, 0.6) |
| Blocks | 2,037 unique on 42 dates; k = 2: 731, product 0.683, joint 0.713 |
| Conditional added legs | 5,259 rows, 3,861 unique legs, ask 0.870, hit 0.866, break-even 0.919 |
| Walk-forward Brier, blocks (1,945) | product 0.19830; ×1.057 0.19923; per-leg 0.22002; ratio 0.19892 |
| Walk-forward Brier, legs (7,282) | ask 0.11807; class-sport offset 0.11813; at 90c+ (2,899) 0.07032 against 0.07020 |
| Team-level legs at 90c+, NCAAB excluded | 194 legs, 14 misses |
| NCAAB game totals at 90c+ | 135 legs, ask 0.924, hit 0.852 |
| Legs at 97c+ / 98.5c+ | 268 with 12 misses / 52 with 3 misses |
| Ticket zones | 47 / 126 / 123 / 23 tickets; hit 0.891 / 0.857 / 0.831 / 0.836; break-even 0.898 / 0.877 / 0.907 / 0.973 |
| Dabble | 293 legs; same event, different player 481 pairs +0.025; cross event 4,194 pairs +0.002 |

## Traps

- The test tickets pre-date the Dec 26 discovery. It is an out-of-sample check on other days, not a forward test.
- `obs.jsonl` `quotes` holds prices only; the maker is recorded on 20 real fills, none below 44x posted.
- The curve knots (20x, 300x, 3,000x) were chosen on the full sample in CLA-079; only the slopes are refit walk-forward here.
- A `*PROT` "added leg" shortfall is mostly a price-level effect: inside the 90–95c band the first-leg and added-leg gaps are −6.9 and −8.4 points.
- Counting team-level legs at 90c+ from the stage table double counts legs that are solo on one ticket and added on another (211 rows against 194 unique legs).
- A jq object value written as `key:(a) / b` fails to compile; wrap the whole expression in parentheses.
