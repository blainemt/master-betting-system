# CLA-453 scripts: by-series, Dec 26 (tight liquidity) post-mortem

Written Dec 27, 2026, about 10:40–11:10 PM PT, by Claude Architect worker 2.

- Every program ran as inline single-line `jq`. `python3 -c` needed approval, so no Python ran.
- No SQLite database was opened.
- No results from Dec 27+ games were used. Graded legs come from `CLA-269_scripts/audit_legs_replay.jsonl` (`d <= 2026-12-26`), and every graded ticker carries a `26DEC26`-or-earlier date token. A check for this returned 0 sealed rows.

## Stage 1: placement-time leg quotes (`fill_legs.jsonl`)

```
jq -c 'select((.event=="combo_fill" or .event=="accept_fill" or .event=="accept_fill_reconstructed") or (.event==null and has("ts_pt") and (has("row_type")|not) and (has("is_correction")|not) and (has("graded_at")|not))) | . as $t | ($t.ts_pt // $t.ts // $t.placed_at // "") as $ts | (.legs // [])[] | select(type=="object") | ((.ticker // .market_ticker // "") ) as $tk | (.side // "yes") as $s | {ev: ($t.event // "null_fill"), tag: $t.tag, ts: $ts, oid: $t.order_id, sd0: ($t.slate_date // $ts[0:10]), stake: ($t.stake // $t.cost), pm: ($t.posted_mult // $t.multiple // null), nl: ($t.n_legs // ($t.legs|length)), placer: ($t.placer // $t.source // null), tk: $tk, sd: $s, a: (.side_ask // .ask_at_place // .ask // .live_ask // (if $s=="yes" then .yes_ask else .no_ask end)), b: (.side_bid // .bid_at_place // .bid // .live_bid // (if $s=="yes" then .yes_bid else .no_bid end)), se: ($tk|split("-")[0]), prot: ((.protected_picks // .protected // false) or ($tk|split("-")[0]|test("PROT$"))), mp: .model_p, cp: (.cal_p // .p_cal), dt: (($tk|split("-"))[1] // "" | .[0:7])}' data/real_kalshi_combos.jsonl > CLA-453_scripts/fill_legs.jsonl
```

This file contains every ledger leg, including rows on sealed dates. It holds quotes only, no results. Stage 2 keeps graded legs from Dec 26 or earlier.

## Stage 2: join to graded legs and classify (`legs453.jsonl`, 10,953 rows)

```
cat CLA-453_scripts/fill_legs.jsonl CLA-269_scripts/audit_legs_replay.jsonl | jq -c -n 'reduce inputs as $r ({F:{}, A:[]}; if ($r|has("ev")) then (($r.tag+"|"+$r.tk+"|"+$r.sd) as $k | if .F[$k] == null then .F[$k] = $r else . end) else .A += [$r] end) | .F as $F | .A[] | select(.d <= "2026-12-26") | (($F[.tag+"|"+.tk+"|"+.sd]) // {}) as $f | (if $f.a != null then $f.a else .a end) as $a | $f.b as $b | (($b != null) and ($b > 0) and ($a != null)) as $two | (if $two then ((($a - $b)*100)|round) else null end) as $w | (if $two then (($a+$b)/2) else null end) as $mid | (if ($f|length)==0 then "NO_FILL_ROW" elif ($two|not) then "NO_BID" elif ($a < 0.7999 or $a > 0.9801) then "OUT_OF_BAND" elif $b < 0.2999 then "EMPTY_BOOK" elif $w >= 8 then "WIDE_BID_BACKED" elif $w >= 5 then "WIDE_5_7C" else "TIGHT" end) as $qc | {tk, sd, sport, cls, se: (.tk|split("-")[0]), game, unit, ladder, ticket, tag, ts, d, y, stake, contracts, a_aud: .a, a: $a, b: $b, w: $w, mid: $mid, qc: $qc, p_engine, prot_below_96, fev: ($f.ev // null), placer: ($f.placer // null), mp: ($f.mp // null), cp: ($f.cp // null), dt: (.tk|split("-")[1][0:7])}' > CLA-453_scripts/legs453.jsonl
```

