# CLA-377 scripts — programs and check values

All programs are single-line `jq` run inline from the repo root (`python3` is refused in this runner). No new extract files were written; every input is an existing sibling extract or a prewarm pool file holding **prices only** (no Dec 27+ results were read).

Inputs:

- `R279 = research/claude_architect/reports/CLA-279_scripts`
  - `out_trk.jsonl` — 13,215 tracked NBA legs, Dec 3–25, Stage A rows (last-10 light, n_prior, bid/ask, y)
  - `out_d26.jsonl` — tracked NBA legs, Dec 26
  - `out_placed.jsonl` — placed NBA prop legs, Dec 1–25 (protected legs on Dec 21, 22, 23, 25)
  - `out_tl26.jsonl` — placed legs, Dec 26
- `data/prewarm_pool/pool_20261227T0853.json` — Dec 27 morning pool, 593 legs, prices only

## P1 — protected YES floors by ask band × last-10 light × window

```
cat R279/out_placed.jsonl R279/out_tl26.jsonl | jq -s -c '[.[] | select(.prot == true and .side == "yes" and .ask != null and .ask >= 0.85 and .y != null)] | unique_by(.leg_id + .slate) | map(. + {band: (if .ask >= 0.96 then "96+" elif .ask >= 0.93 then "93-95" elif .ask >= 0.90 then "90-92" else "85-89" end), lt: (if .light == "green" then "green" elif .light == null then "short" else "notgreen" end), win: (if .slate == "2026-12-26" then "d26" else "d21_25" end)}) | group_by([.win, .band, .lt]) | map({win: .[0].win, band: .[0].band, lt: .[0].lt, n: length, miss: (map(select(.y == 0)) | length), hit: ((map(.y) | add) / length * 1000 | round / 10), ask: ((map(.ask) | add) / length * 1000 | round / 10), sq: (map(.ask * .ask) | add / length * 1000 | round / 10)}) | .[]'
```

Check values: d21_25 / 90-92 / green n 43, miss 2; d21_25 / 90-92 / notgreen n 63, miss 14; 96+ all cells 0 misses.

## P2 — pooled protected cells with player-slate clustered SE

```
cat R279/out_placed.jsonl R279/out_tl26.jsonl | jq -s -c 'def agg: {n: length, miss: (map(select(.y == 0)) | length), hit: ((map(.y) | add) / length), ask: ((map(.ask) | add) / length)} | . + {gap: (.hit - .ask)}; def cse: (group_by(.player_key + .slate) | map({r: (map(.y - .ask) | add), m: length})) as $c | ($c | map(.m) | add) as $N | ($c | map(.r) | add / $N) as $mu | ($c | map(pow(.r - (.m * $mu); 2)) | add | sqrt / $N); [.[] | select(.prot == true and .side == "yes" and .ask != null and .ask >= 0.85 and .y != null)] | unique_by(.leg_id + .slate) as $L | {sub96_all: ($L | map(select(.ask < 0.96)) | agg + {se: cse, lnratio: ((map(select(.ask < 0.96)) | (map(.y)|add/length|log) / (map(.ask)|add/length|log)))}), sub96_green: ($L | map(select(.ask < 0.96 and .light == "green")) | agg + {se: cse}), sub96_notgreen: ($L | map(select(.ask < 0.96 and .light != "green" and .light != null)) | agg + {se: cse}), sub96_short: ($L | map(select(.ask < 0.96 and .light == null)) | agg + {se: cse}), p96: ($L | map(select(.ask >= 0.96)) | agg), p96_prob0: ($L | map(select(.ask >= 0.96)) | map(.ask | log) | add | exp), d90_95_green: ($L | map(select(.ask >= 0.90 and .ask < 0.96 and .light == "green")) | agg + {se: cse}), d90_95_ng: ($L | map(select(.ask >= 0.90 and .ask < 0.96 and .light != "green" and .light != null)) | agg + {se: cse}), slates: ($L | map(.slate) | unique)}'
```

Check values: sub96_all n 429, miss 64, hit 0.8508, ask 0.9028, se 0.0195, lnratio 1.580; p96 n 79, miss 0, p96_prob0 0.1423; d90_95_green n 101 miss 10; d90_95_ng n 148 miss 23; sub96_short n 25 miss 8.

## P3 — short-history (n_prior) effect on 90–98c tight legs, every source

```
cat R279/out_trk.jsonl R279/out_d26.jsonl R279/out_placed.jsonl R279/out_tl26.jsonl | jq -c -s '<cse by slate> ; [.[] | select(.y != null and .p_ref != null and .p_ref >= 0.90 and .p_ref < 0.99 and ((.width // 0) <= 0.05)) | . + {src: (if .bid != null then "trk" else (if .prot then "placed_prot" else "placed_std" end) end), hb: (if .n_prior == null or .n_prior == 0 then "0" elif .n_prior < 5 then "1-4" elif .n_prior < 10 then "5-9" else "10+" end), w: (if .slate == "2026-12-26" then "d26" else "pre" end)}] | unique_by(.leg_id + .slate + .src) | group_by([.src, .w, .hb]) | map({src, w, hb, n, miss, hit, pref, gap, se}) | .[]'
```

