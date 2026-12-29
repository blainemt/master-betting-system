# CLA-076 scripts and extracts

Everything here was produced with read-only `jq` over `research/discovery/gb145_rfq_experiments/` (Python and DuckDB are denied in the parallel runner). No RFQ, order, database or live endpoint was touched.

## Files

| File | Rows | Content |
|---|---|---|
| `rfq_flat.jsonl` | 40 | One row per RFQ, time-ordered. `t` = seconds since midnight PT, `base` flag, `legs[]` with `ser`, `game`, `side`, side-adjusted `ask` and `bid`, `sz` (displayed yes-ask size), `mk` = maker (8 chars) to best YES price, `q[]` raw quotes (`nb` no_bid, `yb` yes_bid, `c` contracts) |
| `var_maker.jsonl` | 34 | One row per variant: added-leg asks, class, naive log lift, and for 8 makers the variant price `pv`, own previous and next base (`pp`, `pn`), gaps in seconds, and `ln M` under previous, next and time-interpolated base |
| `haircut_seed_obs.jsonl` | 31 | Single-leg additions in `rfq_haircut_obs.v1` layout for maker `3bfc7aa4`: `ln_rho`, `credit_e1`, `stale_flag`, `maker_present` |
| `FBQ_proposed_rfq_haircut_mapper.txt` | | Freebuff prompt (five sections required by `validate_queue_brief.py`). Not registered; register through `queue_lock.py` |
| `collector_spec_template.json` | | Block layout for an authorised collector session. Design only |

## Definitions

- `yes_price = 1 - no_bid`.
- `rho = yes_price / product(side asks of all legs, read in the same second)`.
- E1 credit of the added legs = `exp(-(ln rho - 0.0020))`, 0.0020 being the reference maker's median `ln rho` on independent tickets.
- E2 log-credit = `ln(P_base / P_variant) - sum ln(1/ask_added)`, with the base from the same maker (previous, next, or time-interpolated).
- Same-game = an added leg whose game key is one of the base's four (`DETCHI`, `MEMLAC`, `PHXDAL`, `WASMIN`).

## Programs (single-line jq; keep apostrophes out)

Flatten both rounds:

```
jq -s -c 'add | map({name, t:(.ts_pt[11:19]|split(":")|map(tonumber)|(.[0]*3600+.[1]*60+.[2])), hms:.ts_pt[11:19], base:((.legs|length)==4), legs:[.legs[]|{tk:.ticker, ser:(.ticker|split("-")|.[0]), game:(.event_ticker|split("-")|.[1]|.[7:]), side, ask:(if .side=="yes" then .yes_ask else .no_ask end), bid:(if .side=="yes" then .yes_bid else .no_bid end), sz:.yes_ask_size}], mk:(.per_maker_price|with_entries(.key|=.[0:8])), q:[.quotes[]|{m:.creator_id[0:8], nb:(.no_bid_dollars|tonumber), yb:(.yes_bid_dollars|tonumber), c:(.no_contracts_fp|tonumber)}]}) | sort_by(.t) | .[]' rfq_round1_results.json rfq_round2_results.json > rfq_flat.jsonl
```

Same-second ratio for the reference maker, every RFQ:

```
jq -c '([.legs[].ask]|reduce .[] as $x (1;.*$x)) as $pa | [.hms, .name, $pa, (if .mk["3bfc7aa4"] then [.mk["3bfc7aa4"], (.mk["3bfc7aa4"]/$pa), (.mk["3bfc7aa4"]/$pa|log)] else "ABSENT" end)]' rfq_flat.jsonl
```

Robust statistics of `ln rho` by class (median, MAD, count within 0.001 of the median):

```
jq -s -c 'def med: sort | if length%2==1 then .[(length-1)/2] else ((.[length/2-1]+.[length/2])/2) end; def st: (med) as $m | {n:length, median:$m, mad:(map((.-$m)|fabs)|med), mean:(add/length), within:([.[]|select(((.-$m)|fabs)<=0.001)]|length)}; ["DETCHI","MEMLAC","PHXDAL","WASMIN"] as $bg | [.[] | select(.mk["3bfc7aa4"]!=null) | {base, sg:(if .base then false else ([.legs[4:][].game]|any(. as $g|$bg|index($g))) end), lr:((.mk["3bfc7aa4"]/([.legs[].ask]|reduce .[] as $x (1;.*$x)))|log)}] | {indep:([.[]|select((.base|not) and (.sg|not))|.lr]|st), same_game:([.[]|select(.sg)|.lr]|st)}' rfq_flat.jsonl
```

