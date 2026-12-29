# CLA-281 scripts — B. Pricing, Devigging & Execution prototype

Worker 5, 2026-12-27. Research and shadow only.

## Files

| File | What it is | Executed? |
|---|---|---|
| `cla281_pricing_proto.py` | Prototype: two-sided Kalshi devig (mid, proportional, power), leg tiering, fair and worst-acceptable price, tail-total/spread table pricing, ticket audit (Protected Picks, `*PROT`, NCAAB exclusion, spread cost, multiplier retention), ceiling-rung cap rule, Dabble 16-leg check | **No** (`python3` refused in this runner) |
| `test_cla281_pricing_proto.py` | 19 unit tests; golden values come from the jq passes below and from rows of the saved panels | **No** |
| `out/stage_a_panel.jsonl` | 32,368 graded tracked Kalshi legs (NBA, NHL props; NCAAB game lines), Dec 3–26, one `cla281.price_leg.v1` row each | Written by an earlier attempt of this brief (10:08 PT); program not saved; field semantics verified below |
| `out/shadow_price_legs_2026-12-27.jsonl` | 787 Dec 27 NBA/NHL legs in the same schema, `result` null (forward test) | Same |
| `out/stage_c_placed_tickets.jsonl` | 224 placed Kalshi combo tickets (Dec 1–25) in `cla281.price_ticket.v1` | Same; `stake_usd` is a constant 10 placeholder and `won` is filled on 4 rows only, so stake and outcome columns are **not** usable |
| `out/tail_{mlb,nfl,nba,ncaab,ncaaf,nhl}.jsonl` | 195,714 walk-forward tail legs (totals: `T_CEIL`, `T_FLOOR`; spreads: `S_FAVCAP`, `S_DOGCAP`) | Same |

### Field checks on the saved panels (done this run)

- `p_prop` = ask / (ask + 1 − bid); `p_power` = ask^k with ask^k + (1 − bid)^k = 1. Both reproduced to 4 dp on three rows (`test_power_and_proportional_match_panel_rows`).
- `mid` = (ask + bid)/2; `tight` = ask − bid ≤ 5c; `p_leg` = mid when tight.
- `model_gap_pp` = 100 × (`cal_p` − `p_leg`) (two rows checked).
- `worst_ask` = ceil-to-cent(`p_leg` + 0.02) (three rows checked).
- `ln_ask_over_mid` = ln(ask/mid).
- Tail rows: `pn` = normal centred on the line with a per-sport SD (the live sharp-anchor shape); `pt` = earlier-games line-relative table (half counts appear, consistent with ties counted half); `pq` = a second table variant whose construction cannot be recovered from the values; `n` = earlier games in the table (expanding, strictly before the slate date). Spread rows carry `pb` (table split by spread bucket `bd`, `nb` games) and `pm` instead of `pq`. Treat `pq` and `pm` as unspecified comparison arms. The prototype implements `pt` as specified in `LineTable`; check it against `out/tail_*.jsonl` before any use.

## jq programs used for the report (run from `out/`)

All are single-line; paste inline (this runner refuses `jq -f`).

Shared helpers (prefix of each program):

```
def gap(p): . as $a | ($a|length) as $N | if $N<2 then {n:$N} else ($a|map(.result - (p))|add/$N) as $g | ($a|group_by(.slate)|map(map(.result - (p) - $g)|add)) as $S | ($S|length) as $D | {n:$N, d:$D, hit:($a|map(.result)|add/$N*10000|round/100), claim:($a|map(p)|add/$N*10000|round/100), gap:($g*10000|round/100), se:((($D/($D-1))*($S|map(.*.)|add))|sqrt/$N*10000|round/100)} end;
def br(p): map(pow(.result - (p);2))|add/length*10000|round/10;
def pd(p;q): . as $a | ($a|length) as $N | ($a|map(pow(.result-(p);2)-pow(.result-(q);2))|add/$N) as $g | ($a|group_by(.slate)|map(map(pow(.result-(p);2)-pow(.result-(q);2)-$g)|add)) as $S | ($S|length) as $D | {d:($g*10000|round/100), se:((($D/($D-1))*($S|map(.*.)|add))|sqrt/$N*10000|round/100)};
```