(Full body as executed is in the session; the slate-clustered SE is unreliable with 1–4 slates and is not quoted for those cells.) Check values: trk / pre / 5-9 n 98 miss 14; trk / pre / 10+ n 3,023 miss 192; placed_std / pre / 5-9 n 43 miss 1.

## P4 — Dec 27 pool inventory by sport × leg type × protection × ask band

```
jq -c '[.legs[] | {sp: .sport, ty: .leg_type, prot: .protected, a: .side_ask, w: .spread, g: .game_key}] | (map(.g) | unique | length) as $G | group_by([.sp, .ty, .prot]) | map({k: ([.[0].sp, .[0].ty, (.[0].prot|tostring)] | join(":")), n: length, a96: (map(select(.a >= 0.96)) | length), a90_95: (map(select(.a >= 0.90 and .a < 0.96)) | length), a85_89: (map(select(.a >= 0.85 and .a < 0.90)) | length), games: (map(.g) | unique | length), wide: (map(select(.w > 0.05)) | length), G: $G}) | .[]' data/prewarm_pool/pool_20261227T0853.json
```

Check values: NBA prot_yes_floor n 317 (34 at 96c+); NFL prot_yes_floor n 151 (4 at 96c+); no NHL tail_total_no rows.

## P5 — multiplier capacity under rule sets (one leg per entity, tight, 85–98c)

```
jq -c '[.legs[] | select(.side_ask != null and .side_ask >= 0.85 and .side_ask < 0.99 and (.spread // 0) <= 0.05) | . + {ent: (if .protected then (.player // .ticker) else (.game_key + ":" + .leg_type + ":" + (.team // "")) end)}] | . as $all | def cap(f): ([$all[] | select(f)] | group_by(.ent) | map(min_by(.side_ask) | .side_ask)) as $p | {legs: ($p | length), ln_mult: ($p | map(0 - log) | add), mult: ($p | map(0 - log) | add | exp)}; {prot96: cap(.protected and .side_ask >= 0.96), game_85_98: cap((.protected | not)), rule_set: cap((.protected and .side_ask >= 0.96) or ((.protected | not))), prot_any_85: cap(.protected)}' data/prewarm_pool/pool_20261227T0853.json
```

Check values: prot96 31 legs, ln 0.976 (2.65x); game_85_98 104 legs, ln 6.311 (550x); rule_set 135 legs, ln 7.287 (1,461x); prot_any_85 178 legs, ln 20.51.

## P7 — capacity under the full strict rule set with per-game caps (85–97c, width ≤ 5c, *PROT YES only at 96c+)

```
jq -c '[.legs[] | select(.side_ask != null and .side_ask >= 0.85 and .side_ask < 0.98 and (.spread // 0) <= 0.05 and ((.protected | not) or .side_ask >= 0.96)) | . + {ent: (if .protected then (.player // .ticker) else (.game_key + ":" + .leg_type + ":" + (.team // "")) end), c: (0 - (.side_ask | log))}] | group_by(.ent) | map(max_by(.c)) | group_by(.game_key) | map(sort_by(0 - .c)) as $G | {games: ($G | length), cap1: ($G | map(.[0].c) | add), cap2: ($G | map(.[0:2] | map(.c) | add) | add), cap3: ($G | map(.[0:3] | map(.c) | add) | add), capall: ($G | map(map(.c) | add) | add), legs3: ($G | map(.[0:3] | length) | add), per_sport3: ($G | map({s: .[0].sport, c: (.[0:3] | map(.c) | add)}) | group_by(.s) | map({s: .[0].s, g: length, c: (map(.c) | add)}))}' data/prewarm_pool/pool_20261227T0853.json
```

Check values: 35 games; cap1 3.303 (27x), cap2 5.151 (173x), cap3 6.081 (437x), capall 6.641 (766x); 86 legs at ≤ 3 per game; by sport at ≤ 3 per game NBA 1.687, NFL 1.694, NHL 2.409, NCAAF 0.292.

P7b (parity with `cla377_leg_rules.entity`): the same program with entity = `game_key|player` for protected legs and `game_key|<leg_type minus _yes/_no>|team` for game legs (YES and NO of one market family merged, CLA-362's definition) returns the identical values: 103 entities, 35 games, cap1 3.303, cap2 5.151, cap3 6.081, capall 6.641. No team had both a YES and a NO team-total leg inside the band on this pool.

## P6 — sharp-book probability minus Kalshi ask, Dec 27 pool (inventory only)

```
jq -c '[.legs[] | select(.sharp_p != null and .side_ask != null and .side_ask >= 0.85 and .side_ask < 0.99) | {sp: .sport, ty: .leg_type, gap: (.sharp_p - .side_ask), age: .sharp_age_min, tier: .sharp_tier}] | {n: length, by_gap: (group_by(if .gap >= 0.03 then "a" elif .gap >= 0 then "b" elif .gap >= -0.03 then "c" else "d" end) | map({n: length})), med_age: (map(.age) | sort | .[length/2|floor])}' data/prewarm_pool/pool_20261227T0853.json
```

Check values: 100 legs with a sharp probability; 4 at sharp ≥ ask + 3c, 40 at 0–3c, 38 at −3–0c, 18 below −3c; median quote age 18.6 min.