Base re-quote noise per maker:

```
jq -s -c '[.[]|select(.base)] as $B | ["3bfc7aa4","6105863f","1768041e"] | map(. as $m | {m:$m, px:[$B[]|.mk[$m]], dlog:[range(1;($B|length)) as $i | (($B[$i].mk[$m]/$B[$i-1].mk[$m])|log)]})' rfq_flat.jsonl
```

Pass-through slope and ties per maker (nearest own base), split by NHL and same-game:

```
jq -s -c '. as $V | ["3bfc7aa4","6105863f","1768041e","c1789477","<redacted>","e71b6228"] | map(. as $m | [$V[] | select(.mk[$m]!=null) | .mk[$m] as $x | select($x.pp!=null or $x.pn!=null) | (if $x.pn==null then $x.pp elif $x.pp==null then $x.pn elif $x.gap_prev<=$x.gap_next then $x.pp else $x.pn end) as $pb | {nhl:((.name|test("nhl";"i")) and ((.name|test("epl"))|not)), cls, naive, lnm:(($pb/$x.pv)|log), tie:((($pb-$x.pv)|fabs)<=0.0011)}] | {m:$m, groups:(group_by([.nhl, (.cls=="same_game")]) | map({nhl:.[0].nhl, same_game:(.[0].cls=="same_game"), n:length, beta:(([.[]|.naive*.lnm]|add)/([.[]|.naive*.naive]|add)), ties:([.[]|select(.tie)]|length)}))}) | .[]' var_maker.jsonl
```

Fee inside the contract count:

```
jq -s -c '[.[] | .q[] | select(.nb>0) | {c, pred:(5/((1-.nb)+0.07*(1-.nb)*.nb))}] | {n:length, floor_match:([.[]|select(((.pred*100|floor)/100 - .c|fabs) < 0.0051)]|length)}' rfq_flat.jsonl
```

Hold-out check (fit round 1, test round 2; round 2 starts at t = 61980):

```
jq -s -c 'def med: sort | if length%2==1 then .[(length-1)/2] else ((.[length/2-1]+.[length/2])/2) end; ["DETCHI","MEMLAC","PHXDAL","WASMIN"] as $bg | [.[] | select((.base|not) and .mk["3bfc7aa4"]!=null) | {r2:(.t>=61980), sg:([.legs[4:][].game]|any(. as $g|$bg|index($g))), lr:((.mk["3bfc7aa4"]/([.legs[].ask]|reduce .[] as $x (1;.*$x)))|log)}] | ([.[]|select((.r2|not) and (.sg|not))|.lr]|med) as $b0 | ([.[]|select((.r2|not) and .sg)|.lr]|med) as $s0 | {b0:$b0, s0:$s0, test_indep:([.[]|select(.r2 and (.sg|not))|((.lr-$b0)|fabs)]|med), test_sg:([.[]|select(.r2 and .sg)|((.lr-$s0)|fabs)]|med)}' rfq_flat.jsonl
```

## Check values

| Quantity | Value |
|---|---|
| RFQs / quotes / makers | 40 / 206 / 15 |
| Reference maker `ln rho`, 20 independent variants | median 0.0020, MAD 0.0006, 14 within 0.001 |
| Same-game `ln rho`, n = 8 | median 0.0593, mean 0.0516 |
| Interpolated log-credit, same-game | mean -0.0594, SD 0.0113 |
| Reference maker absent | 6 of 34 variants; 4 of 7 with added ask >= 0.99 |
| `6105863f` NHL slope / ties | 0.047 / 6 of 11 |
| Fee formula floor match | 192 of 206 |
| Hold-out median abs error | 0.0006 independent (n = 9), 0.0092 same-game (n = 5) |