Check values:
- Classes: TIGHT 6,639, WIDE_5_7C 938, WIDE_BID_BACKED 203, EMPTY_BOOK 253, NO_BID 450, OUT_OF_BAND 1,123, NO_FILL_ROW 1,347.
- Dec 26: TIGHT 906, WIDE_5_7C 208, WIDE_BID_BACKED 34, EMPTY_BOOK 4, NO_BID 216, OUT_OF_BAND 174, NO_FILL_ROW 176.
- Audit ask differs from fill ask: 0 rows.

## Stage 3: analysis passes

All passes use `legs453.jsonl` unless noted. Unique legs are `sort_by(.ts) | unique_by(.tk+"|"+.sd)`. Statistics use the `st(f)` helper: n, games, hit, mean price, hit − price, game-clustered z, Brier.

| Output | Pass | Key check values |
|---|---|---|
| `p1_class_calibration.json` | `group_by(.qc)` on unique legs with ask; all, Dec 26, before Dec 26 | 4,704 unique; TIGHT 3,424 at 88.7 vs 89.0; WIDE_5_7C 429 at 83.4 vs 88.8 (z −2.47); WIDE_BB 115 at 76.5 vs 87.9 (z −2.75) |
| `p2_series_and_controls.json` | `group_by([prot, sd, band, wc])`; wide by series | Protected YES 90–95: tight −8.8, wide −6.5; standard YES 80–89 wide −17.7 (42) |
| `p3_ticket_counterfactuals.json` | Rules r1–r6; rescued = any miss and every miss vetoed | All: 277 tickets, 4 clean; r4 rescues 26; Dec 26: 38 tickets, 0 clean |
| `p4_dec26_anatomy.json` | Ticket table and miss list by `cat` | 67 unique missed legs; 248 missed placements |
| `p5_dec26_by_series.json` | `group_by([.se,.sd])` on Dec 26 unique legs plus earlier record | KXNBAREB NO 42 at 81.0 vs 84.6, 249 placements, 55 missed |
| `p6_universe_width.json` | `CLA-264_scripts/panel_cls.jsonl`, `group_by([grp, prot, sd, qc])` | Pro NO WIDE_BB 96 at 81.3, mid 81.3 |
| `p7_walkforward_brier.json` | Class offsets learned on earlier dates (at least 300 train legs, at least 50 per class) | Mid − ask −0.00066 (SE 0.00028); offset − mid +0.00082 (0.00054) |
| `p8_dec26_passed_winners.json` | Dec 26 tracker TIGHT by mid band; placed or passed via `ticker:side` | 93c+: 161 legs, 156 hit, 9 placed |
| `p9_dec26_prot_reuse_tickets.json` | Protected <96 by class; reuse buckets; P(clean) products | Expected clean at mid 0.563; ≤1 miss expected 2.21, actual 1 |
| `p10_std_wide_walkforward.json` | Standard-wide veto active if train n ≥ 50, gap < −3 pp, z < −2 | Active from Dec 22; 133 legs, 108 hit |
| `p11_model_vs_mid.json` | Bands of `model_p − mid` | 5c+ over: 393 at 77.6 vs mid 78.9 vs model 87.6 |
| `shadow_cla453_dec26.jsonl` | Dec 26 rows with flags F1–F6 (`prior_place` counted in `ts` order) | 1,718 rows |
| `p12_dec26_flag_counterfactuals.json` | Per-flag and combined (F1–F5) ticket counterfactual | Combined: 22 "rescued", all at ≤ 2.1x or empty |
| `p13_tight_supply_rows.jsonl` / `p13_tight_supply_multiple.json` | `panel_cls` TIGHT NBA/NHL/NFL; mid ≥ 0.93 or 0.90; one per `ent`; ≤ 3 or 4 per game; multiple = exp(Σ −ln ask) | 93/3: mean 2.8x, never 10x; 90/4: mean 13.8x |
| `p13_tight93_ladder_replay.json` | First attempt with fixed targets: no day reached 10x. Kept for the record | |

Traps met:
- Ledger legs carry their bid under six different field names, depending on the placer.
- The untracked and manual tickets have no ask or bid at all.
- `D26LIVE_*` tickets have no fill row.
- A jq `add` over an empty list is null, so guard with `// 0`.
- Redirects must use absolute paths with no `cd` in the same command.
