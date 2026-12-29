# CLA-360 scripts — leg-selection rules from live RFQ multiplier experiments

Worker 2, 2026-12-27, 7:52–8:30 PM PT. Every program below ran inline in `jq` (one line each, re-wrapped here for reading). `python3` was refused in this session, so nothing in Python was executed. No database was opened, no RFQ was sent, no results for games on or after Dec 27 were read (Dec 27 rows contribute **prices only**).

## Files

| File | Rows | What |
|---|---|---|
| `tix_raw.jsonl` | 105 | Placed Kalshi combos Dec 23–27 with posted multiple, fill multiple and a leg array (ticker, side, ask, bid, sport, game, phase, start). From `data/real_kalshi_combos.jsonl`, rows carrying `posted_mult`. No outcome fields. |
| `tix_feat.jsonl` | 104 | Per-ticket features: log posted `u`, log fill `q`, log-multiple by leg class `U.{prot,noP,noG,yes}`, legs per game, live count, widths |
| `marginal_blocks.jsonl` | 61 | Consecutive rungs of each ladder wave (same date, same tag stem): added legs, overlap, `du`, `dq`, `ds` (log-survival at `p_hit`), credit = dq/du, `dlnEV` |
| `ticket_ev.jsonl` | 64 | Dec 26–27 tickets: survival at `p_hit`, expected misses, EV per dollar from prices |
| `ladder_legs.jsonl`, `ladder_legs_graded.jsonl` | 2,063 / 1,956 graded | Dec 23–26 ladder legs tagged by the first rung they appear on (`tier`), joined to outcomes from `CLA-175_scripts/tl.jsonl` |
| `tl_outcomes.jsonl` | | Outcome lookup extract (legs dated Dec 22–26) |
| `bt_ranking.json` | 9 arms | Ranking backtest on the CLA-182 tracker panel (Dec 3–25) |
| `shadow_legs_2026-12-27_1157.jsonl` | 560 | `cla360.leg_rule.v1` shadow rows for the Dec 27 11:57 AM prewarm pool (quotes only) |

## `p_hit` (used everywhere)

```
mid = (ask + bid)/2 ; no bid -> ask - 0.01
*PROT YES: ask >= 0.96 -> mid ; else min(mid, ask - 0.04)
```

## Credit schedule (marginal, fitted on Dec 23–26 ladder blocks)

```
def qp($u): if $u <= 3.0 then $u                       # below 20x: full credit
  elif $u <= 5.70 then 3.0 + 0.90*($u - 3.0)            # 20-300x: 90%
  elif $u <= 6.91 then 5.43 + 0.73*($u - 5.70)          # 300-1,000x: 73%
  elif $u <= 8.01 then 6.3133 + 0.53*($u - 6.91)        # 1,000-3,000x: 53%
  else 6.8963 + 0.42*($u - 8.01) end;                   # above 3,000x: 42%
```

## Programs

1. Extract (`tix_raw.jsonl`):
```
grep '"posted_mult"' data/real_kalshi_combos.jsonl | jq -c 'select(.posted_mult != null and (.fill_multiple != null or .filled_mult != null) and ((.legs // []) | length) > 0 and ((.legs[0]|type) == "object")) | {id: (.ticket_id // .order_id // .ticker), d: .slate_date, ts: .ts_pt, tag, n: (.legs|length), posted: .posted_mult, fill: (.fill_multiple // null), net: (.filled_mult // .fill_multiple_net // null), target: .target_multiple, stake, live, legs: [.legs[] | {t: (.ticker // .market_ticker), s: .side, a: (.side_ask // .ask), b: (.side_bid // null), sp: ((.sport // "") | ascii_downcase), g: ((.ticker // .market_ticker // "") | split("-") | .[1] // ""), ph: (.phase // null), prot: ((.ticker // .market_ticker // "") | test("PROT-")), st: (.start_utc // null)}]}'
```

2. Marginal blocks (`marginal_blocks.jsonl`): wave = tag with `_[0-9]+X?$` and `_MAX…$` stripped; within (date, wave) sort by posted, and for each consecutive pair record `dq = Δln(fill)`, `du = Δln(posted)`, `ds = Δ Σ −ln p_hit`, `credit = dq/du` (only when du > 0.05), `dlnEV = dq − ds`, and leg overlap. Body as run:
```
jq -s -c 'def ph: (if (.b != null and .b > 0) then ((.a + .b)/2) else (.a - 0.01) end) as $m | (if (.prot and .s == "yes") then ([$m, (.a - 0.04)]|min) else $m end); map((.fill // .net) as $f | select($f != null) | (.legs | map(select(.a != null and .a > 0 and .a < 1))) as $L | select(($L|length) > 0) | {d, ts: .ts[11:16], tag, w: (.tag | sub("_[0-9]+X?$"; "") | sub("_MAX[0-9X]*$"; "")), n: ($L|length), posted, fill: $f, u: ($L|map(0 - (.a|log))|add), q: ($f|log), s: ($L|map(0 - (ph|log))|add), nob: ($L|map(select(.b == null))|length), ids: ($L|map(.t + ":" + .s))}) | group_by(.d + .w) | map(select(length >= 2) | sort_by(.u) | . as $r | [range(1; length) as $i | ($r[$i-1]) as $lo | ($r[$i]) as $hi | {d: $hi.d[5:], w: $hi.w, from: $lo.tag, to: $hi.tag, dn: ($hi.n - $lo.n), ovl: ((($lo.ids - ($lo.ids - $hi.ids))|length) / ($lo.n) * 100 | round), du: (($hi.u - $lo.u)*1000|round/1000), dq: (($hi.q - $lo.q)*1000|round/1000), ds: (($hi.s - $lo.s)*1000|round/1000), credit: (if ($hi.u - $lo.u) > 0.05 then (($hi.q - $lo.q)/($hi.u - $lo.u)*100|round) else null end), dlnEV: ((($hi.q - $lo.q) - ($hi.s - $lo.s))*1000|round/1000), post_lo: ($lo.posted|round), post_hi: ($hi.posted|round), fill_lo: ($lo.fill|round), fill_hi: ($hi.fill|round), nob: $hi.nob}]) | flatten | .[]' tix_raw.jsonl
```

3. Wave-anchored pricing test (Dec 27 forward): train credit by upper-rung posted bucket on blocks dated before Dec 27 (excluding `LATE`/`BOWL` tags); predict `ln fill_hi = ln fill_lo + credit_bucket · du`; compare with the CLA-265 frozen curve `q = a_r + b_r·u` (r1 −0.002/1.000, r2 −0.0029/0.938, r3 2.0262/0.571, r4 5.113/0.180).

4. Ranking backtest (`bt_ranking.json`) on `CLA-182_scripts/panel.jsonl`: per date, legs with sport ≠ NCAAB, bid ≥ 0.30, width ≤ 0.05, ask < 0.99, mid ≥ 0.85; unit = ticker segment 3 (player code), at most one leg per unit and six per game; three orderings (`kappa = ln ask / ln mid` descending; `mid` descending; ask ascending); add legs until `qp(u) ≥ ln T` for T = 25, 100, 250; record expected misses Σ(1 − mid), realised misses Σ(1 − y), wins, Π mid.

5. Shadow legs and rung builds: see report §6–§7. The build sorts eligible rows by `-kappa, -p_hit` and greedily adds legs under the caps (one per unit; player legs ≤ 4 per game; game-level legs ≤ 2 per game) until `qp(u) ≥ ln T`.