(For tail files replace `.result` with `.y` and `.slate` with `.d`.) Standard errors are date-clustered: per-date sums of centred residuals, sandwich variance with a D/(D−1) factor.

1. Cells by group × side × mid band (report table 3.1):
   `jq -s -c '<helpers> map(select(.tight and .result!=null and .mid!=null and .p_power!=null) | .grp=(if .sport=="ncaab" then "ncaab" else "nba_nhl" end) | .band=(if .mid<0.85 then "lt85" elif .mid<0.90 then "85_90" elif .mid<0.95 then "90_95" elif .mid<0.98 then "95_98" else "98p" end)) | map(select(.band!="lt85")) | group_by([.grp,.side,.band]) | map({g:.[0].grp, s:.[0].side, b:.[0].band, n:length, gmid:gap(.mid), gpow:gap(.p_power), gprop:gap(.p_prop), gask:gap(.ask), bmid:br(.mid), bpow:br(.p_power), pow_mid:pd(.p_power;.mid), gcal:(map(select(.cal_p!=null))|gap(.cal_p))})[]' stage_a_panel.jsonl`
2. Legs each arm rates 90%+ (table 3.2): `map(select(.result!=null and .ask!=null) | .grp=…) as $A | ["mid","p_power","p_prop","ask","cal_p"] as $arms | [$A|group_by(.grp)[] | . as $G | $arms[] | . as $k | {grp:$G[0].grp, arm:$k, tight:($G|map(select(.tight and .[$k]!=null and .[$k]>=0.90))|gap(.[$k]))}][]`
3. Walk-forward devig-mode selector (table 3.3): per cell `grp/side/band(85,90,95)`, for each test date after the first five, pick the arm among mid, power, proportional with the lowest summed Brier on earlier dates; score against the mid. Program body: `(map(.slate)|unique) as $D | [ $D[5:][] as $t | (map(select(.slate < $t)) | group_by(.cell) | map({key:.[0].cell, value:(. as $c | {mid:($c|map(pow(.result-.mid;2))|add), power:($c|map(pow(.result-.p_power;2))|add), prop:($c|map(pow(.result-.p_prop;2))|add)} | to_entries | min_by(.value) | .key)}) | from_entries) as $pick | .[] | select(.slate==$t) | (($pick[.cell]) // "mid") as $m | {d:.slate, grp, y:.result, mid, pw:.p_power, p:(if $m=="mid" then .mid elif $m=="power" then .p_power else .p_prop end)} ]` then paired Brier by group.
4. Tail totals (table 4.1): `cat tail_*.jsonl | jq -s -c 'map(select(.pt!=null and .pq!=null)) | <helpers> group_by([.sp,.fam]) | map({…, n90:(map(select(.pn>=0.90))|gap(.pn)), t90:(map(select(.pt>=0.90))|gap(.pt)), q90:(…pq…), mn90:(map(.pm=([.pn,.pt]|min)|select(.pm>=0.90))|gap(.pm))})[]'`
5. Tail spreads (table 4.2): same with `select(.fam|startswith("S_"))` and arms `pn`, `pt`, `pb`, `pm`.
6. NHL by offset (table 4.3): `map(select(.sp=="nhl")) | group_by([.fam,.o]) | map({fam, o, n, hit, pn, pt, pq, thr})`.
7. Ticket golden values (unit test `test_spread_retention_and_cost`): `jq -n -c '[[0.93,0.92],[0.95,0.93],[0.92,0.90]] | map({a:.[0], b:.[1], m:((.[0]+.[1])/2)}) | …'` → prod_ask 0.81282, prod_mid 0.791245, retention 0.97346, 16-leg retention 0.86634, spread cost on $10 = $0.3355, expected misses 0.225. Power devig golden rows: (0.91, 0.90) → 0.9072; (0.94, 0.91) → 0.9329; (0.92, 0.89) → 0.9122.

## Traps

- A tracked wide quote's mid is not a probability (CLA-125); the prototype leaves `p_leg` null on wide quotes and the tier reads `WIDE`.
- `stage_c_placed_tickets.jsonl` stake and `won` columns are placeholders. Rebuild ticket outcomes from `data/real_kalshi_combos.jsonl` or `research/loss_autopsy/legs_all.jsonl` before any ticket-level result claim.
- Spread rows have no `pq`; a filter on `.pq!=null` silently drops every spread row.
